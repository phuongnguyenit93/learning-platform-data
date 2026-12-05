# Storage Cost by Sampling Rate

## 1. Why Does Sampling Affect Trace Storage Cost?

In a Spring Boot application using **Micrometer Tracing** and **Spring Modulith**, a single request can create many spans as it passes through controllers, services, databases, and application modules such as `orders`, `inventory`, and `notifications`. These spans are exported to a trace backend so development teams can investigate latency, errors, and interactions across modules.

If every trace for every request is stored, the observability system may have to ingest and retain a massive volume of data. **Sampling** is the practice of selecting a representative subset of traces to record and export, thereby controlling telemetry traffic, storage volume, and backend cost.

Within the scope of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`, sampling must be considered alongside the module graph, Actuator, event metrics, tracing, and context propagation. The goal is reducing trace costs while retaining enough information to understand the runtime behavior of application modules.

This lesson focuses on the question: **if you change the sampling rate from 100% down to 10%, 5%, or 1%, how do trace counts, span counts, storage volume, and retention-adjusted costs change?** We will build an estimation model, work through calculations, distinguish head-based from tail-based sampling, and pick rates aligned with investigative needs.

## 2. What is Sampling and What Does a Sampling Rate Represent?

**Sampling** is the process of deciding which traces are recorded and exported to the telemetry ingestion system. With probabilistic trace sampling, a ratio `p` between `0.0` and `1.0` represents the probability that a trace is selected.

| Ratio `p` | Expected percentage of selected traces | Meaning |
| ---: | ---: | --- |
| `1.0` | 100% | Record every eligible trace |
| `0.5` | 50% | Select roughly half of traces |
| `0.1` | 10% | Select roughly one in ten traces |
| `0.05` | 5% | Select roughly one in twenty traces |
| `0.01` | 1% | Select roughly one in a hundred traces |
| `0.001` | 0.1% | Select roughly one in a thousand traces |
| `0.0` | 0% | Export no traces via this sampler |

If there are (R) eligible traces over a given period, the **expected** number of retained traces is:

\[
R_{sampled} = R \times p
\]

For example, with 500,000 traces/day and a 10% sampling rate, the expected number of selected traces is 50,000 traces/day.

This is an expected value, not an exact daily count guarantee. A probabilistic sampler may retain more or fewer traces in a short window; the observed ratio stabilizes as trace volume increases. With a trace-ID-based sampler, decisions can be deterministic per trace ID rather than flipping an independent coin on every span.

### 2.1. Sampling Rates Typically Apply to Traces, Not Individual Spans

A trace may contain 5 spans or 80 spans. With **head-based sampling combined with parent-based sampling**, the decision at the root trace is propagated to child spans to preserve consistency. When a trace is selected, child spans follow the parent decision; when a trace is dropped, child spans are normally not exported either.

Therefore, saying "10% sampling" usually means **selecting roughly 10% of traces**, not randomly picking 10% of spans within every trace. Sampling spans independently can strip key segments from traces and obscure parent-child relationships.

## 3. Sampling in Spring Boot and Micrometer Tracing

Spring Boot provides the `management.tracing.sampling.probability` property to configure the sampling rate. Current Spring Boot documentation states a default of sampling 10% of requests to avoid overloading the trace backend.

10% configuration example:

```yaml
management:
  tracing:
    sampling:
      probability: 0.1
