# Analyzing High-Latency Endpoints and Resources

An endpoint with the highest p95 is not necessarily the first one to address. It might be a reporting task that inherently takes several seconds and still meets its target, whereas the checkout endpoint just slowed down by several times despite a smaller absolute value. Latency analysis needs to place latency alongside traffic, baseline, targets, and user outcomes.

Datadog APM helps observe services/resources and open traces to see which operations consume time. A grounded workflow moves from scope and impact to the execution path, then verifies hypotheses using related signals. A single slow trace is evidence of one instance, not automatically representative of all requests.

This lesson uses a synthetic HTTP system to analyze slow endpoints/resources while keeping instrumentation, sampling, and aggregation limits clear.

## 1. Endpoint, resource, and operation in analysis

| Concept | Role | Example |
| --- | --- | --- |
| Endpoint | Interface point per application model | HTTP method with route |
| APM Resource | Work identity used by instrumentation to group spans | `POST /checkout` |
| Operation | Type of span operation | HTTP request handling, HTTP client call, database query |
| Service | Application component | `checkout-api` |

A resource does not have to be an HTTP endpoint: it can describe a query, background job, or other operation type. When comparing latency, choose data with matching boundary meanings.

### 1.1. Routes should be normalized

URLs like:

```text
GET /orders/1001
GET /orders/1002
```

may need to be grouped as `GET /orders/{order_id}` depending on instrumentation/framework capabilities. If each individual ID creates a new resource, endpoint statistics become fragmented and hard to evaluate.

Conversely, collapsing all routes into one resource like `HTTP request` can hide a bad endpoint inside the service average. Normalization should preserve necessary business distinctions.

### 1.2. Do not mix server spans with client spans

A span for a request entering a service and a span for a service calling a dependency have different boundaries. A client call's duration is not automatically the latency of the endpoint as received at the server.

Read operation, service, and resource together. Similar names do not prove two charts are measuring the same operation.

## 2. Lock down scope before selecting slow endpoints

Specify clearly:

```text
Organization/site
Service and environment
Time range and timezone
Operation/resource to analyze
Version, region, or deployment group if applicable
Latency statistics source being used
```

An APM service/resource view can provide traffic, errors, and latency from real data. Screen names and detailed capabilities depend on account and deployment; confirm the metric/query behind the results.

### 2.1. Distinguish the statistics set from the found traces set

APM metrics/statistics and the retained traces list can use different aggregation/selection mechanisms. Do not use the count of visible slow traces to directly compute the percentage of slow requests if that set is not representative.

If the source is sampled before generating the statistics in use, that limit must also be understood. Do not assume all APM charts are complete in the same way.

### 2.2. Select the exact symptom window

Start from the period showing bad signs, keeping appropriate before/after context. A window that is too wide can flatten short spikes or mix multiple deployments.

Late-arriving data, clocks, or inaccurate timestamps can also skew signals relative to one another. Record event times before cross-referencing logs and changes.

## 3. Read latency alongside traffic, errors, and targets

Suppose within the same observation window we have illustrative data:

| Resource | Requests in window | Baseline p95 | Current p95 | Context |
| --- | --- | --- | --- | --- |
| `POST /checkout` | 4,000 | 400 ms | 1,800 ms | Critical user flow, clear increase |
| `GET /reports/monthly` | 30 | 6,000 ms | 6,200 ms | Known heavy task, compare against its own target |
| `GET /catalog` | 50,000 | 80 ms | 130 ms | Smaller increase but affects many requests |

The table sets no universal threshold. Priority must be based on targets, share of affected requests, errors/timeouts, and mitigation feasibility.

### 3.1. Both absolute value and change matter

You can express:

```text
Absolute increase = current latency - baseline

Change factor = current latency / baseline
```

For checkout, p95 increased by 1,400 ms and is 4.5 times the baseline in this example. If the baseline is 0 or unreliable, division does not carry the same meaning.

Do not let a large multiplier on a tiny value automatically rank above every other impact. Nor should you ignore an inherently slow endpoint if it has exceeded its target.

### 3.2. Percentiles require sample count

p95/p99 on a low-request resource can fluctuate wildly. Read the request count and window, and cover relevant operational cycles.

