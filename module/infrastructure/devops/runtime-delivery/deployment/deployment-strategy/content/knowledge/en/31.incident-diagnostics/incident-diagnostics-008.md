# Investigating Good Aggregate Averages While One Region or Tenant Is Impacted

A system-wide dashboard can show 99.95% availability, low error rates, and steady average latency while one geographic region or group of tenants is experiencing severe failures. The reason is that aggregate metrics combine groups of vastly different sizes: the vast majority of successful requests can mask a small yet critical cohort that is failing. During a new release rollout, routing bugs, per-region configurations, per-tenant feature flags, data locality, or isolated dependencies can also impact only one segment.

This lesson belongs to the **Incident and Diagnostics** chapter of DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. Learners will investigate when only one region or tenant is affected despite healthy averages, segment telemetry by cohort, cross-check releases and routing, pinpoint dependency/data locality issues, scope blast radius, select mitigation actions, and verify post-remediation outcomes.

## 1. Why Can Averages Hide Incidents?

Aggregate metrics answer questions about the overall system, not whether every user group experiences equivalent quality. A large region performing extremely well pulls up the global average, while a small region fails almost completely.

Example:

| Region | Requests | Failed Requests | Error Rate |
| --- | ---: | ---: | ---: |
| ap-southeast-1 | 900,000 | 900 | 0.1% |
| ap-northeast-1 | 90,000 | 180 | 0.2% |
| eu-west-1 | 10,000 | 4,000 | 40% |
| **System-wide** | **1,000,000** | **5,080** | **0.508%** |

The global error rate is around 0.508%, potentially staying below a 1% alert threshold. Yet `eu-west-1` has 40% failed requests. If key enterprise tenants or critical transactions reside in that region, business impact can be severe.

### What Information Does Aggregation Lose?

- Distribution across regions, zones, tenants, or tenant tiers.
- Differences across routes/API operations.
- Differences across application versions.
- Differences across dependencies, database shards, or cache clusters.
- Differences between fresh requests and retries.
- Impacts confined to a single data shape, account configuration, or feature flag.
- Tail latency hidden behind mean latency.

Aggregate metrics remain useful for overall scope, yet you must be able to drill down along relevant dimensions to uncover affected cohorts.

## 2. Distinguishing Mean, Rate, Percentile, and Sample Size

A dashboard may show several "good average" numbers, each carrying a distinct meaning.

| Metric | Question It Answers | Reading Pitfalls |
| --- | --- | --- |
| Mean latency | What is the average request duration? | A handful of very slow requests are masked by many fast ones |
| p50 latency | At or below what duration do half of requests finish? | Reveals nothing about the slower half's tail |
| p95/p99 latency | What do the slowest requests experience? | Requires well-sized histogram buckets and sample counts |
| Error rate | What proportion of requests in the group failed? | Small samples fluctuate wildly; business failures may not emit HTTP 5xx |
| Availability | What fraction of time or requests met availability criteria? | Depends on SLI definition and calculation method |
| Throughput | How many requests/operations completed? | High RPS does not prove business success |
| Sample count | How many observations exist? | Without counts, proportion reliability cannot be judged |

Never declare a region healthy from mean latency alone. Inspect p95/p99, error counts, request counts, timeouts, business success, and the time window.

### Rates Must Accompany Denominators

A 50% error rate across 2 requests differs completely from 50% across 200,000 requests. When reporting by cohort, always display:

- Total requests/operations.
- Successful requests.
- Failed requests.
- Error rate.
- Time window.
- Error definition used.

If a cohort has a small sample, note the confidence level and keep collecting data. Do not dismiss small cohorts merely for being small; for high-value tenants, even a few failed requests warrant investigation.

## 3. Weighted Averages and Simpson's Paradox

When aggregating latency or error rates, weight each group by its observation count. An unweighted average of regional error rates does not equal the system-wide error rate.

Overall error rate:

\[
R_{all} = \frac{\sum_i Errors_i}{\sum_i Requests_i}
\]

Equivalently, the weighted average:

\[
R_{all} = \sum_i \left(\frac{Requests_i}{Requests_{all}}\right) R_i
\]

Taking an unweighted average of the three regions in the prior example:

\[
\frac{0.1\% + 0.2\% + 40\%}{3} \approx 13.43\%
\]

The figure 13.43% does not reflect the real system-wide request error rate because the three regions have vastly different volumes. Conversely, the weighted average of 0.508% is accurate for total requests yet hides the region suffering a 40% error rate.

That is why both views are essential:

- Weighted aggregates to understand global request experience.
- Segmented metrics to uncover disparities or localized failures.