```

In development environments, you can raise it to 100% for easier inspection:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

Do not default to keeping 100% in high-load production without estimating traffic, storage capacity, and backend budget. 100% sampling is useful when debugging a small environment or running bounded tests.

When using OpenTelemetry in Spring Boot, you can select the sampler via `management.opentelemetry.tracing.sampler`. Options described in Spring Boot documentation include:

| Sampler | Behavior |
| --- | --- |
| `always-on` | Select every trace |
| `always-off` | Drop every trace |
| `trace-id-ratio` | Select a fraction of traces per `management.tracing.sampling.probability` |
| `parent-based-always-on` | Follow parent decision; if no parent, select trace |
| `parent-based-always-off` | Follow parent decision; if no parent, drop trace |
| `parent-based-trace-id-ratio` | Follow parent; for root traces, select by trace ID ratio |

The exact default sampler can vary by Spring Boot version and configuration. Confirm your application version before relying on an implicit default. With distributed tracing, a parent-based sampler ensures services/modules follow the parent trace's decision rather than choosing independent rates.

### 3.1. Sampling is Not Context Propagation

Sampling decides **whether to record and export span data**. Context propagation carries `traceId`, span context, and related metadata across HTTP, executors, or messages so subsequent components can continue or link the trace.

An unsampled trace can still carry context propagation so downstream systems know the parent's decision. Conversely, propagating a trace ID does not guarantee spans were recorded or sent to the backend.

## 4. From Trace Count to Span Count

Backends typically meter capacity by ingested/stored span data rather than trace count alone. Let:

- (R): incoming trace count per day.
- (p): trace sampling rate.
- (S): average number of spans per trace.
- (B): average storage size of one span in the estimation model.

Expected number of retained traces:

\[
R_{sampled} = R \times p
\]

Expected number of retained spans, assuming trace sampling decisions are independent of trace size:

\[
N_{spans} = R \times p \times S
\]

Baseline daily span data volume:

\[
D_{day} = R \times p \times S \times B
\]

With a retention period of (T) days and assuming relatively steady traffic:

\[
D_{retained} = R \times p \times S \times B \times T
\]

This is an estimation model. Actual backend footprint is also influenced by serialization, compression, indexing, resource metadata, replication, retention policies, sizes of attributes/events/links, service count, and vendor billing models. Use stored span sizes measured from your own system rather than treating a fixed byte figure as universal.

### 4.1. Distinguishing Outbound Ingest Volume from Stored Volume

There are at least two distinct quantities:

| Quantity | Meaning | Used to estimate |
| --- | --- | --- |
| **Ingest bytes** | Telemetry bytes transmitted to Collector/backend; depends on OTLP encoding and compression | Network, ingest quotas, per-GB ingestion pricing |
| **Stored bytes** | Bytes retained by backend after processing, compression, and indexing | Retention capacity and storage cost |

Do not use raw OTLP payload size as disk usage without a measured conversion factor. A backend may compress data while simultaneously requiring indexes, bloom filters, metadata, or replicas. When budgeting, maintain two separate models: **ingest cost** and **retained storage cost**.

## 5. Example Storage Cost Calculation by Sampling Rate

Suppose a modular monolith application has:

| Parameter | Assumed value |
| --- | ---: |
| Eligible traces per day (`R`) | 2,000,000 |
| Average spans per trace (`S`) | 18 |
| Average storage per span (`B`) | 1.2 KB |
| Retention (`T`) | 14 days |
| Sampling (`p`) | Varies per scenario |

In this example, 1.2 KB is an **assumed per-span backend storage footprint after basic processing**, excluding indexing/replication overhead. It is not a fixed OpenTelemetry span size.

### 5.1. 100% Sampling

\[
R_{sampled} = 2,000,000 \times 1.0 = 2,000,000
\]

\[
N_{spans} = 2,000,000 \times 18 = 36,000,000
\]

Baseline daily volume:

\[
D_{day} = 36,000,000 \times 1.2\ KB = 43.2\ GB
\]

Over 14 days:

\[
D_{14d} = 43.2 \times 14 = 604.8\ GB
\]

### 5.2. 10% Sampling

\[
R_{sampled} = 2,000,000 \times 0.1 = 200,000
\]

\[
N_{spans} = 200,000 \times 18 = 3,600,000
\]

\[
D_{day} = 3,600,000 \times 1.2\ KB = 4.32\ GB
\]

\[
D_{14d} = 4.32 \times 14 = 60.48\ GB
\]

### 5.3. Comparing Multiple Rates

| Sampling | Expected traces/day | Expected spans/day | Baseline volume/day | Baseline volume/14 days |
| ---: | ---: | ---: | ---: | ---: |
| 100% | 2,000,000 | 36,000,000 | 43.2 GB | 604.8 GB |
| 50% | 1,000,000 | 18,000,000 | 21.6 GB | 302.4 GB |
| 10% | 200,000 | 3,600,000 | 4.32 GB | 60.48 GB |
| 5% | 100,000 | 1,800,000 | 2.16 GB | 30.24 GB |
| 1% | 20,000 | 360,000 | 0.432 GB | 6.048 GB |

Holding assumptions constant, 10% sampling reduces expected baseline span volume to roughly one-tenth of 100%. 1% sampling reduces it to roughly one-hundredth. **Actual reduction is nearly linear only when the sampling strategy does not favor trace groups with significantly different sizes and average spans per trace remain unchanged among kept groups.**

### 5.4. Adding an Index and Replication Factor

Suppose a backend has a combined factor (K=1.5) for indexing/metadata/replication in an internal cost model. Then:

\[
D_{backend} = D_{retained} \times K
\]

| Sampling | 14-day baseline | With illustrative factor `K=1.5` |
| ---: | ---: | ---: |
| 100% | 604.8 GB | 907.2 GB |
| 10% | 60.48 GB | 90.72 GB |
| 1% | 6.048 GB | 9.072 GB |

The factor 1.5 is purely illustrative. No single index/replication multiplier applies to every backend. Pull figures from your storage engine or real service pricing sheet; some platforms bill by ingest, others by retained data, and others bill for queries, replicas, and access tiers as well.

### 5.5. Converting Storage Volume into Estimated Cost

If the backend bills separately for ingest and retained storage, you can estimate:

\[
C_{ingest/month} = D_{ingest/day} \times M \times P_{ingest}
\]

\[
C_{storage/month} \approx D_{stored/day} \times T \times P_{storage}
\]

Where:

- `M`: billable days in the month.
- `T`: retention in days.
- `P_ingest`: price per ingested GB.
- `P_storage`: price per GB-month of storage.
- `D_ingest/day`: daily ingest bytes converted to GB.
- `D_stored/day`: daily stored bytes adjusted by the appropriate backend factor.

For example, if steady-state retained storage sits at 90.72 GB with 14-day retention per the calculation above, that represents the volume held in a rolling 14-day window once steady state is reached. Do not multiply retained GB again by the days in the month if the unit price is already GB-month; time is already built into the pricing unit. Actual invoicing also depends on backend architecture, replicas, tiers, indexes, and monthly averaging rules.

## 6. Factors That Make Real Costs Differ from Simple Math

| Factor | Impact | How to measure or manage |
| --- | --- | --- |
| Non-uniform trace sizes | Traces with many modules, SQL calls, or events can dwarf simple traces | Measure P50/P95 spans and bytes per trace |
| Shifting average span count | Adding instrumentation or module entry spans lengthens traces | Track spans/trace across releases |
| Attributes/events/links | Larger span payloads and potentially larger indexes | Bound attributes; avoid large payloads and dynamic data |
| Resource metadata | `service.name`, version, pod, region... enlarge shared overhead | Standardize resource attributes |
| Compression | Shrinks wire/storage bytes depending on data and backend | Measure ingest bytes and stored bytes separately |
| Indexing/replication | Can make backend footprint larger than raw payload | Use actual storage metrics and backend multipliers |
| Retention | Longer retention accumulates larger total volume | Model rolling retention and deletion policies |
| Non-uniform sampling | Retained traces may be longer or shorter than overall average | Calculate separately per policy/endpoint group |
| Tail sampling buffers | Collector must buffer spans awaiting decisions | Measure memory, trace cache, and wait times |
| Retries/duplicate exports | Can inflate traffic or duplicate records if pipeline is misconfigured | Monitor retries, duplicates, and exporter errors |

Specifically, if error or slow traces are kept at 100% while normal traces are kept at 1%, the retained set may have a much larger average size. In that case, you cannot multiply a blanket sampling rate by baseline size for an accurate figure; calculate separately per **policy group**.

## 7. Head-Based Sampling

**Head-based sampling** decides early, typically when the root span begins. The decision is propagated to downstream spans/services via trace context.

```mermaid
flowchart TD
    A[Request starts] --> B[Sampler decides at root]
    B -->|Sampled| C[Record and export spans per parent decision]
    B -->|Not sampled| D[Do not export trace per decision]
    C --> E[Trace backend]
    D --> F[No trace data stored in backend]
