# Classifying Connection, Authentication, Query, and Visualization Errors

A Grafana panel displaying **No data** does not immediately tell you whether Prometheus is down, credentials were rejected, the PromQL expression is wrong, or the chart cannot understand the data frame. Four distinct scenarios can produce identical symptoms on the surface while requiring completely different remediation. If you rotate datasource credentials when the root cause is actually a label filter, or modify a query when the backend is unreachable, investigation time drags on and you risk altering configuration that was already correct.

This lesson belongs to the **Diagnostics and Testing** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, cross-signal correlation, permissions, and provisioning to analyze system incidents. The focus of this lesson is **classifying connection, authentication, query, and visualization errors** using observable symptoms, appropriate inspection tools, and a repeatable diagnostic order.

> **Diagnostic principle:** Identify which layer the error occurs in before changing configuration. Inspect from **Grafana → datasource → backend → access permissions → query → data frame → visualization**. A passing check only proves what it actually tests; for example, a successful **Save & test** does not prove that every query, tenant, label, variable, or panel is valid.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify the four error categories: **connection**, **authentication/authorization**, **query**, and **visualization**.
2. Distinguish between errors when users access Grafana, errors when Grafana accesses a datasource, and errors when the backend rejects a query.
3. Distinguish network/DNS/TLS/timeout issues from authentication/authorization/tenant issues.
4. Read common HTTP status codes and use them as directional signals rather than final conclusions.
5. Use **Data source Save & test**, Explore, Query inspector, Panel inspector, and browser Network tools to gather evidence.
6. Diagnose Prometheus using PromQL, Loki using LogQL, and Tempo using TraceQL.
7. Distinguish **zero**, **No data**, **null**, **stale**, **partial response**, and **query error**.
8. Locate errors in datasource UID/type, variable interpolation, label mismatch, time range, query mode, and range window.
9. Recognize data frames, field types, transformations, units, thresholds, value mappings, and panel plugins as causes of incorrect display.
10. Inspect permission issues across Grafana RBAC, datasource permissions, and backend tenant authorization.
11. Identify the limits of Admin privileges when testing the Viewer experience.
12. Execute standalone and cross-signal diagnostic workflows for metrics, logs, and traces.
13. Document hypotheses, evidence, changes, outcomes, and rollback plans.
14. Apply five hands-on labs, a case study, and a checklist to resolve errors layer by layer.

## 2. The Four Error Layers and Their Boundaries

| Layer | Diagnostic Question | Example Symptoms |
|---|---|---|
| **Connection** | Can Grafana reach the datasource/backend? | DNS failure, connection refused, TLS handshake, timeout, 502/504 |
| **Authentication/Authorization** | Are the identity and permissions accepted? | 401, 403, tenant denied, datasource permission |
| **Query** | Did the backend receive a valid query and return accurate data? | Syntax error, unsupported function, bad labels, No data, timeout |
| **Visualization** | Did Grafana interpret the result and render it accurately? | Empty panel despite query data, wrong unit, unrecognized field, transformation error |

### 2.1. Data Flow Model

~~~mermaid
flowchart TD
    U["User / Browser"] --> G["Grafana UI / API"]
    G --> A{"Grafana session and permissions?"}
    A -->|Denied| AU["Authentication / Authorization"]
    A -->|Allowed| D["Datasource plugin / config"]
    D --> C{"Backend connection?"}
    C -->|Error| CN["Connection / TLS / DNS / timeout"]
    C -->|Connected| B["Backend auth / tenant"]
    B -->|Denied| BA["Authentication / Authorization"]
    B -->|Allowed| Q["Query parser / execution"]
    Q -->|Error| QE["Query error / No data"]
    Q -->|Results returned| F["Data frame / fields"]
    F --> V["Visualization / transforms"]
    V --> R["Rendered panel"]
~~~

### 2.2. Why This Ordering Matters

If the backend is unreachable, adjusting thresholds will not help. If the query returns the right number but the panel displays 0.03 instead of 3%, rotating datasource credentials is pointless. Layering narrows down the root cause and avoids changing multiple variables at once.

### 2.3. One Symptom Can Have Multiple Causes

- **No data** can result from a query not matching labels, an incorrect time range, a tenant having no data, scrape/ingestion lag, or transformations filtering out the data frame.
- **A red panel** can result from an actual threshold breach or an incorrect field unit.
- **Save & test failed** can stem from network, TLS, credentials, or an endpoint that does not support the plugin's health check.
- **401/403** requires checking which request returned that status code: Grafana login, datasource proxy, backend API, or reverse proxy.

Do not draw conclusions solely from panel color or a truncated error line.

## 3. Symptom-First Decision Tree

~~~mermaid
flowchart TD
    S["Panel not displaying properly"] --> E{"Query / datasource error present?"}
    E -->|Yes| H{"Connection or TLS error?"}
    H -->|Yes| C["Check URL, DNS, network, proxy, cert"]
    H -->|No| A{"401 / 403 / tenant denied?"}
    A -->|Yes| P["Check identity, datasource auth, RBAC, tenant"]
    A -->|No| Q["Check query, plugin, variables, time range"]
    E -->|No| R{"Does Query inspector have a data frame?"}
    R -->|No| Q
    R -->|Yes| V["Check fields, transformations, unit, thresholds, panel type"]
    C --> T["Retest each layer"]
    P --> T
    Q --> T
    V --> T
~~~

### 3.1. Record Baseline Before Editing

Before making changes, record the dashboard URL/UID, panel title/ID, datasource type/UID, timestamp of the error, dashboard time range, role being tested, sanitized error message, query/variable context, and blast radius. Never record passwords, tokens, cookies, or Authorization headers.

### 3.2. Do Not Change Multiple Things at Once

If you simultaneously change the URL, credentials, query, and field overrides, you will not know which change resolved the issue when the panel recovers. Make **one hypothesis-driven change**, verify the outcome, and only then proceed.

## 4. Interpreting Error Messages and HTTP Status Codes

