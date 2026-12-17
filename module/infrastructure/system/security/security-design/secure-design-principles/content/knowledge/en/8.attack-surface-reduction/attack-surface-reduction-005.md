# Reducing Privileges and Exposed Capabilities

When evolving a system, teams frequently add endpoints, grant new roles, expand service account permissions, or integrate external systems to ship features. These small changes accumulate into the **attack surface**: the set of points and capabilities that users, internal services, partners, or attackers can reach and act upon. If permissions are granted more broadly than needed or a dangerous capability is exposed across the wrong boundary, a single flaw can compromise the entire dataset and infrastructure.

In **secure design**, reducing the attack surface does not mean stripping away features. The goal is to **deliver exact legitimate behavior with the fewest privileges, fewest access points, and fewest dangerous capabilities exposed**. This lesson focuses on two complementary measures:

- **Reducing privileges:** Restricting which principals can perform which actions, on which objects, under what context and duration.
- **Reducing exposed capabilities:** Exposing across each trust boundary only capabilities truly required; narrowing the generality and impact of every remaining capability.

These two measures operationalize **least privilege**, **secure defaults**, **defense in depth**, and **fail secure**. They also give clear grounding to API design, service authorization, workload isolation, and pre-deployment architectural review.

## 1. Distinguishing Privileges, Capabilities, and Attack Surface

### 1.1. Privilege / Permission

A permission is authorization to perform an action on a specific resource. A complete permission must answer: **who** may **do what** on **which object**, under **what conditions**?

Examples:

- Accounting staff may view and export reports belonging to Tenant A, but may not read Tenant B reports.
- The report worker may read records needed for export and write files to a prefix in a staging bucket, but may not delete backups.
- The payment service may call one transaction confirmation endpoint, but may not modify IAM or access all secrets.
- Operators may view service health; permissions to alter production config are granted only when needed and must be audited.

A role named "admin" or an OAuth scope named "read" is not enough to determine effective permission scope: inspect **resources, tenants, enforcement policies, and indirect permissions**.

### 1.2. Capability

A capability is the ability to carry out a specific task provided by the system—such as signing data, decrypting, creating users, exporting all reports, executing queries, creating jobs, downloading files, or editing policies.

It may be realized as an API, admin endpoint, CLI, message queue, plugin, authorized object, or token. In the **object-capability** model, capability also carries a narrower meaning: a reference/token whose **mere possession** authorizes a holder to act on a given object. A pre-signed file download URL acts much like a bearer capability: anyone holding the valid URL can exercise the permission it represents until expiry.

**Privilege** describes what a principal is permitted to do; **exposed capability** describes the power callable or exploitable over an access path. One endpoint can expose many dangerous capabilities if it accepts arbitrary commands. Conversely, multiple endpoints reading only public info may carry lower risk.

### 1.3. Exposed Across Which Boundary?

A capability may not be public on the Internet yet still be exposed to internal services, admin accounts, logged-in users, or partners. Paths to inspect include:

- URLs, network ports, protocols, and callable HTTP methods.
- Internal APIs, queues, events, scheduled jobs, and admin tools.
- Direct access to databases, storage, caches, secret managers, or KMS.
- Permissions to run code, deploy, debug, edit configuration, or impersonate workloads.
- Webhooks, imports, plugins, file processing, callback URLs, or outbound requests.
- Credentials, tokens, and download links that can be copied or shared.

**Hiding a UI button or choosing an obscure endpoint name does not remove that endpoint's execution capability.** Security boundaries must be enforced server-side and on the actual resource.

## 2. Two Attack Surface Reduction Levers Must Work Together

| Lever | Design Question | Example | Limitation |
|---|---|---|---|
| **Reduce privileges** | Which principal may invoke the operation, on which resource? | Only assigned users may export their specific report/tenant. | Authorized principals can still abuse features within their scope. |
| **Narrow capabilities** | Do we really need to expose this capability? | API only generates templated exports instead of accepting arbitrary SQL. | Still requires checking permissions and template logic. |
| **Narrow access paths** | Who can connect to the execution point? | DBs and ops endpoints have no public route. | Internal services or leaked credentials can still attack. |
| **Limit blast radius** | If an operation is abused, what is the maximum damage? | Row limits, tenant scoping, token TTLs, quotas, and temp buckets. | Data and actions within granted scope still require protection. |

