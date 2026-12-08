# Separating Environment Configuration and Avoiding Implicit Local Machine Dependencies in Gradle

## 1. Problem: Build Works on My Machine Yet Fails Elsewhere

A reliable Gradle build must explicitly state **which inputs it requires**, **where it reads them from**, and **how it behaves when they are missing**. "Works on my machine" failures usually stem from the opposite: build code accidentally relying on a default JDK, environment variables, hard-drive paths, repositories, caches, credentials, or files existing only on the author's laptop.

Example of implicit dependencies:

```groovy
// build.gradle — bad example, shown only to recognize anti-patterns
def localSdk = '/Users/alice/tools/custom-sdk'
def target = System.getenv('TARGET_ENV') ?: 'production'
def buildId = new Date().time

tasks.register('showConfig') {
    doLast {
        println "SDK: $localSdk; target=$target; buildId=$buildId"
    }
}
```

This script has three distinct problems:

1. `/Users/alice/...` is an absolute path specific to macOS and one user's account. Windows/Linux/CI will not have it.
2. `TARGET_ENV` is undocumented in the build contract; when missing it falls back to `production`, risking local runs targeting the wrong environment.
3. `new Date().time` is computed during configuration, changing every run, hurting reproducibility, and failing to represent a stable input.

**The fix is designing configuration boundaries**: stable values belong in the repository; per-run choices are passed explicitly via Gradle properties; infrastructure info/secrets are supplied through secure environments; paths point inside the project or are declared as inputs; Java/Gradle versions are pinned and verified. An environment variable is not inherently "bad", yet **implicit reads, dangerous defaults, or omitting input declarations** are the real problems.

## 2. Classifying Configuration Before Choosing Where to Store It

| Information Type | Examples | Appropriate Source | Commit to Git? |
| --- | --- | --- | --- |
| **Shared conventions** | Gradle Wrapper version, Java toolchain, task groups, artifact names, agreed build flags | `gradle/wrapper/gradle-wrapper.properties`, `build.gradle(.kts)`, `settings.gradle(.kts)`, root `gradle.properties` | Usually **yes**, after review |
| **Per-run choices** | `buildTarget=dev`, e2e test toggle, release tag, build feature flag | `-P...` / `--project-prop ...`, or project property supplied by CI | No need to commit per-run values |
| **Machine-specific settings** | Specific JDK path, proxy, repository account, daemon memory per device | `GRADLE_USER_HOME/gradle.properties`, environment variables, IDE/CI config | **Never** commit personal paths/accounts |
| **Secrets** | Registry tokens, signing key passwords, repo credentials | CI secret store, Gradle credentials API, protected user-home properties, or env vars | **Never** commit secrets |
| **Actual task inputs** | Schema files, environment tags, source files, toolchain | `@Input`, `@InputFile`, `@InputFiles`, `@OutputFile`, Gradle `Provider` | Commit **input declarations**, not necessarily env values |
| **Generated data** | JARs, reports, manifests, generated sources | `layout.buildDirectory` / output properties | Do not commit just to make builds run |
| **External dependencies** | Maven dependencies, Gradle plugins, private repo URLs | Repository config + versions/locks/verification per policy | Coordinates/locks can be committed; keep credentials out of Git |

Separate two decisions:

- **Values that vary across environments** are not automatically secrets. For instance, `buildTarget` can appear on command lines and logs; tokens must be protected.
- **Configuration sources** differ from **task inputs**. You can read `BUILD_ID` from the environment, yet for Gradle to detect value changes and rerun a task, you must wire it into a task property/input.

A good project maintains a concise **build contract**: required inputs, inputs with defaults, local/CI setup instructions, and verification steps. New contributors never have to copy secret setups from a colleague's laptop or edit build scripts just to get a build running.

## 3. Five Common Mechanisms and Their Roles

| Mechanism | Example Syntax | What It Is Used For |
| --- | --- | --- |
| Gradle project property | `-PbuildTarget=ci` | Explicitly denotes a **build-level** choice, readable via `providers.gradleProperty("buildTarget")` |
| Project property via JVM system property | `-Dorg.gradle.project.buildTarget=ci` | Alternative way to supply the same project property |
| `gradle.properties` | `buildTarget=local` or `org.gradle.caching=true` | Stores project properties or Gradle properties; may live at root, user home, or Gradle installation |
| Environment variable | `BUILD_ID=123`, `JAVA_HOME`, `ORG_GRADLE_PROJECT_buildTarget` | Supplies data from the shell, IDE, or CI |
| Java system property | `-Dexample.mode=debug` | Configures the Java process running Gradle; read in scripts via `providers.systemProperty("example.mode")` |

