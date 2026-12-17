# Testing View Permissions and Sharing Capabilities with Real Roles

## Learning Objectives

After this lesson, learners can:

- Distinguish Grafana user permissions from data source and backend data-read permissions.
- Explain basic roles Viewer, Editor, and Admin and the limits of inferring access solely from role names.
- Inspect effective permissions derived from organization, team, folder, dashboard, or RBAC grants.
- Distinguish sharing via authenticated internal URLs, invites, snapshots, public dashboards, anonymous access, and iframe embedding.
- Verify whether a shared link actually grants view access or merely navigates to a resource still requiring login and permissions.
- Assess risks when snapshots or public links embed pre-queried data even when the original dashboard is restricted.
- Test dashboards, Explore, data sources, and logs/traces links using actual granted accounts and roles.
- Design positive and negative tests proving users can view authorized data and are blocked from unauthorized scope.
- Distinguish automation service accounts from interactive human identities.
- Revoke links/permissions, handle users switching teams, and retest permissions after changes.
- Produce test evidence documenting Grafana version/edition, identity, role, resource, data source, outcomes, and limitations.

## 1. Why Must You Test with Real Roles?

A dashboard opening under an Admin account does not prove Viewers or Editors can open it. Conversely, a dashboard displaying cleanly for a Viewer does not prove that user cannot query another data source via grants assigned elsewhere.

Consider an operations team:

- Checkout Viewers only need to see the production HTTP dashboard.
- Payments Editors need to edit staging dashboards and query test sources.
- Admins administer organizations, users, data sources, and system settings.
- A service account runs reporting or provisioning.

Sharing a dashboard URL may only help recipients reach the right page; they still need to authenticate and hold permissions. A snapshot or public link, however, can expose captured data outside standard login flows depending on features and configuration. Those two sharing modes carry completely different risks.

**The goal of permission testing is verifying behavior with real identities and real data within authorized scope.** Admin screenshots, dropdown states, or role names alone are insufficient to prove another user's permissions.

## 2. Separating Identity, Role, Resource, and Data Scope

| Component | Question | Example |
| --- | --- | --- |
| Identity | Who is accessing? | SSO user, local user, service account |
| Role | What basic permission group does the user hold? | Viewer, Editor, Admin |
| Team / group | Which teams does the user belong to? | SRE, Payments, Checkout |
| Resource permission | What actions are allowed on which resources? | View folder, edit dashboard |
| Data source permission | Which connections can they query? | Production Prometheus |
| Backend scope | Which data can credentials/tenants read? | Metrics tenant A, Loki tenant B |
| Sharing mode | Through what mechanism is data shared? | Authenticated link, snapshot, public view |

### 2.1. Role Names Do Not Tell the Whole Story of Effective Permissions

A user assigned the Viewer role may gain extra access or face tighter restrictions through team memberships, folder/dashboard permissions, custom RBAC, or data source permissions depending on deployment settings. Always inspect effective permissions for the specific identity rather than guessing from the role label.

### 2.2. Dashboard Permissions Are Not Backend Authorization

Dashboard view permissions govern who can open the dashboard resource. Backend/data source authorization governs which queries can retrieve data. A dashboard displaying only checkout panels does not prove the viewer is restricted solely to checkout data.

### 2.3. Service Accounts Are Not Human Users

Service account tokens run automation or reporting under dedicated scopes. Never use a service account's rights to claim Viewers hold identical access, and never issue overly broad tokens just to make a dashboard work.

## 3. Multi-Layer Permission Verification Model

~~~mermaid
flowchart TD
    U["User / service identity"] --> A["Authentication"]
    A --> R["Grafana role + team"]
    R --> F["Folder / dashboard permissions"]
    R --> D["Data source access"]
    D --> P["Prometheus / Loki / Tempo"]
    P --> B["Backend tenant / resource policy"]
    F --> V["Dashboard view"]
    B --> Q["Authorized query result"]
    Q --> V
    S["Share mode: link / snapshot / public / embed"] --> V
~~~

This diagram outlines layers to evaluate rather than claiming every Grafana deployment enforces one rigid sequence. Actual enforcement depends on Grafana edition/version, plugins, authentication mode, data source access mode, and backend configuration.

### 3.1. Authentication First, Authorization Second

Authentication verifies identity. Authorization decides which resources and data that identity may access. A dashboard link replaces neither.

### 3.2. Dashboard Permissions

Users may be permitted to view dashboards, edit dashboards, or administer folders. Exact granularity and grant options depend on Grafana version and edition.

### 3.3. Data Source and Backend Permissions

Grafana can query backends using credentials configured in the data source. The backend may see a shared credential rather than individual Viewer identities. When it does, inspect both Grafana data source query permissions and backend credential/tenant scope.

## 4. Basic Roles: Viewer, Editor, and Admin

Grafana generally provides basic organization roles. Exact capabilities vary across editions, versions, and supplementary RBAC grants.

