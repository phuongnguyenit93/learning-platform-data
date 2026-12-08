# Migrating Compilation, Testing, and Packaging Stages to Apache Ant Incrementally

## 1. Why Migrate a Build Stage by Stage?

When a Java project relies on manual scripts, an old command sequence, a Makefile, or another build tool, replacing the entire pipeline with **Apache Ant** in a single change makes it hard to pinpoint the cause when build outputs diverge. Compilation, testing, and packaging are related, yet each has **distinct inputs, outputs, and correctness criteria**.

Instead of merely renaming commands, migrate each behavior individually:

1. **Compile:** the same source set and appropriate dependencies must produce Java classes with the required compatibility level.
2. **Test:** the same critical test suite must execute; test failures must fail the build rather than being skipped or undercounted.
3. **Package:** the final archive must contain the right classes, resources, manifest, and distribution layout expected by users or deployment systems.

Compare each stage against a baseline from the legacy build before replacing the corresponding step. Only when all three stages meet their criteria should CI/CD switch to Ant as the primary build path.

Example migration plan:

```text
Current build
  legacy compile --> legacy test --> legacy package --> deploy
        |                 |                |
        v                 v                v
   Ant compile        Ant test        Ant package
        |                 |                |
        +------ stage-by-stage comparison -+
                          |
                          v
                 Accept Ant pipeline
                          |
                          v
                 CI releases from Ant
```

**Destination:** a clear Ant sequence that runs from a clean checkout, fails whenever any required step fails, and produces an artifact usable under the defined release contract.

### "Equivalent" Does Not Necessarily Mean Identical Checksums

During a tool migration, two JAR files can have **different SHA-256 hashes** due to ZIP entry timestamps, entry ordering, manifest metadata, or compiler version differences, even when resources and behavior match. If your project requires **byte-for-byte reproducible builds**, address every source of variance separately. During a typical tool migration, verify equivalence across levels:

- **Component set:** whether the expected files, entry paths, dependencies, resources, and manifest are inside the artifact.
- **Technical contract:** Java target/release, public API, runnability and installability, failure rules, and test suite.
- **Reproducibility:** if the project enforces byte-identical builds, check the final artifact checksum and investigate all volatile metadata.

Never treat "Ant reported BUILD SUCCESSFUL" as proof that the new pipeline is fully equivalent.

## 2. Capture a Baseline of the Current Build Before Making Changes

Before migrating any target, know what the current build actually does. An old script may add resources, run a generator, or prepare a manifest that outdated docs fail to mention.

At a fixed commit, record:

| Group | What to Know | Why |
| --- | --- | --- |
| Source | Folders with Java, generated sources, resources, excluded files | Avoid missing classes or accidentally compiling test/generated code. |
| Compiler | JDK, `--release`/`source`/`target`, encoding, flags, annotation processors | Ensure compatible bytecode and APIs. |
| Dependency | JAR coordinates/versions, compile/test/runtime classpaths, retrieval mechanism | Prevent running on the wrong classpath. |
| Test | Framework, test discovery rules, profiles, env vars, reports, exit codes | Avoid green pipelines that skip tests. |
| Package | JAR/WAR/ZIP, manifest, filename, resources, layout, permissions | Preserve the release contract. |
| CI | Stage order, stop conditions, artifact upload, caches, secrets, deploy gates | Avoid turning a test job into a release job by mistake. |
| Runtime | Launch command, target Java version, bundled libraries, smoke test | Prove the artifact actually works. |

A sample recording template:

```text
BASELINE_COMMIT=<commit>
JDK=<java -version>
BUILD_TOOL=<legacy build tool version and command>
SOURCE_LAYOUT=src/main/java, src/main/resources, src/test/java
COMPILE_RELEASE=17
DEPENDENCY_INPUT=<pinned list and contents>
TEST_TOTAL=<actual number of tests executed>
TEST_RESULT=PASS
PACKAGE=dist/demo-app.jar
PACKAGE_ENTRIES=<recorded entry names>
MANIFEST=<Main-Class and required attributes>
RUNTIME_SMOKE_TEST=PASS
```

Values in `<...>` are placeholders to fill in from an actual build, not default results. If a part is still unclear, resolve it before declaring that stage migrated.

### Run Into Two Separate Output Areas

During comparison, have the legacy build and the Ant build write artifacts into **two separate directories**, for example:

```text
comparison/
├── legacy/
│   └── demo-app.jar
└── ant/
    └── demo-app.jar
```

Do not let both tools write to `dist/demo-app.jar` and compare afterward: the second build can overwrite the first build's output. Output paths should be configurable in Ant to make comparison straightforward.

## 3. Design the Ant Target Graph Before Migrating Logic

Ant operates on targets and `depends` edges. A minimal graph:

