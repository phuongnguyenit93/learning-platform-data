# Reading Compatibility Warnings and Release Notes Before Upgrading Maven

## 1. Starting with the Question: What Will Upgrading to a New Version Change?

In **Maven Upgrades**, reading release notes is not a formality. Maven orchestrates the entire build: it reads the POM, builds the effective model, resolves dependencies and plugins, executes compile/test/package, interacts with repositories, produces artifacts, and integrates Maven extensions.

When changing the Maven Core version, **the same Git commit and the same `mvn clean verify` command can still produce different results**. The reason is not necessarily that Java code changed. A newer Maven can tighten POM validation, change dependency ordering, change HTTP transport, drop backward compatibility for plugin APIs, or alter defaults from the Super POM.

Real examples from official release notes:

- **Maven 3.8 → 3.9:** Resolver defaults to native HTTP instead of Wagon; Maven no longer implicitly injects an old `plexus-utils` library into the plugin classpath; `.mvn/maven.config` changes how arguments are parsed; plugin validation can emit warnings.
- **Maven 3.9 → 3.10.0:** Resolver 2.x, stricter POM validation, changed dependency classpath ordering, changed Super POM defaults, and tighter origin restriction for repository credentials.
- **Maven 3 → Maven 4:** is a **major migration**; Maven 4 requires Java 17 to **run Maven**, and POM/plugins/CI lifecycle changes need separate testing.

**A new WARNING can be an early remediation notice, or it can signal an error that will become an ERROR in a later release.** Evaluate warnings based on **release note items + build evidence**, not just by counting yellow lines.

### Lesson Objectives

After studying this lesson, you will:

1. Locate the exact Maven releases history, version-specific release notes, full changelog, and migration guide.
2. Understand how to read `Potentially Breaking Changes`, `Known Issues`, `Security Hardening`, `Notable Changes`, `Plugin Validation`, and Java requirements.
3. Distinguish upgrading Maven Core from upgrading plugins, Maven Wrapper, and the JDK.
4. Create a risk register table: which change, which system is affected, how to test, how to fix, and rollback.
5. Build a Maven Java 17/JUnit 5 project with **4 tests** as a baseline/candidate comparison fixture.
6. Compare effective POM, profiles, dependency graph, test reports, and artifact bytes—not just `BUILD SUCCESS`.
7. Plan CI to run two Maven versions in parallel before switching production.
8. Handle common errors without disabling validations or putting secrets into logs.

This lesson uses Maven 3.9.16 and Maven 3.10.0 as **concrete examples**; the content focuses on the general upgrade workflow. Before any real upgrade, always check Apache Maven's **latest release history** rather than treating the versions in this lesson as mandatory targets.

## 2. Official Documents to Open

### 2.1. Maven Releases History

Page: https://maven.apache.org/docs/history.html

Identify:
- Version, release date, version branch.
- Status: **General Availability (GA)** vs **Release Candidate/Beta**.
- Required Java Version.
- Currently supported branches, EOL/EOS notices.
- Links to release notes, announcements, and reference documentation.

**Do not equate an RC build with a production GA release.** You can use an RC to test compatibility and provide feedback, but production rollout decisions must follow organizational policy/risk.

### 2.2. Version-Specific Release Notes

Examples to read:
- https://maven.apache.org/docs/3.9.0/release-notes.html
- https://maven.apache.org/docs/3.9.16/release-notes.html
- https://maven.apache.org/docs/3.10.0/release-notes.html
- https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html

**If you are upgrading from Maven 3.8.9 to 3.10.0, do not read only the 3.10.0 page.** You need to review breaking changes introduced when entering the 3.9 branch and then into 3.10. Bug fixes in 3.9.16 do not make 3.9.0's breaking changes irrelevant.

### 2.3. All Release Notes, Full Changelog, and Issue Tracker

Release notes are aggregated at https://maven.apache.org/release-notes-all.html.

On each page:
- Read the release notes overview.
- Read **Known Issues**.
- Read **Potentially Breaking Core Changes**.
- Follow **Full changelog/GitHub release** if an issue relates to your project's error.
- Check whether the fix is in the target version or only merged/unreleased.
- Review recommendations specifically for users coming from a given version series.

An issue containing the word "resolver" does not automatically prove it explains every dependency resolution failure. You need matching version, symptoms, trigger conditions, and reproduction.

### 2.4. Maven Plugin Release Notes Are a Separate Source

**Maven Core ≠ Maven Plugins.** Updating Maven from 3.9 to 3.10 does not mean all Maven Compiler/Surefire/JAR/Deploy Plugins in the POM are also updated.

Also check:
- Maven Compiler Plugin, Maven Surefire, and Failsafe.
- Maven Resources Plugin and JAR/WAR/Shade/Assembly packaging plugins.
- Install/Deploy/Release Plugins.
- Maven Enforcer Plugin, JaCoCo, Checkstyle, PMD, SpotBugs.
- Company/internal plugins and `.mvn/extensions.xml`.
- Maven Wrapper Plugin if the project pins the tool version with the wrapper.

