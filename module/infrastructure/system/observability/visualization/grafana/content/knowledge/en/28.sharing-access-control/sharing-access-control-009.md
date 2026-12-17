# Why Hidden Variables or Fields Do Not Protect Backend Data

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **UI hiding** (hidden variables, hidden fields, hidden panels) from **authentication, authorization, and data access controls** in Grafana, datasources, and backends.
- Explain the path of a query from dashboard/browser through Grafana datasource plugins or query proxies to Prometheus, Loki, and Tempo, and how results render.
- Show why hiding a `service` variable, hiding a Table column, or not displaying a panel does not automatically restrict what data the backend can return.
- Analyze risks of URL parameters, dashboard JSON, query inspection, Explore, data links, share links, and other access points **under granted permissions**.
- Understand boundaries among Viewer/Editor/Admin, dashboard/folder permissions, datasource usage rights, backend authorization, and tenant isolation; recognize Grafana version/edition dependencies.
- Distinguish credentials stored by Grafana for backend connections from individual viewers' identities and permissions, avoiding assuming backends always know who the Grafana viewer is.
- Design data isolation via backend authorization, datasource/tenant separation, server-side policies, least privilege, and negative testing.
- Handle sensitive data safely before collecting it into metrics, logs, and traces; never use Field overrides/Transformations as PII-removal mechanisms.
- Evaluate risks of dashboard sharing, snapshots, public/anonymous access, export/import, and URLs containing sensitive info.
- Execute a test matrix using synthetic data and valid accounts to prove exact access boundaries rather than checking whether a screen "looks clean."

## 1. Opening Scenario: Hiding a Filter Does Not Make Data Disappear

A team has a Grafana dashboard displaying metrics across multiple services. Wanting checkout operators to view only `checkout`, the author sets a variable:

~~~text
Name: service
Current value: checkout
Show on dashboard: Nothing / Hide (depending on version)
~~~

The `Service` dropdown disappears from the screen. Viewers assume the dashboard is now "locked" to checkout. Yet a panel still contains a query like:

~~~promql
sum by (service) (
  rate(http_requests_total{service=~"${service:regex}"}[5m])
)
~~~

The variable is **interpolated into the query expression**; hiding the dropdown merely alters a UI control. It does not prove the backend only permits reading checkout. If the user holds a valid query path to other services—or if a URL/dashboard state allows changing the variable in the running version/config—returned results can differ from the hidden value.

A second case: a Table query returns the `customer_email` column, yet the author uses **Organize fields** or a **Field override** to hide the column. Only `service`, `error_count`, and `status` appear on screen. That does not prove the email was never queried from the backend, is absent from intermediate payloads, or cannot surface through another permitted feature.

**Principle:** information protection must be enforced where data is **accessed, filtered, and authorized**—not merely where data is **drawn on screen**.

## 2. Three Concepts to Keep Separate

| Concept | Question answered | Example | Is it a security boundary? |
| --- | --- | --- | --- |
| **UI hiding** | Which control/field/panel does the viewer see? | Hide variable, hide Table column | **No** |
| **Grafana permissions** | Which dashboards/datasources can an account view/edit/query? | Role, folder permission, datasource permission if supported | Yes, within configured capability limits |
| **Backend authorization** | Which queries and tenant/service data may be returned? | Tenant access, token scope, trusted proxy | Yes, if properly enforced |

### 2.1. Hiding Is a UX Adjustment

Hiding reduces clutter, prevents users from having to pick a technical value, keeps dashboards tidy, or supports a specific reading flow. Hiding never replaces `allow/deny` in authorization policies.

### 2.2. Dashboard Permissions Do Not Equal Data Permissions

Someone permitted to view dashboard A may not be allowed to query every datasource. Conversely, someone permitted to query a datasource may use other permitted UIs/queries even when dashboard A only plots a subset of data. Both permission scopes must be evaluated separately.

### 2.3. Backend Authorization Decides What Data Is Actually Served

If the backend uses a credential able to read all tenants while Grafana merely filters via `environment=production`, that backend credential still holds broader scope than the dashboard's intent. Clarify who may send queries, which path queries take, and how the backend checks tenant/scope.

## 3. Actual Data Flow in Grafana

~~~mermaid
flowchart TD
    U["Viewer / Browser"] --> D["Dashboard UI: variables, panels, links"]
    D --> Q["Panel query / datasource plugin"]
    Q --> G["Grafana server / datasource proxy or plugin execution"]
    G --> P["Prometheus / metrics backend"]
    G --> L["Loki / logs backend"]
    G --> T["Tempo / traces backend"]
    P --> R["Query results / data frames"]
    L --> R
    T --> R
    R --> X["Transformations, field options, visualization"]
    X --> V["Fields/series drawn"]
    S["Backend authorization + Grafana permissions"] -.-> G
    S -.-> P
    S -.-> L
    S -.-> T
~~~

Conceptual diagram; exact execution paths vary by datasource plugin, proxy/server-side processing usage, and Grafana version. Not every step executes in the browser, yet the core principle remains: **a "do not display" decision made after or outside the query step never reduces the initial query's permissions**.

### 3.1. Value Selection Step

Variables, URL state, and UI controls determine which filters are substituted into queries. These are **context-modifiable inputs**, not trusted security policies.

### 3.2. Query Execution Step

Grafana checks relevant permissions per version/config, then the datasource/plugin/backend processes the request using corresponding credentials. The security question is **whether querying this datasource, on this tenant/scope, with this query is permitted**.

### 3.3. Display Step

Data frames, transformations, display options, and Table/Time series decide what appears on screen. By this stage, hiding a column cannot turn back time to make the backend query never fetch that column.

## 4. Hidden Variables Only Hide the Control, Not the Policy

Grafana variables can be configured to show a dropdown, show value/label only, or stay hidden depending on version. A hidden variable can still be referenced in panel queries, titles, links, or expressions.

### 4.1. Example

~~~text
Variable: environment
Current: production
Visibility: hidden

Query:
http_requests_total{environment="$environment"}
~~~