Do not average per-host or per-minute p95 values and call that the p95 of the entire set. Aggregating percentiles requires appropriate distribution data/aggregation methods.

### 3.3. Do not look only at successful requests

A timed-out or canceled request may not appear in the same completed duration set being viewed, depending on instrumentation. If slow errors are excluded from the query, success latency can look better while user experience is poor.

Analyze statuses/outcomes per contract, timeouts, traffic, and measurement limits together. Do not assume all request cancellations are recorded as normal durations.

## 4. Select a resource and inspect the distribution

After prioritizing checkout, inspect:

- Available average, median, and percentiles.
- Traffic along with corresponding error rates/counts.
- Variation over time.
- Whether version/region/instance groups differ.
- Which request types or outcomes dominate the set.

### Average differs from the tail

A rising average can reflect a large share of traffic getting slower or a small group getting very slow. High p95 reveals the tail but does not yet explain the mechanism.

If distributions or supported breakdowns exist, use them to understand the shape of the change. Do not infer from a percentile that all requests share that exact duration.

### Slow thresholds need meaning

A count of requests above threshold T can only be computed if the source/analysis supports that observation set. Do not deduce an exact "number of requests above T" solely from p95 and request count.

Choose T based on targets or hypotheses, not an arbitrary number just because the chart looks easy to read.

## 5. Narrow down by meaningful groups

```mermaid
flowchart TD
    S[Service and environment] --> R[Resource to prioritize]
    R --> V[Compare versions and deploy markers]
    R --> G[Compare region/cluster or deployment group]
    R --> O[Compare outcome or request group]
    V --> T[Select representative traces]
    G --> T
    O --> T
    T --> H[Verify hypotheses with supplementary signals]
```

### 5.1. Version

Compare old/new versions when traffic and request mix are sufficiently comparable. Process age, warm-up, caches, and traffic distribution ratios can differ.

A newly deployed version with 10 requests should not be compared straight against an older group with thousands of requests without noting the limitation.

### 5.2. Region or deployment group

A slow region may relate to dependencies, network routing, capacity, or dedicated configuration. Metadata must exist on the sources with the right relationships.

If only part of spans carry region metadata, grouped results will not automatically cover all traffic. Check missing portions before concluding the other regions are normal.

### 5.3. Outcome and work type

Checkout may have small/large cart branches or different processing paths. If the new version receives heavier work, overall latency can rise even if each subgroup did not change.

Use only dimensions covered by contract and authorized for collection. Do not put payloads or individual customer IDs into tags just to slice every case.

## 6. Select representative traces, not just the slowest trace

An investigation set can include:

| Trace to inspect | Purpose |
| --- | --- |
| Slow trace with clear symptoms | Locate prolonged operations |
| Normal trace on the same resource | Compare structure and execution path |
| Error/timeout trace | Read failure outcomes and retries |
| Trace from a different version/region group | Check hypothesis scope |

Keep service/env, operation/resource, and timing comparable whenever possible. The single slowest trace may be a rare outlier or prioritized for retention, unrepresentative of most requests.

### What to record for each trace

- Duration of the request span being analyzed.
- Child spans and main dependency calls.
- Errors, retries, and repeated call counts.
- Uninstrumented time intervals.
- Whether parent, service, and resource match the right context.
- Relevant version/resource metadata.

A distributed trace may have its root in another service. Analyze the request entering checkout at the appropriate span; do not automatically take the global root as checkout's latency.

## 7. Read the timeline: which path blocks completion?

A synthetic trace:

| Operation | Relative start | End | Duration |
| --- | --- | --- | --- |
| Checkout request | 0 ms | 900 ms | 900 ms |
| Validate | 0 ms | 50 ms | 50 ms |
| Inventory call | 50 ms | 150 ms | 100 ms |
| Payment call | 50 ms | 650 ms | 600 ms |
| Save order | 650 ms | 800 ms | 150 ms |

Inventory and payment run in parallel in this example. If checkout must wait for both before saving, payment blocks that segment for longer.

### 7.1. Do not sum all spans

Summing the outer duration and all child spans double-counts time. Summing two parallel calls also does not give the elapsed wall time of that segment.

