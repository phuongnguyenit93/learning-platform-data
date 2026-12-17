# Distinguishing UI Control Variables from Data Access Controls

A Grafana dashboard has an **environment** variable showing only **staging**, a **service** variable showing only **checkout**, and charts displaying only `checkout` data. That **does not prove** the viewing account cannot query **production** metrics or **payment** logs. Variables help users **choose scope and build convenient queries**; data access must be **enforced by a trusted boundary** such as Grafana permissions paired with authorization in the data source/backend, tenant layer, database, or a properly configured query gateway.

This lesson belongs to the **Dashboard Variables** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources while using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to investigate incidents. This lesson centers on separating **UI control variables** from **data access controls** so dashboards never leak restricted data unintentionally.

> **Core rule:** **Dashboard variables are not an authorization mechanism.** If a user or query is permitted by the backend to read data beyond the visible selection, hiding options, using Constant/Hidden variables, omitting values from All, or adding variable-driven `WHERE`/label selectors **creates zero security boundary**. Permissions must be checked and enforced **wherever data can be queried**, using trusted identities and policies.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe the lifecycle **dashboard variable → query interpolation → data source query → data frames → visualization** and identify where permissions are truly enforced.
2. Distinguish **Query, Custom, Text box, Constant, Data source, Interval, Ad hoc filters**, and built-in variables by intended purpose.
3. Explain why **Hide variable**, fixed option lists, **Multi-value**, **Include All**, and URL **`var-...` parameters** are **never security boundaries**.
4. Write illustrative variable queries in **PromQL, LogQL, and SQL**, spotting risks of bad interpolation or unintended data exposure.
5. Distinguish **dashboard/folder view permissions**, **data source query permissions**, **backend/tenant authorization**, and **API/Explore access**.
6. Design sound access boundaries for metrics, logs, and traces, including multi-tenant systems and databases with **row-level security**.
7. Verify boundaries using **two authorized test roles/groups**, testing both dashboards and permitted query paths.
8. Identify risks of **metadata leakage via variable queries**, **data links**, **dashboard provisioning**, **alerting**, **caching**, and confusing `No data` with permission denial.
9. Propose an architecture for **shared template dashboards backed by backend-enforced data isolation**.

## 2. Two Completely Different Questions

### 2.1. Dashboard Variables Answer "What Is Currently Selected?"

Suppose a user selects:

~~~text
environment = staging
service     = checkout
region      = apac
time range  = Last 1 hour
~~~

Grafana interpolates these choices into queries, e.g., fetching request rates for `checkout` in `staging/apac`. That controls **query scope and display**.

Selections can change via dropdowns, dependent variables, URLs, linked dashboards, or query edits where permitted. Even if nobody touches a control, **what the backend allows that user to read** remains a separate question.

### 2.2. Authorization Answers "What Is This User Allowed to Read?"

Suppose an account belongs to the **Checkout Staging** team:

- Allowed to view the checkout staging dashboard.
- Allowed to query metrics/logs/traces only for staging and its assigned tenant.
- Forbidden from reading production or `payment` telemetry.
- Must be rejected/scoped by a **trusted data source / backend / query proxy** whenever a query targets anything outside scope.

Seeing only `staging` in a dropdown **proves none of these**. Only permission configurations and live verification prove them.

### 2.3. Brief Comparison

| Dimension | Dashboard variables | Data access controls |
|---|---|---|
| Purpose | Pick service, env, region, time, or data source | Guarantee only authorized data can be read |
| Controlled by | Dashboard author and interacting viewer | Administrators via policies and trusted identities |
| Enforcement layer | Query templating, panels, and links | Backend, tenant, query gateway, data source permissions, DB policy |
| Editable via URL? | Many variables accept URL values when enabled | Permissions are **never** altered by URL values |
| Restricted options list | UI convenience / suggested query values | Does not prove unlisted data is forbidden |
| "All" | Can broaden selectors/queries | Cannot exceed backend permissions |
| Hiding the variable | Hides control from UI | Does not make interpolated values secret or trusted |
| Controls who reads `payment` logs? | **No** | Loki/tenant/query-path permissions |
| Used for investigations? | Yes: fast scope switching | Yes: protects data across signal drilldowns |

## 3. Lifecycle of a Variable-Driven Query

~~~mermaid
flowchart TD
    U["Dashboard viewer<br/>picks env=staging, service=checkout"] --> V["Dashboard variables<br/>UI/URL/default values"]
    V --> Q["Grafana interpolates query<br/>PromQL / LogQL / SQL / plugin"]
    Q --> G["Grafana data source / query API<br/>checks source access rights"]
    G --> B["Backend or query gateway<br/>trusted identity + data policy"]
    B --> D{"Query valid and authorized?"}
    D -- "Authorized" --> R["Returns only permitted data"]
    D -- "Unauthorized" --> X["Denied / scoped<br/>no out-of-scope data returned"]
    R --> F["Data frames, transformations<br/>Time series / Table / Logs"]
~~~

This diagram is a **logical model**, not an assertion that every plugin checks permissions identically. Some checks happen in Grafana, others in a proxy or backend. The mandatory invariant is that **policy enforcement must be trusted and independent of viewer-editable dashboard inputs**.

### 3.1. Query Interpolation Is Not Authentication

PromQL template:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

