# Reviewing Community Dashboards by Metrics, Versions, and Requirements

> **Chapter:** Dashboard Reuse  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. This lesson focuses on evaluating, adapting, and verifying community-shared dashboards before using them in real systems; combining Explore, panels, variables, transformations, signal correlation links, permissions, and provisioning.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the difference between a **template dashboard**, a **compatible dashboard**, and an **operations-accepted dashboard**.
2. Identify operational questions, viewers, and supported actions before searching for community dashboards.
3. Inventory metric names, metric types, labels, exporters, scrape jobs, and datasources present in the real environment.
4. Check whether a template dashboard relies on metric schemas, labels, recording rules, or exporters that the system does not yet have.
5. Assess compatibility across Grafana server, panel types, datasource plugins, Prometheus/Loki/Tempo backends, and version-dependent features.
6. Read critical parts of dashboard JSON: UID, datasource references, queries, variables, transformations, panels, field options, annotations, and links.
7. Distinguish **No data from schema mismatch** from **No data from lost telemetry or genuinely idle services**.
8. Audit provenance, licenses, link contents, plugins, datasource permissions, and data-exposure risks when importing an external dashboard.
9. Analyze performance risks: cardinality, broad queries, regexes, histograms, high-frequency refreshes, and series counts.
10. Adapt a template dashboard to existing metric schemas while preserving exact units, formulas, and measurement semantics.
11. Define PASS/FAIL/BLOCKED criteria, test in lab prior to production import/provisioning, and record evidence.
12. Manage UID, source version, changelog, owner, and update workflows so the selected dashboard can be sustainably reused.

**Central question:** “Does this community dashboard genuinely answer the operations team's questions with our existing data, versions, and access permissions—or does it merely present a plausible-looking UI?”

## 2. Community Dashboards Are Starting Points, Not Verified Solutions

In the Grafana ecosystem, communities and vendors share dashboard JSONs or templates for operating systems, Kubernetes, databases, applications, message brokers, tracing, and more. A dashboard may have a useful layout yet embed assumptions that do not hold in your system.

For example, an “Application HTTP Overview” dashboard might assume:

- The app uses a client instrumentation emitting `http_server_requests_seconds_count`;
- Labels are named `application`, `uri`, `method`, `status`;
- Prometheus scrapes via a specific `job`;
- Duration histograms have classic buckets with label `le`;
- Grafana has a specific panel plugin or transformation available;
- Variables are defined against that label set;
- The `5xx` ratio panel computes from application-layer HTTP server metrics.

Meanwhile, your actual environment uses `http_requests_total`, `service`, `route`, `status_code`; or data arrives from OpenTelemetry Collector via remote-write with a different schema.

**Never click Import and assume every blank panel simply means the app has no traffic yet.** Cross-check data, versions, and goals.

### 2.1. Three States to Distinguish

| State | Indicator | Ready for Production? |
|---|---|---|
| Reference template | Has JSON, preview image, or description | Not yet |
| Preliminary compatibility | Imports cleanly; some panels return data | Not enough |
| Accepted | Queries have right semantics, trusted data, right permissions, stable performance, clear owner | Ready for controlled rollout |

A dashboard with many downloads or wide community adoption is not automatically suitable for your specific system.

### 2.2. Three Core Evaluation Axes

~~~mermaid
flowchart TD
    A["Community dashboard"] --> B["Requirements: who views, what decisions?"]
    A --> C["Data: metrics, labels, exporters, datasources"]
    A --> D["Compatibility: Grafana, plugins, backends, features"]
    B --> E["Security, performance, semantics checks"]
    C --> E
    D --> E
    E --> F{"Meets criteria? "}
    F -->|Yes| G["Lab import → adapt → test → govern"]
    F -->|No| H["Reject, pick another template, or add telemetry"]
~~~

No single axis suffices on its own. A business-aligned dashboard missing needed metrics still fails to work; a dashboard with every metric yet a flawed error-ratio formula is dangerous.

## 3. Start from Viewers and Questions, Not Screenshots

Before opening the dashboard catalog, write a short requirements brief.

### 3.1. Requirements Template

| Field | Example |
|---|---|
| Audience | On-call SRE and checkout application team |
| Purpose | Detect and isolate checkout 5xx, latency, and pool saturation |
| Decisions | Roll back, open trace/log, page payments or database team? |
| Scope | Production, multiple regions, service `checkout` |
| Must-have signals | RPS, 5xx ratio, p95, error breakdown, dependency latency |
| Nice-to-have signals | Exemplars, deployment annotations, traces, Loki logs |
| Time window | Last 15 minutes and 24-hour history |
| Constraints | Viewer must see data, bounded query cost |
| Owner | Checkout/observability team |
| Change rigor | Dashboard-as-code with review and rollback |

### 3.2. Picking Templates by Question

| Need | Preferred Dashboard | Usually Unnecessary |
|---|---|---|
| Host saturation | CPU, memory, disk, network per instance | Raw application traces for every request |
| Kubernetes workload | Replicas, restarts, resource usage, namespace | Detailed database query plans if unrelated |
| Application RED | Request rate, errors, duration by service/route | Host CPU alone with no user impact |
| Database health | Connections, transactions, lock waits, replication | HTTP RPS table with no DB metrics |
| Message processing | Consumer lag, throughput, failures, queue depth | Pod count graph alone |
| Correlation | Metrics → logs/traces by service/time/trace ID | Many unlinked or unscoped panels |

A 40-panel dashboard is not better than an 8-panel dashboard that answers the exact question.

### 3.3. Distinguishing Mandatory vs. Optional Panels

Prioritize panels as:

- **Must-have:** without it, the dashboard fails its operational mission.
- **Should-have:** improves isolation speed, yet can be added later.
- **Nice-to-have:** adds convenience or polish.

If a dashboard lacks an error ratio when the goal is analyzing `5xx` incidents, 20 panels about CPU cannot make up for that gap.

## 4. Dashboard Source and Information to Record

Templates can come from Grafana's dashboard library, an exporter's source repository, vendor documentation, or a reviewed internal repo. Record **provenance** rather than keeping an unattributed JSON file.

### 4.1. Candidate Profile

| Attribute | Information to Record |
|---|---|
| Dashboard name | Name at source |
| Source page/repository | Permitted URL or identifier |
| Author/maintainer | Responsible group or organization |
| Version/revision | Release, tag, commit, or revision |
| Review date | Date the team inspected current version |
| License/terms | Right to use, modify, and distribute internally? |
| Stated Grafana version | Record only if explicitly declared by source |
| Required datasources | Prometheus, Loki, Tempo, or others |
| Exporters/recording rules | Dependencies assumed by the dashboard |
| Plugins/panel types | Built-in features or external plugins |
| Risks/notes | Unusual links, heavy queries, missing labels, auth |
| Status | Candidate/Rejected/Adapted/Accepted/Deprecated |

If license or provenance is unclear, check organizational policy before adding the dashboard to the source of truth.

