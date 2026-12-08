# Gradle Daemon, JVM Reuse, and Memory Configuration

## 1. The Problem: Why Is the Second Build Usually Faster?

A developer runs `./gradlew build` the first time and has to wait for Gradle to start up, load plugin classes, parse build scripts, and compile. The second time, even without code changes, the build finishes faster. Part of that benefit can come from the **Gradle Daemon**: a long-lived JVM process that Gradle reuses across multiple build invocations instead of booting the build engine from scratch on every command.

But what happens when:

- You increase `org.gradle.jvmargs` from `-Xmx768m` to `-Xmx2g` and start seeing multiple Gradle daemons?
- You give Gradle `-Xmx4g`, yet `test` still fails with `Java heap space`?
- The IDE and terminal both build the same repository without reusing the same daemon?
- CI reports `Gradle build daemon disappeared unexpectedly`?
- Your application's `run` task uses Java 17 with a 256 MiB heap, while the Gradle daemon runs on JDK 21 with a 2 GiB heap?
- The build is slow, yet increasing heap does not help and even causes the container to be `OOMKilled`?

The common thread is that **Daemon reuse, JVM selection, Java heap, process isolation, and task caching are related concerns, not the same thing**.

This Knowledge lesson belongs to the **Build Performance** topic of the **Build Tool Gradle** module. Its goal is to explain the Gradle Daemon mechanism, configure JVM/memory at the proper scope, and measure real behavior using a runnable Java 17 project.

### 1.1. Learning outcomes

After this lesson, you will be able to:

1. Distinguish **Gradle Client JVM**, **Gradle Daemon JVM**, project Java toolchain, forked Test JVM, `JavaExec`, compiler workers, and the Kotlin daemon.
2. Describe the daemon lifecycle: startup, `IDLE`, `BUSY`, reuse, and termination.
3. Understand daemon compatibility criteria: Gradle version, Java installation/JVM criteria, JVM startup arguments, and `IDLE` state.
4. Use `--status`, `--stop`, `--no-daemon`, `--info`, `jps`, and `jcmd` for their intended purposes.
5. Configure `org.gradle.jvmargs`, `-Xmx`, `-Xms`, `MaxMetaspaceSize`, heap dumps, and idle timeout.
6. Understand the differences between `JAVA_HOME`, `org.gradle.java.home`, Daemon JVM criteria, and `java.toolchain`.
7. Tune `Test.maxHeapSize`, `Test.maxParallelForks`, `JavaExec.maxHeapSize`, forked `JavaCompile`, and the Kotlin compiler JVM.
8. Estimate total memory footprint under CI/container limits and avoid overcommitting via too many forks.
9. Read logs/OS metrics to distinguish Java heap OOM, Metaspace OOM, and OS OOM kills.
10. Observe daemon PID, Java version, and heap with a typed Gradle task, then run the application JVM separately on Java 17.
11. Benchmark cold/warm builds without confusing the Daemon with Build Cache or Configuration Cache.
12. Design sensible JVM/Gradle Wrapper/CI policies and avoid actions that discard JVM warm-up.

## 2. How Does the Daemon Work?

### 2.1. Client and daemon architecture

A Gradle invocation typically involves a short-lived client process and a long-lived daemon process:

~~~text
Terminal, IDE, or CI
        |
        | ./gradlew build
        v
Gradle Client JVM
        |
        | request: build, options, environment
        v
Gradle Daemon JVM
        |
        +--> settings, project configuration
        +--> plugin/build logic, task graph
        +--> task execution coordination
        |
        +--> javac / JavaCompile workers when needed
        +--> Test JVM worker(s)
        +--> JavaExec application JVM
        +--> Kotlin compiler daemon when using KGP
~~~

- **Client** starts per command, forwards the request to the daemon, streams logs/output back to the terminal, and returns the exit code.
- **Daemon** runs the build engine, evaluates Gradle scripts, and coordinates tasks. Once the build finishes, it can stay alive in the `IDLE` state.
- **Auxiliary JVMs** only spawn when tasks/plugins require them. Not every build runs every process in the diagram.
- Different processes can run on **different JDK versions and heap limits**.

### 2.2. Why does the Gradle Daemon speed up builds?

Key benefits:

- Avoids booting the Gradle build JVM/engine on every invocation.
- Keeps many Gradle/plugin classes already loaded.
- Allows the JVM JIT compiler to optimize hot Gradle code paths.
- Retains certain in-memory caches such as file snapshots/hash data.
- Cooperates with file-system watching to reduce work tracking input files.

This does not mean Gradle “skips configuration”. To reuse configuration/task graphs, look at **Configuration Cache**. To restore previously built outputs, look at **Build Cache**. The Daemon provides JVM/process reuse; it does not replace either cache.

### 2.3. Is the Daemon enabled by default?

In modern Gradle, the Daemon is enabled by default; Gradle 3.0 switched to enabling it by default. You can write:

~~~properties
org.gradle.daemon=true
~~~

in `gradle.properties`, though adding this line to a project where the Daemon is already enabled will not create a new speedup by itself.

### 2.4. When does a Daemon stop?

A daemon does not live forever. Gradle may stop it when:

- It stays idle longer than the configured timeout.
- The system experiences memory pressure.
- A user runs `gradle --stop`.
- The daemon is restarted after signs of a memory leak/heap pressure are detected.
- The JVM crashes, hits OOM, or is killed by the OS/container/user.
- The CI agent or container is torn down.

By default, the Daemon stops after **three hours of idle time** per current Gradle documentation. A property adjusts the timeout in milliseconds (section 5).

## 3. Conditions for Reusing the Same Gradle Daemon

### 3.1. Same repository does not guarantee reuse

Gradle only selects a daemon when it satisfies the build requirements, primarily:

| Factor | Why it matters |
| --- | --- |
| Gradle distribution/version | A Gradle 8.x daemon will not serve a Gradle 9.x build |
| Java home/version/vendor/criteria | The JVM runtime must meet build requirements |
| Immutable JVM arguments | `-Xmx`, `-Xms`, and JVM properties must match |
| Requested environment | IDE Tooling API/CLI may request a different JVM |
| Daemon state | A `BUSY` daemon is not free to handle another concurrent request |
| Version-specific compatibility policy | Gradle applies its own reuse rules |

Because `-Xmx` is a JVM startup limit, a daemon started with `-Xmx768m` cannot be reused for a new request requiring `-Xmx2g`. Gradle will typically start another daemon.

### 3.2. Example of multiple daemons without an error