When the user picks `env=staging` and `service=checkout`, Grafana submits matching selectors to Prometheus. **The Prometheus selector specifies which series the query asks for**—it does not verify whether the viewer **is allowed** to ask for staging or checkout.

If the underlying data source allows querying production, a selector inside this panel **does nothing to block production**. Switching queries or passing other values in the URL (where permitted) yields different data.

### 3.2. Do Not Conflate Three Separate Actions

1. **Selecting a variable value:** `service` is set to `checkout`.
2. **Filtering inside the query:** PromQL interpolates the `checkout` selector.
3. **Enforcing data authorization:** backend/gateway ensures queries cannot return unauthorized tenants/services regardless of inputs.

All three work together yet **never substitute for one another**. A cleanly written query can still sit atop overly permissive data source credentials.

## 4. Grafana Variable Types and What They Solve

Exact names and options vary by Grafana/plugin version, yet these categories appear widely.

| Variable type or mechanism | Primary purpose | Example | Is it authorization? |
|---|---|---|---|
| **Query variable** | Fetch selectable list from a data source | Active services/jobs | **No** |
| **Custom variable** | Author-defined list | `staging, prod` | **No** |
| **Text box** | Viewer types free-form string | Search term / instance | **No** |
| **Constant** | Fixed dashboard value | `env=staging` | **No** |
| **Data source variable** | Switch compatible data source | `prometheus-lab`, `prometheus-prod` | **No**; source permissions still apply |
| **Interval variable** | Pick step/window duration | `1m`, `5m`, `15m` | **No** |
| **Ad hoc filters** | Inject extra filter clauses on supported sources | `region=apac` | **No** |
| **Chained/dependent variables** | Options filtered by parent variable | `env → service → instance` | **No** |
| **Built-in globals** | Supply time range/interval or context | `$__interval`, `$__range` | **No** |

### 4.1. Query Variables Can Leak Metadata Directly in Dropdowns

Suppose a `service` Query variable reads label values from Prometheus. The **dropdown itself** can reveal restricted service names if metadata/label-values queries are unrestricted.

Separate:

- **Suggested options** only speed up picking values.
- **Data and metadata read permissions** must be constrained at the data source/backend/gateway.
- Variable queries require data source read access and can burden large backends.

Never back a staging dashboard's dropdown with a broad production data source if viewers are forbidden from seeing production service names.

### 4.2. Custom and Constant: Convenient, Not Trusted Auth

A Custom variable listing only `staging` and `test` reduces operator errors. Constant `tenant=team-a` avoids repeating literals. Still, dashboard configuration values are **query inputs**, not backend-verified authentication tokens or tenant claims.

Hiding a Constant does not stop anyone with query permissions from issuing different queries. Anyone permitted to read dashboard JSON or APIs can also inspect Constants—never put secrets there.

### 4.3. Text Box: Risks from Arbitrary Input

Text box variables accept search terms or identifiers (e.g., looking up a `trace_id` among authorized traces). Because **viewers control the input**, never use Text box as **tenant identity**, user authorization, or trusted SQL clauses.

Beyond data exposure, free-form inputs can trigger costly broad queries, broken syntax, or injection risks. Validate/escape per data source rules, enforce query limits, and enforce authorization on the backend.

### 4.4. Data Source Variables: Picking a Source Does Not Grant Access

Switching between `prometheus-staging` and `prometheus-prod` only works if the account has permission on the selected source. If viewers lack production rights, backend/Grafana must deny queries to `prometheus-prod` **whether or not the dropdown lists it**.

Never equate stripping `prometheus-prod` from a variable's regex filter with revoking data source permissions.

### 4.5. Interval, Built-In Variables, and Ad Hoc Filters

`$__interval` and `$__range` tune query resolution/windows; they never authenticate users. **Ad hoc filters** append label/field conditions on supported sources; narrowing a query **never restricts account permissions**.

**Chained variables** like `env → service` keep users from picking mismatched services, yet if `env` lacks backend enforcement, the chain remains strictly UI logic.

## 5. Hiding, URL Parameters, and "All" Are Not Security Locks

### 5.1. Hiding a Variable Does Not Make It Secret

Grafana lets authors hide variables or labels where supported. That is strictly a **UI layout choice** to reduce clutter.

If Constant `tenant=team-a` is hidden while the data source authenticates with a shared credential able to read every tenant, hiding the control **does not prove** `team-a` can read only `team-a` data.

**Never store:** API tokens, passwords, secret headers, private keys, or confidential data in Hidden or Constant variables.

### 5.2. URL `var-...` Is User Input, Not Authorization

Dashboard URLs commonly carry parameters like:

~~~text
https://grafana.example/d/abc123/service-overview?var-env=staging&var-service=checkout
~~~

This address is **fictional/illustrative**. `var-env` and `var-service` share convenient filters; they are not signed authorization tokens.

Remember:

- Users authorized to open the dashboard can alter URL parameters within Grafana/variable limits.
- Never trust `var-tenant` from a URL to determine which tenant a user belongs to.
- Data links forwarding variables between dashboards carry selections, **not elevated permissions**.
- Authentication and authorization must run on every query and target dashboard open.

### 5.3. Multi-Value and Include All Can Widen Query Scope

With **Multi-value**, `service` selects several values; **Include All** selects all configured options. In Prometheus, regex matchers typically represent multiple choices:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[$__rate_interval])
)
~~~

