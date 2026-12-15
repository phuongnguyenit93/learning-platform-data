# Creating an AOT Cache, Measuring Startup, and Comparing with Uncached Runs

> **Chapter:** Integrated Exercises
>
> **Objective:** Use JDK 25's AOT cache to reduce class loading/linking work and improve warm-up via method profiles. This lab creates a cache from a representative workload, verifies that the cache is loaded, measures the same application with and without the cache, and then decides whether to include the cache in the deployment artifact.

## 1. Learning Outcomes

After this lab, you can:

1. Explain what information an AOT cache stores and how it differs from a native executable.
2. Build a fixed artifact using JDK 25.
3. Run a training workload and generate a `.aot` file.
4. Reuse the cache with the matching application, JDK, operating system, and CPU architecture.
5. Verify that the JVM actually loads the cache.
6. Measure startup and warm-up under the same workload, both with and without the cache.
7. Interpret results using the median and analyze variance.
8. Decide whether to regenerate the cache in CI for every release.

**Version note:** JDK 25 adds one-step cache creation via JEP 514 and stores method-execution profiles in the cache via JEP 515. This is the workflow used in this lab. JDK 25.0.5.1+4 is an Oracle update released on 17/11/2026 (BPR updated on 24/11/2026); when performing this lab, use the latest update supported by your vendor and record the exact tested build.

## 2. What Is an AOT Cache?

AOT stands for Ahead-of-Time. The JVM performs ahead of time some of the work normally done when an application starts running, then saves the result to a cache for reuse in subsequent runs.

In JDK 25, an AOT cache can contain:

- Class metadata already read, parsed, loaded, and linked.
- Certain pre-initialized heap objects.
- Method-execution profiles collected during the training run per JEP 515.

When starting with the cache, the JVM can reuse the prepared classes and objects. Method profiles also give the JIT compiler information about hot methods earlier, allowing it to begin optimizing code sooner.

An AOT cache **is not a native executable**. The application still runs on the JVM; the JIT remains active and continues gathering runtime information. The cache helps the JVM reduce part of startup and warm-up overhead.

### AOT Cache and Related Features

| Component | Role |
| --- | --- |
| AOT cache | Stores optimization artifacts for the JVM to reuse when running the application |
| CDS (Class Data Sharing) | Class data sharing mechanism; related foundation for preparing classes ahead of execution |
| JIT compiler | Compiles bytecode to native code while the application runs |
| Native Image | Compiles an application into a standalone executable with a different build and runtime model than a standard JVM |

For applications running on JDK 25, start with the AOT cache. You do not need to create CDS archives manually with legacy flags when your goal is using the current AOT cache workflow.

## 3. Important AOT Cache Changes in Java 25

| JEP | Version | Significance |
| --- | --- | --- |
| JEP 483 — Ahead-of-Time Class Loading & Linking | JDK 24 | Introduced the AOT cache and the training, assembly, production model |
| JEP 514 — Ahead-of-Time Command-Line Ergonomics | JDK 25 | Allows creating the cache in a single run via `-XX:AOTCacheOutput` |
| JEP 515 — Ahead-of-Time Method Profiling | JDK 25 | Stores method profiles from the training run in the AOT cache to assist warm-up |
| JEP 516 — Ahead-of-Time Object Caching with Any GC | JDK 26 | Extends AOT object caching to work with any garbage collector, including ZGC |

In JDK 25, `-XX:AOTCacheOutput=...` handles both training and assembly. The JVM records the workload and then launches a helper JVM to assemble the cache when the training process exits. This is the concise path recommended for this lab.

JDK 25 does not yet fully support AOT object caching with ZGC. If an application requires ZGC, consider this version limitation; JEP 516 resolved it starting in JDK 26. Do not assume JDK 25 limitations apply to newer JDKs without checking their documentation.

## 4. The Three-Phase Model

Even though JDK 25 can combine the first two steps into one command, understand the three logical phases:

~~~text
TRAINING
Run the application with a representative workload
        |
        v