**Do not bundle upgrading Maven Core, JDK, all dependencies, and plugins into one giant change** if they can be separated. When errors appear, changing fewer variables at once makes root-cause identification easier.

## 3. Reading Release Notes by Risk Level

| Document Section | Question to Answer | Decision It Can Lead To |
| --- | --- | --- |
| Required Java Version | Which JDK does the new Maven run on? | Block upgrade if CI lacks that JDK |
| Potentially Breaking Changes | Which API/config/default changed? | Create specific migration test cases |
| Known Issues | Does a known bug match our system? | Change version/canary or defer |
| Security Hardening | Is repository auth/extension tightened? | Retest server IDs, TLS, origin |
| Notable Features | Which behavior/default changed even if not labeled breaking? | Compare artifacts, classpath, outputs |
| Deprecations | Which config relies on old behavior? | Fix POM/plugin before major upgrade |
| Plugin Validation | Warnings on custom/old plugins? | Upgrade plugin or fix integration |
| Full Changelog | Is there a fix matching specific symptoms? | Cross-check issue and test |
| Migration Guide | Is there a prepare-test-migrate order? | Split phases, preserve rollback |
| Release History | Stable or prerelease? Supported? | Pick the right candidate |

### 3.1. How Should Severity Be Classified?

- **BLOCKING:** Maven does not start due to JDK requirement; build/required tests fail; auth/repository failure; artifact breaks contract; known issue directly affects the release pipeline.
- **HIGH RISK:** changes dependency/classpath/order, POM validation, plugin API, deploy semantics, or security origin that has not yet been tested.
- **ACTIONABLE WARNING:** deprecated plugin, duplicate configuration, or unsupported plugin API that may not fail on baseline yet but should be fixed.
- **INFORMATIONAL:** log/format/performance improvements that do not cause breakage in verified use cases.

**You cannot judge severity solely from the words WARNING/ERROR in logs.** A duplicate plugin warning in older Maven can become a model error in a newer version; a deploy-related breaking change may not surface during `mvn test`.

### 3.2. Template for Recording a Finding

```text
Upgrade path: Maven 3.9.16 -> 3.10.0
Official source: 3.10.0 release notes, Potentially Breaking
Change: stricter POM model validation
Potentially affected: parent pom.xml, build.plugins
Symptom: duplicate plugin declaration once warned, now fails model
Risk: required CI gate blocks all modules
Mitigation: merge duplicated plugin declarations
Evidence needed: baseline warning + candidate clean verify
Owner: build maintainers
Gate: full reactor, JUnit/IT, quality, packaging
Decision: NO-GO until POM fixed and verification passes
Rollback: restore previous Maven Wrapper/CI distribution
```

This is a **report template**, not the result of an actual run. It can be used for each entry in the upgrade risk register.

## 4. Key Warnings When Upgrading Maven 3.8 to 3.9

### 4.1. Resolver Transport: Wagon → Native HTTP

According to the Maven 3.9.0 release notes, Maven Resolver changed the default transport to **native HTTP**. A project that downloads through a corporate proxy or private Maven repository may observe different behavior.

High-risk situations:
- Custom Wagon transport extension.
- Proxy/firewall, TLS certificate trust.
- Mirror/credential configuration in `settings.xml`.
- Repository manager with special HTTP behavior.
- Scripts comparing logs/metadata tightly coupled to the old transport.

If you encounter 401, timeouts, or TLS failures after upgrading, check **mirror URL, server ID, proxy, CA/truststore, and transport config**; do not disable HTTPS verification or hardcode tokens in the POM.

### 4.2. `plexus-utils` Is No Longer Implicitly Injected

Older Maven plugins may rely on `plexus-utils` without declaring the dependency, because Maven previously injected the library into the plugin classpath.

Starting in Maven 3.9, this implicit compatibility behavior was removed. Symptoms can include:
- `NoClassDefFoundError`.
- Plugin invocation failure inside a Mojo.
- A plugin works on Maven 3.8 but fails when running Maven 3.9.

**Fix approach:** upgrade the plugin to a version that declares its dependencies explicitly; for a custom plugin, add the explicit Maven plugin dependency and an integration test. Do not insert `plexus-utils` into every application dependency section, as this is a **plugin classpath** issue, not Java business code.

### 4.3. Legacy `RepositorySystem` API

Some plugins/extensions bootstrap `RepositorySystem` using old APIs/`ServiceLocator`. Maven 3.9 prevents that approach; plugins must use the instance provided by Maven.

When seeing stack traces related to Maven Resolver, identify the **failing plugin artifact/version**, read the corresponding issue, and fix it using supported APIs. Continuously upgrading Maven to newer versions does not guarantee custom plugins will become compatible on their own.

### 4.4. `.mvn/maven.config`: One CLI Argument per Line

Release notes emphasize: in Maven 3.9, **each line of `.mvn/maven.config` is interpreted as a single argument**.

Example you should not keep under old assumptions:

```text
-B -ntp -Pci
```

To match Maven 3.9 argument parsing:

```text
-B
-ntp
-Pci
```

Each line is **an independent argument**; for options with values, verify exact syntax for the version. Do not rely on the shell parsing these files the same way it parses a command line.