Distinguish two easily confused pairs:

- `-PbuildTarget=ci` creates a **project property** named `buildTarget`; `-DbuildTarget=ci` creates a **system property** named `buildTarget`. They are **not interchangeable**. To create a project property from `-D`, use the `org.gradle.project.` prefix.
- `org.gradle.caching=true` is a **Gradle property controlling the tool**; `buildTarget=local` is a **project property controlling project logic**. Never invent arbitrary `org.gradle.*` keys for business configuration.

### 3.1. Precedence Order of Project Properties

When multiple sources set a project property named `buildTarget`, precedence from **highest to lowest** is typically:

1. Command-line `-PbuildTarget=...`.
2. System property named `org.gradle.project.buildTarget` (e.g., `-Dorg.gradle.project.buildTarget=...`).
3. Key `buildTarget=...` in `gradle.properties`.
4. Environment variable `ORG_GRADLE_PROJECT_buildTarget=...`.

Within the `gradle.properties` group, Gradle prioritizes **`GRADLE_USER_HOME/gradle.properties` before the root project file, and then the `GRADLE_HOME` installation file**. Thus a value placed at root can be overridden by a developer's user-home configuration. Do not treat root `gradle.properties` as "immutable values"; for deterministic CI, supply intentional inputs and verify them at runtime.

Note: the list above describes **Gradle's project property loading**, not the precedence of a custom expression you write such as `providers.environmentVariable("A").orElse(providers.gradleProperty("B"))`. The order inside `orElse` determines that expression's value.

### 3.2. `gradle.properties` Is Not Like `local.properties`

Gradle **automatically reads** `gradle.properties` files in supported locations. In Gradle core, a file named `local.properties` **does not automatically become project properties** just because you created it; a plugin (such as Android) or custom build code must explicitly read it. If you want to support an optional local file, clearly design and document its path, schema, defaults, validation, Git ignore rule, and input declaration. Never treat an invisible file on the author's laptop as a shared team contract.

## 4. Designing Repository, User, and CI Configuration

Example Gradle project targeting Java 17 with a task generating a manifest from two harmless values:

```text
portable-build/
├── settings.gradle
├── build.gradle
├── gradle.properties
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

`settings.gradle`:

```groovy
rootProject.name = 'portable-build'
```

Root `gradle.properties` — **shared choices only, containing no paths or passwords**:

```properties
org.gradle.caching=true
```

The `gradle/wrapper` directory and the two Wrapper scripts are generated/committed per the repository's Gradle Wrapper workflow. If the repo already has a Wrapper, do not regenerate it unnecessarily. The Gradle distribution must be compatible with the active JDK; the `toolchain` configuration shown later specifies the JDK for Java code and does not fix an outdated Gradle runtime.

**Do not put lines like the following into root `gradle.properties` if they belong to a single machine:**

```properties
# Examples not to commit:
# org.gradle.java.home=C:/Users/alice/.jdks/temurin-17
# systemProp.http.proxyHost=proxy-internal-only
# repositoryPassword=my-real-token
```

Such values, when needed, belong in `GRADLE_USER_HOME/gradle.properties` on configured machines, environment variables, or a CI secret store. Onboarding docs should list **key names and purposes**, never secret values.

## 5. Runnable Example: Gradle Providers and Declaring Task Inputs/Outputs

Goal: generate `build/generated/environment.txt` with `target` read from a project property defaulting to `local`, and `buildId` read from the `BUILD_ID` environment variable defaulting to `none`. The file is generated inside the **project build directory**, not on a personal machine path.

Paste this exact content into **`build.gradle` (Groovy DSL)** of the `portable-build` example:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

abstract class WriteEnvironmentManifest extends DefaultTask {
    @Input
    abstract Property<String> getBuildTarget()

    @Input
    abstract Property<String> getBuildId()

    @OutputFile
    abstract RegularFileProperty getDestination()

    @TaskAction
    void writeManifest() {
        File output = destination.get().asFile
        output.parentFile.mkdirs()
        output.setText(
            "target=${buildTarget.get()}\nbuildId=${buildId.get()}\n",
            'UTF-8'
        )
    }
}

tasks.register('writeEnvironmentManifest', WriteEnvironmentManifest) {
    buildTarget.set(
        providers.gradleProperty('buildTarget').orElse('local')
    )
    buildId.set(
        providers.environmentVariable('BUILD_ID').orElse('none')
    )
    destination.set(
        layout.buildDirectory.file('generated/environment.txt')
    )
}
```