A public feature that must exist need not expose overly broad capabilities. For example, users need to download statements, yet they do not need to pick raw SQL, service roles, bucket names, or arbitrary URLs to which the server sends data.

Ask a practical question: **if an attacker compromises one user account, one service token, or one process, which functions can they invoke and how many resources can they affect?** The answer reveals effective exposure far better than counting network ports.

## 3. Mapping Capabilities Across Trust Boundaries

A trust boundary is where identities, data, or authority pass from one domain of control to another. Each crossing needs clarity on who authorizes, who enforces, and which data is trusted.

| Boundary | Capabilities Commonly Appearing | Narrowing Solutions |
|---|---|---|
| Internet → Gateway | Login, lookup, export, upload, webhook, ops routes. | Route only required paths; enforce methods, input validation, rate limits, and auth. |
| Client → API | Read/edit/delete objects, choose tenant, create share links. | Enforce user + action + object + tenant checks; never trust client-asserted roles/tenants. |
| API → Service/Queue | Spawn jobs, call payment service, emit events. | Authenticate workloads, constrain command types, targets, scopes, and quotas. |
| Worker → DB | SELECT, UPDATE, DDL, stored procedures, cross-tenant reads. | Least-privilege DB roles, parameterized queries, table/row limits; RLS where appropriate. |
| Worker → Storage/KMS | Read objects, write files, sign, decrypt, edit key policies. | Scope by key/bucket/prefix/operation; prevent runtime from granting admin rights. |
| Runtime → Infrastructure | Debug shells, host filesystem, network egress, metadata service. | Restrict runtime privileges, filesystem, network, and credentials. |
| Operator → Control plane | Deploy, edit IAM, issue secrets, disable audit, delete backups. | Separation of duties, short-lived privileges, approvals, and independent auditing. |

Diagram illustrating a reporting architecture:

~~~mermaid
flowchart LR
    USER["Tenant A user"] --> GW["Gateway: required public APIs"]
    GW --> API["Report API: object-level authz"]
    API --> QUEUE["Queue: schema-constrained jobs"]
    QUEUE --> WORKER["Report worker: workload identity"]
    WORKER --> DB[("DB: tenant-scoped data")]
    WORKER --> STORE[("Storage: private temp prefix")]
    ADMIN["Dedicated admin channel"] --> CONTROL["Control plane: strong authz"]
    CONTROL -. "Controlled deploy" .-> API
    CONTROL -. "Issue least-privilege role" .-> WORKER
~~~

An internal path remains an attack surface if attackers can reach it via leaked credentials, app bugs, or indirect permissions. **Never rely solely on network location to determine authorization.**

## 4. Reducing Privileges for Users, Services, and Operators

### 4.1. Limiting Business Privileges for Users

Instead of creating a "report-admin" role bundling every permission, separate actions:

- **View:** Read fields and reports the user is assigned.
- **Export:** Create data copies outside the UI, with explicit quotas and scope.
- **Share:** Grant access to specific recipients for a bounded duration.
- **Delete:** Delete within valid scope and conditions.
- **Manage permissions:** Modify others' access; do not implicitly bundle into read or export rights.

Every action must be checked **against the specific resource**. A user authorized to export one report is not authorized to export all reports. A Tenant A admin has no automatic rights over Tenant B.

### 4.2. Limiting Service Account Privileges

Service accounts and workload identities must perform only their technical task:

- The report worker reads only tables needed for export; its DB account needs no schema-altering rights.
- The worker writes objects only to the temp export prefix; it cannot delete backups or change bucket-wide ACLs.
- The notification service uses only fields needed to deliver notices; it needs no CSV content or transactional DB rights.
- The signing service only performs Sign operations on required keys; it cannot self-grant or alter key policies.
- Maintenance jobs use dedicated identities; never borrow human accounts or root.

Permissions must also be bounded by **environment** (development/staging/production), **duration**, and **further delegation paths**. Prefer short-lived tokens, workload identities, and rotation where supported by the platform.

### 4.3. Indirect Privileges via the Control Plane

Someone might lack direct permission to read production data yet still extract it if they can deploy arbitrary code to a service holding broad DB rights. Similarly, anyone able to edit IAM, create roles, impersonate workloads, debug memory, alter network routes, or disable auditing holds indirect privilege escalation paths.

Permission reviews must therefore cover **privilege-granting paths and ability to modify execution points**, not just read/write lists on data.

