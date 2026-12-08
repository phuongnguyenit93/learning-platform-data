# Fixed, Dynamic, Snapshot, and Changing Module Version Selection in Gradle

A dependency declared with `group:name:version` does not automatically guarantee "every build uses the exact same JAR". In Gradle, you must separate **how a version is selected** from **whether the contents of that version can change**. For instance, `3.14.0` is an explicitly written version, `3.+` is a dynamic selector, and `1.2-SNAPSHOT` is a coordinate that can be republished with new contents. Notably, an ordinary-looking `1.2.0` module can still be treated by Gradle as **changing** if you explicitly attach `changing = true`.

This lesson belongs to the **Dependency Declarations** group of **Build Tool Gradle**, helping you understand and decide:

1. When to use **fixed/static** versions.
2. When to use **dynamic** versions such as `1.+`, ranges `[1.0, 2.0)`, `latest.release`, and `latest.integration`.
3. How Maven **`-SNAPSHOT`** works and why the same coordinates can point to a newer build.
4. The concept of a **changing module**, even without a `-SNAPSHOT` suffix.
5. The two independent cache TTLs `cacheDynamicVersionsFor` and `cacheChangingModulesFor`, both defaulting to **24 hours**.
6. How to inspect the final selected version, refresh caches, manage lockfiles, and protect CI reproducibility.
7. A **working Gradle Wrapper + Java 17** example with a real library; examples using placeholder repositories are clearly marked *illustrative*, not directly runnable projects.

## 1. Two Separate Questions: Which Coordinates Are Chosen, and Are the Contents Immutable?

When declaring:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

we have:

- `org.apache.commons`: **group**.
- `commons-lang3`: **module/artifact**.
- `3.14.0`: **version selector**, here a fixed version string.
- `implementation`: the Java plugin's **dependency configuration** placing the library on compile/runtime classpaths per plugin semantics.

In Gradle, however, a **fixed version selector** is not always an absolute command meaning "must pick this exact version". If another request for the same module exists anywhere in the dependency graph, Gradle also applies **version conflict resolution**, constraints, platforms, dependency locking, and related rules. To enforce a specific version strictly, consider **rich version `strictly`** or lock state depending on your goal rather than looking solely at the `3.14.0` string.

On the other hand, even when resolution settles on **one specific coordinate** such as `com.example:internal-api:1.4.0-SNAPSHOT`, artifact contents can still change if the publisher pushes a new snapshot. That is a **changing module** issue, not a dynamic selector.

| Question | Examples | Primary Mechanism |
| --- | --- | --- |
| "Which version number is chosen?" | `3.14.0`, `3.+`, `[3.12,4.0)` | Version selector, graph conflict resolution, constraints, lockfile. |
| "Can the same coordinates receive new contents?" | `1.4-SNAPSHOT`, `changing = true` | Changing module, metadata/artifact caching, repository semantics. |
| "When does Gradle check the remote again?" | `cacheDynamicVersionsFor`, `cacheChangingModulesFor` | Dependency cache TTL, `--refresh-dependencies`, `--offline`. |
| "Will the next run use the exact same version as today?" | `dependencyLocking`, version constraints | Locks **version resolution** outcomes; does not freeze bytes of a changing artifact. |

**Key takeaway:** *dynamic* and *changing* are **two independent axes**. A dynamic selector can resolve to a release module with immutable contents; a fixed selector can still point to a changing module.

## 2. Four Common Selection Categories

| Kind | Example Syntax | Version Selection at Resolution | Can Contents Change Under Same Version? | Best Suited For |
| --- | --- | --- | --- | --- |
| **Fixed/static** | `org.slf4j:slf4j-api:2.0.16` | Selector states a specific version, though graph constraints/conflicts may apply | Normally **should not** be republished; Gradle does not enforce server policies | Production, releases, reproducible testing. |
| **Dynamic** | `org.slf4j:slf4j-api:2.0.+`, `[2.0,3.0)` | Gradle chooses a matching version available in repositories under resolution rules | Depends on selected module | Early integration, compatibility checks against newer releases. |
| **Maven SNAPSHOT** | `com.example:lib:1.3-SNAPSHOT` | Selector specifies explicit coordinates; repository may point to newer snapshot artifacts | **Yes**, by design for snapshots | Cross-team active development, pre-release testing. |
| **Explicitly marked changing module** | `implementation('com.example:lib:1.3.0') { changing = true }` | Version selector may be fixed; Gradle treats module contents as mutable | **Yes**, per consumer declaration | Interacting with systems republishing the same version, usually internal. |

A library versioned `1.3-SNAPSHOT` both carries a *specific version string* and is handled under the **changing** model per Maven convention. Thus "SNAPSHOT" is not a fifth selector kind completely opposite to "fixed".

Use these four categories to decide the behavior you want, rather than treating every version string as something to turn into `+` whenever you want newer builds.

## 3. Fixed/Static Versions: Safer, Yet Not an Absolute Lock

Standard declaration in **Groovy DSL**:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}
```

**Kotlin DSL**:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

Advantages:

- Readers know the **requested version** without querying a repository.
- Easy to review version upgrades; a diff shows an intentional dependency change.
- Avoids situations where `3.+` silently picks up a new version right after a cache TTL expires.
- Helpful for testing, vulnerability scanning, SBOMs, and supply-chain governance.

Avoid the false assumption: **"writing `3.14.0` guarantees the entire graph uses `3.14.0`."** Hypothetical example:

```text
app ───────► commons-lang3:3.14.0  (directly declared)
  └► lib-x ─► commons-lang3:3.15.0  (transitive)
