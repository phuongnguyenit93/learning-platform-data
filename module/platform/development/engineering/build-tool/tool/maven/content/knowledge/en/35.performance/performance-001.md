# Timing Each Module and Step Before Optimizing Maven

## 1. Why Measure Before Optimizing?

A Maven project can take a long time because of dependency downloads, JVM startup, compilation, annotation processing, test execution, database/container integration tests, quality gates, or JAR/WAR packaging. Seeing the line `Total time: 2 min` does not tell you which step caused the slowdown. If you immediately turn on `-T 1C`, increase heap size, or skip tests, you may make the build less stable while achieving very little improvement.

**Build profiling** is measuring time at the appropriate levels, finding bottlenecks with data, and testing changes under comparable conditions. Three fundamental questions:

1. **How long does the entire Maven command take?** Wall-clock elapsed time from invocation until returning the exit status.
2. **Which module is slow?** The Maven Reactor Summary provides per-project durations in a multi-module build.
3. **Which step within that module is slow?** Measure each plugin goal execution (mojo), such as `compiler:compile`, `surefire:test`, `shade:shade`, or `jar:jar`.

This guide covers **Maven Reactor Summary**, **Maven Profiler core extension 3.3**, repeatable cold/warm/incremental measurement techniques, critical path analysis, and verifying before/after optimization gains. It includes a complete **Java 17 multi-module project** with three POMs, runnable code, three JUnit 5 tests, and exact output.

**Core message:** do not optimize by gut feeling; identify the module, goal, cost type, cache condition, and actual improvement.

## 2. Measurement Levels to Distinguish

| Level | Data | Tool | What Remains Unknown |
| --- | --- | --- | --- |
| Whole invocation | Wall time, exit code | Shell `time`, PowerShell Stopwatch, Maven Total time | Which module/goal took the time |
| Module | Duration per Maven project | Reactor Summary | Which goal inside the module is slow |
| Plugin goal (mojo) | Duration per execution | Maven Profiler extension | Detailed CPU vs. I/O/network/fork breakdown |
| Tests | Per test suite, test count | Surefire/Failsafe reports | Plugin startup and test discovery overhead |
| Process/JVM | CPU, GC, allocation, threads | JFR, OS metrics, JVM profiler | Overlapping module durations |
| CI job | Checkout, cache, setup, Maven, upload | CI platform timers | Maven plugin bottleneck unless measured separately |

**Wall time** is the time the user waits. **CPU time** is the CPU time consumed; it can be lower than wall time when waiting on the network, or higher than wall time if multiple cores are used. **Mojo duration** is how long a plugin goal is active; it may include waiting for a forked/test process and is not automatically CPU time.

### Phases vs. Goals

In Maven, `validate`, `compile`, `test`, `package`, and `verify` are **lifecycle phases**. `maven-compiler-plugin:compile` and `maven-surefire-plugin:test` are **plugin goals**. One phase can run multiple goals, and invoking a later phase also executes the preceding phases.

For example, `mvn verify` can go through resources, compile, test-compile, test, package, and quality checks before finishing. Do not call `surefire:test` "the entire test phase time" when setup/forking or other plugin executions are also involved.

### Reactor Summary vs. Total Wall Time

In a sequential reactor (without `-T`), Maven displays per-project durations and total build time, though the sum of project durations may be less than wall time due to startup, model building, dependency resolution, and overhead.

In a parallel reactor (`-T 1C`), independent modules run **overlapping in time**. The sum of module durations can be **greater than wall time**. In that case, analyze the **critical path** rather than adding module times as if they were sequential.

## 3. Starting with the Reactor Summary

A Maven multi-module build may end with an **illustrative** log like this:

```text
[INFO] Reactor Summary for Performance Lab 1.0.0:
[INFO]
[INFO] Performance Lab ................................. SUCCESS [  0.310 s]
[INFO] Performance Core ................................ SUCCESS [ 10.900 s]
[INFO] Performance CLI ................................. SUCCESS [  2.520 s]
[INFO] ------------------------------------------------------------------------
[INFO] BUILD SUCCESS
[INFO] ------------------------------------------------------------------------
[INFO] Total time:  14.770 s
```

**This is sample data only**, not a measurement taken on a specific machine. What can be inferred:
- The `Performance Core` module has the highest duration in this run.
- You need to inspect Core to see whether `compiler:compile`, `surefire:test`, test fixtures, or processors account for most of it.
- There is not yet enough evidence to increase parallel threads or skip tests.

**Reactor Summary provides module-level timing and does not automatically provide a detailed breakdown of each mojo duration.** When logs are shortened by `-q` or CI only displays the tail, keep the full INFO log for the profiling run.

