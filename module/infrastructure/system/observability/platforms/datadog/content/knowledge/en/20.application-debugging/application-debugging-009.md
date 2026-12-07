# Removing Probes After Investigation and Verifying Resource Usage

## 1. Learning Objectives

A temporary probe can answer an investigative question quickly, yet the job does not end as soon as data arrives. You must also stop unnecessary collection, verify the change reached the right processes, and evaluate resource usage afterward.

If you merely delete a line of config in the UI, you may miss instances that never received the update, other probes on the same target, or buffered data still in flight. If you look only at dropping CPU, you may mistake traffic falling for probe removal impact.

After this lesson, you will be able to:

- Distinguish disabling a probe, deleting probe config, turning off the capability, and removing instrumentation components.
- Verify collection stopped across multiple processes and in environments with rollouts or autoscaling.
- Distinguish records captured before removal from newly generated records afterward.
- Compare CPU, memory, GC, latency, throughput, and telemetry volume against appropriate workloads.
- Investigate cases where resources have not returned to baseline without blaming everything on the probe.
- Document conclusions, limitations, and formal instrumentation to add after the investigation.

Removal mechanics, reported statuses, and effective timestamps depend on the probe type, runtime, tracer, and Dynamic Instrumentation setup in Datadog. This lesson describes verification steps without claiming every runtime reverts identically.

## 2. Probe Removal Is Part of the Investigation Lifecycle

A dynamic observation lifecycle can look like:

```mermaid
flowchart LR
    A[Question and hypothesis] --> B[Scoped and bounded probe]
    B --> C[Collect data]
    C --> D[Enough evidence or need to stop]
    D --> E[Disable or delete via supported mechanism]
    E --> F[Verify processes and new data]
    F --> G[Evaluate resources]
    G --> H[Record conclusions and lasting changes]
```

There are many reasons to end a probe:

- Enough data has been gathered to confirm or refute the hypothesis.
- Target location or captured content proved unhelpful.
- The probe shows signs of affecting latency, memory, or data volume.
- Investigation scope shifted; the old version is no longer relevant.
- The agreed observation window expired.

You do not need to leave a probe active until a long deadline expires if the question is already answered. Conversely, do not wipe out investigation records and notes before saving required conclusions; historical data and probe configurations have separate lifecycles.

## 3. Four Operations Often Lumped Together as "Removing"

| Operation | Meaning to Verify | Not Automatically Equivalent To |
|---|---|---|
| Disable probe | Requests the probe stop capturing via supported mechanism | Every process applying it instantly |
| Delete probe config | Removes config object from management source | Deleting all historical captured data |
| Disable Dynamic Instrumentation capability | Changes process capability to receive or apply dynamic probes | Uninstalling tracer or turning off APM entirely |
| Remove/upgrade instrumentation component | Changes libraries or application startup setup | Default cleanup step after every investigation |

After a routine investigation, the goal may simply be zero remaining active temporary probes. Do not assume you must strip the Java tracer or disable all telemetry.

Disabling the capability altogether may require a restart or deployment change depending on runtime. Do so only with clear intent and awareness of impact on other probes—never as a shortcut to avoid identifying which probes still exist.

## 4. Inventory Before Stopping

Before making changes, document the actual scope:

```text
Which probe or probe group serves this investigation?
Which service / env / version is targeted?
Which method, line, or location is under observation?
What are the probe type, condition, rate, and captured data?
How many processes or workload groups are involved?
Who owns the probe and which questions remain unanswered?
Are other probes targeting the same location?
```

An investigation session might spawn several experimental probes and end up relying on just the final one. Remembering only the final probe leaves test probes behind. Another engineer might also be observing the same method for a separate goal.

Remove only your own scope or assigned scope. Do not disable the entire service's capability when only one observation point needs stopping. Inventorying prevents both leftovers and disrupting another valid investigation.

In environments managed via external config sources, verify the desired-state source of truth. Manual deletion may be reverted by automation if the managed source still declares that probe.

