# Verifying Startup Benefits with Before-and-After Data

A change to JVM configuration, application packaging, or class sharing is valuable only if it improves the behavior the system actually needs. Startup might speed up on a developer laptop without changing how quickly a Pod becomes ready to accept traffic; a class archive might trim class-loading time while increasing memory or adding build steps; cutting JVM initialization time might yield little help if the application still waits on a database or remote configuration.

To conclude that a change is beneficial, measure the exact same system before and after the change, define clear start/end milestones, control execution conditions, and repeat enough iterations. Data must show which portion of time improved, whether gains are consistent, and whether there are trade-offs in memory, CPU, errors, or build duration.

This lesson belongs to the Startup and Distribution chapter of the `RUNTIME_JVM_RUNTIME` module. It establishes a startup benchmarking workflow for JVM services—covering metric definitions, environment setup, collecting JVM/OS evidence, evaluating changes such as CDS/AppCDS and startup flags, statistical analysis, and writing decision reports.

## Objectives

After this lesson, you will be able to:

- Distinguish process start, JVM startup, application ready, and first-request latency.
- Select startup metrics aligned with operational goals.
- Design repeatable, fair before-and-after measurements.
- Control cold start, warm start, OS page cache, and container environments.
- Collect class loading, CDS, GC, JFR, and startup logs.
- Correlate JVM timing with CPU, memory, I/O, and service readiness.
- Compute improvement percentages, medians, percentiles, and variance.
- Spot skewed benchmarks caused by warm-up, caches, background load, or workload drift.
- Evaluate benefits alongside memory, build, operational, and stability costs.
- Write an evidence-backed before-and-after report with clear rollout recommendations.

## 1. Startup Has Multiple Time Milestones

No single startup number answers every question. A JVM service typically passes through multiple stages:

~~~text
Orchestrator / OS creates process
          |
          v
Native launcher and JVM initialization
          |
          v
VM bootstrap, module/class loading
          |
          v
Application initialization
          |
          v
Dependency connections / caches / migrations
          |
          v
Readiness succeeds
          |
          v
First request completes
          |
          v
Steady state and JIT warm-up continue
~~~

Stages can overlap. A service may report readiness before finishing all warm-up, or become ready only after connecting to databases and loading caches.

### 1.1. Milestones to Distinguish

| Milestone | Start | End | Question answered |
|---|---|---|---|
| Process startup | OS creates process | JVM/application process begins executing | How long until the process appears? |
| JVM startup | VM initialization starts | JVM finishes bootstrap per chosen milestone | How long until the runtime is ready for application code? |
| Application startup | Application bootstrap starts | Lifecycle callbacks/initialization complete | How long do the framework and app take to initialize? |
| Readiness time | Process start or container start | Readiness probe succeeds | When can the instance start receiving traffic? |
| First-request latency | First request sent | First response completes | How long must the first user wait? |
| Warm-up time | Readiness or first request | System reaches target performance state | When do throughput and latency stabilize? |

When measuring for rollouts or scale-out, readiness time usually matters more than raw JVM bootstrap time. When measuring CLI UX, time from user command invocation to first output may be the primary metric.

### 1.2. Define Milestones Before Benchmarking

Write down an explicit definition, for example:

> Startup time is the interval from the process start timestamp recorded by the harness until the readiness endpoint returns consecutive successes according to the test's readiness criteria.

If you switch to a different milestone after the change, the comparison becomes invalid. Never take time-to-`ApplicationStarted` on the old build and compare it against time-to-HTTP-readiness on the new build.

### 1.3. Measure First Request Separately

An application can become ready quickly while the first request is slow because:

- Classes or methods are loaded only upon request arrival.
- JIT compilation starts once code gets hot.
- Caches or connections are created on demand by the first request.
- DNS/TLS or connection pools are not yet initialized.
- Frameworks lazily generate serializers, reflection metadata, or proxies.

Record readiness and first-request latency separately to avoid hiding work deferred until after the service reports ready.

## 2. Choosing Metrics and Hypotheses

Before changing anything, define what needs improvement. Do not start with a JVM flag and then hunt for a metric that happens to look better.

### 2.1. Primary Startup Metrics

Depending on your goal, choose one or more metrics:

- Time to process start.
- Time to JVM initialized.
- Time to application ready.
- Time to first successful request.
- Time to first useful output for CLIs.
- Number of failed probes before readiness.
- Number of failed requests during startup.

Pick one primary metric for decision-making. Other metrics act as guardrails or explanatory signals.

### 2.2. Guardrails

Faster startup is not enough if it compromises stability. Also monitor:

| Group | Metrics to observe |
|---|---|
| CPU | CPU time to readiness, peak CPU, throttling |
| Memory | RSS, PSS, heap committed/used, NMT, cgroup memory |
| GC | GC count during startup, pause time, allocation |
| Class loading | Class count, load duration, class/archive source |
| I/O | Bytes read, file opens, disk latency |
| Application | Error rate, failed dependencies, retries, readiness probes |
| Warm-up | First-request latency, post-readiness throughput and p95 |
| Distribution | Artifact size, startup dependencies, build duration |

### 2.3. Write a Falsifiable Hypothesis

Example:

> AppCDS reduces readiness time by cutting class load/verification work at startup. The target improvement is at least 10% on the production image and JDK. Post-readiness RSS increases by no more than 5%, first-request p95 does not regress, and zero class loading/linkage errors occur.

A strong hypothesis states:

- Which change is tested.
- The expected mechanism of benefit.
- The primary metric and expected improvement.
- Guardrails that must not be violated.
- Workload and environment conditions.

## 3. Designing Before-and-After Measurements

Startup benchmarks are highly sensitive to environmental conditions. One faster run may simply reflect a warm OS page cache, an idler host CPU, or cached dependencies.

### 3.1. Hold Input Variables Constant

Between baseline and candidate, fix or record:

- JDK vendor, version, update, and build.
- JVM flags, except the flag under test.
- Application artifact and dependency versions.
- Container base image, image digest, and filesystem layout.
- CPU architecture, CPU quota, and CPU set.
- Memory limit, swap policy, and cgroup version.
- Environment variables, config shape, and working directory.
- DNS, database, remote configuration, and dependencies.
- Readiness probe, timeout, and retry policies.
- Workload, payload, and request count.

If multiple factors change simultaneously, you cannot attribute which factor drove the outcome.

### 3.2. Use the Same Artifact When Testing a JVM Flag

If the hypothesis tests a JVM flag, keep the application binary and image identical if possible. Change only that flag. If testing packaging or an AppCDS archive, explicitly note the artifact/archive as the tested variable.

### 3.3. Repeat Multiple Iterations

Startup time naturally varies due to scheduling, disk caches, DNS, CPU frequency, and background activity. Never draw conclusions from a single run.

A starting procedure:

1. Run a few pilot iterations to verify the harness.
2. Run at least 10 iterations per configuration in initial testing.
3. Increase iterations if variance is high or improvements are small.
4. Compare using medians and percentiles.
5. Retain every raw result rather than saving averages alone.

Run counts must be sufficient to distinguish true improvement from natural variance. No single fixed count fits every system.

### 3.4. Randomize or Interleave Ordering

Do not necessarily run all baseline iterations followed by all candidate iterations. If host load shifts over time, interleave or randomize:

~~~text
baseline, candidate, candidate, baseline,
candidate, baseline, baseline, candidate, ...
~~~

This lowers the risk that one variant consistently runs during a quieter window or warmer cache state.

### 3.5. Avoid Running Benchmarks Concurrently on the Same Host

Two JVM startup benchmarks competing for CPU, disk, and memory distort measurements. Sequential execution on a controlled host is best. If concurrency is necessary, use independent workers with matching specs and record any differences.

## 4. Cold Start and Warm Start

Cold/warm reflects the state of multiple cache layers, not just the JVM process.

### 4.1. Cold JVM Start

A new process spawns a new JVM. However, the OS page cache, filesystem cache, DNS cache, and remote dependencies may still be warm from the prior run.

Hence, restarting a process does not equal a system-wide cold start.

### 4.2. Warm Environment

A run may benefit from:

- JAR/class files already resident in OS page cache.
- Cached DNS results.
- Warm database connections or remote services.
- Pre-pulled container image layers.
- JIT/code cache or archive files cached by the OS.

Describe warm conditions explicitly rather than calling everything a "warm JVM."

### 4.3. Measure Both Modes Separately

