# Head-Based Sampling vs. Tail-Based Sampling by Trace Outcome

Tracing can generate large amounts of data when each request passes through multiple services and emits many spans. Sampling selects a portion of data to continue processing or retain. Two key approaches are making an early decision at the start of the trace and deciding after more information about execution outcomes is available.

Head sampling reduces data early, before knowing all later errors or latency. Tail sampling can prioritize errored, slow, or attribute-significant traces that have already occurred, but must receive and hold data before deciding. It introduces additional requirements on memory, wait time, and how distributed spans are aggregated.

In systems using Datadog, you must determine which mechanisms are actually supported and at which hop they reside. A tracer sampling rule, an Agent mechanism, and a platform-side retention filter are not automatically the same model. This lesson explains the principles to design and interpret data accurately, without assuming every Datadog deployment has a single global tail sampling switch.

## 1. Sampling answers two different goals

There are two common needs:

| Goal | Question | Data to prioritize |
| --- | --- | --- |
| Measure and understand representative traffic | What do typical requests and the overall distribution look like? | A set with clear selection mechanics and representativeness |
| Keep diagnostic evidence | Along which path did errored, slow, or rare requests occur? | Cases with high investigative value |

A set prioritizing errors is useful for the second goal, yet does not automatically represent the error rate across all requests. A small random sample can be more statistically representative, yet miss a rare error needing investigation.

A design can combine both goals, provided selection rules are explicitly documented and the dataset is not assigned a meaning it does not guarantee.

## 2. Head sampling: deciding with early information

### 2.1. Principle

Head sampling makes a decision when a trace starts or at an early point according to the implementation mechanism. It typically relies on information already available, such as service identity, request attributes, a stable key, or probability.

```mermaid
flowchart LR
    R[Request starts] --> H[Early decision]
    H -->|Keep| T[Execute and export data per supported mechanism]
    H -->|Do not keep| D[Reduce or skip detail export per that mechanism]
```

Information about errors occurring in a later step or total duration is not yet known at the early decision time. Therefore, a pure head rule cannot rely on future outcomes without supplementary mechanisms.

### 2.2. Example

A conceptual policy:

```text
At the start of the trace:
  randomly select 10% of requests in the defined scope
  propagate the appropriate decision/context to related components
```

If an unselected request only encounters an error at the third service, the initial head decision does not automatically know that. A supplementary mechanism might retain error data per product capabilities, but must be identified separately and verified.

### 2.3. Benefits

Early decisions can reduce export, transport, and storage work in downstream hops. They typically do not require a collector to buffer entire traces long enough to learn the outcome.

The amount of overhead reduction in the application depends on the tracer: a decision not to export details does not necessarily eliminate all context creation, statistics calculation, or instrumentation work. You must measure actual behavior instead of assuming a 10% sample rate always cuts CPU by 90%.

### 2.4. Limits

- May fail to keep a rare error or slow request.
- A rule selecting on input attributes can skew the sample away from overall traffic.
- Rate variations across services, time, or groups must be documented explicitly.
- Propagating a decision does not automatically prevent transport errors or missing instrumentation.

Head sampling is representative when the selection rule produces a set aligned with the goal. The word "head" does not automatically mean random or unbiased.

## 3. Tail sampling: deciding after observing outcomes

### 3.1. Principle

Tail sampling defers the decision until enough information has been received according to the processor's policy: errors, duration, span attributes, or other conditions.

```mermaid
flowchart LR
    A[Spans from multiple sources] --> B[Aggregate and temporarily buffer by trace]
    B --> C[Wait for sufficient conditions or decision timeout]
    C --> P[Evaluate policy on received data]
    P -->|Keep| K[Forward matching trace set]
    P -->|Do not keep| D[Drop per policy]
```

Example intent:

```text
Keep traces with technical errors per contract.
Keep traces exceeding a chosen duration threshold.
Keep a portion of remaining traffic for baseline context.
```

