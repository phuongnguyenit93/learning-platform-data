# Authentication, Proxy, TLS, and Mirror Blocking Errors in Maven Repository Access

## 1. Why Does a Single “Could not transfer artifact” Error Have Many Causes?

When Maven downloads dependencies, plugins, or metadata, messages like `Could not resolve dependencies`, `Failed to read artifact descriptor`, `Plugin resolution failed`, or `Could not transfer artifact` are usually only **high-level symptoms**. To fix them properly, read the root cause deeper in the log: repository ID, URL, HTTP status, or DNS/TCP/TLS/proxy exception.

Main symptom groups:

| Symptom in log | Target to inspect first | What not to do immediately |
| --- | --- | --- |
| `401 Unauthorized` | Repository/mirror credentials, token, server ID, origin binding | Disable SSL |
| `403 Forbidden` | Permissions, hosted repo policy, IP restriction, auth gateway | Demand blanket admin rights |
| `407 Proxy Authentication Required` | Corporate proxy, proxy username/password | Change Maven Central token |
| `PKIX path building failed` | CA chain, truststore of the JDK running Maven | Enable `ssl.insecure` |
| `SSLHandshakeException` | TLS protocol/cert, proxy interception, mTLS | Switch HTTPS to HTTP |
| `maven-default-http-blocker` | Maven 3.8.1+ blocks external HTTP | Delete the blocker |
| `UnknownHostException` | DNS, hostname, VPN/proxy | Delete all of `~/.m2` |
| `Connection refused/timed out` | Host, port, firewall, proxy, service | Edit Java source |
| `404 Not Found` | GAV, version, classifier, URL, mirror/repo content | Disable hostname validation |
| `429` / `503` | Rate limit, repository manager health, retry policy | Retry infinitely |
| `Failure was cached` | Local negative cache after prior failed download | Reset the whole machine |

One crucial rule: **an unreachable repo does not necessarily mean Maven Central is down.** Maven might actually be routed to an internal mirror, a proxy requiring authentication, an untrusted corporate CA in the JVM, or HTTP intentionally blocked by Maven.

This guide shows how to distinguish **repository authentication**, **proxy authentication**, **TLS certificate/handshake**, and **mirror policy** errors, then verify them via a safe workflow.

### Objectives

1. Understand the Maven resolution flow and plugin/dependency/deploy phases.
2. Read `settings.xml` with `servers`, `mirrors`, and `proxies`.
3. Distinguish 401, 403, 407, PKIX, 404, 429, timeouts, and blocked mirrors.
4. Configure mirror ID, `mirrorOf`, wildcards/exclusions, and credentials accurately.
5. Understand `maven-default-http-blocker` introduced in Maven 3.8.1.
6. Fix proxy/TLS via proper configuration without bypassing security checks.
7. Understand Maven 3.9+ native Resolver HTTP transport and Maven 3.10+/4 origin-scoped credentials.
8. Use `help:effective-settings`, `effective-pom`, `-U`, `-o`, and `-Dmaven.repo.local` purposefully.
9. Practice with a compilable Java 17/Maven/Commons Lang/JUnit project.
10. Run a Java 17 checker that validates only mirror/server IDs **without printing passwords**.
11. Build a triage checklist for CI, laptops, and repository managers.

## 2. How Does Maven Select the Repository URL?

A project with a POM and dependencies resolves artifacts in these steps:

~~~text
pom.xml / parent / Super POM / active profiles
              |
              v
repositories / pluginRepositories
              |
              v
settings.xml mirror selection
(a mirror can REPLACE repository ID and URL)
              |
              v
Maven Resolver transport / proxy rules
              |
              v
DNS -> TCP -> proxy CONNECT -> TLS/CA verification
              |
              v
HTTP authentication -> authorization -> artifact request
              |
              v
artifact .pom / .jar / maven-metadata.xml
              |
              v
Maven local repository cache
              |
              v
compile, test, package, install, deploy
~~~

An error occurring before `compile` should not be treated by editing Java code. If `maven-compiler-plugin` has not downloaded, there is no compiler to execute the build. If the `.pom` artifact descriptor returns 401, the JAR might exist, yet Maven cannot determine transitive dependencies.

### 2.1. Three distinct repository paths

| Configuration source | Purpose | Common confusion |
| --- | --- | --- |
| `<repositories>` | Download libraries and transitive dependencies | Thinking it is where the project deploys |
| `<pluginRepositories>` | Download Maven plugins/plugin dependencies | Adding a library to dependencies to fix a plugin error |
| `<distributionManagement>` | Choose target URL when running `mvn deploy` | Thinking `mvn install` needs upload credentials |

A Nexus/Artifactory server typically exposes a **group/proxy repo** for downloads and **hosted release/snapshot repos** for uploads. Inspect the **actual repo Maven uses** after mirror selection, not just the URL in the source POM.

### 2.2. Mirrors do not mean trying multiple URLs sequentially

Maven selects **only one matching mirror per repository**. When a `mirrorOf=*` mirror replaces Maven Central and vendor repos, it must be a repository manager containing all required upstreams or artifacts. If a mirror lacks a plugin, Maven does not automatically fall back to Maven Central to retry.

### 2.3. Plugin resolution and dependency resolution can follow different paths

