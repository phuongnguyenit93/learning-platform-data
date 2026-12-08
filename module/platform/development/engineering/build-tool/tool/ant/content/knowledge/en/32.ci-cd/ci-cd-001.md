# Designing a Standard Ant Command for Developer Machines and CI

> **Topic:** Build Tool Ant  
> **Knowledge Group:** CI/CD  
> **Objective:** Use **a single Ant command** as the quality verification contract on developer machines and on the Continuous Integration (CI) system, with the same step order, the same pass/fail criteria, and inspectable outputs.

## 1. The Problem: Why Is a Standard Command Needed?

In an Ant project, one team might run `ant compile` to check code, another team runs `ant jar`, and CI invokes a separate shell script. Each way of running checks a different set of conditions:

- A developer machine might package a JAR file without running tests.
- CI might invoke tests but ignore the exit code when tests fail.
- One machine relies on leftover `build/classes` files, whereas a clean machine cannot compile.
- The release system might produce an artifact at a different path than the artifact developers inspect on their own machines.
- Hidden environment options cause different results even when running “the same project”.

The solution is to define a **shared entry point** in `build.xml`, such as:

```bash
ant -f build.xml verify
```

This command is run verbatim from the repository root in both places:

| Where It Runs | Command | Purpose |
|---|---|---|
| Developer machine | `ant -f build.xml verify` | Detect errors before committing or opening a pull request |
| CI on push/pull request | `ant -f build.xml verify` | Block changes that fail verification |
| CI before release | `ant -f build.xml verify` | Re-verify source inputs before passing the artifact to the release step |

**`verify` is a project-defined Ant target name**, not a built-in command with fixed semantics like `javac`. The quality of the contract depends entirely on the targets that `verify` chains together and how they report errors.

The standard command is responsible for producing and verifying the artifact. **Deploying to servers**, **pushing artifacts to a registry**, or **reading Production environment secrets** should live in a subsequent CI/CD step, with its own permissions and trigger conditions.

## 2. The Contract of `verify`

Before writing XML, clearly define the input conditions, actions, and outcomes.

| Component | Contract |
|---|---|
| Working directory | Repository root, containing `build.xml` and `src/` |
| Toolchain | JDK 17 and an Apache Ant version that supports `javac release`, e.g., Ant 1.10.x |
| Required parameters | None; the same command runs on developer machines and CI |
| File write scope | Only inside `build/` for generated data |
| Step sequence | Delete old outputs → compile → run tests → create JAR → run JAR smoke test |
| Success | All steps complete; artifact is runnable; exit code equals `0` |
| Failure | A compile/test/package/runtime error causes Ant to exit non-`0` |
| Output | `build/dist/ant-demo.jar` |
| Release | CI only uploads/promotes the artifact after `verify` succeeds |

A good contract must satisfy **behavioral consistency**. Machines may differ in operating system, but the same inputs and the same toolchain must have the same evaluation criteria. That does not automatically mean the JAR file will be byte-for-byte identical across all machines: timestamps, JDK/Ant versions, and metadata can affect ZIP/JAR archives. When byte-level reproducible builds are required, metadata normalization and separate checksum verification must be configured.

### 2.1. Choosing Target Names

The following names have distinct roles:

- `clean`: deletes generated directories.
- `compile`: compiles main source code.
- `compile-test`: compiles test code.
- `test`: runs the test suite.
- `assemble`: packages the output.
- `smoke`: runs the packaged artifact to prove it can start.
- **`verify`: standard entry point, covering the entire chain.**

The name `ci` could also be used, but `verify` works well both locally and in CI without suggesting it depends on a specific CI system. If the project uses Maven/Gradle in another module, it should still be noted here that `verify` is a target defined by the Ant buildfile.

### 2.2. Execution Order Diagram

