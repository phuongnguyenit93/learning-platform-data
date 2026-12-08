# Controlling Artifact Sources, Mirrors, and Trusted Internal Maven Repositories

## 1. The problem: a successful build does not mean dependencies are trustworthy

A Java project may accurately declare:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.17.0</version>
</dependency>
~~~

However, to construct the classpath, Maven must download a JAR and its corresponding POM from somewhere. If allowed repositories are uncontrolled, a build can receive **different bytes under the same GAV**, rely on a taken-over repository, or accidentally consume a public package sharing the name of an internal library. Build plugins are especially sensitive: Maven can **execute plugin code** before the build finishes.

**Dependency security** is not just "version pinning"; it requires managing **download sources**, **integrity**, **provenance**, **publishing permissions**, **caches**, **toolchains**, and **CI workflows**. Objectives of this lesson:

1. Understand Maven local/remote repositories, resolver ordering, and parent/BOM/transitive metadata.
2. Distinguish `repositories`, `pluginRepositories`, `mirrors`, `servers`, and `distributionManagement`.
3. Configure `settings.xml` to route traffic through an approved internal Maven repository manager.
4. Understand `mirrorOf=central`, `*`, `external:*`, `external:http:*`, exclusions, and precedence.
5. Maintain Maven 3.8.1's external HTTP blocking, TLS, checksums/signatures, and credential scoping.
6. Prevent dependency confusion, repository poisoning, plugin supply-chain attacks, and namespace collisions.
7. Build a runnable Maven 3.9+/Java 17/JUnit 5 lab without needing a separate repository server.
8. Verify clean resolution/CI policy and troubleshoot errors without bypassing security.

**Key takeaway:** a mirror redirects Maven requests to an endpoint, **but that endpoint is only trustworthy when the organization governs upstreams, upload permissions, namespaces, scanning/quarantine, and immutability**.

## 2. How does Maven locate an artifact?

Example of a build run:

~~~text
Git checkout + pom.xml
     |
     v
Maven builds effective project model
     |
     +-- project dependencies
     +-- parent POMs
     +-- imported BOMs
     +-- transitive dependencies
     +-- build plugins + plugin dependencies
     +-- build extensions / descriptors
     |
     v
Maven Resolver
     |
     +-- local repository (cache)
     |
     +-- remote repository list
            |
            v
         mirror selection
            |
            v
     approved internal HTTPS group
            |
            +-- hosted internal releases
            +-- hosted snapshots (if policy allows)
            +-- vetted third-party artifacts
            +-- approved Maven Central proxy
~~~

Maven typically uses a local repository under `${user.home}/.m2/repository`. It stores JARs, POMs, plugin artifacts, and metadata. If an artifact is already present and considered usable by the resolver, Maven may skip re-downloading it. **Therefore, a green build on a laptop does not prove a clean CI agent will use the right remote source.**

Maven knows about Maven Central by default via the Super POM. However, active profiles, project/parent POMs, and dependency POMs can add remote repository contexts. Looking solely at the current `pom.xml` is not enough to determine all download sources.

### 2.1. GAV is an identifier, not a source certificate

An artifact normally has Maven coordinates:

~~~text
groupId:artifactId:version[:type[:classifier]]
~~~

For Commons Lang:

~~~text
org.apache.commons:commons-lang3:3.17.0:jar
~~~

The corresponding Maven repository layout:

~~~text
org/apache/commons/commons-lang3/3.17.0/
    commons-lang3-3.17.0.pom
    commons-lang3-3.17.0.jar
~~~

A GAV contains neither a host URL nor a checksum. Two remote repositories returning different bytes under the same GAV undermine source trust and reproducibility, even when the project POM pins the version. Protection must span from repository governance to CI verification.

### 2.2. Including parent POMs, BOMs, and build plugins

It is not just runtime libraries:
- Parent POMs can define repositories, plugins, profiles, and build configurations.
- BOMs carry managed dependency versions.
- Transitive dependency POMs can introduce repository definitions unnoticed by the current author.
- Maven plugins execute code inside the build environment and can read the filesystem and environment variables.
- Build extensions can alter Maven behavior before ordinary phases.

A policy that only restricts runtime dependencies while ignoring plugin resolution is insufficient.

## 3. Five Maven mechanisms to distinguish

| Concept | Common declaration | Used for |
| --- | --- | --- |
| Project repository | `<repositories>` in POM/settings profile | Downloading dependencies |
| Plugin repository | `<pluginRepositories>` in POM/settings profile | Downloading Maven plugins |
| Mirror | `<mirrors>` in settings | Replacing URL/endpoint for matching repository requests |
| Server credentials | `<servers>` in settings | Authentication keyed by repository/mirror endpoint ID |
| Publication target | `<distributionManagement>` in POM | Destination where `mvn deploy` uploads artifacts |

**`distributionManagement` is a publication target, not a download mirror.**

A POM containing:

~~~xml
<distributionManagement>
    <repository>
        <id>internal-releases</id>
        <url>https://repo.example.invalid/repository/releases/</url>
    </repository>
