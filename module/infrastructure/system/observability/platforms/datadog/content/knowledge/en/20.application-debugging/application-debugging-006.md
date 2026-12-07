# Trigger Conditions, Rate Limits, and Capture Duration

## 1. Learning Objectives

A dynamic observation point placed on a method running thousands of times per second can generate massive volumes of data unless narrowed down. Conversely, an overly strict condition or too brief an active window may miss the exact case you are investigating. Three controls must work together: trigger conditions, rate limits, and active duration windows.

In Datadog Dynamic Instrumentation, do not ask only "is the probe enabled?" Ask: when is it allowed to capture, to which unit does the limit apply, for how long, and how do you confirm it stopped capturing?

After this lesson, you will be able to:

- Distinguish runtime conditions from post-collection search filters.
- Choose evaluation locations and available values to express meaningful conditions.
- Interpret rate limits per probe, process, service, or actual supported scope.
- Estimate data volume under multiple instances, bursts, and multiple probes.
- Distinguish active probe window, single capture duration, and retention.
- Verify a bounded collection plan without assuming rate limits yield zero overhead.

This lesson uses record or snapshot capture as its primary model. Other probe types, such as aggregated measurements, may have different units and limiting behavior. Verify the exact semantics of your runtime, tracer, and probe type.

## 2. Start With an Investigative Question

Suppose a service occasionally selects a fallback even though the dependency appears healthy. You want to know whether, at the decision point, the remaining time budget had already dropped below the application's allowed threshold.

A good collection plan might focus on:

```text
Workload: checkout-api, staging, version checkout-42.
Location: right after the application computes the execution branch.
Target case: fallback branch due to time budget.
Data: branch code, retry attempt count, remaining budget if available.
Scope: a small group of instances.
Duration: a short window sufficient to trigger the scenario in the lab.
```

You do not need to capture every request or the entire object graph. Conditions pick the relevant case, rate limits cap capture volume, and active duration bounds the observation lifecycle.

If you do not yet know what data could refute the hypothesis, do not raise rates or lengthen windows yet. Narrow the question first.

## 3. Three Distinct Control Mechanisms

| Mechanism | Question It Answers | Does Not Substitute For |
|---|---|---|
| Trigger condition | Does this execution match the case we want to inspect? | Volume limits when the condition frequently evaluates true |
| Rate limit | Within a scope and interval, how much capture is permitted? | Selecting the right content or right case |
| Active window | Until when may the probe keep observing? | Retention of already shipped data |
| Capture limits | What object depth/size does each capture include? | Capping the number of captures |

A probe with a rare condition that captures a massive object each time can still cause significant overhead. A probe capturing only one record per second across hundreds of processes can still generate large volumes.

These mechanisms complement each other. No single rate number represents the entire impact.

## 4. Model From Code Execution to Visible Data

```mermaid
flowchart LR
    H[Code passes observation point] --> E[Evaluate condition]
    E --> M{Condition matches?}
    M -->|No| X[Skip capture per condition]
    M -->|Yes| R{Capture still permitted?}
    R -->|No| L[Skip capture due to limit]
    R -->|Yes| C[Capture data]
    C --> Q[Package and ship]
    Q --> V[Visible within query scope]
```

This is a conceptual model, not a claim about the internal ordering of every Datadog probe type. Implementations may check certain limits earlier or enforce additional safeguards.

When diagnosing, separate these counts:

- How many times code passed the target.
- How many times the condition evaluated successfully.
- How many times the condition was true.
- How many times it was selected for capture.
- How many records were shipped and seen.

Even within the same unit, scope, and window, modeled capture counts must not be equated with total code executions. Visible data is also subject to latency, limits, and transport; retries or counting methods also call for careful cross-checking.

Do not assume all of these counters exist as built-in metrics. Treat them as questions to answer using probe status, diagnostic data, or supported application metrics.

## 5. Runtime Conditions Differ From Query Filters