```mermaid
flowchart LR
    A["ant -f build.xml verify"] --> B["clean"]
    B --> C["init"]
    C --> D["compile"]
    D --> E["compile-test"]
    E --> F["test"]
    F --> G["assemble"]
    G --> H["smoke"]
    H --> I["verify succeeds"]
```

A failure in one step halts the flow. Ant automatically computes `depends` relationships and does not execute a target multiple times during a single normal run, even when multiple targets depend on it.

## 3. Complete Example: Minimal Java Application

To focus on Ant and CI, the example uses **tasks built into Ant and the JDK**, without downloading Maven dependencies or external test libraries. The test suite is written as a Java class with `main`, reporting failures via `AssertionError`. Real projects can replace this test suite with JUnit 5, TestNG, AntUnit, or a custom test suite while keeping the `verify` command unchanged.

Structure:

```text
ant-demo/
├── build.xml
├── src/
│   ├── main/
│   │   └── java/
│   │       └── demo/
│   │           └── Hello.java
│   └── test/
│       └── java/
│           └── demo/
│               └── HelloTest.java
├── .github/
│   └── workflows/
│       └── ant-verify.yml
├── .gitignore
└── build/                  # generated when running Ant; do not commit
    ├── classes/
    ├── test-classes/
    └── dist/
        └── ant-demo.jar
```

Files under `src/` are developer-maintained sources. `build/` is completely generated by Ant and deleted on every `verify` run, so it should be added to `.gitignore`:

```gitignore
/build/
```

### 3.1. Application Code: `Hello.java`

Create `src/main/java/demo/Hello.java`:

```java
package demo;

public final class Hello {
    private Hello() {}

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Hello, " + name.strip() + "!";
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Ant" : args[0];
        System.out.println(greet(name));
    }
}
```

Two behaviors need verification: the `greet` method returns the proper greeting for valid names and rejects blank names; the program packaged in the JAR must run with `java -jar`.

### 3.2. Test Code: `HelloTest.java`

Create `src/test/java/demo/HelloTest.java`:

```java
package demo;

public final class HelloTest {
    private HelloTest() {}

    private static void expectEquals(String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "Expected [" + expected + "], but got [" + actual + "]"
            );
        }
    }

    private static void expectInvalidName(String name) {
        boolean rejected = false;
        try {
            Hello.greet(name);
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        if (!rejected) {
            throw new AssertionError("Expected invalid name to be rejected");
        }
    }

    public static void main(String[] args) {
        expectEquals("Hello, Ant!", Hello.greet("Ant"));
        expectEquals("Hello, Ant!", Hello.greet("  Ant  "));
        expectEquals("Hello, Việt!", Hello.greet("Việt"));
        expectInvalidName("  ");

        System.out.println("PASS: 4 checks");
    }
}
```

This is a **minimal test runner for illustration purposes**, not intended to replace JUnit for large projects. Its advantage is that it runs on JDK 17 with no external dependencies.

Important detail: the Java `assert` keyword can be **disabled unless `-ea` is turned on**, so this test throws `AssertionError` directly. When a condition fails, the Java process exits non-`0`; Ant receives the failure thanks to `failonerror="true"`.

## 4. Buildfile Implementing the Full Contract

