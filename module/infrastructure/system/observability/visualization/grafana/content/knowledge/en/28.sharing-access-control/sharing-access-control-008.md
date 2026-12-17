# Identifying Data Source Restriction and RBAC Capabilities by Edition

## 1. Why "Can View the Dashboard" Does Not Mean "Can Only View Data on the Dashboard"

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, signal linking, access control, and provisioning** to analyze system incidents. Within the **Sharing and Access Control** chapter, this lesson focuses on **restricting data source permissions, using Role-Based Access Control (RBAC), and identifying capabilities by Grafana edition and deployment**.

Suppose an organization has two teams: **Checkout** and **Payments**. The Checkout dashboard sits in a Checkout-only folder. However, both teams share one Prometheus datasource capable of querying Payments metrics. If Checkout users retain permission to query that datasource, they can try querying Payments metrics in Explore, a custom panel, or an authorized API. **Hiding the Payments dashboard does not automatically restrict querying Payments data.**

Core principle:

> **Permission to view the UI, permission to query a datasource, and backend authorization to return records belong to different boundaries.** A secure system must enforce controls at the layer matching the asset being protected.

By the end of this lesson, learners will be able to:
1. Distinguish **organization, folder/dashboard, datasource, RBAC, and backend tenancy** permissions.
2. Recognize common differences among **Grafana OSS, Grafana Enterprise, and Grafana Cloud**, along with version and feature constraints.
3. Explain why the `Viewer` role or folder `View` access does not create a strong enough data boundary.
4. Interpret datasource `Query`, `Edit`, and `Admin` permissions and how grants apply to users/teams/service accounts.
5. Understand RBAC actions/scopes, fixed/custom roles, and the limits of changing only basic roles.
6. Recognize when **Label-Based Access Control (LBAC)** is needed and which backends/editions actually support it.
7. Design team/tenant restrictions for Prometheus, Loki, and Tempo without relying on UI filters.
8. Verify permissions with both permitted tests and **negative tests**, never treating a `No data` screen as proof that access was blocked.
9. Apply least privilege, token controls, auditing, and Git/provisioning to sustain policies.

**Scope:** This lesson does not provide an immutable license/plan guarantee table. Availability depends on **Grafana edition, version, license/subscription, feature flags, datasource plugins, and backends**. Exact menu labels or permissions must be verified in your running environment. Content below references official Grafana documentation checked at compilation time.

## 2. Permission Boundary Map

```mermaid
flowchart TD
    U["User / Service account"] --> A["Authentication: SSO, Grafana login, token"]
    A --> O["Organization + basic role"]
    O --> F["Folder / Dashboard permissions"]
    O --> R["RBAC actions and scopes if available"]
    R --> D["Data source query/edit/admin permissions if available"]
    F --> P["Open dashboard, panels, and links"]
    D --> Q["Query Prometheus / Loki / Tempo via Grafana"]
    Q --> T["Backend tenant, auth, label policy, network"]
    T --> X["Permitted Metrics / Logs / Traces"]
```

This diagram shows **layers that must be evaluated**, not a strict sequential execution order across every Grafana instance. Controls can combine into effective permissions depending on edition and resource type.

| Layer | Primary control | Example check |
| --- | --- | --- |
| **Identity/authentication** | Who is accessing | Is the user logged in, is the service account token still valid? |
| **Organization/basic role** | Default abilities inside a Grafana organization | Viewer, Editor, Admin, or None |
| **Folder/dashboard** | Which dashboard content can be viewed/edited | Does Team Checkout hold View on folder Checkout? |
| **Datasource permission** | Which datasources can be Queried/Edited/Administered | Can Checkout query `prom-payments-prod`? |
| **Fine-grained RBAC** | Actions and resource scopes | `datasources:query` on a specific UID? |
| **Label/attribute policy** | Filtering data inside one datasource if supported | Only `namespace="checkout"`? |
| **Backend/tenant isolation** | Actual data scope readable by credentials | Can Loki tenant A read tenant B? |
| **Network/secret management** | Who can reach backends and with which credentials | Internal endpoints, backend token scopes? |

No single layer completely replaces another. If a datasource credential can read every tenant, a panel filter `team="checkout"` is merely **data selection**, not a security boundary.

## 3. Distinguishing Editions: OSS, Enterprise, Cloud

Based on Grafana authorization documentation, use the following orientation table:

| Capability | Grafana OSS | Grafana Enterprise | Grafana Cloud |
| --- | --- | --- | --- |
| Basic organization roles | Yes | Yes | Yes |
| Folder/dashboard permissions | Yes | Yes | Yes |
| Per-principal Data source `Query/Edit/Admin` permissions | **No Enterprise-equivalent datasource permissions feature** | Available with matching license/features | Available per service and entitlement |
| Fine-grained RBAC with actions/scopes | Lacks extended Enterprise/Cloud feature set | Available with matching license/features | Available per entitlement |
| Fixed/custom RBAC roles | Lacks equivalent extended role set | Available per permissions and license | Available per permissions and entitlement |
| LBAC on Loki/Prometheus data | No built-in equivalent datasource LBAC feature | Available with matching Enterprise backends, e.g., GEL/GEM | Available with supported datasources/backends |
| LBAC on traces/Tempo | Not treated as available on self-hosted Tempo OSS | Not built-in; check preview/backend limits | Depends on preview/Cloud Traces |
| Separate backend tenants/organizations/instances | Implementable via system architecture | Combinable with RBAC | Combinable with Cloud policy/tenancy |

**Important clarifications:**
- **OSS** still provides Viewer/Editor/Admin roles and folder/dashboard permissions; "lacks Enterprise RBAC" does not mean OSS has zero access control.
- **Enterprise/Cloud** add datasource permissions and extended RBAC; however, a product offering a feature does not guarantee every license, stack, or backend has it enabled.
- **LBAC** is more specialized than datasource permissions: it restricts *which data within a datasource* is visible, rather than just toggling query access to the entire datasource.
- Preview features and admin APIs/UIs evolve rapidly; verify documentation for your exact version and plan.

Never rely solely on edition name as an audit conclusion. Record **version + license/plan + backend type + enabled features + negative test behavior**.

## 4. Basic Organization Roles and Folder/Dashboard Permissions

Grafana provides common basic roles:
- **Viewer:** views resources they are permitted to see; cannot edit dashboards by default.
- **Editor:** creates/edits dashboards and certain resources per permissions, yet lacks full datasource admin powers automatically.
- **Organization Admin:** administers many resources within the organization; evaluate this role's broad scope carefully.
- **None/No basic role:** depending on version mechanics, serves as a minimal baseline when paired with proper RBAC; impractical as an active grant model in OSS without supplementary mechanisms.

