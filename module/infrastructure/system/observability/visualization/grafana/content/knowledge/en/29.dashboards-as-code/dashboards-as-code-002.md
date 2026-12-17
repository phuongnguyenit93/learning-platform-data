# Reading JSON Configuration and Referenced Data Source Identifiers

A Grafana dashboard can open cleanly on its author's machine yet display **Data source not found**, **No data**, or **Query error** immediately after being imported into another environment. Many cases do not stem from broken PromQL, LogQL, or TraceQL, but from **data source identifiers (UIDs) stored in the dashboard JSON**: the JSON still references `metrics-dev` while production only has `metrics-prod`. A single dashboard can also use Prometheus in one panel, Loki in another, Tempo in an Explore link, and a separate data source variable. Checking the source in only one panel is not enough to know all dependencies.

In the **Dashboards as Code** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners build Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources, while using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate incidents. This lesson focuses on **reading JSON configurations and referenced data source identifiers** before copying, importing, code-reviewing, or deploying dashboard-as-code. The goal is to understand **which reference points where**, **which identifiers must stay stable**, and **which changes can cause a dashboard to lose data or update the wrong object**.

> **JSON reading rule:** First identify the **JSON schema**, then locate the **dashboard identity**, and finally inventory **every data source reference** across panels, queries, variables, annotations, and related resources. Do not infer a data source solely from a title, plugin type, or arbitrary `uid` field: **dashboard UID, data source UID, and library-panel UID are distinct identifiers**.

## 1. Learning Objectives

Upon completion, learners will be able to:

1. Explain that dashboard JSON is declarative configuration, not pre-embedded metrics/logs/traces data.
2. Identify the three schema forms currently documented by Grafana: **Classic**, **V1 Resource**, and **V2 Resource**.
3. Read key fields: `id`, `uid`, `title`, `tags`, `schemaVersion`, `version`, `time`, `templating`, and `panels` in Classic.
4. Distinguish dashboard UID, numeric dashboard ID, panel ID, folder UID, data source UID, and library-panel UID.
5. Find data source references at **panel-level**, **query target-level**, **variables**, and **annotations**, including when a panel uses **Mixed**.
6. Read the structure `{"type":"prometheus","uid":"metrics-prod"}` and distinguish the role of `type` versus `uid`.
7. Locate equivalent positions in V1 Resource (inside `spec`) and V2 Resource (inside `spec.elements`/`spec.layout`).
8. Distinguish direct data source references, data source variables, export-for-sharing placeholders, and YAML-provisioned data sources.
9. Read examples of Prometheus metrics, Loki logs, and Tempo traces dashboards without conflating plugin query schemas.
10. Verify target UIDs before importing or applying provisioning.
11. Understand the consequences of preserving/changing dashboard UIDs, altering data source UIDs, and identifier collisions during import.
12. Distinguish dashboard provisioning, data source provisioning, Dashboard API, and dashboard JSON exports.
13. Identify other references such as dashboard links, annotation data sources, and Library panels.
14. Assess risks of exposing query content, endpoints/labels, and sensitive details in JSON committed to Git.
15. Perform a lab reading JSON, building a UID mapping table, verifying imports, and analyzing No data errors.
16. Recognize the limits of inferring behavior from a JSON file alone when backends, RBAC, or tenants are incompatible.

## 2. Why Learn to Read JSON?

In the Grafana UI, you pick a data source by a friendly name like **Prometheus Production**. However, dashboard-as-code typically stores a machine-readable reference, such as:

~~~json
{
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  }
}
~~~

From this snippet alone, we know:
- `type` is the plugin/query backend type the panel expects.
- `uid` is the data source identifier Grafana will look up in the **current environment/organization**.
- `metrics-prod` is not the Prometheus URL and not the data source's display name.
- JSON does not prove that the data source exists, the endpoint is valid, the metric exists, or the viewer has permission to query it.

### 2.1. Dependency Diagram

~~~mermaid
flowchart TD
    J["Dashboard JSON"] --> I["Dashboard identity<br/>UID, title, version"]
    J --> P["Panels / queries"]
    J --> V["Variables / annotations"]
    J --> L["Library panels / links"]
    P --> D["Data source references"]
    V --> D
    D --> M["Prometheus data source UID"]
    D --> O["Loki data source UID"]
    D --> T["Tempo data source UID"]
    M --> B["Backend + auth + tenant"]
    O --> B
    T --> B
~~~

Dashboard JSON primarily defines **how to fetch and present data**. Data sources are separate configurations with their own endpoints, credentials, and permission policies.

### 2.2. Why Do Errors Only Surface After Migration?

A JSON file can reference a UID that is valid in development yet absent in production. Another reference with the same UID may still exist but point to a different backend, causing the dashboard to **have data from the wrong environment**. Both are bugs that must be caught during review before deployment.

## 3. Identify the Right Schema Before Reading JSON Paths

Current Grafana documentation describes three models:

| Model | Indicators | Location of Dashboard Content | Meaning |
|---|---|---|---|
| **Classic** | Root has `panels`, `templating`, `time`, `uid` | Directly at root | Widely used legacy export/import model |
| **V1 Resource** | `apiVersion` is `dashboard.grafana.app/v1`, `kind` is `Dashboard` | `spec` contains Classic-style structure | Kubernetes-style resource wrapper |
| **V2 Resource** | `apiVersion` is `dashboard.grafana.app/v2` | `spec.elements`, `spec.layout`, `spec.variables`, `spec.timeSettings` | Newer model supporting rich layouts and explicit structure |

According to Grafana docs, **Classic** is the long-standing model, **V1 Resource** wraps Classic under `spec`, and **V2 Resource** has a genuinely different structure. A guide that only looks for `panels[]` at root will miss V2 dashboards.

### 3.1. Do Not Confuse Dashboard Version with Schema

- `schemaVersion` in Classic reflects the version of the **dashboard model structure**.
- `version` is the revision number of **dashboard** edits.
- `apiVersion` in a Resource refers to the **Dashboard API/resource schema** version.
- `metadata.resourceVersion` is metadata for resource/API update concurrency, not a business version number you assign.

These fields **cannot be substituted for one another**. Do not arbitrarily edit `schemaVersion` to "upgrade" a dashboard.

### 3.2. How to Decide How to Read a Schema

~~~mermaid
flowchart TD
    S["Open JSON file"] --> Q{"Has kind + apiVersion?"}
    Q -->|No| C["Classic<br/>read root.panels/templating"]
    Q -->|Yes| K{"apiVersion?"}
    K -->|dashboard.grafana.app/v1| V1["V1 Resource<br/>read spec.panels/templating"]
    K -->|dashboard.grafana.app/v2| V2["V2 Resource<br/>read spec.elements/layout"]
    K -->|Other| X["Check schema docs<br/>for the version/endpoint"]
~~~

This is a decision flow for common formats; plugins and legacy APIs may add to or transform the JSON.

## 4. How to Inspect JSON in Grafana Without Modifying Data

A common workflow in newer Grafana UIs:

1. Open the dashboard to inspect.
2. Select **Edit** if authorized.
3. Open **Dashboard options / View all settings**.
4. Locate the **JSON Model** tab.
5. Read `uid`, `panels`, or the displayed Resource structure.
6. If Git review is needed, use the appropriate **Export/Copy JSON** option.
7. Do not click Save changes when only viewing; exit and confirm the dashboard was not modified.

Menu names vary by Grafana version/edition. In some versions, JSON Model sits under Dashboard settings. If you lack Edit rights, use authorized API/export mechanisms; do not attempt to bypass RBAC.

### 4.1. Where Does JSON Come From?