Create `build.xml` at the repository root:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-demo" default="verify" basedir=".">

    <!-- Centralize input and output configuration in one place. -->
    <property name="src.dir" location="src/main/java"/>
    <property name="test.src.dir" location="src/test/java"/>

    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>
    <property name="artifact.file" location="${dist.dir}/ant-demo.jar"/>

    <!-- 1. Delete all data created from the previous build. -->
    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <!-- 2. Prepare destination directories. -->
    <target name="init">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <!-- 3. Compile application source code using JDK 17. -->
    <target name="compile" depends="init">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               release="17"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <!-- 4. Compile tests with classpath containing application code. -->
    <target name="compile-test" depends="compile">
        <javac srcdir="${test.src.dir}"
               destdir="${test.classes.dir}"
               release="17"
               encoding="UTF-8"
               includeantruntime="false">
            <classpath>
                <pathelement location="${classes.dir}"/>
            </classpath>
        </javac>
    </target>

    <!-- 5. Run tests in a separate JVM and do not ignore errors. -->
    <target name="test" depends="compile-test">
        <java classname="demo.HelloTest"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <pathelement location="${test.classes.dir}"/>
            </classpath>
        </java>
    </target>

    <!-- 6. Only package once tests pass. -->
    <target name="assemble" depends="test">
        <jar destfile="${artifact.file}"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class" value="demo.Hello"/>
            </manifest>
        </jar>
    </target>

    <!-- 7. Run the newly created JAR itself as a smoke test. -->
    <target name="smoke" depends="assemble">
        <java jar="${artifact.file}"
              fork="true"
              failonerror="true">
            <arg value="CI"/>
        </java>
    </target>

    <!-- 8. This is the single standard entry point for local and CI. -->
    <target name="verify" depends="clean,smoke">
        <available file="${artifact.file}"
                   property="artifact.exists"/>
        <fail unless="artifact.exists"
              message="Missing expected artifact: ${artifact.file}"/>
        <echo message="VERIFIED: ${artifact.file}"/>
    </target>

</project>
```

### 4.1. Why Arrange `depends` This Way?

The command `ant -f build.xml verify` requests running target `verify`. Ant sees that `verify` depends on `clean` and `smoke`, so it runs `clean` first, then descends through `smoke`'s dependencies:

```text
verify
├── clean                    [executes first]
└── smoke
    └── assemble
        └── test
            └── compile-test
                └── compile
                    └── init
```

After the dependencies have run, the body of target `verify` executes to confirm the artifact exists and print a completion message.

**Important note on ordering:** Ant deduplicates repeated targets within a single run, yet does not treat `depends` as an arbitrary order. In `depends="clean,smoke"`, `clean` must come before `smoke`. If changed to `depends="smoke,clean"`, the artifact could be deleted immediately after testing.

### 4.2. Why Is `failonerror="true"` Required?

The `<javac>` task fails the build by default on compilation errors. However, for `<java>` running an external program:

```xml
<java classname="demo.HelloTest"
      fork="true"
      failonerror="true">
    ...
</java>
```

- `fork="true"` runs the program in a separate JVM and captures a clear exit status.
- `failonerror="true"` turns a non-`0` exit code into an Ant build failure.
- If the test throws `AssertionError`, `smoke` and `verify` will not run to completion.
- Ant returns a non-`0` exit code to the shell/CI. CI therefore marks the verification step as failed.

Do not wrap the Ant command in shell syntax that intentionally returns `0`, such as `ant verify || true`. Doing so makes CI "green" even when tests actually fail.

### 4.3. Why Separate `assemble` and `smoke`?

The existence of a JAR file does not mean it is runnable. `assemble` verifies packaging capability, while `smoke` tests that exact package with the Java command equivalent to:

```bash
java -jar build/dist/ant-demo.jar CI
```

If `Main-Class` is forgotten in the manifest or classes are missing from the package, the smoke step will fail. For web service projects, smoke tests should run in an isolated environment to avoid occupying real ports or mutating external data, and may require an explicit timeout.

## 5. Running the Same Command on Developer Machines

### 5.1. Preparing the Environment

Requirements:

1. JDK 17 on `JAVA_HOME` and `PATH`, providing `java` and `javac`.
2. Apache Ant 1.10.x on `PATH`.
3. Source structure matching the example.
4. Write permissions to the `build/` directory in the repository.

Check versions:

```bash
java -version
javac -version
ant -version
```

Then stand at the root directory of `ant-demo` and run:

```bash
ant -f build.xml verify
```

The `-f build.xml` option makes clear which buildfile is used. One could simply run `ant` because the project declares `default="verify"`, but in the README and CI **a single consistent form** should be used so the command is easy to search for in logs, scripts, and instructions.

On success, the key part of the log will look similar to:

```text
clean:
init:
compile:
compile-test:
test:
     [java] PASS: 4 checks