There is also **Grafana server administrator**, holding instance-level administrative powers distinct from Organization Admin.

### 4.1. Folder Permissions Inherit Downward

Folder permissions generally propagate down to subfolders and contained dashboards. For example:

```text
Production/
├── Checkout/       # Team Checkout has View/Edit per permissions
│   └── Overview
└── Payments/       # Team Payments has View/Edit per permissions
    └── Overview
```

If a user inherits higher permissions from a parent folder or another group/role, assigning a lower permission on a child dashboard **does not necessarily revoke the higher inherited permission**. Always check **effective permissions**, not a single config row.

Folder/dashboard permissions govern **visible resources**. They do not stop a Viewer with datasource query access from discovering other data via separate queries.

### 4.2. Common Misconception

Someone permitted to view **only the Checkout dashboard** may still hold permission to query **the entire production Prometheus datasource** unless datasource permissions or backend policies restrict it. Thus "only displays the Checkout folder" is not evidence that the user cannot view Payments metrics.

## 5. Data Source Permissions: Query, Edit, Admin

In Grafana Enterprise/Cloud with datasource permissions enabled, a datasource typically supports:

| Level | Operational meaning | Notes |
| --- | --- | --- |
| **Query** | Permitted to execute queries against the datasource | Does not filter label values inside the datasource without another policy layer |
| **Edit** | Can query and modify datasource settings; per docs can also delete the datasource | Sensitive because connections/credential scopes can be altered |
| **Admin** | Includes Query/Edit and managing datasource permissions | Restrict to authorized administrators |

Permissions can be assigned to **users, teams, service accounts, or basic roles**, depending on UI/features. Inside a datasource's Permissions screen, the Role option generally targets **basic roles** Viewer/Editor/Admin; fixed/custom RBAC roles have separate assignment and action mechanisms.

Per Grafana docs' described defaults, users in the same organization can **query all organization datasources** (even Viewers), while editing datasources is normally restricted to admins. Therefore isolating data requires **auditing and narrowing default query permissions**, not merely adding a new team grant.

### 5.1. Security Consequence

If Team Checkout is blocked from querying `prom-payments-prod` via datasource permissions, their dashboards referencing that datasource may fail to load data. That is expected behavior of a security boundary, not a panel bug. Design datasource mappings and required grants before locking down access.

## 6. Why Can a Viewer Still Query Outside the Dashboard?

Consider a Grafana setup where:
- Checkout folder is visible only to Team Checkout.
- Payments folder is visible only to Team Payments.
- Datasource `prom-prod-global` reads metrics for both teams.
- A Checkout user's combined permissions allow querying `prom-prod-global`.

That user might not see the Payments dashboard yet still run a query in Explore if UI/query permissions allow, such as:

```promql
sum(rate(http_requests_total{service="payments"}[5m]))
```

Without backend policies or datasource/label/tenant query restrictions, results may return.

**Blocking Explore is not enough to consider data secure.** Query rights can be exercised via panels, APIs, or other valid entry points when permissions/tokens allow. Enforce blocks at the **actual datasource/backend layer**, not just by hiding the Explore menu.

Similarly:
- A default dashboard variable `service="checkout"` is not authorization.
- Hidden variables do not stop users from altering queries.
- Hiding the datasource selector does not block other valid query paths.
- A panel query with `team="checkout"` does not create a tenant boundary.

## 7. Distinguishing Data Source Permissions from Fine-Grained RBAC

**Data source permissions** are the datasource-level UI/policy controlling who can Query, Edit, or Administer that datasource.

**Extended Role-Based Access Control (RBAC)** grants permissions via:
- **Action:** permitted operation, e.g., `datasources:query`, `datasources:read`, or dashboard/folder actions.
- **Scope:** resource scope the action applies to, e.g., all datasources or one specific UID per supported schemas.
- **Role:** bundle of permissions assigned to users/teams/service accounts.

Conceptual permission example—**not a copy-paste API configuration file**:

```text
Principal: team_checkout_readers
Action:    datasources:query
Scope:     datasource UID prom-checkout-prod
Intent:    can query Checkout Prometheus, cannot query Payments datasource
```

In real implementations, use exact action/scope syntax and RBAC APIs/UI supported by your **specific Grafana version**. Holding `datasources:query` is also insufficient if the role carries broader permissions elsewhere or if backend credentials permit out-of-scope data.

### 7.1. RBAC Covers More Than Datasources

Fine-grained RBAC can also govern dashboards, folders, Explore, alerting, users, teams, service accounts, provisioning, and more depending on version/edition. Never cite the word "RBAC" alone to claim a policy restricts **log lines by label** or **traces by attribute**; that is a different need requiring LBAC/backend isolation.

## 8. Basic, Fixed, and Custom Roles

In Enterprise/Cloud with extended RBAC, you may encounter:

| Role | Nature | When to use |
| --- | --- | --- |
| **Basic role** | Baseline organization roles such as Viewer/Editor/Admin | General access tiers |
| **Fixed role** | Predefined permission bundles for specific functional scopes | Rapidly granting product-supported specialized access |
| **Custom role** | Admin-designed bundle of actions/scopes | When fixed roles are too broad or misfit needs |
| **None basic role** | Minimal or zero default permissions | Combining with targeted grants in RBAC-supported deployments |

A **fixed role** is not a custom role that can be freely modified/deleted. A **custom role** requires clean action/scope design and re-review as product capabilities evolve.

Points to check when auditing effective access:
1. Which basic role does the user hold?
2. Which direct RBAC roles does the user hold?
3. Which roles do team memberships add?
4. Do datasource permissions grant Query via basic roles/users/teams?
5. Which permissions do folder rules inherit?
6. Do server/org admin rights or service accounts confer broader access?
7. Are backend/tenant/LBAC policies restricting returned data?

Never assume "adding a Checkout-only custom role" **removed** global query rights granted by a basic role. To reduce permissions, remove the broad grant at its source and retest.

## 9. Edition Constraints: Permissions Cannot Be Configured by Reading One Guide Alone

When restricting datasource queries for a team, gather a deployment capability table:

