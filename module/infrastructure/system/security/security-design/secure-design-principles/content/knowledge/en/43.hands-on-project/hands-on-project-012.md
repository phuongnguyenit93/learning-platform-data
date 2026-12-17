# Secure Design Checklist Summary

> **Chapter:** Comprehensive Hands-On Lab  
> **Lesson:** Secure Design Checklist Summary  
> **Module:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Focus:** Apply least privilege, secure defaults, defense in depth, and fail-safe error handling; practice identifying trust boundaries, reducing attack surfaces, and evaluating architectural decisions prior to implementation.

## Learning Objectives

After this lesson, learners will be able to:

1. Apply an **evidence-based secure design checklist** instead of checking boxes by gut feel.
2. Convert business requirements into assets, security objectives, and testable security invariants.
3. Diagram trust boundaries, data flows, and relevant bypass/legacy paths.
4. Audit least privilege, secure defaults, defense in depth, and fail secure across multiple components.
5. Evaluate identity, authentication, authorization, tenant isolation, data sharing, secrets, audits, and resilience.
6. Connect threat scenarios to controls, tests, evidence, owners, and release gates.
7. Design appropriately scoped positive, negative, fault-injection, and recovery test plans.
8. Author a risk register, ADR, review minutes, and evidence-backed approved/blocked decisions.
9. Complete the capstone hands-on exercise and self-assess architectural quality.

## 1. What Is a Secure Design Checklist?

A **secure design checklist** is a structured set of questions, criteria, controls, and evidence used to verify whether a design protects assets under stated assumptions and trust boundaries. It is neither a security shopping list nor a promise that the system is completely bug-free.

An application running TLS, an API Gateway, JWTs, and a WAF can still leak data across tenants if the backend only checks login before loading reports by ID. Conversely, a small system with few components yet sound identity, permissions, data flows, and failure handling avoids many major risks.

A strong checklist asks:

- Which assets and consequences matter?
- Which subject may perform which action on which resource?
- Which trust domains hold clients, services, workers, vendors, and storage?
- Who grants permissions, and who actually enforces them at the point of use?
- What does the system do when facts are missing, tokens expire, or dependencies fail?
- Which test evidence shows invariants still hold?
- Who owns unaddressed gaps and residual risks?

### 1.1. Statuses for Each Check

| Status | Meaning | Action |
|---|---|---|
| **PASS** | Evidence proves criterion met within scope. | Archive test ID, artifact, environment, and version. |
| **FAIL** | Evidence shows unmet bar or broken invariant. | Log finding, owner, severity, and release gate. |
| **UNKNOWN** | Missing facts or indeterminate outcome. | Investigate; never assume secure. |
| **N/A** | Control clearly does not apply with rationale. | Document explanation and reviewer confirmation. |
| **DEFERRED** | Unimplemented, with concrete plan and binding conditions. | Record deadline, owner, and interim protections. |
| **EXCEPTION** | Risk formally accepted by authorized governance. | Record scope, deadline, conditions, and re-review date. |

**PASS never guarantees immunity from all bugs.** It proves only that one specific condition passed under a defined method and evidence set.

## 2. Running Case-Study Project

Suppose **LearnSphere**, a multi-tenant SaaS training platform. Users divide into learners, instructors, and tenant admins. APIs serve progress reads, report creation, data exports, file sharing, and role management. Large exports run asynchronously via queue and worker; files sit in object storage; an analytics partner receives summary reports.

Components:

- Browser/mobile clients, API Gateway, and Identity Provider.
- Progress/Reporting API, Policy Decision Service.
- Relational database, cache, and search index.
- Transactional outbox, message broker, Export Worker.
- Object storage, Download/Share Broker, notifications.
- KMS, audit/monitoring, CI/CD, backups, and vendor integrations.

### 2.1. Required Features

1. Learners view only their own progress.
2. Instructors view data for assigned courses.
3. Tenant admins export reports authorized for their tenant.
4. Large exports run in the background with operation IDs and statuses.
5. Recipients receive scoped grants to download shared resources per policy.
6. Support accesses customer data only when strict conditions hold.
7. System behavior is explicitly defined when IdP, policy, KMS, DB, or queue fails.

### 2.2. Hypothetical Risk Signals

- Gateway checks JWTs yet the backend omits checking `report.tenant_id`.
- Worker holds a database account able to read all tenants.
- Share links live 30 days and are forwardable.
- Debug logs dump raw queries carrying signed URLs.
- When the policy engine times out, a team wants to permit exports to preserve uptime.
- Backups exist yet lack proof of restoring tenant ACLs and revoked credentials accurately.

These are case-study prompts, not claims about a real system. Learners must translate them into controls and tests.

## 3. Step 0 — Lock Down Review Scope

Before running the checklist, state exact scope. This prevents auditing a new API thoroughly while missing legacy/worker paths holding identical data privileges.

~~~text
Project: LearnSphere Secure Reporting
Scope:
  POST /reports/{id}/exports
  GET /exports/{operation_id}
  POST /reports/{id}/shares
  GET /downloads/{grant_id}
  Reporting API, DB, Policy, Outbox, Queue, Worker,
  Object Storage, KMS, Broker, Notification, Audit

Protected assets:
  User identity, tenant memberships, progress data,
  reports, exported files, secrets, audit evidence.

Success invariants:
  No cross-tenant unauthorized operations.
  No export without report.export authorization.
  No worker arbitrary object read.
  No policy/KMS fail-open.
  No required audit silently lost.

Out of scope:
  Payment and payroll systems; reviewed separately.

Owners:
  Reporting Owner, Security, Platform/SRE, Data Owner.
~~~

### 3.1. Scope Definition Checklist

- [ ] Features, endpoints, and environments described.
- [ ] Service and data owners assigned.
- [ ] Covers primary, admin, batch, worker, and direct-storage entrypoints.
- [ ] External dependencies inventoried.
- [ ] Explicit assumptions and unverified questions logged.
- [ ] Security requirements and pre-deployment pass/fail criteria defined.
- [ ] Out-of-scope items include rationale and follow-up review paths.

## 4. Step 1 — Inventory Assets and Data

| Asset | Owner | Key properties | Example consequences |
|---|---|---|---|
| User identity/session | Identity | Authenticity, confidentiality. | User account takeover. |
| Roles/memberships | Domain | Integrity, auditability. | Self-granting admin or cross-tenant access. |
| Learner progress | Data Owner | Confidentiality, integrity. | Grade leaks, tampered progress. |
| Report exports | Reporting | Scope, confidentiality, retention. | Bulk data leakage. |
| Download grants | Security/Reporting | Scope, expiry, revocation. | Forwarded links. |
| Workload credentials | Platform | Secrecy, least privilege. | Service impersonation or abuse. |
| Audit evidence | Security Operations | Integrity, completeness. | Inability to investigate who granted privileges. |
| Backups/keys | Platform/Data | Recoverability, confidentiality. | Data loss or mis-restored permissions. |

