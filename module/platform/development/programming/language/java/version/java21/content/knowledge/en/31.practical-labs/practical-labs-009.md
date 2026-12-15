# Comparing G1 and Generational ZGC Under Representative Load

This lab compares Garbage-First (G1) and Generational ZGC on the same Java 21 application under a representative workload. The goal is to determine which collector better meets practical requirements for latency, throughput, CPU, and memory footprint—without assuming one collector is always faster than the other.

G1 targets a balance between throughput and relatively short, predictable pauses. Generational ZGC prioritizes low latency by performing most collection work concurrently with the application while leveraging object lifetime differences across Young and Old Generations. Because ZGC runs concurrently, you must observe both CPU usage and heap headroom, not just pause times.

## 1. Expected Outcomes

After this lab, you will be able to:

- Run the same artifact sequentially with G1 and Generational ZGC.
- Generate constant-rate load with identical data and duration.
- Collect GC logs, JFR recordings, latency, throughput, CPU, and memory metrics.
- Distinguish stop-the-world pauses from concurrent GC work.
- Identify when G1 is a better fit, when Generational ZGC is worth choosing, and when GC is not the primary bottleneck.
- Document results clearly enough for others to reproduce the measurements.

## 2. Test Environment and Conditions

Prepare the following:

| Component | Requirement |
|---|---|
| Runtime | Same JDK 21 distribution and update release for both runs |
| Application | Same artifact, business configuration, and dependencies |
| Heap | Same `-Xms` and `-Xmx` values |
| CPU/memory | Same machine or identical CPU quota, memory limit, and OS |
| Load generator | k6 or equivalent tool, preferably running on a separate machine |
| Observability | Unified GC logging, JFR/JDK Mission Control, and OS/container metrics |
| Data | Same dataset, cache warm-up, request mix, and dependency state |

G1 is the default collector on server-class HotSpot JVMs, yet this lab specifies `-XX:+UseG1GC` explicitly so the configuration is documented. On Java 21, Generational ZGC must be enabled using both `-XX:+UseZGC` and `-XX:+ZGenerational`.

Do not compare G1 on JDK 21 against ZGC on another JDK in the same run. Doing so mixes JIT, library, runtime, and collector differences. If you want to evaluate a JDK upgrade, run a separate test matrix.

### ZGC Flag Differences Across Versions

| Runtime | How to Enable ZGC |
|---|---|
| Java 21 | `-XX:+UseZGC -XX:+ZGenerational` |
| JDK 23 | Generational mode becomes the default when selecting ZGC |
| JDK 24 and later | Only Generational ZGC remains; use `-XX:+UseZGC` and omit `-XX:+ZGenerational` as the option was removed |

The main lab below uses the exact Java 21 flags. If your deployment target is a newer current JDK, repeat measurements on that target runtime using the version-appropriate flags.

## 3. Selecting a Representative Workload

Prefer real application endpoints or business flows with data and dependencies close to production. Select a workload that captures:

- Normal and peak request rates.
- Read/write request mix, payload sizes, and data distribution.
- Realistic allocation rates, including temporary objects, buffers, and intermediate collections.
- Realistic live set, including caches, sessions, queues, or long-lived state.
- Database, HTTP, or messaging calls if they lie on the request path.

Do not use an endpoint returning a constant string or a tight loop allocating small objects to decide which collector fits production. If no real workload exists yet, build a test endpoint simulating the same payload distribution, short-lived/long-lived object ratio, and dependency call durations; explicitly note that it is a synthetic workload.

Define target load levels upfront from operational data. You can test three levels: normal load, peak load, and stress load. The `300` requests/second example in the commands below is illustrative only; replace it with a load suited to your application and test environment capacity.

## 4. Keeping the Comparison Fair

In the baseline pass, change only the collector choice. Keep everything else identical:

1. Same JDK vendor, JDK patch version, and artifact.
2. Same `-Xms`, `-Xmx`, CPU quota, memory limit, and container configuration.
3. Same data, cache state, dependencies, TLS, connection pools, and application configuration.
4. Same script, request rate, duration, timeouts, and iteration count.
5. Same logging level and profiling tools.

The example uses `-Xms2g -Xmx4g` for both collectors. Replace with values appropriate for your actual live set and memory limits. Leave off-heap room for metaspace, code cache, thread stacks, direct buffers, and native memory.

Do not add `-XX:MaxGCPauseMillis`, `-Xmn`, `-XX:NewRatio`, or G1-specific tuning flags in the baseline run. Those flags alter collector behavior and make the initial comparison unfair. Once you have a baseline, you can run separate tuning passes for each collector according to your SLO targets.

If production uses `-Xms` smaller than `-Xmx`, keep that same pair of values in both runs. Do not set `-Xms = -Xmx` just to make numbers look cleaner; fixing the entire heap changes commit/uncommit behavior and ZGC's memory footprint.

## 5. Launching the Application with G1

Start a fresh process for the G1 run:

~~~shell
java -XX:+UseG1GC -Xms2g -Xmx4g '-Xlog:gc*,safepoint:file=gc-g1.log:time,uptime,level,tags:filecount=5,filesize=20M' -jar application.jar
~~~

Explanation:

- `-XX:+UseG1GC` explicitly selects G1.
- `-Xms2g -Xmx4g` sets initial and maximum heap; replace with your test environment's values.
- `-Xlog:gc*,safepoint` records GC and safepoint events via Unified Logging.
- `filecount` and `filesize` rotate log files to prevent unbounded log growth.

Verify the process uses the intended JDK and flags:

~~~shell
java --version
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.flags
~~~

Record the PID, command line, CPU quota, memory limit, and startup time. Wait for the application to become ready and warm up following the same procedure before measuring.

## 6. Launching the Application with Generational ZGC

Completely stop the G1 process, keep the artifact and configuration unchanged, and launch a new process:

~~~shell
java -XX:+UseZGC -XX:+ZGenerational -Xms2g -Xmx4g '-Xlog:gc*,safepoint:file=gc-zgc.log:time,uptime,level,tags:filecount=5,filesize=20M' -jar application.jar
~~~

Recheck `java --version`, `VM.version`, and `VM.flags`. Confirm from the logs that the JVM is using ZGC in generational mode. If the runtime does not recognize a flag, stop the test and verify the JDK build; do not drop the flag and still label the results as Generational ZGC.

With ZGC, the heap must have enough space for the live set plus headroom for allocations while the collector runs concurrently. If the workload approaches `-Xmx`, record any allocation stalls or signs of insufficient headroom. Do not give ZGC a larger heap during the baseline run; perform a separate capacity tuning pass after comparing under identical resource limits.

## 7. Preparing Constant-Rate Load with k6

Use `constant-arrival-rate` to keep iteration start rate independent of application response time. This is an open-model workload, better suited than a fixed virtual-user model when comparing at the same request arrival rate.

Create `gc-load.js`:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

const baseUrl = __ENV.BASE_URL;
if (!baseUrl) {
  throw new Error('BASE_URL is required');
}

export const options = {
  discardResponseBodies: true,
  scenarios: {
    representative: {
      executor: 'constant-arrival-rate',
      rate: Number(__ENV.RATE || 300),
      timeUnit: '1s',
      duration: __ENV.DURATION || '10m',
      preAllocatedVUs: Number(__ENV.PREALLOCATED_VUS || 100),
      maxVUs: Number(__ENV.MAX_VUS || 500),
    },
  },
};

export default function () {
  const response = http.get(baseUrl + '/api/representative', {
    timeout: '5s',
  });

  check(response, {
    'response is successful': (r) => r.status >= 200 && r.status < 300,
  });
}
~~~

Replace `/api/representative` with your real endpoint. If the application serves multiple request types, build the same request mix in the script and use the same dataset for both collectors. Do not add a `sleep` at the end of an iteration, because the arrival-rate executor already paces start rates.