When the dashboard runs, Grafana interpolates `$environment` to `production`. That indicates the current query filters for production; **it does not prove the user lacks permission to query staging**.

### 4.2. Variable State and URLs

Grafana dashboard URLs commonly carry parameters like:

~~~text
/d/overview123/service-overview?var-environment=production&var-service=checkout
~~~

Depending on variable type, version, and dashboard policy, values passed in the URL can affect the variable used in queries. **Do not rely on whether a specific variable type accepts/ignores URL overrides to conclude it is protected**: if the dashboard, datasource, or backend still leaves a broad valid access path open, proper authorization is still required.

### 4.3. Constants and Text Boxes Are Not Access Locks

A `Constant` with a fixed value helps prevent configuration mistakes; a `Text box` allows flexible scope input. Both are query configurations. Even if a constant cannot be edited in a given UI, the backend must still enforce proper permissions for the caller and data source.

### 4.4. Default Values Differ from Enforced Limits

`service=checkout` as a **default** does not mean "account has checkout-only permissions." Defaults serve UX; policies must be enforced in Grafana/backend in a way viewers cannot bypass by changing inputs.

## 5. Hiding in Tables: Presentation Layer, Not Data Deletion

A Table may receive a data frame:

| service | http_status | request_count | customer_email |
| --- | ---: | ---: | --- |
| checkout | 500 | 3 | test-user@example.invalid |
| payment | 200 | 8 | another@example.invalid |

After hiding column `customer_email`, the screen shows:

| service | http_status | request_count |
| --- | ---: | ---: |
| checkout | 500 | 3 |
| payment | 200 | 8 |

You cannot infer that the email was removed at the source. The original query may still have retrieved that field.

### 5.1. Common Hiding Techniques

- **Organize fields:** rename/reorder/hide fields in display output.
- **Filter fields by name:** select which fields continue down the transformation pipeline.
- **Field overrides:** adjust display styling; some visualizations offer options to hide values/series.
- **Hide series:** omit plotting a series on a Time series while the query may still fetch it.
- **Dashboard/panel visibility:** omit rendering a specific panel on screen.

These features affect different processing steps depending on plugin/version; **none of them acts as row-level or column-level authorization by default**.

### 5.2. "Field Absent from Table" Does Not Prove Safety

Depending on the execution flow, raw data may be queried from the backend and sent to a Grafana or browser step before the transformation drops the field. Do not claim every version always ships all raw data to the browser; verify the concrete pipeline. Even when a server-side step filters it, treat that as a security boundary only if the architecture and permissions guarantee it.

### 5.3. Proper Approach for Sensitive Columns

If a panel has no business viewing emails, **do not query emails**. For example, an operational error table should fetch only `service`, `status_class`, and aggregated counts. When sensitive fields must be protected from unauthorized users, enforce controls at the data store or an authorizing backend/proxy rather than relying on column hiding in Grafana.

## 6. Query Inspector and Observation Paths Outside Panels

Users might visually see only the chart. Yet depending on permissions and version capabilities, underlying data or query expressions can still be observed via:

- Panel inspect / Query Inspector / data views.
- Grafana Explore and query editors.
- Dashboard JSON and query/variable configs when accounts can view/export.
- Parameterized data links and dashboard links.
- APIs Grafana permits the account to call.
- Direct backend access, **if** the user holds network reachability and valid credentials.

### 6.1. Not Every Viewer Has All These Paths

Access to Inspect, Explore, query editing, API calls, and dashboard exports depends on roles, permissions, plugins, and Grafana edition/version. **Never assume every Viewer can read all raw responses**, yet **never treat a hidden button as proof that the backend denied access**.

### 6.2. Datasource Permissions Are the Real Question

If a valid account holds broad datasource query permissions, a dashboard showing only checkout does not constrain all queries that account can run. Conversely, if datasource permissions/backend scope enforce the right tenant, editing expressions or URLs cannot surface out-of-scope data.

### 6.3. How to Verify

In an authorized test environment using two clearly scoped accounts A and B, inspect **actual queries and returned data** per role. Never rely on panel screenshots or whether Edit/Explore buttons appear.

## 7. Dashboard Permissions, Folder Permissions, and Data Source Permissions

Grafana enforces multiple permission layers; exact scope and granularity depend on version, edition, and RBAC config.

| Layer | Typical controls | What it does not guarantee |
| --- | --- | --- |
| Dashboard/folder | Who can view/edit dashboard/folder content | Restricting all data a datasource can serve |
| Organization and basic roles | Baseline Viewer/Editor/Admin rights within org | Isolating tenant data if backend shares one credential |
| RBAC/fine-grained permissions when present | Rights on specific resources/actions | Backend tenant policies unless configured |
| Data source permissions when supported/configured | Who can query, edit, or manage a datasource | Filtering individual rows/services inside a broad datasource |
| Backend credentials/tenancy | Data the backend returns for a credential/tenant | Proper dashboard config or zero PII leaks in logs |

### 7.1. Role Names Alone Do Not Reveal Scope

`Viewer` indicates a role inside Grafana, not what permissions the backend token holds. Even two Viewers can hold different rights across orgs, teams, folders, datasources, or tenants.

### 7.2. Edition Constraints

Certain fine-grained datasource permissions/RBAC/LBAC capabilities depend on Grafana OSS, Enterprise, Cloud, version, and plugins. Check documentation for your **exact version/edition and license**. Never promise a feature exists simply because you saw it in another version's docs.

### 7.3. Enforcing Least Privilege

Grant just enough permissions to view dashboards and data sources required for the job. If a team only monitors checkout production, scope permissions at the datasource/backend accordingly; never hand out an all-tenant token and try to narrow it with a hidden variable.

## 8. Shared Data Source Credentials: A Common Misunderstanding

In many deployments, a datasource is configured in Grafana with **one service account credential**. Many Grafana users submit queries through that datasource, yet the backend sees the shared credential rather than knowing individually whether a caller is Viewer A or Viewer B.