### 4.2. Preview Screenshots Only Show Appearance

A screenshot does not prove:

- Metrics exist;
- Value mappings are right;
- Data is fresh;
- Panels use the right units;
- Datasource permissions work;
- Backends support the queries;
- Variables work with multi-value;
- Queries scale well in production.

Evaluate using JSON, actual queries, and real lab data—not screenshots.

### 4.3. Do Not Infer Compatibility from Popularity

Download counts, stars, or age signal recognition, not technical proof. A popular template can still rely on deprecated metrics or a plugin whose behavior changed.

## 5. Inventory the Target Environment Before Picking a Dashboard

You cannot evaluate metric compatibility without knowing what exists in your environment.

### 5.1. Checklist to Gather

1. Grafana server version, edition, and organization.
2. List of datasources, types, UIDs, and permissions.
3. Prometheus/metrics backend version and tenant scope.
4. Loki/Tempo if the dashboard includes logs/traces.
5. Exporters/agents/versions: node exporter, `kube-state-metrics`, database exporter, SDK, Collector, etc.
6. Scrape jobs, scrape interval, and target health.
7. Actual existing metrics, metric types, units, and labels.
8. Recording rules and relabeling.
9. Retention, query limits, and cardinality budgets.
10. Viewer/on-call access level and provisioning method.

### 5.2. Confirm the Datasource First

In Grafana Explore, pick the exact datasource. For Prometheus:

~~~promql
up
~~~

Observe `job` and `instance` labels, sample timestamps, and scraped targets. `up` measures scrape target health; it **does not** replace application business health.

### 5.3. Verify Specific Metrics Instead of Guessing

Suppose a template requires `node_cpu_seconds_total`:

~~~promql
node_cpu_seconds_total
~~~

If there is no data:

- Is the datasource pointing to the right environment?
- Is Node Exporter deployed and scraped?
- Do `job`/`instance` selectors match?
- Is the metric named differently due to pipeline/renaming?
- Does the time range cover existing data?
- Does the user have permission to read this tenant/datasource?

Never fabricate a metric from a dashboard's assumption if telemetry does not exist yet.

### 5.4. Document Metric Mapping

| Logical Metric | Assumed Template Metric | Actual Existing Metric | Decision |
|---|---|---|---|
| HTTP request rate | `http_server_requests_seconds_count` | `http_requests_total` | Rewrite query and labels |
| HTTP errors | `status` label | `status_code` label | Switch selector |
| HTTP duration | `http_server_requests_seconds_bucket` | `http_request_duration_seconds_bucket` | Check histogram units/buckets |
| Host CPU | `node_cpu_seconds_total` | `node_cpu_seconds_total` | Usable after confirming labels |
| DB pool pending | `hikaricp_connections_pending` | Different metric or absent | Add mapping or BLOCKED |
| Traces | Tempo attributes | `resource.service.name` different key | Fix data links/queries |

A mapping must confirm **identical quantity and semantics**, not merely similar names.

## 6. Auditing Metric Names, Types, and Units

This step matters more than adjusting colors.

### 6.1. Metric Names Are Not Universal Across Frameworks

HTTP server metrics carry different names across frameworks, OpenTelemetry instrumentation, or exporters. Never rename metrics with bulk find-and-replace when labels, units, or boundaries differ.

### 6.2. Counter, Gauge, and Histogram

| Metric Type | Example | Usually Valid Processing | Common Mistake |
|---|---|---|---|
| Counter | `request_total` | `rate()`, `increase()` then aggregate | Using cumulative counter value as RPS |
| Gauge | `memory_bytes`, `queue_depth` | Current value, `sum`/`max`/`avg` per goal | Using `rate()` as if counter without checking semantics |
| Classic histogram | `request_duration_seconds_bucket` | `rate` per bucket, `sum by(le, dimensions)`, `histogram_quantile` | Dropping `le` or averaging quantiles |
| Native histogram | Native histogram samples | Compatible functions and backend | Assuming `_bucket` series always exist |
| Summary quantiles | Client-side quantile | Inspect per instance/defined scope | Summing or averaging quantiles for total p95 |

### 6.3. Computing RPS

If the real metric is counter `http_requests_total`:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Unit: estimated requests/second over a 5-minute window. `rate` must wrap each individual counter series before `sum` so counter resets are handled.

### 6.4. Error Ratio

If the real label is `status_code`:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

Numerator and denominator must share the same grouping and scope. Grafana percentage formatting must match: an expression returning a 0–1 ratio uses the corresponding percent unit—never multiply by 100 twice.

### 6.5. p95 from Classic Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{
      environment="prod"
    }[5m])
  )
)
~~~

The example metric measures seconds. If the template assumes milliseconds or the real metric uses a different unit, verify rather than blindly changing display units.

### 6.6. Do Not Coerce Missing Metrics to 0

A No data query can result from missing instrumentation, wrong selectors, down targets, or missing permissions. Arbitrary zero-filling turns an observability failure into a “healthy” chart. No data must be distinguished from a valid zero.

## 7. Auditing Labels and Group Keys

Even when metric names match, queries can fail because of labels.

### 7.1. Labels Commonly Needing Alignment

| Concept | Template Dashboard Example | Real Environment Example |
|---|---|---|
| Application | `application` | `service` |
| Kubernetes workload | `deployment` | `app` or `workload` |
| HTTP route | `uri` | `route` |
| HTTP status | `status` | `status_code` |
| Region | `availability_zone` | `region` |
| Environment | `env` | `environment` |
| Instance | `pod` | `instance` |
| DB pool | `pool_name` | `pool` |

These are illustrative pairs only. Never assume labels are equivalent if they represent distinct entities.

### 7.2. Preserving the Right Aggregation Level

Overview dashboard wants RPS by service:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

If `service` is replaced by `job` in a system where one job scrapes multiple services, the result is no longer RPS per service.

### 7.3. `by` and `without`

- `sum by(service)` explicitly keeps only `service`.
- `sum without(instance, pod)` drops only those two labels and keeps everything else; extra labels like `route`/`status_code` can fragment the output.

Audit aggregation expressions whenever moving a dashboard from one metric schema to another.

### 7.4. Variable Options Also Need Updating

If the template pulls options from label `application` while real metrics only have `service`, variable dropdowns will be empty. Update variable queries/sources and verify panels referencing them.

### 7.5. Normalizing Route Templates

Avoid `route` labels containing raw IDs like `/users/1234`. The `route` label should use templates or bounded-cardinality values if supported by exporters. A template dashboard querying raw paths can produce huge series counts.

## 8. Commonly Overlooked Metric Dependencies

A community dashboard may require more than one exporter.

### 8.1. Host Metrics

Host dashboards typically require Node Exporter or an equivalent metric source. Node CPU, disk, memory, and network do not appear automatically when only applications emit request metrics.

### 8.2. Kubernetes Metrics

Workload dashboards may require:

- Kubelet/cAdvisor usage metrics;
- `kube-state-metrics` for desired/available replicas, pod state, and resource declarations;
- Control-plane or cluster component metrics;
- Matching query permissions.