| Code / Symptom | Common Possibilities | Do Not Jump to Conclusions |
|---|---|---|
| **400 Bad Request** | Invalid query/body/parameter, malformed plugin request | Do not assume it is a credential issue |
| **401 Unauthorized** | Missing/invalid credentials or session | Determine whether the response came from Grafana or the backend |
| **403 Forbidden** | Identity recognized, but lacks permissions or rejected by policy | Not necessarily just a Grafana folder permission |
| **404 Not Found** | Wrong endpoint/path, non-existent datasource UID/resource, missing route | Distinguish backend URL from Grafana resource |
| **408 / timeout** | Request did not complete within the deadline | Could be network or an expensive query |
| **429 Too Many Requests** | Rate limit, query concurrency, or quota exceeded | Do not fix by refreshing faster |
| **500** | Server/plugin/backend processing error | Need corresponding logs and correlation ID |
| **502 Bad Gateway** | Proxy did not receive a valid response from upstream | Inspect reverse proxy and backend |
| **503 Service Unavailable** | Backend temporarily unavailable, overloaded, or under maintenance | Check health/capacity |
| **504 Gateway Timeout** | Proxy waited too long for upstream | Identify which tier timed out |
| **No data** | Valid query, but no matching series/rows or results filtered out | Does not mean the backend is down |
| **Panel plugin error** | Visualization/plugin cannot process the frame or configuration | Does not necessarily mean a query error |

HTTP status codes are only clues. Reverse proxies, Grafana, and backends may generate or forward different status codes. Inspect the request URL, response body, request ID, and server logs within authorized boundaries.

## 5. Diagnostic Tools in Grafana

### 5.1. Data source Save & test

Go to **Connections → Data sources** (menu names may vary), open the datasource, and select **Save & test**. The health check can confirm that the endpoint responds and basic configuration is accepted.

It **does not prove** that every query is valid, that a Viewer has permissions, that the tenant is right, that metrics/logs/traces contain data, or that all variables/panels are compatible.

### 5.2. Explore

Explore lets you run queries directly against a selected datasource, narrow down the time range, test minimal queries, inspect labels/fields, and compare against a panel. Explore does not necessarily share the exact same variables, transformations, and permission context as a dashboard; when comparing, keep the datasource, query, time range, and identity aligned.

### 5.3. Query inspector

Open the panel → **Inspect → Query** or **Query inspector** (depending on version) to view the interpolated request, query text, datasource context, request/response, duration, errors/warnings, RefId, and data frames depending on the plugin. This tool answers: "What did Grafana send and what did it receive?"

### 5.4. Panel inspector / Inspect Data

Use the **Data** or **Inspect Data** tab to inspect field names, field types, timestamps, labels, raw values, and data frames before/after transformations if supported by your version. If raw data is accurate but the chart is wrong, shift focus to field configuration and visualization.

### 5.5. Browser Developer Tools

The Network tab can reveal failed requests, HTTP statuses, timings, response bodies (where permitted), aborted requests, or browser-side errors. Never copy cookies, tokens, Authorization headers, or raw production payloads into reports.

### 5.6. Grafana and Backend Logs

Administrators can correlate Grafana server logs, reverse proxy logs, and backend logs by timestamp/request ID. Users without admin privileges should provide timestamps and sanitized error messages for the owner to investigate; never attempt to access logs or servers outside your authorized scope.

## 6. Layer 1 — Connection Errors: URL, DNS, and Network

Connection errors occur before a query can be executed successfully on the backend.

### 6.1. Verify URL and Scheme

Verify the hostname, port, HTTP/HTTPS scheme, base path behind a reverse proxy, trailing slashes/paths, and dev/staging/prod environment. Example lab addresses: Prometheus at http://prometheus:9090, Loki at http://loki:3100, Tempo at http://tempo:3200. Production environments may use service discovery, gateways, or dedicated protected endpoints.

### 6.2. DNS Resolution

If Grafana runs in a container or Kubernetes, datasource hostnames are resolved from the environment executing the request. Your laptop might resolve an internal hostname while the Grafana server cannot, or vice versa when the datasource is accessed directly from the browser.

Test DNS from the exact execution location: the Grafana server/container/pod, reverse proxy, or browser if the plugin queries directly. Do not treat a ping from your laptop as proof that the Grafana container can connect.

### 6.3. Connection Refused

Usually indicates the host is reachable, but no service is listening on that port or the connection is actively refused. Check the backend process, port/listener, network policy/firewall, service/endpoint mapping, and container service name.

### 6.4. DNS Timeout / Host Not Found

Inspect DNS zones, service discovery, namespaces, search domains, resolvers, and spelling. Do not alter the datasource UID when the error is a DNS hostname issue in the datasource URL.

### 6.5. Browser-Direct vs. Server-Side Proxy

Some datasources/configurations allow the browser to send requests directly; others route through the Grafana server/proxy. With direct access, the browser requires appropriate routing and CORS headers. With proxy access, the Grafana server requires routing to the backend. Verify the actual access mode, plugin, and version.

## 7. Layer 1 — TLS, Proxy, and Timeout

### 7.1. TLS Certificate

Symptoms include expired certificate, hostname mismatch, unknown CA, incomplete chain, or handshake mismatch. Inspect the certificate chain, SAN hostnames, CA trust in the Grafana environment, and system clock. **Never disable TLS verification as a long-term fix**; only use approved test configuration to isolate the issue, then restore certificate verification.

### 7.2. Reverse Proxy

Proxies may rewrite paths incorrectly, strip headers per policy, enforce body/response size limits, terminate connections before backend timeouts, or block specific HTTP methods/routes. Compare Grafana requests against upstream logs and correlation IDs. Do not modify production proxies without owner authorization.

### 7.3. Multi-Tier Timeouts

Timeouts can happen at the browser, Grafana datasource/plugin, reverse proxy/load balancer, backend query engine, or storage/index service. Raising the timeout at one tier does not guarantee other tiers will wait longer. Identify the first tier terminating the request using timestamps and logs.

### 7.4. Large Response Bodies

A query may connect successfully yet return a massive payload that slows down or crashes the proxy, browser, or plugin. Check rows/series/bytes, time range, cardinality, and limits. Reducing returned data through proper querying is usually better than blindly raising limits.

## 8. Layer 2 — Authentication: Who Is Connecting?

Authentication answers **which identity is being used**.

### 8.1. Three Distinct Identities

1. **User → Grafana:** local login, OAuth/OIDC, SAML, or SSO.
2. **Grafana → datasource:** datasource credentials/configuration or identity passthrough where supported.
3. **Datasource → tenant/backend:** API token, tenant header, or identity accepted by the backend.

