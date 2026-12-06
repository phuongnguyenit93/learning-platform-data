# Controlling Query Links and Shared Dashboards

Links to queries and dashboards help operations teams move quickly from an alert to investigative evidence. However, a URL can carry tenant filters, customer names, transaction IDs, internal queries, or access tokens. Broadly shared dashboards can expose data, system architecture, and security posture to people who do not need to know. Granting dashboard view access can also inadvertently allow querying a datasource with an identity broader than the viewer's own permissions.

In **DEVOPS_ALERTING_STRATEGY**, query and dashboard links are part of the alerting delivery path and incident response workflow. They must provide enough context for on-call action while adhering to least privilege, tenant isolation, data protection, and auditability. This lesson covers classifying data, controlling access, generating safe links, sharing dashboards internally or externally, managing query variables and exports, monitoring audit logs, and revoking access when the need ends.

## 1. Identify Risks Before Sharing

A dashboard is not just chart imagery. It can reveal which services are running, where infrastructure sits, load levels, dependency names, topology, ongoing incidents, and user data. A saved query can contain filter conditions or data joins that viewers should not see.

Common risks:

- Unauthorized people open a dashboard via a shared link.
- A dashboard uses a datasource credential with broad read permissions, allowing viewers to indirectly access more data than intended.
- URLs contain tokens, emails, customer IDs, or query text and get logged into browser history, proxy logs, or analytics systems.
- Publicly shared dashboards or non-expiring links are forwarded outside the organization.
- Dashboard filters are mistaken for authorization boundaries when viewers can alter queries or parameters.
- CSV/PDF exports or snapshots store sensitive data outside controlled systems.
- Users leave a team yet retain access through links, stale groups, or service accounts.

Treat dashboards, queries, datasources, URLs, sharing permissions, and exports as a connected chain of assets to protect.

## 2. Classify Data in Dashboards and Queries

Before granting access, determine what kind of data the dashboard contains and who needs to use it.

| Data level | Examples | Sharing approach |
|---|---|---|
| Approved public | Aggregated uptime metrics stripped of internal details | Can be published via approved channels |
| Standard internal | Error rate by service, latency by region | Internal users with a business need only |
| Operational sensitive | Internal hostnames, topology, endpoints, deployment configs | Restrict to operations teams and relevant owners |
| Business sensitive | Tenant, customer IDs, orders, detailed revenue | Role- and business-scope-based access control |
| Authentication secrets | API keys, tokens, passwords, private keys | Never include in dashboards, URLs, query results, or exports |

A single dashboard may mix multiple data levels. In that case, restrict permissions to the highest sensitivity level or split into separate dashboards. Never rely on dashboard titles like "General" or "Team View" to assume data is safe.

Every important dashboard and query should have an owner. The owner confirms purpose, classification, intended audience, sharing duration, and how to respond if data sensitivity changes.

## 3. Apply Least Privilege and Role Separation

Access should be granted by functional group rather than ad-hoc individual sharing. Common roles:

- **Viewer:** view authorized dashboards.
- **Editor:** modify dashboards, panels, and queries within an assigned scope.
- **Admin/Owner:** manage permissions, datasources, or organization settings per responsibility.
- **Service identity:** machine identity used to run queries or integrations; requires dedicated scope and an owner.

Not every platform uses these exact role names. Map them to the actual permissions of your system.

Principles:

- Grant only the permissions required for the task.
- Use SSO/identity provider groups to manage membership.
- Restrict Editor and Admin roles.
- Never use personal accounts as shared datasource credentials.
- Separate read-only data identities from write or administrative identities.
- Periodically review permissions and remove unneeded access.
- Maintain an emergency access procedure with time bounds and an audit trail.

Someone who needs to view charts does not necessarily need to edit queries; someone who edits dashboards does not necessarily need to administer datasources.

## 4. Enforce Permissions Across Multiple Layers

A secure dashboard requires controls across multiple layers simultaneously:

1. **Identity:** authenticate users, preferring SSO and MFA per organizational policy.
2. **Organization/workspace:** constrain users to the right organization or workspace.
3. **Folder/project:** group dashboards by service, domain, or sensitivity level.
4. **Dashboard/report:** permissions to view, edit, share, and administer.
5. **Datasource:** permissions to query the source and the data scope the datasource identity can read.
6. **Data layer:** row-level security, tenant isolation, column masking, or equivalent policies.
7. **Export/share:** permissions to download data, create snapshots, and issue links.

UI-layer permissions do not replace data-layer controls. If a dashboard hides a tenant using a filter while the datasource account can still read all tenants, anyone with query-editing rights can remove the filter. Tenant isolation must be enforced at the data source or a trusted query layer.

## 5. Do Not Treat Dashboard Filters as Security Boundaries

Dashboard filters let users choose a service, region, environment, or time range. They primarily serve usability and analysis.

Example dashboard with a tenant variable:

~~~text
tenant = customer-a
environment = production
region = ap-southeast-1
~~~

If the query merely adds a tenant condition from a dashboard variable, a user can change the variable to another tenant or alter the query if they have edit rights. Filters do not prove the user is authorized to view that tenant.

Required measures:

- Enforce tenant permissions at the database, warehouse, or API.
- Use row-level security tied to the authenticated identity.
- Never trust tenant values sent by a browser without backend verification.
- Separate datasources or credentials per tenant when the risk model requires it.
- Test with accounts from other tenants to confirm cross-tenant access fails.
- Check query exports and API endpoints, not just the dashboard UI.

Filters narrow displayed results; authorization must be verified on every request that can access data.

## 6. Protect Datasource Credentials

Dashboards may execute queries using server-stored credentials, user credentials, or a platform proxy mechanism. Understand the actual model because it determines what data viewers can reach.

Safe practices:

- Use dedicated credentials per datasource or workload group.
- Prefer read-only access for dashboards and observability queries.
- Scope permissions to only the necessary schemas, databases, buckets, or projects.
- Never grant write, DDL, or admin rights if only reading metrics is needed.
- Store secrets in a secret manager or approved secret management mechanism.
- Never embed credentials in dashboard JSON, URLs, query text, or template variables.
- Rotate secrets and revoke credentials when owners or integrations change.
- Monitor anomalous queries and authentication errors.

If the platform uses a shared service account for many viewers, carefully govern dashboard and datasource permissions because queries may run with that service account's privileges. Never assume a Viewer can only see data their personal identity is allowed to read.

## 7. Generate Query Links with Minimal Context

A link from an alert to a dashboard should help responders open the right service, environment, region, and time window. It does not need secrets or full incident data.

Example annotation:

~~~yaml
annotations:
  summary: "Checkout error rate is elevated"
  description: "Inspect checkout SLIs and dependencies in production."
  dashboard_url: "https://monitoring.example/d/checkout-health?var-service=checkout&var-environment=production"
  runbook_url: "https://runbooks.example/checkout/error-rate"
~~~

These are illustrative URLs. When implementing, verify that your dashboard platform supports the variable syntax and enforces server-side authorization.

A good link typically includes:
- A stable dashboard ID or slug.
- Non-sensitive filters with permitted values.
- A time range matching the alert if supported by the platform.
- Needed environment/region/service to orient responders.
- No tokens, passwords, query results, or personal data.

To open a specific panel, use a panel ID or platform-generated deep link. Never assemble URLs from unvalidated alert data.

## 8. Prevent Data Leakage Through URLs

URLs can appear in many places outside the recipient's browser:

- Browser history and bookmarks.
- Reverse proxy, load balancer, and web server access logs.
- Analytics or error-reporting systems.
- Chat message previews and link unfurling.
- Email gateways and notification archives.
- `Referer` headers when users navigate to other pages.
- Tickets, incident timelines, and audit events.

Therefore, never put secrets or sensitive data in query strings or paths. HTTPS protects data in transit, yet does not prevent URLs from being logged at endpoints.

If a URL would need sensitive parameters, redesign to pass data via an authenticated session or server-side state. For temporary links, use narrow-scope, short-lived, revocable tokens that grant no broader access than intended. Never put long-lived bearer tokens in URLs.

