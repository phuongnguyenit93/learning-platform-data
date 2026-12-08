# Verifying Reproducibility via Clean Environments and Independent Builds in Gradle

## 1. Why a single successful build does not prove reproducibility

A single passing `./gradlew build` on a developer's machine is insufficient to conclude a project builds reliably. That machine might contain previously downloaded dependencies, undeclared generated files, secrets inside `~/.gradle/gradle.properties`, a toolchain differing from CI, leftover task outputs, a special OS environment, or a remote Build Cache serving old artifacts.

A **reproducible build** means that from **the same source and the same determined set of inputs**, two builds in controlled environments produce **byte-identical** outputs—for instance, JAR files with matching SHA-256 hashes. Reproducibility should be distinguished from:

- **Successful build:** finishes without errors. Two successful builds can still yield JARs with different bytes.
- **Repeatable build:** re-running in the same environment gives predictable results, yet is not guaranteed to reproduce on another machine.
- **Clean build:** deletes build outputs and runs again. `clean` does not mean an independent environment.
- **Independent build:** checks out the same revision in a different workspace, minimizing reuse of state from the prior build.
- **Hermetic build:** all required inputs are declared/controlled, limiting reliance on state outside the sandbox. Gradle does not automatically make every plugin/task hermetic.
- **Dependency verification:** verifies checksums/signatures of downloaded dependencies; distinct from checking byte-for-byte outputs we build ourselves.

Examples of situations causing false conclusions:

1. Two `build` runs both report `UP-TO-DATE` because no tasks re-executed.
2. `clean build` produces identical JARs thanks to a remote cache, even though the local compiler actually has a bug/nondeterminism.
3. The first run uses `~/.gradle/caches` containing a JAR no longer served by repositories, while a second run on a fresh runner fails to download it.
4. With identical source, a task writes current time or a UUID into the manifest, giving each JAR a different hash.
5. JDK 17 on machine A and JDK 21 on machine B compile the same source yet emit different bytecode.

The goal is generating **verifiable evidence**, not merely seeing `BUILD SUCCESSFUL`.

## 2. Defining exactly what needs to reproduce

Never start with "everything must be identical" without defining the target artifact and comparison boundaries.

| Level | Verification question | Evidence |
| --- | --- | --- |
| **Dependency graph** | Same module versions/variants selected? | Lockfile, `dependencies`/`dependencyInsight` |
| **Input integrity** | Do downloaded JARs/plugins have trusted bytes? | Dependency Verification, trusted checksums/signatures |
| **Task execution** | Did tasks actually execute during the test? | Gradle task outcomes/logs; disable output cache and rerun when needed |
| **Artifact bytes** | Are two JARs/ZIPs/WARs byte-for-byte identical? | Direct binary comparison or SHA-256 |
| **Behavior** | Do programs/tests give the right results? | Unit tests, integration tests, exact stdout in demos |
| **Different environment** | Can an independent clone with a separate User Home build? | CI run logs and output hashes from two runs |
| **Release build** | Does the published artifact match the exact source/tag? | Hash comparison against release artifact stored by trusted pipeline |

In this lesson, the primary check is **two separate checkouts of the exact same commit, using two separate Gradle User Homes, without Build Cache, running the JAR-producing task and comparing byte-for-byte**.

If SHA-256 hashes match, that is strong evidence that **the two observed artifacts have identical bytes**. It does not by itself prove every machine/OS/JDK or all times are reproducible, nor does it prove source and dependencies are free of malware. The scope of the check must be recorded alongside the report.

## 3. Clean environments have multiple layers

A single `./gradlew clean` cleans only one slice of state. The layers are:

| Layer | Example state | How to clean/isolate? |
| --- | --- | --- |
| Project outputs | `build/`, compiled classes, generated resources | `clean` (when provided by plugins) and fresh checkout |
| Files generated outside standard outputs | Files plugins write into `src/`, project root, arbitrary temp dirs | Fix task; use a fresh workspace and check diffs |
| Gradle User Home | `~/.gradle/caches`, wrapper distributions, daemon metadata, `gradle.properties` | Use separate `GRADLE_USER_HOME` paths |
| Build Cache | Cached local/remote task outputs | `--no-build-cache` during measurement |
| Configuration Cache | `.gradle/configuration-cache` and reused configuration | `--no-configuration-cache`; fresh checkout |
| JDK/toolchain | Java compiler, JDK libraries, JVM | Use Java toolchain and control vendor/patch when needed |
| Dependency repositories | Dynamic versions, snapshots, mutable metadata | Dependency locking, verification, trusted mirrors |
| OS/filesystem | File modes, ordering, case-sensitivity, locale, timezone | Pinned container/runner images, normalized outputs |
| Git metadata | Commit/tag, dirty tree, submodules, Git LFS | Build from a verified commit SHA with full fetch |
| Environment/secrets | `HOME`, `TZ`, `LANG`, tokens, proxy/CI variables | Supply only truly needed inputs; avoid writing them into output |

**`GRADLE_USER_HOME` is not `project/.gradle`.** The default User Home is typically `~/.gradle` or the user profile on Windows. It contains caches, init scripts, Gradle properties, wrapper downloads, and possibly credentials. Using two checkouts sharing one User Home fails to isolate all Gradle state.

### 3.1. `clean`, `--rerun-tasks`, and `--no-build-cache` differ

