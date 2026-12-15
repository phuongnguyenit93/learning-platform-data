# Training and cache creation workflow with JDK 25 command-line ergonomics

## 1. Goal: turning a representative run into a reusable AOT cache

A Java application normally has to load, parse, link, and initialize many classes when the JVM starts. For large services, this work can take considerable time before the application is ready to accept requests. After startup, the JVM also needs to collect execution information so the JIT compiler can identify hot methods and optimize them.

**Ahead-of-Time (AOT) cache** lets you shift part of this work to a preparation phase. The application is run in a **training** run with a representative workload; the JVM records relevant information and then builds a cache file. Subsequent runs can load the cache to reduce repeated startup work and improve the warm-up phase.

Java 25 makes this workflow more convenient via **JEP 514 — Ahead-of-Time Command-Line Ergonomics**: a single `-XX:AOTCacheOutput` option can perform training and assembly in one invocation. **JEP 515 — Ahead-of-Time Method Profiling** extends the cache to store method execution profiles collected during training, giving the JIT earlier information when the application runs again. https://openjdk.org/jeps/514 · https://openjdk.org/jeps/515

This lesson belongs to the **AOT cache** chapter of the **JAVA_VERSION_JAVA25** module. The content focuses on **“Training and cache creation workflow with JDK 25 command-line ergonomics”** and the conditions required for the cache to be used properly in deployment environments.

### Learning outcomes

After this lesson, you can:

1. Explain training, assembly, and production runs.
2. Create a cache with Java 25's single-command `-XX:AOTCacheOutput`.
3. Separate training and assembly when resource control is needed.
4. Prepare a representative workload so the cache reflects actual class loading and method hotness.
5. Use the cache for plain Java applications and Spring Boot executable JARs.
6. Verify that the cache loads successfully, measure its benefits, and handle compatibility errors.
7. Establish a process to regenerate the cache whenever the artifact or target environment changes.

## 2. What is an AOT cache and what does it store?

An AOT cache is a container created by the HotSpot JVM to store artifacts reusable across runs of the same application. The cache feature was introduced in JDK 24 via JEP 483; Java 25 adds command-line ergonomics and method profiling.

In Java 25, the cache may contain:

- Class data that has been read, parsed, loaded, and linked.
- Heap objects prepared during the AOT process.
- Method execution profiles collected during training, per JEP 515.

Method profiles provide information about frequently called methods and observed execution behavior. When the application runs again, the JIT can leverage that information earlier instead of waiting to collect full profiles before making corresponding optimization decisions.

**An AOT cache is not a native executable.** The JVM still runs bytecode, still has a JIT compiler, and still continues collecting runtime statistics. The cache shifts part of the work to an earlier phase; it does not replace the JVM with a native binary like a separate native-image build.

~~~mermaid
flowchart LR
    A["Application + JDK 25"] --> B["Training run"]
    B --> C["Record class data, heap objects, method profiles"]
    C --> D["Assembly"]
    D --> E["app.aot file"]
    E --> F["Production run"]
    F --> G["Startup/warm-up with cache"]
    G --> H["JIT continues optimizing at runtime"]
~~~

### AOT cache differs from Spring AOT

Two concepts are often confused:

| Concept | Timing and effect |
| --- | --- |
| **Spring AOT processing** | Build-time: analyzes Spring ApplicationContext and generates code/hints to simplify bootstrap, reflection, or configuration |
| **JVM AOT cache** | Training/assembly: JVM writes a cache from a representative run to reuse on subsequent runs |
| **Native image** | Compiles the application into a native executable using the corresponding toolchain/runtime; not a HotSpot `.aot` file |

A Spring application can use Spring AOT and JVM AOT cache through separate workflows, but enabling one does not automatically enable the other. This lesson focuses on the **JDK 25 JVM AOT cache**.

## 3. Three phases: training, assembly, and production

The conceptual workflow has three phases.

### 3.1. Training

Run the application with the target JDK using a representative workload. The JVM observes class loading/linking, object initialization, and method execution; the information is recorded into an AOT configuration or used as input to build the cache.

The goal is not to run every possible test. The goal is to simulate the critical flows the application will execute in production, for example:

- Starting the application context.
- Receiving a set of commonly used requests.
- Running primary business paths.
- Traversing processing branches containing hot methods.
- Initializing clients, serializers, repositories, or components required in real operations.

### 3.2. Assembly — building the cache

The JVM uses training data to build an AOT cache file, typically ending in `.aot`. This phase does not run application business logic; it processes collected information to produce artifacts loadable later.

### 3.3. Production — running with the cache

Launch the same application, JDK, operating system, CPU architecture, and compatible configuration while passing the cache path via `-XX:AOTCache`.

If the cache cannot be used in the default `auto` mode, the JVM can continue running without the cache. The application must be correct and operate normally **even when the cache is not loaded**; the cache is an optimization, not required business data.

## 4. New command-line mechanism in JDK 25: single-command cache creation

The shortest way to train and create a cache:

~~~bash
java -XX:AOTCacheOutput=app.aot \
     -cp app.jar com.example.App
~~~

Where:

- `-XX:AOTCacheOutput=app.aot` specifies the output cache file.
- `-cp app.jar` specifies the application's classpath.
- `com.example.App` is the main class.
- Arguments after the main class are passed to the application.

If `-XX:AOTMode` is omitted, JDK 25 uses the default `auto` mode. When `-XX:AOTCacheOutput` is present, the JVM switches to training/record; after training finishes, the JVM launches a second JVM process to perform assembly and write `app.aot`.

**A single operator invocation does not mean only one internal JVM process.** The new mechanism automatically coordinates training and assembly; that is the ergonomics change of JEP 514.

### Short sample application

~~~java
package com.example;

import java.util.List;
import java.util.stream.Collectors;
import java.util.stream.IntStream;

public class App {

    public static void main(String[] args) {
        String mode = args.length == 0 ? "default" : args[0];

        List<String> values = IntStream.range(0, 1000)
                .mapToObj(i -> "item-" + i)
                .toList();

        String result = values.stream()
                .filter(value -> value.length() > 6)
                .collect(Collectors.joining(","));

        System.out.println("mode=" + mode);
        System.out.println("items=" + values.size());
        System.out.println("resultLength=" + result.length());
    }
}
~~~

Compile and package into a JAR with the Java 25 toolchain per your project's build process, then run:

~~~bash
java -XX:AOTCacheOutput=app.aot \
     -cp app.jar com.example.App training
~~~

When the application exits normally, the JVM finishes training and creates the cache. For a short demo program, this is the easiest way to observe. For long-running servers, keep the process alive while sending workload, then terminate training in a controlled manner; section 8 shows how.

### If you need to save the training configuration file explicitly

You can combine `-XX:AOTConfiguration` with `-XX:AOTCacheOutput`:

~~~bash
java -XX:AOTConfiguration=app.aotconfig \
     -XX:AOTCacheOutput=app.aot \
     -cp app.jar com.example.App training
~~~

This keeps the training configuration file at an explicit path instead of letting the JVM use a temporary name. Under default `auto` mode, `AOTCacheOutput` still triggers record and assembly; `AOTConfiguration` specifies where to save the configuration data.

Do not use `-XX:AOTCache` and `-XX:AOTCacheOutput` together in the same invocation; the two options have different roles.

## 5. Understanding AOT modes in JDK 25

JDK 25 provides the following modes via `-XX:AOTMode`:

| Mode | Purpose | Primary use |
| --- | --- | --- |
| `auto` | Automatically decides whether to record, use cache, or run without cache | Default, suitable for most workflows |
| `off` | Disables AOT cache | Baseline or investigation without cache |
| `record` | Runs the application to record training data | Separate training phase |
| `create` | Assembles from a previously recorded configuration file | Creating cache separately from training |
| `on` | Requires loading the cache; fails if unusable | Fail-fast verification |

### Rules of `auto`

- If `-XX:AOTCacheOutput=...` is present, the JVM switches to training/record and continues to assembly.
- If no cache output is given and the specified cache can be loaded, the JVM uses the cache.
- If no suitable cache is available, the JVM runs without cache.

This behavior is useful when an application may be launched across environments and loading the cache is not a requirement for serving business logic.

### `on` is for verification

When testing a cache, you can use:

~~~bash
java -XX:AOTCache=app.aot \
     -XX:AOTMode=on \
     -cp app.jar com.example.App
