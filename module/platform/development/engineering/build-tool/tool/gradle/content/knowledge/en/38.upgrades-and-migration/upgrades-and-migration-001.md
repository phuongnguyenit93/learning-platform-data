# Inventorying Gradle, JDK, Plugin, and Build API Versions in Use

## 1. Why Inventory Before Upgrading?

Upgrading Gradle is not just changing a version number in `gradle-wrapper.properties`. A Java build can simultaneously use multiple Java versions, multiple plugins from different declaration sources, build logic in `buildSrc`/included builds, and Gradle APIs that are deprecated or removed in the target version. Without knowing **what is used and where**, an upgrade can produce hard-to-trace failures: the Gradle Daemon fails to start, a plugin is incompatible, a compile task picks the wrong JDK, tests run on a different JVM, or a legacy API only breaks when CI executes a rarely used task.

This lesson belongs to **Build Tool Gradle → Upgrades and Migration**, focusing on **inventorying the current state** before rushing to edit the build. The goal is to establish a repeatable baseline for migration decisions.

You will be able to:

1. Identify the **actual Gradle distribution** via the Wrapper, comparing `./gradlew --version` against a global Gradle installation.
2. Distinguish **Gradle Client JVM**, **Gradle Daemon JVM**, **Java toolchain compiler/launcher**, Java bytecode target (`--release`), and IDE/CI JVMs.
3. Locate declaration sources for **plugin IDs, requested versions, and implementation versions** across `plugins {}`, `pluginManagement {}`, version catalogs, `buildscript {}`, `buildSrc`, convention plugins, and included builds.
4. Distinguish Gradle **core plugins** from external plugins; distinguish plugin versions from dependency versions.
5. Inventory **build APIs** in Groovy/Kotlin DSL, Java/Kotlin binary plugins, task types, properties, dependency configurations, scripts, and init scripts.
6. Use `--warning-mode=all`, `help`, `tasks`, `projects`, `dependencies`, `dependencyInsight`, `buildEnvironment`, and `javaToolchains` within their proper scope.
7. Create a runnable Java 17+ project using Gradle Groovy DSL and JUnit, then compile an inventory table with **evidence and confidence levels**.
8. Classify blockers/risks, build a compatibility matrix, and plan layered upgrades instead of changing everything at once.

**Principle:** an inventory should start from **the files in the repository**, then confirm via **the Wrapper and actual runtime**. Never treat the output of a single command as “the whole truth.” If you have only read files, label it `declared/requested`; if you have observed runtime/resolution, label it `observed/resolved`.

## 2. A Gradle Build Has Many Kinds of “Versions”

| Component | Meaning | Common Sources | How to Inventory |
| --- | --- | --- | --- |
| **Gradle Wrapper distribution** | The Gradle release driving the build. | `gradle/wrapper/gradle-wrapper.properties`: `distributionUrl`, `distributionSha256Sum`. | Read file + `./gradlew --version`. |
| **Wrapper launcher** | Scripts and JAR that download/run the distribution. | `gradlew`, `gradlew.bat`, `gradle-wrapper.jar`. | Review Git diff; verify official JAR/checksum. |
| **Gradle Client JVM** | JVM launching the command/Wrapper and connecting to the Daemon. | `JAVA_HOME`, PATH, IDE/Tooling API. | `java -version` in shell is a hint, insufficient for IDE. |
| **Gradle Daemon JVM** | JVM executing build logic/Gradle. | Daemon JVM criteria, `org.gradle.java.home`, Tooling API, environment. | `./gradlew --version` + Daemon config and logs as needed. |
| **Java compiler toolchain** | JDK containing `javac` for `compileJava`. | `java.toolchain`, per-task `javaCompiler`. | `javaToolchains`, compiler selection, and build scripts. |
| **Test JVM launcher** | JVM running unit/integration tests. | Java toolchain, `Test.javaLauncher`, custom test tasks. | Inspect Test task config/CI; do not infer from Gradle JVM. |
| **Target bytecode/API** | Java version targeted by compilation. | `options.release`, `sourceCompatibility`, `targetCompatibility`. | Script + compile metadata/classfile when needed. |
| **Core plugins** | Plugins bundled with the Gradle distribution. | `id 'java'`, `id 'application'`. | Plugin ID + Gradle release; no separate external version. |
| **External plugins** | Gradle plugins from Portal/private repo/included build. | `plugins {}`, aliases, `pluginManagement`, `buildscript`. | Record ID, requested version, resolution source, and implementation. |
| **Libraries / BOMs** | App/test dependencies; not synonymous with Gradle plugins. | `dependencies {}`, catalogs, constraints. | `dependencies`, `dependencyInsight`. |
| **Build API / DSL** | Gradle APIs called by build scripts/plugins. | Script code, plugin source, `buildSrc`/convention build. | Static search + Gradle deprecations + targeted tests. |

**No single `JAVA_VERSION` or `gradleVersion` variable describes this entire matrix.** Specifically, a build can run the Gradle Daemon on JDK 21, compile Java 17, and test on JDK 17 or 21 depending on configuration.

## 3. Inventory Order Before Running Build Logic

An unreviewed repository may contain a malicious Wrapper JAR or build script. **Do not start by running `./gradlew` from an untrusted source on a machine holding secrets.**

Sequence:

1. **Inspect Git/source files first:** `gradlew`, `gradle-wrapper.jar`, `gradle-wrapper.properties`, settings/build scripts, init scripts, included builds, and plugins.
2. **Verify the Wrapper:** confirm `distributionUrl` pins the right Gradle ZIP, `distributionSha256Sum` from an official source, and Wrapper JAR checksum/signature if the repository is new or the JAR changed.
3. **Only when the trust boundary is appropriate**, run observation commands `--version`, `help`, `javaToolchains`, and task reports.
4. **Read warnings and actual resolved state**, comparing them against declarations.
5. **Record the inventory baseline** tied to the Git commit, environment, commands, Gradle/JDK versions, and inventory timestamp; do not silently modify files.
6. **Only after the baseline is sufficient**, select target Gradle/JDK/plugin versions according to the compatibility matrix and migration guides.

**Note:** Gradle `help`, `projects`, and `tasks` are not read-only in a security sandbox sense: they can still execute settings/build scripts and apply plugins during the configuration phase. Run them on trusted source or an isolated runner.

## 4. Inventorying the Gradle Wrapper Accurately