An IDE importer, Maven Wrapper, and CI pipeline sharing `.mvn/maven.config` can all be affected. Inspect the file before upgrading rather than waiting for the build to fail.

### 4.5. Properties, Warnings, and Plugin Validation

Maven 3.9 cleans up user/system property handling and adds **plugin validation** reporting plugins that use unsupported APIs or conventions.

Distinguish between:
- An actual Java compile error.
- Incorrect plugin configuration.
- Deprecated/unsupported Maven internal API in a plugin/extension.
- Changed property/CLI behavior warnings.
- Warnings generated by a plugin itself vs Maven core.

**Silencing warning logging does not fix the plugin.** Find the `artifactId`/version, upstream issue, and supported API, then upgrade the plugin to one compatible with the target Maven.

### 4.6. Why Must You Read Both 3.9.0 and 3.9.16 Notes?

A newer patch release page may list only regression fixes from the latest patch. However, when **coming from 3.8.x**, breaking changes introduced in **3.9.0** remain in effect. Do not look only at a "No known issues" note on a newer patch and conclude the entire migration is risk-free.

## 5. Changes to Read Carefully Before Maven 3.9 → 3.10.0

Maven 3.10.0 uses **Resolver 2.x** and still allows running Maven Core on **Java 8+** like the 3.9 branch. However, the release notes contain items that can cause significant build differences.

### 5.1. Stricter POM Validation

Maven 3.10.0 raises validation strictness: many old POM warnings become errors.

Categories to check:
- Duplicate plugin declarations.
- Version strings with invalid characters.
- Malformed SNAPSHOT versions.
- Malformed/reserved repository IDs.
- Invalid parent `relativePath`.
- Artifact/metadata coordinates rejected by Resolver.

**Counterexample** inside a `<build><plugins>`:

```xml
<!-- WRONG: two declarations for the same plugin -->
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
</plugin>
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <release>17</release>
    </configuration>
</plugin>
```

Merge into a single declaration:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.14.1</version>
    <configuration>
        <release>17</release>
    </configuration>
