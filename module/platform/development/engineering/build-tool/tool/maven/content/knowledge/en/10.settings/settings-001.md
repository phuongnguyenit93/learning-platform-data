# The Role of settings.xml and Its Boundary with pom.xml in Maven

In Maven, **`pom.xml` describes the project to be built**, while **`settings.xml` describes how Maven operates in a specific environment**. Both files can affect build results, but they do not replace each other's roles.

- `pom.xml` answers: what coordinates the project has, which dependencies/plugins it uses, how it compiles, what JAR/WAR it produces, and which lifecycle configuration is applied.
- `settings.xml` answers: where Maven stores its cache, which repository manager/mirror or proxy it uses to download artifacts, which credentials it uses, and which environment profiles are activated.
- Settings can indirectly alter a build (for example via repositories/profiles/properties), but it is **not a second POM** for declaring dependencies, build plugins, or project versions.

This lesson uses syntax common to Maven 3.9.x and POM model 4.0.0; for Maven 4, consult the version-specific documentation because settings mechanisms and repository security may have additions.

## 1. Responsibility Comparison Table

| Topic | `pom.xml` | `settings.xml` |
| --- | --- | --- |
| Scope | Specific project/module | Machine, user, CI, or Maven installation |
| XML root | `<project>` | `<settings>` |
| Common location | Project root directory, version control | `~/.m2/settings.xml` or Maven installation |
| Artifact coordinates | `groupId`, `artifactId`, `version`, `packaging` | Does not identify project artifacts |
| Dependencies | `<dependencies>`, `<dependencyManagement>` | Does not directly define project dependencies |
| Plugins/lifecycle | `<build><plugins>`, `<pluginManagement>`, `<executions>` | Does not allow arbitrarily adding plugin executions to settings |
| Download repositories | Can declare `repositories`, `pluginRepositories` | Mirrors, proxies, and repositories via settings profiles |
| Deploy repositories | `<distributionManagement>` defines publish destination | `<servers>` holds login configuration by ID |
| Personal config | Avoid placing in shared POM | `localRepository`, `proxies`, `offline`, `interactiveMode` |
| Secrets | Never put passwords/tokens in Git/POM | Managed via protected settings and CI secret store |
| Sharing | Usually committed, reviewed, and released with project | Share only safe templates, never real credentials |

For example, the same `pom.xml` declares `org.junit.jupiter:junit-jupiter:5.11.0`. A personal machine may download it from Central; enterprise CI downloads it through an internal Nexus/Artifactory. **The dependency is still determined by the POM**; settings decides the connection route, permissions, and Maven environment.

## 2. Locations of Global Settings and User Settings

Two standard paths:

```text
Global settings: ${maven.home}/conf/settings.xml
User settings:   ${user.home}/.m2/settings.xml
```

- On Linux/macOS, user settings is typically `~/.m2/settings.xml`.
- On Windows, it is typically `C:\Users\<user>\.m2\settings.xml`.
- Maven can run without creating user settings manually; in that case it uses default/global settings.
- When both exist, Maven **merges** them and user settings takes precedence on overlapping/overridden fields. Collections such as servers, mirrors, and profiles also have merge rules by ID.

Examples of selecting alternative settings for a single command:

```bash
# Linux/macOS: example path, file must exist
mvn -s /home/dev/.m2/corporate-settings.xml clean verify

# Specify a different global settings if operationally required
mvn -gs /opt/maven/conf/global-settings.xml validate
```

```powershell
# Windows PowerShell
mvn.cmd -s "C:\Users\dev\.m2\corporate-settings.xml" clean verify
```

`-s`/`--settings` selects **user settings**; `-gs`/`--global-settings` selects **global settings**. Selecting a different project POM uses `-f`/`--file`, not `-s`.

When running with Maven Wrapper, for example `./mvnw -s /path/to/settings.xml verify`, `-s` options are passed to Maven after the Wrapper starts. The Wrapper may need to download the **Maven distribution ZIP before Maven is run**; this download does not automatically follow mirrors in settings.

## 3. Structure of settings.xml: Root, Schema, and Elements

Example of a standalone, structurally valid settings file:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <localRepository>${user.home}/.m2/repository</localRepository>
    <interactiveMode>true</interactiveMode>
    <offline>false</offline>