## 5. Preserve Conclusions Before Dropping Configuration

Record what was learned:

- Initial question and observed application version.
- Probe location and conditions used.
- Which data confirmed or refuted the hypothesis.
- Links to supporting traces, logs, and metrics.
- What remains unproven.
- Fixes or lasting instrumentation changes required.

You do not need to retain copies of sensitive payloads to prove conclusions. Use permitted references, state summaries, and minimal data compliant with access/retention policies.

If information gathered from a probe becomes an ongoing operational need, consider adding a formal log, metric, or span by design. Never leave operations silently dependent on a temporary incident probe.

## 6. From Removal Request to Process State

A verification model:

```text
Disable/delete request accepted
    → new config distributed
    → relevant processes receive change
    → instrumentation handled per runtime mechanism
    → no further new captures from that probe
```

This is a conceptual model, not exact status names across every Datadog UI. Inspect statuses and diagnostic info supported by your actual deployment.

Distribution lag can vary across processes. Disconnected processes or differing tracer versions may not reflect the same status. A configuration disappearing from the control UI does not by itself prove the entire fleet stopped.

Also never patch bytecode or runtime structures manually to force reversion. Use supported mechanisms. If extra steps like toggling capability config or restarting are needed, document the reason and environmental impact rather than treating it as mandatory for every probe.

## 7. Confirming No New Captures Occur

Combine three layers of evidence:

| Layer | Example Evidence to Look For |
|---|---|
| Control state | Probe is disabled or deleted in management source |
| Process state | Relevant processes received and applied the change per reporting capability |
| Post-change behavior | When code executes the path, no new captures arrive under verification checks |

Seeing zero new records during zero traffic is weak evidence. Where appropriate, send a few controlled lab calls along that code path, or observe enough production workload to confirm the location still executes.

For very rare conditions, seeing no captures does not prove the probe stopped. Process status and configuration state carry greater weight in such cases.

Do not assume a single fixed counter name exists across every runtime. Look for evidence via supported diagnostics, probe statuses, or telemetry. State clearly what remains unverified if part of the fleet could not be observed.

## 8. Late-Arriving Data Differs From New Captures

Records can keep showing up after removal. Separate when code was observed from when data reached the backend or query UI.

Illustrative timeline:

```text
10:00:00  capture A occurs
10:00:02  probe disable requested
10:00:05  process applies change
10:00:08  capture A appears in viewer due to shipping delay
```

In this example, a record appearing at `10:00:08` does not prove the probe was still capturing then. Inspect the event timestamp, process, and related metadata.

Any record with a capture timestamp *after* processes confirmed applying the stop requires deeper inspection: is it the same probe, are clocks/windows clear, did another process miss the update, or did config get re-applied?

Never rely solely on ingestion time to conclude. Equally, never dismiss all late records as buffering without verifying source and event timestamps.

## 9. Deleting a Probe Does Not Delete Stored Data

Collection config and historical data are separate entities. Disabling or deleting a probe stops future observation per supported mechanisms; previously shipped records remain governed by active retention and access policies.

To manage already captured data, use data-lifecycle mechanisms aligned with product features and organizational policy. Never delete Agent buffer files or local Agent state as a routine cleanup step; doing so can drop other telemetry or leave state hard to diagnose.

Removing a probe also does not undo records already routed into logs or external tools. That is why choosing minimal data upfront remains critical.

In wrap-up reports, explicitly state "stopped new captures" and "historical data remains per retention" where appropriate. Never say "cleaned up completely" when the actual scope was only removing configuration.

## 10. Checking Fleets With Rollouts and Autoscaling

A fleet may mix old processes, new processes, multiple versions, and inconsistent configs. Verify by cohort:

```text
Service/env:
Application version:
Tracer or related component version:
Instance/process group:
Config receipt status:
Evidence captures stopped:
```

After removal, newly spawned processes must inherit the current desired state per deployment setup. Confirm no config source recreates the probe and no automation preserves it.