~~~

If the cache is incompatible, the JVM reports an error instead of silently continuing. Use this mode in verification pipelines or staging environments to detect when a cache is not used as expected. In production, `auto` is usually safer because the application can continue running if the cache cannot be used.

## 6. Separating training and assembly workflows

JDK 25 still supports explicitly separating the steps. This is useful when training needs a machine close to production, while assembly needs more RAM/CPU; or when you want to store, review, and reuse the configuration file across jobs.

### Step 1 — Training

~~~bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconfig \
     -cp app.jar com.example.App training
~~~

The JVM runs the application and writes training data to `app.aotconfig`. The application must actually run the workload to be represented; for a server, keep the process alive while sending traffic and stop training in a controlled manner.

### Step 2 — Assembly

~~~bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconfig \
     -XX:AOTCache=app.aot \
     -cp app.jar
~~~

In `create` mode, the JVM reads the configuration file and writes the cache to `app.aot`. The application does not execute its main logic during assembly.

### Step 3 — Production

~~~bash
java -XX:AOTCache=app.aot \
     -cp app.jar com.example.App
~~~

The JVM loads the cache and starts the application. Under the default `auto` mode, if the cache is incompatible, the JVM can continue without using the cache.

### Comparing the two approaches

| Criterion | Single command `AOTCacheOutput` | Separate `record` and `create` |
| --- | --- | --- |
| Operational steps | Concise | More steps |
| Config file | Can use temporary file or specify explicitly | Explicitly specified |
| Assembly resources | Same environment as single-command run | Can offload assembly to a separate job |
| CI integration ease | High for short apps and adequately sized runners | High when multi-stage pipelines are needed |
| Best suited for | Demos, batch jobs, simple pipelines | Long-running servers, build farms, or RAM-constrained hosts |

## 7. Choosing the training workload: the most important part

A good cache depends on whether the training run accurately reflects the production application. If you only run startup and exit, the cache may reflect class loading and initialization but lack information about frequently executed methods.

Java 25 adds method profiling via JEP 515. Therefore, if the goal is also to improve warm-up, run the application through part of a **production-like workflow** during training.

### What the workload should include

| Application type | Flows to simulate |
| --- | --- |
| REST API | Startup, authentication, common endpoints, validation, serialization |
| Batch | Reading sample input, main processing steps, writing test output |
| Messaging consumer | Listener startup, deserialization, processing sample messages |
| CLI | Common commands and usage modes |
| Spring Boot | ApplicationContext, business requests, clients, repositories, and serializers |
| Background worker | Primary schedulers/tasks, queue polling, and representative data operations |

### Avoid startup-only training if you want method profiles

A training run that merely boots the JVM, builds the context, and exits can be helpful for preparing startup artifacts. However, it does not represent the hot methods involved in handling requests or batches.

With JDK 25, you should:

1. Start the application with `-XX:AOTCacheOutput`.
2. Wait for the application to become ready.
3. Send a representative workload at reasonable frequency and concurrency.
4. Run long enough for critical business paths to execute.
5. End training and create the cache.
6. Evaluate whether method profiles help warm-up on real workloads.

You do not need to run indefinitely or simulate all of production. Choose a repeatable set of representative flows with safe test data.

### Avoid overly broad training

If training runs test frameworks, test discovery, mock infrastructure, and branches absent from production, the cache may contain many unnecessary classes or data. This increases cache size and lowers effectiveness.

You can use integration tests or synthetic workloads to trigger needed flows. When mocking external dependencies, keep in mind that mocks can cause extra classes absent in production to be loaded; keep them only if safety and reproducibility benefits outweigh that impact.

## 8. Training long-running server applications

Server applications do not typically exit after a single request. With a single command:

~~~bash
java -XX:AOTCacheOutput=service.aot \
     -cp service.jar com.example.ServiceApplication
~~~

The JVM starts training and keeps the application running. After the representative workload finishes, stop the application via its controlled shutdown procedure. When the JVM exits, the assembly portion of `AOTCacheOutput` executes.

In environments where the server must remain running after recording ends, you can use `jcmd` to stop AOT recording:

~~~bash
jcmd -l
jcmd <pid> AOT.end_recording
~~~