```text
prepare
   |
   v
compile-main
   |
   v
copy-resources
   |
   v
compile-tests
   |
   v
test
   |
   v
package
   |
   v
verify-package
```

In this graph:

- `compile-main` compiles only the application.
- `copy-resources` places required resources onto the output classpath.
- `compile-tests` compiles test sources.
- `test` actually runs tests and halts on failure.
- `package` packages only after tests pass.
- `verify-package` verifies the packaged file exists and prints its checksum.

**Do not make `clean` a mandatory dependency of every target.** Ant should support incremental builds for fast development, while CI or reproducibility checks invoke `ant clean verify-package` explicitly. If every target wipes outputs upfront, running an isolated stage for investigation becomes harder.

### Pay Attention to the Semantics of `depends`

Ant executes prerequisite targets first, running each target only once per invocation even if reached via multiple dependency branches. Given:

```xml
<target name="test" depends="compile-tests"/>
<target name="package" depends="test"/>
```

running `ant package` executes both preceding steps via dependencies. Calling `ant compile-main`, however, will **not** automatically run tests or packaging, which is convenient when verifying compilation in isolation.

Making `package` depend on `test` is a **quality policy** in this example. Some projects allow building temporary JARs without running tests; in that case, design `assemble` to package and make `release` depend on `test,assemble`. What must remain firm is that **the official release path** enforces testing and never publishes on failure.

## 4. Hands-On Project for Stage-by-Stage Migration

Suppose the project has the following layout:

```text
ant-migration-demo/
├── build.xml
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── example/
│   │   │       └── Greeter.java
│   │   └── resources/
│   │       └── application.properties
│   └── test/
│       └── java/
│           └── example/
│               └── GreeterTest.java
├── lib/
│   ├── main/                # May be empty in this example
│   └── test/
│       ├── junit-4.13.2.jar
│       └── hamcrest-core-1.3.jar
├── build/                   # Generated by Ant
└── dist/                    # Generated by Ant
```

**Prerequisites:** JDK 17 or higher, Apache Ant supporting `<javac release="17">`, and verified JUnit 4.13.2 / Hamcrest Core 1.3 JARs placed in `lib/test/`. This example does not auto-download dependencies. In real CI, use a versioned/checksum-verified dependency mechanism instead of arbitrary downloads or committing unverified binaries.

Contents of `src/main/java/example/Greeter.java`:

```java
package example;

public final class Greeter {
    private Greeter() {}

    public static String greet(String name) {
        return "Xin chào, " + name;
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Ant" : args[0];
        System.out.println(greet(name));
    }
}
```

Contents of `src/test/java/example/GreeterTest.java`:

```java
package example;

import static org.junit.Assert.assertEquals;
import org.junit.Test;

public class GreeterTest {
    @Test
    public void greetIncludesName() {
        assertEquals("Xin chào, Linh", Greeter.greet("Linh"));
    }
}
```

Contents of `src/main/resources/application.properties`:

```properties
application.name=ant-migration-demo
application.language=vi
```

These three files exercise the full picture: main source with logic, test source using JUnit 4, and a resource that must appear in the JAR. Inspecting only `.class` files without checking resources is insufficient.

## 5. Writing `build.xml` Stage by Stage

