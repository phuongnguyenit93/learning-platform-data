# Differences Between Workstation, IDE, and CI Caused by Maven Settings or Profiles

## 1. Same Git Commit, Three Different Build Results

In **Troubleshooting**, a frustrating phenomenon is:

- On a personal terminal, `mvn clean verify` gives **BUILD SUCCESS**.
- In IntelliJ IDEA/Eclipse, Maven import or tests report errors even though source code is unchanged.
- On CI, running what looks like the same command hits `401 Unauthorized`, `Could not resolve artifact`, missing plugins, wrong Java version, or a single profile activates and causes tests to fail.

**The cause usually does not sit in a single line of Java.** Maven builds the **effective build** from multiple inputs: parent/child POMs, global/user settings, active profiles, command-line user properties, Maven/JDK versions, environment variables, dependency repositories, and caches. IDEs also maintain their own Maven distribution choice, settings file, importer JDK, and test runners. CI may inject dynamically generated settings and omit developer secrets.

We must distinguish:

> **Same source code + same visible command** does not necessarily mean **same effective settings, active profiles, effective POM, JDK, dependency cache, and goal execution**.

The goal of this lesson is using **comparable evidence** instead of guessing or wiping entire caches.

### After this lesson you will be able to

1. Explain differences among `pom.xml`, global `settings.xml`, user `settings.xml`, and profiles.
2. Identify which profiles are activated from POM, settings, CLI, JDK, OS, or properties.
3. Distinguish `-s`, `-gs`, `-P`, `-D`, `-f`, local repositories, and mirrors.
4. Use Maven Help Plugin to safely inspect **active profiles, effective settings, and effective POM**.
5. Compare terminal, IDE, and CI across Maven distribution/JDK/settings/runner.
6. Run a Java 17 project with `dev` and `ci` modes via filtered resources and JUnit 5.
7. Handle typical failures: 401/403, stale SNAPSHOT caches, missing plugins, accidentally active profiles, offline mode, wrong JDK.
8. Design CI with **explicit profiles** and diagnostic reporting that never exposes credentials.

This guide uses **Maven 3.9.x**, **Java 17**, JUnit Jupiter **5.11.4**, and Maven Help Plugin **3.5.2** for illustration. Pinned versions ensure transparency, not a claim that they are the latest across all systems.

## 2. Maven Configuration Map: Where Does Data Come From?

```text
                      project source
                           |
          parent POM ---> pom.xml <--- child/module POM
                           |
                      POM profiles
                           |
     global settings.xml --+-- user settings.xml
      Maven installation        ~/.m2/
                           |
                     activeProfiles
       -P cli, implicit JDK/OS/property/file activation
                           |
        CLI user properties -D... / .mvn/maven.config
                           |
        Maven model building and plugin execution
                           |
                    EFFECTIVE BUILD
          (active profiles + effective POM/settings)
                           |
    JDK, Maven version, remote mirrors, local repository
                           |
            compile / test / package / verify
                           |
               artifact / reports / exit code
```

This is a **conceptual diagram**, not an absolute precedence order for every field. For example, mirror selection, plugin resolution, POM properties, and JVM system properties follow distinct rules; verify with Help Plugin tools and Maven logs.

### 2.1. What does `pom.xml` hold?

`pom.xml` is the **project model**, typically containing:

- `groupId/artifactId/version/packaging`.
- `dependencies` and `dependencyManagement`.
- `build/plugins` and `pluginManagement`.
- Profiles governing **how the project builds** (compiler, resources, tests, packaging).
- `repositories` and `pluginRepositories` when justified and permitted.
- `distributionManagement` for upload/publish targets.

The POM is normally committed to Git. Never place real tokens, passwords, user-specific absolute paths, or personal machine configs here.

### 2.2. Global `settings.xml`

In Maven 3.x, the standard location is:

```text
${maven.home}/conf/settings.xml
```

These settings ship with the **Maven installation**. If an IDE uses a different bundled Maven or CI installs Maven elsewhere, global settings may differ.

### 2.3. User `settings.xml`

Standard location:

```text
${user.home}/.m2/settings.xml
```

These settings belong to the **OS account running Maven**, and can contain proxies, mirrors, `localRepository`, repositories/profiles, and server credentials.

When both global and user settings exist, Maven **merges** them; **user-specific** settings generally take precedence on overlapping sections. A CI runner using a different home directory will not automatically have a developer's settings file.

### 2.4. An IDE is not a new standard settings layer in Maven core

An IDE can configure:
- Maven distribution: bundled, external, or Maven Wrapper.
- Selected user settings file and local repository path.
- Maven importer JDK and runner JDK.
- Checked profiles in the Maven tool window.
- Runner choice: **IDE-native JUnit** vs. Maven Surefire/Failsafe.
- Workspace environment variables and JDK/OS.

These choices **change how Maven is invoked and its environment**, rather than adding a new POM format defined by Maven core.

### 2.5. What are CI settings?

CI typically:
1. Checks out the same source from Git.
2. Provisions JDK/Maven on the runner.
3. Generates/supplies an **isolated user `settings.xml`** (with mirrors, servers, credentials, repositories).
4. Passes a specific set of profiles, `-D` properties, and goals.
5. Uses an ephemeral or restored local cache.
6. Uploads logs/reports.

Hence CI **is not automatically identical to a developer machine**, even when the YAML says only `mvn clean verify`.

## 3. Configurations That Frequently Diverge

