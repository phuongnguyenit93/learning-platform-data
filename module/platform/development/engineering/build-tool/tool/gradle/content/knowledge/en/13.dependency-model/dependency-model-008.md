# Reading the Dependency Graph Before Deciding to Change Gradle Configuration

## 1. Goal: Understand What Is Actually Being Resolved

In Gradle, the declaration line `implementation 'group:artifact:version'` expresses only a project's **initial request**. The actual library placed on the classpath can differ from that request due to *transitive* dependencies, version conflicts, constraints, platforms/BOMs, version selection rules, variants, or dependency locking. Editing `build.gradle` merely by looking at one declaration line can cause you to:

- Upgrade or change a version while the actual classpath stays unchanged.
- Delete a direct declaration while the library still appears through another transitive path.
- Exclude a dependency that is needed at runtime, causing `NoClassDefFoundError`.
- Use `resolutionStrategy.force` to mask symptoms and obscure the real cause.
- Edit `compileClasspath` by mistake when the error exists only on `testRuntimeClasspath`.
- Change a version without realizing it is controlled by a BOM, constraint, or lockfile.

**Principle:** before changing a dependency, answer **which exact project, which exact configuration, which artifact is requested, which version/variant is selected, who pulls it in, and why it was chosen that way**. After making edits, re-read **those exact same reports** and run relevant verifications.

This lesson belongs to Gradle's **Dependency Model**, not the *task dependency* graph. Tasks such as `dependencies` and `dependencyInsight` are tools for **inspecting the graph of modules/components** resolved for a configuration.

## 2. Four Layers of Information to Separate

| Concept | Meaning | Example |
| --- | --- | --- |
| **Declared/requested dependency** | Which module and version a project or another dependency requests. | `commons-codec:commons-codec:1.15` |
| **Resolved/selected component** | Which component version Gradle selects for a configuration. | `commons-codec:commons-codec:1.16.0` |
| **Path/origin** | Which chain of modules leads to the dependency, direct or transitive. | `app → httpclient → commons-codec` |
| **Variant/artifact** | Gradle picks the variant matching compile/runtime requirements, attributes, capabilities, and platform; then fetches the corresponding artifact. | `java-api` variant for compile, `java-runtime` for runtime on components publishing those variants. |

**Do not confuse the resolved version with the version number you see in `build.gradle`.** Only after reading a resolution report do you have evidence to claim which version is used on a specific classpath.

Also separate **graph resolution** (selecting components/variants from metadata and rules) from **artifact resolution** (fetching the JAR/AAR file). A module can be selected in the dependency graph yet fail to download its artifact due to network, authentication, or checksum issues; changing the version does not necessarily fix the root cause.

### 2.1. Tree Structure and a Version Selection Arrow

This is an **illustrative diagram example**, not fixed output from every project:

```text
runtimeClasspath
+--- org.example:client:2.0
|    \--- org.example:codec:1.2 -> 1.5
\--- org.example:codec:1.5
```

Read in order:

1. `runtimeClasspath` is the configuration being resolved.
2. `client:2.0` transitively requests `codec:1.2`.
3. The project also requests `codec:1.5` directly.
4. `1.2 -> 1.5` means **1.2 was requested, yet 1.5 was ultimately selected in this configuration**.
5. You cannot conclude solely from the arrow that default conflict resolution caused it; constraints, platforms, or rules may also be involved. Run `dependencyInsight` to inspect **Selection reasons**.

## 3. Choose the Right Configuration Before Reading Reports

Configurations represent both **usage scope** and **role** in dependency management. In modern Gradle, distinguish:

| Role | Examples with Java plugin | Function |
| --- | --- | --- |
| **Declarable / dependency bucket** | `implementation`, `compileOnly`, `runtimeOnly`, `testImplementation` | Where you **declare** dependencies. |
| **Resolvable** | `compileClasspath`, `runtimeClasspath`, `testCompileClasspath`, `testRuntimeClasspath` | Where Gradle **selects components and files** for compile/test/run. |
| **Consumable** | `apiElements`, `runtimeElements` in appropriate projects/plugins | Outgoing variants consumable by other projects. |

`implementation` is **not** where you look for the resolved set of JARs to investigate conflicts. Use `runtimeClasspath` or `compileClasspath` depending on the situation. A report on a non-resolvable bucket configuration may display only declarations or `(n)`, not the final resolved tree.