## 9. Control Query Parameters and Dashboard Variables

Dashboard variables are often injected into queries to filter by service, cluster, region, or tenant. Directly concatenating strings into SQL or a query language lets inputs alter query semantics.

For SQL, use parameterized queries or bind variables:

~~~sql
SELECT
  service,
  COUNT(*) AS failed_requests
FROM request_events
WHERE environment = :environment
  AND service = :service
  AND event_time >= :start_time
  AND event_time < :end_time
GROUP BY service;
~~~

Parameters must pass through driver or datasource binding mechanisms. Never concatenate URL values directly into SQL strings.

For finite-set variables like environment, enforce a server-side allowlist. Column names, schemas, or sort directions usually cannot be bound as normal values; map allowed choices to pre-defined identifiers.

For PromQL or metric query languages:
- Constrain label values to known catalogs.
- Properly escape regex syntax when the platform supports templating.
- Disallow arbitrary user-entered selectors when unnecessary.
- Limit query range, step, and returned series count.
- Enforce query permissions at the datasource, not just the dashboard.

## 10. Internal Dashboard Sharing

Internal sharing should favor centrally managed identity groups. Example:

| Group | Suggested permission | Scope |
|---|---|---|
| Service on-call | Viewer | Operational dashboards for the on-call service |
| Service owner | Editor | Dashboards and queries for owned services |
| Reliability/platform | Viewer or Editor per role | Relevant platform dashboards |
| Security/audit | Restricted Viewer | Approved control and audit dashboards |
| Organization admin | Admin | Administration per formal responsibility |

Place dashboards in folders/projects with clear permission inheritance. Avoid granting broad rights on a parent folder and trying to narrow them per dashboard if the platform does not support deny overrides reliably.

Before sharing, test with representative accounts from each group. Confirm viewers can only open dashboards and data in their scope, and non-members cannot open them via direct URL.

## 11. Sharing with Partners or External Users

External sharing carries higher risk because identities, devices, and storage policies sit outside direct administrative control.

Before granting access:
1. Define the purpose and minimum data the partner needs to view.
2. Assign an internal owner and obtain policy-compliant approval.
3. Prefer managed guest accounts, SSO, or controlled identity federation.
4. Separate external dashboards from internal operational dashboards.
5. Strip hostnames, topology, other tenants, personal data, and unnecessary security details.
6. Set an expiration date and access review schedule.
7. Define how to revoke access and handle downloaded exports.
8. Monitor access and data downloads if supported by the platform.

Never enable public dashboards or anonymous links just to avoid creating accounts. If the platform offers public sharing, separately evaluate data scope, indexing/caching risks, expiration, and revocation before enabling.

## 12. Distinguish Dashboard Links, Snapshots, and Exports

Different sharing mechanisms have different properties:

| Mechanism | What recipients can do | Primary risk |
|---|---|---|
| Authenticated dashboard link | Access dashboard under current permissions | Over-broad permissions or forwarded links |
| Query/deep link | Open dashboard with filter or query context | Parameter and data leakage via URLs/logs |
| Snapshot | View dashboard state captured at a point in time | Data may live outside the system and be hard to revoke |
| CSV/Excel export | Download detailed data to a device | Uncontrolled copying, storage, and sharing |
| PDF/image export | Share a static presentation | Data exposure in charts, annotations, or metadata |
| Public/anonymous link | Anyone with the link can view per platform settings | Link dissemination without identity attribution |

Snapshots do not necessarily inherit permissions from the original dashboard. Downloaded exports also cannot be revoked by removing dashboard access. Review separate policies for each sharing mechanism.

## 13. Control Exports and Downloaded Data

A dashboard may be well-protected yet exports still create copies outside the system. A CSV containing tenants, emails, transaction IDs, or incident details can become sensitive data on laptops, email, or cloud drives.

Controls to consider:

- Allow exports only when genuinely needed for work.
- Limit row counts, query ranges, and allowed columns.
- Mask or strip PII and secrets.
- Record audit events for export actions.
- Apply classification and retention to downloaded files.
- Use managed repositories when files must be shared.
- Never send sensitive exports via personal chat/email.
- Check whether snapshots and PDFs contain hidden panels, tooltips, or sensitive annotations.

If data requires ongoing analysis, provide a curated dataset with controlled access instead of repeatedly sending manual files.

## 14. Restrict Dashboard and Query Editing Rights

Edit rights can permit altering datasources, queries, links, variables, or panels. A small edit can expose out-of-scope data, overload a datasource, or break links inside alerts.

Best practices:
- Grant Editor only to owners and maintainers.
- Use reviews/version history if supported by the platform.
- Log who modifies queries, datasources, permissions, or sharing settings.
- Use vetted dashboard templates for new services.
- Separate datasource administration from dashboard editing.
- Require review before altering dashboards used in incident response.
- Verify links and queries after changing metrics, labels, or schemas.

Critical dashboards should have team ownership rather than depending on one individual. When a creator leaves the organization, ownership and update processes must continue seamlessly.

## 15. Protect Links in Alerts, Tickets, and Chat

Alert annotations frequently include dashboard URLs and runbook URLs. These links are copied across paging platforms, email, chat, and tickets. Therefore, access control must be consistent everywhere.

Good practices:
- Use stable URLs pointing to authenticated dashboards.
- Never embed bearer tokens or passwords.
- Omit customer identifiers or transaction details from URLs unless required.
- Use normalized `service`/`environment`/`region` labels.
- Check what metadata link previews and unfurls can access.
- Never craft links that bypass SSO or datasource permissions.
- When external receivers receive alerts, send only approved summaries and links.
- Verify runbook/dashboard links still work after moving folders or changing dashboard IDs.

Receiving an alert does not automatically entitle someone to view every linked dashboard. If permissions are insufficient, notifications should direct responders to request access through standard processes instead of embedding sensitive data directly into the alert.

## 16. Control Query Cost and System Impact

A broadly shared query can be executed by many users simultaneously. Overly long query ranges, unbounded regexes, high cardinality, or heavy joins can overload datasources and degrade the monitoring system itself.

Measures:
- Cap query time ranges and data point counts.
- Use recording rules for frequent aggregations.
- Limit series counts and cardinality.
- Avoid broad wildcards when unnecessary.
- Enforce query timeouts and concurrency limits.
- Monitor query duration, error rates, and resource usage.
- Cache results when consistent with freshness requirements.
- Separate overview dashboards from deep-dive investigation dashboards.

Never let an org-wide shared dashboard execute expensive raw queries every few seconds. Load-test and choose refresh intervals appropriate for the use case.

## 17. Audit Logs and Periodic Access Reviews

You should be able to answer who viewed, edited, shared, or exported data to the extent the platform supports. Audit logs may include:

- Logins and dashboard accesses.
- Changes to folder, dashboard, and datasource permissions.
- Creation, modification, or deletion of public links/snapshots.
- Edits to queries, variables, and datasources.
- CSV/PDF downloads or data exports.
- Service account creation, credential edits, and token changes.
- Changes to group memberships or owners.

Not every platform logs every dashboard view. Document auditing gaps and supplement with proxy, identity provider, or datasource logs when needed.

Periodic reviews:
1. Compare group members against current employee/partner rosters.
2. Check for ownerless or unused dashboards.
3. Confirm external shares still have a valid purpose and have not expired.
4. Review Editor/Admin permissions.
5. Audit service accounts and datasource credentials.
6. Revoke links, tokens, and permissions no longer needed.
7. Retain review evidence and approver sign-off.

## 18. Revoking Access and Handling Exposed Links

When someone switches teams, leaves the organization, or a link leaks, revoke access across every layer:

- Remove the member from identity groups or revoke guest access.
- Revoke corresponding folder/dashboard and datasource permissions.
- Disable public links or snapshots if supported by the platform.
- Revoke exposed tokens or credentials; rotate secrets as needed.
- Inspect access logs to determine access scope.
- Assess exported data and execute copy cleanup procedures.
- Update incident records and notify per policy.

