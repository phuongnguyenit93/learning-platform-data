# Bounding Observability to Avoid Shifting Load or Leaking Data

> **Key idea:** Telemetry is not free. Metrics with too many labels multiply time series; per-record logs and traces consume CPU, network, disk, and memory; synchronous exporters can block pipeline workers. Payloads, exceptions, URLs, SQL, and baggage can also leak sensitive data. Safe observability design bounds volume, cardinality, sizes, and retention; exports telemetry asynchronously via bounded queues; samples intentionally; filters sensitive fields at the source; and secures access, transit, and storage.

This lesson belongs to the **Debugging and Observability** chapter of the **DATAFLOW_PROGRAMMING** module. It places observability inside the dataflow graph itself: instrumentation runs alongside processing tasks, telemetry flows through exporters and collectors, and lands in monitoring backends. The focus is ensuring observation does not substantially shift pipeline latency, throughput, backpressure, or semantics, while keeping payloads, personal identifiers, secrets, and sensitive business data out of telemetry.

## 1. Observability Is Also a Workload

Consider a pipeline processing one million events per minute. If every event generates:
- A log containing the full payload.
- A trace span for every tiny step.
- Multiple metrics carrying an event ID label.
- A full stack trace on retries.

Then observability can generate more data than the business workload itself. Exporters, collectors, and backends must ingest, serialize, compress, transmit, and store all that telemetry.

~~~mermaid
flowchart LR
    A["Dataflow workers"] --> I["Instrumentation"]
    I --> Q["Bounded telemetry queue"]
    Q --> E["Async exporter"]
    E --> C["Collector"]
    C --> B["Observability backend"]
    Q -. "overflow / sampling" .-> D["Drop low-priority telemetry"]
~~~

Instrumentation consumes CPU and allocations inside workers. Exporters use separate threads, queues, and network bandwidth. Collectors and backends have ingest, indexing, and retention limits. Without budgets, telemetry adds load precisely when the system is already overloaded.

### Learning Objectives

After this lesson, you will be able to:

1. Identify CPU, memory, network, and storage costs of telemetry.
2. Bound metric cardinality and log/trace sizes.
3. Apply sampling to balance investigability against cost.
4. Move telemetry export to asynchronous paths with bounded queues.
5. Define allowlisted fields and apply redaction at the source.
6. Manage baggage, correlation IDs, and pseudonymous identifiers.
7. Protect telemetry using access control, encryption, and retention.
8. Benchmark overhead and verify observability does not alter pipeline semantics.

## 2. Four Telemetry Types and Their Distinct Costs

| Type | Question Answered | Primary Cost/Risk |
| --- | --- | --- |
| **Metrics** | At what level is the system operating? | Cardinality, series counts, scrape/export, and aggregation |
| **Logs** | What happened in a specific event? | Volume, large payloads, stack traces, and sensitive data |
| **Traces** | Which stages did a request traverse? | Span counts, attributes/events, sampling, and trace storage |
| **Profiles** | Where are CPU/memory consumed? | Sampling overhead, stack data, and access control |

Do not use one telemetry signal for every question. Metrics suit trends and SLOs; logs explain specific events; traces link stages; profiles expose resource hotspots.

A sound design collects just enough detail for routine operations and temporarily raises detail during active investigations.

## 3. Set a Telemetry Budget Before Instrumenting

Every pipeline needs an observability budget covering at least:
- CPU time spent on instrumentation and serialization.
- Allocation rate from logs/traces/metrics.
- Memory for exporter queues and buffers.
- Network egress.
- Ingest rate at collector/backend.
- Storage and retention.
- Maximum metric cardinality.
- Fraction of traces/logs retained.
- Maximum size of a single telemetry event.

An initial baseline budget might specify:
- Metric dimensions limited to finite value sets.
- No raw business payloads logged.
- 5% trace sampling for normal traffic with parent-based decisions.
- Debug logs disabled in production; warnings/errors rate-limited.
- Bounded exporter queues dropping observational telemetry when full.
- Audit events routed to a separate durable store.

Numbers must be benchmarked against real throughput and investigative requirements. Never copy sampling rates or queue sizes from another system without measuring.

## 4. Metric Cardinality: Avoiding Millions of Time Series

Every unique combination of metric name and attribute set creates a separate time series in many backends. Labeling a metric with `orderId`, `userId`, or `requestId` scales series count with record volume.

