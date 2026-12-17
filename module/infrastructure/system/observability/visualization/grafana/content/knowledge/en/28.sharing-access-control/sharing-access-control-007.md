# Distinguishing Folder and Dashboard Permissions from Data Source Query Permissions

> **Chapter:** Sharing and Access Control  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, access control, and provisioning to analyze system incidents.

An operations team places the **Payments | Error investigation** dashboard inside the **Payments Restricted** folder and grants View access only to the Payments team. Administrators assume someone on the Checkout team—who cannot see this dashboard—also cannot read payment data in Prometheus or Loki. However, in Grafana's default configuration, **dashboard viewing permissions and datasource query permissions are two separate mechanisms**. If that user still holds permission to query the same datasource, they can query whatever data the backend permits through other valid query paths, even without permission to view the Payments dashboard.

Conversely, someone with View permission on a dashboard may not be able to view all panels: if the Prometheus/Loki/Tempo datasource has restricted Query permissions, panels can report access errors. **A dashboard link does not grant view permissions; dashboard view permissions do not automatically grant Query on a restricted datasource; Query permissions do not automatically grant dashboard edit permissions.**

This lesson focuses on three protection layers frequently confused with one another:

1. **Folder permissions:** who can browse, view, edit, and administer a branch of Grafana resources?
2. **Dashboard permissions:** who can view, edit, or manage permissions on a specific dashboard?
3. **Data source query permissions:** who can send queries through a datasource, regardless of which dashboard originates the query?

Beyond these three layers, **backend authorization, tenant isolation, and label-based access control** determine what data is actually returned. This is crucial in observability: one Prometheus datasource may hold metrics for many services; Loki may hold sensitive logs; Tempo may hold identifying attributes.

**Learning Outcomes:** Learners can map the three-layer permission boundary; explain folder inheritance and effective dashboard permissions; recognize default datasource query access; distinguish Grafana OSS vs. Enterprise/Cloud; inspect Data source Query/Edit/Admin; distinguish RBAC/LBAC/backend tenancy; design least-privilege access for metrics/logs/traces; test with representative accounts; and troubleshoot situations where a dashboard renders yet queries are denied or a dashboard is hidden while the datasource remains queryable.

## 1. Three-Layer Permission Model

~~~mermaid
flowchart TD
    U["User / team / service account"] --> F{"Folder permission?"}
    F -->|"View or higher"| D{"Effective dashboard permission?"}
    F -->|"Insufficient"| X["Cannot browse folder or dashboard"]
    D -->|"Sufficient View"| P["Panels are displayed"]
    D -->|"Insufficient"| Y["Cannot open dashboard"]
    P --> Q{"Datasource Query permission?"}
    Q -->|"No"| ERR["Panel reports query/permission error"]
    Q -->|"Yes"| B{"Backend token / tenant / LBAC allows data?"}
    B -->|"No"| DENY["403 / No data / scoped limit, depending on backend"]
    B -->|"Yes"| OK["Data returned and visualized"]
    U --> API["Other valid query path"]
    API --> Q
~~~

This diagram illustrates checks that must hold—**not that every API request passes sequentially through folders and dashboards**. Someone able to call the datasource query API or use a permitted UI path can reach the Query check without opening a specific dashboard. That is precisely why **folder/dashboard permissions never replace datasource permissions**.

### Three Independent Questions

| Question | Relevant permission | Verification signal |
|---|---|---|
| Can the user see the folder holding the dashboard? | Folder View/Edit/Admin | Browsable under Dashboards |
| Can the user open or edit the dashboard? | Effective dashboard View/Edit/Admin | Dashboard opens; Save/Edit matches role |
| Can the user send PromQL/LogQL/TraceQL via the datasource? | Datasource Query/Edit/Admin, RBAC, and backend auth | Query succeeds, 403, or scoped results |

A user may **not** see a sensitive dashboard and **still** query a shared datasource. A user may **view** a dashboard yet be unable to query a restricted datasource. Checking only one column is never sufficient for security.

## 2. Resources, Roles, and Permissions Are Not One Concept

Grafana provides **basic organization roles** such as Viewer, Editor, and Admin. In addition, users can receive grants directly or via teams; Enterprise/Cloud support fine-grained RBAC with fixed/custom roles and action scopes.

| Tier | Example object | Permission/control |
|---|---|---|
| Organization role | Viewer / Editor / Admin | Baseline permissions within an organization |
| Team membership | Checkout Team / Payments Team | Group-based grants |
| Folder grant | View/Edit/Admin on Payments Restricted | Inherited down to subfolders/dashboards |
| Dashboard grant | View/Edit/Admin on a specific dashboard | Resource-level dashboard permissions |
| Data source permission | Query/Edit/Admin for Loki Payments | Datasource operations |
| Data source RBAC scope | `datasources:query` per source | Supported action/scope controls |
| Backend authorization | Tempo tenant or Loki access policy | Which records the backend returns |

### "Editor" Does Not Mean "Edit Everything"

Even with the Editor basic role, actual permissions still depend on folder grants and applied RBAC policies. When an Editor already holds Edit from a parent folder or general rule, adding a View-only rule on a child dashboard **does not downgrade the higher grant**. To truly restrict editing, audit all effective permissions rather than just the direct rule on the dashboard.

### "Viewer" Does Not Mean "Cannot Query Data"

Per Grafana documentation, users in an organization—including Viewers—can **Query the organization's datasources** by default. That does not mean Viewers automatically have full Explore UI access like Editors; permission to use a UI surface and permission to send queries through a datasource are distinct permissions. Never assume a datasource is protected merely because a Viewer lacks the Explore menu.

## 3. What Do Folder Permissions Govern?

Folders are the organizational and access-control unit for dashboards and certain related Grafana resources. Permissions set on a folder apply to the **folder, its subfolders, and resources inside**, including dashboards and supported objects such as Library panels, alert rules, and annotations.

### Three Permission Levels

| Level | Typical capabilities |
|---|---|
| **View** | View folder, dashboards, and permitted resources inside |
| **Edit** | View + create/edit dashboards and multiple resources inside the folder; manage content per supported features |
| **Admin** | Edit + manage folder/dashboard permissions where allowed |

Exact action names vary by resource type, version, and edition. Do not treat Edit as merely "changing chart colors": per current Grafana docs, Edit on a folder can cover creating subfolders and deleting/modifying several resources. Grant folder Edit deliberately.

### Folder Tree Example

~~~text
Operations
├── Shared Dashboards
│   ├── Fleet Overview
│   └── Availability
├── Checkout Team
│   ├── Service Monitoring
│   └── Incident Diagnostics
└── Payments Restricted
    ├── Service Monitoring
    └── Sensitive Logs
~~~

If team `All-Editors` holds Edit on `Operations`, they **inherit Edit** down into `Payments Restricted`. Adding a View rule or deleting an Edit rule on the child folder does not block the parent grant.

### Inheritance Principle

> **Permissions flow downward from parent folders; a lower grant on a child cannot negate a higher grant on a parent.**