Record classes, objects, and method profiles
        |
        v
ASSEMBLY
Create the AOT cache file (.aot)
        |
        v
PRODUCTION
Launch the same application with -XX:AOTCache
        |
        v
Measure startup and warm-up
~~~

Training answers the question: which classes does the application actually load, which objects does it initialize, and which methods does it invoke frequently? The cache is valuable when those answers closely match the production workload.

If training only runs startup and exits, the cache may capture initialization well while missing method profiles for key request paths. If training runs a massive test suite unlike production, the cache may retain many unnecessary classes and profile the wrong code paths.

## 5. Preparing the Environment and Artifact

This lab uses a small command-line Java application so the full lifecycle is easy to reproduce. You can substitute a real application once you master the workflow.

### 5.1. Check the JDK

Use the exact same JDK 25 for compiling, training, and production runs:

~~~bash
java --version
javac --version
~~~

Record the JDK vendor and full version string, operating system, CPU architecture, garbage collector, and important JVM options.

Do not record only "Java 25"; a cache is built for a specific application, JDK release, and OS/CPU architecture pair. Whenever any of these factors changes, regenerate the cache.

### 5.2. Create the Demo Source Code

Create `src/main/java/com/example/AotDemo.java`:

~~~java
package com.example;

import java.util.Locale;

public final class AotDemo {

    private static final int OPERATIONS = 120_000;

    private AotDemo() {
    }

    public static void main(String[] args) {
        long started = System.nanoTime();
        long checksum = 0;

        for (int i = 0; i < OPERATIONS; i++) {
            boolean premium = (i % 3) == 0;
            checksum += calculateOrderTotal(i, premium);
        }

        double applicationWorkMs =
                (System.nanoTime() - started) / 1_000_000.0;

        System.out.printf(
                Locale.ROOT,
                "operations=%d appWorkMs=%.3f checksum=%d%n",
                OPERATIONS,
                applicationWorkMs,
                checksum);
    }

    private static long calculateOrderTotal(int orderId, boolean premium) {
        long subtotal = 1_000L + (orderId % 997) * 17L;

        if (premium) {
            subtotal = subtotal * 95 / 100;
        }

        return applyTax(subtotal);
    }

    private static long applyTax(long amount) {
        return amount + amount * 8 / 100;
    }
}
~~~

The program repeatedly calls `calculateOrderTotal()` and `applyTax()`, creating a finite workload so training terminates cleanly. This is only an illustrative workload. For real applications, use business operations, endpoints, and data representative of production.

The `appWorkMs` field measures only the workload body after `main()` starts. It **does not measure total JVM startup time**. The benchmark section below uses an external timer to measure the entire process.

### 5.3. Compile and Package Once

On Linux or macOS:

~~~bash
mkdir -p build/classes
javac --release 25 -d build/classes src/main/java/com/example/AotDemo.java
jar --create --file build/aot-demo.jar --main-class com.example.AotDemo -C build/classes .
~~~

On PowerShell, create the directory with `New-Item -ItemType Directory -Force build/classes`, then run the same `javac` and `jar` commands.

For applications with many dependencies, package using the project's existing build process, then use the exact same list of JARs on the classpath for training and production.

**Do not rebuild the JAR between training and benchmarking.** The cache is tied to the application and classpath used when creating it. If bytecode, dependencies, or JAR contents change, you must create a new cache.

## 6. Creating the AOT Cache in One Command in JDK 25

Run the training workload and instruct the JVM to write the cache:

~~~bash
java -XX:AOTCacheOutput=build/aot-demo.aot -cp build/aot-demo.jar com.example.AotDemo
~~~

JDK 25 performs:

1. Runs the application in training mode.
2. Records observed classes, objects, and method profiles.
3. When the application exits, launches a helper JVM for assembly.
4. Writes the cache to `build/aot-demo.aot`.

The demo app exits on its own, so this is a finite training run. For long-running servers, you need a controlled way to end the recording; do not forcibly kill the process before the cache finishes writing.

