# How a Data Source Is a Backend Connection and How It Is Identified

## Learning Objectives

After this lesson, learners will be able to:

- Explain that a **data source** in Grafana is a backend connection and query configuration, distinguishing it from the telemetry storage system and from the data source plugin itself.
- Distinguish **name**, **UID**, **type**, internal numeric ID, URL, and organization scope of a data source.
- Describe how panels, Explore, dashboard variables, and links between metrics, logs, and traces reference a data source.
- Perform the workflow to configure Prometheus, Loki, and Tempo sources, verify queries, and identify common connection errors.
- Explain why stable UIDs must be preserved, credentials protected, and configurations managed via provisioning across multi-environment deployments.

## 1. What Is a Data Source in Grafana Really?

In an observability ecosystem, a **backend** is the system that provides the API and data we want to query. For example:

- **Prometheus** stores time-series metrics and provides a PromQL query API.
- **Loki** ingests/stores logs and provides a LogQL query API.
- **Tempo** stores traces and provides trace query and search APIs.

A **data source in Grafana** is a configuration object that tells Grafana **which plugin to use, which endpoint to connect to, how to authenticate, and which connection to use for a query**. It is not synonymous with the Prometheus, Loki, or Tempo server; nor does it collect, store, or generate telemetry for those systems on its own.

A data source can be thought of as a **named and identified connection** in Grafana. Dashboard authors select that connection to run queries, while the metrics/logs/traces records remain managed by the corresponding backend or related telemetry infrastructure.

~~~mermaid
flowchart LR
    U["User in browser"] --> G["Grafana: dashboard / Explore"]
    G --> C["Data source configuration<br/>type, UID, URL, auth..."]
    C --> P["Prometheus<br/>metrics"]
    C --> L["Loki<br/>logs"]
    C --> T["Tempo<br/>traces"]
~~~

The diagram illustrates the logical relationship. In practice, Grafana uses a **data source plugin** to prepare, send, and interpret queries; traffic goes through the Grafana server or backend plugin component depending on the plugin architecture and configuration. Do not infer from the diagram that the browser always has permission to call the backends' APIs directly.

### Distinguishing Three Easily Confused Concepts

| Concept | Nature | Example | What is affected if changed? |
| --- | --- | --- | --- |
| **Data backend** | Service providing the actual API/data | A Prometheus cluster | Data, query capability, network, authentication, or availability |
| **Data source plugin** | Grafana component that understands the backend type and query language | Plugins of type `prometheus`, `loki`, `tempo` | Query editor features, API communication, rendering |
| **Data source instance** | Specific configuration record in Grafana using a plugin, URL, and connection info | `Metrics - Production` with UID `metrics-prod` | Dashboards and Explore reference this instance to know where to query |

One Prometheus plugin can serve **multiple data source instances**: one for production Prometheus, one for the staging environment, and one for a Prometheus API-compatible backend. They share the same **type** but have different **UIDs**, URLs, and access permissions.

Conversely, one backend can be configured as multiple data source instances if there are different organizational, authentication, or usage requirements. However, duplicating connections should have a clear reason to avoid users picking the wrong one.

## 2. How Does Grafana Identify a Data Source?

Each data source has multiple attributes. Some are meant for human reading, while others are used by Grafana to pinpoint the exact connection to use.

| Attribute | Meaning | Example | Usage |
| --- | --- | --- | --- |
| **Name** | Display name for user recognition | `Metrics - Production` | Selecting from lists in the UI, reading during operations |
| **UID** | Stable identifier of an instance within Grafana management scope | `metrics-prod` | Dashboard JSON, panel references, API, links, and provisioning |
| **Type** | Data source plugin code | `prometheus` | Tells Grafana how to build and handle queries |
| **Internal numeric ID** | System-managed numeric key, if returned by API/data structures | For example `12` | Primarily for internal operations or legacy APIs; should not be used as a key portable across environments |
| **URL/endpoint** | Address of the backend service Grafana connects to | `http://prometheus:9090` | Network connection target |
| **Organization** | Organization scope in Grafana containing the data source object | Operations team's organization | Limits management and lookup scope by organization |
| **Default** | Data source selected by default in certain query/panel creation flows | `Metrics - Production` | Convenient when creating new items; does not cause panels with explicit references to automatically switch sources |

### 2.1. Name Is a Human-Readable Label

For example, `Prometheus` is too ambiguous when a team has multiple clusters and environments. Names like `Metrics - Prod - APAC` or `Logs - Staging` clearly indicate the **signal, environment, and scope**.

