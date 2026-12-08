# Comparing Maven Configuration Between Personal Machines and Build Machines (CI)

## 1. The Problem: Same Source Code, Different Build Outcomes

A Java project can **build successfully on a laptop yet fail on CI**, even when both check out the same commit and use the same `pom.xml`. Maven does not read only the POM: outcomes also depend on the Maven/JDK version, machine/user `settings.xml` files, repositories and mirrors, active profiles, CLI flags, Maven Wrapper, toolchains, networking, artifact cache, and build account permissions.

Typical scenarios:

- A personal machine already has dependencies or plugins cached in `~/.m2/repository`, whereas a fresh CI agent cannot download them from remote repositories.
- A personal machine has a `settings.xml` declaring valid mirrors and credentials; CI lacks a matching `server id` or does not receive the token.
- Local Maven runs on JDK 21 while CI runs on JDK 17, when the POM and plugins expect a specific Java release.
- Local builds enable a settings/POM profile not active on CI, altering effective dependencies or properties.
- Local runs `mvn package -DskipTests`, while CI runs `./mvnw -B clean verify`. Those two commands execute different steps.

**The goal of comparing configurations** is not copying your personal settings file verbatim onto CI. The goal is finding meaningful differences, pinning configurations that must match, allowing environment-specific differences where needed (such as credentials and endpoints), and protecting secrets.

Three input layers to distinguish:

1. **Project configuration:** `pom.xml`, parent POM, BOM, plugins, profiles, `.mvn/maven.config`, `.mvn/jvm.config`, and Maven Wrapper.
2. **Environment configuration:** global/user `settings.xml`, toolchains, `JAVA_HOME`, installed Maven/JDK, proxies, certificates, DNS, and local repository.
3. **Invocation configuration:** the Maven command, `-s`, `-gs`, `-P`, `-D`, `-o`, module selection, environment variables, and job secrets.

Seeing the same POM or commit **does not prove effective settings, effective POM, classpath, and build outputs are identical**.

## 2. Inventorying Configuration Sources Properly

### 2.1. User Settings and Global Settings

Maven uses two common settings layers:

| File | Default location | Role | Path override |
| --- | --- | --- | --- |
| Global settings | `${maven.home}/conf/settings.xml` | Settings applied to the installed Maven distribution | `-gs` / `--global-settings` |
| User settings | `${user.home}/.m2/settings.xml` | Settings scoped to the account executing Maven | `-s` / `--settings` |

Maven merges these two layers into **effective settings**; user settings takes precedence where override rules apply. The settings file in the CI runner account's home directory may differ from the interactive user's or agent admin's file.

When running:

```bash
mvn -s ci/settings.xml clean verify
```

Maven uses the specified file as **user settings** for that invocation instead of the default user settings path; the Maven installation's global settings can still contribute values. `-s` does not mean "merge in a third settings file." `ci/settings.xml` is only an example path and does not exist by default in every repository.

**Never store secrets in POMs or commit personal settings to Git.** User settings often contains infrastructure details or environment-specific credentials; the POM should contain shareable build model configuration.

### 2.2. Fields to Compare in settings.xml

| Element | Purpose | Differences that can cause failures |
| --- | --- | --- |
| `<localRepository>` | Where downloaded artifacts, plugins, and metadata are stored | Local cache holds artifacts missing on CI |
| `<mirrors>` | Redirects downloads from repositories to a mirror/repository manager | CI pulls from a different host or mirror lacks artifacts |
| `<servers>` | Authentication by `id` for repositories/mirrors | 401/403 from missing token, insufficient permissions, or ID mismatch |
| `<proxies>` | Connects through a configured proxy | One machine connects while the other is blocked |
| `<profiles>` | Sets settings properties, repositories, and pluginRepositories | Profile active locally is inactive on CI |
| `<activeProfiles>` | Explicitly lists activated settings profiles | Effective properties and repositories differ |
| `<pluginGroups>` | Groups searched when invoking plugins by prefix | `mvn custom:goal` fails only on CI |
| `<offline>` | Forbids network artifact downloads | Clean agent fails with missing artifacts |

Not all POM content is valid inside `settings.xml`. Settings profiles support only permitted settings elements such as properties, repositories, and pluginRepositories; do not place `<build><plugins>` inside a settings profile expecting Maven to process it like a POM.

### 2.3. Factors Outside settings.xml

