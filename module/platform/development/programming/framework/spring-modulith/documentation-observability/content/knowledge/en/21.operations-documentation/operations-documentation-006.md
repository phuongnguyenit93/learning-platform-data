# Documenting sampling and data limits

> **Chapter:** Operations Documentation  
> **Context:** Spring Modulith describes application module boundaries and observes interactions between modules in a Spring Boot application. When bringing tracing into production, operations teams must document sampling policies, telemetry size limits, allowed collected data, retention, and storage budgets. This lesson guides creating documentation that can be verified, compared across releases, and used as a reference during incident investigations.

## Learning objectives

After this lesson, you will be able to:

1. Create a sampling profile with version, owner, scope of application, and effective date.
2. Document head sampling, parent-based sampling, and tail sampling per service/environment.
3. Estimate span count, export bandwidth, and storage volume from traffic, sampling rate, and retention.
4. Document limits for attributes, events, links, payloads, queues, batches, and the Collector.
5. Define data minimization rules, sensitive data classification, and telemetry retention periods.
6. Distinguish limits of the SDK, Collector, metrics backend, and trace backend.
7. Verify sampling/limits changes and record operational evidence after every rollout.

## 1. Why must sampling and data limits be documented?

Sampling determines which traces are recorded or kept. Data limits determine how much data each span, batch, or backend system can accept. These two policies directly affect:

- Ability to investigate errors and latency.
- Network, CPU, memory, indexing, and storage costs.
- Number of spans sent to the Collector and trace backend.
- Searchability by module, service, operation, and error.
- Risk of personal data, tokens, or business payloads leaking into telemetry.
- Ability to satisfy retention, access control, and data deletion requirements.

Simply writing a number such as "10% sampling" is not enough for operational documentation. On-call engineers need to know where that rate applies, which sampler makes the decision, whether error traces are retained, how many spans the Collector receives, how long the backend stores them, and what data gets dropped when limits are exceeded.

With Spring Modulith, distinguish three sources of evidence:

| Source | Role | Directly affected by trace sampling? |
| --- | --- | --- |
| Module graph `/actuator/modulith` | Describes modules and architectural dependencies | No |
| Event metrics such as `module.events.published` | Counts event publication activity | Not controlled by trace sampler |
| Module entry spans / distributed traces | Describes instrumented execution paths | Yes |

Do not use stored trace counts to infer exact counts of published events or module invocations. Traces are sampled data; the module graph and metrics have their own lifecycles.

## 2. Which questions must a sampling profile answer?

An operational profile should specify:

1. **Scope:** which services, modules, environments, routes, or workloads does it apply to?
2. **Decision point:** does the SDK head sampler, upstream gateway, or Collector tail sampler decide?
3. **Policy:** root trace rate, parent-based behavior, error/slow trace retention conditions, and baseline?
4. **Propagation:** do services use the same propagation format and inherit the sampled decision?
5. **Capacity:** expected spans/second, bytes/second, queue size, batch size, and Collector memory?
6. **Data limits:** attribute, event, link, value length, and payload limits at each tier?
7. **Data classification:** which attributes are allowed, must be redacted, or are prohibited?
8. **Retention:** retention duration per environment and data category?
9. **Ownership:** who approves, who operates, and who receives alerts?
10. **Change control:** change expiration, rollback procedure, and verification evidence?

### 2.1. Sample profile for a service

Example structure that can be included in each service's operational documentation:

~~~yaml
service: shop-service
environment: production
policy_version: "2026-11"
owner: team-commerce
reviewed_at: "2026-11-27"

sampling:
  decision_point: sdk-head
  sampler: parent-based-trace-id-ratio
  root_probability: 0.10
  keep_errors: false
  keep_slow_traces: false
  baseline_policy: "10% of eligible root traces"

propagation:
  format: W3C
  parent_based: true
  async_boundaries:
    - receipt-worker
    - order-event-listener

limits:
  span_attributes: 128
  span_events: 128
  span_links: 128
  attribute_value_length: "implementation default; verify SDK"
  collector_queue: 4096
  batch_size: 512

data:
  allowed_attributes:
    - module.identifier
    - module.invocation-type
    - http.request.method
  prohibited:
    - authorization headers
    - payment credentials
    - request or response bodies
  retention:
    traces: "approved production retention"
    logs: "separate policy"

