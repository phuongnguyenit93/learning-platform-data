# Investigating GC, Memory Pressure, and Recurring Application Errors

A Java service can gradually slow down, consume more memory, and temporarily stabilize after a restart. A few hours later, timeouts and exceptions reappear. This pattern suggests a useful hypothesis, but it is not enough to conclude the service has a memory leak or that GC is the root cause.

This hands-on lab uses Datadog to connect runtime metrics, process/container metrics, APM traces, logs, and profiles within a single investigation. The illustrative subject is the Spring Boot application `orders-api` in the `lab` environment. Learners generate bounded load, identify each JVM, distinguish transient allocations from retained data, and verify recurring errors across versions.

The numbers and scenarios here are illustrative examples defined by the lab. When applying them, record your environment's actual measurements; do not use these figures as default thresholds for other systems.

## 1. Required outcomes and lab scope

Upon completion, you should be able to answer five questions with evidence:

1. Which memory layer is growing: Java heap, off-heap areas, process memory, or memory accounted to the container?
2. Is GC reclaiming efficiently, or consuming heavy resources while live data keeps growing?
3. Did latency and errors appear before or after memory/GC shifts, and on which JVM?
4. Do new errors come from the fix build, an old instance, reprocessed old data, or another cause?
5. After the change, under what conditions is the system stable, and what remains unproven?

Lab deliverables include an investigation dashboard, a timeline with absolute timestamps, a hypothesis table, links to evidence, and a fix-verification conclusion. You can keep the write-up in a Datadog Notebook or your team's operational documentation.

This lab assumes the application already runs and sends data to Datadog. If you have traces but lack runtime metrics or profiles, complete the signal verification step before generating load. Any missing data source must be documented as an observation limit.

Use a test environment with dedicated resource limits. You do not need to exhaust memory or crash processes to achieve the learning goals. A bounded upward heap trend is sufficient to practice forming hypotheses and distinguishing forms of memory pressure.

## 2. Mapping memory layers before reading utilization percentages

Three observation layers often sit side by side yet measure different quantities:

| Layer | Question to answer | How to interpret in an investigation |
| --- | --- | --- |
| Java heap | How much heap space is used, committed, and able to expand? | Tied to Java objects and garbage collection |
| JVM process | How much physical memory does the process occupy? | Includes many components outside the heap |
| Container or host | Which memory items is the limit mechanism counting? | Must check the exact metric definition and limit scope |

Heap used, committed, and maximum are not three separate buckets to add together. Used is the active portion in the heap; committed is the capacity the JVM has reserved for the heap; maximum is the reported heap limit. Likewise, do not add process RSS to heap used to compute "total memory," because they overlap.

Beyond the heap, consider direct buffers, metaspace, code cache, thread stacks, and native memory. This is an investigation checklist, not an accounting formula you can apply by summing every visible metric. Some measurements differ in calculation method, sampling timing, or scope.

In containers, check carefully whether a metric reports usage, working set, RSS, or another quantity. Sidecar memory must also be scoped properly: an application container's limit and an overall Pod view answer two different questions.

Example: heap used sits around 350 MiB while container memory nears a 1 GiB limit. Raising heap is not a logical conclusion. Check off-heap usage and how container memory is accounted first. Conversely, high heap used that drops cleanly after GC—with steady latency and plenty of headroom—can be normal workload behavior.

## 3. Locking down the identity of each run

Every investigation starts with a context card. Do not record just the service name:

| Field | Illustrative value | Purpose |
| --- | --- | --- |
| Environment | `lab` | Avoid mixing with staging or production |
| Service | `orders-api` | Link application signals |
| Application version | `gc-lab-a` | Compare before and after changes |
| Specific JVM | `runtime_id` and matching instance/pod | Separate restarts |
| Runtime | JDK distribution, full version, GC collector | Explain measurement differences |
| Collection | Agent, Java tracer/SDK, profiler enabled or not | Determine signal availability |
| Resources | Heap flags, CPU quota, memory limit | Interpret usage against actual limits |
| Workload | Request rate, concurrency, payload, dataset | Enable meaningful comparison |
| Time | UTC, start/end timestamps, restart timestamps | Align events on the same clock |