Here is a self-contained Ant file with the needed targets, usable directly with the structure above.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-migration-demo"
         default="verify-package"
         basedir=".">

    <!-- 1. Inputs and outputs -->
    <property name="source.main.dir" location="src/main/java"/>
    <property name="source.test.dir" location="src/test/java"/>
    <property name="resources.dir" location="src/main/resources"/>

    <property name="lib.main.dir" location="lib/main"/>
    <property name="lib.test.dir" location="lib/test"/>

    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="test.classes.dir" location="build/test-classes"/>
    <property name="dist.dir" location="dist"/>
    <property name="package.file" location="dist/demo-app.jar"/>

    <!-- 2. Classpaths: main artifact separated from tests -->
    <path id="main.classpath">
        <fileset dir="${lib.main.dir}">
            <include name="**/*.jar"/>
        </fileset>
    </path>

    <path id="test.classpath">
        <pathelement location="${classes.dir}"/>
        <pathelement location="${test.classes.dir}"/>
        <path refid="main.classpath"/>
        <fileset dir="${lib.test.dir}">
            <include name="**/*.jar"/>
        </fileset>
    </path>

    <!-- 3. Clean outputs without deleting input libraries -->
    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
    </target>

    <!-- 4. Migrated main compilation stage -->
    <target name="compile-main" depends="prepare">
        <javac srcdir="${source.main.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"
               release="17"
               debug="true">
            <classpath refid="main.classpath"/>
        </javac>
    </target>

    <!-- 5. Copy resources onto the classpath -->
    <target name="copy-resources" depends="compile-main">
        <copy todir="${classes.dir}">
            <fileset dir="${resources.dir}"/>
        </copy>
    </target>

    <!-- 6. Compile tests and fail if JUnit is missing -->
    <target name="check-test-libs">
        <available file="${lib.test.dir}/junit-4.13.2.jar"
                   property="junit.present"/>
        <available file="${lib.test.dir}/hamcrest-core-1.3.jar"
                   property="hamcrest.present"/>
        <fail unless="junit.present"
              message="Missing lib/test/junit-4.13.2.jar"/>
        <fail unless="hamcrest.present"
              message="Missing lib/test/hamcrest-core-1.3.jar"/>
    </target>

    <target name="compile-tests"
            depends="copy-resources,check-test-libs">
        <javac srcdir="${source.test.dir}"
               destdir="${test.classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"
               release="17"
               debug="true">
            <classpath refid="test.classpath"/>
        </javac>
    </target>

    <!-- 7. Run tests. JUnitCore returns non-zero exit code if tests fail -->
    <target name="test" depends="compile-tests">
        <java classname="org.junit.runner.JUnitCore"
              fork="true"
              failonerror="true">
            <classpath refid="test.classpath"/>
            <arg value="example.GreeterTest"/>
        </java>
    </target>

    <!-- 8. Package only after tests succeed -->
    <target name="package" depends="test">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${package.file}"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class"
                           value="example.Greeter"/>
            </manifest>
        </jar>
    </target>

    <!-- 9. Verify the release file and print its checksum -->
    <target name="verify-package" depends="package">
        <available file="${package.file}"
                   property="package.exists"/>
        <fail unless="package.exists"
              message="Failed to create dist/demo-app.jar"/>
        <checksum file="${package.file}"
                  algorithm="SHA-256"
                  property="package.sha256"/>
        <echo message="Package SHA-256: ${package.sha256}"/>
    </target>

</project>
```

In Ant, `<property>` elements are normally **immutable**: once a property is defined, subsequent declarations do not overwrite it. Properties passed on the command line with `-D...` can override default values because they are set before the project's property declarations are evaluated. In large projects, explicitly control which properties may be overridden rather than assuming values reassign like shell variables.

> The example assumes `src/main/java`, `src/main/resources`, `src/test/java`, `lib/main`, and `lib/test` already exist. `lib/main` may contain a placeholder file so it exists on checkout even without libraries. If a project lacks one of these directories, adjust the corresponding target/fileset because `<fileset dir="...">` can fail when a directory is missing.

### Why Is the Configuration Separated This Way?

- `compile-main` does not need JUnit and excludes `lib/test` from its compilation classpath. Tests stay strictly in a test role.
- `copy-resources` depends on `compile-main` and places resources directly into the output classes directory to be packaged.
- `compile-tests` uses both main classes and test dependencies, keeping test `.class` files isolated in `build/test-classes`.
- `test` uses `fork="true"` to run tests in a separate JVM; `failonerror="true"` fails the target if `JUnitCore` exits non-zero.
- `package` archives **only** `build/classes`, preventing test classes and JUnit JARs from leaking into the release artifact.
- `verify-package` checks the generated file and prints its SHA-256 digest as artifact evidence. If two builds yield different checksums, still inspect JAR metadata before concluding program logic changed.

The example selects **JUnit 4** and a single fixed test class to illustrate stage wiring. For real projects with dozens or thousands of tests, or projects using **JUnit 5**, configure the appropriate runner (such as `junitlauncher` with matching JUnit Platform libraries) and proper test discovery; never downgrade JUnit 5 to JUnit 4 during a build migration.

## 6. Stage 1: Migrate Compilation and Measure Equivalence

Initially, Ant does not need to build the official JAR yet. First run:

```bash
ant -version
java -version
ant clean compile-main
```

Then inspect the directory:

```text
build/
├── classes/
│   └── example/
│       └── Greeter.class
└── test-classes/
```

`prepare` creates `test-classes`, while `compile-main` does not compile tests yet. This matches the target ordering.

### 6.1. Preserve the Compiler Contract

When migrating from a legacy build, verify at least:

| Aspect | Questions to Answer |
| --- | --- |
| JDK | Do Ant and the legacy build use the same JDK/compiler? |
| Java release | Are `.class` files compatible with the target Java runtime? |
| Encoding | Does the compiler read UTF-8 sources identically to the legacy build? |
| Classpath | Are the right compile dependencies pulled without mixing test libraries into production? |
| Annotation processors | Do the right processors and versions run and produce expected generated sources? |
| Source includes/excludes | Are all required classes compiled without pulling in files from outside the module? |
| Debug/lint flags | Are `debug` and important compiler flags preserved? |
| Incremental behavior | Does a clean build behave as expected? Could stale `.class` files mask errors? |

In the example, `release="17"` requires a JDK supporting `--release 17`. Unlike setting `target="17"` alone, `--release` also restricts standard Java APIs to the target version. If an app targets Java 11, check sources/dependencies and adjust `release` accordingly rather than keeping 17 by default.

### 6.2. Compare Compilation Outputs Properly

If both builds compile the same classes, compare:

- Relative `.class` file path lists in both output trees.
- Class file versions and public signatures via `javap -verbose` or an API diff tool.
- Bytecode content when using the same compiler/flags after normalizing benign differences.
- A simple smoke test calling the entry point expected by consumers.

Example:

```bash
javap -classpath build/classes -verbose example.Greeter
```

For the legacy build, replace `build/classes` with that build's compile output directory. Constant pool layout, debug paths, generation order, and annotations may vary across toolchains. Hence **differing `.class` checksums** are a signal to investigate rather than proof that behavior is broken; conversely, matching filenames alone are not enough.

### 6.3. Migrate Code Generation Before or After Compilation?

If the legacy build runs generators (such as generating Java from schemas/OpenAPI/ANTLR) before compilation, the Ant graph must express that order:

```text
generate-sources --> compile-main --> copy-resources
```

Generated sources should go into a separate directory like `build/generated-sources` rather than overwriting developer-managed sources. During migration, compare both the generated code and the generator tool/version; otherwise Ant might silently compile leftover generated files already sitting on disk.

## 7. Stage 2: Migrate Testing While Preserving Failure Rules

Once main compilation meets criteria, add:

```bash
ant clean test
```

In this example, Ant automatically executes:

```text
prepare
  -> compile-main
  -> copy-resources
  -> check-test-libs
  -> compile-tests
  -> test