Common sources:
- Dashboard JSON Model in the UI.
- JSON exported for sharing/importing.
- Dashboard files provisioned from a repository.
- API read responses for dashboards.
- JSON generated by Grafana Foundation SDK or dashboard-as-code tools.
- JSON wrapped in a Kubernetes-style Resource.

**Do not assume all these sources share the same wrapper.** For example, an API may add `metadata`, `status`, or a `dashboard`/`meta` envelope.

### 4.2. What JSON Does Not Tell You for Sure

Reading JSON alone does not prove:
- That the data source UID exists in the target organization.
- That the backend has compatible metrics, log labels, or trace schemas.
- That tokens/credentials are valid.
- That the user is authorized to query the data source and tenant.
- That panels render cleanly when the time range has no data.
- That referenced Library panels are installed on the new instance.

You must verify the target environment separately.

## 5. Classic Dashboard JSON Structure

The example below is an **illustrative syntactically valid JSON definition**, not a guaranteed complete importable payload for every Grafana version/plugin.

~~~json
{
  "id": null,
  "uid": "checkout-observe",
  "title": "Checkout Observability",
  "tags": ["checkout", "observability"],
  "timezone": "browser",
  "schemaVersion": 42,
  "version": 1,
  "refresh": "30s",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "templating": {
    "list": [
      {
        "name": "env",
        "type": "custom",
        "query": "prod,staging",
        "current": {
          "text": "prod",
          "value": "prod"
        }
      }
    ]
  },
  "annotations": {
    "list": []
  },
  "links": [],
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "Checkout request rate",
      "datasource": {
        "type": "prometheus",
        "uid": "metrics-prod"
      },
      "targets": [
        {
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "metrics-prod"
          },
          "expr": "sum(rate(http_requests_total{service=\"checkout\",env=\"$env\"}[5m]))"
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "reqps"
        },
        "overrides": []
      },
      "gridPos": {
        "x": 0,
        "y": 0,
        "w": 12,
        "h": 8
      }
    },
    {
      "id": 2,
      "type": "logs",
      "title": "Checkout recent errors",
      "datasource": {
        "type": "loki",
        "uid": "logs-prod"
      },
      "targets": [
        {
          "refId": "A",
          "datasource": {
            "type": "loki",
            "uid": "logs-prod"
          },
          "expr": "{service=\"checkout\",env=\"$env\"} |= \"error\""
        }
      ],
      "gridPos": {
        "x": 12,
        "y": 0,
        "w": 12,
        "h": 8
      }
    }
  ]
}
~~~

Reading the example in order:
1. Root `uid` is the **dashboard UID**: `checkout-observe`.
2. Root `id: null` means no database numeric ID is attached in the illustrative JSON.
3. `templating.list` declares dashboard variable `env`, used in queries.
4. `panels[0]` is a Time series using Prometheus data source UID `metrics-prod`.
5. `panels[0].targets[0].expr` is PromQL; `refId` = `A` identifies the query within the panel.
6. `panels[1]` uses Loki UID `logs-prod` to run a LogQL query.
7. `gridPos` describes position/size; it is not a data source.
8. `fieldConfig.defaults.unit` controls result formatting; it does not create another UID.

### 5.1. JSON Can Be Syntactically Valid While Panels Fail

A JSON parser accepting valid braces and strings does not mean a Grafana plugin/endpoint accepts all attributes in the example or that the backend has data. **Testing on a version-matched Grafana instance** confirms actual execution.

### 5.2. Do Not Confuse JSON Code Blocks with YAML Provisioning Files

Dashboard JSON describes a dashboard. A provisioning provider is a separate YAML file telling Grafana which directory/files to read. They may live in the same Git repository, but they are not the same structure.

## 6. Dashboard Identity: id, uid, title

### 6.1. Numeric `id`

In the Classic model, `id` is an internal number assigned by the Grafana database. A new dashboard typically has `id: null` before being saved. Numeric IDs should not be treated as stable keys for migrating across multiple Grafana instances.

### 6.2. Dashboard `uid`

`uid` is the identifier used to address a dashboard in APIs/URLs and when updating via code. Example:

~~~text
/d/checkout-observe/checkout-observability
~~~

In the URL, `checkout-observe` represents the dashboard UID; the trailing slug ties to the title and can change.

### 6.3. `title`

Display name is not a unique identity. Two dashboards can share the same title in different contexts; never rely on title to decide whether an import updates or creates new. For provisioning, avoid duplicate titles within the same folder to reduce conflicts.

### 6.4. Keep or Change UID When Copying?

- **Keep UID** when intending to update the same managed dashboard in the target instance.
- **Change UID** when creating an independent dashboard.
- **Do not overwrite by default** if an import reports a UID collision.
- **Check folder/organization** because URLs, permissions, and ownership may differ.

### 6.5. Dashboard UID Is Not Data Source UID

Both are named `uid` in JSON, so **location determines meaning**:
- Root `uid`: dashboard.
- `panels[].datasource.uid`: data source.
- `panels[].libraryPanel.uid`: Library panel.
- A `uid` inside links/annotations/resources: depends on the object.

Blindly finding/replacing every string named `uid` is insufficient for updating references accurately.

## 7. Panel ID and refId Are Not Data Source Identity

### 7.1. Panel Numeric ID

~~~json
{
  "id": 7,
  "type": "stat",
  "title": "Error ratio"
}
~~~

`id: 7` identifies the panel within the dashboard context; it does not point to a data source and does not grant query permissions.

### 7.2. Query `refId`

~~~json
{
  "targets": [
    {
      "refId": "A",
      "expr": "up"
    },
    {
      "refId": "B",
      "expr": "sum(up)"
    }
  ]
}
~~~

`refId` distinguishes queries/expressions within the same panel so transformations or expressions can reference them. The letter `A` is not a data source UID.

### 7.3. Layout `gridPos`

Classic panels have `gridPos.x`, `gridPos.y`, `gridPos.w`, `gridPos.h`. V2 Resource uses a separate layout structure. Panel positions can be copied without a data source existing, whereas data cannot.

## 8. Data Source: type, UID, name, numeric ID, and URL

A data source in Grafana can be identified in several ways:

| Property | Meaning | Illustrative Example |
|---|---|---|
| **Name** | Display name in the UI | Prometheus Production |
| **Plugin type** | Data source plugin type | `prometheus`, `loki`, `tempo` |
| **UID** | Data source identifier used in references | `metrics-prod` |
| **Numeric ID** | Internal database ID (if present) | 12 |
| **URL/endpoint** | Backend the data source connects to | `http://prometheus-demo:9090` |
| **Org/tenant/auth** | Access scope and security context | Per instance configuration |

### 8.1. Two Data Sources Can Share the Same Type

Examples:
- `metrics-dev` and `metrics-prod` both have `type: prometheus`.
- `logs-staging` and `logs-prod` both have `type: loki`.

**Do not replace UID with type**; type does not distinguish environments.

### 8.2. Two Data Sources with the Same UID Across Instances Can Point to Different Backends

A UID is only an identifier within its Grafana management scope. **Keeping the same UID across dev/prod** makes dashboard JSON reusable, provided each instance provisions the right data source and backend. Never assume identical UIDs guarantee identical data.

### 8.3. URL Is Not Inside a Typical Dashboard Reference

The snippet `{"type":"prometheus","uid":"metrics-prod"}` contains no endpoint. Endpoints and credentials are defined in **data source settings/provisioning**; during migration, verify them independently.

### 8.4. UID Formatting Rules

Recent Grafana releases enforce stricter data source UID formats. For dashboard-as-code, prefer simple, stable UIDs using Latin letters, digits, and hyphens—such as `metrics-prod`—rather than legacy UIDs with special characters. When reading older JSON, check the requirements of the target version.

