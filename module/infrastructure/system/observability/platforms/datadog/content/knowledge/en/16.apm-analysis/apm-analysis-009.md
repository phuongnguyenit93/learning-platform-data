# Tracking Dependency Maps and Downstream Impact on Related Services

Checkout responds more slowly after the payment service's latency rises. A few minutes later, cart reads also slow down despite never calling payment. Requests may be holding shared threads or connection pools, retries may be amplifying load, or another factor may be affecting both. A dependency map helps identify which relationships to inspect, but it does not prove that propagation mechanism on its own.

A dependency map in Datadog APM represents relationships observed from telemetry for a given time range, environment, and corresponding filters. It helps move from a service showing symptoms to its callers, dependencies, and related resources.

This lesson guides you through reading the graph, distinguishing call direction from impact direction, and verifying with metrics and sample traces. Layout, node types, and signals on the map depend on product capabilities and collected data.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain which relationships nodes and edges represent on the map.
- Read upstream, downstream, and call direction without confusing the direction of impact spread.
- Distinguish the observed graph from the complete system architecture.
- Select a dependency edge to cross-check requests, errors, and latency.
- Evaluate retries, timeouts, queues, and shared resources in cascading impacts.
- Identify the group of potentially affected services without declaring all of them failing.
- Verify after changes that both the origin and downstream/upstream consequences have been resolved.

You should understand instrumentation, context propagation, and that request/error/duration metrics each have their own scope.

## 2. The map is a view derived from data

A node can be a service or a dependency entity recognized by the tool from data. With supported capabilities, some dependencies can be inferred from client-side spans even without full server instrumentation at the destination.

An edge typically represents an observed call or interaction relationship. Read the UI legend to know direction, grouping, and the type of data shown.

```mermaid
flowchart LR
    W[storefront] --> C[checkout-api]
    C --> P[payment-api]
    C --> I[inventory-api]
    C --> D[(orders database)]
    P --> G[Payment gateway]
    I --> S[(stock database)]
```

This diagram is a logical example. It is not output read from a real Datadog organization.

### A node does not guarantee observation from both sides

A database node may show that the application performs client operations against a recognized database. It does not prove all internal metrics, queries, or server state of that database are present.

An HTTP call with a client span also does not guarantee context was received and the server span on the other side exists in the data.

Read each edge according to evidence level; do not treat every arrow as a complete pair of observations across both systems.

## 3. Call direction differs from impact direction

In this lesson, arrow convention:

```text
A → B
A calls or uses B.
```

Relative to A:

- B is a downstream dependency of A.
- A is the upstream caller calling B.

If B slows down, A can slow down while waiting. Impact can travel against the call direction back toward callers that depend on A.

```text
Call direction:
storefront → checkout-api → payment-api.

One possible impact direction:
payment-api slow → checkout-api waits → storefront responds slowly.
```

The terms upstream/downstream may be used differently in some systems or processes. When sharing, write "caller" and "called service" explicitly if there is any risk of confusion.

### Not every edge transmits the same level of impact

Caches, fallbacks, circuit breakers, timeouts, or asynchronous execution can reduce or alter impact. A slow dependency does not automatically make every caller fail.

The graph shows paths worth checking, while outcome data and application design reveal actual impact.

## 4. Confirm scope before reading relationships

Record:

```text
Organization and site.
Environment.
Time range and timezone.
Selected service or group.
Version, region, or other filters if applicable.
Data type and map legend.
```

A full-day map may include relationships inactive during a 10-minute incident. A production map differs from staging even when service names match.

### A graph aggregating many requests is not a single trace

Suppose in the same window there are edges A→B and B→C. They could come from different requests or workflows.

Do not conclude a specific request traveled A→B→C solely from two edges appearing on the map. Open an appropriate trace to confirm that sample's execution path.

### The current map is not complete history

If a relationship no longer appears in a new window, there may be no matching traffic, missing data, or changed routing. Cross-check time and telemetry before saying a dependency was removed from the architecture.

## 5. An absent edge does not prove no dependency exists

Possibilities to consider:

- The operation is uninstrumented.
- Client or server library is not supported by integrations as used.
- Context was lost across HTTP, queues, or async boundaries.
- Data has not arrived yet or fell out of the viewed range.
- Sampling or data policies dropped relevant observations.
- Filters on service type, env, or source.
- Service names or target mappings are fragmented.
- No real calls occurred in that window.

The map does not replace an inventory or system design documentation. It is evidence of observed behavior to cross-check against other sources.

### Present edges also need context

A high-traffic edge can be normal behavior or abnormal retries. A new edge can come from a new feature, added instrumentation, or changed naming.

Do not assign "risk" solely from line thickness. Read metrics, scope, and service expectations.

## 6. From a service with symptoms, walk both directions

Suppose `checkout-api` sees P95 increase.

### Walk downstream

Inspect dependencies checkout calls:

- Which calls increased in duration or errors?
- Did the number of calls per request change?
- Are there retries, timeouts, or fallback branches?
- Are shared resources like databases, caches, or queues under pressure?

### Walk upstream

Inspect callers calling checkout:

- Which user journeys might be affected?
- Did any caller see dropped requests or increased errors?
- Does a caller time out before checkout finishes?
- Is a specific route or customer group (per authorized data scope) affected separately?

Downstream helps find where to inspect mechanisms. Upstream helps assess impact scope. Neither direction automatically proves root cause or total affected users.

## 7. Cross-check metrics on nodes and edges

| Perspective | Question | Limitation to keep in mind |
| --- | --- | --- |
| Service requests | How much work did the service receive or process per operation? | Does not automatically equal dependency call count |
| Edge traffic | How many interactions occurred per edge data? | May include retries or multiple calls per request |
| Caller errors | Did caller outcomes fail per instrumentation? | May differ from an error in one dependency attempt |
| Dependency errors | How did the call or target service record errors? | Know whether viewing client or server spans |
| Client-side duration | Duration of the call operation per client boundary | Not automatically CPU or pure server time |
| Server-side duration | Processing time instrumented at destination | May omit time prior to entering the server |

Read rate/count units, windows, and aggregations before comparing.

### One request can generate many calls

A handler might call inventory three times or make two payment retry attempts. Dependency calls exceeding requests do not automatically indicate duplicate collection.

Determine whether it is intended behavior, N+1 calls, retries, or duplicate instrumentation. Sample traces and code help distinguish them.

## 8. Two-sided durations do not subtract cleanly into network time

A client span can include pool wait, connection setup, sending the request, or reading the response per integration. The server span may start after part of that time.

Before taking the difference, check:

- Are these truly the same single call?
- Are there retries or intermediate proxies?
- What are the measurement boundaries on both sides?
- Is there streaming or prolonged body reading?
- Are context and clocks properly understood?
- Is instrumentation missing or filtered?

Unless confirmed, the difference is merely a clue about time outside the server span boundary, not accurately measured network latency.

A red node or long edge is not automatically the deepest root cause. It may be suffering impact from another service further downstream.

## 9. Retries can amplify load

Simple model:

```text
λ: incoming requests per second.
f: fraction of requests calling a dependency.
k: logical dependency calls per request in that group.
a: average attempts per logical call, including retries.

Dependency attempts per second ≈ λ × f × k × a.
```

Hypothetical example:

```text
Checkout receives 200 requests/second.
80% of requests call payment.
Each request in that group needs one logical call.
```

When average attempts are 1.1:

```text
200 × 0.8 × 1 × 1.1 = 176 attempts/second.
```

If attempts rise to 3:

```text
200 × 0.8 × 1 × 3 = 480 attempts/second.
```

Incoming requests stayed constant, yet the dependency receives far more attempts. This is a reasoning model, omitting backoff, cancellations, or routing conditions.

### What to verify

Use appropriate attempt data or sample traces; do not treat retained trace row counts as a certain total. Check retry policies, timeouts, and operation idempotency.

Do not reflexively increase retries when a dependency is already overloaded. It can worsen cascading impacts, depending on design.

## 10. Shared resources can spread impact outside direct call paths

Checkout has two routes:

```text
POST /orders → payment-api.
GET /cart → does not call payment-api.
```

If order creation requests hold shared threads or pools while waiting on payment, the cart-reading route can also slow down due to resource contention inside checkout.

A service-level map gives only part of the context. To check further, inspect:

- In-flight requests or queues.
- Thread pools and connection pools as measurable.
- Per-instance resource metrics.
- Traces for both resources.
- Timeouts and task cancellation handling.

Do not conclude `GET /cart` calls payment just because both degrade together. The mechanism may be shared resources, another dependency, or an unconfirmed factor.

## 11. Isolation mechanisms change how impact spreads

| Application mechanism | Question when reading impact |
| --- | --- |
| Timeout | How long does the caller wait, and does the target continue processing afterward? |
| Retry | Does it raise attempts and load; are there caps and backoff? |
| Circuit breaker | Does it stop calling under conditions, and what result does the caller return? |
| Fallback | Do users receive acceptable results or degraded data? |
| Cache | Does a changing hit rate increase dependency load? |
| Pool splitting or bulkhead | Is a failing branch isolated from other routes? |
| Async queue | How do target failures turn into backlogs or delayed completion? |

A mechanism's name does not prove it is configured or working properly. Check logs, metrics, and traces from the actual incident.

An open circuit breaker can reduce calls on an edge while business functionality remains degraded. Lower traffic on an edge is not automatically recovery.

## 12. Asynchronous processing and dependency maps

A producer can push work to a queue and respond, while a consumer processes later. The map may show messaging relationships depending on instrumentation and context capabilities.

Separate:

```text
API accepts request successfully.
Message is sent or accepted.
Queue wait time.
Consumer starts and finishes processing.
Final business outcome.
```

Low API duration does not rule out customers waiting a long time for the final outcome. A failing worker may not immediately fail the HTTP ingestion request.

Assess backlog, job age, and completion outcomes. Do not force every queue interaction into a synchronous HTTP chain and sum durations the same way.

If propagation across a queue is missing, graph relationships may be incomplete. Cross-check config and message metadata per supported mechanisms; do not manually stitch IDs together just to make the graph look connected.

## 13. Find the set of potentially affected services

One way to build a list:

1. Select the node or dependency showing anomalous signs.
2. Find direct callers within the data scope.
3. For each caller, check requests, errors, duration, and affected resources.
4. Continue to their callers if supporting evidence exists.
5. Evaluate shared resources and related async workflows.
6. Classify certainty level for each impact.

You can use a table:

| Service or journey | Relationship | Evidence status |
| --- | --- | --- |
| Checkout | Calls payment directly | Observed increased duration and timeouts in same request group |
| Storefront | Calls checkout | Need to confirm client-side experience and errors |
| Cart route | Shares resources inside checkout | Shows signs of slowing; mechanism under check |
| Notifications | Background workflow related to orders | No evidence of impact yet |

Distinguish "has a connecting path" from "confirmed impact." A reachable set on the graph is a candidate scope to inspect, not automatically the real blast radius.

## 14. Illustrative scenario: slow payment and cascading impact

Suppose metrics in the same window show:

- Checkout incoming requests are near baseline.
- Client duration calling payment rose clearly.
- Attempts per logical call increased per verified data.
- Checkout error rate and P95 increased.
- Some other routes inside checkout also slowed down.

### Step 1: confirm scope

Keep production, matching service/operation, time, and appropriate version. Confirm reporting source counts did not drop.

### Step 2: inspect the checkout→payment edge

Cross-check client spans with payment server data if available. Check whether errors are caller-side timeouts, error responses from payment, or another condition.

### Step 3: continue downstream of payment

If payment is waiting on a payment gateway, payment may be an affected intermediary. Do not stop at the payment node just because it was the first one colored anomalously.

### Step 4: assess upstream and shared resources

Check storefront and checkout resources. Inspect in-flight work, pools, or queues to test the hypothesis that callers are holding resources longer.

### Step 5: choose action based on evidence

Options like rollback, load shedding, adjusting configuration, or invoking designed recovery mechanisms must follow permissions and runbooks. Do not pick actions solely from node position on the map.

### Step 6: verify outcome

Inspect the dependency, checkout, callers, and related backlogs. Payment stopping errors while checkout still holds a backlog does not mean the impact has ended.

## 15. Before-and-after comparisons must preserve comparable topology

When comparing a rollout or recovery action, check:

```text
Same environment and service group.
Comparable window representative of traffic.
Same operation type or logical resource.
Versions and instance counts.
Error and duration definitions.
Telemetry source set.
Changes in instrumentation or naming.
```

A map with fewer nodes may result from merged service names, zero traffic, or missing data. More nodes may result from added coverage or dynamic identities, not the system suddenly growing more complex in one minute.

If changing service names or dependency recognition rules, record milestones to explain history. Old queries and monitors may not follow new names automatically.

## 16. Keep service and dependency identities stable

Issues that commonly make maps hard to read:

- Service names containing pod IDs or versions on every release.
- Dynamic destination hostnames interpreted as too many dependency identities.
- One system having multiple unmanaged aliases.
- Missing or inconsistent env tags.
- A sidecar accidentally tagged with the application service name.

Use stable logical service names alongside `env`, `version`, and proper metadata to separate slices. If dependency mapping is needed, use supported features and verify post-mapping meaning.

Do not collapse all databases or HTTP targets into a single node just to reduce clutter. Doing so can strip away the ability to tell which dependency is failing.

Cardinality must also be evaluated when those fields generate metrics. An ID useful inside a trace should not automatically become a tag on every custom metric.

## 17. User impact cannot be inferred solely from node count

A service with many callers may have a wide potential blast radius, yet actual impact still depends on:

- Share of requests actually using that feature.
- Whether the operation sits on a mandatory path.
- Caches, fallbacks, and error handling.
- Synchronous vs. asynchronous execution.
- User journey goals.
- Which resource groups or regions are actually affected.

A dependency with few callers serving critical payments may deserve high priority. A node with many edges failing only on a low-priority route should be evaluated by data and targets, not visuals alone.

When experience or business outcome data exists, cross-check to verify whether customers complete tasks. Backend success does not automatically cover every frontend component.

## 18. Reasoning errors to avoid

| Claim | Problem | Verification path |
| --- | --- | --- |
| Red node is the root cause | May be suffering downstream impact | Check traces and further dependencies |
| No edge so no calls exist | Coverage or scope may be missing | Cross-check instrumentation, code, and timeframe |
| Every reachable node is affected | Reachability is only potential relationship | Check actual outcomes for each group |
| Fewer calls means healthier | Circuit breaker, lost traffic, or broken telemetry | Inspect requests, outcomes, and freshness |
| Summing latencies across all edges equals request time | Ignores parallelism, retries, and differing boundaries | Read timelines and execution paths |
| Client errors equal server errors | Conditions on both sides can differ | Compare exact spans and contracts |
| Adding retries will restore stability | Can amplify load | Measure attempts, capacity, and policies |
| New map with fewer nodes means simpler architecture | Naming or data may have changed | Check identities and coverage |

## 19. Template for recording dependencies and impact

```text
Impact or investigation question:
Organization / site / env:
Time range and timezone:
Service / version / filters on map:

Edge direction convention:
Dependency under inspection:
Relationship evidence: client / server / inferred from data
Missing instrumentation or propagation:

Direct callers:
Potentially related services:
Services with confirmed impact:
Corresponding resource / request / error / duration:
Attempts and retries, if any:
Shared queues / pools / infrastructure:

Authorized sample traces or logs:
Hypotheses and conflicting evidence:
Action and verification criteria:
Outcomes at dependency, callers, and backlog:
Remaining limitations:
```

Do not place credentials, tokens, or unnecessary user payloads into reports. Use authorized reference IDs and record enough scope for others to reproduce.

## 20. Thinking exercise

A map shows A→B and B→C. A is slow, B has errors, and C has no server metrics. An investigator concludes every request to A goes through C, C has no errors because no metrics appear, and retries from A should be increased to fix it.

Answer:

1. Why do two aggregated edges fail to prove the path of every request to A?
2. What does lacking server metrics on C allow and not allow you to conclude?
3. What traces or data are needed to tell if B's errors relate to C?
4. How could increasing retries change load on B or C?
5. How do you determine which callers are actually impacted?
6. If another route on A is also slow without calling B, which shared mechanism needs checking?
7. When C recovers, which conditions must be checked before declaring the entire journey healthy?
8. How should timestamps, env, and coverage limitations be documented?

A satisfactory answer distinguishes observed topology, sample request paths, and proven impact.

## 21. Self-check

1. Is a dependency map a complete architecture map, or a data-driven graph within what scope?
2. How can call direction and impact propagation direction differ?
3. What server-side data does a recognized dependency node fail to automatically provide?
4. Why can a graph aggregating many requests not replace a concrete trace?
5. In what units should request count and dependency attempts be cross-checked?
6. How can retries, timeouts, and shared resources amplify impact?
7. How does asynchronous execution change reading time-based impact compared to synchronous HTTP?
8. Under what conditions does reachability differ from actual impact?
9. What evidence confirms both a dependency and its related services have recovered?

Answer using a concrete edge, caller, callee, and metrics within the same window. A dependency map is useful when it guides where to inspect and how to size impact scope, without replacing evidence of the incident's mechanism.