change:
  reason: "baseline policy"
  approved_by: "observability-owner"
  expires_at: null
  rollback: "restore previous policy version"
~~~

This is a documentation template, not a configuration file automatically read by Spring Boot. Replace illustrative values with effective configuration, approved security decisions, and approved retention policies. Do not write secrets or personal information into the profile.

## 3. Documenting head sampling

**Head sampling** makes the decision at the start of a trace, at the SDK or an upstream component. In Spring Boot, the common property is:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
~~~

Both Spring Boot 3.5 and 4.x documentation note a default sampling rate of 10% of requests to avoid overloading the trace backend. The property `management.tracing.sampling.probability` adjusts this rate. Current Spring Boot 4.x also allows selecting the OpenTelemetry sampler via `management.opentelemetry.tracing.sampler`:

~~~yaml
management:
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
  tracing:
    sampling:
      probability: 0.1
~~~

OpenTelemetry samplers supported by Spring Boot in current documentation include:

| Sampler | Meaning |
| --- | --- |
| `always-on` | Sample all traces |
| `always-off` | Drop all traces |
| `trace-id-ratio` | Sample probabilistically based on trace ID |
| `parent-based-always-on` | Follow parent decision; if no parent, sample |
| `parent-based-always-off` | Follow parent decision; if no parent, drop |
| `parent-based-trace-id-ratio` | Follow parent; if no parent, apply trace-ID-based probability |

For Spring Boot 3.5, the tracing documentation describes the `probability` property directly; do not assume the sampler selection property above exists in every 3.5 minor version. For Spring Boot 4.x, check the sampler list and defaults in the documentation for your exact minor version. Record the exact running Spring Boot, Micrometer bridge, and OpenTelemetry SDK versions rather than copying YAML from another example.

### 3.1. What to record in a head sampling profile

- Property and effective value after profile/environment overrides.
- Sampler implementation and SDK/bridge version.
- Root trace probability.
- Parent-based behavior and propagation format.
- Which service/gateway is the first point making the sampling decision.
- Effective date and release containing the change.
- Expected trace/span volume and statistical variance.

Do not write "10% per service" if in reality a parent-based sampler only decides at the root and children inherit the sampled decision. A trace crossing five services does not mean each service independently samples 10% again.

### 3.2. Probability is not a quota

With 1,000 eligible root traces and a 10% probability, the expected number of traces is 100. The actual count can be higher or lower; this is not a guarantee that every batch of 10 requests produces exactly one trace.

If you need a quota or per-second rate cap, use an appropriate policy instead of interpreting probability as a hard limit.

### 3.3. Recording temporary overrides

If increasing sampling to investigate an incident:

- Record the modified service/environment/route.
- Record the values before and after the change.
- Record the approver and related ticket/incident.
- Record the start time and expiration time.
- Record the additional Collector/backend capacity budget.
- Record rollback conditions and the person responsible for restoring the baseline.

Do not leave sampling probability at `1.0` indefinitely in production just because it was useful during one debugging session.

## 4. Documenting tail sampling

**Tail sampling** waits for the Collector to receive spans before deciding whether to keep a trace, typically based on errors, latency, attributes, or a baseline percentage.

For example, a policy might retain:

- Traces containing a span with status `ERROR`.
- Traces exceeding a latency threshold.
- A percentage of normal traces as a baseline.

For a tail sampler to evaluate errors occurring near the end of a request, services must send sufficient spans to the Collector. If an SDK or gateway head-drops a trace before the Collector receives data, the tail sampler cannot recover that trace.

### 4.1. Information to document

| Field | What to record |
| --- | --- |
| Collector distribution/version | Core, Contrib, or vendor build; exact version |
| Processor | `tail_sampling` and its order in the traces pipeline |
| `decision_wait` | Wait time before making a decision |
| `num_traces` | Number of traces held in memory |
| `expected_new_traces_per_sec` | Estimated new traces per second |
| Policies | Status, latency, probabilistic, attribute, rate limit, or composite |
| Policy combination | How keep/drop policies are combined |
| Routing | How spans of the same trace reach the same Collector |
| Memory budget | Memory allocated for traces awaiting decision |
| Late spans | Behavior and metrics tracking spans arriving after decision |
| Overflow | Behavior when trace count exceeds `num_traces` |