**Part-by-part breakdown:**

- `WriteEnvironmentManifest` is a custom task type. `@Input` declares two Strings that affect output contents. `@OutputFile` declares the generated file.
- `providers.gradleProperty('buildTarget')` retrieves the value via the project property mechanism (including `-P`, `gradle.properties`, etc.). `orElse('local')` is an explicit default for **this demo**, not a rule for production deployments.
- `providers.environmentVariable('BUILD_ID')` reads only the single named variable; it does not scan the entire environment. `orElse('none')` avoids forcing developer laptops to set `BUILD_ID`.
- `destination.set(layout.buildDirectory.file(...))` lets Gradle manage outputs under the build directory, staying portable across OSes and adapting if `layout.buildDirectory` changes.
- Inside `@TaskAction`, the task reads only **its own** properties; it does not read `project`, `System.getenv`, or external configuration state at execution time.
- Output content is determined by declared inputs, so Gradle can perform up-to-date and build cache checks with proper metadata. `@OutputFile` alone does not automatically guarantee a task is cache-safe if the task has hidden side effects or undeclared inputs; this example intentionally writes only a single simple file.

### 5.1. Running on Linux/macOS with Defaults

```bash
./gradlew -q writeEnvironmentManifest
cat build/generated/environment.txt
```

Assuming **`buildTarget` is not set in user-home properties or overrides, and `BUILD_ID` does not exist**, the file contents are **exactly**:

```text
target=local
buildId=none
```

The task itself does not print those two lines to stdout: `cat` reads the file. If the task is already up-to-date, Gradle may skip executing the task action, while the file still holds the contents from the previous valid run.

### 5.2. Running with Explicit Values on Linux/macOS

```bash
BUILD_ID=ci-42 ./gradlew -q writeEnvironmentManifest -PbuildTarget=ci
cat build/generated/environment.txt
```

With the same demo build, the file is created/updated to:

```text
target=ci
buildId=ci-42
```

Because both inputs are declared, changing `-PbuildTarget` or `BUILD_ID` triggers Gradle to re-evaluate execution; there is no need to edit `build.gradle` to switch environments.

### 5.3. Running on Windows PowerShell

```powershell
$env:BUILD_ID = "ci-42"
.\gradlew.bat -q writeEnvironmentManifest -PbuildTarget=ci
Get-Content build\generated\environment.txt
```

The output file uses the exact same format and values `target=ci`, `buildId=ci-42`. In Command Prompt you can use `set BUILD_ID=ci-42` followed by `gradlew.bat ...`. Do not use Bash's `BUILD_ID=... command` syntax directly in PowerShell.

This example **contains no credentials**. If `BUILD_ID` were sensitive data in a real project, never write it to files/logs; design a dedicated secret-handling path.

### 5.4. When Must Required Configuration Be Enforced?

A `local` default suits demos or local testing tasks. For tasks that **deploy to production, sign releases, or publish artifacts**, defaulting silently to `production` when a property is missing is risky.

Example validating required input with a `Provider`:

```groovy
tasks.register('validateDeploymentTarget') {
    def target = providers.gradleProperty('deploymentTarget')
    doLast {
        if (!target.present) {
            throw new GradleException(
                'Missing -PdeploymentTarget; choose dev, staging, or production'
            )
        }
        def selected = target.get()
        if (!(selected in ['dev', 'staging', 'production'])) {
            throw new GradleException(
                "Invalid deploymentTarget: ${selected}"
            )
        }
        println "Selected deployment target: ${selected}"
    }
}
```

