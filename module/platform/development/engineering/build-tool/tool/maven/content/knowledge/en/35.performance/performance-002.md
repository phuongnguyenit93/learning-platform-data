# Distinguishing Startup, Dependency Resolution, and Plugin Execution Costs in Maven

## 1. Lesson Objectives

A common complaint in Java builds is: "Maven is slow." Yet the exact same total duration can stem from completely different causes:

1. **Startup cost:** Maven Wrapper (if used) prepares the Maven distribution, the JVM is created, Maven Core and extensions initialize, and settings/POM/reactor models are read.
2. **Dependency resolution cost:** Maven checks repositories and metadata, downloads parent POMs/BOMs/project dependencies, plugins, and plugin dependencies, and builds dependency/plugin classpaths.
3. **Plugin execution cost:** goals such as `resources:resources`, `compiler:compile`, `surefire:test`, `jar:jar`, and code generators perform their actual work.

These three categories have very different symptoms, diagnostic data, and optimizations. If a build is slow because it downloads artifacts over the network, upgrading `javac` to a newer JDK probably will not help. If it is slow because thousands of integration tests run, "clearing the Maven cache" will only make the build slower.

After this lesson, you will know how to:

- Distinguish **launcher/JVM startup**, **project model preparation**, **artifact resolution**, and **plugin execution**.
- Understand the difference between application dependency JARs, plugin JARs, and plugin dependencies.
- Read Maven logs to recognize downloads/metadata checks, goal starts, and test forks.
- Use `mvn -version`, `validate`, `clean verify`, `-o`, `-ntp`, and an isolated local repository **in the right context**.
- Design cold/warm build measurements and collect wall-clock time on Unix/Linux/macOS and Windows PowerShell.
- Run a complete Java 17 project to observe how the Compiler, Surefire, Resources, and JAR Plugins generate real work.
- Properly compare clean builds, incremental builds, warm caches, empty caches, and intentionally skipped tests.
- Avoid false "optimizations" such as always skipping tests, leaving plugin versions unpinned, or assuming `-T` speeds up every project.
- Produce a verifiable bottleneck report instead of quoting unmeasured seconds.

The examples use **JDK 17+**, Maven 3.9.x, Maven Dependency Plugin 3.8.1, Maven Compiler Plugin 3.13.0, and Surefire Plugin 3.2.5. These versions are chosen so examples are reproducible, **not** as a claim that each is the latest release.

## 2. A Mental Model, Not a Simple Additive Law

You can use an approximate model:

\[
T_{\text{wall}} \approx T_{\text{wrapper/JVM}} + T_{\text{model}} + T_{\text{resolution}} + T_{\text{mojo execution}} + T_{\text{finalization}}
\]

Explanation:

- `T_wall` is the real elapsed time from when the user runs the command until the process exits, measured by an external clock.
- `T_wrapper/JVM` covers the launcher preparing the distribution (when needed) and starting the Java process that runs Maven.
- `T_model` covers reading POMs, parent POMs, activating profiles, model interpolation, reactor projects, and lifecycle planning.
- `T_resolution` covers locating/downloading/reading cached dependencies, plugins, parent/BOM metadata, and constructing classpaths.
- `T_mojo execution` is the time spent executing plugin goals, which may include starting test JVMs or performing their own I/O.
- `T_finalization` covers writing logs, reports, closing streams, and teardown tasks.

**This is an explanatory model, not an exact decomposition available from default logs.** Resolution can occur while Maven builds the model, prepares plugins, or **inside a plugin goal**; in parallel reactors, tasks overlap in time. Therefore, you cannot simply pick three arbitrary numbers and add them up to match wall-clock time.

Distinguish **exclusive time** (time belonging solely to that step) from **inclusive time** (which includes child calls). If a plugin resolves a dependency and then executes, "plugin duration" may already include resolution cost. Counting resolution duration separately again will **double-count**.

## 3. Flow Diagram of a Maven Command

~~~text
User runs ./mvnw -B -ntp clean verify
                 |
                 v
Wrapper script / Maven distribution available?
                 |
          [If missing: download]
                 |
                 v
Start JVM for Maven, load Maven Core/extensions
                 |
                 v
Read settings, POM, parent POM/BOM, profiles
                 |
                 v
Build reactor/lifecycle execution plan
                 |
                 v
Resolve artifacts & plugin dependencies as needed
                 |
                 v
Execute each plugin goal by phase
    clean -> resources -> compiler -> testCompile
           -> surefire -> jar -> verify checks
                 |
                 v
BUILD SUCCESS / BUILD FAILURE
~~~

This is a **linear diagram for learning**. In practice, parent resolution can happen right during model construction, plugin resolution can occur right before executing a goal, and goals can download additional artifacts of their own. In a multi-module parallel build, multiple modules can run concurrently.

**Key takeaway:** "Downloading..." indicates network/repository work, whereas "--- compiler:...:compile ---" indicates Maven is starting a plugin execution. Never treat these two log lines as the same bottleneck.

## 4. Cost #1: Maven/Wrapper/JVM Startup

When you run:

~~~bash
./mvnw -version
~~~

on Unix-like systems, or:

~~~powershell
.\mvnw.cmd -version
~~~

on Windows, the following may happen:

1. Start the wrapper shell script.
2. Check the Maven distribution configured in `.mvn/wrapper/maven-wrapper.properties`.
3. If that Maven version is not in the wrapper cache yet, download the distribution over the network.
4. Run a Java process to print Maven/JDK information.

**A one-time Maven distribution download is not a steady-state startup cost.** If you measure the first-ever Wrapper setup and treat it as a baseline for every build, you have mixed network transfer into launcher startup.

When invoking directly:

~~~bash
mvn -version
~~~

without the Wrapper, the launcher uses the Maven installation already on PATH.

### Factors That Can Affect Startup

- JVM creation time for the current JDK/version/OS.
- `JAVA_HOME` and JVM options (such as heap, agents, extensions).
- Whether the VM/CI runner/container has a cold filesystem cache.
- Core extensions declared in `.mvn/extensions.xml`.
- Filesystem I/O, antivirus/security scanners, or a network-mounted home directory.
- Maven Wrapper bootstrap when the distribution is not yet cached.

**Not everything listed above is fully exercised by `mvn -version`.** The `-version` command mainly prints Maven/JDK details; it does not build a project model or run the POM's Compiler or Surefire plugins. Thus it is only an **estimate of launcher baseline**, not "startup time for the whole Maven project."

## 5. Model-Building Is a Cost Before Plugin Execution

In an actual command such as:

~~~bash
./mvnw -B -ntp -N validate
~~~

Maven reads the current POM, parent, profiles, and settings, and builds the project model. However:

- `-N` means non-recursive: it does not descend into child modules of an aggregator.
- `validate` is an early phase of the default lifecycle; it does **not** compile, test, or package.
- If the POM binds Enforcer or another plugin to `validate`, this command still runs those goals.
- If a parent/BOM or extension is not cached yet, it may trigger resolution/network traffic.
- For projects with complex POMs, model building alone can be significant.

Therefore, `mvn -N validate` is a **relatively lightweight Maven project preparation baseline**, **not a pure JVM startup measurement**.

### Why Do Parent POMs and BOMs Appear Here?

When building the effective model, Maven needs inherited and managed information to define the project. A parent POM may need to be resolved before Maven runs any goal. A BOM imported in `dependencyManagement` may also require resolution during model construction.

If `validate` is slow because Maven is downloading a parent POM or BOM, do not blame Maven Core startup. That is **resolution during model preparation**.

## 6. Cost #2: Dependency Resolution

Maven uses artifact coordinates and repository metadata to determine which files are needed.

A typical dependency:

~~~xml
<dependency>
    <groupId>org.apache.commons</groupId>
    <artifactId>commons-lang3</artifactId>
    <version>3.14.0</version>
</dependency>
~~~

A resolution pass can involve:

1. Determining GAV/type/classifier.
2. Checking `dependencyManagement`, exclusions, scopes, and the transitive graph.
3. Checking the local Maven repository (commonly `~/.m2/repository`).
4. If artifacts/metadata are missing or update policies require it, contacting remote repositories/mirrors.
5. Downloading POMs, JARs, and related artifacts.
6. Verifying checksums/metadata per Maven/repository policy.
7. Assembling classpaths for compile/test/runtime or plugin goals.

**A cached dependency does not necessarily reduce resolution cost to zero.** The resolver still must compute the graph and locate artifact files; only download/network cost typically drops significantly in a warm cache.

## 7. Parents, BOMs, Project Dependencies, and Maven Plugins Differ

| Artifact Type | Purpose | When It Can Appear |
| --- | --- | --- |
| Parent POM | Project model inheritance | Very early during model building |
| BOM POM | Managing dependency versions | When importing `dependencyManagement` |
| Project dependency JAR | Compile/test/runtime classpath | When goals need resolved dependencies |
| Maven plugin JAR | Contains goal/Mojo implementation | When a plugin is prepared/executed |
| Plugin transitive dependencies | Plugin classpath | When creating the plugin realm |
| Test engine/provider JAR | Runs tests, e.g., via Surefire provider | When Surefire prepares/runs tests |
| Code generator tool artifacts | Generates sources/resources | Depends on custom plugin goal |
| Native/external file | Tool outside Maven repositories | Depends on plugin/script |

**Do not confuse** the application's `commons-lang3` with `maven-compiler-plugin` or a JUnit test provider. Even a project with **no direct dependencies** may still need to download Maven Compiler, Surefire, Resources, and JAR Plugins.

## 8. Maven Plugin Resolution Also Consumes Network and Disk

For example, in a POM:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
</plugin>
~~~

Pinning the version tells Maven which plugin artifact is required. On a fresh machine, however:

- The Compiler plugin JAR may not be cached yet.
- Plugin dependencies may need to be downloaded.
- The plugin descriptor must be read.
- The plugin class realm must be built.
- Plugin parameters must be injected from the Maven model.

These steps occur **before or while preparing plugin execution**, and are not `javac` actually compiling source code.

### Why Can Invoking a Goal by Prefix Add Overhead?

~~~bash
mvn dependency:tree
~~~

Maven may have to resolve the plugin prefix/version if it is not fully specified in the effective POM or configuration.

To keep experiments controlled, use the fully qualified goal with a version:

~~~bash
mvn -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:tree
~~~

This removes ambiguity in plugin version resolution, though it **does not eliminate** the cost of downloading plugin JARs and metadata when the local cache is empty.

## 9. Project Dependencies and Plugin Dependencies Are Logically Separate

The Maven local repository stores many types of artifacts together, but they participate in two different classpaths:

- **Project dependency graph** determines the classpath for compiled, tested, and runtime code.
- **Plugin classpath/realm** determines how plugin goals execute.

If Commons Lang is missing, the Compiler Plugin may start successfully yet compilation fails due to a missing project dependency.

If the Compiler Plugin is missing, Maven may fail **before** running the compiler goal, even though Commons Lang is already in the local repo.

When debugging `Could not resolve plugin`, do not waste time editing Java source files. When debugging `Could not resolve dependencies for project`, inspect project GAVs, repositories, and mirrors instead of blindly changing the Compiler Plugin version.

## 10. Local Repository, Remote Repository, and Mirrors

The Maven local repository is typically:

~~~text
~/.m2/repository
~~~

On Windows it is usually under the user profile:

~~~text
C:\Users\<user>\.m2\repository
~~~

This is the common default and can be changed via Maven settings or the CLI. A remote repository can be Maven Central or an organizational Nexus/Artifactory proxy.

**A cold-cache build is slow** if it must fetch many POMs, JARs, and metadata files over the network. A warm-cache build is usually faster, though it still depends on:

- Repository update policies for SNAPSHOT/dynamic versions.
- Disk/SSD speed and antivirus scanning.
- Remote mirror latency or rate limits.
- Plugin artifacts that have never been downloaded before.
- Which profiles/modules are actually selected.
- Network/proxy/TLS handshakes.

**Do not delete the user's entire local repository just to benchmark.** Use a dedicated isolated path for experiments, and leave other caches intact.

## 11. Cold Build Does Not Have Only One Meaning

Distinguish four kinds of "cold":

1. **Cold Maven distribution:** the Wrapper must download the Maven distribution because it is not cached yet.
2. **Cold Maven artifact repository:** `maven.repo.local` is empty, so dependencies/plugins/POMs must be downloaded.
3. **Cold build outputs:** `target/` is empty due to `clean`; Compiler/Surefire must redo the required work.
4. **Cold filesystem/JVM/CI runner:** OS page cache is cold, container/runner is fresh, and JIT code is not reused across processes.

If a report simply says "cold=72s", the reader **does not know which dimension was cold**. Always document which cold dimensions were controlled.

### Valid Comparisons

- First run with an **empty isolated repo** + `clean verify` -> network/artifact resolution may be large.
- Second run with the **same repo** + `clean verify` -> downloads drop, while source/test/package still run.
- Second run with the **same repo** + `verify` (no clean) -> incremental builds may skip some work.
- Same warmed repo + `-o clean verify` -> tests building without remote resolution.

Do not swap these results interchangeably because they change **multiple conditions**.

## 12. Cost #3: Executing Real Plugin Goals

For a Java project with JAR packaging, common goals include:

~~~text
clean:clean
resources:resources
compiler:compile
resources:testResources
compiler:testCompile
surefire:test
jar:jar
~~~

A goal may:

- Read/write many files (Resources).
- Invoke the Java compiler and annotation processors (Compiler).
- Spawn another JVM and run tests (Surefire).
- Compress JAR/ZIP files (JAR Plugin).
- Generate sources (Protobuf/ANTLR/OpenAPI plugins).
- Analyze bytecode, run style/lint checks, SBOM generation, or static analysis.
- Perform its own I/O or network calls depending on plugin logic.

**Goal duration does not depend solely on the number of source files.** For instance, a test waiting on an HTTP timeout can make Surefire take longer than compilation. A code generator fetching schemas over the network can make the `generate-sources` phase slow even when all dependencies are cached.

## 13. Plugin Prefixes in Logs Are Markers, Not Measurements

Illustrative abbreviated log:

~~~text
[INFO] --- resources:3.3.1:resources (default-resources) @ maven-cost-lab ---
[INFO] --- compiler:3.13.0:compile (default-compile) @ maven-cost-lab ---
[INFO] --- resources:3.3.1:testResources (default-testResources) @ maven-cost-lab ---
[INFO] --- compiler:3.13.0:testCompile (default-testCompile) @ maven-cost-lab ---
[INFO] --- surefire:3.2.5:test (default-test) @ maven-cost-lab ---
[INFO] --- jar:3.4.2:jar (default-jar) @ maven-cost-lab ---
[INFO] BUILD SUCCESS
~~~

