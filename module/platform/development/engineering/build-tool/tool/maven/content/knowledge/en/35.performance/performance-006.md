# Test Forking, JVM Memory, and CI Resource Limits in Maven

## 1. The Problem: Multiple Forks Can Speed Up Builds or Exhaust CI Memory

A Maven project may pass thousands of tests on a developer workstation yet fail intermittently in CI with unchanged source code. Common error messages include:

~~~text
java.lang.OutOfMemoryError: Java heap space
java.lang.OutOfMemoryError: Metaspace
The forked VM terminated without properly saying goodbye
Process exited with code 137
There was a timeout in the fork
~~~

These messages **do not share a single root cause**. Java heap may be too small; the JVM may exceed the container's memory limit due to **non-heap** memory; the runner may be starved for CPU and hit a timeout; a test may call `System.exit` or crash the process; or the OS may send `SIGKILL`.

In particular, enabling Surefire `forkCount=2` lets Maven run **two test JVMs** concurrently inside **one module**. Combining that with Maven `-T 2` on a multi-module reactor can put **two modules in the test phase simultaneously**, each spawning up to **two test JVMs**. That reaches up to **4 forks**, not counting the **Maven JVM**, compiler/toolchain processes, and integration-test services.

Multiplying `-Xmx` by the fork count is an important part of the calculation, yet **`-Xmx` only limits Java heap**, not total process RAM.

**Lesson goal:** configure fork count, reuse, JVM heap/metaspace, concurrency, and timeouts to **increase throughput in a controlled way** within real CI CPU/RAM/disk limits; keep unit/integration tests reliable and diagnose failures before throwing more hardware at them.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish the Maven JVM, Surefire forked test JVMs, Failsafe JVMs, and JVMs spawned by other plugins.
2. Explain `forkCount`, `reuseForks`, `argLine`, and `forkedProcessTimeoutInSeconds`.
3. Understand how `forkCount=0`, `1`, `2`, and `1C` differ and when to use each.
4. Distinguish **parallel forks**, Maven reactor `-T`, and JUnit Jupiter thread parallelism.
5. Distinguish heap `-Xms/-Xmx` from metaspace, direct buffers, thread stacks, code cache, and native memory.
6. Estimate total memory budgets when multiple modules and forks run concurrently.
7. Configure Maven Surefire Plugin **3.5.4**, Java **17**, and JUnit Jupiter **5.11.4** in a complete POM.
8. Create a runnable program and three unit tests to inspect PID, CPU count, and heap of the **test JVM**.
9. Configure the Maven JVM via `MAVEN_OPTS` without confusing it with test-fork `argLine`.
10. Reference GitHub Actions / GitLab CI workflows and non-JVM limits.
11. Classify JVM `OutOfMemoryError`, container `OOMKilled`, timeouts, deadlocks, and test flakiness.
12. Balance speed against isolation, avoiding contention over files, ports, databases, or static state.
13. Use Surefire/Failsafe reports, GC logs, and RSS measurements to guide tuning.
14. Build CI gates that never skip tests, preserve exit codes, and keep reports on failure.

This lesson uses **Maven 3.9.x, Java 17+, Maven Compiler Plugin 3.14.1, Surefire Plugin 3.5.4, JAR Plugin 3.4.2, and JUnit Jupiter 5.11.4**. Versions are pinned for reproducibility, not as a guarantee they are always the latest releases. RAM/timeout numbers are **demo values** that must be calibrated to your real workload and runner.

---

## 2. Four Distinct Levels of Concurrency

Picture a build structured like this:

~~~text
CI runner / container / VM (CPU, RAM, disk, time limits)
  |
  +-- Maven launcher JVM  [MAVEN_OPTS]
  |     |
  |     +-- Module A: maven-surefire-plugin
  |     |       |
  |     |       +-- test JVM A1  [argLine, -Xmx]
  |     |       +-- test JVM A2  [argLine, -Xmx]
  |     |
  |     +-- Module B: maven-surefire-plugin (if reactor -T runs in parallel)
  |             |
  |             +-- test JVM B1  [argLine, -Xmx]
  |             +-- test JVM B2  [argLine, -Xmx]
  |
  +-- CI sidecars: database / browser / Docker / report tools (if any)
~~~

### 2.1. The Maven JVM Is a Separate Process

The command:

~~~bash
mvn -B -ntp clean verify
~~~

starts a JVM to run Maven Core, the build lifecycle, and plugins. This JVM has its own heap, metaspace, and native memory.

Common Bash configuration:

~~~bash
export MAVEN_OPTS="-Xms128m -Xmx512m"
mvn -B -ntp clean verify
~~~

`MAVEN_OPTS` is read by the Maven launcher to pass JVM options to the **Maven JVM**. It does **not by default set `-Xmx` for JVMs forked by Surefire**.

### 2.2. Surefire Forked Test JVM

With:

~~~xml
<forkCount>1</forkCount>
<reuseForks>true</reuseForks>
<argLine>-Xms64m -Xmx256m</argLine>
~~~

Surefire executes tests in a **child JVM** with a requested maximum heap of 256 MiB. The JVM running Maven retains its own separate budget.

Surefire passes options via `argLine` **only when it actually forks a JVM**.

### 2.3. Maven Reactor `-T`

~~~bash
mvn -T 2 clean verify
~~~

lets Maven Core build **independent modules** concurrently when the dependency graph allows. It does **not** mean "run two JUnit methods concurrently," nor does it increase `forkCount` inside a module.

### 2.4. Parallel Threads Inside a Test JVM

JUnit Jupiter has its own parallel execution mechanism. Multiple test methods can execute across **multiple threads inside one forked JVM**, sharing heap, static fields, and resource handles.

Summary:

- `forkCount`: maximum **number of JVM processes** running tests concurrently per module.
- `-T`: maximum **number of Maven reactor module-build tasks** running concurrently.
- JUnit parallelism: **number of test tasks/threads** inside a single JVM.

Never conflate these three control axes into one.

---

## 3. Surefire `forkCount` and `reuseForks`

Per Maven Surefire 3.5.4 documentation:

| Setting | Behavior | When to Use |
| --- | --- | --- |
| `forkCount=0` | No forking; tests run inside the Maven JVM | Special diagnostics; poor default for parallel CI |
| `forkCount=1` | At most one forked JVM at a time for the module | Safe baseline |
| `forkCount=2` | Up to two concurrent test JVMs for the module | When the test suite is large enough and RAM permits |
| `forkCount=1C` | Fork count scaled by processors visible to the JVM | Must verify CPU/RAM and container limits |
| `forkCount=0.5C` | Scaled by CPU factor; plugin computes fork count | Useful on high-CPU runners |
| `reuseForks=true` | Reuse JVMs across multiple test classes | Default; reduces JVM startup overhead |
| `reuseForks=false` | Fresh JVM per test class (up to `forkCount` concurrent) | Isolating static state or resource leaks |

**Defaults:** `forkCount=1` and `reuseForks=true`. When there are fewer test classes than the configured fork count, the plugin does not spawn up to the full maximum.

### 3.1. `forkCount=N` Is an Upper Bound, Not a Guaranteed Count

If a module has only two test classes, setting `forkCount=8` does not make Surefire spin up eight useful JVMs. `forkCount` is a **concurrency cap**, while test class count, scheduling, and plugin behavior determine actual processes spawned.