### 4.1. Key Files

```text
repo/
├── gradlew
├── gradlew.bat
├── gradle/
│   ├── wrapper/
│   │   ├── gradle-wrapper.jar
│   │   └── gradle-wrapper.properties
│   └── gradle-daemon-jvm.properties   (if present)
├── settings.gradle or settings.gradle.kts
├── build.gradle or build.gradle.kts
└── gradle.properties                   (if present)
```

Example `gradle/wrapper/gradle-wrapper.properties` file:

```properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-9.9.0-bin.zip
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
```

Here **9.9.0** is the Gradle **declared distribution version**, not the Java version. The `-bin.zip` variant differs from `-all.zip`. With Gradle 9.x, the version value in `distributionUrl` for a released distribution uses the full `X.Y.Z` format.

On projects with hardened supply-chain controls, `distributionSha256Sum` should be present with the official SHA-256 for the **exact ZIP**. Do not copy an arbitrary example hash. Verify `gradle-wrapper.jar` separately because the Wrapper ZIP checksum **does not verify the launcher JAR itself**. See https://gradle.org/release-checksums/ .

### 4.2. Commands to Inspect the Actual Version

Linux/macOS:

```bash
./gradlew --version
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
```

To inspect the system-installed Gradle (if any):

```bash
gradle --version
```

These two commands **can report different versions**. Inside a repository, prefer the verified Wrapper; do not assume CI uses the global installation just because a developer's shell has a different Gradle version.

The report should record:

| Field | Meaning |
| --- | --- |
| `Gradle distribution declared` | Release in Wrapper properties. |
| `Gradle observed` | Release from Wrapper `--version`. |
| `Wrapper type` | `bin` or `all`, host/mirror/HTTPS. |
| `Wrapper checksum status` | Is SHA pinned? Has the JAR been verified? |
| `Global Gradle` | Global installation if present; for differentiation only, not the build baseline. |
| `CI/IDE wrapper usage` | Whether CI/IDE actually uses the Wrapper or overrides the Gradle distribution. |

### 4.3. When Declared and Observed Do Not Match

Check whether the user actually invoked `./gradlew` from the right root, whether another wrapper exists in an included build/subproject, whether the Gradle distribution URL was customized/mirrored, whether the IDE overrides the Gradle distribution, or whether a CI action pins its own version. In Gradle 9.x, `gradle --version` is only the **global** installation and does not change the Wrapper.

**Do not edit `distributionUrl` while inventorying.** Record the current state and create a separate upgrade PR after evaluating compatibility.

## 5. Inventorying the JDK: Do Not Conflate Client, Daemon, Compiler, and Test

### 5.1. Four Questions That Must Be Answered Separately

1. **Shell/client JVM:** What Java version does `java -version` print? Where does `JAVA_HOME` point?
2. **JVM running the Gradle Daemon:** Which Java version executes settings/build scripts/plugins? Is it overridden by `org.gradle.java.home`, IDE/Tooling API, or Daemon JVM criteria?
3. **JDK compiler toolchain:** Which compiler do `compileJava` and `compileTestJava` use?
4. **JVM running tests/app:** Do `Test.javaLauncher`, `JavaExec.javaLauncher`, or the application/runtime environment use the same JDK?

**Gradle 9.x requires JVM 17 or higher to run the Gradle Daemon.** Client launcher/Wrapper requirements may differ by version; consult the official compatibility matrix: https://docs.gradle.org/current/userguide/compatibility.html .

A project intentionally compiling/testing Java 11 can still run build logic on Gradle 9.9/JDK 21 if the toolchain and Gradle/JDK compatibility are supported. A Java 11 **target** does not mean the Gradle Daemon can run on JDK 11.

### 5.2. Shell and Gradle Daemon

Linux/macOS:

```bash
java -version
javac -version
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
./gradlew --version
```

Windows PowerShell:

```powershell
java -version
javac -version
Write-Output ("JAVA_HOME=" + $env:JAVA_HOME)
.\gradlew.bat --version
```

`java -version`/`javac -version` inspect tools from **shell PATH/JAVA_HOME**, without guaranteeing that `compileJava` or the Gradle Daemon uses those exact binaries. `--version` shows the Gradle release and JVM info depending on the Gradle version (some releases separate launcher and daemon JVMs).

**Watch out:** `JAVA_HOME` can differ from the compiler toolchain. An IDE may have its own **Gradle JVM**; CI may have a different `org.gradle.java.home` or wrapper/toolchain config, causing local PASS and CI FAIL even with identical project source.

### 5.3. Daemon JVM Criteria Take Precedence

Check `gradle/gradle-daemon-jvm.properties` if it exists. In Gradle versions supporting Daemon JVM criteria, this file is generated by the `updateDaemonJvm` task and may contain `toolchainVersion`/vendor/download URLs.

**Precedence matters:** Daemon JVM criteria (if configured) **take precedence over `JAVA_HOME` and `org.gradle.java.home`** according to Gradle docs. Without criteria, Gradle may use `org.gradle.java.home` or the environment/Tooling API. Never look at `JAVA_HOME` and conclude the Daemon JVM is guaranteed to match the shell.

Inventory record:

```text
Gradle Daemon JVM criteria file: present/absent
Requested Daemon Java version/vendor: <observed declaration>
org.gradle.java.home: configured/not configured (redact personal paths)
IDE Gradle JVM: <observed IDE configuration>
Actual Gradle JVM: <Gradle --version / diagnostics>
```

Lines with `<...>` are **templates to be filled with real evidence**, not output from an already-executed tool.

### 5.4. Toolchain/Compiler/Bytecode Target

Example in `build.gradle`:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

- `java.toolchain` requests a **JDK 17 compiler/launcher** via toolchain selection.
- `options.release = 17` instructs the compiler to emit Java 17-compatible bytecode/API; it **does not select or download a compiler JDK by itself**.
- `sourceCompatibility`/`targetCompatibility` differ from `--release`: they do not always prevent compilation from calling APIs newer than the target when using a newer compiler.
- Per-task overrides of `javaCompiler` or `javaLauncher` can differ from the project default, so inspect each important task rather than only the `java` extension.

To inspect toolchains detected by Gradle:

```bash
./gradlew -q javaToolchains
```