Simpson's paradox occurs when trends within individual groups reverse in the aggregate due to shifting group proportions. For example, after a deploy, more traffic shifts toward a low-latency region; global mean latency drops even though latency on certain routes actually climbed inside every region. Always compare identical cohorts and identical traffic types before and after a release.

## 4. Selecting the Right Segmentation Dimensions

You do not need every label on every metric. Start from symptoms and segment along dimensions likely to explain differences.

### Commonly Useful Dimensions

| Dimension | Investigative Question |
| --- | --- |
| Region | Which geographic region are errors concentrated in? |
| Availability zone | Is only one zone or subnet affected? |
| Tenant/tenant tier | Is a single customer or customer tier affected? |
| Route/API operation | Which endpoint is failing? |
| Application version | Did errors begin after one version took traffic? |
| Config revision | Does a regional/tenant configuration differ? |
| Feature flag | Is the cohort with a new feature enabled failing? |
| Database shard/cluster | Are errors clustered by data location? |
| Cache/broker/dependency | Is a specific dependency failing or saturated? |
| Client type/SDK version | Is one client sending incompatible requests? |
| Request class | Upload, read, write, batch, or background job? |

### Ordered Segmentation

A practical sequence:

1. Region or zone to scope geography.
2. Route/operation to identify failing functionality.
3. Version/config revision to correlate with releases.
4. Dependency/shard to find bottlenecks.
5. Tenant tier/cohort to scope customer impact.
6. Specific request traces to reproduce one failing case.

If the symptom begins with one tenant, reverse the order: tenant → route → region → version/config → dependency.

## 5. Protecting Privacy and Cardinality When Segmenting by Tenant

Tenant IDs can have very high cardinality and may constitute sensitive data. Do not attach raw tenant IDs as Prometheus metric labels on every request when tenant counts are large. Doing so inflates series count, memory, and query costs while risking customer data exposure.

Alternatives:

- Use tenant tier, tenant class, or approved cohorts as metric labels.
- Use region, plan, shard group, or routing class.
- Record pseudonymized tenant references in access-controlled structured logs/traces.
- Use exemplars or trace links to drill from aggregate metrics down to specific requests.
- Query individual tenants via protected analytics/log search systems.
- Restrict retention and access permissions per data classification.

Do not hash tenant IDs and automatically assume the output is anonymous. Deterministic hashes still link activity for the same tenant and can be reversed if the ID space is predictable. Follow organizational privacy policies.

### Metrics and Traces Serve Different Roles

- Metrics reveal trends and rates at scale.
- Logs reveal discrete events and context.
- Traces connect processing steps across services.
- Business events reveal whether business outcomes actually succeeded or failed.

Never put full payloads or PII in metric labels. Use access-controlled traces/logs to investigate individual tenants.

## 6. Investigation Workflow When Global Dashboards Stay Green

A repeatable process:

~~~text
Alert / customer report
          |
          v
Confirm symptom and time window
          |
          v
Segment by region / tenant / route
          |
          v
Compare counts, rates and percentiles
          |
          v
Correlate release / config / routing
          |
          v
Inspect traces and dependencies
          |
          v
Identify affected cohort and blast radius
          |
          v
Contain impact / pause promotion / rollback
          |
          v
Verify business recovery by cohort
          |
          v
Record evidence and follow-up
~~~

### Step 1 — Confirm Symptoms

Record:

- Who reported the issue: monitoring, support, customer, or internal operator.
- Which tenant/region/route was named.
- Start time and last known healthy timestamp.
- Action the user was attempting.
- Error code/message or business outcome.
- Frequency and proportion of affected requests.
- Whether data writes, payments, or side effects are impacted.

Distinguish "unreachable," "slow," "operation fails," and "wrong data." These are distinct symptoms requiring distinct evidence.

### Step 2 — Scope Blast Radius

Determine:

- All tenants or one tenant/cohort?
- One region, one zone, or one shard?
- One route or all APIs?
- One version or all versions?
- Fresh requests, retries, or background jobs?
- Reads only or writes too?
- Is there corrupted data or duplicate side effects?

Do not narrow scope prematurely from a single ticket. Use telemetry to check whether other tenants in the same region or on the same dependency share the symptom.

### Step 3 — Compare Cohort Against Baseline

Pick a baseline at the same time of day/week or matching traffic pattern if seasonality exists. Compare:

- Error counts/rates.
- p50/p95/p99 latency.
- Request volume and business completion.
- Retries/timeouts.
- Dependency latency/errors.
- Capacity/saturation.
- Versions/configs/routes.

Compare identical routes and request classes so shifting traffic mixes do not mislead conclusions.

## 7. Pinpointing Start Time and Correlating with Deployments

An incident localized to one region or tenant may trace back to an unevenly distributed rollout.

Cross-check timelines:

- Release start/end.
- When the candidate began receiving traffic.
- Traffic weights by region/cohort.
- Image digests or function versions.
- Config/secret revisions.
- Feature flag activations.
- Database migrations or index changes.
- DNS/load balancer/service discovery updates.
- Autoscaling events and node replacements.

### Questions to Ask

1. Did the failing cohort receive the new version earlier than other cohorts?
2. Does that region route to a separate candidate pool?
3. Did that tenant have a new feature flag or custom override enabled?
4. Do some instances carry a different config revision from the rest?
5. Did errors begin right when traffic weight increased?
6. Was the release fully promoted or still in Canary?
7. Did a batch/zone lack readiness or keep running an old image?
8. Did rollback actually move that cohort's requests back to the stable version?

### Do Not Assume Correlation Equals Causation

If errors start after a deploy, the release is a strong hypothesis, not proof. Inspect dependencies, traffic patterns, data issues, quotas, networking, and external changes. During investigation, pause promotion to stabilize blast radius.

## 8. Investigating Routing and Traffic Distribution

A region or tenant may be impacted because requests reach an unexpected backend:

- Geo-DNS or global load balancer selects the wrong region.
- Weighted routing is not applied uniformly.
- Sticky sessions keep a cohort on an old/broken backend.
- Tenant affinity or shard routing is skewed.
- Service discovery caches have not refreshed.
- An edge/proxy node still runs an old config revision.
- Retry policies fail over requests to another region where session/state is incompatible.

### Checking Actual Routing

Cross-check:

- Client resolver/DNS results.
- Edge/gateway region and backend target.
- Request logs showing backend instance/version.
- Service mesh routes/clusters/endpoints.
- Tenant-to-region mappings.
- Database shard/partition mappings.
- Retry/failover history.

Do not read only desired routing config. Verify which backend actually served the requests.

### Example Route Log

~~~json
{
  "timestamp": "2026-11-30T09:15:24Z",
  "request_id": "req-7812",
  "region": "eu-west-1",
  "route": "POST /v1/orders",
  "tenant_cohort": "enterprise",
  "release_id": "checkout-2026-11-30.2",
  "application_version": "v5.2.1",
  "config_revision": "R42",
  "backend_pool": "checkout-green",
  "status_code": 503,
  "duration_ms": 2400
}
~~~

This example uses `tenant_cohort` instead of raw tenant ID. Request IDs belong in access-controlled logs/traces, never metric labels.

## 9. Investigating Configuration Differences by Region and Tenant

An identical artifact does not guarantee identical runtime behavior. Config can vary by:

- Region/zone.
- Tenant tier or tenant-specific overrides.
- Environment/cluster.
- Secret/certificate revision.
- Feature flags.
- Dependency endpoints.
- Quotas/rate limits.
- Timezone/locale/currency.
- Network routes/firewalls.

### Configuration Drift

Compare desired vs. observed revisions:

| Component | What to Compare |
| --- | --- |
| Application image | Actual digest vs. release record |
| Config | Revision and hash of non-secret config |
| Secret | Version reference and mount/load state |
| Feature flag | Values by region/tenant/cohort and change timestamps |
| Certificate | Issuer, expiry, chain, and trust store |
| Endpoint | Dependency host/region/port |
| Quota | Actual limits by account/region/tenant |
| Runtime | OS/runtime/libraries and startup flags |

Never dump secrets to compare them. Compare secret versions/references, metadata, and auth outcomes. If content inspection is necessary, use approved security procedures.

### Feature Flags Enabled Only for One Tenant

If one tenant serves as a test cohort, check:

- Flag key and revision.
- Rule evaluation context.
- Tenant allowlist/segments.
- Percentage rollout salt/consistent hashing.
- When the flag changed.
- Flag cache TTL/refresh.
- Fallback behavior when the flag service is unavailable.

A flag may be enabled for the right tenant yet have region/plan rules causing inconsistent evaluations across requests. Log safe evaluation results in traces to reconstruct decisions.

## 10. Investigating Dependencies and Data Locality

A region may run healthy application code while a nearby dependency fails or slows down:

- Regional database primary/replica.
- Cross-region database calls.
- Cache clusters or Redis shards.
- Queue/broker partitions.
- Object storage endpoints.
- DNS resolvers or certificate authority paths.
- External payment/identity APIs.
- Network peering, NAT, firewalls, or service mesh egress.

### Checking Per-Hop Latency

Break down request time:

\[
T_{total} = T_{edge} + T_{app} + T_{db} + T_{cache} + T_{external} + T_{queue}
\]

This is a conceptual model; durations may overlap during parallel execution. Inspect actual spans in distributed traces rather than mechanically adding parallel spans.

### Dependency-Specific Symptoms

| Symptom | Investigation Direction |
| --- | --- |
| High app latency, high DB span | Connection pools, query plans, locks, replica lag |
| High app latency, high external span | Rate limits, timeouts, routes/endpoints, provider incidents |
| Cache misses spike in one region | Cold cache, key version, evictions, or cluster failure |
| Queue age rises in one cohort | Consumer lag, partition skew, poison messages |
| TLS handshake failures | Certificates, trust chains, clock skew, SNI |
| Writes fail only | Primary routing, permissions, schema constraints, transactions |
| Reads fail only | Replica lag, stale cache, read routing |
| Cross-region latency rises | Data locality, routing, and replication paths |

### Tenant-to-Shard Skew

A large tenant can have its data concentrated on a single shard or partition. When that tenant surges, its dedicated shard saturates while the average database cluster stays healthy. Check:

- Request/operation counts per shard.
- CPU/IOPS/connections/locks per shard.
- Data size and hot keys.
- Query latency per tenant cohort.
- Partition/consumer lag.
- Recent rebalancing or migrations.

Never move a tenant to another shard without understanding consistency, migration, and routing semantics. Doing so can cause split-brain or inconsistent data.

## 11. Investigating Tail Latency and Errors by Cohort

Good mean latency does not prove good tail latency. If only one tenant hits slow queries, system-wide p99 may scarcely move.

Example:

| Cohort | Requests | p50 | p95 | p99 |
| --- | ---: | ---: | ---: | ---: |
| General tenants | 990,000 | 80 ms | 180 ms | 350 ms |
| Tenant cohort X | 10,000 | 120 ms | 4,000 ms | 8,000 ms |

When aggregate metrics cover all requests, 1% from tenant cohort X may barely register on global p99 depending on aggregation and distribution. Yet for tenant X, p95/p99 has severely breached thresholds.

### Histogram Aggregation

To compute accurate percentiles across multiple instances, aggregate histogram buckets before computing quantiles; never average per-instance p95 values. PromQL histogram example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, region, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Request rate by region:

~~~promql
sum by (region) (
  rate(http_requests_total[5m])
)
~~~

Error ratio by region:

~~~promql
sum by (region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (region) (
  rate(http_requests_total[5m])
)
~~~

Metric/label names are examples. Verify current instrumentation, status semantics, and zero-denominator handling. For specific tenants, prefer log/trace analytics or approved cohorts over raw tenant IDs as metric labels.

## 12. Business Metrics Catch Failures That HTTP Metrics Miss

An API can return HTTP 200 while the business flow fails:

- Order created without a payment intent.
- Payment authorization succeeds yet order state fails to update.
- File upload returns accepted yet object never finalizes.
- User logs in successfully yet cannot load profile.
- Event acked yet downstream consumer never processes it.

Therefore, define business SLIs:

- Checkout completion rate.
- Payment authorization/capture success.
- Order state transition success.
- Login/session establishment success.
- Data read/write correctness.
- Job completion rate.
- Notification delivery/acknowledgment.

### Defining Numerators and Denominators

Checkout completion rate example:

\[
CheckoutSuccessRate =
\frac{CompletedOrders}{ValidCheckoutAttempts}
\]

Do not use total HTTP requests as the denominator if one checkout involves multiple requests. Define a single logical business attempt and how test/cancelled flows are excluded.

### Data Reconciliation

When suspecting data-write bugs:

1. Pick several safely traceable business operation IDs.
2. Check state in both the source service and dependencies.
3. Cross-check events/outbox/queues.
4. Determine whether operations committed, are pending, or have unknown outcomes.
5. Avoid re-running side-effecting operations before verification.
6. Record reconciliation results and owners.

## 13. Correlating Deployment Strategy with Segment Failures

Deployment strategies produce distinct version distribution patterns. Investigations must account for the strategy in use.

| Strategy | Cohort Failure Patterns to Expect | Evidence to Cross-Check |
| --- | --- | --- |
| Recreate | Regions restarted at different times, or one pool fails to recover | Restart timelines, readiness, routing, and startup |
| Rolling Update | Some Pods/zones on new version while others remain on old | Pod/instance versions, batch timelines, readiness, and per-version errors |
| Blue-Green | One region/route shifted to Green while another stays on Blue | Backend pools, listener rules, traffic convergence, and Green health |
| Canary | Only selected cohorts/tenants/regions receive candidate | Cohort rules, actual traffic weights, sample sizes, and candidate metrics |

### Rolling Update: Version Skew

During rollouts, old and new Pods serve concurrently. If failures occur only on requests hitting new Pods, segment by image digest/version. If failures occur only when a workflow spans both versions, inspect schema/API/session compatibility.

### Blue-Green: Cross-Region Route Drift

A global router may move region A to Green while region B remains on Blue. If the two versions write shared state differently, errors may trigger only when users roam regions or requests fail over across regions.

### Canary: Broken Cohort Rules

Canaries may target tenant tiers, regions, or percentage hashes. Verify actual cohort membership and traffic shares rather than merely reading rule configs. A hash/salt bug or stale flag cache can expose unintended tenants to the candidate.

## 14. Using Distributed Tracing to Spot Differences

Traces connect requests from edge through gateways, services, databases, and dependencies. When investigating regions/tenants, preserve safe grouping attributes:

- `region` and availability zone.
- `service_name` and route.
- `release_id`/application version.
- config revision.
- backend pool or target group.
- tenant cohort or pseudonymous reference when permitted.
- dependency name and region.
- error type/status.
- retry attempt.

### Questions Traces Should Answer

1. At which edge/region did the request enter?
2. Which backend pool did the router select?
3. Which version/config did the backend instance run?
4. Which span consumed the most time?
5. Which dependency returned errors?
6. Did retries or cross-region failover occur?
7. Did the business operation commit?

### Trace Sampling

Head-based sampling can drop error traces when sampling rates are low. Tail-based sampling prioritizes keeping error/slow traces but requires proper pipelines and capacity. During incidents, boost sampling safely for affected cohorts/routes per policy without capturing sensitive payloads.

Do not assume missing traces mean requests never happened. Use request counts, logs, gateway metrics, and business records to spot sampling gaps.

## 15. Isolating Through Control-Group Comparison

Pick the affected cohort and a comparable healthy cohort. Compare identical routes, identical time windows, and similar load levels.

Example:

| Attribute | Failing Cohort | Control Cohort |
| --- | --- | --- |
| Region | eu-west-1 | ap-southeast-1 |
| Route | POST /orders | POST /orders |
| App version | v5.2.1 | v5.2.1 |
| Config revision | R42 | R42 |
| Feature flag | checkout-v2 on | checkout-v2 on |
| DB shard | shard-17 | shard-03 |
| Error rate | 35% | 0.2% |
| DB p95 | 2.8 s | 90 ms |

Here, versions/configs/routes match yet shards differ and DB latency diverges sharply. This points the investigation toward data locality/shards, though you must still check query mix, tenant sizes, locks, and load.

### Picking a Suitable Control

- Same route and request class.
- Same version/config when checking regions.
- Same region, different tenant when checking tenant-specific issues.
- Same tenant, different region/backend when checking locality/routing.
- Same timestamp or equivalent traffic window.

Never compare two cohorts with completely different traffic mixes and conclude root cause from a single metric.

## 16. Blast-Radius-Based Containment Decisions

During incidents, prioritize shrinking impact and protecting data before completing full root cause analysis.

Actions to consider:

- Pause traffic ramps or promotions.
- Disable suspect feature flags for the affected cohort.
- Shift traffic away from a failing region/zone if failover paths are verified.
- Route the tenant to a stable pool if session/data compatibility permits.
- Reduce concurrency to protect shared dependencies.
- Pause failing consumers/jobs or retry storms.
- Add capacity to saturated shards/dependencies once verified.
- Roll back version/config if evidence shows regression and rollback is safe.
- Enable maintenance/read-only mode if risk of corrupt writes is high.

### Choosing Actions by Failure Class

| Evidence | Likely Appropriate Initial Action |
| --- | --- |
| Candidate fails alone, stable healthy | Pause/roll back candidate per cohort |
| One region dependency saturated | Shed traffic, controlled failover, or scale dependency |
| Wrong tenant config | Restore tenant config revision/flag and verify |
| Database shard failing | Protect writes, follow data platform shard runbook |
| Routing drift | Fix routes/endpoints and verify live traffic |
| Unclear data correctness | Halt retries/side effects, reconcile first |
| Network partition | Enforce consistency policy, avoid split-brain and blind failover |

Never fail over traffic to another region solely because its dashboard is green. Check capacity, replication lag, session affinity, write ownership, and data handling first.

## 17. Cohort-Level Rollback and Rollback Limits

Rollback may involve:

- Moving one cohort's traffic back to stable.
- Updating an alias/route for one region.
- Reverting a tenant's config/feature flag.
- Rolling back the entire release.
- Rolling forward a compatible fix.

Before rolling back, verify:

- Can the old version read state written by the new version?
- Is the schema migration backward-compatible?
- Have new events been published to old queues/consumers?
- Are session/token/cache formats compatible?
- Have external payment/email/shipment side effects occurred?
- Will traffic keep hitting the candidate via old connections or cached routes?

If only one tenant is affected, a global rollback can create unnecessary risk for healthy cohorts. However, tenant-specific rollback still requires controllable routes/flags and must not break shared state.

### Post-Rollback

1. Verify actual traffic returned to the target version/config.
2. Monitor per-cohort error/latency/business metrics.
3. Inspect in-flight requests and retries.
4. Reconcile data/side effects.
5. Preserve candidate telemetry and evidence for investigation.
6. Do not delete candidate/config records before incident review completes.

## 18. Illustrative Metric Queries

Examples use Prometheus-style metrics. Replace metric/label names with your system's real schema.

### Error Rate by Region

~~~promql
sum by (region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
/
sum by (region) (
  rate(http_requests_total[5m])
)
~~~

### Error Count and Request Count by Region

~~~promql
sum by (region) (
  increase(http_requests_total{status=~"5.."}[15m])
)
~~~

~~~promql
sum by (region) (
  increase(http_requests_total[15m])
)
~~~

### p95 Latency by Region and Route

~~~promql
histogram_quantile(
  0.95,
  sum by (le, region, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

### Request Rate by Application Version

~~~promql
sum by (region, application_version) (
  rate(http_requests_total[5m])
)
~~~

### Candidate Error Ratio

~~~promql
sum(
  rate(http_requests_total{release_track="candidate",status=~"5.."}[5m])
)
/
sum(
  rate(http_requests_total{release_track="candidate"}[5m])
)
~~~

If the denominator is 0, queries may return `NaN` or empty series. Dashboards should display "no data" rather than 0% errors.

### Label Notes

Labels like `region`, `route`, `application_version`, and `release_track` typically have manageable cardinality. Raw `tenant_id`, `request_id`, `user_id`, or `order_id` can explode cardinality. Use access-controlled logs/traces/analytics for specific tenant lookups.

## 19. Querying Business Data to Verify Cohorts

HTTP metrics may look clean while business flows fail. Use aggregate/warehouse tables to compute completion rates by region/tenant cohort.

~~~sql
SELECT
    region,
    tenant_tier,
    COUNT(*) AS attempts,
    SUM(CASE WHEN status = 'COMPLETED' THEN 1 ELSE 0 END) AS completed,
    SUM(CASE WHEN status = 'FAILED' THEN 1 ELSE 0 END) AS failed,
    1.0 * SUM(CASE WHEN status = 'COMPLETED' THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0) AS completion_rate
FROM checkout_attempts
WHERE created_at >= :window_start
  AND created_at < :window_end
GROUP BY region, tenant_tier
ORDER BY completion_rate ASC;
~~~

This query is an example; define valid statuses, exclude test data, and ensure each business attempt is counted once. Avoid running heavy analytical queries directly on primary production databases during incidents if doing so adds load; prefer replicas/warehouses or bounded queries.

## 20. Dashboard Design for Region/Tenant Incidents

A useful dashboard should include these rows:

### Row 1 — Overview

- Overall availability/error rate.
- Overall p50/p95/p99 latency.
- Request counts and business completion.
- Active incidents and deployment annotations.

### Row 2 — Region/Zone Breakdown

- Error rate and error count by region.
- p95/p99 by region.
- Traffic share and routing destination.
- Healthy instances/Pods by zone.
- Dependency health and cross-region latency.

### Row 3 — Release Breakdown

- Request rate by version/release track.
- Candidate/stable errors and latency.
- Config revisions/feature flags.
- Rollout batches, traffic weights, and promotion events.
- Autoscaling desired/Ready/serving capacity.

### Row 4 — Dependencies and Business

- Database shard latency/connections/locks.
- Cache hit ratio and errors.
- Queue lag/oldest age/DLQ.
- External API rate limits/latency.
- Business completion by cohort.
- Data reconciliation exceptions.

### Row 5 — Deep Investigation

- Trace links for errors/slow requests.
- Structured logs by request ID.
- Access-controlled tenant cohort lookups.
- Recent config/routing changes.
- Incident timeline and operator actions.

## 21. Investigation Example: One Region Failing After Canary

**Scenario:** Checkout API v5 receives 10% Canary traffic. Global dashboard reports 0.4% error rate, 180 ms p95, and zero alerts. Support reports customers in `eu-west-1` cannot place orders; regional business completion rate drops sharply.

### Initial Observations

| Metric | System-wide | eu-west-1 |
| --- | ---: | ---: |
| Request rate | 20,000 req/s | 400 req/s |
| Error rate | 0.4% | 28% |
| p95 latency | 180 ms | 2,400 ms |
| Checkout completion | 98.8% | 61% |

### Investigation

1. Regional breakdown confirms errors concentrate in `eu-west-1`.
2. Version breakdown shows v5 requests in that region have higher errors than v4.
3. Traces show Pricing Service spans are normal, yet DB lookups jumped from 40 ms to 1.8 seconds.
4. Routing checks show enterprise tenants in the region map to `shard-17`.
5. `shard-17` metrics show connection pools near max and rising lock waits after an index migration.
6. Other regions use different shards and remain unaffected.

### Containment

1. Pause Canary promotion so blast radius does not expand.
2. Reduce candidate traffic in `eu-west-1` if routing permits.
3. Protect `shard-17` from query/retry storms.
4. Inspect migration/index and follow database runbook.
5. Route back to v4 only if schema/state remain compatible.

### Verification

- Regional error rate and p95/p99 return within thresholds.
- Checkout completion confirmed via business records.
- Queues/retries have no abnormal backlog.
- Zero duplicate orders/payments.
- Other regions unaffected by remediation actions.

This example shows an incident triggered post-Canary whose direct cause lies in data locality or database capacity. Never merely roll back code while ignoring dependency state.

## 22. Investigation Example: One Tenant Failing Due to Custom Config

**Scenario:** Only enterprise tenant T-204 cannot export reports after a release. Region, service, and route dashboards remain normal.

### Investigation Path

1. Use authorized logs/traces to find the tenant reference and request IDs.
2. Confirm export route and region.
3. Compare application version against healthy tenants.
4. Inspect tenant feature flags and config overrides.
5. Check permissions, quotas, and storage prefixes.
6. Inspect traces to see whether failure happens in authorization, query, or object storage.
7. Verify tenant data/permissions were not unexpectedly modified.

### Likely Findings

- Tenant had a new flag enabled early.
- Config override lacks storage region.
- Role mapping lacks a new permission.
- Tenant exceeded export quota.
- Object storage policy misconfigured only for that tenant's prefix.

### Remediation

- Restore config/flag revision if regressed.
- Fix permissions/quotas with owner approval.
- Re-run export using an idempotent operation ID.
- Verify output file and access permissions.
- Monitor the tenant cohort post-fix.

Never broaden permissions or bypass authorization checks just to make exports succeed. Fix policies strictly to scope and record evidence.

## 23. Distinguishing Regional, Tenant-Specific, and Global Failures

| Incident Class | Symptoms | Priority Direction |
| --- | --- | --- |
| Global | Multiple regions/tenants fail together | Shared dependencies, global release, identity/control plane |
| Regional | Many tenants in one region fail | Network, regional capacity, regional dependencies, routes |
| Zone-specific | One AZ/subnet/node pool fails | Infrastructure, network paths, scheduler |
| Tenant-specific | One tenant or small group fails across routes | Config, permissions, quotas, data/shards, feature flags |
| Route-specific | One API operation fails across cohorts | Code paths, schemas, route-specific dependencies |
| Version-specific | Candidate requests fail more than stable | Artifacts, configs, compatibility, runtime |
| Interaction-specific | Only a specific tenant + region + version combo fails | Cohort rules, routing, data locality, and config intersection |

An incident can span multiple classes. For instance, only one tenant in one region on the candidate version fails; single-dimension breakdowns miss it. Use cross-tables like region × version × route or tenant cohort × region × feature flag when needed.

## 24. Designing Alerts So Small Cohorts Are Not Missed

Alerts relying solely on overall error rates miss localized failures. Combine:

- Overall SLO alerts.
- Region-level error/latency alerts.
- Critical route-level business alerts.
- Tenant tier/cohort alerts.
- Candidate-vs-stable regression alerts.
- Dependency/shard saturation alerts.
- Minimum traffic/sample thresholds.
- No-data alerts for critical cohorts.

### Avoiding Alert Noise

Low-traffic cohorts produce noisy rates. Use:

- Minimum request counts within the window.
- Absolute error counts alongside error ratios.
- Multi-window burn rates for SLOs.
- Sufficiently sustained alert conditions.
- Critical business event alerts independent of volume.
- Synthetic probes for critical regions/routes.

Do not set minimum sample thresholds so high that low-traffic tenants never alert. Use synthetic checks or business-specific alerts for those cohorts.

### Alerts Do Not Replace Investigation

Alerts only surface signals. Runbooks must specify dashboards, breakdown dimensions, dependency owners, containment actions, and rollback triggers. Alerts should not blindly auto-failover regions or roll back globally without safety guards.

## 25. Runbook: Investigating Healthy Averages with Cohort Failures

### Initial Triage

1. Record incident ID, reporter, timestamp, and symptoms.
2. Identify region/tenant/route and business operation.
3. Record global metrics and cohort metrics with sample counts.
4. Determine read/write, latency/error/data correctness.
5. Assess whether side effects or data corruption occurred.

### Segmentation and Correlation

1. Segment by region/zone.
2. Segment by route and request class.
3. Segment by application version/release track.
4. Compare config revisions and feature flags.
5. Verify actual routes/backends.
6. Check database shards/caches/queues/external dependencies.
7. Use traces/logs to verify representative failing requests.
8. Compare against an equivalent control cohort.

### Containment

1. Pause traffic ramps/promotions if candidate is implicated.
2. Pick the smallest safely isolatable cohort.
3. Shed or shift traffic per tested runbook.
4. Protect shared dependencies and data.
5. Avoid blind retries/replays while side-effect outcomes remain unclear.
6. Notify service/dependency owners per incident process.

### Recovery Verification

1. Check errors/latency per cohort.
2. Check business completion and data correctness.
3. Check queue lag, retries, duplicates, and reconciliation.
4. Verify live routing/version/config.
5. Verify other cohorts remain unharmed.
6. Observe through a soak window.
7. Record recovery timestamp and evidence.

### Post-Incident

1. Record root cause and contributing factors.
2. Document why aggregate alerts/dashboards missed it.
3. Add missing segmentation/SLIs/alerts.
4. Add tests by region/tenant/route.
5. Review deployment gates and rollout strategies.
6. Assign remediation owners and deadlines.
7. Update and drill runbooks.

## 26. Common Investigation Mistakes

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Looking only at overall mean | Misses failing cohorts | Inspect rates, counts, and percentiles per segment |
| Unweighted averaging of regional rates | Distorts system-wide rates | Divide total errors by total requests and keep breakdowns |
| Averaging per-instance p95s | Wrong percentiles | Aggregate histogram buckets before computing quantiles |
| Omitting sample counts | Misinterprets low-traffic cohorts | Show numerator/denominator and sample size |
| Using raw tenant IDs as metric labels | High cardinality and privacy risk | Cohort labels; tenant lookups via controlled logs/traces |
| Reading only desired route configs | Unclear where requests actually went | Cross-check gateway/backend logs and traces |
| Assuming deploy is sole root cause | Misses dependency/data locality issues | Use timelines and control comparisons |
| Global rollback too early | Widens blast radius to healthy cohorts | Pause promotion, isolate, and roll back cleanly |
| Blind regional failover | Split-brain, stale data, or target region overload | Check replication, write ownership, and capacity |
| Retrying/replaying with unclear side effects | Duplicate payments/orders/events | Idempotency and reconciliation first |
| Checking only HTTP 5xx | Misses business failures | Measure business SLIs and data correctness |
| Closing incident when global dashboard turns green | Affected cohort may still fail | Verify recovery on the exact affected cohort |

## 27. Lab Completion Criteria

Learners complete this lesson when they can:

1. Explain why healthy aggregate metrics can mask regional/tenant failures.
2. Distinguish mean, rate, percentile, sample count, and weighted average.
3. Segment telemetry by region, zone, route, version, and dependency.
4. Investigate tenant-specific issues without creating metric cardinality/privacy risks.
5. Cross-check deployments, configs, feature flags, and traffic routing.
6. Identify dependency, database shard, and data locality differences via traces.
7. Verify business completion and data correctness beyond HTTP status.
8. Select equivalent control cohorts and avoid conclusions from differing traffic mixes.
9. Scope blast radius and select appropriate containment.
10. Evaluate rollback/failover based on compatibility, state, and capacity.
11. Design dashboards/alerts that catch small yet critical cohorts.
12. Execute triage, recovery verification, and post-incident remediation runbooks.

Good aggregate numbers describe only overall experience under a chosen calculation; they do not prove every region or tenant is healthy. Sound diagnostics preserve numerators/denominators, percentiles, and sample counts, segment by cohort, tie requests to versions/configs/routes/dependencies, and verify business outcomes. When deciding on containment or rollback, evaluate capacity, data locality, and compatibility to treat the exact affected scope without risking healthy cohorts.