Run the script against G1:

~~~shell
k6 run -e BASE_URL=http://127.0.0.1:8080 -e RATE=300 -e DURATION=10m -e PREALLOCATED_VUS=100 -e MAX_VUS=500 --summary-export=g1-summary.json gc-load.js
~~~

After restarting the application with Generational ZGC, run the exact same script and save the output separately:

~~~shell
k6 run -e BASE_URL=http://127.0.0.1:8080 -e RATE=300 -e DURATION=10m -e PREALLOCATED_VUS=100 -e MAX_VUS=500 --summary-export=zgc-summary.json gc-load.js
~~~

Replace the example numbers with representative load values. The load generator should run on a separate machine or have dedicated CPU so it does not compete with the JVM under test.

Watch `dropped_iterations`. If this metric rises, k6 could not start enough iterations at the target rate; this may be due to insufficient VUs on the load generator or slow application responses. Check allocated VUs, load-generator CPU, and server latency before drawing conclusions. When testing capacity limits, dropped iterations are also a saturation signal worth recording.

## 8. Procedure for Each Measurement Run

Follow the exact same sequence for each collector:

1. Start a new JVM and verify the collector and flags.
2. Wait for health checks to pass and dependencies to be ready.
3. Warm up with the identical workload for a fixed period, e.g., 5–10 minutes.
4. Wait for metrics to stabilize; exclude startup and JIT warm-up from the main measurement window.
5. Run k6 with the chosen arrival rate and duration.
6. Record GC logs, request latency, throughput, CPU, RSS/container memory, and heap metrics over the same window.
7. Save summaries, logs, JFR files, and environment details in separate directories per collector.
8. Shut down the application cleanly before starting the next run.

Execute at least three runs per collector. Alternate the run order—for example, G1 → ZGC → ZGC → G1—to reduce bias from thermal throttling, OS caches, background load, and run order. Compare medians across runs and record variance; never base a conclusion on a single favorable run.

If the application has a long cache warm-up, use a warm-up long enough for caches to reach equivalent states. If the system has unstable downstreams, document dependency state or run in an isolated test environment.

## 9. Collecting JFR to Inspect Allocations and GC Phases

GC logs suffice for viewing collections and pauses. When you need deeper insight into allocation sites, threads, or detailed phases, capture a JFR recording during the same measurement window. After warm-up, find the PID:

~~~shell
jcmd -l
~~~

Start a recording for the G1 run:

~~~shell
jcmd <pid> JFR.start name=gc-compare settings=profile duration=10m filename=g1.jfr
~~~

For the Generational ZGC run, use a separate filename:

~~~shell
jcmd <pid> JFR.start name=gc-compare settings=profile duration=10m filename=zgc.jfr
~~~

Use the same recording settings and duration for both runs. The `profile` configuration collects more detail than `default`, which can increase overhead; compare two runs only when both use identical settings. If profiling overhead noticeably perturbs latency, run the primary benchmark with GC logs only and perform a separate diagnostic JFR run.

Inspect the recordings:

~~~shell
jcmd <pid> JFR.check
jfr summary g1.jfr
jfr summary zgc.jfr
~~~

Open both files in JDK Mission Control (JMC), select matching measurement intervals, and examine:

- Garbage Collections: collection types, pauses, durations, and phases.
- Memory: allocations by class/thread/stack trace and heap trends.
- Threads: thread states, parks, monitors, and wait times.
- Code: execution samples if CPU hotspots need inspection.

Do not enable Heap Statistics just to get extra charts during latency measurements. That feature can trigger old/full GCs at the start and end of a recording, altering the very behavior being measured. Use it only when heap statistics are genuinely needed and document that impact.

## 10. Metrics to Record

Do not compare only GC counts or pause durations. Build a table for each run:

| Category | Metric | Source |
|---|---|---|
| Latency | p50, p95, p99, p99.9, and max request duration | k6/APM |
| Throughput | Completed requests per second | k6 and server metrics |
| Reliability | Error rate, timeouts, retries, and dropped iterations | k6/application metrics |
| GC pauses | Pause count, p95/max pause, total stop-the-world time | GC log/JMC |
| GC CPU | CPU time and process CPU while collector is active | OS/container metrics, JFR |
| Heap | Peak used/committed, post-GC live set, headroom | GC log/JFR |
| Allocation | Allocation rate and top allocating classes | JFR |
| Process | CPU, RSS, thread count, and container memory | OS/container metrics |
| Startup | Startup time and warm-up duration | Application/CI timing |

Clearly note units and measurement windows. For latency, use identical percentiles and identical windows. For CPU, compare both average and peak usage under the same CPU quota.

## 11. Reading GC Logs Correctly

G1 typically logs pause lines such as `Pause Young`, `Pause Mixed`, and—under severe pressure—`Pause Full`. When you see Full GCs, evacuation failures, or rising pause durations, inspect allocation rate, live set, humongous objects, heap headroom, and whether concurrent marking finishes in time.

Generational ZGC has Young/Old collection cycles and multiple concurrent phases. Very short pauses do not mean GC work is free: concurrent phases still consume CPU and memory bandwidth while application threads execute.

Key comparison points:

- Compare stop-the-world pauses across both collectors using pause duration and tail latency.
- Do not sum the total duration of a concurrent ZGC cycle and label it as pause time.
- Compare GC CPU and process CPU to see the cost of concurrent work.
- Examine heap occupancy alongside live set and allocation rate; high heap used does not necessarily mean a high live set.
- Correlate pause/GC phase timestamps against p99 request latency spikes. A long pause that does not align with latency spikes on critical request paths may not be the main bottleneck.

You can use JFR/JMC to trace from a high-latency interval to the associated events, threads, and stack traces. GC logs and JFR complement each other; do not conclude root cause from a single log line.

## 12. Results Table to Fill After Running

Record medians across at least three runs at the same load:

| Metric | G1 | Generational ZGC | Better Collector per SLO |
|---|---:|---:|---|
| Target request rate | | | Must be identical |
| Completed requests/s | | | |
| p50 latency | | | |
| p95 latency | | | |
| p99 latency | | | |
| Error rate | | | |
| Dropped iterations | | | |
| GC pause p95 | | | |
| GC pause max | | | |
| Total STW pause time | | | |
| Average process CPU | | | |
| Peak RSS/container memory | | | |
| Peak heap used | | | |
| Allocation rate | | | |
| Full GC or allocation stalls | | | |

Never fill in hypothetical numbers. If results fluctuate widely across runs, investigate the test environment and increase run count before deciding.

## 13. Interpreting Results

Common result patterns:

| Observation | Interpretation and Next Step |
|---|---|
| ZGC noticeably reduces p99, throughput meets target, CPU has headroom | ZGC may fit well if latency SLOs outweigh extra resource cost |
| G1 meets p95/p99 targets with lower CPU and memory | G1 may be the more cost-effective choice for this workload |
| ZGC pauses are tiny, but CPU or RSS rises noticeably | Re-evaluate CPU quota, heap headroom, and concurrent work overhead |
| G1 exhibits Full GCs or long pauses | Investigate live set, allocation/promotion rate, humongous objects, and heap sizing |
| Both show high p99 while GC pauses are low | Look for bottlenecks in locks, I/O, database, network, queues, or application CPU |
| ZGC has allocation stalls or heap near `-Xmx` | Heap lacks headroom for allocations during concurrent GC; check live set and capacity |
| Both achieve nearly identical results | Prefer the operationally simpler collector and keep monitoring production metrics |

G1 often achieves good latency without deep tuning. Generational ZGC is worth testing when very low pause times are required or workloads have high allocation rates, provided adequate CPU and heap headroom exist. Actual results depend on workload, hardware, JDK build, and memory configuration.

## 14. Second Pass: Controlled Tuning