If a group must not view Payments resources, avoid placing them under a parent folder where that group already has View/Edit. Design the folder hierarchy to reflect **security boundaries** at the proper level from the start.

## 4. What Do Dashboard Permissions Govern?

Dashboard permissions apply to **one specific dashboard**. They can grant View/Edit/Admin to a user, team, or role lacking an inherited folder grant, or add higher permissions where appropriate.

### How to Interpret

| Task | Folder permission | Dashboard permission |
|---|---|---|
| Let a whole team view dashboards in a branch | Ideal | Requires many grants per dashboard |
| Grant Edit on one dashboard to a Viewer | Possible, but affects entire folder | Appropriate if no conflicting inherited rules |
| Manage permissions across all dashboards in branch | Folder Admin | Does not replace branch-wide management |
| Downgrade Edit inherited from folder | Cannot via child folder | Cannot negate higher inherited grant |
| Block Loki queries outside the dashboard | No | No |

### Effective Permissions and "Highest Grant Wins"

Per Grafana docs, **a user receives the highest permission level among all applicable grants for a resource**, considering organization role, team, folder, and dashboard. For example:

- Viewer receives team Edit on a dashboard → gains Edit on the dashboard.
- Viewer has team Admin and direct user View → Admin still applies.
- Editor gets Edit from org role or folder → individual View rule does not downgrade to View.
- Organization Admin cannot be blocked by putting a lower rule on a dashboard.

Permissions can get complex under custom RBAC; verify effective permissions in your actual deployment.

### Watch Out When Folder Permissions Already Exist

Dashboard permission management docs state that if someone already receives access via a folder, assigning a direct dashboard rule cannot override the inherited rule downward. Structuring folders around permission groups early is generally safer and easier to audit than mixing many per-dashboard individual rules.

## 5. Data Source Query Permissions Are a Separate Boundary

Prometheus, Loki, and Tempo are configured as **Grafana data sources**. One dashboard can hold multiple panels, each querying one or more datasources. Permission to view a dashboard does not grant every permission on every datasource.

### Data Source Permissions: Query, Edit, Admin

| Datasource level | Capabilities |
|---|---|
| **Query** | Execute queries through the datasource |
| **Edit** | Query and modify datasource settings, including allowed admin operations |
| **Admin** | Edit rights + manage datasource permissions |

Distinguish clearly:

- **Dashboard Edit:** modify panel queries/visualizations inside a dashboard where you hold Edit.
- **Datasource Edit:** modify datasource settings (URL, authentication, query settings, etc.), which is far more sensitive.
- **Datasource Query:** allowed to submit queries; does not mean reading every tenant if the backend enforces authorization.

Someone with only Dashboard Viewer can still Query an authorized datasource. Someone with Dashboard Editor cannot automatically Edit datasources.

### Edition-Dependent Features

Per current Grafana docs, **data source permissions** with per-source Query/Edit/Admin are a **Grafana Enterprise and Grafana Cloud** feature. Do not assume Grafana OSS includes an equivalent Permissions tab or granular datasource RBAC.

**Critical default:** unless appropriate restrictions are implemented, Grafana docs note that *any user in an organization can Query any datasource belonging to that organization*, even if that source does not appear in any dashboard the user is allowed to open.

This is why the lesson separates **protecting the display UI** from **protecting queried data**.

## 6. Counterintuitive Example: Hidden Dashboard Yet Queryable Data

Suppose an organization has:

~~~text
Grafana Organization: Main

Folder: Payments Restricted
  - Dashboard: Payments | Incident | Logs
  - View: payments-team
  - Edit: payments-maintainers

Datasource: loki-shared
  - Contains logs for both checkout and payments
  - Datasource Query remains open to the organization by default
~~~

A Viewer in `checkout-team` cannot see the Payments Restricted dashboard. However, if a valid query path exists to `loki-shared` and the backend does not restrict by team/tenant, the user can read whichever logs the datasource's credentials permit.

### Two Separate Checks

1. **Dashboard navigation test:** can the user open the Payments dashboard? → No.
2. **Datasource authorization test:** can the user Query `loki-shared` with a Payments selector? → Depends on datasource/backend policy; **not automatically blocked by lacking dashboard View**.

Never build a "permission-test dashboard" opening sensitive production data. Test with approved canary data/lab tenants using representative roles.

## 7. Reverse Case: Dashboard Opens Yet Panel Query Fails

Suppose:

~~~text
Folder: Shared Operations
  - View: oncall-team

Dashboard: Fleet Overview
  - Panel A uses prometheus-shared
  - Panel B uses loki-sensitive
  - Panel C uses tempo-prod

Data source permissions:
  - prometheus-shared: oncall-team can Query
  - loki-sensitive: only security-team can Query
  - tempo-prod: oncall-team can Query
~~~

Someone on `oncall-team` opens Fleet Overview, yet Panel B shows an access denied error. Panels A and C succeed. This does not prove dashboard permissions are misconfigured; it reflects **insufficient datasource Query permission** or backend authorization denial.

### Do Not Confuse Error Types

| Symptom | First place to check |
|---|---|
| Dashboard missing from list and URL blocked | Folder/dashboard effective permissions |
| Dashboard opens yet one panel returns 403 | Data source Query, RBAC, and backend credentials |
| Panel says No data without permission errors | Label/tenant selector, time range, retention, sampling |
| Panel returns 401/403 after switching datasource | Data source permissions, token/tenant of new source |
| Admin sees data yet Viewer does not | Compare effective permissions; do not conclude data is lost |

"No data" differs from "Forbidden" and from "Error executing query." Use Query Inspector/Explore when authorized to read exact responses/errors before acting.

## 8. Comparing Grafana OSS, Enterprise, and Cloud

| Feature | Grafana OSS | Grafana Enterprise/Cloud |
|---|---|---|
| Basic roles Viewer/Editor/Admin | Yes | Yes |
| Folder permissions and inheritance | Yes | Yes |
| Dashboard permissions | Yes | Yes |
| Separate Data source Query/Edit/Admin restrictions | Not an equivalent OSS feature per docs | Yes, per current docs |
| Granular action/scope RBAC, fixed/custom roles | Limited to basic roles | Yes, per edition/entitlement |
| Label-Based Access Control on data | Not built-in | Available on supported sources per edition/backend |
| Backend token/tenant isolation | Designed independently at backend/proxy | Still required to evaluate |
| External/public sharing | Options depend on deployment | Cloud/Enterprise and feature availability dependent |

Never assume from a version number like "Grafana 12/13" that every Enterprise feature is active. Check **edition, license, Grafana Cloud plan, plugin/datasource version, and organizational policy** before putting UI steps into a runbook.

### Self-Managed Environments Without Granular Datasource Permissions

In OSS-only environments, if one team must be blocked from querying another team's data, enforce at layers that actually isolate:

- Backend/tenant authorization with narrowly scoped tokens.
- Separate tenants or separate Grafana instances/organizations per security boundary.
- Dedicated datasources with credentials unable to reach out-of-scope data.
- Appropriate proxy/backend access policies and network controls.
- Never rely on hiding the Explore menu or dashboard URLs.

