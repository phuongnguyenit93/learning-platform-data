# Dashboards, Alerts, and Linking to Runbooks

At 09:15, the error rate for **`POST /v1/orders`** climbs right after a deployment. The dashboard still shows low CPU; on-call engineers receive 50 notifications saying "5xx > 1%" from individual pods without knowing how many customers are affected, whether the fault lies in the API or the database, or what to do first. A dashboard packed with charts that **leads to no decision** is not useful observability. Conversely, alerts carrying **user impact, an accountable owner, corroborating evidence, and a runbook link** help teams confirm incidents, mitigate damage, and verify recovery.

This lesson belongs to the **Observability** chapter of module `INTEGRATION_API_REST`: REST APIs built on clear resources/URIs, HTTP methods, and status codes, combined with pagination, caching, idempotency, authentication, authorization, error handling, and Java/Spring testing. We design dashboards around a REST request journey, configure **SLI/SLO**-based alerts, link alerts directly to **actionable runbooks**, and protect telemetry from leaking sensitive data.

## 1. Objectives and Key Concepts to Distinguish

After this lesson, you can:

1. Select user-facing **SLIs** and API **SLOs** rather than relying solely on CPU or raw request counts.
2. Structure dashboards into **overview → route/dependency drill-down → trace/log evidence → runbook**, controlling time ranges and label cardinality.
3. Write PromQL queries for **RPS, 5xx ratio, p95/p99 latency, 429s, queues, and connection pools**, accounting for low-traffic edge cases.
4. Compute **error budgets** and configure **multi-window burn-rate** alerts, separating immediate pages from business-hours triage.
5. Instrument **Spring Boot Actuator/Micrometer** and safely correlate metrics with traces, spans, and logs.
6. Write incident runbooks covering confirmation, triage branching, safe mitigation, recovery verification, and closure.
7. Test metrics, HTTP statuses, Prometheus rules, runbook links, and game-day drills while enforcing access control and privacy.

| Term | Meaning | Example for Orders API |
|---|---|---|
| **Metric** | Aggregated time-series measurement | Request counts, duration histograms, pool pending waiters |
| **Log** | Discrete event record | Duplicate operation ID, DB connection failure |
| **Trace** | Request span tree across services | Gateway → Orders API → DB → Payment |
| **SLI** | Ratio or latency reflecting service level | 99.95% of valid requests do not hit 5xx |
| **SLO** | Quality target over a time window | ≥ 99.9% valid requests succeed over 30 days |
| **Error budget** | Permissible failure margin under the SLO | 0.1% of eligible requests in the window |
| **Alert** | Condition requiring human or automated action | Budget burning too quickly across two windows |
| **Runbook** | Operational procedure tied to an alert | Verify fault, roll back / shed load, confirm recovery |

**Dashboards are not the business source of truth**: a `202` response confirms intake, not job completion; a `201` may commit the order row while downstream email or payment still sits pending. Track **both HTTP requests and workflow outcomes** rather than equating every `2xx` with commercial success.

## 2. Starting from User Journeys and Observation Boundaries

Consider **`POST /v1/orders`** creating an order and triggering asynchronous payment. Users care about: **Did my order succeed?**, **How long did it take?**, **Will retrying create a duplicate?** Operators care about: **Which layer broke first?**, **What changed recently?**, **How do we recover safely?**

~~~mermaid
flowchart LR
    C["Client / SDK"] --> G["Ingress / API Gateway"]
    G --> A["Orders API"]
    A --> DB["Primary DB + Outbox"]
    A --> Q["Queue / Dispatcher"]
    Q --> P["Payment dependency"]
    A --> M["Metrics: status / latency / RPS"]
    DB --> N["Business metrics: commit / outbox lag"]
    P --> N
    G --> T["Trace context"]
    A --> T
    P --> T
    M --> D["Dashboard + SLO"]
    N --> D
    D --> E["Alert → Runbook → Owner"]
~~~

A **request ID** helps support look up one HTTP exchange; a **trace ID** connects instrumented spans; an **operation ID / idempotency key** identifies a *logical operation* across retries. Each serves a distinct purpose. Never turn raw idempotency keys, JWTs, or user IDs into metric labels; keep lookup keys in access-controlled, retention-bounded logs.

### 2.1. Choosing Signals by Layer

| Observation Layer | Minimum Signals | Question Answered |
|---|---|---|
| **User / API** | RPS, 5xx, p95/p99, timeouts, 429, synthetic probes | Are real users calling the API successfully? |
| **Business** | Orders committed, failed, idempotency replays, payment pending, outbox age | Do HTTP `2xx`s yield expected outcomes? |
| **Dependencies** | DB pool active/pending, query errors, broker backlog, external API errors | Where is the bottleneck? |
| **Resources (USE)** | Utilization, saturation, errors: CPU, heap, threads, connections/queues | Out of capacity, queueing, or infra errors? |
| **Changes** | Release version, rollout/canary, config/feature flags, deploy timestamps | Did anomalies coincide with a change? |

Two complementary frameworks apply: **RED** (Rate, Errors, Duration) for HTTP services, and **USE** (Utilization, Saturation, Errors) for resources. Tracking only RPS and CPU misses **DB locks, connection-pool waits, idempotency backlogs, and broken auth policies**.

