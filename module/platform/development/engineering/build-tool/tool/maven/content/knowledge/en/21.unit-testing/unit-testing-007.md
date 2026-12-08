# Forked JVMs, Process Reuse, and Test State Isolation in Maven

## 1. Why can Maven run tests in a separate JVM?

A unit test suite may pass when run alone yet fail when run alongside other tests. Sometimes the cause is not the assertion itself, but **shared state**: `static` fields, JVM system properties, singleton caches, background threads, locale, timezone, classloaders, or external resources such as files and network ports.

Maven Surefire Plugin provides ways to manage the **test execution JVM**. Rather than running all tests inside the same JVM running Maven, Surefire can launch one or more **forked JVM processes**. The most important parameters are:

- `forkCount`: maximum number of **concurrent test JVMs** for a single Surefire execution in context.
- `reuseForks`: whether each forked JVM is **reused across multiple test classes**.
- `argLine`: **JVM options** for the **forked** test process, such as heap size or system properties.
- `systemPropertyVariables`: system properties Surefire passes into the test execution context.
- `forkedProcessTimeoutInSeconds` and related timeout settings: how hung processes are monitored; consult the documentation for your exact plugin version.

In Maven 3 and Surefire 3.5.4, a common default is **`forkCount=1`, `reuseForks=true`**: one forked JVM is launched per module and reused across consecutive test classes. With `reuseForks=false`, Surefire creates a **new JVM per test class**, not per `@Test` method.

This lesson belongs to **Unit Testing** and targets these goals:

1. Distinguish **Maven JVM**, **forked test JVM**, **test class**, **test method**, and **thread**.
2. Understand the meaning, defaults, and common combinations of `forkCount`/`reuseForks`.
3. Know which types of state are isolated by a JVM boundary and which are not.
4. Practice with Java 17, JUnit Jupiter, and Surefire to observe PIDs, fork numbers, and `static` fields.
5. Control JVM options and system properties via `argLine` and `systemPropertyVariables`.
6. Choose strategies balancing speed, RAM, stability, and test flakiness risk.
7. Distinguish **fork parallelism**, **JUnit thread parallelism**, and **Maven reactor `-T`**.
8. Diagnose fork crashes, timeouts, test output, and classpath issues.

Versions in the examples are fixed for reproducibility on Java 17; there is no claim that they are the newest releases of Maven, JUnit, or Surefire.

## 2. Different execution boundaries

Picture the layout:

~~~text
Terminal
  │
  └── mvn test
        │
        ▼
  JVM running Maven (Maven process)
        │
        ├── Compiler Plugin: compile main/test sources
        │
        └── Maven Surefire Plugin
               │
               ├── Forked JVM #1
               │     ├── AlphaTest
               │     └── BetaTest (if reuseForks=true)
               │
               └── Forked JVM #2 (if forkCount permits/requires)
                     ├── GammaTest
                     └── DeltaTest
~~~

This diagram is **conceptual**; the actual number of forks depends on configuration, test class count, and scheduling.

Distinctions:

| Level | Example | Who shares state with whom? |
| --- | --- | --- |
| **Maven process** | JVM running Maven core/plugins | Maven itself and non-forked tasks; distinct from forked test JVMs. |
| **Forked JVM** | Child JVM spawned by Surefire | Test classes assigned to the same process can share JVM-wide state. |
| **Classloader** | Loader holding test/application classes | Governs visibility of `static` fields; not synonymous with process. |
| **Test class** | `AlphaTest` | Multiple test methods in the same class; forks are usually assigned **by class**. |
| **Test instance** | A JUnit test object | JUnit 5 defaults to per-method instances, which does not reset `static` fields. |
| **Thread** | Thread running a test | Threads in the same JVM share heap, system properties, and `static` state. |
| **OS/external resource** | File, DB, socket, service | Can be shared across multiple independent JVMs. |

**JVM isolation does not isolate the entire environment.** Two test JVMs have separate heaps, `static` fields, and system properties, yet can still edit the same `target/shared.txt` file, query the same database table, or contend for the same TCP port.

### Fork vs. thread

A forked JVM is a **new Java process** with its own PID, heap, GC, system properties, classloaders, and lifecycle. A new thread inside the same JVM **does not create a separate heap or `static` variables**. Setting `forkCount=2` and enabling JUnit parallel execution are independent decisions to keep separate when diagnosing race conditions.

## 3. The `forkCount` parameter

Per Surefire documentation, `forkCount` specifies the **maximum number of forked JVMs that can execute tests concurrently**.

| Value | Meaning |
| --- | --- |
| `0` | No forking: runs tests inside the **JVM executing Maven** per plugin mechanics. |
| `1` | At most one forked JVM at a time for the Surefire execution. |
| `2` | At most two concurrent forked JVMs; test classes are distributed across them. |
| `4` | At most four concurrent JVMs; may consume significantly more RAM. |
| `1C` | Maximum JVMs calculated as a multiplier of CPU cores seen by Surefire. |
| `1.5C` | Core multiplier; decimal values are only meaningful with the `C` suffix. |

Example in POM:

~~~xml
<configuration>
    <forkCount>2</forkCount>
</configuration>
~~~

This setting **does not mean** Maven always spawns two JVMs on every build. If there are no tests or too few tasks to need two forks, fewer processes may be observed. `forkCount` is a **concurrency cap**.

### Is `forkCount=0` the fastest?

Not necessarily. Skipping forking avoids child JVM startup overhead, yet removes the process boundary between Maven and tests, increasing the risk that tests mutate system properties or JVM state used by Maven/other plugins. Running multi-module parallel builds with `-T` without forking can introduce race conditions; Surefire documentation warns against combining those modes casually.

**`argLine` only takes effect when tests are forked.** With `forkCount=0`, JVM flags in `argLine` **are not applied to the already-started Maven JVM**. To configure Maven's own JVM, use `MAVEN_OPTS`, `.mvn/jvm.config`, or appropriate launcher options rather than expecting Surefire to retroactively change it.

