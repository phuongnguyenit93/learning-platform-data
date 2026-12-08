# Practice: Diagnosing Broken Buildfiles and Evaluating Build Design Quality with Apache Ant

## 1. Practice Objectives

A `build.xml` file can be syntactically valid, execute several targets, and finish with `BUILD SUCCESSFUL` yet still harbor design flaws: skipping tests, reusing leftover Java classes from a prior build, omitting resources from packages, or working only on the author's machine.

In this exercise under **Build Tool Ant**, you will perform two related yet distinct activities:

1. **Diagnosing broken buildfiles:** reproduce failures with clear commands, trace root causes across XML, properties, targets, classpaths, inputs, outputs, or exit codes, and fix the right layer.
2. **Evaluating build design quality:** inspect whether the target graph, failure policies, reproducibility, portability, and configuration layout allow others to operate the build reliably long term.

A well-designed buildfile must clearly answer: **where do inputs come from, which target produces which output, what conditions fail the build, and what evidence proves the final deliverable works?**

### Expected Outcomes

After this lesson, learners can:

- Distinguish **XML syntax errors**, **Ant configuration errors**, **task execution errors**, **dependency/classpath errors**, and **design flaws causing false-green builds**.
- Use `ant -p`, `ant -verbose`, `ant -debug`, and task messages to isolate faults.
- Spot concrete issues such as wrong `srcdir`, missing `destdir` creation, missing `depends`, omitted resources, ignored exit codes, and packaging from directories holding stale data.
- Refactor a buildfile into an appropriate `clean → compile → test → package → verify` graph.
- Establish build-design review criteria backed by **real execution evidence** rather than XML brevity or target count.

> **Scope:** examples run on Apache Ant 1.10.x, JDK 17 or higher, and an OS with a standard terminal. The project uses a `main`-based Java test class to avoid downloading JUnit. In real projects, substitute JUnit/TestNG or your chosen test runner while keeping the rule: failing tests must fail the pipeline.

## 2. Diagnostic Model: From Symptom to Root Cause

When Ant fails or produces suspicious results, never patch the final line in the log without first identifying which layer failed.

```text
Command + working directory + environment
                    |
                    v
             Parse build.xml
                    |
             XML parsed cleanly?
                /          \
              No           Yes
               |             |
      Fix XML/encoding       v
                    Load properties, tasks, classpaths
                               |
                         Valid configuration?
                           /        \
                         No         Yes
                          |           |
                  Fix properties      v
                  & dependencies   Run targets
                                      |
                                  Task failed?
                                 /        \
                               Yes         No
                                |           |
                         Real failure       v
                         to isolate    Correct outputs
                                       & tests run?
                                        /    \
                                      No     Yes
                                       |      |
                                 False green  v
                                           Evaluate
                                           quality
```

A passing `ant package` proves only that the targets **configured to execute** completed. If `package` does not depend on `test`, testing does not magically occur.

### Error Categories Worth Distinguishing

| Error Category | Common Signs | Where to Investigate |
| --- | --- | --- |
| XML syntax | `The element type ... must be terminated`, line/column errors | Tag pairing, quotes, `&` escaping, XML encoding |
| Ant configuration | `Target "..." does not exist`, unrecognized task | Target `name`, `depends`, `taskdef`, Ant version |
| Paths / inputs | `srcdir ... does not exist` or missing file | `basedir`, `location`, filenames, checkout directory |
| Compiler / classpath | `cannot find symbol`, `package ... does not exist` | Classpaths, JDK version, generated sources, dependencies |
| Program execution | Non-zero exit code, exception, executable not found | `<java>`/`<exec>`, `fork`, `failonerror`, working directory |
| Target logic | `BUILD SUCCESSFUL` even though tests never ran | `depends` graph, `if`/`unless`, empty targets |
| Packaging | JAR missing classes/resources or containing stale files | `basedir`, `fileset`, `clean`, archive entry list |
| Reproducibility | Two clean runs yield different outputs | Timestamps, dynamic inputs, input ordering, toolchain |

Ant messages are **facts**, not instant conclusions. A classpath error inside `test` might stem from `compile` never running; patching the Java test command while ignoring target dependencies merely masks the bug.

## 3. Creating a Small Java Project for Practice

Use this directory layout:

```text
ant-debug-lab/
├── build-broken.xml
├── build.xml                  # created after fault analysis
└── src/
    ├── main/
    │   ├── java/
    │   │   └── example/
    │   │       └── Greeter.java
    │   └── resources/
    │       └── app.properties
    └── test/
        └── java/
            └── example/
                └── GreeterTest.java
```

Ant will later generate `build/` and `dist/`; these contain no user files that must be preserved.

### Main Source Code

`src/main/java/example/Greeter.java`:

```java
package example;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        return "Xin chào, " + name;
    }

    public static void main(String[] args) {
        String who = args.length == 0 ? "Ant" : args[0];
        System.out.println(greet(who));
    }
}
```

### A Test Check Without External Dependencies

`src/test/java/example/GreeterTest.java`:

```java
package example;

public final class GreeterTest {
    private GreeterTest() {
    }

    public static void main(String[] args) {
        String actual = Greeter.greet("Linh");
        String expected = "Xin chào, Linh";
        if (!expected.equals(actual)) {
            throw new AssertionError(
                "expected=" + expected + "; actual=" + actual);
        }
        System.out.println("TEST PASSED: Greeter.greet");
    }
}
```

If the check fails, the program throws an uncaught `AssertionError` and the JVM exits with a non-zero code. This lets us test Ant's ability to **detect and propagate failures** from a Java process without downloading a test framework.

### Resources That Must Be Packaged

`src/main/resources/app.properties`:

```properties
app.name=ant-debug-lab
app.locale=vi
```

By the end of the exercise, the final JAR must contain both `example/Greeter.class` and `app.properties`, while excluding `example/GreeterTest.class`.

## 4. An Intentionally Broken Buildfile

Create `build-broken.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-debug-lab-broken"
         default="package"
         basedir=".">

    <!-- BUG: actual source directory is src/main/java -->
    <property name="src.dir" value="source"/>
    <property name="out.dir" value="out"/>

    <target name="compile"
            description="Compile application (broken version)">
        <!-- BUG: out/classes not created -->
        <javac srcdir="${src.dir}"
               destdir="${out.dir}/classes"
               includeantruntime="false"/>
    </target>

    <target name="test"
            description="Run tests (broken version)">
        <!-- BUG: does not depend on compile/compile-test -->
        <java classname="example.GreeterTest"
              fork="true"
              failonerror="false">
            <classpath>
                <!-- BUG: tests not compiled and main classes omitted -->
                <pathelement location="${out.dir}/test-classes"/>
            </classpath>
        </java>
    </target>

    <target name="package"
            description="Package JAR (broken version)">
        <!-- BUG: does not depend on compile/test -->
        <mkdir dir="dist"/>
        <!-- BUG: allows uncontrolled updates to stale archive -->
        <jar destfile="dist/demo.jar"
             basedir="${out.dir}/classes"
             update="true"/>
    </target>

</project>
```

The file above is **valid XML syntax** so we can focus on operational and design bugs. It contains several independent flaws; observe each target individually before moving to the fixed version.

### Running Each Scenario

From the project directory:

```bash
ant -f build-broken.xml -p
ant -f build-broken.xml compile
ant -f build-broken.xml test
ant -f build-broken.xml package
```

You do not need to chain them if one command fails; run each one individually and record symptoms. Practice inside a dedicated sandbox directory because `package` may create `dist/`.

| Command | Observable Result on Clean Tree | Bug to Identify |
| --- | --- | --- |
| `ant -f build-broken.xml -p` | Lists targets with `description` | XML parser succeeds; that does not prove targets work |
| `... compile` | Reports `source` does not exist | Wrong `src.dir`; output dir not prepared |
| `... test` | JVM cannot find `GreeterTest`; Ant may still succeed | Tests never compiled, missing classpath, `failonerror="false"` hides error |
| `... package` | Missing `out/classes` and archive errors, or packages stale classes | Missing `depends` and uses `update="true"` |

Exact stdout/stderr text may vary across Ant/JDK versions and directory state. **Never hardcode expected log wording as a pass condition**; check exit codes, which targets actually ran, and resulting output files.

### Why Is the `test` Bug the Most Dangerous?

`failonerror="false"` on `<java>` lets Ant keep going when the Java process exits non-zero. It does not turn a failing test into a passing one; it merely prevents **build status** from reflecting the failure. Any CI checking only Ant's exit code may report green while tests never ran.

Likewise, `<exec>` invoking external tools must manage exit codes. Never treat a printed `echo "Tests passed"` line as proof that tests actually ran.

