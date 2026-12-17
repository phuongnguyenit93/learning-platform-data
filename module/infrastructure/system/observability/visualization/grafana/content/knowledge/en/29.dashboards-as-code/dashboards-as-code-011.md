# Validating, Importing, and Ensuring Rollback Readiness Before Release

## 1. Why Does Dashboard-as-Code Need a Pre-Release Gate?

An SRE team stores Grafana dashboards as JSON in Git and deploys automatically. A pull request tweaking the "Checkout HTTP 5xx Ratio" panel changes just a few lines; CI confirms valid JSON; the pipeline reports deployment success. However:

- The PromQL expression switched from a **ratio** to **errors/second**, yet the unit stayed percentage.
- The JSON data source UID points to staging rather than production.
- Setting the `environment` variable to `All` mixes multiple environments.
- The link from Loki logs to Tempo traces still points to an old UID.
- The new version overwrote the same dashboard UID with no archived prior config for quick recovery.
- On-call responders with Viewer roles hit `Access denied`, while the pipeline account viewed everything cleanly.

Here, **valid JSON does not guarantee a usable dashboard**, and **successful import does not guarantee a safe release**. A sound dashboard-as-code workflow checks structure, query semantics, data sources, permissions, usability, and rollback paths.

This lesson belongs to the **Dashboards as Code** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze incidents. The focus here is **validating, importing, and ensuring rollback readiness before releasing** a code-managed dashboard.

> **Rule:** Only mark a dashboard release-ready when **the config passes validation**, **runs in the target environment**, **delivers accurate data and permissions to users**, and **can revert to a known-good state via a rehearsed workflow**.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **JSON parsing**, **schema checks**, **semantic checks**, and **live execution testing in Grafana**.
2. Identify key components of the dashboard model: `uid`, `title`, `schemaVersion`, `panels`, `targets`, `datasource`, `templating`, `fieldConfig`, `transformations`, and `links`.
3. Distinguish **dashboard JSON** from **file provisioning provider YAML** and separate alerting/data source provisioning resources.
4. Structure pre-import checks: syntax → structure → references → queries → permissions → display.
5. Select import methods (UI, API, or file provisioning) understanding impacts on UID, version, folder, and source of truth.
6. Test imports and run smoke tests in production-like staging across Prometheus, Loki, Tempo, and drilldown links.
7. Define **Go/No-Go criteria**, post-deploy checks, and halt/recovery paths.
8. Build rollback plans for file/API/provisioned dashboards without confusing JSON rollback with telemetry data rollback.
9. Test Viewer/Editor permissions, pipeline credentials, dashboard variables, tenant isolation, sharing, and exports.
10. Collect CI/release evidence and simulate a wrong-data-source-UID import incident.

## 2. Thinking of a Dashboard as a Deployable Artifact

A dashboard-as-code should be governed like a versioned operational component:

| Component | Verification Question | Example |
|---|---|---|
| **Source code** | Which copy is the source of truth? | JSON or IaC declaration in Git |
| **Artifact** | Does the imported file match what was reviewed? | Commit hash, checksum, build artifact |
| **Environment boundary** | Which UIDs/endpoints differ between staging and prod? | Data source UID, folder, tenant |
| **Semantics** | Does the panel answer the right question? | 5xx ratio, p95, requests/s |
| **Runtime** | Does Grafana load and execute live queries? | Error-free panels, working links |
| **Security** | Do recipients see only their permitted scope? | Viewer role, backend tenant |
| **Recoverability** | If it breaks, what do we revert to? | Last known good and rollback procedure |
| **Post-release observability** | Who spots and resolves regressions? | Owner, release log, alerts, runbooks |

No single CI tool automates every layer. JSON linting runs automatically; validating service SLIs or NOC usability may require human owners.

### 2.1. Verification Levels

| Level | Checks | Catches | Does Not Prove |
|---|---|---|---|
| **L0 – Syntax** | JSON / YAML parse | Missing commas, malformed strings | Grafana supports the schema |
| **L1 – Structure** | UID, panels, targets, fields | Missing fields, duplicate IDs | Queries execute and are right |
| **L2 – References** | Data source UIDs, library panels, plugins, links | Missing/unmapped IDs | Permissions and live data exist |
| **L3 – Semantics** | PromQL/LogQL/TraceQL, units, transforms | Rate vs. ratio, seconds vs. ms | Backend returns results |
| **L4 – Runtime** | Staging import, render, query, Explore | Broken panels, No data, plugin mismatch | Permissions fit every persona |
| **L5 – Operations & safety** | Viewer, negative scope, rollback, monitoring | Over-broad access, broken links, hard recovery | Zero future risks |

Run layers in increasing cost order. If JSON syntax fails, do not waste time importing to inspect the UI. Conversely, a pipeline stopping at L0/L1 is **insufficient** for critical dashboards.

### 2.2. Standard Change Flow

```mermaid
flowchart TD
    A[JSON / IaC change via pull request]
    B[Check syntax and target schema]
    C[Check UID, data sources, variables, links]
    D[Review query semantics and security]
    E[Import / provision in staging]
    F[Smoke test panels, links, roles]
    G{Release gate passed?}
    H[Block merge/deploy; fix PR]
    I[Back up running copy; lock rollback]
    J[Controlled production deploy]
    K[Post-deploy checks]
    L{Severe anomaly?}
    M[Roll back and verify recovery]
    N[Record release evidence, hand over]
    A --> B --> C --> D --> E --> F --> G
    G -->|No| H --> A
    G -->|Yes| I --> J --> K --> L
    L -->|Yes| M
    L -->|No| N
```

## 3. Understanding Grafana Configuration Types Properly

### 3.1. Dashboard JSON

Dashboard JSON defines the dashboard and panels: title, UID, queries, visualizations, field options, variables, links, layout, and metadata. **JSON exported from the exact Grafana version in use** is the best starting point for editing and committing to Git.

Different Grafana releases support **different dashboard models or schemas**, including newer layout/scene models and export shapes. Never drop JSON from one version into another assuming all fields preserve identical behavior.

### 3.2. Dashboard File Provisioning Provider YAML

In traditional **file provisioning**, a YAML file specifies providers/folders/paths for Grafana to load dashboard JSON files. That YAML file **does not contain full panel definitions**. Data source provisioning and alerting provisioning live in separate configs/resources.

### 3.3. API Payloads Are Not Identical to Raw JSON

Some legacy endpoints expect bodies wrapping the **dashboard object inside an envelope**, plus folder metadata and overwrite flags. Newer resource APIs across Grafana versions have distinct shapes and URL paths. Therefore:

- Do not send raw dashboard files blindly to any endpoint;
- Check **API version, request schema, auth, and permissions**;
- Use your organization's approved tooling/providers instead of mixing contracts;
- Inspect responses and saved state post-import;
- Never assume legacy endpoints and newer resource APIs share full feature parity.

### 3.4. One Artifact Does Not Contain the Whole System

Dashboard JSON **does not create** Prometheus/Loki/Tempo data sources, backend credentials, tenant isolation, recording rules, Grafana Alerting rules, plugins, or SSO roles. An imported dashboard can still fail because those dependencies are missing.

| Config | Role | Remember When Restoring |
|---|---|---|
| Dashboard definition | Panels/queries/layout/links | Re-import matching version |
| Data source provisioning | URL/auth/UID/source settings | Restore separately if UID/credentials broke |
| Alerting provisioning | Alert rules/contact points/policies | Not derived from dashboard JSON |
| Recording rules / metric pipeline | Defines pre-computed series/aggregations | Old dashboards may lack retired series |
| IAM/RBAC/SSO/gateway | Who can read/edit data | Importing JSON never fixes wrong permissions |
| Data retention | How long Prometheus/Loki/Tempo keep data | Rolling back dashboards never revives expired data |

## 4. Anatomy of an Illustrative Dashboard JSON

The example below is solely for **recognizing fields and relationships**, not a complete dashboard ready for direct import. Minimum fields, layout schemas, metadata, and data source plugin contracts must come from exports of your live Grafana version.

```json
{
  "uid": "checkout-sli-prod",
  "title": "Checkout - SLI - Production",
  "description": "Core metrics, links to logs and traces",
  "schemaVersion": 0,
  "version": 1,
  "tags": ["checkout", "sre", "production"],
  "timezone": "browser",
  "time": {
    "from": "now-1h",
    "to": "now"
  },
  "refresh": "1m",
  "templating": {
    "list": [
      {
        "name": "environment",
        "type": "custom",
        "query": "production,staging",
        "current": {
          "text": "production",
          "value": "production"
        }
      }
    ]
  },
  "panels": [
    {
      "id": 1,
      "type": "timeseries",
      "title": "What is the checkout HTTP 5xx ratio?",
      "datasource": {
        "type": "prometheus",
        "uid": "prometheus-prod"
      },
      "targets": [
        {
          "refId": "A",
          "expr": "sum(rate(http_requests_total{service=\"checkout\",status_code=~\"5..\"}[5m]))"
        }
      ],
      "fieldConfig": {
        "defaults": {
          "unit": "percent"
        }
      },
      "gridPos": {
        "h": 8,
        "w": 12,
        "x": 0,
        "y": 0
      }
    }
  ]
}
```

