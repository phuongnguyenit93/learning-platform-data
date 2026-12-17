# Identifying Actual Data Remaining in a Snapshot

When an operations team wants to share a Grafana chart with a partner or external supporter, a **snapshot** is an appealing choice: the recipient can view an interactive copy at the time of capture without needing direct access to Prometheus, Loki, or Tempo. However, a snapshot is **not a pixel-only screenshot**. To redraw the chart, a snapshot can retain data points, series names, labels, and some presentation metadata. Stripping queries or panel links **does not mean all data has been anonymized**.

This lesson belongs to the **Sharing and Access Control** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, access control, and provisioning to analyze system incidents. This lesson focuses on **identifying actual data remaining in a snapshot**: comparing data before and after capture, distinguishing stripped configuration from still-embedded values, assessing sensitive-information inference risks, and establishing a controlled sharing workflow.

> **Safety Rule:** Treat every snapshot as a **published copy of data exposed to anyone who can open the URL**. Although Grafana tries to strip sensitive elements such as queries and panel links, **data values and displayed series names can still remain**. Never rely on hiding legends, collapsing panels, changing colors, showing only a Stat panel, or removing queries to conclude the payload lacks sensitive information. Inspect the **generated snapshot** before distributing the link.

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Define a dashboard/panel snapshot and distinguish it from an **internal link**, **externally shared live dashboard**, **PDF/PNG**, and **dashboard JSON export**.
2. Explain why a snapshot must retain a queried dataset to recreate charts.
3. Name the groups of information that can remain in a snapshot: **numeric samples, timestamps, series names, labels, field values, text, and display metadata**.
4. Distinguish elements Grafana typically strips—such as metric/template/annotation queries and panel links—from data already present in query results.
5. Recognize information leakage risks from **Prometheus labels**, especially service, hostname, namespace, region, customer identifiers, and business metric values.
6. Separately evaluate panels sourcing data from **Loki logs** and **Tempo traces**, without assuming all behave identically to Time series in snapshots.
7. Distinguish data still on the backend from data embedded in the snapshot and new data generated after capture.
8. Understand differences between snapshots stored on an **internal Grafana instance** vs. published to an **external snapshot host**.
9. Explain why existing dashboard/datasource/tenant permissions **do not stop someone with the snapshot URL** from reading published data.
10. Inspect snapshots using the UI and browser developer tools on **authorized lab data**, not merely by looking at the rendered visual.
11. Select expiration durations, manage the snapshot inventory, and delete from the proper storage location.
12. Design dashboards/metrics to **minimize data before snapshotting** and test access controls.
13. Respond properly when a snapshot containing unintended information has already been shared.
14. Apply approval checklists, hands-on labs, and self-check questions to sharing workflows.

## 2. What Is a Snapshot?

In Grafana, a **snapshot** is a point-in-time representation of a dashboard or panel at creation time. Instead of requiring viewers to re-query Prometheus/Loki/Tempo using the creator's credentials, the snapshot stores the data needed to reconstruct the captured content.

### 2.1. Live Data Flow

~~~mermaid
flowchart LR
    U["Authorized Viewer"] --> G["Grafana dashboard"]
    G --> P["Prometheus"]
    G --> L["Loki"]
    G --> T["Tempo"]
    P --> G
    L --> G
    T --> G
    G --> V["Fresh values per time range"]
~~~

In a normal dashboard, reading data depends on the viewer, datasource configuration, backend authorization, tenant, and data presence.

### 2.2. Snapshot Flow

~~~mermaid
flowchart TD
    B["Dashboard + queries"] --> Q["Query sources at capture time"]
    Q --> R["Returned data results"]
    R --> S["Create snapshot<br/>display config + data needed to draw"]
    S --> H{"Where is the snapshot stored?"}
    H --> I["Grafana instance<br/>local snapshot"]
    H --> E["External snapshot host<br/>if enabled"]
    I --> C["Anyone who can open the URL"]
    E --> C
    C --> D["Views embedded data<br/>not a live source query"]
~~~

A snapshot is not a new connection into the recipient's backend systems. It **packages an already-obtained result** for display in a shared context.

### 2.3. Point-in-Time Capture, Not a Copy of Everything

A snapshot is not:
- A copy of the entire Prometheus TSDB.
- A copy of the entire Loki log store or Tempo trace store.
- A full export of datasource secrets/configuration.
- A live dashboard refreshing under the viewer's permissions.
- A temporary authorization mechanism for the underlying system.

It generally holds only the results needed to reproduce the captured dashboard/panel. Yet **"only" can still mean thousands of data points or sensitive labels**.

## 3. Comparing Snapshots with Other Sharing Formats

| Format | Where does displayed data come from? | Viewer needs source permissions? | Freshness |
|---|---|---|---|
| **Internal dashboard link** | Queries datasource via current Grafana mechanism | Usually requires Grafana permissions and backend policy | Live per time range |
| **Dashboard/panel snapshot** | Results embedded at capture time | Does not need original datasource permissions to read published payload; URL/network policy still matters | Static per capture |
| **Externally shared dashboard** | Grafana external sharing mechanism, depending on mode/config | Differs from internal dashboard permissions; requires separate security review | Can serve updated data, not a snapshot by default |
| **PNG/screenshot** | Rendered pixels | File recipient needs no datasource permissions | Static image, harder to extract raw points yet still exposes text/numbers |
| **PDF report** | Content rendered into a file | File recipient needs no datasource permissions | Static at export time |
| **Dashboard JSON export** | Dashboard definition, queries/config per export mode | JSON itself needs no permissions to read; running queries requires datasources | Does not carry full time-series results like a snapshot |
| **Copy dashboard** | New dashboard definition pointing to datasources | Still queries per current permissions and backend | Live if queries are permitted |

**Important:** Do not conflate a **snapshot** with an **externally shared live dashboard**. Both can let outsiders view content, yet their data delivery mechanisms, update timing, and risk surfaces differ.

### 3.1. "I Don't See an Edit Button" Does Not Prove Data Is Safe

Snapshots generally disallow editing the original dashboard. That does not erase embedded values. Viewers can still read numbers, series names, timestamps, and displayed elements of the capture.

### 3.2. "I Don't See the Query" Only Confirms Part of the Story

Grafana states that snapshots strip sensitive information **such as queries and panel links**. That reduces exposure of PromQL/LogQL/TraceQL, yet does not erase returned query values. A result containing confidential data remains confidential data.

## 4. What Is Typically Stripped When Creating a Snapshot?

According to Grafana's snapshot sharing documentation, the snapshot mechanism is designed to strip query-related details and certain links while retaining the data content needed for presentation.