Verify the actual architecture; a datasource holding a broad service token cannot be considered safe merely because a dashboard defaults `service=checkout`.

## 9. Illustrative Effective Permissions Table

Assume Grafana Enterprise/Cloud with datasource permissions configured.

| User | Folder View | Dashboard View | Datasource Query | Result |
|---|---|---|---|---|
| A | Yes | Yes | Yes | Opens dashboard and queries cleanly if backend allows |
| B | No | No | Yes | Cannot open dashboard; Query may still work via other paths |
| C | Yes | Yes | No | Opens dashboard, yet panel querying datasource is denied |
| D | Yes | Edit | Yes | Edits dashboard and queries; cannot automatically edit datasource |
| E | Folder Admin | Dashboard Admin | No | Manages dashboard; querying restricted datasource still needs its own grant |
| F | Yes | Yes | Yes, yet backend restricts tenant | Sees only data permitted by backend |
| G | Yes | Yes | Yes, yet time range past retention | No data, not necessarily lacking permissions |

**This table is an educational model**, not a substitute for evaluating real effective grants. Users can inherit extra rights from org roles, teams, or custom RBAC; verify all sources.

### Explaining Case B

In default Grafana, datasources may remain queryable by Viewers in the organization. "Cannot see dashboard" only blocks that page—**it does not guarantee data separation**.

### Explaining Case E

Dashboard/folder administration does not equal datasource Query permission if the org restricts Query. Someone managing dashboard content without clearance for sensitive logs must still be blocked at the datasource/backend layer.

## 10. Configuring Folder Permissions via UI

Try in a lab environment with appropriate permissions:

1. Go to **Dashboards**.
2. Locate the target folder.
3. Open the folder menu or folder detail view.
4. Select **Manage permissions** (or Permissions tab depending on version).
5. Review existing User/Team/Service Account/Role grants.
6. Check grants inherited from parent folders.
7. Click Add a permission if adding grants.
8. Pick the right team/user/role and View, Edit, or Admin.
9. Save/confirm.
10. Log in with a representative lab user to test; never judge solely from the Admin UI.

### Watch Out for Default Grants

Per current Grafana behavior:

- Folders created via the **UI** often come pre-granted to basic roles: Admin→Admin, Editor→Edit, Viewer→View.
- Folders created **as-code** carry only declared grants, plus default Admin role permissions per docs.

This explains why two identically named folders created via different paths can yield different access outcomes. Never judge a folder solely by name or location: inspect **effective permissions**.

### Never Test by Trying to Block a Real Admin

Organization Admins hold broad rights; lower folder/dashboard rules do not block them in standard models. Use dedicated Viewer/Editor lab accounts to test rather than using an organization admin as a user proxy.

## 11. Configuring Dashboard Permissions via UI

When granting access to one specific dashboard where a user lacks folder access:

1. Open the target dashboard.
2. Open **Dashboard settings**.
3. Select **Permissions** or equivalent.
4. Inspect existing grants and inherited paths.
5. Add permission for the appropriate User/Team/Service Account/Role.
6. Select View/Edit/Admin as needed.
7. Save.
8. Verify whether the user can open, edit, and save as expected.

### Never Use Direct Dashboard Grants to Negate Folder Permissions

If a user already holds Edit on a parent folder, assigning View on a child dashboard **does not restrict them to View**. See Grafana's Manage dashboard permissions example: lower permissions never reduce higher grants from broader rules.

### Better Design

If a sensitive dashboard needs a narrow Viewer group, place it inside a folder **without broad View/Edit on parents**, then grant the authorized group. If links from a broader internal dashboard are still desired, the link can appear while unauthorized viewers are blocked upon opening; never widen permissions just to make a link "work."

## 12. Configuring Data Source Permissions via UI (Enterprise/Cloud)

This applies only when your Grafana deployment supports it:

1. With an authorized role, open **Connections → Data sources**.
2. Select the Prometheus/Loki/Tempo datasource to restrict.
3. Open the **Permissions** tab.
4. Review existing grants: basic roles, users, teams, service accounts.
5. Determine who genuinely needs Query/Edit/Admin.
6. Remove overly broad Query grants **only under an approved change process**, as doing so can break existing dashboards/alerts.
7. Add permissions for target teams, selecting **Query** if only reading data.
8. Save and test with users both inside and outside the team.
9. Check panels sharing that datasource across dashboards.
10. Verify backend tenant/labels after datasource Query succeeds.

### Datasource Permissions Are Not Dashboard Permissions

Never grant Datasource Edit to users merely because they need to edit panel PromQL. Typically they need:

- Dashboard Edit: create/edit dashboard chart queries.
- Datasource Query: execute queries.
- **No** Datasource Edit unless managing URLs, credentials, or datasource configuration.

### Additional RBAC

Grafana Enterprise/Cloud can grant `datasources:query` via scoped RBAC; fixed/custom roles may need assignment via users, teams, service accounts, or RBAC APIs, and might not appear directly alongside basic roles in the datasource tab.

## 13. Designing Permissions for Checkout and Payments Teams

A least-privilege design:

~~~text
Grafana organization: Production Observability

Folders:
  Shared Operations
    View: checkout-oncall, payments-oncall, sre-oncall
    Edit: sre-maintainers

  Checkout Team
    View: checkout-oncall
    Edit: checkout-maintainers

  Payments Team
    View: payments-oncall
    Edit: payments-maintainers

Data sources:
  prometheus-shared
    Query: checkout-oncall, payments-oncall, sre-oncall
    Data scope: needs LBAC/tenant policy if data is sensitive

  loki-checkout
    Query: checkout-oncall, sre-oncall
    Backend credentials: scoped to checkout only

  loki-payments
    Query: payments-oncall, sre-oncall
    Backend credentials: scoped to payments only

  tempo-production
    Query: per approved groups
    Tenant/backend authorization: evaluated separately
~~~

This is a **suggested architecture**, not pre-existing config or automatically enforced rights. Exact role/team names and datasource splitting capabilities depend on Grafana edition, IAM, and actual backends.

### Why Separating Folders Is Not Enough

The Checkout team cannot open Payments dashboards, yet if `prometheus-shared` returns Payments metrics to all Query-permitted users, they can still read Payments metrics via the datasource. If Payments metrics are sensitive, **data-level policies** are mandatory—not just folder restrictions.

### Why Separating Datasources Sometimes Helps

A datasource using a backend token scoped strictly to Checkout narrows what that query path can reach. Yet if the same user also holds Query permission on another full-access datasource, the limit becomes meaningless. **Always audit every open query path.**

## 14. Prometheus: Variables and Label Selectors Are Not Permission Boundaries

A dashboard might run the PromQL query:

~~~promql
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

If `service` defaults to `checkout`, the panel displays Checkout. However, anyone with datasource Query permission and a backend permitting broader data **is not security-bound by dashboard defaults**. Another query can omit the service matcher or pass different values.

