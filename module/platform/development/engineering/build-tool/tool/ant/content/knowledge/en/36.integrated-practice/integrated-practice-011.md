# Testing Incremental Builds, Clean Builds, and Reproducibility in Apache Ant

## 1. Objectives and Three Concepts to Distinguish

Apache Ant automates tasks such as compiling Java code, running tests, and packaging JARs. Even after `ant` runs successfully, a project still needs to answer three separate questions:

- **Incremental build:** When inputs are unchanged, does Ant avoid recompiling or repackaging? When a single file changes, are related outputs updated?
- **Clean build:** After deleting all generated outputs, can Ant rebuild the entire application from declared sources, dependencies, and configuration?
- **Reproducibility:** Do identical inputs and toolchains yield stable outputs? If byte-for-byte equivalence is required, do checksums match across two independent build runs?

These three properties **are not synonymous**. An incremental build can pass using leftover `.class` files even after source code was deleted. Conversely, two clean builds can both succeed while producing JAR files with different SHA-256 digests due to ZIP entry timestamps.

| Aspect | Observable Sign | Evidence |
|---|---|---|
| Incremental | Compiles fewer files when nothing changed | `javac` log, `.class` timestamps and checksums |
| Clean | Builds cleanly from empty outputs | `ant rebuild` succeeds from explicit inputs |
| Functional correctness | Application and tests behave properly | Exit codes, test results, running the JAR |
| Byte-for-byte reproducibility | Outputs from two runs are identical | SHA-256 digests or binary comparison |

This exercise uses **Apache Ant 1.10.x and JDK 17 or higher**, using only standard Ant tasks with no external dependencies. You will run experiments modifying sources, changing timestamps, deleting source files, running clean builds, and comparing checksums.

## 2. Incremental Mechanism of `<javac>` and Its Limits

Ant's `<javac>` task primarily compares **`.java` source timestamps against corresponding `.class` files** in `destdir`. When a class file is missing or older than its source, the compiler processes that source. If the class exists and appears newer, Ant generally skips compilation.

```text
src/main/java/demo/Greeting.java
               |
               v
build/classes/demo/Greeting.class
```

This mechanism has critical limitations:

1. **Deleting a source file does not automatically delete old class files.** `Greeting.class` can linger in the output directory and still get packaged.
2. **Full Java cross-file dependencies are not tracked automatically.** Changing a method signature in one class does not guarantee Ant recompiles every caller class.
3. **Timestamps are not file contents.** Running `touch` on a source file can trigger recompilation even if bytes are identical; editing contents while preserving timestamps can go undetected.
4. **Toolchain or classpath changes do not necessarily trigger full recompilation.** After upgrading JDKs, compiler options, plugins, or dependencies, verify with a clean build.
5. **One Java file can emit multiple outputs.** Nested/anonymous classes, annotation processors, and source generators break simple one-to-one filename mapping assumptions.

The `test` target may execute on every run even when `<javac>` compiles nothing; `<jar>` applies its own input/timestamp checks. Never infer that **a target ran** means **every task inside it redid its work**.

```mermaid
flowchart TD
    A["ant ci"] --> B["javac compares sources and classes"]
    B --> C{"Needs compilation?"}
    C -->|Yes| D["Compile affected sources"]
    C -->|No| E["Reuse existing outputs"]
    D --> F["Run smoke test"]
    E --> F
    F --> G{"Tests passed?"}
    G -->|No| H["BUILD FAILED"]
    G -->|Yes| I["Package JAR if needed"]
```

## 3. Creating the Ant Project Used Across All Experiments

Directory layout:

```text
ant-build-lab/
├── build.xml
└── src/
    ├── main/java/demo/
    │   ├── App.java
    │   └── Greeting.java
    └── test/java/demo/
        └── SmokeTest.java
```

After building, Ant creates:

```text
build/
├── classes/        # Application bytecode
├── test-classes/   # Smoke test bytecode
└── dist/
    └── app.jar
```

