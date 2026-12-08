# Auditing Init Scripts, Gradle User Home, and Machine-Wide Configuration for Build Security

In Gradle, **code affecting a build does not live solely in the repository**. A user's `GRADLE_USER_HOME` directory can contain auto-executing init scripts, `gradle.properties` with higher precedence than project files, downloaded Gradle distributions, plugin/dependency caches, and daemon logs. Likewise, a Gradle installation can contain its own init scripts; an IDE or CI can pass `-I`, JVM flags, or environment variables. Consequently, two machines checking out the exact same commit with the same `build.gradle` can still resolve different dependencies or execute different tasks.

This Knowledge lesson, **"Auditing Init Scripts, Gradle User Home, and Machine-Wide Configuration"**, belongs to **Build Security** under **Build Tool Gradle**. Its goal is to understand and control **executable configurations outside Git**: locations, discovery order, blast radius, write permissions, risks of downloading/executing unintended code, secret exposure, and reproducing outcomes in a trusted environment.

You will learn how to audit `init.gradle(.kts)`, `init.d`, `-I`, Gradle distributions, `gradle.properties`, `GRADLE_OPTS`/`JAVA_HOME`, the Wrapper, repository mirrors, CI runners, and cache restores. The lab uses **Gradle Wrapper 8.10.2 + Java 17**, a **harmless init script**, an isolated test User Home, complete Groovy/Kotlin DSL files, `javac`/`java` commands, and deterministic stdout.

**Security thesis:** An init script is **executable build code running with the Gradle account's privileges**, not harmless metadata. Before running a suspicious build, prioritize **read-only** inventory commands; `./gradlew help` can still execute initialization/configuration code.

## 1. Sources of Executable Gradle Inputs

```mermaid
flowchart TD
    CI["Terminal / IDE / CI"] --> W["gradlew scripts and gradle-wrapper.jar"]
    W --> D["Gradle distribution"]
    H["GRADLE_USER_HOME: init scripts + properties"] --> I["Initialization phase"]
    DIST["GRADLE_HOME/init.d"] --> I
    CLI["CLI -I / --init-script"] --> I
    D --> I
    I --> S["settings.gradle(.kts)"]
    S --> P["Project scripts, buildSrc, included builds, plugins"]
    P --> T["Tasks: compilation, test, publish"]
    ENV["Environment, JVM and Gradle properties"] --> I
    ENV --> P
```

A build is subject to multiple trust boundaries:

- **Wrapper/bootstrap**: shell/batch scripts and the Wrapper JAR execute before Gradle actually starts.
- **Gradle distribution**: the binary/version downloaded by the Wrapper or provided by the installation.
- **Initialization**: scripts from CLI, User Home, and Gradle distribution.
- **Settings**: project graph, plugin/dependency repositories.
- **Project/plugins**: tasks, compiler flags, sources, publications.
- **Environment**: Gradle User Home, JVM, toolchains, OS/CI secrets, and proxies.

No single `build.gradle` file proves the entire chain is trustworthy. A clean `git status` only describes tracked/untracked workspace files in Git; it does not audit user-level scripts or CI images.

## 2. What Is an Init Script?

An init script is written in **Groovy** or **Kotlin DSL** and executes during the **initialization phase**, before project build scripts are evaluated. It can configure the Gradle invocation and register callbacks.

Common callbacks:

- `gradle.beforeSettings { ... }` — before settings are evaluated.
- `gradle.settingsEvaluated { ... }` — after settings complete.
- `gradle.projectsLoaded { ... }` — once `Project` instances exist.
- `gradle.beforeProject { ... }` or equivalent lifecycle API — as a project prepares to configure.

An init script can apply an **init plugin** targeting `Plugin<Gradle>`; that scope differs from `Plugin<Project>` and `Plugin<Settings>`. Per the Gradle docs, an init script **cannot directly assume the target build's `buildSrc` is already on its classpath**, because it runs very early.

Legitimate purposes: enterprise repository mirrors, proxy setup, per-machine JVM/SDK paths, CI telemetry, cache retention policies, loggers, or corporate tooling integrations.

Risks: downloading executable plugin classpaths, altering repository resolution, writing files outside build outputs, spawning processes, changing compiler/test settings, disabling quality checks, reading/logging credentials, or establishing persistence via `init.d`.

**Do not assume a corporate-managed init script is malicious.** What must be verified is its source, owner, version, permissions, dependencies, behavior, and rollback path. Conversely, never accept a file merely because its filename contains "security" or "company."

## 3. Init Script Sources and Discovery Order

Per the **Initialization Scripts and Init Plugins** documentation, sources are discovered in this order:

1. **CLI** `-I path/to/audit.init.gradle` or `--init-script path/to/audit.init.gradle.kts`. Multiple `-I` flags may be passed.
2. **Root of Gradle User Home**: `GRADLE_USER_HOME/init.gradle` or `init.gradle.kts`.
3. **User Home `init.d`**: `GRADLE_USER_HOME/init.d/*.init.gradle` and `*.init.gradle.kts`, sorted alphabetically within the directory.
4. **Gradle installation `init.d`**: `GRADLE_HOME/init.d/` with the corresponding naming rule, sorted alphabetically.

**All discovered scripts can run.** Using `-I` **does not exclude** User Home init scripts or distribution init scripts.

Example:

```text
~/.gradle/
├── init.gradle
└── init.d/
    ├── 10-company.init.gradle
    └── 20-audit.init.gradle.kts

<Gradle distribution>/init.d/
└── managed.init.gradle

CLI:
  ./gradlew -I local-audit.init.gradle help
```

Such an invocation can execute both the explicitly specified script and auto-discovered scripts. Placing `local-audit.init.gradle` at the repo root **does not run automatically** without `-I` or another mechanism applying it.

### Discovery Order Is Not Every Precedence Rule

Even if script A runs before script B, final outcomes also depend on lifecycle hooks, `Property.convention` vs. `Property.set`, plugin application, task configuration, and when values are finalized. Never infer a "last script wins everything" rule from discovery order.

### Init Scripts Can Act Before Project Settings

A script registering `beforeSettings` can act before settings contents; `settingsEvaluated` sees the root project name after the settings file runs. Hence a change in User Home can affect a build without touching `settings.gradle` in Git.

## 4. Gradle User Home vs. Gradle Home vs. Project Root

| Location | Role | What to Check |
| --- | --- | --- |
| `GRADLE_USER_HOME` | User-wide config, init scripts, shared caches, daemon logs, distributions, JDKs | ACL/owner, secrets, scripts outside Git |
| `GRADLE_HOME` | Gradle installation or distribution | `init.d`, version/binary provenance |
| `<project>/.gradle` | Project-specific cache/state | Configuration cache, task execution history |
| `<project>/build` | Output classes/JARs/reports | Not global init scripts |
| `gradle/wrapper` in Git | Wrapper source files | Wrapper JAR, distribution URL, and checksum |
| `GRADLE_USER_HOME/wrapper/dists` | Downloaded distributions | Typically populated via Wrapper bootstrap |

Gradle User Home layout:

```text
GRADLE_USER_HOME/
├── init.gradle
├── init.gradle.kts
├── init.d/
│   ├── 10-corporate.init.gradle
│   └── 20-tooling.init.gradle.kts
├── gradle.properties
├── caches/
│   ├── modules-2/
│   ├── build-cache-1/
│   ├── <gradle-version>/
│   └── transforms-*/
├── daemon/<version>/
├── wrapper/dists/
└── jdks/
```

Specific cache directories can vary by Gradle version. **Do not treat all of `~/.gradle` as a disposable cache to wipe.** It also holds executable scripts, user settings, potential credentials, and audit evidence.

`GRADLE_USER_HOME` defaults to `~/.gradle` (Linux/macOS) or `C:\Users\<user>\.gradle` (Windows), though it can be overridden via environment/CLI/integrations. `GRADLE_HOME` is not that path; it is the Gradle installation/distribution.

### Path CLI Options

```bash
./gradlew --gradle-user-home audit-home help
./gradlew -g audit-home help
./gradlew --project-dir demo/app help
./gradlew --project-cache-dir .gradle-custom help
```

These commands illustrate syntax only (paths must exist and be verified). `-g` selects User Home; `--project-dir` selects the starting project directory; `--project-cache-dir` selects the project-local cache dir. Do not misuse `--project-cache-dir` thinking it isolates global init scripts.

**Wrapper bootstrap note:** to isolate from the moment the Gradle Wrapper downloads the distribution, set the `GRADLE_USER_HOME` environment variable **before invoking `gradlew`**, rather than relying solely on `-g` handled by the Gradle runtime. Even then, changing User Home **does not sandbox** Gradle distribution-level init scripts or project scripts.

## 5. `gradle.properties`: Precedence and Off-Git Risks

Gradle reads configuration from several places:

- `GRADLE_USER_HOME/gradle.properties`.
- Root project `gradle.properties`.
- `GRADLE_HOME/gradle.properties`.
- CLI flags, JVM system properties, environment variables.

**Do not use one single precedence table for every property**: Gradle properties, project properties, system properties, and Java launcher options follow distinct mechanisms.

### For Gradle Properties

Properties such as `org.gradle.caching`, `org.gradle.jvmargs`, or `org.gradle.java.home` follow common precedence per docs:

1. Matching command line flag, e.g., `-Dorg.gradle.caching=true`.
2. User Home `gradle.properties`.
3. Root project `gradle.properties`.
4. Installation `gradle.properties`.

User-level values can override the project file even with no changes in Git.

### For Project Properties

For a test name `safeMarker`, precedence from highest to lowest is:

1. `-PsafeMarker=cli`.
2. `-Dorg.gradle.project.safeMarker=system`.
3. Environment `ORG_GRADLE_PROJECT_safeMarker`.
4. User Home `gradle.properties`.
5. Project/root `gradle.properties`.
6. Gradle installation `gradle.properties`.

This is **project property** precedence. Some dynamic lookups such as `Project.findProperty` also involve extra properties/extensions/tasks/parent `Project`s; use `providers.gradleProperty("safeMarker")` to avoid unintended mixing.

### System Properties and Daemon JVM

- `-Dhttp.proxyHost=...` or `systemProp.http.proxyHost=...` sets a system property.
- `org.gradle.jvmargs` adjusts daemon JVM arguments.
- `JAVA_HOME` typically determines the JVM launched by the wrapper/client.
- `org.gradle.java.home` can select a different JVM for the daemon.
- The Java toolchain for `JavaCompile` can differ from the daemon JVM.
- IDE/Tooling API integrations can supply custom JVMs.

In a multi-project build, `systemProp` placed in a subproject-level `gradle.properties` is not a build-wide configuration source like the root file. Audit where properties are actually read rather than just grepping names across the repository.

### Never Dump Secrets

User-level `gradle.properties` can hold credentials. **Never print the whole file**, and never send values to Build Scans, public CI logs, or issue trackers. Audit only key names/sources with redaction; use a secret manager and strict ACLs.

## 6. Environment and JVM Options to Inspect

| Input | Why It Matters |
| --- | --- |
| `GRADLE_USER_HOME` | Redirects global init scripts/properties/caches |
| `GRADLE_OPTS` | Gradle client JVM flags; can forward daemon options |
| `JAVA_OPTS` | Java launcher options |
| `JAVA_TOOL_OPTIONS`, `_JAVA_OPTIONS` | JVM-wide options |
| `JAVA_HOME` | Java used to start Gradle, unless overridden |
| `ORG_GRADLE_PROJECT_*` | Project properties via env; may carry secrets |
| CI runner variables | Can control paths, plugin behavior, or proxies |

Never run `env` or `Get-ChildItem Env:` printing values into shared logs to inspect. The inventory commands below **print variable names only**.

### Distinguishing Three Java/Gradle Versions

1. **Gradle distribution version**, typically pinned by the Wrapper.
2. **Gradle daemon JVM**, where Gradle executes build logic.
3. **Java toolchain compiler/launcher** for project Java code.

A Java 17 project may be built by a Gradle daemon running on another compatible JDK per policy. What matters is that the actual configuration is right and trusted; check `./gradlew --version`, `javaToolchains`, and the IDE Gradle JVM **only in a verified environment**.

## 7. Behaviors to Review in Init Scripts

| Indicator | Analysis |
| --- | --- |
| `initscript { repositories; dependencies }` | Where is executable classpath fetched from? Are versions/checksums verified? |
| `beforeSettings`, `settingsEvaluated`, `beforeProject` | Which parts of settings/projects do hooks affect? |
| `pluginManagement`/`repositories`/`mavenLocal()` | Does it alter dependency/plugin resolution sources? |
| Process/Exec/HTTP code | Does it run commands or send outbound data before task gates? |
| Filesystem writes | Does it modify sources, caches, `init.d`, or build outputs? |
| Gradle/system/environment properties | Does it read/log secrets or alter behavior? |
| Task mutation | Does it disable tests, alter Java flags, or change publish URLs? |
| Build Scan/telemetry | Are data collection and redaction approved? |
| Static mutable state | Could it cause cross-build/race behavior? |
| Init plugins | Are the implementation artifact and `Plugin<Gradle>` scope reviewed? |
| Permissions | Who can modify the script or its parent directory? |

A managed internal mirror is legitimate under change control. A harmless-looking filename that downloads plugins from an unfamiliar host requires investigation. **Do not rely solely on keyword searches**: code can call other libraries indirectly.

## 8. Read-Only Inventory on Linux/macOS

When an init script is suspected of tampering, **do not run Gradle to see what happens**. Filesystem inspection commands can run before Gradle executes any build code.

### Locating Home

```bash
printf 'Default User Home: %s\n' "$HOME/.gradle"
if test -n "$GRADLE_USER_HOME"; then
  printf 'GRADLE_USER_HOME env is set\n'
else
  printf 'GRADLE_USER_HOME env is not set\n'
fi
```

If the env var is set, verify the actual path through appropriate terminal/runner config. Also remember `-g`, `-Dgradle.user.home`, or IDE arguments can change User Home. Never assume the default path is always in use.

### Listing Init Files

After verifying the User Home path:

```bash
GUH="$HOME/.gradle"
# Replace GUH with the actual path if Gradle uses a custom User Home.
find "$GUH" -maxdepth 2 -type f \
  \( -name 'init.gradle' -o -name 'init.gradle.kts' \
  -o -name '*.init.gradle' -o -name '*.init.gradle.kts' \) \
  -print
```

