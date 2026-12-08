# Checking Plugin Thread Safety for Parallel Builds in Maven

## 1. Why Must Performance Optimization Go Hand in Hand with Correctness?

A multi-module Java project built with Maven can take a long time sequentially. To utilize CPU cores on developer workstations or CI runners, a team wants to switch from:

~~~bash
mvn -B -ntp -T 1 clean verify
~~~

to:

~~~bash
mvn -B -ntp -T 2 clean verify
~~~

Maven 3 provides **parallel reactor builds**, letting independent Maven modules run on multiple worker threads. However, this is not a "mode that automatically makes every plugin safe." Running multiple goals concurrently can expose collisions over files, ports, databases, temporary directories, system properties, caches, and shared mutable state.

A plugin marked `threadSafe=true` can still be configured to **write to the same shared directory** across two modules, or invoke unsafe test code. Conversely, Maven emitting a "goal not marked thread-safe" warning does not mean every run fails immediately; it is a signal that requires evaluation.

**Objectives of this lesson in the Performance track:**

1. Distinguish parallel module builds, test JVM forks, and concurrent test methods.
2. Read the Reactor dependency graph to understand which modules can execute concurrently.
3. Understand the `threadSafe` attribute on a **Mojo/goal**, without confusing it with the plugin as a whole.
4. Know how to look up the exact goal, exact version, `META-INF/maven/plugin.xml` descriptor, and Maven warnings.
5. Detect risks of concurrent access to files, ports, databases, caches, temp paths, and singleton state.
6. Design test targets: sequential baseline, parallel runs, stress/repeat loops, and report/output comparison.
7. Build a Java 17 multi-module project (`core`, `east`, `west`) with JUnit Jupiter tests runnable under both `-T 1` and `-T 2`.
8. Understand the effects of Surefire/Failsafe `forkCount`, `reuseForks`, and `${surefire.forkNumber}`.
9. Set up CI comparing both modes and preserving reports when a build fails.
10. Make evidence-based decisions: upgrade plugins, fix isolation, or keep builds sequential when safety is not established.

The practical sections use Maven 3.8+, Java 17, Maven Compiler Plugin 3.13.0, Surefire 3.5.4, and JUnit Jupiter 5.11.4. These example versions are pinned for reproducibility, not as claims of being the latest releases.

## 2. Four Kinds of Parallelism to Distinguish

| Layer | Controller | What Can Run Concurrently |
| --- | --- | --- |
| Maven reactor | `mvn -T N` | Maven modules permitted by the dependency graph. |
| Maven Surefire/Failsafe | `forkCount`, `reuseForks` | One or more **JVM processes** running tests per module. |
| Test framework | JUnit Jupiter parallel options or TestNG/JUnit provider | Methods/classes on threads inside one test JVM. |
| Plugin/external tool | Compiler, code generator, npm, Docker, DB process, shell | Threads/processes spawned by the goal itself. |

For example, with 2 reactor workers and `forkCount=2` across two modules in the test phase simultaneously, up to **4 test JVM forks** can execute at once (given sufficient test workload), alongside the Maven process and other threads.

Some people see `-T 2` and assume the entire build only uses two threads. That is incorrect: `-T` caps **reactor scheduling concurrency**, not total OS threads, JVMs, or network connections.

### Thread-Safe Plugins Are Not Enough to Guarantee Thread-Safe Tests

Surefire's goal may support parallel module builds, yet two integration test suites binding port 8080 will collide when both start servers simultaneously. Similarly, the Compiler Plugin supports parallel builds, yet configuring two modules to write into the same output directory can lose class files.

Inspect **every layer** and the **actual resources accessed**, not just CLI flags.

## 3. The Reactor Graph Determines Actual Concurrency

Illustrative project:

~~~text
          parent (pom)
                │
                ▼
            core (jar)
             /    \
            ▼      ▼
        east       west
         jar        jar
~~~

`east` and `west` depend on `core`, and do not depend on each other.

When running:

~~~bash
mvn -B -ntp -T 2 clean verify
~~~

Maven must process predecessor projects per the dependency graph before dependent modules can consume their artifacts. Afterward, `east` and `west` can run in parallel.

**Note:** do not infer start/end timestamps solely from the order of console lines. Logs from multiple modules can interleave. Reactor Summary and per-module reports are more reliable for determining which modules passed or failed.

### `-T` Modes

~~~bash
mvn -T 1 clean verify
mvn -T 2 clean verify
mvn -T 4 clean verify
mvn -T 1C clean verify
mvn -T 1.5C clean verify
~~~

- `-T 1`: sequential baseline with one reactor worker.
- `-T 2`: up to two reactor workers.
- `-T 4`: up to four, with no guarantee four modules are runnable simultaneously.
- `-T 1C`: threads scaled by the CPU core count Maven detects.
- `-T 1.5C`: threads scaled to 1.5x detected cores, which may consume more memory and I/O.

**Critical path:** if the graph is a chain `A -> B -> C -> D`, adding threads creates no independent modules. With only one module, `-T 4` will not run four goals concurrently within that module.

### The Dependency Graph Does Not Know About Shared External Resources

Maven sees POM dependency `east -> core`, but does not see that both `east` and `west` share database schema `test`, port 5432, or `../shared-output`. These are **hidden dependencies**. They are usually what make parallel builds flaky.

A valid Maven graph is a necessary condition, not a sufficient condition to declare parallel runs safe.

## 4. What Does `@Mojo(threadSafe = true)` Exactly Mean?

Maven Plugin Tools provides the annotation:

~~~java
@Mojo(name = "audit", threadSafe = true)
public class AuditMojo extends AbstractMojo {
    // An example of a Maven plugin goal declaration.
}
~~~

This is an **illustrative Java snippet**, not a standalone compilable custom plugin: it would still need imports, Maven Plugin API dependencies, an `execute()` method, project packaging, and descriptor generation.

A plugin descriptor may contain:

~~~xml
<mojo>
    <goal>audit</goal>
    <threadSafe>true</threadSafe>
</mojo>
~~~

This is a `META-INF/maven/plugin.xml` fragment, not a complete XML descriptor.

According to the Maven Mojo API specification:

- `threadSafe` is metadata belonging to **each individual Mojo goal**.
- The default when omitted is `false`.
- It expresses the goal author's declaration that the goal supports concurrent module execution in Maven 3.
- Maven may emit a **warning** when a parallel session includes goals not marked thread-safe.
- That warning **does not block** the goal or fail the build by default.

### Plugin-Level vs. Goal-Level Distinction

One plugin can expose multiple goals: `plugin:check`, `plugin:report`, `plugin:generate`. Just because `report` is thread-safe does not mean `generate` is as well.

Therefore, when auditing, record the **full GAV + goal + version**, for example:

~~~text
groupId: org.apache.maven.plugins
artifactId: maven-compiler-plugin
version: 3.13.0
goal: compile
phase: compile
Mojo thread-safety: verify the exact version's descriptor/docs
configuration: outputDirectory, compiler args, fork/toolchain...
modules: core, east, west
external resources: project build directories
~~~

The words "thread-safe" on a newer documentation page do not automatically prove an older plugin version implemented or marked that attribute.

### Metadata Does Not Replace Configuration Checks

`threadSafe=true` does **not** verify that:

- Two modules use distinct output directories.
- Tests use distinct ports or schemas.
- External scripts use locking or atomic file writes.
- Plugin dependency overrides have not altered behavior.
- Remote services tolerate that level of concurrency.
- Developers did not accidentally use an unsafe singleton in test runtime.

Thus, a build where every goal is marked `threadSafe` can still FAIL due to shared state **outside the plugin implementation**.

## 5. Looking Up Plugin/Goal Parallel Safety

**Recommended verification workflow:**

1. Identify the plugin's full GAV and the goals actually invoked.
2. Consult the goal documentation page for that **exact version**.
3. Look for the notice "The goal is thread-safe and supports parallel builds."
4. If technical proof is needed, inspect `META-INF/maven/plugin.xml` inside the JAR for that exact version.
5. Read release notes/issues and plugin dependencies.
6. Inspect the effective POM to confirm inherited configuration, executions/phases, and active profiles **after the project is reviewed and the environment is safe**.
7. Audit output directories, environment variables, files, ports, and databases.
8. Run a sequential baseline, parallel runs, and stress loops on a runner without secrets.

Example official URLs:

- `compiler:compile`: https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html
- `surefire:test`: https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html
- Maven Plugin API — Mojo Descriptor: https://maven.apache.org/ref/3.9.9/maven-plugin-api/plugin.html

Read the **exact version's documentation** or archived goal docs; "latest" pages may have moved to a newer plugin version than what your POM pins.

### Inspecting the Binary Descriptor

With the Maven Compiler Plugin JAR already downloaded from an authorized repository, on Linux/macOS you can run:

~~~bash
unzip -p "$HOME/.m2/repository/org/apache/maven/plugins/maven-compiler-plugin/3.13.0/maven-compiler-plugin-3.13.0.jar" META-INF/maven/plugin.xml
~~~

Locate the `<mojo>` element containing `<goal>compile</goal>` and inspect `<threadSafe>` **inside that exact element**. Do not borrow the flag from another goal. This command only reads ZIP contents; on Windows without `unzip`, use a ZIP viewer or IDE equivalent.

### Why Not Just Run `help:effective-pom`?

The command:

~~~bash
mvn help:effective-pom -Doutput=effective-pom.xml
~~~

helps inspect parent inheritance, plugin/execution configurations, and the active model, but **does not automatically display full Mojo descriptor metadata**. Furthermore, Maven may load core extensions or resolve/execute the Help Plugin when run. For untrusted repositories, statically review POMs, `.mvn/extensions.xml`, wrappers, and scripts before invoking Maven.

### Maven Warnings

During a parallel build, Maven may print a message equivalent in meaning to:

~~~text
Your build is requesting parallel execution, but this project contains
plugins that have goals not marked as thread-safe.
~~~

The message above is **abbreviated for illustration**; actual output may list plugin versions or goals.

- **Warning present:** there is no metadata thread-safety guarantee; evaluate and remediate.
- **No warning:** does not prove every configuration or test fixture is safe.
- **One passing build:** does not prove rare races do not exist.
- **Build FAILURE:** identify the failing goal, module, and root cause rather than blaming Maven's scheduler immediately.

Never edit `plugin.xml` to change `threadSafe=false` to `true`, and never filter the warning out of logs: neither changes the actual implementation.

## 6. Sources of Contention in Parallel Maven Builds