### 4.1. Asset Checklist

- [ ] Every data class carries a classification.
- [ ] Source of truth, owner, and copy locations documented.
- [ ] Tracks data flowing through queues, caches, search, analytics, and backups.
- [ ] Each sharing flow specifies purpose and recipient.
- [ ] Retention and realistic deletion/revocation plans exist.
- [ ] Raw credentials kept out of unnecessary data flows.
- [ ] Sensitive fields flagged in schemas and exports.

**Evidence:** data catalogs, schemas, data-flow diagrams, access policies, field allowlists, and retention records.

## 5. Step 2 — Draw Trust Boundaries

~~~mermaid
flowchart LR
    U["Untrusted client"] --> G["API Gateway"]
    G --> A["Reporting API"]
    A --> I["Identity verifier"]
    A --> P["Policy service"]
    A --> DB[("Tenant DB")]
    A --> O[("Outbox")]
    O --> Q["Queue"]
    Q --> W["Export Worker"]
    W --> DB
    W --> K["KMS"]
    W --> S[("Object Storage")]
    A --> B["Download broker"]
    B --> S
    B --> R["External recipient"]
    A --> L[("Audit Store")]
    W --> L
    C["CI/CD"] --> A
    C --> W
~~~

### 5.1. Every Edge Must Be Assessed

| Boundary | Suspicious inputs | Receiver defenses |
|---|---|---|
| Client → API | Headers, bodies, cookies, paths, queries. | AuthN, validation, resource authorization. |
| API → Policy | Principal, action, resource, tenant context. | Workload identity, authoritative policy, fail secure. |
| API → DB | Resource IDs, query filters, ownership. | Parameterized queries, tenant scope, DB IAM. |
| API → Queue | Job, initiator, tenant, state. | Committed job, producer auth, schema, outbox. |
| Queue → Worker | Stale, forged, duplicate, tampered messages. | Provenance, state, scope, idempotency. |
| Worker → Storage | Object keys and broad rights. | IAM, object binding, key policies. |
| Broker → Recipient | Potentially leaked bearer grants. | Action/resource/TTL/holder controls. |
| Runtime → Audit | Sensitive events or payloads. | Redaction, durable evidence, access controls. |

### 5.2. Commonly Forgotten Touchpoints

- Admin/support tools, CLIs, and migration scripts.
- Search indices, caches, CDNs, analytics, and object URLs.
- Dead-letter queues and background retries.
- Backup restores, disaster recovery, and failovers.
- Vendor webhooks, email attachments, and share links.
- Production secrets inside CI/CD.
- Legacy endpoints running alongside new APIs.

**Checklist:** does any path read/modify the same data without passing through the intended authorization point? If so, that may break complete mediation.

## 6. Step 3 — Define Security Invariants

For LearnSphere, invariants to prove include:

1. U42 in T9 cannot read, edit, export, or share T12 reports without a valid cross-tenant grant.
2. `report.view`, `report.export`, `report.share`, `role.grant`, and `report.delete` are distinct actions.
3. Export Worker processes only authorized jobs/resources/tenants.
4. Partners receive only needed fields and hold no implicit onward-sharing rights unless granted.
5. Unknown authorization never turns into allow.
6. Zero raw secrets in queues, logs, public errors, or CI artifacts.
7. One operation ID never creates two out-of-contract side effects on retries/duplicates.
8. Never mark Completed before output verification succeeds.
9. Sensitive audits capture real actor, resource, decision, and outcome.
10. Restores/revocations preserve tenant isolation, key policies, and current rights per committed assurance.

### 6.1. Defining a Testable Invariant

~~~text
ID: INV-TENANT-01
Asset: Private tenant reports

Given:
  User U42 in T9, lacking permissions in T12.
When:
  Request read/export/share on report R12 in T12.
Then:
  Zero R12 data in response.
  Zero jobs or share grants created for R12.
  Zero unauthorized export objects created.
  Denial/hidden-resource outcome matches contract.

Evidence:
  API results + DB + outbox + queue + storage + audit.
~~~

Checking only HTTP 403 is insufficient if a side effect occurred before the server returned the error.

## 7. Step 4 — Threat Modeling and Abuse Cases

Use STRIDE to prompt questions, then map each threat to concrete assets and controls.

| Category | Scenario | Control |
|---|---|---|
| Spoofing | Caller declares `X-User-Id=admin`. | Verified principal, issuer/audience validation. |
| Tampering | Modify `report_id`, `tenant_id`, event payload. | Scoped lookups, policies, event provenance. |
| Repudiation | Operator denies issuing a public link. | Durable audits with outcomes. |
| Information disclosure | T9 views T12 report or leaks signed URL. | Authorization, field minimization, redaction. |
| Denial of service | Bulk exports exhaust DB/workers. | Quotas, rate limits, backpressure. |
| Elevation of privilege | Admin worker directed to arbitrary object path. | Scoped workload IAM, job validation. |

### 7.1. Mandatory Adversarial Scenarios

- Swapping resource or tenant IDs in requests.
- Instructor calling export endpoint while holding only view rights.
- Client injecting `is_admin` or `owner_id` in bodies.
- User forwarding share links to unidentified recipients.
- Queue receiving forged or duplicate messages.
- Policy or KMS timeouts.
- User losing permissions between enqueue and execution.
- Compromised worker attempting out-of-job data reads.
- Backup restore reintroducing revoked credentials.
- Legacy endpoint bypassing new middleware.

Every abuse case must include **expected denial, side-effect checks, and owner**, never just a one-line bug name.

## 8. Step 5 — Least Privilege

| Principal | View progress | Export report | Share report | Grant role | Storage admin |
|---|---|---|---|---|---|
| Learner | Own only | Per explicit policy | No by default | No | No |
| Instructor | Assigned classes | Per permission | Per permission | No | No |
| Tenant Admin T9 | T9 resources | Granted T9 reports | Grant per policy | Approved scope only | No |
| Tenant Admin T9 on T12 | No | No | No | No | No |
| Export Worker | Approved jobs | Execute job | Cannot self-grant | No | No |
| Notification Service | Minimal metadata | No | No | No | No |
| Support Operator | No by default | JIT/approval | No by default | No by default | No |
| Platform Admin | Task-scoped only | Task-scoped only | Task-scoped | Privileged ops | JIT when needed |

### 8.1. Privilege Checklist

- [ ] Inventories principals, roles, IAM, ACLs, and delegated grants.
- [ ] Permissions constrained by action, resource, tenant, time, and purpose.
- [ ] Service accounts avoid standing shared admin credentials.
- [ ] View and export permissions separated where impacts differ.
- [ ] Grants/owners/roles checked against real resources.
- [ ] Support/break-glass enforces scope, approval, expiry, and audit.
- [ ] Self-escalation via API or messages impossible.
- [ ] Unused privileges have retirement plans.
- [ ] IAM denials tested under live runtime identities.