- `clean` is a **task** (usually provided by base/Java plugins) clearing plugin-managed build outputs. It does not delete all of Gradle User Home or the dependency cache.
- `--rerun-tasks` tells Gradle to re-run selected tasks, bypassing normal up-to-date checks; it does not mean local/remote caches, undeclared sources, or non-Gradle state were wiped.
- `--no-build-cache` skips restoring task outputs from the Build Cache during the run. It **does not disable the dependency artifact cache**.
- `--no-configuration-cache` avoids reusing previously stored configuration state during measurement; useful to reduce hidden state, not a universal production requirement.
- `--offline` forbids Gradle from fetching new dependencies over the network and uses cached items; **not** an empty-environment check if the cache is empty.
- `--refresh-dependencies` rechecks dependency cache/metadata state per Gradle mechanics; **not** equivalent to wiping all caches and does not fix nondeterministic output.

Therefore, a clean-room test must **combine** independent checkouts + separate Gradle User Homes + disabled output caching + matching toolchain + artifact inspection, rather than relying on a single flag.

## 4. Locking down important input factors

For a meaningful comparison, both builds should share the same revision and the conditions that actually influence outputs:

1. **Git commit SHA:** do not rely on a branch name that could advance between runs. Record the exact commit.
2. **Wrapper version:** commit all required Wrapper files, with `distributionUrl` and a matching checksum.
3. **Plugin versions:** declare versions explicitly; manage plugin repositories under control.
4. **Dependency graph:** avoid uncontrolled dynamic/changing versions; use dependency locking for configurations needing stability.
5. **Dependency bytes:** use Dependency Verification for trusted artifacts/plugins.
6. **JDK/toolchain:** specify the Java major version; if byte-for-byte parity across machines is needed, consider vendor, patch level, or a pinned container image.
7. **OS + locale/timezone + line endings:** establish a single baseline before attempting cross-platform parity.
8. **Gradle settings:** identical project properties actually affecting outputs; prevent hidden User Home overrides from altering behavior.
9. **Code generation inputs:** never read system time, randomness, network, or absolute paths unless explicitly modeled.
10. **Artifact output path/name:** compare the exact JAR produced by the same task, not accidentally comparing `sources`/`javadoc`/`plain` or stale jars.

**Warning:** merely "pinning Java 17" may not guarantee byte-for-byte identity across every JDK 17: vendors and patch releases can differ in compiler/zip behavior. For release builds needing strict reproducibility, use a **container image digest** or a managed toolchain installation and record the exact version/vendor/build.

## 5. Gradle Wrapper: ensuring the same build tool

Run using the project's Wrapper:

~~~bash
./gradlew --version
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat --version
~~~

Files that should be committed per project policy:

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

`gradle-wrapper.properties` holds `distributionUrl` pinning a specific Gradle distribution. The `distributionSha256Sum` property supports SHA-256 verification of the distribution **when the Wrapper downloads one not yet in cache**. Never insert a fabricated hash; obtain the official checksum, verify the trusted source, and put it in the file per Gradle docs.

**Wrapper checksum differs from dependency verification:** the Wrapper protects the Gradle distribution download; `gradle/verification-metadata.xml` checks artifacts/plugins fetched by Gradle dependency resolution within supported scope. Neither replaces the other.

If two builds use two different Wrapper versions, or one invokes a global `gradle build` of another version, the comparison is no longer a same-tool test.

## 6. Java Toolchain, encoding, locale, and bytecode

For JVM projects, Gradle lets you choose the toolchain for compiling/testing without relying entirely on the JDK running Gradle itself.

Example **Kotlin DSL**:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

`languageVersion` requests a JDK major version. If no matching toolchain exists and toolchain auto-provisioning is not configured, Gradle can fail rather than guessing.

For `JavaCompile`, you can standardize encoding and target API:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}
~~~

`options.release.set(17)` instructs the compiler to target Java 17 APIs/bytecode. It **does not** pin the JDK vendor and patch version. Two machines with `javac` from different vendors/patches can still emit different bytes in some cases.

Other environmental inputs prone to causing drift:

- `file.encoding` and source/resource encoding.
- `LANG`, `LC_ALL`, `TZ`, and default locale/timezone when generators format dates/numbers.
- Line endings CRLF/LF, permissions, and filesystem case-sensitivity.
- `JAVA_HOME`/Gradle Daemon JVM vs the Java toolchain actually compiling.
- Absolute workspace paths appearing in generated sources, debug info, manifests, or reports.
- Environment variables like build numbers, commit times, CI job IDs.
- Differences between plugins/JDKs provisioned from mirrors or the network.

**Proper design:** any task needing locale/timezone or environment inputs to produce output must declare and normalize them, or omit them from output entirely if byte-for-byte identity is the goal.

## 7. JAR/ZIP archives have their own nondeterminism sources

JARs and ZIPs contain not only file contents but also **metadata**. Two identical sets of compiled classes can still produce two different archives if:

- Entries are ordered using an unstable filesystem order.
- Each entry preserves the current timestamp.
- File/directory permissions differ between Linux and Windows.
- The manifest records build time, absolute path, process ID, or a random number.
- A custom packaging task adds files in random order.
- A plugin writes markers, generated properties, or signatures that vary per run.

**Important version note:** starting in **Gradle 9.0**, `AbstractArchiveTask` tasks (such as `Jar`, `Zip`) create reproducible archives by default: deterministic entry order and timestamps, normalized permissions. On **Gradle before 9**, explicitly declare the key options per your version's documentation. You can also set them explicitly on newer versions to keep policy clear:

~~~kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

Do not accidentally **invert** the policy with:

~~~kotlin
// Strictly illustrating configuration NOT to use for reproducibility.
tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = true
    isReproducibleFileOrder = false
}
~~~