If `mvn test` fails while downloading the Surefire Plugin, check mirrors and `pluginRepositories`. If it reaches compile and `commons-lang3` fails, check `repositories`, dependency GAV, and effective mirror. Network health cannot be inferred from `BUILD FAILURE` alone.

## 3. `settings.xml`: Locations, Precedence, and Secret-Bearing Sections

Common locations:

~~~text
Global settings:  ${maven.home}/conf/settings.xml
User settings:    ${user.home}/.m2/settings.xml
~~~

Maven merges global and user settings per the settings model; user settings generally take precedence on overlapping items. In CI, `HOME`, `JAVA_HOME`, and settings paths can differ completely from a laptop.

Commands to select settings files:

~~~bash
mvn -B -ntp -s /secure/path/settings.xml test
mvn -B -ntp -gs /secure/path/global-settings.xml test
~~~

`/secure/path/...` is only a placeholder. Do not use real production settings in sample labs with `.invalid` hostnames.

### 3.1. Complete settings template with no real secrets

Create `settings-corp-template.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">

    <mirrors>
        <mirror>
            <id>company-mirror</id>
            <mirrorOf>central</mirrorOf>
            <url>https://repo.example.invalid/repository/maven-public/</url>
        </mirror>
    </mirrors>

    <servers>
        <server>
            <id>company-mirror</id>
            <username>${env.REPO_READ_USER}</username>
            <password>${env.REPO_READ_TOKEN}</password>
        </server>
    </servers>

    <proxies>
        <proxy>
            <id>company-proxy</id>
            <active>false</active>
            <protocol>http</protocol>
            <host>proxy.example.invalid</host>
            <port>8080</port>
            <nonProxyHosts>localhost|*.corp.example</nonProxyHosts>
        </proxy>
    </proxies>
</settings>
~~~

**Special note:** `example.invalid` and `proxy.example.invalid` are **intentionally unconnectable** examples. The file is solely for learning structure and running the offline checker in section 11. To download dependencies via a corporate repository, replace hostnames with real HTTPS endpoints confirmed by administrators, supply tokens via a secrets manager, and activate the proxy if network policy requires it.

- Mirror `id=company-mirror` is the effective repository ID used for requests replacing `central`.
- `mirrorOf=central` means it replaces only the repository with ID `central`, not every private repo.
- `servers/server/id=company-mirror` must match the **mirror ID**, not just `central`.
- `password=${env.REPO_READ_TOKEN}` is environment interpolation, containing no literal token.
- Proxy `active=false` keeps it inactive in this template.
- `nonProxyHosts` uses the **pipe `|` character** as separator and supports `*` wildcards.

`servers` and `proxies` sit directly under `settings`, not nested inside a `profile`. Profiles hold repositories and activations, not server credentials at that level.

### 3.2. Why server ID is the key

| Repository used by Maven | `server` ID usually needed |
| --- | --- |
| Direct private repo `private-release-read` | `private-release-read` |
| Mirror `company-mirror` replacing `central` | `company-mirror` |
| Release deploy `distributionManagement.repository.id=company-release` | `company-release` |
| Staging deploy with `altDeploymentRepository=stage::url` | `stage` |
| Proxy requiring username/password | Use `proxies/proxy`, **not servers** |

Maven does not guess credentials from hostnames. Two IDs `Company-Mirror` and `company-mirror` must not be treated as equivalent. Having `server.id=central` while Maven requests `from/to company-mirror` can cause a 401 because credentials are not matched to the mirror.

### 3.3. Where to put tokens

- Store tokens in a CI secret store or a properly permissioned secrets manager.
- In `settings.xml`, use env references where supported by your Maven version.
- Never place tokens in POMs, Maven command lines, URL query strings, or public docs.
- Use read-only tokens for dependency/plugin downloads; separate write tokens for `mvn deploy`.
- In Maven 3, password encryption is only **obfuscation-grade** per official docs; it does not replace a secrets manager.
- Maven 4 introduces `mvnenc` and new encryption dispatchers, configured differently from Maven 3; do not blindly copy legacy encryption configs.

## 4. Reading `mirrorOf` and Determining Which Mirror Actually Wins

### 4.1. Selectors to remember

| `mirrorOf` | Scope |
| --- | --- |
| `central` | Exact repository ID `central` |
| `*` | All repo IDs match selector |
| `external:*` | Remote external repos, excluding localhost/file repos |
| `external:http:*` | External HTTP repositories, excluding localhost |
| `*,!internal-test` | Everything except ID `internal-test` |
| `external:*,!vendor` | External except `vendor` |
| `central,vendor` | The two listed IDs |

A `mirrorOf=central` mirror is not equivalent to `mirrorOf=*`. If an organization uses a catch-all mirror, it must actually proxy Central and all authorized vendor repos.

### 4.2. Precedence

Maven prioritizes an **exact repository ID match**, then chooses the **first declared mirror** among matching wildcards/selectors. Example:

~~~xml
<mirrors>
    <mirror>
        <id>special-central</id>
        <mirrorOf>central</mirrorOf>
        <url>https://repo.example.invalid/repository/central/</url>
    </mirror>

    <mirror>
        <id>all-repositories</id>
        <mirrorOf>*</mirrorOf>
        <url>https://repo.example.invalid/repository/all/</url>
    </mirror>
</mirrors>
~~~

This is a fragment for `settings.xml`. When Maven processes `central`, the exact mirror `special-central` wins. A repository `vendor` with no exact match is replaced by `all-repositories`. Maven **does not automatically try a second mirror** if the first selected mirror returns 404/401.

### 4.3. Whitespace and exclusions

In selector lists, write `*,!internal-test` rather than `!internal-test, *` with non-standard whitespace. Apache Maven warns that whitespace can prevent mirror selectors from matching as expected. When investigating, read the **literal** `mirrorOf` in effective settings, not just the mirror name.

### 4.4. Multiple mirrors do not form a repository manager

If you need Central, corporate hosted libs, and vendor packages, use a **repository manager** (Nexus/Artifactory) to expose a group/virtual repository with valid upstreams/permissions. Declaring multiple mirrors with `mirrorOf=*` does not make Maven merge them into a fallback list.

## 5. Maven 3.8.1: Blocking External HTTP by Default

Since Maven **3.8.1**, distributions ship with **maven-default-http-blocker** in global settings, using `external:http:*` and `<blocked>true</blocked>` to block external plaintext HTTP repositories. This is a supply-chain safeguard.

Abbreviated log example:

~~~text
Could not transfer artifact ...
from/to maven-default-http-blocker (http://0.0.0.0/):
Blocked mirror for repositories:
[old-vendor (http://old.example.invalid/maven, default, releases)]
~~~

`0.0.0.0` here is not a real repo host to ping. Maven uses the blocked mirror to prevent fetching artifacts over plaintext HTTP.

### 5.1. Where can the HTTP repo come from?

- Current project POM.
- Parent POM.
- An old published dependency POM declaring `repositories`.
- Plugin metadata or repository profile.
- Organizational settings/profile.

You may not see `http://...` in the currently open `pom.xml`. Find the repository ID/URL listed in the **nested error** and inspect the corresponding source POM/effective settings.