- **Maven version and launcher:** `mvn -version`, Maven Wrapper `./mvnw -version`, `mvnw.cmd`.
- **JDK:** JVM running Maven, Compiler Plugin Java release, JDK selected by Maven Toolchains if configured.
- **Effective POM:** parent, profiles, BOM, dependencies, `pluginManagement`, and executions.
- **Actual command:** `clean verify` and `package` are not equivalent; `-DskipTests`/`-Dmaven.test.skip` alters test execution.
- **Environment variables:** `JAVA_HOME`, `MAVEN_OPTS`, `MAVEN_ARGS` in supported Maven versions, app/test env vars, and variables supplying credentials.
- **Cache:** a warm local repo can mask missing dependency/plugin download errors; snapshot metadata can also vary over time.
- **Container/CI:** image, truststore/CA, proxy/DNS, filesystem case sensitivity, timezone, locale, UID, and resource limits.
- **Project-level configs:** `.mvn/maven.config` holds Maven CLI arguments; `.mvn/jvm.config` holds JVM arguments for the Maven process itself and does not automatically alter the JVM of the built Java app running afterward.

## 3. Establishing Fair Comparison Conditions

Before comparing settings, verify both environments use the **same commit**, **required Maven/JDK versions**, **same modules**, and **same build command**. For example, on Linux/macOS from the root of a repository with a trusted Wrapper:

```bash
git rev-parse HEAD
git status --short
./mvnw -version
./mvnw -B clean verify
```

If the project has no Wrapper, substitute `mvn` and record the version. On Windows PowerShell, use `.\mvnw.cmd`. Before running a Wrapper from an untrusted source, inspect its scripts and download source. `verify` may run project-specific plugins or integration tests, so execute within your team's authorized build scope.

- `git rev-parse HEAD`: verifies the commit.
- `git status --short`: checks uncommitted changes that could make the laptop differ from CI.
- `-version`: shows the Maven version and Java runtime actually running Maven.
- `-B clean verify`: clean build in batch mode executing phases through `verify` per configured plugin goals.

When investigating errors, you can start with `validate` and Maven Help Plugin goals to inspect configuration before running a full build. Do not conclude "settings differ" if local actually ran `mvn test` inside module `app` while CI ran `mvn -B verify` from the root aggregator.

## 4. Inspecting Effective Configuration Instead of Reading Raw Files Alone

### 4.1. Effective Settings

```bash
mvn -B help:effective-settings
```

`help:effective-settings` computes the settings configuration Maven uses after merging global and user settings. It reveals mirrors, `localRepository`, `pluginGroups`, active profiles, settings repositories, and offline status.

When using an explicit user settings file:

```bash
mvn -s ci/settings.xml -B help:effective-settings
```

To save output inside a secured environment:

```bash
mvn -B help:effective-settings -Doutput=effective-settings.xml
```

**Warning:** Help Plugin masks passwords by default, yet output can still expose hostnames, internal URLs, usernames, and sensitive config values. Never enable `-DshowPasswords=true` when sharing logs/tickets. Never commit effective settings to Git or post raw diffs without checking and redacting protected info.

### 4.2. Effective POM and Active Profiles

```bash
mvn -B help:effective-pom
mvn -B help:active-profiles
```

`help:effective-pom` shows the project model after inheritance, profiles, and Maven rules; inspect plugin versions, POM repositories, `dependencyManagement`, goal executions, encoding, and compiler release. On supported Help Plugin versions, `-Dverbose` adds source annotations showing where configurations came from:

```bash
mvn -B help:effective-pom -Dverbose
```

`help:active-profiles` shows which profiles are active from POM, settings, and activation triggers. Profiles can be activated via `-P` or JDK, OS, property, or file conditions. **Identical effective settings does not guarantee identical effective POMs** if users pass different CLI flags or select different profiles.

Review output before sharing because the effective POM can also contain internal URLs or sensitive properties.

### 4.3. Maven/JDK and Toolchains

```bash
mvn -version
java -version
javac -version
```

If the project uses Wrapper, `./mvnw -version` is better evidence of the project's Maven runtime. The JDK running Maven can **differ from the JDK used by Compiler Plugin** when Maven Toolchains is enabled. In that case, also compare `toolchains.xml` on each machine, Toolchains Plugin, and Compiler Plugin Java release. Setting `maven.compiler.release=17` does not install JDK 17 by itself.

## 5. Safe Comparison Table for Teams

Do not just run `diff ~/.m2/settings.xml ci-settings.xml` and paste the result into a ticket: settings can contain tokens, usernames, proxy URLs, keys, and internal data. Compare **configuration semantics after redacting sensitive values**.