`javaToolchains` lists **detected JDKs/JREs** and metadata; it does not by itself prove which JDK `compileJava` actually selected. On default Java-plugin builds, this task is available. Inspect `JavaCompile.javaCompiler`, `Test.javaLauncher`, and `JavaExec.javaLauncher` in the DSL or appropriate diagnostics.

Toolchain auto-provisioning (if configured with a resolver) can download JDKs. Record **requested version/vendor** and **selected installation** separately; do not mistake a listed JDK for the JDK guaranteed to be used.

### 5.5. What Can Be Learned from Class Files?

`javap -verbose` can display the class file **major version**; Java 17 uses major **61**. That indicates the target bytecode, **not the specific javac/JDK vendor that compiled it**. For multi-release projects or different tasks, inspect the corresponding artifact/task.

Do not observe a major version in module A and conclude module B or the test JVM is the same.

## 6. Inventorying Plugin IDs/Versions Across All Declaration Sources

### 6.1. Distinguish Two Types of Plugins

**Core Gradle plugin:**

```groovy
plugins {
    id 'java'
    id 'application'
}
```

`java` and `application` are Gradle core plugins; they do not declare a separate external plugin version like Portal plugins. Plugin behavior comes from the Gradle release. A core plugin can be applied indirectly: `application` also applies the Java plugin.

**External plugin:**

```groovy
plugins {
    id 'org.example.code-quality' version '1.2.3'
}
```

This block **illustrates syntax**, using a fictional plugin ID and version; it is **not a runnable build script when the plugin does not exist**. You must record the **plugin ID**, **requested version**, resolution source (Plugin Portal/private repo/included build), Gradle compatibility, and actual implementation artifact/version.

### 6.2. Source 1: `plugins` Block in Each Project/Settings

Read `settings.gradle(.kts)` and `build.gradle(.kts)` of the root and **every subproject**. A plugin may only be applied in `:android`, `:api`, or `:build-logic`. Look for:

- `plugins { id '...' version '...' }`.
- `plugins { alias(libs.plugins.someAlias) }`.
- `apply false` at the root: the plugin version is declared/resolved as policy, but **it does not mean the plugin is applied to the root**.
- `apply plugin: '...'`: legacy plugin application, which may pull its implementation from a separate `buildscript` classpath/configuration.
- Script plugins `apply from: '...'`: may contain additional `apply plugin`, task APIs, or plugin-dependent logic.
- Settings plugins and init scripts applied prior to project configuration.

**No single core Gradle command prints every requested/selected ID+version for every plugin from every source.** You must inspect static declarations, resolution policies, and runtime evidence.

### 6.3. Source 2: `settings.pluginManagement`

In `settings.gradle`, the `pluginManagement` block may define:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
    plugins {
        id 'org.example.code-quality' version '1.2.3'
    }
}

rootProject.name = 'sample'
```

This is an **illustrative example** with a fictional external plugin. When a project applies the corresponding plugin ID without specifying a version, `pluginManagement.plugins` supplies the default version.

Also inspect:

- `pluginManagement.resolutionStrategy.eachPlugin`: can alter the plugin request, mapping ID → module coordinates or version.
- `pluginManagement.includeBuild('build-logic')`: plugins may be supplied by an included plugin build rather than downloaded from the Portal.
- `pluginManagement.repositories`: a private plugin repository can change where artifacts come from.
- Settings `plugins {}` can apply a Settings plugin, which differs from a Project plugin.

The inventory result should store both **declared request** and **effective resolution policy**, not just a single `id '...'` line.

### 6.4. Source 3: Version Catalog

Example `gradle/libs.versions.toml`:

```toml
[versions]
quality = "1.2.3"

[plugins]
quality = { id = "org.example.code-quality", version.ref = "quality" }

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version = "3.17.0" }
```

This is an **illustrative sample**, not a runnable dependency/plugin benchmark because the external plugin is fictional. In Gradle Groovy DSL, code uses:

```groovy
plugins {
    alias(libs.plugins.quality)
}
```

The version resides at `[versions].quality` rather than appearing in `build.gradle`. Multiple version catalogs can be imported in `dependencyResolutionManagement { versionCatalogs { ... } }`; do not assume only `libs.versions.toml` exists.

**Distinction:** plugin alias `libs.plugins.quality` and library alias `libs.commons.lang3` represent different coordinate types. A catalog **centralizes requested versions**; it does not by itself tell you the actual plugin implementation module/compatibility or resolved library versions when constraints exist.

### 6.5. Source 4: Legacy `buildscript` Classpath and `apply plugin`

Some older builds:

```groovy
buildscript {
    repositories {
        gradlePluginPortal()
    }
    dependencies {
        classpath 'org.example:quality-gradle-plugin:1.2.3'
    }
}

