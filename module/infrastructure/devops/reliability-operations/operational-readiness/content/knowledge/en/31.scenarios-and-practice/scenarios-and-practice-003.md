# Assessing Synchronous APIs with Dependency Limits and Latency Targets

A synchronous API can perform well in isolation yet become slow or unstable when it depends on multiple other services. A single request may traverse an API gateway, authentication, profile, pricing, inventory, and payment; just one slow dependency can stretch the entire response. If each tier independently sets long timeouts, retries without limits, or opens too many concurrent requests, a minor dependency hiccup can cascade into exhausted thread pools, saturated connection pools, and cascading failures.

**Assessing synchronous APIs with dependency limits and latency targets** is the practice of establishing an end-to-end time budget, allocating limits per dependency, controlling concurrency and retries, and proving the API still meets SLIs/SLOs when a component is slow, failing, or overloaded. The assessment must examine the full request path, including connection wait times, DNS/TLS, internal queues, application processing, downstream calls, and response serialization.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, this exercise connects dependency architecture to capacity, SLIs/SLOs, alerting, runbooks, and readiness decisions. The module guides pre-production assessment of ownership, service targets, capacity, and incident response; therefore, outcomes must demonstrate that the service owner knows which dependencies sit on the critical path, which limits protect the service, which signals detect latency regressions, and how on-call engineers respond when a dependency exceeds its budget.

## 1. Practice Scenario

Suppose `checkout-api` provides a synchronous API for order creation. One request must authenticate the user, read the profile, calculate pricing, check inventory, and create a payment intent. Some dependencies execute sequentially because later steps need earlier outputs; others can run in parallel if they have no data dependencies on each other.

```mermaid
flowchart TD
    C[Client] --> G[API Gateway]
    G --> A[Checkout API]
    A --> I[Identity]
    A --> P[Profile]
    A --> R[Pricing]
    A --> S[Inventory]
    A --> M[Payment Provider]
    A --> D[(Order Database)]
    A --> C
```

During peak hours, the payment provider's p99 latency spikes; checkout requests hold threads and connections longer. Clients time out and retry while initial requests are still running. Concurrency climbs, connection pools exhaust, and other APIs sharing the database slow down. Some dashboards show only average CPU, causing operations to detect the issue late.

This exercise must answer:

1. What latency objective does the API have and where is it measured?
2. How is the time budget divided among the gateway, application, and each dependency?
3. Do timeouts account for connection pool wait, DNS, TLS, and queue wait?
4. Which dependencies can run in parallel, and which lie on the critical path?
5. Are retries bounded, jittered, and idempotent?
6. How do circuit breakers, bulkheads, rate limits, and load shedding protect the service?
7. If a dependency is slow or unavailable, what safe result does the API return?
8. How do SLIs, dashboards, alerts, and runbooks help on-call detect and respond?

## 2. Classifying Dependencies and the Critical Path

Not all dependencies play the same role. Classify them before setting timeouts or fallbacks.

| Dependency type | Role | Operational question |
|---|---|---|
| Critical synchronous | Result required to complete the request | If slow/failing, can the request fail safely? |
| Optional synchronous | Enriches response without determining core business logic | Can it be skipped, cached, or return a partial response? |
| Asynchronous side effect | Executed after response via events/outbox/queues | Can it move off the critical path? |
| Shared platform | Database, identity, DNS, service mesh, or secrets | Could an incident affect multiple services simultaneously? |
| External/vendor | Payment, fraud, address validation, or SaaS APIs | What are the quotas, rate limits, support paths, and contract objectives? |
| Derived/read model | Search indexes, recommendations, or reporting projections | How stale can data be while remaining acceptable? |

### 2.1. Mapping the Critical Path

The critical path is the dependency chain determining the earliest time a request can complete. If three independent dependencies run in parallel, that group's wait time roughly equals the slowest dependency plus orchestration overhead, not the sum of all latencies. If run sequentially, time roughly equals the sum of each step's latency.

Examples:

- Sequential: auth 40 ms → pricing 120 ms → inventory 180 ms → payment 250 ms. Total dependency time is roughly 590 ms, before application and network overhead.
- Parallel: profile 100 ms and recommendation 220 ms run concurrently. The parallel branch takes roughly 220 ms plus overhead, provided there are no dependencies between branches.

Do not assume a call can move to parallel execution solely to cut latency. Check data dependencies, ordering, transaction boundaries, and side effects first.

### 2.2. Classifying by Degradability

For each dependency, determine whether it is:

- **Required:** without its result, the operation cannot execute safely.
- **Degradable:** can return a bounded response or use cached data within freshness bounds.
- **Deferrable:** can record intent and process asynchronously after responding.
- **Replaceable:** has a verified fallback/backup provider.
- **Non-retryable:** operation has side effects or its outcome state may be indeterminate.

Document business conditions clearly. For example, recommendations may be degradable; authorization checks or final price confirmation may be required; confirmation emails may be deferrable.

## 3. Defining Latency Objectives and SLIs

Latency objectives must describe user experience, not just the speed of a single downstream call.

### 3.1. Defining a Latency SLI

A latency SLI can be defined as:

> The proportion of valid requests for operation X completing in no more than T time, over measurement window W.

Illustrative example: 99% of `POST /checkout` requests complete within 800 ms over a defined rolling window. The numbers 800 ms and 99% are examples only; the service owner must derive targets from product requirements, service tier, business expectations, and actual data.

The definition must specify:

- Operation/endpoint and request types measured.
- Start/end measurement points, usually at the service or gateway serving boundary.
- Which requests count in the denominator.
- How success is defined.
- Latency threshold and percentile or good-event ratio.
- Time window, cohort, region, and environment.
- How cancellations, client disconnects, and legitimately excluded requests are handled.

### 3.2. Measuring at the Right Boundaries

Measure at minimum:

- Client-observed latency if reliable and privacy-compliant telemetry exists.
- Gateway end-to-end latency.
- Server-side request latency.
- Per-dependency latency and time spent waiting.
- Queue/pool acquisition time.
- Database query/transaction time.
- Serialization and response write time.

Low server-side latency does not prove users receive fast responses if DNS, network, gateway, or client paths have issues. Conversely, client-side measurements must separate client/network issues outside the service's control.

### 3.3. Percentiles and Distributions

Average latency hides tail latency. Track p50, p90, p95, p99, or histograms appropriate for volume. Per-instance percentiles generally cannot be summed or averaged to derive a service-wide percentile; use aggregated histograms or appropriate telemetry.

Do not base SLOs solely on p99 at very low traffic because small sample sizes cause metric volatility. Use good-event ratios against a latency threshold and report sample sizes.

### 3.4. Availability and Correctness Alongside Latency

An API returning `200 OK` very quickly while creating wrong orders or serving overly stale data still fails quality expectations. Combine:

- Availability/success rate.
- Latency good-event ratio.
- Business completion/correctness.
- Freshness or consistency when responses depend on read models.

Do not count fallback responses as successes if they fail the business contract. Define good events by what the user actually needs.

## 4. Allocating the End-to-End Latency Budget

The total request budget must cover time across every layer plus reserves for overhead, serialization, networking, and variance.

### 4.1. Basic Formula

For sequential dependencies:

\[
T_{e2e} = T_{gateway} + T_{app} + \sum_i T_{dep_i} + T_{response\ overhead}
\]

For independent parallel branches:

\[
T_{parallel} \approx \max(T_1, T_2, \ldots, T_n) + T_{join\ overhead}
\]

In practice, components also incur connection acquisition, DNS/TLS, queueing, retries, and scheduling delays. Do not use simplified formulas to ignore these costs.

### 4.2. Example 800 ms Budget

The table below illustrates allocating an 800 ms request objective.

| Component | Illustrative budget | Notes |
|---|---:|---|
| Gateway/network ingress | 60 ms | Includes routing overhead per chosen measurement boundary |
| Application orchestration | 90 ms | Validation, mapping, and coordination |
| Identity dependency | 90 ms | Critical call |
| Pricing dependency | 130 ms | Critical call |
| Inventory dependency | 150 ms | Critical call |
| Payment dependency | 190 ms | Critical call, requires idempotency |
| Response/serialization reserve | 40 ms | Serialize and send response |
| Safety margin | 50 ms | Buffer for jitter/scheduling |
| **Total** | **800 ms** | Example budget; measure and calibrate |