```text
FIELD                       PERSONAL MACHINE           BUILD / CI MACHINE
Git commit                  same-commit                same-commit
Maven / Wrapper             same-approved-version      same-approved-version
JDK Maven runtime           17                         17
Java compiler release       17                         17
User settings source        user home                  CI generated temporary file
Global settings             approved installation      approved build image
Mirror id                   corp-mirror                corp-mirror
Mirror host                 approved endpoint          approved endpoint
Server id                   corp-mirror                corp-mirror
Credential source           credential manager         CI secret manager
Active profile ids          standard-build             standard-build
Local repository            warm cache                 isolated/controlled cache
Command                     clean verify               -B clean verify
```

This table is only a template and **does not describe a real system**. You may record mirror/repository IDs and match status without putting tokens or passwords in reports. Avoid exposing workspace paths, hostnames, or account names unnecessarily.

One classification scheme:

- **Safe for approved internal reports:** Maven/JDK version, build command, profile IDs, plugin IDs, non-sensitive options.
- **Requires sharing permission review:** internal URLs/systems, usernames, local cache paths, CA/truststore paths, service names.
- **Never include in diffs or logs:** passwords, tokens, private keys, passphrases, secret-bearing environment variables.

## 6. Mirrors, Repositories, and Authentication: Common Divergence Points

### 6.1. Mirrors Redirect Download Targets

Maven can receive repositories from settings profiles, the POM, and parent/Super POM. Before downloading artifacts, `<mirrors>` rules map them to target endpoints. Illustrative example using a **non-existent `.invalid` domain**:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <mirrors>
        <mirror>
            <id>corp-mirror</id>
            <url>https://artifacts.example.invalid/maven-public</url>
            <mirrorOf>external:*</mirrorOf>
        </mirror>
    </mirrors>
</settings>
```

`external:*` matches external repositories, excluding `localhost` and `file:` sources per Maven semantics. `*` matches every repository ID. CI having a broad mirror while a personal machine does not can cause them to **contact completely different servers** despite using the same POM.

A single mirror does not merge multiple repositories by itself. To expose multiple upstreams behind one endpoint, a repository manager must be configured with matching proxy/group repositories. When multiple mirrors have overlapping rules, Maven prioritizes exact ID matches and then applies mirror selection rules; never rely on overlapping rules for load balancing.

### 6.2. Dependencies and Plugins Use Different Config Paths

- `<repositories>`: where Maven resolves application dependencies.
- `<pluginRepositories>`: where Maven resolves Maven plugins and plugin dependencies.
- `<mirrors>`: redirects download endpoints for matched repositories.
- `<pluginGroups>`: specifies groups searched when invoking plugins by prefix; does not grant network access by itself.

A `Plugin ... could not be resolved` error does not necessarily mean the dependency repository was misconfigured. Check `pluginRepositories`, mirrors, proxies, certificates, and plugin metadata.

### 6.3. Credentials and Server ID

In settings, `<servers>` entries are matched by `<id>`. If Maven downloads through mirror `corp-mirror`, credentials normally need an **ID matching the endpoint actually used**, not just the original ID `central`.

Illustrative **configuration snippet** using CI environment variables, containing no secrets:

```xml
<servers>
    <server>
        <id>corp-mirror</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_PASSWORD}</password>
    </server>