| Verification question | How to verify | Possible findings |
| --- | --- | --- |
| Which Grafana edition? | About/version, license, or Cloud stack admin | OSS / Enterprise / Cloud |
| Which version? | Version UI or admin info | Affects menus/APIs and RBAC |
| License/subscription/feature flags? | Authorized administrator check | Feature may be off even if edition supports it |
| Which datasource types? | Connections → Data sources | Prometheus, Loki, Tempo, other plugins |
| Is a Permissions tab present? | Open datasource settings with authorized account | Present/absent per feature/permissions |
| Is an RBAC role editor/API available? | UI or admin check | May provide fixed/custom roles |
| Does the backend support LBAC? | Backend docs + datasource config | Loki/Prometheus/Tempo differ in support levels |
| Backend tenant isolation? | Backend IAM/tenant config | Configured or absent |
| Viewer query test result? | Authorized negative test | Deny, allow, or other errors |

**Never conclude from an absent button that "this edition strictly lacks support."** The viewer might lack permissions, menus may have moved, licenses/flags might be off, plugins may not support it, or permissions may be API-managed.

## 10. OSS Case: Practical Limits and Alternatives

Grafana OSS includes basic roles and folder/dashboard permissions. Per Grafana docs, **datasource permissions and extended fine-grained RBAC** are Enterprise/Cloud capabilities. Therefore, if the security requirement is "Team Checkout must never query Payments data" while the org runs OSS only:
- Do not treat folder permissions as sufficient.
- Do not treat dashboard query filters as security boundaries.
- Consider **separating Grafana organizations/instances** with dedicated datasources/credentials per scope.
- Implement **backend tenancy, auth, and restricted scopes** in your Prometheus-compatible backend, Loki, or Tempo.
- Use a platform-managed authenticating/policy-enforcing query gateway/proxy if architecture allows.
- If built-in per-datasource RBAC/LBAC is required, evaluate Enterprise/Cloud based on verified features/cost.
- Apply network isolation, separate credentials, and backend auditing/query controls.

**Separating organizations alone does not fix overly broad backend credentials.** If both organizations target the same backend endpoint with a credential reading all data, exposure persists along that path. The goal is designing **both Grafana boundaries and data boundaries**.

## 11. Datasource Query Permissions Do Not Filter Records Inside a Datasource

Suppose datasource permissions state:

```text
Team Checkout: Query = allowed on prom-prod-shared
Team Payments: Query = allowed on prom-prod-shared
```

If `prom-prod-shared` holds both teams' metrics, standard Query permissions only decide **whether** the user can query the datasource, without injecting `team="checkout"` into every PromQL query.

To isolate data within a shared datasource:
- Use **LBAC** if product, backend, and data type support it.
- Design backend tenancy or credential-scoped endpoints.
- Split datasources by scope and restrict Query per datasource.
- Combine multiple layers; backends must protect paths outside the dashboard UI too.

**Clearly separate three questions:**
1. Can this person **open the datasource**?
2. Can this person **run arbitrary queries** against the datasource?
3. Can those queries **return out-of-scope data**?

A "Yes" on question 1 does not answer question 3. A dropdown variable is no policy for question 3.

## 12. LBAC: How Does It Differ from RBAC?

**LBAC – Label-Based Access Control** uses rules bound to labels/attributes to limit **which subset of data** a team can read inside a supported datasource.

Comparison:

| Criterion | Data source permission | Extended RBAC | LBAC |
| --- | --- | --- | --- |
| Primary target | Whole datasource | Actions on concrete resources | Data rows/series by labels/attributes |
| Example | Allow team to Query Loki-prod | Grant team `datasources:query` on UID | Team Checkout only queries `namespace="checkout"` |
| Restricts by route/service/tenant inside datasource? | Not automatically | Not automatically | Yes, within supported backends and policies |
| Edition/plan dependency? | Enterprise/Cloud | Enterprise/Cloud | Higher; depends on plugin/backend/features |
| Replaces backend IAM/tenancy? | No | No | Not entirely; defense in depth still needed |

**Conceptual** policy example:

```text
User belongs to Team Checkout
Data source: Loki-Prod
Rule: namespace == "checkout"
Expectation: user queries return logs in checkout namespace only
```

This is **not concrete LBAC configuration syntax**. Use the UI/API/Terraform provider and rule syntax per official docs. Rules can combine differently across team memberships; never guess AND/OR semantics intuitively. Specifically run negative tests for users in **multiple teams** or belonging to no team with an LBAC rule.

## 13. LBAC on Loki, Prometheus, and Tempo: Checking Support Status

Per Grafana documentation current at compilation time:
- **Loki:** Datasource LBAC is documented as available on Grafana Cloud; in Grafana Enterprise it requires the matching Grafana Enterprise Logs (GEL) backend.
- **Prometheus-compatible metrics:** LBAC is documented as supported on Grafana Cloud; Grafana Enterprise requires matching Grafana Enterprise Metrics (GEM).
- **Tempo/Cloud Traces:** Attribute-based restrictions carry specific prerequisites, listed as **public preview** in referenced docs and dependent on Cloud Traces; never assume availability on self-hosted Tempo OSS or every Grafana Enterprise Traces deployment.

Because preview/entitlement states change over time, before designing for production:
1. Check actual edition/version and backend.
2. Open official LBAC docs for that exact backend.
3. Verify GA vs. Preview status, quotas, and operational constraints.
4. Check whether the datasource is provisioned; some LBAC config paths apply only to manually created datasources, though rules may be managed via Terraform depending on feature support.
5. Verify whether **cross-tenant queries** are supported; never build on an unsupported capability.
6. Test with low-privilege principals and multi-team principals.
7. Check whether policies affect admins, team memberships, query APIs, or server-side alerting per product docs.

**Special warning:** Some LBAC implementations exhibit surprising defaults when a team lacks rules or a user spans multiple teams. Test **no-rule** and **multi-rule** cases; never assume "no rule equals deny."

## 14. Separating Backend Tenants and Scoping Credentials

Even when datasources have RBAC, the backend question remains: **how much can the credential used by Grafana read?**

### 14.1. Prometheus / Metrics-Compatible Backends

Several deployment models exist:
- One Prometheus scraping one team's data.
- Separate datasources per environment/tenant.
- Multi-tenant backends with API/gateway access policies.
- Metric labels `team`, `namespace`, `environment` for aggregation—yet labels **are not ACLs by themselves**.

If one shared credential can read the entire backend, any UI/RBAC mistake causes wider exposure. Scope credentials by tenant/project and network whenever feasible.

### 14.2. Loki / Logs

Loki supports multi-tenancy in appropriate deployments. Tenant selection is commonly sent via `X-Scope-OrgID` from a trusted component or client/gateway config. **Never let end users pick arbitrary tenant headers** if that is your data-isolation layer.

Loki labels such as `service_name` or `namespace` filter logs, yet on a shared tenant with a broad credential, writing `namespace="checkout"` in dashboard LogQL creates no security boundary.