When `service = All`, interpolation can match many services and raise query cost; **safe boundaries must come from backend authorization**, not assuming All includes only visible dropdown items.

If **Custom all value** uses a broad regex, queries can pull unexpected series. Inspect via **Query inspector**, especially after changing defaults, environments, or data sources.

### 5.4. URLs and Dashboard Links Cannot Grant Access

Opening a link with `var-env=prod` must never let a staging-only user read production. If it does, the flaw sits in **data authorization enforcement**, not because a URL contained a "dangerous" parameter.

If a user can open a dashboard yet lacks data source query rights, panels return access errors or No data—handle and explain that clearly instead of relaxing checks.

## 6. Prometheus: Selectors Filter Series, Not Tenant ACLs

### 6.1. An Exact-Selector Query

Querying checkout in staging:

~~~promql
sum(
  rate(http_requests_total{
    env="staging",
    service="checkout",
    status=~"5.."
  }[5m])
)
~~~

This asks for **5xx request rate**, not who is allowed to view it. If the query path permits running `env="prod"`, defaulting the dashboard to `staging` **does not block production access**.

### 6.2. Variables Simplify Query Building

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

- **$env**: dashboard environment choice.
- **${service:regex}**: regex-formatted service variable for Multi-value.
- **sum by (service)**: preserves `service` across output lines.

**Query scope** narrows via selectors; **authorized scope** is dictated by data sources, backends, and gateways.

### 6.3. Standard Prometheus Does Not Enforce Viewer-Level Label ACLs

Prometheus setups offer infrastructure-dependent auth, yet **never assume a standard Prometheus server enforces row/label-level authorization keyed off Grafana variables**. Multi-tenant metrics require dedicated architecture: per-tenant data sources, a proxy/gateway **enforcing label constraints**, or a multi-tenant metrics backend.

Specifically, a trusted **query gateway** enforcing tenant selectors must **govern query APIs, metadata/label APIs, and every exposed query path**—filtering panel queries alone is insufficient.

### 6.4. Never Confuse Dashboard Restrictions with API Restrictions

Someone allowed to view only a `checkout` panel who still holds broad Prometheus data source permissions can query other metrics via Explore, editable dashboards, or permitted API paths. Align data source permissions with data policy; Viewer capabilities vary by Grafana role, data source ACLs, and org settings.

### 6.5. Separating "No Series" from "No Permission"

A query returning **No data** can result from nonexistent metrics, wrong labels, empty windows, or policy-scoped filtering. An unauthorized query typically returns an **authorization error** rather than No data. Inspect Query inspector and logs (where permitted) instead of guessing from an empty chart.

## 7. Loki: Stream Labels Filter Logs, Tenants Must Be Trusted

### 7.1. LogQL Using Variables

Searching checkout errors by environment:

~~~logql
{env="$env", service=~"${service:regex}"}
  | json
  | level="error"
~~~

This filters **streams and log events**—not access rights. If the data source authenticates to Loki with a broad tenant identity, choosing `env=staging` in the UI does not protect other environments' logs.

### 7.2. Enforce Multi-Tenancy at a Trusted Component

Loki multi-tenancy isolates tenants using trusted tenant identifiers (such as `X-Scope-OrgID` headers in multi-tenant setups). The security requirement is that **a trusted server/proxy attaches or verifies the tenant identity** based on authenticated user/org claims.

**Never take a dashboard `tenant` variable directly from user input** to set an unvalidated tenant header. Letting users swap tenants via variables or request payloads breaks tenant isolation.

A shared template dashboard can safely serve multiple teams **when** each team resolves exclusively to its authorized data source/tenant/backend.

### 7.3. Query Variables Reading Loki Labels Also Need Scoping

A dropdown pulling `service` names from Loki label/metadata APIs can expose other tenants' service names if metadata endpoints lack identical isolation. Protect both **log contents** and **label value enumeration**.

### 7.4. Never Use Parsers or Value Mappings to Protect Logs

`| json`, `| level="error"`, and Table transformations only hide rows/fields visually. They never stop users from querying raw data over other paths. Likewise, hiding an `authorization` column in a Table does not strip it from underlying query responses.

## 8. Tempo: Trace Filtering Does Not Equal Tenant Isolation

Tempo queries traces via TraceQL, e.g.:

~~~traceql
{ resource.service.name = "checkout" && duration > 1s }
~~~

This filters traces/spans by **service** and **duration** per backend storage and capabilities—it is **not** an access policy.

In multi-tenant environments:

- Every trace query and lookup must pass a **trusted tenant identity / boundary check**.
- Knowing a **`trace_id`** must never grant read access to that trace.
- If a metric exemplar or log leaks another tenant's `trace_id`, Tempo must still reject unauthorized lookups.
- Sampling and retention affect availability, yet **are not security controls**.
- Missing traces can stem from no traffic, sampling, bad queries, or denied access—keep causes distinct.

**Cross-signal data links** (`metrics → logs → traces`) carry investigative context, while each backend independently enforces permissions on every request.

## 9. SQL: Variable `WHERE` Clauses Do Not Replace Row-Level Security

### 9.1. A Dashboard SQL Query

Suppose PostgreSQL has an illustrative table `http_requests(ts, tenant_id, env, service, status)`. A query using Grafana macros and single/multi variables:

~~~sql
SELECT
  date_trunc('minute', ts) AS time,
  COUNT(*) AS requests
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = '$env'
  AND service IN (${service:sqlstring})
GROUP BY 1
ORDER BY 1;
~~~

`${service:sqlstring}` formats quoted SQL strings per Grafana plugin rules (verify syntax for your driver and types). Grouping by minute counts rows—**assuming each row represents one request**.

Crucially, `WHERE env = '$env'` is template-generated filtering. It **never verifies** the viewer has permission for that environment. Similarly, `AND tenant_id = '$tenant'` populated from a user-editable variable **is not tenant isolation**.

### 9.2. A Business-Valid SQL Query Can Still Be Insecure

Suppose Grafana connects with a database account allowed to `SELECT` across all tenants, while Dashboard A adds `WHERE tenant_id='team-a'`. Viewers restricted to Dashboard A still lack strong guarantees if they can reach that shared database account via another path or alter variable inputs.

Enforce isolation appropriately for your stack:

- Database **Row-Level Security (RLS)** keyed off a **trusted session identity/role** per user or tenant.
- Least-privilege database accounts, roles, schemas, or views separated per tenant.
- A trusted server-side query service/proxy enforcing policy before issuing SQL.
- Separate Grafana data sources with distinct per-tenant DB credentials and data source permissions.

**RLS only works when the database receives a trusted tenant identity.** Connecting everyone via **one shared superuser** or RLS-bypassing role—or binding tenant context from untrusted `$tenant` variables—renders "enabled RLS" ineffective.

### 9.3. Variable Interpolation and SQL Injection Are Separate Risks

Building SQL from text/variables also demands strict **escaping and formatting**. Never splice Text box variables directly into SQL identifiers, `WHERE` fragments, or arbitrary syntax.

`:sqlstring` helps quote/escape curated choices per plugin rules, yet **it is neither authorization nor a guarantee that your SQL plugin uses prepared statements / bound parameters**. Follow plugin-supported parameterization, validate inputs, restrict DB roles, and inspect interpolated SQL.

**Never embed over-privileged credentials or unsafe queries into dashboards just to "make panels work."**

## 10. Multiple Permission Layers in Grafana Architecture

Production environments typically span these layers:

| Layer | What it controls | What it does NOT automatically guarantee |
|---|---|---|
| **Authentication / login** | Who the user or service identity is | Access to every data source |
| **Organization / team / RBAC** | Roles and actions inside Grafana | Backend enforcement by service label |
| **Folder / dashboard permissions** | Who views/edits dashboards and folders | Protection of backend data outside dashboards |
| **Data source permissions** (where supported by edition/version) | Who queries/manages a data source | Row/series-level isolation inside a shared source |
| **Backend / tenant policy** | Which data returns for an identity/tenant | Accurate dashboard variables or visuals |
| **Network / API / gateway controls** | Allowed paths to query APIs | Tenant/RLS enforcement if credentials are over-scoped |
| **Alerting permissions / identity** | Who edits rules/contact points and evaluator identity | Rules honoring a viewer's dashboard variable filters |
| **Permission auditing / observability** | Recording allowed and denied access attempts | Blocking unauthorized queries if policies are missing |

Role names and **Data source permissions** vary across Grafana versions, editions, and deployments—never assume identical granular RBAC everywhere. Where fine-grained controls are absent, **separate data sources/backends or place a trusted query gateway/tenant policy in front** rather than plugging gaps with Hidden variables.

### 10.1. Dashboard Viewer Does Not Mean "Can Only See Rendered Numbers"

What a **Viewer** can do depends on instance settings. Users with broad data source rights may still query data via Explore, personal dashboards, or permitted API/plugin endpoints.

The decisive security test is: **Does the backend block unauthorized data even when the incoming query is modified?**

### 10.2. Apply Least Privilege

- Checkout staging team: restricted strictly to staging/checkout data sources per policy.
- Production responders: granted production access per role with audited access.
- Data platform engineers: broader access without embedding shared admin credentials inside everyday dashboards.
- Dashboard authors: panel-editing rights do not grant rights to alter backend policies or identities.

**Never simplify operations by giving all users one omnipotent data source credential** when tenant isolation or environment boundaries are required.

## 11. Designing One Shared Template Dashboard with Strict Data Isolation

Suppose an organization has:

| Team | Allowed scope | Desired dashboard |
|---|---|---|
| Team A | `tenant-a`, staging | Checkout Overview |
| Team B | `tenant-b`, staging | Checkout Overview |
| Central SRE | Approved cross-tenant access | Cross-team incident overview |

Goal: reuse one **dashboard template** without letting Team A read Team B's data.

### 11.1. Sound Architecture

~~~mermaid
flowchart TD
    UA["Team A User"] --> GA["Grafana session/role"]
    UB["Team B User"] --> GB["Grafana session/role"]
    GA --> PA["Query path authorized for tenant-a"]
    GB --> PB["Query path authorized for tenant-b"]
    PA --> BA["Trusted backend/tenant isolation<br/>tenant-a data only"]
    PB --> BB["Trusted backend/tenant isolation<br/>tenant-b data only"]
    BA --> DA["Dashboard template<br/>env/service/region variables"]
    BB --> DB["Same dashboard layout<br/>tenant-b data only"]
~~~

Real implementations use **per-tenant data sources** with scoped permissions, or a **multi-tenant backend behind a trusted auth/authz query gateway**. Each trades off config overhead vs. maintenance; the invariant is **tenant identity never comes from a user-editable dropdown without server-side verification**.