~~~mermaid
flowchart TD
    A["Viewer A — checkout"] --> G["Grafana datasource"]
    B["Viewer B — payment"] --> G
    G --> C["Shared backend credential"]
    C --> D["Metrics/logs/traces backend"]
    D --> E["Data allowed for that credential"]
    F["Dashboard variable: service=checkout"] -.-> G
    P["Grafana authorization"] -.-> G
    Q["Backend tenant / resource authorization"] -.-> D
~~~

### 8.1. When the Credential Reads Too Broadly

Even if A and B land on different dashboards, the backend may let the shared credential read every service. Actual breadth depends on combining **Grafana datasource query permissions and backend credential permissions**.

### 8.2. When Per-User Permissions Are Needed

Some architectures support identity propagation, per-user credentials, trusted gateways, or appropriate datasource permissions. Never assume Grafana automatically forwards user identity to every backend: verify what the plugin/auth mode supports and what the backend enforces.

### 8.3. Never Pick an All-Access Credential Merely for Dashboard Convenience

Create service accounts/backend tokens with minimal scopes, rotation, and auditing; verify which data types each account may query. When strict multi-tenant separation is required, prefer backend tenant boundaries and datasource/proxy setups preventing users from picking unauthorized tenants.

## 9. Protecting Metrics Data in Prometheus or Compatible Backends

PromQL uses labels to **select data**:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      service="checkout"
    }[5m]
  )
)
~~~

The selector `service="checkout"` is not an immutable policy. It merely states that this query requests checkout.

### 9.1. Variable Formatting Does Not Create Permissions

If a panel uses:

~~~promql
sum by (service) (
  rate(http_requests_total{service=~"${service:regex}"}[5m])
)
~~~

then `:regex` formats valid variable interpolation—it does **not** make unauthorized services denied at the backend.

### 9.2. Prometheus Lacks Built-In Row-Level RBAC on Arbitrary Labels

Vanilla Prometheus protects endpoints via networking/authenticating proxies depending on setup, rather than enforcing "user A can only query `service=checkout`" across every API natively. Where data separation is required, use authenticating proxy layers or multi-tenant metrics backends with matching scope policies.

### 9.3. Multi-Tenant Backends Require Real Enforcement

In PromQL-compatible multi-tenant systems, authorization can rely on tenant tokens, namespaces, policies, federation, or gateways. Base decisions on your deployed backend type, not just query filters.

### 9.4. Data Minimization for Metrics

Keep emails, user IDs, session IDs, and trace IDs out of high-cardinality metric labels. Labels can surface in query results, series metadata, or permitted query interfaces. Limit identifying data collection right at instrumentation.

## 10. Loki: Stream Selectors Differ from Tenant Authorization

A LogQL selector:

~~~logql
{service_name="checkout",environment="production"} |= "ERROR"
~~~

narrows **which log streams are queried**. It does not guarantee the backend will reject another valid query from an authorized user.

### 10.1. Log Data Is More Sensitive Than Metrics

Logs can carry request headers, stack traces, payloads, error messages, session identifiers, or PII. Even if a Table/Logs panel hides a field, original data can still live in Loki or upstream log stores.

### 10.2. Loki Multi-Tenancy

Loki supports tenant IDs (commonly tied to the `X-Scope-OrgID` request header depending on configuration). **Authenticating identity and deciding which tenants are allowed** must be enforced by a trusted component (gateway/reverse proxy/auth layer) suited to the system.

**Never** let clients freely supply tenant headers and treat that as valid authorization. Never build isolation using a dashboard `tenant` variable.

### 10.3. Same Service Name Across Two Tenants

Two tenants can both run `service_name="checkout"`. If credentials/backend access are broad and filtering relies only on `service_name`, the selector fails to distinguish tenants. Tenancy must be controlled at the backend/auth gateway, not just by labels.

### 10.4. Redaction Must Occur Before Unauthorized Access

If Viewers must never receive emails or tokens from logs, consider:

- Not logging them in the application.
- Masking/redacting in the collector/ingestion pipeline prior to storage.
- Separating streams/tenants or datasources with matching policies.
- Enforcing permissions/query restrictions in trusted systems.

Hiding parsed fields in Grafana is purely for display.

## 11. Tempo: Hiding Span Attributes Does Not Protect Traces

Traces can contain:

- `resource.service.name` and `deployment.environment`.
- HTTP URL/route, status codes.
- Database statements or dependency tags.
- Baggage/attributes added by instrumentation.
- IDs and metadata that may require privacy governance.

TraceQL example:

~~~traceql
{ resource.service.name = "checkout" && status = error }
~~~

The query filters spans by service; it does not create a checkout-only policy.

### 11.1. Trace ID Links Do Not Grant Authorization

Data links from metrics/logs to Tempo can pass a trace ID. The backend must still verify the caller holds permission to access traces in that tenant/scope. Never treat a trace ID as a default capability token granting access, nor assume it is secret simply because it is hidden in a Table.

### 11.2. Control Data Before Writing Traces

Span attributes can expose identifiers or sensitive content if instrumented poorly. Sanitize/allowlist attributes at instrumentation or collector stages, and define retention and per-tenant permissions before sending to backends.

### 11.3. Metrics, Logs, and Traces Can Have Different Permissions

Permission to view request rates does not automatically grant permission to read log payloads or span attributes. Evaluate data and permissions for each signal independently.

## 12. URLs and Dashboard Variables: Why Inputs Cannot Be Trusted

Dashboard state is commonly passed via URLs and UI; an example link:

~~~text
/d/example-uid/service-health?var-environment=production&var-service=checkout&from=now-1h&to=now
~~~

In a lab, you can check how dashboards/queries respond when URL variables change. Yet **being able to edit a URL does not guarantee a user can read unauthorized data**: that depends on Grafana authorization and backend policies.

### 12.1. Never Treat URL Values as Trusted Identity

`var-team=payments` or `var-tenant=alpha` are inputs, not identity assertions trusted by the backend. Tenant policies must bind to an authenticated principal or verified credential.

### 12.2. Keep Sensitive Data Out of URLs

URLs can be exposed via:

- Browser history.
- Reverse proxy/access logs.
- Link-sharing features.
- Screenshots, tickets, or chats.
- Telemetry systems recording query strings.

