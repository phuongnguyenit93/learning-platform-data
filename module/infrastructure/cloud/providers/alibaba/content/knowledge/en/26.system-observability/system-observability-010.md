# Building SLIs, SLOs, and User-Impact-Based Alerts

> **Chapter:** System Observability  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Context:** Operating applications on Alibaba Cloud across accounts, permissions, VPC, ECS, OSS, databases, containers, serverless, and integrated systems. Examples focus on Java/Spring Boot on Container Service for Kubernetes (ACK) alongside Application Real-Time Monitoring Service (ARMS), Simple Log Service (SLS), Managed Service for Prometheus, and CloudMonitor.

## 1. Why Monitoring Healthy Infrastructure Is Not Enough

A retail system can have three stable Pods, 40% CPU utilization, and health checks returning HTTP 200 while 6% of customers still fail to place orders. If dashboards observe only servers and containers, operations teams can miss incidents directly hurting users.

An **SLI (Service Level Indicator)** measures actual service quality. An **SLO (Service Level Objective)** is the quantitative target for an SLI over an evaluation window. The **error budget** is the allowable failure volume while still meeting the SLO. An **SLA (Service Level Agreement)** is a customer-facing contract that may include commitments or penalties; an SLA is not synonymous with internal SLOs.

Example: a checkout SLI measures the ratio of eligible order-placement attempts that succeed. The SLO might be **99.9% over a rolling 30-day window**. Every time a customer fails to complete checkout due to the system, that bad event consumes error budget.

This lesson helps you:

1. Select critical user journeys and define good vs. bad events.
2. Distinguish request-based, time-based, latency, and background-job deadline SLIs.
3. Calculate SLOs, error budgets, and burn rates with exact denominators.
4. Instrument Java/Spring Boot metrics and collect them on Alibaba Cloud.
5. Use PromQL to build multi-window impact alerts.
6. Investigate alerts across ALB, ACK, ARMS, SLS, RDS, and CloudMonitor.
7. Evaluate alert quality, missing data, low traffic, costs, and rollout risks.

## 2. From User Journeys to Observability Signals

### 2.1. Choose Journeys Instead of Servers

| Journey | User expectation | Good event | Bad event |
|---|---|---|---|
| Sign in | Access valid account | Successful auth, usable session | System error, timeout, login loop |
| Browse products | Receive needed catalog data | Page/API returns accurate content fast enough | 5xx, corrupted data, excessive latency |
| Place order | Order recorded and confirmed | Transaction completes per contract | Timeout, rollback, inventory/RDS error, overload |
| Download invoice from OSS | Retrieve authorized invoice | Valid file downloads cleanly | Access failure, corrupted file, system-broken link |
| Event processing | Background job finishes on time | Durable outcome before deadline | Dead-letter queue, missed deadline, processing failure |

Especially on Alibaba Cloud, healthy ECS/ACK/RDS/OSS metrics are **diagnostic signals**, not proof that user journeys succeeded. Real reliability depends on networking, application code, orchestration, database connections, and business logic combined.

### 2.2. Reference Architecture

~~~mermaid
flowchart LR
  U["Users"] --> ALB["Alibaba Cloud ALB / Ingress"]
  ALB --> API["ACK checkout-api Spring Boot"]
  API --> INV["ACK inventory-api"]
  API --> DB["ApsaraDB RDS"]
  API --> W["Queue / background workers"]
  API --> M["Micrometer metrics"]
  ALB --> L["Access logs / edge metrics"]
  M --> P["Managed Service for Prometheus"]
  L --> SLS["Simple Log Service"]
  API --> ARMS["ARMS tracing"]
  P --> SLO["SLI / SLO / error budget / alerts"]
  SLS --> ON["On-call & runbook"]
  ARMS --> ON
  SLO --> ON
~~~

**Edge measurement point:** ALB/Ingress or synthetic probes catch requests failing before reaching Spring Boot, such as routing or TLS connection errors. **Application measurement point:** `checkout-api` knows whether HTTP 200 actually corresponds to a successful order. To build user-representative SLIs, understand the boundaries of both.

## 3. Writing an SLI Specification Before Creating Dashboards

### 3.1. Request-Based Success Rate SLI

Suppose the product defines an **eligible** operation as a checkout request that passed basic validation and was accepted for processing. A **good** operation is an order durably persisted with a contract-compliant success response. System errors, timeouts, dependency failures, and overload rejections are **bad**. Client validation errors from bad user input may be excluded from the denominator per spec.