</distributionManagement>
~~~

does not force the project to download all dependencies from this URL. Controlling resolution paths requires settings/mirrors/repository manager rules.

A POM with `<repositories>` also does not automatically lock down plugin downloads; Maven uses `pluginRepositories` for build plugins.

## 4. Remote repository ordering in Maven

According to the *Setting up Multiple Repositories* documentation, remote repository configuration sources are evaluated by group:

1. **Effective settings:** global settings and user settings, including active profiles.
2. **Effective build POM:** current project POM, parent POMs, Super POM.
3. **Effective POMs along the dependency path:** transitive artifact descriptors.

Before opening connections to download artifacts, Maven applies **mirrors** per configuration.

This has three consequences:

- A dependency POM can contribute repository context, not only the current POM.
- Declaring one repository in the POM does not mean Maven ignores all other repositories.
- Corporate settings can apply mirrors across many different repository IDs, including repositories originating from transitive descriptors.

Use:

~~~bash
mvn help:effective-pom -Dverbose
mvn help:effective-settings
mvn dependency:tree
~~~

to inspect the model/resolution. **Caution:** `effective-settings` can contain authentication/server configuration details. Do not publish full output from CI jobs that have secrets.

Repository IDs must be unique within their context: duplicate IDs in effective settings or POMs can cause errors or overrides per Maven rules; IDs also tie into local metadata, mirror matching, and credential lookup. Do not change IDs arbitrarily to "try your luck".

## 5. What is a mirror, and what is it not?

A mirror replaces a remote repository with another endpoint when Maven selects repository resolution:

~~~xml
<mirrors>
    <mirror>
        <id>corp-maven-group</id>
        <mirrorOf>central</mirrorOf>
        <url>https://repo.example.invalid/repository/maven-approved/</url>
    </mirror>
</mirrors>
~~~

This is a **Maven `settings.xml`** fragment, not `pom.xml`. The `.invalid` host is an illustrative **non-existent** domain and cannot be used directly to run a build.

- `id=corp-maven-group`: identity of the mirror endpoint.
- `mirrorOf=central`: matches repository ID `central`.
- `url`: where Maven actually connects when the mirror matches.

If the mirror requires read authentication, `<server><id>corp-maven-group</id>` in settings must correspond to it. **The ID `central` is not automatically used as the credential ID for the new mirror.**

A mirror **does not automatically download, scan, or aggregate all of Maven Central**. The internal repository manager must be configured by server administrators as proxy/group/hosted repositories with vetting policies.

## 6. `mirrorOf` syntax and practical coverage

| Selector | Meaning | Limitations |
| --- | --- | --- |
| `central` | Only repository ID `central` | Does not catch other repository IDs |
| `*` | All repositories subject to mirror matching | May also redirect local file/localhost test repos |
| `external:*` | All except localhost and `file://` repositories | Local/file repositories are not redirected |
| `external:http:*` | External HTTP repositories | Excludes localhost and HTTPS |
| `repo1,repo2` | Two specific IDs | Does not extend to any other IDs |
| `*,!approved-local` | Everything except the excluded ID | Introduces an ID-based exception path |
| `external:*,!private-repo` | External except ID `private-repo` | Safe only if the exception is controlled |

**Do not insert arbitrary whitespace** into selectors, such as `!repo1, *`; Maven documentation notes that whitespace can prevent the matcher from behaving as expected. Write `!repo1,*` when that is intended.

**`external:*` does not mean "every public host".** It also matches internal-network HTTPS repositories if the repository is not localhost or file-based. This is usually beneficial when a team wants all network resolution routed through an approved group, though it is not a policy governing `file://` paths.

## 7. Mirror matching precedence and declaration order

Maven prioritizes a mirror whose `<mirrorOf>` **exactly matches the repository ID**. If there is no exact match, Maven picks the **first matching advanced/wildcard mirror** in effective settings.

Example of a configuration that proactively blocks external HTTP before applying a catch-all external mirror:

~~~xml
<mirrors>
    <mirror>
        <id>deny-external-http</id>
        <mirrorOf>external:http:*</mirrorOf>
        <url>http://0.0.0.0/</url>
        <blocked>true</blocked>
    </mirror>

    <mirror>
        <id>corp-maven-group</id>
        <mirrorOf>external:*</mirrorOf>
        <url>https://repo.example.invalid/repository/maven-approved/</url>
    </mirror>
</mirrors>
~~~

For an external HTTP repository, both selectors can match. **If `external:*` comes first in effective order, Maven may route the HTTP request to the HTTPS group instead of failing via the blocker.** Redirecting to a trusted group can be a valid separate policy, but when the requirement is "HTTP declarations must fail", you must verify matching and ordering.

`<blocked>true</blocked>` does not make Maven download from `http://0.0.0.0/`; that URL is merely a pseudo-endpoint for a blocked mirror. Do not use it as an actual proxy URL.

**Maven does not aggregate multiple mirror entries into a repository group.** If you need to combine Maven Central, vendor artifacts, and internal hosted artifacts, this must be done on the repository manager, not by adding multiple `<mirrorOf>*</mirrorOf>` entries expecting Maven to query all of them.

