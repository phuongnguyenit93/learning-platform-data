# Long-Lived Processes, Startup Cost, and JVM Reuse

Every time you run a Java build tool, it must initialize an execution environment: creating a process, starting the Java Virtual Machine (JVM), loading classes, reading configuration, and loading plugins. For a large build, this cost may be small compared to compilation and testing. However, when developers run many short build commands throughout the day, repeated startup time can consume a substantial portion of total wait time.

Tools like Gradle and Maven provide mechanisms to reduce that cost by reusing JVM processes. Gradle uses the Gradle Daemon; Maven can run via Apache Maven Daemon (`mvnd`). Beyond the primary build process, test runners, compilers, or workers may also run in separate JVMs with different reuse policies.

Understanding these processes helps you choose appropriate settings, reduce build time, control memory usage, and avoid confusing the daemon, build cache, configuration cache, and application runtime JVM.

## 1. Why Does JVM Startup Have a Cost?

A command such as `./gradlew build` or `./mvnw verify` does more than just compile. Before any task or goal begins, the operating system and JVM must prepare a process to run the build tool.

A JVM startup typically involves several operations:

1. The OS creates a process and sets up memory, file handles, and the initial environment.
2. The JVM initializes its runtime, heap, garbage collector, threads, and core components.
3. The JVM loads required classes and initializes classloaders and base libraries.
4. The build tool loads Gradle/Maven core, plugins, and build logic.
5. The build tool reads configuration, resolves certain metadata/dependencies, and prepares work.
6. During execution, the JVM may compile hot code paths into machine code via the Just-In-Time (JIT) compiler.

Not every step occurs strictly sequentially; the JVM and build tool may perform some work in parallel. Still, all of them incur overhead before core build work starts.

### 1.1. Cold Start and Warm Run

A **cold start** is a run when no suitable running build process is available. The tool must start a JVM and load required components.

A **warm run** is a subsequent run that can reuse an existing build process, already-loaded classes, JIT optimizations, and ready data/caches.

Illustrative example:

```text
First run:
  invoke Gradle Wrapper
    -> start client JVM
    -> start Gradle Daemon
    -> load Gradle and plugins
    -> configure build
    -> execute tasks

Subsequent run:
  invoke Gradle Wrapper
    -> connect to active Gradle Daemon
    -> configure new invocation
    -> execute tasks
```

The daemon can reduce JVM startup and tool-loading overhead. It does not mean subsequent builds skip every step: each invocation still processes the new request, configures the build per the active mechanism, and executes necessary tasks.

### 1.2. JVM Warm-Up and JIT

The JVM can optimize frequently executed code paths using the JIT compiler. When a process lives long, hot paths in Gradle/Maven and plugins can be progressively optimized. This helps make subsequent runs faster.

Do not treat warm-up as a guarantee that every subsequent build will be faster. Different builds may execute different plugins or code paths; a new process must still load classes and warm up needed paths. Compilation, testing, I/O, and dependency resolution can still dominate total time.

## 2. What Parts Make Up Total Build Time?

A build command's duration can be broken down into groups for analysis:

| Cost Category | Examples | Mechanisms That Can Help |
|---|---|---|
| Process/JVM startup | Creating process, initializing JVM, loading base classes | Gradle Daemon or Maven Daemon (`mvnd`). |
| Build tool initialization | Loading Gradle/Maven core, plugins, and build logic | Reusing the daemon; avoiding unnecessary plugins. |
| Configuration | Reading settings, build scripts, POMs, profiles, and project configuration | Gradle Configuration Cache; lean Maven configuration and suitable plugins. |
| Dependency resolution | Locating metadata, downloading POMs/module metadata and artifacts | Dependency cache, repository mirrors, pinned versions, and sensible cache management. |
| Task/goal execution | Compilation, resource processing, testing, packaging | Incremental builds, build cache, parallelism, and task optimization. |
| Worker/fork startup | Separate JVMs for tests, compilers, or plugins | Reusing workers where supported; avoiding unnecessary forks. |
| I/O and environment | Reading/writing files, network, containers, databases | Suitable workspace/caches, adequately provisioned runners, and stable environments. |

The daemon mainly affects process/JVM startup and part of build tool initialization. It does not replace the configuration cache, build cache, dependency cache, or incremental compilation.

## 3. What Is the Gradle Daemon?