### 5.2. Proper fixes

1. If you control the HTTP URL in the POM, switch it to a **real HTTPS endpoint** supported by the publisher.
2. If it comes from an old dependency POM, prefer upgrading to a dependency version with updated metadata.
3. If the upstream POM cannot be changed yet, use an HTTPS mirror on an organization-trusted repository manager.
4. Verify TLS CA, mirror coverage, and permissions.
5. Rerun Maven with clean/isolated cache when needed to confirm it is no longer blocked.

**Do not** disable `blocked` or add HTTP exceptions just to turn a build green. If a legacy repo only offers HTTP, plan a migration or proxy it via a controlled repository manager instead of sending dependency traffic over external plaintext HTTP.

## 6. Proxy: `407` Is a Proxy Error, Not a Maven Repository Token Error

Corporate proxies often sit between Maven and remote repositories. Browsers may use PAC/SSO or a different certificate store than the JVM, so a browser downloading a URL **does not prove Maven can download it**.

### 6.1. Configuring proxy at the right level

~~~xml
<proxies>
    <proxy>
        <id>corp-outbound</id>
        <active>true</active>
        <protocol>http</protocol>
        <host>proxy.example.invalid</host>
        <port>8080</port>
        <username>${env.PROXY_USER}</username>
        <password>${env.PROXY_TOKEN}</password>
        <nonProxyHosts>localhost|*.corp.example</nonProxyHosts>
    </proxy>
</proxies>
~~~

This is a settings fragment; `.invalid` is unconnectable. Do not run with sample hostnames. Use `active=true` only when a real, authorized proxy exists. If the proxy requires no authentication, omit `username`/`password` rather than filling dummy credentials.

`nonProxyHosts` uses **`|`**, not commas. Patterns like `*.corp.example` can bypass the proxy for internal hosts when direct routing is allowed; misconfiguration causes timeouts.

### 6.2. Differences between 401, 403, and 407

- `401` is typically repository/gateway authentication; check `server.id` against the effective repo/mirror ID and token.
- `407` is typically proxy authentication, often occurring when the proxy handles HTTP `CONNECT` to an HTTPS repo; check `settings.proxies`.
- `403` may be a repository ACL or proxy policy; check response/correlation ID without exposing secrets.

Do not paste a `repo token` into `proxy.password` to fix a 407. The two systems normally have distinct identities and permissions.

### 6.3. Browser OK, Maven FAIL

Common differences:
- Browsers use the OS truststore; Maven uses the JDK truststore.
- Browsers use SSO/PAC; Maven uses `settings.xml` or JVM transport settings.
- Browsers hold login cookies/sessions; Maven Resolver does not use browser cookies.
- Browsers and Maven may use different DNS/proxy/VPN routes.

Therefore, debug using `mvn -version` and the actual runtime settings; do not rely on a browser screenshot.

### 6.4. NTLM, Kerberos, and special proxies

The Maven proxy guide notes that NTLM support varies by transport. Certain Java/Wagon-specific configurations handle special cases, but should not be treated as an “official universal fix”. If infrastructure mandates integrated auth, coordinate with IT/repository admins and use an officially supported route/proxy.

## 7. TLS and `PKIX path building failed`

Maven downloads artifacts over `https://` using the Java TLS stack. The JVM validates the certificate chain to a trusted CA, hostname, validity period, TLS version/cipher, and sometimes client certificates.

