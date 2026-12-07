# Using Profiles, Database, and Network to Verify Hypotheses

When a request is slow, traces help show which processing segment spent time. Yet a long database call segment does not clarify whether the application was computing, waiting for a connection, waiting for query execution, or waiting on network communication.

Profiles, Database Monitoring, and network telemetry add distinct perspectives. Their value lies in distinguishing competing explanations for the same service, entity, and time window.

This lesson uses a hypothetical scenario: `checkout-api` experiences increased order-creation latency. The team suspects CPU, database, or network. All service names, metrics, and pseudocode below are learning examples; no changes to a real system are requested.

## 1. Write Testable Hypotheses

A useful hypothesis has three parts:

```text
Suspected mechanism.
Signs that will be observed if the hypothesis is true.
Signs or tests that can weaken the hypothesis.
```

Example:

| Hypothesis | If true, we may see | Distinguishing evidence |
| --- | --- | --- |
| New code is CPU-intensive | CPU work rises along relevant code path | CPU profile and comparable workload |
| Query slow on server | Query metrics/waits shift | DBM matching exact query, host, and time |
| Network path issue | Matching connections show RTT/errors differing from baseline | Network flow matching client/server |
| App waiting for connections | Pending/borrow time and pool-wait stacks rise | Pool metrics, appropriate profile, trace boundaries |
| Runtime pause | Slow requests coincide with runtime activity | Timeline/profile and runtime metrics |

Do not just write “database error” or “network slow.” Those phrases lack a mechanism to choose verification data.

A good test should reduce the number of candidate hypotheses. If every outcome can be explained away as “the database has a problem,” the hypothesis is too broad.

## 2. Understand That Each Source Observes a Different Boundary

| Source | Primary observation unit | Can help with |
| --- | --- | --- |
| APM trace | Request and instrumented spans | Path, timing, and errors of an execution |
| Profile | Samples of stack/process activity in window | Code spending CPU, allocations, waits by profile type |
| DBM query metrics | Normalized queries per database | Trends in call counts, latency, total time |
| DBM query samples | Query snapshots at capture time | Specific cases, plans/waits where supported |
| Network telemetry | Connections/flows between client and server | RTT, retransmits, throughput, connection errors |
| App metrics | Defined counters/gauges/distributions | Queues, pools, requests, and runtime context |

Do not directly add times from different sources into a single total. They may differ in units, windows, sampling methods, and measured boundaries.

A one-minute process profile is not automatically the profile of a single chosen request. A database sample does not automatically represent every query in that minute. A network flow can carry many requests over the same connection.

Read the exact measurement boundary before joining sources.

## 3. Maintain a Shared Investigation Context

Initial context for the example:

```text
Service: checkout-api
Environment: prod
Region: region-a
Endpoint: order creation
Version: version being compared
Window: 14:00–14:20 UTC
Baseline: comparable window before fluctuation
Database: orders-db
Connection path: app → proxy if any → database
```

Attribute and component names must come from the real environment. Do not assume every service has a version tag or every proxy appears in traces.

When switching tools, check:

- Is the time range still fixed?
- Is the timezone consistent?
- Does the profile belong to the right process/host/pod?
- Does the query belong to the right database instance or replica?
- Does the network flow match the client → server direction?
- Is the workload comparable between baseline and error periods?

If you must expand scope, document why. For example: “Opened DBM for replica B because actual connections from affected pods go to that replica.”

## 4. Start from Symptoms and Span Boundaries

Before reading profiles or DBM, determine:

1. Which requests or cohorts are slow?
2. Which segment in the trace accounts for the time?
3. What does that span start and end around?
4. Are there uninstrumented gaps?
5. Are there parallel branches, retries, or child tasks?

A database access segment may or may not include:

```text
Acquire connection.
Establish or reuse connection.
Wait and send query.
Server execution.
Receive data.
Decode/map results.
Return connection.
```

Exact scope depends on instrumentation and driver. Do not automatically assign all of the above to any span named “database.”

If a span wraps only the `execute` call, pool wait time beforehand may sit outside the span. If the team created a parent span around the entire data operation, it may include pool wait time.

This is why you need to read span boundaries or instrumentation code before interpreting durations.

## 5. Choose the Profile Type Matching the Question

Profile types depend on language and version. Datadog distinguishes CPU time, wall time, allocations, live heap, and others per supported runtime. CPU describes time running on CPU; wall time includes both execution and waiting. [Profile Types](https://docs.datadoghq.com/profiler/profile_types/).

Conceptual selection table:

| Question | Profile to examine if available |
| --- | --- |
| Which method consumes CPU? | CPU |
| On which stack are requests waiting? | Wall time / appropriate timeline |
| Which method allocates heavily? | Allocation / allocated memory |
| Which objects survive GC? | Live heap or equivalent type |
| Is there lock contention? | Lock/block/wait profile per runtime |
| Does the runtime have disruptive pauses? | Supported timeline and runtime signals |

Not seeing a method in a CPU profile does not prove it is unrelated to latency. The method could be spending time waiting.

High allocation does not by itself prove a memory leak. Objects may be created rapidly and released. Lifecycle and live-memory data are needed to test a leak hypothesis.

Do not assume every profile type is available on every OS, SDK, and language. When a source is missing, record the limitation instead of inferring a negative result.

## 6. Read Flame Graphs with the Right Semantics

In Datadog Profiles, you can filter by service, env, version, and host. Flame graphs display aggregated stacks; in a CPU profile, frame width reflects the share of CPU consumed. The top list's self time excludes time spent in child calls. [Profile Visualizations](https://docs.datadoghq.com/profiler/profile_visualizations/).

When reading:

- Identify profile type and unit first.
- Check the time range and processes being aggregated.
- Distinguish inclusive cost from self cost.
- Expand stacks to understand child methods.
- Cross-check with relevant workload and requests.

A wide parent frame may be wide because it encompasses expensive child code. Do not add the percentages of a parent frame and all its child frames to invent a “new total CPU.”

An aggregated flame graph is not a left-to-right timeline of individual calls. Stacks may be merged across many timestamps and operations within the profile window.

If you need to know whether a runtime event coincided with a slow request, use a timeline or time-aligned source where supported.

## 7. Connect Traces with Profiles When Conditions Are Met

Datadog can link APM spans to profiling data for processes with compatible tracing and profiling enabled; you can open Profiles from span details. Specific prerequisites vary by language and platform. [Investigate Slow Traces or Endpoints](https://docs.datadoghq.com/profiler/connect_traces_and_profiles/).

Verification flow:

1. Pick a trace in the slow cohort.
2. Confirm the involved span and process.
3. Open the linked profile/timeline if available.
4. Select the data type answering the question.
5. Compare against a healthy request or healthy window.
6. Note unlinked portions or missing samples.

A CPU hotspot in a process does not automatically belong to the viewed request if that process concurrently runs batch or background tasks.

If span-level linkage is absent, you can still use a profile for the same process and window to support a hypothesis, but describe it as scoped correlation rather than exact attribution to individual requests.

## 8. Compare Profiles Under Comparable Workloads

Datadog supports comparing profiles or profile aggregations across different intervals and tag sets. Documentation recommends comparable workloads for meaningful comparisons. [Compare Profiles](https://docs.datadoghq.com/profiler/compare_profiles/).

Example:

```text
Baseline:
10,000 requests in window.
Similar endpoint mix.
Processes running version A.

Suspected window:
10,200 requests in window.
Nearly identical endpoint mix.
Processes running version B.
```

If total CPU rises alongside rising traffic, normalize or slice before claiming “each request costs more CPU.”

A common pitfall:

```text
Method serialize used 50% of CPU before.
Method serialize uses 70% of CPU after.
```

Its share rising may happen because another method dropped. Inspect absolute numbers, workload, and how the current view normalizes values.

Similarly, per-process allocations must be read alongside work volume. Never use an idle window as a direct baseline for a peak window.

## 9. Use DBM to Separate Query Volume, Latency, and Total Load

Datadog Query Metrics presents normalized query performance filterable/groupable by source and tags. Columns include Requests, Average latency, Total time, and database-specific metrics. `query_signature` identifies normalized queries instead of relying on potentially truncated query tag strings. [Exploring Query Metrics](https://docs.datadoghq.com/database_monitoring/query_metrics/).

Three distinct questions:

| Metric | Question |
| --- | --- |
| Query count | Is the app calling it more often? |
| Latency per query | Is each execution slower? |
| Total time | How much work/load does the query contribute? |

Hypothetical example in an interval:

| Query | Calls | Average duration | Approximate total time |
| --- | ---: | ---: | ---: |
| Q1 | 10,000 | 100 ms | 1,000 s |
| Q2 | 100 | 3 s | 300 s |

Q2 is slower per call; Q1 has greater total time. Priority depends on the question: reducing tail latency for a specific request or reducing overall database load.

Total query time can exceed the wall-clock duration of the window when concurrent execution occurs. Do not treat that as bad data.

Do not compare average query latency with request p95 as though they were the same statistic.

## 10. Use Query Samples for Specific Cases

Query Samples are snapshots of running or recently finished queries; they do not necessarily represent all queries. You can inspect details, duration, and explain plans where supported. Plan cost is an internal unit for comparing plans, not execution time in milliseconds. [Exploring Query Samples](https://docs.datadoghq.com/database_monitoring/query_samples/).

A sample is useful when:

- It belongs to the right database/host.
- It falls inside the symptom window.
- It has the matching query identity.
- It includes relevant wait or plan details.
- It can be compared against a normal baseline.

Not finding a query in samples does not prove it never ran. It may be brief, infrequent, or missed by collection snapshots at that moment.

Do not pick the slowest sample and treat it as average duration. Keep samples distinct from aggregated metrics.

When reading plans, avoid inferring “cost 100 means 100 ms.” Plan cost changes must be reviewed alongside rows, plan structure, actual timing, and data conditions.

## 11. Inspect Waits, Blocking, and Connections per Specific Database

Database slowness can stem from multiple mechanisms:

```text
Query consumes heavy CPU.
Query reads large data from storage.
Query waits on locks.
Transaction holds resources for a long time.
Connection count or workload causes contention.
Replica or infrastructure has issues.
```

Datadog Databases view supports inspecting hosts/clusters and items like active connections, top queries, and blocking queries for supported databases. [Exploring Database Hosts](https://docs.datadoghq.com/database_monitoring/database_hosts/).

Cross-check each hypothesis:

| Hypothesis | Evidence to look for |
| --- | --- |
| Lock contention | Waiting queries, blocking objects, and timestamps |
| Poor query plan | Plan/rows and execution differing from baseline |
| Increased load | Call counts, total query time, and resources |
| Connection pressure | Connection states and relevant limits |
| Storage bottleneck | Query waits alongside matching IO metrics |
| Replica differences | Exact instance the client actually uses |

Do not use low database CPU to rule out all database problems. Queries could be waiting on locks or IO.

Also do not treat high connection counts as a guaranteed cause. Connections might be numerous yet idle; check states, limits, and workload.

## 12. Link DBM with APM to Preserve Query Identity

Datadog supports DBM–APM correlation by propagating information from applications to databases depending on mode and compatibility. Service mode provides service context; full mode can support individual trace investigations per integration. Both APM and DBM must be configured accordingly. [Correlate DBM and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Do not assume enabling APM automatically links every query with DBM.

When a link exists:

1. Open the trace's database span.
2. Confirm the involved query/instance.
3. Pivot to the corresponding DBM data.
4. Preserve time window and scope.
5. Read both metrics and appropriate samples.
6. Record linkage level: service-level or specific trace/query.

When no link exists, use query signature, instance, and timing as supporting context, but never merge two records just because their SQL text looks similar.

Propagation can inject information into database context per documented mechanisms. When setting it up, choose a mode fitting environment permissions and data policies; do not modify production configs when you only need to read evidence.

## 13. Read Network Telemetry by Exact Client and Server Pair

Network Analytics can filter/group traffic by client and server tags. The client initiates the connection; the server responds. Metrics like RTT and retransmits are read on the selected flow. [Network Analytics](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/).

In the example:

```text
Client: checkout-api pod handling the slow cohort.
Server: proxy or database instance actually receiving the connection.
Time range: same window as traces and DBM.
```

If a proxy sits between the app and database, flows from the app may terminate at the proxy. Do not treat that as covering the entire path to the database.

With NAT, service meshes, or multiple hops, understand where source/destination identities are observed. A network row grouped by service may aggregate many connections.

Do not inspect cluster-wide network metrics and conclude the `checkout-api → orders-db` pair is healthy. Narrow to the exact pair and direction involved.

## 14. TCP RTT Is Not Request Latency

In Datadog, TCP Latency is described as smoothed round-trip time between a sent frame and its acknowledgement. TCP retransmits count detected retransmissions; they do not directly equal failed application request rate. [Network metric definitions](https://docs.datadoghq.com/network_monitoring/cloud_network_monitoring/network_analytics/#metrics).

A request may involve:

```text
DNS
→ connection establishment
→ TLS or auth if applicable
→ multiple send/receive turns
→ server processing
→ transferring results
→ client decoding
```

Do not take request duration minus one RTT value and call the remainder “server time.” One request can involve multiple round trips, connection reuse, or large payloads.

Similarly, database query duration on client and server have different measurement boundaries. Do not subtract server average from client p95 to compute network latency.

A stable RTT weakens a specific hypothesis about elevated TCP latency on the observed flow. It does not rule out DNS issues, new connection setup, proxies, TLS, payload size, or unmonitored network hops.

## 15. Use Multiple Network Signals to Distinguish Mechanisms

| Observation | Next question |
| --- | --- |
| RTT rises with slow cohort | Same client/server pair and zone? |
| Retransmits rise | Did traffic volume, observation point, or connection errors change? |
| Connection errors rise | Is the target accepting connections and is routing right? |
| Throughput rises | Did payload size or data volume change? |
| Many new connections | Did pooling/reuse or a deployment change? |
| No flows to target | Did queries not run, wrong scope, or missing coverage? |

Do not infer a physical hardware cause from one metric. Retransmits indicate a transport phenomenon needing further investigation, not automatically which device or policy caused it.

Do not divide retransmits by request count and call that packet loss rate. Units differ and one request can span many packets.

When comparing against baseline, keep traffic and connection patterns roughly comparable. A window with few long-lived connections differs from one with many short-lived connections even at similar request counts.

## 16. Check DNS When Failures Happen Before the Query

DNS Monitoring in CNM provides query rate, response time, errors, and client–DNS server relationships based on collected data. Specific Agent/CNM prerequisites apply. [DNS Monitoring](https://docs.datadoghq.com/network_monitoring/dns/).

One investigation branch:

```text
Application reports failure to resolve hostname.
DBM sees no corresponding query.
Network to database shows no expected new connections.
```

That suggests checking steps before query execution, such as resolution or connection setup. It is not enough to declare the entire database healthy; it only indicates those specific queries may not have reached the server.

When inspecting DNS, verify:

- Affected client.
- Queried domain name.
- DNS server used.
- Observed error or timeout type.
- Timing and coverage.
- Whether the client uses caching or a separate resolver mechanism.

A DNS failure can impact multiple dependencies simultaneously. Yet failure on one domain should not be generalized to “the whole network is broken” if other paths work fine.

Do not use another host's DNS metrics to explain the request under investigation without confirming the resolver path.

## 17. Main Scenario: Long Database Span, Actually Waiting in the Application

Initial hypothetical data:

```text
Order-creation endpoint has p95 around 2.4 seconds, previously ~300 ms.
Request volume is near baseline.
An app-created parent span for data operations accounts for ~2.1 seconds.
Process CPU did not rise noticeably when comparing similar workloads.
```

The parent span in the example is defined to wrap connection acquisition, query execution, and result mapping. This is not an assumption about every automatic database span.

Four hypotheses:

| Code | Hypothesis |
| --- | --- |
| H1 | New method consumes heavy CPU |
| H2 | Query on database server is slow |
| H3 | TCP path to database is slow |
| H4 | Requests wait for a connection before querying |

Looking only at the 2.1-second parent span makes H2 and H3 look plausible. Additional sources are needed to distinguish them.

## 18. Cross-Check Profiles in the Scenario

Hypothetical observations:

- CPU profile does not show enough CPU growth on the handling path to explain the slowdown.
- Appropriate wall-time/timeline shows waiting on the connection-acquisition path.
- Pool metrics report active connections hitting the limit of 20.
- Pending requests waiting on the pool rose in the same window.

Interpretation:

> Current evidence makes H4 the priority. H1 is not supported within the selected process/profile scope.

Do not write “CPU is completely unrelated.” Profiles have coverage and sampling limits; processes can also suffer scheduling delays or resource throttling requiring separate checks.

To tie this to requests, the team adds or uses existing instrumentation for connection acquisition time. In an illustrative trace:

| Instrumented segment in example | Duration |
| --- | ---: |
| Acquire connection | 1.85 s |
| Driver executes query | 90 ms |
| Mapping / remaining identified segments | ~160 ms |
| Data-operation parent span | ~2.1 s |

The table may only be summed across confirmed sequential segments in the example. Do not apply this addition to spans with overlap or different parent/child boundaries.

The numbers show most of this segment's time occurred before the query. That is much stronger distinguishing evidence than a single long parent span standing alone.

## 19. Cross-Check DBM in the Scenario

The team selects the exact query and instance used by the request. Illustrative data:

```text
Query metrics show no latency increase commensurate with the requests.
Observed related samples show server time in the tens of milliseconds.
No blocking seen matching the requests waiting on the pool.
```

How to record:

> No evidence that server-side query execution explains the 1.85-second wait before acquiring a connection. H2 is deprioritized for this cohort; retain scope and limitations of query metrics/samples.

Do not infer the database has no other issues. DBM may only display a subset of queries or the selected instance.

If query metrics rise due to higher call count while latency per query stays flat, that is a workload change, not the same conclusion as “each query got slower.”

Also do not take an 80 ms sample and subtract it from a 90 ms driver span to declare 10 ms is network. Boundaries, samples, and timestamps may not align to that precision.

## 20. Cross-Check Network in the Scenario

The team selects flows from affected pods to the right destination database/proxy.

Illustrative observations:

```text
TCP RTT on the selected flow is near baseline.
No commensurate rise in retransmits or connection errors in available data.
Data volume did not change significantly for the comparison cohort.
```

How to record:

> H3 regarding increased TCP latency on the observed flow is currently unsupported. This aligns with requests waiting on a local resource before sending queries.

Limitations still to state clearly:

- Have not ruled out all DNS or new-connection issues.
- Have not evaluated network paths outside this flow.
- Zero errors in aggregates does not prove every packet was fine.
- Have not evaluated the payment path if only the database path was checked.

Do not generalize the conclusion to the entire organization's network.

## 21. Find Why Connections Are Held Long

H4 is supported, yet “pool full” can still be an intermediate symptom.

Questions to ask:

- Is there a connection leak?
- Does a transaction hold a connection while waiting on another API?
- Did traffic grow beyond pool design?
- Did a specific query or transaction stretch out?
- Did pool configuration change?
- Are connections returned when exceptions occur?
- Does a background task share the pool?

In the example, another trace and code inspection show a transaction holds a connection while waiting on `payment-api`. This is new evidence and must be recorded separately.

The strengthened hypothesis chain:

```text
Connection held while waiting on external call
→ connection hold duration rises
→ available connections drop
→ new requests wait on pool
→ data-operation parent and request latency rise
```

Each arrow needs data or a mechanism check. Seeing a full pool alone is not enough to prove a connection leak.

Increasing pool size may temporarily reduce waiting under some conditions while also increasing load on the database. Do not pick that change just because a gauge hit its ceiling without understanding the mechanism and dependency capacity.

Fixing transaction lifecycles or connection usage must preserve business requirements and data consistency per system design.

## 22. Evidence Matrix After Investigation

| Hypothesis | Supporting evidence | Weakening evidence or limitations | Next step |
| --- | --- | --- | --- |
| H1: Higher CPU work | No clear signs | Similar CPU/profiles, coverage limits remain | Keep monitoring if workload changes |
| H2: Slow server query | Long data segment in parent span | Query execution does not explain pre-query pool wait | Check other queries/transactions if needed |
| H3: Slow TCP to DB | No signs on selected flow | RTT/errors near baseline; does not cover all mechanisms | Expand only if specific signs emerge |
| H4: Pool wait | Acquisition timing, wall profile, pending pool | Need to find why connections are held | Inspect transaction/lifecycle |
| Cause of held connection | Code and trace show external API wait inside lifecycle | Need to confirm prevalence | Compare multiple requests and post-fix behavior |

The matrix helps recipients understand why investigation direction shifted. It also prevents a hypothesis from being treated as permanently disproven just because no evidence was seen in one window.

Use statuses like “supported,” “deprioritized,” “no data yet,” and “indistinguishable.” Do not assign arbitrary confidence percentages without a method to compute them.

## 23. Alternate Scenario: A Genuine CPU Hotspot

Suppose different data shows:

```text
Requests are slow in internal processing segments.
CPU work rose under comparable workload.
CPU profile shows a hotspot in a data transformation step.
Related DB query latency and network flows are near baseline.
```

This chain supports a CPU-bound hypothesis rather than pool waiting.

Distinguishing steps:

1. Confirm the hotspot belongs to the investigated endpoint/cohort.
2. Compare call counts and input data sizes.
3. Inspect algorithm or loop changes.
4. Separate self cost from child-call cost.
5. Verify work can be reduced while preserving correct output.
6. Measure CPU, latency, and throughput after the change.

Do not optimize a method solely because it tops the profile. A frequently called method may rank first due to high volume and still be essential. Weigh cost per task, latency goals, and changeability.

Also do not exclude the rest of the application outside the hotspot if the profile represents only one process in the fleet.

## 24. Alternate Scenario: Stronger Evidence for Database Wait or Network

For database waits:

```text
Driver/query span is slow.
DBM for exact query/instance shows matching waits or blocking.
Client profile shows waiting for results.
Network flows show no commensurate change in inspected scope.
```

Priority direction is query/transaction/server mechanisms, backed by specific blocking or wait evidence.

For network:

```text
Slow requests concentrate on a specific source/destination pair or zone.
Server-side query execution did not change proportionally.
Network RTT or connection errors rose on that exact flow.
Requests taking other paths behave better.
```

Priority direction is the connection path, routing, or components along that path. Location/mechanism still must be pinpointed; do not blame a specific device from aggregate data alone.

In both scenarios, look for a suitable control cohort. A healthy region or unaffected version helps differentiate, while accounting for load and topology differences.

## 25. Read Negative Evidence According to Coverage

“Not seen” can mean many things:

| Observation | Must not automatically conclude |
| --- | --- |
| No relevant profile | Requests have no CPU/wait issues |
| Query absent from samples | Query never ran |
| No network errors seen | Entire network path has no issues |
| No DBM–trace link | The two sources are definitely unrelated |
| Average CPU is normal | Every thread/core is unconstrained |
| No new DNS queries | DNS is uninvolved, regardless of cache/path |
| Profile lacks expected frame | Method never runs in any request |

Before using a result to rule out a hypothesis, check:

- Is the source enabled and producing fresh data?
- Does the window contain the requests?
- Were the right process/instance/flow selected?
- Does that profile type measure that condition?
- Could sampling and aggregation miss brief events?
- Are there tag or topology gaps?
- Does an independent source confirm the same conclusion?

A negative result with clear scope still has value. Simply avoid stretching it beyond the data.

## 26. Verify After Changes Using Both Mechanism and User Outcomes

If the team applies a change per permissions and runbooks, verify two layers:

| Layer | Example check |
| --- | --- |
| Mechanism | Pool wait drops, blocking drops, CPU work drops, or flow errors improve |
| Outcome | Request latency/errors and business tasks meet criteria |

For the pool-waiting scenario:

1. Confirm the change took effect on the right version and scope.
2. Compare workload and request mix.
3. Inspect connection hold and acquisition times.
4. Inspect pending pool queue and active connections.
5. Cross-check query latency and network to catch new side effects.
6. Check request latency, errors, and business outcomes.
7. Monitor long enough to cover conditions that previously triggered failures.

If pool wait dropped because traffic vanished, recovery is not proven. If CPU dropped because required processing was skipped, the goal is not met.

Do not claim increasing timeouts fixed the cause when requests still wait just as long. It may alter the error symptom and must be described according to its actual effect.

Keep windows, sources, and limitations in post-change notes so others can compare again.

## 27. Save an Investigation Record Ready for Handoff

Suggested template:

```text
Symptom:
Endpoint/cohort and timing.

Scope:
Service, env, version, process/pod, database, and flow.

Initial hypotheses:
CPU / query / network / pool or other mechanisms.

Evidence:
- Traces and span boundaries.
- Profile type, window, and workload.
- DBM query identity/instance and metrics/samples.
- Network client/server and metrics read.

Results:
Which hypotheses are supported, deprioritized, or indistinguishable.

Confirmed mechanism:
Steps with direct evidence vs inferences clearly marked.

Actions:
Which procedures were executed, in which scope, if any.

Verification:
Mechanism telemetry and user outcome post-change.

Limitations:
Missing sources, sampling, topology, or uninspected groups.

Next steps:
Owners and questions to resolve.
```

A profile link should note type and observation. A query link should point to exact signature/instance. A network link should state exact client/server and time range.

Do not paste sensitive query parameters or full request payloads into notes just to add detail. Pick identifiers and data necessary for the question.

## 28. Exercise: Test Three Hypotheses

Use a service or learning data you are permitted to observe. Generating real load or modifying a real database is not required to run the scenario.

### Step 1: Pick a Slow Request or Cohort

Record service, endpoint, version, region, and window. Read span boundaries.

### Step 2: Formulate at Least Three Hypotheses

Choose CPU, database, network, or app resource waiting. Each hypothesis needs one supporting sign and one distinguishing check.

### Step 3: Inspect the Right Profile

Record type, process, time, workload, and limitations. If the needed profile type is unavailable, state what cannot be answered.

### Step 4: Inspect the Database

Select the right instance/query. Distinguish metrics from samples, averages from outliers, and server time from client time.

### Step 5: Inspect the Network

Select the right client/server pair. Read RTT, retransmits, or errors per semantics; note uncovered hops/proxies.

### Step 6: Build an Evidence Matrix

State outcomes for each hypothesis. You do not need to force one final cause if data does not yet distinguish them.

### Step 7: Propose the Next Step

Pick the check most likely to reduce uncertainty. If proposing a change, describe target, required permissions, and verification criteria per team workflow.

The exercise deliverable is an evidence matrix with data links and an explanatory chain with clear limits. How many tools were opened is not the completion criterion.

## 29. Common Misleading Inferences

| Inference | Correction |
| --- | --- |
| “Long DB span means database server is slow” | Check boundaries, pool wait, and query data |
| “CPU profile has no hotspot so requests aren't waiting” | Pick a profile type that measures waiting |
| “Wide parent frame plus child frames equals total cost” | Separate inclusive and self cost |
| “Process profile belongs to every request” | Check linkage and concurrent workloads |
| “Slowest query creates the heaviest load” | Inspect both call count and total time |
| “Plan cost is milliseconds” | Check units and compare against actual time |
| “No sample means query never ran” | Account for snapshot limits and metric sources |
| “Client duration minus server average is network” | Do not subtract across different boundaries and distributions |
| “RTT equals HTTP/SQL request duration” | Distinguish TCP from application layer |
| “Retransmits/requests is packet loss rate” | Keep units and denominators accurate |
| “Pool full means just increase the pool” | Find why connections are held and check dependency capacity |
| “No network errors seen rules out entire network” | Record exact flow, window, and coverage |
| “Action succeeded means requests recovered” | Verify both mechanism and user outcomes |

Profiles, database monitoring, and network telemetry deliver value when they answer different questions within the same hypothesis. Keeping entity, time, and measurement boundaries intact takes a team from “there is a slow segment” to a testable explanation, and then to verifying results after remediation.
