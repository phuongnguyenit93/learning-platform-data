# Distinguishing Classic and Schema v2 Models by Version

> **Chapter:** Dashboards as Code  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Context:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. This lesson guides distinguishing the Classic dashboard structure from the Dashboard Schema V2 model, choosing a version-compatible format, and deploying dashboards-as-code safely.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why a dashboard JSON can be valid in one Grafana version yet rejected by another API, provisioning tool, or Grafana release.
2. Identify the **Classic dashboard model** structure from fields such as `uid`, `title`, `schemaVersion`, `panels`, `gridPos`, `targets`, `templating`, and `time`.
3. Describe the core idea of **Dashboard Schema V2**: separating content structure, elements, data/queries, and layout into strongly typed objects.
4. Distinguish dashboard data model, API resource wrapper, endpoint, file provisioning provider, `schemaVersion`, and dashboard revision.
5. Explain why incrementing `schemaVersion` in Classic does not convert a dashboard to Schema V2.
6. Compare how panels, visualizations, queries, data sources, layouts, variables, annotations, and links are stored between the two models.
7. Verify Grafana version, feature availability, API, plugin, and tooling conditions before creating or converting dashboards.
8. Distinguish requirements of the Classic Dashboard HTTP API from newer resource APIs where supported by the environment.
9. Assess conversion risks from Classic to V2 or vice versa—especially rows, tabs, layouts, library panels, transformations, and plugin options.
10. Keep dashboard UID and data source/link identifiers consistent when changing formats for the same logical dashboard.
11. Organize repositories, code reviews, validation, testing, and rollbacks for dashboards-as-code.
12. Complete a lab classifying, comparing, test-deploying, and evaluating compatibility between both models.

**Core question:** "Which model does this dashboard file belong to, which Grafana ingestion path supports it, and what content or behavior might change when switching models?"

## 2. Why Must Dashboards-as-Code Maintainers Understand Both Models?

Dashboards are not only edited in the UI. Many teams store dashboards in Git, generate JSON from code, import via HTTP API, or provision via files. The data structure produced by tools and accepted by Grafana therefore becomes a technical contract.

Within the Grafana ecosystem, the long-established **Classic** model coexists with the newer **Dashboard Schema V2** direction, which has a different structure. V2's presence, stability level, and import/export paths vary by version, configuration, edition, API, and management tooling.

A common scenario:

- Team A exports a Classic dashboard from a long-running Grafana instance.
- Team B uses a V2 dashboard generator to leverage newer layouts or resource APIs.
- The deployment pipeline still sends every file to an endpoint or file provider configured the legacy way.
- Both JSON files parse cleanly, yet the server rejects one format, or conversion drops functionality.
- On-call engineers open the new dashboard and see missing panels, No data, or broken links.

**Syntactically valid JSON is not enough.** You must confirm format, version, endpoint, and semantics.

### 2.1. Four Layers Not to Collapse

| Layer | Question | Example |
|---|---|---|
| Dashboard data model | Which fields describe the dashboard? | Classic panels/targets or V2 elements/layout |
| API representation | How does the API wrap the data model? | Dashboard payload or resource with metadata/spec |
| Transport/deployment | How does the file reach Grafana? | UI import, HTTP API, resource API, provisioning |
| Runtime capability | What features do Grafana/plugins execute? | Visualizations, variables, transformations, layouts |

A structurally valid V2 spec does not mean legacy APIs accept V2 specs directly. A Classic dashboard opening in the UI does not mean current exporters automatically output V2 files.

### 2.2. Both Models Solve the Same Job

Both Classic and V2 aim to describe:

- Dashboard title, tags, description;
- Time range and refresh;
- Variables, annotations, links;
- Panels and visualization types;
- Data queries to Prometheus, Loki, Tempo;
- Options, field configurations, and transformations;
- Layout and content groupings.

The difference lies in **data organization** and **how components are identified and wired**, not two different kinds of metrics.

## 3. Terminology Glossary to Avoid Version Confusion

| Term | Meaning | Not Synonymous With |
|---|---|---|
| **Classic dashboard model** | Traditional dashboard JSON structure, typically with `panels` and `gridPos` | A specific Grafana version |
| **Dashboard Schema V2** | Newer structured object model for describing dashboards | The value `schemaVersion=2` |
| **schemaVersion** | Numeric field describing Classic structure version used by Grafana for migrations | Dashboard Schema V2 |
| **`version`** in Classic | Server-side revision of dashboard content | Grafana version or Schema V2 |
| **Grafana server version** | Running product build | `schemaVersion` of a dashboard |
| **Datasource plugin version** | Version of the corresponding plugin/query editor | Prometheus/Loki/Tempo backend version |
| **API version** | Endpoint version or resource type supported by the API | Dashboard content revision |
| **resource apiVersion** | Value indicating resource kind/version in resource-style APIs | Classic `schemaVersion` |
| **Dashboard UID** | Long-lived identifier for the same logical dashboard | Numeric database ID or panel ID |
| **JSON schema/contract** | Validatable structural fields/types | Quality of displayed data |

### 3.1. Illustrating Two Commonly Conflated Values

~~~text
Classic dashboard:
  "schemaVersion": 39

Resource-style representation encountered when supported by the server:
  "apiVersion": "dashboard.grafana.app/<supported-version>"
~~~

These two values describe **two different axes**. `39` does not mean the dashboard is "on product V39"; the resource `apiVersion` string is not a replacement for Classic `schemaVersion`.

### 3.2. Do Not Hardcode Minimum Versions Without Verification

Schema V2 capabilities may be introduced, refined, experimental, or change API paths across Grafana releases. Environments can also be affected by feature flags, Cloud rollouts, plugin support, permissions, and IaC tool support.

This lesson avoids prescribing a single fixed minimum version for all deployments. Record the exact build number, consult docs/release notes for **the exact running version**, verify actual features, and run a smoke test against the chosen endpoint.

## 4. Visualizing the Classic Dashboard Structure

Classic is the familiar format found in many dashboard JSON exports from traditional Grafana. It typically keeps panels as an array and embeds visualization, query, and positioning configs directly inside each panel.

~~~mermaid
flowchart TD
    A["Classic Dashboard JSON"] --> B["uid / title / schemaVersion / version"]
    A --> C["time / refresh / timezone"]
    A --> D["templating.list / annotations.list / links"]
    A --> E["panels array"]
    E --> F["panel id / type / title"]
    E --> G["targets / datasource"]
    E --> H["gridPos / options / fieldConfig"]
    E --> I["transformations / links"]
~~~

### 4.1. Abbreviated Classic JSON

~~~json
{
  "id": null,
  "uid": "checkout-overview",
  "title": "Checkout - Overview",
  "schemaVersion": 39,
  "version": 1,
  "tags": ["checkout", "observability"],
  "timezone": "browser",
  "refresh": "30s",
  "time": {
    "from": "now-6h",
    "to": "now"
  },
  "templating": {
    "list": []
  },
  "annotations": {
    "list": []
  },
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "Checkout RPS",
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 0
      },
      "datasource": {
        "type": "prometheus",
        "uid": "prom-prod"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total{service=\"checkout\"}[5m]))"
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "reqps"
        },
        "overrides": []
      },
      "options": {}
    }
  ]
}
~~~

This is a **Classic structural example**, not a guaranteed complete payload for importing into every version. Real exports can contain additional fields, a different `schemaVersion`, plugin metadata, and data source/visualization configurations varying by build.

### 4.2. Identifying Fields