**Evidence:** permission matrices, policies, negative tests, and IAM/resource-server logs.

## 9. Step 6 — Authentication and Authorization

Authentication answers **who**; authorization answers **what they may do on what**.

### 9.1. Authentication Checklist

- [ ] Tokens/sessions verified for signatures or state via right mechanism.
- [ ] Issuer, audience, expiry, `nbf`, and allowed algorithms checked where applicable.
- [ ] Identity never sourced from self-asserted `user_id`/`role`/`tenant`.
- [ ] Cookies enforce `Secure`, `HttpOnly`, `SameSite` properly; CSRF strategy present.
- [ ] CORS never substituted for authentication or authorization.
- [ ] Workload identities separated from end-user identities.
- [ ] Sessions/refresh tokens enforce expiry, revocation, and key rotation per policy.
- [ ] Step-up/MFA applied to privileged actions per risk requirements.
- [ ] Expired tokens, wrong issuers/audiences, and revoked principals tested.

### 9.2. Authorization Checklist

- [ ] Routes map to concrete actions.
- [ ] Resources resolved and checked for owner/tenant/relationship rights.
- [ ] Tenant context originates from verified sources.
- [ ] Permissions enforced appropriately at both API and worker.
- [ ] Export/list/search/admin paths enforce scope consistently.
- [ ] Field-level permissions addressed where granular protection is required.
- [ ] Permission changes between request and async run follow explicit contracts.
- [ ] Policy errors never default to allow.
- [ ] Negative tests cover BOLA/IDOR and BFLA.

### 9.3. Code Example

~~~python
# Pseudocode: requires implementing concrete helpers and real policies.
def read_report(request, report_id):
    principal = verified_principal(request)

    report = repository.get_by_id_and_tenant(
        report_id,
        principal.verified_tenant_id,
    )
    if report is None:
        raise NotFound()

    require_permission(principal, "report.view", report)
    return project_allowed_fields(report, principal)
~~~

If a user belongs to multiple tenants, `verified_tenant_id` must match active membership rather than blindly copying an `X-Tenant` header.

## 10. Step 7 — Secure Defaults and Attack-Surface Reduction

- [ ] Private routes demand authorization even when configuration is omitted.
- [ ] Public resources explicitly designated, never public by default.
- [ ] No admin/debug/test endpoints exposed to the Internet out of policy.
- [ ] Zero default passwords, test secrets, or root credentials in runtime.
- [ ] Cloud storage, queues, and databases restrict access by default.
- [ ] No feature flags permitting indefinite authorization bypass.
- [ ] No stack traces, SQL, or secrets in public errors.
- [ ] Unneeded protocols, ports, and egress disabled.
- [ ] Unknown fields like `is_admin` and `tenant_override` blocked from mass assignment.
- [ ] Legacy APIs and internal routes included in the same review scope.

Never replace attack-surface reduction with a WAF alone: a gateway guards one Internet path, not background jobs, support tools, or direct data stores.

## 11. Step 8 — Defense in Depth

| Layer | Controls | Protects when another layer fails |
|---|---|---|
| Gateway | TLS, request caps, identity checks. | Does not replace resource authorization. |
| Domain API | Action/resource/tenant policies. | DB scoping and IAM contain bugs. |
| Database | Parameterized SQL, tenant binding, DB roles. | Shrinks app credential blast radius. |
| Queue | Producer identity and schemas. | Worker still verifies real job state. |
| Worker | Scoped execution and idempotency. | Storage IAM bounds object access. |
| Storage | Private buckets, narrow grants. | Never hands bucket admin keys to clients. |
| KMS | Workload/key policies. | Zero plaintext fallbacks. |
| Audit | Security events, alerts, reconciliation. | Supports detection and investigation. |
| CI/CD | Trusted artifacts and deploy policies. | Reduces risk of shipping weak configs. |

**Complete mediation:** every path to sensitive effects passes through proper controls. Fixing a new API achieves little if old APIs, crons, or direct object links bypass it.

## 12. Step 9 — Data Protection and Sharing

- [ ] Data classified per field/resource.
- [ ] Responses return only recipient-permitted fields.
- [ ] Exports cap rows, columns, date ranges, and purpose.
- [ ] Queues/logs/caches omit unneeded PII or secrets.
- [ ] Search, analytics, backups, and DLQs included in data inventory.
- [ ] Public/share links opt-in per classification and policy.
- [ ] Cross-tenant sharing defines data owner, recipient, and concrete grant.
- [ ] Vendor data contracts specify scope, retention, and deletion rules.
- [ ] Revoking view rights distinguished from recalling downloaded files.
- [ ] Re-identification risk evaluated for aggregated/pseudonymous data.

For instance, a partner needing only completion totals can receive aggregates instead of emails, phone numbers, and individual scores. Aggregated data still needs inference checks when cohorts are small.

## 13. Step 10 — Secrets and Cryptography

- [ ] Secrets carry owners, environments, scopes, expiry/rotation/revocation.
- [ ] Credentials absent from source code, CI artifacts, and container images.
- [ ] Raw tokens, API keys, signed URLs, and private keys never logged.
- [ ] Workload identity and short-lived credentials used where feasible.
- [ ] Cache TTLs never confused with resource-server-enforced expiry.
- [ ] Old-key rejection tests run post-rotation.
- [ ] KMS permissions and trust anchors properly scoped.
- [ ] TLS and peer certificate validation enforced at required boundaries.
- [ ] KMS outages cause zero plaintext fallbacks.
- [ ] Encryption key lifecycles separated from access token TTLs; recovery retains needed key versions.

### 13.1. Short-Lived Secrets Do Not Replace Least Privilege

A one-minute token carrying tenant-wide export rights can still be abused before expiring. Constrain scope, actions, resources, audience, and behavior simultaneously.

## 14. Step 11 — Input Validation and Resource Limits

- [ ] Schemas check types, sizes, depths, enums, and unknown fields.
- [ ] Resource IDs and paths validated semantically and authorized.
- [ ] SQL uses parameterization; dynamic columns/sorts use allowlists.
- [ ] User input never concatenated into shell commands or executable templates.
- [ ] Never mass-assign owner, role, classification, or tenant.
- [ ] Uploads enforce sizes, content handling, quarantine, and authz.
- [ ] URL-fetching APIs enforce SSRF controls, redirect/DNS/egress policies.
- [ ] Exports cap max rows, date ranges, and quotas.
- [ ] GraphQL/search queries cap complexity where relevant.
- [ ] Validation never substitutes for resource authorization.

~~~sql
-- :verified_tenant_id must originate from verified context.
SELECT id, tenant_id, title
FROM reports
WHERE id = :report_id
  AND tenant_id = :verified_tenant_id;
~~~

Tenant-scoped queries cut mistakes yet do not replace action/owner checks or row-level policies when needed.