`<pid>` is the process ID of the JVM currently training. `AOT.end_recording` ends recording and writes results to the file specified via `-XX:AOTConfiguration` and/or `-XX:AOTCacheOutput`. Attach permissions and JVM settings must allow using `jcmd`.

For production servers, do not train directly with traffic that causes uncontrolled side effects. Use a staging environment or an isolated deployment with synthetic data, a sandbox database, and mocked/stubbed external integrations.

## 9. Spring Boot executable JARs: preparing layout before training

For Spring Boot executable JARs, use Spring Boot's unpacking/extraction capability. This layout puts the classpath into separate JARs and better matches AOT cache class-loading requirements.

Example with a Spring Boot version supporting tools jarmode:

~~~bash
java -Djarmode=tools -jar my-app.jar \
     extract --destination application
~~~

After extracting, switch to the directory:

~~~bash
cd application
~~~

From here, run the application via the launcher JAR in the extracted layout and create the cache:

~~~bash
java -XX:AOTCacheOutput=app.aot \
     -jar my-app.jar
~~~

Notes:

- The JAR filename in the extracted directory depends on the input artifact; use the exact generated filename.
- The cache must be used with the matching extracted layout; merely adding `-XX:AOTCache` when running the original uber JAR will not work as expected.
- Use the same JDK 25, classpath, and JAR timestamps.
- Rebuild the cache when the artifact/dependencies change.

### Startup-only training variant

Spring supports letting the ApplicationContext exit immediately after refresh:

~~~bash
java -XX:AOTCacheOutput=app.aot \
     -Dspring.context.exit=onRefresh \
     -jar my-app.jar
~~~

This can create a cache after non-lazy singletons have been initialized. However, it **only simulates the startup phase**; it does not run most request/business methods. If you want to leverage JEP 515 method profiles, train with part of a near-production workflow instead of using `spring.context.exit=onRefresh` alone.

### Running Spring Boot with the cache

Once `app.aot` exists, start the extracted application:

~~~bash
java -XX:AOTCache=app.aot \
     -jar my-app.jar
~~~

Spring Boot and the JVM still need compatible runtime/dependencies. Check JVM logs to confirm the cache loads rather than relying only on the application starting successfully.

## 10. Compatibility conditions between training and production

An AOT cache is tied to a specific application and environment. Do not treat a `.aot` file as a universal artifact usable with any JAR or machine.

Important conditions:

| Factor | Requirement |
| --- | --- |
| Application | Same application and matching artifact state |
| JDK | Same JDK release; should use the same vendor/build in the pipeline |
| Operating system | Same compatible OS family/environment |
| CPU | Same CPU architecture |
| Classpath/module path | Must be compatible with training; keep same JAR order |
| JAR timestamps | Preserve timestamps between training and production |
| JVM options | Avoid flags altering class loading or incompatible instrumentation |
| Agents | Do not use JVMTI agents that modify bootstrap/system class loaders incompatibly |

For classpaths, Spring Framework documentation recommends an explicit list of JARs instead of directories or wildcards; when using a cache, the classpath should keep the same order as training. Production may append extra JARs or directories at the end where supported, though those additions are not cached from the earlier training.

**Do not build a cache from build A and use it for build B** just because the JAR names match. Code, dependency, JDK, OS, or architecture changes can invalidate the cache. In CI/CD, build the cache from the exact artifact to be released and tie the cache to the same artifact version/digest.

### Some JVM options/agents can make the cache unusable

Some diagnostic flags or agents altering class loading can make the cache incompatible. Oracle documents cases involving JVMTI, changing the module path, or patch/upgrade module options. When a cache fails to load, inspect AOT logs and check option differences instead of trying to force the JVM to use the cache.

## 11. GC limitations of the AOT cache in JDK 25

When using **JDK 25's** AOT cache, note collector support limits: the AOT object caching mechanism in JDK 24/25 does not yet support **ZGC**. If a workload uses ZGC, do not assume adding `-XX:AOTCache` alone will make the cache work.

This limitation changed in **JDK 26** with JEP 516 — Ahead-of-Time Object Caching with Any GC. Therefore:

- This lesson's content applies to the JDK 25 workflow.
- When running JDK 25 with AOT cache, use a supported collector and verify on the target JDK/vendor build.
- If upgrading to JDK 26 or newer, check that release's documentation; do not mechanically apply JDK 25's ZGC limit.