</plugin>
```

These are only snippets inside `<plugins>`, **not standalone POMs**.

The release notes mention the workaround `-Dmaven.resolver.validation=off`. Use it only to **isolate the root cause** in a diagnostic environment; do not use it to force a release gate to PASS by disabling invalid-model checks. Fix the POM and re-verify without the workaround.

### 5.2. Classpath Ordering Changes with Resolver 2.x

Dependency graph traversal/classpath order can change from **pre-order/depth-first** to **level-order/breadth-first**. When duplicate classes, duplicate resources, or dependency convergence issues exist, the same source can behave differently at runtime.

Symptoms:
- Runtime picks a different class/resource.
- `NoSuchMethodError`, `ClassCastException`, `ServiceLoader` issue.
- Unit/integration tests fail only on the candidate Maven.
- `dependency:tree` has the same modules/artifacts but different order/classpath.

The release notes provide an investigation flag:

```bash
mvn -Daether.system.dependencyVisitor=preOrder clean verify
```

This is a **temporary compatibility experiment**, not a long-term fix for duplicate classes or conflicting dependency versions. Fix dependency convergence/exclusions and test runtime behavior.

### 5.3. Super POM Defaults Changed

Maven 3.10.0:
- Removes the deprecated `release-profile` in the Super POM.
- Updates default plugin management in the Super POM.
- Provides default UTF-8 source/reporting encoding.
- Provides a default `project.build.outputTimestamp` so supporting plugins produce reproducible archive entry timestamps.

Impact:
- Projects not pinning plugin versions may resolve different defaults.
- JAR/WAR/ZIP bytes may change due to archive metadata.
- Release workflows that relied on the old release profile need an explicit release profile configured.
- A test reading ZIP entry timestamps may observe a different timestamp.

**Reproducibility mode does not guarantee every build is byte-for-byte identical.** Compiler JDK, plugins, generated resources, archive ordering, and input dependencies can still differ.

### 5.4. Credential Origin Binding Is a Security Change

Maven 3.10.0 binds `settings.xml/server` credentials to the appropriate repository/mirror origin. Non-standard ID/URL configurations may encounter new authentication behavior.

Read the docs on `<repositoryOrigins>` if the project has complex mirrors/proxies. When CI hits 401/403:
1. Compare effective server/repository/mirror IDs.
2. Check exact endpoint scheme/host/port.
3. Inspect CI secret injection and token scope.
4. Do not put tokens in the POM, CLI args, or debug logs.
5. Use HTTPS/TLS and least-privilege policy.

**This is an important hardening measure**; do not disable the check to send credentials to unverified hosts.

### 5.5. Toolchains and Reactor Summary

Maven 3.10.0 also changes:
- An unmatched requested toolchain can **FAIL** explicitly instead of silently falling back.
- Reactor summary is improved to display modules and `SKIPPED` status more clearly.
- User/installation-wide extensions are supported alongside project `.mvn/extensions.xml`.
- Several root/session directory properties are publicly supported.
- Resolver 2.x adds filtering/metadata validation policies.

This is especially important to read when local/IDE machines have different extensions/plugins from CI, or when the build uses Maven Toolchains to pick a compiler JDK different from the JDK running Maven.

### 5.6. Maven 3.10 Verification Matrix

| Change | Primary Risk | Verification Check |
| --- | --- | --- |
| Stricter POM validation | Build fails before compile | `validate`, fix model warnings |
| Resolver 2.x | Dependency/metadata resolution | `dependency:tree`, GAV, classpath |
| Classpath ordering | Duplicate classes/resources | Integration tests, diffoscope |
| Super POM | Plugin/default changes | `help:effective-pom` |
| `outputTimestamp` default | JAR bytes/ZIP times differ | SHA-256, ZIP metadata |
| Credential origin binding | Auth not sent to expected origin | Settings ID/origin, private repo sandbox |
| Toolchains stricter | Requested JDK missing | Toolchain config, JDK logs |
| Extensions | Local/CI plugin behavior differs | User/install/project extension scope |
| Reactor summary | Reports more `SKIPPED` | Do not treat `SKIPPED` as `PASS` |

## 6. Preparing for Maven 4: Read the Migration Guide in Three Phases

Apache Maven recommends:

1. **Prepare:** ensure the project builds on an appropriate Maven 3 version, fix warnings, and update plugins to versions **still compatible with Maven 3**.
2. **Test:** run Maven 4 alongside Maven 3, fixing minimal incompatibilities while maintaining the Maven 3 build.
3. **Migrate:** only after dropping Maven 3, adopt Maven 4-specific features such as POM model 4.1.0.

**Java 17 is the minimum runtime to run Maven 4.** That does not mean Maven 4 can only compile Java 17 source targets; compiler/toolchains can target other Java versions depending on plugin/JDK.

Changes to flag:
- Duplicate plugin entries and stricter model validation.
- Certain internal directory properties changed/removed.
- Plugin executions bound to `pre-integration-test`, `post-integration-test`, or special lifecycle phases may need migration.
- Install/Deploy defaults such as `installAtEnd`/`deployAtEnd`.
- Maven 4 model version 4.1.0 and `<subprojects>` are **optional later migration features**, and should not be forced into the POM while production still needs Maven 3.
- Maven plugins using legacy Maven 2/3 APIs may need separate updates.

### 6.1. Beta/RC Is Not the Default Production Target

Before deciding on Maven 4, check Maven Releases History to see whether the target release is GA, which known issues remain unresolved, and whether CI plugins support it. While still an RC, using it in a **compatibility test lane** is appropriate; switching Maven Wrapper/production CI to an RC requires explicit policy approval.

### 6.2. Do Not Upgrade Plugins Unconditionally

A plugin's new major version may require Maven 4. If production still uses Maven 3, choose a plugin version compatible with Maven 3. Best practice:
- Stage 1: upgrade plugins within the Maven 3-compatible range.
- Stage 2: test Maven 4 on the same POM.
- Stage 3: only after finalizing migration, adopt Maven 4-only plugin features.

**A higher version does not mean compatibility with an older Core.** Check the plugin's own release notes.

## 7. Measure Baseline Before Testing the Candidate

A controlled upgrade starts with **baseline evidence**, not by changing a version in CI.

Record:
- Git SHA/tag and working tree state.
- Maven version via `mvn -version`.
- Maven's JDK runtime; not just `java -version`.
- Maven Wrapper distribution URL/version.
- User/global settings paths, mirror/proxy/server IDs **without secrets**.
- Active profiles, `.mvn/maven.config`, `.mvn/extensions.xml`.
- Exact `clean verify` command and CI flags.
- Reactor modules, test counts, Failsafe/quality goals.
- Dependency/plugin versions and effective POM.
- Build logs, reports, artifact hashes, known warnings.
- Rollback authority and owner.

**A comparison is only valid with variable control:** same source, same Maven plugin/dependency versions, and same JDK/OS when isolating the impact of Maven Core. When a JDK/plugin upgrade is mandatory, record it as an explicit migration sub-step.

## 8. Java 17 Sample Project: A Simple Maven Verification Suite

This lab intentionally **avoids private repositories, release credentials, or deploy**. The goal is to build a project with known functional output, then run it with baseline and candidate Maven.

### 8.1. File Structure

```text
maven-upgrade-lab/
├── pom.xml
└── src/
    ├── main/java/dev/course/
    │   ├── Greeting.java
    │   └── App.java
    └── test/java/dev/course/
        └── GreetingTest.java
```

Requirements: Java 17+, properly installed Maven 3.9.x/3.10.x, repository access for plugins and JUnit if the local cache is empty.

### 8.2. Complete POM

Create `maven-upgrade-lab/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.course</groupId>
    <artifactId>maven-upgrade-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2025-01-01T00:00:00Z</project.build.outputTimestamp>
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
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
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
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>enforce-minimum-runtime</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9.0,)</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why is this configuration useful for the lab?**
- Pins plugin versions to avoid implicit reliance on different Super POM defaults between baseline and candidate.
- Maven Enforcer checks minimum Maven and Java 17+ right from the `validate` phase.
- Range `[3.9.0,)` only checks the **minimum**; it does not assert Maven 4 is automatically compatible.
- Surefire `failIfNoTests=true` prevents skipped test discovery from still reporting green.
- Fixes `outputTimestamp` to limit ZIP entry timestamp differences if supported by plugins.
- Has no `distributionManagement` and does not deploy artifacts.
- The goal is to learn how to compare Maven Core without simultaneously changing all plugin versions.