The Gradle Daemon is a long-lived background JVM process that executes Gradle builds. When you run the Gradle Wrapper, the client starts or locates a compatible daemon and sends the build request to it.

In the standard model:

```mermaid
flowchart TD
    T["Terminal / CI job"] --> W["Gradle Wrapper / client"]
    W -->|"send build request"| D["Gradle Daemon JVM"]
    D --> S["Read settings and configure projects"]
    S --> G["Build task graph"]
    G --> X["Execute tasks"]
    X --> R["Return result to client"]
```

The client is responsible for establishing the connection and forwarding the request. The daemon performs most of the build work. Once an invocation finishes, the daemon can remain idle to serve another invocation.

### 3.1. The Daemon Is Not a Single Build Session

The daemon is long-lived, yet every Gradle command remains a separate build invocation. Gradle should not rely on static variables or arbitrary leftover state from a previous build to determine the outcome of a later build.

Build scripts and plugins must behave correctly when invoked multiple times within the same daemon. If a plugin stores mutable state in static fields or assumes a fresh process per build, bugs may surface only when the daemon is reused.

Gradle designs the daemon to support multiple build invocations while providing build isolation and state management mechanisms. Plugins must still follow the API and avoid relying on global state outside the contract.

### 3.2. The Daemon Is Enabled by Default

In modern Gradle versions, the daemon is enabled by default. You can verify or configure it with:

```properties
# gradle.properties
org.gradle.daemon=true
```

Usually you do not need this line because it is on by default. You can disable the daemon for a single invocation via:

```bash
./gradlew build --no-daemon
```

Or configure:

```properties
org.gradle.daemon=false
```

Disabling the daemon can be useful when investigating bugs tied to long-lived processes or in certain special environments. For daily development, daemon reuse typically cuts startup overhead.

### 3.3. `--no-daemon` Does Not Always Mean Using Only the Client JVM

If Gradle requires JVM arguments different from the client's JVM, it may spawn a **single-use daemon** for that invocation. This process serves only the current build and then exits.

Thus, `--no-daemon` means Gradle will not reuse a persistent background daemon for the invocation; it does not guarantee avoiding another JVM process altogether. When diagnosing startup, observe actual processes and JVM options rather than relying solely on the flag name.

## 4. How Does Gradle Choose Which Daemon to Reuse?

Gradle needs a daemon compatible with the current request. Factors such as Gradle version, Java home/runtime, and JVM arguments affect reusability.

For example, the following commands may require different daemons:

```text
Build A:
  Gradle 8.x
  JDK 17
  -Xmx2g

Build B:
  Gradle 8.x
  JDK 21
  -Xmx4g
```

These two invocations have different JVM requirements and cannot implicitly share the same daemon. Gradle may start a new matching daemon; the old daemon may remain idle until it times out or is stopped.

Having many different daemon configurations on the same machine can leave multiple daemons alive and consuming memory. Standardize the Gradle version, JDK running Gradle, and JVM arguments across the team where possible.

## 5. Configuring the JVM Running the Gradle Daemon

Gradle distinguishes the JVM running the client from the JVM running the daemon. Common settings include:

| Setting | Role |
|---|---|
| `JAVA_HOME` | Default JDK/JRE used by scripts or tools to launch the JVM, depending on installation. |
| `org.gradle.java.home` | Specifies the Java home for the Gradle build/daemon in Gradle configuration. |
| `org.gradle.jvmargs` | JVM arguments for the Gradle Daemon, such as heap, metaspace, and system properties. |
| `GRADLE_OPTS` | JVM options for the Gradle client process in launch methods supporting this variable. |
| `JAVA_OPTS` | JVM options used by launcher scripts or the environment depending on implementation. |

Example in `gradle.properties`:

```properties
org.gradle.jvmargs=-Xmx2g -XX:MaxMetaspaceSize=1g -Dfile.encoding=UTF-8
```

`-Xmx2g` sets a 2 GB maximum heap limit for the configured JVM; `MaxMetaspaceSize` caps metaspace; `file.encoding` sets the default process encoding per the corresponding Java configuration.

Do not copy a huge set of JVM arguments blindly onto every machine. Heap set too low can trigger `OutOfMemoryError`; heap set too high can starve the system of RAM and impact test workers or other processes. Tune based on build size, worker count, and runner memory.

### 5.1. `org.gradle.java.home` and Java Toolchains Are Different

These two concepts are often confused:

- `org.gradle.java.home` selects the JDK used to run the Gradle Daemon.
- A Java toolchain selects the JDK/toolchain used by tasks such as compile or test per project configuration.

Example:

```properties
# gradle.properties
org.gradle.java.home=C:/Java/jdk-21
```

And in the build script:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

In this example, Gradle runs on JDK 21 while the project requests a Java 17 toolchain for supported Java tasks. Selecting a toolchain does not automatically switch the daemon to JDK 17.

Separating these two settings lets the build tool use a suitable runtime while the project still compiles and tests against the Java version supported by the product.

## 6. Stopping and Inspecting the Gradle Daemon

The Gradle daemon normally stops automatically after an idle period per Gradle policy. You can also check status or request stopping daemons.

```bash
# List running daemons for the current Gradle version
./gradlew --status

# Stop Gradle daemons matching the invoked wrapper/version
./gradlew --stop
```

After stopping, the next invocation may have to start a new daemon and pay the cold start cost again. Stopping daemons is useful when:

- Changing the JDK or JVM arguments and wanting to eliminate old processes.
- Investigating stateful plugins or memory leaks.
- Multiple unneeded daemons are running on the machine.
- Memory needs to be freed before a heavy workload.
- Changing the environment and verifying the build uses a fresh process.

You do not need to stop the daemon after every build. Doing so eliminates reuse benefits and slows down short commands.

## 7. Gradle Daemon vs. Build Cache and Configuration Cache

The daemon and caches solve different costs.

| Mechanism | What Does It Reuse? | Does It Skip JVM Startup? |
|---|---|---|
| Gradle Daemon | Active JVM process and build tool runtime. | Can reduce JVM/build tool startup cost for later invocations. |
| Up-to-date checking | Existing task outputs when inputs/outputs are unchanged. | No. |
| Build cache | Stored task outputs in local or remote cache. | No. |
| Configuration cache | Stored build configuration results. | No. |
| Dependency cache | Downloaded dependency metadata and artifacts. | No. |

These mechanisms can work together. For example, an invocation runs in a warm daemon, Gradle loads the configuration cache, compile tasks are marked up-to-date, and another task fetches outputs from the build cache. Each mechanism saves a different piece of work.

If a build remains slow even with daemon reuse, inspect configuration, dependency resolution, and task execution rather than focusing solely on JVM startup.

## 8. JVM Reuse for Tests in Gradle

The Gradle Daemon does not necessarily run tests directly in its own JVM. The `Test` task typically launches one or more separate worker JVMs to execute tests.

```mermaid
flowchart TD
    D["Gradle Daemon"] --> T["Test task"]
    T --> W1["Test worker JVM 1"]
    T --> W2["Test worker JVM 2"]
    W1 --> A["A group of test classes"]
    W2 --> B["A group of test classes"]
```

Isolating test processes provides partial JVM state isolation and enables parallel test execution. Workers can be reused across multiple test classes within the task per configuration.

### 8.1. `maxParallelForks`

`maxParallelForks` limits how many test worker JVMs run concurrently for a `Test` task.

```groovy
tasks.withType(Test).configureEach {
    maxParallelForks = 2
}
```

Increasing forks can shorten test times if sufficient CPU and memory exist, though each worker JVM consumes its own resources. If each worker requires a large heap, adding forks can exhaust RAM, cause swapping, or slow down tests.

### 8.2. `forkEvery`

`forkEvery` limits how many test classes run in one worker JVM before Gradle spawns a new process.

```groovy
tasks.withType(Test).configureEach {
    forkEvery = 100
}
```

The default value `0` means no limit on test classes per worker under this threshold within the task's worker lifecycle. Setting a non-zero value can limit the impact of leaked state across test classes or memory leaks in test frameworks, at the cost of extra JVM startup overhead.

Do not set `forkEvery = 1` just to mask flaky tests. That spawns a new process for every test class and can severely slow down the suite. Find the root cause of state leakage first.

### 8.3. Test Worker JVM Configuration

Test workers can have their own JVM arguments and heap settings:

```groovy
tasks.withType(Test).configureEach {
    maxHeapSize = '1g'
    jvmArgs '-Dfile.encoding=UTF-8'
}
```

This configures the JVM running tests, not the Gradle Daemon JVM. If the daemon has a 2 GB heap and two test workers each have a 1 GB max heap, total memory can exceed 2 GB plus per-process and OS overhead.

