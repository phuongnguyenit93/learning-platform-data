# Multi-Module Reactor: `-ff`, `-fae`, `-fn` Policies and Their Impact on the Maven Exit Code

## 1. The Real-World Problem

In a Java project with multiple Maven modules, one failing module can derail the entire build chain. However, **how Maven reacts after the first failure** and **the exit code returned to the terminal/CI** are not a single thing.

Three important Reactor options:

~~~bash
mvn -ff verify
mvn -fae verify
mvn -fn verify
~~~

- `-ff`, `--fail-fast`: **stop early when encountering a project failure**. This is the **default** of the Maven Reactor if no other policy is passed.
- `-fae`, `--fail-at-end`: **continue unaffected modules** and still report failure at the end if any module failed.
- `-fn`, `--fail-never`: **do not use reactor project failures to make the Maven process return an error exit code**. Modules can fail while the command still returns exit code `0`. The Reactor also attempts to run modules depending on the failed module, even though they may fail downstream.

**Most important point for CI/CD:** `-fae` still keeps a non-zero exit code when an error occurs. `-fn` can make a CI job report green despite test/build failures. Never equate **`exit code 0` from `-fn`** with **all modules `SUCCESS`**.

Examples are based on Maven **3.9.x**, Java **17**, Compiler Plugin **3.14.1**, Surefire **3.5.4**, JAR Plugin **3.4.2**, and JUnit Jupiter **5.11.4**. Versions are pinned for reproducibility, not claimed to be the latest.

### Objectives

After this lesson, you will be able to:

1. Explain the Reactor, dependency graphs, and the meaning of `SUCCESS`/`FAILURE`/`SKIPPED`.
2. Accurately compare `-ff`, `-fae`, and `-fn` behavior in a reactor containing both dependent and independent modules.
3. Understand why `-fae` continues independent modules yet does not necessarily attempt modules depending on a failed module.
4. Understand why `-fn` attempts dependent modules and still returns `0` even when multiple modules fail.
5. Run a reactor with three Java 17 child modules, intentionally triggering JUnit failures without breaking Java syntax.
6. Capture and check Maven exit codes in Bash, PowerShell, Windows CMD, and CI scripts.
7. Distinguish failure policies from `-DskipTests`, `maven.test.failure.ignore`, `-pl`, `-am`, `-amd`, and `-rf`.
8. Choose the right policy when wanting fast feedback, collecting multiple errors, or protecting release gates.

---

## 2. How Does the Maven Reactor Handle Multiple Modules?

A root POM can use:

~~~xml
<packaging>pom</packaging>
<modules>
    <module>math-core</module>
    <module>math-cli</module>
    <module>audit-tool</module>
</modules>
~~~

When calling `mvn verify` at root, the Maven Reactor collects modules, orders them by relationships, builds them, and prints a summary. Distinguish two structures:

- **Aggregation:** root `<modules>` gathers modules to run in the same reactor.
- **Inheritance:** child `<parent>` inherits `groupId`/`version`/properties/plugins from the parent. The two relationships are not synonymous; e.g., aggregation can exist without parent inheritance.

In this lesson:

~~~text
reactor-failure-demo (root POM)
       |
       +------------ math-core ------------+
       |                                   |
       |                                   v
       |                                math-cli
       |
       +------------ audit-tool (independent)
~~~

`math-cli` explicitly declares a Maven dependency on `math-core`. `audit-tool` does not depend on those two modules. Therefore a failure in `math-core` **affects downstream `math-cli`**, while `audit-tool` can still build independently.

### 2.1. Build Order Is Not Just `<modules>` Line Order

Maven 3 Reactor sorting considers actually declared relationships: project dependencies, plugin dependencies, build extensions, and `<modules>` order when no other constraints apply. Merely placing versions in `dependencyManagement` or `pluginManagement` **does not create a dependency edge** determining order.

If project A needs B's classes/artifact, B must be built before A in a valid reactor. In parallel builds, non-dependent branches can run concurrently.

### 2.2. Reactor Summary and Exit Code Are Two Layers of Information

Abbreviated log example:

~~~text
Reactor Summary for reactor-failure-demo 1.0.0:

reactor-failure-demo ........ SUCCESS
math-core ................... FAILURE
math-cli .................... SKIPPED
audit-tool .................. SUCCESS
~~~

This is an **illustration**, not verbatim full Maven output. Three statuses:

- `SUCCESS`: the project completed its requested goals/phases in this run.
- `FAILURE`: the project encountered an error Maven considers a build failure.
- `SKIPPED`: the project did not complete as requested, e.g., due to policy or depending on a failed project.

**`SKIPPED` does not mean `PASSED`.** A skipped module provides no evidence that tests pass.

**Exit code** is the numeric return status of the **overall Maven process**: `0` typically indicates command success; non-zero indicates error. CI relies primarily on this number rather than parsing every Reactor Summary line. `-fn` alters that relationship significantly.

---

## 3. Summary Table of Failure-Handling Policies

| Flag | Long Name | After First Error | Unstarted Independent Module | Module Depending on Failed Project | Exit Code on Reactor Failure |
| --- | --- | --- | --- | --- | --- |
| `-ff` | `--fail-fast` | Stops reactor early | Typically `SKIPPED` if unstarted | Typically `SKIPPED` | **Non-zero** |
| `-fae` | `--fail-at-end` | Continues unaffected modules; reports errors at end | Continues, can be `SUCCESS` or `FAILURE` | Typically `SKIPPED` due to failed dependency | **Non-zero** |
| `-fn` | `--fail-never` | Attempts to continue even dependent modules | Attempted to build | Attempted, yet may fail downstream | **`0`** for reactor project failures handled by policy |