`find` prints filenames only; it does not evaluate scripts. If the folder does not exist, an error or empty output does not prove "no init scripts exist" inside the Gradle installation.

Inspecting a file **confirmed to exist**:

```bash
sed -n '1,160p' "$GUH/init.d/10-corporate.init.gradle"
```

When scripts contain credentials, never put unredacted content into logs/chat. Never run `cat "$GUH/gradle.properties"` into a public build log.

### Permissions and Ownership

```bash
ls -ld "$GUH"
ls -ld "$GUH/init.d"
ls -l "$GUH/init.d"
```

Write permission on the **directory** matters as much as write permission on the file; depending on the OS, a user with directory write access can replace a file even if the file's permissions look tight.

### Inspecting Environment Variable Names Without Printing Values

```bash
printenv | cut -d= -f1 \
  | grep -E '^(GRADLE_|ORG_GRADLE_PROJECT_|JAVA_HOME$|JAVA_OPTS$|JAVA_TOOL_OPTIONS$|_JAVA_OPTIONS$)' \
  | sort
```

This inventories variable names only, avoiding token leaks in values.

## 9. Read-Only Inventory on PowerShell

```powershell
$guh = Join-Path $env:USERPROFILE '.gradle'
Write-Output ("Default User Home: " + $guh)
Write-Output ("Custom Home configured: " + [bool]$env:GRADLE_USER_HOME)

Get-ChildItem -LiteralPath $guh -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match '^init\.gradle(\.kts)?$' } |
    Select-Object -ExpandProperty FullName

$initD = Join-Path $guh 'init.d'
Get-ChildItem -LiteralPath $initD -File -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -match '\.init\.gradle(\.kts)?$' } |
    Select-Object -ExpandProperty FullName

Get-Acl -LiteralPath $guh | Format-List

Get-ChildItem Env: |
    Where-Object {
      $_.Name -match '^(GRADLE_|ORG_GRADLE_PROJECT_|JAVA_HOME$|JAVA_OPTS$|JAVA_TOOL_OPTIONS$|_JAVA_OPTIONS$)'
    } |
    Select-Object -ExpandProperty Name
```

These commands only list/read. If `GRADLE_USER_HOME` was overridden, update `$guh` to the verified path; if `init.d` does not exist yet, an empty list is normal. Also inspect the ACL of `$initD` and files, without modifying them immediately unless authorized by procedure.

### Do Not Miss Other Init Script Sources

Audit `GRADLE_HOME/init.d` of the distribution in use, explicit `-I` flags in CI YAML/shell/IDE, and Wrapper bootstrap. Scanning User Home alone **is not enough**.

## 10. Wrapper and the Build Supply Chain

Before trusting `./gradlew`, check:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
```

- `distributionUrl` points to an approved HTTPS release/mirror.
- Gradle version is pinned; no arbitrary URLs.
- `distributionSha256Sum` matches the **exact Gradle ZIP version** from an independent trusted checksum source.
- `gradle-wrapper.jar` matches the official Gradle Wrapper binary via independent SHA/checksum verification.
- Wrapper/CI command changes require code review.

**Caveat:** `distributionSha256Sum` is checked when the Wrapper downloads a new distribution; it does not re-verify cached distributions on every invocation. Wrapper JAR integrity is separate. Never insert a fake checksum just to populate `distributionSha256Sum`.

Dependency verification helps govern resolved external modules, yet **does not sandbox an init script that has already executed**. Init script classpaths can pull executable code from external repositories and must be reviewed separately.

## 11. CI Runners and Global Init Scripts: A Lesson on Persistence

If a CI runner reuses `GRADLE_USER_HOME`:

1. An untrusted job has write access to `init.d`.
2. A subsequent job runs Gradle against the same User Home.
3. The script from the earlier job can execute automatically inside the trusted job even though the new repository did not change.
4. Secrets of the trusted job are now at risk.

Controls:

- Choose an **isolated User Home per job/trust domain**.
- Never restore an entire `GRADLE_USER_HOME` from an untrusted cache; specifically exclude `init.d` and user-level `gradle.properties` holding secrets.
- Enterprise init scripts must be provisioned from trusted, versioned images/automation.
- Never issue release credentials to forked PRs; use read-only remote caches appropriately.
- Check CI cache ACLs and writable mounts; never share writable homes across isolated containers without safe mechanisms.
- Keep inventory/manifest/hash logs for approved global scripts.
- Use short-lived secrets; never write secrets into caches/build outputs.
- If compromise is suspected, quarantine the runner and rotate credentials per incident policy.

**`--no-daemon` does not disable init scripts. `--offline` does not sandbox JVM code. `clean` does not remove global init scripts.** Never use those three flags in place of CI isolation.

## 12. Java 17 Lab: Creating an Isolated Home and Observing Init Scripts

This is a **Gradle Wrapper 8.10.2 + Java 17** project with no external application library dependencies. Create only a **harmless** script inside the lab workspace; **never modify the real `~/.gradle/init.d`**.

### Structure

```text
init-audit-lab/
├── settings.gradle
├── build.gradle
├── gradle.properties
├── audit.init.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── src/main/java/demo/audit/Main.java
└── audit-home/
    ├── gradle.properties
    ├── init.d/
    └── ... caches created when running
