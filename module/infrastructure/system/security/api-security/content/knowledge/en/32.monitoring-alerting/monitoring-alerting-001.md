# Monitoring Latency, Error Rate, and Status Codes

An API may still be responding to requests while gradually slowing down, returning more errors, or rejecting a group of clients without the operations team noticing. For APIs handling sensitive data and business logic, these signals also help detect authorization bugs, misconfigured rate limiting, abnormal dependencies, or endpoint probing behavior. Therefore, monitoring must measure service quality per route and method while distinguishing technical errors from requests legitimately rejected by policy.

Three fundamental signals commonly tracked are **latency**, **error rate**, and **HTTP status codes**. Latency shows how long requests take; error rate shows the proportion of requests that fail to meet their target; status codes show how the server classified the outcome. Do not examine each metric in isolation: rising p95 latency alongside 5xx responses may point to a slow dependency; rising 401/403 responses may indicate expired client credentials or permission probing; rising 429 responses may indicate rate limiting is protecting the system or the limit is configured too low.

In API Security, these signals should be measured by route template, HTTP method, authentication/authorization outcome, and critical dependencies. Metrics must be granular enough for root-cause analysis without containing tokens, payloads, user IDs, or URLs with sensitive data. Dashboards and alerts must lead to concrete action, not just add more numbers.

## 1. The Three RED Signals for APIs

RED is a way to observe a service through three signal groups: **Rate** (traffic volume), **Errors** (failures), and **Duration** (processing time). For this topic, Rate serves as the denominator to interpret latency/error rate; Errors are analyzed via error rate and status codes; Duration is represented by latency distribution.

| Signal | Questions to answer | Example metrics |
| --- | --- | --- |
| Latency / Duration | How long do requests take? Which route has the slowest requests? | p50, p90, p95, p99, histogram buckets. |
| Error rate / Errors | How many requests fail according to the SLI definition? | 5xx rate, timeouts, dependency failures. |
| Status code | Which results is the server returning and which groups are increasing? | Request count by 2xx, 3xx, 4xx, 5xx, 429, 401, 403. |

Request rate should also be tracked to establish the denominator and distinguish “no errors because there is no traffic” from “the system is healthy.” An endpoint with zero requests may simply be rarely used, or it may indicate a broken route due to DNS, gateway, or client integration issues.

## 2. Measuring Latency Properly

Latency is the time from when a layer receives a request until that layer completes the response. For the `http.server.requests` metric in an application, duration typically reflects server-side processing within the framework's instrumentation scope. It may exclude full DNS lookup, TLS handshake, the network between client and gateway, or browser response processing time.

Clearly define the start and end points of the measurement:

- **Client-side latency:** from when the client initiates the call until it finishes receiving the response; reflects end-to-end experience.
- **Gateway latency:** time from when the gateway receives the request until it returns the response; includes proxy overhead and upstream time.
- **Application server latency:** time the application spends processing the request; often available out of the box via Micrometer/Spring Boot.
- **Dependency latency:** time spent calling a database, cache, identity provider, payment provider, or another service.

Measuring across multiple layers helps locate where time is spent. If client latency rises while application latency remains stable, inspect DNS, TLS, network, gateway, or response transfer. If application latency rises along with a database span, investigate queries, locks, or connection pools.

### 2.1. Use Percentiles Instead of Only Averages

Averages can hide a group of very slow requests. Suppose 99 requests take 50 ms and one request takes 10 seconds; the average is roughly 149.5 ms, even though one user waited 10 seconds. For APIs, observe the latency distribution:

| Metric | Meaning | Usage |
| --- | --- | --- |
| p50 | 50% of requests complete within this time or faster | Represents the typical experience. |
| p90 | 90% of requests are faster than or equal to this value | Shows the slower-than-normal cohort. |
| p95 | 95% of requests are faster than or equal to this value | Commonly used for SLOs and operational dashboards. |
| p99 | 99% of requests are faster than or equal to this value | Detects tail latency and very slow requests. |
| max | Slowest request in the observation window | Used for investigation; should not be the sole SLO. |