Do not divide budgets evenly across dependencies. Allocate based on latency distributions, business priority, network topology, and each provider's controllability.

### 4.3. Service Budget vs. Dependency Budget

The service owner may set dependency timeouts shorter than the request deadline to leave time for error handling and responding. For example, if 300 ms remain on the request, do not start a call with a 500 ms timeout. Calls must honor remaining deadline and cap at their allocated budget or less.

### 4.4. Do Not Naively Sum Independent p99s

Total end-to-end p99 does not necessarily equal the sum of individual dependency p99s. Correlations between latency, queueing, and load can make tail behavior deviate sharply from estimates. Use distributed traces/histograms and end-to-end load tests to validate budgets, then apply per-dependency budgets as operational guardrails.

## 5. Timeouts, Deadlines, and Cancellation

Timeouts protect resources and cap wait times. A deadline is the final timestamp at which a request still has value. Across a call chain, deadlines should be propagated so downstream services know how much time remains.

### 5.1. Layered Timeouts

A request may pass through:

1. Client timeout.
2. API gateway timeout.
3. Application request deadline.
4. Connection pool acquisition timeout.
5. DNS/connect/TLS timeout.
6. Downstream response timeout.
7. Database statement/transaction timeout.

Timeouts must align. The gateway should not cut off requests before the application can handle timeouts gracefully, unless explicitly designed that way. Downstream timeouts must be shorter than the parent request's remaining deadline.

### 5.2. Propagating Deadlines

Upon receiving a request, establish or accept a bounded deadline. Before each downstream call, compute remaining time and apply the smaller of the dependency cap and remaining deadline.

Pseudocode:

```text
request_deadline = min(client_deadline, service_max_deadline)

for dependency in critical_path:
    remaining = request_deadline - now()
    if remaining <= response_reserve:
        stop_calling_dependencies()
        return controlled_timeout_response()

    dependency_timeout = min(dependency.max_timeout,
                             remaining - response_reserve)
    call_dependency(timeout=dependency_timeout,
                    deadline=request_deadline)
```

Do not blindly trust client-sent deadlines if clients can set excessively large or invalid values. Enforce a maximum service deadline and handle clock/monotonic time carefully per framework.

### 5.3. Timeouts Must Include Wait Time

A call might wait 400 ms for a connection pool before even starting a 300 ms network timeout. Configuring only socket read timeouts lets actual elapsed time exceed budgets. Measure and bound separately:

- Pool acquisition.
- DNS resolution.
- TCP connect.
- TLS handshake.
- Request write.
- Response headers/body.
- Retry/backoff.

### 5.4. Propagating Cancellation

When a client disconnects or the deadline expires, the service should cancel safely cancelable downstream work, release permits/connections, and stop wasted computation. Cancellation does not guarantee the provider aborted side effects; check operation status before retrying or reporting failure.

### 5.5. Timeouts Do Not Equal Failed Operations

If a payment provider receives a request but the response times out, the state may be `UNKNOWN`: the provider might already have created the payment intent. Do not retry as a new request without an idempotency key or status-lookup mechanism. The API contract must represent pending/unknown states and reconciliation flows.

## 6. Controlling Retries and Retry Budgets

Retries can recover from transient errors, yet they also amplify load and prolong requests. Every retry policy must be bounded and aligned with operation semantics.

### 6.1. When Retries May Be Appropriate

- The error is classified as transient.
- The operation is idempotent or protected by a guaranteed idempotency key.
- Sufficient deadline and budget remain.
- The provider/service contract permits retries.
- Retries stay within rate limits or quotas.
- Attempt counts and backoff are bounded.

### 6.2. When Not to Retry

- Validation/business rejections.
- Authentication/authorization failures.
- Malformed requests or unsupported versions.
- Non-idempotent operations with indeterminate commit states.
- Expired deadlines or caller cancellations.
- Rate-limit/quota signals from dependencies requiring wait per policy.
- Retries that risk duplicate side effects or overload amplification.