## 9. Gradle Worker API and Process Isolation

Plugins or tasks can use the Gradle Worker API to execute work in parallel or in isolation. Common isolation modes:

- `noIsolation`: workers share a JVM/classloader context suitable for the task; lower process overhead, but requires attention to state and thread safety.
- `classLoaderIsolation`: workers get separate classloaders, useful when classpath isolation is needed without a separate OS process.
- `processIsolation`: workers run in separate JVM processes, allowing separate JVM arguments and classpaths.

Process isolation increases isolation while paying process creation and memory costs. Classloader isolation is lighter, though it provides no OS process boundary.

The Worker API is a mechanism for plugins/tasks, distinct from the Gradle Daemon and the `Test` task. Do not spawn a new process for tiny operations if startup overhead exceeds the actual work.

## 10. Compiler Process Reuse

The Java compiler can run inside Gradle's JVM or fork into a separate process depending on task and plugin configuration.

Gradle example:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.fork = true
    options.forkOptions.memoryMaximumSize = '1g'
}
```

`fork = true` instructs the compiler to run in a separate process with the configured fork options. This helps isolate compiler memory or runtime options, while adding process overhead. For small builds, forking may offer no benefit; for large compilations or custom JVM/compiler options, it can be appropriate.

Gradle manages compiler execution via worker/process mechanisms; how processes are retained or reused depends on the task, version, and configuration. Do not assume a compiler process always stays alive like the Gradle Daemon.

### 10.1. Toolchains and Compiler Processes

If a project uses a Java toolchain, the compiler is selected according to the toolchain rather than defaulting to the JDK running the daemon. This lets builds run on a newer daemon JDK while still compiling with the target JDK specified.

When investigating slow compilation, separate factors: cold/warm daemon, forked vs. in-process compiler, source file count, annotation processors, classpath, incremental compilation, and I/O.

## 11. Maven: A JVM per Maven Invocation

When running standard Maven:

```bash
./mvnw clean verify
```

The Maven Wrapper ensures the project-declared/downloaded Maven version is used, but the wrapper does not turn Maven into a long-lived daemon. A standard Maven invocation launches a JVM for the Maven process, executes the lifecycle, and exits.

If you repeatedly invoke separate Maven commands, such as:

```bash
./mvnw validate
./mvnw test
./mvnw package
```

each command may have to start Maven/JVM and re-configure the project. If the goal is sequential lifecycle phases, you can usually combine them into a single invocation:

```bash
./mvnw package
```

Maven will run through the phases preceding `package` in the default lifecycle. Combining commands avoids repeated startup/configuration and ensures phases execute in one invocation.

## 12. Maven Daemon (`mvnd`)

Apache Maven Daemon, typically invoked with the `mvnd` command, provides a long-lived Maven process to reduce startup costs between invocations. It can keep the JVM and Maven runtime loaded so subsequent runs do not initialize from scratch.

Conceptual model:

```mermaid
flowchart TD
    C["Terminal / CI"] --> M["mvnd client"]
    M -->|"send request"| D["Maven Daemon JVM"]
    D --> P["Read POMs and configure Maven"]
    P --> L["Run lifecycle and plugin goals"]
    L --> R["Return result"]
```

Maven Daemon is a separate tool/launcher; standard `mvnw` does not automatically enable a daemon. To use `mvnd`, install or integrate it according to your development environment guidelines and run the `mvnd` command.

Common Maven Daemon commands include:

```bash
# Run Maven through the daemon
mvnd clean verify

# View daemon status
mvnd --status

# Stop daemons
mvnd --stop
```

Exact flag syntax may vary by version and installation; check `mvnd --help` for your version.

### 12.1. When Is `mvnd` Useful?

`mvnd` can be useful when:

- Developers run many short Maven builds within the same work session.
- An IDE or script frequently invokes Maven repeatedly.
- The build has significant Maven/JVM startup cost relative to execution time.
- The environment can keep the daemon alive across invocations.

If you run only a single long build inside a single-use runner, cross-invocation startup savings will be small. In that case, optimizing dependency resolution, plugins, tests, and task execution will have greater impact.

## 13. Maven Surefire and Failsafe JVM Forks

Maven can run tests inside Maven's JVM or fork separate JVMs depending on plugins and configuration. Surefire handles unit tests; Failsafe typically handles integration tests.

### 13.1. `forkCount`

`forkCount` controls how many test JVM processes can run concurrently. Example:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <forkCount>2</forkCount>
    </configuration>
</plugin>
```