### 14.3. Tempo / Traces

A Trace ID is a correlation identifier, **not a secret or access right**. Users can attempt direct lookups of other Trace IDs; backend/tenant permissions must decide whether to return the trace.

In multi-tenant trace setups or Cloud Traces, check tenant scope and backend authorization. Never assume "trace not found" means policy blocked it: sampling, retention, exporter loss, or wrong IDs can also cause it.

### 14.4. One Exposed Path Breaks the Model

If a dashboard uses a properly scoped datasource while the same user can hit an unprotected backend URL directly, Grafana RBAC cannot save that backend path. Combine:
- Backend auth/tenancy.
- Network policies/gateways.
- Least-privilege scoped credentials.
- Datasource permissions/RBAC.
- LBAC if available and needed.
- Regular audits and tests.

## 15. API/Explore Access Differs from Datasource Config Edit Rights

Boundaries to distinguish:
- **Using Explore:** a Grafana feature that may carry its own permissions.
- **Query datasource:** permission to send queries to the data source. Having Explore does not imply having Query on every datasource.
- **Read datasource metadata:** seeing that a datasource exists (name/UID); may differ from Query.
- **Edit datasource:** changing endpoints, configs, and settings—typically far more sensitive than querying.
- **Admin datasource:** managing datasource permissions.
- **Calling Grafana APIs:** requires valid tokens/sessions and permissions; hiding menus does not block APIs.
- **Direct backend queries:** governed by backend auth/network/tenant policies, independent of Grafana UI.

Examples:
- User A has View on Checkout dashboard yet lacks datasource Query → panels may show permission errors even though the page opens.
- User B has Query on Loki yet cannot edit the datasource → logs are readable; endpoints/credentials cannot be modified.
- User C holds datasource Admin yet Checkout folder denies View → do not assume they automatically see all dashboards.
- User D has a broad org role or inherited folder grant → effective rights may exceed a grant row seen on one screen.

Always test **both "allowed" and "denied"**, and never judge solely from a role label on one screen.

## 16. Controlled Workflow for Configuring Data Source Permissions

In Grafana Enterprise/Cloud with this feature, admins can open **Connections → Data sources → select datasource → Permissions** or the version-matching location.

Principles-level workflow:
1. Inventory users/teams/service accounts requiring the datasource.
2. Inspect default grants via **basic roles** and existing grants.
3. Record initial state and a rollback plan.
4. Decide who needs `Query`, `Edit`, and `Admin`.
5. Prefer grants by team/service account instead of dozens of individual users where org processes allow.
6. Narrow unnecessary grants, **especially org-wide basic role grants**.
7. Save per admin permissions and change-approval workflows.
8. Test using real low-privilege accounts, not just Admin.
9. Test across Grafana panels, permitted Explore/APIs, and the datasource backend.
10. Document who changed what, rationale, test data, and next review date.

Example **target matrix**, not Grafana's default state:

| Principal | `prom-checkout-prod` | `prom-payments-prod` | `loki-checkout-prod` | `tempo-payments-prod` |
| --- | --- | --- | --- | --- |
| `team-checkout` | Query | No Query | Query | No Query |
| `team-payments` | No Query | Query | No Query | Query |
| `team-observability-platform` | Query + Admin per duty | Query + Admin per duty | Query + Admin per duty | Query + Admin per duty |
| `checkout-dashboard-deployer` | Only deploy/query rights per workflow | No Query | As needed | No Query |

If an admin also belongs to multiple teams, grants and LBAC rules can interact subtly. Test effective behavior instead of inferring outcomes from the intended table.

**Safety tip:** First ensure an authorized admin account retains a recovery path; only then revoke broad grants. Changing permissions directly on a production datasource used by on-call engineers can break numerous dashboards and alerts.

## 17. Designing Least Privilege and Job-Based RBAC

"Viewer for everyone, then separate teams by folders" is convenient yet fails least privilege whenever shared datasources hold sensitive data.

Start from job duties:

| Team / user | What they need to do? | What should not be granted automatically? |
| --- | --- | --- |
| Checkout ops viewer | View checkout panels and Checkout data | Query all Payments metrics/logs |
| Checkout dashboard editor | Edit team dashboards using Checkout datasources | Edit/delete datasources or other teams' folders |
| Multi-service incident SRE | Read investigation signals within approved scope | Manage all users/licenses if unneeded |
| Platform datasource administrator | Manage datasources/permissions | Read customer data outside job scope if separable |
| CI dashboard deployer | Provision/update assigned dashboards | Long-lived global Admin token if deploying a few dashboards |
| Auditor | Inspect configs/permissions per policy | Query all raw data if unneeded for the audit |

Design steps:
1. Inventory assets: datasource UIDs, folders, alert resources, tenant IDs.
2. Define required actions: View, Edit, Query, Admin, Provision.
3. Map groups/teams from identity providers where available and govern lifecycles.
4. Prefer built-in fixed roles when narrow enough; custom roles when genuinely needed.
5. Audit **basic role grants** so broad grants do not override narrow custom roles.
6. Ensure datasource backends are bounded by credentials/tenants.
7. Treat policies and test cases as reviewed artifacts.
8. Periodically recertify and revoke access when staff change teams.

**Least privilege** does not mean making everyone a Viewer; it means **each principal holds only the actions and data needed for their work** at every relevant layer.

## 18. Teams, SSO, and Access Changes Across Staff Lifecycles

For users synced to groups via SSO/LDAP/SCIM or other governance mechanisms:
- Confirm actual team membership at login time.
- Know whether roles come from SSO mapping or manual Grafana edits.
- Test someone belonging to both Checkout and SRE teams.
- Verify old accounts lose access upon leaving a team.
- Separate grants coming from individuals, teams, basic roles, and custom/fixed roles.
- Check effective permissions after session/token refresh.
- Do not assume "removed from SSO group means all tokens die immediately" without verifying lifecycle mechanics.

### 18.1. Team Membership Changes Affect More Than Dashboards

If LBAC relies on teams, adding/removing a team membership alters **which dataset** a user may query. Treat this as a security-sensitive change requiring audits and negative tests.

### 18.2. Use Organizations to Isolate Scopes When Appropriate

Organizations partition Grafana configuration data, yet:
- Grafana server administrators hold special powers across organizations.
- Datasource/credential configs inside each org must still be right.
- Backends remain overly open if different orgs reuse the same broad credential.
- Someone holding roles in multiple orgs is not restricted where they hold grants.

Never split UI folders or orgs while ignoring backend tenancy.