Typical log:

~~~text
javax.net.ssl.SSLHandshakeException:
  PKIX path building failed
SunCertPathBuilderException:
  unable to find valid certification path to requested target
~~~

### 7.1. Real-world causes

- Internal repository uses a corporate CA not yet trusted by the CI JDK.
- Corporate proxy intercepts/decrypts TLS and re-signs certificates with an internal CA.
- Server is missing an intermediate certificate or has a misconfigured chain.
- Expired certificate, hostname mismatch, or wrong machine clock.
- JDK is too old and lacks required CAs/protocols.
- Server requires a client certificate (mTLS) while Maven lacks a matching keystore.
- Incompatible TLS protocol/cipher due to server policy.

### 7.2. Identify the exact JDK running Maven

~~~bash
mvn -version
java -version
~~~

`mvn -version` reveals the JVM running Maven; IDE and CLI may point to different JDKs. In CI, record JDK vendor/version, base image, `JAVA_HOME`, Maven Wrapper version, and truststore path.

### 7.3. Safe fix: verified CA certificate

Security/IT must supply the CA certificate with a fingerprint verified over a trusted channel. Use `keytool` to inspect:

~~~bash
keytool -printcert -file /secure/path/company-ca.crt
~~~

After verifying the certificate fingerprint with admins, import it into a **dedicated truststore**:

~~~bash
keytool -importcert -alias company-ca -file /secure/path/company-ca.crt -keystore /secure/path/maven-truststore.p12 -storetype PKCS12
~~~

This command is illustrative and requires real CA and output paths; `keytool` may prompt interactively for a password. Never leave truststore passwords in shell history or public docs.

A custom truststore is passed to Maven via JSSE properties:

~~~text
javax.net.ssl.trustStore
javax.net.ssl.trustStoreType=PKCS12
javax.net.ssl.trustStorePassword
~~~

These can be supplied via `MAVEN_OPTS` or authorized CI runner/secret store configuration. If replacing the default truststore, ensure all trusted roots needed for **all** repositories remain present. Never import an unverified certificate just to “stop the red build”.

### 7.4. Truststore vs. keystore

- `trustStore` holds CAs that the JVM **trusts** when verifying servers.
- `keyStore` holds **client private keys/certificates** if the remote repo enforces mutual TLS.

mTLS may require:

~~~text
javax.net.ssl.keyStore
javax.net.ssl.keyStoreType=PKCS12
javax.net.ssl.keyStorePassword
~~~

Never send private keys to unauthorized individuals and never commit key material to POM/Git. Not every TLS error requires a client certificate.

### 7.5. Flags you should not use as a fix

Bypass flags such as `maven.wagon.http.ssl.insecure=true`, `maven.wagon.http.ssl.allowall=true`, `trustAll`, or `curl -k` are not recommended for release builds. They disable CA/hostname verification, increase the risk of accepting spoofed artifacts, and may **not even apply** to Maven 3.9+ native Resolver HTTP transport.

## 8. Maven 3.9+ Native HTTP Transport Differs from Wagon

Apache Maven switched the default transport from **Wagon** to **Maven Resolver native HTTP** starting in **Maven 3.9.0**. Many older blog posts mention `maven.wagon.http.*` options or `httpConfiguration` for `GET/HEAD/PUT`, which may no longer take effect as described under the native transport.

Maven documentation provides a property:

~~~bash
mvn -B -ntp -Dmaven.resolver.transport=native test
mvn -B -ntp -Dmaven.resolver.transport=wagon test
~~~

Use it to **compare behavior in an authorized debug environment**, not as a permanent fix for wrong tokens or untrusted certificates. `native` is the standard default in Maven 3.9+. When testing both transports, document the Maven release, proxy/timeout config, endpoint, and outcome; do not assume `wagon` is safer.

Different transports may alter warnings/logs/HTTP tuning, yet:
- `401` still requires valid credentials.
- `407` still requires proxy authentication.
- `PKIX` still requires a trusted CA and valid TLS.
- `maven-default-http-blocker` remains the security policy for external HTTP.

## 9. Maven 3.10+/Maven 4: Repository Origin Binding

Current Maven Settings documentation describes **credential origin** protection by scheme, host, and port starting in **Maven 3.10.0 and Maven 4.0.0**. Previously, server ID was the primary key; that created a risk where an untrusted dependency POM could declare the same ID with a different URL, tricking Maven into sending credentials to an unintended host.

### 9.1. When `server.id` matches yet tokens are still not sent

Check:
1. Maven version and `maven.repository.credentialScope`.
2. Effective repository/mirror ID.
3. Does the trusted origin of `server.id` match `scheme://host:port`?
4. Was the repository declared only in a POM (unknown to Maven when initializing settings) or in an active settings profile/mirror?
5. Has the destination been approved by IT/security?

### 9.2. `repositoryOrigins` with settings model 1.3.0

Maven 3.10+/4 supports declaring trusted origins in `settings.xml` schema 1.3.0:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.3.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.3.0
                              https://maven.apache.org/xsd/settings-1.3.0.xsd">

    <servers>
        <server>
            <id>private-repo</id>
            <username>${env.REPO_READ_USER}</username>
            <password>${env.REPO_READ_TOKEN}</password>
            <repositoryOrigins>
                <repositoryOrigin>https://repo.example.invalid</repositoryOrigin>
            </repositoryOrigins>
        </server>
    </servers>