### 4.2. Policy example

~~~yaml
processors:
  tail_sampling:
    decision_wait: 30s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
~~~

This is an illustrative example for OpenTelemetry Collector Contrib. Structure, policy types, and combination semantics can vary by Collector version. Check the processor documentation for your exact version before deploying.

### 4.3. Trace-ID-based routing requirement

The tail sampler holds pending traces in memory. All spans of the same trace must arrive at the same Collector instance; if a load balancer distributes individual spans randomly, each instance may only see a partial trace.

When scaling the Collector:

- Use trace-ID-aware load balancing in front of the tail sampling tier.
- Do not split spans of a single trace across multiple independent samplers.
- Measure traces dropped before decision and late-arriving spans.
- Size memory based on traces held in memory, not just the final exported percentage.

Key tail sampling metrics to watch (exact names and stability depend on Collector version):

| Metric | Operational meaning |
| --- | --- |
| `otelcol_processor_tail_sampling_sampling_trace_dropped_too_early` | Traces evicted from buffer before a sampling decision |
| `otelcol_processor_tail_sampling_sampling_decision_timer_latency` | Time spent executing the sampling decision |
| `otelcol_processor_tail_sampling_sampling_late_span_age` | Age of spans arriving after the trace already has a decision |
| `otelcol_processor_tail_sampling_global_count_traces_sampled` | Count of traces evaluated as sampled/not sampled across the processor |

Confirm whether these metrics are enabled and scraped on the running Collector. Do not put metric names from newer versions into production alerts if your running version does not expose them yet.

### 4.4. Documenting trade-offs

| Criterion | Head sampling | Tail sampling |
| --- | --- | --- |
| Decision timing | Early, at SDK/upstream | After Collector receives spans |
| Can keep late-request error traces | No if already dropped upfront | Yes if enough spans arrive and policy matches |
| Load on Collector | Reduced at SDK | May need to ingest 100% of incoming spans |
| Buffering memory | Minimal centralized state | Collector holds traces in RAM |
| Distributed operations | Simpler | Requires trace-ID-aware routing |
| Data risk | Drops trace before outcome is known | Trace buffer overflow or late spans |

## 5. Estimating volume and storage budget

Sampling policies should be evaluated using projected traffic rather than picking an arbitrary percentage.

A basic estimation formula:

~~~text
sampled spans/second
  = traces/second
  × average spans/trace
  × sampling probability

export bytes/second
  = sampled spans/second
  × average encoded bytes/span

daily raw bytes
  = export bytes/second
  × 86,400
~~~

This is a rough model. It does not yet account for resource attributes, batch/protocol overhead, compression, indexes, replication, metadata, and variance between small and large spans.

### 5.1. Calculation example

Suppose:

- 120 root traces/second.
- Average 8 spans/trace.
- Head sampling 10%.
- Average 2 KB/span encoded.

Calculation:

~~~text
sampled spans/s = 120 × 8 × 0.10 = 96 spans/s
export bytes/s  = 96 × 2 KB = 192 KB/s
raw bytes/day   = 192 KB/s × 86,400 = 16.6 GB/day
raw 30 days     ≈ 497.7 GB
~~~

This is an estimate of raw data. The backend may require more capacity due to indexing, replication, compression ratio, block metadata, and overhead. Gather actual measurements from the Collector/backend to set budgets.

### 5.2. Tail sampling requires two calculations

With tail sampling, separate:

1. **Ingress budget:** all spans sent to the Collector for sampler evaluation.
2. **Retention/export budget:** traces kept by policy and forwarded to the backend.

For example, if the Collector receives 100% of traces but only retains 10%, backend storage may be close to the 10% level (depending on policies), yet Collector network, CPU, and memory must still handle the full ingress stream.

Do not size the Collector based on post-sampling span counts if sampling occurs inside the Collector.

### 5.3. Recording assumptions

In the budget profile, record:

- Average and peak request/trace rates.
- Percentage of error/slow traces.
- Average and p95 spans/trace.
- Average and p95 span sizes.
- Sampling rate per policy.
- Number of services and replicas.
- Retention duration.
- Backend compression/index/replication factors.
- Headroom for traffic bursts and incident sampling overrides.