```

`audit-home` is only for testing, so add `audit-home/` and `manual-classes/` to `.gitignore`. Wrapper files must be generated/committed genuinely using Gradle Wrapper; never create a fake JAR.

### `settings.gradle`

```groovy
rootProject.name = 'init-audit-lab'
```

### Root `gradle.properties`

```properties
safeMarker=project
```

This is a harmless project property to observe precedence. **Never use tokens/passwords** as a demo and print their values.

### `build.gradle` Groovy DSL

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

application {
    mainClass = 'demo.audit.Main'
}

def safeMarker = providers.gradleProperty('safeMarker')
    .orElse('unset')

tasks.register('showMarker') {
    group = 'verification'
    description = 'Print a non-secret property'
    inputs.property('safeMarker', safeMarker)
    doLast {
        println 'SAFE_MARKER=' + safeMarker.get()
    }
}
```

`showMarker` uses a Gradle Provider for a project property. The task does not read User Home files directly and contains no secrets. `application` provides the `run` task; `JavaCompile` uses UTF-8/`--release 17`.

### `src/main/java/demo/audit/Main.java`

```java
package demo.audit;

public final class Main {
    private Main() {
    }

    private record Message(String value) {
        String render() {
            return "Java 17 ready: " + value;
        }
    }

    public static void main(String[] args) {
        System.out.println(new Message("isolated Gradle").render());
        System.out.println("No external dependencies");
    }
}
```

The nested Java 17 `record` makes the program require Java 17+; using neither environment nor network keeps Java main stdout deterministic.

### `audit.init.gradle` Groovy DSL

```groovy
// Harmless audit script: prints markers only, does not mutate build model.
println 'INIT_AUDIT loaded'

gradle.settingsEvaluated { settings ->
    println 'INIT_AUDIT root=' + settings.rootProject.name
}
```

A file placed at the **project root** does not run automatically merely because it is named `audit.init.gradle`. Passing `-I` or copying it with the proper name into User Home `init.d` makes Gradle apply it per discovery rules.

### Generating the Wrapper

On a new project, using a machine with a trusted compatible Gradle installation:

```bash
gradle wrapper --gradle-version 8.10.2 --distribution-type bin
```

Commit all Wrapper files and verify the checksum/JAR. **Even the Wrapper generation command runs Gradle and can load existing global init scripts**, so perform bootstrapping only in a trusted environment.

### Linux/macOS — Setting Up the Test User Home

From lab root:

```bash
mkdir -p audit-home/init.d
printf 'safeMarker=user-home\n' > audit-home/gradle.properties
```

Set the env var **right before running the Wrapper**:

```bash
GRADLE_USER_HOME="$PWD/audit-home" ./gradlew -q showMarker
```

Stdout while `audit-home/init.d` is still empty:

```text
SAFE_MARKER=user-home
```

Root property `safeMarker=project` is overridden by user-level property `safeMarker=user-home` per Gradle property precedence.

### Linux/macOS — Explicit Init Script

```bash
GRADLE_USER_HOME="$PWD/audit-home" \
  ./gradlew -I audit.init.gradle -q showMarker
```

Stdout **printed by the init script and lab task**:

```text
INIT_AUDIT loaded
INIT_AUDIT root=init-audit-lab
SAFE_MARKER=user-home
```

There are two markers from the init script and one marker from the task. They are not default Gradle output.

### Linux/macOS — Automatic `init.d` Discovery

```bash
cp audit.init.gradle audit-home/init.d/10-audit.init.gradle
GRADLE_USER_HOME="$PWD/audit-home" ./gradlew -q showMarker
```

Stdout remains:

```text
INIT_AUDIT loaded
INIT_AUDIT root=init-audit-lab
SAFE_MARKER=user-home
```

This time **no `-I` was passed**, because the script is in the auto-discovery directory. **Do not also pass `-I audit.init.gradle`** while the auto-discovered copy remains unless you want duplicate markers.

### Overriding via Command-Line `-P`

```bash
GRADLE_USER_HOME="$PWD/audit-home" \
  ./gradlew -PsafeMarker=cli -q showMarker
```

Stdout while the auto script is still present:

```text
INIT_AUDIT loaded
INIT_AUDIT root=init-audit-lab
SAFE_MARKER=cli
```

`-P` overrides user/project properties. The init script does not modify the marker; it only logs the root name.

### Running the Java App via Gradle

```bash
GRADLE_USER_HOME="$PWD/audit-home" ./gradlew -q run
```

Stdout:

```text
INIT_AUDIT loaded
INIT_AUDIT root=init-audit-lab
Java 17 ready: isolated Gradle
No external dependencies
```

The first two lines come from the init script; the last two come from `Main.main`. Without an auto/explicit init script, only the two Java main lines appear.

### PowerShell Equivalent

```powershell
New-Item -ItemType Directory -Force -Path 'audit-home\init.d' | Out-Null
Set-Content -LiteralPath 'audit-home\gradle.properties' -Value 'safeMarker=user-home' -Encoding ASCII
$oldHome = $env:GRADLE_USER_HOME
$env:GRADLE_USER_HOME = (Resolve-Path './audit-home').Path

.\gradlew.bat -q showMarker
.\gradlew.bat -I audit.init.gradle -q showMarker
Copy-Item -LiteralPath 'audit.init.gradle' -Destination 'audit-home\init.d\10-audit.init.gradle'
.\gradlew.bat -q showMarker
.\gradlew.bat -PsafeMarker=cli -q showMarker
.\gradlew.bat -q run

if ($null -eq $oldHome) {
    Remove-Item Env:GRADLE_USER_HOME -ErrorAction SilentlyContinue
} else {
    $env:GRADLE_USER_HOME = $oldHome
}
```

These commands correspond step-for-step with Linux/macOS. Restore the environment variable afterward. Workspace `audit-home` is for testing, not your real User Home.

## 13. Running Java 17 Standalone with `javac`/`java`

To separate Java logic from Gradle initialization:

Linux/macOS:

```bash
mkdir -p manual-classes
javac --release 17 -encoding UTF-8 -d manual-classes src/main/java/demo/audit/Main.java
java -cp manual-classes demo.audit.Main
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path manual-classes | Out-Null
javac --release 17 -encoding UTF-8 -d manual-classes src/main/java/demo/audit/Main.java
java -cp manual-classes demo.audit.Main
```

**Exact** stdout:

```text
Java 17 ready: isolated Gradle
No external dependencies
```

`javac`/`java` do not read `build.gradle` or Gradle init scripts, so they print no `INIT_AUDIT`. Yet Java running standalone does not verify Gradle Wrapper/infrastructure safety.

## 14. Kotlin DSL Alternative

To use Kotlin DSL, keep the Java source and `gradle.properties`, replacing each Groovy script with its Kotlin equivalent.

`settings.gradle.kts`:

```kotlin
rootProject.name = "init-audit-lab"
```

`build.gradle.kts`:

```kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

application {
    mainClass.set("demo.audit.Main")
}

val safeMarker = providers.gradleProperty("safeMarker").orElse("unset")

tasks.register("showMarker") {
    group = "verification"
    description = "Print a non-secret property"
    inputs.property("safeMarker", safeMarker)
    doLast {
        println("SAFE_MARKER=" + safeMarker.get())
    }
}
```

`audit.init.gradle.kts`:

```kotlin
println("INIT_AUDIT loaded")

gradle.settingsEvaluated {
    println("INIT_AUDIT root=" + rootProject.name)
}
```

Run:

```bash
GRADLE_USER_HOME="$PWD/audit-home" ./gradlew -I audit.init.gradle.kts -q showMarker
```

For auto-discovery, copy **only the Kotlin script** to `audit-home/init.d/10-audit.init.gradle.kts`; do not keep both Groovy and Kotlin printing markers simultaneously when comparing stdout against one set. **Kotlin DSL is equally executable code and does not sandbox untrusted scripts.**

## 15. An Isolated User Home Does Not Mean a Sandboxed Machine

A separate test home helps verify:

- How user-level init/scripts/properties differ from project config.
- How an `init.d` script is auto-discovered by Gradle.
- Whether root `gradle.properties` is being overridden.
- Whether the build depends on another account's caches/distributions.

However, it **does not exclude**:

- Distribution `GRADLE_HOME/init.d`.
- Explicit `-I` passed by CLI/IDE/CI.
- Modified Gradle Wrapper script/JAR.
- Project settings/build scripts and plugins.
- OS/JVM/proxy/network configuration.
- Untrusted source code or external dependencies.

This is a **scoping test**, not a secure environment certificate. For untrusted code, use trusted containers/VMs/runners, network ACLs, and source review per security policy.

## 16. Flags That Are Not Sandboxing Tools

| Command | Actual Function | What It Does Not Do |
| --- | --- | --- |
| `./gradlew clean` | Deletes configured build outputs | Does not block init scripts |
| `--offline` | Avoids network access to resolve dependencies | Does not stop arbitrary code from opening networks/processes |
| `--no-daemon` | Changes Gradle daemon lifecycle | Does not skip initialization |
| `--no-build-cache` | Does not reuse task output cache | Does not verify script integrity |
| `--no-configuration-cache` | Does not reuse configuration cache | Still evaluates scripts |
| `-I audit.init.gradle` | Adds an explicit init script | Does not exclude auto scripts |
| `-g audit-home` | Selects runtime User Home | Does not skip distribution/init scripts |
| `--refresh-dependencies` | Checks for updated dependency metadata | Does not audit scripts |