</servers>
```

Ensure CI actually populates both variables via its secret manager, the ID matches, the token is unexpired, and the account has repository permissions. **Never print environment variables or enable debug logging exposing credentials to "verify."**

**401** usually suggests missing/invalid authentication; **403** usually suggests insufficient permissions or policy rejection. HTTP codes alone are insufficient for root cause: still verify the endpoint, mirror rules, token, and repository manager messages.

### 6.4. Proxies, TLS, and Network Policies

CI may run inside a container missing an internal CA, with different DNS, different firewall rules, or an unconfigured proxy. Newer Maven versions enforce default policies restricting external HTTP repositories. When downloads succeed on a laptop yet fail with TLS errors in CI, install trusted certificates/truststores and fix network configs rather than disabling TLS verification.

## 7. Profiles and Environment Variables

Maven settings profiles can declare **properties, repositories, and `pluginRepositories`**, activated via `activeProfiles` or CLI `-P`. POM profiles can also modify plugin configuration, dependencies, and build behavior per POM rules.

For example, local may have a `developer` profile enabled in settings setting `build.mode=dev`, while CI enables `release` or no profile. If the POM filters resources using that property, identical source code produces different artifacts.

A property can come from Maven CLI `-D...`, a POM/settings profile, or an environment variable read by a plugin. Always record **the exact command + active profiles + effective POM/settings**. Avoid letting personal settings arbitrarily alter release-affecting artifact values without team consensus.

## 8. Cache and Snapshots: Why "Works on My Machine" Is Not Enough

The local repository typically resides under `~/.m2/repository` and can be changed via `<localRepository>` or `-Dmaven.repo.local`. It caches artifacts and metadata; a build may succeed solely because artifacts were already cached.

You can test fresh downloads using an isolated local repository, **only when repository/network access and disk space permit**:

```bash
mvn -B -Dmaven.repo.local=.mvn-local-check clean verify
```

`.mvn-local-check` holds the newly downloaded cache; add it to ignore rules and never commit artifacts or caches to Git. Never delete the machine's main cache just to test: that wastes bandwidth and can disrupt other projects.

With `SNAPSHOT`s, version ranges, or metadata-driven artifacts, two builds at different times can fetch different bytes. When reproducibility matters, enforce release policies and pinned dependency/plugin versions, verify artifact sources, and never rely on a personal machine's cache happening to hold an older copy.

## 9. Java 17 Example: Two Different Settings Produce Different Build Resources

This example uses **two credential-free settings files** to demonstrate how identical POM and Java code can yield different outputs when settings profiles differ. This is a lab demonstrating configuration scope, not a recommendation to package differing production artifacts per machine.

### 9.1. Directory Tree

```text
settings-compare/
├── pom.xml
├── examples/
│   ├── local-settings.xml
│   └── ci-settings.xml
└── src/
    └── main/
        ├── java/demo/settings/App.java
        └── resources/build-origin.properties
```

File `examples/local-settings.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <profiles>
        <profile>
            <id>local-env</id>
            <properties>
                <build.origin>LOCAL</build.origin>
            </properties>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>local-env</activeProfile>
    </activeProfiles>
</settings>
```

File `examples/ci-settings.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <profiles>
        <profile>
            <id>ci-env</id>
            <properties>
                <build.origin>CI</build.origin>
            </properties>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>ci-env</activeProfile>
    </activeProfiles>
</settings>
```

Both files differ only in profile ID and property value, with no mirrors or auth; no internal repository is needed to run the example.

### 9.2. Complete POM

File `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>settings-compare</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>build-origin.properties</include>
                </includes>
            </resource>
        </resources>
        <plugins>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

Maven Compiler Plugin uses Java release 17, and Resources Plugin processes the filtered resource file. File `src/main/resources/build-origin.properties`:

```properties
origin=${build.origin}
```

`${build.origin}` is substituted by Maven during the process-resources phase; **it is not a Java runtime expression**.

File `src/main/java/demo/settings/App.java`:

```java
package demo.settings;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        Properties props = new Properties();
        try (InputStream input =
                App.class.getResourceAsStream("/build-origin.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing build-origin.properties");
            }
            props.load(input);
        }
        System.out.println("Build origin: " + props.getProperty("origin"));
    }
}
```

### 9.3. Building with Local Settings

From `settings-compare/`, run with an appropriate Maven/JDK:

```bash
mvn -s examples/local-settings.xml -B clean package
java -cp target/classes demo.settings.App
```

Stdout **of the second `java` command** is:

```text
Build origin: LOCAL
```

Use the following goal to inspect which profile is active:

```bash
mvn -s examples/local-settings.xml -B help:active-profiles
```

In this run, profile `local-env` is active and supplies `build.origin=LOCAL` for resource filtering.

### 9.4. Building with CI Settings

```bash
mvn -s examples/ci-settings.xml -B clean package
java -cp target/classes demo.settings.App
```

Stdout of the **second `java` command** is:

```text
Build origin: CI
```

Source code, POM, and input resource did not change. `-s` chose different settings, causing a different property value to be filtered into `target/classes/build-origin.properties`; when Java reads that file from the classpath, its output changes accordingly.

`clean` removes previous output before building so resources from an earlier run do not linger. You can inspect `target/classes/build-origin.properties` after each run and run `jar tf target/settings-compare-1.0.0.jar` to confirm the JAR contains the file. `jar tf` only lists entries without printing file contents; inspecting exact bytes or contents requires suitable tooling.

**Takeaway:** if an enterprise requires artifacts to be identical across every machine, manage artifact-affecting properties in one unified source and test reproducibility. Personal settings should hold approved environment differences, never becoming a hidden source of product behavior.

