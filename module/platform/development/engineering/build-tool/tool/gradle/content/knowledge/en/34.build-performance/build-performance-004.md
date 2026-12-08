# Parallel Task Execution, Worker Limits, and Resource Control in Gradle

## 1. Goal: Faster Execution Without Breaking Correctness

In a Java build, Gradle may need to compile multiple modules, run unit tests, generate code, run quality checks, build JARs, and package the application. Some independent tasks can run concurrently; others depend on the outputs of earlier tasks. Even when independent at the code level, tasks can still contend for CPU, memory, disk, network, TCP ports, the Docker daemon, or a database.

**Parallelism is not an end in itself.** The goal is reducing wait time **without corrupting results, causing flaky tests, exhausting RAM, or destabilizing CI**. Before increasing parallelism, answer:

- Do tasks share data dependencies? Can they safely run concurrently?
- Does `--max-workers` match actual CPU quota and available memory?
- Will `Test.maxParallelForks` spawn more JVMs than the runner can sustain?
- Does the Worker API genuinely speed up a large task, or just add overhead?
- Does a shared resource need `BuildService.maxParallelUsages`?
- Does the Configuration Cache alter how tasks run concurrently within the same subproject?
- Have you measured the impact on an equivalent workload and cache state?

This lesson uses a **runnable Java 17 multi-project example**, compares `--parallel`, `--no-parallel`, and `--max-workers`, and then dives into forked test processes, the Worker API, shared build services, resource budgeting, and CI.

## 2. Levels of Parallelism: Do Not Mix Them Up

| Layer | Mechanism | Scope | Key consideration |
| --- | --- | --- | --- |
| Parallelism across Gradle tasks | `--parallel`, `org.gradle.parallel` | Task scheduler | Eligible tasks only; respects dependency graph |
| Build-wide worker cap | `--max-workers`, `org.gradle.workers.max` | Invocation/scheduler | Caps worker capacity, **not** RAM or OS thread count |
| Splitting a task into work items | `WorkerExecutor` | Custom task/plugin | `noIsolation`, `classLoaderIsolation`, `processIsolation` |
| Forking multiple Test JVMs | `Test.maxParallelForks` | Individual Gradle `Test` task | Caps test processes, coordinated with max workers |
| Parallelism inside test engine | JUnit Jupiter/framework config | Inside test JVM | Method/class execution may spawn its own threads |
| Multiple builds in CI | CI parallel jobs/runners | Multiple Gradle invocations | One job's `--max-workers` does not throttle another job |
| Parallelism in external tools | Docker/BuildKit, compilers, Node/native apps | External processes | Tools manage their own thread/process pools and limits |

**Distinguishing example:** a build using `--parallel` and `--max-workers=2` may pick tasks from two subprojects at once. If one of those tasks is `Test` with `maxParallelForks=2`, Gradle coordinates the test JVMs against the overall worker limit—not “2 Gradle workers × 2 test forks = guaranteed 4 JVMs”. Meanwhile, an external tool can spawn many threads inside a single worker slot. Inspect **each layer accurately**.

### 2.1. Three easily confused concepts

**Concurrency** means multiple tasks making progress within the same time window. **Parallelism** means multiple pieces of work genuinely executing simultaneously on CPU cores/processors. **Throughput/latency** are the measurable outcomes. Increasing concurrency does not guarantee lower latency if CPU, RAM, or I/O saturates.

### 2.2. Optimizations beyond parallelism

`UP-TO-DATE` and `FROM-CACHE` can eliminate task execution altogether. Incremental compilation shrinks compile work. The Configuration Cache avoids reconfiguring the build. These are distinct optimizations that often deliver larger gains than running more tasks concurrently.

## 3. --parallel: Allowing Independent Tasks to Schedule Concurrently

Gradle CLI:

~~~bash
./gradlew build --parallel
~~~

Or in `gradle.properties`:

~~~properties
org.gradle.parallel=true
~~~

Disable for a single invocation:

~~~bash
./gradlew build --no-parallel
~~~

Per Gradle docs, `--parallel` is especially effective in **multi-project builds** with independent subprojects. Gradle can execute tasks from different projects concurrently, provided the dependency graph and worker resources allow it.

There is **no guarantee** that “every task in every module runs at once”:

- Consumer tasks must still wait for producers.
- Tasks outside the requested task graph will not run.
- Tasks sharing a service slot/lock must wait.
- If worker capacity is 1, most Gradle-managed work stays sequential.
- Cache/up-to-date checks may skip tasks rather than execute them.
- The scheduler makes no ordering guarantees for logs from independent tasks.

### 3.1. A nuance with the Configuration Cache

Current Gradle versions support executing tasks in parallel **even within the same subproject when Configuration Cache is enabled**. Thus the old rule “two tasks in the same project always run sequentially” is no longer unconditionally true. Never rely on intra-project task ordering to share an output directory or mutate global state.

To compare standard multi-project `--parallel` without Configuration Cache scheduling effects, pass `--no-configuration-cache` during experiments. When re-enabling it:

~~~bash
./gradlew :cli:build --configuration-cache --parallel
~~~

verify plugin/task compatibility and resource isolation. Configuration Cache is **not** a locking mechanism for shared resources.

## 4. --max-workers: Capping Concurrency, Not Adding CPUs

Example:

~~~bash
./gradlew build --parallel --max-workers=2
~~~

Project/user-level default:

~~~properties
org.gradle.workers.max=2
~~~

Per Gradle documentation, the default relates to available processors; the CLI flag sets the limit for an invocation. This limit coordinates Gradle worker capacity for Gradle-managed work, including worker-enabled tasks and Test worker processes per their contracts.

| Value | Meaning | What it does NOT mean |
| --- | --- | --- |
| `--max-workers=1` | Minimal Gradle-managed concurrency | Every OS process is forced to 1 thread |
| `--max-workers=2` | Allows up to two worker slots | The runner physically has two CPU cores |
| `--max-workers=8` | Raises worker capacity ceiling | Every task automatically runs 8x faster |
| `org.gradle.workers.max=2` | Sets default worker limit | Caps Gradle Daemon heap at 2 GiB |
| `--no-parallel` | Disables parallel project task mode | Disables internal framework parallelism |

**Workers are an upper bound**, not a mandatory number of threads. If the graph only has one runnable task at a time, even `max-workers=16` cannot split it into 16 tasks.

### 4.1. Why setting workers too high can slow builds down

