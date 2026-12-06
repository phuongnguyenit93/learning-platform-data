# Building Dashboards for Health and Critical Business Journeys

A good operational dashboard must help on-call engineers quickly answer two questions: is the service serving users normally, and if there is an issue, which business flow is impacted? CPU, memory, request rate, or pod status describe only part of the technical state. A system may have low CPU and all pods Ready while users still cannot complete payments because a dependency is failing, a processing step is stuck, or data is out of sync.

Within **DevOps Reliability Operations – Operational Readiness**, dashboards must connect technical health to business outcomes. Teams build dashboards to detect degradation, determine impact scope, investigate root causes, and verify recovery. Charts must be grounded in SLIs/SLOs, user journeys, telemetry with clear provenance, and runbooks that on-call engineers can act upon.

## What Must an Operational Dashboard Answer?

A dashboard is not merely a collection of charts. Every dashboard needs an intended audience, decisions to support, and next actions when data becomes anomalous.

| Question | Required Information | Supported Decision |
|---|---|---|
| Is the service serving traffic? | Availability, request success rate, latency, traffic | Confirm an active incident and severity of impact |
| Are users completing business actions? | Success rate, conversion, completed transactions, dropped steps | Identify broken business flows even when infra looks healthy |
| Where did degradation begin? | Dependency latency/errors, traces, queue age, database and network signals | Isolate the failing component |
| Is the condition breaching SLO? | Windowed SLI, error budget, and burn rate | Prioritize response and control releases |
| Is there enough serving capacity? | Saturation, backlog, capacity headroom, and growth trends | Shed load, scale out, or adjust workloads |
| After a change, has the service recovered? | Release annotations, health checks, business synthetic checks | Continue rollout, halt rollout, or roll back |

A useful dashboard guides viewers from high-level overview signals to detailed evidence. On-call engineers should not have to open dozens of unrelated charts just to know which service is impacting users.

## Distinguish Technical Health and Business Health

### Technical Health

Technical health reflects how well system components handle load and communicate with each other. Common signals include:

- Request rate or throughput.
- Error rate, timeouts, connection resets, and retries.
- Latency percentiles p50, p95, p99.
- CPU, memory, disk I/O, network, and connection pools.
- Healthy instance/pod counts, restarts, evictions, and readiness.
- Queue depth, oldest message age, and consumer lag.
- Database connections, query latency, locks, and replication lag.
- Dependency health, circuit breaker states, and external provider responses.

These signals help explain how the system handles load and which component shows signs of degradation. However, a single resource metric cannot represent user experience. High CPU may be a normal batch run; low CPU may appear when requests are blocked on an unresponsive dependency.

### Business Health

Business health indicates whether users are accomplishing their goals. Examples:

- Order creation success rate out of total valid requests.
- Confirmed payment rate out of submitted payment intents.
- Time from order acceptance until the order transitions to processing.
- Number of transactions stuck in a pending state past the deadline.
- Upload completion rate and number of files inaccessible after upload.
- Login success rate, distinguishing user errors from system errors.
- Count of unprocessed business messages and age of the oldest message.
- Reconciliation match rate between source and target systems.

A business metric must clearly define the start event, end event, denominator, exclusion criteria, and final state. For instance, "payment success rate" must specify whether it is measured over valid payment intents, payment attempts, or orders; changing denominators across dashboards causes viewers to misread trends.

### Combine Both Perspectives

Health dashboards should place user outcomes alongside relevant technical signals. When order completion rates drop, on-call can immediately inspect payment provider latency, 429/5xx counts, connection pools, and queue backlogs. This layout answers both "where is it broken?" and "how are users impacted?".

## Select Critical Business Journeys

A business journey is the sequence of steps users or systems must complete to achieve a meaningful outcome. Do not track every product event equally. Prioritize journeys with direct impact on revenue, data, regulatory obligations, core experience, or service commitments.

Example ordering journey:

~~~mermaid
flowchart TD
    A[User starts checkout] --> B[Validate cart]
    B --> C[Reserve inventory]
    C --> D[Create payment intent]
    D --> E[Confirm payment]
    E --> F[Order creation completed]
    F --> G[Send confirmation to user]
~~~

For each step, define:

- Step name and stable event identifier.
- Start, success, failure, and valid cancellation conditions.
- Owner of the handling component.
- Mandatory dependencies and optional dependencies.
- Expected completion time.
- How the step links to requests, traces, or business transactions.
- How stuck states or indeterminate outcomes are detected.

Journeys must reflect the actual workflow. If a step runs asynchronously, do not treat enqueuing a message as business completion if users only receive results after a consumer finishes processing. Distinguish "accepted", "in progress", and "completed".

## Build SLIs for Health and Journeys

A Service Level Indicator (SLI) measures actual service levels under a specific definition. SLIs should be chosen from the user or consumer perspective, then linked to technical signals to aid investigation.

### Availability and Success Rate

For an API, one can define:

~~~text
Success rate =
  count of valid requests completed successfully
  / total count of valid requests recorded
~~~

Clearly specify which errors fall under the service's responsibility. For example, requests rejected due to invalid input may not be platform availability failures; valid requests failing due to databases or dependencies likely count as service errors. Do not exclude too many status codes just to keep dashboards green.

### Latency

Latency must be measured at the boundary perceived by users or consumers. For synchronous APIs, measure from request receipt to response return. For asynchronous tasks, measure both queue wait time and processing time.

Do not rely solely on averages. A small set of very slow requests can severely impact a user cohort while being masked by the mean. Track p50, p95, and p99, segmented by meaningful endpoints or business groups.

### Freshness and Completion Time

For asynchronous data synchronization, measure the time from when a change is accepted at the source until it is readable or usable at the destination. For workflows, measure time from start event to completion state. These indicators reflect quality that raw request rates cannot show.

### Per-Step and End-to-End SLIs

A multi-step journey can have a lower overall success rate than any individual step. If each step has an independent 99.5% completion probability and there are six mandatory steps, overall journey completion probability is approximately \(0.995^6\), or around 97.0%. In practice, failures can be correlated, so measure end-to-end directly rather than only multiplying step rates.

Track:

- Success rate of each step.
- End-to-end journey completion rate.
- Drop-off between steps.
- End-to-end completion duration.
- Count of transactions pending or stuck beyond threshold.
- Retry, duplicate, and compensation rates.

## Design SLOs and Error Budgets for Dashboards

A Service Level Objective (SLO) specifies the target for an SLI over a time window. Illustrative examples:

| SLI | Illustrative SLO | Window |
|---|---:|---|
| API checkout success rate | 99.9% | 30 days |
| Checkout latency p95 | Below 800 ms | 30 days |
| Order completion freshness | 99% completed within 2 minutes | 7 days |
| Payment status freshness | 99.9% updated within 30 seconds | 30 days |

The targets above are examples only; service owners and business owners must agree on them based on user expectations, system capability, and operational cost. Do not set SLOs merely because a monitoring tool has default thresholds.

Dashboards must show:

- Current SLI value and trend over the appropriate window.
- SLO target and margin to target.
- Remaining or consumed error budget.
- Burn rate—the speed of error budget consumption relative to the allowed rate.
- Breakdowns by endpoint, region, or critical flow where meaningful.

An SLI may be meeting its target over a long window while experiencing a severe degradation right now. Burn-rate alerts detect faster-than-normal budget consumption. Dashboards should distinguish instantaneous state from long-window SLO state to avoid misinterpretation.

## Tiered Dashboard Layout

Do not put every metric onto one screen. Organize dashboards in tiers, each serving a specific class of questions.

### Tier 1: Service Overview

This is the first screen for on-call and service owners. It should include:

- Overall status and data freshness timestamp.
- Availability/success rate and p95/p99 latency.
- Current traffic versus baseline.
- Error budget and burn rate for key SLOs.
- Completion rate of primary business journeys.
- Active alerts and ongoing incidents.
- Most recent deployment/release annotations.
- Links to dependency dashboards, runbooks, and trace explorers.

The overview must surface abnormalities without requiring viewers to read every chart. Color indicators are visual aids only; always include numbers, timestamps, and definitions so green colors do not create a false sense of security.

### Tier 2: Business Journey

Each critical journey should have its own dashboard with:

- Started, completed, failed, and canceled transaction counts.
- Conversion rates across each step.
- Step-by-step and end-to-end latency or completion time.
- Pending/stuck counts and age of the oldest transaction.
- Segmentation by channel, region, or transaction type where meaningful.
- Clear separation between business errors and technical errors.
- Links to specific traces or business transactions for investigation.

This dashboard helps business owners and incident commanders understand impact without having to interpret infrastructure metrics.

### Tier 3: Service Internals

When the overview signals an issue, engineering and SRE teams need to drill down:

- Request rate, error rate, and latency by endpoint.
- Thread/worker pools, queue depth, and concurrency.
- CPU, memory, garbage collection, and restarts.
- Database query latency, connection pools, locks, and replication.
- Dependency requests, timeouts, retries, and circuit breakers.
- Network, DNS, TLS, and load balancer health.
- Logs and traces associated with errors.

### Tier 4: Infrastructure and Dependencies

This dashboard serves platform/network/database owners:

- Node/VM/pod health and capacity.
- Disk/inode, IOPS, throughput, and storage latency.
- Network packet loss, bandwidth, and connection tracking.
- Cluster quorum, replica health, and replication lag.
- Managed service quotas, provider errors, and maintenance events.
- Backup status and recoverability where applicable.

Each tier needs clear navigation links. Do not duplicate the same chart across places with differing definitions; use the same metric source or explicitly document differences.

## Choose the Right Chart for the Question

| Chart Type | When to Use | Notes |
|---|---|---|
| Time series | Trends for latency, traffic, errors, saturation | Keep units and time windows explicit |
| Single stat / scorecard | Current value, remaining SLO, backlog | Always include timestamp and threshold |
| Heatmap | Distribution of latency or request sizes | Good for seeing distribution tails and shifts over time |
| Histogram/percentile | p50/p95/p99 and latency distributions | Buckets must fit the SLO |
| Funnel | Drop-off across business steps | Denominator must be consistent across steps |
| Stacked area/bar | Error or traffic breakdown by group | Avoid too many series cluttering readability |
| Table | Top failing endpoints, dependencies, or transactions | Use for drill-down; limit rows and include detail links |
| State timeline | States of deployments, circuit breakers, replicas, or jobs | Must include event annotations and state source |

Never use gauges or red/green colors in place of SLI definitions. An 80% CPU gauge does not mean the service is about to fail; inspect CPU throttling, latency, queues, and headroom in load context. Every chart must serve a specific question.

## Connect Metrics, Logs, and Traces

Overview dashboards show where to investigate; metrics, logs, and traces supply evidence to understand root causes.

### Metrics

Metrics are time-aggregated values such as request counts, error counts, latency histograms, queue depth, and CPU utilization. They suit dashboards, alerts, and trends. Metric labels should have bounded value sets, such as service, environment, region, endpoint template, or status class.

Do not put user ID, email, order ID, request ID, or arbitrary high-volume values into metric labels. High cardinality increases storage and query costs and can even bring down the telemetry system. Use traces/logs to look up specific identifiers.

### Logs

Logs record contextual events. Structured logs should contain timestamp, severity, service, environment, operation, outcome, and correlation/trace ID where applicable. Do not log access tokens, passwords, payment data, or sensitive contents just for investigative convenience.

Dashboards can show log counts by severity or link to log queries pre-filtered by service, time, and trace ID. Logs must use consistent timestamps and have retention aligned with investigative needs.

### Distributed Traces

Traces show a request or business transaction crossing multiple services as spans. They help identify slow dependencies, retries, queue waits, and failing processing segments.

Propagate trace context across HTTP, message brokers, and asynchronous boundaries using the chosen instrumentation standard. For a business journey, attach a protected business transaction reference or pseudonymous ID to spans to link steps without exposing personal data.

### Correlating the Three Telemetry Types

A useful investigation flow:

~~~text
Dashboard shows checkout success rate dropping
             |
             v
Drill down to payment authorization step
             |
             v
Metrics show provider timeouts increasing
             |
             v
Trace points to provider call span taking 4 seconds
             |
             v
Logs with same trace ID show HTTP 504
             |
             v
Runbook checks provider, retry budget, and circuit breaker
~~~

Linkage must be tested in practice. A trace ID logged when the trace is not stored, or dashboard links using the wrong time range, will slow down investigation.

## Standardize Metrics and Business Definitions

Dashboards are trustworthy only when metrics share consistent definitions across applications, monitoring, and data consumers.

For each metric, document:

- Clear name and description.
- Unit: requests/second, milliseconds, bytes, percentage, transaction count...
- Metric type: counter, gauge, histogram, or derived metric.
- Source and instrumentation version.
- Allowed labels/dimensions.
- Formula, denominator, and exclusion criteria.
- Owner and consuming dashboards.
- Retention, sampling, and accuracy limitations if any.

Example business metrics:

~~~text
order_checkout_started_total
order_checkout_completed_total
order_checkout_failed_total
order_checkout_pending
order_checkout_completion_duration_seconds
payment_authorization_errors_total
~~~

Metric names are examples only. Align semantics across services and avoid defining identical names with different meanings. Counters should increase monotonically within a process lifecycle and handle resets on process restarts. Gauges reflect point-in-time state. Histograms support latency distribution analysis.

### SLI Query Examples

With Prometheus, a conceptual query for HTTP 5xx error ratio:

~~~promql
sum(rate(http_server_requests_total{service="orders-api",status=~"5.."}[5m]))
/
sum(rate(http_server_requests_total{service="orders-api"}[5m]))
~~~

This is the 5xx ratio across all requests recorded by the metric, not necessarily the official SLI. Health checks or requests outside the user-facing contract must be excluded per agreed definitions. If total requests equal 0, queries must handle zero-traffic cases to avoid displaying misleading values.

Example p95 latency query from a histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_server_request_duration_seconds_bucket{
      service="orders-api"
    }[5m])
  )
)
~~~

Metric names and labels depend on instrumentation. Verify units, buckets, and aggregations before using them for SLOs. Never add or average per-instance percentiles to obtain a system-wide percentile; aggregate histogram buckets first, then compute the quantile over the merged set.

## Track Journeys Using Events and Funnels

To build business dashboards, applications must emit consistent events for business steps. An event should include:

- Event name and schema version.
- Event timestamp and ingest time.
- Non-sensitive or pseudonymized business transaction ID.
- Step name, outcome, and reason code.
- Service/producer and environment.
- Correlation/trace context if available.
- Permitted segmentation attributes.

Example:

~~~json
{
  "event_name": "checkout_step_completed",
  "schema_version": 1,
  "transaction_ref": "txn_7f3a",
  "step": "payment_authorization",
  "outcome": "success",
  "event_time": "2026-12-01T10:15:30Z",
  "service": "orders-api",
  "environment": "production"
}
~~~

This is an illustrative example. Do not put names, emails, card numbers, addresses, or sensitive payloads into events solely to slice dashboards. Transaction references must be governed under data policies and never used as high-cardinality metric labels.

Funnels must handle cases such as:

- Users validly canceling before completion.
- Retried steps or duplicate events.
- Out-of-order events due to asynchronous processing.
- Abandoned transactions with no completion event.
- Delayed or dropped events in the telemetry pipeline.

If you merely count start and end events in the same time window, transactions started near the end of the window may not have completed yet, artificially depressing conversion. Cohort by start time and allow sufficient completion time, or measure current transaction state.

## Freshness, Missing Data, and Telemetry Quality

Dashboards can display stale values without viewers realizing it. Every dashboard should indicate:

- Timestamp of the newest data.
- Scrape/ingest delay.
- Percentage of missing series or events if measurable.
- Sampling rate for traces.
- Telemetry pipeline status and exporter/collector errors.
- Viewed timezone and time window.

Missing metrics do not mean the system is healthy. If exporters stop, collectors lose connectivity, or event pipelines back up, dashboards may go blank while the service suffers an incident. Monitor the observability system itself—for instance, via heartbeats or alerts when telemetry stops updating.

For critical metrics, create independent synthetic checks or heartbeats from a separate source to detect blind spots. When data is stale or unreliable, dashboards should display an unknown/stale status rather than green.

## Design Alerts Tied to Dashboards and Actions

Dashboards support investigation; alerts notify responsible people when action is required. Do not page on every metric crossing an arbitrary threshold.

Alerts can be based on:

- SLO burn rate or error budget consumption.
- Abnormal drops in business completion rate.
- Pending/stuck transactions exceeding thresholds.
- Queue oldest message age exceeding targets.
- Sustained dependency timeouts or error increases.
- Replication lag exceeding freshness objectives or RPO.
- Low capacity headroom accompanied by saturation signs.
- Telemetry pipeline failing to update.

Every alert should include:

- Clear name, service, and environment.
- Trigger condition, evaluation window, and severity.
- Potential user/business impact.
- Dashboard link with matching time range and filters.
- Runbook link, owner, and escalation path.
- Resolve or recovery verification condition.

Example alert definition:

~~~yaml
alert:
  name: CheckoutCompletionRateLow
  service: orders-api
  severity: page
  condition: checkout_completion_rate < 0.97
  for: 10m
  impact: "Users cannot complete checkout"
  dashboard: "service-overview/checkout-journey"
  runbook: "runbooks/checkout-degraded"
  owner: "orders-oncall"
~~~

Thresholds and durations in the example are not defaults. Production alerts must be based on baselines, SLOs, and impact. For ratios, require a minimum sample size or traffic condition to avoid alerting from a handful of requests. Distinguish immediate paging alerts from ticket/warning alerts suitable for business hours.

## Avoid Misleading Dashboards

Common design mistakes:

- **Too many charts:** on-call cannot spot key signals.
- **No metric definitions:** identical names with differing denominators or units.
- **Showing only averages:** hides tail latency.
- **Using CPU as an availability proxy:** misses business and dependency failures.
- **Omitting traffic:** high error rates from a few requests look like widespread outages, or zero traffic is mistaken for health.
- **Funnels ignoring late/duplicate events:** conversion gets miscalculated.
- **Not showing data timestamps:** stale metrics look like current state.
- **Excessive cardinality:** dashboards and metrics systems become slow or expensive.
- **Exposing personal data:** labels, logs, or events contain sensitive information.
- **Missing runbook links:** on-call spots anomalies without knowing the next step.
- **Not checking dashboards after changes:** releases rename metrics or schemas, leaving empty charts.
- **Not monitoring telemetry:** dashboards lose data without alerting anyone.

Every panel needs a title describing what is measured, units, time window, data source, and threshold if applicable. If a chart supports no specific decision or investigation, consider removing it.

## Dashboard Creation Process

### Step 1: Identify Viewers and Decisions

Distinguish needs of on-call, service owners, business owners, platform teams, and incident commanders. Not everyone needs the same level of detail. Overviews should enable rapid decisions; deep-dive dashboards support investigation.

### Step 2: Select Critical Business Journeys

Map the start, mandatory steps, success outcomes, failures, and valid cancellations. Identify owners, dependencies, and criticality of each step.

### Step 3: Define SLIs/SLOs

Select appropriate availability, latency, completion, freshness, or correctness indicators. Write formulas, denominators, windows, exclusion criteria, and targets. Identify the authoritative metric source.

### Step 4: Inventory Telemetry

Verify whether metrics, logs, traces, business events, synthetic checks, and release annotations exist. Add instrumentation for missing critical steps. Check cardinality, sampling, privacy, and retention.

### Step 5: Design Tiered Layout

Put overview and business journeys at the top; followed by service internals, infrastructure, and dependencies. Create drill-down links with matching filters and corresponding runbooks.

### Step 6: Verify Numbers

Cross-check metrics against logs, business data, or source queries. Run test scenarios for success, failure, timeouts, duplicates, and late events to validate funnels and success rates. Verify timezones, units, denominators, and freshness.

### Step 7: Test Alerts and Runbooks

Trigger threshold breaches in test environments or using simulated data. Confirm alerts reach the right owner, dashboard links open with correct filters, and runbooks are executable. Measure time from detection until on-call identifies impact.

### Step 8: Operationalize and Maintain

Document owners, versions, metric sources, and review schedules. Review after releases changing instrumentation, after incidents, and when business journeys change.

## Example: Dashboard for a Checkout Journey

An e-commerce service has a checkout flow comprising cart validation, inventory reservation, payment authorization, and order creation. The team builds a four-tier dashboard set:

| Panel | Metrics | Purpose |
|---|---|---|
| Checkout overview | Started, completed, failed, completion rate | Know transaction counts and overall outcome |
| Step funnel | Success/drop-off across validate, reserve, authorize, create | Find which step shows rising failure rate |
| End-to-end latency | p50/p95/p99 from start to order confirmed | Measure user experience |
| Pending transactions | Count and oldest age by state | Detect stuck transactions |
| Payment dependency | Timeouts, 429/5xx, latency, retries, circuit state | Assess payment provider |
| Inventory dependency | Reserve failures, latency, and lock contention | Detect inventory issues |
| Service saturation | Worker pool, database pool, CPU, and queues | Identify capacity limits |
| SLO and release | Error budget, burn rate, and deployment annotations | Correlate degradation with recent changes |

During a release, completion rate drops from the 98.8% baseline to 91%. The overview shows traffic is normal, yet the funnel captures drop-off concentrated at payment authorization. The dependency dashboard shows rising HTTP 429s and high retry counts; traces confirm wait times at the payment provider rose. On-call opens the runbook to inspect quotas, `Retry-After`, retry budgets, and circuit breakers. The incident commander can communicate that most users can still browse carts, while checkout payments are impacted.

After reducing concurrency per policy and shifting a portion of traffic under an approved mitigation plan, completion rate recovers. The dashboard records the release annotation, mitigation timestamps, and when the SLI returns to target. This data is saved as evidence in the incident review and ORR.

## Evidence Required in the Operational Readiness Review

Reviewers should verify:

- List of critical business journeys and their owners.
- Step diagrams, start/end events, failure criteria, and valid cancellations.
- SLI/SLO definitions, formulas, denominators, windows, and error budgets.
- Overview, business journey, service internals, and infrastructure/dependency dashboards.
- Metrics, logs, traces, and business events correlated via correlation context.
- Tracking for freshness, missing telemetry, sampling, and observability pipeline status.
- Dashboards displaying traffic, errors, latency, saturation, and business completion.
- Alerts with owners, severities, impacts, dashboard links, runbooks, and escalations.
- Funnel testing with duplicates, late events, cancellations, and missing events.
- Testing of synthetic journeys and dependency degradation scenarios.
- Privacy, retention, metric cardinality, and dashboard access policies.
- Drill results: on-call can identify impact and locate runbooks within target time.
- Remaining risks, responsible owners, and remediation deadlines.

If dashboards only show CPU, memory, and pod counts without showing whether users are completing business actions, observability is insufficient for handoff. If business events are unreliable, SLIs can create misleadingly positive or negative impressions. ORR must explicitly record gaps and prerequisites for completion.

## Maintain Dashboards After Go-Live

Dashboards must be treated as part of the operational product. Service owners are accountable for journeys and SLIs/SLOs; engineering teams maintain instrumentation, event schemas, and trace context; SRE/operations maintain dashboards, alerts, error budgets, and runbooks; platform teams manage collectors, storage, and access permissions; business owners validate business outcome definitions.

Review dashboards when adding endpoints, changing workflows, adding dependencies, modifying event schemas, changing regions, switching metrics systems, or updating SLOs. After every incident, identify which panels helped detection and which were missing. After releases, verify metrics were not dropped due to label or instrumentation renames. Periodically prune obsolete panels, broken links, and unowned alerts.

Building dashboards for health and critical business journeys enables teams to see both system status and user outcomes. When dashboards have clear SLI/SLO definitions, correlated telemetry, fresh data, and alerts linked to concrete runbooks and owners, teams can detect degradation early, investigate rapidly, and make evidence-based operational decisions in the Operational Readiness Review.