```

Typically JUnit 4 `JUnitCore` prints test run output resembling:

```text
JUnit version 4.13.2
.
Time: ...
OK (1 test)
```

That is an **illustrative output format**; timings and exact messages vary by environment. What matters is that tests actually execute and exit `0` only on pass.

### 7.1. Verify That Failures Block the Build

Intentionally change the expected value in `GreeterTest` to an incorrect value and re-run:

```bash
ant clean test
```

When `JUnitCore` exits non-zero, `<java failonerror="true">` fails the `test` target. Because `package` depends on `test`, `ant package` must also fail before packaging. Never set `failonerror="false"` just to turn CI green.

Never equate successful test compilation with passing tests. `compile-tests` only verifies that test sources compile; **`test` actually executes them** and requires evidence of test counts, outcomes, and failures.

### 7.2. Preserve the Full Test Suite

The example `<arg value="example.GreeterTest"/>` runs one specific class. In a real migration:

- Inventory legacy test suites, unit/integration groupings, and test-selection rules.
- Migrate appropriate discovery/filtering mechanisms instead of running only one illustrative test class.
- For JUnit 4, consider Ant's `<junit>` task with `<batchtest>`, provided the necessary optional Ant JUnit tasks/libraries are present.
- For JUnit 5, use `<junitlauncher>` or an appropriate JUnit Platform runner with matching dependencies; do not swap task names arbitrarily.
- Control environment variables, working directory, test databases, timezones, and test fixtures.
- Preserve test report formats needed by CI (such as JUnit XML reports) so CI dashboards continue displaying pass/fail counts.
- Ensure the build fails if mandatory tests cannot run; specifically catch "0 tests discovered" when a non-empty suite is required.

**Optional JUnit 4 Ant task expansion example** (use only when Ant has `ant-junit.jar` and required JUnit libraries):

```xml
<target name="test-batch" depends="compile-tests">
    <mkdir dir="build/test-reports"/>
    <junit fork="true"
           haltonfailure="true"
           haltonerror="true"
           printsummary="yes">
        <classpath refid="test.classpath"/>
        <formatter type="xml"/>
        <batchtest todir="build/test-reports">
            <fileset dir="${test.classes.dir}">
                <include name="**/*Test.class"/>
                <exclude name="**/*$*.class"/>
            </fileset>
        </batchtest>
    </junit>
</target>
```

In production builds, add a check enforcing non-zero test counts when an empty suite is invalid; Ant tasks across versions vary in handling zero matching test classes. This is an expansion option, **not** a target called by `package` in the sample `build.xml`. If switching to `test-batch`, update dependencies and remove the obsolete test path.

### 7.3. Do Not Merge Unit Tests and Integration Tests If Conditions Differ

A project with tests requiring databases or external services should separate targets:

```xml
<target name="unit-test" depends="compile-tests">
    <!-- Run tests that require no external services -->
</target>

<target name="integration-test" depends="unit-test">
    <!-- Prepare test configuration, run integration suite -->
</target>

<target name="release-gate" depends="integration-test">
    <!-- Release only if all mandatory checks pass -->