For rare tasks, consider **just-in-time** access, strong authentication, separate approvals, and audit trails. Break-glass privileges must be protected and tested rather than granted permanently to the entire team.

## 5. Narrowing Exposed Features in API Design

An API can be overly broad even with a single endpoint. Route count alone does not measure danger.

| Broad Design | Consequence If Abused | Narrower Capability Alternative |
|---|---|---|
| Endpoint accepts arbitrary SQL and runs with strong DB account. | Unintended data read/edit, DB resource exhaustion. | API accepts `reportId` and defined params; server selects parameterized query. |
| Endpoint accepts arbitrary commands or function names. | Triggers out-of-scope features, potentially arbitrary execution. | Allowlisted operations, dedicated schema and permissions per operation. |
| HTTP proxy accepts arbitrary URLs/headers with partner tokens. | Credential abuse, sending data to unintended targets. | Broker allows only defined targets and actions, restricting egress. |
| API allows unlimited exports for any logged-in user. | Bulk data exposure or system saturation. | Scoped exports, resource authz, row limits, quotas, and background jobs. |
| Upload accepts any file type and runs privileged parser. | Exposes parser bugs, resource exhaustion, or runtime compromise. | Required formats only, sandboxing, size and resource caps. |

### 5.1. Watch Parameters That Expand Capabilities

Fields such as `tenantId`, `role`, `objectPath`, `SQL`, `command`, `callbackUrl`, `serviceAccount`, or `destinationBucket` can expand capabilities if controlled arbitrarily by callers. For each field:

1. Determine who has authority to decide that value.
2. Validate schema, bounds, and allowlists server-side.
3. Verify authorization against the real action and resource.
4. Avoid letting callers choose secrets, credentials, or infrastructure endpoints.
5. Emit necessary audit logs without leaking tokens, pre-signed URLs, or sensitive data.

If the application must fetch user-supplied URLs, assess **SSRF**: block unauthorized access to loopback, private networks, metadata services, internal addresses, and redirects outside an allowlist via appropriate destination verification. Regex matching on URL strings alone is rarely enough, since DNS, redirects, and address parsing can shift.

### 5.2. UI Flags, CORS, and Endpoint Names Are Not Authorization

Hiding a UI button or using an obscure path name does not prevent clients from sending requests directly. Feature flags can limit who sees a feature, yet you must check where enforcement runs, who can edit flags, and how the system behaves when the flag service fails.

CORS lets browsers restrict cross-origin JavaScript from reading responses per policy, but does not stop non-browser tools from sending requests. APIs still need server-side authentication and authorization.

## 6. End-to-End Example: CSV Export in a Multi-Tenant SaaS

A reporting product lets Tenant A accountants download CSVs for their tenant. Initially, the API uses broad DB credentials and lets clients submit queries:

~~~typescript
// Insecure: exposes SQL and trusts client-chosen tenant.
async function exportAnyReport(req: Request) {
  const tenantId = req.body.tenantId;
  const sql = req.body.sql;
  const rows = await adminDb.execute(sql, { tenantId });
  return makeCsv(rows);
}
~~~

The flaw is not just high DB privileges. The API itself exposes a **general-purpose query execution capability**, whereas the business need is strictly templated report generation. If an authenticated attacker swaps tenant, SQL, or query predicates, session checks alone cannot stop unauthorized actions.

### 6.1. Redesigning the API Contract

~~~text
POST /reports/{reportId}/exports

Accepted inputs:
  dateFrom, dateTo: date range within policy limits
  fields: subset of exportable fields
  format: CSV (if only CSV is supported)
  idempotencyKey: identifies caller retries

Rejected:
  arbitrary SQL/command
  tenantId as authority source
  service role names or database credentials
  client-chosen destination bucket/path
  arbitrary callback URLs
~~~

Required controls:

- API authenticates requester and checks **`reports.export` on the specific report within the permitted tenant**.
- Server selects queries and allowlisted export fields, bounding rows, date ranges, sizes, and concurrent jobs.
- Queue accepts only jobs containing verified context; worker uses a dedicated identity and least privilege.
- Worker cannot expand tenant scope, choose secrets, or redirect output to public buckets.
- Object storage is private, with TTL and authorization checks when issuing downloads. Pre-signed URLs can behave as bearer capabilities and usually stay valid until expiration; where immediate revocation is required, add appropriate authorization gates.
- Audits record requester, report, scope, worker, outcomes, and errors without logging CSV data, tokens, or pre-signed URLs.