**Intentional semantic bug:** `expr` above returns only **HTTP 5xx requests/second**, whereas title and unit state **percentage ratio (%)**. This demonstrates how JSON parsing/syntax can pass while the panel conveys the wrong meaning. Furthermore, `schemaVersion: 0` and illustrative fields do not target any real Grafana version; never import this sample directly.

### 4.1. Keys to Audit

| Component | What to Verify |
|---|---|
| `uid` | Stable, non-colliding, matches intent |
| `title` | Discoverable, doesn't over-promise vs. query, no sensitive data |
| `schemaVersion` | Understood by target Grafana; never picked randomly |
| `version` | API/provider revision/concurrency field; not a Git commit |
| `panels[].id` | Identifies panel; no unexpected duplicates or conflicts |
| `type` | Visualization/plugin installed on target |
| `datasource` | Real UID/type, right environment/tenant |
| `targets` | Query expressions, `refId`, format, time semantics |
| `fieldConfig` | Units, thresholds, value mappings |
| `transformations` | Post-query frame/field modifications |
| `templating` | Variables, defaults, All/multi-value, interpolation |
| `links` / `dataLinks` | Dashboard/Explore URLs, variables, data source UIDs |
| `gridPos` or other layout | Version-compatible placement, no overlaps/clipping |
| `time` / `refresh` | Relative/absolute range and backend query load |
| `annotations` | Deploy/alert markers and associated data sources |

### 4.2. Verify Design Assumptions

Dashboard JSON is only the *representation*. Validate these assumptions independently:

- Is `0.04` a 0–1 ratio or 4% after multiplying by 100?
- Is `0.5` latency in seconds or milliseconds?
- Is `rate(...[5m])` requests/s or total requests over 5 minutes?
- Does `sum by(service)` preserve labels needed for legends?
- Does variable `environment` interpolate cleanly in both queries and links?
- Does a data link to Tempo pass the full trace ID?
- Can a Viewer in the target organization query that data source?

## 5. Gate L0: Syntax Checks Before Import

### 5.1. JSON Must Parse Cleanly

Simple typos still break pipelines:

- Missing/extra commas or braces;
- Unescaped `"` or backslashes inside strings;
- Comments inside standard JSON;
- Corrupted UTF-8 or stray characters;
- Trailing commas or invalid tokens;
- Treating an API response wrapper as raw dashboard JSON, or vice versa.

Where `jq` is installed:

```bash
jq empty checkout-dashboard.json
```

This only checks whether JSON parses; non-zero exit indicates parse/IO failure. It **does not validate Grafana schemas** or **prove PromQL is correct**.

### 5.2. Provider YAML Must Parse Too

YAML has different pitfalls from JSON: bad indentation, duplicate keys depending on parser, unquoted special characters, and unexpected boolean coercion. Use a **file-appropriate validator** and check provider schema after parsing.

### 5.3. Distinguish PASS Indicators

```text
JSON parse: PASS
Grafana schema check: NOT RUN
Datasource references: NOT RUN
Query semantics: NOT RUN
Staging import: NOT RUN
Viewer and links: NOT RUN

Overall release readiness: NOT READY
```

Never mark an entire release PASS from a single green linter line.

## 6. Gate L1: Structural and Version Compatibility Checks

### 6.1. Match the Target Version's Schema

Across Grafana upgrades, dashboard/visualization models evolve. Some fields stay for backward compatibility; others migrate or lose plugin support. Workflow:

1. Confirm target Grafana version and edition;
2. Choose version-matched dashboard JSON/export/schema mechanisms;
3. Export a reference dashboard from target to compare;
4. Run compatible schema linters or provider validation if available;
5. Check required fields, types, and ID formats;
6. Test import into version-matched staging;
7. Export/read back the Grafana-normalized version and inspect changes.

**Never fabricate `schemaVersion` just to pass a check.** This field belongs to the Grafana-managed model at the target; test actual migrations rather than guessing numbers.

### 6.2. Uniqueness and Reference Checks

| Check | Impact If Skipped |
|---|---|
| Dashboard UID collides across two purposes | Import may overwrite an unrelated dashboard |
| Unusual duplicate panel IDs | Dashboard links/alert associations break |
| Missing data source UID | Panel fails immediately on runtime query |
| Missing Library panel UID | Shared panel fails to render or mismatches |
| Visualization plugin missing/unsupported | Unknown panel error; data invisible |
| Dashboard links target old UID | On-call hits stale version or 404 |
| Undeclared variable name | Broken query interpolation / No data |
| Wrong dashboard tags/folder metadata | Hard to discover or wrong effective permissions |
| Annotation query uses old data source | Deploy/event markers vanish |
| Inconsistent timezone/time range | Incident timelines misread |

### 6.3. Structural Checks vs. Logic Checks

For instance, two targets sharing `refId="A"` in one panel create duplicate references or break expression chains depending on schema/plugin. Structural linters catch that. Yet a syntactically valid PromQL `expr` computing the wrong ratio still demands separate review.

### 6.4. Separate Config from Secrets

Never commit data source passwords, bearer tokens, API keys, client secrets, cookies, or customer details into dashboard JSON/provider YAML. Use secret managers, secure fields, deployment env injection, and approved identities. JSON passing syntax checks yet containing a secret is **ineligible for release**.

### 6.5. Keep Code Reviewable

- Format JSON consistently;
- Avoid diff noise from random metadata or export timestamps;
- Modify only intentional fields;
- Document change intent and risks in PRs;
- Never strip unknown fields blindly from exports;
- Scrutinize `uid`, data sources, permissions/deploy configs, thresholds, and links;
- Avoid bundling schema migrations + SLI edits + UID changes into one PR if separable.

## 7. Gate L2: Environment-Accurate Data Source Mapping and Dependencies

### 7.1. Data Source UID Is an Environment Contract

In a dashboard:

```json
{
  "datasource": {
    "type": "prometheus",
    "uid": "prometheus-prod"
  }
}
```

That UID only works if the target Grafana instance has it and users hold query permissions. A dashboard cloned from staging might still point to `prometheus-staging` despite a Production title. Verify:

- Data source exists with matching type/plugin and UID;
- Provisioned URL/backend/tenant really belong to the target environment;
- Required recording rules/metrics/labels exist;
- Grafana user/service account and Viewers hold access;
- Source credentials do not exceed intended scope;
- Queries and time ranges pull from the intended population.

### 7.2. Do Not Hardcode Sources in Multiple Places Unchecked

Data source UIDs can reside in:

- Panel-level `datasource` and target queries;
- Mixed data source targets;
- Template data source variables;
- Annotation queries;
- Panel links/data links and Explore URLs;
- Library panels or plugin configurations.

Replacing one `datasource.uid` near the top of a file rarely updates all references. Audit every reference in the target version's model.

### 7.3. Sample Reference Matrix

| Component | Stage UID | Prod UID | Must Test |
|---|---|---|---|
| Prometheus | `prometheus-stage` | `prometheus-prod` | Service labels, counters/histograms |
| Loki | `loki-stage` | `loki-prod` | Stream labels, tenant, derived fields |
| Tempo | `tempo-stage` | `tempo-prod` | Trace IDs, tenant, TraceQL |
| Dashboard UID | `checkout-sli-test` | `checkout-sli-prod` | Avoids overwriting unrelated resources |
| Folder | `SRE Test` | `SRE Production` | Real Viewer/Editor permissions |

Values are illustrative. Some teams keep identical data source UIDs across environments to minimize remapping. Either way, **verify UID → actual backend**, not merely string format.

### 7.4. Tenant Boundaries Do Not Live in Variables

Variable `environment=production` and selector `service="checkout"` are not security boundaries. If a data source credential reads other tenants, Viewers can query out-of-scope data via Explore or other dashboards. Import gates must include backend authorization tests with scoped test tenants per policy.

### 7.5. Alerting and Telemetry Sources Are Independent

Dashboards may show Alerting statuses/annotations and alert links. However, **importing a dashboard does not deploy Grafana alert rules, notification policies, or recording rules**. If a PR updates dashboards and alerts together, sequence release, backup, and rollback for each separately.

## 8. Gate L3: Checking Metrics Queries in Prometheus

