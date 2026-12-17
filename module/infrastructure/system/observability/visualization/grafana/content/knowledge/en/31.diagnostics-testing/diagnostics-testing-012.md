# Reviewing Impact After Schema, Plugin, or Version Changes

> **Chapter:** Diagnostics and Testing  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, cross-signal correlation, permissions, and provisioning to analyze incidents. This lesson guides systematic impact assessment after updating Grafana, dashboard schemas, plugins, datasources, or backends.

## 1. Learning Objectives

After this lesson, learners can:

1. Classify changes into Grafana core, dashboard schema, API, plugin, datasource, backend, or deployment configuration.
2. Map dependency graphs and blast radius from a change to dashboards, panels, queries, variables, links, and users.
3. Capture pre-change baselines including versions, dashboard exports, plugin inventories, datasource settings, query results, and performance metrics.
4. Read release notes, migration notes, plugin compatibility metadata, and API contracts for exact source and target versions.
5. Distinguish presentation-schema changes from query semantics or telemetry data changes.
6. Detect breaking changes in panel options, datasource query models, transformations, field types, variables, and provisioning.
7. Build compatibility matrices across Grafana, plugins, Prometheus/Loki/Tempo, IaC providers, and API versions.
8. Scope testing proportionally to blast radius and dashboard criticality.
9. Test import/provisioning, query execution, data correctness, rendering, permissions, performance, and security.
10. Compare pre/post outcomes using invariants, golden datasets, snapshots, and tolerance bounds.
11. Execute canary rollouts, post-deploy monitoring, and controlled rollbacks.
12. Complete a lab reviewing a schema/plugin/version change and issue a PASS/FAIL/BLOCKED report.

**Core question:** "After the change, does the dashboard still load cleanly, query accurate data, display the right meaning, protect authorized boundaries, and meet latency budgets?"

## 2. Why Can One Small Change Cause Widespread Impact?

Grafana dashboards depend on many layers:

- Grafana server and frontend;
- Dashboard JSON / data model;
- HTTP APIs and resource APIs;
- Datasource plugins;
- Visualization / panel plugins;
- Transformations and expressions;
- Prometheus, Loki, Tempo, or other backends;
- Variables, links, annotations, and alert rules;
- Provisioning / IaC pipelines;
- Folder permissions, RBAC, and tenant isolation.

A change in one layer ripples across others. Upgrading a datasource plugin can change its query editor model; existing queries still save, yet legacy options get interpreted differently. Upgrading Grafana can migrate dashboard schemas; panels still appear, yet field overrides or transformations shift. Upgrading backends can keep APIs intact while changing labels, query semantics, or output formats.

### 2.1. Defects That Often Stay Hidden Initially

- Dashboard imports cleanly, yet one panel shows No data.
- Panel displays numbers, yet units or aggregations changed meaning.
- Query variable returns fewer options, causing repeated panels to vanish.
- Data links open the wrong service or time range.
- Plugins fail to load or disable due to compatibility or signature checks.
- Provisioning updates dashboards yet wipes out UI edits.
- Viewers see dashboards yet get denied at datasource queries.
- Query latency climbs and timeouts trigger only under concurrent viewing.
- CSV exports change due to altered frames, transforms, or export paths.

### 2.2. "Zero Import Errors" Is Not Acceptance

A clean import proves only that one ingestion step accepted the payload. It does not prove queries run, data is accurate, visualizations keep semantics, or users hold permissions.

## 3. Classifying Changes Before Testing

| Change Category | Examples | Layers at Risk |
|---|---|---|
| Grafana core version | Major/minor/patch upgrade | UI, dashboard migrations, APIs, auth, query engine |
| Dashboard schema | Classic schema migration, Schema V2 / resource representations | Import/export, panel identity, layout, fields |
| Datasource plugin | Prometheus/Loki/Tempo plugin upgrade | Query model, editor, interpolation, response frames |
| Visualization plugin | Time series, table, or custom panel upgrade | Options, rendering, field config, panel migrations |
| Backend version | Prometheus, Loki, Tempo upgrade | Query language, APIs, labels, result types, performance |
| API / SDK | Endpoint / resource `apiVersion` / provider upgrade | Create/update/delete, payloads, concurrency |
| Provisioning / IaC | Terraform/provider, file provider, Jsonnet library | Source of truth, UID/folder mapping, idempotency |
| Configuration | Feature flags, auth, proxy, TLS, caching | Availability, permissions, request routing |
| Data contract | Labels, attributes, metric names, log schemas | Query correctness, variables, links, alerts |
| Browser / runtime | Browser version, CSP, fonts | Frontend rendering, downloads, authentication |

### 3.1. Identify the Exact Change

Record explicitly:

- Which component changed;
- Prior version;
- Target version;
- Motivation for change;
- Owner;
- Timestamp;
- Target environment;
- Deployment method;
- Rollback feasibility;
- Relevant release notes and docs.

Never write vague descriptions like "update Grafana." Specify exact versions/builds and all affected plugins and datasources.

### 3.2. One Release May Bundle Multiple Changes

Upgrading Grafana, the Prometheus plugin, Loki, and the provisioning provider simultaneously makes isolating regressions hard. Separate changes into batches where feasible; if bundled together, build an interaction test matrix covering each pair.

## 4. Change Record and Baseline

Minimum change record fields:

| Field | Contents |
|---|---|
| Change ID | Identifier |
| Component | Grafana / plugin / schema / backend / API |
| From → To | Exact versions |
| Environment | Lab / staging / production |
| Owner | Responsible person |
| Scope | Impacted dashboards, folders, and datasources |
| Motivation | Reason for change |
| Dependencies | Components requiring compatibility |
| Risk | Expected impact |
| Test plan | Checks and pass thresholds |
| Rollback | Reversion plan |
| Evidence | Artifacts and outcomes |

### 4.1. Baseline to Capture Beforehand