If production sees both cold deployments and frequent restarts, measure separately:

| Mode | Condition |
|---|---|
| Cold environment | Fresh host/VM or worker per defined procedure; dependencies/caches controlled |
| Warm environment | Same host or node; filesystem and dependencies may be cached |
| Container restart | Fresh process/container, though host kernel and page cache may stay warm |
| Repeated invocation | Back-to-back runs of the same image on one host |

Never mix cold and warm observations into a single median.

### 4.4. Do Not Drop OS Caches Arbitrarily

Linux provides mechanisms to ask the kernel to drop caches, yet doing so affects the entire host and can disrupt other workloads. Never use this on production or shared hosts. For cold-cache experiments, use a dedicated lab VM/host with a deterministic initialization workflow.

## 5. Capturing Timing from an External Harness

An external harness measures process start to readiness without relying solely on log timestamps inside the application.

### 5.1. Use a Monotonic Clock

For intervals within a single process, use a monotonic clock such as `System.nanoTime()` in Java. Never subtract two wall-clock timestamps if the clock may jump due to synchronization.

The external harness should also use a monotonic clock. Record wall-clock timestamps separately for log correlation.

### 5.2. Java Example Marking Application Ready

The application can mark when initialization completes:

~~~java
public final class StartupMarkers {
    private static final long START_NANOS = System.nanoTime();

    public static void markReady() {
        long elapsedNanos = System.nanoTime() - START_NANOS;
        double elapsedMs = elapsedNanos / 1_000_000.0;
        System.out.printf(
                "APP_READY elapsed_ms=%.3f%n",
                elapsedMs);
    }
}
~~~

Place `markReady()` where the application truly satisfies readiness criteria. If the service is ready only after database and caches are ready, the marker must sit after those steps.

Internal markers decompose timing. The external harness still must verify the real readiness endpoint.

### 5.3. Measuring Readiness Externally

A benchmark script can:

1. Record monotonic start immediately before creating the process/container.
2. Launch the application.
3. Poll the health/readiness endpoint at a fixed interval.
4. Record the timestamp of first meeting success criteria.
5. Compute elapsed time.
6. Save exit code, logs, and metrics.

Do not poll so aggressively that probes generate noticeable load. Keep interval, timeout, and retry policies identical across all variants.

### 5.4. Readiness Must Be Stable

A single HTTP 200 can happen before the service handles steady traffic reliably. You can require consecutive successful probes or match production readiness conditions. This criterion must remain identical between baseline and candidate.

## 6. Measuring Phases Inside the JVM

End-to-end timing shows the outcome without revealing what drove the change. JVM evidence is needed to explain it.

### 6.1. Unified Logging

HotSpot provides unified logging for startup, class loading, CDS, and container ergonomics. Example:

~~~bash
java \
  -Xlog:startuptime=info \
  -Xlog:class+load=info \
  -Xlog:cds=info \
  -Xlog:os+container=info \
  -jar application.jar
~~~

Tags and log levels can vary by JDK. Verify with `java -Xlog:help` on the exact runtime. Logging incurs overhead and I/O; keep logging configs identical when comparing, or measure instrumentation overhead separately.

### 6.2. Class Loading

Class loading logs help determine:

- Number of classes loaded at startup.
- Whether classes came from JARs, modules, shared archives, or elsewhere.
- Which classes loaded only upon the first request.
- Class loading timing or order during bootstrap.

Class load count alone does not prove faster startup. Classes might load faster from an archive while the app still waits on dependencies or runs slow static initializers.

### 6.3. JFR from JVM Startup

Recordings can start immediately upon JVM launch:

~~~bash
java \
  -XX:StartFlightRecording=filename=/evidence/startup.jfr,settings=profile,dumponexit=true \
  -jar application.jar
~~~

JFR exposes class loading, thread starts, allocations, GC, CPU samples, and runtime events per JDK/settings. Available events depend on version and recording config.

Profile recordings add overhead. If startup benchmarks require high precision, split into two groups:

- Timing group with minimal instrumentation.
- Diagnostic group with JFR/logs to explain phases.

Never mix both groups as if they carried identical overhead.

### 6.4. GC and Allocation

GC logs during startup reveal:

- Whether GC occurred before readiness.
- Heap occupancy after collections.
- Allocation pressure from initialization.
- Pause times impacting readiness.

If startup gets faster yet triggers heavy allocation and GC right after readiness, first-request latency or warm-up can degrade. Measure post-readiness phases too.

## 7. Collecting OS and Container Metrics

JVM logs do not show all time spent waiting on CPU, disk, or container throttling.

### 7.1. CPU

Record:

- Process CPU time to readiness.
- Peak and average CPU usage.
- Container CPU throttling.
- Effective CPU count seen by the JVM.

On Linux, use `pidstat`, `top`, `time`, `perf`, or container metrics as appropriate. On Kubernetes, correlate CPU usage/throttling against quotas and node load.

### 7.2. Memory

Measure at process start, readiness, and after the first request:

- RSS/PSS.
- Heap used/committed/max.
- NMT summary if enabled from startup.
- Direct buffer pools.
- cgroup memory current/peak.

A startup optimization might map archives or build in-memory caches, increasing footprint. Record this trade-off alongside timing.

### 7.3. I/O and Filesystem

Startup can be dominated by reading JARs, classpath scanning, config files, certificates, fonts, native libraries, or archives. Record bytes read, file accesses, disk latency, and image extraction where possible.

If a candidate runs faster purely because files already sat in page cache, the experiment has not proven cold-start gains.

### 7.4. Container Startup

Measure milestones:

- Container create/start.
- Process start.
- Application marker.
- Readiness success.
- First request complete.

If image pulling or init containers dominate total time, JVM optimizations may improve only a small slice of total deploy duration.

## 8. Testing CDS and AppCDS

Class Data Sharing (CDS) lets the JVM use an archive of pre-prepared class data to cut part of startup work and share certain pages across JVM processes. AppCDS extends archiving to application and library classes on the classpath/module path in supported configurations.

### 8.1. Mechanisms Producing Gains

CDS/AppCDS can:

- Reduce part of class loading and processing work.
- Reuse class data stored in the archive.
- Share certain archive pages across processes.
- Cut time or footprint in suitable workloads.

Improvement depends on JDK, classpath/module path, archive compatibility, and how the app initializes. Never assume an archive helps every application.

### 8.2. Testing Workflow

1. Lock JDK build, image, and classpath/module path.
2. Run baseline with current CDS state.
3. Collect class loading logs and startup metrics.
4. Build or update the archive following the target JDK's procedure.
5. Run candidate with the archive.
6. Confirm logs show the archive was used and which classes were shared.
7. Compare readiness, first request, CPU, RSS/PSS, and linkage errors.

Archive and dynamic archive commands vary by JDK. Consult version-specific docs and check `-Xshare:help`, `-Xlog:cds=info`, and startup logs to verify the configuration took effect.

### 8.3. Controlling Compatibility

Archives can depend on JDK build, OS, architecture, classpath/module path, and runtime conditions. When changing the JDK or dependencies, regenerate/verify the archive per build policy.

If the JVM ignores the archive or falls back, the candidate benchmark did not actually test the intended feature. Verify the archive was mapped and used before analyzing results.

### 8.4. Trade-Offs

- Extra artifact to build and distribute.
- Archive may increase image size.
- Pipeline must update the archive on dependency changes.
- May alter memory mappings or RSS.
- Some classes are ineligible for sharing.

Weigh combined gains across startup, image size, build time, and memory.

## 9. Other Startup Changes Worth Measuring

### 9.1. JVM Flags and Ergonomics

Changing heap sizing, GC, thread counts, or compiler flags can affect startup. Yet flags optimizing throughput may not optimize time-to-ready.

Capture effective flags:

~~~bash
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
~~~

Compare actual effective settings, not just command-line strings in deployment manifests.

### 9.2. Classpath and Packaging

Fat JARs, exploded classpaths, or module paths exhibit different I/O and scanning characteristics. When comparing, keep dependencies and class sets fixed if packaging is what you intend to measure.

Measure image size, extraction time, class loading, and file access. Avoid changing packaging, JDK, and JVM flags simultaneously.

### 9.3. Lazy Initialization

Deferring initialization can speed up readiness while shifting cost onto the first request. Record first-request latency and warm-up to avoid misleading conclusions.

### 9.4. Parallel Dependency Initialization