## 19. Service Accounts, Automation, and Token Scopes

Dashboard provisioning, API scripts, CI/CD, and automation tools should never use personal user passwords or org-wide admin tokens when only a narrow scope is needed.

Grafana service accounts typically have:
- An application identity separate from personal users.
- A basic organization role and, in RBAC-enabled deployments, narrower permissions.
- Tokens inheriting permissions from the service account.
- Scope tied to the organization they belong to.

Safe practices:
1. Create **workload-specific service accounts**: e.g., `checkout-dashboard-deployer`.
2. Grant only permissions to create/edit permitted dashboards/folders, never Org Admin by default.
3. Never grant `datasources:admin` if automation only updates dashboard JSON.
4. Store tokens in secret managers and masked CI variables.
5. Limit token lifetimes and rotate where supported.
6. Never put tokens into dashboard JSON, query text, URLs, logs, or screenshots.
7. Test with the actual token/service account, not only as Admin.
8. Revoke tokens when workloads retire or ownership changes.
9. Monitor audit/usage logs to the degree supported by your organization.

**A token is an authentication credential, not universal permission across datasources.** If a service account holds a broad role, its tokens inherit that breadth; inspect effective permissions.

## 20. Server-Side Operations: Alerting, Provisioning, Reporting, and Plugins

A dashboard Viewer may lack query access to a datasource, yet a previously created alert rule or automation can still have **server-side** execution paths using system permissions/credentials. Evaluate separately:
- Who can **create/edit alert rules**?
- Which datasources can the alert engine query?
- In which org/tenant do rules run?
- Who can read alert queries, labels, and data-bearing annotations?
- Which service account runs provisioning/APIs?
- Which sources can reporting/exports and plugins query?
- Do datasource permissions apply to that use case in your current version/edition?

For instance, a user barred from Loki Payments could still see raw Payments error messages if an alert rule emits them into annotations on a shared dashboard, creating a data leak **via rule output**. Audit annotations/alerts and their view permissions rather than locking only the query endpoint.

Similarly, revoking query permission from a team can break downstream panels or alerts; check consumers before enforcing policy changes.

## 21. Datasource Credentials and Proxies: Where Enforcement Must Hold

Grafana commonly queries datasources through backend plugins/proxies using datasource-configured credentials or another auth model.

Core principles:
- Never expose datasource endpoints publicly if they hold sensitive data.
- Store credentials/backend tokens in **secure configuration/secret stores**, never committed to Git.
- Scope backend token rights by tenant/project; never use superuser credentials just to read a few metrics.
- Certain auth modes can forward identity or use per-user credentials; verify what the plugin and backend actually support.
- Never trust client-side filters/variables to protect data.
- Control direct network access; if clients can hit backends directly with broad credentials, Grafana RBAC can be bypassed along that path.
- Monitor rate limits, audits, and query activity as required by policy.

If a Grafana datasource **allows Query** yet the backend credential denies the tenant, queries still fail. Those are two independent permission layers, not a "conflicting" setting requiring RBAC to be turned off.

### 21.1. Privacy and Sensitive Data

Metric labels, log lines, and trace attributes can contain:
- Account/customer identifiers.
- Error payloads or SQL parameters.
- Environment names, hostnames, internal topology.
- Secrets/tokens accidentally logged by instrumentation.
- Customer support text or personal data.

Access control never replaces **pre-ingestion redaction/minimization**. Keep PII out of labels or trace attributes unless needed; retention and encryption still require independent design.

## 22. Sharing Dashboards Outside the Organization Is a Different Data Channel

An internal dashboard link merely takes users to a permission-gated page; however, **externally shared dashboards** (formerly often called public dashboards) can produce links letting unauthenticated users view shared content if enabled and permitted.

Distinguish clearly:
- **Internal link sharing:** recipients remain subject to authentication/RBAC.
- **Externally shared dashboard:** anyone with the link can view shared panels under allowed settings; interactivity and supported datasources are feature-limited.
- **Snapshots/exports/screenshots:** data may be copied outside Grafana, outside the live dashboard's dynamic permissions.

Per Grafana docs, externally shared dashboards are read-only and disallow arbitrary queries beyond saved dashboard queries; nevertheless, **saved query outputs can still leak data** to link holders if scoped improperly.

Before creating a public link:
1. Verify recipients and sharing policy.
2. Review every panel, datasource, annotation, and potentially exposed record.
3. Never assume every plugin/datasource/variable/trace workflow is supported.
4. Check link pause/revoke controls and backend query load impact.
5. Never use "viewers cannot edit" to justify publishing sensitive data.
6. If per-tenant restrictions are needed, inspect backend/feature constraints of that specific share mode.

A public link showing sensitive production statistics remains **data publication** even when users lack Edit rights.

## 23. Provisioning, Terraform, and Configuration as Code

In many organizations, datasources, folders, dashboards, or permissions are managed via provisioning files, Terraform, GitOps, or APIs.

Common risks:
- Admins edit permissions in the UI only to have the next reconcile overwrite them.
- A shared datasource file is cloned across environments with wrong UIDs/tenants/tokens.
- New RBAC policies deploy while existing user sessions or service accounts hold stale grants.
- Dashboard folders get provisioned while datasource permissions/backend tenants are forgotten.
- Secrets leak in datasource YAML or CI logs.
- Role/permission notation in newer provider versions differs from old docs.

Principles:
1. Identify the **source of truth** for each resource: datasources, permissions, folders, backend tenants.
2. Verify whether features support your chosen provisioning method. For example, LBAC datasources have limits with UI/file-provisioned datasources, while rules may be managed separately depending on features.
3. Use distinct secrets per environment and per tenant.
4. Review diffs of IAM/RBAC changes as high-risk changes.
5. Confirm policies took effect at runtime.
6. Test Viewer accounts and edge cases post-deployment.
7. Maintain a rollback plan that does not "temporarily open all permissions" to fix No data.

### 23.1. Policy Table Description Example, Not Deployable Config

```text
Policy name: checkout-prod-readonly
Principal:   team_checkout
Resource:    datasource prom-checkout-prod
Capability:  Query only
Data scope:  backend tenant checkout-prod
Expiry:      review every quarter
Owner:       Platform Observability
```

Use tables like this to align on requirements. Translating it into Terraform/API/YAML depends on **edition, plugins, providers, and current schemas**; never treat the table itself as a runnable snippet.

## 24. Example Architecture Design: Checkout, Payments, and Platform Team