## 9. Finding Data Sources at Panel Level

A Classic panel typically has the property:

~~~json
{
  "id": 1,
  "type": "timeseries",
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  },
  "targets": []
}
~~~

Common path: `panels[i].datasource`.

### 9.1. Why Does Panel-Level Data Source Exist?

The panel editor allows selecting a default data source for queries in the panel. When reading JSON, inspect this field for an overview, **but do not assume every query inside the panel uses that exact source**.

### 9.2. Values Can Vary by Version

In older JSON, `datasource` may be stored as a string name rather than a `{"type","uid"}` object. Newer versions generally use objects; reading/importing must match the version. Do not turn every string into a UID without checking schema and mappings.

### 9.3. Panel Type Does Not Determine the Data Source

`type: timeseries` is a visualization. It can receive data from Prometheus, Loki metric queries, SQL, other plugins, or Mixed. **Visualization type is not data source type.**

## 10. Finding Data Sources per Query Target

A panel can contain multiple queries, each with its own `refId` and data source reference:

~~~json
{
  "id": 8,
  "type": "timeseries",
  "title": "Request rate and log rate",
  "datasource": {
    "type": "datasource",
    "uid": "-- Mixed --"
  },
  "targets": [
    {
      "refId": "A",
      "datasource": {
        "type": "prometheus",
        "uid": "metrics-prod"
      },
      "expr": "sum(rate(http_requests_total[5m]))"
    },
    {
      "refId": "B",
      "datasource": {
        "type": "loki",
        "uid": "logs-prod"
      },
      "expr": "sum(rate({service=\"checkout\"}[5m]))"
    }
  ]
}
~~~

### 10.1. Key Takeaways

- `panels[...].datasource` can be **Mixed**.
- `targets[0].datasource.uid` = `metrics-prod`.
- `targets[1].datasource.uid` = `logs-prod`.
- If you only change the panel-level data source, you can **miss both real UIDs**.
- Grafana needs both data sources to exist with appropriate query permissions.

### 10.2. Mixed Is Not a Real Backend

`-- Mixed --` in the example is a pseudo data source selector. Do not try to create a regular data source named Mixed and treat it like Prometheus or Loki. Other special UIDs used for Grafana's internal data source or expression engine must also be distinguished from external backends.

### 10.3. Expressions and Transformations

A query `B` can be a Grafana expression referencing `A`, rather than querying another data source directly. When reading JSON, inspect plugin/query type, `refId`, expression, and target data source together.

## 11. A Table to Inventory Every Reference Accurately

When reviewing a dashboard, compile a table like this:

| JSON Path | Role | Type | UID to Verify |
|---|---|---|---|
| `panels[0].datasource` | Panel default | prometheus | `metrics-prod` |
| `panels[0].targets[0].datasource` | Query A | prometheus | `metrics-prod` |
| `panels[1].datasource` | Panel default | loki | `logs-prod` |
| `panels[1].targets[0].datasource` | Query A | loki | `logs-prod` |
| `panels[2].targets[0].datasource` | Trace search | tempo | `traces-prod` |
| `templating.list[...].datasource` | Variable query source | prometheus | `metrics-prod` |
| `annotations.list[...].datasource` | Annotation query | datasource-specific | Inspect separately |
| `panels[...].libraryPanel.uid` | Shared library panel | Not a data source | `shared-rate-panel` |

The goal is not to count how many times a UID appears, but to classify **the exact identifier type, exact path, and exact impact if missing**.

## 12. Prometheus References and PromQL in JSON

Classic target example:

~~~json
{
  "refId": "A",
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  },
  "expr": "sum by (service) (rate(http_requests_total{env=\"prod\"}[5m]))",
  "legendFormat": "{{service}}",
  "interval": "",
  "range": true
}
~~~

### 12.1. Distinguishing the Fields

- `datasource.type` says the query uses the Prometheus plugin.
- `datasource.uid` says which data source instance is used.
- `expr` holds the **PromQL** sent to the backend.
- `legendFormat` specifies series naming.
- `range` may indicate a range query mode in the plugin config.

### 12.2. Do Not Infer Metric Existence from JSON Alone

If the target UID is right but `http_requests_total` is missing in production, the panel still shows No data. Open Explore or Query Inspector with the same data source, time range, and labels to verify telemetry.

### 12.3. Do Not Edit PromQL to Fix "Datasource not found"

When the UID points to the wrong target, changing the query will not connect Grafana to the right backend. Fix the reference first, then verify the metric schema.

## 13. Loki References and LogQL in JSON

~~~json
{
  "refId": "A",
  "datasource": {
    "type": "loki",
    "uid": "logs-prod"
  },
  "expr": "{env=\"prod\",service=\"checkout\"} |= \"error\"",
  "queryType": "range"
}
~~~

`queryType`, field names, and other options can vary by Grafana/Loki plugin version; this is an illustrative target snippet.

### 13.1. Right UID, Wrong Labels

A Loki data source may query cleanly, yet in the target environment the label is `app` rather than `service`. That is a metric/log schema mismatch, not a UID error. Check Loki in Explore and inspect actual log labels.

### 13.2. Log Panels Differ from Metric Queries

Loki can return log streams or numeric results from LogQL metric queries such as `rate()`. Choosing `type: logs` or `type: timeseries` in the panel is a visualization choice; UID `logs-prod` remains the data source.

### 13.3. Do Not Embed Tokens or Log Secrets in JSON

Dashboard JSON must not hold bearer tokens, API keys, or raw log lines containing sensitive data in descriptions/links. Backend credentials belong in data source/infrastructure configuration.

## 14. Tempo References and TraceQL in JSON

A target using Tempo may contain:

~~~json
{
  "refId": "A",
  "datasource": {
    "type": "tempo",
    "uid": "traces-prod"
  },
  "queryType": "traceql",
  "query": "{ resource.service.name = \"checkout\" && duration > 500ms }"
}
~~~

Specific fields such as `query`, `queryType`, search options, and trace-ID lookups depend on the Tempo data source plugin/version. The example above is solely to **identify data source type/UID and query language**, not a payload guaranteed to import verbatim.

### 14.1. TraceQL Does Not Become PromQL

If a data source UID is changed from `traces-prod` to `metrics-prod` while leaving TraceQL intact, the target becomes invalid. UID and plugin type must agree with the target structure.

### 14.2. Distinguish Data Sources from Trace Links

A panel can query Prometheus while offering a data link that opens a trace in Tempo via an exemplar/trace ID. **The Tempo UID may live in data link configs or data-source-level settings without appearing as a metric panel target.** Do not conclude a dashboard does not use Tempo just because no target has `type = tempo`.

### 14.3. Cross-Signal References

During investigations:
- Prometheus UID serves error ratio/latency metrics.
- Loki UID serves logs.
- Tempo UID serves trace lookups.
- Derived fields / trace-to-logs links may rely on data source settings **outside the dashboard JSON**.

Thus, inventorying JSON is a starting point, not an instance-wide dependency scan.

## 15. Dashboard Variables and Their Data Sources

Dashboard variables belong to query UI configuration and can carry their own data source references. Example:

~~~json
{
  "templating": {
    "list": [
      {
        "name": "service",
        "type": "query",
        "datasource": {
          "type": "prometheus",
          "uid": "metrics-prod"
        },
        "query": "label_values(up, service)",
        "refresh": 2,
        "multi": true,
        "includeAll": true
      }
    ]
  }
}
~~~

In this example, even if all **panels** use Loki, the dashboard still requires Prometheus `metrics-prod` to populate the `$service` dropdown.

### 15.1. Variable Type Matters Too