### 3.2. `C` Values Depend on Reported/Available CPUs

~~~xml
<forkCount>1C</forkCount>
~~~

is multiplied by Surefire against the **available processors/cores** the JVM sees. Inside containers or runners, the effective number can be affected by cgroup CPU quotas, JVM versions, and flags like `-XX:ActiveProcessorCount`.

**Dangerous math:** `1C` does not inspect RAM. An 8-CPU runner with only 4 GiB RAM cannot safely run 8 forks at `-Xmx1g` each.

### 3.3. Why `reuseForks=true` Is Usually Better

Suppose 200 test classes:

~~~text
forkCount=1, reuseForks=true:
  start 1 test JVM, run classes sequentially

forkCount=1, reuseForks=false:
  new JVM per class, repeated startup and teardown
~~~

The second mode pays far more JVM startup and classloading overhead; while it can help catch state leakage, it **does not fix** tests colliding on databases, files, or external services, and does not make order-dependent code valid.

### 3.4. Forked Tests vs. Threads in One Process

Multiple threads inside the same JVM share:

- Java heap and static fields.
- System properties.
- Default locale/timezone if mutated globally.
- Shared clients, connections, and handles in test code.

Separate JVM forks isolate heap and static fields, yet still compete over:

- A hardcoded TCP port.
- A file or directory at the same path.
- A shared database schema.
- Docker containers or test servers.
- CI runner CPU, RAM, and disk.

**Forking isolates process memory only; it does not automatically isolate external resources.**

---

## 4. How Maven `-T` Multiplies Concurrency

Given a reactor:

~~~text
parent (packaging=pom)
  |
  +-- api-lib
  +-- worker-lib
  +-- gateway-lib
  +-- cli-app (depends on api-lib)
~~~

With the command:

~~~bash
mvn -T 2 clean verify
~~~

Maven can build **up to two graph-eligible modules** concurrently. If each module configures Surefire with:

~~~xml
<forkCount>2</forkCount>
~~~

then at peak moments you may have:

~~~text
2 concurrent module builds
    × 2 forked test JVMs per module
    = up to 4 concurrent test JVMs
~~~

This is an **illustrative upper bound**, not an exact per-second count. If dependencies force serialization or there are too few test classes, fewer forks run.

Adding JUnit parallelism inside each fork—say two worker threads—yields:

~~~text
4 test JVMs × 2 active JUnit test threads ≈ 8 concurrent test tasks
~~~

Still, this does **not** guarantee eight CPUs exist. Physical cores or cgroup quota might be just two, resulting in heavy context switching, GC contention, and slower runtimes.

### 4.1. When Does `-T` Help?

`-T` helps when the reactor has **independent modules**, genuinely parallelizable build tasks, and adequate CPU/RAM/I/O. In a linear chain of dependencies, raising `-T` may bring no throughput gain.

### 4.2. When Should You Avoid Raising Concurrency?

- Integration tests starting heavy application contexts.
- Spring Boot / Testcontainers with databases, browsers, Docker daemon, or sidecars.
- Large in-memory fixtures, mocks, or code generation.
- Small-RAM or CPU-throttled runners.
- Test classes colliding on ports, files, or static state.
- Unstable builds or unexplained failures.

**Baseline strategy:** start with `-T 1` + `forkCount=1` + sequential JUnit. Raise only one axis at a time after measuring.

---

## 5. Java Heap Is Not Total JVM Memory

A JVM process's memory footprint can include:

~~~text
One JVM process:
  Java heap                  (-Xmx)
  Metaspace/class metadata   (native, -XX:MaxMetaspaceSize)
  Code cache/JIT
  Thread stacks              (-Xss × threads, approximately)
  Direct/off-heap buffers
  Garbage collector native structures
  JNI/native libraries
  JVM launcher + shared mappings + OS resources
~~~

`-Xmx256m` sets the **Java heap cap**, not a fixed 256 MiB footprint, and certainly not a 256 MiB total RSS cap.

### 5.1. `-Xms`

~~~text
-Xms64m
~~~

sets the initial Java heap per JVM mechanics. Setting `-Xms` too high can increase committed/resident memory and reduce flexibility on small runners depending on JVM and OS. Do not blindly set `-Xms=-Xmx` for every CI suite just for "stability."

### 5.2. `-Xmx`

~~~text
-Xmx256m
~~~

sets the maximum Java heap around 256 MiB for that process. If tests hold more live objects than heap allows, you may see:

~~~text
java.lang.OutOfMemoryError: Java heap space
~~~

However, a test JVM can also be killed by the container for **total RSS** before Java ever throws a heap error.

### 5.3. `MaxMetaspaceSize`

~~~text
-XX:MaxMetaspaceSize=128m
~~~

caps class metadata space. This provides an upper bound, yet can trigger `OutOfMemoryError: Metaspace` when frameworks load many classes. Do not treat 128 MiB as a universal default for heavy Spring or test workloads.

### 5.4. Direct/Off-Heap Buffers

NIO, Netty, and native libraries allocate direct buffers or native memory outside the heap. Raising `-Xmx` when a job is already short on total RAM makes container kills even more likely. Measure **total RSS and native usage**, not just Java heap.

### 5.5. Thread Stacks

A JVM with hundreds of threads consumes substantial memory in thread stacks and runtime structures. `-Xss` adjusts per-thread stack size, but lowering it too far risks `StackOverflowError`. Never reach for `-Xss` as the first Band-Aid for fork failures.

### 5.6. Java 17 Container Awareness

Modern JDKs inspect container CPU and RAM limits for ergonomics, though exact behavior depends on JVM vendor/version, cgroup setup, and flags. Confirm via logs or `Runtime.getRuntime().maxMemory()` inside the **forked test JVM** rather than guessing from host RAM.

When using:

~~~text
-XX:MaxRAMPercentage=60
~~~

a JVM without an explicit `-Xmx` may size its heap to 60% of the memory it sees. If **four independent forked JVMs** each claim 60% of the same container RAM, combined heap potential far exceeds the container limit. The percentage is **not** automatically divided across forks!

---

## 6. Estimating Total CI Memory Budget

An estimation model:

~~~text
M_total_needed ≈
    M_Maven_JVM
  + SUM(each active test JVM heap + native overhead)
  + M_compiler/build/plugin processes
  + M_services/containers
  + M_OS/page cache/buffer
  + safety_margin
~~~

These figures are **decision-making estimates**, not an exact RSS measurement formula. Shared memory mappings and partially used heaps mean you should measure actual container peak RSS to calibrate.

### 6.1. Hypothetical Example: 4 GiB Runner Limit

Suppose:

- Runner/container has an actual limit of **4,096 MiB**.
- Maven JVM has `-Xmx512m`.
- Reactor runs with `-T 2`.
- Each module uses `forkCount=2`.
- Each fork uses `-Xmx384m`.
- Native overhead per test JVM is assumed around **200 MiB** for this workload.
- Combined Maven JVM/native/compiler overhead is estimated around **700 MiB**.
- OS/cache/services plus minimum headroom is estimated around **700 MiB**.

When two modules run tests concurrently:

~~~text
Max concurrent test JVMs:     2 modules × 2 forks = 4
Max heap of test forks:       4 × 384 MiB = 1,536 MiB
Estimated native overhead:    4 × 200 MiB =   800 MiB
Estimated Maven/build:                        700 MiB
OS/services + headroom:                       700 MiB
-----------------------------------------------------------
Estimated total:                            3,736 MiB
Assumed limit:                              4,096 MiB
Remaining margin:                             360 MiB
~~~