A dashboard may open cleanly at layer 1 yet fail queries at layer 2 or 3.

### 8.2. Datasource Credentials

Depending on the plugin/backend, datasources may use Basic authentication, API keys/Bearer tokens, OAuth client credentials, TLS client certificates, custom headers, managed identities, or other integrated mechanisms. Never put secrets inside dashboard JSON, queries, panel descriptions, or screenshots.

### 8.3. Expired or Rotated Credentials

Common signs: queries used to work, then fail with 401 after rotation; only one datasource fails; Save & test fails after secret manager updates; backend logs report invalid/expired token. The datasource owner must verify secret versions and rotation schedules. Do not copy production tokens to another datasource to test.

### 8.4. Identity Passthrough

Some datasources/plugins forward the user's identity rather than using a shared service credential. Two users opening the same dashboard can receive different results. Check the auth mode before comparing against an admin account.

## 9. Layer 2 — Authorization: Authenticated, but Permitted?

Authorization answers **what that identity is allowed to do**.

### 9.1. Permissions Within Grafana

Permission layers may include organization/instance roles, folder permissions, dashboard permissions, datasource permissions depending on edition/config, granular RBAC, datasource management permissions, and Library panels. Permission to view a dashboard does not automatically grant permission to edit dashboards or manage datasources.

### 9.2. Permissions at the Backend

Prometheus-compatible gateways, Loki, and Tempo deployments may enforce tenant isolation, label/namespace policies, query scope, role/service-account permissions, gateway/API authorization, and retention/access restrictions. An existing datasource does not mean every user can read every tenant.

### 9.3. Distinguishing 401 and 403

- **401:** identity/credential is rejected or missing.
- **403:** request is identified but denied by policy/permissions.

This is the common interpretation; proxies and backends may return other status codes. Inspect responses and logs to pinpoint where denial occurred.

### 9.4. Testing with Real Roles

Admins typically hold broader privileges than Viewers. A query succeeding as Admin does not prove an on-call responder or Viewer can execute it. Test with an authorized target account/role; never borrow admin rights to bypass policy.

### 9.5. Tenant Headers

Some backends require a tenant/org identifier header. A missing or wrong tenant can return 403, return an empty dataset, or query the default tenant depending on configuration. Verify tenant values with the owner; never guess them from a dashboard variable.

## 10. Connection and Permission Diagnostic Workflow

| Step | Action | Expected Notes to Record |
|---|---|---|
| 1 | Confirm user can open Grafana | Login/session status |
| 2 | Confirm dashboard/folder permissions | Whether dashboard opens |
| 3 | Open datasource with matching UID/type | Whether datasource can be selected |
| 4 | Run Save & test | Health check outcome and error |
| 5 | Run a minimal query in Explore | Whether backend returns results |
| 6 | Test with the failing user's actual role | Whether results differ from Admin |
| 7 | Inspect tenant/auth mode | Backend scope and identity |
| 8 | Correlate proxy/backend logs | Which request was rejected |

### 10.1. Minimal Non-Sensitive Queries

Prometheus:
~~~promql
up
~~~

Loki:
~~~logql
{service="checkout"}
~~~

Tempo: use a minimal TraceQL search matching lab schema and data; if the schema is unknown, select the datasource in Explore and use the plugin-supported query builder.

## 11. Layer 3 — Datasource Reference and Plugin Errors

Even a valid query will fail to run if the panel points to the wrong datasource.

### 11.1. Inspect Datasource Identity

In the panel/query inspector or JSON model, check the datasource type, UID within the correct Grafana organization/instance, panel-level datasource, target-level datasource, Mixed panels, variable queries, and annotations.

### 11.2. Type and UID Mismatches

| Scenario | Consequence |
|---|---|
| Type prometheus, non-existent UID | Data source not found |
| UID exists, but type/plugin mismatches | Plugin/query handling error |
| Same type UID, but points to wrong environment | Query runs but returns wrong data |
| Panel-level Mixed, target A/B missing UID | Only specific queries fail |
| Datasource variable returns no value | Panel query may fail to dispatch properly |
| Plugin missing or version mismatch | Incompatible visualization/query options |

### 11.3. Plugin Compatibility

Dashboards imported from another environment with custom plugins may reference panel types or query models unsupported by the target instance. Check plugin ID/version, panel type, datasource plugin version, migration warnings, and deprecations. Do not modify query syntax to work around an uninstalled plugin.

## 12. Layer 3 — Query Syntax and Semantic Errors

### 12.1. Valid Syntax Does Not Guarantee Valid Semantics

PromQL can parse cleanly while querying the wrong metric/label; LogQL can execute while filtering the wrong log level; TraceQL can return traces outside the intended scope. Verify **whether the result answers the operational question**, not merely that the error disappeared.

### 12.2. Prometheus: Basic Query

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod"}[5m])
)
~~~

Verify whether `http_requests_total` exists, whether `env`/`service` label names and casing match, whether the 5m range holds enough samples for the scrape interval, whether counter resets/stale series exist, and whether dashboard variables interpolate properly.

### 12.3. Loki: Basic Query

~~~logql
{env="prod", service="checkout"} |= "error"
~~~

Verify whether the stream selector uses existing labels, whether the filter string matches actual content/casing, whether parsers/label filters are ordered properly, whether the time range covers event times, and whether ingestion lag delays queryability.

### 12.4. Tempo: Basic Query

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

Verify whether instrumentation emits the `service.name` resource attribute, whether query syntax/plugin version supports the expression, whether traces were exported/indexed and not dropped by sampling, and whether search scope/time range/tenant match.

### 12.5. Non-Existent Label Errors

One environment might use `app` while another uses `service`. The query remains syntactically valid yet matches nothing. Use Explore to list available labels/series within authorized scope, then cross-check against the instrumentation contract.

## 13. Layer 3 — Variables and Interpolation

Dashboard variables can cause a query to succeed in Explore while showing No data in a dashboard panel.

### 13.1. Single-Value vs. Multi-Value

Prometheus:
~~~promql
http_requests_total{service="$service"}
~~~

Works when `service` is single-value and properly interpolated. For multi-value selections, a regex matcher is typically appropriate:

~~~promql
http_requests_total{service=~"$service"}
~~~

Depending on datasource and formatter, select the right interpolation format rather than assuming every variable is auto-quoted properly.

### 13.2. All Value

