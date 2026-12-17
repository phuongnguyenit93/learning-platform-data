# Connecting Prometheus for Metrics, Loki for Logs, and Tempo for Traces

In Grafana, a **data source** is a configuration that tells Grafana which system to send queries to, using which protocol, and with what access credentials. In a typical observability stack, the three data sources answer three distinct questions:

- **Prometheus — metrics:** Is the system experiencing increased errors, slowness, or overload? Since when did the trend change?
- **Loki — logs:** What messages, error codes, or context did the application record during that window?
- **Tempo — traces:** Which components did a request pass through, and where did it spend time?

This lesson belongs to the **Data Sources** section of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The goal is to connect and verify all three sources in Grafana so learners can continue using **Explore, panels, variables, transformations, metrics–logs–traces correlation, access control, and provisioning** when building dashboards and investigating incidents.

> **Distinguish from the start:** Adding Prometheus, Loki, or Tempo to Grafana **does not generate metrics, logs, or traces**. Signals must first be emitted by applications, exporters, or collectors and delivered to their respective backends. A data source primarily establishes the **query path** from Grafana to the backend.

## 1. Connection Architecture: Backends Store Data, Grafana Queries Data

The data flow consists of two independent halves:

1. **Data ingestion (write path):** applications emit metrics, logs, and traces; Prometheus scrapes/receives metrics, an agent forwards logs to Loki, and a collector sends spans to Tempo.
2. **Data querying (read path):** a user requests to view a time range; Grafana uses the data source configuration to send PromQL, LogQL, or trace queries to the backend and displays the results.

```mermaid
flowchart LR
    A["Application / infrastructure"] --> B["Exporter / Collector / Agent"]
    B --> P[("Prometheus\nMetrics")]
    B --> L[("Loki\nLogs")]
    B --> T[("Tempo\nTraces")]

    U["User"] --> G["Grafana UI"]
    G --> S["Grafana server\nData source plugins"]
    S -->|"PromQL / HTTP API"| P
    S -->|"LogQL / HTTP API"| L
    S -->|"Trace ID / TraceQL"| T
    P -->|"Query results"| S
    L -->|"Log lines / stats"| S
    T -->|"Trace / spans"| S
    S -->|"Data frames / results"| G
```

In the common **server-side/proxy** access mode, the data source address must be reachable **from where the Grafana server runs**, such as the Grafana container, Kubernetes Pod, or Grafana host. An address reachable in your browser is not necessarily reachable from the Grafana server.

For example, if Grafana runs in a Docker container, the URL `http://localhost:9090` only points to **the Grafana container itself**, not to a Prometheus container on the same machine. When containers share a network with service names, an appropriate URL might be `http://prometheus:9090`.

### 1.1. Remember the Three Endpoint Types

| Data source | Typical backend | Illustrative address in same Docker network | What does Grafana use it for? |
|---|---|---|---|
| Prometheus | Prometheus server or compatible API | `http://prometheus:9090` | Querying metrics with PromQL |
| Loki | Loki HTTP API or Loki gateway | `http://loki:3100` | Querying logs with LogQL |
| Tempo | Tempo query API or corresponding gateway | `http://tempo:3200` | Searching and opening traces by TraceQL/trace ID |

The ports above are **illustrative values for common deployments**, not guarantees of actual endpoints. In Kubernetes, systems might use DNS like `http://prometheus.monitoring.svc.cluster.local:9090`; in managed setups, an authenticated HTTPS gateway URL might be used.

**Do not confuse a query endpoint with an ingestion endpoint:**

- The `/metrics` endpoint on an application is typically scraped by Prometheus; it is not the Prometheus data source URL in Grafana.
- Loki has a log ingestion API for agents/collectors; Grafana connects to Loki's **query** endpoint.
- Tempo can receive OTLP over port `4317` (gRPC) or `4318` (HTTP) depending on collector/receiver config; **do not use the OTLP receiver port as the Tempo data source query URL**.

## 2. Prerequisites to Check Before Adding a Data Source

Do not start by guessing URLs randomly. Determine connection details beforehand for **each backend**:

| Prerequisite | What to confirm | What happens if missing? |
|---|---|---|
| Backend readiness | Prometheus/Loki/Tempo is running and exposes a query endpoint | Grafana reports connection error or timeout |
| Network and DNS | Grafana server can route to and resolve the hostname and port | Browser can open the URL, yet Grafana still fails |
| Protocol and TLS | HTTP/HTTPS, CA, certificate, matching domain name | TLS handshake, certificate verify, or protocol error |
| Authentication | Basic auth, token, proxy auth, custom HTTP headers if needed | 401 Unauthorized, 403 Forbidden |
| Tenant | Tenant header/organization identifier required by the backend | Querying wrong tenant, rejected, or no data visible |
| Ingested data | Metrics, log streams, or traces exist in the time range | Connection may succeed, yet Explore returns *No data* |
| Configuration permissions | Grafana account can create/edit data sources | Configuration menu hidden or action denied |

You need **data source administration** permissions or corresponding configuration privileges in the Grafana organization. Exact permissions depend on edition, version, and RBAC policy. Users with dashboard-viewer-only permissions are not necessarily allowed to add data sources.

### 2.1. Address Resolution Matrix from Grafana's Runtime Location

| Where Grafana runs | Where Prometheus runs | Address to consider |
|---|---|---|
| Same machine, non-container | Same machine, port 9090 | `http://127.0.0.1:9090` if the service listens on the matching interface |
| Container `grafana` | Container `prometheus` on same Docker network | `http://prometheus:9090` |
| Kubernetes Pod | Service `prometheus` in namespace `monitoring` | `http://prometheus.monitoring.svc.cluster.local:9090` when Service/DNS actually has that name |
| Different host | Endpoint over internal network or gateway | Hostname/IP and port URL provided by infrastructure team |
| Managed service | Authenticated HTTPS endpoint | Official HTTPS URL and credentials/tenant per provider |

The same principle applies to Loki and Tempo. If the backend sits behind a gateway or load balancer, use the published **query** URL provided by operators rather than guessing internal Pod/container addresses.

## 3. Connecting Prometheus for Metrics

### 3.1. Creating the Data Source in the Grafana UI

Menu names may vary by Grafana version, though the core steps remain similar:

1. Sign in with an account authorized to manage data sources.
2. Locate **Connections → Data sources** (some versions use the Configuration menu), and select **Add new data source**.
3. Select the **Prometheus** type.
4. Set an identifiable **Name**, e.g. `Prometheus-Production`, and the **URL** to the Prometheus query endpoint, e.g. `http://prometheus:9090` in a test network.
5. Configure authentication, TLS, custom headers, or required options according to the actual backend. Only check **Default** if you want this to be the default data source for panels/queries without a specified source.
6. Select **Save & test** or the equivalent save/test action and check the status message.

**The URL here is the base address of the Prometheus API.** Do not enter an application's metrics exporter endpoint (such as `http://checkout:8080/metrics`), because the Prometheus data source requires Prometheus's query API rather than a raw text metrics page.

### 3.2. Verifying from Explore

Go to **Explore**, select `Prometheus-Production`, and try a minimal query:

```promql
vector(1)
```

If the backend supports PromQL and the connection works, this expression returns a sample with value 1 even if no targets are scraped yet. This tests **query capability**, not that real metrics data exists.

Next, check:

```promql
up
```

The `up` metric is generated by Prometheus for its scrape targets; a value of 1 generally indicates a successful scrape and 0 indicates a failed scrape. If there are no targets or no matching series, the expression may return no results. Check scrape and target configuration before concluding the data source is broken.

Example calculating requests/second when the application actually exposes the counter and corresponding label:

```promql
sum(
  rate(http_requests_total{
    service="checkout"
  }[$__rate_interval])
)
```

`$__rate_interval` is a Grafana macro expanded in the context of a Prometheus query in Grafana. The name `http_requests_total` and label `service` are just examples: inspect actual metric/label names before using them. If running in the native Prometheus UI, replace the macro with a concrete PromQL window, such as `[5m]`.

### 3.3. Verification Criteria

- Save & test indicates Grafana **can reach and communicate with Prometheus**.
- Explore executes `vector(1)` successfully.
- When scrape targets and data exist, Explore returns `up` series or matching application metrics.
- The learner understands the query, unit, and label set, and can save the query to a Time series panel.

Do not treat Save & test as proof that the dashboard already has the needed metrics. It only confirms part of the connection configuration.

## 4. Connecting Loki for Logs

### 4.1. Creating the Loki Data Source