### 8.1. Syntactically Valid PromQL Can Still Compute the Wrong Metric

Suppose a checkout dashboard answers three questions:

1. How many requests/second?
2. What percentage of requests return HTTP 5xx?
3. What is the p95 response latency?

These are three **different** calculations. `sum(rate(http_requests_total{status_code=~"5.."}[5m]))` returns a valid number—yet it is not an error ratio. Checking **panel title – query – unit – denominator – time window** is mandatory pre-import.

### 8.2. Request Rate per Second from a Counter

Example using hypothetical labels/metric:

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="production"
  }[5m])
)
```

This yields average **requests/second** over a sliding 5-minute window at each evaluation step. Never title it "Requests in 5 minutes" or set Unit to total request count. Switching to `increase(...[5m])` changes the question to **estimated request increase over 5 minutes**.

### 8.3. HTTP 5xx Ratio Requires Numerator and Denominator

```promql
100 *
sum(
  rate(http_requests_total{
    service="checkout",
    environment="production",
    status_code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    service="checkout",
    environment="production"
  }[5m])
)
```

Meaning:

- Numerator: HTTP 5xx/second rate;
- Denominator: total HTTP requests/second for the **same service/environment**;
- Multiply by 100: scales output to 0–100 percentage;
- Field unit must be **Percent (0–100)**;
- When traffic or denominator is zero, never blindly coerce to 0% "healthy."

If one service sees 100 errors / 10,000 requests (1%) and another sees 10 errors / 100 requests (10%), the true combined ratio is **110 / 10,100 ≈ 1.09%**, not the arithmetic mean 5.5%. With Multi-value or All variables, verify whether queries aggregate across or split by service and adjust titles accordingly.

### 8.4. p95 Latency from Classic Histograms

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="checkout",
      environment="production"
    }[5m])
  )
)
```

This example metric is a **classic histogram** with `le` buckets. Output from `_seconds_bucket` is in **seconds**. If the SLO allows 500 ms, the raw threshold is **0.5 s**; never set threshold `500` with unit `seconds`. You may multiply by 1000 for milliseconds while keeping query and field unit aligned.

When data sources/apps adopt **native histograms**, classic histogram queries do not automatically remain right. Inspect actual metric format, update queries to match your Prometheus version, and verify directly against the backend.

### 8.5. Checking Queries Across Data States

| Data State | Must Verify |
|---|---|
| Normal traffic | Rate/ratio/p95 fall within expected range |
| Zero traffic | Never reports "0 errors = healthy" when denominator is absent |
| Counter resets | Uses proper counter functions, not raw snapshot subtraction |
| Added or dropped labels | Query still selects matching scope |
| Multiple services selected | Volume-weighted aggregate vs. per-service comparison |
| Low histogram samples | Quantile reliability/resolution understood |
| Scrape/ingest lag | Recognizes No data/staleness vs. stale samples |
| Very long ranges | Rate interval/step doesn't hide critical spikes |

### 8.6. Do Not Confuse Data Source Tests with Permission Tests

A deployment service account can often query data with broad credentials, whereas on-call holds Viewer roles. Gates need two checks:

1. Query semantics pass against **verified test data**;
2. Representative users **can actually query** the same scope without accessing other tenants.

Passing only step 1 does not make the dashboard ready for handover.

## 9. Gate L3: Checking Logs in Loki

### 9.1. A Log Line Is Not Automatically a Request or Incident

Example searching checkout logs for `timeout`:

```logql
{service_name="checkout", environment="production"}
  |= "timeout"
```

This returns **matching log lines** over the selected window. It does not prove each line represents one timed-out request, nor guarantee log completeness if apps sample, drop, or rate-limit ingestion.

Counting log lines in a window:

```logql
sum(
  count_over_time(
    {service_name="checkout", environment="production"}
      |= "timeout" [5m]
  )
)
```

Accurate title: **"How many log lines contained `timeout` in 5 minutes?"** Never title it **"Request timeout ratio (%)"** without a request denominator.

### 9.2. Importing from Staging to Production

Verify:

- Are labels still `service_name` / `environment`?
- Did JSON/logfmt parsers or pipeline fields change?
- Are data source UID and Loki tenant right?
- Does LogQL filter streams tightly to avoid broad scans?
- Are time ranges and retention sufficient to yield data?
- Do verified test log samples exist for smoke tests?
- Do data links from log `trace_id` fields to Tempo still work?
- Does the Logs panel accidentally expose tokens/PII on wallboards?

### 9.3. Loki No Data Differs from Permission Errors

Zero log lines in a window does not mean data source permissions broke. Conversely, gateway 401/403 responses do not mean "the service logged nothing." Gates must log **error messages, query context, test timestamps, and real identities**—never "fix" auth bugs by widening access indiscriminately.

## 10. Gate L3: Checking Traces in Tempo

### 10.1. TraceQL and Data Semantics

Example TraceQL:

```traceql
{ resource.service.name = "checkout" }
```

This finds traces containing spans from that service—**it does not automatically filter for error traces or slow durations**. A single request's trace waterfall shows spans within that execution, not the service's overall p95 latency.

### 10.2. Key Checks

| Area | Question to Answer |
|---|---|
| Data source | Are target Tempo UID/type/endpoint/tenant accurate? |
| Data | Does a valid test trace ID exist within retention and scope? |
| Query | Do TraceQL/attributes match instrumentation? |
| Correlation | Do log `trace_id` / exemplars open the right trace? |
| Time | Do timestamps/timezones/clock skew/ingest delay interfere? |
| Sampling | Are missing traces caused by permissions or sampling/ingest? |
| Permissions | Are Viewers/on-call allowed to inspect required attributes? |
| Security | Do span attributes expose secrets/PII? |

### 10.3. Test Data Links as an End-to-End Flow

```mermaid
flowchart LR
    A[Prometheus panel<br/>5xx/p95]
    B[Explore Loki<br/>Right service + time logs]
    C[Explore Tempo<br/>Full Trace ID]
    D[Runbook<br/>Verification steps]
    A -->|Metrics to logs| B
    B -->|Derived field / link| C
    C --> D
```

Do not inspect only the generated URL string—**open the link using a Viewer/on-call account** and verify target data source and time/tenant context. Query Inspector/Explore rights may differ from dashboard view rights.

### 10.4. Source UID Embedded in Links

When cloning dashboards, Explore links can carry data source UIDs inside URL state. Switching a panel from staging Tempo to production without updating its data link leaves on-call opening staging. Build links using Grafana-version-supported mechanisms, **test encoded URLs**, and never assume all versions share query parameters.

## 11. Gate L3: Variables, Transformations, and Rendering

### 11.1. Do Not Let Default Variables Mask Bugs

Suppose a dashboard has `service` and `environment` variables. The author only tests `checkout` + `production`, while users pick `All` or `staging` and get wrong results.

```promql
sum by (service) (
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
```

For multi-value variables, regex interpolation works with PromQL `=~` where appropriate. Test:

1. Single, Multi-value, and All;
2. All value: selects all valid options or an overly broad regex?
3. Does the query retain `service` for legends, or did `sum` drop it?
4. Do dashboard/panel titles clarify scope when multiple values are selected?
5. Are values with special characters escaped cleanly for the data source?
6. Do staging/production variants share matching variable names?
7. Does the backend enforce tenant isolation (variables are not ACLs)?

### 11.2. Transformations Can Alter Results Post-Query

Valid queries can still display wrong outputs after flawed transformations:

- `Reduce Last` labeled "Max in 24 hours";
- Join by field mismatching non-unique service names;
- Filter fields dropping numerator or denominator;
- Merge/group hiding No data series;
- Value mappings turning No data into `0 OK`;
- Percent unit doubling a 100× factor;
- Sort/Limit cutting off the hardest-hit service.

When reviewing JSON diffs, **read `transformations` and `fieldConfig`**, not just `targets[].expr`.

### 11.3. Test the UI in Target Environments

| Visualization | What to Test |
|---|---|
| Stat/Gauge | Units, thresholds, No data, value mappings, latest value |
| Time series | Time axis, legends, step, series count, thresholds |
| Table | Columns, sorting, pagination/limits, data links, PII |
| Logs | Long lines, labels, timestamps, loading, redaction |
| Trace view | Span tree/waterfall, links, permissions |
| Library panel | Source UID, shared panel version, impact on sibling dashboards |
| Mobile/NOC | Titles, units, status, refresh, readability at distance |

A "200 OK" from an import API never replaces live rendering/smoke tests.

## 12. Automated Linting and Static Checks

### 12.1. Pick Checks Matched to Certainty

Pipelines can statically verify:

- JSON syntax and formatting;
- Modified files stay within allowed scope;
- Non-empty dashboard `uid`/`title`;
- Target-version schema compliance using reliable validators;
- Plugin types on allowlists;
- Valid data source UIDs per environment manifest;
- Zero secrets or token-bearing URLs;
- No abnormal duplicate panel IDs/`refId`s within scope;
- No hardcoded staging links in production artifacts;
- Owner review triggered for threshold/unit/query diffs.

Regex alone cannot prove PromQL/TraceQL semantic correctness. Run query tests against live test data sources or approved fixtures.

### 12.2. Minimal Structural Check with jq

Illustrative command suited **only to raw dashboard model JSON with those keys**:

```bash
jq -e '
  ((.uid | type) == "string") and
  ((.uid | length) > 0) and
  ((.title | type) == "string") and
  ((.title | length) > 0) and
  (.panels | type == "array")
' checkout-dashboard.json
```

This checks only a slice of structure. For API wrappers, newer schemas, nested rows, or V2 layouts, adapt validators to the exact shape; this alone misses nested panel details.

### 12.3. Allowlist Checks for UIDs, Sources, and Folders

Do not trust filenames like `checkout-dashboard.json` alone. Inspect UID **inside** the file and target folder at import time. Across environments, maintain a manifest (outside the dashboard model) mapping expected UIDs/folders/data sources and assert artifacts match.

Illustrative **governance manifest example—not a Grafana schema**:

```yaml
artifact: checkout-dashboard.json
environment: production
dashboard_uid: checkout-sli-prod
folder_uid: sre-prod
grafana_target_version: "<fill-real-deployed-version>"
allowed_datasource_uids:
  - prometheus-prod
  - loki-prod
  - tempo-prod
review_required_for:
  - query_semantics
  - thresholds
  - tenant_scope
  - dashboard_uid_changes
rollback_source: "last-known-good release artifact"
```

Keep secrets and tenant credentials out of manifests. Where environment variables are needed, use approved template/generator steps and retain the **rendered artifact** for testing.

### 12.4. Secret Scanning and URL Inspection

Simple pattern matching flags suspects yet never catches every secret:

```text
Items requiring review if spotted in diff:
  - Authorization / bearer token
  - apiKey / password / secret
  - datasource URL containing user:password@
  - links containing session IDs or customer tokens
  - raw SQL/LogQL containing customer data
```

Combine organizational pipeline secret scanners with manual review. Best defense: **never commit secrets initially**, since Git history retains them even after follow-up deletions.

### 12.5. "Linter PASS" Is Not "Release PASS"

Pipeline report summary:

| Check | What PASS Means |
|---|---|
| JSON parse | File is syntactically valid |
| Schema | Matches chosen validator |
| Datasource refs | UIDs match manifest/checks |
| Security scan | No scanned secret patterns found |
| Semantic review | Owner signed off queries/units |
| Staging import | Target Grafana accepted definition |
| Viewer smoke | Required workflows work live |
| Rollback rehearsal | Recovery path verified |

PASS in row one never implies PASS in rows below.

## 13. Importing Dashboards: Intents, UIDs, and Update Behavior

### 13.1. Create-New vs. Update-Existing Imports

Before every import, answer:

1. Is this a **new** dashboard or updating an existing one?
2. Does that dashboard UID already exist at the target?
3. Must existing URLs/bookmarks and alert/runbook links remain intact?
4. Is the destination folder right with proper viewer permissions?
5. Could another dashboard unexpectedly hold this UID?
6. Who/what holds write authority: UI, API, provisioner, or IaC?
7. If overwriting, are the prior known-good version and rollback plan saved?

**UIDs are more than technical strings**: changing UIDs carelessly breaks links, annotations, alert associations, and bookmarks. Yet reusing an existing UID when replacing Checkout with Payment confuses users. Decide based on continuity of purpose.

### 13.2. Do Not Confuse Grafana `version` with Git Commits

`version` in dashboard models/APIs can participate in Grafana's revision/concurrency checks depending on import method. Git commit hashes identify source artifacts. **They are different concepts.**

If an API enforces version checks or returns a conflict, never auto-bump numbers to force overwrites; inspect for out-of-band edits or active UI work. Align with the source of truth first.

### 13.3. Read Back State Post-Import

An API/CLI/provider returning success confirms only that transport succeeded. Next, verify:

- Reopen the dashboard UID on the target;
- Confirm folder and title;
- Confirm the saved artifact/diff matches;
- Render panels and inspect for errors;
- Check dashboard version or response metadata per API;
- Test Variables, links, and viewer roles;
- Confirm provisioning will not overwrite it on the next sync cycle.

### 13.4. Preparing Staging

Ideal staging includes:

- Grafana and plugin versions matching production;
- Equivalent schemas/data source types using test credentials and test tenants;
- Known synthetic test metrics/logs/traces;
- Clear folder/dashboard UID mappings preventing collisions with production;
- Representative RBAC/SSO roles;
- Cleanup/rollback procedures for test artifacts.

Copying sensitive production data is unnecessary. Use test fixtures or synthetic telemetry safely.

### 13.5. UI Import Is for Exploration, Not Replacing Pipelines

UI import/paste/upload works well for rapid checks depending on version and rights. For code-managed dashboards:

- Verify the target environment before acting;
- Never overwrite UIDs unexpectedly;
- Record data source mappings chosen during import;
- Export/read back to compare against source artifacts if needed;
- Never let UI-modified versions become a shadow source of truth outside Git.

The UI may normalize/modify fields on import. Compare the saved copy, not just the input file.

### 13.6. API Import Contracts Vary by Version

Legacy workflows typically wrap payloads like:

```json
{
  "dashboard": {
    "uid": "checkout-sli-prod",
    "title": "Checkout - SLI - Production"
  },
  "folderUid": "sre-prod",
  "overwrite": false
}
```

This **wrapper recognition sample** is not a complete dashboard payload and must not be imported to production. Newer APIs alter URLs/namespaces/resource metadata/schemas. For live automation, follow the exact version's endpoint/provider contract and check:

- Least-privilege tokens/service accounts;
- Proper TLS/certificates;
- Method/URL/payload/content type;
- Error codes (auth/conflict/validation);
- Response UID/URL/version;
- Idempotency and create/update behavior;
- Stored artifact matches reviewed input.

Never put real tokens or `-k` (insecure TLS bypass) into release instructions.

## 14. File Provisioning: What Happens After Grafana Reads YAML?

### 14.1. Minimal Illustrative Provider Config

A traditional provisioning config file looks like:

```yaml
apiVersion: 1

providers:
  - name: sre-dashboards
    orgId: 1
    folder: SRE
    type: file
    disableDeletion: true
    updateIntervalSeconds: 30
    allowUiUpdates: false
    options:
      path: /var/lib/grafana/dashboards
```

This illustrates a **Grafana file provisioning provider config**, not lesson metadata YAML and not the dashboard JSON files inside `path`. Folder names, paths, orgs, option support, and file-checking mechanics must be verified against your target Grafana version.

### 14.2. Fields Impacting Releases

| Field | Workflow Meaning | Risks to Verify |
|---|---|---|
| `apiVersion` | Provisioning provider config version | Not dashboard JSON `schemaVersion` |
| `providers[].name` | Provider name | Collisions/renames affecting managed resources |
| `orgId` | Target organization | Avoid targeting wrong org |
| `folder` or folder UID per config | Dashboard group | Folder permissions, stable name/UID |
| `type: file` | File-backed dashboard source | Distinct from manual API import |
| `options.path` | Watched JSON directory | Real mount/path inside container |
| `updateIntervalSeconds` | Polling/watch interval per version | Convergence time and file-watch/polling |
| `allowUiUpdates` | Allows/blocks UI edits on provisioned dashboards | UI edits do not automatically write back to source |
| `disableDeletion` | Behavior if provisioned files vanish | Accidental deletes vs. orphaned dashboards |

**Examine `disableDeletion` closely:** in traditional file provisioning, deleting a source JSON file can cause Grafana to delete the matching dashboard when deletion is enabled; disabling deletion preserves it. Thus, **deleting a file is not a harmless refactor**, and **reverting a file may not restore everything if resources were deleted**.

### 14.3. Impact of `allowUiUpdates`

For file-provisioned dashboards, even when UI edits/saves are allowed, changes save only to Grafana's DB—**not back to the source file**—and future provider syncs can overwrite them. Never treat UI hotfixes as official releases without porting edits into source of truth.

Workflow:

1. Contact owner when a dashboard bug is spotted;
2. Open a PR fixing source JSON/provisioning;
3. Review and test in staging;
4. Sync provider to target;
5. Verify the loaded dashboard;
6. Re-verify after a sync interval to ensure nothing unexpectedly reverted.

