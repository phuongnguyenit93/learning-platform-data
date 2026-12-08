# Approaching Maven 4 Through Prepare, Test, and Migrate Steps

## 1. Goal: Controlled Migration, Not Changing Everything at Once

Upgrading from Maven 3 to Maven 4 is more than swapping the `mvn` executable. Maven 4 changes the Java requirement to **run Maven**, POM validation rules, API/plugin compatibility, certain lifecycle behaviors, project root detection, and new capabilities for multi-project builds. If you change Maven runtime, JDK, plugin versions, POM model, release pipeline, and build extensions simultaneously, isolating why a build fails becomes very difficult.

Apache Maven recommends **three separate stages**:

1. **Prepare:** get the project building stably on a supported Maven 3, Java 17 for the Maven process, explicit versions for plugins/CI/Wrapper, and zero remaining actionable configuration warnings.
2. **Test:** build **the same source** with Maven 3 and Maven 4, initially keeping `pom.xml` on model `4.0.0`; fix only minimal incompatibilities that remain Maven 3-compatible, and verify tests/artifacts/deploy pipelines.
3. **Migrate:** only after passing dual-build gates, decide to retire Maven 3; then consider `modelVersion 4.1.0`, `<subprojects>`, `root` attribute, BOM packaging, version inference, and Maven 4-only features.

This does not have to happen in a single day. An organization can maintain a **dual-build** phase across multiple sprints before switching default CI, and can upgrade the Maven runtime to 4 **without changing the POM model to 4.1.0**.

### Version Status at the Time of Writing