1. Go to **Connections → Data sources → Add new data source**.
2. Select **Loki** and set a name, e.g. `Loki-Production`.
3. Enter the Loki query endpoint, e.g. `http://loki:3100`.
4. Configure auth, TLS, tenant header, or proxy as required by the deployment.
5. Save and test the connection.

Loki organizes logs into **labeled streams**. Dashboard authors must know which labels the collector wrote, such as `service_name`, `namespace`, or `container`. You cannot automatically infer Loki labels from Prometheus labels alone.

### 4.2. Verifying with LogQL in Explore

Select Loki in **Explore** and inspect actual label values/streams using the query builder or label discovery features in your Grafana version. Then test a query for an appropriate stream, for example:

```logql
{service_name="checkout"}
```

Add a string filter condition:

```logql
{service_name="checkout"} |= "error"
```

To see the rate of error log generation, use a LogQL metric query expression:

```logql
sum(
  rate(
    {service_name="checkout"} |= "error" [5m]
  )
)
```

These queries only return data if the Loki stream actually has the label `service_name="checkout"` and logs exist within the **time range**. If the system uses `app`, `job`, or another label, adjust accordingly. The filter `|= "error"` matches content by exact substring searched; application logs containing `level=ERROR` may need a different condition.

**LogQL note:** Start with a stream selector using appropriate labels and choose a reasonably sized time range; overly broad queries or complex regexes over large log volumes can cause substantial load.

### 4.3. Save & Test Succeeds, Yet No Logs Appear?

This is a common scenario. Check layer by layer:

- Is the application writing logs, and are logs being read by the collector/agent?
- Is the collector forwarding logs to **the right Loki tenant/endpoint**?
- Is the actual label `service_name` or something else?
- Does the selected time range fall within Loki's log retention window?
- Does Grafana's account/tenant have access to the same log set the collector is writing to?

If the stream selector is wrong, a panel may return *No data* even though Loki is operating normally.

## 5. Connecting Tempo for Traces

### 5.1. Creating the Tempo Data Source

1. Go to **Connections → Data sources → Add new data source**.
2. Select **Tempo** and set a name, e.g. `Tempo-Production`.
3. Enter the **Tempo query endpoint**, e.g. `http://tempo:3200`, or the published gateway URL.
4. Configure auth, TLS, and required headers, then save and test the connection.
5. In **Explore**, select Tempo to test searching or opening a known trace ID.

**Common pitfall:** OTLP ports `4317`/`4318` are where instrumentation/collectors *send spans to Tempo*, whereas Grafana needs to **read and search traces via the query API**. Entering the OTLP receiver address into the Tempo data source generally will not yield valid queries.

### 5.2. Inspecting Traces in Two Ways

**Method A: Open a known trace ID**