Too many concurrent `JavaCompile`/`Test` workers can trigger:

- CPU context switching and long run queues;
- garbage collection and heap pressure;
- swapping/page faults or OOMs;
- disk I/O wait, especially when writing many small files;
- cache/metadata contention and database locks;
- HTTP 429 rate limits from repositories/external APIs;
- build race conditions caused by missing task dependencies.

More workers only help when **workloads are independent and the runner has headroom**. A 2-vCPU / 4 GiB RAM host may perform more reliably with 1–2 workers than with 8; that is an illustrative guideline, not a fixed rule.

## 5. The Task Dependency Graph Always Takes Precedence

Suppose:

~~~text
:messages:compileJava
          |
          v
    :cli:compileJava
          |
          v
       :cli:run

:reports:simulateWork    (independent branch)
~~~

`:cli:compileJava` must receive compiled classes/dependencies from `:messages` first. `:reports:simulateWork` can be scheduled concurrently with the Java branch. `--parallel` never bypasses data dependencies.

**Four relationship types to distinguish:**

1. `dependsOn`: pulls a prerequisite task into the graph.
2. Producer output provider → consumer input provider: models **data and implicit dependencies**, usually better than ordering-only rules.
3. `mustRunAfter`: mandatory ordering **if both tasks are already selected**, does not add the producer.
4. `shouldRunAfter`: soft ordering preference, not a data dependency.

If two tasks write to the same file, **adding `mustRunAfter` does not fix overlapping outputs**. You need a single clear owner, separate output paths, or a unified producer task.

## 6. Complete Java 17 Example: Three Partially Independent Subprojects

We create project `parallel-lab`:

- `:messages`: Java library plus a `simulateWork` task.
- `:cli`: Java application depending on `:messages`.
- `:reports`: a Base-plugin project with an independent `simulateWork` task.
- Root: `demoParallel` aggregates both simulations; `demoAppAndReport` combines app and reports.

Each `simulateWork` sleeps for 900 ms to make task scheduling observable. **`Thread.sleep` is neither a production optimization nor a CPU benchmark.**

### 6.1. File layout

~~~text
parallel-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── messages/
│   ├── build.gradle.kts
│   └── src/main/java/demo/messages/Greeter.java
├── cli/
│   ├── build.gradle.kts
│   └── src/main/java/demo/cli/Main.java
└── reports/
    └── build.gradle.kts
~~~

Requirements: JDK 17 or a provisioned Java 17 toolchain, a compatible Gradle Wrapper, and write permission to the build directory. No Docker, database, or third-party production Java dependencies are needed.

### 6.2. settings.gradle.kts

~~~kotlin
rootProject.name = "parallel-lab"
include(":messages", ":cli", ":reports")
~~~

`include` adds three subprojects to one build. It does not by itself declare which project depends on which.

### 6.3. Root build.gradle.kts

~~~kotlin
plugins {
    base
}

tasks.register("demoParallel") {
    group = "verification"
    description = "Run two independent simulated tasks"
    dependsOn(
        ":messages:simulateWork",
        ":reports:simulateWork"
    )
}

tasks.register("demoAppAndReport") {
    group = "verification"
    description = "Run app and independent report task"
    dependsOn(
        ":cli:run",
        ":reports:simulateWork"
    )
}
~~~

**Important:** `dependsOn(A, B)` does not guarantee task A runs before B. It only states “the aggregate task must wait for both”. Do not add `mustRunAfter` between `messages` and `reports` since they are designed to be independent.

### 6.4. messages/build.gradle.kts

~~~kotlin
plugins {
    `java-library`
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.register("simulateWork") {
    group = "verification"
    description = "Simulate messages work"

    doLast {
        logger.lifecycle("START messages")
        Thread.sleep(900L)
        logger.lifecycle("DONE messages")
    }
}
~~~

This task has no output file and only logs/sleeps, so do not mark it `@CacheableTask` to fake “caching”. No `mavenCentral()` is required since the main demo uses built-in Gradle plugins and the Java standard library.

### 6.5. messages/src/main/java/demo/messages/Greeter.java

~~~java
package demo.messages;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

The class has no shared mutable state, making it safe for reuse in the app. It exposes a simple public API.

### 6.6. reports/build.gradle.kts

~~~kotlin
plugins {
    base
}

tasks.register("simulateWork") {
    group = "verification"
    description = "Simulate report work independently"

    doLast {
        logger.lifecycle("START reports")
        Thread.sleep(900L)
        logger.lifecycle("DONE reports")
    }
}
~~~

`:reports` has no Java sources, so the `base` plugin suffices. This task is independent of `:messages` in inputs, outputs, and resources. Do not make it write into `messages/build`; that would break independence.

### 6.7. cli/build.gradle.kts

~~~kotlin
plugins {
    application
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":messages"))
}

application {
    mainClass.set("demo.cli.Main")
    applicationName = "parallel-cli"
}
~~~

The project dependency tells Gradle the exact compile/runtime classpath and producer task graph. Never use `tasks.named("compileJava").dependsOn(":messages:jar")` as a substitute for dependency notation.

### 6.8. cli/src/main/java/demo/cli/Main.java

~~~java
package demo.cli;

import demo.messages.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = args.length == 0 ? "Gradle" : args[0];
        System.out.println(Greeter.greet(name));
    }
}
~~~

### 6.9. Running the application with Gradle

Linux/macOS:

~~~bash
./gradlew :cli:run --args="Ada" --quiet
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :cli:run --args="Ada" --quiet
~~~

**Exact Java Main stdout:**

~~~text
Hello, Ada!
~~~

Without `--args`, Java prints:

~~~text
Hello, Gradle!
~~~

Other Gradle/JVM logs may appear depending on version/environment, so do not treat those two lines as the complete Gradle transcript.

### 6.10. Running pure Java with javac/java

To verify the Java 17 code without running Gradle's task graph:

Linux/macOS from root:

~~~bash
mkdir -p out/messages out/cli

javac --release 17 -encoding UTF-8 \
    -d out/messages \
    messages/src/main/java/demo/messages/Greeter.java

javac --release 17 -encoding UTF-8 \
    -cp out/messages \
    -d out/cli \
    cli/src/main/java/demo/cli/Main.java

java -cp out/cli:out/messages demo.cli.Main Ada
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out\messages,out\cli | Out-Null