When a variable selects All, the interpolated value may not be the literal string `All`. Inspect the **interpolated query** in Query inspector. A selector like `service="All"` can return No data even when data exists.

### 13.3. Variable Query Datasource

A panel may query Loki while its `service` dropdown queries Prometheus. If the Prometheus UID is broken, the dropdown stays empty and the Loki panel receives no valid filter.

### 13.4. Refresh Behavior

Variables can refresh on dashboard load or time range change. If a variable query is expensive or lacks permissions, the panel slows down or errors even when the main panel query is lightweight.

### 13.5. Never Use Variables as Security Boundaries

Service/tenant filter variables are UI conveniences, not authorization controls. The backend must enforce access permissions server-side.

## 14. Layer 3 — Time Range, Timezone, and Data Lag

### 14.1. Time Range Contains No Data

A query can be valid while the chosen time range falls before the service existed or after log retention expired. Test a time window known to contain data in an authorized environment.

### 14.2. Relative vs. Absolute Time

- Last 15m: sliding window anchored to now.
- Absolute range: fixed start and end timestamps.
- Panel time override: may differ from the dashboard time range.
- Time shift: compares against a window further in the past.

When a panel differs from Explore, confirm both use identical from/to bounds, timezone, and overrides.

### 14.3. Clock Skew and Event Timestamps

Loki/Tempo may use event timestamps; Prometheus samples follow different semantics. Clock skew across applications, collectors, and backends can place events outside the queried range. Check NTP/time synchronization and timestamp sources.

### 14.4. Delayed Ingestion

Logs/traces not yet reaching the backend do not mean the query is broken. Check pipeline lag and retry on a measured cadence; do not spam queries continuously.

### 14.5. Rate Window Too Short

In Prometheus, `rate(counter[30s])` can lack sufficient samples if the scrape interval is large or scrapes were missed. Use `$__rate_interval` where appropriate and verify scrape interval/Min step.

## 15. Layer 3 — Is the Query Returning No data, Zero, Null, or Error?

| Outcome | Meaning | What to Check |
|---|---|---|
| **Zero** | Query returns numeric value 0 | Is a real series/field present? |
| **No data** | No matching series/rows found | Labels, range, tenant, ingest, variable |
| **Null/gap** | A point/field lacks a value | Missing sample, transform, null handling |
| **Stale** | Data is no longer updating | Timestamp/sample age, scrape/ingest health |
| **Query error** | Backend/plugin failed to execute query | Syntax, auth, timeout, plugin |
| **Partial data** | Only some targets/series returned results | Mixed targets, backend shard, warnings |
| **Empty frame** | Response arrived, but no useful rows/fields | Query shape, transformation, parser |

### 15.1. Never Mechanically Map No data to Zero

If `up` has no series, displaying 0 can mislead viewers into thinking scraping failed. If error ratio has no data due to zero traffic, displaying a green 0% can cause false conclusions. Distinguish "measured as 0" from "unmeasured."

### 15.2. Verify Series Existence Before Calculations

In Prometheus, test the raw metric/instant vector before aggregation or division. A `sum` expression can return empty if inputs have no series. In Loki, test the stream selector before parsers/filters. In Tempo, relax search conditions within authorized limits.

### 15.3. Check for Partial Responses

In a Mixed panel, target A might succeed while target B errors. Panel visualization might render partial data without users realizing another query failed. Open Query inspector and check every RefId.

## 16. Layer 3 — Timeouts, Cardinality, and Query Performance

A syntactically valid query can still be too expensive.

### 16.1. Common Causes

- Overly long time range.
- High label cardinality.
- Broad regex selectors.
- Excessive series/panels.
- Raw logs returning too many lines.
- Overly broad trace search scope.
- Transformations processing massive frames.
- High viewer concurrency / aggressive auto-refresh.
- Overloaded backend query concurrency or storage.

### 16.2. Optimize Based on Required Output

Prometheus: aggregate early by required dimensions, avoid returning per-instance series when the dashboard only needs service totals, use appropriate rate windows, and use recording rules where justified.

Loki: narrow stream selectors before filters/parsers, tighten the time range, use appropriate cardinality labels, and limit raw line counts/heavy JSON parsing.

Tempo: constrain service, duration, attributes, and time range; search by specific trace ID when investigating a single request; avoid continuous auto-refresh on heavy trace searches unnecessarily.

### 16.3. Distinguish Backend Query Time from Browser Render Time

If the backend responds quickly yet the panel lags, causes can include excessive series/rows, heavy transformations/joins, wide Tables with many columns, CPU-intensive custom panels/plugins, or browser memory/DOM limits. Use Query inspector and browser profiling/network tools appropriately.

### 16.4. Do Not Raise Timeouts Before Checking If the Query Needs Optimization

Increasing timeouts may help a legitimate workload, but it also holds connections/resources longer and masks poor query design. Measure query duration, rows/series, and backend load first.

## 17. Layer 4 — Data Frame: Query Has Data, but the Panel Cannot Understand It

Grafana converts datasource results into **data frames** composed of fields and values. Visualizations rely on this structure to render.

### 17.1. Inspect the Frame

For example, a Time series frame has Time (timestamp), Value (measurement), and labels service/region. A Table frame might contain service (string), error_ratio (number), last_seen (time), and status (string). If a field type is inferred incorrectly, visualization may drop the field or render unexpectedly.

### 17.2. Wide and Long Formats

A query can return multiple frames or one frame with labels. Panels and transformations must expect the matching shape. Changing plugins or versions can alter result shapes; compare Inspect Data before and after rather than assuming every datasource outputs identical structures.

### 17.3. Time Field

Time series visualizations require a valid time field or data marked as time series by the datasource. If timestamps arrive as strings or wrong epoch units, charts may show no points or plot points outside the range.

### 17.4. Numeric Field vs. String Field

The string `"42"` is not always equivalent to the number 42. Tables may display it, but Gauge/Stat panels will not aggregate it as expected. Check field types and parsers/transformations.

## 18. Layer 4 — Transformations

Transformations run post-query to reshape data frames before visualization.

### 18.1. Common Errors

- Join by field using keys with mismatched names or types.
- Merge failing to align timestamps/labels.
- Organize fields accidentally hiding a required field.
- Rename by regex breaking field override matchers.
- Reduce using an inappropriate calculation.
- Filter fields removing all data.
- Convert field type turning numbers into strings.
- Labels-to-fields generating too many columns.

