# Configuring Proxies, TLS, and Diagnosing Repository Connection Errors in Gradle

## 1. Why Does Gradle Fail to Download Dependencies Even When a Browser Can Access the Network?

Gradle needs network access at multiple stages: downloading the **Gradle distribution** if the Wrapper does not have it yet, looking up **plugins** for build scripts, fetching application **dependencies**, downloading **Java toolchains** when configured, and **publishing** artifacts to a repository. On corporate networks, connections may have to traverse HTTP/HTTPS proxies, centralized authentication systems, firewalls, internal DNS, or TLS inspection appliances.

Therefore, messages like `Could not resolve ...` or `Could not GET ...` are merely **symptoms**. The true root cause could be:

- Gradle has no proxy configured even though the browser uses a proxy/PAC.
- The proxy requires authentication (HTTP **407**) while the Maven repository has different login credentials (HTTP **401/403**).
- Gradle is running on a JDK that does not trust an internal CA certificate, resulting in `PKIX path building failed`.
- The repository address is wrong, DNS cannot resolve it, the service is down, or the connection times out.
- Plugins are looked up in **plugin repositories**, yet you only configured **project dependency repositories**.
- The Gradle Wrapper has not finished downloading the distribution, so build scripts have not executed at all.
- The dependency is missing from the repository or offline cache, rather than a TLS or proxy issue.

The goal of this lesson is to **configure and diagnose at the right layer**, rather than "fixing" issues by disabling TLS checks, switching to unencrypted HTTP, putting passwords in source, or blindly wiping the entire cache.

After this lesson, you should be able to identify which phase a connection is failing in, configure JVM proxies via `gradle.properties`, understand `http.nonProxyHosts`, distinguish JDK truststores from repository credentials, use network and Gradle commands to isolate the cause, and build safely in CI.

## 2. Connection Map of a Gradle Build

~~~text
Terminal / CI
     |
     +--> ./gradlew / gradlew.bat
     |      |
     |      +--> Wrapper bootstrap:
     |             services.gradle.org or distribution mirror
     |             (when distribution is not yet in Gradle User Home)
     |
     +--> Gradle JVM / Daemon
            |
            +--> settings.gradle(.kts)
            |      +--> pluginManagement.repositories
            |      |       -> Gradle Plugin Portal / Maven plugin mirror
            |      +--> dependencyResolutionManagement.repositories
            |              -> Maven Central / internal repository
            |
            +--> build.gradle(.kts)
            |      +--> plugins { ... }
            |      +--> repositories { ... } (if permitted by project)
            |      +--> dependencies { ... }
            |
            +--> task publish
                   -> Target Maven repository (artifact upload repo)

Machine / JDK -> Proxy (if needed) -> TLS / CA -> Repository server
~~~

**A network error does not necessarily originate where you are looking in the build script.** If the terminal stalls right at "Downloading ... gradle-...-bin.zip", the Wrapper is trying to download the Gradle distribution; editing `repositories { mavenCentral() }` in `build.gradle.kts` will not help. If the error says "Plugin ... was not found", inspect plugin repositories. If the error comes from `compileClasspath` or `runtimeClasspath`, inspect dependency repositories and the coordinates themselves.

### 2.1. Four Destinations to Keep Separate

| Connection | Where Declared / Checked | When It Occurs |
| --- | --- | --- |
| **Wrapper distribution** | `gradle/wrapper/gradle-wrapper.properties`, `distributionUrl`, Wrapper's network/JVM | Before the Gradle runtime is ready, if distribution is uncached |
| **Gradle plugin resolution** | `pluginManagement { repositories { ... } }` in `settings.gradle.kts`; sometimes plugins on buildscript classpath | When Gradle resolves plugins |
| **Project dependency resolution** | `dependencyResolutionManagement.repositories` in settings or project `repositories`, per repositories mode | When a classpath/configuration is resolved |
| **Publishing/upload** | `publishing { repositories { ... } }` or dedicated publish plugin | When upload/publish tasks execute |

Proxies and TLS operate at the **network/JVM layer**, potentially affecting multiple connection types simultaneously; **repository credentials and repository blocks**, by contrast, belong to each specific operation and do not substitute for one another.

## 3. Proxies in Gradle Are JVM Proxies

Gradle primarily uses standard **Java system properties** for HTTP/HTTPS proxy access. These are not the same thing as `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY` read by some command-line tools (like `curl`) or other runtimes. You cannot assume that configuring a proxy in your browser, OS, or terminal makes the Gradle JVM behave identically.

Typical JVM keys:

| Java system property | Role |
| --- | --- |
| `http.proxyHost` | Proxy host for HTTP |
| `http.proxyPort` | HTTP proxy port |
| `https.proxyHost` | Proxy host for HTTPS |
| `https.proxyPort` | HTTPS proxy port |
| `http.proxyUser` / `http.proxyPassword` | HTTP proxy credentials in supported environments |
| `https.proxyUser` / `https.proxyPassword` | HTTPS proxy credentials in supported environments |
| `http.nonProxyHosts` | Hosts to connect to directly, bypassing proxy; used for both HTTP and HTTPS per documented Java/Gradle config |
| `socksProxyHost` / `socksProxyPort` | SOCKS proxy if infrastructure uses that mechanism |

**Common pitfall:** even for HTTPS, Gradle uses the name `http.nonProxyHosts` (not `https.nonProxyHosts`) for the proxy bypass list. Hosts in the list are typically separated by `|` and can use wildcards such as `*.corp.example`.

Do not treat every proxy as identical: forward proxies, reverse proxies, transparent TLS inspection proxies, SOCKS, and corporate VPNs can behave differently. Ask your network team for the **proxy host, port, authentication method, bypass domains, HTTPS inspection certificate, and DNS path** rather than guessing values.

## 4. Configuring Proxies in Gradle User Home