| Component | Anti-Pattern | Potential Consequence |
| --- | --- | --- |
| Build output | Two modules share `../shared-target` | Overwriting or deleting each other's files |
| Code generation | Generator uses one shared root `generated-sources` | Races while cleaning/creating Java files |
| Report output | Coverage/test XML reports write to the same path | Corrupted or overwritten files |
| Temp files | Fixed filenames in OS temp directory | Mixed/corrupted reads |
| Ports | Two test servers both bind port 8080 | `BindException`, test FAIL |
| Database | Two modules reset the same schema | Migration/data races |
| System properties | Goal/test calls JVM-wide `System.setProperty` | Non-deterministic config changes |
| Static fields | Plugin holds unsynchronized mutable static counters/maps | Lost updates, cross-module state |
| Singleton components | Plexus/Sisu object shares mutable state | Data corruption or non-determinism |
| Unsafe libraries | Shared static `SimpleDateFormat` | Parse/format errors under contention |
| Docker/npm | Scripts share build folders or image tags | Races between subprocesses |
| Cache | Custom script edits one cache file without locking | Cache corruption |
| HTTP services | Multiple modules hit a rate-limited endpoint | HTTP 429, timeouts, higher latency |
| Publishing | Two jobs/deploy goals publish the same GAV/version | Conflicts/partial publication |

Resources can be **read concurrently** if the data is immutable and the implementation allows it; risk lies in shared mutable state, not every form of sharing.

### Rule: Keep Outputs Separate per Module

Maven's default directories are:

~~~text
core/target/
east/target/
west/target/
~~~

For plugins taking an output directory, prefer configuring:

~~~xml
<outputDirectory>${project.build.directory}/generated-safe</outputDirectory>
~~~

This is a **plugin parameter snippet**; place it inside a plugin that actually accepts `outputDirectory`, rather than pasting it blindly into the root POM. `${project.build.directory}` defaults to the current module's `target`.

**Anti-pattern — DO NOT apply to the lab:**

~~~xml
<build>
    <directory>../shared-target</directory>
</build>
~~~

If both `east` and `west` use that relative path, they collide in the same folder. `mvn clean` can even delete outputs needed by the other module.

### Do Not Overlook Secondary Configuration Paths

Even when `build.directory` is isolated, a plugin may have other parameters: `workingDirectory`, `reportOutputDirectory`, `tempDirectory`, `cacheDirectory`, `outputFile`, or user properties. Review **every actual path and side effect**.

## 7. Multi-Module Java 17 Project for Verification

Let's create a complete project:

~~~text
maven-parallel-safety-lab/
├── pom.xml
├── core/
│   ├── pom.xml
│   ├── src/main/java/demo/parallel/core/CoreText.java
│   └── src/test/java/demo/parallel/core/CoreTextTest.java
├── east/
│   ├── pom.xml
│   ├── src/main/java/demo/parallel/east/EastService.java
│   └── src/test/java/demo/parallel/east/EastServiceTest.java
└── west/
    ├── pom.xml
    ├── src/main/java/demo/parallel/west/WestService.java
    └── src/test/java/demo/parallel/west/WestServiceTest.java
~~~

**Relationships:** `core` provides `CoreText`; both `east` and `west` depend on `core` and have no dependency on each other. The Java code uses no files, network, ports, or global mutable state so it clearly highlights Maven scheduling and test reports without artificial concurrency bugs.

### 7.1. Complete Parent `pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo.parallel</groupId>
    <artifactId>parallel-parent</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>pom</packaging>

    <modules>
        <module>core</module>
        <module>east</module>
        <module>west</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-clean-plugin</artifactId>
                    <version>3.4.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-resources-plugin</artifactId>
                    <version>3.3.1</version>
                </plugin>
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
                        <forkCount>1</forkCount>
                        <reuseForks>true</reuseForks>
                        <failIfNoTests>true</failIfNoTests>
                    </configuration>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-jar-plugin</artifactId>
                    <version>3.4.2</version>
                </plugin>
            </plugins>
        </pluginManagement>
    </build>
</project>
~~~

**Parent configuration explained:**

- `packaging=pom`: the root is a parent/aggregator, not a Java JAR module with Surefire tests.
- `<modules>` tells the Reactor about the three subprojects.
- `pluginManagement` pins lifecycle plugin versions/configuration when those plugins are used; it does not trigger custom goals automatically.
- `maven.compiler.release=17` sets the Java bytecode/API target; Maven still needs a compatible runtime JDK.
- `forkCount=1` limits each module to at most one forked test JVM at a time.
- `reuseForks=true` reuses the fork across test classes **within the same module**.
- `failIfNoTests=true` fits the demo's JAR modules, all of which have tests; the POM-only root is not triggered by the default JAR Surefire binding.
- The demo **does not enable JUnit parallel test methods**: we are testing Maven module parallelism.

### 7.2. Complete `core/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.parallel</groupId>
        <artifactId>parallel-parent</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>core</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

### 7.3. Complete `east/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.parallel</groupId>
        <artifactId>parallel-parent</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>east</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>demo.parallel</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

### 7.4. Complete `west/pom.xml`

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>demo.parallel</groupId>
        <artifactId>parallel-parent</artifactId>
        <version>1.0.0-SNAPSHOT</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>west</artifactId>
    <packaging>jar</packaging>

    <dependencies>
        <dependency>
            <groupId>demo.parallel</groupId>
            <artifactId>core</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

**Important:** root `<modules>` lets Maven locate modules; **`<dependency>core</dependency>`** in `east` and `west` creates the actual graph edge telling Maven those modules depend on `core`. If code uses `CoreText` while the POM omits the dependency, compilation fails; never rely on directory order.

### 7.5. `core/src/main/java/demo/parallel/core/CoreText.java`

~~~java
package demo.parallel.core;

import java.util.Objects;

public final class CoreText {
    private CoreText() {
    }