Dangerous example:

~~~java
counter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("order_id"), order.id(),
        AttributeKey.stringKey("customer_id"), order.customerId()
    )
);
~~~

With millions of orders/customers, the backend must store and query an enormous number of series. Memory, indexing, and query costs surge rapidly.

### 4.1. Use Bounded-Domain Dimensions

Better example:

~~~java
counter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("stage"), "enrich",
        AttributeKey.stringKey("outcome"), "success"
    )
);
~~~

Generally suitable dimensions:
- Fixed stage or operator name.
- Outcome: `success`, `error`, `timeout`, `rejected`.
- Event type from a bounded enum.
- Region or runner.
- Normalized error class.
- Defined queue name.

Dimensions to avoid:
- User IDs, order IDs, emails, or IPs when each value spawns a series.
- Full URLs containing path IDs or query parameters.
- Free-form exception messages.
- SQL statements containing literals.
- Arbitrary business keys.
- Timestamps or random tokens.

### 4.2. Route Templates Instead of Raw URLs

Use route templates like `/orders/{id}` rather than `/orders/938472`. For HTTP metrics, route attributes should reflect stable templates; never include query strings or paths containing identifiers in labels.

### 4.3. Cardinality Budget

Approximate series count:

\[
SeriesCount \approx MetricNames \times \prod_i AttributeValues_i
\]

For example, one metric with 4 stages, 3 outcomes, and 5 regions yields at most 60 combinations before other dimensions. Adding a user ID spanning millions of values causes cardinality to spike explosively.

This is an estimate of attribute combinations, not the exact internal backend count. Monitor active series, churn, and newly created series rates.

## 5. Choose Appropriate Metrics—Do Not Turn Everything into a Metric

Use:
- Counters for event, error, retry, or drop counts.
- Histograms/distributions for latency, payload size, or queue wait.
- Gauges for meaningful snapshots updated carefully.
- Runtime metrics for heap, GC, CPU, threads, and queues.

Do not create per-event metrics. Never use cumulative counters to represent current state without appropriate decrements/resets.

Overly granular histogram buckets also inflate costs. Pick buckets aligned with SLOs and real distributions—for example, latencies under 10 ms, 50 ms, 100 ms, 500 ms, and 1 s when those thresholds are meaningful.

## 6. Structured Logs Without Logging Full Payloads

Structured logging enables field filtering without parsing free-form text. However, structured logging does not mean dumping entire domain objects into logs.

Good practice:

~~~java
logger.info(
    "order processing completed",
    kv("event_type", "OrderCaptured"),
    kv("stage", "persist"),
    kv("outcome", "success"),
    kv("duration_ms", durationMs),
    kv("correlation_id", correlationId)
);
~~~

Avoid:

~~~java
logger.info("processing order: {}", order);
~~~

An object's `toString()` may expose emails, addresses, tokens, payment metadata, or fields never meant to leave the process.

### 6.1. Field Allowlists

Define allowed fields per log event:
- Event type.
- Stage.
- Outcome.
- Error category.
- Duration.
- Bounded retry attempt.
- Approved correlation ID.
- Application or pipeline version.

All other fields are excluded by default. Allowlisting is far safer than trying to hunt down and scrub every sensitive field after serializing a large object.

### 6.2. Never Log Secrets or Credentials

Never log:
- Authorization headers.
- Access/refresh tokens.
- Cookies and session secrets.
- Passwords, API keys, private keys.
- Connection strings containing credentials.
- Query parameters carrying tokens.
- Unfiltered request/response bodies.

Library exception messages can also contain URLs, SQL, or raw inputs. Never assume stack traces are always safe to emit verbatim.

## 7. Redaction Must Happen Before Telemetry Leaves the Process

If sensitive data reaches the collector or backend, redacting at the dashboard is too late. Copies may still linger in queues, network captures, retry buffers, or storage.

A safe flow:

~~~mermaid
flowchart LR
    A["Application data"] --> F["Allowlist / classify"]
    F --> R["Redact or tokenize"]
    R --> T["Telemetry SDK"]
    T --> E["Exporter"]
    E --> C["Collector"]
    C --> B["Backend"]
    B --> U["Authorized users"]
~~~