Gradle supports setting Java system properties in `gradle.properties` using the `systemProp.` prefix. For machine- or user-specific settings, place them in **`GRADLE_USER_HOME/gradle.properties`**, outside the source repository.

### 4.1. Corporate Network Example

Suppose infrastructure provides a proxy named `proxy.corp.example` on port `8080` and requires direct connections to certain internal hosts. Example **`GRADLE_USER_HOME/gradle.properties`**:

~~~properties
# Example host/port; must be replaced with provided values.
systemProp.http.proxyHost=proxy.corp.example
systemProp.http.proxyPort=8080

systemProp.https.proxyHost=proxy.corp.example
systemProp.https.proxyPort=8080

# Note: HTTPS also uses http.nonProxyHosts.
systemProp.http.nonProxyHosts=localhost|127.*|*.corp.example
~~~

`proxy.corp.example` is an illustrative placeholder, not a public working proxy. Only use real values supplied by your network team.

Meaning:

- The Gradle JVM uses the declared proxy for HTTP/HTTPS when the protocol and network client honor those system properties.
- Hosts matching `http.nonProxyHosts` connect **directly**, so a real network/DNS route must exist for direct access. If internal hosts still must traverse the proxy, do not put their hostnames into the bypass list.
- Internal hosts like `repo.corp.example` may use the proxy or bypass it depending on architecture; there is no rule that "internal always bypasses".

**Do not commit this snippet** into the project's `gradle.properties` if the proxy only applies to one office or CI. Hardcoding an office proxy in source can prevent laptops outside the corporate network from building.

### 4.2. Distinguishing Three Similar-Looking Locations

~~~text
project/
├── gradle.properties                 # Root project Gradle properties
├── .gradle/                          # Project-local state, NOT User Home
└── gradle/wrapper/...

<GRADLE_USER_HOME>/
├── gradle.properties                 # Machine/user configuration
├── caches/
├── daemon/
└── wrapper/dists/
~~~

The default Gradle User Home is typically `~/.gradle` (Linux/macOS) or the corresponding user profile on Windows; it can be overridden with `GRADLE_USER_HOME`. In multi-project builds, Gradle only honors `systemProp.*` in the **root project `gradle.properties`** when reading project properties; putting `systemProp.https.proxyHost` in `subproject/gradle.properties` does not behave as users often expect. Use user-level properties or the root project file as appropriate.

If using a committed root file solely to describe the build environment, **never place proxy passwords, sensitive usernames, or private keys** inside it. Avoid sharing the entire User Home directly since it also stores caches and logs.

### 4.3. Do You Need to Configure Both HTTP and HTTPS?

If endpoints are all HTTPS, `https.proxyHost`/`https.proxyPort` is the main part. However, some builds or redirects may use HTTP; setting both per organizational specs ensures consistency. Never "fix" a TLS certificate error by switching an HTTPS repository to HTTP; connections to repositories and artifacts must stay protected.

A proxy server at `proxy.corp.example:8080` is not necessarily an HTTPS server itself; it is usually an HTTP proxy performing **CONNECT** tunneling to the HTTPS host. Do not turn the host into a URL or prepend `https://` to `https.proxyHost`, as the property generally expects a **hostname**, not a full URL.

## 5. Proxy Authentication Differs from Repository Authentication

A request going through a proxy may pass **two separate authentication layers**:

~~~text
Gradle client
   |
   |  Proxy-Authorization (if required by proxy)
   v
Forward proxy
   |
   |  Authorization (if required by repository)
   v
Maven repository
~~~

Responses that help identify which layer responded:

| Code | Likely Responder | Common Meaning |
| --- | --- | --- |
| **407 Proxy Authentication Required** | Proxy | Missing/wrong proxy credentials or invalid auth scheme |
| **401 Unauthorized** | Repository/origin server | Missing/wrong repository credentials, or wrong auth scheme |
| **403 Forbidden** | Repository/gateway/ACL | Reached a server but access is denied; sometimes a policy block |
| **404 Not Found** | Repository/mirror | Wrong artifact/plugin path, missing item, or system hides unauthorized resources |
| **429 Too Many Requests** | Gateway/server | Rate limited; apply policy-compliant backoff |
| **502/503/504** | Gateway/proxy/origin | Upstream error, maintenance, or gateway timeout |

Do not infer blindly from HTTP status codes alone: corporate proxies or repository managers may rewrite or mask errors. Rely on sanitized response headers, target URLs, system docs, and server logs accessible to authorized staff.

### 5.1. Proxy Credentials

The Gradle Networking Guide documents Java system properties such as:

~~~properties
# Path: GRADLE_USER_HOME/gradle.properties
systemProp.https.proxyHost=proxy.corp.example
systemProp.https.proxyPort=8080
# If the proxy requires login, supply these keys
# from managed user/secret storage:
# systemProp.https.proxyUser
# systemProp.https.proxyPassword
~~~

This is a **key-name reference**, not a complete file with credentials. Never write real passwords in examples, docs, source, or screenshots. If credentials must live in user-level properties, protect file read permissions, apply least privilege, and rotate them regularly. Some proxies use NTLM/SSO/Kerberos or custom policies that plain username/password cannot satisfy; consult your network team for supported configuration.

### 5.2. Repository Credentials

For private Maven repositories, use Gradle's Credentials API rather than embedding tokens in URLs:

~~~kotlin
import org.gradle.api.credentials.PasswordCredentials

repositories {
    maven {
        name = "corpReleases"
        url = uri("https://maven.corp.example/repository/releases")
        credentials(PasswordCredentials::class)
    }
}
~~~

This is a **snippet for `build.gradle.kts`**, requiring a real Maven endpoint and access rights. Gradle looks up project properties by repository identity such as `corpReleasesUsername` and `corpReleasesPassword`; real values can be supplied from user-level `gradle.properties` or `ORG_GRADLE_PROJECT_corpReleasesUsername`/`ORG_GRADLE_PROJECT_corpReleasesPassword` environment variables in CI.