    public static String greet(String region) {
        Objects.requireNonNull(region, "region");
        return "Hello " + region + " from core";
    }
}
~~~

### 7.6. `core/src/test/java/demo/parallel/core/CoreTextTest.java`

~~~java
package demo.parallel.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CoreTextTest {
    @Test
    void greetsEast() {
        assertEquals("Hello east from core", CoreText.greet("east"));
    }

    @Test
    void rejectsNull() {
        assertThrows(
                NullPointerException.class,
                () -> CoreText.greet(null));
    }
}
~~~

`core` has **2 JUnit tests** and uses no shared files or network.

### 7.7. `east/src/main/java/demo/parallel/east/EastService.java`

~~~java
package demo.parallel.east;

import demo.parallel.core.CoreText;

public final class EastService {
    private EastService() {
    }

    public static String render() {
        return CoreText.greet("east") + " | east module";
    }

    public static void main(String[] args) {
        System.out.println(render());
    }
}
~~~

### 7.8. `east/src/test/java/demo/parallel/east/EastServiceTest.java`

~~~java
package demo.parallel.east;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class EastServiceTest {
    @Test
    void assemblesMessage() {
        assertEquals(
                "Hello east from core | east module",
                EastService.render());
    }
}
~~~

`east` has **1 JUnit test**.

### 7.9. `west/src/main/java/demo/parallel/west/WestService.java`

~~~java
package demo.parallel.west;

import demo.parallel.core.CoreText;

public final class WestService {
    private WestService() {
    }

    public static String render() {
        return CoreText.greet("west") + " | west module";
    }

    public static void main(String[] args) {
        System.out.println(render());
    }
}
~~~

### 7.10. `west/src/test/java/demo/parallel/west/WestServiceTest.java`

~~~java
package demo.parallel.west;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class WestServiceTest {
    @Test
    void assemblesMessage() {
        assertEquals(
                "Hello west from core | west module",
                WestService.render());
    }
}
~~~

`west` has **1 JUnit test**. Total **4 JUnit tests** across the three JAR modules.

## 8. Running Sequentially and in Parallel; Inspecting Outputs

From the `maven-parallel-safety-lab` directory on JDK 17+ and Maven 3.8+:

~~~bash
java -version
mvn --version
mvn -B -ntp -T 1 clean verify
~~~

**Expected in a complete environment:** Maven builds `root`, `core`, `east`, and `west` following the graph; `core` runs 2 tests, `east` 1, `west` 1; all PASS with zero dependency errors, ending with `BUILD SUCCESS`.

Next:

~~~bash
mvn -B -ntp -T 2 clean verify
~~~

**Expected:** `core` completes before its dependents; `east` and `west` can build in parallel; tests still PASS; outputs and reports stay scoped to their respective modules.

These are **expectations based on the sample project**, not transcripts of an actual run. Do not guess console line ordering since multi-threading interleaves logs.

### Checking XML Reports After Each Run

~~~text
core/target/surefire-reports/TEST-demo.parallel.core.CoreTextTest.xml
east/target/surefire-reports/TEST-demo.parallel.east.EastServiceTest.xml
west/target/surefire-reports/TEST-demo.parallel.west.WestServiceTest.xml
~~~

| Module | Tests | Failures | Errors | Skipped |
| --- | ---: | ---: | ---: | ---: |
| `core` | 2 | 0 | 0 | 0 |
| `east` | 1 | 0 | 0 | 0 |
| `west` | 1 | 0 | 0 | 0 |

This table shows the **expected criteria for the demo**. If 0 tests run, XML files are missing, compilation fails, or warnings appear, investigate before treating parallel mode as safe.

### Running Java and Exact Stdout

On Linux/macOS, after a successful `clean verify`:

~~~bash
java -cp "core/target/classes:east/target/classes" demo.parallel.east.EastService
java -cp "core/target/classes:west/target/classes" demo.parallel.west.WestService
~~~

**`east` application stdout:**

~~~text
Hello east from core | east module
~~~

**`west` application stdout:**

~~~text
Hello west from core | west module
~~~

On Windows PowerShell, the classpath separator is `;`:

~~~powershell
java -cp "core\target\classes;east\target\classes" demo.parallel.east.EastService
java -cp "core\target\classes;west\target\classes" demo.parallel.west.WestService
~~~

Do not use `java -jar east/target/east-1.0.0-SNAPSHOT.jar` for this demo: the JAR manifest does not define `Main-Class`, and `main` also needs `core` classes on the classpath.

## 9. Repeated Control Runs and Detecting Rare Races

A single passing build **does not prove** races can never occur. Under authorized test/CI environments, hold commit, JDK, Maven, and plugin versions fixed and run multiple iterations.

### Baseline

~~~bash
mvn -B -ntp -T 1 clean verify
~~~

If the baseline itself is flaky, **do not** blame parallelism yet. Fix non-deterministic tests, dependency resolution, or environment issues first.

### Small and Larger Parallelism

~~~bash
mvn -B -ntp -T 2 clean verify
mvn -B -ntp -T 4 clean verify
~~~

Try `-T 4` only when the machine or CI runner has enough memory; with two branches after `core` in this demo, raising threads further may not speed up the build.

### Stress Loop in the Lab (Linux/macOS)

~~~bash
for i in 1 2 3 4 5; do
  echo "Parallel trial $i"
  mvn -B -ntp -T 2 clean verify || exit 1
done
~~~

### Stress Loop in PowerShell

