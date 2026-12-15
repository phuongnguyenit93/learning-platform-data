# Telemetry sampling

In the **Logging and telemetry** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Telemetry sampling** is the deliberate selection of a subset of observability signals to collect, process, transmit, or retain in order to answer questions about performance, reliability, and incidents at a reasonable data volume and cost. Within a module on **data classification and minimization**, sampling must be paired with data inventory, sensitive-data labeling, purpose limitation, masking, retention, deletion, and protection of logs, copies, and test data across the entire lifecycle.

A delivery service handling millions of HTTP requests may choose to keep a small percentage of successful distributed traces while prioritizing requests that fail or are very slow. That saves collector load, network egress, and storage. However, if the application has already attached phone numbers, delivery addresses, raw request bodies, or access tokens to spans/logs before deciding to drop a trace, sensitive data **may already have entered memory, queues, or other systems**. **Sampling is not masking, anonymization, or authorization**, and it does not legitimize out-of-purpose collection.

The numbers, limits, and configuration names in this lesson are illustrative examples for learning, not safe defaults for every system. Data owners, Security/Privacy, and observability teams must determine the obligations, purposes, retention periods, and recipients appropriate to the real context.

> **Principle:** **Do not generate telemetry containing excess data → apply early field allowlists/sanitization → sample only eligible signals → control transport, recipients, access, retention, and deletion.** For security/audit events that policy requires to be recorded in full, a separate reliable mechanism is needed rather than dropping randomly like diagnostic traces.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish logs, metrics, traces, profiles, business events, audit events, and session telemetry.
2. Compare **filtering, redaction, aggregation, sampling, rate limiting, retention, and deletion**.
3. Design **head sampling, tail sampling, probabilistic, deterministic/hash, rate-based, adaptive, stratified, and priority sampling**.
4. Identify **sampling points before/after the exporter** and the risk that data has already crossed a trust boundary even when a trace is dropped.
5. Understand **trace context/parent propagation**, sampling decisions across microservices, buffers, and late spans.
6. Distinguish a **statistically representative sample** from error-prioritized trace sets, and know how to interpret sampling rates and bias.
7. Design telemetry schemas according to **purpose, C/I/A, labels, tenant, field-level restrictions, and obligations**.
8. Separate mandatory security audits from debug/observability sampling.
9. Illustrate configurations using **YAML, Java/Spring Boot, SQL, JSON, pseudocode, and Mermaid**.
10. Restrict **high-cardinality labels, raw URLs, headers, PII, credentials, tracing baggage, and log bodies**.
11. Manage buffers, exporters, telemetry vendors, logs, backups, tests, TTL, deletion, and incident mode.
12. Test sampling correctness, pipeline coverage, privacy regressions, and operational effectiveness.

## 2. Nature of telemetry and sensitive-data risks

| Signal | Example | Risk surface |
|---|---|---|
| **Log** | Request failed, exception summary | Stack traces, SQL params, raw body, and tokens |
| **Distributed trace** | HTTP → DB → Kafka spans | Headers, URLs, baggage, attributes, and links |
| **Metric** | Request count, latency histogram | Labels containing email, phone, or an individual's ID |
| **Profile** | CPU/heap allocations | Stack/class/object strings that may be sensitive |
| **Business event** | Delivery succeeded | Contact, time/location, tenant |
| **Security audit** | Access permission change | Identity, resource, action, outcome requiring protection |
| **Session diagnostics** | Session replay/screenshots | Form fields, users, and image content |
| **AI telemetry** | Prompt/tool/retrieval spans | Prompts/context, sensitive documents, provider recipient |
| **Synthetic probes** | Health check/canary requests | Test headers, endpoints, or tokens |

### 2.1. Do not conflate the purposes of different signal types

A latency histogram may need a route template and status code, but does not need a full `recipient_phone`. An audit of a permission change may need `actorRef`, `resourceRef`, and `decisionRef` within scope. A business event may be a transaction record retained under separate obligations. Simply writing into a "telemetry backend" does not grant the same sampling rights or retention period.

### 2.2. Indirect identifiers can still be sensitive

Opaque `orderRef`, `traceId`, `tenantId`, IP addresses, locations, and correlation IDs can still link back to individuals. Hashed or masked values do not automatically become anonymous data. Maintain appropriate classification/provenance.

### 2.3. Exception paths are often hard to control

An error can automatically pull user input into messages, JDBC query strings, HTTP query parameters, or APM breadcrumbs. Safe error categories and deliberate omission of raw values are required; sampling less does not make out-of-purpose information valid.

## 3. How does sampling differ from other minimization techniques?

| Mechanism | Effect | Does not automatically guarantee |
|---|---|---|
| Projection/allowlist | Generates only approved fields | Remaining fields are no longer sensitive |
| Redaction/masking | Removes/masks part of raw content | Raw did not already enter upstream queues |
| Filtering | Drops events/attributes by predicate | Other channels did not record them |
| Sampling | Selects a subset of observations | Retained samples contain no PII |
| Aggregation | Summarizes counters/distributions | Small groups cannot be reverse-inferred |
| Rate limiting | Protects quota/throughput | Statistically representative samples |
| Deduplication | Reduces duplicate records | Every rare event is retained |
| Retention | Sets retention periods | Not collecting beyond initial purpose |
| Deletion | Disposes of copies past retention rights | Sent copies/backups vanish on their own |
| Authorization | Governs who may do what | Automatically reducing raw data generated |

### 3.1. Sampling does not replace field-level protection

A trace retained at 1% containing a raw phone number still requires protection as sensitive data. If telemetry is not permitted to record phone numbers, they must be **eliminated at the source**, not merely reduced in probability.

### 3.2. Combined mechanisms

A sound flow is typically **do not emit raw body → allowlist attributes → sanitize → sample eligible diagnostics → batch/export → RBAC/ABAC → retention/deletion**. Audit events that must be complete follow a dedicated pipeline that remains field-minimized and fully protected.

## 4. Questions before choosing a sampling rate

Do not pick a 10% rate by intuition. First define:

- Purpose: performance, fault diagnosis, capacity planning, security investigation, or mandatory audit?
- Which signal types may be sampled? Which require full capture?
- Who are the owner, reviewer, recipients, and processing providers?
- Which fields/labels are required? Which fields are prohibited?
- Is an overall error rate needed, or representative traces for debugging?
- Expected detection latency, acceptable loss, and confidence level?
- Breakdown by service, route, environment, region, or tenant scope?
- How do retention schedules, legal holds, and backup data apply?
- When the sampler is overloaded or disabled, what is the drop policy?
- Which tracing SDKs, collectors, and exporters might write raw data elsewhere?
- What checks for privacy, sampling fairness, and statistics are approved?

### 4.1. Example telemetry contract

~~~yaml
telemetry_contract:
  name: order-api-latency
  purpose: request_performance_diagnostics
  owner_role: platform_observability_owner
  signal_types: [trace, metric]
  allowed_attributes:
    - service.name
    - http.route_template
    - http.status_code
    - duration_ms
    - error.category
  forbidden_attributes:
    - raw_request_body
    - authorization_header
    - recipient_phone
    - full_shipping_address
    - payment_credential
    - session_cookie
  sampling_policy_ref: ORDER-TRACE-SAMPLE-DEMO
  retention_schedule_ref: APPROVED_OBSERVABILITY_RETENTION
  approved_recipient: controlled_observability_backend
  access_profile: operations_with_purpose
~~~

The configuration above is an **illustrative policy**, not standard syntax for any particular SDK or vendor.

## 5. Where should the sampler sit in the telemetry pipeline?

~~~mermaid
flowchart TD
    A["Business service / sensitive data"] --> B["Instrumentation contract"]
    B --> C["Allowlist and early sanitization"]
    C --> D["Local tracing SDK"]
    D --> E{"Head sampling"}
    E -->|Drop| F["No downstream trace export"]
    E -->|Keep| G["Collector / bounded queue"]
    G --> H["Optional tail decision"]
    H -->|Keep| I["Approved exporter and backend"]
    H -->|Drop| J["Release temporary trace buffer"]
    I --> K["Access controls + retention + deletion"]
    B --> L["Independent required audit pipeline"]
    L --> M["Audit controls: completeness and integrity"]
    C --> N["Safe aggregate metrics"]
    N --> O["Controlled metrics backend"]
~~~

### 5.1. SDK head sampler

Reduces network/collector load at the source, though the application/instrumentation may still read fields before making a decision. Inspect where attributes are created, span processors, log appenders, and other exporters.

### 5.2. Local/edge collector sampler

Further reduces outbound transmission, though telemetry has already reached the local agent/queue and may sit on disk. Keep local buffers scoped with defined retention.

### 5.3. Central tail sampler

Has context across multiple spans, but raw spans have typically left the service and been buffered in the collector. If the collector/vendor lies outside the approved data boundary, dropping at the tail is **too late** to prevent sharing raw data.

### 5.4. Backend/query sampling

A dashboard displaying only a sample does not prevent the backend from having ingested/indexed raw data. Distinguish reduction at source from reduction at presentation.

### 5.5. Audit and security signals

Audit events required to be complete by policy should not depend on a trace sampled flag; route them through an independent pipeline with completeness monitoring, access controls, tamper controls, and appropriate retention.

## 6. Comparison table of sampling strategies