apply plugin: 'org.example.code-quality'
```

This is **illustrative code** with fictional coordinates, not buildable if the repository lacks the plugin. The version is determined via the `classpath` dependency and does not necessarily appear on `apply plugin`.

Use:

```bash
./gradlew buildEnvironment
```

`buildEnvironment` displays the **buildscript dependencies/classpath** of the project targeted by the command; it is not guaranteed to list all plugins from `plugins {}`, included builds, or Settings plugins.

Example for a subproject:

```bash
./gradlew :app:buildEnvironment
```

If root `buildEnvironment` reports “No dependencies,” there can still be core plugins or `plugins` DSL declarations; it is **not proof that the build has no plugins**.

### 6.6. Source 5: Convention Plugins, `buildSrc`, Included Builds

Inspect:

```text
repo/
├── buildSrc/
│   ├── build.gradle(.kts)
│   └── src/main/...
├── build-logic/
│   ├── settings.gradle(.kts)
│   ├── build.gradle(.kts)
│   └── src/main/...
├── settings.gradle(.kts)
└── subprojects/...
```

- `buildSrc` is a special build-logic project with its own dependencies, plugins, and Gradle APIs.
- `includeBuild('build-logic')` enables composite builds; `pluginManagement.includeBuild` resolves convention/binary plugins from an independent build.
- **Precompiled script plugins** (`*.gradle` or `*.gradle.kts` in build-logic source folders) can apply plugins internally.
- **Binary plugins** `Plugin<Project>`/`Plugin<Settings>` use Gradle APIs, their own Kotlin/Groovy/Java/JVM target, and external dependencies; inventory them as a software component.
- The plugin build's project version (`version='...'`) is not itself the Gradle release; record it independently.

If the consumer uses `includeBuild`, running `./gradlew projects` once at the root is not enough to conclude you have audited all included builds. Read files within each build boundary and mark ownership.

### 6.7. Source 6: CI, Init Scripts, and IDE

Plugins/versions can be injected via:

- CI jobs passing `--init-script` or `GRADLE_USER_HOME/init.d`.
- Gradle Enterprise/Develocity integration, build scans, or security plugins injected by the runner.
- Android Gradle Plugin via root convention/version catalog or `pluginManagement`.
- IDE Gradle sync via init scripts/Tooling API configuration.
- Project `gradle.properties` or environment variables controlling plugin versions/dynamic settings.

**Do not copy raw credentials from `gradle.properties`/CI variables into the inventory.** Record only config key names or presence status, redacting user home paths, repository tokens, and private URLs per policy.

## 7. Distinguishing Plugin ID, Requested Version, Applied Plugin, and Implementation

A standard inventory should record at least:

| Attribute | Example Meaning |
| --- | --- |
| Plugin ID | `application` or `org.example.code-quality`. |
| Type | Core, external Portal, private repo, `buildSrc`/precompiled convention, included build. |
| Scope | Settings/Project, or plugin loaded from an init script. |
| Declared/requested version | `1.2.3`, catalog alias/ref, `pluginManagement` default, or core/no version. |
| Applied where? | Root, `:app`, `:lib`, included build; `apply false` ≠ applied. |
| Resolved implementation | JAR/module/version or included plugin source; what evidence exists? |
| Compatibility | Vendor docs/matrix against target Gradle/JDK/Kotlin/Groovy/AGP if relevant. |
| Evidence | `file:line`, command/log/repository metadata, commit. |
| Confidence | Declared only, resolved, runtime-confirmed, unverified. |

**Do not equate `Plugin ID` with Maven `group:name` or the Gradle plugin implementation class.** The Plugin Portal can use a **plugin marker artifact** to redirect from ID/version to an implementation module with different coordinates. Therefore, beyond the plugin request, inspect resolution policy/implementation artifacts when migrations are sensitive.

**Core plugins:** typically record “Gradle core; version follows Gradle distribution,” without inventing a separate plugin artifact version.

## 8. Inventorying Build APIs Used, Not Just Libraries

### 8.1. Where Can APIs Live?

- Project DSL: `build.gradle`, `build.gradle.kts`.
- Settings DSL: `settings.gradle`, `settings.gradle.kts`.
- Script plugins applied via `apply from`.
- `buildSrc`, `build-logic`, precompiled script plugins.
- Binary plugin code: `org.gradle.api.Plugin`, `Project`, `Task`, `DefaultTask`, `Provider`, `Property`, `TaskProvider`.
- Code creating/consuming configurations, artifact transforms, custom repository rules.
- Init scripts applied by CI/IDE.
- Vendor plugin source **outside the repository**: known only through release notes, dependency graphs, and diagnostics when the plugin runs.

An API may **compile on the current Gradle release yet already be deprecated**, and be removed in a future major release. Another API may not be deprecated yet still slow down builds or break Configuration Cache compatibility.

### 8.2. Priority Inventory Categories

| Category | Code Signals | Why Inspect |
| --- | --- | --- |
| Task configuration | `tasks.create`, `tasks.all`, `tasks.register`, `tasks.named`. | Eager realization affects performance; move to lazy APIs where appropriate. |
| Lifecycle | `afterEvaluate`, `taskGraph` listeners, `gradle.projectsEvaluated`. | Compatibility, ordering, and Configuration Cache risks; do not automatically assume every call is deprecated. |
| Dependency configurations | Legacy `compile`, `testCompile`, `runtime`; modern `implementation`, `testImplementation`. | Legacy configurations may be removed; follow the version-specific migration guide. |
| Deprecated Gradle APIs | `org.gradle.util`, `org.gradle.internal`, removed properties/methods. | Unstable internal APIs; vendor plugins may also use them. |
| Task inputs/outputs | `@Input`, `@OutputFile`, `@TaskAction`, `@Internal`. | Validation, build cache correctness, Configuration Cache. |
| Lazy properties | `Property<T>`, `Provider<T>`, `RegularFileProperty`, `DirectoryProperty`. | Avoid eager evaluation and hidden state. |
| Java compiler/tests | `options.release`, `javaCompiler`, `javaLauncher`, `useJUnitPlatform()`. | JDK/bytecode compatibility, test runtime. |
| Plugin development | `java-gradle-plugin`, `gradleApi()`, `gradlePlugin { }`, `validatePlugins`. | Plugin compiled against Gradle API and public task contract. |
| Repository/resolution | `pluginManagement`, `dependencyResolutionManagement`, `resolutionStrategy`, constraints. | Build/plugin graph and security/reproducibility. |
| DSL languages | Groovy DSL, Kotlin DSL, Gradle-embedded Groovy/Kotlin, custom Java/Kotlin plugins. | Embedded-language upgrades can break build scripts/plugins. |

A literal search for `org.gradle.internal` is only a **red flag**, not proof of an error by itself. A third-party plugin may use internal APIs whose source is not in the repo, so plugin compatibility reports and build tests are required.

### 8.3. Searching Git-Tracked Files

If the team agrees to inspect the repository and Git is available, run **read/search-only** commands without modifying source:

```bash
git ls-files -- '*.gradle' '*.gradle.kts' '*.toml' 'gradle.properties'
git grep -n -E 'pluginManagement|includeBuild|buildscript|apply plugin:|afterEvaluate|tasks.create|org.gradle.internal|org.gradle.util' -- '*.gradle' '*.gradle.kts' '*.toml'
```

`git ls-files` lists only **tracked** files. Untracked/CI-generated files or init scripts outside the repo will not appear. `git grep` patterns are for **triage**, not a static analyzer/parser that understands Gradle DSL or multiline rules. Do not read/upload secret values just to “scan thoroughly.”

If Git is unavailable or Windows shell quoting differs, use your editor's “Find in Files” with the same keywords and authorized scope. For Kotlin DSL, also search for `tasks.register<...>`, `id("...")`, `alias(libs.plugins...)`, and source imports.

### 8.4. `--warning-mode=all` to Surface Actual Deprecations

Once the Wrapper is trusted:

```bash
./gradlew help --warning-mode=all --console=plain
./gradlew build --warning-mode=all --console=plain
```

- `help` surfaces warnings in settings/project configuration or plugin application paths.
- `build` triggers compile/test/package; it can catch deprecated APIs called only inside task actions.
- Many CI-specific tasks such as publish/codegen/integrationTest **are not part of `build`**; run appropriate targeted tasks in a controlled environment.
- `--warning-mode=all` prints full deprecation messages, helping locate origins and migration links.
- `--warning-mode=fail` **fails the build when warnings occur**, suited as a quality gate **after** the baseline is clean—do not enable it initially and treat every failure as the same Gradle migration blocker.

Do not confuse Java/Kotlin compiler warnings or plugin logs with **Gradle deprecation warnings**; classify them by source. Some plugin APIs break in a new major version without prior deprecation in the running release, so still consult plugin compatibility matrices.

### 8.5. Task Discovery and Dry Run

```bash
./gradlew projects
./gradlew tasks --all
./gradlew help --task test
./gradlew build --dry-run
```

Limitations:

- `projects` shows the project hierarchy of the main build; it does not prove all included builds were inventoried.
- `tasks --all` lists visible task names, not plugin versions.
- `help --task test` describes a task, useful for understanding task types/options.
- `--dry-run` simulates task graph execution **without running task actions**, though initialization/configuration still runs. It cannot prove tests, compilation, or published artifacts are compatible.

## 9. Is Dependency Inventory Different from Plugin Inventory?

Gradle `dependencies` and `dependencyInsight` primarily describe **project configurations and module selections**:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath
```