Never treat a No data query as “no failing pods” when `kube-state-metrics` is not installed or scraped.

### 8.3. Database Metrics

PostgreSQL/MySQL dashboards may need dedicated exporters and database view permissions. Not all exporters or versions emit identical metric names.

### 8.4. Application Metrics

RPS, error ratio, request duration, and dependency metrics generally require SDK/framework instrumentation. If an application emits no HTTP histograms, accurate p95 cannot be fabricated from request counts alone.

### 8.5. Recording Rules

A template dashboard may query precomputed metrics, such as a per-service recording rule. If the rule does not exist, queries return no data even when raw metrics exist. Identify rule definitions, scope, labels, units, and controlled reproducibility.

Never add recording rules to production merely to make a template dashboard look populated without evaluating cost and semantics first.

## 9. Checking Grafana Versions and Plugins

### 9.1. Specific Items to Check

- Full Grafana server version/build/edition;
- Datasource plugin IDs and versions;
- Panel plugins or visualization plugins used by the template;
- Availability of alerting/data links/transformations features;
- Prometheus/Loki/Tempo backend versions and API capabilities;
- Exporter/agent/library versions;
- Dashboard JSON `schemaVersion` and exporter-generated fields;
- Features dependent on deployment mode/feature flags.

**Never infer plugin versions from a datasource name, or infer every backend capability solely from the Grafana version.**

### 9.2. Technical Matrix

| Component | Candidate Requires | Real Environment | Conclusion to Record |
|---|---|---|---|
| Grafana core | Version/feature from source | Actual full build | Compatible/Need test/Blocked |
| Visualization | Time series, Table, other plugin | Installed panel types | Available/Unsupported |
| Prometheus datasource | Query + data links/exemplars if used | Actual plugin/UID | PASS/FAIL |
| Loki datasource | Log panel/derived fields if used | Actual plugin/UID | PASS/FAIL/NA |
| Tempo datasource | Traces/trace links if used | Actual plugin/UID | PASS/FAIL/NA |
| Metrics backend | PromQL/range/histogram support | Prometheus-compatible backend | Verified/Blocked |
| Exporter | Metric schema, version | Existing instrumentation | Matched/Needs mapping |
| Permissions | Viewer dashboard/data source | Real RBAC and tenant | Allowed/Denied |

### 9.3. Built-In vs. Third-Party Features

If the dashboard uses a non-built-in panel type, determine:

- Plugin ID and developer;
- Official source or organization-approved catalog;
- Signature/plugin policy compatibility;
- Grafana core version requirement;
- Maintainability and upgrade status;
- Required plugin permissions;
- Built-in panel alternatives.

Never install unknown plugins into production just because a dashboard JSON asks for them. Security and compatibility reviews are required.

### 9.4. Avoid Groundless Minimum Version Claims

When exact template and stack versions are unknown, record “version/plugin-dependent, must test” instead of inventing a minimum version. Read release notes for the exact version when workflow allows and log tested results in the matrix.

### 9.5. Templates Without Explicit Version Fields

Do not assume a dashboard works across every Grafana release. Test-import in lab, checking migration warnings, unknown panel types, `fieldConfig`, transformations, deprecated options, and query results.

## 10. Prometheus, Loki, and Tempo Datasource Compatibility

A template dashboard may use only Prometheus or combine multiple signals.

### 10.1. Prometheus

Check:

- Datasource name and UID;
- PromQL syntax/backend support;
- Scrape jobs, labels, recording rules;
- Min interval, step, `$__rate_interval`;
- Query result type (instant/range);
- Metrics freshness.

### 10.2. Loki

If a log panel exists, check:

- Loki datasource UID;
- Stream labels vs. parsed fields;
- LogQL queries and parser stages;
- Retention and tenant;
- Field extraction/derived fields;
- Time range, Viewer permissions.

Example LogQL:

~~~logql
{service_name="checkout", env="prod"}
| json
| level="error"
~~~

Do not treat this query as universal. If `env` resides inside JSON rather than stream labels, place that filter in the right pipeline stage.

### 10.3. Tempo

If traces/links exist, check:

- Tempo datasource UID;
- TraceQL syntax;
- Span/resource attributes;
- Sampling, retention, tenant;
- Trace ID links;
- Service identity mapping.

~~~traceql
{ resource.service.name = "checkout" && duration > 500ms }
~~~

A dashboard panel with a Tempo link that finds no trace in the backend indicates missing data or correlation, not necessarily a broken dashboard UID.

### 10.4. Cross-Signal Mapping

| Semantics | Prometheus | Loki | Tempo |
|---|---|---|---|
| Service | `service` | `service_name` | `resource.service.name` |
| Environment | `environment` | `env` | `deployment.environment` (if present) |
| Region | `region` | `region` | `cloud.region` (if present) |
| Trace ID | Exemplar metadata if any | `trace_id` field if logged | Trace identifier |

All entries are examples. Confirm actual schemas and preserve time ranges during drilldowns.

## 11. Reading Dashboard JSON Before Importing

Dashboard JSON is a configuration artifact; review it like any engineering change.

### 11.1. Sections to Inspect

| JSON / Design Area | What to Verify |
|---|---|
| `uid`, `title` | Internal UID collision? Does title fit the subject? |
| `id` | Never use source numeric ID as target identity |
| `schemaVersion` | Compatible with running Grafana and import path? |
| `panels[].type` | Built-in panel or requires installing plugin? |
| `panels[].targets` | PromQL, LogQL, TraceQL, datasource references |
| `fieldConfig` | Units, thresholds, value mappings |
| `transformations` | Grouping, join keys, reduces, organize fields |
| `templating.list` | Variables and label values |
| `annotations` | Annotation sources, tags, permissions |
| `links` | External URLs, target dashboard UIDs, variables |
| `datasource` references | Mapped UIDs match the right environment? |
| `refresh`/`time` | Too heavy or too short? |

Actual JSON structure varies by Grafana version, panel/plugin, and export model. This table is a logical reading checklist, not a fixed schema.

### 11.2. Auditing Queries in Targets

Look for risk patterns:

- Querying the entire cluster when the panel needs only one service;
- Overly broad regex matchers;
- Time windows shorter than the scrape interval;
- Histogram queries missing label `le`;
- Error numerator and denominator having mismatched scopes;
- Instant query used where a time series is needed (or vice versa);
- Queries referencing non-existent metric names;
- Undeployed recording rules;
- Label values hardcoded to the template's environment.

### 11.3. Auditing Transformations

A panel can query accurately yet produce wrong outputs via transformations:

- Joining frames by row position instead of `service`/`instance` key;
- Reduce `Last not null` making stale values look current;
- Hiding a grouping label before a join;
- Incorrect unit conversions;
- Grouping by a field that contradicts the title;
- Filtering fields in a way that drops one datasource.

After importing, inspect Query Inspector and post-transformation output frames.

### 11.4. Auditing Links and Annotations

