# Process for Changing One Hypothesis, Re-Measuring, and Rolling Back Configuration

## 1. Why Do We Need a Configuration Change Process?

Heap and garbage collector settings govern how the JVM allocates, reclaims memory, consumes CPU, and handles load. A change such as raising max heap, switching collectors, adjusting pause targets, or altering GC worker counts may improve one workload while degrading another.

For example:

- Enlarging the heap can reduce collection frequency while increasing process memory footprint and exceeding container limits.
- Increasing GC worker counts can shorten a GC phase when CPU is available, while starving application threads of CPU.
- Lowering a pause target can make G1 devote more resources to hitting the pause goal, hurting throughput.
- Starting concurrent cycles earlier gives more time to reclaim, while increasing concurrent CPU work.
- Switching collectors can improve tail latency while increasing footprint or barrier overhead.

Therefore, configuration tuning must follow a disciplined workflow with a hypothesis, baseline, measurements, acceptance criteria, and a rollback path. Never change multiple flags at once and draw conclusions from a single run.

The process in this lesson applies to heap/GC changes across development, testing, canary, and controlled production environments. The goal is answering three questions: which change was made, which metrics prove its effect, and when to roll back.

## 2. Define Goals and SLOs Before Touching Flags

### 2.1. Pick an Observable Problem

Do not start with a flag you want to try. Start with a measured symptom:

- p99 latency spikes during peak hours.
- Throughput drops as allocation rate rises.
- Young GCs occur densely and consume noticeable CPU.
- Concurrent cycles fail to finish before the heap needs more regions.
- Full GCs or evacuation failures appear.
- RSS approaches the memory limit even though post-GC heap used is stable.
- CPU throttling stretches GC cycles.
- Application suffers allocation stalls or `OutOfMemoryError`.

One symptom can have multiple causes. For instance, rising p99 can stem from GC pauses, lock contention, remote dependencies, CPU throttling, or queue buildup. Have evidence connecting GC configuration to the problem.

### 2.2. Write Down SLOs and Resource Limits

Before testing, document targets explicitly:

| Category | Example Metrics |
|---|---|
| Latency | p50, p95, p99, timeout rate |
| Throughput | requests/s, jobs/s, records/s |
| Correctness | error rate, failed tasks, output integrity |
| GC pause | total pause, p95/p99 pause, longest pause |
| GC work | GC CPU time, concurrent cycle duration, worker activity |
| Heap | used/committed/max, after-GC occupancy, old occupancy |
| Allocation | bytes/s, object allocation profile, promotion rate |
| Process memory | RSS, native memory, direct buffers |
| Container | memory current/max, CPU quota, throttling |
| Stability | restarts, OOMs, queue depth, connection saturation |

Set acceptance thresholds for each target. If the goal is reducing p99, define both the meaningful improvement margin and limits that must not be violated, such as error rate, RSS, and throughput.

### 2.3. Distinguish Primary Goal from Guardrails

An experiment needs one primary goal, such as lowering p99 latency. Remaining indicators act as guardrails:

- Lowering p99 while losing 20% throughput may be unacceptable.
- Lowering pauses while pushing RSS past the memory limit is a failure.
- Lowering GC CPU while raising application error rate is a failure.
- Raising throughput while breaching p99 SLA may also be a failure.

Do not pick an outcome based solely on the best-looking single metric.

## 3. Capture a Repeatable Baseline

### 3.1. Record the Environment

A baseline is meaningful only when you know the environment that produced it. Record:

- JDK vendor, version, build, and JVM implementation.
- Actual collector running.
- All JVM flags related to heap, GC, compiler, and container awareness.
- Container image/application version.
- CPU model, allocated CPU count, quota, and affinity.
- Memory limit, max heap, RSS, and native memory.
- OS/kernel and cgroup version.
- Traffic mix, input sizes, concurrency, and dependency versions.

The same command line can behave differently across JDKs or CPUs. Do not compare results without knowing whether runtime or resources changed.

### 3.2. Keep the Workload Steady

Use a representative workload with:

- The same dataset or equivalent data distribution.
- The same request mix and payload sizes.
- The same concurrency and ramp-up.
- The same cache/warmup state.
- Sufficient duration to observe multiple GC cycles.
- Consistent dependency latency or controlled test doubles.
- Identical CPU/memory limits.

If production traffic shifts over time, use replay or load tests matching the profile. Avoid comparing off-peak hours against peak hours.

### 3.3. Warm-Up and Measurement Window