For example: p50 of `GET /api/orders/{id}` is 40 ms, but p99 is 2.8 seconds. Most requests are fast, while a small subset may be experiencing lock contention, cache misses, large payloads, or downstream timeouts. Looking only at the average makes this issue hard to spot.

Percentiles must be computed from histograms or appropriate distribution data. Do not average per-instance p95 values to produce a cluster-wide p95; percentiles do not aggregate that way. With Prometheus, histogram buckets can be summed across instances and then passed to `histogram_quantile()` to estimate the overall percentile.

### 2.2. Histograms and Buckets

Histograms count how many requests have durations less than or equal to specific thresholds. For example, buckets such as `50ms`, `100ms`, `250ms`, `500ms`, `1s`, and `2s` help observe requests in the latency range that matters. Choose buckets bracketing your service targets; if all buckets fall below or above actual latency, percentile estimates lose accuracy.

Histograms are suitable for aggregating across multiple instances and computing percentiles on the metrics backend. Client-side summaries can provide per-instance percentiles, but percentiles cannot be summed or averaged across instances to obtain an accurate system-wide percentile.

### 2.3. Track Latency by Route and Method

Do not measure only overall service latency. An upload endpoint is naturally slower than a profile read endpoint; combining them causes shifts in traffic mix to skew overall latency even when individual routes have not changed.

Useful dimensions include:

- Route template, such as `/api/orders/{id}`, rather than a path containing actual IDs.
- HTTP method such as `GET`, `POST`, `PATCH`, `DELETE`.
- Status or outcome result.
- Normalized dependency or operation name.
- API category group, such as `read`, `write`, `upload`, `admin`, if the set of groups is small and stable.

Avoid using raw URLs, query strings, resource IDs, emails, usernames, tenant IDs, tokens, or request IDs as metric labels. These values create high cardinality and may expose sensitive data. Details of an individual request should be looked up in traces or logs using a controlled correlation ID.

## 3. Defining a Meaningful Error Rate

Error rate is the proportion of failed requests within a time window. The basic formula is:

\[
\text{Error rate} = \frac{\text{Number of failed requests}}{\text{Total counted requests}} \times 100\%
\]

The challenge lies in defining a “failed request.” Not every 4xx status should be treated as a service error. `400 Bad Request` may be an invalid client payload; `401 Unauthorized` or `403 Forbidden` may be a correct security decision; `404 Not Found` may be a nonexistent resource. Conversely, a request returning `200` with a business failure in the response body can still be a business error if the contract defines it that way.

An availability SLI typically counts requests the server failed to fulfill as expected, such as 5xx responses, timeouts, and certain dependency failures. Requests legitimately rejected due to client input or security policy can be excluded from the availability error rate and tracked separately. `429 Too Many Requests` should be interpreted according to intent: if rate limiting is actively protecting the system, that is expected throttling; if legitimate customers are throttled due to capacity issues or misconfigured quotas, it may be a service quality issue.

### 3.1. Classifying Errors to Avoid Misinterpretation

| Category | Examples | How to monitor |
| --- | --- | --- |
| Server failure | `500`, `502`, `503`, `504` | Usually counted toward the service error rate / availability SLI. |
| Timeout | Request or dependency exceeds deadline | Track separately and usually count as an error if the caller does not receive a timely result. |
| Client input error | `400`, `413`, `415`, `422` | Track client/validation quality; do not count toward availability errors by default. |
| Authentication failure | `401` | Track credential/token failures and trends by client/route. |
| Authorization denial | `403` | Track policy denials; spikes may indicate role/scope bugs or permission probing. |
| Resource missing | `404` | Track by route and client; unusual spikes may indicate enumeration or clients using invalid IDs. |
| Rate limit | `429` | Track throttle rate, quota, and `Retry-After`; distinguish expected protection from customer-impacting limits. |
| Conflict/business rejection | `409`, `422`, or contract-defined business codes | Track business outcomes separately; do not arbitrarily lump with 5xx. |

### 3.2. Choosing the Denominator and Time Window