If an old process died, stale status in the UI may just be history; verify instance lifecycles so you do not wait endlessly on a terminated process. Conversely, a live serving process lacking the updated status must not be ignored merely because most of the fleet updated.

Never infer fleet-wide completion from a single pod if the fleet spans multiple configuration mixes. Check representative groups or record unverified scope.

## 11. Build Three Phases for Resource Comparison

When data exists, split into:

- **Before probe:** baseline for the matching workload and version.
- **During active probe:** window with evidence the probe was applied and hitting/capturing.
- **After removal took effect:** window once processes applied the change and stabilized for evaluation.

Do not use UI button-click timestamps alone as execution boundaries. Config propagation and delayed telemetry can blur window edges.

Hold as many variables comparable as possible:

| Condition | Why It Matters |
|---|---|
| Version/artifact | Code changes themselves alter CPU or allocation |
| Request mix | Different endpoints and payloads consume different resources |
| Throughput/concurrency | Differing load shifts total CPU and queues |
| Warm-up/cache | Fresh processes behave differently from warmed ones |
| Quotas and instance count | Capacity shifts alter per-instance resource ratios |
| Dependencies | Slow downstreams hold workers longer |
| Other probes | Remaining probes still incur cost |

Without a pre-probe baseline, never claim resources "returned to normal." You can confirm collection stopped, examine post-removal trends, and compare against equivalent peers while noting limitations.

## 12. Resources to Monitor

The labels below are conceptual categories, not guarantees of identical metric names across every integration.

| Category | Verification Question |
|---|---|
| Latency and tail latency | Did the observed execution path improve or remain abnormal? |
| Errors and timeouts | Is there ongoing impact on user outcomes? |
| Throughput | Is completed work comparable enough for a fair comparison? |
| Process/container CPU | Is checking, capturing, and serialization work still notable? |
| Heap and allocations | Did transient object creation drop and live memory stabilize? |
| Non-heap/native/RSS | How did broader process memory behave? |
| GC | Are GC frequency, duration, or pauses still elevated? |
| Queues/pools | Is backlog or worker retention lingering from prior impact? |
| Network and telemetry | Did new capture counts and shipping volume drop as expected? |
| Buffers/storage if any | Is old data draining or are send errors persisting? |

Read multiple dimensions together. Flat CPU alongside rising P99 or degraded GC still warrants review. Lower telemetry volume alone does not prove application overhead vanished.

## 13. Normalizing Resources by Workload

Suppose three windows share identical measurement scope and comparable workloads:

| Phase | Completed Throughput | Average CPU | Simple CPU/Throughput Ratio |
|---|---:|---:|---:|
| Before probe | 100 req/s | 1 CPU-second/s | 10 ms CPU/request |
| During probe | 100 req/s | 1.25 CPU-seconds/s | 12.5 ms CPU/request |
| After removal | 100 req/s | 1.02 CPU-seconds/s | 10.2 ms CPU/request |

This illustrative data fits the hypothesis that added cost dropped after removal. It is not absolute proof if workload mix, GC, or background jobs still differed.

That ratio is a coarse normalization: CPU covers work outside requests, and requests completed in a window do not always align perfectly with CPU consumed during that exact window. Use steady windows and matching scopes.

If throughput halves after removal while CPU drops 20%, looking only at total CPU misleads. Examine request mix, resource per unit work, and latency/errors together.

No single difference threshold fits all services. Evaluate against baseline variance, operational needs, and comparison confidence.

## 14. Why Memory Might Not Drop Immediately

A probe can allocate temporary objects, buffers, or instrumentation metadata. Once capture stops, not every memory metric drops instantly.

Distinguish:

- Bytes allocated over an interval.
- Heap memory currently in use.
- Live memory surviving appropriate GC cycles.
- Total heap/runtime capacity retained.
- RSS or OS-level process memory.