| Method | Decision point | Benefits | Risks/limitations |
|---|---|---|---|
| Bernoulli random | By probability per eligible event | Easy to estimate if assumptions hold | Misses rare events |
| Head-based | At trace start | Early overhead reduction | Final outcome unknown |
| Tail-based | After a decision window | Prioritizes error/slow traces | Buffering, latency, raw collector exposure |
| Deterministic/hash | Based on trace ID/seed | Consistent across spans | Bias if ID quality is poor |
| Rate-limit | Caps at N events/time | Prevents overload | Retention ratio varies with load |
| Reservoir | Selects n samples from stream/window | Bounded memory | Window and inclusion semantics matter |
| Stratified | Groups by route/error/service | Preserves coverage of rare groups | Requires weights |
| Priority | Keeps events by severity/risk | Good for debugging | Not representative of overall traffic |
| Adaptive | Adjusts p automatically with traffic | Cost flexibility | Time-series comparisons easily distorted |
| Systematic every k-th | By stream order | Simple to implement | Can phase-lock with periodic cycles |
| Hybrid | Combines multiple policies | Balances questions | Double sampling, hard to compute probabilities |

### 6.1. Choose by objective

To compute an overall error rate, you need reliable counters/denominators or a probability sample with weights. To capture traces for debugging rare failures, you need error-aware sampling. To support mandatory privileged-access investigations, you need audit coverage per policy—not random sampling hoping to catch the event.

## 7. Bernoulli probabilistic sampling

Each eligible event has a retention indicator variable \(I_i\) with probability \(p_i\). If all share the same probability \(p\) and are independent:

\[
E[n]=Np
\]

where \(N\) is the total number of eligible observations and \(n\) is the number retained.

### 7.1. Example

With 1,000,000 trace roots and \(p=0.05\), the expected retention is 50,000 root traces. Exactly 50,000 is not guaranteed; actual storage size also depends on spans/bytes per trace.

### 7.2. Rare event miss probability

With \(k\) independent rare events, each retained with probability \(p\):

\[
P(\text{retain no events})=(1-p)^k
\]

If there are only 10 errors and \(p=0.01\), the probability of capturing zero error traces is approximately 90.4%. A 1% trace sampler **cannot serve as a guarantee of detecting every error**.

### 7.3. Independence assumption

TraceId-based sampling shares the same decision across all spans in a trace; tail sampling conditions on errors and latency. Never apply independent Bernoulli formulas as if every span were sampled independently at random.

### 7.4. Sampling rate is not a privacy guarantee

Even if \(p\) is very small, every retained sample must still have an appropriate purpose, label, access control, retention, and data minimization.

## 8. Head-based trace sampling

Head sampling makes its decision at the beginning of a trace, based on trace ID, parent decision, or valid metadata already available.

### 8.1. Strengths

- Reduces span volume sent to the collector early.
- Easier to predict load than buffered tail sampling.
- Can use parent-based trace consistency.
- Useful when successful traffic volume is very high.

### 8.2. Weaknesses

- Cannot yet know whether a 500 error or slow response will occur later.
- Rare errors may fall into dropped traces.
- Other instrumentation may still log raw data via separate paths.
- Parent sampling may depend on an upstream trust boundary.
- Applies properly at the trace-root level; do not treat each span as an independent sample.

### 8.3. Parent-based propagation

Downstream services can inherit the `sampled` flag from the parent to keep trace context consistent. However, **a remote `sampled` flag does not grant permission to record raw fields** and does not replace authorization. Sanitize and enforce policy when crossing a trust boundary.

### 8.4. Sampling does not mean instrumentation never read the data

Some SDKs/appenders/collectors construct attributes before checking the flag; verify actual code/library versions and ensure prohibited fields are never recorded at the point of emission.

## 9. Tail-based trace sampling

Tail sampling makes a decision after observing part or all of a trace within a decision window: errors, latency, services, or approved attributes.

### 9.1. When to use it?

- Need broad capture of 5xx traces or exception categories.
- Need slow traces exceeding a threshold.
- Need to prioritize critical transactions per policy.
- Want to retain a small percentage of successful traces as a baseline.

### 9.2. Costs and limitations

- The collector must receive and buffer spans before dropping.
- Memory/queue/disk buffers may temporarily hold sensitive data.
- Late-arriving spans may be missing when the decision fires.
- Inconsistent collector sharding can split traces across nodes.
- Under collector overload, tail decisions lose coverage or suffer buffer eviction.
- Tail output is skewed toward errors when errors are prioritized; it is not automatically a representative sample.

### 9.3. Privacy-first interpretation

If a raw token has already been sent to a vendor collector, tail dropping does not undo the boundary crossing. Apply allowlists/redaction at instrumentation or the edge prior to transmission.

### 9.4. Do not derive error rate from tail sample counts

Keeping 100% of errors and 1% of successes sharply inflates the error proportion among retained traces relative to real traffic. Use full metric counters/histograms or compute weights from known inclusion probabilities.

## 10. Deterministic sampling via hashing

One approach hashes a sufficiently random trace ID into `[0,1)` and retains the trace if the value is less than \(p\).

### 10.1. Benefits

- Spans sharing the same trace ID receive the same decision.
- Sample decisions are reproducible for debugging and rollouts.
- Reduces dependency on random generator state across instances.

### 10.2. Prerequisites

Trace IDs must have sufficient entropy; the hash algorithm, seed, unsigned numeric handling, and threshold logic must be consistent. Do not derive trace IDs directly from phone numbers, emails, or customer IDs.

### 10.3. Sampling by user ID can introduce bias

If a fixed group of users is repeatedly selected, they are monitored more heavily, increasing linkability and failing to represent users outside that group. Use only with specific purpose/authority; prefer root trace sampling where appropriate.

### 10.4. Hashing does not replace confidentiality

A trace ID or seed, even without a raw phone number, can still correlate activity across services. Avoid metric labels containing individual IDs; retention and access controls still apply.

## 11. Rate-based and reservoir sampling

A rate limiter caps the number of events emitted over a channel per interval; a reservoir maintains a bounded sample count within a window.

### 11.1. Rate limiting

Capping at, say, 100 debug events/sec per category protects CPU, network, and queues during error storms. However, as traffic spikes, the inclusion probability shrinks, so retained log counts **do not indicate the true event count**.

### 11.2. Reservoir

A reservoir can yield a nearly uniform sample over a finite stream when implemented correctly, but over an infinite stream you must define windows/rotation. It will not naturally keep exactly `n` uniformly without accounting for buffer age/lifetime.

### 11.3. Resource guardrails

Rate, memory, disk, retry queues, and concurrent exporters must be bounded. Throttling debug sampling must never cause mandatory audit events to be dropped under the same budget.

### 11.4. Do not use raw identifiers as default keys

Per-tenant quotas may be needed for fairness, yet identity/tenant attributes still require protection; do not emit `customerId` or phone numbers into labels/logs merely to rate-limit.

## 12. Stratified and priority sampling

Stratified sampling divides traffic into strata such as route, status, service, environment, tenant tier, or latency band; priority sampling keeps cases with high diagnostic value.

| Group | Illustrative policy | Purpose |
|---|---|---|
| Normal HTTP 2xx | Trace 1% | Baseline |
| 5xx | Keep higher share within budget | Error debugging |
| High latency | Tail review | Outliers |
| Health check | Drop or sample very low | Noise reduction |
| Business-critical route | Dedicated sampling plan | Availability |
| Authorization failure audit | Full audit pipeline per policy | Evidence |
| Synthetic canary | Verified configuration | Coverage tests |

### 12.1. Rates are examples only

Values like 1%, 10%, or 100% are not defaults. Risk, volume, SLOs, vendor/data location, and retention govern the configuration.

### 12.2. An event may fall into multiple groups

Consider a slow 5xx on a business-critical route; rule precedence and final inclusion probability must be explicit. Never multiply multiple filters ad hoc and claim an unverified rate.

### 12.3. Representativeness

Oversampling errors makes trace count dashboards fail to reflect real traffic distribution. For population estimation, store the sampling policy/stratum and probabilities, or use independent metrics.

### 12.4. Small strata can reveal behavior

A very narrow stratum by customer or location creates inference/linkability risks; avoid broad dashboard access or user-identifying metric labels.

## 13. Adaptive sampling

An adaptive sampler adjusts rates according to load, error patterns, backlog, memory, or incident status to preserve diagnostic value within budget.

### 13.1. Adjustment signals

- Collector queue depth, memory, and dropped spans.
- Incoming traces/sec and bytes/sec.
- Service error rate or SLO burn from safe counters.
- Per-route/error-class coverage.
- Network/storage budgets and provider quotas.
- Ingestion latency and overload thresholds.

### 13.2. Rate changes must be recorded

If yesterday \(p=0.1\) and today \(p=0.01\), a 10x drop in traces does not mean request traffic dropped. Store effective `p`, policy version, start/end times, and sampling decision basis.

### 13.3. Incident mode also has guardrails

When enabling higher sampling, never automatically turn on full HTTP bodies or secrets in traces. Preserve field allowlists, access/retention, and scope; enforce time bounds, approval, and rollback.

### 13.4. Avoid feedback loops

If an adaptive sampler reduces traces under high load, a trace-based dashboard might misread traffic as dropping and erroneously raise sampling again. Use unsampled aggregate counters/metrics or independent control signals to drive adjustments.

## 14. Log sampling: selecting the right log types

Not all logs carry the same value or obligations.

### 14.1. Candidates for sampling

- Repetitive debug entries from healthy requests.
- Request summaries when full counters already exist.
- Repeated health checks.
- Noisy warnings with safe categories and alert counters.

### 14.2. Events that must not be dropped randomly when required in full

- Privileged access/permission changes.
- Sensitive-data access audits under specific obligations.
- Legal hold or retention policy changes.
- Critical deletion/disposition confirmations.
- Security configuration mutations.
- Business records requiring completeness under an approved record schedule.

Which events are mandatory depends on applicable policies, contracts, and regulations—**there is no single universal legal list**. Separate audit logs with minimal schemas and integrity controls from debug streams.