Enforce checks at multiple boundaries:
1. Instrumentation selects only required fields.
2. Processors/exporters apply secondary redaction rules.
3. Collectors block or strip disallowed fields.
4. Backends enforce access control and retention.

Never emit raw data assuming the collector will always filter it out. If exporters retry or buffer locally on disk, sensitive data may already be persisted outside intended boundaries.

## 8. Pseudonymization Is Not Anonymization

Sometimes multiple events for the same entity must be correlated without storing raw identifiers. You can use pseudonymous tokens generated via HMAC or random tokens backed by a protected mapping.

Never take an unkeyed hash of an email or phone number and treat it as anonymous. Small or predictable value domains can be reversed via dictionary attacks.

Guidelines:
- Generate tokens only when legitimate investigative needs exist.
- Use HMAC with separately managed secrets or random tokens.
- Never log the HMAC secret into telemetry.
- Keep token-to-identity mappings isolated from observability systems.
- Rotate keys per policy and assess impact on historical correlation.
- Restrict token access and retention lifetimes.

Pseudonymous identifiers may still qualify as personal data if re-linkable to an individual. Apply corresponding data protections.

## 9. Trace Sampling: Retaining Enough Evidence Without Recording Everything

Tracing generates spans for operations within a trace. At high throughput, recording 100% of traces consumes heavy CPU, network, and storage.

Two common sampling points:

| Approach | Decision Point | Pros | Limits |
| --- | --- | --- | --- |
| Head sampling | Early, when trace begins | Cuts overhead upfront | Unknown yet whether request ends in error |
| Tail sampling | Later, after Collector receives spans | Can prioritize errors/slow traces | Collector must buffer and receive all related spans |

### 9.1. Parent-Based Head Sampling

When the entry service decides to sample a trace, downstream services should honor the sampling flag in trace context to avoid fragmented traces.

Illustrative configuration with the OpenTelemetry Java SDK:

~~~java
Sampler sampler = Sampler.parentBased(
    Sampler.traceIdRatioBased(0.05)
);

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setSampler(sampler)
        .build();
~~~

A ratio of `0.05` selects roughly 5% of root traces per the ratio sampler. This configuration is illustrative; verify your SDK version and system policies. Head samplers do not know final outcomes, so rare errors may be skipped.

### 9.2. Tail Sampling

Tail sampling retains error, high-latency, or critical-route traces. However:
- Collectors must buffer traces for a window.
- All spans of a trace must route to the same tail-sampling collector instance.
- Collectors require bounded memory and queues.
- If spans drop upstream of the collector, tail samplers cannot recover them.
- Policies must handle incomplete or delayed traces.

Tail sampling shifts part of the cost from applications to collectors; it does not eliminate cost.

### 9.3. Never Sample Audit Events Like Routine Traces

Audit and security events have strict retention mandates. Never apply probabilistic trace sampling to decide whether to record security actions or required business mutations. Route audit events over dedicated durable channels with independent access control and retention.

## 10. Bounding Span Counts and Span Sizes

Avoid creating a span for every tiny loop iteration or every record under heavy throughput. Instead:
- Create spans for meaningful boundaries: batch reads, transform stages, external calls, sink commits.
- Describe batches via item counts and durations.
- Never attach full payloads as span attributes.
- Cap span event and attribute counts.
- Never generate dynamic attribute keys.
- Avoid deeply nested span trees.
- Use span links to relate batch/async operations rather than building giant single traces.

For example, a batch span can record item count and aggregate status without listing every record ID.

## 11. Baggage and Context Propagation

Trace context links spans across processes. Baggage allows propagating arbitrary key/value pairs across services, yet baggage can leak downstream and to third parties.

Never put into baggage:
- Emails, phone numbers, names, or physical addresses.
- Access tokens or session secrets.
- Payment details.
- Large payloads or business data.
- High-cardinality ID lists.

Propagate only small, non-sensitive, allowlisted context fields. Audit context propagation across HTTP, messaging, and async boundaries; do not automatically copy entire request contexts onto every message.

Correlation IDs also require policy. Use random IDs or bounded-scope tokens; never embed raw emails or order details as correlation fields.

## 12. Asynchronous Export with Bounded Queues

Never send logs, metrics, or spans synchronously over the network on event-processing threads. Slow backends will block workers and tank pipeline throughput.