Two forks can run tests in parallel when configuration and conditions permit. Each process has its own heap, classloader, and overhead. Increasing `forkCount` can improve throughput while also increasing memory pressure and resource contention.

### 13.2. `reuseForks`

By default, Surefire typically reuses a forked JVM across multiple test classes within the same execution. You can configure:

```xml
<configuration>
    <forkCount>1</forkCount>
    <reuseForks>true</reuseForks>
</configuration>
```

When `reuseForks` is `true`, the process is kept to run multiple test classes, lowering startup cost. When `false`, Surefire can spawn a new fork per test class, increasing process isolation at higher startup cost.

Do not disable reuse merely to work around improperly handled shared state. Fix tests to be independent and clean up thoroughly first. Change fork/reuse only for a clear technical reason.

### 13.3. Test Fork JVM Options

Surefire can pass JVM arguments via `argLine`:

```xml
<configuration>
    <argLine>-Xmx1g -Dfile.encoding=UTF-8</argLine>
</configuration>
```

These options apply to forked test JVMs, not the Maven JVM. `MAVEN_OPTS` or `.mvn/jvm.config` are commonly used to configure the Maven JVM; do not confuse the two scopes.

## 14. Maven Compiler Plugin and Forking the Compiler

The Maven Compiler Plugin provides a `fork` option to invoke a separate compiler process in certain configurations:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <fork>true</fork>
        <meminitial>256m</meminitial>
        <maxmem>1g</maxmem>
    </configuration>