Optimizing inventory from 100 down to 50 ms may not reduce request latency if the 600 ms payment call remains a mandatory wait point. You must read dependency relationships and start/end times.

### 7.2. Gaps are not automatically CPU

The interval from 800 to 900 ms is not explained by the child spans in the table. It could be uninstrumented code, scheduling, queues, locks, or other operations.

Do not attribute that entire gap to serialization or CPU just because no database span appears. You need more evidence: targeted custom spans, a profiler, or appropriate runtime data.

### 7.3. Clocks and client/server boundaries

A client span and server span for the same call can have different durations due to different measurement boundaries, network transit, and caller-side waits. Clocks between processes must also be reliable enough to read the timeline.

Do not take the simple difference as an exact network latency number without understanding measurement points and instrumentation.

## 8. Common hypotheses to test

### 8.1. Slow dependency

Observation: a dependency call occupies most of the completion-blocking path.

Check further:

- Do multiple traces share this pattern or just one case?
- Does the dependency side show matching latency/errors/resource usage?
- Does the call include connection waiting or retries per instrumentation?
- Do regions/routing paths or payload classes differ?

A long client span is evidence that the call scope was slow, not enough to conclude the dependency server's code is the sole cause.

### 8.2. Waiting on a connection pool or worker pool

A request may wait before the actual call is ever sent. If instrumentation does not cover the wait, dependency metrics can look normal while the request remains slow.

Check supported pool/queue metrics, thread/runtime state, logs, or custom spans at needed boundaries. Increasing pool size is not automatically the right fix: the downstream resource might not withstand higher concurrency.

### 8.3. Sequential retries

Multiple attempts can lengthen total latency even when some requests eventually succeed. Intermediate error logs and failed child spans must be read alongside the final outcome.

Check attempt count, timeouts, backoff intervals between attempts, and added load. Do not merely shrink timeouts to make charts look shorter if doing so pushes failure rates past targets.

### 8.4. N+1 or many small calls

An endpoint may trigger many short, sequential queries/calls. No single span is very long, yet the total execution path remains large.

Compare operation counts against request scale; inspect query types, loop logic, and candidates for batching/caching. High span counts should also be verified not to be duplicate instrumentation.

### 8.5. CPU, allocation, or GC

If a trace shows a long internal processing segment and matching runtime metrics, a profiler can help find CPU/allocation-heavy stacks per supported capabilities.

A CPU profile does not automatically describe all wait time. GC metrics and pauses need matching time, scope, and workload. A rising heap chart does not prove a memory leak is causing slowness.

### 8.6. Cold start, warm-up, or cache

A newly deployed group can differ from a long-running group. Check process age, cache misses, connection creation, and traffic distribution.

Do not ignore it entirely if it impacts users, but separate it from concluding that steady-state new logic is slower.

## 9. Cross-reference with logs and resources

### Logs

From a trace, use valid correlation when available to read timeouts, retries, error types, and business outcomes. Request ID is not automatically trace ID; fields and formats must be identified accurately.

Do not collect full bodies or tokens just to explain latency. Payload classes, permitted sizes, or classification fields may suffice for the question.

### Host/container

Inspect exact resources and lifecycle at the time of the request. Hosts run multiple workloads; host CPU is not automatically the service's own CPU.

Throttling, restarts, memory limits, or I/O can provide further evidence, but must share the same scope and timeframe. Do not force logs/spans to attach to host collectors simply due to missing sources.

### Profiles

Select the right service/version and timeframe. A process-wide profile over an interval is not automatically the profile of a single slow request unless corresponding linking features are supported and confirmed.

### Change events

Deploy/config/scale events near the latency increase generate hypotheses. You need mechanism and scope too; do not use time coincidence as sole causal proof.

## 10. Prioritize actions by impact

You can record for each resource:

| Criterion | Meaning |
| --- | --- |
| Target violation level | Gap against the endpoint's service requirement |
| Scale | Traffic, affected request count, or errors per proper source |
| Tail | p95/p99 along with sample count and stability |
| Criticality | User journey role and operational responsibility |
| Mechanism evidence | How far have hypotheses been tested? |
| Mitigation feasibility | What action has clear scope and verification? |