**Choose scope by symptom:**

| Symptom | Configuration to inspect first |
| --- | --- |
| Main source compilation fails due to missing API | `compileClasspath` |
| Application startup fails with class/classpath error | `runtimeClasspath` |
| Tests fail to compile | `testCompileClasspath` |
| Tests fail at runtime due to missing/incompatible library | `testRuntimeClasspath` |
| Unsure which configurations exist | Run `resolvableConfigurations` to list resolvable configurations. |
| Plugin or build script dependency issue | `buildEnvironment` (not the app's `runtimeClasspath`). |

Configuration names **depend on plugins**. Java, the Android Gradle Plugin, Kotlin Multiplatform, and custom plugins define different configurations. For Android, pick the exact variant such as `debugRuntimeClasspath` or `releaseRuntimeClasspath` (if present in the project), rather than assuming a generic `runtimeClasspath` always exists.

### 3.1. Multi-Project: Choose the Right Project

In a multi-project build, the `dependencies` task reports on **one project** by default rather than aggregating all subprojects:

```bash
./gradlew -q :app:dependencies --configuration runtimeClasspath
./gradlew -q :service:dependencies --configuration testRuntimeClasspath
```

These two commands **only work** if the project has `:app` and `:service` paths as in the example. In a single-project Java build, run `./gradlew -q dependencies --configuration runtimeClasspath`.

With the Gradle Wrapper on Windows PowerShell, replace `./gradlew` with `.\gradlew.bat`. All commands in this lesson assume execution from a root containing a valid Wrapper and compatible JDK.

## 4. Tool 1: `dependencies` — Seeing the Big Picture of the Graph

The `dependencies` task is built into Gradle and requires no external plugin:

```bash
./gradlew dependencies
./gradlew -q dependencies --configuration compileClasspath
./gradlew -q dependencies --configuration runtimeClasspath
./gradlew -q dependencies --configuration testRuntimeClasspath
```

The first command outputs reports for many configurations and can be very long; when diagnosing an issue, prefer specifying the right `--configuration`. The `-q` / `--quiet` flag trims Gradle logs without altering the dependency graph. This is a **read-only reporting** command that does not edit `build.gradle`, though on a cold cache it may access repositories to download metadata/artifacts depending on resolution needs.

### 4.1. Reading Common Symbols

| Symbol in Report | Correct Interpretation |
| --- | --- |
| `+---` and `\---` | Branch/component in the dependency tree. |
| `1.0 -> 2.0` | Module requested at version `1.0`; resolution selected `2.0`. |
| `(*)` | Transitive subtree was already expanded earlier, so repeated occurrences show only the root node. **Does not mean the dependency was dropped**. |
| `(c)` | A **constraint**, not an additional dependency downloaded by that line alone. Look for where the module is actually selected in the tree. |
| `(n)` | Dependency/configuration cannot be resolved in the report context. Do not infer "Gradle selected that version." |
| `FAILED` | A request failed to resolve; read the failure cause to distinguish missing modules, wrong repositories, authentication, variant mismatches, etc. |

**Illustrative example** of reading BOM/constraints and repeated branches:

```text
runtimeClasspath
+--- org.example:library-a:1.0
|    \--- org.example:util:2.0
+--- org.example:library-b:1.0
|    \--- org.example:util:2.0 (*)
\--- org.example:example-bom:1.0
     \--- org.example:util:2.0 (c)
```

`(*)` shows `util` is also requested from branch B, with its subtree already displayed earlier. `(c)` from the BOM represents a version constraint on `util`, **not a separate duplicate JAR**. When multiple paths reach the same module, removing just one path may **not** make the module disappear.

### 4.2. Read the Parents of a Dependency Too

Finding `commons-codec` in the tree is not enough to explain why it is there. Follow the indentation upward to parent nodes:

- Directly under the configuration: usually a direct request or a platform/constraint attached directly to that configuration.
- Nested under another module: a **transitive** request path.
- Appearing in multiple branches: **multiple paths**. If you want to remove it, inspect all paths and check where the library is still needed.
- Same module with multiple requested versions: Gradle applies conflict/constraint/rule resolution and selects according to active rules.

**Important:** the `dependencies` tree shows the **final result**, yet does not always explain in full *why* Gradle chose a version or variant. That is where `dependencyInsight` comes in.

## 5. Tool 2: `dependencyInsight` — Why Was This Version Chosen?

To investigate a single module within one configuration:

```bash
./gradlew -q dependencyInsight \
  --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec
```

The `--dependency` flag accepts `group:artifact` or a partial match string. Prefer **`group:artifact`** when possible to avoid matching multiple similarly named modules. Always pass `--configuration` explicitly, even in Java projects where the task might default to `compileClasspath`; conclusions about the compile classpath do not necessarily apply to runtime.

### 5.1. The Most Valuable Information to Read

The `dependencyInsight` report typically displays:

1. **Selected component/version**: the final chosen module and version.
2. **Selection reasons**: why it was selected—for example conflict resolution, dependency constraint, forced selection, rule, or requested version.
3. **Paths leading to this component**: the branches requesting it from the project/configuration.
4. **Variant attributes** if metadata permits: the variant provided/selected and consumer requirements.

Part of the output may look roughly like:

```text
commons-codec:commons-codec:1.16.0
   Selection reasons:
      - By conflict resolution: between versions 1.16.0 and 1.15

commons-codec:commons-codec:1.15 -> 1.16.0
\--- runtimeClasspath
```

**This is an abbreviated output illustration**, not a guarantee of exact lines or ordering across every Gradle version. When you see `By conflict resolution`, check where each version was requested, then assess whether the **final version** is compatible and meets project requirements.

### 5.2. Common "Selection reasons"

| Reason | Interpretation | Next Step |
| --- | --- | --- |
| **By conflict resolution** | Multiple version requests exist; Gradle picked the appropriate version per resolution rules. | Trace the two or more conflicting paths; check compatibility and test. |
| **By constraint** | A constraint/BOM participated in choosing the version. | Locate the platform/constraint, not only `implementation`. |
| **Forced** | Version imposed by `force`, `enforcedPlatform`, or a similar strategy. | Find where force/enforced platform is set and evaluate necessity. |
| **Selected by rule** | A dependency resolution rule altered the selection. | Locate rules, dependency substitutions, or component selection rules. |
| **Was requested** | Direct or transitive requested version/source; may include a `because` note. | Inspect the parent module and relevant declaration. |
| **By ancestor** | A `strictly` rich version on an ancestor branch governed selection. | Inspect strict version bounds and propagation. |

**Multiple reasons can appear at once**; do not assume there is always only a single reason.

### 5.3. Useful Flags

```bash
./gradlew -q dependencyInsight --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec --single-path

./gradlew -q dependencyInsight --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec --all-variants
```

- `--single-path` shows only **one** path to the module, useful when output is too long; **do not** use it to claim there is only one source pulling the dependency.
- `--all-variants` requests additional variant details when supported by Gradle/metadata. When failures stem from variants, attributes, or capabilities, this investigation is far more useful than changing versions blindly. Usefulness depends on the module's published metadata.
- For deep variant selection mismatches, also check `resolvableConfigurations` on the consumer and `outgoingVariants` on the producer project (if plugins provide those reports).

## 6. Runnable Example: Observing Requested vs. Selected

This section creates a **practice Java project** declaring two versions of the same module to simulate an observable conflict. Requires a valid Gradle Wrapper and compatible JDK; requires network on the first run to download dependencies from Maven Central.

**`settings.gradle`:**

```groovy
rootProject.name = 'dependency-graph-lab'
```

**`build.gradle`:**

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    // Two requests for the same group:artifact to observe a conflict:
    implementation 'commons-codec:commons-codec:1.15'
    implementation 'commons-codec:commons-codec:1.16.0'

    // JUnit 4 is for tests only; it has transitive dependencies.
    testImplementation 'junit:junit:4.13.2'
}