assemble:
smoke:
     [java] Hello, CI!
verify:
     [echo] VERIFIED: .../build/dist/ant-demo.jar

BUILD SUCCESSFUL
```

Paths, timings, compilation details, and log formatting depend on the OS and Ant version. What matters is that both test and smoke run, `build/dist/ant-demo.jar` appears, and the Ant process returns `0`.

Run the packaged application:

```bash
java -jar build/dist/ant-demo.jar Local
```

Expected output:

```text
Hello, Local!
```

### 5.2. Running on Windows and Linux/macOS

The same command can be invoked from PowerShell, Command Prompt, Bash, or a CI shell, provided JDK and Ant are on `PATH`:

```text
ant -f build.xml verify
```

In PowerShell, the exit code of the most recent native command is in `$LASTEXITCODE`. In Bash, the exit code is in `$?`. If writing a wrapper script around Ant, preserve this exit code:

```powershell
ant -f build.xml verify
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
```

In a typical pipeline, it is best to invoke Ant directly via a `run` or `sh` step so CI tracks the exit code itself; no wrapper is needed if there is no genuinely auxiliary behavior.

### 5.3. When to Run Smaller Targets?

During development, you can quickly run a single step:

```bash
ant -f build.xml compile
ant -f build.xml test
```

However, before submitting code or accepting CI results, **re-run `verify`** to delete old outputs and execute the full chain. The `ant test` command may reuse class files from a previous run due to incremental compilation; it does not fully verify a “fresh build” like the standard entry point.

## 6. Calling the Exact Same Command in GitHub Actions

Create `.github/workflows/ant-verify.yml`:

```yaml
name: Ant Verify

on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-24.04
    timeout-minutes: 15

    permissions:
      contents: read

    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Setup JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Install Apache Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant

      - name: Show toolchain
        run: |
          java -version
          javac -version
          ant -version

      - name: Verify source and artifact
        run: ant -f build.xml verify

      - name: Preserve verified JAR
        if: success()
        uses: actions/upload-artifact@v4
        with:
          name: ant-demo-jar
          path: build/dist/ant-demo.jar
          if-no-files-found: error
```

Comparison:

| Local | GitHub Actions |
|---|---|
| Install JDK 17 and Ant on the machine | `setup-java` and install Ant on the runner |
| Open terminal at repository root | `actions/checkout` places source in workspace |
| `ant -f build.xml verify` | `run: ant -f build.xml verify` |
| Read `build/dist/ant-demo.jar` | Upload exact `build/dist/ant-demo.jar` on success |
| Developer fixes errors if exit code is non-0 | Job fails and blocks dependent steps |

The workflow only does three CI-specific things: provide the environment, invoke **the same command**, and preserve the artifact. All compilation, testing, packaging, and smoke logic resides in Ant so two different build methods do not diverge.

### 6.1. If Using Jenkins or GitLab CI

The CI configuration changes, **the Ant command stays the same**. Example Jenkins Pipeline step on Linux:

```groovy
stage('Verify') {
    steps {
        sh 'ant -f build.xml verify'
    }
}
```

For a Windows Jenkins agent, use `bat 'ant -f build.xml verify'`. With GitLab CI, place the exact same command under `script`:

```yaml
verify:
  stage: test
  script:
    - ant -f build.xml verify
  artifacts:
    when: on_success
    paths:
      - build/dist/ant-demo.jar