A URL inside a template may point to:

- The author's Grafana instance;
- The author's internal runbook;
- Unapproved external documentation;
- Non-existent datasource UIDs or folder UIDs;
- An endpoint receiving sensitive info in query parameters.

Before using in real environments, replace or remove out-of-scope links.

## 12. Security and Provenance Review

A community dashboard is an external dependency; handle it under supply-chain and least-privilege policies.

### 12.1. Before Downloading or Using an Artifact

Record official source/repository, license, maintainer, revision, modifications made, and reviewer. If origin or usage rights cannot be verified, flag for review before deployment.

### 12.2. Risks to Check

- Unapproved plugins or unclear origin;
- External links sending variables via URLs;
- Queries hitting datasources outside allowed scope;
- Text/custom panels holding HTML/links needing review;
- Queries causing excessive backend load;
- Variables carrying personal IDs or tokens;
- Imported dashboard overwriting an already-owned UID;
- Datasource credentials/permissions overly broad;
- Tenant filters or RBAC confused with UI variables.

### 12.3. Variables Are Not Security Boundaries

Selecting `environment=prod` or `tenant=A` is only a UI filter; it neither grants nor revokes permissions. Access control must be enforced by Grafana RBAC/folders, datasource permissions, and backend tenant authorization.

### 12.4. Never Put Secrets in JSON/URLs

Do not store passwords, API keys, bearer tokens, or credentialed connection strings in:

- Panel descriptions;
- Data link URLs;
- Dashboard variables;
- Committed dashboard JSON;
- Screenshots or bug reports.

Use datasource credentials managed through proper workflows.

## 13. Performance and Cardinality Review

A template dashboard can run fast on a small demo yet consume excessive resources in production with many services/labels.

### 13.1. Factors Increasing Load

- Queries lacking `environment`/`cluster`/`service` filters;
- Overly broad regex matches, especially `All`;
- Metrics with high-cardinality labels;
- Panels rendering too many series;
- Repeating panels across hundreds of variable values;
- Firing dozens of queries simultaneously;
- Refreshing every few seconds;
- Long query ranges with small steps;
- Histogram buckets across many labels;
- Heavy transformations in Grafana;
- Data links or log queries pulling huge data volumes.

### 13.2. Estimating Series Count

Theoretical example:

- 30 services;
- 8 regions;
- 40 routes;
- 5 status groups.

Potential combinations:

\[
30 \times 8 \times 40 \times 5 = 48\,000
\]

This is before counting `instance`/`pod`. Not every combination emits data, yet this shows why a panel retaining every dimension can become heavy.

### 13.3. Aggregate Early When Sensible

An overview dashboard can use:

~~~promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
~~~

instead of returning every `instance`, `route`, and `status` to Grafana and grouping afterward via transformations. Still preserve drilldowns for detailed investigation.

### 13.4. `topk` Does Not Always Solve Backend Cost

`topk` limits returned result series per evaluation, yet the backend still must process all matching input series to compute `topk`. Filter scope and fix cardinality at the source if queries remain too heavy.

### 13.5. Time Range, Step, and Rate Window

- Do not hardcode rate windows smaller than the actual sample interval with too few samples.
- With Grafana and Prometheus, `$__rate_interval` is usually helpful for rate queries when the datasource scrape interval is properly configured.
- Check Min interval/Min step on datasources and panels as needed.
- Query Inspector shows step, query, response, and errors.
- Do not mistake a sparse-point graph for a “stable system”.

### 13.6. Benchmarking in Lab

Record:

| Metric | What to Observe |
|---|---|
| Query duration | Within team budget? |
| Returned series | Too many series for the panel? |
| Returned samples | Time range/step sensible? |
| Dashboard load | Concurrent panel loads causing slowdowns? |
| Backend timeouts | Any queries rejected or timed out? |
| Refresh interval | Appropriate for urgency and infrastructure? |
| Memory/browser | Do tables/repeated panels make UI sluggish? |

Evaluate under production-like conditions and representative data volumes.

## 14. Reviewing Chart Semantics and Data States

A pretty dashboard can still cause wrong decisions if units, aggregations, or thresholds misalign.

### 14.1. Does the Title Match the Query?

For instance, a panel titled “Checkout Error Rate” with query:

~~~promql
sum(rate(http_requests_total{status_code=~"5.."}[5m]))
~~~

Without `service=checkout`, the panel sums across all services in the datasource. Either add the selector or rename the title to reflect true scope.

### 14.2. Units

- Request rate: `requests/s`;
- Duration metric suffixed `_seconds`: `seconds` or `milliseconds` after display conversion;
- Error ratio 0–1: appropriate percent unit;
- Memory/disk: bytes/binary bytes matching the metric;
- CPU utilization: ratio or cores depending on metric;
- Queue depth: count, not `requests/s`.

### 14.3. Thresholds

Color/alert thresholds in templates may be purely illustrative. For instance, `p95 > 500 ms` might warrant warning in one service yet be normal for a batch API. Map thresholds to SLOs, baselines, and operational policy.

### 14.4. No Data, Zero, and Stale

- **No data:** query has zero series/points or datasource error.
- **Zero:** valid sample equal to 0.
- **Stale:** old value still shown due to reducer or handling rule.
- **Error:** query/provider returned an error.

Never color No data green and declare the service healthy.

### 14.5. Histograms and Percentiles

If a dashboard computes p95 as “average of pod p95s”, the formula is likely flawed. For classic histograms, typically sum buckets per group before `histogram_quantile`. For native histograms or summaries, inspect exact APIs, queries, and semantics.

## 15. Phased Candidate Review Workflow

~~~mermaid
flowchart TD
    A["Define requirements"] --> B["Build metric/label inventory"]
    B --> C["Filter candidates by datasource/exporter"]
    C --> D["Check source, license, plugins, version"]
    D --> E{"Hard blockers?"}
    E -->|Yes| F["Reject / BLOCKED and record reason"]
    E -->|No| G["Import into separate lab"]
    G --> H["Map datasources, variables, metrics"]
    H --> I["Test query semantics / performance / security"]
    I --> J{"Meets acceptance criteria?"}
    J -->|No| K["Adapt under control or reject"]
    J -->|Yes| L["Pin UID, owner, revision, and deploy"]
    L --> M["Regression / maintenance"]
~~~

### 15.1. Phase A — Requirements

Write Must-have/Should-have/Nice-to-have lists and define the audience.

### 15.2. Phase B — Data Sources

Build a metric dictionary listing name, type, labels, unit, exporter, and scrape health.

### 15.3. Phase C — Template Screening

Eliminate candidates requiring undeployable sources or belonging to the wrong domain early.

### 15.4. Phase D — Trust/Compatibility Check

Record provenance, license, Grafana/plugin/backend versions, and security risks.

### 15.5. Phase E — Lab Import

Never import straight into production before checking UID collisions and plugin requirements.

### 15.6. Phase F — Adaptation

Update queries, labels, variables, units, data links, and folder/datasource mappings. Record diffs and rationales.