Pass only non-sensitive selectors, time ranges, and essential context; avoid tokens, passwords, and PII.

### 12.3. Dashboard Links Are Not Privilege Escalation Paths

Links only navigate. The target page/datasource must still validate permissions. If someone lacks permissions for the target data, the system should deny or withhold data even when the URL holds valid variables.

## 13. Incident Scenario: Dashboard Shows Checkout Only While Backend Returns Whole Fleet

**Authorized lab assumption:** Prometheus backend holds metrics for checkout and payment. The Grafana datasource uses a credential permitted to query both services.

Initial design:

~~~text
Viewer A: user assigned solely to monitor checkout
Dashboard: Service health — Checkout
Hidden variable: service = checkout
Panel query: http_requests_total{service="$service"}
Data source credential: reads both checkout and payment
~~~

### 13.1. What the Dashboard Proves

The panel displays checkout for the active selection. It **does not** prove Viewer A is restricted to checkout by the backend.

### 13.2. Proper Verification

In a test environment, an administrator creates test account `Viewer A` and synthetic datasets A/B. Verify which scope the viewer can query across Grafana/datasource paths open to that role. Never probe unauthorized tenants or user data.

### 13.3. Fixing the Design

- Separate datasources/credentials by allowed scope, or use backend policies supporting real tenant/label isolation.
- Block unauthorized access at the datasource/gateway/backend.
- Retain hidden variables solely for default UX.
- Retest with the restricted account.

### 13.4. Conclusion

Hiding `service` only makes the dashboard appear fixed. **Access permissions must be governed by authenticated identity and policy**, not by control visibility.

## 14. Incident Scenario: Hidden Column Yet Query Still Fetches PII

Suppose the backend returns JSON logs:

~~~json
{
  "service": "checkout",
  "status": 500,
  "error_code": "PAYMENT_TIMEOUT",
  "customer_email": "lab-user@example.invalid"
}
~~~

The author builds a Table and hides the `customer_email` field. Viewers see only service/status/error_code.

### 14.1. The Problem

In this design, the email is still queried and can remain present in an intermediate processing stage or backend logs. Column-hiding config is not a mechanism guaranteeing sensitive field exclusion.

### 14.2. Better Design

An operational dashboard only needs:

~~~text
service | error_code | count | first_seen | last_seen
~~~

Write a query or pipeline outputting only needed aggregates; ensure the backend does not log/return emails for under-privileged roles. If raw logs hold PII, enforce redaction at source/ingest and separate access policies for raw data.

### 14.3. What to Test

- Actual queries sent to datasources.
- Result structure receivable by Viewer accounts.
- Permitted export/Inspect features.
- Email presence in datasources and retention.
- Outcomes for accounts lacking raw data permissions.

Never claim PII protection merely because a Table screenshot lacks the email column.

## 15. Hiding Does Not Mean Obfuscation or Encryption

Three completely distinct measures:

| Measure | Effect | Example |
| --- | --- | --- |
| Hide field | Omits plotting a column/series in visualization | Table hides `email` |
| Mask/redact | Replaces or strips content per policy prior to data release | `user@example.invalid` → `[REDACTED]` |
| Encrypt | Protects data confidentiality in storage/transit with keys and access controls | TLS, storage encryption |

### 15.1. UI Masking May Still Be Too Late

If the browser receives the full payload and merely renders `***`, anyone accessing the payload can read the original data. Masking/redaction must occur at a **trusted boundary before data reaches untrusted destinations**.

### 15.2. Encryption at Rest Does Not Replace Authorization

Backends may encrypt data on disk yet still decrypt and return content on valid queries under the credential's rights. You need encryption, authentication, authorization, and data minimization together.

### 15.3. Data Minimization Is the First Line of Defense

A field never collected or logged cannot leak via Grafana from that source. For metrics, use low-cardinality labels; for logs/traces, allowlist fields and strip secrets at instrumentation/collectors.

## 16. Protection Layers Actually Required

A dashboard can look clean by hiding controls, yet protective architectures require coordinated layers.

### 16.1. User Authentication

Every user or service account needs verified identity via an appropriate mechanism: SSO/OIDC/SAML (per deployment features), login, or a trusted identity provider. Authentication answers **who is calling**, not **what they may view**.

### 16.2. Permissions on Grafana Resources

Enforce least privilege across:

- Dashboards/folders.
- Organizations or tenant workspaces.
- Data sources and Query/Edit/Manage actions if supported by version/edition.
- Explore/APIs/service accounts.
- Alerting and other resources as needed.

Never look solely at Viewer/Editor labels; evaluate effective permissions across team/org/folder grants.

### 16.3. Backend Resource/Tenant Enforcement

Backends or trusted gateways must scope credentials to permitted data. In multi-tenant systems, enforce a tenancy model with backend-verified tokens/identities.

### 16.4. Filter Before Data Reaches Unauthorized Viewers

If policy forbids reading a field/stream/trace, block it at a trusted retrieval point or split data at ingestion. Client-side filters, CSS, query literals, or panel overrides are insufficient.

### 16.5. Auditing and Negative Testing

Log critical activity per system capability, monitor denials, and review unusual query scopes. More importantly: test that account A **cannot** obtain data B even when inputs vary within permitted interfaces.

## 17. Data Source-Level vs. Row/Label-Level Permissions

Two fundamentally different requirements:

1. **Data source-level:** Viewer A cannot query the Production Logs datasource.
2. **Row/label/tenant-level:** Viewer A can query a datasource yet may see only service/tenant A.

### 17.1. Data Source-Level Control

If each tenant has its own datasource and credential, organizations can grant permissions per datasource alongside backend policies. This is often the cleanest split when cross-tenant data mixing is unneeded.

Example:

~~~text
Grafana data source A → credential tenant A → backend data A
Grafana data source B → credential tenant B → backend data B
~~~

Yet if the same user holds query permissions on both A and B, a hidden variable on dashboard A still will not limit that user on datasource B.

### 17.2. Row/Label/Tenant-Level Control