</settings>
~~~

This is an **example specifically for Maven versions supporting the new schema**. Do not copy `repositoryOrigins` into a settings 1.2.0 file for older Maven. An origin consists only of `scheme://host[:port]`, without paths like `/repository/maven-public/` or queries. `.invalid` URLs remain placeholders.

### 9.3. `credentialScope`

Values per Maven Settings Reference: `origin` (default for the new mechanism), `strict`, and `id`. `strict` suppresses credentials when a trusted origin is unspecified; `id` reverts to legacy ID-based behavior and weakens protection. **Do not** set `-Dmaven.repository.credentialScope=id` merely to silence a 401 without verifying the destination and security. It is better to clarify the URL/origin, active settings profile, and allowed `repositoryOrigins`.

## 10. Java 17 Lab: Testing Repository Resolution via Maven

A minimal project suffices to confirm that **compile dependency** Commons Lang and **test dependency** JUnit are fetched by Maven through the right repository/mirror. It requires no Nexus/Artifactory or token to run on any machine with valid Maven Central access.

### 10.1. Project layout

~~~text
maven-repository-lab/
├── pom.xml
├── settings-corp-template.xml
├── src/
│   ├── main/java/dev/example/repo/RepoAccessMain.java
│   └── test/java/dev/example/repo/RepoAccessTest.java
└── tools/
    └── RepoRouteCheck.java
~~~

Requires JDK 17+, Maven 3.9.x, and ability to download artifacts/plugins from Central or a valid mirror. **Do not** pass `-s settings-corp-template.xml` to run the build while `repo.example.invalid` is present; it is only for the offline checker in section 11.

### 10.2. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>maven-repository-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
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
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Compiler Plugin uses `--release 17`. `commons-lang3` is needed by Java main; `junit-jupiter` with `test` scope is used in Surefire. Plugin versions are pinned to ease GAV lookup during download failures.

### 10.3. `RepoAccessMain.java`

~~~java
package dev.example.repo;

import org.apache.commons.lang3.StringUtils;

public final class RepoAccessMain {
    private RepoAccessMain() {
    }