tasks.named('test', Test) {
    useJUnit()
}
```

The two `commons-codec` declarations are placed **deliberately as an analysis exercise**, not as a pattern for production builds. Gradle typically selects the newer of two compatible requests when no strict constraint/force/rule intervenes — `1.16.0` in this example. Picking a higher version **does not guarantee** API/ABI or runtime compatibility; that must be tested.

### 6.1. Reading `runtimeClasspath`

```bash
./gradlew -q dependencies --configuration runtimeClasspath
```

You should find lines similar to (omitting report headers and lines that vary by Gradle version/environment):

```text
runtimeClasspath - Runtime classpath of source set 'main'.
+--- commons-codec:commons-codec:1.15 -> 1.16.0
\--- commons-codec:commons-codec:1.16.0
```

The key point is that `requested 1.15` resolved to `selected 1.16.0`. Do not look only at the first line and conclude runtime uses `1.15`.

Next:

```bash
./gradlew -q dependencyInsight \
  --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec
```

Look for `Selection reasons` and the two request paths. In this example project, the reason is **conflict resolution** between `1.15` and `1.16.0`. Only one selected component version exists for that module in the graph for this configuration.

### 6.2. Comparing with `testRuntimeClasspath`

```bash
./gradlew -q dependencies --configuration testRuntimeClasspath
./gradlew -q dependencyInsight \
  --configuration testRuntimeClasspath \
  --dependency org.hamcrest:hamcrest-core