Estimates should be updated with actual measurements after every change in traffic or instrumentation.

## 6. Documenting span, event, and link limits

Spans can contain attributes, events, and links. The SDK can limit the number of elements retained to protect memory and payload size.

According to current OpenTelemetry SDK configuration/specification, common defaults are:

| Limit | Common default |
| --- | ---: |
| Span attribute count | 128 |
| Span event count | 128 |
| Span link count | 128 |
| Attribute per event | 128 |
| Attribute per link | 128 |
| Attribute value length | Unlimited if not configured |

These numbers are defaults from the OpenTelemetry SDK specification/environment configuration, not a guarantee that every tracing bridge or Spring Boot version exposes the exact same property. Check the actual SDK and customizers before recording them in production profiles.

### 6.1. Attribute limits

Attributes describe the service, operation, and investigative data. If the attribute count limit is exceeded, the SDK may drop excess attributes. An attribute value length limit may truncate long strings depending on the implementation.

Examples of reasonable attributes:

~~~text
module.identifier = "orders"
module.invocation-type = "bean"
http.request.method = "POST"
error.type = "PaymentDeclined"
~~~

Examples of data that should be omitted or redacted:

~~~text
authorization = "Bearer ..."
request.body = "{... full customer data ...}"
payment.card.number = "..."
sql.bind.parameters = "[...]"
~~~

Do not use span attributes as storage for business payloads.

### 6.2. Event limits

Span events record notable milestones in a span's lifecycle, such as an exception or a meaningful state transition. Do not record an event for every loop iteration, every record, or every message if volume is unbounded.

Document:

- Event name and purpose.
- Which attributes are permitted alongside it.
- Maximum expected events per span.
- SDK event count limit.
- How dropped events are detected when the limit is exceeded.

### 6.3. Link limits

Span links are useful when an operation relates to multiple trace contexts, such as a batch consumer aggregating multiple messages or an asynchronous workflow. Link counts and attributes per link can also be capped.

If the system processes batches, specify:

- Maximum messages grouped into one batch.
- Maximum links attached to a span.
- Policy when source context count exceeds the limit.
- Whether smaller spans/batches should be created instead.

Do not assume the first link represents the whole batch if the rest were dropped.

## 7. Attribute value and payload limits

Attribute count is not the only limit. A span with only a few attributes where each attribute holds large JSON, SQL, or request bodies can still produce heavy payloads.

You should document:

- SDK maximum attribute value length.
- Maximum nested value depth if supported by the SDK.
- Exporter batch/request size.
- Proxy/Collector/backend request body limits.
- Truncation, redaction, or field-dropping policies.

### 7.1. OpenTelemetry environment variable examples

~~~bash
OTEL_SPAN_ATTRIBUTE_COUNT_LIMIT=128
OTEL_SPAN_EVENT_COUNT_LIMIT=128
OTEL_SPAN_LINK_COUNT_LIMIT=128
OTEL_SPAN_ATTRIBUTE_VALUE_LENGTH_LIMIT=256
OTEL_EVENT_ATTRIBUTE_COUNT_LIMIT=128
OTEL_LINK_ATTRIBUTE_COUNT_LIMIT=128
~~~

These are examples from the OpenTelemetry SDK environment variable specification. Do not assume every SDK or Micrometer bridge supports all of these variables. Confirm the SDK version, effective configuration, and logs when attributes/events/links are discarded.

### 7.2. Prefer an allowlist

Design attributes using an allowlist:

| Category | Examples | Policy |
| --- | --- | --- |
| Module metadata | `module.identifier`, `module.invocation-type` | Allowed |
| Operation | Stable operation name, HTTP method | Allowed |
| Result | Status code, normalized error type | Controlled allow |
| Customer data | Email, phone, address, account number | Do not collect by default |
| Credentials | Authorization, cookie, API key, session token | Prohibited |
| Payload | Request/response body, message body | Prohibited by default |
| Database detail | SQL parameters, bind values, full query containing data | Redact or strictly limit |

An allowlist keeps the schema stable and clarifies the purpose of every field.

## 8. Metric cardinality and data limits

Trace sampling does not reduce metric cardinality. Metric time series are distinguished by meter name and tag/label sets.