## 12. Resources required for training and assembly

With `-XX:AOTCacheOutput`, the JVM automatically launches a second process for assembly when training finishes. The assembly process uses its own heap; in resource-constrained environments, memory demand during the overlap window between the two processes can be roughly double the heap configured for training.

For example, if the training JVM uses `-Xmx2g`, budget additional RAM for the assembly JVM and OS/container overhead. Do not assume total container RAM only needs to equal one JVM's `-Xmx`.

~~~bash
java -Xms1g -Xmx2g \
     -XX:AOTCacheOutput=app.aot \
     -cp app.jar com.example.App training
~~~

If resources are insufficient for two JVMs to run concurrently, separate `record` and `create`:

- Run training on a machine with a near-production workload and environment.
- Run assembly in a separate job with more RAM/CPU while still matching the target deployment's JDK release, OS, and CPU architecture.
- Save `app.aotconfig` as a versioned intermediate artifact.
- Do not transfer cache files across different architectures or operating systems.

JDK 25 allows passing extra JVM options to the assembly process via the `JDK_AOT_VM_OPTIONS` environment variable. This is an advanced option; configure it only when adjusting cache creation and after verifying option compatibility.

## 13. Verifying whether the cache is actually loaded

An application starting successfully does not mean the cache was used. Inspect AOT and class-loading logs.

### Enable AOT logging

~~~bash
java -Xlog:aot \
     -XX:AOTCache=app.aot \
     -cp app.jar com.example.App
~~~

Look for messages about cache loading, mismatches, or conditions causing the cache to be skipped.

### Enable class-loading logging

~~~bash
java -Xlog:class+load=info:file=class-load.log \
     -XX:AOTCache=app.aot \
     -cp app.jar com.example.App
~~~

The log lets you observe class-loading sources; classes fetched from the cache can display a source like `shared objects file`. Do not check only a few classes and conclude every class was cached.

### Fail-fast check mode

~~~bash
java -XX:AOTCache=app.aot \
     -XX:AOTMode=on \
     -Xlog:aot \
     -cp app.jar com.example.App
~~~

`AOTMode=on` requires the cache to load successfully; otherwise, the JVM reports an error. Use this in CI/staging to check compatibility. After verification, production should usually keep `auto` so the application can still run if the cache cannot be loaded.

## 14. Measuring effectiveness: startup and warm-up are two distinct metrics

The AOT cache targets both startup and warm-up, though these two goals are not identical:

- **Startup:** time from JVM start until the application is ready to serve initial work.
- **Warm-up:** time for throughput/latency to reach a steady state after the application is running.

JEP 515 adds method profiles to the cache, so the training workload affects warm-up gains. If you only run startup training, you cannot expect the cache to contain good profiles for business methods that were never called.

### Metrics to measure

| Metric | How to measure |
| --- | --- |
| Startup p50/p95 | Multiple cold starts under identical conditions |
| Time-to-ready | From JVM start to actual readiness |
| Warm-up latency | p50/p95/p99 across intervals after start |
| Throughput | Requests/second or records/second by workload |
| CPU | CPU time/utilization during startup and warm-up |
| Memory | RSS, heap, container memory |
| Cache artifact | `.aot` file size, creation time, and distribution |
| Reliability | Error rate, restarts, cache load failures |

### Controlled comparison

1. Run the same artifact **without cache** as baseline.
2. Build the cache using a fixed training workload.
3. Re-run the same artifact **with cache**.
4. Repeat multiple times, alternating run order to reduce machine thermal or background load effects.
5. Keep JDK, GC, heap, CPU limits, OS, and classpath identical.
6. Compare startup and warm-up separately.
7. Evaluate cache size, training/assembly time, and CI cost as well.

Do not take benchmark numbers from a demo program as a promise for a service with databases, networking, TLS, or complex framework initialization. Results depend on workload, environment, and similarity between training and production.