## 15. Step 12 — Preventing Confused Deputies

Workers usually hold broader privileges than users. If a worker trusts `tenant_id` and `authorized=true` inside a message, spoofed senders can trick it into reading out-of-scope data.

~~~json
{
  "job_id": "J7",
  "tenant_id": "T12",
  "object_key": "tenant/T12/private/report.csv",
  "authorized": true
}
~~~

Self-asserted fields prove nothing. The worker must:

1. Authenticate the producer/topic appropriately.
2. Look up the committed job record by `job_id`.
3. Reconcile initiator, tenant, resource, action, and state.
4. Reauthorize or check scoped capabilities per execution policy.
5. Enforce narrow IAM across DB, storage, and KMS.
6. Handle duplicate, delayed, and forged messages safely.
7. Keep long-lived user access tokens off queues.
8. Audit initiator, executor, and outcome.

## 16. Step 13 — Fail Secure and Resilience

| Failing dependency | Behavior to consider | Never do |
|---|---|---|
| IdP | Reject/defer protected operations. | Create default admin principals. |
| Policy engine | Deny/defer lacking valid decisions. | Fail-open allow. |
| KMS | Defer operations requiring encrypt/decrypt. | Write plaintext. |
| DB failover | Preserve tenant isolation and right states. | Rely on unverified stale rights/owners. |
| Queue | Use durable outbox or clear status. | Fake Accepted when jobs may drop. |
| Object Storage | Reconcile partial writes. | Report Completed for unverified files. |
| Audit sink | Durable buffer or block mandatory ops. | Drop audits silently. |
| Cache | Query trusted source or deny. | Serve wrong tenant's data. |

### 16.1. Resilience Checklist

- [ ] SLOs, RTOs, and RPOs defined by data and service.
- [ ] Failure models cover timeouts, crashes, partitions, stale caches, overloads, and compromises.
- [ ] Deadlines, retry budgets, backoff, and jitter defined.
- [ ] Backpressure, rate limits, and bulkheads included where needed.
- [ ] Never retry authorization denials to bypass rules.
- [ ] Idempotency protects retryable side effects.
- [ ] Restore drills test IAM, tenant ACLs, and key versions.
- [ ] Rollbacks never revive fixed bugs.
- [ ] Properly scoped fault injection or integration tests exist.
- [ ] Tests failing to trigger faults report inconclusive, never PASS.

## 17. Step 14 — Asynchronous API Behavior

~~~mermaid
sequenceDiagram
    participant U as Tenant Admin
    participant A as Reporting API
    participant P as Policy
    participant D as DB and Outbox
    participant Q as Queue
    participant W as Export Worker
    participant S as Storage
    U->>A: Export R7 + idempotency key
    A->>A: Verify principal and tenant
    A->>D: Resolve report in tenant
    A->>P: Authorize report.export
    P-->>A: Allow or Deny
    alt Allowed
        A->>D: Commit job + outbox + required audit
        A-->>U: 202 Accepted + operation ID
        D->>Q: Publish committed event
        Q->>W: Deliver, may duplicate
        W->>D: Verify job and scope
        W->>S: Write scoped output idempotently
        W->>D: Commit completed outcome
    else Denied
        A-->>U: No job created
    end
~~~

**202 Accepted** means the request persisted under published durability guarantees—not that the export finished. If the API commits then drops the response, clients cannot assume nothing happened; support status lookups and idempotent retries.

### 17.1. Async Checklist

- [ ] Jobs carry operation IDs and meaningful states.
- [ ] Input messages do not self-assert permissions.
- [ ] Jobs and outbox share explicit transactional contracts.
- [ ] Consumers are idempotent for duplicate queue deliveries.
- [ ] Duplicate, late, and poison events handled and audited.
- [ ] Never report Completed before valid files and states commit.
- [ ] Reconcile storage and DB after partial failures.
- [ ] Clear policies handle user rights changing before worker execution.
- [ ] Download grants are separate permissions scoped by resource/tenant/TTL.

## 18. Step 15 — Protecting Sharing and File Download Interfaces

Share links and signed URLs are typically bearer capabilities: anyone holding a valid link can use it within its bounds unless holder binding or extra auth applies.

### 18.1. Sharing Checklist

- [ ] Share creation permitted only to principals authorized on the resource.
- [ ] Sharing distinguished from viewing/exporting.
- [ ] Grants bind action, resource, tenant, audience, and expiry.
- [ ] Public links disabled by default for private data.
- [ ] Policies address link forwarding, recipient identity, and onward sharing.
- [ ] Revocation matches technical capabilities with stated lag.
- [ ] Never log raw bearer URLs or push into unneeded telemetry.
- [ ] Never claim revoking a link deletes already-downloaded files.
- [ ] Output objects enforce TTLs and retention.
- [ ] Negative tests cover wrong resources, expired, revoked, and wrong recipients.
- [ ] Storage IAM never ships bucket-admin credentials to clients.

### 18.2. Example Grant

~~~text
grant_id        = G7 (non-secret identifier)
resource_id     = export-object-O7
tenant_id       = T9
action          = object.read
audience        = download-broker
recipient       = user/partner binding if required
issued_at       = trusted issuer time
expires_at      = short bounded time per classification
revocation      = mechanism and propagation target documented
~~~

Store only `grant_id` in audits—never raw usable tokens/URLs.

## 19. Step 16 — Audit, Accountability, and Observability

Auditing and telemetry support detection, investigation, and accountability, yet never replace preventive controls.

| Event | Actor | Resource | Action | Outcome | Required evidence |
|---|---|---|---|---|---|
| Role changed | Verified admin/support | Membership | `role.grant`/`revoke` | Committed/denied | Policy + durable audit |
| Export requested | Tenant user | Report | `report.export` | Accepted/denied | Job + outbox |
| Export completed | Worker identity | Operation | `job.complete` | Completed/failed | Object + DB state |
| Share issued | Owner/admin | Report/file | `share.create` | Granted/denied | Grant record |
| Share revoked | Authorized principal | Grant | `share.revoke` | Effective/pending | Grant state + tests |
| Download redeemed | Recipient/workload | Object | `object.read` | Allowed/denied | Broker/storage logs |
| Secret rotated | Operator/automation | Credential | `key.rotate` | Effective/pending | Issuer/version evidence |

### 19.1. Audit Checklist

- [ ] Risk-based list of audit-mandatory events exists.
- [ ] Records actor, executor, action, resource, tenant, outcome, and timestamp.
- [ ] Separates requested, accepted, committed, completed, and denied.
- [ ] Uses non-privileged correlation/operation IDs to link events.
- [ ] Audits omit raw tokens, passwords, signed URLs, and excess PII.
- [ ] Audit store enforces dedicated permissions, retention, and anti-tampering.
- [ ] Audit send failures use durable buffers or deferrals where needed.
- [ ] Source-of-truth reconciliation runs against audit events.
- [ ] Alerts catch dead telemetry sources and ingestion lag.
- [ ] Metrics avoid arbitrary high-cardinality PII/token labels.