Error rate should be computed over the same scope as the target: a route, an API product, a service, or the entire system. When computing the 5xx rate for `GET /api/orders/{id}`, both numerator and denominator must use the same route/method and the same time window.

At low traffic, one failure out of a few requests produces a very high percentage despite minimal impact. Dashboards should display both the percentage and the absolute count. Alerts can require a minimum request count or use a longer window to avoid triggering on tiny sample sizes.

Do not merge routes with vastly different criticality into a single ratio if doing so hides failures on payment or admin endpoints. You can maintain a service-wide SLO alongside dedicated SLIs for critical routes.

## 4. Understanding Status Codes According to HTTP Semantics

Status codes are useful signals, though they do not describe the full business outcome on their own. Track both specific codes and status classes.

| Class | Meaning | Examples and what to observe |
| --- | --- | --- |
| `2xx` | Request processed successfully according to response semantics | `200`, `201`, `202`, `204`; monitor rate and latency by route. `202` may only mean accepted for async processing, not business completion. |
| `3xx` | Navigation or redirection | `301`, `302`, `304`; unexpected redirects can cause client loops or send clients to unintended hosts. |
| `4xx` | Client-side request issue or policy rejection | `400`, `401`, `403`, `404`, `405`, `409`, `413`, `415`, `422`, `429`; classify rather than treating all as service failures. |
| `5xx` | Server or gateway could not fulfill the request | `500`, `502`, `503`, `504`; typically the primary signal for availability errors. |

### 4.1. Key Status Codes for API Security

- **401 Unauthorized:** request lacks valid credentials or credentials are rejected. Per HTTP semantics, responses often need an appropriate `WWW-Authenticate` header. Watch for spikes by issuer/client to detect expired tokens, wrong audiences, or credential probing.
- **403 Forbidden:** caller is identified but lacks permission to perform the action. Track by route/action and internal reason code; do not leak sensitive policy details to the caller.
- **404 Not Found:** resource or route does not exist. Can be returned consistently to avoid disclosing whether a resource exists; metrics still need the route template and internal outcome for investigation.
- **405 Method Not Allowed:** HTTP method is not supported on the route. Spikes may indicate broken client integration or a scanner probing methods.
- **409 Conflict:** request conflicts with current state, such as idempotency conflicts or invalid state transitions.
- **413 Content Too Large:** request body exceeds size limits. Track to spot buggy clients, upload abuse, or misconfigured limits.
- **415 Unsupported Media Type:** media type is not supported; may reflect clients sending the wrong content type.
- **422 Unprocessable Content:** content is parseable but fails validation/contract or business rules per API design.
- **429 Too Many Requests:** rate limit/quota exceeded; track by client/route and provide retry guidance via `Retry-After` when appropriate.
- **500 Internal Server Error:** unexpected application error; requires a correlation ID to locate logs/traces.
- **502/503/504:** gateway/upstream failure, service unavailable, or timeout; inspect health and dependency metrics alongside these.

Never alter status codes just to make a dashboard look “green.” If an authorization denial returns `200`, status metrics will no longer reflect actual outcomes and clients may misinterpret the contract. Public responses must follow stable HTTP semantics; detailed reason codes belong in controlled logs/audits.

### 4.2. Status Codes Alone Cannot Measure Business Success

A payment creation endpoint may return `202 Accepted` after enqueuing the command. That proves the request was accepted, not that the payment succeeded. Dedicated business metrics are needed, such as `payment_processing_succeeded`, `payment_processing_failed`, and the duration from accepted to terminal state. Do not use HTTP 2xx as a proxy for business outcomes.

## 5. Route-Template Instrumentation

HTTP metrics must be tagged with the route matched by the router, not an arbitrary path sent by the client. For example:

| Avoid | Use instead |
| --- | --- |
| `/api/orders/8f91a...` | `/api/orders/{id}` |
| `/api/users/alice@example.com` | `/api/users/{userId}` or corresponding route template |
| `/api/search?q=secret` | `/api/search` |
| Full URL with signed query | Route template and outcome; do not record query strings |