Running initialization in parallel can shorten the critical path when steps are independent. Yet it can raise peak CPU/I/O, create contention, or tie readiness to the slowest branch.

Measure peak CPU, failures/retries, and resource contention. Ensure proper dependency ordering and cleanup when a branch fails.

### 9.5. AOT or Native Executables

Ahead-of-Time compilation or native executables can reshape the startup profile drastically, while also changing build pipelines, memory behavior, reflection/resource configs, and runtime characteristics. Comparisons must preserve workload/semantics and cover artifact size, build duration, memory, throughput, and compatibility.

## 10. Practical Benchmarking Workflow

### Step 1: Lock Goal and Metrics

Example: cut time-to-ready for a service in Kubernetes. Primary metric is process start to readiness success. Guardrails include first-request p95, RSS, peak CPU, and error rate.

### Step 2: Record Baseline Metadata

Save:

- Image digest and application commit.
- JDK vendor/version/build.
- Effective JVM flags.
- CPU/memory limits and node type.
- Probe configuration.
- Dependency endpoints/config.
- Cold/warm condition.
- Harness version and measurement timestamp.

### Step 3: Validate the Harness

Run a few iterations, verifying accurate process start and readiness markers. Check timeouts, retries, log timestamps, and exit codes. Never use pilot data for final decisions.

### Step 4: Measure Baseline

Run sufficient iterations, retaining per-run data. Record startup time, CPU, memory, first request, and errors.

### Step 5: Change One Factor

For example, enable AppCDS or change a single startup flag. Hold all other factors constant.

### Step 6: Verify Candidate Actually Took Effect

Inspect JVM flags, CDS logs, class loading logs, and application markers. If the setting was ignored or fell back, mark the trial invalid.

### Step 7: Measure Candidate

Use the exact same harness, readiness criteria, workload, and cache conditions. Run the same number of iterations as baseline.

### Step 8: Statistical Analysis and Guardrails

Compare medians, p90/p95 where appropriate, min/max, and spread. Compute percentage improvement. Check memory/CPU/first request and error rates.

### Step 9: Repeat in a Production-Like Environment

After lab benchmarks, verify on containers/nodes resembling production. Never extrapolate from a developer laptop to a cluster without verification.

### Step 10: Write Conclusion

State results, conditions, confidence, trade-offs, and rollout/rollback decisions.

## 11. Data Analysis

### 11.1. Store Raw Data

Each run should be its own row:

| run_id | variant | cache_mode | ready_ms | first_request_ms | cpu_ms | rss_mb | error |
|---|---|---|---:|---:|---:|---:|---|
| 001 | baseline | warm | | | | | |
| 002 | candidate | warm | | | | | |

Do not store only averages. Raw data lets you inspect outliers, condition shifts, and recompute statistics.

### 11.2. Medians and Percentiles

Startup times often exhibit skewed distributions due to occasional long I/O waits or scheduling delays. The median is less distorted by outliers than the arithmetic mean.

You can report:

- Median: typical outcome.
- p90/p95: slow tail.
- Min/max: observed range.
- IQR or standard deviation: spread, depending on distribution shape.

Percentiles require sufficient sample counts to be meaningful. With few runs, p99 is unstable.

### 11.3. Computing Improvement

For lower-is-better metrics:

\[
\text{Improvement \%} =
\frac{\text{Baseline} - \text{Candidate}}
{\text{Baseline}} \times 100
\]

Illustrative example: median readiness drops from 4.0 s to 3.4 s:

\[
\frac{4.0 - 3.4}{4.0} \times 100 = 15\%
\]

This represents a 15% improvement in median for the illustrative measurement. Review spread and guardrails before concluding.

### 11.4. Comparing Paired Runs

If baseline and candidate run on the same host, same cache state, and close together in time, pair runs by execution block. Comparing within-pair differences reduces host fluctuation noise.

Do not pair runs if conditions are not equivalent. Document statistical methods and outlier handling rules.

### 11.5. Confidence in Conclusions

An improvement smaller than natural variance may be unreliable. When results are close:

- Increase iteration counts.
- Reduce environmental noise.
- Use paired designs.
- Compute appropriate confidence intervals.
- Inspect each variant's distribution.