If the application is instrumented for tracing, grab a trace ID from a request log or trace generator. In Explore with the Tempo data source, use the trace ID lookup mode (if supported by your version's UI) and open that trace.

A valid result typically shows:

- The request's Trace ID.
- The spans belonging to the trace and their parent–child relationships.
- Service/operation names and duration per span.
- Status or attributes recorded by instrumentation, if any.

**Method B: Search with TraceQL**

For example, search for traces with a resource attribute specifying the service name:

```traceql
{ resource.service.name = "checkout" }
```

Syntax and search capabilities depend on the Tempo version, backend configuration, and which attributes are actually stored. No results **is not sufficient to prove a lost connection**: there may be no traces, sampling may have dropped the request, retention may have expired, or the attribute name may differ.

### 5.3. Why Might a Request Have Logs but No Trace?

Common causes include:

- The application logs events but **lacks tracing instrumentation**.
- The collector does not receive/forward spans or sends them to the wrong endpoint.
- The request was not sampled due to the **sampling** policy.
- The log contains a trace ID, but the trace is past **retention**.
- Tempo stores the trace in a different tenant than the one Grafana queries.
- The log has a text field that looks like a trace ID, yet is not a valid ID of a stored trace.

For acceptance testing, generate a test request with a known trace ID and verify it end-to-end from the origin through the collector, Tempo, and Grafana.

## 6. Verifying All Three Data Sources with One Matrix

After adding all three sources, open **Explore** and test each signal for the same environment, service, and defined time range. Do not stop at a "Connected" status.

| Check | Prometheus | Loki | Tempo |
|---|---|---|---|
| Right data source selected | `Prometheus-Production` | `Loki-Production` | `Tempo-Production` |
| Minimal query | `vector(1)`, then `up` | Stream selector with real label | Known Trace ID or TraceQL |
| Real data evidence | Metric series, labels, timestamps | Log lines, stream labels, timestamps | Trace ID and spans |
| Missing-data pattern | Target not scraped, wrong metric/label | Agent not shipping, wrong label/time range | Not instrumented, sampling, expired retention |
| Next investigation step | Scrape target/exporter | Collector, labels, tenant | Collector, receiver, trace sampling |

A good verification test records the **query executed**, **time range**, **selected data source**, **expected result**, and **actual result**. Repeat with an actual end-user account rather than only an admin account when performing access acceptance testing.

## 7. Linking Metrics, Logs, and Traces After Connecting

Three independently working data sources **do not automatically** become a complete investigation workflow. Cross-signal links must be configured based on real labels or trace IDs.

### 7.1. Metrics → Logs: Bringing Users to the Same Context

Suppose a Prometheus panel shows HTTP 5xx errors for `checkout` spiking at 10:05. You can add a **data link/dashboard link** taking the user to Explore or a log dashboard:

- Carry over the exact time range around the incident.
- Carry over the service variable, e.g. `service=checkout`.
- Map label names: Prometheus may use `service="checkout"` while Loki uses `service_name="checkout"`.

Test that the URL/link works for each target account. Some link features depend on the Grafana version and dashboard or data source configuration.

### 7.2. Logs → Traces: Using Trace IDs

Suppose application logs are stored in JSON format:

```json
{
  "time": "2026-12-08T03:05:00Z",
  "service_name": "checkout",
  "level": "error",
  "trace_id": "9b08a82b7b754b1dbdd0c19ff1d04af2",
  "message": "payment gateway timeout"
}
```

If Tempo stores the trace with the matching ID, you can configure **Loki derived fields/data links** to extract the `trace_id` field and open the trace in Tempo. Configuration requires knowing:

1. Which field/regex extracts the trace ID from actual logs.
2. The UID of the target Tempo data source.
3. The link expression/trace ID formatting appropriate for your Grafana version.
4. The user's permission to access Tempo.

For JSON logs, inspect actual log lines in Explore before writing regexes. If the ID is truncated, reformatted, missing, or absent from Tempo, the link cannot "recover" the trace.

### 7.3. Traces → Logs / Metrics: Using Service and Time

The Tempo data source supports configuring **trace-to-logs** and **trace-to-metrics** depending on the Grafana and plugin versions. The idea is to use the trace's service, span attributes, and time span to build corresponding Loki/Prometheus queries.

Commonly needed mappings:

| Attribute in trace | Field in other backend | Purpose |
|---|---|---|
| `resource.service.name` | Loki label `service_name` | Find logs of the same service |
| `resource.service.name` | Prometheus label `service` | Filter metrics of the service |
| Trace ID | `trace_id` field inside log payload | Find log lines of that exact request |
| Trace/span start/end time | Log query time window | View only logs relevant in time |

Do not assume every system emits uniform labels. Mappings must match the instrumentation and pipeline schemas in practice. In dashboards, **variables** can also coordinate filters, though syntax must be verified for each query language.

### 7.4. Exemplars and Service Graphs Are Additional Capabilities

Some histogram/counter metrics carry **exemplars** containing a trace ID, enabling jumps from a Prometheus data point to the matching trace in Tempo if supported by the backend, instrumentation, and Grafana config. Similarly, service graphs or span metrics require a component that generates metrics from traces—not merely connecting Tempo. These are extended features; connecting the three data sources **does not automatically generate exemplars or span metrics**.

## 8. Configuring via Provisioning for Reproducible Connections

Manual UI configuration is handy for learning or experimentation. In environments with multiple Grafana instances, consider **provisioning** so data sources remain consistent and version-controlled.

Grafana supports YAML file configuration for data sources inside the provisioning directory, typically `provisioning/datasources/` under Grafana's configuration path. Example for an **unauthenticated test Docker network environment**:

```yaml
apiVersion: 1

datasources:
  - name: Prometheus-Production
    uid: prometheus-production
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false

  - name: Loki-Production
    uid: loki-production
    type: loki
    access: proxy
    url: http://loki:3100
    editable: false

  - name: Tempo-Production
    uid: tempo-production
    type: tempo
    access: proxy
    url: http://tempo:3200
    editable: false
```

**Important notes on the example:**

- This is a **sample Grafana provisioning file**, not a lesson artifact you must save locally. The name `Prometheus-Production` is purely illustrative.
- `uid` is set stably so dashboards, panels, transformations/data links, and correlation configs can reference it long-term. Avoid arbitrarily changing UIDs across environments.
- `access: proxy` indicates access via the Grafana server. The endpoint must resolve via DNS and be reachable from the Grafana process.
- `isDefault: true` should be set for **only one** default source per organization/corresponding config. There is no concept of "separate defaults for metrics/logs/traces"; panels must select the right data source.
- `editable: false` helps reduce manual edits outside the config management process.
- Configuration files are read by Grafana at startup; how reloads are triggered depends on the deployment method and the version's reload API support, so test using the appropriate deployment workflow.
- If the environment uses a gateway, HTTPS, or authentication, update the URL and corresponding security sections.

### 8.1. Separating Secrets and Sensitive Information

**Do not commit real tokens/passwords to a repository.** For backends requiring basic auth, tokens, mTLS, or custom headers, manage sensitive values via a secret store/environment variables/platform secret injection and use the data source's secure configuration section, such as `secureJsonData` where appropriate. Avoid placing sensitive values in dashboard JSON, debug logs, or dashboard variables exposed to viewers.

For example, with multi-tenant Loki, the backend may require the `X-Scope-OrgID` header. The operations team must standardize how headers are attached via the gateway/data source, which tenants can be queried, and access policies; do not let users arbitrarily set tenants in a multi-team environment. Some managed services use completely different mechanisms and require following system-specific documentation.

### 8.2. Permissions Must Be Checked Across Multiple Layers

- **Grafana folder/dashboard:** who can view or edit dashboards.
- **Grafana data source:** who can configure or query data sources per the system's RBAC/edition/config capabilities.
- **Backend/gateway:** tokens, tenants, query permissions, and network restrictions.
- **Provisioning:** who can modify YAML or secrets, plus review and deployment workflows.

Being able to view a dashboard with an account does not imply backend data is properly isolated; permissions must be verified end-to-end.

## 9. Troubleshooting Connection and "No Data" Errors

An effective diagnostic approach is to determine whether the error occurs at **connection**, **query**, or **ingestion**:

| Symptom | Possible cause | How to check |
|---|---|---|
| `Connection refused` / timeout | Wrong URL or port, backend not running, network policy/firewall blocking | Check endpoint and routing **from the Grafana server** |
| DNS lookup failed | Hostname does not exist in Grafana's network | Check container network or Kubernetes Service DNS |
| `401 Unauthorized` | Missing/invalid credentials | Cross-check auth on Grafana, gateway, and backend |
| `403 Forbidden` | Insufficient permissions, wrong tenant, or policy denial | Check role, tenant, and query permissions |
| TLS/certificate error | Wrong CA, certificate, hostname, or protocol | Use proper HTTPS and trust chain; avoid disabling cert checks to "fix" errors |
| `404 Not Found` | Wrong endpoint, gateway path, or API | Check backend query URL and reverse proxy config |
| Prometheus `vector(1)` works, `up` is empty | No scrape targets or no series | Check targets/configuration and exporter health |
| Loki query empty | Nonexistent label, wrong tenant, logs not ingested, shifted time range | Discover real labels in Explore; check agent and pipeline |
| Tempo shows no trace | Wrong ID, uninstrumented, sampled out, or expired retention | Check collector, trace ID, tenant, and retention period |
| Panel errors while Explore works | Panel query/variables/time range/transformations differ from test query | Open Query inspector, inspect interpolated query and data frames |
| Query too slow | Large time range, high series cardinality, broad log query | Narrow scope; check inspector and backend metrics |

**Short diagnostic procedure:**

1. Verify the query endpoint address and network reachability from the Grafana server.
2. Save/test the data source; inspect protocol, auth, or TLS errors if present.
3. Run a minimal query in **Explore** rather than starting from a dashboard with many variables and transformations.
4. Confirm the backend actually holds data in the selected time range and tenant.
5. If Explore succeeds while the panel fails, check **variable values, macros, query mode, transformations, units, and field options**.
6. After fixing, re-test **with an actual end-user account** and record evidence.

Distinguish clearly:

- **Connection error:** Grafana cannot reach or is not authorized to query the backend.
- **Query error:** Reachable, yet expression/syntax/API capability is invalid.
- **No data:** Query may be valid, yet no matching samples, logs, or traces exist. This status does not equate to "the system is healthy".
- **Visualization error:** Query returns data, yet the panel picked the wrong field, reduction, unit, or transformation.

## 10. Lab Exercise: Connecting and Traversing All Three Signals

**Context:** A lab environment provides Grafana and the three deployed backends. If instrumentation/collectors are not set up yet, complete the connection and minimal query parts; seeing real data will depend on lab infrastructure.

### Goal

Learners finish the exercise with **three clearly named and UID-identified data sources**, demonstrate queries from Explore, and explain the path from metrics to logs to traces.

### Steps

1. **Create a configuration table:** record query URL, auth, tenant, TLS, access permissions, and retention for Prometheus/Loki/Tempo. Ensure URLs are reachable from the Grafana server.
2. **Add Prometheus:** select the Prometheus plugin, enter the endpoint, Save & test. In Explore, try `vector(1)` and `up`; record the output or why metrics are absent.
3. **Add Loki:** enter the Loki endpoint, Save & test. Use the query builder to explore labels, then find a specific stream with LogQL. Record exact label names and a sample log line if available.
4. **Add Tempo:** enter the **query endpoint**, Save & test. Open a known trace ID or search with TraceQL. If no traces exist, document the missing instrumentation/collector steps.
5. **Cross-check context:** select the same service and time range; observe differences between metrics, log lines, and spans.
6. **Create a log → trace link:** when logs contain a trace ID and Tempo holds the trace, configure a derived field/data link pointing to the Tempo UID. Click to verify target ID and access permissions.
7. **Test basic panels:** create a Time series panel using Prometheus, a Logs panel or Explore with Loki, and a lookup link to Tempo. If using a `service` variable, check label names across each source.
8. **Document the setup:** save names, UIDs, configured endpoints (without secrets), test queries, screenshots/evidence, and check statuses. If using provisioning, test redeploying in the lab following your team's workflow.

### Lab Acceptance Criteria

| Criterion | Pass when | Fail or blocked when |
|---|---|---|
| **AC-01 — Prometheus** | Grafana queries `vector(1)` successfully; real metrics verified when targets exist | Network/auth failure or backend unavailable |
| **AC-02 — Loki** | Can run valid LogQL; if logs are ingested, displays expected stream/lines | Wrong tenant/label or no logs ingested |
| **AC-03 — Tempo** | Opens a real trace ID and displays spans; or clearly documents missing instrumentation as an unmet dependency | Wrong query endpoint, missing ID, or missing data |
| **AC-04 — Signal linking** | A log with a valid ID opens the right trace in Tempo | Log lacks ID, trace absent, or missing link/permission |
| **AC-05 — Access & reproducibility** | Data sources have stable UIDs, proper viewer permissions, and reproducible configuration per chosen process | Works only as admin or relies on unmanaged UI edits |

For systems **without real data yet**, record the status **"connectivity passed, ingestion unverified"** instead of marking data-dependent steps as fully passed.

## 11. Self-Check Questions

1. Why can Grafana running in Docker usually not use `localhost:9090` to query another Prometheus container?
2. How does `http://tempo:4318` differ from `http://tempo:3200` in a typical Tempo deployment?
3. Why might Save & test succeed for Loki while Explore still returns *No data*?
4. When Prometheus uses label `service` and Loki uses `service_name`, does a dashboard variable automatically work with both, or must appropriate queries/links be configured?
5. What minimum conditions are required to open a Tempo trace from a log line?
6. In provisioning, why should `uid` be kept stable and credentials kept out of public files?
7. Which action helps distinguish a data source error from a panel query/transformation error?

## Key Takeaways

**Prometheus serves metric queries with PromQL, Loki serves logs with LogQL, and Tempo serves traces with TraceQL or trace IDs.** Grafana needs the right **query endpoint, network reachability, access permissions, and ingested data** to surface signals in Explore or panels. Connecting each data source is only the first step; for effective incident analysis, verify real data, map labels, propagate trace IDs, enforce permissions, and manage configurations reproducibly.