Allocators or runtimes often keep freed regions cached for reuse. Thus RSS not returning immediately to baseline does not prove a probe is still running or a leak exists. Conversely, never dismiss steadily climbing live memory simply because "runtimes hold onto memory."

Watch allocation, GC, heap, and RSS over time under matching workloads. Never force manual GC or restart processes just to make charts drop before understanding the cause; those actions alter state and destroy evidence.

If data indicates abnormal retention, continue with appropriate memory tools and bounded diagnostics. Allocation profiles show where objects are created within sampled scope, not automatically which objects remain pinned.

## 15. Backlogs and Draining Data

After removing a probe, some effects take time to settle:

```text
Telemetry buffers still hold earlier captured data to ship.
Application queues still hold previously slowed tasks.
Timed-out requests leave downstream work running.
GC or caches remain in a state different from baseline.
```

These are hypotheses to test, not excuses to wait indefinitely. Watch trends, buffer/queue states, and shipping errors within supported data.

If new captures stopped yet network remains high, identify the traffic source: draining records, another probe, logs, or a different workload. Never attribute all remaining bytes to Dynamic Instrumentation.

If queues fail to drain despite normal incoming throughput, check processing capacity and overdue tasks. Removing a probe does not cancel already queued work or resolve pre-existing bottlenecks.

## 16. Using Traces and Profiles to Support Verification

APM shows whether execution paths once touched by the probe still show unusual duration. Continuous Profiler can surface related CPU or allocation hotspots if enough data and matching profile types exist.

However:

- Missing instrumentation frames in a profile does not prove zero cost.
- Stacks may be folded, lack symbols, or be too brief for sampling.
- Process profiles mix in unrelated workloads.
- A faster trace after removal might simply reflect a simpler request or recovered dependency.

Use profiles as complementary evidence alongside metrics and process status. Keep `service`/`env`/`version`, timeframe, and workload consistent. Never compare only relative frame widths while ignoring total resource usage.

If a branch drops from 20% to 5%, check how total CPU or sample weight shifted. A smaller percentage does not automatically mean lower absolute cost.

## 17. Scenario: Removed One Probe, Yet CPU Remains High

A service ran three probes for the same investigation. An operator deletes the newest probe and sees CPU stay elevated.

An inventory reveals:

1. An older probe is still capturing on a very hot method.
2. One group of instances never received the updated state.
3. Traffic rose in the post-removal window.
4. A background job also kicked off at the same time.

Multiple factors must be separated. You cannot conclude deletion failed solely from high CPU, nor conclude all temporary observation stopped just because one probe was deleted.

Remediate by inventorying exact scope, verifying each process cohort, normalizing by workload, and inspecting background work. If another probe belongs to a separate investigation, note it as a comparison condition rather than deleting someone else's probe blindly.

## 18. Scenario: UI Shows No Probes, Yet Records Still Appear

A probe is deleted from the management source. Minutes later, related records still appear. Three main hypotheses must be distinguished:

- Records were captured earlier and only just shipped or became queryable.
- A process that never received the update is still capturing.
- Another configuration or different probe generates similar output.

Start with probe ID if available, `service`/`env`/`version`, process, and timestamps. Compare against when processes received the update, not just when the UI delete happened.

If timestamps fall prior to removal, label them late-arriving historical data. If new captures occur after confirmed process application, gather supported diagnostics and inspect config/tracer per supported mechanisms.

Never respond by bulk-deleting logs, wiping buffers, or turning off APM. Those actions hide causes and can destroy other evidence.

## 19. Scenario: CPU Dropped, Yet Success Remains Inconclusive

After removing a probe, CPU falls from 70% to 40%. The operator wants to declare overhead gone. At the same time, however, the service scaled out and per-instance traffic dropped sharply.

Additional data needed:

```text
Total instance count and service-wide CPU.
Quotas and how percentages are normalized.
Throughput per instance and service-wide.
Request mix and payload sizes.
Latency, errors, and business outcomes.
New-capture status of the probe.
```