According to the official release history checked on **2026-11-10**, Maven 4 is at **4.0.0-rc-7**, released on **2026-09-24**, still a **release candidate** rather than GA. Apache Maven 3 has maintained GA branches, including **3.9.16** and **3.10.0**. These milestones serve as examples; **before real-world adoption, re-check [Maven Releases History](https://maven.apache.org/docs/history.html)** because newer releases may exist.

Do not declare an RC production-ready for every system. The rc-7 release notes recommend evaluating stability/compatibility against project requirements and gathering issue feedback.

## 2. Scope of Change: What Is Mandatory vs Optional?

| Component | When Trialing Maven 4 | When Actively Adopting Maven 4-Only Features |
| --- | --- | --- |
| Maven runtime | Install Maven 4 alongside Maven 3 | Switch Maven 4 to primary runtime |
| Java running Maven | **JDK 17+** | Still JDK 17+ per Maven 4.x |
| Project Java bytecode | Can keep older `maven.compiler.release` if toolchain/compiler fits | Upgrade application Java only for business needs |
| `pom.xml` model | **Keep using `<modelVersion>4.0.0</modelVersion>`** | Can switch to `4.1.0` |
| `<modules>` | Still supported under model 4.0.0 | Can migrate to `<subprojects>` in model 4.1.0 |
| Parent/subproject GAV | Keep explicit declarations during test step | Can adopt Maven 4 inference once tested |
| `.mvn` root marker | Recommended, Maven 3-compatible | Gains `root="true"` option in 4.1 |
| Plugins | Prefer versions compatible with Maven 3/4 | Upgrade to Maven 4-only versions when needed |
| Build extensions | Test compatibility per extension | Can swap to newer extensions |
| Build POM and consumer POM | Verify published output | Uses Maven 4 consumer POM mechanism; flatten is optional |
| Release pipeline | Trial/staging only, do not switch production publish | Cut over once quality gates and rollback plan pass |

**Maven 4 requires JDK 17 to run Maven**, which **does not mean all apps must compile for Java 17**. Maven Compiler Plugin with `<release>8</release>`, for instance, can produce Java 8-compatible bytecode when supported by the compiler/toolchain. Distinguish:
- `java -version`: JDK on PATH;
- `mvn -version`: JVM/JDK Maven **actually runs on**;
- `maven.compiler.release`: project Java API/bytecode target;
- Maven Toolchains: JDK selected by supporting plugins to compile/test, which may differ from the JVM running Maven.

Do not change the production artifact's Java target merely because you upgraded the Maven runtime.

## 3. Stage 1 — Prepare: Build a Reliable Maven 3 Baseline

### 3.1. Create a Branch and Initial Record

Before upgrading, preserve a source commit you can return to. Record at minimum:

```bash
git status --short
git rev-parse HEAD
mvn -version
java -version
mvn -B -ntp clean verify
```

If the project does not use Git, use your VCS's revision ID. These commands do not modify source files; they are standard status and build commands.

Outputs to save in the report:
- Exact source revision;
- Maven 3 distribution/version;
- JVM vendor and version from `mvn -version`;
- Operating system/CI runner;
- List of profiles, goals, and release flags;
- Module/test suite counts and `verify` results;
- Key artifacts: JAR, WAR, sources, Javadoc, shaded/assembly ZIP;
- Local repository config, mirrors/proxies, cache characteristics;
- Whether Maven Wrapper is currently in use.

**The baseline should be green before testing Maven 4.** If Maven 3 already fails due to downloads or flaky tests, do not attribute those failures to Maven 4.

### 3.2. Use a Supported Maven 3 Version

Apache's Maven 4 migration guide assumes the project already builds with a **recently maintained Maven 3 release**, typically the latest 3.9.x line per docs. In the 2026 release context, Maven 3.9.16 or the 3.10.0 branch can be used once your team verifies compatibility.

Focus first on:
- Removing duplicate plugin/dependency warnings in POMs;
- Pinning plugin versions in `pluginManagement`;
- Eliminating obsolete configs and deprecated plugin options;
- Cleaning up ambiguous profile activation or local vs CI differences;
- Confirming parent/BOM/dependency versions come from trusted sources;
- Locking JDK 17 to run Maven 3, while keeping application `release` separate if needed.

**Do not update all plugins to Maven 4-only versions while still supporting Maven 3.** A new plugin version can raise minimum required Maven/JDK and break the Maven 3 baseline.

### 3.3. Inventory Plugins and Extensions

A repository typically contains:
- Default lifecycle plugins per packaging (Resources, Compiler, Surefire, JAR/WAR);
- Explicit plugins in `<build><plugins>`;
- Plugin versions/configs inherited from parent;
- Profiles (`release`, `ci`, `docs`, `integration`);
- Project build extensions (`<extensions>true</extensions>` or `<build><extensions>`);
- Core extensions in `.mvn/extensions.xml`;
- Custom corporate plugins or goals invoked directly in CI.

Using Maven 3:

```bash
mvn -B -ntp help:effective-pom -Doutput=effective-pom.xml
mvn -B -ntp org.codehaus.mojo:versions-maven-plugin:2.19.1:display-plugin-updates
```

The Versions Plugin command requires network or cached artifacts to discover versions; its output is **suggestions**, not proof those versions are Maven 3-compatible. Review plugin release notes and minimum Maven/Java requirements before changing.

**Do not search only for `<plugin>` strings in the root POM.** Plugins may be bound by the default lifecycle, added by parent/profiles, invoked in CI by full coordinate, or have side effects from extensions.

### 3.4. Verify Maven Wrapper and CI Environment

If the repository uses Wrapper, check:
- `mvnw`, `mvnw.cmd`;
- `.mvn/wrapper/maven-wrapper.properties`;
- Actual `distributionUrl`;
- Wrapper scripts are committed/chmodded properly and CI has a network/checksum policy;
- Local developers are not using Maven 4 while CI accidentally stays on Maven 3.

**How to test two versions:** use **two separate Maven distributions** or two isolated CI jobs/checkouts. One Wrapper file pins **only one Maven distribution at a time**; do not toggle `distributionUrl` back and forth in the same worktree between parallel jobs and create races.

### 3.5. Record Baseline Tests and Artifacts

Minimum build:

```bash
mvn -B -ntp clean verify
```

If releases include integration tests, profiles, codegen, or tools, test the goals **matching the production pipeline**. Do not use `-DskipTests` as a baseline if production runs tests.

Cross-check more than just the `BUILD SUCCESS` line:
- Tests executed/failed/skipped;
- Dependency tree and key plugin executions;
- Release artifact names and attached classifiers;
- Effective POM/profiles;
- Checksums when the project enforces reproducible-build policies;
- Install/deploy workflows and repository metadata.

The Maven 3 baseline is a **reference control**, not a guarantee the project is bug-free if test coverage is incomplete.

## 4. Stage 2 — Test: Place Maven 3 and Maven 4 Side by Side

### 4.1. Run Maven 4 on JDK 17

Download the Maven distribution from official Apache sources matching the team's chosen version. Do not use arbitrary download URLs or assume an RC is GA. With both Maven distributions ready, configure explicit paths per shell.

**Linux/macOS — assuming two environment variables point to installed executables:**

```bash
"$MVN3" -version
"$MVN4" -version

"$MVN3" -B -ntp clean verify
"$MVN4" -B -ntp clean verify
```

`MVN3` and `MVN4` here **are variables you set yourself to real `bin/mvn` executables**, not built-in OS commands. Do not run verbatim without installing and setting paths.

**Windows PowerShell — after assigning paths to `mvn.cmd`:**

```powershell
& $mvn3 -version
& $mvn4 -version

& $mvn3 -B -ntp clean verify
& $mvn4 -B -ntp clean verify
```

`$mvn3` and `$mvn4` are paths you supply. Do not mix JVM/`JAVA_HOME` across runs; verify the exact `Java version` line from `mvn -version`.

### 4.2. Do Not Change `modelVersion` Yet

In the test step, **keep `pom.xml` at model 4.0.0**. Maven 4 still understands the Maven 3 model. This is a strategic requirement: switching to model 4.1 first renders Maven 3 unable to parse the POM, breaking dual-build and complicating rollback.

Example root POM compatible with both Maven 3 and 4:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.migration</groupId>
    <artifactId>migration-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>cli</module>
    </modules>
</project>
```

This is an **abbreviated valid POM** illustrating model/aggregation. The complete hands-on example in Section 7 includes parent properties, plugin versions, and Java sources.

### 4.3. Maven 3 Warnings Can Become Maven 4 Errors

Maven 4 validates models more strictly in several areas. Specifically, fix:
- **Duplicate plugin declarations** in `<build><plugins>`/`pluginManagement`;
- Duplicated dependencies or ambiguous `dependencyManagement` entries;
- Invalid plugin configuration values;
- `parent.relativePath` pointing to the wrong POM;
- Legacy internal properties that changed/disappeared;
- Goals bound to phases whose semantics changed;
- Plugins or core extensions calling legacy Maven APIs.

Example **invalid POM fragment**:

```xml
<plugins>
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
</plugins>
```

Two duplicate declarations share the **same `groupId:artifactId`**. Merge them into one:

```xml
<plugins>
    <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-compiler-plugin</artifactId>
        <version>3.14.1</version>
        <configuration>
            <release>17</release>
        </configuration>
    </plugin>
</plugins>
```

These two code blocks are **`<build>` fragments**, not standalone POMs. Do not rush to auto-edit POMs with tools without backups and diff review.

### 4.4. Maven 4 Has Fail-on-Severity Mode

Maven 4 adds the CLI option **`--fail-on-severity WARN`** to turn warnings at the given level into build failures, useful during migration triage:

```bash
"$MVN4" -B -ntp --fail-on-severity WARN validate
```

This is a shell example once `$MVN4` is set. **Do not assume Maven 3 accepts this option**, and do not enable it immediately on every CI job: ecosystem dependency/plugin warnings may need triage first.

### 4.5. Review `pre-`/`post-` Phases

In Maven 3, many integration-test workflows attach plugins to:
- `pre-integration-test`;
- `integration-test`;
- `post-integration-test`;
- `verify`.

Maven 4 replaces several `pre-`/`post-` mechanisms with **`before:`/`after:` phases**, per the migration docs. Legacy fragment example:

```xml
<phase>pre-integration-test</phase>
```

After migrating exclusively to Maven 4, the equivalent is:

```xml
<phase>before:integration-test</phase>
```

**Do not simply string-replace and assume identical behavior.** Carefully verify environment setup/teardown, Failsafe execution, and goal ordering. During Maven 3 dual-build, keep changes Maven 3-compatible or separate logic appropriately for the migrate phase.

### 4.6. Plugin APIs and Extensions Are Major Risk Sources

Maven 4 aims for compatibility with many Maven 3.9 plugins, **but does not guarantee** plugins using old Maven 2/3 internals or private APIs will work. Prioritize checking:
- Compiler, Surefire/Failsafe, Resources, JAR/WAR, Shade, Assembly;
- Spring Boot/Quarkus/Android/other ecosystem build plugins;
- Release/Deploy/Install plugins;
- Custom company Maven plugins;
- `.mvn/extensions.xml` core extensions;
- Plugin testing harnesses and CI integrations;
- Repository transport, authentication, proxies, mirrors.

If a plugin fails with `NoSuchMethodError`, `ClassNotFoundException`, `PluginContainerException`, or dependency-injection errors, do not conclude Maven 4 "doesn't support Java code". Check plugin version/API compatibility and release notes. Never fix errors by dropping arbitrary JARs into the Maven `lib` directory.

### 4.7. Differences to Measure

| Category | Dual-Build Expectation | How to Verify |
| --- | --- | --- |
| Maven startup/model building | Same source parses | `validate`, effective POM where available |
| Java compilation | Same source compatibility | `compiler:compile`, bytecode/API level |
| Unit tests | Same counts and assertions | Surefire reports |
| Integration tests | Same test environment | Failsafe reports, containers |
| Packaging | Same classifiers/types | `target/` listing and JAR contents |
| Dependencies | No unintended changes | Dependency tree, effective configs |
| Project reactor | Modules built in valid order | Reactor Summary |
| Install/deploy | Artifacts at expected coords/metadata | Isolated local repo and staging repository |
| Extensions | No crashes or wrong behavior | Smoke test each extension |
| CI | Runs on clean runner | Job matrix, Maven Wrapper/distributions |
| Performance | No major regression | Wall times across multiple runs, same cache |
| Security | Valid credentials, no leaks | Settings/mirror/CI secrets review |

**A differing JAR hash alone does not mean a functional regression**: archiver, manifest, metadata, or timestamps can differ between Maven/plugin versions. When the project requires bit-for-bit reproducibility, standardize inputs/timestamps/toolchain and investigate each differing archive entry rather than ignoring checksums blindly.

## 5. Maven Upgrade Tool `mvnup`: Check First, Apply Later

Starting with Maven **4.0.0-rc-4**, Apache Maven ships the **Maven Upgrade Tool (`mvnup`)**. It is not a `mvn help:...` goal, but a **standalone command-line tool** bundled with the Maven 4 distribution.

Purpose:
- Inspect POM compatibility issues;
- Suggest/fix plugin versions problematic on Maven 4;
- Normalize invalid model configurations;
- Fix parent relative paths or root `.mvn` where appropriate;
- Assist migration to model 4.1/inference when you **explicitly opt in**.

### 5.1. Dry-Run on a Migration Branch

At the project root, with a Maven 4 distribution containing `mvnup`:

```bash
mvnup --help
mvnup check --model-version 4.0.0
```

**`check` is an inspection command and does not rewrite POMs.** Model `4.0.0` suits the dual-build stage without forcing immediate Maven 3 retirement.

To check Maven 4-only potential:

```bash
mvnup check --model-version 4.1.0 --all
```

This reports changes that could be made if adopting 4.1.0; **it is not a mandatory step to use the Maven 4 runtime**.

### 5.2. Apply Only on a Reviewable Branch

After checking and committing the baseline:

```bash
mvnup apply --model-version 4.0.0 --model --plugins
git diff -- pom.xml core/pom.xml cli/pom.xml
```

Options `--model` and `--plugins` scope the changes; you can also run just one category. **Do not accept every tool change without review**, especially custom plugins, profile activations, version properties, or parent POMs.

A normal upgrade must not silently drop tests, swap dependency artifacts, or delete release profiles. After `apply`, rerun **both Maven 3 and Maven 4**.

### 5.3. Why Not Use `--model-version 4.1.0` Yet?

`mvnup apply --model-version 4.1.0 --all` can rewrite the Build POM into a schema Maven 3 does not understand. That is the **migrate** step, not **test**.

**If release CI still uses Maven 3, do not adopt 4.1.0 yet.** Otherwise, accept a planned breaking change with version gates rather than enabling 4-only features accidentally via a tool.

### 5.4. The Tool Has Limits

`mvnup` does not replace:
- Running unit/integration tests;
- Verifying custom plugin/extension behavior;
- Reviewing security/settings/mirrors;
- Verifying artifact publishing and consumer compatibility;
- Testing rollback after changes;
- Automatically converting arbitrary custom CI scripts.

If the tool does not recognize a private plugin, consult its maintainer and test with Maven 4; do not treat the absence of warnings as sufficient proof.

## 6. Designing Dual-Build CI and Rollback

### 6.1. Two Independent Jobs

A reliable CI strategy:
- Job A uses a pinned Maven 3 distribution and JDK 17;
- Job B uses a pinned Maven 4 RC/GA distribution and JDK 17;
- Identical commit, goals, profiles, test data, repository mirror policies;
- Both archive Maven `-version`, logs, and Surefire reports;
- The Maven 4 job **never deploys to production**, running only `verify` or controlled staging;
- The Maven 3 release build remains the authoritative release until Maven 4 passes all gates.

**Illustrative Linux/macOS script:**

```bash
set -eu

: "${MVN3:?Set MVN3 to Maven 3 executable}"
: "${MVN4:?Set MVN4 to Maven 4 executable}"

"$MVN3" -version
"$MVN3" -B -ntp -Dmaven.repo.local=.m2-maven3 clean verify

"$MVN4" -version
"$MVN4" -B -ntp -Dmaven.repo.local=.m2-maven4 clean verify
```

Run from a checkout root **with write permission for `.m2-maven3` and `.m2-maven4`**. Separate local repositories prevent Maven 3/4 from writing to the same cache and masking resolution issues. Both can download identical artifacts from mirrors, so cold build durations are not directly comparable as warm performance benchmarks.

In real CI, run **two parallel jobs/containers**, each with its own workspace and Maven installation. Running sequentially in one workspace here is only an illustration of ensuring the right Maven executable runs.

### 6.2. Avoid Same-Workspace Side Effects

Never run two Maven versions **concurrently on the same `target` directory**: `clean`, compiler, and test reports can overwrite each other and produce nondeterministic results. Choose:
- Two checkouts/worktrees;
- Two CI jobs with separate workspaces;
- Or sequential runs as shown, saving logs/artifacts externally before the second `clean`.

To compare artifact outputs, copy versioned files to separate locations **after each successful build** before the next `clean`.

### 6.3. Decision Matrix for Switching Default

| Gate | Minimum Criteria |
| --- | --- |
| Baseline | Maven 3 build/test green on a clean runner |
| Runtime | Maven 4 runs on JDK 17+, verified Maven version |
| Model | Maven 4 parses all projects with no POM validation errors |
| Plugins | Essential goals/custom plugins pass without failures |
| Tests | Same test scope and expected pass/fail counts |
| Packaging | Valid artifact names/classifiers/contents |
| Dependency resolution | No unintended GAV changes, no missing private repos |
| Release rehearsal | Staging install/deploy produces valid metadata if applicable |
| Security | Credentials/mirrors/extensions permissions not loosened |
| Observability | Logs/reports sufficient to compare regressions |
| Rollback | Can revert to Maven 3 via pipeline/wrapper pin alone |
| Ownership | Assigned owner tracking RC issues and plugin regressions |

There is no fixed waiting period valid for every project. For enterprise releases, roll out by project tier with explicit approval.

### 6.4. Rollback Is Part of Migration

During the dual-build stage, rollback is simple:
1. Revert only the CI runner/distribution pin back to Maven 3;
2. Do not use model 4.1 in source;
3. Keep plugin versions Maven 3-compatible;
4. Rebuild from a clean checkout and verify;
5. Verify release repositories received no trial artifacts under invalid GAVs.

**Once POMs are upgraded to 4.1 or Maven 4-only plugins, rollback becomes harder**: source changes/versions must be reverted. That is why breaking changes are deferred until after acceptance.

## 7. Hands-On Java 17 Project: One POM Running Maven 3 and Maven 4

To keep the Migration Guide concrete rather than theoretical, create a reactor containing:
- `migration-lab`: root parent/aggregator;
- `core`: Java library and three JUnit Jupiter tests;
- `cli`: Java application using `core`.

Keep **POM model 4.0.0** during the trial phase. The project relies on no Maven 4-only features, making it a sound baseline for **dual-build**.

### 7.1. Directory Tree

```text
migration-lab/
├── pom.xml
├── .mvn/
│   └── .keep
├── core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/com/example/migration/core/BuildLabel.java
│       └── test/java/com/example/migration/core/BuildLabelTest.java
└── cli/
    ├── pom.xml
    └── src/main/java/com/example/migration/cli/Main.java
```

`.mvn/.keep` is an **optional empty file** solely so version control tracks the `.mvn` directory. You do not need to put Maven options inside it; both Maven 3 and Maven 4 recognize `.mvn` as a root marker.

### 7.2. Complete Root `migration-lab/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.migration</groupId>
    <artifactId>migration-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <name>Maven Migration Lab</name>

    <modules>
        <module>core</module>
        <module>cli</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.jupiter.version}</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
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
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>3.3.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-clean-plugin</artifactId>
                    <version>3.4.1</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