This is a **Groovy DSL snippet added to the demo file**; the task only validates and prints the environment name and **does not deploy**. In production plugins/tasks, move validation into a task type/Provider contract, wire `dependsOn` for tasks needing validation, and avoid capturing the `Project` object inside task actions. `production` should only be accepted when **explicitly chosen** by the caller; identical inputs must never be interpreted differently between a laptop and CI.

## 6. Avoiding Reliance on Undocumented Environment Variables

Environment variables are common in CI, yet relying on arbitrary shell state makes builds hard to reason about.

**Prone to drift:**

```groovy
// Anti-pattern: CI differs from local simply due to an implicit machine variable.
if (System.getenv('CI')) {
    tasks.named('test') {
        enabled = false
    }
}
```

This contains multiple design flaws: `test` may not exist if the Java plugin is not applied; `CI` might hold the string `"false"` yet Groovy treats it as truthy; silently disabling tests causes CI and developers to run different test suites. Gradle can track environment variable reads during configuration, yet that **does not replace an explicit behavioral contract**.

**Replace with caller-driven choices**, such as separate optional tasks or a clearly named project property:

```bash
./gradlew test
./gradlew test -PtestProfile=full
```

If `testProfile` genuinely needs to alter a task, plugin configuration should define allowed values and wire them into task inputs/filters. Never invent rules like "if `CI` is set, skip all tests". In CI, declare flags/variables visibly in the workflow so readers can see the exact test conditions.

Several variables have specific technical roles:

- `JAVA_HOME`: JDK location for tools/launchers per Gradle and shell mechanisms.
- `GRADLE_USER_HOME`: stores user-level config, daemon/caches, and Wrapper distributions.
- `ORG_GRADLE_PROJECT_key`: exposes `key` as a Gradle project property.
- `HTTP_PROXY`/`HTTPS_PROXY`: many tools read them, yet **do not assume Gradle/JVM repository clients interpret all proxy formats identically**; configure according to your actual JVM/Gradle/network setup.
- `BUILD_ID`, `DEPLOY_ENV`: have no built-in default semantics across Gradle builds. They take effect only if your build or plugins explicitly use them.

When using `providers.environmentVariable("MY_KEY")`, specify **one concrete key**; avoid scanning `System.getenv()` for prefixes unless needed, as that can turn the whole environment into configuration inputs and degrade cache hit rates.

## 7. Never Commit Developer Paths or Disk State

### 7.1. Use Gradle Layout APIs Instead of Absolute Paths

| Need | Recommended Approach | Error-Prone Approach |
| --- | --- | --- |
| Source config file | `layout.projectDirectory.file("config/schema.json")` | `/Users/alice/code/schema.json` |
| Output file path | `layout.buildDirectory.file("generated/info.txt")` | `C:\Users\Alice\Desktop\out.txt` |
| Output directory | `layout.buildDirectory.dir("reports/custom")` | `/tmp/my-report` when data must be managed cleanly |
| Current directory path | `layout.projectDirectory` or `rootProject.layout.projectDirectory` as appropriate | `new File(".")` assuming every command runs from the same working directory |
| Compiler JDK | `java.toolchain.languageVersion` | Hardcoding `/opt/jdk-17/bin/javac` |
| Task input file | `RegularFileProperty` / `ConfigurableFileCollection` + proper annotations | Task probing inside `~/Downloads` |

Paths using `/` in Gradle DSL are normally translated to the OS's filesystem representation. Using providers/file properties informs Gradle whether a file is an input or output and enables lazy calculation; **simply replacing an absolute path string with a relative path** is insufficient if the task still reads undeclared files.

Example of a repository-managed input file:

```groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.InputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

abstract class ShowSchemaName extends DefaultTask {
    @InputFile
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract RegularFileProperty getSchemaFile()

    @TaskAction
    void showName() {
        println "Schema file: ${schemaFile.get().asFile.name}"
    }
}

tasks.register('showSchemaName', ShowSchemaName) {
    schemaFile.set(layout.projectDirectory.file('config/schema.json'))
}
```

This is an **illustrative snippet**; running it requires `config/schema.json` at the project root. `@InputFile` declares a dependency on the file's contents; `@PathSensitive(PathSensitivity.RELATIVE)` tracks path identity relatively instead of baking a laptop's absolute path into the fingerprint. It does not mean Gradle will create a missing file automatically.

### 7.2. Do Not Abuse `user.home`, `GRADLE_USER_HOME`, or Temp Directories