This is a conceptual policy, not a Datadog or collector config that can be loaded directly.

### 3.2. More information, not infinite knowledge of the future

A distributed trace may have late-arriving spans, asynchronous tasks, or lost branches. A tail sampler needs a way to determine decision time, usually with wait limits and state.

If a critical error arrives after the decision or never reaches the collector, the policy cannot use it as if it had been present. "Wait for the outcome" must be understood in terms of data the processor actually receives and the configured wait window.

### 3.3. Benefits

It can keep more useful evidence for a given detail budget, such as errored traces or latency tail cases. It enables asking conditions unknown at the head of the trace.

However, a latency threshold needs the right measurement boundary. Selecting on a database child span's duration does not mean the same thing as the root request's duration.

### 3.4. Costs and limits

Data must travel to the decision point before being selected. Therefore, tail sampling does not automatically reduce all span-creation overhead or upstream traffic to the collector.

The processor needs per-trace state, resources to hold data, and policies for when full. If overloaded or timing out, retained set quality can shift beyond the intent of the rule logic.

## 4. Comparing the two approaches

| Criterion | Head sampling | Tail sampling |
| --- | --- | --- |
| Decision timing | Early, per mechanism at the start of the trace | After more execution data is available |
| Usable data | Information available at the start | Attributes/outcomes that reached the decision engine |
| Prioritizing late errors | Not automatically known in a pure head decision | Possible if error span arrives before decision and rule matches correctly |
| Reducing data before collector | Can reduce early depending on architecture | Must receive data before selection point |
| Trace aggregation state | Typically less at the decision point | Requires per-trace buffer/state |
| Risk of missing rare errors | Yes, especially at low keep rates | Still possible if data is lost early, arrives late, hits limits, or fails to match |
| Representativeness | Depends on input selection method | Often skewed if errors/slow cases are prioritized and raw counts are used |
| Distributed complexity | Context/decision propagation and compatibility | Adds span aggregation, same-trace routing, and state management |

Do not choose solely from a pros/cons table. You need to know the goals, topology, load levels, and capabilities supported by the runtime in use.

## 5. Example of missing rare errors probability

Suppose a head sampler independently selects each trace with a 10% probability, with no supplementary error retention mechanism.

For a single error:

```text
Probability of not keeping that error = 90%
```

For 10 independent errored traces in this model:

```text
Probability of keeping zero errored traces = 0.9^10 ≈ 34.87%
```

The formula relies on assumptions of independent selection and equal probability. If the system selects by a key, uses rate limits, or has other rules, do not apply these numbers mechanically.

### Operational consequence

A metric can report that errors occurred while no detailed trace of that error remains. The two are not contradictory if they use different datasets and calculation paths.

You should not conclude "no errors occurred" just because no trace was found. Conversely, the need to keep a very rare error must be built into the design, rather than waiting for an incident to raise sample rates for future data.

## 6. An error-prioritized set is not the all-traffic error rate

Suppose there are 10,000 requests:

| Outcome | Actual total | Illustrative selection policy |
| --- | --- | --- |
| Success | 9,900 | Keep 10% via assumed representative mechanism |
| Error | 100 | Keep all per assumed condition |

The expected number of kept successes is 990; errors is 100. The detailed set has about 1,090 requests under the expectation model.

```text
All-traffic error rate = 100 / 10000 = 1%

Raw error rate in expected kept set = 100 / 1090 ≈ 9.17%
```

9.17% describes the error-prioritized kept set, not the true rate of requests that failed.

### 6.1. Do not compensate with a single global factor

Multiplying all counts back by 10 does not solve this because errors and successes had different selection probabilities. When overlapping rules or rate limits exist, probabilities can be even more complex.

Weighted estimation is only valid when the relevant selection probabilities are known, non-zero for the portion being inferred, and the method meets its assumptions. Do not assume every Datadog view automatically performs weighting compensation for every custom metric or span query.

### 6.2. Latency is also subject to selection