Never discard outliers simply because they worsen results. Exclude samples only for documented technical causes—such as a host reboot or dependency outage—and apply the rule symmetrically to both groups.

## 12. Example Before-and-After Data

The table below uses hypothetical numbers to illustrate reading results, not a guarantee of improvement from CDS or any specific JVM flag.

| Metric | Baseline median | Candidate median | Change |
|---|---:|---:|---:|
| Process start to readiness | 4.00 s | 3.40 s | -15.0% |
| First request latency | 180 ms | 245 ms | +36.1% |
| RSS at readiness | 310 MiB | 326 MiB | +5.2% |
| CPU time to readiness | 1.25 s | 1.18 s | -5.6% |
| Startup errors | 0 | 0 | Unchanged |

The candidate reaches readiness sooner, yet the first request slows down noticeably. This suggests some initialization was deferred until the first request. If the goal is fast rollouts while the first user still waits, assess whether that trade-off is acceptable.

Never look solely at the primary startup column. Interpret outcomes against product goals.

## 13. Separating JVM Time from Application and Dependency Time

Overall startup can be conceptualized as:

~~~text
Time to ready
  = process/VM bootstrap
  + application initialization
  + dependency readiness
  + probe/coordination delay
~~~

This is a conceptual decomposition; phases can overlap and do not necessarily sum linearly.

### 13.1. Fast JVM Yet Slow Dependencies

If logs show VM bootstrap finishes early while the app waits on the database, optimizing class loading may barely affect time-to-ready. Identify the critical path.

### 13.2. Application Ready Yet Slow Probes

Probe intervals, timeouts, and failure thresholds add delay after the application is ready. Hold probe config fixed for JVM benchmarks, or measure probe impact separately.

### 13.3. Image Pull and Node Scheduling

In Kubernetes, total time until a Pod is ready can also include scheduling, image pulling, volume mounting, and init containers. If your focus is application startup, isolate these milestones to see which layer a change actually affects.

## 14. Analyzing Class Loading and CDS Evidence

When testing CDS/AppCDS, link startup numbers with proof that the archive was actually used.

### 14.1. Checking Logs

Use unified logging appropriate to your JDK:

~~~bash
-Xlog:cds=info
-Xlog:class+load=info
~~~

Verify:

- Was the archive found and mapped cleanly?
- Were there any warnings or fallbacks?
- Which classes were shared?
- Which classes still loaded from JARs/module path?
- Did the candidate use the archive built for the exact current JDK and build?

### 14.2. Class Loading Drops Yet Startup Does Not

Possible reasons:

- Class loading is not on the critical path.
- Dependency initialization dominates total time.
- The archive helps some classes, yet the app runs heavy static initializers.
- Disk/CPU scheduling or remote calls dominate.

This does not necessarily prove CDS useless everywhere; it shows the current workload and environment did not achieve substantial end-to-end gains.

### 14.3. Faster Startup Yet Higher Memory

Archives can alter memory mapping or page sharing. Measure RSS/PSS and cgroup memory across multiple JVM processes. Shared pages can be accounted differently in RSS vs. PSS; do not infer from one metric alone.

## 15. Controlling Instrumentation Overhead

Verbose logs, JFR, profilers, and metrics can slow down startup. To keep primary benchmarks undistorted:

1. Pick minimal instrumentation for primary timing runs.
2. Use identical instrumentation for baseline and candidate.
3. Run a separate diagnostic batch to collect JFR/class logs for explanation.
4. When needed, quantify instrumentation overhead by running with and without it.
5. Document tools, settings, and output paths.

Never compare a baseline without JFR against a candidate with JFR and attribute the entire gap to a code change.

## 16. Sources of Benchmark Skew

| Skew source | Effect | Control |
|---|---|---|
| Different OS page cache | One variant reads classes/JARs faster | Separate cold/warm and randomize order |
| Host CPU background load | Startup time fluctuates | Run sequentially, log host load |
| CPU frequency/turbo | Run-to-run variation | Use stable hosts, record CPU conditions |
| Different container quotas | JVM throttled differently | Hold CPU/memory limits constant |
| Warm dependencies | Candidate benefits from remote caches | Keep dependency state identical or use proper stubs |
| Different probe config | Readiness time changes despite unchanged app | Fix interval/timeout/threshold |
| Different JFR/logging | Unequal instrumentation overhead | Keep settings identical or measure separately |
| Different workload | First request and warm-up non-equivalent | Fix payload/concurrency/request mix |
| Different JDK patches | Runtime behavior shifts | Record vendor/version/build |
| Single run only | Outcome depends on timing luck | Repeat and report distributions |
| Arbitrary outlier removal | Biased conclusions | Pre-defined sample exclusion rules |
| Changing multiple variables at once | Cannot isolate cause of gain | Vary one factor at a time or use clear factorial design |