`isPreserveFileTimestamps = true` preserves source timestamps, causing hashes to differ across re-copies/fresh checkouts. `isReproducibleFileOrder = false` can leak filesystem ordering into the archive. In Gradle 9+, there are also file/directory permission policies and `useFileSystemPermissions()`; enabling filesystem permission preservation can again make archive bytes depend on OS/filesystem. When customized timestamps are genuinely needed, modern Gradle also provides `reproducibleFileTimestamp`, which can be linked with `SOURCE_DATE_EPOCH` under an appropriate contract.

These flags **do not fix** varying source bytes, generated code, compiler output, or plugins writing varying data into the manifest. Check **both contents and archive metadata** whenever hashes still diverge.

## 8. Complete demo: Java 17 JAR reproducible across two checkouts

This example uses no libraries outside the JDK and fetches no third-party plugins. It isolates **build** reproducibility from Maven dependency version selection.

### 8.1. Project structure

~~~text
repro-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/main/java/demo/Main.java
~~~

Assume the project already has a **valid Gradle Wrapper**, a Git repository, and a JDK 17 compatible with the Gradle version. Do not create an empty `gradlew` script; use a Gradle-generated Wrapper and commit it.

**`settings.gradle.kts`:**

~~~kotlin
rootProject.name = "repro-demo"
~~~

**`build.gradle.kts`:**

~~~kotlin
import org.gradle.api.tasks.bundling.AbstractArchiveTask
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    java
}

group = "example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

tasks.withType<AbstractArchiveTask>().configureEach {
    isPreserveFileTimestamps = false
    isReproducibleFileOrder = true
}
~~~

**`src/main/java/demo/Main.java`:**

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Deterministic build");
    }
}
~~~

These files suffice for the Java plugin to create the `jar` task; the `application` plugin is unnecessary. Because the Java code uses only JDK APIs, the demo needs no Maven repository for application dependencies (though the **Wrapper distribution** must still be present or fetchable from a valid source).

### 8.2. Running once and inspecting the artifact

Linux/macOS:

~~~bash
./gradlew clean jar --no-build-cache --no-configuration-cache --rerun-tasks
java -cp build/libs/repro-demo-1.0.0.jar demo.Main
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat clean jar --no-build-cache --no-configuration-cache --rerun-tasks
java -cp build/libs/repro-demo-1.0.0.jar demo.Main
~~~

**Stdout line printed by the Java program:**

~~~text
Deterministic build
~~~

`jar` outputs the file normally at `build/libs/repro-demo-1.0.0.jar` when keeping default build directory/archive naming. The Gradle console may print varying task names, warnings, or statuses; do not treat the whole log as fixed output. `java -cp ... demo.Main` shows the JAR runs, yet proving reproducibility still requires **comparing bytes against an independent build**.

### 8.3. Why is this code likely reproducible?

- Does not use current time, UUIDs, or files from the user's home directory.
- Project name and version are stable.
- Java toolchain requires JDK 17.
- Encoding and `--release 17` are configured explicitly.
- JAR entries are deterministically ordered and source timestamps stripped.
- Code and resources do not depend on network or username.
- No external dependencies requiring dynamic version selection.

This is a **good starting point**, without guaranteeing every OS/JDK vendor/Gradle plugin produces identical bytes. Testing two checkouts and controlling toolchains remain essential.

## 9. Independent experiment on Linux/macOS: two clones and two Gradle User Homes

To run the demo, you must **commit the source/Wrapper files first**. With uncommitted source changes, the two clones will lack those edits. The commands below use the current repository and `HEAD` commit, creating two checkouts in two fresh directories, each using a **separate Gradle User Home**.

Run from inside the committed repository:

~~~bash
set -euo pipefail

ROOT="$(git rev-parse --show-toplevel)"
REVISION="$(git -C "$ROOT" rev-parse HEAD)"
BASE="$(mktemp -d)"

echo "Testing commit: $REVISION"
echo "Independent workspace: $BASE"

git clone --no-local "$ROOT" "$BASE/run-a"
git clone --no-local "$ROOT" "$BASE/run-b"

git -C "$BASE/run-a" checkout --detach "$REVISION"
git -C "$BASE/run-b" checkout --detach "$REVISION"

(
    cd "$BASE/run-a"
    GRADLE_USER_HOME="$BASE/gradle-home-a" \
        ./gradlew clean jar --no-build-cache --no-configuration-cache --rerun-tasks
)

(
    cd "$BASE/run-b"
    GRADLE_USER_HOME="$BASE/gradle-home-b" \
        ./gradlew clean jar --no-build-cache --no-configuration-cache --rerun-tasks
)

ARTIFACT_A="$BASE/run-a/build/libs/repro-demo-1.0.0.jar"
ARTIFACT_B="$BASE/run-b/build/libs/repro-demo-1.0.0.jar"

sha256sum "$ARTIFACT_A" "$ARTIFACT_B"

if cmp -s "$ARTIFACT_A" "$ARTIFACT_B"; then
    echo "MATCH"
else
    echo "MISMATCH"
    exit 1
fi
~~~

**This is a runnable bash script** on systems with `git`, `mktemp`, `sha256sum`, `cmp`, a JDK, and a valid Wrapper. On macOS, `sha256sum` might not be pre-installed; `shasum -a 256` or `openssl dgst -sha256` can be used depending on available tools.

If the artifacts are byte-for-byte identical, the line **printed by the final check branch** is:

~~~text
MATCH
~~~

Before it, there will be Git/Gradle logs and two unpredictable hash lines; do not assume the entire stdout follows a fixed format. If bytes differ, the script prints `MISMATCH` and exits with code 1. **Never claim it will always MATCH on arbitrary machines**: JDK vendor/patch, file modes, plugins, repo policies, or other inputs can intervene.

### 9.1. Why are two separate paths needed?