</settings>
```

The namespace `.../SETTINGS/1.2.0` and XSD `settings-1.2.0.xsd` are **different** from the POM namespace `.../POM/4.0.0`. Do not copy `<project>` root or `modelVersion` from a POM to settings: they are two different XML types with different schemas.

Common settings elements:

| Element | Purpose | Things to remember |
| --- | --- | --- |
| `localRepository` | Directory storing downloaded dependencies/plugins | Defaults to `${user.home}/.m2/repository` |
| `interactiveMode` | Whether Maven prompts for interactive input | CLI `-B` is commonly used in CI |
| `offline` | Maven Resolver does not access remote repositories | Offline requires a complete cache |
| `pluginGroups` | GroupIds searched when invoking a plugin by short prefix | Does not download plugins by itself |
| `servers` | Server credentials and configuration by ID | Never commit secrets |
| `mirrors` | Maps a repository ID to another endpoint | Can affect both plugins and dependencies |
| `proxies` | Network proxy configuration for Maven | Not a repository |
| `profiles` | Repositories/properties/activation for environments | Smaller element set than POM profiles |
| `activeProfiles` | Profiles that are enabled | Affects effective POM/build |

You can change the local repository for a single run via CLI without editing the machine-wide file:

```bash
mvn -Dmaven.repo.local=/tmp/maven-repo -B verify
```

`/tmp/maven-repo` is just a Unix example path. If the directory does not yet contain plugins/dependencies, an online build will have to download them; offline mode may fail.

### Variable Interpolation in settings.xml

Maven settings supports references such as:

- `${user.home}`: JVM system property;
- `${env.MAVEN_REPO_USER}`: environment variable containing the username;
- `${env.MAVEN_REPO_PASSWORD}`: environment variable containing the authentication secret.

Key point from the Settings Reference: **properties declared inside settings profiles are not used to interpolate the settings file itself the way system properties/environment variables are**. When parameterizing configuration, use environment variables, CI templates, or mechanisms supported by your Maven version rather than assuming a new property interpolates everywhere.

## 4. The POM Remains the Place to Describe the Project and Build

Minimal POM:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>settings-boundary</artifactId>
    <version>1.0.0</version>
    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>
</project>
```

The POM manages artifact coordinates, dependency graph, parent/BOM, source layout, plugin goals, lifecycle, testing, and packaging. Above, `<modelVersion>4.0.0</modelVersion>` is the POM model version, not the Maven binary version or the application's `<version>1.0.0</version>`.

**Boundary example:** to add JUnit, declare it in `<dependencies>` in the POM (or inherit the dependency from a parent), optionally managing its version via `<dependencyManagement>`. Simply adding a repository URL containing JUnit to settings **does not add JUnit to the project's classpath**.

To run Checkstyle in the `verify` phase, declare the plugin/execution in the POM or parent POM. Putting `<build><plugins>` into `settings.xml` violates the settings model and will not make Maven accept that build configuration.

A POM may specify repositories, but personal network settings/credentials should be kept separate from shared POMs. When a repository manager policy is in place, settings mirrors are generally preferable to copying internal URLs into every project.

## 5. Mirrors, Servers, and Proxies Are Not Synonymous

### 5.1. `mirrors`: Redirecting the Artifact Download Endpoint

XML snippet inside `<settings>`:

```xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <name>Corporate Maven Repository Manager</name>
        <url>https://repo.example.org/repository/maven-public/</url>
        <mirrorOf>central</mirrorOf>
    </mirror>
</mirrors>
```

`repo.example.org` is an **illustrative** hostname and must be replaced with your organization's real repository manager.

- `mirrorOf=central` matches the **original repository ID**, not a URL or dependency name.
- `company-mirror` is the **new target** ID Maven connects to.
- A mirror can be used to download both dependencies and plugin artifacts, depending on repository mapping.
- `mirrorOf=*` redirects all matching repository requests to one endpoint. That endpoint must host or proxy every required artifact; Maven itself **does not merge multiple mirrors into a virtual repository**.
- Patterns such as `external:*` or `*,!internal` have specific meanings; if multiple mirrors are configured, Maven evaluates direct ID matching and matching rules per documentation.

Do not set `<mirrorOf>company-mirror</mirrorOf>` to the mirror's own ID when you actually want to mirror `central`. Do not choose `mirrorOf=*` if the internal repository manager is not fully prepared: doing so can prevent a project from downloading artifacts available in other repositories.

### 5.2. `servers`: Credentials by Actual Endpoint ID

If the mirror above requires login, the corresponding authentication configuration looks like:

```xml
<servers>
    <server>
        <id>company-mirror</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_PASSWORD}</password>
    </server>
</servers>
```

This is an XML snippet **placed inside settings**, not a standalone file, and contains no real username/password. Environment variables must be supplied by the machine/CI.

