# Assessing Collection Cost and Application Impact

Continuous Profiler helps locate code consuming CPU, allocating memory, or causing waits. For sustainable operational use, engineering teams need to understand what that data costs and how it affects applications serving users.

“Cost” has at least three components: Datadog service billing, resources spent collecting/sending profiles, and impact on latency, throughput, or stability. These three are related yet do not share the same unit of measurement.

This lesson belongs to the **Continuous Profiling** chapter of the Datadog module. You will design overhead measurements, estimate collected data volume, interpret cost drivers, and make evidence-based profiling scope decisions.

## 1. Separate Cost Categories Before Measuring

| Category | Components to review | Example questions |
| --- | --- | --- |
| Service fees | Product tier, metering units, usage, and contract | What billing unit changes if this scope is enabled? |
| Application resources | CPU, memory, threads, runtime activity | How many extra resources does the profiler use in the process? |
| Collection resources | Agent/collector, network, buffers, retries | Does data delivery introduce load or errors? |
| User impact | p95/p99, errors, throughput, saturation | Does the service still meet its SLOs? |
| Operational cost | Rollout, SDK upgrades, analysis, evidence retention | Is the data valuable enough that the team actually uses it? |

Datadog describes Continuous Profiler as low-overhead for production environments, yet that does not replace measuring on your own service's workload. [Source: Continuous Profiler](https://docs.datadoghq.com/profiler/).

Do not treat a single generic overhead percentage as a guarantee across every runtime, profile type, and deployment. A service with hundreds of threads, a worker fleet with many processes, and a tiny container can behave very differently.

## 2. Measure Incremental Profiler Overhead, Not Mixed with APM

To evaluate the increment added by profiling, baseline and target should hold other components constant:

```text
A — baseline:
Application + same SDK/tracer + same tracing config
Profiler disabled

B — target:
Application + same SDK/tracer + same tracing config
Profiler enabled with documented profile types
```

If A lacks the tracer while B adds both the tracer and the profiler, the result reflects the combined impact of multiple changes. Do not call that entire difference profiler overhead.

Factors to keep equivalent:

- Same application code, runtime, and SDK version.
- Same resource limits and instance types.
- Same request mix, payload sizes, and traffic rate.
- Same tracing/logging/sampling outside the setting under test.
- Same warm-up state, caches, and background activity.
- Same process/instance scope when reading metrics.

A solid measurement documents what was held constant and what could not be controlled. You do not need a perfect experiment to begin; you need to know the limits of your results.

## 3. Activities That Create Overhead

A model for reasoning:

```text
Profiling resources
≈ fixed per-process baseline
  + sample collection activity
  + capturing/resolving stacks and metadata
  + aggregation, encoding, and compression
  + buffering and data transmission
```

This is an evaluation model, not a guaranteed internal Datadog formula.

Factors often worth checking include process count, thread count, stack depth, profile types, allocation/exception rates, and recorded data volume.