| Item | Workstation | IDE | CI | Symptom |
| --- | --- | --- | --- | --- |
| Maven version | Globally installed Maven | Bundled/external/wrapper | Setup action/container | Different plugin behavior |
| JDK running Maven | Shell `JAVA_HOME` | Importer/runner JDK | Setup-java/container | `release version 17 not supported` |
| Global settings | Maven install A | Maven install B | Maven install C | Different mirror/proxy |
| User settings | `~/.m2/settings.xml` | IDE custom path | CI-generated settings | 401 or repo not found |
| Active profiles | Auto or `-Pdev` | Tool window checkboxes | `-Pci`/settings | Different resource/test behavior |
| CLI properties | Manual `-D...` | Run configuration | YAML/env flags | Different test parameters |
| Local repository | Long-lived cache | IDE-configured cache | Empty/ephemeral cache | Missing/stale SNAPSHOT |
| Repositories/mirrors | VPN/private repo | Different mirror | Proxy/firewall/allowlist | 403, 404, timeout |
| Offline mode | `-o` or settings | Offline checkbox | Runner lacks Internet | Cannot resolve plugin |
| Goals | `test` | IDE native JUnit | `verify` | Different Failsafe/quality gates |
| Locale/timezone | Dev machine | IDE JVM | UTC runner | Clock-dependent tests |
| File path/casing | Windows/macOS | IDE workspace | Linux runner | Resource not found |
| Environment variables | Shell profile | IDE launch env | CI secrets | Different activation |

**Check in order:** Maven/JDK and settings → active profiles/effective POM → repositories/cache → goals/tests → specific plugins. Do not start by wiping caches or bumping all plugins without evidence.

## 4. `settings.xml`: The Sections with Highest Impact

In Maven 3.x, settings typically look like:

```xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <localRepository>...</localRepository>
    <offline>false</offline>
    <servers>...</servers>
    <mirrors>...</mirrors>
    <proxies>...</proxies>
    <profiles>...</profiles>
    <activeProfiles>...</activeProfiles>
</settings>
```

This is an **illustrative skeleton only**, not a file usable verbatim since `...` are placeholders.

### 4.1. `localRepository`

Default value is typically:

```text
${user.home}/.m2/repository
```

A workstation with a cached SNAPSHOT/parent/plugin passes, while clean-cache CI must fetch from remote and hits 401 or missing artifact errors.

Changing `localRepository` only moves **where Maven reads and writes cache**; it does not fix wrong repository URLs, server IDs, or artifact versions. You can override temporarily via:

```bash
mvn -B -ntp -Dmaven.repo.local=/path/to/isolated-repo clean verify
```

Replace `/path/to/isolated-repo` with a valid directory for your OS. This creates/populates a fresh cache, triggering downloads that take time; use only to isolate causes without deleting the main cache.

### 4.2. `mirrors`

Conceptual configuration example:

```xml
<mirrors>
    <mirror>
        <id>company-mirror</id>
        <mirrorOf>central</mirrorOf>
        <url>https://repo.example.invalid/maven-proxy/</url>
    </mirror>
</mirrors>
```

- Mirrors can **change where Maven fetches dependencies and plugins**.
- `mirrorOf=central` applies to Maven Central by ID, not all endpoints.
- `mirrorOf=*` redirects many remote repositories through a single manager.
- The download endpoint's repository `id` and effective mirror ID can differ.
- A broken, unauthorized, or partially caching mirror breaks CI/IDE builds.

**Do not use the domain in this example to download artifacts:** `example.invalid` is intentionally invalid. The runnable lab POM later **does not require this mirror**.

Maven Resolver mirrors **do not automatically replace** the `distributionManagement` target used by Maven Deploy Plugin to publish.

### 4.3. `servers` and credentials

`servers/server/id` must match the repository/mirror ID used by Maven Resolver or Deploy Plugin. Keep credentials outside Git:

```xml
<!-- ILLUSTRATIVE SNIPPET: put in user/CI settings, never commit -->
<servers>
    <server>
        <id>company-mirror</id>
        <username>${env.MAVEN_REPO_USER}</username>
        <password>${env.MAVEN_REPO_TOKEN}</password>
    </server>
</servers>
```

When a developer has a token yet CI is not granted one:
- Local build PASSES via auth.
- CI reports **401** or **403**.
- Fix via proper credential injection, scopes, expiry, and server IDs.
- **Never embed tokens in `pom.xml` or `-Dpassword=...` as a workaround**.

### 4.4. `proxies`, offline, and plugin repositories

- `<proxies>` affects Maven connections to remote servers behind a proxy.
- `<offline>true</offline>` or `-o` forbids network access; uncached artifacts fail to resolve.
- `repositories` (project dependencies) and `pluginRepositories` (Maven plugins) serve separate roles; declaring a dependency repo alone does not cover a plugin from a private plugin repo.
- IDEs can have **Work offline** enabled even when the terminal runs without `-o`.
- Corporate CI networks may require custom CA truststore/TLS setup; never “fix” certificate errors by disabling TLS verification.

### 4.5. Settings profile differs from POM profile

A profile inside `settings.xml` accepts only environment-scoped sections:
- `activation`
- `properties`
- `repositories`
- `pluginRepositories`

Do not randomly put `<build><plugins>` or `<dependencies>` inside a settings profile like in a POM; they do not belong to the settings profile schema.

**Bottom line:** put **portable build logic** in the POM; put **network/auth/local machine policy** in settings. A settings profile can still supply properties consumed by the POM, so it **can alter build outputs**.

## 5. Maven Profiles: Activation Is the Biggest Source of Drift

A profile is a conditional set of overrides applied to the effective build. Profiles can be declared:
- In the project's `pom.xml` (per project).
- In global/user `settings.xml`.
- Legacy Maven versions had external profile mechanisms; do not rely on them as modern practice.

### 5.1. Activating with `-P`

```bash
mvn -B -ntp -Pci clean verify
mvn -B -ntp -Pdev clean verify
```

`-P` enables profiles by ID. Multiple profiles are comma-separated:

```bash
mvn -B -ntp -Pci,quality clean verify
```

If `quality` does not exist in project/settings, strictness varies across Maven versions. Maven 4 adds optional-profile syntax with prefix `?`; never pass a non-existent profile ID assuming Maven ran all quality gates.

### 5.2. `activeByDefault`

```xml
<profile>
    <id>dev</id>
    <activation>
        <activeByDefault>true</activeByDefault>
    </activation>
    <properties>
        <lab.mode>dev</lab.mode>
    </properties>
</profile>
```