### 8.3. `Greeting.java`

Create `src/main/java/dev/course/Greeting.java`:

```java
package dev.course;

public final class Greeting {
    private Greeting() {
    }

    public static String say(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException(
                    "Tên không hợp lệ");
        }
        return "Xin chào, " + name.strip() + "!";
    }
}
```

### 8.4. `App.java`

Create `src/main/java/dev/course/App.java`:

```java
package dev.course;

public final class App {
    private App() {
    }

    public static String message() {
        return "UPGRADE_LAB: " + Greeting.say(" Maven ");
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

**Exact** stdout:

```text
UPGRADE_LAB: Xin chào, Maven!
```

### 8.5. `GreetingTest.java`

Create `src/test/java/dev/course/GreetingTest.java`:

```java
package dev.course;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingTest {
    @Test
    void trimsSpaces() {
        assertEquals("Xin chào, Maven!",
                Greeting.say(" Maven "));
    }

    @Test
    void rejectsBlank() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeting.say("   "));
    }

    @Test
    void rejectsNull() {
        assertThrows(IllegalArgumentException.class,
                () -> Greeting.say(null));
    }

    @Test
    void mainMessageIsStable() {
        assertEquals("UPGRADE_LAB: Xin chào, Maven!",
                App.message());
    }
}
```

There are **4 JUnit Jupiter tests**. This lab does not intentionally cause test failures in the happy path; the POM duplicate/release warning examples are separate illustrative snippets.

## 9. Running Baseline and Candidate with the Same Source

### 9.1. Running One Maven Version

From the project root:

```bash
mvn -version
java -version
mvn -B -ntp clean verify
java -cp target/classes dev.course.App
```

With valid Maven/JDK/dependencies, expected indicators:

```text
Tests run: 4, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This is an **abbreviated illustrative log**, not the full Maven output. The Java program prints exactly:

```text
UPGRADE_LAB: Xin chào, Maven!
```

JAR produced:

```text
target/maven-upgrade-lab-1.0.0-SNAPSHOT.jar
```

The POM does not declare `Main-Class` for the JAR, so run via `java -cp target/classes dev.course.App` instead of assuming `java -jar` works.

### 9.2. Preparing Two Maven Installations

Example on Linux/macOS:

```bash
BASELINE_MVN="/absolute/path/to/apache-maven-3.9.16/bin/mvn"
CANDIDATE_MVN="/absolute/path/to/apache-maven-3.10.0/bin/mvn"

"$BASELINE_MVN" -version
"$CANDIDATE_MVN" -version
```

**These are sample paths**; learners must substitute paths for their own machines. Do not point both variables to the same binary and conclude two versions were tested.

Windows PowerShell:

```powershell
$baseline = "C:\tools\apache-maven-3.9.16\bin\mvn.cmd"
$candidate = "C:\tools\apache-maven-3.10.0\bin\mvn.cmd"

& $baseline -version
& $candidate -version
```

Use separate old and new Maven installations with the same JDK 17. If IDE-bundled Maven differs, check the Maven distributions the IDE actually uses, not only terminal PATH.

### 9.3. Building Twice While Preserving Logs and Exit Codes

Bash script from project root, assuming the two path variables are set:

```bash
mkdir -p ../upgrade-evidence/baseline
mkdir -p ../upgrade-evidence/candidate

"$BASELINE_MVN" -B -ntp clean verify \
  > ../upgrade-evidence/baseline/build.log 2>&1
baseline_exit=$?

if [ -f target/maven-upgrade-lab-1.0.0-SNAPSHOT.jar ]; then
  cp target/maven-upgrade-lab-1.0.0-SNAPSHOT.jar \
    ../upgrade-evidence/baseline/app.jar
fi

if [ -d target/surefire-reports ]; then
  cp -R target/surefire-reports \
    ../upgrade-evidence/baseline/surefire-reports
fi

"$CANDIDATE_MVN" -B -ntp clean verify \
  > ../upgrade-evidence/candidate/build.log 2>&1
candidate_exit=$?

if [ -f target/maven-upgrade-lab-1.0.0-SNAPSHOT.jar ]; then
  cp target/maven-upgrade-lab-1.0.0-SNAPSHOT.jar \
    ../upgrade-evidence/candidate/app.jar
fi

if [ -d target/surefire-reports ]; then
  cp -R target/surefire-reports \
    ../upgrade-evidence/candidate/surefire-reports
fi

printf 'baseline_exit=%s\ncandidate_exit=%s\n' \
  "$baseline_exit" "$candidate_exit"

test "$baseline_exit" -eq 0 && test "$candidate_exit" -eq 0
```