Here `version` is the application version declared by the deploying team. Record Agent, tracer, and JDK versions separately; one service `version` value does not replace those three details.

For Java runtime metrics, Datadog supports the `runtime_id` tag to tie metrics to each application run. When cross-referencing in the UI, ensure `env` matches exactly across signals. [Datadog Runtime Metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/).

Build a mapping table: `runtime_id` → container/pod → version → lifetime. After a restart, start a new row. Never connect two heap curves from two separate runs into one continuous line and conclude "heap dropped on its own."

If two replicas exist, keep them separate in initial charts. Averaging one healthy JVM and one steadily growing JVM can hide the exact process you need to investigate.

## 4. Verifying the runtime metrics and profiling pipeline

For a Java application with the Datadog SDK attached, an illustrative configuration for sending runtime metrics via DogStatsD is below. This is application configuration, not a deployment command set:

```text
DD_ENV=lab
DD_SERVICE=orders-api
DD_VERSION=gc-lab-a
DD_RUNTIME_METRICS_ENABLED=true
DD_RUNTIME_METRICS_RUNTIME_ID_ENABLED=true
DD_AGENT_HOST=<Agent-address-reachable-by-app>
DD_DOGSTATSD_PORT=8125
DD_PROFILING_ENABLED=true
```

Replace the placeholder with an address matching your topology. With DogStatsD, the Agent receives metrics over UDP 8125 by default; container networking must allow that path. Traces arriving at the Agent do not prove runtime metrics arrive too. [Datadog Runtime Metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/).

