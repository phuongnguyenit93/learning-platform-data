# Verifying Successful Connection and Permission to Read Real Datasets

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **successful data source connection** from **reading the right actual dataset** in Grafana.
- Verify each layer: backend address, authentication, query permissions, query language, real data, and environment/tenant.
- Use Grafana Explore to verify Prometheus, Loki, and Tempo with known queries or data objects.
- Diagnose differences between network errors, HTTP 401/403, query syntax errors, No data, and selecting the wrong data source.
- Record verification evidence, test permissions using the actual operational role, and confirm metrics–logs–traces links.

## 1. Being Connected Does Not Mean Reading Data

A **data source in Grafana** is a configuration to connect to and query a backend using a matching plugin. Prometheus or a compatible source supplies metrics, Loki supplies logs, and Tempo supplies traces. Grafana places query results into panels, Explore, or investigation links; it does not generate application telemetry itself.

Clicking **Save & test** on the data source config page typically verifies connectivity and basic API behavior as implemented by the plugin. A success message is a good sign, yet it **does not prove**:

- The backend is collecting data for the target service.
- Credentials have permission to query the requested tenant, namespace, or dataset.
- Panels use the production source UID rather than staging.
- Queries target the right metric, log stream, trace attribute, and time window.
- Visible data reflects the intended environment, service, and incident window.
- On-call responders hold the same read permissions as the administrator who created the data source.

For example, Grafana connects cleanly to staging Loki while a dashboard is labeled "Production". Queries may still return logs; the issue is **those logs belong to a different environment**. This contextual error can be harder to catch than a connection failure message.

The verification goal must be concrete: **Using the right user identity, the right data source, and the right time window, can I read a metric, log, or trace known to exist for the target service?**

## 2. Verification Layers to Distinguish

~~~mermaid
flowchart TD
    A["Identify expected UID, plugin, and backend"] --> B{"Endpoint reachable?"}
    B -->|No| C["Check DNS, network, port, TLS, proxy"]
    B -->|Yes| D{"Auth and API allow querying?"}
    D -->|No| E["Check token, role, tenant, policy"]
    D -->|Yes| F{"Valid query returns real data?"}
    F -->|No| G["Check query, labels, ingest, retention, time range"]
    F -->|Yes| H{"Right service, environment, and permissions?"}
    H -->|No| I["Audit UID, labels, scope, user role"]
    H -->|Yes| J["Verify panels, Explore, and signal links"]
~~~

| Layer | What is verified? | How far can you conclude? |
| --- | --- | --- |
| **Identification** | Name, UID, type, endpoint, organization | Know which connection Grafana uses, not whether data is right |
| **Network** | Host, port, DNS, TLS, and proxy | Grafana can reach the endpoint |
| **Authentication** | Token, basic auth, TLS client certificate if any | Backend accepts the identity for test requests |
| **Query permissions** | API operations and tenant/dataset permissions | Requests execute within granted scope |
| **Real data** | Metric/log/trace with known timestamp | Target data exists and is readable |
| **Correct scope** | Environment, service, cluster, tenant | No cross-system mix-ups |
| **Integration** | Panels, variables, Explore, links | Investigation workflow uses right sources and keeps context |

Passing a check at a higher layer does not automatically validate every layer below. **Save & test passing** is just one checkpoint in the chain. **No data** differs from **403 Forbidden**; **returning data** still does not guarantee it comes from the right environment.

## 3. Preparing Known Verification Data

Before testing a data source, pick a verifiable sample. A production checkout service might use:

| Signal type | Hypothetical verification target | What to know beforehand |
| --- | --- | --- |
| Metrics | Checkout `http_requests_total` counter | Metric name, `service`/`environment` labels, window with traffic |
| Logs | An emitted checkout log line | Label name, message or request ID, timestamp |
| Traces | Trace ID of a checkout request | Whether traces are exported/stored, and sampling behavior |

**Names and labels above are examples only.** Never assume every application emits that metric or Loki uses `service_name`. Learners must verify telemetry names from actual instrumentation or existing data.

Also prepare:

1. Grafana instance and organization in use.
2. UID, type, name, and endpoint of each data source.
3. Environment, cluster, tenant, and service name to verify.
4. Account or role used in real operations.
5. Time window containing verification data, including timezone.
6. Granted permissions and how to record evidence without exposing tokens or sensitive data.

Never test as an administrator and assume Viewer accounts can read the same data. Dashboard viewing rights, data source usage rights, and backend credential scope are separate concerns.

## 4. General Verification Workflow in Grafana