A runtime condition runs when the application passes the observation point, per probe mechanism. It decides whether to capture data on that execution.

A query UI filter only selects from data already shipped and accessible. Filtering `version=checkout-42` after collection does not stop other versions from having emitted records earlier.

| Action | Direct Effect |
|---|---|
| Scope probe by `service`/`env`/`version` if supported | Narrows which processes or workloads receive config |
| Set a condition on the probe | Narrows which executions qualify for capture |
| Set a rate limit | Caps capture volume per applied semantics |
| Filter in the query UI | Narrows the currently viewed dataset |
| Delete or disable probe | Requests stopping new captures once applied |

Search filters cannot retroactively recover past state that was never captured. Dynamic Instrumentation adds observation for executions after it takes effect; it does not reconstruct arbitrary variables from finished requests.

## 6. Pick the Evaluation Point Before Writing the Condition

A condition is meaningful only if the needed data already exists at that point. At method entry, you know input parameters but not the final outcome or thrown exceptions. After a branch, you know the decision code, yet another variable may already be out of scope.

For instance, "capture only when processing exceeds a threshold" requires knowing the operation's duration. You cannot assume a probe at entry already holds final elapsed time. You need a probe type and location supporting that value, or a value computed by the application at a valid point.

Before configuring, note:

```text
Value to check:
Where the value is created or updated:
Can the observation point read it?:
Data type and null cases:
Does it work when an exception occurs?:
Does it change across versions or runtime optimizations?:
```

Do not invent special variable names like `duration`, `return value`, or `exception context` and assume they form a universal API. Names and accessibility must follow the actually supported expression language and probe type.

## 7. Writing Meaningful, Cost-Appropriate Conditions

An illustrative policy condition might be:

```text
branchCode is FALLBACK_BUDGET
and retryAttempt is greater than 0
```

This describes the policy, not literal syntax to paste into the Datadog UI. Translate it into the runtime's supported expression language and verify with synthetic data.

Prefer stable, compact values close to the investigative question: branch codes, statuses, attempt counts, or clear numeric thresholds. Avoid iterating large collections, serializing objects, or running complex operations just to decide whether to capture.

Check:

- Can the value be `null` or absent on certain branches?
- Is the comparison numeric, string, or enum?
- Does the threshold use the right unit (milliseconds, seconds, or bytes)?
- Is the expression valid across all targeted versions?
- When evaluation fails, how does the probe report status and handle it per implementation?

Do not assume arbitrary methods can be called inside a condition. Use the supported expression language and operations. Even a condition that rarely emits data can still execute frequently on a hot path.

## 8. Sensitive Conditions and Identifying Data

You may need to narrow down to a test case or specific operation. Using non-sensitive lab identifiers and narrow scopes makes verification clearer.

However, referencing a value in a condition does not mean you should capture the entire payload containing it. To identify a branch, for instance, you do not need to capture the request body or token.

Do not use personal data in conditions out of habit when a branch code or test ID suffices. If investigating a specific request, ensure the value is available at that point, permitted for use, and does not accidentally become a grouping tag across all metrics.

Conditions and fingerprints/tags are distinct concepts. A request ID can help trace one execution through appropriate mechanisms, without becoming a metric dimension or stable error-grouping key.

## 9. Rate Limits Need Explicit Units and Scope

Saying "limit to once per second" leaves out essential details. You must know:

```text
Is "once" one snapshot, log, event, or another unit?
Per probe or across all probes?
Per process, per host, per service, or what scope?
How is the window calculated?
Are bursts allowed?
Does the limit apply before or after the condition?
Do other limits apply concurrently?
```

Setting names, defaults, and calculations depend on probe type and runtime. Never infer a fleet-wide limit if documentation or actual status refers to a single process.

A limit may work as a quota or averaged bucket allowing bursts rather than a strictly even metronome. Thus "r records/sec" does not always mean one record arrives every `1/r` seconds.