Use batched/async exporters configured with:
- Bounded queues.
- Capped batch sizes.
- Export timeouts.
- Bounded retries.
- Backoff.
- Explicit overflow policies.
- Counters tracking dropped telemetry.

Illustrative OpenTelemetry Java SDK example:

~~~java
BatchSpanProcessor spanProcessor =
    BatchSpanProcessor.builder(spanExporter)
        .setMaxQueueSize(2048)
        .setMaxExportBatchSize(512)
        .setScheduleDelay(5, TimeUnit.SECONDS)
        .setExporterTimeout(10, TimeUnit.SECONDS)
        .build();
~~~

These parameters are starting points illustrating queue/batch/timeout tuning; benchmark them and check exact APIs for your SDK version.

### 12.1. What Happens When the Queue Is Full?

Observational telemetry should generally drop gracefully when queues fill instead of blocking business threads indefinitely. Ensure you:
- Count dropped logs/spans/metrics.
- Prioritize errors or high-value diagnostic events if supported.
- Bound retries and export timeouts.
- Alert when telemetry loss crosses thresholds.
- Never allow exporters to allocate unbounded queues.

Mandatory audit or business events must never travel over best-effort telemetry queues. They require durable channels with explicit acknowledgement and retry semantics.

### 12.2. Exporter Failures Must Not Crash the Dataflow

If the observability backend disconnects:
- Workers keep processing business events per policy.
- Telemetry queues stay bounded.
- Exporters retry with backoff and timeouts.
- Dropped telemetry is counted.
- Do not log export failures in an unbounded tight loop.

This is a fail-open policy for operational telemetry, which does not apply to mandatory audit/security controls.

## 13. Rate-Limiting Logs and Preventing Log Storms

A dependency outage can cause millions of events to fail simultaneously. Printing a full stack trace per failure overloads systems and buries key signals.

Mitigations:
- Rate-limit logs by error class/stage.
- Log sample occurrences alongside total counters.
- Emit periodic summaries.
- Apply exponential backoff to repeated warning logs.
- Keep a few representative samples plus a suppressed-count metric.
- Avoid re-logging the entire exception at every layer once logged at a boundary.

Example:
- Counter records 250,000 timeout errors.
- Detailed logs keep the first 10 samples plus a per-minute summary.
- Trace sampling retains a subset of failing requests for debugging.
- Alerts fire on error rates and SLOs, not raw log line counts.

Never sample mandatory security or audit events. Rate limiting must preserve required compliance evidence.

## 14. Sampling Logs by Event Type

A log policy may classify levels as:
- Repetitive `INFO` successes: sampled or aggregated.
- `DEBUG`: off by default, enabled temporarily with narrow scope.
- `WARN`: rate-limited while keeping summaries.
- `ERROR`: retained at a higher ratio while preventing storms.
- Security/audit: durable under dedicated retention policies.

Sampling should use deterministic seeds or rules when comparing across runs. Record sample rates in metadata so analysts understand that observations represent subsets.

If sampling 1% of an event class, you cannot reconstruct every rare edge case or individual causal chain from logs alone. Use aggregated metrics for exact totals and sampled traces/logs for root-cause clues.

## 15. Bounding Payloads, Exceptions, and Stack Traces

A span or log record can bloat from:
- Request/response bodies.
- SQL queries and bind parameters.
- Exception messages embedding inputs.
- Deep stack traces.
- Serialized nested objects.
- Unfiltered headers and baggage.

Configure:
- Max attribute counts.
- Max string lengths.
- Max events per span.
- Max log record sizes.
- Field allowlists.
- Explicit truncation with markers.
- Redaction for URLs, headers, and exceptions.

Do not truncate in a way that cuts off error codes or correlation IDs needed for diagnosis. Preserve high-value diagnostic fields while stripping sensitive content and repetitive bloat.

## 16. Securing Telemetry in Transit and at Rest

Telemetry reveals internal topology, dependencies, endpoints, stack traces, and user behavior. Treat it like a sensitive operational datastore.

Safeguards:
- TLS/mTLS in transit.
- Encryption at rest in collectors/backends.
- RBAC scoped by team, environment, and data classification.
- Audit logging for telemetry access and exports.
- Shortest retention meeting operational needs.
- Automated expiration/deletion per policy.
- Separation of production and non-production environments.
- Restrictions on downloading and sharing dashboards.
- Secret management for exporter credentials.
- Restricting raw trace/log access to authorized roles.

