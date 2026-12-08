# Maven Settings: proxies, nonProxyHosts, and Corporate Network Access

## 1. Context: Maven Fails to Download Dependencies After Joining the Corporate Network

A Maven project may compile normally at home yet fail in the office or corporate CI. The terminal reports errors such as `Could not transfer artifact`, `407 Proxy Authentication Required`, `Connection timed out`, or `PKIX path building failed`, even while a web browser can still open websites.

The cause does not necessarily lie in `pom.xml`. Maven must download **POMs, dependencies, plugins, and metadata** from repositories, while a corporate network may require traversing an HTTP proxy, internal DNS/VPN, a repository manager, or an organization-managed TLS certificate chain.

This lesson focuses on three skills:

1. Configuring `<proxies>` and `<nonProxyHosts>` in the right location in Maven `settings.xml`, understanding each field and which targets go through the proxy.
2. Distinguishing a **network proxy** from a **mirror/repository manager** and their respective credentials; configuring securely in enterprise environments.
3. Verifying a Java 17/JUnit 5 build with Maven and systematically diagnosing network failures without disabling TLS, leaking passwords, or bypassing security controls.

Examples target **Maven 3.9.x** and **JDK 17+**. Hostnames `proxy.corp.example` and `packages.corp.example` use example domains and are **not real servers**; when practicing, obtain real hostnames, ports, permissions, and URLs from IT or authorized infrastructure documentation. Do not guess or scan internal addresses.

## 2. Path Map of an Artifact Download

~~~text
                       mvn clean verify
                              |
                              v
                    Maven / Maven Resolver
                              |
            select repository per POM/settings
                              |
                        is there a mirror?
                      /          \
                    no            yes
                    |             |
                    v             v
          original repository   repository manager
                    |             |
                    +------+------+  
                           |
                  inspect target hostname
                           |
             does nonProxyHosts match?
                      /          \
                   yes            no
                    |               |
               direct connection    |
                                   v
                             enabled proxy
                                   |
                           target repository
                                   |
                    download dependency/plugin/POM
~~~

**Do not confuse the two layers:**

- **Repository/Mirror** determines **which host Maven contacts to fetch artifacts**. For example, all external repositories map to `https://packages.corp.example/repository/maven-public/`.
- **Proxy** determines whether the connection to that **chosen target host** goes directly or through an intermediary server, such as `proxy.corp.example:8080`.
- **`nonProxyHosts`** is the list of hostnames that **bypass the proxy**. It does not choose repositories, install certificates, or grant access to a hostname blocked by a firewall.
- **VPN/DNS/firewall/TLS** remain independent prerequisites. Even with a correct `settings.xml`, without the required VPN connection an internal repository can remain unreachable.

In many companies, IT's recommended approach is for Maven to use an **internal repository manager** (Nexus, Artifactory, or equivalent), while the repository server itself connects out to the Internet per infrastructure policy. Developer machines may then **need no direct Internet proxy** to download Maven dependencies, provided they can reach the internal repository.

## 3. Where Does Maven Read settings.xml?

Maven 3 has two common settings locations:

| Location | Scope | Commit to project Git? |
| --- | --- | --- |
| `<MAVEN_HOME>/conf/settings.xml` | Global settings for the installed Maven distribution | No; managed by machine/CI and system admins |
| `<USER_HOME>/.m2/settings.xml` | User settings for the user running Maven | **No**; may contain proxies, mirrors, and credentials |
| Project `pom.xml` | Build model, dependencies, plugins, project repositories | Yes, but **never place login credentials here** |
| `.mvn/maven.config` | Project-attached Maven CLI options | Safe options may be committed, never secrets |

When both global and user settings exist, Maven merges them; user settings generally takes precedence for configuration items of the same type. By default, user settings lives at `~/.m2/settings.xml` on Linux/macOS or the corresponding Windows user home directory.

Use `-s` to specify a different user settings file without modifying the POM:

~~~bash
mvn -s /path/to/corporate-settings.xml clean verify
~~~

On Windows PowerShell, for example:

~~~powershell
mvn -s "$HOME\.m2\settings.xml" clean verify
~~~

`-s` selects an alternative user settings file for that run; it **does not automatically disable global settings**. If you must specify global settings as well, `-gs` is available, though do not override IT-managed configurations improperly.

**Version difference:** Maven 4 also supports certain project settings at `.mvn/settings.xml` with specific restrictions; do not take Maven 4 rules and assume Maven 3.9 automatically reads user proxies from that path.