`System.getProperty("user.home")` and `GRADLE_USER_HOME` have legitimate uses, yet they **vary across users and runners**, and may hold proxy credentials, caches, init scripts, and personal `gradle.properties`. Never bake these paths into reproducible build metadata.

If a real task needs a cache directory, use appropriate APIs/services and declare its behavior; if outputs belong in build artifacts, place them under `layout.buildDirectory`. Never make `~/Desktop` or `Downloads` the default output location for a CI pipeline.

### 7.3. Using `local.properties` If Genuinely Needed

An application may use a personal `local.properties`, provided you establish a **clear contract**:

1. `local.properties.example` contains safe sample keys with no secrets.
2. `local.properties` is ignored in Git.
3. The build reads the file via proper APIs, handles missing files, and validates types/ranges.
4. File/config inputs are declared so the configuration cache and up-to-date checks notice changes.
5. CI has a way to supply equivalent keys without manually creating undocumented files.

For one or two values, `-P...` and Gradle Providers are usually **simpler** than inventing a custom per-file parser. Do not force every module to maintain a `local.properties` just to toggle a target or version.

## 8. Pinning Gradle and Java Instead of "Whatever JDK Is on the Machine"

Two JVMs involved in a Java build can differ:

1. **JVM running Gradle / Gradle Daemon**: determines whether Gradle core and plugins can run.
2. **JDK toolchain for Java tasks**: used to compile, test, or run javadoc per configuration, keeping language/tool requirements uniform across machines.

### 8.1. Gradle Wrapper

The repository should commit `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and `gradle/wrapper/gradle-wrapper.properties`. Every developer and CI job invokes the **Wrapper**:

```bash
./gradlew --version
./gradlew build
```

On Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat build
```

Never rely on a globally pre-installed `gradle` binary on a personal machine. The Wrapper pins the **Gradle version**; it does not automatically pin the JDK or all dependencies.

### 8.2. Java Toolchain

In a project applying the Java plugin, `build.gradle` can declare:

```groovy
import org.gradle.jvm.toolchain.JavaLanguageVersion

plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

This is a **separate example file** for a Java project; do not paste it straight over the `WriteEnvironmentManifest` demo if you want to keep that demo as a file-generation-only task. A toolchain tells Gradle which JDK is needed to run Java tasks. It **cannot automatically install a JDK in every environment**: if a machine lacks the JDK, you must configure a supported toolchain resolver/download repository or pre-install the matching JDK on the runner. Toolchains and the JVM running Gradle follow different rules; verify Gradle Wrapper version compatibility.

When bytecode must target Java 17, `JavaCompile` can combine `options.release = 17` if appropriate for the project and toolchain; that constrains the target API/bytecode, rather than misusing `JAVA_HOME`.

### 8.3. Never Commit `org.gradle.java.home` Pointing to a Personal Machine

`org.gradle.java.home` can specify the JDK for the Gradle process. Yet committing `org.gradle.java.home=C:/Users/alice/...` into root `gradle.properties` breaks Linux/macOS builds or selects the wrong JVM. Machine-specific paths belong in local user home or CI environments. When onboarding developers, docs should state the required **JDK version**, never a teammate's specific drive path.

## 9. Repositories, Dependencies, and Network Are Also Part of the Environment

A build can pass on a laptop simply because local caches are warm or a Maven mirror is configured only on the author's machine. A freshly cloned CI runner with an empty cache will fail, even if the Gradle script contains zero absolute paths.

**The dependency contract should express:**

- Plugin repositories in `pluginManagement.repositories` inside settings.
- Project dependency repositories in `repositories` or `dependencyResolutionManagement.repositories` per policy.
- Clear artifact coordinates and versions; consider version catalogs, dependency locking, and dependency verification for strict reproducibility.
- Private repository URLs/hosts declared properly, with credentials supplied through secure environments.
- CI network access or access to provisioned mirrors/caches per organizational policy.

Example `settings.gradle` specifying where plugins and project dependencies resolve:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'portable-build'
```

This is an **alternative variant of the demo `settings.gradle`**, not a second settings file placed alongside the old one. In enterprise environments, add internal repositories/credentials per policy. `gradlePluginPortal()` resolves plugins, whereas `mavenCentral()` in `dependencyResolutionManagement` resolves project dependencies; do not confuse `buildscript.repositories`, plugin repositories, and project repositories.