The configuration names above apply to the **Java plugin/project** in the lab. Android/Kotlin/custom plugin projects have different configurations; run `./gradlew dependencies` to identify valid names first.

**Notes:**

- `dependencies` displays the graph and may resolve metadata; it does not necessarily download every binary JAR if unneeded.
- `dependencyInsight` explains the selected version and reasons (constraints/BOM/conflicts); it does not automatically discover plugin IDs.
- `buildEnvironment` displays the buildscript classpath, **not the complete plugin ID/version inventory**.
- A library `org.junit.jupiter:junit-jupiter` **is not a Gradle plugin**.
- A **version catalog** defines declarations, while `dependencyInsight` shows the actual selected version of a module in a configuration.

If an inventory needs **both buildscript/plugin classpaths and app dependencies**, use separate columns/sections. Do not lump everything under one “Gradle dependencies” label and lose the distinction.

## 10. Hands-On Java 17+ Lab — An Inventoriable Baseline

This lab is **a single-project Gradle Groovy DSL build**. It intentionally uses only the core `application` plugin to avoid depending on a specific third-party Gradle plugin, while using an external **Java library** (Commons Lang) and JUnit to illustrate plugins vs dependencies.

Goal: run the application and two JUnit tests, then record `declared`, `observed` versions, JDK toolchain, and build APIs.

### 10.1. Preparation

