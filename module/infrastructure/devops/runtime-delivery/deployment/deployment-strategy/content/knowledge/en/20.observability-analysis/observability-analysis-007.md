# Designing Monitoring Dashboards by Deployment Stage and Blast Radius

## 1. Purpose of Deployment Dashboards

In module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, you learn to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; and practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud. During a release, the exact same metric can mean different things depending on the stage and traffic scope.

For instance, overall 5xx rate may look low while Canary gets 1% of requests, even as 100% of requests for a key tenant fail. A latency spike on v2 could stem from new code, a different traffic mix than v1, or an overloaded shared dependency. Relying solely on an aggregate dashboard makes it difficult to tell which version failed, who is impacted, and whether to continue promoting.

A deployment dashboard must answer four questions:

1. **Which stage are we in?** Deploy, startup, smoke, Canary, traffic expansion, cutover, or post-check?
2. **Which version is receiving traffic?** Do configured weights match actual traffic ratios per version?
3. **Who or what is affected?** Which regions, clusters, tenant cohorts, routes, workers, dependencies, or data lie inside the blast radius?
4. **Is there sufficient evidence to proceed?** Are guardrails, business outcomes, telemetry quality, and rollback readiness satisfied?

A useful dashboard does more than display lots of charts. It enables operators to make the right decision at the right time, spot cohort differences, and recognize when data is not yet trustworthy.

After this lesson, you can design dashboards by rollout stage, select dimensions and metrics, compare against baselines/controls, bound blast radius, configure alerts, and build promote/hold/rollback gates for Recreate, Rolling Update, Blue-Green, Canary, or Ring deployments.

## 2. Design Principles

### 2.1. Separate Release State from Service Health

Dashboards need two linked views:

- **Release view:** release ID, version, stage, traffic share, start time, rollout step, replica counts, and latest decision.
- **Service health view:** errors, latency, throughput, saturation, business outcomes, and dependency health.

A Deployment can finish while the service remains degraded. Conversely, an unready Pod mid-rollout may be expected behavior as long as availability and capacity remain intact. Never infer service health solely from Kubernetes rollout status.

### 2.2. Compare Like-for-Like Traffic

When comparing v1 and v2, compare matching routes, regions, tenant cohorts, request classes, and time windows. If v2 receives mostly write requests while v1 handles mostly reads, aggregate latency or error rate comparisons are unfair.

Track actual traffic shares, not just configured weights. A 5% request split does not equal 5% of users or 5% of transactions. Sticky sessions, retries, long-lived connections, and traffic mixes can skew actual distribution.

### 2.3. Set Thresholds Before Release

Pre-define SLOs, critical guardrails, primary business outcomes, acceptable degradation margins, minimum sample sizes, observation windows, promote/hold/rollback conditions, and who holds authority to halt rollouts. Never adjust thresholds after viewing results to justify promotion.

If metrics lack samples or telemetry is unreliable, status must read Inconclusive/No data—never auto-flip to Healthy.

### 2.4. Every Panel Must Drive an Action

Key panels should tell viewers what changed, which version/cohort is impacted, severity, which logs/traces/dependencies to inspect next, and what triggers a stop. Avoid single aggregate lines with no drill-down or charts disconnected from release decisions.

## 3. Shared Metadata and Dimensions

Dashboards can analyze by version and blast radius only when logs, metrics, traces, and deployment events share consistent metadata.

### 3.1. Minimum Release Metadata

| Attribute | Meaning | Example |
| --- | --- | --- |
| service | Deployed service | checkout-api |
| environment | Environment | production |
| release_id | Release identifier | checkout-2026-11-30-42 |
| version | Version/image digest or build | v42 |
| deployment_strategy | Rollout strategy | canary, blue-green, rolling, ring |
| rollout_stage | Current stage | canary-5-percent |
| region | Deployment region | ap-southeast-1 |
| cluster / namespace | Kubernetes scope | prod-a / checkout |
| route | API route/operation | POST /checkout |
| tenant_cohort | Bounded tenant group | ring-1, early-access |
| change_id | PR/change/ticket | CHG-12345 |

Names and values must align across pipelines, application instrumentation, and monitoring backends. Never use mismatched version tags between metrics and logs if you need to correlate them.

### 3.2. Controlling Cardinality

Service, environment, region, cluster, version, route template, and rollout stage usually have bounded values suitable for managed metric labels.

Keep high-cardinality values out of metric labels—such as `request_id`, `trace_id`, `synthetic_run_id`, user/order/session IDs, raw idempotency keys, URLs with path parameters, or payloads. Those belong in access-controlled logs/traces with proper retention. To drill down by tenant, use bounded cohorts/tiers in metrics and query specific tenants via logs/traces.

### 3.3. Annotate Deployment Events on Timelines

Dashboards need annotations for deploy start, stage completion, replica/image/config/feature flag changes, traffic shifts, ring transitions, migrations/backfills, pause/resume/rollback, and synthetic smoke tests. Events require standardized timestamps, explicit timezones, and release IDs.

Without timelines, natural spikes are hard to distinguish from spikes triggered right after a change.

## 4. Essential Metric Groups

| Group | Example metrics | Question |
| --- | --- | --- |
| Traffic | Request rate, throughput, actual traffic share | How many requests is the new version actually receiving? |
| Errors | 4xx/5xx, timeouts, retries, crashes, business failures | Which error types rose post-deploy? |
| Latency | p50/p95/p99, duration by route/step | Where are users or dependencies slowing down? |
| Saturation | CPU, memory, throttling, connection pools, queue lag | Does the system still have capacity? |
| Availability | Ready replicas, failed probes, uptime, synthetic success | Is the service ready to serve? |
| Business | Checkout/payment success, duplicates, refunds, conversion | Is business logic accurate and effective? |
| Dependency | DB, cache, queue, identity, payment provider | Which shared component is impacted? |
| Data quality | Freshness, missing series, sample count, scrape health | Is telemetry trustworthy? |
| Rollout control | Desired/current replicas, traffic weight, ring membership | Is the release in the intended stage and scope? |

### 4.1. Golden Signals, RED, and USE

For request-driven services, start with latency, traffic, errors, and saturation. RED (Rate, Errors, Duration) fits request/response services. USE (Utilization, Saturation, Errors) fits resources and infrastructure. These are organizational frameworks, not exhaustive lists.

### 4.2. Business Metrics Need Explicit Denominators

Checkout success rate must divide by eligible checkouts, not raw HTTP request counts. State numerator, denominator, event window, and exclusions clearly. If v2 has 2 transactions and both succeed, 100% is insufficient proof before meeting minimum sample size.

Do not merge payment authorization, capture, refund, and settlement into a single aggregate metric since they represent distinct business steps.

## 5. Multi-Layered Dashboard Structure

Organize the dashboard following the flow from release overview to decision:

- Release overview.
- Stage and traffic control.
- Blast radius and cohort impact.
- Version comparison.
- Service and dependency health.
- Logs, traces, and deployment events.
- Decision to promote, hold, reduce exposure, or rollback.

### 5.1. Layer 1 — Release Overview

Show service, environment, release ID, version, strategy, stage, start time, configured/actual traffic shares, desired/available replicas, Pod Ready, restarts, SLO/error budget, guardrails, synthetic checks, latest decision, and owner. On-call engineers should grasp release status within seconds.

### 5.2. Layer 2 — Stage and Traffic Control

Show stage timeline, weighted routing, ring membership, feature flags, and configuration changes. Each stage needs status, observation duration, sample count, guardrails, and remaining prerequisites.

| Stage | Expected traffic | Actual traffic | Sample | Guardrails | Decision |
| --- | ---: | ---: | ---: | --- | --- |
| Internal | Internal cohort | 100% of cohort | 420 requests | Healthy | Completed |
| Canary 1% | 1% | 0.9% | 8,200 | Healthy | Completed |
| Canary 5% | 5% | 4.7% | 41,000 | Payment inconclusive | Hold |
| Canary 20% | 20% | — | — | Not started | Pending |

Numbers are illustrative. Distinguish request-based traffic share from user/tenant-based cohort share.

### 5.3. Layer 3 — Blast Radius and Cohort Impact

Show impact by region, cluster, route, tenant cohort, client version, dependency, and workload type. Display affected request/user/tenant counts where data sources allow, alongside per-group error rates and latency.

Dashboards must catch cases where aggregate metrics look healthy while an important slice fails—such as one region or payment method showing elevated error rates over baseline.

### 5.4. Layer 4 — Version Comparison

Compare N and N+1 across matching routes/cohorts/time windows: request rate, actual traffic share, 5xx, timeouts, p50/p95/p99, CPU/memory/throttling, DB/cache/queue, synthetic journeys, and business outcomes. Display sample counts and uncertainty states. Never compare a p99 built from dozens of requests against one built from tens of thousands without flagging low sample size.

### 5.5. Layer 5 — Dependency and Data Integrity

Track database connections/locks/query latency/replication lag; cache hits/misses/evictions/serialization errors; queue depth/oldest message age/consumer lag/retries/DLQ; identity/payment/object storage/external APIs; schema migrations/backfills/CDC watermarks/data mismatches.

Even a 1% Canary can create huge impact if it runs migrations, cache warmups, or heavy queries on shared dependencies.

### 5.6. Layer 6 — Detailed Investigation

From error/latency panels, drill down to logs, traces, Pod events, deployment events, and dependencies. Logs/traces should carry release ID, version, route, and correlation ID. Keep raw payloads and sensitive identifiers off dashboards.

## 6. Dashboards by Rollout Stage

### 6.1. Pre-Deploy — Baseline and Readiness

Establish a reference state for post-deploy comparison. Track SLO/error budget, request rate, error rate, p95/p99 by route/region, business outcome baselines, CPU/memory, connection pools, queue lag, dependency health, open incidents, synthetic journeys, data freshness, and scrape health.

Pre-deploy gate: dashboards/alerts operational; baseline spans relevant load cycles; no active incidents/migrations distorting baseline; rollback owner and runbook ready.

### 6.2. Deploy/Startup — Checking New Workloads

Watch pending Pods, scheduling failures, image pulls, startup duration, startup/readiness/liveness probe failures, CrashLoopBackOff, OOMKilled, restart rates, desired/current/available replicas, config/secret mounts, and application startup errors. Run synthetic smoke checks targeting the exact new version.

Do not promote simply because Deployment rollout reports complete. Verify routes, dependencies, and smoke tests after Pods turn Ready.

### 6.3. Small Canary — 1% or Restricted Cohort

Track v2 actual traffic share, request count, 5xx, timeouts, crashes, retries, p95/p99, critical business errors (wrong state, wrong amounts, duplicates), impact on v1 and shared dependencies, per-version synthetic journeys, and telemetry freshness.

At small sample sizes, a few events can inflate percentages; however, confirmed critical errors still trigger an immediate stop. Never treat "no errors seen" as proof to promote if v2 has not received adequate traffic.

### 6.4. Expanding Canary — 5%, 10%, 25%, 50%

Verify behavior as load and traffic mix grow. Track errors/latency by version, route, cohort, and region; v2 capacity and impact on v1; DB/cache/queue saturation; retry amplification/downstream quotas; business outcomes; and actual routing shares.

At this stage, catch nonlinear behaviors: spiking CPU, exhausted connection pools, rising queue lag, or climbing cache misses once traffic crosses thresholds.

### 6.5. Blue-Green Cutover

Before cutover, compare Blue and Green while verifying Green with smoke/synthetic traffic. After cutover, track actual traffic shift, lingering requests hitting Blue, session/connection draining, and dependencies.

Key panels: Blue/Green readiness and capacity; actual traffic share by pool; before/after cutover errors/latency; session affinity/long-lived connections/in-flight requests; data/schema compatibility; ability to shift traffic back to Blue.

Do not treat a successful route switch as proof of rollback readiness. Blue must remain running, sized with capacity, and able to read data written by Green if rollback is needed.

### 6.6. Rolling Update

Track old/new replicas, MaxSurge/MaxUnavailable, actual traffic by version, mixed-version errors, draining, readiness, Pod scheduling, and capacity while both versions run. Monitor DB schemas and event consumers since requests can hit both N and N+1.

### 6.7. Ring Deployment

Track ring membership, tenant/device/cluster counts per ring, actual versions, and per-cohort signals. When using Canary weighted routing inside a ring, display ring scope (which groups entered the release) separately from in-ring traffic weight (what share of that group's requests hit v2).

Never add ring share and traffic share as if they share a denominator. One ring might contain 10% of tenants yet generate 40% of total system requests.

### 6.8. Post-Rollout — Post-Deploy Observation

Continue watching across windows covering batches, queues, scheduled jobs, reconciliation, peak-hour errors/latency, data invariants, duplicates/refunds/business completion, legacy clients/workers, event replays, capacity/cost, and synthetic journeys.

Do not remove old versions or compatibility paths immediately once traffic shifts if rollback windows or legacy consumers remain active.

## 7. Designing Dashboards Around Blast Radius

Blast radius is the scope of components, users, or data potentially affected by a change or incident. Dashboards must reveal both direct scope and cascading effects.

### 7.1. Analysis Dimensions

| Dimension | Example | Faults detectable |
| --- | --- | --- |
| Region/zone | ap-southeast-1a, ap-southeast-1b | Regional network, DNS, capacity, or dependency issues |
| Cluster/namespace | prod-a, prod-b, checkout | Cluster-specific scheduling, config, or network policies |
| Service/dependency | checkout, orders, payments, Redis | Errors propagating across services/shared dependencies |
| Version/release | v41, v42 | Bugs isolated to the new release |
| Route/operation | login, create-order, refund | Errors concentrated on a single API/workflow |
| Tenant cohort/tier | internal, partner, enterprise | Config-dependent or customer-tier bugs |
| Client version/platform | mobile-old, web-current, Android/iOS | Client compatibility and platform-specific behavior |
| Data partition/type | shard, tenant partition, event schema | Scoped data divergence or migration bugs |
| Workload type | API, worker, CronJob, stream consumer | Isolated impact on background processing |

### 7.2. Direct vs. Indirect Blast Radius

- **Direct:** v2 Pods crash, v2 routes return 5xx, ring 1 tenants get wrong responses.
- **Indirect:** v2 runs heavy queries slowing the database, degrading v1 and tenants outside Canary.
- **Cumulative:** queue lag builds steadily, retry storms erupt, or connection pools exhaust over time.
- **Data-driven:** new migrations/events break old workers even while API requests succeed.

Dashboards should include a dependency map or dependency health table linked to the release. When shared dependencies degrade, true impact can vastly exceed the Canary percentage.

### 7.3. Component Impact Table

| Component | Shared? | Potential blast radius | Signals to track |
| --- | --- | --- | --- |
| v2 Pods | No | Requests routed to v2 | v2 errors, latency, restarts |
| Primary database | Yes | v1, v2, and workers | Lock waits, connections, query latency |
| Redis cache | Partially | Tenants sharing namespaces/pools | Hit rate, evictions, serialization errors |
| `order-events` queue | Yes | Multi-version producers/consumers | Lag, oldest age, retries, DLQ |
| Payment provider | Yes | Transactions across releases | Timeouts, declines, quotas, duplicates |
| Feature flag service | Yes | Multiple services/tenants | Evaluation errors, stale config, propagation delay |

Explicitly mark dependencies as shared or isolated. With shared dependencies, never interpret 1% exposure as a 1% blast radius.

## 8. Baselines and v1/v2 Comparison

### 8.1. Pre-Release Baseline

Choose a baseline window spanning normal load, peak hours, and relevant business cycles. Note other deploys/configs/incidents in that window. If the baseline includes anomalies or unusual campaigns, mark them and adjust comparison methods.

### 8.2. Concurrent Control

Whenever possible, compare v1 and v2 over the same time window and request types. This usually beats comparing live v2 against last week's v1 since load and dependencies may have shifted.

Ensure v1 and v2 receive comparable populations or stratify by route/cohort. If v2 sees only simple tenants while v1 sees complex ones, differences do not reflect version impact alone.

### 8.3. Defining Numerators and Denominators

Error ratio = failed requests / total eligible requests.

Checkout success = completed checkouts / valid started checkouts.

Do not mix client-canceled requests, health checks, synthetic transactions, and real user traffic if measuring user experience. Define exclusions upfront and apply them identically across v1 and v2.

### 8.4. Caution with p95/p99 and Small Samples

Percentiles need enough observations to stabilize. With only dozens of Canary requests, p99 nearly equals the maximum and swings wildly per request. Display sample counts and minimum sample warnings. Appropriate histogram buckets or slightly longer windows can help, provided windows do not stretch long enough to mask new errors.

## 9. PromQL Examples for Dashboards

The queries below are illustrative. Metric names and labels must match real instrumentation; verify counters, histograms, scrape health, and denominators before using as release gates.

### 9.1. Request Rate by Version

    sum by (version) (rate(http_requests_total{service="checkout-api",environment="production"}[5m]))

Shows how much traffic v1/v2 receive. If v2 has no series, do not read it as 0 errors; v2 may have zero traffic, unscraped metrics, or mismatched labels.

### 9.2. 5xx Ratio by Version

    sum by (version) (rate(http_requests_total{service="checkout-api",status=~"5.."}[5m])) / sum by (version) (rate(http_requests_total{service="checkout-api"}[5m]))

If the denominator is 0 or series are missing, panels should display No data/N/A. Never turn missing series into 0% error without confirming the version actually receives traffic.

### 9.3. p95 Latency by Version

    histogram_quantile(0.95, sum by (le, version) (rate(http_request_duration_seconds_bucket{service="checkout-api"}[5m])))

Histograms require matching buckets and units. Break down by route when cardinality permits and route labels are templates rather than URLs containing IDs.

### 9.4. Actual v2 Traffic Share

    sum(rate(http_requests_total{service="checkout-api",version="v42"}[5m])) / sum(rate(http_requests_total{service="checkout-api"}[5m]))

Measures the share of requests bearing the version label. If retries or synthetic requests increment the counter, decide whether to exclude them. Compare results against weighted route configs and cohort membership.

### 9.5. CPU by Pod/Version

    sum by (pod, version) (rate(container_cpu_usage_seconds_total{namespace="checkout",container!=""}[5m]))

To gauge saturation, compare against CPU limits/requests and check throttling; raw CPU usage alone does not reveal whether containers are throttled.

### 9.6. Pod Restarts

    sum by (pod, version) (increase(kube_pod_container_status_restarts_total{namespace="checkout"}[15m]))

Depends on kube-state-metrics and label mapping. Pair with Pod events, OOMKilled, and termination reasons to find causes.

### 9.7. Queue Lag

    max by (consumer_group, topic) (kafka_consumergroup_lag)

For non-Kafka queues, metrics may be queue depth, oldest message age, or unacked count. Never substitute depth for oldest age: a queue with few messages can still breach SLAs if one old message stays stuck.

## 10. Alerts and Release Gates

Operational alerts and rollout gates overlap yet serve distinct purposes:

- **Alert:** notifies on-call engineers of conditions needing investigation or action.
- **Release gate:** conditions governing whether exposure can expand or a release can complete.

An alert might not demand immediate rollback; a release gate may hold due to insufficient data even when no alert fires. Keep both purposes explicit.

### 10.1. Recommended Alert Categories

| Category | Example conditions | Scope |
| --- | --- | --- |
| Critical business | Wrong amounts, duplicate charges, wrong permissions | Halt rollout immediately per runbook |
| Service reliability | 5xx/timeouts exceed threshold over sufficient sample window | Service/version/route |
| Latency/SLO | Sustained p95/p99 SLO breach | Version/route/region |
| Capacity | CPU throttling, memory/OOM, DB pool saturation | Pod/service/dependency |
| Queue/background | Rising oldest message age, lag, DLQ, or retries | Topic/consumer group |
| Data integrity | Mismatches, failed migrations, CDC apply errors | Table/partition/release |
| Telemetry quality | Scrape down, stale data, missing series | Monitor/target/metric pipeline |
| Rollout stalled | Pods not Ready, traffic not shifting, stage overdue | Deployment/release |

### 10.2. Promote/Hold/Rollback Matrix

| Condition | Decision |
| --- | --- |
| Valid data, sufficient samples, guardrails met, outcomes met | Safe to promote per plan |
| Critical guardrail reliably breached | Halt expansion; rollback/reduce exposure per runbook |
| Missing or stale metrics | Hold; repair telemetry and re-evaluate |
| Insufficient samples | Hold within defined limits, gather more data |
| Conflicting metrics | Hold and slice by cohort/dependency |
| Target indicator down while guardrails hold | Hold/product review; do not auto-assume release bug |
| v2 healthy while v1/shared dependency degrades | Investigate blast radius; do not promote solely on v2 |

Confirmed critical signals never wait for minimum samples. Duplicate charges or authorization leaks justify immediate stops.

### 10.3. Data Quality States

Dashboards must explicitly distinguish:

- **No data:** no series or no samples.
- **Stale:** data exceeds allowed freshness age.
- **Invalid:** invalid labels/queries/schemas or failing exporters.
- **Insufficient sample:** data exists but falls short of evaluation minimums.
- **Healthy/Unhealthy:** valid only when data is valid and evaluation criteria are met.

Never paint a panel green simply because a query returns 0 or no alerts fired. Missing telemetry is an actionable fault.

## 11. Dashboards by Deployment Strategy

### 11.1. Recreate

Recreate stops the old version before starting the new version per configuration. Dashboards focus on zero-replica duration, synthetic downtime, startup duration, readiness, config errors, queue backlogs/rejected requests, and recovery time if rollout fails. If the app depends on migrations, verify schema compatibility before restarting the full workload.

### 11.2. Rolling Update

Display old/new replicas, MaxSurge/MaxUnavailable, actual traffic by version, mixed-version errors, draining, readiness, Pod scheduling, and capacity while both versions run. Monitor DB schemas and event consumers since requests can reach both N and N+1.

### 11.3. Blue-Green

Display Blue/Green health, parallel capacity, traffic cutover, session draining, dependencies, and ability to fall back to Blue. Post-cutover, verify actual traffic and drain completion for old sessions/connections. Blue must stay running, sized with capacity, and able to read Green's written data if rollback is required.

### 11.4. Canary

Display configured/actual traffic weights, request counts, version comparisons, guardrails, and sample sufficiency. Dashboards must support rapid pause/rollback and separate v2 bugs from shared dependency faults.

### 11.5. Ring

Display membership and status per ring while separating user/tenant percentages from request percentages. Add per-ring panels or cohort drilldown tables. Avoid collapsing all rings into a single aggregate that hides failing cohorts.

## 12. Stage Evaluation Workflow Using Dashboards

When evaluating a Canary/Ring/Blue-Green stage:

1. **Verify release context:** service, release ID, image digest, stage, config, and traffic weight.
2. **Verify actual routing:** which versions receive requests, which cohorts are targeted, and whether observed shares match.
3. **Verify telemetry:** freshness, scrapes, labels, denominators, sample counts, and missing series.
4. **Read guardrails:** reliability, latency, saturation, data integrity, and dependencies.
5. **Read blast radius:** routes, regions, tenant cohorts, v1/v2, and shared components.
6. **Check business outcomes:** primary metrics and business invariants.
7. **Investigate discrepancies:** use logs, traces, Pod events, queries, and deployment annotations.
8. **Make a decision:** promote, hold, reduce exposure, or rollback per pre-defined criteria.
9. **Record evidence:** samples, window, metrics, thresholds, owner, and next review time.

Never increase traffic merely to generate more samples if guardrails are degrading or telemetry is missing. Increasing exposure increases risk; only expand when safety conditions are met.

## 13. Designing Noise-Free Alerts

### 13.1. Group Panels by Decision Flow

Order panels in the sequence on-call engineers read them: release context → routing → guardrails → blast radius → dependencies → business outcomes → data quality. Do not group by metric name or datasource, forcing viewers to piece together the story manually.

### 13.2. Reducing Noise and Alert Fatigue

- Deduplicate alerts sharing a single incident/dependency where possible.
- Use `for`/consecutive-failure thresholds for noisy signals, without delaying confirmed critical signals.
- Separate symptom alerts (checkout failures) from cause alerts (DB saturation).
- Attach runbook links and owners to actionable alerts.
- Do not page on isolated single Pod restarts if availability is unaffected; track rates and trends.
- Alert on SLOs/error budgets and impact rather than static CPU thresholds alone.

### 13.3. Separating Symptoms from Causes

Rising checkout 5xx is a symptom. Rising DB connection waits, exhausted pools, or payment provider timeouts may be causes. Dashboards should link them via traces/service dependencies on shared timelines. Do not infer causation merely because two metrics rise together; inspect request-level evidence.

## 14. Example Checkout Dashboard Analysis

Suppose `checkout-api` deploys v42 via Canary:

| Metric | v41 | v42 | Threshold or baseline |
| --- | ---: | ---: | --- |
| Actual request share | 95.2% | 4.8% | Canary stage 5% |
| Request count | 80,000 | 4,100 | Minimum sample 3,000 |
| HTTP 5xx | 0.3% | 0.4% | Guardrail below 1% |
| p99 latency | 510 ms | 820 ms | SLO below 700 ms |
| Checkout success | 98.7% | 97.9% | Drop no more than 1 percentage point |
| DB connection wait | 15 ms | 88 ms | Warning from 80 ms |
| Queue oldest age | 18s | 42s | SLA below 60s |
| Telemetry freshness | 20s | 20s | Maximum 60s |

Sample count and freshness pass. HTTP 5xx has not breached threshold, yet p99 breaches SLO and DB connection wait crosses warning. Checkout success dropped 0.8 percentage points—still within limits, though needing watching. Do not promote immediately just because error rate is low. Hold the stage, investigate queries/connection pools, trace slow requests, and check impact on v1. If p99/DB are pre-defined hard guardrails, reduce exposure or rollback per runbook.

The dashboard needs drill-downs on v42 p99 by route/region; DB wait by connection pool/query/caller; traces showing whether v2 adds dependencies or retries; v1 errors/latency to see if shared dependencies suffer; and queue age by consumer group/event type.

## 15. Lab: Designing a Dashboard for Canary and Blast Radius

A SaaS platform deploys `orders-api` v42 via 5% Canary. The system spans three regions, 80 tenants, a shared database, Redis cache, and an `order-events` queue. After 10 minutes, the dashboard shows:

| Indicator | v41 | v42 | Notes |
| --- | ---: | ---: | --- |
| Actual request share | 95.1% | 4.9% | Close to 5% config |
| 5xx | 0.2% | 0.3% | Below 1% threshold |
| p95 latency | 240 ms | 310 ms | SLO below 350 ms |
| DB lock wait | 12 ms | 95 ms | Warning from 80 ms |
| Redis serialization errors | 0 | 17 | Occurs only in tenant cohort B |
| Queue oldest message age | 22s | 70s | SLA below 60s |
| Sample count | 60,000 | 3,100 | Minimum 3,000 |
| Telemetry freshness | 25s | 25s | Valid |

Perform the following:

1. Design dashboard layers for release overview, stage, version comparison, and blast radius.
2. Explain why aggregate 5xx and p95 are insufficient to promote.
3. Drill down into Redis errors by tenant cohort, route, and version.
4. Analyze how DB lock wait and queue oldest age may relate.
5. Determine whether v1/non-Canary tenants could be impacted.
6. Decide promote, hold, reduce exposure, or rollback.
7. List logs/traces/metrics to collect to identify root cause.
8. Propose alerts and an evidence record for this stage.

### Reference Handling Approach

Do not promote. Sample count and telemetry freshness pass for available metrics, yet Redis serialization errors cluster in cohort B and queue oldest age breaches SLA. DB lock wait also crosses warning, potentially impacting non-Canary tenants via the shared database. Hold the stage, halt traffic increases, and pinpoint the failing tenant/route/cache key format. Check whether v1 can read caches written by v2, whether cache namespaces are shared, and whether serialization errors trigger retries or queue backlogs.

If faults corrupt data or degrade v1, reduce exposure or rollback v42 per runbook. Even if cache namespaces can be isolated with no side effects, resolve the blocker before promoting. Dashboards need panels broken down by `tenant_cohort`, `version`, `route`, `region`, Redis error class, DB lock wait, and queue age. Use traces to link v42 requests with cache/DB operations and enqueued events.

## 16. Checklist Before Using Dashboards as Release Gates

### Context and Dimensions

- [ ] Includes release ID, version/image digest, strategy, stage, and deployment annotations.
- [ ] Includes required service, environment, region, cluster, route, and cohort dimensions.
- [ ] Metric labels exclude request/user/order IDs and sensitive data.
- [ ] Configured and actual traffic shares are displayed separately.

### Metrics and Baselines

- [ ] Rate, errors, latency, and saturation are tracked by version.
- [ ] Business outcomes and critical invariants are included.
- [ ] Shared dependencies such as DB, cache, queues, and external providers are covered.
- [ ] Appropriate baseline/control and sample counts are present.
- [ ] Freshness, scrape health, missing series, and No data states are visible.

### Blast Radius and Decisions

- [ ] Supports drill-down by region, route, cohort, version, and dependency.
- [ ] Tracks both v1 and v2 during overlap periods.
- [ ] Alerts exist for critical business, SLO, capacity, data, and telemetry failures.
- [ ] Promote/hold/reduce/rollback criteria are pre-defined.
- [ ] Owner, runbook, and evidence record exist for decisions.
- [ ] Post-deployment dashboard covers batch/queue/legacy client cycles as needed.

## 17. Key Operational Principles

Deployment dashboards must simultaneously reflect rollout stage, actual serving version, and blast radius. Start from release overview, then drill down by stage, cohort, region, route, and dependency. Combine golden signals, business outcomes, data integrity, and telemetry quality; display sample counts alongside No data states to prevent false conclusions.

A small Canary does not imply a small blast radius when databases, caches, queues, or providers are shared. Rolling Updates require observing mixed-version traffic; Blue-Green requires watching cutover and fallback readiness; Ring deployments require separating membership from traffic weights. Promote only when data is valid, guardrails hold, key cohorts are not masked by aggregate metrics, and operators can act via runbooks.