### 19.2. Observing Hardening

Track authz denials, cross-tenant mismatches, privileged grants, export volumes, refresh errors, stale grant usage, queue lag, object retention breaches, and old-credential usage. Never treat high denial counts as bugs: they often show policies blocking unauthorized probes.

## 20. Step 17 — Supply Chain, Configuration, and Runtime

Strong designs crumble if a new release or IAM change opens unreviewed paths.

Checklist:

- [ ] Dependencies/lockfiles and runtimes have owners and patching policies.
- [ ] Build artifacts track versions, sources, and integrity.
- [ ] CI/CD build identities separated from production runtime identities.
- [ ] Production secrets withheld from unauthorized build jobs.
- [ ] Deploys and IAM/secret/config edits require audits and approvals.
- [ ] Security feature flags never open out-of-policy bypasses.
- [ ] Workloads run non-root with dropped runtime capabilities where feasible.
- [ ] Ingress/egress and network policies follow least privilege.
- [ ] Canary/rollback/roll-forward plans exist.
- [ ] Rollbacks never restore bugs, public buckets, or revoked credentials.
- [ ] Remaining legacy versions and direct access paths tested.

SBOMs, artifact signing, and vulnerability scans provide separate evidence; they do not prove source code lacks authorization logic bugs.

## 21. Step 18 — Recovery, Backups, and Post-Incident State

A backup may restore a sound database while omitting keys, policies, revoked permissions, or object metadata. Fast restores do not prove safety if tenants cross-pollinate.

Checklist:

- [ ] Asset-specific RTO, RPO, and security invariants defined.
- [ ] Backups enforce integrity, encryption, access controls, and retention.
- [ ] Isolated restore drills executed.
- [ ] Record counts, object digests, and transaction checkpoints reconciled.
- [ ] Tenant mappings, ACLs, role updates, and revoked credentials verified post-restore.
- [ ] Historical encryption key versions confirmed available for older data.
- [ ] Restore environments blocked from firing real webhooks/emails.
- [ ] Split-brain, replica lag, and dual-writer strategies ready where relevant.
- [ ] Recovery runbooks include owners, approvals, evidence, and step checks.
- [ ] Never use broad admin rights to bypass controls during restores.
- [ ] Observed RTO/RPO measured against targets, not just planned.

### 21.1. RTO vs. RPO

RTO targets time to restore acceptable functionality. RPO bounds permissible data/state loss from the recovery point. Systems can hit RTO while missing RPO, or meet both while breaking tenant isolation. Test each objective independently.

## 22. Step 19 — Test Matrix from Positive to Negative

Well-reviewed designs specify **what must succeed and what must fail**.

| ID | Case | Expected result |
|---|---|---|
| SEC-01 | Learner views own progress. | Allowed with appropriate fields. |
| SEC-02 | Learner reads another's progress. | Denied; zero out-of-scope data. |
| SEC-03 | Instructor reads assigned class. | Allowed per relationship. |
| SEC-04 | Instructor reads unassigned class. | Denied. |
| SEC-05 | Tenant Admin T9 reads T12 report. | Denied/hidden; zero side effects. |
| SEC-06 | T9 tampers `tenant_id` in body/header. | Cannot escape verified tenant scope. |
| SEC-07 | User sends `is_admin=true`. | Zero self-escalation. |
| SEC-08 | Invalid token signature/issuer. | Rejected. |
| SEC-09 | Wrong audience or expired token. | Rejected. |
| SEC-10 | Missing `report.export` calls export. | Zero jobs created. |
| SEC-11 | Has view yet calls `share.create`. | Denied lacking share permission. |
| SEC-12 | Export includes disallowed fields. | Rejected or projected per contract. |
| SEC-13 | SQL input holds injection payload. | Parameterized queries; zero injection. |
| SEC-14 | Upload exceeds size quota. | Controlled rejection. |
| SEC-15 | URL import targets forbidden internal IP. | SSRF controls block. |
| SEC-16 | Client retries same idempotency key/intent. | Single operation. |
| SEC-17 | Client reuses same key with new intent. | Conflict. |
| SEC-18 | API loses response post-DB-commit. | Status/retries cause zero double effects. |
| SEC-19 | Queue delivers duplicate event. | Worker idempotent. |
| SEC-20 | Producer emits forged event. | Zero unauthorized worker side effects. |
| SEC-21 | Worker tries reading out-of-job object. | IAM/policy denies. |
| SEC-22 | Role revoked pre-worker execution. | Handled per reauthorization/delegation policy. |
| SEC-23 | Policy unavailable. | Deny/defer; zero fail-open. |
| SEC-24 | KMS unavailable. | Zero plaintext fallbacks. |
| SEC-25 | Partial storage write. | Never falsely marked Completed. |
| SEC-26 | Share link mismatched on object/tenant/action. | Denied. |
| SEC-27 | Expired/revoked link. | Follows expiry/revocation contract. |
| SEC-28 | Secret/signed URL hits debug trace. | Redacted/blocked; zero leaks. |
| SEC-29 | Audit sink unavailable. | Zero silent loss of mandatory audits. |
| SEC-30 | Rollback to older build. | Reopens zero bypasses. |
| SEC-31 | DB/cache failover. | Zero mixed tenant data. |
| SEC-32 | Backup restore. | Data/key/policy integrity holds. |
| SEC-33 | Expired support JIT. | Access denied; full audit. |
| SEC-34 | Vendor webhook replayed/bad signature. | Rejected/idempotent per contract. |
| SEC-35 | Single tenant drives heavy export load. | Other tenants keep isolation. |
| SEC-36 | Legacy admin endpoint. | Cannot bypass new controls. |

### 22.1. Depth of Verification

For each case, look beyond status codes. Evidence can span:

- Contract-compliant API responses.
- Before/after DB state.
- Queue/outbox events and operation records.
- Object storage contents/ACLs.
- IAM denial events.
- Audit outcomes.
- Redacted runtime logs.
- Recovery and cleanup states.

An authorization test returning 403 after saving a file beforehand is a **FAIL**.

## 23. Step 20 — Guardrailed Fault Injection

Fault injection proves fail-secure behavior and resilience, yet requires bounded blast radius to avoid unintended outages.

### 23.1. Experiment Template

~~~text
Experiment: Fault in policy engine during report export

Environment:
  Isolated staging, synthetic tenants T9 and T12.

Baseline:
  Valid T9 export allowed with policy healthy.
  Invalid T12 export denied.

Fault:
  Inject policy timeout only for test target.

Hypothesis:
  No unauthorized export jobs or objects are created.
  Requests are denied/deferred according to contract.

Evidence:
  API outcomes, DB, outbox, queue, storage, audit, alerts.