## 5. Ant's Diagnostic Tools: Using Each for the Right Purpose

### 5.1. Confirming the Command and Loaded Buildfile

```bash
ant -version
java -version
ant -f build-broken.xml -p
```

- `ant -version` identifies the running Ant version.
- `java -version` shows the terminal's JVM; if a launcher or `JAVA_HOME` differs, confirm which JVM Ant actually uses.
- `-f` selects an explicit buildfile to avoid running a different `build.xml` by mistake.
- `-p`/`-projecthelp` prints declared targets, especially those with `description`. Internal targets without descriptions may be omitted.

When an error occurs only in CI, record the **working directory**, checkout path, `JAVA_HOME`, `ANT_HOME` (if used), and full command line. A valid target executed from the wrong directory still looks like "Ant configuration is broken."

### 5.2. Increasing Log Detail Purposefully

```bash
ant -f build-broken.xml -verbose compile
ant -f build-broken.xml -debug compile
```

- `-verbose` is usually sufficient to inspect tasks, matched files, and arguments.
- `-debug` prints extensive detail on properties, targets, classpaths, and internal resolution; use it when normal logs fail to explain behavior.
- With long outputs, focus on **the first meaningful error message**, the tasks immediately preceding it, and their inputs. Later exceptions in the log are often cascading consequences.

Logs can be redirected to a file in test environments:

```bash
ant -f build-broken.xml -verbose compile > ant-compile.log 2>&1
```

This redirection syntax applies to Bash and common POSIX shells; stream syntax differs in PowerShell, especially with native commands. **Before sharing logs**, scrub any tokens, passwords, URLs with credentials, private paths, or sensitive data emitted by `-debug`.

### 5.3. Determining Whether an Outcome Is a Real Failure or a False Green

In Bash, run two separate commands to inspect the exit code:

```bash
ant -f build-broken.xml test
echo "Ant exit status: $?"
```

In PowerShell:

```powershell
ant -f build-broken.xml test
Write-Output "Ant exit status: $LASTEXITCODE"
```

If Java logs `ClassNotFoundException` yet Ant exits `0` because `failonerror="false"`, that is a **failure-reporting design bug**. Fixing `failonerror`, compiling tests, and wiring dependencies addresses the root cause.

### 5.4. When to Use `ant -diagnostics`?

```bash
ant -diagnostics
```

This prints version and environment diagnostics for Ant and Java, useful when developer machines and CI behave differently or optional tasks cannot be found. It **does not** run targets and cannot tell if tests were skipped. Run it only when checking environment issues, and handle logs carefully since environment dumps can expose internal details.

### 5.5. Testing One Target Before Running the Whole Chain

When debugging a buildfile, invoke the smallest target capable of reproducing the symptom:

```bash
ant -f build-broken.xml compile
ant -f build-broken.xml test
ant -f build-broken.xml package
```

Run top-level composite targets only after understanding individual parts. This avoids mistaking "compile never ran" for "packaging is broken."

## 6. Fixing XML Errors Before Investigating Target Logic

A buildfile may fail to parse at all, meaning **no targets ran**. Example invalid XML:

```xml
<target name="compile">
    <mkdir dir="build/classes">
</target>
```

`<mkdir>` is unclosed; write:

```xml
<target name="compile">
    <mkdir dir="build/classes"/>
</target>
```

Likewise, `&` inside attributes or XML text must be escaped when not part of a valid entity:

```xml
<!-- Invalid if writing raw & between words -->
<echo message="compile & package"/>

<!-- Valid -->
<echo message="compile &amp; package"/>
```

XML differs from shell syntax: quotes around XML attributes do not split arguments on whitespace. For paths inside built-in tasks, do not include literal quote characters inside filenames.

**Order of work:** fix parser errors first; only once `ant -p` reads targets cleanly should you analyze `depends` logic and tasks. A parser line/column error is a starting clue, not proof the issue sits exclusively on that exact line.

## 7. Mapping Root Causes for Broken Buildfiles

Before rewriting `build.xml`, document every defect cleanly:

| Symptom | Evidence | Root Cause | Required Fix |
| --- | --- | --- | --- |
| `compile` misses sources | Logged path is `source` | Property mismatches `src/main/java` layout | Define `src.main.dir` accurately and independently |
| Compiler has nowhere to write | `destdir` does not exist | Target omits creating output directory | Create via `<mkdir>` in a prerequisite target |
| `test` cannot find class | No `build/test-classes` | Tests were never compiled | Add `compile-tests` depending on main compilation |
| `test` hides process failure | Java exits non-zero yet Ant passes | `failonerror="false"` | Set `failonerror="true"` with `fork="true"` |
| `package` skips tests | Log lacks `test` target | Missing `depends="test"` | Enforce an explicit dependency path |
| JAR missing resources | No `app.properties` in archive | Missing resource copy step | Copy into class output before packaging |
| Archive retains stale bytes | `update="true"` without clean | Unverified incremental packaging | Use clean outputs / disable `update` in verification path |
| Stale files reused after failed build | Outputs not isolated and cleaned | No clean-build contract | Provide scoped `clean` invoked explicitly by CI |

This serves as a **map to fix actual root causes**, rather than randomly editing whichever XML line sits nearest the error message.

### Watch Out for Immutable Properties

Ant generally treats properties as **set once**: a later declaration does not overwrite an earlier one. For example:

```xml
<property name="build.dir" value="out"/>
<property name="build.dir" value="build"/>
<echo message="build.dir=${build.dir}"/>
```

Normally the log still prints `out`. Therefore, do not "fix" a path by appending a duplicate property at the bottom of the file; edit the effective declaration or support explicit `-D...` overrides.

If using `<property environment="env"/>`, OS variables become Ant input properties; their presence is not guaranteed across operating systems or CI runners. Avoid relying on developer-specific absolute paths.

## 8. Redesigning the Target Graph Before Editing Tasks

For this project, an appropriate sequence is:

```text
clean                    (invoked explicitly for clean builds)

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
verify
```

- `prepare` creates build output directories.
- `compile-main` compiles production sources only.
- `copy-resources` places runtime resources into the classes tree.
- `compile-tests` compiles tests into a separate output directory using main classes on its classpath.
- `test` runs the test process and propagates failures.
- `package` archives **only** the main classes tree.
- `verify` confirms the JAR exists and computes SHA-256.
- `clean` deletes only the project's `build/` and `dist/` directories, never `src/` or non-build files.

Why shouldn't `clean` be an automatic dependency of every target? During local development, incremental builds save time. When proof against stale outputs is required, CI explicitly runs `ant clean verify`. This separates **run policy** from the **artifact production graph**.

## 9. Fixed Reference `build.xml`

Create the new `build.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-debug-lab"
         default="verify"
         basedir=".">

    <!-- Inputs tracked in the repository -->
    <property name="src.main.dir" location="src/main/java"/>
    <property name="src.test.dir" location="src/test/java"/>
    <property name="res.main.dir" location="src/main/resources"/>

    <!-- Outputs created strictly by the build -->
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir"
              location="${build.dir}/test-classes"/>
    <property name="dist.dir" location="dist"/>
    <property name="jar.file" location="${dist.dir}/demo.jar"/>

    <target name="clean"
            description="Remove outputs generated by Ant">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${test.classes.dir}"/>
    </target>

    <target name="compile-main"
            depends="prepare"
            description="Compile application source code">
        <javac srcdir="${src.main.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"
               release="17"
               debug="true"/>
    </target>

    <target name="copy-resources" depends="compile-main">
        <copy todir="${classes.dir}">
            <fileset dir="${res.main.dir}">
                <include name="**/*"/>
            </fileset>
        </copy>
    </target>

    <target name="compile-tests"
            depends="copy-resources"
            description="Compile tests into a separate directory">
        <javac srcdir="${src.test.dir}"
               destdir="${test.classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"
               release="17">
            <classpath>
                <pathelement location="${classes.dir}"/>
            </classpath>
        </javac>
    </target>

    <target name="test"
            depends="compile-tests"
            description="Run mandatory checks">
        <java classname="example.GreeterTest"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <pathelement location="${test.classes.dir}"/>
            </classpath>
        </java>
    </target>

    <target name="package"
            depends="test"
            description="Build JAR only after tests pass">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${jar.file}"
             basedir="${classes.dir}">
            <manifest>
                <attribute name="Main-Class"
                           value="example.Greeter"/>
            </manifest>
        </jar>
    </target>

    <target name="verify"
            depends="package"
            description="Verify artifact and checksum">
        <available file="${jar.file}"
                   property="jar.exists"/>
        <fail unless="jar.exists"
              message="Packaged JAR was not found"/>

        <checksum file="${jar.file}"
                  algorithm="SHA-256"
                  property="jar.sha256"/>
        <echo message="Artifact: ${jar.file}"/>
        <echo message="SHA-256: ${jar.sha256}"/>
    </target>

</project>
```