| Variable Type | Can Require a Data Source Reference? | Example |
|---|---|---|
| **Query** | Yes | List of service labels from Prometheus |
| **Datasource** | Selects a data source by plugin type | Choosing Prometheus between dev/prod |
| **Custom** | Usually no | Static prod/staging list |
| **Constant** | Usually no | Fixed value for environment |
| **Text box** | Usually no | User enters a route |
| **Interval** | Not necessarily | 1m/5m/15m windows |

### 15.2. Variables Are Not Data Source UIDs

`$service` and `$env` are **interpolated values for queries**, not data source UIDs. A `$datasource` variable of type datasource serves a different purpose than a service variable.

### 15.3. Data Source Variables

If a dashboard allows choosing between development or production Prometheus, a datasource-type variable can be used. Panels/queries reference that variable in a plugin/version-compatible manner. **The chosen value must represent an actual data source with granted permissions**, not just an arbitrary display name.

### 15.4. Multi-Value Can Cause No Data

Inspect `multi`, `includeAll`, `current`, and query interpolation. If a target uses matcher `service="$service"` with multi-value enabled, queries may fail; where appropriate, use regex matchers and compatible formatting. This is a variable/query contract bug, separate from UIDs.

## 16. Annotations Also Have Data Sources

An annotation can use Grafana's internal data source or another Prometheus/Loki source.

Classic section example:

~~~json
{
  "annotations": {
    "list": [
      {
        "name": "Annotations & Alerts",
        "enable": true,
        "type": "dashboard",
        "datasource": {
          "type": "grafana",
          "uid": "-- Grafana --"
        }
      },
      {
        "name": "Deploy events",
        "enable": true,
        "datasource": {
          "type": "prometheus",
          "uid": "metrics-prod"
        }
      }
    ]
  }
}
~~~

### 16.1. Pseudo Data Source

`-- Grafana --` is an internal data source for contextual annotations/alerts. Do not treat it like an admin-provisioned Prometheus UID.

### 16.2. Missing Annotation Data Source

Dashboard panels may work normally while deployment annotations fail to appear if the annotation query's data source UID is wrong. When migrating, do not overlook `annotations.list[]`.

### 16.3. Annotations Differ from Panel Queries

Annotation queries place markers on the timeline; they do not sit under `panels[].targets`. Inventorying only panel targets misses this dependency.

## 17. Dashboard Links and Data Links: UIDs That Are Not Data Source UIDs

Dashboard JSON may include:
- `links[]` to other dashboards or external URLs.
- Panel links.
- Field data links in `fieldConfig`.
- Library panel references.
- URLs opening Explore or trace details.

Example:

~~~json
{
  "links": [
    {
      "title": "Checkout drilldown",
      "type": "link",
      "url": "/d/checkout-drilldown/checkout-detail?var-service=checkout"
    }
  ]
}
~~~

### 17.1. Two Different UIDs in the Same Dashboard

Suppose metric panels use `metrics-prod` and link to dashboard `checkout-drilldown`. Those are:
- Data source UID `metrics-prod`.
- Dashboard UID `checkout-drilldown`.

Running a blanket find/replace on every `uid` or every occurrence of `checkout` risks breaking unrelated links.

### 17.2. Links Can Reference Sources Outside JSON

Loki derived fields and Tempo trace-to-logs are typically configured on the data source itself, not necessarily inside dashboard JSON. Test the metrics → logs → traces flow on the target instance rather than inspecting JSON alone.

## 18. Library Panel UIDs and External Dependencies

A panel attached from a Library panel can store a separate reference, for example:

~~~json
{
  "id": 5,
  "title": "Shared request rate",
  "libraryPanel": {
    "name": "Shared request rate",
    "uid": "shared-rate-panel"
  }
}
~~~

### 18.1. Do Not Confuse `libraryPanel.uid`

`shared-rate-panel` is the UID of a **Library panel resource**. It is not a Grafana data source. A Library panel's query references another data source, yet the query definition might not be fully embedded in the dashboard JSON you are reading.

### 18.2. Moving to Another Instance

You may need to:
1. Create/provision the Library panel on the target instance.
2. Check the library UID and permissions.
3. Attach the reference accurately.
4. Ensure the Library panel's data source UID is valid.
5. Verify the dashboard after import.

A JSON file holding a reference without the corresponding library resource may show a broken panel.

### 18.3. Copying a Dashboard Does Not Guarantee Deep-Copying Library Resources

Using Save As on a dashboard may retain the old Library panel reference. If you want an independent copy, verify the UI and unlink/detach per your Grafana version.

## 19. Three JSON Formats: Different Reference Paths

### 19.1. Classic

~~~text
root
├─ uid                        -> dashboard UID
├─ panels[]
│  ├─ id                      -> panel numeric ID
│  ├─ datasource.uid          -> panel data source UID
│  ├─ targets[].datasource.uid -> target data source UID
│  └─ libraryPanel.uid        -> library panel UID (if present)
├─ templating.list[]
│  └─ datasource.uid          -> variable query data source UID
└─ annotations.list[]
   └─ datasource.uid          -> annotation data source UID
~~~

### 19.2. V1 Resource

~~~text
root
├─ apiVersion = dashboard.grafana.app/v1
├─ kind = Dashboard
├─ metadata.name              -> dashboard resource identifier
├─ metadata.annotations       -> folder / resource metadata
└─ spec                       -> mostly Classic structure
   ├─ uid                     -> dashboard UID in Classic spec
   ├─ panels[]                -> panel/query references
   ├─ templating.list[]       -> variables
   └─ annotations.list[]      -> annotations
~~~

Do not confuse a resource's `metadata.uid` with `metadata.name` or `spec.uid`; check the API contract for your active version. Under the new Dashboard API, **`metadata.name` is the identifier used on dashboard resource endpoints**, while `metadata.uid` may be system-assigned metadata.

### 19.3. V2 Resource

~~~text
root
├─ apiVersion = dashboard.grafana.app/v2
├─ kind = Dashboard
├─ metadata.name               -> dashboard UID in resource API
└─ spec
   ├─ title
   ├─ elements                 -> map of panel/library elements
   │  └─ panel-1
   │     └─ spec
   │        ├─ data            -> QueryGroup and query references
   │        └─ vizConfig       -> visualization config
   ├─ layout                   -> Grid/Rows/Tabs/AutoGrid...
   ├─ variables                -> dashboard variables
   ├─ annotations
   ├─ links
   └─ timeSettings
~~~

**Important:** V2 **cannot** be read using the V1 `spec.panels[].targets[]` formula. Panel elements are placed into the layout by reference name, while each query in the group carries its data source reference according to the V2 schema.

## 20. V1 Resource Wrapper Example

~~~json
{
  "apiVersion": "dashboard.grafana.app/v1",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-observe",
    "annotations": {
      "grafana.app/folder": "services-folder"
    }
  },
  "spec": {
    "id": null,
    "uid": "checkout-observe",
    "title": "Checkout Observability",
    "panels": [
      {
        "id": 1,
        "type": "timeseries",
        "title": "Request rate",
        "datasource": {
          "type": "prometheus",
          "uid": "metrics-prod"
        },
        "targets": [
          {
            "refId": "A",
            "expr": "up",
            "datasource": {
              "type": "prometheus",
              "uid": "metrics-prod"
            }
          }
        ]
      }
    ],
    "templating": {
      "list": []
    },
    "annotations": {
      "list": []
    },
    "time": {
      "from": "now-1h",
      "to": "now"
    },
    "schemaVersion": 42,
    "version": 1
  }
}
~~~

This is a **structural model for learning to read**, not a payload guaranteed to include every required field of a specific endpoint/version.