The paths `run-a` and `run-b` differ. If the build embeds an absolute workspace path inside the JAR, this check readily surfaces the discrepancy. Using the same checkout and merely running `clean jar` twice **misses path-dependent issues and hidden state**.

### 9.2. Why are two `GRADLE_USER_HOME`s needed?

Each run uses an initially empty `gradle-home-a`/`gradle-home-b` directory. That prevents one run from accidentally benefiting from the other's dependency cache, init scripts, user-level properties, or Wrapper distribution state. It also means both runs may need to **download the Gradle distribution separately**; the test requires a valid network/mirror.

**Do not copy personal `~/.gradle/gradle.properties` or credentials into the fresh User Homes.** If a real build needs private repositories, CI must inject approved secrets through an isolated mechanism without logging passwords or writing them into the repo.

### 9.3. A "clone" might not include every input

If a project uses Git submodules, Git LFS, uncommitted generated code, container images, a local Maven repository, or external services, two clones may not yet be equivalent. Use the organization's full checkout mechanism (submodules/LFS) and pin versions of non-Git inputs. Never dump binaries/secrets into source merely for clone convenience.

### 9.4. Why not test `--offline` on the initial run?

Each fresh User Home starts with empty dependency/distribution caches. `--offline` will fail immediately when the Gradle distribution or dependencies are missing; that failure does not mean the build is non-reproducible, only that the cache is unpopulated. Clean-source tests need network access to **trusted mirrors** or pre-provisioned verified artifacts under full control.

## 10. Equivalent experiment on Windows PowerShell

With the demo project committed, here is a PowerShell 5+ script to clone twice into a temp directory, use two Gradle User Homes, and compare hashes.

~~~powershell
$root = (git rev-parse --show-toplevel).Trim()
$revision = (git -C $root rev-parse HEAD).Trim()
$base = Join-Path $env:TEMP ("gradle-repro-" + [guid]::NewGuid().ToString("N"))

New-Item -ItemType Directory -Path $base -Force | Out-Null

$a = Join-Path $base "run-a"
$b = Join-Path $base "run-b"
$homeA = Join-Path $base "gradle-home-a"
$homeB = Join-Path $base "gradle-home-b"

git clone --no-local $root $a
git clone --no-local $root $b
git -C $a checkout --detach $revision
git -C $b checkout --detach $revision

Push-Location $a
try {
    $env:GRADLE_USER_HOME = $homeA
    & .\gradlew.bat clean jar --no-build-cache --no-configuration-cache --rerun-tasks
    if ($LASTEXITCODE -ne 0) { throw "Build A failed" }
}
finally {
    Pop-Location
}

Push-Location $b
try {
    $env:GRADLE_USER_HOME = $homeB
    & .\gradlew.bat clean jar --no-build-cache --no-configuration-cache --rerun-tasks
    if ($LASTEXITCODE -ne 0) { throw "Build B failed" }
}
finally {
    Pop-Location
}

$jarA = Join-Path $a "build/libs/repro-demo-1.0.0.jar"
$jarB = Join-Path $b "build/libs/repro-demo-1.0.0.jar"

$hashA = (Get-FileHash -Algorithm SHA256 $jarA).Hash
$hashB = (Get-FileHash -Algorithm SHA256 $jarB).Hash

if ($hashA -eq $hashB) {
    Write-Output "MATCH"
}
else {
    Write-Output "MISMATCH"
    throw "JAR SHA-256 differs"
}
~~~

If both files have matching hashes, the final check prints `MATCH`. PowerShell may also display Git and Gradle logs. `Get-FileHash` is the built-in tool for comparing SHA-256 on Windows; the script assumes no specific hash value.

**Limitation of the illustrative script:** when run in a shell handling secrets or other tasks, `$env:GRADLE_USER_HOME` retains run B's value after the script finishes. In real pipelines, run each build in a separate process/job or restore the original environment variable inside `finally`. Do not run test-build scripts inside repositories containing local secrets without controlling how CI/user homes are provisioned.

## 11. Comparing SHA-256 and byte-by-byte inspection

**Primary goal:** given the same input baseline, JAR files from both build runs must have identical bytes.

### 11.1. What is SHA-256 used for?

SHA-256 turns input bytes into a 256-bit fingerprint. If two JARs share the same SHA-256, that is strong practical evidence their bytes match; different hashes guarantee different bytes.

Linux/macOS (with appropriate utilities):

~~~bash
sha256sum path/to/run-a.jar path/to/run-b.jar
~~~

macOS can use:

~~~bash
shasum -a 256 path/to/run-a.jar path/to/run-b.jar
~~~

Windows:

~~~powershell
Get-FileHash -Algorithm SHA256 path\to\run-a.jar
Get-FileHash -Algorithm SHA256 path\to\run-b.jar
~~~

A **direct binary comparison** like `cmp -s` on Unix returns equal/different without relying on hash collision probabilities. In CI, both can be combined: hashes fit nicely in release reports, while binary comparisons verify directly.

### 11.2. When hashes differ, locate whether inside contents or metadata

Do not change everything at once. Investigate in order:

1. Confirm both artifacts came from the same commit and version.
2. Record SHA-256/size and exact path of each artifact.
3. List JAR/ZIP entries; compare names, counts, ordering, and sizes.
4. Compare entry **timestamps/permissions/manifest**.
5. Safely extract into two **separate** folders and compare file bytes.
6. If `.class` files differ, inspect `javac` vendor/version, compiler flags, generated sources, and inputs.
7. If only the manifest differs, look for build time, hostname, Git branch, CI build ID, random UUIDs.
8. If generated resources differ, check locale/timezone, file paths, environment, filesystem ordering.
9. Fix the **root cause** and re-run **two clean builds**; never post-process binaries after the build to force matching hashes while hiding source nondeterminism.