**`https.proxyUser`/`https.proxyPassword` do not replace `corpReleasesUsername`/`corpReleasesPassword`.** If the network returns 407, check the proxy; if the repository returns 401/403, check repository credentials and permissions.

Never turn on full HTTP header logging just to "see if the password was sent". A secret appearing in logs is a security incident to remediate, not a diagnostic success.

## 6. Where Are Repositories Declared: `pluginManagement` and `dependencyResolutionManagement`

Even a flawless proxy config cannot rescue a build looking in the **wrong repository**.

Gradle separates plugin repositories from dependency repositories. In multi-project builds or centralized setups, configure **`settings.gradle.kts`**:

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "repository-network-demo"
~~~

- `pluginManagement.repositories` is where plugins declared in `plugins { ... }` are resolved, especially external plugins.
- `dependencyResolutionManagement.repositories` is where **application/library dependencies** are centrally fetched.
- `RepositoriesMode.FAIL_ON_PROJECT_REPOS` forbids projects from adding repositories outside centralized settings. When using it, do not add `repositories { mavenCentral() }` again in `build.gradle.kts`; Gradle will fail due to repository policy, **not a network error**.
- If a project uses `PREFER_PROJECT` or `PREFER_SETTINGS`, repository precedence changes; check the actual settings file.

`java` and `application` are built-in Gradle core plugins and do not need the Gradle Plugin Portal to download separate plugin binaries. Third-party plugins, by contrast, require plugin repositories and plugin markers distinct from regular Maven dependencies.

### 6.1. Distinguishing Plugin URLs from Module URLs

A message such as:

~~~text
Plugin [id: 'some.plugin', version: 'x.y'] was not found
~~~

is not necessarily a proxy failure. The plugin ID/version might be wrong, the plugin marker might be missing from declared repositories, or an internal repository might not mirror the Plugin Portal. If the error is:

~~~text
Could not resolve org.example:library:1.0
~~~

check the classpath configuration, project `repositories`, and whether the repository actually holds that module/version. If the error happens in the `publish` task, the upload target is the **publishing repository**, not automatically the download repository.

**Never swap `pluginManagement` with project `repositories` or vice versa** when isolating failures.

## 7. What Is TLS and How Do Proxies Affect HTTPS?

TLS (Transport Layer Security) encrypts connections and verifies server identity via digital certificates. For HTTPS, the JVM checks at least these aspects:

- Does the certificate chain trace back to a **trusted CA**?
- Does the hostname in the URL match the certificate's **SAN (Subject Alternative Name)**?
- Is the certificate still valid, issued for the right purpose, and accompanied by the proper intermediate chain?
- Do client and server (or TLS inspection appliance) share a supported TLS protocol/cipher suite?
- Does the proxy connection establish a CONNECT/tunnel or TLS interception in line with policy?

**HTTPS through a standard forward proxy:**

~~~text
JVM (Gradle)
   |
   | CONNECT repo.maven.apache.org:443
   v
Forward proxy
   |
   | TCP tunnel
   v
TLS handshake with repo.maven.apache.org
   |
   v
Maven Central
~~~

If an organization performs **TLS inspection**, the proxy may terminate TLS and issue a certificate for the repository hostname signed by an **internal CA**. In that case, browsers may succeed because they trust the internal CA in the OS/browser trust store, whereas Gradle's JDK does not yet trust that CA. Result: `SSLHandshakeException` or `PKIX path building failed`.

**Never fix this with "trust all certificates".** Disabling hostname verification, installing a custom no-op `X509TrustManager`, or downgrading URLs to HTTP eliminates endpoint verification, opening the build to man-in-the-middle attacks and artifact tampering.

## 8. JDK Truststore: When Needed and How to Configure Safely

Java uses a **truststore** to hold CAs/certificates trusted for TLS. Many JDKs use the default `cacerts` truststore, though exact paths, contents, and OS trust store integration vary by vendor/JDK/setup.

If a repository uses a valid public certificate, a sufficiently recent JDK normally already trusts its CA. When using an internal CA or TLS inspection, obtain the **official CA certificate** from your security team and verify its trust path. Never import random certificates scraped from an untrusted error page, and never blindly accept certificates of unknown origin.

### 8.1. Prefer a Dedicated Truststore Over Modifying System-Wide `cacerts`

Suppose security provides a verified PEM file `corp-root-ca.pem` via a trusted channel. Use JDK `keytool` to **create a dedicated truststore**:

~~~bash
keytool -importcert \
  -alias corp-root-ca \
  -file corp-root-ca.pem \
  -keystore gradle-truststore.p12 \
  -storetype PKCS12
~~~

On PowerShell, run as a single line:

~~~powershell
keytool -importcert -alias corp-root-ca -file corp-root-ca.pem -keystore gradle-truststore.p12 -storetype PKCS12
~~~

The command will prompt for confirmation and/or a password depending on the JDK and keystore state. Verify the certificate fingerprint against what your security team provided **before trusting it**. Never put private keys into a truststore meant solely for server verification. Truststores contain public certificates; store passwords and file read permissions must still follow security policy.

You can inspect the imported certificate:

~~~bash
keytool -list -v -keystore gradle-truststore.p12 -storetype PKCS12 -alias corp-root-ca
~~~

This is a **local** inspection command and sends nothing over the network.

### 8.2. Pointing Gradle's JVM to the Truststore

Once you have a valid absolute path to the truststore, configure it via Java system properties in **`GRADLE_USER_HOME/gradle.properties`**:

~~~properties
# Linux/macOS example; must point to an existing local path.
systemProp.javax.net.ssl.trustStore=/home/developer/security/gradle-truststore.p12
systemProp.javax.net.ssl.trustStoreType=PKCS12
~~~