In this POM, `dev` is active by default. **Whenever another profile in the same POM is activated**, e.g. `ci`, `activeByDefault` profiles in that POM are **automatically deactivated**.

This explains:
- Terminal without `-P` → `dev` active.
- CI passing `-Pci` → `dev` inactive, `ci` active.
- Filtered resources/tests behave differently despite identical source.

### 5.3. Activating via `settings.xml`

```xml
<activeProfiles>
    <activeProfile>ci</activeProfile>
</activeProfiles>
```

In user settings, this list activates profiles by ID for the Maven session. A `ci` profile may be defined in the POM; when settings activates it, even a terminal command **without `-Pci`** runs in `ci` mode.

Hence **reading the command line alone is not enough**; inspect effective settings and `active-profiles`.

If settings defines a profile with the same ID as a POM profile and both are active, settings profile properties can take precedence in applicable fields. **Avoid reusing the same ID for two semantically different configurations** and inspect the effective model instead of relying on intuition.

### 5.4. Implicit activation

Maven can auto-activate profiles based on:
- JDK version running Maven.
- OS family/name/arch/version.
- JVM/system/CLI property, e.g. `-Denv=ci`.
- File existence or non-existence.
- Other conditions supported by the Maven version.

Example POM profile based on a property:

```xml
<profile>
    <id>ci-by-property</id>
    <activation>
        <property>
            <name>build.environment</name>
            <value>ci</value>
        </property>
    </activation>
    <properties>
        <lab.mode>ci</lab.mode>
    </properties>
</profile>
```

When running:

```bash
mvn -Dbuild.environment=ci verify
```

the profile activates. If CI forgets the user property or the IDE omits it, the profile stays inactive. Thus, for release environments, **explicit `-Pci` is easier to audit than machine-dependent activations**.

### 5.5. JDK, OS, and file activation: caution across machines

A profile with:

```xml
<activation>
    <jdk>[17,18)</jdk>
</activation>
```

activates when Maven runs on JDK 17 yet stays inactive on JDK 21, even when `maven.compiler.release=17`.

A Windows OS profile activates on a developer laptop yet stays inactive on Linux CI. A `<file><exists>...` profile can activate due to a leftover local file absent on a clean CI checkout.

**Never hardcode absolute user paths in POM profile activations** if portable builds are the goal. When environment-specific files are necessary, log non-sensitive activation evidence and test both branches.

### 5.6. Profile effects and inheritance

A POM profile is not inherited verbatim by children as an unexpanded profile block. **The effects of activated profiles** (plugins, properties...) are merged into the effective model. In multi-module builds, profiles may activate differently depending on POM scope and activation context.

Do not assume `-Pci` activates the exact same block in every module if only some POMs declare that ID. Run `help:active-profiles` and `help:effective-pom` on the relevant modules.

## 6. Precedence Order: Know It Without Mystifying It

Reliable rules:
- User settings merge with global settings; user-specific values generally take precedence.
- Parent/child POMs, active profiles, and plugin configs are combined by the model builder into the effective POM.
- CLI `-P` activates profiles explicitly; `-D` passes user properties affecting activation and interpolation.
- Active profiles can override the same property. When multiple active profiles collide on a key, merge/precedence rules depend on profile location; **inspect effective output** instead of guessing.
- CLI `-s` overrides user settings; `-gs` overrides global settings.
- CLI `-Dmaven.repo.local=...` picks a different local cache path.
- Environment variables matter only when read by Maven, settings/POM, or plugins; they do not magically activate arbitrary profiles.

**Do not assume a single rigid precedence table applies universally across all settings, POMs, repositories, profiles, properties, and toolchains.** Each subsystem has its own merge/activation rules. Use introspection tools.

## 7. First Diagnostic Command Set — Without Editing Source

From the exact project root, in **each environment**:

```bash
mvn -version
java -version
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-settings
mvn -B -ntp org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

**Meaning:**
1. `mvn -version`: Maven distribution, Java version running Maven, Maven home, OS.
2. `java -version`: Java found by the shell; may differ from what Maven actually runs. If different, check `JAVA_HOME` and PATH.
3. `help:active-profiles`: exactly which profiles are active for this build/session.
4. `help:effective-settings`: merged global/user settings, repositories/servers/mirrors/proxies/profile info.
5. `help:effective-pom`: effective project model after parent inheritance and active profiles.

In practice, reduce noise with `-Doutput=...` or safe filters; **never blindly upload raw effective settings/POMs to chat, issues, or CI artifacts**.

### 7.1. Inspecting a specific property

```bash
mvn -q org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=lab.mode -DforceStdout
```

In our lab project configured as below, this prints `dev` by default, and `ci` when adding `-Pci`. Formatting/logging can vary by plugin invocation; check actual output.

### 7.2. Comparing with CI using non-sensitive data

A clean comparison record looks like:

```text
Commit: <Git SHA>
Maven: 3.9.x
JDK used by Maven: 17.x
Starting POM: ./pom.xml
User settings source: CI-generated (path, not content)
Active profiles: ci
Goals: clean verify
Selected modules: all
Local repository: ephemeral cache
Repository mirror: company mirror (ID only)
Surefire tests: N executed, F failures
Build result: FAILURE or SUCCESS
```

`<Git SHA>` and counts N/F are **report template placeholders**, not literal output. **Never record tokens, passwords, or headers** in reports just to be “thorough”.

### 7.3. Help Plugin also carries sharing risks

`help:effective-settings` masks passwords by default (in the Help Plugin version used here), yet has an option `showPasswords=true`. **Never enable that option when preparing logs to share**.

Effective POM can expose sensitive properties, URLs, or configs if secrets were misplaced in the project. Maven `-X` debug can print extra configs/system properties. Read outputs in a trusted runner/terminal; **redact at the source**, rather than relying entirely on CI masking.

## 8. Hands-on Lab: Java 17 Maven with `dev` and `ci` Profiles

This lab requires no private repository access, contains no real tokens, and demonstrates **identical source producing different resources under different profiles**. Then it uses settings to activate a profile and inspects the outcome.

### 8.1. Directory tree

```text
profile-diagnostics-lab/
├── pom.xml
├── lab-settings.xml             (settings file containing NO secrets)
├── ci-settings.xml              (settings file containing NO secrets)
└── src/
    ├── main/
    │   ├── java/dev/course/
    │   │   ├── EnvironmentReport.java
    │   │   └── App.java
    │   └── resources/build-info.properties
    └── test/java/dev/course/
        └── EnvironmentReportTest.java