- `uid`: logical dashboard identifier.
- `id`: internal numeric ID, typically `null` when creating new via proper flows.
- `title`: display name.
- `schemaVersion`: Classic structure version used by Grafana to manage migrations.
- `version`: dashboard revision, not Grafana version.
- `panels`: list of panels.
- `panels[].id`: numeric panel ID inside the dashboard.
- `panels[].type`: visualization type.
- `panels[].targets`: queries or query targets.
- `panels[].gridPos`: panel position and size.
- `templating.list`: dashboard variables.

### 4.3. Do Not Assume Dashboards Only Have These Fields

Grafana adds or modifies fields across schemas/plugins/features. Therefore, source JSON from the exact Grafana build or a version-pinned generator rather than hand-crafting files solely from minimal examples.

## 5. Panels and Layout in Classic

### 5.1. Position Attached Directly to the Panel

In Classic, panels typically carry `gridPos`:

~~~json
{
  "id": 7,
  "type": "timeseries",
  "title": "Checkout error ratio",
  "gridPos": {
    "x": 12,
    "y": 0,
    "w": 12,
    "h": 8
  }
}
~~~

`x`/`y`/`w`/`h` express grid placement. Valid dimensions and responsive behavior depend on the layout system and version.

### 5.2. Panel IDs Are Typically Numeric

Panel ID differs from dashboard UID. A link to panel 7 can break if regenerating the dashboard assigns the panel a new ID, even when dashboard UID stays the same.

### 5.3. Rows and Grouping

Some Classic dashboards include `row` type panels, collapsed states, or nested panels depending on schema/version. Do not flatten the entire panel list into top-level items without inspecting row structure; doing so can lose content grouping, collapse state, and display order.

### 5.4. Library Panels

Classic can include references to library panels or related metadata. Do not unintentionally convert library elements into standalone panels during conversion. Shared library panels have their own lifecycle, permissions, and consumer list.

### 5.5. Repeated Panels

A panel repeating on a variable is cloned by Grafana at runtime. When exporting or migrating, distinguish the source panel definition from runtime-rendered instances. Do not save runtime duplicates as independent panels if the original intent is a repeat template.

## 6. Queries and Data Sources in Classic

A Classic panel typically contains:

- `datasource` with type and UID;
- `targets` with refIds A, B, C;
- plugin-specific query expressions;
- options like instant/range, legend, format, interval;
- panel-level transformations.

### 6.1. Prometheus Example

~~~json
{
  "datasource": {
    "type": "prometheus",
    "uid": "prom-prod"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum by (service) (rate(http_requests_total[5m]))",
      "legendFormat": "{{service}}"
    }
  ]
}
~~~

This example only shows query/data source fields; it is not a complete panel.

### 6.2. Loki and Tempo Remain Plugin-Specific

A Prometheus target can hold a PromQL `expr`; a Loki target holds LogQL; Tempo has the trace plugin's query model. **Sharing the Classic model does not mean targets for all data sources have identical schemas.**

When exporting from Grafana or generating from code, verify:

- Data source UID exists;
- Plugin ID and backend;
- Query language and field names;
- Instant/range query mode;
- Time range;
- Tenant/authorization;
- Interpolated variables;
- Data links and trace fields.

### 6.3. A Succeeding Query Does Not Prove the Dashboard Is Correct

A metric query may return data while having the wrong grouping or unit for the operational question. Dashboards-as-code require semantic testing, not merely importable JSON.

## 7. Variables, Annotations, and Time Range in Classic

### 7.1. Variables

Classic typically uses `templating.list` to declare variables:

~~~json
{
  "templating": {
    "list": [
      {
        "name": "service",
        "label": "Service",
        "type": "query",
        "datasource": {
          "type": "prometheus",
          "uid": "prom-prod"
        },
        "query": "label_values(http_requests_total, service)",
        "multi": false,
        "includeAll": false
      }
    ]
  }
}
~~~

Query variable structures can vary across plugins and versions; this example illustrates the concept and is not guaranteed to import verbatim in every UI/importer.

### 7.2. Time Settings

The `time` field typically holds `from`/`to`, while `refresh`/`timezone` sit at dashboard level. When migrating, preserve:

- Relative vs. absolute range;
- Refresh interval;
- Timezone;
- Week/fiscal settings if used;
- Time picker options;
- Default range and freshness policies.

### 7.3. Annotations and Dashboard Links

Annotations and links can have separate dashboard-level configs. When changing models, check not just panels but also:

- Deployment markers;
- Alert annotations;
- Dashboard links;
- External runbook links;
- Panel data links;
- URL parameters for variables.

A dashboard that opens cleanly yet loses links to Loki/Tempo degrades incident investigation value significantly.

## 8. Core Idea of Dashboard Schema V2

Dashboard Schema V2 aims to structure dashboards using **explicitly typed objects**, separating visual/content descriptions from layout and representing data/queries in a more structured model.

A conceptual view:

~~~mermaid
flowchart TD
    A["Dashboard V2 spec"] --> B["Identity, title, description"]
    A --> C["elements"]
    A --> D["layout"]
    A --> E["variables"]
    A --> F["timeSettings / annotations / links"]
    C --> G["Panel / LibraryPanel / element kinds"]
    G --> H["Visualization specification"]
    G --> I["Data / query group"]
    D --> J["Grid / rows / tabs / auto layout when supported"]
~~~

Actual object names and layout types must be checked against the exact schema and version. This diagram depicts **separation of concerns**, not a final JSON contract.

### 8.1. Separating Elements from Placement

An obvious difference from Classic is that V2 places elements inside `elements` and describes placement/structure inside `layout`, rather than attaching `gridPos` directly to each panel as in the legacy model.

This lays the foundation for richer layout types and structured dashboard organization when supported by the server.

### 8.2. Objects with kind/spec

V2 commonly uses a `kind` and `spec` pattern to describe element kinds, visualization configurations, data groups, queries, and layouts. Understand these as structured blocks with concrete schemas.

Do not convert arbitrary Classic objects into made-up `kind`/`spec` objects expecting Grafana to accept them. Use an official converter/schema for the **exact version**.

### 8.3. Dashboard V2 Is a Data Model, Not a New Query Language

Moving from Classic to V2 does not automatically:

- Convert PromQL to TraceQL;
- Generate logs or traces;
- Create exemplars;
- Replace a Prometheus data source;
- Normalize `service` and `service_name` labels;
- Fix p95 or error ratio math;
- Grant Viewer permissions to a data source.

V2 changes how a dashboard is described; telemetry correctness must still be tested separately.

## 9. Identifying a Resource-Style V2 Dashboard

In APIs with a resource model, a dashboard may be represented by a wrapper with `apiVersion`, `kind`, `metadata`, and `spec`. **Do not confuse this wrapper with a raw dashboard spec or a Classic import format.**

### 9.1. Conceptual Shape Example

~~~json
{
  "apiVersion": "dashboard.grafana.app/<supported-version>",
  "kind": "Dashboard",
  "metadata": {
    "name": "checkout-overview"
  },
  "spec": {
    "title": "Checkout - Overview",
    "elements": {},
    "layout": {},
    "variables": [],
    "timeSettings": {}
  }
}
~~~

**Warning:** This is an **illustrative JSON skeleton**, not a deployable payload. `<supported-version>`, empty structures, and omitted fields are incomplete/invalid under real schemas. Resource API group/version, metadata, dashboard UID mapping, and spec contents must be pulled from official docs/schemas or real server exports.

### 9.2. API Wrapper Differs from Spec

A tool may operate on:

- The entire resource object (`apiVersion`/`kind`/`metadata`/`spec`);
- Only the `spec` portion;
- An API-specific create/update payload;
- A specialized export format.