Nor is rate limiting equivalent to uniform random sampling. Selected records can skew by arrival order, bursts, processes, or conditions. They may suffice for diagnostics without being statistically representative of all traffic.

## 10. Multiple Instances Multiply Total Volume

Suppose in a simple model:

```text
Assumed limit: 1 capture/sec/probe/process
Process count: 10
Probe count: 1
Active duration: 300 seconds
Every process continuously has enough matches
```

Under that model, nominal maximum captures are:

```text
1 × 10 × 1 × 300 = 3,000 records
```

If each record averages 8 KiB, raw calculated payload is:

```text
3,000 × 8 KiB = 24,000 KiB ≈ 23.4 MiB
```

This is solely an assumption-based engineering estimate, excluding metadata, transport overhead, compression, bursts, or other limits. It is not a product billing forecast.

Adding three similar probes on the same fleet can scale total output by probe count unless a shared cap applies. If autoscaling grows processes from 10 to 30, per-process limits scale totals accordingly.

Before expanding scope, confirm the real scope of the rate limit. A small number on screen does not guarantee small total volume.

## 11. Capture Count Limits Differ From Capture Size Limits

Two plans both collecting one record per second can create vastly different data volumes and overhead:

| Plan | Content Per Capture | Key Difference |
|---|---|---|
| A | A few numeric values and a branch code | Small payload, easy to cross-check |
| B | Deep object graph and large collections | Higher capture/serialization cost and more bandwidth |

Coordinate frequency with object depth, collection item count, string length, and captured fields per tool capabilities. Do not assume identical defaults across runtimes.

If you only need to know why a fallback branch ran, you rarely need every passing object. Minimal capture also reduces exposure risk and makes output easier to read.

Byte or depth caps do not replace checking actual output. A small record can still leak a token or sensitive string inside a short field.

## 12. Low Rates Do Not Equal Zero Overhead

A simple cost model is:

```text
Observation cost
    depends on traversals and probe checks
    plus condition evaluation cost
    plus capture cost per triggered event
    plus packaging, buffering, and shipping
```

This is a mental model, not an exact implementation formula. Rate limits can sharply restrict captures, yet pre-capture checks may still execute.

On a very hot method, even a tiny condition runs repeatedly. With large captures, even infrequent triggers can affect allocation or GC. Therefore measure on representative workloads.

Watch latency, errors, CPU, memory, allocation/GC, throughput, and data volume. Compare before/after under equivalent workloads; do not blame every shift on the probe if traffic or dependencies also changed.

If overhead is unacceptable, narrow the location or scope, simplify conditions, shrink captured data, and shorten active duration per supported features. Never just lower the rate and assume all technical risk is gone.

## 13. Rare Events and the Risk of Missing Samples

A very rare condition may not occur within a short window. Having zero records does not prove the condition never holds true.

Illustrative example: if each independent run has a 1% chance of hitting the target case, 100 runs can still yield zero hits. Under this independence model, the probability of zero hits is:

```text
(1 - 0.01)^100 ≈ 36.6%
```

In practice, bugs are rarely independent: they cluster in bursts, data sets, regions, or versions. Do not treat that number as a guarantee; it simply shows "100 runs with nothing seen" can still mean insufficient data.

Three distinct adjustments exist:

- Reproduce the case in the lab using controlled synthetic data.
- Scope precisely to where the condition is likely to occur.
- Extend the window reasonably once volume and impact are understood.

Raising the rate limit does not help if zero executions match. Loosening the condition too broadly can flood output with unrelated records and exhaust quotas before the target case appears.

## 14. Four Time Concepts Not to Conflate

| Concept | What It Describes |
|---|---|
| Config creation time | When the probe request exists on the control plane |
| Active probe window | When processes can actually apply it and collect data |
| Execution/capture duration | How long one operation or capture takes |
| Retention | Policy governing how long shipped data stays stored and accessible |