### 2.2. Tying Observability Signals to the HTTP Contract

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: order-operation-31
Content-Type: application/json

{"cartId":"cart-19"}
~~~

When a downstream saturates, the API may respond:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 10
Cache-Control: no-store
Content-Type: application/problem+json

{"type":"about:blank","title":"Service unavailable","status":503}
~~~

HTTP metrics record one **503 attempt**, while traces/logs pinpoint pool waits, dependency stalls, or bad deploys. Yet if the DB committed before the response was lost, **`503`/timeout does not prove the operation failed**: monitoring must link **operation records / idempotency replays** rather than counting every failed HTTP attempt as a lost order. **`401/403`** signal authN/authZ failures or IdP misconfigurations; **`429`** quota throttling differs from **`503`** system overload. Each needs its own dashboard slice and runbook.

## 3. Defining SLIs and SLOs Before Building Charts

An **API availability SLI** needs an explicit numerator and denominator. For order routes, consider eligible requests returning **2xx/3xx/5xx** with **5xx** treated as service failures:

\[
\mathrm{errorRate} = \frac{\text{eligible 5xx requests}}{\text{eligible 2xx + 3xx + 5xx requests}}
\]

A **99.9% availability SLO over 30 days** equals a **0.1% eligible-request error budget**, which does not automatically mean 43 minutes of downtime under uneven traffic. Client-caused **`401/403/400/404`** may be excluded from this availability SLI while still tracked separately. **`429`** needs explicit policy: legitimate per-user quota throttling is not a service outage, whereas overly tight limits blocking valid buyers harm customers and must not be ignored.

**Exclude metrics scrapes, health probes, and internal routes** from user-SLO denominators, and never count `202` responses as "payment successful" when payment runs asynchronously afterward. A **client timeout** can occur even if the app eventually logs 200; add gateway/client telemetry or synthetic SLIs rather than treating server-only 5xx as the full user experience.

### 3.1. Availability, Latency, and Business Outcomes

| SLI | Sample Definition | Common Pitfall |
|---|---|---|
| **Request availability** | `1 - (5xx / eligible requests)` over 30 days | Any excluded 4xx needs documented rationale |
| **Latency** | Share of eligible POSTs finishing within 500 ms | p95 ignores the remaining 5% tail |
| **Checkout correctness** | Non-duplicate committed orders / confirmed logical orders | One retried POST creates multiple HTTP requests |
| **Async completion** | Jobs succeeding within 2 minutes / valid accepted jobs | `202` does not mean completed |
| **Data freshness** | p99 outbox age or replica lag within bound | Staleness rarely triggers HTTP 5xx |

With histograms, compute latency ratio under threshold as **bucket `<= 500 ms` divided by total count**. Never average per-pod p95s to claim a "service-wide p95": **percentiles do not average like counters**. Aggregate **bucket counters** first and then compute `histogram_quantile`, or use another mergeable distribution sketch.

### 3.2. Error Budgets and Burn Rate

For a 99.9% SLO, the allowable error fraction is **e = 1 − 0.999 = 0.001**. If a window sees a **1.44%** error rate, the burn rate is **0.0144 / 0.001 = 14.4×**. Given sufficient, representative volume, one hour at 14.4× spends roughly **2% of a 30-day budget** on a time-uniform traffic assumption. When traffic varies, inspect both **error ratio and eligible request volume**.

**Burn-rate alerting** beats fixed 5xx thresholds across all routes because it directly reflects SLO threat. However, burn rate alone does not diagnose root cause; good alerts also attach route/service/region context, dashboards, traces, and runbooks.

## 4. Designing Dashboards: From Symptoms to Action

Every dashboard needs an **audience and a decision**. On-call dashboards answer "Are users impacted, where, and what do we do?"; developer dashboards answer "Which component is slow or failing?"; product dashboards answer "How many logical orders completed?". Never cram 100 flat charts onto a single unorganized page.

### 4.1. Tier 1: On-Call Service Overview

| Placement | Panel | Purpose / Navigation |
|---|---|---|
| Top bar | **30-day SLO, remaining budget, active alerts** | Immediate impact and priority |
| Row 1 | **Request rate; 5xx error ratio; p50/p95/p99 latency** | Aligned time range with deploy annotations |
| Row 2 | **Error rate by URI template & method; 429/503** | Pinpoint affected routes, drill down |
| Row 3 | **DB pool pending, outbox age, queue backlog, dependency latency** | Surface immediate bottlenecks |
| Row 4 | **Committed orders, duplicates suppressed, payment pending/failed** | Separate HTTP errors from business outcomes |
| Sidebar | **Owner/on-call, runbook links, recent deploys** | Zero hunting for docs during incidents |

Keep every panel consistent on **UTC (or clearly labeled timezone), window length, units** (req/s, ms/s, %, bytes, count), and labels (**service, environment, region, route template**). Provide tenant/region filters **only when access controls and cardinality allow**. Overview panels should aggregate by **service/region**, never displaying individual users, resource UUIDs, raw paths, or tokens.