### Distinguish Three Scopes

| Control | Scope | Enforces a security boundary? |
|---|---|---|
| Dashboard variable `service=checkout` | Panel query when variable is used | No |
| PromQL selector `service_name="checkout"` | Results of one specific query | Does not restrict other queries |
| Backend authorization / supported LBAC | Which series a user/team may query | Yes, if configured and enforced properly |

**Never protect production Prometheus by hiding the environment variable or hardcoding a label matcher in a dashboard.** Multi-value/`All` variables can widen scope; regexes can also match extra series or missing labels per PromQL rules.

### Safe Governance Scenario

If Checkout may only view Checkout metrics:

1. Determine whether the Prometheus backend contains both Checkout and Payments.
2. Determine which teams hold datasource Query permissions.
3. Design backend tenant isolation or supported LBAC to restrict returned data.
4. Use dashboard variables to **improve usability**, not to enforce authorization.
5. Test the same canary dataset with two users/teams and verify returned scope.

### Distinguish Datasource Query from Read-Only Dashboards

A dashboard having only read-only panels does not make datasource Query "read-only" in a data-isolation sense. Query is the right to read data through the datasource; datasource and backend policies must block unauthorized queries.

## 15. Loki: Log Dashboards Frequently Contain Sensitive Data

Logs typically hold richer details than metrics: request paths, error messages, trace IDs, and even personal info if instrumentation/logging is uncontrolled.

LogQL example:

~~~logql
{environment="production", service_name="payments"}
  | json
  | __error__ = ""
  | level = "error"
~~~

The dashboard shows Payments errors accurately. Yet restricting only the Payments folder does not stop a user **still permitted to Query a full-access Loki datasource** from issuing other LogQL queries accepted by the backend.

### Three Guardrails to Inspect

1. **Dashboard/folder:** who can open Payments Logs dashboards?
2. **Datasource Query:** who can submit LogQL through that datasource?
3. **Backend/label/tenant controls:** even when Query is permitted, which log streams/entries are actually returned?

### Common Misunderstandings

| Symptom | Hypothesis | What to verify |
|---|---|---|
| Viewer cannot see Payments Logs | Folder/dashboard restricted | Matches UI goal, yet proves zero data isolation |
| Viewer opens Shared Logs yet Payments panel returns 403 | Loki datasource Query restricted | Datasource permissions and backend |
| User sees logs from two namespaces | Overly broad label filters or missing backend tenant policy | Actual queries and enforcement |
| Log line field hidden yet present in raw data | Presentation masking/transform only | Source/backend redaction and access policy |
| Dashboard uses a hidden namespace variable | Variable can still vary via context or other queries | Never treat hidden variables as ACLs |

### Cardinality and Permissions

Never turn user IDs, tokens, request IDs, or trace IDs into Loki stream labels just to implement "label permissions." High-cardinality labels cause operational harm. For LBAC, use appropriate scope labels like namespace/team/cluster backed by reliable enforcement.

## 16. Tempo: A Trace ID Is Not an Access Credential

Tempo stores distributed traces. A trace can carry resource attributes, span attributes, request metadata, and service call details. Even though a trace ID is hard to guess, **a trace ID is not an authentication token**.

Illustrative TraceQL in this lesson:

~~~traceql
{ resource.service.name = "payments" && resource.k8s.namespace.name = "prod-payments" }
~~~

### Scenarios to Separate

- User has View on Trace Search dashboard yet lacks Query on Tempo datasource → may be blocked.
- User lacks View on Trace Search dashboard yet holds Query on Tempo datasource → dashboard restriction does not protect backend.
- User holds Query on Tempo yet datasource's backend tenant holds only Checkout → Payments query returns nothing regardless of dashboard variables.
- Trace missing due to **sampling/retention** → do not jump to assuming permission denial.
- Data link passes trace ID in URL → URLs can appear in history/tracking logs; classify sensitivity of IDs/attributes.

### When Using TraceQL in Explore

Before concluding permissions are missing, distinguish:

1. **403/permission denied:** datasource or backend permissions.
2. **Query error/timeout:** query syntax/path/availability error.
3. **No results:** search time range/attributes, sampling/retention, tenant scope, or absent traces.
4. **Trace found:** trace is queryable; still verify whether the user is permitted to see that content.

Systems may manage Tempo tenants via backend/proxy/Cloud Traces mechanisms. Never assume LBAC exists on every Tempo instance, especially self-managed Tempo OSS.

## 17. LBAC: Per-Label/Attribute Access Control When Supported

**Label-Based Access Control (LBAC)** adds a data-filtering layer driven by team membership and labels/attributes. It is **distinct** from datasource Query:

- Datasource Query: is the user allowed to submit queries to the datasource?
- LBAC: within an allowed datasource, which subset of data may the user see?

### Example

A Prometheus datasource contains:

~~~text
http_requests_total{team="checkout", service_name="checkout"}
http_requests_total{team="payments", service_name="payments"}
~~~

With supported LBAC policies enforced by team:

~~~text
checkout-team → data with team="checkout"
payments-team → data with team="payments"
~~~

The snippet above is a **policy description**, not executable YAML/Terraform LBAC config. Grafana queries still require a properly configured LBAC datasource, and testers must inspect actual data responses rather than merely checking dropdowns.

### Current Edition/Backend Support

| Source | LBAC support per current Grafana docs | Constraints |
|---|---|---|
| Prometheus-compatible | GA in Grafana Cloud; Enterprise with GEM | Must use supported backend/datasource type |
| Loki | GA in Grafana Cloud; Enterprise with GEL | Backend and datasource prerequisites apply |
| Tempo/Cloud Traces | **Public preview** | Requires Grafana Cloud Traces backend; unsupported on self-hosted Tempo OSS or GET per current docs |

Exact conditions depend on version, authentication mode, and how the datasource was created. In Grafana Enterprise, metrics LBAC typically pairs with Grafana Enterprise Metrics (GEM) and logs with Grafana Enterprise Logs (GEL). Trace support remains in preview; do not assume it is enabled in production.

### Important Limitations

- LBAC applies to **the specific configured datasource**; another datasource with broad query permissions leaves an alternate read path open.
- Per current docs, LBAC-enabled datasources must be created manually; directly provisioning a datasource as LBAC-enabled is not yet supported the same way, though rules may be managed via tools like Terraform depending on feature support.
- Check interactions with Cloud Access Policy selectors, backend policies, and team memberships.
- LBAC rules have specific matching semantics; multiple rules/team memberships combine per documented rules. Never assume "deny always wins" unless docs specify explicit deny support.
- Never treat preview Tempo LBAC as available on Tempo OSS.

### Acceptance Question to Answer

"When a Checkout user runs a broad query through datasource X, which series/logs/spans does **the backend/LBAC itself** return?" — that is the true test. "The dropdown only lists Checkout" is insufficient.

## 18. Backend Tenants and Tokens: The Final Boundary