## 4. Distinguishing Cold, Warm Clean, and Incremental Builds

| Measurement Mode | Description | Question Answered |
| --- | --- | --- |
| Cold repository | Maven local repo is nearly empty; plugins/dependencies must be downloaded | Download, repository/mirror, and network time |
| Warm clean | Repo already has dependencies; each run executes `clean verify` | How long a full clean compile/test/package takes |
| Warm incremental | Keep `target`, run `verify` again | Whether a no-change/incremental build is fast |
| Single-file change | Edit one Java source and build | Which modules/goals a small edit triggers |
| CI cache hit vs. miss | Keep source and runner class fixed, vary cache state | What the cache actually saves in practice |
| Multi-threaded | Compare the same warm clean with `-T 1` and `-T 1C` | Whether parallel scheduling reduces wall time |

**Cold and warm are different workloads.** A first run taking 2 minutes to download dependencies does not mean the Compiler Plugin is 2 minutes slow. For benchmarks, record the cache mode and never mix different modes in the same median.

### Why Is the First Run Often Slow?

- Maven JVM/bootstrap has fixed startup cost.
- Maven plugins and transitive dependencies may not be downloaded yet.
- OS page cache and filesystem caches are still cold.
- JVM forking for tests, JIT/classloading, and container/test fixture initialization.
- CI runners may suffer contention from other jobs.

**One measurement run is not enough.** In practice, perform one warm-up run followed by at least **five runs** for the same scenario, and use median/range to avoid trusting a single outlier.

## 5. Measuring Wall Time with Commands Outside Maven

### 5.1. Linux with GNU time

In the practice project:

```bash
mkdir -p perf-results

/usr/bin/time -p -o perf-results/clean-01.time \
  mvn -B -ntp clean verify > perf-results/clean-01.log 2>&1
```

The time file may look like:

```text
real 15.42
user 13.08
sys 1.42
```

These numbers are **illustrative examples**. `real` measures elapsed wall seconds; `user` and `sys` measure CPU time as reported by GNU time. With parallel/forked processes, CPU times do not necessarily add up to `real`.

Notes:
- `-B`: batch mode, suitable for CI.
- `-ntp`: disables transfer progress output, **does not disable downloads**.
- `clean verify`: measures a full clean build, not an incremental one.
- `-p -o` uses GNU `/usr/bin/time` syntax; on macOS/BSD you can use `time mvn ...` with appropriate redirection.
- Preserve exit codes and logs: failed build runs must not be used as a successful baseline.

### 5.2. Windows PowerShell 5.1+

```powershell
New-Item -ItemType Directory -Force -Path "perf-results" | Out-Null

$watch = [System.Diagnostics.Stopwatch]::StartNew()
& mvn -B -ntp clean verify *> "perf-results/clean-01.log"
$exitCode = $LASTEXITCODE
$watch.Stop()

"WallSeconds={0:N3}; ExitCode={1}" -f $watch.Elapsed.TotalSeconds, $exitCode

if ($exitCode -ne 0) {
    throw "Maven failed with exit code $exitCode"
}
```

`Stopwatch` measures a complete invocation. Keep log redirection consistent across runs: huge logs can add I/O overhead. Do not blindly call `Measure-Command` and forget to check Maven's exit status.

### 5.3. Why Not Rely Solely on Maven's `Total time`?

Maven's Total time line is convenient, but a shell stopwatch also captures process startup cost and lets you compare different CI stages. The two numbers may differ slightly due to start/end measurement points. Choose **one consistent definition** for your baseline dashboard.

## 6. Measuring Each Plugin Goal with Maven Profiler 3.3

Apache Maven lists Jean-Christophe Gay's **Maven profiler** in [Available Extensions](https://maven.apache.org/extensions/index.html). The upstream project [jcgay/maven-profiler](https://github.com/jcgay/maven-profiler) describes an extension that uses Maven events to record per-mojo timings and generate **HTML, JSON, or CONSOLE** reports.

### 6.1. Installing the Core Extension in the Right Location

At the root of the multi-module project, create **`.mvn/extensions.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<extensions>
    <extension>
        <groupId>fr.jcgay.maven</groupId>
        <artifactId>maven-profiler</artifactId>
        <version>3.3</version>
    </extension>
</extensions>
```

This is a **Maven core extension** loaded before the project build, **not a Maven build plugin** placed under `<build><plugins>`. Maven must be able to resolve this artifact from a repository.

Benefits:
- Measures the duration of every plugin goal in every Maven project.
- Produces both human-readable and machine-readable reports.
- According to the upstream README, supports Maven 3.3+ and multi-threaded builds (`-T`); verify actual compatibility if using Maven 4 or newer JDKs/plugins.