**Important note on ID:** Maven connects to the mirror `company-mirror`, so server credentials normally need `<id>company-mirror</id>`. The ID `central` is the mirrored repository, not the login account name. Accessing a separate deployment repository requires its own server ID matching `distributionManagement` in the POM.

In newer Maven versions, credential matching may also bind scheme/host/port to prevent sending credentials to a repository with the same ID but a different origin. When encountering permission errors, check **ID + real URL + Maven version policy**, not just the ID.

Never commit passwords/tokens to Git, even in template `settings.xml` files. Secrets should come from a CI secret store or protected user configuration. If using password encryption, follow the exact mechanism for your Maven version and manage keys properly; encryption alone does not replace access control policies.

### 5.3. `proxies`: Network Routing Path

Illustrative HTTP proxy configuration in settings:

```xml
<proxies>
    <proxy>
        <id>corp-proxy</id>
        <active>true</active>
        <protocol>http</protocol>
        <host>proxy.example.org</host>
        <port>8080</port>
        <nonProxyHosts>localhost|*.example.org</nonProxyHosts>
    </proxy>
</proxies>
```

A proxy lets Maven traverse a network that requires a proxy; it **does not** specify artifact versions, replace a mirror, or fix missing dependency declarations in the POM. If proxy authentication is needed, manage secrets using an organization-approved mechanism.

Quick lookup table:

| Issue | Where to fix first? |
| --- | --- |
| Download Maven Central through internal repository | `settings.xml` `<mirrors>` |
| HTTP 401 from mirror | `settings.xml` `<servers>` mirror ID, check credentials |
| HTTP 407 from proxy | `settings.xml` `<proxies>` / network authentication policy |
| Missing dependency in project | `pom.xml` `<dependencies>` |
| Raise Java compiler release | `pom.xml` or parent POM; also provision matching JDK |
| Maven plugin goal not executing | POM `<build><plugins><executions>` |
| Cache Maven in a different location | `localRepository` in settings or `-Dmaven.repo.local` |

## 6. Profiles in Settings Differ from Profiles in POM

**Settings profiles** support only an environment-oriented subset of elements:

- `<activation>`: conditions enabling the profile;
- `<repositories>` and `<pluginRepositories>`: dependency and plugin sources;
- `<properties>`: properties injected into the build environment.

Conversely, **POM profiles** can define project components such as `dependencies`, `build`, `plugins`, and `executions` permitted by the Maven model. Therefore, do not copy a POM profile containing `<build>` into a settings profile.

Example of a **complete settings.xml** using an internal repository via a profile (URLs are hypothetical):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0"
          xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
          xsi:schemaLocation="http://maven.apache.org/SETTINGS/1.2.0
                              https://maven.apache.org/xsd/settings-1.2.0.xsd">
    <profiles>
        <profile>
            <id>internal-repositories</id>
            <repositories>
                <repository>
                    <id>internal-releases</id>
                    <url>https://repo.example.org/repository/releases/</url>
                    <releases>
                        <enabled>true</enabled>
                    </releases>
                    <snapshots>
                        <enabled>false</enabled>
                    </snapshots>
                </repository>
            </repositories>
            <pluginRepositories>
                <pluginRepository>
                    <id>internal-plugins</id>
                    <url>https://repo.example.org/repository/maven-plugins/</url>
                </pluginRepository>
            </pluginRepositories>
            <properties>
                <organization.environment>dev</organization.environment>
            </properties>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>internal-repositories</activeProfile>
    </activeProfiles>
</settings>
```

`<activeProfiles>` enables a profile by ID; `-P` can be used to enable the corresponding profile when configured. The property `organization.environment` can be used in the POM when the profile is active. This is why two machines with identical `pom.xml` files but different settings can still produce different effective POMs/builds.

Things to avoid:

1. `activeProfiles` does not create repositories when a profile has not declared them.
2. Duplicate profile names between settings and POM have specific precedence/activation rules; do not treat them as an unconditional merge.
3. Do not use settings profiles for every build variation; rules belonging to the project's nature should live in the POM so they can be reviewed and versioned.
4. If a repository/pluginRepository requires authentication, verify the right server ID and origin, not just profile activation.

## 7. Java 17 Practice: One POM, Two Ways to Access Repositories

Create the structure:

```text
settings-boundary/
├── pom.xml
└── src/
    └── main/
        └── java/
            └── vn/example/settings/App.java
```

Contents of `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>settings-boundary</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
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
        </plugins>
    </build>