After the command completes, verify the file:

~~~bash
ls -lh build/aot-demo.aot
~~~

On PowerShell:

~~~powershell
Get-Item build/aot-demo.aot | Select-Object Name, Length, LastWriteTime
~~~

If the file does not appear, inspect the exit codes and logs of both the training and assembly processes. The cache is written when the JVM exits; a forcibly terminated training run may fail to produce a valid cache.

### 6.1. Why Must the Training Workload Resemble Production?

Method profiles in JDK 25 inform the JIT about frequently invoked methods. If training only performs startup, request-handling methods may not be identified as hot.

For web applications or services:

- Exercise main routes, not just health checks.
- Use payloads and data sizes close to production.
- Include common authentication, serialization, data access, and business flows.
- Let the workload run long enough and with enough iterations for hot code paths to emerge.
- Avoid running unrepresentative test frameworks or test suites if they only load extra auxiliary classes.

Training can be based on integration tests or a replay of production-like traffic. Whichever you choose, keep the artifact and classpath identical between training and production.

## 7. Verifying That the Cache Can Be Loaded

Before benchmarking, run a strict check on JDK 25:

~~~bash
java -XX:AOTMode=on -XX:AOTCache=build/aot-demo.aot -Xlog:aot -cp build/aot-demo.jar com.example.AotDemo
~~~

In JDK 25, `AOTMode=on` requires the JVM to load the cache; if the cache is missing or incompatible, the JVM reports an error and exits. This is a verification mode, not the default choice for production.

Note for future JDK upgrades: JDK 27 documentation treats `on` as an alias for `required` and discourages using `on` in new configurations. If migrating this lab to JDK 27, use `-XX:AOTMode=required` for fail-fast verification; `auto` mode remains appropriate for production. The `-XX:AOTMode=on` command above is for the JDK 25 runtime.

To check which classes are loaded from the cache, enable class-loading logs as well:

~~~bash
java -XX:AOTMode=on -XX:AOTCache=build/aot-demo.aot -Xlog:aot,class+load=info -cp build/aot-demo.jar com.example.AotDemo
~~~

`class+load` logs show the loading source of classes. Use logging during a separate verification run; do not enable verbose logging during official performance measurements because logging itself can skew results.

### Production Mode

In production, use `auto` mode:

~~~bash
java -XX:AOTMode=auto -XX:AOTCache=build/aot-demo.aot -cp build/aot-demo.jar com.example.AotDemo
~~~

`auto` is the default in JDK 25. When the cache is compatible, the JVM uses it. If the cache cannot be loaded, the JVM continues running the application without the cache. This fits production environments because an optimization failure will not prevent the application from starting.

You can keep `-Xlog:aot` during rollout to observe whether the cache is used or bypassed. Once stability is confirmed, adjust logging per operational policy.

## 8. Running an Uncached Baseline

For a clear control group, disable the AOT cache:

~~~bash
java -XX:AOTMode=off -cp build/aot-demo.jar com.example.AotDemo
~~~

`AOTMode=off` ensures this run uses no AOT cache. Keep the same JDK vendor/build, JAR and classpath, other JVM options, inputs, workload, machine, and container limits.

The two corresponding benchmark commands:

~~~bash
# Baseline
java -XX:AOTMode=off -cp build/aot-demo.jar com.example.AotDemo

# With cache
java -XX:AOTMode=auto -XX:AOTCache=build/aot-demo.aot -cp build/aot-demo.jar com.example.AotDemo
~~~

Do not include cache creation time in production startup time. Training and assembly are upfront preparation costs, whereas benchmarks measure runs using the already prepared artifact.

## 9. Measuring Startup Time and Warm-Up

A sound measurement separates two questions:

**Startup:** how long does it take from JVM process creation until the application is ready to accept its first piece of work?

**Warm-up:** once ready, how long does the application take to reach steady throughput/latency?