- Grafana server version, build, and edition;
- Plugin IDs and versions;
- Datasource UIDs, types, and plugin versions;
- Backend versions;
- Dashboard UIDs and revisions;
- Folders and organizations;
- Dashboard models/exports;
- Variables and selected values;
- Panels, targets, and transformations;
- Data links and annotations;
- Related alert rules;
- Permissions and roles;
- Provisioning / IaC source revisions;
- Query Inspector requests/responses;
- Screenshots or expected visual states;
- Query latencies, error rates, and series/point/byte counts;
- CSV samples if export workflows matter.

### 4.2. Never Capture Screenshots Alone

Screenshots cannot restore queries, UIDs, plugin options, variables, or permissions. Archive authorized dashboard sources, configs, and version metadata.

### 4.3. Baselines Require Anchored Timestamps

Live metrics and logs evolve continuously. When comparing before and after, lock an identical absolute time range or use a stable fixture; otherwise differences may simply reflect shifting data.

## 5. Mapping Dependency Graphs and Blast Radius

~~~mermaid
flowchart TD
    A["Grafana server version"] --> B["Dashboard model / API"]
    A --> C["Plugin runtime"]
    C --> D["Datasource query model"]
    C --> E["Visualization options"]
    D --> F["Prometheus / Loki / Tempo backend"]
    B --> G["Provisioning / IaC"]
    B --> H["Panels / variables / links"]
    E --> H
    F --> I["Returned data frames"]
    I --> J["Transformations / field config"]
    J --> K["Rendered panel / CSV export"]
    H --> L["Viewer / Editor / On-call workflows"]
    K --> L
~~~

### 5.1. From Component to Dashboard

A plugin used across 30 dashboards carries a far larger blast radius than one used in a single lab dashboard. A shared datasource affects multiple teams and tenants.

### 5.2. Tiering by Criticality

| Tier | Examples | Test Expectations |
|---|---|---|
| Tier 0 | On-call overview, SLO/incident dashboards | Full regression, canary, tested rollback |
| Tier 1 | Service dashboards, team operational panels | Functional, data, permissions, and performance checks |
| Tier 2 | Capacity/reporting, engineering analytics | Representative regression |
| Tier 3 | Sandbox / experimental | Smoke tests and owner review |

Organizations define their own tiers. Never skip testing on a dashboard simply because it is named "overview" if responders rely on it during production incidents.

### 5.3. Identify Direct and Indirect Dependencies

For instance, a dashboard might have no direct Loki panels yet link to Loki Explore via data links. Upgrading the Loki plugin can still break that workflow. Shared library panels also expand blast radius beyond dashboards directly modified.

## 6. Compatibility Matrix

A single version number never captures full compatibility.

| Component | Current | Target | Required Evidence |
|---|---|---|---|
| Grafana server | Live build | Target build | Release notes, upgrade guide |
| Dashboard schema | Current model/export | Supported model | Schema/API docs, round-trip checks |
| Prometheus datasource plugin | Current version | Target version | Plugin compatibility/release notes |
| Loki datasource plugin | Current version | Target version | Query model and response tests |
| Tempo datasource plugin | Current version | Target version | Trace search/link tests |
| Custom panel plugins | IDs/versions | Target versions | Manifests, migration notes |
| Prometheus backend | Version | Version | PromQL/API/query behavior |
| Loki backend | Version | Version | LogQL/API/limits |
| Tempo backend | Version | Version | TraceQL/API/indexing |
| Provisioning provider | Version | Version | Supported dashboard formats |
| Terraform / SDK | Version | Version | Resource/API support |
| Browser | Supported versions | Target policy | UI/download smoke tests |
| Auth / proxy | Config revision | Target config | RBAC/TLS/SSO tests |

### 6.1. Clearly Mark PASS, FAIL, BLOCKED

- PASS: verified on the target version with evidence.
- FAIL: tested and regressed.
- BLOCKED: missing environment, permissions, or docs to verify.
- NOT APPLICABLE: component unused within defined scope.

Never mark PASS solely because vendor release notes claim "compatible" without testing your actual workflows.

### 6.2. Never Guess Minimum Versions from One Example

Dashboard Schema V2, resource APIs, plugin features, and provisioning support roll out across varying releases and feature flags. Check exact documentation and schemas for your target server rather than generalizing one version number everywhere.

## 7. Schema Changes: Reviewing Structure and Semantics

### 7.1. Recognize the Current Model

A classic dashboard typically looks like:

~~~json
{
  "uid": "checkout-overview",
  "title": "Checkout Overview",
  "schemaVersion": 39,
  "version": 12,
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "gridPos": {"x": 0, "y": 0, "w": 12, "h": 8},
      "targets": [{"refId": "A", "expr": "up"}]
    }
  ]
}
~~~

This is simplified illustrative JSON. Actual fields and versions depend on your Grafana release and plugins.

### 7.2. Never Confuse Version Numbers

- Grafana server version: product release version.
- Classic `schemaVersion`: Classic JSON schema version.
- Dashboard `version`: content revision counter.
- Resource `apiVersion`: API representation version.
- Plugin version: independent plugin release version.

Incrementing `schemaVersion` does not automatically migrate Classic dashboards into Dashboard Schema V2.

### 7.3. Resource-Style Objects

Resource APIs may wrap specs inside `apiVersion`/`kind`/`metadata`/`spec` when supported by the server. Never send resource-style objects to legacy dashboard endpoints merely because both are JSON. Verify exact endpoints, schemas, and payloads for each version.

### 7.4. What to Diff

- Dashboard UID, title, tags, and folder mapping;
- Panel IDs and element identities;
- Panel types;
- `gridPos`, layouts, rows, and tabs;
- Query targets, data groups, and refIds;
- Datasource UIDs;
- Variables;
- Annotations;
- Dashboard links and data links;
- Field configurations and overrides;
- Transformations;
- Library panel references;
- Time settings;
- Plugin-specific options.

### 7.5. Structural Diffs Alone Are Not Enough

Two JSONs can show large structural diffs after migration while keeping identical semantics. Conversely, a tiny diff in one unit or query model field can completely change data meaning. Review both structure and runtime behavior.

## 8. Dashboard Migrations and Import/Export

### 8.1. Identify the Source of Truth

Dashboards may be managed via:

- UI;
- File provisioning;
- Classic Dashboard HTTP API;
- Resource APIs;
- Terraform / IaC;
- Jsonnet / SDKs.