```

Without a strict constraint, platform, or other rule, Gradle's default conflict resolution will typically select the **higher** version, `3.15.0`. A fixed version on a direct dependency is a **request** in the graph; it is not automatically the final outcome.

To verify in practice:

```bash
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

This command reveals the selected version and relevant reasons (depending on the graph). **Do not guess the final version solely from an `implementation` line.**

### 3.1. When You Truly Need One Exact Version: Rich Version `strictly`

Groovy example:

```groovy
dependencies {
    implementation('org.apache.commons:commons-lang3') {
        version {
            strictly '3.14.0'
        }
    }
}
```

Kotlin DSL:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3") {
        version {
            strictly("3.14.0")
        }
    }
}
```

`strictly` is a strong constraint: no other version is acceptable for that requirement; if the graph contains incompatible constraints, Gradle may **fail resolution** rather than silently picking a newer version. Use strict only when justified by compatibility or security and after understanding its impact on transitive dependencies.

**`strictly` does not stop a publisher from overwriting artifact bytes under the same coordinates.** It constrains *version* selection, not content immutability verification.

## 4. Dynamic Versions: Rule-Based Selection, Not "Always Latest at Every Moment"

Gradle supports version selectors that can match **multiple versions**, commonly:

```groovy
dependencies {
    // Each line is an independent example; do not declare multiple for the same module.
    implementation 'org.apache.commons:commons-lang3:3.+'
}
```

Kotlin:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.+")
}
```

`3.+` selects a version in the `3.x` line matching resolvable versions, repository metadata, and remaining constraints; it **does not guarantee** picking a newly published version at the exact moment of execution due to dependency caching.

### Common Dynamic Selectors to Recognize

| Selector | Meaning |
| --- | --- |
| `3.+` | Matches suitable versions beginning with the `3.` prefix. |
| `3.14.+` | Matches versions prefixed with `3.14.`, if the publisher actually publishes such versions. |
| `+` | Accepts any matching version; high risk of breaking changes. |
| `[3.12, 4.0)` | Range from `3.12` **inclusive** up to `4.0` **exclusive**. |
| `[3.12, 4.0]` | Inclusive at both ends, if available and allowed by constraints. |
| `latest.release` | Selects the highest version with `release` status per metadata/status visible to Gradle. |
| `latest.integration` | Selects the highest version with `integration` status or matching status rules; typically broader than release. |

**Watch range syntax:** `[` / `]` denote **inclusive** bounds, while `(` / `)` denote **exclusive** bounds. Thus `[1.0, 2.0)` excludes `2.0`, rather than including both endpoints.

### 4.1. Dynamic Selectors Can Pick SNAPSHOTs

Suppose a repository hypothetically contains:

```text
1.0
1.1
1.2-SNAPSHOT
2.0
```

With selector `1.+` or range `[1,2)`, Gradle may select `1.2-SNAPSHOT` because it matches and ranks highest under version ordering rules; do not assume dynamic selectors automatically skip prereleases or snapshots.

To select releases only, rely on metadata/status or an appropriate policy such as `latest.release` paired with repository-provided status rules. **`latest.release` is not a simple string check against `-SNAPSHOT`**: it depends on status metadata and repository semantics.

### 4.2. When Are Dynamic Versions Useful?

Valuable when:

- A dedicated pipeline tracks the **latest version on a branch** to catch compatibility issues early.
- A team tests against prereleases of internal libraries.
- Library compatibility test suites run alongside locked release builds.
- A prototype/POC accepts dependencies evolving over time.

Avoid dynamic versions as the default for production releases, libraries with many consumers, regulated environments, or builds requiring strict reproducibility. The exact same `./gradlew build` command can resolve different versions a day later or on a runner with a different cache.

**Good practice:** use dynamic versions **intentionally** in an update-checking pipeline while locking or pinning resolved versions in release pipelines.

## 5. Maven SNAPSHOT: Same Coordinates, New Artifacts Possible

Maven uses the `-SNAPSHOT` suffix for unstable development builds. Example:

```groovy
dependencies {
    implementation 'com.example.platform:billing-client:2.1.0-SNAPSHOT'
}
```

This line carries a **logical coordinate** `com.example.platform:billing-client:2.1.0-SNAPSHOT`. A Maven snapshot repository can update whenever the producer team publishes. Depending on Maven repository configuration, snapshots may be stored with timestamps/build numbers and metadata mapping the logical SNAPSHOT to a specific artifact.

```text
Consumer declares
    com.example.platform:billing-client:2.1.0-SNAPSHOT
                               │
                               ▼
Maven snapshot repo holds metadata/version of latest publish
                               │
             ┌─────────────────┴──────────────────┐
             ▼                                    ▼
   Morning publish                         Afternoon publish
   API/bytecode version A                  API/bytecode version B
   Same logical -SNAPSHOT                  Same logical -SNAPSHOT
```

Consequently:

- A build run this morning and this afternoon may use **different contents** even though the version string never changed.
- Gradle uses its **changing dependency** mechanism to manage metadata/artifact caching for Maven SNAPSHOTs.
- Even if a lockfile records `2.1.0-SNAPSHOT`, it locks only the logical coordinate/version, **not the bytes of that SNAPSHOT**.
- If the producer republishes the SNAPSHOT before the consumer's cache refreshes, the consumer may continue using the older JAR/metadata.

### 5.1. Requires a Real Snapshot Repository

This is an **illustrative configuration template**, not runnable against the dummy URL:

```groovy
repositories {
    mavenCentral()

    maven {
        name = 'companySnapshots'
        url = uri('https://repo.example.invalid/maven-snapshots')
        mavenContent {
            snapshotsOnly()
        }
    }
}

dependencies {
    implementation 'com.example.platform:billing-client:2.1.0-SNAPSHOT'
}
```

- `mavenCentral()` serves public libraries published to Maven Central.
- `companySnapshots` must be a **real Maven endpoint** hosting the corresponding snapshot module.
- `mavenContent { snapshotsOnly() }` restricts this repository to snapshot versions as understood by Gradle, avoiding querying a snapshot repo for releases.
- `com.example.platform:billing-client` is an illustrative name; replace it with coordinates actually published by your organization.
- If a private repository requires credentials, supply them via Gradle properties/CI secrets over HTTPS; **never hard-code passwords** in committed files.

If the project centralizes `dependencyResolutionManagement.repositories` in `settings.gradle`, place the snapshot repository in **settings' repository block** per `repositoriesMode` rather than adding it ad-hoc in `build.gradle` when `FAIL_ON_PROJECT_REPOS` is enabled.

### 5.2. SNAPSHOT vs. Immutable Pre-Releases

A version such as `2.1.0-rc1` or `2.1.0-beta.2` can be a pre-release build **with its own coordinates and immutable contents**, depending on publisher policy. Having a `beta` or `rc` suffix **does not automatically make** Gradle treat the module as changing.

By contrast, the `-SNAPSHOT` suffix in Maven signals the mutable snapshot convention. Evaluate based on **how the repository publishes and serves metadata**, not simply by spotting "alpha/beta" in a string.

## 6. Changing Modules: Same Version, Yet Gradle Checks for Newer Artifacts

Beyond Maven SNAPSHOTs, Gradle can be told to treat **any external module dependency** as changing:

**Groovy DSL:**

```groovy
dependencies {
    implementation('com.example.platform:billing-client:2.1.0') {
        changing = true
    }
}
```

**Kotlin DSL:**

```kotlin
dependencies {
    implementation("com.example.platform:billing-client:2.1.0") {
        isChanging = true
    }
}
```

Both snippets **illustrate a hypothetical module**. They cannot resolve unless the module is published in a real repository.

How to read this:

- `2.1.0` remains **a specific version selector**, not `2.+`.
- `changing = true` simply tells Gradle that metadata/artifacts for **these coordinates may change**.
- Gradle applies its **changing module cache policy** to that module instead of assuming a normal immutable version.
- This flag does not cause producers to publish files; you still need a repository serving valid artifacts.

Use cases include internal teams **intentionally republishing the same GAV** during rapid development, or interacting with repositories that do not use `-SNAPSHOT` yet behave mutably. In production, avoid republishing release versions; immutable versions are the foundation for auditing and debugging.

### 6.1. Changing and Dynamic Can Appear Together

The two flags express two kinds of variability:

- **Dynamic selector:** requests a range of versions, such as `2.+`. After the TTL expires, Gradle may choose `2.5` instead of `2.4`.
- **Changing module:** after selecting `2.4-SNAPSHOT` or a module marked `changing`, Gradle may discover a **new artifact for the same coordinates** after the other TTL expires.

When a dynamic selector resolves to a SNAPSHOT, **both cache rules** matter: caching the version-number selection and caching changing module metadata/contents.

## 7. Gradle's Two Cache TTLs: Both Default to 24 Hours

Gradle caches resolution state in the Gradle User Home cache so it does not re-download artifacts on every invocation. This speeds up builds and reduces network dependence, yet means dynamic or changing dependencies do not pick up updates instantaneously.

Per Gradle Dependency Caching / ResolutionStrategy defaults:

| Cache | Target | Default TTL | Example |
| --- | --- | --- | --- |
| **Dynamic version cache** | Mapping of dynamic selector → selected version | **24 hours** | `3.+` → `3.18.0` |
| **Changing module cache** | Metadata and artifacts of modules considered changing | **24 hours** | `2.1-SNAPSHOT` has a newer artifact on the server |

Numbers in the example column are illustrative; actual resolved versions depend on repository contents at resolution time.

### 7.1. Tuning TTLs via `ResolutionStrategy`

**Groovy DSL — `build.gradle` configuration snippet:**

```groovy
configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor 10, 'minutes'
    resolutionStrategy.cacheChangingModulesFor 30, 'minutes'
}
```

**Kotlin DSL:**

```kotlin
configurations.configureEach {
    resolutionStrategy.cacheDynamicVersionsFor(10, "minutes")
    resolutionStrategy.cacheChangingModulesFor(30, "minutes")
}
```

Meaning:

- `cacheDynamicVersionsFor 10, 'minutes'`: once the dynamic TTL expires, Gradle re-queries metadata to select a matching version from the repository.
- `cacheChangingModulesFor 30, 'minutes'`: once the changing TTL expires, Gradle checks metadata and artifacts for **the same module/version**.
- `configurations.configureEach`: applies the policy lazily as configurations are configured, avoiding eager configuration of every configuration.
- The two TTLs can have **different values** because they serve different purposes.
- This is an **example configuration altering project cache policy**, not a requirement for every project.

In a dedicated snapshot integration test environment, you might try `cacheChangingModulesFor 0, 'seconds'` to check frequently. However, overly short TTLs add network requests, slow down builds, increase repository load, and make outcomes fluctuate between runs; do not enable zero TTLs across all developer machines or CI by reflex.

### 7.2. TTL Is Not a Background Scheduled Job

"24-hour cache" **does not mean** Gradle automatically downloads updates every 24 hours. It means that when a resolution occurs after the cached entry expires, Gradle checks the remote source again. If no build runs, nothing refreshes. If the repository has no newer version or artifact, the outcome stays the same even after the TTL expires.

In enterprise environments with proxies/mirrors, repositories also have their own cache policies. Refreshing on the Gradle client cannot make an artifact appear if the mirror has not synced or the server returns stale metadata.

## 8. `--refresh-dependencies` and `--offline`: Opposite Intents

To re-verify remote sources on a single run:

```bash
./gradlew dependencies --configuration runtimeClasspath --refresh-dependencies
```

Or on a task requiring resolution:

```bash
./gradlew compileJava --refresh-dependencies
```

**`--refresh-dependencies`** instructs Gradle to re-check metadata, versions, and artifacts against configured repositories instead of trusting cached TTL entries. It **does not guarantee re-downloading every byte**: Gradle can use checksums and HTTP HEAD requests to verify cached files are unchanged and reuse valid artifacts.

Do not mistake this flag for "wipe the entire Gradle cache", "upgrade all modules to latest", or "fix any version error". With fixed versions and no changes or graph overrides, selected versions remain identical.

Conversely:

```bash
./gradlew compileJava --offline
```

**`--offline`** uses the existing dependency cache and **makes no network requests for resolution**. If required modules or metadata are missing from the cache, the build fails even if the remote repository hosts valid artifacts. For dynamic/changing modules, stale cached entries are reused in offline mode without checking the server for updates.

| Situation | Appropriate Command | Limitation |
| --- | --- | --- |
| Normal cached execution | `./gradlew build` | Dynamic/changing entries have TTLs; cache may be stale. |
| Force remote check this run | `./gradlew build --refresh-dependencies` | Cannot conjure unpublished modules; does not fix credentials. |
| Must work without network | `./gradlew build --offline` | Can use only already-cached modules and metadata. |
| Inspect selected version | `./gradlew dependencyInsight --dependency module --configuration runtimeClasspath` | Inspects one specific configuration. |
| View full graph | `./gradlew dependencies --configuration runtimeClasspath` | Output depends on repositories, constraints, and versions at resolution time. |

**Do not combine `--offline` with expecting fresh snapshots**: those two goals contradict each other. Obtaining new artifacts requires network/repository access or a managed artifact distribution.

## 9. Complete Gradle + Java 17 Example: Starting with a Fixed Version

The hands-on goal is building a Java 17 app using a library with a **fixed version** for predictable output, then modifying *only the selector* to observe dynamic resolution. We use Apache Commons Lang 3 published on Maven Central, avoiding reliance on any internal snapshot repository.

Directory layout:

```text
version-selectors-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
```

Requirements:

- JDK 17 available for the Java toolchain.
- Gradle Wrapper configured for a compatible Gradle 8.x version, e.g., **8.10.2**, or your team's existing Wrapper supporting Java 17.
- Access to Maven Central on first download, or dependencies already cached.
- Unix commands use `./gradlew`; on Windows use `gradlew.bat`.

If a Wrapper does not yet exist on a machine with a compatible Gradle installed, generate it once with:

```bash
gradle wrapper --gradle-version 8.10.2
```

Commit Wrapper files to version control when working in a team. Do not use the wrapper command to alter a production project's Gradle version without checking compatibility.

**`settings.gradle`:**

```groovy
rootProject.name = 'version-selectors-lab'
```

**`build.gradle` — complete version, Groovy DSL:**

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.14.0'
}

application {
    mainClass = 'demo.Main'
}

// Used solely for manual javac/java practice in section 9.2.
tasks.register('copyRuntimeDeps', Copy) {
    from(configurations.runtimeClasspath)
    into(layout.buildDirectory.dir('runtime-libs'))
}
```

**`src/main/java/demo/Main.java`:**

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Capitalize: " + StringUtils.capitalize("gradle"));
        System.out.println("Blank: " + StringUtils.isBlank("  \t  "));
    }
}
```

Explanation:

- `application` is a core Gradle plugin providing the `run` task and appropriate Java support.
- `repositories { mavenCentral() }` specifies where to fetch Commons Lang; it **does not pick the version**.
- `implementation '...:3.14.0'` requests a specific version.
- `java.toolchain.languageVersion = 17` requests JDK 17 for relevant Java tasks.
- `Main.java` directly uses the external `StringUtils` class, so if the dependency fails to resolve or is absent from the classpath, Java compilation fails.
- The `copyRuntimeDeps` task merely copies runtime JARs to an easy-to-access folder for manual `javac`/`java` invocations.