When a build has **no errors**, all three modes normally return `0`.

With a standard JUnit assertion failure in the reactor, `-ff` and `-fae` return a non-zero code (typically `1` in Maven CLI), whereas `-fn` can return `0` even though some modules are `FAILURE`.

**Limitation:** an error *before Maven even runs the reactor*—such as `mvn` not found, JVM failing to start, Maven Wrapper failing to download a distribution, or shell kill—is **not guaranteed to be masked by `-fn`**. Never claim `-fn` turns every OS-level error into exit code `0`.

### 3.1. Why Not Say Every Failure Always Returns Exactly `1`?

Maven and the wrapper can return different non-zero codes depending on failure layer, environment, or termination signal. For a CI gate, what matters is **zero vs. non-zero**. Examples mentioning "typically `1`" reflect ordinary unit test failures, not a deterministic rule for every startup/CLI/JVM error.

### 3.2. `-ff` Is the Default

These two commands select the same default Reactor failure policy:

~~~bash
mvn clean verify
mvn -ff clean verify
~~~

If the goal is fast feedback after the first error, you do not need to pass the flag, though writing `-ff` explicitly in scripts helps readers see the intent.

---

## 4. Analyzing `-ff` (fail-fast)

When a running module fails, fail-fast stops further reactor execution. In a **sequential** build, subsequent unstarted modules are typically marked `SKIPPED`.

Example:

~~~text
root POM       SUCCESS
math-core      FAILURE  <-- test failure encountered
math-cli       SKIPPED
audit-tool     SKIPPED

Process exit: nonzero
~~~

Even though `audit-tool` does not depend on `math-core`, it remains unrun because `-ff` **stops the reactor**, not just the dependent branch.

### When Does It Make Sense?

- Local developer runs, wanting to see the first error as fast as possible.
- Very large projects where remaining work has little value once an infrastructure module fails.
- CI jobs prioritizing fail-first speed without needing independent failures bundled in one run.

### When Is It Not Enough?

In a monorepo with many independent modules, an early error hides results from other modules, forcing you to fix and re-run just to discover other errors. When wanting broader diagnostics, `-fae` is more helpful.

---

## 5. Analyzing `-fae` (fail-at-end)

`-fae` preserves project failure information while continuing parts of the reactor **unaffected by the failed module**.

~~~text
root POM       SUCCESS
math-core      FAILURE
math-cli       SKIPPED (dependency on core failed)
audit-tool     SUCCESS (independent)

Process exit: nonzero
~~~

**"Fail at end" does not mean "the build will succeed at the end."** The true meaning: independent modules are attempted, and the overall reactor still fails if any failure occurred.

### Why Is `math-cli` Skipped?

`math-cli` has a dependency edge to `math-core`. When `math-core` fails, the Reactor does not treat core's artifact/source as a successfully built input for downstream. Thus `-fae` skips `math-cli`. This is safe, correct behavior: do not report `math-cli` passed verification when a mandatory input failed.

### Why Does `audit-tool` Still Run?

It has no dependency edge to `math-core` or `math-cli`. It is a viable independent branch, so `-fae` continues building and testing `audit-tool`.

### Benefit for CI

`mvn -fae clean verify` is often a strong choice for monorepos: **multiple independent modules report errors in a single run**, while the job still exits non-zero to block merges/deploys if any important project failed.

---

## 6. Analyzing `-fn` (fail-never)

`-fn` is designed **not to let project/module failures make the Maven process exit with an error**. Even when build failures occur in the reactor, the exit code can be `0`.

~~~text
root POM       SUCCESS
math-core      FAILURE
math-cli       attempted to build despite depending on core
audit-tool     attempted to build

Process exit: 0 for reactor failures
~~~

**Maven still logs errors and Reactor Summary shows `FAILURE`.** `-fn` does not fix Java syntax, assertions, dependency resolution, or missing artifacts.

Subtle difference between `-fae` and `-fn`: Maven documentation notes fail-never still **attempts to run dependent projects**, whereas fail-at-end normally skips affected projects. If core fails in the `test` phase, compiled classes may exist while the JAR was not packaged in that run. `math-cli`'s outcome afterward varies depending on reactor workspace and dependency resolution; it may build or fail downstream.

### Primary Risk

If CI checks only the numeric exit code, a job using `-fn` can **report `SUCCESS` despite Surefire/Failsafe tests `FAIL`ing**. Therefore:

- Never use `-fn` as the main PR/release gate.
- Never treat process exit `0` as proof all modules `SUCCESS`ed when `-fn` is present.
- If best-effort diagnostics are genuinely needed, enforce an **independent mandatory quality gate** inspecting reports and build state.

### When Is It Acceptable?

Diagnostic commands, multi-module data gathering, or secondary jobs collecting reports without deciding product quality. For jobs needing "collect many errors and still fail," prefer **`-fae`**.

---

## 7. Hands-On Lab: Three Modules and Two JUnit Failure Switches

Set up a Java 17 project with a clear dependency graph:

~~~text
reactor-failure-demo/
├── pom.xml
├── math-core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/vn/example/reactor/math/Calculator.java
│       └── test/java/vn/example/reactor/math/CalculatorTest.java
├── math-cli/
│   ├── pom.xml
│   └── src/main/java/vn/example/reactor/cli/CliApp.java
└── audit-tool/
    ├── pom.xml
    └── src/
        ├── main/java/vn/example/reactor/audit/AuditApp.java
        └── test/java/vn/example/reactor/audit/AuditTest.java
~~~

Create exactly **9 files**: 4 POMs and 5 Java files. `math-cli` declares a direct dependency on `math-core`; `audit-tool` is completely independent of those two modules.

Two properties control failures:

- `demo.fail.core=false`: default `math-core` tests pass; set `true` to trigger a JUnit assertion failure in core.
- `demo.fail.audit=false`: default `audit-tool` tests pass; set `true` to trigger a JUnit assertion failure in audit.

This is a more reliable reproduction technique than intentionally breaking Java syntax: you can toggle exact failures and restore cleanly with a CLI property. Lab exercises require **no code edits** once the project is created.

Requirements: Maven 3.9.x, JDK 17+, Maven repository able to download plugins/JUnit, terminal in directory `reactor-failure-demo`.

---

## 8. Complete Root POM

File `reactor-failure-demo/pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example.reactor</groupId>
    <artifactId>reactor-failure-demo</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>math-core</module>
        <module>math-cli</module>
        <module>audit-tool</module>
    </modules>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <demo.fail.core>false</demo.fail.core>
        <demo.fail.audit>false</demo.fail.audit>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <systemPropertyVariables>
                        <demo.fail.core>${demo.fail.core}</demo.fail.core>
                        <demo.fail.audit>${demo.fail.audit}</demo.fail.audit>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

This is the **complete** root POM. Child POMs have `<parent>` pointing to root to inherit Java 17 and plugin versions. Maven's default lifecycle for `jar` packaging uses compiler/Surefire/JAR goals in their respective phases.

`<systemPropertyVariables>` forwards both Maven properties into the JVM running JUnit. Thus `Boolean.getBoolean("demo.fail.core")` inside tests reads values passed via `-Ddemo.fail.core=true`. Maven Surefire 3.5.4 can also promote user properties, yet declaring them explicitly here makes the data source clear to learners.

Flags `-ff`, `-fae`, and `-fn` are **Reactor CLI policies**, not properties inside `maven-surefire-plugin`.

---

## 9. `math-core`: One Java Class and Two Tests

### `math-core/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example.reactor</groupId>
        <artifactId>reactor-failure-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>math-core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

### `math-core/src/main/java/vn/example/reactor/math/Calculator.java`

~~~java
package vn.example.reactor.math;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }
}
~~~

### `math-core/src/test/java/vn/example/reactor/math/CalculatorTest.java`

~~~java
package vn.example.reactor.math;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(5, Calculator.add(2, 3));
    }

    @Test
    void optionalFailureSwitch() {
        assertFalse(
                Boolean.getBoolean("demo.fail.core"),
                "Intentional math-core failure"
        );
    }
}
~~~

With `demo.fail.core=false`, **both tests pass**. When passing `-Ddemo.fail.core=true`, method `optionalFailureSwitch` FAILS with a clear assertion, while `addsTwoNumbers` still passes.

This failure occurs in goal `surefire:test`, after `compile` and `test-compile`, yet before core's `package` phase. Therefore never assume `math-core-1.0.0.jar` was created during that failing build.

---

## 10. `math-cli`: Module Depending on Core

### `math-cli/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example.reactor</groupId>
        <artifactId>reactor-failure-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>math-cli</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>vn.example.reactor</groupId>
            <artifactId>math-core</artifactId>
            <version>1.0.0</version>
        </dependency>
    </dependencies>
</project>
~~~

### `math-cli/src/main/java/vn/example/reactor/cli/CliApp.java`

~~~java
package vn.example.reactor.cli;

import vn.example.reactor.math.Calculator;

public final class CliApp {
    private CliApp() {
    }

    public static void main(String[] args) {
        System.out.println("sum=" + Calculator.add(2, 3));
    }
}
~~~

`math-cli` has a real compile dependency on `math-core`. It has no JUnit tests of its own, so during the baseline build Surefire reports "No tests to run" for this module.

After a **successful full build**, run on Linux/macOS:

~~~bash
java -cp "math-cli/target/classes:math-core/target/classes" vn.example.reactor.cli.CliApp
~~~

On Windows CMD/PowerShell:

~~~bat
java -cp "math-cli\target\classes;math-core\target\classes" vn.example.reactor.cli.CliApp
~~~

Stdout on both (when classpath is right):

~~~text
sum=5
~~~

This is output from Java `main`, **not a log automatically printed by Maven during `mvn verify`**.

---

## 11. `audit-tool`: Independent Module with Two Tests

### `audit-tool/pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>vn.example.reactor</groupId>
        <artifactId>reactor-failure-demo</artifactId>
        <version>1.0.0</version>
    </parent>

    <artifactId>audit-tool</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

### `audit-tool/src/main/java/vn/example/reactor/audit/AuditApp.java`

~~~java
package vn.example.reactor.audit;

public final class AuditApp {
    private AuditApp() {
    }