**This is a full Maven POM.** Root is both aggregator (`<modules>`) and parent (children declare `<parent>`). Only `core` declares the JUnit dependency; `dependencyManagement` alone does not add JUnit to all modules. `pluginManagement` locks versions without creating extra plugin goals outside lifecycle bindings.

Important: the plugin versions here are **deliberate examples to provide a runnable trial project**. Before production use, check plugin release notes and compatibility with the specific Maven 4 candidate/GA version under test; no guarantee is claimed for every team's Maven/JDK/extension combination.

### 7.3. Complete `migration-lab/core/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.migration</groupId>
        <artifactId>migration-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>migration-core</artifactId>
    <packaging>jar</packaging>
    <name>Maven Migration Core</name>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
        </dependency>
    </dependencies>
</project>
```

`relativePath` is resolved from child `core/pom.xml`, so `../pom.xml` points to the root parent. Parent GAVs must match. This is a Maven 3-compatible declaration and does not use Maven 4-only parent version inference.

### 7.4. Complete `migration-lab/cli/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.migration</groupId>
        <artifactId>migration-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>migration-cli</artifactId>
    <packaging>jar</packaging>
    <name>Maven Migration CLI</name>

    <dependencies>
        <dependency>
            <groupId>com.example.migration</groupId>
            <artifactId>migration-core</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