```

Advantages:

- Early decision, low computational overhead.
- Reduces data right at the application before crossing the network.
- Easy to roll out across multiple services when parent-based decisions are respected.
- Easy to estimate storage when rates and trace sizes are relatively stable.

Limitations:

- At trace start, the sampler does not know whether the request will end in error or slowness.
- If a seemingly normal trace is dropped at the head, errors occurring in later spans cannot be saved in the backend merely by adding a tail policy downstream.
- Low rates can skip rare failures or infrequently invoked module paths.

### 7.1. Parent-Based Sampling Keeps Traces Consistent

In distributed tracing, avoid letting each service independently decide sampling for child spans. With a parent-based sampler:

- The root span applies the root sampler, e.g., 10% trace ID ratio.
- If the parent was sampled, child spans continue being sampled.
- If the parent was not sampled, child spans normally follow the unsampled decision.

This keeps traces from fragmenting merely because services use different rates. In a modular monolith, one trace decision can cover `orders`, `inventory`, and `notifications`, provided operations are instrumented and context propagates properly.

## 8. Tail-Based Sampling

**Tail-based sampling** delays the decision until the Collector receives most or all spans of a trace. By seeing the final outcome, policies can retain error traces, slow traces, or traces carrying specific attributes.

Example policies:

| Trace group | Illustrative decision | Rationale |
| --- | ---: | --- |
| Contains span status `ERROR` | Keep 100% | Support error investigation |
| Total duration exceeds 2 seconds | Keep 100% | Investigate high latency |
| Normal checkout requests | Keep 20% | Critical business flow |
| Health check requests | Keep 0% or very low rate | Low diagnostic value |
| Other normal traces | Keep 2% | Maintain representative baseline at low cost |

These ratios are policy examples only, not OpenTelemetry or Spring Boot defaults.

### 8.1. Additional Costs of Tail Sampling

Tail sampling can select traces based on final outcomes, yet requires holding spans in memory or temporary storage before deciding. This adds:

- Memory for traces waiting for remaining spans or `decision_wait` expiration.
- CPU to assemble traces, evaluate policies, and maintain caches.
- Latency before traces are exported.
- Risk of incomplete traces if spans arrive late or the Collector decides early.
- Network/ingest cost from applications to the Collector because candidate spans still must travel to the tail-sampling tier.

Thus, tail sampling can shrink **final data stored in the backend**, without necessarily shrinking telemetry sent from applications to the Collector. If SDK head sampling already dropped 90% of traces earlier, the tail sampler cannot recover traces that were never sent.

### 8.2. Every Span of a Trace Must Reach the Same Tail-Sampling Collector

The tail sampler needs to see complete spans of the same trace to decide accurately. If a load balancer scatters spans of one trace across independent Collectors, each Collector sees only a fragment and can decide differently.

When scaling tail-sampling Collectors horizontally, route by `traceID` so spans sharing a trace reach the same Collector. A common pattern places a Collector gateway tier receiving OTLP and load-balancing by trace ID to a tier of Collectors running the tail-sampling processor.

## 9. Combining Head and Tail Sampling

An architecture can combine both tiers, provided limitations are understood:

```mermaid
flowchart LR
    A[Application SDK] --> B[Head sampler]
    B -->|Candidate spans| C[Collector]
    C --> D[Tail sampling policy]
    D -->|Keep| E[Trace backend]
    D -->|Drop| F[Trace not stored]