### 14.3. Error storms

Bounded error exemplars can be retained while counters/alerts reflect full error counts. If keeping only 1 error/sec, dashboards must report how many were dropped/aggregated.

### 14.4. Do not use sampling to legitimize raw bodies

If logging a raw `Authorization` header violates policy, sampling at 0.1% is still non-compliant; fix logging at the source.

## 15. Metrics: aggregation is not sampling

Counters and histograms can update on every request and emit aggregates periodically. This is typically far better for SLOs/error rates than extrapolating from error-biased traces.

### 15.1. Safe metrics

- `service.name`, route template, bounded status category.
- Environment, region at approved granularity.
- Operation class and error code without raw user input.
- Aggregated request count and latency histogram.

### 15.2. High-cardinality labels

Do not attach raw customer email, phone, full URL query, session token, or `orderRef` to metric dimensions unnecessarily. High cardinality inflates costs and can turn a metrics backend into a user index. Even `tenantId` sometimes requires access restrictions or aggregation.

### 15.3. Metric sampling and profiling

Some metric collectors use sampling intervals, scrape/drop rules, or periodic profiling. Know the denominator/time window and aggregation method before interpreting values.

### 15.4. Exemplars

Histograms may link to a trace exemplar. Trace IDs remain correlation metadata; UIs must enforce permissions, check expiration state, and deny opening raw traces if the viewer lacks scope.

## 16. Audit completeness and data minimization together

**Not sampling mandatory audits** does not mean logging entire payloads. Audit design must be **complete with respect to required events**, yet **minimal with respect to fields**.

### 16.1. Safe audit schema

An audit event may contain `actorRef`, `resourceRef`, `tenantRef`, `action`, `purposeRef`, `decision`, `policyVersion`, `eventAt`, and `correlationRef`. Avoid raw passwords, tokens, phone numbers, full request bodies, and document contents unless required.

### 16.2. Integrity and availability

The audit pipeline needs managed retries, durability, ordering where required, anti-tamper controls, and loss alerting, isolated from debug sampling quotas. Logs can still be lost during outages; "not sampling" still requires completeness verification.

### 16.3. Audits are not infinite copy stores

Retain per approved retention/hold schedules with narrow access, storage/backup controls, and deletion; do not invoke "security" to retain raw telemetry indefinitely.

## 17. Trace context, baggage, and cross-service correlation

A distributed trace may span an API gateway, Spring Boot service, database client, message broker, and downstream services. Consistent sampling decisions require understanding **trace context**.

### 17.1. Trace ID, span ID, and sampled flag

`Trace ID` links all spans of a request. `Span ID` identifies an individual span. The `sampled` flag in trace context expresses a propagation decision/intent; **it is not a permission or classification**. An incoming request carrying `sampled=true` does not authorize writing every request field into telemetry.

### 17.2. Parent-based policy

Normally the root sampler decides whether to sample a trace, and downstream services follow the parent context for consistency. However, when crossing a trust boundary, a separate policy for remote parents may be needed so external clients cannot drive monitoring costs or inject raw attributes into an inappropriate collector.

### 17.3. Baggage is not a dumping ground for business data

Baggage propagates across HTTP/gRPC/messaging and across many services. Never place phone numbers, emails, addresses, tokens, credit data, or customer profiles into baggage. Evaluated correlation references may be used, but linkability, exposure, and TTL must still be assessed.

### 17.4. Async messaging

A message published from a sampled trace may later be processed by multiple consumers. Define linking semantics, parent extraction, queue delay, consumer sampling decisions, and expiration. Never treat trace context on a message as permission to read the raw payload.

### 17.5. Traces with missing spans have many causes

Head drops, tail buffer timeouts, late spans, network loss, exporter errors, and partial instrumentation all produce incomplete traces. Do not diagnose "downstream service did not run" solely from an absent span.

## 18. Should sampling decide at root trace, span, or event level?

The **sampling unit** changes both statistical meaning and diagnostic quality.

| Unit | Description | Key consideration |
|---|---|---|
| Root trace | Keeps/drops entire trace per root decision | Fits trace context |
| Span | Keeps individual spans independently | Can fragment trace structure |
| Log event | Each log message has its own decision | Logs for one request may be out of sync |
| Request summary | Emits one summary event at request end | Does not replace full distributed trace |
| Session | Selects an application session | Needs proper privacy/consent/context |
| Host profiling sample | Samples by time interval | Does not represent number of requests |
| Metric observation | Samples measurements before aggregation | Must know weights/denominator |

### 18.1. Do not multiply span probabilities as if spans were independent

If a trace is kept at 10% and has 20 spans, you cannot claim the probability of a complete trace is \(0.1^{20}\) if spans inherit the trace decision. Understand the actual mechanism.

### 18.2. Trace root count differs from span count

One trace may contain 50 spans while another has 2. "Keeping 5% of spans" is not equivalent to "keeping 5% of requests." Specify units clearly when calculating cost and coverage.

### 18.3. Logs-to-trace correlation

If logs and traces are sampled independently, many logs will point to dropped traces. Safe `traceId` and sampling metadata can clarify correlation, without inflating log sampling for mandatory events.

## 19. Statistical weights and population estimation

When probability sampling is executed properly and the inclusion probability \(p_i>0\) is known for every eligible event, certain totals can be estimated via **inverse probability weighting**.

### 19.1. Horvitz–Thompson estimator

For variable \(y_i\) on event \(i\), the estimated total is:

\[
\widehat{Y}=\sum_{i\in S}\frac{y_i}{p_i}
\]

If \(y_i=1\), total event count can be estimated. With a uniform rate \(p\), \(\widehat{N}=n/p\). This follows from the sampling design; it is not automatically valid for rate limiting with unknown probabilities or biased tail decisions.

### 19.2. Example

100 sampled successful traces from a stratum with \(p=0.02\) represent in expectation about 5,000 eligible successful requests, **provided** trace roots are the proper population unit, the probability applies to all roots in the stratum, and there is no unrecorded exporter/collector loss.

### 19.3. Ratio estimation

A ratio like error rate needs compatible numerators and denominators. If errors are sampled at 100% and successes at 1%, never compute `errors / total_sampled`. Use weighted sums or full request/error metric counters, verifying assumptions.

### 19.4. Variance formula in the simple case

For \(N\) independent `Bernoulli(p)` trials and total count estimator \(n/p\):

\[
\operatorname{Var}(n/p)=N\frac{1-p}{p}
\]

If \(N\) is unknown, use an appropriate variance estimator; for tail/stratified/cluster sampling use design-specific estimators. Do not treat this formula as universal across all systems.

### 19.5. Confidence intervals must state assumptions

A dashboard showing "P95 estimated from sampled traces" carries uncertainty depending on inclusion, weights, traffic bursts, and missing spans. Do not present high precision when only a handful of samples exist.

## 20. Bias in tail, priority, and adaptive sampling

Outcome-conditional sampling creates **selection bias**, which is very helpful for debugging yet unsuitable for unweighted population statistics.

### 20.1. Error oversampling example

Suppose a system handles 100,000 requests: 1,000 errors (1%) and 99,000 successes. Keeping all errors and 1% of successes yields an expected sample of 1,000 errors + 990 successes. The error fraction in retained traces is roughly 50.3%, very different from the true 1% rate.

### 20.2. "No errors seen" does not prove zero errors

A 1% head sampler can miss every rare error. A tail sampler that loses spans or lacks final status may also drop error traces. Rely on independent counters/alerts with verified coverage.

### 20.3. Adaptive policies vary over time

If `p` changes with load, dividing counts by a single average `p` can mislead. Record effective `p` or policy version/window/stratum in sample metadata—without logging excess raw identifying attributes just for statistics.

### 20.4. Missing-not-at-random

Error storms can fill collector queues, causing dropped spans to cluster during the exact incident window. Observed samples no longer follow a uniform random mechanism. Monitor collector drops/evictions to know the limits.

### 20.5. Label dashboards accurately

Display "sampled traces retained", "estimated requests", and "full metric counters" as distinct metrics; never reuse the same label "requests" across different sources and reliability levels.

## 21. Sampling for service-level objectives (SLO)

Latency/error-rate SLOs require meaningful data on **eligible traffic and denominators**. Trace sampling is useful for diagnosing why an SLO degrades, but is not necessarily the primary SLI source.

### 21.1. Metrics as the foundation

Use safe, fully captured or validated counters/histograms to compute availability, request error ratio, and latency distribution. Exclude health checks and non-user traffic per the SLI contract rather than solely via the sampler.

### 21.2. Traces support explainability

When error rate rises, sampled traces for that error class help pinpoint slow dependencies, exception categories, and span paths. Debugging latency does not require full customer profiles.

### 21.3. Low-volume routes

Low-traffic routes may produce zero traces under low head sampling. Use stratified/minimum-coverage policies or purpose-bound synthetic tests rather than turning on raw payload capture.

### 21.4. SLOs and quotas do not conflict when tiered

Do not let a single storage quota wipe out metrics, traces, and audits together. Separate budgets and priorities by functional requirement.

## 22. Sampling by tenant, region, and fairness

A high-traffic tenant can consume the entire collector budget, leaving smaller tenants unobserved while retaining disproportionate data from the large tenant.

### 22.1. Sampling fairness

Stratify by tenant class, route, or workload, setting minimum/maximum quotas aligned with risk and data purpose. Still, do not enable arbitrary per-customer telemetry without authority.

### 22.2. Multi-tenant isolation

From instrumentation through collector/backend, isolate tenant scopes and query permissions. Sampling does not replace tenant-level authorization. Tenant A's trace must never be readable by Tenant B or unauthorized operators simply because they share a backend.

### 22.3. Key cardinality

