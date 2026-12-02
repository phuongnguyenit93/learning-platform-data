# Diagnosing Network, TLS, Proxy, and Repository Routing Issues

When Maven or Gradle fails to download dependencies from Maven Central, the root cause may lie in DNS, firewalls, proxies, TLS, repository URLs, or a repository manager. Error messages usually surface inside the build tool, but each layer must be inspected before modifying POMs or dependencies.

An effective diagnostic approach is to use the exact same artifact URL to compare results across curl, Java/Maven, and Gradle. If curl downloads successfully while Maven reports PKIX path building failed, inspect the truststore of the JDK running Maven. If both curl and the build tool time out, inspect DNS, routing, firewalls, or proxies first.

This lesson belongs to the **Operations and Limits** chapter in the workflow of consuming and publishing JVM libraries to Maven Central. After this lesson, you will be able to:

- Layer incidents across DNS, TCP, proxy, TLS, HTTP, and repository resolvers.
- Test connectivity using PowerShell, cURL, and OpenSSL.
- Configure proxies for Maven and Gradle.
- Distinguish the JDK truststore from browser or OS certificate stores.
- Inspect mirrors, repository managers, and canonical URLs.
- Distinguish 403, 407, 429, 404, and 5xx codes.
- Collect evidence for the network/platform team without exposing credentials.
## 1. Layered connectivity model

~~~mermaid
flowchart TD
    A["Maven / Gradle needs artifact"] --> B["Select repository and mirror"]
    B --> C["Resolve hostname via DNS"]
    C --> D["Open TCP to proxy or target host:443"]
    D --> E["Proxy CONNECT if configured"]
    E --> F["TLS handshake and certificate validation"]
    F --> G["Send HTTPS request"]
    G --> H["CDN / repository manager returns HTTP"]
    H --> I["Resolver downloads POM, metadata, and JAR"]
~~~

| Layer | Question to answer | Error symptoms |
| --- | --- | --- |
| Repository routing | Which URL is the build tool calling? | Wrong host/path, request routed to the wrong repository |
| DNS | Does the hostname resolve? | UnknownHostException, Could not resolve host |
| TCP/network | Can a connection be opened on port 443? | Timeout, connection refused, reset |
| Proxy | Does the proxy allow CONNECT and authenticate? | 407 Proxy Authentication Required |
| TLS | Are certificate chain, hostname, and validity period valid? | PKIX path building failed, SSLHandshakeException |
| HTTP/CDN | What code did the server return and what does the body say? | 403, 404, 429, 5xx |
| Artifact resolution | Does the file match the GAV/path? | POM/JAR not found, checksum mismatch |

An error at the HTTP layer usually means DNS, TCP, and TLS worked well enough for the server to return a response. In that case, check the URL, GAV, and mirror before requesting firewall changes.

## 2. Distinguishing consumption and publishing endpoints

| Purpose | Hostname/URL | Notes |
| --- | --- | --- |
| Download dependencies | https://repo.maven.apache.org/maven2/ | Common default endpoint |
| Download dependencies | https://repo1.maven.org/maven2/ | Alternative official TLS endpoint |
| Publisher Portal | https://central.sonatype.com/ | Portal and Publisher API |
| Service status check | https://status.maven.org/ | Central Repository status page |

Sonatype confirms that only repo1.maven.org and repo.maven.apache.org are supported for Central TLS. Legacy hostnames such as central.maven.org are not valid TLS endpoints; using them over HTTPS can result in certificate warnings or HTTP 403. If a response says 403 Use https://repo1.maven.org, inspect URLs in POMs, settings.xml, and repository manager upstream configurations.

Do not use central.sonatype.com as a Maven repository for regular dependency downloads. That is the Publisher Portal/API host. Do not use consumer repository endpoints as upload URLs.