**Explanation:**
- `clean` deletes `target`, so store logs/JAR/reports **outside `target`** to compare both runs.
- `baseline_exit` and `candidate_exit` are captured right after each Maven command without being overwritten by `cp`.
- `if` checks copy files only if they exist, preserving logs even when a build fails.
- The final gate returns non-zero if either build fails.
- This is a Bash sample without `set -e` enabled before the two builds; if CI uses `set -e`, handle shell conditions so you do not lose the chance to archive failure evidence.
- Production logs may contain internal information. Do not upload raw `-X` logs or credentials.

### 9.4. Comparing Artifacts and Tests, Not Just `BUILD SUCCESS`

If both JARs exist:

```bash
sha256sum ../upgrade-evidence/baseline/app.jar \
          ../upgrade-evidence/candidate/app.jar

cmp ../upgrade-evidence/baseline/app.jar \
    ../upgrade-evidence/candidate/app.jar
```

macOS can use `shasum -a 256` instead of `sha256sum`. `cmp` returns exit code 0 and prints nothing if bytes match; if they differ, it returns non-zero.

**JARs can differ in bytes even with identical code logic and test behavior**, due to manifest, compiler, ZIP entry metadata, or generated files. When comparing upgrades, define the compatibility level required by the organization: behavior/API, test coverage, published artifacts, byte reproducibility.

Compare reports:
- Are the same test names discovered?
- Does total tests equal 4?
- Are there any failures, errors, or skipped tests?
- Did test timeouts or flakiness change?
- Are Failsafe integration tests bound and executed up to `verify` in the real project?

**A passing `verify` does not mean all quality/security tools ran**; only configured goals run.

## 10. Commands to Compare Effective Configuration

Run in both baseline and candidate environments:

```bash
mvn -version
mvn -B -ntp help:active-profiles
mvn -B -ntp help:effective-pom
mvn -B -ntp help:effective-settings
mvn -B -ntp dependency:tree
```

When comparing two distributions, replace `mvn` with the corresponding version-specific path. For strict checks, use fully qualified Maven Help/Dependency Plugin goals and pin versions to avoid plugin prefix resolution.

**Meaning:**

| Tool | Evidence |
| --- | --- |
| `mvn -version` | Maven/JDK/runtime home/OS |
| `help:active-profiles` | Which profiles are actually active |
| `help:effective-pom` | Super POM defaults, plugin configuration, properties |
| `help:effective-settings` | Mirrors, servers, proxies, local repo (sensitive) |
| `dependency:tree` | Dependency graph and version mediation |
| `target/surefire-reports` | Actual unit test results |
| `target/failsafe-reports` | IT results when Failsafe is bound |
| Hash/JAR inspection | Binary, manifest, resource/metadata differences |
| Reactor Summary | Modules `SUCCESS`/`FAILURE`/`SKIPPED` |
| CI exit code | Real gate outcome |

**Never post raw `effective-settings` or `mvn -X` logs containing credentials on public issues.** Maven Help Plugin masks passwords in some modes/versions, but cannot guarantee every custom plugin/config/output is safe.

## 11. CI Model for Testing Two Maven Versions

GitHub Actions example using versioned Maven container images. **This is a template for understanding a migration matrix; verify real image tags and pin image digests before production use.**

```yaml
name: Maven upgrade compatibility

on:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        maven: ['3.9.16', '3.10.0']
    container:
      image: maven:${{ matrix.maven }}-eclipse-temurin-17

    steps:
      - uses: actions/checkout@v4

      - name: Inspect Maven and Java versions
        run: |
          mvn -version
          java -version

      - name: Full Maven verification
        run: mvn -B -ntp clean verify

      - name: Preserve unit test reports
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: surefire-${{ matrix.maven }}
          path: '**/target/surefire-reports/'
          if-no-files-found: warn
          retention-days: 7
```

- `fail-fast: false` ensures baseline results remain available when candidate fails.
- `if: always()` allows reports to be preserved even when the build fails.
- Does not deploy production artifacts, requires no release secrets.
- Both matrix jobs need the same commit, JDK 17, and plugin/dependency policy.
- A build failure must still fail the job; successful artifact upload must not turn the gate green.
- If the organization needs a native JUnit test dashboard, configure a test-report adapter in addition to `upload-artifact`.
- Verify runner/image tags and pin digests, and review third-party action supply-chain policy.

**Do not change the Maven Wrapper version right after a candidate test passes once.** Full reactor, integration, quality, and release dry-run gates are required before rollout.

## 12. Maven Wrapper and Enforcer: Enforce Conditions, Not a Substitute for Release Notes

Maven Wrapper uses `.mvn/wrapper/maven-wrapper.properties` with `mvnw`/`mvnw.cmd` to run the project's Maven distribution.

Illustrative URL example:

```properties
distributionUrl=https://repo.maven.apache.org/maven2/org/apache/maven/apache-maven/3.9.16/apache-maven-3.9.16-bin.zip
```

After the project has the wrapper installed:
```bash
./mvnw -version
./mvnw -B -ntp clean verify
```

Windows:
```powershell
.\mvnw.cmd -version
.\mvnw.cmd -B -ntp clean verify
```