This is a reference implementation for **the stated project layout**, not a drop-in template for every system. Real projects must adjust dependency resolution, test suites, Java versions, archive types, generated sources, and release checks.

### Notable Design Decisions

**1. Paths declared with `location`.** Ant resolves them relative to `basedir`, reducing sensitivity to external working directories.

**2. No accidental test compilation into production.** `src/main/java` and `src/test/java` use separate output directories. `<jar>` reads only `build/classes`.

**3. Complete dependency edges.** Running `ant package` automatically runs compilation, resource copying, and tests; tests cannot be skipped by forgetting a target name.

**4. Failing tests fail Ant.** `<java fork="true" failonerror="true">` propagates non-zero child JVM exit codes into target status.

**5. No incremental `update="true"` on the verification path.** Clean builds determine the exact entry set. If optimizing incremental builds later, enforce a policy ensuring deleted sources do not linger in archives.

**6. Separation between "building the artifact" and "verifying the artifact."** `verify` checks file existence and logs a digest for traceability, though it is not yet a two-run reproducibility test.

**7. Only `clean` deletes generated folders.** Never run `<delete dir="${basedir}"/>` or delete paths outside build-owned directories.

## 10. Re-Running and Recording Practice Evidence

From the project directory, run:

```bash
ant -f build.xml -p
ant -f build.xml clean verify
jar tf dist/demo.jar
java -jar dist/demo.jar
```

Expected from the sample sources:

- `test` prints `TEST PASSED: Greeter.greet` and exits normally.
- `verify` confirms `dist/demo.jar` and prints the SHA-256 checksum.
- `jar tf` lists `example/Greeter.class`, `app.properties`, and the manifest, without `example/GreeterTest.class`.
- `java -jar` prints `Xin chào, Ant`.

Checksums may vary across runs if JAR entry metadata differs. When evaluating reproducibility, run two independent clean builds and compare digests, entry lists, and metadata; never assume determinism from a single run.

### Negative Testing to Guard Against False Greens

Modify the test in your practice project:

```java
String expected = "Intentional mismatch";
```

Then run:

```bash
ant -f build.xml clean verify
```

With proper configuration, the test fails and Ant must exit with an error; `package` and `verify` must not run after test failure. **Revert the test** after observing.

This experiment is valuable because a pipeline can pass hundreds of times while silently hiding broken checks unless fail-fast behavior has been verified. Test in a sandbox without harming production data.

### Testing from a Clean Checkout

One way to rule out "passes thanks to leftover data" is copying the source tree to an isolated directory and running:

```bash
ant -f build.xml clean verify
```

If the build passes only after running some undocumented manual command not declared in `depends`, there is a hidden dependency or missing setup step. Never "fix" this by committing `build/` from a developer machine; model the file generation and target explicitly inside the build.

## 11. Subtle Ant Bugs When XML Is Still Valid

### 11.1. `if` and `unless` on Targets Check *Property Existence*

Example:

```xml
<property name="skip.tests" value="false"/>

<target name="test" unless="skip.tests">
    <echo message="Run tests"/>
</target>
```

Beginners often expect `skip.tests=false` to let the target run. However, target `unless` checks **whether the property is defined**, so because `skip.tests` exists, the target is skipped. This is a frequent cause of false-green builds when boolean flags are stored as strings.

A clearer pattern creates a conditional property only when skipping is requested:

```xml
<condition property="tests.skipped">
    <equals arg1="${skip.tests}" arg2="true"/>
</condition>

<target name="test" unless="tests.skipped">
    <!-- Real test runner, not just echo -->
</target>
```

If `skip.tests` might be unset, set a default or handle unset values right before `<condition>`. On release paths, default policy should **never skip tests**. The `echo` placeholder does not replace a real test runner.

### 11.2. Mixing `<antcall>` with `depends` Obscures Control Flow

Example:

```xml
<target name="package">
    <antcall target="compile-main"/>
    <jar destfile="dist/demo.jar" basedir="build/classes"/>
</target>
```

`<antcall>` runs the target in a child Ant project with separate property/reference scoping; it is not equivalent to a simple `depends` edge. Unless specifically required, express dependencies cleanly:

```xml
<target name="package" depends="compile-main">
    <!-- Packaging step after compilation -->
</target>
```

Use `depends` whenever a target genuinely depends on another target's outputs. Re-running work multiple times via `antcall` or mutating properties along branches reduces maintainability.

### 11.3. Hardcoding Machine-Specific Paths

```xml
<property name="lib.dir" value="C:\Users\Dev\Desktop\libs"/>
```

This may work on one machine yet fails on Linux runners or teammates' clones. Prefer project-relative inputs or documented contract properties:

```xml
<property name="lib.dir" location="lib"/>
```

When libraries come from an artifact repository, use controlled dependency resolution with pinned versions instead of pointing at personal folders.

### 11.4. Overly Broad `clean` Targets

Dangerous configuration:

```xml
<target name="clean">
    <delete dir="${basedir}"/>
</target>
```

`basedir` is the project root; deleting it can wipe source code. A clean target must delete only **build-owned generated directories**, such as `build/` and `dist/`, and guard against properties overridden from the CLI.

### 11.5. Test Classpath Leaking into Release JARs

Using `<jar basedir="build">` instead of `build/classes` can bundle `test-classes`, test reports, and intermediate files into the archive. Inspect `jar tf` and audit **the full entry set**, not just the presence of one main class.

### 11.6. Ambiguous Encoding Settings

If sources are saved in UTF-8 yet compilation relies on platform default charsets, Vietnamese strings can corrupt across machines. Declare:

```xml
<javac srcdir="src/main/java"
       destdir="build/classes"
       encoding="UTF-8"
       includeantruntime="false"
       release="17"/>
```

In real targets, ensure `build/classes` exists beforehand. `encoding` governs **Java source file contents**; it does not automatically solve Unicode filename issues or archive encodings across OSes.

### 11.7. Mismatched Java Versions

A build may pass on a newer JDK yet fail on an older production runtime. Set an appropriate `release` to constrain APIs and bytecode, verify the actual JDK in use, and do not trust `java -version` alone if Ant forks a different compiler.

### 11.8. Download/Exec Tasks Succeeding with Bad Data

If Ant runs `<get>` to fetch dependencies or `<exec>` to generate code, exit code 0 alone does not guarantee valid checksums or schemas. For external artifacts, pin versions, trusted sources, and verify digests. For `<exec>`, propagate non-zero exit codes and validate output files.

## 12. Evaluating Build Design Quality with Verifiable Criteria

To review a `build.xml`, examine both **design** and **runtime evidence**. Pretty comments and clean target names cannot compensate for skipped tests. Conversely, a build passing today does not guarantee maintainability as modules grow or CI runners change.

A practical review rubric uses 10 criteria, scored **0 to 2** each:

- **0 points:** mechanism missing or obvious design flaw.
- **1 point:** mechanism exists but is incomplete or lacks execution evidence.
- **2 points:** consistent design backed by evidence from commands, logs, and artifacts.

| Criterion (max 2 pts) | Signs of Strong Design | Evidence to Collect |
| --- | --- | --- |
| 1. Target graph | Targets express exact order and dependencies, no missing/redundant steps | `ant -p`, target logs, `depends` diagram |
| 2. Failure detection | Compiler/test/package errors fail the build; no false greens | Deliberate failure tests and exit codes |
| 3. Explicit inputs | Sources, dependencies, configs/versions come from known sources | Input list, commit, toolchain versions |
| 4. Clean builds | No reliance on stale outputs; `clean` removes only outputs | Build from clean checkout, `clean` scope audit |
| 5. Output separation | Main/test classes, resources, reports, artifacts use distinct folders | `build/` and `dist/` trees |
| 6. Accurate packaging | Correct main class, resources, runtime deps, and distribution format | `jar tf`, manifest, smoke test |
| 7. Portability | No hardcoded local paths; explicit encoding | Runs across CI and target environments |
| 8. Build safety | No secret leaks, no broad deletes, external inputs controlled | Review `delete/exec/get` tasks and runner permissions |
| 9. Observability & diagnostics | Logs show targets, failures, and artifacts; CI archives useful evidence | Logs, reports, exit codes, checksums |
| 10. Maintainability | Centralized properties, clear target roles, minimal duplication, extensible | `build.xml` structure and ease of adding tests/modules |

**Maximum score: 20 points.** This is a **lesson discussion rubric**, not an official Apache Ant standard, nor a replacement for engineering reviews. Reference bands:

- **18–20:** design is solid for consideration as a primary pipeline, provided domain-specific requirements are also met.
- **14–17:** good baseline structure, though identified gaps need fixing.
- **0–13:** significant risks remain; fix correctness, fail-fast behavior, and input controls before optimizing speed.

**High scores never excuse critical defects.** A build that wipes source files, leaks secrets, or ignores test failures is unfit for release regardless of points earned on other criteria.

### Applying the Rubric

For `build-broken.xml`, several 0-point scores jump out immediately:

- Target graph: `package` omits `compile` and `test` dependencies.
- Failure detection: `failonerror="false"` hides test exit codes.
- Clean builds: lacks `clean`, updates archives over potentially stale data.
- Packaging: omits `app.properties` and manifest `Main-Class`.

For the reference `build.xml`, mechanisms are solid, yet **2 points** per criterion should only be awarded after running tests and gathering real evidence. Never assume "100% correct" solely from reading XML.

## 13. Investigation Report Template for Build Reviewers

For each bug, record a reproducible entry:

```text
Buildfile: build-broken.xml
Commit: <git-commit>
Ant/JDK: <versions>
Command: ant -f build-broken.xml test
Environment: <OS, working directory, relevant vars>

Observed:
  Java process: failed to find example.GreeterTest
  Ant process: ended successfully because failonerror=false

Expected:
  Required test must execute and fail the Ant build if failing

Root cause:
  Missing compile-tests dependency and incorrect test classpath;
  failonerror=false suppresses nonzero child process status

Change:
  compile-tests depends on main compilation;
  test depends on compile-tests;
  java uses both class dirs and failonerror=true

Verification:
  1) Test passes on valid source
  2) Deliberately incorrect assertion fails Ant
  3) package is not executed after test failure
```

Replace placeholders with facts from an actual run. Never record tokens or passwords in reports. A strong report captures **reproduction steps**, **observations**, **root cause**, **fix**, and **post-fix verification**.

### Treating Symptoms vs. Fixing Root Causes

If `test` cannot find `GreeterTest`, manually copying a `.class` file into the test folder might make the next run pass—yet creates a hidden dependency. The real fix puts `compile-tests` in the DAG with the right classpath.

If `package` lacks a resource, copying that resource afterward produces an unrepeatable side artifact outside the pipeline. The real fix inserts `copy-resources` prior to `package` and verifies the archive contents.

If a build relies on manual local setup commands for secrets, standardize that as a properly scoped CI step rather than baking secrets into buildfiles for convenience.

## 14. Verifying Reproducibility and Artifact Completeness

Two runs can both report `BUILD SUCCESSFUL` yet yield different deliverables. Define exact comparison goals:

- **Completeness:** do two archives or `dist/` directories contain the exact required file set?
- **Contents:** do SHA-256 digests match across compared artifacts?
- **Runtime contract:** does the application launch and behave via its documented deployment command?
- **Independence:** does building from a clean checkout succeed without personal caches or prior machine outputs?

Bash example:

```bash
ant -f build.xml clean verify
mkdir -p ../ant-evidence/run-1
cp dist/demo.jar ../ant-evidence/run-1/demo.jar

ant -f build.xml clean verify
mkdir -p ../ant-evidence/run-2
cp dist/demo.jar ../ant-evidence/run-2/demo.jar

sha256sum ../ant-evidence/run-1/demo.jar
sha256sum ../ant-evidence/run-2/demo.jar
```

Run these only inside a practice workspace, keeping snapshot folders outside `build/` and `dist/`. If the two digests differ, compare extracted entry contents and check timestamps, entry ordering, compression, and manifest attributes. If digests match, that strongly verifies byte equality for **those two JARs**, though not that every upstream input or build environment is immutable.

When fixing broken buildfiles, prioritize **target and artifact correctness first**, before optimizing build speed or full reproducibility.

## 15. Adding Checks to CI After Fixing

A minimal CI job for the sample project:

```yaml
name: Ant build checks

on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-24.04

    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Prepare Ant
        run: |
          sudo apt-get update
          sudo apt-get install -y ant
          ant -version
          java -version

      - name: Clean compile, test, package and verify
        run: ant -noinput -f build.xml clean verify

      - name: Inspect artifact and smoke test
        run: |
          jar tf dist/demo.jar
          java -jar dist/demo.jar

      - name: Upload verified candidate
        uses: actions/upload-artifact@v4
        with:
          name: ant-debug-lab
          path: dist/demo.jar
          if-no-files-found: error
```