Never substitute one structure for another. For example, a legacy API may expect a `dashboard`/`overwrite` envelope, whereas a resource endpoint expects resource `metadata`/`spec`.

### 9.3. Resource apiVersion Is Not schemaVersion

A resource's `apiVersion` indicates the API/representation version. Do not insert Classic `schemaVersion=2` into a V2 object to "enable V2."

### 9.4. Quick Shape Inspection Table

| Indicator | Likely Interpretation |
|---|---|
| Root has `panels` array, `templating.list`, `schemaVersion` | Classic dashboard |
| Root has `dashboard` object and `overwrite`/`folderUid` | API envelope containing a dashboard; read nested `dashboard` |
| Root has `apiVersion`/`kind`/`metadata`/`spec` | Resource wrapper; identify API group and `spec` |
| `spec` has `elements`, `layout`, `variables`, `timeSettings` | Indicates V2 data model |
| Large numeric `schemaVersion` | Insufficient to prove Classic runs on every version |
| `apiVersion: 1` in provisioning YAML | Provider configuration, **not** Dashboard Schema V2 |

Do not classify solely by `.json`/`.yaml` extension or `v2` in a filename.

## 10. Elements and Panel Model in V2

### 10.1. Elements Are Identifiable Objects

The V2 model defines elements separately, typically with keys/IDs referenced by layout. Each element carries a kind and spec per schema.

This contrasts with Classic, where a single panel holds visuals, queries, and `gridPos` together.

### 10.2. Visualization Configuration

Panel visual settings still revolve around familiar concepts:

- Visualization plugin/type;
- Field units, min/max;
- Per-field overrides;
- Options such as legend, tooltip, display mode;
- Thresholds and mappings;
- Transformations where the schema/type provides them.

However, exact field locations in V2 do not necessarily match Classic's `fieldConfig`/`options` at panel root. Use version-matched exports or schema definitions rather than stuffing Classic panel JSON into a V2 spec.

### 10.3. Query/Data Group

V2 structures data and queries differently from Classic's panel-attached `targets` array. Do not assume the transformation is merely renaming `targets` to `queries`.

Preserve:

- refId A/B/C;
- Data source type/UID;
- Query expressions;
- Instant/range mode;
- Query interval/format;
- Hide or visibility flags;
- Transformations;
- Error handling and data frame semantics.

### 10.4. Library Elements

If V2 and your deployment's feature set support library element references, check keys/UIDs and permissions. Do not clone a library panel into an independent panel during model migration without deciding to detach its lifecycle.

## 11. Layout in V2: Benefits and Compatibility Risks

A major difference is that layout can be modeled separately from element content.

### 11.1. Classic gridPos

~~~text
panels[0].gridPos = {x:0, y:0, w:12, h:8}
panels[1].gridPos = {x:12, y:0, w:12, h:8}
~~~

### 11.2. V2 Layout Organizes Elements

~~~text
elements:
  rps-panel: ...
  errors-panel: ...

layout:
  type: grid-or-another-supported-layout
  items:
    - references: rps-panel
    - references: errors-panel
~~~

This is **pseudo-structure**, not valid importable V2 YAML. Actual field names and layout kinds depend on schema/version.

### 11.3. Rows, Tabs, and Auto-Layout

Flexible layout features may appear in versions/modes supporting V2 or newer dashboards. Individually verify support for:

- Grid layout;
- Rows/collapsible sections;
- Tabs;
- Auto grids;
- Repeated elements;
- Responsive layout;
- Library element references.

Do not assume every Schema V2 deployment supports all of the above, or that Classic lacks rows.

### 11.4. Conversions Can Lose Layout Data

If a converter does not understand a layout kind, data may be:

- Flattened into a grid;
- Stripped of collapse state;
- Stripped of tabs;
- Visually reordered;
- Assigned altered panel IDs/links;
- Stripped of repeat settings;
- Missing certain plugin-specific options.

Before migrating, list all layout features in use and capture/record the expected layout in a lab.

## 12. Variables, Annotations, Links, and timeSettings in V2

### 12.1. Variables

V2 represents variables per its own schema; do not copy Classic `templating.list` objects verbatim and merely rename the container.

Preserve the semantic contract:

- Variable name;
- Type;
- Query or custom values;
- Data source;
- Default/current values;
- Refresh behavior;
- Multi-value and Include All;
- URL parameters/data links;
- Dependencies between variables.

### 12.2. Annotations

Annotations for deploys, alerts, or incident markers must be preserved or recreated under the V2 schema. After conversion, test an interval containing a known deployment event.

### 12.3. Dashboard Links and Data Links

A link targeting a destination dashboard UID must not have that UID silently changed when converting the source dashboard's model. Data links must retain field/label placeholders or their equivalents.

### 12.4. Time Settings

V2 introduces `timeSettings` rather than mirroring Classic `time`/`refresh`/`timezone` at old locations. Verify:

- Default relative range;
- Timezone;
- Refresh interval;
- Time picker constraints;
- Absolute URL ranges;
- Report/export behavior.

### 12.5. Do Not Assume Matching Field Names Are Equivalent

Fields sharing a name in different structures or schemas can have different meanings. Verify runtime behavior after import rather than relying solely on text search.

## 13. Classic vs. Schema V2 Comparison Table

| Aspect | Classic | Schema V2 |
|---|---|---|
| Core organization | Dashboard with `panels` array | Dashboard spec with `elements` and `layout` per schema |
| Panel identifier | Typically numeric panel `id` | Model element identity/key, plus internal IDs where applicable |
| Panel placement | `gridPos` inside each panel | `layout` separated from element |
| Queries | `targets` inside panel | Structured V2 data/query group |
| Visualization | `type`, `fieldConfig`, `options` inside panel | Visualization config per spec/type |
| Variables | `templating.list` | Variables per V2 schema |
| Time | `time`, `refresh`, `timezone` | `timeSettings` and corresponding fields |
| Annotations/links | Dashboard fields and panel links | Corresponding V2 structures |
| Rows/tabs | Rows per Classic capabilities | Different layout kinds if supported by server |
| Common APIs | Classic dashboard HTTP API and legacy UI import | V2-capable APIs/formats in supporting versions |
| File provisioning | Many deployments use Classic JSON | Verify provider/version before using V2 directly |
| IaC tooling | Broadly supported | Depends on tool/provider/library version |
| Plugin options | Classic panel JSON schema | Requires V2 plugin/adaptation support |
| Migration | Classic `schemaVersion` upgrades | Conversion is a separate step with risks |
| Dashboard UID | Must stay stable | Must also preserve logical UID/identity |
| Testing | Queries/layout/links/RBAC | Same tests, plus conversion/representation |

This table is a conceptual comparison, not a fixed promise of endpoints or feature availability.

## 14. Three Kinds of "Version" to Control Simultaneously

### 14.1. Grafana Server Version

Determines code and capabilities of the dashboard engine, UI, API, and plugin integrations.

### 14.2. Classic schemaVersion

Indicates only the Classic dashboard schema level. When Grafana upgrades, `schemaVersion` in an exported file may increase. Do not use this number as proof that the server supports Dashboard Schema V2.

### 14.3. Resource apiVersion

When using resource-style APIs, `apiVersion` expresses the representation and API stability accepted by the server. Alpha/beta/stable labels may evolve across releases; never guess an endpoint across versions.

### 14.4. Dashboard Content Version/Revision

Saving a dashboard repeatedly increments `version` without changing UID or model. This is a revision/concurrency mechanism, not proof of V2 migration.