```

These snippets assume the runner already has suitable Ant and JDK installations. Provisioning the toolchain belongs to each platform's runner/container configuration.

## 7. Decisions That Keep Local and CI Truly Identical

### 7.1. Pin Versions and Dependency Sources

In the example, the application only uses the JDK so no libraries need downloading. Real projects needing dependencies (JUnit, Jackson, Spring, JDBC drivers...) must have clear reproducibility rules:

- Specify the **JDK release** explicitly via `release="17"`, rather than accidentally compiling against the newest JDK on a personal machine.
- Standardize the Apache Ant version supported by the project; pin the Ant version in the image/tooling when high stability is required.
- Pin dependency versions using controlled metadata, avoiding automatically fetching “latest” on every run.
- If using Ivy/Maven Resolver, separate the **dependency resolution** step and use caching appropriately; download caches should only accelerate builds, not be a prerequisite for build correctness.
- When supply-chain auditing is required, verify dependency checksums/signatures and record artifact provenance.
- In CI, log actual JDK/Ant versions to diagnose failures that occur only on a specific runner.

The example workflow installing Ant via `apt` is convenient for learning, but package repository versions can change. Strict production pipelines can use a digest-pinned container image or install a fixed Ant release and verify download checksums.

### 7.2. Do Not Rely on Hidden Environment Variables

Avoid writing logic like the following in the buildfile:

```xml
<!-- Anti-pattern: local and CI accidentally run two different paths. -->
<condition property="skip.tests" value="true" else="false">
    <isset property="env.CI"/>
</condition>
```

If machines run `verify` while one machine skips tests, the contract is broken. Environment variables such as `CI=true` should only be used for reporting, log coloring, or features that do not alter verification criteria.

For environment-required configuration, values can be passed via `-Dkey=value`. However, whenever parameters are added, document them clearly in the README and workflow. Ant properties are typically **immutable once set**; properties passed via `-D` take high precedence, so understand how they affect targets and never let untrusted inputs control the `clean` path.

**In particular:** `build.dir` in the example is the location that target `clean` recursively deletes. Do not allow external pipelines or scripts to arbitrarily pass `-Dbuild.dir` pointing outside the expected output region. For projects allowing customizable paths, validate the path before deleting.

### 7.3. Write Artifacts Only to Generated Directories

`clean` is safe when deleting files **created solely by the build**. Maintain clear boundaries:

```text
src/          # source - do not delete
config/       # project configuration - do not delete
build/        # can be deleted and recreated
reports/      # if present, organize under its own retention policy
```

Do not use `<delete dir="."/>` or delete unvalidated custom paths. When running Ant in a container or CI, working directory and write permissions must be explicit.

If the project generates test reports inside `build/reports/`, reports are deleted at the **start** of a `verify` run and remain after completion. CI should upload them in an `if: always()` step so reports are still available when tests fail. In the minimal example, tests only log to the console; no JUnit XML is produced.

### 7.4. Do Not “Swallow Errors” to Make the Pipeline Green

Cases to avoid:

```bash
# Wrong if you expect CI to block every error:
ant -f build.xml verify || true
```

```xml
<!-- Wrong if this is a mandatory check for verify. -->
<java classname="demo.HelloTest"
      fork="true"
      failonerror="false">
    ...
</java>
```

If a runner executes multiple tests and needs to run all of them to collect reports, use a framework that supports aggregating results and then **failing at the end**. The core rule is that the exit code of `verify` must reflect actual quality.

### 7.5. Separate Build/Test from Release

A sound pipeline:

```mermaid
flowchart TD
    A["Push / Pull request"] --> B["Checkout + toolchain"]
    B --> C["ant -f build.xml verify"]
    C --> D{"Exit code = 0?"}
    D -->|No| E["Stop pipeline; preserve logs/reports"]
    D -->|Yes| F["Preserve verified artifact"]
    F --> G{"Allowed to release?"}
    G -->|Not yet| H["Finish verification"]
    G -->|Yes| I["Separate publish/deploy step"]