```

With standard `junit:junit:4.13.2` metadata, you typically see `org.hamcrest:hamcrest-core:1.3` pulled in by JUnit on the test classpath. It is not a direct application dependency and does not appear on main's `runtimeClasspath`. That is why you must ask **"which classpath is failing?"** before using `exclude` or changing `runtimeOnly`.

### 6.3. Adding a Java 17 Test to Verify Impact

Create **`src/test/java/CodecTest.java`**:

```java
import org.junit.Test;
import static org.junit.Assert.assertEquals;
import org.apache.commons.codec.binary.Hex;

public class CodecTest {
    @Test
    public void encodesAsciiBytes() {
        byte[] bytes = new byte[] {0x61, 0x62};
        assertEquals("6162", Hex.encodeHexString(bytes));
    }
}
```

Run:

```bash
./gradlew test --console=plain
```

When repositories are reachable and configured properly, the test **PASSES**; Commons Codec's `Hex.encodeHexString` encodes the two bytes `0x61`, `0x62` into `"6162"`. The test task does not print `6162` to stdout: that is the **value compared in the assertion**. Exact console output depends on cache/up-to-date status and Gradle version. If tests FAIL, read the test report rather than assuming version conflicts are the only cause.

### 6.4. A Small Edit Might Not Change the Classpath

**Only in the practice project**, remove:

```groovy
implementation 'commons-codec:commons-codec:1.15'
```

keeping:

```groovy
implementation 'commons-codec:commons-codec:1.16.0'
```

Re-run `dependencies` and `dependencyInsight`. Requested `1.15` vanishes, yet the **selected version remains `1.16.0`**. This practically illustrates the rule: **a change in declarations does not necessarily change the effective dependency graph**.

If the goal is lowering production risk, this change is much easier to review than immediately applying a global `force`. Still, check other configurations and run test tasks before concluding it is safe.

## 7. Workflow: "Read First – Decide – Verify After"

### Step 1 — Identify the Symptom and Scope

Record the actual error and where it appears:

- Compile: missing symbol or API change? Inspect `compileClasspath`.
- Runtime: `NoClassDefFoundError`, `NoSuchMethodError`, or classpath conflict? Inspect `runtimeClasspath`.
- Test: mismatch only in tests? Inspect `testRuntimeClasspath` or `testCompileClasspath`.
- Build plugin: failure in `plugins`/buildscript? Inspect `buildEnvironment` and plugin resolution, not just app dependencies.
- Android/multiplatform: right build variant, source set, flavor, and target?

Note the exact project path `:app` / `:lib`. An error in `:service` will not necessarily show up in the root project's report.

### Step 2 — Save a Baseline **Before Editing**

In Bash (Linux/macOS) or a shell supporting equivalent redirection:

```bash
./gradlew -q dependencies --configuration runtimeClasspath \
  > deps-runtime-before.txt

./gradlew -q dependencyInsight --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec \
  > codec-insight-before.txt