### 14.5. Plugin and Backend Versions

Prometheus, Loki, Tempo, and visualization plugins have independent lifecycles. Dashboard JSON schema may be valid while:

- A query option is unsupported by the plugin;
- A TraceQL feature is absent in the running Tempo version;
- A PromQL function or native histogram semantics differ on the backend;
- A panel plugin is not installed;
- Transformations require newer Grafana capabilities.

**A good compatibility matrix tracks multiple versions, not a single number.**

## 15. Version Capability Verification Workflow

Because Schema V2 capabilities vary across releases and deployments, avoid rules like "Grafana >= X always supports every V2 workflow" without evidence.

### 15.1. Collecting Inventory

| Layer | Must Record |
|---|---|
| Grafana server | Full version, build, edition/deployment |
| Dashboard editor | Does active editor/mode export V2 or Classic? |
| Dashboard APIs | Endpoints and `apiVersions` advertised by the server |
| File provisioning | Provider version and accepted formats |
| UI import/export | Actual input/output JSON formats |
| Terraform/provider | Provider version and supported dashboard format |
| Jsonnet/Grafonnet/SDK | Library version and output model |
| Data source plugins | Prometheus/Loki/Tempo plugin versions |
| Backends | Prometheus/Loki/Tempo versions |
| Visualization plugins | ID/version and support status |
| Feature flags | Enabled/provisioned flags if relevant |
| Role/RBAC | Create/update/read/provision permissions |

### 15.2. Sample Verification Matrix

| Capability | Environment A | Environment B | Action |
|---|---|---|---|
| Classic dashboard import | PASS/FAIL | PASS/FAIL | Verify UI/API |
| Classic file provisioning | PASS/FAIL | PASS/FAIL | Deploy a lab fixture |
| V2 editor/export | PASS/FAIL/BLOCKED | PASS/FAIL/BLOCKED | Inspect feature |
| V2 resource endpoint | PASS/FAIL/BLOCKED | PASS/FAIL/BLOCKED | Check API discovery/docs |
| V2 file provisioning | PASS/FAIL/BLOCKED | PASS/FAIL/BLOCKED | Do not guess |
| Classic → V2 conversion | PASS/FAIL/BLOCKED | PASS/FAIL/BLOCKED | Test fidelity |
| V2 → Classic conversion | PASS/FAIL/BLOCKED | PASS/FAIL/BLOCKED | Especially newer layouts |
| Panel plugin compatibility | PASS/FAIL | PASS/FAIL | Query + render |
| IaC tool V2 support | PASS/FAIL | PASS/FAIL | Check provider version contract |

Record evidence from the actual server/features/schemas. Never assume Environment B matches Environment A.

### 15.3. Test in a Lab, Do Not Guess from Menu Names

When Grafana adds features or preview modes, UI labels can change across rollouts. Use a minimal dashboard fixture and test export/import/round-trip via supported workflows, recording errors if features are absent.

### 15.4. Managing a Mixed-Version Fleet

When an organization runs multiple Grafana instances at different versions:

- Document the lowest supported target;
- Do not ship V2-only artifacts where no V2 path exists;
- Split build artifacts if two formats are genuinely required;
- Run tests on each target;
- Pin generator/schema/provider versions;
- Never let a pipeline auto-convert in production without review.

## 16. APIs: Classic Endpoints and Resource APIs

### 16.1. Classic Dashboard HTTP API

Grafana versions can expose traditional APIs such as:

~~~http
GET /api/dashboards/uid/checkout-overview
Authorization: Bearer <TOKEN>
~~~

Or create/update via a commonly used endpoint:

~~~http
POST /api/dashboards/db
Authorization: Bearer <TOKEN>
Content-Type: application/json
~~~

Traditional create/update payloads typically wrap the dashboard in an envelope alongside metadata such as `folderUid`/`overwrite`:

~~~json
{
  "dashboard": {
    "id": null,
    "uid": "checkout-overview",
    "title": "Checkout - Overview",
    "schemaVersion": 39,
    "panels": []
  },
  "folderUid": "team-checkout",
  "overwrite": false,
  "message": "Update checkout overview"
}
~~~

This is an **abbreviated illustrative payload** and may need fields/versions matching the actual API. Token is a placeholder; never put secrets in source.

### 16.2. Resource-Style APIs

On Grafana builds supporting resource-style APIs, a resource is identified by API group/version, namespace, kind, metadata, and spec. Sending/receiving V2 specs does not necessarily match the traditional endpoint.

Check:

1. API group/version advertised by the server.
2. Documented create/read/update/delete endpoints for that version.
3. Resource name and dashboard UID mapping.
4. Metadata like `resourceVersion` when concurrency control is needed.
5. Namespace/organization semantics.
6. RBAC/authorization.
7. Responses and error codes.
8. Migration and version upgrade policies.

Never send a full V2 resource object into `/api/dashboards/db` just because both are JSON.

### 16.3. Do Not Infer API Paths from Schema Names

The name Dashboard Schema V2 does not guarantee a fixed URL containing `v2`. Retrieve the actual endpoint from API documentation/discovery on the running Grafana build.

### 16.4. Watch Concurrency

Legacy APIs have their own version/revision logic. Resource APIs may use different metadata/version tracking. Follow each endpoint's update/revision contract; do not unconditionally enable `overwrite` on conflicts.

## 17. File Provisioning Does Not Automatically Understand Every Model

Grafana file provisioning reads dashboard definitions from a configured path. Which dashboard formats the provider accepts and whether it accepts V2 directly must be verified per Grafana version.

### 17.1. Provider YAML Is a Separate Layer

Example provider config:

~~~yaml
apiVersion: 1
providers:
  - name: checkout-dashboards
    orgId: 1
    folderUid: team-checkout
    type: file
    disableDeletion: false
    allowUiUpdates: false
    updateIntervalSeconds: 30
    options:
      path: /var/lib/grafana/dashboards/checkout
~~~

This is an illustrative provider sample requiring verification against the real deployment. **`apiVersion: 1` in provisioning YAML says nothing about Dashboard Schema V2.** It belongs to the provider's config schema.

### 17.2. Two File Groups to Distinguish

- Provider configuration describes where to read and how to organize.
- Dashboard definition describes the dashboard itself.

Do not drop an entire new-API resource wrapper into a dashboard folder expecting an older file provider to understand it.

### 17.3. Checklist Before Provisioning V2

- Does target Grafana support V2?
- Does the file provider support consuming V2 directly?
- Is a converter/export to Classic needed?
- Are layout kinds and element types supported?
- Is UID mapping preserved?
- Do referenced data source UIDs exist?
- After sync, does the UI render properly?
- What is the lifecycle behavior when modifying or deleting files?

If any mandatory item is unverified, mark BLOCKED instead of testing in production.

### 17.4. UI Edits and Source of Truth

A file-managed dashboard can have UI edits overwritten during sync. This is true for both Classic and V2. Pick one source of truth and define how changes are submitted.

### 17.5. Deleting or Changing File Formats Can Be Misinterpreted

Replacing a Classic file with a V2 file unrecognized by the provider can break or delete the dashboard depending on provisioning/deletion behavior. Back up first and test removal/rollback in a lab before migrating.

## 18. Dashboards-as-Code Tooling and Output Formats

Not every dashboards-as-code tool outputs the same model.

### 18.1. Common Approaches

- Classic JSON exported and stored in Git;
- Generators using Jsonnet/Grafonnet or similar libraries;
- Terraform/Pulumi or IaC providers;
- Scripts creating/updating dashboards via HTTP API;
- Resource APIs/CRDs where versions/infrastructure support them;
- UI editor paired with export/review;
- File provisioning from a repository.