When one datasource serves multiple tenants, backends must enforce tenancy or a filter policy bound to the principal. Features such as **label-based access control (LBAC)** exist in certain Grafana Enterprise/Cloud editions and specific plugins/backends; supported scope, execution paths, and licensing must be verified.

**Never treat arbitrary label filter expressions or ad hoc dashboard variables as LBAC.** Policies must be configured in a product-documented enforcement layer independent of client-supplied values.

### 17.3. Column/Field-Level Permissions

If a log field needs special clearance, consider storing it in a separate source, splitting streams, or enforcing field policies at ingestion/backend. Grafana Table hiding is a presentation control, not real column-level security.

### 17.4. "Deny" Must Be Testable

A passing test is not "field B is invisible in panel A." The true test is: **an account authorized only for A receives zero B data through any query feature the system lets that account use**.

## 18. Designing a Trusted Proxy or Gateway

In architectures with a reverse proxy/gateway, you can enforce:

~~~mermaid
flowchart LR
    U["Authenticated user"] --> G["Grafana"]
    G --> A["Trusted query/auth gateway"]
    A --> I["Identity + entitlement lookup"]
    I --> P{"Allowed tenant/resource?"}
    P -->|Yes| D["Metrics / Logs / Traces backend"]
    P -->|No| X["Deny request"]
    D --> R["Only authorized result"]
    R --> G
~~~

This diagram is a conceptual model, not vendor-specific configuration instructions. Key requirements:

- The gateway verifies caller, credentials, and policies.
- Mandatory tenant IDs or filters are decided by the trusted side.
- Clients cannot assert a new tenant via headers/parameters to gain permissions.
- Backends expose no bypass paths around the gateway when policy mandates it.
- Audit logs record sufficient context without capturing secrets or sensitive payloads.

### 18.1. Avoid "Filtering via String Replacement"

A proxy naively splicing selectors into query strings easily breaks on complex queries, subqueries, or query-language changes. Use official enforcement mechanisms in the backend/plugin/gateway or a layer engineered and tested as a security boundary; never rely on ad hoc regex string replacement.

### 18.2. Never Trust Client-Supplied Tenant Headers

When backends rely on tenant headers, the receiving component must validate exactly who may assert each tenant ID. Neither browsers nor end users should freely pick another tenant via query strings/headers and have it treated as authorization.

## 19. Public Dashboards, Anonymous Access, and Snapshots

Dashboard sharing has multiple modes, each carrying distinct risks depending on Grafana version/edition/configuration.

### 19.1. Internal Link Sharing

An internal dashboard URL normally **grants no permissions**. Recipients still require authentication and matching rights. Still, URLs can carry service/environment/time-range variables, so keep sensitive details out of query parameters.

### 19.2. Anonymous Access

If a Grafana instance enables anonymous access, clearly define the anonymous role and datasource scope. Never assume hidden variables prevent anonymous visitors from querying outside the display frame.

### 19.3. Public Sharing

Some Grafana deployments support public/external sharing limiting UI and access per mode. Verify **which data and queries are published**; never infer from hidden controls that underlying data stays private.

### 19.4. Snapshots

Snapshots can embed or fix data shared at creation time depending on feature/mode. After publishing an image/snapshot or sending it externally, deleting panels or hiding fields on the source dashboard **does not guarantee recalling downloaded or cached copies**.

### 19.5. Embedded Dashboards

Iframes or portal embeds must still respect auth models, cookies/SSO, CORS/CSP, and relevant datasource permissions. Hiding Grafana menus or embedding the UI does not make data "portal-only."

### 19.6. Checklist Before Sharing Outside the Team

- Who is the recipient and are they authenticated?
- Which datasources can they query?
- Does the URL contain secrets/PII?
- Does the dashboard have panels or data links pointing to sensitive data?
- Are you using an authenticated link, public view, anonymous access, or snapshot?
- Can links/permissions be revoked and exported copies handled?

## 20. Dashboard JSON, Provisioning, and Configuration Copies

Dashboard JSON can hold:

- Datasource references and panel queries.
- Variables, default values, labels, links, and transformations.
- Titles, descriptions, and annotations.
- Service/environment parameters.

An exported dashboard JSON does not imply plaintext credentials appear inside; many connection fields use dedicated secure storage. However, **never place secrets in queries, variable defaults, URLs, or dashboard metadata** since those appear in exports.

### 20.1. Hiding a Variable Does Not Hide Its Name or Value from the Definition

Hiding the UI control does not remove the variable configuration from the dashboard definition. Anyone permitted to view/export/edit JSON can read values/queries within their access level.

### 20.2. Provisioning Can Overwrite UI Changes

When dashboards are managed from Git/files/provisioning, editing a panel or hiding a field in the UI may not survive the next sync. Security decisions must be managed in source configs and backend policies rather than relying on temporary UI tweaks.

### 20.3. UIDs Are Identifiers, Not Secrets

Dashboard UIDs, datasource UIDs, folder UIDs, and trace IDs should never be treated as access-granting secrets. Knowing an identifier is insufficient if authorization is solid; conversely, hiding an identifier does not fix overly broad backend permissions.

## 21. Alerting and Reporting Need Not Match Panel Display

A panel might hide a field or series, yet rules/queries used for alerting or reporting can follow different configurations:

- Alert rules can use separate datasources and queries.
- Reporting can render dashboards/snapshots under a different service permission.
- Data links can open sources with broader selectors.
- Scheduled exports or automation can run under a differently scoped service account.

### 21.1. Never Assume Alerts Inherit Hidden Fields

Hiding a series on a Time series does not mean alert rules exclude that series, nor prove alert notifications omit sensitive labels. Inspect alert rules, annotation templates, and notification payloads independently.

### 21.2. Service Accounts Require Least Privilege

Accounts running provisioning, reporting, or automated queries are sometimes granted broad access to run in the background. Restrict tokens, scopes, rotation, and output storage. Never use admin tokens for jobs needing only single-tenant reads.

### 21.3. Audit Report Recipients

If email/chat reports leave the team, check who receives them and what appears in images, tables, or links. Dropping a column from a dashboard does not automatically drop PII from another export/report.