CLI depends on Core within the same Maven reactor. Building from root forces Maven to build Core before CLI; adding `-T` does not make the two modules completely independent.

### 7.5. `core/src/main/java/com/example/migration/core/BuildLabel.java`

```java
package com.example.migration.core;

import java.util.Locale;

public final class BuildLabel {

    private BuildLabel() {
    }

    public static String normalize(String input) {
        if (input == null || input.isBlank()) {
            return "UNKNOWN";
        }
        return input.strip().toUpperCase(Locale.ROOT);
    }

    public static String summary() {
        return "Migration lab: " + normalize(" ready ");
    }
}
```

Java 17 compilable: `String.isBlank` and `String.strip` are valid, and `Locale.ROOT` keeps uppercase deterministic across machines. Do not read the Maven version in Java runtime because the Maven build tool is not necessarily an application dependency.

### 7.6. `core/src/test/java/com/example/migration/core/BuildLabelTest.java`

```java
package com.example.migration.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class BuildLabelTest {

    @Test
    void returnsStableSummary() {
        assertEquals("Migration lab: READY", BuildLabel.summary());
    }

    @Test
    void trimsAndUppercases() {
        assertEquals("MAVEN", BuildLabel.normalize("  maven  "));
    }

    @Test
    void handlesBlank() {
        assertEquals("UNKNOWN", BuildLabel.normalize("  "));
    }
}
```

