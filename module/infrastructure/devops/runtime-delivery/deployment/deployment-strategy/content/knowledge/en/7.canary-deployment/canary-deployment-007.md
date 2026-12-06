# Comparing Errors, Latency, Load, and Business Indicators Between Two Versions

## 1. Goal of comparing Stable and Canary

In a **Canary** deployment, the primary serving version is called **Stable**; the new version receiving a slice of traffic is called **Canary**. The operations team shifts a small percentage of requests to Canary, measures service quality and business impact, and then decides whether to hold, ramp up traffic, halt the release, or revert to Stable.

The goal of comparison is to answer a specific question: **for equivalent request classes and load conditions, does the new version serve at least as safely and effectively as the currently running version?**

You cannot conclude Canary is healthy merely because Pods are Ready or the system-wide error rate did not rise. If Canary receives 5% of traffic, its errors can be masked inside aggregate numbers. Conversely, a system-wide error spike might stem from a shared database or dependency rather than Canary code. Metrics must be segmented by version and placed in the same context of time, request type, deployment region, and load.

Signal groups to compare:

| Group | Core question | Example indicators |
| --- | --- | --- |
| **Errors** | Does Canary fail more often than Stable? | HTTP 5xx, timeouts, exceptions, retries, dependency errors |
| **Latency** | Does Canary process requests slower? | p50, p90, p95, p99 latency |
| **Load** | Do both versions receive comparable request types and volume? | RPS, concurrency, payload size, queue lag, requests per route |
| **Resources** | Does Canary consume more resources for the same load? | CPU, memory, throttling, restarts, connection pools |
| **Business** | Do users complete workflows accurately and safely? | Checkout rate, order creation, payments, duplicate transactions, refunds |

A reliable release decision combines all five groups. Technical metrics catch early degradation; business indicators confirm the system still produces correct outcomes for users.

## 2. Designing a fair comparison

### 2.1. Tagging version identity in telemetry

Every request, metric, log, and trace must identify which version handled it. Include attributes such as:

- service and environment.
- release ID, image digest, or build ID.
- track: stable or canary.
- route/API, region/zone, and client type if needed for analysis.
- status class, business outcome, and critical dependencies.

In Kubernetes, attach `track` and `app-version` labels to Pods, and add `release-id` and `config-revision` annotations to the Pod template. Applications or telemetry collectors must propagate those attributes into metrics/logs/traces. Never use ultra-high-resolution tags like user ID, order ID, or request ID as Prometheus metric labels, as they cause high cardinality; detailed identifiers belong in access-controlled logs/traces.

Example labels for two Deployments:

~~~yaml
metadata:
  labels:
    app: orders
    track: canary
    app-version: v2.4.0
  annotations:
    release-id: orders-2.4.0-build-1842
    config-revision: orders-prod-r17
~~~

Stable must carry corresponding labels. Confirm metrics actually include these labels by querying a few series before opening traffic. If labels are set on Pods but the collector does not transfer them into metrics, dashboards still cannot separate the two groups.

### 2.2. Comparing within the same time window

Do not compare Canary during peak hours against Stable during an off-peak window. Both groups should be observed in closely matched conditions:

- Same time window or load cycle.
- Same region/zone and request types when possible.
- Same set of dependencies and related configurations.
- Identical metric definitions, units, filters, and sampling intervals.
- Duration long enough to span critical business cycles.

For example, comparing Canary checkouts in the first 10 minutes with Stable checkouts in the preceding 10 minutes can skew results if traffic fluctuates by hour. Observing both groups concurrently, then stratifying by route, region, client type, or load level, is far better.

### 2.3. Checking whether Canary receives a representative request sample

5% traffic does not mean Canary gets exactly 5% of every request type. Routers may distribute by connection, cookie, session, user, header, or hash key. With long-lived sessions, a subset of users may stay on Canary for an entire journey.

Verify:

- Actual traffic shares by request and by user/session.
- Distribution across routes, methods, payload sizes, regions, client versions, and transaction types.
- Mix of read/write requests, light/heavy requests, and requests hitting external dependencies.
- Rate of retried or cached requests.
- Whether Canary accidentally receives only internal requests or synthetic tests.

If Canary receives only simple requests while Stable handles most complex transactions, raw latency and error rates cannot be compared directly. Stratify or adjust routing to achieve a representative sample.

### 2.4. Using identical definitions and denominators

Every metric needs an unambiguous definition. For example, error rate might mean 5xx responses divided by total processed requests, or failed requests divided by valid requests. The two formulas can produce different numbers.

Before comparing, lock down:

- Which requests enter the denominator: are health checks, bots, internal retries, and synthetic tests counted?
- Which errors count: user 4xx, server 5xx, timeouts, cancellations, business failures?
- Where latency starts/ends: gateway, server handler, or end-to-end journey?
- Whether the unit is request, transaction, user, or session.
- Whether metrics aggregate via average, percentile, rate, or sum.

Never alter metric definitions between Stable and Canary. When instrumentation changes, document the change and verify data before using it as an automated gate.

## 3. Comparing error rates

### 3.1. Errors to monitor

Categorizing errors helps pinpoint whether Canary has a code, configuration, or dependency issue:

| Error type | What to monitor | Interpretation |
| --- | --- | --- |
| HTTP 5xx | 500, 502, 503, 504 by route | Server, gateway, or backend failures |
| Timeouts | Request timeouts, deadline exceeded | Possible slow processing, dependency issues, or pool exhaustion |
| Exceptions | Exceptions by type and stack group | Surfaces bugs in new code paths |
| Retries | Retry count, retry success/failure | Rising retries can mask root errors and add load |
| Dependencies | DB, cache, queue, payment, external APIs | Distinguishes app bugs from shared incidents |
| Pod/process | Restarts, OOMKilled, crashes, probe failures | Catches startup failures or resource exhaustion |
| Business errors | Failed order creation, unexpected payment declines | May not appear as HTTP 5xx |

4xx responses must be analyzed separately. A spike in 4xx can reflect invalid client requests, validation changes, or incompatible clients. Do not lump all 4xx into server errors, yet do not ignore them if v2 broke a contract and started rejecting valid clients.

### 3.2. Calculating error rate and differences

For a given version:

\[
ErrorRate = \frac{FailedRequests}{TotalEligibleRequests} \times 100\%
\]

Compare the two versions via absolute difference:

\[
\Delta_{pp} = ErrorRate_{canary} - ErrorRate_{stable}
\]

and relative change:

\[
RelativeChange = \frac{ErrorRate_{canary} - ErrorRate_{stable}}{ErrorRate_{stable}}
\]

Percentage-point differences clarify real-world magnitude. For instance, Stable at 0.4% and Canary at 0.8% is a 0.4 percentage-point difference, yet the error rate doubled. Examine both measures, since relative change can look huge when baseline is near 0.

If Stable has 0 errors in a small sample, do not divide by 0 to conclude Canary is infinitely worse. Inspect request counts, absolute error counts, confidence intervals, and SLO thresholds.

### 3.3. Distinguishing Canary bugs from shared failures

When error rates climb, check:

1. Are errors concentrated under `track=canary`?
2. Did errors begin precisely when Canary traffic opened?
3. Are only specific routes or request classes affected?
4. Did Stable's error rate rise at the same time?
5. Are databases, queues, DNS, gateways, or external services experiencing issues?
6. Is Canary generating extra load that overwhelms a shared dependency?

If both Stable and Canary experience rising errors simultaneously, the root cause may lie in a shared dependency or infrastructure layer. However, Canary might still be the trigger overloading that dependency. Cross-check connections, queries, retries, and request rates by track before concluding.

### 3.4. Illustrative PromQL for error rate

Assuming the application exports `http_requests_total` with `service`, `track`, and `status` labels:

~~~promql
sum by (track) (
  rate(http_requests_total{service="orders", status=~"5.."}[5m])
)
/
sum by (track) (
  rate(http_requests_total{service="orders"}[5m])
)
~~~

This query returns the 5xx response ratio by track over a 5-minute window. Adjust filters to match real metrics; exclude health checks or internal traffic if your SLO definition omits them. If the denominator is 0, the result is undefined—flag insufficient traffic rather than reporting 0% errors.

## 4. Comparing latency

### 4.1. Do not look solely at average latency

Average latency can mask a subset of very slow requests. For example, most requests finish in 50 ms while a few take 5 seconds; the average may still look acceptable while users suffer timeouts.

Monitor:

- **p50:** experience of the median request.
- **p90:** 90% of requests finish faster than this.
- **p95:** standard indicator for tail latency.
- **p99:** reflects the slowest tier and catches tail-latency spikes.
- **Max:** helpful for incident debugging, though sensitive to single outliers.

Compare identical percentiles, units, and histogram buckets between Stable and Canary. Never compare Canary's p95 against Stable's average.

### 4.2. Using histograms to compute percentiles

With Prometheus histograms, query p95 by track:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, track) (
    rate(http_request_duration_seconds_bucket{service="orders"}[5m])
  )
)
~~~

Similarly, replace 0.95 with 0.99 for p99. Histograms need granular buckets around critical latency bands. If buckets are too wide, estimated percentiles lose accuracy. Verify units: duration metrics may be in seconds, milliseconds, or another unit depending on instrumentation.

Never average per-Pod p95 values to derive a group-wide p95. Aggregate histogram buckets first, then compute quantiles as shown above. Quantiles are non-linear statistics; subgroup percentiles cannot be arbitrarily summed or averaged.

### 4.3. Breaking down latency by segment

End-to-end latency increases can originate in many places:

- Gateway/load balancer queuing and TLS handshakes.
- Processing time inside application handlers.
- Database queries, locks, and connection pools.
- Cache misses or cold caches right after Green/Canary startup.
- External API calls, DNS, retries, and circuit breakers.
- Queues or asynchronous processing tasks.

Traces help isolate which segment slowed down. Looking only at total latency may push teams to roll back the app when the real culprit is a cold cache or an overloaded dependency.

### 4.4. Evaluating latency by request class

Split p95/p99 by route, method, or transaction type. A catalog read endpoint may be fast, whereas checkout makes multiple database and payment calls. Pooling two request types whose distribution differs between Stable and Canary leads to false conclusions.

Also check timeout budgets and end-to-end deadlines. Even if Canary runs faster internally, slower dependency calls can still push overall requests past deadlines.

## 5. Comparing load and load capacity

### 5.1. Request rate and traffic distribution

Measure requests per second (RPS) by track:

~~~promql
sum by (track) (
  rate(http_requests_total{service="orders"}[5m])
)
~~~

Compare actual traffic ratios against configured weights. If Canary is set to 5% yet receives 12%, check distribution algorithms, sticky sessions, retries, route rules, and denominator definitions.

RPS alone does not capture load difficulty. Two groups both handling 100 requests/second do not carry equal load if one processes larger payloads, heavier queries, or more write operations.

### 5.2. Concurrency, queues, and connections

Monitor:

- Concurrent in-flight requests and server queue wait times.
- Worker concurrency and active thread/goroutine counts.
- Queue lag, pending message counts, consumption rates, and dead-letters.
- Active database connections, pool wait times, transactions, and locks.
- Cache operation rates, hit/miss ratios, evictions, and connections.
- External API rate limits, retries, and response times.

If Canary shows low RPS yet high concurrency or queue lag, requests may be stalling longer. If both tracks slow down simultaneously, inspect shared dependencies and combined load from both groups.

### 5.3. Resources per unit of work

Compare CPU, memory, throttling, and restarts, normalized per request or successful transaction. For example:

\[
CPUPerRequest = \frac{CPUSeconds}{SuccessfulRequests}
\]

Higher CPU usage does not automatically mean a version is worse if it completes more work. Conversely, low CPU might result from blocked requests or early failures. Always read resource metrics alongside throughput, latency, and business outcomes.

The illustrative PromQL queries below assume telemetry attaches `track` to container metrics:

~~~promql
sum by (track) (
  rate(container_cpu_usage_seconds_total{namespace="prod", container="orders"}[5m])
)
~~~

~~~promql
sum by (track) (
  container_memory_working_set_bytes{namespace="prod", container="orders"}
)
~~~

If container metrics lack a `track` label, add relabeling or join with Pod metadata as appropriate for your monitoring stack. Do not assume every Prometheus setup exposes identical labels.

## 6. Comparing business indicators

### 6.1. Why do business metrics matter?

A version can return HTTP 200 and still fail business logic. Examples:

- Checkout returns success without creating an order.
- Orders get duplicated due to retries or double processing.
- Payments fail more often due to wrong request signatures.
- Users cannot apply promo codes or never receive confirmations.
- Revenue is recorded inaccurately or unintended refunds are triggered.

Therefore, Canary must be compared across key steps of the user journey, not HTTP status codes alone.

### 6.2. Choosing appropriate KPIs and denominators

| Journey | Indicators to compare | Suggested denominator |
| --- | --- | --- |
| Login | Login success rate, token issuance failures | Valid login attempts |
| Search | Search success, anomalous empty results, latency | Valid search queries |
| Checkout | Checkout completion rate, validation failures | Initiated checkout sessions |
| Order creation | Order creation success, duplicate orders | Valid order requests or idempotency keys |
| Payment | Authorization/capture success, timeouts, duplicate charges | Valid payment attempts |
| Fulfillment | Shipment creation rate, accurate status updates | Eligible orders for shipment |
| Support | Post-release refunds, cancellations, support tickets | Corresponding transactions/orders |

Metrics must share consistent definitions across both versions. For example, checkout completion might be measured per user session, checkout attempt, or order; never mix denominators.

### 6.3. Measuring conversion by cohort

When Canary is split by user/session, keep the same user in the same cohort throughout the entire journey. If the first request hits Stable and the subsequent payment step hits Canary, attributing the final outcome to one version becomes inaccurate.

One approach binds the cohort or release assignment to the session, then records the journey's final outcome. Protect personal data and avoid putting user identifiers into high-cardinality metric labels; use access-controlled analytics systems or log/warehouse pipelines for cohort analysis.

### 6.4. Monitoring business errors and side effects

Set guardrails for:

- Duplicate transactions or miscalculated monetary amounts.
- Orders missing records or stuck in invalid states.
- Payment failure and timeout rates.
- Unusual spikes in refunds/cancellations.
- Duplicate event emissions or messages landing in dead-letter queues.
- Mismatches across orders, payments, and ledgers.

A single severe failure such as a double charge or data loss can justify stopping Canary even when sample size is still small. Do not wait for statistical significance when unacceptable risk is already proven.

### 6.5. Business metric example

Suppose the app emits `orders_created_total` and `checkout_attempts_total` counters tagged with `track`. Order creation ratio per checkout attempt can be queried as:

~~~promql
sum by (track) (
  rate(orders_created_total{service="orders"}[15m])
)
/
sum by (track) (
  rate(checkout_attempts_total{service="orders"}[15m])
)
~~~

Illustrative metrics must be designed carefully: `orders_created_total` might increment upon creation while `checkout_attempts_total` might count retried attempts. If both counters do not share the same unit definition, this ratio is not an accurate conversion rate. For multi-step journeys, event analysis by session/transaction in an analytics platform is often more suitable than dividing raw counters.

## 7. Statistics, sample size, and avoiding false conclusions

### 7.1. Small Canaries can have too few samples

If a service handles only 20 requests per minute, 5% traffic equals roughly one request per minute. Observing for 5 minutes yields far too few samples to reliably assess error rates or p99. Do not increase traffic merely because no errors have surfaced.

Before rollout, estimate:

- Total RPS and Canary requests received per window.
- Completed business transactions, not just HTTP requests.
- Frequency of rare events such as payments, refunds, or shipments.
- Time needed for a user/session to complete a journey.
- Peak/off-peak cycles and periodic tasks.

For rare events, higher traffic, longer observation windows, or separate controlled tests may be needed. Never push production traffic past safety bounds solely to gather samples.

### 7.2. Confidence intervals and meaningful deltas

Error rate is a proportion over a sample count. At low sample counts, uncertainty is wide. For example, 1 error in 20 requests is 5%, whereas 1 error in 20,000 requests is 0.005%. Looking at absolute error counts or rates without sample size easily misleads.

For proportion metrics, use binomial confidence intervals or small-sample methods. For latency, inspect histogram distributions, bootstrapping, or percentile comparisons on adequately sized samples. Predefine practically significant degradation rather than shifting thresholds after seeing results.

Not every release requires complex statistical hypothesis testing. However, the operations team must know whether current data is sufficient to support a decision.

### 7.3. Avoiding analytical traps

- **Simpson's paradox:** differing request shares across routes/regions can reverse conclusions when aggregated. Stratify whenever load distribution is unbalanced.
- **Survivorship bias:** looking only at completed requests misses timeouts or drops before metrics are recorded. Count both accepted requests and gateway-level failures.
- **Retry masking:** successful retries can hide initial failures. Track both retry rate and final success rate.
- **Cache bias:** a newly started Canary has a cold cache while Stable is warm; distinguish warm-up effects from lasting regressions.
- **Time-of-day bias:** comparing two windows with different traffic profiles skews outcomes.
- **Multiple comparisons:** inspecting dozens of metrics and cherry-picking favorable ones leads to false conclusions. Lock in core guardrails upfront.
- **Low denominator:** one failed transaction out of a few produces a huge percentage yet lacks statistical power; still evaluate its severity.

## 8. Stable vs. Canary comparison dashboard

A useful dashboard places both groups side by side over the same time window. Suggested layout:

| Panel | Display | Purpose |
| --- | --- | --- |
| Traffic share | RPS and request percentage by track | Confirm actual route weights |
| Error rate | 5xx/timeouts/retries by track, with request counts | Catch new bugs and show sample size |
| Latency | p50/p95/p99 by track and route | Catch tail-latency regressions |
| Saturation | CPU, memory, throttling, restarts, connections | Detect resource exhaustion |
| Dependencies | DB latency, pool wait, queue lag, external APIs | Isolate shared vs. version-specific issues |
| Business funnel | Checkout, order, payment success by cohort | Validate user journeys |
| Data integrity | Duplicates, invalid states, reconciliation mismatches | Catch severe business logic bugs |
| Release context | Release ID, digest, config revision, weight-change timestamps | Correlate signals with release events |

Dashboards must display sample counts. A 0% error line over 4 requests does not mean the same thing as 0% over a million requests. Add annotations for traffic weight changes and events like migrations, config updates, or dependency incidents.

## 9. Traffic ramp-up and decision workflow

### 9.1. Stepping up traffic

An example rollout could be:

~~~text
Stable 100% / Canary 0%
        |
Stable 99% / Canary 1%   → verify basic routing and health
        |
Stable 95% / Canary 5%   → compare errors, latency, resources
        |
Stable 90% / Canary 10%  → confirm request samples and business KPIs
        |
Stable 75% / Canary 25%  → assess capacity and dependencies
        |
Stable 50% / Canary 50%  → test near-balanced load
        |
Stable 0% / Canary 100%  → complete cutover, continue observing
~~~

Percentages and hold times depend on traffic, SLOs, risk, and routing capability. Skipping intermediate steps is acceptable for small releases with fast data; never step up simply because time elapsed if guardrails have not passed.

### 9.2. Decision matrix

| Signal | Condition to continue | Condition to hold or stop | Action |
| --- | --- | --- | --- |
| Error rate | Canary within SLO with no significant regression vs. Stable | 5xx/timeouts breach thresholds or critical bugs occur | Hold weight; drop to 0 if guardrails fail |
| Latency | p95/p99 within budget and acceptable delta | Sustained tail-latency jump or deadline breaches | Investigate route/dependencies; halt traffic increase |
| Traffic/load | Canary receives expected ratio and representative request mix | Skewed routing, too few samples, or abnormal concurrency spike | Fix distribution or extend observation window |
| Resources | CPU/memory/connections retain headroom | Throttling, OOM, queue lag, or dependency saturation | Do not add traffic; optimize or roll back |
| Business KPIs | Funnel and completion rates meet baseline/SLO | Payment/order failures, duplicates, or data integrity bugs | Stop immediately on severe bugs; reconcile data |
| Telemetry | Complete metrics/logs/traces tagged by track | Missing labels, dropped metrics, or untrusted dashboards | Do not promote until observability is restored |

### 9.3. Illustrative thresholds, not universal standards

A team might define examples such as:

- Canary 5xx does not exceed Stable by more than 0.3 percentage points over a 10-minute window with adequate samples.
- p95 increases by no more than 15% and remains within SLO.
- Checkout completion rate does not fall past the business owner's approved limit.
- Zero duplicate payments, lost orders, or invalid data states.
- CPU throttling, memory, and DB connections retain headroom for the next traffic step.

These numbers only illustrate how guardrails are structured. Set thresholds from your service's baseline, SLOs, normal variance, sample volumes, and business impact. A single duplicate payment can be an immediate stop trigger even if aggregate rates haven't tripped statistical limits.

### 9.4. Automating promotion and rollback

Pipelines can evaluate predefined guardrails:

1. Verify Canary has sufficient traffic and sample size.
2. Read error rate, latency, saturation, and business KPIs.
3. Compare against Stable over the same window and strata.
4. If all conditions pass, request approval or step up weight per policy.
5. If a critical guardrail fails, hold or decrease Canary traffic.
6. Log metrics, release ID, timestamps, and decision rationale.

Never auto-promote when metrics are missing, stale, or lack samples. "No data" does not equal "no errors." For automated rollback, guard against false positives, short window noise, and weight oscillation loops.

## 10. Analysis example: Canary for the orders service

Suppose Stable receives 95% traffic and Canary receives 5%. Over 15 minutes:

| Metric | Stable | Canary | Notes |
| --- | ---: | ---: | --- |
| Requests | 180,000 | 9,400 | Canary is near target ratio, though request mix needs checking |
| HTTP 5xx | 0.25% | 0.70% | Canary is 0.45 percentage points higher |
| p95 latency | 180 ms | 245 ms | Canary is roughly 36% slower |
| Average CPU | 42% | 61% | Canary uses more CPU; normalize per request |
| Checkout success | 98.2% | 96.1% | Business metric degraded |
| Duplicate orders | 0 | 3 | Data integrity signal requiring stop and investigation |

Conclusion: do not increase traffic. Duplicate orders are a severe business error; drop Canary to 0 or shift routing back to Stable per the runbook, and reconcile the three duplicate orders. Next, inspect idempotency, retries, and transaction logic. Error rate and latency also indicate regressions, though they alone do not capture the full data impact.

Looking only at an aggregate dashboard might show just a slight overall error uptick because Canary is only 5%. Thus, dashboards must separate tracks and show sample counts rather than a single combined line.

Second example: Canary shows higher p95 than Stable during the first 3 minutes alongside a low cache hit rate, then after warm-up p95 returns to baseline while error rate and business KPIs remain stable. Holding weight and observing further rather than rolling back immediately is reasonable, provided cold caches were anticipated, SLOs are not breached, and dependencies are not endangered.

## 11. Practice: building dashboards and making Canary decisions

**Context:** the `orders` service has `stable` and `canary` Deployments, a gateway supporting weighted routing, and Prometheus/Grafana collecting metrics. The app emits request counters, duration histograms, and business counters tagged by `track`.

### Part A – Instrumentation

1. Tag `release-id`, `app-version`, and `track` on Pods/telemetry.
2. Verify request metrics include `status`, `route`, and `track`.
3. Verify duration histograms have buckets aligned with SLOs.
4. Verify business metrics have explicit definitions and denominators.
5. Audit metric cardinality; never use user ID/order ID as labels.

### Part B – Dashboard

1. Build panels for RPS and traffic share by track.
2. Build panels for 5xx/timeout error rates alongside request counts.
3. Build panels for p50/p95/p99 by track and route.
4. Build panels for CPU/memory/throttling/restarts and dependency saturation.
5. Build panels for checkout/order/payment success and duplicates/data integrity.
6. Add annotations whenever traffic weights or release configs change.

### Part C – Executing Canary

1. Open 1% traffic to Canary and confirm actual share.
2. Hold long enough for representative samples; compare stable/canary concurrently.
3. Step to 5% then 10% only when guardrails pass.
4. Simulate latency spikes, 5xx errors, or duplicate orders in the lab environment.
5. Observe the pipeline holding weight or rolling back per configured rules.

### Part D – Documenting the release decision

Record:

- Release ID, digest, config revision, and timestamps.
- Actual traffic share, request counts, and cohorts.
- Deltas in error rate, p95/p99, CPU/request, and business KPIs.
- Dependencies or environmental events that may have influenced outcomes.
- Decision to continue, hold, stop, or roll back and rationale.

**Completion criteria:** learners construct fair comparisons between both versions; explain skew from sample size, traffic mix, and dependencies; interpret errors, latency, load, and business KPIs; define justified guardrails; and make evidence-backed promotion/rollback decisions.

## 12. Comparison checklist before ramping traffic

### Measurement data quality

- [ ] Stable and Canary carry `track`, `release-id`, and `config-revision` labels.
- [ ] Identical metric definitions, units, denominators, and time windows.
- [ ] Representative traffic mix, routes, regions, and cohorts.
- [ ] Dashboards show sample sizes and weight-change timestamps.
- [ ] No stale metrics, missing data, or abnormal cardinality.

### Technical

- [ ] 5xx, timeout, retry, and exception rates compared by track.
- [ ] p50/p95/p99 compared from properly bucketed histograms.
- [ ] RPS, concurrency, queue lag, and dependency load observed.
- [ ] CPU, memory, throttling, restarts, and connection pools retain headroom.

### Business

- [ ] Checkout/order/payment KPIs use consistent denominators and cohorts.
- [ ] Duplicates, invalid states, refunds, and side effects tracked.
- [ ] Severe bugs have immediate stop triggers.
- [ ] Business thresholds have designated owners and approvals.

### Decision

- [ ] Guardrails and acceptable degradation agreed prior to rollout.
- [ ] Sample size sufficient or explicitly marked inconclusive.
- [ ] Thresholds defined to hold, increase, reduce, and roll back traffic.
- [ ] Promotion blocked when telemetry is missing.
- [ ] Decisions and evidence saved with the release record.

**Key takeaway:** comparing Canary with Stable is a controlled measurement. Separate versions cleanly, compare under equivalent load, use identical metric definitions, and inspect errors, latency, load, resources, and business outcomes together. Increase traffic only when data is trustworthy and critical guardrails pass; if samples or observability are lacking, hold the current weight and gather more evidence.