JIT compilation, class loading, cache population, and connection initialization make initial phases differ from steady state. Separate warm-up from the measurement window, or explicitly note why warm-up is part of the target.

Measure long enough to cover relevant GC cycles. A 20-second measurement can miss concurrent cycles or full GCs that happen every few minutes. For batch workloads, measure a full batch or an equivalent number of batches.

### 3.4. Repeat and Report Variability

Run multiple independent trials whenever possible. Report median and distribution, not just the single best run. If results fluctuate widely, find the cause before tuning: noisy neighbors, CPU throttling, JIT compilation, GC phases, network jitter, or differing inputs.

## 4. Write a Testable Hypothesis

A good hypothesis has four parts:

1. **Symptom:** what is happening and where is it measured?
2. **Suspected cause:** what mechanism explains the symptom?
3. **Change:** strictly one configuration variable or one parameter group sharing one technical goal.
4. **Prediction:** which metrics must change, and which metrics must not degrade?

Example:

~~~text
Symptom:
  p99 rises when old occupancy is high and G1 mixed collections appear frequently.

Hypothesis:
  Current heap headroom is too small for the live set and allocation bursts,
  forcing the collector to collect densely during peak hours.

Change:
  Increase Xmx by one controlled step, keeping the collector and all other flags unchanged.

Prediction:
  After-GC occupancy stays roughly unchanged.
  Intervals between collections widen.
  GC-driven p99 drops or stabilizes.
  RSS remains below the container memory budget.
  Throughput and error rate do not worsen.
~~~

A hypothesis must be falsifiable. If enlarging the heap leaves GC frequency unchanged, or p99 still rises while pauses remain flat, the root cause may lie elsewhere.

## 5. Change Only One Hypothesis at a Time

### 5.1. Why Not Change Multiple Flags Together?

Suppose you simultaneously raise Xmx, lower the pause target, add GC workers, and switch collectors. If latency improves, you do not know which factor produced the gain. If RSS breaches the limit, it is hard to tell which change caused it.

Changing one variable at a time ties outcomes to causes. Once one variable proves beneficial, test the next hypothesis against the new baseline.

### 5.2. One Change May Require a Paired Parameter

Some goals require changing a coupled pair, such as setting Xms and Xmx together to fix heap size in an experiment. In that case, document this explicitly as a single configuration hypothesis and change no independent groups.

### 5.3. Do Not Turn Tuning into Random Flag Hunting

Do not enable experimental or diagnostic flags just because they appeared in a blog post. Read semantics and version scope before use. Note whether a flag is default or explicit, manageable or startup-only, and whether it requires a restart.

Prefer documented high-level flags. Dive into collector-specific flags only when metrics pinpoint the exact mechanism needing adjustment.

## 6. Identify the Right Type of Configuration Change

### 6.1. Heap Sizing

Common flags:

- `Xms`: initial heap size.
- `Xmx`: maximum heap limit.
- Some collectors expose parameters for reserves/headroom or region sizing.

Raising `Xmx` can add headroom for allocations and live set, yet ensure the process still has enough memory for metaspace, code cache, thread stacks, direct buffers, JNI, and native libraries.

Do not subtract an arbitrary number from the container memory limit and assign the rest to `Xmx`. Measure RSS and native memory under representative load.

### 6.2. G1 Pause Target

G1 provides `MaxGCPauseMillis` to express a pause goal. This is a heuristic target, not a hard real-time guarantee. The JVM can adjust collection set size and collection behavior to try meeting the target.

Setting a lower target does not guarantee every pause is shorter. It can increase GC work or lower throughput. Compare pause distributions alongside application throughput.

### 6.3. Concurrent Cycle Initiation

G1 and some other collectors have mechanisms deciding when to start concurrent work. Adjusting initiation thresholds alters when the collector begins marking or concurrent phases.

Starting earlier can give the collector more time to process live data ahead of allocation pressure, at the expense of higher concurrent CPU work. Starting later can save CPU at low load yet leave insufficient time during bursts.

Do not tune thresholds from a single old-occupancy snapshot. Inspect full cycles, allocation rate, cycle duration, and when the heap needs free space.

### 6.4. GC Workers and CPU Quota

Flags such as `ParallelGCThreads` or `ConcGCThreads` can adjust parallelism in certain collectors/runtimes. Pinning worker counts can help when the JVM misdetects CPUs or a workload has explicit needs, though it can also raise CPU contention.

First confirm the JVM sees the actual CPU quota/processor count. In containers, verify appropriate JDK container awareness. Never use host core count as the cores allocated to a container.

### 6.5. Switching Collectors