## 22. Classifying Data Before Granting Dashboard Access

A safe plan distinguishes sensitivity levels and usage.

| Data type | Examples | Preferred handling |
| --- | --- | --- |
| Public/operational aggregates | Public service requests/s | Dashboard with appropriate permissions |
| Internal infrastructure metadata | Instance IP, namespace, cluster | Restrict to need-to-know |
| Sensitive application details | User email, account identifier, request body | Avoid indiscriminate collection; redact/split access |
| Credentials/secrets | Authorization header, API token | Keep out of telemetry; rotate if exposed |
| Security events | Authentication failures, access logs | Narrow permissions, audit, and retention |

### 22.1. Logs/Traces Can Escalate Sensitivity

A metrics dashboard holds only request counts. Adding a data link to raw logs shifts the exposure surface to payloads or stack traces containing PII. Evaluate log permissions independently even when links sit on non-sensitive panels.

### 22.2. Lifecycle Data Minimization

Apply across:

1. Instrumentation (never emit unneeded values).
2. Collector/pipeline (sanitize, drop/redact).
3. Storage/tenant (separation, retention).
4. Query/API (authorization, auditing, limits).
5. Presentation/export (least exposure, controlled sharing).

**Presentation is the final layer—never the first or only defense.**

## 23. Safe Testing Method with Synthetic Data

Create two authorized test datasets:

~~~text
Tenant A / Service checkout:
  http_requests_total{service="checkout",test_tenant="alpha"} = ...
  log: {"service":"checkout","case":"ALPHA_TEST"}

Tenant B / Service payment:
  http_requests_total{service="payment",test_tenant="beta"} = ...
  log: {"service":"payment","case":"BETA_TEST"}
~~~

`test_tenant` here is merely a simulated label for testing; **real tenancy must be enforced by the backend/gateway**, not just by attaching labels.

### 23.1. Use Scoped Test Accounts

- `viewer_alpha`: permitted to read A only.
- `viewer_beta`: permitted to read B only.
- `admin_test`: authorized to inspect config in the lab environment.

Never use real personal accounts or third-party production tenants to test privilege boundaries.

### 23.2. Positive Testing

`viewer_alpha` opens dashboard A and sees metrics/logs A. Queries are permitted by the backend; links work properly.

### 23.3. Negative Testing

Using query paths permitted by lab policy, attempt to request resources belonging to B. **Expected:** denied or zero B data returned. Never treat the absence of B in a dropdown as sufficient.

### 23.4. Testing Hidden Variables and Fields

Hide variable `service` and field `case`, then compare:

- Queries sent to the backend.
- Datasource permissions per account.
- Presence/absence of data in responses per authorization.
- Final rendering.

If hiding a field leaves the upstream query still fetching it, record a data-minimization finding rather than treating it as an out-of-scope exploit.

### 23.5. Document Outcomes

Record Grafana edition/version, datasource plugin/version, backend tenancy config, test accounts, query scopes, and evidence. Permission conclusions apply only to the tested configuration.

## 24. Permission Test Matrix

| Account / scenario | Data A | Data B | Expected result |
| --- | --- | --- | --- |
| Viewer A queries A in scope | Allowed | Not requested | PASS |
| Viewer A attempts query B via permitted path | Irrelevant | Denied / zero data returned | PASS |
| Viewer B queries B in scope | Not requested | Allowed | PASS |
| Viewer B attempts query A | Denied / zero data returned | Irrelevant | PASS |
| Viewer A edits variable/URL to B | Permissions unchanged | Denied / no B data | PASS |
| Viewer A follows data link to logs B | Irrelevant | Denied unless granted | PASS |
| Viewer A opens snapshot/public view | Cleared data only | Zero forbidden data | PASS |
| Report/export under service account | Account's scope only | No unintended escalation | PASS |
| Direct backend access (if lab permits) | Per token A | Token A cannot access B | PASS |

**PASS** in the table above represents target acceptance criteria, not observed test outcomes of a real Grafana instance.

### 24.1. Interpret "No Data" Carefully

No data can result from missing metrics, wrong time ranges, label mismatches, or lacking permissions. To confirm authorization, inspect denial statuses and applied policies/credentials; never use No data alone as proof.

### 24.2. Test Both Data Sources and Presentation

A test verifying only "the email column is absent from the Table" fails to check raw log storage, query responses, or exports. Conversely, proper backend denial accompanied by a dashboard error may simply need UX polish without compromising security.

## 25. When Should Multiple Teams Share One Dashboard?

Dashboard reuse and data security must be designed together.

### 25.1. Share One Dashboard When:

- Teams are all authorized to query the relevant dataset.
- Backend and Grafana permissions are properly configured.
- Variables switch services/environments without misrepresenting permissions.
- Datasource scopes are consistent, verified with positive/negative cases.

### 25.2. Reuse the Template Yet Deploy Separately When:

- Production/staging enforce distinct access policies.
- Tenants A/B require hard isolation.
- Metrics can be shared while raw logs/traces cannot.
- One service carries special PII/security metadata.
- The backend lacks narrow enough enforcement inside one shared datasource.

### 25.3. Split Deployment Architecture Example

~~~text
Same dashboard template (Git)
       ├─ Grafana Org A → Data sources A → Backend Tenant A
       └─ Grafana Org B → Data sources B → Backend Tenant B

Visible variables may be the same.
Credentials, tenancy and effective permissions differ.
~~~

The key takeaway is that **reusing a dashboard definition** never forces **sharing permissions or backend credentials**.

## 26. Incident Workflow: Suspected Data Exposure via Dashboard

If a dashboard is discovered querying sensitive data even behind a hidden field, neither jump straight to assuming a confirmed leak nor assume hiding the field suffices. Investigate per security workflows.

### Step 1 — Scope the Impact

Dashboard UID/folder, panels, datasources, users/teams with access, time ranges, and involved sensitive data.

### Step 2 — Inspect Queries and Sources

Review query definitions and backend responses using an authorized inspection account. Distinguish data residing in the backend, queried by Grafana, delivered to a component, and actually accessed by a person.