### 18.2. Comparing Capabilities Required of Tooling

| Question | Why It Matters |
|---|---|
| Generates Classic or V2? | Determines target API/provisioning |
| Pins provider/library versions? | Prevents sudden output schema shifts |
| Provides stable element identifiers? | Prevents links/panel identities from shifting |
| Supports target layout kinds? | Prevents losing tabs/rows |
| Has a round-trip converter? | Verifies content preservation |
| Has validation/schema generation? | Catches invalid objects early |
| How are data source UIDs managed? | Prevents querying the wrong environment |
| How are secrets managed? | Keeps credentials out of JSON |
| Produces readable review diffs? | Reduces unintended changes |
| Supports rollback? | Fast recovery if migration fails |

### 18.3. Do Not Force a Format Upgrade Just Because Tooling Has V2

A project running reliably on Classic can remain on Classic if requirements are met and the target version supports it. Migrate only when benefits are clear and systems, tests, and owners are ready.

### 18.4. Do Not Mix Generator Output Schemas

If a Jsonnet library outputs Classic while another pipeline's provider expects a V2 resource, introduce a defined, tested conversion step. Never merge two artifacts via text substitution.

## 19. Classic → Schema V2 Migration Workflow

Converting models is a mini-project, not renaming a few keys.

~~~mermaid
flowchart TD
    A["Inventory Classic + target versions"] --> B["Export backup and pin revision"]
    B --> C["Check V2 capability + API path"]
    C --> D{"Supported?"}
    D -->|No| E["Keep Classic / BLOCKED"]
    D -->|Yes| F["Convert using supported path in lab"]
    F --> G["Validate schema and identities"]
    G --> H["Visual + query + link parity tests"]
    H --> I{"Parity accepted?"}
    I -->|No| J["Fix mapping or roll back"]
    I -->|Yes| K["Promote with versioned rollback"]
~~~

### 19.1. Step 1 — Document Purpose and Owners

Record dashboard UID, audience, operational questions, data source requirements, and owners. A dashboard with a similar title but a different purpose should not overwrite another simply due to UID collision.

### 19.2. Step 2 — Capture Baseline

Save Classic source, commit SHA, Grafana/server versions, panel inventory, data source UIDs, variables, links, and redacted screenshots.

### 19.3. Step 3 — Check V2 Capability

Confirm the target supports:

- V2 spec;
- Planned API/transport;
- Plugin/panel types;
- Layout kinds in use;
- File provisioning or IaC providers if needed;
- Version pinning and rollback.

### 19.4. Step 4 — Use a Supported Converter

Prefer officially documented tools/exports/migration paths for the exact version over custom scripts renaming `panels` to `elements`. If a custom converter is unavoidable, enforce schema-based tests and document unsupported features.

### 19.5. Step 5 — Preserve Identity

For the same logical dashboard:

- Dashboard UID must remain unchanged;
- Panel links must be audited;
- Data source UIDs must map properly;
- Variable names must be kept or migrated;
- Library references must be checked;
- Query `refId`s and data flows must retain semantics.

### 19.6. Step 6 — Test Feature Parity

Do not compare panel counts alone. A dashboard with the same 8 panels can still lose:

- Repeat logic;
- Transformations;
- Hidden queries;
- Interval overrides;
- Legends/thresholds;
- Annotations;
- Trace links;
- Row collapse states;
- Layout/tab behavior.

### 19.7. Step 7 — Promote with Rollback

Deploy to canary/staging and run regressions. If conversion drops critical behavior, roll back to the backed-up Classic version instead of forcing on-call engineers onto a degraded dashboard.

## 20. Mapping Checklist Between Both Models

| Contract | Classic Typical Location | V2 Equivalent to Verify | Test |
|---|---|---|---|
| Dashboard identity | `uid` | Resource identity/UID mapping | Legacy dashboard links still open |
| Title/tags | `title`, `tags` | Corresponding spec metadata | Search/menu |
| Time range | `time`, `refresh`, `timezone` | `timeSettings` | Default range |
| Variables | `templating.list` | `variables` | Multi-value/All |
| Annotations | `annotations.list` | `annotations` | Markers display |
| Dashboard links | `links` | `links` | Navigation |
| Panel identity | `panels[].id` | Element identity/panel reference | Deep links |
| Panel visualization | `type`, `options`, `fieldConfig` | `VizConfig` or equivalent | Rendering parity |
| Query | `targets`, `datasource` | Corresponding query/data model | Query Inspector |
| Transformations | Panel `transformations` | Data/element transformations | Result parity |
| Position | `gridPos` | `layout` | Visual order |
| Rows | `row` panels/collapsed | Supported layout elements | Expand/collapse |
| Repeat | Panel variable repeat | Supported repeat semantics | Multiple values |
| Library panel | Library references | Library element reference | Shared changes |
| Panel data links | `fieldConfig` links/options | Visualization/link equivalent | Loki/Tempo |
| Alert context | Rule/panel annotations | Dashboard/panel mapping | Alert links |
| Permissions | Folder/org/data source outside file | Same outside data model | Viewer access |

"V2 equivalent to verify" means we do not assert a single fixed JSON field path across every V2 release.

## 21. V2 → Classic Can Be Harder Than the Reverse

A V2 dashboard may use layouts/features that Classic or the target importer cannot represent equivalently. When downgrading or sharing with older Grafana:

- Identify features exclusive to newer target versions;
- Check whether converters support Classic export;
- List sections that will flatten or drop;
- Redesign the dashboard back to legacy grids/rows if needed;
- Preserve metric query semantics;
- Never trust an export that has not been round-trip tested;
- Test on the exact older Grafana version.

### 21.1. Watch Out for Tabs or New Layouts

If a V2 dashboard relies on tabs/auto-layout unknown to Classic, conversion can alter the entire navigation flow. This is not merely cosmetic: operators may lose their drill-down path from RED overview to dependencies.

### 21.2. Library Panels and Transformation Order

If a converter turns references into copies or alters transform order, data can group or join incorrectly. Verify values and labels, not just panel count.

### 21.3. Newer Plugins on Older Servers

Even if JSON shape converts cleanly, visualization plugins or data source query settings may still fail to run on the target Grafana version.

## 22. UIDs, Panel IDs, and Links Across Schema Changes

### 22.1. Dashboard UID Is a Long-Term Contract

Keep the UID if it remains the `checkout-overview` dashboard, whether Classic or V2. Never generate a new UID just because the format changed.

### 22.2. Panel Deep Links

Classic typically uses numeric panel IDs. V2 uses element identities in `spec`. Verify how the target Grafana API/UI maps element identities to panel URLs or panel IDs.

Do not assume deep links to old panels automatically resolve to the corresponding V2 elements. Test links from runbooks/alerts to every critical panel.

### 22.3. Dashboard Links / Data Links

A link from an error ratio panel to Loki/Tempo Explore must preserve:

- Source dashboard UID;
- Service/environment/region variables;
- Time range;
- Target data source UID;
- Label/attribute mappings;
- Trace ID if request-level;
- Authorization/tenant.

### 22.4. Do Not Silently Rename Variables

Even if the variable model migrates, renaming `service` to `app` while links still pass `var-service` can open targets with a broader scope than intended.

### 22.5. Folder UID Is a Separate Layer

Folders/organizations may be managed outside the dashboard data model. Moving from Classic to V2 does not exempt checking RBAC, folder permissions, and data source access.

## 23. Multi-Environment: Where Classic, Where V2?