</plugin>
```

Parameter names and support depend on the plugin and compiler versions. Forking the compiler may be necessary when using an external executable/compiler or independent memory limits. It also adds process creation and startup overhead.

If Maven runs on the right JDK with no special requirements, in-process compilation can be simpler. Measure time and memory before enabling `fork` just out of a belief that more JVMs are always faster.

## 15. JVM Options for Maven

Ways to configure the JVM running Maven:

- `MAVEN_OPTS`: environment variable holding JVM arguments for the Maven launcher.
- `.mvn/jvm.config`: file in the repository holding JVM arguments used by the Maven Wrapper/launcher as supported by the Maven version.
- Toolchain/plugin configuration: selects the JDK or compiler for specific tasks.

Example `.mvn/jvm.config`:

```text
-Xms512m
-Xmx2g
-Dfile.encoding=UTF-8
```

This file can be committed if its values are safe project-wide defaults. Do not put secrets or personal local paths inside it.

If using `mvnd`, check how your Maven Daemon version reads JVM arguments and daemon configuration; do not assume every `mvn` launcher variable is interpreted identically by `mvnd`.

## 16. JVM Reuse and Memory Cost

Long-lived processes cut startup cost at the expense of retaining memory between invocations. A Gradle Daemon holds heap, metaspace, threads, classloaders, and in-memory caches. Each test worker or compiler fork also carries its own memory footprint.

Example runner layout:

```text
Gradle Daemon:       max heap 2 GB
Test worker 1:       max heap 1 GB
Test worker 2:       max heap 1 GB
IDE:                 uses additional memory
Container/OS:        needs memory for native overhead and page cache
```

Heap limits do not equal total actual memory. Each JVM also uses metaspace, code cache, thread stacks, direct buffers, and native memory. Memory-constrained containers may kill processes even before any individual heap hits `-Xmx`.

### 16.1. Why Can Increasing Workers Slow Down a Build?

Adding parallelism helps only with enough CPU, memory, and I/O. If too many JVMs run at once:

- CPUs become oversubscribed and threads contend.
- Heap and native memory grow, triggering heavy GC or swapping.
- Tests sharing databases/files/ports collide.
- Disk and network become overloaded.
- Daemons and workers compete for memory with the IDE or other apps.

Increase `maxParallelForks`, `forkCount`, or worker counts incrementally and measure on a real runner.

### 16.2. Limiting Gradle Worker Count

Gradle can cap concurrent workers:

```properties
org.gradle.workers.max=4
```

The right value depends on CPU, RAM, task types, and test parallelism. If `Test` tasks fork multiple JVMs themselves, account for total processes rather than just the Gradle worker count.

## 17. Benefits and Risks of Long-Lived Processes

| Aspect | Benefit | Risks / Needs Management |
|---|---|---|
| Startup | Reduces repeated JVM startup and build tool loading. | New daemons still pay cold start when no compatible daemon exists. |
| Warm-up | Can leverage loaded classes and JIT optimizations. | No guarantee every code path is warmed up. |
| Memory | Caches and runtime remain ready for later invocations. | Retains heap/metaspace and native memory while idle. |
| Frequent invocations | Faster when IDEs/scripts invoke builds repeatedly. | Stateful plugins or memory leaks can accumulate. |
| Isolation | Separates build daemon from client; test workers can isolate processes. | Multiple processes increase complexity and memory footprint. |
| CI | Helpful on persistent runners or multi-invocation jobs. | Ephemeral runners see little cross-job reuse benefit. |
| Security | Processes run under controllable users/identities. | Shared agents might retain workspaces, caches, or sensitive credentials. |

## 18. When to Reuse vs. When to Start a Fresh Process

Reuse is generally appropriate when:

- Many short build invocations run back-to-back.
- Plugins and build logic follow APIs without relying on stale state.
- JDK/JVM arguments are standardized.
- The runner has enough memory to keep daemons idle.
- Tests run reliably inside reused workers.

A fresh process or separate fork may be appropriate when:

- State or runtime dependency isolation is required.
- A plugin, compiler, or test framework has a confirmed memory leak.
- Tests require different JVM arguments or JDKs.
- Process isolation is needed for protection or reproducing a bug.
- An operation has side effects and cannot safely share a runtime.

Do not treat spawning new processes as a universal fix for every bug. If a test depends on ordering or a plugin leaks state improperly, a fresh fork may only mask the symptom.

## 19. CI: Are Daemons Useful on Runners?

Effectiveness depends on runner lifecycle.

### 19.1. Persistent Runners

Long-lived runners handling multiple builds can benefit from daemon reuse across invocations or jobs when user, Gradle version, JDK, and JVM arguments match. Maven Daemon can similarly help when many Maven invocations run on that runner.

However, you must manage memory, workspace cleanup, cache ownership, and permissions between jobs. Runners must not retain secrets or sensitive build state after a job finishes.

### 19.2. Ephemeral Runners/Containers

Runners created fresh for each job typically do not preserve daemons to the next job. The daemon can still help if a single job runs multiple invocations, though cross-job benefit disappears when the container/process is destroyed.

In such environments, combining needed phases/tasks into a single invocation reduces repeated startup. For example, run `./gradlew clean build` rather than calling `clean`, `test`, `jar`, and `check` separately when the goal is a combined build.

### 19.3. Never Share Daemons Across Different Trust Levels

Build scripts and plugins are executable code. Untrusted code from pull requests must never run under the same user or environment with access to daemons, workspaces, caches, and secrets of release pipelines.

Separate runners/users or use ephemeral environments for untrusted jobs. Daemon reuse is a performance optimization; it does not replace security boundaries between jobs.

## 20. Impact of Environment and JVM Arguments on Daemon Reuse

If an invocation uses a different JDK or JVM arguments, Gradle may need a different daemon. This can leave multiple idle daemons behind.

Common causes:

- One project sets a different `org.gradle.java.home` from another.
- Developers use different Gradle versions via wrappers.
- `org.gradle.jvmargs` differs across projects or users.
- The IDE and terminal launch Gradle with different JDK environments.
- Multiple builds request different system properties or heap sizes.

Standardize shared settings across projects or user environments per team policy. For single-build settings, weigh the scope to avoid spawning unnecessary daemons.

If changing `JAVA_HOME` still hits an old daemon, verify the daemon's actual JVM and Gradle settings. To eliminate old daemons during investigation, run `./gradlew --stop` and re-run with the chosen environment.

## 21. Measuring Startup Cost and Reuse Benefits

Do not judge how much a daemon helps from a single run. Measure cold and warm invocations under equivalent conditions.

A simple measurement:

```bash
# Stop daemons to create a cold start condition
./gradlew --stop

# First run
./gradlew help