After establishing a baseline, if G1 does not yet meet latency targets, you can experiment with the pause-time goal via `-XX:MaxGCPauseMillis`. This is a hint to G1, not a hard real-time guarantee. G1 may adjust young generation sizing and collection frequency to approach the goal; lower pauses can reduce throughput.

For ZGC, start by ensuring `-Xmx` covers the live set plus headroom. You can try `-XX:SoftMaxHeapSize` as a soft target in a separate pass, but never use it as a replacement for `-Xmx` or assume heap usage will always stay below the soft limit.

Change only one factor per tuning pass, save the command line, and repeat the exact same workload. Do not carry tuning flags from one collector to the other if they do not share the same meaning.

## 15. Mistakes That Invalidate Measurements

- Running the load generator on the same host and letting generator CPU contend with the JVM.
- Using fixed-VU/closed-loop load while drawing conclusions as if arrival rate remained constant when the server slowed down.
- Failing to warm up JIT or caches identically.
- Running the two collectors with different heap sizes, CPU quotas, or JDK patches.
- Enabling JFR profiling for one collector and not the other.
- Allowing logging, APM agents, or background jobs to differ across runs.
- Looking only at average latency while ignoring p95/p99 and error rates.
- Comparing ZGC's total concurrent GC cycle duration against G1's STW pause duration.
- Choosing a collector from a single run or a synthetic endpoint unrepresentative of production.

If `dropped_iterations` appears, check both VU allocation and load-generator resources. k6 can drop iterations due to insufficient VUs or because slow system responses tie up all VUs and prevent maintaining the arrival rate. Record this metric alongside latency and CPU to distinguish generator limits from application saturation.

## 16. Lab Completion Checklist

- [ ] Same JDK 21 build, artifact, dependencies, and application configuration.
- [ ] G1 verified via `-XX:+UseG1GC`.
- [ ] Generational ZGC verified via `-XX:+UseZGC -XX:+ZGenerational`.
- [ ] Identical `-Xms`, `-Xmx`, CPU quota, and memory limit maintained.
- [ ] Representative request mix and dataset selected.
- [ ] Same k6 `constant-arrival-rate` script and request rate used.
- [ ] Load generator placed on a separate machine or resource-isolated.
- [ ] Identical warm-up and at least three runs per collector completed.
- [ ] GC logs, JFR files, k6 summaries, and OS/container metrics saved.
- [ ] Compared p95/p99, throughput, error rate, GC pauses, GC CPU, and RSS.
- [ ] Distinguished stop-the-world pauses from concurrent GC work.
- [ ] Documented command lines, runtime versions, environment, and conclusion.
- [ ] Performed tuning only after saving the baseline.

## 17. Empirical Conclusion

Fill in your conclusion after completing the measurements:

- Workload and request rate used: ...
- Latency/throughput SLOs required: ...
- Load level where G1 met SLOs: ...
- Load level where Generational ZGC met SLOs: ...
- Largest differences in p99, CPU, and memory: ...
- Chosen collector and rationale: ...
- Conditions to monitor continuously after rollout: ...

No single collector wins for every application. G1 is generally a sensible starting point thanks to its balance of throughput and pauses. Generational ZGC is worth considering when pause time is a critical constraint and the application has sufficient CPU and heap headroom. Choose the collector based on your SLOs and workload measurements, then validate further via canary deployments or controlled production traffic.

## References

- [Oracle Java SE 21 — G1 Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-garbage-collector1.html)
- [Oracle Java SE 21 — G1 Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-garbage-collector-tuning.html)
- [Oracle Java SE 21 — Z Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector2.html)
- [Oracle JDK 21 Release Notes — Generational ZGC](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html)
- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439)
- [JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
- [JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490)
- [Grafana k6 — Constant Arrival Rate Executor](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/)
- [Grafana k6 — Dropped Iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/)
- [Oracle Java SE 21 — The jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html)
- [Oracle Java SE 21 — The jfr Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jfr.html)