| Component | General expectation | What to verify in your actual version |
|---|---|---|
| **Metric query/PromQL** | Stripped from the shared snapshot | No sensitive query text remains in the actual payload |
| **Template variable query** | Stripped or inactive as live queries | Whether selected names/values remain visible |
| **Annotation query** | Stripped as a query for fetching more data | Whether annotation data rendered prior to capture remains |
| **Panel links** | Stripped by Grafana snapshot functionality | No links containing internal domains/UIDs/tokens remain |
| **Datasource credentials** | Not needed in exports to read embedded data | Verify zero tokens, headers, or passwords exist |
| **Panel results** | Must exist to recreate interactive visuals | What data fields, labels, text, and timestamps remain |
| **Series names** | May be retained to display series names | Whether they contain service, customer, host, tenant, route, etc. |
| **Titles and displayed text** | May still be present | Whether they reveal internal information |

Do not turn the table above into an invariant guarantee across all plugins/versions. **Inspect each created snapshot**, especially when custom panels, transformations, tables, text panels, or logs/traces are involved.

### 4.1. "Query Stripped" Does Not Mean "Anonymized"

For example, a metric query might filter by:
- service = checkout.
- namespace = production-payments.
- customer tier = enterprise.
- region = eu-west-1.

Even with the query stripped, **legends or data frame labels** can still contain the corresponding values. Recipients can infer architecture, customer segments, or per-region performance purely from the results.

### 4.2. "Panel Links Stripped" Does Not Erase Other Text Strings

If a Text panel contains internal paths, support addresses, cluster names, or manually written links, do not assume those strings are removed simply because standard panel links were stripped. Read what the snapshot displays and inspect the payload.

### 4.3. Do Not Over-Infer About Unseen Fields

If a field is not visible in the snapshot UI, it **may have been removed**, or it may still sit in the received data without the visualization showing it directly. Verify the actual payload rather than guessing by eye.

## 5. Data Group One: Numeric Values and Timestamps

A Time series panel typically contains:
- Timestamps.
- Measured values at each timestamp.
- Multiple series.
- Field names.
- Units/formats.
- Labels or series display names.

### 5.1. Illustrative Example of Embedded Data

The JSON sample below is an **illustrative model**, not the official JSON schema of every Grafana snapshot:

~~~json
{
  "panelTitle": "Checkout request rate",
  "timeRange": {
    "from": "2026-12-08T14:00:00Z",
    "to": "2026-12-08T14:05:00Z"
  },
  "series": [
    {
      "name": "checkout / prod / apac",
      "unit": "requests/s",
      "points": [
        [120.5, "2026-12-08T14:00:00Z"],
        [158.2, "2026-12-08T14:01:00Z"],
        [182.1, "2026-12-08T14:02:00Z"]
      ]
    }
  ]
}
~~~

Even without PromQL, the viewer learns the system has a `checkout` service running in `prod` in `apac` with a request rate around 120–182 requests/s at a concrete point in time.

### 5.2. Numeric Data Points Can Be Confidential

Even if every label is renamed to "Series A," the numbers can still reflect:
- Revenue per minute.
- Order volume.
- Traffic of a specific customer.
- Active account counts.
- Error rates during an outage.
- Infrastructure capacity or utilization.

**Removing names does not make values public.** Classify the sensitivity of both numbers and metadata.

### 5.3. Timestamps Also Convey Information

A chart can reveal:
- Peak hours.
- Downtime windows.
- Rollout timestamps.
- System activity cadence.
- Business batch processing times.

If timing is sensitive, adjust the window prior to snapshotting rather than merely hiding the time axis.

### 5.4. Snapshots Do Not Automatically Drop "Unseen" Data Points

A chart only draws a handful of axis ticks/labels on screen. The payload required to plot it can contain far more points than the labels visible to your eye. **Do not use visually counted points to estimate how much data is being shared.**

## 6. Data Group Two: Series Names and Labels

Grafana documentation explicitly notes that **series names** are among the content retained in snapshots. In Prometheus, series names are commonly built from the metric name and labels. Labels themselves are a very common source of metadata leaks.

### 6.1. Examples of Label Keys

| Label or field | Synthetic example | Risk |
|---|---|---|
| `service` | `checkout-api` | Reveals internal component names |
| `namespace` | `prod-payments` | Reveals architectural partitioning |
| `instance` | `10.4.8.25:8080` | Reveals internal IP and port |
| `pod` | `checkout-7bdc9d-v2t8q` | Reveals workload/deployment names |
| `region` | `eu-central-1` | Reveals deployment locations |
| `customer_id` | `customer-381` | Reveals customer identifiers |
| `tenant` | `enterprise-b` | Reveals customer partitioning |
| `http_route` | `/internal/settlements` | Reveals internal operations |
| `version` | `2026.12.08-rc1` | Reveals deployed versions |
| `job` | `nightly-reconciliation` | Reveals schedules and job types |
| `error_type` | `permission_denied` | Reveals error characteristics |

Example names are synthetic data and do not represent a real system.

### 6.2. Hiding the Legend Is Not Removing Labels

In Grafana, authors can:
- Change display names.
- Hide the legend.
- Hide fields in tables.
- Limit rendered series counts.
- Apply transformations.
- Sort, filter, and format data.

These actions serve presentation; **not every action guarantees removing values from the generated payload**. If a label must never be shared, remove it via a trusted query or data transformation and then **verify the final snapshot**.

### 6.3. Watch Out for Identifying Labels

`customer_id`, `user_id`, `email`, `account_id`, or `trace_id` can be sensitive even if they look like technical strings. A snapshot showing the error rate of a single customer can still create privacy or contractual risks.

### 6.4. Series Names Can Carry Label Values

Example legend template:

~~~text
{{service}} / {{namespace}} / {{instance}}
~~~

If the panel generates names like:
- checkout / prod-payments / 10.4.8.25:8080
- payment / prod-payments / 10.4.8.31:8080

then "removing PromQL" does not hide the IPs that already appear inside the series names.

## 7. Data Group Three: Tables and Field Values

Table visualizations can show metrics row by row and column by column: service, queue, environment, error code, request path, customer tier, owner, or timestamp.

### 7.1. Sensitive Case

Example table before capture:

| Customer | Service | Failed orders | Last failure |
|---|---|---:|---|
| C-001 | checkout | 37 | 14:03 UTC |
| C-002 | checkout | 2 | 14:05 UTC |

Even after SQL or PromQL queries are stripped, **customer identifiers, failure counts, and timestamps** can remain in the embedded table data.

### 7.2. Field Types and Display Names

A field named:
- `tenant_name`.
- `billing_project`.
- `database_cluster`.
- `internal_owner`.

can also cause leaks. Do not read only cell values; inspect **headers, field names, units, and display names**.

### 7.3. Transformations Are Not a Security Boundary

A transformation that merely hides columns to focus the reader is not equivalent to a data-sanitization policy. Depending on snapshot/plugin mechanics, post-transform vs. intermediate data can differ. Inspect the actual snapshot output.