**Avoid implicit assumptions** like "my machine already has dependencies in `~/.gradle/caches`, so CI can build offline". A first run on a clean machine may need to download the Gradle distribution, plugins, and Maven dependencies. Caches are an **optimization**, not the canonical source of artifacts.

## 10. Secrets: Separating Provisioning from Build Logic

Passwords/tokens are per-environment configuration with strict security constraints:

- Never commit `repositoryPassword`, API keys, SSH private keys, or keystore passwords to root `gradle.properties`, build scripts, or sample files.
- Never pass secrets via `-Ppassword=...` if commands can appear in shell history, process lists, or CI logs. That easily leaks values even though Gradle receives the project property.
- Prefer a CI secret store, controlled environment variables, or `GRADLE_USER_HOME/gradle.properties` with restrictive file permissions; configure credentials through the Gradle Credentials API when repositories/plugins support it.
- Never print all of `./gradlew properties` into public logs; that task can display project properties holding sensitive data.
- Never mark a secret as `@Input` just to "track changes" without protecting build caches/reports; never write it to output artifacts, `println`, test reports, or build scans.

Example syntax supplying a project property via CI environment variables:

```bash
export ORG_GRADLE_PROJECT_repoUser="user-from-ci"
# repoPassword is supplied by the secret store as ORG_GRADLE_PROJECT_repoPassword.
./gradlew help
```

This only illustrates **how to supply** them; `repoUser`/`repoPassword` themselves have no effect unless the build consumes them in credentials configuration. Never write real tokens into example scripts or environments. With the Gradle configuration cache, avoid reading secrets eagerly during configuration and follow your CI's cache/credentials retention policies.

## 11. Configuration Cache and Build Cache Cannot Fix Hidden Configuration

**Configuration cache** records configuration results and the task graph. **Build cache** reuses task outputs when input/implementation fingerprints match. Both speed up builds, yet **neither can guess inputs a task failed to declare**.

Two ways to read an environment variable:

```groovy
// Eager: reads immediately at configuration (Gradle can track as a configuration input).
def idAtConfiguration = System.getenv('BUILD_ID') ?: 'none'

// Lazy: Provider reads only when needed and can be wired to a task input.
def idProvider = providers.environmentVariable('BUILD_ID').orElse('none')
```

Modern Gradle tracks reads of `System.getenv("BUILD_ID")`/files during configuration, invalidating the cache entry when values change. Still, if a task omits input declarations and relies on mutable state, up-to-date checks and the build cache can produce stale results. **Wiring a Provider into `@Input`** like `WriteEnvironmentManifest` lets Gradle understand inputs at the task level.

Patterns to avoid during configuration:

- Scanning all keys in `System.getenv()`, then branching implicitly on host or username.
- Running `git rev-parse`, invoking `ProcessBuilder`, or calling `execute()` directly during configuration.
- Reading files outside the repository without documenting source, path, and missing-file behavior.
- Using current timestamps or random numbers to compute versions/build keys during configuration.
- Embedding personal machine absolute paths into inputs if Gradle needs portable caching across OSes/machines.

When genuinely needing to run an external tool during configuration, use Gradle's `providers.exec()`/`ValueSource` per configuration cache docs; whenever possible, move work into a task action with explicit inputs/outputs. If an artifact needs a Git commit hash, CI can pass the revision via a project property/provider, or build logic can use a `ValueSource` per Gradle rules—never force every developer machine to have `git` on `PATH`.

To test caching on the demo:

```bash
./gradlew writeEnvironmentManifest --configuration-cache
./gradlew writeEnvironmentManifest --configuration-cache
./gradlew writeEnvironmentManifest -PbuildTarget=ci --configuration-cache
```

The second run **can** reuse the configuration cache given the same tasks, matching configuration inputs, and compatible build/plugins. The third run changes project property `buildTarget`, so Gradle may need to invalidate configuration state or update the task input depending on timing/providers. Rely on Gradle logs to distinguish `Configuration cache entry reused`, `UP-TO-DATE`, and a build cache hit; these three outcomes do not mean the same thing. Changing `BUILD_ID` when wired via a Provider to a task input lets the task recognize the data change.