Good example:

~~~text
module.events.published{module="orders",event="OrderPlaced"}
~~~

Dangerous example:

~~~text
http.server.requests{trace_id="4bf92f...",order_id="ORD-12345"}
~~~

Trace IDs, order IDs, user IDs, or URLs containing dynamic IDs can generate a massive number of time series.

### 8.1. Tag rules

- Use bounded, stable, operationally meaningful values.
- Do not put trace/span IDs, order IDs, user IDs, emails, or session IDs into metric tags.
- Normalize exceptions into stable categories/types rather than dynamic messages.
- Bound route value sets; use route templates instead of full URLs.
- Monitor series count and scrape size after adding a new tag.

### 8.2. Distinguishing metric dimensions from trace attributes

A field may be appropriate as a trace attribute but inappropriate as a metric label. For instance, a trace ID is useful when looking up a specific request, but must not be used as a Prometheus label.

Schema documentation should record them separately:

| Field | Trace attribute | Metric tag |
| --- | --- | --- |
| `module.identifier` | Yes | Yes, if module set is bounded |
| `http.request.method` | Yes | Yes |
| `error.type` | Yes | Yes if normalized |
| `traceId` | Context field | No |
| `orderId` | Only with justification and policy approval | No |
| `email` | No | No |

## 9. Data classification, privacy, and retention

Telemetry can contain operational data and business data. Before enabling instrumentation, define what data may be collected, who can read it, and how long it is stored.

### 9.1. Data classification

One operational classification approach:

| Classification | Examples | Telemetry rule |
| --- | --- | --- |
| Public/technical | Service name, module ID, HTTP method | Allowed for collection |
| Internal operational | Error type, status code, dependency name | Collect via allowlist |
| Confidential business | Order amount, account reference, pricing detail | Collect only with clear purpose and approval |
| Personal data | Email, phone, address, customer identifier | Avoid collecting; if required, must have justification and controls |
| Secret/authentication | Password, token, cookie, private key | Never collect |

Specific classification must follow the organization's data policies and applicable regulations. The table above is a technical template and does not replace legal review or internal security policies.

### 9.2. Data minimization

Prioritize:

1. Do not instrument fields that do not answer operational questions.
2. Collect only stable attributes with a clear purpose.
3. Redact at the source before writing spans/logs.
4. Use Collector processors as an additional layer of defense.
5. Check whether exporters and backends retain raw data or copies.

Redacting at the Collector does not replace avoiding secrets in telemetry at the application. Data may already exist in internal logs, buffers, or on the network before the processor runs.

### 9.3. Retention must be documented per data type

Do not apply one blanket retention number to logs, metrics, and traces if backends/policies differ.

| Data | Required profile details |
| --- | --- |
| Traces | Retention by environment/tenant, tier, and trace type |
| Logs | Separate retention, index policy, and access policy |
| Metrics | Time series retention and downsampling/rollup |
| Collector buffer | Retention in RAM or persistent queue |
| Alert history | Notification/audit retention duration |
| Backups | Expiration, encryption, and retention-aligned deletion procedure |

Document the owner, storage location, deletion method, backup expiration, and workflow for handling data deletion requests. Backend retention does not automatically mean data has been deleted from all backups or exports.

## 10. Documenting Collector and exporter limits

Sampling is only one layer. Collectors and exporters have their own limits:

| Component | Limits to document |
| --- | --- |
| SDK `BatchSpanProcessor` | Queue size, batch size, schedule delay, export timeout |
| OTLP exporter | Endpoint, connect/call timeout, retries, and payload |
| Collector receiver | Max request/message size, concurrent requests, memory limiter |
| Collector tail sampler | `decision_wait`, `num_traces`, policies, overflow, and memory |
| Collector batch processor | `send_batch_size`, timeout, and batch behavior |
| Collector exporter | Queue size, retries, timeout, backend endpoint |
| Proxy/load balancer | Request body size, idle timeout, connection limit |
| Trace backend | Ingestion rate, quota, attribute limits, retention, and index limits |

### 10.1. SDK queue and batch

When using OpenTelemetry `BatchSpanProcessor`, document these parameters:

~~~text
max-queue-size
max-batch-size
schedule-delay
export timeout
~~~