Do not expose raw tenant IDs as public metric labels where leakage could occur; use approved dimensions or scoped labels. Tracing may require `tenantRef` for authorization checks, treated as controlled metadata.

### 22.4. Region and data residency

Before shipping telemetry to a centralized vendor, assess location, provider, recipients, and classification. Tail sampling hosted at the vendor may occur too late to restrict export of sensitive raw attributes.

## 23. Confidentiality and field protection before sampling

The most effective control is **reducing attributes at instrumentation** before sampling occurs.

### 23.1. Fields that generally require strict restriction

- `Authorization`, `Cookie`, `Set-Cookie` headers.
- Access tokens, API keys, client secrets, passwords.
- Payment credentials and sensitive financial details.
- Recipient phone, email, full address, identity documents.
- Raw JSON/bodies, multipart uploads, request/response attachments.
- SQL bind values and database query literals containing user input.
- Full URLs with query parameters or path-embedded IDs.
- Uncontrolled exception messages.
- AI prompts/retrieved documents/tool outputs containing user data.
- Session replay keystrokes, images, and form entries.

### 23.2. Replace with safer fields

| Avoid logging by default | Alternative for diagnostic purpose |
|---|---|
| Raw HTTP URL with phone/query | Approved route template |
| `Authorization` header | Auth decision category/status |
| Full SQL query with literals | Sanitized statement category/query name |
| Customer name/phone | Controlled opaque reference if truly needed |
| Raw request/response JSON | Payload size, schema version, error code |
| Shipping address | Coarse-grained region if purpose requires |
| Unbounded exception text | Bounded error category/class |
| Raw prompt | Model operation category, duration, token counts |
| Body of failed upload | File size/type and validation status |

### 23.3. Redaction must default-deny new fields

Schema changes can introduce new fields in JSON auto-instrumentation. Blacklists easily miss new fields. Prefer allowlists and contract tests; unknown labels must be reviewed prior to release.

### 23.4. Do not treat regex redaction as complete

Regexes can miss Unicode variants, encodings, nested JSON, images, encrypted files, secret formats, or edge cases. Test redaction with synthetic canaries as defense-in-depth, never as a substitute for source field omission.

## 24. Java/Spring Boot: safe instrumentation with structured fields

In Spring Boot, code should log **bounded categories and evaluated correlation references**, rather than stringifying entire request objects.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

@Component
public final class SafeOrderTelemetry {
    private static final Logger log =
        LoggerFactory.getLogger(SafeOrderTelemetry.class);

    public void recordLookupResult(
        String operationCategory,
        String httpRouteTemplate,
        String resultCategory,
        long durationMillis
    ) {
        // Inputs must be bounded or chosen from approved enums,
        // not arbitrary user-controlled values.
        String op = allowedOperation(operationCategory);
        String route = allowedRoute(httpRouteTemplate);
        String result = allowedResult(resultCategory);

        log.info(
            "order_lookup op={} route={} outcome={} duration_ms={}",
            op, route, result, durationMillis
        );

        // Never log order entity, request body, phone,
        // address, credentials or raw exception message.
    }

    private String allowedOperation(String value) {
        return "LOOKUP".equals(value) ? "LOOKUP" : "OTHER";
    }

    private String allowedRoute(String value) {
        return "/orders/{orderRef}".equals(value)
            ? "orders_detail"
            : "other_route";
    }

    private String allowedResult(String value) {
        return "SUCCESS".equals(value) ? "SUCCESS"
             : "NOT_FOUND".equals(value) ? "NOT_FOUND"
             : "DENIED".equals(value) ? "DENIED"
             : "ERROR";
    }
}
~~~

### 24.1. UI masking is not sufficient

Backend logs can run before the UI, or even when a response is never rendered. DTO and tracing instrumentation need their own data contract.

### 24.2. Bounded attributes

Even allowed fields such as `operationCategory` must be bounded/enumerated—never attach unbounded user input as metric labels or trace attributes.

### 24.3. Logging frameworks do not automatically protect data

Logback, SLF4J, APM agents, or OpenTelemetry may dispatch data to multiple appenders/exporters. Audit configs, auto-instrumentation dependencies, and serialized output in tests.

## 25. Java/OpenTelemetry: SDK head sampling

The following Java snippet uses **familiar OpenTelemetry Java SDK APIs** to illustrate parent-based trace ID ratio sampling. Dependencies, imports, SDK setup, and library versions must be verified against the real project.

~~~java
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.samplers.Sampler;

public final class TracingSamplingExample {
    public static SdkTracerProvider createTracerProvider() {
        Sampler probability = Sampler.traceIdRatioBased(0.05);

        Sampler parentAware = Sampler.parentBased(probability);

        return SdkTracerProvider.builder()
            .setSampler(parentAware)
            .build();
    }
}
~~~

### 25.1. What is being decided?

This sets a 5% rate for root traces per the sampler logic, with parent-aware behavior for incoming parent contexts. It does not mean 5% of all logs, metrics, or requests across every service, nor only 5% of sensitive data traversing components.

### 25.2. Parents from remote contexts

Assess trust and cost policies if downstream receives `sampled=true` from external clients. Remote parent behavior can be tuned within your SDK/OTel security review capabilities; do not assume one configuration fits all versions.

### 25.3. Exporter and resources are omitted from the snippet

The snippet only constructs a provider with a sampler. Production code needs provider lifecycle management, instrumentation, exporters, batching, limits, service resources, and shutdown cleanup. Never treat this snippet as production configuration.

### 25.4. Do not attach sensitive attributes speculatively

Never call `span.setAttribute` with raw contacts/tokens on the assumption the trace will probably be dropped. Maintain source sanitization and span limits.

## 26. Java: controlled probabilistic event sampling

This plain Java example illustrates **independent diagnostic event sampling** (not consistent distributed trace decisions). Do not use it for mandatory audit events.

~~~java
import java.util.concurrent.ThreadLocalRandom;

public final class DiagnosticEventSampler {
    private final double probability;

    public DiagnosticEventSampler(double probability) {
        if (Double.isNaN(probability)
                || probability < 0.0
                || probability > 1.0) {
            throw new IllegalArgumentException("INVALID_PROBABILITY");
        }
        this.probability = probability;
    }

    public boolean shouldKeep() {
        return ThreadLocalRandom.current().nextDouble() < probability;
    }

    public static void main(String[] args) {
        DiagnosticEventSampler sampler =
            new DiagnosticEventSampler(0.05);

        // Only create a safe, bounded event after deciding.
        if (sampler.shouldKeep()) {
            System.out.println(
                "diagnostic_event=ORDER_LOOKUP_OK route=orders_detail"
            );
        }
    }
}
~~~

### 26.1. Deciding before creating the event

The example avoids constructing a raw payload before `shouldKeep`; in practice, business logic has already run and other attributes may exist in memory. Sampling never replaces access control.

### 26.2. Never use random samplers for mandatory security logs

Events requiring completeness must flow through a durable pipeline governed by audit policy.

### 26.3. This is not a standard trace sampler

Each `shouldKeep` call makes an independent decision; calling it per span breaks trace continuity. For distributed traces, use the SDK, trace ID, and appropriate parent propagation.

## 27. YAML sampling policy with classification and retention

The template below is an **illustrative schema for design discussion**, not configuration automatically understood by an OpenTelemetry Collector.

~~~yaml
telemetry_sampling_policy:
  id: ORDER-OBSERVABILITY-DEMO
  version: 3
  state: illustrative_not_approved
  module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  governance:
    owner_role: platform_observability_owner
    steward_role: telemetry_data_steward
    security_review_role: data_security
    approved_purpose: performance_and_fault_diagnostics
    vendor_recipient_review: required_if_external

  signals:
    traces:
      default_mode: parent_based_trace_id_ratio
      root_probability: 0.05
      tail_evaluation: where_approved
      require_known_route_template: true
    logs:
      debug_sampling: allowed_on_approved_categories
      security_audit_sampling: prohibited_when_full_audit_required
    metrics:
      use_bounded_labels: true
      prefer_aggregate_counters: true
      use_trace_sample_for_sli_denominator: false

  allowed_attributes:
    - service.name
    - http.route_template
    - http.status_code
    - duration_ms
    - error.category
    - deployment.environment

  forbidden_by_default:
    - raw_request_body
    - raw_response_body
    - http.authorization
    - http.cookie
    - customer_email
    - recipient_phone
    - full_shipping_address
    - payment_credential
    - raw_sql_parameters
    - unreviewed_prompt_or_tool_payload

  sampling_rules:
    - group: healthy_high_volume
      mode: probabilistic
      probability: 0.01
    - group: errors_with_safe_metadata
      mode: priority_tail
      quota: approved_bounded_budget
    - group: slow_transactions
      mode: latency_tail
      threshold_ref: approved_latency_policy
    - group: required_security_audit
      mode: dedicated_unsampled_audit_pipeline

  security:
    minimize_before_sampler: true
    prevent_raw_sensitive_fields_at_source: true
    collector_buffer_access: restricted
    cross_tenant_query: prohibited
    trace_context_is_not_authorization: true
    external_egress_requires_policy: true

  retention:
    traces_schedule_ref: APPROVED_TRACE_RETENTION
    diagnostic_logs_schedule_ref: APPROVED_LOG_RETENTION
    security_audit_schedule_ref: APPROVED_AUDIT_RETENTION
    temporary_buffers_ttl: bounded_and_verified
    backups_and_exports: included_in_data_map
    deletion_propagation: required_when_applicable

  quality:
    record_effective_probability: true
    record_sampling_policy_version: true
    monitor_dropped_and_evicted_signals: true
    distinguish_sampled_from_full_counts: true
    test_low_volume_and_error_strata: true
    test_sensitive_canaries: synthetic_only
    review_unknown_labels: true

  incident_mode:
    higher_sampling_requires_approval_and_scope: true
    default_raw_payload_capture: prohibited
    revert_after: approved_short_window

  change_triggers:
    - new_telemetry_field
    - new_provider_or_region
    - new_sdk_or_collector_version
    - retention_or_classification_change
    - error_rate_or_slo_changes
    - privacy_incident
    - high_cardinality_or_queue_overflow