javac --release 17 -encoding UTF-8 -d out\messages messages\src\main\java\demo\messages\Greeter.java

javac --release 17 -encoding UTF-8 -cp out\messages -d out\cli cli\src\main\java\demo\cli\Main.java

java -cp "out\cli;out\messages" demo.cli.Main Ada
~~~

Exact stdout: `Hello, Ada!`. These `javac`/`java` commands **do not test Gradle parallelism**; they only verify the example's Java classes and classpath.

## 7. Experiment 1 — Cross-Project Parallelism Disabled

Linux/macOS:

~~~bash
./gradlew demoParallel \
    --no-parallel \
    --max-workers=2 \
    --no-configuration-cache \
    --console=plain
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat demoParallel --no-parallel --max-workers=2 --no-configuration-cache --console=plain
~~~

In standard multi-project mode, the two tasks in the two subprojects run sequentially when `--parallel` is disabled. Possible log output:

~~~text
START messages
DONE messages
START reports
DONE reports
~~~

Or `reports` may appear before `messages`. **There is no guaranteed order between independent tasks**; what to look for is that the `START`/`DONE` pairs do not overlap.

## 8. Experiment 2 — Parallel Execution with Two Worker Slots

~~~bash
./gradlew demoParallel \
    --parallel \
    --max-workers=2 \
    --no-configuration-cache \
    --console=plain
~~~

PowerShell:

~~~powershell
.\gradlew.bat demoParallel --parallel --max-workers=2 --no-configuration-cache --console=plain
~~~

An **illustrative possible log**:

~~~text
START messages
START reports
DONE messages
DONE reports
~~~

Seeing two `START` lines before a `DONE` reflects overlap. The scheduler does not guarantee exact ordering, timing, or console log interleaving. `Thread.sleep(900L)` per task **does not prove** parallel production builds always take 0.9s and sequential builds always take 1.8s: total time also includes startup, configuration, JVM, I/O, and scheduling.

### 8.1. Experiment with max-workers=1

~~~bash
./gradlew demoParallel \
    --parallel \
    --max-workers=1 \
    --no-configuration-cache \
    --console=plain
~~~

Enabling `--parallel` while capping at one worker slot prevents Gradle from having capacity to run the two simulated tasks concurrently. This clearly demonstrates the difference between **“permitted to run in parallel”** and **“having enough resources to run in parallel”**.

### 8.2. Third experiment: app and reports

~~~bash
./gradlew demoAppAndReport --parallel --max-workers=2
~~~

`:cli` must wait for `:messages` output to compile, while `:reports:simulateWork` does not depend on that branch. It can overlap with part of the app work when Gradle has capacity. Never infer a specific timeline from the argument order of `dependsOn` in the root build script.

## 9. An Accurate Task Graph Matters More Than Parallel Flags

### 9.1. dependsOn as an execution condition

If a task needs a generated file first, you can use `dependsOn(generator)` to ensure the producer runs. Better yet, if you have a provider for the generated file:

~~~kotlin
val generator = tasks.named("generateMetadata")
tasks.named("consumeMetadata") {
    dependsOn(generator)
}
~~~

This is a **conceptual snippet** in a project that has those two tasks; they are not part of the earlier demo. When a task type defines `@OutputFile`, wire `producer.outputFile` directly to `consumer.inputFile` so Gradle understands data provenance, not just ordering.

### 9.2. mustRunAfter is not enough

`mustRunAfter` only enforces order when both tasks are already in the graph; it does not schedule the producer task. `shouldRunAfter` is even weaker. `finalizedBy` means something else: running a finalizer/cleanup per Gradle semantics. **Do not use ordering rules in place of file input/output ownership.**

### 9.3. Do not share an output directory

If two tasks concurrently write `build/generated/config.json`, they violate output ownership whether `--parallel` is on or off. A sequential run might happen to PASS by luck, only for parallel mode to expose the bug. The fix is separating output paths, consolidating into one producer, or managing artifacts via a proper `TaskProvider`.

## 10. Gradle Daemon Heap, Test JVM Heap, and OS Memory Are Three Different Things

A typical Gradle invocation contains:

~~~text
Gradle Daemon JVM
   |
   +--- Task actions / in-process work
   |
   +--- Worker API isolated worker process JVMs (if used)
   |
   +--- Java Test Worker #1
   +--- Java Test Worker #2
   |
   +--- Java compiler/forked tool JVMs (if configured)
   |
   +--- External programs, Docker, native compilers ...
~~~

**`--max-workers` does not cap system-wide RAM.** It governs Gradle-managed work concurrency, whereas each JVM/process carries heap + metaspace/native threads + GC and OS overhead.

### 10.1. Configuring Gradle Daemon heap

Example in `gradle.properties`:

~~~properties
org.gradle.jvmargs=-Xmx1024m -Dfile.encoding=UTF-8
~~~

This is an **example value**, not a universal best default. It configures the JVM running the Gradle Daemon and **does not automatically set** the heap of test JVMs. Changing `org.gradle.jvmargs` can spawn a new Gradle Daemon because the JVM args no longer match the existing daemon.

### 10.2. Separate Test JVM heap

In a build with `Test` tasks:

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.withType<Test>().configureEach {
    maxParallelForks = 2
    maxHeapSize = "512m"
}
~~~

Each forked test JVM gets its own max heap. On a runner with 4 GiB RAM, do not simply add two `512m` heaps and assume the entire system needs only 1 GiB: the Daemon, native memory, caches, OS, and external processes all consume RAM too.

### 10.3. Container CPU quotas differ from host CPU counts

`Runtime.availableProcessors()` depends on the JDK version and container/cgroup detection. On CI runners, actual CPU quota may be lower than the host's reported core count. Measure **actual CPU quota, peak RSS, GC, and I/O wait** before increasing workers.

## 11. maxParallelForks: Parallelism for Gradle Test Tasks

Gradle `Test` tasks expose:

~~~kotlin
tasks.withType<Test>().configureEach {
    maxParallelForks = 2
    maxHeapSize = "512m"
    forkEvery = 0L
}
~~~

- `maxParallelForks=2` allows up to two **test JVM processes** executing test classes concurrently within one `Test` task.
- Default is normally `1`.
- `forkEvery=0L` reuses test processes across classes, which is the normal default.
- `forkEvery=1L` spawns a new process for every test class, adding startup overhead and useful only when strict process isolation is required.
- The Test API specifies `maxParallelForks` cannot exceed `--max-workers` for the build.
- Gradle coordinates test processes across `Test` tasks, so having three tasks each with two forks does not mean six test processes will always run simultaneously.