### 7.4. How to Reduce Risk

Replace detailed tables with aggregated summaries:
- Request counts by non-sensitive groups.
- Errors by category instead of by customer.
- SLA summaries instead of account lists.
- Results by broad region instead of internal hostnames/IPs.

Define the recipient audience before choosing the level of detail.

## 8. Data Group Four: Text Content and Dashboard Metadata

Metrics are not the only sensitive parts. A dashboard may contain:

- Title: "Production settlement pipeline — internal".
- Description containing system names, ticket numbers, or on-call contacts.
- Text panels containing runbooks, internal URLs, or architecture notes.
- Tags, service/region field names.
- Time range tied to an incident.
- Annotation text, depending on storage and snapshot mechanics.
- Field names and values displayed in Stat/Table panels.

### 8.1. Dashboard Title Is Also Data

For example, "Bank Partner A — failed payments 13:00–14:00" exposes both the partner and the incident window even if charts are blurred. Use neutral titles suited for the target audience.

### 8.2. Text Panels Can Expose Non-Standard Links

Stripping standard panel links does not guarantee every author-typed URL inside a Text panel will be removed. If the snapshot renders text blocks, review them like any published document.

### 8.3. Annotations: Distinguish Queries from Displayed Data

An annotation query may be stripped, yet **you should not infer that previously rendered markers/titles/text automatically disappeared**. Inspect the created snapshot to see whether "Deploy version X" markers, incident notes, or annotation text remain.

### 8.4. Dashboard Variables: Query vs. Selected Value

A snapshot may no longer run the query fetching variable options, yet filters/names/values selected prior to capture can still be reflected in titles, series names, or returned data. Never assume a selected tenant is completely hidden.

## 9. Data Group Five: Log Contents from Loki

Grafana dashboards can use **Loki** to display logs. If a visualization supports snapshots and embeds log results, displayed content can include:
- Raw log lines or parsed messages.
- Log levels.
- Timestamps.
- Service/namespace labels.
- Trace ID, request ID, span ID.
- HTTP path, status, error reason.
- Structured metadata depending on pipeline and configuration.

### 9.1. Dangerous Log Example

~~~json
{
  "ts": "2026-12-08T14:05:00Z",
  "service": "checkout",
  "level": "error",
  "message": "payment rejected",
  "email": "demo-user@example.invalid",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "customer_ref": "C-001"
}
~~~

This is demo data. If a real panel contains emails, tokens, payment details, or personal identifiers, removing the LogQL query from the snapshot does **not** make the log line safe.

### 9.2. Filter Queries Are Not Sanitizers

~~~logql
{env="prod", service="checkout"} |= "error"
~~~

The query above selects lines containing the word "error"; **it does not strip emails/tokens** from inside those lines. To share publicly, generate aggregated data or sanitize at a verified source/pipeline.

### 9.3. Use Aggregated Metrics Instead of Raw Logs

For example, if the label contract allows:

~~~logql
sum by (service) (
  rate({env="demo", service=~"checkout|payment"} |= "error" [5m])
)
~~~

The result is log entries/s per service, not raw log lines. Even so, service names and log volumes still require evaluation. Label the panel clearly as **log rate**, not request failure ratio.

### 9.4. Some Panels/Plugins Have Snapshot Limitations

Do not claim every Logs panel or custom visualization produces a full snapshot. Compatibility varies by Grafana version/plugin and publish destination. Test on your actual version and evaluate the actual captured content.

## 10. Data Group Six: Traces and Span Metadata from Tempo

Traces can expose internal execution flows far beyond what an aggregated metric reveals.

### 10.1. Potentially Sensitive Fields in Traces

- Service name and operation/span name.
- Span timing.
- HTTP route.
- Database statements or table/collection names.
- Peer hostnames and endpoints.
- Exception types/messages.
- Business attributes.
- Trace ID/span ID.
- Attributes containing user IDs, tenant IDs, or request payloads (if instrumented unsafely).

### 10.2. Illustrative Tempo Query

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

If a snapshot-compatible panel renders trace results, evaluate specifically which **data frames/span attributes** remain in the capture. Do not assume removing TraceQL means all tracing data is gone.

### 10.3. A Single Trace Is Not a Safe Summary

Opening an individual request trace can reveal:
- Service-to-service relationships.
- Database dependencies.
- Per-tenant errors.
- Latency of a specific transaction.
- Business message flows.

To communicate overall performance, prefer **aggregated metrics** over snapshots of detailed trace views when lacking publication approval.

### 10.4. A Trace ID Is Not a Credential, Yet Still Carries Risk

A Trace ID is usually just an identifier. However, it can link to further logs/traces in environments where the recipient has separate permissions, increasing data-correlation exposure. Avoid sharing IDs when not serving an approved purpose.

## 11. "Visible Metrics" Does Not Mean "Only What the Eye Sees"

Grafana documentation phrases this as **retaining visible metrics and series names**. When assessing security, inspect the **data model sufficient to render**, not just a visual screenshot.

### 11.1. Resolution and Data Point Example

A panel is 800 pixels wide with a 24-hour time range and a query returning 1,440 samples per series. The X-axis might show only a few dozen ticks. Viewers cannot read every numeric value visually, yet the capture can hold many values to plot curves and drive tooltips.

The exact point count can depend on:
- Query results.
- Max data points and query step.
- Transformations.
- How the snapshot is created.
- Panel/plugin.

**Do not assume a small chart shares only a few data points.**

### 11.2. Disabled Legend

Not displaying a legend does not prove series names or labels were removed from the embedded data.

### 11.3. Fields Hidden via Configuration

Hide/Organize fields are presentation tools; treat them as data-removal measures only after **verifying the final payload no longer contains those values**.

### 11.4. Query-Level Aggregation Beats UI Hiding

If a panel only needs total traffic per environment, write a query returning only environment totals rather than returning every hostname and hiding hostnames in the legend. Data never sent to the snapshot reduces the exposure surface.

## 12. Where Do Snapshots Store Data?

Grafana supports publishing snapshots with options depending on the deployment environment.

### 12.1. Local Snapshot

A local snapshot is stored via the current **Grafana instance**. "Local" refers to storage/hosting location; **it does not automatically mean private**. If the Grafana instance or snapshot endpoint is reachable from the Internet, the snapshot can be viewed by anyone holding the path under actual host/network policies.

Checks:
- Snapshot hostname.
- Reverse proxy and network exposure.
- Auth/anonymous policies enforced on that specific endpoint.
- Who has the URL and network reachability to the host.
- Instance expiry/deletion mechanisms.

### 12.2. External Snapshot

Grafana can publish to an external snapshot service such as **snapshots.raintank.io** when that option is supported and enabled. In that case, rendering data is transmitted to a host outside the internal backend boundary.