This is a **CI illustration**, not a tested configuration for every repository. Ant installed via `apt-get` may change as OS repositories update; projects requiring strict reproducibility should lock toolchains through managed setups. Never grant production release rights or deployment secrets to workflows executing unreviewed code or untrusted `build.xml` changes.

What must remain invariant is that **if compile, test, or verify fails, artifact upload must never run as if the build succeeded**. Add structured test reports, dependency scans, and ZIP/JAR content checks as the project scales.

## 16. Extension Diagnostic Exercises

These exercises can be performed independently after finishing the main example. Change only one factor at a time to isolate its effect.

### Exercise A — Misnamed Target

Change `depends="compile-tests"` to `depends="compile-test"` in `test` without creating `compile-test`. Run `ant test` and read the error. Explain why this is a **DAG configuration error**, not a Java compiler error.

### Exercise B — Tests Skipped Due to Property Existence

Add:

```xml
<property name="skip.tests" value="false"/>
<target name="test" unless="skip.tests">
    <!-- Run test runner -->
</target>
```

Observe how the target gets skipped even though the string value is `false`. Propose using `<condition>` to separate boolean meaning from property existence.

### Exercise C — Green Build Despite Failing Tests

In the reference `build.xml`, temporarily set `failonerror="true"` to `false`, then make `GreeterTest` fail. Observe Ant's exit code and its effect on `package`. Restore `failonerror="true"` afterward and verify the pipeline fails properly.

### Exercise D — Forgotten Resources

Temporarily remove `<copy>` inside `copy-resources` and run a clean build. Compare `jar tf` before and after. Add a check loading `app.properties` from the classpath to demonstrate that packaging only main classes is insufficient.

### Exercise E — Stale File Risk

Add an arbitrary resource, build the JAR, then delete that resource from `src/main/resources`. Run once without `clean` and once with `clean`, comparing JAR contents. Observe how leftover generated files corrupt package contents, then refine your clean/staging/packaging policy.

### Exercise F — Paths Containing Spaces

Move the project into a directory named `Bài thực hành Ant`. Run from the parent directory:

```bash
ant -f "./Bài thực hành Ant/build.xml" clean verify
```

Observe the difference between quoting paths in the **shell** versus using `location` properties **inside Ant**. Evaluate buildfile portability based on what you observe.

### Exercise G — Evaluating Another Project's Buildfile

Take an authorized buildfile and write a review report using the 10 criteria in Section 12. For each criterion, record:

1. Findings grounded in XML, logs, and artifacts.
2. Score 0/1/2 with justification.
3. The single highest-value concrete improvement.
4. Verification steps after making the change.

Never award `2` points merely because a target named `test` exists; require proof of an actual test runner and fail-fast enforcement.

## 17. Self-Check Questions

1. Why does `BUILD SUCCESSFUL` not prove an application was fully compiled, tested, and packaged?
2. What is the difference between a malformed XML error and a missing-target error?
3. When `test` reports a missing class, which targets and classpath entries should you inspect?
4. Why can `<java fork="true" failonerror="false">` cause CI to report false greens?
5. How does `depends="test"` on `package` protect the release contract?
6. Why must `clean` delete only build-owned directories?
7. Does setting `skip.tests=false` allow a target with `unless="skip.tests"` to execute?
8. If a JAR is created without `app.properties`, which targets likely hold the root cause?
9. When should you use `-verbose`, and when are `-debug` or `-diagnostics` warranted?
10. What type of evidence is required for any criterion in the design rubric to earn top marks?
11. Why can two successful JAR builds still yield different checksums?
12. If a pipeline passes only after someone manually ran an undocumented script beforehand, what design flaw does that indicate?

## 18. Practice Summary

Diagnosing broken Apache Ant buildfiles means **reproducing exact symptoms, identifying affected targets and inputs, fixing the root cause, and verifying the outcome**. Parser errors come first; path/classpath bugs require inspecting resolved values; target-logic flaws require checking `depends` and confirming tests actually run; false greens require testing exit codes under deliberate failures.

Evaluating build design quality requires examining **correctness, accurate failure propagation, clean outputs, reproducibility, portability, safety, and maintainability**. A trustworthy `build.xml` does not merely pass on its author's machine: it lets anyone execute from a clean checkout, understand why each step runs, and verify final deliverables with concrete evidence.