### 3.1. Complete `build.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-build-lab" default="ci" basedir=".">

    <property name="main.src" location="src/main/java"/>
    <property name="test.src" location="src/test/java"/>
    <property name="build.dir" location="build"/>
    <property name="main.classes" location="${build.dir}/classes"/>
    <property name="test.classes" location="${build.dir}/test-classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <target name="init">
        <mkdir dir="${main.classes}"/>
        <mkdir dir="${test.classes}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${main.src}"
               destdir="${main.classes}"
               encoding="UTF-8"
               release="17"
               includeantruntime="false"
               debug="true"/>
    </target>

    <target name="compile-test" depends="compile">
        <javac srcdir="${test.src}"
               destdir="${test.classes}"
               encoding="UTF-8"
               release="17"
               includeantruntime="false"
               debug="true">
            <classpath>
                <pathelement location="${main.classes}"/>
            </classpath>
        </javac>
    </target>

    <target name="test" depends="compile-test">
        <java classname="demo.SmokeTest"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${main.classes}"/>
                <pathelement location="${test.classes}"/>
            </classpath>
        </java>
    </target>

    <target name="package" depends="test">
        <jar destfile="${dist.dir}/app.jar"
             basedir="${main.classes}">
            <manifest>
                <attribute name="Main-Class" value="demo.App"/>
            </manifest>
        </jar>
    </target>

    <!-- Regular run: reuses existing outputs. -->
    <target name="ci" depends="package"/>

    <!-- Clean run: deletes outputs before running ci. -->
    <target name="rebuild" depends="clean,ci"/>

</project>
```

`rebuild` runs `clean` before `ci` because target dependencies are processed according to declaration order and dependency relationships. `clean` removes only `build/` created by this lab. `<javac>` specifies `encoding="UTF-8"` and `release="17"` to minimize compiler input discrepancies; `includeantruntime="false"` keeps Ant's internal libraries out of the compile classpath.

`failonerror="true"` ensures non-zero exit codes from the Java smoke test fail the build. When tests fail, `package` does not complete a new JAR build.

### 3.2. Main Sources

File `src/main/java/demo/Greeting.java`:

```java
package demo;

public final class Greeting {
    private Greeting() {}

    public static String message() {
        return "Hello from Ant";
    }
}
```

File `src/main/java/demo/App.java`:

```java
package demo;

public final class App {
    private App() {}