### 18.2. Isolating Transformation Errors

1. Open Inspect Data before transformations if supported by your version.
2. Temporarily disable transformations step-by-step in a lab environment.
3. Inspect the frame after each transformation.
4. Identify the first step that drops rows/fields or alters types.
5. Fix the join key, filter, or ordering.
6. Re-enable steps one by one and verify the panel.

Do not delete all transformations in production just to test; clone the dashboard or use a lab panel if needed.

### 18.3. Transformations Do Not Alter Backend Data

If a transform hides a field from a panel, the underlying data can still exist in the backend response. This is the boundary between presentation and data protection; never rely on hiding fields as a security boundary.

## 19. Layer 4 — Units, Decimals, and Axes

### 19.1. Wrong Units

- Raw fraction 0.03 formatted as Percent (0–100) displays 0.03% instead of 3%.
- Duration in seconds tagged as milliseconds.
- Bytes/s tagged as bits/s without multiplying by 8.
- Unix timestamps formatted as counts.

### 19.2. Wrong Decimals

Count metrics may require integers; rates may need 1–2 decimals; percentiles do not need excessive meaningless decimal places.

### 19.3. Wrong Axes

Truncated Y-axis min/max exaggerates small fluctuations; dual axes make two unrelated units look directly correlated; log scales do not handle zero/negative values like linear scales; bar charts not starting at 0 can mislead readers.

### 19.4. How to Verify

Compare raw values in Inspect Data, Unit and scale in Standard options, raw threshold values, tooltip/axis labels, and post-transformation output. If raw data is accurate but display is wrong, fix presentation fields; do not tweak the query unintentionally to compensate.

## 20. Layer 4 — Thresholds, Value Mappings, and Colors

### 20.1. Thresholds Apply to Raw Values

If a query returns a 0–1 fraction, a 5% threshold is 0.05. If the query multiplies by 100 and returns 5, the corresponding threshold is 5. Using the wrong scale leaves the panel permanently green or red.

### 20.2. Value Mappings

Mappings such as 0 → OK, 1 → Warning, 2 → Critical must match the backend contract. Never map null or No data to OK.

### 20.3. Color Does Not Prove Query Validity

A red panel may be caused by a unit/threshold mismatch. Verify raw values, field config, and SLOs before declaring an incident.

### 20.4. Pair Colors with Text and Numbers

Display status labels, values, and units so viewers never depend solely on color. Test Unknown, No data, and query error states as well.

## 21. Layer 4 — Visualizations and Plugins

### 21.1. Incompatible Panel Types

- Stat receives multiple series without proper Reduction.
- Gauge lacks Min/Max or proper unit.
- Time series receives non-numeric/non-time fields.
- Table has a frame, but columns are hidden.
- State timeline lacks state mappings.
- Logs panel receives a metric query or vice versa.

### 21.2. Missing or Mismatched Panel Plugins

Dashboards imported from another environment may lack plugins or run different versions. Symptoms: "Visualization not found" panel, missing options, unrecognized JSON fields, or altered appearance after upgrade. Check plugin ID/version and the compatibility matrix; do not randomly strip configuration just to make a panel open.

### 21.3. Query Returns Results, but Panel Is Blank

1. Inspect Query: confirm response contains data.
2. Inspect Data: confirm fields/rows exist.
3. Temporarily switch to Table in a lab panel to inspect raw fields.
4. Check time/numeric fields.
5. Check transformations.
6. Check visualization type and field options.
7. Read panel/plugin errors.

If Table shows data while Time series stays blank, focus on time/numeric fields, frame shape, or visualization settings.

## 22. End-to-End Prometheus Diagnostics

### 22.1. Symptom: Save & test Succeeds, but Panel Shows No data

1. Verify datasource UID/type.
2. Open Prometheus Explore.
3. Run the minimal query:
   ~~~promql
   up
   ~~~
4. If series appear, inspect the label set.
5. Run the target metric without variables.
6. Try a wider time range in an authorized environment.
7. Check scrape targets and sample timestamps.
8. Run the dashboard query after adding variables.
9. Open Query inspector to check the interpolated query.

### 22.2. Example Query

~~~promql
up{job="checkout"}
~~~

If `up=1` exists, yet the following query returns No data:

~~~promql
sum by (service) (
  rate(http_requests_total{env="prod", service="checkout"}[5m])
)
~~~

the cause could be an uninstrumented metric, differing labels, zero traffic, insufficient samples in the rate window, or a time range mismatch.

### 22.3. Separating Absent Metrics from Zero Traffic

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

This expression can return empty when no series exist. If instrumentation emits the series and traffic is 0, the result can be 0. Verify the metric contract and scrape health before mapping.

### 22.4. Checking Stale Data and Scrape Failures

Use `up`, sample timestamps, and target status in Prometheus as permitted. If `up=0`, scraping failed; if the series is absent, check service discovery/target disappearance. Do not rely solely on a single aggregate panel.

## 23. End-to-End Loki Diagnostics

### 23.1. Symptom: Dashboard Log Panel Is Empty

1. Check Loki datasource Save & test.
2. Open Loki Explore.
3. Select a time range known to contain logs.
4. Try the minimal selector:
   ~~~logql
   {service="checkout"}
   ~~~
5. If streams appear, add a filter:
   ~~~logql
   {service="checkout"} |= "error"
   ~~~
6. Inspect actual labels, tenant, and event timestamps.
7. Check pipeline/collector ingest lag.
8. Open dashboard query inspector to compare the interpolated query.

### 23.2. Parsers and Pipeline Filters

If the stream selector returns logs yet `json` or `logfmt` parsers drop everything, check the actual log line format and parser errors. Do not add a parser just because logs look JSON-like; verify the payload.

### 23.3. Raw Logs vs. Metric Queries

LogQL metric queries return numbers such as entries/s; Logs panels render log lines. If using a Time series panel, confirm the query returns a metric vector/range in the right shape and matching unit.

### 23.4. Limits and Volume

Overly broad log queries can return too many lines, hit line limits, or time out. Narrow the time range/selector, use selective labels, and parse only required fields.

## 24. End-to-End Tempo Diagnostics

### 24.1. Symptom: Metrics Have Exemplars/Links, but Trace Does Not Open