A ~360 MiB margin is quite thin, and 200 MiB/fork is only an assumption, **not a measured value**. A database container, another JVM, or a reporting tool could easily push usage over the limit.

Dropping `forkCount` from 2 to 1 across both modules cuts maximum test heap from 1,536 MiB to 768 MiB—far safer even if runtime is slightly longer.

### 6.2. Use Real Limits, Not Runner Labels

`ubuntu-latest` is a **runner label**, not a contract promising "16 GB RAM." Actual CPU/RAM on GitHub-hosted runners depends on repository visibility, plan, image, and runner size; GitLab/Jenkins depend on executor and container limits. Check provider documentation for your specific account/project and inspect container cgroups when needed.

Never hardcode one universal RAM figure for every CI provider.

### 6.3. What If the Runner Has Only 2 CPUs?

Even with ample memory, `forkCount=4` plus JUnit parallelism can severely oversubscribe CPU. Test throughput sometimes **drops** due to context switching and GC contention. Optimize for **wall-clock duration and peak RSS**, not raw test JVM count.

---

## 7. Runnable POM: Controlling Forks and Memory on Java 17

The sample project has these files:

~~~text
maven-fork-budget-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/performance/App.java
    └── test/java/vn/example/performance/
        ├── AppTest.java
        └── ForkBudgetTest.java
~~~

Altogether **4 files**: one POM, one main class, and two test classes.

### 7.1. Complete `pom.xml`

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>maven-fork-budget-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>

        <test.forkCount>1</test.forkCount>
        <test.reuseForks>true</test.reuseForks>
        <test.jvm.args>-Xms64m -Xmx256m -XX:MaxMetaspaceSize=128m</test.jvm.args>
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
                <version>3.14.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <forkCount>${test.forkCount}</forkCount>
                    <reuseForks>${test.reuseForks}</reuseForks>
                    <argLine>${test.jvm.args}</argLine>
                    <forkedProcessTimeoutInSeconds>180</forkedProcessTimeoutInSeconds>
                    <forkedProcessExitTimeoutInSeconds>30</forkedProcessExitTimeoutInSeconds>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.performance.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

#### Why Design It This Way?

- `test.forkCount=1`: one test JVM fork at a time as baseline.
- `test.reuseForks=true`: reuses the process across test classes, lowering startup overhead.
- `test.jvm.args`: dedicated property for the test JVM's command line.
- `-Xms64m -Xmx256m`: initial and maximum heap strictly for Surefire forks.
- `-XX:MaxMetaspaceSize=128m`: **illustrative** metaspace cap; raise or remove if frameworks load many classes.
- `forkedProcessTimeoutInSeconds=180`: Surefire's cap on **forked process lifetime**, not a per-`@Test` timeout.
- `forkedProcessExitTimeoutInSeconds=30`: wait window for the fork to exit **after tests finish**, catching lingering non-daemon threads.
- `failIfNoTests=true`: prevents green builds if a suite expected to contain tests discovers none.
- The POM **does not enable JUnit Jupiter parallel execution**; tests run sequentially inside each process by default.

Using dedicated properties `test.forkCount` and `test.jvm.args` lets you run CLI experiments without editing the POM. Hardcoding `<argLine>-Xmx256m</argLine>` and passing `-Dtest.jvm.args` on the CLI would have no effect—interpolation as designed in the POM is required.

### 7.2. `App.java`: Standalone Program

File `src/main/java/vn/example/performance/App.java`:

~~~java
package vn.example.performance;

public final class App {
    private App() {
    }

    public static int multiply(int a, int b) {
        return Math.multiplyExact(a, b);
    }

    public static void main(String[] args) {
        System.out.println("FORK DEMO: " + multiply(6, 7));
    }
}
~~~

Uses only the Java standard library with no external runtime dependencies.

### 7.3. `AppTest.java`: Two Unit Tests

File `src/test/java/vn/example/performance/AppTest.java`:

~~~java
package vn.example.performance;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void multiplyReturnsFortyTwo() {
        assertEquals(42, App.multiply(6, 7));
    }

    @Test
    void overflowIsReported() {
        assertThrows(
                ArithmeticException.class,
                () -> App.multiply(Integer.MAX_VALUE, 2)
        );
    }
}
~~~

Both methods are deterministic, hold no shared static state, and consume minimal RAM.

### 7.4. `ForkBudgetTest.java`: Inspecting the Test JVM

File `src/test/java/vn/example/performance/ForkBudgetTest.java`:

~~~java
package vn.example.performance;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class ForkBudgetTest {
    @Test
    void reportsCurrentTestProcess() {
        long pid = ProcessHandle.current().pid();
        Runtime runtime = Runtime.getRuntime();
        long heapMaxMiB = runtime.maxMemory() / (1024L * 1024L);
        int processors = runtime.availableProcessors();

        assertTrue(pid > 0);
        assertTrue(heapMaxMiB > 0);
        assertTrue(processors >= 1);

        System.out.printf(
                "TEST JVM pid=%d heapMaxMiB=%d processors=%d%n",
                pid,
                heapMaxMiB,
                processors
        );
    }
}
~~~

Prints the **PID, `heapMaxMiB`, and `processors` of the JVM running the unit test**. These values **depend on the runtime environment**; never fabricate a fixed PID or CPU count. With `forkCount=0`, this test still runs, but measures the **Maven JVM** instead of a fork—making a useful experiment.

**Total tests:** 2 in `AppTest` + 1 in `ForkBudgetTest` = **3 tests**.

### 7.5. Building and Running

From root:

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
~~~

With JDK 17+ and working dependency/plugin resolution, expect:

~~~text
Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

The "Tests run: 3" line represents the **aggregate count** across test classes/reports; Surefire logs normally print per-class summaries as well. Do not treat these two lines as a complete literal log transcript.

In `ForkBudgetTest` logs/reports, you will see a line of the form:

~~~text
TEST JVM pid=<ACTUAL_PID> heapMaxMiB=<ACTUAL_VALUE> processors=<ACTUAL_VALUE>
~~~

This is a **pattern to recognize**, not literal stdout containing angle brackets. `heapMaxMiB` with `-Xmx256m` is typically near 256 MiB, though minor differences occur due to JVM ergonomics and unit conversion.

Run the application:

~~~bash
java -jar target/maven-fork-budget-demo-1.0.0.jar
~~~

**Exact stdout of `App.main`:**

~~~text
FORK DEMO: 42
~~~

This comes from running the Java application after the build, not directly from `mvn verify`.

---

## 8. Experiments Varying `forkCount` and `reuseForks`

### 8.1. Baseline: One Reusable Fork

~~~bash
mvn -B -ntp "-Dtest.forkCount=1" "-Dtest.reuseForks=true" clean verify
~~~

Executes 3 unit tests. With default settings, both test classes can execute in one forked JVM. Inspect the PID printed by `ForkBudgetTest` in reports rather than assuming a fixed PID.

### 8.2. Up to Two Forks in the Module

~~~bash
mvn -B -ntp "-Dtest.forkCount=2" "-Dtest.reuseForks=true" clean verify
~~~

Surefire is allowed up to two concurrent JVMs, though the demo only has **two tiny test classes**. Do not treat timing differences on this small demo as proof that 2 forks are faster on a large application. Measure on real test suites.