**Do not confuse** this with JUnit Jupiter method-level parallelism. JUnit has its own thread/parallel execution config inside a JVM; `maxParallelForks` primarily distributes test classes across Gradle test processes. If a test suite has only one class, raising forks may not help at all.

### 11.1. When should you keep maxParallelForks=1?

An integration test suite sharing a single DB schema, port 8080, or fixed temp files cannot safely run across multiple forks. Setting `maxParallelForks=1` on that task restricts intra-task concurrency, though you must still check whether **different `Test` tasks** access the same resource simultaneously. That calls for resource isolation/`BuildService`/CI controls.

## 12. JUnit Jupiter Demo on :messages

This is an **addition to `messages/build.gradle.kts`** from the section 6 demo; keep the existing `java-library`, toolchain, and simulated task:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
    maxParallelForks = 2
    maxHeapSize = "512m"
}
~~~

JUnit `5.11.4` is **pinned for the example**, not a claim about the latest release. It requires repository/network access or an organization-approved mirror.

**messages/src/test/java/demo/messages/GreeterTest.java:**

~~~java
package demo.messages;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class GreeterTest {
    @Test
    void greetsAda() {
        assertEquals("Hello, Ada!", Greeter.greet("Ada"));
    }
}
~~~

**messages/src/test/java/demo/messages/DefaultNameTest.java:**

~~~java
package demo.messages;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DefaultNameTest {
    @Test
    void greetsGradle() {
        assertEquals("Hello, Gradle!", Greeter.greet("Gradle"));
    }
}
~~~

Run:

~~~bash
./gradlew :messages:test --max-workers=2 --console=plain
~~~

The two test classes are independent and share no mutable state. Verify test counts in the XML/HTML report rather than expecting special stdout, since the tests only assert.

To force execution and observe test workers:

~~~bash
./gradlew :messages:test \
    --max-workers=2 \
    --rerun-tasks \
    --info --console=plain
~~~

`--rerun-tasks` can re-run prerequisite tasks, so do not use it as a default warm-build benchmark.

## 13. Worker API: Splitting One Large Task into Parallel Work

`--parallel` primarily selects **distinct task nodes**. When a single task processes many independent files, a plugin author can use `WorkerExecutor` to submit multiple `WorkAction` instances.

~~~text
:generateAssets (single task)
    |
    +--> WorkAction A: assets/a.png
    +--> WorkAction B: assets/b.png
    +--> WorkAction C: assets/c.png
    |
    +--> await queue completion
    |
    v
build/generated/assets/
~~~

The Worker API has three isolation modes:

| API | Key characteristic | Trade-off |
| --- | --- | --- |
| `noIsolation()` | Runs in the Gradle worker runtime with minimal overhead | Thread safety and static shared state are critical |
| `classLoaderIsolation()` | Separate classloader for work actions per config | Classloading and setup overhead |
| `processIsolation()` | Separate worker daemon JVM | Higher memory, startup, and serialization cost |

**Process isolation is not a security sandbox**; it still runs with the runner's OS permissions. Choose a mode based on tool/classloader/memory requirements, never assuming process isolation is always faster.

### 13.1. Plugin task example using the Worker API

The following is an **illustrative Kotlin task implementation for a binary/convention plugin**, not a standalone build script to paste over the earlier Java demo.

~~~kotlin
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.util.Locale
import javax.inject.Inject

import org.gradle.api.DefaultTask
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.OutputDirectory
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import org.gradle.workers.WorkAction
import org.gradle.workers.WorkParameters
import org.gradle.workers.WorkerExecutor

abstract class UppercaseWork : WorkAction<UppercaseWork.Parameters> {
    interface Parameters : WorkParameters {
        val inputFile: RegularFileProperty
        val outputFile: RegularFileProperty
    }

    override fun execute() {
        val input = parameters.inputFile.get().asFile.toPath()
        val output = parameters.outputFile.get().asFile.toPath()
        Files.createDirectories(output.parent)

        val upper = Files.readString(
            input, StandardCharsets.UTF_8
        ).uppercase(Locale.ROOT)

        Files.writeString(
            output, upper, StandardCharsets.UTF_8
        )
    }
}

abstract class UppercaseBatch : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sources: ConfigurableFileCollection

    @get:OutputDirectory
    abstract val destination: DirectoryProperty

    @get:Inject
    abstract val workerExecutor: WorkerExecutor

    @TaskAction
    fun process() {
        val queue = workerExecutor.noIsolation()

        sources.files.forEach { source ->
            queue.submit(UppercaseWork::class.java) { params ->
                params.inputFile.set(source)
                params.outputFile.set(
                    destination.file(source.name)
                )
            }
        }

        queue.await()
    }
}
~~~

Here:

- `UppercaseBatch` is the parent task with declared file inputs and output directory.
- `queue.submit` dispatches typed parameters to work actions.
- `queue.await` ensures all work completes before the task finishes.
- `max-workers` helps regulate how many Gradle work items run concurrently.
- The Worker API does not fix file/path ownership automatically; each action must still write to a distinct output.

**Correctness note:** `destination.file(source.name)` does not handle two files in different directories sharing the same basename, which causes output collisions. A production plugin should preserve relative paths or validate uniqueness, and include tests for deletion/rename/path normalization. Do not treat this snippet as a production file transformer covering every edge case.

### 13.2. Process-isolated workers and heap

An alternative when a tool needs its own JVM:

~~~kotlin
val queue = workerExecutor.processIsolation {
    forkOptions.maxHeapSize = "512m"
}
~~~

This is a **drop-in alternative snippet** for `noIsolation()` inside a custom task using `WorkerExecutor`; it requires a classpath/implementation compatible with process isolation. Each worker daemon JVM incurs memory/GC/startup overhead. Do not assume switching `noIsolation` to `processIsolation` guarantees a speedup.

### 13.3. Do not split into overly tiny work items

If each action only writes a few bytes or adds two numbers, submission/serialization/classloading overhead can outweigh the benefit. Batch files or use built-in Gradle `Copy`/`Sync` for simple file copying. The Worker API shines when each work unit is **sufficiently heavy, thread-safe, and independent**.

## 14. Shared Build Services: Throttling the Right Shared Resource