# Next run, where the daemon can be reused
./gradlew help
```

Measure duration with shell tools or CI timing. Repeat several times and compare medians instead of relying on a single sample. Ensure no differing dependency updates or network downloads occur between runs.

With Gradle, you can use:

```bash
./gradlew build --profile
```

or build scans if permitted by the project and organization. These reports distinguish configuration, task execution, and time-consuming sections. Do not share build scans containing internal information without reviewing access controls and collected data.

With Maven, use Maven or CI timing logs to inspect phase/plugin durations. When comparing `mvn` and `mvnd`, keep Maven version, JDK, repository cache, arguments, and workspace identical.

### 21.1. Comparing Properly

When comparing:

1. Use the same source revision and build arguments.
2. Keep the same JDK, Gradle/Maven version, and dependency cache.
3. Distinguish a cold daemon from a warm daemon.
4. Do not compare a clean build against an incremental build.
5. Measure startup/configuration separately from task execution if possible.
6. Record memory and process count, not just elapsed time.

The daemon noticeably helps short invocations more than long builds. If compilation/tests take 95% of total time, shaving 2 seconds off startup has a smaller overall impact than optimizing task execution.

## 22. Starter Configuration for Gradle

A minimal starting configuration might be:

```properties
# gradle.properties
org.gradle.daemon=true
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
org.gradle.workers.max=4
```

This is only an illustrative starting point. Adjust `-Xmx` and worker counts to match actual memory and CPU. Not every project needs to explicitly set `org.gradle.daemon=true` since it is typically the default.

In the build script:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(Test).configureEach {
    maxParallelForks = 2
    maxHeapSize = '1g'
}
```

Remember potential total memory covers the daemon, test workers, compiler/worker processes, IDE, and OS. If a runner has only 4 GB RAM, two 1 GB test workers alongside a 2 GB daemon can cause severe memory pressure.

## 23. Overview Configuration for Maven and Maven Daemon

For standard Maven, `.mvn/jvm.config` can hold shared JVM arguments:

```text
-Xms512m
-Xmx2g
-Dfile.encoding=UTF-8
```

With Surefire, configure test JVMs separately:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
        <argLine>-Xmx1g -Dfile.encoding=UTF-8</argLine>
    </configuration>