Grafana is the query/visualization layer. Prometheus-compatible backends, Loki, and Tempo can enforce independent security mechanisms: IAM, API tokens, multi-tenancy, reverse proxy auth, network policies, namespace scopes, or service accounts.

### Example of Two Organizational Approaches

~~~mermaid
flowchart LR
    U["Grafana user"] --> G["Grafana"]
    G --> A["Datasource checkout; scoped token"]
    G --> B["Datasource payments; scoped token"]
    A --> BA["Checkout tenant"]
    B --> BB["Payments tenant"]
~~~

In this model, each datasource token holds permissions only for its tenant. If a self-managed setup reuses a single full-access backend token, creating two differently named datasources **does not isolate data**.

### Credential Models

| Configuration | Impact |
|---|---|
| Datasource using full-access token | Anyone permitted to Query the datasource can read broad data per token scope |
| Datasource using tenant-specific credential | Narrows data the backend can return |
| Datasource with supported LBAC | Filters by team/label/attribute inside one datasource |
| Separate-tenant datasources + separate-team folders | Both UI and queries can be aligned with permissions |
| Dashboard merely hiding variables | Does not restrict backend permissions |

**Defense in depth:** organizations should use folders/dashboards to manage page viewers, datasource Query permissions to limit who can query backends, and tenant/LBAC/backend authorization to bound returnable data.

### Never Put Tokens in URLs or Variables

Never embed API tokens, session cookies, Grafana service account tokens, cloud access policy tokens, or secrets inside dashboard variables, dashboard links, or panel descriptions. Backend/secret-management credentials belong in secure config stores; keep secrets out of dashboard JSON and screenshots.

## 19. Explore and Query Paths Outside Dashboards

When a user holds only Viewer, Grafana's UI may not expose Explore like Editor by default, yet that **does not prove** the user lacks Query permission. Data source management docs explicitly state Viewers can run queries against datasources under default rights—not strictly queries pre-saved in dashboards they can view.

### Query Paths That May Exist

- Panels on dashboards where the user holds View.
- Explore or query editors if UI permissions allow.
- Grafana Query API or authorized integrated apps.
- Another dashboard already bound to the same datasource.
- Other workflows supported by plugins/integrations under their permissions.

**Never instruct bypassing controls or probing unauthorized endpoints.** Administrators test permissions using labs, canary datasets, and approved accounts—never by querying another team's sensitive production data.

### A Security Lesson

**Hiding dashboard links**, **hiding Explore menus**, **hiding variables**, or **removing sensitive tags** only alters how users navigate to resources. They never replace ACLs enforced at the datasource or backend. When testing, measure results from permitted paths rather than judging safety from UI navigation.

## 20. Internal Link Sharing Grants No Extra Permissions

An internal dashboard link might look like:

~~~text
/d/payments-incident/payments-incident-logs?var-environment=production&from=now-1h&to=now
~~~

This link carries:

- Dashboard UID.
- Time range.
- Template variable selections.

**It is not a bearer token, does not grant dashboard View, and does not open datasource Query.** Recipients must still authenticate and be authorized by Grafana and the backend.

### When a Link Recipient Encounters Errors

1. Check whether they belong to the right Grafana organization.
2. Check effective folder/dashboard View permissions.
3. If the dashboard opens, inspect each datasource's Query permission.
4. Check backend tenant/Cloud policies if panels return 403 or out-of-scope data.
5. Check time range and retention if panels show No data.
6. Never open datasource Query organization-wide just to make one link work.

### Share Button and Lock Time Range

Grafana supports **Share internally**, Lock time range (converting relative windows to absolute for the link), and Shorten link depending on UI/version. Never confuse **sharing an address** with **granting view access**.

## 21. External Sharing: Different Mechanisms, Different Risks

Not every "Share" uses internal dashboard authentication/authorization.

| Format | Characteristics | Controls required |
|---|---|---|
| Internal link | Recipient needs Grafana permissions | Folder/dashboard/datasource |
| External shared dashboard | Link-viewable without org account depending on config | Cleared public content, link creation rights, revocation |
| Dashboard snapshot | Point-in-time capture of data/series | No sensitive data, expiration, revoke/delete |
| Export PNG/PDF | Copy of rendered content | Distribution, storage, sensitive info |
| Embedded dashboard | Requires view/login unless anonymous configured | Browser auth, embedding policy, permissions |

### External Shared Dashboards

Grafana offers a feature previously called **Public dashboards**, now documented as **Externally shared dashboards**. When choosing **Anyone with the link**, link holders can view the **external share** without joining the organization. It is typically read-only and executes only queries saved on the dashboard, disallowing arbitrary ad-hoc queries via the external share.

That **does not automatically make displayed data safe**: if a dashboard shows logs containing PII, an external link exposes them. External sharing also carries feature limits (such as variables, Tempo, library panels, and exemplars depending on version/docs), so evaluate thoroughly and manage Pause/Revoke.

### Snapshots

Snapshots strip queries/panel links from the shared copy yet **retain displayed data**, including series names and metrics; anyone with a public snapshot link can read its contents. Therefore:

- Never share snapshots holding PII, tenant identifiers, or unreviewed sensitive data.
- Set appropriate expirations whenever possible.
- Do not treat stripping query text from a snapshot as hiding data.
- Review sharing goal and delivery channel before publishing.

### Embedding

Per Grafana docs, embedding normally requires authenticated Grafana viewers unless a self-managed deployment intentionally enables anonymous access; embed/anonymous support varies across OSS, Enterprise, and Cloud. Never enable anonymous access just to dodge a dashboard permission error.

## 22. Service Accounts, APIs, and Provisioning Do Not Bypass Permission Rules

Dashboard automation can use **service accounts** and APIs. A service account must also hold tightly scoped grants; never give a broad admin token to a CI job that only creates/updates dashboards in one folder.

### Least Privilege by Task

| Task | Permissions to consider |
|---|---|
| CI deploying dashboards | Create/edit permissions on matching dashboards/folders |
| Query verification job | Datasource Query on exact source, scoped backend token |
| Datasource config job | Approved Datasource Edit/Admin |
| Datasource permission job | Datasource Admin or matching RBAC |
| External share creation job | Grafana external-share creation permission |

### Provisioned Datasources

Grafana datasources created via provisioning can be **read-only in the UI** even for a datasource Admin. That is a **source-of-truth** property, distinct from whether Query permissions exist. Update them via provisioning/IaC source and reload/deploy per procedure.

### Provisioned Dashboards/Folders

Manage dashboard/folder permission changes consistently between UI and as-code; do not expect editing a dashboard JSON file to adjust datasource Query grants automatically. After deployment, test effective permissions with representative accounts rather than reading code diffs alone.

### Safe Token Management

- Use separate service accounts per workflow and scope.
- Store tokens in proper secret stores, never commit to repositories.
- Rotate upon suspected exposure or per policy.
- Never place tokens in demo commands, dashboard URLs, log lines, or artifacts.
- Maintain ownership and review history.

## 23. Alerting and Permissions: A Separate Evaluation Path