Checks:
- Is the feature enabled?
- Does organizational policy allow transferring data externally?
- Under which jurisdiction/data policy does the external host operate?
- Can the URL be forwarded to others?
- What are the retention lifespan and deletion permissions?

Per current Grafana documentation, the `snapshots.raintank.io` option is **disabled by default in Grafana Cloud**, and publishing snapshots containing **custom panels** to this host has limitations. Do not try to enable the feature to bypass organizational policy.

### 12.3. The Two Host Types Do Not Share Lifecycles

Once a snapshot is published externally, editing/deleting the source dashboard or changing the backend will not necessarily delete the external copy. Manage snapshots at the exact location where they were published and verify the outcome.

### 12.4. A URL Is a Publication Channel

A snapshot URL can be:
- Forwarded in chat/email.
- Pasted into tickets.
- Recorded in browser history.
- Logged in proxy logs.
- Screenshotted or saved into documents.

Do not treat an "unguessable link" as a security control replacing data classification and approval.

## 13. Grafana/RBAC Permissions Before and After Creating a Snapshot

### 13.1. Before Creation

The snapshot creator has permissions to open the dashboard and query datasources per their role. The backend may enforce tenant isolation, datasource permissions, or RBAC.

### 13.2. After Creation

Once results are embedded and the link is shared, snapshot readers **do not need to query the original backend directly** to read published values. Therefore:
- Revoking the creator's datasource permissions does not automatically delete embedded data.
- Deleting a metric from Prometheus does not automatically delete the snapshot.
- Changing tenant policies later does not automatically remove already-shared figures.
- Someone without original dashboard permissions can still read the snapshot if they have the URL and reachability to the snapshot host.

Protections on the snapshot host can vary by deployment. Still, **never rely on original backend RBAC to protect data already turned into a snapshot copy**.

### 13.3. Sharing a Link Differs from Granting Permissions

Sending an internal dashboard link does not grant dashboard view permissions. Sending a snapshot link can create a channel for reading embedded data independent of original datasource permissions. These two actions require different approval workflows.

### 13.4. Securing Snapshot Creation

Restrict who is allowed to:
- Capture/publish snapshots.
- Publish to an external host.
- List and manage snapshots.
- Delete snapshots.
- View the data to be published in the dashboard beforehand.

Configure permissions according to Grafana edition/version capabilities and actual infrastructure; do not assume every instance shares identical permission controls.

## 14. Fresh Data, Stale Data, and Retention

### 14.1. Snapshots Do Not Auto-Refresh Against the Backend

If a snapshot is captured at 14:05 and the request rate changes at 14:15, the old snapshot still reflects the captured data. Editing the query or dashboard afterward does not turn it into a fresh live view.

### 14.2. Backend Retention Does Not Delete Snapshots

Prometheus retaining data for 30 days, Loki for 14 days, and Tempo for 7 days are examples of differing retention policies. When each backend purges old data, a previously published snapshot **can still retain metrics from capture time** until the snapshot expires or is deleted.

### 14.3. Snapshot Expiration

Current Grafana UI describes illustrative options:
- 1 Hour.
- 1 Day.
- 1 Week.
- Never.

Options may vary by deployment. Pick the shortest expiration that meets the purpose and organizational rules.

### 14.4. Deleting a Snapshot Does Not Delete Copies Already Received

Even when the host confirms deletion, recipients may have:
- Taken screenshots.
- Downloaded results.
- Saved the URL and contents into documents.
- Copied out numbers.
- Backed them up to another system.

Deletion is necessary to stop **access at the hosting endpoint**, not an absolute guarantee that every previously viewed copy has vanished.

### 14.5. Revoking Data Is Separate from Revoking Permissions

If content was published to the wrong audience, changing Grafana RBAC or datasource passwords is not enough. You must handle the **snapshot copy** and evaluate incident disclosure per policy.

## 15. Risk Matrix: What Information Should Be Published?

| Data | Typical risk | Suggested action |
|---|---|---|
| Total request rate of a demo service | Low if system and metrics are approved for publication | Can share after review |
| Production request rate by hour | Can reveal usage volume and downtime | Needs classification and approval |
| Per-pod latency with hostname/IP | Exposes internal topology | Aggregate or drop labels |
| Error ratio by customer ID | Exposes customer status | Do not publish publicly unless authorized |
| Log lines containing email/token | Direct PII/secret exposure | Do not snapshot; redact at source |
| Traces with DB statements or internal URLs | Exposes application/infra internals | Use aggregates, do not share raw traces |
| Dashboard title naming confidential partner | Exposes relationship/incident | Rename title before creation |
| Internal deployment annotations | Exposes version/time/change | Review and strip sensitive details |
| Broadly grouped aggregate metrics | Can still allow inferring load/business metrics | Review scope and time window |
| Fully synthetic test data | Lower risk | Preferred for labs and demos |

**Sensitivity depends on context**, not a rigid lookup table. For instance, even an anonymized total request count can still be treated as confidential business data.

## 16. Minimizing Data Before Capture

The most effective way to reduce risk is **never including unnecessary data in the snapshot result in the first place**.

### 16.1. Minimization Principles

1. Select only the panels needed for sharing.
2. Pick a short, intentional time range.
3. Compute aggregations at the query/backend instead of keeping numerous detailed series.
4. Strip customer and infrastructure identifiers from results.
5. Check titles, descriptions, labels, and Text panels.
6. Avoid raw logs/traces when the goal is merely showing a trend.
7. Build a dedicated dashboard for external publication if needed.
8. Review final data inside the snapshot before sending the link.

### 16.2. Prometheus Query at Risk of Exposing Hostnames

Illustrative example:

~~~promql
rate(http_requests_total{env="prod"}[5m])
~~~

The query preserves many labels per series. Depending on results, instance, pod, route, job, customer dimensions, and more labels may remain.

### 16.3. Aggregate by Permitted Dimensions

~~~promql
sum by (service) (
  rate(http_requests_total{env="demo"}[5m])
)
~~~

This example retains only the `service` dimension, dropping hostname/instance from output. **Service names and values still require review.** If service names are also sensitive, aggregate further or map to approved public groups before publishing.

### 16.4. Aggregate Completely When No Labels Are Needed

~~~promql
sum(
  rate(http_requests_total{env="demo"}[5m])
)
~~~

A single aggregated series reduces displayed dimensions. Still, total request volume can remain sensitive information.

### 16.5. Do Not Alter Data Misleadingly

Do not "anonymize" by slicing out critical error spikes and then presenting the chart as a faithful system picture. When using demo data, clearly label it **synthetic/simulated data**. When omitting details, clearly state the aggregation scope.

## 17. Reducing Risks from Labels

### 17.1. Series Names Should Not Contain Customer IDs

Instead of querying by:
- `customer_id`.
- `account_id`.
- `tenant`.
- `user_id`.
- `instance`.

