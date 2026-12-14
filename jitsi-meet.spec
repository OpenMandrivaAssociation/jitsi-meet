# Stable set tagged stable/jitsi-meet_11509 (current stable release).
# jitsi-meet c5bf994, jitsi-videobridge f8efaa7, jicofo 6336123.
#
# The web bundle is built once (npm ci && npx patch-package && make) and
# shipped here. npm optional dependencies are per-arch binaries and ABF
# has no network. The Maven repository is vendored for the same reason,
# including the *.MBI lifecycle plugins from the Maven 3.10.3 toolchain.
# Jibri and Jigasi are the separate jibri and jigasi packages.
#
# Published to extra. Prosody, lua-sec, lua-socket and lua-expat are in
# extra, and a build saved to main cannot see that repository.

%global jvbver 2.0.11509

Name:		jitsi-meet
Version:	2.0.11509
Release:	1
Summary:	Video meetings, packaged for one host or a split deployment
License:	Apache-2.0
Group:		System/Servers
URL:		https://jitsi.org/jitsi-meet/
Source0:	jitsi-meet-%{version}.tar.gz
Source1:	jitsi-videobridge-%{jvbver}.tar.gz
Source2:	jicofo-%{jvbver}.tar.gz
Source3:	jitsi-meet-web-%{version}.tar.zst
Source4:	jitsi-maven-repo-%{version}.tar.zst
Source5:	jitsi-meet-setup
Source6:	jitsi-videobridge.service
Source7:	jicofo.service
Source8:	jvb-sysctl.conf
BuildArch:	noarch
# Jars under /usr/share/jicofo and /usr/share/jitsi-videobridge are a
# private classpath. module-info in those jars asks for jmod() names
# nothing provides, and these programs are not launched as modules.
%global __requires_exclude ^jmod\\(
%global __provides_exclude ^jmod\\(
BuildRequires:	jdk-current
BuildRequires:	maven
BuildRequires:	zstd
Requires:	jitsi-meet-web = %{EVRD}
Requires:	jitsi-meet-nginx = %{EVRD}
Requires:	jitsi-meet-prosody = %{EVRD}
Requires:	jicofo = %{EVRD}
Recommends:	jitsi-videobridge = %{EVRD}

%description
Jitsi Meet is a WebRTC video meeting service. This metapackage installs
the web client, nginx site, Prosody configuration and Jicofo on one
host, and recommends a local videobridge.

A signaling host that should not run media can skip jitsi-videobridge.
A media host can install jitsi-videobridge alone. Run
jitsi-meet-setup after installation; it is not started from rpm.

Jibri (recording) and Jigasi (SIP) are packaged separately.

%package common
Summary:	Shared setup tool for Jitsi Meet
Group:		System/Servers
Requires:	openssl

%description common
jitsi-meet-setup writes Prosody, nginx, Jicofo, videobridge and optional
coturn configuration for a chosen domain.

%package web
Summary:	Jitsi Meet web client
Group:		Networking/WWW
Requires:	jitsi-meet-common = %{EVRD}

%description web
Static Jitsi Meet files for a web server. The live config.js is written
under /etc/jitsi/meet by jitsi-meet-setup.

%package nginx
Summary:	nginx site for Jitsi Meet
Group:		Networking/WWW
Requires:	nginx
Requires:	jitsi-meet-web = %{EVRD}
Requires:	jitsi-meet-common = %{EVRD}

%description nginx
nginx example for Jitsi Meet. The site is not enabled until
jitsi-meet-setup has created certificates.

%package prosody
Summary:	Prosody configuration for Jitsi Meet
Group:		System/Servers
Requires:	prosody >= 13
Requires:	jitsi-meet-common = %{EVRD}
Requires:	lua-sec
Requires:	lua-socket
Requires:	lua-expat
Requires:	lua-filesystem
Requires:	lua-cjson
Requires:	luaossl

%description prosody
Prosody modules and the vhost template used by Jitsi Meet. The vhost is
installed by jitsi-meet-setup, not by this package.

%package -n jicofo
Summary:	Jitsi conference focus
Group:		System/Servers
Requires:	java-headless >= 17
Requires:	jitsi-meet-common = %{EVRD}

%description -n jicofo
Jicofo is the conference focus component. It can run on a different
host from the videobridge. It talks to Prosody over XMPP and does not
require that server to be local.

%package -n jitsi-videobridge
Summary:	Jitsi Videobridge media relay
Group:		System/Servers
Requires:	java-headless >= 17
Requires:	jitsi-meet-common = %{EVRD}
# pcap4j loads libpcap with JNA. There is no ELF dependency.
Recommends:	lib64pcap1
Provides:	jitsi-videobridge2 = %{EVRD}

%description -n jitsi-videobridge
Jitsi Videobridge is the Selective Forwarding Unit. Install it on each
media host. It has no dependency on the web client or on Prosody.
Media uses UDP port 10000.

%package turn
Summary:	Coturn snippet for Jitsi Meet
Group:		System/Servers
Requires:	coturn
Requires:	jitsi-meet-common = %{EVRD}

%description turn
Empty marker that pulls in coturn so a TURN host can be installed
without Prosody. jitsi-meet-setup --turn writes the shared secret.

%prep
set -o pipefail
%setup -q -n jitsi-meet-%{version}
tar -xf %{SOURCE1}
tar -xf %{SOURCE2}
zstd -dc %{SOURCE3} | tar -xf -
mkdir -p m2
zstd -dc %{SOURCE4} | tar -C m2 -xf -
# Drop resolver tracking. Those files name the repository URLs of the
# machine that filled the cache, and Maven 3.10 refuses a jar whose
# repository id is not in this build. The cache is complete.
find m2 -name '_remote.repositories' -delete
find m2 -name '*.lastUpdated' -delete

%build
set -o pipefail
# Ignore the host settings. The vendored repository already contains the
# *.MBI lifecycle plugins, and offline mode does not consult file:// repos.
cat > settings.xml << 'EOF'
<settings>
  <interactiveMode>false</interactiveMode>
  <offline>true</offline>
  <mirrors>
    <mirror>
      <id>maven-default-http-blocker</id>
      <mirrorOf>external:http:*</mirrorOf>
      <name>Block accidental http</name>
      <url>http://0.0.0.0/</url>
      <blocked>true</blocked>
    </mirror>
  </mirrors>
</settings>
EOF
printf '<settings></settings>\n' > global-settings.xml
export MAVEN_OPTS="-Xmx4g"
MVNFLAGS="-o -B -s $PWD/settings.xml -gs $PWD/global-settings.xml -Dmaven.repo.local=$PWD/m2 -DskipTests -Dassembly.skipAssembly=true -Dspotbugs.skip=true -Dcheckstyle.skip=true -Dexec.skip=true -Djacoco.skip=true"
(
	cd jitsi-videobridge-%{jvbver}
	mvn $MVNFLAGS install
	# No -am: that also copies every reactor module's test jars into lib/.
	mvn $MVNFLAGS -pl jvb dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory="$PWD/jvb/target/lib"
)
(
	cd jicofo-%{jvbver}
	mvn $MVNFLAGS install
	mvn $MVNFLAGS -pl jicofo dependency:copy-dependencies -DincludeScope=runtime -DoutputDirectory="$PWD/jicofo/target/lib"
)
bad=$(find \
	jitsi-videobridge-%{jvbver}/jvb/target/lib \
	jicofo-%{jvbver}/jicofo/target/lib \
	\( -name 'mockk-*.jar' -o -name 'jicoco-test-*.jar' -o -name 'jersey-test-*.jar' -o -name 'junit-*.jar' \) \
	-print)
if [ -n "$bad" ]; then
	echo "test jars on the runtime classpath:" >&2
	printf '%s\n' "$bad" >&2
	exit 1
fi
set -- jitsi-videobridge-%{jvbver}/jvb/target/lib/slf4j-api-*.jar
if [ "$#" -ne 1 ] || [ ! -f "$1" ]; then
	echo "expected one slf4j-api jar on the videobridge classpath" >&2
	exit 1
fi
test -s jicofo-%{jvbver}/jicofo/target/lib/jicofo-common-*.jar
test -s jicofo-%{jvbver}/jicofo/target/lib/jicofo-selector-*.jar

%install
# Common
install -D -m 0755 %{SOURCE5} %{buildroot}%{_bindir}/jitsi-meet-setup
mkdir -p %{buildroot}%{_sysusersdir}
cat > %{buildroot}%{_sysusersdir}/jitsi-meet.conf << 'EOF'
g jitsi -
u jvb - "Jitsi Videobridge" /var/lib/jitsi-videobridge /sbin/nologin
m jvb jitsi
u jicofo - "Jitsi Conference Focus" /var/lib/jicofo /sbin/nologin
m jicofo jitsi
EOF

# Web. config.js is a template; nginx serves /etc/jitsi/meet/*-config.js.
install -d %{buildroot}%{_datadir}/jitsi-meet
cp -a interface_config.js *.html libs static css sounds fonts images lang \
	pwa-worker.js manifest.json resources/robots.txt \
	%{buildroot}%{_datadir}/jitsi-meet/
cp -a config.js %{buildroot}%{_datadir}/jitsi-meet/config.js.example
if [ -d resources ]; then
	install -d %{buildroot}%{_datadir}/jitsi-meet/scripts
	cp -a resources/*.sh %{buildroot}%{_datadir}/jitsi-meet/scripts/ || :
fi

# nginx template. `listen ... http2` was removed in nginx 1.25.1's replacement.
awk '
	/listen .* ssl http2;/ {
		sub(/ http2;/, ";")
		print
		if (!http2) {
			print "    http2 on;"
			http2 = 1
		}
		next
	}
	{ print }
' doc/debian/jitsi-meet/jitsi-meet.example \
	> %{buildroot}%{_datadir}/jitsi-meet/jitsi-meet.example
install -d %{buildroot}%{_sysconfdir}/jitsi/meet/jaas
install -d %{buildroot}%{_sysconfdir}/nginx/sites-available
install -d %{buildroot}%{_sysconfdir}/nginx/sites-enabled

# Prosody plugins and template.
cp -a resources/prosody-plugins %{buildroot}%{_datadir}/jitsi-meet/
install -m 0644 doc/debian/jitsi-meet-prosody/prosody.cfg.lua-jvb.example \
	%{buildroot}%{_datadir}/jitsi-meet/prosody.cfg.lua-jvb.example
install -m 0644 doc/debian/jitsi-meet-turn/turnserver.conf \
	%{buildroot}%{_datadir}/jitsi-meet/turnserver.conf.example
# The webpack tree records mediapipe files as mode 0754. They are data.
find %{buildroot}%{_datadir}/jitsi-meet -type d -exec chmod 0755 {} +
find %{buildroot}%{_datadir}/jitsi-meet -type f -exec chmod 0644 {} +
if [ -d %{buildroot}%{_datadir}/jitsi-meet/scripts ]; then
	find %{buildroot}%{_datadir}/jitsi-meet/scripts -type f -name '*.sh' -exec chmod 0755 {} +
fi

# Jicofo
install -d %{buildroot}%{_datadir}/jicofo/lib
install -m 0755 jicofo-%{jvbver}/resources/jicofo.sh %{buildroot}%{_datadir}/jicofo/jicofo.sh
install -m 0644 jicofo-%{jvbver}/jicofo/target/jicofo-*.jar %{buildroot}%{_datadir}/jicofo/
install -m 0644 jicofo-%{jvbver}/jicofo/target/lib/*.jar %{buildroot}%{_datadir}/jicofo/lib/
install -m 0644 jicofo-%{jvbver}/lib/logging.properties %{buildroot}%{_datadir}/jicofo/lib/
install -D -m 0644 %{SOURCE7} %{buildroot}%{_unitdir}/jicofo.service
install -d %{buildroot}%{_sysconfdir}/jitsi/jicofo
install -d -m 0750 %{buildroot}%{_localstatedir}/lib/jicofo

# Videobridge
install -d %{buildroot}%{_datadir}/jitsi-videobridge/lib
install -m 0755 jitsi-videobridge-%{jvbver}/jvb/resources/jvb.sh \
	%{buildroot}%{_datadir}/jitsi-videobridge/jvb.sh
install -m 0644 jitsi-videobridge-%{jvbver}/jvb/target/jitsi-videobridge-*.jar \
	%{buildroot}%{_datadir}/jitsi-videobridge/jitsi-videobridge.jar
install -m 0644 jitsi-videobridge-%{jvbver}/jvb/target/lib/*.jar \
	%{buildroot}%{_datadir}/jitsi-videobridge/lib/
install -m 0644 jitsi-videobridge-%{jvbver}/jvb/lib/logging.properties \
	%{buildroot}%{_datadir}/jitsi-videobridge/lib/
install -m 0644 jitsi-videobridge-%{jvbver}/jvb/lib/videobridge.rc \
	%{buildroot}%{_datadir}/jitsi-videobridge/lib/
install -D -m 0644 %{SOURCE6} %{buildroot}%{_unitdir}/jitsi-videobridge.service
install -D -m 0644 %{SOURCE8} %{buildroot}%{_sysctldir}/20-jvb-udp-buffers.conf
install -d %{buildroot}%{_sysconfdir}/jitsi/videobridge
install -d -m 0750 %{buildroot}%{_localstatedir}/lib/jitsi-videobridge

%post
echo "Run jitsi-meet-setup --domain YOUR.DOMAIN after certificates and hostnames are decided." >&2

%post common
if [ -x /usr/bin/systemd-sysusers ]; then
	systemd-sysusers %{_sysusersdir}/jitsi-meet.conf || :
fi
chown jicofo:jitsi %{_localstatedir}/lib/jicofo || :
chown jvb:jitsi %{_localstatedir}/lib/jitsi-videobridge || :

%files
%doc README.md
%license LICENSE

%files common
%{_bindir}/jitsi-meet-setup
%{_sysusersdir}/jitsi-meet.conf
%dir %{_sysconfdir}/jitsi
%attr(750,jicofo,jitsi) %dir %{_localstatedir}/lib/jicofo
%attr(750,jvb,jitsi) %dir %{_localstatedir}/lib/jitsi-videobridge

%files web
%dir %{_datadir}/jitsi-meet
%{_datadir}/jitsi-meet/interface_config.js
%{_datadir}/jitsi-meet/*.html
%{_datadir}/jitsi-meet/libs
%{_datadir}/jitsi-meet/static
%{_datadir}/jitsi-meet/css
%{_datadir}/jitsi-meet/sounds
%{_datadir}/jitsi-meet/fonts
%{_datadir}/jitsi-meet/images
%{_datadir}/jitsi-meet/lang
%{_datadir}/jitsi-meet/pwa-worker.js
%{_datadir}/jitsi-meet/manifest.json
%{_datadir}/jitsi-meet/robots.txt
%{_datadir}/jitsi-meet/config.js.example
%dir %{_datadir}/jitsi-meet/scripts
%{_datadir}/jitsi-meet/scripts/*

%files nginx
%dir %{_datadir}/jitsi-meet
%{_datadir}/jitsi-meet/jitsi-meet.example
%dir %{_sysconfdir}/jitsi/meet
%dir %{_sysconfdir}/jitsi/meet/jaas
%dir %{_sysconfdir}/nginx/sites-available
%dir %{_sysconfdir}/nginx/sites-enabled

%files prosody
%dir %{_datadir}/jitsi-meet
%{_datadir}/jitsi-meet/prosody-plugins
%{_datadir}/jitsi-meet/prosody.cfg.lua-jvb.example

%files -n jicofo
%license jicofo-%{jvbver}/LICENSE
%{_datadir}/jicofo
%{_unitdir}/jicofo.service
%dir %{_sysconfdir}/jitsi/jicofo

%files -n jitsi-videobridge
%license jitsi-videobridge-%{jvbver}/LICENSE
%{_datadir}/jitsi-videobridge
%{_unitdir}/jitsi-videobridge.service
%{_sysctldir}/20-jvb-udp-buffers.conf
%dir %{_sysconfdir}/jitsi/videobridge

%files turn
%dir %{_datadir}/jitsi-meet
%{_datadir}/jitsi-meet/turnserver.conf.example