Grafana-managed alert rules have their own lifecycle/evaluation and permissions. You cannot assume alert evaluation always runs as the Viewer opening a dashboard. Alerts can use Grafana-managed datasource credentials/backend connections.

### Questions to Check

1. Who can view/edit alert rules inside a folder?
2. Which datasource UID/tenant does the alert rule query?
3. Can a datasource restricted from user Query still be used in alert evaluation under current policy?
4. Do alert labels/annotations expose sensitive data to notification channels?
5. Do dashboard links in notifications still require proper View access?

Never grant broad Query access to all Viewers simply because an alert rule fails evaluation. Check the evaluation/permission model of your running version and use supported principal/service identities.

## 24. Diagnostic Workflow for Permission Errors

~~~mermaid
flowchart TD
    A["User reports missing data"] --> B{"Can open dashboard?"}
    B -->|"No"| C["Check org role + folder inheritance + dashboard grants"]
    B -->|"Yes"| D{"Panel errors 401/403?"}
    D -->|"Yes"| E["Datasource Query permissions/RBAC"]
    E --> F["Backend token, tenant, LBAC/CAP"]
    D -->|"No, No data"| G["Variables + selector + time range + retention"]
    D -->|"Query error/timeout"| H["Check syntax, backend availability, limits"]
    C --> I["Test with lab account of same role"]
    F --> I
    G --> I
    H --> I
~~~

### Minimum Record Format

~~~text
User / group (redacted): [role / team]
Grafana organization: [org]
Folder path / UID: [path / UID]
Dashboard UID: [UID]
Folder effective permission: [View/Edit/Admin/None]
Dashboard effective permission: [View/Edit/Admin/None]
Datasource name / UID: [source]
Datasource Query permission: [granted/denied/not supported]
Backend tenant / access policy: [non-secret summary]
Query result: [success/No data/401/403/timeout]
Time range and variables: [scope]
Grafana edition and version: [details]
Expected access: [yes/no and rationale]
Observed access: [yes/no and evidence]
Remediation owner: [team]
~~~

### Debugging Rules

- A 403 from Grafana/datasource proxy does not automatically mean Prometheus/Loki/Tempo credentials are wrong; identify **which layer denied it**.
- "No data" does not prove access was blocked.
- Admin seeing data does not prove Viewers also hold permissions.
- Moving folders can alter View/Edit without altering datasource Query.
- Changing a panel's datasource UID can alter Query grants even if the dashboard UID stays the same.
- Backend/tenant policies and LBAC can filter returned rows silently without displaying a separate denied banner in the UI.

## 25. Troubleshooting: Which Layer Usually Breaks?

| Symptom | Layer to inspect | Remediation |
|---|---|---|
| User does not see folder in Dashboards | Folder View or parent inheritance | Inspect effective folder grants |
| User has link yet blocked from dashboard | Dashboard/Folder View | Check UID, org, team grants |
| Viewer supposedly View-only yet edits dashboard | Higher grant from team/folder/role | Inspect all applicable grants |
| Editor cannot be downgraded to Viewer via dashboard rule | Parent/role Edit outranks | Redesign folder permissions or RBAC |
| User views page yet one panel returns 403 | Datasource Query/backend token | Check datasource UID and Query grant |
| User blocked from sensitive dashboard yet queries datasource | Folder restriction ≠ datasource restriction | Establish data-level policies |
| Grafana OSS lacks Datasource Permissions tab | Edition difference | Use backend/tenant isolation, evaluate editions |
| User views dashboard yet cannot edit datasource | Dashboard vs. Datasource permissions | Normal when holding Dashboard View/Edit only |
| PromQL query returns other team's series | Datasource/tenant/LBAC unrestricted | Audit policies and alternate open datasources |
| Loki Logs panel exposes sensitive messages | Datasource/backend + log pipeline | Access controls and source redaction |
| Tempo exact trace lookup returns 403 | Datasource/tenant | Check Query/Cloud credentials/backend |
| Tempo query returns No results | Sampling/retention/time/attributes or tenant scope | Do not assume permissions |
| Team A can Query while Team B cannot | Differing datasource permissions | Compare team memberships and grants |
| Team A still queries via second datasource | Broader alternate datasource | Audit all equivalent sources |
| Unexpected permissions after Move folder | Destination folder and parent grants differ | Retest effective grants after move |
| Internal dashboard share fails for recipient | Recipient lacks View | Grant proper folder/dashboard rights; never make public |
| External shared link opens without login | External sharing enabled | Review, Pause/Revoke if unapproved |
| Snapshot still leaks metric/series names | Snapshot retains rendered data | Delete/revoke snapshot and handle incident per procedure |
| Datasource UI shows Test only, no Save | Provisioned/read-only datasource | Edit provisioning source, not Admin grants |
| Alert still evaluates when Viewer loses Query | Alert identity/evaluation differs from viewer | Check rule policies and backend credentials |
| LBAC missing on self-hosted Tempo | Preview applies to Cloud Traces per docs | Use proper backend tenant policies |
| Query works as Admin yet fails as Viewer | Grants and token scopes differ | Compare user contexts instead of Admin baseline |
| Viewer lacks Explore yet still has Query | UI permission ≠ Query action | Never treat hidden Explore as security |
| Link has `var-service=checkout` yet returns Payments | Query omits variable or backend is broad | Check queries, LBAC, and tenancy |
| Queries time out after permission change | Query complexity/backend health | Separate timeouts from denials |
| Folder edit rights wrong after GitOps deploy | As-code grants differ from UI defaults | Reconcile source of truth and effective permissions |

### Signs Requiring Immediate Investigation

If any user/team sees metrics/logs/traces **beyond their approved scope**, that is a **data authorization issue**, not a cosmetic dashboard bug. Under internal security procedures, restrict the leak source, retain minimal protected evidence, notify owner/security, and audit all equivalent credentials/datasources.

## 26. Three-Layer Permission Test Matrix

Run these scenarios in a **lab with two tenants or two synthetic canary datasets**; never probe others' data without authorization.