Three **JUnit Jupiter tests** with deterministic data. If the project compiles and dependencies resolve, expect 3 tests, 0 failures, 0 errors. These test Java logic; they **do not prove** every production Maven plugin is Maven 4-compatible.

### 7.7. `cli/src/main/java/com/example/migration/cli/Main.java`

```java
package com.example.migration.cli;

import com.example.migration.core.BuildLabel;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(BuildLabel.summary());
        System.out.println("Core check: " + BuildLabel.normalize(" ok "));
    }
}
```

### 7.8. Running on Maven 3 and Maven 4

At `migration-lab` root, after setting up valid distribution paths:

```bash
"$MVN3" -B -ntp clean verify
"$MVN4" -B -ntp clean verify
```

Each run must complete the Maven reactor and execute Core's 3 tests. After the second build, from Linux/macOS:

```bash
java -cp "cli/target/classes:core/target/classes" com.example.migration.cli.Main
```

On Windows PowerShell:

```powershell
java -cp "cli/target/classes;core/target/classes" com.example.migration.cli.Main
```

**Exact stdout of Java `Main`** (excluding Maven logs):

```text
Migration lab: READY
Core check: OK
```

The POM does not add `Main-Class` to the manifest and does not bundle Core into the CLI JAR, so **do not assume `java -jar cli/target/migration-cli-1.0.0.jar` works**.

Expected artifacts:
- `core/target/migration-core-1.0.0.jar`;
- `cli/target/migration-cli-1.0.0.jar`.

This Java 17 project **deliberately avoids Maven 4-only POM features**. What is tested is that the same source/POM builds and passes tests on both Maven runtimes in Stage 2.

## 8. Stage 3 — Migrate: Enable Maven 4-Only Features Only When Ready

Once dual-build is green, the team has two choices:

**Option A: adopt Maven 4 runtime while keeping model 4.0.0.** This is a valid choice that minimizes change scope.

**Option B: drop Maven 3 support and upgrade the Build POM to model 4.1.0**, selectively adopting new features.

### 8.1. Model Version 4.1.0

Maven 4-only POM fragment:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.1.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.1.0 https://maven.apache.org/xsd/maven-4.1.0.xsd"
         root="true">
    <modelVersion>4.1.0</modelVersion>
    <groupId>com.example.migration</groupId>
    <artifactId>migration-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <subprojects>
        <subproject>core</subproject>
        <subproject>cli</subproject>
    </subprojects>