For a finite CLI program, you can measure the time from launching `java` until process exit. That figure covers JVM startup plus program workload. The `appWorkMs` field in the output helps inspect the body work separately, but does not replace external timing.

For a server:

- Measure from process/container creation until the readiness endpoint succeeds.
- After readiness, send the same request load and record latency/throughput across time windows.
- Do not treat a "Started" log line as readiness if the application cannot yet serve business requests.

### 9.1. Recommended Benchmark Procedure

1. Create the cache once from a fixed artifact.
2. Verify the cache loads using strict mode.
3. Run each variant in a fresh JVM process.
4. Perform at least 20–30 runs for each variant.
5. Alternate the order of cached and uncached runs to reduce effects from CPU temperature or background load.
6. Record every run's duration, not just the fastest run.
7. Compare medians and distributions; report p90/p95 as well if sample counts are sufficient.
8. Repeat on the exact runtime image and resource limits planned for deployment.

Do not draw conclusions from a single run. Factors such as JIT warm-up, filesystem page cache, CPU frequency scaling, antivirus, background processes, and container CPU quotas can cause substantial variance.

### 9.2. PowerShell Measurement Script

Run 30 iterations per variant, alternating order, and export results to CSV:

~~~powershell
$rows = [System.Collections.Generic.List[object]]::new()

for ($i = 0; $i -lt 30; $i++) {
    if (($i % 2) -eq 0) {
        $variants = @("no-cache", "aot")
    }
    else {
        $variants = @("aot", "no-cache")
    }

    foreach ($variant in $variants) {
        if ($variant -eq "no-cache") {
            $jvmArgs = @(
                "-XX:AOTMode=off",
                "-cp", "build/aot-demo.jar",
                "com.example.AotDemo"
            )
        }
        else {
            $jvmArgs = @(
                "-XX:AOTMode=auto",
                "-XX:AOTCache=build/aot-demo.aot",
                "-cp", "build/aot-demo.jar",
                "com.example.AotDemo"
            )
        }

        $watch = [System.Diagnostics.Stopwatch]::StartNew()
        & java @jvmArgs | Out-Null
        $exitCode = $LASTEXITCODE
        $watch.Stop()

        if ($exitCode -ne 0) {
            throw "Java process failed: variant=$variant exitCode=$exitCode"
        }

        $rows.Add([pscustomobject]@{
            Variant = $variant
            Run = $i + 1
            ElapsedMs = $watch.Elapsed.TotalMilliseconds
        })
    }
}

$rows | Export-Csv build/aot-results.csv -NoTypeInformation

$rows | Group-Object Variant | ForEach-Object {
    $values = @($_.Group.ElapsedMs | Sort-Object)
    $middle = [int][Math]::Floor($values.Count / 2)

    if (($values.Count % 2) -eq 0) {
        $median = ($values[$middle - 1] + $values[$middle]) / 2
    }
    else {
        $median = $values[$middle]
    }

    [pscustomobject]@{
        Variant = $_.Name
        Runs = $values.Count
        MedianMs = [Math]::Round($median, 2)
        MinMs = [Math]::Round($values[0], 2)
        MaxMs = [Math]::Round($values[-1], 2)
    }
} | Format-Table -AutoSize
~~~

This script times the entire process, including JVM initialization and CLI workload. For servers, replace process exit with readiness completion and use a load generator to measure warm-up.

### 9.3. Results Table to Record

| Variant | Runs | Median startup/process | p95 | Notes |
| --- | ---: | ---: | ---: | --- |
| No cache | 30 | Fill in result | Fill in result | `AOTMode=off` |
| With cache | 30 | Fill in result | Fill in result | `AOTMode=auto`, cache confirmed |

Compute change based on the median:

\[
\text{Improvement (\%)} =
\frac{T_{\text{no-cache}} - T_{\text{AOT}}}
{T_{\text{no-cache}}} \times 100
\]

A positive value means the cached variant is faster under that measurement. If the result is near zero or fluctuates across runs, the benefit may be smaller than measurement noise.