~~~text
PID 10001: Gradle 9.x, JDK 17, -Xmx768m, IDLE
PID 10002: Gradle 9.x, JDK 17, -Xmx2g,   IDLE
PID 10003: Gradle 9.x, JDK 21, -Xmx2g,   IDLE
PID 10004: Gradle 8.x, JDK 17, -Xmx2g,   IDLE
~~~

This is an **illustrative scenario**, not real `gradle --status` output. Multiple JVM PIDs can result from different Gradle versions, Java versions, and JVM flags—**not automatic proof of a memory leak**.

### 3.3. JVM attributes that can affect compatibility

JVM settings such as:

~~~text
-Xmx2048m
-Xms256m
-Dfile.encoding=UTF-8
-Duser.language=en
-Duser.country=US
~~~

can determine reuse if Gradle must keep immutable settings compatible. An IDE using a different Java home than the terminal, or a `gradle.properties` override in the user home, can also trigger a separate daemon.

### 3.4. A BUSY daemon

If you run two build invocations concurrently, a daemon handling build A cannot serve build B at the same time. Gradle may start another daemon, increasing **peak RAM**. Do not look only at a single daemon's heap setting and assume the host has enough RAM for multiple concurrent jobs.

### 3.5. Keep configuration stable to maximize reuse

- Pin the Gradle version using the Wrapper.
- Pick a clear policy for the Gradle runtime JDK.
- Keep `org.gradle.jvmargs` consistent across IDE/terminal/CI where practical.
- Avoid changing JVM args ad hoc per command.
- Limit concurrent build invocations if resources are tight.
- Do not force projects with genuinely different compatibility requirements onto the same Gradle/JDK at all costs.

## 4. Daemon Management Commands

### 4.1. Checking status

~~~bash
gradle --status
~~~

With the Wrapper:

~~~bash
./gradlew --status
~~~

`--status` shows PID, state such as `IDLE`/`BUSY`, and Gradle version. **Only daemons of the same Gradle version** running the command are listed; it is not a system-wide JVM viewer.

### 4.2. Stopping daemons when needed

~~~bash
gradle --stop
~~~

Or:

~~~bash
./gradlew --stop
~~~

`--stop` terminates daemons created by **the same Gradle version**. It does not shut down IDE JVMs, Test workers, or daemons of other Gradle versions.

Use it to reset daemon state, resolve connection issues, or clear old JVM settings. **Do not** append `--stop` at the end of every local build: you will lose startup/classloading/JIT warm-up benefits.

### 4.3. Enabling/disabling the daemon for one invocation

~~~bash
gradle build --daemon
gradle build --no-daemon
~~~

On modern Gradle, `--daemon` essentially confirms the default. `--no-daemon` disables long-lived daemon reuse for that invocation, though it **may still spawn a single-use daemon** to satisfy the build's JVM settings. That single-use JVM terminates when the build completes.

### 4.4. Why does --no-daemon still spawn a new process?

If client JVM args do not match the required build VM, Gradle can fork a **single-use Daemon** and stop it after the build. When client and build JVM settings are compatible, Gradle can execute the build inside the client JVM.

Therefore:

~~~bash
gradle help --no-daemon --info
~~~

may log messages about a single-use daemon; that is not automatically an error or bug. Do not treat the existence of a JVM process as proof that `--no-daemon` was ignored.

### 4.5. JDK process tools

If a JDK is available:

~~~bash
jps -lv
~~~

This will show JVM processes whose name/main class relates to `GradleDaemon` while a Daemon is alive, alongside any running Test/Kotlin/tool JVMs. With an actual daemon PID, you can run:

~~~bash
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
jcmd 12345 Thread.print
~~~

`12345` is an example PID. Substitute a PID you own; `jcmd` may be restricted by permissions, container isolation, or JVM attach settings.

### 4.6. Daemon logs

Gradle Daemon logs are typically stored at:

~~~text
~/.gradle/daemon/<gradle-version>/daemon-<pid>.out.log
~~~

If a custom `GRADLE_USER_HOME` is set, logs reside under that user home. On Windows by default they are usually under:

~~~text
%USERPROFILE%\.gradle\daemon\
~~~

Logs help identify JVM startup flags, PIDs, connection errors, and OOM/crash hints. Do not share raw logs or heap dumps externally if they contain source paths, environment variables, or credentials.

## 5. Idle Timeout and Monitoring

### 5.1. Default three-hour idle timeout

The property:

~~~properties
org.gradle.daemon.idletimeout=10800000
~~~

equals 10,800,000 **milliseconds = three hours**. You can adjust the timeout for your infrastructure, but lowering it to a few seconds on a developer machine forces the Daemon to restart constantly and usually slows builds down.

### 5.2. Memory pressure

Gradle may stop a daemon under low available system memory. Modern Gradle releases also monitor heap/memory leaks and restart the daemon after a build when necessary. This explains why the PID can change after a series of builds even when the repo and JVM args have not changed.

Do not disable monitoring as a default optimization. If the Daemon keeps restarting, inspect logs/heap data to find the root cause rather than forcing the same PID to stay alive at all costs.

### 5.3. File-system watching

The Daemon benefits from file-system watching on supported platforms. It helps Gradle reuse file-change information across builds. You can diagnose it with:

~~~bash
gradle build --info
gradle build --watch-fs
gradle build --no-watch-fs
~~~

The latter two commands are toggles, not commands you need to run together. File watching is **different from** `--continuous` (re-running tasks on file changes) and different from Build Cache/Configuration Cache.

## 6. Configuring JVM Heap with org.gradle.jvmargs

### 6.1. Default values

According to current Gradle docs, the build JVM typically defaults to:

~~~properties
org.gradle.jvmargs=-Xmx512m -XX:MaxMetaspaceSize=384m
~~~

512 MiB of heap is often enough for small and medium builds. For very large multi-project builds or heavy plugins, increasing heap can reduce GC pressure and OOMs, but always measure first.

### 6.2. Heap, -Xms, and -Xmx

- `-Xmx`: **maximum** limit for the Java object heap.
- `-Xms`: **initial** heap size when the JVM starts.
- Use `m` and `g` to specify memory units in JVM syntax.
- `-Xmx2g` does not mean the JVM immediately consumes 2 GiB of physical RAM.
- `-Xmx` is **not a cap on total process RSS**.

Example:

~~~properties
org.gradle.jvmargs=-Xms256m -Xmx2g
~~~

Setting `-Xms` too high across multiple idle daemons increases memory footprint; avoid setting both unless your workload requires it.

### 6.3. Metaspace is separate from Java heap

`Metaspace` holds JVM class metadata and typically uses native memory outside the Java object heap. A Java process also allocates Code Cache, thread stacks, direct buffers, mapped files, and native allocations.

Therefore:

~~~properties
org.gradle.jvmargs=-Xmx2g -XX:MaxMetaspaceSize=512m
~~~

does not mean total process memory is capped at 2.5 GiB. Other memory regions and OS overhead still apply.

If you encounter:

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

inspect classloaders/plugin behavior and the Metaspace limit of that specific JVM—**do not** merely raise heap `-Xmx`.

### 6.4. A profile for experimentation

In the root `gradle.properties`:

~~~properties
org.gradle.daemon=true
org.gradle.jvmargs=-Xmx1536m -XX:MaxMetaspaceSize=512m -Dfile.encoding=UTF-8
~~~

Meaning:

- Max heap for the **Gradle build VM** is ~1.5 GiB.
- Metaspace ceiling is 512 MiB.
- Default encoding is UTF-8 where honored by the runtime/JVM.
- Daemon is allowed to remain long-lived/reusable.

This is **not** a universal optimal preset for every project/CI; keep benchmark metrics and memory monitoring separate to tune properly.

### 6.5. JAVA_OPTS does not replace org.gradle.jvmargs

| Mechanism | Primary JVM/process |
| --- | --- |
| `JAVA_OPTS` | Gradle **client** launched by the launcher script |
| `org.gradle.jvmargs` | Gradle **build JVM**, usually the Daemon |
| `Test.maxHeapSize` | Each forked Test JVM |
| `JavaExec.maxHeapSize` | JVM launched by `JavaExec`/application `run` |
| `JavaCompile.options.forkOptions.memoryMaximumSize` | Compiler process when forking is enabled |
| `kotlin.daemon.jvmargs` | Kotlin compiler daemon when using the Kotlin Gradle Plugin |

Setting `JAVA_OPTS="-Xmx8g"` and expecting all Gradle Test workers to get an 8 GiB heap is wrong. Likewise, raising the Gradle daemon heap does not raise the max heap of an application server started via `JavaExec`.

### 6.6. gradle.properties locations and scope

Gradle JVM settings can be placed in:

- Root project `gradle.properties` for repository policy.
- `GRADLE_USER_HOME/gradle.properties` for personal/agent settings.
- Appropriate Gradle properties layers or command-line system properties.
- IDE/Tooling API options in the relevant environment.

When duplicate keys exist, check **property precedence** for your Gradle version. Never place tokens/passwords directly in `org.gradle.jvmargs`: JVM flags can appear in process listings and logs.

### 6.7. Heap dump on OOM

To investigate heap exhaustion:

~~~properties
org.gradle.jvmargs=-Xmx2g -XX:MaxMetaspaceSize=512m -XX:+HeapDumpOnOutOfMemoryError
~~~

Heap dumps can be large and contain strings/secrets. Store them in a protected environment and avoid uploading them publicly. You can add `-XX:HeapDumpPath=...` pointing to a writable path for your environment, but never commit personal machine absolute paths to a shared repository.

## 7. Selecting JVMs: JAVA_HOME, org.gradle.java.home, and Daemon Criteria

### 7.1. Three Java versions to keep separate

| Java version | Selected by | Affects |
| --- | --- | --- |
| Client JVM | `JAVA_HOME` or `java` on PATH/IDE launcher | JVM launching the Gradle command |
| Daemon JVM | Daemon criteria, `org.gradle.java.home`, Tooling API, or client default | Running the Gradle engine and build logic |
| Project toolchain | `java.toolchain`/task `JavaLauncher`/`JavaCompiler` | Compiling/testing/running project source |
| Compile target | `options.release` | Java language/API level and bytecode |

A project can build Java 17 binaries using a Java 17 toolchain while the Daemon runs on JDK 21. Conversely, each Gradle release has its own minimum JVM requirement; you cannot run modern Gradle on an outdated JDK just because your source targets Java 8.

### 7.2. Checking the current launcher/JVM

Linux/macOS:

~~~bash
echo "$JAVA_HOME"
java -version
gradle --version
~~~

PowerShell:

~~~powershell
$env:JAVA_HOME
java -version
gradle --version
~~~

Compare both Wrapper version and IDE Gradle JVM when comparing terminal vs. IDE. With Daemon JVM criteria configured, `JAVA_HOME` may not determine the Daemon JDK; inspect the criteria and task configuration.

### 7.3. org.gradle.java.home

You can select a JVM for the Gradle Daemon with a property such as:

~~~properties
org.gradle.java.home=/opt/jdks/jdk-17
~~~

**This is only an example Unix path.** Putting an absolute JDK path in a shared repository is usually not portable across Windows/macOS/Linux. It makes more sense in a CI image with controlled JDK locations or via user/CI properties.

### 7.4. Daemon JVM criteria: Gradle 8.8+

Gradle introduced `updateDaemonJvm` in Gradle 8.8, generating the criteria file:

~~~text
gradle/gradle-daemon-jvm.properties
~~~

With an existing Wrapper and a supporting Gradle version:

~~~bash
./gradlew updateDaemonJvm --jvm-version=17
~~~

You can also specify a vendor:

~~~bash
./gradlew updateDaemonJvm --jvm-version=17 --jvm-vendor=adoptium
~~~

The generated file contains a version criterion like:

~~~properties
toolchainVersion=17
~~~

Real generated files may include vendor and platform-specific `toolchainUrl...` entries generated from configured toolchain download repositories/URLs. **Do not invent fake URLs** assuming provisioning is configured.

When a valid criteria file exists, it takes precedence over `JAVA_HOME` and `org.gradle.java.home` for selecting the **Daemon JVM**. You can commit the criteria file so developers and CI enforce the same JVM requirement. `updateDaemonJvm` may require a configured toolchain download repository; if an error reports a missing resolver, follow the docs for your Gradle version.

### 7.5. Project Java toolchain differs from Daemon JDK

In `build.gradle.kts`:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

`java.toolchain` selects the tools used to compile/test/run project source. `options.release` ensures the compiler targets Java 17 bytecode/APIs. None of these lines change the Gradle Daemon heap.

### 7.6. Check version compatibility