Switching collectors is a major change because algorithms, pause profiles, barriers, concurrent CPU, heap layout, and footprint can all differ. Treat it as a standalone hypothesis requiring dedicated benchmarks and explicit canary/rollback plans.

Do not switch collectors at the same time as adding a slew of collector-specific flags. Start from appropriate defaults for the target JDK, then tune only with evidence.

## 7. Measure Properly with GC Logs

### 7.1. Enable Unified GC Logging

For JDK 9 and later, a starting configuration:

~~~bash
-Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags
~~~

This can be passed with JVM flags at startup:

~~~bash
java -Xlog:gc*,gc+heap=debug,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

For JDK 8, standard logging syntax differs:

~~~bash
-XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log
~~~

Verify tags and syntax on the running JDK. Overly verbose logging can generate heavy I/O and skew benchmark results.

### 7.2. Reading Key Indicators

In logs, look for:

- Collection type and trigger cause.
- Pre-/post-GC heap and capacity.
- Pause duration.
- Concurrent cycle start/end and duration.
- Young, mixed, full, or degenerated collections depending on collector.
- Promotion, old occupancy, humongous allocations, or evacuation failures if reported.
- Safepoint time and time spent waiting to reach safepoint.

A short pause line does not prove low total GC cost. Concurrent work can consume CPU outside pauses.

### 7.3. Compare Equivalent Windows

Do not merely count GCs. Compare across identical durations and identical work volumes:

- Total pause per minute or per million requests.
- p95/p99 pause.
- Concurrent cycle duration.
- GC CPU time if measurable.
- Allocation and promotion rates.
- After-GC occupancy.
- Counts of full/degenerated GCs and allocation stalls.

Normalize per request or per byte processed if throughput differs between two runs.

## 8. Combining JFR, MXBeans, and OS/Container Metrics

### 8.1. JFR

JFR helps inspect GC events, GC phases, heap summaries, allocation samples, CPU load, thread activity, and other runtime events depending on JDK/recording settings.

Start a recording:

~~~bash
jcmd <pid> JFR.start name=gc-tuning settings=profile duration=120s filename=gc-tuning.jfr
jfr summary gc-tuning.jfr
~~~

You can print events if present in the recording:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary,jdk.ObjectAllocationSample gc-tuning.jfr
~~~

Allocation samples are sampled, not a complete log of every allocation. Use JFR to pinpoint prominent classes/call paths and correlate GC timing with latency/CPU.

### 8.2. MXBeans

`GarbageCollectorMXBean` provides cumulative collection counts and collection times per bean. `MemoryMXBean` and `MemoryPoolMXBean` provide heap/pool usage snapshots.

Take two snapshots separated by an interval to compute deltas. Pool names and bean groupings depend on collector/JDK. Collection time from MXBeans is not necessarily total CPU time across all concurrent GC workers.

### 8.3. OS and Container Metrics

Monitor in parallel:

- Process RSS and memory mappings.
- Cgroup memory current/max/events.
- CPU usage, quota, and throttling.
- Thread counts.
- Direct buffer/native memory if metrics exist.
- File descriptors/sockets and connection pools.
- Queue depth, request concurrency, and downstream latency.

If heap is stable while RSS climbs, do not keep increasing Xmx. Investigate native memory, direct buffers, thread stacks, metaspace, and memory mappings.

## 9. Analyzing Results: Keep or Reject the Hypothesis?

### 9.1. Comparing Baseline and Candidate

A results table should use identical units and measurement windows:

| Metric | Baseline | Candidate | Decision Criteria |
|---|---:|---:|---|
| Throughput | Measured value | Measured value | Does not drop beyond threshold |
| p99 latency | Measured value | Measured value | Improves primary target |
| Error rate | Measured value | Measured value | Does not increase |
| Total STW pause | Measured value | Measured value | Does not breach guardrail |
| GC CPU share | Measured value | Measured value | Does not consume excessive CPU |
| After-GC heap | Measured value | Measured value | Trend matches hypothesis |
| RSS | Measured value | Measured value | Remains within memory budget |
| CPU throttling | Measured value | Measured value | No abnormal increase |

Do not enter guessed values into the results table. Preserve raw logs and calculations so others can verify.

### 9.2. Results Confirming the Hypothesis

If the change yields the stated predictions, improves beyond the minimum bar, and satisfies all guardrails, you can keep the candidate and run further tests in canary or longer-duration loads.