</target>
```

The snippet above is a **design graph**; the `<!-- ... -->` comments are not working test commands. During migration, implement real runners, exit codes, and reports before treating a target as a quality gate. An Ant target containing only `echo` still reports `BUILD SUCCESSFUL` despite executing zero tests.

## 8. Stage 3: Migrate Packaging and Preserve the Release Contract

Once compiler and tests meet the baseline, run:

```bash
ant clean package
```

In the example, the output file is `dist/demo-app.jar`. Inspect its contents:

```bash
jar tf dist/demo-app.jar
```

Expected entries include:

```text
META-INF/
META-INF/MANIFEST.MF
example/
example/Greeter.class
application.properties
```

Display order may vary; focus on the **actual entry set** and relative paths. `example/GreeterTest.class` and JUnit JARs must not appear in the production JAR.

Test running it:

```bash
java -jar dist/demo-app.jar
```

Output of `Greeter` with default arguments:

```text
Xin chào, Ant
```

If `java -jar` reports that the main class cannot be found, inspect `META-INF/MANIFEST.MF`, package name, `Main-Class`, and whether the class is present. If the program requires external dependencies, a JAR containing only project classes **does not** bundle runtime libraries automatically; package or distribute dependencies according to the legacy build contract.

### 8.1. Compare Packages Using a Contract Table

| Component | How to Verify | Risk If Missed |
| --- | --- | --- |
| Artifact name and location | `dist/demo-app.jar` or published CI path | Upload/deploy jobs grab the wrong file or fail to find it. |
| Main-Class | Contents of `META-INF/MANIFEST.MF`, `java -jar` | JAR fails to launch as before. |
| Production classes | `jar tf` and smoke test | Missing classes at runtime. |
| Resources | List entries and test `getResource`/file-reading logic | Program runs but lacks config/templates. |
| Test classes | Verify absence from production JAR | Bloated artifact, leaked test fixtures, polluted classpath. |
| Dependencies | Accompanying external JARs, classpath, manifest `Class-Path`, or fat JAR | `NoClassDefFoundError` on a clean machine. |
| File permissions/scripts | ZIP/tar distributions containing startup scripts | Installed bundle fails to execute in the target environment. |
| Archive metadata | Timestamps, entry order, filename encoding, manifest | Alters checksums and breaks byte-reproducibility requirements. |

### 8.2. When the Legacy Artifact Is a WAR, ZIP, or Multi-File Distribution

Do not replace every artifact with `<jar>` merely because Ant has that task. Choose the task matching the artifact contract to preserve:

- `<jar>`: package a Java archive.
- `<war>`: build a web archive with the required layout and `WEB-INF`.
- `<zip>`: distribute multiple files such as scripts, configs, and JARs.
- `<copy>`, `<move>`, or file mappers: preserve release directory layouts.

Distribution ZIP example:

```xml
<target name="package-distribution" depends="package">
    <mkdir dir="${dist.dir}/bundle/lib"/>
    <copy file="${package.file}"
          todir="${dist.dir}/bundle/lib"/>
    <copy todir="${dist.dir}/bundle">
        <fileset dir="distribution">
            <include name="**/*"/>
        </fileset>
    </copy>
    <zip destfile="${dist.dir}/demo-distribution.zip"
         basedir="${dist.dir}/bundle"/>
</target>
```

This snippet assumes `distribution/` exists and contains only releasable resources. It adds a ZIP product without making the JAR self-contained. If the legacy build ships runtime libraries outside the JAR, add a copy step for exactly those runtime libraries—never copy test libraries into the bundle.

### 8.3. Why Comparing Only JAR Hashes Is Insufficient

Suppose Ant and the legacy tool produce JARs with identical logical files but differing entry timestamps. Their archive hashes will differ even though unpacked contents match. When comparing:

1. Compare the **path set** and archive type.
2. Compare file sizes and whole-file SHA-256 hashes to see if bytes differ.
3. If they differ, unpack both archives into separate directories and compare **entry names + per-entry checksums**.
4. If entries are byte-identical, inspect ZIP/JAR metadata and packaging steps.
5. Run smoke tests using the actual deployment command and runtime.

Conversely, matching whole-JAR checksums strongly proves identical bytes for **that JAR**, but does not prove the entire distribution bundle, external dependencies, or behavior across all environments match.

## 9. Migrating CI Through Staged Gates

To avoid disrupting existing releases, treat the new Ant path initially as a **shadow validation** branch: it builds and verifies, but **does not publish** artifacts.

### Phase A — Run Ant Compilation Alongside the Legacy Build

```text
CI:
  legacy build ------------> remains the primary path
       |
       +-- ant clean compile-main
               |
               +-- compare files/classes/compiler flags