```

If the SDK head sampler sends only 10% of traces, the tail sampler can only choose within that 10%. To retain all error traces via tail sampling, ensure candidate spans reach the Collector—usually by configuring the SDK not to prematurely drop traces needing evaluation or choosing an intentional hybrid strategy. This increases network traffic and Collector buffer requirements.

Do not turn on low head sampling and expect the tail sampler to "rescue" error traces already dropped at the SDK. Clearly define:

1. Which decision is made at the SDK?
2. Which spans are sent to the Collector?
3. How long does the Collector wait to assemble a trace?
4. Which policies keep or drop traces?
5. Which traces reach the backend and for what retention period?

## 10. Calculating Cost by Sampling Policy Group

When retaining traces by group, do not use a single blanket rate `p` if groups differ in size. Let group `i` have:

- `R_i`: daily traces in group.
- `p_i`: retention rate for group.
- `S_i`: average spans per trace in group.
- `B_i`: average storage bytes per span in group.

Baseline daily volume:

\[
D_{day} = \sum_i R_i \times p_i \times S_i \times B_i
\]

Example:

| Group | Traces/day | Sampling | Avg spans/trace | Bytes/span | Volume/day |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normal traces | 1,900,000 | 2% | 12 | 1.0 KB | 0.456 GB |
| Error traces | 50,000 | 100% | 30 | 1.5 KB | 2.25 GB |
| Slow traces | 50,000 | 100% | 40 | 1.5 KB | 3.0 GB |
| **Total** | **2,000,000** | — | — | — | **5.706 GB/day** |

The example assumes non-overlapping groups. In reality, a trace can be both errored and slow; define policies carefully and avoid double-counting. This example illustrates that even though error/slow traces are only 5% of traffic, keeping 100% of them can dominate storage because those traces are longer and carry larger spans.

## 11. Which Data Types Does Sampling Affect?

Trace sampling does not automatically reduce every observability signal:

| Data type | Reduced by trace sampling? | Notes |
| --- | --- | --- |
| Exported spans/traces | Yes | This is the data sampling directly controls |
| Standard Micrometer metrics | Usually not | Counters and timers continue recording via separate instrumentation |
| Spring Modulith event metrics | Not automatically reduced | `module.events.published` is a separate metric, not a trace span |
| Application logs | Not automatically reduced | Log sampling may exist independently, not derived from trace sampling |
| Span-derived metrics | Possibly | If metrics are generated from sampled spans, figures may be biased or need adjustment |
| Collector internal metrics | No | Metrics monitoring the Collector itself |

For example, `module.events.published` can keep counting published events even when corresponding traces are unsampled. Therefore, never scale down event metrics or business counters by the trace sampling rate.

In Spring Modulith, module entry spans can carry attributes such as `module.identifier`, `module.name`, `module.method`, and `module.invocation-type`. When a trace is dropped by the head sampler, those spans will not appear in the trace backend for that request; **the module graph, `ApplicationModules.verify()` checks, and Actuator structural metadata remain separate sources for viewing module architecture**. Sampling does not make modules disappear from the application model.

If a backend derives metrics from sampled spans, understand whether the pipeline supports **adjusted counts** or proper span-to-metrics handling. Sampled traces are not complete transaction ledgers and must never replace business audit figures.

## 12. Choosing a Sampling Rate for Operational Needs

No single rate is optimal for every service. Consider:

| Criterion | Question to answer | Selection direction |
| --- | --- | --- |
| Traffic | How many traces per second/day? | Higher traffic often calls for lower rates |
| Trace complexity | What is the average/P95 span count? | Longer traces consume more storage |
| Business criticality | Do checkout/payment need higher coverage than health checks? | Consider differentiated policies by service/route/criticality |
| Error frequency | Must rare errors always be kept for investigation? | Consider tail sampling or dedicated error telemetry |
| SLO and latency | Need slow traces kept for root-cause analysis? | Tail sampling can select by latency |
| Retention | How long must history remain queryable? | Longer retention compounds cumulative storage |
| Budget | Does the backend bill by ingest, storage, or both? | Model each component separately |
| Data regulations | Are there mandates to retain or avoid retaining certain telemetry? | Comply with retention and data policies |

A practical strategy often combines:

- Representative sampling for normal traces.
- Higher coverage for critical business flows.
- Tail sampling for errors or high latency where infrastructure supports it.
- Excluding or minimizing sampling on health checks, readiness probes, and low-diagnostic traffic.
- Keeping metrics and event counters to monitor aggregate trends independently of trace sampling.

## 13. Configuration Example and Verification in Spring Boot

Example 5% configuration for a high-traffic environment:

```yaml
management:
  tracing:
    sampling:
      probability: 0.05