You can use the JDK's archive tool:

~~~bash
jar tf path/to/run-a.jar
jar tf path/to/run-b.jar
~~~

`jar tf` lists entry names without displaying full timestamps/permissions. Use an appropriate ZIP inspection tool when detailed metadata is needed. Never extract an untrusted archive using arbitrary code vulnerable to path traversal.

## 12. Dependency locking: pinning resolved versions

A build with external dependencies outside the JDK can produce different artifacts across two runs if versions in the graph change per repository metadata:

~~~kotlin
dependencies {
    implementation("org.example:library:1.+")
}
~~~

This is only an **illustrative snippet**, not asserting the module exists. The `1.+` selector can pick up a newly published release later. Similarly, changing modules/SNAPSHOTs can alter bytes while keeping the same version string.

**Dependency locking** records **resolved module versions** into a lockfile so future runs pick the same versions when using that lock state.

Example in a Java project's `build.gradle.kts`:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

After configuring locking, create/update state for resolvable `runtimeClasspath`:

~~~bash
./gradlew dependencies --configuration runtimeClasspath --write-locks
~~~

Modern Gradle typically saves to `gradle.lockfile`; commit lockfiles per repository policy, review diffs, and follow the lock-update workflow when upgrading versions.

**Two crucial limits:**

- Locking helps pin the **version graph**, yet does not guarantee **artifact bytes** if a repository allows changing contents at the same version or if source metadata is untrusted.
- `--write-locks` is a lock-state **update** operation. Never use it in a reproducibility test just to make the build "green" if the goal is proving the existing lockfile is respected. In CI verification, keep the committed lockfile and let Gradle catch incompatible graphs.

In a multi-project build, `dependencies --configuration runtimeClasspath` only checks the configuration of **the project where the command runs**. Locking all relevant configurations requires an intentional workflow per module/source set or corresponding tasks/reports.

## 13. Dependency Verification: anchoring trust in artifact bytes

The lockfile states **which version to select**; dependency verification states **whether downloaded bytes/signatures match trusted records**.

Gradle supports `gradle/verification-metadata.xml` with managed checksums/signatures. When trusted metadata specifies a SHA-256, Gradle can reject downloaded artifacts whose checksums mismatch.

This protects against unexpected artifact/plugin tampering and supply-chain risks. It **does not** replace unit tests or byte-by-byte comparisons between two build-produced JARs.

To bootstrap a metadata file, Gradle provides commands such as:

~~~bash
./gradlew --write-verification-metadata sha256 help
~~~

**Never run that command in an automated read-only verification pass.** It creates/updates verification metadata and trusts whatever bytes repositories serve at bootstrap time. Review hashes, download origins, signatures when present, and organizational policy **before committing or placing in CI**. Never auto-accept every new dependency just to silence Gradle mismatches.

Verification typically covers artifacts/plugins managed by the dependency resolution engine. It does not automatically check code downloaded via `curl`, files from secret stores, network data read in custom tasks, or artifacts built by the project itself. Those require separate trust/checking boundaries.

### 13.1. Wrapper checksum, verification metadata, and output hash are three distinct layers

| Layer | What does it protect? | Relevant artifact |
| --- | --- | --- |
| Wrapper checksum | Newly downloaded Gradle distribution | `gradle-wrapper.properties` / `distributionSha256Sum` |
| Dependency verification | External dependency/plugin metadata/artifacts | `gradle/verification-metadata.xml` |
| Build reproducibility comparison | Output generated by the project from source | SHA-256 or binary compare of `build/libs/*.jar` |

All three belong in a serious release pipeline, yet none replaces the others.

## 14. Build Cache: benefits and risks when measuring reproducibility

Gradle's Build Cache reuses task outputs when input fingerprints match. It is a great speedup tool, yet when testing reproducibility we must distinguish:

- **Cache output reuse:** receiving a pre-existing JAR/output from an earlier machine or build.
- **Fresh execution:** compiler/generator actually executing again and producing bytes.

Receiving identical outputs twice from the same cache only proves cache reuse, not that the compiler/generator produces identical outputs in two independent environments.

**Baseline tests should use `--no-build-cache`.** If suspecting a task was skipped due to incremental/up-to-date checks, use a clean checkout and/or `--rerun-tasks`. Once a passing baseline exists, you can run a **second test with Build Cache enabled** to verify cache correctness, without conflating that result with fresh-build reproducibility.

A custom task with missing input/output declarations can emit wrong results on a cache hit. Fix the task contract: `@Input`, `@InputFiles`, `@OutputFile`, and any environmental inputs actually affecting output. Never annotate a significant property with `@Internal` merely to get "clean" cache hits.

### 14.1. Configuration Cache differs from Build Cache

`--no-configuration-cache` avoids reusing previously recorded configuration state. However, a fresh checkout with fresh project state does not replace controlling Gradle User Home either. Configuration Cache affects configuration time, not a standard mechanism to "pin" dependency versions or guarantee artifact bytes.

## 15. Sources of nondeterminism in custom tasks and plugins

Hard bugs often hide inside build logic outside Java source:

| Source | Example causing differing outputs | Proper design |
| --- | --- | --- |
| Clock | `Instant.now()` written into manifest | Omit timestamp or use a pinned reproducible input |
| Random/UUID | New ID generated per build | Derive ID from stable input or controlled seed |
| Filesystem order | Iterating files in directory order | Sort by a stable key |
| Absolute path | Writing `projectDir.absolutePath` into generated file | Use normalized relative paths |
| Locale | Formatting dates/months with default locale | Pick a deterministic locale in the generator |
| Timezone | Using system default zone | Configure an explicit zone or omit time |
| JDK | Different `javac` vendor/patch | Pin toolchain/image when byte-level parity is needed |
| Resource encoding | Reading text files with default charset | Specify UTF-8 in compiler/generator |
| Network | Querying a continuously updated service | Snapshot trusted input, checksum/version it |
| Git | Branch name, dirty status, commit timestamp | Use immutable commit metadata intentionally |
| Concurrency | Race between tasks writing shared output | Separate ownership, declare dependencies and outputs |
| ZIP/JAR | Unnormalized timestamps, order, permissions | Use reproducible archive settings |
| OS filesystem | Path case, symlinks/modes differ | Normalize inputs; test cross-platform separately |
| Secrets | Putting username/token into manifest, reports | Never embed secrets into public artifacts |
| Generated docs | Tool emits "Generated at: now" | Omit clock or define deterministic source date |

**Anti-pattern** example (never include in configurations needing reproducible output):

~~~kotlin
import java.time.Instant
import org.gradle.api.tasks.bundling.Jar

tasks.named<Jar>("jar") {
    manifest {
        attributes(
            "Build-Time" to Instant.now().toString()
        )
    }
}
~~~

This calls `Instant.now()` while configuring the task, injecting a different value into the manifest across runs. Never "fix" it by disabling caches or deleting build directories; **remove time metadata** if unneeded, or use a value determined by a controlled source/supply chain such as a commit timestamp when policy requires it.

Even when two runs produce identical file contents, **entry order** or **permission bits** inside the archive can still cause different hashes.

### 15.1. Source date and build metadata

Some systems use `SOURCE_DATE_EPOCH` to provide a **deterministic source timestamp** instead of wall-clock time. Modern Gradle supports `reproducibleFileTimestamp` on archive tasks when meaningful timestamps are needed. However, not every plugin or Java tool reads this environment variable automatically, and archive formats have resolution/date-range limits. Only use it when you fully understand task/plugin behavior and ensure identical values in both runs.

## 16. What should a CI pipeline verify?

A strong verification pipeline can separate into two job types:

**Job A — standard quality build:** checks out commit, uses verified Wrapper, matching toolchain, resolves locked dependencies, runs tests, static checks, and builds the artifact. This job may use caching for speed per policy.

**Job B — reproducibility verification:** checks out **the same commit** into two independent workspaces with two fresh Gradle User Homes (or clean runners), disables Build Cache, builds the same task, compares hashes/artifacts, and publishes a non-sensitive report. Prefer running on the exact same container image digest or a defined JDK/OS baseline.

Diagram:

~~~text
Fixed commit SHA
      |
      +---- checkout A ------ fresh Gradle Home A
      |                            |
      |                       clean jar
      |                            |
      |                      artifact A
      |
      +---- checkout B ------ fresh Gradle Home B
                                   |
                               clean jar
                                   |
                             artifact B
                                   |
                        SHA-256 / binary compare
                                   |
                            MATCH or FAIL
~~~

Only when policy requires **cross-machine reproducibility** should Job B expand across different runners, OSes, or JDK vendors. Without bounding those factors, a mismatch cannot distinguish compiler differences, filesystem differences, or source nondeterminism.

### 16.1. CI must not accidentally share state

- Never share the same build directory or workspace cache between the two runs being compared.
- Never let two tasks write to the same output directory.
- Never upload an entire `GRADLE_USER_HOME` as an artifact: it may hold user properties, logs, init scripts, and credentials.
- If CI needs private repos, provide scoped secrets properly; never print passwords/tokens or embed them into JARs.
- Never allow build A to write files into workspace B.
- Never run `--write-locks` or auto-bootstrap verification metadata during verification phases, as they **modify the inputs** being checked.
- Record Gradle version, JDK vendor/version, image digest, commit SHA, and artifact hashes in the report.

### 16.2. Clearly separate what passed from what remains unproven

| Result | Can conclude | Cannot yet conclude |
| --- | --- | --- |
| Two fresh builds succeeded | Source has sufficient inputs to build in both tested environments | Output bytes are identical |
| Two JARs have matching SHA-256 | JAR bytes matched in those two runs | Artifact is malware-free or reproduces across all OSes |
| Build B fails for missing dependency | Environment B lacked artifacts/network permissions | Build logic is definitely nondeterministic |
| Hashes differ | Output bytes differ; requires investigation | Cause cannot be guessed from hash alone |
| Cache hit gives same output | Cache works for recorded inputs | Fresh compiler execution is always deterministic |
| Tests pass yet JARs differ | Tested behavior passed within test scope | Byte-for-byte reproducibility |

## 17. Investigation roadmap when hashes mismatch

An investigation should reproduce systematically rather than toggling Gradle flags at random.

1. **Verify Git inputs:** same `git rev-parse HEAD`? Any uncommitted/untracked files read by tasks?
2. **Verify tools:** `./gradlew --version` and actual Java toolchain compiler/launcher; any vendor/patch difference?
3. **Verify dependency graph:** lockfiles identical across both runs and un-updated? Any SNAPSHOT/dynamic versions?
4. **Verify artifacts:** comparing two corresponding files from the exact same task? Does archive renaming depend on CI build ID?
5. **Verify archive metadata:** entry order, timestamps, file permissions, manifest?
6. **Verify inner bytes:** generated sources/resources, class files, embedded config?
7. **Verify hidden state:** remote caches, temp directories, user-home properties, init scripts, local Maven repositories, secrets?
8. **Verify environment:** locale/timezone/line endings, filesystem case, network routes, JDK install?
9. **Fix one root cause**, re-run two fresh builds, record hashes/traces.
10. **Add a regression test** or CI reproduction step to prevent recurrence.