Confirm the actual production deployment path. Never test migrations via a different endpoint and assume production will behave identically.

### 8.2. Verify UIDs and Folders

- Same logical dashboard must preserve its UID;
- Independent clones need new UIDs;
- Target folder UIDs must exist;
- Organization/namespace mappings must be explicit;
- Never enable unconditional overwrite without verifying ownership.

### 8.3. Round-Trip Verification

1. Export from the source version.
2. Import into the target lab.
3. Re-export from the target.
4. Diff structural fields.
5. Compare queries, options, and layouts.
6. Open the dashboard and run smoke tests.
7. Document fields migrated or normalized automatically.

### 8.4. Provisioning Behavior

Verify whether providers read new formats, file paths, update intervals, deletion policies, UI-edit rules, and sync semantics. Never assume older file providers accept Schema V2 resources.

### 8.5. Idempotency

Deploying the same source revision twice must yield deterministic state without spawning duplicate dashboards or incrementing revisions needlessly. Test delete and rename semantics in the lab.

## 9. Plugin Changes: Inspecting Manifests and Compatibility

### 9.1. Identify Plugin IDs

Plugin IDs form the contract inside dashboard and datasource configurations. Never rely solely on display names. Record:

- Plugin ID;
- Version;
- Type: datasource, panel, or app;
- Signature / trust status;
- Dependencies;
- Grafana compatibility metadata;
- Provisioning / installation source;
- Plugin configuration.

### 9.2. Where Breaking Changes Hide

- Query editor fields;
- Query model JSON;
- Default option values;
- RefId handling;
- Datasource UID/type handling;
- Response data frame schemas;
- Field types;
- Visualization options;
- Panel migrations;
- Authentication/proxy behavior;
- Plugin API usage;
- Plugin signature and runtime restrictions.

### 9.3. Plugin Manifests

Plugins declare dependencies and Grafana version requirements in metadata/manifests. Consult official manifests and release notes for the target version. Never infer compatibility merely because a plugin installs without errors.

### 9.4. Signatures and Deployment Policies

Unsigned or untrusted plugins may be blocked from loading by Grafana security policies. Never disable security controls just to make tests pass; verify publisher sources and signatures.

### 9.5. Custom Plugins

For internal plugins, track build artifacts, source commits, build pipelines, API usage, tests, and owners. Upgrading Grafana core can break custom internal plugins even when third-party plugins keep working.

## 10. Datasource Plugins and Query Models

### 10.1. Query Models Are Contracts

Dashboard panels serialize plugin-specific query models. Plugin upgrades can rename fields, introduce defaults, or alter serialization.

### 10.2. Prometheus

Check:

- PromQL expressions;
- Instant vs. range mode;
- Query types;
- Legend formats;
- Min step and intervals;
- Exemplars;
- Exemplar/trace links;
- Histogram handling;
- Datasource UIDs;
- Query Inspector payloads.

### 10.3. Loki

Check:

- LogQL expressions;
- Query types;
- Direction and limits;
- Derived fields;
- Labels and parsed fields;
- Live tailing if used;
- Data links to Trace IDs;
- Response frame schemas.

### 10.4. Tempo

Check:

- TraceQL / search queries;
- Service and operation selectors;
- Span filters;
- Trace ID links;
- Search result fields;
- Derived fields and correlations;
- Backend API support;
- Tenants and time ranges.

### 10.5. Query Editor UI Is Not the Sole Query Contract

Legacy queries may continue running even if the editor UI looks different. Conversely, newly edited queries may serialize cleanly yet use syntax unsupported by an older backend version. Test editor, saved model, request payload, and backend results together.

## 11. Backend Versions and Data Contracts

Backend upgrades can alter query semantics, APIs, defaults, limits, or data schemas.

### 11.1. Prometheus

Review:

- Metric names;
- Label names and values;
- Counter resets;
- Classic vs. native histograms;
- Recording rules;
- Query limits and timeouts;
- Remote read/write;
- Exemplars;
- PromQL functions and feature flags.

### 11.2. Loki

Review:

- Stream labels;
- Log parsing schemas;
- Structured metadata;
- LogQL behavior;
- Query limits;
- Retention;
- Tenant labels;
- Index/chunk formats;
- Derived fields.

### 11.3. Tempo

Review:

- Resource attributes;
- Service naming;
- TraceQL attributes;
- Search/index support;
- Sampling;
- Retention;
- Trace ID formats;
- Tenant scopes;
- Exemplars and correlation.

### 11.4. Labels and Attributes Are Contracts

Renaming a label from `service` to `service_name` can simultaneously break dashboard variables, filters, legends, links, and alert expressions. Coordinate with producers, collectors, and backends before editing dashboards.

### 11.5. Schema Evolution Needs Compatibility Windows

Telemetry schema changes often require transitional dual-writes, dual-labels, or backward-compatible queries. Plan migration windows around real pipelines; never drop legacy labels before dashboards and consumers migrate.

## 12. Variables, Interpolation, and Repeated Content

### 12.1. Query Variables

Check query options, refresh modes, sorting, regex filters, multi-value, Include All, and current values. Plugin upgrades can alter metadata discovery behavior.

### 12.2. Variable Interpolation

Formatters such as regex, csv, raw, or custom may generate different query fragments. After plugin changes, inspect final interpolated queries in Query Inspector rather than trusting editor text.

### 12.3. Chained Variables

For `environment → cluster → namespace → service`: verify cascading refreshes, empty options, stale selections, and query counts.

### 12.4. Repeated Panels and Rows

If variable option counts drop or names shift, spawned panel counts change—impacting layouts, query load, and drilldowns.

### 12.5. All and Regexes

Test `All` against representative data volumes. Ensure regexes never cross tenant or environment boundaries. Variables are never security boundaries.

## 13. Transformations and Data Frame Compatibility

### 13.1. Data Frame Schemas Can Change

Plugin or backend upgrades can change:

- Field names;
- Field types;
- Label metadata;
- Time fields;
- RefIds;
- Frame counts;
- Null handling;
- Wide vs. long representation.