Wrapper pins the Maven distribution; **it does not automatically pin the JDK, settings, repository contents, plugins, or OS**. Keep distribution metadata/checksums aligned with supply-chain policy.

The lab POM uses Enforcer:

```xml
<requireMavenVersion>
    <version>[3.9.0,)</version>
</requireMavenVersion>
<requireJavaVersion>
    <version>[17,)</version>
</requireJavaVersion>
```

If a project currently allows only Maven 3, you can use a major-bounded range:

```xml
<requireMavenVersion>
    <version>[3.9.0,4.0.0)</version>
</requireMavenVersion>
```

**This is an alternative configuration for a Maven 3-only production POM**, not a snippet to add to the lab when testing Maven 4. Enforcer checks prerequisites; **it does not prove all plugins are compatible with a new Maven Core**.

## 13. Why You Need a Rollback Plan Before Upgrading

Do not delete the old Maven version or overwrite all CI images before the candidate is approved.

A good rollback plan includes:
- The pre-upgrade commit and the commit containing wrapper/CI changes.
- Baseline Maven distribution remaining accessible.
- Non-secret settings/profiles in a public backup.
- Baseline test/quality reports and binary output comparison.
- A CI pipeline able to quickly revert to the old Maven version.
- An owner responsible for detecting/fixing regressions.
- Immutable releases policy: do not "test" by overwriting a released artifact.

If a faulty artifact has been published after upgrading, **rolling back the Maven binary does not automatically retract that faulty artifact**. It must be handled through a separate release/incident process.

### 13.1. GO Criteria

You can GO when:
1. All relevant version-crossing release notes and known issues have been read.
2. Candidate build PASSES locally/in CI, full reactor, no skipped tests.
3. Java/Maven/plugin prerequisites are satisfied.
4. No blocking plugin validation/POM model/Resolver/repository issues.
5. Dependency graph and application behavior are compatible, or differences are approved.
6. Packaging/API/ABI/artifact changes are explained.
7. Release dry-run/sandbox passes; no security/quality gates bypassed.
8. Rollback and monitoring have assigned owners.

### 13.2. NO-GO Criteria

- Candidate requires disabling tests/validation/TLS to build green.
- Runtime Java does not meet Maven Core minimum.
- Corporate mirror fails to resolve / private repository credentials invalid.
- Custom plugin/extension breaks API without a fix.
- New POM fails validation or dependency classpath causes runtime regression.
- Full reactor has not run or modules are skipped.
- Known issue directly impacts the release pipeline.
- No way to roll back Maven distribution/CI settings.

## 14. Triaging Common Warnings and Errors

| Symptom | First Place to Check | Remediation |
| --- | --- | --- |
| 3.8 PASS, 3.9 HTTP timeout | Resolver native HTTP, proxy/TLS | Check mirror/transport docs |
| Maven 3.9 plugin `NoClassDefFoundError` | `plexus-utils` auto-injection removed | Upgrade/fix plugin dependencies |
| Maven 3.9 `maven.config` parsed differently | One CLI argument per line | Split arguments onto separate lines |
| Plugin validation warnings | Deprecated plugin/version/API | Read warning and update plugin |
| 3.10 duplicate plugin error | Stricter model validation | Merge declarations |
| 3.10 parent `relativePath` fails | Parent POM path/model check | Fix `relativePath` |
| 3.10 dependency behavior differs | Resolver 2.x/classpath ordering | Compare tree, duplicate classes |
| JAR timestamp/hash differs | Super POM reproducible default | Compare manifest/ZIP metadata |
| CI 401 after upgrade | Credential origin binding | Settings server ID/origin |
| 3.10 toolchain error | Invalid requested toolchain | Install/select the right JDK |
| Maven 4 fails on JDK 11 | Java 17 runtime requirement | Provision JDK 17+ |
| Maven 4 phase binding fails | Deprecated/removed lifecycle semantics | Follow migration guide |
| Maven 4 plugin incompatible | Plugin API/prerequisite | Choose compatible version |
| Local PASS, CI FAIL | Different settings/profile/JDK/cache | Compare effective inputs |
| Artifacts differ while unit tests PASS | Packaging/metadata/bytecode | Diff archive + IT |
| CI green with skipped tests | Skip flags/fail-never | Enforce gates and test count |
| Wrong artifact deployed on release | Lifecycle/deploy config | Staging test, rollback policy |

**Read the real error before fixing.** `mvn -q` hides logs without changing behavior; `-X` can expose credentials. Prefer standard logs, Help Plugin, and issue links from release notes.

## 15. Final Checklist Before Merging a Maven Upgrade PR