Do not treat a speedup ratio published in an article or JEP as a guarantee for your application. Results depend on class count, initialization behavior, workload, hardware, and measurement methodology.

## 10. Measuring Warm-Up Separately

JEP 515 adds method profiles to the AOT cache so the JIT can begin optimizing sooner. Therefore, besides startup, measure how fast steady state is reached.

For servers, split traffic after readiness into time windows:

| Window | What to observe |
| --- | --- |
| First requests | Latency immediately after readiness |
| First 1–10 seconds | JIT begins optimizing hot paths |
| 10–60 seconds | Whether throughput and latency approach steady state |
| Steady state | Compare long-term throughput/latency between both variants |

If the AOT cache speeds up readiness without changing long-term throughput, that can still be valuable for scale-to-zero or autoscaling workloads. If startup is faster yet subsequent latency degrades, analyze the training profile and JIT behavior before releasing.

Do not measure only the first run and draw conclusions. An AOT cache is an optimization; verify startup, warm-up, and steady state.

## 11. Cache Compatibility Requirements

An AOT cache is not a universal file shared across all applications. Main conditions:

| Component | Requirement |
| --- | --- |
| Application | Same artifact and classpath/module path structure used during training |
| JDK | Same JDK release; pin the exact same vendor/build for training and production |
| Operating system | Same OS |
| CPU | Same architecture |
| JARs | Preserve JAR contents and timestamps between training and production |
| Classpath | Use an explicit list of JARs; avoid directories, wildcards, and nested JARs in the training classpath |

The production classpath must contain the training classpath in the same order; trailing JARs or directories may be appended under cache conditions. Appended items are not treated as cached.

Regenerate the cache when:

- Rebuilding the application or changing bytecode.
- Adding, removing, or updating dependencies.
- Changing the classpath or module path.
- Upgrading the JDK release.
- Changing the OS or CPU architecture.
- Changing JVM configuration in ways that make the cache incompatible.

Do not copy a cache from x64 to AArch64, from Linux to Windows, or from JDK 25 to another JDK release.

## 12. Integrating the Cache into Pipelines and Containers

A release pipeline might include:

~~~text
1. Build artifact with pinned JDK
2. Record artifact checksum and metadata
3. Run training on that artifact with a representative workload
4. Create the AOT cache file
5. Verify the cache loads using AOTMode=on
6. Benchmark baseline and cache on the same runtime image
7. Package artifact + cache into the image for target OS/CPU
8. Run smoke test inside the final image
9. Promote the tested image
~~~

Keep the cache next to the artifact, for example:

~~~text
release/
  app.jar
  app.aot
  build-info.txt
~~~

In a container, copy the cache to the exact path used by the entrypoint:

~~~dockerfile
FROM eclipse-temurin:25-jre
WORKDIR /app
COPY release/app.jar /app/app.jar
COPY release/app.aot /app/app.aot
ENTRYPOINT ["java", "-XX:AOTMode=auto", "-XX:AOTCache=/app/app.aot", "-jar", "/app/app.jar"]
~~~

This is an illustrative example. Real release images must pin patch tags and digests, matching the vendor/build used in training and testing. Never use a cache built on a build host whose OS/architecture differs from the production container.

Do not build a cache once and reuse it indefinitely. A cache belongs to a specific state of the artifact and runtime; each new release should generate and verify its matching cache.

## 13. Spring Boot Application Case

For a Spring Boot executable JAR, use extract mode to obtain a classpath suitable for the AOT cache:

~~~bash
java -Djarmode=tools -jar my-app.jar extract --destination application
~~~

Change into the extracted directory and create the cache following the guide for your Spring Boot version. On Java 25+, training should run a portion of a production-like workload to collect method profiles, rather than only initializing the `ApplicationContext` and exiting immediately.

Conceptual workflow:

1. Extract the executable JAR.
2. Start the extracted application with `-XX:AOTCacheOutput=app.aot`.
3. Send representative traffic to the application.
4. Stop the application gracefully to complete writing the cache.
5. Restart with `-XX:AOTCache=app.aot`.
6. Run the same readiness probes and benchmark requests.