### `forkCount=1C` and CPU effects

Suppose the environment reports four CPU cores to Maven/Surefire; `forkCount=1C` allows up to four concurrent test JVMs. However:

- Core counts visible inside containers may not match real CPU quotas.
- Each fork allocates its own heap, native memory, metaspace, and threads.
- Tests hitting a shared DB or HTTP service can still bottleneck on external resources.
- In a parallel reactor build, total JVM count multiplies by the number of concurrently running modules.

Do not pick `2C` or `4C` solely because a machine has many cores. Measure duration, RAM, and CI stability before adjusting.

## 4. The `reuseForks` parameter

`reuseForks` controls the **lifecycle of forked JVMs** when there are multiple test classes.

### `reuseForks=true`

Surefire can keep up to `forkCount` JVMs alive and **reuse** them across subsequent test classes. For example:

~~~text
forkCount=1, reuseForks=true

Maven JVM
  └── Test JVM PID=4101
        ├── AlphaTest
        ├── BetaTest
        └── GammaTest
  -> forked JVM exits when the test run completes
~~~

PID `4101` is an **example**, not fixed output.

Pros:

- Fewer JVM startups, reducing launch overhead.
- Can amortize classloader/framework/context initialization within the same JVM.
- Suitable when test classes clean up state and are order-independent.

Cons:

- `static` fields, singletons, JVM system properties, and background threads can persist across test classes in the same fork.
- A failing/dirty test can pollute the JVM for subsequent test classes.
- No guarantee a test starts in a "fresh" JVM when its turn arrives.

### `reuseForks=false`

Surefire spawns a **new JVM for each test class**, then shuts down that fork once the class finishes.

~~~text
forkCount=1, reuseForks=false

Maven JVM
   ├── Test JVM PID=5101 -> AlphaTest -> exits
   ├── Test JVM PID=5102 -> BetaTest  -> exits
   └── Test JVM PID=5103 -> GammaTest -> exits
~~~

This provides **per-test-class** isolation. Multiple `@Test` methods within the same class still run **in that class's single JVM**; there is no rule creating a fresh fork per method.

Pros:

- Prevents `static` state leakage across test classes.
- Each class starts with a clean heap and fresh JVM-level system properties.
- Helpful for legacy systems with stateful tests or third-party libraries that are hard to reset.

Cons:

- Repeated JVM startups for every test class; can become noticeably slower.
- Higher CPU and memory churn, especially with large class counts.
- **Does not solve** shared external files, DBs, or ports outside the JVM.
- Does not isolate methods within the same class from one another.

### Basic selection table

| `forkCount` | `reuseForks` | Behavior | Speed / isolation |
| --- | --- | --- | --- |
| `0` | No fork to reuse | Runs inside the Maven JVM. | Minimal process startup, low process isolation. |
| `1` | `true` | One JVM reused across test classes in the module. | Usually balances speed and isolation. |
| `1` | `false` | New JVM per test class, sequentially. | Better class isolation, usually slowest. |
| `2` | `true` | Up to two JVMs, each running multiple classes. | Inter-fork parallelism; static state can persist per fork. |
| `2` | `false` | Up to two concurrent JVMs, each dedicated to one class. | Higher isolation and parallelism, high startup cost. |

**Surefire 3.5.4 defaults:** `forkCount=1` and `reuseForks=true`. Check your project's actual plugin version instead of relying indefinitely on defaults from another release.

## 5. What forking isolates and what it does not

Running two test classes in **two separate JVMs** isolates factors such as:

- `static` variables loaded inside each fork's JVM.
- System properties modified in one JVM via `System.setProperty`.
- JVM heap and process-scoped singletons.
- Classloaders and class initializers executing inside that JVM.
- GC, heap pressure, and process-level JVM settings.
- Process-local native state.

However, it **does not automatically isolate**:

- Database schemas and rows.
- Files on the filesystem accessed by multiple JVMs.
- Fixed TCP network ports.
- Redis, Kafka, HTTP services, or external queues.
- Environment variables copied from the parent and shared across forks.
- Shared directories, logs, report paths, or server-side singletons.
- Test methods **inside the same test class**.

Example of two classes sharing a database:

~~~text
AlphaTest (JVM #1) -> TRUNCATE TABLE accounts
BetaTest  (JVM #2) -> SELECT FROM accounts
~~~

Even in separate JVMs, tests can flake due to the shared DB. The fix is test data isolation, transaction rollback, unique schemas/databases, Testcontainers, or sandboxed services—not merely toggling `reuseForks`.

### Static variables and classloader scope

`static` fields belong to the **class loaded by a classloader**. In typical JUnit/Surefire runs, test classes in the same fork observe the same static state on a helper class. However, specialized runners/providers may use different classloader isolation. Therefore, when comparing static state across classes, **observe both PID and counters**, rather than assuming all classloaders behave identically.

**Do not expect "`static` fields always reset to 0 before each `@Test`."** JUnit Jupiter creates a new test instance per method by default, yet does not reset static fields on the class.

## 6. `argLine`, `systemPropertyVariables`, and test JVM config

### `argLine`

`argLine` passes **JVM options** to the forked test process. Example:

~~~xml
<configuration>
    <forkCount>1</forkCount>
    <reuseForks>true</reuseForks>
    <argLine>-Xmx256m -Ddemo.origin=argLine</argLine>
</configuration>
~~~

Inside a test:

~~~java
String origin = System.getProperty("demo.origin", "<none>");
~~~

When forked, the value will be `argLine`. With `forkCount=0`, `argLine` **does not restart the Maven JVM** to apply properties or heap limits, so do not expect that value to appear.

Common JVM flags:

| Option | Purpose | Notes |
| --- | --- | --- |
| `-Xmx256m` | Caps Java heap per fork. | Does not cap total RSS or native memory of the process. |
| `-Ddemo.mode=test` | Sets a JVM system property. | Avoid passing secrets this way. |
| `--add-opens=...` | Opens packages/modules for reflection when genuinely needed. | Follow library and JDK docs; do not open indiscriminately. |
| `-ea` | Enables Java assertions. | JUnit assertions work independently of Java's `assert` keyword. |

With `forkCount=4` and `-Xmx1g` per JVM, combined fork heaps can reach roughly 4 GiB **before counting the Maven JVM** and native memory. Do not size `-Xmx` based on a single fork's budget alone.

### `systemPropertyVariables`

When passing properties to the test process without arbitrary JVM flags, Surefire supports:

~~~xml
<configuration>
    <systemPropertyVariables>
        <demo.mode>unit</demo.mode>
        <feature.flag>true</feature.flag>
    </systemPropertyVariables>
</configuration>
~~~

In Java:

~~~java
String mode = System.getProperty("demo.mode");
~~~

XML properties can reference Maven expressions, though not every object type converts to strings as expected. For complex values, consult goal docs and verify the actual value at runtime.

**Do not confuse three layers:**

1. `-Dtest.forkCount=2` is a **Maven user property** if referenced by the POM to configure `forkCount`.
2. `<systemPropertyVariables>` passes **JVM system properties** into the test runtime.
3. `System.getProperty(...)` is the **Java API** reading properties inside the running test JVM.

Passing an option on the Maven CLI does not mean every goal uses it: it must be referenced or be a valid user property for the parameter/plugin.

### The `${surefire.forkNumber}` placeholder

Surefire supports the `${surefire.forkNumber}` placeholder to inject the fork number into parameters such as `argLine`, system properties, or environment variables in supported versions.

Example:

~~~xml
<argLine>-Xmx256m -Ddemo.forkNumber=${surefire.forkNumber}</argLine>
~~~

With `forkCount=2`, the value is typically substituted with fork identifiers such as `1` or `2`. **Do not treat `forkNumber` as an OS PID.** It is an index assigned by Surefire to partition resources; PIDs are assigned by the OS.

In a reactor using `mvn -T ...`, fork numbers can reflect concurrent module executions and may not simply range from 1 to `forkCount`. Do not hardcode ports or filenames assuming a fixed sequence when multiple modules run concurrently.

### Late property replacement with `@{argLine}`

When combining Surefire with a plugin that modifies the `argLine` property during the build — such as JaCoCo Maven Plugin `prepare-agent` — Surefire documents **late property replacement** via `@{argLine}`:

~~~xml
<argLine>@{argLine} -Xmx512m</argLine>
~~~

This evaluates `argLine` **at the time the Surefire goal runs**, rather than prematurely during Maven model interpolation. Use it only when your plugin configuration needs it; initialize an empty property or follow plugin docs to avoid passing an unexpanded placeholder to the Java launcher.

**Do not add this snippet to the runnable POM in this lesson**: the main example does not use JaCoCo and sets an explicit `argLine` to observe forking.

## 7. Complete Maven + JUnit 5 + Java 17 example

We will build a small Maven module containing:

- An application Java class to test calculation results.
- A test helper tracking a `static` counter and printing the PID.
- Two independent test classes, `AlphaTest` and `BetaTest`.
- Surefire Plugin 3.5.4 and JUnit Jupiter 5.11.4.
- Fork configuration driven by two Maven properties so modes can be switched **without editing the POM**.

### 7.1. Directory tree

~~~text
surefire-fork-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── demo/
    │           └── Calculator.java
    └── test/
        ├── java/
        │   └── demo/
        │       ├── StateProbe.java
        │       ├── AlphaTest.java
        │       └── BetaTest.java
        └── resources/
            └── junit-platform.properties
~~~

`junit-platform.properties` disables JUnit's thread parallelism so we can focus on Surefire JVM forking. Even so, **test class execution order must never be relied upon as an assumption**.

### 7.2. Complete POM

Create `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>surefire-fork-demo</artifactId>
    <version>1.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <test.forkCount>1</test.forkCount>
        <test.reuseForks>true</test.reuseForks>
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
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <forkCount>${test.forkCount}</forkCount>
                    <reuseForks>${test.reuseForks}</reuseForks>
                    <argLine>-Xmx256m -Ddemo.origin=argLine -Ddemo.forkNumber=${surefire.forkNumber}</argLine>
                    <systemPropertyVariables>
                        <demo.mode>unit</demo.mode>
                    </systemPropertyVariables>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Explanation:

- `<maven.compiler.release>17</maven.compiler.release>` instructs the Compiler Plugin to compile for Java 17.
- `junit-jupiter` with `scope=test` loads Jupiter API and engine onto the test classpath.
- Surefire 3.5.4 runs JUnit Jupiter tests via the JUnit Platform provider.
- `<forkCount>${test.forkCount}</forkCount>` and `<reuseForks>${test.reuseForks}</reuseForks>` read Maven properties so CLI flags can override them in the sample POM.
- `argLine` caps heap per fork and sets system properties to observe forking.
- `systemPropertyVariables` passes `demo.mode=unit` into the test context.
- `failIfNoTests=true` fails the build if Surefire finds no tests. Goal defaults elsewhere may differ.

**Note:** `test.forkCount` and `test.reuseForks` are **custom Maven properties in the sample POM**, not fixed Surefire names. Surefire also has direct goal user properties `forkCount` and `reuseForks`; using custom properties demonstrates how POMs forward values cleanly.

### 7.3. Java class under test

Create `src/main/java/demo/Calculator.java`:

~~~java
package demo;

public final class Calculator {
    private Calculator() {
    }

    public static int add(int left, int right) {
        return left + right;
    }

    public static void main(String[] args) {
        System.out.println("2 + 4 = " + add(2, 4));
    }
}
~~~

This is valid Java 17 using no external libraries.

After building, you can run:

~~~bash
java -cp target/classes demo.Calculator
~~~

**Exact stdout:**

~~~text
2 + 4 = 6
~~~

### 7.4. Helper observing process and static state

Create `src/test/java/demo/StateProbe.java`:

~~~java
package demo;

import java.util.concurrent.atomic.AtomicInteger;

final class StateProbe {
    private static final AtomicInteger EVENTS = new AtomicInteger();

    private StateProbe() {
    }

    static void report(String label) {
        int count = EVENTS.incrementAndGet();
        long pid = ProcessHandle.current().pid();
        String forkNumber =
                System.getProperty("demo.forkNumber", "<none>");
        String origin =
                System.getProperty("demo.origin", "<none>");
        String mode =
                System.getProperty("demo.mode", "<none>");

        System.out.printf(
                "%s pid=%d event=%d fork=%s origin=%s mode=%s%n",
                label, pid, count, forkNumber, origin, mode);
    }
}
~~~

`ProcessHandle.current().pid()` works from Java 9+, so it is valid on Java 17. `AtomicInteger` makes counter increments safe if thread parallelism is later enabled; however, it **does not make external state thread-safe**.

`EVENTS` is a static field belonging to the JVM/classloader that loaded `StateProbe`. When another test class runs in the same JVM and classloader, the counter keeps incrementing; in a new JVM, it starts fresh from zero.

The program **places no assertions on exact PIDs, event counts, or fork numbers**. Those values depend on the environment and test scheduling; hardcoding assertions on them would create flaky tests.

### 7.5. First test class

Create `src/test/java/demo/AlphaTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AlphaTest {
    @Test
    void additionWorks() {
        StateProbe.report("AlphaTest.additionWorks");
        assertEquals(6, Calculator.add(2, 4));
        assertTrue(ProcessHandle.current().pid() > 0);
    }

    @Test
    void additionWithZeroWorks() {
        StateProbe.report("AlphaTest.additionWithZeroWorks");
        assertEquals(9, Calculator.add(9, 0));
    }
}
~~~

Assertions verify **actual application behavior**, independent of run order or helper counters.

### 7.6. Second test class

Create `src/test/java/demo/BetaTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BetaTest {
    @Test
    void negativeNumbersWork() {
        StateProbe.report("BetaTest.negativeNumbersWork");
        assertEquals(-4, Calculator.add(-2, -2));
        assertTrue(ProcessHandle.current().pid() > 0);
    }

    @Test
    void orderDoesNotChangeTheSum() {
        StateProbe.report("BetaTest.orderDoesNotChangeTheSum");
        assertEquals(Calculator.add(4, 2), Calculator.add(2, 4));
    }
}
~~~

Both classes end with `Test`, matching Surefire's standard discovery conventions. Total: **4 test methods**.

### 7.7. Disabling JUnit thread parallelism for this demo

Create `src/test/resources/junit-platform.properties`:

~~~properties
junit.jupiter.execution.parallel.enabled=false
~~~

This configures **JUnit Jupiter**, not Surefire's `forkCount`. Disabling JUnit-level parallelism keeps focus on JVM forks. **Do not infer** that disabling internal thread parallelism prevents `forkCount=2` from spawning two JVMs for different test classes.

### 7.8. Build and default run

In the directory containing `pom.xml`:

~~~bash
mvn --version
java -version
mvn clean test
~~~

With compatible JDK, Maven, and repositories, Surefire runs all 4 test methods without errors. Representative plugin summary:

~~~text
Tests run: 4, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
~~~

This is a **summary**, not fixed complete stdout, as logs include class names, timings, PIDs, test order, and paths.

After that command:

~~~bash
java -cp target/classes demo.Calculator
~~~

Exact stdout of the Java command:

~~~text
2 + 4 = 6
~~~

## 8. Experiment 1 — a single reused JVM

The default POM corresponds to:

~~~xml
<forkCount>1</forkCount>
<reuseForks>true</reuseForks>
~~~

You can also invoke it explicitly:

~~~bash
mvn -Dtest.forkCount=1 -Dtest.reuseForks=true clean test
~~~

For a single Maven module, Surefire normally uses one test JVM for both `AlphaTest` and `BetaTest`. `StateProbe.report` lines may look like:

~~~text
AlphaTest.additionWorks pid=4101 event=1 fork=1 origin=argLine mode=unit
BetaTest.negativeNumbersWork pid=4101 event=3 fork=1 origin=argLine mode=unit
~~~

**This illustrates the format**, not exact required stdout: PIDs and method/class ordering vary; event counts follow execution order. Key observations:

- **Same PID** across both test classes because the forked JVM was reused.
- `origin=argLine` confirms the forked JVM received properties from `argLine`.
- `fork=1` matches a single fork in a standard module.
- Static counter `EVENTS` increments across test methods and classes in the same classloader.

Even though JUnit normally instantiates a fresh test object per method, `static` fields persist until the classloader/JVM exits. **Test independence must come from test design**, not merely JUnit's per-method instantiation.

## 9. Experiment 2 — a new JVM per test class

Change settings via Maven user properties:

~~~bash
mvn -Dtest.forkCount=1 -Dtest.reuseForks=false clean test
~~~

With two test classes, Surefire spawns separate JVMs for `AlphaTest` and `BetaTest` per the no-reuse policy. Illustrative log output:

~~~text
AlphaTest.additionWorks pid=5101 event=1 fork=1 origin=argLine mode=unit
BetaTest.negativeNumbersWork pid=5102 event=1 fork=1 origin=argLine mode=unit
~~~

**Primary expectation:** the two classes show **different PIDs**. `event=1` illustrates the first event of each class in its fresh fork; since each class has two methods and method order is not fixed, do not hardcode assertions tying a specific method to `event=1`.

Key takeaways:

- `forkCount=1` caps concurrency at **one JVM at a time**.
- `reuseForks=false` still creates **multiple sequential JVMs**, one per class.
- Process startups scale with the number of test classes, which can noticeably increase build time.
- **Both test methods inside `AlphaTest` still share the same JVM.** If method 1 pollutes static state or system properties, method 2 can still be affected.

When diagnosing intermittent failures, running each class in a fresh JVM is a useful diagnostic probe, though it **does not fix the root cause** of shared state.

## 10. Experiment 3 — two JVMs running concurrently

Run:

~~~bash
mvn -Dtest.forkCount=2 -Dtest.reuseForks=true clean test
~~~

Surefire can launch up to two forked JVMs and distribute test classes across them.

You may observe:

~~~text
AlphaTest.additionWorks pid=6101 event=1 fork=1 origin=argLine mode=unit
BetaTest.negativeNumbersWork pid=6102 event=1 fork=2 origin=argLine mode=unit
~~~

This is strictly an **example**, with no guarantee which fork gets which class, whether two JVMs are always spawned in every run, or in what order logs print.

When using multiple forks:

- Each process has its own heap and static fields.
- They can run concurrently, so avoid colliding on files, ports, or DB state.
- Combined memory scales with the number of active JVMs.
- `${surefire.forkNumber}` helps create **per-fork directories, files, or DB schemas** where supported, though it does not replace test cleanup.

If many test classes only take milliseconds each, spawning and coordinating extra JVMs can cost more than concurrency saves. Always benchmark on real CI runners.

### Option `forkCount=1C`

You can test:

~~~bash
mvn -Dtest.forkCount=1C -Dtest.reuseForks=true test
~~~

`1C` scales with CPU cores, not "one JVM total." Core detection can be influenced by containers/JDKs. On laptops or memory-constrained CI runners, high values can cause memory pressure. Never choose a value from a single unrepresentative benchmark.

## 11. Experiment 4 — disabling forks to understand the difference

Run:

~~~bash
mvn -Dtest.forkCount=0 -Dtest.reuseForks=true clean test
~~~

With `forkCount=0`, tests do not run in a Surefire child JVM; they execute inside Maven's own JVM. Consequently:

- `ProcessHandle.current().pid()` matches Maven's process PID.
- Options `-Xmx256m`, `-Ddemo.origin=argLine`, and `-Ddemo.forkNumber=...` in `argLine` **do not take effect on the already-launched Maven JVM**.
- `StateProbe` still holds static state in the test context classloader, yet the process boundary with Maven disappears.
- Printing `origin` as `<none>` makes sense when no external property was set. If Maven itself was launched with a property of the same name, the value may differ; do not treat one log line as an absolute rule.

**Tests do not have to fail in this mode.** All four `Calculator` assertions remain true and pass; the goal is to observe the execution environment, not intentionally break the code.

### When should `forkCount=0` be avoided?

- When tests modify system properties or thread state that can corrupt Maven's JVM.
- When tests require Java agents or custom JVM flags via `argLine`.
- When the project needs dedicated heap limits for tests.
- When multi-module builds run in parallel with `-T`.
- When tests load native libraries, app servers, or instrumentation with lasting process-wide side effects.

Setting `forkCount=0` is not "always faster and better"; verify state hygiene, stability, and actual timing gains.

## 12. Per-class isolation does not mean per-method isolation

A common misconception:

> "I set `reuseForks=false`, so every `@Test` runs in a brand-new JVM."

This is **false**. That setting creates a fresh fork **per test class**. Methods inside one class still share:

- `static` fields on the class and helper classes.
- JVM system properties modified by an earlier method.
- Temp files and database records.
- Threads, caches, and singletons.
- Resources loaded by the class's classloader.

**Intentionally fragile** example:

~~~java
class BadTest {
    private static int counter;

    @Test
    void first() {
        counter++;
        assertEquals(1, counter);
    }

    @Test
    void second() {
        counter++;
        assertEquals(1, counter);
    }
}
~~~

This illustrates an **anti-pattern**, not a test file in the demo. Both methods increment the static counter and expect `1`; even with a dedicated fork for `BadTest`, both run in that same JVM, so one assertion fails depending on execution order.

A better approach uses scoped fixtures:

~~~java
class BetterTest {
    private int counter;

    @Test
    void first() {
        counter++;
        assertEquals(1, counter);
    }

    @Test
    void second() {
        counter++;
        assertEquals(1, counter);
    }
}
~~~

Under JUnit Jupiter's default **`PER_METHOD`** lifecycle, each method receives a new test instance, so instance fields reset to 0. If switched to `@TestInstance(PER_CLASS)`, instance sharing changes; always verify JUnit configuration too.

**Proper isolation:** pick the right fixture lifecycle, reset state, maintain test data independence, clean up in `@AfterEach`/`@AfterAll`, and avoid order dependence. Forking is an extra safeguard, not a substitute.

## 13. System properties, environment, and leakable state

### 13.1. System properties are shared within a JVM

~~~java
System.setProperty("app.mode", "test-A");
~~~

This mutates a JVM-wide property. If two test classes share a fork under `reuseForks=true`, the second class sees the value set by the first. If each class gets a fresh JVM, mutations in the old JVM do not carry over merely because both share the same POM.

A controlled reset pattern:

~~~java
String oldValue = System.getProperty("app.mode");
try {
    System.setProperty("app.mode", "test-A");
    // Invoke logic under test
} finally {
    if (oldValue == null) {
        System.clearProperty("app.mode");
    } else {
        System.setProperty("app.mode", oldValue);
    }
}
~~~

This is an **illustrative code snippet** to place inside a suitable test method/fixture. It prevents property leakage across sequential tests, though it **is not safe if parallel tests mutate the same key simultaneously**. When parallelism is enabled, stronger isolation or framework resource locks are needed.

### 13.2. Environment variables differ from system properties

- `System.getProperty("key")` reads a JVM system property.
- `System.getenv("KEY")` reads a process environment variable.
- `-Dkey=value` on the Java launcher sets a system property.
- Surefire `<environmentVariables>` configures the forked process's environment per plugin version support.

System properties are mutable via Java APIs; standard OS environment variables should not be treated as a map freely mutable from Java code within the same process.

Multiple forked JVMs **inherit the same initial environment**, so they will not automatically receive distinct credentials, ports, or schemas unless configured explicitly.

### 13.3. Never share ports or files across forks

Suppose tests start a server on port `8080`:

~~~text
fork #1 -> bind localhost:8080  (succeeds)
fork #2 -> bind localhost:8080  (BindException)
~~~

Setting `forkCount=2` does not eliminate this contention. Better strategies:

- Bind to an OS-assigned ephemeral port (`port 0`) when supported, then read the actual bound port.
- Allocate distinct port ranges per fork under controlled config.
- Use separate temp directories per test class/fork, such as JUnit `@TempDir`.
- Create unique schemas/databases or resource namespaces per fork.
- Use resource locks or serialization for tests that cannot run concurrently.
- Clean up inside `finally` blocks or appropriate hooks.

When using `${surefire.forkNumber}` to name outputs, remember other modules in a parallel reactor build can influence numbering. Do not treat fork numbers as globally unique IDs across builds.

## 14. Fork parallelism differs from JUnit parallelism and Maven `-T`

Three **layers of parallelism** are frequently confused:

| Layer | Controlled by | Where does concurrency happen? |
| --- | --- | --- |
| **Maven reactor** | Maven CLI `-T 2`, `-T 1C` | Independent modules/projects build concurrently. |
| **Surefire forks** | `forkCount` and `reuseForks` | Multiple test JVM processes within one or more modules. |
| **Test framework threads** | JUnit Jupiter/TestNG/JUnit 4 settings | Multiple test tasks/threads inside the same JVM. |

A single CI runner can build two modules with `mvn -T 2 test`, allow two forks per module, and spawn multiple threads inside each fork if JUnit parallelism is active. Total resource consumption can easily exceed estimates based on `forkCount` alone.

### JUnit Jupiter parallelism

The demo uses:

~~~properties
junit.jupiter.execution.parallel.enabled=false
~~~

to **disable** concurrency at the JUnit thread layer. Real projects have dedicated JUnit Jupiter concurrency and synchronization settings. Do not rely on Surefire `<parallel>methods</parallel>` alone assuming it governs every JUnit 5 test type the way it did in JUnit 4.

When JUnit parallelism is enabled:

- Methods/classes can execute concurrently inside one JVM.
- `static` state and system properties can be accessed from multiple threads.
- `reuseForks=false` does not fix race conditions between methods **in the same class**.
- You must ensure thread-safe fixtures, use JUnit resource locks, or disable parallelism for incompatible test groups.

### Resource estimation example

Suppose:

~~~text
Maven -T 2: up to 2 concurrent modules
Each module forkCount=2: up to 2 JVMs/module
Each fork -Xmx256m
~~~

Under full load, the host can have **roughly 4 concurrent test forks** alongside other JVMs/processes. Combined heap caps reach ~1 GiB, while real RSS is higher due to metaspace, thread stacks, code cache, and native allocations. This calculation illustrates an **upper bound**, not a guarantee of exact JVM count or memory usage at every moment.

**Operational takeaway:** tuning concurrency at one layer amplifies load at other layers. Measure PIDs, RAM, CPU, duration, and flake rates on your actual CI runners.

## 15. Choosing a configuration for your testing goals

### Case A — pure unit tests with no external resources

Sensible starting point:

~~~xml
<forkCount>1</forkCount>
<reuseForks>true</reuseForks>
~~~

This typically balances performance and JVM boundaries. If the suite already runs quickly, adding forks may not speed it up.

### Case B — legacy tests leaking static state across classes

To isolate the cause:

~~~xml
<forkCount>1</forkCount>
<reuseForks>false</reuseForks>
~~~

If failures disappear, that strongly suggests **shared state across classes or lifecycle issues**. Do not assume every flake is static state, and do not stop at toggling a setting if you can fix the fixture cleanup.

### Case C — many independent test classes and ample CI RAM

Benchmark:

~~~xml
<forkCount>2</forkCount>
<reuseForks>true</reuseForks>
~~~

Measure whether runtime actually improves. If tests touch a shared DB or port, isolate external resources before enabling multiple forks.

### Case D — every test class requires a clean JVM

~~~xml
<forkCount>2</forkCount>
<reuseForks>false</reuseForks>
~~~

Up to two concurrent JVMs, each class running in a fresh process. Useful for heavy bootstraps or stubborn native state, though **very slow** if every class starts a full JVM/framework.

### Case E — memory-constrained environments

Lower `forkCount`, size `-Xmx` to real demand, and avoid stacking multiple concurrency layers. Setting `forkCount=0` just to save memory **is not automatically safe**, especially if tests rely on agents or custom system properties.

## 16. When to run tests in Surefire vs. Failsafe?

Surefire typically runs **unit tests** in the `test` lifecycle phase. Maven Failsafe Plugin handles **integration tests**, with `integration-test` and `verify` goals in an appropriate lifecycle.

| Component | Typical use | Report/output |
| --- | --- | --- |
| Maven Surefire Plugin | Unit tests, goal `surefire:test`, phase `test`. | `target/surefire-reports`. |
| Maven Failsafe Plugin | Integration tests, goals `failsafe:integration-test` and `failsafe:verify`. | `target/failsafe-reports`. |

Failsafe also supports forking and test process parameters, yet **do not assume Surefire's POM configuration carries over automatically to Failsafe**. If integration tests need dedicated databases, containers, or networks, configure Failsafe, fixture setup/teardown, and test lifecycles explicitly.

**Do not treat `mvn integration-test` alone as a complete integration test workflow** when Failsafe is bound to evaluate results in `verify`. Run `mvn verify` so Failsafe handles reports and lifecycle cleanup properly.

## 17. Troubleshooting common issues

| Symptom | Possible cause | Where to investigate |
| --- | --- | --- |
| Unit tests fail intermittently in full suite runs. | Shared static state, system properties, files/DB, or test order. | Run class standalone, check PID/state, inspect cleanup and parallelism. |
| Tests pass with `reuseForks=false` yet fail with `true`. | State leaks across test classes in a reused fork. | Look for `static`, singletons, threads, property mutations, order dependencies. |
| Two test methods in the same class still interfere. | `reuseForks=false` isolates **classes**, not individual methods. | Use per-method fixtures and reset state. |
| `forkCount=2` yet only one PID appears. | Insufficient workload, config not applied, or incomplete log inspection. | Check effective POM, Surefire goal, class count, and reports. |
| `forkCount=0` does not show `-Ddemo.origin=argLine`. | `argLine` only applies to forked JVMs. | Check Maven JVM options separately if needed. |
| Literal `@{argLine}` fails the launcher. | Late replacement property not initialized or processed by plugin. | Verify plugin execution and initialize property per docs. |
| Test fork hits `OutOfMemoryError`. | Heap too small, too many forks, or memory leak. | Check `-Xmx` per fork, concurrent JVM count, and off-heap memory. |
| Fork terminates abnormally. | Test called `System.exit`, native crash, OOM kill, or runtime fault. | Inspect Surefire dump files, crash logs, OS/container events. |
| "The forked VM terminated without properly saying goodbye". | Forked process died or lost communication with Surefire. | Check dumps/reports, exit code, process limits, agent/VM flags. |
| Fork hangs after tests finish. | Non-daemon threads, shutdown hooks, deadlock, native lib, or comm error. | Add intentional timeouts, capture thread dumps, clean up resources. |
| CI gets slower when raising `forkCount`. | Startup overhead, CPU/RAM starvation, DB/network contention. | Benchmark duration/CPU/RAM against fewer forks. |
| Fails only under `mvn -T`. | Modules collide on files/ports/DB, or forkless shared JVM state. | Inspect reactor parallelism and namespace resources per module/fork. |
| JUnit tests are not discovered. | Missing engine, class name mismatch, wrong test classpath/provider. | Check Surefire version, `*Test`, Jupiter engine, and reports. |
| `-Dtest=AlphaTest` passes while full suite fails. | Test classes interact or cleanup is incomplete. | Inspect fork PIDs and isolate resources; remove order dependencies. |
| Test sees unexpected property value. | Collision across `argLine`, `systemPropertyVariables`, CLI, or env. | Trace configuration sources using test logs/output. |

### Files to inspect

After running `mvn test`, inspect:

~~~text
target/surefire-reports/
    demo.AlphaTest.txt
    demo.BetaTest.txt
    TEST-demo.AlphaTest.xml
    TEST-demo.BetaTest.xml
    [.dump, .dumpstream files if an incident occurred]
~~~

This list **illustrates** standard report naming conventions. Project/plugin versions may capture stdout differently or emit extra files. When a fork crashes, `*.dump` and `*.dumpstream` help locate clues, though not every crash guarantees generating all of them.

Useful commands:

~~~bash
mvn -Dtest=AlphaTest test
mvn -Dtest=BetaTest test
mvn -e test
mvn -X test
~~~

`-e` prints stack traces; `-X` enables debug logs. **Never share raw debug logs if they contain credentials, internal repository URLs, or sensitive data.**

### When a fork hangs

Surefire provides parameters to monitor forked processes and timeouts depending on version, such as `forkedProcessTimeoutInSeconds`. Do not set overly tight timeouts and blame "abnormally slow" tests right away: CI can experience cold starts, dependency downloads, CPU throttling, and GC pauses. Start by inspecting thread dumps, logs, and actual durations.

If tests spawn threads or executors, close resources with `try-with-resources` where supported, or call `shutdown()/awaitTermination()` during fixture cleanup, handling timeouts and interruptions cleanly. Killing the JVM only limits blast radius; it is not proper test design.

## 18. Key misconceptions

### "Every test method gets forked into a new JVM"

False. `reuseForks=false` creates a fresh JVM **per test class**, not per method. This reduces state leaks between classes, while methods in the same class still share static and system state.

### "`forkCount=2` means there are always exactly two JVMs"

False. It is a **maximum concurrency cap**. Actual process counts depend on test class counts, scheduling, reactor activity, and observation timing.

### "`reuseForks=true` means all tests share one JVM"

Only true when a module uses a **single fork**. With `forkCount>1`, test classes are split across multiple JVMs, and only classes scheduled on the same fork share process-local state.

### "Passing `-Dfoo=bar` on Maven CLI is always identical to `-Dfoo=bar` on the test JVM"

No. Maven user properties and forked test JVM system properties live at different layers. Surefire provides forwarding/override rules, yet exact behavior depends on plugin settings, `argLine`, and `systemPropertyVariables`.

### "Disabling forking completely isolates tests from the build"

The opposite is true. `forkCount=0` runs tests inside Maven's JVM, removing a process isolation boundary. It may work for very lightweight projects, yet increases the risk of test/Maven runtime interference.

### "Multiple forks eliminate all race conditions"

False. Forks still share databases, networks, filesystems, and external services. Tests may still need resource locking or data isolation outside the JVM.

### "More forks always make builds faster"

False. JVM startup, classloading, Spring context/bootstrap, JIT, and GC all have overhead. With lightweight tests or resource-starved runners, extra forks can slow builds down or increase flakiness.

## 19. Checklist for selecting CI fork settings

Before raising concurrency or changing reuse settings:

- [ ] Confirm Maven/Surefire/JDK versions and the right module/POM.
- [ ] Know the test framework(s): JUnit Jupiter, JUnit 4, TestNG, or a mix.
- [ ] Size `forkCount` to the runner's actual cores, RAM, and quota.
- [ ] Choose `reuseForks` for **test-class** isolation, without confusing it for per-method isolation.
- [ ] Ensure `argLine` and `systemPropertyVariables` do not conflict with each other or JaCoCo/agents.
- [ ] Keep tests order-independent; reset or remove static state wherever possible.
- [ ] Prevent accidental sharing of files, ports, or DB schemas across forks or modules.
- [ ] Configure reasonable timeouts and cleanup for threads, sockets, containers, and databases.
- [ ] Benchmark against a `forkCount=1,reuseForks=true` baseline.
- [ ] Run clean test suites repeatedly in a CI-like environment to measure flake rates.
- [ ] Check Surefire reports and fork/process errors to separate test assertions from JVM failures.
- [ ] If using Maven reactor `-T`, recalculate total system concurrency.
- [ ] Never print secrets into test output, system properties, or debug logs.

**Fix test independence first before paying for heavier isolation.** `reuseForks=false` is a useful diagnostic tool or temporary operational workaround, while fixing root causes generally makes suites both faster and more reliable.

## 20. Hands-on exercises

### Exercise A — Predicting PIDs and static state

Given `AlphaTest` and `BetaTest`:

1. `forkCount=1, reuseForks=true`: how many concurrent forked JVMs exist? Do the classes usually share a PID or differ?
2. `forkCount=1, reuseForks=false`: under standard behavior, can both classes share a PID? Why does JVM startup overhead rise?
3. `forkCount=2, reuseForks=true`: if the two classes run in two separate forks, do they share `StateProbe.EVENTS`?
4. `forkCount=0`: why doesn't Surefire's `argLine` apply `-Xmx256m` to the Maven JVM?
5. `reuseForks=false`: do two methods inside `AlphaTest` run in separate JVMs?

**Answers:** (1) at most one forked JVM, typically the same PID; (2) each class gets a new JVM so PIDs differ; (3) no, because they are separate processes; (4) the Maven JVM is already running and not launched by Surefire's `argLine`; (5) no, isolation is per class.

### Exercise B — Running the Java 17 project

1. Create `pom.xml`, the four Java files, and test resources from Section 7.
2. Run `mvn clean test`; confirm 4 tests PASS.
3. Run `java -cp target/classes demo.Calculator`; confirm `2 + 4 = 6`.
4. Run `mvn -Dtest.forkCount=1 -Dtest.reuseForks=true clean test`; record PIDs and counts across classes.
5. Run `mvn -Dtest.forkCount=1 -Dtest.reuseForks=false clean test`; verify different PIDs across classes.
6. Run `mvn -Dtest.forkCount=2 -Dtest.reuseForks=true clean test`; note which forks are actually created without assuming always two.
7. Run `mvn -Dtest.forkCount=0 -Dtest.reuseForks=true clean test`; observe `origin` and `fork`.
8. Read `target/surefire-reports` for summaries rather than inferring from console output order.
9. Explain why `-Dtest.forkCount` works without editing the POM.
10. Give an example of a database/file conflict that can still happen even when each class runs in a separate JVM.

### Exercise C — Fixing a stateful test

Two test methods mutate a `static` `counter` and each expects `counter` to start at 0:

1. Explain why `reuseForks=false` does not help when both methods are in the same class.
2. Convert `counter` to an instance field using JUnit Jupiter `PER_METHOD` or reset it in `@BeforeEach` if appropriate.
3. Run the suite multiple times with `forkCount=1` and `2` to confirm test independence.
4. If tests use temporary files, switch to JUnit `@TempDir` instead of a shared fixed path.
5. If tests bind ports, propose dynamic port allocation instead of hardcoding.
6. Enable JUnit method-level parallelism only once fixtures are thread-safe.

### Self-assessment questions

- How do a forked JVM and a thread inside the same JVM differ?
- Does `forkCount=0` isolate tests from the Maven JVM?
- Does `reuseForks=false` create a new process per class or per method?
- Does `forkCount=2` force Maven to always launch two processes?
- Why can static state leak when `reuseForks=true`?
- Does `@TestInstance(PER_METHOD)` automatically reset `static` state?
- Does `argLine` take effect when forking is disabled?
- Is `${surefire.forkNumber}` an OS PID?
- Why can `-T 2` multiply Surefire concurrency in a reactor build?
- If tests mutate files or databases, is adding more forks enough to isolate them?
- Why doesn't a single passing test run guarantee stability in CI?

## 21. Conclusion

**Surefire forking controls process boundaries for test execution.**

- `forkCount` sets the **maximum number of concurrent forked JVMs**.
- `reuseForks=true` reuses JVMs across test classes to save startup overhead.
- `reuseForks=false` launches a fresh JVM **per test class** for stronger isolation.
- `forkCount=0` disables forking, running tests inside the Maven JVM.
- `argLine` passes JVM options to **forked processes** and cannot retroactively alter the Maven JVM.
- `systemPropertyVariables` supplies properties to the test context.
- Forks isolate heaps, static fields, and system properties per process, yet **do not isolate databases, files, or ports**.

With Maven + JUnit 5, design independent tests first, then benchmark fork settings on real runners. When investigating flakiness, track PIDs, fork numbers, static state, JUnit parallelism, and resources outside the JVM. **A fast configuration that causes race conditions is not a good configuration.**

## Official references

- Maven Surefire Plugin — Fork Options and Parallel Test Execution: https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-surefire-plugin/examples/fork-options-and-parallel-execution.html
- Maven Surefire Plugin 3.5.4 — `surefire:test` parameters: https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-surefire-plugin/test-mojo.html
- Maven Surefire Plugin — Using JUnit 5 Platform: https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-surefire-plugin/examples/junit-platform.html
- Maven Surefire Plugin — Frequently Asked Questions: https://maven.apache.org/surefire/maven-surefire-plugin/faq.html
- Maven Surefire Plugin — Class Loading and Forking: https://maven.apache.org/surefire/maven-surefire-plugin/examples/class-loading.html
- Maven Failsafe Plugin — Introduction: https://maven.apache.org/surefire/maven-failsafe-plugin/
- JUnit 5 User Guide — Parallel Execution: https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution
