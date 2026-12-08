# Maven Daemon and Evaluating Effectiveness in Specific Environments

## 1. Lesson Objectives

**Maven Daemon** (the `mvnd` command) is an Apache tool designed to reduce Maven startup overhead across repeated builds. Instead of spawning a brand-new Maven JVM on every `mvn` invocation and exiting when done, `mvnd` keeps a **long-lived daemon JVM** running, accepting build requests from a client and reusing JVM and plugin state across runs. It also enables **parallel multi-module reactor builds by default** and provides a console UI tailored for parallel output.

**Never conclude "`mvnd` is always X% faster than Maven"** without measuring on your specific source tree, JDK, Maven/plugin versions, CPU/RAM, caches, network, and job type. A developer running `verify` repeatedly in one session can see clear gains, whereas an ephemeral CI container running one build before teardown may gain nothing from JVM warm-up. If `mvnd` runs multi-threaded while `mvn` runs sequentially, the difference may come from **parallelism**, not daemon caching alone.

This lesson focuses on:

1. Daemon JVM mechanics, Maven Core/plugin classloaders, JIT, client/daemon architecture, and parallelism.
2. Installing and configuring `mvnd`, checking status, stopping daemons, memory footprint, and compatibility.
3. Distinguishing `mvnd` from `mvn`, Maven Wrapper `mvnw`, `-T`, `-B`, `-ntp`, build caching, and Maven 4.
4. Measuring **cold start, warm incremental, repeated clean builds, parallel reactor, and CPU/RAM** without bias.
5. A Java 17 multi-module Maven reactor lab with complete sources/tests, expected outputs, and a multi-run benchmark harness using `System.nanoTime`.
6. Analyzing measurements, deciding between workstations/IDEs/CI, and managing risks around memory, plugin thread safety, shared daemons, and secret isolation.
7. Troubleshooting, practice exercises, and a decision checklist.

Official documentation: [Apache Maven Daemon](https://maven.apache.org/tools/mvnd.html), [Apache Maven Daemon GitHub](https://github.com/apache/maven-mvnd), and [Apache Maven Downloads](https://maven.apache.org/download.cgi).

## 2. How Standard Maven and `mvnd` Execute Differently

### 2.1. Standard Maven CLI

A command:

```bash
mvn -B -ntp clean verify
```

typically performs:

```text
Shell/CI
  |
  +-- Java launcher starts a new Maven JVM
  |
  +-- Initialize Maven Core, classloaders, extensions/plugin environment
  |
  +-- Read POM/settings, resolve model and dependencies/plugins
  |
  +-- Execute lifecycle goals
  |
  +-- Maven process exits
```

On every `mvn` invocation, JVM/Maven startup and JIT warm-up happen all over again. **Downloaded artifacts in `~/.m2/repository` are still cached** between standard Maven runs; never compare `mvnd` against `mvn` running without a local cache and credit the whole gap to the daemon.

### 2.2. Maven Daemon

The corresponding command:

```bash
mvnd -B -ntp clean verify
```

uses this architecture:

```text
Native mvnd client / Java client fallback
  |
  +-- look for a compatible idle daemon
  |       |
  |       +-- found: send build request
  |       |
  |       +-- none found: launch a new daemon JVM
  |
  +-- daemon JVM executes Maven build
  |       |
  |       +-- retains Maven Core / plugin classloaders
  |       +-- retains JIT-optimized code
  |       +-- stays alive to serve subsequent builds
  |       +-- can use parallel multi-module reactor
  |
  +-- client receives logs/results/exit status
  |
  +-- daemon may remain alive after build finishes
```

Technical benefits described in the project documentation:
- **JVM reuse:** avoids cold-starting a build JVM for each request.
- **Plugin classloader reuse:** reduces overhead of reading/parsing plugin classes and JARs; the project notes SNAPSHOT plugin versions are not cached this way.
- **JIT reuse:** JIT-compiled Maven Core, plugin, and JDK code carries over to subsequent builds.
- **Native client:** supported platforms ship a GraalVM native-image client launcher with lighter startup than a Java client.
- **Default parallel reactor:** uses multiple CPU cores to build independent modules concurrently.
- **Parallel-friendly console output:** renders per-module progress and aggregates logs; log order can differ from standard Maven.

This is an **overhead optimization**, not a magical way to make Java code "compile inherently faster" in every project. A build spending 8 minutes in integration tests or network downloads sees far smaller percentage gains than a small build dominated by Maven startup.

### 2.3. Reuse Is Not Skipping Tests

Running `mvnd verify` **does not skip the compiler, tests, plugins, or Maven lifecycle**. Unless configured to skip, goals and tests still run normally; the daemon preserves runtime/JIT state, never turning `verify` into a secret cached pass.

Distinguish clearly:
- **Maven local repository cache:** JAR/POM files saved on disk.
- **`mvnd` daemon state/cache:** Maven JVM, plugin classloaders, JIT code, and runtime metadata.
- **Incremental compilation:** compiler/plugins skipping unchanged sources.
- **Build cache extension:** a separate mechanism reusing goal outputs keyed by input checksums.
- **OS filesystem cache:** OS-managed disk block caching.

In benchmarks, every layer can contribute; never misattribute the source of speedup.

## 3. `mvnd` vs. Maven Wrapper, Maven 4, and `-T`

| Aspect | `mvn` | `./mvnw` | `mvnd` |
| --- | --- | --- | --- |
| Maven distribution | Installed Maven on PATH | Version pinned by Wrapper properties | Maven Core bundled inside `mvnd` distribution |
| JVM running Maven | New JVM per invocation | Same as standard Maven after bootstrap | Long-lived daemon JVM reused across builds |
| Default reactor parallelism | Sequential | Same as standard Maven | **Parallel across CPU cores by default** |
| CLI | Maven options | Maven options | Maven options + `mvnd`-specific options |
| JDK | Provided by machine/CI | Provided by machine/CI | **Java 17+ for daemon per `mvnd` docs** |
| Local repository | Yes | Yes | Yes, preserves standard Maven cache semantics |
| Ephemeral CI usage | Solid baseline | Solid reproducible tool bootstrap | Use only after benchmarking and trust review |
| Committed to Git | POM and source | Adds `mvnw`/`mvnw.cmd`/properties | No checked-in launcher by default; must provision `mvnd` |

**Wrapper does not invoke `mvnd` automatically.** Having `mvnw` pin a Maven version in a repository does not mean `mvnd` uses that exact Maven Core version. `mvnd` ships independently, **bundles Maven**, and follows its own release line. Record actual outputs of `mvn --version`, `./mvnw --version`, and `mvnd --version` so you never compare mismatched core/toolchains and blame the daemon.

Per Apache's downloads page at the time of writing, **mvnd 1.0.6 (release)** and **mvnd 2.0.0-rc-3 (preview)** exist. Preview builds should not automatically serve as production baselines. Check the official downloads page when deploying rather than treating these versions as permanently latest. Apache `mvnd` 1.x aligns with Maven 3.x; 2.x targets Maven 4.x. **Never infer exact bundled Maven Core patch versions from the `mvnd` version number**—check the installed runtime.

### 3.1. `mvn -T` Is Not a Daemon

Standard Maven also supports parallel reactors:

```bash
mvn -B -ntp -T 4 clean verify
```

That builds independent modules concurrently, yet **every standard Maven invocation still starts a fresh JVM**. By contrast, `mvnd` both runs modules in parallel **and** reuses the daemon. Therefore measure:
- `mvn -T1` vs. `mvnd -T1` to isolate JVM reuse.
- `mvn` with explicit parallelism vs. `mvnd` default for **real-world throughput**, noting thread counts clearly.
- Never call sequential `mvn` vs. multi-threaded `mvnd` an "apples-to-apples daemon benchmark."

### 3.2. Default Thread Count of `mvnd`

Per the Apache Maven Daemon README, `mvnd`'s default parallelism is:

```java
Math.max(Runtime.getRuntime().availableProcessors() - 1, 1)
```

Container CPU quotas can differ from physical core counts; `availableProcessors()` depends on JVM/OS/cgroup configuration. For projects not safe for parallel builds, pass:

```bash
mvnd -T1 -B -ntp clean verify
```

to run sequentially. In CI benchmarks isolating speedup causes, **start both at `-T1`**, then add parallel runs to measure CPU and resource limits. `mvnd` docs also document `-1`/`--serial` for behavior closer to standard Maven (single-threaded, unbuffered), while `-T1` explicitly fixes the build thread count during benchmarking.

### 3.3. Dependent Modules Cannot All Run in Parallel

Given a reactor:

```text
root (pom)
  +-- math-core (jar) -----+
  |                       |
  +-- text-tools (jar) ---+-- task-app (jar)
```

`math-core` and `text-tools` are independent and can build simultaneously. `task-app` must wait for both. When modules form long dependency chains, **parallel speedup is capped by the critical path** regardless of CPU count. Never use raw module count as a proxy for parallelism.

## 4. Installing `mvnd` and Checking the Environment

### 4.1. Requirements

- Java/JDK **17 or newer** for the `mvnd` daemon per project docs; application targets can differ via toolchains/compiler flags.
- `mvnd` binary distribution matching your OS and architecture.
- Permissions to run the client executable, spawn a daemon process, use the local storage/registry, and fetch dependencies/plugins from approved repositories.
- Sufficient RAM for the daemon JVM, Maven/plugins, and forked test JVMs.
- OS/cgroup/CI policy permitting long-lived background processes if reuse is desired.

**Not every platform has a native client.** Apache `mvnd` supplies native clients for select platforms; fallback launchers `mvnd.sh` on Unix or `mvnd.cmd` on Windows launch a Java client where no native image is available. Check the supported platforms table in the exact release's README. Never download a mismatched architecture binary or work around mismatches by disabling OS protections.

### 4.2. Manual Download from Apache

Visit [Apache Maven Downloads](https://maven.apache.org/download.cgi) and pick an **approved Maven Daemon release** for your OS/architecture. Then:
1. Download the ZIP/tar.gz from the official Apache distribution link.
2. Verify SHA-512 checksum and signature against trusted `KEYS` per Apache instructions.
3. Extract into an authorized tools directory without overwriting your existing Maven install.
4. Add `mvnd`'s `bin` directory to `PATH` for the benchmark terminal/session.
5. Provision JDK 17+ and verify `JAVA_HOME` if needed.
6. Run `mvnd --version` and `mvnd --help`.
7. Verify repository settings/mirrors and local cache before measuring.

**This is a manual procedure**, without invented download URLs or unverified checksums. Windows users may need the matching Microsoft Visual C++ runtime for the native client. The project also supports SDKMAN!, Homebrew, and other package managers when approved by your organization.

SDKMAN! example where supported:

```bash
sdk install mvnd
mvnd --version
```

SDKMAN! picks the package manager's current default release; for reproducible benchmarks, pin the `mvnd` release and record its version in run metadata. Never compare one machine that auto-upgraded `mvnd` against another running an older version without noting the difference.

### 4.3. Checking Versions and Daemon State

```bash
java -version
mvn --version
mvnd --version
mvnd --status
mvnd --help
```

- `--version`: confirms actual `mvnd` distribution, bundled Maven Core, and JDK.
- `--status`: lists active daemons, states, and IDs in the `mvnd` registry.
- `--help`: verifies supported flags for that exact version.
- `--stop`: stops **all daemon instances in that registry**, not just the current project's daemon.

**Never run `mvnd --stop` on a shared machine while teammates are building.** For cold-start experiments, use a dedicated machine/runner or coordinate with the team to confirm no other sessions are active.

### 4.4. Do Not Confuse Shutdown with `clean`

`mvnd --stop` terminates daemons, discarding warm JVM state for the next run; it **does not delete** the local Maven repository, Maven distribution, project `target`, or test artifacts. `mvn clean` deletes `target` outputs via Clean Plugin, **without cooling down the JVM daemon**.

When talking about a "cold build," distinguish:
- **Cold daemon:** no compatible daemon running beforehand.
- **Cold project:** `target` absent or freshly cleaned.
- **Cold dependency cache:** local repository missing plugins/dependencies.
- **Cold OS cache:** cold filesystem buffers.

Never collapse all four states into one vague term.

## 5. Configuring `mvnd`, Memory, and Isolation

### 5.1. Properties Files

Per the `mvnd` README, configuration is read from locations such as:
- Path set by `MVND_PROPERTIES_PATH` env var or `mvnd.propertiesPath` system property.
- `[PROJECT_HOME]/.mvn/mvnd.properties`.
- `[USER_HOME]/.m2/mvnd.properties`.
- `[MVND_HOME]/conf/mvnd.properties`.

**Do not guess file precedence solely from list order** when multiple files define the same key; check the docs and actual effective behavior for your installed `mvnd` release. Avoid duplicate conflicting entries.

An illustrative config for a **benchmark workstation with ample RAM**, not a universal default for every laptop:

```properties
# ~/.m2/mvnd.properties or .mvn/mvnd.properties
mvnd.maxHeapSize = 2G
mvnd.idleTimeout = 30 minutes
mvnd.minThreads = 1
```

Duration units and syntax follow `mvnd` properties conventions; verify against the parser/config of your **installed version** and never ignore invalid-property errors silently. Increasing `maxHeapSize` does not guarantee faster builds: it can expand memory footprint and GC overhead, especially on RAM-capped CI runners.

### 5.2. Thread Counts and Resource Limits

In a parallel reactor, alongside build threads you also have:
- The Maven daemon JVM.
- Surefire/Failsafe forked JVMs.
- Java compiler and annotation processors.
- Network download threads.
- Native processes: Node, Docker, databases, code generators.
- OS filesystem cache and container overhead.

For example, a 2-vCPU / 4 GiB RAM runner should not default to 8 parallel build threads and a 4 GiB daemon heap, or memory will exhaust immediately. Check:
1. `availableProcessors()` seen by the JVM.
2. `-T1` or `-T2` to establish baselines.
3. Surefire fork count and test process memory.
4. Peak RSS of the daemon **plus all child processes**.
5. Container OOM-kill events, GC pauses, and CPU throttling.
6. Throughput when concurrent jobs share the CI runner.

### 5.3. When JVM Configuration Changes

A daemon may be considered incompatible—prompting `mvnd` to launch another daemon—whenever certain **discriminating environment/config properties** change. Thus:
- Do not assume editing `JAVA_HOME` or heap automatically updates an already-running daemon.
- After changing JDK, secret configs, plugins/extensions, or `mvnd` distribution, inspect `mvnd --status` and daemon properties.
- On an isolated test machine, stop the daemon and re-run to verify changes; never do a global stop on shared runners.
- Do not assume every environment variable triggers a fresh daemon.

### 5.4. Daemons Outliving Builds: Trust-Boundary Risks

Long-lived daemons reuse the JVM across builds. Maven plugins run **arbitrary code inside the build process**, able to read environment variables, filesystem, system properties, and network. In shared CI running jobs from multiple users or PRs, reusing daemons across different trust levels requires strict scrutiny.

Best practices:
- **Never share a daemon between untrusted PRs and release jobs holding secrets.**
- Isolate by OS user, container, runner, workspace, and trust boundary.
- Keep signing keys and tokens out of POMs, committed `mvnd.properties`, and debug logs.
- Stop daemons at the end of isolated ephemeral jobs if infrastructure demands teardown (though this eliminates reuse).
- Pin plugins, build extensions, and dependency sources.
- Watch for memory leaks or stateful plugin bugs; if builds turn non-deterministic, cross-check with standard Maven CLI and a fresh daemon.
- Never treat `mvnd` as a sandbox: it imposes no security boundary on plugin code.

## 6. Benchmarking `mvnd` Properly: What to Measure

**The question to answer is:** "For this exact project and hardware, which workflows get faster and by how much, are results repeatable, and what do they cost in CPU, RAM, and build reliability?"

Not "how much faster someone on the internet claimed `mvnd` is over Maven." Benchmark **your team's actual workflows**.

### 6.1. Scenario Matrix

| Scenario | Maven CLI | `mvnd` | Purpose |
| --- | --- | --- | --- |
| One-shot, cold daemon | `mvn -T1 clean verify` | `mvnd -T1 clean verify` from clean daemon state | Startup overhead |
| Warm incremental | `mvn -T1 verify` | `mvnd -T1 verify` with warm daemon | JVM/plugin reuse |
| Repeated clean builds | `mvn -T1 clean verify` | `mvnd -T1 clean verify` with warm daemon | Does it still help when recompiling? |
| Parallel throughput | `mvn -T N clean verify` | `mvnd -T N clean verify` | Isolate parallel thread impact |
| Realistic defaults | Team's `mvn`/`mvnw` command | Team's `mvnd` command | Day-to-day experience, noting thread counts |
| Ephemeral CI | Single-build Maven job | Job installing and running `mvnd` once | Does it pay back provisioning/daemon cost? |
| Persistent CI | Multiple jobs in one trust boundary | Reusing compatible daemon across builds | Amortizes startup, provided security holds |

**Never run real CI `deploy`, `sign`, or `release` jobs as benchmarks.** Use `verify` or `clean verify` with no side effects outside the workspace and tests. If test suites mutate DBs/files/network, isolate the test environment.

### 6.2. Variables to Hold Constant

- Same Git commit/tag, source tree, POM, and active profiles.
- Same JDK version, vendor, and architecture for Maven/`mvnd` processes.
- Maven Core and plugin versions **as close as possible**; since `mvnd` bundles Maven, explicitly document any Core version difference.
- Same Maven local repository and approved remote repositories; prefetch dependencies before warm runs.
- Same CPU/memory limits with no heavy competing background tasks.
- Same `-B`, `-ntp`, and `-T1` when isolating the daemon effect.
- Same tests, compiler flags, fork counts, and environment variables.
- Same `target` state (incremental `verify` vs. `clean`).
- **Alternate execution order** instead of running 10 Maven runs followed by 10 `mvnd` runs.
- Never rely on a single run or include uncontrolled network downloads.
- Record timestamps, versions, and machine specs.
- Verify exit codes and test reports; never count a failed run as "fast."

**Most critical rule:** `mvnd` defaults to parallel modules while `mvn` defaults to sequential. To isolate daemon overhead, force both to `-T1`. To measure real-world throughput, run both in parallel with identical thread caps.

### 6.3. Honest Cold-Start Measurement

On a **dedicated test machine** with dependencies already prefetched, an illustrative sequence:

```bash
mvnd --status
mvnd --stop
mvnd --status
mvnd -B -ntp -T1 clean verify
```

The first invocation pays daemon initialization cost. Note that `--stop` kills only the daemon—it **does not make the local repository or OS filesystem cache cold**. Standard Maven CLI always pays cold JVM startup; record launcher/downloader setup separately if comparing bootstrap.

**Never put `mvnd --stop` inside a shared benchmark script on a multi-user host**, as it interrupts other people's builds. On disposable CI runners, controlled setup/teardown works cleanly.

### 6.4. Warm-Up and Sample Count

Recommended protocol for warm benchmarks:
1. Run a baseline on the target source tree and confirm all tests pass.
2. Run **2 warm-up runs per tool** (more if JIT/OS caches remain noisy).
3. Measure at least **7 runs** per tool; noisy projects may need 15-30.
4. Alternate order across pairs to eliminate ordering bias.
5. Record elapsed wall time, exit code, and CPU/RSS/GC if collected.
6. Compute **median** and spread (min/max or p90).
7. Inspect RAM usage while the daemon sits **idle between builds**.
8. Repeat on different hardware or times of day before standardizing team-wide.

Using only Maven's internal `Total time` omits client startup, log handling, and pre-Maven overhead. For "how long does a developer wait?", **wall-clock from process start to process exit** is the right metric. To inspect lifecycle internals separately, collect goal/plugin profiling data as well.

### 6.5. Formulas

Suppose:
- Median `mvn` is `T_mvn` seconds.
- Median `mvnd` is `T_mvnd` seconds.

Percentage time reduction:

```text
time_reduction_% = 100 * (T_mvn - T_mvnd) / T_mvn
speedup_x        = T_mvn / T_mvnd
```

**Purely hypothetical numbers for practicing the formula:**

```text
mvn median   = 12.0 s
mvnd median  =  9.0 s
time reduced = 25.0 %
speedup      = 1.33 x
```

This is **not an actual benchmark** and never proves `mvnd` wins by 25% on any arbitrary project. If `mvnd` is slower, `time_reduction_%` is negative—report it honestly without discarding samples.

### 6.6. Why Median Beats a Single Run

Builds exhibit outliers from JIT, GC, OS scheduling, antivirus, filesystem caches, CI network spikes, and test JVM startup. The median resists occasional slow spikes, though you should always report **sample count, warm-ups, min/max, and test failure count**. For CI latency SLAs, p90/p95 helps too; for developer inner loops, median plus daily build frequency shows actual time saved.

## 7. Multi-Module Java 17 Maven Lab, Runnable from Scratch

The lab has **three modules**:
- `math-core`: counts primes over a small range.
- `text-tools`: normalizes tags using `Locale.ROOT`.
- `task-app`: uses both modules to print a summary line.

`math-core` and `text-tools` are independent branches **eligible to run in parallel**; `task-app` depends on both. Code is intentionally concise to highlight startup overhead without inserting fake sleeps that distort speedup meaning.

**The Java app embeds no network calls or API credentials.** On the first Maven run, Maven downloads JUnit and plugins per `settings.xml`/mirrors from an approved repository. You can also run `javac` directly to verify logic before downloading plugins.

### 7.1. Directory Tree

```text
mvnd-performance-lab/
├── pom.xml
├── math-core/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/training/perf/math/PrimeCounter.java
│       └── test/java/dev/training/perf/math/PrimeCounterTest.java
├── text-tools/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/training/perf/text/TextTag.java
│       └── test/java/dev/training/perf/text/TextTagTest.java
├── task-app/
│   ├── pom.xml
│   └── src/
│       ├── main/java/dev/training/perf/app/App.java
│       └── test/java/dev/training/perf/app/AppTest.java
└── bench/
    └── BuildBench.java
```

Prerequisites:
- JDK 17+ to compile and run Java examples.
- Apache Maven 3.x for baseline `mvn` runs (record exact version).
- An approved `mvnd` release installed separately running on JDK 17+.
- Network or trusted cache for plugins and JUnit when uncached.
- Isolated workspace; never benchmark against production release repositories or Docker/deploy pipelines.
- When comparing Maven and `mvnd`, record the bundled Maven Core version inside `mvnd` to spot differences.

### 7.2. Creating Directories on Unix

```bash
mkdir -p mvnd-performance-lab/math-core/src/main/java/dev/training/perf/math
mkdir -p mvnd-performance-lab/math-core/src/test/java/dev/training/perf/math
mkdir -p mvnd-performance-lab/text-tools/src/main/java/dev/training/perf/text
mkdir -p mvnd-performance-lab/text-tools/src/test/java/dev/training/perf/text
mkdir -p mvnd-performance-lab/task-app/src/main/java/dev/training/perf/app
mkdir -p mvnd-performance-lab/task-app/src/test/java/dev/training/perf/app
mkdir -p mvnd-performance-lab/bench
cd mvnd-performance-lab
```

Windows PowerShell:

```powershell
$root = "mvnd-performance-lab"
$dirs = @(
    "math-core/src/main/java/dev/training/perf/math",
    "math-core/src/test/java/dev/training/perf/math",
    "text-tools/src/main/java/dev/training/perf/text",
    "text-tools/src/test/java/dev/training/perf/text",
    "task-app/src/main/java/dev/training/perf/app",
    "task-app/src/test/java/dev/training/perf/app",
    "bench"
)
foreach ($d in $dirs) {
    New-Item -ItemType Directory -Force -Path "$root/$d" | Out-Null
}
Set-Location $root
```

Create the files below with **their exact names and paths**. These commands do not generate sources automatically; save the contents below.

### 7.3. Root Aggregator POM: `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>dev.training.perf</groupId>
    <artifactId>mvnd-performance-lab</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>math-core</module>
        <module>text-tools</module>
        <module>task-app</module>
    </modules>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
        <project.build.outputTimestamp>2026-11-10T00:00:00Z</project.build.outputTimestamp>
    </properties>

    <build>
        <pluginManagement>
            <plugins>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-compiler-plugin</artifactId>
                    <version>3.14.1</version>
                </plugin>
                <plugin>
                    <groupId>org.apache.maven.plugins</groupId>
                    <artifactId>maven-surefire-plugin</artifactId>
                    <version>3.6.1</version>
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
```

Explanation:
- Root uses `packaging=pom` as the reactor aggregator.
- `math-core` and `text-tools` are independent; `task-app` depends on both, so the Maven graph enforces proper order.
- `pluginManagement` pins versions for lifecycle-bound compiler, test, and JAR plugins even without listing them in child POMs.
- Java target 17; JUnit used for tests.
- `outputTimestamp` helps compatible plugins emit reproducible archive timestamps, without guaranteeing identical hashes on every machine.
- Never use `-DskipTests` or `-fn` in benchmarks.
- Deployment is unconfigured; the lab runs `verify` only.

### 7.4. `math-core/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.training.perf</groupId>
        <artifactId>mvnd-performance-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>math-core</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

### 7.5. `text-tools/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.training.perf</groupId>
        <artifactId>mvnd-performance-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>text-tools</artifactId>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
```

### 7.6. `task-app/pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>dev.training.perf</groupId>
        <artifactId>mvnd-performance-lab</artifactId>
        <version>1.0.0</version>
        <relativePath>../pom.xml</relativePath>
    </parent>
    <artifactId>task-app</artifactId>

    <dependencies>
        <dependency>
            <groupId>dev.training.perf</groupId>
            <artifactId>math-core</artifactId>
            <version>${project.version}</version>
        </dependency>
        <dependency>
            <groupId>dev.training.perf</groupId>
            <artifactId>text-tools</artifactId>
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
```

When running `mvn verify` or `mvnd verify` from the root, the reactor resolves sibling artifacts at matching GAV versions without needing `mvn install` per module beforehand. **Never run `task-app` standalone against a clean local repo lacking internal dependencies**; use the root reactor or `-pl :task-app -am`.

### 7.7. Java Source: `PrimeCounter.java`

File `math-core/src/main/java/dev/training/perf/math/PrimeCounter.java`:

```java
package dev.training.perf.math;

public final class PrimeCounter {

    private PrimeCounter() {
    }

    public static int countUpTo(int maximum) {
        if (maximum < 2) {
            return 0;
        }
        if (maximum > 100_000) {
            throw new IllegalArgumentException("demo maximum is 100000");
        }

        int count = 0;
        for (int candidate = 2; candidate <= maximum; candidate++) {
            boolean prime = true;
            for (int divisor = 2;
                    divisor <= candidate / divisor;
                    divisor++) {
                if (candidate % divisor == 0) {
                    prime = false;
                    break;
                }
            }
            if (prime) {
                count++;
            }
        }
        return count;
    }
}
```

The `100_000` cap keeps the demo small rather than serving as a production-optimized sieve. `candidate / divisor` avoids `divisor * divisor` overflow; results on these small inputs are deterministic. **Never insert `Thread.sleep` to artificially inflate tests and "prove" `mvnd` is faster**—that measures pointless waiting.

### 7.8. Java Tests: `PrimeCounterTest.java`

File `math-core/src/test/java/dev/training/perf/math/PrimeCounterTest.java`:

```java
package dev.training.perf.math;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PrimeCounterTest {

    @Test
    void countsPrimesUpToThirty() {
        assertEquals(10, PrimeCounter.countUpTo(30));
    }

    @Test
    void numbersBelowTwoHaveNoPrimes() {
        assertEquals(0, PrimeCounter.countUpTo(-5));
        assertEquals(0, PrimeCounter.countUpTo(1));
    }

    @Test
    void countsPrimesUpToOneHundred() {
        assertEquals(25, PrimeCounter.countUpTo(100));
    }
}
```

There are **3 tests** in `math-core`.

### 7.9. Java Source: `TextTag.java`

File `text-tools/src/main/java/dev/training/perf/text/TextTag.java`:

```java
package dev.training.perf.text;

import java.util.Locale;

public final class TextTag {

    private TextTag() {
    }

    public static String normalize(String input) {
        if (input == null || input.isBlank()) {
            throw new IllegalArgumentException("tag is required");
        }
        return input.strip().toLowerCase(Locale.ROOT);
    }
}
```

`Locale.ROOT` keeps normalization independent of host language/region settings. Using locale-sensitive `toLowerCase()` can vary outputs across environments.

### 7.10. Java Tests: `TextTagTest.java`

File `text-tools/src/test/java/dev/training/perf/text/TextTagTest.java`:

```java
package dev.training.perf.text;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TextTagTest {

    @Test
    void normalizesTrimAndCase() {
        assertEquals("maven", TextTag.normalize("  MAVEN  "));
    }

    @Test
    void rejectsBlank() {
        assertThrows(IllegalArgumentException.class,
            () -> TextTag.normalize(" \t "));
    }
}
```

There are **2 tests** in `text-tools`.

### 7.11. Java Application: `App.java`

File `task-app/src/main/java/dev/training/perf/app/App.java`:

```java
package dev.training.perf.app;

import dev.training.perf.math.PrimeCounter;
import dev.training.perf.text.TextTag;

public final class App {

    private App() {
    }

    public static String summary() {
        return "primes=" + PrimeCounter.countUpTo(30)
            + ";tag=" + TextTag.normalize("  MAVEN  ");
    }

    public static void main(String[] args) {
        System.out.println(summary());
    }
}
```

After a successful build, **exact stdout of the Java application**:

```text
primes=10;tag=maven
```

This excludes Maven console output; Maven prints lifecycle phases, test logs, and `Total time` depending on version and settings.

### 7.12. Java Tests: `AppTest.java`

File `task-app/src/test/java/dev/training/perf/app/AppTest.java`:

```java
package dev.training.perf.app;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {

    @Test
    void summaryCombinesBothModules() {
        assertEquals("primes=10;tag=maven", App.summary());
    }
}
```

There is **1 test** in `task-app`. Reactor total: **3 + 2 + 1 = 6 JUnit Jupiter tests**. The `pom`-packaged parent has no tests.

### 7.13. Baseline Build with Maven

From the lab root:

```bash
java -version
mvn --version
mvn -B -ntp -T1 clean verify
```

With working network/cache and JDK, Maven runs the tests and produces:
- `math-core/target/math-core-1.0.0.jar`.
- `text-tools/target/text-tools-1.0.0.jar`.
- `task-app/target/task-app-1.0.0.jar`.

Surefire test totals across written classes:
- `math-core`: 3 tests.
- `text-tools`: 2 tests.
- `task-app`: 1 test.
- Total: **6 tests, 0 failures, 0 errors, 0 skipped** when the lab runs cleanly.

**Do not expect Maven to print one combined "Tests run: 6" summary**, as Surefire normally summarizes per module. Inspect XML reports under `*/target/surefire-reports` to verify the total. Never trust `BUILD SUCCESS` alone if test-skip flags lurk in the environment.

### 7.14. Equivalent Build with `mvnd`

```bash
mvnd --version
mvnd -B -ntp -T1 clean verify
```

When both commands pass, artifacts and tests share identical behavioral contracts. **Never assert build bytes/hashes are equal simply because both passed**; Maven Core, plugins, runtime, and ZIP metadata can differ. Compare runtimes only when test quality, scopes, and lifecycle goals match.

Omit `-T1` to observe `mvnd`'s default parallel reactor:

```bash
mvnd -B -ntp clean verify
```

Then compare against Maven with parallelism enabled too:

```bash
mvn -B -ntp -T2 clean verify
mvnd -B -ntp -T2 clean verify
```

`-T2` is merely an example to **lock two build threads**, not a recommendation for every runner. Verify unit tests and third-party plugins are parallel-safe; when uncertain, stay on `-T1`.

### 7.15. Running the Application After Building

Linux/macOS:

```bash
java -cp "task-app/target/classes:math-core/target/classes:text-tools/target/classes" dev.training.perf.app.App
```

Windows PowerShell:

```powershell
java -cp "task-app\target\classes;math-core\target\classes;text-tools\target\classes" dev.training.perf.app.App
```

**Expected stdout:**

```text
primes=10;tag=maven
```

Use `-cp` because the lab configures neither a `Main-Class` manifest entry nor a fat JAR. Do not run `java -jar task-app/target/task-app-1.0.0.jar` and think the lab is broken if the JVM complains about missing `Main-Class` or `PrimeCounter`—that is a packaging/classpath distinction.

## 8. Java 17 Benchmark Harness: Multiple Samples, Median, Logs, and Fair Comparison

This section adds a standalone `bench/BuildBench.java`. Using only the **JDK standard library**, it:
- Launches `mvn` and `mvnd` as child processes.
- Locks `-B -ntp -T1` for both tools.
- Runs **2 warm-up runs per tool**.
- Measures **at least 7 samples** per tool, **alternating order** across pairs.
- Measures elapsed wall-clock strictly from process start to exit.
- Writes each run's Maven log to `benchmark-logs/` (avoiding console clutter).
- Checks child exit codes; on failure, **aborts immediately and points to the log** rather than including failed runs in medians.
- Prints CSV sample seconds, medians, and percentage reduction.

**Note:** the script does not measure a "cold daemon" because it intentionally omits `mvnd --stop` (unsafe to automate on shared machines). The harness measures **warm/repeated** workloads. In `clean` mode, `clean verify` still recompiles the project while the daemon JVM is already warm; never mislabel it "cold daemon."

### 8.1. Java Source: `bench/BuildBench.java`

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

public final class BuildBench {

    private BuildBench() {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 4) {
            System.err.println(
                "Usage: BuildBench <verify|clean> <repetitions> "
                + "<mvn-launcher> <mvnd-launcher>");
            System.exit(2);
            return;
        }

        String mode = args[0];
        if (!mode.equals("verify") && !mode.equals("clean")) {
            throw new IllegalArgumentException(
                "mode must be verify or clean");
        }

        int repetitions = Integer.parseInt(args[1]);
        if (repetitions < 3 || repetitions > 30) {
            throw new IllegalArgumentException(
                "repetitions must be from 3 to 30");
        }

        String mvn = args[2];
        String mvnd = args[3];
        List<Double> mvnTimes = new ArrayList<>();
        List<Double> mvndTimes = new ArrayList<>();

        System.err.println("Warm-up: 2 runs per tool");
        for (int i = 1; i <= 2; i++) {
            run("mvn", mvn, mode, i, true);
            run("mvnd", mvnd, mode, i, true);
        }

        System.out.println("tool,scenario,run,seconds");
        for (int i = 1; i <= repetitions; i++) {
            if (i % 2 == 1) {
                mvnTimes.add(run("mvn", mvn, mode, i, false));
                mvndTimes.add(run("mvnd", mvnd, mode, i, false));
            } else {
                mvndTimes.add(run("mvnd", mvnd, mode, i, false));
                mvnTimes.add(run("mvn", mvn, mode, i, false));
            }
        }

        double m = median(mvnTimes);
        double d = median(mvndTimes);
        double savedPercent = 100.0 * (m - d) / m;

        System.out.printf(Locale.ROOT,
            "median_mvn=%.3fs,median_mvnd=%.3fs,saved=%.1f%%%n",
            m, d, savedPercent);
        System.out.println(
            "All measured builds exited successfully.");
    }

    private static double run(
            String label,
            String launcher,
            String mode,
            int sample,
            boolean warmup)
            throws IOException, InterruptedException {

        List<String> command = new ArrayList<>();
        String lower = launcher.toLowerCase(Locale.ROOT);
        boolean windows = System.getProperty("os.name")
            .toLowerCase(Locale.ROOT).contains("win");

        // Windows .cmd/.bat requires the command interpreter.
        if (windows &&
                (lower.endsWith(".cmd") || lower.endsWith(".bat"))) {
            command.add("cmd.exe");
            command.add("/d");
            command.add("/c");
        }

        command.add(launcher);
        command.add("-B");
        command.add("-ntp");
        command.add("-T1");
        if (mode.equals("clean")) {
            command.add("clean");
        }
        command.add("verify");

        Path dir = Path.of("benchmark-logs");
        Files.createDirectories(dir);
        String suffix = warmup ? "-warmup" : "";
        Path log = dir.resolve(
            label + "-" + mode + "-" + sample + suffix + ".log");

        ProcessBuilder builder = new ProcessBuilder(command);
        builder.redirectErrorStream(true);
        builder.redirectOutput(log.toFile());

        long start = System.nanoTime();
        Process process = builder.start();
        boolean finished = process.waitFor(20, TimeUnit.MINUTES);
        if (!finished) {
            process.destroyForcibly();
            throw new IllegalStateException(
                "Build timed out; see " + log);
        }
        int code = process.exitValue();
        double seconds = (System.nanoTime() - start) / 1e9;

        if (code != 0) {
            throw new IllegalStateException(
                "Build failed: " + label + ", exit=" + code
                + ", see " + log);
        }

        if (!warmup) {
            System.out.printf(Locale.ROOT,
                "%s,%s,%d,%.3f%n",
                label, mode, sample, seconds);
        }
        return seconds;
    }

    private static double median(List<Double> values) {
        List<Double> sorted = new ArrayList<>(values);
        Collections.sort(sorted);
        int size = sorted.size();
        int half = size / 2;
        if (size % 2 == 1) {
            return sorted.get(half);
        }
        return (sorted.get(half - 1) + sorted.get(half)) / 2;
    }
}
```

**Correctness analysis of the harness:**
- Java 17 provides `ProcessBuilder`, `Path.of`, `System.nanoTime`, and `waitFor(timeout, TimeUnit)`.
- `-T1` keeps the reactor sequential for both tools, preventing mixing parallelism gains into daemon measurements.
- `ProcessBuilder` redirects combined stdout/stderr directly to disk, avoiding pipe-buffer deadlocks.
- `System.nanoTime` measures monotonic elapsed time unaffected by wall-clock timezone shifts.
- `mvn` and `mvnd` are passed as **launcher arguments** instead of hardcoding paths in Java.
- On Windows, `.cmd`/`.bat` launchers go through `cmd.exe /d /c`. If using native `mvnd.exe`, pass that executable path directly without `cmd.exe`.
- The two warm-up runs per tool **are excluded from medians**. Pairs swap order on even sample indices.
- If any run exits non-zero or times out, the harness **never prints a fake median summary**; inspect the log and fix the cause.
- `benchmark-logs/` is local output containing no secrets in the demo; in real projects, sanitize Maven logs/headers/URLs before sharing.
- The 20-minute timeout is an **experiment guardrail** adjustable to your workload to prevent hung runs.

**Limitations:** the harness does not measure CPU/RSS itself, cannot eliminate all OS noise, does not guarantee identical Maven Core versions across distributions, and does not test a cold daemon. It is a clean, reviewable repeatability tool rather than a universal scientific microbenchmark.

### 8.2. Compiling the Harness Without Maven

Linux/macOS from `mvnd-performance-lab` root:

```bash
mkdir -p bench/out
javac -d bench/out bench/BuildBench.java
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "bench/out" | Out-Null
javac -d "bench/out" "bench/BuildBench.java"
```

Run baseline `mvn -B -ntp -T1 clean verify` and `mvnd -B -ntp -T1 clean verify` **once outside the harness** so plugin/dependency caches are warm and all tests pass.

### 8.3. Measuring Repeated Incremental `verify`

Linux/macOS:

```bash
java -cp bench/out BuildBench verify 7 mvn mvnd
```

Windows PowerShell when `mvn.cmd` and `mvnd.cmd` are on PATH:

```powershell
java -cp "bench/out" BuildBench verify 7 mvn.cmd mvnd.cmd
```

On Windows with the native client `mvnd.exe` instead of the script, pass `mvnd.exe` as the last argument. You can pass an **absolute executable path** as a CLI argument if it is not on PATH, provided it is an approved binary. Never build shell-quoted command strings manually inside Java.

Sample output **format** (numbers below illustrate format ONLY, NOT actual results):

```text
tool,scenario,run,seconds
mvn,verify,1,3.421
mvnd,verify,1,1.850
...
median_mvn=3.400s,median_mvnd=1.900s,saved=44.1%
All measured builds exited successfully.
```

The `...` above **merely denotes omitted sample rows in the text**, not a line printed by the program. Each tool produces **7 measurement rows**, totaling 14 CSV data rows excluding header and summary; warm-up logs are still saved separately. Never copy illustrative numbers into real performance reports.

### 8.4. Measuring Repeated Clean Builds

Linux/macOS:

```bash
java -cp bench/out BuildBench clean 7 mvn mvnd
```

Windows PowerShell:

```powershell
java -cp "bench/out" BuildBench clean 7 mvn.cmd mvnd.cmd
```

Each run executes `clean verify`, rebuilding project outputs while the **daemon is already warmed up**. This workload differs from incremental `verify`. Projects with heavy annotation processing or code generation may see smaller differences since compile/test costs dominate.

### 8.5. Running Parallel Tests Separately

For reactors with independent modules:

```bash
mvn -B -ntp -T2 clean verify
mvnd -B -ntp -T2 clean verify
```

Run only in an appropriate environment. Compared with `-T1`:
- If both speed up similarly, the gain likely comes from parallel module scheduling.
- If `mvnd` stays notably faster across repeated runs, JVM/classloader reuse is likely contributing.
- If `-T2` is slower than `-T1`, CPU/I/O contention or non-thread-safe tests may be interfering.
- If concurrency errors appear, fix shared build outputs, temp files, ports, global static caches, code generators, or plugin thread safety.

Never take "`mvnd`'s default parallelism" as baseline proof for every reactor. With 3 modules here, only a subset runs concurrently, bounded by the dependency graph.

### 8.6. Verify Correctness Before Performance

A meaningful benchmark verifies:
- Both `mvn` and `mvnd` exit **0**.
- Test reports show zero failures, errors, or out-of-policy skips.
- No `-DskipTests`, `-fn`, or differing profiles between the two tools.
- Identical code revisions and dependency/plugin repositories.
- No build output behavior differences caused by either tool.
- Running the app prints `primes=10;tag=maven`.
- Artifact hashes/provenance can be compared separately if reproducibility is required.

**If `mvnd` looks "fast" because tests were skipped or a failure was masked, the benchmark is invalid.**

## 9. CPU, Memory, GC, and Energy Trade-Offs

### 9.1. Do Not Measure Elapsed Time Alone

A daemon normally **keeps its JVM heap and RSS allocated after a build**, even after your terminal prompt returns. That may be worthwhile on a developer machine running frequent builds, yet on low-RAM laptops or shared multi-tenant CI hosts, idle memory has real cost.

Collect at minimum:
- **Wall-clock median** of `verify` and `clean verify`.
- **RSS / working set** of the daemon JVM during builds and while idle.
- **Peak memory** including Surefire JVMs and child processes.
- CPU utilization and throttling.
- GC pauses/times when memory pressure appears.
- Daemon instance count, lifetime, and idle timeout.
- Power draw, heat, and fan noise (on laptops).
- Actual developer feedback frequency and loop length.

### 9.2. Observing RSS and CPU by OS

On Linux use `ps`/`top`; on Windows use Task Manager, Resource Monitor, or PowerShell `Get-Process`. Example **read-only observation commands**:

```bash
mvnd --status
ps -eo pid,rss,%cpu,command
```

Filter for the daemon and child JVMs per user/machine so you do not confuse IDE JVMs with `mvnd`. `ps` is only a snapshot and **does not capture peak RSS**; monitor continuously over time or read cgroup/JFR/OS metrics for true peaks.

Windows PowerShell example:

```powershell
mvnd --status
Get-Process java,javaw -ErrorAction SilentlyContinue |
    Select-Object Id,ProcessName,CPU,WorkingSet64
```

Processes named `java` may include IDEs, servers, or other apps; correlate exact PIDs via `mvnd --status` and process command lines. `WorkingSet64` is in bytes and `CPU` is accumulated CPU seconds, **not instantaneous CPU percentage**.

### 9.3. Computing Real Break-Even Thresholds

Suppose real benchmark numbers on a project show:
- A developer runs 20 `verify` builds per day.
- Standard Maven median is `12s`; `mvnd` median is `9s`.
- Per-run savings is `3s`.

Theoretical savings:

```text
20 builds/day * 3 seconds/build = 60 seconds/day
```

This is an **illustrative calculation**, not a measurement on any real project. Subtract:
- Cold-start and `mvnd` provisioning overhead.
- Idle memory footprint cost.
- Cases where the daemon expires or is stopped.
- Time lost debugging plugin or concurrency bugs.
- Differences in debugging/output ergonomics.
- CI caching/provisioning/teardown costs if deployed there.

If a project builds once per day, saving a few warm seconds may not justify extra operational complexity. On a large reactor with hundreds of incremental builds daily, the calculus looks very different.

## 10. When Should You Use `mvnd`?

### 10.1. Developer Workstations

**Often a good candidate** when:
- Developers run Maven repeatedly within a work session.
- JDK and Maven versions are stable and RAM is ample.
- Plugins behave cleanly without state leaks.
- Multi-module projects have independent branches and thread-safe plugins.
- The daemon stays within the user's own local trust boundary.

Trial workflow:
1. Establish `mvn clean verify` as a reliable baseline.
2. Install checksum/signature-verified `mvnd`.
3. Run `mvnd -T1 verify` multiple times.
4. Compare medians against `mvn -T1 verify`.
5. Enable parallel modes once tests and plugins are verified safe.
6. Monitor idle RSS and system responsiveness.
7. If no clear benefit appears, stay on Maven/Wrapper rather than forcing daemon usage across the team.

### 10.2. IDEs

IDE Maven integrations may run embedded or external Maven runtimes and **do not automatically use `mvnd`** when clicking Build. Verify actual IDE/extension support before assuming `mvnd` is active.

Check:
- Does the IDE Maven importer actually invoke `mvnd`, or only embedded Maven?
- Do run configurations use matching Maven and Java versions?
- IntelliJ/Eclipse internal incremental compilers may already beat invoking Maven on every file save; do not assume `mvnd` replaces the IDE compiler.
- Test the same code path and goals on the CLI before comparing UI timings.
- Never downgrade/swap Maven or JDK versions just to appease an IDE plugin without verifying compatibility.

### 10.3. Ephemeral CI Runners

A CI job that lives a few minutes, spins up a fresh container, runs one `verify`, and terminates:
- Gives the daemon **no repeat builds to amortize startup**.
- Pays extra cost to download/install `mvnd` and cold-start the daemon.
- Sees minimal JIT benefit if the job is dominated by integration tests or network I/O.
- Kills the daemon during teardown right after a single invocation.
- Can already get parallelism from standard Maven `-T`.

**Default to Maven Wrapper / Maven CLI on ephemeral CI** unless real-runner benchmarks prove significant gains and the team has a versioning, caching, and security plan. Never adopt `mvnd` in CI purely because it felt snappy on a developer laptop.

### 10.4. Persistent CI Runners

Persistent runners handling repeated builds for the **same project and trust boundary** can reuse daemons and cut latency. Still:
- Enforce process isolation per user/project.
- Never reuse daemons between untrusted PRs and secret-bearing releases.
- Configure idle timeouts, max daemon counts, and RAM limits.
- Restart/stop daemons when upgrading JDK, `mvnd`, security policies, or after workspace compromise.
- Monitor memory leaks and long-lived classloader accumulation.
- Measure whole-system throughput, not just single-job latency.
- Never run indiscriminate global `mvnd --stop` while other workers are active.

### 10.5. Plugin Compatibility and Side Effects

Some Maven plugins keep mutable static state, write to fixed `/tmp` paths or ports, lack thread safety, or assume a fresh JVM per invocation. Daemon reuse and parallel reactors expose those bugs. When a failure reproduces only under `mvnd`:
1. Run `mvnd -T1 clean verify` to rule out concurrent module execution.
2. Inspect plugin versions and logs for the failing module.
3. Compare against `mvn -T1 clean verify` using identical JDK and settings.
4. On an **isolated test machine**, restart the daemon and retry to check for accumulated state.
5. Audit test isolation, static caches, forked JVM flags, and local ports/files.
6. File an issue with a minimal reproducer instead of masking with `-fn` or `skipTests`.
7. If unresolvable, keep standard Maven CLI for that workflow.

## 11. Common Issues and Diagnostics

| Symptom | Likely Cause | What to Check |
| --- | --- | --- |
| `mvnd: command not found` | Not installed or not on PATH | `mvnd` distribution `bin`, executable permissions |
| Unsupported Java version | `mvnd` daemon requires Java 17+ | `java -version`, `mvnd --version`, `JAVA_HOME` |
| Native client fails to run | OS/arch/runtime mismatch | Pick matching artifact, use Java client fallback if supported |
| Windows native client missing DLL | Visual C++ runtime missing | Check official README, install approved runtime |
| First build is slow | Cold startup, JIT, and plugin caches | Measure warm-up and cold runs separately |
| `mvnd` is no faster than `mvn` | Test/I/O-bound, 1-shot build, overhead | Split scenarios, compare medians, verify thread parity |
| `mvnd` is suspiciously much faster | `mvnd` ran parallel by default while `mvn` ran serial | Run both at `-T1` and re-compare |
| `mvnd` uses high RAM | Daemon JVM keeps heap or multiple instances run | `mvnd --status`, RSS, heap, idle timeout |
| CI OOM-killed | CPU/RAM limits, forked tests, parallelism | Lower `-T`/heap, inspect cgroup |
| `task-app` logs appear after `core` finishes | Reactor dependencies and buffered logs | Understand module order; use `--raw-streams` if needed |
| Flaky tests under parallel mode | Shared files, ports, or static state | `-T1`, isolate fixtures, fix races |
| Build fails only after several `mvnd` runs | Cached plugin state / long-lived JVM leak | Compare fresh vs. warm daemon, find state leak |
| `mvnd` spawns multiple daemon instances | Incompatible env/config or concurrent builds | Inspect `--status` and properties |
| `mvnd --stop` disrupts teammates | Shared daemon registry | Stop only on isolated machines after coordination |
| Same project produces different results | Differing Maven Core, settings, JDK, profiles, threads | Compare `--version`, effective settings/POM, flags |
| Interactive plugin hangs | Prompting for input/credentials without TTY | Pass `-B`, pre-provision secrets, set CI timeouts |
| `mvnd` incompatible with an extension | Plugin/core extension assumptions | Build minimal repro, fall back to Maven CLI |
| Wrapper and `mvnd` run different versions | Separate distributions | Log exact Maven Core versions, align where possible |
| CI stays green despite skipped tests | Flags or CI rules | Check test reports, exit codes, quality gates |
| Daemon logs expose secrets | Debug logs or third-party plugins | Sanitize logs, restrict access, rotate secrets |
| Overly rosy benchmark | Measured cold first run vs. cached second run | Counterbalance warm-ups, repeat for median |

### 11.1. Safe Diagnostic Commands

```bash
java -version
mvn --version
mvnd --version
mvnd --status
mvnd -B -ntp -T1 -e validate
```

`-e` prints stack traces for certain failures. Do not enable `-X` debug logging by default on CI jobs handling secrets. Never post `~/.m2/settings.xml` or `mvnd` logs containing internal URLs or credentials on public forums.

### 11.2. Raw Streams and Plugin Output

`mvnd` buffers and reorders `System.out` per project. When automation needs **unmodified stdout** (for instance, capturing `help:evaluate` output), Apache's README suggests adding `--raw-streams`:

```bash
mvnd help:evaluate -Dexpression=project.version -q -DforceStdout --raw-streams
```

Verify exact stdout/stderr behavior for your plugin and version rather than scraping the human-oriented parallel UI with fragile regexes. For the lab's Java `App`, invoke `java -cp ...` directly for deterministic stdout rather than extracting it from `mvnd` logs.

## 12. Auditable Decision-Making Workflow

A team can record a benchmark manifest:

```yaml
experiment:
  topic: mvnd-vs-maven
  projectCommit: "<commit-hash-recorded-at-run-time>"
  mvndRelease: "<mvnd-version>"
  mvnCore: "<mvn-version>"
  mvndEmbeddedMaven: "<embedded-version>"
  javaRuntime: "<jdk-vendor-and-version>"
  osAndArch: "<os-architecture>"
  cpuQuota: "<vCPU-limit>"
  ramLimit: "<RAM>"
  repositorySource: "<approved-repository-id>"
  scenario: "verify"
  threads: 1
  warmupsPerTool: 2
  measuredRunsPerTool: 7
  metrics:
    medianWallSeconds: "<from-harness>"
    p90WallSeconds: "<calculate-from-raw-samples>"
    peakRssMiB: "<from-OS-monitor>"
  gate:
    allBuildsSucceeded: true
    testsWereRun: true
    sourceAndProfilesMatched: true
```

Angle-bracket placeholders represent an **illustrative schema to populate from real measurements**, not completed benchmarks. Where unmeasured, mark `"not measured"` rather than putting `0` and misleading readers. Raw CSVs and test reports can be archived in CI artifact storage with appropriate access controls.

### 12.1. Experimentation Rules

1. **Change one variable at a time:** daemon on/off, then thread count, then heap—never change Maven Core and JDK simultaneously.
2. **Never make raw speed the sole criterion:** memory, security, plugin stability, and developer ergonomics matter too.
3. **Evaluate interactive vs. CI separately:** different environments yield different answers.
4. **Never treat benchmarks from another machine as an SLA:** vCPU throttling, SSD vs. NFS, module graphs, and test durations differ.
5. **Never disable tests or quality gates to pretty up numbers.**
6. **Never wipe `~/.m2/repository`** on someone else's machine just to simulate a cold run.
7. **Never stop system-wide daemons** while teammates have active builds.
8. **Log cache and daemon states** alongside source, versions, and toolchains.
9. **Keep the choice reversible:** maintain working `mvn`/`./mvnw` fallbacks and shared quality standards.
10. **Re-evaluate after upgrading Maven, `mvnd`, JDK, or plugins** since both performance and compatibility shift.

### 12.2. Summary by Environment

| Environment | When to Try `mvnd` | When Standard Maven Is Better |
| --- | --- | --- |
| Developer laptop with ample RAM | Many builds per session, repeated `verify` | Few builds, tight RAM, idle daemon overhead |
| Large desktop reactor | Many independent modules and thread-safe plugins | Mostly sequential dependency chains, shared-state bugs |
| Ephemeral CI container | Multiple Maven invocations inside one job with measured gains | Single `verify` per job before container teardown |
| Dedicated persistent CI | Repeated builds inside one trust boundary with clear daemon reuse/security policy | Multi-tenant/untrusted PRs or mandatory teardown |
| IDE-driven workflow | Verified IDE support for `mvnd` with frequent Maven CLI builds | IDE incremental compiler already covers day-to-day edits |
| Release/security jobs | Only if explicitly approved, verified accurate, and isolated | Need an easily auditable baseline with broad plugin compatibility |

**There is no universal winner.** Document your post-benchmark decision with tool, version, scenario, threads, p50/p90, memory, exit/test correctness, and target environment.

## 13. Practice Exercises

**Exercise 1 — Sources of Speedup.** Name three mechanisms through which `mvnd` reduces overhead across repeated Maven builds.

**Answer:** Reusing the JVM, plugin classloaders, and JIT-compiled code; default parallel reactor execution can also contribute but must be measured separately.

**Exercise 2 — Why Can a Single `mvnd` Invocation Be Slow?** On a fresh container running just one build, which benefits fail to kick in?

**Answer:** Warm daemon, JIT, and classloader reuse across multiple builds. Provisioning, startup, and downloads can dominate.

**Exercise 3 — Fair Comparison.** Why shouldn't you compare `mvn clean verify` against `mvnd clean verify` and credit 100% of the difference to the daemon?

**Answer:** `mvnd` parallelizes modules by default whereas standard Maven does not. Force both to `-T1` to isolate the daemon effect.

**Exercise 4 — `clean` vs. Cold Daemon.** Does `mvnd clean verify` erase the daemon's warm state?

**Answer:** No. Maven `clean` primarily wipes project `target`; the daemon stays alive.

**Exercise 5 — Daemon Status.** How do `mvnd --status` and `mvnd --stop` differ?

**Answer:** `--status` inspects running daemons; `--stop` shuts down all daemons in that registry and can disrupt other sessions.

**Exercise 6 — Java Modules.** How many modules does the lab have, and which are independent?

**Answer:** Three modules; `math-core` and `text-tools` are independent; `task-app` depends on both.

**Exercise 7 — Runnable Output.** What does the lab's Java application print?

**Answer:** `primes=10;tag=maven`.

**Exercise 8 — Tests.** What is the total JUnit test count in the lab?

**Answer:** Six: three in `math-core`, two in `text-tools`, one in `task-app`.

**Exercise 9 — Benchmark Medians.** Why measure 7 samples per tool after warm-up?

**Answer:** To reduce noise from random outliers, JIT, GC, and caches instead of trusting one run.

**Exercise 10 — Cache Distinction.** Is the local Maven repository cache the same as `mvnd`'s JVM cache?

**Answer:** No. On-disk artifact caching is distinct from in-memory JVM, plugin classloader, and JIT reuse.

**Exercise 11 — Plugin Thread Safety.** If `mvnd -T1` passes while default parallel fails, what should you suspect?

**Answer:** Races, shared outputs/ports, non-thread-safe plugins, or test fixture collisions. Inspect dependency graphs and logs first.

**Exercise 12 — Java Runtime.** Which Java version does the `mvnd` daemon require per the README?

**Answer:** Java 17 or newer.

**Exercise 13 — Maven Core Alignment.** Are `mvnd` and `mvn` CLI guaranteed to run the exact same Maven Core version?

**Answer:** No. `mvnd` bundles its own Maven distribution; always inspect `--version`.

**Exercise 14 — CI Security.** Should an `mvnd` daemon be reused between untrusted PRs and secret-bearing release jobs?

**Answer:** No. Isolate by trust boundary/runner or stick to ephemeral standard Maven runs.

**Exercise 15 — Memory.** Why can `mvnd` improve latency yet hurt low-RAM machines?

**Answer:** The daemon JVM keeps heap/RSS resident while idle, and adding forked test JVMs drives up peak memory.

**Exercise 16 — Formula.** If Maven's median is 12s and `mvnd`'s median is 9s, what is the percentage time reduction?

**Answer:** 25%, roughly 1.33x speedup (purely illustrative numbers).

**Exercise 17 — p90.** If two options have identical medians yet one hits 60s outliers, which metrics should you inspect?

**Answer:** p90/p95, max, failure counts, GC, and resource samples—never look only at the median.

**Exercise 18 — Log Parsing.** Why might `--raw-streams` be necessary for `help:evaluate`?

**Answer:** `mvnd` buffers and reorders plugin output; raw streams give automation clean stdout.

**Exercise 19 — Version Pinning.** Does pinning Maven via Wrapper automatically pin `mvnd`?

**Answer:** No. `mvnd` is a separate tool/distribution that CI must provision and pin explicitly if used.

**Exercise 20 — Decision Making.** Should you switch every CI job to `mvnd` after seeing a faster run on your laptop?

**Answer:** No. Benchmark on real runners and workloads across multiple runs, checking correctness, RAM, and trust isolation first.

## 14. Checklist Before Adopting `mvnd` for a Project

- [ ] Clarified the goal: developer latency vs. CI throughput?
- [ ] Recorded project, Java, Maven Core, plugin versions, and approved artifact repositories.
- [ ] Downloaded `mvnd` from a trusted source and verified checksum/signature.
- [ ] Verified daemon JDK meets Java 17+ per current README.
- [ ] Confirmed `mvnd` native client / platform compatibility and fallback behavior.
- [ ] Not confusing `mvnd` with Maven Wrapper or Maven 4.
- [ ] Held source commit, profiles, tests, and environment identical between both tools.
- [ ] Separated warm-ups from measured runs cleanly.
- [ ] Every measured run succeeded and executed required quality gates.
- [ ] Measured `mvn -T1` vs. `mvnd -T1` baseline.
- [ ] Evaluated parallel mode separately with explicit thread counts.
- [ ] Distinguished cold daemon, clean project, and cold dependency cache.
- [ ] Recorded median, min/max/p90, and sample counts.
- [ ] Collected CPU, RSS, heap, GC, and child-process memory where needed.
- [ ] Recorded vCPU/RAM/container limits and OS platform.
- [ ] Preserved raw run logs and source/provenance metadata.
- [ ] Never stopped shared daemons while teammates were building.
- [ ] Never reused daemons across untrusted jobs and secret-bearing jobs.
- [ ] Confirmed plugin thread safety and port/temp/test isolation.
- [ ] Kept Maven CLI or Maven Wrapper fallback operational.
- [ ] CI never uses `-fn`, test skips, or weakened quality gates for speed.
- [ ] Prevented experiments from triggering unintended production deployments.
- [ ] Documented upgrade, teardown, and idle timeout procedures.
- [ ] Repeated benchmarks on real workstations/CI runners instead of quoting illustrative numbers.
- [ ] Documented benefits, costs, and a scheduled re-evaluation date in the final decision.

## 15. Official References

- [Apache Maven — Maven Daemon](https://maven.apache.org/tools/mvnd.html): purpose, concepts, and usage.
- [Apache Maven Daemon repository/README](https://github.com/apache/maven-mvnd): JVM/classloader/JIT reuse, parallel module builds, installation, `--status`/`--stop`, and configuration.
- [Apache Maven Daemon README source](https://github.com/apache/maven-mvnd/blob/master/README.adoc): version-specific commands, native/Java clients, supported platforms, and plugin output.
- [Apache Maven downloads](https://maven.apache.org/download.cgi): stable/preview releases, OS binaries, signatures/checksums.
- [Apache Maven Daemon default properties](https://github.com/apache/maven-mvnd/blob/master/dist/src/main/distro/conf/mvnd.properties): thread, memory, idle timeout, and daemon settings.
- [Apache Maven — Parallel builds](https://cwiki.apache.org/confluence/display/MAVEN/Parallel+builds+in+Maven+3): reactor threading and plugin thread safety.
- [Apache Maven — Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `clean`/`verify` and lifecycle semantics.
- [Apache Maven — Guide to Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor DAG and build ordering.
- [Apache Maven — Configuring Maven](https://maven.apache.org/configure.html): JVM, CLI, and runtime configurations.
- [Apache Maven — Settings Reference](https://maven.apache.org/settings.html): repositories, mirrors, credentials, profiles.
- [Apache Maven — Guide to Reproducible Builds](https://maven.apache.org/guides/mini/guide-reproducible-builds.html): `outputTimestamp`/compare.
- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): test execution, forked JVMs, parallel tests.
