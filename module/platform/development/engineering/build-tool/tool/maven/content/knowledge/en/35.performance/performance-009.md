# Distinguishing Per-Plugin Incremental Builds from Build Output Caching in Maven

## 1. Practical Problem: Two Fast Builds Look Similar Yet Work Differently

You run a Maven project:

~~~bash
mvn -B -ntp clean verify
mvn -B -ntp verify
~~~

The second run may finish faster than the first. Yet **you cannot conclude "Maven pulled the JAR from a build cache"** merely from seeing `Nothing to compile`, a lower elapsed time, or `target/classes` still existing.

There are at least three independent mechanisms:

1. **Incremental work inside a plugin:** an individual plugin decides what work is already up to date in the current workspace; for instance, Maven Compiler Plugin skips compilation when no source or dependency changes are detected, Maven Resources Plugin avoids overwriting output files when content is unchanged, and Maven JAR Plugin may skip recreating the archive if unnecessary.
2. **Reusing downloaded artifacts:** Maven Resolver stores **dependencies and plugins** in the local repository `~/.m2/repository`. That avoids re-downloading, **not rebuilding outputs of the current project**.
3. **Build-output cache:** a caching layer such as **Apache Maven Build Cache Extension** computes a key from inputs, model, and configuration, stores build outputs, and restores module results for builds with equivalent inputs—even after `target/` has been deleted in supported scenarios.

This lesson focuses on distinguishing **(1) per-plugin incrementality** from **(3) build output caching**, while recognizing (2) so performance is never mismeasured.

**Objectives:** explain the mechanisms, inspect logs properly, design verification tests per change scenario, and build a runnable Java 17 / JUnit 5 Maven experiment before explicitly enabling the cache extension to compare. No promise is made that every plugin is always incremental or that every environment yields a cache hit.

## 2. Definition: "Incremental" Is Not a Single Core Switch in Maven

A Maven lifecycle runs goals bound to phases:

~~~text
validate
  -> process-resources  (resources:resources)
  -> compile            (compiler:compile)
  -> process-test-resources
  -> test-compile       (compiler:testCompile)
  -> test               (surefire:test)
  -> package            (jar:jar)
  -> verify
~~~

In the standard model, **Maven Core orchestrates** plugin goals. It does not maintain a universal input/output contract for every goal to know automatically "this goal definitely needs no execution." Each **individual plugin** decides whether to recompute, overwrite outputs, skip, or refresh its work.

For example:
- Compiler Plugin maintains its own incremental state and checks source/dependency changes.
- Resources Plugin uses its own strategy to decide whether resource outputs need rewriting.
- JAR Plugin can skip recreating archives when inputs and outputs look unchanged.
- Surefire Plugin normally still executes JUnit tests whenever invoked without skip flags; a compiler no-op **does not mean tests are skipped**.
- Custom plugins or code generators may not support incrementality accurately.

**Important:** "incremental build" is used variously to mean **doing less work inside a plugin**, **rebuilding only affected modules**, or **reusing full outputs from a cache**. Always state which meaning you intend in performance discussions.

## 3. Comparison of the Three Mechanisms

| Criterion | Per-Plugin Incrementality | Build-Output Cache | Dependency Cache |
| --- | --- | --- | --- |
| Scope | One plugin goal/run within a module | Build results by inputs, typically module-level | Dependencies and build plugins from repositories |
| Evaluated data | Plugin-specific: timestamps, source/dependency diffs, output state... | Key/fingerprint from POM, sources, dependencies, plugin params, and tracked config | GAV, repository resolution, metadata, downloaded files |
| Reused output | `target/classes`, resources, archives already in workspace | Artifacts, reports, attached outputs stored/restored per extension policy | Third-party JARs/POMs or locally `install`ed artifacts |
| After `mvn clean` | Usually loses local `target` output for comparison | Can still **restore** from cache outside `target` | Dependencies remain in `.m2` |
| Helps fresh CI agents? | No, if workspace output does not exist | Yes, if a configured and trusted remote/shared cache exists | Yes, if dependency cache/repo is available |
| Failure modes | Stale outputs, under-rebuilding or over-rebuilding | Missing input in key, incomplete output restore, bypassed side effects | Stale/mismatched artifact or bad resolution |
| Observable cues | Plugin log: `Nothing to compile`, `content unchanged`... | Cache hit/miss/save/restore, `buildinfo`/cache reports | Maven download/resolver logs |
| Safe experiment | Compare consecutive `verify` runs without `clean` | Toggle extension on/off across `clean verify` | Compare warm vs. cold local repo |
| Shareable across builds? | Not directly | Yes, when an approved remote cache exists | Not an output cache |

Never lump everything under a single "Maven cache" label. Fast builds due to JDK filesystem cache, a warmed JVM, local repo, plugin no-op, or output-cache hit are distinct phenomena.

## 4. Compiler Plugin 3.x: Understanding Incrementality Accurately

In **Maven Compiler Plugin 3.15.0**, the option:

~~~xml
<configuration>
    <useIncrementalCompilation>true</useIncrementalCompilation>
</configuration>
~~~

defaults to **`true`** for standard `javac` builds. Plugin documentation explains that it checks added, modified, or removed source files as well as changed dependency JARs during the build; when recompilation is needed, **the plugin may recompile all source files in the module**, not just the single edited file.

Thus both observations are true:

- **No changes:** the plugin can skip compilation; logs typically indicate nothing needs compiling.
- **One source file edited:** the plugin may recompile **all module sources**, because that conservative approach avoids leaving stale classes referencing a changed API.

"Incremental" here is **not** a fine-grained method- or class-level dependency graph as many assume.

### 4.1. Why Does `useIncrementalCompilation=false` Cause Bugs Easily?

Compiler Plugin documentation notes that `false` (discouraged with `javac`):

~~~xml
<configuration>
    <useIncrementalCompilation>false</useIncrementalCompilation>
</configuration>
~~~

tends to compile only sources newer than their `.class` files. If `LibraryA`'s API changes while `LibraryB` (calling the old API) is not recompiled, `LibraryB.class` keeps old bytecode and fails at runtime.

Example:

~~~java
// Previous version in LibraryA:
public static int price() {
    return 200;
}

// After editing:
public static long price() {
    return 200L;
}
~~~

If a compiled consumer calling `int price()` is not recompiled, runtime linkage throws `NoSuchMethodError` against the new signature. Neither `javac` nor the JVM automatically ensures dependent classes recompile when you trade safety for speed.

**Never enable `false` as a default optimization trick.** Measure under safe settings first, keep modules reasonably sized, and optimize hot paths; only alter incremental mode when you thoroughly understand the dependency graph/compiler behavior and have clean-build verification.

### 4.2. Different Plugin Versions Use Different Algorithms

Compiler Plugin **4.x** introduces a new `incrementalCompilation` parameter with modes like `dependencies`, `sources`, `classes`, `rebuild-on-change`, `rebuild-on-add`, `modules`, `none`, and combinations depending on version. Never copy **4.x** syntax or semantics into a POM running **3.15.0** assuming they match.

In a real project:
1. Pin the Compiler Plugin version.
2. Read the **goal documentation for that exact version**.
3. Test build behavior across source, API, and dependency edits.
4. Compare outputs against a `clean verify` run with caching disabled.
5. Never alter compilation policies based solely on timing benchmarks.