```

Requirements: Maven 3.9.x, JDK 17+, terminal, and network access to download Maven plugins/JUnit on first run if uncached.

### 8.2. Complete `pom.xml`

Create `profile-diagnostics-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.course</groupId>
    <artifactId>profile-diagnostics-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <lab.mode>base</lab.mode>
        <lab.label>Maven profile lab</lab.label>
    </properties>

    <profiles>
        <profile>
            <id>dev</id>
            <activation>
                <activeByDefault>true</activeByDefault>
            </activation>
            <properties>
                <lab.mode>dev</lab.mode>
            </properties>
        </profile>
        <profile>
            <id>ci</id>
            <properties>
                <lab.mode>ci</lab.mode>
            </properties>
        </profile>
    </profiles>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <resources>
            <resource>
                <directory>src/main/resources</directory>
                <filtering>true</filtering>
                <includes>
                    <include>build-info.properties</include>
                </includes>
            </resource>
        </resources>

        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <expected.mode>${lab.mode}</expected.mode>
                    </systemPropertyVariables>
                </configuration>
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

**POM explanation:**
- Base `lab.mode=base` is a fallback if no profile is active.
- Profile `dev` has `activeByDefault=true`, so `lab.mode=dev` is used by default.
- Profile `ci` activates only when selected via `-Pci` or another activation trigger.
- When `ci` activates in the same POM, `activeByDefault` on `dev` turns off; `lab.mode=ci`.
- Resources Plugin substitutes `${lab.mode}` in that single resource file. Never enable filtering across binary resources as it can corrupt contents.
- Surefire passes Maven-resolved `expected.mode` to the test JVM; the test compares that property against the actual filtered resource.
- The identical test suite runs under both profiles. This lesson avoids special Java logic “guessing CI” from environment variables.
- The project deploys no artifacts and requires no credentials.

### 8.3. `build-info.properties`

Create `src/main/resources/build-info.properties`:

```properties
lab.mode=${lab.mode}
lab.label=${lab.label}
```

Both placeholders are substituted by Resources Plugin during `process-resources`. The output sits in `target/classes/build-info.properties` and enters the JAR after `package`.

**Never use tokens/passwords in resource filtering.** Interpolating an environment secret embeds it inside the packaged artifact and exposes it via the JAR.

### 8.4. `EnvironmentReport.java`

Create `src/main/java/dev/course/EnvironmentReport.java`:

```java
package dev.course;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.util.Properties;

public final class EnvironmentReport {
    private EnvironmentReport() {
    }

    private static Properties read() {
        Properties properties = new Properties();

        try (InputStream input = EnvironmentReport.class
                .getClassLoader()
                .getResourceAsStream("build-info.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                        "Missing build-info.properties");
            }

            properties.load(input);
            return properties;
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public static String mode() {
        return read().getProperty("lab.mode");
    }

    public static String label() {
        return read().getProperty("lab.label");
    }

    public static String summary() {
        return "MODE=" + mode() + "; LABEL=" + label();
    }
}
```

This reads the **resource filtered by Maven during the build**; the Java app never reads `pom.xml`, `settings.xml`, or CLI profiles directly. When a profile changes the built resource, Java output changes too.

### 8.5. `App.java`

Create `src/main/java/dev/course/App.java`:

```java
package dev.course;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(EnvironmentReport.summary());
    }
}
```

Under default profile `dev`, exact expected stdout:

```text
MODE=dev; LABEL=Maven profile lab
```

Under `-Pci`, exact expected stdout:

```text
MODE=ci; LABEL=Maven profile lab
```

### 8.6. `EnvironmentReportTest.java` — 3 JUnit 5 tests

Create `src/test/java/dev/course/EnvironmentReportTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class EnvironmentReportTest {
    @Test
    void filteredModeMatchesEffectiveModel() {
        String expected = System.getProperty("expected.mode");
        assertNotNull(expected, "Surefire expected.mode missing");
        assertEquals(expected, EnvironmentReport.mode());
    }

    @Test
    void labelIsStableAcrossProfiles() {
        assertEquals("Maven profile lab", EnvironmentReport.label());
    }

    @Test
    void interpolationWasCompleted() {
        assertFalse(
                EnvironmentReport.mode().contains("${"),
                "Resources filtering did not resolve lab.mode");
    }
}
```

**Three tests**:
1. Maven active profile property and filtered resource must match.
2. Label stays constant across both profiles.
3. Resource has no unresolved `${` placeholders left behind.

**Important limitation:** the test compares two representations within the same build; it **does not prove the profile the operator intended was the one actually selected**. If IDE/CI accidentally pick `dev`, `expected.mode` becomes `dev` too and the test still PASSES! Verify `active-profiles`/effective model and enforce explicit profile selection policies.

### 8.7. `lab-settings.xml`: settings profile touching no secrets

Create `profile-diagnostics-lab/lab-settings.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <profiles>
        <profile>
            <id>lab-settings</id>
            <properties>
                <lab.settings.marker>loaded</lab.settings.marker>
            </properties>
        </profile>
    </profiles>
    <activeProfiles>
        <activeProfile>lab-settings</activeProfile>
    </activeProfiles>
</settings>
```

This file **contains no passwords, tokens, mirror URLs, or private repositories**, making it safe for learning. It proves a profile in user settings activates without `-P`. It only sets a marker and **does not alter `lab.mode`** so the dev/ci comparison stays clear.