ask which dimensions the recipient genuinely needs. An outward-facing dashboard typically needs only:
- System-wide totals.
- Public service groups.
- Approved broad regions.
- Aggregated status.

### 17.2. When Grouping Is Needed

Examples:
- Public service group A/B instead of internal service names.
- 4xx/5xx errors instead of sensitive individual routes.
- Daily buckets instead of granular timestamps if unnecessary.
- Overall SLO instead of per-customer SLOs.

Substitutions must be enforced at the **data source or safe query output**, not merely by relabeling legends after fetching sensitive data.

### 17.3. Do Not Rely on Transformations to Strip Secrets

If a table includes a secret column, Hide operations may not be a secure solution. Write a query or view returning only permitted columns, then inspect the actual snapshot payload.

### 17.4. Prevent Direct Exposure at Log Instrumentation

Redaction/sanitization in the logging pipeline reduces risk across Loki, Explore, and snapshots alike. Do not wait until sharing time to try hiding raw tokens or PII.

## 18. Do Not Assume Every Panel Type Behaves Identically

A dashboard can have Time series, Stat, Table, Logs, Trace visualizations, Text panels, and custom plugins.

### 18.1. Time Series

Typically requires datapoints, timestamps, and series/field names for rendering and tooltips. Main risks are numerical trends and labels.

### 18.2. Stat/Gauge

The viewer sees one big number, yet the snapshot may still hold trailing values or data frames depending on how the plugin works. Do not assume only a single value exists in the payload if the query returned multiple points/series.

### 18.3. Table

Can carry many rows/columns and field metadata. Inspect even hidden/organized fields inside the actual embedded data.

### 18.4. Logs

If the panel supports snapshots, log lines and parsed fields can carry PII. Do not assume query stripping automatically redacts individual log lines.

### 18.5. Traces

If the panel/plugin supports snapshotting, span/tree data can contain sensitive topology and attributes. Some visualizations may fail to publish on external snapshot hosts; verify explicitly.

### 18.6. Text or Custom Panels

Text can hold URLs, hostnames, notes, HTML/Markdown, and details absent from metric queries. Custom panels vary in behavior/limitations; never assume a snapshot is safe just because the panel renders fine on the source dashboard.

## 19. How to Inspect a Snapshot via the UI

This workflow must **only be practiced on lab dashboards or data already cleared for publication**.

### 19.1. Preparation

1. Create a lab dashboard with synthetic data.
2. Add a Time series panel and a Table panel with synthetic labels.
3. Record expected data for each panel.
4. Set a clear absolute time range.
5. Identify local snapshot storage per lab policy.
6. Choose a short expiration time.

### 19.2. Create the Snapshot

Per current Grafana UI:
1. Open the dashboard.
2. Open **Share**.
3. Select **Share snapshot**.
4. Set a Snapshot name.
5. Select Expiration.
6. Publish the snapshot to the permitted host.
7. Copy the link for internal inspection before distribution.

Menu/button names may differ by Grafana version and edition. Do not enable external hosting if the lab environment has not authorized it.

### 19.3. Inspect as a Recipient

1. Open the link in a browser session compliant with test policy.
2. Record title, time range, panel names, legends, labels, and values.
3. Hover tooltips across every series to view additional points.
4. Try data-viewing features provided by the snapshot UI.
5. Check whether sensitive links, annotation text, or Text content remain.
6. Verify charts still render even without live backend queries.
7. **Do not extrapolate external host behavior from a local snapshot if mechanisms differ.**

### 19.4. Record Review Results

A minimal review sheet:

| Question | Result |
|---|---|
| Snapshot name and storage location | ... |
| Panels present | ... |
| Timestamps and numeric data present | ... |
| Visible series names/labels | ... |
| Is query text still present? | ... |
| What text/annotations/links remain? | ... |
| Any sensitive data present? | ... |
| Intended recipients | ... |
| Expiration duration | ... |
| Approver | ... |

## 20. Inspecting the Payload Instead of Only Looking at Visuals

For snapshots you created yourself in a lab, you can use browser **Developer Tools** to observe downloaded data. This is an additional verification step, not an invitation to access unauthorized resources or extract others' data.

### 20.1. Safe Method

1. Open the demo snapshot in your browser.
2. Open Developer Tools → **Network**.
3. Reload the page.
4. Locate the response delivering snapshot content or dashboard data.
5. View the appropriate Response/Preview; **never copy production data to personal files**.
6. Search for series names, labels, field names, and known demo values.
7. Compare against what is actually rendered.
8. Record the types of fields present in the review sheet; keep secrets out of reports.

### 20.2. Do Not Rely on Fixed Endpoint Names

APIs, JSON schemas, and response paths can change by Grafana version, local/external mode, or plugins. Never build a review procedure around a single JSON key or endpoint observed in one demo version.

### 20.3. Evaluate Values Not Shown in the Legend

If a test includes a synthetic label `internal_host` while the UI only shows `service`, check whether the payload still contains that value. If it does, hiding the legend is insufficient. If it does not, record the finding for that verified version rather than generalizing to all snapshots.

### 20.4. Perform Only on Authorized Data

Payload inspection can reveal more data than the simplified UI. Operate strictly within your assigned permissions. Never use an unauthorized snapshot URL to probe ungranted information.

## 21. Illustrative Example of Data After "Stripping" Queries

A demo dashboard has the query:

~~~promql
sum by (service, region) (
  rate(http_requests_total{env="demo"}[5m])
)
~~~

Resulting data:
- checkout / apac: 120 req/s.
- payment / apac: 75 req/s.
- checkout / eu: 60 req/s.

Create a snapshot: the original query may vanish from the shared copy, yet the recipient still sees **series names, regions, and request rate values**. That is precisely the content a snapshot must carry to plot the chart.

### 21.1. If Service Names Are Confidential

Renaming the panel title to "Service performance" is not enough. Change returned data to non-sensitive groups or build a demo dashboard with synthetic names before capturing.

### 21.2. If You Only Want to Show Shape

Use simulated or normalized data that has been approved and label it clearly as "Illustrative data." Do not pretend simulated data is live production traffic.

### 21.3. If Real Incident Support Is Needed

Instead of a public snapshot, consider an internal dashboard link governed by RBAC or time-bound access granted through organization-approved infrastructure. If a snapshot is mandatory, include only data within publication scope with approval.

## 22. Safer Example: From Detailed Table to Summary

### 22.1. Table Unsuitable for Publication

~~~text
customer_id | service  | failed_orders | last_failure
C-001       | checkout | 37            | 14:03 UTC
C-002       | checkout | 2             | 14:05 UTC
~~~

Risk: customer details and per-customer failures.

### 22.2. Summary Table

~~~text
service_group | total_failed_orders | time_window
Commerce      | 39                  | 14:00–14:10 UTC
~~~