## 4. Standard proxies Syntax in settings.xml

### 4.1. A Readable, Editable settings.xml

Suppose the enterprise permits outbound traffic through HTTP proxy `proxy.corp.example` on port `8080`, without requiring proxy credentials for authorized machines. A **syntactically complete** file at `~/.m2/settings.xml` could be:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <proxies>
        <proxy>
            <id>corp-http-proxy</id>
            <active>true</active>
            <protocol>http</protocol>
            <host>proxy.corp.example</host>
            <port>8080</port>
            <nonProxyHosts>localhost|127.0.0.1|corp.example|*.corp.example</nonProxyHosts>
        </proxy>
    </proxies>
</settings>
~~~

This is a **configuration template** and cannot connect to the example hostname. Replace it with valid parameters provided by IT before testing in a real environment. If your company does not require a proxy, **do not add `<proxies>` merely because it appears in the lesson**.

Maven reads these properties inside `<proxies><proxy>`:

| Field | Meaning | Key point |
| --- | --- | --- |
| `id` | Unique identifier for the proxy entry | Distinguishes multiple proxy entries |
| `active` | Whether to use this proxy configuration | `true` to enable, `false` to disable; Maven uses an active proxy matching the protocol |
| `protocol` | Proxy protocol, e.g., `http` | **Does not mean** the repository URL must use HTTP |
| `host` | DNS name or IP of the **proxy** | Hostname only; do not include `https://` or `:8080` here |
| `port` | Port of the **proxy** | Integer, `8080` in this example |
| `username` / `password` | Proxy authentication, if required by proxy | Distinct from Maven repository accounts; see security section |
| `nonProxyHosts` | List of hostnames connected to directly without proxy | Uses `|` delimiter and wildcards like `*.corp.example` |

When an enterprise requires HTTPS through an HTTP proxy, many transports can use **HTTP CONNECT** to establish a TLS tunnel to the HTTPS repository. Do not downgrade repository URLs from HTTPS to HTTP to "match" `<protocol>http</protocol>`; support and authentication behavior depend on your proxy and Maven transport. Use the proxy configuration published by IT.

### 4.2. Multiple Proxies and the active Flag

A `settings.xml` file can contain multiple `<proxy>` entries, but that **does not mean Maven tries every proxy sequentially if one fails**. Per the settings model, when multiple entries are active, Maven evaluates proxies matching the protocol and may pick the first match. Do not enable competing proxies for the same protocol expecting automatic failover.

When moving between office and personal networks:

- At the office, use settings with the corporate proxy per IT docs.
- Outside the office, use settings without the proxy or set `<active>false</active>` for the unreachable proxy.
- You can maintain two separate settings files and switch via `-s`, rather than committing personal network configs into a repository.

An inactive proxy does not act as an "automatic backup configuration" for an active proxy.

## 5. nonProxyHosts: Avoiding Routing Internal Addresses Through an External Proxy

### 5.1. Hostname-Based Proxy Bypass List

Example:

~~~xml
<nonProxyHosts>localhost|127.0.0.1|corp.example|*.corp.example</nonProxyHosts>
~~~

Read this as:

- `localhost`: connections to this hostname bypass the proxy.
- `127.0.0.1`: connections to this loopback IP bypass the proxy.
- `corp.example`: matches that exact apex domain.
- `*.corp.example`: wildcard pattern matching subdomains like `packages.corp.example` or `git.corp.example`.

This is a **string of hostnames/patterns**, not a list of URLs. Do not put:

~~~text
https://packages.corp.example/repository/maven-public/
~~~

into `nonProxyHosts` expecting Maven to parse the scheme and path. Instead, use hostname `packages.corp.example` or an approved wildcard. Also do not use commas as the default separator if you want compatibility with Maven/JDK conventions: **the standard separator here is `|`**.

The `*` in `*.corp.example` is a hostname wildcard, not CIDR subnet syntax. Writing `10.0.0.0/8` in `nonProxyHosts` does not create an IP/subnet routing rule equivalent to a firewall or VPN. For specific internal IPs, check your transport behavior and list required hosts/IPs per operational guidance.

### 5.2. Do Not Confuse Excluded Hosts with the Proxy Host

`<host>proxy.corp.example</host>` is the **intermediary host**. `<nonProxyHosts>packages.corp.example</nonProxyHosts>` is the **destination host** Maven wants to reach directly.