This acts as **alternative user settings**; `-s` overrides your usual user settings. Global settings may still merge depending on the Maven invocation and configuration.

### 8.8. `ci-settings.xml`: auto-activating a POM profile from settings

Create `profile-diagnostics-lab/ci-settings.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
    <activeProfiles>
        <activeProfile>ci</activeProfile>
    </activeProfiles>
</settings>
```

You do not need to redeclare profile `ci` inside settings; **the POM already defines `ci`**. Via `<activeProfiles>`, settings can enable a project profile of the same ID, making a command without `-Pci` still run in CI mode.

This demonstrates a **hidden configuration hazard**: someone reading `mvn clean verify` assumes the default profile ran, yet settings silently selected `ci`.

**Never commit CI settings containing credentials** into Git. Both lab files are completely non-sensitive; in real products, generate user/CI settings from a secret store when authentication is required.

## 9. Run Scenarios to Observe Differences

Run all commands below from the `profile-diagnostics-lab` root. Always use `clean verify` when switching profiles so stale resources from an earlier run do not persist.

### 9.1. No explicit profile

```bash
mvn -B -ntp clean verify
java -cp target/classes dev.course.App
```

In an environment **with no user/global settings auto-activating `ci` or overriding `lab.mode`**, expect:
- Profile `dev` active by default.
- Surefire runs 3 tests, 0 failures.
- Java stdout:

```text
MODE=dev; LABEL=Maven profile lab
```

**Required caveat:** if your current user settings already activate `ci`, output will differ. To run a truly controlled baseline, pass `-s lab-settings.xml` with this lesson's file and check global settings; `lab-settings` does not touch `lab.mode`.

### 9.2. Explicitly select the CI profile

```bash
mvn -B -ntp -Pci clean verify
java -cp target/classes dev.course.App
```

Expect 3 tests PASSING and stdout:

```text
MODE=ci; LABEL=Maven profile lab
```

Identical Java code and POM, yet `target/classes/build-info.properties` was filtered with a different value; inspect that file and compare against the source template.

### 9.3. Use alternative settings profile

```bash
mvn -B -ntp -s lab-settings.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -B -ntp -s lab-settings.xml clean verify
java -cp target/classes dev.course.App
```

Settings profile `lab-settings` is active, yet it does not change `lab.mode`. With no global/other settings interfering, POM `dev` stays default → dev stdout.

**Lesson:** an active profile does not automatically alter app behavior. Inspect **which fields the profile contributes**; do not blame a profile name without checking effective values.

### 9.4. Settings activating the POM's CI profile

```bash
mvn -B -ntp -s ci-settings.xml org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -B -ntp -s ci-settings.xml clean verify
java -cp target/classes dev.course.App
```

With the lab POM and settings file, expect:

```text
MODE=ci; LABEL=Maven profile lab
```

The build command **has no `-Pci`**, yet settings supplied `<activeProfile>ci</activeProfile>`. This shows why comparing bare `mvn ...` command lines between terminal and CI is insufficient.

### 9.5. Isolate user settings when your machine has custom config

If a developer machine's `~/.m2/settings.xml` sets a private mirror or unwanted activeProfile, pass `-s lab-settings.xml` to swap user settings during the test.

**Do not conclude the environment is 100% clean**: Maven still reads distribution global settings, `.mvn/maven.config` in the project, and environment variables. A reliable baseline must account for those inputs too.

### 9.6. Commands to verify profiles and properties

```bash
mvn -B -ntp -Pci org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
mvn -q -Pci org.apache.maven.plugins:maven-help-plugin:3.5.2:evaluate -Dexpression=lab.mode -DforceStdout
mvn -B -ntp -Pci org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

Inspect `lab.mode`, resource filtering, and Surefire `expected.mode` in the effective POM. **Do not treat a PASSING test as proof the right profile ran** without checking `active-profiles`.

## 10. Step-by-Step Comparison Between Terminal and IDE

An IDE may invoke a completely different Maven than the terminal. When diagnosing:

### 10.1. Check Maven distribution

- Terminal: `mvn -version`.
- IDE Maven settings: check whether **Bundled Maven**, **External Maven**, or **Maven Wrapper** is selected.
- CI: check Maven setup/container image/Maven Wrapper version.

Maven Wrapper (when the project includes `mvnw`/`mvnw.cmd` and wrapper config) standardizes the **Maven distribution**. It **does not guarantee** identical JDK, settings, profiles, or credentials.

If `./mvnw -version` differs from `mvn -version`, do not ignore that gap before comparing build failures.

### 10.2. Check JDK

- Terminal: `mvn -version` reveals the JDK Maven is actually running on.
- IDE: importer JDK and runner JDK can differ; IDE-native JUnit can pick yet another test JRE.
- CI: setup-java/container JDK and toolchains.

For example, a POM setting:

```xml
<maven.compiler.release>17</maven.compiler.release>
```

specifies the Java language/API target for a compatible compiler, yet **does not install JDK 17** or ensure identical JDK vendors/updates. Maven running on too old a JDK reports `release version 17 not supported`.

To use a separate build JDK, configure **Maven Toolchains** (`maven-toolchains-plugin` + machine-local `toolchains.xml`), decoupling Maven's JVM from the JDK used by toolchain-aware plugins. Configure and verify it rather than merely assuming a `toolchains.xml` file took effect.

### 10.3. Check profiles inside the IDE

In the Maven tool window:
- Inspect ticked/active Maven profiles.
- Check Run Configurations for `-P...` or `-D...` flags.
- Inspect the configured settings file path and local repository path.
- Run **Maven goal `clean verify`** from the IDE (not the IDE-native JUnit button) to compare cleanly.
- If the IDE supports it, capture `help:active-profiles` and `help:effective-pom` inside the exact same run context.

**A passing IDE test runner may have skipped Maven Failsafe/Checkstyle/JaCoCo goals** enforced by CI. Separate IDE-native test runs from the Maven lifecycle.

### 10.4. Stale IDE project reimport

After editing a POM, the IDE may retain an old project model until Maven reimport/reload. If terminal passes while the IDE reports import errors:
1. Check distribution/JDK/settings/profiles.
2. Reload/reimport the Maven project.
3. Classify whether the error is dependency resolution, project model, or Java compile.
4. If needed, run the exact same goal from the IDE's built-in terminal to separate IDE importer bugs from Maven CLI issues.

Do not start with **Invalidate All Caches** before identifying the cause; that wastes time without fixing wrong profiles or settings.

## 11. How CI Differs from Local and How to Configure It Cleanly

A CI pipeline may use CI-generated settings with server tokens:
- Settings files generated by `actions/setup-java` or container entrypoints.
- CI environment secrets for downloading/deploying, unavailable to forked pull requests.
- Private Maven mirrors reachable only over VPN/internal networks.
- Profiles activated via CLI or settings.
- JDK pinned via `setup-java`.
- Maven cache restored from prior runs.

### 11.1. GitHub Actions example for a secret-free lab

File `.github/workflows/maven-profiles.yml`:

```yaml
name: Maven profile diagnostics

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify-ci-profile:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Capture non-secret environment versions
        run: |
          java -version
          mvn -version

      - name: Show active Maven profiles
        run: |
          mvn -B -ntp -Pci org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles

      - name: Build with explicit CI profile
        run: mvn -B -ntp -Pci clean verify

      - name: Verify application mode
        run: java -cp target/classes dev.course.App

      - name: Keep Surefire test reports
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: surefire-ci-profiles
          path: target/surefire-reports/
          if-no-files-found: warn
          retention-days: 7