Even a summary table needs evaluation for sensitivity of the number 39 and the timestamp. However, it is no longer broken down directly by customer.

### 22.3. Honest Description

Title: **Illustrative order failures — aggregated demo**.

Description: "Aggregated data in a simulated environment; does not represent production operations." Use real names if data is real and approved; do not disguise real data with the word "demo."

## 23. Controlling Time Range and Data Density

A snapshot typically binds to the time range active at creation.

### 23.1. Pick Bounds Intentionally

- Shorter windows usually share less historical context.
- Long windows can reveal business trends and past incidents.
- An after-hours range can expose off-hours activity patterns.
- Exact timestamps can correlate with public incidents or deployments.

### 23.2. Reducing Max Datapoints Is Not Enough to Hide Information

Lowering datapoint counts reduces sample volume without necessarily lowering risk if a confidential series or total revenue number remains. Data minimization requires evaluating **semantics**, not just payload length.

### 23.3. Absolute Time and Relative Time

When creating a snapshot, data reflects capture time. A relative time like Last 1h on the source dashboard does not mean the snapshot re-queries every hour. For reproducible incident sharing, record both capture time and data window.

### 23.4. Metrics, Logs, and Traces Have Different Retention Schedules

A snapshot can continue displaying old metrics after Loki/Tempo have purged related logs/traces. Do not use a snapshot's presence as proof that underlying sources still retain live data.

## 24. Pre-Distribution Approval Workflow

Creating a snapshot is an act of **publishing a copy of data**. An accountable person should confirm the scope.

### 24.1. Suggested Approval Sheet

~~~text
Sharing purpose:
Target recipients:
Grafana/datasource source:
Data time range:
Panels/fields to be shared:
Data classification level:
Contains PII/secrets/customer identifiers?:
Snapshot host (local/external):
Does organizational policy allow this host?:
Auto-expiration duration:
Approver:
Deletion plan and audit trail:
~~~

### 24.2. Four Critical Questions

1. **Who can open the URL?** Only internal network users or the entire Internet?
2. **What data sits in the payload?** Not just what is visible in the viewport.
3. **Where will the data reside and for how long?** Local/external/expiry/copies.
4. **Is there a deletion and post-share verification path?**

### 24.3. Do Not Use Public Snapshots Instead of Access Control

If data is meant only for internal on-call staff, use dashboard links and RBAC. If recipients need read access to a slice of real data, use formal authorization mechanisms rather than publishing an overly broad snapshot.

### 24.4. Approval Is Not a Data-Masking Technique

A ticket marked Approved does not automatically protect the payload. You must still inspect the concrete snapshot and verify security properties before sharing the link.

## 25. Setting Expiration and Snapshot Inventory

### 25.1. Choose Minimum Lifespan

If recipients only need it for one review meeting, 1 hour or 1 day fits better than Never. If long-term archiving is required, establish secure storage and retention policies before picking long durations.

### 25.2. Managing the List

Grafana documentation directs opening **Dashboards → Snapshots** to view and manage organization snapshots. Menu names may vary in some deployments.

### 25.3. Inventory Should Include

- Snapshot name.
- URL/host.
- Creator.
- Intended recipients.
- Data classification.
- Creation date.
- Expiration date.
- Owner.
- Status: Active, Expired, Deleted, Under review.

### 25.4. Does Snapshot Expiration Delete Copies?

No. It only governs access at the host per host policy; screenshots, saved data, or copies outside the system must be handled via separate procedures.

## 26. Deleting Snapshots at the Right Storage Location

Per current guidance, for snapshots managed inside a Grafana instance:

1. Open **Dashboards → Snapshots**.
2. Locate the snapshot intended for deletion.
3. Select **View** to avoid mistaking it for another panel/dashboard snapshot with a similar URL.
4. Select the **Delete** action per UI.
5. Confirm deletion.
6. Reopen the link in an appropriate browser session to verify the host no longer serves the snapshot.
7. Record timestamp, actor, and verification outcome.

### 26.1. External Snapshot

If published to an external snapshot host, verify that host's management/deletion policy and delete at the actual storage location. Do not assume deleting the source dashboard or local instance deletes an external copy.

### 26.2. Browser Cache

After deletion, an already-open page may still display from cache or an open tab. Use a fresh session or private mode to check what the endpoint currently serves, without treating that as proof all previously read copies are gone.

### 26.3. Avoid Accidental Deletion

Panel snapshot URLs and dashboard snapshot URLs from the same source can look quite alike. Check name, content, and host carefully before deleting.

## 27. If a Sensitive Snapshot Was Shared by Mistake

This situation must be handled under the organization's incident/data-exposure procedure.

### 27.1. First Actions

1. Stop sharing the link.
2. Identify snapshot host, URL, and snapshot ID from management records.
3. Request an authorized owner to delete the snapshot immediately at the host.
4. Verify the endpoint is no longer accessible at the appropriate level.
5. Notify security/privacy teams per policy.
6. Document exposed data types, time window, and potential recipient group.
7. If credentials leaked, trigger rotate/revoke workflows and access audits.
8. Check copies in tickets/chats/reports that can be retracted per policy.

### 27.2. Do Not Only Delete the Source Dashboard

A snapshot is an independent copy of data; deleting the source dashboard, panel, or metric does not necessarily delete published content.

### 27.3. Never Promise Complete Removal of All Copies

Even after host deletion, screenshots, caches, sent documents, and quoted excerpts may remain. Reports should clearly distinguish **what was verified** from **what remains uncertain**.

### 27.4. Lessons Learned

- Add pre-publish payload reviews.
- Restrict external snapshots organization-wide.
- Enforce short default expirations.
- Use data-minimized demo dashboards.
- Avoid raw logs/traces in public releases.
- Restrict permissions for creating and managing snapshots.
- Train staff to spot metadata absent from screenshots.

## 28. Lab A — Identifying Data Remaining in a Metrics Snapshot

**Objective:** Prove a snapshot can retain series names and datapoints even when the query is no longer shown.

### 28.1. Prepare Lab Data

Use simulated data or authorized test metrics with two series:
- service = demo-checkout, region = demo-apac.
- service = demo-payment, region = demo-eu.

Do not use production data in the lab.

### 28.2. Create the Panel

Illustrative PromQL:

~~~promql
sum by (service, region) (
  rate(http_requests_total{env="demo"}[5m])
)
~~~

If the lab lacks that metric, use a test datasource with synthetic time series. Pick 15 minutes of data, a clear title, and legend by service/region.

### 28.3. Create the Snapshot

1. Open Share snapshot.
2. Pick the permitted host per lab config.
3. Pick a short expiry.
4. Publish.
5. Open the snapshot link before sharing outside the lab.

### 28.4. Observations