### 14.4. Container Environments and Paths

A path valid on a developer laptop may **not exist inside the Grafana container**. Check:

- Volume mounts and read permissions;
- Encoding and filenames;
- Folder hierarchy/version options;
- Exact paths seen by Grafana;
- Provisioning logs/statuses;
- File update timing inside images/bind mounts;
- Whether file swaps trigger watch/poll events cleanly.

Never equate "file exists in Git" with "provider loaded the file at runtime."

### 14.5. Automated Deploy Does Not Mean New Config Took Effect

A CI job may succeed after copying a file while Grafana ignores or rejects it due to schema/UID conflicts. Release gates must verify **live dashboards display expected UIDs, titles, panel queries, and content** after the expected convergence window.

## 15. Deployment Methods and Rollback Differences

| Method | Typical Source of Truth | Deploy Mechanism | Rollback Risks |
|---|---|---|---|
| **UI import/save** | Dashboard in Grafana DB unless overwritten | Import via UI | No reliable artifact history unless exported |
| **Dashboard API** | Git artifact + pipeline per policy | API create/update | Version conflicts, overwrites, folder/UID drift |
| **File provisioning** | Git JSON/YAML + mounted files | Sync files; Grafana reads provider | Sync lag, delete settings, UI drift, plugin/schema shifts |
| **Terraform/IaC** | Git declarations + tool state | Plan/apply per provider | Drift, state/remote divergence, permission shifts |
| **Git Sync or custom workflows** | Configured repository/branch | Version-specific sync | Conflicts, sync state, feature availability |

This is a general model. **Never assume all Grafana versions support every method** or share identical API contracts. Pick one approved source of truth and release workflow, avoiding two controllers overwriting the same dashboard.

### 15.1. Using Terraform

- Inspect plans for creates/updates/deletes;
- Check provider version and target Grafana compatibility;
- Never treat Terraform state as a complete data backup;
- On rollback, revert declarations and run plan/apply per policy;
- If UI drift exists, inspect carefully before applying;
- Never run destructive applies in production just to fix one panel unit.

### 15.2. Using APIs

- Choose create/update actions deliberately;
- Enforce version/concurrency guards where supported;
- Verify target UID/folder;
- Use least-privilege credentials;
- Log responses and read back saved state;
- Never pass `overwrite=true` unconditionally for all artifacts;
- On rollback, resubmit a **verified artifact** via the current version's contract rather than hand-patching random fields.

### 15.3. Using File Providers

- Source is repo JSON/YAML and mounted paths;
- Account for update intervals/convergence;
- Never rely on uncommitted UI edits;
- Check `disableDeletion` before removing files;
- On rollback, restore last-known-good files and verify Grafana synced;
- If old files fail on an upgraded Grafana, prepare a schema migration plan.

## 16. Testing Staging Imports with Realistic Scenarios

### 16.1. Pre-Import Staging Setup

Staging needs:

1. Authorized test instance/organization;
2. Grafana + plugin versions close to production;
3. Explicit test data source UID mappings;
4. Synthetic metrics/logs/traces with known expected values;
5. Editor account for test imports and Viewer account for smoke tests;
6. Separate test folders isolated from critical dashboards;
7. Staging backup/rollback paths;
8. Written query/render/permission test criteria.

### 16.2. Testing Import Semantics

To test **dashboard updates**, start with a test dashboard holding the same UID in **staging** and import the new version. To test **creation**, use a fresh UID and verify nothing else is overwritten. Never test overwrite behavior using a live production dashboard UID.

### 16.3. Post-Import Checklist

| Check | Expectation |
|---|---|
| API/provider/UI result | Succeeded per chosen method |
| Dashboard UID/title | Matches artifact; no unintended duplicates |
| Folder/organization | Right scope; appropriate Viewer access |
| Data sources | UIDs exist, targeting right test backend/tenant |
| PromQL | Counters/rates/ratios/p95 accurate |
| Loki | Log labels and test streams valid |
| Tempo | Test trace shows valid ID and span details |
| Variables | Single/Multi/All and defaults accurate |
| Transformations | Data frame/field/aggregations accurate |
| Units/thresholds | Seconds–ms, percent 0–1/0–100 aligned |
| Layout | Desktop/mobile/NOC free of truncation |
| Data links | Preserve Explore/URLs/time ranges |
| Security | Viewer/negative scope tests pass |
| Provisioning | Not overwritten on next sync cycle |

### 16.4. Example of a Missed Import Bug

Staging JSON contains `datasource.uid="loki-stage"`. Imported into production, Prometheus panels work while the Logs panel fails access. The pipeline reports "success" because the dashboard model saved cleanly.

**Right diagnosis:** Inspect Grafana data source references and Loki source roles/scopes in the target environment. Never promote Viewers to Admin, make data links public, or claim no logs exist merely because panels show No data.

### 16.5. Verifying Across Sync Intervals

With file provisioning or Git sync, wait through the **system's real apply window** post-import and verify runtime state. Never promise a fixed universal second count across all providers; measure and document your environment's real convergence time in runbooks.

## 17. Smoke Testing Along User Journeys

### 17.1. Two Test Identities Required

An **importer/service account** authorized to write dashboards does not represent daily **Viewers/on-call**. After staging import passes:

1. Use the deploy identity to verify the artifact saved;
2. Switch to a test Viewer matching real recipients;
3. Open the dashboard via direct URL;
4. Test core panels, variables, and data links;
5. Run negative checks: Viewers cannot modify sources or out-of-scope dashboards;
6. If testing an Editor persona, test saving inside an authorized test folder;
7. Record results per identity separately.

### 17.2. Full Investigation Flow

```mermaid
flowchart LR
    A[Viewer opens Checkout dashboard]
    B[Prometheus: 5xx and p95 accurate]
    C[Select environment/service]
    D[Loki Explore: scoped logs appear]
    E[Tempo: trace opens by trace ID]
    F[Return to dashboard / runbook]
    A --> B --> C --> D --> E --> F
```

Multi-step flows require every step to PASS. If Loki lacks test data for a mandatory feature, record NOT TESTED/BLOCKED rather than marking the entire dashboard PASS.

### 17.3. Safe Negative Tests

Use only approved test subjects:

- Viewer cannot save changes to the current dashboard;
- Viewer cannot edit data source credentials;
- Cannot open restricted test folders;
- Cannot query data belonging to another test tenant;
- Cannot view raw logs/PII when restricted to aggregate summaries;
- Cannot abuse URL variables/Explore to escape backend data scope.

If no authorized test tenant exists, document the gap and request one from owner/security. Never query unauthorized data yourself "to prove" a negative test.

### 17.4. Record Test Statuses Explicitly

| Result | Meaning |
|---|---|
| **PASS** | Executed; observation matched expectation |
| **FAIL** | Executed; observation diverged from expectation |
| **BLOCKED** | Prerequisites unmet; unable to run |
| **NOT TESTED** | Not executed; no evidence |
| **N/A** | Not applicable, with documented reason |

"Saw no errors" is never sufficient to replace an actual PASS verification.

## 18. Planning Rollback Before Clicking Deploy

### 18.1. Definition of Rollback

**Dashboard rollback** restores a known-good configuration/display state for the same purpose and scope when a new release misbehaves. It may involve:

- Restoring prior JSON for the exact UID/folder;
- Restoring data source mappings/permissions changed in the same batch;
- Restoring data links, variables, visualizations, and thresholds;
- Confirming the dashboard works against current live data;
- Checking consumers such as NOC playlists, runbooks, and alert links.

Dashboard rollback **does not mean** rolling back application deployments, data source migrations, or reviving expired Prometheus/Loki/Tempo data.

### 18.2. Pre-Release Questions to Answer

1. Which commit/release artifact is **last known good**?
2. Does it have a checksum/tag and verified timestamp?
3. Is it compatible with current Grafana/plugin/data source schemas?
4. Are dashboard UID and folder preserved?
5. Are we deploying via API, file provisioning, or IaC?
6. Who holds rollback execution and approval authority?
7. What is the detection window and rollback trigger threshold?
8. If source metrics changed, can the older version still query them?
9. Do dependencies (data sources, alert rules, library panels) need separate rollback?
10. Has the recovery path been rehearsed in staging before production?

### 18.3. Rollback Action Matrix by Deployment Method

| Deployment | Rollback Action | Verification |
|---|---|---|
| API | Re-import/update last-known-good via right endpoint/contract, handling version conflicts deliberately | UID, folder, queries/render/readback |
| File provisioning | Revert Git/artifact, sync mounted JSON/YAML, wait for Grafana read | Runtime displays old version; deletion behavior clear |
| Terraform/IaC | Revert desired config, review plan, apply cleanly | State/remote dashboard align; no unintended destroys |
| UI-managed | Restore version/history if supported **or** import saved backup | Not overwritten by provisioners; links/permissions intact |
| Git Sync/other | Revert at source of truth; wait for sync per active mechanism | Commit/UID/revision and live runtime match |