Assume:
- Grafana serves engineers in Checkout and Payments teams.
- Metrics come from a Prometheus-compatible backend.
- Logs go to Loki, traces to Tempo.
- The Platform team supports cross-service incidents.
- Goal: Checkout cannot read sensitive Payments data via UI/API, while Platform SREs hold controlled permissions to investigate cross-service interactions.

### 24.1. Target Diagram

```mermaid
flowchart LR
    C["Checkout team"] --> GC["Grafana Checkout permissions"]
    P["Payments team"] --> GP["Grafana Payments permissions"]
    S["Platform SRE"] --> GS["Grafana incident permissions per duty"]
    GC --> DC["Checkout datasource/tenant"]
    GP --> DP["Payments datasource/tenant"]
    GS --> DC
    GS --> DP
    DC --> M["Checkout Metrics + Logs + Traces"]
    DP --> N["Payments Metrics + Logs + Traces"]
```

This diagram illustrates **authorization goals**, not a claim that connections must be two separate Grafana instances. Implementation can use multiple orgs/instances, datasource permissions/RBAC plus backend tenancy, LBAC if supported, or combinations thereof.

### 24.2. Expected Minimum Permissions

| Entity | Checkout Dashboard | Payments Dashboard | Query Checkout datasource | Query Payments datasource |
| --- | --- | --- | --- | --- |
| Checkout User | View | Deny | Allow | Deny |
| Payments User | Deny | View | Deny | Allow |
| Authorized Platform on-call | View | View | Allow | Allow |
| Checkout CI service account | Edit within granted scope | Deny | Only if pipeline requires | Deny |

**Deny in this table represents the target policy outcome**, not a guarantee that the Grafana permissions UI always offers a "Deny" button overriding broad grants. In additive permission models, achieving Deny requires **not granting broad access in the first place**, revoking default grants, and enforcing backend isolation.

### 24.3. Architecture Varies by Edition

- For OSS: often requires separating Grafana organizations/instances or using backend/gateway tenancy, lacking the same extended datasource permissions/RBAC as Enterprise/Cloud.
- For Enterprise/Cloud: can restrict datasource Query per principal and apply RBAC actions/scopes; if filtering **inside** a datasource is needed, check LBAC/backend support.
- For Loki/Prometheus LBAC: verify Cloud or Enterprise GEL/GEM backend requirements and team membership rules; do not assume every datasource supports it.
- For traces: verify Tempo/Cloud Traces LBAC status explicitly; do not assume every Tempo datasource isolates by service attribute automatically.
- For all editions: backend tokens/tenants must not exceed target scope, and direct query paths must be protected.

## 25. Permission Testing: Negative Tests Are Mandatory

A policy is only verified when **unauthorized** principals cannot reach out-of-scope data **through valid paths in a test environment**.

### 25.1. Baseline Test Matrix

| Test ID | Principal | Action | Expected result |
| --- | --- | --- | --- |
| T1 | Checkout Viewer | Open Checkout Dashboard | Permitted |
| T2 | Checkout Viewer | Open Payments Dashboard | Blocked per permissions |
| T3 | Checkout Viewer | Query Checkout datasource | Permitted |
| T4 | Checkout Viewer | Query Payments datasource | Query blocked |
| T5 | Checkout Viewer | Query Payments scope via shared datasource | Blocked by LBAC/backend isolation if required |
| T6 | Payments Viewer | Query Checkout datasource | Blocked |
| T7 | Authorized Platform SRE | Query both sources in incident scope | Permitted per policy |
| T8 | Checkout CI token | Edit Payments dashboard | Blocked |
| T9 | Checkout Editor | Edit datasource permissions | Blocked unless granted Admin |
| T10 | Expired/revoked account | Continue using token or session | Invalidated per applicable policy |

Never use sensitive production data to "prove" a leak. Create **synthetic marker metrics/logs/traces** in a sandbox or test tenant to observe results clearly without reading private content.

### 25.2. Sample Queries for Sandbox Testing

PromQL example looking up a test metric by service:

```promql
access_test_marker{team="payments", environment="sandbox"}
```

LogQL example finding a synthetic event:

```logql
{team="payments", environment="sandbox"} |= "access-control-test-marker"
```

TraceQL example finding a test trace by resource service:

```traceql
{ resource.service.name = "payments-access-test" }
```

These are hypothetical examples; metrics/logs/traces must be **legitimately emitted in the sandbox**, not assumed present. If queries return No data, verify the marker actually ingested and an *authorized* account can see it. Only when baseline data exists can you conclude a principal's query was restricted.

### 25.3. Three Outcomes to Distinguish

1. **Permission denied/forbidden:** indicates policy denial, though you must confirm which layer emitted it.
2. **No data/empty:** can stem from filters, sampling, retention, time windows, or missing metrics; **insufficient security proof alone**.
3. **Query error/timeout:** can stem from networking, plugins, auth, syntax, rate limits, or backend errors.

In permission testing, always include a **positive control**: an authorized user querying and seeing the exact synthetic marker. If even authorized users get No data, negative tests are invalid.

## 26. Case Study: Payments Folder Locked Yet Payments Still Queryable

### 26.1. Context

An organization deploys Grafana with three datasources:
- `prom-prod-global` holding metrics for both Checkout and Payments.
- `loki-prod-global` holding logs for both teams.
- `tempo-prod-global` holding traces across services.

Administrators restrict the `Payments` folder to Team Payments and assume data is isolated. A Checkout Viewer cannot see the Payments dashboard yet can still query `prom-prod-global` under default permissions. An engineer discovers in a **sandbox test** that querying a hypothetical metric with `team="payments"` still returns results.

This is a simulated scenario to learn permission design analysis—not a guide to accessing private data.

### 26.2. Root Cause Analysis

- Folder permissions only restrict dashboard resources.
- Datasource `prom-prod-global` still grants Query to Checkout.
- Datasource/backend lacks mandatory label/tenant policies.
- Dashboard variable `team="checkout"` is solely a UX filter.
- No negative test was run for the same user outside the Checkout dashboard.

### 26.3. Remediation Options

**If using OSS:** split resources/organizations/instances and use **tenant-scoped backend datasource credentials**, or a trusted policy-enforcing gateway, and test direct access paths too. Never attempt to substitute folders/variables.

**If using Enterprise/Cloud:** use datasource permissions so teams only Query approved datasources. If a shared datasource remains mandatory, evaluate edition/backend-supported LBAC or backend tenant policies.

**For Loki/Tempo:** inspect tenants, rules, and feature limits separately. Never mechanically apply a Prometheus label policy assumption to traces.

### 26.4. Completion Criteria