```

With the lab POM, the CI App step is expected to print:

```text
MODE=ci; LABEL=Maven profile lab
```

**Important:** this workflow is an instructional example—no deploys, no secrets. In production, pin Actions versions/commit SHAs, enforce protected branch rules, and never upload raw effective settings if they contain internal details. Uploading reports aids debugging on failure; it does not turn a Maven failure into a PASS.

### 11.2. When CI uses a private repository

In real environments, inject credentials into Maven settings via a CI secret manager; verify `server/id` matches the repository/mirror ID and never echo passwords into logs.

**Never push `settings.xml` containing tokens to Git.** A public build without access to a private repo cannot resolve private dependencies even from identical source. Never solve that by embedding tokens in POM URLs.

### 11.3. When both use `-Pci` yet CI still differs from local

Check:
- Global/user settings, mirrors/proxies/servers.
- Maven/JDK versions.
- Base image, OS, locale/timezone.
- `.mvn/maven.config`, env properties, and system properties.
- Repository contents, SNAPSHOT retention, local cache.
- Maven profiles using JDK/OS/file activation.
- Plugin version management and CI-specific environment settings.

**Explicit `-Pci` controls part of the configuration, not the entire environment.**

## 12. 401/403/404 and Dependency Resolution: Classify Before Fixing

| Symptom | Typical cause | Low-risk diagnostic step |
| --- | --- | --- |
| Local PASS, CI 401 | CI lacks token or wrong server ID | Check IDs, secret injection, scopes without printing tokens |
| CI 403 | Insufficient repo permissions, policy block | Check role, repository allowlist, IP/network policy |
| Plugin resolution fails only on CI | `pluginRepositories` or mirror lacks plugin | Compare effective settings, plugin repo URL/ID |
| Dependency 404 | Wrong GAV/version or endpoint | Compare exact GAV, repo policy, URL |
| Unresolvable parent POM | Remote/private parent, wrong `relativePath` | Compare reactor/root, settings/repo, and GAV |
| CI offline error | `-o`/offline settings or airgapped runner | Check offline flags, cached artifacts |
| TLS handshake/cert fail | Different truststore/CA | Configure valid CA/truststore; never disable TLS checks |
| Download timeout | Different proxy/firewall/DNS/VPN | Inspect network route and proxy |
| Local uses stale SNAPSHOT | Cache holds older snapshot | Controlled update/isolated repo; avoid blind deletion |
| Version range resolves differently | Repo metadata differs by mirror/cache | Pin released versions and verify dependency tree |

**Read HTTP status codes and endpoint IDs, yet never post Authorization headers, signed URLs, or raw `-X` logs onto public tickets.**

### 12.1. Does `-U` solve all cache issues?

`mvn -U` forces Maven to recheck updated SNAPSHOTs and missing releases per Maven policy. It **does not fix** wrong tokens, inactive profiles, wrong JDKs, or wrong repository URLs.

Example:

```bash
mvn -B -ntp -U clean verify
```

Use only after confirming the issue relates to remote metadata/cache and needs refreshing. Never confuse `-U` with wiping the local repo or re-downloading every immutable release JAR.

### 12.2. Using an isolated local repository when needed

```bash
mvn -B -ntp -Dmaven.repo.local=/tmp/maven-lab-cache clean verify
```

This is a **POSIX command**; on Windows pick a Windows-style path. It checks whether a long-lived local cache masked a missing dependency. With a clean cache, Maven must download fresh plugins/dependencies; do not mistake network issues on a clean cache for source code bugs.

## 13. Rarely Noticed Configurations with Major Impact

### 13.1. `.mvn/maven.config`

A project can commit `.mvn/maven.config` specifying default CLI arguments for Maven. For instance, `-Pci` or `-DskipTests` inside it affects builds even when someone types `mvn clean verify`.

**Always inspect this file inside real repositories when investigating**; in our lab we omit it to avoid hidden configuration dependencies.

When local/IDE/CI run different Maven versions, argument parsing for `maven.config` can also differ; never blindly copy complex option files from an IDE to CI.

### 13.2. `MAVEN_OPTS`, `JAVA_TOOL_OPTIONS`, and shell environment

- `MAVEN_OPTS` passes JVM options to the Maven process.
- `JAVA_TOOL_OPTIONS` affects all Java processes, including forked test JVMs.
- Certain Maven versions also support environment-argument injection (such as `MAVEN_ARGS` per version); verify your exact Maven distribution.
- Environment variables like `CI` can trigger profile activations or plugin behavior if configured.
- Locale/timezone and OS file separators affect date- or path-sensitive tests.

**Never dump the entire environment** to debug when runners hold secrets. Record only specific variable names and known-safe metadata.

### 13.3. Maven Toolchains

A project may declare:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-toolchains-plugin</artifactId>
    <version>3.3.0</version>
    <executions>
        <execution>
            <goals>
                <goal>toolchain</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <toolchains>
            <jdk>
                <version>[17,18)</version>
            </jdk>
        </toolchains>
    </configuration>
</plugin>
```