</project>
```

Contents of `src/main/java/vn/example/settings/App.java`:

```java
package vn.example.settings;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Maven settings boundary OK");
    }
}
```

With JDK 17+, a compatible Maven installation, and connectivity to a valid Maven repository (typically Central when no mirror is configured):

```bash
java -version
mvn --version
mvn -B clean package
java -cp target/settings-boundary-1.0.0.jar vn.example.settings.App
```

**Exact output of the final Java command**:

```text
Maven settings boundary OK
```

Do not use the output above to claim Maven's log is a single line. An actual Maven build also prints plugin/lifecycle logs and may download plugins on the first run. The POM has no runtime dependencies outside the JDK, yet still needs the declared Maven plugins to compile and package.

With this same POM, when an organization mandates routing through an internal repository manager, create settings with the appropriate `<mirror>`/`<server>` on the machine/CI and run:

```bash
# Settings file and repository must actually exist
mvn -s /path/to/corporate-settings.xml -B clean package
```

```powershell
# Windows PowerShell
mvn.cmd -s "C:\path\to\corporate-settings.xml" -B clean package
```

The resulting JAR and program stdout do not need to change merely because the artifact download route changed. However, if the internal mirror lacks plugins or has invalid credentials, the build will fail. The `repo.example.org` URLs and `/path/to/...` paths above are examples, **not usable endpoints without real configuration**.

## 8. Publishing Artifacts: Distinguishing distributionManagement and servers

When publishing JAR/POM artifacts to an organization's repository, `<distributionManagement>` belongs in the **POM**:

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.org/repository/maven-releases/</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.org/repository/maven-snapshots/</url>
    </snapshotRepository>
</distributionManagement>
```

This is an **XML snippet placed inside the `<project>` root**, not a standalone POM file. It specifies where artifacts are deployed, but should not carry credentials.

In the **settings** of the user/agent running deploy:

```xml
<servers>
    <server>
        <id>company-releases</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_PASSWORD}</password>
    </server>
    <server>
        <id>company-snapshots</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_PASSWORD}</password>
    </server>
</servers>
```

This is only an illustrative settings snippet without secrets. For a release version like `1.0.0`, the Maven Deploy Plugin normally uses the release repository; for `1.0.0-SNAPSHOT`, it normally uses `snapshotRepository`. `mvn package` produces local artifacts in `target`, `mvn install` installs into the local repository, and `mvn deploy` publishes to the remote repository when properly configured.

Three IDs must be clearly distinguished: `company-mirror` is for **downloading through a mirror**, `company-releases` is for **deploying releases**, and `company-snapshots` is for **deploying snapshots**. There is no single `<server><id>` that is always right for every case.

## 9. Reproducibility, CI, and Security Considerations

With the exact same Git revision and POM, builds can still differ because:

- Global/user settings differ, or CLI `-s` selects a different file.
- Repository mirrors serve different versions/plugins/caches.
- Credentials, proxies, CA certificates, or firewalls differ.
- Different active settings profiles alter properties/repositories.
- Local repositories differ, or SNAPSHOT artifacts/metadata differ.
- Maven Wrapper/JDK/Maven versions and CLI flags differ.

Implementation rules:

1. Version-control the **POM, parent/BOM, plugin versions, Maven Wrapper**, and JDK policy.
2. Manage machine/CI settings via **secret-free templates**, with clear mirror/server IDs.
3. Inject credentials from a secret store at runtime; avoid exposing secrets in logs and scope temporary settings files properly.
4. If the organization manages repositories through Nexus/Artifactory, configure mirrors so all developers use the same trusted source.
5. Record active profiles, effective POM, and JDK version when debugging differences across environments.
6. Avoid leaving `<offline>true</offline>` in user settings long-term without a reason: it affects all projects for that user; for a one-off test, use `mvn -o`.
7. Do not assume Maven's password encryption feature makes it safe to share settings containing secrets publicly; control keys, permissions, credential scopes, and CI access as well.

**Note:** Maven settings only controls Maven and components that respect that configuration. Plugins or applications making their own HTTP requests outside Maven Resolver may use different proxy/TLS mechanisms; the Wrapper downloader may also run before settings take effect.

## 10. Diagnosing Effective Settings and Effective POM

Three commands that assist investigation:

```bash
mvn help:effective-settings
mvn help:effective-pom -Doutput=effective-pom.xml
mvn help:active-profiles
```

- `help:effective-settings` shows settings configuration after merging, useful for verifying mirrors, repositories, profiles, and environment options.
- `help:effective-pom` shows project configuration after parent/profiles/defaults, helping inspect dependencies/plugins/lifecycle.
- `help:active-profiles` shows which profiles are currently activated.