Setting `--max-workers=1` deprives unrelated parts of the build of parallelism. If only an API, license server, or hardware test rig allows **one client at a time**, use a Shared Build Service to throttle tasks that access **that specific resource**.

### 14.1. Example service implementation

In a Kotlin convention/binary plugin:

~~~kotlin
import org.gradle.api.services.BuildService
import org.gradle.api.services.BuildServiceParameters

abstract class ExclusiveEndpoint :
    BuildService<BuildServiceParameters.None>,
    AutoCloseable {

    override fun close() {
        // Release resource owned by service, if any.
    }
}
~~~

Registration:

~~~kotlin
val slot = gradle.sharedServices.registerIfAbsent(
    "endpointSlot",
    ExclusiveEndpoint::class.java
) {
    maxParallelUsages.set(1)
}
~~~

Wiring a task that uses the resource:

~~~kotlin
tasks.register("callSharedEndpoint") {
    usesService(slot)
    doLast {
        logger.lifecycle("Using limited shared endpoint")
        // Actual authorized API work would be here.
    }
}
~~~

These snippets illustrate the **API contract** without making external network calls. To share across modules, place the service implementation in **a convention plugin with a single shared class identity**, and ensure tasks reference **the same registered service** instead of defining separate classes per project and expecting them to share one slot.

### 14.2. maxParallelUsages and usesService

`maxParallelUsages.set(1)` tells Gradle not to run more than one task **registered as using that service** concurrently. When a task accesses a service via `@Internal` or indirectly, `Task.usesService(slot)` informs Gradle of the relationship; alternatively, use a `@ServiceReference` task property per the Gradle API.

**Trap:** registering a service alone does not automatically throttle tasks. Every consumer task must declare service usage, or the constraint will not take effect.

### 14.3. Build Service scope does not span multiple CI jobs

A Shared Build Service only coordinates tasks within the single invocation using that service. It **does not** lock:

- another Gradle invocation,
- another CI job,
- a Docker process started by someone else,
- a remote database/service accessed by multiple machines.

For global resources, use CI concurrency groups, external leases/distributed locks, or server-side quotas. Never set `--max-workers=1` inside individual jobs and assume the entire cluster runs only one deployment at a time.

## 15. Resource Classification and Throttling Strategies

| Resource | Signs of contention | Appropriate mitigation |
| --- | --- | --- |
| CPU | CPU 100%, long run queue | Cap workers, optimize compilation/algorithms |
| RAM | OOM, heavy GC, swapping | Reduce test forks/process workers, tune heap |
| Disk I/O | Slow build, high I/O wait | Limit simultaneous writers, cache, faster SSD/runner |
| Temp directory | Two tests overwrite files | Per-test `@TempDir`, unique paths |
| TCP port | “Address already in use” | Dynamic ports, service slot |
| DB schema | Data races, deadlocks, stale fixtures | Transaction/test data isolation |
| Docker daemon | Image tag overwritten, CPU/disk contention | Isolated builder/tags, CI limits |
| License server | Exceeded license slots | `BuildService`/CI semaphore |
| API quota | HTTP 429 | Throttle, caching, policy-compliant backoff |
| Registry | Rate limits, push overlap | Unique immutable tags/digests, release pipeline |

### 15.1. Every output should have a single owner

If `:a:generate` and `:b:generate` both write `build/generated/config.json`, they have overlapping outputs. Serializing them only hides the race; it does not solve task caching or ownership. Separate output directories or consolidate into a single producer shared via `Provider`/project dependency.

### 15.2. Retries do not replace resource design

Adding retries to flaky tests caused by shared ports or databases does not create isolation. Retries may let CI pass by chance while wasting resources and eroding trust. Isolate resources or restrict concurrency at the proper scope first.

## 16. Testing in Parallel: Preventing Flaky Tests

Tests often PASS when run alone and FAIL under `--parallel`, multiple test forks, or JUnit method-level parallelism. Typical causes:

- Mutable static state read/written concurrently by tests.
- Two JVMs binding port 8080 simultaneously.
- Tests writing to the same `/tmp/output.json`.
- Fixed DB fixture IDs deleted by another test.
- Shared container/queue/topic names.
- Unisolated clock/random/network state.
- Missing cleanup after a failed test leaving dirty state behind.
- Test assertions implicitly depending on execution order.

**Solutions:** use `@TempDir`, dynamic ports, transaction isolation, per-test identifiers, fake external clients, deterministic inputs, and robust cleanup. If a resource genuinely cannot be shared, restrict test fork/task service usage and document why.

### 16.1. A Test task with maxParallelForks=1 can still contend for resources

If modules `:a` and `:b` each have a `Test` task with `maxParallelForks=1`, yet Gradle runs **both `Test` tasks** concurrently, two JVMs are still running. If both share a single DB schema requiring global serialization, connect those `Test` tasks via a **shared `BuildService`/CI policy**, rather than relying solely on `maxParallelForks=1`.

### 16.2. JUnit threads and Gradle forks operate at different scopes

JUnit Jupiter can parallelize methods/classes inside a single JVM. Gradle Test forks are separate JVM processes. Combining both yields **multiple JVMs × multiple framework threads**, causing CPU oversubscription even when `--max-workers` stays constant. Combine them only after ensuring strict state isolation.

## 17. Memory Budgeting for CI

Suppose a runner has a 2-vCPU quota and 4 GiB RAM (illustrative only). A starting configuration to verify empirically might be:

~~~properties
org.gradle.parallel=true
org.gradle.workers.max=2
org.gradle.jvmargs=-Xmx1024m -Dfile.encoding=UTF-8
~~~

For heavy integration tests:

~~~kotlin
tasks.withType<Test>().configureEach {
    maxParallelForks = 1
    maxHeapSize = "512m"
}
~~~

This is **not a universal safe template** for all projects. You must still account for the Gradle Daemon, test worker/native memory, compiler daemons, Docker, Node, OS caches, non-heap memory, and concurrent CI jobs.

### 17.1. Metrics to measure

- Peak process RSS and cgroup memory.
- JVM heap/GC pauses for Gradle Daemon and test workers.
- Actual concurrent worker/test process count.
- CPU run queue and CPU quota/throttling.
- Disk queue depth and I/O wait.
- API latency/rate-limit errors.
- Median/p95 elapsed build time.
- Test failure rate as concurrency rises.