| ID | Lab scenario | Expected outcome |
|---|---|---|
| P01 | Viewer has folder View and datasource Query | Opens and queries dashboard if backend allows |
| P02 | Viewer lacks dashboard View, holds datasource Query | Dashboard blocked; Query permission remains a separate issue |
| P03 | Viewer has dashboard View, datasource Query restricted | Dashboard opens; panel querying that source may return 403 |
| P04 | Editor inherits Edit from parent folder | Cannot be downgraded by View rule on child folder |
| P05 | Viewer receives team Edit grant on specific dashboard | Can Edit if no other policy blocks |
| P06 | User has folder Admin yet lacks datasource Query | Folder/dashboard admin does not read restricted datasource |
| P07 | Organization Admin | Broad org permissions; never use as a restricted test account |
| P08 | Dashboard switches from datasource A to B | Query requires Query grant on B |
| P09 | Datasource Query limited to Checkout | Payments lab account denied Query per policy |
| P10 | Broad datasource Query yet backend scoped to Checkout | Only Checkout canary data returned |
| P11 | Prometheus variable selects checkout | Not treated as data authorization |
| P12 | Prometheus query via enforced LBAC source | Returned series obey team policy |
| P13 | Loki canary across two namespaces | No out-of-scope namespace logs if backend/LBAC valid |
| P14 | Tempo Cloud Traces with supported policy | Test only if LBAC traces feature is enabled and supported |
| P15 | Self-hosted Tempo OSS | Do not assume LBAC traces preview exists |
| P16 | Internal link for user lacking View | Link grants no permissions |
| P17 | External shared dashboard | Verify feature/approval and public data scope |
| P18 | Demo snapshot | Verify snapshot retains rendered data and expiration |
| P19 | UI folder vs. as-code folder | Check differing default grants |
| P20 | Provisioned datasource | Query permission and read-only UI are distinct concepts |
| P21 | Viewer lacks Explore UI | Do not infer datasource Query is denied |
| P22 | Alert notification link to restricted dashboard | Recipient lacking View does not gain access |
| P23 | Viewer added to another team | Evaluate combined permissions and LBAC policy behavior |
| P24 | One data backend with two datasource UIDs | Every Query path must satisfy security goals |

### Pass Criteria

- Verified **folder/dashboard effective grants** and **datasource Query authorization** with separate evidence.
- No user sees canary data outside approved scope.
- Dashboard View does not unintentionally alter Query grants.
- Internal links grant no permissions; external sharing is controlled separately.
- Tests include evidence without recording secrets, tokens, or sensitive raw logs.

## 27. Lab Exercise: Permissions Across Two Teams and Three Datasources

**Context:** In an isolated lab, create `checkout-lab` and `payments-lab` with non-sensitive canary data across Prometheus, Loki, and Tempo (or compatible sources). Have one lab admin account and two test accounts representing the teams. If the lab uses Grafana OSS only, mark the Datasource Permissions/LBAC portion **NOT AVAILABLE** and substitute backend tenant-scope checks without assuming Enterprise UI features.

### Phase A — Audit and Design

1. Record Grafana version and edition (OSS/Enterprise/Cloud).
2. Record organization, tenants, datasource UIDs, and existing roles.
3. Confirm only canary or approved datasets are used.
4. Build a role/team table: `checkout-viewer`, `payments-viewer`, `oncall-editor`, `admin-lab`.
5. Document UI goals: Checkout views Checkout dashboards; Payments views Payments dashboards.
6. Separately document Query goals: who can query which datasources?
7. Document data-scope goals: which canary metrics/logs/traces return?
8. Confirm whether backend tenants/tokens/LBAC support enforcing those goals.

### Phase B — Folder Permissions

9. Under Dashboards, create lab folders `Checkout Team` and `Payments Team`.
10. Do not nest both folders under a parent granting broader View/Edit than intended.
11. Inspect default permissions on each newly created folder.
12. Grant View to `checkout-viewer` on Checkout Team.
13. Grant View to `payments-viewer` on Payments Team.
14. Grant Edit only to responsible maintainers, avoiding org-wide Editor grants unless needed.
15. Log in as `checkout-viewer` and confirm Checkout folder visibility.
16. Confirm Payments dashboards are invisible or blocked as designed.
17. Check effective grants and team memberships if behavior differs from expectations.

### Phase C — Dashboard Permissions

18. Create `Checkout | Service | Overview` in Checkout Team.
19. Create `Payments | Service | Overview` in Payments Team.
20. Set stable UIDs and record them in the lab sheet.
21. Test adding Edit for one Viewer on a lab dashboard without conflicting inherited grants.
22. Confirm the viewer can Edit once granted yet still lacks Datasource Edit.
23. Set up a case where a user holds Edit on a parent folder; test adding a lower View grant on a dashboard to observe inheritance—**never do this in production**.
24. Record effective permissions rather than merely the UI setting picked.

### Phase D — Data Source Query Permissions

25. On Enterprise/Cloud with appropriate rights, open Connections → Data sources.
26. Select the datasource holding Checkout canary data; open Permissions.
27. Inspect current Query/Edit/Admin grants.
28. Per lab plan, restrict Query to `checkout-viewer` and approved roles.
29. Repeat on the Payments datasource for `payments-viewer`.
30. Test both test accounts across permitted dashboard/query paths.
31. Record who can Query, who is denied, and the error response.
32. If the feature is absent, mark **NOT AVAILABLE** and verify how backend tokens/tenants enforce scope instead.

### Phase E — Verify Data-Level Isolation

33. Emit one canary metric labeled `team="checkout"` and one for Payments.
34. If the lab supports LBAC, configure per appropriate docs and approved permissions.
35. Verify returned data follows each team's policy.
36. Emit two canary Loki log streams without personal data.
37. Verify the Logs panel returns no out-of-scope streams.
38. If using Tempo, test canary traces in the proper tenant; never assume self-hosted Tempo has LBAC.
39. Check whether another datasource UID points to the same backend with broader grants.
40. Record test evidence without copying tokens or raw sensitive data.

### Phase F — Sharing and Access Verification

41. Copy the Checkout internal dashboard link and open as `payments-viewer`; verify the link grants no permissions.
42. Verify an account with dashboard View yet lacking datasource Query gets the right panel query error (if feature available).
43. With explicit permissions and approval, test external sharing **only on the canary dashboard**; observe published content, then Revoke.
44. Create a canary snapshot, inspect what the snapshot retains, and delete afterward.
45. Test an alert link pointing to a restricted dashboard if the lab includes alerting; unauthorized recipients must not gain access.

### Phase G — Acceptance and Handoff

46. Run matrix P01–P24; mark PASS/FAIL/NOT AVAILABLE.
47. Test a user belonging to multiple groups and record effective grants.
48. Record folder/dashboard/datasource changes and configuration sources.
49. Restore the lab to baseline policy per owner instructions.
50. Write conclusions: which layer protects navigation, which protects Query, and which protects data scope.

### Evidence to Submit

| Item | Criterion |
|---|---|
| Grafana edition/version | Recorded to explain feature availability |
| Folder ACLs | Includes parent/child tree and effective grants |
| Dashboard ACLs | Includes View/Edit/Admin per specific resource |
| Datasource ACLs | Includes Query/Edit/Admin or edition-accurate NOT AVAILABLE |
| Backend isolation | Canary scope proven via tenant/LBAC if supported |
| Prometheus | Variable filters not mistaken for ACLs |
| Loki | Out-of-scope canary logs not exposed |
| Tempo | Canary trace in right tenant, distinguishing retention/permissions |
| Internal share | Link grants no permissions |
| External/snapshot | Canary data only and revoked post-lab |
| Evidence | Redacted URLs/UIDs/roles, zero tokens/PII |
| Regression | Lab restored and NOT AVAILABLE cases documented |

## 28. Case Study: Protected Dashboard Yet Broad Metrics

**Hypothetical Scenario:** A company splits products into Checkout and Payments. The Checkout team may only view Checkout data. Grafana has a Payments Restricted folder and a shared Prometheus datasource `prometheus-prod` connecting via a token reading all production metrics.