Run:

```bash
./gradlew --version
./gradlew -q run
```

When Maven Central is reachable and no external environment setting breaks the example, **stdout printed by Java** is:

```text
Capitalize: Gradle
Blank: true
```

This is the output of `Main.main`, not fixed output for the entire Gradle console. Using `-q` reduces Gradle logs while still reporting resolution/compilation errors.

### 9.1. Inspecting the Actually Resolved Version

Run:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

In this simple example declaring only Commons Lang 3.14.0, the expected selected version is **3.14.0**. If you alter the build to introduce constraints or other dependencies, the outcome may change; inspect `dependencyInsight` rather than treating the `implementation` line as final.

### 9.2. Compiling and Running with `javac`/`java` After Gradle Downloads Libraries

Because `Main.java` imports `org.apache.commons.lang3.StringUtils`, running `javac Main.java` alone is **insufficient**: the Commons Lang JAR must be on the classpath.

From the root on Unix:

```bash
./gradlew copyRuntimeDeps
mkdir -p manual-classes
javac -cp "build/runtime-libs/*" -d manual-classes src/main/java/demo/Main.java
java -cp "manual-classes:build/runtime-libs/*" demo.Main
```

With JDK 17 `javac`/`java` and the copied library, Java prints:

```text
Capitalize: Gradle
Blank: true
```

On Windows CMD/PowerShell, create `manual-classes` with `mkdir manual-classes` if absent; Windows' classpath separator is **`;`**, for example:

```powershell
.\gradlew.bat copyRuntimeDeps
mkdir manual-classes
javac -cp "build/runtime-libs/*" -d manual-classes src/main/java/demo/Main.java
java -cp "manual-classes;build/runtime-libs/*" demo.Main
```

`javac` and `java` execute **Java code**, while Gradle handles dependency/version resolution and fetches the needed JARs locally. This separates build-tool dependency management from the underlying Java compiler.

## 10. Trying a Dynamic Version on the Same Application

In **a copy of the lab project**, change just the dependency line to:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.+'
}
```

At this point, do not claim in a README that Gradle "will always choose 3.14.0" or "will always pick the highest version available right now". The selected version depends on repository metadata, graph rules/constraints, and the local **dynamic version cache**.

Check:

```bash
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath --refresh-dependencies
```

Both resolutions may yield the same version if no new version exists, or different results if the repository published a newer matching version and no other constraint restricts it. The second command actively checks the remote instead of waiting for the default cache TTL.

If the selected Commons Lang 3.x version still provides `StringUtils.capitalize` and `StringUtils.isBlank` compatible with Java 17, `./gradlew run` can still succeed. However, dynamic selection carries the risk of a newer release changing JDK requirements or APIs. When a build fails after changing selectors, inspect the resolved version and release notes before blindly modifying code.

**Testing a range bound:**

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:[3.12,4.0)'
}
```

This selector expresses an acceptable range, yet **does not guarantee selecting only tested releases**. Use dynamic selectors to test compatibility and **lock/pin** results in release pipelines as appropriate.

## 11. Practicing the SNAPSHOT/Changing Model: Conditional Illustration

Since Maven Central is not a sandbox for publishing your own organization's SNAPSHOTs, the following snippets assume you have a **valid internal Maven snapshot repository**. These are illustrative configurations to adapt to a real project after replacing repository URLs, credentials, and GAVs:

```groovy
repositories {
    maven {
        url = uri('https://repo.example.invalid/snapshots')
        mavenContent {
            snapshotsOnly()
        }
    }
}

dependencies {
    implementation 'com.example.platform:billing-client:2.1.0-SNAPSHOT'
}
```

To observe content changes:

1. The producer team publishes SNAPSHOT build A.
2. The consumer resolves `2.1.0-SNAPSHOT` and caches metadata/artifact.
3. The producer team publishes SNAPSHOT build B **with the same logical version**.
4. The consumer runs again before the changing cache TTL expires; it may still use build A.
5. After the TTL expires or with `--refresh-dependencies`, if the server/mirror returns updated metadata and artifacts, the consumer receives build B.
6. Verify with integration tests or actual artifact behavior, not merely by reading the `2.1.0-SNAPSHOT` string.

If an organization republishes a version **without `-SNAPSHOT`**, the consumer can mark it:

```groovy
dependencies {
    implementation('com.example.platform:billing-client:2.1.0') {
        changing = true
    }
}
```

This informs Gradle to apply the **changing module TTL**. Rather than republishing release versions long-term, however, switch your release workflow to **immutable versions** (each build gets a distinct version/commit identity), especially for production.

**Do not treat the section 9 lab project and this `.invalid` repo snippet as a single copy-pasteable runnable build.** A real snapshot artifact and valid access permissions are needed for snapshot resolution to work.

## 12. Dependency Locking: Stabilizing Dynamic Versions, Not "Freezing" SNAPSHOTs

**Dependency locking** records **the actual resolved versions** for configurations, including transitive dependencies, so subsequent runs verify and retain that same version set. It is an essential technique when using dynamic selectors in environments needing reproducibility.

Example in `build.gradle`:

```groovy
dependencyLocking {
    lockAllConfigurations()
}
```

Kotlin DSL:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

After enabling locking, run a command that resolves the relevant configurations:

```bash
./gradlew dependencies --write-locks
```

Gradle generates or updates **`gradle.lockfile`** per resolved project/configuration. Commit that file to version control after reviewing the result. Future builds can keep declaring `3.+`, while the lockfile enforces the selected version whenever locking is active.

### 12.1. A Safe Dynamic Version Update Lifecycle

1. The team declares selector `3.+` to accept newer Commons Lang releases within an approved branch.
2. Run resolution with `--write-locks` and inspect selected versions.
3. Run `./gradlew test` / integration tests and check compatibility warnings.
4. Review changes to `gradle.lockfile` and commit alongside relevant sources/configs.
5. CI runs with lock state enforced so versions do not auto-upgrade after each TTL.
6. When ready to upgrade again, intentionally update the lockfile and test instead of editing caches manually.

To update specific modules, Gradle supports:

```bash
./gradlew dependencies --update-locks org.apache.commons:commons-lang3
```

Updating a module can affect transitive modules under constraints. Review the entire lock diff, not just the direct dependency line. Depending on multi-project setup and which configurations resolve, lock state may record only participating configurations; run the appropriate tasks for projects being locked.

### 12.2. Do Not Use Locking to Claim Changing Versions Have Immutable Contents

Gradle advises **against using dependency locking as a solution for changing modules** such as `-SNAPSHOT`. A lockfile records the logical version `2.1.0-SNAPSHOT`, yet the artifact behind that version can change, and Gradle warns when saving lock state containing changing dependencies.

For byte-for-byte reproducibility, you must:

- Use **immutable versions**, ideally published once with clear metadata.
- Optionally combine with **dependency verification** (checksums/signatures) to verify artifact integrity, without treating verification as a substitute for an immutable-version policy.
- For tightly audited environments, store coordinates, checksums, repository sources, and build/CI provenance appropriately.

Here is the crucial distinction: **locking pins version numbers**, it does not stop a repository from republishing files under the same version number.

## 13. Version Catalogs Centralize Declarations, They Are Not Lockfiles

In Gradle versions supporting version catalogs, you can store versions in `gradle/libs.versions.toml`:

```toml
[versions]
commonsLang = "3.14.0"

[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang" }
```

And reference them in `build.gradle`:

```groovy
dependencies {
    implementation libs.commons.lang3
}
```

Kotlin DSL:

```kotlin
dependencies {
    implementation(libs.commons.lang3)
}
```

Catalogs let multiple modules share **the same version request** and reduce duplication. They **do not lock the resolved transitive graph**, nor do they make a `SNAPSHOT` immutable. If the catalog specifies `"3.+"`, it remains a **dynamic selector** with the exact same risks as writing it directly in `implementation`.

You can combine a version catalog **with** dependency locking and dependency verification: each addresses a distinct concern. Do not confuse a TOML version list with resolved resolution state pinned in a lockfile.

## 14. Investigating Why Gradle Selected an Unexpected Version

A dependency can enter from many places: directly in the module, transitively via another library, from a platform/BOM, or added by a plugin configuration. Reading `build.gradle` alone is not enough.

Useful commands for a Java project:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

What to read:

- **Requested**: the selector requested by an edge in the graph.
- **Selected**: the final version/component chosen by Gradle after resolution.
- **Selection reasons**: causes such as conflict resolution, constraints, forced versions, rules, or dependency locking.
- **Repository/metadata**: when artifacts are missing or dynamic versions find no valid match, check repositories and metadata.

Illustrative `dependencies` output excerpt:

```text
+--- org.example:client:1.0
|    \--- org.apache.commons:commons-lang3:3.15.0
\--- org.apache.commons:commons-lang3:3.14.0 -> 3.15.0
```

This is a **hypothetical graph**, not stdout from the section 9 lab project. The arrow `3.14.0 -> 3.15.0` shows a direct request for one version while the graph selected another. Real builds with constraints, platforms, or metadata rules may produce different outputs.