This is a **format example**: if the environment requires a password, supply/protect it per JDK guidelines and internal policy; avoid putting passwords on the command line or in committed files. Setting `javax.net.ssl.trustStore` to a missing file or wrong store type can break TLS trust even worse than before.

Alternatively, configure JVM arguments for the **Gradle Daemon** via `org.gradle.jvmargs` in user-level properties:

~~~properties
# Example: must be merged with the project's existing JVM args.
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8 -Djavax.net.ssl.trustStore=/home/developer/security/gradle-truststore.p12 -Djavax.net.ssl.trustStoreType=PKCS12
~~~

**Note:** overriding `org.gradle.jvmargs` can replace other existing JVM arguments; merge it carefully with existing settings. Never put passwords in visible command-line arguments or commit credential-bearing properties. If a truststore password is required, use an organizationally managed secret mechanism.

On Windows, you can use forward slashes where supported by the JDK/path, such as `C:/secure/gradle-truststore.p12`, to avoid escaping pitfalls in `.properties` files. Do not write literal `C:\some\path` without accounting for Java properties escaping rules.

### 8.3. The JDK Running Gradle Differs from the Java Toolchain Used to Compile

TLS errors while downloading dependencies occur in **the Gradle/Daemon JVM and its networking stack**. They are not fixed by changing `java.toolchain.languageVersion` on `JavaCompile`.

Check:

~~~bash
./gradlew --version
~~~

This command usually prints the Gradle and JVM versions. However, modern environments also have Daemon JVM criteria or `org.gradle.java.home`, meaning the launcher and daemon can use different JDKs. Verify which JDK actually runs the relevant task; do not look solely at `JAVA_HOME` or the JDK your IDE uses to compile Java.

After updating truststore, proxy, or daemon JVM settings, stop the daemon in a controlled way if needed so subsequent builds pick up the new configuration:

~~~bash
./gradlew --stop
./gradlew --version
~~~

`--stop` merely stops matching Gradle daemons; it does not delete source or caches. Avoid running it while another critical build is actively using those daemons.

## 9. Common `SSLHandshakeException` and PKIX Errors

| Exception Symptom | Primary Hypothesis | Reasonable Check |
| --- | --- | --- |
| `PKIX path building failed` | Missing trust anchor, missing root or intermediate CA, TLS inspection | Check actual chain and the truststore of the exact JDK |
| `unable to find valid certification path to requested target` | JVM cannot build a trusted certificate chain | Verify official CA source, intermediates, proxy environment |
| `No subject alternative names matching ...` | URL hostname does not match certificate SAN | Check hostname, reverse proxy, and server certificate |
| `certificate expired` / `NotAfter` | Expired certificate or wrong system clock | Check machine time and cert expiration; contact admin |
| `Received fatal alert: handshake_failure` | Protocol/cipher/client cert/SNI/inspection mismatch | Compare JDK, TLS versions, and server/proxy policies |
| `protocol_version` | Client and server share no common TLS version | Upgrade JDK/Gradle appropriately; fix server rather than enabling dangerous legacy TLS |
| `Connection reset` during handshake | Proxy/firewall closed connection or server/network issue | Check CONNECT, proxy logs, TCP path, TLS policy |
| `Remote host terminated the handshake` | Server/proxy closed handshake | Find root cause in proxy/JVM/server before changing code |

If a browser reaches the repository while Gradle fails, compare **the same hostname, proxy route, CA, account, and JDK**. Browsers and Gradle do not automatically share trust stores or proxy settings.

### 9.1. Should You Force a TLS Version?

JDK and Gradle have options for TLS versions, such as the Java property `https.protocols`, yet **you should not hardcode a fixed value arbitrarily**. JDK 17+ supports modern protocols per policy. If an old server only supports insecure protocols, upgrade or fix the server per security guidance rather than weakening protection for all dependency downloads.

In environments requiring TLS interception, ensure an approved internal CA, complete certificate chain, and active hostname validation.

## 10. Seven-Step Ordered Diagnostic Workflow

### Step 1 — Identify the Exact Failing Phase and Hostname

Read the error after **sanitizing sensitive data**. Note separately:

- Command run: `./gradlew --version`, `help`, `compileJava`, `test`, `publish`?
- Hostname: Gradle distribution, Plugin Portal, Maven Central, internal repo, or publishing server?
- Activity: wrapper download, plugin resolution, dependency resolution, upload?
- Deepest exception / HTTP status: `UnknownHostException`, `ConnectException`, `SSLHandshakeException`, 407, 401, 404...?
- Does it fail only in CI or also on a laptop? Are different VPNs/proxies involved?

Minimize shared information: never paste Authorization headers, proxy passwords, tokenized URLs, private keys, or full environment dumps into tickets.

### Step 2 — Distinguish Wrapper Errors from Gradle Runtime Errors

If Gradle cannot download the distribution yet, you may see:

~~~text
Downloading https://services.gradle.org/distributions/gradle-...-bin.zip
...
java.net.SocketTimeoutException
~~~

At this point, build scripts and project repositories **have not executed**. Check `distributionUrl` in `gradle/wrapper/gradle-wrapper.properties`, proxy/trust for the Wrapper's launching JVM, network access to the distribution host, or an organization-managed mirror.

`gradle-wrapper.properties` primarily specifies the distribution/version, not a place to store proxy passwords. Avoid putting credentials inside `distributionUrl` since this file is usually committed. For private distribution servers, the Gradle Wrapper has dedicated credential mechanisms, including properties scoped by hostname; consult official docs before using them.

If `./gradlew --version` succeeds while `./gradlew compileJava` fails downloading a module, the Wrapper succeeded; investigate dependency repositories next.

### Step 3 — Test DNS and TCP from the Exact Machine / CI Runner

Linux/macOS (commands depend on OS and installed packages):