If all slow traces and only a few fast traces are kept, the duration distribution of the detailed set is skewed toward slow. That set's p95 is not automatically the all-traffic p95.

Use metrics/statistics sources with appropriate contracts to measure scale; use detailed traces to examine mechanisms of observed cases.

## 7. Deciding by trace differs from sampling individual spans independently

A checkout trace may contain:

```text
Checkout entry request span
├─ Custom business span
├─ Payment attempt span
└─ Database span
```

If each span is kept independently without an appropriate model, the result can miss critical parents or children. A found trace is not automatically a complete trace.

### Distributed head decision

Propagating context and sampling decisions via compatible protocols can help components coordinate. However, a downstream service with different configs, a gateway stripping headers, or data loss can still leave a trace fragmented/incomplete.

### Distributed tail decision

The processor needs to see related spans to evaluate trace conditions. If they are split across instances that do not share state per the design mechanism, each instance might see only a fragment.

Routing by trace identity or an equivalent aggregation mechanism must be architecturally supported. Do not simply put a random load balancer in front and assume every tail sampler gets whole traces.

### Supplementary span sampling

Some implementations have mechanisms to keep specific spans or extra data by rule. This can be useful, yet does not automatically restore the entire dropped trace tree.

Clearly document whether the selected unit is a trace or a span and what data the final view contains.

## 8. Tail sampling requires buffering and decision time

### 8.1. Traces waiting in flight

A simple steady-state estimate:

```text
Traces held waiting ≈ new trace rate × average wait time
```

If receiving 1,000 new traces/second and holding an average of 10 seconds before deciding, there are about 10,000 traces waiting in this model.

This is not yet memory capacity. A single trace can have many spans, attributes, events, or error data; there is also index/state overhead, export queues, and internal data structures.

### 8.2. Real-world resources

You must measure:

- Size and span counts per trace, especially at the tail.
- Concurrent undecided traces.
- Wait time and late-arriving data.
- CPU for rules, lookups, or related processing.
- Output throughput and post-decision retries/buffers.
- Data dropped when limits are exceeded.

Do not take average payload size times a factor and treat it as a safe RAM limit for all large traces.

### 8.3. Waiting longer is a trade-off

Waiting longer can capture late branches, yet holds state longer and delays traces reaching the destination. Waiting shorter reduces state, yet may decide before an error appears.

Timeouts must be set according to job lifecycle and investigation responsiveness. A very long asynchronous job may need a different correlation model rather than just raising timeouts for all HTTP requests.

### 8.4. Overload needs explicit behavior

When state or buffers fill up, the processor may drop, rate-limit, or apply backpressure as supported. You must know what gets kept/dropped and which telemetry reports it.

A policy written "keep all errors" is not a guarantee that all errors stay kept under all resource or transport failures.

## 9. Late spans, restarts, and scaling the processor

### Late spans

Spans may arrive after the decision due to network paths, batching, or async work. Understand how the runtime handles late data: does it remember old decisions, how long does it keep them, and what happens when state expires?

Do not assume a late error can always reverse an already-dropped decision.

### Restarts

In-memory pending state can be lost when a process stops. Having a disk queue for output does not automatically guarantee the tail sampler's decision state is also persistent.

Verify each state type and supported mechanism. Do not treat all "buffers" as a single component with the same lifecycle.

### Scale-out or routing changes

Changing instance counts can alter where spans of the same trace land. Check distribution, draining, and state migration/retention according to the architecture.

A new replica being process-healthy is not enough to prove in-flight traces are not being split during transitions.

## 10. Define errors and slowness before writing rules

### 10.1. Error child span differs from final request error

Example:

```text
Checkout request: success
├─ Payment attempt 1: timeout
└─ Payment attempt 2: success
```

A rule keeping traces with any child error will select this trace. That may be what you want for investigating retries, yet you should not call that set "requests that ultimately failed."