| Role | Typical Need | What to Verify |
| --- | --- | --- |
| Viewer | View granted dashboards and data | Can they view folder/dashboard? Which data sources can they query? Is Explore allowed? |
| Editor | Create/edit granted dashboards and content | Can they edit dashboard/folder? Can they manage data sources? |
| Admin | Administer org or instance per scope | Is scope Org Admin or Server Admin? Can they manage users and data sources? |

### 4.1. Viewer Does Not Mean Static Screenshot Access

Viewers often still execute live queries to render panels. Whether they can open Explore, edit panels temporarily, inspect/export data, or call APIs depends on permissions and configuration. Never assume Viewers receive only static pictures.

### 4.2. Editor Cannot Automatically Manage All Data Sources

Dashboard editing rights differ from managing credentials, data sources, or users. Verify actual grants rather than assigning Editor and assuming everything works.

### 4.3. Admin Has Multiple Scopes

Organization Admin and Server Admin / instance administrator are not necessarily identical. Verify admin boundaries in your specific edition and deployment.

### 4.4. Custom Roles and Fine-Grained RBAC

Fine-grained RBAC, granular resource permissions, and data source permissions may depend on Grafana Enterprise/Cloud, version, and licensing. Never rely on docs from a different edition to assume features exist in your running deployment.

## 5. Permissions by Team, Folder, and Dashboard

A user can acquire permissions via several paths:

- Basic organization role.
- Team memberships.
- Folder permissions.
- Dashboard-specific permissions or grants.
- Custom RBAC roles/assignments where supported.

### 5.1. Inspecting Effective Access

When a Viewer opens a dashboard, determine:

1. Exact authenticated identity.
2. Basic role and active organization.
3. Relevant team memberships.
4. Parent folder and inherited permissions.
5. Any dashboard-level overrides or grants.
6. Permissions on referenced data sources and backends.

Do not stop after seeing `"Viewer"` on a user profile line.

### 5.2. Inheritance and Overrides

Folder/dashboard permission models can include inheritance, overrides, or additive grants depending on Grafana version. Moving a dashboard into a different folder can alter effective access even when panel JSON does not change.

### 5.3. Test Both Direct Users and Team Members

When permissions are granted via teams, test with a real identity belonging to that team. Also test removing a user from a team and verifying access disappears after identity/group synchronization per deployment behavior.

### 5.4. Least Privilege

Grant only the access required for the role: viewing dashboards, editing dashboards, and managing data sources are distinct tasks. Never assign Admin merely to resolve a dashboard-opening error.

## 6. Dashboard View Permissions vs. Data Source Query Permissions

These are two separate questions:

**A.** Can the user open the dashboard?

**B.** When panels execute, can the user/credential query the data source and backend data?

### 6.1. Dashboard Opens, Yet Panels Error

Possible causes:

- Missing Grafana data source query permissions.
- Expired or under-scoped backend credentials.
- Invalid tenant.
- Backend policy rejecting the query.
- Plugin incompatible with the active auth mode.
- Network outage or backend unavailability.

### 6.2. Dashboard Fails to Open Despite Data Source Access

A user might hold rights to query a data source elsewhere while lacking permissions on this specific folder or dashboard. Data source access does not automatically grant dashboard permissions.

### 6.3. One Dashboard, Multiple Data Sources

Panels can target Prometheus, Loki, or Tempo independently. A Viewer might load metrics while logs or traces are denied. Test every source; never infer across sources from one working panel.

### 6.4. Shared Backend Credentials

If Grafana uses one shared service credential for all users, the backend sees only that shared credential. Verify Grafana data source permissions and backend token scope. A hidden variable like `service=checkout` does not restrict backend authorization.

## 7. Explore, Inspect, and Other Query Paths

Dashboard view is not the only query path. Depending on permissions and version, users may or may not be able to:

- Open Explore.
- Execute ad-hoc queries against data sources.
- Open Query Inspector or inspect data frames.
- Edit panels or queries temporarily.
- Export dashboard JSON or CSVs.
- Call HTTP APIs using tokens.

### 7.1. Never Assume Identical Capabilities for All Viewers

Exact capabilities depend on roles, custom permissions, editions, plugins, and configuration. Always test with the real target account.

### 7.2. Never Treat a Hidden UI Button as Proof of Denial

A missing UI control may reflect UI settings, feature flags, or layout roles. Conclude enforcement only when requests are genuinely rejected at a trusted enforcement layer.

### 7.3. Test Query Paths Within Authorized Scope

In a lab, use test identities and synthetic data to probe which query paths policy allows. Never attempt to access unauthorized production tenants or datasets.

## 8. Sharing via Internal Authenticated URLs

An internal dashboard link helps recipients jump to the right UID, folder, variables, and time range. It **never grants permissions by itself**.

Example:

~~~text
/d/checkout-health/checkout-overview?var-environment=production&var-service=checkout&from=now-1h&to=now
~~~

### 8.1. Recipients Must Authenticate and Hold Permissions

Unauthenticated recipients are typically redirected to login. After authenticating, Grafana still enforces folder, dashboard, and data source permissions.