**Paths to look for:** `spec.panels[0].datasource.uid` or `spec.panels[0].targets[0].datasource.uid`. Do not look only at root.

## 21. V2 Resource Wrapper Example

V2 separates **element definitions** from **element placement in layout**. Below is an illustrative skeleton showing identification, variables, and layout; do not use as a production deployment file:

~~~json
{
  "apiVersion": "dashboard.grafana.app/v2",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-observe"
  },
  "spec": {
    "title": "Checkout Observability",
    "variables": [],
    "annotations": [],
    "links": [],
    "timeSettings": {
      "from": "now-1h",
      "to": "now",
      "timezone": "browser"
    },
    "elements": {},
    "layout": {
      "kind": "GridLayout",
      "spec": {
        "items": []
      }
    }
  }
}
~~~

### 21.1. Where Data Source References Live in V2

Individual panels are modeled under `spec.elements`. In Dashboard API v2:
- `spec.elements["panel-1"].spec.data` describes the query group.
- Each query links to a data source through the query group structure, e.g., **query group/plugin** info and **datasource.name** as the data source UID.
- `spec.elements["panel-1"].spec.vizConfig` describes visualization.
- `spec.layout` determines where the panel appears.

Exact paths depend on schema version/plugins. **Inspect actual exported JSON or the Swagger schema of your Grafana instance**, rather than forcing V2 into Classic's `{"type":"prometheus","uid":"..."}` shape.

### 21.2. Why Is There No `panels[]`?

V2 uses `elements` and `layout`, supporting multiple layout kinds, element references, and newer capabilities. Any inspection tool reading only `.panels[]` will report zero panels even when a V2 dashboard contains many elements.

### 21.3. Reading Resources Beyond JSON

The API can return `status.conversion` when converting models between V1 and V2 fails. If conversion failed is reported, do not proceed to replace UIDs on the broken converted structure; read using `storedVersion` and handle migration separately.

## 22. Exporting for External Sharing and `__inputs` Placeholders

Dashboards exported/imported through older workflows can include placeholders letting the importer select a data source at import time.

Illustrative example:

~~~json
{
  "__inputs": [
    {
      "name": "DS_PROMETHEUS",
      "label": "Prometheus",
      "type": "datasource",
      "pluginId": "prometheus",
      "pluginName": "Prometheus"
    }
  ],
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "datasource": {
        "type": "prometheus",
        "uid": "${DS_PROMETHEUS}"
      },
      "targets": [
        {
          "refId": "A",
          "datasource": {
            "type": "prometheus",
            "uid": "${DS_PROMETHEUS}"
          },
          "expr": "up"
        }
      ]
    }
  ]
}
~~~

### 22.1. Placeholders Are Not Resolved UIDs

`${DS_PROMETHEUS}` here is an **input placeholder**, not a real data source UID. The UI importer prompts the user to map it to a target data source. Some newer Dashboard APIs **do not resolve `__inputs` automatically**; do not send raw export-for-sharing files to an API expecting automatic UID substitution.

### 22.2. `__requires` Is Plugin Dependency Metadata

An export may include `__requires` describing plugin IDs/versions. This is not the list of data source UIDs referenced by panels. Do not mistake `__requires` for a target backend mapping.

### 22.3. Always Inspect JSON After Importing

Even when the UI importer prompts for data sources and finishes, open the saved JSON model and check whether references resolved to real UIDs—especially annotations, variables, and Mixed panels.

## 23. Distinguishing Dashboard Variables from Export Placeholders

| Item | Example | Who Resolves It? | Timing |
|---|---|---|---|
| Dashboard variable | `$env`, `$service` | Grafana interpolation/query context | When querying panels |
| Data source variable | `$metrics_source` | Grafana selects data source per dashboard | When panels/queries run |
| Export input placeholder | `${DS_PROMETHEUS}` | Mapping-aware import workflow | During import |
| File provisioning UID | `uid: metrics-prod` | Grafana data source provisioning | When creating/updating data sources |
| Dashboard UID | `uid: checkout-observe` | Grafana dashboard identity | When saving/deploying |

Do not turn `$service` into a UID; do not leave unresolved `DS_PROMETHEUS` placeholders in production dashboards. If using a data source variable, confirm it returns the right plugin type and respects permissions.

## 24. Provisioning Data Sources via YAML with Stable UIDs

To reuse the same dashboard JSON across environments, managing consistent data source UIDs can reduce manual JSON edits.

**Illustrative** example—do not use this endpoint outside a lab:

~~~yaml
apiVersion: 1
datasources:
  - name: Prometheus Production
    type: prometheus
    uid: metrics-prod
    access: proxy
    url: http://prometheus-demo:9090
    isDefault: false

  - name: Loki Production
    type: loki
    uid: logs-prod
    access: proxy
    url: http://loki-demo:3100
    isDefault: false

  - name: Tempo Production
    type: tempo
    uid: traces-prod
    access: proxy
    url: http://tempo-demo:3200
~~~

### 24.1. Role of `uid`

`uid` in data source provisioning establishes an identity that dashboard refs can target. Without an explicit UID, Grafana may generate an instance-specific one that differs across environments.

### 24.2. Separating URL and UID

- UID is used inside dashboard JSON to reference the data source object.
- URL points to the actual backend in that environment.
- **One consistent UID across instances can map to different URLs** per environment if intentionally designed that way.
- Never let a production instance accidentally provision a dev URL or vice versa.

### 24.3. Keep Secrets Out of Dashboards

Data source credentials are configured in secret managers or provisioning `secureJsonData` per policy. Never copy API tokens into panel JSON, query literals, or data link URLs.

### 24.4. Changing a UID Can Break Many Dashboards

Changing a data source UID after dashboards already depend on it leaves old references unable to find their source. Before renaming/recreating a data source, list all consumers and plan the migration.

## 25. Dashboard Provisioning vs. Data Source Provisioning

Grafana dashboard file provisioning uses a provider YAML to load dashboard definitions from a directory.

Illustrative example:

~~~yaml
apiVersion: 1
providers:
  - name: services-from-code
    orgId: 1
    folder: Services
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/services
~~~

### 25.1. The Provider Does Not Fix UIDs for You

The provider loads dashboard JSON from files. If the JSON references `metrics-prod` and that data source does not exist, the dashboard still fails. Provision data sources first or sequence them explicitly in the pipeline.

### 25.2. Dashboard UID Determines Which Object Updates

Per Grafana provisioning docs, a dashboard JSON with a UID lets Grafana find and update the dashboard with the matching UID when the file changes. Using another dashboard's UID by mistake risks overwriting it.

### 25.3. UI Edits and Source of Truth

When `allowUiUpdates: false`, UI modifications to provisioned dashboards are restricted. If UI edits are allowed, subsequent file syncs can still overwrite database changes. Define clearly whether Git/files or the Grafana UI is the **source of truth**.

### 25.4. V2 Resource Provisioning

Current Grafana docs require the **Kubernetes resource format** for provisioning v2/dynamic dashboards. Do not take bare Classic JSON and assume it can always be provisioned under every V2 mode. Check your target version's format and capabilities.

## 26. Migration Model: dev → staging → production

~~~mermaid
flowchart LR
    G["Git dashboard source"] --> CI["Validate + review"]
    CI --> DEV["Dev Grafana"]
    CI --> STG["Staging Grafana"]
    CI --> PRD["Production Grafana"]
    DEV --> D1["Data source UIDs<br/>dev mapping"]
    STG --> D2["Data source UIDs<br/>staging mapping"]
    PRD --> D3["Data source UIDs<br/>prod mapping"]
~~~

### 26.1. Two UID Strategies