Menu names vary by version, though in many UIs you open **Connections → Data sources** and select the source to verify.

**Step 1 — Check configuration.** Cross-check UID and URL against the expected system. Example:

| Property | Example |
| --- | --- |
| Name | Metrics - Production |
| UID | metrics-prod |
| Type | prometheus |
| URL | http://prometheus:9090 |
| Scope | production / checkout |

The address above is a **lab example** where the `prometheus` service resolves from Grafana's runtime environment. If Grafana runs in a container, `localhost` from Grafana's perspective refers to the Grafana container itself, not Prometheus in another container. Verify connectivity from the exact environment issuing queries.

**Step 2 — Save & test.** Record the plugin's success or error message. Success means the plugin's built-in check passed, not that you have permission to read all data.

**Step 3 — Explore.** Select the right data source; run a minimal query first, then a query for real data. Inspect request status, returned series/logs/traces, labels, and timestamps.

**Step 4 — Verify context.** Compare results against the expected environment, service, tenant, and time window. If panels use filter variables, check currently selected variable values.

**Step 5 — Verify as an actual user.** Repeat tests using a role representative of on-call operations; use only assigned accounts and permissions.

**Step 6 — Verify dashboards.** Open related panels and links to logs/traces; confirm they target the right UIDs, signals, and investigation window.

## 5. Verifying Prometheus: Executing a Query Differs from Reading Real Metrics

In Explore, select the production Prometheus data source.

### 5.1. Minimal Test

~~~promql
vector(1)
~~~

If it returns a vector with value 1, PromQL execution works for that request. However, **vector(1) does not read application telemetry**. It merely synthesizes a value inside the expression.

### 5.2. Checking Scraped Metrics

If Prometheus has a `checkout` scrape job, try:

~~~promql
up{job="checkout"}
~~~

Normally, 1 indicates the most recent scrape for the matching target succeeded, and 0 indicates scrape failure. However, **up=1 does not prove checkout business logic is healthy**. Seeing no series may mean a different job name or no metric in the query scope.

### 5.3. Inspecting an Application Metric Confirmed to Exist

Suppose instrumentation exposes counter `http_requests_total` with `service` and `environment` labels:

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

The result is the average requests per second over a 5-minute window. Pick a window with real activity and enough samples to compute a rate.

If the query returns empty, inspect actual existing series:

~~~promql
http_requests_total{service="checkout"}
~~~

Inspect `environment`, `job`, `instance` labels and sample timestamps rather than guessing label renames. In large systems, narrow scope and time ranges to avoid unfiltered queries on high-cardinality metrics.

**How to evaluate:**

| Observation | What can be inferred |
| --- | --- |
| `vector(1)` returns result, real metric missing | Query path works; check metric name, labels, time range, scraping, and scope |
| `up` equals 1, app counter missing | Target scraping works, yet app telemetry or metric name is unverified |
| Removing `environment` filter yields data | Check actual labels and risk of querying the wrong environment |
| `rate` empty while raw counter has series | Calculation window too short, sparse samples, or misaligned time window |
| HTTP 401/403 | Focus on identifying which auth/authorization layer rejected the request |

In particular, never interpret empty results as **0 errors**. Empty results can mean no series exist, whereas 0 is a meaningful value on an existing series.

## 6. Verifying Loki: Reading Log Lines and the Right Tenant

For Loki, confirm real log streams exist. In Explore, pick the corresponding Loki data source and query by actual labels.

Example stream with label `service_name`:

~~~logql
{service_name="checkout"}
~~~

If an `environment` label exists, filter specifically:

~~~logql
{service_name="checkout", environment="production"}
~~~

To search for a known timeout event:

~~~logql
{service_name="checkout", environment="production"} |= "timeout"
~~~

Finding no "timeout" **does not mean Loki lacks read permission**. Requests may simply not have timed out. Inspect a log line known to have been emitted and cross-check its timestamp, payload, and labels.

Counting log lines over a 5-minute window:

~~~logql
sum(
  count_over_time(
    {service_name="checkout"}[5m]
  )
)
~~~

This helps observe log presence over time. However, counting log lines does not verify payload content or specific request IDs; read at least one real record in Explore.

### When Loki Connects Yet Queries Return Empty

Check possibilities in order:

- Is the service actually emitting logs, and did the collector ship them to Loki?
- Is the label `service_name`, `app`, or another name? Is there an `environment` label?
- Does the time range cover log ingestion time? Has data aged past retention?
- Which tenant does Loki use? Do proxy/credential settings route to the authorized tenant?
- Some fields reside inside the **log payload** rather than as **stream labels**; label selectors will not match them.