## 15. Common errors and diagnostic guidance

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| No `.aot` file after training | Process did not exit / recording incomplete; file write permissions | Check JVM exit, logs, and path |
| Cache does not load | Different JDK release, OS, CPU, classpath, or JVM options | Regenerate cache in the target environment |
| Cache loads but no improvement | Training workload unrepresentative or bottleneck is I/O | Measure startup/warm-up and profile separately |
| Only startup improves | Training did not execute business methods | Add production-like workload to capture method profiles |
| Cache too large | Training loaded many unnecessary classes | Trim test frameworks/unused paths in training |
| Assembly hits OOM | Both JVMs need heap and RAM | Increase resources or separate record/create |
| Spring Boot cache has no effect | Running uber JAR instead of extracted layout | Use tools jarmode extract and matching layout |
| `AOTMode=on` reports error | Cache incompatible or missing | Check `-Xlog:aot`, classpath, and JVM flags |
| Using JDK 25 with ZGC | JDK 25 AOT object cache does not yet support ZGC | Use a supported collector or evaluate JDK 26+ |
| Stale cache after deploy | New artifact/dependencies without rebuilding cache | Build cache alongside the new artifact |

### Isolation workflow

~~~mermaid
flowchart TD
    A["Build cache with JDK 25"] --> B{".aot file created?"}
    B -->|No| C["Check training exit, write permissions, assembly, and RAM"]
    B -->|Yes| D["Run with -XX:AOTMode=on -Xlog:aot"]
    D --> E{"Cache loaded?"}
    E -->|No| F["Compare JDK, OS/CPU, classpath, JAR timestamps, and JVM options"]
    E -->|Yes| G["Measure startup and warm-up"]
    G --> H{"Meets target?"}
    H -->|No| I["Improve training workload or drop cache if no benefit"]
    H -->|Yes| J["Package cache with artifact and roll out"]
~~~

## 16. Automating in CI/CD

The cache must be created from the exact artifact to be deployed. A pipeline can be split into:

1. **Build:** compile, test, package application.
2. **Extract:** create the proper layout if the app uses a Spring Boot executable JAR.
3. **Training:** run representative workload with matching JDK and compatible environment.
4. **Assembly:** build the `.aot` file.
5. **Verify:** launch the app with `-XX:AOTMode=on`, inspect logs and smoke tests.
6. **Package:** store cache alongside artifact metadata.
7. **Deploy:** pass `-XX:AOTCache=<path>` to the production process.
8. **Observe:** measure startup/warm-up and cache load success rate.

### Metadata to store with the cache

~~~yaml
applicationArtifact: "service-1.4.2.jar"
applicationSha256: "<artifact-digest>"
jdkVendor: "<vendor>"
jdkVersion: "25"
os: "<target-os>"
architecture: "<target-cpu>"
collector: "<supported-gc>"
trainingProfile: "smoke-plus-business-workflow"
cacheFile: "service.aot"
createdAt: "<timestamp>"
~~~

This is illustrative pipeline metadata, not a standard JVM configuration format. Digest, JDK build, and target platform values must be populated dynamically by the pipeline.

Do not push caches into a shared registry without tying them to artifact/version/platform. Whenever code, dependencies, JDK release, or OS/CPU change, rebuild the cache and verify before deploying.

## 17. Safety when training applications with side effects

Training runs the real application. If the application sends emails, calls payments, writes to databases, or consumes messages, these actions can happen in the training environment.

Before running:

- Use a sandbox database or resettable test data.
- Mock/stub payment, email, SMS, and external services with side effects.
- Do not use personal data or production secrets without an approval process.
- Ensure message queues do not accidentally consume production messages.
- Prevent training from creating real invoices, payments, notifications, or jobs.
- Record configurations and workloads for reproducibility.
- Restrict filesystem write, network, and secret access for the training job.

If production workloads are needed to gather profiles, design a dedicated controlled process with observability and data protection. Training is not an excuse to replay requests arbitrarily against production systems.

## 18. Hands-on lab: creating a cache for a Java 25 application

### Part A — Simple application

1. Install JDK 25 and confirm `java -version`.
2. Build a runnable JAR with a main class.
3. Run a cache-free baseline and record startup/warm-up.
4. Create the cache:

~~~bash
java -XX:AOTCacheOutput=demo.aot \
     -cp demo.jar com.example.App training
~~~

5. Verify `demo.aot` was created.
6. Run again:

~~~bash
java -XX:AOTCache=demo.aot \
     -cp demo.jar com.example.App production