Sensitive data does not belong in telemetry simply because the backend requires authentication. Least privilege and data minimization still apply.

## 17. Retention and Data Classification

Not all telemetry requires identical retention.

| Data | Example Policy to Define |
| --- | --- |
| High-volume metrics | Retention matching trend and SLO needs |
| Debug logs | Short retention; disabled or heavily sampled in production |
| Error logs | Retained for investigation windows per policy |
| Traces | Sampled, shorter retention or tiered |
| Audit events | Durable retention per compliance mandates |
| Profiles | Restricted access and retention due to stack/context exposure |

Exact durations depend on organizational, legal, and operational policies. Avoid applying one blanket retention period across all telemetry types.

## 18. Bounded Dynamic Debugging

During incidents, operators may need elevated log levels or sampling. Leaving global debug logging enabled indefinitely spikes system load and storage.

Temporary debugging controls should support:
- Scoping by service, stage, tenant, or trace.
- Automatic expiration TTLs.
- Maximum sample rate caps.
- Preserved field allowlists.
- Audited toggle permissions.
- Duration and record-count caps.
- Metrics indicating an active debug override.

Do not enable raw payload logging to troubleshoot if correlation IDs, error categories, timings, or sanitized fields suffice.

## 19. Profiling and Diagnostics Also Carry Overhead

CPU profilers, heap dumps, thread dumps, and Java Flight Recorder carry varying overhead and data-exposure risks.

| Tool | Purpose | Notes |
| --- | --- | --- |
| JFR | Runtime events, allocations, locks, threads, and I/O | Choose event sets and durations carefully |
| CPU sampling profiler | Locate hot methods | Sampling still adds overhead; benchmark enabled |
| Heap dump | Analyze object retention | Can contain payloads, credentials, or PII |
| Thread dump | Inspect thread states and stacks | Stacks may reveal class names, URLs, or inputs |
| Allocation profiling | Locate allocation sites | High-detail modes increase overhead |

Never store heap dumps or full profiles in broadly accessible locations. Treat diagnostic captures as sensitive data with strict recipient lists and retention limits.

## 20. Measuring Observability Overhead

Benchmark the pipeline across configurations:
1. Minimal instrumentation.
2. Core metrics.
3. Metrics + sampled traces.
4. Metrics + traces + structured logs.
5. Bounded dynamic debug/profiling enabled.

Measure:
- Throughput and p50/p95/p99 latency.
- CPU time and allocation rate.
- Heap/GC pauses.
- Worker memory.
- Exporter queue depth and dropped telemetry.
- Network egress.
- Collector ingest and backend indexing load.
- Cost per event or per hour.

Use identical datasets, concurrency, runners, worker sizes, and warm-up periods. Benchmark both steady state, bursts, and backend outages. Never draw conclusions from a short smoke run.

### 20.1. Acceptance Thresholds

Set overhead limits aligned with pipeline SLOs. For example, a latency-sensitive pipeline may cap p99 overhead under standard telemetry to a small percentage, while a batch pipeline optimizes total throughput and cost.

Thresholds are business decisions. If instrumentation exceeds its budget, trim spans/events, cardinality, payloads, or sampling before adding workers solely to run telemetry.

## 21. Never Let Telemetry Alter Pipeline Semantics

Instrumentation should observe without changing business outcomes.

Avoid:
- Synchronous network calls inside `DoFn`s solely to emit logs.
- Using telemetry exporters as sinks for business events.
- Throwing business exceptions when metrics backends are unreachable.
- Metric callbacks with side effects.
- Unbounded export retries.
- Mutable global state to compute exact counts across distributed workers.
- Logging locks serializing all events.
- Placing instrumentation inside critical sections protecting state.

If telemetry fails to ship, the pipeline should continue per policy while counting telemetry loss through an independent mechanism or bounded local metric.

## 22. Safe Telemetry Design Process