## 17. Reporting Before-and-After Results

A verifiable report should include the following sections.

### 17.1. Objective

- Current startup problem.
- Target milestone to improve.
- Target improvement magnitude.
- Guardrails.

### 17.2. Configuration

- Baseline and candidate commits/image digests.
- JDK vendor/version/build.
- JVM flags.
- CDS/AppCDS archive version if applicable.
- OS, CPU, memory, and container limits.
- Dependency and readiness configuration.
- Cold/warm protocol.

### 17.3. Methodology

- Start/end marker definitions.
- Harness and version.
- Number of runs.
- Ordering/randomization.
- Workload.
- Instrumentation settings.
- Sample exclusion rules.

### 17.4. Results

- Per-run raw data.
- Medians and percentiles.
- Improvement percentage.
- CPU, RSS/PSS, heap, NMT, and GC.
- First-request latency and error rate.
- Class loading/CDS evidence.

### 17.5. Interpretation and Decision

Address:

- Does the gain exceed natural variance?
- Which startup phase changed?
- Which guardrails were impacted?
- Are trade-offs acceptable?
- Is additional testing in a production-like environment needed?
- Rollout, retention, or rollback decision.

Never declare a change successful based solely on an attractive median if first-request latency, memory, or error rate degraded.

## 18. Evidence-Backed Conclusion Template

Structured conclusion example:

~~~text
Change:
  Enabled AppCDS archive for service X image.

Scope:
  JDK build A, Linux x86-64, CPU limit 2,
  memory limit 1 GiB, warm-container benchmark.

Primary metric:
  Median process-start-to-readiness dropped from 4.0 s
  to 3.4 s, a 15% improvement.

Guardrails:
  RSS at readiness increased 5.2%.
  First-request latency increased 36.1%.
  Startup errors did not increase.

Evidence:
  CDS logs confirmed archive mapping.
  Class-loading logs showed application class groups
  shared in candidate.

Conclusion:
  Readiness improved under warm-container conditions,
  but first request is slower. Investigate deferred
  initialization before broad rollout.
~~~

Numbers in this example only illustrate presentation format. Real reports must use measured system data.

## 19. Startup Verification Checklist

- Clearly defined process start, JVM startup, readiness, and first request.
- Selected one primary metric and guardrails.
- Documented a falsifiable hypothesis.
- Locked JDK, image, flags, limits, dependencies, and workload.
- Separated cold start from warm start.
- Validated harness and readiness criteria.
- Ran multiple iterations and saved raw data.
- Randomized/interleaved execution order where appropriate.
- Controlled instrumentation overhead.
- Recorded effective JVM flags.
- Collected class loading/CDS logs when testing corresponding features.
- Used JFR/GC/OS metrics to explain the critical path.
- Compared CPU, RSS/PSS, heap, cgroup, and first-request latency.
- Computed medians/percentiles and improvement percentages.
- Documented outliers and sample exclusion reasons.
- Verified outcomes in a production-like environment.
- Evaluated artifact size, build cost, and operations if changing distribution.
- Made rollout/rollback decisions weighing both gains and trade-offs.

## Conclusion

Startup gains must be proven via before-and-after measurements using identical definitions, identical workloads, and controlled environmental conditions. Separate process start, JVM bootstrap, application initialization, readiness, and first request; a change can improve one milestone merely by shifting cost onto the next.

Repeat runs, keep raw data, use medians/percentiles, and check variance. Combine external harnesses with JVM logs, JFR, GC, class loading/CDS evidence, and OS/container metrics to isolate the critical path. Finally, evaluate startup alongside CPU, memory, first-request latency, errors, artifact size, and build cost. A change is worth deploying only when gains are repeatable, aligned with operational goals, and respect all defined guardrails.