### 15.7. Phase G — Acceptance

Test with real/representative fixture data, Query Inspector, Viewer role, multi-value, No data, time ranges, and load.

### 15.8. Phase H — Maintenance

Pin source revision/UID, Git ownership, deployment review, rollback, and post-upgrade verification schedule.

## 16. Candidate Evaluation Scorecard

Use scores as a comparison aid, **not a substitute for mandatory gates**.

| Evaluation Area | Max Points | Primary Question |
|---|---:|---|
| Operational fit | 25 | Has mandatory panels and actionable guidance? |
| Metric/label/semantics | 30 | Queries exact quantity, schema, units, grouping? |
| Version/plugin/backend | 15 | Runs on real stack and tested? |
| Security/provenance | 15 | Source, license, plugins, RBAC, and links safe? |
| Performance/lifecycle | 15 | Runs at real scale, has owner/Git/rollback? |
| **Total** | **100** | |

### 16.1. Hard Gates

Regardless of total score, BLOCK or REJECT if:

- Usage rights are unclear or source is unapproved;
- Requires a plugin forbidden by policy;
- Mandatory panel depends on metrics that cannot be provided;
- Flawed SLO/error/latency formula remains unfixed;
- Queries expose out-of-tenant/unauthorized data;
- Queries pose uncontrolled resource exhaustion risks;
- Imported UID would overwrite another object without approval.

### 16.2. How to Use Scores

Illustrative **internal policy example**, not a Grafana standard:

- 85–100: Prioritize for final validation if no hard gates fail.
- 70–84: Promising yet needs edits and retesting.
- Below 70: Consider another template or build custom.
- Hard gate failure: Do not promote to production regardless of score.

Teams can tune weights to risk levels, yet must define policy before scoring to prevent screenshot bias.

## 17. Practical Compatibility Matrix Template

| Criterion | Candidate Dashboard | Lab Environment | Prod Environment | Result |
|---|---|---|---|---|
| Grafana server | Published version or Unknown | Real build | Real build | PASS/BLOCKED |
| Panel plugins | Required IDs/versions | Installed? | Approved? | PASS/FAIL |
| Datasource | Prometheus + Loki? | Real UIDs | Real UIDs | PASS/FAIL |
| Request metric | `http_server_requests_seconds_count` | `http_requests_total` | `http_requests_total` | NEEDS_MAPPING |
| Histogram metric | Classic bucket | Yes/No | Yes/No | PASS/BLOCKED |
| Status label | `status` | `status_code` | `status_code` | NEEDS_MAPPING |
| Service label | `application` | `service` | `service` | NEEDS_MAPPING |
| Recording rules | Yes/No | Present? | Present? | PASS/BLOCKED |
| Variables | `application`, `namespace` | `service`, `environment` | `service`, `environment` | NEEDS_MAPPING |
| Alerting/links | UID/variables | Right target? | Right target? | PASS/FAIL |
| Permissions | Viewer | Tested | Tested | PASS/FAIL |
| Performance | Refresh/series/step | Benchmarked | Within budget | PASS/FAIL |
| Source/license | Link and revision | Reviewed | Approved | PASS/BLOCKED |

Every PASS requires evidence. Every NEEDS_MAPPING requires query/config updates and retesting.

## 18. Illustrative Scenario: Adapting an HTTP Dashboard from Another Framework

### 18.1. Candidate Dashboard

A hypothetical dashboard named “HTTP Service Overview” has the query:

~~~promql
sum by (application) (
  rate(http_server_requests_seconds_count{
    application=~".+"
  }[5m])
)
~~~

It uses label `application` and a metric from a specific instrumentation schema.

### 18.2. Target Environment

Real application emits:

~~~promql
http_requests_total
~~~

with labels:

~~~text
service="checkout"
environment="prod"
region="ap-southeast-1"
route="/api/orders"
method="POST"
status_code="200"
instance="checkout-1"
~~~

### 18.3. Adapted Query

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~".+"
  }[5m])
)
~~~

Points to verify:

- Do both count incoming server requests, or does one count client requests?
- Are multiple gateway/app layers double-counting?
- Are counter resets handled properly?
- Is `service` identity stable across deployments?
- Does the dashboard need `region` or `route` breakdowns?

Swapping metric names is insufficient if both sides count at different layers.

### 18.4. Adapted Error Ratio

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status_code=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
~~~

If the application defines errors to include timeouts or business exceptions outside `5xx`, adjust the formula to match the approved SLO definition.

### 18.5. Latency

The template may compute p95 from `http_server_requests_seconds_bucket`. The real system has `http_request_duration_seconds_bucket`. Before swapping:

1. Confirm both measure the same part of the request lifecycle.
2. Check unit `seconds`.
3. Check classic histogram and `le` label.
4. Confirm bucket boundaries.
5. Check grouping by `service`/`region`.
6. Compare results against Explore and sample trace durations.

### 18.6. Preliminary Outcome

If request counts and errors are compatible yet histograms are uninstrumented, only Rate/Errors can be accepted; Duration must be marked BLOCKED or replaced by a valid source. Never show `0 ms` as a valid p95.

## 19. Illustrative Scenario: Host Dashboard with Wrong CPU Units

### 19.1. Query from Template

A dashboard computes:

~~~promql
sum by (instance) (
  rate(node_cpu_seconds_total{mode!="idle"}[5m])
)
~~~

The result approximates total busy CPU cores per instance, not a 0–100 percentage on multi-core machines.

### 19.2. If the Goal Is CPU Busy Fraction

One illustrative calculation from idle fraction:

~~~promql
1 -
avg by (instance) (
  rate(node_cpu_seconds_total{mode="idle"}[5m])
)
~~~

Values range near 0–1 and can be formatted as percentages. Understand exporters, online/offline CPUs, labels, and units. Never call busy-core counts percentages without converting.

### 19.3. What to Review

- Are series by `mode`/`cpu`/`instance` accurate?
- Does the query aggregate CPUs and modes with the right semantics?
- Does the panel show 100% when all CPUs are busy or show busy core count?
- Does the instance filter include unintended nodes?
- Although histograms/time range are unrelated here, step/window still need sufficient samples.

**Lesson:** Fixing metric names and labels is not enough; check physical units and formulas too.

## 20. Variables, Links, and Datasource Mapping After Import

### 20.1. Variables

A community dashboard may define:

- `datasource`;
- `job`;
- `cluster`;
- `namespace`;
- `application`;
- `instance`.

If your environment uses `service` and `environment`, update variable names/queries and every referencing panel.

### 20.2. Multi-Value and Include All

A single-value selector:

~~~promql
http_requests_total{service="checkout"}
~~~

cannot directly handle a multi-service selection via simple equality matching. For multi-select, use regex matchers and proper Grafana formatting, verifying the interpolated query in Query Inspector.

Illustrative example:

~~~promql
sum by (service) (
  rate(http_requests_total{service=~"$service"}[$__rate_interval])
)
~~~