### 4.2. Tier 2: Drilling Down from Route to Evidence

When `POST /v1/orders` shows high p99, click into the route detail view containing: **latency histogram**, status breakdown, release version, pool waits, slow DB queries, downstream timeouts, retries, idempotency replays, and commit rates. From metric **exemplars (where supported by exporter/tracing)** jump straight to a sample trace, then from trace ID to filtered logs.

**Links must preserve time range, service, region, and route.** If an alert fired at 09:15 and the dashboard opens "Last 5 minutes" at 10:00, responders miss the onset entirely. Alert payloads should carry **`startsAt`, low-cardinality labels, and pre-scoped deep links** so responders never waste time re-entering filters.

### 4.3. Three Common Anti-Patterns

1. **Per-pod dashboards with no service aggregate:** pod restarts reset counters and break totals, hiding overall customer impact.
2. **A lone "average API latency" chart:** tail latency can run tens of times higher than p50; p99 and bucket distributions expose stalled cohorts.
3. **Error-rate graphs without request volume:** 1 error out of 1 request displays 100% error rate during tiny traffic; show numerator/denominator and pair with low-traffic alert gates.

## 5. PromQL Queries for REST APIs

Examples assume Micrometer exports `http.server.requests` to Prometheus as `http_server_requests_seconds_count`, `_sum`, and (with histograms enabled) `_bucket`, with common tags `application`, `uri`, `method`, `status`, and `outcome`. Actual names/tags vary by version, registry, filter, and config—**verify real metric and label names on your metrics endpoint** before trusting copied queries.

### 5.1. Request Rate and HTTP Errors

~~~promql
# Total requests/s for orders API, excluding health/metrics.
sum(rate(http_server_requests_seconds_count{
  application="orders-api",uri=~"/v1/orders.*"
}[5m]))

# 5xx requests/s by route template.
sum by (uri,method) (
  rate(http_server_requests_seconds_count{
    application="orders-api",uri=~"/v1/orders.*",status=~"5.."
  }[5m])
)

# 429 requests/s; kept separate to distinguish quotas from service overload.
sum by (uri) (
  rate(http_server_requests_seconds_count{
    application="orders-api",status="429"
  }[5m])
)
~~~

Availability error ratio per Section 3:

~~~promql
sum(rate(http_server_requests_seconds_count{
  application="orders-api",uri=~"/v1/orders.*",status=~"5.."
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    application="orders-api",uri=~"/v1/orders.*",
    status=~"2..|3..|5.."
  }[5m])),
  0.000001
)
~~~

This yields **error ratio**, not availability (`availability = 1 - error_ratio`). **`clamp_min`** only prevents division by zero—it does not turn an empty traffic window into proof of health. Handle zero traffic with explicit **no-data** indicators, probes, or volume thresholds. Never drop **`5xx`** from the denominator, and never restrict the denominator to **`200`** when valid APIs return `201/202/204`.

### 5.2. Service-Wide and Per-Route Latency

~~~promql
# p95 latency computed from histogram buckets merged across replicas.
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api",uri=~"/v1/orders.*"
    }[5m])
  )
)

# p99 for one specific route.
histogram_quantile(
  0.99,
  sum by (le) (
    rate(http_server_requests_seconds_bucket{
      application="orders-api",uri="/v1/orders",
      method="POST"
    }[5m])
  )
)
~~~

Units are **seconds** (UI panels can format as ms). `histogram_quantile` requires real exported buckets; `count/sum` alone cannot reconstruct p95/p99 from averages. Histograms approximate quantiles based on bucket edges, so configure buckets around SLO targets (e.g., **100 ms, 300 ms, 500 ms, 1 s, 2 s**) rather than assuming defaults have enough resolution.

For an SLI like "ratio of requests under 500 ms," divide bucket `le="0.5"` (when exported) by total count over the exact same route/status set. Also compare client-side/gateway latency against server-side latency to spot time lost in networks, TLS, queues, or proxies.

### 5.3. Label Selection, Rates, and Aggregation Rules

- Always wrap counters in **`rate()` / `increase()`**—never plot raw cumulative counters as "RPS." Apply `rate()` per series **before `sum()`** so pod restarts reset cleanly.
- **`uri`** must be a **route template** like `/v1/orders/{id}`, never a raw path like `/v1/orders/8bf...` that explodes cardinality.
- For service-wide error rates, never average per-pod 5xx ratios: divide **total 5xx by total eligible requests** so pods are weighted by traffic.
- Never mix staging and production: filter **`application`, `environment`, `cluster/region`** explicitly.
- Alert on **scrape gaps / missing telemetry** separately so missing data never looks like 0 errors.

Business counters like **orders committed, idempotency replays, and outbox pending** need clear units, owners, and commit boundaries. Never increment "committed" right after DTO validation or JPA `save`: business metrics must align with **transaction commit**.

## 6. Instrumentation with Java, Spring Boot, and Micrometer

**Spring Boot 3 / Spring Framework 6** integrates Micrometer Observation and Actuator for HTTP server metrics; Prometheus export requires the matching registry dependency (e.g., `spring-boot-starter-web`, `spring-boot-starter-actuator`, `micrometer-registry-prometheus`, plus Spring Security if protected). Add the Micrometer Tracing bridge and OTLP exporter compatible with your Boot version when shipping traces.