Changing JDK or Gradle Wrapper must obey the [Gradle compatibility matrix](https://docs.gradle.org/current/userguide/compatibility.html). If Gradle cannot run on the requested JDK, the daemon will not start; increasing `-Xmx` will not fix an unsupported Java runtime error.

## 8. Other JVMs That Also Consume Memory

A multi-module build can spawn:

~~~text
Gradle Client
   |
   +-- Gradle Daemon (-Xmx2g)
          |
          +-- Test JVM #1 (-Xmx768m)
          +-- Test JVM #2 (-Xmx768m)
          +-- Java compiler fork/worker
          +-- Kotlin compiler daemon (if KGP)
          +-- JavaExec application JVM
          +-- native tools / annotation processors
~~~

This is an illustrative diagram; actual counts depend on tasks and plugin execution modes. The Gradle daemon's `-Xmx2g` does not grant a shared 2 GiB cap for the entire process tree.

### 8.1. Forked Test JVM

Gradle `Test` tasks run tests in a separate JVM from the Gradle build JVM by default. In Kotlin DSL:

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.withType<Test>().configureEach {
    maxHeapSize = "768m"
    maxParallelForks = 2
}
~~~

- `maxHeapSize` is the heap ceiling for **each test process**.
- `maxParallelForks=2` allows up to two concurrent test fork workers **within a single Test task** when workload permits.
- Two modules running tests in parallel can spawn even more Test JVMs.
- JUnit frameworks also have their own method-level parallel execution settings; do not confuse them with Gradle's `maxParallelForks`.

### 8.2. JavaExec / application run

The Application plugin creates a `run` task of type `JavaExec`, launching a separate JVM:

~~~kotlin
import org.gradle.api.tasks.JavaExec

tasks.named<JavaExec>("run") {
    maxHeapSize = "512m"
    systemProperty("app.mode", "development")
}
~~~

This snippet is for a project **that already applies the `application` plugin**; `run.maxHeapSize` is separate from `org.gradle.jvmargs`.

### 8.3. Forked JavaCompile

`JavaCompile` supports forking the compiler process:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

tasks.withType<JavaCompile>().configureEach {
    options.fork = true
    options.forkOptions.memoryMaximumSize = "1g"
}
~~~

`memoryMaximumSize` only takes effect when `options.fork = true`. Do not blindly enable forking on every module expecting guaranteed speedups: JVM startup/worker overhead and memory pressure can rise. Actual compiler JVM count depends on Gradle/toolchain/plugin implementation.

### 8.4. Kotlin compiler daemon

Projects using the Kotlin Gradle Plugin can use the **Kotlin compiler daemon** with its own memory setting:

~~~properties
kotlin.daemon.jvmargs=-Xmx1024m
~~~

According to Kotlin documentation, the compiler daemon may inherit a subset of the Gradle daemon's JVM arguments (such as `-Xmx`) when not overridden. Thus increasing `org.gradle.jvmargs` can sometimes raise the Kotlin daemon's heap ceiling too. They are **two separate processes**, not a single shared object heap.

Do not add this property to a Java-only project that does not use the Kotlin Gradle Plugin.

### 8.5. Worker API and parallel tasks

~~~properties
org.gradle.parallel=true
org.gradle.workers.max=4
~~~

These properties affect parallel execution/worker scheduling. `workers.max` **does not** mean each worker gets 1/4 of machine RAM, nor does it alter JVM `-Xmx`.

You can test reducing concurrency:

~~~bash
gradle build --max-workers=2
~~~

If the build stops OOMing and elapsed time improves, that is evidence of resource contention; you still need to identify the bottleneck process.

## 9. The CI Memory Budget Problem

Suppose a CI container has an 8 GiB limit:

| Component | Test configuration | Potential heap ceiling |
| --- | --- | --- |
| Gradle Daemon | `-Xmx2g` | ~2 GiB |
| Test process 1 | `-Xmx1g` | ~1 GiB |
| Test process 2 | `-Xmx1g` | ~1 GiB |
| Kotlin daemon | `-Xmx1g` | ~1 GiB |
| Compiler worker | Task-dependent | Can add more |
| Metaspace/native/OS | Outside Xmx | Needs headroom |

Do not compute `2 + 1 + 1 + 1 = 5 GiB` and conclude 3 GiB is guaranteed to remain free. Every JVM also uses Code Cache, Metaspace, thread stacks, direct/mapped buffers, and OS overhead. On the other hand, a JVM **does not necessarily consume its entire maximum heap** at all times.

### 9.1. Controlled sizing workflow

1. Measure **peak RSS/container memory** of a representative build.
2. Identify the number of JVM processes and each process's memory policy.
3. Inspect GC/heap metrics to determine whether heap or native memory is constrained.
4. Increase heap for **only the process** that is actually short on memory.
5. Lower `maxParallelForks`/`--max-workers` when concurrency exceeds the memory budget.
6. Leave headroom for the OS, metaspace, network/file caches, and CI runtime.
7. Compare total build time and peak memory before/after.
8. Re-verify when changing Gradle Wrapper/JDK/plugins.
9. Avoid proliferation of slightly different JVM arg profiles that create incompatible daemons.
10. For very heavy workloads, consider splitting CI jobs rather than scaling one JVM's heap indefinitely.

### 9.2. When is increasing Gradle heap helpful?

- Many projects/plugins and a large configuration model.
- Gradle daemon heap stays near max across repeated GC cycles.
- OOM actually originates inside the Gradle Daemon.
- The build runs heavy tasks/build logic inside the daemon JVM.

### 9.3. When does increasing heap NOT help?

- Dependency downloads/network latency are the bottleneck.
- A Java Test JVM is throwing OOM.
- The separate Kotlin compiler daemon lacks memory.
- OS/container OOM kill caused by **total RSS**.
- Gradle task inputs are invalidated, forcing repeated compilation.
- Build configuration is slow due to eager plugin logic.
- Disk I/O or CPU saturation.
- Multiple daemon PIDs exist due to differing JDK/Gradle versions.

## 10. Runnable Java 17 Project: Comparing Gradle Daemon vs. App JVM

This lab sets up two independent measurements:

- A typed Gradle task `inspectGradleJvm` running inside the build execution JVM, printing Gradle process PID/JDK/heap.
- A Java 17 program `demo.daemon.ProbeMain` run via `application.run` in a separate JVM, printing application PID/JDK/heap.
- Changing `org.gradle.jvmargs` to observe a new daemon while `run.maxHeapSize` stays unchanged.

### 10.1. Complete directory layout

~~~text
daemon-memory-lab/
├── settings.gradle.kts
├── gradle.properties
├── build.gradle.kts
└── src/main/java/demo/daemon/ProbeMain.java
~~~

No external dependencies are needed; the core `application` plugin suffices. Use JDK 17 and a compatible Gradle version. For a brand-new project without a Wrapper yet, the example invokes `gradle` installed on PATH.

### 10.2. settings.gradle.kts

~~~kotlin
rootProject.name = "daemon-memory-lab"
~~~

### 10.3. gradle.properties

~~~properties
org.gradle.daemon=true
org.gradle.jvmargs=-Xmx768m -XX:MaxMetaspaceSize=384m -Dfile.encoding=UTF-8
~~~

This sets a 768 MiB heap ceiling for the **Gradle build JVM**, not the application JVM.

### 10.4. Complete build.gradle.kts

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.tasks.JavaExec
import org.gradle.api.tasks.TaskAction
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.encoding = "UTF-8"
}