Verify that the `service` variable uses an appropriate multi-value format in your running Grafana version; never assume every expansion is regex-safe.

### 20.3. UIDs and Internal Links

A community dashboard may carry the original dashboard's UID and links to other UIDs. When importing:

- Check whether the UID collides with an internal dashboard;
- Keep the UID only if genuinely updating the same logical dashboard;
- For a new independent dashboard, assign a new UID and pin it in the source of truth;
- Check panel IDs and dashboard links;
- Replace links pointing to the author's Grafana instance;
- Preserve variables/time context for drilldowns.

### 20.4. Datasource UIDs Across Environments

| Component | Lab | Production |
|---|---|---|
| Logical dashboard UID | `checkout-health` | `checkout-health` |
| Prometheus UID | `prometheus-lab` | `prometheus-prod` |
| Loki UID | `loki-lab` | `loki-prod` |
| Tempo UID | `tempo-lab` | `tempo-prod` |

Even when the logical dashboard UID stays identical across isolated instances/organizations, datasource UIDs must map per environment. Never let an import retain the template's datasource UID and hit the wrong backend.

## 21. Lab Import Procedure

### 21.1. Before Import

1. Record provenance, license, and source revision.
2. Inspect JSON and required plugins.
3. Check for UID conflicts.
4. Pick a lab folder and real datasources.
5. Back up affected dashboards if updating.
6. Do not use broader Admin permissions than required.
7. Ensure JSON contains no credentials or unreviewed external links.

### 21.2. Import

Use the Import dashboard UI or version-appropriate API/provisioning mechanism. Deliberately fill datasource mappings. Do not enable overwrite to bypass UID collision warnings.

### 21.3. First Open

Assess:

- Which panels report Missing plugin?
- Which panels report No data?
- Which panels return query errors?
- Do variable dropdowns populate options?
- Do units/value mappings make sense?
- Are datasource targets accurate?
- Do links and annotations belong to your system?
- Are any panels too heavy or unresponsive?

### 21.4. Fixing Order

Fix layer by layer:

1. Datasources and permissions;
2. Metric names/recording rules;
3. Labels/filters/grouping;
4. Variables;
5. Formulas/units;
6. Panel types/transformations;
7. Data links/annotations;
8. Performance/refresh;
9. Titles/descriptions;
10. Provisioning/source of truth.

Changing everything at once without per-layer readbacks makes it hard to isolate what altered results.

### 21.5. Readback After Each Fix Group

Open Explore with the exact same query, time range, environment, and tenant. Compare output directly with the panel. Inspect Query Inspector and transformation outputs.

### 21.6. Never Use Production as the First Testbed

A dashboard with heavy queries, repeating panels, or unverified plugins can degrade shared Grafana/backends. Test in a sandbox/lab with representative data before rollout.

## 22. Acceptance Test Suite

| Test ID | Objective | PASS When |
|---|---|---|
| Q-01 | Provenance | Source, revision, license, and reviewer recorded |
| Q-02 | Grafana/plugins | Panel types/plugins supported |
| Q-03 | Datasources | All datasource UIDs match right environment |
| Q-04 | Metrics | Must-have metrics exist with fresh samples |
| Q-05 | Labels | Variables/selectors/grouping match real schema |
| Q-06 | Counter semantics | `rate`/`increase` used properly |
| Q-07 | Histogram/latency | Units, `le`, quantiles accurate |
| Q-08 | Error ratio | Numerator and denominator share scope/labels |
| Q-09 | No data | Missing telemetry never turned into Healthy |
| Q-10 | Query cost | Response time and series count within budget |
| Q-11 | Variables | Single/multi/All produce accurate results |
| Q-12 | Transformations | Join by key, reduce, fields accurate |
| Q-13 | Cross-signal | Loki/Tempo links preserve service/time |
| Q-14 | Data links | No bad external URLs/UIDs |
| Q-15 | Viewer access | Right folder/datasource permissions |
| Q-16 | Tenant isolation | No cross-tenant queries |
| Q-17 | UID | Import does not overwrite another object |
| Q-18 | Refresh/time range | Panels stable across needed time ranges |
| Q-19 | Import reproducibility | JSON/source revision reproducible |
| Q-20 | Rollback | Backup and revert path exist |
| Q-21 | Owner | Accountable team maintains it |
| Q-22 | Upgrade regression | Tested after Grafana/plugin/exporter upgrades |

PASS requires query evidence, redacted screenshots, timestamps, or reviewed issues. BLOCKED must state missing prerequisites; NOT APPLICABLE must explain why skipped.

## 23. When Should You Design Custom Instead of Continuing to Patch a Template?

Choose custom design or an internal template when:

- The template lacks most Must-have panels;
- Query semantics are heavily flawed or hard to verify;
- Metric schemas diverge completely;
- The dashboard relies on unapproved plugins;
- Query performance cannot meet budgets;
- Source/license are unclear;
- Hardcoded links/variables make adaptation expensive;
- There is no owner or maintenance schedule;
- The dashboard involves sensitive data or special tenant boundaries;
- A simpler custom dashboard answers the question faster.

### 23.1. Cost of Adapting vs. Building Fresh

| Factor | Adapting Community Dashboard | Designing Custom |
|---|---|---|
| Ready-made layout | Advantage | Must create |
| Metric schema fit | Minor edits if close | Designed right from the start |
| Unfamiliar plugins | Can introduce dependencies | Avoidable |
| Semantic correctness | Audit every query | Still must verify |
| Long-term maintenance | Track upstream + local fork | Self-managed |
| Upstream updates | Potential merge conflicts | No upstream dependency |
| Time-to-value | Fast when close match | Potentially faster on major mismatches |

No universal numeric cutoff is needed; apply Hard gates and team effort estimates.

## 24. Lifecycle Management of Adapted Versions

Once adapted, a community dashboard is an internal artifact with an owner—never dismiss it as just “a downloaded dashboard”.

### 24.1. Pin the Source Version

Store:

- Source URL/repository;
- Upstream revision/tag/commit;
- Original JSON if permitted to store;
- Local diff;
- Tested Grafana/plugin/backend versions;
- Reasons for metric/label/threshold edits;
- Datasource mappings;
- Internal dashboard UID;
- Owner and review date.

### 24.2. Never Push Upstream Updates Straight to Production

When upstream releases a new revision:

1. Read changelog/diff.
2. Confirm the change aligns with your goals.
3. Check metric schema and plugin requirements.
4. Merge/rebase in a reviewed branch.
5. Run applicable Q-01 through Q-22 tests.
6. Confirm UID/variables/links did not change unexpectedly.
7. Deploy to staging/lab and observe.
8. Promote per policy.
9. Record rollback source revision.

### 24.3. UID and Source Revision Differ

Dashboard UID identifies the **logical dashboard**. Upstream release/tag and local Git commit identify the **content version**. Never assign a new UID on every update, as that breaks links from runbooks, alerts, and other dashboards.

### 24.4. Provisioning