```

These two files are inspection logs for the project under investigation; store them **outside the repository** if the team does not want them committed. On Windows PowerShell, run commands on **one line** with `.\gradlew.bat` and `>`; note that output redirection encoding depends on the PowerShell version. Do not edit `build.gradle` before capturing a baseline.

Also record environment details: Gradle Wrapper version (`./gradlew --version`), JDK, repositories, offline/online mode, and whether a lockfile is present; resolving dynamic dependencies at different times can yield different results if versions are unlocked.

### Step 3 — Find the Root Cause, Not Just the JAR Name

Using the reports:

1. **Trace down the tree** from the root configuration to the problematic module.
2. **Compare requested → selected** and note both versions.
3. **Use `dependencyInsight`** to find all paths and selection reasons.
4. **Check constraints/BOMs** if you see `(c)` or `By constraint`.
5. **Check rules/force/locks** if the reason is not default conflict resolution.
6. **Check variants** when `No matching variant`, capabilities, or attributes appear.
7. **Isolate the right usage**: compile, runtime, test, debug/release.

Do not treat `dependencies` as a list of "all downloaded files" or proof that a module never appears in another configuration.

### Step 4 — Form a Hypothesis and Pick the Minimal Change

For example, suppose the report shows: "`commons-codec` is requested at `1.15` directly and `1.16.0` directly; `runtimeClasspath` selected `1.16.0` via conflict resolution." Only then decide:

- If two declarations were duplicated accidentally: remove or update the older declaration.
- If a transitive dependency pulls an unwanted version: try upgrading the parent direct dependency, or add a sensible constraint if the version must be controlled.
- If a platform/BOM intentionally aligns multiple modules: update the BOM/platform at its source rather than arbitrarily overriding one member.
- If the error is solely a variant mismatch: fix usage/attributes/capabilities/configuration rather than blindly downgrading versions.
- If a dependency is genuinely unused and arrives from one specific path: only then consider a narrowly scoped `exclude`.

**Do not jump straight to `resolutionStrategy.force`**: it imposes a version, hides competing requirements, and obscures root causes. If policy truly requires tight version control, explore dependency constraints, rich versions (`strictly`, `prefer`, `reject`), or platforms/BOMs, and evaluate how constraints propagate to consumers.

### Step 5 — Fix One Root Cause Group, Then Compare "After"

After an experimental edit:

```bash
./gradlew -q dependencies --configuration runtimeClasspath \
  > deps-runtime-after.txt

./gradlew -q dependencyInsight --configuration runtimeClasspath \
  --dependency commons-codec:commons-codec \
  > codec-insight-after.txt