application {
    mainClass.set("demo.daemon.ProbeMain")
}

abstract class InspectGradleJvm : DefaultTask() {
    @TaskAction
    fun report() {
        val runtime = Runtime.getRuntime()
        println("GRADLE_INSPECTION=OK")
        println("GRADLE_PID=" + ProcessHandle.current().pid())
        println("GRADLE_JAVA_FEATURE=" + Runtime.version().feature())
        println(
            "GRADLE_HEAP_MAX_MIB=" +
                runtime.maxMemory() / (1024 * 1024)
        )
    }
}

tasks.register<InspectGradleJvm>("inspectGradleJvm") {
    group = "verification"
    description = "Prints build JVM PID, Java version and heap"
}

tasks.named<JavaExec>("run") {
    javaLauncher.set(javaToolchains.launcherFor {
        languageVersion.set(JavaLanguageVersion.of(17))
    })
    maxHeapSize = "256m"
    systemProperty("probe.role", "application")
}
~~~

**Why this code is properly scoped:**

- `inspectGradleJvm` has `@TaskAction`; it runs in **the JVM executing the Gradle task action**.
- `run` is a `JavaExec` task invoking a **different java launcher**, explicitly configured to JDK 17.
- `options.release.set(17)` guarantees Java 17 source/API targeting.
- `ProcessHandle.current().pid()` returns the real PID, not a constant.
- `Runtime.maxMemory()` measures **Java heap maximum**, not total RSS.
- `maxHeapSize="256m"` applies only to the `run` JVM.
- `inspectGradleJvm` declares no outputs, so do not expect `UP-TO-DATE`/`FROM-CACHE`; it always runs its inspection action when invoked.

### 10.5. src/main/java/demo/daemon/ProbeMain.java

~~~java
package demo.daemon;

public final class ProbeMain {
    private ProbeMain() {
    }

    public static void main(String[] args) {
        String role = System.getProperty("probe.role");
        if (!"application".equals(role)) {
            throw new IllegalStateException(
                    "Missing probe.role=application");
        }

        System.out.println("APP_PROBE=OK");
        System.out.println("APP_ROLE=" + role);
        System.out.println(
                "APP_JAVA_FEATURE=" + Runtime.version().feature()
        );
        System.out.println(
                "APP_PID=" + ProcessHandle.current().pid()
        );
        System.out.println(
                "APP_HEAP_MAX_MIB=" +
                    Runtime.getRuntime().maxMemory() / (1024 * 1024)
        );
    }
}
~~~

The code uses Java 17 APIs and only the standard library. It intentionally fails if `probe.role` is not passed, verifying the actual `JavaExec` configuration.

### 10.6. Running the Gradle JVM inspection task

From the parent directory of the project:

~~~bash
gradle -p daemon-memory-lab inspectGradleJvm --quiet
~~~

**Exact, stable stdout line:**

~~~text
GRADLE_INSPECTION=OK
~~~

In addition to that line, the task prints `GRADLE_PID=...`, `GRADLE_JAVA_FEATURE=...`, and `GRADLE_HEAP_MAX_MIB=...` with **dynamic values** from the machine/JVM. PID/heap/Daemon Java version cannot be hard-coded into expected output because they depend on runtime.

### 10.7. Running the application JVM

~~~bash
gradle -p daemon-memory-lab run --quiet
~~~

**The first three lines** of stdout from the Java program, when using the Java 17 launcher, are:

~~~text
APP_PROBE=OK
APP_ROLE=application
APP_JAVA_FEATURE=17
~~~

The program also prints `APP_PID=...` and `APP_HEAP_MAX_MIB=...`; those two numbers are not fixed. The application heap is capped around 256 MiB, while the build daemon uses `-Xmx768m`. This demonstrates **two distinct JVM/process heaps**.

### 10.8. Testing Daemon PID reuse

Run twice:

~~~bash
gradle -p daemon-memory-lab inspectGradleJvm --quiet
gradle -p daemon-memory-lab inspectGradleJvm --quiet
~~~

If the daemon stays `IDLE`, Gradle/JDK/flags do not change, and no process restart occurs, both runs usually print **the same GRADLE_PID**. If they differ, check `--status` and daemon logs; PID stability is not an absolute guarantee.

### 10.9. Changing the daemon heap

Change only `gradle.properties` to:

~~~properties
org.gradle.jvmargs=-Xmx1536m -XX:MaxMetaspaceSize=384m -Dfile.encoding=UTF-8
~~~

Then run:

~~~bash
gradle -p daemon-memory-lab inspectGradleJvm --quiet
gradle --status
~~~

Gradle typically spawns a **new** daemon matching `-Xmx1536m` instead of resizing the old daemon's heap. The build PID and measured max heap will differ. The `run.maxHeapSize=256m` setting remains unchanged; **the application does not automatically scale up to 1536 MiB**.

### 10.10. Observing a single-use daemon

~~~bash
gradle -p daemon-memory-lab inspectGradleJvm --no-daemon --info
~~~

If Gradle requires different JVM settings than the client, the log may mention a **single-use daemon**. It runs a single build and exits; it is not a daemon reused across invocations.

## 11. Verifying Java 17 Independently with javac/java

To verify the Java source **without running Gradle**, use JDK 17.

### 11.1. Linux/macOS

From inside `daemon-memory-lab`:

~~~bash
mkdir -p out
javac --release 17 -d out src/main/java/demo/daemon/ProbeMain.java
java -Xmx256m -Dprobe.role=application -cp out demo.daemon.ProbeMain
~~~

### 11.2. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force out | Out-Null
javac --release 17 -d out src\main\java\demo\daemon\ProbeMain.java
java -Xmx256m -Dprobe.role=application -cp out demo.daemon.ProbeMain
~~~

With a **Java 17 runtime**, the first three lines are:

~~~text
APP_PROBE=OK
APP_ROLE=application
APP_JAVA_FEATURE=17
~~~

The trailing PID and heap still vary. If PATH points to a Java 21 runtime, the Java feature line reflects 21 even though bytecode was compiled with `--release 17`. These standalone commands **do not verify daemon reuse**; you must run Gradle `inspectGradleJvm` to measure the Gradle build process.

### 11.3. When the repository already has a Gradle Wrapper

Linux/macOS:

~~~bash
./gradlew --version
./gradlew inspectGradleJvm --quiet
./gradlew run --quiet
~~~

Windows:

~~~bat
gradlew.bat --version
gradlew.bat inspectGradleJvm --quiet
gradlew.bat run --quiet
~~~