These goals belong to the Maven Help Plugin, which may need to be downloaded on the first run. **Effective settings output and debug logs should be treated as potentially sensitive**; do not post them verbatim to public issues or unrestricted CI artifacts, even when some password fields are masked.

When suspecting the wrong settings file:

```bash
mvn -s /path/to/corporate-settings.xml help:effective-settings
mvn -s /path/to/corporate-settings.xml -B validate
```

`validate` only checks the model/lifecycle early and does not prove build goals can download plugins and dependencies. `mvn -X verify` can provide debug information, but logs must be scrubbed because they can reveal infrastructure metadata and URLs.

A troubleshooting workflow:

1. **POM cannot be parsed:** check XML, `<project>`, `modelVersion`, tags, and parent coordinates. Settings cannot fix a syntactically invalid POM.
2. **Dependency, parent, or plugin cannot be resolved:** verify coordinates/versions in the POM, then check mirrors, repository IDs, proxies, auth, and offline/cache in effective settings.
3. **HTTP 401/403:** check which endpoint Maven is connecting to (mirror or deploy repository), matching server ID, credential scope, and account permissions.
4. **HTTP 407:** check proxy configuration before rushing to change dependencies.
5. **Plugin goal does not run:** check POM `<build><plugins><executions>`, rather than looking for where to put goals in settings.
6. **Build differs between two machines:** compare Maven/JDK, settings, profiles, effective POM, local repository, and CLI options.
7. **Wrapper fails to download Maven distribution:** check the Wrapper script/URL/downloader; Maven settings may not apply during the bootstrap step.

## 11. Common Misconceptions

| Misconception | Correction |
| --- | --- |
| "`settings.xml` is a secondary POM." | It has its own environment-focused root/schema/elements, not a second project configuration. |
| "Settings profiles add `<dependencies>` and `<build>`." | Those structures belong in a POM/project profile; settings profiles are more restricted. |
| "Having a JUnit repository in settings automatically gives the JUnit dependency." | You must declare the dependency in the POM or inherit it from a parent. |
| "A mirror is a network proxy." | A mirror changes the Maven repository endpoint; a proxy is an HTTP(S) network hop. |
| "With `mirrorOf=central`, the server ID must be `central`." | If Maven actually connects to `company-mirror`, credentials normally use the mirror's ID. |
| "`mirrorOf=*` automatically merges all repositories." | It only redirects endpoints; the repository manager must proxy/aggregate sources itself. |
| "One server ID works for downloads and all deploys." | The ID must match the actual endpoint, and newer Maven versions enforce origin policies. |
| "User settings completely replaces global settings." | Maven merges them, with user settings taking precedence per model rules. |
| "Two machines with the same POM guarantee the same effective build." | Settings, profiles, JDK, Maven version, and cache can still cause differences. |
| "`-s` selects the POM file." | `-s` selects settings; `-f` selects the POM. |
| "With `<offline>true</offline>`, Maven will download missing dependencies." | Offline mode **does not download from remote** and requires a sufficient cache. |
| "You can post effective-settings for debugging without reviewing it first." | It can expose infrastructure configuration or secrets; review and redact first. |

## 12. Self-Check

**Question 1.** A project properly declares JUnit in its POM, but CI cannot reach Central and may only go through an internal repository manager. Where should you make changes?

**Answer:** Use CI's settings mirror/repository policy to route artifact downloads; do not change `groupId/artifactId/version` just because the network path changed. The repository manager must host or proxy the required artifacts.

**Question 2.** The team wants every project to use Java release 17 and a pinned compiler plugin version. Should `<build><plugins>` be placed in settings?

**Answer:** No. Put that policy in the POM or parent POM, and ensure the environment provides a matching JDK.

**Question 3.** A mirror has `id=company-mirror`, `mirrorOf=central`, and receives HTTP 401. Which server ID should be checked first?

**Answer:** `company-mirror` and its corresponding URL/credentials, because Maven connects to the mirror; also check the credential security mechanism of your Maven version.

**Question 4.** Two machines use the same POM, but one fails with `Non-resolvable parent POM`. What do you check?

**Answer:** Parent coordinates and `relativePath` in the POM; then check settings/mirrors/repositories, credentials, profiles, network, and cache on each machine. Do not immediately conclude the Java code or compiler plugin is broken.

## Official Documentation

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Configuring Maven](https://maven.apache.org/guides/mini/guide-configuring-maven.html)
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
- [Apache Maven — Guide to Using Proxies](https://maven.apache.org/guides/mini/guide-proxies.html)
- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven Help Plugin — effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