### 6.3. Exponential Backoff and Jitter

A reference policy:

\[
delay_n = random(0, \min(cap, base \times 2^n))
\]

Jitter prevents synchronized retry waves across clients. Bound attempts, total retry time, and overall request budget. Never wait longer than the remaining deadline.

### 6.4. Preventing Retry Amplification

If client, gateway, service A, and service B all retry three times, one logical request can spawn dozens of downstream attempts. Only one layer should own retries for a dependency path whenever possible; document the retry owner and attempt budget. Propagate correlation/idempotency keys end to end to identify the same logical operation.

### 6.5. Retry Budgets

A retry budget caps the ratio or count of retries relative to original requests over a window. When exhausted, fail fast or return an appropriate status instead of amplifying load. Track retry rates, attempt counts, retry successes, and latency added by retries.

## 7. Circuit Breakers and Bulkheads

These two patterns protect services from failing or slow dependencies, solving two distinct problems.

### 7.1. Circuit Breakers

Circuit breakers typically use these states:

- **Closed:** lets requests pass and tracks errors/latency.
- **Open:** fails fast or serves fallback during cooldown.
- **Half-open:** allows limited probes to test whether the dependency recovered.

Circuit breakers do not replace timeouts. Without timeouts, calls may hang too long to record outcomes and trip the breaker. Configure thresholds using failure/slow-call rates, minimum samples, windows, and cooldowns; avoid tripping on single errors at low sample counts.

### 7.2. Bulkheads

Bulkheads isolate resources per dependency or request class: dedicated connection pools, semaphores, thread pools, concurrency limits, or bounded queues. When payment is slow, payment calls must not exhaust resources needed by health endpoints or operations independent of payment.

### 7.3. Combining Timeouts, Breakers, and Bulkheads

- Timeouts bound single-call duration.
- Bulkheads cap running/waiting calls.
- Circuit breakers stop calling failing dependencies.
- Retries handle transient faults within budget.
- Load shedding rejects excess traffic before the whole service collapses.

Observe these mechanisms together. Repeatedly tripping breakers may indicate a failing dependency, overly tight timeouts, or insufficient capacity; do not simply raise thresholds to make dashboards look less red.

## 8. Concurrency, Connection Pools, and Capacity

Rising latency increases in-flight requests. At constant arrival rates, longer processing times require holding more concurrent requests/connections.

### 8.1. Little's Law

Under steady-state conditions, a useful relationship is:

\[
L = \lambda W
\]

Where `L` is average requests in the system, `λ` is arrival rate, and `W` is average time in the system. For example, 200 requests/second averaging 0.4 seconds corresponds to roughly 80 average in-flight requests. This is an operational estimate, not a safe concurrency cap; bursts, tail latency, and pool wait times require extra margin.

### 8.2. Capping Concurrency

Set limits for:

- Total in-flight service requests.
- Each dependency.
- Each tenant or customer tier where fairness applies.
- Background work vs. synchronous work.
- Connection pools, thread pools, and queues.

When limits are hit, fail fast or return a contract-defined overload response instead of queuing indefinitely. Deep queues inflate latency and hold memory/request contexts.

### 8.3. Capacity Headroom

Assess under peak traffic, bursts, retry storms, and dependency degradation. Do not size capacity assuming all dependencies stay healthy. When one provider slows down, in-flight requests climb even if request rates remain unchanged.

### 8.4. Fairness and Noisy Neighbors

One large tenant or buggy retrying client can consume the entire pool. Apply quotas, per-tenant concurrency limits, or admission control. Monitor saturation by tenant/operation while avoiding high-cardinality identifiers in metric labels.

## 9. Load Shedding and Graceful Degradation

Under overload, rejecting a portion of traffic in a controlled manner keeps the rest functioning.

### 9.1. Load Shedding

Options include:

- Rejecting non-critical requests first.
- Limiting concurrency or rate per tenant.
- Pausing background recomputation.
- Returning `429` or `503` with appropriate retry guidance.
- Protecting health/diagnostic endpoints and critical operations.
- Disabling retries when dependencies are overloaded.