```

Target `verify` does not need deploy tokens or registry passwords. Secrets should only be granted to protected publish/deploy jobs. On pull requests from forks, the verification pipeline should still be able to run without secrets.

## 8. Extending to JUnit, AntUnit, and Real-World Scenarios

The `main`-based test suite is suitable for illustrating the standard command with minimal dependencies. When upgrading, keep **the `ant -f build.xml verify` interface**, and replace the internal target implementations.

### 8.1. Using JUnit 5

Replace target `test` with a target running `<junitlauncher>` or an equivalent runner. Required elements:

- Compile tests with the JUnit Jupiter API on the classpath.
- JUnit Platform launcher and Jupiter engine on the classpath when running tests.
- Configure the runner to treat test failures as build failures (`haltOnFailure="true"` if using `junitlauncher`).
- Write XML reports to a fixed path, e.g., `build/reports/junit/`.
- Have CI upload reports even when tests fail.

Do not merely compile test sources. `compile-test` succeeding without running the tests is insufficient to declare `verify` successful.

### 8.2. Using AntUnit to Test the Buildfile Itself

For projects with custom tasks, code generation targets, or complex packaging targets, you can add:

```xml
<target name="test-buildfile" depends="compile">
    <au:antunit
        xmlns:au="antlib:org.apache.ant.antunit"
        failOnError="true">
        <fileset dir="test/ant" includes="*-test.xml"/>
        <au:plainlistener/>
    </au:antunit>
</target>
```

AntUnit is an independent Antlib; the AntUnit JAR must be on Ant's classpath (e.g., via `-lib` or installed in the Ant runtime). When adding AntUnit to the standard entry point, ensure local and CI load the Antlib identically. Test buildfiles in a separate workspace/fixture: an AntUnit test calling `clean` on the same `build/` directory can delete classes currently used by another test suite.

In this example, one possible extension is making `assemble` depend on an integration test target, and then having `smoke` depend on `assemble`. The `verify` name remains unchanged.

### 8.3. Multi-Module Projects

If the repository contains multiple `build.xml` files, define **one root entry point** orchestrating modules using `<subant>` or `<ant antfile="...">`. Skeleton example:

```xml
<target name="verify-modules">
    <subant target="verify" failonerror="true">
        <fileset dir="modules"
                 includes="*/build.xml"/>
    </subant>