~~~bash
# Query DNS (no password needed).
nslookup repo.maven.apache.org

# Check HTTP/TLS endpoint outside Gradle.
curl -I https://repo.maven.apache.org/maven2/
~~~

Windows PowerShell:

~~~powershell
Resolve-DnsName repo.maven.apache.org
Test-NetConnection repo.maven.apache.org -Port 443
curl.exe -I https://repo.maven.apache.org/maven2/
~~~

**Proper interpretation:**

- `Resolve-DnsName` or `nslookup` succeeding confirms only one aspect of DNS; it does not guarantee connectivity through a proxy.
- `Test-NetConnection` to a repository tests a **direct connection**; on networks forcing all traffic through a proxy, direct connection failures are completely normal.
- `curl` may read `HTTPS_PROXY`/`NO_PROXY` or a different OS CA store than the JVM. `curl` succeeding **does not prove** Gradle uses the same proxy or trusts the same CA.
- HTTP HEAD `-I` may be rejected by repositories (405/403) even when GET for valid artifacts works. Interpret DNS/TLS/status per endpoint policy rather than treating every non-200 as a Gradle failure.

Never run `curl -v` or dump HTTP headers into CI logs containing credentials without redaction.

### Step 4 — Verify Proxy Host/Port and Bypass List

Verify with the network team:

- Are `https.proxyHost`/`https.proxyPort` accurate and reachable?
- Does the proxy require authentication? Does it use NTLM/SSO where plain Java properties fall short?
- Does `http.nonProxyHosts` accidentally bypass a hostname that must traverse the proxy?
- Is the dev laptop on a VPN while the CI runner sits in another subnet?
- Is HTTPS inspection altering the certificate chain?

You can test **connectivity to the proxy host/port** instead of only probing the repository:

~~~powershell
Test-NetConnection proxy.corp.example -Port 8080
~~~

This is an illustrative command; substitute your actual proxy hostname. A successful TCP check shows only that the port is reachable, not that the proxy permits CONNECT to the repository or accepts your authentication.

### Step 5 — Separate TLS from Authentication

- `407`: investigate proxy credentials/policy; do not change Maven dependency versions.
- `401` or `403` from origin repository: check repo credentials, token permissions, path, HTTPS policy.
- `PKIX`: check the right JDK truststore, CA chain, TLS inspection. Do not switch to HTTP.
- `UnknownHostException`: DNS, VPN, proxy bypass/hostname.
- `Connect timed out` / `Read timed out`: network path, firewall, server load, proxy, timeout, DNS path.
- `404`: check artifact coordinates, plugin ID/version, and repository URL/context path before assuming a network error.

Change configuration only once you know which category the failure belongs to; never simultaneously alter proxy, JDK, repositories, and credentials, or you lose the ability to pinpoint the cause.

### Step 6 — Use Gradle Diagnostics Purposefully

~~~bash
# Prints Gradle/JVM; may download Wrapper if uncached.
./gradlew --version

# Checks general config; may not resolve app dependencies.
./gradlew help --stacktrace --console=plain

# Resolves graph of a configuration that actually has dependencies.
./gradlew dependencies --configuration compileClasspath --info --console=plain

# Requests Gradle to re-verify metadata/dynamic resolution.
./gradlew dependencies --configuration compileClasspath --refresh-dependencies --console=plain
~~~

If a project has no Java plugin, `compileClasspath` may not exist; select a real **resolvable** configuration in the project. `dependencies` inspects the graph and metadata, **without guaranteeing all JAR files are downloaded** if artifact files aren't needed yet. When you need to test actual file downloads, run `compileJava`/`run` on a test project with a valid dependency.

Useful flags:

| Flag | What It Helps With | What It Does Not Do |
| --- | --- | --- |
| `--stacktrace` | Shows exception cause chain | Does not fix network/TLS |
| `--info` | Adds Gradle-permitted resolution/HTTP logging | Does not guarantee all credentials stay safely hidden |
| `--debug` | Very verbose logging; use only when needed in trusted environments | Can expose endpoints/headers/sensitive details |
| `--refresh-dependencies` | Requests re-checking metadata and dependency state per Gradle rules | Does not change CAs/proxies/permissions; does not always wipe cached artifacts |
| `--offline` | Uses only cached dependency data to resolve where possible | Does not prove Internet is fixed; fails if cache is incomplete |
| `--stop` | Stops Gradle daemons so next run picks up new JVM settings | Does not wipe caches or fix cert errors |

**Recommended order:** start with `--stacktrace` and `--info`; use `--debug` temporarily only in secret-free environments, and inspect logs before saving or sharing. Avoid launching parallel debug runs that trigger rate limits or redundant downloads.

### Step 7 — Verify Output After Fixing One Layer at a Time

After adjusting **one** variable (proxy, bypass, JDK truststore, repository URL, credentials), re-run the exact failing task in the same environment. Record:

- Did Gradle resolve the plugin/dependency from the right host?
- Did it advance past 407/PKIX/timeout to a different error?
- Does the dependency graph contain the expected artifact/version?
- Does the error remain only in CI or also on personal machines?
- Were outputs built and did tests pass?

A build passing via `--offline` or relying on stale caches **is not sufficient** to conclude the new network path works.

## 11. Java 17+ Demo Testing Repository Connectivity with a Real Dependency

You can use a standalone **secret-free** project to isolate Maven Central resolution from a larger application. It requires a working Gradle Wrapper, a JDK 17+ compatible with that Gradle version, and network access to Maven Central (direct or via proxy).

Structure:

~~~text
repository-connectivity-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/main/java/example/Main.java
~~~

### 11.1. settings.gradle.kts

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = "repository-connectivity-demo"
~~~

### 11.2. build.gradle.kts

~~~kotlin
plugins {
    application
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}

application {
    mainClass.set("example.Main")
}
~~~

### 11.3. src/main/java/example/Main.java