HTTP statuses and retry guidance must follow the API contract. Do not send `Retry-After` unless the service has a sound basis for a safe retry time.

### 9.2. Graceful Degradation

Fallbacks must be defined by business semantics:

- Recommendations can be omitted or served from cache within freshness bounds.
- Secondary profile details can use cached views if privacy/authorization still hold.
- Final pricing may not be replaced with stale prices if that causes inaccurate transactions.
- Inventory may report unavailable rather than assuming stock exists.
- Payment must never pretend to succeed when the provider times out.

Fallbacks must specify data freshness, confidence, side effects, and recovery methods. A fast response that violates business logic is unsafe degradation.

### 9.3. Optional Dependencies

Move non-essential dependencies off the critical path where feasible—for example, recording analytics via outbox/queues after the main transaction commits. Going async still requires designing delivery, retries, idempotency, ordering, and observability; never fire-and-forget blindly.

## 10. API Contracts When Dependencies Are Slow or Failing

Clients must know whether a request succeeded, definitively failed, or landed in an indeterminate state.

### 10.1. Error Taxonomy

| Situation | Reference response behavior | Notes |
|---|---|---|
| Invalid client input | 4xx per contract | Do not auto-retry |
| Authentication/authorization fail | 401/403 per contract | Do not retry with same credentials |
| Rate limit/quota | 429 or provider-specific mapping | Respect retry policy |
| Dependency unavailable | 503 or domain-specific error | Retry only if safe and within budget |
| Request deadline exceeded | Timeout/gateway response per contract | Log correlation ID and side-effect state |
| Operation outcome unknown | Pending/accepted/unknown resource state | Client polls status using operation ID |
| Optional feature unavailable | Partial/degraded response with clear field semantics | Do not break core contract |

### 10.2. Idempotency

For POSTs creating orders/payments or operations with side effects, support idempotency keys per contract. Define:

- Key scope and retention TTL.
- Handling same key with a different payload.
- Response returned for duplicate requests.
- Status when the operation is still in-flight or outcome is unclear.
- Reconciliation when provider and service disagree.

### 10.3. Request IDs and Operation Status

Return a correlation/request ID so support can investigate. For long-running or unknown-state operations, return a resource/status URL or operation ID. Never expose stack traces, internal hostnames, credentials, or sensitive data in error responses.

### 10.4. Partial Responses

Use only when the API contract clearly distinguishes optional vs. required fields and clients handle them properly. Do not turn dependency errors into `200` with empty fields if clients interpret that as valid data.

## 11. Observability for Dependencies and Latency Budgets

To stay operable, every dependency call needs telemetry sufficient to separate self-induced slowness from downstream slowness.

### 11.1. Metrics

Track at minimum:

- Request rate, success/error rates, and latency histograms by operation.
- Per-dependency call rate, timeouts, errors, and latency.
- Pool acquisition wait, active/idle connections, and pending requests.
- In-flight concurrency, rejected/limited requests, and queue waits.
- Retry attempts, retry budget exhaustion, and retry successes.
- Circuit breaker states/transitions and half-open probe outcomes.
- Bulkhead saturation and permit rejections.
- Deadline-exceeded/cancelled requests.
- Fallback/degraded response rates.
- Vendor quotas/rate limits and provider statuses.

### 11.2. Distributed Tracing

Traces should show spans for gateway, application, pool waits, DNS/connect/TLS, dependency calls, database, and serialization. Propagate trace context using supported standards. Never put tokens, raw personal data, or sensitive payloads in span attributes.

### 11.3. Cardinality and Dimensions

Metric labels should use bounded-cardinality dimensions like service, operation, dependency, region, status class, and version. Request IDs, user IDs, or order IDs belong in access-controlled traces/logs, not metric labels.

### 11.4. Actionable Alerts

Alerts should tie to user impact or meaningful saturation:

- Latency SLI burn or sustained p99 guardrail breach.
- Rising dependency timeouts/error rates.
- Pool waits or in-flight concurrency nearing caps.
- Abnormal spikes in retry rates.
- Circuit breakers remaining open or flapping.
- Fallback/degraded responses exceeding thresholds.
- Stale or missing monitoring telemetry.