For example, a 5-minute collection window does not mean captured data auto-deletes after 5 minutes. Conversely, long retention does not make a probe keep capturing after being disabled.

TTLs or expiration timers, when supported for a probe type, must be clearly understood: do they start at creation, activation, process receipt, or another milestone? Does editing config reset the timer? Never guess one interpretation.

If no suitable auto-expiration exists, follow a process with an explicit owner to stop and verify. Record the stop checkpoint upfront; do not let temporary probes run indefinitely simply because nobody remembered to delete them.

## 15. Configuration Distribution Is Not a Single Instant

A multi-process fleet receives configuration at different times. New processes from autoscaling or restarts also need verification under supported mechanisms.

Illustrative timeline:

```text
T0       probe enablement requested
T0+...   process A receives and applies
T0+...   process B receives later
T1       disablement requested
T1+...   processes apply change sequentially
T2       previously captured data continues arriving at viewer
```

The `...` markers do not represent a fixed delay. Rely on actual statuses and timestamps.

If "capture only during this interval" has strict requirements, understand TTL and distribution semantics—not just when a human clicked a button. Choose narrow scopes, watch status, and budget for propagation lag operationally.

Do not conclude a probe is still capturing solely because records show up after clicking disable. Inspect event timestamps, processes, and buffered shipping delays. Equally, do not treat creating a disable request as proof every process has stopped capturing.

## 16. A Bounded Collection Plan

An illustrative plan written in operational language:

```text
Question: is fallback related to remaining time budget?
Target: checkout-api / staging / checkout-42.
Location: after the branch selection point.
Condition: branch FALLBACK_BUDGET and attempt count > 0.
Data: branchCode, retryAttempt, remainingBudgetMs if available.
Scope: a selected and verified group of processes.
Rate: per runtime-supported unit/scope, with fleet-wide estimate.
Window: short, long enough to run known lab cases.
Early stop: sufficient evidence collected or signs of impact appear.
Wrap-up: disable and verify status on all relevant processes.
```

This is a plan template, not directly applicable YAML/JSON config. Each item must map to real product mechanisms and probe types.

Stopping early may happen because the question is answered, data proves unhelpful, or overhead climbs. There is no need to keep a probe running until expiration just because you initially set a longer window.

## 17. Verifying Conditions With Known Cases

In the lab, prepare at least two sets:

- Negative cases: execution passes target, condition fails.
- Positive cases: execution passes target, condition matches.

When feasible, include null cases, boundary thresholds, and exception paths. The goal is exact condition accuracy, not generating huge volumes of records.

| Case | What to Verify |
|---|---|
| Value just below threshold | Is comparison direction right? |
| Exact threshold | Greater than vs. greater than or equal |
| Null/missing value | Expression behavior and evaluation error status |
| Other branch | No accidental captures outside the question |
| Other version | Target scoping and variables remain valid |
| Rapid consecutive hits | Condition matching differs from rate allowing every hit |

Do not infer a condition is broken merely because a positive case emits nothing after the rate quota is exhausted. Separate predicate testing from quota testing using low traffic, clear timing, and supported diagnostics.

## 18. Verifying Rates and Data Volume

Once the condition works, generate controlled matching hits. Record attempt counts, executing processes, and observation window.

Compare:

```text
Times the application ran the case:
Expected number of matches:
Configured rate scope:
Observed captures or data points:
Shipping delay and query window:
Representative record size:
```

If bursts occur, do not judge a single second in isolation as a limit violation. Understand windowing or quota mechanics. Without evidence of exact semantics, state the limits of your check instead of guessing the algorithm.

With multiple processes, inspect per-process or per-group counts before summing the fleet. A large total can still obey per-process limits. A small total might reflect only a few processes receiving traffic or the probe.

For metric probes or aggregated data types, separate measurement updates from shipped records. Never apply snapshot formulas to interpret every probe type.