### 17.1. Examples of mismatch classification

| Observation | First hypothesis | How to check |
| --- | --- | --- |
| Class files match, JAR hash differs | ZIP timestamps/order/permissions/manifest | List archive metadata; inspect manifest |
| `.class` hashes differ | `javac`/toolchain/generated source | Check compiler vendor/version and bytecode diff |
| Only `build-info.properties` differs | Timestamp, hostname, CI ID | Read file/producer task |
| Output contains `/tmp/run-a` and `/tmp/run-b` | Absolute path leak | Find generator/plugin writing paths |
| Dependency graph differs | Incomplete lockfile, dynamic/changing modules | `dependencyInsight`/reports and locks |
| Only CI B fails download | Different repo auth/network or secret injection | Read resolution error; do not conflate with mismatched bytes |
| "Matches" only after enabling Build Cache | Likely reusing the same output cache | Re-run with `--no-build-cache` |
| Second build has extra file in archive | Copy/generate task did not clean its own output | Enforce output ownership and clean checkouts |
| Permission differences between Linux/Windows | Archive preserves filesystem permissions | Normalize permissions and test same-image baseline |
| Time differences alter metadata | `Instant.now()` or source timestamps | Remove clock/normalize archive entries |

**Never "fix" by copying A's JAR over to B and reporting MATCH.** That only tests copying, not that an independent build produces the same artifact.

## 18. Important limitations of the test

### 18.1. Two checkouts on the same machine are not two independent machines

Two clones and separate Gradle User Homes catch many state/path bugs, yet they still share a kernel, network path, and installed JDK. To evaluate reproducibility across truly independent environments, run on two pinned runners/VMs/containers with the same image and toolchain policy and compare artifacts.

### 18.2. "No network" differs from "sufficient dependencies"

A hermetic build normally wants to use only provisioned and verified inputs. Running `--offline` with a brand-new empty User Home normally fails; that only indicates artifacts were not provisioned. To test without network, **provision locked and verified dependencies** via a trusted mechanism beforehand; never hide it by copying a personal home folder containing credentials.

### 18.3. Different output paths are not always bugs

Some debug/test outputs legitimately contain paths, timestamps, or environment info and are not release artifacts. Define the **exact set of artifacts requiring byte-identity** and acceptance criteria. Do not sacrifice accuracy of logs/test reports just so every file in `build/` has identical hashes; however, if a release JAR embeds unstable paths/timestamps, that is a genuine reproducibility bug.

### 18.4. Byte-identical output does not verify provenance on its own

Two builds producing identical JARs while both consuming a malicious dependency will still share identical hashes. Separate supply-chain controls are needed: trusted sources, reviews, wrapper checksums, dependency verification, CI access controls, and artifact attestations/signing when policy demands.

## 19. Equivalent Groovy DSL for the baseline configuration

If a project uses `build.gradle` (Groovy DSL), essential settings can be written as:

~~~groovy
plugins {
    id 'java'
}

group = 'example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
~~~

This is a **standalone `build.gradle` file** equivalent to the demo's Kotlin DSL configuration given the Java plugin and corresponding default Gradle imports. Some DSL/API properties may differ on older Gradle Wrappers; consult docs for your running version. Do not mix Groovy syntax into `build.gradle.kts`.

## 20. Common misconceptions

**Misconception A — `clean build` is a clean-room build.** False: it neither creates an empty Gradle User Home, disables caches, pins the JDK, nor isolates processes/OS.

**Misconception B — `BUILD SUCCESSFUL` means reproducible.** False: that only reports the run succeeded; artifact bytes must be compared.

**Misconception C — Different hashes mean different Java source.** False: it can merely be ZIP timestamps, manifest entries, compilers, or filesystem metadata.

**Misconception D — Identical hashes prove the artifact is safe.** False: integrity/provenance require separate trust and verification.

**Misconception E — Dependency locking protects artifact bytes.** Insufficient: locking pins resolved versions, whereas verification checks artifact bytes.

**Misconception F — Java toolchain 17 pins the JDK patch.** No: it primarily selects major version and optionally vendor/implementation; specific patch/vendor must be managed further if critical.

**Misconception G — Gradle 9 has reproducible archives so every custom task is automatically deterministic.** False: it normalizes archive metadata by default, without eliminating nondeterminism in generated code/network inputs/custom plugins.

**Misconception H — `--offline` proves network independence is fixed.** False: it makes no fresh network requests, so it proves nothing about fresh resolution.

**Misconception I — `--refresh-dependencies` wipes all caches.** False: refreshing metadata/artifacts is not a full clean environment.

**Misconception J — Having a remote Build Cache eliminates needing fresh builds.** False: caching tests reuse, not whether independent compiler runs produce identical outputs.

## 21. Practice exercises with answers

**Question 1.** Two runs of `./gradlew build` both report `UP-TO-DATE`. Is there proof of byte-for-byte reproducibility?  
**Answer:** Not yet. Neither may have regenerated outputs. Fresh executions and artifact byte comparisons are required.

**Question 2.** Does `./gradlew clean` delete `~/.gradle/caches` and the user's `gradle.properties`?  
**Answer:** No. Use a new/isolated Gradle User Home if needed.

**Question 3.** Why record the commit SHA instead of only recording branch `main`?  
**Answer:** A branch can advance commits; only an immutable revision is a verifiable input.

**Question 4.** What can be concluded when two JARs share the same SHA-256?  
**Answer:** The two observed files have matching bytes with very high practical confidence; it does not by itself prove the build always reproduces or the artifact is trustworthy.