Each alert needs an owner, severity, runbook, dashboard, and escalation path. Evaluate alerting on brief spikes carefully to prevent paging noise.

## 12. Dependency Budgets and Cross-Team Contracts

Service owners must align with dependency owners on timeouts, capacity, and failure semantics.

### 12.1. Dependency Contracts

Record:

- Operations/APIs called and criticality.
- Expected latency distributions and objectives if defined.
- Timeout/deadline caps.
- Rate/concurrency/quota limits.
- Retryability and idempotency semantics.
- Error/status mappings.
- Data freshness/consistency requirements.
- Support contacts, incident notifications, and escalation.
- Versioning/compatibility and change notices.

### 12.2. Shared Responsibility

The service owner is responsible for how the service calls dependencies and protects request budgets. The dependency owner is responsible for operating the interface and sharing capacity/incident information as agreed. A vendor SLA does not replace the API's end-to-end SLO.

### 12.3. Dependency Failure Domains

Determine whether multiple dependencies share DNS, regions, identity providers, database clusters, or network paths. Six distinct services on a diagram do not guarantee six independent failure domains.

## 13. Load Testing and Fault Injection

Synchronous API assessments must test both normal latency and degraded dependency behavior.

### 13.1. Load Profiles

Design representative workloads covering:

- Baseline, average, peak, and burst traffic.
- Request mix by operation.
- Payload sizes and data distributions.
- Tenant/customer skew.
- Warm/cold caches.
- Connection reuse and connection churn.
- Dependency latency/error distributions.
- Client retry and timeout behaviors.
- Mixed versions or deployment events where relevant.

### 13.2. Test Matrix

| Scenario | What to observe | Expected outcome |
|---|---|---|
| Healthy dependencies, baseline load | End-to-end latency and SLIs | Meets latency objective |
| Gradually increasing dependency latency | Deadlines, timeouts, and in-flight counts | Requests not held indefinitely; budget preserved |
| Dependency returns 5xx | Retries, breakers, and error mapping | Bounded retries; breaker opens when criteria met |
| Dependency rate-limiting | 429/quota behavior | No retry storm; load sheds per policy |
| Connection pool exhausted | Pool wait and bulkheads | Requests bounded; no cascading collapse |
| Dependency unreachable | Connect timeouts and recovery | Fails fast within budget; recovery avoids burst |
| Client retries after timeout | Idempotency and operation state | No duplicate side effects |
| Single tenant burst | Fairness and per-tenant limits | Other tenants retain reasonable resources |
| Optional dependency failure | Fallbacks/degradation | Critical workflow still obeys contract |
| Telemetry pipeline failure | Freshness/heartbeat alerts | Missing data not treated as healthy |

### 13.3. Safe Fault Injection

Run in staging or isolated environments first. If production canary testing is required, obtain change approval, bound blast radius, ensure an owner has stop authority, and enforce guardrails and rollback/containment. Never degrade a live production vendor by sending harmful load.

### 13.4. Recovery Testing

After a dependency recovers, verify:

- Circuit breakers transition half-open/closed properly.
- Retries do not trigger simultaneous bursts.
- Pools/concurrency return to normal.
- Queues or pending work do not grow indefinitely.
- Unknown operations are reconciled.
- SLIs and business completion recover.

## 14. Practice Exercise: Checkout API with a Slow Payment Dependency

### 14.1. Context

`checkout-api` has an illustrative 800 ms latency objective at the server boundary. The payment provider normally responds within budget but occasionally spikes in tail latency. Clients time out at 900 ms and may retry requests. Creating a payment has side effects.

### 14.2. Pre-Change Analysis

1. Use traces to see how much time the payment span consumes.
2. Separate pool wait, connect/TLS, provider processing, and response reads.
3. Check remaining request deadline when starting the payment call.
4. Inspect payment idempotency keys and unknown operation states.
5. Measure in-flight requests, connection pools, and retry attempts during peak hours.
6. Verify circuit breakers, fallbacks, and alert routing.

### 14.3. Protection Design