~~~

### 27.1. There is no "5% allows sending PII"

Regardless of `root_probability`, `forbidden_by_default` remains enforced. Sampling reduces record count; it does not downgrade classification.

### 27.2. Versioned field catalogs

When a Spring Boot or SDK upgrade adds HTTP headers or DB query fields, contracts need regression tests and review; never let auto-instrumentation silently widen scope.

### 27.3. New recipients constitute sharing

Moving a collector from self-hosted to SaaS or another region changes the recipient/processing context and requires data mapping and controls, not just changing an endpoint URL.

## 28. Collector pipeline and tail sampling: logical structure

A collector may contain receivers, processors, and exporters. Their ordering determines **what is held within which boundary**.

~~~mermaid
flowchart LR
    A["Approved SDK exporter"] --> B["Receiver"]
    B --> C["Early attribute filtering / redaction"]
    C --> D["Memory limiter and bounded queue"]
    D --> E["Trace-aware tail sampler"]
    E --> F["Batch"]
    F --> G["Scoped exporter"]
    G --> H["Controlled telemetry storage"]
~~~

### 28.1. Do not assume the pipeline above is always optimal

Processor ordering, tail processor semantics, redaction features, and queue behavior depend on product and version. Inspect actual configs and test. Most importantly: data not permitted for sharing must be removed **before crossing a trust boundary**.

### 28.2. Trace affinity in tail sampling

If spans of the same trace land on different collector replicas, each instance decides on an incomplete trace. Use proper routing/affinity/collective design and measure incomplete traces.

### 28.3. Bounded tail buffers

Decision windows, max traces in memory, eviction, and late-span policies can drop data right during traffic peaks. Sampler telemetry must emit health metrics without creating raw PII.

### 28.4. Early redaction does not make raw ingestion at the receiver safe

A receiver may read serialized payloads before processors run; if the receiver belongs to an external vendor, raw data has already crossed the boundary. For sensitive fields, sanitize at the source/edge before transmission.

## 29. SQL: estimating totals and rates from probability samples

Assume a reporting table contains **safely normalized root trace samples**, each with `inclusion_probability` accurately recorded per the sampling design.

~~~sql
SELECT
    service_name,
    route_template,
    SUM(1.0 / inclusion_probability) AS estimated_requests,
    SUM(
        CASE
          WHEN result_category = 'ERROR'
          THEN 1.0 / inclusion_probability
          ELSE 0.0
        END
    ) AS estimated_errors
FROM governed_trace_samples
WHERE observed_at >= :window_start
  AND observed_at < :window_end
  AND inclusion_probability > 0.0
  AND sample_unit = 'ROOT_TRACE'
GROUP BY service_name, route_template;
~~~

### 29.1. Prerequisites before interpretation

- Every eligible event has an inclusion probability defined by design.
- Retained samples accurately record final inclusion probability.
- No unrecorded exporter/queue drops skew actual inclusion.
- Events within each group share a consistent sampling unit.
- Do not use outcome-conditional tail rules without properly computing inclusion.

### 29.2. Estimated ratios

`estimated_errors / estimated_requests` can be computed when both share the same population and sampling design. For high-confidence metrics, compare against full metric counters; do not assume a ratio of estimates is strictly unbiased.

### 29.3. Do not output raw identifiers

`service_name` and `route_template` must be allowlisted; never group by raw user URLs or query parameters. If output goes to external recipients or groups are very small, review for inference risks.

## 30. SQL: separating full traffic counters from trace samples

A dashboard may keep metric counter/histogram sources separate from trace exemplar sources.

~~~sql
SELECT
    minute_bucket,
    service_name,
    route_template,
    SUM(request_count) AS total_requests,
    SUM(error_count) AS total_errors
FROM governed_request_metrics
WHERE minute_bucket >= :window_start
  AND minute_bucket < :window_end
GROUP BY minute_bucket, service_name, route_template;
~~~

Never substitute `COUNT(*)` over `governed_trace_samples` for `total_requests` when traces are sampled or tail-biased. Define metric aggregation intervals, reset semantics, missing-scrape handling, and source coverage before using SLOs.

### 30.1. This query still has limits

If metric ingestion has gaps or incomplete labels, counts are still biased. "Full counters" means instrumentation measures the full contract population and monitors drops/resets—not an infallible magic source.

### 30.2. Sample counts must accompany actual rates

Add columns such as `sample_policy_version`, `effective_p`, `dropped_by_reason`, and `collector_coverage` to explain why `n` varies week over week.

## 31. Effective rate across multi-tier sampling

Many systems run an SDK head sampler followed by tail sampling or dropping at the collector.

### 31.1. Two simple independent selections

If each root trace is kept at layer A with probability \(p_A\) and layer B independently samples arriving traces with \(p_B\), overall inclusion is approximately:

\[
p_{\mathrm{end}}=p_Ap_B
\]

Independence and identical population units are crucial. If layer B prioritizes errors or rate-limits under load, you cannot apply a single fixed \(p_B\) across all traces.

### 31.2. Head-dropped traces cannot be recovered

A tail sampler never sees traces dropped by the SDK upfront; tail sampling cannot retain every error if upstream head sampling already discarded unknown failures. Hybrid designs must address this tradeoff via separate metrics/events or targeted coverage mechanisms.

### 31.3. Parent propagation creates differing probabilities across spans

If an external parent supplies a `sampled` decision, inclusion depends on the source and trust boundary. Sampled root traces and total retained spans may not scale proportionally.

### 31.4. Record versions and decision reasons

To keep dashboards explainable, store sampler path, effective policy version, stratum, and decision outcomes as safe metadata. Never add raw identity merely to debug sampling.

## 32. Sampling logs, traces, and metrics simultaneously

A successful request may:
- Increment a metric count of 1 by route/status.
- Have its trace kept at 1% per policy.
- Have debug logs kept under a rate limit.
- Emit a security audit event if a mandatory audited action occurred.

### 32.1. Multiple telemetry streams do not deduplicate themselves

A tracing SDK may emit spans while the application logger also writes a correlation ID, and an APM agent may capture both. Inventory producers/exporters to avoid retaining duplicate raw copies.

### 32.2. Cross-signal correlation

A log carrying a `traceId` whose trace was dropped is normal when schema/retention allows. UIs should display "trace not sampled/expired" rather than implying downstream services failed to execute.

### 32.3. Error exemplars vs. total error count

Keep a bounded set of error traces for debugging while maintaining full `error_count` metrics within budget. Never treat error trace sample counts as actual incident counts.

### 32.4. Observe the sampler itself

Sampler health metrics should track `input_events`, `eligible_events`, `sampled_events`, `dropped_by_sampler`, `dropped_by_overflow`, `buffer_evictions`, and `unknown_count` using safe labels. Never emit raw content in metrics.

## 33. Profiling, session replay, and synthetic telemetry

Not every signal shares the same sampling unit. CPU profiling samples by time; session replay samples by session; synthetic monitoring actively generates requests.

### 33.1. Profiling

CPU/heap sampling captures a subset of stack traces or allocations to find hotspots. It does not replace trace sampling; depending on the tool, a profiler may inspect strings, class names, or heap snapshots containing sensitive data.

### 33.2. Session replay

Session replay can capture keystrokes, text fields, screens, images, form inputs, or network activity. Sampling 1% of sessions without masking still records sensitive entries in the selected sessions. Apply early masking, region/provider reviews, contextual user transparency/consent, TTLs, and exclusion of unnecessary screens/fields.

### 33.3. Synthetic monitoring

Synthetic requests may use fake accounts, canary fields, or test credentials. Never use production secrets in synthetic telemetry. Ensure test data and logs have owners/TTLs and do not trigger false security alarms or leak fake payloads to real partners.

### 33.4. Per-user sampling carries fairness risks

Repeatedly selecting the same subset of users subjects them to disproportionate observation and increases linkability. Evaluate purpose, consent/legal basis where applicable, session duration, retention, and aggregate alternatives.

### 33.5. Do not confuse profiler sample counts with request rates

A CPU profiler recording 100 samples does not mean 100 HTTP requests; interpret sampling frequency, time dimensions, and tool-specific aggregation properly.

## 34. Data security across telemetry pipelines and vendors

A telemetry pipeline may include applications, sidecars, collectors, queues, data processors, cloud vendors, SIEMs, data lakes, and dashboards. Each component may store **raw or derived copies**.

### 34.1. What must the data map record?

- Producers and auto-instrumentation libraries.
- Allowed fields and sensitive-field labels.
- Collector endpoints, regions, and processing authority.
- Buffers, queues, retry storage, and disk spools.
- Exporter destinations and external vendors.
- Transform/redact/sample stages and their execution order.
- Raw, masked, aggregated, and sampled representations.
- Access roles and tenant isolation.
- Retention schedules, archives, backups, and deletion.
- Rehydration, query exports, and incident evidence.

### 34.2. A monitoring vendor is still a recipient

If traces contain personal data or business secrets, sending them to a vendor constitutes scoped sharing/processing. Sampling at 1% does not waive obligations around data location, controls, access, subprocessors, and retention.

### 34.3. Collector config drift

An instrumentation upgrade can silently turn on HTTP headers, full URLs, or SQL query values. Enforce field allowlist tests, configuration diff reviews, and runtime synthetic canary checks.