1. **Define operational questions:** freshness, throughput, errors, or dependency latency?
2. **Classify data:** public, internal, confidential, personal, or secret.
3. **Select telemetry type:** metric, log, trace, or profile.
4. **Set cardinality budgets:** cap attributes and dimensions.
5. **Set volume budgets:** sample rates, span/event counts, and log rates.
6. **Allowlist fields:** emit only truly necessary fields.
7. **Redact at source:** prior to serialization/export.
8. **Cap sizes:** payloads, attributes, exceptions, and stacks.
9. **Export asynchronously:** bounded queues, batches, timeouts, and capped retries.
10. **Define overflow:** best-effort telemetry drops with loss counters.
11. **Secure backends:** TLS, RBAC, encryption, and retention.
12. **Set dynamic debug TTLs:** scope, rate, and auditing.
13. **Load test:** measure overhead and backend outage behavior.
14. **Review periodically:** cardinality, access logs, retention, and new fields.

Treat every instrumentation change like a production code change: assign an owner, budget, data classification, rollback plan, and verification tests.

## 23. Runbook When Telemetry Increases Load

When latency or memory climbs after enabling observability:
1. Diff recent deployments and instrumentation changes.
2. Check exporter queue depth and dropped telemetry counters.
3. Check whether exporters block workers or retry incessantly.
4. Inspect log rates, stack trace volume, and payload sizes.
5. Inspect active metric series and cardinality churn.
6. Inspect spans per request and attribute/event counts.
7. Inspect collector ingest, backend indexing, and network egress.
8. Disable or narrow dynamic debug overrides.
9. Lower sampling/verbosity if telemetry exceeds budget.
10. Verify business throughput and output correctness after mitigation.

Do not shut off all observability at once if baseline health metrics are needed to track recovery. Keep a minimal baseline set active.

## 24. Runbook When Sensitive Data Appears in Telemetry

If disallowed data appears in logs, traces, or metrics:
1. Identify the offending field, instrumentation source, and affected record range.
2. Restrict access immediately per incident response procedures.
3. Stop or redact the field at the source.
4. Check queues, retry buffers, collectors, and backends for copies.
5. Identify retention, exports, and downstream shares.
6. Purge/expire copies per approved data-deletion procedures.
7. Rotate credentials if any secret was exposed.
8. Audit dashboards, alerts, trace baggage, and log forwarding rules.
9. Add automated tests preventing the field from reappearing.
10. Document scope, timeline, and remediation actions.

Hiding a field in a dashboard does not delete underlying data. Account for all replicas, indexes, backups, and downstream exports per organizational policy.

## 25. Example: Log Policy with Allowlist and Sampling

An illustrative filter applied prior to logging. In production, use battle-tested logging framework filters rather than hand-rolled string parsers:

~~~java
record SafeOrderLog(
    String eventType,
    String stage,
    String outcome,
    String correlationId,
    long durationMs
) {}

void logCompleted(Order order, String correlationId, long durationMs) {
    SafeOrderLog event = new SafeOrderLog(
        "OrderProcessed",
        "persist",
        "success",
        approvedCorrelationId(correlationId),
        durationMs
    );

    logger.info("order processing completed: {}", event);
}
~~~

This builds the log object strictly from approved fields without serializing the full `Order`. `approvedCorrelationId` must validate format and scope, never echoing back emails, tokens, or personal identifiers passed by callers.

### 25.1. Drop Metrics and Exporter Queues

Monitor separately:
- Telemetry queue occupancy.
- Export failure counts.
- Dropped log/span counts.
- Export latency.
- Collector rejections.
- Backend ingest lag.

Do not rely solely on a congested exporter to report that the exporter itself is congested. Use local runtime health metrics, rate-limited logs, or low-cardinality health endpoints.

## 26. Hands-On Exercise: Instrumenting an Order Pipeline Within Budgets

A pipeline processes 50,000 events/s. Operations wants to:
- Measure per-stage throughput and latency.
- Trace requests across three services.
- Log errors with correlation IDs.
- Track slowest stages.
- Investigate delayed events.
- Never log emails, addresses, payment tokens, or payloads.
- Keep p99 latency within the agreed overhead budget.
- Prevent observability backend outages from halting the pipeline.

Design the policy and answer:

1. Which metrics and bounded-cardinality attributes are needed?
2. Why avoid using `orderId` or `customerId` as metric labels?
3. Should spans be created per record or at batch/stage boundaries?
4. How do head sampling and tail sampling differ?
5. How do you maintain consistent trace context across three services?
6. Which baggage fields are allowed?
7. What happens when exporter queues fill?
8. How should 100,000 repeated errors per minute be rate-limited?
9. Can a hashed email serve as a correlation ID? Why or why not?
10. Which fields must be redacted prior to export?
11. Who should access raw traces and heap dumps?
12. Which benchmark proves telemetry stays within its overhead budget?