### 13.2. Transformations Depend on Field Names

Join by field, Group by, Filter, Organize fields, and Add field from calculation can stop matching after schema changes.

### 13.3. Inspect Transformation Chains

Record step order and intermediate inputs/outputs. Filtering before joining behaves differently from filtering after joining. Compare row counts, unique keys, nulls, and aggregations.

### 13.4. Field Config and Overrides

Inspect units, decimals, thresholds, mappings, display names, and override matchers. Panels can look drastically different despite returning identical query data.

### 13.5. Multi-Frame Panels

Check frame counts, refIds, and query mappings. Upgraded plugins may return altered frame groupings, shifting Table, Join, or Reduce outcomes.

## 14. Visualizations and Panel Migrations

### 14.1. Panel Types

A panel plugin may be deprecated, change its ID, or be superseded by a built-in visualization. Never merely swap the `type` string; migrate options and data models properly.

### 14.2. Field Options

- Units;
- Decimals;
- Min/max;
- Thresholds;
- Value mappings;
- Color schemes;
- Display names;
- Legends;
- Tooltips;
- Axis settings.

### 14.3. Layout

Check `gridPos`, rows, collapsed states, tabs, auto layout, and repeated elements per target capabilities. Dashboards can load cleanly while shifted layouts hide critical panels from on-call eyes.

### 14.4. Responsive Behavior

Test desktop, laptop, and narrow viewports. Frontend upgrades can clip table columns or cause legends to cover charts.

### 14.5. Accessibility

Verify color is not the sole indicator, contrast remains legible, text labels are clear, and keyboard navigation works where required by organizational standards.

## 15. Links, Annotations, and Alerting

### 15.1. Dashboard Links

Verify target UIDs, folders, variables, time ranges, and URL parameters.

### 15.2. Data Links

Verify field/label placeholders, URL encoding, and destinations. Plugin upgrades altering field names can break links to Loki and Tempo.

### 15.3. Derived Fields

Loki derived fields extract Trace IDs from log bodies to link to Tempo. Verify regex extraction, Trace ID formats, datasource UIDs, and permissions.

### 15.4. Annotations

Verify deployment markers, alert annotations, query scopes, and timezones. Missing annotations deprive responders of critical release/incident correlations.

### 15.5. Alert Rules

Panel queries and alert rule queries may share datasources yet follow separate lifecycles. Whenever schema, backend, or plugin changes affect expressions, test alert evaluation independently: rule states, labels, annotations, notification routing, and silences.

Never treat green dashboard panels as proof that alert rules still evaluate accurately.

## 16. APIs, Provisioning, and IaC

### 16.1. API Contracts

Inspect endpoints, `apiVersion`, request bodies, responses, status codes, pagination, concurrency/version fields, and RBAC.

### 16.2. Classic API vs. Resource APIs

Legacy dashboard endpoints define their own payload envelopes. Resource-style APIs use `apiVersion`/`kind`/`metadata`/`spec`. Never mix representations across endpoints.

### 16.3. File Provisioning

Check provider schemas, directory paths, org/folder mappings, update intervals, deletion rules, `allowUiUpdates`, and supported dashboard formats.

### 16.4. Terraform / IaC

Check provider versions, resource schemas, import behavior, diff semantics, UID handling, and API compatibility. Provider upgrades can trigger noisy mass diffs due to serialization/normalization changes.

### 16.5. Jsonnet / SDKs

Pin compiler and library versions and validate output. Never assume generated JSON stays identical across dependency bumps.

### 16.6. Idempotency and Drift

Post-deployment, export live dashboards and compare against source artifacts. Separate harmless server normalization from unintended configuration drift.

## 17. RBAC, Authentication, and Security Regressions

Version and plugin updates can alter authentication, datasource proxies, service accounts, permissions, and CORS/CSP policies.

Verify:

- Viewer, Editor, Admin;
- Folder permissions;
- Datasource permissions;
- Service account scopes;
- Organization and tenant boundaries;
- SSO/session behavior;
- Proxy/TLS certificates;
- Secrets management;
- Plugin signatures;
- External links;
- CSV/export permissions;
- Audit logging.

### 17.1. Never Test Solely as Admin

Admins hold access Viewers and on-call responders lack. Run verification under real target roles.

### 17.2. Variables Never Replace Authorization

Hiding service dropdown options or adding dashboard filters does not prevent users from querying other datasources directly unless backend permissions enforce isolation.

### 17.3. Exports and Logs

Confirm raw exports never leak hidden sensitive fields, PII, or secrets. Redact request headers in saved evidence.

### 17.4. Security Regressions Are Stop-Ship Failures

If Tenant A users can see Tenant B data after an upgrade, halt rollout immediately and roll back or mitigate per incident protocols; never wait for visual QA to finish.

## 18. Performance Regressions

### 18.1. Metrics to Compare

- Dashboard ready time;
- Query duration p50 / p95 / p99;
- Query error and timeout rates;
- Returned series, points, and row counts;
- Bytes scanned and returned;
- Backend CPU and memory;
- Active and concurrent queries;
- Grafana queue/worker pressure;
- Browser memory and render times;
- Auto-refresh workload.

### 18.2. Control Comparison Conditions

Hold constant:

- Absolute time range;
- Variables;
- User role;
- Browser and viewport;
- Cold vs. warm cache;
- Datasource/backend background load;
- Concurrent session counts.

Document any differing conditions rather than drawing direct conclusions.

### 18.3. Tail Latency

One fast query does not prove an upgrade is performant. Run repeated samples measuring p50 and p95; on-call dashboards often require tracking p99 and timeout rates.

### 18.4. Cost Is Not Measured by Query Count Alone

A plugin upgrade might batch requests cleanly yet return bloated data frames. Counting requests is insufficient; measure both backend load and frontend rendering.

## 19. Layered Test Strategy

~~~mermaid
flowchart TD
    A["Static checks"] --> B["Compatibility and API tests"]
    B --> C["Functional dashboard tests"]
    C --> D["Data correctness tests"]
    D --> E["Visual / interaction tests"]
    E --> F["Performance / load tests"]
    F --> G["Security / RBAC tests"]
    G --> H["Canary and post-deploy monitoring"]