### 11.2. Role of Variables in This Architecture

Once authorization is enforced at the source:

- **$env** picks environments **within permitted scope**.
- **$service** narrows to `checkout` or `payment` **where permitted**.
- **$region** scopes by region.
- **Include All** queries all **authorized** services, never all company services.
- **Data source variables** list only sources the viewer can query.

Variables remain essential—**strictly as convenient UI controls atop an already-protected data layer**.

### 11.3. Protect More Than Main Panels

Access policies must cover:

1. Panel queries.
2. Query variables, label values, and metadata endpoints.
3. Explore and enabled query APIs.
4. Dashboard links and drilldowns.
5. Snapshots, exports, and public dashboards if enabled.
6. Alerting/scheduled evaluations and their service identities.
7. Plugin or secondary proxy paths.

Locking down Panel A while leaving a variable query able to enumerate Team B's service names still leaks metadata.

## 12. Chained Variables Do Not Replace Authorization

Example chained variables:

~~~text
$env = staging
   ↓
$service lists only services with env=staging
   ↓
$instance lists only instances for selected service
~~~

Classic Prometheus variable setup illustrating the concept:

~~~text
Variable service:
  Query type: Label values (or classic query)
  Metric/selector: up{env="$env"}
  Label: service

Variable instance:
  Query type: Label values
  Metric/selector: up{env="$env", service=~"${service:regex}"}
  Label: instance
~~~

Editor fields and "classic query" syntax vary by version/plugin (equivalent to `label_values(metric_selector, label)` in some versions). **This configures a Query variable**, not a PromQL expression for panels.

### 12.1. What Chained Variables Do Well

- Prune irrelevant choices.
- Align query labels and reduce No data from non-existent service/instance pairs.
- Narrow panel query scope and support drilldowns.
- Save responders from memorizing target names.

### 12.2. What Chained Variables Cannot Do

- Verify the viewer is authorized for that `env`.
- Stop another query from omitting `env`.
- Automatically bind Loki/Tempo tenants on a shared multi-tenant backend.
- Turn an option list into an ACL.
- Replace permissions on metadata/label endpoints.

**If a variable query reads an over-privileged data source**, dropdowns can still expose restricted metadata. Fix permissions at the source or gateway rather than hiding labels with regexes.

## 13. Clean Interpolation Stabilizes Queries Without Elevating Privileges

### 13.1. PromQL: Equality vs. Regex

**Single value:**

~~~promql
sum(rate(http_requests_total{
  env="$env",
  service="$service"
}[5m]))
~~~

**Multiple services / All via regex:**

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

Grafana formats/escapes multiple values into selector regexes using plugin-compatible formatters. Under **Multi-value/Include All**, pairing `=` with a regex alternation fails semantically. Always verify sent queries in **Query inspector**.

**Even flawless interpolation only governs what is requested, never what is authorized.**

### 13.2. LogQL: Label Matchers and Pipeline Filters

~~~logql
{env="$env", service=~"${service:regex}"}
  |= "timeout"
~~~

`service`/`env` narrow stream queries; `|= "timeout"` filters lines. If tenant isolation is missing in Loki/gateway, adding extra LogQL filters never fixes authorization.

### 13.3. SQL: Pick Safe Escaping and Avoid Raw Text

~~~sql
SELECT
  date_trunc('minute', ts) AS time,
  count(*) AS error_count
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = '$env'
  AND service IN (${service:sqlstring})
  AND status >= 500
  AND status < 600
GROUP BY 1
ORDER BY 1;
~~~

`:sqlstring` quotes string lists per SQL plugin rules (confirm behavior on your driver). Never let users splice arbitrary `WHERE` text directly into queries. Above all, **tenant boundaries and data permissions must live on the backend**, not inside template-generated SQL predicates.

### 13.4. Time Macros Are Not Access Policies

`$__timeFilter(ts)`, `$__interval`, and `$__range` adjust query windows and resolution. Viewers can change time pickers within dashboard capabilities; if backend retention and permissions permit, they can query historical periods.

Never treat a "Last 24h" picker default as a ban on reading older data. Enforce retention/historical access limits at the backend or gateway.

## 14. Data Links and Moving from Metrics to Logs/Traces

A checkout dashboard lets on-call engineers jump across signals:

~~~mermaid
flowchart LR
    M["Prometheus metric panel<br/>service=checkout, env=staging"] --> L["Explore Loki<br/>logs filtered by service, env, time"]
    L --> T["Tempo trace view<br/>opens real trace_id"]
    M --> D["Checkout detailed dashboard"]
    D --> L
~~~

`$service` and `$env` travel along data links strictly as **investigative context**, not permissions. Each backend must enforce access control independently upon receiving a request.

### 14.1. Never Trust Trace IDs or Dashboard UIDs as Access Credentials

Knowing a **`trace_id`** must never imply authorization to read that trace. If linking to Tempo by ID skips tenant checks, that is a security flaw to fix on the backend.

Similarly, a dashboard UID is not an access secret. Protect dashboards with proper permissions and enforce data boundaries at every source.

### 14.2. Watch Variables Exposed in URLs