**Question 5.** What issue can `isPreserveFileTimestamps=true` cause?  
**Answer:** Preserves source timestamps in JAR/ZIP entries, making hashes differ across machines/checkouts.

**Question 6.** From which Gradle version are `AbstractArchiveTask` archives reproducible by default per current documentation?  
**Answer:** From Gradle 9.0.0; older builds need appropriate policy and explicit configuration.

**Question 7.** Does setting `java.toolchain.languageVersion=17` alone pin the exact compiler?  
**Answer:** No; vendor/patch and JDK distribution can still differ.

**Question 8.** How does a lockfile differ from Dependency Verification?  
**Answer:** Lockfiles manage resolved versions; verification metadata checks integrity of bytes/signatures from trusted sources.

**Question 9.** A project has a `1.+` dependency without locks. What is the risk?  
**Answer:** The resolved version can change with repository metadata, causing two builds from identical source to have different graphs/outputs.

**Question 10.** A fresh test with an empty User Home runs `--offline` and fails for a missing plugin. Does this prove the build is non-reproducible?  
**Answer:** Not yet; inputs were not provisioned, so an output comparison could not even take place.

**Question 11.** JAR hashes differ yet class files match. What should you inspect first?  
**Answer:** Entry ordering, timestamps, permissions, manifest, and resource files inside the archive.

**Question 12.** Why are two workspaces at different paths needed?  
**Answer:** To catch outputs accidentally depending on absolute paths or local state inside the workspace.

**Question 13.** Does `--no-build-cache` delete the dependency artifacts cache?  
**Answer:** No; a fresh User Home is needed to isolate dependency caches.

**Question 14.** Should the current build date be placed in the JAR manifest if aiming for bit-identical outputs?  
**Answer:** No, unless using a pinned stable timestamp under an appropriate reproducible-metadata policy.

**Question 15.** Build A and B both succeed yet have different SHA-256 hashes. What is the first remediation step?  
**Answer:** Investigate systematically across commit, Gradle/JDK, dependencies, archive metadata, generated files, and environment; never copy one artifact over the other.

**Question 16.** Why does a release pipeline still need tests when both JAR hashes match?  
**Answer:** Reproducibility addresses output uniformity, not whether program logic is correct.

**Question 17.** Which command directly compares bytes of two files on Unix?  
**Answer:** `cmp -s fileA fileB`; exit code 0 means identical bytes.

**Question 18.** A job needs a private Maven repository; should `~/.gradle/gradle.properties` containing a password be copied into both workspaces for reproducibility?  
**Answer:** No. Use a CI secret store, least privilege, and supply credentials only to trusted environments; never put them in source, reports, or artifacts.

## 22. Checklist before concluding "reproducible"

- [ ] Defined the exact output to compare (JAR/ZIP/WAR or specific release artifact)?
- [ ] Both runs use the **exact same Git commit** with full submodules/LFS checkout?
- [ ] Workspaces A and B are independent and contain no prior-run outputs?
- [ ] Separate `GRADLE_USER_HOME`s, free of out-of-contract personal init scripts/properties?
- [ ] Build Cache disabled during the fresh-execution check?
- [ ] Not relying on Configuration Cache/`UP-TO-DATE` to fake rebuilding?
- [ ] Gradle Wrapper version and distribution checksum confirmed?
- [ ] Gradle daemon JDK and compiler/toolchain clearly identified?
- [ ] Dependency versions/graphs locked in the right scope when external dependencies exist?
- [ ] Dependency artifacts/plugins verified via verification metadata/trusted sources?
- [ ] Locale/timezone/encoding/OS/image digest have a clear baseline?
- [ ] Archive metadata such as timestamps/order/permissions/manifest normalized?
- [ ] Generated code/resources do not depend on clock/random/path/user home outside contract?
- [ ] Tasks do not overwrite other tasks' outputs or read undeclared files?
- [ ] Recorded SHA-256, size, exact file path, and build/toolchain versions?
- [ ] Compared actual bytes/outputs rather than merely observing `BUILD SUCCESSFUL`?
- [ ] On mismatch, documented differing conditions and verified root cause?
- [ ] Did not upload credentials, full User Homes, or sensitive logs as evidence?
- [ ] Ran separate tests/verification, without equating reproducibility with security?
- [ ] If claiming cross-machine parity, tested on explicitly defined runners/OSes/JDKs?

## 23. Official documentation

- [Gradle — Working with Files: Reproducible archives](https://docs.gradle.org/current/userguide/working_with_files.html): archive order/timestamps/permissions and Gradle 9+ behavior.
- [Gradle — Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html): nondeterminism, artifact verification, and choices affecting supply-chain security.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): `distributionUrl`, `distributionSha256Sum`, and distribution management.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): pinning compilers/toolchains, vendors, and JVM selection.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): saving/respecting resolved versions to improve reproducibility.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checking integrity/checksums/signatures of dependency artifacts.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): reusing task outputs and caching limits.
- [Gradle — Gradle User Home](https://docs.gradle.org/current/userguide/gradle_directories.html): global configuration/caches/Wrapper distributions and User Home isolation.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): reused configuration state.
- [Reproducible Builds project](https://reproducible-builds.org/docs/): byte-for-byte reproducibility concepts and sources of nondeterminism.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): declaring task inputs/outputs and up-to-date checks.

**Conclusion:** verifying reproducibility is not just running `clean` or seeing `BUILD SUCCESSFUL`. Fix the commit and tools, isolate **two checkouts + two Gradle User Homes**, disable output caching during measurement, re-run the right tasks, **compare artifact bytes/hashes**, and trace differences layer by layer. Dependency locking keeps the graph stable, verification protects input bytes, while archive normalization and deterministic build logic produce truly reproducible outputs.