If the framework has not resolved the route when a filter starts, obtain the route pattern after handler mapping completes or use the framework's built-in instrumentation. Do not fall back to attaching the raw path as a label, as that creates a new time series for every resource ID.

Keep dimensions within a small bounded set:

- `method`: canonical HTTP method.
- `uri` or `route`: normalized route template.
- `status`: status code or status class.
- `outcome`: framework result such as `SUCCESS`, `CLIENT_ERROR`, `SERVER_ERROR` where available.
- `exception`: normalized exception category name, not the exception message.
- `service`/`instance`: managed by the metrics platform; consider carefully when aggregating.

Never include `userId`, `tenantId`, `email`, `requestId`, `traceId`, `token`, `filename`, arbitrary IP addresses, or payload fields as metric labels. If you need to investigate a specific client, use structured logs/audits with proper access control and retention.

## 6. Spring Boot, Micrometer, and Prometheus Example

Spring Boot Actuator/Micrometer can automatically collect HTTP server metrics such as `http.server.requests`. Depending on the version/framework, this metric typically includes tags like `method`, `uri`, `status`, `outcome`, and `exception`. Verify that the route tag uses the route template and is not configured to emit raw URIs.

Example configuration for histograms and Service Level Objective buckets in `application.yml`:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 50ms,100ms,250ms,500ms,1s,2s
```

Exact property names may vary across Spring Boot/Micrometer versions. Expose metrics endpoints only on a management network or behind proper authentication/authorization; never expose all Actuator endpoints publicly just for Prometheus scraping. If Prometheus scrapes over a private network, enforce network policies and scrape authentication appropriate to your deployment architecture.

### 6.1. PromQL: p95 Latency by Route

```promql
histogram_quantile(
  0.95,
  sum by (le, uri, method) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

This query aggregates buckets across instances and estimates p95 per route and method over a 5-minute window. Actual metric and tag names depend on the exporter and configuration; inspect `/actuator/prometheus` in your target environment to confirm. Exclude management/internal routes if they are outside the API SLI.

### 6.2. PromQL: 5xx Error Rate

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
/
sum(rate(http_server_requests_seconds_count[5m]))
```

The result is the ratio of 5xx requests to total requests over 5 minutes. When using this in an alert, filter to the right service/route, apply a minimum traffic condition, and explicitly decide whether timeouts are counted from another metric. Do not automatically include 4xx in the numerator.

### 6.3. PromQL: Status Code Distribution

```promql
sum by (status) (
  rate(http_server_requests_seconds_count[5m])
)
```

This query displays the request rate by status code. You can also group into 4xx/5xx or isolate `401`, `403`, `404`, `405`, `413`, and `429` to observe security and client-quality signals.

### 6.4. PromQL: 429 Rate by Route

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{status="429"}[5m])
)
```

Track 429 alongside overall request rate and quota decisions to tell whether the rate limiter is working properly or rejecting too much legitimate traffic. Do not alert on occasional 429s if they represent normal policy enforcement.

## 7. Measuring Dependency Latency and Traces

Elevated HTTP server latency is often a symptom; the root cause may lie in a database, cache, identity provider, object storage, or downstream service. Use distributed tracing to link requests to child spans:

```mermaid
flowchart TD
    A[HTTP request] --> B[API Gateway]
    B --> C[Spring Controller]
    C --> D[Authentication / Authorization]
    D --> E[Business Service]
    E --> F[Database query]
    E --> G[Identity / Payment API]
    E --> H[Message broker]
```

Traces answer where a request spent time. For example, application p95 jumps from 120 ms to 1.4 seconds, and traces show 1.1 seconds inside a database query. In that case, optimizing SQL, indexes, or connection pools will be more effective than increasing thread pool size.

Key principles:

- Propagate trace context across gateways and service-to-service calls using OpenTelemetry/W3C Trace Context standards.
- Name spans after operations or route templates, not resource IDs.
- Attach status/outcome and dependency name; never attach tokens, raw payloads, or PII.
- Sampling must retain enough error/slow traces for investigation; tail-based sampling can prioritize traces exceeding latency or error thresholds.
- Do not treat traces as a replacement for metrics: metrics show aggregate trends, while traces inspect individual requests.

## 8. Combining Metrics, Logs, and Audits

Metrics answer “what is going up or down”; logs answer “what happened to a specific request”; audits record security/business decisions that require traceability. These three data types serve different purposes.

| Data type | Should contain | Should not contain |
| --- | --- | --- |
| Metrics | Route template, method, status, outcome, latency bucket, dependency | Tokens, user IDs, raw path IDs, payloads, emails. |
| Application log | Correlation ID, route, status, exception class, reason code, dependency | Passwords, cookies, access tokens, raw multipart/file content. |
| Security audit | Protected actor/client reference, action, resource reference, decision, reason code, timestamp | Secrets, private keys, full credentials, or unnecessary payloads. |
| Trace | Span operation, duration, status, dependency, trace ID | Authorization headers, cookies, sensitive payloads. |

Use a correlation ID or trace ID to connect dashboards with logs and traces. These IDs are not secrets and should not be used as metric labels. If clients are allowed to send a correlation ID, restrict its length and character set and never treat it as an identity or proof of trust.

## 9. Building SLIs and SLOs

An SLI (Service Level Indicator) is a quality measurement; an SLO (Service Level Objective) is the target for an SLI over a time window. Targets should align with user experience and the API contract.

Illustrative example for an order read API:

| SLI | Measurement | Example SLO |
| --- | --- | --- |
| Availability | Valid requests not returning 5xx/timeout divided by total eligible requests | 99.9% over 30 days. |
| Latency | Percentage of requests completing under the 300 ms threshold | 95% of requests over 30 days. |
| Async completion | Accepted events reaching a terminal state within the deadline | 99% completed within 2 minutes. |

These numbers are examples, not universal defaults. Payment, upload, search, and health endpoints have different workloads; set thresholds based on baselines, product requirements, and dependency capabilities.

### 9.1. Defining Eligible Requests

An SLI must clearly state which requests are counted:

- Health probes, metrics scrapes, and synthetic checks can be excluded from user-facing SLIs if tracked on separate dashboards.
- Client-error 4xx responses or authorization denials are usually excluded from availability errors, while still monitored separately.
- Decide how 429 responses are counted according to contract/quota terms.
- Timeouts at the gateway or client should be linked to started requests so they are not missed.
- Internal retries should not artificially inflate the denominator; specify whether you measure external requests or individual downstream attempts.

Whenever an SLI definition changes, version your dashboards and alerts and annotate the effective timestamp to avoid misleading comparisons across periods.

### 9.2. Error Budgets

If the availability SLO is 99.9%, the error budget is 0.1% of eligible requests over the window. When the budget burns rapidly, engineering teams can slow risky rollouts, prioritize reliability work, or investigate dependencies. Error budgets shift alerting from “an error occurred” to “the error rate is threatening the service objective.”

## 10. Designing Actionable Alerts

Alerts should notify on-call engineers when human action is required. Do not alert on every non-2xx status code, as that creates noise and causes teams to ignore critical alerts.

Useful alerts include:

| Alert | Example condition | First action |
| --- | --- | --- |
| API 5xx rate high | 5xx > 5% over 5 minutes with sufficient traffic | Check recent deployments, top exceptions, dependencies, and gateway. |
| p95 latency high | p95 exceeds SLO for 10 minutes | Inspect affected routes and slow traces; check DB/cache/downstream. |
| p99 latency spike | p99 spikes sharply over baseline while p50 stays flat | Investigate tail latency, locks, retries, pool exhaustion, or unusual payloads. |
| 401 spike | 401 increases several-fold over baseline by issuer/client | Check token expiry, JWKS/key rotation, issuer/audience, and credential abuse. |
| 403 spike | 403 increases by route/action/client | Check role/scope/policy changes and enumeration patterns. |
| 429 sustained | High 429 rate for valid clients or sustained duration | Check quotas, bursts, tenant fairness, and capacity; verify `Retry-After`. |
| 502/503/504 spike | Gateway/upstream failures increase | Check upstream health, connection pools, DNS, and timeout budgets. |

Thresholds must be tuned to baselines and traffic patterns. Every alert should include an owner, severity, dashboard/runbook links, auto-resolve criteria, and remediation guidance. For low-traffic APIs, combine percentages with absolute counts or use synthetic probes.

### 10.1. Multi-Window / Burn-Rate Alerts

For SLOs, you can alert on error budget burn rate instead of a static 5xx threshold. A common pattern pairs a short and a long window to ignore brief spikes while catching sustained violations. For instance, a high burn rate over 5 minutes and 1 hour might trigger a page; a lower burn rate over 30 minutes and 6 hours might open a ticket. Exact values depend on your SLO, traffic volume, and on-call policy.

Do not copy thresholds from another service without validation. At very small sample sizes, burn rates can swing wildly; use traffic guards or synthetic monitoring.

### 10.2. Separating Availability and Security Alerts

Rising 401/403 responses may not degrade service availability, yet they can signal identity misconfiguration or active attacks. Maintain dedicated alerts/security signals for:

- Many `401` responses from a single client or issuer in a short period.
- Increasing `403` responses on sensitive endpoints or across many resource IDs.
- Increasing `404`/`405` responses matching route/method probing patterns.
- `429` responses concentrated on a single tenant or credential.
- Rising signature/token validation failures following key rotation.

Do not fold all rejected requests into the availability error rate; monitor them as security telemetry instead.

## 11. API Operations Dashboards

An effective dashboard helps on-call engineers quickly answer: is the service receiving traffic, which requests are slow or failing, and when did the change start?

Core panels include:

1. Request rate by service, route, and method.
2. Service-wide and critical-route p50/p95/p99 latency.
3. 5xx error rate alongside absolute request counts.
4. Status code distribution: 2xx, 3xx, 4xx, 5xx, plus `401`/`403`/`404`/`405`/`413`/`429`.
5. Dependency latency and errors for databases, caches, identity providers, and downstream APIs.
6. Timeouts, retries, connection pools, and queue backlogs where applicable.
7. Security denial and throttling signals by client category and route.
8. Deployment markers, config changes, and key rotation timelines for correlation.

Dashboards should provide filters by environment, service, route template, and method; avoid arbitrary filters on user/tenant IDs that explode cardinality. Link panels to corresponding traces and logs, and ensure dashboard viewers are authorized to access those records.

## 12. Custom Metric Example for Authorization Outcomes

HTTP status codes do not capture the full reason behind authorization decisions. You can maintain a dedicated counter for allow/deny decisions with a bounded set of reason codes:

```java
@Component
public class AuthorizationMetrics {
    private final MeterRegistry registry;

    public AuthorizationMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordDecision(String action, String result, String reason) {
        registry.counter(
            "api.authorization.decisions",
            "action", normalizeAction(action),
            "result", normalizeResult(result),
            "reason", normalizeReason(reason)
        ).increment();
    }

    private String normalizeResult(String result) {
        return Set.of("ALLOW", "DENY").contains(result) ? result : "OTHER";
    }

    private String normalizeAction(String action) {
        return Set.of("order.read", "order.update", "order.cancel")
            .contains(action) ? action : "other";
    }

    private String normalizeReason(String reason) {
        return Set.of("ALLOW", "MISSING_SCOPE", "TENANT_MISMATCH", "OBJECT_DENIED")
            .contains(reason) ? reason : "OTHER";
    }
}
```

This is an illustrative example; prefer enums over free-form strings in production code. Never add user IDs, resource IDs, tenant IDs, raw exceptions, or client-supplied reasons as tags. Metrics record only aggregate counts; security audits store the necessary actor/resource references in an access-controlled system.

## 13. Common Pitfalls

- **Tracking only average latency:** hides tail latency and slow request cohorts.
- **Aggregating all routes together:** slow or failing endpoints can be masked by high-traffic routes.
- **Counting all 4xx as service errors:** skews availability SLIs and creates alert noise.
- **Ignoring 401/403:** loses visibility into token issues, policy errors, or permission probing.
- **Relying solely on status codes:** misses business failures inside 2xx responses and async processing failures.
- **Using raw URLs as metric labels:** causes high cardinality and can leak IDs, query params, or PII.
- **Calculating p95 by averaging per-instance p95s:** aggregates percentiles inaccurately.
- **Measuring only application latency:** misses DNS, TLS, gateway, network, or dependency time.
- **Alerts without owners/runbooks:** on-call responders do not know what action to take.
- **Ignoring low traffic:** a single failure can cause huge percentage spikes; volume context is essential.
- **Exposing metrics endpoints publicly:** can reveal routes, throughput, dependencies, and internal architecture.
- **Logging full requests for debugging:** risks exposing tokens, cookies, payloads, or personal data.

## 14. Testing Instrumentation and Alerts

Do not wait until production to discover missing metrics or misclassified status codes. Test the following scenarios:

| Scenario | Expected result |
| --- | --- |
| Successful request | Counter increments with the right route/method/status; timer records duration. |
| Controller throws exception | Request recorded as 5xx with a normalized exception class. |
| Authentication failure | 401 recorded separately; not miscounted as 5xx. |
| Authorization denial | 403 and authorization decision counter increment; no side effects occur. |
| Resource not found | 404 recorded under route template without creating per-ID labels. |
| Rate limited | 429 increments; `Retry-After` and quota decisions match the contract. |
| Dependency timeout | Application latency/error and dependency span/metric accurately reflect the timeout. |
| Different route IDs | Metrics share the same route template without increasing label cardinality. |
| Traffic mix shift | Per-route dashboards show the shift without being masked by aggregates. |
| Zero traffic | Dashboards display no data / low traffic rather than treating a 0 error rate as healthy. |
| Metrics endpoint | Only authorized scrapers / management network can access it per policy. |
| Alert thresholds | Rules tested with synthetic data to verify firing, resolving, and suppression at low volume. |

Use load testing to simulate normal and peak traffic, and fault injection to simulate slow databases, dependency timeouts, and 5xx errors. After deploying dashboards and alerts, verify live metrics in Prometheus and cross-check sample requests against logs and traces.

## 15. Checklist for Monitoring Latency, Error Rate, and Status Codes

- [ ] Clearly define measurement points for client, gateway, application, and dependency latency.
- [ ] Track p50/p90/p95/p99 and configure histogram buckets aligned with SLOs.
- [ ] Never average percentiles across instances.
- [ ] Measure request rate alongside latency/errors to preserve denominator and low-traffic context.
- [ ] Define error rate clearly; separate 5xx/timeouts from client/policy 4xx responses.
- [ ] Monitor specific status codes, especially 401, 403, 404, 405, 413, and 429.
- [ ] Break down metrics by route template and method; never use raw paths or query strings as labels.
- [ ] Use Micrometer/Prometheus or an equivalent platform supporting histogram aggregation.
- [ ] Link metrics to traces and logs via correlation IDs without putting IDs into metric labels.
- [ ] Define clear SLIs/SLOs, error budgets, and request eligibility criteria.
- [ ] Ensure alerts include owners, severities, runbooks, traffic guards, and resolution conditions.
- [ ] Separate availability alerts from security-denial and throttling signals.
- [ ] Protect metrics/Actuator endpoints with management networks and access controls.
- [ ] Never log tokens, cookies, payloads, or PII to support dashboards.
- [ ] Test instrumentation, cardinality, alert firing, and zero-traffic behavior.

Monitoring latency, error rate, and status codes delivers value when all three signals are consistently defined, measured by route and method, and tied to service objectives. Percentiles with histograms expose slow requests; error rates reveal actual failure levels; status codes distinguish successful responses, server failures, and policy rejections. Combined with traces, logs, audits, and actionable alerts, operations teams can protect availability while catching authentication, authorization, and API abuse anomalies early.