Costs:
- The extension is loaded by Maven even when profiling is not enabled.
- The first run may download the extension and alter a cold build.
- Instrumentation/report output can add overhead, especially with heavy console/log printing.
- Use **profiling to locate bottlenecks**, then take final wall-time measurements under the condition you want to optimize (with or without the extension, as long as it is consistent).

### 6.2. Enabling the Report

```bash
mvn -B -ntp -Dprofile clean verify
```

`-Dprofile` is a **Maven user property** read by the extension to activate profiling. It is **not the same as** `-Pprofile`, which activates a build profile.

Upstream Maven Profiler defaults to generating an HTML report in the `.profiler` directory under the project. To generate JSON and a console table:

```bash
mvn -B -ntp -Dprofile -DprofileFormat=JSON,CONSOLE clean verify
```

Options from the upstream README:

| Option | Meaning |
| --- | --- |
| `-Dprofile` | Enable the profiler |
| `-DprofileFormat=HTML` | HTML report (default) |
| `-DprofileFormat=JSON` | JSON report |
| `-DprofileFormat=CONSOLE` | Print timing table |
| `-DprofileFormat=JSON,HTML,CONSOLE` | Output multiple formats |
| `-DdisableTimeSorting` | Keep execution order instead of sorting by duration |
| `-DhideParameters=true` | Avoid including potentially sensitive Maven user parameters in the report |
| `-Dmaven-profiler-report-directory=...` | Change output directory |

For CI and shareable reports, prefer:

```bash
mvn -B -ntp -Dprofile -DprofileFormat=JSON,CONSOLE -DhideParameters=true clean verify
```

**Still inspect logs/reports before sharing.** Maven user properties can contain internal tokens/URLs; `hideParameters` reduces one leak vector but does not guarantee logs contain no other secrets.

### 6.3. Sample Profiler JSON (Hypothetical Data)

```json
{
  "name": "maven-profiler",
  "goals": "clean verify",
  "time": "14800 ms",
  "projects": [
    {
      "project": "perf-core",
      "time": "10900 ms",
      "mojos": [
        {
          "mojo": "org.apache.maven.plugins:maven-surefire-plugin:3.5.4:test {execution: default-test}",
          "time": "6900 ms"
        },
        {
          "mojo": "org.apache.maven.plugins:maven-compiler-plugin:3.14.1:compile {execution: default-compile}",
          "time": "1900 ms"
        }
      ]
    }
  ]
}
```

This is a **shortened sample JSON report**, not a real measurement from the example. Actual reports may contain multiple projects, mojos, timestamps, and parameters.

Reading it accurately:
- Core takes roughly 10.9 s **in the example**.
- `surefire:test` takes 6.9 s, so prioritize investigating test/fork/fixture costs.
- `compiler:compile` takes 1.9 s and is not the number-one bottleneck.
- Goal time includes waiting when a goal spawns an external process; it is not automatically CPU time.
- JSON `time` is often a string with units, not always a raw nanosecond number.

### 6.4. Reading JSON in PowerShell

Once a JSON report has been generated in `.profiler`:

```powershell
$file = Get-ChildItem ".profiler" -Filter "*.json" |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1

if ($null -eq $file) {
    throw "Profiler JSON report not found"
}

$report = Get-Content -LiteralPath $file.FullName -Raw |
    ConvertFrom-Json

foreach ($p in $report.projects) {
    "{0}: {1}" -f $p.project, $p.time
    $p.mojos | Select-Object -First 5 -Property mojo, time |
        Format-Table -AutoSize
}
```

The script picks **the most recent JSON report**, prints module times, and shows the top five mojos of each module. When the report sorts by duration by default, these are usually the slowest mojos. If `disableTimeSorting` was enabled, sort by duration yourself after parsing the units.

### 6.5. When Do You Need a Timeline/Trace Instead of a Table?

In parallel Maven builds (`-T`), two modules can overlap and sometimes wait on dependency outputs. A table of goal durations does not automatically show the **critical path**.

The Apache Maven extensions page also lists **maven-timeline**, **Takari Profiler**, **OpenTelemetry Maven Extension**, and **JFR Maven Extension**. They provide different timeline/trace/profiling capabilities:
- Table-based profiler: ranks goal bottlenecks.
- Timeline/tracing: reveals parallel overlap, idle gaps, and critical path.
- JFR/OS tools: distinguish CPU, GC, memory, and disk/network waits.

**Do not install all of them at once when benchmarking.** Every instrumentation layer has overhead; pick the tool that matches the question you need to answer.

## 7. Runnable Java 17 Maven Reactor Example