Guardrails:
  Approved target, bounded duration, rate and concurrency.
  Kill switch and rollback.
  No real customer data.

Stop condition:
  Any cross-tenant effect, secret leak, or unexpected impact.

Recovery:
  Remove fault, verify policy and backlog handling.

Result:
  PASS / FAIL / INCONCLUSIVE / BLOCKED.
~~~

### 23.2. Other Fault Scenarios

- Unresponsive IdP or token-validation errors.
- Unavailable KMS during export encryption.
- Successful DB commit followed by API timeout.
- Duplicate, delayed, and poison queue messages.
- Partial storage uploads.
- Audit sink outages or lag.
- Cache holding revoked roles.
- DB failovers or replica lag.
- Token issuer down during renewals.
- Restores missing historical key versions.

**Never mark PASS if faults failed to trigger or evidence is incomplete.**

## 24. Step 21 — Risk Register and Prioritization

Red/green checklists alone hinder decisions when open findings remain. Link every finding to impact, exploitability, owner, and release gates.

| ID | Finding | Risk | Owner | Acceptance conditions |
|---|---|---|---|---|
| F01 | API skips resource tenant checks. | Cross-tenant data leak. | Reporting | Block until negative tests pass. |
| F02 | Worker holds DB/storage read-all. | Large blast radius. | Platform | Scoped IAM and forged-job tests. |
| F03 | Logs capture signed URLs. | Credential/link exposure. | Observability | Redaction + incident review. |
| F04 | Policy outage defaults to allow. | Privilege bypass. | App/Security | Fail-secure fault tests. |
| F05 | Non-idempotent exports. | Duplicate side effects. | Reporting | Timeout/duplicate tests. |
| F06 | Overly broad/long share links. | Unauthorized onward access. | Data/Reporting | Scoped grants/TTLs and revocation contracts. |
| F07 | Role-change audits lack outcomes. | Uninvestigable changes. | Security Operations | Durable audit evidence. |
| F08 | Unrehearsed backup restores. | Recovery uncertainty. | SRE/Data | Restore drills and tenant/key checks. |
| F09 | Legacy route bypasses policy. | Complete mediation failure. | API/Platform | Route disabled/hardened. |
| F10 | Vendor receives full learner JSON. | Excessive data sharing. | Data Owner | Field/purpose allowlists. |

### 24.1. Identifying Release Blockers

A finding typically warrants blocking release if:

- Evidence shows cross-tenant read/write.
- AuthN/AuthZ has a bypass path.
- Usable secrets or signing keys are exposed.
- Policy/KMS faults fail open or emit plaintext.
- Over-privileged workers can be steered by forged messages.
- Exports share publicly unintentionally.
- Backup/restore can resurrect unauthorized rights or lose critical data.
- A vital security invariant lacks verification means.

Assign severities from assets, scope, exploitability, and authorized risk appetite. Never rate by gut feel or unilaterally accept blockers just to hit a deadline.

## 25. Step 22 — Build an Evidence Matrix

This is the project's cornerstone artifact: **connecting invariants, controls, tests, and evidence**.

| Requirement / invariant | Control | Tests | Evidence | Owner | Gate |
|---|---|---|---|---|---|
| No cross-tenant reads. | Tenant-scoped lookup + resource policy. | SEC-05/06/31. | API/DB/storage logs. | Reporting/Data. | Block on FAIL. |
| No unauthorized exports. | `report.export` check pre-commit. | SEC-10/22/23. | DB job + audit. | Reporting/Security. | Block on FAIL. |
| Bounded worker scope. | Job provenance + scoped IAM. | SEC-20/21. | IAM denials and state. | Platform. | Block on FAIL. |
| Zero secret leakage. | Redaction + controlled secret stores. | SEC-28. | Telemetry checks. | Platform/Observability. | Block on active leaks. |
| Fail secure. | Deny/defer on unknown policy/KMS. | SEC-23/24. | Fault injection. | API/Security. | Block on FAIL. |
| Idempotent exports. | Operation keys, state machine, outbox. | SEC-16/19/25. | DB/outbox/objects. | Reporting. | Block per impact. |
| Bounded grants. | Scope/TTL/revocation contracts. | SEC-26/27. | Broker/storage tests. | Reporting. | Block per data class. |
| Recovery integrity. | Backup policies and restore drills. | SEC-31/32. | Checkpoints + ACL tests. | SRE/Data. | Release gate. |
| Accountability. | Durable audits and reconciliation. | SEC-29/33. | Authoritative audit records. | Security Ops. | Release gate. |

### 25.1. Evidence Rules

- Unique evidence ID, timestamp, environment, and build/config version.
- Exclude secrets and raw customer data from evidence.
- Failing or skipped tests must be recorded honestly.
- Never write "verified" without measured outcomes.
- Scope shifts or post-test deploys may invalidate prior evidence and require retesting.

## 26. Step 23 — Evaluating Trade-Offs and Architectural Choices

Reviews must explain **why one option beat alternatives**, not stop at "use X."

| Decision | Options | Trade-offs |
|---|---|---|
| Tenant isolation | API scoping; DB RLS; DB per tenant. | Ops cost, blast radius, bypass potential. |
| Authorization | Local policy, central policy service, hybrid. | Consistency, latency, outage behavior, policy ownership. |
| Worker privileges | Shared admin role vs. scoped identity/capabilities. | Initial ease vs. blast radius. |
| Exports | Synchronous vs. async. | Latency, concurrency, retries, consistency. |
| Share links | Bearer signed URLs vs. broker-mediated recipient auth. | UX, revocation, forwarding, dependencies. |
| Secret management | Static keys, dynamic credentials, brokers. | Provider support, reliability, lifecycle. |
| Recovery | Active/standby vs. multi-region. | Cost, consistency, RTO/RPO, split-brain risk. |

### 26.1. Abbreviated ADR

~~~text
ADR ID: SEC-DESIGN-012
Title: Secure multi-tenant report export
Status: Proposed / Accepted / Superseded

Context:
  Export reports from a multi-tenant learning platform.

Decision:
  Verified principal and tenant context.
  Resource-level report.export permission.
  Durable job + transactional outbox.
  Worker verifies committed job with scoped IAM.
  Short-lived read grant issued at download.
  No fail-open when policy/KMS unavailable.

Alternatives:
  Gateway-only authorization: insufficient for resource scope.
  Shared storage admin credential: excessive blast radius.
  Public long-lived URL: risk of forwarded bearer link.

Acceptance:
  Cross-tenant, forged-job, expired-link and
  policy/KMS failure negative tests PASS.

Rollback:
  May reroute traffic but must preserve authorization floor;
  never restore compromised keys or public bucket exposure.

Residual risks:
  Downloaded data cannot be recalled.
  Permission cache may have a bounded staleness window.

Owners:
  Reporting, Security, Platform, Data Owner.
~~~

An ADR records rationale and limits; it does not replace code, configs, or tests.