```

This phase catches compiler/classpath mismatches before tackling tests and packaging. If Ant compilation fails, fail or report the comparison job according to trial policy while keeping the legacy release path intact.

### Phase B — Add Tests

```text
CI:
  legacy build + tests ----> primary path
       |
       +-- ant clean test
               |
               +-- compare test list, test count, exit code, reports
```

Switch the test gate only when Ant runs **all** mandatory tests. Matching total test counts alone does not prove the same tests ran; compare test/class names whenever possible.

### Phase C — Add Packaging

```text
CI:
  legacy package ----------> published artifact
       |
       +-- ant clean verify-package
               |
               +-- jar tf + manifest + runtime smoke test
               +-- compare distribution contents
```

During this phase, store Ant artifacts under a separate name (such as CI artifact `ant-candidate`) and keep legacy artifacts distinctly named. Never feed both into a shared upload/release destination if the deployment system cannot distinguish builds.

### Phase D — Promote Ant to the Primary Path

Once criteria are met, update the pipeline to:

1. Check out the same controlled source revision.
2. Provision the exact JDK, Ant, and dependencies.
3. Run `ant -noinput clean verify-package`.
4. Run required test gates and smoke tests.
5. Upload **only the verified Ant artifact** as the release artifact.
6. Maintain a clearly documented rollback path until confident enough to retire the legacy pipeline.

**Avoid having two builds deploy simultaneously.** During parallel runs, only one pipeline may publish/deploy to production. Keep the Ant pipeline limited to verification or candidate artifact review until formal cutover.

### A Sample CI Job

Here is a simple GitHub Actions example for the hands-on project:

```yaml
name: Verify Ant build

on:
  push:
  pull_request:

jobs:
  ant:
    runs-on: ubuntu-24.04
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Java
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install Apache Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant
          ant -version
          java -version

      - name: Compile, test and package
        run: ant -noinput clean verify-package

      - name: Smoke test
        run: |
          java -jar dist/demo-app.jar
          jar tf dist/demo-app.jar

      - name: Upload candidate artifact
        uses: actions/upload-artifact@v4
        with:
          name: ant-candidate
          path: dist/demo-app.jar
          if-no-files-found: error
```

This illustrative workflow **does not provision** the two required JUnit JARs on its own; the project must supply them via checkout or a trusted dependency-resolution step prior to running Ant. Installing Ant via `apt-get` can also vary in version with distribution repositories. For production CI, pin Ant/JDK/dependency versions more tightly and add tests, reporting, and secret/sandbox controls per system requirements.

The fact that GitHub Actions or another runner successfully uploads a file proves only that a file existed at that path. Every release must tie the artifact to the commit, test results, and verification run of that exact build.

## 10. Separating Environment Config Without Breaking Stage Order

A migrated build often needs different settings for local, CI, and release runs. Properties can be passed via `-D`:

```bash
ant "-Ddist.dir=out/ant-candidate" clean verify-package
```

However, in the sample `build.xml`, `package.file` was declared with `location="dist/demo-app.jar"` independently of `dist.dir`. Therefore, to allow overriding the output directory, rewrite the property in terms of `dist.dir`:

```xml
<property name="dist.dir" location="dist"/>
<property name="package.file"
          location="${dist.dir}/demo-app.jar"/>