When sharing dashboards or Explore links carrying variable parameters, keep **secrets, tokens, and internal credentials** out of query strings—URLs appear in browser history, server logs, and chat threads. Standard tenant IDs are not credentials or authorization; never rely on keeping tenant names obscure.

### 14.3. Each Data Source Carries Its Own Access Rules

Permission to read checkout's Prometheus metrics does not automatically justify reading Loki logs containing user payloads or Tempo traces for that service. Access policies often differ by data sensitivity; data links must respect them rather than swapping tenants via variables to bypass limits.

## 15. Dashboards, Alert Rules, and Scheduled Reports

### 15.1. Alert Evaluation Does Not Use a Viewer's Dashboard Variables

Grafana alert rules store their own queries/expressions and evaluate on schedules. **Never assume** a rule runs under the `$env/$service` currently picked in someone's browser. Depending on rule type, dashboard variables may not work directly in alert evaluation or must be replaced by explicit labels/queries.

If an alert rule evaluates using a broad service identity, audit its evaluator permissions separately—and ensure alert routing/annotations never leak one tenant's data to another's contact points.

### 15.2. Provisioning Does Not Turn Variables into Authorization

A dashboard JSON containing Constant `tenant=team-a` can be provisioned across environments—it remains presentation config. When deploying templates, verify target data source UIDs, account/tenant identities, folder permissions, and backend policies.

If a staging dashboard is accidentally provisioned into production Grafana bound to a broad production source, leaving Constant set to `staging` is not a reliable safeguard.

### 15.3. Evaluate Snapshots, Shares, and Exports Separately

Where environments allow snapshots, public dashboards, or data exports, check permissions, whether snapshots embed raw underlying query payloads, and org data policies. Never assume "the recipient only sees a staging dropdown" prevents them from inspecting embedded metrics in an exported snapshot.

## 16. Lab A — Working Control Variables Without Confusing Them for Permissions

This lab requires only Grafana and one queryable Prometheus data source. Adjust illustrative metric/label names to match your lab.

### 16.1. Build the Dashboard

1. Open a lab dashboard with edit rights.
2. Go to **Dashboard settings → Variables** (or equivalent).
3. Create Custom variable `env` with `staging, test` (lab values only).
4. Create Query variable `service` fetching matching services from your permitted data source.
5. If `service` label is absent, pick an existing label and document the substitution.
6. Set defaults `env=staging`, `service=checkout` if populated.

### 16.2. Build the Panel

Illustrative Prometheus query:

~~~promql
sum by (service) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

1. Choose **Time series** visualization.
2. Set unit **requests/s** and title **Traffic — $env / $service**.
3. Switch across service values in the dropdown.
4. Enable Multi-value if appropriate and re-run.
5. Test Include All in the lab; inspect post-interpolation query and series count in Query inspector.

**Evidence to record:** After each selection, Query inspector shows the query changes, yet **nothing in these steps establishes data authorization**.

### 16.3. Test Hidden Variables

1. Add an illustrative Constant `group=checkout-lab` or hide an eligible variable in the UI.
2. Observe fewer visible controls on the dashboard.
3. Verify queries still consume the hidden variable value.
4. Conclusion: hiding a control alters UI only—it never proves restricted groups cannot read the data.

**Never test by probing unauthorized production or other tenants' data.** This exercise focuses solely on distinguishing UI mechanisms from authorization.

## 17. Lab B — Verifying Boundaries Using Two Authorized Test Roles

Goal: validate a security requirement using **two admin-provisioned test accounts/roles** in a test environment—not bypassing controls.

### 17.1. Scenario

Suppose:

| Test account | Expected scope | Permitted data source |
|---|---|---|
| `tester-a` | `tenant-a` / staging | `staging-a` |
| `tester-b` | `tenant-b` / staging | `staging-b` |
| `admin-test` | Authorized to review configs/policies | Assigned admin scope |

**Acceptance requirement:** `tester-a` cannot retrieve `tenant-b` data, even by changing UI dropdowns, querying via allowed tools, or opening links with `var-tenant=tenant-b`. Symmetrically, `tester-b` cannot retrieve `tenant-a` data.

### 17.2. Verification Procedure

1. Admin confirms separate data source/tenant/backend config and test accounts.
2. Log in as `tester-a`, open the shared dashboard, and confirm authorized `tenant-a` data loads.
3. Check that unauthorized sources/dashboards are denied per policy.
4. Perform a **clearly defined out-of-scope negative test** within approved test bounds without production credentials.
5. Record outcome: denied / no unauthorized data returned, capturing source error codes/logs where permitted.
6. Verify **variable metadata/options** do not leak `tenant-b` names.
7. Confirm metrics → Loki/Tempo data links **never escalate privileges**.
8. Repeat symmetrically as `tester-b`.
9. Clean up test dashboards/variables and report any over-broad permissions to admins.

**Never mark PASS based on "the option wasn't visible."** Pass requires proving the backend/query path rejects unauthorized data across all permitted query entry points.

### 17.3. Test Verification Sheet

| Check | Expected | Recorded result |
|---|---|---|
| `tester-a` views Tenant A data | Allowed | Pass/Fail and timestamp |
| `tester-a` requests unauthorized Tenant B data | Denied / no Tenant B data returned | Pass/Fail, error message |
| URL passing `tenant-b` | Grants no new access | Pass/Fail |
| Query variable listing `tenant-b` services | No metadata leak | Pass/Fail |
| Data source variable picking Source B | Cannot bypass Source B permissions | Pass/Fail |
| Loki/Tempo links to B | No unauthorized logs/traces returned | Pass/Fail |
| Dashboard export/share | Complies with sharing policy | Pass/Fail |
| `tester-b` symmetric checks | No Tenant A data returned | Pass/Fail |