- Enforce a maximum request deadline at the gateway/application.
- Cap the payment call timeout below the remaining deadline and allocated budget.
- Use dedicated bounded concurrency/bulkheads for payment.
- Retry only transient errors, with idempotency keys, backoff+jitter, and a retry budget.
- Trip the circuit breaker when slow-call/failure thresholds are met.
- For timeouts with indeterminate outcomes, return pending/unknown and provide an operation ID for polling.
- Never mark checkout succeeded or permanently failed while payment state is unverified.
- Alert on payment latency, timeouts, breaker state, pool wait, and unknown transaction rates.

### 14.4. Verification

Run load tests with escalating payment latency, 5xx responses, rate limits, and timeouts. Confirm the API stays within deadline, in-flight requests stay bounded, retries do not amplify load, and no duplicate payments occur. Upon provider recovery, confirm pending operations reconcile and SLIs return to baseline.

## 15. Example Per-Dependency Policy Configuration

The snippet below illustrates how policies may be represented; it is not production-ready configuration.

```yaml
api_policy:
  operation: checkout.create
  max_request_deadline_ms: 800
  response_reserve_ms: 60
  dependencies:
    identity:
      criticality: required
      timeout_cap_ms: 90
      max_in_flight: 80
      retry:
        enabled: false
    pricing:
      criticality: required
      timeout_cap_ms: 130
      max_in_flight: 60
      retry:
        max_attempts: 2
        transient_only: true
        idempotent: true
        jitter: true
    inventory:
      criticality: required
      timeout_cap_ms: 150
      max_in_flight: 50
      retry:
        max_attempts: 1
        transient_only: true
        idempotent: true
    payment:
      criticality: required
      timeout_cap_ms: 190
      max_in_flight: 30
      retry:
        max_attempts: 1
        idempotency_key_required: true
        retry_budget: "[approved budget]"
      circuit_breaker:
        enabled: true
        slow_call_threshold: "[measured threshold]"
        failure_threshold: "[measured threshold]"
      timeout_outcome: unknown_requires_reconciliation
```

Before applying, confirm total dependency budgets and response reserves align with the actual execution graph. Concurrency caps must be sized to capacity, pool limits, and provider quotas; do not copy illustrative numbers.

## 16. Sample API Dependency Register

| Field | Content |
|---|---|
| Dependency ID/owner | Service/provider name and owner contact |
| Operation | API/operation invoked |
| Criticality | Required/degradable/deferrable/replaceable |
| Execution path | Sequential/parallel/background |
| Latency budget | Timeout cap and allocated budget share |
| Capacity limit | Rate, concurrency, connections, or quota |
| Failure semantics | Errors, timeouts, unknown outcomes, and fallbacks |
| Retry contract | Transient errors, idempotency, attempts, budget |
| Resilience controls | Bulkheads, breakers, load shedding, caching |
| SLI/telemetry | Latency, errors, saturation, and freshness |
| Escalation | Support contacts, incident route, and vendor contract |
| Evidence | Traces, load tests, fault tests, and approval references |

## 17. Runbook When Dependencies Breach Latency Budgets

The runbook must help on-call distinguish service overload from dependency degradation.

1. Confirm affected operation, region, version, and cohort.
2. Check user-facing latency SLIs and error budget burn.
3. Open distributed traces to find which span/dependency dominates the critical path.
4. Check pool waits, in-flight concurrency, timeouts, retries, and breaker states.
5. Check provider status, quotas/rate limits, and shared failure domains.
6. Determine whether fallback/degradation is allowed by the business contract.
7. If overloaded, reduce concurrency/traffic per policy and halt retry amplification.
8. Escalate to the dependency owner/vendor using verified contacts.
9. For operations with unknown outcomes, reconcile before retrying or repairing data.
10. After mitigation, confirm latency SLIs, business completion, and pools/backlogs recover.
11. Log timeline, actions, decisions, and evidence in the incident record.

Do not increase timeouts or retry attempts simply to lower visible error counts. Doing so holds requests longer, inflates in-flight concurrency, and worsens outages.

## 18. ORR Checklist for Synchronous APIs

Reviewers should confirm:

1. Critical API operations and user-facing latency SLIs are clearly defined.
2. Latency measurement boundaries, denominators, percentiles/windows, and good-event semantics are documented.
3. Critical paths and dependency execution order are mapped.
4. Dependencies are classified as required/degradable/deferrable with owners.
5. End-to-end latency budgets include gateway, app, pools, networking, dependencies, and response overhead.
6. Per-dependency timeout caps do not exceed remaining request deadlines.
7. Deadline propagation and cancellation are verified.
8. Connection/pool acquisition, DNS, connect, TLS, and response timeouts are instrumented.
9. Retries are bounded, transient-only, use backoff/jitter, have retry budgets, and respect idempotency semantics.
10. Circuit breakers and bulkheads have thresholds/limits backed by test evidence.
11. Concurrency, rate limits, tenant fairness, and load shedding are evaluated.
12. Fallback/degraded responses do not violate business/API contracts.
13. Timeouts on side-effect operations have unknown states and reconciliation paths.
14. Dashboards/alerts cover per-dependency latency, timeouts, pool waits, retries, breakers, and telemetry freshness.
15. Load/fault tests cover slow dependencies, errors, rate limits, pool exhaustion, and recovery.
16. Runbooks, dependency owners, vendor escalations, and on-call routing are verified.
17. Evidence exists for capacity headroom and latency objectives under representative workloads.

Readiness blockers may include: requests without finite deadlines; unbounded or non-idempotent retries on side effects; slow dependencies capable of exhausting all service resources; lack of telemetry to identify the critical path; or no way to reconcile unknown operation outcomes. Exceptions require an authorized risk owner, scope, guardrails, and expiry per the risk acceptance process.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting timeouts only on the client | Server keeps processing after caller gives up | Enforce deadlines and cancellation across the call chain |
| Child tier timeout longer than parent | Requests hold resources past deadline | Propagate remaining deadline and reserve |
| Measuring average latency only | Tail latency and user impact hidden | Use histograms/percentiles and latency SLIs |
| Retrying at every tier | Retry amplification and overload | Pick one retry owner, bound attempts, and set retry budgets |
| Retrying non-idempotent POSTs | Duplicate side effects | Use idempotency keys and operation reconciliation |
| Circuit breakers without timeouts | Calls hang long; breaker reacts too late | Timeout first; feed slow/failure signals to breaker |
| No bulkheads | One slow dependency consumes all pools/threads | Isolate concurrency/pools per dependency |
| Unbounded queues | Memory and latency grow without limit | Use bounded queues, admission control, and load shedding |
| Fallbacks returning bad data | Fast response that breaks business rules | Define freshness/correctness and fail closed when required |
| Returning 200 for all fallbacks | Clients treat degraded responses as full success | Clear API contracts for partial/unknown/error states |
| Not measuring pool waits | Sees downstream as slow while missing internal bottlenecks | Instrument acquisition and pending queues |
| Testing only healthy dependencies | Behavior during provider failures unknown | Run safe fault injection and recovery tests |

## 20. Exercise Completion Criteria

A synchronous API assessment meets requirements when the team can prove:

- Latency objectives reflect operations and user experience.
- Critical paths, dependency owners, and execution order are defined.
- End-to-end budgets include reserves and are verified via traces/load tests.
- Timeouts/deadlines include wait times and propagate properly.
- Retries, idempotency, breakers, bulkheads, and concurrency limits have clear semantics/thresholds.
- Fallbacks and error responses preserve business contracts.
- The service retains resources and bounds blast radius when dependencies slow or fail.
- SLIs, dashboards, alerts, and runbooks enable on-call to detect, locate, and resolve issues.
- Load/fault/recovery tests have evidence, owners, and pass/fail results.
- Residual risks and remaining actions have accountable owners and deadlines.

Assessing a synchronous API does not end at measuring how many milliseconds an endpoint takes. When a service has clear latency objectives, per-dependency budgets, finite deadlines, bounded retries/concurrency, and business-safe degradation behavior, the team can prove the API sustains quality under load and dependency failures. That provides critical evidence confirming operational readiness before entering production.