./gradlew test --console=plain
```

Diff before/after using your team's diff tool, and also check changes in `compileClasspath` and `testRuntimeClasspath` when relevant. For Java applications, running integration/smoke tests matters because successful dependency resolution **does not** guarantee runtime code compatibility. If the change is security-related, check official advisories and verify dependency verification/lock state per organizational policy.

## 8. Deciding Edits Based on Graph Signals

| Observation | What to Check | Preferred Action |
| --- | --- | --- |
| `1.1 -> 1.5` | Which module requested `1.1`, why was `1.5` chosen? | Run `dependencyInsight`, then align declarations/versions if needed. |
| Multiple paths to one module | Do other paths remain if one declaration is removed? | Remove a dependency only after examining all paths. |
| `(c)` or **By constraint** | Which platform, BOM, project, or library imposed the constraint? | Fix at the policy declaration or add an intentional constraint. |
| **Forced** | Is an enforced platform, `force`, or rule active? | Verify intent and remove unnecessary forcing. |
| **Selected by rule** | Which substitution/selection rule intervened? | Update the rule/metadata per policy instead of layering `force` on top. |
| **No matching variant** | Which attributes/capabilities did the consumer ask for vs. what did the producer publish? | Inspect variants/configurations instead of guessing versions. |
| `FAILED` or `(n)` | Repository, credentials, metadata, network, or configuration role? | Identify the exact resolution cause before editing. |
| Error only in `testRuntimeClasspath` | Is the dependency test-only or transitive? | Fix `testImplementation`/test runtime in the right place. |
| Dependency "won't disappear" after `exclude` | Does another branch request the module? | Re-read the tree; scope `exclude` to the right edge or fix all paths. |
| Version unchanged despite editing `libs.versions.toml` | Is another dependency/constraint, BOM, or lockfile controlling it? | Trace version origin with `insight`; check all related declarations. |

### 8.1. Dependency Constraints Are Not Direct Dependencies

**API illustration** example:

```groovy
dependencies {
    implementation 'commons-codec:commons-codec:1.15'

    constraints {
        implementation('commons-codec:commons-codec:1.16.0') {
            because 'Version level tested by the team'
        }
    }
}
```

A constraint **participates in version selection** when the module is present in the graph; it does not add the module by itself like direct `implementation`. Reports may display `(c)`, and `dependencyInsight` shows reason `By constraint`. This is an **alternative illustrative snippet**—do not add it to the section 6 exercise alongside the two versions unless you intentionally want to test a different resolution variant.

Do not confuse a normal constraint with `strictly`: a normal version request/constraint can be upgraded along the graph; `strictly` narrows allowed versions and can fail resolution if requirements are incompatible.

### 8.2. Exclude Only with Evidence

Example of a dependency pulling an unneeded transitive module:

```groovy
dependencies {
    implementation('commons-beanutils:commons-beanutils:1.9.4') {
        exclude group: 'commons-collections', module: 'commons-collections'
    }
}
```

This is a **syntax example**, not a recommendation to use an old version in production. An exclusion attaches to **one dependency edge**; if another path also pulls `commons-collections`, the module can still appear. Use only after verifying what the excluded library does; code can compile cleanly and fail at runtime with missing classes. Avoid sweeping global excludes without evaluating the entire graph.

### 8.3. Dynamic Versions, Caching, and Dependency Locking

If a project declares `1.+` or dynamic version ranges, resolving at different times can pick a newer version once published to the repository. Metadata cache policies and TTLs can alter results even when build files haven't changed.

- Prefer **fixed, tested versions** when reproducibility is needed.
- If an organization permits dynamic versions, use **dependency locking** for critical configurations and manage lockfiles through a clear workflow.
- Re-read reports **before and after** changes; review lock diffs whenever a lockfile is updated.
- `--refresh-dependencies` tells Gradle to re-verify metadata/caches per its caching rules; it is **not** a "fix all conflicts" switch or an excuse to skip graph inspection.
- `--offline` uses only artifacts/metadata already cached; if not yet downloaded, resolution can fail. Do not equate an offline failure with "version does not exist on Maven Central."

**Be careful with `--write-locks`**: when dependency locking is enabled, this flag can create or **overwrite** lockfile state for resolved configurations. It is not a read-only reporting step, so do not run it when merely diagnosing.

## 9. Variant-Aware Resolution: A Module Is Not Just One JAR

A Gradle module/project can publish multiple variants with **attributes** such as usage (Java API vs. Java runtime), JVM version, library elements, target platform, and capabilities. Consumers carry matching requested attributes. Gradle chooses the right variant and artifact rather than blindly grabbing any JAR with the same `group:name:version`.

Things to know:

- `compileClasspath` and `runtimeClasspath` have **different usages**. For a Java library publishing full variants, Gradle can pick `apiElements` at compile time and `runtimeElements` at runtime.
- A library published with only a plain Maven POM may not carry as much variant metadata as a Gradle project with Gradle Module Metadata. Do not assume every module has identical variant names.
- `No matching variant of project :lib was found` is usually a sign of mismatched attributes/capabilities/usage. Investigate the exact configuration/variant before forcing versions or dropping dependencies.

Suggested commands (on a project containing `:lib`):

```bash
./gradlew -q :app:resolvableConfigurations
./gradlew -q :lib:outgoingVariants
./gradlew -q :app:dependencyInsight \
  --configuration runtimeClasspath --dependency lib --all-variants