If the dashboard is managed by file provisioning, update JSON at the authoritative source. UI edits may be blocked or overwritten on sync depending on provider settings. Check folder UID, datasource references, and version behavior.

### 24.5. Deprecation

When a template becomes obsolete or a replacement exists:

- Announce the replacement dashboard UID;
- Migrate managed alerts, runbooks, links, and bookmarks;
- Check consumers;
- Set a transition window;
- Back up and keep rollback;
- Delete only after review.

## 25. Lab: Reviewing Two Candidate Dashboards for the Checkout Service

### 25.1. Context

A team is building a `checkout` dashboard on Grafana with Prometheus, Loki, and Tempo. They have two hypothetical candidates:

- **Candidate A — Application RED:** RPS, error ratio, latency, dependency overview; expects metric names differing from checkout's schema.
- **Candidate B — Host/Pod Health:** CPU, memory, restarts, disk; uses node/kube exporters without user-facing RED.

The goal is helping on-call detect and isolate checkout `5xx`/latency, then view logs/traces.

### 25.2. Task 1 — Lock Must-Haves

Write at least five questions:

1. What is checkout RPS?
2. Which region has rising `5xx` error ratio?
3. Is p95 latency breaching SLO?
4. Which dependency has rising duration?
5. From an error spike, can we open logs/traces by service/time?

Classify host CPU and pod restarts as Should-have, not substitutes for RED.

### 25.3. Task 2 — Build Metric Inventory

In Explore Prometheus (lab data only):

~~~promql
up
~~~

~~~promql
http_requests_total
~~~

~~~promql
http_request_duration_seconds_bucket
~~~

Inspect `service`, `environment`, `region`, `status_code`, `route`, `instance`, and `le` if present. If a metric is absent, record No data/missing instrumentation.

### 25.4. Task 3 — Build Compatibility Matrix

For each candidate, fill in:

| Criterion | Candidate A | Candidate B |
|---|---|---|
| Must-have RED | Present/partially adapt | Missing |
| Metric names match | Needs mapping | Needs node/kube exporters |
| Histogram exists | Check | N/A for RED |
| Plugins | Inspect JSON | Inspect JSON |
| Grafana version | Test | Test |
| Loki/Tempo drill-down | Needs configuration | Not primary focus |
| Query cost | Benchmark | Benchmark |
| Permissions and source | Review | Review |

Make a justified choice rather than picking whichever looks prettier.

### 25.5. Task 4 — Review JSON Offline

Using organization-approved JSON inspection tools, check `uid`, `panels`, `targets`, `datasource`, `templating`, `transformations`, `links`, and `fieldConfig`.

Do not run external scripts or install unapproved plugins just to read dashboard JSON.

### 25.6. Task 5 — Controlled Lab Import

1. Create a lab folder.
2. Verify the candidate UID does not collide with another dashboard.
3. Choose the right datasource UIDs.
4. Import using the appropriate workflow.
5. Note plugin/query/schema warnings.
6. Record source revision and newly registered dashboard UID.

If a collision occurs, never overwrite someone else's dashboard.

### 25.7. Task 6 — Map Metric Names

For example, replace a non-existent candidate metric with the verified counter:

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="lab"
  }[5m])
)
~~~

Check request-direction semantics, grouping, and units before marking PASS.

### 25.8. Task 7 — Verify Error Ratio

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

Check non-zero denominators and explicit handling of missing numerator series. Compare data with Explore over the same time range.

### 25.9. Task 8 — Verify p95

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

Check duration units, bucket compatibility, labels, and output. If the metric does not exist yet, mark BLOCKED—never insert a dummy value into the panel.

### 25.10. Task 9 — Variables and Links

Test:

- `service=checkout`;
- `environment=lab`;
- `region` single value and multi-value;
- Time ranges 15 minutes and 24 hours;
- Link metrics → Loki;
- Link metrics/logs → Tempo if trace IDs exist;
- Viewer permissions.

Document field mappings across service labels on each datasource.

### 25.11. Task 10 — Performance Benchmark

Measure query duration/series in Query Inspector, vary time range/refresh, and test `All` if permitted. If the dashboard gets heavy, tighten selectors, aggregation, or panel count prior to acceptance.

### 25.12. Task 11 — Acceptance Table

| Test | Result | Evidence |
|---|---|---|
| RPS query right | PASS/FAIL | PromQL + samples/labels |
| Error ratio right | PASS/FAIL | Numerator/denominator same scope |
| p95 right | PASS/BLOCKED | Existing histogram |
| Variables | PASS/FAIL | Query Inspector |
| Loki/Tempo links | PASS/BLOCKED | Target query/context |
| Query cost | PASS/FAIL | Duration/series count |
| UID/permissions | PASS/FAIL | Viewer test |
| Provenance/license | PASS/BLOCKED | Source/revision |
| Rollback | PASS/FAIL | JSON/Git revision |

### 25.13. Task 12 — Decision

Write a report covering:

- Selected candidate or decision to build custom;
- Scores and Hard gates;
- Adapted metric/label mappings;
- Removed/added panels;
- Tested Grafana/plugin/backend versions;
- Remaining risks;
- Owner, UID, source revision;
- Promotion and rollback plan.

## 26. Case Study: Database Dashboard Falsely Showing “0 Connections”

### 26.1. Symptom

A community PostgreSQL dashboard was imported. The “Current connections” panel showed `0` in production. Responders thought the database had zero connections while the app was actively serving traffic.

### 26.2. Possibilities to Distinguish

- Dashboard's metric name differs from actual exporter metric.
- Query filters by a non-existent `database` label.
- Datasource UID points to the wrong cluster.
- Exporter target is down.
- Viewer lacks permission to query the tenant.
- Query uses an unmatched default variable value.
- Panel applies a zero-fill transformation to No data.
- Database role/replica differs from panel scope.
- Query relies on an undeployed recording rule.

### 26.3. Investigation Steps

1. Open Query Inspector to view actual PromQL and datasource.
2. Run the raw query in Explore.
3. Check metric names and labels.
4. Check `up`/last sample freshness.
5. Check variable interpolation.
6. Verify backend/tenant/cluster.
7. View pre-transformation results.
8. Compare database server metrics with app pool metrics if available.
9. Fix mappings and units.
10. Verify against independent data.

### 26.4. Proper Fix

If the exporter truly lacks that metric, the dashboard must flag missing prerequisites or prompt adding telemetry. If only a label is wrong, fix the selector—never zero-fill. If the metric exists yet the datasource is wrong, fix UID mapping and test permissions.

### 26.5. Lesson Learned

A panel showing “0” can be worse than a blank panel if it hides missing telemetry. Community dashboards must be accepted on metric schema and No data behavior, not chart colors.

## 27. Troubleshooting When a Template Dashboard “Doesn't Work”