### Current State

- Checkout Viewers cannot see the Payments Restricted folder.
- Checkout Viewers can still Query `prometheus-prod` under default datasource policies.
- The datasource's backend token has production-wide scope.
- The Checkout dashboard defaults `service=checkout`, yet lacks LBAC or tenant restrictions.

### Problem Statement

An administrator concludes: "Since the Payments dashboard is hidden, Payments data is isolated." Is this conclusion right or wrong?

**Wrong.** It proves only that folder/dashboard navigation is restricted; Prometheus Query permissions and backend data scope remain unrestricted.

### Remediation Steps

1. Retain folder permissions to control who sees/edits dashboards.
2. Audit every datasource capable of reading the shared backend.
3. Depending on edition, configure datasource Query restrictions per team.
4. Choose backend tenant/token scoping or supported LBAC so only approved team data returns.
5. Test with two canary datasets and representative accounts—never another team's production data.
6. Audit permissions across dashboards, Explore/UI, integrations, and service accounts.
7. Capture policies in source-of-truth config/code and retest after deployment.

### Evidentiary Conclusion

Only when **every permitted Query path** honors backend data scope and proper ACLs can an administrator confirm isolation. Without data-level enforcement, record **dashboard restricted, datasource data scope not verified**.

## 29. Self-Assessment Questions

1. How does Folder View differ from Datasource Query?
2. Does Dashboard Edit automatically grant Datasource Edit?
3. Why does hiding the Payments dashboard not guarantee blocking Payments metrics?
4. Which datasources in an organization can a Viewer Query by default per Grafana docs?
5. Does a Viewer lacking the Explore UI prove they cannot Query?
6. Which resources do folder permissions apply to?
7. Can an Edit grant from a parent folder be downgraded to View on a child folder?
8. Why does a user with direct Admin and team View still retain effective Admin?
9. Can a dashboard permission downgrade an inherited Edit permission?
10. How do datasource Query, Edit, and Admin differ?
11. In which editions are granular datasource Query/Edit/Admin permissions supported per current docs?
12. Why is a PromQL label matcher not authorization?
13. Why is a hidden `environment` dashboard variable not a security boundary?
14. When is LBAC needed rather than only datasource Query permissions?
15. Which edition/backend prerequisites apply to Prometheus/Loki LBAC?
16. Can Tempo LBAC be used with self-hosted Tempo OSS per current docs?
17. Why does a scoped datasource token narrow data exposure?
18. How can two datasources pointing to the same backend—one full-access—defeat least privilege?
19. What will someone with folder Admin yet no Datasource Query experience?
20. How does "No data" differ from 403?
21. If Tempo cannot find a trace, what non-permission causes should be checked?
22. Does a Share internally link automatically grant View or Query?
23. How does an externally shared dashboard differ from an internal link?
24. Why do snapshots remain risky even after queries are stripped from the shared copy?
25. Does a read-only provisioned datasource mean Query is forbidden?
26. Does a service account deploying dashboards need Datasource Admin?
27. If alert rules keep evaluating when viewers lose Query, what must be checked?
28. When a user changes teams, which permission layers must be audited?
29. When switching a panel's datasource UID, which permissions can change?
30. What evidence proves one team cannot read out-of-scope canary data?

## 30. Final Checklist: Protecting UI, Queries, and Data

1. **State edition/version explicitly:** OSS differs from Enterprise/Cloud on datasource permissions/RBAC/LBAC.
2. **Define security boundaries:** teams, organizations, tenants, and sensitive data types.
3. **Design folders around ownership:** never place restricted branches under parents with broad View/Edit.
4. **Check inheritance:** parent grants cannot be downgraded by lower child grants.
5. **Separate folder and dashboard grants:** exceptional dashboards receive deliberate grants.
6. **Compute effective permissions:** consider basic roles, teams, folders, dashboards, and RBAC scopes.
7. **Do not use Viewer as proof Query is blocked:** know default datasource policies.
8. **Audit Datasource Query independently:** who can Query each Prometheus/Loki/Tempo UID?
9. **Restrict Datasource Edit/Admin:** data source administrators only.
10. **Scope backend tenants/tokens:** confirm credentials are no broader than needed.
11. **Apply LBAC on supported backends:** Prometheus/Loki have prerequisites; Tempo preview applies only where supported.
12. **Audit every alternate datasource:** do not let a broader Query path bypass policy.
13. **Never use variables/labels as ACLs:** they generally only select data for the current query.
14. **Keep secrets/PII out of URLs, fields, labels, logs, and screenshots.**
15. **Test both dashboards and queries:** can they navigate, can they query, and does the right data scope return?
16. **Use non-Admin lab accounts:** verify actual Viewer/Editor/Team grants.
17. **Distinguish No data, Query error, and Forbidden:** inspect Query Inspector/responses when permitted.
18. **Share internally links grant no permissions:** recipients still require authorization.
19. **External shares/snapshots need separate approval:** public links can expose rendered data.
20. **Read-only provisioned datasources:** update from code/source of truth rather than trying to unlock UI editing.
21. **Alerting has independent evaluation:** never equate alert identity with dashboard viewers.
22. **Audit after moves/deployments:** folder inheritance and datasource UIDs can shift effective permissions.
23. **Limit blast radius when changing ACLs:** editing a shared datasource can break many dashboards.
24. **Prepare a rollback plan:** back up policies and obtain owner approval before production changes.
25. **Hand off with evidence:** matrix P01–P24, edition, scope, UIDs, grants, and unverified cases.

**Key Takeaways:** **Folder** permissions govern a branch of resources; **dashboard** permissions govern viewing/editing a specific dashboard; **datasource Query** permissions govern who can send queries through a datasource; and **LBAC/backend tenant authorization** restricts which records return inside a permitted datasource when configured properly and supported. In Grafana, hiding a dashboard never equates to protecting Prometheus/Loki/Tempo from other valid queries. Test UI navigation, Query rights, and data scope using representative accounts, canary data, and real policies.

### Official References

- [Grafana — Folder access control, inheritance and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/).
- [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/).
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/permissions/).
- [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/).
- [Grafana — RBAC overview (Enterprise/Cloud)](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/).
- [Grafana — Data source management and Query/Edit/Admin permissions](https://grafana.com/docs/grafana/latest/administration/data-source-management/).
- [Grafana — Data sources and default query access](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana — Label-Based Access Control for data sources](https://grafana.com/docs/grafana/latest/administration/data-source-management/teamlbac/).
- [Grafana — Configure LBAC for Prometheus](https://grafana.com/docs/grafana/latest/administration/data-source-management/teamlbac/configure-teamlbac-for-prometheus/).
- [Grafana — Configure LBAC for Loki](https://grafana.com/docs/grafana/latest/administration/data-source-management/teamlbac/configure-teamlbac-for-loki/).
- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/).
- [Grafana — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/).
- [Grafana — Provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana — Grafana Alerting](https://grafana.com/docs/grafana/latest/alerting/).
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).