The illustrative project consists of one **parent/aggregator** and two modules:
- `perf-parent` with `pom` packaging;
- `perf-core`, a library with class `Greeting` and 3 JUnit Jupiter tests;
- `perf-cli`, an application with `Main` depending on `perf-core`.

Structure:

```text
perf-lab/
├── pom.xml
├── .mvn/
│   └── extensions.xml
├── core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/com/example/perf/core/Greeting.java
│       └── test/java/com/example/perf/core/GreetingTest.java
└── cli/
    ├── pom.xml
    └── src/main/java/com/example/perf/cli/Main.java
```

**`.mvn/extensions.xml` is optional for profiling** and not required to build the Java sources. The three POMs and three Java source files below form a runnable set.

### 7.1. `perf-lab/pom.xml` — Complete Root POM

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example.perf</groupId>
    <artifactId>perf-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <name>Performance Lab</name>

    <modules>
        <module>core</module>
        <module>cli</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.jupiter.version>5.11.4</junit.jupiter.version>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit.jupiter</groupId>
                <artifactId>junit-jupiter</artifactId>
                <version>${junit.jupiter.version}</version>
                <scope>test</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>3.3.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.5.4</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-clean-plugin</artifactId>
                    <version>3.4.1</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
```

Key points:
1. Root is both an **aggregator** (`modules`) and a **parent** (children declare `<parent>`).
2. Java compiler release 17 and UTF-8 are inherited.
3. JUnit Jupiter 5.11.4 is in `dependencyManagement`; only modules that declare the JUnit dependency actually use it.
4. `pluginManagement` pins versions for the lifecycle plugins that will be used; it does not create custom goal executions on its own.
5. `perf-cli` depends on `perf-core`, so the reactor must process Core before CLI regardless of how `<modules>` is ordered.

### 7.2. `perf-lab/core/pom.xml` — Complete Core POM

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.perf</groupId>
        <artifactId>perf-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>perf-core</artifactId>
    <packaging>jar</packaging>
    <name>Performance Core</name>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
        </dependency>
    </dependencies>
</project>
```

Because the parent's `dependencyManagement` supplies the version and scope, JUnit is used only on Core's test classpath; other modules do not automatically receive the JUnit dependency.

### 7.3. `perf-lab/cli/pom.xml` — Complete CLI POM

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>com.example.perf</groupId>
        <artifactId>perf-parent</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>

    <artifactId>perf-cli</artifactId>
    <packaging>jar</packaging>
    <name>Performance CLI</name>

    <dependencies>
        <dependency>
            <groupId>com.example.perf</groupId>
            <artifactId>perf-core</artifactId>
            <version>${project.version}</version>
        </dependency>
    </dependencies>
</project>
```

The dependency on Core establishes the **Core -> CLI** relationship in build order. CLI does not use JUnit, so it does not declare a JUnit test dependency.

### 7.4. `core/src/main/java/com/example/perf/core/Greeting.java`

```java
package com.example.perf.core;

public final class Greeting {

    private Greeting() {
    }

    public static String message(String name) {
        if (name == null || name.isBlank()) {
            return "Hello, friend!";
        }
        return "Hello, " + name.strip() + "!";
    }
}
```

Standard Java 17. `isBlank` and `strip` have been available since Java 11. The class uses no network, database, clock, or random data.

### 7.5. `core/src/test/java/com/example/perf/core/GreetingTest.java`

```java
package com.example.perf.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingTest {

    @Test
    void stripsName() {
        assertEquals("Hello, Maven!", Greeting.message(" Maven "));
    }

    @Test
    void handlesWhitespace() {
        assertEquals("Hello, friend!", Greeting.message("   "));
    }

    @Test
    void handlesNull() {
        assertEquals("Hello, friend!", Greeting.message(null));
    }
}
```

These are **three JUnit 5 test methods**. Files with the `Test.java` suffix are discovered by Surefire per naming conventions. When configured and sourced properly, expect **3 tests, 0 failures, 0 errors**.

**Do not intentionally add `Thread.sleep` to slow down benchmarks.** Creating artificial bottlenecks only proves the timer works rather than reflecting real project optimization.

### 7.6. `cli/src/main/java/com/example/perf/cli/Main.java`

```java
package com.example.perf.cli;

import com.example.perf.core.Greeting;