### 8.3. Fresh JVM per Test Class

~~~bash
mvn -B -ntp "-Dtest.forkCount=1" "-Dtest.reuseForks=false" clean verify
~~~

This spawns a new process for each test class, preventing static state leaks between classes at the cost of startup overhead. It does not isolate individual **test methods** into separate JVMs; both methods in `AppTest` remain in one process.

### 8.4. No Forking: Diagnostics Only

~~~bash
mvn -B -ntp "-Dtest.forkCount=0" clean test
~~~

With `forkCount=0`, Surefire runs inside the Maven JVM; `argLine` has **no effect** on a separate test JVM because no fork exists. Consequently, `heapMaxMiB` may differ from the `-Xmx256m` set in the POM.

**Never use `forkCount=0` as a default workaround for `OutOfMemoryError`.** You merely move the workload into the Maven JVM and introduce risks from sharing system properties and classloaders with Maven. Surefire docs warn that combining no-fork with parallel Maven reactor `-T` risks race conditions on global system properties.

### 8.5. CPU-Scaled `forkCount`: `1C`

~~~bash
mvn -B -ntp "-Dtest.forkCount=1C" clean verify
~~~

On a runner where the JVM sees `availableProcessors()=4`, the limit corresponds to four forks for **the module**. The demo only has two classes, so four JVMs are not needed. In memory-constrained CI, never enable `1C` without checking total heap and native overhead across all forks.

---

## 9. Changing Test JVM Heap from the Command Line

Because the POM interpolates `${test.jvm.args}`:

~~~bash
mvn -B -ntp \
  "-Dtest.forkCount=1" \
  "-Dtest.jvm.args=-Xms64m -Xmx384m -XX:MaxMetaspaceSize=192m" \
  clean verify
~~~