Distinguish **empty query from missing data** vs. **denied by policy**. Test authorization against known-populated test datasets verified by data owners to avoid false positives from "No data".

## 18. Incident Case Study: A Variable That Exposed Production Data

Suppose a **Checkout Staging** dashboard is shared with a QA group. The author creates:

~~~text
Variable env:
  Type: Custom
  Values: staging
  Hide: true

Panel query:
  http_requests_total{env="$env",service="checkout"}
~~~

Behind it sits a shared Prometheus data source holding credentials able to read **both staging and production**. The author assumes that because **`env` is hidden and restricted to `staging`**, access is locked down.

### 18.1. Design Flaw Analysis

- The variable merely defaults panel queries to `staging`.
- `Hide` only removes the UI dropdown.
- The data source still holds broad backend credentials.
- Any valid query path via Grafana/plugins/API—or variable tampering—exposes production data.
- If a Query variable queries shared metadata, viewers can also enumerate production service names.
- **Root cause is overly broad data access policy**, not Grafana having a dropdown.

### 18.2. Proper Redesign

1. Define policy: QA group may read **staging only**.
2. Enforce staging/production isolation at the **data source / backend / query gateway** via trusted identities and policies.
3. Grant QA access strictly to the scoped staging data source; never attach production credentials.
4. Keep `env=staging` solely as UI convenience.
5. Protect label values/metadata, Explore, logs/traces, and links identically.
6. Verify with authorized test roles that editing inputs or opening crafted links never returns production data.
7. Update runbooks and provisioning reviews to prevent recurrence.

### 18.3. Brief Incident Report Structure

- **Data at risk:** which environments/tenants could have been queried.
- **Confirmed access paths:** dashboard, variable queries, API/plugins, links—only what evidence proves.
- **Root cause:** data source/backend permissions misaligned with policy.
- **Remediation:** scoped trusted identities/tenants, revoked excess credentials, re-verified.
- **Verification evidence:** two test roles, rejected out-of-scope queries.
- **Open unknowns:** incomplete audit logs or whether metadata was viewed.

Never assert unauthorized exfiltration occurred solely because **over-broad permissions existed**; separate **exposure risk** from **confirmed access**.

## 19. Common Mistakes and Misconceptions

| Symptom / misconception | Root flaw or misunderstanding | Fix |
|---|---|---|
| "Dropdown only lists staging so prod is safe" | UI options are not ACLs | Enforce permissions at data source/backend |
| "I hid the tenant variable" | Hidden/Constant are neither secrets nor identities | Never use for tenant authorization |
| "Include All only shows permitted data" | Only true if backend enforces permissions | Audit backend tenant policy |
| Variable query lists services from other teams | Label/metadata endpoints return broad data | Scope metadata queries and source permissions |
| User views Dashboard A yet queries Source B | Dashboard permissions ≠ data source permissions | Audit RBAC and data source query paths |
| SQL Text box input breaks queries | Unvalidated/unescaped interpolation | Use safe formatting and query design |
| SQL `WHERE tenant_id='$tenant'` treated as RLS | UI-controlled variable | Real DB RLS with trusted identity or tenant-aware gateway |
| RLS enabled yet shared broad DB account used | Policy lacks trusted user/tenant context | Separate DB roles/identities or trusted session context |
| Link `var-env=prod` blamed for granting access | URLs only convey selections | Backend must deny out-of-scope requests |
| No data assumed to mean access blocked | Could be bad selector or missing metric | Test with auth errors and known-present test data |
| Team A sees Team B's names without reading metrics | Unprotected metadata/label APIs | Lock down metadata endpoints |
| Loki query filters service yet reads other tenants | Stream selectors are not tenant isolation | Trusted tenant mapping/gateway |
| Tempo lookup by `trace_id` opens another tenant's trace | ID lookup lacks tenant auth check | Enforce tenant checks in Tempo/query layer |
| Provisioned dashboard has right Constant `tenant` | UI config does not alter policies | Audit data source UIDs, identities, and RBAC |
| Alert rule leaks Team B details | Evaluator/notification runs with broad permissions | Audit rule identity and annotations |
| Panel transformation hides sensitive column | Raw data still queried from source | Filter/restrict at source; never use transforms for security |
| Explore disabled so user assumed restricted | API, dashboard, or plugin query paths remain | Audit all enabled query paths and backend auth |
| Shared data source still uses shared admin credential | All tenants inherit broad access | Apply least privilege, split sources, or tenant-aware proxy |
| QA wants one multi-tenant dashboard | Missing identity-based isolation | Shared template + trusted per-tenant source/policy |
| Changing a dashboard variable alters alerts | Alert rules evaluate independently | Inspect rule queries/identities, not UI |

## 20. Self-Check Questions

**Q1.** A dashboard has Custom variable `env=staging` with no `prod` option. If the data source permits querying `prod`, can you state users are blocked from `prod`?

**Q2.** Why are **Hide variable** and **Constant variable** insufficient to protect tenants?

**Q3.** When **Multi-value/Include All** is enabled, what does PromQL `service=~...` do, and does it enforce tenant permissions?