    public static String message() {
        return "REPOSITORY OK: "
                + StringUtils.capitalize("maven");
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

Commons Lang's `StringUtils.capitalize` returns `Maven` for input `maven`.

### 10.4. `RepoAccessTest.java`

~~~java
package dev.example.repo;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class RepoAccessTest {
    @Test
    void showsExpectedMessage() {
        assertEquals("REPOSITORY OK: Maven",
                RepoAccessMain.message());
    }
}
~~~

One JUnit test method, one assertion. If Maven downloads the dependencies and builds cleanly, logs typically show:

~~~text
Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

This is the **expected result**, not a report of execution in the reader's environment.

### 10.5. Build and run main class

From the project root, using Maven settings with a working route to Central or mirror:

~~~bash
java -version
mvn -version
mvn -B -ntp clean test
mvn -B -ntp org.codehaus.mojo:exec-maven-plugin:3.6.4:java -Dexec.mainClass=dev.example.repo.RepoAccessMain
~~~

`exec-maven-plugin` must also be downloaded if uncached. Exact application stdout:

~~~text
REPOSITORY OK: Maven
~~~

Maven will also print `[INFO]`/`BUILD SUCCESS` logs. If the build fails during plugin download, that is a resolution/pluginRepository error; do not conclude the Java class is broken.

## 11. Offline Java Checker: Do Mirror/Server IDs Match?

Create `tools/RepoRouteCheck.java` inside the project. The program reads **one XML settings file**, looks for a literal `mirrorOf=central` mirror, matches it against `servers.server.id`, and prints proxy status. It **does not inspect password/token values and makes no network connections**.

This exercise distinguishes a static configuration check from a live network authentication test: `Matching server ID: YES` does not prove the token is valid, TLS is OK, the proxy is reachable, or repository permissions exist.

### 11.1. Complete Java 17 code

~~~java
import java.io.File;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;
import org.w3c.dom.Node;

public final class RepoRouteCheck {
    private RepoRouteCheck() {
    }

    private static Document readXml(String path) throws Exception {
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(
                "http://apache.org/xml/features/disallow-doctype-decl",
                true);
        factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(
                XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");
        return factory.newDocumentBuilder().parse(
                new File(path));
    }

    private static String value(Element parent, String name) {
        for (Node node = parent.getFirstChild();
             node != null;
             node = node.getNextSibling()) {
            if (node instanceof Element element
                    && name.equals(element.getLocalName())) {
                return element.getTextContent().trim();
            }
        }
        return "";
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            System.err.println(
                    "Usage: RepoRouteCheck <settings.xml>");
            System.exit(2);
        }

        Document xml = readXml(args[0]);
        Element root = xml.getDocumentElement();

        String mirrorId = "";
        boolean matchesCentral = false;

        var mirrors = root.getElementsByTagNameNS("*", "mirror");
        for (int i = 0; i < mirrors.getLength(); i++) {
            Element mirror = (Element) mirrors.item(i);
            if ("central".equals(value(mirror, "mirrorOf"))) {
                mirrorId = value(mirror, "id");
                matchesCentral = true;
                break;
            }
        }

        boolean serverFound = false;
        var servers = root.getElementsByTagNameNS("*", "server");
        for (int i = 0; i < servers.getLength(); i++) {
            Element server = (Element) servers.item(i);
            if (!mirrorId.isEmpty()
                    && mirrorId.equals(value(server, "id"))) {
                serverFound = true;
                break;
            }
        }

        boolean activeProxy = false;
        var proxies = root.getElementsByTagNameNS("*", "proxy");
        for (int i = 0; i < proxies.getLength(); i++) {
            Element proxy = (Element) proxies.item(i);
            if ("true".equalsIgnoreCase(value(proxy, "active"))) {
                activeProxy = true;
            }
        }

        System.out.println("Configured mirror ID: " + mirrorId);
        System.out.println("Mirror for central: "
                + (matchesCentral ? "YES" : "NO"));
        System.out.println("Matching server ID: "
                + (serverFound ? "YES" : "NO"));
        System.out.println("Active proxy in template: "
                + (activeProxy ? "YES" : "NO"));
        System.out.println("Credential values inspected: NO");

        if (!matchesCentral || !serverFound) {
            System.exit(3);
        }
    }
}
~~~

`DocumentBuilderFactory` enables namespace awareness and secure processing while disallowing DOCTYPE/external DTDs/schemas to prevent XML external entity access. It checks only literal `mirrorOf=central`; it **does not reimplement** Maven's full matching algorithm for `*`, exclusions, profiles, or user/global merging. `value` reads only direct children by local name, avoiding confusion with nested IDs.

### 11.2. Compile and run check

From `maven-repository-lab`, after creating `settings-corp-template.xml` per the template:

~~~bash
javac -d target/route-check tools/RepoRouteCheck.java
java -cp target/route-check RepoRouteCheck settings-corp-template.xml
~~~

**Exact stdout for the sample XML**:

~~~text
Configured mirror ID: company-mirror
Mirror for central: YES
Matching server ID: YES
Active proxy in template: NO
Credential values inspected: NO
~~~

If you edit the mirror `id` and forget the server, the checker prints `Matching server ID: NO` and exits with code `3`. It neither reads secret values nor attempts network connections. When CI merges settings from multiple sources/profiles, inspect effective settings using the Maven runtime itself rather than relying on the checker to declare the whole configuration valid.

## 12. Maven Debugging Workflow Without Leaking Credentials

### 12.1. Step 1 — capture GAV and root cause

Record:
- GAV of the failing `.pom`, `.jar`, `maven-metadata.xml`, or plugin.
- Effective repository ID/URL appearing after `from/to`.
- HTTP status code or TLS exception buried in `Caused by`.
- Maven phase running (`compile`, `test`, `deploy`...).
- JDK/Maven versions and the failing runner/laptop.

`Could not resolve` alone is insufficient to pick a fix.

### 12.2. Step 2 — read exact runtime versions

~~~bash
mvn -version
java -version
~~~

Maven may use a `JAVA_HOME` different from the shell or IDE `java` command. This is critical for `PKIX`/truststore issues.

### 12.3. Step 3 — inspect merged settings safely

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-settings -DshowPasswords=false -Doutput=effective-settings.xml
~~~

Maven Help Plugin defaults to `showPasswords=false`. The output file still contains URLs, proxy hosts, usernames, and internal details; **do not commit or share publicly**. This command also requires the Help Plugin to resolve. If the network is broken from the start and the plugin is uncached, the help command itself may fail; inspect settings XML offline and resolver logs instead of mistaking this for a new bug.

### 12.4. Step 4 — inspect effective POM and repository sources

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom -Doutput=effective-pom.xml
~~~

Check `repositories`, `pluginRepositories`, `distributionManagement`, parent POM, active profiles, and plugin GAVs. **Effective POM does not reflect mirror substitutions**; evaluate it alongside settings and real logs.

### 12.5. Step 5 — verify mirrors and credentials

Identify exactly which repositories `mirrorOf` matches and which mirror ID wins. For private downloads: `server.id` matches the effective repository/mirror ID. For deploys: `server.id` matches `distributionManagement.repository.id` or an alternate `repositoryId`. For newer Maven: verify trusted origins.

Do not use a write-privileged token to fix a read-only build when scopes can be separated.

### 12.6. Step 6 — proxy, DNS, and TLS

Check:
- Proxy host/port/protocol/active flag.
- Whether `nonProxyHosts` misroutes requests.
- Proxy 407 vs. repository 401.
- DNS/VPN/firewall from the runner.
- JDK truststore, certificate chain, TLS interception, validity, hostname.
- Maven 3.9 native transport vs. Wagon.

Browser/`curl` success is only a network signal, not proof that Maven's JVM shares the same truststore/auth. Never use `curl -k` to pretend TLS is fixed.

### 12.7. Step 7 — retry after fixing underlying issues

If Maven cached a failed resolution:

~~~bash
mvn -B -ntp -U clean test
~~~

`-U` forces updates for snapshots/missing artifacts per Maven policy; it **does not** bypass blocked mirrors, credentials, proxies, CAs, or hostname verification. Do not retry infinitely when the server returns `429`.

### 12.8. Step 8 — verify with an isolated local Maven cache

~~~bash
mvn -B -ntp -Dmaven.repo.local=./.m2-diagnostic clean test
~~~

`./.m2-diagnostic` is an isolated local repo. On first run with it, Maven must download plugins/dependencies. It reveals when a local build passed due to stale cache, though it does not grant permissions or invent repository URLs.

### 12.9. Step 9 — inspect dependency tree once access works

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.11.0:tree
mvn -B -ntp clean verify
~~~

If the resolution phase succeeds yet runtime throws `NoClassDefFoundError`, that points to scope/exclusions, no longer 401/PKIX.

### 12.10. Step 10 — reproduce on the actual CI runner

CI runners have different user homes, network policies, protected variables, and truststores than laptops. Do not rely on “my build is green” to conclude the repository manager is reachable from CI.

## 13. Offline Mode, Negative Cache, and 404 Errors

`-o` / `--offline` tells Maven to use only existing artifacts:

~~~bash
mvn -B -ntp -o test
~~~

An offline build `PASS` only proves the cache suffices for that workflow; it **does not prove remote repos are healthy**.

Maven can write `.lastUpdated` markers remembering failed artifact/metadata downloads. After fixing the route, `-U` can request an update. Do not wipe all of `~/.m2` as a first step because it wastes bandwidth, can destroy locally installed-only artifacts, and pushes CI toward rate limits.

### 13.1. Maven repository layout

Example:

~~~text
org.apache.commons:commons-lang3:3.17.0
    ->
org/apache/commons/commons-lang3/3.17.0/
    commons-lang3-3.17.0.pom
    commons-lang3-3.17.0.jar
~~~

`404` can be caused by a wrong `groupId`, `artifactId`, `version`, `type`, `classifier`, or Maven using a mirror lacking the artifact. Private repos may also return 404 to hide artifacts from unauthorized requests. Compare repository manager listings/policies and POM metadata rather than concluding solely from the HTTP code.

### 13.2. Repository policy

- Hosted release repos may reject SNAPSHOTs.
- Hosted snapshot repos do not hold immutable releases.
- Group/virtual repos may omit a hosted private repo.
- Proxy repos may be caching a 404/outage.
- ACLs may allow GET `.jar` yet block `.pom` or `maven-metadata.xml` due to misconfiguration.

When a `.pom` is missing, Maven lacks the full transitive dependency model; changing `scope` in the project POM is not a standard network fix.

## 14. Failure Scenarios and Fixes

### A. `401` because mirror ID differs from server ID

Settings declare `mirror.id=company-mirror`, `mirrorOf=central`, yet `servers.server.id=central`. When Maven actually requests `company-mirror`, align the server ID, check endpoint/credential scope, and verify trusted origin.

### B. `407` on CI while laptop works

CI has a different proxy/gateway; `settings.proxies` lacks auth or the token is missing. Inspect proxy, `nonProxyHosts`, and runner permissions; do not change the Central repository password.

### C. `PKIX` only happens after switching JDK

The new JDK uses a different truststore; the corporate CA is not installed or the server chain is incomplete. Compare CA fingerprints, fix server chain/runner truststore per policy.

### D. `maven-default-http-blocker` after upgrading Maven

An old dependency POM points to `http://old-vendor...`. Maven 3.8.1 blocks external HTTP. Upgrade the dependency/URL to HTTPS or use an authorized HTTPS repository manager; do not disable `blocked`.

### E. Browser accesses URL, yet Maven hits `SSLHandshakeException`

Browsers may use OS truststore/SSO/PAC while Maven uses JVM TLS; inspect Java runtime, mTLS, and proxy interception.

### F. Plugin download 404 while application dependency download OK

`pluginRepositories`, plugin GAV, or mirror rules may follow a different route from libraries; the repository manager may not proxy that plugin version. Inspect `from/to` and the plugin GAV.

### G. `mvn deploy` 403 while `mvn test` PASSES

The build has permission to read dependencies, yet lacks write permission on the hosted repository. Check `distributionManagement` and `settings.server.id` for the **write repo**, not the download token.

### H. Using `mirrorOf=*` but private vendor repo is invisible

The catch-all mirror does not include the vendor upstream. Fix repository manager group/virtual setup or official selector exclusions; do not add unauthorized public HTTP repos.

### I. Laptop cache masks the error

Laptop downloaded the JAR earlier; clean CI cache has to fetch from the repo and hits 401. Test with `-Dmaven.repo.local` in debug mode, checking settings and roles.

### J. Too many runners cause 429

Reduce concurrent requests, use a proxy repository/cache, apply backoff/jitter per response headers and repository policy. Do not blind-retry in a tight loop.

### K. Maven 3.10 `strict` suppresses credentials

The origin is not declared trusted even though ID matches. Check settings 1.3.0 `repositoryOrigins` and actual URL; do not switch to `credentialScope=id` to bypass the default.

### L. Native transport ignores legacy `maven.wagon.http.*`

Read the Resolver Transport Guide for Maven 3.9+. Testing `-Dmaven.resolver.transport=wagon` is solely a diagnostic isolation step; do not treat it as a substitute for fixing TLS or auth.

## 15. Checklist Before Closing the Ticket

- [ ] Have GAV, filename, repo ID, URL, and actual nested cause.
- [ ] Know whether the failure is in dependency, plugin, or deploy.
- [ ] Checked Maven and JDK versions from the exact runner.
- [ ] Verified user/global/`-s` settings.
- [ ] Inspected effective POM and effective settings within security boundaries.
- [ ] Identified the winning mirror, `mirrorOf`, and blocked/exclusions rules.
- [ ] `servers.server.id` matches the effective ID, with right token scope.
- [ ] `407` handled at the proxy, without mixing repo credentials.
- [ ] `nonProxyHosts` has valid `|` syntax and host rules.
- [ ] `PKIX` fixed with valid CA/truststore on the exact JVM.
- [ ] Did not disable TLS/certificate/hostname checks or external HTTP blocker.
- [ ] Accounted for Maven 3.9+ native transport.
- [ ] Preserved Maven 3.10+/4 origin-scoped credential policy.
- [ ] Used `-U` purposefully, not as a substitute for auth/SSL policy.
- [ ] Tested with an isolated cache when suspecting local cache masked an issue.
- [ ] Checked 404 for GAV, classifier, repository contents, and ACLs.
- [ ] Handled 429/503 with backoff/service health, not brute force.
- [ ] No raw tokens/passwords/truststore private keys in logs/Git.
- [ ] Reran on the exact CI runner and confirmed the failure is gone.

## 16. Review Questions and Answers

**1.** 401 on `company-mirror` when server ID is only `central`—what should you check? — **Answer:** Credentials are looked up by the actual mirror ID, i.e., `company-mirror`.

**2.** Can 407 be fixed merely by upgrading repository token permissions? — **No:** 407 is proxy authentication.

**3.** Maven 3.8.1 reports `maven-default-http-blocker`; is the Maven Central server down? — **No:** Maven is blocking an external HTTP repository known to be insecure.

**4.** Does `mirrorOf=*` automatically try another mirror if the first returns 404? — **No:** Maven selects one matching mirror, it does not aggregate or fall back arbitrarily.

**5.** Which delimiter does `nonProxyHosts` use? — **`|`**, e.g., `localhost|*.corp.example`.

**6.** A browser opens an HTTPS URL, yet Maven fails with PKIX—is that a contradiction? — **No:** the JVM has a different truststore/proxy from the browser.

**7.** Should you use `maven.wagon.http.ssl.insecure=true` to fix PKIX? — **No:** it weakens security and may not apply to native transport.

**8.** Does Maven 3.9+ default to native or Wagon? — **Native Maven Resolver HTTP** by default.

**9.** Maven 3.10+ strict credential scope does not send the token; switch to `id` immediately? — **No:** verify trusted repository origin and permissions first.

**10.** Does `mvn -o test` PASS prove the internet/repository is healthy? — **No:** it only proves the local Maven cache suffices.

**11.** Can `mvn -U` bypass HTTP/TLS blocking? — **No:** it only affects update/resolution retries.

**12.** `RepoRouteCheck` printing `Matching server ID: YES`—does that prove the password works? — **No:** the checker neither reads secrets nor sends HTTP requests.

**13.** CI fails while laptop PASSES—what factors should you compare? — **Settings, proxy, env vars, JDK CA, local cache, runner identity, and repository permissions.**

**14.** Maven `help:effective-settings` hides passwords by default—can you upload the output publicly? — **Better not:** URLs, usernames, and infrastructure layout remain sensitive.

**15.** `mvn deploy` gets 403 while `dependency:tree` PASSES—what does that indicate? — **Likely** read repository access works, while the write endpoint/ACL rejects deploys.

## 17. Official Documentation

1. [Maven Settings Reference](https://maven.apache.org/settings.html) — servers, proxies, mirrors, settings profiles, repository origins.
2. [Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings) — `mirrorOf` selectors, precedence, and one-mirror selection.
3. [Configuring a Proxy](https://maven.apache.org/guides/mini/guide-proxies.html) — proxy authentication, `nonProxyHosts`, transport caveats.
4. [Maven 3.8.1 Release Notes](https://maven.apache.org/docs/3.8.1/release-notes.html) — default external HTTP blocker and migration.
5. [Resolver Transport Guide](https://maven.apache.org/guides/mini/guide-resolver-transport.html) — Maven 3.9+ native transport and Wagon.
6. [Advanced HTTP Wagon Configuration](https://maven.apache.org/guides/mini/guide-http-settings.html) — legacy HTTP settings and native transport caveats.
7. [Repository Authenticated HTTPS](https://maven.apache.org/guides/mini/guide-repository-ssl.html) — TLS truststore, keystore, and client certificates.
8. [Help Plugin: effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html) — default `showPasswords=false`.
9. [Help Plugin: effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html) — effective project/repository model.
10. [Dependency Plugin: dependency:tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html) — dependency graph.
11. [Maven 3 Password Encryption](https://maven.apache.org/guides/mini/guide-encryption.html) — obfuscation-grade warning and secret storage.
12. [Maven 4 Password Encryption](https://maven.apache.org/guides/mini/guide-encryption-4.html) — `mvnenc` and dispatchers.
13. [Maven Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — build/install/deploy phases.