~~~

### 19.1. Static Checks

- JSON/YAML parsing;
- Schema validation;
- Plugin IDs;
- Datasource UIDs;
- Duplicate panel IDs / element keys;
- Broken references;
- Secret scanning;
- Invalid URLs.

### 19.2. Contract Tests

- API endpoints accept format;
- Plugins load cleanly;
- Query models serialize cleanly;
- Datasources respond;
- Resource permissions hold.

### 19.3. Functional Tests

- Dashboards open;
- Panels render;
- Variables populate;
- Links navigate cleanly;
- Annotations render;
- Exports succeed.

### 19.4. Data Tests

- Query values;
- Labels;
- Units;
- Aggregations;
- Null handling;
- Time ranges;
- Freshness.

### 19.5. Visual Tests

- Panel layouts;
- Legends and thresholds;
- Tables;
- Empty/error states;
- Responsive viewports.

### 19.6. Performance and Security Tests

- Load and concurrency;
- Latency budgets;
- RBAC;
- Tenant isolation;
- Export privacy;
- Authentication and TLS.

### 19.7. Canary

Roll out to a bounded set of owned dashboards and users, monitoring carefully before broad rollout.

## 20. Static Validation and Diff Review

### 20.1. Parse Before Deploying

JSON parsing verifies syntax only. Run schema validation matching your target Grafana, dashboard, and plugin versions where available.

### 20.2. Validate UIDs and References

Check:

- Dashboard UIDs;
- Folder UIDs;
- Datasource UIDs;
- Panel IDs and element references;
- Library panel references;
- Dashboard/data link UIDs;
- Variable names;
- Plugin IDs.

### 20.3. Secret Scanning

Keep API tokens, passwords, authorization headers, and private credentials out of dashboard JSON, URLs, and query snippets.

### 20.4. Structural Diff vs. Semantic Diff

Structural diffs reveal which fields changed. Semantic diffs must clarify:

- Did query scope change?
- Did units change?
- Did thresholds change?
- Did aggregations change?
- Did field names change?
- Did permissions widen?

### 20.5. Allowlist Expected Migration Noise

Grafana may normalize or populate default fields upon save/export. Allowlist reviewed, understood migrations; never wave through entire diffs assuming everything is harmless noise.

## 21. Functional Regression Checklist

| ID | Test | PASS When |
|---|---|---|
| F-01 | Dashboard load | Zero model/import errors |
| F-02 | Folder / UID | Opens exact dashboard |
| F-03 | Panel inventory | No critical panels dropped |
| F-04 | Datasources | UIDs and types match |
| F-05 | PromQL | Queries run with expected outputs |
| F-06 | LogQL | Logs return accurate scope |
| F-07 | TraceQL | Search and details accurate |
| F-08 | Variables | Options and defaults accurate |
| F-09 | Chained variables | Cascade refreshes properly |
| F-10 | Multi-value / All | Query interpolation accurate |
| F-11 | Repeats | Instance counts accurate |
| F-12 | Transformations | Rows, fields, and joins accurate |
| F-13 | Units / decimals | Scale unchanged |
| F-14 | Thresholds / mappings | Visual states accurate |
| F-15 | Layout | Rows, tabs, and grids intact |
| F-16 | Library panels | References resolve cleanly |
| F-17 | Dashboard links | UIDs, variables, and times intact |
| F-18 | Data links | Loki/Tempo context accurate |
| F-19 | Annotations | Deployment/alert markers appear |
| F-20 | CSV export | Schemas and values accurate |
| F-21 | Refresh | Updates cleanly |
| F-22 | No data / error | States clearly separated |
| F-23 | Viewer | Accesses permitted scope |
| F-24 | Editor | Edits per policy |
| F-25 | Provisioning | Redeploys idempotently |

## 22. Data Correctness Regression

### 22.1. Golden Time Window

Lock an absolute time range holding a known event. Save expected values and tolerances prior to upgrading.

### 22.2. Invariants

- Request counts non-negative;
- Error ratios within expected domain;
- Numerator and denominator share scope;
- Histogram percentiles use valid buckets;
- Unique service/region counts do not drop unexpectedly;
- Timestamps align in timezone and range;
- No data never turns into zero;
- Freshness meets SLOs.

### 22.3. Example PromQL