~~~java
package example;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(StringUtils.capitalize("gradle repository"));
    }
}
~~~

In this project, the `application` plugin provides Java compile/runtime tasks, and Gradle will fetch `commons-lang3` from Maven Central if suitable data is not already cached.

Run on Linux/macOS:

~~~bash
./gradlew --version
./gradlew -q run --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat --version
.\gradlew.bat -q run --console=plain
~~~

When network/JVM/repositories work and the dependency resolves, the line printed by the program is:

~~~text
Gradle repository
~~~

Note: this demo does not print "proxy worked"; it only demonstrates that a Maven Central dependency was resolved and used successfully in the build. If the artifact was cached beforehand, the result **does not prove this run touched the network**. Run in a clean controlled test environment or inspect sanitized network/proxy logs when real network verification is needed.

### 11.4. Testing Offline Mode to Separate Cache from Network

After a successful build, run:

~~~bash
./gradlew -q run --offline --console=plain
~~~

If required dependencies/plugins/Gradle distribution are already cached, the build can continue succeeding. If the cache is incomplete, the command may report missing dependencies. This clarifies the role of caching, **does not replace online testing**, and does not prove proxy/TLS settings are valid.

Do not wipe the entire `~/.gradle/caches` just to test when an important build relies on the machine. You can use a separate authorized test Gradle User Home, while never copying real user credentials carelessly.

## 12. Guides for Specific Failures

### 12.1. `UnknownHostException`

Possible causes: wrong repository hostname, DNS resolver unaware of internal names, disconnected VPN, container/runner DNS differing from desktop, or misconfigured proxy bypass sending an unresolvable host directly.

Workflow:

1. Identify the exact hostname from the **redacted** error.
2. Run `nslookup` / `Resolve-DnsName` inside **the actual build environment**.
3. Check whether the client is actually connecting to the **proxy** or the **target host**.
4. Inspect `http.nonProxyHosts` and hostnames in repository settings.
5. Never fix by hardcoding IPs or disabling TLS hostname validation.

### 12.2. HTTP 407

Usually indicates the proxy has not accepted authentication.

1. Verify proxy host/port are accurate.
2. Check credentials/proxy auth scheme with infrastructure.
3. For NTLM/SSO, Gradle/JDK may need domain settings or helper configuration; consult the network team instead of embedding passwords in scripts.
4. Check whether CI runners are permitted to access the proxy.
5. Do not change `corpReleasesPassword` to fix `https.proxyPassword` when the error originates from the proxy.

### 12.3. HTTP 401 or 403 from a Repository

1. Verify the Maven server's context path URL and request method.
2. Confirm the token/username has download/publish rights on that specific repository.
3. Check the credentials API and property names matching the repository name.
4. Distinguish expired tokens, IP policies, and permission denied.
5. Never screenshot or paste URLs containing credentials when asking for help.

### 12.4. `PKIX path building failed`

1. Identify the JDK running Gradle, not just the compile JDK.
2. Inspect the endpoint's certificate chain **through the exact same proxy route**.
3. Check whether TLS inspection is active with an approved internal CA.
4. Add the trusted CA chain into a protected dedicated truststore, or fix the server to serve a complete intermediate chain.
5. Never disable verification, add `allowInsecureProtocol`, or downgrade HTTPS to HTTP.

### 12.5. Timeout / Connection Reset

1. Determine whether the timeout occurs during DNS, TCP connect, HTTP CONNECT, TLS handshake, or body download.
2. Inspect proxy/gateway logs, firewall ACLs, VPN, and service health.
3. Check whether the issue appears only in CI, under parallel builds, or on large artifacts.
4. Consider tuning timeouts/retries for the relevant component **after confirming the network path is valid**; raising timeouts does not fix credentials or CAs.
5. Never set infinite retries when servers return 401/403/407 or 404.

### 12.6. Plugin Resolution Fails While Dependency Resolution Works

1. Verify plugin ID/version.
2. Check `pluginManagement.repositories` in settings.
3. Confirm whether the organization mirrors the Gradle Plugin Portal/plugin markers.
4. If using init scripts or enterprise settings plugins, inspect repository policy.
5. Do not conclude Maven Central is completely blocked merely because one plugin is missing.

## 13. Gradle Wrapper Bootstrap: A Special Case

The Wrapper downloads the Gradle distribution **before** Gradle build scripts can be evaluated. It uses the URL configured in:

~~~text
gradle/wrapper/gradle-wrapper.properties
~~~

For example (structural illustration only):

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.0-bin.zip
~~~

The version in the URL **must match your project's Wrapper and environment policy**; never copy an arbitrary version into production just to work around a connection error.

When the Wrapper fails to download:

- Check Internet/proxy access to the distribution hostname (which may redirect).
- Check the Java/Wrapper JVM truststore and proxy system properties where the Wrapper supports them.
- If the enterprise uses an internal distribution mirror, configure the infrastructure-approved URL with checksum verification.
- For private distributions, use the Wrapper's official credential mechanism, preferring hostname-scoped properties to avoid leaking credentials to other hosts.
- Never embed tokens into a committed `distributionUrl`.
- Never disable checksums or URL/certificate validation just to get past an error.

Depending on Wrapper version, `gradle-wrapper.properties` may support `networkTimeout`, `retries`, and backoff; they help on slow networks but will not solve wrong CAs, proxy auth, or wrong hosts.

**Decision point:** if the failure happens during Wrapper bootstrap, reporting tasks like `dependencies` or `outgoingVariants` cannot run yet. Resolve the Gradle distribution download path first.

## 14. Gradle on CI/CD: Same Build, Different Network Environment

A project that works on a laptop can still fail on CI because:

- CI runners live in an isolated VPC/subnet with different DNS from dev machines.
- Proxies allow only specific IP ranges or service accounts.
- The runner's JDK/truststore differs from Java on a laptop.
- CI lacks private repository credentials or the corporate CA.
- A container image lacks host proxy settings, while local builds run directly on the host.
- CI caches may mask network errors temporarily until a cache miss causes a failure.

### 14.1. Designing CI Configuration

- **Non-sensitive proxy endpoint/port:** provide via runner/managed image config or job-level user Gradle properties; never hardcode one network's proxy in shared project source.
- **Proxy credentials:** provide from CI secret manager with proper scope and no log output. You may generate a job-scoped Gradle User Home file with restricted permissions and delete it with runner teardown; never upload it as a build artifact.
- **TLS trust:** install verified internal CAs into the truststore of the **JDK running Gradle** or build a job-specific truststore; never disable certificate verification.
- **Repository credentials:** use Gradle's repository credentials API and project properties from the CI secret store, separate from proxy credentials.
- **Isolation:** never run code from untrusted PRs in jobs holding privileged publishing/repository secrets; restrict permissions, token lifetimes, and scopes.
- **Caching:** cache only policy-approved directories; avoid uploading the entire Gradle User Home as it contains properties, daemon logs, init scripts, and sensitive metadata.
- **Logging:** `--info` or `--debug` can reveal network topology or sensitive details; review before posting logs to tickets/PRs.

### 14.2. Isolation Comparison Table

| Check | Laptop Succeeds, CI Fails | Evidence-Based Conclusion |
| --- | --- | --- |
| Same Wrapper version? | Different | TLS/runtime behavior may differ; standardize Wrapper |
| Same JDK running Gradle? | Different | Different truststore/CA/protocols; compare JVMs |
| Same proxy host/route? | Different | Inspect runner network policy |
| Same repository URL/settings? | Different | May resolve from a different mirror |
| Credentials supplied in the right step? | No | Fix secret scope/authorization; never hardcode |
| Does cache already hold artifact? | Laptop yes, CI no | Laptop may succeed even when network does not actually work |
| Same DNS/cert chain along actual route? | Different | Involve network/PKI team to trace connection path |

## 15. Security: "Quick Fixes" to Avoid

Never use these workarounds in production builds:

1. **Disabling TLS certificate validation** with a custom trust-all trust manager.
2. **Disabling hostname verification** when the URL hostname mismatches the certificate.
3. **Switching repositories from HTTPS to HTTP** or setting `allowInsecureProtocol = true` to dodge `PKIX`. Gradle requires explicit opt-in for insecure HTTP in certain contexts, yet opting in **does not fix** certificates and degrades security.
4. **Pasting proxy passwords into `build.gradle.kts`** or committed files.
5. **Embedding usernames/passwords/tokens in URLs** and recording those URLs in logs/metadata.
6. **Running `--debug` or `javax.net.debug` in pipelines with real credentials** and publishing raw logs. SSL traces can expose connection details, certificates, and metadata; handle per policy.
7. **Arbitrarily wiping Gradle caches or upgrading/downgrading TLS**: masks symptoms, increases downloads, or weakens security without solving root causes.
8. **Importing certificates without verifying fingerprints** from untrusted machines/websites.
9. **Disabling dependency verification/checksums** when suspecting a proxy/mirror altered files.
10. **Sharing one high-privilege publishing account across all dependency-reading builds**.

If a password or token ever leaks into logs or source, treat it as an incident: restrict access, revoke/rotate the credential, audit Git history/logs/artifacts/caches, and harden the pipeline to prevent recurrence.

## 16. Quick Decision Tree: From Error to Action

~~~text
Gradle cannot reach a repository?
  |
  +-- Stuck on Downloading gradle-...-bin.zip?
  |     -> Wrapper distribution, Wrapper proxy/CA, distributionUrl.
  |
  +-- Plugin not found / plugin resolution?
  |     -> pluginManagement.repositories + proxy/TLS + plugin ID/version.
  |
  +-- Could not resolve module?
  |     -> dependency repositories + coordinates + proxy/TLS + credentials.
  |
  +-- Publish/upload failed?
        -> publishing repository + permissions + network/TLS.

Then read the root cause:
  |
  +-- UnknownHostException
  |     -> DNS/VPN/wrong bypass.
  |
  +-- Connect timed out / connection refused
  |     -> TCP route, proxy host/port, firewall, server.
  |
  +-- 407
  |     -> Proxy authentication/policy.
  |
  +-- 401/403
  |     -> Repository credentials/permissions or gateway policy.
  |
  +-- PKIX / certificate / hostname mismatch
  |     -> JDK truststore, chain, CA, TLS inspection, SAN.
  |
  +-- 404 / artifact not found
  |     -> Repository path, dependency coordinates, version/plugin marker.
  |
  +-- 429 / 5xx
        -> Rate limit, proxy/upstream server, backoff/health.
~~~

When escalating to the network team, share the **target hostname, incident timestamp, redacted HTTP status/exception, Gradle version, JDK version, and route/proxy name**. Never send passwords/tokens/cookies or certificate private keys.

## 17. Practice Exercises and Answers

**Exercise 1.** A browser opens Maven Central, yet `./gradlew compileJava` throws `UnknownHostException`. Can you conclude Maven Central is down?  
**Answer:** not yet. The browser may use a different proxy/PAC than the JVM. Check hostname, DNS, VPN, JVM `https.proxyHost`, and `http.nonProxyHosts` from Gradle's own environment.

**Exercise 2.** An HTTPS proxy is at `proxy.corp.example` port 8080. Which properties should be used?  
**Answer:** `systemProp.https.proxyHost` and `systemProp.https.proxyPort` in the appropriate Gradle properties; the host is written as a hostname, not a full URL.

**Exercise 3.** To bypass the proxy for `localhost` and `*.corp.example` over HTTPS, should you use `https.nonProxyHosts`?  
**Answer:** no. Gradle/JVM uses `http.nonProxyHosts=localhost|*.corp.example` for both HTTP and HTTPS per documentation.