Agree on root/local entry, operation, error flag, and business outcome per instrumentation.

### 10.2. Which span's duration?

A 2-second threshold applied to a request, a dependency call, or an async task has different meanings. A trace with overlapping/nested spans does not allow summing all durations to form a latency threshold.

Select the boundary to measure and verify via the timeline.

### 10.3. Missing data is not success

A trace without an error span might be a successful execution or an error part that was uninstrumented/never reached the decision engine. Rules must be read alongside coverage.

Do not change error flags to success to reduce kept trace volume. That corrupts observability semantics.

## 11. Relationship to Datadog ingestion and retention

A high-level map might look like:

```text
Instrumentation and source decisions
  → tracer/Agent/collector per architecture
  → Datadog ingests eligible data
  → selection/retention capabilities for search
  → Trace Explorer and analysis artifacts
```

For an actual deployment, determine where mechanisms live and what data crosses each boundary.

### 11.1. Head-based, priority, and supplementary mechanisms

The tracer/Agent can coordinate decisions, propagate sampling priority, or keep additional cases per version capabilities. These behaviors must be read from actual configuration and diagnostics.

Do not call every error- or rare-keeping capability a tail sampler that sees the full trace. Evaluation location, available information, and selection unit can differ.

### 11.2. Collector tail sampling

If using a collector with a supported tail-sampling processor, that is a separate component to operate: upstream must export sufficient data, spans must reach the right aggregation point, and output must be compatible with the chosen Datadog path.

Do not assume installing the Datadog Agent automatically includes that processor, nor paste another collector's config into `datadog.yaml` expecting the same schema.

### 11.3. Retention does not recover data dropped before intake

A platform-side retention filter can only use data that stage sees. It cannot recreate traces dropped by an upstream head sampler without supplementary mechanisms bringing the data forward.

Policies to keep data for detailed search must be distinguished from intake volume and from APM metric sources. Changing retention does not automatically reduce all overhead or volume in upstream hops.

### 11.4. Do not raise head rates expecting to recover the past

Changing sample rates affects data from when the configuration takes effect. Traces never exported/kept do not reappear after the change.

Use logs, metrics, and available historical sources to investigate the past, noting limits clearly.

## 12. Combining policies without forgetting boundaries

A conceptual design might include:

```text
Keep a baseline sample with an explicit selection method to read normal behavior.
Additionally keep cases with diagnostic value via supported mechanisms.
Use appropriate metrics/statistics to measure overall traffic, errors, and latency.
Limit resources and monitor dropped data at each hop.
```

Do not assume head sampling first and then tail keeping all errors will capture every error. Tail can only decide on data that still reaches it.

If head already dropped 90% of traces without an appropriate mechanism bringing them to tail, tail cannot resurrect the errors within that portion.

### Overlapping rules need precedence rules

When multiple rules exist, determine OR/AND, ordering, rate limits, and conflict resolution per runtime. A "keep critical service" rule can significantly alter the budget if traffic grows.

Policy names in design docs do not substitute for effective configuration and testing.

## 13. Verification scenario suite

Use a lab application, synthetic operations, and finite trial runs:

| Scenario | What to verify |
| --- | --- |
| Fast successful request | Baseline sample selected per declared mechanism |
| Error at final step | Does decision point receive error info before deciding? |
| Child error then retry succeeds | Does rule match intended meaning: any error or final failure? |
| Slow request | Duration threshold applies to the right span/constraint |
| Controlled late-arriving spans | Timeout/late data behavior is understood |
| Trace across multiple services | Context and aggregation are not split unintentionally |
| Restart or collector group change in lab | How are state/buffers and in-flight data handled? |
| Multiple rules matching together | Selection and limits follow exact semantics |
| Sampling change | Effective timestamp and before/after reading are clear |

Do not use a single trace's absence to test probabilistic rates as if every run must have a deterministic outcome. For random mechanisms, use an adequate observation count and record variance; for attribute-based deterministic rules, use fixtures with clear expectations.