.NET profiler documentation notes fixed CPU/memory costs per application and points out relatively larger impact in small containers. Enabling the profiler across many processes on the same host scales total resources over that scope. [Source: .NET Profiler — Reduce overhead](https://docs.datadoghq.com/profiler/profiler_troubleshooting/dotnet/#reduce-overhead-when-using-the-profiler).

Consequently, counting “number of services” is not enough to estimate cost. A service with 40 worker processes can differ dramatically from one with a single process, even under the same `service` tag.

## 4. Set an Impact Budget Before Running Tests

Operations teams should set criteria based on the service's own SLOs and headroom:

| Metric | How to set criteria |
| --- | --- |
| CPU | Absolute increase and increase per unit of work |
| Memory | RSS/working set, native memory, peaks, and distance to limit |
| Latency | p95/p99 on critical endpoints |
| Errors | No new error classes or restarts |
| Throughput | No drop in capacity to complete target load |
| Collection | No prolonged upload errors or collector overload |
| Data value | Profiles are readable for investigation questions |

A team can define its own trial thresholds, provided those figures are documented as the **team's budget**, not a Datadog universal standard.

Do not check only service-wide averages. A rare yet critical endpoint can suffer tail-latency increases even when average latency barely moves.

Also factor in headroom. Adding 0.04 cores on a process using 0.20 cores differs from adding 0.04 cores on a process already near a 1-core quota. Proximity to throttling and queueing impact can be very different.

## 5. Calculate CPU Overhead Using Both Absolute and Relative Numbers

For two runs under the same workload:

```text
Absolute CPU increase = CPU_B - CPU_A

Relative CPU overhead
= (CPU_B - CPU_A) / CPU_A × 100%
```

Hypothetical example:

| Metric | A | B |
| --- | ---: | ---: |
| Average CPU | 0.80 core | 0.88 core |
| CPU quota | 1 core | 1 core |

Result:

```text
Absolute increase: 0.08 core
Relative increase over baseline: 10%

Against 1-core quota:
A uses 80%, B uses 88%
Difference is 8 percentage points of quota
```

“10% CPU overhead” and “an 8-percentage-point increase of quota” describe different things. Do not report them interchangeably as the same number.

For a nearly idle service:

```text
A: 0.002 core
B: 0.006 core

Relative increase: 200%
Absolute increase: 0.004 core
```

The relative figure looks huge while the extra CPU consumed is tiny. Always keep both measurements and workload state.

When workloads are unequal, include an appropriate normalized metric:

```text
CPU-seconds per completed request
= total CPU-seconds of process set / corresponding request count
```

Ensure numerator and denominator share the same scope. If B completed fewer requests, lower average CPU does not prove low profiler impact.

## 6. Memory, GC, and Tail Latency Must Be Measured Separately

A hypothetical observation table:

| Metric | A | B | What to interpret |
| --- | ---: | ---: | --- |
| Average RSS | 300 MiB | 330 MiB | +30 MiB, not heap alone |
| Peak RSS | 380 MiB | 440 MiB | Can matter more than average near limits |
| p95 | 120 ms | 126 ms | +5% in the model |
| p99 | Record actual | Record actual | Needs enough requests and sound measurement |
| Errors/restarts | Record actual | Record actual | Check stability |

Tracking only managed heap can miss native memory or buffers. Tracking only RSS makes it harder to tell whether growth came from the runtime, workload, or profiler.

Observe over the same time window:

- Heap/native memory or working set appropriate to the runtime.
- GC frequency and pause times if available.
- Thread/goroutine/process counts.
- CPU throttling or saturation indicators.
- Latency and completed request counts.
- Restarts/OOMs or new errors.

Temporal correlation alone does not prove causality. For example, enabling the profiler at the same time as a traffic spike shifts both memory and latency; use a control group or repeat runs.

Nor should you declare p99 stable based on a percentile calculated from very few requests. Record sample counts, request mix, and variance across trials.

## 7. An Increasing Metric Does Not Always Mean More Work

For Node.js, Datadog docs explain the profiler can wake an idle event loop to capture samples. This makes Event Loop Utilization appear higher while CPU remains low; examine latency and workload together rather than concluding from ELU alone. [Source: Node.js Profiler — Event loop usage](https://docs.datadoghq.com/profiler/profiler_troubleshooting/nodejs/#high-event-loop-usage-observed-after-enabling-nodejs-profiler).

Generalizing from that example: before judging a change, understand what a metric measures and how the profiler interacts with observation.

Two distinct situations:

| Observation | Approach |
| --- | --- |
| Only one runtime metric shifts, CPU/latency stay stable | Check metric semantics and sampling mechanism |
| CPU, throttling, and tail latency all climb together | Prioritize deeper measurement and try trimming the specific profiling scope |

Do not reuse the Node.js explanation to dismiss overhead increases in other runtimes. You need evidence from your actual process and SDK.

If a feature must be temporarily disabled for diagnosis, hold remaining features steady and record which investigative data was lost in that trial.

## 8. Profile Types and Detail Levels Are Separate Tuning Knobs

Not all profile types carry the same cost or investigative value.

| Need | Data to retain | Considerations |
| --- | --- | --- |
| Find CPU hotspots | CPU profile | Stability and sample coverage |
| Investigate waiting | Suitable wall time/lock/block | Thread count, runtime mechanism, and specific overhead |
| Find allocation churn | Allocation data | Allocation intensity of the workload |
| Investigate exception-heavy code | Exception data | Exception volume and sampling level |
| Connect requests to code | Timeline/endpoint/hotspots integration | Cost and correlation value |

Profile Types documentation includes runtime-specific notes, such as Go block profiling potentially adding noticeable overhead in production workloads. Profile types should therefore be chosen purposefully. [Source: Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Increasing sampling distance typically yields fewer samples and coarser granularity; changing upload interval affects aggregation/send cadence. Do not assume lengthening upload intervals proportionally cuts sampling work.

Exact options vary by SDK. Before changing anything, record setting name, unit, scope, and version; do not copy a variable from .NET or PHP directly to Java expecting it to work.

## 9. Examples of Targeted Runtime Tuning

The PHP profiler provides toggles for allocation, exception, and timeline data, plus sampling distance for allocations/exceptions. Docs state increasing distance can reduce collection activity while reducing granularity. [Source: PHP Profiler — Reduce overhead](https://docs.datadoghq.com/profiler/profiler_troubleshooting/php/).

A sensible experiment for an allocation-heavy PHP workload:

1. Measure baseline with current profiling settings.
2. Change only the allocation sampling distance.
3. Re-run the same workload.
4. Measure CPU/memory/latency.
5. Verify whether profiles still reveal the allocation hotspot you need to find.

If cost drops yet profiles no longer hold enough detail to answer your question, that is a trade-off to document explicitly.

For .NET, you can restrict which processes get profiled and evaluate wall-time profiling separately per runtime guidance. For Node.js, documentation describes disabling advanced components temporarily to isolate overhead sources. [Source: .NET profiling overhead](https://docs.datadoghq.com/profiler/profiler_troubleshooting/dotnet/), [Node.js profiling features](https://docs.datadoghq.com/profiler/profiler_troubleshooting/nodejs/).

Do not start by disabling every profile type and declaring overhead solved. The objective is keeping a sufficiently useful dataset at an acceptable cost.

## 10. Estimate Outbound Data Volume

A simple network volume model:

```text
Volume in an interval
≈ profiled process count
  × uploads per process
  × average payload actually sent
```

Purely hypothetical example:

- 10 processes running all day.
- Each process sends one payload per minute.
- Average compressed payload is 400 KiB.
- Excluding retries and protocol overhead.

Result:

```text
Uploads/process/day = 24 × 60 = 1,440

Volume/process/day
= 1,440 × 400 KiB
= 576,000 KiB
= 562.5 MiB

10 processes:
5,625 MiB/day ≈ 5.49 GiB/day
```

This is a model network estimate, not a Datadog payload quota or service billing formula.

To replace assumptions with measurements:

- Distinguish on-the-wire payload from uncompressed files.
- Verify whether the app exporter or Agent is transmitting.
- Include retries/failed uploads if present.
- Record actual process counts and lifetimes.
- Avoid double-counting the same data at both app and Agent.

Low transmitted volume does not prove low CPU cost; the profiler can still be sampling and aggregating prior to compression.

## 11. Count Processes, Containers, and Hosts Separately

Runtime resources are typically impacted by process count and workload, while service billing may be metered on different units.

Example:

```text
One host
  -> four containers
     -> multiple worker processes per container
```

Process count does not equal container count, and container count does not equal host count. Never use one figure to represent all units in a cost sheet.

Current billing documentation places Continuous Profiler within APM Enterprise; pricing pages also describe Continuous Profiler metering by host/container depending on product and applicable terms. Verify against your organization's exact plan and contract. [Source: APM Billing](https://docs.datadoghq.com/account_management/billing/apm_tracing_profiler/), [Pricing — Continuous Profiler](https://docs.datadoghq.com/account_management/billing/pricing/#continuous-profiler).

A billing checklist should record:

| Field | What to confirm |
| --- | --- |
| SKU/plan | Under which entitlement does profiling sit? |
| Metering unit | Host, container, or actual contractual unit |
| Activation scope | Which application/platform group starts being profiled? |
| Usage aggregation | Per the calculation rules of your plan |
| Commit/allowance | Included portion and overage |
| Unit rate | Per current contract/site/billing cycle |

Do not assume “30% smaller payload means 30% lower bill.” If the billing unit is host/container coverage, reducing bytes may save bandwidth without changing billable units.

This lesson does not lock in list prices; actual billing calculations must use verified usage and contractual terms.

## 12. Capacity Impact Can Be Non-Linear

A small resource increase can change the number of replicas needed when a service operates near a limit.

Hypothetical model:

| Metric | Without profiling | With profiling |
| --- | ---: | ---: |
| Capacity/replica at tested SLO | 120 req/s | 110 req/s |
| Target load to serve | 480 req/s | 480 req/s |

Simple calculation:

```text
Without profiling: ceil(480 / 120) = 4 replicas
With profiling:    ceil(480 / 110) = 5 replicas
```

In the model, capacity/replica dropped roughly 8.3% while replicas jumped from 4 to 5, a 25% increase. That is a consequence of thresholds and rounding, not a universal forecast for every system.

Real deployments also involve headroom, autoscaling policies, traffic bursts, and request distributions. Evaluate alongside capacity/SLOs rather than simply translating CPU overhead percentages into infrastructure percentages.

Conversely, if the system still has ample headroom, a small CPU increase may not change instance counts yet. That value still belongs in resource assessments even if it does not immediately add machines.

## 13. Design A/B Measurements and Evidence-Based Rollout

A practical workflow for a service:

### Step 1 — Record Config and Confirm Profiler Activity

Log SDK/runtime, engine, profile types, resource limits, and delivery path. In B, verify profiles arrive under the right `service`/`env`/`version`; if the profiler never actually ran, low overhead numbers are meaningless.

### Step 2 — Run a Stable Baseline

Keep tracing and measured metrics active. Run after warm-up with a known request mix. Record both offered load and completed request count.

### Step 3 — Run Target Under the Same Conditions

Enable the exact chosen profiling set. Do not simultaneously upgrade the runtime, change caches, or add debug log groups unrelated to the test.

### Step 4 — Repeat Under Control

If deltas are small relative to natural variance, gather more evidence. Repeat A/B windows or use a suitable control group.

Note background events such as deploys, major GCs, autoscaling, or slow dependencies. Never cherry-pick a single favorable window to report.

### Step 5 — Measure Collector and Data Usefulness

Check Agent/collector CPU, memory, upload failures, network, and profile readability. Measuring only the application while ignoring collection can miss cost shifted to another process.

### Step 6 — Expand Canary by Defined Criteria

Pick a representative scope and monitor both peak load and low-traffic states. Record the decision to keep, trim features, add capacity, or roll back to the previous config.

Do not treat a tiny canary as representative of every service/runtime. Multi-process workers or very small containers may require separate evaluations.

## 14. Results and Decision Table

| Metric | A | B | Delta | Limits/notes |
| --- | --- | --- | --- | --- |
| Offered request rate | Fill actual | Fill actual | Fill actual | Request mix |
| Completed throughput | Fill actual | Fill actual | Fill actual | Errors/retries |
| Absolute CPU | Fill actual | Fill actual | Fill actual | Process coverage |
| CPU/work unit | Fill actual | Fill actual | Fill actual | Denominator |
| RSS/working set | Fill actual | Fill actual | Fill actual | Peak and limit |
| p95/p99 | Fill actual | Fill actual | Fill actual | Sample count |
| GC/throttling | Fill actual | Fill actual | Fill actual | Runtime scope |
| Agent/collector | Fill actual | Fill actual | Fill actual | Whole-host load |
| Upload volume/errors | Fill actual | Fill actual | Fill actual | Retries |
| Useful profiles | N/A | Fill actual | N/A | Questions answerable |
| Billable coverage | Fill actual | Fill actual | Fill actual | Contract unit |

The conclusion should answer:

```text
Evaluated profiling configuration:
Workload scope:
Impact budget:
Confirmed results:
Investigative value gained:
Remaining uncertainties:
Decision and rollout scope:
Stop/rollback criteria:
Owner and review date:
```

A valid outcome can be “CPU profile meets goals; allocation profiling needs a different sampling distance test.” Not every feature has to share the same decision.

## 15. Separate Measured Overhead from Code Optimization Gains

A profiler can help find a performance bug and reduce application resource use, yet two evaluations must remain separate:

1. How much cost does the profiler itself add?
2. How much does the profiler-guided code change save?

Hypothetical example on the same workload:

| State | Relative CPU cost in model |
| --- | ---: |
| Old code, no profiling | 100 |
| Old code, with profiling | 108 |
| New code, no profiling | 80 |
| New code, with profiling | 86.4 |

The model assumes profiling adds 8% relative overhead on both versions. New code with profiling uses less CPU than old code without profiling:

```text
(86.4 - 100) / 100 = -13.6%
```

That does not make profiler overhead zero; collection cost still exists, while savings from the code fix are larger in the model.

Do not book projected savings as achieved results. Benefits must be measured after changes on matching workloads alongside latency, correctness, and capacity.

Value can also lie in shorter investigation times or finding the root cause of a rare incident. If the team wants to quantify operational benefit, document the measurement method rather than using a vague claim that “the profiler saves money.”

## 16. Lab Exercise and Self-Assessment

Pick a lab service that already has tracing and a repeatable workload.

1. Record the profile types and investigation goal.
2. Set an impact budget for CPU, memory, and SLOs for the test.
3. Run A with profiler off, keeping tracing unchanged.
4. Run B with profiler on and confirm profiles arrive.
5. Measure the same metrics across the same time/process scope.
6. Repeat if differences remain within natural variance.
7. Test a targeted profiling adjustment if needed.
8. Conclude using measurements and whether data remains sufficient to investigate.

Explain the following scenarios:

- CPU jumped 200% on an idle service yet rose only 0.004 cores: what else should be checked?
- Payload dropped by half yet billable hosts stayed the same: why can both facts be true?
- Profiles failed to load and overhead is near zero: why has the test not passed?
- Process count multiplied inside one container: why must you re-measure?
- p95 stayed steady while p99 and restarts rose: is there enough basis for rollout?
- Turning off one profile type lowers resource use yet loses needed investigation data: how should the decision be recorded?

You have met the objective when you can present service fees, resource costs, and user impact separately and tie them to real investigative value. That approach lets you deploy Continuous Profiling within an appropriate scope, preserve useful data, and control impact on the application.