**Q4.** A Query variable lists service names from another team. Why is this a concern even if main panels show no metrics for those services?

**Q5.** A SQL query has `WHERE tenant_id = '$tenant'`. Users can edit `$tenant`, and the DB uses a shared credential across all tenants. Why is this not proper RLS?

**Q6.** Users lack permission to edit dashboards—can you skip backend authorization checks?

**Q7.** Does knowing a `trace_id` grant permission to read that trace in Tempo?

**Q8.** Do scheduled alert rules automatically use the `$service` currently selected in a viewer's browser?

**Q9.** A query returns No data when `tester-a` tries viewing `tenant-b`. Can you conclude the backend blocked access without knowing whether `tenant-b` even has data?

**Q10.** Name three layers needed to share one dashboard across teams without sharing unauthorized data.

### Sample Answers

1. **No.** Options lists are UI only. Data source/backend permissions must block unauthorized `prod` query paths.
2. Hidden/fixed values remain client-side/config inputs, not trusted identities verified by the backend.
3. Regex selectors match multiple services; they **do not** provide tenant authorization. The backend must restrict permitted results.
4. **Metadata leakage** (service names/labels) through variable queries and label APIs.
5. Tenant is user-controlled and DB identity is over-scoped; you need trusted tenant context, scoped roles/RLS, or isolated sources/tenants.
6. **No.** Protect the backend because URLs, metadata, APIs, Explore/plugins, or other query paths may exist.
7. **No.** Tempo must validate tenant/permissions on ID lookups.
8. **Not by default.** Alert rules run their own queries under evaluator identities independent of browser state.
9. **No.** No data can stem from empty sources or wrong metrics; verify using known-populated test data and permission error responses.
10. For example: **RBAC/folder-dashboard permissions**, **data source permissions**, and **backend tenant policy / RLS / gateway**, ensuring every query path complies.

## 21. Organizational Application Exercise

An organization has **Team Product**, **Team Finance**, and **SRE** sharing Grafana. Product may view only order-system logs/metrics; Finance only payments; SRE handles cross-service incidents as approved.

Outline the design:

1. Identify which **data sources, identities, or tenants** must be separated.
2. Specify who can view/edit which folders and dashboards.
3. Choose `env`, `service`, `region` variables for convenient analysis.
4. Pinpoint where service/tenant permissions **must be enforced** across Prometheus, Loki, and Tempo.
5. Write a PromQL query using `service` and explain why it is not an ACL.
6. Explain how to prevent Product from viewing Finance's **label values**.
7. Design two negative tests using approved lab accounts.
8. Predict what happens when a checkout metric links to a payment trace while Product lacks trace permissions.
9. Explain the risk of one SQL data source using a broad credential paired with a **Text box `tenant`**.
10. Propose a review workflow for provisioning one shared dashboard template across all three teams.

**Passing answer:** variables drive dashboard UX; each team queries only authorized data sources/backends; tenant IDs and RLS rely on trusted identities; metadata, logs, and traces obey identical policies; links never escalate privileges; both positive and negative cases are tested.

## 22. Pre-Handover Checklist for Multi-Team Dashboards

- [ ] I distinguish **UI variables, query selectors, and backend authorization**.
- [ ] I never use **Hide/Constant/Custom** as secrets or tenant isolation.
- [ ] I understand **Multi-value/Include All** can widen query scope and cost.
- [ ] I verified interpolated queries in **Query inspector**.
- [ ] I configured Query variables so they never leak unauthorized metadata.
- [ ] I treat **folder/dashboard**, **data source**, and **backend/tenant** permissions as distinct layers.
- [ ] I verified viewers cannot query unauthorized data across any permitted entry point.
- [ ] I never use **SQL `WHERE` from `$tenant`** in place of RLS/trusted identity.
- [ ] I verified variable escaping/formatting in PromQL, LogQL, and SQL.
- [ ] I never confuse **No data** with **permission denied**.
- [ ] I protect **label/metadata queries**, not just panel results.
- [ ] Data links to other dashboards, Loki, and Tempo respect authorization policies.
- [ ] Zero credentials/secrets stored in variables or URLs.
- [ ] Alerting evaluator/service identities reviewed when alerts touch sensitive data.
- [ ] Permissions and data source UIDs reviewed during provisioning.
- [ ] Access requests approved by data owners per team.
- [ ] Tested positive and negative cases using **authorized test accounts/roles**.
- [ ] Transformations, value mappings, and hidden columns never substitute for access control.
- [ ] Dashboard saved, reloaded, and verified under target viewer roles.
- [ ] Documented handling plan if a data source or tenant policy changes.

## 23. Takeaway

**Dashboard variables** are tools for **UX control and query interpolation**—picking services, environments, regions, time ranges, data sources, or filters. They are not identities, secrets, or read permissions. Even when hidden, defaulted to staging, or restricted to a tiny dropdown, **the backend must block every unauthorized query**.

For Grafana paired with Prometheus, Loki, Tempo, or SQL, design **trusted identity, tenant, and backend authorization policies** first, then add variables so viewers can explore data they are genuinely allowed to see. Audit panel queries, metadata endpoints, Explore, APIs, links, alerting, and provisioning. **A secure dashboard does more than display the right slice for current selections—it makes it impossible to retrieve unauthorized data through any permitted query path.**