Never apply one generic "undo" across all methods. **Rollback paths must match the active deployment method**, or another controller may overwrite your recovery.

### 18.4. Keep More Than Old JSON Files

Recovery plans should record:

- Target Grafana and plugin versions;
- Data source UIDs and mappings;
- Folder/organization/permissions;
- Input variables/provisioning options;
- Any schema migration and data source compatibility notes;
- Alert associations/links/library panels;
- Owners, runbooks, and secret-managed credential references;
- Evidence that the prior version ran cleanly.

If Prometheus switched from classic to native histograms in the same release, rolling back old JSON querying `_bucket` may still show No data. Plan **compatible component rollbacks** or retain recording rules/bridge metrics during transitions.

### 18.5. Failure Signals and Trigger Conditions

Example internal rollback triggers:

- Critical dashboard returns 404/500 or misses essential SLI panels;
- HTTP 5xx ratio/p95 semantics broke post-release;
- Data sources or Viewer permissions broke;
- Mandatory Loki/Tempo data links fail on-call flows;
- New release paints No data as "healthy";
- Import overwrote an unrelated dashboard UID;
- Backend query cost spikes past approved budgets;
- Out-of-scope data or PII exposure discovered.

For sensitive data leaks, prioritize **containment/revocation per security policy**; configuration rollback assists recovery without substituting for a security incident review.

### 18.6. Rollback Decision Graph

```mermaid
flowchart TD
    A[New dashboard released]
    B[Smoke test + monitor]
    C{Broken SLI, missing rights, or data leak?}
    D[Continue ops; log evidence]
    E[Contain/restrict if security risk]
    F{Last known good still compatible?}
    G[Restore artifact and needed dependencies]
    H[Build approved hotfix]
    I[Viewer re-verifies panels/links/permissions]
    J[Close release incident and record root cause]
    A --> B --> C
    C -->|No| D
    C -->|Yes| E --> F
    F -->|Yes| G --> I
    F -->|No| H --> I
    I --> J
```

### 18.7. Staging Rollback Rehearsal

1. Import test dashboard version A (last known good).
2. Save checksums/UIDs/queries/reference snapshots.
3. Import version B containing a **controlled fault** in staging—e.g., a nonexistent test data source UID.
4. Confirm smoke tests catch the fault.
5. Execute the exact rollback matching your deploy method.
6. Reopen the dashboard and confirm A returns after the sync window.
7. Verify Viewer access, variables, links, and source UIDs.
8. Record recovery duration and any manual steps.
9. Never run destructive drills in production or corrupt live data.

Testing rollback on a standalone JSON file without re-importing to a target **does not prove your runbook works**.

## 19. Controlled Release Schedule and Preflight Checklist

### 19.1. Before Release Day

| Task | Evidence | Typical Sign-Off |
|---|---|---|
| PR reviewed | Commit/diff, owner approval | Dashboard maintainer + SLI owner |
| Syntax/schema PASS | Lint and version check report | CI / platform |
| Query semantics PASS | Sample query results, unit/SLO review | Service/SLI owner |
| Data source refs PASS | UID mapping and tenant check | Telemetry owner |
| Security PASS | Viewer/negative scope tests | Data/security owner |
| Staging import PASS | Dashboard UID and runtime readback | Maintainer |
| Drilldown PASS | Prometheus→Loki→Tempo test | On-call representative |
| Performance PASS | Query latency, panels/refresh | Platform |
| Rollback ready | Last-known-good + rehearsal evidence | Release owner |
| Change window | Notice and active on-call | On-call/incident process |

If a critical check has not run, the status is **not ready**, never "tentatively PASS because CI is green."

### 19.2. During Release

- Confirm target instance/organization/environment;
- Record commit/artifact being deployed;
- Capture backup/revision per runbook;
- Verify temporary deploy permissions are granted;
- Import/provision via the single source-of-truth pipeline;
- Check responses/logs and perform runtime readback;
- Watch provider convergence window if updates are asynchronous;
- Make no unrecorded manual UI tweaks outside incident tickets.

### 19.3. Post-Release

1. Open the dashboard using links used by on-call;
2. Verify UID/folder/title did not shift unexpectedly;
3. Cross-check known SLI values;
4. Test logs/traces links and Viewer role;
5. Inspect No data, refresh, and data source error states;
6. Check linked NOC playlists/runbooks/alert links;
7. Monitor backend query load and browser rendering on high-traffic dashboards;
8. Record PASS/ROLLBACK with approvers and ticket.

### 19.4. Post-Rollback Postmortem

Whenever a rollback occurs, record:

- Which flaw bypassed the gate;
- Who caught it (CI, Viewer, Alerting, or operator);
- Which version was deployed vs. restored;
- User impact and duration;
- Whether extra dependencies needed rollback;
- Which new test prevents recurrence;
- Who confirmed return to trustworthy state.

## 20. Managing Risks Around Dashboards, Alerting, and Operations

### 20.1. Panel Thresholds Differ from Alert Rules

A Time series turning red at 500 ms **does not create a Grafana alert rule**. Dashboard-as-code JSON exports may hold alert-linked metadata/annotations, yet alert rule provisioning normally follows an independent lifecycle.

When changing UIDs/panel IDs, check:

- Do alert rules carry `dashboardUid`, `panelId`, or matching links?
- Do notification/runbook links still open the right dashboard/panel?
- Do annotation queries/alert states still display accurately?
- If a dashboard is deleted, will alert rules keep firing?
- Does Alertmanager/Grafana Alerting change outside this pipeline?

**Never assume deleting a dashboard deletes all alerts** or preserves all associations. Check behavior per resource type on your active Grafana version.

### 20.2. Library Panels and Sibling Dashboards

One library panel can be referenced by many dashboards. Importing/editing/deleting a library element ripples widely beyond the current PR's dashboard file. Build a dependency list pre-release; during rollback, verify library panel versions and consumers.

### 20.3. Playlists/NOCs and Public/External Links

Dashboards running on NOC wallboards auto-refresh continuously; a panel falsely painting No data green carries immediate operational risk. Where public/external sharing is enabled by policy, query changes can expose unintended data. Review:

- Is the dashboard inside a playlist/kiosk?
- Are freshness, No data, and labels/units legible from a distance?
- Do public/external shares, snapshots, or exports need review?
- Do recipients hold appropriate data source query rights?
- Never substitute nice screenshots for positive/negative permission tests.

### 20.4. Never Turn Rollback into Security Bypass

During emergencies, never put Admin tokens in URLs, disable TLS checks, enable anonymous access, or strip tenant isolation "just to get dashboards back fast." If break-glass access is required, follow approved, audited, time-boxed, and revoked procedures.

## 21. End-to-End Scenario: Releasing Checkout SLI Dashboard v2

### 21.1. Hypothetical Context

The Checkout team wants to upgrade their on-call dashboard:

- **v1** runs stably at UID `checkout-sli-prod` inside folder `SRE Production`;
- Production data sources have UIDs `prometheus-prod`, `loki-prod`, and `tempo-prod`;
- Dashboard uses `service`, `environment` variables and links to Explore;
- **v2** adds p95 latency and top erroring routes;
- Pipeline uses **Git + file provisioning** (assumed for case study);
- Night-shift responders hold Viewer roles only.

The v2 PR intentionally plants three bugs for a **staging exercise**:

1. The 5xx panel runs `rate(5xx)` while titled "Error ratio (%)".
2. Logs data link targets `loki-staging` instead of `loki-prod`.
3. The p95 panel returns seconds while threshold compares against `500` unconverted.

All metrics, UIDs, and folders here are **illustrative data**, not real endpoints or organizational configs.

### 21.2. Outcome at Each Verification Gate

| Gate | If Only That Gate Ran | Remaining Risks |
|---|---|---|
| L0 JSON parse | PASS | All three bugs survive |
| L1 schema | May PASS | Valid structure yet broken queries/thresholds |
| L2 reference | FAIL if UID allowlist catches `loki-staging` | Two semantic bugs survive |
| L3 semantics | FAIL on 5xx rate and p95 threshold | Needs SLI owner review |
| L4 staging import | Prometheus panel renders; staging link wrong | Rendering doesn't mean right scope |
| L5 Viewer/security | Viewer may lack Loki rights or read wrong source | Needs positive + negative tests |

**Conclusion:** Block the release during review. Never use `overwrite` or repeated re-imports to mask these issues.

### 21.3. Proper Fixes for v2