The profiler is bundled in the Datadog Java SDK and enabled via profiling configuration. Check the JDK, OS, and SDK compatibility matrix before choosing profile types; support differs between Linux and Windows. [Enabling the Java Continuous Profiler](https://docs.datadoghq.com/profiler/enabling/java/).

Verify using data that has arrived in Datadog:

- Heap metrics exist for the right `env:lab`, `service:orders-api`, and live runtime.
- A fresh trace exists from a test request with the right application version.
- Application logs contain event timestamps and instance identifiers.
- Profiles exist within the test window for the right service and version.
- Process/container metrics exist if comparing heap against infrastructure limits.

If profiles are missing, note which profile type is absent and check compatibility/configuration. Do not assume an empty profile means the application allocates no memory. If runtime metrics are missing while traces arrive, separately inspect the exporter, Agent address, protocol, tags, and networking.

Only begin the load scenario once heap data, request activity, and JVM identity are confirmed. Steps requiring Live Heap can be marked unexecuted if the platform does not support them.

## 5. Building a metric inventory and per-JVM dashboard

Start with a small table verified against metadata in your account:

| Reference Java metric | What to read |
| --- | --- |
| `jvm.heap_memory` | Heap used, in bytes |
| `jvm.heap_memory_committed` | Heap committed, in bytes |
| `jvm.heap_memory_max` | Heap maximum, in bytes |

These names and units belong to Datadog's Java runtime metrics. Check which GC metrics actually exist in your environment; names containing `count` or `time` are not enough on their own to determine how to transform the data. [Datadog Runtime Metrics](https://docs.datadoghq.com/tracing/metrics/runtime_metrics/).

Two starter queries to check per-runtime heap:

```text
max:jvm.heap_memory{env:lab,service:orders-api} by {runtime_id}
max:jvm.heap_memory_max{env:lab,service:orders-api} by {runtime_id}
```

Keep units in bytes or convert consistently to MiB for display. When computing a `used/max` ratio, pair two values from the same JVM at the same timestamp. Never divide the sum of `used` across multiple replicas by the `max` of a single replica.

The lab dashboard has six groups:

1. Request rate, errors, and latency by service/version.
2. Heap used, committed, and max by `runtime_id`.
3. GC activity alongside pause or GC time metrics whose source is verified.
4. Process/container memory, limits, and restart counts.
5. Allocations/profiles during selected windows.
6. Timeline of deployments, workload shifts, and representative errors.

For GC widgets, note next to each widget: collector, metric type, unit, rollup method, and statistical meaning. Cumulative counters can reset on restarts; pre-computed rates should not have rate applied again. Cumulative collection time, GC time percentage, and individual pause distributions are three distinct measurements.

Without a pause histogram, do not label a total GC time chart as "p99 GC pause." You can use GC events/logs or another verified measurement source to supplement it. Accurate widget labels prevent wrong conclusions right from the input data.

## 6. Capturing a baseline and reading heap shapes

Run a small, steady workload and record the warm-up period. Separate startup from the comparison window: class loading, cache initialization, and JIT compilation make the beginning look very different from steady state.

An illustrative baseline:

```text
Environment: lab
Service / version: orders-api / gc-lab-a
Replicas: 1
Load: 5 requests/second, max concurrency 2
Payload: ~8 KiB, fixed synthetic dataset
Warm-up: 3 minutes
Steady-state observation: 10 minutes
Timestamps: absolute UTC at both start and end
```

This is a starting point for an environment with sufficient headroom; lower load if the test machine is small. Do not increase load just to draw a sharper sawtooth pattern.

Within each observation cycle, record heap before/after identified GC events. The lowest point in a metric bucket is only a sampled minimum, not guaranteed to be the exact moment right after GC. To draw conclusions about post-collection memory, cross-check GC events or a source with collection timestamps.

Three shapes to distinguish:

| Illustrative shape | Initial hypothesis | Supporting evidence needed |
| --- | --- | --- |
| Heap rises then drops, troughs relatively flat | Object lifecycle and collection may be normal | Latency, GC cost, steady workload |
| More peaks/cycles, troughs near prior baseline | Temporary allocation rate increased | Allocation profile and bytes/request |
| Troughs climb across comparable collections | Live retained data is growing | Live Heap, process age, caches/backlogs, retention time |

A bounded cache can cause troughs to climb until reaching steady state. Thus, "troughs rising for 5 minutes" is an observation, not proof of a leak. Check whether it plateaus while holding load and dataset constant.

Plot process/container memory over the same interval. If heap is steady while outer memory grows, pivot the investigation rather than forcing every symptom into a Java heap leak hypothesis.

## 7. Designing three comparable test runs

Prepare three independent test runs. Return to baseline state before each run; note explicitly if you had to restart to reset state. Never silently restart to make a chart look cleaner.

| Run | Single change | What to observe | What must not be inferred |
| --- | --- | --- | --- |
| A: churn | Allocate more temporary objects in a code path | Allocations and impact on GC/latency | High allocation automatically equals a leak |
| B: bounded retention | Retain up to a pre-calculated payload cap | Heap/live data rises and may stabilize | A bounded plateau equals an unbounded leak |
| C: recurring error | Toggle a controlled exception branch across lab versions | Distinguishing regression from old instances | Every post-deploy exception comes from the new build |

Set a memory budget before running. For example, retained payloads in Run B are capped at 8 MiB (excluding object headers and collection overhead). Use this only if the lab environment has sufficient headroom. On smaller hosts, lower entry count or block size.

Practitioner stop conditions can include: latency exceeding twice baseline consecutively, request errors exceeding lab tolerance, memory approaching the agreed limit, or losing a primary telemetry source. When hitting a stop condition, halt the load driver and record the timestamp. The goal is collecting sufficient evidence.

Keep input workload constant across runs: identical concurrency, payload, duration, and data selection. If you change the workload, start a new run. Know whether retries are active; 5 requests/second from a client can trigger more internal executions.

Test branches must only be invoked in the lab environment. Use synthetic data, clear handler names, and a kill switch. This lab does not require exposing a public endpoint that retains memory.

## 8. Illustrative code for churn and bounded retention

The class below illustrates two mechanisms to plug into an existing lab app. It is not a full Spring Boot application. Invoke them sequentially in initial runs so results are easy to explain; use the same block size when comparing.

```java
import java.util.ArrayDeque;
import java.util.Arrays;
import java.util.Deque;

public final class MemoryLab {
    private static final int MAX_BLOCK_BYTES = 32 * 1024;
    private static final int MAX_TRANSIENT_BLOCKS = 32;
    private static final int MAX_RETAINED_BLOCKS = 256;

    private final Deque<byte[]> retained = new ArrayDeque<>();
    private volatile int checksum;

    public int transientWork(int blocks, int blockBytes) {
        checkBlockSize(blockBytes);
        if (blocks < 1 || blocks > MAX_TRANSIENT_BLOCKS) {
            throw new IllegalArgumentException("blocks out of lab range");
        }

        int result = 0;
        for (int i = 0; i < blocks; i++) {
            byte[] payload = new byte[blockBytes];
            Arrays.fill(payload, (byte) i);
            result += Arrays.hashCode(payload);
        }
        checksum = result;
        return checksum;
    }

    public synchronized int retainOne(int blockBytes) {
        checkBlockSize(blockBytes);
        if (retained.size() >= MAX_RETAINED_BLOCKS) {
            retained.removeFirst();
        }
        byte[] payload = new byte[blockBytes];
        Arrays.fill(payload, (byte) 7);
        retained.addLast(payload);
        return retained.size();
    }

    public synchronized void releaseRetained() {
        retained.clear();
    }

    private static void checkBlockSize(int blockBytes) {
        if (blockBytes < 1 || blockBytes > MAX_BLOCK_BYTES) {
            throw new IllegalArgumentException("blockBytes out of lab range");
        }
    }
}
```

At maximum settings, `transientWork` allocates 1 MiB of payload per call. References inside the method are not placed into a long-lived collection. However, the method also uses CPU to fill arrays and compute hashes; when latency rises, separate computation cost from GC cost.

`retainOne` retains at most 256 blocks. With 32 KiB blocks, retained payload caps at 8 MiB plus overhead. Once full, each addition evicts the oldest entry first; this models bounded retention. Documenting this mechanism lets you verify expected behavior against design rather than calling every upward slope a "leak".

A practice sequence:

1. Record baseline and successful call count.
2. Run A: call `transientWork` with fixed parameters for a short agreed window; then stop and observe.
3. Reset test state. Run B: call `retainOne` until the cap is reached; continue for a short observation window.
4. Call `releaseRetained` once in the lab and record the timestamp.
5. Observe subsequent natural GCs; do not treat clearing the collection as the exact moment memory is definitely reclaimed.

Programmed allocation bytes are not guaranteed to appear at the exact same magnitude in every profile. Compiler optimizations, sampling, and background app work affect what is observed. If the signal is small relative to available resolution, note that limit or choose an appropriate profile rather than raising budgets until causing dangerous pressure.

## 9. Using the right profile type to pick candidate code paths

In Java profiling, Allocations / Allocated Memory includes objects allocated and later collected; Live Heap targets objects or memory not yet reclaimed. A Java CPU profile does not cover all internal JVM activity. Therefore, do not treat a CPU flame graph as a measurement of total GC cost. [Datadog Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Open two equal-length windows: baseline and test run. Keep service, version, and instance group identical before comparing. If the UI lets you filter to a specific runtime, confirm it matches the dashboard JVM; if it only filters to a broader group, state the profile's scope clearly.

For Run A, look for `transientWork` or methods called from it in the allocation profile. Ask:

- Did allocation share and volume rise with call count?
- Does it still rise when normalized per request or per unit of work?
- Is the high-allocation path the one causing latency, or merely concurrent work?
- After stopping the trigger, do observed allocations and costs return near baseline?

For Run B, inspect evidence of data retained over time. Profiles help pinpoint candidate classes and allocation stacks; inspect reference-holding structures in code to explain why data stays alive. An allocation stack shows where an object was created, not necessarily what keeps it referenced.

If Live Heap is unavailable on your platform/JDK, explicitly note this step was not executed. You can combine heap trends, inspection of retaining structures, and appropriate JVM diagnostic tools. Never slap a "Live Heap" label onto an allocation chart.

The expected lab outcome is finding candidate code paths, not accounting for every retained byte from one profile alone. With bounded retention, observing the plateau and post-clear response tests hypotheses about object lifetimes.

## 10. Linking GC to latency with timelines and counter-evidence

Build a timeline before writing a causal conclusion. Use absolute timestamps and distinguish event time from Datadog ingestion time.

Simulated example:

| UTC timestamp | Observation | Scope | Interpretation still requiring verification |
| --- | --- | --- | --- |
| 09:10:00 | Run A starts | runtime R1 | Known trigger |
| 09:10:20 | Allocations rise | profile of R1 or group containing R1 | Confirm exact code path |
| 09:10:25 | GC activity rises | R1 | Confirm metric type and collector |
| 09:10:30 | Request p95 rises | lab version A | Find requests on R1 |
| 09:10:35 | Timeouts begin | one endpoint | Check dependencies and deadlines |
| 09:11:00 | Trigger stopped | R1 | Observe recovery behavior |

This sequence fits the hypothesis `allocation → GC pressure → latency`, yet does not prove causality by itself. CPU spent generating payloads could slow requests even if GC is minor. A slow dependency can also keep many requests in-flight, increasing live data in the heap.

Pick a few slow traces from that exact window. Inspect critical path, application time, dependencies, and locks/I/O if signals exist. A long span can hide many kinds of waits; it does not automatically detail all JVM stop-the-world pauses.

Ask disconfirming questions:

- Did replicas not receiving the test branch also slow down?
- When stopping test allocations, did latency drop while request rate stayed constant?
- If heap grew while GC stayed flat, what is the workload retaining?
- If GC rose *after* a dependency slowed down, does the initial hypothesis flip?
- Did CPU quota throttling starve the process of run time and stretch processing?

Watch out for amplification loops: `timeout → retry → more concurrent work → more allocation/retention → more latency`. Confirming such a loop requires both attempt counts and execution counts, not just external ingress request totals.

Phrase conclusions like: "Signals X, Y, Z are consistent with hypothesis H; K is not ruled out due to missing evidence M." Without sufficiently detailed GC events, do not attribute the entire latency increase to GC pauses.

## 11. Distinguishing OutOfMemoryError, OOM kills, and restarts

You do not need to force process-ending crashes in the lab. Practice classification using existing events or the reference table below:

| Observation | Initial valid conclusion | Next checks |
| --- | --- | --- |
| Log shows `java.lang.OutOfMemoryError` | JVM reported a resource allocation failure | Specific error subtype (heap/native/direct/thread), timestamp, process |
| Container status shows `OOMKilled` | Platform evidence of OOM termination | Applied limits, container/node scope, metrics prior to death |
| Exit code 137 | Process terminated via a path potentially involving `SIGKILL` in compatible environments | Termination reason and platform events; the exit code alone does not prove OOM |
| Restart count increments | One run was replaced | Liveness failure, deployment, crash, OOM, or manual action |
| Sharp heap drop with a new `runtime_id` | You are looking at a brand-new run | Do not treat it as the old process recovering on its own |

In Kubernetes, exceeding memory limits can result in container state `OOMKilled` and a new run per restart policy. Read termination state and events alongside heap charts rather than guessing from the chart alone. [Kubernetes: Assign Memory Resources](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/).

When killed externally, an app may not flush a final Java exception log or final profile. Preserve any near-death telemetry gap in the investigation record.

For an `OutOfMemoryError`, record the full error type and sanitized message. `Java heap space`, `Direct buffer memory`, and `unable to create native thread` lead down different investigation paths. Never lump them all under "heap full."

If restarting to mitigate impact, save existing links and identifiers first. Afterward, keep the pre-incident window to continue investigating. A temporarily recovered service only confirms state was reset—not that the root cause is fixed.

## 12. Investigating recurring errors across versions and runs

Build Run C with a bounded fault branch in the lab: for a fixed synthetic request code, `gc-lab-a` throws a known exception; `gc-lab-b` fixes that condition. Send only a small batch with a recorded count. Do not run an infinite loop throwing exceptions.

Once version B is live, classify observations using these scenarios:

| Scenario | Distinguishing evidence | Valid conclusion |
| --- | --- | --- |
| New exception belongs to still-living runtime A | Version and instance point to A | Rollout incomplete or traffic still hitting old cohort |
| Late-arriving log with event timestamp before B | Event timestamp differs from ingestion time | Does not prove the error recurred after the fix |
| B reprocesses an old message and fails | New processing timestamp, old business data | Inspect the fix and replay mechanism |
| B hits an exception with the same name but different stack/condition | Different code path or input | May be a distinct bug |
| B hits the exact fixed condition again | Runtime, version, input, and stack match | Candidate regression needing verification |

If using Datadog Error Tracking, a `RESOLVED` issue can reopen when an error occurs in a new version via regression detection; missing `version` data also affects this behavior. Check the Activity Timeline and known error versions. A `Regression` label is a signal to investigate alongside deployment history. [Datadog Regression Detection](https://docs.datadoghq.com/error_tracking/regression_detection/).

Even without Error Tracking, you can build this reconciliation table using logs and APM. Use exception type, stack, `service`, `version`, instance, timestamp, and controlled inputs. Trace ID lets you open a specific execution when the trace remains queryable.

Do not put user ID, request ID, or full exception messages into metric tags to count every variant. Keep high-cardinality identifiers in events and choose bounded aggregate dimensions such as `service`, `environment`, and managed `version`.

Run C's output must specify reproduction conditions and affected version cohorts. "The service still has errors" does not tell whether build B is broken or old instances are still serving traffic.

## 13. Supplementing with JVM diagnostics when data is insufficient

Prioritize already-collected signals before opening additional diagnostic tools. If you need to query the JVM directly in the lab, select the exact PID of the run under investigation, the right namespace/container, and an appropriate account.

Syntax examples; replace `<PID>` with a verified PID before running:

```text
jcmd <PID> help
jcmd <PID> VM.version
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
jcmd <PID> JFR.check
```

`jcmd` requires host context and user permissions matching the JVM. Use `help` to check supported commands. Do not use PID `0` in this lab because it can target all JVMs. `GC.heap_info` carries Medium impact per JDK 21 documentation; heap dumps and class histograms can carry higher impact. [Oracle JDK 21: jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html).

Record every diagnostic command in the timeline. A measurement taken after changing workload or restarting does not represent the state at failure time.

When reading GC logs or existing JFR recordings, note the collector, JVM uptime, and conversion to absolute wall-clock time. Avoid pairing an old JVM's uptime-based log with a new JVM's metrics just because pod names look similar.

A heap dump is a separate step when deep reference analysis is needed. Before capturing one, verify storage space, access scope, and safeguards against worsening service health. Dumps can contain application data. The core lab does not need a heap dump to prove the sample class uses a bounded deque.

Never call `System.gc()` or force GC as a routine step to "clean up" numbers. It alters experimental conditions, and specific behavior depends on the runtime. If a separate experiment intentionally triggers GC, document its assumptions and impact and do not mix those results with natural GC baselines.

This step's output is targeted evidence for a specific question: actual heap stats for which PID, which effective flags, or which collection timestamps align with observed shifts. Do not take every kind of dump just because the tool exists.

## 14. Choosing a change based on evidenced mechanisms

After the test runs, fill a hypothesis table and pick one primary change for the next verification round:

| Hypothesis | Supporting evidence | Candidate change | Expected post-fix signal |
| --- | --- | --- | --- |
| Too many temporary objects per request | Allocation rate increases under same workload | Reduce unnecessary conversions/intermediates; process in appropriate chunks | Lower allocations per unit of work |
| Cache or collection retains data too long | Live data grows; retaining structure matches code | Cap capacity/TTL and verify eviction | Levels off at a plateau within budget |
| Backlog retains too much pending work | Queue/in-flight rises before heap | Backpressure, concurrency limits, fix slow dependency | Bounded queue and recovery |
| Off-heap memory grows | Heap steady, outer layer grows with supporting signals | Investigate buffers, threads, or native libraries | Target memory component stops abnormal growth |
| New build still contains known bug | Reproduces on matching version and input | Fix specific condition; add needed observability | Old failing input succeeds on fix build |
| Rollout still has old instances | Errors come only from old version | Complete rollout/routing per team process | No unintended traffic reaching old cohort |

Raising `-Xmx` can alter headroom, but it does not eliminate object retention references. Under fixed container limits, raising heap also reduces space left for non-heap JVM components. Adjust memory sizing only after understanding usage and the whole-process budget.

Similarly, changing GC collectors or tuning flags is a separate experiment. Record JDK, flags, CPU quota, workload, and goals before comparing. Never change cache behavior, raise heap, and swap GC collectors simultaneously and credit one setting for the whole result.

For recurring errors, lowering log level is not evidence the bug is fixed. Capping retries can dampen amplification loops, yet the cause of the initial failure still needs fixing. Distinguish impact mitigation from root-cause fixes.

Every change needs a rollback condition and a way to detect failure to meet goals. In the lab, reverting test branches and workload settings is part of experiment design.

## 15. Designing contextual alerts and checking no-data behavior

Dashboards support exploration; monitors need a clear operational question. Do not start with "alert when heap is high" if you do not know which heap conditions cause impact.

An illustrative design set:

| Signal | Intent | Conditions to consider |
| --- | --- | --- |
| Sustained heap near ceiling | Detect shrinking headroom | Per JVM; exclude startup phase when appropriate |
| GC activity and latency degrading together | Detect impactful GC cost | Understand each signal's exact unit and window |
| Container memory near limit | Detect limit-layer risk | Limits and usage in the same scope, not heap alone |
| Restart or OOM event | Detect interrupted runs | Include termination reason and version |
| Fixed exception reappears | Flag suspect cohort for triage | Version, error type, and issue history |
| Runtime metrics missing | Detect loss of visibility | Distinguish stopped JVM from broken collection path |

Experimental thresholds are derived from the lab baseline and budget. Document the rationale and required breach duration. A brief spike during a GC cycle differs from a sustained plateau accompanied by bad latency.

You do not necessarily alert per `runtime_id`. In dashboards, that dimension separates JVMs cleanly; in monitors, consider group churn and short instance lifetimes. Group alerts around entities operators can act on, while keeping links to drill down to specific JVMs.

Test three states: breaching, recovered, and missing data. No data does not equal `0`; a dead process can cause the heap line to vanish at the exact moment visibility matters most.

Sample notification payload:

```text
Service: orders-api
Environment: lab
Cohort / version: <verified-value>
UTC window: <start> to <end>
Observed impact: <latency/errors/headroom>
First step: open dashboard, split by runtime, and check restarts/OOM
Evidence: <links-to-widget-trace-log-profile>
Lab trigger still active: <yes/no/unknown>
Owner and stop condition: <test-session-details>
```

After the lab, disable or adjust test monitors so removed workloads do not keep paging. Keep the design notes and captured evidence.

## 16. Verifying the fix under equivalent conditions

Give the fix build a distinct version tag, such as `gc-lab-b`. Confirm the `version` tag on fresh data before interpreting differences. Writing "version B" in documentation does not prove the live process is running B.

Repeat the workload with identical inputs and resource settings. If you must change replica count, concurrency, runtime, or limits, explicitly document those changes and the limits of the comparison.

Fill the verification table with actual measured results:

| Criterion | Before fix | After fix | Conditions for fair comparison |
| --- | --- | --- | --- |
| Successfully processed load | Request count and duration | Request count and duration | Do not look only at offered load |
| Allocations | Profile/matching window | Profile/matching window | Same metric and sampling mode |
| Post-GC observed memory | Values and trend | Values and trend | Same process age/workload phase |
| GC cost/pauses | Source and statistics | Source and statistics | Same collector, or note differences |
| Latency and error rate | Window, cohort, sample count | Window, cohort, sample count | Same endpoint and inputs |
| Process/container headroom | Usage and limit | Usage and limit | Same accounting scope |
| Target exception | Reproducing input | Result on identical input | Verified version and instance |
| Restarts | Timestamp and reason | Timestamp and reason | Do not mask resets on charts |

If a profile lets you estimate allocations in a window, you can normalize against work units completed in the same window. Label it as normalized from sampled data subject to sampling and background noise—never present it as an unconditional exact bytes/request figure.

Pick an observation duration long enough to cross whatever trigger previously caused trouble. If errors previously surfaced only after a cache filled or messages retried, a handful of clean requests after deploy have not tested that mechanism. State "not reproduced in window X under workload Y" whenever that is all the evidence supports.

For bounded retention, check whether the steady plateau stays within budget and latency remains acceptable. A plateau does not automatically mean good design if it sits dangerously close to limits or retains data longer than business needs justify.

For regressions, verify the target failing input actually hit build B. Seeing zero exceptions while no matching requests/messages hit the window is weak evidence.

## 17. Writing a reproducible investigation report

A good report lets someone else open the exact data and see where conclusions remain conditional. You do not need screenshots of every single widget.

Report template:

```text
Problem:
orders-api latency rose during the allocation test run in the lab environment.

Scope:
Version, runtime_id, instance, JDK/collector, Agent/SDK.
UTC timestamps; JVM age; heap flags; CPU and memory limits.

Workload:
Request rate, concurrency, inputs, successful count,
whether retries were enabled; warm-up and measurement durations.

Observations:
Timestamps of shifts in allocations, heap, GC, latency, and exceptions.
Data links; scope, units, and aggregations of each chart.
Any restarts or telemetry gaps.

Hypotheses:
Suspected mechanism and supporting evidence.
Disconfirming evidence or unmeasured items.

Change:
One primary change; fix version; deployment timestamp.
Rollback condition.

Verification:
Repeated workload results; previously failing inputs; observation duration.
Criteria met, unmet, or untested.

Conclusion:
Confidence level; remaining limits; next actions.
```

Example conclusion scoped properly to the lab:

> In Run B, the collection retained up to 256 payloads per design. Heap rose during fill and then stabilized at a plateau; after clearing, memory dropped over subsequent collections. This evidence matches bounded retention in the test branch. There is no evidence of an unbounded leak from that branch.

Example for recurring errors:

> Post-deploy events were separated by event time, version, and runtime. The target exception cluster still originated from build A serving a portion of traffic. For the controlled input batch hitting build B, the error was not observed during the test window. Routing/rollout completion and continued monitoring on representative workloads are needed before declaring the incident closed.

If actual data diverges from examples, record the difference accurately. An "insufficient evidence" finding paired with the next measurement step is worth more than declaring a memory leak from a single heap peak.

Keep links anchored to absolute time windows. Because telemetry has retention limits, preserve essential figures and context so future readers know what the reasoning relied on.

## 18. Wrapping up the lab and self-checking your reasoning

Stop test workloads, disable allocation/retention/exception branches, and clear lab collections. Confirm traffic returns to normal, test monitors no longer fire unintended alerts, and no background drivers remain active.

If you changed flags or collection settings for the lab, record the final configuration and whether to keep or revert it per environment policy. Profiles, GC logs, and dumps, if captured, must be retained or deleted within scope and retention limits; keep the conclusion document and authorized links.

Before handing off results, answer:

1. Are you calling something "memory pressure" based on headroom, GC cost, latency, or platform events?
2. Was the heap trough taken from bucket sampling or truly tied to a GC event?
3. What evidence shows high allocation while live data stayed flat?
4. How does container memory rising while heap stays flat redirect your investigation?
5. Does your chosen profile measure allocations, live data, or execution time?
6. Did a restart break or change the scope of your evidence chain?
7. Did a post-deploy exception belong to the new version, an old instance, or a late-arriving event?
8. Did the fix build actually receive the exact input that previously failed?
9. Did the observation window cover the conditions under which the issue previously recurred?
10. Can you name one piece of evidence that would force your current hypothesis to be reconsidered?

A complete investigation connects user symptoms to individual JVMs, memory behavior to candidate code paths, and fixes to measured verification under explicit conditions. Memory dropping after a restart or an issue flipping status is only a single timestamp along that chain.

Good evidence states clearly what was observed, what remains a hypothesis, and which conditions could overturn the conclusion.