In multi-tenant Loki setups, headers like `X-Scope-OrgID` may be used per tenant and auth-proxy architecture. Never arbitrarily alter tenants to read unauthorized data. If data isolation policies exist, verify the backend or proxy layer enforcing them.

## 7. Verifying Tempo: Must Open a Real Trace

For Tempo, the most valuable check is **reading a concrete trace**, not merely seeing the data source listed.

**Reliable method:** take the trace ID of a verified instrumented request, open Explore with Tempo, and look up by trace ID. Cross-check service, spans, timestamps, and durations against the known request.

If your system supports TraceQL and matching resource attributes, search:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Search query results depend on app instrumentation, Tempo search capability, exported attributes, time limits, and backend config. Depending on sampling mode, not every request produces a stored trace.

**Missing traces are not automatically permission errors.** Traces can be absent because:

- Trace context was not propagated across services.
- Sampling dropped the tested request.
- Collector failed to ship or backend failed to store the trace.
- Search query mismatches actual resource attributes.
- Trace expired past retention, or wrong tenant/endpoint was used.
- Backend actually rejected the request due to permissions or credentials.

Once you have **a trace ID confirmed to be recorded**, lookup cleanly separates search failures, missing data, and connection errors. Successfully opening one trace still does not prove all requests are traced.

## 8. Grafana Read Permissions and Backend Read Permissions Are Two Layers

Do not treat a successful Grafana login as proof that backends permit querying all telemetry. Distinguish:

**Grafana permissions:** Which org/team does the user belong to, and can they view dashboards, open Explore, or query specific data sources? Granular permission features may depend on Grafana version, tier, and configuration.

**Backend permissions:** Which credentials, tenants, and policies do Prometheus/Loki/Tempo or an upstream gateway validate? In many setups, the Grafana server uses credentials configured on the data source on behalf of viewers, so the backend sees a service identity. Some integrations support forwarding user identities/tokens when configured; never assume this is default behavior.

**Dataset permissions:** Even when API calls succeed, the system may restrict reads to a subset (tenant, namespace, labels, or org) or return filtered data. Thus avoiding 403 does not prove a user can read the entire dataset.

| Scenario | Questions to answer |
| --- | --- |
| Admin can read, on-call Viewer cannot | Difference in Grafana, data source, org, or backend-forwarded identity? |
| Metrics readable, logs return 403 | Do Loki credentials, tenant, or backend policies differ from Prometheus? |
| Production dashboard shows staging | Which environment do UID, URL, and variables point to? |
| Viewer edits query to remove environment filter | Is that filter just query convenience or a backend-enforced security policy? |
| Jumping from log to trace shows permission denied | Is the viewer permitted to query Tempo with the target data source UID? |

**Dashboard variables are not security boundaries.** Defaulting `environment=production` does not enforce data isolation if viewers can modify queries. Whenever tenants or environments require protection, enforce permissions where data is served.

### Staying Safe During Connection Tests

- Never paste tokens, passwords, cookies, or secret headers into issues, Markdown files, or dashboard screenshots.
- Use Grafana/plugin secret storage or approved secret management infrastructure.
- Never disable TLS certificate checks just to bypass connection errors; fix CAs, hostnames, and official endpoints.
- Never escalate to admin or switch tenants without authorization.
- Record **error classes and rejecting layers**, rather than copying sensitive request payloads.

## 9. Evidence Matrix: From Health Check to Real Data

| Verification check | Prometheus | Loki | Tempo |
| --- | --- | --- | --- |
| **Right UID** | metrics-prod | logs-prod | traces-prod |
| **Connectivity** | Health/test passes | Health/test passes | Health/test passes |
| **Minimal query** | `vector(1)` | Stream query with valid label | Backend-supported trace lookup/search |
| **Known data** | Checkout metric series with timestamp | Checkout log line with timestamp | Checkout trace with ID and spans |
| **Environment** | Production labels/source | Production tenant/labels | Production tenant/service |
| **Operational role** | Queries in Explore/panels work | Needed logs readable | Needed traces openable |
| **Links** | Panels reference right UID | Opens exact logs for time range | Opens exact request trace |

For each cell, mark **PASS / FAIL / NOT TESTED** alongside evidence. Never mark PASS right after creating a config without running queries. Never replace NOT TESTED with PASS simply because another check passed.

### Verification Log Template