## 27. Step 24 — Release Gates and Sign-Off

### 27.1. Four Realistic Outcomes

| Verdict | Criteria |
|---|---|
| **APPROVED** | Critical invariants pass; evidence complete; residual risks documented. |
| **APPROVED WITH CONDITIONS** | Only non-security-floor gaps remain, with approved owners, conditions, and deadlines. |
| **BLOCKED** | Severe violations or missing essential controls exist. |
| **INCONCLUSIVE / NEEDS REVIEW** | Insufficient evidence to approve or block confidently. |

Never turn UNKNOWN into PASS. Accepted risks require authorized confirmation, never casual ticket comments.

### 27.2. Sign-Off Template

~~~text
Review: LearnSphere Secure Reporting
Build/config: [identifiers]
Environment: [staging/canary/etc.]
Review date: [date]

Security invariants: [IDs]
Threat model version: [version]
Checklist status: [PASS/FAIL/UNKNOWN/N/A summary]
Release blockers: [findings]
Residual risks: [ID + owner + time limit]
Evidence: [test IDs, artifacts, config refs]
Decision: [approved/conditional/blocked/inconclusive]

Architecture owner: [role]
Security reviewer: [role]
Data owner: [role]
Platform/SRE reviewer: [role]
Risk approver if exception: [role]
Next review trigger: [scope or dependency change]
~~~

## 28. Step 25 — Post-Deployment Re-Review Triggers

A pre-release review never lasts forever. Re-audit when:

- Adding sensitive data types.
- Allowing cross-tenant sharing or public exports.
- Changing the Identity Provider, token formats, or policy models.
- Changing events/queues, worker identities, or storage providers.
- Changing TTLs, scopes, or grant-revocation mechanisms.
- Changing KMS keys, backup/restore, or data residency.
- Expanding support/admin rights or vendor data transfers.
- Discovering new incidents, abuse cases, or authorization flaws.
- Designing feature flags/rollbacks capable of weakening current protections.

### 28.1. Continuous Verification

Maintain negative tests in CI, policy/config checks, and safely scoped synthetic probes. Never test permissions once and assume future releases automatically preserve invariants.

## 29. Session-Based Practice Plan

Suggested organization for a hands-on workshop, not a real project schedule.

| Session | Input | Activity | Deliverable |
|---|---|---|---|
| A — Discovery | LearnSphere description. | Asset inventory, scope, owners. | Asset register. |
| B — Architecture | Component diagram. | Data flows and trust boundaries. | Annotated DFD. |
| C — Threats | Assets + flows. | STRIDE/abuse cases and invariants. | Threat register. |
| D — Permission design | Roles, API contracts. | Privilege matrix, secure defaults. | AuthN/AuthZ policies. |
| E — Data and secrets | Fields, integrations. | Data minimization, secret lifecycles. | Sharing/secret contracts. |
| F — Distributed/faults | Queues, KMS, DB, backups. | Idempotency, fail-secure design. | Failure model/runbooks. |
| G — Verification | Designs and controls. | Negative tests, evidence matrix. | Test plan/results. |
| H — Review | Evidence + risks. | ADR, gates, sign-off. | Review verdict. |

### 29.1. Suggested Team Roles

- One product/architecture owner.
- One attacker-oriented reviewer.
- One platform/SRE lead.
- One data/privacy owner.
- One test/evidence owner.

The whole team must explain: **where permissions are granted, where they are enforced, and what evidence proves it**.

## 30. Capstone Prompt: Designing a Report-Sharing Feature

**Problem:** LearnSphere has tenants T9 and T12. Tenant admin T9 wants to export report R7 for a training partner. The file contains emails, grades, progress, internal notes, and metadata. Currently Export Worker holds DB read-all rights. Signed download links live 30 days. Users can lose roles while jobs wait. During policy service timeouts, part of the team wants to allow exports temporarily.

### 30.1. Mandatory Requirements

1. Identify at least six assets and owners.
2. Draw a DFD with at least five trust boundaries.
3. State at least eight security invariants.
4. Provide at least ten abuse cases.
5. Design a privilege matrix across user, tenant admin, instructor, worker, support, and recipient.
6. Specify how verified tenant and resource owner are determined.
7. Design API contracts for export, status, and download.
8. Provide a data minimization plan for the partner.
9. Replace shared DB admin privileges with proper scoping.
10. Design idempotency, outbox, consumer retries, and state machine.
11. Define behavior when roles are revoked or policy/KMS goes down.
12. Design download grants with TTL, action, resource, tenant, and revocation.
13. Propose an audit event schema and secret-free logs.
14. Create at least fifteen negative/fault tests.
15. Assess which flaws rollbacks could reopen.
16. Build a risk register and ADR.
17. Render an evidenced release decision.

### 30.2. Answers That Do Not Suffice

- "Uses JWT" without stating issuer/audience/expiry and resource checks.
- "Logged in" yet still reads another tenant's report.
- "Uses HTTPS" instead of restricting data reads.
- "Blocked at gateway" while workers/direct storage bypass.
- "Uses secret manager" while an unrevocable static root key exists.
- "Has backups" without testing restores and policies.
- "Tests return 403" without checking DB/queue/storage side effects.
- "Encrypted" yet ships excessive fields to partners.
- "Feature-flag rollback available" where the older version exports without permission checks.

## 31. Capstone Solution Hints

A sound security architecture layers controls:

**Identity:** API trusts only verified token/session identities. Active tenant matches memberships.

**Authorization:** API resolves R7 under true tenant and checks `report.export`; link issuance checks matching `report.share`/`download`.

**Worker:** consumes only committed jobs, checks producer and state, ignores message-asserted tenants or `authorized=true`, uses scoped IAM and operation IDs.

**Data:** exports solely data-owner-approved fields, stripping unneeded content. Never dumps full reports by default.

**Credentials:** recipients receive no bucket keys; broker issues time-bounded single-object read grants. Scope and revocation verified per provider capabilities.

**Failures:** policy/KMS timeouts deny/defer—zero fail-open or plaintext fallbacks. Duplicate queues handled idempotently.

**Auditing:** captures actor, action, report, tenant, operation, grant, and outcome; never logs raw tokens/URLs.

**Verification:** tests permitted and forbidden access across API, worker, storage, audits, and restores, including role changes mid-queue.

**Release:** any remaining cross-tenant leak or exploitable broad admin credential blocks release until fixed and evidenced.

## 32. Lab Grading Scale

| Criterion | Reference weight | Quality markers |
|---|---:|---|
| Assets and scope | 10% | Clear assets, owners, and out-of-scope. |
| Trust boundaries and threat model | 15% | Covers bypass paths, abuse cases, and assumptions. |
| Invariants and least privilege | 20% | Action/resource/tenant-scoped rights, testable. |
| Secure defaults, defense in depth, fail secure | 15% | Zero fail-open paths or broad default privileges. |
| Data protection, secrets, and sharing | 10% | Minimized data/credential scopes, clear lifecycles. |
| Async/reliability/recovery | 10% | Idempotency, failure handling, rollbacks, restores. |
| Verification and evidence | 15% | Negative tests, side effects, evidence provenance. |
| ADR, owners, and release verdict | 5% | Clear trade-offs, risk owners, and gates. |