### 6.1. Endpoint and Histogram Configuration

~~~properties
spring.application.name=orders-api
management.endpoints.web.exposure.include=health,info,prometheus
management.endpoint.health.probes.enabled=true
management.metrics.tags.application=orders-api
management.metrics.distribution.percentiles-histogram.http.server.requests=true
management.metrics.distribution.slo.http.server.requests=100ms,300ms,500ms,1s,2s
~~~

**Protect `/actuator/prometheus`**: serve it over an internal listener/network with mTLS or scraper authentication, network policies, and Spring Security rules—**never expose it to the public Internet** just for Grafana. Verify actual endpoints after startup since management ports and base paths may differ. Enabling histograms multiplies bucket series; enable selectively on key SLIs and measure Prometheus cost before enabling globally.

For JWT-protected APIs, `SecurityFilterChain` must validate signatures, issuer, audience, and scopes—metrics never replace access control. Test liveness/readiness and Prometheus exposure rules separately so sensitive management endpoints never share public customer routes.

### 6.2. Recording Business Outcomes Past the Commit Boundary

HTTP auto-instrumentation records duration and status, yet **cannot tell whether a business transaction committed**. A facade outside the transactional service can record outcomes once the transactional proxy returns:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

record OrderReceipt(String id, String status) {}
record VerifiedActor(String tenantId, String userId) {}
record CreateOrderRequest(String cartId) {}

interface TransactionalOrderService {
    // Bean runs @Transactional via Spring proxy; returns only after commit.
    OrderReceipt create(VerifiedActor actor, CreateOrderRequest request);
}

@Component
class OrderCreationTelemetry {
    private final TransactionalOrderService orderService;
    private final MeterRegistry metrics;

    OrderCreationTelemetry(
            TransactionalOrderService orderService,
            MeterRegistry metrics) {
        this.orderService = orderService;
        this.metrics = metrics;
    }

    OrderReceipt create(VerifiedActor actor, CreateOrderRequest request) {
        Timer.Sample duration = Timer.start(metrics);
        try {
            OrderReceipt receipt = orderService.create(actor, request);
            metrics.counter("orders.create.transaction",
                    "result", "returned_after_commit").increment();
            return receipt;
        } catch (RuntimeException error) {
            metrics.counter("orders.create.transaction",
                    "result", "exception").increment();
            throw error;
        } finally {
            duration.stop(metrics.timer("orders.create.duration",
                    "operation", "create"));
        }
    }
}
~~~

**Critical precondition:** the interface must be backed by a **Spring-managed `@Transactional` bean** invoked through its proxy; self-invocation bypassing the proxy breaks the post-commit assumption. **`returned_after_commit`** only proves the local method returned after commit—**not** that the HTTP response reached the client or that downstream payment finished. Likewise, **`exception`** does not guarantee rollback (connections can drop mid-commit or callbacks can fail post-commit); durable conclusions require **operation IDs and database reconciliation**.

Never use **`tenantId`, `userId`, `cartId`, raw URIs, or tokens** as counter/timer tags: series grow per customer and leak data. Stick to bounded **`operation`, `outcome`, `service`, `region`** values. For key business metrics, define how idempotent replays behave so one **logical commit** stays distinct from multiple **HTTP attempts**.

### 6.3. Correlating Traces and Logs Safely

**W3C Trace Context** propagates **`traceparent`** across gateways and instrumented Java HTTP clients. Traces expose slow DB spans, queue waits, and upstream 503s; logs correlate via trace/span IDs when wired. Safe log example:

~~~json
{
  "timestamp": "2026-11-18T09:15:21Z",
  "level": "WARN",
  "service": "orders-api",
  "traceId": "81bf2f4b7e1f46b38b63128a9f6c2385",
  "spanId": "7a0823d41c752e93",
  "route": "POST /v1/orders",
  "operationType": "create-order",
  "errorCode": "DB_POOL_EXHAUSTED",
  "durationMs": 1900
}
~~~

This is a sample log schema—it is **not** emitted automatically without configuring structured logging and tracing exporters. Never log JSON bodies with shipping/card details, passwords, `Authorization`, `Cookie`, API keys, or raw idempotency keys. Client-supplied **`X-Request-Id`** headers can be spoofed; validate length/characters and never treat them as trusted identity. Trace sampling needs explicit policy across rare requests, critical errors, and high traffic—and **never treat sampled traces as complete statistical counts** replacing metric counters.

## 7. Designing Alerts: Actionable Signals, Not "Red Charts"

An alert that **pages on-call** must satisfy three rules: user impact severe enough to require **immediate** action, **diagnostic/mitigation guidance**, and an **accountable owner**. Issues better investigated later belong in tickets or dashboards rather than waking people at night.

### 7.1. Alert Classification and Priority