### 6.2. Safer API Pseudocode

~~~typescript
type ExportInput = {
  reportId: string;
  fields: string[];
  dateFrom: string;
  dateTo: string;
  idempotencyKey: string;
};

async function createExport(ctx: VerifiedContext, input: ExportInput) {
  // Helper represents a design model, not production code.
  if (!ctx.authenticated) return { status: 401 };
  if (!isValidInput(input)) return { status: 400 };

  const report = await reportCatalog.find(input.reportId);
  if (!report) return { status: 404 };

  const decision = await policy.evaluate({
    subject: ctx.userId,
    action: "reports.export",
    resource: report,
    tenantId: ctx.tenantId
  });

  if (decision === "DENY") return { status: 403 };
  if (decision !== "ALLOW") return { status: 503 };

  const scope = buildApprovedExportScope(ctx, report, input);
  if (!scope.ok) return { status: 422 };

  const job = await exportQueue.enqueueIdempotent({
    requesterId: ctx.userId,
    tenantId: ctx.tenantId,
    reportId: report.id,
    fields: scope.fields,
    dateRange: scope.dateRange,
    rowLimit: scope.rowLimit
  }, input.idempotencyKey);

  return { status: 202, jobId: job.id };
}
~~~

This snippet illustrates **not exposing arbitrary queries, deriving scope from trusted sources, and creating no job before authorization succeeds**. A real implementation must protect queue payloads, prevent duplicate jobs and payload tampering when reusing idempotency keys, enforce permissions during worker execution/download, handle timeouts and job states, enforce quotas, audit, and protect temporary data.

### 6.3. Privilege Narrowing After Redesign

| Principal | Needed Privileges | Unneeded Privileges |
|---|---|---|
| Tenant A accountant | Export assigned Tenant A reports. | Arbitrary SQL, exporting Tenant B, editing IAM, choosing dest bucket. |
| Report API | Authn, business authz, create and check job status. | DB superuser, reading all secrets, or changing service roles. |
| Report worker | Read required report data, write temp file prefix. | Edit balances, delete backups, grant IAM, read other tenants' buckets outside design scope. |
| Notification service | Receive required event metadata, send notices. | Read full CSVs and raw DB records. |
| Operations team | Monitor, deploy, or recover by role. | Standing privileges to alter all policies and delete all audits/backups. |

Functional impact: large exports run asynchronously, so users see a pending state. In return, the system can bound resources, retry safely, adjust quotas, revoke jobs, and avoid saturating the API for other users.

## 7. Reducing Capabilities at Network, OS, Storage, and Key Layers

### 7.1. Network Ingress and Egress

Do not expose DBs, queues, debug endpoints, metadata services, or control planes publicly without need. Use network policies and dedicated management paths to limit reachability; internal services must still authenticate and authorize.

Restricting **egress** is equally vital. If a compromised service can reach any address, it gains paths to internal systems, metadata endpoints, and exfiltration destinations. Permit only needed destinations with observability and proper change control.

### 7.2. OS and Container Privileges

Typical web applications do not need root privileges, container runtime socket access, host filesystem mounts, or powerful Linux capabilities. Depending on the platform, run as a non-privileged user, mount filesystems read-only where appropriate, minimize volumes, restrict kernel capabilities, and isolate processes/resources.

If rare maintenance tasks need elevated privileges, isolate them into separately scoped jobs/endpoints. Never turn on privileged mode system-wide for one special operation.

### 7.3. Data, Object Storage, and Copies

Permission to write an object must not imply listing the whole bucket, setting public ACLs, or deleting backups. Partition buckets/prefixes by purpose and environment, apply TTLs to temporary files, restrict share links, and protect download sessions.

Logs, crash dumps, caches, and test-environment copies can also expand the surface if they hold sensitive data. Apply data minimization, masking, and purpose-bound retention. **Required recovery backups must be retained and protected in an independent privilege domain**, not deleted unconditionally just to reduce copy counts.

### 7.4. Secrets and KMS Permissions

A service needing to sign does not need to export the private key; use KMS/HSM holding non-exportable keys with scoped Sign APIs. Still, **Sign permissions also need payload and caller policies**, because signing arbitrary data can forge transactions or tokens. Decrypt can return plaintext, so scope permissions by data and caller.