Requires JDK **17+** for Gradle 9.x/JDK 17 toolchain, a **generated and verified** Gradle Wrapper 9.9.0 (or your team's pinned compatible Gradle version), and network/trusted Maven Central access if dependencies are not cached.

Structure:

```text
gradle-inventory-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/example/InventoryApp.java
    └── test/java/example/InventoryAppTest.java
```

Wrapper files must be generated via `gradle wrapper` or `gradle init` using a trusted installation. Writing only `build.gradle` does not generate `gradlew` or the JAR.

### 10.2. `settings.gradle`

```groovy
rootProject.name = 'gradle-inventory-lab'
```

### 10.3. Complete `build.gradle`

```groovy
plugins {
    id 'application'
}

group = 'example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'

    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

application {
    mainClass = 'example.InventoryApp'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

**Immediate inventory from the code:**

- Plugin ID `application` is a **core plugin**. It also applies `java` indirectly, with no external `version '...'`.
- `version='1.0.0'` is the **project version**, not the Gradle version or plugin version.
- External Java library `commons-lang3:3.17.0` is an **application dependency**, not a Gradle plugin.
- JUnit BOM `5.11.4` aligns JUnit modules, separate from the Gradle release and target Java 17.
- `java.toolchain=17` requests Java compiler/test tools via toolchain; `options.release=17` sets the Java 17 API/bytecode target.
- `tasks.withType(...).configureEach` and `tasks.named` are **lazy/task configuration APIs** worth noting in the build API inventory.
- `useJUnitPlatform()` enables JUnit Jupiter support for the `test` task.
- Avoid applying external plugins just to perform an inventory, preventing unnecessary dependency/plugin resolution in the baseline.

### 10.4. `src/main/java/example/InventoryApp.java`

```java
package example;

import org.apache.commons.lang3.StringUtils;

public final class InventoryApp {
    private InventoryApp() {
    }

    public static String message(String recipient) {
        return "Inventory: "
                + StringUtils.capitalize("hello")
                + ", " + recipient + "!";
    }

    public static void main(String[] args) {
        String recipient =
                args.length == 0 ? "Gradle" : args[0];
        System.out.println(message(recipient));
    }
}
```

`StringUtils.capitalize("hello")` returns `Hello`. The Java project requires the external Commons Lang artifact at compile time; Gradle's `application` plugin provides the `run` task.

### 10.5. `src/test/java/example/InventoryAppTest.java`

```java
package example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class InventoryAppTest {
    @Test
    void defaultRecipient() {
        assertEquals(
                "Inventory: Hello, Gradle!",
                InventoryApp.message("Gradle"));
    }

    @Test
    void customRecipient() {
        assertEquals(
                "Inventory: Hello, Team!",
                InventoryApp.message("Team"));
    }
}
```

There are **2 JUnit Jupiter test methods**. Test source does not directly use Gradle APIs; the Gradle `Test` task compiles and runs tests using the corresponding toolchain/launcher.

### 10.6. Practice Commands

Linux/macOS:

```bash
./gradlew --version
./gradlew -q javaToolchains
./gradlew build --warning-mode=all --console=plain
./gradlew -q run
./gradlew -q run --args="Team"
```

Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat -q javaToolchains
.\gradlew.bat build --warning-mode=all --console=plain
.\gradlew.bat -q run
.\gradlew.bat -q run --args="Team"
```

**Java main stdout without arguments:**

```text
Inventory: Hello, Gradle!
```

**Stdout when passing Team:**

```text
Inventory: Hello, Team!
```

This is stdout **from the Java application**, not the full Gradle console transcript. Build logs, deprecation warnings, and JDK vendor/toolchain paths can vary across machines; **do not fabricate exact `./gradlew --version` lines**. If the environment is compatible and dependencies resolve, the two JUnit tests **are expected to PASS**; state that they ran successfully only after observing actual output on the learner's machine.

### 10.7. Inspecting the Dependency Graph in the Lab

```bash
./gradlew dependencies \
  --configuration runtimeClasspath \
  --console=plain
./gradlew dependencies \
  --configuration testRuntimeClasspath \
  --console=plain
./gradlew dependencyInsight \
  --dependency commons-lang3 \
  --configuration runtimeClasspath \
  --console=plain
./gradlew buildEnvironment --console=plain
```

`buildEnvironment` may show very few or no dependencies because the lab uses the **core `application` plugin** and declares no legacy `buildscript.classpath`. That does **not** mean `commons-lang3` or JUnit does not exist: they belong to project runtime/test configurations, not the buildscript classpath.

### 10.8. Creating an Inventory Record from the Lab

| Item | Requested/Declared | Observed/Evidence to Fill In | Risk |
| --- | --- | --- | --- |
| Gradle | Wrapper `9.9.0` if generated properly. | `./gradlew --version`, properties path/commit. | Wrong Wrapper version on IDE/CI. |
| Gradle JVM | Java >= 17 per Gradle 9.9 requirements. | Version output, Daemon criteria/`JAVA_HOME`/IDE. | Daemon JDK too old or differs from CI. |
| Java toolchain | `17`. | `javaToolchains` + selected compiler evidence. | JDK 17 missing/unprovisionable. |
| Bytecode target | `--release 17`. | `JavaCompile` options/class major=61 when checked. | Running app on JVM <17. |
| Plugin | `application`, core. | `build.gradle` + Gradle core behavior. | Gradle major API changes. |
| App library | `commons-lang3:3.17.0`. | `runtimeClasspath` / `dependencyInsight`. | Dependency conflicts/CVE. |
| Tests | JUnit BOM `5.11.4`, Jupiter, launcher. | `testRuntimeClasspath`, test reports. | Test engine/version mismatch. |
| Build API | `tasks.named`, `configureEach`, `java.toolchain`. | `build.gradle` path/line + warning-mode output. | Incompatibilities on Gradle upgrade. |

**This is a requested inventory template**, not runtime results already observed on the learner's machine. Fill in `Observed` from real commands during practice.

## 11. Inventory Template for a Real Project

### 11.1. Component Table

| ID | Layer | Scope | Declared | Observed/Resolved | Evidence | Owner | Compatibility | Action |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| G-01 | Gradle Wrapper | root | `9.9.0-bin` | from Wrapper `--version` | `gradle-wrapper.properties`, checksum | Build team | Gradle/JDK matrix | Keep/upgrade. |
| J-01 | Gradle Daemon JDK | CI/local | criteria/Java home | actual JVM | `--version`, CI config | Platform | Gradle Daemon >=17 | Align if needed. |
| J-02 | JavaCompile toolchain | `:app` | 17 | selected JDK | toolchain DSL+metadata | App team | Target 17 | Validate. |
| P-01 | Plugin | `:app` | ID + requested version | artifact/implementation | script/catalog/plugin portal | Build team | plugin release notes | Check. |
| P-02 | Internal convention | `build-logic` | source/project version | applied where | settings `includeBuild` + plugin sources | Platform | Gradle API compatibility | Test. |
| A-01 | Gradle API | `buildSrc` | task creation, Provider APIs | warnings + source | `file:line` / `--warning-mode=all` | Build team | deprecation/removal | Refactor. |

This is a **schema**; illustrative IDs/versions are not discovered facts. In production teams, store the inventory in a version-controlled document linking to exact sources/PRs while excluding hostnames, usernames, and credentials.

### 11.2. Critical Evidence Fields

- **Repository + commit SHA**: ensures later readers know which source revision was inventoried.
- **Build boundary**: root build, each included build, `buildSrc`, settings plugins, and init/CI-injected scripts.
- **Scope**: which project applies the plugin; `apply false` vs actually applied.
- **Declared vs effective**: version from script/catalog vs actual artifact/daemon/compiler.
- **Source line/command**: `file:line`, `--version`, `dependencyInsight`, deprecation warning.
- **Target version/risks**: does the plugin support the target Gradle/JDK? Do SDK/AGP/Kotlin compiler versions align?
- **Confidence**: observed, inferred from declaration, unknown.
- **Owner and next action**: responsible for updating the plugin/build logic/tests.
- **Privacy**: do not include raw repository tokens, CI secrets, or private file contents in shared reports.

If you do not know where a requested plugin version comes from, **do not guess `1.2.3`**. Mark it unknown and trace `pluginManagement`, catalogs, and dependency resolution rules.

## 12. Building a Compatibility Matrix Before Choosing a Target Version

An effective migration plan evaluates these relationships:

| Relationship | Why Check |
| --- | --- |
| Gradle target ↔ Gradle Daemon JVM | Gradle 9.x requires Daemon JVM 17+; newer Java releases are supported only from specific Gradle minors. |
| Gradle target ↔ Java toolchain | Compiler/launcher support differs from daemon support; a brand-new Java version may not yet be fully supported. |
| Gradle target ↔ Gradle core APIs | Deprecated/removed DSL/configuration/task APIs, embedded Groovy/Kotlin changes. |
| Gradle target ↔ external plugin version | A plugin may call Gradle internal APIs or use plugin markers/transform APIs that no longer work. |
| Plugin version ↔ Kotlin/AGP/Android SDK | Separate vendor compatibility matrices; Gradle compatibility alone is insufficient. |
| Gradle/Java toolchain ↔ test frameworks | JUnit engine, TestKit, Test task launcher, bytecode target. |
| Compiler target ↔ production runtime | `--release 17` will not run on JVM 11; CI deployment targets must match. |
| IDE/CI/Wrapper ↔ developers | IDE Gradle sync JDK and CI runtime may differ from local shells. |

An example **non-inference**: knowing Gradle 9.9 supports Daemon JVM 17+ **is not enough** to claim external plugin version `1.2.3` supports Gradle 9.9. You need the plugin publisher's release notes/compatibility table and build tests.

### 12.1. Source of Truth

Prioritize:

1. Official Gradle **Compatibility Matrix** for Gradle/JDK/embedded languages.
2. Official Gradle **Upgrade Guide** for breaking changes and deprecations.
3. Plugin vendor release notes / Gradle Plugin Portal metadata + actual tested compatibility.
4. Actual CI/IDE configurations and TestKit/regression tests.
5. Source declarations + resolution logs.

Do not use a blanket “Java 17 is compatible with all Gradle 9.x” claim to skip individual Gradle release/JDK minor specifics. Also do not raise the Java language target solely because the Gradle Daemon must move to 17.

## 13. Turning Inventory into a Controlled Upgrade Plan

**Phase 1 — Baseline:** keep Wrapper/plugins/JDK unchanged; run `help`, `build`, `test`, `--warning-mode=all`, and key CI tasks, saving logs.

**Phase 2 — Plugin compatibility:** for plugins hitting deprecations/internal APIs, identify target plugin releases and dependent plugins; do not upgrade Gradle first and only later update a plugin already known to be incompatible.

**Phase 3 — Gradle Wrapper:** upgrade Gradle in a dedicated PR, including Wrapper scripts/JAR/properties + official ZIP SHA; review the migration guide and `./gradlew --version`.

**Phase 4 — JVM/toolchains:** keep app target compatible with deployment, switch Daemon JVM if Gradle requires it, adjust project toolchains intentionally, and test CI/IDE.

**Phase 5 — Build APIs:** migrate deprecated/removed APIs to alternatives per Gradle docs; avoid changing plugin conventions and converting Java/Groovy DSL to Kotlin DSL in the same PR unless necessary.

**Phase 6 — Validation:** compile, test, packaging, codegen, `integrationTest`/publishing, configuration cache, build cache, TestKit, and relevant matrices.

**Phase 7 — Lock baseline:** commit the documented inventory matrix, Wrapper/checksum, plugin version catalogs, and dependency/verification lockfiles per policy; update runbooks.

Declare migration complete only after **runtime versions, plugin declarations/resolution, build APIs, and CI jobs** have all been re-verified.

## 14. Common Mistakes When Inventorying

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `gradle --version` differs from `./gradlew --version` | Global installation differs from project Wrapper. | Record both; use Wrapper as the baseline. |
| `java -version` is 21 but Gradle uses 17 | Daemon criteria, `org.gradle.java.home`, or IDE setting. | Inspect Daemon JVM config/output. |
| `javaToolchains` lists 3 JDKs | Command lists available installations. | Identify the selected compiler/launcher of the task. |
| Gradle 9.x fails before configuration on JDK 11 | Gradle Daemon requires JVM 17+. | Run on a supported JDK; keep toolchain target separate. |
| Reading `options.release=11` and concluding Daemon is 11 | Target bytecode differs from Gradle runtime. | Inspect `--version`/Daemon separately. |
| Plugin has no version in `build.gradle` | Version comes from `pluginManagement`/catalog, core plugin, or included build. | Trace all sources. |
| Root `apply false` counted as root-applied plugin | Declaration does not mean applied. | Distinguish requested/available from applied. |
| `buildEnvironment` reports no dependencies | Reflects only buildscript classpath. | Inspect `plugins` DSL and project configurations separately. |
| `dependencies` used to find plugin IDs | Primarily a dependency graph report. | Trace plugin declarations/markers/build logic. |
| Core `application` recorded as version 1.0.0 | 1.0.0 is the project version. | Core plugins follow the Gradle release. |
| Tests only ran `help` so custom task warnings were missed | Task actions never executed. | Run targeted workflow/CI tasks. |
| `--dry-run` PASSES but real compile/test fails | Dry-run does not execute actions. | Run for real in a safe environment. |
| `grep` misses a plugin version | Multiline/alias/dynamic resolution/init script/untracked files. | Search scoped files and resolution policy; do not guess. |
| Source search finds `org.gradle.internal` | Internal API, potentially unstable. | Check source/release notes and migrate to public API where possible. |
| Third-party plugin uses internal API not visible in repo | Plugin source resides inside the artifact. | Check vendor release notes, build tests, and deprecation logs. |
| CI differs from local | Wrapper override, Daemon JVM/IDE JDK, toolchain/mirror/CI flags. | Compare inventory per environment. |
| Missing exact compiler JDK info | Looking only at `JAVA_HOME`/`javaToolchains`. | Inspect `JavaCompile.javaCompiler` and toolchain selection. |
| Inventory captures passwords from `gradle.properties` | Reading/writing raw secrets into reports. | Redact paths/tokens/credentials; record only key/status. |
| A “plugin version” differs from the Maven artifact version | Plugin marker mapping points to implementation artifact. | Record both ID/requested version and implementation/resolution. |

## 15. Practice Exercises

**Exercise 1 — Gradle version:** a terminal prints global Gradle 8.x, while Wrapper properties pin 9.9.0. When CI invokes `./gradlew`, which version is the baseline? **Wrapper 9.9.0**, confirmed via `./gradlew --version`.

**Exercise 2 — JVM:** `java -version` prints 21, while `gradle-daemon-jvm.properties` requests 17. Can you record “Gradle Daemon=21” solely from the shell? **No**, inspect Daemon criteria and actual JVM.

**Exercise 3 — Compiler:** `java.toolchain.languageVersion=17` while `options.release=11`. What is the difference? **JDK 17 compiler targeting Java 11 bytecode/API** (if supported by Gradle/JDK).

**Exercise 4 — JVM vs classfile:** a class has major version 61. It proves a Java 17 target, but does it prove a specific Java 17 compiler vendor was used? **No**.

**Exercise 5 — Core plugin:** `plugins { id 'application' }`. Should you record an external version for `application`? **No**, it is a core plugin bundled with Gradle.

**Exercise 6 — Plugin alias:** `plugins { alias(libs.plugins.quality) }`. Where is the version? **In the version catalog or an imported catalog definition**.

**Exercise 7 — `apply false`:** Root has `id 'org.example.code-quality' version '1.2.3' apply false`. Does that prove the plugin is applied to the root? **No**.

**Exercise 8 — `buildEnvironment`:** The report is empty even though the repo uses `plugins { id 'application' }`. Is that a contradiction? **No**; the buildscript classpath differs from `plugins` DSL/core plugins.

**Exercise 9 — Legacy plugin:** `apply plugin: 'org.example.code-quality'` has no version. Where else do you look? **`buildscript` classpath, `pluginManagement`, init scripts, or convention context**.

**Exercise 10 — Included build:** Settings has `pluginManagement { includeBuild('build-logic') }`. What else must be inventoried? **Gradle/plugin versions, compiler target, and build APIs of `build-logic`**.

**Exercise 11 — Deprecated API:** `--warning-mode=all help` shows no warnings. Is that enough to conclude no deprecated APIs exist in custom task actions? **No**; run the relevant tasks.

**Exercise 12 — Eager API:** `tasks.create` can cause eager configuration. Is it always a compile/deprecation error? **Not by default**; evaluate task configuration avoidance and the specific version.

**Exercise 13 — Internal API:** code imports `org.gradle.internal.X`. What must be done? **Identify a public alternative, plugin origin, and target Gradle compatibility**.

**Exercise 14 — Dependency graph:** to know why `commons-lang3` resolved to version 3.17.0, what do you use? **`dependencyInsight`** on the appropriate configuration.

**Exercise 15 — Test engine:** JUnit API has a version from the BOM, yet `test` does not run. Where might the issue lie? **JUnit Platform/engine/runtime classpath or test task config**, not necessarily the Gradle Wrapper version.

**Exercise 16 — CI:** local uses Wrapper/JDK 21, CI overrides Gradle JVM to 17. What do you record in the inventory? **Two environments with separate evidence**.

**Exercise 17 — Plugin marker:** plugin ID differs from the implementation module name. Is that a bug? **Not necessarily**; a marker artifact can map ID/version to different implementation coordinates.

**Exercise 18 — `--dry-run`:** does `./gradlew build --dry-run` PASS prove tests PASS? **No**, task actions do not execute.

**Exercise 19 — Security:** should you run `./gradlew help` on a repo with an unverified Wrapper and CI secrets just to inventory it? **No**, build logic can execute arbitrary code.

**Exercise 20 — Migration:** before changing the Wrapper, what minimum evidence is needed? **Current Gradle/JDK/IDE/CI versions, plugin IDs/versions/origins, build APIs/deprecations, baseline test/CI outputs, and the target compatibility matrix**.

### Quick Self-Check

1. **Where is the Gradle release specified?** Wrapper `distributionUrl`.
2. **Standard version command?** `./gradlew --version`.
3. **Does global Gradle always match the Wrapper?** No.
4. **Minimum Java required for Gradle 9.x Daemon?** 17.
5. **Does `JAVA_HOME` prove the compiler JDK?** No.
6. **Do Gradle Daemon criteria take precedence over `JAVA_HOME`?** Yes, when configured.
7. **Command to list detected JDKs?** `javaToolchains`.
8. **Do detected toolchains equal the selected compiler?** No.
9. **Does `options.release` pick the JDK binary?** No.
10. **Does the core `application` plugin have an external version?** No.
11. **What aliases do version catalogs store?** Libraries, plugins, versions, bundles.
12. **Does `apply false` mean applied?** No.
13. **Does `buildEnvironment` list all `plugins` DSL plugins?** No.
14. **Is `dependencies` a complete plugin inventory tool?** No.
15. **Can a plugin marker differ from the implementation module?** Yes.
16. **Does `help` run all task actions?** Not all task actions.
17. **Does `--dry-run` verify test results?** No.
18. **What is `--warning-mode=all` used for?** Showing deprecation warnings.
19. **Is `org.gradle.internal` a stable public API?** No.
20. **Must a migration validate CI/IDE?** Yes.

## 16. Official References

- **Gradle Wrapper:** distribution version source, scripts/JAR, checksums, how to upgrade: https://docs.gradle.org/current/userguide/gradle_wrapper.html
- **Gradle Compatibility Matrix:** Gradle JVM, Java toolchains, and Gradle release support: https://docs.gradle.org/current/userguide/compatibility.html
- **Gradle Daemon:** client vs daemon, criteria, `org.gradle.java.home`, `updateDaemonJvm`: https://docs.gradle.org/current/userguide/gradle_daemon.html
- **Gradle Toolchains:** toolchain compiler/launcher, `javaToolchains`, `--release`: https://docs.gradle.org/current/userguide/toolchains.html
- **Gradle Build Environment:** `gradle.properties`, `JAVA_HOME`, configuration precedence: https://docs.gradle.org/current/userguide/build_environment.html
- **Gradle Plugin Management:** core/external IDs, plugin marker artifacts, repositories: https://docs.gradle.org/current/userguide/plugins_intermediate.html
- **Gradle Version Catalogs:** aliases, declared versions, and imported catalogs: https://docs.gradle.org/current/userguide/version_catalogs.html
- **Gradle Multi-Project:** project hierarchy/boundaries: https://docs.gradle.org/current/userguide/multi_project_builds.html
- **Gradle Composite Builds:** included builds and plugin development builds: https://docs.gradle.org/current/userguide/composite_builds.html
- **Gradle Viewing Dependencies:** `dependencies`, `dependencyInsight`: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
- **Gradle Command-Line Interface:** `--warning-mode=all`, `--dry-run`, task reports: https://docs.gradle.org/current/userguide/command_line_interface.html
- **Gradle 9 Upgrade Guide:** Gradle API removals/deprecations, migration steps: https://docs.gradle.org/current/userguide/upgrading_major_version_9.html
- **Gradle 9.x Upgrade Notes:** latest 9.x deprecations/plugin compatibility considerations: https://docs.gradle.org/current/userguide/upgrading_version_9.html
- **Gradle Plugin Development:** task API/validation and Java plugin development: https://docs.gradle.org/current/userguide/javaGradle_plugin.html
- **Java 17 class-file major versions:** Java Virtual Machine Specification: https://docs.oracle.com/javase/specs/jvms/se17/html/jvms-4.html

**Conclusion:** To upgrade Gradle safely, **inventory the actual Wrapper**, **separate the Gradle Daemon JVM from Java compiler/test toolchains and bytecode targets**, **trace plugin IDs/versions across settings, catalogs, legacy classpaths, and included builds**, and **inventory Gradle build APIs and deprecation warnings across actually executed tasks**. Record requested/declared and observed/resolved separately, tie evidence to a compatibility matrix, preserve the baseline, and choose the upgrade target only after understanding every dependency and build-logic boundary.