| Condition | Appropriate Tier | Action |
|---|---|---|
| High multi-window SLO burn with sufficient traffic | **Page** | Confirm impact, run runbook, mitigate |
| Moderate sustained burn over several hours | **Ticket / business hours** or page per policy | Investigate dependency/capacity before budget exhausts |
| Multi-region synthetic checkout failures | **Page** on critical journeys | Check gateway, auth, DNS/TLS, and backends |
| Rising route p99 without breaching SLO | Warning / observe | Profile tail latency and optimize before user impact |
| Redis/DB pool approaching saturation | Warning, or page once user-impacting | Tune admission/retries/capacity; avoid alert storms |
| Single pod restart | Usually **no page** if HA holds | Monitor; act if replicas lose HA or impact users |
| 429 surge during valid campaign | Business / security review | Separate quota policy from capacity overload |

**Pager fatigue** is a design flaw: one outage across 100 pods must not fire 100 separate pages. **Group by `service`, `region`, and `alertname`**, deduplicate, and route to the primary owner; treat pod/instance names as diagnostic metadata rather than independent pages. Use time-bounded, audited maintenance silences rather than permanent silences that mask real outages.

### 7.2. Multi-Window, Multi-Burn-Rate SLO Alerting

For a 30-day 99.9% SLO, a common pattern checks both **1-hour and 5-minute** windows at a **14.4×** burn rate to page on sustained fast burns, paired with **6-hour + 30-minute** windows at **6×** burn for slower yet serious degradation. These windows and thresholds are **starting templates to calibrate** against traffic volume, seasonality, and on-call policies—never substitutes for observing real impact.

Example Prometheus recording and alert rules matching Section 3's route/status population (in production, manage expressions via rule templates and verify label alignment):

~~~yaml
groups:
  - name: orders-slo
    interval: 30s
    rules:
      - record: orders:eligible_requests:rate5m
        expr: sum(rate(http_server_requests_seconds_count{application="orders-api",uri=~"/v1/orders.*",status=~"2..|3..|5.."}[5m]))
      - record: orders:server_errors:rate5m
        expr: sum(rate(http_server_requests_seconds_count{application="orders-api",uri=~"/v1/orders.*",status=~"5.."}[5m])) or vector(0)
      - record: orders:error_ratio:rate5m
        expr: orders:server_errors:rate5m / clamp_min(orders:eligible_requests:rate5m, 0.000001)
      - record: orders:eligible_requests:rate1h
        expr: sum(rate(http_server_requests_seconds_count{application="orders-api",uri=~"/v1/orders.*",status=~"2..|3..|5.."}[1h]))
      - record: orders:server_errors:rate1h
        expr: sum(rate(http_server_requests_seconds_count{application="orders-api",uri=~"/v1/orders.*",status=~"5.."}[1h])) or vector(0)
      - record: orders:error_ratio:rate1h
        expr: orders:server_errors:rate1h / clamp_min(orders:eligible_requests:rate1h, 0.000001)
      - alert: OrdersHighErrorBudgetBurn
        expr: |
          (orders:error_ratio:rate1h > 0.0144)
          and (orders:error_ratio:rate5m > 0.0144)
          and (orders:eligible_requests:rate1h > 0.1)
        for: 2m
        labels:
          severity: page
          team: orders
          service: orders-api
        annotations:
          summary: "Orders API consuming error budget rapidly"
          description: "Verify 5xx numerator, request volume and recent deploys."
          runbook_url: "https://runbooks.example.test/orders/availability"
          dashboard_url: "https://observability.example.test/d/orders-overview"
~~~

**0.0144 = 14.4 × 0.001**, a **1.44%** error rate threshold for a 99.9% SLO. The **0.1 req/s over 1 hour** volume gate is illustrative rather than universal; for critical low-traffic APIs, pair with **synthetic checks** and no-data alerts instead of hiding failures. This rule produces **one service-wide `orders-api` alert**; to alert per region, change aggregations consistently to **`sum by (region)`** across every recording rule and alert and test label matching.

**Technical caveat:** if the service has never emitted a 5xx, `status=~"5.."` series do not exist yet. The example uses **`or vector(0)`** for an **unlabeled aggregate numerator**, while still requiring non-zero eligible denominator traffic. When grouping by region or route, zero-fill with **matching denominator labels** rather than an unlabeled vector—and maintain separate **scrape-gap / no-traffic** alerts so missing telemetry is never mislabeled healthy. Add `environment`/`cluster` selectors so staging never mixes with production.

### 7.3. Alert Payloads and Alertmanager Routing

Every alert needs **`severity`, `owner`/`team`, `service`, `region` (if applicable), SLO/threshold, `startsAt`**, plus **`summary`, `dashboard_url`, and `runbook_url`** annotations. Incident tooling needs backup escalation. Configure Alertmanager to **group, deduplicate, inhibit warnings when a matching critical fires, and set sensible repeat intervals** without silencing unrelated incidents. If dashboards/runbooks require SSO, test links using a **real on-call account** rather than only the dashboard author's session.

Never embed **customer trace IDs, JWTs, emails, or token-bearing URLs** inside alerts routed to chat or paging tools with differing retention. Link only to least-privilege internal pages; `example.test` links above are illustrative placeholders.

## 8. Runbooks Linked from Alerts: What Does On-Call Do?