## 5. Maven Resources Plugin: "Skipping Copy" Is a Separate Mechanism

Maven Resources Plugin copies and optionally filters resources from `src/main/resources` to `target/classes`.

In **Maven Resources Plugin 3.5.0**, the `changeDetection` parameter offers strategies including:

- `content`: overwrite output only when content differs; **default** since plugin 3.4.0.
- `timestamp`: based on modification timestamp vs. output.
- `timestamp+content`: combines timestamp and content checks.
- `always`: always overwrite outputs.
- `never`: never overwrite existing target files.

Explicit configuration example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-resources-plugin</artifactId>
    <version>3.5.0</version>
    <configuration>
        <changeDetection>content</changeDetection>
    </configuration>
</plugin>
~~~

`content` is not a **project-wide build cache**. The plugin is still invoked during `process-resources` and reads/checks inputs, simply avoiding overwriting target files when results match.

If resource filtering depends on environment variables, external files, or profiles, ensure those inputs are captured in any **build-output cache key**. Letting Resources Plugin compare output content does not automatically inform a cache extension about hidden environment inputs.

### 5.1. Resources Do Not Imply Recompiling Java

If you edit only `src/main/resources/status.txt` in the demo, Resources Plugin processes the updated resource and application behavior changes, without Compiler Plugin necessarily recompiling `.java` files. Conversely, editing `.java` triggers compilation while Resources Plugin leaves unchanged resources alone.

Both plugins run in **different phases making independent decisions**. A module-level build cache, however, treats the modified resource as a key miss and re-runs the required lifecycle.

## 6. Maven JAR Plugin: Skipping Archive Recreation

Maven JAR Plugin's `jar:jar` has the option:

~~~xml
<configuration>
    <forceCreation>false</forceCreation>
</configuration>
~~~

In version 3.4.2, **the default is `false`**. The plugin checks whether the output JAR exists and inputs appear unchanged; when satisfied, it can **skip recreating the JAR**.

Running:

~~~bash
mvn -B -ntp package
~~~

does not guarantee a new JAR file with fresh timestamps or bytes every time. If entries match and the archive looks valid, it may reuse the existing local file.

### 6.1. When Is `forceCreation=true` Needed?

If another plugin **post-processes** the JAR in place (modifying or repackaging the archive), JAR Plugin may see the existing file without realizing it was post-processed, and subsequent `package` runs may reuse the already-transformed archive.

In that case, explicitly setting:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <configuration>
        <forceCreation>true</forceCreation>
    </configuration>
</plugin>
~~~

can be used **after verifying the plugin pipeline**. Per JAR Plugin docs (version-dependent), this resolves downstream in-place JAR post-processing issues. Toggling `forceCreation` alters **one plugin's behavior**—it neither disables nor clears the Apache Maven Build Cache Extension.

Enabling `forceCreation=true` unnecessarily slows down normal builds. Do not apply it uniformly across every project "just to be sure."

### 6.2. `project.build.outputTimestamp` Solves a Different Problem

A POM may set:

~~~xml
<properties>
    <project.build.outputTimestamp>2026-01-01T00:00:00Z</project.build.outputTimestamp>
</properties>
~~~

This supports **reproducible archive timestamps**, and does not enable incremental compilation or output caching. Two JARs with identical internal timestamps are not guaranteed to be byte-identical: compiler behavior, dependencies, entry ordering, generated resources, and plugin versions also matter.

## 7. Surefire Plugin: Tests Differ from Compiler and Caching

Maven Surefire Plugin runs unit tests in the `test` phase. In a normal build **without a build-output cache extension**:

- Even when Compiler Plugin skips compilation, Surefire can still be invoked and **re-run tests**.
- Even when JAR Plugin leaves the archive unchanged, that does not prove tests ran.
- `-DskipTests` or `-Dmaven.test.skip=true` shortens builds by **omitting verification**, which is not valid incremental optimization for protected CI gates.
- A build cache extension can **restore build results** for a matching input key instead of running each goal; clearly distinguish restored results from freshly executed tests.

When projects have integration tests, security scans, secret scans, integration environments, or side-effecting reports, never allow the cache to bypass mandatory checks without configuring `executionControl` / always-run rules aligned with policy.

**A `BUILD SUCCESS` from a cache hit does not prove every JUnit test just ran on the current JVM.** It reuses a verification outcome recorded for inputs deemed equivalent, which is only valid when the input key and policy cover every relevant factor.

## 8. Maven Dependency Cache (`~/.m2/repository`) Is Not a Build-Output Cache

`~/.m2/repository` caches artifacts resolved from remote repositories and outputs installed via `mvn install`. It prevents Maven from re-downloading JUnit, Maven plugins, or third-party libraries on every invocation.

Yet a warm dependency cache does not ensure:

~~~text
target/classes/
target/test-classes/
target/my-app-1.0.0.jar
target/surefire-reports/
~~~

will be restored after `mvn clean`.

Distinguish them:

| Question | `~/.m2/repository` | Maven Build Cache Extension |
| --- | --- | --- |
| Already downloaded `junit-jupiter`? | Potentially yes | Not its primary purpose |
| Was this module's JAR built for these inputs? | `mvn install` stores an artifact copy | Stores cache records and build outputs |
| Knows when inputs/POM changed to invalidate output? | Provides no general build-output key contract | Core mechanism is input key/fingerprint |
| Restores outputs after `clean`? | Does not restore `target` for lifecycle | Yes, per config and artifact output types |
| Shared across CI workers? | Filesystem cache or remote dependency repo | Separately configured remote build cache |

CI caches such as `actions/setup-java`'s `cache: maven` in GitHub Actions normally cache Maven dependencies, **not enable Apache Maven Build Cache Extension**. When CI runs `mvn verify`, standard plugin goals still execute normally.

## 9. Apache Maven Build-Output Cache: Concepts and Architecture

**Apache Maven Build Cache Extension** is a **Maven extension**, not a parameter on the Compiler Plugin.

Version **1.3.0** was released by Apache in August 2026. According to official documentation, the extension requires **Maven 3.9+** (supporting Maven 4) and can be declared in `.mvn/extensions.xml`.

Conceptual flow:

~~~text
Maven build of module
         |
         v
Determine inputs:
  source files, POM/effective model,
  dependencies, plugin config, declared inputs
         |
         v
Compute fingerprint / cache key
         |
         +-- valid entry exists? ---- yes ---> restore outputs
         |                                    (may skip running individual goals)
         |
         +-- no ---> Run normal Maven lifecycle + plugins
                      |
                      v
                 save build outputs/metadata
                 per cache configuration
~~~

Per the *Concepts* documentation of Apache Maven Build Cache Extension, the cache analyzes the model, plugins, config, and source content fingerprints; when a module's key changes, it **delegates to normal Maven Core execution** rather than altering each plugin's internal incremental logic.

**This is the core distinction:** the cache extension decides at the **module build state level what can be reused**, whereas Compiler/Resources/JAR Plugins decide **what work they must perform during an actual goal execution**.

### 9.1. Hits and Misses Can Occur Even After `clean`

If outputs were saved in the extension cache and inputs match, running `mvn clean verify` next can **restore build outputs** and skip re-running multiple steps. Without the extension enabled, `clean` wipes `target`, leaving per-plugin incrementality with no local outputs to skip work.