### 8.2. Variable Parameters Are Not Access Tokens

Parameters like `var-environment`, `var-service`, `from`, and `to` only carry dashboard UI state. Never treat them as identity proofs or authorization tokens.

### 8.3. Test URLs Across Roles

Open the exact same link as an authorized Viewer, an unauthorized Viewer, an Editor, and an unauthenticated user (where environment permits). Record login redirects, access denials, dashboard rendering, and panel query outcomes.

### 8.4. Never Put Secrets in Query Strings

Never place passwords, tokens, session IDs, customer emails, or sensitive payloads in URLs. Browser histories, proxy logs, chats/tickets, and analytics tools log query strings.

## 9. Sharing via Invites or Direct Grants

Some workflows share dashboards by granting user/team permissions or inviting users into an organization/workspace depending on deployment.

### 9.1. Invites Differ from Public Links

Invites typically establish or extend an identity/access relationship. Recipients remain governed by organization, folder, dashboard, and data source permissions.

### 9.2. Grant to Managed Groups

Prefer managed teams/groups over per-user grants whenever identity lifecycle management is in place. When users change teams or leave the organization, removing team membership must revoke Grafana access cleanly.

### 9.3. Pre-Invite Review

- Does the recipient belong to the right domain/organization?
- Should the role be Viewer or Editor?
- Which folders/dashboards may they view?
- Which data sources do they need?
- Is production data or PII exposed?
- Is access time-bounded or subject to owner review?

### 9.4. Testing Revocation

After removing a user/team grant, reopen the link using that identity and verify access is revoked per current sync rules. Check active sessions/tokens per policy; never assume deleting a name from the UI instantly invalidates all active credentials.

## 10. Snapshots: Sharing Point-in-Time Data Copies

Snapshots capture dashboard state and queried data at creation time. Storage, snapshot servers, and expiration options depend on deployment settings and Grafana version.

### 10.1. Snapshots Differ from Authenticated Dashboard Links

Internal dashboard links require recipients to hold dashboard and data source permissions when opening. Snapshots can embed pre-fetched data captured at creation time, letting recipients view results without re-querying live sources.

### 10.2. Snapshot Risks

- May persist sensitive data inside the capture.
- May outlive changes or deletion of the original dashboard.
- Can be forwarded or downloaded.
- Can become stale and fail to reflect live updates.
- Deleting the original dashboard does not automatically delete shared snapshots/copies.

### 10.3. Before Creating a Snapshot

1. Identify recipients and purpose.
2. Audit panels, fields, annotations, and links for PII or secrets.
3. Choose snapshot mode/server per organizational policy.
4. Set expiration if supported.
5. Never export sensitive production data externally without authorization.
6. Document where the snapshot lives and how to revoke it.

### 10.4. Testing with Simulated Data

Build a test dashboard labeled `SNAPSHOT_ALPHA` and `SNAPSHOT_BETA`. Share a snapshot via lab workflow, open it in a recipient browser/session, and confirm only intended data appears in the capture.

## 11. Public Dashboards and Anonymous Access

Grafana deployments may support public dashboard sharing or anonymous access depending on edition, version, and configuration. These can bypass login within configured boundaries.

### 11.1. Public Is Not Authenticated Viewer

Public views are designed to publish a constrained dashboard/data scope. They are not equivalent to internal authenticated Viewers holding folder, team, and data source grants.

### 11.2. Anonymous Access

Anonymous access maps unauthenticated visitors to a configured role and organization. Verify the exact role, folder/dashboard access, and data source scope granted to the anonymous identity.

### 11.3. Never Enable Anonymous Access to "Fix Sharing Errors"

If an internal Viewer cannot open a dashboard, turning on anonymous or public access is a major security-boundary change, not a harmless workaround. Fix the underlying permissions instead.

### 11.4. Testing Public and Anonymous Modes

- Open the link in a clean private browser session without cookies.
- Confirm whether authentication is bypassed as configured.
- Verify dashboards and panels actually render.
- Test links/data links within lab bounds.
- Confirm unrelated dashboards and data sources remain inaccessible.
- Verify how to disable/revoke public access.

Never test public modes using sensitive production data.

## 12. Embedding Dashboards via Iframe

Embedding Grafana inside an internal portal still requires sound authentication and authorization. An iframe is merely a UI container.

### 12.1. Factors Affecting Embeds

- SSO/session cookies and `SameSite` attributes.
- CSP `frame-ancestors` or anti-clickjacking headers.
- CORS and reverse proxies.
- HTTPS, domains, and path routing.
- Viewer permissions on dashboards/folders.
- Data source and backend permissions.

### 12.2. Embedding Does Not Grant Permissions

If a user lacks dashboard permissions, an iframe does not create them. If a portal embeds via a shared session or service identity, evaluate the exact permission scope of that identity and how the portal authenticates users.

### 12.3. Never Disable Protections Just to Make Iframes Load

Never strip CSP, authentication, or security headers to fix a blank iframe. Configure SSO, proxies, and cookies per approved architecture.