This is an **illustrative log format**, not a transcript of an actual benchmark run. Each goal line indicates **Maven started** that goal. Without timestamps or duration instrumentation, **you cannot** conclude Compiler took 5s solely from two adjacent goal lines.

Maven normally prints total build time at the end. That figure is useful for comparing identical CLI conditions, but deeper analysis requires measuring wall-clock time outside the process and using proper profiling.

## 14. Surefire Can Spawn Additional JVMs

The Maven Surefire Plugin can fork one or more JVMs for unit tests, depending on `forkCount` and `reuseForks`. The cost of the test phase can include:

1. Resolving the Surefire Plugin, provider, and test classpath.
2. Preparing the forked JVM and command line.
3. New JVM startup and classloading.
4. Initializing the JUnit/TestNG provider.
5. Running test setup, mocks, and application contexts.
6. Executing assertions and integration interactions.
7. Writing reports and waiting for shutdown.

Thus, a build "slow at `surefire:test`" is not necessarily caused by Maven startup or downloads. It may be due to a Spring test context, database container, test order, blocking I/O, or the startup of the **test JVM** itself.

**Distinguish Maven JVM startup from Surefire forked JVM startup.** They are two separate JVMs occurring at different stages.

## 15. Which Command Measures What?

| Command | Primary Work | Does It Measure Pure Startup? |
| --- | --- | --- |
| `./mvnw -version` | Wrapper/launcher/JVM + print version | Not completely; does not build the project |
| `./mvnw -N validate` | Maven project model + validate goals if bound | No; model/resolution may participate |
| `./mvnw clean verify` | Clean + lifecycle compile/test/package/verify | No; measures the entire build |
| `./mvnw -o clean verify` | Build with Maven offline resolution | No; plugin executions still run |
| `./mvnw dependency:go-offline` | Prefetch artifacts per goal | No; it is a plugin goal with its own execution |
| `./mvnw -DskipTests clean package` | Compile/test-compile, skip executing Surefire tests | No; a comparison to estimate test impact |
| `./mvnw -Dmaven.test.skip=true clean package` | Skip compiling and running tests per plugin policy | No; changes substantial work |
| `./mvnw -T 1C clean verify` | Parallel reactor execution where possible | Not an optimization for every single module |

**Remember:** No single standard Maven command directly outputs a clean three-column report of "startup", "resolution", and "execution" for every default goal. You must **design experiments and instrument** if you need trustworthy numbers.

## 16. Creating a Java 17 Project to Practice

We use a standalone Maven project:

~~~text
maven-cost-lab/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/dev/learning/perf/App.java
│   │   └── resources/app.properties
│   └── test/
│       └── java/dev/learning/perf/AppTest.java
└── target/        (created during build)
~~~

The lab has two project dependencies:

- `org.apache.commons:commons-lang3:3.14.0` for compile/runtime.
- `org.junit.jupiter:junit-jupiter:5.11.4` for test.

Required lifecycle plugins have pinned versions. This lets learners observe when Maven downloads dependencies/plugins the first time and when it actually executes goals.

**Do not intentionally insert `Thread.sleep` or network calls into the unit test.** That keeps the benchmark representative of a normal pipeline without an artificial timeout slowing Surefire unnecessarily.

## 17. Complete POM for the Lab

File `pom.xml`:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.learning.perf</groupId>
    <artifactId>maven-cost-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.build.outputTimestamp>2024-01-01T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.14.0</version>
        </dependency>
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
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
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
                <version>3.2.5</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-dependency-plugin</artifactId>
                <version>3.8.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Important configuration points:**

- `release=17` sets the Java language, platform API, and classfile target.
- Commons Lang is in compile scope; JUnit Jupiter is in test scope.
- Clean, Resources, Compiler, Surefire, and JAR Plugin versions are pinned.
- The Dependency Plugin is pinned so running `tree` and `go-offline` does not depend on unpinned version resolution.
- `outputTimestamp` stabilizes archive timestamps in JARs; **it is not a speed optimization**.
- This is a **plain JAR** and does not embed Commons Lang into the main JAR; running `main` via Maven classpath uses the Exec Plugin in a later section.

Different plugin configurations can produce different build times, so only compare runs with the exact same POM, Maven/JDK versions, profiles, and goals.

## 18. Java 17 Source

File `src/main/java/dev/learning/perf/App.java`:

~~~java
package dev.learning.perf;

import java.util.Locale;
import org.apache.commons.lang3.StringUtils;

public final class App {

    private App() {
    }

