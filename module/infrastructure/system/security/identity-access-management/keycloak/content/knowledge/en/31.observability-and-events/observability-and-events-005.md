# Metrics for Load, Latency, Errors, and Dependencies

## Objectives and Scope

A dashboard showing only CPU and pod counts cannot answer whether users are logging in accurately and fast enough. Keycloak may still be running while requests wait long on the database, an external IdP returns errors, or token refreshes spike sharply. Conversely, rising login errors do not necessarily mean the server is broken: users may be typing wrong passwords or a client may be sending invalid requests.

To observe an identity platform, connect four signal groups: **incoming load**, **processing time**, **outcomes/errors**, and **dependency health**. Metrics reveal magnitude and trends; logs, events, traces, and external probes explain root causes.

After this lesson, you can:

- Choose load, latency, and error measurements with the right scope.
- Read counters, gauges, and histograms without confusing cumulative totals with rates.
- Write illustrative PromQL queries for HTTP and user-event metrics.
- Distinguish latency inside Keycloak from end-to-end completion time of a login flow.
- Cross-check database, cache, proxy, LDAP, and external IdPs before tuning resources.
- Design dashboards/alerts that handle missing data and control cardinality.

This content belongs to the **Observability and Events** chapter, applying to Keycloak as a centralized identity platform with OIDC/SAML, users, roles/groups, MFA, federation, and multiple tenants. It focuses on shared service and infrastructure signals, independent of application languages/frameworks.

## 1. Start with Operational Questions

### 1.1. Four Signal Groups

| Group | Question | Examples to observe |
|---|---|---|
| Load | How much work is the system receiving and holding? | Requests/sec, active requests, logins/refreshes over time |
| Latency | How long does work take, and what does the slowest tail look like? | Mean, percentiles, ratio below threshold, synthetic flow duration |
| Errors | What is not completing as expected? | HTTP statuses, protocol/auth errors, timeouts, dependency errors |
| Dependencies & saturation | Which resource or system is limiting processing? | DB pool waits, slow queries, cache misses, IdP/LDAP connections, CPU/I/O |

A single signal is rarely enough. Rising requests/sec could be normal growth, failure retries, or unintended traffic. Rising latency could stem from the database or IdP even while Keycloak CPU remains low.

### 1.2. Define Scope Before Setting Thresholds

For each indicator, record:

```text
Which activity or request is being measured?
Measured at Keycloak, proxy, client, or dependency?
What is the unit?
Which realms/clients/nodes are included?
What are the time window and collection interval?
Which request types are counted or excluded?
If there is no traffic or data is missing, how is it displayed?
```

Do not label a line “latency” unless you know whether it measures HTTP server processing time or an entire login including redirects, user input, and MFA.

## 2. Enabling and Collecting Metrics Properly

### 2.1. Endpoints and Configuration

Keycloak exposes `/metrics` in Prometheus/OpenMetrics format. `metrics-enabled` is a build option that must be applied at the proper deployment phase; see [Gaining insights with metrics](https://www.keycloak.org/observability/configuration-metrics).

For the management interface in the referenced documentation, the default port is `9000`; scheme, path, and port may be configured or inherited. Verify the actual environment endpoint rather than assuming it is always HTTP on the application port. See [Configuring the Management Interface](https://www.keycloak.org/server/management-interface).

Illustrative configuration values, not universal deployment commands:

```properties
metrics-enabled=true
http-metrics-histograms-enabled=true
http-metrics-slos=100,250,500,1000
```

The example buckets above use milliseconds per the configuration option. The duration metric in the PromQL examples below uses seconds, so units must be converted when selecting `le`.

These values illustrate the mechanism, not recommended thresholds for every service. Select buckets from actual latency targets and distributions, and apply the proper build/runtime options for your release.

### 2.2. Scrape Every Instance That Needs Observation

Counters typically belong to each instance. Scraping only a single address through a load balancer that rotates across nodes prevents obtaining stable series per node or for the whole cluster.

Collectors must identify targets and retain appropriate environment/cluster/instance labels. Aggregate only at query time. If redundant collector replicas gather the same data, the central store also needs deduplication.

A three-node cluster where the dashboard sees only two nodes can look lightly loaded right when the missing node is failing.

### 2.3. Protect the Management Path

Metrics can reveal realm/client names, topology, and activity patterns. Allow only authorized collectors/users access via appropriate network paths and security controls.

Do not expose the management endpoint to the Internet merely for monitoring tool convenience. Enabling metrics also does not automatically provide per-tenant authorization for readers of the whole endpoint.

## 3. Understanding Metric Types and Time Windows

### 3.1. Counter, Gauge, and Histogram

| Type | Meaning | Proper interpretation |
|---|---|---|
| Counter | Cumulative total of events/observations | Compute rate or increase over a window; account for resets |
| Gauge | Value at the time of measurement | Inspect current level, trend, max/avg per objective |
| Histogram | Distribution of observations across buckets | Compute percentiles or ratios below thresholds from the distribution |

A counter dropping after a restart does not mean negative traffic. A gauge reading zero may simply mean no work was in flight at scrape time, not describing short spikes between scrapes.

For counters in Prometheus, apply `rate()` first and then aggregate so resets are handled per series. See [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/#rate).

### 3.2. Short and Long Windows Answer Different Questions

Short windows detect rapid fluctuations faster but are noisier under low traffic. Long windows are smoother but can obscure brief incidents.

Scrape intervals and evaluation windows must contain enough samples for the calculation. Do not assume `5m` in examples is optimal; account for traffic volume, desired detection latency, and collector capability.

Total requests since process startup should not be plotted next to requests/sec as if both shared the same unit.

### 3.3. Missing Data Differs from Zero

An absent series may result from an unenabled metric, an unseen label, an unscraped target, or a broken pipeline. It does not automatically mean zero errors or zero load.

Dashboards and alerts must distinguish at least:

- Data present and zero activity in scope.
- Data present and activity normal/abnormal.
- Insufficient data to conclude.

Do not append zero to every empty query just to keep panels green.

## 4. HTTP Load and Identity Load

### 4.1. Requests/Sec from HTTP Counters

The [HTTP metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-http) documentation describes `http_server_requests_seconds_count`, `http_server_requests_seconds_sum`, and labels such as method, outcome, status, and uri. Counts can be used to compute request rates.

In the following examples, `job="keycloak"` is a collector-assigned label assumed for illustration. Add your own environment/cluster filters and verify actual metric/label names from a live endpoint before use.

```promql
sum by (uri, method) (
  rate(http_server_requests_seconds_count{job="keycloak"}[5m])
)
```

The result is requests/sec by route and method within the selected scope. The `uri` label may be a normalized route rather than a full URL or specific realm name. Do not filter by a realm/client label that the HTTP metric does not provide.

Separate critical request groups: authentication paths, token/refresh, admin, and other relevant groups. Mixing static assets or auxiliary requests can cause a UI change to raise RPS without adding logins.

### 4.2. Active Requests

The `http_server_active_requests` metric represents active in-flight requests per provider. Inspect it both per instance and cluster-wide.

Two contrasting patterns:

| RPS | Active requests | Investigation possibilities |
|---|---|---|
| Rising | Rising proportionally, stable latency | Load is growing while still keeping up |
| Roughly steady | Rising steadily, rising latency | Work is slowing down or queuing up |
| Falling | Still high | Requests are held long; dependency or queue issues |
| Falling | Falling | Possibly low traffic, upstream failure before Keycloak, or lost collection |

These are clues for choosing investigation direction, not definitive diagnoses.

### 4.3. Login, Refresh, and Identity Activities

HTTP RPS does not equal logins/sec. One session involves multiple requests and may refresh many times without a new interactive login.

User-event metrics provide per-instance counters and must be enabled separately via corresponding configuration. Restarts reset instance counters; cluster-wide visibility requires scraping every instance and aggregating properly. See [Monitoring user activities with event metrics](https://www.keycloak.org/observability/event-metrics).

Example activity rates by type:

```promql
sum by (realm, event, error) (
  rate(keycloak_user_events_total{job="keycloak"}[5m])
)
```

Do not use this aggregated metric in place of per-event audits. It shows frequencies, not complete actor/target histories or details of a single execution.

## 5. Latency: Mean, Distribution Tails, and Thresholds

### 5.1. Mean Is Only One View

Mean latency by route, in seconds:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_sum{job="keycloak"}[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count{job="keycloak"}[5m])
)
```

This calculates a request-weighted average. Do not average per-node means while ignoring how many requests each node handled.

If there are zero requests in the window, division is meaningless as a normal latency reading. Display a no-observations state rather than interpreting it as instant response.

For example, 990 requests taking 50 ms and 10 requests taking 5 seconds yield a mean of about 99.5 ms. A mean under 100 ms still hides a group of users waiting very long.

### 5.2. Percentiles Require Distributions and Correct Aggregation

To use classic histograms, duration buckets must be exported and scraped. Enable HTTP histograms and choose appropriate buckets per release documentation.

Example p95 by route:

```promql
histogram_quantile(
  0.95,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket{job="keycloak"}[5m])
  )
)
```

The query preserves `le` when summing buckets, then computes the percentile. Do not average per-node p95s and call the result cluster-wide p95. Estimates depend on buckets and sample counts; see [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/).

For classic histograms, aggregate only distributions with compatible bucket schemas. When rolling out changes to buckets or instrumentation, re-verify before/after aggregations.

### 5.3. Ratio Below a Threshold Can Be More Direct

If the observability target is requests under 250 ms, an exact 0.25-second boundary bucket must exist in the seconds series. Example ratio of requests not exceeding this threshold:

```promql
sum by (uri) (
  rate(http_server_requests_seconds_bucket{job="keycloak", le="0.25"}[5m])
)
/
sum by (uri) (
  rate(http_server_requests_seconds_count{job="keycloak"}[5m])
)
```

The query assumes bucket `le="0.25"` actually exists and targets are configured accordingly. If the bucket is absent, you cannot reconstruct past distributions simply by changing the query.

This is a latency ratio of selected requests, not an overall success rate. Fast-failing errors can make latency look better while users fail. Combined fast-and-successful targets must define the valid request set and apply consistent outcome filters.

### 5.4. HTTP Latency Does Not Equal Whole Login Flow

A login flow can span browser, proxy, Keycloak, external IdP, LDAP, MFA, and application. Server metrics measure only their instrumented slice.

A user taking 30 seconds to enter an MFA code is not 30 seconds of Keycloak HTTP processing. Conversely, DNS or proxy trouble can stall users without requests ever appearing in Keycloak metrics.

Add external probes for representative flows and combine traces/events/logs when investigating. Do not add component p95s together to create an “end-to-end p95”; percentiles are not additive that way.

## 6. HTTP Errors, Protocol Errors, and Authentication Errors

### 6.1. HTTP Status Must Be Read in Context

Rate distribution by status:

```promql
sum by (uri, status) (
  rate(http_server_requests_seconds_count{job="keycloak"}[5m])
)
```

Watching 5xx helps detect server errors, but it does not cover every user failure. A flow can return an HTML page, redirect, or another protocol response whose business meaning is authentication rejection.

Nor should every 4xx be called downtime. Malformed requests, missing permissions, or invalid tokens may be legitimately rejected. Distinguish expected rejections from failures of valid flows.

### 6.2. User-Event Metrics Use Separate Outcome Labels

In the `keycloak_user_events_total` metric, official examples use `event="login"` for both login success and failure; the `error` label is empty on success and carries a code on failure. Do not assume the event label must be `LOGIN_ERROR` like the audit event name. See [Self-provided metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-keycloak).

Example viewing errored login rate by realm/error code:

```promql
sum by (realm, error) (
  rate(keycloak_user_events_total{job="keycloak", event="login", error!=""}[5m])
)
```

Place it alongside total observed logins, client traffic, and configuration changes. Some credential errors are normal behavior; sudden spikes within a specific scope warrant analysis.

If no series exists yet for an error code, the query may return no data. Interpret it as zero errors only after confirming the metric/label set is collected properly and the source is healthy.

### 6.3. Error Ratios Must Have Defined Denominators

Clearly define:

```text
HTTP 5xx ratio = 5xx requests / HTTP requests in scope
Login error ratio = login events with error / all login events in scope
Synthetic flow failure ratio = failed runs / total eligible runs
```

These three ratios do not substitute for one another. A window with zero requests/attempts is not automatically 100% success. Losing one series must not shrink the denominator to make results look better.

For alerts, usually evaluate ratio, volume/rate, and appropriate sustained duration together. One failure out of one request differs from 10,000 failures out of 10,000 requests, despite both being 100%.

## 7. Dependencies: Finding Where Work Slows or Stalls

### 7.1. Processing Path Map

```mermaid
flowchart LR
    U[Client or browser] --> P[Proxy and load balancer]
    P --> K[Keycloak]
    K --> D[Database]
    K --> C[Cache and nodes]
    K --> L[LDAP or user source]
    K --> I[External IdP]
    K --> M[SMTP or related services]
```

Not every request traverses all branches. A token refresh and a broker login have different dependency profiles; that is why flows must be separated before drawing conclusions.

### 7.2. Database Connection Pool

Keycloak exposes pool metrics as follows; see [Database Metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-database):

| Metric | Meaning |
|---|---|
| `agroal_active_count` | Connections currently in use inside transactions |
| `agroal_available_count` | Idle connections in pool |
| `agroal_awaiting_count` | Work/threads waiting to acquire a connection |

Observe by appropriate instance/datasource. High pool wait counts indicate saturation or rising connection hold times, without yet pinpointing the cause.

Cross-check on the database side: query latency, locks/waits, CPU, I/O, connection count, failovers, and service limits. If the database is already overloaded, enlarging the pool or adding Keycloak nodes can worsen contention.

Keycloak documentation also warns that increasing the pool is not always the best choice. Understand why connections are held long before adjusting pool size.

### 7.3. Cache and Cluster Communication

Caches can change downstream database load. When seeing rising misses or evictions, inspect cache type, metric scope, restarts, and workload.

Do not interpret a high hit ratio as the whole system being healthy: another cache or an uncached path may still be slow. Low hit ratio right after a restart also differs from persistently low ratios in steady state.

For multi-node/multi-site topologies, monitor connectivity, latency, and membership state from the exact deployed source. Do not invent a generic cache metric name across releases/providers; take names and semantics from the corresponding endpoint/documentation.

### 7.4. LDAP, External IdPs, and SMTP

Do not assume Keycloak always has a dedicated latency metric built in for every external dependency. When lacking, combine target-side metrics, outbound proxies, traces/logs, or well-designed probes.

| Dependency | Useful signals | Premature conclusions to avoid |
|---|---|---|
| LDAP | Connection/bind/search latency, errors, source load, network | Rising login errors do not prove wrong passwords |
| External IdP | Endpoint latency/responses, broker errors, TLS/DNS, provider status | Healthy Keycloak HTTP does not guarantee broker flows are healthy |
| SMTP | Connect/send errors, queues, mail service outcomes | Successful send request does not guarantee email reached inbox |
| DNS/TLS | Resolution/handshake failures, cert expiry, trust paths | Low CPU does not rule out connection failures |

Dependency tests must use appropriate accounts/data and limit impact. Do not send mass emails or lock real accounts just to measure failures.

### 7.5. Underlying Resources

Combine CPU, memory, container/host limits, throttling, restarts, network, and storage from infrastructure sources. These signals explain process capacity and stability, yet still must sit alongside service impact.

Low average CPU can hide one hot node or a group of requests waiting on I/O. Cluster-wide aggregates need per-node drill-down to detect distribution imbalances.

## 8. Labels and Cardinality Are Part of Design

### 8.1. Each Label Combination Is a Time Series

With many realms, clients, events, errors, instances, and buckets, series counts can grow rapidly. Histograms further multiply series counts by exported buckets.

Select labels from questions you genuinely need answered. Event metrics documentation notes that client/IdP dimensions can raise collection load; do not enable every dimension by default on a large deployment.

Do not use user ID, session ID, token, email, IP, or URLs with unconstrained parameters as metric labels. They create high cardinality and spread sensitive data into the metrics store.

### 8.2. Keep Details in the Right Source

Metrics detect and localize scope; protected audit events/logs/traces investigate details. You do not need a separate time series per user to see which realm has rising login errors.

If drilling down to clients, verify that label is genuinely enabled and its cost is acceptable. Do not build dashboard filters on nonexistent labels and treat empty panels as zero activity.

### 8.3. Track Instrumentation Changes

After upgrades, metric names, labels, buckets, or event sets may differ. Verify dashboards/recording rules/alerts against actual endpoint output before relying on historical comparisons.

A graph dropping to zero right after deploy may happen because an old query no longer matches. Add deployment/revision annotations and monitor collection quality to distinguish service improvements from lost signals.

## 9. Actionable Dashboards and Alerts

### 9.1. Layout by Question

A starter dashboard can include:

| Section | Signals |
|---|---|
| Scope and data quality | Environment/cluster, scraped targets, sample freshness |
| Service impact | Representative synthetic flows, error ratios, and latency of valid requests |
| Load | HTTP RPS, active requests, login/refresh rates |
| Latency distribution | Mean, appropriate p95/p99, ratio below threshold by route |
| Dependencies | DB pool/engine, cache, LDAP/IdP, and related network |
| Resources and changes | CPU/memory/limits/restarts, deploy/configuration markers |

Always provide links from impact signals down to routes, nodes, realms, or clients where actual data permits.

### 9.2. Distinguish Symptom Alerts from Cause Alerts

An alert “valid login flow failing” describes user impact. An alert “DB pool has sustained waiting work” describes a cause/capacity symptom. Pairing both aids prioritization and investigation.

Do not use a single generic CPU threshold as the sole proxy for availability. Equally, do not wait for CPU to spike when dependency waits are already breaking the service.

Alerts need recipients, evaluation windows, missing-data handling, and executable runbooks. Example thresholds must be replaced by organizational targets/baselines; no single p95 suits every login, token, and admin route.

### 9.3. Avoid Reactions That Overload Dependencies

When latency rises, reflexively adding replicas or enlarging pools can increase load on the database/IdP and widen failures. Before changing configuration, check saturation and target system limits.

Lowering timeouts does not make dependencies faster; raising timeouts can hold more requests in flight. Adjustments must align with retry design, concurrency limits, and load evidence.

## 10. Examples of Reading Signal Chains

### 10.1. Steady RPS, Rising Latency and DB Waits

Suppose RPS changes little, active requests climb, token endpoint p95 rises, and `agroal_awaiting_count` rises across multiple nodes. Keycloak CPU stays moderate.

Analysis steps:

1. Verify all targets are present and windows align.
2. Cross-check database query latency/locks/I/O and recent changes.
3. Check caches/workloads to see if DB accesses per request changed.
4. Use logs/traces as appropriate to confirm the wait path rather than relying on correlation alone.
5. Act on the root cause; there is not yet justification to enlarge pools/replicas.

If the database has prolonged locks, adding more connections may only pile up more waiting work.

### 10.2. Healthy Overall HTTP While Broker Logins Are Slow

Overall HTTP mean and 5xx look fine, yet synthetic flows through one IdP are noticeably slower. Fast non-broker requests may dominate total traffic and mask the affected group.

Split by flow/client/dependency where observability allows. Check redirects/network, IdP endpoints, and broker events. Do not conclude overall user experience is healthy just because an aggregate mean looks good.

### 10.3. Login Errors Rise After a Configuration Change

If user-event metrics show error codes climbing in one realm immediately after deployment while DB and infrastructure remain healthy, check admin events/config revisions and affected client groups.

It may be a misconfigured integration or a new protocol check rejecting invalid requests. Fix the flow properly; do not disable protections or widen permissions just to drive the error line back to zero.

## 11. Practice Lab

In a test environment with permitted workload, build a small dashboard and document each panel's assumptions.

**Tasks:**

1. Verify the release, endpoints, targets, and which metrics/labels actually exist.
2. Collect HTTP count/sum and active requests; enable histograms with buckets suited to the test.
3. Compute RPS, mean, and percentiles from properly environment-scoped queries.
4. Enable user-event metrics if supported by the release/scope; observe login successes and errors from a test account.
5. Observe the DB pool alongside permitted database-side metrics.
6. Generate a small load shift and a controlled slow-dependency scenario.
7. Distinguish higher load from longer request hold times.
8. Simulate a lost scrape to confirm the dashboard does not falsely show the service as healthy.

**Results to record:** units, scope, windows, labels, data sources, measured values, and what cannot yet be concluded. Do not include tokens, credentials, or unnecessary personal data in reports.

A useful metrics suite connects load to processing time and outcomes, then points toward the dependency or resource needing investigation. A dashboard's value lies in the operational decisions it supports: accurately detecting impact, narrowing scope with evidence, and verifying that a change improved the identity service.