```

Then, if `dist.dir` is set from the command line before the file is parsed, `package.file` resolves relative to the overridden value. Also check the `clean` target: it deletes whatever directory `dist.dir` points to. Never pass a system path or a directory holding unrelated data to this property and run `clean`.

### Ant Trait: Properties Expand When Evaluated

Ant is not a shell variable system. Many properties have "set once" semantics; values expand when declared and do not automatically recompute if another property changes later. During migration, define property order clearly and avoid relying on reassignment to mutate environment state within a single Ant process.

For dependencies, branch/module configs must also enter the classpath in a controlled manner. Do not mechanically turn every legacy build attribute into `-D...` without identifying the authoritative source of truth for each value.

## 11. Change Controls to Avoid "False Green" Builds

Several mistakes can make CI report success while the Ant pipeline falls short on quality:

| Design Flaw | Consequence | Detection / Fix |
| --- | --- | --- |
| `package` does not depend on `test` on the release path | Builds with failing tests still package | Place a test gate on the release path; test with deliberate test failures. |
| Test target only compiles test sources | Zero tests actually execute | Use a real test runner; verify test counts and exit codes. |
| Test runner fails yet Ant ignores it | False green CI | Configure `failonerror="true"` or `haltonfailure/haltonerror`. |
| Ant reuses stale `build/classes` | Missing sources still leave `.class` files behind | Run clean builds from a fresh checkout in CI. |
| Test source directory leaks into JAR | Release artifact contains unwanted content | Separate classes/test-classes and inspect with `jar tf`. |
| Missing resource copy | Runtime fails missing configs | Compare entries and run smoke tests that read resources. |
| Test dependencies leak into runtime | Bloated size, license/security risks | Separate main, test, and runtime classpaths. |
| Legacy tool and Ant write to the same directory | Comparison outputs overwrite each other | Isolate outputs; grant publish rights to only one pipeline. |
| Dynamic dependency versions | Identical sources produce different outputs | Pin versions and contents; inspect resolved dependencies. |
| Comparing only build success | Misses API, manifest, and test-suite differences | Define measurable criteria for every stage. |
| Removing the legacy build path too early | Cannot roll back on production issues | Complete acceptance criteria and cutover/rollback procedures first. |

A valuable check during migration is deliberate fault injection at each stage—for example, a Java syntax error, a failing assertion, and a broken archive configuration. The pipeline must halt at the appropriate stage rather than masking errors with `onerror="continue"`, `failonerror="false"`, or fake success echoes.

## 12. Managing Dependencies During Migration

Core Ant does not natively resolve Maven dependencies by `groupId:artifactId:version`. The sample `build.xml` assumes JARs are already in `lib/`. When migrating from Maven or Gradle, overlooking the old tool's dependency resolution can cause Ant to use the wrong JARs.

Common options:

- **Keep pinned JARs:** suitable for small examples, but requires managing checksums, licenses, and provenance.
- **Use Apache Ivy:** declare dependencies and resolvers explicitly, running resolve/retrieve before compile/test.
- **Use a managed artifact repository/mirror:** CI fetches checksum-verified dependencies from a trusted source.
- **Stage dependency migration separately:** first migrate compile/test/package with a fixed JAR set, then switch download mechanics if project policy permits.

When comparing, record **the entire resolved dependency tree**, not just direct dependencies. A change in transitive dependencies or classpath order can alter test outcomes even with unchanged sources.

### Compile, Test, and Runtime Classpaths Are Not Identical

```text
compile-main:
    production dependencies

compile-tests:
    production classes + test classes + test dependencies

test runtime:
    production classes + test classes + test dependencies

production runtime:
    production classes + required runtime dependencies
```

In this example, `Greeter` uses no external libraries, so the JAR runs directly via `java -jar`. In real applications, Ant must handle runtime libraries according to the chosen distribution format. **Never** copy the test classpath wholesale as the release runtime classpath.

## 13. Comparing Results Between Legacy Build and Ant

A migration acceptance matrix helps the team verify progress:

| Stage | Acceptance Criteria | Evidence |
| --- | --- | --- |
| **Compile** | Same required sources, compatible JDK/`release`/dependencies, main classes present | Compile logs, `.class` listing, compiler info, smoke invocation |
| **Test** | Mandatory tests executed, passing results, build fails on test failure | Test list and counts, JUnit reports, exit code |
| **Package** | Correct format/name/manifest, complete resources/dependencies, runnable | `jar tf`, manifest, checksum, smoke test |
| **CI gate** | Clean build from fresh checkout, fail-fast, single publish path | CI logs, artifact ID, commit, and job status |
| **Rollback** | Able to revert to a known release path if needed | Procedure to re-enable legacy pipeline and trigger conditions |

### Example Commands to Compare JAR Artifacts

Given `comparison/legacy/demo-app.jar` and `comparison/ant/demo-app.jar`:

```bash
jar tf comparison/legacy/demo-app.jar > comparison/legacy-entries.txt
jar tf comparison/ant/demo-app.jar > comparison/ant-entries.txt