| Symptom | First Check | Resolution |
|---|---|---|
| Dashboard imports yet every panel shows No data | Datasources/metric names | Inventory and query in Explore |
| Only some panels show No data | Specific metrics/exporters/recording rules | Document missing prerequisites |
| Plugin not found | Panel plugin ID/version | Review policy, choose built-in alternative |
| Variable dropdown empty | Label query/metric/permissions | Fix label mapping |
| Query parse error | PromQL/LogQL/version | Test in Explore, check syntax |
| p95 returns empty | Histogram bucket/`le`/schema | Check metric type, grouping |
| Error ratio impossibly high | Numerator/denominator differ in scope | Align labels/filters |
| CPU unexpectedly > 100% | Busy cores formatted as percent | Review semantics/units |
| Dashboard slow | Series/cardinality, regex, refresh | Query Inspector/benchmark |
| Viewer cannot view | Folder/datasource RBAC | Check permissions |
| Link opens author's dashboard | Hardcoded URL | Replace with internal target link |
| Data link loses service filter | Different variable/label names | Fix mapping and test |
| Tempo link No data | Trace ID/retention/tenant | Check trace backend |
| Reload loses edits | File provisioning overwrites UI | Edit source of truth |
| Import reports UID exists | UID collision | Check ownership, do not overwrite |
| Results differ after upgrade | Plugin/schema/transform changed | Regression test against baseline |
| Dashboard shows stale data | `Last not null` query/panel setting | Check freshness/staleness |
| Many duplicates | Pipeline generates new UIDs | Pin UID and clean up per policy |

## 28. Self-Assessment Exercises

### Exercise A — Choosing by Need

A “Kubernetes Cluster Overview” dashboard shows 50 panels on node health; a “Checkout RED” dashboard has 8 panels on RPS/errors/p95. On-call needs to investigate checkout `5xx`. Which dashboard should they start with and why?

### Exercise B — Metric Type

A panel uses `rate(memory_usage_bytes[5m])` to show “Memory used now”. Explain why that can be wrong and state how to query a gauge properly.

### Exercise C — Error Ratio

A dashboard uses `sum(rate(errors_total[5m])) / sum(rate(requests_total[5m]))` titled “By service”. Why is grouping missing? Write the formula preserving `service` and state numerator/denominator requirements.

### Exercise D — Label Mismatch

Template queries use `application` and `uri`, while real telemetry uses `service` and `route`. What places besides PromQL targets need updating (e.g., variables, legends, links, transformations)?

### Exercise E — Version Compatibility

A template requires an uninstalled panel plugin. Outline steps to identify plugin ID, version requirements, approval policy, and replacing it with built-in Time series/Table panels.

### Exercise F — Recording Rule

A dashboard queries `service:http_5xx:rate5m`, which Prometheus lacks. Can you conclude traffic has zero errors? What must be investigated?

### Exercise G — Cardinality

A dashboard preserves `service`, `route`, `pod`, `status_code`, `region` and renders 15,000 series. Propose scope/grouping to keep the overview lean while retaining drilldowns.

### Exercise H — CPU Unit

A query sums `rate` of `node_cpu_seconds_total` per instance and formats as percent. On an 8-core host, why can the result exceed 100%? Propose a CPU busy fraction query.

### Exercise I — Histogram

A dashboard computes `avg(per-pod p95)` to display service-wide p95. Why is that wrong? What is the right way using classic histogram buckets?

### Exercise J — No Data

The database exporter is down, yet a zero-filled panel displays `0` connections in green. State the consequences and how to display Unknown/stale instead.

### Exercise K — Security

A community dashboard contains data links to an external domain and requires an unapproved plugin. How should the team handle this before production import?

### Exercise L — UID Collision

A template dashboard JSON has a UID colliding with an existing internal dashboard. Why shouldn't you import with overwrite? When should you assign a new UID vs. keep the old UID?

### Exercise M — Multi-Environment

Lab uses `prom-lab` while prod uses `prom-prod`. Logical dashboards are identical. Explain how to manage dashboard UIDs and datasource mappings separately.

### Exercise N — Scorecard

A candidate scores 94/100, yet queries return another tenant's data and use an unapproved plugin. Should it be accepted? Explain Hard gates.

### Exercise O — Upgrade

A dashboard tested on an older version undergoes a Grafana/backend upgrade. Name at least six regression tests to run.

## 29. Final Acceptance Checklist

- [ ] Defined audience, questions, and operational decisions.
- [ ] Clear Must-have/Should-have/Nice-to-have lists.
- [ ] Recorded source, maintainer, revision, and license.
- [ ] Reviewed plugin IDs and installation policy.
- [ ] Recorded actual Grafana core and datasource plugin versions.
- [ ] Recorded metrics/logs/traces backend versions across the stack.
- [ ] Verified exporters/agents/SDKs exist in the environment.
- [ ] Verified must-have metric names in Explore.
- [ ] Distinguished counter/gauge/histogram/summary.
- [ ] Confirmed metric units and semantics.
- [ ] Checked `service`, `job`, `instance`, `region`, `route`, `status` labels.
- [ ] Updated variable queries to match real schema.
- [ ] Counters use `rate`/`increase` with right windows.
- [ ] Error ratio numerator/denominator share scope/grouping.
- [ ] Classic histogram p95 preserves `le` before `histogram_quantile`.
- [ ] Never averaged per-instance quantiles to compute aggregate percentiles.
- [ ] Never treated No data/stale as zero or Healthy.
- [ ] Panel titles, units, legends, and thresholds reflect actual queries.
- [ ] Datasource UIDs mapped to right environment/tenant.
- [ ] Loki/Tempo links tested with `service`/time/trace ID.
- [ ] Dashboard/data links do not point to external/unknown hosts.
- [ ] External plugins reviewed and approved.
- [ ] No API keys, tokens, or PII in JSON/URLs.
- [ ] Viewer RBAC and datasource permissions verified.
- [ ] Query cardinality, latency, and sample/series counts measured.
- [ ] Refresh interval and default time range sensible.
- [ ] Multi-value/All tested in Query Inspector.
- [ ] Transformations do not drop keys or misjoin data.
- [ ] Dashboard UID does not overwrite another object.
- [ ] Source of truth, owner, changelog, and local diff documented.
- [ ] Upstream update and rollback plan exist.
- [ ] Lab smoke tests passed with representative data.
- [ ] All Hard gates PASS before promotion.
- [ ] Accept/Adapt/Reject decision backed by evidence.

## 30. Key Takeaways

**A community dashboard is a reference design, not proof of compatibility.** Three questions must be answered independently: (1) Which exact operational need does it serve? (2) Are its required metrics, labels, exporters, and recording rules genuinely present with matching semantics? (3) Do your current Grafana, datasource plugins, and backends support those panels, queries, and links?

Before using, inspect JSON, reconcile metric schemas, verify versions and plugins, evaluate provenance/licensing/security, measure query cost, and test end-to-end in lab. After adapting, preserve internal UIDs for the same logical dashboard, record source revisions and owners, test variables/time/permissions/No data, and deploy with rollback. **A dashboard's value lies not in panel count or preview images, but in the accuracy of its answers and its ability to guide action during an incident.**