If a mirror points to:

~~~text
https://packages.corp.example/repository/maven-public/
~~~

and `*.corp.example` is in `nonProxyHosts`, connections from Maven to **packages.corp.example** are expected to bypass the proxy (when the transport honors the rule). The machine must have DNS/VPN/routing and direct reachability to that host. If IT requires routing through the proxy to reach the internal repository, **do not put that hostname in `nonProxyHosts`**; real network policy dictates this.

### 5.3. Mistakes That Break the Rule

| Mistake | Possible outcome | Fix |
| --- | --- | --- |
| Putting a full URL instead of hostname | Pattern fails to match target hostname | Enter only host/pattern |
| Using commas instead of `|` | Pattern may not be split properly by transport/JDK | Use `|` |
| Writing only `*.corp.example` when `corp.example` must match too | Root domain may not match subdomain wildcard | Add `corp.example` as well |
| Excluding every hostname from proxy | Maven cannot reach Internet repositories when outbound is blocked | Exclude only hosts reachable directly |
| Setting `nonProxyHosts` to a CIDR subnet | Not a firewall subnet config | Use valid hostname rules or IT-managed network config |
| Target host was changed by a mirror to another domain | Rules for the old repository no longer apply | Check the host **after** mirror selection |
| Internal repository actually requires the proxy | Bypassing proxy causes timeout/connection refused | Follow network diagram and IT guidance |

**Study rule:** trace the path to the **final host Maven actually calls** before deciding whether it belongs in `nonProxyHosts`.

## 6. Distinguishing a Proxy from a Corporate Mirror/Repository Manager

Many companies forbid user machines from downloading directly from Maven Central; instead, they run an internal repository manager to cache artifacts, enforce policies, manage permissions, and unify sources.

A **network proxy** and a **repository mirror** are two distinct configurations:

- A proxy has `host` + `port`; it relays network connections.
- A mirror has `id` + `url` + `mirrorOf`; it replaces the **Maven repository address** Maven targets.
- A repository manager may proxy upstream repositories on the **server side**, which does not imply the Maven client needs `<proxies>` to reach the Internet.
- A single mirror can represent multiple repositories via a repository manager, yet the mirror does not "merge" backends itself; the repository manager performs that work.

### 6.1. Example settings.xml with Both Proxy and Mirror

Suppose IT provides:

- HTTP proxy: `proxy.corp.example:8080` for external access.
- Maven repository manager: `https://packages.corp.example/repository/maven-public/`, reachable directly over VPN/LAN.
- Policy: all remote repositories requested by Maven must use the internal mirror.

A **structurally complete** settings file:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <proxies>
        <proxy>
            <id>corp-http-proxy</id>
            <active>true</active>
            <protocol>http</protocol>
            <host>proxy.corp.example</host>
            <port>8080</port>
            <nonProxyHosts>localhost|127.0.0.1|corp.example|*.corp.example</nonProxyHosts>
        </proxy>
    </proxies>

    <mirrors>
        <mirror>
            <id>corp-maven</id>
            <name>Corporate Maven Repository Manager</name>
            <url>https://packages.corp.example/repository/maven-public/</url>
            <mirrorOf>external:*</mirrorOf>
        </mirror>
    </mirrors>
</settings>
~~~

Here, `<mirrorOf>external:*</mirrorOf>` matches **external** repositories, excluding localhost and file repositories; `<mirrorOf>*</mirrorOf>` is broader, fitting when infrastructure mandates all repositories go through one repository manager. `<mirrorOf>central</mirrorOf>` replaces only `central`. **Choose per IT policy**, rather than changing `mirrorOf` to work around an internal repository rejection.

Because the example mirror has hostname `packages.corp.example` and `*.corp.example` is in `nonProxyHosts`, Maven connects **directly** to the repository manager (assuming DNS/VPN allows), even while the Internet proxy remains declared. Without the mirror, when Maven reaches an external repository, that hostname normally will not match `nonProxyHosts` and may traverse the proxy.

**Note:** replacing a repository URL with a mirror does not guarantee the artifact exists there; the repository manager must allow or be able to fetch the needed dependency/plugin. If the mirror blocks a dependency by policy, that is an administrative decision, not a bug to bypass with random URLs.

### 6.2. Repository Authentication Lives in servers, Not proxy

If `https://packages.corp.example/...` requires an account, Maven looks up `<servers>` by **server id matching the active repository/mirror id**.