For instance, raising Xmx widens collection intervals, lowers p99, leaves RSS headroom, and preserves throughput. The outcome supports the insufficient-heap-headroom hypothesis, though it still needs testing under bursts and longer runs.

### 9.3. Results Refuting the Hypothesis

If the change fails to improve the target metric or merely shifts cost elsewhere, reject or revise the hypothesis.

Examples:

- Raised Xmx yet p99 did not budge, while thread dumps show requests waiting on locks.
- Lowered pause target yet GC CPU rose and throughput fell.
- Added GC workers yet container throttling increased.
- Switched collectors yet RSS exceeded the limit.
- After-GC occupancy continued rising, showing retention/live set is the true issue.

Do not retain a configuration solely because one secondary metric improved.

## 10. Controlled Rollout

### 10.1. Start in Safe Environments

A sensible progression:

1. Local/reproducible tests to verify flags and startup.
2. Load tests using a representative workload.
3. Staging with traffic and resource limits close to production.
4. Canary on a small fraction of instances.
5. Gradual expansion once guardrails remain steady.

Never roll out unverified flags across the entire fleet at once.

### 10.2. Canaries Require Fair Comparisons

When possible, run baseline and candidate side by side with the same application version, same instance type, and equivalent traffic. Avoid routing heavy requests exclusively to the candidate and light requests to the baseline.

Observe long enough to cover GC cycles and workload peaks. If the canary has not experienced the target conditions, conclusions remain limited.

### 10.3. Define Stop Conditions

Before rollout, establish explicit stop criteria:

- p99 or error rate exceeds threshold over a defined window.
- RSS/cgroup memory approaches limits.
- OOMs, restarts, or allocation failures occur.
- Full GC/evacuation failures surge abnormally.
- Throughput drops excessively.
- CPU throttling or downstream saturation spikes sharply.

Criteria must tie to observable alerts/metrics. Do not wait for processes to die before deciding to roll back.

## 11. Design Rollback Before Deployment

### 11.1. Save Baseline Configuration

Save the exact command line, environment variables, container resource limits, and config files before making changes. Record artifact version and JDK. Use diffs to know precisely where candidate diverges from baseline.

Do not just save a screenshot or a note saying "increased heap". Retain exact old and new restorable values.

### 11.2. Rollback Must Be an Executable Procedure

For flags effective only at JVM startup, rollback normally requires:

1. Restoring command line/config map or deployment manifest.
2. Creating a new revision/deployment.
3. Restarting/replacing instances per rolling policy.
4. Verifying the JVM is running with exact baseline flags.
5. Checking health, error rates, and metrics post-restart.

Certain HotSpot flags can be modified dynamically if marked manageable and supported by the runtime. Do not assume every flag is dynamic. Inspect flag metadata and JDK docs before using `jcmd VM.set_flag`; when unsure, treat the change as startup-only.

### 11.3. Verify Rollback After Execution

Rollback is complete only when:

- Instances are running again with the baseline configuration.
- `VM.command_line`/`VM.flags` confirm desired values.
- Health checks and traffic are normal.
- Error rate, p99, and memory return to acceptable levels.
- No canary instances unexpectedly remain on the candidate config.

If rollback fails to restore baseline behavior, halt the rollout and investigate deployment/config propagation.

## 12. Example: Testing an Insufficient Heap Headroom Hypothesis

### 12.1. Observed Baseline

A service runs G1 inside a container with a 6 GiB memory limit. During peak hours, GC logs show dense young/mixed collections, high post-collection old occupancy, and rising p99. RSS still has some headroom, though not huge.

Before making changes, verify:

- Whether p99 spikes coincide with GC pauses.
- Whether allocation rate and promotion rate increased.
- Whether post-collection live set is stable.
- Whether concurrent cycles complete before allocation pressure climbs.
- Whether RSS, native memory, and CPU throttling remain within bounds.

### 12.2. Hypothesis

Hypothesis: current heap headroom is insufficient for allocation bursts and evacuation reserves; increasing max heap by one step will reduce collection frequency and p99 while keeping RSS below the memory limit.

### 12.3. Candidate

Change only Xmx by a calculated step, keeping G1 and all other flags constant. Do not simultaneously raise worker counts or change the pause target.

Before deploying, estimate:

~~~text
memory limit
  > candidate heap max
  + measured native memory
  + thread stacks
  + direct buffers
  + metaspace/code cache
  + operating-system headroom
~~~

This is a broad budget check; use actual RSS and cgroup measurements to confirm.

### 12.4. Results to Observe