## 14. Measuring policy effectiveness

Different aspects must be tracked:

| Aspect | Question |
| --- | --- |
| Diagnostic data | Are necessary error/slow cases present to inspect? |
| Representativeness | Are the baseline sample and kept-set bias known? |
| Source overhead | How do tracer CPU/RAM and export volume change? |
| Decision point | How are state, buffers, wait times, and dropped data behaving? |
| Output | Do throughput, retries, and latency to Datadog meet requirements? |
| Usage | Intake volume, kept set, and related products per account |
| Operations | Are there owners, versions, verification queries, and rollback paths? |

Seeing fewer traces in Explorer does not itself prove all costs dropped. Tail placed before intake may reduce hops after it yet still must receive data beforehand; downstream retention has a different scope.

Specific costs must be reconciled against configuration and actual usage information, not inferred from a single sample rate.

## 15. An easily handoff-ready policy record

Example intent document, not a runnable schema:

```yaml
sampling_intent:
  owner: observability-team
  scope:
    service: learning-checkout-api
    env: lab
  decision_points:
    early_selection: "<CONFIRMED_MECHANISM_AND_LOCATION>"
    result_based_selection: "<MECHANISM_OR_NOT_USED>"
  diagnostic_goals:
    - inspect_final_technical_failures
    - inspect_recovered_retries_when_needed
    - inspect_slow_requests_with_defined_boundary
  representation:
    baseline_sample: "<RULES_AND_LIMITS>"
    raw_retained_counts_are_total_traffic: false
  operations:
    state_and_wait_limits: "<CONFIRMED_CONFIG>"
    late_data_behavior: "<TESTED_BEHAVIOR>"
    verification: "<FIXTURES_AND_QUERIES>"
```

Record tracer/Agent/collector versions and effective config alongside the record. When changing policies, versions, or topology, re-run potentially affected test cases.

Do not put payloads or per-request IDs into metric tags to monitor samplers. Use finite dimensions and supported runtime telemetry.

## 16. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Treating head sampling as always random | Skewed sample read as representative | Document actual selection rules |
| Treating tail keeping errors as impossible to lose errors | Ignores upstream loss, timeouts, and limits | Verify entire path and dropped data |
| Head drops data then expecting tail to recover it | Blind spots unfixable downstream | Identify the set reaching the tail point |
| Treating per-span sampling as a full trace | Missing parent/child | Choose right unit and linking mechanism |
| Randomly load-balancing tail collectors | Spans of the same trace can be split | Supported aggregation/routing mechanism |
| Calling an error child span a final request failure | Wrong rule semantics and rates | Per-span outcome/error contract |
| Calling error rate in an error-prioritized set all-traffic | Inflated or skewed rate | Appropriate statistical source and clear scope |
| Treating retention as identical to ingestion sampling | Wrong expectations on volume and recovery | Map every boundary |
| Treating output buffer as persistent tail state | Pending decisions lost on restart | Inspect each state type |

## 17. Head and tail selection practice

In an authorized environment or via a reviewable design:

1. Write representative goals and diagnostic goals separately.
2. Map data generation, selection, intake, and retention points.
3. Identify what information is available at the start and what is known only later.
4. Choose mechanisms actually supported by the version/architecture.
5. State which component needs context/decision propagation and which needs span aggregation.
6. Estimate pending state using trace rate and retention wait time, noting model limits.
7. Design fixtures for late errors, recovered retries, slow requests, and distributed traces.
8. Test or describe behavior during timeouts, overload, and restarts.
9. Use an error rate example to distinguish the kept set from all traffic.
10. Record evidence, metrics sources for scale, and questions unanswerable from the detailed trace set.

This lesson is complete when the learner selects sampling according to when information becomes available and can explain the remaining dataset. Head sampling, tail sampling, and retention can complement one another when deployed appropriately, yet each decision has boundaries, costs, and limits to keep clear when investigating with Datadog.