~~~powershell
1..5 | ForEach-Object {
    Write-Host "Parallel trial $_"
    mvn -B -ntp -T 2 clean verify
    if ($LASTEXITCODE -ne 0) {
        throw "Parallel trial failed with exit code $LASTEXITCODE"
    }
}
~~~

The goal is measuring stability and preserving logs on failure. Never loop `deploy` or goals with side effects on release repositories. Never run stress loops against a production database or shared service without authorization.

### Comparison Criteria

- Maven exit status and first failing goal/module.
- Test counts, failures, errors, and skipped counts in every Surefire XML.
- Artifact list and output paths.
- Maven non-thread-safe warnings.
- Shared file/port/DB schema usage.
- Wall-clock time and peak memory.
- Failure rate, e.g., 1/20 trials (when observed), instead of vague claims like "occasionally" without data.

If a parallel-only failure repeats, that is strong evidence requiring concurrency investigation. **It does not automatically prove the bug is inside the plugin implementation**; shared test fixtures or configuration are often the root cause.

## 10. Surefire/Failsafe: Total Concurrency Can Exceed `-T`

Maven Surefire Plugin supports:

- `forkCount`: number of forked JVMs per test execution.
- `reuseForks`: reusing test JVMs across test classes.
- Framework options for parallel tests, depending on JUnit/TestNG/provider.
- `${surefire.forkNumber}`: placeholder distinguishing forks within a Maven session/build.

### In the Demo

~~~xml
<forkCount>1</forkCount>
<reuseForks>true</reuseForks>
~~~

When Maven runs two modules concurrently, two test forks can run at once—one JVM per module. Raising `forkCount=2` with enough test classes across two concurrent modules can spawn up to 4 forks.

### Avoid `forkCount=0` with Parallel Maven Builds

Disabling forking causes tests and plugin goals to share the Maven JVM and process-wide properties. Surefire documentation warns that combining parallel Maven module builds with `forkCount=0` is unsafe because concurrent test executions mutating system properties will race.

Before enabling parallel tests inside one module, stabilize **module-level parallelism with forked test JVMs** first.

### `${surefire.forkNumber}`

You can give each fork a separate schema or working directory using the placeholder, e.g.:

~~~xml
<systemPropertyVariables>
    <test.schema>schema_${surefire.forkNumber}</test.schema>
</systemPropertyVariables>
~~~

This is not a full runnable POM: test code must read `test.schema` and actually isolate its DB/schema. `forkNumber` only distinguishes forks within a single Maven session and is not globally unique across two concurrent CI jobs. For cross-job isolation, add a build/run identifier to the namespace.

### JUnit 5 Thread Parallelism

If you enable Jupiter parallel execution via `junit.jupiter.execution.parallel.enabled=true` and execution modes, tests inside **one forked JVM** also run concurrently. Tests touching static mutable state or shared fixtures can fail even under `mvn -T 1`.

Be explicit whether you are testing **Maven module concurrency**, **Surefire forks**, or **JUnit method concurrency**. Never change multiple layers at once, or you will not know which layer broke.

## 11. Custom Plugins: Checklist Before Marking `threadSafe`

A custom Mojo annotated with `threadSafe=true` should be audited for:

**State:**

- Unsynchronized mutable static fields or maps?
- Shared Plexus/Sisu singleton components?
- `MavenSession`/`MavenProject` mutated beyond the current module's scope?
- Mutable system properties or environment modified on the Maven process?
- Third-party libraries lacking thread-safety contracts?

**Filesystem:**

- Does every output file use a project-unique path?
- Are temporary file names shared?
- Does a code generator wipe another module's directory?
- Do concurrent writes use atomic renames or locking when needed?
- Are cleanup and interrupted operations handled cleanly?

**External tools:**

- Do npm, Docker, database, or shell commands share a workspace?
- Shared ports or database schemas?
- Remote service quotas or rate limits?
- Is the external tool truly thread-safe and process-safe?
- Are retries idempotent?

**Evidence:**

- Are there unit tests for concurrency-sensitive logic?
- Are there multi-module integration tests run sequentially and in parallel?
- Have stress runs been executed on Linux/Windows or the target OS?
- Are resource limits identified and documented?
- Is there a rollback plan if parallel CI proves unstable?

### Java `synchronized` Does Not Resolve Cross-Process Conflicts

`synchronized` coordinates threads sharing the **same lock object inside one JVM**. Two separate Maven CLI processes do not share Java locks. Databases, files, and network resources require locking, transactions, or isolation at the resource layer.

### Static Counter Anti-Pattern

~~~java
private static int processedModules = 0;

// In a Mojo execute() method:
processedModules++;
~~~

This is a **broken snippet**, not a complete plugin; `++` is not atomic across threads, so counts can be lost. Usually it is better to avoid shared state altogether, keep data module-local, or use proper concurrency primitives aligned with lifecycle scope.

## 12. Configuration Bug: Good Plugin Metadata, Mixed Outputs

Suppose two modules share:

~~~xml
<build>
    <directory>../shared-target</directory>
</build>
~~~

This is an **anti-pattern for analysis**; do not add it to the lab. `mvn clean` or plugin goals can wipe or overwrite each other's outputs. Even though Compiler, JAR, and Surefire goals are thread-safe, an incorrect project-level path causes collisions.

Fix: let each module keep the default `target`, or use a module-local expression:

~~~xml
<build>
    <directory>${project.basedir}/target</directory>
</build>
~~~

This illustrates scoping back to each module; in practice, keeping Maven's default `target` is simplest. For plugins with their own `outputDirectory`, use `${project.build.directory}` instead of a shared or hardcoded path.