- Checkout still views Checkout dashboards and queries Checkout datasources.
- Checkout cannot query Payments datasources/data via authorized test paths.
- Payments similarly cannot read Checkout outside policy.
- Authorized Platform SREs can still investigate cross-service incidents.
- Viewer/Editor/service accounts are all tested.
- Dashboard links, alerting, provisioning, and datasource credential mappings remain functional.
- Policies and test evidence are archived per governance workflows.

## 27. Lab Exercise: Checking Edition Availability and Designing Safe Permissions

Perform this lab in a **sandbox** where creating test resources is allowed or an admin assists. Even without Admin/RBAC rights, you can complete the **audit, permission matrix design, and test-result interpretation** without altering production policies yourself.

### Step 1 — Record Deployment Details

Record Grafana edition, version, relevant license/Cloud plan, backend datasource types (Prometheus, Loki, Tempo), and whether the org uses LBAC/RBAC features. Mark details you lack permission to inspect as **Unknown**; never guess.

### Step 2 — Separate Existing Permissions

In the lab environment:
1. Check the test user's basic role.
2. Check Checkout/Payments folders and permission inheritance.
3. Check datasource Query/Edit/Admin permissions if UI allows.
4. If RBAC exists, inspect fixed/custom roles and assigned actions/scopes.
5. Record backend tenant/credential scopes provided by the admin.

Build a table: "principal → resource → action → data scope → expected result."

### Step 3 — Emit Non-Sensitive Marker Data

In the sandbox, create or request two clearly labeled synthetic markers:
- Checkout marker.
- Payments marker.

If you do not control backends, use an admin-provided dataset. Never touch customer or private data to test permissions.

### Step 4 — Verify Positive Controls

Log in with each team's authorized account:
- Query the team's own marker.
- Record timestamp, datasource, query, and outcome.
- Confirm datasources error-free and data present in the time range.

### Step 5 — Run Negative Controls

Using the low-privilege Checkout account:
- Try opening the Payments dashboard.
- Try picking the Payments datasource in Explore if Explore is permitted.
- Run a test panel query permitted by lab policy.
- Try querying the Payments marker via a shared datasource if isolation is targeted.

Stop as soon as the test proves the expected behavior per procedure; never collect real data or attempt unauthorized bypasses.

### Step 6 — If Enterprise/Cloud, Observe Datasource Permissions

Pick a sandbox datasource under Admin supervision:
- Record existing grants, especially default basic-role Query access.
- Pick a test principal and appropriate Query right.
- Remove unnecessary test grants per plan.
- Re-run T1–T9 from the checklist.
- Restore baseline settings upon finishing.

Never experiment directly on production datasources serving on-call shifts.

### Step 7 — If LBAC Exists, Test Actual Behavior

Only when product/backend support it and the sandbox permits:
- Inspect rules/team memberships.
- Test a user in one team.
- Test a user in multiple teams.
- Test a principal with no rules.
- Test queries with exact selectors vs. broad selectors.
- Check behavior/errors if the datasource is provisioned.
- Document backend type, version/feature status.

Never draw conclusions solely from an LBAC button name or label existence.

### Step 8 — Test a Service Account

Create/obtain a narrowly scoped sandbox service account, e.g., managing only test dashboards. Verify its token cannot modify datasources or out-of-scope dashboards. Never print tokens in screenshots/logs/reports; revoke tokens when done.

### Step 9 — Check Other Consumers

Cross-check:
- Panels/dashboards as Viewer.
- Permitted Explore/query APIs.
- Server-side alert rules.
- Provisioning/GitOps and data links.
- Externally shared dashboards if enabled in sandbox (never publish sensitive data).

Never alter settings outside approved scope just to "complete a test."

### Step 10 — Write Verifiable Conclusions

Reports should include:
- Edition/version/license/features.
- Datasource UIDs, backend types, and tenant mappings.
- Effective roles/permissions at each layer.
- Positive/negative controls using synthetic markers.
- All `Allowed`, `Denied`, `No data`, `Unknown` outcomes.
- Observed scope/grant gaps without exposing sensitive data.
- Edition/backend-accurate remediation recommendations and post-change verification steps.

## 28. Quick Diagnostic Table

| Symptom | Possible cause | How to investigate |
| --- | --- | --- |
| Permissions tab missing on datasource | Edition/license/feature/permission/UI version mismatch | Verify edition and Admin rights |
| Viewer cannot open dashboard yet queries datasource | Folder/dashboard blocks, datasource query still open | Compare effective folder vs. Query permissions |
| RBAC enabled yet user reads all datasources | Basic role/team/broad grants remain | Audit effective grants and default rights |
| Viewer opens panel yet sees No data | Query blocked, wrong label, datasource down, or empty time range | Test positive control, check query errors/details |
| User can Query yet cannot edit datasource | `Query` differs from `Edit` | Check permission level |
| Team barred from logs yet LBAC still returns logs | Missing rule, team membership, unsupported datasource, or default semantics | Check rules and backend using markers |
| One dashboard blocked yet Explore queries work | Policy only limits UI/folders | Need datasource/backend isolation |
| Service account edits out-of-scope datasource | Token inherits broad role or wrong role assigned | Audit service account effective role |
| Child folder has lower rule yet user still Edits | Higher grant from parent/team/basic role | Check inherited grants |
| Direct backend API returns out-of-scope data | Unrestricted backend tokens/networks | Check tenant credentials/gateways |
| Loki queries differ across users | Tenant/LBAC/filter/permission differences | Compare sources and markers without quoting sensitive data |
| Tempo trace ID lookup returns No data | Sampling, retention, tenant policy, or bad ID | Use positive control first |
| LBAC Tempo missing on self-hosted Tempo | Cloud Traces preview feature does not apply | Check official support matrix |
| Provisioned datasource cannot configure LBAC in UI | LBAC provisioning limits | Follow UI/feature docs, design suitable datasources |
| Assigned narrow custom role yet retains broad rights | Basic/fixed/team grants accumulate | Check all grant sources |
| Revoking permission stops alerts from firing | Alerting queries need separate permissions/scopes | Check server-side alerting and consumer mappings |
| Viewers see annotations holding sensitive content | Alert/dashboard output uncontrolled | Minimize annotation content and view permissions |
| External share link leaks info | Public queries expose stored data | Pause/revoke, review scope and policy |
| UI permission edits vanish after deploy | Provisioning/GitOps reconcile | Edit source of truth and verify runtime |
| Grafana permissions valid yet direct backend insecure | Only frontend protected | Restrict backend auth/network/tenancy |

## 29. Edition-Aware Permission Design and Review Checklist