1. Keep UID `checkout-sli-prod` since v2 serves the same dashboard and existing links must survive.
2. Fix 5xx ratio to `100 × rate(5xx)/rate(all)` over matching service/environment.
3. Set unit to Percent (0–100) matching the calculation.
4. Set p95 threshold to **0.5 seconds** or scale the query to ms alongside threshold 500.
5. Fix Loki data source/link to production mapping instead of copying staging URLs.
6. Test variables, labels, All/multi-value.
7. Test every panel in staging against known expected outputs.
8. Verify Viewers open Logs/Traces in the right tenant and remain blocked from out-of-scope sources.
9. Confirm v1 artifact is archived with a rehearsed recovery path.
10. Deploy only after gates and approvers PASS.

### 21.4. Simulating a Post-Release Incident

Suppose v2 passes staging yet hits a `route` label discrepancy in production. The "Top routes by 5xx" panel stays blank:

- If this is a **secondary panel**, the owner can ship an approved pipeline hotfix while keeping core SLI panels trustworthy.
- If the bug corrupts the **main 5xx panel** or paints No data green/healthy, stop trusting the new display and trigger controlled rollback.
- If v1 is no longer compatible with updated metrics, importing v1 will not fix it; either restore metric compatibility or ship and test the corrected query before handing back to on-call.

**Lesson:** "Rollback" only works toward a **known-good and still-compatible state**, not blindly restoring old files.

## 22. Common Troubleshooting Matrix

| Symptom | Possible Cause | Must Verify |
|---|---|---|
| JSON parse fail | Broken syntax/encoding | Linter, escaping, file encoding |
| JSON parse PASS yet import fails | Schema/version/plugin mismatch | Grafana version, right model/API wrapper |
| Import overwrites wrong dashboard | UID collision/wrong target | UID, folder, overwrite flags |
| Dashboard lands in strange folder | Wrong import folder UID/provider setting | Folder/org mapping |
| Panel "Datasource not found" | Wrong source UID | Data source UID/type, provisioning |
| Prometheus No data | Wrong metrics/labels/range/tenant | Query Inspector, target data |
| Loki logs empty | Wrong selector/retention/ingest/tenant | Test log marker, time range |
| Tempo trace 404 | Wrong trace ID/tenant/retention/sampling | Test valid in-scope trace |
| HTTP 401/403 | Auth/RBAC/data source/gateway | Identity, grants, source response |
| 5xx panel too low | Mismatched numerator/denominator or traffic | Check SLI and request volume |
| Wrong p95 threshold | Raw seconds vs. ms threshold | Query units and unit/threshold settings |
| Variable All broadens query | Unintended regex/multi-value behavior | Interpolation, backend scope |
| Panel missing post-import | Plugin/viz/schema/row layout | Plugin version, render errors |
| Data link opens staging | Hardcoded staging link/source UID | Explore URL and data source mapping |
| Git JSON differs from UI | UI drift or Grafana migration | Source of truth and readback diff |
| UI hotfix vanishes | Provider sync overwrote | `allowUiUpdates` and source file |
| File deleted yet dashboard stays | Provider deletion settings | `disableDeletion` and deploy state |
| File deleted, dashboard vanished | Provider permits deletion | Last known good, restore UID |
| API version conflict | Out-of-band dashboard edit | Revision/concurrency and source of truth |
| Rollback leaves No data | Metrics/data sources changed in same release | Dependencies/compatibility |
| Alert link broken | New UID/panelId | Alert associations and runbook links |
| Viewer cannot open logs | Missing data source/tenant rights | Positive tests as Viewer |
| NOC browser freezes | Too many panels, fast refresh/cardinality | Query load/series/step |
| "Green" with no data | Bad value mapping/calculations | No data, staleness, traffic |

### 22.1. Separating Artifact, Environment, and Permission Errors

To avoid fixing the wrong layer, ask three questions:

1. **Artifact:** Are dashboard JSON/queries/links right?
2. **Environment:** Are data sources, plugins, tenants, and data right?
3. **Identity:** Can the intended user view/query what is needed?

If Admin sees data while Viewer sees none, that is a **strong signal** to check permissions and context, not a guarantee without verification. If both see No data, check queries or telemetry. Always compare using identical time ranges, variables, and data source UIDs.

## 23. CI/CD Pipeline Pattern with Approval Gates

### 23.1. Pipeline Pseudocode Adaptable to Organizational Tooling

```text
INPUT:
  dashboard source artifact + commit
  target Grafana version + environment manifest
  approved test identities + test datasets
  last-known-good artifact + rollback plan

STAGE 1 - STATIC:
  Parse JSON/YAML
  Validate matching dashboard schema
  Check UID, datasource references, plugins, links
  Scan for secrets and unsafe sharing
  Require review for query/threshold/permissions changes
  FAIL -> stop

STAGE 2 - STAGING:
  Import/provision to controlled test target
  Read back dashboard UID, title, panels, data source refs
  Execute semantic query checks with known data
  Verify Variables / transformations / No data
  Run Viewer positive and security negative tests
  Verify Metrics -> Logs -> Traces navigation
  FAIL or NOT TESTED critical -> stop

STAGE 3 - RELEASE READINESS:
  Record owner approval and deployment window
  Verify last-known-good artifact is available
  Rehearse rollback in staging if material change
  Confirm compatible datasource/metric versions
  FAIL -> stop

STAGE 4 - PRODUCTION:
  Deploy through one source of truth
  Confirm runtime synchronization and API response
  Check dashboard readback and key SLI panels
  Check Viewer, links, RBAC, load and freshness
  FAIL critical -> contain/rollback according to runbook
  PASS -> record release evidence
```

This is **pseudocode**, not a ready-to-run GitHub Actions/GitLab CI/Jenkins pipeline. Each organization must implement steps using appropriate tools, credential controls, and least-privilege access.

### 23.2. Go/No-Go Matrix

| Item | Go When | No-Go When |
|---|---|---|
| Syntax/schema | Valid for target version | Parse/schema fails |
| UID/folder | Targets intended object; no unintended overwrites | Unresolved UID conflict |
| Data sources | UIDs/tenants verified | Points to staging unexpectedly or missing |
| SLI semantics | Owner confirms ratio/p95/units | Rate called %, wrong threshold |
| Loki/Tempo links | Works for Viewer in right scope | Broken link or mandatory test skipped |
| Variables | Single/Multi/All match population | All exceeds scope or mis-interpolates |
| Security | Critical Allow/Deny PASS | Out-of-scope data leak, public bypass |
| Rollback | Last-known-good + tested recovery path ready | Missing artifact/owner/compatibility |
| Performance | Load/refresh within set bounds | Query timeouts / heavy backend impact |
| Approvals | Owner/SLI/security/release per policy | Missing mandatory sign-off |

Never hide a "No-Go" behind a high aggregate score. If a critical negative test exposes out-of-scope data, the release **must halt** even if all remaining panels work.

### 23.3. Metadata to Attach to Release Artifacts

Illustrative record stored **outside dashboard JSON** if the dashboard schema omits these fields:

```yaml
release_id: "dashboard-checkout-2026-12-08-01"
dashboard_uid: "checkout-sli-prod"
source_commit: "<reviewed-commit>"
artifact_sha256: "<actual-checksum>"
target_environment: "production"
target_grafana_version: "<actual-version>"
dashboard_owner: "checkout-reliability"
approved_by: "<role-or-approver>"
validation:
  syntax: passed
  schema: passed
  semantic_review: passed
  staging_import: passed
  viewer_smoke: passed
  security_negative: passed
  rollback_rehearsal: passed
rollback_artifact: "<last-known-good-id>"
```

This example **does not represent a real release**. Never fabricate PASS statuses before running checks, and never store tokens/credentials inside release records.

## 24. Lab: Catching Errors, Importing, and Controlled Rollback

### 24.1. Lab Scenario

A team manages dashboard `checkout-sli-test` on **staging/test** Grafana with synthetic Prometheus/Loki/Tempo data. Version A displays 5xx ratio and p95 accurately. Version B is copied from A and carries **pre-planted faults inside the test environment**:

- Loki `datasource.uid` swapped to a nonexistent dummy UID;
- 5xx panel only queries error rate while keeping Percent unit;
- p95 panel returns seconds while threshold sits at 500;
- Logs→traces link keeps Tempo data source from another environment;
- Variable `All` aggregates services without reflecting scope in the title;
- Version B imports by updating the same UID in staging.

Never plant these bugs in production or use unauthorized data/tenants.

### Part A – Document Contracts