Therefore, testing whether "`clean verify` runs fast on the second attempt" is informative **only once you confirm the extension is active** and inspect restore logs—never infer it from timing alone.

### 9.2. Local vs. Remote Caches Differ

- **Local build cache:** stores cache entries outside workspace outputs in an extension-managed location.
- **Remote build cache:** shares cache entries through a configured storage/endpoint (requires dedicated setup).
- **Not remote by default:** merely adding `.mvn/extensions.xml` does not make CI agents share a cache.

Remote cache accuracy depends on input keys, provenance/ACLs, network, artifact validity, and version compatibility. An internal cache is not an open dropbox where every unvetted PR has write permission.

## 10. Java 17 / JUnit 5 Lab: Minimal Project Demonstrating All Three Plugin Behaviors

Let's build a Java 17 project with two production classes, one resource, and four unit tests. It exercises:

- Compiling `.java` via Compiler Plugin.
- Copying resources via Resources Plugin.
- Testing via Surefire.
- Packaging via JAR Plugin.
- Optional module-level caching via Maven Build Cache Extension.

**The lab has two modes:** without the extension (baseline) and with the extension (cache experiment). Never toggle multiple mechanisms simultaneously without recording state.

### 10.1. Project Structure

~~~text
maven-incremental-vs-cache/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/com/example/build/
│   │   │   ├── BuildMessage.java
│   │   │   └── App.java
│   │   └── resources/
│   │       └── status.txt
│   └── test/
│       └── java/com/example/build/
│           └── AppTest.java
└── .mvn/                (created only for the cache experiment)
    └── extensions.xml   (created only for the cache experiment)
~~~

During the baseline steps, **do not create `.mvn/extensions.xml`**. Add that file only at step 13.

### 10.2. Complete `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>maven-incremental-vs-cache</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.15.0</version>
                <configuration>
                    <useIncrementalCompilation>true</useIncrementalCompilation>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.5.0</version>
                <configuration>
                    <changeDetection>content</changeDetection>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <forceCreation>false</forceCreation>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Setting `useIncrementalCompilation=true`, `changeDetection=content`, and `forceCreation=false` makes the default behavior of **the pinned plugins** explicit for learners; **they do not create a build cache**. Pay attention to exact semantics for the versions in use.

The POM also avoids `systemPath`, custom code generators, or external environment dependencies so experiments cleanly isolate performance causes.

### 10.3. `BuildMessage.java`

Create `src/main/java/com/example/build/BuildMessage.java`:

~~~java
package com.example.build;

import java.util.Locale;

public final class BuildMessage {

    private BuildMessage() {
    }

    public static String compose(String raw, int first, int second) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(
                    "name must not be blank");
        }

        String name = raw.strip().toUpperCase(Locale.ROOT);
        return name + "=" + (first + second);
    }
}
~~~

Java 17 compatible and uses only the JDK.

### 10.4. `App.java`

Create `src/main/java/com/example/build/App.java`:

~~~java
package com.example.build;

import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;

public final class App {

    private App() {
    }