**Exercise 4.** Gradle receives HTTP 407, yet `corpReleasesUsername`/`corpReleasesPassword` are definitely valid. Is there a contradiction?  
**Answer:** no. 407 comes from the proxy; Maven repo credentials belong to a separate authentication layer.

**Exercise 5.** `PKIX path building failed` appears after TLS inspection is enabled. What is the legitimate fix?  
**Answer:** verify the chain and organization-issued CA, and update the truststore of the JDK actually running Gradle per policy; never skip TLS verification.

**Exercise 6.** `repositories { mavenCentral() }` is configured in `build.gradle.kts`, yet a plugin still reports not found. Why?  
**Answer:** plugin resolution uses `pluginManagement.repositories`, distinct from dependency repositories; also check plugin ID/version and plugin marker.

**Exercise 7.** `./gradlew --version` fails while downloading the Gradle distribution. Does editing `dependencies` help?  
**Answer:** no; Wrapper bootstrap runs before any build script is evaluated.

**Exercise 8.** `./gradlew run --offline` succeeds after the network is disconnected. Does that prove the new proxy config works?  
**Answer:** no. JARs/metadata may already be cached. Perform an online test per approved procedures.

**Exercise 9.** `curl -I` succeeds while Gradle hits a `PKIX` failure. What differs?  
**Answer:** `curl` may use the OS CA store and different proxy env vars, whereas Gradle uses its own JDK/truststore. Compare the exact route and trust root.

**Exercise 10.** After editing `gradle.properties`, an existing daemon behaves unexpectedly. What command restarts daemons cleanly?  
**Answer:** `./gradlew --stop` and re-run the task; this does not delete caches or source.

**Exercise 11.** Gradle reports `404 Not Found` for `org.sample:lib:99.0`. Should you import a new CA?  
**Answer:** usually no; TLS already succeeded enough to return an HTTP response. Check dependency coordinates/version, repository URL, and permissions.

**Exercise 12.** A team suggests switching HTTPS to HTTP to avoid certificate errors. Should you?  
**Answer:** no. Fix the certificate chain, CA/truststore, or hostname properly; HTTP exposes dependency contents to tampering.

**Exercise 13.** A CI runner differs from a laptop only in Java runtime. Why could TLS errors occur?  
**Answer:** different JDKs carry different trust anchors, protocols/ciphers, and security policies even with identical source and Gradle scripts.

**Exercise 14.** When should `--refresh-dependencies` be used?  
**Answer:** when suspecting cached metadata/artifacts do not match the current repository or dynamic/changing dependencies need re-checking; it does not fix DNS, proxy passwords, or CAs.

**Exercise 15.** Should you post an entire `--debug` log on a public issue for help?  
**Answer:** no. Debug logs can contain endpoints, headers, metadata, and sensitive information; collect only in an appropriate environment and redact before sharing.

## 18. Checklist for Putting Repository Config into Real Projects

- [ ] Distinguished Wrapper bootstrap, plugin resolution, dependency resolution, and publishing.
- [ ] Verified real repository hostnames/URLs and their corresponding repository scopes.
- [ ] Proxy host/port obtained from network team and configured for Gradle's JVM, not just the browser.
- [ ] If bypassing, `http.nonProxyHosts` includes only hosts genuinely reachable directly.
- [ ] Proxy authentication (407) is not confused with repository authentication (401/403).
- [ ] Secrets stay outside source and logs, managed with least privilege.
- [ ] TLS chain/SAN validated; internal CAs imported from trusted channels into the right JDK truststore.
- [ ] Never enabled trust-all, never disabled hostname validation, never switched repos to HTTP.
- [ ] Verified actual Gradle/JVM in use, especially differences between the Gradle daemon and Java toolchain.
- [ ] `--info`/`--stacktrace` used purposefully; sensitive logs never posted.
- [ ] Distinguished cache hits from real network connectivity; offline results never treated as online proof.
- [ ] CI runner and laptop compared across JDK, DNS, proxy, truststore, credentials, and repository URLs.
- [ ] Procedure in place to rotate credentials and audit caches/artifacts/logs if exposure ever occurs.
- [ ] During diagnosis, changed **one factor at a time** and re-ran the original failing command.

## 19. Official References

- [Gradle — Networking with Gradle](https://docs.gradle.org/current/userguide/networking.html): Java proxy system properties, HTTP/HTTPS, `http.nonProxyHosts`, and proxy authentication.
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): `gradle.properties`, `systemProp.*`, Gradle User Home, `org.gradle.java.home`, and system properties.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): `distributionUrl`, bootstrap, proxies, and private distribution credentials.
- [Gradle — Declaring Repositories](https://docs.gradle.org/current/userguide/declaring_repositories_adv.html): plugin repositories vs. dependency repositories.
- [Gradle — Centralizing Repository Declarations](https://docs.gradle.org/current/userguide/centralizing_repositories.html): `dependencyResolutionManagement` and `RepositoriesMode`.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): restricting permitted repository sets in builds.
- [Gradle — Supported Repository Protocols](https://docs.gradle.org/current/userguide/supported_repository_protocols.html): repository credentials and protocol access.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): metadata/artifact caching, offline, and refresh.
- [Gradle — Logging](https://docs.gradle.org/current/userguide/logging.html): `--quiet`, `--info`, `--debug`, `--stacktrace`.
- [Oracle Java — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html): truststores, TLS certificate paths, and JVM security properties.

**Summary:** to resolve repository errors, first identify **which connection** is failing (Wrapper/plugin/dependency/publish), then classify **network/proxy -> authentication -> TLS/CA -> URL/metadata/cache**. Put Java system properties in the right place, keep credentials out of source/logs, verify the truststore of the JDK running Gradle, and never trade dependency integrity for a temporary "green" build.