Example—**only an XML fragment added inside the `<settings>` element above**, when CI provides the corresponding environment variables:

~~~xml
<servers>
    <server>
        <id>corp-maven</id>
        <username>${env.CORP_REPO_USER}</username>
        <password>${env.CORP_REPO_PASSWORD}</password>
    </server>
</servers>
~~~

`corp-maven` in `<server><id>` must match `<mirror><id>corp-maven</id>` in this template. If a mirror has a different id, Maven will not attach credentials to the right server. `<servers>` authenticates against the **repository manager**, not against `proxy.corp.example`.

Maven supports `${env.NAME}` interpolation in `settings.xml`; environment variables **must actually be provided** to the Maven process, typically via a CI secret store or managed login mechanism. Never leave undefined variables in a file and assume username/password are valid.

## 7. Authenticated Proxies: username/password and Secret Protection

If the proxy requires authentication, the two relevant fields sit **inside the `<proxy>` element itself**:

~~~xml
<username>${env.CORP_PROXY_USER}</username>
<password>${env.CORP_PROXY_PASSWORD}</password>
~~~

This fragment belongs inside the corresponding `<proxy>`; it is **not a standalone `settings.xml`**. Variable names only illustrate how values are passed, with no real username/password included in the lesson.

Distinguish the two credential groups:

| Group | Configuration | Typically used for |
| --- | --- | --- |
| Proxy authentication | `proxies/proxy/username` and `password` | Answering proxy challenges, e.g., HTTP `407` |
| Repository authentication | `servers/server` with `id` matching repository/mirror | Answering repository manager challenges, e.g., `401` |
| VPN/SSO/network access | VPN client, device identity, corporate policy | Determining DNS/routing/reachability to internal infrastructure |
| TLS trust | Truststore/JDK or IT-issued CA mechanism | Validating server/proxy TLS certificate chains |

**Never put passwords in `pom.xml`, Git files, `.mvn/maven.config`, URLs containing `user:password`, or debug logs.** `settings.xml` is specific to a user or CI machine; restrict file read permissions and supply credentials from a secret store where allowed.

Maven 3 has a password encryption mechanism via `settings-security.xml` and encryption commands, yet **this does not fully replace a secrets management system**; Maven 3 docs emphasize that protection is insufficient against someone with read access to the relevant components. Do not invent dummy keys as examples, and never print passwords on the command line. For modern systems, use your organization's official secrets mechanism.

**Environment note:** environment variables are also sensitive data; on machines/CI with improper permissions, they can leak via logs, dumps, or process listings. Limit logging and never share output containing credentials.

## 8. Verifying Effective Settings: Do Not Guess from Filenames

### 8.1. Inspect Which Maven/JDK Is Invoked

~~~bash
mvn -version
~~~

This command shows Maven, Java, and runtime paths. However, it **does not prove Maven accessed a repository through the proxy**, because checking the version normally requires no artifact downloads.

### 8.2. Inspect Effective Settings

From a valid Maven project:

~~~bash
mvn -s /path/to/corporate-settings.xml help:effective-settings
~~~

Help Plugin has goal `effective-settings` to display settings after merging global and user settings. Check whether `proxies`, `mirrors`, `servers/id`, and `active` match expectations. By default, this goal **masks passwords**; **never enable `showPasswords=true`** and never paste full output onto public forums.

Note: the first invocation of `help:effective-settings` may also need to **download Maven Help Plugin from a repository**. If networking is broken, it can fail before printing effective settings. In that case check XML syntax, DNS/VPN, and proxy configuration first; do not treat the goal failing to run as proof `settings.xml` was ignored.

### 8.3. Try Downloading a Real Artifact Instead of Only Running validate

`mvn validate` can sometimes succeed **without network access** if no goal triggers downloads. To test repository connectivity with a real dependency, a common approach is:

~~~bash
mvn -B -ntp -U dependency:get -Dartifact=org.apache.commons:commons-lang3:3.14.0
~~~

`dependency:get` may need to download Maven Dependency Plugin itself plus the requested artifact, making it a closer test than `mvn -version`. **Yet if everything is already in the local cache, `BUILD SUCCESS` does not prove a fresh network call occurred.** Inspect artifact download logs when verifying actual network connectivity.

If using a custom settings file:

~~~bash
mvn -B -ntp -s /path/to/corporate-settings.xml -U dependency:get -Dartifact=org.apache.commons:commons-lang3:3.14.0
~~~