</target>
```

Modules must ensure independent tests and separate outputs. Determine the order of modules with dependencies rather than relying solely on file listing order. When sharing artifacts between modules, compile dependencies first or use an appropriate dependency manager; do not assume all modules can run in parallel.

If you establish a root `verify` entry point, project documentation should require everyone to use that entry point when validating repository-wide changes.

## 9. Common Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `ant: command not found` | Ant not installed or `PATH` excludes Ant | Install Ant, configure `PATH`, verify `ant -version` |
| `Unable to find tools.jar` or missing `javac` | Running JRE or wrong `JAVA_HOME` | Use JDK 17, check `java` and `javac` |
| `invalid flag: --release` or `release` attribute error | Ant/JDK too old | Update to compatible toolchain |
| `error: release version 17 not supported` | Running JDK older than 17 | Synchronize local and CI JDK |
| Class `demo.HelloTest` not found | Wrong `package`, `srcdir`, or test classpath | Check directory structure and `compile-test` |
| Tests print `PASS` but build packages wrongly | Tests do not inspect actual artifact | Add `smoke`/assertions on JAR contents |
| `BUILD SUCCESSFUL` despite test failure | `failonerror` disabled or shell ignores exit code | Enable fail-fast; propagate exit status properly |
| Local succeeds but CI fails on encoding | Different default charset or locale | Specify `encoding="UTF-8"` and explicit charset on I/O |
| CI reports artifact not found | Upload path differs from `jar destfile` | Use the same path `build/dist/ant-demo.jar` |
| Subsequent builds use stale classes | Not cleaning data or running smaller target | Run canonical `verify` with `clean` |
| `clean` deletes important files | Source/report files placed inside build dir by mistake | Strictly separate source data and generated data |
| Verify takes too long | Re-downloading dependencies, heavy tests, no cache | Cache dependencies, group tests sensibly; keep standard command |

A failure that occurs only on CI typically stems from tool versions, paths, case-sensitive filenames, write permissions, locale, undeclared dependencies, or pre-existing state on a developer machine. First, re-run `verify` on a clean workspace and compare tool version logs.

## 10. Criteria for a Standard Ant Command

A command can serve as a “quality gate” when the following are demonstrated:

| Category | Acceptance Criterion |
|---|---|
| Interface | README and all CI jobs use `ant -f build.xml verify` |
| Entry point | Target `verify` exists in `build.xml` and needs no hidden parameters |
| Fresh build | Old outputs are deleted before compiling |
| Compile | Syntax errors or missing classpath fail the command |
| Test | A failing assertion fails the command |
| Package | Produces the exact artifact at the committed path |
| Smoke | The generated artifact actually runs |
| Exit code | Success = `0`; failure = non-`0` |
| Environment | JDK/Ant versions and dependencies are explicit enough to reproduce |
| CI | Job uses the exit code and uploads the artifact only when verification succeeds |
| Safety | Verify needs no deployment secrets; clean never deletes outside output scope |

When adding new steps such as style checks, static analysis, license scanning, or integration tests, integrate them into the dependency chain of `verify`. Users still have **one command to remember** without needing to know how many internal steps the project has.

## 11. Lab Exercise: Trying to Break the Contract

Using the example project, perform the following scenarios:

1. Run `ant -f build.xml verify` on a clean workspace. Observe the targets and generated JAR.
2. Intentionally modify `Hello.greet` to remove `strip()`. Re-run `verify` and explain why `HelloTest` must fail.
3. Modify `HelloTest` to throw `new AssertionError("simulated failure")`. Confirm no new JAR is packaged during that run because `clean` runs first.
4. Rename `Main-Class` in the `jar manifest` to a nonexistent class. Confirm the `smoke` step catches the error even though `assemble` creates a JAR file.
5. Change `javac release="17"` to a release exceeding the installed JDK. Observe the compile failure and Ant exit code.
6. Run `ant -f build.xml test` and then `ant -f build.xml verify`. Explain why only `verify` guarantees the entire fresh-build pipeline.
7. Add a simple report for test results, store it under `build/reports/`, and configure CI to upload the report even on failure.
8. Move the release target into a separate CI job that runs only after `verify` succeeds; keep secrets restricted to that job.

**Expected outcome:** learners can explain and demonstrate that the same command `ant -f build.xml verify` executed from the project root runs the complete chain clean → compile → test → package → smoke, and any mandatory error blocks CI success.

## 12. References

- [Apache Ant Manual — Using Apache Ant](https://ant.apache.org/manual/using.html): projects, targets, command-line options, and properties.
- [Apache Ant Manual — Target](https://ant.apache.org/manual/targets.html): `depends` relationships and execution order.
- [Apache Ant Manual — Javac](https://ant.apache.org/manual/Tasks/javac.html): Java compilation, `release`, `includeantruntime`.
- [Apache Ant Manual — Java](https://ant.apache.org/manual/Tasks/java.html): running Java programs/JARs, `fork` and `failonerror`.
- [Apache Ant Manual — Jar](https://ant.apache.org/manual/Tasks/jar.html): JAR packaging and manifests.
- [GitHub Docs — Building and testing Java with Ant](https://docs.github.com/en/actions/tutorials/build-and-test-code/java-with-ant): implementing Ant builds in GitHub Actions.
- [Apache AntUnit](https://ant.apache.org/antlibs/antunit/): extending target/buildfile testing when projects have Antlibs and custom tasks.

**Guiding principle:** design `verify` as a build-system product contract: publish the inputs, verification order, artifact, failure conditions, and single invocation command. Then developer machines and CI enforce the same quality standard, and the release process can trust the verified artifact.