**This snippet is not part of the complete lab POM**, illustrating only how projects configure toolchains. The build host needs `~/.m2/toolchains.xml` declaring the matching JDK or configured discovery/selection.

Compiler and test plugins **can** use a toolchain JDK different from Maven's process JDK; inspect toolchain selection logs. `maven.compiler.release=17` sets only the language/API target, not the toolchain itself.

### 13.4. Maven 4 project settings differ from Maven 3

Maven 4 supports project-level `.mvn/settings.xml`, yet **ignores sensitive user-specific sections** like server credentials or `localRepository` inside project settings. Do not assume Maven 3.9.x reads that file the way Maven 4 does.

On Maven 3.9.x in this guide, focus on global/user settings and `-s`. When upgrading major Maven versions, read that version's settings reference and verify `effective-settings`.

## 14. Diagnosing a Real Case in Order

**Scenario:** a developer runs `mvn verify` and it PASSES, IDE shows `MODE=dev`, CI prints `MODE=ci` and a production-config test FAILS.

### Step 1: verify exact environments

In terminal and CI:
```bash
mvn -version
java -version
```

In the IDE, inspect Maven home and importer/runner JDKs. Never infer Maven version from the IDE project name.

### Step 2: verify settings inputs

- Do Maven user settings paths match?
- Is `-s custom-settings.xml` passed?
- Are global settings from different Maven distributions involved?
- Does a CI setup action generate a fresh `~/.m2/settings.xml`?
- Does the IDE enable offline mode, a different mirror, or another local repository?

No need to print credentials; compare only **paths, IDs, flags, and redacted URLs**.

