# Reading Topology, Pathways, Throughput, and Payload Size

A pipeline may keep ingesting many messages while one processing branch has stopped emitting downstream data. Another pipeline may keep message counts steady while byte volume climbs due to larger payloads. Looking only at a map or a single throughput number makes it easy to miss where data changed direction, got held up, or put pressure on brokers and consumers.

This lesson in the **Data Flow** chapter uses Datadog Data Streams Monitoring (DSM) to read topology, select pathways, and analyze throughput and payload size. The focus is on what numbers mean and the scope of each measurement. Services, topics, routes, and figures here are constructed examples, not data collected from a real system.

## 1. Four Concepts to Read Together

| Concept | Question answered | What it does not guarantee |
| --- | --- | --- |
| Topology | Which components and data relationships are observed? | That this is the full architecture or every event |
| Pathway | Which sequence does tracked data follow within the chosen scope? | That every visible line is one unique event |
| Throughput | How many operations/messages or bytes cross a boundary over time? | That business processing succeeded for each message |
| Payload size | How are measured message sizes distributed? | That these are total network bytes or billing figures |

DSM provides topology to observe producer/consumer and queue dependencies, alongside views into data-stream health. Start with the environment, time range, and pipeline under investigation instead of scanning a whole-system map and picking the thickest edge. [Datadog: Data Streams Monitoring](https://docs.datadoghq.com/data_streams/).

One system operation can emit multiple messages; one message can be processed by multiple branches. Keep **business events**, **send/receive operations**, and **telemetry observations** distinct in every calculation.

## 2. Verify Instrumentation Scope

Before drawing conclusions from topology, verify the supported combination of language, client library, transport, tracer, and Agent. Having broker metrics does not mean producers and consumers have DSM checkpoints and propagation.

Keep a brief record:

```text
Environment and time window:
Instrumented producers/consumers:
Broker, cluster, topic/queue, and subscription/consumer group:
Intermediate bridge/connector or HTTP/gRPC hops if any:
Verified features/metrics:
Uninstrumented or unsupported segments:
```

DSM context must travel with the message to link observation points. With manual instrumentation, produce/consume checkpoints have distinct roles and must sit at the right boundaries. Do not record duplicate checkpoints when an integration already handles them automatically. [Datadog: Manual DSM instrumentation](https://docs.datadoghq.com/data_streams/manual_instrumentation/).

A missing node may reflect zero traffic in the window, missing collection, scope filters, or support characteristics—it does not prove the service was deleted. An edge appearing also does not prove every message on that edge was processed correctly.

## 3. Use a Hypothetical Pipeline as a Mental Map

```mermaid
flowchart LR
    A[orders-api] --> Q1[orders.created]
    Q1 --> B[enricher]
    B --> Q2[orders.enriched]
    Q2 --> C[billing-worker]
    Q2 --> D[analytics-worker]
    B --> QR[orders.retry if any]
    QR --> B
```

In this example, `orders-api` emits to the first topic. `enricher` processes and emits to the next topic; `billing-worker` and `analytics-worker` are two branches with different purposes. Retry is a path requiring its own contract, not a route all errors automatically take.

An observation map may group multiple replicas of the same service into one node. Edges represent collected telemetry within scope, not physical switch paths, partition counts, or schema definitions.

When reading a real map, verify whether a node represents a service, queue, connector, or another grouping. If topic names repeat across two clusters, preserve cluster/region/account context to avoid merging two independent pipelines.

## 4. Read Topology from Ingress Boundary to Verifiable Outcome

Identify the input the business cares about and follow each downstream relationship. Note where data is newly generated, filtered, transformed, aggregated, or branched. Use that structure to know which throughputs should match and which should not.

A hypothetical contract table:

| Step | Expected behavior | Effect when comparing counts |
| --- | --- | --- |
| `orders-api` produce | One message per accepted event | Reconcile against client send results |
| `enricher` consume | Redeliveries may occur | Consume attempts can exceed unique events |
| `enricher` transform | Drops ineligible events per contract | Output can be lower than valid received input |
| `billing` consume | Processes one branch | Does not represent the analytics branch |
| `analytics` consume | Independent fan-out | Sum of both branches is not new events |

Do not enforce a rule that "every edge must have the same message count." Write expectations from the actual design and compare against evidence. Until you know the transform/filter contract, a count mismatch is simply a question to clarify.

## 5. Pathways Prevent Mixing Data Sources

Two sources can both flow through `enricher` to `billing` while having very different profiles. One path is a synchronous API emitting events; the other is a batch import. Aggregate topology shows overall relationships, whereas selecting a pathway isolates a specific data chain.

Extended example:

```text
orders-api -> orders.created -> enricher -> orders.enriched -> billing
batch-import -> orders.created -> enricher -> orders.enriched -> billing
```

Filtering only on service `billing` blends both sources together. Larger payloads or higher latency could come from a shift in batch share rather than API events slowing down.

In DSM, tags such as pathway describe service sequences; detailed pathways may include queues per product definitions. Use real observed values and supported filters rather than manually concatenating chain names and assuming matching metrics exist. [Datadog: Metrics and Tags](https://docs.datadoghq.com/data_streams/metrics_and_tags/).

A pathway is an instrumentation-linked view, not a replacement for business correlation IDs when tracking every outcome of a specific event. When investigating an individual case, combine with logs, traces, or business state carrying the right IDs.

## 6. Choose Start/End and Boundary Types Deliberately

On path A→queue→B→queue→C, asking "from origin A to C" differs from "just segment B to C." In DSM metrics, `full` ties to the tracked data origin; `edge` describes a producer–consumer hop; `internal` tracks processing from consume to the next produce. [Datadog: pathway_type definitions](https://docs.datadoghq.com/data_streams/metrics_and_tags/#data_streamslatency).

If data actually originates at A, filtering `full` with start B does not turn the metric into B→C-only duration. Choose scope and type carefully per data and UI semantics.

Do not substitute latency for throughput. Sharing `start`/`end` tags does not prove every metric shares the exact same observation set across all pathway types. Inspect metadata and generated queries from your view before building custom widgets.

When a pathway breaks or includes approximation due to instrumentation/transport limits, state that in your report. Never visually join two paths from different sources and treat the combined end-to-end measurement as complete.

## 7. Lock Filters and Time Windows Before Comparing

Record environment, time range, cluster/queue, service, and direction. Confirm topic/consumer group where the transport has them. Two tables sharing a topic name in different groups or environments do not reflect the same dataset.

Over a short window, downstream endpoints may not have received all telemetry yet. Widening the window brings in more data, not proof that the latest events finished. Note the observation timestamp when investigating a live fluctuation.

Compare rate to rate, or count/volume across equal windows. If one view shows a time average and another shows a sum, do not subtract them directly to claim message loss.

When switching from topology to a side panel, check whether filters stay intact. A default service summary panel can be broader than the pathway just selected; an overly narrow filter can hide untagged branches from the story.

## 8. Throughput Needs Units and Measurement Points

Throughput can be expressed as messages/second or bytes/second. Operations over an interval are count; byte totals over an interval are volume. State clearly which one you are reading before commenting on rises or drops.

```text
Message rate = matching message observations / time
Byte rate    = total measured bytes at the matching boundary / time
```

These formulas only make sense when you know whether one observation represents a message, an attempt, or a batch in that integration. Do not equate producer HTTP request counts with message counts when applications filter, batch, or fan out.

Produce, consume, ack/settle, and business completion are different boundaries. A consumer receiving a message does not prove a transaction committed or side effects succeeded. Use business outcome signals when that is your monitoring target.

Similarly, a broker accepting a send differs from every subscription having consumed it. Never use rising ingress throughput to claim the entire pipeline is completing more work.

## 9. Read Inbound and Outbound Around a Service

Select `enricher` in topology and inspect inbound and outbound over the same window and metric. Identify which sources contribute to inbound totals and where outbound goes; DSM provides a Throughput view supporting neighbor inspection around services and queues. [Datadog: Explore Data Streams Monitoring](https://docs.datadoghq.com/data_streams/).

Suppose the business assumption is one input produces one output after processing, with no filtering or retries. If inbound rises while outbound stays flat over a steady interval, a bottleneck, error, or backlog may exist. Over a short window, however, outbound may still reflect inbound from the preceding window.

When a service writes to multiple destinations, break out each destination before summing. A message sent to both billing and analytics makes total outbound double inbound by design.

Check logs/errors and pending work to distinguish slowness from data loss. Equal inbound and outbound throughput also does not guarantee valid contents, correct ordering, or absence of duplicates masking missing messages.

## 10. Backlog Can Only Be Inferred When Both Sides Share Semantics

Simple model under stable contract conditions:

```text
Backlog change rate ≈ ingress rate - rate of completions removed from backlog
```

For example, a lab queue receives 1,200 messages/second and completes processing 1,000 messages/second steadily for one minute with no other factors. Backlog can grow by about 12,000 messages under that model.

Do not replace "completions removed from backlog" with raw consume attempts if messages can be redelivered. Expiry, DLQs, filtering, compaction, deletion, or transport commit rules all require adjusting the calculation.

Use proper broker lag or queue metrics to verify real backlog. DSM throughput supplies source/destination context, yet it does not replace all broker definitions of offsets, visibility, or acknowledgments.

If consumer throughput rises while backlog still grows, ingress may simply be growing faster. If backlog drops because messages expired or moved to a DLQ, that is not evidence that business processing recovered.

## 11. Fan-Out, Fan-In, and Retries Create Legitimate Count Differences

| Processing pattern | What you may observe | Interpretation to avoid |
| --- | --- | --- |
| Fan-out to two branches | Sum of consumes across branches exceeds source produces | Calling the increase duplicate bugs |
| Fan-in / aggregating inputs | Fewer outputs than inputs | Calling every difference message loss |
| Contract-based filtering | Some inputs emit no output | Forcing output to equal input to make charts look neat |
| Retries / redeliveries | Multiple attempts per event | Calling attempts new user demand |
| Replay / backfill | Throughput rises outside live traffic | Attributing everything to user load growth |

Keep three counts separate when investigating duplicates: unique events, deliveries/executions, and business outcomes. They typically come from different sources; map them properly instead of treating one metric as absolute truth for all three.

For retries looping back to the same service, topology may consolidate edges per product rules. Do not rely on the presence or absence of self-looping node shapes to count exact attempts. Pull attempt counts from a properly defined source.

## 12. Payload Size Is a Size Distribution

`data_streams.payload_size` is defined by Datadog as a distribution metric of message size in bytes. It is neither body content nor raw physical network traffic. [Datadog: payload size metric](https://docs.datadoghq.com/data_streams/metrics_and_tags/#data_streamspayload_size).

A distribution supports aggregations such as count, sum, avg, min/max, and percentiles when supported/configured. Pick the aggregation matching your question while holding the observation set constant. [Datadog: Distributions](https://docs.datadoghq.com/metrics/distributions/).

- Average size reveals mean size within the chosen scope.
- Appropriate percentiles reveal the tail, where heavy pressure often hides.
- Sum of sizes equals total measured bytes in that set.
- Count equals recorded observations; only call it message count when instrumentation actually maps one-to-one.

Do not group by all of start/end/pathway/direction and sum every row as if each message appeared once. Size may be recorded at multiple checkpoints or branches; totals require a single boundary and clear purpose.

## 13. From Message Rate and Size to Byte Rate

Assuming a fixed measurement boundary where each message has one matching size observation:

| Phase | Message rate | Average size | Illustrative byte rate |
| --- | --- | --- | --- |
| Before | 1,000/s | 2KiB | 2,048,000B/s, approx. 1.95MiB/s |
| After | 3,000/s | 4KiB | 12,288,000B/s, approx. 11.72MiB/s |

Message rate tripled and average size doubled, so total byte rate in the example increased sixfold. Watching message rate alone underestimates the jump in data pressure.

Multiplying rate by the **mean size over the exact same set** serves as a sanity check. Never multiply message rate by p95 size and call the result real byte rate; a percentile is not an average.

Keep unit systems explicit: binary KiB/MiB differ from decimal KB/MB. Bytes/second also differ from bits/second. Annotate widgets and reports to avoid mistaking a unit mismatch for a payload incident.

## 14. At Which Boundary Is Payload Size Measured?

Confirm whether the integration measures the body, serialized value, record batch, or a size parameter passed to manual instrumentation. Definitions vary by client/transport; do not promise every metric always includes keys, headers, and envelopes.

Size layers can differ:

```text
In-memory business object
  -> serialized payload
  -> transport envelope/headers
  -> client/broker batching and compression
  -> wire bytes and storage bytes
```

Character encoding, compression, protocol overhead, replication, and retries create gaps across layers. DSM payload size illuminates data at the measurement point, yet it does not replace network bytes, broker storage, or billable units.

With manual checkpoints, ensure consistent size calculation between producer/consumer and across versions. One side logging string character length while the other logs UTF-8 bytes makes numbers incomparable even for identical logical content.

You do not need to log real payloads to measure size. Keep sizes and metadata controlled, avoiding logging sensitive bodies just to explain a size distribution.

## 15. Batching Changes the Unit of Work

A send batch may hold a hundred records while the transport counts it as one request. A single message may also wrap an array of multiple business events. Ask: which checkpoint counts records, messages, batches, or API calls?

For example, an app switches from one event per message to ten events per message. Message rate may drop tenfold while event rate stays unchanged. Rising size per message does not automatically mean worse efficiency; bytes per event and cost/latency must be judged against objectives.

Conversely, larger batches can increase wait times, memory usage, or retry blast radius on partial failures. Track records per batch, partial failures, and business outcomes as needed.

Do not enforce a "payload must stay under X" threshold carried over from an earlier layout without checking the new contract. When facing real transport limits, compare against sizes defined by that limit rather than treating a DSM percentile from a different boundary as absolute compliance proof.

## 16. The Payload Tail Often Matters More Than the Average

A stable average size can hide a subset of oversized messages causing consumer errors or slowdowns. Inspect appropriate distributions/percentiles and sample counts; group by producer, pathway, or schema when sources and policies allow.

Do not average each service's p95 to produce a pipeline-wide p95. Nor should you compare p95s from two views with different filters, windows, or collection mechanisms and assert payloads grew by an exact percentage.

A larger payload can reflect added fields, a changed serializer, altered compression, or a different business mix. Size is only a directional clue; confirming schema changes requires schema metadata or versioned contracts. Datadog provides Schema Tracking for supported combinations as a separate feature whose scope should be verified. [Datadog: Schema Tracking](https://docs.datadoghq.com/data_streams/schema_tracking/).

Never infer specific field contents or PII from a byte count. Size distributions do not explain correctness, data sensitivity, or schema compatibility.

## 17. Scenario: Count Is Steady, Yet Byte Throughput Rises

Suppose `billing` receives the same message rate as before, while byte rate and p95 payload rise after a producer deploy. Consumer CPU/memory rise and processing errors appear on a subset of messages.

Investigation flow:

1. Hold environment, queue, group, direction, and comparable windows steady.
2. Check which producer and pathway show increased payload size, not just queue totals.
3. Verify whether serializer/schema/version or data mix changed.
4. Correlate consumer logs/traces and resources for the affected group.
5. Test representative synthetic data and a controlled change in lab/canary.

The new producer might be attaching an unnecessary array, or it might be forming legitimately larger business batches. Conclusions must follow evidence. Never fix it by arbitrarily truncating data just to shrink size charts.

If size instrumentation was also upgraded in the same deploy, confirm before/after measurements share the same boundary. A change in byte-counting logic can create a telemetry spike without actual payloads changing proportionally.

## 18. Scenario: Output Drops Without Obvious Errors

Inbound to `enricher` stays steady, while output to `orders.enriched` drops. Topology still shows both edges, and logs show no notable exceptions. Several hypotheses must be separated:

| Hypothesis | Evidence to check |
| --- | --- |
| Slow processing / rising backlog | Queue lag, processing duration, pending internal work |
| Increased contract filtering | Counts by accept/drop outcome and input type |
| Diverted to retry/DLQ branch | Throughput to alternate destinations and retry/settle logs |
| Real output exists, observability missing | Collector/checkpoint/context and broker data |
| Workload mix shifted | Message distribution, schema, or source pathway |

Absence of exceptions does not prove success. A handler may accept messages and queue work internally, or intentionally drop a class of messages without logging clear outcomes.

Keep business completion criteria independent. If the final step writes to a database, output message counts or consume counts do not prove database commits succeeded. Add matching outcome metrics before declaring the pipeline healthy.

## 19. Topology/Pathways Differ from Traces and Business Diagrams

DSM topology depicts relationships observed through instrumentation points. APM traces show deeper execution details for retained requests; logs and event IDs look up specific states. Do not expect every DSM relationship to render as one unified trace.

A business path may store events and replay them much later; tracing has independent sampling and retention. A clean-looking topology can also reflect activity that has not yet completed business processing.

When pivoting to Infra, Logs, or Traces from DSM, confirm filters, time ranges, and service identities remain accurate. Keep aggregated metrics separate from per-message evidence. One slow trace may explain one case without representing the entire pathway.

Do not treat topology as a schema contract or complete access-control list. An absent edge does not prove the system forbids that communication; it may simply have had zero traffic in the window or sit outside coverage.

## 20. Document Coverage Completeness Before Claiming "Data Loss"

| Observation | Questions to answer first |
| --- | --- |
| Missing service/edge | No traffic, filtered out, or lacking instrumentation? |
| Pathway stops mid-stream | Dropped context, broken async scope, or processing not yet reaching next checkpoint? |
| Unusually high count | Fan-out, retries, batching, or duplicate checkpoints? |
| Zero or missing size | Truly tiny message, integration lacks size tracking, or manual size omitted? |
| Branch has broker metrics, no DSM | Client/transport/version and DSM enablement aligned? |
| New topology appears after deploy | Real architecture change or changed service naming/tagging? |

Do not rename services per pod or per event to "see detail," as this fragments topology and multiplies cardinality. Use stable service identities, proper resource metadata, and drill down via supported sources.

When processing is multi-threaded or a transport has propagation limits, review warnings/approximations and dedicated guides. Verify real application behavior rather than assuming a sequential demo guarantees metrics under high concurrency.

## 21. Dashboards and Monitors Aligned with Decisions

An operational view can group together: a tightly scoped topology, inbound/outbound throughput by messages and bytes, payload size distribution, lag/latency, and business outcomes. Annotate boundaries, units, and direction on every widget.

Base monitors on impact: input continues while completions stop, backlog grows beyond budget, or byte throughput / tail size exceeds meaningful baselines. Do not alert on every new edge appearance if rollouts or legitimate batches routinely alter topology.

DSM templates are starting points; adjust queue/service/group scope and validate against real data. Under low traffic, percentage changes and small-sample percentiles can be noisy; choose suitable rules rather than copying high-volume thresholds.

Distinguish No Data from zero traffic. A producer expected to be quiet overnight differs from a collector failing during peak hours. Document alert contracts, source health checks, and response ownership.

## 22. Hands-On Practice Reading a Lab Pipeline

Prepare an instrumentable producer, consumer, and test queue with synthetic data and bounded message limits. Never purge real topics, reset offsets, or redrive real DLQs just to make numbers match an example.

### Step 1: Define the Processing Contract

Record how many messages each event generates, whether the consumer filters/fans out/batches/retries, and what defines business completion. Pick counting boundaries and avoid summing across all checkpoints.

### Step 2: Inspect Topology and Pathway

Send a small batch from one source. Confirm nodes, edges, and context linkage within expected scope. If two sources exist, isolate each source's path instead of reading only consumer totals.

### Step 3: Hold Size Constant, Vary Message Rate

Use synthetic payloads of steady size and increase send rate within lab limits. Record message rate/count and byte throughput, comparing against mathematical expectations after verifying measurement boundaries.

### Step 4: Hold Rate Constant, Vary Size

Use a larger synthetic payload set per lab contract. Observe averages, percentiles, and consumer resources. Never exceed broker limits or intentionally trigger OOM just to create a sample failure.

### Step 5: Test a Transformation Pattern

Pick a controlled filter or fan-out. Document why expected input and output counts differ. If testing retries, separate attempts from unique events and preserve idempotency by design.

### Step 6: Verify and Conclude

Record queries/filters, metrics, units, time ranges, and business outcomes. Stop the test producer, revert extra debug/configs, and confirm no stray tasks remain. Missing data or unsupported capabilities must be noted explicitly.

## 23. Template for Recording a DSM Reading

```text
Question:
  Impact or change under investigation:

Scope:
  Environment, time range, cluster, queue/topic, consumer group:
  Service/start/end/pathway and direction:
  Instrumentation, checkpoints, and support limitations:

Topology/pathway:
  What nodes/edges represent and where data originates:
  Expected filter/fan-out/fan-in/retry branches:

Throughput:
  Whether messages, attempts, records, or operations are counted:
  Count/rate, units, and window:
  Whether inbound/outbound comparison shares the same scope:

Payload:
  Size boundary, bytes vs characters, serialization/compression:
  Average/percentile/sum and unmeasured portions:

Supplemental evidence:
  Broker lag, logs/traces, resources, schema, and business outcomes:

Conclusion:
  Confirmed facts, hypotheses, limitations, and next verification step:
```

Reading topology and pathways helps select the right data route; reading throughput and payload size helps explain both work volume and byte load flowing along that route. Actionable operational conclusions preserve measurement boundaries, processing contracts, and instrumentation coverage, then cross-check against business outcomes rather than relying solely on map shapes or a single rate curve.