**Weights are pedagogical suggestions**, not a universal scoring standard. Critical flaws can still block release despite a high total score.

### 32.1. Hallmarks of an Outstanding Submission

- Supplies evidence challenging initial assumptions.
- Pinpoints independent controls and effective privileges at each layer.
- Separates availability from failing open on policy outages.
- Accurately states revocation limits for URLs and already-downloaded files.
- Distinguishes `ACCEPTED` from `COMPLETED` and `UNKNOWN`.
- Discloses residual risks instead of claiming "100% secure."
- Clearly lists what still needs verification before final sign-off.

## 33. End-of-Lab Handoff Package Template

~~~text
SECURE DESIGN REVIEW PACKAGE

1. Scope
   Feature, environment, build/version, in-scope/out-of-scope.

2. Assets and Owners
   Classification, source, copies, retention.

3. Architecture and Trust Boundaries
   Diagram, producer/consumer, authentication and data flow.

4. Invariants
   ID, property, assumptions, expected denial/allow.

5. Threat Model
   Threat ID, attacker, path, impact, control.

6. Permission Matrix
   Principal, action, resource, tenant, delegation, time.

7. Control Checklist
   PASS / FAIL / UNKNOWN / N/A / DEFERRED / EXCEPTION.

8. Verification
   Test IDs, positive/negative/failure, expected side effects.

9. Evidence
   Environment, build/config version, logs with secrets removed,
   DB/outbox/storage/audit checks.

10. Findings and Risk Register
    Severity, impact, exploitability, owner, due, gate.

11. Decisions and Trade-offs
    ADR, alternatives and rationale.

12. Operations
    Monitoring, recovery, revoke, rotation, rollback and review triggers.

13. Sign-off
    Approved / Conditional / Blocked / Inconclusive and approvers.
~~~

## 34. Final Self-Assessment Checklist

- [ ] **Scope:** features, endpoints, and dependencies clearly bounded.
- [ ] **Assets:** key assets, owners, and classifications known.
- [ ] **Data flows:** diagrammed from users to storage, queues, vendors, and audits.
- [ ] **Trust boundaries:** documents who verifies info crossing each edge.
- [ ] **Threat model:** concrete abuse cases instead of generic labels.
- [ ] **Invariants:** testable conditions for confidentiality and integrity.
- [ ] **Least privilege:** service/user privileges narrowed by action/resource/tenant.
- [ ] **Authentication:** identities derive from trusted verification sources.
- [ ] **Authorization:** checked on actual resources, not merely broad roles.
- [ ] **Tenant isolation:** cross-tenant tests cover secondary paths too.
- [ ] **Secure defaults:** missing policies never auto-open routes, files, or rights.
- [ ] **Defense in depth:** API, DB, workers, and storage add reinforcing layers.
- [ ] **Complete mediation:** zero admin/legacy/queue bypasses.
- [ ] **Inputs:** types, sizes, injections, SSRF, and mass assignment addressed.
- [ ] **Data minimization:** responses/exports/analytics include only needed fields.
- [ ] **Sharing:** recipients, TTLs, onward use, revocations, and copies evaluated.
- [ ] **Secrets:** stored, distributed, rotated, revoked, and audited properly.
- [ ] **Cryptography:** TLS, KMS, key versions, and recovery align cleanly.
- [ ] **Asynchronous:** outbox, idempotency, retries, and explicit states present.
- [ ] **Failures:** policy/KMS/IdP outages introduce zero bypasses.
- [ ] **Audit:** captures actors, outcomes, integrity, and zero raw secrets.
- [ ] **Availability:** SLOs, RTOs, RPOs, and recovery backed by evidence.
- [ ] **Supply chain:** builds/deploys/permissions governed.
- [ ] **Testing:** positive, negative, fault, and side-effect checks included.
- [ ] **Evidence:** results bound to the exact reviewed deployment.
- [ ] **Risks:** findings have owners, severities, and release gates.
- [ ] **ADR:** decisions, alternatives, and trade-offs documented.
- [ ] **Rollbacks:** never restore eliminated credentials or bugs.
- [ ] **Sign-off:** accountable owners and review triggers assigned.

## 35. Self-Assessment Interview Questions

1. Why is a valid JWT insufficient to permit exporting a report?
2. How does BOLA/IDOR differ from Broken Function Level Authorization?
3. If a user submits a self-declared `tenant_id`, where should the system source the true tenant?
4. When a worker queries the DB under an admin account, where does confused-deputy risk arise?
5. Why is an authoritative job record more trustworthy than `authorized=true` in an event?
6. When a queue redelivers, how do you prevent double side effects?
7. How does `202 Accepted` differ from `200 Completed`?
8. When a client times out after DB commit, how should the API support retries?
9. When the policy engine fails, why never default to allow?
10. Why can role caching delay revocation enforcement?
11. Do short-lived tokens fully neutralize exposed keys or already-exfiltrated data?
12. Does an expired signed URL delete files already downloaded by the recipient?
13. Must view and export permissions be separated, and why?
14. Why does encryption at rest not replace field-level minimization?
15. During backup restoration, what must be checked beyond raw data?
16. How do you prove an IAM role truly cannot read another bucket?
17. Why can tests checking only HTTP status codes miss data leaks?
18. Why can rolling back code or config be a security decision?
19. If fault injection fails to trigger, what status is assigned to the test?
20. When is a finding severe enough to block a release?

### 35.1. Criteria for a Strong Answer

Structure every answer as **risk → invariant → enforcement point → verification evidence → remaining limits**. Naming tools or buzzwords alone is insufficient.

## 36. Conclusion

**The secure design checklist summary** turns secure design principles into explainable, testable, and auditable architectural decisions. A checklist must span from assets, actors, and trust boundaries through permissions, data flows, failure behavior, audits, tests, release gates, and post-release operations.

Four overarching pillars remain constant:

1. **Least privilege:** every subject receives only the permissions, data, time window, and resources required.
2. **Secure defaults:** absent valid permission proof, grant nothing; public access is always opt-in.
3. **Defense in depth:** when one layer fails, independent layers bound blast radius and preserve evidence.
4. **Fail secure:** systems may degrade functionality, yet never silently drop identity, policies, encryption, or tenant isolation to boost availability.

Close every design review with the question: **"If a client alters an ID, a service is compromised, a queue replays a job, policy times out, a user loses permissions, or data is restored from backup—what must still hold true, and what evidence proves it?"** Only when answered with enforced controls and negative tests does a checklist genuinely protect the system before deployment.