- Is the PromQL query still displayed?
- Do the names demo-checkout and demo-payment remain?
- Do regions remain in the legend/tooltip?
- Do sample values and timestamps remain?
- Is anything beyond rendering data present?
- Without original datasource permissions, under which network conditions is the snapshot link still readable?

**Pass Criteria:** Learners identify at least **series names, numeric values, and timestamps** still visible in the lab snapshot, without confusing "query stripped" with "no data remains."

## 29. Lab B — Is Hiding the Legend Enough?

**Objective:** Distinguish presentation from data removal.

### 29.1. Scenario

Lab panel has series:
- demo-checkout / demo-apac.
- demo-payment / demo-eu.

The author disables the legend or sets a generic display name "Service throughput."

### 29.2. Steps

1. Record the original query and demo labels.
2. Disable the legend or rename the display name.
3. Capture a new snapshot.
4. Inspect the snapshot UI.
5. Use Developer Tools on that lab snapshot to inspect the payload if permitted.
6. Search for `demo-apac` or `demo-eu`.
7. Record concrete findings: present or absent, and where.
8. If present, write an aggregate query returning only permitted dimensions.
9. Re-capture and inspect again.

**Pass Criteria:** Learners never claim a UI operation removed data without verifying the payload.

## 30. Lab C — Comparing Internal Links and Snapshots

**Objective:** Understand how live data access differs from viewing published snapshot data.

### 30.1. Lab Setup

Have a demo dashboard and two test accounts:
- Account A has permissions for the demo dashboard and datasource.
- Account B lacks permissions to read the demo dashboard/datasource.

Do not use unauthorized tenants or accounts for testing.

### 30.2. Checks

1. Account A opens the internal dashboard link.
2. Account B tests that link and records the outcome per policy.
3. Account A creates a snapshot containing only demo data.
4. Open the snapshot link from session B within permitted network scope.
5. Compare viewability and displayed data.
6. Confirm the snapshot does not execute live backend queries from session B.
7. Revoke/manage the snapshot after the lab.

**Pass Criteria:** Learners explain why a snapshot URL can let someone without original dashboard permissions view embedded data without granting backend query rights.

## 31. Lab D — Snapshots of Tables and Text Content

**Objective:** Spot risks outside metric charts.

### 31.1. Preparation

Create a dashboard using only **synthetic data**:
- Table: customer_code, status, failed_orders.
- Text panel: name of a demo system and a dummy path.
- Time series: total request rate.

### 31.2. Checks

1. Create a local snapshot with short expiry.
2. Reopen the snapshot.
3. Read table headers and every cell.
4. Read text panels and titles.
5. Inspect embedded info in the snapshot payload if permitted.
6. Note which items remain visible after queries/links are stripped.
7. Replace with an aggregate table excluding `customer_code`.
8. Create a new snapshot and compare.
9. Delete both lab snapshots at the proper host.

**Pass Criteria:** Learners detect that sensitive data **can live in titles, tables, text, and labels**, not just in queries.

## 32. Lab E — Snapshot Lifecycle and Deletion Verification

**Objective:** Establish a workflow managing captures from creation to removal.

1. Create a snapshot of **simulated data** with short expiry.
2. Record name, host, URL, and creator.
3. Reopen the link while the snapshot is valid.
4. Open Dashboards → Snapshots in the UI.
5. Select the exact entry from the list.
6. Preview to ensure you do not confuse panel/dashboard snapshots.
7. Delete the lab snapshot or let it expire per lab instructions.
8. Open the link in a fresh session to verify the outcome.
9. Document that a screenshot already saved by a viewer will **not** vanish automatically after deletion.
10. Close the review sheet and remove URLs from unnecessary public places.

**Pass Criteria:** Learners distinguish **host deletion, expiry, backend retention, and copied data**.

## 33. Troubleshooting: Why Does a Snapshot Still Have or Miss Data?

| Symptom | Possible cause | How to verify |
|---|---|---|
| Snapshot shows no query yet chart still has numbers | Data is embedded by design | Inspect series names and datapoints |
| Legend hidden yet hostname found in payload | Presentation does not drop fields | Re-aggregate/query before capture |
| Snapshot contains internal service names | Series names/labels retain names | Use safe data or public groupings |
| Table panel contains customer details | Field values are retained | Use summaries without per-customer rows |
| Old data point persists after backend purge | Snapshot is a static copy | Delete snapshot at host if needed |
| RBAC changed yet snapshot link still readable | Original datasource rights do not apply to published copy | Revoke snapshot link at host |
| Snapshot does not update after incident | Not a live dashboard | Create a new snapshot if needed and approved |
| Panel empty in snapshot | Query at capture time returned No data, timed out, or plugin restricted | Check source and version |
| Custom panel fails to publish externally | External snapshot host has plugin limits | Check instance docs/capabilities |
| Source dashboard deleted yet snapshot remains | Two independent lifecycles | Delete the snapshot separately |
| Deleted snapshot still displays in old tab | Browser cache or tab holds data | Check endpoint from a fresh session |
| Share snapshot menu missing | Version, edition, RBAC, or policy | Check config/role; do not bypass permissions |
| External host option missing | External snapshot disabled/unsupported | Use an organization-approved method |
| Public snapshot opens on internal network | Network/reverse proxy may restrict reachability | Test URL from permitted scope; do not assume privacy |
| Text panel still has internal URLs | Text content differs from stripped panel links | Review/remove URLs before capture |
| Annotations differ from expectation | Snapshot keeps/drops data depending on type/version | Check actual output |
| Loki logs still hold raw PII | Filter query does not redact log lines | Remove log panel or sanitize at source |
| Trace reveals database names | Span attributes contain topology | Do not snapshot raw traces externally |
| Snapshot payload larger than visible chart | Rendering/tooltips need more data than displayed ticks | Inspect data frames/payload |
| Viewer cannot open local URL | Host unreachable or endpoint restricted | Check network/host/permissions per policy |
| Expiry Never leaves link live long-term | No automatic deadline | Choose short TTL and manage deletion |
| Link appears in public ticket | Copied URL shared secondarily | Assess data exposure, delete at host |

### 33.1. Quick Verification Sequence

1. Confirm whether this is a **real snapshot** or an internal/external live dashboard link.
2. Confirm the URL host and network reachability.
3. Inspect titles, series names, labels, tables, and timestamps.
4. Inspect the payload of an **authorized snapshot** if visuals are inconclusive.
5. Verify metric queries/results were minimized.
6. Check expiry and managed snapshot list.
7. If sensitive data is present, stop sharing and execute removal/reporting procedures.

## 34. Self-Check Questions

**Question 1.** How does a Grafana snapshot differ from a PNG image?

**Question 2.** When Grafana strips metric queries from a snapshot, does query data also disappear?

**Question 3.** Which types of data are needed to re-render a Time series?