\[
\mathrm{SLI_{success}}=\frac{\mathrm{Good\ events}}{\mathrm{Eligible\ events}}
\]

\[
\mathrm{Error\ ratio}=\frac{\mathrm{Bad\ events}}{\mathrm{Eligible\ events}}
=1-\mathrm{SLI_{success}}
\]

For example, over 30 days there are **100,000 eligible attempts**, with 99,870 succeeding and 130 failing: SLI = 99.87%, error ratio = 0.13%. With a 99.9% SLO, the product missed its target.

Specify edge cases explicitly:

- If an order was persisted yet the client timed out, is it good? That depends on the contract: if the user never got confirmation, user experience is still bad even though the DB committed.
- HTTP 400 from invalid input differs from HTTP 429 due to server overload throttling. Never blindly exclude all HTTP 4xx from SLIs.
- If a client retries three times with one idempotency key, a **user-operation** SLI may count once, while an **HTTP-attempt** SLI counts three. Never mix the two counting models.
- HTTP 200 with body **`success=false`** may still be a bad event for a business SLI.
- Health checks, synthetic tests, and unrelated requests must be isolated if excluded by the SLI spec.

### 3.2. Latency SLI

If users expect checkout to succeed within 800 ms:

\[
\mathrm{SLI_{latency}} =
\frac{\mathrm{Eligible\ good\ operations\ completed\ within\ 800ms}}
{\mathrm{All\ eligible\ operations}}
\]

This combines **success and speed**. If you intend to measure latency distribution strictly among successful requests, state explicitly that failed requests are excluded from both numerator and denominator. The two definitions mean different things.

P95 latency is helpful on dashboards, yet **P95 < 800 ms** does not substitute for an explicit **at least 99% of requests ≤ 800 ms** definition. With an 800 ms histogram bucket, the ratio below threshold measures the SLO directly.

Standardize timing boundaries: browser-to-render, ALB-received-to-response, or Spring Boot handler duration. These measurements are not interchangeable.

### 3.3. Deadline SLI for Asynchronous Tasks

An API may return HTTP 202 immediately after enqueuing work while the worker never finishes. For such flows, a better SLI is:

\[
\mathrm{SLI_{deadline}} =
\frac{\mathrm{Jobs\ completed\ successfully\ within\ 2\ minutes}}
{\mathrm{Jobs\ accepted}}
\]

When evaluating a newly accepted job cohort, wait until the deadline passes before labeling jobs bad. Use `jobId`/idempotency keys and durable completion states to prevent double-counting retries. Never treat HTTP 202 as proof that business processing completed.

### 3.4. SLI Specification Template

| Field | Sample spec for checkout |
|---|---|
| Name | `checkout_success_ratio` |
| Impact | Customers submit valid orders and receive accurate confirmation |
| Scope | Web/mobile checkout in selected regions |
| Eligible | Operations passing validation and accepted for processing |
| Good | Completed per contract within processing limits |
| Bad | Server errors, timeouts, dependency failures, overload throttling |
| Exclusions | Client validation errors, health checks, separate synthetic checks |
| Primary source | Business events/metrics + edge log cross-check |
| Key segments | Region, channel, transaction type with bounded cardinality |
| Window | Rolling 30 days |
| Missing data | Flag as incomplete; separate telemetry alert |
| Owner | Checkout team and product owner |

Product, engineering, and operations teams should agree on this definition. If eligibility rules or good/bad logic change mid-window, record the change marker to avoid skewed comparisons.

## 4. Selecting SLOs and Evaluation Windows

SLOs should reflect customer expectations, journey criticality, historical baselines, and the cost of higher reliability. Do not copy "four nines" blindly onto every API. A non-critical endpoint can carry a lower target than payment processing, while a low-traffic service may lack enough samples for short-window SLOs.

| Journey | SLI | Illustrative SLO | Window |
|---|---|---|---|
| Sign in | Valid login success rate | 99.95% | Rolling 30 days |
| Place order | Eligible order success rate | 99.9% | Rolling 30 days |
| Place order | Operations succeeding within 800 ms | 99% | Rolling 30 days |
| Download invoice | Valid file download within latency limit | 99.5% | Rolling 30 days |
| Event processing job | Completion before deadline | 99% | Rolling 7 days |

**All figures above are hypothetical for learning.** An application's SLO cannot be derived directly from cloud provider SLAs for ECS, ACK, RDS, or OSS. A single request traverses multiple dependencies with custom retry, fallback, or quorum behavior.

A **rolling window** (e.g., last 30 days) suits continuous operational monitoring. A **calendar window** (calendar month) helps reporting/contracts yet abruptly resets denominators at period start. A 7-day window reacts faster to recent shifts than 30 days.

### 4.1. Aggregating Across Regions

If region A has 100,000 requests at 99.99% SLI and region B has 1,000 requests at 98% SLI, taking an unweighted average yields 98.995%, which is **wrong** for overall traffic. Always sum events first:

\[
\mathrm{SLI_{global}}=
\frac{\sum_r \mathrm{Good}_r}{\sum_r \mathrm{Eligible}_r}
\]

At the same time, maintain dedicated charts for region B so low-traffic groups are not masked by global totals. Apply the same rule to critical customer tiers, plans, or channels.

## 5. Error Budget: Allowable Failures

### 5.1. Request-Based Error Budget

Given success SLO \(S\) and \(N\) eligible attempts:

\[
\mathrm{AllowedBad} = N(1-S)
\]

For example, a **99.9%** SLO with **2,000,000** operations over 30 days:

\[
2{,}000{,}000 \times 0.001 = 2{,}000
\]

The budget is **2,000 bad events**. If 1,300 bad events have occurred, **65% of the budget** is consumed, leaving 700 events assuming total denominator remains unchanged.

With a rolling 30-day window, both the denominator and bad count shift continuously as old days slide out and new requests arrive. Projected budgets from forecasted traffic are not official numbers; for reporting, use observed eligible attempts.

### 5.2. Time-Based Error Budget

For a time-based uptime SLI over 30 days = 43,200 minutes, a 99.9% SLO permits:

\[
43{,}200 \times 0.001 = 43.2\text{ minutes}
\]

That equals **43.2 non-compliant minutes** under a time-based model. Never convert 2,000 failing requests directly into 43.2 minutes of downtime: under fluctuating traffic, user impact varies dramatically.

### 5.3. Burn Rate

Burn rate measures how fast errors occur compared to the SLO's sustainable error rate:

\[
\mathrm{BurnRate}=
\frac{\mathrm{ObservedErrorRatio}}{1-\mathrm{SLO}}
\]

For a 99.9% SLO, the target error ratio is 0.1%.

| Observed error ratio | Burn rate | Interpretation |
|---:|---:|---|
| 0.05% | 0.5× | Slower than budget |
| 0.10% | 1× | Exactly on budget pace |
| 0.60% | 6× | Fast consumption |
| 1.00% | 10× | Ten times faster than target |
| 1.44% | 14.4× | Heavy impact if traffic is significant |
| 5.00% | 50× | Critical under substantial traffic |

Burn rate enables alerting **before** the full 30-day SLO fails. For request-based SLOs, actual budget consumed in an hour depends on that hour's traffic volume; time-based burn-rate intuition holds roughly only under steady traffic.

## 6. Instrumentation in Java/Spring Boot

### 6.1. Metrics at Two Layers

Built-in HTTP metrics from Spring Boot Actuator measure requests, status codes, and latency. To know whether users actually completed orders successfully, add **business metrics**. Example two counter series:

~~~text
checkout_sli_attempts_total{result="good"}
checkout_sli_attempts_total{result="bad"}
~~~

Never use `userId`, `orderId`, `sessionId`, `traceId`, `correlationId`, raw exceptions, or raw URLs as labels, because label combinations can explode and overload Prometheus memory, query times, and costs.

### 6.2. Dependencies and Configuration

Example with Java 17, Spring Boot 3.x, Maven using Spring Boot dependency management:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
  </dependency>
</dependencies>
~~~

Sample `application.yml`:

~~~yaml
spring:
  application:
    name: checkout-api

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      probes:
        enabled: true
  metrics:
    distribution:
      percentiles-histogram:
        http.server.requests: true
      slo:
        http.server.requests: 300ms,500ms,800ms,1s,3s
~~~

Test in an authorized environment:

~~~bash
curl -s http://localhost:8080/actuator/prometheus
~~~

Allow only internal scrapers/collectors to reach `/actuator/prometheus`; never expose metrics endpoints publicly on the Internet. Actual series names, labels, paths, and buckets depend on versions and configuration; verify output before writing queries.

### 6.3. Business Counter

~~~java
package com.example.checkout;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

@Component
public final class CheckoutSliRecorder {

    private final Counter good;
    private final Counter bad;

    public CheckoutSliRecorder(MeterRegistry registry) {
        this.good = Counter.builder("checkout.sli.attempts")
                .description("Eligible checkout attempts by result")
                .tag("result", "good")
                .register(registry);

        this.bad = Counter.builder("checkout.sli.attempts")
                .description("Eligible checkout attempts by result")
                .tag("result", "bad")
                .register(registry);
    }

    public void recordSuccessfulAttempt() {
        good.increment();
    }

    public void recordFailedAttempt() {
        bad.increment();
    }
}
~~~

The Prometheus exporter typically exposes this Counter as **`checkout_sli_attempts_total`**; verify from the scrape endpoint. Record once per **eligible operation** only once the final outcome is known. Do not increment on client validation errors if excluded by spec. Watch transaction rollbacks, retries, async tasks, and client timeouts: incrementing `good` before DB commit can falsely count failures, while counting only inside the app misses edge drops. For exact reconciliation, persist durable business events and cross-check metrics.

Pseudocode for placement:

~~~text
receive operation from client
validate auth and input
if client validation error: return error; do not increment eligible counter
execute business logic with idempotency key
once final outcome is known:
    success: recordSuccessfulAttempt() once
    system error or timeout: recordFailedAttempt() once
return response per API contract
~~~

This is a logical model, not a complete Java transaction implementation.

### 6.4. Histograms for Latency

If `http_server_requests_seconds_bucket` exists with a **0.8**-second bucket, the ratio of HTTP requests under 800 ms for an illustrative route is:

~~~promql
sum(rate(http_server_requests_seconds_bucket{
  uri="/api/checkout",le="0.8"}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_seconds_count{
    uri="/api/checkout"}[5m])),
  0.000001
)
~~~

This example **does not filter by business outcome**. To measure "succeeded and fast enough," filter or tag outcome in the numerator or use dedicated business histograms/counters so fast failures do not count as good. Adjust if your route template uses a label other than **uri** or if bucket **0.8** is not exported.

## 7. PromQL for SLIs, Budgets, and Burn Rates

Assume the business metric has two fixed `result` values: **good** and **bad**. Before deploying on Managed Service for Prometheus, confirm every Pod is scraped, check collector-added labels, and verify no duplicate sources exist.

### 7.1. 5-Minute Error Ratio

~~~promql
sum(rate(checkout_sli_attempts_total{result="bad"}[5m]))
/
clamp_min(
  sum(rate(checkout_sli_attempts_total[5m])),
  0.000001
)
~~~

This returns a ratio from 0 to 1 when sufficient data exists. `rate()` handles counter resets. **No traffic or missing data** must be treated as a separate state; `clamp_min` prevents division by zero without making 0 requests mean success.

### 7.2. Rolling 30-Day SLI

~~~promql
1 -
(
  sum(increase(checkout_sli_attempts_total{result="bad"}[30d]))
  /
  clamp_min(
    sum(increase(checkout_sli_attempts_total[30d])),
    1
  )
)
~~~

This query requires at least 30 days of metric retention. Counters are not transaction ledgers: `increase()` extrapolates from samples, so sparse traffic, scrape gaps, or series breaks reduce exact event precision. For financial or audit reporting, reconcile against durable business events/DB records.

### 7.3. Remaining Error Budget

For a 99.9% SLO:

~~~promql
(
  sum(increase(checkout_sli_attempts_total[30d])) * 0.001
)
-
sum(increase(checkout_sli_attempts_total{result="bad"}[30d]))
~~~

A negative value means the observed budget is exhausted. Display total eligible count, bad count, completeness, and traffic alongside it to prevent misinterpretation.

### 7.4. 1-Hour Burn Rate

~~~promql
(
  sum(rate(checkout_sli_attempts_total{result="bad"}[1h]))
  /
  clamp_min(
    sum(rate(checkout_sli_attempts_total[1h])),
    0.000001
  )
) / 0.001
~~~

**0.001** is the allowable error ratio for a 99.9% SLO. If the SLO changes, update this burn-rate denominator accordingly.

## 8. Designing User-Meaningful Alerts

### 8.1. Why Single Static Thresholds Fail Easily

- High CPU may simply mean resources are well utilized while SLIs remain healthy.
- 1 failed request out of 10 yields a 10% error rate, yet the sample is too tiny to page on ratio alone.
- A 0.8% error rate sustained for hours can drain significant budget while staying beneath a naive `error rate > 1%` rule.
- An error at ALB may never reach Spring Boot HTTP counters.
- A service receiving zero traffic can render blank charts; never treat that as 100% success.

SLO alerts should combine **burn rate, dual windows, traffic volume, journey criticality, and no-data policies**. Infrastructure alerts support diagnostics and risk mitigation, while primary paging should reflect user impact.

### 8.2. Multi-Window, Multi-Burn-Rate Alerts

The **long window** dampens brief spikes. The **short window** confirms the outage is still active. Reference policy for a 99.9% / 30-day SLO:

| Level | Long window | Short window | Burn rate in both | Response |
|---|---:|---:|---:|---|
| Fast page | 1 hour | 5 minutes | 14.4× | Page on-call when impact is sufficient |
| Slow page | 6 hours | 30 minutes | 6× | Investigate sustained degradation |
| Ticket | 1 day | 2 hours | 3× | Prioritize during business hours |

Corresponding error thresholds:

~~~text
SLO 99.9% → error budget ratio = 1 - 0.999 = 0.001
14.4 × 0.001 = 0.0144 = 1.44% error
 6.0 × 0.001 = 0.0060 = 0.60% error
 3.0 × 0.001 = 0.0030 = 0.30% error
~~~

In time-based models or under steady request rates, burning 14.4× for 1 hour consumes roughly **2% of a 30-day budget**; burning 6× for 6 hours consumes roughly **5% of the budget**. For request-based SLOs with variable load, absolute bad-event volume determines exact budget spent.

For a 99.95% SLO, the error budget ratio is 0.0005, so 14.4× corresponds to a 0.72% error threshold. Never reuse 1.44% from a different SLO.

### 8.3. Minimum Traffic and Low-Traffic SLOs

Requiring a minimum eligible count prevents paging on a single rare failure, yet can hide severe faults on low-traffic APIs. For low-traffic services, consider:

- Controlled synthetic user journeys that never create real orders or transactions.
- Absolute bad-event counts and error types.
- Longer observation windows and cohort-based evaluation.
- Alerts on **unexpected zero traffic** during active hours.
- Independent no-data/scrape alerts decoupled from error ratios.

No single minimum traffic threshold fits every service. Tune using historical incidents and live traffic before rollout.

## 9. Example `PrometheusRule` on ACK

The manifest below works only when ACK has **Prometheus Operator/PrometheusRule CRD** installed and configured to evaluate rules. If you use **Alibaba Cloud Managed Service for Prometheus** UI rules/alerts, apply the same PromQL logic inside that service's rule configuration; do not assume every cluster reads this CRD automatically.

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-slo
  namespace: monitoring
spec:
  groups:
    - name: checkout-slo-recording
      rules:
        - record: checkout:sli_error_ratio:5m
          expr: |
            sum(rate(checkout_sli_attempts_total{result="bad"}[5m]))
            /
            clamp_min(sum(rate(checkout_sli_attempts_total[5m])), 0.000001)
        - record: checkout:sli_error_ratio:1h
          expr: |
            sum(rate(checkout_sli_attempts_total{result="bad"}[1h]))
            /
            clamp_min(sum(rate(checkout_sli_attempts_total[1h])), 0.000001)
        - record: checkout:sli_error_ratio:30m
          expr: |
            sum(rate(checkout_sli_attempts_total{result="bad"}[30m]))
            /
            clamp_min(sum(rate(checkout_sli_attempts_total[30m])), 0.000001)
        - record: checkout:sli_error_ratio:6h
          expr: |
            sum(rate(checkout_sli_attempts_total{result="bad"}[6h]))
            /
            clamp_min(sum(rate(checkout_sli_attempts_total[6h])), 0.000001)

    - name: checkout-slo-alerts
      rules:
        - alert: CheckoutSloFastBurn
          expr: |
            (checkout:sli_error_ratio:1h > 0.0144)
            and
            (checkout:sli_error_ratio:5m > 0.0144)
            and
            (sum(increase(checkout_sli_attempts_total[1h])) > 100)
          for: 2m
          labels:
            severity: critical
            service: checkout-api
          annotations:
            summary: "Checkout is burning error budget rapidly"
            description: "Burn rate >14.4x over 1h and 5m; verify user impact."
            runbook_url: "https://runbooks.example.com/checkout-slo"

        - alert: CheckoutSloSlowBurn
          expr: |
            (checkout:sli_error_ratio:6h > 0.006)
            and
            (checkout:sli_error_ratio:30m > 0.006)
            and
            (sum(increase(checkout_sli_attempts_total[6h])) > 300)
          for: 5m
          labels:
            severity: warning
            service: checkout-api
          annotations:
            summary: "Checkout sustained quality degradation"
            description: "Burn rate >6x over 6h and 30m."
            runbook_url: "https://runbooks.example.com/checkout-slo"
~~~

**Limitations of the sample manifest:**

1. Runbook URLs are placeholders and must be replaced with real internal pages.
2. Ensure recording rules evaluate before alert rules and have sufficient historical samples.
3. The sample aggregates across the whole service; if multiple regions or tiers exist, retain corresponding labels in recording rules and alerts to avoid masking localized failures.
4. The `100`/`300` attempt floors illustrate minimum traffic guards and must be tuned so meaningful low-volume outages are not missed.
5. Prometheus alerts must route through Alertmanager or platform notification mechanisms; **`firing` state alone does not guarantee responders received a notification**.
6. Create separate alerts for scrape failures, lost collectors, zero traffic, and ingestion lag. When metrics stop arriving, SLO expressions may **return empty results** instead of firing.
7. If running HA Prometheus replicas or multiple scrape pipelines, confirm metrics are not double-counted.

### 9.1. Alert Test Matrix

| Scenario | Expectation |
|---|---|
| 30-second error spike that recovers | Does not page based solely on a brief spike |
| Sustained 2% error ratio at high traffic | Fast-burn fires |
| 0.8% error ratio lasting several hours | Slow-burn fires |
| 1 failure in 10 requests | Does not page per low-traffic policy; still investigated if severe |
| App not scraped | No-data/telemetry alert fires; never treated as 0% errors |
| Traffic drops unexpectedly to 0 | Traffic or synthetic-journey alert fires |
| System recovers | Alert resolves once short/long windows return to normal |

Never induce real outages in customer environments. Test via staging, controlled simulation data, or Prometheus rule unit-testing tools.

## 10. User-Centric and Error-Budget Dashboards

An SLO dashboard should answer in minutes: **what is broken, how many users are affected, how long has it lasted, and is it still broken?**

| Panel | Data | Meaning |
|---|---|---|
| 30d SLI | Success % + target | Meeting or missing SLO |
| Error budget | Allowed, consumed, remaining | Room for change/risk |
| Error ratio | 5m, 1h, 6h | Short- and long-term state |
| Burn rate | 5m, 1h, 30m, 6h | Response urgency |
| Traffic | Eligible attempts/s, total events | Impact scale and traffic drops |
| Bad count | Failed requests by type | Absolute user impact |
| Latency | P95/P99 and % under threshold | Slow experience |
| Region/channel | Breakdown by key segments | Uncover masked cohorts |
| Data freshness | Scrape status, ingestion lag, gaps | Measurement trustworthiness |
| Change markers | Rollouts/configs/failovers | Correlate change events |

Never display "100% healthy" without a denominator. Separate three states clearly: **Healthy**, **No Traffic**, and **No Data**.

**Periodic SLO reports** should document definitions, total eligible, good/bad counts, measured SLI, remaining error budget, incident timeline, affected segments, missing-data intervals, and preventive actions with owners.

## 11. Using Alibaba Cloud Services for Investigation

| Component | Primary signals | Role |
|---|---|---|
| Managed Service for Prometheus | Metrics, PromQL, rules | Compute SLIs, budgets, burn rates, alerts |
| ARMS Application Monitoring | Service latency, errors, distributed traces | Pinpoint slow/failing spans |
| Simple Log Service (SLS) | Application logs, ALB/Ingress logs per config | Locate error codes and specific requests |
| CloudMonitor | ECS, RDS, network, and cloud resource metrics | Diagnose infrastructure/dependencies |
| ACK/Kubernetes | Pod events, restarts, readiness, throttling | Investigate rollouts and container faults |
| ALB/Ingress | Status, routing, target health, edge latency | Detect failures upstream of the app |

Specific features depend on permissions, region, agent/collector version, and service setup. Never assume every metric, log, or trace is available without enabling collection.

Example when **CheckoutSloFastBurn** fires:

1. **Verify the SLI:** inspect bad/eligible counts, traffic, and affected regions/channels. Rule out telemetry bugs.
2. **Cross-check the edge:** compare ALB error rates against the business SLI; if ALB shows 5xx while the app sees zero requests, inspect networking/Ingress/target health.
3. **Inspect deploy timing:** check ACK revisions, config changes, and feature flags.
4. **Open ARMS traces:** identify slow spans across `checkout-api`, `inventory-api`, and RDS.
5. **Search SLS logs:** query by `correlationId`/`traceId`/`errorCode` instead of dumping entire order payloads.
6. **Check CloudMonitor/ACK:** look for CPU throttling, `OOMKilled`, connection pool saturation, or dependency failures.
7. **Mitigate impact:** roll back, fail over, throttle, disable new flags, or trigger fallbacks per runbook.
8. **Verify recovery:** monitor 5m/1h error ratios, traffic, latency, and bad counts; record consumed error budget.

~~~mermaid
flowchart TD
  A["SLO burn-rate alert"] --> B{"Sufficient data and traffic?"}
  B -- "No" --> N["Investigate lost telemetry or traffic drop"]
  B -- "Yes" --> C["Confirm bad events and impact"]
  C --> D{"Edge or application?"}
  D -- "Edge" --> E["ALB/Ingress/network/target health"]
  D -- "Application" --> F["ARMS traces + SLS logs + RDS/ACK metrics"]
  E --> G["Remediate based on evidence"]
  F --> G
  G --> H["Re-measure SLI and burn rate"]
  H --> I["Document incident, budget, lessons"]
~~~

## 12. Common Measurement Biases and Pitfalls

### 12.1. Retried Requests

A single user action can produce multiple HTTP attempts. Counting per HTTP request when the SLO specifies one user operation skews error rates. Use idempotency keys, final-outcome resolution, and explicit measurement boundaries.

### 12.2. HTTP 200 with Business Failure

Example HTTP 200 response containing:

~~~json
{
  "success": false,
  "errorCode": "INVENTORY_UNAVAILABLE",
  "message": "Unable to complete order"
}
~~~

The business SLI must count this as bad because the user could not complete the order. Looking only at HTTP 2xx misleads. Also consider revising the API contract so status codes reflect outcomes where appropriate.

### 12.3. Low Traffic

If an API handles only a handful of requests daily, a 99.9%/30d SLO exhibits huge statistical variance. Supplement with synthetic checks, absolute error counts, processing deadlines, or longer windows. Avoid excessive decimal places that imply false precision.

### 12.4. Edge Failures While App Metrics Stay Silent

ALB/DNS/TLS/Ingress can drop requests before they reach `checkout-api`, leaving app counters untouched. Cross-check edge telemetry or client-side probes, and align SLO definitions with the intended boundary.

### 12.5. Background Jobs Reporting 202 Too Early

A job-submission API cannot treat HTTP 202 as final success if users rely on eventual completion. Measure job cohorts completing before deadlines, paired with stuck/expired-job detection.

### 12.6. Missing Data and Counter Resets

If Prometheus stops scraping or retention falls short, queries return incomplete or empty results. `rate`/`increase` survive counter resets yet cannot reconstruct lost telemetry intervals. Add dedicated alerts, completeness reporting, and business-event reconciliation.

### 12.7. Small Regions Masked

An aggregate SLO can look green while a low-traffic region suffers a severe outage. Track key segments separately; when aggregating globally, sum events first before dividing rather than taking unweighted averages of ratios.

### 12.8. Shared Dependency Outages

RDS, OSS, or queues can impact many APIs simultaneously. Group/deduplicate notifications to prevent alert storms while keeping affected user journeys visible. Never suppress all product-layer signals simply because an infrastructure alert is firing.

## 13. Runbooks and Response Policies

Every good alert points to clear action. A runbook should contain:

1. SLO name, user meaning, and eligible/good/bad definitions.
2. Dashboard links, burn-rate formulas, traffic queries, and error queries.
3. Critical regions/tiers/channels to inspect.
4. Instructions for finding edge logs, ARMS traces, SLS logs, and ACK/RDS metrics.
5. Pre-approved rollback/failover/load-shedding permissions and steps.
6. Recovery confirmation criteria, incident updates, and post-incident budget accounting.
7. Owner, backup, notification channels, and rule review cadence.

An exhausted error budget is not an automatic ban on every release. When budget runs low or burn rate spikes, teams can tighten testing, pause risky rollouts, prioritize reliability fixes, and defer non-urgent features. Align this policy with product value, risk tolerance, and contractual commitments.

**Data governance:** diagnostic logs/traces may touch customer info. Never embed API Keys, tokens, card numbers, emails, or request bodies in alerts. Never put `userId`/`orderId` into metric labels. Apply appropriate RAM permissions, retention, and regions on Alibaba Cloud.

## 14. Hands-On Lab: Checkout SLO on ACK

**Assumptions:** Spring Boot `checkout-api` running on ACK with a mock `inventory-api`. Environment has permissions for Managed Service for Prometheus or compatible Prometheus; ARMS/SLS/CloudMonitor may be used for analysis. No real customer transactions required.

**Step 1 — Specify:** write eligible/good/bad tables for checkout success and checkout latency. Define handling for validation errors, HTTP 429, client retries, and HTTP 200 carrying business errors.

**Step 2 — Instrument:** add Micrometer Actuator and `CheckoutSliRecorder`. Test three paths in staging: success, dependency failure (bad), and invalid input. Confirm counters increment only for eligible operations.

**Step 3 — Audit table:** run 100 eligible attempts consisting of 96 good and 4 bad, plus 20 rejected invalid requests. Expect a 4/100 = **4%** error ratio, not 4/120.

**Step 4 — Budget:** assume a 99.9%/30d SLO and 500,000 eligible operations. Allowed bad = 500; if 375 bad events already occurred, 75% of budget is spent, leaving 125 assuming an unchanged denominator.

**Step 5 — Burn rate:** if the 5-minute observed error ratio is 0.8%, burn = 0.8% / 0.1% = **8×**. Explain why an 8× burn for a few minutes does not automatically breach the 30-day SLO.

**Step 6 — Rules:** configure 5m/1h/30m/6h recording rules and fast/slow burn alerts. Test against brief spikes, sustained errors, zero traffic, and missing data.

**Step 7 — Alibaba Cloud:** route requests through ALB/Ingress; use ARMS traces and SLS logs to isolate an inventory timeout alongside ACK events and CloudMonitor. Verify complete data capture and secret filtering.

**Step 8 — Acceptance:** build an SLI, budget, burn-rate, and traffic dashboard; write a one-page runbook; verify alerts reach the right person; document missing-data intervals and response times; version-control rule updates.

Acceptance criteria:

- Distinguishes **user operations** from HTTP requests and business outcomes from HTTP status codes.
- Computes SLIs, budgets, and burn rates accurately without mixing time-based and request-based models.
- PromQL queries execute against real metrics with low-cardinality labels.
- Alerts use dual windows, justified minimum traffic guards, and standalone no-data rules.
- Traces a failing request from SLI breach back to root cause.
- Dashboard highlights user impact rather than infrastructure metrics alone.

## 15. Self-Check Questions

1. Why do `Pod Ready` or low CPU fail to prove customers can place orders?
2. If 1,000,000 eligible operations have a 99.95% SLO, what is the error budget in bad events?
3. With a 99.9% SLO, what burn rate does a 0.6% error ratio represent?
4. Why does taking an unweighted average across two regions with different traffic produce the wrong global SLI?
5. When HTTP 200 returns a body indicating failure, how should the business SLI classify it?
6. When a client retries three times for one order, how must eligible events be defined to avoid triple-counting?
7. Why does a fast-burn alert need both a long window and a short window?
8. What happens to the app SLI if ALB drops all requests before they ever reach Spring Boot?
9. How should a low-traffic service adapt its alerting strategy?
10. When metrics stop scraping, why must that never be interpreted as 0 errors?
11. Why can you not convert 2,000 failing requests directly into exactly 43.2 minutes of downtime?
12. When the error budget hits 0, what additional factors should guide rollout and bug-prioritization decisions?

## References

- [Google SRE Workbook — Implementing SLOs](https://sre.google/workbook/implementing-slos/): defining SLIs, SLOs, and error budgets.
- [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): burn rates and multi-window alerting.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `clamp_min`.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alerting rule syntax.
- [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer and Prometheus.
- [Alibaba Cloud Managed Service for Prometheus](https://www.alibabacloud.com/help/en/prometheus/): collecting and alerting on metrics.
- [Alibaba Cloud ARMS](https://www.alibabacloud.com/help/en/arms/): applications, tracing, and observability.
- [Alibaba Cloud Simple Log Service](https://www.alibabacloud.com/help/en/sls/): logs and incident investigation.
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cms/): Alibaba Cloud resource monitoring.
- [Kubernetes — Resource Metrics Pipeline](https://kubernetes.io/docs/tasks/debug/debug-cluster/resource-metrics-pipeline/): infrastructure monitoring and resource metric limits.