- [ ] Baseline and candidate Maven names/versions are clearly recorded.
- [ ] Release history, GA/RC, and support status reviewed.
- [ ] Release notes read at every intermediate breaking-change milestone.
- [ ] Known Issues, Security Hardening, Potentially Breaking, and Plugin Validation reviewed.
- [ ] Maven Core, Maven plugins, Maven Wrapper, and JDK evaluated separately.
- [ ] `.mvn/maven.config` and Maven extensions checked.
- [ ] Minimum Java for Core and compiler/toolchains checked.
- [ ] POM duplicate/plugins/parent `relativePath` and resolved GAVs checked.
- [ ] Active profiles/effective POM and dependency graph compared.
- [ ] Baseline and candidate run on the same source/JDK where possible.
- [ ] Test count and fail/skip semantics verified, not just green build.
- [ ] Full reactor, Surefire/Failsafe, and quality gates all executed if required.
- [ ] Artifacts/manifest/metadata/checksums compared against acceptance criteria.
- [ ] CI does not use `-DskipTests`, `-fn`, or `validation=off` as a long-term workaround.
- [ ] Private repository credentials do not appear in POM/logs/reports.
- [ ] Wrapper/candidate CI image tested in canary or matrix.
- [ ] Risk owner, GO/NO-GO decision, and binary/config rollback in place.
- [ ] No production artifacts deployed during migration testing.
- [ ] Post-merge monitoring in place for the first builds.

## 16. Self-Check Exercises

1. Why must you read Maven 3.9.0 notes as well when upgrading from 3.8 to 3.9.16?
2. Distinguish Maven Core release notes from Surefire Plugin release notes.
3. How do `Known Issues` differ from `Potentially Breaking Changes`?
4. What does native HTTP transport change in Maven 3.9?
5. Why can an old plugin relying on `plexus-utils` break?
6. What does "one argument per line" in `.mvn/maven.config` mean?
7. How should plugin validation warnings be triaged?
8. In what direction does Maven 3.10 tighten POM validation?
9. Why should duplicate plugin declarations be merged?
10. How can Resolver 2.x change classpath ordering?
11. Does `-Daether.system.dependencyVisitor=preOrder` fix the root cause or is it just an experiment?
12. Which defaults does Maven 3.10 Super POM change?
13. Which risk does repository credential origin binding reduce?
14. What minimum Java runtime does Maven 4 require?
15. Why does compiler release 17 not mean the Maven Core JDK is always 17?
16. Create the POM, `Greeting.java`, `App.java`, and `GreetingTest.java` from the lesson.
17. Run all 4 tests and confirm stdout `UPGRADE_LAB: Xin chào, Maven!`.
18. Why pin Maven plugins before comparing Core versions?
19. Why store reference outputs outside `target` when using `clean`?
20. When comparing SHA-256 between baseline and candidate, what should you check if they differ?
21. When CI hits 401 after an upgrade, why should you not put a token in the POM URL?
22. Does an Enforcer version range certify Maven 4 compatibility?
23. Why is `-fn` dangerous for an acceptance gate?
24. How does a matrix with `fail-fast: false` help collect evidence?
25. What does Maven Wrapper pin and what does it not pin?
26. When using a Maven 4 RC, why run in parallel before changing the production wrapper?
27. Build a risk assessment table for a duplicate POM plugin.
28. How should a JAR byte difference be classified if policy requires reproducibility?
29. If the candidate only PASSES with `validation=off`, is it GO or NO-GO?
30. Draft a concrete CI rollback plan.
31. If a faulty artifact has already been deployed, does rolling back the tool version retract the artifact?
32. If release notes do not list the issue encountered, what is the next investigative step?

## 17. Summary

To upgrade Maven safely, **read version-specific release notes along the actual upgrade path**, not only the new features list of the target version.

- Maven 3.8 → 3.9: watch native HTTP resolver, plugin APIs, `plexus-utils`, and `.mvn/maven.config`.
- Maven 3.9 → 3.10: watch Resolver 2.x, stricter POM validation, classpath ordering, Super POM/reproducible builds, and credential origin binding.
- Maven 3 → 4: Java 17 runtime and the **prepare → test in parallel → migrate** path.

A trustworthy upgrade requires **baseline, candidate, same commit, test/quality gates, effective model, artifact comparison, and rollback**. Never "fix" an upgrade by turning off tests or disabling validation/security checks.

The Java 17 project in this lesson runs **4 JUnit tests** and prints exactly:

```text
UPGRADE_LAB: Xin chào, Maven!
```

**A newer Maven does not automatically mean a better build for your project. Only compatibility verification and understanding warnings justify an upgrade decision.**

## 18. Official References

- [Apache Maven — Releases History](https://maven.apache.org/docs/history.html)
- [Apache Maven — Complete Release Notes](https://maven.apache.org/release-notes-all.html)
- [Apache Maven 3.9.0 Release Notes](https://maven.apache.org/docs/3.9.0/release-notes.html)
- [Apache Maven 3.9.16 Release Notes](https://maven.apache.org/docs/3.9.16/release-notes.html)
- [Apache Maven 3.10.0 Release Notes](https://maven.apache.org/docs/3.10.0/release-notes.html)
- [Apache Maven — Starting with Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)
- [Apache Maven — What's New in Maven 4](https://maven.apache.org/whatsnewinmaven4.html)
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/mavenwrapper.html)
- [Apache Maven — Maven Wrapper Detailed](https://maven.apache.org/tools/wrapper/)
- [Apache Maven Enforcer — Require Maven Version](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html)
- [Apache Maven Enforcer — Require Java Version](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html)
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html)
- [Apache Maven — Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html)