    public static String message() {
        return "maven-cost:" + StringUtils.upperCase("ready", Locale.ROOT);
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

The code actually uses Commons Lang. `Locale.ROOT` keeps uppercasing independent of the default locale.

**Exact stdout line printed by Java `main`:**

~~~text
maven-cost:READY
~~~

If Commons Lang is missing from the classpath, Java `main` may throw `NoClassDefFoundError` at runtime. That is a runtime dependency/classpath issue and should **not** be misclassified as Maven startup cost.

## 19. JUnit Jupiter Unit Test

File `src/test/java/dev/learning/perf/AppTest.java`:

~~~java
package dev.learning.perf;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {

    @Test
    void rendersStableMessage() {
        assertEquals("maven-cost:READY", App.message());
    }
}
~~~

The Surefire Plugin discovers `AppTest` by standard naming patterns and runs JUnit Jupiter if the environment and plugin dependencies resolve properly.

Lab purpose: a tiny test demonstrates that the Surefire phase still incurs test infrastructure/JVM setup overhead even when the assertion runs instantaneously. **Do not extrapolate** Surefire milliseconds purely from the test count equaling 1.

## 20. Resource File and Resources Plugin

File `src/main/resources/app.properties`:

~~~properties
app.name=maven-cost-lab
app.mode=teaching
~~~

The Resources Plugin processes resource files during the lifecycle and copies them to build outputs such as `target/classes/app.properties`. Even though the file is only two lines, Maven still executes the plugin logic per the lifecycle when the goal is bound.

This illustrates:

- **Resource work** is distinct from compilation.
- With many resources or heavy filtering, copying/I/O can be significant.
- With very small resources, goal invocation/preparation overhead can exceed the actual byte copy.

Do not judge Resources Plugin performance solely by the file size in this lab; production projects may contain thousands of assets or complex filtering.

## 21. Verify the Project Runs Correctly Before Benchmarking

From the project root:

~~~bash
mvn -version
java -version
mvn -B -ntp clean verify
~~~

Expected behavior when plugins/dependencies resolve successfully:

- Compiler compiles `App.java`.
- Resources copies `app.properties`.
- Surefire runs 1 JUnit test successfully.
- JAR Plugin creates `target/maven-cost-lab-1.0.0.jar`.
- Maven finishes with `BUILD SUCCESS`.

**No specific timing output is given** because timings depend on the machine, network/cache, and actual JDK.

To run Java `main` via the Maven project dependency classpath:

~~~bash
mvn -B -ntp org.codehaus.mojo:exec-maven-plugin:3.5.0:java -Dexec.mainClass=dev.learning.perf.App
~~~

Application stdout:

~~~text
maven-cost:READY
~~~

The `exec:java` goal may need to **download the Exec Plugin on its first run**; that is resolution work outside the `verify` lifecycle. Do not use the first invocation of this goal as a measure of "App.java execution speed alone."

## 22. Why Not Use `java -jar` to Benchmark Maven?

The lab's JAR is packaged as a plain JAR without a `Main-Class` in the manifest and without embedding Commons Lang. Thus:

~~~bash
java -jar target/maven-cost-lab-1.0.0.jar
~~~

is not a runnable command under this design.

You can run it with the proper classpath or use the Exec Plugin as shown in section 21. Measuring the `java` launcher and standalone program is **different** from measuring a Maven build.

If a performance test wants to isolate the **javac workload** from Maven, JDK tools can be invoked directly after the Commons Lang JAR is in the local repo. However, that is a **separate experiment**: you must align compiler options, classpaths, annotation processors, and incremental behavior for it to be comparable.

## 23. Measuring Wall-Clock Time on Linux/macOS

If the operating system provides `/usr/bin/time`:

~~~bash
/usr/bin/time -p ./mvnw -B -ntp -N validate
/usr/bin/time -p ./mvnw -B -ntp clean verify
~~~

Example output format of the tool:

~~~text
real  ...
user  ...
sys   ...
~~~

The `...` above is a **placeholder** for the measurement your machine produces, not a fixed expected benchmark.

Explanation:

- `real`: elapsed wall-clock duration, including I/O and network waits.
- `user`: CPU time in user mode.
- `sys`: CPU time in kernel mode.
- `user+sys` can exceed `real` if multiple CPU threads/processes run concurrently, depending on the tool and accounting scope.

Do not draw firm conclusions from `real` in a single run. Run multiple iterations after warm-up and report median/range along with the environment.

### If Maven Wrapper Is Not Present Yet

You can replace `./mvnw` with `mvn`, but record the Maven version used. Practice generating the Wrapper if you want to lock the version:

~~~bash
mvn -N org.apache.maven.plugins:maven-wrapper-plugin:3.3.4:wrapper -Dmaven=3.9.9 -Dtype=only-script
~~~

The Wrapper adds its own launcher and distribution cache steps; when comparing, both cases must use the same invocation style (Wrapper or direct Maven) rather than mixing them arbitrarily.

## 24. Measuring Wall-Clock Time on Windows PowerShell

Use `Stopwatch` to capture both the exit code and elapsed time.

~~~powershell
$watch = [System.Diagnostics.Stopwatch]::StartNew()

& .\mvnw.cmd -B -ntp clean verify
$code = $LASTEXITCODE

$watch.Stop()
Write-Host ("Maven exit code: {0}" -f $code)
Write-Host ("Wall time (seconds): {0:N3}" -f $watch.Elapsed.TotalSeconds)

if ($code -ne 0) {
    throw "Maven build failed; do not use this timing as a successful-build benchmark."
}
~~~

The script invokes Maven once; `-B` enables batch mode and `-ntp` suppresses transfer progress. `Stopwatch` includes launcher, Maven Core, resolution, plugin executions, and finalization.

To measure the validation baseline, replace:

~~~powershell
& .\mvnw.cmd -B -ntp clean verify
~~~

with:

~~~powershell
& .\mvnw.cmd -B -ntp -N validate
~~~

**Do not directly compare 1 run of `validate` with 1 run of `verify` and conclude 100% of the difference is plugin execution**, because they have different resolution graphs and deeper lifecycles may resolve additional plugins.

## 25. Cold and Warm Benchmarks with an Isolated Repository

On Linux/macOS, choose a fresh directory for the experiment (containing no Maven artifacts yet):

~~~bash
mkdir -p /tmp/maven-perf-repo-a
~~~

First run:

~~~bash
/usr/bin/time -p ./mvnw -B -ntp -Dmaven.repo.local=/tmp/maven-perf-repo-a clean verify
~~~

Second run with the **same repository** and **same command**:

~~~bash
/usr/bin/time -p ./mvnw -B -ntp -Dmaven.repo.local=/tmp/maven-perf-repo-a clean verify
~~~

Interpretation:

- The first run may download the parent POM, plugins, plugin dependencies, Commons Lang, JUnit, and metadata from remote repositories.
- The second run finds many artifacts already cached, resulting in fewer network downloads.
- **Both runs include `clean`**, so Compiler/Surefire/JAR still perform build work on the present sources and tests.
- The difference reflects **cold vs. warm repository**, though it is also affected by JVM/OS page cache, remote update policies, and environmental noise.
- Some plugins maintain separate caches outside the Maven repository. Document them if applicable.

**Do not delete `~/.m2/repository`** to run an experiment. Use an isolated repo and clean up only the path you created once the data is no longer needed.

## 26. Windows Benchmark with an Isolated Repository

Choose a separate directory, for example:

~~~powershell
$repo = Join-Path $env:TEMP "maven-perf-repo-a"
New-Item -ItemType Directory -Force -Path $repo | Out-Null

$watch = [System.Diagnostics.Stopwatch]::StartNew()
& .\mvnw.cmd -B -ntp "-Dmaven.repo.local=$repo" clean verify
$exit = $LASTEXITCODE
$watch.Stop()

Write-Host ("Exit={0}; seconds={1:N3}" -f $exit, $watch.Elapsed.TotalSeconds)
~~~

Repeat the **exact same command** with the same `$repo` for the warm-cache case; do not alter JDK, network, profiles, or working directory between the two runs.

Do not assume the second run is always faster: remote snapshot policies, SSD caching, antivirus scanning, or non-deterministic goals can cause results to fluctuate.

## 27. Should You "Turn Off the Network" to Isolate Resolution?

Maven has the option:

~~~bash
./mvnw -B -ntp -o clean verify
~~~

`-o` enables offline mode: Maven will not contact remote repositories to resolve missing artifacts. It does **not**:

- Skip the compile or test phases.
- Turn Maven into a process that needs no classpath.
- Disable network calls initiated by custom plugins, test code, or external tooling.
- Create missing artifacts in the cache.
- Guarantee the build succeeds if the local repository is empty.

Use `-o` after populating the same repository with the same profiles/goals to verify behavior when remote artifact resolution is unnecessary. If an offline build **fails due to a missing artifact or plugin**, that is a **useful diagnostic finding**—do not mask it by skipping parts of the build.

## 28. Prefetching Artifacts with `dependency:go-offline`

The Maven Dependency Plugin provides the goal:

~~~bash
./mvnw -B -ntp org.apache.maven.plugins:maven-dependency-plugin:3.8.1:go-offline
~~~

According to its documentation, this goal attempts to resolve **project dependencies, plugins, report plugins, and their dependencies** based on the project model.

After prefetching:

~~~bash
./mvnw -B -ntp -o clean verify
~~~

may succeed if **every required artifact** is now in the local repository and plugins/scripts require no other remote resources.

**Important limitations:**

- `go-offline` is a plugin goal, so it has **startup, resolution, and execution overhead** of its own.
- Goals or profiles not active during prefetch may require different artifacts.
- Some plugins resolve or download dependencies dynamically during execution; `go-offline` is not guaranteed to cover all such cases.
- Classifiers, OS-specific dependencies, tools, and build extensions can vary by environment.
- With SNAPSHOTs, update policies, metadata, and cache state still matter.
- Therefore, `go-offline BUILD SUCCESS` is **not an absolute guarantee** that every project CI pipeline will run offline.

In CI, prefetch and test offline execution using the **actual active profiles, goals, and module selection** planned, or use a trusted artifact repository proxy/caching setup explicitly.

## 29. `-ntp` and `-q` Only Change Log Output

Maven CLI:

~~~bash
./mvnw -B -ntp clean verify
~~~

- `-B`: batch/non-interactive mode.
- `-ntp`: suppresses download/upload progress bars.

These flags are helpful for clean, comparable CI logs, but **they do not eliminate network resolution**.

If you add:

~~~bash
./mvnw -q clean verify
~~~

`-q` reduces log output further, which can hide which goals ran or whether downloads occurred. Just because logs do not print "Downloading" **does not mean Maven used no network**.

When investigating performance, intentionally keep INFO-level logs or write them to a log file, then compare executions in context.

## 30. `-X` and `-e` Are for Diagnostics, Not Default Benchmarking

When resolution has issues:

~~~bash
./mvnw -B -ntp -X clean verify
~~~

`-X` enables debug logging, which can expose repository selection, plugin classpaths, configurations, and file paths.

When a build fails:

~~~bash
./mvnw -B -ntp -e clean verify
~~~

`-e` displays error stack traces per CLI options.

**Why not use `-X` for formal benchmarks?**

- Debug logging adds substantial I/O and CPU overhead.
- Logs can contain internal repository URLs, local paths, names, or internal details; review before sharing.
- Debug output can skew the timing of the experiment itself.
- It does not automatically sum durations across all work types into an accurate profile.

Run a **separate diagnostic run** with `-X`, then return to normal commands and logging levels when measuring wall-clock time.

## 31. `-U` Can Increase Resolution Work

Maven CLI offers:

~~~bash
./mvnw -B -ntp -U clean verify
~~~

`-U` forces checking for missing releases and updated snapshots on remote repositories per Maven CLI behavior. It is **not** a general speedup switch.

For projects using SNAPSHOTs or uncached dependencies, `-U` can cause Maven to contact remote repositories more often. Therefore, **do not include `-U` in a warm-cache benchmark unless you specifically intend to measure that update policy**.

Record whether `-U` was used for each run. The same project/version with different update-policy flags will not be an apples-to-apples comparison.

## 32. Difference Between a Clean Build and an Incremental Build

The command:

~~~bash
./mvnw -B -ntp clean verify
~~~

normally wipes `target/` before running the lifecycle, so Compiler must rewrite outputs.

The command:

~~~bash
./mvnw -B -ntp verify
~~~

on warm sources and build outputs can leverage incremental behavior (e.g., Compiler Plugin seeing nothing needs recompiling), though many plugins are still invoked and some goals still do work.

**Do not treat the difference between `clean verify` and `verify` as "resolution time."** A large difference may sit in compiler, resources, JAR packaging, or test goals.

When measuring incremental builds, clearly report:

- Whether any source files changed.
- Whether `target/` existed before the command.
- Whether plugins performed incremental checks or always re-ran.
- Whether tests still ran.
- Whether annotation processors/code generators produced new outputs.

## 33. `skipTests` vs. `maven.test.skip`

To estimate the impact of test execution in a project, you can run:

~~~bash
./mvnw -B -ntp clean package -DskipTests
~~~

With Surefire configured as in the example, `skipTests` skips **running unit tests**, while typically still **compiling test sources**.

Contrast with:

~~~bash
./mvnw -B -ntp clean package -Dmaven.test.skip=true
~~~

According to Maven Compiler/Surefire documentation, `maven.test.skip=true` skips **both test compilation and test execution** for plugins that support it.

**Do not use test-skipping commands as release QA results.** These are diagnostic cost-isolation experiments, not substitutes for quality gates.

### Watch Out for Failsafe

In newer Surefire/Failsafe versions, `-DskipTests` may control **only** Surefire unit tests (or both depending on configuration/property), whereas Failsafe integration tests have a dedicated property such as `skipITs`. Behavior depends on versions and configuration. Check which goals actually ran rather than assuming one flag skips every test across the entire reactor.

## 34. A Fair Experiment Matrix

| Case | Command / Condition | What to Observe |
| --- | --- | --- |
| A | Wrapper `-version` when distribution is cached | Relative launcher/JVM baseline |
| B | `-N validate` on a POM with no validate-bound goals | Near-minimal model preparation |
| C | `clean verify` with an **empty** isolated local repo | Cold artifact downloads + plugin work |
| D | Repeated `clean verify` on the **same warmed repo** | Same build work, fewer downloads |
| E | `verify`, keeping `target/` and unchanged sources | Incremental behavior |
| F | `-o clean verify` with a repo holding all needed artifacts | Offline artifact resolution, plugins still run |
| G | `clean package -DskipTests` | Avoids running Surefire unit tests |
| H | `clean package -Dmaven.test.skip=true` | Avoids compiling/running tests per plugin support |
| I | Standalone `dependency:go-offline` | Prefetch goal work, not free |
| J | `-T 1C clean verify` on a multi-module reactor | Benefit/cost of parallel module scheduling |

You do not have to run every case. Pick the cases matching your bottleneck, run each multiple times, and **hold all other variables constant**.

## 35. Recording Benchmark Results Without Fabricating Numbers

A results table should capture:

| Field | Actual Recorded Value |
| --- | --- |
| Project/revision | Git commit or source fingerprint |
| Maven CLI command | Full command and flags |
| Maven version | Output of `./mvnw -version` |
| JDK version/vendor | Version, vendor, path if allowed |
| OS/architecture | Runner type, CPU count, filesystem |
| Repository cache | Cold/warm, isolated repo path |
| Maven Wrapper cache | Cached or first-time download |
| Network/repository | Mirror/proxy/remote policies, no secrets |
| POM/profiles/reactor | Active profiles, modules, goals |
| Build output | Freshly cleaned `target/` or warm |
| Exit code | Must be 0 to count as a successful benchmark |
| Wall time | Seconds from stopwatch/time per run |
| Runs | Repetition count, median, min/max or spread |
| Download log evidence | URL/artifact count/size as permitted |
| Bottleneck hypothesis | Startup/resolution/plugin execution and evidence |

**Never fill in placeholder numbers like 1.2s, 8.3s, or "40% faster"** when no real run has been measured. A methodologically complete table prior to measurement should leave benchmark values blank rather than inventing production-like figures.

## 36. Why Use the Median of Multiple Runs?

Wall-clock timing is noisy:

- CI runners share CPUs with other jobs.
- Machines run antivirus scans or file indexing.
- Network jitter and remote repository latency.
- JIT, OS page cache, and filesystem cache effects.
- Repository server rate limits.
- Plugin test ordering or race conditions.

An anomalous run should not drive an optimization decision. Run, for example, **5 runs under identical conditions** after warm-up when needed:

1. Keep JDK, Maven, POM, and flags fixed.
2. Do not modify files or sources between runs.
3. Choose a clear cache condition.
4. Record both exit code and wall time for every run.
5. Report the **median** (middle value after sorting) along with min/max.
6. If many outliers appear, investigate the environment before concluding.

Also do not arbitrarily drop slow runs just to make numbers look prettier; define any outlier rule before analyzing data.

## 37. Single-Module Projects with `-T`: Usually No Gain

Maven supports:

~~~bash
./mvnw -B -ntp -T 1C clean verify
~~~

In Maven's CLI, `1C` expresses a parallel thread count scaled by the number of CPU cores per the option syntax. Depending on version, scheduler and plugin execution details may vary.

**Key point:** `-T` primarily enables building **independent reactor modules in parallel**. If a project has only **one module**, there are not multiple ready modules to run concurrently, so no magic will make a single `compiler:compile` goal run several times faster.

In multi-module builds:

- The build graph limits concurrency.
- Plugins must be thread-safe for parallel builds to run safely.
- Parallel builds cause interleaved logs that are harder to read.
- RAM, disk I/O, and Maven repository contention can become new bottlenecks.
- Total CPU time across modules can exceed wall-clock time due to concurrency.

Use `-T` after measuring the bottleneck and verifying build/test thread safety—not as a default switch on every repository.

## 38. Maven Daemon (`mvnd`) and Startup Overhead

Apache Maven Daemon (`mvnd`) is a separate tool that keeps a long-lived process running to reduce startup overhead and reuse caches across interactive builds.

Keep these distinctions clear:

- It is not just a flag on the standard Maven CLI.
- It does not automatically fix a plugin goal that is slow due to test or integration work.
- It can differ from standard Maven invocations in environment handling, logging, resource lifecycle, and the bundled Maven Core version.
- When benchmarking, explicitly state `mvnd` vs. `mvn`/`./mvnw` and hot vs. cold daemon state.
- Build results must be verified for compatibility and exact Java/plugin versions.

Do not claim `mvnd` is always faster for one-shot CI jobs or when the main bottleneck is remote downloads; effectiveness depends on the workflow.

## 39. Resolution Failures vs. Plugin Execution Failures

| Log / Error | Likely Category | What to Check |
| --- | --- | --- |
| `Could not resolve dependencies for project` | Project dependency resolution | GAV, repository, network, credentials, checksums |
| `Plugin ... or one of its dependencies could not be resolved` | Plugin resolution | Plugin version, `pluginRepositories`, mirror/cache |
| `Non-resolvable parent POM` | Model/parent resolution | Parent coordinates, `relativePath`, repository |
| `Failed to read artifact descriptor` | POM/metadata resolution | Remote POM, corruption, repo policy |
| `No compiler is provided in this environment` | Plugin execution/toolchain | JDK vs. JRE, `JAVA_HOME` |
| `Compilation failure` | Compiler goal execution | Source/API/compiler options |
| `There are test failures` | Surefire/test execution | Tests, reports, environment |
| `NoClassDefFoundError` in tests | Test classpath/runtime | Missing test/runtime dependency |
| `BUILD SUCCESS` but too slow | Needs dedicated measurement | Caches, plugins, code generation, external I/O |

Errors in the resolution stage can occur before any goal runs. Compile goal errors occur after the compiler plugin and classpath are ready to start.

**Do not look only at the final `BUILD FAILURE` line.** Locate the first failure segment showing the concrete cause and active goal.

## 40. Quick Symptom-Based Diagnostic Workflows

### Scenario A — Slow on a New Machine, Fast on an Old Machine

1. Record Maven Wrapper distribution cache state.
2. Record cold/warm state of the Maven local artifact repository.
3. Inspect `Downloading from ...` and `Downloaded from ...` logs.
4. Check mirrors/proxies, disk speed, and antivirus.
5. Use identical JDK/Maven versions and commands.
6. Compare the first and second runs using the **same `clean verify`**.

Resolution/download is very likely a factor, though you still need data rather than concluding solely from the machine being new.

### Scenario B — Consistently Slow in Surefire

1. Inspect XML test reports in `target/surefire-reports`.
2. Check test counts, test initialization, and per-testcase durations.
3. Check `forkCount`, `reuseForks`, and test JVM flags.
4. Check Testcontainers, DB, and network dependencies.
5. Try `skipTests` as an experiment, then **restore tests** for standard builds.
6. If many suites share setup, optimize test design/lifecycle instead of deleting the Maven cache.

### Scenario C — Compilation Is Slow Without Downloads

1. Inspect the `compiler:compile` goal and logs.
2. Check source file counts and annotation processors.
3. Check incremental vs. clean behavior.
4. Check JDK/compiler flags, memory, and GC.
5. Use compiler-specific profiling when needed.
6. Do not equate "no downloads" with "no resolver work."

### Scenario D — Multi-Module Build Takes a Long Time

1. Draw the reactor dependency graph.
2. Identify which modules lie on the critical path.
3. Check custom goals and thread safety.
4. Test `-T` in a controlled manner if CI/resources allow.
5. Read interleaved logs carefully; use a profiler/timeline if needed.
6. Do not compare the sum of module CPU times against elapsed wall time and claim the numbers contradict.

## 41. Special Case: Plugins That Download External Tools

For example, a code generator might:

- Resolve the Maven plugin JAR.
- Download a separate JDK toolchain or `protoc` binary.
- Fetch remote schemas.
- Generate source files.
- Run the compiler.

If that takes 30 seconds, the breakdown may be:

~~~text
Maven plugin resolve       (repository)
External generator download (plugin-specific network)
Generator execution         (CPU/I/O)
Compiler execution          (CPU)
~~~

This is why the three-tier classification is only an **initial framework**. You need to account for external I/O inside plugins rather than declaring every network call to be Maven dependency resolution.

If a plugin downloads resources from elsewhere, Maven `-o` may not block its network calls; consult that plugin or launcher's documentation.

## 42. Logging to a File for Analysis Without Suppressing Stdout

Maven supports the `-l` option:

~~~bash
./mvnw -B -ntp -l target/build-info.log clean verify
~~~

If the log path is inside `target/` **and** the command runs `clean`, the Maven Clean Plugin may delete the directory containing the log file mid-build. Therefore, when benchmarking and needing persistent logs, place the file **outside `target/`**, for example:

~~~bash
./mvnw -B -ntp -l build-measurement.log clean verify
~~~

After measuring, you can grep goal and transfer lines:

~~~bash
grep -E 'Downloading from|Downloaded from|--- .*:.*:.* @|BUILD SUCCESS|Total time' build-measurement.log
~~~

This is an **information-filtering aid**, not an accurate goal-duration profiler. Maven log formats vary by version, and you must redact secrets or sensitive details before sharing.

**Do not run multiple parallel `-l build-measurement.log` builds writing to the same file.** Give each run its own log path.

## 43. When More Accurate Profiling Is Needed

Wall-time measurements and Maven INFO logs suffice to spot "first run downloaded lots of artifacts," but **cannot** isolate exclusive CPU or I/O for individual methods or plugin goals.

Deeper options depending on need:

- **JDK Flight Recorder (JFR)** or a supported profiler attached to the Maven JVM to inspect CPU, allocations, GC, and thread blocking.
- Custom instrumentation inside plugins or build extensions measuring goal boundaries.
- An approved Maven/CI build scan profiler, if sanctioned by your organization.
- Comparing Surefire outputs/reports to locate test bottlenecks.
- Analyzing network proxy or repository server metrics when remote downloads are suspect.
- OS disk/process telemetry if antivirus or filesystem overhead is the culprit.

When using JFR, remember: Surefire can **fork a separate JVM**, so profiling the Maven JVM **does not automatically** measure the CPU of the forked test JVM. Instrument the right process. Likewise, an external generator executable does not run inside the Maven JVM.

**Do not treat `-X` debug logging as JFR.** It is primarily text logging.

## 44. Optimizations Worth Trying After Identifying the Bottleneck

| If Slow Primarily Because Of... | Evidence-Based Remedy | Caveat |
| --- | --- | --- |
| Wrapper downloading Maven each time | Pin distribution, cache wrapper downloads in CI | Verify checksums; do not share untrusted caches |
| Parent/plugin/dependency downloads | Trusted repository mirror/proxy, artifact caching | Do not disable checksum/policy verification |
| SNAPSHOT metadata checks | Pin releases, review update policies | Do not use stale SNAPSHOTs for releases |
| Disk cache I/O | SSD, fast local filesystem for repo, vetted exclusions per security policy | Do not disable machine protections indiscriminately |
| Compiler goal | Incremental builds, Java source/processor tuning | Clean builds are still needed in release gates |
| Resources goal | Avoid unnecessary filtering, reduce huge file counts | Do not omit resources needed at runtime |
| Surefire/test startup | Optimize test fixtures, controlled fork reuse, test grouping | Must not introduce shared-state test coupling |
| Integration tests | Isolate external services, manage test environments | Do not replace with skipping in releases |
| Multi-module critical path | Controlled `-T`, reduce module coupling | Verify thread-safe plugins and RAM |
| Code generation | Pin/cache tool binaries, incremental generators | Avoid stale generated outputs |
| Log output | `-ntp` and sensible verbosity | Hiding logs does not remove resolver work |

Any valuable optimization must be proven with **before/after runs under identical conditions**, not by intuition.

## 45. Performance Anti-Patterns

### Deleting the Entire Maven Repository

Do not routinely wipe `~/.m2/repository`; it forces repeated cold downloads and can disrupt other projects on the same machine.

### Always Adding `-U`

`-U` is useful when you genuinely need fresh metadata or SNAPSHOT updates, but it can increase remote checks. Do not treat it as a "speedup."

### Always Running CI with `-o`

Offline mode can fail builds whenever an artifact is not cached yet. For release builds, understand repository policies and verify inputs first.

### Always Skipping Tests

`-DskipTests` can shorten an experiment, but does not verify equivalent build quality. Releases require clear test policies.

### Increasing `-T` as High as Possible

A single-module project will not speed up noticeably; in multi-module builds, too many threads can cause RAM, disk, and network contention.

### Benchmarking While Running `-X`

Debug logging alters the workload; it belongs in diagnostics rather than formal benchmarks.

### Comparing Cold and Warm Without Recording Conditions

Concluding "Maven is twice as fast" when one run downloaded 100 dependencies and the other was cached explains nothing about plugin performance.

## 46. When to Fix the POM vs. When to Fix CI

| Evidence | Where to Look First |
| --- | --- |
| Parent/BOM fails to resolve | POM coordinates + settings/mirrors |
| Floating plugin versions | POM `pluginManagement`/`build/plugins` |
| Thousands of small resources | Resources plugin configuration and source layout |
| Compiler recompiles despite unchanged sources | Compiler plugin incremental strategy |
| Surefire forks repeatedly or slowly | Surefire configuration, test design |
| Every CI job starts with an empty repo | CI cache/proxy and isolation policies |
| Runtime JDK differs | Maven Wrapper / JDK toolchains / CI image |
| Slow network to Maven Central | Repository mirror, proxy, organizational network |
| Modules build serially unnecessarily | Reactor graph and `-T` |
| High CPU/GC | JDK memory flags, GC/profiler |

Do not randomly add "optimization" plugins just because a blog post recommended them. Every change must tie to a measured bottleneck and pass regression tests.

## 47. Example Root-Cause Report Without Fabricated Numbers

**Symptom:** "On a fresh CI runner, the first Maven build is slower than the second run."

**Initial hypothesis:** cold artifact cache causes remote downloads.

**Evidence to gather:** Maven/JDK versions; POM/revision; Maven local repo path; `Downloading`/`Downloaded` logs; wall time across 5 cold vs. warm runs; identical `clean verify`, holding network and profiles constant.

**Experiment:** run the same Maven project against an isolated empty repository, then run a second time using that same repository. Compare downloaded artifact count, build success, and wall-clock distribution.

**What can be concluded if evidence aligns:** cold artifact resolution is a contributing factor. Do not claim an exact percentage share without instrumentation.

**Action:** configure a trusted repository proxy and warm caches per CI policy; keep a clean rebuild lane to catch hidden dependencies.

**Post-change verification:** re-run builds in a controlled environment; archive raw measurements rather than relying on "it feels faster."

## 48. Guide to Picking the First Experiment

You can follow these rules:

1. **Long delay before seeing the first goal?** Check Wrapper, Maven/JVM startup, POM/parent/BOM, and plugin resolution.
2. **Lots of `Downloading` from repositories?** Check cache, mirror, network, and repo policies.
3. **Compiler/Surefire goals run long with no downloads?** Check sources, annotation processors, tests, and test forks.
4. **`BUILD SUCCESS`, yet repeated builds remain slow?** Measure clean vs. incremental and test behavior.
5. **Many modules?** Inspect the reactor critical path and parallel execution.
6. **Slow only in CI?** Compare JDK/CPU/disk/cache/settings/profiles between CI and developer machines.
7. **Offline build fails?** Collect the missing artifact/plugin; do not assume Maven itself is broken.
8. **One command runs many goals?** Split into experiments with shared prerequisites to isolate the slow region.
9. **Need exact per-stage numbers?** Add instrumentation, accounting for overlap and JVM forks.

The goal is not "creating many benchmarks," but **designing one decisive experiment capable of refuting or confirming a specific hypothesis**.

## 49. Fair Maven Measurement Checklist

- [ ] Record project revision and POM/parent version.
- [ ] Record Maven/JDK/Wrapper versions.
- [ ] Record OS/CPU/architecture and CI runner context.
- [ ] Record active profiles, modules, and full command.
- [ ] Distinguish `mvn` vs. `./mvnw` and wrapper cache state.
- [ ] Distinguish empty/warm local artifact repo and empty/warm `target`.
- [ ] Do not delete the user's Maven cache.
- [ ] Use `-B -ntp` consistently if clean CI logs are needed.
- [ ] Do not use `-X` in primary benchmarks.
- [ ] Record exit codes; never count a failed build duration as successful throughput.
- [ ] Record wall-clock time for each run; never invent numbers.
- [ ] Run multiple iterations and report median and spread.
- [ ] Compare using identical JDK, network/repository settings, and resource limits.
- [ ] If using `-o`, verify the local cache already has all required artifacts.
- [ ] If using `-U`, explicitly note snapshot/metadata policy.
- [ ] If using `-DskipTests`, do not label the output a quality-gated release build.
- [ ] Do not mix clean and incremental runs in the same benchmark group.
- [ ] Do not mix single-module and multi-module reactor throughput.
- [ ] Distinguish plugin downloads from plugin execution.
- [ ] Distinguish the Maven JVM from Surefire forked JVMs.
- [ ] Verify compiler/test/package goals actually executed.
- [ ] Identify plugins with external network I/O.
- [ ] If using `-T`, account for log interleaving and parallel critical paths.
- [ ] If comparing `mvnd`, record daemon state and do not mix with Maven CLI runs.
- [ ] Do not sum inclusive durations into a fake "breakdown."
- [ ] Keep auditable logs; redact secrets and internal endpoints.
- [ ] After optimizing, re-measure the same workflow and run tests.
- [ ] Never weaken dependency verification or security for speed.
- [ ] Distinguish performance optimization from correctness trade-offs.
- [ ] Report any blockers or caveats of the measurement.

## 50. Self-Check Exercises with Answers

1. **Does "Maven is slow" always mean the Compiler Plugin is slow?**  
   No. It could be the launcher, model building, resolution, tests, or another plugin.

2. **Which cost category does the Wrapper's first-time Maven download belong to?**  
   Bootstrap/distribution download; not Compiler execution.

3. **Does `mvn -version` load and compile the project?**  
   No; it primarily displays Maven/JDK information.

4. **Is `mvn -N validate` pure JVM startup?**  
   No; it includes model/parent resolution and any goals bound to `validate`.

5. **At what stage is a parent POM resolved?**  
   During model construction, potentially before any plugin execution.

6. **Can a BOM import slow a build over the network before compilation?**  
   Yes, when its POM/metadata is not cached yet.

7. **Can a project with zero dependencies still download plugins?**  
   Yes, Maven lifecycle plugins require their artifacts.

8. **Do plugin dependencies share the same graph as project dependencies?**  
   No, plugin realms/classpaths are separate.

9. **Does a warm cache mean resolution CPU time is zero?**  
   No, Maven still computes the graph and looks up local artifacts.

10. **Does `-ntp` turn off downloads?**  
    No, it only hides progress output.

11. **Does `-o` prevent Compiler or Surefire from running?**  
    No, it changes Maven's remote repository resolution mode.

12. **Does `-o` guarantee every plugin stops making external network calls?**  
    No.

13. **Does `go-offline` guarantee every custom build runs offline?**  
    No.

14. **Is `-U` a Maven speedup flag?**  
    No, it forces checking for snapshot and missing-release updates.

15. **Is Maven `-X` good for routine benchmarks?**  
    No, debug logging adds overhead; use it for separate diagnostics.

16. **How does `clean verify` differ from `verify`?**  
    `clean` deletes outputs before the build; `verify` does not automatically delete outputs.

17. **Does `-DskipTests` skip test compilation?**  
    With typical Surefire/Compiler behavior, no; it skips running unit tests.

18. **What does `-Dmaven.test.skip=true` affect?**  
    It skips compiling and running tests per Compiler/Surefire/Failsafe support.

19. **Why not use test skipping in place of release QA?**  
    Because test coverage is lost.

20. **Can Surefire fork a separate JVM?**  
    Yes, depending on configuration.

21. **Does JFR attached only to the Maven JVM measure a forked Surefire JVM?**  
    Not directly; you must instrument the right process.

22. **Does a Maven goal log line automatically give exact duration?**  
    No; it normally only shows when the goal started.

23. **Which number is wall-clock time measured from outside the process?**  
    `real` time or `Stopwatch` elapsed time.

24. **Why can total CPU time exceed wall-clock time?**  
    Parallel tasks/threads can use multiple CPUs simultaneously.

25. **Does `-T 1C` automatically parallelize single-module compilation?**  
    No; reactor parallelism requires independent modules.

26. **Which cost group does Maven Daemon theoretically help most?**  
    Launcher/JVM/Maven startup overhead across repeated runs.

27. **If logs show many JAR downloads, what should be investigated first?**  
    Artifact/plugin resolution and repository cache/network.

28. **What if there are no downloads, yet Surefire is slow?**  
    Inspect tests, forks, and the test environment.

29. **What if Maven runs slowly on a new machine only the first time?**  
    Check distribution, caches, and OS warming before editing the POM.

30. **What line does the lab's Java `main` print?**  
    `maven-cost:READY`.

31. **What is the lab's runtime library?**  
    `org.apache.commons:commons-lang3:3.14.0`.

32. **What is the lab's test library?**  
    `org.junit.jupiter:junit-jupiter:5.11.4`.

33. **What is a preliminary command to measure startup/project preparation?**  
    `./mvnw -B -ntp -N validate`, though do not call it "pure startup."

34. **Does one slow run prove a regression?**  
    No; repeated measurements and controlled variables are required.

35. **Can you add two inclusive stage durations to equal `T_total`?**  
    No, there can be double-counting or overlap.

36. **What is the safe way to test a cold Maven artifact cache?**  
    Use an isolated `-Dmaven.repo.local` without deleting shared repositories.

37. **If an offline run fails because a plugin is missing, what is proven?**  
    The cache lacks coverage for that workflow, not that Compiler is slow.

38. **What is the most important takeaway of this lesson?**  
    Diagnose startup, resolution, and plugin execution **with separate evidence** before optimizing the true bottleneck.

## 51. Official Documentation

- [Apache Maven — Maven CLI Options Reference 3.9.9](https://maven.apache.org/ref/3.9.9/maven-embedder/cli.html): `-B`, `-ntp`, `-o`, `-X`, `-U`, `-N`, `-T`, `-l`.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phases, goals, and execution order.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): transitive dependencies, scopes, mediation.
- [Apache Maven — Guide to Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor order and module dependencies.
- [Apache Maven — Maven Wrapper](https://maven.apache.org/tools/wrapper/): Maven distribution bootstrap and wrapper scripts.
- [Apache Maven — Maven Settings Reference](https://maven.apache.org/settings.html): `localRepository`, mirrors, proxies, profiles, servers.
- [Apache Maven Dependency Plugin — go-offline](https://maven.apache.org/plugins/maven-dependency-plugin/go-offline-mojo.html): prefetch project/plugin/report dependencies.
- [Apache Maven Dependency Plugin — tree](https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html): inspect resolved graph.
- [Apache Maven Compiler Plugin — compile](https://maven.apache.org/plugins/maven-compiler-plugin/compile-mojo.html): compile goal and compiler parameters.
- [Apache Maven Resources Plugin — resources](https://maven.apache.org/plugins/maven-resources-plugin/resources-mojo.html): resource copying/filtering.
- [Apache Maven Surefire Plugin — surefire:test](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html): unit-test goal.
- [Apache Maven Surefire Plugin — Skipping Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skipping-tests.html): `skipTests` vs. `maven.test.skip`.
- [Apache Maven Surefire Plugin — Fork Options](https://maven.apache.org/surefire/maven-surefire-plugin/examples/fork-options-and-parallel-execution.html): `forkCount`/`reuseForks`.
- [Apache Maven JAR Plugin](https://maven.apache.org/plugins/maven-jar-plugin/): artifact packaging.
- [Apache Maven Daemon](https://maven.apache.org/tools/mvnd/): daemon-style Maven workflow.

**Conclusion:** When measuring Maven, isolate **bootstrap/model preparation**, **artifact/plugin resolution**, and **plugin goal execution** as distinct diagnostic hypotheses. `-version`, `validate`, `clean verify`, `-o`, `go-offline`, and test skipping each change a different slice of the workload; no flag automatically produces an exact percentage pie chart for every project. Only optimize after obtaining repeated wall-clock measurements, evidence-backed logs, and a fair comparison.