### 34.4. Incident forensic copies

During investigations, traces may be exported into tickets or notebooks. These are new copies requiring classification, owner, TTL, and access control. Never forward raw APM snapshots organization-wide.

## 35. Collector buffers, queues, and retry copies

A telemetry signal may be sampled or dropped only after sitting in a buffer. Know **where data lived, for how long, and whether it spilled to disk**.

### 35.1. Commonly overlooked locations

| Location | Risk | Control |
|---|---|---|
| SDK in-memory queue | Raw attributes sit in RAM | Limits, early sanitization |
| Batch processor | Events queued for export | Max batch/age, scoped process memory |
| Tail buffer | Undecided traces | Decision window, memory bounds |
| Retry queue | Signals failing delivery | TTL, encryption/quota, cleanup |
| Disk spool/WAL | Temporary storage during outages | Encryption, ACL, retention |
| Kafka/topic | Long-lived telemetry payloads | Broker retention and tenant scope |
| Collector logs | Debug in/out payloads | Do not log raw batches |
| DLQ | Failed payload serialization | No raw by default, evidence controls |
| Vendor ingress | Raw data prior to backend sampling | External recipient review |
| Backup snapshots | Backed-up buffer/queue files | Backup scope and restore deletion gates |

### 35.2. Dropping does not always wipe memory immediately

A sampler dropping a span does not guarantee all memory references/buffers are zeroed instantaneously. Design for ephemeral lifetimes and avoid unnecessary persistent copies.

### 35.3. Resource pressure

A tail sampler can lose traces via buffer eviction, creating bias precisely during incidents. Monitoring must distinguish `policy_drop` from `overload_drop`, or dashboards will misjudge reliability.

### 35.4. Encryption does not justify indefinite retention

An encrypted queue is still a data store needing retention and ownership. Enforce cleanup policies, access controls, and audits; never let spools hold raw data indefinitely when exporters fail.

## 36. Retention and deletion of sampled telemetry

Once telemetry is retained, it becomes an asset with its own lifecycle. Sampling does not automatically establish a different retention period.

### 36.1. Distinct record families

- Debug traces may need a different TTL than security audits.
- System logs may differ from application exception logs.
- Profiles, session replays, and AI traces may be more sensitive than metric aggregates.
- Incident evidence may carry a valid hold for a specific case.
- Searchable raw traces differ from aggregated dashboards.

Never assign one blanket retention solely by tool name or a Confidential/Restricted tier.

### 36.2. When purpose ends

Identify remaining log/trace exports, dashboards/snapshots/indexes, collector spools, backups, and partner/vendor copies. Execute disposition per schedules, holds, and actual provider support—not merely hiding traces in the UI.

### 36.3. When a valid deletion request arrives

If telemetry contains subject data, apply controlled search/lineage, evaluate permissions and retention exceptions, delete or restrict processing of in-scope copies, and track status and evidence. Do not index raw phone numbers in a SIEM just to search deletion requests.

### 36.4. Deletion vs. backup retention

A backup snapshot may contain out-of-purpose logs without supporting per-record edits. Enforce rotation, access restrictions, restore tombstones, and policy transparency regarding physical limits; never claim instant erasure without verification.

### 36.5. Sampling policy changes do not authorize resurrecting data

Raising `p` today does not permit reading historical raw request bodies from backups to "fill missing traces" once purpose/authority has expired. Any historical reprocessing must check current obligations.

## 37. Data subject protection, log redaction, and error remediation

Telemetry frequently contains indirect identifiers, so privacy/data-protection workflows must assess identifiability and access controls.

### 37.1. Finding when raw PII leaks

If a detector spots `recipient_phone` in traces, log a finding recording source service, attribute path, exporter, label/purpose, and an authorized `evidenceRef`. Fix instrumentation to stop emitting the attribute, then remediate stored copies per policy.

### 37.2. Do not rely on regex alone

Phone numbers, emails, or secrets can hide inside nested JSON, URL-encoded queries, Unicode, exception logs, or OCR images. DLP detection is defense-in-depth; field allowlists and source minimization remain primary.

### 37.3. Separate incident evidence from routine telemetry

If a raw trace is preserved as investigation evidence, bind it to case/hold scope, actor rights, retention schedule, and minimal evidence—never paste full traces into broad chats/tickets.

### 37.4. Do not use sampling to minimize remediation obligations

Out-of-purpose collection of even 10 records still requires proper remediation. Sampling ratio does not absolve the data owner of responsibility for those records.

## 38. Securing trace correlation and post-hoc queries

Telemetry backends often allow querying by `traceId`, user attributes, URLs, or request headers. Query capabilities are themselves a leakage surface.

### 38.1. Need-to-know on queries

Operations may view P95 latency and error categories, without automatically reading every raw attribute of other tenants' traces. Enforce resource/tenant scoping, field-level masking, and backend access auditing where supported.

### 38.2. Trace links and exemplars

A metric exemplar link to a trace can lead viewers into sensitive data. Prevent permission bypass via deep links or bearer URLs; detail views must reauthorize the user.

### 38.3. Query exports and saved dashboards

CSV exports from a tracing backend, screenshots, notebooks, email subscriptions, and saved query results are new copies requiring purpose and TTL. Do not let exports outlive the source retention without review.

### 38.4. Query inference

If a dashboard allows drilling down to very small groups or filtering across many dimensions, viewers can infer an individual customer's actions even without raw IDs. Enforce output granularity, low-count suppression, and access controls.

## 39. Overload, failures, and safe modes

Samplers must respond to failures **without breaking incident detection or opening raw logging**.

### 39.1. Failure modes

| Failure | Effect | Action |
|---|---|---|
| SDK sampler misconfigured | Drops nearly all traces | Config tests + health metrics |
| Collector queue full | Overload drops | Metrics/alerts and scoped capacity |
| Tail buffer evicted | Missing rare events | Bound/monitor trace decisions |
| Trace sharding broken | Partial traces | Trace affinity/rebalancing |
| Exporter retries stall long | Raw disk backlog | TTL, size limits, encryption, cleanup |
| Vendor outage | Missing observations | Fallback/backpressure per signal policy |
| Regex sanitizer misses field | Sensitive attribute escapes | Source allowlist, incident response |
| Metrics cardinality explosion | Cost/availability hit | Dimension constraints and alerts |
| Remote parent spams `sampled=true` | High collector load | Trust policy + rate limits |
| Audit pipeline shares debug quota | Critical evidence lost | Separate budgets/durability |
| Retention job fails | Old traces persist | Expired-not-disposed metrics |
| Restore replays old telemetry | Old raw fields re-exposed | Current access/deletion gates |

### 39.2. Fail open vs. fail closed

No single choice fits all cases. Optional debug traces can drop when privacy controls cannot be verified, whereas mandatory audits may need durable queues and alerting/fail-closed behavior per business design and obligations. Decisions require an approved threat model/availability tradeoff; never fall back to raw logging.

### 39.3. Do not mask data gaps

A dashboard missing metrics/traces due to collector failure must display gap/unknown status rather than collapsing 0 samples into 0 errors. Maintain independent health signals where feasible.

### 39.4. Do not extend retention dynamically under load

To save quota, never shunt raw traces into an unmanaged long-term bucket. Trim fields, adjust sampling on eligible data, and enforce scheduled retention.

## 40. Incident mode: increasing sampling responsibly

During incidents, operations teams often want 100% sampling. While helpful, it also multiplies telemetry records.

### 40.1. Procedure before increasing sampling

1. Identify `incidentRef`, accountable operator, and approved scope.
2. Target exact signals needing elevation: route, service, environment, status category.
3. Verify field allowlists/sanitization remain active.
4. Check collector capacity, storage/vendor egress, memory, and quotas.
5. Set a time window, rollback trigger, and owner.
6. Record the sampling policy version and effective `p`.
7. Ensure the security audit pipeline suffers no quota-induced loss.
8. Monitor trace completeness/health while elevated.
9. Terminate incident mode on schedule and clean up extra copies.
10. Review whether instrumentation changes are needed to prevent raw leakage.

### 40.2. Not every failure requires full bodies

A 500 error can be diagnosed via error code, dependency timeout, method/route, status, and sanitized exception type. Raw customer payloads rarely justify their risk.

### 40.3. Tail sampling can help during incidents

Retaining more slow/error traces aids debugging, yet the collector still receives the spans. If the provider is not authorized to process raw data, sanitize before transport.

### 40.4. Post-incident

Reconcile retention for high-volume incident traces, session captures, exports, and ticket attachments. Never allow a "temporary debug mode" to become permanent configuration.

## 41. Measuring sampling effectiveness and probabilistic testing

A policy that accurately forecasts cost and coverage requires **telemetry on the sampler itself** and tests matching the true sampling unit.

### 41.1. Key metrics

- Eligible root traces/events count.
- Retained count by policy/stratum.
- Effective `p` per time window.
- SDK drops vs. collector drops/queue evictions.
- Trace completeness and late spans.
- Exporter success/failure and bytes in/out.
- Collector memory/CPU/disk spool usage.
- High-cardinality attribute violations.
- Sensitive synthetic canaries detected.
- Required audit coverage and gaps.
- Storage volume, retention lag, and copy counts.

### 41.2. Rate testing with acceptance intervals

For Bernoulli \(p=0.1\) over \(N=100{,}000\) synthetic independent root trace IDs, expected \(n=10{,}000\) with standard deviation:

\[
\sigma=\sqrt{Np(1-p)}\approx 94.9
\]

Test observed rates within statistically grounded tolerances; do not assert an exact 10,000 match. Test inputs must use realistic trace IDs without artificially forcing the distribution.