### 12.4. Testing Inside Portals

Test with a valid Viewer, an unauthorized user, and an expired session. Confirm the portal never accidentally renders dashboards under an over-privileged shared session.

## 13. Sharing Permissions and Prometheus Data

Prometheus panels may display aggregated metrics, yet labels can expose internal metadata such as clusters, namespaces, instances, regions, or tenants.

### 13.1. Audit Dashboard Queries

~~~promql
sum by (service) (
  rate(http_requests_total{
    environment="production",
    service="checkout"
  }[5m])
)
~~~

This illustrative query returns only per-service rates. If another panel queries `up` cluster-wide or displays instance IPs, exposure is much broader.

### 13.2. Data Source Credentials

Grafana may query Prometheus using a stored data source credential. Verify that credential holds least-privilege scope, tenant/remote backend policies are enforced, and no unauthenticated bypass exists.

### 13.3. Never Rely on Variables to Enforce Permissions

`environment=production` and `service=checkout` are selectors, not backend authorization. If multiple tenants share one backend, verify tenant isolation at the gateway or backend.

## 14. Sharing Permissions and Loki Data

Logs frequently hold request headers, user IDs, error messages, stack traces, and payloads. Sharing a Logs panel can expose far more sensitive details than a metric Stat panel.

### 14.1. Query Scope

~~~logql
{service_name="checkout",environment="production"} |= "ERROR"
~~~

Selectors narrow the query; actual log-read permissions are enforced by data source and backend policies.

### 14.2. Tenant Enforcement

Some Loki deployments use tenant headers such as `X-Scope-OrgID`. A trusted gateway or auth layer must verify identity and inject the tenant header. Never allow users to supply arbitrary tenant IDs to widen access.

### 14.3. Snapshots and Exports

If a snapshot or export embeds raw log rows, treat it as data extracted outside live query controls. Apply dedicated retention, access, and handling policies.

### 14.4. Redaction

Hiding a column in a Logs panel does not remove PII from Loki. Redact sensitive data during instrumentation, collection, or ingestion, or segregate sources and permissions per policy.

## 15. Sharing Permissions and Tempo Data

Traces can hold span attributes, resource attributes, URLs, SQL statements, baggage, and Trace IDs.

### 15.1. Links to Traces

Links from metrics or logs to Tempo typically forward a Trace ID or query context. Links never grant permission to read traces; the backend must still authorize access.

### 15.2. Traces Can Be More Sensitive Than Metrics

Aggregated metrics may contain zero PII, while span attributes capture granular request parameters. Never infer Tempo permissions from Prometheus permissions.

### 15.3. Public Views and Snapshots

Before sharing trace visualizations, audit all attributes, labels, and query outputs included in the view. Use simulated data when testing public sharing.

### 15.4. Sampling and Retention

Recipients might see metrics yet fail to find traces due to sampling, retention, or missing permissions. Distinguish `No trace found` from `access denied` and nonexistent data.

## 16. Service Accounts and Automated Sharing

Service accounts power provisioning, scheduled reports, API integrations, and automation. They are technical identities, not human link-sharing substitutes.

### 16.1. Least Privilege

Scope tokens strictly to required resources and actions. Never issue an Admin token to a job that only reads dashboards or provisions one folder.

### 16.2. Token Lifecycle

- Store tokens in an organization-approved secret manager.
- Assign clear owners and purposes.
- Rotate and revoke on schedule and per policy.
- Never commit tokens into dashboard JSON, variables, or URLs.
- Test job failure behavior upon token expiration or revocation.

### 16.3. Report Recipients

When a service account renders reports and emails/posts them, recipient rights and report contents are separate concerns. Audit rendered content and recipient lists; recipients do not automatically need Grafana login access just to receive a report.

### 16.4. Automation Does Not Inherit the Sender's Viewer Role

Scheduled jobs run under dedicated service accounts whose scopes may differ from human users. Log the executing identity explicitly and test its permissions independently.

## 17. Role and Capability Matrix

The following table is a **testing framework**, not a guarantee of defaults across all Grafana editions. Populate expected behavior from your organization's policy and running version before testing.

| Capability | Viewer | Editor | Admin | Service Account |
| --- | --- | --- | --- | --- |
| Open granted dashboard | Usually required | Usually required | Per admin scope | Only if API/resource grant allows |
| View panel / query results | Per data source access | Per data source access | Per data source access | Per token / data source scope |
| Edit dashboard | Usually no | Per folder/dashboard grant | Per admin scope | Only if granted |
| Manage folders | Usually no | Often restricted | Per admin scope | Only if granted |
| Manage data sources | No by default | No by default | Per role/edition | Only if granted |
| Explore | Permission-dependent | Permission-dependent | Per admin scope | Not a UI identity |
| Public / share settings | No by default | Permission/feature-dependent | Per admin scope | Via API if granted |
| Export / reports | Permission/feature-dependent | Permission-dependent | Per admin scope | Per API/resource grants |

### 17.1. Define Expected Outcomes Before Testing