# Common command on Linux:
sha256sum comparison/legacy/demo-app.jar
sha256sum comparison/ant/demo-app.jar
```

When comparing entry lists, normalize **display ordering** (for example, sorting) before concluding entry sets differ. If checksums differ, compare unpacked contents and ZIP metadata rather than relying on raw messages. For multi-file distributions, compare the entire external distribution bundle alongside the JAR.

Do not place comparison docs or logs inside directories being packaged, as they could accidentally alter the output of the next build.

### Smoke Tests Must Match the Deployment Target

In the small example, `java -jar` suffices to check the primary path. For real services, web apps, or CLIs, smoke tests should exercise the actual deployment mechanism:

- CLI: run with controlled inputs, checking exit codes and key outputs.
- Service: start in a test environment, checking health endpoints and configuration.
- Web archive: deploy the WAR into the target servlet container and verify baseline requests.
- Library: compile and run consumer tests calling public APIs against the new JAR.

A successfully built JAR does not by itself prove that all runtime dependencies or deployment environments remain compatible.

## 14. Organizing Changes into Easy-to-Review Commits

You can split the migration into small changes, each with clear completion criteria:

**Change 1 — Set up Ant structure:**

- Add `build.xml`, properties, classpaths, and `compile-main`.
- Do not switch release pipelines.
- Prove clean-checkout building and compare compiler contracts.

**Change 2 — Migrate testing:**

- Add `compile-tests`, `test`, reports, and fail-fast logic.
- Expand the runner to execute the full real suite.
- Prove test failures block subsequent stages.

**Change 3 — Migrate packaging:**

- Add `package`, `verify-package`, and required manifest/distribution packaging.
- Compare entry sets, resources, runtime dependencies, and smoke tests with the legacy build.
- Store the Ant artifact as a candidate without auto-deploying.

**Change 4 — Cut over primary CI:**

- Pin toolchains/dependencies and enable clean Ant build/test/package.
- Switch the release artifact source to Ant after all acceptance criteria pass.
- Monitor the first several releases and keep the defined rollback path intact.

If moving faster, commits can be combined as long as **stage-by-stage verification** remains possible. A single PR replacing all build scripts at once makes fault isolation much harder without these checkpoints.

## 15. How to Roll Back and Avoid Publishing Two Diverging Artifacts

A complete migration plans for scenarios where Ant outputs pass basic tests yet fail downstream. Keep an explicit way to restore the legacy pipeline during transition:

1. Tag every release artifact with its source commit, toolchain, and producing pipeline.
2. Allow only one workflow or job to publish to official environments.
3. During parallel runs, explicitly label Ant artifacts as **candidate**.
4. If a fault occurs, halt Ant publishing and revert to verified artifacts from the legacy pipeline per project policy.
5. Isolate the root cause in compile, test, package, dependencies, or CI; update acceptance criteria before retrying.

Rollback here means switching **the build/release path**, not deleting all migration work. There is no need to delete Ant files when rolling back; keep them for investigation while ensuring the legacy build never picks up Ant-generated outputs.

### What Not to Do During Rollback

- Do not allow two pipelines to produce or overwrite artifacts sharing the same release identity concurrently.
- Do not restore from an unverified legacy build file merely because its filename looks right.
- Do not silently disable failing tests just to ship a release.
- Do not patch manifests or release configs directly after building without recording the source and verification results.
- Do not configure clean targets to delete comparison evidence or another pipeline's output directory.

## 16. Four-Pass Hands-On Exercise

### Pass A — Migrate Compilation Only

Create the project layout from Section 4, add `Greeter.java` and `build.xml`. Run:

```bash
ant clean compile-main
```

Confirm `build/classes/example/Greeter.class` appears while `dist/demo-app.jar` is not yet created. Explain why the compile target does not execute tests.

### Pass B — Bring Testing into the Pipeline

Add `GreeterTest.java` and the verified test JARs. Run:

```bash
ant clean test
```

After tests pass, break an expected string in the test and re-run. The command must exit in a failed state. Revert the test before continuing.

### Pass C — Migrate Packaging

Run:

```bash
ant clean verify-package
jar tf dist/demo-app.jar
java -jar dist/demo-app.jar
```

Verify `Greeter.class` and `application.properties` are present while `GreeterTest.class` is absent, and that the app prints the greeting. If results differ, identify the failing step: resource copy, classpath, or manifest.

### Pass D — Compare Against the Legacy Build

Create two independent snapshots, one from the current tool and one from Ant. Record:

- Commands/compilers/JDKs used by each side.
- Lists of classes and resources in each artifact.
- Total tests and test identities executed.
- Artifact names, JAR entries, manifests, SHA-256 digests, and smoke-test outcomes.
- All differences with explanations and accept/fix decisions.

Mark a stage **migrated** only with matching evidence, never based on matching target names.

### Self-Check Questions

1. Why does migrating compile, test, and package in separate stages make fault isolation easier?
2. Which targets run differently between `ant compile-main` and `ant package` in the example graph?
3. Why is a passing `compile-tests` step insufficient to conclude that tests passed?
4. Why does `<java failonerror="true">` matter when a test runner exits non-zero on test failure?
5. When a new JAR has a different checksum yet identical entry contents, what should you inspect next?
6. Why must the legacy build and Ant use separate output directories during comparison?
7. Why might a JAR that runs fine on a developer laptop still lack dependencies when deployed to a clean runner?
8. What conditions must hold before the Ant pipeline is granted official publish permissions?

## 17. Summary of the Migration Workflow

Migrating a build incrementally to Apache Ant is about preserving **technical behavior**, not merely translating command syntax. Start by documenting the current build; then migrate `compile-main`, `compile-tests/test`, and `package` separately with an explicit dependency graph; finally compare artifacts and test them against real release environments. Replace the legacy release path with Ant only when every stage has verified evidence and CI fails reliably on errors.

Above all, every migrated step must answer: **what inputs are consumed, what outputs are produced, what conditions fail the step, and how was the output verified against the baseline?**