There is no need to collapse this into an arbitrary single score without an explanation. The table helps clarify why checkout is chosen before reports or vice versa.

A slow endpoint with low traffic can still be critical. A faster endpoint with high errors may also take priority over a latency issue.

## 11. Verify a change

After forming a hypothesis and taking an authorized action:

1. Record the change marker, version/configuration, and scope.
2. Keep queries on the same resource/operation, units, and comparable windows.
3. Confirm traffic and request mix are sufficient for comparison.
4. Inspect latency, errors, and service outcomes together.
5. Open new traces to check whether the suspected operation changed.
6. Cross-check resources/pools/dependencies if they are part of the hypothesis.
7. Note side effects or limitations.

Latencies dropping once traffic stops do not prove improvement. A shortened timeout may reduce request duration while raising errors; evaluate both.

A new cache may speed up requests while changing data freshness. That is a system trade-off to decide against targets, not just latency graphs.

## 12. Example of an evidence-backed conclusion

Overly broad note:

```text
Checkout is slow because of payment.
```

Evaluable note:

```text
During the investigation window, checkout p95 rose while traffic stayed near baseline.
Representative traces of the new version show two sequential payment attempts;
correlated logs record a timeout on the first attempt followed by a retry. The old version group
did not exhibit the same retry rate in the observed set. After reverting the verified configuration,
retries and latency decreased under comparable traffic conditions.
Detailed traces are subject to data selection policies, so impact scale
was assessed using appropriate APM statistics sources.
```

The example does not claim every request shared the exact same cause and does not treat retained trace counts as total traffic.

## 13. When should instrumentation quality be reviewed?

Warning signs:

- Resources split by individual IDs or collapsed too broadly.
- Inconsistent service/env/version tags.
- Parent spans broken between services.
- Large internal time segments lacking necessary measurement points.
- Inability to distinguish retry attempts from final outcomes.
- High-cardinality tags that do not aid decisions.
- Required error details trapped in unrecognized messages.

Add instrumentation for missing questions. Do not emit every possible span/tag to compensate for an undefined hypothesis.

Check overhead and data protection needs when expanding. Changing tracer/schema can shift statistics, so mark milestones and inform dependent consumers.

## 14. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Picking highest p95 while ignoring targets/baseline | Misprioritized scope | Compare impact, traffic, and endpoint requirements |
| Looking at one slow trace and generalizing to all requests | Conclusions beyond the dataset | Select multiple cases and proper statistics sources |
| Summing all child durations | Double-counting and wrong blocking path | Read nesting and parallelism |
| Treating unspanned intervals as CPU | Missing waits or instrumentation gaps | Use supplementary signals per hypothesis |
| Treating a long client span as proof the server is definitely slow | Overlooking pools, network, and retries | Check measurement boundaries and dependency side |
| Viewing only success latency | Hiding slow timeouts/errors | Read outcomes and dataset limits |
| Averaging per-host/per-minute p95 | Wrong overall percentile | Use distribution data and proper aggregations |
| Comparing versions with different traffic mixes | Confusing composition shifts with regressions | Group meaningfully and note limits |
| Checking only latency after a fix | Missing impact on errors/outcomes | Verify multiple signals against targets |

## 15. Lab exercise: analyzing a slow endpoint

In a lab environment or with authorized data:

1. Select a service/env and a resource with a normalized route.
2. Record latency, traffic, errors, baseline, and relevant targets.
3. Identify the statistics source and its limitations.
4. Compare a meaningful version/region/outcome dimension when supported by data.
5. Open a slow trace and an equivalent normal trace.
6. Sketch the main timeline, highlighting nesting/parallelism and unexplained segments.
7. Pick at most a few testable hypotheses and state what additional evidence is needed.
8. Use logs, dependency/runtime metrics, or suitable profiles to narrow down.
9. Describe a post-change verification check that still monitors traffic and errors.
10. Write a conclusion covering scope, supported mechanism, and remaining limitations.

This lesson is complete when you can go from a slow resource to an evidence-backed hypothesis and a way to verify results. Datadog APM links impact to execution paths, while accurately reading scope, sample size, timelines, and service outcomes keeps investigations from relying on a single latency number.