Never mark PASS merely because an outcome "looks reasonable." Policy owners must specify beforehand which roles may view, edit, query, or share each resource.

### 17.2. Record Actual Behavior Separately

Observed behavior may differ due to inheritance, team sync, data source permissions, edition limits, or plugins. Document exact observed behavior and investigate discrepancies.

## 18. Designing Positive and Negative Tests

Permission suites must include both allowed and denied scenarios.

### 18.1. Positive Test

Authorized Checkout Viewer:

- Opens Checkout dashboard.
- Views request rate, error rate, and p95.
- Opens Logs dashboard if granted.
- Uses valid time ranges and variables.

Expected: dashboard renders and queries return data within authorized scope.

### 18.2. Negative Test

Checkout Viewer lacking Payments permissions:

- Opens Payments dashboard URL directly.
- Follows a link from a panel toward Payments.
- Probes Payments data source/tenant via lab-approved negative test paths.
- Opens a snapshot/public view containing Payments data if restricted by policy.

Expected: access denied or zero Payments data returned. Never probe unauthorized production tenants without explicit authorization.

### 18.3. Never Treat Standalone No Data as Authorization

No data can result from time range, missing metrics, wrong labels, scrape gaps, or sampling. Verify denial responses, policies, and backend logs to confirm authorization enforcement.

### 18.4. Test Permission Changes Too

After removing a user from a team or revoking a dashboard grant, retest with that identity. Verify session/token invalidation per policy and note any propagation lag.

## 19. Identity Testing Matrix

| Identity | Resource A | Resource B | Data Source A | Data Source B | Expected |
| --- | --- | --- | --- | --- | --- |
| Viewer A | View | Deny | Query | Deny | Views Scope A only |
| Viewer B | Deny | View | Deny | Query | Views Scope B only |
| Editor A | Edit A if granted | Deny | Query A | Deny | Edits A, blocked from B |
| Test Admin | Per admin scope | Per admin scope | Per admin scope | Per admin scope | Lab/test scope only |
| Reporting service account | Granted API/read scope | Deny unless granted | Required query | Deny unless granted | Least-privilege automation |
| Anonymous / public | Public resource only | Deny private | Public data only | Deny private | Never leaks beyond published scope |

This is a template matrix. Before running, substitute simulated or authorized resources and tenants A/B and define expected outcomes per policy.

## 20. Testing Share Links Across Roles

Create a dashboard link carrying variables and time range:

~~~text
/d/checkout-health/checkout-overview?var-environment=production&var-service=checkout&from=now-1h&to=now
~~~

Test with:

1. Authenticated Checkout Viewer.
2. Authenticated Payments Viewer.
3. Authenticated Editor.
4. Unauthenticated user in a private browser window.
5. User whose permissions were revoked.

Record redirects/login prompts, access denials, dashboard rendering, panel query outcomes, data source/tenant authorization, target data links, and time range/variable values.

### 20.1. Links Do Not Grant Permissions

If Payments Viewer lacks Checkout access, a URL carrying UIDs and variables must not turn into access. Exact behavior depends on policy: dashboard denied, folder denied, or data source queries denied. Distinguish these states clearly.

### 20.2. Old URLs After Revocation

Reopen old URLs after revoking permissions. Bookmarked or chat-shared URLs must no longer grant access when authorization is sound. For snapshot/public links, evaluate revocation mechanisms independently.

## 21. Testing Snapshots, Public Dashboards, and Anonymous Modes by Role

These modes require dedicated checks because they alter where data resides and how recipients authenticate.

### 21.1. Snapshots

- Verify exact data embedded in the snapshot.
- Check storage location and expiration if supported.
- Open in a recipient browser/session.
- Revoke/delete via deployment mechanisms.
- Account for downloaded/forwarded copies per policy.

### 21.2. Public Dashboards

- Confirm feature availability and enablement in your edition/version.
- Verify exact published dashboard, fields, and data scope.
- Open from an unauthenticated browser.
- Test data links and variables.
- Disable/revoke public access and retest.

### 21.3. Anonymous Access

- Verify anonymous role and organization.
- Check folder and dashboard permissions.
- Check data source and backend scope.
- Confirm unrelated dashboards remain unreachable.
- Verify disabling anonymous access takes effect.

### 21.4. Embeds

- Test valid identities and unauthorized identities.
- Verify SSO, sessions, CSP, and reverse proxies.
- Confirm iframes never elevate privileges via shared sessions.
- Test expired sessions and revocation.

## 22. Testing Permissions Independently Across Metrics, Logs, and Traces

One dashboard may combine all three signals while access permissions differ per source.

| Signal | Data Source | Data Risk | Test |
| --- | --- | --- | --- |
| Metrics | Prometheus-compatible | Internal labels, tenant/service scope | Query scope and tenant policy |
| Logs | Loki-compatible | PII, headers, payloads, stack traces | Raw log access and redaction |
| Traces | Tempo-compatible | Span attributes, baggage, Trace IDs | Trace search/detail authorization |