If a brand-new project does not yet have `gradlew`, do not run a Wrapper command and conclude the Daemon is broken. You can use an installed Gradle to generate the Wrapper and commit the complete Wrapper structure per team policy.

## 12. Benchmarking Cold vs. Warm Builds

### 12.1. Three cases to measure

| Mode | Initial state | Information gained |
| --- | --- | --- |
| Cold daemon | No compatible daemon running | JVM startup + warm-up cost |
| Warm daemon | Compatible `IDLE` daemon available | Repeated build experience |
| No-daemon | No reuse across invocations | Cost without keeping a long-lived JVM |

A benchmark that runs `gradle build` only once cannot evaluate the benefit of JVM reuse in a developer workflow.

### 12.2. Running a test

With the Wrapper:

~~~bash
./gradlew --stop

./gradlew help --info
./gradlew help --info
./gradlew help --info
~~~

The first command creates a cold-daemon condition for that Gradle version; subsequent invocations are typically warm. However, the first run also involves plugin caches, JIT, and OS filesystem caches, so **do not attribute the entire time difference solely to the Daemon**.

### 12.3. Profiling task timing

~~~bash
./gradlew assemble --profile
~~~

Gradle writes a profiling report under `build/reports/profile` depending on the Gradle version. Where organizational policy permits Build Scan:

~~~bash
./gradlew assemble --scan
~~~

Scan shows execution/configuration/cache diagnostics, though it can transmit metadata/source paths to an external service; check security policy and sharing permissions before using it.

### 12.4. How to benchmark with minimal bias

1. Use the same Gradle Wrapper and JDK.
2. Pin JVM flags, worker counts, and test forks.
3. Keep source inputs and dependencies identical.
4. Separate cold vs. warm Daemon iterations.
5. Record Configuration Cache / Build Cache states.
6. Record task outcomes (`UP-TO-DATE`/`FROM-CACHE`/executed).
7. Take multiple samples and inspect median/trend rather than a single run.
8. Measure peak RSS/GC, since a fast build that OOMs is not an improvement.
9. Do not run `--stop` between warm measurement iterations.
10. Compare under identical CPU/RAM/CI resource quotas.

## 13. Daemon, Build Cache, and Configuration Cache Are Different

| Technology | Data reused | Requires same PID? |
| --- | --- | --- |
| Daemon | JVM/classes/JIT/in-memory state | Usually requires process reuse |
| Configuration Cache | Configuration results / task graph | No |
| Build Cache | Task outputs by cache keys | No |
| Dependency Cache | Downloaded libraries/metadata | No |
| Incremental compilation | Compiles only affected parts | Not necessarily |

Example:

~~~bash
gradle test --configuration-cache
gradle test --configuration-cache
~~~

The second run can reuse configuration when inputs/compatibility allow, **even if the daemon restarted**, because the snapshot is stored in the cache. Conversely, a warm daemon does not guarantee task-graph reuse if the Configuration Cache is off.

### 13.1. These Gradle properties are not interchangeable

~~~properties
org.gradle.daemon=true
org.gradle.caching=true
org.gradle.configuration-cache=true
org.gradle.parallel=true
org.gradle.workers.max=4
~~~

These are five distinct controls:

- `daemon` governs process reuse.
- `caching` governs task output caching.
- `configuration-cache` stores configuration/task graphs.
- `parallel` enables parallel project task execution.
- `workers.max` caps Gradle workers.

Do not flip all of them on indiscriminately and attribute a speedup or OOM to `org.gradle.daemon`.

### 13.2. Up-to-date is not From-cache

~~~text
> Task :compileJava UP-TO-DATE
> Task :resources FROM-CACHE
~~~

These are **illustrative** outcomes. `UP-TO-DATE` relies on local input/output history; `FROM-CACHE` restores outputs from the Build Cache. Both are independent of whether the daemon PID was reused.

## 14. Configuring Test, Compiler, and JavaExec Memory Separately from the Daemon

### 14.1. Test heap

A conservative default for small tests:

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.withType<Test>().configureEach {
    maxHeapSize = "512m"
    maxParallelForks = 1
}
~~~

If the test suite is large and the host has RAM:

~~~kotlin
tasks.withType<Test>().configureEach {
    maxHeapSize = "768m"
    maxParallelForks = 2
    forkEvery = 0
}
~~~

`forkEvery=0` means Gradle does not replace the Test JVM after a fixed number of test classes; setting `forkEvery=1` can incur high startup overhead. Multiple `Test` tasks from different modules can still run in parallel.

### 14.2. Parallel workers

~~~properties
org.gradle.parallel=true
org.gradle.workers.max=2
~~~

Combine with Test forks to curb memory spikes, but only commit after benchmarks prove it fits. You can override via CLI:

~~~bash
gradle build --max-workers=2
~~~

Parallelism is not automatically faster if RAM is scarce or workloads contend over the same filesystem/database.

### 14.3. Compiler fork

If `JavaCompile` workers genuinely need a separate heap:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.fork = true
    options.forkOptions.memoryMaximumSize = "1g"
}
~~~

This is an extension snippet requiring the `JavaCompile` import and Java plugin. Forking every task can increase startup/RSS; do not enable it merely because the Gradle Daemon already has a large heap.

### 14.4. Kotlin daemon inheritance

The Kotlin Gradle Plugin runs a compiler daemon with its own memory setting:

~~~properties
kotlin.daemon.jvmargs=-Xmx1500m -Xms256m
~~~

Kotlin docs note that certain Gradle daemon JVM args are inherited when the Kotlin daemon does not override them, such as maximum heap. Thus raising `org.gradle.jvmargs` can sometimes raise **total potential heap** in the compiler daemon as well. Inspect process lists/GC when building Kotlin, and do not copy Kotlin properties into a Java-only demo.

## 15. Diagnosing OOM: Heap, Metaspace, and OS Kills

### 15.1. Java heap space

~~~text
java.lang.OutOfMemoryError: Java heap space
~~~

Can happen inside the Gradle Daemon, Test JVM, Kotlin daemon, forked `javac`, or application process. Determine the **task, PID, and JVM flags** before changing settings.

If the stack trace comes from a `Test` task/worker, raising the daemon heap will not fix it directly. If the main daemon is out of heap, inspect `org.gradle.jvmargs` and the root cause in build scripts/plugins.

### 15.2. Metaspace

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

can stem from too many classes/classloaders or a low Metaspace ceiling. Raising `-Xmx` (heap) does not directly raise the native metadata limit. Check `-XX:MaxMetaspaceSize`, classloader references, and plugin lifecycles.