This uses **Bash/Linux/macOS** `\` line continuation. On PowerShell or CMD, write it on a single line:

~~~text
mvn -B -ntp "-Dtest.forkCount=1" "-Dtest.jvm.args=-Xms64m -Xmx384m -XX:MaxMetaspaceSize=192m" clean verify
~~~

Pass the entire Java options string inside one `-Dtest.jvm.args=...` argument to Maven; Surefire parses and splits JVM options when launching the fork.

### 9.1. Changing the Maven Heap Is Separate

Bash:

~~~bash
export MAVEN_OPTS="-Xms128m -Xmx512m"
mvn -B -ntp clean verify
~~~

PowerShell:

~~~powershell
$env:MAVEN_OPTS = "-Xms128m -Xmx512m"
mvn -B -ntp clean verify
$code = $LASTEXITCODE
Write-Output "maven_exit=$code"
~~~

`MAVEN_OPTS` affects the JVM running Maven. Surefire forks still use `test.jvm.args` from the POM unless other JVM options are inherited from the environment via a separate mechanism.

### 9.2. `JAVA_TOOL_OPTIONS` vs. `MAVEN_OPTS`

The `JAVA_TOOL_OPTIONS` environment variable is recognized by JVM startup in many environments and can apply to **both the Maven JVM and child JVMs** if inherited.

For example:

~~~bash
export JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=2"
mvn -B -ntp clean verify
~~~

This can cap `availableProcessors()` as reported by Java to 2 across affected processes. However, it does **not** enforce an OS cgroup CPU limit, nor does it add or remove physical CI CPU capacity. For explicit fork control, prefer setting Surefire `argLine`, Maven launcher options, and runner limits rather than relying implicitly on a variable applied globally to every process.

### 9.3. With JaCoCo or Java Agents

Plugins such as JaCoCo `prepare-agent` set the `argLine` Maven property to attach `-javaagent`. If you hardcode a new `<argLine>`, you risk **overwriting the Java agent**, leaving coverage reports empty.

Surefire supports **late property evaluation**:

~~~xml
<argLine>@{argLine} ${test.jvm.args}</argLine>
~~~

This is a **JaCoCo integration snippet**, omitted from the runnable POM. When using it, ensure `argLine` is initialized validly (for example, declared empty in POM properties) or populated by another plugin before Surefire runs; otherwise literal `@{argLine}` may end up on the `java` command line.

**Do not paste this snippet verbatim into the demo POM expecting JaCoCo to appear.** This demo does not configure JaCoCo, so `${test.jvm.args}` alone suffices.

---

## 10. What Levels of Parallelism Actually Exist in JUnit 5?

JUnit Jupiter does **not** run test methods in parallel by default. Increasing Surefire `forkCount` for multiple processes is one mechanism; enabling parallel execution inside the test engine is another.

When you genuinely want JUnit 5 to run methods concurrently, add a file:

~~~text
src/test/resources/junit-platform.properties
~~~

with contents:

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=2
~~~

**This file is NOT one of the demo's four core files.** It is an optional experiment to enable only when test fixtures and resources are thread-safe.

### 10.1. Forks vs. Threads

| Mode | Heap/Static Isolation | Spawns New JVM? | Shared Resource Risk |
| --- | --- | --- | --- |
| Fresh Surefire fork | Process memory isolated | Yes | Still collides on ports/files/DB |
| Reused Surefire fork | Classes can share state within process | Not per class | Static state/leaks |
| JUnit parallel methods | Shares JVM/heap/statics | No | Race conditions in code |
| Maven `-T` | Runs reactor modules concurrently | Not necessarily | Build/test outputs and external resources |

### 10.2. Never Enable All Three Axes at Once

A configuration like:

~~~text
Maven -T 4
Surefire forkCount=2
JUnit fixed parallelism=4
~~~

can create far more concurrent test tasks than available CPU/RAM. Reduce risk by establishing a baseline on each axis, measuring wall time and peak resource draw, and adjusting **one variable at a time**.

### 10.3. Tests Mutating Static State

Tests might modify:

~~~java
System.setProperty("app.mode", "test");
java.util.Locale.setDefault(java.util.Locale.US);
~~~

inside the same JVM. Under concurrent execution, another test can observe unexpected global state. Use per-test dependency injection, resource locking, JUnit isolation annotations, or sequential execution where needed. `forkCount` will not save two forks competing over an external service.

---

## 11. Managing Shared Resources Across Forks

These resources are **not automatically isolated** across separate processes:

- Hardcoded TCP ports like `localhost:8080`.
- Shared output files like `target/test-output/result.txt`.
- Shared database schemas like `test_schema`.
- Redis queues or key prefixes.
- Selenium/browser processes and download directories.
- Static mock server endpoints.
- Docker daemon / Testcontainers spawning multiple containers simultaneously.

### 11.1. Using the `surefire.forkNumber` Placeholder

Surefire supports `${surefire.forkNumber}` in certain configurations such as `argLine` and `systemPropertyVariables`. For example:

~~~xml
<systemPropertyVariables>
    <test.schema>test_schema_${surefire.forkNumber}</test.schema>
</systemPropertyVariables>
~~~

This is an **illustrative snippet**, not in the runnable POM; it passes a per-fork schema name provided tests/DB setup actually read that property.

When combining Maven `-T` and `forkCount`, Surefire assigns numbering so multiple concurrent forks do not collide on numbers **within that Maven session**, per plugin documentation. Never treat this numbering as a **globally unique ID** across independent CI jobs: each invocation restarts numbering.

### 11.2. Fork-Number-Based Ports

You can derive ports or directories from fork numbers, though you must still verify the port is free and handle contention with other processes on the same runner. Simply adding `basePort + forkNumber` without port reservation does not guarantee zero collisions.

### 11.3. Database/Service Isolation

Each fork or suite can use its own namespace/schema, fixture cleanup, and bounded connection pool. When tests rely on an expensive external service that is hard to duplicate, running sequentially or capping pools can yield higher throughput than launching many competing JVMs.

---

## 12. Fork Timeouts, Test Timeouts, and CI Timeouts Differ

### 12.1. Surefire `forkedProcessTimeoutInSeconds`

~~~xml
<forkedProcessTimeoutInSeconds>180</forkedProcessTimeoutInSeconds>
~~~

This Surefire parameter **kills the forked test process after a time limit** if execution hangs. A value of `0` waits indefinitely (often the default), which is unsuitable if you want hung CI tests caught promptly.

This is **not** a per-method timeout: one slow class or a sequence of tests in a reused fork consumes the same cumulative process budget.

### 12.2. `forkedProcessExitTimeoutInSeconds`

~~~xml
<forkedProcessExitTimeoutInSeconds>30</forkedProcessExitTimeoutInSeconds>
~~~

This controls how long Surefire waits for the child JVM **to exit after tests finish**. If tests leave non-daemon threads running without shutting them down, the process can hang on exit; this parameter releases it rather than waiting forever. It does not time out running test logic.

### 12.3. JUnit `@Timeout`

Method timeout snippet:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

class NetworkTimeoutTest {
    @Test
    @Timeout(5)
    void boundedOperation() {
        // Test must implement appropriate logic and clean up resources.
    }
}
~~~

This is an illustration, **not a required extra test in the demo**. JUnit `@Timeout(5)` defaults to seconds and bounds a single test. For non-interruptible native blocking operations, proper cleanup design is still necessary.

### 12.4. CI Job Timeout

GitHub Actions:

~~~yaml
jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 20
~~~

This is a **job header snippet**. The job timeout wraps the entire checkout, setup, dependency downloads, compilation, and tests—not just the forked test JVM.

### 12.5. Do Not Use Timeouts to "Cure" CPU Starvation

CPU throttling or excessive forks can make normal tests run slowly. Raising timeouts does not fix memory pressure or oversubscription. Measure CPU utilization, throttling, GC pauses, and queue waits; reduce concurrency if needed.

---

## 13. GitHub Actions: Java 17 CI Example with Explicit Limits

File `.github/workflows/maven-test.yml`:

~~~yaml
name: Maven tests with bounded Surefire forks

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    env:
      MAVEN_OPTS: "-Xms128m -Xmx512m"

    steps:
      - name: Checkout
        uses: actions/checkout@v7

      - name: Set up Java 17
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Inspect toolchain
        run: |
          mvn -version
          java -version

      - name: Run Maven tests
        run: >
          mvn -B -ntp -T 1
          "-Dtest.forkCount=1"
          "-Dtest.reuseForks=true"
          clean verify

      - name: Upload Surefire reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: surefire-reports
          path: target/surefire-reports/
          if-no-files-found: warn
~~~

This configuration intentionally picks:

- **One** Maven reactor worker (`-T 1`).
- **One** Surefire test fork per module (`forkCount=1`).
- Fork reuse enabled.
- Maven JVM capped at `-Xmx512m` via `MAVEN_OPTS`.
- Test JVM capped at `-Xmx256m` via the POM's `argLine`.
- A 20-minute job timeout as an outer guardrail.
- Report upload via `if: always()` for diagnostics even when tests fail.

**Note:** the label `ubuntu-latest` does not guarantee an exact RAM amount across all repositories and accounts. Actual RAM/CPU depend on the GitHub-hosted runner type; check GitHub's runner tables for public/private/plan tiers before raising heap budgets.

### 13.1. `cache: maven` Does Not Control Test RAM

`actions/setup-java@v6` with `cache: maven` restores Maven dependencies to reduce network downloads. **It does not bound `-Xmx`**, check memory pressure, or reduce fork counts.

### 13.2. Self-Hosted Runners

On self-hosted runners, running multiple CI jobs on one host can cause the **combined memory of concurrent jobs** to exceed host RAM even when each individual job looks modest. Manage concurrency at the runner scheduler or container limit level.

### 13.3. Job Timeout Does Not Replace OOM Diagnosis

If a job is killed for memory, raising `timeout-minutes` fixes nothing. Inspect runner logs, OOM events, and peak process memory.

---

## 14. GitLab CI: Same Maven Limits, Different Infrastructure

Illustrative `.gitlab-ci.yml`:

~~~yaml
image: maven:3.9-eclipse-temurin-17

stages:
  - test

variables:
  MAVEN_OPTS: "-Xms128m -Xmx512m"

verify:
  stage: test
  script:
    - mvn -version
    - mvn -B -ntp -T 1 "-Dtest.forkCount=1" clean verify
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml
    paths:
      - target/surefire-reports/
~~~

The image tag is a common example; for strong reproducibility/security, pin an approved image digest. GitLab runners can use Docker, Kubernetes, or shell executors, so **memory/CPU limits** come from runner/namespace/pod/container settings—they are **not** defined merely by setting `MAVEN_OPTS` in YAML.

### 14.1. GitLab Resource Limits

GitLab job timeout and container memory limit are two separate controls. Job timeout limits duration; container limits govern available memory, typically configured by the executor or Kubernetes resource settings.

### 14.2. Never Use Artifacts to Mask Test Failures

`when: always` preserves diagnostic reports on failure. It does **not** turn a non-zero Maven exit into a passing job. Never add `allow_failure: true` or `|| true` just to upload reports.

### 14.3. Jenkins and Other CI Systems

Jenkins pipelines depend on agent labels, container plugins, Docker/Kubernetes pod templates, and resource quotas. The same rule applies: align **in-process JVM limits** with **infrastructure RAM/CPU limits** and monitor peak usage.

---

## 15. What CI Limits Should You Measure?

| Resource | Key Indicators | Risk |
| --- | --- | --- |
| CPU cores/quota | Active processors, CPU usage/throttling | Many forks running slower |
| Container RAM | Memory limit, RSS/working set, OOM events | `SIGKILL` / `OOMKilled` |
| Java heap | Usage, `maxMemory`, GC pauses | `Java heap space` |
| Metaspace | Class metadata, Metaspace usage | Metaspace OOM |
| Native/direct memory | Buffer allocations, RSS | Container kill despite spare heap |
| Thread count | Threads, stacks, native limits | `Unable to create native thread` |
| Disk space | `target`, temp, browser logs, dependency cache | `No space left on device` |
| File descriptors | Open files/sockets | `Too many open files` |
| CI time | Job deadline, test duration | Deadline exceeded |
| Network/DB | Connection pools, service latency | Timeouts/flaky tests |
| Test isolation | Ports, paths, schemas | Race conditions |

### 15.1. Java Runtime Measurements

In the demo's `ForkBudgetTest`:

~~~java
Runtime.getRuntime().maxMemory()
Runtime.getRuntime().availableProcessors()
ProcessHandle.current().pid()
~~~

reveal what heap limit and CPU count the test JVM actually sees. However, `maxMemory` **does not measure peak RSS** or remaining container memory.

### 15.2. Checking Cgroups on Linux

On Linux runners/containers using **cgroup v2**, you may find:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
~~~

`memory.max` may show bytes or `max` when unlimited at that cgroup. These paths **do not exist on all Linux runners**, especially systems using cgroup v1 or different namespaces. Do not treat `No such file` as a Maven error.

### 15.3. Inspecting Running Processes During Tests

The JDK provides:

~~~bash
jcmd <ACTUAL_PID> VM.flags
jcmd <ACTUAL_PID> GC.heap_info
~~~

where `<ACTUAL_PID>` must be replaced with the real PID from test logs or process listings. This is a **command template**; do not paste angle brackets literally into a terminal. `jcmd` requires a JDK/tools and attach permissions; sandboxes or container security policies may restrict it.

On Linux:

~~~bash
ps -o pid,rss,cmd -p <ACTUAL_PID>
~~~

`RSS` is resident set size, which differs from heap usage and can include shared mappings. Track peak RSS over the course of the entire job to guide sizing.

### 15.4. GC Logs

When investigating GC pressure, you can add to `test.jvm.args` (illustrative snippet):

~~~text
-Xlog:gc*:file=target/gc-%p.log:time,level,tags
~~~

`%p` is the PID placeholder supported by JVM unified logging in filenames. This prevents multiple forks from overwriting one log file; ensure `target` exists, the runner permits writes, and logs comply with data policies. GC logs expose pause/collection pressure, though they do not replace measuring native and container memory.

---

## 16. Distinguishing `OutOfMemoryError` Types and Process Failures

### 16.1. Java Heap Space

~~~text
java.lang.OutOfMemoryError: Java heap space
~~~

Usually means Java heap could not satisfy an allocation inside that JVM. Investigate:

- The `-Xmx` limit of that **exact test fork**.
- Tests holding long-lived references, caches, or static state.
- Fixtures creating huge structures or loading entire files into RAM.
- Leaks appearing only when `reuseForks=true` runs many classes in one process.
- GC behavior and peak live set.

Never blindly raise `-Xmx` on a fixed-RAM runner; doing so can turn a heap OOM into a container `OOMKill`.

### 16.2. Metaspace

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

Can result from loading too many classes/classloaders or setting the metaspace cap too low. Check `-XX:MaxMetaspaceSize`, frameworks, dynamic proxies, bytecode generation, and classloader leaks. If the demo's 128 MiB cap is too small for a real project, measure and adjust accordingly.

### 16.3. Unable to Create Native Thread

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

Caused by process/thread limits, native memory exhaustion, `ulimit`/pids cgroup caps, or thread leaks. Increasing Java heap usually **does not fix this** and can even leave less native RAM.

### 16.4. Process Exit 137 / `SIGKILL`

On Linux, exit code **137** normally corresponds to `SIGKILL` (128+9). A common trigger is the kernel/cgroup OOM killer, though a job timeout or external policy manager can also send `SIGKILL`. **Never assert exit 137 is always OOM.** Check CI logs, `dmesg`/`memory.events` if accessible, and determine what terminated the process.

### 16.5. Forked VM Terminated Without Properly Saying Goodbye

Surefire reports when the forked VM drops its connection:

~~~text
The forked VM terminated without properly saying goodbye
~~~

Possible causes:

- Fork killed due to memory, time, or resource limits.
- Test or library called `System.exit`.
- Native crash or fatal JVM error.
- Fork failed to start due to bad JVM flags, command line, or classpath.
- OS/container signal, full disk, or exhausted file descriptors.

This message is a **symptom**, not a root cause. Inspect process exit codes, crash dumps, CI logs, Surefire reports, JVM error logs, and the fork command line.

### 16.6. Timeouts Are Not Always OOM

If `forkedProcessTimeoutInSeconds` triggers, inspect deadlocks, network hangs, CPU throttling, GC pauses, resource contention, and test setup/teardown. Raising the timeout without fixing the cause leaves flakiness intact.

---

## 17. Surefire Reports and Testing Evidence

After `mvn clean verify`, inspect:

~~~text
target/surefire-reports/
    TEST-vn.example.performance.AppTest.xml
    TEST-vn.example.performance.ForkBudgetTest.xml
    vn.example.performance.AppTest.txt
    vn.example.performance.ForkBudgetTest.txt
~~~

Report names can differ if `reportNameSuffix` or providers are configured; the list above matches the sample POM.

When the example passes cleanly, total tests are:

~~~text
AppTest:        2 tests
ForkBudgetTest: 1 test
Total:          3 tests, 0 failures, 0 errors, 0 skipped
~~~

Distinguish:

- **Surefire XML reports:** test count, duration, failures/errors, and captured `system-out`.
- **JVM GC logs:** heap pressure and collection frequency.
- **CI container metrics:** peak RSS/memory usage, throttling, OOM events.
- **Maven logs:** phases/plugins, test JVM fork startup and errors.
- **Application logs:** resource setup/teardown and external services.

Even on `BUILD SUCCESS`, verify the **test count** in case CI accidentally skipped tests or read stale reports.

### 17.1. Running a Single Class for Diagnostics

~~~bash
mvn -B -ntp -Dtest=ForkBudgetTest test
~~~

Runs only that class (one test here). **Never mark an entire suite as passing** based on this command. It is useful for inspecting `heapMaxMiB`, `processors`, and PID under experimental flags.

### 17.2. Never Hide Test Failures

Never use these flags as a release quality gate:

~~~bash
mvn -DskipTests package
mvn -Dmaven.test.failure.ignore=true verify
mvn -fn clean verify
~~~

They serve narrow diagnostic purposes, **never proving** required tests passed. Maven's `-fn` can return exit code 0 despite module failures.

### 17.3. Never Swallow Exit Codes When Piping Logs with `tee`

Bash:

~~~bash
set -o pipefail
mvn -B -ntp clean verify | tee build.log
status=$?
exit "$status"
~~~

`pipefail` preserves Maven's failure exit status even when `tee` succeeds. In PowerShell, check `$LASTEXITCODE` directly after Maven CLI rather than relying only on the last text line.

---

## 18. Failsafe: Integration Tests Have Their Own Forks and Budget

Maven commonly separates:

- **Surefire** for unit tests during the `test` phase.
- **Failsafe** for integration tests during `integration-test` and outcome checks during `verify`.

Failsafe is not a "free zero-memory Surefire": it has its own `forkCount`, `reuseForks`, `argLine`, and timeout options. When CI runs both unit and integration tests, budget all active phases and profiles.

### 18.1. Failsafe Integration Snippet

If a project has an integration test such as `DatabaseIT.java` and an integration test environment properly set up, add to `build/plugins`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
        <argLine>-Xms128m -Xmx512m</argLine>
        <forkedProcessTimeoutInSeconds>600</forkedProcessTimeoutInSeconds>
    </configuration>
</plugin>
~~~

This is an **illustrative plugin snippet**, omitted from the core runnable POM. Do not insert and run it without integration tests and required DB/services. Goals `integration-test` and `verify` bind to their corresponding lifecycle phases per Failsafe defaults.

### 18.2. Why Does Failsafe Use `verify`?

Failsafe lets Maven execute `post-integration-test` cleanup before failing the build at `verify`. Running `mvn integration-test` directly bypasses failure verification and cleanup; for integration-test pipelines, invoke `mvn verify`.

### 18.3. Budgeting External Services and Containers

Testcontainers or Dockerized DBs do not live inside Java heap. They have **their own process/container memory and disk footprint** charged against the CI runner. When raising Failsafe/Surefire forks where each fork starts its own DB, include container memory and CPU in your budget.

### 18.4. Do Unit Tests and ITs Run Simultaneously?

Within the **default lifecycle of a single Maven module**, `test` precedes `integration-test`, so Surefire and Failsafe for that module do not overlap at peak RAM. However, under reactor `-T`, different modules can be in **different phases simultaneously**, or CI may run **multiple concurrent jobs/containers**, so the runner can still experience overlapping processes.

---

## 19. Step-by-Step Tuning Strategy

### Step 1 — Establish a Reliable Baseline

~~~bash
mvn -B -ntp -T 1 "-Dtest.forkCount=1" clean verify
~~~

Record:

- Total test count, failures/errors/skips.
- Wall-clock duration.
- Runner memory/CPU limits.
- Peak RSS/working set and CPU utilization.
- Surefire fork PID and max heap.
- Slow test classes and GC metrics if available.

### Step 2 — Hold Everything Else Fixed, Vary One Axis

Try:

~~~bash
mvn -B -ntp -T 1 "-Dtest.forkCount=2" clean verify
~~~

If faster and peak memory still leaves healthy headroom, keep it. If OOM or flaky, revert to 1 and investigate.

### Step 3 — Try Parallel Reactor

For multi-module projects whose graph allows concurrency:

~~~bash
mvn -B -ntp -T 2 "-Dtest.forkCount=1" clean verify
~~~

Peak concurrent forks can reach two when independent modules test simultaneously. Do not over-extrapolate from a single-module demo: `-T 2` on a single-module project yields no reactor parallelism.

### Step 4 — Tune Memory

If Java heap OOM occurs and the runner has spare RAM:

- Measure live set and GC logs.
- Locate tests retaining unnecessary objects.
- Raise test heap deliberately, e.g., 256 to 384 MiB.
- Recalculate the total budget across all forks.

If container `OOMKill` occurs:

- Reduce `forkCount` and `-T` first.
- Trim unnecessary services/containers.
- Avoid high `MaxRAMPercentage` across multiple forks.
- Increase runner memory only after measurement and approval.

### Step 5 — Audit Isolation and Flakiness

If parallelism introduces intermittent failures:

- Check shared ports, schemas, and files.
- Eliminate dependencies on test ordering or global static state.
- Add resource locks if the framework supports them.
- Run non-thread-safe tests sequentially.
- Consider `reuseForks=false` for suites that leak state while measuring startup overhead.

### Step 6 — Lock In CI Guardrails

- Size job timeouts and fork timeouts appropriately for the suite.
- Never skip required tests.
- Always archive Surefire reports on failure.
- Preserve memory headroom; avoid sitting near 100% of the limit.
- Keep the baseline reproducible to debug regressions.
- Pin Maven, JDK, plugins, and input dependencies.
- Never change `-T`, `forkCount`, heap, and JUnit parallelism in the same experiment: you will not know which knob caused the outcome.

---

## 20. Quick Diagnostic Reference

| Symptom | Primary Suspect | Next Step |
| --- | --- | --- |
| Maven process OOM before tests | Maven/plugin heap too small | Measure Maven JVM and `MAVEN_OPTS` |
| Test process throws `Java heap space` | Fork heap too small or test data leak | Check `argLine`, `maxMemory`, live heap usage |
| Test process throws `Metaspace` | Low metaspace cap or classloader leak | Measure classloading, adjust cap with evidence |
| Exit 137 with no Java OOM | Possible `SIGKILL`/`OOMKill` | Check runner/cgroup logs and timeouts |
| `Forked VM terminated unexpectedly` | OOM, crash, `System.exit`, bad flags | Inspect dumps, logs, process status |
| `forkCount=0` "makes error disappear" | Moved tests into Maven JVM | Do not conclude memory leak is fixed |
| `forkCount=1C` slows down CI | CPU/RAM oversubscription | Lower count, measure throughput |
| `-T 4` on a single module | No parallel modules exist | Keep `-T 1` or refactor graph |
| `reuseForks=true` causes flakiness | Static state/resource leak between classes | Isolate fixtures or test `false` |
| `reuseForks=false` too slow | Repeated JVM startups | Use `reuseForks=true` once isolation-safe |
| Tests collide on port 8080 | Forks hardcode the same port | Allocate dynamic ports/namespaces |
| Test OOM despite small `-Xmx` vs. runner RAM | Non-heap, native memory, sidecars | Measure container-wide RSS and limits |
| `availableProcessors` exceeds quota | CPU visibility/config mismatch | Check cgroups/JDK, `ActiveProcessorCount` |
| JVM RAM percentages OOM with many forks | Each JVM claims % of whole container | Recalculate forks x heap + overhead |
| Surefire timeout during slow network | Hung test/service or throttling | Inspect network, teardown, CPU load |
| Exit timeout after tests pass | Lingering non-daemon threads | Clean up executors/services |
| Fewer JUnit tests ran than expected | Discovery pattern or skip flags | Inspect Surefire reports, `failIfNoTests` |
| Test log PID differs from Maven PID | Expected because forking is active | Verify `argLine` and process flags |
| Test PID matches Maven PID | `forkCount=0` or observation mistake | Check effective Surefire config |
| CI killed using Testcontainers | DB/browser containers use off-heap RAM | Budget service memory, reduce forks |
| GC log overwritten | Multiple forks write to same filename | Use `%p` or `forkNumber` |
| Maven and IDE use different JDKs | Mismatched toolchain/run config | Compare `mvn -version` and IDE runner |
| One module passes, reactor fails | Another module failed | Check Reactor Summary and `-pl`/`-am` scope |

---

## 21. Practice Exercises

### Exercise A — Identifying the JVMs

Draw a diagram of the Maven JVM + two Surefire forked JVMs + one DB container. If each fork sets `-Xmx512m`, why can total job RAM exceed 1,024 MiB?

### Exercise B — Runnable Build

Create the four files from section 7 and run `mvn -B -ntp clean verify`. Verify **3 tests PASS**, then run `java -jar target/maven-fork-budget-demo-1.0.0.jar`. What is the exact stdout?

### Exercise C — Printing Heap and PID

Open `ForkBudgetTest` reports. Record the actual `pid`, `heapMaxMiB`, and `processors`. Can you deduce peak container RSS from these three values alone?

### Exercise D — Fork Reuse

Run `-Dtest.reuseForks=true` then `false`. With 2 test classes, how many JVMs does each mode theoretically create? Why doesn't timing this small lab predict a suite of thousands of classes?

### Exercise E — No Fork

Run `-Dtest.forkCount=0`. Why does `argLine=-Xmx256m` not configure the Maven JVM's heap? When does no-fork also risk system-property races?

### Exercise F — `1C`

A CI container reports `availableProcessors=6` to Java but has only 4 GiB RAM. What problem can `forkCount=1C` with `-Xmx768m` per fork cause even before adding native overhead?

### Exercise G — `-T` Multiplying Forks

A reactor runs up to 3 modules testing concurrently with `forkCount=2`. What is the theoretical maximum number of concurrent test JVMs? With JUnit fixed `parallelism=2` inside each fork, how many active test tasks can run? Are enough CPUs guaranteed?

### Exercise H — Budgeting

Take the 4 GiB example from section 6. Change `forkCount=2` to `1` and recalculate maximum test heap. Why does that difference **not** equal a guaranteed RSS drop?

### Exercise I — Maven vs. Test JVM

Set `MAVEN_OPTS="-Xmx512m"` and `test.jvm.args="-Xmx256m"`. Which process receives which configuration? How can you confirm via PID and `Runtime`?

### Exercise J — `JAVA_TOOL_OPTIONS`

Set `JAVA_TOOL_OPTIONS="-XX:ActiveProcessorCount=2"` in a sandbox terminal and run the sample project. Why does this change the CPU count Java sees without actually adding or capping runner CPU hardware?

### Exercise K — Heap OOM vs. Container Kill

Distinguish `OutOfMemoryError: Java heap space` from exit code 137. What evidence is needed before concluding exit 137 was the kernel OOM killer?

### Exercise L — Metaspace

If Spring/Mockito tests load too many classes and hit `Metaspace` at a 128 MiB cap, will raising `-Xmx` fix it? What should you measure?

### Exercise M — Thread Leaks

A test starts a non-daemon executor and never shuts it down. How does `forkedProcessTimeoutInSeconds` differ from `forkedProcessExitTimeoutInSeconds`? What is the proper cleanup fix?

### Exercise N — Shared Resources

Two forks both write `target/test-output.json` and bind `localhost:8080`. Design separate paths, ports, and DB schemas using `surefire.forkNumber`, and explain why inter-job isolation is still needed.

### Exercise O — JUnit Parallelism

Enable `junit-platform.properties` with fixed `parallelism=2`. If tests share a mutable static collection, what can happen? When should you choose sequential method execution?

### Exercise P — Failsafe

An integration test spins up a Dockerized database. Why is Docker memory outside Failsafe's `-Xmx`? Design a combined budget for the test JVM and DB container.

### Exercise Q — CI Reports

In GitHub Actions / GitLab CI, why should Surefire reports be uploaded on job failure? Does `if: always()` or `when: always` turn a Maven failure into a pass?

### Exercise R — Tuning Experiment

Pick a real test suite, keep source and runner identical, and sequentially benchmark baseline, `fork2`, `-T2/fork1`, and `heap384`. Record runtime, peak memory, and test failures. Make your choice based on measurements rather than intuition.

### Exercise S — Never Mask Failures

Why are `mvn -fn verify`, `-DskipTests`, or Bash `|| true` unsuitable for release quality gates? Write a script preserving Maven's exact exit code.

### Exercise T — Timeouts

A workflow has `timeout-minutes=20`, `forkedProcessTimeoutInSeconds=180`, and `@Timeout(5)`. At what level does each limit apply? Why can't job timeouts cure memory exhaustion?

---

## 22. Production CI Rollout Checklist

- [ ] Recorded exact Maven, JDK, Surefire, and Failsafe versions.
- [ ] Accounted for separate Maven JVM and test fork JVM heaps.
- [ ] Sized `forkCount` for **actual RAM and CPU**, not core count alone.
- [ ] Understood `reuseForks` and static state leak risks.
- [ ] Computed upper bound when `-T` multiplies concurrent modules.
- [ ] Accounted for additional threads/tasks if JUnit parallelism is enabled.
- [ ] Never treated `-Xmx` as a total RSS limit for the JVM.
- [ ] Budgeted metaspace, direct/native buffers, thread stacks, and JVM overhead.
- [ ] Budgeted Maven JVM, compiler/plugin processes, and sidecars/DBs/containers.
- [ ] Maintained memory headroom instead of hugging the cgroup limit.
- [ ] Distinguished `MAVEN_OPTS`, Surefire `argLine`, and `JAVA_TOOL_OPTIONS`.
- [ ] Preserved agent flags properly if JaCoCo or Java agents are used.
- [ ] Avoided `forkCount=0` + `-T` parallel execution without assessing race risks.
- [ ] Never raised JVM, thread, and module concurrency simultaneously without measuring.
- [ ] Isolated files, ports, DB schemas, and fixtures across forks.
- [ ] Configured Surefire fork timeout, exit timeout, and CI job timeout intentionally.
- [ ] Budgeted Failsafe IT services in their own resource allowance.
- [ ] Verified test counts and Surefire XML reports without skipping tests.
- [ ] Audited logs/cgroups before blaming exit 137 or VM termination on OOM.
- [ ] Scoped logs and GC diagnostics with PID or fork identifiers where needed.
- [ ] Collected wall-clock duration, peak RSS/memory, and CPU contention metrics.
- [ ] Preserved exact exit codes in CI scripts without `-fn` or ignore flags.
- [ ] Verified real runner limits rather than assuming from runner labels.
- [ ] Validated configuration changes on real suites across representative runs.

**Conclusion:** Surefire `forkCount` and `reuseForks` govern the count and lifecycle of **test JVMs**, while `argLine` sets their JVM options; Maven `-T` governs **inter-module** parallelism, and JUnit Jupiter handles thread parallelism within a test JVM. In CI, **`-Xmx` caps only a single process's heap**—fast, reliable builds require budgeting non-heap memory, the Maven JVM, all forks, external services, and headroom against actual runner limits. Start simple, adjust one concurrency axis at a time, validate with test reports and CPU/RSS/GC metrics, and never mask failures behind timeouts or skip flags.

## 23. Official References

- [Apache Maven Surefire 3.5.4 — surefire:test](https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-surefire-plugin/test-mojo.html): `forkCount`, `reuseForks`, `argLine`, process timeouts, `failIfNoTests`.
- [Apache Maven Surefire — Fork Options and Parallel Test Execution](https://maven.apache.org/surefire/maven-surefire-plugin/examples/fork-options-and-parallel-execution.html): `1C`, fork number, reuse behavior, interaction with Maven `-T`.
- [Apache Maven Surefire — Debugging Tests](https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-surefire-plugin/examples/debugging.html): fork vs. non-fork diagnostics.
- [Apache Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/): unit tests vs. integration tests, `integration-test`, `post-integration-test`, `verify`.
- [Apache Maven Surefire — Using JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html): JUnit 5/Surefire tests.
- [JUnit 5 User Guide — Parallel Execution](https://docs.junit.org/5.11.4/user-guide/#writing-tests-parallel-execution): JUnit Jupiter default and opt-in parallel settings.
- [Oracle JDK 17 — java Command Reference](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): `-Xms`, `-Xmx`, `-XX:ActiveProcessorCount`, and JVM options.
- [OpenJDK — Container Awareness](https://openjdk.org/jeps/8182070): container CPU/memory ergonomics.
- [GitHub Docs — Choosing the Runner for a Job](https://docs.github.com/en/actions/how-tos/write-workflows/choose-where-workflows-run/choose-the-runner-for-a-job): runner CPU/RAM by repo/plan/label.
- [GitHub Docs — Workflow Syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): `timeout-minutes`, jobs, permissions.
- [actions/setup-java v6](https://github.com/actions/setup-java): JDK setup/cache and runtime requirements.
- [actions/checkout](https://github.com/actions/checkout): checkout action.
- [GitLab CI/CD YAML Reference](https://docs.gitlab.com/ci/yaml/): `artifacts:reports:junit`, `when: always`, job timeout.
- [GitLab Runner — Docker Executor](https://docs.gitlab.com/runner/executors/docker.html): container resource config.
- [GitLab Runner — Kubernetes Executor](https://docs.gitlab.com/runner/executors/kubernetes/): resource limits/requests.