```

These commands **will not run verbatim** if your project lacks `:app`/`:lib` or the corresponding reporting tasks. In the single-project Java demo, run `./gradlew -q resolvableConfigurations` and `dependencyInsight` for an actual module. Inspect attributes shown in the reports and compare consumer vs. producer.

### 9.1. Why Aren't Variant Errors Always Version Errors?

Suppose a consumer requests a Java runtime variant compatible with its JVM, while the producer only provides a variant targeting a higher JVM or only an API variant. Even the same module version can fail selection because there is **no matching variant**. Blindly downgrading the version can introduce additional bugs. Verify:

1. Which configuration is the consumer resolving?
2. Which attributes does that configuration request?
3. Which variants does the producer expose?
4. Which Java toolchain / target compatibility / capability limits selection?
5. Are any plugins or component metadata rules modifying attributes?

Only after knowing the cause should you decide to change plugins, JVM targets, variant metadata, or dependencies.

## 10. Other Places That Can Control the Graph

If the selected version contradicts intuition, inspect **declaration points that can influence resolution**, but only after reports show relevant clues:

| Source | Effect to Look For |
| --- | --- |
| `build.gradle` / `build.gradle.kts` | `implementation`, `runtimeOnly`, test scopes, constraints. |
| `gradle/libs.versions.toml` | Version catalog defines declared aliases/versions; does not guarantee final selected version. |
| Platform or BOM | Aligns/applies constraints across a group of modules. |
| `enforcedPlatform` | Enforces version policy that can propagate to consumers in some scenarios. |
| `constraints { }` | Bounds resolved versions, potentially using rich versions. |
| `resolutionStrategy` | Force, substitutions, component selection/replacement rules. |
| `gradle.lockfile` and related lockfiles | Pins resolution results per locked configuration. |
| `settings.gradle` / repository management | Configures repositories, content filters, plugin resolution. |
| Dependency metadata from repository | POM, Gradle Module Metadata, transitive relations, variants/capabilities. |

**Do not edit all of these at once.** Ideally, pinpoint **one root cause**, apply **one reviewable change**, then verify the selected graph and tests.

## 11. Common Analysis Mistakes

| Mistake | Why It Is Dangerous | Right Approach |
| --- | --- | --- |
| Looking only at `implementation 'x:y:v'` and concluding runtime uses `v`. | Resolution may pick a different version. | Inspect `runtimeClasspath` and `dependencyInsight`. |
| Running `dependencies` at root when the error is in `:app`. | Reports on the wrong project. | Specify `:app:dependencies`. |
| Inspecting the `implementation` bucket instead of a resolved classpath. | Does not show the final resolved tree. | Pick `compileClasspath`/`runtimeClasspath`. |
| Reading `(*)` as a dropped dependency. | It is a collapsed duplicate subtree. | Find where that subtree was already expanded. |
| Reading `(c)` as an extra downloaded library. | Constraints do not pull artifacts by themselves. | Look for actual occurrences of the module and reasons. |
| Assuming `1.2 -> 1.5` always means "Gradle just picks newest." | It could be a constraint/forced/rule. | Read selection reasons. |
| Using `--single-path` alone to claim there is only one path. | That flag intentionally hides other paths. | Omit `--single-path` when investigating all sources. |
| Excluding a module immediately upon seeing an unfamiliar name. | It may be a critical runtime dependency. | Trace its origin and test thoroughly. |
| Forcing a version without understanding the conflict. | Hides root causes; risks incompatibility. | Try upgrading the requesting source or adding a documented constraint. |
| Assuming `--refresh-dependencies` always changes versions. | Only refreshes cache/metadata checks; doesn't change selection rules. | Separate caching from resolution strategy. |
| Editing the build file without checking lockfiles. | Lockfiles may hold or reject the new graph. | Check dependency locking status. |
| Seeing `FAILED` and changing the version immediately. | Could be repository, credentials, network, or variant mismatch. | Read the underlying error and metadata. |
| Treating the dependency report as the task graph. | They are two different graphs. | Use `dependencies` for modules; `--dry-run` for the task graph. |

## 12. Hands-On Exercises and Self-Check Questions

### Exercise 1 — Two Requests, One Selected Version

Using the `build.gradle` from section 6 unchanged:

1. Run `dependencies --configuration runtimeClasspath`.
2. Note the two requested versions of `commons-codec`.
3. Note the selected version.
4. Run `dependencyInsight --dependency commons-codec:commons-codec --configuration runtimeClasspath` and read `Selection reasons`.
5. Remove the `1.15` request and re-run both reports.

**Key answer:** requested `1.15` and `1.16.0`, selected `1.16.0` (in this example with no external policy intervening). After removing `1.15`, the selected version remains `1.16.0`, while paths and conflict reasons change.

### Exercise 2 — Dependency Appearing Only in Tests

Run `dependencies --configuration runtimeClasspath` and `dependencies --configuration testRuntimeClasspath`. Locate `org.hamcrest:hamcrest-core` pulled in by JUnit 4. Explain why you should not modify `runtimeClasspath` just because the library appears in the test scope.

### Exercise 3 — Reporting Only One Path

Run `dependencyInsight` twice for the same module: first without extra flags, second with `--single-path`. Why is the second result insufficient to justify removing all sources of a dependency?

### Exercise 4 — Constraints vs. Exclusions

Read the `constraints` example in section 8.1 and `exclude` in section 8.2. Compare:

- Constraints participate in **version selection** without adding a module directly.
- Excludes sever specific **request paths**, removing a module from the graph only if no other path requires it.

Describe the risk of excluding a module needed at runtime.

### Exercise 5 — Multi-Project / Variant

Suppose an error happens only when running `:service:test` in a multi-project build. Should you start with `:service:dependencies --configuration testRuntimeClasspath` or the root report? If `No matching variant` occurs, which attributes should you check before changing versions?

### Exercise 6 — Before/After Report

For an assigned dependency change, prepare a review table:

| Field | Before | After |
| --- | --- | --- |
| Project and configuration | ... | ... |
| Module `group:name` | ... | ... |
| Requested versions | ... | ... |
| Selected version | ... | ... |
| Selection reasons | ... | ... |
| Dependency paths | ... | ... |
| Variant / attributes if relevant | ... | ... |
| Compile/test/runtime check results | ... | ... |

Only mark "done" once you know **what actually changed** in the resolved graph and have verified build behavior.

### Quick Questions

1. **Is `implementation` always a resolvable configuration?** No; with the Java plugin, it is a declaration bucket, whereas the classpaths to inspect are `compileClasspath`/`runtimeClasspath`.
2. **Does `1.15 -> 1.16.0` mean both `1.15` and `1.16.0` JARs are used simultaneously?** No; Gradle shows the request resolved to one selected version for that module in the graph.
3. **Does `(*)` mean excluded?** No; it is a collapsed repeated subtree.
4. **What is `(c)`?** A dependency constraint.
5. **Why is `dependencyInsight` still needed when you already have the tree?** To see version selection reasons and the paths pulling in the dependency.
6. **Should you apply `force` or `exclude` right away?** No; understand the cause and impact first.
7. **Does removing one direct dependency guarantee the module disappears?** No; it can still be pulled in by another transitive dependency.
8. **Does successful graph resolution guarantee the application runs properly?** No; you must verify compile/test/runtime behavior and compatibility.
9. **Is `--write-locks` a pure read-only inspection command?** No; it can write lockfiles.
10. **Why is `--all-variants` helpful on matching errors?** It displays additional published variant information for analyzing attributes and usage.

## 13. Official References

- **Gradle — Viewing Dependencies**: using `dependencies`, `dependencyInsight`, tree symbols, selection reasons, `--single-path`, `--all-variants`: https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html
- **Gradle — Creating Dependency Configurations**: declarable/resolvable/consumable and inheritance: https://docs.gradle.org/current/userguide/declaring_configurations.html
- **Gradle — Declaring Dependency Constraints**: constraints/BOMs, rich versions: https://docs.gradle.org/current/userguide/dependency_constraints.html
- **Gradle — Declaring Versions and Ranges**: `strictly`, `prefer`, `reject`: https://docs.gradle.org/current/userguide/dependency_versions.html
- **Gradle — How to Exclude Transitive Dependencies**: per-path effects and risks: https://docs.gradle.org/current/userguide/how_to_exclude_transitive_dependencies.html
- **Gradle — Locking Versions**: dependency locking and `--write-locks`: https://docs.gradle.org/current/userguide/dependency_locking.html
- **Gradle — Variants and Attributes**: selecting artifacts/variants: https://docs.gradle.org/current/userguide/variant_attributes.html
- **Gradle — Using Resolution Rules**: force, substitutions, and selection rules: https://docs.gradle.org/current/userguide/resolution_rules.html
- **Gradle — Best Practices for Dependencies**: intentional configuration edits: https://docs.gradle.org/current/userguide/best_practices_dependencies.html

**Conclusion:** Never edit a dependency solely because you saw a version in a script or a JAR on disk. Identify the exact **project → configuration → requested paths → selected component/variant → selection reasons**, change only what needs changing, and **compare before/after** alongside tests.