## 12. CI: Verifying Builds on Clean Machines and Multiple Operating Systems

Good CI explicitly declares **JDK version, Gradle entrypoint, environment variables/flags, and tasks to run**. Example GitHub Actions workflow for the demo repo:

```yaml
name: Verify portable Gradle configuration

on:
  push:
  pull_request:

jobs:
  verify:
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
    runs-on: ${{ matrix.os }}

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - uses: gradle/actions/setup-gradle@v4

      - name: Generate manifest (Linux/macOS)
        if: runner.os != 'Windows'
        env:
          BUILD_ID: ci-demo
        run: ./gradlew writeEnvironmentManifest -PbuildTarget=ci

      - name: Generate manifest (Windows)
        if: runner.os == 'Windows'
        shell: pwsh
        env:
          BUILD_ID: ci-demo
        run: .\gradlew.bat writeEnvironmentManifest -PbuildTarget=ci
```

This workflow runs the task **from `build.gradle` in Section 5**; it does not run release/deploy. Runners receive `BUILD_ID` explicitly and invoke the committed Wrapper. On Linux/macOS, `gradlew` needs the executable permission bit in Git; on Windows, `gradlew.bat` is used. The Gradle distribution, plugins, and JDK must be compatible with the runner and network environment.

Real Java tasks such as `test`/`build` exist only when plugins create them; add them to the workflow when verifying full Java projects. Multi-OS CI is especially effective at catching path separators, case-sensitive filenames, encodings, shell syntax, file permissions, and timezones.

**Never treat a passing CI run on a cached runner as sole proof.** When investigating machine dependencies, test on a clean runner or use `--refresh-dependencies` if checking dependency metadata, and confirm the build does not rely on secrets/registries accessible to only one employee. `--refresh-dependencies` does not mean "delete every cache and re-download every byte"; inspect logs to see what was actually resolved.

## 13. A Process for Standardizing Environment Config in an Existing Project

**Step 1 — Inventory implicit assumptions.** Search for signs: `C:\Users\...`, `/Users/...`, `/home/name/...`, `System.getenv`, `System.getProperty("user.home")`, `new File(".")`, `local.properties`, `System.currentTimeMillis`, `new Date()`, `git` or network calls during configuration, and repositories declared in personal init scripts.

**Step 2 — Classify inputs.** Which variables are shared settings, per-invocation choices, secrets, or file inputs/outputs? Do not dump everything into one committed `gradle.properties`.

**Step 3 — Define names, types, and defaults.** For example `buildTarget ∈ {local, ci}`; `local` may default to `local`, whereas deploy targets must be selected explicitly. For paths, document whether they may be absent, which root they are relative to, and whether directories should be created.

**Step 4 — Move data into Gradle Providers.** Use `providers.gradleProperty("...")`, `providers.environmentVariable("...")`, `providers.systemProperty("...")`, and `providers.fileContents(...)` as appropriate. Wire Providers into task properties/inputs; avoid calling `.get()` during configuration when unnecessary.

**Step 5 — Standardize the runtime.** Commit the Wrapper, configure Java toolchains, verify the JDK running Gradle, plugin repository policies, dependency versions/locks, and artifact verification.

**Step 6 — Write local + CI setup docs.** Document Bash/PowerShell commands, required keys, where secrets are provisioned, and how to test; allow developers to use user-home Gradle properties without requiring "copy config from machine A".

**Step 7 — Verify on a clean environment.** Freshly clone on another machine/runner, run `./gradlew --version`, `./gradlew help`, demo tasks, and project tests. Verify actual outputs rather than just exit code `0`.

**Step 8 — Verify caching and input changes.** Run twice with identical config, then change a single input; observe task rerun/up-to-date and configuration cache hit/miss. If changing a variable leaves a task `UP-TO-DATE` even though outputs should change, the task is missing an input declaration or has implicit logic dependencies.