**Runbooks are not architecture docs**: architecture docs explain how systems work; runbooks answer **when to use this, how to confirm, what safe actions to take, and when to stop or escalate**. Host runbooks where on-call engineers have immediate access during outages—broken links, unreachable VPN-only wikis, or vague advice saying "check logs" defeat the entire alert.

### 8.1. Sample Runbook for `OrdersHighErrorBudgetBurn`

Title: **RB-ORDERS-AVAILABILITY** (v1.0, owner: Orders Platform team).

Trigger: **`OrdersHighErrorBudgetBurn`** alert or failing synthetic order journey; affected region appears in the alert. Objective: **cut user-facing errors immediately, safeguard orders and funds, and verify recovery**. Links: orders overview dashboard, route drill-down, trace search, deploy history, and on-call escalation (configured in your real environment, illustrated by `example.test` above).

**Step 1 — Verify in the first few minutes**

- Open the dashboard scoped to **`startsAt`**, checking eligible requests, 5xx count, p95/p99, and synthetic probes. If traffic or metrics are absent, separate **no-data** from a live outage.
- Identify affected **routes, regions, deploy versions, and customer cohorts**; inspect 401/403, 429, and 503 independently so auth or rate-limit policies aren't mistaken for DB faults.
- Pull **a few sample traces** under authorized access; pivot to logs via trace ID without pasting tokens or customer payloads into incident channels.

**Step 2 — Pick the investigation branch from evidence**

| Evidence | Investigation Branch |
|---|---|
| 5xx jumped right after deploy | Compare canary/previous release, config/feature flags, schema compatibility |
| Rising DB pool pending + high query latency | Connection saturation, lock contention, slow queries, DB health |
| Rising upstream payment 5xx/timeouts | Circuit breaker, retry storm, dependency SLA, outbox state |
| Growing queue/outbox age while HTTP POST stays 201/202 | Stalled jobs/workflows, consumer lag, poison messages |
| 429 surge confined to specific tenant/route | Rate-limit policy, real traffic spike, abuse, false positives |
| Failures isolated to one region | Ingress, DNS/TLS, regional dependency, traffic routing |

**Step 3 — Mitigate safely**

- If a recent rollout caused it, **roll back or toggle the feature flag** via approved procedures after checking schema/traffic compatibility—rolling back code onto an incompatible migration can worsen the outage.
- When downstreams saturate, apply **admission control, retry caps, bulkheads/circuit breakers**, or pause non-critical background jobs; watch queue limits and avoid duplicating financial requests.
- For capacity shortfalls, scale replicas or connections **only after identifying the true bottleneck**: adding API replicas worsens a DB connection shortage.
- **Never turn off authorization, idempotency, or audits, or purge queues/DBs just to "make charts green."** For uncertain payment outcomes, hold `PENDING`/`UNKNOWN` and reconcile rather than retrying the charge under a fresh operation key.

**Step 4 — Verify recovery and close the incident**

- Observe error rates, p95/p99, synthetic probes, and eligible request volume **across multiple windows**—never close after a single 1-minute clean reading.
- Verify **orders committed, idempotency replays, payment pending counts, and outbox backlogs** returned to acceptable bounds; HTTP can look healthy while backlogs drop data.
- Document timeline, customer impact, mitigation, trace/dashboard links, and follow-up owners; **postmortems** must update alerts and runbooks wherever gaps appeared.

This is a **template**: production runbooks need named on-call contacts, environments, permissions, dashboard IDs, and **verified rollback commands with safety guards**. Keep destructive shell commands out of general runbooks unless reviewed/approved; production data mutations belong in specialized, approved procedures.

### 8.2. Other Essential Runbooks for a REST API

| Alert | What the Runbook Should Cover | Why One Playbook Cannot Fit All |
|---|---|---|
| **OrdersAvailabilityBurn** | 5xx, dependencies, rollback, affected customers | Prioritizes HTTP success and correctness |
| **OrdersLatencyBurn** | Tail latency, DB/pools, queues, SLO thresholds | Can stay HTTP 200 while stalling; needs p99 analysis |
| **OrdersHigh429** | Rate policies, retry storms, fair tenant isolation | 429 may reflect valid limits rather than server faults |
| **OrdersOutboxLagHigh** | Dispatchers/consumers, DLQs, operation reconciliation | 201/202 does not prove workflow completion |
| **OrdersNoTelemetry** | Scrape targets, exporters, network policies, missing metrics | Missing metrics do not mean zero errors |
| **OrdersAuthAnomaly** | Unusual 401/403s, IdP/JWKS, abuse, key rotation | Never disable auth to "fix" errors or latency |

A **429** runbook must explain how to detect valid users blocked mistakenly, check per-actor/tenant quotas, and inspect `Retry-After`—never blindly raising global limits for one noisy partner. Runbooks for **idempotency replays or payments** must always separate **HTTP attempts** from **logical operations**, ensuring error-rate fixes never cause double charges.

### 8.3. Runbook Versioning and Lifecycle

Give each runbook an **owner, review date, trigger/alert name, service scope, prerequisites, rollback/fallback steps, escalation path, closure criteria, and dashboard/query links**. Whenever routes, PromQL metric names, deployments, or on-call rotations change, update **dashboards, alerts, and runbooks in the same change**. Keep URLs stable with redirects if docs move, and verify internal links, access rights, and panel rendering using an on-call role account.