### 22.1. Metrics Access Does Not Imply Logs Access

Viewers may view aggregated request counts while remaining barred from reading raw logs containing customer identifiers.

### 22.2. Logs Access Does Not Imply Traces Access

Trace details can carry distinct attributes or retention policies. Test each data source and backend scope separately.

### 22.3. Correlation Links Must Still Enforce Permissions

A link from metrics to logs/traces merely forwards context. Users still require permissions on the target data source; possessing a Trace ID or service name never acts as an authorization capability.

## 23. Diagnosing Unexpected Permission Behavior

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Viewer cannot open dashboard | Folder/dashboard permission | Inspect effective permissions and inheritance |
| Viewer opens dashboard, panels error | Data source permission or backend credential | Check query error and data source access |
| Editor edits panel, cannot edit data source | Separate resource permissions | Check RBAC and data source permissions |
| Link loops to login | SSO, cookie, proxy, or session issue | Inspect auth flow and browser settings |
| Link opens dashboard with No data | Time range, variables, backend scope, or query | Check Query Inspector and backend logs |
| Viewer A sees Viewer B's data | Overly broad shared credential or tenant policy | Inspect backend auth and tenant enforcement |
| Public link still accessible | Public resource not properly revoked | Check sharing settings and link state |
| Snapshot shows old numbers | Snapshot holds static point-in-time data | Check snapshot store and expiration |
| Removed from team, yet user retains access | Sync lag, active session, or direct/inherited grant | Inspect effective permissions post-sync |
| Anonymous visitor views private folder | Anonymous role/grants overly broad | Inspect anonymous config and folder grants |
| Blank iframe | Cookies, CSP, proxy, or auth failure | Check browser console and SSO |
| Metrics load, logs fail | Separate data source, tenant, or retention | Inspect Loki permissions and labels |
| Service account job reads too broadly | Over-scoped token | Audit token grants and logs |

### 23.1. Diagnostic Sequence

1. Identify the exact identity in the failing request.
2. Identify Grafana instance, organization, and role.
3. Inspect team memberships and resource permissions.
4. Inspect data source permissions and access mode.
5. Inspect query errors/responses within permitted bounds.
6. Inspect backend credential and tenant policies.
7. Identify sharing mode: internal link, snapshot, public, anonymous, or embed.
8. Retest with another test account holding a known scope.

Never resolve permission bugs by immediately assigning Admin; identify the exact missing permission layer first.

## 24. Safe Permission-Granting and Sharing Workflow

1. Define recipients and purpose.
2. Classify dashboard data: metrics, logs, traces, PII, internal metadata.
3. Pick the right sharing mechanism: authenticated link, team/folder grant, snapshot, or approved public mode.
4. Grant least-privilege roles and matching data source/backend scopes.
5. Test using the recipient's identity or an equivalent test identity.
6. Test both the dashboard and every underlying data source.
7. Run at least one negative denied-access test.
8. Record owner, review expiration, and revocation procedure.
9. Distribute links through approved channels without sensitive query strings.
10. Re-audit whenever users/teams, dashboards, data sources, or backend policies change.

## 25. Revocation and Sharing Lifecycle Management

Dashboard access should never outlive operational need.

### 25.1. User Changes Teams

Remove old team membership and add new team membership via identity workflows. Verify effective access post-sync and ensure no stale direct folder grants remain.

### 25.2. User Leaves the Organization

Disable/revoke identities in SSO/IdP and Grafana; audit active tokens, sessions, and service accounts separately. Never merely delete shared dashboard links.

### 25.3. Snapshot / Public Links

Revoke or delete links via supported mechanisms. Identify where snapshots or CSV downloads may have been copied and follow copy-handling policies. Downloaded files sit outside Grafana's direct revocation control.

### 25.4. Service Accounts

Revoke/rotate tokens, update automation owners, and verify jobs stop accepting old tokens. Never hand service account tokens to humans to "open dashboards."

## 26. Test Evidence and Reporting

Reproducible test results should record:

| Field | Example |
| --- | --- |
| Grafana version / edition | Tested version and license type |
| Identity | `viewer_checkout_test` |
| Role / team | Viewer / Team Checkout |
| Resource | Folder SRE / Checkout, dashboard UID |
| Data source | Prometheus UID and test backend tenant |
| Sharing mode | Authenticated URL |
| Scenario | Open Dashboard A, follow link to B |
| Expected | A allowed, B denied |
| Actual | Status code, state, render, and query outcomes |
| Evidence | Sanitized screenshots, logs, query results |
| Result | PASS / FAIL / NOT TESTED |
| Limitations | Untested access paths |

### 26.1. Never Store Secrets in Evidence

Redact bearer tokens, session cookies, credentials, PII, and sensitive payloads before attaching logs or screenshots to tickets or PRs.

### 26.2. Separate Observations from Assumptions

"Viewer does not see the Explore button" is a UI observation. "Viewer cannot query data source X" requires an explicit access test and authorization evidence.

## 27. Guided Hands-On Lab