An organization may run lab, staging, and production on different Grafana versions.

### 23.1. Rules Based on Actual Targets

| Environment | Actual Capability | Suitable Deployment Format |
|---|---|---|
| New lab | V2 endpoint tested PASS | Can experiment with V2 |
| Staging | Both Classic and V2 verified | Either per release plan |
| Older production | Only Classic path verified | Stay on Classic or defer migration |
| Shared Grafana organization | Many dashboards sharing UID namespace | Avoid clone collisions |
| Cloud managed | Features provided by service plan/rollout | Use supported API/path; no custom plugin installs |

This matrix is an example based on hypothetical test results, not a claim about real environments.

### 23.2. One Source of Truth, Multiple Build Artifacts When Needed

When targeting multiple versions, you can:

1. Maintain one reviewed definition source;
2. Pin generators/converters;
3. Emit separate Classic and V2 artifacts when necessary;
4. Validate each artifact;
5. Test each format on its matching server;
6. Document output mapping/feature parity;
7. Never let two pipelines manage the same UID in the same organization.

### 23.3. Avoid Version Drift

Pin:

- Grafana server version range;
- Dashboard generator/provider version;
- API/resource version;
- Plugin versions;
- Data source backend assumptions;
- JSON schema/tool dependencies;
- Release artifact checksums/revisions.

Never use `latest` image/tags as bug-reproduction evidence.

## 24. Static JSON Checks and Semantic Contracts

### 24.1. Basic Static Checks

For Classic:

- Valid root shape;
- Non-empty UID;
- `panels` is an array;
- No unintended duplicate panel IDs;
- Queries include data sources and `refId`s;
- Variables are declared;
- Links contain no tokens;
- No wrong-environment target UIDs.

For V2:

- Resource wrapper/spec matches API version;
- Elements and layout have valid structure;
- Every layout reference points to an existing element;
- Query/data groups match schema;
- Visualization plugin types are supported;
- Variables/annotations/time settings are valid;
- Identity mapping is clear.

### 24.2. Checking Classic Shape with jq

Illustrative command for environments with `jq`; does not replace JSON schema validation:

~~~bash
jq -e '
  (.dashboard? // .) as $d
  | ($d.uid | type == "string")
    and ($d.panels | type == "array")
' dashboard-classic.json
~~~

This accepts either a `dashboard` envelope or raw Classic. It does not prove Grafana accepts every panel/query.

### 24.3. Preliminary Check for V2 Resource Shape

~~~bash
jq -e '
  (.kind == "Dashboard")
  and (.apiVersion | type == "string")
  and (.spec.elements | type == "object")
  and (.spec.layout | type == "object")
' dashboard-resource.json
~~~

If a V2 spec is saved **without a wrapper**, this command fails even though the spec may be valid elsewhere. Verify with official schemas and live endpoints.

### 24.4. Syntax PASS Does Not Mean Semantic PASS

JSON can parse cleanly while:

- p95 averages per-pod p95s;
- Error ratio lacks matching grouping;
- Variable `All` queries the entire tenant;
- Percent unit is wrong;
- Queries return unintended series;
- Panels reference nonexistent data source UIDs;
- Table joins on the wrong key.

These errors must be caught with data checks, not schema linters alone.

## 25. Live Verification in Grafana

### 25.1. Pick a Fixture with Known Data

Example checkout dashboard includes:

- RPS;
- 5xx error ratio;
- p95 duration;
- Dependency breakdown;
- A Table;
- A `service` variable;
- Data link to Loki;
- Trace link to Tempo if exemplars/trace IDs exist.

### 25.2. PromQL for RPS

~~~promql
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

### 25.3. Error Ratio

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="lab"}[5m])
)
~~~

Numerator/denominator must share the same grouping/scope and request definition. Metric names are illustrative; if matching telemetry is absent, mark the lab BLOCKED.

### 25.4. Classic Histogram p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="lab"
    }[5m])
  )
)
~~~

Never average per-pod p95 values. Native histograms or other plugin query models require separate compatibility checks.

### 25.5. LogQL/TraceQL Drill-Down

~~~logql
{service_name="checkout", env="lab"}
| json
| level="error"
~~~

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

These examples depend on source schemas and are not universal conditions.

### 25.6. Comparing Classic and V2

Same environment, same time range, same service:

- RPS / 5xx ratio / p95 must produce equivalent values within tolerance;
- Panel count/layout must match expected design;
- Variables and annotations work;
- Data links hit the right targets;
- Query Inspector shows no errors;
- Viewers have permissions;
- Refresh/freshness behaves accurately.

If live samples fluctuate, use a fixed absolute time range and a relatively stable dataset to minimize comparison noise.

## 26. Post-Conversion Regression Matrix

| Test | Objective | PASS Criterion |
|---|---|---|
| M-01 | Model recognition | Valid Classic/V2 shape |
| M-02 | API/transport | Target accepts chosen format |
| M-03 | Grafana compatibility | Live build supports required features |
| M-04 | Dashboard UID | Preserves logical identity |
| M-05 | Panel references | No lost panels or links |
| M-06 | Layout | Grid/rows/tabs match design |
| M-07 | Repeated content | Repeat logic intact |
| M-08 | Library elements | References to shared objects intact |
| M-09 | Query refIds | A/B/C and data flow unaltered |
| M-10 | Data source UID | Queries right backend/environment |
| M-11 | PromQL semantics | Rate, error ratio, quantile accurate |
| M-12 | Loki links | LogQL/labels/permissions accurate |
| M-13 | Tempo links | Trace ID/TraceQL/tenant accurate |
| M-14 | Variables | Single/multi/All accurate |
| M-15 | Transformations | Join/reduce/filter preserve meaning |
| M-16 | Field options | Units/thresholds/legends accurate |
| M-17 | Annotations | Deployment/alert markers appear |
| M-18 | Time settings | Refresh/range/timezone accurate |
| M-19 | User roles | Viewer/on-call can open |
| M-20 | Performance | Query duration/series count acceptable |
| M-21 | Idempotency | Redeploy creates no duplicates |
| M-22 | Rollback | Can revert to prior Classic/V2 version |
| M-23 | Version upgrade | Re-run after Grafana/plugin upgrades |
| M-24 | No data/errors | Not turned into fake zeros |
| M-25 | Security | No secrets, no wrong tenant |

Record PASS/FAIL/BLOCKED/NOT APPLICABLE with evidence. Never mark PASS merely because an import API returned HTTP success.

## 27. Case Study: Changing schemaVersion and Expecting V2

### 27.1. Scenario

A team has a Classic dashboard with `panels`, `targets`, `gridPos`. To "migrate to V2," they change `schemaVersion` from its current number to `2` and resubmit to the API.

### 27.2. Reasoning Flaw

`schemaVersion` in Classic manages legacy model schema migrations; it is **not a toggle between Classic and Dashboard Schema V2**.

Changing this number can cause JSON to be misread or unexpectedly migrated. It does not generate the `elements`, `layout`, and query structures needed for V2.

### 27.3. Correct Approach

1. Restore the Classic version from Git/export.
2. Record the Grafana version.
3. Check V2 availability and supported APIs.
4. Use a compatible converter/schema to build the V2 spec.
5. Verify elements/layout/variables.
6. Deploy in a lab.
7. Compare queries, panels, and data links.
8. Roll back if checks fail.

### 27.4. Lesson

Do not treat a version field as a feature-enable switch. Data model migration requires schema-aware conversion and end-to-end testing.

## 28. Case Study: V2 Dashboard Works in Lab but Fails in Production