</plugin>
```

If frequent short Maven invocations are a bottleneck, evaluate `mvnd` in a test environment. Check daemon status, JVM options, and plugin compatibility for your exact version. Do not migrate an entire pipeline to Maven Daemon without measuring startup, memory, and behavior on real runners.

## 24. Common JVM-Process-Related Issues

| Symptom | Possible Cause | Resolution Direction |
|---|---|---|
| Every Gradle command starts a new daemon | Incompatible Gradle/JDK/JVM arguments across invocations or old daemon stopped. | Standardize wrapper, Java home, and `org.gradle.jvmargs`; check `--status`. |
| Gradle build is slow even with a running daemon | Time is mainly in configuration, dependency resolution, or task execution. | Use profiles/build scans and task logs; optimize the slow area. |
| Machine has many Gradle daemons | Multiple Gradle versions, JDKs, or differing JVM args. | Check `--status`, unify configuration, and stop unneeded daemons. |
| Daemon runs out of memory | Low heap, stateful plugins, large builds, or too many workers/processes. | Inspect heap/GC, lower concurrency, or adjust memory based on evidence. |
| Test suite slows down after increasing forks | Extra JVM startups, memory pressure, or I/O contention. | Re-measure fork counts, reduce processes, or improve isolation. |
| Tests pass on fresh fork but fail on reuse | Shared state, static mutable state, or incomplete cleanup. | Fix test isolation; use fresh forks only when a deliberate process boundary is needed. |
| Every Maven command starts slowly | Standard Maven spawns a new JVM per invocation. | Combine phases into one invocation or evaluate `mvnd`. |
| Maven tests spend heavy time on startup | Surefire spawns too many forks or `reuseForks=false`. | Review `forkCount`, `reuseForks`, and isolation requirements. |
| Build uses an unexpected JDK | Daemon JVM and Java toolchain are confused. | Check `JAVA_HOME`, `org.gradle.java.home`, toolchain, and test/compiler JDKs. |
| CI build is killed even though heap is not full | Total process memory exceeds container/runner limits due to native overhead and multiple JVMs. | Lower parallelism, sum total process memory, and adjust runner limits. |

## 25. Investigation Workflow for Startup or JVM Reuse Issues

1. **Identify which process is slow.** Client JVM, Gradle Daemon, Maven JVM, test worker, or compiler fork?
2. **Record versions and runtimes.** Gradle/Maven, JDK, JVM arguments, and OS.
3. **Separate cold and warm runs.** Compare the first run after stopping daemons with the next invocation.
4. **Observe process counts.** Check active daemons, test workers, and compiler/worker JVMs.
5. **Measure each part.** Configuration, dependency resolution, compilation, tests, and packaging.
6. **Inspect memory.** Heap, metaspace, native memory, container limits, and worker count.
7. **Test narrow configuration changes.** Alter one factor at a time, such as daemon, fork count, or heap.
8. **Verify correctness.** Builds/tests must yield identical results; never sacrifice isolation or reproducibility just to cut startup.

When suspecting a daemon holds stale state, stop the daemon and re-run. If the error disappears, that is a clue to inspect plugins, build logic, or environment—not proof that the daemon should stay permanently disabled.

## 26. Common Misconceptions

### "Gradle Daemon is the build cache"

No. The daemon keeps the JVM/build runtime alive. The build cache stores task outputs for reuse. Both mechanisms can work together.

### "Configuration Cache keeps the JVM running long-term"

No. Configuration Cache stores build configuration results. The daemon is the JVM process. Configuration cache can be used both when a daemon is reused and when a fresh daemon starts.

### "Disabling the daemon always makes builds cleaner and more accurate"

No. Disabling the daemon can help investigate certain state or memory issues, but it does not fix broken build logic. It also increases startup cost and may still require a single-use daemon to apply JVM options.

### "Java toolchain picks the JVM running Gradle"

No. Toolchains pick the JDK for configured tasks/tools. The Gradle Daemon has its own runtime JVM selected via environment or `org.gradle.java.home`.

### "Every test class always runs in a brand-new JVM"

No. Gradle Test workers and Maven Surefire can typically reuse processes across multiple test classes. Fork/reuse settings determine isolation level and startup cost.

### "More JVMs always make builds faster"

No. Parallelism improves throughput when CPU/RAM allow, whereas too many processes cause memory pressure, context switching, and I/O contention.

### "Maven Wrapper automatically creates a Maven Daemon"

No. Maven Wrapper selects/downloads the Maven distribution. Maven Daemon (`mvnd`) is a separate execution method that must be installed and invoked accordingly.

## 27. Practice: Observing Startup Cost and JVM Reuse

In a Gradle project with a Wrapper, try:

1. Run `./gradlew --stop` to stop matching daemons.
2. Run `./gradlew help --info` and record the cold start time.
3. Re-run `./gradlew help --info` and observe daemon reuse.
4. Run `./gradlew --status` to inspect active daemons.
5. Try `./gradlew help --no-daemon` and observe the process used.
6. Change the JDK or `org.gradle.jvmargs` in a test environment; observe daemon reuse behavior.
7. Configure a `Test` task with varying `maxParallelForks` values and compare duration and memory.
8. Try a small `forkEvery` in a sample test project to observe startup cost, then restore sensible settings.
9. If Maven is available, run the same phase via `./mvnw` multiple times and record timings.
10. If `mvnd` is supported, compare it with standard Maven under identical conditions and inspect daemon status.

After practicing, answer for yourself:

- Which costs differ between a cold start and a warm run?
- What roles do the Gradle client and Gradle Daemon perform?
- Why can `--no-daemon` still spawn a single-use daemon?
- How does `org.gradle.java.home` differ from a Java toolchain?
- How does the Gradle Daemon differ from a Test worker JVM?
- How do `maxParallelForks` and `forkEvery` affect startup and memory?
- Is Maven Wrapper a Maven Daemon?
- When is `mvnd` beneficial and when is its benefit small?
- Why can adding JVMs slow down a build?
- How do you separate startup cost from configuration and task execution time?

## 28. Conclusion

Long-lived processes reduce the cost of creating JVMs, loading build tools, and warming runtimes across invocations. The Gradle Daemon is the background process serving Gradle builds; standard Maven starts a JVM per invocation, while `mvnd` provides a Maven Daemon to reuse the runtime. Test runners, compilers, and the Worker API may use separate JVMs/processes with distinct fork and reuse policies.

JVM reuse generally benefits developers and runners handling multiple builds, provided JDK/JVM arguments, memory, worker counts, and isolation are well managed. Distinguish the daemon from build cache, configuration cache, and dependency cache; measure cold/warm runs under equivalent conditions; and increase forks/parallelism only when resources permit. Understanding which processes run and where costs reside lets you choose configurations that speed up builds while preserving stable, reproducible outcomes.