### Step 3 — Audit Sharing Channels

Anonymous/public sharing, snapshots, emailed reports, URLs in runbooks/chats, and exports. Inspect permission changes and audit logs if available.

### Step 4 — Narrow Access Under Control

With proper operational rights, update backend/datasource policies, pause risky public links, restrict service accounts, or rotate credentials per incident procedures. Avoid deleting logs needed as investigation evidence.

### Step 5 — Fix Data at the Source

Stop emitting PII/secrets in instrumentation; fix collector redaction/retention per workflow. Never just flip a Field override to Hide.

### Step 6 — Retest

Use test identities A/B and negative cases to confirm backends return zero out-of-scope data. Explicitly document any unverified paths rather than declaring "all safe" merely because the updated UI looks clean.

### Step 7 — Document and Prevent Recurrence

Update dashboard guidelines, code review checklists, provisioning templates, alert/report controls, and access runbooks.

## 27. Guided Lab Exercise

**Objective:** prove with synthetic data that hiding variables/fields alters the UI only, while actual permissions are governed by authorization layers.

**Prerequisites:** Grafana lab with Prometheus/Loki/Tempo or compatible sources; learners permitted to set up two synthetic data scopes. Admin support to create test accounts with differing permissions. Never run tests on unauthorized systems/tenants.

### Part A — Build Sample Dashboard

1. Emit test metrics/logs for `checkout` and `payment`.
2. Create a dashboard with Query/Custom variable `service`.
3. Create a PromQL Time series using `service`.
4. Create a Table with operational columns plus a synthetic `test_note` field.
5. Verify raw queries and data using the lab admin account.

### Part B — Test UI Hiding

6. Switch `service` to hidden mode if supported by your version.
7. Capture before/after screenshots confirming the dropdown vanishes.
8. Use a transformation or field option to hide the `test_note` column.
9. Check whether the chart still runs the exact same query.
10. Compare query configurations before/after; clearly document what changed only in visualization.

### Part C — Evaluate Permissions

11. Log in as `viewer_alpha`, permitted only data A.
12. Verify page A works cleanly.
13. Within permitted test features, attempt selecting/requesting data B per lab scenario.
14. Record deny/No data statuses and actual policies; never conclude solely from No data.
15. Repeat with `viewer_beta`, swapping A and B.
16. Inspect datasource credentials and backend tenant scopes with the lab admin.
17. Confirm hiding variables/columns did not alter backend policies.

### Part D — Sharing and Navigation

18. Create an internal link containing `var-service=checkout`.
19. Test the link as Viewer A and Viewer B; confirm authorization does not change via URL.
20. If the lab enables public/snapshots, use synthetic data and assess exactly what content becomes published.
21. Test data links to Loki logs or Tempo traces per permissions, if present.
22. Verify simulated exports/reports contain no unpermitted fields.

### Part E — Improve the Design

23. Edit queries so **unneeded fields are never fetched**.
24. Ensure backends/gateways deny out-of-scope callers.
25. Keep variable hiding strictly for UI simplification if still useful.
26. Write a report citing query evidence, permissions, responses, and remaining risks.

### Acceptance Table

| Criterion | Evidence | Outcome |
| --- | --- | --- |
| Dashboard scope | Queries/variables identified | PASS / FAIL / NOT TESTED |
| Hidden variable | UI-only change, not used as policy | PASS / FAIL / NOT TESTED |
| Hidden field | Query/data scope verified separately | PASS / FAIL / NOT TESTED |
| Grafana permissions | Effective roles/resources clear | PASS / FAIL / NOT TESTED |
| Data source permission | Account scope verified | PASS / FAIL / NOT TESTED |
| Backend tenancy | Tenant A/B genuinely enforced | PASS / FAIL / NOT TESTED |
| Negative test | Viewer A receives zero B data | PASS / FAIL / NOT TESTED |
| URL manipulations | URL values grant no extra rights | PASS / FAIL / NOT TESTED |
| Loki/Tempo | Separate log/trace permissions if present | PASS / FAIL / NOT TESTED |
| PII minimization | Sensitive fields omitted when unneeded | PASS / FAIL / NOT TESTED |
| Sharing | Public/snapshot/export reviewed | PASS / FAIL / NOT TESTED |
| Evidence | Includes queries, version, roles, real outcomes | PASS / FAIL / NOT TESTED |

## 28. Self-Assessment Questions

### Question 1

A dashboard hides the `environment` variable and defaults to `production`. Can you be sure users cannot query staging?

**Hint:** No; hiding a variable is UX. Permissions depend on Grafana/datasource/backend authorization.

### Question 2

Does hiding `customer_email` with Organize fields guarantee the backend never returns emails?

**Hint:** No. The query may already fetch the field; reduce data at the source or enforce trusted query/response policies.

### Question 3

How does Dashboard Viewer permission differ from data source permission?

**Hint:** One governs viewing/editing dashboard resources; the other governs querying data sources where supported.

### Question 4

If Grafana uses a shared backend credential, does the backend automatically know who each Grafana viewer is?

**Hint:** No. Verify the authentication/identity propagation architecture.

### Question 5

Is the label selector `service="checkout"` a Prometheus security policy?

**Hint:** No. It is a query filter. Policies belong in a trusted auth/backend layer.

### Question 6

Loki uses `X-Scope-OrgID`. Should browsers be allowed to send arbitrary tenant IDs?

**Hint:** No. Tenants must be validated by an authenticated/trusted gateway per permissions.

### Question 7

Why shouldn't a Trace ID in a URL be treated as an access-granting secret?

**Hint:** Knowing an identifier never replaces authentication/authorization; the backend must still check trace/tenant permissions.

### Question 8

Does No data when Viewer A searches for B prove RBAC works?

**Hint:** Not necessarily; selectors, time ranges, or missing metrics can cause it. Check deny policies and prepared test cases.

### Question 9

Once a snapshot is shared, does hiding a field in the source dashboard retract published data?

**Hint:** No guarantee; manage public/snapshot links, caches, and recipients directly.

### Question 10