**Prerequisites:** A Grafana lab or test organization with permissions to create at least two test users/teams, two dashboards, and two isolated mock data source scopes. If you lack permissions to create roles/data sources, pair with an administrator and test only within authorized boundaries. Never attempt to access production tenants or other teams' data.

### Part A — Prepare Identities and Resources

1. Create/prepare `viewer_alpha`, `viewer_beta`, `editor_alpha`, and `admin_test` in the lab.
2. Create two separate teams or grants A and B.
3. Create folders/dashboards A and B with simulated data.
4. Create or map data sources A and B with isolated backend scopes.
5. Document expected permissions before logging into each account.

### Part B — Test Authenticated Dashboard Links

6. Copy Dashboard A's URL including variables and time range.
7. Open as Viewer A and record outcomes.
8. Open the same URL as Viewer B.
9. Open as Editor A and verify edit permissions per policy.
10. Open in an unauthenticated private browser window.
11. Compare dashboard view access against data source query results.

### Part C — Test Sharing Modes

12. If the lab supports snapshots, create a snapshot with simulated data.
13. Open the snapshot in a recipient session and record visible data.
14. If public dashboards are supported, enable on a test resource per policy and test unauthenticated access.
15. If anonymous access is configured, verify its role and test folder/data source scope.
16. If embedding is used, test an iframe under Viewers A/B and an expired session.
17. Revoke each sharing mode and confirm links stop working as expected.

### Part D — Test Signals and Revocation

18. Open Prometheus, Loki, and Tempo panels if available.
19. Confirm Viewer A receives only Scope A per backend policy.
20. Test data links to logs/traces under the same identity.
21. Remove Viewer A from Team A / Grant A per lab procedure.
22. Reopen the old URL and confirm access was revoked.
23. Verify dedicated service accounts are not shared as human logins.

### Acceptance Table

| Criterion | Evidence | Result |
| --- | --- | --- |
| Identity | User, role, and team identified | PASS / FAIL / NOT TESTED |
| Dashboard A | Viewer A opens right scope | PASS / FAIL / NOT TESTED |
| Dashboard B | Viewer A blocked unless granted | PASS / FAIL / NOT TESTED |
| Editor | Edits granted resources only | PASS / FAIL / NOT TESTED |
| Data sources A/B | Independent query permissions verified | PASS / FAIL / NOT TESTED |
| Backend tenant | Credential/policy scope accurate | PASS / FAIL / NOT TESTED |
| Authenticated link | URL does not self-grant access | PASS / FAIL / NOT TESTED |
| Snapshot | Exposed data and revocation tested | PASS / FAIL / NOT TESTED |
| Public / anonymous | Anonymous scope obeys policy | PASS / FAIL / NOT TESTED |
| Embed | SSO, session, CSP, and identity accurate | PASS / FAIL / NOT TESTED |
| Loki / Tempo | Logs and traces tested separately | PASS / FAIL / NOT TESTED |
| Revocation | Users, links, and tokens revoked per policy | PASS / FAIL / NOT TESTED |
| Evidence | Version, identity, expected/actual attached | PASS / FAIL / NOT TESTED |

## 28. Self-Check Questions

### Question 1

Does sending an authenticated dashboard URL to Viewer B automatically grant them permission to view the dashboard?

**Hint:** No. Recipients must still authenticate and hold dashboard/folder permissions.

### Question 2

A Viewer can open a dashboard, yet the Loki panel errors. What must be checked?

**Hint:** Loki data source permissions, backend credentials, tenant scope, queries, and plugins.

### Question 3

What is the crucial difference between a snapshot and a live dashboard link?

**Hint:** Snapshots can embed a point-in-time data copy rather than re-querying live sources under live permissions.

### Question 4

Why is knowing someone's Viewer role insufficient to predict effective permissions?

**Hint:** Team memberships, folder/dashboard grants, custom RBAC, and data source permissions alter effective access.

### Question 5

What does anonymous access do?

**Hint:** Maps unauthenticated visitors to a configured role/organization; actual scope must be verified explicitly.

### Question 6

Does an iframe grant permissions if the user lacks dashboard access?

**Hint:** No. Embedding is purely presentation; authentication and authorization remain mandatory.

### Question 7

Does the backend always know which Viewer sent a query via Grafana?

**Hint:** No, not when Grafana uses a shared backend credential; check identity propagation settings.

### Question 8

Does No data prove access was denied?

**Hint:** No. It may reflect time range, labels, retention, or scrape gaps.

### Question 9

Why must snapshot/public links be audited after removing a user from a team?

**Hint:** They can have independent lifecycles and access paths outside live folder permissions.

### Question 10

What proves a Viewer can read only Tenant A?

**Hint:** Positive test on A and negative test on B using the real identity, backed by tenant policies and denial evidence.