`-U` forces update checks per Maven policy (especially for SNAPSHOTs) without forcing re-downloads of every cached release; do not wipe all of `~/.m2/repository` to "test the proxy," as that destroys shared cache and can disrupt other work.

## 9. Runnable Java 17 + Maven Example to Test Plugin/Dependency Download Paths

Networking and `settings.xml` are the core focus of this lesson. This example provides **a small, runnable Maven project** so you can distinguish "Maven connecting to repositories at build time" from "the Java program running post-build."

Create the structure:

~~~text
network-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/network/NetworkBuild.java
    └── test/java/vn/example/network/NetworkBuildTest.java
~~~

### 9.1. Complete POM

File `network-demo/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>network-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The example selects JUnit for testing only. At runtime, the application **makes no HTTP calls**; networking is used by Maven to fetch dependencies/plugins during the build if not yet cached. A passing build proves the environment resolved artifacts under its current config, not that every host on the Internet is reachable.

### 9.2. Java Source

File `network-demo/src/main/java/vn/example/network/NetworkBuild.java`:

~~~java
package vn.example.network;

public final class NetworkBuild {
    private NetworkBuild() {
    }

    public static String message() {
        return "Maven network build OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

File `network-demo/src/test/java/vn/example/network/NetworkBuildTest.java`:

~~~java
package vn.example.network;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class NetworkBuildTest {
    @Test
    void returnsExpectedMessage() {
        assertEquals("Maven network build OK", NetworkBuild.message());
    }
}
~~~

Both files match package `vn.example.network` and compile under JDK 17. JUnit Jupiter 5 runs via Surefire Plugin.

### 9.3. Running Maven with Appropriate Settings

From the `network-demo` directory, **Linux/macOS**:

~~~bash
mvn -B -ntp -s "$HOME/.m2/settings.xml" clean verify
java -cp target/network-demo-1.0.0.jar vn.example.network.NetworkBuild
~~~

**Windows PowerShell**:

~~~powershell
mvn -B -ntp -s "$HOME\.m2\settings.xml" clean verify
java -cp target\network-demo-1.0.0.jar vn.example.network.NetworkBuild
~~~

If settings, JDK, repositories, and dependencies are valid, Maven finishes with `BUILD SUCCESS`, reporting **1 test** and 0 failures. The subsequent Java command prints **exactly**:

~~~text
Maven network build OK
~~~

If your corporate network blocks the example `*.corp.example` URLs, first replace `settings.xml` with real addresses issued to you. **The Java program does not need to call an internal service** to complete the exercise; simply build with Maven to verify artifact download routing.

### 9.4. Reading Logs to Identify Which Endpoint Maven Used

An initial build may show Maven downloading plugins and JUnit per configuration. When a mirror is active, Maven or debug logs typically indicate the repository was replaced by the mirror ID such as `corp-maven`. Download log formatting can vary by transport version, plugin type, and log policy.

If the build fails, separate three cases:

- Cannot resolve **plugins** (Compiler, Surefire, Dependency Plugin) before running code: does not imply Java code is wrong; inspect repository/mirror/proxy.
- Plugins download, but **dependencies** are not found: check artifact coordinates, versions, mirror permissions, and internal cache.
- Dependencies download, and compilation/tests fail: likely a Java/JUnit/POM issue, not network transport.

`settings.xml` used by Maven to download artifacts does not automatically pass an HTTP proxy to **the Java application you just built**. A Java program making its own HTTP calls needs its own client/JVM networking settings per the library used.

## 10. Analyzing Corporate Failures by Root-Cause Layer

| Symptom in Maven/terminal | Layer to check | Safe resolution |
| --- | --- | --- |
| `407 Proxy Authentication Required` | **Proxy** rejected authentication | Check host/port/protocol, IT-issued proxy account, SSO/proxy status |
| `401 Unauthorized` calling internal repository | **Repository manager** requires login | Check `<servers><server><id>` matches mirror/repository id, and account permissions |
| `403 Forbidden` from internal repository | Repository permissions or policy | Confirm account artifact permissions, check policy/quarantine with admins |
| `UnknownHostException: proxy.corp.example` | Proxy DNS, VPN, or wrong hostname | Check DNS/VPN and assigned hostname |
| `UnknownHostException: packages.corp.example` | Target repository DNS | Check mirror URL, VPN, internal DNS |
| `Connection timed out` | Routing/firewall, bad proxy bypass, or network drop | Trace actual path; confirm whether host belongs in `nonProxyHosts` or needs proxy |
| `Connection refused` | Service not listening on port, wrong proxy/host, policy | Verify port and endpoint status with IT |
| `PKIX path building failed` | TLS certificate chain/JDK truststore | Check corporate CA, server cert, and active JDK; never skip TLS verification |
| `SSLHandshakeException` | TLS protocol, certificate, or interception | Verify truststore/JDK and TLS proxy requirements with admins |
| `Could not transfer artifact` | Generic Resolver wrapper message | Read the **nested root cause**: 401, 407, DNS, timeout, TLS, or 404 |
| `404 Not Found` | Artifact/version absent from selected repository | Check groupId/artifactId/version, mirror, and repository manager rules |
| `429 Too Many Requests` | Repository/proxy rate limiting | Check limits/caching with IT; avoid rapid repeated queries |
| `502/503/504` from proxy/repo manager | Gateway or upstream service error | Check service status, contact admins, do not edit POM randomly |
| Maven runs offline and reports artifact unavailable | `-o` or `<offline>true</offline>` | Disable offline if policy permits; use a valid repository |
| Browser works but Maven fails | Browser uses PAC/SSO/truststore differing from Maven | Check Maven proxy and JDK; do not assume browser settings carry over |
| `mvn -version` works but `mvn test` hits network error | Version check downloads no artifacts | Test with a goal that actually resolves dependencies/plugins |

**HTTP codes 401/403 and 407 are helpful signals:** 407 usually comes from a **proxy**, whereas 401/403 from a repository manager reflects **repository** auth/permissions. Still inspect logs to confirm which hostname actually returned the code; an enterprise gateway can return status codes differently.

### 10.1. Controlled Debugging

When standard logs are insufficient, you can use `-e` (stack trace) or `-X` (debug) when permitted:

~~~bash
mvn -B -ntp -e clean verify
mvn -B -ntp -X dependency:tree
~~~

Do not run both just to generate huge logs; run the failing command and read the **first meaningful root cause**. Debug logs can expose internal hosts, local paths, properties, or sensitive metadata. **Never** post raw logs or effective settings containing infrastructure details publicly. Never pass `-DshowPasswords=true` to Help Plugin.

### 10.2. Simple Methodical Proxy Diagnosis

The first question when troubleshooting is: "Which **host** is Maven calling, and via which route?"

1. Confirm `mvn -version`, project name, and active `settings.xml`.
2. Check `<mirror>`: is the final repository host Maven Central or an internal repository manager?
3. Check whether that host matches `nonProxyHosts`. If yes, Maven expects a direct connection; if no, inspect the active/matching proxy.
4. Check VPN, DNS, and authorized network access; a browser using PAC may differ from Maven.
5. Classify HTTP auth, TLS, DNS, timeout, or 404 errors via the root cause in logs.
6. Change **one configuration item at a time**, re-run the smallest failing command, and compare.
7. If the enterprise manages proxies/CAs/repository managers centrally, file a support ticket with IT using **secret-redacted** details.

Never treat temporarily bypassing the proxy or switching repositories to unapproved URLs as a permanent "fix."

## 11. SSL/TLS and Internal Certificates: Do Not Disable Security to Build

A common situation is Maven connecting to the hostname yet reporting:

~~~text
PKIX path building failed: unable to find valid certification path to requested target
~~~

This usually indicates the JVM running Maven does not yet trust the certificate chain of the repository or corporate TLS interception proxy. **It is not a sign to switch all URLs from HTTPS to HTTP.**

Responsible remediation:

- Identify **which JDK** runs Maven via `mvn -version`; IDEs and terminals may use different JDKs/truststores.
- Inspect the HTTPS endpoint and organization-issued certificate chain; if an internal CA is used, obtain certificates/truststores from **official sources**.
- Ask IT how to configure the truststore for your JDK/Maven or CI image. For some JVM setups, system properties `javax.net.ssl.trustStore` and `javax.net.ssl.trustStorePassword` may be passed, though their location and handling must comply with organizational security policy.
- After properly updating the truststore, re-run an artifact-downloading command and verify the original error is gone.

**Avoid** adding flags that disable certificate validation (such as "insecure/allowall" transport flags), installing CAs from unverified sources, or passing truststore passwords in source code or terminal history. Such practices can mask MITM attacks and violate enterprise security policies.

## 12. Browser Proxy, HTTP_PROXY, MAVEN_OPTS, and Maven Settings Are Not the Same

Four places frequently cause confusion:

1. **Browser or OS-issued PAC proxy:** can dynamically pick a proxy per URL. Maven runs inside a JVM, and its transport **does not automatically inherit the same browser/PAC setup**.
2. **Environment variables like `HTTP_PROXY`/`HTTPS_PROXY`/`NO_PROXY`:** some CLIs read them directly, yet do not assume every Maven transport/JDK interprets them like `curl` or `git`.
3. **`MAVEN_OPTS` or `.mvn/jvm.config`:** holds **JVM flags for running Maven**, such as heap size or Java system properties. Some Java networking clients read `http.proxyHost`/`https.proxyHost`, but support and precedence with Maven Resolver depend on the transport; this is **not the default replacement for `settings.xml`**.
4. **`settings.xml`:** the officially documented Maven mechanism for selecting proxies/mirrors and repository credentials. This is the right starting point when troubleshooting plugin/dependency downloads.

If your company supplies a PAC URL or browser proxy script, **do not paste the PAC URL into `<proxy><host>`**. Maven needs the hostname and port of an actual proxy or an organization-supported integration mechanism. If a proxy uses complex NTLM/SSO schemes, Maven docs note NTLM support **is not guaranteed as a standard path**; ask IT for a supported connection/transport rather than guessing auth workarounds.

Likewise, configuring a proxy in Maven to download dependencies **does not mean** a Java app launched via `java -jar` or a forked test JVM automatically inherits all Maven HTTP proxy settings. Each process or HTTP client library may require separate configuration.

## 13. CI, Docker, and Safe Team Workflows

Across an engineering team, standardize **how settings are provisioned** rather than committing a settings file containing network info and secrets.

### 13.1. On Developer Machines

- Use user settings at `~/.m2/settings.xml` following provided guidance.
- Use the internal mirror/repository manager when required by company policy.
- Use VPN/DNS/certificates properly and protect settings file read permissions.
- Never commit `.m2`, passwords, or exported logs containing internal info to Git.

### 13.2. On CI Runners

CI should provision JDK, Maven/Maven Wrapper, and **runner-specific valid settings**, with credentials from a secret store. Example build command on a Unix runner after infrastructure creates the settings file at an internal path:

~~~bash
./mvnw -B -ntp -s "$HOME/.m2/settings.xml" clean verify
~~~

The command above **does not create settings itself**; it only references an existing file. A container has a different `HOME`, DNS, network proxy, and truststore than a developer's laptop; copying a POM into a container without supplying appropriate settings/JDK/network causes predictable failures.

In CI, verify:

- Repository URLs and `mirrorOf` match policy, never hitting Maven Central directly when an internal repository manager is mandated.
- Internal repository hosts belong in `nonProxyHosts` **only when the runner is permitted direct access**; never assume from a laptop config.
- Proxy credentials, repository credentials, and certs/truststores come from secure secret channels with restricted access.
- Settings files are never baked into released Docker images, artifacts, or build logs.
- Logs end with `BUILD SUCCESS` and tests actually execute, rather than skipping tests to mask network failures.

### 13.3. Testing Per Environment

| Environment | Common connection type | Distinction to verify |
| --- | --- | --- |
| Laptop at home | Direct Internet or VPN | Active corporate proxy causing timeouts when off VPN |
| Laptop on corporate LAN | Proxy or internal repository manager | Which hosts are bypassed via `nonProxyHosts` |
| CI on internal network | Internal repository manager/CA | Whether settings and truststore are mounted/attached to the runner properly |
| Cloud CI | Egress proxy, tunnel, or approved repository gateway | Firewall, DNS, CA, and access policies differ from internal machines |
| Container build | Isolated network namespace/Home/JDK | Host `~/.m2/settings.xml` does not automatically exist inside the container |

Never blindly copy one laptop network configuration to every runner. Each environment must conform to its corresponding proxy/repository/credential policy.

## 14. Self-Check Practice Exercises

### Exercise A — Reading a Proxy Configuration

From the XML in Section 4, answer: what is the proxy hostname? What port? Is host `packages.corp.example` excluded from the proxy by `nonProxyHosts`? Does `repo.maven.apache.org` match that pattern? Explain using hostnames rather than just saying "internal" or "external."

**Guidance answer:** proxy `proxy.corp.example:8080`; `packages.corp.example` matches `*.corp.example`; `repo.maven.apache.org` does not match that pattern. The final route still depends on mirrors and real proxy/transport capabilities.

### Exercise B — Combining Mirror and Proxy

Read the settings in Section 6 and trace the path when Maven searches for JUnit from Maven Central. Because `mirrorOf=external:*`, the repository request redirects to `packages.corp.example` in this model; if that host is in `nonProxyHosts`, Maven connects directly, **without needing the Internet proxy** for that connection (under the lesson's infrastructure assumption).

If IT says the internal repository **must** go through the proxy, what would you change? Adjust the bypass rule for the internal host per IT instructions; **do not** alter `mirrorOf` or weaken TLS arbitrarily.

### Exercise C — Two Types of Accounts

In a scenario where both the proxy and mirror require login, identify the two places holding the corresponding credentials. Explain why `<server><id>corp-maven</id>` matches the mirror ID but does not replace the proxy's username/password.

### Exercise D — Maven Build with Dependencies

Set up `network-demo` and run `mvn clean verify` using settings appropriate for your network. Inspect `target/network-demo-1.0.0.jar`, test reports, and application stdout. Then describe: which step may need Internet/repository access? Does running `java -cp` need a proxy in this example?

### Exercise E — Distinguishing Errors

Given four errors—`407`, `401`, `UnknownHostException`, and `PKIX path building failed`—map each to its typical layer: proxy auth, repository auth, DNS/VPN, and TLS trust. State one grounded check or change for each case, avoiding "try disabling SSL" or "wipe the entire cache."

### Exercise F — Understanding nonProxyHosts Values

Try two paper scenarios (no changes to real corporate networks required):

1. An internal mirror host is directly reachable. `nonProxyHosts` should match that hostname.
2. An internal mirror host must go through the proxy per IT. `nonProxyHosts` **should not** match that hostname.

Explain why a configuration that works on network A can fail on network B.

### Exercise G — Analyzing Validity of a Build Test

`mvn validate` returns `BUILD SUCCESS` in a project with a populated cache. Can you conclude the proxy works? **No.** Describe a test requiring Maven to resolve an artifact/plugin and explain its limitation: if artifacts are already cached, success still does not prove a fresh network request occurred.

## 15. Completion Checklist and Takeaways

You have mastered this topic when you can explain without looking at notes:

- Where Maven 3.9's `settings.xml` lives (user home or Maven installation) and why credentials must not be committed to POMs.
- `proxies/proxy` contains `id`, `active`, `protocol`, `host`, `port`, and optional authentication.
- `nonProxyHosts` uses **hosts/patterns**, separated by `|`, supporting hostname wildcards; it is not a URL list, firewall rule, or CIDR subnet.
- Mirrors choose the **target repository**; proxies route the **connection** to that target; `nonProxyHosts` can allow mirrored hosts to connect directly.
- `<servers>` stores repository credentials by ID, distinct from proxy credentials.
- Browser/PAC, `HTTP_PROXY`, Maven settings, JVM networking, and VPN are not automatically a single unified configuration.
- `407`, `401/403`, DNS timeouts, and PKIX errors belong to different layers and require different checks.
- How to use `help:effective-settings`, controlled build logs, and an actual dependency-downloading goal for verification; caching limits what a single build proves.
- Keeping HTTPS and CA validation compliant with corporate policy; never disabling TLS or leaking secrets/internal logs.
- Running `network-demo` and separating Maven downloading build dependencies from the compiled Java app running afterward.

The real goal is not "forcing Maven past the corporate network at all costs," but **following the authorized repository/proxy route, preserving security, and using evidence to isolate the right failure layer**.

## 16. Official Maven Documentation

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): settings structure, `proxies`, `servers`, `mirrors`, settings paths, and environment variable interpolation.
- [Apache Maven — Configuring a Proxy](https://maven.apache.org/guides/mini/guide-proxies.html): `active`, `protocol`, proxy authentication, `nonProxyHosts`, and NTLM notes.
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html): `mirrorOf`, `*`, `external:*`, and internal repository managers.
- [Apache Maven — Configuring Maven](https://maven.apache.org/configure): distinguishing `settings.xml`, `MAVEN_OPTS`, `.mvn/jvm.config`, and configuration methods.
- [Apache Maven Help Plugin — effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html): displaying effective settings with password masking enabled by default.
- [Apache Maven 3 — Password Encryption](https://maven.apache.org/guides/mini/guide-encryption.html): Maven 3 password encryption mechanism and security limitations.