Deleting a dashboard link from chat does not revoke server-side access. Likewise, changing a datasource password does not automatically delete already-downloaded CSV files. Address both online permissions and created data copies.

If a link contained a long-lived token, treat that token as a compromised credential. Revoke the token and inspect usage logs, rather than merely changing the displayed URL.

## 19. Testing Permissions and Safe Sharing

Before placing a dashboard into service, test with representative identities:

| Scenario | Expected result | Evidence |
|---|---|---|
| Viewer in authorized team | Opens dashboard within scope | Login and dashboard access |
| Viewer outside team | Denied | Access denied |
| Tenant A user tries viewing tenant B data | Cannot read tenant B data | Row-level authorization test |
| Viewer alters tenant query parameter | Backend still constrains by identity | Data-layer policy |
| User without datasource access opens deep link | Cannot retrieve data | Datasource authorization |
| URL copied to unauthenticated browser | Prompts for authentication | SSO/session control |
| Public link disabled | Old link no longer loads | Revocation test |
| Snapshot shared | Only authorized viewers and no out-of-scope data | Snapshot access test |
| Export of sensitive data | Blocked or audited per policy | Export log |
| Token revoked | Links/APIs using old token fail | Token revocation test |
| User leaves team | Permissions revoked per SLA | Identity sync/access review |
| Heavy dashboard query | Timeout/limits protect datasource | Query metrics |

Test UI, APIs, and datasources together. Hiding an export button in a dashboard does not prove the export API is blocked; a filter hiding a tenant does not prove the data layer stops cross-tenant access.

## 20. Runbook When Discovering Mis-Scoped Links or Dashboards

When a query link or dashboard is found accessible beyond its intended scope:

1. Record the URL, dashboard ID, owner, sharing type, and discovery timestamp.
2. Identify the data and tenants potentially exposed.
3. Verify whether the link requires authentication or is public/anonymous.
4. Inspect associated tokens, query parameters, snapshots, and exports.
5. Pause public sharing or revoke the link per incident procedure.
6. Revoke credentials/tokens if they appeared in URLs or logs.
7. Check access/audit logs and determine who accessed it.
8. Identify generated export files or snapshots and their storage locations.
9. Fix permissions across identity, folder, dashboard, datasource, and data layers.
10. Re-test with both authorized and unauthorized users.
11. Preserve evidence, assess impact, and notify per policy.
12. Review similar dashboards/links to prevent recurrence.

If unauthorized access to sensitive data is suspected, follow your organization's security incident response process. Never simply rename the dashboard or generate a new URL and consider the issue resolved.

## 21. Checklist Before Sharing Query Links and Dashboards

- [ ] Dashboard has a clear owner, purpose, and data classification.
- [ ] Viewers are authenticated via appropriate mechanisms, preferring SSO.
- [ ] Viewer/Editor/Admin roles follow least privilege.
- [ ] Folder, dashboard, and datasource permissions have been checked together.
- [ ] Row-level/tenant isolation is enforced at the data layer.
- [ ] Dashboard filters are not relied upon as security boundaries.
- [ ] URLs contain no tokens, passwords, PII, or sensitive query results.
- [ ] Query parameters are validated and queries use parameter binding/allowlists.
- [ ] External sharing has approval, an owner, and an expiration date.
- [ ] Public links/snapshots are evaluated and disabled if unnecessary.
- [ ] Exports have controls, masking, auditing, and retention.
- [ ] Query cost, timeouts, concurrency, and cardinality are bounded.
- [ ] Audit logging and access review schedules are established.
- [ ] Procedures exist to revoke permissions, links, and credentials.
- [ ] Tested with authorized users, unauthorized users, and other tenants.

Query links and dashboards are useful only when the right recipients can open the exact data they need. Authorization must hold from identity through datasource and data layer; URLs must carry just enough context without bearing secrets; snapshots and exports need their own lifecycle; and auditing plus revocation must work end to end. When these controls are designed alongside the alerting pipeline, dashboards enable fast response without expanding access beyond operational need.