## 8. Maven 3.8.1 and CVE-2021-26291

Apache Maven 3.8.1 introduced default hardening against **external HTTP repositories**. The rationale relates to CVE-2021-26291: a dependency POM could declare an HTTP repository or an abandoned domain, creating risks of man-in-the-middle attacks or repository/domain hijacking.

A mirror typically included in `conf/settings.xml`:

~~~xml
<mirror>
    <id>maven-default-http-blocker</id>
    <mirrorOf>external:http:*</mirrorOf>
    <url>http://0.0.0.0/</url>
    <blocked>true</blocked>
</mirror>
~~~

An error message such as:

~~~text
Blocked mirror for repositories:
  legacy-repo (http://old.example.invalid/maven2)
~~~

indicates Maven is **blocking external HTTP**, not that the tool is broken. The `.invalid` hostname here is purely illustrative.

Proper resolution steps:
- Identify which POM/parent/transitive artifact declares the HTTP repository.
- Use an approved HTTPS endpoint instead of silently changing `blocked` to false.
- If a legacy upstream lacks HTTPS support, the organization can proxy/host the artifact in an internal repository after vetting.
- Check whether a newer dependency version drops the legacy repository.
- Verify legal/license/provenance details before mirroring an artifact.

**HTTPS only protects transit to the host**; it does not automatically establish that the host is trustworthy or the artifact is safe.

## 9. Architecture of a trusted internal repository manager

An example:

~~~text
Developer laptops / CI runners
       |
       | HTTPS + scoped read credentials
       v
    maven-approved-group
       |
       +-- internal-releases        hosted, immutable
       +-- internal-snapshots       hosted, restricted
       +-- approved-thirdparty     hosted, compliance-reviewed
       +-- maven-central-proxy      proxy, controlled upstream
~~~

This can be implemented with Nexus Repository, Artifactory, or equivalent products. Names in the diagram are organizational suggestions.

**Server-side** responsibilities:

1. Proxy only vetted upstreams.
2. Restrict upload permissions by project/namespace.
3. Enforce immutable release policies, disallowing overwrites with different bytes under the same GAV.
4. Separate permissions for snapshots and releases.
5. Define group membership/priority so public artifacts cannot shadow internal artifacts.
6. Scan/quarantine according to security and licensing policies.
7. Record audit logs to trace which upstream/hosted repository an artifact came from.
8. Manage caches/metadata/retention transparently.
9. Manage token scopes and TLS certificates.
10. Maintain a process to revoke/quarantine compromised artifacts.

**An internal mirror is insufficient if every developer has upload access to a hosted releases repository placed at the top of the group.** In that case, a malicious artifact could still carry the same internal GAV and be downloaded by Maven from a real "internal" URL.

## 10. Dependency confusion and namespace collision

Suppose a team owns:

~~~text
com.company.platform:auth-sdk:2.4.0
~~~

If a repo group can simultaneously resolve a public artifact **sharing the same GAV**, there is a risk of resolving the wrong binary or causing cache inconsistency, depending on repository order, group members, and artifact availability.

Prevention:
- Enforce an **ownership** policy for the `com.company.*` namespace.
- Internal release artifacts may only be uploaded by authorized publishers.
- Server-side policies/denylists preventing public proxies from serving internal GAVs where supported.
- Immutability of artifacts per GAV.
- Do not use dynamic version ranges or unreviewed snapshots as release dependencies.
- Use an approved group repository and clean CI.
- Verify checksums/provenance from trusted sources.
- Inspect repository-manager audit logs when proving where an artifact originated.

Do not conclude origin solely from `mvn dependency:tree`: the tree shows **group/artifact/version/scope/graph**, not definitive proof of which URL served the binary.

### 10.1. Not every collision is an attack

Repository migrations, republished third-party JARs, or misconfigured upload permissions can also produce different artifact bytes under the same GAV. The impact on reproducibility is still severe. Do not wait for an obvious attacker before enabling immutable releases.

## 11. What does checksum policy help with, and where are its limits?

Maven repository policy supports:

~~~xml
<releases>
    <enabled>true</enabled>
    <checksumPolicy>fail</checksumPolicy>
</releases>
~~~

A checksum **mismatch** can fail the download/build according to policy. Modes include `warn`, `fail`, and `ignore`. In Maven 3, the default is typically `warn`, whereas Maven 4 has a stricter default per API documentation; teams using multiple versions should check the exact behavior of their active Maven version.

**Crucially:** if an attacker controls both the JAR and the checksum file on the server, they can update both to match. Checksums do not prove **authenticity** on their own. Combine them with:
- Approved HTTPS upstreams.
- Signed/provenance metadata verified against trusted keys/identities.
- Immutable hosted releases.
- Repository manager quarantine and security scanning.
- Controlled group membership.
- Network egress policies and CI auditing.

Maven does not verify **every GPG signature of every dependency** by default just because `.asc` files exist in a repository. If signature/provenance verification is required, actual verification tools and policies must be configured rather than treating file presence as sufficient.

## 12. Releases, snapshots, and update policy

| Attribute | Meaning |
| --- | --- |
| `<releases><enabled>true</enabled>` | Allows using release artifacts from the repository |
| `<snapshots><enabled>false</enabled>` | Disallows snapshot artifacts through that repository rule |
| `<updatePolicy>daily</updatePolicy>` | Example frequency for checking metadata/updates per policy |
| `<checksumPolicy>fail</checksumPolicy>` | Fails when checksum validation is not satisfied |
| Immutable release policy | **Repository manager side**, not merely POM XML |
| Snapshot retention/ACL | **Repository manager side** and pipeline policy |

For instance, a release project using a snapshot dependency may become non-reproducible weeks later as timestamped snapshot metadata changes. Do not assume "caching keeps builds stable"; pin exact releases and inspect transitive dependencies.

A repository group containing both releases and snapshots requires an explicit policy. Disabling snapshots on **one** logical repository ID does not automatically stop another repository ID from introducing snapshots into the graph.

## 13. `servers`: credentials follow the mirror ID

If a mirror has:

~~~xml
<mirror>
    <id>corp-maven-group</id>
    <mirrorOf>external:*</mirrorOf>
    <url>https://repo.example.invalid/repository/maven-approved/</url>
</mirror>
~~~

then the server entry needs the same ID:

~~~xml
<servers>
    <server>
        <id>corp-maven-group</id>
        <username>${env.MAVEN_REPO_READ_USER}</username>
        <password>${env.MAVEN_REPO_READ_TOKEN}</password>
    </server>
</servers>
~~~

The `${env....}` placeholders are **environment references**; actual values must be supplied to the build process by a secret store/credential manager. Never put raw tokens in POMs, Git, command lines, or public issues.

Distinguish between:
- **Read-only token** used by build jobs.
- **Write token** reserved exclusively for approved publishing jobs.
- **Snapshot publisher** scoped separately if needed.
- **Admin token** never used just for CI downloads.

A valid repository ID **does not prove a URL is trustworthy**. An untrusted project/parent POM can turn credential IDs/URLs into a risk if the client lacks appropriate origin binding.

### 13.1. Credential-origin binding in newer Maven versions

According to the Maven Settings Reference:
- Maven **3.10.0** and Maven **4.0.0+** support `repositoryOrigins` in settings.
- Maven **3.9.16 and older** ignore this field and may warn about an unrecognized tag.
- The `maven.repository.credentialScope` property supports `origin`, `strict`, and `id` modes in supported versions.
- Origin binding reduces the risk of the same server ID being sent to a different host.

**Do not assume Maven 3.9.x has the same origin protection as Maven 3.10+**, and do not apply Maven 4 configurations assuming they are enforced on every runner. This mechanism primarily applies to credentials used by Maven Resolver; custom plugins reading settings directly may not be subject to the same constraint.

You still must verify URLs/hosts/TLS and protect runners from untrusted code.

## 14. Sample `settings.xml` for a controlled environment

This is a **complete template to read and adapt**, not a file that can succeed as-is: the `.invalid` hostname is intentionally fake so it does not point to a real server. Before using, obtain the approved repository group URL from your administrator and ensure secrets are provisioned in the proper environment.

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0 https://maven.apache.org/xsd/settings-1.2.0.xsd">

    <mirrors>
        <mirror>
            <id>deny-external-http</id>
            <mirrorOf>external:http:*</mirrorOf>
            <url>http://0.0.0.0/</url>
            <blocked>true</blocked>
        </mirror>
        <mirror>
            <id>corp-maven-group</id>
            <mirrorOf>external:*</mirrorOf>
            <url>https://repo.example.invalid/repository/maven-approved/</url>
        </mirror>
    </mirrors>

    <servers>
        <server>
            <id>corp-maven-group</id>
            <username>${env.MAVEN_REPO_READ_USER}</username>
            <password>${env.MAVEN_REPO_READ_TOKEN}</password>
        </server>
    </servers>

    <profiles>
        <profile>
            <id>controlled-repositories</id>

            <repositories>
                <repository>
                    <id>central</id>
                    <url>https://repo.maven.apache.org/maven2/</url>
                    <releases>
                        <enabled>true</enabled>
                        <checksumPolicy>fail</checksumPolicy>
                    </releases>
                    <snapshots>
                        <enabled>false</enabled>
                    </snapshots>
                </repository>
            </repositories>

            <pluginRepositories>
                <pluginRepository>
                    <id>central</id>
                    <url>https://repo.maven.apache.org/maven2/</url>
                    <releases>
                        <enabled>true</enabled>
                        <checksumPolicy>fail</checksumPolicy>
                    </releases>
                    <snapshots>
                        <enabled>false</enabled>
                    </snapshots>
                </pluginRepository>
            </pluginRepositories>
        </profile>
    </profiles>

    <activeProfiles>
        <activeProfile>controlled-repositories</activeProfile>
    </activeProfiles>
</settings>
~~~

### 14.1. What is guaranteed, and what is not?

- `deny-external-http` precedes the corporate wildcard to **prioritize blocking external HTTP** unless another exact mirror has higher precedence in effective settings.
- `corp-maven-group` receives most network remote repository requests.
- `<server>` uses the mirror ID for read authentication.
- `<repositories>`/`<pluginRepositories>` enforce strict checksum policies for ID `central` in the active profile.
- `snapshots.enabled=false` applies only to the named logical repository; **it does not guarantee all other repositories/endpoints** also reject snapshots.
- `external:*` still **does not mirror localhost/file-based repositories**.
- Server-side repository managers/proxies still need to govern sources, group ordering, ACLs, quarantine, and auditing.

**Do not assume `<checksumPolicy>fail</checksumPolicy>` on one repository ID acts as a global rule for every repository imported from unfamiliar POMs.** If the organization needs to verify all artifact intake, design broader server-side/pipeline verification.

### 14.2. Is the `central` URL called directly?

When a mirror matches, Maven uses the **mirror URL** to download instead of the original repository. The Central URL in the profile represents the logical repository definition and policy; it is not necessarily the URL connected to directly when `external:*` is active.

If run in an environment without access to `corp-maven-group`, a build failure is expected. **Do not disable the mirror just to make a release project "green"** when policy requires all downloads to be governed.

## 15. Applying mirrors to parent POMs, BOMs, and plugins

A parent POM or imported BOM can be downloaded before the project finishes building its model. Therefore:
- Corporate settings must be present from the very start of the Maven invocation.
- Do not merely inject repository configuration into a child module after parent resolution has failed.
- Plugins and build extensions must not escape approved sources.
- `pluginRepositories` is a separate configuration facet, though mirror selection can still route Maven plugin download requests through the approved group.

A parent POM change can add unreviewed plugins or repositories. Version pinning in a child does not compensate for all inherited plugin executions; inspect the effective POM and parent provenance.

## 16. Maven/Java 17 lab without needing a real internal server

To practice safely, first create a project that Maven can build with Maven Central or **already validly configured** corporate settings. Then apply the internal template once you have a real endpoint. Learners are not asked to download unfamiliar JARs or self-publish to a repository.

### 16.1. Structure

~~~text
trusted-source-demo/
├── pom.xml
└── src/
    ├── main/java/com/example/trust/App.java
    └── test/java/com/example/trust/AppTest.java
~~~

Prerequisites:
- Maven 3.9+ and JDK 17+.
- Approved repository providing Maven Compiler/Surefire/JAR/Exec Plugins, Commons Lang, and JUnit.
- No tokens, Docker, GPG keys, or special network setup needed when valid Maven Central access is available.

### 16.2. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.trust</groupId>
    <artifactId>trusted-source-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <commons.lang3.version>3.17.0</commons.lang3.version>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>${commons.lang3.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.jupiter.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.7.0</version>
                <configuration>
                    <mainClass>com.example.trust.App</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

The POM contains no custom `repositories`/`pluginRepositories`; Maven uses effective settings + Super POM. If a corporate mirror is active, library and plugin resolution can flow through the mirror **without modifying the source POM**.

### 16.3. `App.java`

Create `src/main/java/com/example/trust/App.java`:

~~~java
package com.example.trust;

import java.util.Locale;

import org.apache.commons.lang3.StringUtils;

public final class App {

    private App() {
    }

    public static String normalize(String value) {
        return StringUtils.upperCase(
                StringUtils.trimToEmpty(value), Locale.ROOT);
    }

    public static String message(String value) {
        String clean = normalize(value);
        if (clean.isEmpty()) {
            return "EMPTY";
        }
        return "Resolved via Maven: " + clean;
    }

    public static void main(String[] args) {
        System.out.println(message(" maven "));
    }
}
~~~

`StringUtils` is a real class in Commons Lang 3.17.0; no network requests occur at runtime. Maven downloads the library first, the compiler uses it, and Exec Plugin runs with the dependency classpath.

### 16.4. `AppTest.java`

Create `src/test/java/com/example/trust/AppTest.java`:

~~~java
package com.example.trust;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {

    @Test
    void uppercasesText() {
        assertEquals("MAVEN", App.normalize("  maven  "));
    }

    @Test
    void handlesNull() {
        assertEquals("", App.normalize(null));
    }

    @Test
    void handlesWhitespaceOnly() {
        assertEquals("EMPTY", App.message("  "));
    }

    @Test
    void formatsMessage() {
        assertEquals("Resolved via Maven: MAVEN",
                App.message(" maven "));
    }
}
~~~

There are **4 JUnit 5 test methods**, each with an assertion. The tests verify Java behavior, **not remote repo authenticity**; CI/repository policies handle the latter.

### 16.5. Build and exact stdout

In the directory containing the POM:

~~~bash
mvn -version
java -version
mvn -B clean verify
mvn -q exec:java
~~~

Expected:
- Compiler generates Java 17 classes.
- JUnit tests execute 4 methods and pass.
- JAR `target/trusted-source-demo-1.0.0.jar` is created.
- Main produces **stdout**:

~~~text
Resolved via Maven: MAVEN
~~~

This is the stdout of Java `App`, not a claim that the full Maven logs contain no other lines. The POM does not build an executable manifest/fat JAR, so do not use `java -jar target/trusted-source-demo-1.0.0.jar` as the default run command.

## 17. Running the lab with an approved mirror when a real endpoint is available

Only after your repository administrator provides an approved URL, replace the `.invalid` host in `settings.xml` and store the file outside Git. Then you can run:

~~~bash
mvn -B -s /path/to/approved-settings.xml clean verify
mvn -q -s /path/to/approved-settings.xml exec:java
~~~

With a valid endpoint and compatible artifact bytes, Java `App` still prints:

~~~text
Resolved via Maven: MAVEN
~~~

What changed here is **the download source, connection path, and policy**. If `repo.example.invalid` is used as-is, Maven will fail because it does not exist; that is the expected behavior of a sample URL.

Some Maven logs may print:

~~~text
Using mirror corp-maven-group for central
Downloading from corp-maven-group: ...
~~~

This is only an **illustration of log content**, not verbatim line-for-line output across every Maven version. To confirm real provenance, use approved resolver logs together with repository-manager access/audit logs and checksum metadata.

## 18. How important is a clean local Maven repo?

If `~/.m2/repository` already contains a JAR installed manually by a developer (`install-file`) or downloaded months earlier, a build can pass without making any request to the new mirror.

In a POSIX shell, use a separate local repo **not yet containing artifacts**:

~~~bash
mvn -B -Dmaven.repo.local=/tmp/maven-repo-fresh-demo clean verify
~~~

When using approved settings:

~~~bash
mvn -B -s /path/to/approved-settings.xml -Dmaven.repo.local=/tmp/maven-repo-fresh-approved clean verify
~~~

Windows PowerShell:

~~~powershell
mvn -B "-Dmaven.repo.local=$env:TEMP\maven-repo-fresh-demo" clean verify
~~~

Do not reuse a path populated by a prior test to conclude "it downloaded from the remote". `mvn clean` deletes the project's `target/` directory; it **does not clear the local Maven cache**. Never wipe a developer's or shared machine's entire `~/.m2/repository` just for a test; use an isolated path.

### 18.1. Offline mode only proves the cache is sufficient

~~~bash
mvn -o clean verify
~~~

If everything was downloaded previously, Maven can build offline. This does not prove the current remote trust policy is being enforced, because Maven may **not contact any remote** during this invocation.

### 18.2. `-U` does not certify the remote

~~~bash
mvn -U clean verify
~~~

`-U` instructs Maven to check for updates to snapshots and cached missing artifacts according to resolver behavior. It does not turn an untrusted repository into a trusted one, nor does it guarantee every cached release is re-downloaded. To test clean resolution, use a fresh local repo and approved repository settings.

## 19. Inspecting `dependency:tree` and the effective model

Useful commands:

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=org.apache.commons:commons-lang3
mvn help:effective-pom -Dverbose
mvn help:effective-settings
~~~

A typical dependency tree line:

~~~text
org.apache.commons:commons-lang3:jar:3.17.0:compile
~~~

This is an **abbreviated line**, not full Maven stdout. The tree shows versions/scopes/graph; it does not prove which remote server served the binary. To verify sources:
- Inspect repository manager access logs.
- Inspect safe Maven resolver logs/download metadata.
- Check artifact checksums and trusted provenance.
- Compare effective mirrors/profile rules in CI.
- Check local cache/source-tracking metadata when needed, without treating stale cache as authoritative.

A BOM or `dependencyManagement` controls only **version metadata**; it does not guarantee host/source/trust identity.

## 20. Build plugins are a code-execution path in the pipeline

A Maven `<plugin>` is not like an application dependency loaded by a classloader after deployment. A build plugin runs inside Maven's process/JVM or a subprocess and can read the environment, source code, credentials, and network.

Policy should:
1. Pin plugin versions in `pluginManagement`/`plugins`.
2. Download plugins and plugin dependencies only through approved sources.
3. Inspect build extensions and parent profiles.
4. Never provide signing keys/deploy tokens to untrusted PR code.
5. Restrict CI egress to internal repositories where feasible.
6. Audit the Maven wrapper and Maven distribution.
7. Separate read-only builds from restricted publishing jobs.
8. Verify the software bill of materials and trusted toolchain.

**A Maven mirror is not a network firewall.** A plugin or script making custom HTTP requests outside Maven Resolver can bypass the mirror; enforce separate network/runtime policies.

## 21. Snapshot versus release trust policy

| | Release artifact | Snapshot artifact |
| --- | --- | --- |
| Example | `2.4.0` | `2.4.1-SNAPSHOT` |
| Immutability | Should be immutable | Metadata/bytes commonly change |
| Usage | Stable reproducible builds | Development, internal CI |
| Repository | Hosted releases | Hosted snapshots |
| Write rights | Approved release publishers | Authorized snapshot jobs |
| CI validation | Signed/provenance/baseline gates | Tests, lifecycle policy, cache management |

If a group contains both snapshots and releases, server-side repo membership, priority, and ACLs are decisive. Never allow a public proxy artifact `com.company.*` to shadow an internal package when policy requires namespace ownership.

## 22. Controlling egress and avoiding POMs with unfamiliar repositories

A Maven POM can contain:

~~~xml
<repositories>
    <repository>
        <id>unapproved-repository</id>
        <url>https://untrusted.example.invalid/maven/</url>
    </repository>
</repositories>
~~~

This is a **counter-example of an unapproved source**, not a real URL. If an effective-settings `external:*` mirror matches, Maven Resolver will use the approved group instead of connecting directly to that host. However, if settings are altered or a selector exception exists, requests may go outbound.

CI should:
- Have protected settings configured by the environment, not by an untrusted PR.
- Inspect repositories/plugins/extensions in the POM.
- Restrict network egress.
- Reject unknown repository sources per policy.
- Never work around policy by adding an untrusted URL to the POM simply because a build is missing an artifact.
- Inspect dependency POMs and repository contexts as well, especially for legacy Maven projects.

## 23. Common errors and how to diagnose them

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Could not find artifact` | Wrong GAV/version, group lacks artifact | Check effective repo, group membership |
| Green locally, fails in CI | Local cache contains private artifact | Fresh CI local repository |
| External HTTP blocked | Maven 3.8.1+ blocker | Use HTTPS/approved proxy; do not disable blocker |
| HTTP 401 | Mirror ID differs from server ID or token missing | Check ID/env presence; do not print token |
| HTTP 403 | Repo token lacks read permission | Fix ACL/scope per policy |
| HTTP 404 | Repository group missing path/artifact | Verify hosted/proxy membership |
| HTTP 429 | Repository rate limit | Backoff/retry per CI policy; do not switch to unknown source |
| TLS error | CA/truststore/hostname | Fix certificates; do not disable TLS |
| Plugin downloaded from unexpected place | `pluginRepositories`, profile, or custom fetch | Check effective POM and plugin logs |
| `checksumPolicy=fail` error | Byte mismatch or missing checksum | Quarantine/investigate metadata |
| Maven reports blocked mirror | `external:http:*` blocker matched | Find the POM containing the HTTP URL |
| Mirror applied to `file://` test repo | `mirrorOf=*` too broad | Review exclusion selectors |
| `external:*` ignores `file://` | Expected selector semantics | Use CI policy/`*` if routing all requests is required |
| Same GAV, different bytes | Overwrite, collision, or cache poisoning | Compare SHA256, provenance, audit logs |
| `mvn -o verify` passes | Cache sufficient, no download occurred | Do not treat as proof of remote trust |
| Unfamiliar plugin code has network access | Mirror does not block custom requests | Network firewall/egress policy |
| Secrets leaked in debug logs | `-X` or plugin printing config | Rotate token, restrict logs |
| Maven 3.9 ignores `repositoryOrigins` | Feature only in newer versions | Check Maven version; do not assume protection |
| Snapshot changes between builds | Mutable metadata, retention | Pin releases/timestamped metadata per policy |

**Do not relax a security setting just to make a build pass.** A blocked source may indicate the policy is protecting you properly; investigate the source and the artifact approval process.

## 24. Verification in the CI workflow

A governed pipeline can use this sequence:

~~~text
Checkout approved commit
  |
  v
Pin Java/Maven/Wrapper/toolchain versions
  |
  v
Provision protected settings.xml and read-only token
  |
  v
Fresh or attested local Maven repository
  |
  v
Resolve via approved HTTPS group
  |
  v
Verify repository logs, provenance, checksum policy
  |
  v
mvn -B clean verify
  |
  v
Check dependency tree, plugin versions, test reports
  |
  v
Security/SBOM/license checks
  |
  v
Only approved release job gets write token
~~~

A read-only build job does not need a deploy token. If team-built artifacts must be uploaded, use a separate job with approvals/limited privileges, signature checks, and immutable GAVs. **Do not run untrusted PR code in an environment holding write credentials.**

Retain enough build metadata for reproducibility: Git commit, Maven/JDK versions, settings/mirror policy version (without secrets), resolved dependencies, plugin versions, provenance, and checksums of release artifacts.

## 25. Self-check exercises

**Q1.** Once a version is pinned in the POM, do we still need to verify the source?

**Answer:** Yes. Version/GAV alone does not guarantee repository URL, artifact bytes, or provenance.

**Q2.** Does `<repositories>` control Maven plugins?

**Answer:** Not completely; Maven has `<pluginRepositories>` for plugin resolution.

**Q3.** What is `distributionManagement`?

**Answer:** The target repository where a project publishes via the lifecycle, not a dependency download mirror.

**Q4.** Does `mirrorOf=central` force all remote sources through the group?

**Answer:** No. It only matches repository ID `central`.

**Q5.** Does `mirrorOf=external:*` catch `file://` repositories?

**Answer:** No. It excludes file-based and localhost repos.

**Q6.** Is `mirrorOf=*` suitable for all integration tests?

**Answer:** Not by default. It may redirect file/localhost fixture repositories that tests require.

**Q7.** Do mirror entries combine into a single repository group?

**Answer:** No. Maven selects one match; the repository manager aggregates repositories.

**Q8.** Exact ID mirror vs. advanced wildcard — which is evaluated first?

**Answer:** Exact ID first; wildcards take the first match in effective order.

**Q9.** Why did Maven 3.8.1 block external HTTP?

**Answer:** To reduce MITM and untrusted-repository risks from dependency POMs.

**Q10.** Does `<blocked>true</blocked>` actually call `http://0.0.0.0/`?

**Answer:** No. A blocked mirror prevents the request and reports an error.

**Q11.** Does `checksumPolicy=fail` guarantee an attacker didn't swap the JAR if the checksum was also replaced?

**Answer:** No; a trust root, provenance, or signature from an independent source is required.

**Q12.** Is an internal repository group automatically safe if everyone has write permission?

**Answer:** No. ACLs, immutability, and namespace ownership are needed.

**Q13.** Is Maven credential-origin binding supported as of Maven 3.9?

**Answer:** Not at the same level as Maven 3.10+; verify the exact version and feature support.

**Q14.** Does `dependency:tree` show the full download URL for every JAR?

**Answer:** No. It shows the artifact graph; resolver logs and repository-manager audits are needed.

**Q15.** Why test with a fresh local Maven repository?

**Answer:** To avoid inadvertently using previously cached or manually installed artifacts.

**Q16.** Does `mvn -o verify` passing verify current remote trust?

**Answer:** No. Offline mode does not access remotes when the cache is sufficient.

**Q17.** Does a BOM help enforce trusted sources?

**Answer:** No. A BOM manages versions/metadata, not repository origin.

**Q18.** Can a malicious Maven plugin read a CI runner's token?

**Answer:** Yes, if the job provides the token and the plugin runs with matching permissions, so separate trust boundaries.

**Q19.** Is HTTPS enough to prove a publisher is trustworthy?

**Answer:** No. You must verify host/ownership, artifact provenance, and release policies.

**Q20.** When an internal GAV encounters a public artifact sharing the namespace, what should be done?

**Answer:** Check group membership/priority, denylist the namespace from the proxy, enforce immutable releases, and audit resolution.

## 26. Checklist before allowing a pipeline to release

1. Explicitly list which upstreams are trusted; do not let POMs open arbitrary sources.
2. Use an approved HTTPS Maven repository manager.
3. Separate hosted releases, snapshots, third-party, and Central proxy repositories.
4. Check group order so public GAVs cannot shadow internal artifacts.
5. Protect internal namespaces and upload permissions.
6. Enable immutable releases, audit logs, and quarantine.
7. Route Maven dependency and plugin downloads through the approved mirror.
8. Verify `mirrorOf` correctly uses `central`/`external:*`/`*` per policy.
9. Protect the external HTTP blocker; never disable it unilaterally.
10. Verify mirror ordering and exact-ID precedence.
11. Review any file/localhost repository exceptions.
12. Keep `settings.xml` outside Git and use read-only tokens.
13. Match server IDs to mirror IDs; use origin binding on supported versions.
14. Pin Maven/JDK/toolchain/plugin and dependency versions.
15. Review parent POMs, BOMs, extensions, and active profiles.
16. Run a clean Maven build on an isolated/attested local repository.
17. Inspect `dependency:tree`, effective settings, and POM without exposing secrets.
18. Verify checksum policies and understand authenticity limits.
19. Verify signatures/provenance of critical artifacts.
20. Scan for CVEs/licenses, and maintain SBOMs and artifact inventories.
21. Avoid mutable SNAPSHOTs and dynamic ranges in releases.
22. Do not use an offline build pass as proof of remote source.
23. Do not assume a mirror acts as a firewall for custom network calls.
24. Separate PR/read-only CI from approved publish jobs.
25. Monitor repository logs/alerts for unauthorized uploads.
26. If an artifact is compromised, quarantine it, rotate credentials, and publish a new version.
27. Record commits, versions, source policy, and artifact checksums for releases.
28. Re-test consumers from a fresh local repository.
29. Do not bypass blocks, SSL, or checksums just because of download errors.
30. Periodically review repository allowlists, credentials, and namespace policies.

## Official references

- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
- [Apache Maven — Setting up Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Introduction to Repositories](https://maven.apache.org/guides/introduction/introduction-to-repositories.html)
- [Apache Maven — Repository Management](https://maven.apache.org/repository-management.html)
- [Apache Maven — Maven 3.8.1 Release Notes, CVE-2021-26291](https://maven.apache.org/docs/3.8.1/release-notes.html)
- [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [Apache Maven — Security Reports](https://maven.apache.org/security.html)
- [Apache Maven — Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Apache Maven — Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [MojoHaus — Exec Maven Plugin](https://www.mojohaus.org/exec-maven-plugin/)