Check the Tempo datasource and UID, trace ID, export/storage, sampling policy, tenant, access permissions, retention, and link URL/datasource.

### 24.2. TraceQL Search Returns No Results

Try a simple query using verified service attributes. If the attribute schema is unknown, use the TraceQL builder or Explore supported by the plugin. Do not assume every service instruments `resource.service.name` identically.

### 24.3. Trace Exists, but Span Details Are Missing

Causes include instrumentation not recording attributes, collector processors dropping attributes, sampling/retention, or permissions/response scope. Distinguish presence of the trace tree from recorded detail attributes.

### 24.4. Linking Logs and Traces

Links may rely on Loki derived fields or Tempo datasource trace-to-logs settings. A working metrics panel query does not prove cross-signal links are configured. Inspect datasource-level configs and test with a lab trace/log ID.

## 25. Permission Errors: Testing with Real Users

A dashboard can work for an Admin while failing for a Viewer.

| Check | Admin | Viewer / Actual Role |
|---|---|---|
| Log in to Grafana | PASS/FAIL | PASS/FAIL |
| Open folder/dashboard | PASS/FAIL | PASS/FAIL |
| Query Prometheus datasource | PASS/FAIL | PASS/FAIL |
| Query Loki datasource | PASS/FAIL | PASS/FAIL |
| Query Tempo datasource | PASS/FAIL | PASS/FAIL |
| View correct tenant | PASS/FAIL | PASS/FAIL |
| Open Explore/data links | PASS/FAIL | PASS/FAIL |

Depending on Grafana edition/config, datasource permissions may restrict who can query or manage connections. If the backend receives user identities, results can vary per user. Document the auth mode; never swap in shared admin credentials just to make panels load for everyone.

Never modify tenant headers, datasource proxies, or dashboard variables to read data a user is unauthorized to see. When permissions are missing, ask the owner to grant the appropriate role or confirm policy.

## 26. Controlled Change Testing

1. Save initial state or create a lab copy.
2. Write a specific hypothesis.
3. Select one small change.
4. Test using Save & test / Explore / Query inspector.
5. Compare raw results and visualization.
6. Verify with the intended role.
7. Record results and evidence.
8. Roll back if the hypothesis fails or scope exceeds targets.
9. Promote to production only through review workflows.

**Example good hypothesis:** "Panel shows No data because variable `service` uses an exact matcher while allowing multi-select. Switching to an appropriate regex matcher will make the interpolated query match both checkout and payment; the datasource remains unchanged."

Do not change password, URL, query, and panel type simultaneously; that introduces unisolated changes that can cause downtime or obscure the true root cause. When saving screenshots or sharing inspector outputs, mask tokens, cookies, headers, and sensitive endpoints; never store raw logs/traces containing PII without authorization.

## 27. Case Study — Checkout Dashboard Shows No data After Deployment

### 27.1. Context

A checkout dashboard includes a Prometheus HTTP 5xx ratio panel, a Loki recent error logs panel, and a Tempo link opening traces from exemplars. After deploying to staging:
- The Prometheus panel has data.
- The Loki panel is empty.
- The Tempo link reports trace not found.

### 27.2. Initial Hypothesis

Do not conclude all three datasources are down because the Prometheus panel works. Loki may have a wrong UID, tenant, label, or time range; Tempo may have a wrong UID, sampling, trace ID, or link configuration; cross-signal settings may be configured outside the dashboard JSON.

### 27.3. Gathering Evidence

1. Verify datasource UIDs and run Save & test individually.
2. Open Loki Explore with matching tenant and time range.
3. Test selector `service=checkout`.
4. Compare staging labels against production.
5. Check Loki ingest lag.
6. Check Tempo datasource UID.
7. Look up a trace ID in Tempo Explore using an authorized account.
8. Check sampling and retention.
9. Inspect Query inspector / Network for each panel/link.
10. Inspect datasource-level derived fields / trace-to-logs settings.

### 27.4. Assumed Lab Findings

- Prometheus: `metrics-staging` UID is correct.
- Loki: dashboard still references `logs-prod`; Save & test on `logs-staging` passed, but the panel was not using it.
- Tempo: the trace ID belonged to production, so it does not exist in the staging tenant.
- Datasource links: staging Tempo was not selected in derived-field configuration.

### 27.5. Controlled Remediation

Update the Loki UID on the right panel/target per the source of truth; choose a trace ID belonging to staging; verify retention/sampling; update derived-field mappings via managed configuration; test each flow with a staging Viewer role; record diff, owner, and rollback plan.

**Lesson:** A multi-signal dashboard has no single "connection status." Verify each datasource, target, tenant, and link individually.

## 28. Lab A — Distinguishing Connection Errors from Query Errors

**Goal:** Determine whether requests fail to reach the backend or queries are rejected by the backend.

1. Open the lab Prometheus datasource.
2. Record the authorized UID, type, and URL.
3. Run Save & test.
4. Run `up` in Explore.
5. Test a query with a non-existent metric or wrong label in the lab.
6. Compare Save & test errors against query outcomes.
7. Open Query inspector and record sanitized HTTP status/body.
8. Document which cases are connection issues versus query/No data issues.
9. Restore a valid query.

**Pass criteria:** Never use "datasource error" as a blanket label for both network issues and PromQL issues.

## 29. Lab B — Distinguishing Authentication from Authorization

**Goal:** Identify invalid credentials versus missing permissions without using Admin to bypass policy.

1. Use two provided lab accounts: one test admin role and one Viewer.
2. Open the same dashboard and datasource.
3. Record Grafana login status.
4. Run queries under granted permissions.
5. If 401/403 occurs, identify the request layer from sanitized inspector/logs.
6. Inspect datasource permissions and backend tenant under lab admin rights.
7. Do not swap Viewer credentials for admin credentials.
8. Document differing outcomes between authentication and authorization.

**Pass criteria:** Explain how a user can view a dashboard yet be denied querying a datasource or tenant.

## 30. Lab C — Valid Query, Broken Visualization

**Goal:** Separate data frame errors from panel configuration errors.

1. Create a Prometheus panel returning `error_ratio = 0.03`.
2. Open Query inspector and confirm the raw value.
3. Switch to Table visualization and Inspect Data.
4. Switch to Stat.
5. Check Percent (0.0–1.0) unit and raw threshold values.
6. Intentionally apply the wrong unit in the lab to observe the effect.
7. Inspect decimals and color.
8. Try a rename field transformation and observe whether overrides still match.
9. Restore valid configuration.