### 41.3. Testing rare events

If policy requires keeping high-priority errors, generate synthetic error traces across routes/sources to verify actual tail decisions under buffer load and late spans—not only healthy 2xx paths.

### 41.4. Testing effective inclusion

In multi-tier sampling, test policy combinations and parent behavior. Never trust config `p` alone while ignoring exported/retained counts.

### 41.5. Do not evaluate privacy by byte reduction

Reducing bytes by 90% proves nothing about PII absence. Explicitly test forbidden attributes at final output and pre-export trust boundaries.

## 42. Telemetry sampling test matrix

| Test case | Expected result |
|---|---|
| High-volume HTTP 2xx, ratio sampling | Retained rate matches design within tolerance |
| Rare 5xx trace and tail priority | Covered per policy and quota |
| Head sampler drops error trace | Metrics still record actual error count |
| Multi-span trace | Parent/trace decision consistent per contract |
| Remote `sampled` flag from untrusted client | Grants no extra permissions/raw fields |
| Low-entropy `traceId` | Sampling distribution test flags skew |
| Async producer/consumer link | Propagation/retention stay within scope |
| Collector replicas split spans of same trace | Incomplete trace detection/routing works |
| Tail buffer timeout | Coverage/late-span status accurate |
| Collector overload | Drops/evictions measured and alerted |
| Adaptive `p` changes hourly | Dashboard distinguishes traffic from sample count |
| Error oversampling | SLI ignores raw error fraction of sample |
| Head 10%, downstream 20% | Effective rate computed accurately when independent |
| Rate limiter caps at N logs | Counter reflects all eligible errors if required |
| Windowed reservoir | Inclusion method and window verified |
| Email appears in metric label | Privacy regression FAIL |
| Raw URL query contains phone | Sanitized route template; raw not exported |
| `Authorization` header captured | Forbidden field FAIL |
| SQL bind parameter contains token | Raw query literals not logged |
| Unknown new field in DTO | Not auto-added to allowlist |
| Exception message contains customer data | Safe error category or filtered |
| Trace ID used as user key | Linkability review triggered |
| RAG prompt/context in span | No out-of-scope raw text |
| Session replay has sensitive form field | Masked/excluded before capture |
| Profiling snapshot contains raw string | Source/tool/retention reviewed |
| Collector disk spool holds raw past TTL | Retention/cleanup FAIL |
| Exporter retry queue fills up | Gap alert fired, no silent success |
| New vendor in different region | Recipient/data map review triggered |
| Cross-tenant dashboard query | Authorization DENY |
| Trace exemplar link bypasses permissions | DENY |
| Saved report/export holds raw traces | Export lifecycle controls applied |
| Debug logging boosted to 100% in incident | Time-boxed, no raw fields |
| Mandatory audit sampled by trace flag | FAIL |
| Audit pipeline downtime | Completeness gap alerts fired |
| Sampling config rollback | Policy version/metrics explain shift |
| Synthetic canary secret appears in backend | Privacy incident/regression FAIL |
| Trace deleted but search index/export remains | Deletion propagation incomplete |
| Vendor backend delete API returns accepted | Tracked as pending until actual outcome |
| Backup restore resurrects disposed trace | Restore gate FAIL |
| `DEBUG` log level enabled app-wide | Guardrails/approval required |
| Full metrics but missing scrapes | SLI quality gap displayed |
| Small-group metric dimension | Inference/aggregation review |
| Quarantined raw event in SIEM | Evidence retention/owner controlled |
| Zero samples because sampler offline | Dashboard shows `UNKNOWN`, not "0 errors" |

### 42.1. Unit tests are insufficient

A random function returning near `p` does not prove data is sanitized before export or audits are protected. Run integration tests from instrumentation → collector → backend.

### 42.2. Negative and positive testing

Prove retained traces remain diagnostically useful while raw credentials/PII stay out. A sampler dropping 100% of traces looks safe on paper yet fails observability requirements.

### 42.3. Test with synthetic data

Never embed production card numbers, tokens, or real customer details in test fixtures to verify scanners. Use approved synthetic canaries in controlled environments.

## 43. Case study: telemetry sampling for a delivery system

### 43.1. Context

A platform comprises an API Gateway, Order Service (Spring Boot), Delivery Service, Payments Adapter, Kafka, Redis, PostgreSQL, OpenTelemetry Collector, and an observability backend. It handles heavy order-status read traffic, occasional connectivity errors, and critical payment workflows.

Business data includes `orderRef`, `recipient_phone`, `shipping_address`, `payment_credential`, and `support_note` under distinct classifications. For API diagnostic purposes, telemetry **only needs** route template, status category, duration, service/dependency names, and error category.

### 43.2. Flawed design

- Application logger serializes `OrderEntity` including phone/address.
- HTTP instrumentation records full URLs and `Authorization` headers.
- Every request logs debug bodies; collector tail-samples at 1%.
- Team assumes 1% backend storage equals data minimization.
- Error-rate alerts compute `error_traces / total_retained_traces`.
- Incident mode flips to 100% sampling across the entire environment.
- Stored raw traces are exported into tickets and long-term backups.

Issues: raw fields crossed trust boundaries before tail dropping, improper retention and sharing, selection bias, no dedicated audit pipeline, and unreliable error metrics.

### 43.3. Improved design

1. Data owner and platform team define approved telemetry schemas and field profiles.
2. Remove raw bodies, phones, addresses, credentials, and tokens from instrumentation; emit route templates, status codes, and bounded error types.
3. Maintain fully covered metric counters/histograms for SLIs with cardinality-bounded labels.
4. Use an SDK head sampler at an illustrative rate suited to root-trace volume; propagate parent context per policy.
5. Where tail priority is needed for error/slow traces, align ingress/edge and buffers with trust boundaries rather than relying on tail drops to stop raw egress.
6. Operate a separate mandatory audit channel for sensitive access and permission changes with contract-complete events and minimal fields.
7. Record sample probabilities/policy versions for dashboards; never compute error rates from raw sample fractions.
8. Establish per-service/route quotas, resource caps, drop/eviction metrics, and active coverage alerts.
9. Differentiate retention by signal family; enforce TTLs and copy inventories across logs, traces, exports, and retry buffers.
10. Gate incident-mode sampling increases behind approval and time windows; keep raw capture disabled.
11. Run synthetic canaries to verify secrets never reach the backend.
12. Reconcile backups, saved reports, BI exports, old traces, and provider deletion when purpose ends.

### 43.4. Expected outcomes after improvement

| Need | Fulfilled by | Verification |
|---|---|---|
| Overall error rate | Full metric counters | Consistent denominator/error counts |
| Slow-request investigation | Tail/priority traces | Representative slow examples present |
| Storage optimization | Head sampling/bounded buffers | Bytes/queues shrink as expected |
| No raw contact export | Source allowlist/sanitization | Synthetic canaries and field scans |
| Tenant-scoped access | Backend RBAC/ABAC | Deny tests pass |
| Permission-change evidence | Dedicated audit pipeline | Coverage/integrity tests pass |
| No indefinite retention | Retention/deletion plan | Expired assets and copies reconciled |
| Safe incident mode | Scoped/time-limited policy | Actual policy version and rollback verified |

### 43.5. Takeaway

Cutting volume helps, yet **less data does not automatically become authorized data**. Well-engineered systems emit only necessary telemetry, sample for the right questions, compute honest statistics, and enforce complete lifecycle governance.

## 44. Metrics, cost, and operational dashboards

A sampling dashboard should answer at least four questions: **how much was sampled, whether drops came from policy or overload, whether samples are representative, and whether data stays within scope**.

| KPI | Interpretation |
|---|---|
| Eligible root trace count | Population per unit and contract |
| Retained trace count | Actual sample output |
| Effective head/tail `p` | By window/stratum |
| Dropped by policy | Intentional data reduction |
| Dropped by overload/error | Observability blind spots |
| Collector input/output bytes | Load and cost |
| Tail buffer evictions | Loss at decision stage |
| Trace completeness | Diagnostic usefulness |
| Metric scrape/counter gaps | SLI reliability |
| Attribute cardinality budget violations | Cost/privacy risk |
| Sensitive canary violations | Data minimization regression |
| Unknown/unclassified fields | Governance backlog |
| Audit event coverage | Mandatory evidence |
| Retention-expired-not-deleted | Lifecycle backlog |
| Vendor/export copies tracked | Recipient/data map |
| Incident mode active duration | Time-boxing compliance |
| Cross-tenant access attempts | Security monitoring |
| Policy versions/rollbacks | Change control |

### 44.1. Do not hardcode cost thresholds

Vendor pricing, ingestion limits, regions, and formats evolve. Base storage/network/processing TCO on current data and contracts rather than using arbitrary numbers as an excuse to drop audits.

### 44.2. Lowering `p` can worsen bias

Cutting `p` to save cost degrades coverage of low-traffic routes, rare errors, and sample quality. Evaluate tradeoffs jointly with the observability owner and data protection team.

### 44.3. Keep sensitive labels off dashboards

Even aggregated metrics can allow inference on small groups. Apply access controls, aggregation granularity, and field allowlists across dashboards and exports.

## 45. Anti-patterns to avoid