1. Record dashboard title, UID, folder, target Grafana version, and source commit;
2. Identify primary users: on-call Viewers and dashboard maintainers;
3. List critical panels, operational questions, sources, queries, and units;
4. Build a Stage/Prod data source mapping table using real lab UIDs;
5. List alert/runbook/playlist/library dependencies;
6. Identify the dashboard's source of truth.

### Part B – Static Checks

7. Run JSON/YAML parsers via lab-permitted tools;
8. Verify structure against the active Grafana version;
9. Audit dashboard UID, panel IDs, types, refs, and plugin availability;
10. Hunt for staging/unknown UIDs and hardcoded links;
11. Scan for secrets and sensitive data;
12. Inspect `targets.expr`, `fieldConfig`, and `transformations` in diffs;
13. Classify defects as L0/L1/L2/L3;
14. Log each defect with evidence and severity.

### Part C – Fix Semantics

15. Fix 5xx ratio to include numerator/denominator and Percent (0–100);
16. Fix p95 threshold to 0.5 s or convert query/threshold to ms;
17. Verify whether classic or native histograms are actually used;
18. Adjust queries/titles for Multi-value and All;
19. Verify No data/zero traffic/staleness are never painted healthy;
20. Pick test Loki/Tempo sources in the right tenant and fix links;
21. Have the owner verify SLIs and label semantics.

### Part D – Staging Import

22. Archive version A as last-known-good;
23. Using test UID, import B via chosen UI/API/provider;
24. Record response/UID/title/folder and runtime readback;
25. Test Prometheus queries against known synthetic metrics;
26. Locate test log markers in Loki and open test trace IDs in Tempo;
27. Test time ranges and Single/Multi/All variables;
28. Test desktop/mobile layouts and error states if needed;
29. Test positive Viewer access and deny on out-of-scope test tenants;
30. Mark PASS/FAIL/BLOCKED/NOT TESTED per step.

### Part E – Rollback Rehearsal

31. Deploy **fault-injected** version B in staging;
32. Confirm smoke tests catch the fault and block release;
33. Execute rollback matching the chosen API/file provisioning/IaC path;
34. Verify Grafana reloaded version A, not just that source files reverted;
35. Verify queries, units, links, Viewer, and folder;
36. Record recovery time and any missing dependencies;
37. Describe what happens if version A is no longer compatible with a new metric schema;
38. Capture lessons learned and add a gate preventing recurrence.

### Part F – Release Plan and Evidence

39. Draft a production Go/No-Go checklist **without actually deploying**;
40. Identify approving owners, release window, and on-call;
41. Record rollback artifact ID/checksum and executor permissions;
42. Document post-release checks and rollback triggers;
43. Report untested cases honestly;
44. Propose query cost optimizations if panels are heavy;
45. Hand over data diagrams and recovery runbooks.

### 24.2. Deliverables

Learners create **in the lab environment**, without overwriting live data:

- **Release manifest** table with UID/source commit/target version/data sources/owner;
- **Diff review** listing syntax/schema/reference/semantic bugs;
- **Query–unit–title** matrix for 5xx SLI, p95, request rate, logs, and traces;
- **Staging import report** covering runtime state, links, and permissions;
- **Rollback runbook** referencing last-known-good;
- **Go/No-Go decision** and evidence for executed steps.

### 24.3. Grading Rubric

| Competency | Max Points | Criterion |
|---|---:|---|
| JSON/schema structure and versions | 15 | Distinguishes parse vs. schema; avoids wrong wrappers |
| Data source UID/folder/dependency mapping | 15 | No staging/production cross-imports |
| Query semantics and units | 20 | 5xx ratio, p95/thresholds, No data accurate |
| Staging import and readback | 15 | Confirms live loaded artifact |
| Viewer/Explore/Logs/Traces/security | 10 | Both Allow and critical Deny tested |
| Rehearsable staging rollback | 15 | Version A restored, compatible, evidenced |
| Release gate and post-checks | 10 | Go/No-Go, owner, monitoring, runbook |
| **Total** | **100** | Target >= 80 points with zero critical SLI/security bugs |

A dashboard scoring 95/100 that still paints **No data as 0% healthy** or exposes an out-of-scope tenant **fails acceptance**.

## 25. Self-Check Questions

1. Why is JSON parse PASS insufficient to release a Grafana dashboard?
2. How do dashboard JSON and file provisioning provider YAML differ?
3. How does raw dashboard JSON differ from an API wrapper?
4. Do `uid` and `title` serve the same function?
5. Why can importing with the same UID be dangerous?
6. Why shouldn't you hardcode `schemaVersion` just to pass a linter?
7. How can upgrading Grafana versions affect plugins and layout models?
8. What risk arises if a staging data source UID enters production?
9. Which source refs must be checked on a dashboard mixing Prometheus, Loki, and Tempo panels?
10. What quantity does `rate(http_requests_total[5m])` return?
11. Why is `rate(5xx)` not a percentage error ratio?
12. How must error ratios across multiple services be aggregated to stay volume-weighted?
13. What unit does a `_seconds_bucket` histogram return for p95?
14. Why can threshold `500` be wrong when raw latency is in seconds?
15. Can classic histograms and native histograms always use the same query?
16. Why doesn't counting Loki logs automatically equal HTTP request count?
17. Does a trace waterfall report service-wide p95?
18. When selecting `All` on a variable, what are both the interpretation and security risks?
19. Can a `Reduce Last` transformation be titled "Daily Max"?
20. What separates a successful API import from a working runtime dashboard?
21. Why re-verify an imported dashboard after the provider sync window?
22. Does `allowUiUpdates` mean UI edits always write back to JSON files?
23. How does `disableDeletion` affect deleting files from provisioning sources?
24. When rolling back an API-managed dashboard, how must version/conflicts be handled?
25. Why doesn't rolling back JSON revive expired Prometheus data?
26. When metric schemas change, why might last-known-good no longer work?
27. Why isn't a Git commit hash synonymous with `dashboard.version`?
28. Do file provisioning, Terraform, and APIs share the same rollback path?
29. If Admin sees Logs while Viewer cannot, which layers must you check?
30. Why is testing only positive permissions without negative tenant tests incomplete?
31. Does deleting a dashboard automatically delete or keep all alert rules?
32. What risks do library panels and playlists introduce when changing dashboard UIDs?
33. When must a release gate issue No-Go even if every query renders?
34. What details belong inside a rollback runbook?
35. How do you prove a rollback genuinely succeeded?

**Answer Hints:** (1) structure may pass while queries/permissions fail; (2) dashboard content vs. file source config; (3) endpoints have distinct contracts/wrappers; (4) UID identifies, title displays; (5) can overwrite and break references; (6) must match schema version; (7) can change field/plugin behavior; (8) queries wrong source or leaks data; (9) panels, variables, annotations, links, backends; (10) requests/s; (11) missing denominator; (12) sum numerators/denominators before dividing; (13) seconds; (14) 500 ms = 0.5 s; (15) no; (16) no 1:1 mapping; (17) no; (18) merges populations and can escape scope without backend isolation; (19) no; (20) must test runtime; (21) guard against source overwrites/lag; (22) no; (23) decides whether provisioned dashboards are deleted or kept when source files vanish; (24) follow exact contract and resolve out-of-band revisions; (25) dashboards store no source telemetry; (26) old queries lack matching data; (27) DB version differs from source artifact; (28) no; (29) data source, gateway, tenant, role, source UID; (30) unauthorized data may leak; (31) no, check each dependency; (32) links/consumers can break; (33) wrong SLI, security leak, wrong source, or broken critical rollback; (34) good version, UID, source, environment, deploy method, rights, tests, owner; (35) runtime readback and Viewer/query/link tests PASS.

## 26. Key Takeaways

**Validating, importing, and ensuring rollback readiness before releasing** a Grafana dashboard is a multi-layer process, never a single JSON import. Verify **syntax → version-matched schema → UID/data source refs → PromQL/LogQL/TraceQL semantics → staging import → permissions/links → rollback readiness**. A rendering chart calling request rate an error ratio, treating seconds as milliseconds, or sending responders to staging Loki is still a broken release.

For dashboards-as-code, pick **one source of truth**, verify API/provisioning/IaC behavior for your exact version, preserve UIDs deliberately, and distinguish dashboard models from independent data source/alerting/SSO resources. Before release, archive **last-known-good** and rehearse its matching rollback path; post-release, verify runtime dashboards, data, variables, Prometheus → Loki → Tempo links, and real Viewer permissions. **Rolling back JSON never restores expired metrics/logs/traces or repairs telemetry schemas**, so always verify dependency compatibility.

Hand dashboards to on-call only when viewers can answer questions from rightly scoped data, unauthorized actions are blocked, No data/staleness is never disguised, and the release owner knows exactly how to roll back. That is the practical standard for a **verified, properly imported, recoverable** dashboard.