    public static String message() {
        return Greeting.message();
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

### 3.3. Smoke Test Without JUnit

File `src/test/java/demo/SmokeTest.java`:

```java
package demo;

public final class SmokeTest {
    private SmokeTest() {}

    public static void main(String[] args) {
        String expected = "Hello from Ant";
        String actual = App.message();
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Expected " + expected + " but was " + actual
            );
        }
        System.out.println("Smoke test passed");
    }
}
```

This checks exit-code-based build failure. In real-world projects, use JUnit/TestNG with structured test reports.

### 3.4. Tool Verification Commands

From the directory containing `build.xml`:

```bash
java -version
ant -version
ant -noinput -f build.xml -projecthelp
```

The machine needs a **JDK with a compiler**, not just a JRE. All following commands run from the `ant-build-lab/` root.

## 4. Experiment A — Initial Clean Build

Run:

```bash
ant -noinput -f build.xml rebuild
```

Order: `clean` removes `build/`; `init` creates output directories; `compile` builds both main classes; `compile-test` builds `SmokeTest.class`; `test` runs the check; `package` creates the JAR. Example log:

```text
clean:
init:
compile:
    [javac] Compiling 2 source files to .../build/classes
compile-test:
    [javac] Compiling 1 source file to .../build/test-classes
test:
     [java] Smoke test passed
package:
      [jar] Building jar: .../build/dist/app.jar
BUILD SUCCESSFUL
```

Target names, paths, and log wording vary slightly across Ant versions. Verify the deliverable:

```bash
java -jar build/dist/app.jar
jar tf build/dist/app.jar
```

The app should print `Hello from Ant`. The JAR contains `demo/App.class` and `demo/Greeting.class`, without `demo/SmokeTest.class` because test classes live in a separate output directory.

This serves as the **clean baseline** for subsequent experiments.

## 5. Experiment B — Re-Running Without Editing Any Source

Without editing any `.java` file, run:

```bash
ant -noinput -f build.xml ci
```

`ci` does not call `clean`, so `.class` files and the JAR from the prior run still exist. Because sources are no newer than their compiled classes, `<javac>` typically skips up-to-date compilation. `<jar>` may also skip rewriting the archive if no inputs are newer.

However, **tests still run** because `<java>` in this example does not cache test outcomes. That is intentional: skipping redundant compilation does not mean skipping verification.

Expected observation table:

| Step | Initial Clean Run | Unchanged `ci` Run |
|---|---|---|
| `init` | Creates directories | Usually already exist |
| `compile` | Compiles main sources | Usually skips compilation |
| `compile-test` | Compiles smoke test | Usually skips compilation |
| `test` | Runs | Still runs |
| `package` | Builds JAR | May reuse up-to-date JAR |

### 5.1. Measuring Modification Times and Checksums

On Linux with GNU `stat`:

```bash
stat -c '%y %n' build/classes/demo/*.class build/dist/app.jar
sha256sum build/classes/demo/*.class build/dist/app.jar
```

On PowerShell:

```powershell
Get-ChildItem .\build\classes\demo\*.class, .\build\dist\app.jar |
    Select-Object Name, Length, LastWriteTimeUtc

Get-ChildItem .\build\classes\demo\*.class, .\build\dist\app.jar |
    ForEach-Object {
        Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256
    }
```

Record results before and after the second `ant ci` run.

- **Timestamps** show whether a file was rewritten within the observation window, not whether bytes changed.
- **SHA-256** proves two snapshots are byte-identical, without explaining why.
- **Logs** show which files Ant chose to process, which should be cross-checked against actual output files.
- **Tests** verify behavioral assertions, not byte-for-byte archive equivalence.

If timestamps change within a time resolution too fine for the filesystem to distinguish, up-to-date checks can be hard to observe. Inspect actual on-disk timestamps rather than relying solely on command order.

## 6. Experiment C — Editing One Source and Running an Incremental Build

Open `src/main/java/demo/Greeting.java` and replace:

```java
return "Hello from Ant";
```

with:

```java
return "Hello from Ant v2";
```

Run:

```bash
ant -noinput -f build.xml ci
```

Now `Greeting.java` changed. Ant recompiles the affected file; `App.java` may be skipped because its source file is untouched and `message()`'s signature did not change.

**Smoke test intentionally fails:** `SmokeTest` still expects `Hello from Ant`. The log shows:

```text
Expected Hello from Ant but was Hello from Ant v2
BUILD FAILED
```

Because `package` depends on `test`, the pipeline does not complete a new JAR build. If `build/dist/app.jar` still sits on disk after the failure, it is **an artifact from the earlier passing run** and must not be shipped as new output.

Next, update `src/test/java/demo/SmokeTest.java`:

```java
String expected = "Hello from Ant v2";
```

Run:

```bash
ant -noinput -f build.xml ci
java -jar build/dist/app.jar
```

When passing, both tests and the app output `Hello from Ant v2`. Observe the logs to confirm Ant compiled `Greeting.java` and `SmokeTest.java` rather than unconditionally recompiling everything.

### 6.1. Changing Timestamp Without Changing Contents

Using `touch` on Linux/macOS:

```bash
touch src/main/java/demo/Greeting.java
ant -noinput -f build.xml ci
```

Ant may recompile `Greeting.java` even though its bytes are completely unchanged, because its timestamp is now newer than the class file.

On Windows PowerShell:

```powershell
(Get-Item .\src\main\java\demo\Greeting.java).LastWriteTimeUtc =
    [DateTime]::UtcNow
ant -noinput -f build.xml ci
```

Timestamp-based tracking makes Ant fast and simple, yet it does not track content hashes. When testing timestamp effects, measure both `LastWriteTimeUtc` and SHA-256.

## 7. Experiment D — Deleting a Source File While an Incremental Build Still Passes

This scenario vividly shows why periodic clean builds matter. **Practice in a recoverable copy/branch** so you do not lose unsaved work.

First restore all sources to a consistent state: `App.java` calls `Greeting.message()`, `Greeting.java` exists, and `SmokeTest.java` expects the matching string. Run:

```bash
ant -noinput -f build.xml rebuild
```

Next, delete only the **source file** `src/main/java/demo/Greeting.java`, leaving `build/` intact.

Linux/macOS:

```bash
rm src/main/java/demo/Greeting.java
ant -noinput -f build.xml ci
```

PowerShell:

```powershell
Remove-Item -LiteralPath .\src\main\java\demo\Greeting.java
ant -noinput -f build.xml ci
```

Because remaining sources are not newer than their classes, Ant skips invoking the compiler for them. The stale `build/classes/demo/Greeting.class` remains present. Previously compiled `App.class` and `SmokeTest.class` still resolve that class, so tests and JAR packaging **can continue to succeed** even though the repository no longer has complete source code.

Now force a build from scratch:

```bash
ant -noinput -f build.xml rebuild
```

`clean` deletes `Greeting.class`. The compiler must compile `App.java` from source, yet `Greeting` is gone, resulting in:

```text
cannot find symbol
  symbol:   variable Greeting
BUILD FAILED
```

Exact message details vary by JDK and source line.

> A passing incremental build proves the current workspace produces a result using existing outputs. A clean build verifies reproducibility from declared inputs without stale classes masking missing code.

Restore `Greeting.java` from Section 3, or from a saved commit if using Git:

```bash
git restore -- src/main/java/demo/Greeting.java
ant -noinput -f build.xml rebuild
```

**Never run `git restore` on files containing uncommitted changes you want to keep.** In exercises without Git, recreate the source file from the listing.

### 7.1. Variant with Deleted Resources

A `copy` target or generator can leave leftover files in `build/resources` after a source resource is deleted. If `jar` packages the whole output folder, deleted repository resources can still appear in incremental JARs.

Changes such as **renaming/deleting sources, deleting resources, swapping generators, upgrading JDKs, or changing dependencies** are all triggers for running a clean build.

## 8. Experiment E — Do Two Clean Builds Produce Identical Bytes?

So far you have verified **functional correctness** and basic incremental behavior. The next step is measuring **byte-for-byte reproducibility**.

`.class` files produced by the same compiler from identical inputs and flags typically have deterministic bytes. A JAR, however, is a **ZIP archive**: alongside class bytes, it embeds entry timestamps, entry ordering, compression metadata, and a manifest.

Consequently, you may observe:

- Two `App.class` files sharing identical SHA-256 digests.
- Two `Greeting.class` files sharing identical SHA-256 digests.
- Two `app.jar` files having differing SHA-256 digests due to archive metadata or resources.

This is not evidence of a broken test; they are two distinct evaluation criteria.

### 8.1. Locking Comparison Conditions

Before comparing, hold these factors constant:

| Input | Why Hold Constant |
|---|---|
| Sources, resources, and `build.xml` | Input byte differences alter outputs |
| JDK, Ant, compiler options | Compilers/packers may emit different metadata |
| Dependencies and classpath | Can alter bytecode or resources |
| Locale, timezone, charset | Affects certain generators and formatting |
| Embedded timestamps or versions | Current wall-clock time alters bytes |
| Compression tools and manifest config | ZIP/JAR entries carry their own metadata |

Compare **two clean builds in the same environment first**, before comparing across different runners or operating systems.

### 8.2. Bash Script Saving Two Clean Builds

Store evidence outside `build/` so `clean` does not erase it:

```bash
mkdir -p evidence/run-a evidence/run-b

ant -noinput -f build.xml rebuild
cp build/classes/demo/App.class evidence/run-a/App.class
cp build/classes/demo/Greeting.class evidence/run-a/Greeting.class
cp build/dist/app.jar evidence/run-a/app.jar

ant -noinput -f build.xml rebuild
cp build/classes/demo/App.class evidence/run-b/App.class
cp build/classes/demo/Greeting.class evidence/run-b/Greeting.class
cp build/dist/app.jar evidence/run-b/app.jar

sha256sum evidence/run-a/*.class evidence/run-b/*.class
sha256sum evidence/run-a/app.jar evidence/run-b/app.jar
```

To compare pairs byte-for-byte:

```bash
cmp evidence/run-a/App.class evidence/run-b/App.class
cmp evidence/run-a/Greeting.class evidence/run-b/Greeting.class
cmp evidence/run-a/app.jar evidence/run-b/app.jar
```

`cmp` prints nothing when files are identical and returns non-zero when they differ. Record each comparison result for accurate analysis.

### 8.3. Equivalent PowerShell Script

```powershell
New-Item -ItemType Directory -Force .\evidence\run-a, .\evidence\run-b | Out-Null

ant -noinput -f build.xml rebuild
Copy-Item .\build\classes\demo\App.class .\evidence\run-a\
Copy-Item .\build\classes\demo\Greeting.class .\evidence\run-a\
Copy-Item .\build\dist\app.jar .\evidence\run-a\

ant -noinput -f build.xml rebuild
Copy-Item .\build\classes\demo\App.class .\evidence\run-b\
Copy-Item .\build\classes\demo\Greeting.class .\evidence\run-b\
Copy-Item .\build\dist\app.jar .\evidence\run-b\

Get-FileHash .\evidence\run-a\*.class, .\evidence\run-b\*.class
Get-FileHash .\evidence\run-a\app.jar, .\evidence\run-b\app.jar
```

Compare matching filenames, e.g.:

```powershell
$hashA = (Get-FileHash .\evidence\run-a\App.class -Algorithm SHA256).Hash
$hashB = (Get-FileHash .\evidence\run-b\App.class -Algorithm SHA256).Hash
$hashA -eq $hashB
```

`True` indicates both `App.class` files match byte-for-byte per SHA-256. Repeat for `Greeting.class` and `app.jar`.

### 8.4. When JAR Hashes Differ

Inspect entry listings:

```bash
jar tf evidence/run-a/app.jar
jar tf evidence/run-b/app.jar
```

If entry lists match, extract each archive into **a separate directory** and compare extracted entry contents. Never extract two archives over each other into the same folder.

| Cause | Output Portion That Changes |
|---|---|
| Timestamps on `.class`/resources | JAR entry timestamps |
| Packaging order | ZIP entry ordering |
| Manifest with build time/hostname | `META-INF/MANIFEST.MF` |
| Generator calling `Instant.now()` | Generated resource bytes |
| Differing encoding, locale, or line endings | Text file bytes |
| Differing JDK, Ant, or compression algorithm | Bytecode, metadata, or compressed bytes |

If **byte-identical JARs** are required, configure normalized entry timestamps, deterministic packaging order, clean manifests, and deterministic resource generation. Some Ant versions provide attributes to pin timestamps in packaging tasks; verify exact support in your toolchain version.

The `SOURCE_DATE_EPOCH` environment variable is a convention in some build systems, yet **does not automatically make every Ant task honor it**. Both generators and packaging tasks must be explicitly configured. Running `ant clean` twice alone does not guarantee matching JAR SHA-256 hashes.

## 9. Experiment F — Intentionally Varying the Environment

Once you have a baseline, vary **one factor at a time** to see which outputs are affected:

| Varied Factor | How to Test | What to Observe |
|---|---|---|
| JDK | Clean build on two supported JDKs | Bytecode, warnings, test behavior |
| Encoding | Use Vietnamese sources and switch read charset | Text bytes, compiler/parser errors |
| Locale | Format numbers/dates under two locales | Rendered strings |
| Timezone | Format one `Instant` in different zones | Time strings |
| Line endings | Generate LF vs. CRLF text | SHA-256 of text and JARs containing text |
| Dependency | Change a managed library version | Classpath, tests, runtime behavior |
| Build time | Embed current wall-clock time in generated file | Artifact bytes change |
| Deleted files | Keep outputs vs. clean build | Detects stale outputs |

Code snippet illustrating time-dependent output:

```java
import java.time.ZonedDateTime;

String generatedAt = ZonedDateTime.now().toString();
```

If written into a packaged resource or manifest, two builds will produce different bytes. **Pinning the timezone does not pin the current instant.** If an artifact needs a timestamp, supply a deterministic timestamp as an explicit input and reuse that value when comparing.

Do not confuse **console log** differences with **artifact** differences: logs include elapsed durations, absolute paths, and timestamps; differing logs do not prove JARs differ. Conversely, `BUILD SUCCESSFUL` on two runs does not prove two JARs are byte-identical.

## 10. Designing Targets for Fast Builds and Clean Builds

An Ant project should expose two clear workflows:

- `ant ci` or `ant package` reuses existing outputs during development for fast feedback.
- `ant rebuild` or `ant clean ci` builds from empty outputs for release verification and critical CI checks.

Ant lets you pass multiple targets in one invocation:

```bash
ant -noinput -f build.xml clean ci
```

In this exercise's `build.xml`, that is functionally equivalent to `ant rebuild`. When authoring composite targets, keep dependency ordering explicit.

### 10.1. Keep `clean` Scope Narrow

In the example:

```xml
<property name="build.dir" location="build"/>

<target name="clean">
    <delete dir="${build.dir}"/>
</target>
```

It deletes only outputs created by this exercise. Never write:

```xml
<!-- Dangerous scope: may delete files outside output directories. -->
<delete dir=".."/>
```

In multi-module projects or builds writing outside the repository, clearly define output directory ownership. Avoid deleting user data, sources, or dependency caches outside `clean`'s scope merely to force recompilation.

### 10.2. Generated Files Need Explicit Dependency Rules

Beyond `.java` files, real builds include annotation processors, code generators, resource filters, and custom tasks. For each step, define:

1. **Inputs:** sources, templates, schemas, dependencies, configuration.
2. **Outputs:** generated sources/classes/resources, reports, JARs/ZIPs.
3. **Mapping:** which input change invalidates which output?
4. **Cleanup:** when an input disappears, how is its stale output removed?

Ant's `<uptodate>` and `<dependset>` tasks support timestamp-based checks for custom steps. Those rules must cover all real inputs and outputs; never rely on timestamps when a generator's inputs are untracked.

## 11. Testing in Jenkins and GitHub Actions

| Job Type | Appropriate Command | Purpose |
|---|---|---|
| Developer build | `ant ci` | Fast feedback |
| CI on fresh runner | `ant rebuild` | Build from clean state |
| CI on workspace-reusing agent | `ant rebuild` | Prevent previous job outputs from masking bugs |
| Incremental check | `rebuild` then `ci` with unchanged sources | Observe whether compilation is skipped |
| Reproducibility check | Two `rebuild`s saved to separate dirs | Compare SHA-256 digests |

### 11.1. Sample Jenkinsfile

Assuming a Linux agent labeled `java-ant` with matching JDK/Ant installed:

```groovy
pipeline {
    agent { label 'java-ant' }

    options {
        timeout(time: 20, unit: 'MINUTES')
    }

    stages {
        stage('Toolchain') {
            steps {
                sh 'java -version'
                sh 'ant -version'
            }
        }

        stage('Clean build and test') {
            steps {
                sh 'ant -noinput -f build.xml rebuild'
            }
        }

        stage('Incremental run') {
            steps {
                sh 'ant -noinput -f build.xml ci'
            }
        }
    }

    post {
        success {
            archiveArtifacts artifacts: 'build/dist/*.jar',
                             fingerprint: true
        }
    }
}
```

A passing second stage **does not automatically prove** zero unnecessary compilation occurred. Automating that verification requires checking logs or inspecting output timestamps/hashes explicitly.

### 11.2. Sample GitHub Actions Workflow

File `.github/workflows/ant-build-lab.yml`:

```yaml
name: Ant build experiments

on:
  push:
  pull_request:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  ant-check:
    runs-on: ubuntu-24.04
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant

      - name: Show tool versions
        run: |
          java -version
          ant -version

      - name: Clean build and test
        run: ant -noinput -f build.xml rebuild

      - name: Incremental run with unchanged source
        run: ant -noinput -f build.xml ci

      - name: Upload JAR
        uses: actions/upload-artifact@v4
        with:
          name: ant-build-lab-jar
          path: build/dist/app.jar
          if-no-files-found: error
```

This example installs Ant from the OS package manager, so **the exact Ant version is not pinned**. When comparing bytes across days or runners, use a controlled toolchain (e.g., digest-pinned container images, exact JDK/Ant versions, and locked dependencies) rather than assuming runner packages never change.

To **automate comparing two clean builds**, add a script saving outputs from two runs into evidence directories outside `build/` as in Section 8 and comparing checksums. Upload artifacts only after verification goals pass.

## 12. Experiment Logbook

After running experiments, record **actual observations** rather than assuming `BUILD SUCCESSFUL` implies build reproducibility:

| Scenario | Does Compilation Run? | Tests | What to Compare |
|---|---|---|---|
| First `rebuild` | Yes, all required sources | Run | New classes and JAR |
| Unchanged `ci` | Usually no | Still run | Class/JAR timestamps, compile logs |
| Edit `Greeting.java` | Yes, at least affected source | Fail until expected value updated | New class and test log |
| Only `touch` source | Likely yes | Run | Timestamp changed; hash may match |
| Delete source while keeping class | May skip compilation | May pass via stale class | `Greeting.class` still present |
| `rebuild` after deleting source | Compiler rebuilds from scratch | Skipped if compile fails | Missing symbol error |
| Two `rebuild`s with identical inputs | Yes, from scratch each time | Run each time | Class and JAR SHA-256 digests |

Sample run log entry:

```text
Command: ant -noinput -f build.xml ci
JDK: [actual version]
Ant: [actual version]
Changed inputs: [filename and change]
Status: SUCCESS / FAILED
Compiled sources: [observed from log]
Tests: [observation]
Artifact: [path]
SHA-256: [measured value]
Notes: [why it changed or stayed identical]
```

Never record only `SUCCESS` for the deleted-source experiment: explicitly note how stale outputs caused that misleading status.

## 13. Diagnosing Unexpected Results

| Symptom | Possible Explanation | Where to Inspect |
|---|---|---|
| `ant ci` recompiles every time | Source timestamps newer than classes, outputs deleted, or custom task mutates inputs | Check `LastWriteTimeUtc`, `javac` logs, and prior tasks |
| Source edited yet Ant skips compile | Timestamp failed to reflect edit, wrong source path, or file excluded from fileset | Check `srcdir`, timestamps, and target class names |
| Incremental passes, clean fails | Stale class/resource masks missing source or dependency | Delete outputs and locate actual compile/test error |
| Smoke test fails after editing `Greeting` | Expected string not updated | Compare expected vs. actual; do not disable tests |
| Old JAR remains in `dist` after failed build | Build failed prior to packaging; prior artifact not cleared | Distinguish pre-existing file from current run's output |
| Two `.class` files differ in hash | Sources, JDK, compiler flags, or generated inputs changed | Compare JDK versions, flags, contents, and generated files |
| Two JARs differ in hash with matching classes | ZIP timestamps/ordering, manifest, or resources differ | Inspect archive entries, timestamps, and contents |
| `java -jar` fails to run | Manifest lacks `Main-Class` or external runtime dependencies missing | Check manifest and packaging/classpath setup |
| Build differs between Linux and Windows | Newlines, encoding, paths, filesystem timestamp granularity, locale, or JDK | Record environment and compare inputs byte-for-byte |
| `clean` deletes unintended files | Output directory or property configured too broadly | Restrict delete paths strictly to build-owned outputs |

When more detailed logs are needed during investigation:

```bash
ant -noinput -verbose -f build.xml ci
```

Verbose mode helps trace which inputs Ant evaluates. Avoid printing credentials or sensitive environment variables in CI jobs with secret access.

## 14. Extension Exercises

**Exercise 1 — Changing an API between two classes.** Modify `Greeting.message()`'s signature while leaving `App.java` calling the old signature. Compare `ant ci` against `ant rebuild`. Explain why incremental compilation does not always recompile every dependent class automatically.

**Exercise 2 — Adding and deleting resources.** Add `src/main/resources` and a `copy` target copying files into `build/resources`. Include resources in `jar`, then delete one source file and check whether an incremental build retains the stale output. Design a stale-output cleanup rule scoped strictly to permitted directories.

**Exercise 3 — Producing an artifact with a timestamp.** Write a tiny program emitting a text file containing `Instant.now()` and package it into the JAR. Run two `rebuild`s and explain why digests differ. Replace wall-clock time with a fixed configured timestamp and re-compare.

**Exercise 4 — Two different runners.** Run the practice project with identical sources and toolchain versions on two machines differing in OS or timezone. Record `.class` and `.jar` checksums and identify causes if they differ. Distinguish entry content bytes from archive metadata.

**Exercise 5 — Automating in CI.** Set up a job running `rebuild` and `ci`, preserving step logs and artifacts. Add a step saving classes/JARs from two clean builds outside `build/` to compare SHA-256 digests.

Self-check questions:

1. Why might a second `ant ci` run skip compilation yet still execute tests?
2. Why might deleting a source file leave its `.class` file intact during an incremental build?
3. When should clean builds take priority over build speed?
4. When JAR hashes differ, what additional evidence is needed before concluding application behavior changed?
5. Why do `SOURCE_DATE_EPOCH` or `-Duser.timezone=UTC` not automatically make every Ant output reproducible?
6. How can upgrading JDK versions without deleting stale `.class` files skew incremental measurements?

## 15. Practice Summary

**Incremental builds** reuse existing outputs to reduce work; **clean builds** verify rebuilding from scratch from sources, dependencies, and configuration; **reproducibility** requires defining comparison targets and measuring behavioral or byte-level evidence.

Use `ant ci` for fast development, `ant rebuild` at critical checkpoints, and **two independent clean builds with SHA-256 comparison** when evaluating byte-for-byte reproducibility. Whenever differences appear, classify them first: sources, dependencies, toolchain, timestamps, locale, encoding, newlines, or ZIP/JAR metadata. Combining these experiments preserves Ant's speed while catching stale outputs and environment drift early.