- [ ] I distinguish **dashboard/folder** permissions from **datasource query** permissions.
- [ ] I know the actual Grafana **OSS/Enterprise/Cloud** edition, version, and license/plan conditions.
- [ ] I do not claim OSS has no permissions: basic roles and folder/dashboard permissions exist.
- [ ] I do not assume every Enterprise/Cloud deployment enables all RBAC/LBAC features.
- [ ] I verify basic role, fixed/custom roles, and team memberships of the principal.
- [ ] I check for broad default `Query` grants from Viewer/Editor/organization.
- [ ] I understand `Query`, `Edit`, and `Admin` are distinct levels.
- [ ] I do not use hidden Explore menus, dashboard variables, or secret URLs as authorization.
- [ ] I inspect datasource UIDs, datasource credentials, and backend tenant scope.
- [ ] I clearly identify when LBAC is needed and which backends support that policy.
- [ ] I verify preview/GA status, plugin support, and provisioning constraints.
- [ ] I plan for users spanning multiple teams or having zero LBAC rules.
- [ ] I restrict data directly at the backend, not merely in the query UI.
- [ ] I protect service account tokens and avoid unneeded broad roles.
- [ ] I verify folder permission inheritance and high-privilege organization admins.
- [ ] I check alerting/reporting/provisioning and server-side datasource consumers.
- [ ] I evaluate risks of externally shared dashboards and exported snapshots.
- [ ] I use valid synthetic markers, positive controls, and negative tests.
- [ ] I never treat `No data` as definitive proof of `Access denied`.
- [ ] I document policies, owners, provisioning sources, tests, and review schedules.
- [ ] I maintain a permission rollback plan that preserves on-call operations.
- [ ] I keep tokens, PII, and customer info out of test reports.

## 30. Self-Assessment Questions and Reference Answers

**Question 1 — Boundaries:** Why is granting View only on the Checkout folder insufficient to guarantee Checkout users cannot query Payments metrics?

**Question 2 — Editions:** Can OSS use basic roles and folder permissions? Where do extended datasource permissions/RBAC typically live?

**Question 3 — Permission levels:** How do datasource `Query`, `Edit`, and `Admin` differ? Which level does someone reading logs only need?

**Question 4 — Additive grants:** A custom RBAC role grants Query only on the Checkout datasource, yet the user can still query Payments. Which permission sources should you check?

**Question 5 — LBAC:** How do datasource permissions differ from LBAC in terms of **data scope**?

**Question 6 — Backends:** If Grafana UI blocks Payments yet a shared backend token reads both tenants, where does risk remain?

**Question 7 — Traces:** Why cannot a trace ID act as an access key? When can self-hosted Tempo LBAC not be assumed available?

**Question 8 — Testing:** Querying the Payments marker returns No data from a Checkout account. Why is that insufficient to prove the policy works?

**Question 9 — Service accounts:** Why shouldn't you use a long-lived Organization Admin token for a job that only deploys Checkout dashboards?

**Question 10 — Sharing:** An externally shared dashboard is view-only and disallows arbitrary queries. Can data leakage risks still exist?

### 30.1. Reference Answers

1. Folders protect dashboard resources; Query permissions on datasources/shared backends are a separate boundary. Datasource permissions, LBAC, or backend tenancy are needed depending on edition.
2. Yes; OSS has basic roles and folder/dashboard permissions. Extended datasource permissions and fine-grained RBAC are documented under Enterprise/Cloud with matching features/entitlements.
3. `Query` runs queries; `Edit` alters config and can delete the datasource; `Admin` also manages permissions. Log readers typically need `Query` only on the right datasource/tenant.
4. Basic roles, team-granted permissions, direct grants, fixed roles, service accounts, admin rights, and backend credential scopes.
5. Datasource permissions decide whether **the whole datasource** can be queried; LBAC can filter **labels/attributes inside the datasource** when backed and supported.
6. Backend/API/network paths remain open; credentials/tenants must be scoped rather than relying solely on the UI.
7. A trace ID is only an identifier; backend tenancy/auth governs read rights. Trace LBAC applies conditionally to Cloud Traces/preview, not automatically to self-hosted Tempo OSS.
8. Markers might be absent, time range wrong, ingestion lagging, queries broken, or permissions blocking. You need a positive control from an authorized account plus valid negative tests.
9. Tokens inherit broad roles, widening blast radius and complicating rotation; use dedicated service accounts with workflow-level least privilege.
10. Yes. Shared panels/queries can expose data unfit for public release; review scope, annotations, links, and publication policies.

## 31. Official Docs to Verify Capabilities by Version

The following Grafana Labs pages are starting points for verifying product/version/plan details; URLs may reorganize over time:

- [Grafana — Roles and permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/)
- [Grafana — Role-based access control (RBAC)](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/)
- [Grafana — Data source management and permissions](https://grafana.com/docs/grafana/latest/administration/data-source-management/)
- [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/)
- [Grafana — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/)
- [Grafana — Label-Based Access Control for data sources](https://grafana.com/docs/grafana/latest/administration/data-source-management/teamlbac/)
- [Grafana — Service accounts](https://grafana.com/docs/grafana/latest/administration/service-accounts/)
- [Grafana — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/)

Do not treat a `latest` doc page as exact for every deployment. When operating version-pinned systems, check that version's docs alongside current license/Cloud plan policies.

## 32. Summary: Protecting Data at Real Boundaries, Not Just Dashboards

A shared dashboard may restrict editing while still requiring controls over **which data viewers are allowed to query**. Quick mental map:

- **Dashboard/folder permissions:** who views/edits display content.
- **Datasource permissions:** who Queries/Edits/Administers each datasource, per matching Enterprise/Cloud features.
- **Extended RBAC:** exact actions/scopes across Grafana resources.
- **LBAC:** when supported by backends, filters data by labels/attributes inside a datasource; verify Cloud/Enterprise prerequisites and preview status carefully.
- **Backend tenancy/credentials/networking:** final data-protection boundary, essential even with well-configured Grafana permissions.
- **Negative tests:** proof that unauthorized principals cannot extract out-of-scope synthetic markers while authorized principals access valid data cleanly.
- **Least privilege and auditing:** govern service accounts, provisioning, public sharing, and server-side consumers.

**Key Takeaways:** **Dashboard permissions do not equal data permissions.** To protect Prometheus, Loki, and Tempo when sharing dashboards, identify edition and active features, verify Query grants, RBAC, and tenancy, and prove behavior with both positive and negative tests. For any organization needing true data isolation, **a tidy UI never replaces datasource and backend access controls**.