## 29. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing as Admin and concluding Viewers work | Misses permission differences | Test with real target identities/roles |
| Checking only Viewer/Editor role labels | Misses team, folder, and RBAC grants | Audit effective permissions |
| Sharing a URL assuming recipients gain access | Link does not grant permissions | Assign matching resource grants |
| Opening dashboard cleanly, assuming data sources work | Panels may still be denied | Test each data source |
| Metrics load, assuming logs/traces load | Permissions and retention differ | Test every signal independently |
| Using hidden variables as tenant boundaries | Users can query other tenants | Enforce isolation at the backend |
| Enabling anonymous access to fix sharing issues | Widens access boundary unexpectedly | Fix grants or SSO properly |
| Sharing snapshots without payload review | Leaks sensitive copies | Review payloads and lifecycles |
| Embedding iframes with shared admin sessions | Elevates viewer privileges | Map user identities with least privilege |
| Sharing one service account token broadly | Hard to audit, over-privileged | Issue scoped tokens with owners and rotation |
| Removing user from team without retesting | Legacy access may persist via other grants | Re-check effective access post-sync |
| Treating No data as access denied | Misdiagnosis | Check auth/backend logs and queries |
| Leaving public links unrevoked | Data remains publicly exposed | Revoke and verify access fails |
| Checking folder permissions while ignoring dashboard overrides | Unexpected access remains | Review all resource grants |
| Confusing Org Admin with Server Admin | Over-grants administrative rights | Verify scopes per edition |

## 30. Pre-Handover Checklist

- [ ] Identity, organization, and Grafana version/edition clearly recorded.
- [ ] Viewer/Editor/Admin expectations defined prior to testing.
- [ ] Team memberships and effective permissions inspected.
- [ ] Folder/dashboard permissions and inheritance audited.
- [ ] Data source access tested separately from dashboard view.
- [ ] Backend credentials and tenant/resource scopes verified.
- [ ] Shared credentials are no broader than required.
- [ ] Explore, Inspect, and API paths evaluated under real permissions.
- [ ] Authenticated URLs never mistaken for access grants.
- [ ] Snapshot payloads and lifecycles reviewed if used.
- [ ] Public/anonymous access enabled only per approved policy.
- [ ] Embeds never elevate permissions via shared identities.
- [ ] Prometheus, Loki, and Tempo tested independently.
- [ ] Hidden variables/fields never used as security boundaries.
- [ ] Positive and negative tests recorded with supporting evidence.
- [ ] No data distinguished from access denied.
- [ ] Team removals and user disablements retested post-revocation.
- [ ] Service accounts have owners, least privilege, and rotation.
- [ ] URLs, logs, and screenshots expose zero secrets or PII.
- [ ] Revocation workflows exist for public links, snapshots, and tokens.
- [ ] Report documents PASS/FAIL/NOT TESTED and remaining limitations.

## 31. References

- [Grafana: Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/) — granting dashboard view/edit access.
- [Grafana: Access control and RBAC](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/) — roles, permissions, and resource access.
- [Grafana: Data source management](https://grafana.com/docs/grafana/latest/administration/data-source-management/) — managing data sources and edition/version-specific permissions.
- [Grafana: Share dashboards and panels](https://grafana.com/docs/grafana/latest/dashboards/share-dashboards-panels/) — authenticated links, snapshots, and sharing modes.
- [Grafana: Public dashboards](https://grafana.com/docs/grafana/latest/dashboards/share-dashboards-panels/public-dashboards/) — public dashboard features and deployment limits.
- [Grafana: Configure authentication](https://grafana.com/docs/grafana/latest/setup-grafana/configure-security/configure-authentication/) — authentication options and identities.
- [Grafana: Service accounts](https://grafana.com/docs/grafana/latest/administration/service-accounts/) — token lifecycles and service identities.
- [Grafana Loki: Multi-tenancy](https://grafana.com/docs/loki/latest/operations/multi-tenancy/) — tenant request model.
- [Prometheus: Security model](https://prometheus.io/docs/operating/security/) — securing Prometheus endpoints.
- [Grafana Tempo: Security](https://grafana.com/docs/tempo/latest/operations/security/) — securing trace backends.

Menus, granular permissions, and sharing modes vary across Grafana OSS, Enterprise, Cloud, versions, and plugins. Always consult documentation matching your deployed edition and version. Users, teams, tenant IDs, and dashboards in this lesson are lab examples, not verified production configs.

## 32. Key Takeaways

**A link does not grant permissions, a role name does not capture full effective permissions, and opening a dashboard does not prove every data source is queryable.** Testing must use real identities or equivalent test accounts, inspect organization/team/folder/dashboard grants, and verify data source and backend tenant scopes independently.

Authenticated links, snapshots, public dashboards, anonymous access, and iframes follow distinct sharing paths. Snapshots can retain static data copies; public/anonymous modes can bypass login within configured limits; embeds still enforce authentication and authorization. Verify revocation, copied files, and automation tokens as well.

A reliable test suite always combines **positive tests** for permitted data and **negative tests** for restricted data, executed with real roles over authorized lab fixtures. Record expected/actual results, Grafana edition/version, data sources, sharing modes, and untested boundaries. Only when permissions are verified at the true enforcement layer can dashboard sharing be certified safe.