### 15.3. OOMKilled, exit 137, and Daemon disappeared

~~~text
Gradle build daemon disappeared unexpectedly
~~~

does not prove heap was too small. The OS/container may have killed the JVM when **total RSS exceeded the cgroup limit**, without giving the JVM a chance to throw `Java heap space`.

Check:

- Daemon `out.log` and JVM crash logs (`hs_err_pid...`).
- CI job/container status (`OOMKilled`, `SIGKILL`/exit 137).
- Host memory pressure, swap, and cgroup metrics.
- Number of Test/Kotlin/compiler/Gradle worker JVMs running concurrently.
- Gradle/JDK compatibility or local daemon socket/permission issues.
- Heap/Metaspace/native memory and GC metrics.

**Warning:** in a 4 GiB container, setting Daemon `-Xmx4g` and also running Test forks creates severe pressure. Raising heap can make the OS kill the process sooner.

### 15.4. GC overhead

If a build slows down due to GC pauses, try:

- Measuring heap used/max, allocation rate, and GC count/time.
- Moderately raising heap for the specific process under pressure.
- Reducing object churn in build scripts/plugins.
- Reducing parallelism if CPU/RAM are contended.
- Checking for classloader/heap leaks if live objects grow across builds.

Do not swap garbage collectors endlessly without metrics, as JVM defaults may already be appropriate.

### 15.5. Keep GC logs and heap dumps secure

A diagnostic JDK 17 JVM option:

~~~properties
org.gradle.jvmargs=-Xmx2g -XX:MaxMetaspaceSize=512m -Xlog:gc*:file=gradle-gc.log:time,uptime,level,tags
~~~

This is **only a troubleshooting snippet**. The log file needs a writable location; multiple daemons writing to the same log filename can conflict. Consult the corresponding JDK docs. Heap dumps/logs can contain sensitive build data; store and share them under controlled access.

## 16. When Should You Stop the Daemon to Troubleshoot?

Running `gradle --stop` makes sense when:

- Testing changes to JVM/JDK/heap settings and clearing old daemons.
- Suspecting daemon state/classloader leaks and checking if a restart temporarily clears the error.
- Daemon connection/registry errors point toward a restart.
- Debugging requires a clean JVM.
- Investigating a Gradle upgrade across versions.

Do NOT:

- Stop after every `gradle test`.
- Stop to “clear the Build Cache”.
- Stop just because a task reported `UP-TO-DATE`.
- Stop simply upon seeing multiple PIDs without checking versions/flags.
- Abuse `--stop` as a permanent workaround for a memory leak.

If stopping the daemon fixes things temporarily only for the error to return after N builds, capture heap/GC logs and locate the root cause.

## 17. Groovy DSL Equivalent

`gradle.properties` is DSL-independent:

~~~properties
org.gradle.daemon=true
org.gradle.jvmargs=-Xmx768m -XX:MaxMetaspaceSize=384m -Dfile.encoding=UTF-8
~~~

The application portion of the lab can be written in Groovy `build.gradle`:

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

application {
    mainClass = 'demo.daemon.ProbeMain'
}

tasks.named('run', JavaExec) {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
    maxHeapSize = '256m'
    systemProperty 'probe.role', 'application'
}
~~~

And `settings.gradle`:

~~~groovy
rootProject.name = 'daemon-memory-lab'
~~~

This is an **alternative configuration for the application part** of the Kotlin DSL lab, excluding the typed `inspectGradleJvm` task. Keep `ProbeMain.java` intact; to inspect the daemon you can use `--status`/`jps`/`jcmd` or write a dedicated Groovy/Java task class. Do not place both `build.gradle` and `build.gradle.kts` as competing scripts in the same demo.

## 18. Symptom-Based Troubleshooting

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| First run slow, next run fast | JVM warm-up, caches, up-to-date tasks | PID, task outcomes, profile |
| Always prints "Starting a Gradle Daemon" | JVM args/JDK/version changed, daemon stopped | `--status`, logs, `gradle.properties` |
| IDE and terminal show different PIDs | Different Gradle JVM/Wrapper criteria | IDE settings, `JAVA_HOME`, version |
| Multiple Daemon processes | Multiple versions/JVM args, concurrent builds | `jps`, process flags |
| `--no-daemon` still forks a JVM | Single-use daemon to honor JVM flags | `--info` |
| Daemon heap OOM | Heap too low / leak in build logic | daemon log/GC/`jcmd` |
| Test OOM | Test worker heap too low | `Test.maxHeapSize`, test process logs |
| Kotlin OOM | Kotlin daemon memory/strategy | `kotlin.daemon.jvmargs`, KGP logs |
| JVM `Metaspace` OOM | Class metadata/classloader pressure | Metaspace settings/heap diagnostics |
| Container `OOMKilled` | Total RSS across JVMs exceeded limit | Container metrics, worker limits |
| Daemon disappeared | JVM crash/OS kill/connection issue | daemon log, `hs_err`, OS/CI events |
| Build slow despite huge heap | CPU/I/O/configuration/dependency bottleneck | `--profile`, scan, task outcomes |
| Gradle fails choosing JDK | Unsupported Gradle runtime/toolchain resolution | compatibility matrix, `--version` |
| `updateDaemonJvm` fails | Missing toolchain resolver/URLs | daemon JVM docs and settings |
| Warm daemon present but no `FROM-CACHE` | Two separate caching mechanisms | Build Cache settings, task keys |

### 18.1. Do not delete ~/.gradle indiscriminately

Deleting user-home caches/distributions causes expensive plugin/dependency re-downloads and does not fix JVM flags or plugin bugs. Run targeted diagnostics first; delete data only with evidence of corruption and full awareness of the consequences.

### 18.2. Do not apply machine-wide kill rules

An IDE's Gradle 9.x/JDK 21 daemon and a CLI's Gradle 8.x/JDK 17 daemon can legitimately coexist. Never run a blanket kill-all on Java processes if it will terminate application servers, IDEs, or test services.

## 19. Twenty Exercises with Answers

### Exercise 1. Why does the Daemon speed up repeated builds?

**Answer:** Reuses the JVM, loaded classes, JIT optimizations, and in-memory state, avoiding startup overhead.

### Exercise 2. Is the Daemon enabled by default?

**Answer:** Enabled by default on modern Gradle, starting in Gradle 3.0.

### Exercise 3. Conditions for reuse?

**Answer:** Same Gradle version, compatible Java runtime/JVM criteria/JVM settings, and an available `IDLE` daemon.

### Exercise 4. Why does changing -Xmx spawn a new PID?

**Answer:** `-Xmx` is a startup attribute; an existing JVM cannot hot-resize its max heap to match newly requested flags.