### 28.1. Symptoms

A V2 dashboard with new layouts deploys cleanly in the Grafana lab and renders properly. When the pipeline promotes the artifact to production, import fails or layouts disappear.

### 28.2. Hypotheses

- Production Grafana version lacks model/feature support.
- Production pipeline uses Classic APIs or a file provider that rejects V2.
- Resource API version differs.
- Production IaC provider is older.
- Visualization plugin is missing.
- Layout kind is unsupported.
- Data source UIDs differ.
- RBAC/service account lacks permissions.
- Conversion path dropped elements.

### 28.3. Ordered Investigation

1. Compare Grafana versions/builds/editions.
2. Compare API endpoints and request shapes between lab and prod.
3. Check resource `apiVersion` and feature availability.
4. Compare generator/provider versions.
5. Inspect error responses and authorized server logs.
6. Run schema validation.
7. If import succeeded yet UI is broken, inspect the element/layout graph.
8. Check plugins and data source UIDs.
9. Run tests M-01 through M-25.
10. Never alter production UIDs or disable RBAC to dodge errors.

### 28.4. Conclusion

Two sensible options exist:

- Keep Classic artifacts for production until V2 is supported and accepted;
- Or upgrade/align versions and migrate to V2 under an approved plan.

Never assume production is compatible just because the lab supports V2.

## 29. Case Study: Conversion Drops Table Transformation

### 29.1. Symptoms

After converting a dashboard, the Table panel still renders, yet the `checkout` service error ratio column joins onto `payment` data.

### 29.2. Hypotheses

- Query `refId` mapping shifted;
- Join transformation lost `service`/`region` keys;
- Data frames were reordered;
- Field names changed;
- Variables no longer filter the same scope;
- Converter dropped a transformation step.

### 29.3. Comparison

Before/after conversion, run queries independently in Explore, then inspect data after every transformation. Specifically:

- Which labels do Query A and B return?
- Which keys does Join by field use?
- Do rows duplicate `service`/`region`?
- Is the time field reduced properly?
- Is missing data zero-filled?
- Do thresholds/formats reflect 0–1 ratio or percentage?

### 29.4. Resolution

Fix the conversion or dashboard spec, ensuring Join by fields uses the right identity keys. Never rely on a nice-looking Table screenshot to mark semantic parity.

## 30. Lab: Classifying and Test-Deploying Classic/V2

### 30.1. Prerequisites

- Lab Grafana with read and dashboard-create permissions in a lab folder.
- A Prometheus data source or suitable TestData data source.
- A valid Classic dashboard fixture exported from lab Grafana or an authorized source.
- If the environment has V2 capabilities/APIs, version-matched docs/schemas.
- Git or a lab source-of-truth repository.
- Never modify production or other users' dashboards.
- Never put secrets/API tokens into source.

### 30.2. Step A — Record Version Inventory

Fill in:

| Item | Value |
|---|---|
| Grafana server version | Full build |
| Edition/deployment | Self-managed/Cloud/other |
| Dashboard editor mode | Classic/V2 supported? |
| Classic API | Documented endpoint |
| V2 API/resource | Yes/No/Unauthorized |
| Provisioning mode | File/API/provider |
| Provider/SDK version | Actual version number |
| Data source UID | Prometheus/TestData UID |
| Plugin versions | Per panels |
| Tester role | Viewer/Editor/maintainer |

### 30.3. Step B — Classify Classic

Export a lab dashboard containing Time series, a `service` variable, Table, and link. Record:

- `uid`/`title`;
- `schemaVersion`;
- `version`;
- `panels[]`;
- `gridPos`;
- `targets`;
- `templating.list`;
- `time`/`refresh`;
- data source UIDs.

**PASS:** accurately identify the model without calling `schemaVersion` V2.

### 30.4. Step C — Establish Baseline

Select a fixed time range, service `checkout`, environment `lab`. Capture/record every panel's results. Check RPS, error ratio, labels, units, and No data.

### 30.5. Step D — Verify Actual V2 Availability

Check UI/API/resource discovery for your Grafana version. If V2 is missing or unauthorized, record BLOCKED/NOT APPLICABLE and continue theoretical comparison; do not invent endpoints or alter server flags.

### 30.6. Step E — Lab Conversion If Available

Use a version-supported conversion/export path or approved tool. Do not copy Classic `panels[]` straight into `spec.elements`. Record source commit, converter version, and output model.

### 30.7. Step F — Validate V2 Schema

Compare against actual schema/API:

- Does the root resource wrapper match context?
- Does `spec` have `title`/`elements`/`layout`?
- Does every layout reference point to a valid element?
- Are panel viz/query data complete?
- Variables/time settings?
- Dashboard UID mapping?
- Plugin-specific options?

Do not treat the JSON snippet in section 9 as ready to import.

### 30.8. Step G — Deploy via Supported API/Transport

Pick the right API or provider. If the server only accepts Classic, do not force V2. When importing onto an existing UID, confirm it is an update to the same logical dashboard; never enable unconditional overwrite.

### 30.9. Step H — Parity Smoke Test

Run applicable M-01 through M-25 checks. Compare especially:

- RPS/5xx ratio;
- Table join;
- Layout/row collapse;
- `service` variable;
- Metrics → Loki data link;
- Trace link if present;
- Viewer permissions;
- UID and panel links;
- No data/refresh.

### 30.10. Step I — Rollback

In the lab, practice rolling back to the saved Classic/source revision per procedure. Confirm no duplicate UIDs appear and links return to the right dashboard.

### 30.11. Step J — Lab Report

| Field | Result |
|---|---|
| Dashboard UID | Actual UID |
| Classic source revision | Git hash/revision |
| Grafana target | Version |
| V2 capability | PASS/BLOCKED |
| Conversion tool/version | Specify |
| API/provider | Exact path used |
| Panel/layout count | Before/after |
| Variables/links | PASS/FAIL |
| Query parity | PASS/FAIL |
| Viewer permissions | PASS/FAIL |
| Rollback | PASS/FAIL |
| Blockers | Note missing versions/features/permissions |
| Decision | Keep Classic / Migrate V2 / Postpone |

## 31. Troubleshooting When JSON Is Valid Yet the Dashboard Fails

| Symptom | What to Check | Resolution |
|---|---|---|
| API reports unknown field | Model mismatches endpoint | Classify Classic/V2, use right API |
| `schemaVersion=2` yet still has `panels[]` | Confused Classic version with V2 | Use real conversion |
| Older Grafana rejects V2 | Version/capability | Keep Classic or plan upgrade |
| Resource `apiVersion` rejected | Unsupported API group/version | Check API discovery on target |
| V2 layout empty | Broken `elements`/`layout` references | Schema validation |
| Panel plugin not found | Plugin ID/version | Install/use approved plugin |
| Classic imports yet shows No data | Data source UID/query labels | Explore and mapping |
| Variable dropdown empty | Variable query schema | Fix labels/refresh |
| Wrong Table results | Transform order/join keys | Compare data frames |
| Duplicate dashboard created | Unintended UID change | Pin UID, review import policy |
| Broken runbook link | UID/panel ID/variable name | Link regression test |
| File provisioning ignores V2 | Provider/version rejects model | Use supported path |
| UI edits revert | Provisioning source of truth | Edit files/Git |
| V2 export fails on legacy endpoint | Representation mismatch | Check wrapper/API |
| Alert link opens wrong panel | Panel identity mapping | Retest deep links |
| Tabs vanish after downgrade | Unsupported layout feature | Redesign/roll back |
| Resource update conflict | Concurrency/version | Read latest, review diff |
| Permission denied | Folder/data source/RBAC | Least privilege |
| Fails only in prod | Mixed versions/UID mapping | Compare target matrix |
| Slow queries after conversion | Query step/interval/series changed | Query Inspector/performance test |