`--max-workers=4` may work nicely on a 16-core/32 GiB desktop while degrading a 2-core/4 GiB CI container. Never copy worker counts across environments without measuring.

### 17.2. Signs of oversubscription

- `OOMKilled`/exit 137 on Linux/container environments.
- `Gradle Daemon disappeared unexpectedly`.
- GC thrashing, memory swapping, random timeouts.
- Multiple forked test JVMs hitting peak RAM simultaneously.
- Docker/buildpack processes saturating CPU/disk together.
- Build becomes **slower** as workers increase.
- Tests or external APIs fail only under parallel execution.

When this happens, inspect logs/metrics and reduce concurrency before endlessly increasing heap limits.

## 18. Measuring Performance: Never Compare Two Different Workflows

A flawed comparison:

~~~text
Run A: clean build, --no-parallel
Run B: warm build, --parallel
Conclusion: parallel is 10x faster
~~~

Run B may be almost entirely `UP-TO-DATE` or `FROM-CACHE`. That proves nothing about parallelism.

### 18.1. Fair benchmarking procedure

1. Choose the exact task graph to measure, e.g., `:cli:build` with test modules or root `build`.
2. Pin Gradle Wrapper, JDK/toolchain, and dependency versions.
3. Record runner CPU quota, RAM, filesystem, and network.
4. Measure **clean/cold** and **warm/incremental** separately.
5. Keep `--max-workers` identical when comparing `--parallel` on vs. off.
6. Keep Configuration Cache / Build Cache states identical across runs.
7. Repeat multiple times to reduce noise; compare median and p95.
8. Monitor peak RAM/GC/CPU/I/O and test correctness, not just duration.

Example CLI flags:

~~~bash
./gradlew build --no-parallel --max-workers=2 --no-configuration-cache --profile
./gradlew build --parallel --max-workers=2 --no-configuration-cache --profile
~~~

These commands are a **reference frame**; do not run them back-to-back in the same workspace and subtract them directly because cache/output states change between runs.

### 18.2. --profile and Build Scan

`--profile` generates a performance report (typically under `build/reports/profile`) for configuration/task timing. Build Scan/Develocity provides a deeper timeline of overlaps and the critical path:

~~~bash
./gradlew build --parallel --max-workers=2 --scan
~~~

**Security:** Build Scan can transmit build metadata to an external service or internal server; only enable it if data-sharing policy permits. Otherwise use local `--profile`, CI metrics, and internal tooling.

### 18.3. Reading timelines properly

If many tasks are `UP-TO-DATE`, little work remains to run; adding workers will not cut time much. If one task dominates the critical path, prioritize optimizing it. If two tasks overlap while disk I/O wait spikes, parallelism can worsen total build time.

## 19. The Critical Path Caps Maximum Speedup

Illustrative task graph:

~~~text
    +--> A (2s) --+
    |             |
    +--> B (2s) --+--> D (8s) --> Done
    |             |
    +--> C (2s) --+
~~~

Independent tasks A/B/C can overlap, but D must wait for all inputs and takes 8 seconds on its own. Adding workers cannot shorten D unless D itself can be subdivided or uses a faster algorithm. This mirrors **Amdahl's law**: sequential work on the critical path limits total speedup.

**Possible improvements:** trim unnecessary dependencies, leverage compile avoidance, incremental tasks, caching, locate bottlenecks inside D, or use the Worker API if D truly comprises independent work items. Never invent new modules/tasks purely to “make the timeline look prettier” at the expense of coupling.

## 20. Gradle Parallelism and Configuration Cache Are Not Build Cache

| Mechanism | What it optimizes | Common outcome |
| --- | --- | --- |
| `--parallel` | Parallel task scheduling | Multiple task actions progress concurrently |
| `--max-workers` | Capacity cap | Controls concurrency level |
| Worker API | Splitting one task into work items | Intra-task parallelism in custom tasks |
| Configuration Cache | Reusing task graph/configuration | Cuts configuration time; may change scheduling behavior |
| Build Cache | Restoring task outputs | Task `FROM-CACHE`, action skipped |
| Incremental build | Avoiding/reducing work on input change | `UP-TO-DATE` or partial processing |
| Compile avoidance | Skipping downstream recompile when API/ABI allows | Less `JavaCompile` work |
| Dependency cache | Storing dependency artifacts/metadata | Reduces network/download/resolution |

**Do not pass `--no-build-cache` to “disable parallelism”.** Likewise, `--no-configuration-cache` does not make tasks sharing outputs safe. Each flag has its own exact scope.

### 20.1. Isolated Projects and Tooling API

Modern Gradle offers Isolated Projects to reduce cross-project model coupling during configuration; it carries its own compatibility requirements. Instead of arbitrary `subprojects { ... }` cross-configuration, favor convention plugins and proper project dependencies.

Starting in Gradle 9.4+, `org.gradle.tooling.parallel` allows configuring **Tooling API/IDE model action** parallelism separately:

~~~properties
org.gradle.parallel=true
org.gradle.tooling.parallel=false
~~~

This helps builds that want parallel tasks while limiting IDE sync/tooling parallelism; it is **not mandatory** for every project, and you should verify your Gradle Wrapper supports this property.

## 21. Deciding Between Worker API and Adding Subprojects

| Characteristic | Appropriate approach |
| --- | --- |
| Many independent subprojects with clear tasks | `--parallel` and an accurate task graph |
| One task producing many heavy independent artifacts | Worker API |
| One task simply copying files | Prefer built-in `Copy`/`Sync` |
| One task compiling Java | Use `JavaCompile` and incremental compile |
| Many tests inside one `Test` task | `maxParallelForks` with proper test isolation |
| Very lightweight work items | Batch work or run sequentially to avoid overhead |
| A non-thread-safe tool | Classloader/process isolation or serialize usage |
| Work actions sharing a single output file | Fix output ownership before parallelizing |
| External API with a rate limit | `BuildService` quota / CI-level throttle |
| Resource shared across multiple CI jobs | Distributed lock / concurrency group |

**Principle:** do not write a custom parallel engine when Gradle built-in tasks or tools already provide standard incremental/caching support. Maintaining custom `WorkAction`s, isolation, parameters, and concurrency bugs carries substantial cost.

## 22. Typical Errors and How to Handle Them