## 19. Scenario: Wanted One Sample, Collected Thousands of Records

An operator sets a low rate on a probe and leaves it running for 10 minutes. The service runs many instances and autoscales upward during that window. The condition frequently matches, and each capture pulls large objects.

The cause is not necessarily a broken limiter. The plan lacked:

- The scope where the rate applies.
- How many processes could participate.
- How many probes were active simultaneously.
- Size per capture.
- How to verify and stop once sufficient evidence arrived.

The fix is narrowing workload, checking per-process/per-probe semantics, shrinking captured data, and tightening the window. If the tool offers a global limit or single-shot probe mode, use it only after confirming support; never assume a generic rate field implies that automatically.

"Collect one useful sample" is an investigative goal. It requires a clearer plan than "set rate to one."

## 20. Scenario: Failing to Capture a Rare Error

A probe captures only when an error value appears, over a 2-minute window. Nothing shows up, so the team raises the rate repeatedly and still sees nothing.

Investigation reveals:

1. The probe sits at method entry, while the value is computed later.
2. Most requests hit a different version.
3. The rare case never actually happened in that window.
4. A nullable variable prevented the condition from evaluating as intended.
5. Data exists, but time filters or read permissions hid it.

Rate is just one layer. With zero valid matches, raising the rate solves nothing. Verify the code path and predicate via lab cases before deciding on a longer window or wider scope.

## 21. Troubleshooting From the Last Verified Step

| Last Verified Evidence | Next Check |
|---|---|
| Probe created | Did processes receive and apply it? |
| Probe applied | Did code pass the exact location? |
| Code passed location | Were values and condition valid? |
| Condition matched | Did rate, quota, and other limits allow capture? |
| Captured | Packaging, shipping, buffers, and transport errors |
| Data arrived | Time range, filters, permissions, and retention |
| Disable requested | Did processes apply it, and are new captures absent? |
| No new captures | Do late-arriving records have earlier capture timestamps? |

This avoids changing conditions, rates, duration, and baseline config simultaneously. Every change should have a target and expected evidence so results stay explainable.

Never dump full variables or secrets just to debug a condition. Use synthetic data and narrow diagnostics, and inspect real captured records before scaling up.

## 22. Plan and Results Record Template

```text
Investigative question:
Service / env / version:
Process or workload group:
Probe type and runtime:

Condition:
Location and available data:
Expression / logical meaning:
Negative / positive / boundary / null cases:

Limits:
Capture unit:
Rate and applied scope:
Burst/window per verified semantics:
Expected probe count / process count:
Capture size and total estimate:

Timing:
Created and active timestamps:
Expected window / TTL if any:
Early stop conditions:
Owner responsible for stopping:

Results:
Evidence for hit / match / capture / delivery:
Is data sufficient to answer the question?:
Latency / CPU / memory / GC changes:
Disable request time and applied confirmation:
Data limitations and retention:
```

This template lets teammates see exactly which limits were verified and which remain assumptions.

## 23. Self-Check Questions

1. How does a runtime condition differ from a post-collection search filter?
2. Why is a condition using a final outcome invalid at method entry?
3. What scope details are missing from "one capture per second"?
4. How does a per-process rate affect total data during autoscaling?
5. Why is rate limiting not necessarily uniform random sampling of all requests?
6. Does a low rate guarantee negligible overhead?
7. How do capture count limits and per-capture size limits complement each other?
8. If a rare case has not occurred yet, does raising the rate help?
9. How does a 5-minute capture window differ from 5-minute retention?
10. Why does clicking disable not prove every process stopped capturing?
11. Which timestamps should be checked on records arriving after a disable operation?
12. For metric probes, why shouldn't shipped record count be used directly as code execution count?

Describe every plan by condition, rate unit, process scope, data size, and stop milestone. Explicit boundaries help observe the right case, contain impact, and stop collection once sufficient evidence is gathered.