A larger queue helps absorb brief disruptions but consumes RAM. Larger batches can reduce request count but create larger payloads and consume more memory. Do not increase both without measuring throughput and heap usage.

### 10.2. Tail sampler buffer

The tail sampler holds traces in memory until decision time. Document:

- Pending trace count.
- Trace arrival rate.
- Average/p95 trace size.
- `decision_wait`.
- `num_traces`.
- Traces dropped too early.
- Late-arriving spans.
- Memory limiter and restart behavior.

If `num_traces` is insufficient during traffic spikes, traces can be evicted from the buffer before a decision is made. Increasing `num_traces` increases memory usage; decreasing `decision_wait` risks missing late spans.

### 10.3. Exporter retries are not persistent delivery

Retries help overcome transient network errors but do not turn telemetry into a durable business queue. If a Collector or process stops while data is only in RAM, unexported batches can be lost. If buffering across restarts is required, document the persistent queue and storage lifecycle of the Collector/backend.

## 11. Limits table by tier

| Tier | Limit type | Symptom when exceeded | Where to check |
| --- | --- | --- | --- |
| SDK span | Attribute/event/link count | Metadata discarded | SDK config/logs |
| SDK span | Attribute value length | Strings truncated or dropped | SDK config and trace payloads |
| SDK processor | Queue capacity | Spans dropped before export | Processor metrics/logs |
| Exporter | Timeout/payload | Batch export failures | Exporter logs/metrics |
| Collector receiver | Request size/concurrency | Requests rejected | Receiver logs/metrics |
| Tail sampler | Trace buffer capacity | Traces dropped before decision | Tail sampling metrics |
| Collector exporter | Retry queue | Queue grows, send failures | Exporter metrics/logs |
| Metrics backend | Series/cardinality | Slow ingestion or series rejected | Backend cardinality dashboard |
| Trace backend | Ingestion/index/retention | Traces lost, delayed, or unqueryable | Backend status/quota |

Do not conclude a trace was sampled out solely because attributes are missing or the trace is absent from the UI. Data may have been capped at the SDK, dropped at the Collector, or rejected by the backend.

## 12. Verifying sampling and limits after changes

Every change to sampling or data limits requires a repeatable verification suite.

### 12.1. Before making changes

- Save the current policy version.
- Save the effective configuration of each service and Collector.
- Record baseline spans/second, bytes/second, queue usage, and backend ingestion.
- Record error/slow trace rates and investigative requirements.
- Confirm data classification/allowlist.

### 12.2. After making changes

1. Confirm applications start with the expected config version.
2. Send synthetic requests across module boundaries.
3. Verify trace IDs, parent-child relationships, or span links match design.
4. Verify traces are retained/dropped according to policy.
5. Verify attributes/events/links are not unexpectedly lost.
6. Monitor SDK/Collector queues and export failures.
7. Measure volume and cardinality against baseline.
8. Verify Prometheus scraping and trace backend ingestion.
9. Verify no prohibited data appears in spans/logs/metrics.
10. Store verification evidence and approver sign-off.

### 12.3. Verifying actual sample rates

For probabilistic head sampling, compare eligible root trace count against sampled trace count over a sufficiently large window. Results need not equal the exact probability in every small window.

For tail sampling, use the Collector's decision metrics to inspect traces sampled, not sampled, or dropped per policy. Distinguish:

- Policy vote to sample.
- Final decision after combining policies.
- Traces dropped before decision due to buffer pressure.

A keep policy does not guarantee a trace is ultimately exported if another drop policy, another processor, or the exporter/backend drops the data downstream.

## 13. Example policy documentation by environment

The values below only illustrate how to describe policies, not recommendations for every system:

| Environment | Sampling | Data limits | Retention | Purpose |
| --- | --- | --- | --- | --- |
| Local | 100% under small workload | SDK defaults | Short, local only | Debugging and learning |
| Test/CI | 100% or test-specific policy | Bounded payload | Per test lifecycle | Verifying trace assertions |
| Staging | Higher rate or controlled tail policy | Close to production | Per staging lifecycle | Release validation |
| Production | Approved head ratio or tail policy | Measured allowlist and limits | Per data policy | Incident investigation within stable budget |

### 13.1. Spring Boot production head sampling example

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.1
~~~