    public static String status() {
        try (InputStream in =
                     App.class.getResourceAsStream("/status.txt")) {

            if (in == null) {
                throw new IllegalStateException(
                        "status.txt missing");
            }

            return new String(in.readAllBytes(),
                    StandardCharsets.UTF_8).strip();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    public static String render() {
        return BuildMessage.compose(" maven ", 20, 22)
                + " | " + status();
    }

    public static void main(String[] args) {
        System.out.println(render());
    }
}
~~~

`App.status()` loads the resource from the runtime classpath. If Resources Plugin fails to copy `status.txt` into `target/classes`, the app clearly throws `status.txt missing` instead of silently printing stale output.

### 10.5. `status.txt`

Create `src/main/resources/status.txt` with one line:

~~~text
resource-ok
~~~

Whether the file ends with a newline or not gives the same result due to `strip()`. To keep file-content and cache-input comparisons clean, never automatically inject timestamps, usernames, or uncontrolled environment variables into resources.

### 10.6. `AppTest.java`

Create `src/test/java/com/example/build/AppTest.java`:

~~~java
package com.example.build;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class AppTest {

    @Test
    void composesNormalizedMessage() {
        assertEquals("MAVEN=42",
                BuildMessage.compose(" maven ", 20, 22));
    }

    @Test
    void rejectsMissingName() {
        assertThrows(IllegalArgumentException.class,
                () -> BuildMessage.compose("  ", 20, 22));
    }

    @Test
    void includesResource() {
        assertEquals("resource-ok", App.status());
    }

    @Test
    void rendersExpectedOutput() {
        assertEquals("MAVEN=42 | resource-ok",
                App.render());
    }
}
~~~

There are **four JUnit 5 test methods** covering logic, invalid-input handling, resource copying, and combined rendering. When modifying the resource in an experiment, update assertions accordingly or intentionally expect test failure—never blame "broken caching" if expected test values are outdated.

### 10.7. Build and Exact Stdout

Requires Maven 3.9+, JDK 17+, and repository access for plugins and JUnit. Inside the directory containing `pom.xml`:

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
java -cp target/classes com.example.build.App
~~~

**Exact stdout from the Java program:**

~~~text
MAVEN=42 | resource-ok
~~~

Surefire runs **4 tests** on a normal passing build. `target/maven-incremental-vs-cache-1.0.0.jar` is produced; it is a plain JAR with **no `Main-Class`** manifest entry for `java -jar`. Use `java -cp` as shown above.

Typical outputs:

~~~text
target/classes/com/example/build/App.class
target/classes/com/example/build/BuildMessage.class
target/classes/status.txt
target/test-classes/com/example/build/AppTest.class
target/surefire-reports/TEST-com.example.build.AppTest.xml
target/maven-incremental-vs-cache-1.0.0.jar
~~~

In practice each plugin/JDK may emit additional metadata files; do not treat this list as exhaustive for `target/`.

## 11. Experiment A: Incremental Build Without the Cache Extension

**Precondition:** `.mvn/extensions.xml` does not exist in the project, and no equivalent extension is injected globally by the environment.

First run:

~~~bash
mvn -B -ntp clean verify
~~~

Expected: Compiler Plugin compiles sources; Resources Plugin copies `status.txt`; Surefire runs 4 tests; JAR Plugin builds the artifact.

Second run **without `clean`**, no edits:

~~~bash
mvn -B -ntp verify
~~~

Inspect plugin logs:
- Compiler Plugin typically reports nothing to compile when outputs and sources are unchanged.
- Resources Plugin checks content without needing to overwrite the resource file.
- Surefire can still re-run the 4 JUnit tests.
- JAR Plugin may skip repackaging if inputs and output are unchanged.
- No "cache hit restored by Maven Build Cache Extension" log appears because the extension is not enabled.

**Right conclusion:** Maven still orchestrated all goals, while individual plugins reduced their work. **Wrong conclusion:** the entire build was restored from an output cache.

### 11.1. Measuring Source Compilation Fairly

For every run, record:
- POM and plugin versions.
- Maven/JDK versions and OS.
- Whether `clean` was invoked.
- Which source, resource, or test edits occurred.
- Counts of tests run, failed, and skipped.
- Actual logs from Compiler, Resources, JAR, and Surefire.
- Total duration and compile/test/package durations if profiled.

Never compare an initial `mvn clean verify` (downloading dependencies) against a subsequent `mvn verify` (warm repo) and claim incrementality gave a 90% speedup. Too many benchmark variables changed.

## 12. Experiment B: Varying Each Input Type and Observing Plugins

| Action | Compiler Plugin | Resources Plugin | Surefire | JAR Plugin |
| --- | --- | --- | --- | --- |
| No edits, `verify` | Can no-op | Can skip overwriting | Normally runs tests | Can skip archive |
| Edit a comment in `BuildMessage.java` | Sees source changed; may recompile whole module | Resource content unchanged | Runs tests | May reconsider archive |
| Edit `status.txt` | Java sources unchanged; can no-op | Copies updated content | Resource-dependent tests can fail | Must repackage new resource |
| Edit `AppTest.java` | Production sources unchanged | Resources unchanged | Recompiles test and runs tests | Production JAR can stay unchanged |
| Change POM dependency | Changed compile classpath can trigger compile | Resource likely unchanged | May need re-run | Re-evaluates packaged outputs |
| Delete a source file | Incremental state may trigger rebuild | Not directly affected | Tests can fail | Use `clean` to reliably remove stale classes |
| Change compiler/plugin config | Re-evaluates compiler options | Depends on settings | Depends on test runner | Depends on JAR inputs |
| Switch JDK/toolchain | Needs bytecode/compiler state check | Likely unchanged | Test JVM differs | Packaging details may differ |

**Do not treat this table as literal log output across every environment.** It predicts plugin responsibilities and checkpoints; exact implementation, plugin version, and timestamps affect outcomes.

### 12.1. Scenario: Comment-Only Edit Changing No Behavior

Add only a comment inside `BuildMessage.java`:

~~~java
// Keep the public API stable across the experiment.
~~~

This is a **code snippet** placed legally inside the class, not a standalone file. Adding the comment changes the source file's timestamp and content; Compiler Plugin with `useIncrementalCompilation=true` may recompile the module even though bytecode behavior is unchanged.

Then run:

~~~bash
mvn -B -ntp verify
java -cp target/classes com.example.build.App
~~~

Stdout remains:

~~~text
MAVEN=42 | resource-ok
~~~

Rebuilding after a source edit is not a sign of a broken cache; the extension is not even enabled in Experiments A/B.

### 12.2. Scenario: Resource Changes While Code Does Not

Change `src/main/resources/status.txt` from `resource-ok` to:

~~~text
resource-updated
~~~

Keeping the old assertions causes `includesResource()` and `rendersExpectedOutput()` **to fail** against the old expected strings. To validate an intentional change, update the assertions correspondingly:

~~~java
assertEquals("resource-updated", App.status());

assertEquals("MAVEN=42 | resource-updated",
        App.render());
~~~

These two statements are **replacements inside the two existing test methods**, not a new file. Once `verify` passes after the update, `App`'s stdout is:

~~~text
MAVEN=42 | resource-updated
~~~

**Never delete assertions to force a green build.** This experiment demonstrates Resources Plugin propagating updated content into `target/classes` and the archive, while test suites catch resource drift.

Before moving to the cache extension experiment, revert sources, resources, and tests back to the **baseline** from section 10 so the input key starts cleanly.

## 13. Experiment C: Enabling Maven Build Cache Extension 1.3.0

This is an **additional configuration**, absent from the baseline `pom.xml`.

Create `.mvn/extensions.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<extensions>
    <extension>
        <groupId>org.apache.maven.extensions</groupId>
        <artifactId>maven-build-cache-extension</artifactId>
        <version>1.3.0</version>
    </extension>
</extensions>
~~~

Maven 3.9+ loads/initializes the extension at the start of the invocation. Declaring `.mvn/extensions.xml` uses the **Maven core extension mechanism**, not a `<plugin>` under `<build><plugins>`.

**Do not blindly drop this extension into a production project merely because it looks fast.** Thoroughly test build inputs, outputs, and side effects, and keep a rollback toggle.

### 13.1. First Run to Populate a Cache Entry

In the reverted baseline demo project:

~~~bash
mvn -B -ntp clean verify
~~~

Inspect logs mentioning `maven-build-cache-extension`, cache key, cache lookup, build execution, and save/store. The first run is typically a miss (unless a matching entry exists), so Maven runs plugins normally and the cache stores output metadata.

**Never assume the first run is always a miss:** an existing local or remote cache entry from an earlier test could cause a hit right away.

### 13.2. Re-Running with Identical Inputs

~~~bash
mvn -B -ntp clean verify
~~~

In a properly configured environment, the extension computes the identical input key and **restores results** from the stored entry. That is a **module-level cache hit**; goals may be skipped rather than actually executed per policy, instead of each plugin checking timestamps like the baseline.

Observe:
- Cache hit, lookup result, restored artifact, and build metadata logs.
- POM/dependency/source fingerprints in build metadata.
- Availability of the JAR and compiled outputs per configuration.
- Verification of app execution and tests/provenance in a separate clean uncached validation.
- If `target/classes` is not restored by your configuration, do not expect `java -cp target/classes` to always work after a cache hit; the JAR artifact may be restored without restoring the classes directory.

**Key point:** extension documentation explicitly notes **partial restoration**. If IDEs or downstream tools need `target/classes`, inspect output/cache configuration carefully. Never equate "restored JAR" with "every intermediate file under `target/` was restored."

### 13.3. Disabling the Cache Without Deleting Configuration

Use:

~~~bash
mvn -B -ntp -Dmaven.build.cache.enabled=false clean verify
~~~

This option **disables Maven Build Cache Extension** for the invocation (even when the extension is loaded). It **does not disable** Compiler Plugin's `useIncrementalCompilation`, does not clear Maven's dependency cache, and does not skip Surefire tests.

This is a critical baseline when separating "plugin incrementality" from "extension output reuse."

### 13.4. `skipCache` vs. `skipSave`

The extension provides properties:

~~~bash
mvn -B -ntp -Dmaven.build.cache.skipCache=true clean verify
~~~

Used to **skip reading/restoring cached entries**, while still allowing saving results after the build.

~~~bash
mvn -B -ntp -Dmaven.build.cache.skipSave=true clean verify
~~~

Used to **avoid saving a new cache entry**, while still allowing reading an existing valid entry.

`enabled=false` turns off the cache mechanism; `skipCache=true` disables cache reads; `skipSave=true` disables cache writes. These three flags **are not interchangeable**.

Caution: Never use cache properties to bypass test failures. When forcing tests on a different JDK, disable cache reads or ensure the cache key models JDK/toolchain/environment differences and verify test execution per CI policy.

## 14. `maven.build.cache.cacheCompile` Is Not Compiler Plugin Incrementality

Maven Build Cache Extension 1.3.0 also provides:

~~~bash
mvn -B -ntp -Dmaven.build.cache.cacheCompile=false compile
~~~

Per extension docs, `cacheCompile` defaults to **`true`**: it can save/restore outputs for compile-only builds (`compile`, `test-compile`) in addition to `package` and later phases. Setting `cacheCompile=false` restricts caching to builds reaching `package` or beyond.

**This is an extension phase-caching policy**, not:

~~~xml
<useIncrementalCompilation>false</useIncrementalCompilation>
~~~

on the Maven Compiler Plugin.

| Setting | Owning Tool | Effect |
| --- | --- | --- |
| `maven.compiler.useIncrementalCompilation` | Compiler Plugin 3.x | Controls recompilation when the goal actually runs |
| `maven.build.cache.cacheCompile` | Build Cache Extension | Enables saving/hitting cache for compile-only builds |
| `maven.build.cache.enabled` | Build Cache Extension | Turns the cache extension on/off |
| `maven.build.cache.skipCache` | Build Cache Extension | Blocks reading cache on this invocation |
| `maven.build.cache.skipSave` | Build Cache Extension | Blocks saving cache on this invocation |
| `maven.jar.forceCreation` | JAR Plugin | Whether to rebuild archive when inputs/output appear unchanged |
| `changeDetection` | Resources Plugin | Strategy deciding when to overwrite output resources |

Even though these property names all use words like "cache," "incremental," or "skip," their meanings differ sharply. Read the exact owning plugin's docs before changing them.

## 15. Cache Keys: Why Must They Cover Every Output-Affecting Input?

A cache-correct build output must be a **function of all tracked inputs**:

~~~text
BuildResult = f(
  source code,
  resources,
  POM + effective profiles,
  dependencies + plugin versions,
  annotation processors,
  compiler options,
  JDK/toolchain characteristics,
  generated-source inputs,
  relevant environment/configuration,
  ...
)
~~~

If the cache key omits an input that genuinely changes the output, it can **falsely hit**, serving a stale artifact and producing a false green CI run.

Examples:
- A code generator reads a `schema.yaml` outside the source tree tracked by the extension.
- Resource filtering reads `API_BASE_URL` from the environment, yet the key does not capture that variable.
- A plugin reads a config under `../shared/` not declared as an input.
- A build script embeds Git metadata or timestamps outside tracked inputs.
- JDK 17 and JDK 21 produce differing compiler/tooling behavior while the cache key does not distinguish them per policy.
- Code generation calls a non-deterministic network endpoint or service.
- Active CI profiles differ from local builds even with identical POM files.

Extension documentation recommends auditing **source selectors, plugin parameters, generated files, project model, and exclusions**, then validating build outputs. Never roll out a shared remote cache organization-wide without controlled hit/miss correctness tests.

### 15.1. Sensitive Data Must Never Enter the Output Cache

If a resource-filtering plugin accidentally bakes a token into generated configs or JARs, caching that output can **prolong and distribute the secret leak**. Build caches store copyable artifacts; never embed:
- private signing keys,
- deploy tokens,
- environment dumps,
- secrets from `settings.xml`,
- credentials inside generated resources.

Separate signing/deployment side effects from cacheable pure builds, or configure execution controls and protected CI jobs accordingly. Never grant remote cache write permissions to untrusted PR jobs if protected release builds read from that cache.

## 16. Cached and Restored Outputs Are Not "Everything in `target`" by Default

Maven Build Cache Extension handles **standard build artifacts**, attached outputs, and configured output categories.

Items to consider:
- Project JAR/WAR.
- Generated sources.
- Compiled `classes`/`test-classes`.
- Code-generated descriptors.
- Reports and intermediate files.
- Metadata describing build state.

Extension 1.3.0 provides `attachedOutputs` to specify additional output directories to cache, and `restoreOnDiskArtifacts` to govern restoring artifacts into `target`. **There is no guarantee every file emitted by every plugin gets saved and restored.**

Projects relying on IDEs reading `target/classes` directly may encounter gaps: extension documentation warns IDEs against relying on partially restored Maven build-cache folders unless configured appropriately.

### 16.1. Adding Output Directories: Only Once You Understand the Data

A `maven-build-cache-config.xml` snippet can look like:

~~~xml
<configuration>
    <attachedOutputs>
        <dirNames>
            <dirName>classes</dirName>
            <dirName>test-classes</dirName>
        </dirNames>
    </attachedOutputs>
</configuration>
~~~

This is a **fragment inside `<cache>` configuration**, not a standalone runnable XML file. Extension docs use `attachedOutputs` to specify output directories requiring restoration in scenarios like forked lifecycles.

If an output directory holds sensitive or non-deterministic files, audit it before caching. Never blindly add the entire `target/` tree, as it can capture secrets, logs, partial intermediates, and unshareable state.

## 17. Single-Goal and Forked Lifecycles: Do Not Assume Every Command Is Cached

Per extension 1.3.0 documentation:

- Directly invoked goals belonging to a **real default lifecycle phase** after `clean`, such as `mvn compiler:compile`, can be cached at their corresponding phase.
- Goals without a default lifecycle phase, such as `exec:java` or `jetty:run`, may **not be cached like a normal build**.
- Mixed invocations like `mvn package dependency:tree` are typically run normally per policy.
- Forked lifecycles where a goal triggers prerequisite compilation can restore prerequisite phases in supported builder modes.

Thus, benchmarks of:

~~~bash
mvn compiler:compile
mvn exec:java
mvn package dependency:tree
~~~

do not necessarily share the same cache hit/miss semantics. For objective comparisons, hold **the exact Maven command**, phase, and configuration constant when toggling the extension.

Never take a timing from `mvn compiler:compile` and claim it represents `mvn clean verify` with full tests and packaging.

## 18. CI: Build-Output Caching and Maven Dependency Caching Are Two Separate Steps

A CI workflow may look like:

~~~text
Checkout source
    |
    v
Setup JDK 17 / Maven 3.9+
    |
    +-- warm dependency cache (~/.m2/repository)
    |
    v
mvn -B -ntp clean verify
    |
    +-- per-plugin incremental behavior
    |
    +-- optional Maven Build Cache Extension:
          input-key calculation -> local/remote hit/restore
    |
    v
Collect JUnit reports and artifact metadata
~~~

**Without** `.mvn/extensions.xml` or an equivalent extension activation, caching Maven dependencies in CI **does not create a build-output cache**.

With only a local extension cache on an **ephemeral CI runner**, each job loses the cache after teardown; sharing across runs requires a remote cache/storage backend with proper authentication and policies.

### 18.1. Easily Confused Cache Types

| Mechanism | Example | What It Targets |
| --- | --- | --- |
| CI dependency cache | `actions/setup-java` `cache: maven` | Maven local repository dependencies |
| CI filesystem cache of `target/` | Manual archive/restore of `target` dirs | Unsafe by default; requires state validation |
| Maven Build Cache Extension | `.mvn/extensions.xml` 1.3.0 | Input-keyed build outputs |
| Compiler Plugin incrementality | `useIncrementalCompilation=true` | Compile work using local state |
| IDE native compilation cache | IntelliJ/Eclipse incremental builder | IDE outputs/caches, not standard Maven lifecycle |
| Docker layer cache | Dockerfile `RUN mvn ...` | Image layers keyed by Docker build inputs |
| Remote binary repository | Maven Central/Nexus/Artifactory | Artifact distribution / dependency resolution |

Do not cite a "GitHub Actions cache hit" as proof that `mvn verify` was short-circuited by Maven Build Cache Extension. GitHub Actions may merely have restored `.m2` dependencies while every plugin still executed.

## 19. Multi-Module Builds: Caching and Reactor Selection Optimize Differently

Suppose a Reactor:

~~~text
root/pom.xml
├── api/
├── core/
├── service/
├── web/
└── integration-tests/
~~~

Using Maven Reactor selection:

~~~bash
mvn -B -ntp -pl :service -am verify
~~~

- `-pl :service`: selects the `service` module.
- `-am`: **also makes** upstream Reactor modules that `service` depends on.
- `verify`: runs the lifecycle for the selected project set.

This **reduces the scope of modules built**, and does not generate an output cache.

Maven Build Cache Extension can use input fingerprints to reuse outputs for **unchanged modules** when building the full Reactor. Correctness still depends on:
- Module dependency graph.
- Parent, BOM, and `pluginManagement`.
- Profiles altering the module set.
- Resource/codegen inputs outside a module.
- Plugin side effects.
- Whether downstream modules can avoid rebuilding when upstream internals change.

**Editing one source file in `core` can affect `service` and `web`**, without necessarily affecting `api`; the cache extension must model dependency inputs and keys accurately. Individual Compiler Plugins still govern recompilation whenever a goal executes.

### 19.1. `-T` Is Not Incremental

~~~bash
mvn -T 1C -B -ntp verify
~~~

`-T 1C` attempts parallel Reactor builds scaled by detected cores to leverage concurrency. It **does not imply** any goal or module was skipped or cache-hit. Use parallel builds only when plugins are thread-safe and test/integration environments are isolated.

Never combine speedups from `-T` with compiler incrementality or output caching in a single unseparated benchmark table.

## 20. Designing a Fair Benchmark

When testing performance, define clean scenarios:

| Case | Extension | Command | Workspace | Objective |
| --- | --- | --- | --- | --- |
| A1 | Off | `clean verify` | Clean | Full baseline |
| A2 | Off | `verify` | Warm `target` | Per-plugin incremental / no-op |
| B1 | Off | `verify` after source edit | Warm `target` | Compiler change detection |
| B2 | Off | `verify` after resource edit | Warm `target` | Resources + tests/packaging |
| C1 | On | `clean verify` | Unpopulated cache | Populate cache |
| C2 | On | `clean verify` same inputs | Populated cache | Verify restore / hit |
| C3 | On, `skipCache` | `clean verify` | Read bypassed | Compare rebuild outputs |
| C4 | On, `skipSave` | `clean verify` | Read if cached | Isolate cache writes |
| D1 | On | `clean verify` after input edit | Stale entry in cache | Must miss/invalidate properly |
| E1 | Off | `clean verify` after input edit | Clean | Golden correctness reference |

For fair comparison:
1. Keep JDK vendor/patch and Maven/plugin versions fixed.
2. Hold source revision and dependency resolution constant.
3. Avoid concurrent builds during measurements.
4. Warm the dependency cache beforehand and measure download time separately.
5. Repeat each case multiple times and report median/distribution instead of a single number.
6. Archive logs from Compiler, JAR, Resources, and Cache Extension.
7. Verify JUnit test counts and exceptions, not just exit code.
8. Compare artifact checksums/behavior where meaningful and reproducibility configs allow.
9. Never change output timestamps, profiles, JDK, or env without logging it.
10. Distinguish local cache latency from remote cache latency.

Build times vary by CPU, disk, OS, JVM warmup, network, antivirus, and test workloads. **Never invent claims like "10x faster"** without measuring on the target project/CI.

### 20.1. Simple Timing Commands

POSIX shell:

~~~bash
time mvn -B -ntp clean verify
~~~

PowerShell:

~~~powershell
Measure-Command { mvn -B -ntp clean verify }
~~~

`Measure-Command` reports duration, yet in PowerShell you must still inspect Maven's exit code in the same workflow so a failed build is never recorded as a passing benchmark. Production benchmarks should archive logs, timestamps, and JUnit reports per run.

## 21. Identifying Real Cache Hits and Misses via Logs and Metadata

Inspect signals in order:

1. `.mvn/extensions.xml` specifies the configured cache extension version.
2. Maven logs show extension initialization and reading cache config.
3. The build logs module cache keys and lookup results.
4. Matching entries are restored or Maven Core executes goals.
5. Which modules hit/missed and why.
6. Whether a new cache entry was saved after a successful miss.
7. Whether required artifacts, classes, and reports were restored.
8. Whether outputs match a clean uncached build.
9. Whether JUnit test evidence satisfies policy.
10. Whether caching used remote storage or local only.

Extension documentation notes you can inspect `buildinfo.xml` inside the cache repository (typically `build-cache` beside local `repository`), along with `cache-report.xml` and `diff-*.xml` for diagnostics.

If **no cache-related logs appear**, never claim a "cache hit." The extension may not have loaded, no entry existed, config failed to apply, or the command fell outside cacheable scope.

If Compiler Plugin prints `Nothing to compile` without the extension loaded, that is a **plugin no-op**, not a "cached build."

## 22. Cache Invalidation: Changes That Must Be Verified

Run controlled checks on:

- Editing Java source while keeping tests valid.
- Editing resource content.
- Editing JUnit test source.
- Changing a dependency version in the POM.
- Changing compiler options or `maven.compiler.release`.
- Switching active profiles.
- Changing an input file for an annotation processor or code generator.
- Changing an external config file outside the module (if consumed by codegen).
- Switching Java toolchain/JDK (if affecting outputs or runtime tests).
- Changing an environment variable that build outputs genuinely depend on.

For each case:
1. Expect a **cache miss** or recomputation whenever the changed input affects outputs.
2. Run the cache-enabled build.
3. Run a clean uncached build as reference.
4. Verify artifact contents/behavior and test outputs.
5. On a false hit, fix input selectors or plugin parameter reconciliation, or disable caching for that module/plugin until resolved.
6. Never "fix" false hits by hardcoding a cache key that changes on every run; that ruins hit rate while hiding broken modeling.

Caching is valuable when it **hits accurately**, not when it hits indiscriminately at all costs.

## 23. Plugins with Side Effects Must Not Be Blindly Skipped

Some goals perform **actions beyond pure build outputs**:

- `maven-deploy-plugin`: publishes artifacts to a remote repository.
- `maven-install-plugin:install`: installs artifacts into the local Maven repository.
- Signing, credential, and attestation goals.
- Database schema migrations.
- Notification and report publishing.
- Contract tests depending on external server state.
- Compliance scans governed by "run per commit/day" policies.
- Code-generation goals writing paths outside `target/`.

If the build cache skips a side-effecting goal required to execute every time, a build can pass green while the release went unpublished, the local repo stayed stale, or security checks went unupdated.

Maven Build Cache Extension supports **execution-control rules and always-run plugin lists** (such as `maven.build.cache.alwaysRunPlugins`) alongside output restore settings. Configure them per plugin/version with thorough security review rather than assuming `deploy` automatically runs after a cache hit.

**Release principle:** separate cacheable verification from privileged signing/publishing steps, or explicitly configure always-run rules for mandatory goals. Either way, test end-to-end in staging before trusting production caches.

## 24. CI Reproducibility: Identical Inputs Must Yield Equivalent Outputs

Build caching relies on input fingerprints. If a build is non-deterministic:
- Archive timestamps vary.
- Generated sources embed current timestamps.
- Compiler flags or JDKs differ.
- Resource files embed machine-specific paths.
- Tests depend on timezone or locale.
- Remote SNAPSHOT dependencies mutate.
- Tests hit an external database with mutable state.

then restoring old outputs may no longer match reality.

A trustworthy pipeline should:
- Pin JDK, Maven, and plugin versions.
- Avoid dynamic dependency versions and govern SNAPSHOT update policies.
- Use `project.build.outputTimestamp` when reproducible JARs are needed.
- Avoid reading hidden environment state during output generation unless modeled.
- Separate test side effects from pure build outputs.
- Protect secrets and cache artifact access.
- Maintain a sufficiently frequent clean uncached verification lane.
- Version cache schemas/keys whenever toolchains upgrade.
- Maintain an invalidation/quarantine procedure when bad cache entries are discovered.

Reproducibility is what makes **cache sharing reliable**—it does not appear automatically simply by adding the extension.

## 25. Remote Caching in CI: Access Control and Integrity

When sharing a remote cache over HTTP/storage:
1. Use approved endpoints and TLS.
2. Separate read vs. write credentials; never allow untrusted PRs to poison trusted release caches.
3. Scope cache namespaces by project, branch, or trust boundary as needed.
4. Protect metadata and artifacts against tampering.
5. Keep secrets out of cached outputs and logs.
6. Never let a cache hit from an untrusted source replace protected signing or security gates.
7. Verify cache compatibility across JDK, vendor, OS, and config variations.
8. Enforce retention and size quotas.
9. Monitor hit rates, miss reasons, and network overhead.
10. Keep an immediate kill switch to disable caching during incidents.

**A remote cache is not a Maven artifact release repository.** Build caches can evict or mutate entries, whereas release repositories require strict GAV, immutability, ACLs, and auditing. Never distribute libraries to consumers directly out of a raw build-cache directory.

## 26. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Compiler printing `Nothing to compile` is a cache hit" | Usually Compiler Plugin skipping compilation from local state |
| "`-DskipTests` is incremental testing" | It skips verification without proving correctness |
| "Caching `.m2` in GitHub Actions gives build-output caching" | Normally caches only dependencies and plugins |
| "`mvn clean` wipes all caches" | Clean deletes build outputs per Clean Plugin; extension and dependency caches remain |
| "Cache hit means every file in `target` was restored" | Extension restores bounded outputs / configured `attachedOutputs` |
| "Resources Plugin content checks are a full build cache" | Only compares resource files inside that plugin |
| "JAR Plugin skipping repackaging means Compiler didn't run" | Each goal acts independently |
| "`useIncrementalCompilation=true` compiles only the single edited file" | In Compiler 3.x with `javac`, source/dep edits can recompile the whole module |
| "`useIncrementalCompilation=false` is always faster and safe" | Timestamp-only mode can leave dependent classes stale |
| "No source edits means output cannot change" | POMs, dependencies, env, codegen, and toolchains can alter output |
| "Cache works only at `package`" | Extension 1.3.0 can cache compile-only builds per `cacheCompile` |
| "Every Maven goal is cached" | Cache policies bound phases, goals, mixed, and forked invocations |
| "Having a remote cache lets us skip security tests" | No; policy must enforce checks at trust boundaries |
| "A cache hit always saves time" | Hashing, network, and restore overhead can outweigh small builds |
| "Parallel `-T` is incremental" | It is a concurrency optimization |
| "Maven Reactor `-pl -am` is a build cache" | It narrows module scope without storing/restoring outputs |
| "Identical output means the key is definitely right" | Must test changed inputs, especially hidden env and codegen inputs |
| "Green cached build proves tests just ran" | Test outcomes might be restored; policy and evidence still apply |
| "Build cache holds artifacts so we can publish directly from it" | Cache lifecycle differs from a release repository |
| "Clearing the cache fixes every bug" | Clearing aids diagnosis, yet you must fix missing inputs or toolchain drift |

## 27. Troubleshooting by Symptom

### 27.1. `mvn verify` Recompiles Every File When Only One Java Source Changed

First check Compiler Plugin 3.x `useIncrementalCompilation=true` and dependency/source change detection. **This can be expected behavior.** For very large modules, consider cleaner module boundaries, codegen separation, and architecture rather than blindly flipping to timestamp-only mode.

### 27.2. `mvn verify` Skips Recompiling and Runtime Calls a Deleted Method

Suspect stale `.class` files. Check `useIncrementalCompilation=false`, IDE compiler vs. Maven output, classpaths from other modules, or stale JARs in the local repo. Run `clean verify` with cache reads disabled, inspect `NoSuchMethodError` / classloading, and check `dependency:tree`.

### 27.3. `mvn clean verify` Is Still Very Fast After Enabling the Extension

Check cache logs. If the extension reports hit/restore, that is output caching. Otherwise, the project may simply be small, repositories warm, CPU/I/O different, or tests did not run fully. Inspect JUnit reports and output freshness, not just elapsed seconds.

### 27.4. Second `mvn clean verify` Still Rebuilds Everything Despite Active Extension

The cache key may be changing, entries may fail to save, inputs may embed timestamps/random data, selectors may include noisy paths, config may not be loading, side-effecting goals may mark the module uncacheable, JDK/env may drift, or the remote cache may be unreachable.

Inspect `buildinfo.xml`, `cache-report.xml`, `diff-*.xml`, module logs, and cache-affecting plugin parameters.

### 27.5. Edited a Resource Yet the Cache Returned the Old JAR

This is a correctness incident. Temporarily disable cache reads for the module/job, run clean uncached, verify whether the resource participates in the input key, check whether resource filtering reads hidden env vars, and inspect packaged outputs. Never publish artifacts from a suspect cache.

### 27.6. CI Unit Tests Did Not Run After a Cache Hit

Check cache execution-control policy: are test results allowed to be reused, or must tests run on every job? If release gates require fresh execution, configure always-run or a dedicated uncached test lane and verify real reports. Never report cached "tests run" counts without clear provenance.

### 27.7. IDE Cannot Find Classes Even Though Maven Reported a Cache Hit

The extension uses partial restoration; the IDE may need native compilation or `attachedOutputs` configured to restore class directories. Check `target/classes` and IntelliJ/Eclipse build directories rather than assuming a cached JAR populates the entire IDE output tree.

### 27.8. `-Dmaven.build.cache.enabled=false` Still Shows Compiler No-Op

That is **normal** because the cache extension and Compiler Plugin incrementality are independent mechanisms. Without `clean`, unchanged sources/outputs still allow the compiler to skip work.

### 27.9. Test Fails When Editing the Resource in the Lab

If `status.txt` changed while assertions still expect `resource-ok`, failing is **correct**. Update expected values to match the new contract and re-run—never skip tests just to "capture a benchmark."

### 27.10. Switched JDK Version Yet Build Cache Still Hits

If build outputs or JUnit runtime genuinely depend on the JDK version, cache policy must model the toolchain/JDK as a critical input or isolate cache namespaces. Validate with clean uncached builds on each JDK rather than assuming cross-JDK hits guarantee portable artifacts.

## 28. Checklist Before Enabling Caching in a Large Project

1. Distinguish dependency caching, per-plugin incrementality, and build output caching.
2. Pin Maven, JDK, Compiler, Resources, JAR, and Surefire versions.
3. Verify `clean verify` passes cleanly before optimizing.
4. Read incremental parameter docs for the **exact plugin version**.
5. Keep Compiler 3.x in safe mode before benchmarking.
6. Never use `-DskipTests` in place of caching.
7. Consider `forceCreation=true` only when real JAR post-processing exists.
8. Choose Resources Plugin `changeDetection` aligned with content and filtering semantics.
9. Separate warm-target benchmarks from cold-target benchmarks.
10. Log plugin skips/no-ops separately from extension cache hits/misses.
11. Never rely solely on total build duration.
12. Fix JDK/compiler options and Maven profiles.
13. Pre-verify dependencies and plugin artifacts to reduce network noise before measuring.
14. Use only organization-approved versions of the extension.
15. Confirm `.mvn/extensions.xml` actually loads.
16. Use `maven.build.cache.enabled=false` for clean uncached baselines.
17. Test `skipCache` and `skipSave` deliberately for their exact semantics.
18. Audit inputs for code generation, annotation processors, and shared configs.
19. Verify whether JDK/toolchain differences invalidate cache keys correctly.
20. Never cache resources or JARs containing secrets.
21. Audit `attachedOutputs` so critical directories are not omitted.
22. Never blindly cache the entire unvetted `target` directory.
23. Guard plugin goals with external side effects.
24. Split signing/publishing from pure cacheable builds where appropriate.
25. Never let untrusted CI jobs write to trusted release remote caches.
26. Monitor cache hit rates and miss reasons.
27. Run uncached validation after edits to sources, resources, POMs, or env.
28. In Reactors, check downstream dependencies whenever upstream modules change.
29. Verify JUnit reports per job/JDK without reusing stale XML files.
30. Keep a fast way to disable caching and quarantine bad entries.
31. Confirm output artifacts with a runtime smoke test.
32. Never assume a cache hit solely from `Nothing to compile`.
33. Never confuse `-pl -am` or `-T` with build output caching.
34. Document CI policy and acceptable cache reuse boundaries.
35. Prioritize correctness and auditability over raw speed.

## 29. Self-Check Questions

**Q1.** If Compiler Plugin reports nothing to compile, was that a build cache hit?

**Answer:** Not necessarily. The plugin may have checked incremental state in `target` and skipped invoking `javac`.

**Q2.** Does Maven 3.x Compiler Plugin `useIncrementalCompilation=true` compile strictly the one edited source file?

**Answer:** Not necessarily. With `javac`, source or dependency changes can cause the plugin to recompile all module sources to keep internal dependencies consistent.

**Q3.** Why is `useIncrementalCompilation=false` risky?

**Answer:** It typically compiles only files newer than their `.class` files, missing dependent classes whose callers now link against changed APIs.

**Q4.** What does Resources Plugin 3.5.0 `changeDetection=content` do?

**Answer:** Avoids overwriting target resource files when content is identical; it is not a project-wide build-output cache.

**Q5.** What does JAR Plugin `forceCreation=false` mean?

**Answer:** The plugin may skip recreating the JAR if inputs/outputs appear unchanged; watch out for plugins that post-process the JAR.

**Q6.** Does Surefire skip JUnit tests automatically just because Compiler Plugin did a no-op?

**Answer:** Not by default; the `test` goal still runs tests during the lifecycle.

**Q7.** Does the Maven dependency cache restore `target/classes` after `clean`?

**Answer:** Not automatically. It primarily stores dependencies and artifacts by GAV.

**Q8.** How does Apache Maven Build Cache Extension differ from per-plugin incrementality?

**Answer:** It computes fingerprints/cache keys from build inputs and restores module outputs, rather than relying on each plugin's local workspace state.

**Q9.** Can `mvn clean verify` hit an output cache?

**Answer:** Yes, when the extension finds a matching entry and policy permits; `clean` does not delete the extension cache stored outside `target`.

**Q10.** Does `maven.build.cache.cacheCompile=false` turn off compiler incrementality?

**Answer:** No. It adjusts the extension's compile-phase caching policy.

**Q11.** How do `skipCache` and `skipSave` differ?

**Answer:** `skipCache` skips reading cached entries; `skipSave` skips writing new entries.

**Q12.** Does merely adding `.mvn/extensions.xml` share caches across CI agents?

**Answer:** No. Remote/shared caching must be explicitly configured and authorized.

**Q13.** Does a cache hit force Surefire tests to execute on the current run?

**Answer:** No. Depending on execution-control policy, test outcomes may be reused. Release gates must distinguish reused outcomes from fresh execution.

**Q14.** Why is a clean uncached baseline needed?

**Answer:** To compare artifacts/behavior and expose missing inputs in cache keys or stale outputs from incremental plugins.

**Q15.** Does editing a resource require recompiling Java sources?

**Answer:** Not necessarily; Resources Plugin handles resource files while Compiler Plugin checks sources and dependencies separately.

**Q16.** Are `-T` and `-pl -am` build-output caches?

**Answer:** No. They are parallel execution and Reactor module selection.

**Q17.** If a cache stores a token embedded in a generated resource, is that safe?

**Answer:** No. Caches store and propagate secrets; prevent secrets from entering artifacts and restrict cache access.

**Q18.** If you switch from JDK 17 to JDK 21 and get a cache hit, is that always valid?

**Answer:** You cannot assume so if the JDK/toolchain affects outputs or runtime tests. Model inputs properly and verify.

**Q19.** Why might one module in a Reactor hit while another misses?

**Answer:** Input fingerprints and dependency graphs differ; each module maintains its own build inputs and state.

**Q20.** What should take priority when speeding up a Maven build?

**Answer:** Correctness and reproducibility first; then profile hot paths, leverage plugin incrementality safely, and enable output caching only once the input/output model is verified.

## 30. Official Documentation

- [Apache Maven Compiler Plugin 3.15.0 — compiler:compile](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html)
- [Apache Maven Compiler Plugin — `useIncrementalCompilation`](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html#useIncrementalCompilation)
- [Apache Maven Compiler Plugin 4.x — `incrementalCompilation`](https://maven.apache.org/plugins/maven-compiler-plugin-4.x/compile-mojo.html)
- [Apache Maven Resources Plugin 3.5.0 — `resources:resources` and `changeDetection`](https://maven.apache.org/plugins/maven-resources-plugin/resources-mojo.html)
- [Apache Maven JAR Plugin 3.4.2 — `jar:jar` and `forceCreation`](https://maven.apache.org/plugins/maven-jar-plugin/jar-mojo.html)
- [Apache Maven Surefire Plugin — `surefire:test`](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html)
- [Apache Maven Build Cache Extension 1.3.0 — Getting Started](https://maven.apache.org/extensions/maven-build-cache-extension/)
- [Apache Maven Build Cache Extension — Concepts](https://maven.apache.org/extensions/maven-build-cache-extension/concepts.html)
- [Apache Maven Build Cache Extension — Usage](https://maven.apache.org/extensions/maven-build-cache-extension/usage.html)
- [Apache Maven Build Cache Extension — Parameters](https://maven.apache.org/extensions/maven-build-cache-extension/parameters.html)
- [Apache Maven Build Cache Extension — Configuration](https://maven.apache.org/extensions/maven-build-cache-extension/build-cache-config.html)
- [Apache Maven Build Cache Extension — Cache Performance](https://maven.apache.org/extensions/maven-build-cache-extension/performance.html)
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Local Repository](https://maven.apache.org/repositories/local.html)
- [JUnit 5 — User Guide](https://docs.junit.org/5.11.4/user-guide/)