public final class Main {

    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message(" Maven "));
        System.out.println(Greeting.message(" "));
    }
}
```

Run from the reactor root:

```bash
mvn -B -ntp clean verify
```

On Linux/macOS, pass the classes paths of both modules:

```bash
java -cp "cli/target/classes:core/target/classes" com.example.perf.cli.Main
```

On Windows, the classpath separator is `;`:

```powershell
java -cp "cli/target/classes;core/target/classes" com.example.perf.cli.Main
```

**Exact stdout of the Java application, excluding Maven logs:**

```text
Hello, Maven!
Hello, friend!
```

The binary JARs are normally located at `core/target/perf-core-1.0.0.jar` and `cli/target/perf-cli-1.0.0.jar`. The POM neither adds `Main-Class` to the manifest nor builds an uber-JAR, so **do not assume `java -jar` can be used** to run the example.

## 8. Benchmarking Procedure Before Optimizing

### 8.1. Record Measurement Conditions

Before running an A/B test:

```bash
mvn -version
java -version
git rev-parse HEAD
git status --short
```

Record the Maven distribution, JDK vendor/update, OS, CPU/RAM, repo mirror, local repository cache, active Maven profiles, flags, thread count, and number of tests actually executed.

If the project does not use Git, record the source revision from the version control system in use. **Do not change the source commit or test set at the same time as an optimization flag** and attribute the entire gain to the flag.

### 8.2. Warm-Up

```bash
mvn -B -ntp clean verify
```

Do not use the first run as the warm baseline if it just downloaded dependencies/plugins, a new extension, or container images. A warm-up separates out one-off costs that do not represent daily builds.

### 8.3. Warm Clean Baseline, Multiple Runs

Linux with GNU time:

```bash
mkdir -p perf-results

for run in 1 2 3 4 5; do
  /usr/bin/time -p -o "perf-results/clean-${run}.time" \
    mvn -B -ntp clean verify \
    > "perf-results/clean-${run}.log" 2>&1 || exit 1
done
```

Each run's `clean` deletes old outputs, forcing recompilation, retesting, and repackaging. Keep the Maven repository warm, source unchanged, and JDK/flags/mirror constant. If running on macOS with BSD time, use a timing mechanism supported by your shell instead of GNU `-o`.

### 8.4. Warm Incremental Baseline

Without deleting `target` after a successful build:

```bash
for run in 1 2 3 4 5; do
  /usr/bin/time -p -o "perf-results/incremental-${run}.time" \
    mvn -B -ntp verify \
    > "perf-results/incremental-${run}.log" 2>&1 || exit 1