~~~text
Grafana instance: <internal identifier>
Environment/tenant: production / <authorized tenant>
Tester/role: on-call Viewer
Data source name/UID/type: Metrics - Production / metrics-prod / prometheus
Backend endpoint: <internal URL, no credentials>
Verification time: <timestamp and timezone>
Save & test: PASS / FAIL / NOT TESTED
Explore query: <exact query executed>
Time range: <window containing known data>
Results: <series/log/trace count; verified labels and timestamps>
Real data read permission: PASS / FAIL / NOT TESTED
Dashboard links: PASS / FAIL / NOT TESTED
Owner / open issues: <brief note>
~~~

This is an illustrative template, **not verified test results from a real system**.

## 10. Distinguishing Errors by Symptom

| Symptom | Possibilities to check | Next action |
| --- | --- | --- |
| Data source not found | Wrong or deleted UID, different organization | Match UID in panel against data source list |
| Timeout, DNS failure, connection refused | Grafana cannot reach endpoint | Check DNS, port, container network, firewall, proxy |
| TLS/certificate error | Wrong CA, certificate chain, or hostname | Fix trust/TLS and URL per official config |
| HTTP 401 | Missing, expired, or invalid credentials | Check credentials and request identity at rejecting layer |
| HTTP 403 | Insufficient permissions in Grafana, proxy, or backend | Identify layer returning 403, role, tenant, policy |
| Query syntax error | Wrong language or invalid metric/selector | Check plugin type and PromQL/LogQL/TraceQL syntax |
| Query runs yet No data | No samples, wrong labels, time range, ingest/retention, tenant | Use data known to exist and compare timestamps |
| Valid data from wrong environment | Wrong UID/backend or variable selected | Compare URL/UID and actual labels |
| Logs work yet trace link fails to open | Missing trace ID, wrong Tempo UID, sampling, or permissions | Check link config, ID, time range, and backend |

### Scenario Workflow: Save & Test Green, Yet Checkout Panel Empty

Suppose on-call receives HTTP 5xx reports at 14:10, yet the production dashboard shows No data.

1. **Check UID:** confirm the panel points to `metrics-prod` and its backend URL belongs to production; do not rely on panel titles.
2. **Test query path:** run `vector(1)` in Explore to verify PromQL execution works.
3. **Test real metric:** query a series known to be scraped; inspect actual labels and timestamps.
4. **Check time range:** center the time range around 14:10, checking timezones and rate windows.
5. **Check permissions:** if 401/403 occurs, determine whether Grafana or backend denied it; test with the on-call role.
6. **Cross-check signals:** check `logs-prod` for checkout logs at that same window; in Tempo, open a real trace ID if available.
7. **Record evidence:** note which checks PASS, FAIL, or are NOT TESTED, root cause, and what remains unverified.

When telemetry is insufficient to prove a root cause, explicitly note data limitations. Avoid guessing the application has no errors simply because the panel renders nothing.

## 11. Repeatable Practice Exercise

**Scenario:** A lab provides Grafana, Prometheus, Loki, and Tempo, with a checkout app capable of emitting an identifiable request. If the lab is not running yet, design the test plan; leave unexecuted checks as **NOT TESTED**.

1. Record name, UID, type, URL, and environment of the three data sources for metrics, logs, and traces; identify the operational role.
2. Run Save & test for each source; explain precisely what this check proves.
3. For Prometheus, run `vector(1)`, then a metric with known data. Compare both results and explain why `rate` can return empty.
4. For Loki, locate an actually emitted log line; verify timestamp, service/environment labels, and authorized tenant.
5. For Tempo, open a real trace ID or search by confirmed attributes; note the impact of sampling and retention.
6. Test queries from an on-call role account, pinpointing any permission error in Grafana or the backend.
7. Open a dashboard panel and follow links to logs and traces; verify target UIDs and time ranges remain accurate.
8. Complete the PASS/FAIL/NOT TESTED matrix with evidence; name at least two distinct causes of No data.

**Pass Criteria:** verified with real data, right UID, right scope, and right role; clearly distinguishes API connectivity from actual read permissions; never fabricates pass results or expands access beyond granted scope.

## 12. Key Takeaways

**A healthy connection is a prerequisite; reading real data is what makes dashboards trustworthy.** Follow the order: **right UID and backend → reachable endpoint → valid auth and permissions → working query → real telemetry appears → right service/environment/tenant → operational user can read → panels and investigation links work**.

Prometheus requires confirming real metrics with expected labels/timestamps; Loki requires confirming stream and log content readability; Tempo requires confirming a known trace opens. Use Explore to cross-check, document evidence, protect credentials, and distinguish permission errors, query errors, missing data, and wrong environments. These verifications establish the foundation for dashboards, variables, transformations, and metrics–logs–traces correlation during incident analysis.