## 32. Common Mistakes

| Mistake | Why It Is Wrong | Correct Practice |
|---|---|---|
| Thinking `schemaVersion=2` is V2 | It is the Classic structure version | Classify data model properly |
| Assuming Grafana 12 automatically accepts all V2 endpoints | Capabilities depend on release/config/tools | Verify real target |
| Copying Classic panels into V2 `spec` | Different data organization | Converter/schema-aware mapping |
| Using one API for two representations | Each endpoint has its own contract | Check payload shape |
| Treating provider `apiVersion: 1` as dashboard model | That is provisioning config | Keep both file types distinct |
| Not pinning generator/provider | Output shifts after updates | Pin versions and test |
| Checking only JSON parse | Semantics can still be wrong | Query/visual parity |
| Changing dashboard UID during migration | Breaks long-lived links | Keep UID for same logic |
| Giving colliding UID to independent clone | Collision/overwrite | Assign new UID |
| Ignoring panel IDs | Deep links break | Test panel links |
| Forgetting data source UIDs | Queries wrong env or No data | Per-environment mapping |
| Forgetting tabs/rows/repeat | Layout loses functionality | Layout parity test |
| Forgetting library references | Shared panels get detached | Check dependencies |
| Assuming plugin types compatible by default | Plugins have separate versions | Test visualization |
| Auto-overwriting on API conflicts | Loses other edits | Review ownership |
| Editing UI on provisioned dashboard | Changes get reverted | Follow source of truth |
| Skipping Viewer test | Hidden RBAC bugs | Role-based smoke tests |
| Having no rollback | Hard to recover failed migration | Backup, Git revision, canary |
| Equating schema migration with data migration | Metrics still depend on backend | Check data source/queries |
| Upgrading to V2 just because it's new | Unnecessary risk | Weigh benefits and compatibility |

## 33. Self-Assessment Exercises

### Exercise A — Identifying Model

A JSON has `schemaVersion`, `panels`, `gridPos`, and `templating.list`. Is this likely Classic or V2? Why is seeing `schemaVersion=39` insufficient to conclude Grafana has V2?

### Exercise B — API Wrapper

A payload has `dashboard` and `overwrite` at root. Why is this likely an API envelope rather than a raw Classic dashboard? What happens if sent directly to a different resource endpoint?

### Exercise C — Versions

Distinguish Grafana server version, Classic `schemaVersion`, dashboard `version`, resource `apiVersion`, and Prometheus plugin version.

### Exercise D — Panel Layout

A Classic panel has `gridPos`. In V2, what structural concept separates layout from elements? List tests required after conversion.

### Exercise E — Field Mapping

Map these 8 fields: `uid`, `title`, `panels`, `targets`, `datasource`, `gridPos`, `templating.list`, and `time`.

### Exercise F — Plugin Support

Lab Grafana has a panel plugin installed, while production does not. Does a valid JSON shape guarantee successful rendering? State how to decide between replacing the plugin or deferring deployment.

### Exercise G — UID

If the same `checkout-overview` moves from Classic to V2, should a new UID be created? When is creating a new UID appropriate?

### Exercise H — Panel Deep Links

A runbook links to panel 7; conversion alters panel identity. How do you detect broken links and preserve or migrate them?

### Exercise I — API Capability

A server has no documented V2 resource endpoint, only `/api/dashboards/db`. Should V2 JSON be sent to that endpoint? Why or why not?

### Exercise J — Multi-Environment

Lab accepts V2 while prod only has verified Classic. Propose a release plan with testing and rollback.

### Exercise K — Schema Valid, Semantics Wrong

A V2 dashboard has valid `elements`/`layout`, yet a Table joins `checkout` error rate onto the `payment` row. At what layer is this bug? Which tests catch it?

### Exercise L — Classic Provisioning

A provider YAML has `apiVersion: 1`. Is that "dashboard v1" and does it force panel JSON into V1? Explain.

### Exercise M — Computing p95

A migration keeps a query computing `avg(per-pod p95)`. Even though both models show the same number, can metric correctness be marked PASS? State the appropriate histogram formula.

### Exercise N — Downgrade

A V2 dashboard uses tabs and auto-layout unsupported by an older target. Give two technical options that avoid silent data loss.

### Exercise O — Change Management

A developer edits a dashboard via UI while Git/file provisioning is the source of truth. Why can the edits disappear? What is the right workflow?

### Exercise P — Readback and Rollback

List the evidence needed to roll back a migration: UID, source commit, Grafana version, before/after JSON, converter version, screenshots, and links.

## 34. Acceptance Checklist Before Switching Models

- [ ] Dashboard purpose and owner identified.
- [ ] Accurately classified Classic, V2 spec, or API resource wrapper.
- [ ] Classic `schemaVersion` not confused with Dashboard Schema V2.
- [ ] Dashboard `version` not confused with Grafana server version.
- [ ] Grafana build/edition and supported API versions recorded.
- [ ] Feature flags/capabilities checked if applicable.
- [ ] Plugin/data source/backend versions recorded.
- [ ] Tool/generator/provider confirmed to support output model.
- [ ] File provisioning confirmed to accept expected format.
- [ ] Exact API endpoint/payload contract verified.
- [ ] Classic dashboard/source revision backed up.
- [ ] UID preserved for the same logical dashboard.
- [ ] Panel identities/deep links verified.
- [ ] Data source UIDs mapped per environment.
- [ ] PromQL/LogQL/TraceQL query semantics preserved.
- [ ] Variables, options, All, and URL parameters cross-checked.
- [ ] Data links/correlations metrics→logs→traces checked.
- [ ] Time range, refresh, timezone checked.
- [ ] Annotations checked.
- [ ] Field configs, legends, units, thresholds checked.
- [ ] Transformations and join keys checked.
- [ ] Grid/rows/tabs/repeats verified for intended behavior.
- [ ] Library panel references checked.
- [ ] Query performance/cardinality checked.
- [ ] No data, zero, stale, and query errors distinguished.
- [ ] Viewer/data source RBAC and tenants tested.
- [ ] No tokens, secrets, or PII in JSON/links.
- [ ] Tested on the exact target Grafana version.
- [ ] Smoke tests and regressions M-01 through M-25 executed.
- [ ] Redeployed same revision without creating duplicates.
- [ ] Rollback tested or viable plan ready.
- [ ] Unconvertible features explicitly documented.
- [ ] Changes reviewed in Git/pipeline.
- [ ] Promote to production only with adequate parity evidence.

## 35. Key Takeaways

**Classic and Dashboard Schema V2 are two dashboard representation models, not two observability data tiers.** Classic describes `panels`, `targets`, and `gridPos` in a dashboard JSON; V2 separates `elements`, typed data/query structures, and `layout` per schema. A resource API may wrap a `spec` with `apiVersion`/`kind`/`metadata`, yet the wrapper is not the data model; provider YAML `apiVersion: 1` is yet another configuration layer.

When building dashboards-as-code, start with the **target Grafana version and API/provider capabilities** rather than assuming any JSON file will import everywhere. Keep UIDs stable for the same logical dashboard, verify plugin/data source mappings, use supported converters when changing models, and validate queries, variables, layout, links, permissions, No data behavior, and performance in a lab. **A migration is only complete when the new dashboard still answers operational questions with accurate data and has a safe rollback path.**