- Does the after-GC live set stay nearly unchanged?
- Does the collection interval widen?
- Do p99 spikes diminish?
- Do throughput and error rate stay stable?
- Do RSS/cgroup memory keep adequate headroom?
- Did CPU throttling change?

If p99 does not improve or RSS crowds the limit, roll back and re-examine causes. If results are positive, expand the canary and measure across another high-load cycle.

## 13. Common Mistakes

| Mistake | Why Dangerous | Better Practice |
|---|---|---|
| Changing multiple flags at once | Cannot tell which variable caused the effect | One hypothesis and one change per iteration |
| Tuning before capturing a baseline | No point of comparison | Record baseline and workload first |
| Looking only at GC count | Misses pauses, concurrent CPU, and throughput | Measure multiple relevant metrics |
| Looking only at heap used | Misses native memory and live-set trends | Combine after-GC, RSS, NMT, cgroup |
| Setting Xmx right up to container limit | High risk of OOM-kill | Reserve native/OS headroom |
| Treating `MaxGCPauseMillis` as a guarantee | It is a heuristic target, not a hard limit | Measure actual pause distributions |
| Pinning GC workers to host core count | Can exceed container CPU quota | Use actual container CPU quota/processor count |
| Comparing two runs with different workloads | False conclusions from traffic/data differences | Keep identical workloads and windows |
| Benchmarking only once | Distorted by noise | Repeat, report distributions and variance |
| No rollback plan before rollout | Hard to recover when guardrails degrade | Prepare baseline and rollback path |
| Catching `OutOfMemoryError` as routine handling | Process may be left in an unsafe state | Fix root causes and use appropriate restart/recovery policies |
| Keeping candidate for one flattering metric | May shift cost onto memory/CPU/errors | Evaluate primary goal and all guardrails |

## 14. Configuration Experiment Record Template

Every change should have a brief record suitable for a pull request or change ticket:

~~~text
Experiment ID:
Owner:
Application build:
JDK vendor/version:
Collector:
Environment / container limits:

Problem statement:
Primary SLO:
Guardrail metrics:

Baseline configuration:
Candidate configuration:
Exact diff:

Hypothesis:
Expected metric changes:
Expected non-regressions:

Workload:
Dataset:
Concurrency:
Warmup:
Measurement window:
Number of runs:

Observed baseline:
Observed candidate:
Raw GC log / JFR / dashboard links:

Decision: KEEP / REJECT / ROLLBACK
Reason:
Rollback revision:
Post-rollback verification:
Follow-up hypothesis:
~~~

Record actual measured results; do not enter projected numbers under observed fields. If data is missing or measurements were too short, note limitations explicitly instead of asserting certainty.

## 15. Standard Workflow from Hypothesis to Rollback

1. **Identify the symptom:** tie the issue to latency, throughput, GC, heap, or process memory.
2. **Define SLOs and guardrails:** write down acceptance thresholds before running.
3. **Capture the baseline:** JDK, collector, flags, CPU/memory quota, workload, and raw metrics.
4. **Read evidence:** GC logs, JFR, MXBeans, RSS/cgroup, allocation profile, and thread activity.
5. **Write a hypothesis:** state cause, one change, and falsifiable expected outcomes.
6. **Prepare the candidate:** alter only the target flag(s), save the diff, and note restart requirements.
7. **Prepare rollback:** save baseline revision, stop conditions, and recovery steps.
8. **Run controlled tests:** identical workload, warm-up, duration, and resource limits.
9. **Compare holistically:** throughput, p95/p99, errors, pauses, GC CPU, heap, RSS, and throttling.
10. **Decide:** keep if primary target improves and guardrails pass; otherwise roll back or reject hypothesis.
11. **Canary and expand:** roll out gradually, watch peaks/bursts, and verify active config.
12. **Document outcomes:** save raw evidence, decision, and follow-up hypothesis.

## 16. Key Takeaways

Heap and GC tuning is an experimental loop. Start from a quantified symptom, define SLOs, capture a repeatable baseline, and write a falsifiable hypothesis. Change only one variable or one shared-goal parameter group, hold workload and environment constant, and re-measure.

Evaluate latency, throughput, error rate, pause distribution, concurrent GC CPU, allocation/live-set trends, RSS, and container throttling together. A flag is not a promise of results: pause targets are heuristics, max heap is not the process memory limit, and adding workers can intensify CPU contention.

Prepare rollback before rollout. Save exact old configuration, candidate diff, stop conditions, and recovery procedures; after rollback, confirm processes are genuinely running the baseline again. Retain a change only when the primary objective improves and all guardrails hold on representative workloads.