    public static String message() {
        return "AUDIT_OK";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

### `audit-tool/src/test/java/vn/example/reactor/audit/AuditTest.java`

~~~java
package vn.example.reactor.audit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;

class AuditTest {
    @Test
    void auditMessageIsStable() {
        assertEquals("AUDIT_OK", AuditApp.message());
    }

    @Test
    void optionalAuditFailureSwitch() {
        assertFalse(
                Boolean.getBoolean("demo.fail.audit"),
                "Intentional audit-tool failure"
        );
    }
}
~~~

Both tests PASS when `demo.fail.audit=false`. An independent failure can be triggered with `-Ddemo.fail.audit=true`. `audit-tool` declares **no dependency** on core or CLI, giving `-fae` a reason to run it even when core fails.

After a successful baseline build:

~~~bash
java -cp audit-tool/target/classes vn.example.reactor.audit.AuditApp
~~~

Exact stdout:

~~~text
AUDIT_OK
~~~

---

## 12. Baseline: No Failures

At the reactor root:

~~~bash
mvn -version
java -version
mvn clean verify
~~~

With valid source/POMs, right JDK, and resolved artifacts, expected result:

~~~text
reactor-failure-demo ...... SUCCESS
math-core ................. SUCCESS
math-cli .................. SUCCESS
audit-tool ................ SUCCESS

BUILD SUCCESS
~~~

Actual total JUnit tests of the sample project:

~~~text
math-core:  2 tests, 0 failures
math-cli:   0 tests
audit-tool: 2 tests, 0 failures
total:      4 tests, 0 failures
~~~

These lines are an **expected summary**, not strict stdout requiring exact dots or spacing. A normal successful Maven baseline returns exit code `0`.

### Why Run a Baseline First?

It confirms modules/POMs/dependencies are valid before testing failure policies. If even the baseline fails downloading JUnit, using the wrong JDK, or from a Java typo, later results will not cleanly reflect `-Ddemo.fail.core=true`.

`clean` helps eliminate stale outputs in `target`, yet does not clear the local repository `~/.m2`.

---

## 13. Experiment 1: Core Fails with `-ff`

~~~bash
mvn -ff "-Ddemo.fail.core=true" clean verify
~~~

In `math-core`, `Boolean.getBoolean("demo.fail.core")` returns `true`, so an assertion FAILS. With a **sequential** Reactor, expected:

~~~text
reactor-failure-demo ...... SUCCESS
math-core ................. FAILURE
math-cli .................. SKIPPED
audit-tool ................ SKIPPED

BUILD FAILURE
~~~

Maven process returns **non-zero** (typically `1`).

Explanation:

- Root parent/aggregator already succeeded.
- `math-core` failed in Surefire's `test` phase.
- Fail-fast stopped the reactor; `math-cli` and `audit-tool` were not built.
- Even though `audit-tool` is independent, it is `SKIPPED` due to the early-stop policy, not because it depends on core.

Inspect `math-core/target/surefire-reports/TEST-vn.example.reactor.math.CalculatorTest.xml` to verify 2 tests, 1 failure, 0 errors. The report must belong to the current run.

---

## 14. Experiment 2: Core Fails with `-fae`

~~~bash
mvn -fae "-Ddemo.fail.core=true" clean verify
~~~

With the same failure and no audit failure, expected:

~~~text
reactor-failure-demo ...... SUCCESS
math-core ................. FAILURE
math-cli .................. SKIPPED
audit-tool ................ SUCCESS

BUILD FAILURE
~~~

Exit is still **non-zero** (typically `1`).

**Compared to `-ff`:** `audit-tool` was tested despite `math-core` failing. `math-cli` was skipped because it depends on core. Thus `-fae` gathers more diagnostics yet **does not change the overall verdict that the reactor failed**.

This is a reasonable choice when PR/CI needs to surface errors across multiple independent modules in a single run, while still blocking merges if any error remains.

---

## 15. Experiment 3: Core Fails with `-fn`

~~~bash
mvn -fn "-Ddemo.fail.core=true" clean verify
~~~

What can be asserted for a normal module failure:

~~~text
reactor-failure-demo ...... SUCCESS
math-core ................. FAILURE
math-cli .................. Reactor attempts to build
audit-tool ................ Reactor attempts to build

Maven process exit: 0
~~~

**Do not hardcode `math-cli`'s status as `SUCCESS`.** When core fails in the `test` phase, compiled class outputs may exist while the main JAR was not produced in that build; the reactor workspace/local repository can affect how `math-cli` resolves dependencies. `math-cli` might fail downstream, or go further if inputs existed. Either way, **`math-core` has `FAIL`ed**.

Things to verify yourself:

1. Core's Surefire report records 1 test failure.
2. Reactor Summary/log contains the project failure line.
3. The shell receives numeric exit code `0` due to `-fn`.
4. If CI tooling checks only exit status, the job will report a false green.

`-fn` does not turn a false assertion into true and does not guarantee all JARs/reports exist. Never use it in a release gate.

---

## 16. Result Matrix When Only Core Fails

Suppose running the root reactor sequentially with `demo.fail.core=true`, `demo.fail.audit=false`:

| Module | `-ff` | `-fae` | `-fn` |
| --- | --- | --- | --- |
| Root POM | `SUCCESS` | `SUCCESS` | `SUCCESS` |
| `math-core` | `FAILURE` | `FAILURE` | `FAILURE` |
| `math-cli` depending on core | `SKIPPED` | `SKIPPED` | Attempted; may succeed or fail |
| Independent `audit-tool` | `SKIPPED` | `SUCCESS` | Attempted, typically `SUCCESS` |
| Process exit | Non-zero | Non-zero | **`0`** for reactor failures |
| Can treat as full pass? | No | No | **No** |

When all modules PASS, all three flags normally return `0`. On failure, the core differences are **continuation scope** and **exit code**.

### Experiment 4: Two Independent Failures with `-fae`

~~~bash
mvn -fae "-Ddemo.fail.core=true" "-Ddemo.fail.audit=true" clean verify
~~~

Expected:

~~~text
reactor-failure-demo ...... SUCCESS
math-core ................. FAILURE
math-cli .................. SKIPPED
audit-tool ................ FAILURE

BUILD FAILURE
~~~

In a single run, you see failures from both `CalculatorTest` and `AuditTest`. Exit remains non-zero. With `-ff`, audit would have been skipped before its failure had a chance to appear.

---

## 17. Checking Exit Codes in Bash

Right after a Maven command in Bash, `$?` is the exit code of the command that just finished.

~~~bash
mvn -fae "-Ddemo.fail.core=true" clean verify
status=$?
printf 'exit_code=%s\n' "$status"
~~~

The resulting `status` is typically non-zero. With `-fn`:

~~~bash
mvn -fn "-Ddemo.fail.core=true" clean verify
status=$?
printf 'exit_code=%s\n' "$status"
~~~

When the reactor failure is handled by `-fn`, the `printf` line produces **exact** stdout:

~~~text
exit_code=0
~~~

**Save `$?` immediately:** running `echo` or another command before capturing status overwrites `$?` with the new command's exit code.

### 17.1. Bash `set -e`

When a script uses `set -e`, a Maven failure causes the script to abort early before you can collect logs. Way to capture the error while still returning the right code:

~~~bash
if mvn -fae "-Ddemo.fail.core=true" clean verify; then
    status=0
else
    status=$?
fi

printf 'Maven returned %s\n' "$status"

# Can upload reports to CI here.
exit "$status"
~~~

This does not turn a failure into a pass. `exit "$status"` propagates Maven's failure signal back to the caller.

### 17.2. When Using `tee`

~~~bash
mvn -fae "-Ddemo.fail.core=true" clean verify | tee reactor.log
~~~

In default Bash, a pipeline's exit status may be `tee`'s exit status, swallowing Maven's error. You can use:

~~~bash
set -o pipefail
mvn -fae "-Ddemo.fail.core=true" clean verify | tee reactor.log
status=$?
printf 'pipeline_exit=%s\n' "$status"
~~~

`pipefail` makes the pipeline report non-zero when any component fails. If you need the exit code of **Maven specifically** when multiple commands in a pipe could fail, Bash provides `PIPESTATUS`; read it immediately after the pipeline before running any other command.

**Note:** no shell `pipefail` setting can make `-fn` a safe gate if Maven itself intentionally returns `0` on reactor failures.

---

## 18. PowerShell and CMD: Reading Native Exit Codes Properly

### PowerShell

~~~powershell
mvn -fae '-Ddemo.fail.core=true' clean verify
$code = $LASTEXITCODE
Write-Output "exit_code=$code"
~~~

With `-fn`:

~~~powershell
mvn -fn '-Ddemo.fail.core=true' clean verify
$code = $LASTEXITCODE
Write-Output "exit_code=$code"
~~~

When module failures are handled by `-fn`, the last line's stdout is:

~~~text
exit_code=0
~~~

`$LASTEXITCODE` represents the native executable's exit code. Do not rely on `$?` after running subsequent PowerShell cmdlets, as it reflects PowerShell execution status and is easily overwritten.

In a PowerShell CI script:

~~~powershell
mvn -fae clean verify
$buildCode = $LASTEXITCODE
Write-Output "Maven exit: $buildCode"
exit $buildCode
~~~

### Windows CMD

~~~bat
mvn -fae "-Ddemo.fail.core=true" clean verify
echo exit_code=%ERRORLEVEL%
~~~

With `-fn`:

~~~bat
mvn -fn "-Ddemo.fail.core=true" clean verify
echo exit_code=%ERRORLEVEL%
~~~

If Maven suppresses reactor failure, expected result is `exit_code=0`. In batch files using parenthesized blocks, `%ERRORLEVEL%` may be expanded before the command runs; the example shows sequential execution directly in a CMD terminal. For complex batch scripts, use variables and delayed expansion appropriately.

### Maven Wrapper

When a repository includes the Maven Wrapper, you can run `./mvnw` or `mvnw.cmd`. The wrapper still forwards the appropriate exit code to the terminal. However, failures downloading the Maven distribution or starting the JVM happen **before the reactor** and are not covered by `-fn`'s masking guarantee.

---

## 19. `-pl`, `-am`, `-amd`: Selecting Modules Does Not Select Failure Policy

The following options control **reactor scope**, without directly changing `-ff/-fae/-fn`:

| Flag | Purpose |
| --- | --- |
| `-pl` / `--projects` | Select specific projects/modules |
| `-am` / `--also-make` | Add reactor dependencies of selected modules |
| `-amd` / `--also-make-dependents` | Add modules depending on selected modules |
| `-rf` / `--resume-from` | Resume from a module in the reactor |
| `-N` / `--non-recursive` | Build only the current project without recursing into child modules |
| `-T` | Select parallelism level; not a failure policy |

### Selecting Only `audit-tool`

~~~bash
mvn -pl :audit-tool clean verify
~~~

This selects only `audit-tool`. Even if `-Ddemo.fail.core=true` is passed, core tests **do not run** when `math-core` is absent from the selected reactor. An audit build `PASS` **does not** prove `math-core` `PASS`es.

### Selecting CLI with Its Core Dependency

~~~bash
mvn -pl :math-cli -am clean verify
~~~

`-am` includes `math-core` as a required build input. If you add the property failing core's test and pass `-fae`, `math-cli` will be skipped. `-am` does not make core failures vanish.

### Selecting Core and Dependents

~~~bash
mvn -pl :math-core -amd clean verify
~~~

`-amd` pulls in `math-cli` because it depends on core, without pulling in `audit-tool`. A narrow-scope run cannot be declared "the whole monorepo PASSED."

### Building Only CLI Without Its Dependency

~~~bash
mvn -pl :math-cli clean verify
~~~

If `math-core` is not installed in the local repo and absent from the selected reactor, the command fails due to an unresolved dependency. That is a **selection/dependency resolution** error, not automatically a core test failure.

---

## 20. `-rf` / `--resume-from` and Stale Artifacts

After a reactor build fails, Maven may suggest resuming from the failed module. For example:

~~~bash
mvn -rf :math-core clean verify
~~~

`-rf` does not fix errors or skip tests. It changes which portion of the reactor runs next. In Maven 3, modules preceding the resume point are not rebuilt, so a dependency/parent artifact not installed into the local repository can fail resolution when resuming.

Advice:

- Fix the root cause of the test/build failure first.
- For small demos, re-run **full `mvn clean verify`** to avoid state drift.
- For large systems, use `-pl`/`-am` or `-rf` only when clearly understanding the dependency graph, artifact state, and unverified modules.
- Never mark a full reactor as passing just because a resume run succeeded on a subset of modules.

Success after resuming proves only that modules within the resumed scope passed.

---

## 21. Parallel `-T` and Log Order

With a parallel reactor:

~~~bash
mvn -T 2 -fae clean verify
~~~

Independent modules can run concurrently. If `math-core` fails, `audit-tool` may already have been started by the scheduler. Under parallel `-ff`, "stopping at the first failure" does not mean all already-running modules are killed instantaneously. Therefore:

- Do not rely on log print order as the sole dependency map.
- Read Reactor Summary, module graph, test reports, and exit status.
- When wanting predictable illustration, run **sequentially, without `-T`**.
- If parallel tests contend over ports/databases/temporary files, that is a separate concurrency/isolation issue, not a reason to enable `-fn`.

The exit-code hazard of `-fn` in CI remains just as dangerous when running builds in parallel.

---

## 22. Distinguishing Reactor Policies from Ignoring Test Failures

| Flag/Property | Layer Affected | Consequence |
| --- | --- | --- |
| `-ff` | Reactor | Stops early on a module failure |
| `-fae` | Reactor | Attempts unaffected modules, still returns error |
| `-fn` | Reactor/process result | Does not return error solely for reactor project failures |
| `-DskipTests` | Surefire/test execution | Normally still compiles tests yet **skips running** |
| `-Dmaven.test.skip=true` | Test compile/execution | Normally skips both compiling and running tests |
| `-Dmaven.test.failure.ignore=true` | Surefire test goal | May avoid turning assertion failures into a module failure |
| `-Dtest=SomeTest` | Surefire | Filters executed test classes/methods |

Example:

~~~bash
mvn -fae -DskipTests "-Ddemo.fail.core=true" clean verify
~~~

This command no longer verifies the failure property as in the experiments because tests are not executed. If core does not fail, the reason is **tests were skipped**, not that `-fae` made the assertion true.

Similarly:

~~~bash
mvn -ff "-Dmaven.test.failure.ignore=true" "-Ddemo.fail.core=true" verify
~~~

may record JUnit failures while the plugin does not return a goal failure under default config. Reactor policies react only when Maven considers a project/module to have failed.

Never use skip/ignore flags to make CI look pretty; verify **tests executed** and **failures/errors** in reports.

---

## 23. When to Use Which Policy in Practice?

### Local Development: Prioritize Fast Feedback

~~~bash
mvn -ff clean test
~~~

Suitable when wanting to see the first error and fix step by step. However, it will not collect errors from other modules simultaneously.

### Pull Request / Merge Gate: Collect Multiple Errors While Keeping Non-Zero Exit

~~~bash
mvn -fae clean verify
~~~

Runs independent branches, collects reports, and still fails the job if any project failed. Often a solid choice for multi-module reactors. Still, if a module was `SKIPPED` due to an upstream failure, the PR cannot be considered to have full coverage yet.

### Best-Effort Diagnostics Not Deciding Merge/Deploy

~~~bash
mvn -fn clean verify
~~~

Consider only when an independent diagnostic step needs to keep gathering info and has a separate mechanism reporting failures. Never let its exit `0` be used by CI as proof that modules passed.

### Release Pipeline

Never use `-fn` to legitimize unverified artifacts. When releasing, you need to know exactly which modules `SUCCESS`ed, which were `SKIPPED`, test reports, versions, and that artifacts belong to the same source revision. A generated ZIP/JAR alone does not prove the entire release passed quality gates.

---

## 24. Pitfalls When Handling Exit Codes in Pipelines

### Pitfall 1: Another Command Overwrites Status

~~~bash
mvn -fae "-Ddemo.fail.core=true" clean verify
echo "finished"
status=$?
~~~

`status` is `echo`'s exit code, not Maven's. Fix by reading `$?` immediately after Maven.

### Pitfall 2: Pipeline `tee` Swallows the Failure

~~~bash
mvn -fae clean verify | tee reactor.log
~~~

In Bash without `pipefail`, pipeline status reflects `tee` rather than Maven. Enable `set -o pipefail` when CI must catch Maven failures.

### Pitfall 3: Returning Exit `0` to Upload Reports

~~~bash
mvn -fae clean verify
exit 0
~~~

This turns even a failed build into script success. Instead, capture status, collect/upload reports (if present), and finally `exit "$status"`.

### Pitfall 4: Grepping `BUILD FAILURE` Instead of Checking Exit/Reports

Log text can change across Maven/plugin versions, contain multi-module output, or get truncated. Quality gates should rely on numeric exit codes and structured test XML reports, not solely on grep.

### Pitfall 5: Trusting `-fn`'s Exit `0`

Even with completely correct status capture, if the requested policy is `-fn`, exit `0` can simply mean Maven **ignored reactor failures when deciding process status**. The shell cannot guess another intent. The simplest way to keep CI gates honest is **never using `-fn` for gates**.

---

## 25. Common Issues During Practice

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Cannot reproduce core failure | Forgot `-Ddemo.fail.core=true` or Surefire didn't run tests | Check CLI, Surefire report, and POM system properties |
| `-ff` skips `audit-tool` even though audit is independent | Fail-fast stops before audit runs | Use `-fae` if diagnostics are wanted |
| `-fae` skips `math-cli` | `math-cli` depends on failed core | Fix core and re-run; skipping is right dependency behavior |
| `-fae` exits non-zero even though audit `SUCCESS`ed | Core is still `FAILURE` | Do not convert to pass |
| `-fn` exits `0` despite core test `FAIL` | Fail-never policy | Do not use for CI gates |
| `-fn` tries CLI yet fails downstream | Missing core artifact/classes or dependency error | Check compiler/resolver logs; `-fn` does not fix bugs |
| `-fn` tries CLI and succeeds | Sufficient inputs from reactor/cache | Core test still failed; do not treat as full reactor pass |
| Missing core test report | Module wasn't selected or tests were skipped | Check `-pl/-am/-DskipTests` |
| Failures from compiler instead of tests | Java source/POM error | Fix the root cause; do not blindly change policy |
| Full build succeeds despite failing test assertion | Test failure ignore/skip flag present | Remove bypass before CI QA |
| `-rf` fails to resolve modules | Artifact before resume point wasn't installed | Rebuild dependencies/full reactor |
| `-T` changes module log order | Parallel scheduling | Read graph and Reactor Summary |
| CI stays green after Maven failed | Shell script swallowed exit or used `-fn` | Capture and return Maven's exit code; use `-fae` |
| PowerShell reports unexpected status | Confused `$?` with `$LASTEXITCODE` | Read numeric native exit immediately after Maven |
| Passes locally yet fails in CI | Different JDK, profile, repository, or cache | Record environment, use Maven Wrapper and clean builds |
| `SKIPPED` module treated as `PASSED` | Misread reports | Check actual module coverage |

### Six-Step Diagnostic Flow

1. Record the exact command, Maven/JDK versions, failure policy, selected modules, profiles, and skip flags.
2. Verify reactor dependency edges; which modules depend on the failing module?
3. Identify which plugin goal caused `FAILURE`: compile, test, package, verify, or resolution.
4. Read the Reactor Summary to separate `SUCCESS`, `FAILURE`, and `SKIPPED`.
5. Inspect `target/surefire-reports` and relevant test XMLs to verify real tests ran.
6. Capture the numeric exit status immediately when the command finishes; after fixing, re-run wide enough to verify skipped modules.

---

## 26. Self-Verification Exercises

### Exercise A — Default Policy

Run `mvn clean verify` and then `mvn -ff clean verify` with no failure properties enabled. Why do both runs share the same failure policy and normally return `0`?

### Exercise B — Core Only Fails

~~~bash
mvn -ff "-Ddemo.fail.core=true" clean verify
~~~

Predict the statuses of core/CLI/audit. Check the non-zero exit and `CalculatorTest` report. Why is audit `SKIPPED` even though it does not depend on core?

### Exercise C — Collecting Independent Diagnostics

~~~bash
mvn -fae "-Ddemo.fail.core=true" clean verify
~~~

Verify audit `SUCCESS` yet CLI `SKIPPED`. Why does the process still return non-zero?

### Exercise D — Trying Fail-Never

~~~bash
mvn -fn "-Ddemo.fail.core=true" clean verify
~~~

Check exit `0` and open core's Surefire XML. Explain why exit zero does not prove core PASSED. Observe whether `math-cli` is attempted and whether it succeeds, without predicting a fixed outcome before reading the log.

### Exercise E — Two Independent Failures

~~~bash
mvn -fae "-Ddemo.fail.core=true" "-Ddemo.fail.audit=true" clean verify
~~~

Predict core `FAILURE`, audit `FAILURE`, CLI `SKIPPED`. Why is `-fae` more useful than fail-fast when multiple error reports are needed?

### Exercise F — Narrow-Scope Testing

~~~bash
mvn -pl :audit-tool "-Ddemo.fail.core=true" clean verify
~~~

If audit PASSES, can you conclude core PASSED? Distinguish module selection from failure policy.

### Exercise G — Dependencies with `-am`

~~~bash
mvn -pl :math-cli -am -fae "-Ddemo.fail.core=true" clean verify
~~~

Identify the selected modules and the outcome when core's assertion fails.

### Exercise H — Bash Exit Code

Try saving `$?` right after the command, then intentionally insert `echo` before saving status. Explain which code was lost. Repeat with `tee` and `pipefail`.

### Exercise I — PowerShell and CMD

Use `$LASTEXITCODE` in PowerShell or `%ERRORLEVEL%` in CMD to capture Maven's exit code. Why shouldn't you run additional commands before reading status?

### Exercise J — Skipping Tests

~~~bash
mvn -fae -DskipTests "-Ddemo.fail.core=true" clean verify
~~~

Why does core's test no longer produce the expected failure? Distinguish **tests did not run** from **tests ran and passed**.

### Exercise K — Parallel Reactor

Add `-T 2` to the fail-fast experiment. Why might audit already have started before core's failure was detected? What remains unchanged about the exit code's role?

### Exercise L — CI Policy

A monorepo wants to report all independent errors while still blocking merge if any module fails. Pick `-ff`, `-fae`, or `-fn`? Explain both downstream impact and numeric exit code.

### Exercise M — Clean Rebuild

After experimenting, run:

~~~bash
mvn "-Ddemo.fail.core=false" "-Ddemo.fail.audit=false" clean verify
~~~

Expect all modules `SUCCESS`, **4 JUnit tests PASS**, and exit `0`. This is the safe ending state of the lesson.

---

## 27. Checklist Before Applying in CI

- [ ] Know the Maven version and actual reactor modules.
- [ ] Understand the dependency graph rather than only looking at module name order.
- [ ] Know `-ff` is default and stops early.
- [ ] Know `-fae` continues unaffected modules yet still returns failure.
- [ ] Know `-fn` can exit `0` even when modules/tests fail.
- [ ] Never use `-fn` as the sole quality gate for PR/merge/release.
- [ ] Inspect `SUCCESS`, `FAILURE`, and `SKIPPED` separately; never treat `SKIPPED` as pass.
- [ ] Check downstream modules skipped after an upstream failure.
- [ ] Verify whether `-pl/-am/-amd/-rf` restricted verification scope.
- [ ] When running parallel `-T`, never use log order to infer dependencies.
- [ ] Never accidentally enable `-DskipTests` or `maven.test.failure.ignore`.
- [ ] Read Surefire/Failsafe reports and Maven's numeric exit code.
- [ ] Ensure Bash/PowerShell/CMD scripts do not swallow exit codes via subsequent commands or pipelines.
- [ ] Run all required modules before releasing artifacts.
- [ ] Never use old JARs from the local repo as proof a new source revision passed verification.

**Conclusion:** `-ff` optimizes for **early error detection**, `-fae` for **gathering multiple independent test results while preserving the failure signal**, and `-fn` for **best-effort runs at the risk of masking errors in the process exit code**. For CI protecting quality, `-fae` typically provides broader diagnostics without creating false-green signals. Always inspect Reactor Summary, module test reports, and the exit code—these three complement rather than replace one another.

## 28. Official Documentation

- [Apache Maven — Working with Multiple Modules (Maven 3)](https://maven.apache.org/guides/mini/guide-multiple-modules.html): Reactor sorting, default `-ff`, `-fae`, `-pl`, `-am`, `-rf`.
- [Apache Maven — Working with Multiple Subprojects (Maven 4)](https://maven.apache.org/guides/mini/guide-multiple-subprojects-4.html): Maven 4 comparison and `-fn` interpretation; avoid blindly applying all Maven 4 changes to Maven 3.
- [Apache Maven Invoker — ReactorFailureBehavior](https://maven.apache.org/shared/maven-invoker/xref/org/apache/maven/shared/invoker/InvocationRequest.html): `FailFast`, `FailAtEnd`, `FailNever`.
- [Maven CLI Options Reference](https://svn.apache.org/repos/asf/maven/website/components/ref/3-LATEST/maven-embedder/cli.html): long/short flags and project selection.
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `test`, `package`, `verify` phases.
- [Apache Maven — Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): module dependencies and classpath.
- [Maven Surefire 3.5.4 — surefire:test](https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-surefire-plugin/test-mojo.html): `skipTests`, `systemPropertyVariables`, `promoteUserPropertiesToSystemProperties`.
- [Maven Surefire 3.5.4 — System Properties](https://maven.apache.org/components/surefire-archives/surefire-3.5.4/maven-surefire-plugin/examples/system-properties.html): passing `-D...` values to the JUnit JVM.
- [Maven: The Complete Reference — Running Maven](https://www.sonatype.com/maven-complete-reference/running-maven): explains build failure handling modes.