Avoid embedding service secrets in browser apps or images. Prefer workload identities and tokens with exact audience, scope, and expiry when supported.

## 8. Eliminating Unused Capabilities

Unused permissions, legacy API versions, forgotten accounts, experimental features, debug tools, inactive integrations, and unowned plugins can all become attack paths when neglected.

A sensible reduction workflow:

1. Inventory capabilities, routes, credentials, roles, and owners.
2. Observe whether valid users/services use them; verify dependency flows.
3. Agree on deprecation dates, compatibility policy, and migration paths.
4. Disable or remove at the execution point; revoke tokens/roles, delete routes, and remove related infra permissions.
5. Verify old paths are unreachable with no lingering dependent jobs/queues; monitor for functional incidents post-change.

Do not confuse **no traffic over a short window** with **no remaining need**: reconciliation, recovery, and incident response features may run rarely yet remain vital. Isolate and control their privileges rather than deleting them automatically.

## 9. Coordinating With Secure Defaults, Defense in Depth, and Fail Secure

### 9.1. Secure Defaults: New Capabilities Are Unapproved by Default

When creating a new resource, API, user, or service account, defaults should be non-public, least-privileged, deny when no matching policy exists, and issue no long-lived secrets unless needed. Enabling sharing, exporting, cross-tenant access, or admin rights must be an explicit decision.

### 9.2. Defense in Depth: Multiple Controls With Distinct Responsibilities

The gateway authenticates and throttles; the API checks resource-level permissions; the DB limits roles and rows; storage governs object access; audits are protected separately. **Never assume absolute independence**: if layers trust the same client-supplied tenant header, a single flaw bypasses multiple layers. Audit information sources, admin rights, and bypass paths.

### 9.3. Fail Secure: Errors Never Turn Into New Permissions

When the policy service returns DENY, the action is disallowed; on timeout or unknown errors, never default to ALLOW. Likewise, KMS unavailability is no reason to export private keys or write unencrypted plaintext off-policy.

Availability can be improved through redundancy, sensible timeouts, bounded retries, idempotency, and pre-analyzed degraded modes. Low-risk or public functions may continue if they do not depend on the failing control; sensitive operations must maintain safe conditions.

## 10. Process for Assessing and Prioritizing Surface Reduction

Conduct in seven steps during architecture review:

1. **Define business goal:** Who needs the feature, on which data, and what minimum outcome is required?
2. **Inventory entry points/capabilities:** Routes, HTTP methods, queue messages, jobs, CLIs, webhooks, storage, secrets, ops permissions, and deploy mechanisms.
3. **Map flows and trust boundaries:** Which principal sends what through which component, where tenant/role originate, who enforces authz, and whether direct bypass paths exist.
4. **Build effective privilege matrix:** User/service/control plane × action × resource × condition; assess impersonation, policy edits, and code deployment paths.
5. **Identify cuts/narrowing/splits:** Remove unneeded features, use narrow operation-specific APIs, restrict scopes, TTLs, quotas, data, ingress, and egress.
6. **Assess impact and residual risk:** Legitimate user experience, ops cost, backup/recovery dependencies, common-cause failure risks, and fail-secure requirements.
7. **Test, monitor, and re-review:** Attack tests from user/tenant/service perspectives, dependency faults, load limits, revocation, auditing, and performance measurement.

Reference prioritization table:

| Criterion | Signal Warranting Early Action |
|---|---|
| Reachability | Sensitive capability callable from the Internet or many unrelated workloads. |
| Privilege scale | One role can read all tenants, edit IAM, run commands, or delete data/backups. |
| Ability to alter privileges | A principal can self-assign roles, mint tokens, or edit policies unchecked. |
| API generality | SQL, commands, URLs, headers, paths, or roles chosen arbitrarily by callers. |
| Revocation/detection | Long-lived secrets, unowned assets, missing audit, no rate limiting. |
| True necessity | Legacy routes/credentials or debug tools lacking valid business flows. |

Endpoint count, role count, or security product count are secondary stats. One endpoint executing arbitrary commands can be far more dangerous than dozens of endpoints reading public content.

## 11. Testing That Capabilities Were Truly Narrowed