When should the same dashboard JSON deploy as two separate dashboard instances instead of sharing one URL?

**Hint:** When backend tenants/permissions and environments demand hard isolation; reuse definitions while separating credentials/policies.

## 29. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Hiding the `service` variable and claiming users only read that service | False authorization assumption | Backend/datasource policies and negative tests |
| Setting a `Constant` variable as tenant | Treating constants as security locks | Bind tenancy to authenticated identity |
| Hiding email in a Table while still querying raw fields | Data remains retrievable | Data minimization and trusted filtering |
| Treating panel visibility as permission | Overlooks alternate query paths | Audit all permitted query paths |
| Assuming Dashboard View implies permission on all datasources | Confuses resource permissions | Inspect effective datasource permissions |
| Shared Grafana backend token reads entire fleet while variables split services | Backend scope too broad | Least privilege/tenant separation |
| Using `service=checkout` in PromQL as policy | Selectors can change in other queries | Backend/gateway enforcement |
| Using a Loki tenant label instead of tenant authorization | Tenants can mix | Trusted tenant auth layer |
| Trusting client-supplied `X-Scope-OrgID` headers | Tenant spoofing if proxy trusts blindly | Validate/set at trusted gateway |
| Hiding span attributes in UI while instrumentation emits secrets | Secrets sit in Tempo | Sanitize before ingest |
| Passing API tokens in `var-token` | Leaks via URLs/history/logs | Keep secrets out of variables |
| Treating public links like internal links | Unauthorized audience exposure | Review sharing modes and exposure |
| Assuming old snapshots vanish after editing dashboards | Shared copies persist | Govern snapshots/exports/retention |
| Treating No data as proof of denial | Unreliable positive/negative tests | Inspect auth policies and query status |
| Inspecting screenshots only | Misses data plane | Inspect queries/responses per role |
| Assuming all Viewers freely access Explore/APIs | Wrong permission assessment | Verify edition/version/effective roles |
| Assuming absent Explore button guarantees safety | Ignores backend scope | Datasource/backend enforcement |
| Editing provisioned dashboards in UI without updating source | Config reverts | Update Git source of truth |
| Testing on out-of-scope tenant data | Policy violation | Use authorized environments/data only |

## 30. Pre-Handoff Checklist

- [ ] Clearly distinguish hidden variables/fields from authorization policies.
- [ ] Identified sensitive data across metrics/logs/traces.
- [ ] Queries omit fields unneeded for operations.
- [ ] Logs/traces sanitized at instrumentation/ingestion where needed.
- [ ] Emails, user IDs, tokens, and trace IDs excluded from dangerous metric labels.
- [ ] Dashboard/folder/org permissions audited.
- [ ] Datasource permissions/edition/version verified in reality.
- [ ] Shared backend credentials and token scopes documented.
- [ ] Backend/trusted-gateway tenant isolation verified.
- [ ] Clients cannot choose unauthorized tenant IDs.
- [ ] `environment`/`tenant`/`service` variables never used as security boundaries.
- [ ] Negative tests confirm account A receives zero B data.
- [ ] No data alone never treated as proof of denial.
- [ ] Permitted query paths audited: panels, Explore, APIs, exports as applicable.
- [ ] Hidden fields not confused with redaction.
- [ ] Data links to Loki/Tempo obey destination source permissions.
- [ ] Public/anonymous/snapshot/embedding reviewed if used.
- [ ] URLs hold no secrets or sensitive identifiers.
- [ ] Service accounts/reporting/alerting follow least privilege.
- [ ] Dashboard JSON/provisioning embeds no secrets in plain metadata.
- [ ] Clear audit evidence and owner accountability documented.
- [ ] Permission tests executed on actual version/edition.
- [ ] Lab results separated from production results.
- [ ] Never claim backend protection merely because the UI hides a control.

## 31. References

- [Grafana: Dashboard and folder permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/) — dashboard/folder authorization and sharing.
- [Grafana: Role-based access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/) — RBAC model, resource scopes, and version/edition limits.
- [Grafana: Configure variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/) — variable types, hidden controls, and template selection.
- [Grafana: Configure transformations](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — transformations altering presentation/data frames.
- [Grafana: Sharing dashboards](https://grafana.com/docs/grafana/latest/dashboards/share-dashboards-panels/) — links, snapshots, and supported sharing modes.
- [Grafana: Data source management](https://grafana.com/docs/grafana/latest/datasources/) — connecting and administering data sources.
- [Grafana Loki: Multi-tenancy](https://grafana.com/docs/loki/latest/operations/multi-tenancy/) — tenant identity and request model.
- [Prometheus: Security model](https://prometheus.io/docs/operating/security/) — security assumptions, endpoints, and operational responsibilities.
- [Grafana Tempo: Security](https://grafana.com/docs/tempo/latest/operations/security/) — securing trace systems.

URLs, menu labels, and RBAC/LBAC capabilities in documentation can differ across Grafana OSS, Enterprise, Cloud, and plugin versions. This lesson provides evaluation models and testing procedures; it does not assert that any specific Grafana instance deploys all listed controls.

## 32. Key Takeaways

**Hiding a variable, column, series, or panel changes only what the viewer sees; it does not alter the permissions an account holds against data sources and backends.** Even when `service=checkout` or `environment=production` is hidden from the UI, actual queries and permissions must still be verified independently. If a Table hides a sensitive field, that does not prove the field was not collected, queried, transmitted, or stored elsewhere.

In Grafana systems combining Prometheus, Loki, and Tempo, proper protection begins with **data minimization**, followed by **authentication, authorization, backend tenant separation, least-privilege credentials, auditing, and negative testing**. Dashboard/folder permissions, datasource permissions, and backend policies address distinct scopes; understand your exact deployment model. When multiple teams must not read the same data, reuse one dashboard definition while deploying with isolated sources, credentials, and tenants.

The final test criterion is never "does the viewer see a dropdown or sensitive column?", but rather **"can someone authorized only for A obtain B data through any valid query path the system allows them to use?"** Only a policy enforced at a trusted boundary and verified through testing answers that question.