## 10. Ordered Diagnostic Workflow When CI Is Red and Local Is Green

1. **Confirm same commit, clean working tree, same build goals, and same module selection.** Never compare two runs with different targets and blame settings.
2. **Compare Maven version and JDK.** Check Wrapper, `mvn -version`, `JAVA_HOME`, Toolchains, and compiler release.
3. **Compare effective settings after safeguarding secrets.** Compare mirrors, server IDs, profiles, proxies, offline status, `localRepository`, and where settings files are loaded from.
4. **Compare effective POM/profiles.** Check dependency/plugin versions, parent POM resolution, Java release, and actual property values.
5. **Compare dependency and plugin repositories separately.** Identify the real download endpoints after mirrors, authentication, and HTTP/TLS.
6. **Check cache effects.** When permitted, test with an isolated local repo or clean CI agent rather than relying on a warm cache.
7. **Classify failures by stage.** Model/parent POM errors, plugin resolution, compilation, test discovery, runtime, and artifact publishing each require different fixes.
8. **Fix at the right configuration layer.** Build policy → POM; Maven runtime → Wrapper; JDK → image/toolchain; mirrors/tokens → settings and secret manager; command → pipeline; test environment → fixture/service setup.
9. **Verify in a clean environment.** Re-run with the exact same versions and commit, record non-sensitive evidence, and document verification rules for the project.

## 11. Quick Error Lookup Table

| Symptom | Check first | Resolution |
| --- | --- | --- |
| `Could not resolve dependencies` on CI | Mirrors, repositories, offline mode, cache, artifact version | Verify endpoint and artifact existence; check permissions/network |
| `Plugin ... could not be resolved` | `pluginRepositories`, mirrors, local cache, repository manager | Fix plugin/metadata source; do not just add dependency repositories |
| 401/403 on CI | Server ID, token, secret availability, access permissions | Align ID and permissions with the mirror/repository actually used |
| Proxy/TLS errors | Proxy, certificate truststore, DNS, image, firewall | Configure trusted network/CA; never disable TLS casually |
| Java release/bytecode errors | Maven JDK, Toolchains, Compiler Plugin, runtime JDK | Align JDK and release/target settings |
| Test count mismatch | CLI `skipTests`, Surefire version, test discovery, profiles | Inspect command and Surefire reports; do not just read `BUILD SUCCESS` |
| Works only on personal machine | Unpublished artifact, stale cache, personal settings | Test against clean cache and standard repositories |
| Tests fail by timezone/locale | CI environment, encoding, file paths, system clock | Make tests environment-independent or control runtime env |
| Plugin prefix works only locally | `pluginGroups`/metadata, Maven version | Use full plugin group/coordinates with version |
| Effective settings match yet artifacts differ | Effective POM, CLI flags, JDK, plugin inputs, snapshots | Broaden comparison rather than blaming settings alone |

## 12. Configuration Policy and Handoff

An organization should clearly separate:

- **Git:** POM, plugin/dependency versions, verified Maven Wrapper, secret-free project-level configuration.
- **CI image/pipeline:** JDK, build commands, module selection, test environment, proxy/CA, cache policy, and reproducibility parameters.
- **Environment settings:** mirrors, repositories, server IDs, proxies, and approved differences between personal machines and CI.
- **Secret manager:** passwords, access tokens, private keys, CI credentials; never commit them in repository settings files.
- **Build report:** Maven/JDK version, profile IDs, command, artifact/test summary, checksums if needed; sensitive fields must be redacted.

Short verification template that can be saved per environment:

```text
Git commit:
Build command:
Maven / Wrapper version:
JDK running Maven:
Compiler release / toolchain:
User/global settings source:
Mirror and repository IDs (sanitized):
Active profile IDs:
Effective dependency/plugin versions:
Local repository and cache policy:
Network, proxy and CA policy:
Test summary:
Artifact checksum:
Approved differences:
```

The objective is not making two machines physically identical, but **aligning critical inputs or explaining and managing every approved difference**.

### Official Documentation

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Settings Model](https://maven.apache.org/ref/3-LATEST/maven-settings/settings.html)
- [Apache Maven — Help Plugin: effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
- [Apache Maven — Help Plugin: effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven — Help Plugin: active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html)
- [Apache Maven — Using Mirrors for Repositories](https://maven.apache.org/guides/mini/guide-mirror-settings.html)
- [Apache Maven — Multiple Repositories](https://maven.apache.org/guides/mini/guide-multiple-repositories.html)
- [Apache Maven — Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