## 9. Telemetry Safety, Security, and Integrity

**The observability pipeline stores sensitive operational data.** Even though logs and traces aren't API responses, they can leak addresses, access tokens, accounts, query params, headers, and partner data. Safeguards:

- **Least privilege and retention:** scope access by team/region/tenant, audit reads, encrypt in transit and at rest, and enforce TTLs and deletion rules per policy.
- **Allowlist redaction:** record route templates, error codes, durations, and trace IDs; never log **`Authorization`, `Cookie`, `Set-Cookie`, passwords, PII, signed URLs, or full bodies** by default.
- **Cardinality and cost budgets:** keep `orderId`, raw `tenantId`, emails, `requestId`, and `traceId` out of metric labels to prevent series explosion, memory exhaustion, and leaks.
- **Trusted trace propagation:** never treat client-supplied baggage as verified tenant/role claims; never forward sensitive trace headers or baggage to untrusted hosts.
- **Telemetry resilience:** slow collectors or backend outages must never stall checkout via unbounded synchronous log writes; use bounded buffers, backpressure, or metered drops.
- **Monitoring authentication:** release-correlated 401/403 shifts can indicate bugs or attacks; monitor centrally while minimizing data so telemetry does not become a shadow user-tracking database.

**Broken alerts create operational risk too:** clean dashboards missing an exporter, queries mixing staging into production, or error ratios diluted by health-check scrapes falsely report "system healthy." Test **SLI definition integrity**, no-data handling, and alignment against synthetic probes—not merely that Prometheus returns HTTP 200.

## 10. Testing Metrics, Alerts, and Runbooks

Dashboards and alerts are **contract-backed software** requiring tests. Do not wait for the first production outage to discover a PromQL label mismatch, wrong burn threshold, broken runbook URL, or missing on-call log permissions.

### 10.1. Testing Metrics at the Java/Spring Boundary

JUnit 5 + **`SimpleMeterRegistry`** test confirming Section 6's facade emits the right counters when the service returns (using a fake synchronous service, no DB required):

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderCreationTelemetryTest {
    @Test
    void countsSuccessfulReturn() {
        var registry = new SimpleMeterRegistry();
        TransactionalOrderService fake = (actor, request) ->
                new OrderReceipt("o-test", "PENDING");
        var telemetry = new OrderCreationTelemetry(fake, registry);

        telemetry.create(new VerifiedActor("tenant-test", "user-test"),
                new CreateOrderRequest("cart-test"));

        double count = registry
                .get("orders.create.transaction")
                .tag("result", "returned_after_commit")
                .counter().count();
        assertEquals(1.0, count);
        assertNotNull(registry.find("orders.create.duration")
                .tag("operation", "create").timer());
    }
}
~~~

**Test limitation:** the fake never commits, so this proves only **metric increments on normal service return**. Integration tests need a **Spring-proxied `@Transactional` service + PostgreSQL/Testcontainers**: successful writes increment the commit counter post-commit, while forced unique-constraint failures at commit do not. Verify indeterminate commit failures aren't falsely marked **definite rollback**, backed by operation records/reconciliation. Run **`MockMvc`** HTTP tests over real `GET/POST/401/403/409/429/500` flows and confirm the scraper receives accurate route templates and statuses.

### 10.2. Testing Prometheus Rules and Missing-Data Conditions

Version-control Prometheus alerting and recording rules alongside dashboards and runbooks; run **`promtool check rules`** for syntax/schema checks and **`promtool test rules`** with synthetic series for logic checks. Cover:

| Synthetic Input | Expected Behavior |
|---|---|
| Steady traffic, 5xx below SLO | No page |
| Sustained high 5xx past 1 hour and 5 minutes | Burn-rate alert fires per evaluation/`for` |
| 30-second spike that recovers | No page thanks to multi-window / `for` |
| 1 request with 1 error in 1 hour | Volume gate prevents page; probes guard low traffic |
| Rising 429 with flat 5xx | **Dedicated rate-limit** alert fires, not availability page |
| Missing 5xx series while 2xx remains steady | Error-rate panel shows 0 or defined state rather than disappearing |
| Scrape target vanishes | **Missing-telemetry / no-data** alert fires instead of fake green |
| Pod restart / counter reset | Rate shows no artificial spike from manual counter subtraction |
| Uneven traffic across regions | Aggregate ratio sums counters rather than averaging ratios |
| Post-deploy error with wrong link time range | Deep-link, time-range, and rollout-annotation tests catch it |

When **no 5xx counter exists yet**, recording rules can zero-fill missing numerators while still requiring **existing eligible traffic in the denominator**. For a **single unlabeled service aggregate**:

~~~promql
(sum(rate(http_server_requests_seconds_count{
  application="orders-api",uri=~"/v1/orders.*",status=~"5.."
}[5m])) or vector(0))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    application="orders-api",uri=~"/v1/orders.*",status=~"2..|3..|5.."
  }[5m])),
  0.000001
)
~~~