~~~

7. Enable `-Xlog:aot` to confirm cache loading.
8. Compare multiple runs, recording startup p50/p95 and warm-up throughput.

### Part B — Training with method profiles

1. Pick at least two frequently used business paths.
2. Design a test workload calling those paths with representative inputs.
3. Run the application with `-XX:AOTCacheOutput=demo.aot`.
4. Keep the application running while the workload executes; then stop training.
5. Build the cache and re-run the same workload.
6. Compare warm-up of trained methods against uncalled branches.
7. Vary the training workload and observe the impact on the cache.

### Part C — Spring Boot

1. Build an executable JAR.
2. Extract the application using `-Djarmode=tools`.
3. Run startup-only training with `spring.context.exit=onRefresh` to see its limits.
4. Run another training with a near-production workflow: start the server, send business requests, then end training in a controlled manner.
5. Build the cache and restart with `-XX:AOTCache`.
6. Inspect class-loading logs, startup time, and warm-up latency.

### Self-assessment questions

- What does JEP 514 change in how JDK 25 creates an AOT cache?
- What data does JEP 515 add to the cache and what phase does it improve?
- Why can a single `AOTCacheOutput` command still launch a second JVM?
- When should `record` and `create` be separated?
- Why is training solely with `spring.context.exit=onRefresh` insufficient for method profiling?
- Which application and environment characteristics is the cache tied to?
- Why can't you build a cache once and use it across every OS/CPU?
- When do you use `AOTMode=on` for verification vs. `auto`?
- Why must JDK 25 watch out for ZGC limitations?
- How do you keep training from sending real emails or payments?
- If startup stays unchanged while warm-up improves, what might that indicate about method profiles?

## 19. Pre-release AOT cache checklist

- [ ] Training uses JDK 25 and matches production target OS/CPU.
- [ ] Cache is created from the exact release artifact and classpath.
- [ ] Classpath/JAR order and timestamps are kept consistent.
- [ ] Training workload represents startup and business flows to optimize.
- [ ] If JEP 515 benefits are desired, training executes hot methods.
- [ ] Training causes no production side effects and exposes no sensitive data.
- [ ] The `.aot` file is fully created and readable at runtime.
- [ ] Assembly has enough RAM; if needed, training and create are separated.
- [ ] Cache is verified with `-XX:AOTMode=on` and AOT logs.
- [ ] Startup/warm-up are measured against baseline under identical conditions.
- [ ] GC is verified; do not assume JDK 25 supports ZGC for AOT cache.
- [ ] Cache is versioned alongside application artifact, JDK, and platform.
- [ ] A rebuild process exists when build/dependencies/JDK/platform change.
- [ ] Production can continue running if the cache fails to load in `auto` mode.
- [ ] A rollback plan exists to launch without the cache.

**Completion criteria:** learners can create an AOT cache on JDK 25 with `-XX:AOTCacheOutput`, explain automatic training/assembly, choose representative workloads to capture class data and method profiles, verify cache loading, measure startup/warm-up, and package the cache properly with the artifact/platform. Caches should only be released with evidence of compatibility and effectiveness; the application must still run correctly without the cache.

## 20. Official documentation

- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache foundation introduced in JDK 24.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): `-XX:AOTCacheOutput` mechanism combining training and assembly in one invocation.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method profiles collected during training and stored in Java 25's AOT cache.
- [The java Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `AOTCache`, `AOTCacheOutput`, `AOTConfiguration`, `AOTMode`, and cache load behavior.
- [The jcmd Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `AOT.end_recording` command.
- [HotSpotAOTCacheMXBean — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/jdk/management/HotSpotAOTCacheMXBean.html): AOT recording lifecycle.
- [Spring Boot — AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html): extraction and usage of AOT cache with executable JARs.
- [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): training, production-like workflows, classpath, and class loading.
- [Inside Java — Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/): guide to training, assembly, compatibility conditions, resource limits, and cache verification.

When upgrading the JDK, check documentation for the exact release being run. For example, the ZGC limit noted in this lesson applies to JDK 25's AOT cache; JDK 26 introduces JEP 516 extending AOT object caching to other GCs. Do not turn a Java 25 limitation into a blanket claim for all newer JDKs.