If specifying a concrete OpenTelemetry sampler:

~~~yaml
management:
  opentelemetry:
    tracing:
      sampler: parent-based-trace-id-ratio
  tracing:
    sampling:
      probability: 0.1
~~~

Set the sampler and properties according to your actual Spring Boot version. Record the effective configuration because profiles, environment variables, or customizers can override YAML files.

### 13.2. Example temporary override during an incident

A temporary change should have an expiration:

~~~yaml
management:
  tracing:
    sampling:
      probability: 0.5
~~~

The change record must document:

- Incident/ticket and investigative question.
- Affected service/route.
- Old/new rates.
- Start time, expiration, and approver.
- Confirmed Collector/backend capacity.
- Rollback steps and post-rollback evidence.

If using tail sampling, Collector policy changes must also be versioned and reviewed alongside upstream configuration.

## 14. Common documentation mistakes

| Documentation mistake | Consequence | Fix |
| --- | --- | --- |
| Writing only "10% sampling" | Unclear sampler, scope, and parent behavior | Document decision point, sampler, root probability, and propagation |
| Confusing probability with quota | Incorrect expectations on per-minute trace counts | State clearly that it is statistical probability |
| Recording only tail sample rate | Misses ingress load on Collector | Calculate ingress and retained volumes separately |
| Omitting Collector version | Policy/metrics/config may be incompatible | Attach version to policy snapshot |
| Omitting `decision_wait`/`num_traces` | Hard to explain `dropped-too-early` | Document memory budget and tail metrics |
| Omitting span limits | Attributes/events/links lost without explanation | Document SDK limits and inspect runtime config |
| Using trace ID as metric label | Cardinality explodes | Keep IDs in logs/traces, never use as metric tags |
| Logging payloads for debugging | PII/secret leaks and increased storage | Use allowlists, redaction, and synthetic data |
| One retention value for all data | Unclear when logs/traces/metrics are purged | Separate retention by backend and data class |
| No expiry on debug overrides | High sampling persists and drives up cost | Require expiry, owner, and rollback |
| Omitting policy combination logic | Unclear why traces drop despite matching policy | Document keep/drop ordering/combination and test |
| Not updating after release | Profile does not reflect running config | Version profiles and verify effective config |

## 15. Runbook when sampling or data budget is exceeded

### Step 1 — Identify which tier exceeded its limit

- SDK span limits?
- SDK queue or exporter timeout?
- Collector receiver/tail sampler?
- Collector exporter queue?
- Metrics series/cardinality?
- Trace backend ingestion/index/storage?

Do not raise limits before identifying which tier is dropping or rejecting data.

### Step 2 — Determine impact

- Which services and modules are affected?
- Are error/slow traces still being retained?
- Are module spans missing or only attributes?
- Is the queue growing or already dropping?
- Did business request/error rates change?
- Did any sensitive data appear outside the allowlist?

### Step 3 — Choose remediation

| Cause | Remediation |
| --- | --- |
| Sampling too low for incident | Apply a time-boxed increase on a narrow scope or use an appropriate tail policy |
| Collector buffer insufficient | Adjust `num_traces`/`decision_wait` after sizing memory and routing |
| SDK queue full | Check exporter throughput; carefully resize queue or reduce span volume |
| Payload too large | Remove redundant body/SQL/attributes; reduce batch size or value length |
| Backend ingestion overloaded | Reduce volume, scale ingestion, or adjust quotas |
| Metrics cardinality growing | Remove dynamic tags and reduce dimensions |
| Sensitive data exposed | Prevent collection at source, redact, review copies and data-handling procedures |

### Step 4 — Confirm recovery

- Queues return to normal range.
- Export failures/drops stop increasing.
- Smoke-test traces are found according to policy.
- Module spans carry required attributes.
- Metrics cardinality and ingestion stabilize.
- No prohibited fields appear in new telemetry.
- Policy profile and incident record are updated.

## 16. Self-check exercises

**Question 1.** Spring Boot sets `probability=0.1`. Can we require that every 100 requests produce exactly 10 traces? Why or why not?

**Question 2.** A system uses tail sampling to keep all error traces, but the gateway SDK head-drops 90% of traces. Can the Collector keep all errors?