**Strategy A — Stable UIDs across multiple instances**

- Dashboard JSON uses `metrics-primary`.
- Each instance provisions a Prometheus data source with UID `metrics-primary`.
- Backend URLs/permissions vary per environment.

Advantage: minimal JSON rewriting. Risk: requires strict mapping control so backends never mix.

**Strategy B — Distinct UIDs per environment**

- Dev: `metrics-dev`.
- Staging: `metrics-staging`.
- Prod: `metrics-prod`.
- Templates/pipelines render JSON using environment variables or explicit mappings.

Advantage: inspecting a UID immediately reveals the environment, reducing mistakes inside a multi-environment instance. Risk: requires a reliable generator and validation.

### 26.2. Neither Strategy Always Wins

The choice depends on:
- Whether each instance serves one environment or multiple.
- Who manages data source provisioning.
- Permissioning and tenant isolation workflows.
- Dashboard reuse/migration frequency.
- Capability to review mappings in CI.

### 26.3. Building a Mapping Table

| Logical Role | Dev UID | Prod UID | Expected Plugin |
|---|---|---|---|
| Metrics | `metrics-dev` | `metrics-prod` | prometheus |
| Logs | `logs-dev` | `logs-prod` | loki |
| Traces | `traces-dev` | `traces-prod` | tempo |

This table is a **review input**, not a license to blindly run text replacement across every JSON file.

## 27. Inspecting JSON Without Altering the Dashboard

You can use an **authorized** export and JSON inspection tools on a lab machine. The illustrative commands below are for learning how to inspect, not meant to be run within this article's scope.

### 27.1. Verify Valid JSON

Using `jq`:

~~~bash
jq -e . dashboard.json >/dev/null
~~~

This checks syntax only. It **does not** verify Grafana schemas, plugin support, or backend permissions.

### 27.2. Read Dashboard Identity in Classic

~~~bash
jq '{id, uid, title, schemaVersion, version}' dashboard.json
~~~

If the JSON is a V1 Resource:

~~~bash
jq '{apiVersion, kind, resourceName: .metadata.name, dashboardUid: .spec.uid, title: .spec.title}' dashboard-resource-v1.json
~~~

If the JSON is a V2 Resource:

~~~bash
jq '{apiVersion, kind, resourceName: .metadata.name, title: .spec.title, elementNames: (.spec.elements | keys)}' dashboard-resource-v2.json
~~~

### 27.3. Find Every Object with a `datasource` Property