### Exercise 5. Whose memory does org.gradle.jvmargs configure?

**Answer:** The Gradle build JVM/Daemon, not `Test` or `JavaExec` by default.

### Exercise 6. JAVA_OPTS vs. org.gradle.jvmargs?

**Answer:** `JAVA_OPTS` generally applies to the client; `org.gradle.jvmargs` applies to the build JVM.

### Exercise 7. Default idle timeout?

**Answer:** Three hours, equal to 10,800,000 milliseconds per current Gradle docs.

### Exercise 8. Does gradle --status list all Gradle versions?

**Answer:** No. Only daemons of the same Gradle version executing the command.

### Exercise 9. What does gradle --stop stop?

**Answer:** Daemons belonging to that Gradle version, not all JVMs on the system.

### Exercise 10. Can --no-daemon still launch a new build JVM?

**Answer:** Yes, it may spawn a single-use daemon when client JVM options do not match the requested build JVM.

### Exercise 11. Can the Daemon JDK differ from the Java toolchain?

**Answer:** Yes, provided both the Gradle runtime and project tasks use supported JDK versions.

### Exercise 12. What does Daemon JVM criteria take precedence over?

**Answer:** When valid criteria exist, they take precedence over `JAVA_HOME` and `org.gradle.java.home` for the Daemon JVM.

### Exercise 13. Does -Xmx2g mean max RSS is 2 GiB?

**Answer:** No. Metaspace, Code Cache, thread stacks, and native/buffer memory live outside the Java heap.

### Exercise 14. Test task OOMs while Daemon has 4 GiB?

**Answer:** Inspect `Test.maxHeapSize`, workers, leaks, and the test JVM process; Daemon `-Xmx` is not directly allocated to tests.

### Exercise 15. Two test forks?

**Answer:** `maxParallelForks=2` can run two Test JVMs concurrently within one Test task; each process has its own heap limit.

### Exercise 16. Kotlin daemon memory?

**Answer:** `kotlin.daemon.jvmargs`, which can inherit some JVM flags from the Gradle daemon when not overridden.

### Exercise 17. Lab app stdout?

With `gradle -p daemon-memory-lab run --quiet`, what is the exact first line?

**Answer:**

~~~text
APP_PROBE=OK
~~~

### Exercise 18. Two runs of inspectGradleJvm show different PIDs?

**Answer:** Check Daemon stop/restart, `BUSY` state, JVM args/JDK/Gradle version, memory monitoring, or IDE vs. CLI environment.

### Exercise 19. Build in a 4 GiB container with Daemon -Xmx4g and Test workers?

**Answer:** High risk of `OOMKilled`; lower heap/workers or raise container limits appropriately based on peak RSS.

### Exercise 20. Does "Daemon disappeared unexpectedly" guarantee a heap OOM?

**Answer:** No. Inspect logs, JVM crashes, OS/container kills, socket/network/permission errors, and JDK compatibility.

## 20. Practical Application Checklist

| Check | Passing criterion |
| --- | --- |
| Gradle Wrapper | Version pinned, compatible with the build engine JDK |
| Client JVM | `JAVA_HOME`/PATH/IDE launcher clearly defined |
| Daemon JVM | Criteria or `org.gradle.java.home`/Tooling API policy clear |
| JVM reuse | PID/`--status` shows compatible idle daemon reused where appropriate |
| Heap | `org.gradle.jvmargs` sufficient for the build while leaving headroom |
| Non-heap | Metaspace, Code Cache/native/RSS accounted for |
| Test forks | `maxHeapSize` and `maxParallelForks` sized to RAM/CPU |
| Kotlin compiler | Separate JVM options/daemon process considered when using KGP |
| Java compiler | Fork options set on the right task only if needed |
| Application JVM | `JavaExec`/launcher/`maxHeapSize` not confused with Daemon |
| Parallel | `workers.max` and CI job concurrency within memory budget |
| Idle behavior | Daemon not stopped after every build; cleaned up by policy |
| Caches | Daemon, Configuration Cache, and Build Cache measured separately |
| Benchmarks | Cold/warm iterations, task outcomes, GC/peak RSS tracked |
| Diagnostics | Daemon logs, `jps`/`jcmd`, and CI/container events inspected on error |
| Security | Heap dumps/GC logs/credentials protected |
| Java 17 Lab | `inspectGradleJvm` and `ProbeMain` run, PID/heap properly scoped |

**Conclusion:** The Gradle Daemon speeds up repeated builds by **reusing the JVM running Gradle** along with JIT and in-memory state benefits. Only a daemon with a compatible Gradle version, Java runtime, and JVM startup settings is reused. Gradle Daemon memory is controlled by `org.gradle.jvmargs`, while `Test`, `JavaExec`, the Java compiler, and the Kotlin daemon each have separate JVM/memory controls. When optimizing performance or troubleshooting OOMs, measure **the exact process, task, and total memory budget** instead of blindly disabling the daemon or raising `-Xmx` everywhere.

## 21. Official Documentation References

- [Gradle — The Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html) — lifecycle, client vs. daemon, compatible JVMs, status/stop, logs, idle timeout, monitoring, criteria.
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html) — `org.gradle.jvmargs`, `org.gradle.java.home`, `org.gradle.daemon`, and property precedence.
- [Gradle — Configuring Gradle](https://docs.gradle.org/current/userguide/config_gradle.html) — heap/metaspace defaults, client `JAVA_OPTS`, separate JVMs.
- [Gradle — Improve Build Performance](https://docs.gradle.org/current/userguide/performance.html) — Daemon, heap, caches, parallel scheduling, and profiling.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/gradle_command_line.html) — `--status`, `--stop`, `--no-daemon`, `--max-workers`, `--profile`, `--scan`.
- [Gradle — Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — project Java toolchains, Daemon JVM criteria.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — supported JVM/Gradle versions.
- [Gradle — Testing Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html) — forked Test JVMs, `maxHeapSize`, `maxParallelForks`, `forkEvery`.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html) — `JavaExec` run process.
- [Gradle — JavaExec DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.JavaExec.html) — `maxHeapSize`, `jvmArgs`, `javaLauncher`.
- [Gradle — ForkOptions](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.ForkOptions.html) — forked Java compiler `memoryMaximumSize`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html) — configuration/task graph reuse.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html) — task output caching.
- [Kotlin — Compilation and Caches](https://kotlinlang.org/docs/gradle-compilation-and-caches.html) — Kotlin compiler daemon JVM arguments and inheritance.
- [Oracle Java SE 17 — jcmd](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html) — JVM diagnostics.
- [Oracle Java SE 17 — jps](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jps.html) — Java process list.