| Symptom | Possible cause | Check / fix |
| --- | --- | --- |
| `--parallel` enabled yet logs are sequential | Graph has dependencies or only 1 worker | Inspect task graph and `max-workers` |
| Build slows down when workers increase | CPU/memory/I/O contention | Measure metrics, lower the cap |
| Gradle Daemon OOM | Heap/GC, too many processes | Inspect daemon logs, RAM budget |
| CI `OOMKilled` | Total RSS exceeded cgroup | Lower forks/workers, measure peak RSS |
| Tests fail only under parallel | Shared ports, files, DB fixtures, global state | Unique resources / test isolation |
| `maxParallelForks=4` shows only 1 process | Too few classes / worker cap / graph | Check `--info` and `Test` task model |
| Capped `Test.maxHeapSize` yet still OOM | Daemon/native/external process memory | Inspect entire process tree |
| `BuildService` does not serialize | Missing `usesService`/`@ServiceReference` | Wire the same registered service |
| Two CI jobs still contend for DB | `BuildService` is single-invocation only | CI concurrency / distributed lock |
| Worker API outputs overwritten | Two inputs map to the same output path | Unique outputs / relative paths |
| Plugin crashes with `processIsolation` | Classpath/serialization/heap | Check Worker API contracts |
| Same-project tasks run concurrently unexpectedly | Configuration Cache scheduling | Never rely on project-local sequencing |
| `:cli:run` cannot find `Greeter` | Missing project dependency | `implementation(project(":messages"))` |
| `--no-parallel` yet tests still overlap | Test forks / framework parallelism | Check all three layers |
| Tests share port 8080 | Hardcoded host resource | Dynamic port or resource gate |
| Stale output makes tests falsely PASS | Wrong up-to-date/inputs | Verify inputs/outputs and task ownership |
| Network repo returns 429 | Too many requests / cache misses | Mirror, cache, quotas |
| Build Scan prohibited | Metadata violates policy | Use local `--profile` |
| `--profile` reports very fast tasks | `UP-TO-DATE`/`FROM-CACHE` | Inspect work states |
| CI slower than local | CPU quota, I/O, memory, different JDK | Compare runner characteristics |

### 22.1. Ordered debugging checklist

1. Confirm Gradle Wrapper/JDK/Configuration Cache modes.
2. Inspect the task graph with `--dry-run` and dependencies.
3. Verify effective `--parallel`/`--max-workers`.
4. For `Test` tasks, check `maxParallelForks` and `maxHeapSize`.
5. For Worker API tasks, check work-action count and isolation mode.
6. For shared external services, check `usesService` and cross-invocation CI concurrency.
7. Inspect CPU quota, cgroup memory, GC, I/O wait, and network.
8. Compare identical workloads and cache states before and after tuning.
9. Verify output contents, tests, and reports—not merely `BUILD SUCCESSFUL`.

## 23. Anti-Patterns to Avoid

**A — Setting `--max-workers=64` everywhere.** Unsuited for runners lacking RAM or CPU quota.

**B — Enabling `--parallel` and assuming task dependencies don't matter.** Gradle enforces data dependencies; missing dependencies are build-model bugs.

**C — Putting `Thread.sleep` in a production task to “wait for a resource”.** Poor synchronization; use provider dependencies or resource coordination.

**D — Having two tasks write to the same build output.** Overlapping outputs break caching, incremental builds, and concurrency.

**E — Using `mustRunAfter` in place of output provenance.** It only orders tasks; it does not schedule producers.

**F — Raising Test forks on a suite sharing one database.** Isolate transactions/fixtures or serialize via a shared service slot first.

**G — Assuming `--max-workers` caps all native process threads.** External tools maintain their own concurrency policies.

**H — Giving Gradle a huge heap while ignoring Test JVM memory.** Combined heap limits can cause OOMs.

**I — Combining JUnit method parallelism with Gradle forks without isolation.** Nested concurrency triggers races.

**J — Copying a BuildService class/registration into every module under the same name.** Contracts require shared class identity and the exact same registered service.

**K — Turning on `processIsolation` for microsecond work items.** Isolation overhead outweighs compute.

**L — Comparing a clean sequential build against a warm parallel build.** Benchmark conclusions are invalid because the amount of work differs.

**M — Retrying flaky tests instead of fixing contention.** Masks broken resource ownership.

**N — Adding `--scan` to public CI without reviewing metadata policy.** Can leak build details.

**O — Assuming Configuration Cache means “tasks in a project always run sequentially”.** Newer Gradle versions schedule differently.

**P — Skipping test report inspection because the task said `UP-TO-DATE`.** Always ensure tests actually exist and run at the proper gate.

## 24. Practice Exercises with Answers

**Q1.** What does `--parallel` enable?  
**Answer:** running eligible tasks concurrently, particularly across subprojects in standard mode.

**Q2.** Does `--max-workers=2` guarantee two tasks are always running?  
**Answer:** no, it is an upper bound on worker capacity.

**Q3.** With `--max-workers=1` and `--parallel` enabled, do the two simulated tasks overlap?  
**Answer:** not in the experiment, because there is only one worker slot.

**Q4.** `:cli` needs classes from `:messages`. Can enabling `--parallel` drop the dependency?  
**Answer:** no; `implementation(project(":messages"))` is still required.

**Q5.** What does the Java demo print for `:cli:run --args="Ada"`?  
**Answer:** `Hello, Ada!`.

**Q6.** What does Java `Main` print with no arguments?  
**Answer:** `Hello, Gradle!`.

**Q7.** Do `javac`/`java` commands test Gradle task scheduling?  
**Answer:** no, only Java code and classpath.

**Q8.** Two independent tasks write to the same file. Should you enable parallel?  
**Answer:** fix output ownership first.

**Q9.** Does `mustRunAfter` automatically add a producer task to the graph?  
**Answer:** no.

**Q10.** Where is `maxParallelForks` configured?  
**Answer:** on a Gradle `Test` task.

**Q11.** Does `maxParallelForks=2` mean two test methods in one class always run in two JVMs?  
**Answer:** no; it requires multiple test classes and framework-specific rules.

**Q12.** Is `maxParallelForks=4` valid with `--max-workers=2`?  
**Answer:** no; Gradle's Test API restricts it not to exceed `max-workers`.

**Q13.** Does `Test.maxHeapSize="512m"` limit the Gradle Daemon's heap?  
**Answer:** no; each test process has its own heap.

**Q14.** Does `org.gradle.jvmargs=-Xmx1024m` automatically cap Docker container RAM?  
**Answer:** no.