~~~bash
jq -r '
  .. | objects | .datasource?
  | select(type == "object")
  | [.type // "", .uid // "", .name // ""] | @tsv
' dashboard.json
~~~

This searches generically and prints objects placed under `datasource`. It **does not** guarantee coverage of V2 query references using different schemas, does not print full source paths, and can include pseudo data sources. Manual review per the exact model is still required.

### 27.4. List Targets in Classic

~~~bash
jq -r '
  .panels[]? as $panel
  | $panel.targets[]?
  | [
      ($panel.id | tostring),
      ($panel.title // ""),
      (.refId // ""),
      (.datasource.type // ""),
      (.datasource.uid // "")
    ]
  | @tsv
' dashboard.json
~~~

For V1 dashboards, change the source path from `.panels` to `.spec.panels`. For V2, use `spec.elements` and its query schema.

### 27.5. Do Not Do Whole-File String Replacement

A blanket "replace every `prod` with `staging`" can alter:
- Data source UIDs.
- Metric label filters.
- Panel titles/descriptions.
- Dashboard links.
- Library panel UIDs.
- URLs and annotation text.

Modify **exact paths on exact objects**, backed by diff review and tests. Prefer generating dashboards from templates or parameterized configs rather than blind string replacement.

## 28. Pre-Import Data Source Reference Verification Workflow

Follow a sequential checklist:

1. Identify JSON schema: Classic/V1/V2.
2. Identify dashboard UID and target folder.
3. Record `version`/`schemaVersion` in JSON.
4. Inspect all panel data source refs.
5. Inspect all query `target.datasource` refs.
6. Check Mixed panels and expression data sources.
7. Check variable query data sources.
8. Check annotation data sources.
9. Check Library panel references and external dependencies.
10. Check Explore/data links/trace links for extra UIDs or URLs.
11. Cross-check the UID list against real data sources on the target instance.
12. Confirm each UID's plugin type.
13. Confirm backend URL/tenant/environment matches the intended target.
14. Check dashboard variables and label schemas.
15. Verify target users will have query permissions.
16. Choose import strategy: create new or update exact dashboard UID.
17. Import into lab/staging first.
18. Open the dashboard and verify both values and data sources via hover/Query Inspector.
19. Open Prometheus/Loki/Tempo in Explore to verify each signal path.
20. Record the deployed JSON/commit and rollback plan.

Never skip step 13 simply because a UID exists—a valid UID pointing to the wrong backend can be more dangerous than a "Data source not found" error.

## 29. Distinguishing Error Messages Caused by Wrong JSON References

| Symptom | Likely Cause | Check |
|---|---|---|
| **Data source not found** | UID does not exist in org/instance | Compare `datasource.uid` against Settings/Data sources |
| **Plugin not found** | `type` has no matching plugin | Check installed plugins/versions on instance |
| **Permission denied** | User/backend lacks access | Check data source permissions and tenant |
| **No data** | UID valid, but query/labels/time range wrong | Open Query Inspector/Explore |
| **Panel shows A, missing B** | Target B uses a different data source UID | Inspect `targets[]`, Mixed |
| **Service dropdown empty** | Variable query data source UID broken | Check `templating.list[].datasource` |
| **Missing deploy markers** | Annotation data source unmapped | Check `annotations.list[]` |
| **Trace link broken** | Tempo data source/link UID wrong or trace expired | Check link/Tempo settings |
| **Library panel fails to render** | Missing library UID/resource | Check Library panel dependency |
| **Import overwrites another dashboard** | Dashboard UID collision | Stop and verify intent |
| **Import doesn't prompt for data source** | JSON lacks `__inputs` or uses another workflow | Check whether real UIDs already match |
| **API rejects JSON with `__inputs`** | Unresolved placeholders | Export as-code, resolve before API call |
| **V2 parser says no panels** | Tool only reads `panels[]` | Read `spec.elements` |
| **Version conflict 409** | Dashboard/resource changed concurrently | Re-read metadata, use proper concurrency control |
| **Chart unit changed after import** | FieldConfig/transformations differ | Inspect Data and overrides |
| **URL after import differs from expected** | Different dashboard UID/title/folder | Check `uid`, folder, links |
| **Data appears from wrong environment** | Same UID mapped to wrong endpoint | Check data source settings/backend |
| **Related alert missing** | Dashboard JSON does not include all alert rule resources | Check Grafana Alerting resources separately |

### 29.1. Error Triage Priority

- **403/permissions:** inspect permissions; never swap UIDs to bypass policy.
- **404/data source not found:** inspect references and provision the source properly.
- **No data:** verify data, time range, variable queries, and label semantics.
- **Wrong environment:** halt rollout and check mapping immediately, as sensitive data may be displayed in the wrong context.

## 30. Distinguishing Dashboard JSON from Permissions and Source Configuration

A common misconception is believing committing dashboard JSON to Git also deploys:
- Prometheus/Loki/Tempo servers.
- Data source credentials.
- User/team/folder permissions.
- Tenant isolation.
- New Grafana alert rules.
- Loki derived fields and Tempo trace-to-logs.
- Certain plugin resources or Library panel definitions.

These components have **separate resources/configurations**. Dashboard JSON can point to them, but it does not automatically create every dependency.

### 30.1. Dependency Graph Must Include External Items

~~~mermaid
flowchart LR
    C["Dashboard JSON"] --> DS["Data source UIDs"]
    C --> LIB["Library panel UIDs"]
    C --> LINK["Dashboard links"]
    DS --> CFG["Data source settings"]
    CFG --> END["Backend endpoint + credentials"]
    END --> TEN["Tenant + RBAC"]
    LIB --> LQ["Library panel queries"]
    LINK --> DST["Destination dashboard UID"]
~~~

### 30.2. Runtime Authorization Differs from Config Identity

A valid data source UID does not prove a viewer has permission. When accounts hold Viewer roles or backends enforce tenant headers, test with matching accounts. Never insert secrets into JSON to "fix" missing permissions.

## 31. Security Checks Before Committing JSON to Git

Dashboard JSON can still leak sensitive info even without data source passwords:

- PromQL/LogQL/TraceQL referencing services, tenants, or customer labels.
- Dashboard titles, descriptions, annotations, and alert links.
- Internal URLs inside panel/data links.
- Hostnames, paths, and endpoint names.
- Internal Text panels.
- Variable defaults holding sensitive IDs/context.
- Custom plugin JSON with unexpected fields.

### 31.1. Secret Handling

Never commit:
- API keys, bearer tokens.
- Cookies.
- Client secrets.
- Passwords, database credentials.
- Raw logs/traces containing PII.
- Authorization headers.
- Snapshot URLs containing restricted content.

### 31.2. Least Privilege

Use a least-privilege service account for deployments. Data source credentials must be managed outside dashboards, e.g., via a secret manager or provisioning `secureJsonData` per policy. Avoid hardcoding sensitive endpoints/tenants in public dashboard repositories.

### 31.3. Semantic Diff Review, Not Just Syntax

A JSON diff can change a UID on a single line yet affect every panel. Document in the pull request:
- Which logical data source changed?
- Old UID → New UID?
- Target backend environment?
- List of affected panels/variables/annotations?
- Test results?
- Rollback plan?

## 32. Lab A — Reading a Classic Dashboard

**Objective:** From JSON, locate the exact dashboard UID and data source UIDs.

### 32.1. Lab Data

Use the Classic example in section 5; no live backend connection is needed.

### 32.2. Steps

1. Identify the three root fields `id`, `uid`, `title`.
2. Explain why `id: null` does not mean the dashboard UID is missing.
3. Find `panels[0].datasource.uid`.
4. Find `panels[0].targets[0].datasource.uid`.
5. Find `panels[1].datasource.uid`.
6. Record the plugin type of each UID.
7. Find variable `env` inside `templating.list`.
8. Note the difference between `schemaVersion` and `version`.
9. Explain the purpose of `gridPos`.
10. Build a table mapping UIDs to logical roles.

**Expected Results:**
- Dashboard UID = `checkout-observe`.
- Prometheus UID = `metrics-prod`.
- Loki UID = `logs-prod`.
- Do not treat `refId: A` or `id: 1` as a data source UID.

## 33. Lab B — Finding Hidden UIDs in Mixed Panels and Variables

**Objective:** Never miss a data source when a panel queries multiple sources.

1. Read the Mixed JSON in section 10.
2. Note whether the panel-level data source is a physical backend.
3. Record the UIDs of target A and target B.
4. State why changing only `-- Mixed --` will not fix target errors.
5. Add the variable query example with `datasource.uid = metrics-prod` from section 15.
6. Assume only `metrics-prod` is missing on the target instance.
7. Predict which parts will fail: Prometheus target, variable, and potentially panels depending on the variable.
8. Predict that the Loki target may still query if it does not depend on the Prometheus variable.
9. Compile a pre-import checklist.
10. Explain why you should not find/replace every occurrence of `prod`.

**Passing Criteria:** Learners distinguish panel-level, target-level, and variable-level data source refs and locate every critical UID.

## 34. Lab C — Comparing Classic, V1, and V2

**Objective:** Read the right paths for each model.

1. Open the Classic example in section 5.
2. Open the V1 Resource in section 20.
3. Open the V2 Resource in section 21.
4. For Classic: point to root `panels`.
5. For V1: point to `spec.panels`.
6. For V2: point to `spec.elements` and `spec.layout`.
7. Identify in V2 where element names, query/data specs, and visualization specs reside.
8. Explain why a script reading only `.panels[]` fails on V2.
9. Note where to consult Grafana Swagger/schemas when fields inside QueryGroup are unclear.
10. State how to identify dashboard UID in the Resource API.

**Passing Criteria:** Do not mix Classic paths with V2; recognize `metadata.name` in the Resource API and that data source UIDs live in query/data bindings.

## 35. Lab D — Simulated Production Import Check

**Objective:** Plan mappings and post-import verification without touching real production.

### 35.1. Scenario

Dev has:
- `metrics-dev` (Prometheus).
- `logs-dev` (Loki).
- `traces-dev` (Tempo).

Prod has:
- `metrics-prod`.
- `logs-prod`.
- `traces-prod`.

### 35.2. Procedure

1. Create a mapping table by logical roles.
2. Check dashboard UID: updating an existing dashboard or creating a new copy?
3. Verify plugin type before every mapping.
4. Check panel-level and target-level references.
5. Check variables and annotations.
6. Check mixed-panel references.
7. Check library-panel UIDs separately.
8. Check dashboard/data links to Tempo and Loki.
9. Describe the risk if a UID points to a staging backend in production.
10. Import only into lab/staging if permitted.
11. Open Query Inspector to confirm the query source.
12. Record results and a rollback strategy.

**Passing Criteria:** Learners demonstrate that importing is not merely picking names in the UI, but ensuring consistency across the entire dependency graph.

## 36. Lab E — Reviewing Provisioning JSON/YAML

**Objective:** Distinguish data source configuration from dashboard configuration.

1. Read the data source YAML in section 24.
2. Record the three UIDs and three plugin types.
3. Explain that `url` is an endpoint, not a UID.
4. Read the dashboard provider YAML in section 25.
5. Identify the directory holding dashboard definitions.
6. State why the provider does not automatically create Prometheus/Loki/Tempo.
7. Describe deployment order: data sources first, dashboards second.
8. Explain why UI edits can be overwritten by provisioning.
9. State the benefit of a stable dashboard UID.
10. Design CI steps to validate JSON syntax and verify UID mappings.

**Passing Criteria:** Learners distinguish *dashboard definition*, *data source configuration*, and *provider configuration*; never commit secrets in dashboard JSON.

## 37. Full Investigation Scenario: Checkout Has No Logs After Import

### 37.1. Symptoms

A `Checkout Observability` dashboard imports successfully. The request rate panel displays data; the logs panel reports Data source not found; the Trace button opens the wrong Tempo instance.

### 37.2. Hypotheses

- The Prometheus panel UID is correct.
- The Loki panel still points to `logs-dev`.
- Tempo links or data-source-level derived fields / trace-to-logs were not updated.
- Dashboard JSON is valid, yet external references are incomplete.

### 37.3. Investigation Steps

1. Confirm JSON schema.
2. Read dashboard UID, folder, and panel names.
3. Check request-rate `target.datasource.uid`.
4. Check logs-panel `target.datasource.uid`.
5. Check whether data source `logs-dev` exists in prod.
6. Check whether Loki data source `logs-prod` has the right tenant/labels.
7. Verify where trace-opening data links are configured.
8. Check Tempo data source UID and TraceQL/trace ID lookup.
9. Inspect Loki derived fields and Tempo trace-to-logs if authorized.
10. Test with a real Viewer account, not only admin.
11. Record fixes in both JSON mappings and separate data source configs.
12. Reimport/redeploy via the pipeline and re-verify.

### 37.4. Conclusion

Failures can span **multiple layers**: wrong UIDs, valid data sources pointing to wrong backends, missing permissions, differing labels, or links outside the dashboard. Separate each layer so you do not "fix" an already valid query.

## 38. Self-Check Questions

**Q1.** In Classic JSON, how do root `uid` and `panels[0].datasource.uid` differ?

**Q2.** How does dashboard `id` differ from `uid`?

**Q3.** How does `schemaVersion` differ from `version`?

**Q4.** If `datasource.type` is `prometheus`, does that guarantee UID `metrics-prod` exists?

**Q5.** Why does panel `type: timeseries` not prove it queries Prometheus?

**Q6.** For a Mixed panel, where must you look for data sources?

**Q7.** Why might a dashboard with Loki panels still require a Prometheus data source for a variable?

**Q8.** Can an annotation query have its own UID?

**Q9.** Which resource does `libraryPanel.uid` identify?

**Q10.** Where does a V1 Resource store the Classic dashboard?

**Q11.** Does a V2 Resource have `spec.panels[]` like Classic?

**Q12.** In the new Resource Dashboard API, which field identifies the dashboard resource on the endpoint?

**Q13.** Is the placeholder `${DS_PROMETHEUS}` a real production UID?

**Q14.** Why might `__inputs` fail to resolve when calling an API directly?

**Q15.** Does having the same UID across dev and prod mean pointing to the same backend?

**Q16.** If an import reports a duplicate dashboard UID, should you immediately overwrite?

**Q17.** Why is editing `url` inside dashboard JSON not how you change the Prometheus endpoint?

**Q18.** Why is a script searching `.panels[].datasource.uid` insufficient for V2 and Mixed?

**Q19.** If a panel shows No data without reporting Data source not found, what else must you check?

**Q20.** Does dashboard JSON automatically deploy credentials, RBAC, and tenant isolation?

### Answer Key

1. Root UID identifies the dashboard; nested UID identifies a data source.
2. ID is an internal number; UID is an identifier kept stable for URLs/APIs.
3. `schemaVersion` describes the model format; `version` is the dashboard edit revision.
4. No, you must check the data source in the target instance/org.
5. Timeseries is a visualization, not a backend type.
6. At panel-level and on **each** `targets[].datasource`, including expressions.
7. A variable query can use a different source from panel data.
8. Yes; `annotations.list` can reference separate data sources.
9. A Library panel resource, not a data source.
10. Inside `spec`.
11. Not in the main structure; V2 uses `spec.elements` and `spec.layout`.
12. `metadata.name` per the Dashboard Resource API.
13. No; it is an import input placeholder that must be resolved.
14. Not all endpoints/APIs perform UI import mapping.
15. No, URL/backend configs on each instance may differ.
16. No; verify whether you intend to create a new copy or intentionally update the existing dashboard.
17. Endpoints belong to data source settings/provisioning; dashboards only reference the UID.
18. V2 lacks that path, and Mixed holds UIDs at the query level.
19. Queries, labels, variables, time range, backend retention, and permissions.
20. No; those are independent configurations and policies.

## 39. JSON Review Checklist Before Committing/Importing

- [ ] Identified the exact schema: Classic, V1 Resource, or V2 Resource.
- [ ] Dashboard UID matches create/update intent.
- [ ] Numeric dashboard ID handled properly when copying/importing.
- [ ] Did not confuse `schemaVersion` with `version`.
- [ ] Read metadata/folder/organization context.
- [ ] Every panel-level data source has an appropriate type/UID.
- [ ] Every query target checked individually, not just panel default.
- [ ] Mixed panels have valid UIDs for every query.
- [ ] Annotation data sources checked.
- [ ] Variable query data sources checked.
- [ ] Data source variables have proper plugin types/values.
- [ ] Export `__inputs` resolved where required.
- [ ] `__requires` not mistaken for data source mapping.
- [ ] V2 reads `elements/layout` instead of Classic `panels`.
- [ ] Library panel UIDs classified separately and resources exist.
- [ ] Dashboard/data links have valid destination UIDs and URLs.
- [ ] Target UIDs exist in the right Grafana organization/instance.
- [ ] Data source UIDs point to the right environment/backend, not merely matching names.
- [ ] Plugin types match query languages and plugins are installed.
- [ ] Metric/log/trace schemas are compatible.
- [ ] Backend permissions and tenant isolation verified.
- [ ] No secrets/tokens/PII in JSON.
- [ ] Dashboard provider and data source provisioning distinguished.
- [ ] Provisioning source of truth defined.
- [ ] No accidental overwrite of dashboards with colliding UIDs.
- [ ] Valid JSON syntax and schema compatible with target Grafana.
- [ ] Tested No data, missing data source, and permission denied cases.
- [ ] Diff review, owner, and rollback plan documented.
- [ ] Post-import checks run in Explore, Query Inspector, and data links.
- [ ] Saved/reloaded and cross-checked against the same dashboard UID and live data sources.

## 40. Official References

- **Grafana Dashboard JSON model:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/view-dashboard-json-model/ — distinguishing Classic, V1 Resource, and V2 Resource, dashboard fields, and accessing JSON Model.
- **Grafana Dashboard API:** https://grafana.com/docs/grafana/latest/developer-resources/api-reference/http-api/dashboard/ — Dashboard Resource API v1/v2, `metadata.name`, `spec`, elements/layout structure, and conversion handling.
- **Grafana provisioning:** https://grafana.com/docs/grafana/latest/administration/provisioning/ — provisioning data sources and dashboards, stable UIDs, provider files, and overwrite warnings.
- **Grafana Import dashboards:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/import-dashboards/ — importing JSON and selecting data sources/UIDs.
- **Grafana Observability as Code:** https://grafana.com/docs/grafana/latest/as-code/ — ways to manage dashboards and Grafana resources via code.
- **Grafana Foundation SDK key concepts:** https://grafana.com/docs/grafana/latest/as-code/foundation-sdk/foundation-sdk-key-concepts/ — `DataSourceRef` with `type` and `uid`, builders for dashboards/panels/queries.
- **Grafana data source UID format:** https://grafana.com/whats-new/2025-05-05-enforcing-stricter-data-source-uid-format/ — stricter UID rules in newer versions.

JSON examples in this lesson are intentionally simplified to highlight individual fields. When importing or provisioning, always export and test against your organization's real Grafana instance, as plugins and dashboard models vary by version.

## 41. Key Takeaways

**Reading dashboard JSON means reading a relationship map, not hunting for a single UID.** First recognize Classic, V1 Resource, or V2 Resource; locate dashboard identity, panels/elements, query targets, variables, annotations, links, and library references. In Classic, data sources typically appear as `{"type":"prometheus","uid":"metrics-prod"}` objects at both panel and target levels. In V1, this lives inside `spec`; in V2, panels and queries are modeled in `spec.elements` while layout sits in `spec.layout`.

**Do not conflate identifiers.** Dashboard UID, data source UID, Library panel UID, panel numeric ID, and query refId serve different purposes. A data source UID points to an independently configured object with a backend URL, authentication, and tenant. It does not guarantee query success, grant permissions, or prove the environment is right.

**Safe migration means inventorying and verifying all dependencies.** Check every panel/target/variable/annotation reference, import placeholder, and data source provisioning mapping; verify plugin types, backends, permissions, and metric/log/trace schemas. When updating dashboard-as-code, use diff reviews, staging tests, and rollbacks; never blindly replace UIDs or overwrite without confirming the target object. A properly read dashboard is one for which you can clearly answer **which resource it is, which panel queries which source, how that source is identified, and what migrating environments will affect**.