Do not try to fix an init script incident merely by wiping the Gradle cache or running `clean`.

## 17. Where Should Policies Live for Easy Auditing?

| Need | Suitable Choice |
| --- | --- |
| Java toolchain, per-module quality gates | Versioned convention plugin in `build-logic` |
| Plugin/dependency repositories for a build | `settings.gradle(.kts)` or Settings plugin |
| Project graph, included builds | Settings in Git |
| Machine-specific proxy, SDK paths | Owner-scoped user-level config, no committed secrets |
| Corporate mirror across many repositories | Managed init script/init plugin with review/versioning/ACLs |
| CI build environment | Pinned runner image, Wrapper, and secrets policy |
| User Home cache retention | Approved User Home init script |
| Release signing/publishing | Trusted CI jobs, centrally managed registry credentials |

A project-level rule belonging to the source should be versioned alongside the source. Init scripts fit **environment policies** with clear governance, not a default hiding place for arbitrary build logic.

## 18. Diagnosing Real Incidents

| Symptom | Suspect Layer | Action |
| --- | --- | --- |
| Clean Git repo yet two machines resolve differently | User init, repositories, JVM, properties | Compare inventories/versions |
| `help` prints unfamiliar messages | Top-level init or build script | Read scripts before re-running |
| CI publishes to wrong repository | User/global properties, init hooks, env | Stop release and audit |
| `-I` still prints another marker | Additional auto init scripts exist | Check every discovery location |
| Editing root `gradle.properties` has no effect | User/CLI/env override | Check property precedence |
| Deleting `build/` leaves error intact | Global init/properties live outside `build/` | Stop futile `clean` runs |
| Java compiler differs in IDE | IDE Gradle JVM, daemon, toolchains | Check each Java layer |
| CI fails only on persistent runners | Shared User Home or cache state | Test in trusted isolated runner |
| Wrapper JAR checksum mismatch | Tampering/version mismatch | Stop execution; verify official source |
| Plugin repo unexpectedly changed | Init script or settings injection | Audit init classpath/repositories |
| TestKit passes while CI fails | TestKit isolated User Home | Compare CI global scripts |
| `--offline` still triggers side effects | Init/build code still executes | Never treat offline as a sandbox |

**A single indicator is not enough to conclude malicious activity.** It could be legitimate corporate config or a personal IDE setting. Establish origin, write permissions, approved policy, and concrete evidence.

## 19. Runbook When Discovering an Unfamiliar Init Script

Do not immediately:

- Run `./gradlew help` to observe its behavior.
- Download another script from the Internet to "fix the error."
- Log the entire environment, user `gradle.properties`, or secrets.
- Delete all of `~/.gradle`, destroying evidence.
- Grant extra CI permissions / disable security checks just to make the build pass.

Do:

1. Stop jobs on the suspect runner/account, especially jobs holding release credentials.
2. Inventory files, SHA-256 hashes, owners, timestamps, and permissions using read-only tools.
3. Determine whether the scripts came from IT administration, an IDE/tool installer, a CI image, or an unexplained change.
4. Review the init script classpath, plugin dependencies, and network/process/filesystem operations inside an isolated environment.
5. Compare against the organization's approved baseline; never rely solely on filename.
6. If secret exposure is possible, revoke/rotate per incident response.
7. Preserve evidence before removing/quarantining.
8. Rebuild on a trusted image/User Home/Wrapper and compare artifact hashes.
9. Check distribution `init.d`, explicit CLI `-I`, env/JVM, and CI cache restores for persistence.
10. Lock down write permissions and place init scripts under versioned review.

Never declare a host "clean" merely because the script was deleted: startup automation or another source may recreate it.

## 20. QA Checklist for Gradle Environments

- [ ] Identified the real Gradle User Home and installation directory.
- [ ] Inventoried `init.gradle(.kts)`, User Home `init.d`, and distribution `init.d`.
- [ ] Checked explicit `-I` flags in shell/IDE/CI.
- [ ] Checked owner/ACLs and write permissions on parent directories.
- [ ] Reviewed `initscript` classpaths, plugin deps, and repositories.
- [ ] Inspected user/root/installation `gradle.properties` with redaction.
- [ ] Checked `-P`, `-D`, `ORG_GRADLE_PROJECT_*`, and JVM env options.
- [ ] Verified Gradle Wrapper JAR/distribution SHA-256.
- [ ] Checked Java daemon JVM and Java toolchain separately.
- [ ] Checked proxies, mirrors, and dependency verification.
- [ ] CI uses separate homes across trust domains; never caches executable global config from untrusted jobs.
- [ ] Secrets do not leak into logs, task outputs, caches, or Build Scans.
- [ ] Trusted isolated reproduction environment and incident/rollback process ready.
- [ ] Enterprise scripts have owners, versions, reviews, and update policies.