**Question 4.** Why can a series name expose a hostname or customer ID?

**Question 5.** Is hiding the legend sufficient to guarantee labels are absent from a snapshot?

**Question 6.** What can a table showing error counts by customer reveal if snapshotted and shared?

**Question 7.** When capturing a Loki panel holding raw log lines with emails, does dropping LogQL make the emails disappear?

**Question 8.** What information can a detailed Tempo trace reveal?

**Question 9.** Does deleting data from Prometheus after publishing a snapshot make the snapshot vanish?

**Question 10.** Do internal dashboard links and snapshot URLs share the same backend permission requirements?

**Question 11.** Is a local snapshot always private?

**Question 12.** Why does an external snapshot require evaluating data residency and organizational policy?

**Question 13.** Does selecting a 1 Day expiry guarantee all copies of the data will be deleted?

**Question 14.** If only total request rate is needed, why aggregate at the query instead of hiding labels?

**Question 15.** How can you verify whether data hidden from the viewport still resides inside a snapshot?

**Question 16.** Does a snapshot self-update as new requests or logs arrive?

**Question 17.** Why does stripping annotation queries not mean all annotation text disappeared?

**Question 18.** What should be done first upon discovering a shared snapshot contains tokens or PII?

**Question 19.** Why can a snapshot of a Stat panel still be risky even when showing just one big number?

**Question 20.** What details must be confirmed before distributing a snapshot link?

### Suggested Answers

1. A snapshot can embed data for interactive viewing; PNG is purely rendered pixels.
2. No. Data results and series names can still be present.
3. Timestamps, values, series/field metadata, plus necessary presentation config.
4. Because series display names can be constructed from labels in metric results.
5. No. Inspect the actual snapshot payload or drop labels in the query beforehand.
6. Customer identifiers, failure counts, timestamps, and individual customer status.
7. No; stripping the query does not automatically sanitize log line contents.
8. Service topology, operations, durations, endpoints, DBs, and recorded attributes.
9. Not automatically; a snapshot has its own storage lifecycle.
10. No. A snapshot can serve embedded data without querying the backend under viewer permissions.
11. No. "Local" states storage location; reachability still depends on host/network/policy.
12. Because data payloads may be transmitted to an external host, triggering approval and governance requirements.
13. No. Host expiration does not remove screenshots/copies already obtained.
14. Data never returned reduces risk; hiding is presentation-only and must be verified.
15. Use the UI, tooltips, and developer tools on an authorized lab snapshot to inspect responses/payloads.
16. No; it reflects data at capture time.
17. Because annotation queries and previously rendered marker/text data are two distinct concepts.
18. Stop sharing, delete at host, verify, notify security, and handle credentials per policy.
19. Even one aggregate figure can be sensitive business/security data; payloads also require review.
20. Recipients, data types, host, remaining labels/values, permissions/expiry, approval, and deletion plan.

## 35. Safety Checklist Before Sharing a Snapshot

- [ ] I confirmed the URL being created is a **snapshot**, not an internal/live dashboard link.
- [ ] I identified exact recipients and sharing purpose.
- [ ] I know whether the snapshot is stored **locally** or **externally**.
- [ ] I verified publishing to an external host is allowed by organizational policy.
- [ ] I classified numeric data inside panels, not just queries.
- [ ] I reviewed panel titles, descriptions, and Text content.
- [ ] I reviewed series names and all returned labels.
- [ ] I checked hostnames/IPs, pods, namespaces, and deployment metadata.
- [ ] I removed or aggregated unauthorized per-customer/account/user dimensions.
- [ ] I checked tables and field values, including hidden columns.
- [ ] I included no raw logs containing tokens, emails, PII, or request payloads.
- [ ] I did not export sensitive raw tracing attributes to a public snapshot.
- [ ] I reviewed annotations/markers and selected variable context.
- [ ] I understand queries and panel links may be stripped while results remain.
- [ ] I do not treat Hide legend as a redaction mechanism.
- [ ] I set an accurate, minimal time range.
- [ ] I know data does not auto-update from the backend.
- [ ] I do not rely on backend retention to delete the snapshot.
- [ ] I understand the URL can be forwarded beyond intended bounds.
- [ ] I do not rely on original dashboard permissions to protect the snapshot payload.
- [ ] I inspected the actual snapshot from an appropriate recipient perspective.
- [ ] I inspected the payload on authorized data if the UI was insufficient to confirm.
- [ ] I chose the shortest expiration satisfying the purpose.
- [ ] I know where snapshots are managed and how to delete them.
- [ ] I have an owner and approval prior to sharing.
- [ ] I understand host deletion cannot erase copies already saved by viewers.
- [ ] I recorded the snapshot URL, recipients, expiration, and review results.
- [ ] I tested cases with no data, unsupported plugins, or unreachable hosts.
- [ ] I did not enable external snapshots to bypass policy.
- [ ] I clearly communicated if data is demo or aggregated rather than live/complete.

## 36. Official References

- **Grafana — Share dashboards and panels:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/ — describes internal links, dashboard/panel snapshots, stripped elements, remaining visible series/data, local/external hosting, expiration, and deletion.
- **Grafana Cloud — Share dashboards and panels:** https://grafana.com/docs/grafana-cloud/learn-and-build/visualizations/dashboards/share-dashboards-panels/ — explains snapshot mechanics and external snapshot hosting notes.
- **Grafana — Manage dashboard links:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/ — to distinguish navigational/time-preserving links from snapshots.
- **Grafana — Variables:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/ — explains dashboard variable URLs and notes against using variables for data protection.

Documentation and UI/plugin behavior may change across versions. Always verify against the **real Grafana instance**, organizational policy, and generated snapshot data rather than assuming identical capabilities across environments.

## 37. Key Takeaways

**A Grafana snapshot is neither just an image nor a live dashboard.** It stores enough results to render a dashboard/panel at capture time. Grafana may strip metric/template/annotation queries and panel links, yet **numeric values, timestamps, series names, labels, field contents, and display metadata can still remain**. This content can reveal technical, customer, topological, incident, or business details even without the original query.

**Protect by minimizing data before capture, not merely hiding in the UI.** Aggregate in the query, avoid sensitive labels/rows, exclude raw logs/traces with PII, and inspect the actual payload after creation. A label hidden from the legend or a hidden column is insufficient proof of redaction. Publishing to an external host requires separate approval; a local snapshot is not private by default.

**Manage snapshots as published copies of data.** Anyone able to open the URL can read embedded values without original datasource permissions. Backend retention, RBAC changes, or deleting the dashboard does not automatically delete the snapshot. Pick an appropriate expiration, inventory hosts, verify deletion, and understand the limits of revocation once data has been viewed or copied. Only when you accurately identify **what data remains, who can view it, where it lives, and how long it persists** can you share observability results responsibly.