The data source name is not the database name, service name, or panel name. Changing the display name does not mean the backend has changed. With modern UID-based references, renaming usually does not change the UID; however, you should still check scripts, legacy configs, or integrations that look up by **name**.

### 2.2. UID Is the Data Source Reference Key

The **UID (unique identifier)** helps Grafana distinguish data source instances within the corresponding Grafana/organization scope. When created via the UI, Grafana can generate a UID if the administrator does not set one; when provisioning, you should generally declare a clear, patterned, and stable UID.

Consider two connections:

| Name | Type | UID | URL |
| --- | --- | --- | --- |
| Metrics - Production | `prometheus` | `metrics-prod` | `http://prometheus-prod:9090` |
| Metrics - Staging | `prometheus` | `metrics-staging` | `http://prometheus-staging:9090` |

They have the same type but **cannot be arbitrarily swapped**: production and staging data belong to different scopes. If a production checkout panel points to `metrics-staging`, the graph may still render and the query remain valid, yet it answers the **wrong operational question**.

A UID is also not a global identifier that applies by default across all Grafana installations. Two independent Grafana instances can use the same UID string to point to two different connections. When migrating dashboards across environments, ensure the target UID points to the intended backend.

### 2.3. Type Is Not UID, and Numeric ID Is Not UID

Type answers the question *which plugin should be used?* A single `prometheus` plugin can connect to many metrics backends. UID answers the question *which exact data source record?*

An internal numeric identifier like `12` may differ across Grafana instances or change when data is recreated. Therefore, when managing dashboards as code or migrating between environments, using an **intentional UID** is generally more reliable than an auto-incremented numeric ID.

### 2.4. Default Does Not Mean Sole

An organization can have many data sources. The default data source helps with the initial selection in UI contexts that need a source, but a panel configured with an explicit UID still uses that specified source. Do not rely on the **Default** flag to guarantee all queries in a dashboard run against production; inspect the actual reference of every panel and variable.

## 3. Where Do Data Sources Appear When Building Dashboards?

In Grafana, the typical workflow is:

1. An administrator or authorized user creates a data source connecting to the backend.
2. A user opens **Explore** or adds a **panel** on a dashboard.
3. The query editor selects the data source and the query interface matching that source's plugin.
4. Grafana sends the query as configured, receives results, and visualizes them in the panel or Explore.

### 3.1. References in a Panel

A JSON snippet illustrating key properties of a metrics panel:

~~~json
{
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum(rate(http_requests_total{service=\"checkout\"}[5m]))"
    }
  ]
}
~~~

This is **only an illustrative configuration snippet**, not a complete dashboard JSON ready for import. The key points to read are:

- `datasource.type` specifies the plugin type used.
- `datasource.uid` selects the **exact configured instance**; this is not the backend URL.
- `targets` contains the queries in the language supported by the corresponding plugin.
- `refId: "A"` is the reference identifier of the **query within the panel** for combining expressions and transformations; it is **not the data source UID**.

If you delete the data source with UID `metrics-prod` and create another connection with only the same name `Metrics - Production` but a new UID, panels referencing the old UID may report a data source not found error. Recreating the display name does not automatically restore the reference relationship.

### 3.2. References in Explore

Explore lets you select a data source and send queries directly from the UI:

| Selected data source | Illustrative query | Meaning |
| --- | --- | --- |
| `metrics-prod` (Prometheus) | `up{job="checkout"}` | Views scrape status of matching targets in Prometheus; not identical to business health |
| `logs-prod` (Loki) | `{service_name="checkout"} |= "timeout"` | Finds log lines containing the word timeout in streams with the configured label |
| `traces-prod` (Tempo) | `{ resource.service.name = "checkout" }` | Searches traces by span resource attribute if telemetry has that field |

> Metric names, log labels, and trace attributes are examples. Real backends may use different naming conventions. A query returning empty is not enough to prove there is no incident; you must cross-check time range, permissions, ingested data, and actual labels.

Explore is especially useful when iterating on queries, inspecting full logs, viewing traces, and validating an investigation hypothesis. A successfully declared data source that has no relevant telemetry in the selected time range can still return **No data**.

### 3.3. Variables, Links, and Signal Switching

Dashboard variables can reference a data source to populate filter value lists, or be of type **Data source** to allow switching between connections of the same plugin. When designing a filter between production and staging, document clearly who has permission to switch and when switching is valid; choosing the wrong environment yields technically valid results that are contextually wrong.

Links from metrics to logs/traces may use the target data source's UID in the corresponding configuration, such as Loki derived fields or links supported by Grafana/plugins. If you change Tempo's UID without updating links, a "View trace" button can lose its ability to open the right destination, even though Tempo is still working.

Therefore, when talking about **signal linking**, verify both parts: the data contains correlation identifiers (trace ID, service, timestamp...) **and** the data sources are referenced accurately by UID, permissions, and environment.

## 4. Workflow for Creating a Data Source

Exact screen names may vary by version and permissions. In many Grafana interfaces, an appropriately authorized user navigates to **Connections → Data sources → Add new data source**; then:

**Step 1 — Select the plugin matching the backend.** For example, Prometheus for a Prometheus-compatible metrics API, Loki for logs, Tempo for traces. Ensure the plugin is installed/supported if using another source.

**Step 2 — Set name and UID.** Name it clearly with environment and role. When managing configuration as code, pick a stable, patterned UID, such as `metrics-prod`, `logs-prod`, `traces-prod`. Do not reuse the same UID for different data sources within the same scope where UIDs must be unique.

**Step 3 — Configure URL and connection.** Examples like `http://prometheus:9090`, `http://loki:3100`, `http://tempo:3200` **are only illustrative endpoints in a lab network**. The Grafana server or backend plugin component must have network routing and DNS resolution to the endpoint, not just the computer of the user opening the browser.

**Step 4 — Configure authentication and security as needed.** TLS, CA, basic auth, tokens, proxy, or other network parameters may be required depending on the backend. Account/backend token permissions should be least-privilege for querying. Never put passwords or tokens into display names, dashboard screenshots, or public configuration files.

**Step 5 — Save and test the connection.** Use an action like **Save & test** when provided by the plugin. A successful result proves that a set of plugin connection/API checks passed; it does not guarantee the desired metric, log, or trace exists or that data authorization is right for all queries.

**Step 6 — Verify in Explore.** Select the right data source and time range, and run a simple query with expected data. Continue verifying panels, variables, and cross-signal links in an actual dashboard.

### Note on `localhost`, Containers, and Backend Addresses

A very common mistake: Grafana runs in one container, Prometheus runs in another container, yet the data source URL is set to `http://localhost:9090`. When queries run from the Grafana server/container, `localhost` can point to **the Grafana runtime environment itself**, not the Prometheus container.

In a container environment sharing a network and internal DNS, a URL like `http://prometheus:9090` is usually appropriate if `prometheus` is a resolvable service name. When the backend is on another host or network, you need the actual URL reachable from where Grafana sends queries, while also checking firewalls, certificates, and authentication mechanisms. Do not copy lab URLs into production.

## 5. Designing Identification and Access Control for Multiple Environments

An operations organization may need to connect to multiple clusters and multiple data types. A consistent convention reduces the risk of users viewing the wrong data.

| Environment | Signal | Suggested Name | Suggested UID | Type |
| --- | --- | --- | --- | --- |
| Production | Metrics | Metrics - Production | `metrics-prod` | `prometheus` |
| Production | Logs | Logs - Production | `logs-prod` | `loki` |
| Production | Traces | Traces - Production | `traces-prod` | `tempo` |
| Staging | Metrics | Metrics - Staging | `metrics-staging` | `prometheus` |
| Staging | Logs | Logs - Staging | `logs-staging` | `loki` |
| Staging | Traces | Traces - Staging | `traces-staging` | `tempo` |

The convention above is only illustrative; in practice you may need to include region, cluster, or tenant. What matters is **a human-recognizable name, a durable UID, and an endpoint/credential matching the data scope**.

### 5.1. Organization Scope and Permissions

Grafana has an **organization** concept to organize users and objects such as data sources. A UID is only meaningful within the corresponding Grafana instance and organization scope; do not treat a UID as a context-free data access address.

Having permission to view a dashboard does not automatically prove a user is allowed to query every data source or all backend data. The ability to manage query permissions and edit data sources depends on the authorization model, version, and edition of Grafana; dedicated data source permission features may not be available in all editions. Grafana permissions should be combined with backend/tenant permissions.

**Hiding a panel, filter variable, or option from the UI is not a data protection mechanism.** If you need to isolate production, tenants, or sensitive data, evaluate actual query permissions, the credentials Grafana uses to call the backend, and design separate environments when needed.

### 5.2. Relationship Between Permissions, Links, and Operations

Suppose the checkout dashboard has a Prometheus panel and a button to jump to related logs in Loki:

1. The panel must point to the correct metrics source UID.
2. The link must target the appropriate logs source UID and preserve the same time range, service, and environment.
3. The viewer needs actual permissions on the logs data source and backend data.
4. Logs must carry matching labels/correlation IDs; if missing, a technically valid link still may find no records.

A "permission denied" error when opening Explore differs from "data source not found" or a query returning "No data". Distinguishing these error layers helps isolate configuration issues faster.

## 6. Provisioning to Keep Identifiers Stable

When there is only one lab environment, creating data sources in the UI is easy to learn. When operating multiple Grafana instances, needing reproducible connections, or deploying via infrastructure as code, you can use **provisioning** from version-controlled YAML files.

Example data sources provisioning configuration file:

~~~yaml
apiVersion: 1

datasources:
  - name: Metrics - Production
    uid: metrics-prod
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: false

  - name: Logs - Production
    uid: logs-prod
    type: loki
    access: proxy
    url: http://loki:3100
    isDefault: false
    editable: false

  - name: Traces - Production
    uid: traces-prod
    type: tempo
    access: proxy
    url: http://tempo:3200
    isDefault: false
    editable: false
~~~

**How to read the example:**

- `apiVersion: 1` is the data source provisioning file schema version field.
- Each item in `datasources` is **one configured instance**, not a new plugin.
- `type` specifies the plugin; `uid` is stable for dashboards to reference; `url` specifies the endpoint to reach.
- `access: proxy` indicates proxy access mode through the Grafana backend in the corresponding provisioning configuration, not a specific network proxy address.
- `isDefault` specifies the default data source in the relevant organization/scope; this example picks only one default.
- `editable: false` indicates the intent to manage from provisioned config rather than allowing users to edit directly via the UI.

The URLs above are **hypothetical lab addresses**—do not use them as-is for production. Provisioning files are typically placed in Grafana's provisioning configuration path (e.g., the `provisioning/datasources` directory in the corresponding installation layout) and read by Grafana during supported startup/reload flows. How configuration is reloaded and update/delete behavior depend on the version, so test in a controlled environment.

**Never write real secrets into publicly committed YAML.** For configs requiring tokens or passwords, use proper secret management and the plugin/provisioning secure fields mechanism (such as `secureJsonData` with values injected securely at runtime). Do not confuse regular `jsonData` with a place to store secrets.

### 6.1. Stable UIDs Make Dashboards Portable

Suppose a dashboard has a panel:

~~~json
{
  "datasource": {
    "type": "loki",
    "uid": "logs-prod"
  }
}
~~~

If the target Grafana environment already has a data source with UID `logs-prod` pointing to the appropriate Loki, the reference is preserved by design. If the UID differs, you must map or update the dashboard configuration during import/deployment; **having the same name is not enough to guarantee it works**.

When using the same UID across multiple independent Grafana instances, ensure it carries the same **environment semantics**. For instance, `logs-prod` should not silently point to staging in one Grafana and production in another. Semantic consistency matters just as much as avoiding "data source not found" errors.

### 6.2. Changes and Data Source Lifecycle

- **Renaming (`name`):** usually preserves UID-based references; check integrations that look up by name.
- **Changing URL/backend:** UID stays the same, but **the actual data source backend has changed**; evaluate the impact on dashboards, alert rules, and links before rolling out.
- **Changing UID:** can break dashboard JSON, variables, logs/traces links, or other configs referencing the old UID; plan reference replacements.
- **Deleting and recreating:** does not default to the old UID; explicitly declare the UID if continuity is needed.
- **Changing plugin type:** not merely renaming a connection; query language and rendering capabilities may no longer be compatible.

With provisioning across multiple Grafana instances, manage changes under version control and verify deployed references so that an older deployment configuration does not overwrite newer changes.

## 7. Troubleshooting: Which Layer Has the Error?

When a panel shows no data, distinguish backend connection errors, data source identification errors, query errors, and data errors. Do not immediately conclude that Prometheus or the application is broken.

| Symptom | Possibilities to check | Appropriate action |
| --- | --- | --- |
| **Data source not found** | UID was changed, deleted, or dashboard was imported into a Grafana lacking that source | Check UID in panel/dashboard and the current organization's data source list; fix mapping for the right environment |
| Data source not visible in selector | Permissions, organization, plugin, filter variable config, or source not created | Confirm the right organization, access permissions, and configured data source |
| **Save & test** fails on connection | URL unreachable from Grafana server, wrong DNS, closed port, TLS/proxy misconfiguration | Test endpoint from Grafana runtime environment; confirm network routes and certificates |
| **401/403** from backend | Incorrect token, basic auth, or tenant permission | Check authentication method and backend permissions; do not put tokens in shared logs |
| Connection succeeds but **No data** | Wrong time range, nonexistent label/metric, ingest lag, scrape failure, wrong environment selected | Run a simple query in Explore; inspect collection sources and actual labels |
| Query reports syntax error | Using wrong language for plugin, mistaken label or function | Check data source type and corresponding PromQL/LogQL/TraceQL syntax |
| Panel shows staging data on production dashboard | Wrong UID chosen, default config or variable allows source switching | Check UID per panel, variables, and endpoints; enforce conventions and permissions |
| Link to open log/trace fails | Wrong target UID, missing trace ID, no data in same time window, or missing permission | Check target data source reference, correlation fields, and access permissions |
| Query runs very slowly | Time range too wide, high cardinality, overloaded backend, or unoptimized query | Narrow scope/computations; check source performance and query inspector as appropriate |

### Ordered Inspection Procedure

1. **Check identification:** Which `type` and `uid` is the panel using? Does that data source exist in the right Grafana/organization?
2. **Check connection configuration:** Which URL does that UID point to? Can the backend actually be reached from Grafana? Are there authentication errors?
3. **Check query:** Does the query use the right language/plugin, metric/label/attribute, and unit?
4. **Check context:** Are the time range, `environment`, `service`, tenant, cluster, and sampling variables accurate?
5. **Check raw data:** What does Explore return? Has the backend received telemetry yet? Records might be delayed or past retention.

If a data source returns valid figures from the wrong environment, the issue can be **more dangerous than a clear error message**, because responders will make decisions based on misleading data.

## 8. Practice: Creating Connections and Verifying References

**Scenario:** A checkout operations team has Prometheus, Loki, and Tempo for production, plus a separate staging environment. The team wants a production dashboard with metrics, log links, and traces to investigate HTTP 5xx errors.

**Part A — Identification Design.**

1. Create a table with `name`, `type`, `uid`, `url`, and environment for six data sources (three production, three staging).
2. Choose a naming and UID convention; explain why two different UIDs are still needed for the same `type=prometheus`.
3. Designate a default connection for the production dashboard and explain why critical panels must still specify the UID explicitly.

**Part B — Configuration and Querying.**

4. Configure a Prometheus data source with UID `metrics-prod`, the endpoint specified in the lab, and required credentials. Run **Save & test**, then open Explore.
5. Run a meaningful query against lab data; if metric `up` exists, you can try `up` to confirm Prometheus returns series. State clearly that `up` reflects target scraping and does not by itself prove checkout transactions succeeded.
6. Do the same for Loki/Tempo with appropriate queries when data is available; record the actual UIDs used.

**Part C — Reference Verification.**

7. Create or inspect a panel with `datasource.uid = "metrics-prod"`. Try changing the **name** while keeping the UID, check the effect; then describe what could happen if another environment only had UID `metrics-staging`.
8. Design a data link leading from a log containing `trace_id` to the Tempo source with UID `traces-prod`. List the conditions required for the link to work and the needed permissions.
9. Simulate a case where the connection succeeds but the query returns empty; distinguish three hypotheses: wrong source, wrong time range, no data ingested yet.

**Pass Criteria:**

- The learner distinguishes backend, plugin, and instance; understands **UID is the instance reference key**, type is the plugin kind, and name is the display label.
- Production and staging data sources do not overlap in purpose; UIDs are managed stably and do not point to the wrong backend.
- A panel can query real data via Explore; the learner can distinguish connection errors, identification errors, and missing data.
- No authentication secrets are placed in dashboards or shared documents; there is a way to verify links between logs and traces.

## 9. Key Takeaways

1. **A data source is a configured connection in Grafana to a data backend**, typically via a matching plugin; it is not the metrics, logs, or traces store itself.
2. **Name is for human reading, type selects the plugin, UID references the exact instance, and URL reaches the backend.** Internal numeric IDs are unsuitable as stable keys when moving across environments.
3. **One plugin can have multiple data source instances**, because different environments, clusters, and access permissions must be separated.
4. **Panels, Explore, variables, and signal links depend on source configuration and query context**; syntactically valid results do not guarantee the right environment.
5. **Provisioning and stable UID conventions** enable reproducible dashboard management, yet URLs, credentials, permissions, and mappings between independent Grafana instances must still be controlled.
6. When a panel has no data, trace **UID → endpoint/permission → query → time range/labels → raw telemetry** to pinpoint the exact layer where the failure occurred.