**Do not generalize one result across every configuration:** `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, and other configurations can have different dependency graphs. When debugging a specific compile or test task, inspect the configuration that task consumes.

## 15. The "Same Code Works Locally, Fails in CI" Problem

A common scenario:

```groovy
dependencies {
    implementation 'com.example.platform:billing-client:2.+'
}
```

Local had resolved `2.4.0` within its cache TTL, while a clean CI build picked up a newly published `2.5.0`. CI fails because `2.5.0` changed an API, while local still compiles. Neither environment is necessarily "misconfigured": this is a predictable consequence of dynamic selectors combined with differing cache states.

Another scenario:

```groovy
dependencies {
    implementation 'com.example.platform:billing-client:2.4.0-SNAPSHOT'
}
```

Local holds artifact A while CI resolves republished artifact B under the same version. **The printed version numbers look identical**, yet the bytecode differs. Adjusting cache TTLs might temporarily sync local and CI, yet never fixes **mutable contents**.

Diagnostic workflow:

1. Run `./gradlew --version` to verify whether Gradle Wrapper and JDK match.
2. Run `dependencyInsight` on the relevant configuration, recording requested and selected versions.
3. Check for `+` selectors, version ranges, `latest.*`, `-SNAPSHOT`, and `changing = true`.
4. Check `gradle.lockfile` if locking is enabled; verify whether lock state is up to date.
5. Verify repository URLs/mirrors, metadata, and access permissions; matching versions do not guarantee every mirror holds the same latest artifact.
6. Compare cache conditions: local User Home, CI cache restoration, expiry times, `--offline`, `--refresh-dependencies`.
7. For changing modules, compare actual checksums/artifacts and publishing workflows, **not just version strings**.
8. Decide whether to adopt the newer SNAPSHOT/dynamic build on this branch, then update selectors/lockfiles with review and tests.

Avoid wiping everyone's `~/.gradle` or permanently setting TTLs to 0 just to work around one incident. Those habits increase network traffic and mask broken repository policies.

## 16. Security and Build Reproducibility Risks

### 16.1. Dynamic Versions Introduce Supply-Chain Risk

When a selector automatically accepts newer versions, builds may pull artifacts you have not reviewed. Automatic version upgrades are a **risk-management decision**: restrict trusted repositories, run tests, scan dependencies, and maintain a rollback strategy.

Recommended practices:

- Use repositories with governed policies (Maven Central, approved private mirrors).
- Use dependency locking or automated update PR tools so changes are reviewed.
- Use version constraints when API/JDK compatibility matters.
- Use dependency verification where appropriate to catch unexpected artifact tampering.

Never use `latest.integration` in release CI merely to "get updates quickly". It can pull unstable versions depending on repository metadata/status.

### 16.2. SNAPSHOTs Make Incident Reproduction Difficult

Even with identical source code and `gradle.lockfile`, teammates may be unable to recover an older SNAPSHOT artifact if the repository retains only recent builds. For releases, prefer **promoting** an immutable artifact to a release version or storing artifacts by build identity/checksum for controlled retrieval.

### 16.3. The Dependency Cache Is Not the Source of Truth for Releases

A developer machine may retain a JAR from an older build. Do not treat "my machine has it cached" as proof an artifact was published properly to the right repository, version, and permissions. Release builds should be validated from a clean, reproducible environment with appropriate locking/verification.

## 17. When Should You Choose Which Approach?

| Goal | Recommendation | Avoid This Mistake |
| --- | --- | --- |
| Release requiring reproducibility | Specific version, immutable artifacts, locking/verification as needed | "I wrote `3.14.0`, so every transitive is fixed too." |
| POC or Gradle learning sample | Known existing fixed version | Using `+` and assuming fixed stdout independent of future releases. |
| CI checking compatibility against new releases | Bounded dynamic selector in a dedicated test pipeline | Sharing one uncontrolled pipeline with production releases. |
| Two teams actively integrating continuously | Maven `-SNAPSHOT` on an appropriate repository | Expecting a lockfile to freeze snapshot bytes. |
| Internal repo republishes same non-snapshot version | `changing = true` as a temporary adaptation | Treating mutable releases as standard release engineering. |
| Need a newly published module today | `--refresh-dependencies` for that run | Expecting Gradle to re-download every JAR even when checksums match. |
| Working offline | `--offline` with a populated cache | Expecting fresh snapshots from the server. |
| Multiple modules sharing a version | Version catalog / constraints / platform | Thinking a catalog freezes the entire dependency graph. |
| Increase remote check frequency | Tune the targeted TTL and measure impact | Setting TTL to 0 across all configurations by default. |

**Design rule:** the closer you get to production and releases, the more you should transition from **"automatically changing versions"** toward **"intentionally chosen, test-verified versions with traceable artifacts"**.

## 18. Common Errors and How to Fix Them

| Error / Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `3.+` does not pick up a newly published release | Dynamic selector mapping still cached within TTL or mirror not synced | Use `--refresh-dependencies` selectively; inspect repository metadata. |
| `2.0-SNAPSHOT` still uses old build | Changing cache still valid, or proxy/mirror serves stale bytes | Refresh changing dependency; check timestamps/metadata and actual checksums. |
| `--offline` reports missing module | Required module/metadata not yet cached | Run online once against the proper repo or supply approved artifacts. |
| Wrote `3.14.0` yet resolved to `3.15.0` | Conflict resolution / constraints / platform | Run `dependencyInsight`, inspect version graph and rich constraints if needed. |
| `latest.release` selects an unexpected version | Module status metadata or repo policy differs from assumption | Inspect status/metadata, repository filters, and selectors; pin approved release. |
| Snapshot not found | Release-only repo, wrong GAV, credentials/URL, or metadata issue | Declare proper snapshot repo, confirm publish and access rights. |
| Release build picks different artifact than CI | Repo/mirror/cache drift or mutable artifacts | Use immutable versions, locking/verification, record sources/outputs. |
| Lockfile with SNAPSHOT still has differing bytes | Locking pins logical version, not contents | Do not rely on locking for changing modules; publish immutable versions. |
| Changed `cacheDynamicVersionsFor`, snapshot still stale | Needed `cacheChangingModulesFor` for the same coordinate | Adjust the TTL matching the kind of change. |
| Setting `changing=true` on all dependencies | Forces unnecessary remote checks, slows builds | Mark only modules known to be mutable; fix the publishing process. |
| Dynamic selector chooses Java 17-incompatible version | Newer release requires different JDK/API | Pin/strict compatible version, test compatibility, read release notes. |
| Gradle cache lets tests pass only on local machine | Local cached artifact/metadata still exists while remote differs | Test in a clean controlled CI build and inspect resolved versions. |

### Two Reflexes to Avoid

- **"Just delete the entire cache to fix it."** Uncertain: if the server publishes broken SNAPSHOTs, credentials are wrong, or metadata is inconsistent, the error returns.
- **"Adding `strictly` means no testing needed."** False: strict controls version selection, not whether the artifact is safe, unchanged, or compatible with your application.

## 19. Self-Check Exercises

**Q1.** Does `implementation 'org.example:api:2.+'` mean the version will definitely change on every Gradle run?

**A:** No. It is a dynamic selector; Gradle may reuse cached results within the TTL, and the repository may not have published a new version.

**Q2.** Does `implementation 'org.example:api:2.4.0'` guarantee the final selected version is always `2.4.0`?

**A:** Not in every graph. Gradle can resolve conflicts or constraints to pick another version; use `dependencyInsight`, and if genuinely required, `strictly` or locking.

**Q3.** Does `2.4.0-SNAPSHOT` automatically mean "always fetch the latest build regardless of cache"?

**A:** No. Maven SNAPSHOTs can change contents, yet Gradle still caches changing modules (24 hours by default).

**Q4.** How do `cacheDynamicVersionsFor` and `cacheChangingModulesFor` differ?

**A:** The former controls cache duration for mapping **dynamic selectors → resolved versions**; the latter controls metadata/artifacts of **changing modules**.

**Q5.** A module `org.example:api:2.4.0` is republished under the same GAV without `-SNAPSHOT`. Can you inform Gradle that the module is changing?

**A:** Yes. Declare the dependency with `changing = true` (Groovy) or `isChanging = true` (Kotlin). However, republishing release versions is bad practice for production.

**Q6.** Does `--refresh-dependencies` force re-downloading every JAR even when remote checksums match the cache?

**A:** No. Gradle can verify metadata/checksums and reuse cached artifacts if contents are unchanged.

**Q7.** A lockfile records `api:2.4-SNAPSHOT`. Does it guarantee the SNAPSHOT JAR stays identical across two days?

**A:** No. Locks record the selected version, not the bytes of a changing module; Gradle even warns about changing dependencies in lock state.

**Q8.** After declaring `2.+` in `libs.versions.toml`, can the version catalog automatically lock the selected version?

**A:** No. Catalogs centralize declarations while dynamic resolution still occurs; pinning resolved versions requires dependency locking.

**Q9.** In the Java 17 example in section 9, what enables `StringUtils` to compile?

**A:** `implementation 'org.apache.commons:commons-lang3:3.14.0'` puts the JAR onto the compile classpath after Gradle resolves it from Maven Central; Gradle invokes the compiler matching the Java toolchain.

**Q10.** To find out which version was selected after conflict resolution, use `dependencies` or `dependencyInsight`?

**A:** Both help inspect the graph, though `dependencyInsight --dependency ... --configuration ...` focuses on a single module and the reasons it was selected.

**Q11.** Does `latest.release` mean "bypass cache and use the release published one second ago"?

**A:** No. It is a version selector based on status/metadata, still subject to dynamic version caching and repository reachability.

**Q12.** Why should you avoid enabling `cacheChangingModulesFor 0, 'seconds'` across all release CI builds?

**A:** It can slow builds, increase network requests, and pull changing contents between invocations, whereas releases require immutable versions/artifacts and an approval workflow.

**Q13.** Does `[1.0, 2.0)` include `2.0`?

**A:** No. Left bracket `[` includes `1.0`; right parenthesis `)` excludes `2.0`.

**Q14.** If a dynamic selector picked `2.5.0` and the producer later republishes `2.5.0` with different bytes, does the dynamic TTL solve everything?

**A:** No. That is also a **content change under the same coordinates**; changing semantics apply, and even better, enforce immutable release artifacts.

## 20. Further Reading

- [Gradle — Declaring Versions and Ranges](https://docs.gradle.org/current/userguide/dependency_versions.html): fixed, version ranges, `latest.release`, dynamic and changing modules.
- [Gradle — Dependency Caching](https://docs.gradle.org/current/userguide/dependency_caching.html): 24-hour default TTL, `cacheDynamicVersionsFor`, `cacheChangingModulesFor`, `--refresh-dependencies`, `--offline`.
- [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html): creating/maintaining lockfiles, locking resolved versions, limitations with changing dependencies.
- [Gradle — Viewing Dependencies](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html): reading dependency graphs and `dependencyInsight`.
- [Gradle — Declaring Rich Versions](https://docs.gradle.org/current/userguide/rich_versions.html): `strictly`, `require`, `prefer`, constraints.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): centralized version declarations, distinguishing catalogs from resolution locks.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html): checksums/signatures and artifact trust requirements.

**Key takeaway:** **Fixed** picks a specific version yet still interacts with the whole graph; **dynamic** lets Gradle pick versions according to mutable rules; **Maven SNAPSHOT** is a development coordinate whose artifacts can change; **changing module** is the general mechanism signaling that identical coordinates may have updated contents. The two cache TTLs **dynamic/changing** both default to **24 hours** yet track two distinct concerns. For releases, prefer **immutable versions and artifacts**, testing, lockfiles for resolved versions, and verification when needed — never rely on caches or lockfiles to assume a SNAPSHOT stays unchanged.