## 14. Common Symptoms and Fixes

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Build passes only on one developer's laptop | Hardcoded user-home/disk paths; local files uncommitted or missing in CI | Use `layout.projectDirectory`/`layout.buildDirectory`, declare required files; document input provisioning |
| Fails on Windows, passes on Linux | Shell syntax, separators, permissions, path casing, or file encoding | Use the right Wrapper script, Gradle file APIs, CI matrix; avoid OS-specific shell commands in task actions |
| CI compiles with a different Java than local | Gradle runtime / JDK toolchain unpinned | Pin Wrapper and toolchains; configure Java version in CI; check compatibility |
| `JAVA_HOME` is right yet Java compiler differs | Task Java toolchain is resolved independently | Inspect `java.toolchain`, `javaToolchains` task, and compiler/test runtime |
| `-PbuildTarget=ci` has no effect | Script reads `System.getenv("TARGET_ENV")` instead of project property | Standardize on one source `providers.gradleProperty("buildTarget")` and test overrides |
| Root `gradle.properties` gets overridden | User-home `gradle.properties` or `-P` has higher precedence | Inspect property sources in use, clarify contract; CI passes explicit flags |
| Added `local.properties` yet Gradle ignores it | Gradle core does not auto-import that file | Add plugin/build logic to read it or switch to Gradle project properties |
| Task stays `UP-TO-DATE` despite env input change | Task reads variable/file implicitly instead of declaring `@Input`/`@InputFile` | Wire Provider into typed task property; audit inputs/outputs |
| Configuration cache misses every run | Configuration reads many env vars, spawns subprocesses, or uses volatile inputs | Use narrow Providers, move work into tasks; inspect Gradle CC report |
| Offline build succeeds only on one machine | Dependencies/plugins/JDK distribution cached locally, missing in CI | Declare repositories/network, locks/versions, mirror access; test on clean environment |
| Maven repo auth fails in CI | Credentials existed only on a laptop or were wrongly hardcoded | Move credentials to secret store/user-home; configure access via Gradle API |
| Generated file embeds personal paths/usernames | Task writes `user.home` or absolute paths into output contents | Separate runtime paths from artifact content; use relative paths and normalized inputs |
| Logs leak tokens | Dumping all project properties/env vars or passing tokens via CLI | Reduce logging, use secret manager, avoid CLI secrets and credential-bearing outputs |
| Tests depend on machine timezone/locale | Tests rely on host timezone/default charset/locale | Pin inputs in test tasks/apps, prefer injectable clocks/locales, test across OSes |

## 15. Acceptance Checklist for a Portable Gradle Build

1. **Everyone invokes the same Wrapper**: all four files committed in Git, Gradle version pinned and compatible with plugins/JDK.
2. **Required JDKs are documented**: Java toolchain for tasks and JVM running Gradle have clear requirements.
3. **Root build contains no personal paths or secrets**; user-home config is strictly per-machine.
4. **Every environment-driven project property has a name, type, source, default, or validation**; sensitive targets like production are never selected implicitly.
5. **CLI `-P` and `ORG_GRADLE_PROJECT_*` are used intentionally**; authors understand precedence and can trace where values originate.
6. **Task inputs/outputs are declared** via Gradle properties/Providers/annotations; tasks never silently read files, network, or env vars outside the contract.
7. **Input and output paths are portable**, living inside project/build layout or justified configured parameters.
8. **Plugin and artifact repositories are declared**, not relying on personal caches or private init scripts.
9. **Local and CI instructions are consistent**: execution commands, required variables, secrets, and test/build tasks; never requiring copying someone else's files.
10. **Verified on a clean environment and with changed inputs**: task outputs update properly, and up-to-date/configuration cache reflect real inputs.
11. **No secrets leak through logs/artifacts/shared caches**; storage/CI access is properly controlled.
12. **If multiple OSes are supported, CI tests at least the primary target OSes** and verifies line endings, filesystem casing, JDKs, and encoding.

## Official Documentation for Reference

- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): sources and precedence of `-P`, `-D`, `gradle.properties`, `ORG_GRADLE_PROJECT_*`, JVM, and environment variables.
- [Gradle — Providers and Properties](https://docs.gradle.org/current/userguide/properties_providers.html): lazy data passing and wiring configuration sources to tasks.
- [Gradle — Incremental Build and Task Inputs/Outputs](https://docs.gradle.org/current/userguide/incremental_build.html): declaring file/value inputs, outputs, and up-to-date checks.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): reading environment, files, subprocesses, and requirements for task actions.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration cache vs. build cache, inputs, and security.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): selecting Java toolchains separately from the JVM running Gradle.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): pinning the Gradle version and running consistently across operating systems.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): pinning dependency versions when reproducible builds are required.