| Anti-pattern | Consequence | Improvement |
|---|---|---|
| "We sample 1%, so logging phone is fine" | Still collects out-of-scope PII | Omit fields before sampler |
| Tail-sample at vendor and assume no sharing | Raw data crossed trust boundary | Sanitize at source/edge |
| Mask only in the dashboard | Raw data persists in backend | Sanitize before export |
| Use `SELECT *` in telemetry exports | Copies excess fields | Use approved projections |
| Full URL as a metric label | Leaks tokens/PII, explodes cardinality | Use route templates |
| Put `customerId` into baggage | Leaks across microservices | Use controlled trace context |
| Let remote `sampled` flag allow raw spans | Trust abuse | Enforce separate field/auth policies |
| Compute error rate from tail-sampled traces | Selection bias | Use full counters or proper weights |
| Count spans = count requests | Wrong sampling unit | Use root trace unit |
| Configure `p` without measuring effective `p` | Illusion of control | Track runtime metrics |
| Double-sample without combined probability | Bad estimates | Track end-to-end inclusion |
| Drop errors via random sampling | Misses rare incidents | Risk-aware trace plan |
| Zero samples on low-traffic routes | Blind spots | Stratified/diagnostic plan |
| Keep 100% of errors with no quota | Overload and cost spikes | Bounded policy + full counters |
| Sample permission audits | Lost evidence | Dedicated required audit pipeline |
| Put raw request bodies in audits | Overcollection | Minimal audit schema |
| Unbounded raw collector buffers | Shadow data store | TTL, memory/disk controls |
| Ignore retry/queue drops | Silent data gaps | Policy vs. overload metrics |
| Auto-instrumentation adds new fields | Unreviewed data leaks | Contract tests and reviews |
| Treat DLP regex as foolproof | Misses encoded/nested data | Allowlists + tests |
| Leave 100% incident sampling on indefinitely | Prolonged exposure | Scoped approval/rollback |
| Hash phone and attach to traces | Linkability | Controlled opaque refs |
| Shared multi-tenant tracing backend without ACL | Cross-tenant leakage | Resource/field authorization |
| Paste traces into chat to debug | Untracked copy | Controlled incident evidence |
| Delete UI record and declare data gone | Caches/backups remain | Data lineage + verification |
| Restore old telemetry publicly | Resurrects disposed data | Current IAM/deletion gates |
| Assume 0 traces means 0 errors | Collector may be down | Unknown/coverage alerts |
| Hardcode `p` solely from today's bill | Ignores SLO/incidents | Governance/versioning |
| Unknown sampling unit | Broken statistics | Document sampling design |
| Sample rare groups by fixed user ID | Fairness/linkability issues | Trace-level/approved stratification |

## 46. Case scenarios

### Scenario A — Tail sampler keeps 1% while exporter receives raw tokens

**Question:** Has the company reduced exposure before the vendor?

**Guidance:** No. Tail decisions occur after the receiver; remove tokens at source/edge, audit retained data, and handle as an exposure incident.

### Scenario B — 80% error rate reported from traces

The collector keeps 100% of errors and 2% of successes. A dashboard computes `error_traces / all_retained_traces`.

**Question:** Why does 80% not reflect the true error rate?

**Guidance:** Selection bias. Use full counters or weighted estimators with known inclusion probabilities.

### Scenario C — Every client sets `sampled=true`

An external SDK sends a remote parent `sampled` flag, inflating downstream trace volume.

**Question:** What controls are needed?

**Guidance:** Remote trust policy, rate/resource guardrails, sanitization, and never treating `sampled` as an authorization grant.

### Scenario D — One request produces 40 spans with a 10% sampler

An engineer claims the probability of capturing a complete trace is `0.1` to the 40th power.

**Question:** What is wrong with that claim?

**Guidance:** Under root/parent-based sampling, spans in the same trace inherit the decision; they are not independent.

### Scenario E — Metrics carry `customer_email`

The team proposes keeping only 1% of metrics to cut cardinality.

**Question:** Does that solve the sensitive-data issue?

**Guidance:** Incompletely. Remove raw identity from metric labels at the source and use approved bounded dimensions.

### Scenario F — Collector drops spans during an incident

Error storms fill the disk spool; some retained traces lack spans.

**Question:** What should the dashboard communicate?

**Guidance:** Queue/eviction loss and incomplete trace coverage; do not treat the sample as representative.

### Scenario G — Audit event dropped by trace sampler

Admin permission changes are logged only as trace spans with `p=0.01`.

**Question:** What is the risk?

**Guidance:** Loss of security-change evidence. Separate mandatory audits using a field-minimized schema and durable pipeline.

### Scenario H — Incident mode never reset

100% debug traces run for weeks with raw request bodies enabled during troubleshooting.

**Question:** What remediation is required?

**Guidance:** Stop raw capture, establish owner/incident scope, roll back, clean up excess copies, add tests, and enforce time-boxed policies going forward.

### Scenario I — RAG prompt inside a trace

A tracing agent auto-captures full prompts and retrieved context and exports to a third-party collector.

**Question:** Is tail dropping sufficient?

**Guidance:** No. Apply source omission, pre-retrieval ACLs, provider review, and protected handling of already transmitted copies.

### Scenario J — `p` drops and traffic is reported down

Day one kept 10%, day two kept 1%. Raw trace count fell 90%.

**Question:** Can you report that requests dropped 90%?

**Guidance:** No. Check full metric counters or weighted estimates, and record effective `p` per window.

### Scenario K — Logs pass a simple sensitive-data check

A scanner runs a phone-number regex and misses secrets inside base64 queries or nested JSON.

**Question:** Can the logs be deemed safe?

**Guidance:** No. Coverage is incomplete; use source allowlists, parser/context tests, and unknown-field checks.

### Scenario L — Traces deleted while dashboard exports linger

A team deletes records in the tracing backend, yet ticket CSV attachments and backups remain.

**Question:** Is deletion complete?

**Guidance:** Not conclusively. Maintain data maps/copy inventories, retention controls, audits, and actual scoped verification.

### Scenario M — 1% session replay captures form passwords

**Question:** Does sampling reduce the need for masking?

**Guidance:** No. Mask/exclude fields at the capture layer, enforce access/retention, and apply session policy.

### Scenario N — Zero samples from a small service

A low-volume route shows no traces for 24 hours, though metrics confirm incoming requests.

**Question:** Is instrumentation necessarily broken?

**Guidance:** Not necessarily; calculate zero-sample probability, check policy/health, and consider stratified coverage.

## 47. Telemetry sampling implementation checklist

### 47.1. Purpose and data contract

- [ ] Every signal has an owner, purpose, consumer/recipient, and retention schedule.
- [ ] Field-level classification and default-forbidden fields are defined.
- [ ] Sampling never replaces projection/masking or authorization.
- [ ] Data map covers producers, SDKs, collectors, vendors, queues, and backups.
- [ ] Source/edge sanitization runs before external egress.
- [ ] Safe error categories, route templates, and bounded labels are enforced.
- [ ] Metric counts, trace exemplars, and audit events are kept distinct.
- [ ] Policy-required complete audits are separated from optional debug sampling.

### 47.2. Sampling design

- [ ] Population unit defined: root trace, span, log event, session, or profiling sample.
- [ ] Head/tail/random/rate/stratified/adaptive modes chosen to match objectives.
- [ ] Sampling point and upstream data paths are understood.
- [ ] Parent-context/trust propagation policy is defined.
- [ ] Trace IDs have sufficient randomness and are never derived from raw user identifiers.
- [ ] Rule precedence and quotas exist for error/slow/critical routes.
- [ ] Effective `p`, policy version, time window, and strata are tracked.
- [ ] Traffic/error rates are never inferred directly from prioritized samples.
- [ ] Statistical assumptions and biases can be explained.
- [ ] Plans exist for rare events and low-volume routes.

### 47.3. Collector and sensitive data

- [ ] Collector buffers/retry queues have memory/disk bounds and TTLs.
- [ ] Tail buffers emit health and incomplete-trace metrics.
- [ ] No raw bodies, headers, SQL binds, or prompt contents outside policy.
- [ ] DLP/synthetic canary tests check attributes at source and backend.
- [ ] Metric labels enforce cardinality and privacy controls.
- [ ] Baggage contains no secrets or full personal data.
- [ ] Vendors/regions are assessed as recipients.
- [ ] Dashboards/exports enforce RBAC/ABAC and cross-tenant isolation.
- [ ] Incident-mode sampling increases require approval, scope, rollback, and no default raw capture.

### 47.4. Lifecycle and verification

- [ ] Traces, diagnostic logs, audit logs, profiles, and sessions have separate retention.
- [ ] Data map tracks queues, caches, SIEMs, exports, backups, and partner/provider copies.
- [ ] Deletion/correction workflows verify actual outcome evidence within scope.
- [ ] Restore/replay enforces current labels, permissions, and deletion state.
- [ ] Expired-not-deleted assets and temporary copies are monitored.
- [ ] Unit/integration/E2E tests verify sampling distribution and trace completeness.
- [ ] Tests use synthetic PII/secret canaries, never production secrets.
- [ ] Alerts fire on collector outage, queue eviction, or unknown coverage.
- [ ] Schema-drift tests run on instrumentation/SDK upgrades.
- [ ] Dashboards always distinguish sampled counts, weighted estimates, and full counters.
- [ ] Owners review changes to rates, providers, retention, or data classification.
- [ ] Safety is never claimed merely because telemetry volume decreased.

---

**Key takeaways:** **Telemetry sampling** selects representative or diagnostic samples to observe systems within reasonable resource and data budgets; it is not a technique for deleting or anonymizing data. **Head sampling** reduces transmission early without knowing final outcomes; **tail sampling** prioritizes error/slow traces after receiving and buffering spans; **priority/stratified/adaptive sampling** aids diagnostics while introducing selection bias. Using samples for population estimates requires understanding **sampling units, inclusion probabilities, bias, missing data, and denominators**, while SLOs should favor aggregate metrics with verified coverage. Within data classification and minimization, the core rule is to **omit sensitive fields at the source, govern recipients and copies, isolate mandatory audits from debug sampling, restrict access, and enforce retention and deletion across the entire telemetry lifecycle**.