## 21. Self-Check Exercises with Answers

**Q1.** Do init scripts run before `build.gradle`?

**Answer:** Yes, during initialization; they can register callbacks affecting settings/projects.

**Q2.** Does `-I` disable `GRADLE_USER_HOME/init.d`?

**Answer:** No. Gradle can execute all discovered scripts.

**Q3.** How does User Home differ from Gradle Home?

**Answer:** User Home holds account-wide global config/scripts/caches; Gradle Home is the distribution/installation.

**Q4.** Does `clean` delete init scripts?

**Answer:** No. It normally handles build outputs.

**Q5.** Why can root `gradle.properties` be overridden?

**Answer:** User-level properties or CLI/env sources have higher precedence depending on property type.

**Q6.** With root `safeMarker=project` and user `safeMarker=user-home`, what does the task print?

**Answer:** `SAFE_MARKER=user-home`.

**Q7.** After `-PsafeMarker=cli`, what does the task print?

**Answer:** `SAFE_MARKER=cli`.

**Q8.** What is the stdout of the explicit init script lab?

**Answer:**

```text
INIT_AUDIT loaded
INIT_AUDIT root=init-audit-lab
SAFE_MARKER=user-home
```

**Q9.** What does Java main print?

**Answer:**

```text
Java 17 ready: isolated Gradle
No external dependencies
```

**Q10.** Why do `javac`/`java` have no `INIT_AUDIT` markers?

**Answer:** They do not run Gradle initialization scripts.

**Q11.** Is `--offline` a security sandbox?

**Answer:** No; it primarily affects dependency resolution network access.

**Q12.** Does `--no-daemon` prevent init scripts?

**Answer:** No; it only changes daemon lifecycle.

**Q13.** Why not dump `gradle.properties` to CI logs?

**Answer:** The file can contain tokens, passwords, or proxy credentials.

**Q14.** Why must `gradle-wrapper.jar` be verified separately?

**Answer:** The distribution checksum does not verify the Wrapper JAR.

**Q15.** Does `distributionSha256Sum` re-verify the downloaded ZIP on every run?

**Answer:** No; the verification mechanism applies on fresh downloads.

**Q16.** Does TestKit always use CI's real User Home?

**Answer:** No; TestKit typically uses an isolated home.

**Q17.** Who should have write permissions to `init.d` on a shared CI runner?

**Answer:** Only trusted provisioning/administrators, never untrusted PR jobs.

**Q18.** Why not wipe all of `~/.gradle` when something looks suspicious?

**Answer:** Destroys credentials/config and especially evidence, without necessarily fixing the root cause.

**Q19.** Does a fresh User Home sandbox Gradle distribution-level init scripts?

**Answer:** No.

**Q20.** When is a convention plugin better than an init script?

**Answer:** When a policy belongs to a repository/module and should be versioned/reviewed with source.

**Q21.** What is the most important sign of a trustworthy script?

**Answer:** Managed ownership/provenance/version/review, permissions, and dependencies—not just the filename.

**Q22.** Why does a clean `git status` not confirm a safe environment?

**Answer:** Global init scripts, User Home, distribution, and environment live outside the Git checkout.

**Q23.** For an init script with `initscript { dependencies { classpath ... } }`, what must be done?

**Answer:** Review executable dependencies, repositories, versions, and integrity before running.

**Q24.** What to do upon finding an unapproved init script on CI?

**Answer:** Stop using it, preserve evidence, review/quarantine per policy, rotate secrets if leak risk exists, and rebuild on a trusted runner.

## 22. Official Gradle Documentation

- [Initialization Scripts and Init Plugins](https://docs.gradle.org/current/userguide/init_scripts.html): init script discovery, lifecycle callbacks, init plugin scope.
- [Gradle-managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html): User Home, caches, daemon, JDKs, Wrapper distributions.
- [Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): Gradle/project properties, JVM/env precedence.
- [Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `-I`, `-g`, `-P`, `-D`, and project/cache paths.
- [Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): initialization/settings/project hooks.
- [Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): Wrapper distribution checksum and JAR validation.
- [Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html): trust boundaries and reviewing untrusted builds.
- [Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): global init scripts and persistence risks.
- [Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): daemon JVM, Java home, logs.
- [Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): `JavaCompile`/compiler vs. daemon JVM.
- [Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): dependency integrity.
- [TestKit](https://docs.gradle.org/current/userguide/test_kit.html): plugin tests in an isolated Gradle User Home.

**Conclusion:** A Gradle build can be altered by **init scripts, user-level properties, Gradle installations, the Wrapper, JVM/environment settings, and CI runner state** residing outside Git. An init script can be auto-loaded for every build sharing the same User Home, so it must be governed like production code. Audit filenames, owners/ACLs, plugin classpaths, property sources, and Wrapper integrity **before running**; use an isolated User Home to scope investigations, without mistaking it for an absolute sandbox.