</project>
```

**This illustrates the shape of a new root POM, not a drop-in replacement** for Section 7's root POM (it intentionally omits properties/`dependencyManagement`/`pluginManagement`). When migrating in practice, carry over all required configurations from the full POM. In particular, do not overwrite your file with this fragment and lose JUnit/plugin versions.

Changes to understand:
- Namespace/model 4.1.0: Maven 4 Build POM, **Maven 3 cannot parse it**;
- `root="true"`: marks the project root with a new attribute; **does not exist in model 4.0.0**;
- `<subprojects>`: new tag replacing `<modules>` in model 4.1.0;
- Maven 4 can infer certain version/parent/sibling coordinates, though not every field may be omitted;
- Changing `modelVersion` is not required just to run Maven 4.

### 8.2. Root Directory and New Properties

Apache Maven recommends defining the project root. Two ways:
1. A `.mvn` directory at root — **works on both Maven 3 and Maven 4**;
2. The `root="true"` attribute — only on **model 4.1.0**.

Maven 4 introduces properties such as `${project.rootDirectory}`, `${session.topDirectory}`, and `${session.rootDirectory}` in applicable contexts. Some legacy internal/deprecated directory properties like `executionRootDirectory` and `multiModuleProjectDirectory` may no longer behave identically.

**Do not global-replace strings across all POMs** without knowing which plugins consume each property. Re-test resource paths, codegen, checkstyle, and parent relative paths after changes.

### 8.3. `<modules>` and `<subprojects>`

In model 4.0.0:

```xml
<modules>
    <module>core</module>
    <module>cli</module>
</modules>
```

In model 4.1.0:

```xml
<subprojects>
    <subproject>core</subproject>
    <subproject>cli</subproject>