| Scenario | How to Test | Passing Condition |
|---|---|---|
| Tenant A user accesses Report B | Swap IDs, tenants, filter fields; call API directly. | Cannot read/export B; no unauthorized job or object created. |
| UI hides button while route stays live | Call export endpoint with a non-browser client. | API enforces real permissions, ignoring UI state. |
| Report worker credentials leaked | Access DB/storage/KMS outside job scope. | Infrastructure policy denies unneeded privileges. |
| Legacy or debug endpoint | Try deprecated routes and alternate HTTP methods. | No execution path remains or denied per contract. |
| Tampered queue job | Inject forged tenant, report, objectPath, or command type. | Worker verifies source, schema, and permissions; executes no unauthorized job. |
| Untrusted callback URL | Point to loopback, private IPs, metadata endpoints, and redirects. | Never fetches out-of-allowlist resources; leaks no credentials. |
| API overloaded | Send bursts of valid or malformed export/upload requests. | Quotas, resource limits, and load isolation protect core services. |
| Policy service timeout | Inject fault on authorization path. | Never defaults to ALLOW; returns no sensitive data. |
| User permissions revoked mid-job | Revoke while queued, processing, and pre-download. | Revocation behavior verified per policy. |
| Service token wrong audience | Present token issued for another API to report service. | Receiver rejects tokens with wrong audience. |
| Deployment privileges abused | Probe deploy/impersonate/IAM-edit paths. | No unapproved privilege escalation paths exist. |
| Backups and audits | Use runtime role to try deleting backups and editing logs. | Recovery data and forensic evidence remain protected by proper privilege domains. |

**Passing condition** is not merely HTTP 401/403. Verify real effects: DB neither returns nor alters out-of-scope data, queues spawn no unauthorized jobs, storage writes no sensitive files, and audits are not skipped.

Useful indicators include active public endpoints, over-privileged or unowned roles/service accounts, verified unused permissions removed, credential revocation time, exported data volume, cross-tenant block rate, latency for valid users, and recovery test outcomes.

## 12. Misconceptions to Avoid

**"Hiding the feature is enough."** The UI is not an enforcement point; clients still call APIs directly. Protection must run server-side and at the resource layer.

**"With WAF, VPN, or mTLS, internal calls don't need authorization checks."** Those protect certain boundaries, yet do not eliminate service compromise, misconfigured policies, or abuse of valid identities.

**"Fewer endpoints is always safer."** Operation scope per endpoint matters more. One API accepting arbitrary commands exposes more capability than many narrow APIs.

**"Only user permissions need reduction."** Workers, service accounts, CI/CD, secret managers, and the control plane often create wider indirect attack paths than user business rights.

**"A scope to read reports means reading every report."** You must still verify specific resources, tenants, states, and business conditions.

**"Not public means not attackable."** Attackers can steal credentials, compromise workloads, exploit SSRF, or abuse admin paths. Internal services still require identities and policies.

**"Delete all fallback paths to shrink the surface."** Backups, audits, and break-glass access can be crucial in incidents. Protect and scope them inside separate trust domains, and test recovery for real.

## 13. Exercises and Self-Assessment Questions

1. One API has a single endpoint executing arbitrary SQL, while another has 20 endpoints reading public content. Can you conclude the API with fewer endpoints is safer?
2. A worker was granted DB superuser to export reports. Which privileges can be stripped while keeping valid functionality?
3. A logged-in user has export rights for Tenant A. If they change `reportId` to a Tenant B report, where must enforcement live?
4. If callers can freely choose destination buckets or callback URLs, what indirect capabilities can open up?
5. Why do CORS and UI feature flags not replace server-side authorization?
6. A developer cannot read secrets directly yet can deploy code into a service holding Decrypt rights. What indirect privilege path must be evaluated?
7. How do you retire a legacy API route without breaking a scheduled monthly job?
8. If the policy service times out, how do you keep public features running without granting unauthorized exports?
9. To verify attack surface reduction, which states beyond HTTP status codes must be checked?
10. When comparing two designs, what evidence should weigh data exposure risk, functional impact, and recoverability?

**Conclusion:** Reducing privileges and exposed capabilities means governing both **who can do what** and **which capabilities the system actually exposes across each trust boundary**. Doing this effectively requires inventorying entry points, narrowing API contracts, constraining user and service privileges, evaluating indirect management paths, maintaining secure defaults, and failing securely without expanding privileges. Testing bypass paths, compromised credentials, and unavailable dependencies proves the attack surface has shrunk while preserving required business functionality.