**Question 3.** An application produces 200 root traces/second, averaging 6 spans/trace, with 5% head sampling. Estimate sampled spans/second.

**Question 4.** Why must ingress volume be calculated separately from retained volume when using tail sampling?

**Question 5.** The OpenTelemetry SDK has a span attribute limit of 128. Does this mean any attribute value length is safe?

**Question 6.** Why should `traceId` or `orderId` not be put into metric tags?

**Question 7.** A span lacks an exception event even though the request failed. List possible causes related to data limits/instrumentation.

**Question 8.** A debug override raises sampling to 100%. What fields must the change record contain?

**Question 9.** The trace backend retains data for 30 days. Does that mean all copies of telemetry are deleted after 30 days?

### Answer hints

1. No. `probability` is probabilistic; actual trace counts fluctuate statistically over finite observation windows.
2. No. Traces head-dropped before the Collector cannot be recovered by the tail sampler. Upstream services must send sufficient spans to the Collector.
3. 200 × 6 × 0.05 = 60 sampled spans/second.
4. The Collector must receive and buffer data before deciding; the final keep ratio does not eliminate the ingress load already incurred.
5. No. Attribute count limit and value length are separate limits; very long strings can still inflate payloads if value length is uncapped.
6. They have very high cardinality and can generate millions of time series; use traces/logs to look up specific IDs.
7. The exception was not instrumented as an event, event count limit was reached, sampler did not record the span, exporter/processor dropped it, or instrumentation only set status without adding an event.
8. Scope, owner, incident/ticket, old/new rates, reason, start time, expiry, capacity, rollback, and verification evidence.
9. No. Check logs, exports, backups, replication, and each backend's lifecycle; one system's retention does not automatically purge all copies.

## 17. Sampling and limits documentation review checklist

- [ ] Includes service, environment, owner, version, and review date.
- [ ] Includes decision point and specific sampler.
- [ ] Includes root probability and parent-based behavior.
- [ ] Includes propagation format and relevant upstream/downstream services.
- [ ] Tail sampling documents policies, `decision_wait`, `num_traces`, version, and routing.
- [ ] Includes estimates for traces/s, spans/trace, bytes/span, and storage/retention.
- [ ] Includes SDK limits for attributes, events, links, and value length.
- [ ] Includes Collector receiver, queue, batch, exporter, and backend limits.
- [ ] Includes allowlist/prohibited fields and data classification.
- [ ] Includes metric cardinality rules; never uses trace ID/order ID as labels.
- [ ] Includes separate retention for traces, logs, metrics, buffers, and backups.
- [ ] Includes change owner, approval, expiry, and rollback for debug overrides.
- [ ] Verified sample decisions, dropped spans, queues, and backend ingestion.
- [ ] Confirmed no out-of-policy secrets/PII appear in telemetry.

## 18. Key takeaways

Sampling documentation must specify **who decides, where the decision happens, which traces it applies to, and what data is kept**. Head sampling reduces load early; tail sampling can retain error/slow traces, but the Collector must receive sufficient spans, hold traces in memory, and route all spans of the same trace to the same instance.

Document data limits at every tier: SDK attribute/event/link/value limits, processor queues/batches, exporter payloads/timeouts, Collector buffers, metrics cardinality, and backend ingestion/retention. Estimate volume from trace rate, spans per trace, sampling rate, and bytes per span; for tail sampling, calculate ingress separately from retained data. Finally, enforce allowlists and data minimization, forbid unnecessary secrets/PII, version policies, and attach expiration dates to every temporary override.

### References

- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): default sampling, `management.tracing.sampling.probability`, and OpenTelemetry samplers.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): sampling probability and propagation properties.
- [OpenTelemetry — Trace SDK](https://opentelemetry.io/docs/specs/otel/trace/sdk/): head/tail sampling concepts, span recording, and span limits.
- [OpenTelemetry — SDK Environment Variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/): attribute, event, link count, and value length limits.
- [OpenTelemetry — Configuration Types](https://opentelemetry.io/docs/specs/otel/config/types/): `SpanLimits` configuration and defaults.
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): policies, memory, trace routing, late spans, and dropped-too-early.
- [OpenTelemetry Collector — Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): monitoring queues, receivers, processors, and exporters.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module entry spans and event metrics.