Removal may have helped, yet lower per-instance CPU also stems from load spreading. An accurate conclusion states the level of proof: new captures confirmed stopped, resources stabilizing, but the probe's isolated CPU contribution was not fully separated.

Reporting clear limits beats an exact-looking number tied to the wrong cause.

## 20. When Resources Remain Abnormal

If the probe is confirmed stopped yet resources stay off baseline, keep investigating by evidence:

1. Check other probes and inconsistent process cohorts.
2. Check whether traffic, version, quotas, or dependencies shifted.
3. Inspect backlogs or draining data.
4. Cross-check allocations, GC, heap/RSS, and relevant profiles.
5. Check whether the runtime/tracer reports diagnostic info or reversion limits.
6. Choose supported remediation steps, recording impact and verification plans.

Some situations may call for config changes or restarts per operational runbooks, but as evidence-based decisions—not default cleanup chores. If a restart is used, separate restart/warm-up effects from probe removal when evaluating afterward.

Never conclude "zero overhead" just because detailed visibility ended. Conclude more narrowly: no new captures per available evidence, user metrics within bounds, and remaining resource deltas still under investigation.

## 21. Hands-On Exercise: Closing an Observation Session

Use a lab with synthetic data, one small probe, and bounded load. Hold `version` and request mix steady for clean comparisons.

Steps:

1. Record baseline CPU, memory/GC, latency, errors, and throughput over a stable interval.
2. Enable a small conditional, rate-limited probe and confirm captures actually occur.
3. Record effective timestamps and representative records.
4. Once evidence suffices, disable or delete via supported mechanism.
5. Confirm processes applied the change; run a few cases through the target code path if appropriate.
6. Confirm zero new captures while distinguishing delayed records.
7. Observe a post-removal window under equivalent workload.
8. Compare resources and note any remaining differences.
9. Verify no other experimental probes from the lab session remain.

You do not need massive overhead for the exercise to succeed. If resource deltas fall within baseline noise, record "impact could not be separated within this measurement." Lifecycle verification can still pass completely.

## 22. Investigation Wrap-Up Report Template

```text
Question and conclusion:
Service / env / version:
Probe or probe group in session:
Process/instance scope:

Stopping collection:
Action taken and request timestamp:
Desired-state config source:
Evidence processes applied change:
Evidence of no new captures:
Unverified processes if any:
How late-arriving/historical data was distinguished:

Resources:
Baseline / during / after windows and effective boundaries:
Throughput, request mix, quotas, and instance counts:
CPU and normalization method:
Heap / allocation / GC / RSS:
Latency / errors / business outcomes:
Related queues, network, or buffers:
Other active probes/workloads affecting comparison:

Wrap-up:
Policy governing historical data:
Formal instrumentation to add:
Remaining follow-up items and owners:
Comparison limitations:
```

This template separates config state, capture behavior, and resource impact. One finished section should never hide another section lacking evidence.

## 23. Self-Check Questions

1. Does deleting a probe in the UI prove every process stopped capturing?
2. How does disabling a probe differ from disabling the capability and removing the tracer?
3. Why must you inventory older experimental probes from the same session?
4. What explanations exist for records appearing after a removal action?
5. Which timestamps must be inspected to distinguish new captures from late delivery?
6. Is having zero new records during zero traffic strong or weak evidence?
7. Why must you separate removal request time from process application time?
8. Does lower per-instance CPU after scale-out prove probe overhead disappeared?
9. Why does RSS failing to drop immediately not automatically prove a leak or active probe?
10. Can the absence of instrumentation frames in a CPU profile prove zero cost?
11. Without a baseline, how should you bound resource conclusions?
12. When should insights from a probe be converted into formal instrumentation?

Closing an observation session requires three separate pieces of evidence: temporary configuration handled across scope, new captures stopped per supported mechanisms, and resources evaluated in workload context. Keeping evidence and limits clear turns probe removal into a verifiable operational step.