**Warning:** Some tools like JaCoCo `report-aggregate` or aggregator plugins are designed to generate a combined output. They need an appropriate aggregation mechanism and phase rather than blindly forcing every output separate. The rule is **no two uncoordinated writers writing to the same target**.

## 13. Multiple Modules, Aggregator Goals, and Lifecycle Order

A plugin goal can be marked `aggregator=true` because it operates across a project group. Report-aggregating or packaging goals may require results from every module.

Before enabling parallel builds:

1. Check whether any plugin goal has aggregator behavior.
2. Check whether it runs on the root, a single module, or all modules.
3. Check in which phase the files it reads are produced.
4. Ensure no two goals concurrently wipe or write the aggregated output.
5. Inspect parent inheritance and profile activations.
6. For reports, verify target paths match the build scope.

Do not treat `<module>east</module>`, `<module>west</module>` order in the POM as a serialization mechanism. The dependency graph and plugin lifecycle govern scheduling; hidden dependencies must be modeled in POM/config or properly isolated.

### Does `pluginManagement` Run Plugins Automatically?

Declaring a plugin version in `pluginManagement` does not automatically create a custom execution. For lifecycle-bound plugins like Compiler or Surefire, managed versions and configuration still take effect when JAR packaging invokes default goals. For standalone quality plugins, explicit declarations/executions are still required.

When auditing, inspect the parent POM, inherited `build/plugins`, active profiles, and goals invoked directly by CI. A thread-safety warning can come from a goal inherited from the parent rather than declared in the child POM.

## 14. Benchmarking: Speed Must Come with Reliability

When measuring performance, hold source SHA, JDK/Maven versions, plugin versions, runner cores/memory, cache state, and external service load constant.

### Example Recording Table (Hypothetical Numbers)

| Config | Hypothetical Wall Time | Tests | Hypothetical Failure Rate | Assessment |
| --- | ---: | ---: | ---: | --- |
| `-T 1` | 120 s | 200 | 0/10 | Baseline |
| `-T 2` | 84 s | 200 | 0/10 | Potentially viable |
| `-T 4` | 72 s | 200 | 2/10 | Unacceptable |
| `-T 1C` | 88 s | 200 | 0/10 | Depends on runner core count |

These are **illustrative figures, not measured benchmarks**. `-T 4` is faster when it passes, yet intermittent failures disqualify it from a required CI gate.

### Measuring in the Lab

Linux/macOS (if `/usr/bin/time` is available):

~~~bash
/usr/bin/time -p mvn -B -ntp -T 1 clean verify
/usr/bin/time -p mvn -B -ntp -T 2 clean verify
~~~

Windows PowerShell:

~~~powershell
Measure-Command { mvn -B -ntp -T 1 clean verify }
Measure-Command { mvn -B -ntp -T 2 clean verify }
~~~

Alongside timings, verify Maven's exit status and test report counts. The first run may download dependencies/plugins while the second uses a warm cache; never compare mismatched runs and credit threads for the speedup.

### Artifact Checksums and Reproducibility

If JAR hashes differ between sequential and parallel runs, investigate, though do not jump immediately to a race condition: ZIP timestamps, build metadata, or non-deterministic plugin inputs can also cause differences. Checking exact binary equality requires standardizing reproducible-build settings and inputs. Test counts, report integrity, and class/API behavior serve as additional verification.

## 15. Sample GitHub Actions Workflow Testing Parallel Safety Before Rollout

A CI job testing both baseline and parallel modes in a matrix:

~~~yaml
name: Maven Parallel Safety

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    strategy:
      fail-fast: false
      matrix:
        threads: ['1', '2']

    steps:
      - name: Checkout
        uses: actions/checkout@v7
        with:
          persist-credentials: false

      - name: Set up Java 17
        uses: actions/setup-java@v6
        with:
          distribution: temurin
          java-version: '17'
          cache: maven
          cache-read-only: ${{ github.event_name == 'pull_request' }}

      - name: Record build environment
        run: |
          java -version
          mvn --version
          git rev-parse HEAD

      - name: Verify with selected thread count
        run: mvn -B -ntp -T ${{ matrix.threads }} clean verify

      - name: Keep reports after failure
        if: ${{ always() }}
        uses: actions/upload-artifact@v7
        with:
          name: maven-parallel-T${{ matrix.threads }}-${{ github.run_id }}-${{ github.run_attempt }}
          path: |
            **/target/surefire-reports/**
            **/target/failsafe-reports/**
          if-no-files-found: warn
          retention-days: 7
~~~

**This is a sample workflow for GitHub-hosted Ubuntu using action major versions published upstream at the time of writing.** On older self-hosted runners or GitHub Enterprise Server, verify Node/runner runtime requirements and action versions. Security-hardened organizations should pin actions to vetted full commit SHAs rather than inventing SHAs.

### Explanation

- Both `-T 1` and `-T 2` legs receive isolated workspaces on hosted runners.
- `fail-fast: false` keeps the other leg running if one leg fails.
- Branch protection should require both legs as required checks while validating parallel CI.
- `upload-artifact` with `always()` preserves XML reports even if Maven fails; if Maven fails before tests run, no files exist and the action warns.
- Artifact names are unique per thread mode, run ID, and run attempt.
- Never use `continue-on-error: true` or `|| true` on verify.
- PR jobs carry no publish tokens or signing keys; `contents: read` enforces least privilege.
- Artifact upload **does not parse test results automatically**; PR annotations require a vetted test reporter.

### Why Not Run `deploy` to Test Plugin Thread Safety?

`deploy` has real external side effects (uploading to artifact repositories) and is unnecessary for normal parallel safety testing. Stress loops should run `verify` in an isolated environment; publishing/release stages have their own QA after all checks pass.

## 16. Handling an Unsafe Goal

Available options:

| Issue | Appropriate Remedy |
| --- | --- |
| Old version lacks `threadSafe` support | Upgrade per changelog and re-verify behavior |
| Plugin is not marked `threadSafe` | Do not merely silence warnings; keep serial or accept reviewed risk |
| Two modules share temp/output paths | Scope to `project.build.directory`, module ID, or build ID |
| Shared DB schema or port | Allocate distinct schemas/ports or serialize the IT stage |
| Custom plugin uses unsafe singletons | Refactor state, add proper locking/atomics, and stress test |
| External tool gets rate-limited | Lower concurrency and use controlled retries/backoff |
| Insufficient CI memory | Lower `-T` or `forkCount`, measure peak JVM memory |
| Aggregator goal needs reports from all modules | Bind to appropriate phase/execution and avoid overlapping writers |
| Publication produces partial releases | Separate `verify`, use staging/release governance; never parallelize blindly |
| No evidence of safety | Stay on `-T 1` until prerequisites are met |

**Not every module needs to run in parallel.** You can parallelize pure Java compilation and unit tests while serializing integration or release stages whose external resources cannot safely run concurrently.

## 17. Diagnostic Questions When `-T 2` Fails

1. Does the failure reproduce under `-T 1`?
2. Which plugin goals did Maven warn were not marked thread-safe?
3. What exact plugin **version** and Mojo **goal** are executing?
4. Is the goal configured in the parent, module, profile, or direct CLI?
5. Do two modules write to a shared output, cache, or report directory?
6. Do tests share ports, schemas, Docker resources, or global system properties?
7. What are Surefire `forkCount` and JUnit parallel settings?
8. Does the Maven runner have enough memory for multiple concurrent test JVMs?
9. Were XML reports and logs preserved for the failing module?
10. Does the plugin/tool cause side effects outside the workspace?
11. When concurrency is lowered, does the error vanish consistently across multiple trials?
12. Did cache state or versions change between runs?

### Typical Symptoms

| Symptom | Where to Look |
| --- | --- |
| `Address already in use` | Hardcoded port, test server lifecycle |
| `NoClassDefFoundError` in demo service | Missing `core` on manual `java` classpath; do not blame `-T` prematurely |
| `No tests were executed` | Surefire naming, test dependencies, profiles, skip flags |
| Truncated XML report | Shared report directory or killed job |
| Java `OutOfMemoryError` | `-T` x `forkCount` x heap/resource limits |
| Missing generated source | Codegen output path or missing dependency edge |
| Cache corruption | Concurrent writes or incomplete download; verify source and locking |
| Parallel build is slower | Critical path, I/O contention, cold/warm cache, test fork overhead |
| `-fae` continues modules yet marks some `SKIPPED` | Maven dependency constraints; not all modules ran tests |
| `-fn` masks failure exit code | Never use on required CI checks |
| `BUILD SUCCESS` with non-thread-safe warning | Unresolved metadata risk requiring review |

**Distinguish fail-fast, fail-at-end, and fail-never:** `-fae` can run unrelated modules to gather more diagnostics while still failing at the end. `-fn` can hide failures and is unsuitable as a required gate. Default fail-fast stops early on errors, so unexecuted modules cannot be counted as passing.

## 18. Practice Exercises

### Exercise A — Reactor Graph

Given `parent -> core -> {east, west}`:

1. Which module must finish before `east`?
2. Can `east` and `west` run concurrently?
3. Does `-T 8` automatically create eight runnable modules?
4. If `east` and `west` both use `shared-target`, does the Maven graph protect them?
5. Why can increasing `-T` sometimes slow down a build?

**Answers:** `core` is a prerequisite; `east`/`west` can overlap; `-T` does not alter the graph; shared output is a hidden dependency; overhead, I/O, memory, and contention can outweigh gains.

### Exercise B — Running the Java 17 Project

1. Create the four POMs and six Java files from section 7.
2. Run `mvn --version` and `java -version`.
3. Run `mvn -B -ntp -T 1 clean verify`.
4. Run `mvn -B -ntp -T 2 clean verify`.
5. Inspect Surefire reports: `core` 2 tests, `east` 1, `west` 1.
6. Run `EastService` and `WestService` via `java -cp` and verify stdout.
7. Repeat parallel runs five times in the lab and record failure counts.
8. Compare versions, timings, and output files.
9. State confidence level without claiming absolute safety.
10. Document prerequisites for making `-T 2` a required CI check.

### Exercise C — Valid Metadata, Broken Configuration

A plugin goal has `threadSafe=true`, yet two modules' POMs both point to `../shared-target/report.json`.

Questions:

- Does `threadSafe` metadata guarantee safety?
- If one goal truncates the file while the other writes, what happens?
- How do you separate the paths?
- How do you stress-test to prove the fix?
- If the modules are built by **two separate Maven processes**, does Java `synchronized` protect them?

**Answers:** No; races/overwrites occur; isolate outputs per module; compare sequential vs. parallel reports and bytes; Java locks do not coordinate separate OS processes.

### Exercise D — Surefire Forks and Ports

A project uses `-T 3`, each module has `forkCount=2`, and tests bind port 8080.

1. How many forked JVMs can run simultaneously if three modules are testing at once?
2. Does a fixed port cause conflicts?
3. Is `forkCount=0` safer?
4. Can `${surefire.forkNumber}` create schema suffixes?
5. Why is a build ID also needed in schema names across multiple CI jobs?
6. Should `verify` check test counts and Failsafe reports?

**Guidance:** theoretical maximum of 6 forks; fixed ports collide; `forkCount=0` risks shared property races; `forkNumber` isolates within a session but is not globally unique.

### Exercise E — Reviewing a Plugin Upgrade

A PR:

- Changes a plugin version.
- Adds an execution in `generate-sources`.
- Changes output from `${project.build.directory}/generated` to `../shared-generated`.
- Adds `-T 4` to CI.

Tasks:

1. Check the plugin GAV/goal/descriptor and changelog.
2. Check parent inheritance and active profiles.
3. Audit the shared path and cleanup behavior.
4. Run serial vs. parallel and stress tests on secret-free CI.
5. Verify test counts and artifact consistency.
6. Propose a rollback plan if warnings or errors appear.
7. Write explicit approval criteria.

## 19. Controlled Parallel Rollout Checklist

**Maven and plugins**

- [ ] Identified module graph, critical path, and concurrently running modules.
- [ ] Pinned Maven/JDK/plugin versions and logged them in CI.
- [ ] Verified goal-level `threadSafe` metadata for the exact plugin version.
- [ ] No unreviewed non-thread-safe warnings remain.
- [ ] Audited parent/profile/inherited executions and aggregator goals.
- [ ] Did not overlook plugin dependencies or extensions affecting the build.

**Resources**

- [ ] Output, generated, report, and temp directories are isolated per module.
- [ ] Test ports, DB schemas, and shared caches are isolated.
- [ ] Custom plugins hold no unsafe static/singleton state.
- [ ] External tools/processes tolerate the configured concurrency.
- [ ] Total forks, memory, and CPU stay within runner limits.
- [ ] Stress jobs never loop side effects like deploy, signing, or release.

**Verification**

- [ ] `-T 1 clean verify` passes as baseline.
- [ ] `-T 2 clean verify` passes with identical inputs and toolchain.
- [ ] Executed repeated/load runs to catch flaky races.
- [ ] Surefire/Failsafe reports and test counts are intact.
- [ ] Never used `-fn`, `|| true`, or skip flags to hide failures.
- [ ] Measured wall time, memory, and failure rate.
- [ ] Rollback path to sequential execution is ready if needed.

**CI governance**

- [ ] PR runners hold no publish, signing, or production cloud secrets.
- [ ] Cache and action versions are controlled.
- [ ] Reports are archived on failure with collision-free artifact names.
- [ ] Branch protection/required checks cover the tested matrix modes.
- [ ] Release pipelines validate publishing side effects separately.
- [ ] Ownership is assigned for non-thread-safe plugins or flaky tests.

## 20. Conclusion

**A "thread-safe" plugin and a "parallel-safe" build are related but distinct questions.** Maven `-T` schedules modules along the dependency graph; each Mojo's `threadSafe` metadata reflects the author's declaration that the goal supports concurrent execution. Even so, output paths, ports, databases, test forks, and external side effects can still introduce races when goals are marked safe.

~~~text
Clear module dependency graph
              │
              ▼
Check goal-level threadSafe + plugin version
              │
              ▼
Review output dirs / external resources
              │
              ▼
Baseline -T 1 clean verify
              │
              ▼
Parallel -T 2 clean verify + repeat/stress
              │
              ▼
Compare XML reports, side effects, time/failures
              │
              ▼
Roll out CI with monitoring and rollback
~~~

Key takeaways:

- `-T 2` sets reactor concurrency, not a cap on total JVM threads.
- `threadSafe=true` is **goal-level** metadata and does not automatically make shared paths or test fixtures safe.
- Maven's non-thread-safe warning **does not fail builds automatically**, but must be addressed.
- `forkCount` and JUnit parallel settings are separate concurrency layers.
- Use an independent Java 17 reactor with isolated module tests and outputs to study the mechanics.
- **One `BUILD SUCCESS` does not rule out race conditions**: review, compare baselines, repeat runs, and measure reliability.
- When safety cannot be established, keeping the build sequential is the right engineering decision.

## Official Documentation

- Apache Maven — Parallel Builds in Maven 3: https://cwiki.apache.org/confluence/display/MAVEN/Parallel+builds+in+Maven+3
- Apache Maven — Working with Multiple Modules: https://maven.apache.org/guides/mini/guide-multiple-modules.html
- Apache Maven — Build Lifecycle: https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html
- Apache Maven — POM Reference: https://maven.apache.org/pom.html
- Maven Plugin API — Mojo Descriptor and threadSafe: https://maven.apache.org/ref/3.9.9/maven-plugin-api/plugin.html
- Maven Plugin Tools — `@Mojo` Annotation: https://maven.apache.org/plugin-tools/maven-plugin-annotations/apidocs/org/apache/maven/plugins/annotations/Mojo.html
- Maven Compiler Plugin — compile goal: https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html
- Maven Surefire Plugin — test goal: https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html
- Maven Surefire — Fork Options and Parallel Test Execution: https://maven.apache.org/surefire/maven-surefire-plugin/examples/fork-options-and-parallel-execution.html
- Maven Help Plugin — Effective POM: https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html
- JUnit 5 User Guide — Parallel Execution: https://docs.junit.org/current/user-guide/#writing-tests-parallel-execution