**Q15.** When tests share port 8080, what should you do?  
**Answer:** use dynamic ports or serialize access to the resource rather than retrying endlessly.

**Q16.** What is the Worker API used for?  
**Answer:** splitting a custom task into parallel work actions.

**Q17.** Does `processIsolation` have zero memory overhead?  
**Answer:** no; worker JVMs incur startup, heap, and native memory costs.

**Q18.** Why does `noIsolation` require thread safety?  
**Answer:** work actions share the same JVM/state and must avoid race conditions.

**Q19.** When is `BuildService.maxParallelUsages=1` used?  
**Answer:** when a constrained resource inside a build allows only one consumer task at a time.

**Q20.** Is registering a `BuildService` without `usesService` sufficient?  
**Answer:** not necessarily; tasks must properly declare service usage.

**Q21.** Does a `BuildService` protect a resource across two separate CI jobs?  
**Answer:** no; you need CI/global locking.

**Q22.** Why can `destination.file(source.name)` inside a `WorkAction` fail?  
**Answer:** files with identical basenames from different directories map to the same output path.

**Q23.** If a build has only one long task on the critical path, does raising workers 2→16 speed it up?  
**Answer:** no, there is not enough independent work.

**Q24.** When raising the worker cap makes the build slower, what causes should you investigate?  
**Answer:** CPU/RAM/I/O contention, GC, tests, and external quotas.

**Q25.** Does `--configuration-cache` mean the same as `--parallel`?  
**Answer:** no; Configuration Cache optimizes configuration and in modern Gradle can also affect scheduling.

**Q26.** Does `--no-build-cache` disable parallel task execution?  
**Answer:** no.

**Q27.** What is `--profile` for?  
**Answer:** generating a build/task/configuration timing report; it does not speed up builds.

**Q28.** Should you compare a clean sequential build with a warm parallel build to decide?  
**Answer:** no; keep workloads and cache states comparable.

**Q29.** Does `Thread.sleep(900L)` in the demo prove CPU speedup?  
**Answer:** no, it merely illustrates overlapping schedules.

**Q30.** With `maxParallelForks=1` in two modules, is there guaranteed to be only one test JVM in the build?  
**Answer:** no; two independent `Test` tasks can still run simultaneously.

**Q31.** Can modern Gradle run tasks in the same project in parallel?  
**Answer:** yes, in modes like Configuration Cache, so never rely on sequential assumptions.

**Q32.** How does `org.gradle.tooling.parallel=false` differ from `org.gradle.parallel=false`?  
**Answer:** the former controls Tooling API parallelism in supporting Gradle versions; the latter controls task parallelism.

## 25. Pre-CI Parallelism Tuning Checklist

- [ ] Does the task graph actually have independent branches or just one long critical path?
- [ ] Are `--parallel` and `--max-workers` chosen based on actual CPU quota and RAM?
- [ ] Are worker slots kept distinct from physical CPU cores or JVM threads?
- [ ] Are project dependencies and task output providers modeled accurately?
- [ ] Are there zero overlapping outputs or shared temp files?
- [ ] Does `Test.maxParallelForks` stay within the worker limit?
- [ ] Is Test JVM heap budgeted separately from Gradle Daemon heap?
- [ ] Is `forkEvery` changed only when process isolation requires it?
- [ ] Is JUnit method-level parallelism managed separately?
- [ ] Do tests have isolated ports, data, and filesystem paths?
- [ ] Do tasks sharing a license/API/DB have a shared `BuildService` policy?
- [ ] Do all tasks needing a `BuildService` declare usage?
- [ ] Is there a CI-level limit when multiple invocations share one environment?
- [ ] Is the Worker API used only when work items are independent and heavy enough?
- [ ] Does the isolation mode match memory/GC/classloading costs?
- [ ] Do work actions avoid overwriting files with matching basenames?
- [ ] Are Gradle Daemon, tests, compiler workers, and external tools all within the memory budget?
- [ ] Are runner CPU quota and cgroup memory known?
- [ ] Have GC, OOMs, disk I/O, and network/rate limits been monitored?
- [ ] Are clean and incremental benchmarks measured separately and repeated?
- [ ] Do you have before/after profiles, timelines, and critical-path data?
- [ ] Has Build Scan/CI log data privacy been reviewed?
- [ ] Are retries avoided as a mask for race conditions?
- [ ] Do Configuration Cache / Tooling API settings match the Gradle Wrapper version?
- [ ] Does the build still PASS from a clean checkout with accurate tests/reports?

## 26. Official Documentation

- [Gradle — Improve Build Performance](https://docs.gradle.org/current/userguide/performance.html): parallel execution, critical path, tests, caching, and profiling.
- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): `org.gradle.parallel`, `org.gradle.workers.max`, `org.gradle.jvmargs`.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/gradle_command_line.html): `--parallel`, `--max-workers`, `--profile`, `--scan`, Configuration Cache flags.
- [Gradle — Developing Parallel Tasks](https://docs.gradle.org/current/userguide/worker_api.html): `WorkerExecutor`, work actions, and isolation modes.
- [Gradle — Using Shared Build Services](https://docs.gradle.org/current/userguide/build_services.html): `maxParallelUsages`, `usesService`, `@ServiceReference`, and service lifecycle.
- [Gradle — Test task Javadoc](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/testing/Test.html): `maxParallelForks`, `maxHeapSize`, `forkEvery`.
- [Gradle — Testing Java & JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): test execution, forked workers, and test filtering.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): project dependency graph.
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html): `dependsOn`, `mustRunAfter`, and ordering.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration state caching and parallel execution.
- [Gradle — Configuration on Demand](https://docs.gradle.org/current/userguide/configuration_on_demand.html): decoupled projects, parallel execution.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): inputs/outputs and `UP-TO-DATE`.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): cacheable outputs and `FROM-CACHE`.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): dependency scope and compile avoidance.

**Conclusion:** Parallelism only pays off when **units of work are independent and do not overly contend for resources**. `--parallel` lets Gradle run overlapping tasks; `--max-workers` keeps concurrency matched to the runner. `Test.maxParallelForks`, the Worker API, and framework-level parallelism are distinct layers requiring separate tuning; `BuildService.maxParallelUsages` throttles shared resources within a single invocation. Protect task dependencies, output ownership, and test isolation, measure using identical workloads and cache states, and prioritize the critical path. **A faster build that OOMs or produces wrong results is not a successful optimization.**