Source: [Sonatype Central — SSL Endpoints](https://central.sonatype.org/faq/ssl/) and [Central Status](https://central.sonatype.org/central-status/).

## 3. Checking DNS and TCP

### Windows PowerShell

~~~powershell
Resolve-DnsName repo.maven.apache.org
Resolve-DnsName repo1.maven.org
Test-NetConnection repo.maven.apache.org -Port 443
Test-NetConnection repo1.maven.org -Port 443
~~~

If Resolve-DnsName is unavailable, use nslookup. The TcpTestSucceeded field must be True if direct TCP connections are allowed. If the organization enforces routing through a proxy, direct TCP tests to Central may fail while requests through the proxy still succeed.

### Linux/macOS

~~~bash
getent hosts repo.maven.apache.org
getent hosts repo1.maven.org
nc -vz repo.maven.apache.org 443
nc -vz repo1.maven.org 443
~~~

If getent is unavailable, use nslookup or dig. If TCP times out, provide the hostname, port, and timestamp to the network team to check DNS resolvers, outbound firewalls, NAT, VPN, or routing.

Do not hard-code an IP returned from a single DNS resolution; Central uses CDN infrastructure so addresses can change. Regular consumption flows require outbound HTTPS and do not require opening inbound ports from the Internet to build machines.

## 4. Testing HTTPS with cURL

Use a POM known to exist for testing:

~~~bash
curl -Ivs --connect-timeout 10 --max-time 30 \
  https://repo.maven.apache.org/maven2/org/apache/maven/maven-core/3.9.9/maven-core-3.9.9.pom
~~~

In Windows PowerShell, invoke curl.exe to avoid confusion with the Invoke-WebRequest alias:

~~~powershell
curl.exe -Ivs --connect-timeout 10 --max-time 30 https://repo.maven.apache.org/maven2/org/apache/maven/maven-core/3.9.9/maven-core-3.9.9.pom
~~~

Read the output in order:

1. Could not resolve host: DNS failed to resolve.
2. Trying ... followed by timeout: check routing, firewall, proxy, or CDN.
3. Connected to ... but TLS fails: inspect certificate chain, hostname, system clock, and truststore.
4. HTTP 407: proxy requires authentication or proxy credentials are wrong.
5. HTTP 403 or 429: read response body/headers to distinguish wrong endpoint, policy block, and rate limit.
6. HTTP 200: the cURL path works; JDK truststore and Maven/Gradle configuration still need separate verification.

curl and Java may use different CA stores. A successful request from a browser or cURL does not prove the JDK running Maven/Gradle trusts that certificate either.

Do not paste unreviewed verbose output into public tickets. Proxies may inject headers or identifying information; strip usernames, tokens, cookies, and internal addresses before sharing.
## 5. Checking corporate proxies

A proxy may sit between the build machine and the Internet. An HTTP proxy typically establishes a CONNECT host:443 tunnel so the client can set up TLS to the repository. If the proxy requires authentication, it may return 407 Proxy Authentication Required before TLS to Central even starts.

Ask the network team for the required details:

- Proxy hostname and port.
- Proxy protocol the client needs to declare.
- Whether the proxy requires username/password, NTLM, or integrated authentication.
- Which hostnames must be in nonProxyHosts.
- Whether the proxy performs TLS inspection; if so, which root CA is issued by the organization.
- Which outbound egress IPs are used by developer machines, runners, and repository managers.

Do not guess the protocol from the destination URL. In Maven configuration, protocol http usually describes the protocol for connecting to the HTTP proxy; HTTPS requests to Central are still tunneled through the proxy via CONNECT.

## 6. Configuring a proxy for Maven

Maven reads proxy settings from settings.xml. User settings are typically located at:

~~~text
${user.home}/.m2/settings.xml
~~~

Example authenticated HTTP proxy configuration:

~~~xml
<settings>
  <proxies>
    <proxy>
      <id>corporate-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.example.net</host>
      <port>8080</port>
      <username>PROXY_USERNAME</username>
      <password>PROXY_PASSWORD_FROM_SECRET_STORE</password>
      <nonProxyHosts>localhost|127.0.0.1|*.internal.example</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
~~~

Replace host, port, and the nonProxyHosts list with settings provided by the network team. Do not commit real usernames/passwords to source repositories; keep settings.xml in the user home with appropriate permissions or have CI render it from a secret manager.

nonProxyHosts is the list of hostnames that bypass the proxy; Maven uses the | character to separate patterns. Only add internal domains that truly need to bypass. If you put repo.maven.apache.org here in an environment that only allows Internet access via proxy, requests will go directly and may be blocked by the firewall.

Maven supports multiple proxy entries, but only one matching active proxy for the protocol is selected per configuration. Do not leave multiple proxies active simultaneously without understanding ordering and how Maven selects a proxy.

Source: [Apache Maven — Configuring a Proxy](https://maven.apache.org/guides/mini/guide-proxies.html) and [Settings Reference](https://maven.apache.org/settings.html).

## 7. Configuring a proxy for Gradle

Gradle uses standard JVM system properties to configure proxies. Values can be placed in gradle.properties.

Example for an HTTPS proxy:

~~~properties
systemProp.https.proxyHost=proxy.example.net
systemProp.https.proxyPort=8080
systemProp.http.nonProxyHosts=localhost|127.0.0.1|*.internal.example
~~~

If the proxy requires authentication, Gradle supports the corresponding properties:

~~~properties
systemProp.https.proxyUser=PROXY_USERNAME
systemProp.https.proxyPassword=PROXY_PASSWORD_FROM_SECRET_STORE
~~~

Credentials should be placed in the user-level gradle.properties under GRADLE_USER_HOME or supplied via a secret manager in CI; do not commit passwords into a project's gradle.properties. Gradle has separate properties for HTTP and HTTPS; the bypass property is still named http.nonProxyHosts even when configuring an HTTPS proxy.

Check which JVM Gradle is running on:

~~~bash
./gradlew --version
~~~

If the wrapper distribution also fails to download, the proxy may need to be configured for the Gradle Wrapper itself. The Wrapper downloads the Gradle distribution before build scripts and repository blocks are executed.

Source: [Gradle — Networking with Gradle](https://docs.gradle.org/current/userguide/networking.html) and [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html).

## 8. Diagnosing TLS and certificate chains

The TLS handshake verifies the server using its certificate chain and hostname. Certificate errors usually occur when Java does not trust the issuing CA, a certificate is expired/not yet valid, the hostname mismatches, or a proxy substitutes a certificate whose root CA the JDK does not trust.

| Message | Common meaning |
| --- | --- |
| PKIX path building failed | Java cannot build a chain to a trusted CA |
| unable to find valid certification path | Truststore lacks a matching CA or chain is incomplete |
| CertificateExpiredException | Certificate has expired or machine clock is wrong |
| No subject alternative DNS name matching | Hostname in URL does not match certificate SAN |
| SSLHandshakeException | TLS handshake failed; read the underlying cause and certificate details |

On Linux/macOS, if OpenSSL is installed:

~~~bash
openssl s_client \
  -connect repo.maven.apache.org:443 \
  -servername repo.maven.apache.org \
  -showcerts </dev/null
~~~

The -servername parameter passes SNI so the server/CDN selects the certificate for the right hostname. On Windows, you can use the JDK's keytool to inspect the server certificate:

~~~powershell
keytool -printcert -sslserver repo.maven.apache.org:443 -rfc
~~~

Compare Subject, Issuer, SAN, and validity period. If the Issuer is an enterprise CA instead of a public CA, TLS inspection may be in place. Verify with the network/security team that this is an official proxy and obtain the root CA from a managed channel.

### Identifying the actual JDK and truststore used by Maven/Gradle

~~~bash
mvn -v
./gradlew --version
java -XshowSettings:properties -version
~~~

mvn -v and ./gradlew --version display the Java runtime of each build tool. Maven and Gradle might be using two different JDKs.

JSSE prioritizes the truststore specified via javax.net.ssl.trustStore. If unspecified, Java looks for jssecacerts and then cacerts in the running JDK. A custom truststore lacking public root CAs can cause connections to Central to fail even after adding an enterprise CA.

If the organization uses TLS inspection, install only the root CA provided by the security team and verify its fingerprint through an independent channel. Use a managed truststore containing both required public CAs and valid corporate CAs. Do not arbitrarily import a leaf certificate taken from a failing connection.

The truststore can be specified via -Djavax.net.ssl.trustStore and -Djavax.net.ssl.trustStoreType. For Maven, JVM options are commonly set via MAVEN_OPTS or Maven's JVM configuration file; for Gradle, systemProp.javax.net.ssl.trustStore can be used in gradle.properties. Protect the truststore and passwords; do not pass sensitive passwords directly on the command line or commit them to Git.

### Enabling TLS debug when needed

~~~bash
MAVEN_OPTS="-Djavax.net.debug=ssl,handshake,trustmanager" mvn -U -e -X dependency:resolve
~~~

For Gradle:

~~~bash
./gradlew --no-daemon -Djavax.net.debug=ssl,handshake,trustmanager --info dependencies
~~~

Debug output can be huge and contain environment/connection details. Enable it only during controlled reproductions, store logs in a restricted location, and redact before sharing.

Source: [Oracle — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html).
## 9. Checking mirrors and repository routing in Maven

Maven might not access the URL written in a POM because settings.xml declares an overriding mirror. Inspect effective configuration:

~~~bash
mvn help:effective-settings
mvn help:effective-pom
~~~

These two commands can display sensitive configuration data or internal URLs. Do not post raw output to public issues; redact before sharing.

Check:

- mirrors and mirrorOf: which repositories are replaced by a mirror.
- proxies: whether the proxy is active and has the right host/port.
- profiles and activeProfiles: which repository profiles are activated.
- repositories and pluginRepositories: dependencies and Maven plugins may use different repositories.
- server: whether credential IDs match the mirror/repository IDs requiring authentication.

Example mirroring Central through an internal repository manager:

~~~xml
<settings>
  <mirrors>
    <mirror>
      <id>company-maven-proxy</id>
      <name>Company Maven Repository Manager</name>
      <url>https://repo.example.net/repository/maven-public/</url>
      <mirrorOf>central</mirrorOf>
    </mirror>
  </mirrors>
</settings>
~~~

If the organization wants every repository to route through the repository manager, mirrorOf * can be used, but only if the manager is configured to proxy/host all necessary repositories. A global mirror can make project-specific or plugin repositories unreachable if the manager does not proxy them.

Maven selects one matching mirror for a repository; do not declare multiple mirrors expecting automatic failover by order. Mirror ID also affects how Maven selects credentials from servers.

Source: [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html) and [Settings Reference](https://maven.apache.org/settings.html).

## 10. Checking repository routing in Gradle

Gradle declares repositories by build scope. A project may have dependency repositories in repositories, plugin repositories in pluginManagement.repositories, or a pluginManagement block. Inspect both flows because plugins can fail to download before project dependencies are resolved.

Example direct Central repository:

~~~kotlin
repositories {
    mavenCentral()
}
~~~

Example internal repository manager:

~~~kotlin
repositories {
    maven {
        name = "companyMavenProxy"
        url = uri("https://repo.example.net/repository/maven-public/")
    }
}
~~~

When diagnosing, check:

- settings.gradle(.kts) and pluginManagement.repositories.
- dependencyResolutionManagement.repositories if the build uses centralized repository declarations.
- repositories in projects/subprojects.
- content filters, exclusive content, and repository order.
- Gradle init scripts in GRADLE_USER_HOME/init.d that may add or replace repositories.
- Proxy JVM properties and the JDK used by the Gradle daemon.

Run --info to observe repository requests and cache behavior; use --stacktrace to inspect exception causes. Do not use --refresh-dependencies as the first step for every network error: it forces the resolver to recheck metadata/artifacts and can generate extra traffic while Central or the proxy is rate-limiting.

## 11. Repository managers, caching, and outbound routing

Nexus Repository Manager or JFrog Artifactory can act as a proxy/cache for Maven Central. This model allows developers and CI to fetch the same artifacts from a single point inside the network, reducing repeated outbound Internet requests and providing a central place to control egress.

A well-operated configuration needs:

- Remote repository pointing to a canonical TLS endpoint of Central.
- Active caching that is not bypassed by other jobs/tools.
- Virtual/group repository including the remotes needed for builds.
- Reasonable timeout/retry rules; do not retry continuously when upstream returns errors.
- Outbound request logs traceable to clients/jobs without logging secrets.
- Firewall host/port allowlist managed by hostname and DNS/CDN policy.
- Monitoring of cache storage, upstream errors, and cache hit ratio.

Do not mirror all of Central by crawling or downloading the entire repository. Only proxy/cache artifacts genuinely needed for builds and runtime under terms of use. If you use a repository manager yet still receive 429s, check which tools bypass the manager: container builds, SCA scanners, SBOM generators, CI jobs, plugins, or developer machines.

Sonatype currently enforces consumption limits on high-volume traffic. 429 Too Many Requests often reflects aggregate traffic across an organization, NAT, VPN, CI provider, repository manager, or automated tools, rather than solely the failing build. Appropriate remediation is reducing unnecessary requests, caching, routing access through a repository manager, and fixing jobs with repeated downloads. Aggressive retries or changing IPs to evade limits can worsen the situation.

Source: [Sonatype Central — 429 Too Many Requests](https://central.sonatype.org/faq/429-error/) and [Central Status](https://central.sonatype.org/central-status/).

## 12. Reading HTTP codes and common symptoms

Do not conclude the cause solely from an HTTP code. Read the response body, hostname, request path, and timestamp to determine whether the response came from a proxy, repository manager, or Central.

| Symptom | Possible cause | Next check |
| --- | --- | --- |
| UnknownHostException | DNS cannot resolve hostname | Resolve-DnsName, nslookup, check internal DNS |
| Connect timed out | Firewall, route, NAT, proxy, or CDN unresponsive | Test-NetConnection, nc, curl -v |
| Connection refused | Target host/port not listening or wrong proxy host/port | Verify proxy endpoint and network policy |
| 401 Unauthorized | Repository manager or private repository requires credentials; server ID/credentials may mismatch | Check read permissions, server ID, and credentials in user settings; do not add credentials for public Central unnecessarily |
| 407 Proxy Authentication Required | Proxy requires authentication or credentials/protocol incorrect | Check Maven settings, Gradle properties |
| PKIX path building failed | JDK does not trust a CA in the certificate chain | Check JDK, truststore, TLS inspection, and system clock |
| 403 Use https://repo1.maven.org | Legacy hostname or unsupported TLS endpoint used | Switch to repo1.maven.org or repo.maven.apache.org |
| 403 Forbidden | Wrong endpoint, policy/abuse block, open proxy, or unexpanded URL placeholder | Read response body and full URL; check egress and build variables |
| 404 Not Found | Wrong GAV/path, version not yet published, or mirror lacks component | Check GAV, group path, classifier, and POM URL |
| 429 Too Many Requests | Aggregate traffic exceeded consumption threshold | Check egress, cache, repository manager, and bypassing tools |
| 5xx | Repository manager, CDN, or upstream service temporary failure | Check status page, manager logs, and retry with backoff |
| Checksum mismatch | Corrupted cache, incomplete download, or proxy altered content | Verify checksum upstream, inspect cache |

### Distinguishing 403, 429, and 407

- 407 is a proxy response when proxy authentication fails; it happens before the request to the repository completes.
- 401 usually comes from a repository manager/private repository requiring authentication; check server credentials and repository ID. It differs from a proxy's 407.
- 429 is a rate-limit/consumption signal. Find aggregate traffic; do not increase retries.
- 403 has multiple causes: legacy TLS endpoint, IP blocked for violating traffic, open proxy, policy block, or a build sending a URL with unexpanded placeholders. Read the body and URL to classify.

Sonatype clearly distinguishes 429 rate limits from 403 policy/abuse blocks. A 403 error does not automatically mean the publishing namespace or token is wrong; if the error occurs when downloading dependencies, inspect the Central consumer endpoint and egress first.

Source: [Sonatype Central — 403 Forbidden](https://central.sonatype.org/faq/403-error-central/), [429 Too Many Requests](https://central.sonatype.org/faq/429-error/), and [SSL Endpoints](https://central.sonatype.org/faq/ssl/).

## 13. Distinguishing dependency download errors from publish errors

A build may both download dependencies and upload a deployment. These two flows use different endpoints and configurations:

| Activity | Primary endpoint | Configuration to check |
| --- | --- | --- |
| Resolve dependencies | repo.maven.apache.org or repo1.maven.org, or internal mirror | DNS, outbound 443, proxy, TLS, mirror, repository manager |
| Upload/status deployment | central.sonatype.com Publisher Portal/API | Egress to Portal host, token, API endpoint, multipart/HTTP response |
| Check Central service | status.maven.org | Service status and incident notices |

If Maven downloads dependencies successfully but Portal upload times out, do not change the Central consumer mirror. Inspect connectivity to central.sonatype.com and the Publisher API separately. Conversely, if uploading works while dependency resolution fails, inspect the consumer repository or mirror.

When the network team creates an outbound allowlist, provide the list of FQDNs and ports according to actual flows. Do not assume opening repo.maven.apache.org:443 is sufficient for all plugins, Gradle distributions, or the Publisher Portal.

## 14. Repeatable diagnostic workflow

Use the same test artifact URL to compare across developer machines, CI runners, and repository managers:

1. Record the command, timestamp with timezone, destination hostname, and redacted URL path.
2. Check Central status at https://status.maven.org/.
3. Check DNS for the actual hostname.
4. Check TCP/443 directly or to the proxy per policy.
5. Run cURL with timeout and verbose output to inspect proxy, TLS, and HTTP response.
6. Check certificate issuer, SAN, validity, and system clock if TLS fails.
7. Run mvn -v or ./gradlew --version to identify the JDK in use.
8. Inspect Maven effective settings or Gradle repositories/init scripts.
9. If a repository manager exists, check its remote URL, cache, and upstream request logs.
10. Only after network and routing are verified should you investigate GAV coordinates, classifiers, metadata, or local caches.

Maven can enable verbose logging:

~~~bash
mvn -e -X -U dependency:resolve
~~~

Gradle:

~~~bash
./gradlew --stacktrace --info dependencies
~~~

Use Maven's -U or Gradle's --refresh-dependencies deliberately when suspecting stale metadata/cache; they can generate extra requests. Do not enable refreshes continuously while Central is returning 429 or while upstream is disrupted.

## 15. Gathering evidence to hand over to the network/platform team

A good report helps operations teams reproduce the error without needing credentials. Record:

- Start/end timestamps and timezone.
- Machine/runner, CI environment, JDK, Maven/Gradle version.
- Target hostname and port; no need to hard-code CDN IPs.
- DNS answer and TCP test results.
- Proxy hostname/port and whether TLS inspection is enabled; never send proxy passwords.
- Redacted HTTP status and response headers/body.
- Certificate Subject, Issuer, SAN, validity period, and fingerprint if TLS failed.
- cURL or Maven/Gradle commands with tokens, user info, and secrets removed.
- Egress IP/NAT/proxy path if the organization needs Sonatype to investigate 403/429.
- Central status result at the time of the error.
- Impact scope: one developer, one runner, one network, or all environments.

Sonatype recommends providing curl -v, traceroute, and egress IP information when investigating connectivity issues. The egress IP may be the IP of a NAT gateway, proxy, VPN, or hosted CI, not necessarily the build machine's IP. Never send settings.xml intact as it may contain credentials.

## 16. Practice exercise: layering a Maven dependency download failure

Suppose CI fails while downloading:

~~~text
https://repo.maven.apache.org/maven2/org/apache/maven/maven-core/3.9.9/maven-core-3.9.9.pom
~~~

Practice steps:

1. Check status.maven.org to see whether any service incident is reported.
2. Run Resolve-DnsName repo.maven.apache.org or nslookup.
3. Run Test-NetConnection repo.maven.apache.org -Port 443 on Windows.
4. Run curl.exe -Ivs --connect-timeout 10 --max-time 30 against the test URL.
5. If cURL reports a certificate error, check Issuer/SAN and the system clock.
6. Run mvn -v to identify Maven's JDK.
7. Run mvn -e -X dependency:resolve and inspect URL, mirror, and proxy.
8. If Maven fails while cURL succeeds, compare JVM truststore and proxy settings.
9. If both return 407, fix proxy authentication per network team guidance.
10. If 429 is returned, check aggregate traffic, caches, and jobs bypassing the repository manager.
11. Record findings in a secret-free incident report.
12. Mark the issue resolved only when the exact same artifact URL downloads through the actual build tool in the failing environment.

### Self-check questions

1. Why should DNS and TCP be checked before investigating the POM?
2. Which two Maven Central hostnames are supported for TLS?
3. Why does a successful curl test not prove the Java truststore also works?
4. In which file does Maven configure proxies, and what character separates nonProxyHosts entries?
5. Through which JVM system properties does Gradle configure an HTTPS proxy?
6. Why can proxy TLS inspection cause PKIX path building failed?
7. Why should certificate validation never be disabled as a “quick fix” for TLS errors?
8. How does mirrorOf=* affect repository and plugin resolution?
9. How does 429 differ from 403?
10. Why should tools bypassing the repository manager be checked when an organization receives 429?
11. How do consumer endpoints differ from the Publisher Portal?
12. Which details must be redacted before sending mvn -X or curl -v output to support teams?

## 17. Operational checklist before concluding a repository error

### Network and DNS

- [ ] Identified the exact hostname and URL actually called by the build tool.
- [ ] DNS resolves the hostname in the build environment.
- [ ] Outbound TCP/443 is permitted under network policy.
- [ ] Confirmed whether requests go directly or via proxy.
- [ ] Checked service status at status.maven.org.

### Proxy and TLS

- [ ] Proxy host/port/protocol match information provided by the network team.
- [ ] Proxy credentials are stored in user settings/secret manager, not committed.
- [ ] nonProxyHosts contains only hosts that genuinely need to bypass.
- [ ] Certificate SAN, Issuer, and validity have been verified.
- [ ] Runner system clock is accurate.
- [ ] Actual JDK used by Maven/Gradle has been identified.
- [ ] Truststore contains public roots and approved corporate CAs where needed.
- [ ] Certificate/hostname validation is not disabled, and curl -k is not used to bypass errors.

### Repository routing and HTTP

- [ ] Consumer uses a canonical Central TLS endpoint or properly configured internal mirror.
- [ ] Publisher Portal/API is distinguished from repository download endpoints.
- [ ] Maven mirrors, active profiles, pluginRepositories, and credential IDs have been checked.
- [ ] Gradle repositories, pluginManagement, init scripts, and content filters have been checked.
- [ ] Repository manager upstream URL, cache, and traffic bypasses have been checked.
- [ ] HTTP status/body was read to distinguish 403, 407, 429, 404, and 5xx.
- [ ] Retries are bounded and do not add load during rate limits.
- [ ] GAV/path/classifier is investigated only after confirming connectivity and routing.

### Incident evidence

- [ ] Saved timestamp, JDK/build tool versions, and failing environment.
- [ ] Saved DNS/TCP/TLS/HTTP results layer by layer.
- [ ] Logs have tokens, passwords, cookies, and proxy credentials removed.
- [ ] Egress IP/proxy path recorded if Sonatype investigation is needed.
- [ ] A concrete artifact URL is captured to reproduce the error.

## Official documentation

- [Sonatype Central — Central Status](https://central.sonatype.org/central-status/): checking service status, internal network incidents, and collecting curl/traceroute/egress evidence.
- [Sonatype Central — SSL Endpoints](https://central.sonatype.org/faq/ssl/): official TLS hostnames and handling legacy endpoints.
- [Sonatype Central — 429 Too Many Requests](https://central.sonatype.org/faq/429-error/): consumption limits, aggregate traffic, caching, and repository managers.
- [Sonatype Central — 403 Forbidden](https://central.sonatype.org/faq/403-error-central/): policy blocks, egress IP, bypassing traffic, and unexpanded URL placeholders.
- [Apache Maven — Configuring a Proxy](https://maven.apache.org/guides/mini/guide-proxies.html): proxy configuration and nonProxyHosts.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): proxies, mirrors, profiles, and server configuration.
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): mirrorOf and repository manager proxies.
- [Gradle — Networking with Gradle](https://docs.gradle.org/current/userguide/networking.html): HTTP/HTTPS/SOCKS proxies via JVM system properties.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): configuring proxies when downloading the Gradle distribution.
- [Oracle — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): truststores, certificate validation, and TLS debugging.