`-Dspring.context.exit=onRefresh` remains useful if the goal is caching only startup/context initialization. However, in Java 25, that does not capture method profiles of production requests; do not rely on it as the sole training run if you also want to optimize warm-up.

The cache must be used with the exact extracted application/classpath. Switching back to running a nested JAR with a different classpath may prevent the cache from taking effect.

## 14. Dedicated Workflow for Long-Running Applications

For server applications that do not exit on their own, the training run must be stopped cleanly after running the representative workload. The JDK starts recording AOT artifacts per JVM options and finishes recording when the JVM exits or when recording is stopped through the management interface.

JDK 25 provides `HotSpotAOTCacheMXBean.endRecording()` to end an active recording and wait for artifacts to finish writing. This API fits an external orchestrator when you do not want to embed training logic into business code.

Do not forcibly kill the process to end training. Ensure recording finishes and the cache file is completely written before packaging.

## 15. Separating Training and Assembly Under Memory Constraints

The one-step `-XX:AOTCacheOutput=...` command is convenient, but the helper JVM used for assembly needs its own heap. In memory-constrained environments, peak usage can rise noticeably compared to the training process heap alone.

In JDK 25's one-step workflow, the assembly helper JVM uses a separate heap of the same size as the training run's heap. Therefore, if training runs with `-Xmx2g`, the environment may need roughly 4 GB of heap capacity for both JVMs during the handoff phase, excluding native memory and other processes. If the container/CI runner lacks RAM, split record and create into two jobs or adjust heap sizing appropriately.

When two phases must be split, JDK 25 still supports the explicit configuration workflow:

~~~bash
# Training: record configuration
java -XX:AOTMode=record -XX:AOTConfiguration=build/app.aotconfig -cp build/aot-demo.jar com.example.AotDemo

# Assembly: create cache from configuration
java -XX:AOTMode=create -XX:AOTConfiguration=build/app.aotconfig -XX:AOTCache=build/aot-demo.aot -cp build/aot-demo.jar
~~~

In this workflow, training and assembly can run in separate CI steps, provided the JDK release, OS/CPU, and application match. Use this option when resource isolation is needed; for typical applications, prefer JDK 25's one-step command.

## 16. Limitations and Operational Principles

- An AOT cache is strictly an optimization. The application must run correctly even without a cache.
- Not all JVM options or JVMTI agents are compatible with the cache.
- An unrepresentative training workload can yield a less useful cache or skewed warm-up behavior.
- Cache creation costs CPU and memory; budget that cost in the pipeline, not in production startup.
- Caches can be large; measure disk size and creation time to evaluate storage and distribution costs.
- Do not use a cache as a substitute for trimming unnecessary dependencies, classpath entries, or startup logic.
- In JDK 25, AOT object caching does not yet support ZGC; JDK 26 extended support via JEP 516.
- When upgrading the JDK, rebuild the cache with the target JDK and re-run benchmarks.

## 17. Common Issues

| Symptom | Cause | Fix |
| --- | --- | --- |
| `.aot` file is not created | Training did not exit cleanly or assembly failed | Check exit codes and helper JVM logs; re-run training |
| Cache fails to load | Mismatched JDK, OS/CPU, artifact, or JVM options | Match the environment; verify with `AOTMode=on` |
| App runs but is not faster | `auto` bypassed incompatible cache or training was unrepresentative | Use `-Xlog:aot`, check classpath and workload |
| Cache lacks main processing paths | Training ran only startup or health checks | Send production-like requests during training |
| Works locally but not in container | Different OS/architecture/JDK or cache not copied | Build cache in matching target image/runtime and verify paths |
| Cache becomes invalid after a new build | Artifact/dependency changed | Generate a new cache for every release |
| Cache cannot be used with ZGC on JDK 25 | JDK 25 AOT object caching limitation | Use a supported GC on JDK 25 or upgrade to a JDK with JEP 516 |
| One-step training runs out of memory | Assembly helper JVM requires a separate heap | Lower heap size appropriately or split record/create into two jobs |
| Startup improves but warm-up does not | Training did not capture representative method profiles | Add real request workload and re-measure |
| Benchmark results are unstable | Too few runs, background load, or changing CPU conditions | Increase sample count, alternate variants, and report median/distribution |