```

With OpenTelemetry samplers in Spring Boot, you can explicitly specify the parent-based trace ID ratio sampler using the property for supported versions:

```yaml
management:
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
  tracing:
    sampling:
      probability: 0.05
```

Verify the sampler list and property names in documentation for your exact Spring Boot release. Not every Micrometer Tracing bridge exposes the same sampler options.

Measurement workflow:

1. Record baseline traffic: requests/traces per day, error rate, spans/trace, and trace size.
2. Record configured sampling rate and confirm the actual sampler in use.
3. Collect backend ingested trace/span counts over a sufficiently long window.
4. Compare actual retained trace ratio against configured rate; account for upstream traces carrying parent decisions.
5. Measure ingest bytes/day, stored bytes/day, active traces, retention, and backend cost.
6. Adjust rates incrementally while monitoring debugging quality and missing traces.
7. Verify module entry spans share consistent sampling decisions and context propagation across modules/services.

Do not conclude sampling works based solely on seeing a few traces in the UI. Probabilistic sampling requires a sufficiently wide measurement window and must account for real traffic, parent sampling decisions, retry/export errors, and Collector/backend filters.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking 10% sampling means 10% of spans per trace | Traces get fragmented and causal links break | Use trace-level, parent-based decisions appropriately |
| Multiplying 100% volume by `p` without checking spans/trace | Estimates miss when kept trace groups have different sizes | Calculate per policy group and measure actual bytes |
| Using low head sampling while expecting tail sampler to keep all errors | Traces dropped at SDK never reach Collector | Send full candidate spans to tail sampler or design hybrid intentionally |
| Assuming sampling reduces metrics and logs too | Lose aggregate trend visibility or logs | Manage sampling separately per signal type |
| Extending retention without recalculating capacity | Storage grows linearly with retained days | Include retention in the cost model |
| Scaling tail samplers with round-robin | Spans of the same trace land on different Collectors | Route by trace ID to the same tail-sampling instance |
| Looking only at ingest GB and ignoring indexes/replicas | Underestimates actual storage | Measure retained storage and backend multipliers |
| Lowering sampling without tracking rare errors | Critical investigative traces disappear | Retain error/slow traces with policies or add complementary telemetry |
| Using trace counts as exact transaction counts | Trace sampling is not an audit source | Use business metrics/databases for business counts |

## 15. Hands-On Exercise: Calculating a Storage Budget for a Modular Monolith

**Context:** `shop-app` has `orders`, `inventory`, `payments`, and `notifications` modules. The system receives 1,200,000 traces/day, averaging 22 spans/trace. The backend estimates 1.4 KB stored/span with 30-day retention.

### 15.1. Uniform Sampling Rate Calculation

| Sampling | Traces/day | Spans/day | Baseline storage/day | Baseline storage/30 days |
| ---: | ---: | ---: | ---: | ---: |
| 100% | 1,200,000 | 26,400,000 | 36.96 GB | 1,108.8 GB |
| 10% | 120,000 | 2,640,000 | 3.696 GB | 110.88 GB |
| 5% | 60,000 | 1,320,000 | 1.848 GB | 55.44 GB |
| 1% | 12,000 | 264,000 | 0.3696 GB | 11.088 GB |

Values use decimal KB/GB and exclude indexing/replication. Apply a measured backend multiplier to estimate realistic retained storage.

### 15.2. Proposing a Policy by Criticality

Suppose 1,140,000 normal traces/day are sampled at 2%, 40,000 payment traces at 20%, and 20,000 error traces at 100%. Calculate:

1. Expected retained traces per day.
2. If normal traces average 14 spans, payment traces 30 spans, and error traces 35 spans, what is the expected total span count?
3. If storage per span is 1.0 KB, 1.4 KB, and 1.6 KB respectively, what is the baseline daily volume?
4. With 30-day retention, what is the baseline storage before indexing/replication?
5. Which assumptions must be checked if a trace can be both a payment trace and an error trace?

### 15.3. Completion Criteria

- Distinguish trace-level sampling rates from retained span counts.
- Calculate expected traces/spans from sampling rates.
- Estimate daily and retention-window storage while stating bytes/span assumptions.
- Distinguish ingest bytes from stored bytes and know to measure backend multipliers.
- Explain head-sampling limitations and tail-sampling benefits/costs.
- State why metrics/event counters do not automatically shrink with trace sampling.
- Propose suitable policies for normal, error, and slow traces.

## 16. Key Takeaways

**Sampling reduces the number of recorded and exported traces, thereby reducing span ingest and trace backend storage.** Under uniform head-based trace sampling, expected retained traces and spans scale roughly linearly with `p`; retained storage also depends on spans per trace, bytes/span, retention, indexing, compression, and replication.

Spring Boot configures probability via `management.tracing.sampling.probability`; parent-based samplers ensure child spans follow the parent trace's decision. Head sampling is cheap and early, yet cannot foresee late errors or slowness. Tail sampling can retain traces based on final outcomes, yet requires Collector span buffering, added memory/latency, and routing all spans of a trace to the same sampler.

Never rely on a single multiplication when policies retain trace groups of differing sizes. Calculate per group, model ingest and stored bytes separately, include retention, monitor investigation quality, and keep metrics/event counters independent. In Spring Modulith, the goal is not merely shrinking storage, but keeping enough module entry spans to understand interactions across `orders`, `inventory`, `payments`, and `notifications` when incidents happen.

### References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): default sampling rate, `management.tracing.sampling.probability`, and OpenTelemetry samplers.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): rationale for sampling, head/tail sampling, benefits, and trade-offs.
- [OpenTelemetry — Tracing SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/): samplers, recording/sampled decisions, and parent-based sampling.
- [OpenTelemetry — Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/): spans, traces, and exported telemetry.
- [OpenTelemetry Collector — Gateway deployment pattern](https://opentelemetry.io/docs/collector/deploy/gateway/): routing trace IDs to tail-sampling Collectors.
- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): processor configuration and Collector policies.