**Pass criteria:** Demonstrate that the query returns valid data while the fault lies in unit/field/visualization settings.

## 31. Lab D — Diagnosing No data in Loki and Tempo

**Goal:** Distinguish label, time range, ingestion, and sampling issues.

1. Run a minimal Loki selector in Explore.
2. Add error filters step-by-step.
3. Check event timestamps and time range.
4. Look up a demo trace ID in Tempo.
5. Run TraceQL using verified service attributes.
6. Compare results with an authorized lab account.
7. Check tenant and sampling/retention.
8. Document the specific cause for each No data case.

**Pass criteria:** Do not declare Loki/Tempo down based solely on an empty panel.

## 32. Lab E — Diagnosing Mixed Panels and Cross-Signal Links

**Goal:** Inspect each target and link independently.

1. Create a Mixed lab panel with Prometheus query A and Loki query B.
2. Open Query inspector and record status/refId per target.
3. Intentionally set a non-existent datasource UID for B in the lab copy.
4. Observe A continuing to return data while B fails.
5. Restore the valid UID.
6. Create a data link to open a Tempo trace using a demo trace ID.
7. Check Tempo datasource/tenant and link target.
8. Document that panel A succeeding does not prove B or Tempo links work.

**Pass criteria:** Inventory panel-level, target-level datasource references, and external datasource/link configurations.

## 33. Symptom-Based Troubleshooting Reference

| Symptom | Priority Layer | Evidence to Gather |
|---|---|---|
| Save & test timeout | Connection | URL, DNS, proxy, TLS, backend health |
| Certificate verify failed | Connection | CA chain, SAN, expiry, system clock |
| Connection refused | Connection | Host/port/listener/network policy |
| 401 from datasource | Authentication | Auth mode, credential validity, request origin |
| 403 for one user | Authorization | Grafana RBAC, datasource permission, tenant |
| Admin can query, Viewer cannot | Authorization | Test identity, backend policy, passthrough |
| Data source not found | Reference/connection config | Datasource UID/type/org |
| PromQL parse error | Query | Syntax, function, selector |
| LogQL selector empty | Query/data availability | Labels, tenant, event time, ingest |
| TraceQL empty | Query/data availability | Attributes, sampling, retention, tenant |
| Query runs but shows No data | Query | Labels, variables, range, stale/ingest |
| Query A runs, B errors | Query/dependency | Mixed target RefId and datasource UID |
| Variable dropdown empty | Query/authorization | Variable datasource, query, permission |
| Query Inspector has data, panel blank | Visualization | Data frame, time/numeric fields, plugin |
| Table accurate, Time series wrong | Visualization | Frame format, timestamp, numeric type |
| Value accurate, % wrong | Visualization | Unit scale, query multiplier |
| Panel permanently red | Visualization | Raw values, thresholds, field override |
| Stat green on No data | Visualization/semantics | Null mapping, No data state |
| Transformation drops rows | Visualization/data processing | Join key, filter, order |
| Plugin visualization not found | Visualization/plugin | Plugin ID/version |
| Imported dashboard fails on one panel | Dependency | Plugin, library UID, datasource refs |
| Logs/traces link fails to open | Cross-signal | Derived fields, Tempo UID, tenant, trace ID |
| One panel slower than others | Query/performance | Query duration, cardinality, response size |
| Query returns partial result | Query/backend | Per-target errors, shard/tenant warnings |
| Wrong environment data | Reference/config | Datasource UID mapping and endpoint |
| Error occurs only after changing variable | Query | Interpolation, multi-value, All |
| Panel right for Admin, wrong for Viewer | Authorization | Identity passthrough, permissions, tenant |
| No data at right edge | Time/ingestion | Now delay, scrape/ingest lag, timezone |
| Alert fired, panel unchanged | Time/architecture | Alert eval vs dashboard query/refresh |

## 34. Self-Check Questions

**Question 1.** What are the four main error layers covered in this lesson?

**Question 2.** Why does a passing Save & test not prove the dashboard works properly?

**Question 3.** Why might a DNS error in a Grafana container fail to reproduce from your laptop?

**Question 4.** Where do browser-direct and server-side proxy modes differ for network diagnostics?

**Question 5.** Where should a certificate hostname mismatch be fixed?

**Question 6.** How does authentication differ from authorization?

**Question 7.** Why does an Admin query succeeding not prove a Viewer has permissions?

**Question 8.** What do 401 and 403 generally indicate, and why must you identify the request layer?

**Question 9.** What symptoms can an incorrect tenant header produce?

**Question 10.** If a dashboard has Loki panels but uses a Prometheus variable query, what can a variable error cause?

**Question 11.** Which datasource references must be checked on a Mixed panel?

**Question 12.** Why can valid PromQL still return No data?

**Question 13.** Why might `rate(counter[10s])` lack enough samples?

**Question 14.** If a LogQL stream selector returns results yet adding a parser returns empty, what should you inspect?

**Question 15.** Can sampling or retention cause Tempo not to find a trace?

**Question 16.** How do zero, No data, null, and stale differ?

**Question 17.** If the data frame is valid yet the panel is blank, what should you check?

**Question 18.** Why is a Hide field transformation not a security boundary?

**Question 19.** What value should a 5% threshold use if the raw query returns a fraction?

**Question 20.** Why is Query inspector more useful than just reading the panel error message?

**Question 21.** What can cause a panel to lag even when backend queries are fast?

**Question 22.** When an error occurs on only one RefId of a Mixed panel, what should you do?

**Question 23.** Why can a metrics → traces link break even when the Prometheus query runs?

**Question 24.** Why should you change only one factor at a time when troubleshooting?

**Question 25.** When should you escalate to an owner/admin instead of fixing it yourself?

### Answer Key