~~~promql
sum by (service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="staging",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

Substitute metric names and labels matching your real environment schema.

### 22.4. Tolerance

Never compare floating-point values via string equality. Set absolute/relative tolerances appropriate to each metric and business need. For fluctuating live counters/rates, use synthetic fixtures or locked historical windows.

### 22.5. Data Contract Changes

When backend schemas deliberately rename labels, update expected test results under formal review. Never edit golden tests merely to silence an unexplained regression.

## 23. Visual and Interaction Regression

Verify under identical viewports and user roles:

- Panel counts and ordering;
- Titles and descriptions;
- Units and decimals;
- Legend labels;
- Threshold colors and mappings;
- Table column ordering and widths;
- Time picker;
- Variable controls;
- Repeated rows and panels;
- Empty, loading, and error states;
- Links;
- Tooltips;
- Mobile/responsive views where supported.

### 23.1. Screenshot Comparison

Screenshots catch layout shifts yet never prove data accuracy. Themes, colors, or fonts may shift harmlessly while semantics stay intact; pair visual diffs with data assertions.

### 23.2. Interaction Path

Walk through a realistic user journey:

1. Open overview dashboard;
2. Filter environment and service;
3. Spot an anomalous panel;
4. Click link into Loki;
5. Locate matching trace in Tempo;
6. Return to dashboard preserving time range.

A dashboard whose panels load individually yet breaks cross-signal link chains is still a workflow regression.

## 24. Performance Regression Checklist

| ID | Metric | Comparison |
|---|---|---|
| P-01 | Dashboard ready p50 / p95 | Before / after |
| P-02 | Query duration p50 / p95 | Per datasource |
| P-03 | Query errors / timeouts | Rate |
| P-04 | Series count | Per panel |
| P-05 | Data points / rows | Per panel |
| P-06 | Response bytes | Per query |
| P-07 | Backend CPU / memory | Same workload |
| P-08 | Active queries | Peak concurrency |
| P-09 | Grafana queue | If exposed |
| P-10 | Browser memory | Same viewport |
| P-11 | Transformation duration | Large tables |
| P-12 | Refresh workload | Same interval |
| P-13 | Cache hit / miss | Same scenario |
| P-14 | Report / export duration | If used |
| P-15 | Incident peak | Multi-viewer test |

Teams must define their own thresholds. Never adopt illustrative numbers from tutorials as production SLAs.

## 25. Security and Permission Regression Checklist

- [ ] Viewers see only permitted folders and dashboards.
- [ ] Datasource permissions remain intact.
- [ ] Tenant/org boundaries did not widen.
- [ ] Service account scopes remain least-privilege.
- [ ] SSO and session flows operate cleanly.
- [ ] TLS and proxy trust intact.
- [ ] Plugin signatures and trust valid.
- [ ] External links carry zero secrets.
- [ ] Raw CSVs expose no hidden sensitive fields.
- [ ] Variables never replace authorization.
- [ ] Query Inspector evidence redacted.
- [ ] Audit logs record critical events.
- [ ] Export/download permissions follow policy.

A critical permission regression must block rollout.

## 26. Canary, Rollout, and Rollback

~~~mermaid
flowchart TD
    A["Backup + baseline"] --> B["Upgrade lab"]
    B --> C["Run full regression"]
    C --> D{"All critical checks pass?"}
    D -->|No| E["Fix or rollback lab"]
    D -->|Yes| F["Staging canary"]
    F --> G["Monitor errors / latency / access"]
    G --> H{"Stable window passed?"}
    H -->|No| I["Stop rollout and rollback"]
    H -->|Yes| J["Gradual production rollout"]
    J --> K["Post-deploy verification"]
~~~

### 26.1. Pre-Canary Checklist

- Config backups and snapshots;
- Source code revision;
- Database backup per upgrade procedure;
- Plugin package versions;
- Dashboard exports;
- Rollback artifacts;
- Assigned owners and on-call contacts;
- Defined maintenance window;
- Clear success/failure thresholds.

### 26.2. Canary Scope

Select representative dashboards spanning critical plugins, datasources, and workflows. Never canary solely on the simplest dashboard.

### 26.3. What to Monitor

- Plugin loading errors;
- Dashboard import/provisioning failures;
- Query errors and timeouts;
- Latency;
- Data freshness;
- RBAC and tenant access;
- Alert evaluation;
- User feedback/reports;
- CSV/export workflows if critical.

### 26.4. Rollback Is More Than Downgrading a Binary

Database migrations, plugin state, dashboard schema upgrades, and API states may not be backward-compatible. Follow exact upgrade/rollback procedures for your running Grafana and backend versions. When direct downgrade is unsupported, prepare verified backup/restore or forward-fix plans.

### 26.5. Never Roll Back Blindly

If a backend schema migrated past compatibility with an older client, rolling back Grafana alone can worsen failures. Map component rollback order and compatibility windows before releasing.

## 27. Post-Deploy Verification

Post-rollout steps:

1. Verify Grafana health and plugin load states;
2. Verify dashboard UIDs and folders;
3. Open Tier 0 dashboards as a Viewer;
4. Execute representative PromQL/LogQL/TraceQL queries;
5. Switch variables and time ranges;
6. Check transformations and field formatting;
7. Open data links and annotations;
8. Check alert rules independently;
9. Measure query latencies and error rates;
10. Test CSV exports if workflows depend on them;
11. Confirm provisioning neither reverts changes nor creates duplicates;
12. Archive evidence and formally close the change.

### 27.1. Observe Across a Meaningful Window

Do not close a change immediately after one dashboard load. Observe across multiple refresh cycles and variable/time-range changes. For scheduled reports or alerts, observe across relevant schedule ticks.

### 27.2. User Feedback

Collect feedback from active on-call responders on real workflows, especially when layouts or labels changed.

## 28. Case Study: Plugin Upgrade Keeps Data Flowing Yet Breaks Units

### 28.1. Symptom

After upgrading a visualization plugin, a latency panel still plots a time series, yet all values jumped ~1,000×. Zero query errors appear.

### 28.2. Hypotheses

- Plugin changed default field unit handling;
- Datasource altered field metadata;
- Field override stopped matching the field name;
- Raw query began returning seconds while the panel formats as milliseconds;
- A transformation generated a new un-united field.

### 28.3. Investigation

1. Compare Query Inspector responses before and after.
2. Compare raw numeric values.
3. Compare field names, types, and units.
4. Inspect panel options and overrides.
5. Read plugin migration notes.
6. Cross-check over a locked known time window.
7. Check CSV exports and downstream consumers.

### 28.4. Remediation

Update units/overrides under review, confirm raw query semantics, and add regression checks. Never scale queries artificially just to make panels look like before if backend data contracts shifted.

## 29. Case Study: Grafana Upgrade Causes Provisioning to Duplicate Dashboards

### 29.1. Symptom

After upgrading a provider/IaC tool, each deployment creates a new dashboard sharing the same title yet carrying a fresh UID.

### 29.2. Possible Causes

- UID omitted from generated model;
- Import path omits stable UIDs;
- API envelope or resource identity changed;
- Provider changed import/state behavior;
- Folder/organization mapping shifted;
- One pipeline uses resource APIs while another uses legacy APIs.

### 29.3. Investigation

- Diff source artifacts;
- Compare UIDs before and after;
- Compare provider and API versions;
- Inspect state/import mappings;
- Verify dashboard ownership;
- Check for competing sources of truth.

### 29.4. Remediation

Pin explicit UIDs, standardize one deployment pipeline per dashboard, import state per provider contract, and test idempotency twice in a lab. Never delete duplicate production dashboards without verifying ownership first.

## 30. Case Study: Datasource Upgrade Empties Variables

### 30.1. Symptom

The dashboard opens, yet the `service` variable dropdown has zero options following a datasource plugin upgrade. Repeated panels vanish and queries return no data.

### 30.2. Possible Causes

- Variable query syntax or editor model changed;
- Plugin changed label discovery APIs;
- Backend label names changed;
- Datasource UID or permissions misconfigured;
- Regex or multi-value interpolation changed;
- Time range or refresh mode unsuitable.

### 30.3. Investigation

- Inspect Query Inspector for the variable query;
- Run the query directly in Explore;
- Inspect labels directly on the datasource;
- Check plugin version and release notes;
- Check Viewer datasource permissions;
- Inspect interpolated queries after picking a value.

### 30.4. Remediation

Update variable queries to match the plugin/backend contract, test All/multi-value behavior, and add regression tests asserting option counts and repeated panel counts.

## 31. Lab: Reviewing a Plugin or Version Change

### 31.1. Prerequisites

- Lab/staging Grafana;
- A representative dashboard combining Prometheus panels, variables, transformations, and links;
- Target plugin/datasource version available or simulated;
- Dashboard export and Query Inspector permissions;
- Never upgrade production inside the lab;
- Backups and source revisions archived.

If no real target plugin exists, complete the inventory/test design steps and mark compatibility execution **BLOCKED** rather than faking PASS.

### 31.2. Step A — Select Change

For example, upgrading the Prometheus datasource plugin from current to a specified target version. Record Change ID, owner, motivation, versions, and release notes.

### 31.3. Step B — Capture Baseline

Archive:

- Grafana build;
- Plugin ID/version;
- Datasource UID;
- Dashboard UID/revision;
- Query models;
- Query Inspector requests/responses;
- Variable options;
- Panel screenshots;
- CSV sample;
- Query latency/errors;
- Viewer access outcomes.

### 31.4. Step C — Map Dependency Graph

Document which dashboards use the plugin, which panels use the datasource, which variables invoke label APIs, and which data links rely on field names. Tag Tier 0/1/2.

### 31.5. Step D — Gather Compatibility Evidence

Read plugin manifests, release notes, and Grafana compatibility matrices for the exact build. Record feature/API changes and migration notes. Mark **BLOCKED** if evidence is unavailable.

### 31.6. Step E — Upgrade in Lab

Install the target version per lab admin procedures. Verify plugin load/signature status and datasource health before opening dashboards.

### 31.7. Step F — Structural Checks

- Dashboard import;
- UID and folder;
- Panel inventory;
- Query models;
- Variables;
- Transformations;
- Field configs;
- Links;
- Provisioning idempotency.

### 31.8. Step G — Functional / Data Checks

Open dashboards as a Viewer. Run queries, change variables, shift time ranges, verify expected values/units/labels, open Loki/Tempo links, and inspect annotations.

### 31.9. Step H — Performance / Security Checks

Measure p50/p95 query duration, response points/bytes, browser rendering, and query errors. Verify Viewer/Editor roles, datasource permissions, and tenant boundaries.

### 31.10. Step I — Canary Decision Matrix

Complete this table:

| Check | Result | Evidence |
|---|---|---|
| Plugin load | PASS/FAIL/BLOCKED | |
| Grafana compatibility | PASS/FAIL/BLOCKED | |
| Dashboard import | PASS/FAIL/BLOCKED | |
| UID / folder | PASS/FAIL/BLOCKED | |
| Query correctness | PASS/FAIL/BLOCKED | |
| Variables / repeats | PASS/FAIL/BLOCKED | |
| Transformations | PASS/FAIL/BLOCKED | |
| Visual / layout | PASS/FAIL/BLOCKED | |
| Links / annotations | PASS/FAIL/BLOCKED | |
| Viewer / RBAC | PASS/FAIL/BLOCKED | |
| Performance | PASS/FAIL/BLOCKED | |
| CSV / export | PASS/FAIL/BLOCKED | |
| Rollback | PASS/FAIL/BLOCKED | |

### 31.11. Step J — Rollback Rehearsal

Revert to the prior artifact/plugin version per lab procedure. Verify dashboards, UIDs, datasources, and permissions. Document limitations if database/backend migrations block direct downgrade.

### 31.12. Step K — Change Report

Document:

- What changed;
- What stayed compatible;
- What migrated;
- Passed/failed/blocked tests;
- Performance deltas;
- Security findings;
- Known limitations;
- Canary decision;
- Rollback owner and path.

## 32. Comprehensive Acceptance Matrix

| ID | Category | PASS When |
|---|---|---|
| R-01 | Change record | Component, from/to versions, and owner clear |
| R-02 | Baseline | Versions and artifacts archived |
| R-03 | Dependency graph | Blast radius mapped |
| R-04 | Compatibility | Version matrix backed by evidence |
| R-05 | Schema | Model and API match |
| R-06 | Migration | UIDs, fields, and layouts preserved |
| R-07 | Plugin | Loads cleanly with valid signature |
| R-08 | Query model | Requests serialize accurately |
| R-09 | Datasource | UID, type, and permissions intact |
| R-10 | Backend | Query, API, and data contracts compatible |
| R-11 | Variables | Options and interpolation accurate |
| R-12 | Repeats | Instance counts accurate |
| R-13 | Transformations | Frame schemas and joins accurate |
| R-14 | Visualization | Units, options, and rendering accurate |
| R-15 | Links | Dashboard and data links accurate |
| R-16 | Annotations | Markers accurate |
| R-17 | Alerting | Evaluation, states, and routing accurate |
| R-18 | Provisioning | Idempotency and source of truth intact |
| R-19 | API | Endpoints, payloads, and concurrency accurate |
| R-20 | Data correctness | Invariants and tolerances met |
| R-21 | Visual | Layout and interactions verified |
| R-22 | Performance | Latency, error rates, and resources within budget |
| R-23 | Security | RBAC, tenant isolation, and exports secure |
| R-24 | Canary | Monitoring satisfies success thresholds |
| R-25 | Rollback | Tested recovery procedure ready |

## 33. Common Mistakes

| Mistake | Consequence | Right Practice |
|---|---|---|
| Checking only dashboard import | Queries or rendering may break | Full functional regression |
| Upgrading everything at once | Impossible to isolate faults | Separate changes or use interaction matrix |
| Assuming installed plugin = compatible | Runtime/API failures | Verify manifest + tests |
| Diffing JSON alone | Misses semantic shifts | Run data and visual checks |
| Confusing `schemaVersion` with Grafana version | Misguided migration plans | Separate version axes |
| Sending any dashboard model to one endpoint | Payloads rejected | Follow exact API contract |
| Skipping pre-change baseline | Nothing to compare against | Archive exports, configs, and evidence |
| Testing solely as Admin | Viewers hit denials | Role-based testing |
| Skipping variable `All` tests | Repeats/cardinality explode | Test peak selections |
| Skipping CSV export checks | Downstream workflows break | Export regression tests |
| Ignoring alert rules | Blind spots in monitoring | Dedicated alert regression |
| Skipping tenant checks | Cross-tenant data leaks | Isolation testing |
| Ignoring data frame changes | Transformations break | Frame and field checks |
| Accepting silent rounding/unit shifts | Distorted metric meanings | Numeric invariants |
| Deleting duplicate dashboards hastily | Destroys owner data | Audit UIDs and ownership |
| Assuming rollback is just downgrading binaries | DB/schema incompatibilities | Tested rollback procedures |
| Skipping post-deploy monitoring | Delayed failures go unnoticed | Defined post-deploy observation window |
| Editing golden tests to force pass | Hides real regressions | Review expected changes deliberately |
| Relying on screenshots as sole evidence | Proves neither queries nor permissions | Multi-layer evidence |

## 34. Self-Assessment Exercises

### Exercise A — Classifying Changes

You upgrade Grafana core, the Prometheus plugin, and the Prometheus backend in one release. List the three change records and the dependencies requiring testing.

### Exercise B — Schema

A Classic dashboard shows `schemaVersion: 39`. Can you conclude the server runs Grafana 39 or uses Dashboard Schema V2? Explain.

### Exercise C — Plugins

A plugin loads cleanly, yet its query model introduces a new field. Describe how to verify legacy dashboards migrate cleanly.

### Exercise D — Datasources

A `service` variable turns empty after an upgrade. List at least five possible causes and the evidence separating each.

### Exercise E — Data Frames

A Join transformation stops matching after a plugin upgrade. Which field names, types, and keys must you compare?

### Exercise F — APIs

A pipeline posts a resource-style dashboard to a legacy endpoint. Why can this fail? List artifacts to inspect.

### Exercise G — UIDs

After an IaC provider upgrade, dashboards duplicate. Describe how to establish the source of truth and restore idempotency.

### Exercise H — Semantics

Panel latency jumps 1,000× while raw query values stay unchanged. How do you investigate units, field overrides, and plugin options?

### Exercise I — RBAC

Admin tests pass, yet Viewers cannot query the datasource. Why can't this release be approved?

### Exercise J — Performance

Query count drops, yet p95 latency climbs. Name at least four plausible causes.

### Exercise K — Alerting

Panels render cleanly, yet alert states stop updating. Why must alert evaluation be tested separately?

### Exercise L — Canary

Propose a canary scope for a plugin shared across 40 dashboards, 3 of which are Tier 0.

### Exercise M — Rollback

A Grafana upgrade ran database migrations. List the questions to answer before attempting a binary downgrade.

### Exercise N — Golden Data

Design expected values and tolerances for RPS, error ratio, and p95 within a fixed absolute time window.

### Exercise O — Change Closure

List all required evidence before closing a change: versions, diffs, tests, performance, RBAC, canary, and rollback.

## 35. Pre-Closure Checklist

- [ ] Change ID, owner, motivation, and from/to versions clearly documented.
- [ ] Inventoried Grafana, plugins, datasources, backends, APIs, and tooling.
- [ ] Archived dashboard/source revisions and config baselines.
- [ ] Mapped dependency graph and blast radius.
- [ ] Classified dashboards into Tiers.
- [ ] Read release notes and upgrade guides for exact versions.
- [ ] Populated compatibility matrix with evidence.
- [ ] Identified exact schema models and API representations.
- [ ] Verified UID, folder, and organization mappings.
- [ ] Verified plugin IDs, versions, signatures, and dependencies.
- [ ] Verified datasource query models.
- [ ] Reconciled backend metric, log, and trace contracts.
- [ ] Tested variables, cascades, and All selections.
- [ ] Tested repeated panels and rows.
- [ ] Compared transformations and data frames.
- [ ] Verified units, decimals, thresholds, and value mappings.
- [ ] Verified layouts, rows, tabs, and responsive views.
- [ ] Verified dashboard/data links and annotations.
- [ ] Tested alert rules independently.
- [ ] Confirmed API/provisioning/IaC idempotency.
- [ ] Verified query correctness and golden time windows.
- [ ] Passed visual and interaction regression checks.
- [ ] Verified p50/p95 performance and backend resources stay within budget.
- [ ] Verified Viewer/Editor/RBAC and tenant isolation.
- [ ] Checked CSV exports and privacy if workflows rely on them.
- [ ] Completed canary rollout within success thresholds.
- [ ] Monitored post-deploy window with zero critical regressions.
- [ ] Verified rollback procedure.
- [ ] Documented known limitations and BLOCKED checks.
- [ ] Obtained owner sign-off on evidence to close the change.

## 36. Key Takeaways

**Schema, plugin, and version changes must be evaluated as multi-layer contract changes.** Grafana might import a dashboard while a plugin misreads its query model; queries might run while backend labels shifted; panels might render while units or aggregations changed meaning; Viewers might lose datasource access; provisioning might spawn duplicates or overwrite the source of truth.

Begin with a change record, version inventory, and reproducible baseline. Map dependency graphs to understand blast radius, review release notes, schemas, APIs, and plugin contracts for exact versions, and run static, functional, data, visual, performance, and security regressions. For critical dashboards, run a canary and monitor post-deployment. Rollbacks must account for database, schema, plugin, and backend compatibility—never merely swapping binaries.

A change is ready to close only with evidence that dashboards still answer operational questions accurately, display accurate data, enforce access boundaries, and satisfy performance budgets. **Import success is the starting line for testing, never the final acceptance sign-off.**