## 18. Practice Exercises

### Exercise A — Create the Cache

Build `AotDemo` with JDK 25, create the JAR, and run training with `-XX:AOTCacheOutput`.

**Pass criteria:** the `.aot` file is created after the training and assembly JVMs finish.

### Exercise B — Verify the Cache

Run the application with `-XX:AOTMode=on`, `-XX:AOTCache`, and `-Xlog:aot`.

**Pass criteria:** the JVM loads the cache successfully and the application completes the workload.

### Exercise C — Compare With and Without Cache

Run the baseline with `AOTMode=off`, then run with `AOTMode=auto` and the cache. Use the PowerShell script in Section 9 to collect 30 samples per variant.

**Pass criteria:** produce the results CSV, median for each variant, and percentage change.

### Exercise D — Inspect Warm-Up

Convert the demo workload into a service with a readiness endpoint or use a sample app with a request handler. Train with representative traffic and measure request windows after readiness.

**Pass criteria:** separate measurements for startup, warm-up latency/throughput, and steady state.

### Exercise E — Compare After Modifying the Artifact

Create a cache, then rebuild the application or change a dependency and try using the old cache.

**Pass criteria:** explain why the cache is bound to application state and propose a cache-regeneration step in the release pipeline.

## 19. Pre-Release Checklist

- [ ] Use an organization-approved JDK 25 update and record the full version string.
- [ ] Build the artifact once and keep it unchanged across training, benchmarking, and production.
- [ ] Training workload represents real business flows.
- [ ] The `.aot` file is completely written after training/assembly.
- [ ] Cache is verified using strict verification mode.
- [ ] Production uses `AOTMode=auto` for safe fallback if the cache cannot load.
- [ ] JDK, OS, CPU architecture, classpath, and JVM options are compatible.
- [ ] JAR timestamps and classpath ordering are preserved.
- [ ] Startup and warm-up are measured separately; each variant has enough runs.
- [ ] Report median and distribution, not just the fastest run.
- [ ] Benchmarks run in a runtime image close to production.
- [ ] Regenerate the cache after every artifact or dependency change.
- [ ] Evaluated cache size and training/assembly cost.
- [ ] Checked garbage collector limitations for the exact target JDK.

## 20. References

1. [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache design and compatibility conditions.
2. [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): one-step AOT cache creation workflow in JDK 25.
3. [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method profiles stored in the cache to aid warm-up.
4. [Oracle Java 25 — java command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `AOTCacheOutput`, `AOTCache`, `AOTConfiguration`, `AOTMode`, and logging.
5. [Java SE 25 — HotSpotAOTCacheMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.management/jdk/management/HotSpotAOTCacheMXBean.html): ending AOT recording via `endRecording()`.
6. [Inside.java — Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/): training workloads, one-step cache creation, compatibility conditions, and verification.
7. [JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): ZGC support changes starting in JDK 26.
8. [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): JDK 25 updates and version details.
9. [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): creating and using caches for Spring apps, including method-profile notes on Java 25+.
10. [Spring Boot — AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html): workflow for extracting executable JARs and using an AOT cache.
11. [Oracle Java 27 — java command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): naming change for strict AOT mode, where `on` is an alias for `required` and no longer recommended.

**Key takeaway:** With Java 25, create the cache using `-XX:AOTCacheOutput`, run a production-like workload to capture method profiles as well, verify the cache before benchmarking, and use `AOTMode=auto` in production. Compare only when artifact, JDK, classpath, OS/CPU, and workload match; measure both startup and warm-up before deciding to ship the cache.