<details>
<summary>Solution Hints</summary>

Use counters for processed/error/retry counts and histograms for stage latency, event age, and queue wait; limit attributes to finite values like `stage`, `outcome`, `event_type`, and `region`. Omit `orderId`/`customerId` from metric dimensions so cardinality does not scale with traffic. Create spans at request, external call, and stage boundaries; at high throughput, trace batches or sample by policy. Parent-based sampling preserves trace context; tail sampling favors error/slow traces while requiring collector buffering and full span delivery.

Baggage carries only tiny, non-sensitive allowlisted context. Bounded exporter queues with capped batches/timeouts/retries drop best-effort telemetry when full and count losses without blocking the pipeline. Rate-limit repeated errors alongside summary counters. Hashing emails is not anonymization; use random correlation tokens or managed HMACs if correlation is required, while keeping personal-data protections. Redact bodies, emails, addresses, payment tokens, authorization headers, cookies, and SQL bind values before export. Restrict raw traces/heap dumps to approved roles with auditing and short retention. Benchmark identical workloads across instrumentation tiers, measuring throughput, p99, CPU, allocations, memory, network, queues, and backend ingest.

</details>

### Self-Check Questions

1. **Why can telemetry slow down a dataflow?** Instrumentation, serialization, queues, exports, and backends all consume resources.
2. **When does metric cardinality explode?** When attributes have too many distinct values or combinations.
3. **Should `orderId` be a metric label?** No; keep it in controlled log/trace correlation fields if needed.
4. **When does head sampling decide?** At trace start, before final outcome is known.
5. **What does tail sampling require?** Collector buffers and all relevant spans before making a decision.
6. **Should exporter queues be unbounded?** No; use bounded queues and explicit overflow policies.
7. **Should a full telemetry queue block business workers?** Usually no; drop best-effort telemetry and record the loss.
8. **Does hashing an email anonymize it?** No; it can be dictionary-reversed and remains linkable to an individual.
9. **When should redaction occur?** At the source before telemetry leaves the process, reinforced in processors/collectors.
10. **Should audit events be sampled like traces?** No; route them through durable channels with dedicated policies.
11. **Can heap dumps contain sensitive data?** Yes; restrict access and retention strictly.
12. **How do you verify acceptable instrumentation overhead?** Benchmark identical workloads and compare latency, throughput, CPU, memory, network, and cost.

## 27. Key Terms

| Term | Meaning |
| --- | --- |
| **Telemetry** | Observational signals including metrics, logs, traces, and profiles |
| **Cardinality** | Number of distinct series/attribute combinations |
| **High-cardinality label** | Label with a vast or unbounded set of values |
| **Sampling** | Retaining a subset of logs, traces, or profiles by policy |
| **Head sampling** | Sampling decision made at trace start |
| **Tail sampling** | Sampling decision made after collector receives the trace |
| **Exporter queue** | Buffer awaiting telemetry transmission |
| **Backpressure** | Throttling producers to match consumer capacity |
| **Redaction** | Removing or masking sensitive data |
| **Pseudonymization** | Substituting identifiers with protected linkable tokens |
| **Baggage** | Key/value context propagated across services |
| **Retention** | Duration data is stored |
| **Data minimization** | Collecting only strictly necessary data |
| **Telemetry loss** | Observational data dropped or unexported |
| **Overhead budget** | Resource allocation reserved for observability |

## 28. Conclusion

Observability must be engineered like a first-class workload with its own budgets and data classification. Metrics require bounded cardinality; logs and traces require bounded volume, payloads, and sampling; exporters must operate asynchronously with bounded queues, timeouts, and overflow policies. Redaction must happen before data leaves the process, and baggage, correlation IDs, stack traces, and diagnostic dumps must all be treated as potentially sensitive.

Never substitute best-effort telemetry for durable audit or business event channels. Secure backends with encryption, least privilege, and appropriate retention. Finally, benchmark under identical workloads to prove instrumentation does not breach latency, throughput, or memory SLOs. Well-designed observability helps diagnose failures without turning into a new source of load or a data leak vector.