</subprojects>
```

Maven 4 still accepts `<modules>` under model 4.0.0. Do not change `<modules>` to `<subprojects>` while **forgetting to bump `modelVersion`/schema**, or expect Maven 3 to understand `<subprojects>`.

### 8.4. Version Inference and CI-Friendly Properties

Maven 4 model 4.1.0 provides inference for parent projects and dependencies between subprojects, reducing repetitive GAVs. Maven 3 has a more limited CI-friendly versions mechanism and usually needs explicit parent version declarations.

**Do not delete `<version>` from every dependency**: omit them only where Maven 4 genuinely infers them within a valid reactor, verified via effective model and clean checkout tests. For private parents outside the reactor, version/`relativePath` still must resolve accurately.

### 8.5. BOM Packaging and Consumer POM

Maven 4 model 4.1.0 introduces `bom` packaging, separating the Bill of Materials role from parent/aggregator POMs where appropriate. This change is **optional**: projects already publishing Maven 3 BOMs properly do not have to switch immediately.

Maven 4 produces a **consumer POM** (the POM published/installed for other tools to read) separate from the **Build POM** used in source. Maven 4 rc-7 stores the Build POM under classifier `build`; the consumer POM uses a model compatible with the Maven 3 ecosystem.

**Do not confuse "has a consumer POM" with "fully flattened by default".** Per Maven 4 rc-7 documentation, flattening is **disabled by default**. Default consumer POMs may still retain parent, properties, and build configuration; Maven 3 consumers can continue resolving the parent. When `maven.consumer.pom.flatten=true` is enabled, the POM content is transformed more aggressively; verify dependency scopes, BOM imports, metadata, and consumers before publishing.

For public libraries, a mandatory migration criterion is: **can a downstream Maven 3 project properly consume the artifact published by Maven 4?** Building cleanly on Maven 4 **is not enough**.

### 8.6. `installAtEnd` and `deployAtEnd` Default Changes

Per the Maven 4 migration guide, Maven Install Plugin and Deploy Plugin change `installAtEnd`/`deployAtEnd` defaults to `true` under Maven 4.

This can affect:
- Multi-project reactors where modules were previously installed immediately after building;
- Custom build scripts assuming each module appears early in the local repository;
- Release jobs relying on deploy ordering;
- Reactor failures mid-build before deploy completes.

**Do not set `installAtEnd=false` by default just to force Maven 4 to mimic every old behavior.** Check real build assumptions and plugin versions. If a pipeline legitimately depends on the old ordering, configure it explicitly and integration-test on a staging repository.

### 8.7. Maven 4 Lifecycle and Profiles

Beyond `before:`/`after:` phases, Maven 4 introduces changes to lifecycle execution scope and profile activation options. These can alter plugin execution behavior upon upgrading POMs.

Check:
- Goals bind to the intended phases without duplicating or being skipped;
- Failsafe starts/stops external containers in the right order;
- Build profiles do not activate unintentionally;
- Multi-project parallel builds do not alter dependency ordering;
- `-pl`/`-am` and root detection still select the right subprojects.

Do not alter all lifecycle features at the same time as upgrading the Maven runtime.

## 9. Safe CI Release Rehearsal

Never run `mvn deploy` directly against a production repository on your first Maven 4 trial. Safe sequence:

1. Run `clean verify` on a clean runner;
2. Run integration tests, quality checks, and SBOM/checksums if applicable;
3. Run `install` with an isolated local repository if inspecting metadata;
4. Use a **staging repository with non-conflicting GAVs/versions** for trial publishing;
5. Use a Maven 3 consumer fixture to pull the artifact from staging;
6. Compare dependency graph, POM metadata, JAR/classifier contents, and tests;
7. Allow production deploy only after approval.

**Avoid publishing an existing immutable GAV and overwriting it.** When testing a Maven 4 RC, use test artifacts/versions and a repository permitted to be purged after testing per policy. Never put private credentials in POMs or shared build logs.

### Maven 3 Consumer Fixture to Test Published Maven 4 Output

A Maven 3 project with POM model 4.0.0, depending on the artifact just published to staging with valid repository config, should run:

```bash
"$MVN3" -B -ntp clean verify
```

Verify POM/dependencies/classes against the contract—not merely that Maven 3 parsed the consumer POM. If the consumer build needs a parent POM from a private repo, staging/proxy config must serve that parent too.

## 10. Common Errors When Testing Maven 4

| Symptom | Suspected Cause | How to Check |
| --- | --- | --- |
| Maven 4 won't start | JVM below Java 17 or wrong `JAVA_HOME` | `mvn -version`, JDK install |
| Maven 3 fails to parse after POM edit | Model 4.1.0 enabled | Revert or finish dual-build per plan |
| Duplicate plugin errors | POM declares same plugin multiple times | Merge plugin entries |
| POM `relativePath` fails | Wrong parent local path/GAV | Compute path from child POM |
| Plugin goal fails to load | Incompatible Maven API/plugin version | Upgrade plugin with verification |
| Core extension crashes | `.mvn/extensions.xml` extension uses legacy API | Test/upgrade/replace extension |
| `pre-integration-test` does not run | Lifecycle phase semantics changed | Review `before:`/`after:` phases per guide |
| Repo credentials fail | Maven resolver/settings/mirror differences | Check ID, settings, proxy, and TLS |
| Maven 4 picks wrong root | Missing `.mvn`, different root inference | Place `.mvn` at root |
| Build passes but tests drop | Changed profiles/plugin config | Compare Surefire/Failsafe reports |
| JAR hash differs | Different timestamps/manifest/archive tools | Diff entries, configure reproducibility |
| `mvnup apply` creates large diff | Tool changed model/inference/versions | Review diff and run A/B |
| Builds run slower | Cold cache, extensions, tests/parallel behavior | Measure multiple warm clean runs |
| `install`/`deploy` order differs | `installAtEnd`/`deployAtEnd` defaults | Test staging, explicit configs if needed |
| Maven 3 downstream cannot resolve artifact | Consumer POM/parent/dependency metadata | Test Maven 3 fixture from staging |
| CI runs wrong Maven version | Wrapper/PATH/docker image not pinned | Print `mvn -version` in every job |
| `-T` causes flaky tests | Parallelism, thread-unsafe plugins | Revert to sequential, inspect logs |
| Deprecated internal property | Maven 4 root/path properties changed | Audit interpolation and file paths |
| Maven 4 RC regression | Pre-GA change | Minimize reproducer, file issue |

### Reading Errors in the Right Order

1. Record exact Maven distribution, Java runtime, and source commit.
2. Run `validate`/`clean verify` on the Maven 3 baseline.
3. Run the exact same goals on Maven 4, using `-e` when a stacktrace is needed.
4. Classify the failure as **model**, **plugin**, **dependency resolution**, **test**, **packaging**, or **deploy**.
5. Change only one condition at a time.
6. Rerun Maven 3 to ensure the fix remains dual-compatible.
7. Verify artifacts and downstream consumers.
8. Report upstream when suspecting a regression, supplying a minimal reproducer after scrubbing sensitive data.

**Do not share `-X` debug logs publicly** if they contain private repository URLs, token/proxy settings, or CI secrets.

## 11. Labeling Migration Completion Levels

| Level | Permitted Claim | Not Yet Claimable |
| --- | --- | --- |
| `PREPARED` | Builds reliably on supported Maven 3, JDK 17, plugins audited | Maven 4 works |
| `DUAL_BUILD_PASS` | Maven 3 and Maven 4 build same source/tests in tested scope | All third-party plugins and production deploy are safe |
| `RELEASE_REHEARSAL_PASS` | Staging publish + Maven 3 consumer tests passed | Production has officially cut over |
| `MAVEN4_RUNTIME_DEFAULT` | CI/release uses Maven 4, rollback pin still works | Model 4.1 enabled (unless done) |
| `MAVEN4_MODEL_4_1` | Build POM uses 4.1 and selective features | POM build still runs on Maven 3 |
| `MIGRATION_COMPLETE` | Contracts, QA, release, monitoring, rollback, and ownership finalized | All future Maven 4 releases guaranteed compatible |

Level names in the table are **process conventions for this lesson**, not built-in Maven CLI states.

## 12. Sprint Execution Checklist

### Prepare Sprint

- [ ] Pin source commit and Maven 3 baseline.
- [ ] Run full `clean verify` and release-profile tests.
- [ ] Move Maven runtime JDK to 17+ locally and in CI.
- [ ] Confirm project target Java bytecode did not change inadvertently.
- [ ] Inventory parent POM, BOMs, plugins, core extensions, and custom goals.
- [ ] Pin plugin versions supported on Maven 3.
- [ ] Clean up duplicate plugins, POM model errors, and known warnings.
- [ ] Verify Wrapper, settings, mirrors/proxies, and CI credentials.
- [ ] Record baseline artifacts/tests/reports and rollback plan.

### Test Sprint

- [ ] Install a fixed Maven 4 RC/GA version in a separate job.
- [ ] Keep `modelVersion 4.0.0`; do not use `<subprojects>`/`root` attr prematurely.
- [ ] Print `mvn -version` in both jobs.
- [ ] Run dual-build with identical source/goals/profiles/JDK.
- [ ] Verify plugin compatibility and `.mvn/extensions.xml`.
- [ ] Triage model warnings/errors rather than looking only at `BUILD SUCCESS`.
- [ ] Run `mvnup check --model-version 4.0.0` for review.
- [ ] Apply fixes only in a branch with diff review.
- [ ] Rerun Maven 3 after every Maven 4 compatibility fix.
- [ ] Compare tests, artifacts, dependencies, packaging, and performance.
- [ ] Test Maven 4 staging publish and Maven 3 consumer if the project publishes libraries.
- [ ] Keep Maven 3 as production default until gates pass.

### Controlled Migrate Sprint

- [ ] Approve Maven 4 runtime as default after sign-off.
- [ ] Pin Maven version in Wrapper/CI.
- [ ] Verify Install/Deploy plugin defaults and repository metadata.
- [ ] Run production-like release rehearsal in staging.
- [ ] Monitor failures and maintain an executable rollback.
- [ ] Decide whether model 4.1.0 is genuinely needed.
- [ ] If so, run `mvnup check --model-version 4.1.0 --all`.
- [ ] Move model 4.1 into a dedicated branch and test all parents/BOMs/subprojects.
- [ ] Replace `<modules>` with `<subprojects>` only when the schema matches.
- [ ] Test consumer POM and Maven 3 downstream consumption of published artifacts.
- [ ] Review flattening policy before enabling.
- [ ] Verify root/path properties and profile/lifecycle behaviors.
- [ ] Update engineering docs, onboarding, and CI templates.
- [ ] Retire the Maven 3 job per policy once the dual-build window ends.

## 13. Practice Questions

1. Which JDK does Maven 4 require to **run Maven**? Does that force the Java application target to match?
2. Why upgrade the Maven 3 baseline and clean up warnings before testing Maven 4?
3. During dual-build, why must `modelVersion 4.0.0` be preserved?
4. How does `mvnup check` differ from `mvnup apply`?
5. Why should you not run `mvnup apply --model-version 4.1.0` on a branch still built by Maven 3 CI?
6. Is a plugin running on Maven 3.9 guaranteed to work on Maven 4?
7. When is `--fail-on-severity WARN` useful?
8. Why does running Maven 4 on Java 17 not force you to publish Java 17 JARs?
9. Which POM models distinguish `<modules>` and `<subprojects>`?
10. Does the `.mvn` root marker work with Maven 3?
11. Is `root="true"` permitted in model 4.0.0?
12. Is the Maven 4 Consumer POM always fully flattened by default?
13. Why test a downstream Maven 3 consumer after an artifact is published by Maven 4?
14. Why not run two Maven versions concurrently in the same `target` workspace?
15. How can changed `installAtEnd`/`deployAtEnd` defaults affect pipelines?
16. In the example, which module does `cli` depend on?
17. What exact two lines does Java `Main` print?
18. Once model 4.1.0 is enabled, is changing `PATH` alone enough to roll back to Maven 3?
19. Which release items are not proven by `mvn clean verify`?
20. When encountering a regression on a Maven 4 RC, what evidence should you gather before opening an issue?

### Guided Answers

- **1:** JDK 17+ runs Maven; the project target can differ if supported by compiler/toolchain.
- **2:** Reduces variables and standardizes the comparison baseline.
- **3:** Preserves Maven 3 compatibility and rollback.
- **4:** `check` dry-runs; `apply` edits POMs.
- **5:** Build POM 4.1 is Maven 4-only.
- **6:** Not guaranteed; custom/legacy APIs and extensions may fail.
- **7:** When you want Maven 4 to turn triaged warnings into a failing gate.
- **8:** Maven process runtime differs from compiler target.
- **9:** `<modules>` in 4.0.0; `<subprojects>` in 4.1.0.
- **10:** Yes.
- **11:** No; that is a model 4.1.0 feature.
- **12:** No; flatten is off by default in rc-7.
- **13:** To verify parent/dependency/classifier metadata for the ecosystem.
- **14:** Builds can overwrite `target` files, test reports, and cleanup.
- **15:** Artifact install/deploy is deferred until the end of the build, changing timing/ordering.
- **16:** `migration-core`.
- **17:** `Migration lab: READY` and `Core check: OK`.
- **18:** No; Maven 4-only POM/schema/plugins must be reverted.
- **19:** Staging deploy, downstream consumers, artifact metadata, full release plugins.
- **20:** Maven/JDK version, commit, exact goals/profiles, logs/stacktrace, minimal reproducer.

## 14. Conclusion and Decision Rule

**Do not start Maven 4 by converting every POM to 4.1.0.** The lowest-risk path per Apache Maven is:

**Prepare on Maven 3 → test Maven 4 in parallel fixing only compatibility errors → pass release gates → then consider Maven 4-only features.**

This structure keeps source and tests as a steady reference, preserves simple rollback before breaking changes, and prevents RC compatibility issues from turning into production outages. Model 4.1.0, subprojects, BOM packaging, version inference, and consumer POM are **capabilities worth exploring**, not prerequisites for Maven 4 to build a valid Maven 3 POM.

If a component is not yet compatible (custom plugin, extension, CI publisher), record the blocker and keep production on Maven 3 until fixed or until a tested workaround exists. **A good migration plan allows safe pauses**, never changing everything at once.

## Official Apache Maven Documentation

- [Starting with Maven 4 — Migration Guide](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html)
- [What's new in Maven 4?](https://maven.apache.org/whatsnewinmaven4.html)
- [Maven Upgrade Tool (`mvnup`)](https://maven.apache.org/tools/mvnup.html)
- [Maven Releases History](https://maven.apache.org/docs/history.html)
- [Maven 4.0.0-rc-7 Release Notes](https://maven.apache.org/docs/4.0.0-rc-7/release-notes.html)
- [Apache Maven POM Reference](https://maven.apache.org/pom.html)
- [Apache Maven — Multi-Module Projects](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Maven Wrapper Plugin](https://maven.apache.org/wrapper/maven-wrapper-plugin/)
- [Apache Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Apache Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven — Plugins Compatibility Plan](https://maven.apache.org/developers/compatibility-plan.html)