### Step 3: verify active profiles

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:active-profiles
```

If local activates `dev` while CI activates `ci`, that difference is **intentional or unintentional configuration**. Decide which profile is supposed to be active per policy.

### Step 4: verify effective project model

```bash
mvn org.apache.maven.plugins:maven-help-plugin:3.5.2:effective-pom
```

Check `lab.mode`, plugin executions, resource filtering, dependency versions, profiles, and properties. For multi-module builds, inspect the failing module specifically.

### Step 5: verify actual outputs

Inspect `target/classes/build-info.properties` from the current build. Run:

```bash
java -cp target/classes dev.course.App
```

Seeing `MODE=ci` vs. `MODE=dev` proves the filtered content actually changed. Use `clean` to eliminate stale target outputs before testing when safe.

### Step 6: compare tests/goals/exit codes

- IDE-native JUnit can run tests without invoking Maven Resources Plugin the way CI does.
- Maven `test` does not equal `verify` when Failsafe/Checkstyle/JaCoCo bind to later phases.
- A profile can alter `skipTests`, test includes, or plugin configs.
- Compare `target/surefire-reports/` / `target/failsafe-reports/`, modules, and executed test counts.

### Step 7: fix the actual source of divergence

- If CI profile should be active: pass `-Pci` explicitly in CI and local verification commands.
- If IDE Maven distribution is wrong: standardize on Maven Wrapper or matching external version.
- If settings mirror/auth is wrong: fix settings/secret injection; never embed tokens in POM.
- If JDK is wrong: align Maven runner JDK/toolchains.
- If cache is stale: test an isolated repo or controlled `-U`.
- If an OS/file profile is non-portable: refactor to explicit properties/profiles or add coverage tests.

**Do not conclude it is fixed just because one machine PASSES**. Rerun in the environment that failed and compare exact effective configs/outputs.

## 15. Symptom Decision Matrix

| Divergence | First command/place to inspect | Key finding |
| --- | --- | --- |
| IDE compile fails, CLI passes | IDE Maven home/JDK, `mvn -version` | JDK/Maven mismatch |
| CI 401, local passes | User settings server IDs, secret injection | Missing credential/permission |
| CI fails to download plugin | `pluginRepositories`/mirror/offline | Different plugin source |
| CI produces different resource | `help:active-profiles` + filtered resource | Different profile/property |
| Local tests pass, CI ITs fail | `test` vs. `verify`, Failsafe reports | Different goal coverage |
| Same `-Pci`, different output | Effective POM/settings, `-D`/env | Different property/activation |
| Local has dependency, CI misses it | Isolated repo + dependency GAV | Stale cache/remote missing |
| IDE alone misses generated sources | Maven reimport, plugin executions | Stale IDE model |
| Profile active on Windows, not Linux | OS activation | OS-coupled build profile |
| Profile active on JDK 17, not JDK 21 | JDK activation | Different Maven runtime JDK |
| Build varies across CI runners | Java/Maven image, env, cache | Non-hermetic inputs |
| Full reactor differs from single module | `-pl/-am`, parent POM inheritance | Unbuilt modules/goals |

### 15.1. Should you run `mvn -X`?

`mvn -X` helps on deep issues (resolver transport, plugin config), yet is a **last resort**:
- Run only on private ephemeral runners when authorized.
- Never echo passwords/tokens.
- Never upload raw debug logs when CI uses credentials.
- Strip/redact sensitive fields before sharing for support.
- Never confuse `-q` or CI masking with foolproof protection.

Before turning on `-X`, most divergences can be diagnosed using `-version`, Help Plugin, standard logs, repository IDs/HTTP statuses, and Maven test reports.

## 16. Checklist to Keep Local, IDE, and CI Consistent

- [ ] Use the exact same source commit/tag and module selection.
- [ ] Pin Maven distribution, preferring Maven Wrapper when appropriate.
- [ ] Pin JDK 17/toolchain per policy; verify with `mvn -version`.
- [ ] Pin plugin/dependency versions in the POM; avoid arbitrary SNAPSHOTs/ranges.
- [ ] Enable CI/production profiles **explicitly** when needed.
- [ ] Never rely on an `activeByDefault` profile to implicitly choose a release environment.
- [ ] Track global/user/CI settings, `-s/-gs`, and local repo by path/ID without exposing secrets.
- [ ] Manage mirrors/proxies/repositories/pluginRepositories centrally and validly.
- [ ] Ensure Server IDs match effective repository/mirror IDs; store credentials in a secret store.
- [ ] Never expose CI secrets to untrusted pull requests.
- [ ] Avoid `-o`/offline or `-DskipTests` outside approved policy.
- [ ] Account for `.mvn/maven.config` and env flags when comparing effective invocations.
- [ ] Align IDE importer/runner Maven, JDK, and profiles with the intended Maven CLI build.
- [ ] Distinguish IDE-native JUnit from the Maven Surefire/Failsafe lifecycle.
- [ ] Capture `help:active-profiles` and `help:effective-pom` evidence in the failing environment.
- [ ] Build from `clean` to eliminate stale outputs.
- [ ] When suspecting cache, test an isolated `localRepository` instead of wiping blindly.
- [ ] Never upload raw `effective-settings`/`effective-pom`/debug logs containing internal data.
- [ ] Verify test counts, modules, goals, and CI exit codes.
- [ ] Re-verify the fix in the exact environment that originally failed.

## 17. Practice Exercises

1. State the global and user settings paths in Maven 3.x.
2. Explain how user settings merge with global settings.
3. How does a POM profile differ from a settings profile in allowed configuration elements?
4. Why can a local cache mask a missing dependency on CI?
5. How does `mirrorOf=central` differ from `mirrorOf=*`?
6. Why must `pluginRepositories` be checked separately when Maven plugins fail to resolve?
7. Distinguish `-s` from `-gs`.
8. Mechanically, how does `-Pci` differ from `-Dbuild.environment=ci`?
9. What happens to `activeByDefault` on profile `dev` when profile `ci` in the same POM is activated?
10. Why might a JDK-activated POM profile behave differently between IDE and CI?
11. Can an active profile in `settings.xml` make a command without `-P` run in `ci` mode?
12. Create the lab POM/Java/resources/tests; run `mvn clean verify` and count 3 unit tests.
13. Confirm stdout `MODE=dev; LABEL=Maven profile lab` when profile `dev` is active.
14. Run `-Pci clean verify` and confirm stdout `MODE=ci; LABEL=Maven profile lab`.
15. Inspect `target/classes/build-info.properties` across both builds.
16. Use `lab-settings.xml` to activate the settings profile and inspect `help:active-profiles`.
17. Use `ci-settings.xml` to activate the POM's `ci` profile without passing `-Pci`.
18. Why can `filteredModeMatchesEffectiveModel` PASS even if the wrong intended profile ran?
19. Which values does `help:effective-pom` reveal?
20. Should `help:effective-settings` be pasted verbatim into public issues?
21. Why can `-X` expose additional sensitive data in logs?
22. Does `maven.compiler.release=17` automatically install JDK 17 for CI?
23. How does Maven Toolchains decouple Maven's process JDK from the compiler JDK?
24. Is an IDE-native JUnit run equivalent to Maven `verify`?
25. When CI gets 401 while a developer machine PASSES, what checks avoid printing tokens?
26. When a stale local SNAPSHOT masks a bug, how does `-U` differ from an isolated repository?
27. If Maven 4 supports project settings, should credentials be committed into `.mvn/settings.xml`?
28. What risks do OS/file-activated profiles pose for CI runners/containers?
29. Propose safe non-sensitive metadata to include in a Maven bug report.
30. Design a CI gate verifying the right profile was active rather than merely checking passing unit tests.

## 18. Summary

When workstation, IDE, and CI yield different outcomes, **do not assume the code is broken or Maven is buggy**. Inspect the **effective inputs**:

- **Settings**: global/user/CI-specific, mirrors, proxies, repositories, credentials, and local cache.
- **Profiles**: POM/settings, `activeByDefault`, `-P`, property/JDK/OS/file activation.
- **Tools**: Maven/JDK versions, IDE importer/runner, wrapper, and toolchains.
- **Invocation**: goals, modules, `-D` properties, env flags, skip settings.
- **Outputs**: effective POM, active profiles, filtered resources, reports, and exit codes.

In the Java 17 lab, 3 JUnit tests verify the filtered resource. Identical source emits different stdout under different active profiles:

```text
MODE=dev; LABEL=Maven profile lab
```

versus:

```text
MODE=ci; LABEL=Maven profile lab
```

The critical skill is **knowing whether this difference is intentional or a configuration bug**, and proving it with `help:active-profiles`, `help:effective-settings`, and `help:effective-pom` instead of guessing.

## 19. Official Documentation

- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven Help Plugin — help:active-profiles](https://maven.apache.org/plugins/maven-help-plugin/active-profiles-mojo.html)
- [Apache Maven Help Plugin — help:effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html)
- [Apache Maven Help Plugin — help:effective-settings](https://maven.apache.org/plugins/maven-help-plugin/effective-settings-mojo.html)
- [Apache Maven Help Plugin — help:evaluate](https://maven.apache.org/plugins/maven-help-plugin/evaluate-mojo.html)
- [Apache Maven — Guide to Using Toolchains](https://maven.apache.org/guides/mini/guide-using-toolchains.html)
- [Apache Maven — Guide to Using Maven 3](https://maven.apache.org/guides/getting-started/index.html)
- [Apache Maven — Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