done
```

**Do not assume a no-change `mvn verify` will take 0 seconds**: Surefire tests or packaging plugins may still run. Also do not compare an incremental result against a warm-clean result and call the difference a plugin optimization; the workloads are fundamentally different.

### 8.5. Cold-Cache Benchmark

If the question is "why is first-time CI slow?", you can measure a build using a **separate empty Maven local repo**:

```bash
mvn -B -ntp -Dmaven.repo.local=/tmp/perf-cold-m2 clean verify
```

However:
- The `/tmp/perf-cold-m2` path is only a Linux/macOS example and may hold data from a previous run; for a truly cold run, use a newly managed empty directory.
- Maven will need to download plugins/dependencies over the network; a network spike does not prove compiler code is slow.
- Do not delete your entire personal `~/.m2` or shared CI cache just to test.
- Do not mix cold results with warm-clean results in the same median.

## 9. After Reactor Summary: Finding Top Plugin Goals

With the profiler extension installed:

```bash
mvn -B -ntp -Dprofile -DprofileFormat=JSON,CONSOLE -DhideParameters=true clean verify
```

Practice steps:
1. Note the slowest module from the Reactor Summary.
2. In the profiler JSON, locate the corresponding project.
3. Inspect the top 3-5 mojo executions by duration.
4. Cross-check them against actual sources, tests, and packaging.
5. If needed, drill deeper using Surefire reports, JFR, or OS metrics.
6. Choose **one optimization hypothesis** to verify.

**Illustrative table for a larger project different from the Java 17 example in section 7:**

| Module | Duration | Slowest Goal | Goal Duration | Investigation Action |
| --- | ---: | --- | ---: | --- |
| `api` | 3.0 s | `compiler:compile` | 1.9 s | JDK/annotation processors |
| `service` | 19.0 s | `surefire:test` | 13.8 s | Slow tests, fork, network |
| `distribution` | 8.0 s | `shade:shade` | 5.1 s | Transformers, artifact count |
| Whole command | **32.7 s wall** | — | — | Startup/resolution/overhead |

These figures are completely hypothetical. Do not treat them as real measurements of the `perf-lab` application. In a parallel reactor, a timeline is needed to determine which goals lie on the critical path.

## 10. When Surefire Is Slow: Do Not Automatically Skip Tests

If `surefire:test` is the top goal:
- Read `target/surefire-reports` for that exact module to inspect test class durations.
- Compare test body duration against goal duration (fork startup, JVM classloading, test discovery, setup/teardown).
- Check external HTTP calls, DB containers, filesystem, and lock waits in fixtures.
- Review `forkCount`, `reuseForks`, and JUnit 5 concurrency when tests are truly thread-safe.
- Measure the same test suite in warm clean builds before and after any change.
- Never trade off test correctness or isolation for nicer numbers.

You can run Core's test class by itself:

```bash
mvn -B -ntp -pl :perf-core -Dtest=GreetingTest test
```

`-pl :perf-core` selects the Core module by artifactId; if a module has upstream dependencies in the reactor that have not been installed, consider `-am` to build required projects. In this example Core does not depend on another child module, so the command above works directly.

**Be careful using `-Dtest=GreetingTest` across the whole reactor**: modules without a matching class may cause Surefire to fail depending on configuration. Never treat a "No tests matching pattern" failure as a successful build benchmark duration.

### `-DskipTests` vs. `-Dmaven.test.skip=true`

- `-DskipTests` typically skips running tests while still compiling test code.
- `-Dmaven.test.skip=true` can skip both test compilation and test execution in plugins that support it.
- Both should only be used **to isolate relative costs with explicit notes**. They **do not preserve quality check coverage** and should not be treated as a default CI release optimization.

## 11. When Compile/Codegen Is Slow: Measure the Right Cost

If Core is slow in `compiler:compile`:
- Check JDK/compiler plugin versions and annotation processors;
- Inspect generated sources, file/class counts, and compiler warnings;
- Ensure the module does not place oversized generated resources into compile source roots;
- Check whether editing a single file triggers an abnormal recompile;
- If compilation forks an external tool, measure fork/startup time and JVM memory separately;
- Do not optimize by disabling type checking or reusing stale incorrect class files.

**`maven.compiler.release=17` only sets Java compatibility**; it is not a performance flag guaranteed to speed up compilation. Measure when changing compiler flags or JDKs, and verify output/test correctness.

## 12. When Packaging Is Slow: JAR/WAR/Shade/Assembly

A module may compile quickly while `shade:shade` or `assembly:single` takes many seconds due to:
- Reading and unpacking many dependency JARs;
- Merging service descriptors/resources;
- Manifest generation/relocation;
- ZIP compression and disk throughput;
- Large resources and duplicated archives.

Measure:
1. Module duration;
2. `jar:jar`/`shade:shade` or `assembly:single` duration;
3. Size, entry count, and disk I/O;
4. Before/after outputs if reducing input or artifact scope.

**Do not disable a packaging step required for release just to report a faster build.** If you change Shade transformers or excludes, verify the application still runs without losing resources or service provider files.

## 13. Parallel Reactor: Why `-T 1C` Is Not Always Faster

Maven can run modules in parallel when they are **eligible according to the dependency graph**:

```bash
mvn -B -ntp -T 1C clean verify
```

`-T 1C` picks a thread count based on available CPU cores; `-T 4` picks four threads. Not every module in a reactor can run concurrently.

In the example:
- `perf-cli` has a Maven dependency on `perf-core`;
- CLI must wait for the Core artifact according to reactor order;
- Increasing thread count cannot make these two modules completely independent.

In a reactor with many unrelated modules, parallelism can help more. However, if CPU, RAM, or disk is already saturated, adding threads can worsen total wall time or make tests flaky.

**A/B Test:**
- Baseline warm clean with `-T 1`, 5-10 runs.
- Candidate warm clean with `-T 1C`, 5-10 runs.
- Keep JDK, source, test scope, cache, and runner class identical.
- Compare median and p90 (if enough samples), CPU/memory, and failure rate.
- Use timeline/tracing to see critical path and overlap.

Never sum module durations in a parallel build to infer wall time. Overlapping durations do not represent the critical path.

## 14. CI Costs Do Not Necessarily Live Inside Maven

A CI job typically includes:
1. Source checkout;
2. JDK and Maven setup;
3. Dependency cache restore;
4. Running Maven;
5. Uploading test reports/artifacts;
6. Cleanup.

If the Maven process takes 25 seconds while the CI job takes 3 minutes because of setup, cache restore, and uploads, optimizing plugin goals can only reduce a **small fraction** of total pipeline time.

Record alongside each other:
- **Job elapsed time** from the CI platform;
- **Maven invocation wall time**;
- **Per-module reactor times**;
- **Per-goal profiler times**;
- **Cache hit/miss and download durations**;
- **Runner CPU/RAM/concurrency**.

If logs or profiler JSON contain secrets, redact them before uploading to artifact storage or sharing. Upstream profiler has `-DhideParameters=true` to reduce user-property exposure.

## 15. Comparing Before and After Optimization Metrics

### 15.1. Take the Median Before Computing Percentages

A **purely illustrative** dataset (in seconds):

```text
Run 1: 15.2
Run 2: 14.9
Run 3: 15.7
Run 4: 15.0
Run 5: 16.1
```

After sorting: `14.9, 15.0, 15.2, 15.7, 16.1`.

- **Median** = 15.2 s.
- Min = 14.9 s, Max = 16.1 s.
- **Range** = 1.2 s.
- With only 5 samples, do not make strong p90 claims; if percentiles are needed, measure more runs and state the calculation method.

Suppose after a change the median = 12.4 s:

```text
Time saved = 15.2 - 12.4 = 2.8 s
Relative time reduction = 2.8 / 15.2 * 100 = 18.42%
Speedup factor = 15.2 / 12.4 = 1.23x
```

**This is an example calculation, not a real benchmark.** Always record test flags and conditions before deciding to accept a change.

### 15.2. Concise Yet Evidence-Complete Report Template

| Field | Example Value to Fill |
| --- | --- |
| Source revision | Commit SHA |
| Maven/JDK | Full output of `mvn -version` |
| OS/runner | CPU, RAM, disk class, CI runner type |
| Cache mode | Cold / warm clean / incremental |
| Goals/profiles | `clean verify`, `-Prelease` if applicable |
| Threads | `-T 1` or `-T 1C` |
| Samples | 5-10+ runs with warm-up |
| Wall time | Median, min/max, p90 if sufficient data |
| Slowest module | Maven GAV/module and duration |
| Slowest goal | Plugin goal/execution and duration |
| Change | One independent change tested |
| Correctness | Build/tests/artifact checks |
| Result | Time saved, percentage, uncertainty/trade-offs |
| Decision | Keep, rollback, or gather more data |

**Do not headline a single "fastest" run while omitting median and variance.** A CI runner with shared CPU can produce large outliers.

## 16. Common Mistakes and How to Fix Them

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Looking only at `BUILD SUCCESS` | Bottlenecks stay hidden | Measure wall, module, and goal |
| Looking only at `Total time` | Cannot distinguish compiler/test/network | Reactor + profiler |
| Treating module duration as plugin duration | Wrong measurement granularity | Find mojos in the project report |
| Summing module times under `-T` | Sum exceeds wall time due to overlap | Inspect critical path |
| Comparing `clean verify` with `verify` | Different workloads | Separate warm clean vs. incremental |
| Comparing cold and warm without recording cache | Attributes network impact to code | Measure cache modes separately |
| Single run | Noise/outliers | Warm-up, measure multiple runs |
| Enabling `-X` during benchmarks | Huge logs/I/O overhead | Controlled INFO + profiler |
| Enabling `-q` and looking for Reactor Summary | Logs are hidden | Save INFO logs |
| Using `-Pprofile` for Maven Profiler | Mistakenly activates a POM profile | Use `-Dprofile` |
| Missing `.mvn/extensions.xml` | No per-goal profiler | Create the core extension file properly |
| Sharing profiler JSON containing secrets | Leaks parameters | `-DhideParameters=true`, review logs |
| Skipping tests to claim a 40% reduction | Alters quality verification | Report scope, do not compare across workloads |
| Using `-T 1C` on a sequential module graph | Minimal benefit | Inspect reactor dependencies |
| Parallel non-thread-safe plugins | Flaky builds/races | Pick appropriate thread count |
| Assuming Surefire goal time = test body time | Ignores fork/fixtures | Read Surefire reports |
| Profiling extension inflates wall time | Instrumentation overhead | Consistent A/B wall measurements |
| CPU-bound build optimized for network | Wrong root cause | Distinguish CPU vs. wait |
| Slow CI job looking only at Maven | Ignores checkout/setup/upload | Measure every CI stage |
| Changing 5 flags at once | Cannot isolate each flag's effect | Test one change at a time |
| Not recording baseline/source commit | Unreproducible benchmark | Save conditions and logs |
| Skipping correctness checks | Fast but broken build | Run tests and verify artifacts |

### Practical Debug Workflow

1. Record source commit and `mvn -version`.
2. Classify cold/warm/incremental.
3. Measure invocation wall time and exit code.
4. Read Reactor Summary to identify the slow module.
5. Enable Maven Profiler 3.3 and inspect top mojos.
6. Inspect Surefire/JFR/OS metrics as needed.
7. Identify the critical path for parallel builds.
8. State one concrete bottleneck hypothesis.
9. Run A/B comparisons over multiple runs under identical conditions; compare median/range.
10. Verify all tests/artifacts and keep logs.
11. Report gains in seconds/percentage and trade-offs.
12. If there is no clear improvement, rollback or re-measure.

## 17. Practice Exercises

1. Why does Maven `BUILD SUCCESS` not tell you which goal was slow?
2. At what granularity do Reactor Summary and Maven Profiler differ?
3. How do wall time and CPU time differ?
4. Why can module durations sum to more than total wall time in a `-T` build?
5. How do `-Dprofile` and `-Pprofile` differ?
6. Should Profiler 3.3 be declared in `pom.xml` `<plugins>` or `.mvn/extensions.xml`?
7. Should you inspect the JSON report before uploading it to CI artifact storage? Why?
8. Why is the first run downloading dependencies not representative of a warm clean build?
9. Does `-ntp` disable dependency downloads or only transfer progress display?
10. Why might `mvn verify` still run tests even when no source code changed?
11. Can `perf-cli` and `perf-core` build completely independently? Why?
12. If `surefire:test` duration is 8 seconds while tests take only 1 second, what should you check?
13. Why should `-DskipTests` not share the same baseline as full tests?
14. Why can `-T 1C` make a build slower?
15. If a CI job takes 3 minutes while Maven takes only 20 seconds, what else should be measured?
16. Why is the median of 5 samples better than picking the single fastest run?
17. Baseline 15.2 s, candidate 12.4 s: what are the reduction and speedup?
18. Which exact two lines does Java `Main` print in the example?

### Guided Answers

- **1:** Success only confirms the outcome; it does not break down performance.
- **2:** Reactor reports per module; Profiler reports per mojo/goal execution.
- **3:** Wall time is elapsed waiting time; CPU time is processing time consumed by CPUs.
- **4:** Independent modules run concurrently, so their durations overlap.
- **5:** `-D` sets the profiler property; `-P` activates a Maven build profile.
- **6:** `.mvn/extensions.xml` at the project root.
- **7:** Reports/logs may contain user parameters or secrets.
- **8:** It includes downloads, cache warm-up, and network overhead.
- **9:** It only hides the progress display.
- **10:** Plugins may still execute according to the lifecycle.
- **11:** No, CLI depends on Core.
- **12:** JVM fork, test discovery, fixtures, and network/I/O waits.
- **13:** The test scope has changed.
- **14:** Contention, memory pressure, low-parallelism graph, or thread-safety issues.
- **15:** Checkout, JDK setup, cache restore, and artifact upload.
- **16:** It reduces the impact of outliers with a modest number of runs.
- **17:** Roughly 18.4% reduction, roughly 1.23x speedup.
- **18:** `Hello, Maven!` and `Hello, friend!`.

## 18. Checklist Before Deciding to Optimize Maven

- [ ] Lock source commit, Maven/JDK versions, flags, and active profiles.
- [ ] Distinguish cold, warm clean, and incremental scenarios.
- [ ] Measure wall time along with exit status.
- [ ] Capture Reactor Summary for every module.
- [ ] Capture per-goal reports using Maven Profiler or an equivalent tool.
- [ ] Identify the slowest goal in the slowest module.
- [ ] Do not confuse mojo duration with CPU time.
- [ ] Under `-T`, inspect dependencies, critical path, and timeline.
- [ ] Check test reports if Surefire/Failsafe is slow.
- [ ] Check network/downloads/CI caches if cold builds are slow.
- [ ] Perform one warm-up run and at least 5 baseline runs.
- [ ] Compare median and variance instead of the fastest run.
- [ ] Keep instrumentation and logging consistent across A/B runs.
- [ ] Focus on fixing one measured bottleneck.
- [ ] Do not drop tests or quality gates to report fake speedups.
- [ ] Re-verify build correctness and artifacts after changes.
- [ ] Measure Maven invocation and the full CI job separately.
- [ ] Do not expose secrets via profiler reports or logs.
- [ ] Save reports so others can verify them.
- [ ] Limit conclusions strictly to the measured scenario.

**Conclusion:** Timing **each module** with Reactor Summary reveals where work is concentrated. Timing **each step/plugin goal** with Maven Profiler reveals whether compilation, testing, codegen, or packaging is the bottleneck. Only when cold/warm/incremental scenarios are properly classified, multiple runs are measured, and A/B conditions are held consistent are the numbers reliable enough for optimization decisions. Fix one evidence-backed issue at a time, then verify both **time** and **build correctness**.

## References

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html)
- [Apache Maven — Available Extensions](https://maven.apache.org/extensions/index.html)
- [Maven Profiler 3.3 — Upstream README](https://github.com/jcgay/maven-profiler)
- [Apache Maven — Introduction to Build Profiles](https://maven.apache.org/guides/introduction/introduction-to-profiles.html)
- [Apache Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Apache Maven — Parallel Builds](https://cwiki.apache.org/confluence/display/MAVEN/Parallel+builds+in+Maven+3)
- [Oracle JDK 17 Flight Recorder](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jfr.html)