**`or vector(0)`** here works only for an unlabeled aggregate. When grouping by region or route, zero-fill with **labels matching the denominator** instead of an unlabeled vector—and pair with target-down alerts so missing exporters aren't masked. Never assume a PromQL query returning `0` proves health when the exporter is down.

### 10.3. Game-Day Drills and Verifying `runbook_url`

In test/staging, **inject controlled 5xx or latency**, induce DB pool waits via a mock dependency, and shut down an exporter:

1. Record fault start time, test traffic rate, and deploy version.
2. Verify alerts fire with the right severity, owner, grouping, and timing—**never send staging drills to production pagers**.
3. Open the runbook directly via **`runbook_url` in the fired alert** using an on-call-equivalent account; verify the dashboard opens to the right time range and route.
4. Follow runbook branches from metrics to traces/logs, verifying mitigation and rollback/reversal paths work.
5. Clear the fault, confirm alerts resolve, SLOs recover, and backlogs drain, then record any runbook gaps.

**Synthetic probes** must use dedicated test data, least-privilege accounts, idempotency/cleanup, and bounded cost—never place real live purchases/payments on a cron just for probe checks. For async job/report probes, test **both creation and polling completion** rather than equating `202` with success.

## 11. Exercise: Dashboards and Alerts for the Orders API

An **Orders API** runs four replicas with PostgreSQL, Redis, and Payment API. Request availability SLO is **99.9% over 30 days**, latency SLO is **95% of `POST /v1/orders` under 500 ms**, and outbox events must dispatch within **2 minutes**. During a new deployment, POST 5xx spikes while payment jobs stall—yet `GET /v1/orders` keeps working.

Produce a reviewable design covering:

1. **SLI definitions:** numerator/denominator for availability, latency, and async completion; handling 401/403/429 and low traffic.
2. **Two-tier dashboard:** at least six overview panels and four drill-down panels with units, windows, route/status dimensions, owner, and deep links.
3. **PromQL:** RPS by route, 5xx ratio, p95 from histograms, isolated 429s, pool pending, and outbox backlog/oldest age using system metrics.
4. **Alerts:** multi-window burn rate for the 99.9% SLO, no-telemetry, and outbox lag—specifying severity, grouping, and page-storm prevention.
5. **Runbook:** trigger, impact check, recent-change check, safe mitigation, closure criteria, and escalation.
6. **Java/Spring:** where to record order-commit and payment-state metrics without logging credentials/PII or putting `orderId` into metric tags.
7. **Testing:** rule tests, HTTP integration, a 5xx game day, a scrape outage drill, plus verifying dashboard/runbook links under on-call permissions.

*Hints:* HTTP **`201`** only confirms the order resource was created per contract, not that payment finished. Outbox lag alerts must stay distinct from API 5xx. If 5-minute errors spike while 1-hour burn is still low, multi-window alerts may intentionally hold off paging; critical checkout synthetics catch low-traffic issues sooner. Every mitigation must preserve idempotency, access control, and payment reconciliation.

## 12. Checklist and References

- [ ] Every SLI defines **numerator, denominator, window**, justified status exclusions, and an explicit owner.
- [ ] Dashboards show **traffic, 5xx, latency, budget, 429s, business outcomes, and dependency saturation**.
- [ ] Metrics use **route templates** with bounded label cardinality and histogram buckets aligned to latency SLOs.
- [ ] PromQL applies `rate()` before `sum()`, sums buckets properly, and never averages per-pod p95s or error ratios.
- [ ] Alerts include **severity, owner, low-volume/no-data handling, grouping, `runbook_url`, and `dashboard_url`**.
- [ ] Runbooks document triggers, verification, causal branches, safe mitigations, closure criteria, and escalation.
- [ ] Traces and logs correlate cleanly while **excluding JWTs, Cookies, PII, and raw idempotency keys**.
- [ ] Scrape endpoints are secured; telemetry has retention, least privilege, and cost/cardinality budgets.
- [ ] Rule tests, HTTP/DB integration tests, game days, and periodic link/permission checks for on-call roles are in place.

References: **Spring Boot Actuator & Metrics**, https://docs.spring.io/spring-boot/reference/actuator/metrics.html; **Spring Boot Tracing**, https://docs.spring.io/spring-boot/reference/actuator/tracing.html; **Micrometer**, https://docs.micrometer.io/micrometer/reference/; **Prometheus Querying**, https://prometheus.io/docs/prometheus/latest/querying/basics/; **Prometheus Alerting Rules**, https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/; **Prometheus promtool**, https://prometheus.io/docs/prometheus/latest/command-line/promtool/; **Google SRE Workbook – Alerting on SLOs**, https://sre.google/workbook/alerting-on-slos/; **OpenTelemetry Trace Context**, https://www.w3.org/TR/trace-context/; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html.

**Conclusion:** Effective REST API observability links the chain **user impact → SLI/SLO → dashboard → proportionate alert → runbook → verified recovery**. Dashboards matter only when they inform decisions; alerts warrant paging only when responders can take action. Metrics, logs, and traces must faithfully reflect **HTTP semantics, commit state, business impact, and privacy**—and be tested just like the API itself.