1. Connection, authentication/authorization, query, and visualization.
2. It only checks basic health/connectivity; it does not verify every query, variable, tenant, user, or panel.
3. Because server-side requests execute inside a different network namespace/container.
4. Direct requires browser routing/CORS; proxy requires Grafana server routing to the backend.
5. Certificate/SAN/CA trust and backend hostname; never disable TLS verification long-term.
6. Authentication verifies identity; authorization determines permissions.
7. Admins hold broader permissions, and backend passthrough/tenant scopes may differ.
8. 401 usually indicates credential/identity issues; 403 indicates policy/permission denial; proxies/backends can transform status codes.
9. 403, empty results, or querying the wrong tenant depending on backend behavior.
10. Empty dropdowns or panels receiving invalid variable values.
11. Panel-level and every target-level datasource, plus related variables, annotations, and links.
12. Wrong labels, time range, tenant, absent metric, scrape lag, or variable interpolation.
13. A window shorter than the scrape cadence may lack enough samples.
14. Actual log format, parser syntax, and pipeline stage ordering.
15. Yes; sampling can drop spans, and retention can expire traces.
16. Zero is a measured value of 0; No data means no results; null means missing field/point; stale means data is no longer updating.
17. Field types, time/numeric fields, transformations, units, and panel plugins.
18. It only alters presentation; underlying payloads/backend data may remain present.
19. 0.05.
20. It shows the exact dispatched request/query, response, timing, and failing target.
21. Rendering overhead, excessive rows/series, transformations, or browser/plugin limits.
22. Inspect the individual RefId, UID, and response/error; do not assume the entire panel or source is broken.
23. Tempo UID, trace ID, derived fields, tenant, or datasource-level configuration.
24. To isolate the root cause and roll back accurately.
25. When fixes require admin/backend rights, credential rotation, network/proxy changes, tenant updates, or out-of-scope production changes.

## 35. Pre-Closure Checklist for Grafana Errors

- [ ] Record dashboard UID, panel ID/title, datasource type/UID, and error timestamp.
- [ ] Classify the error into connection, auth/authorization, query, or visualization.
- [ ] Check from the actual execution point: browser, Grafana server, or proxy.
- [ ] Verify URL, DNS, port, TLS, and authorized routes.
- [ ] Never disable TLS verification as a permanent workaround.
- [ ] Distinguish Grafana login from datasource/backend authentication.
- [ ] Verify authorization at Grafana, datasource, and backend tenant levels.
- [ ] Never use Admin results as proof for Viewer access.
- [ ] Verify datasource UID/type and plugin version.
- [ ] Check panel-level and every target-level datasource.
- [ ] Check variable, annotation, and Library panel references.
- [ ] Run a minimal query in Explore.
- [ ] Inspect the interpolated query in Query inspector.
- [ ] Verify labels, metric names, and field schemas.
- [ ] Check time range, timezone, Now delay, and ingestion lag.
- [ ] Distinguish zero, No data, null, stale, and error.
- [ ] Verify scrape interval/rate window for Prometheus.
- [ ] Verify event time/ingestion for Loki.
- [ ] Verify sampling/export/retention for Tempo.
- [ ] Inspect every RefId in Mixed panels.
- [ ] Inspect responses/data frames in Inspect Data.
- [ ] Confirm transformations do not unintentionally drop fields/rows.
- [ ] Verify field types, units, decimals, thresholds, and mappings.
- [ ] Verify visualization plugin/type and version.
- [ ] Measure query duration, response size, and browser rendering.
- [ ] Test with the intended user/role.
- [ ] Keep secrets/PII out of inspector captures, screenshots, and tickets.
- [ ] Make one hypothesis-driven change at a time and record evidence.
- [ ] Prepare a rollback plan before editing queries/configs/panels.
- [ ] After remediation, retest affected Prometheus, Loki, Tempo, and cross-signal links.
- [ ] Document the root cause, blast radius, and verification results.

## 36. Official References

The following pages serve as starting points for cross-referencing your specific Grafana version, plugins, and organizational deployment:

1. **Grafana — Troubleshoot dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/troubleshoot-dashboards/ — common dashboard, query, and display issues.
2. **Grafana — Data sources:** https://grafana.com/docs/grafana/latest/datasources/ — datasource management, configuration, and connection testing.
3. **Grafana — Explore:** https://grafana.com/docs/grafana/latest/visualizations/explore/ — running standalone queries and investigating metrics/logs/traces.
4. **Grafana — Panel inspector:** https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/ — Inspect data, query, stats, and response.
5. **Grafana — Query inspector:** https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-inspector/ — inspecting query requests and responses.
6. **Grafana — Data source permissions:** https://grafana.com/docs/grafana/latest/administration/data-source-management/data-source-permissions/ — managing datasource access permissions, depending on edition.
7. **Grafana — Configure authentication:** https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/configure-authentication/ — authenticating Grafana users.
8. **Grafana — Configure authorization:** https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/ — roles and permission models.
9. **Prometheus — Querying basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/ — selectors, range vectors, and PromQL.
10. **Prometheus — Query functions:** https://prometheus.io/docs/prometheus/latest/querying/functions/ — `rate()`, `increase()`, and related functions.
11. **Grafana Loki — LogQL:** https://grafana.com/docs/loki/latest/query/ — stream selectors, filters, and metric queries.
12. **Grafana Tempo — TraceQL:** https://grafana.com/docs/tempo/latest/traceql/ — querying spans and traces.

URLs, menus, and exact capabilities vary across Grafana versions, editions, plugins, and backends. Always consult documentation matching your running version; do not treat lesson examples as substitutes for your live environment's contracts/APIs.

## 37. Key Takeaways

**Four error categories require four distinct proofs.** Connection asks whether Grafana can reach the backend; authentication/authorization asks who is connecting and what they are allowed to do; query asks whether the backend understands and returns accurate data; visualization asks whether Grafana interprets the data frame correctly. A single display issue can span multiple layers, so locate **the first failing request** and gather evidence at that exact layer.

**Save & test, Explore, Query inspector, and Inspect Data answer different questions.** Save & test verifies basic health; Explore isolates queries; Query inspector reveals requests and responses; Inspect Data exposes fields and values; browser/server/backend logs pinpoint network or permission layers when needed. Use the right tool and test with actual roles.

**Good diagnostics change little and prove clearly.** Do not rotate credentials to fix a label mismatch, do not rewrite PromQL to fix DNS, do not alter thresholds to mask No data, and do not use Admin to bypass permissions. Once the root cause is identified, document the scope, apply the fix, test all affected Prometheus/Loki/Tempo signals, and prepare a rollback if needed. A trustworthy dashboard does more than look good: it helps operators know **where data comes from, which permissions are in play, which query actually ran, and why the result is rendered that way**.
