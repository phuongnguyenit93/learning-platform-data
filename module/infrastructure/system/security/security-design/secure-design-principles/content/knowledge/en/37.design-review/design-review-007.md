# Reviewing Privileges and Data Sharing

> **Chapter:** Design review  
> **Lesson:** Reviewing privileges and data sharing  
> **Context:** Security Design — Secure Design Principles. Apply least privilege, secure defaults, defense in depth, and failing securely; identify trust boundaries, minimize the attack surface, and evaluate architectural decisions before implementation.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **privilege and data-sharing design reviews** from isolated endpoint testing or IAM config scanning.
2. Build **actor — action — resource — data — trust boundary** diagrams for reading, modifying, exporting, and sharing data.
3. Detect overly broad privileges, insecure default privileges, implicit privileges via service accounts, and delegation mechanisms causing confused deputies.
4. Evaluate correctness of authentication, authorization, tenant isolation, data minimization, purpose limitation, and sharing permission lifecycles.
5. Design layered controls for internal sharing, cross-team sharing, public links, third parties, exports, batch jobs, and emergency support access.
6. Verify permission revocation, role changes, issued links, caches, queues, and data copies.
7. Identify residual risks, test evidence, owners, approval criteria, and blockers in a design review.
8. Practice writing review minutes, evaluating trade-offs, and converting security requirements into verifiable acceptance criteria.

## 1. What Are Privilege and Data-Sharing Reviews?

**Reviewing privileges** means examining **which permissions are granted to which principals**, by what authority, under which conditions, and with what blast radius. Principals may be users, support staff, applications, service accounts, background workers, plugins, partners, or automated systems.

**Reviewing data sharing** means evaluating **how data is transmitted, copied, exported, or made accessible** across trust domains: who receives the data, for what purpose, under which controls, for how long, and to what extent it can be revoked or deleted.

Both activities are tightly coupled: an overly broad read permission can expose all data upon account compromise; a data-sharing flow can inadvertently grant recipients **usage capabilities beyond the original purpose**, even when APIs authenticate properly.

For example, a learning platform lets tenant admins share progress reports. A design can verify login yet still fail:

- Tenant T9 users can swap `report_id` to access T12's report.
- A report-generating service account receives DB read privileges across all tenants.
- Exported files reside in object storage with guessable URLs or unexpiring links.
- Recipients can download uncontrolled copies after viewing rights were revoked.
- Notification service keeps URLs containing bearer tokens and writes them to logs.
- A support account can view all customer data with no approval or monitoring.

**Opening conclusion:** a good review never asks merely "is login required?", but asks **"who can read, alter, share, or infer which data across every path in the system, including error and operational paths?"**

### 1.1. Review Before Deployment, Not Only After Incidents

Convenient architectures that make revoking access hard incur massive remediation costs if discovered only after launch. Design reviews should happen when:

- Selecting account, tenant, role, and ownership models.
- Designing data-access APIs.
- Selecting object storage, message brokers, analytics, logging, and vendors.
- Designing exports, share links, invitations, and support privileges.
- Defining caches, TTLs, backups, and replicated data.
- Adding cross-tenant features or changing sensitive data categories.

Repeat reviews whenever privilege scopes, sharing purposes, or trust boundaries change.

## 2. Key Terminology

| Term | Meaning |
|---|---|
| **Principal** | Verified entity evaluated for permissions: user, service, or workload. |
| **Privilege** | Capability to perform an action on a resource within a defined scope. |
| **Authorization** | Allow/deny decision based on principal, action, resource, and context. |
| **Least privilege** | Grant only permissions needed to complete the task, no broader than required. |
| **Default deny** | Without an explicit grant or verified conditions, grant no access. |
| **Data owner** | Role authorized to decide processing purposes and usage policies. |
| **Data recipient** | Person, organization, or service receiving access or a copy of data. |
| **Trust boundary** | Border between domains differing in trust sources, permissions, and controls. |
| **Delegation** | One principal authorizing another party to act on its behalf within a defined scope. |
| **Capability** | Proof/handle to perform a specific action on a designated resource. |
| **Ambient authority** | Pre-existing environmental privilege not bound to explicit intent. |
| **Confused deputy** | Privileged service steered by a lower-privilege party to act outside scope. |
| **Data minimization** | Using only the data volume and granularity required for the purpose. |
| **Purpose limitation** | Restricting processing/sharing to specific, authorized purposes. |
| **Retention** | Duration and policies governing storage, deletion, or transformation of data. |

### 2.1. Distinguish Identity, Role, Permission, and Policy

**Identity** answers "who is calling?". **Role** groups permissions by function; it does not prove a role holder has rights over every resource. **Permission** describes allowed actions, such as `report.read` or `report.export`. **Policy** combines permissions, objects, resource states, tenants, purposes, and context.

A token with `role=teacher` does not prove that teacher can view **every learner in every organization**. Domain services must still verify relationships among teacher, class, learner, and tenant.

## 3. Review Goals: Security Invariants

An effective review starts with **invariants**: conditions that must hold across all valid execution paths and foreseeable failure scenarios.

Examples for a multi-tenant learning platform:

1. T9 users cannot read T12 private data without an explicitly granted cross-tenant permission.
2. Only principals holding `report.export` on report R7 can initiate exporting R7.
3. Export workers read only resources belonging to approved job scopes.
4. No low-trust service holds storage admin keys allowing arbitrary reads.
5. When view access is revoked, **new access** is blocked within policy-defined latency.
6. Share links do not grant edit/delete privileges when intent is view-only.
7. Data recipients have no forwarding or export paths outside permitted purposes **if the system claims to enforce such restrictions**.
8. Every privileged grant operation is traceable via audits.
9. When the system cannot verify permissions, it never opens access to preserve availability.
10. Downstream data copies obey retention policies and deletion request workflows.

### 3.1. Turning Invariants into Verification Questions

| Invariant | Review question | Required evidence |
|---|---|---|
| Tenant isolation | Can tampering with request/resource ID read T12? | Negative API tests, DB query policies, storage IAM. |
| Least privilege | Can the worker read reports outside its job? | IAM tests, scoped resource lookups, threat model. |
| Secure sharing | Does the link enforce right action, audience, and TTL? | API contracts, validation, expiry tests. |
| Revocation | When roles change, how do caches/workers/links react? | State-machine tests, TTLs, policy decisions. |
| Auditability | Is grant issuer and real outcome logged, or just UI clicks? | Audit event schemas, durable outboxes/records. |
| Data minimization | Which columns does the recipient genuinely need? | Data flow inventory and field allowlists. |
| Fail secure | When policy/KMS fails, can anyone still read? | Chaos/negative tests and failure policies. |

An invariant like "never leak any data" is both unmeasurable and incompatible with sharing features. Specify **concrete data, recipients, conditions, and controlled exceptions**.

## 4. Diagram Actors, Resources, and Sharing Flows

~~~mermaid
flowchart LR
    U["Learner / Tenant Admin"] --> A["Web / API"]
    A --> I["Identity verifier"]
    A --> P["Policy engine"]
    A --> D[("Business DB")]
    A --> O["Outbox / Queue"]
    O --> W["Export Worker"]
    W --> S[("Object Storage")]
    A --> B["Share-link broker"]
    B --> S
    S --> R["Link Recipient"]
    A --> L[("Audit Store")]
    W --> L
    A --> V["Analytics / Vendor"]
    H["Support Operator"] --> A
~~~

Every arrow must annotate:

- Sender and receiver: which principal controls each end?
- Data: which fields travel, sensitivity, any secrets/tokens?
- Purpose: which task requires this data?
- Permissions: where and by whom are authn/authz enforced?
- Lifetime: how long do data/links/logs persist?
- Secondary paths: caches, backups, DLQs, exports, debug logs, support tools, vendors?
- On failure: is data dropped, re-queued, mis-returned, or leaked via logs?

### 4.1. Do Not Limit Reviews to Public APIs

Frequently missed paths:

1. Admin consoles and support tools.
2. Background jobs, batch imports/exports, crons, migrations.
3. Internal APIs, service meshes, direct databases, and object storage.
4. Search indexes, caches, CDNs, and report copies.
5. Event buses, dead-letter queues, and telemetry.
6. Analytics/BI/warehouses and third-party SaaS tools.
7. Backups, snapshots, sandbox/test datasets.
8. Share links, email attachments, and webhooks.
9. Data-subject-request handling systems.
10. CI/CD pipelines, secrets, artifacts, and operator accounts.

No diagram guarantees safety if it shows only UI user interactions while omitting these paths.

## 5. Privilege Inventory: Who Has What Permissions?

Build a **privilege inventory** before assessing least privilege. You cannot prove least privilege without knowing actual permissions across application, database, cloud, and runtime layers.

### 5.1. Actor — Action — Resource Matrix

| Principal | Resource | Read | Update | Export | Grant access | Delete |
|---|---|---|---|---|---|---|
| Same-account learner | Own progress | Yes | Per business rules | May be restricted | No by default | Per policy |
| Course teacher | Assigned class progress | Conditional | Conditional | Requires policy | No by default | No by default |
| Tenant admin T9 | T9 reports | Conditional | Conditional | By role + classification | Per policy | Per policy |
| Tenant admin T9 | T12 reports | No | No | No | No | No |
| Export worker | Report bound to valid job | Conditional | No | Executes job | No | No |
| Notification service | Notification metadata | Needed fields only | No | No | No | No |
| Support operator | Customer data | No by default; controlled access | Restricted | Highly sensitive | No by default | No |
| External recipient | Permitted shared copy | Per grant | No by default | Per policy | No by default | No |

This table is a **review input**, not a complete permission specification. Every "Conditional" cell needs an explicit policy: which conditions, data sources, resource states, and evidence.

### 5.2. Decompose Permission Scope

A read permission should be specified with sufficient granularity:

~~~text
principal       = teacher:U42
action          = learner.progress.read
resource        = learner:U99 / course:C17
tenant          = T9
relationship    = teacher assigned to C17
data_fields     = completion, score_summary
constraints     = current assignment, course active
purpose         = teaching-support
effect          = allow only if all checks pass
~~~

Never collapse that entire model into `teacher.read_all` for backend convenience.

### 5.3. Directly Granted and Derived Privileges

Inventory all of:

- Role assignments and group memberships.
- Document access control lists.
- Rights via ownership or class/team/course relationships.
- Cloud IAM across buckets, queues, KMS, and databases.
- OAuth token or workload identity scopes.
- API keys, personal access tokens, and service credentials.
- Privileges via delegated jobs/capabilities or signed URLs.
- Break-glass, root, and support account rights.
- Rights to grant other rights, such as `role.grant` or `iam:PassRole`.

A principal lacking direct `report.read` yet holding rights to **self-assign an admin role** effectively holds read rights indirectly. Reviews must account for **escalation and delegation paths**.

## 6. Checking the Least Privilege Principle

Apply least privilege across multiple dimensions, not just reducing role counts.

| Dimension to constrain | Question | Better example |
|---|---|---|
| **Action** | Does the service need read/write/delete? | Only `object.read` when downloading reports. |
| **Resource** | Can it target one report or prefix? | Report `R7` instead of `all_reports`. |
| **Tenant** | Does it need access across all tenants? | Storage/queries scoped to `T9`. |
| **Data fields** | Does it need email, granular grades, phone? | Only `completion_summary`. |
| **Time** | How long must the privilege last? | Short-lived credentials, JIT where fitting. |
| **Purpose** | Which purposes permit processing? | `analytics-learning` instead of `general-use`. |
| **Environment** | Do tests need production data/secrets? | Isolate dev/test/prod. |
| **Network** | Does the process need to call every endpoint? | Egress allowlists where suitable. |
| **Delegation** | Can it re-grant rights to others? | Forbidden or restricted to a narrow subset. |
| **Volume** | How many records does one export need? | Row/column caps, quotas, reviews. |

### 6.1. Reviewing `*` Permissions and Privilege-Granting Rights

A service account holding:

~~~text
database: read_all
storage: object_*
kms: decrypt_*
identity: impersonate_any_user
~~~

can hardly be called least privilege. Compromising one credential lets an adversary extract all data, decrypt it, and impersonate users. Partition by workload, action, tenant, resource, and use case, substituting scoped capabilities where appropriate.

### 6.2. JIT Access and Temporary Privileges

Support staff may need sensitive data access to investigate incidents. **Just-in-Time (JIT)** reduces standing privileges:

1. No default read access to customer data.
2. Submit request specifying ticket, tenant, data types, and purpose.
3. Verify justification; independent approval when needed.
4. Grant task-scoped rights with automatic expiration.
5. Audit every use; monitor anomalous behavior.
6. Revoke and review post-action.

JIT does not replace monitoring and approvals. If staff can self-approve any request or extend privileges indefinitely, benefits erode sharply.

## 7. Authentication Does Not Equal Authorization

A valid token proves the user authenticated, not that the user holds rights on a **specific resource**.

### 7.1. Trap of Trusting Client-Supplied Data

~~~python
# INSECURE example.
def read_report(request):
    user_id = request.json["user_id"]
    tenant_id = request.headers["X-Tenant"]
    report_id = request.json["report_id"]
    return database.read(report_id=report_id, tenant_id=tenant_id)
~~~

This snippet verifies neither user, tenant, owner, nor permissions. Attackers can swap IDs to pull others' data.

### 7.2. Proper Enforcement Mindset

~~~python
# Illustrative pseudocode; depends on implemented auth/policy/data functions.
def read_report(request):
    principal = verify_request_authentication(request)

    report = find_report_scoped_to_tenant(
        report_id=request.path_report_id,
        tenant_id=principal.tenant_id,
    )
    if report is None:
        raise NotFound()

    decision = authorize(
        principal=principal,
        action="report.read",
        resource=report,
        context={"purpose": "authorized-view"},
    )
    if not decision.allowed:
        audit_authz_decision(principal, report, decision)
        raise Forbidden()

    return project_allowed_report_fields(report, principal)
~~~

Points to review:

- `principal` comes from verified authentication, never self-asserted.
- Resource is loaded within a trusted tenant.
- Permissions are checked **against the actual resource** prior to returning data.
- Responses include only fields the recipient is allowed to see.
- Object ID, relationships, and state are all checked.
- Error responses do not leak other tenants' metadata against policy.
- No admin, export, or batch endpoint skips checks.

### 7.3. BOLA/IDOR and Object-Level Permissions

**Broken Object Level Authorization (BOLA)**—often called IDOR—occurs when changing a resource identifier grants access to unauthorized data.

Defense is not merely making IDs hard to guess. Enforce **authorization on every accessed object** and test across multiple actors/resources/tenants, including APIs absent from the UI.

## 8. Trust Boundaries Between Services

In distributed systems, Service A may call Service B on a user's behalf. Reviews must separate:

- **Caller workload:** which service originates the request.
- **End-user principal:** which user initiated the intent.
- **Executor:** which service carries out the action.
- **Delegated authority:** which rights were delegated, and for how long.
- **Resource ownership:** who owns the resource and where policy authority lives.

~~~mermaid
flowchart LR
    U["User U42 / T9"] --> A["Report API"]
    A --> P["Policy service"]
    A --> Q["Queue: export job"]
    Q --> W["Export Worker"]
    W --> D[("Report DB")]
    W --> S[("Object Storage")]
    A --> B["Download broker"]
    B --> R["Recipient"]
    D --> L[("Audit store")]
    W --> L
~~~

### 8.1. Reviewing User Privileges Passed Through Workers

A common flaw:

1. API authenticates User U42.
2. API sends a message containing `tenant_id`, `report_id`, `authorized=true`.
3. Worker uses admin DB credentials without reconciling jobs/policies.
4. Another entity able to publish messages crafts another tenant's `report_id`.

This is **confused deputy**: a powerful worker driven by lower-trust data. Fixes:

- Producers permitted to publish must hold verified workload identity and explicit rights.
- Workers fetch committed jobs from authoritative sources and verify tenant/resource/action.
- Behavior when user rights change before job execution must be defined.
- Use scoped capabilities or re-authorize against policy.
- Storage IAM restricts worker access paths.
- Never treat an `authorized` boolean in messages as sufficient proof.

### 8.2. Service Accounts Are Not User Permissions

A backend authenticated by service credentials may hold DB connection rights, yet that does not permit acting on any user's behalf arbitrarily. Bind **initiator, action, resource, tenant, and operation**. If token exchange or capabilities exist, verify audience, scope, expiry, and issuer.

## 9. Review Data Classification and Sharing Need

Secure sharing starts by classifying data and deciding whether the recipient **truly needs each field**.

Example:

| Data class | Examples | Review questions |
|---|---|---|
| Public | Public course content. | Is wide public release genuinely permitted? |
| Internal | Internal operational plans. | Which teams need access; can it leave internally? |
| Confidential | Learner emails, internal reports. | Who must receive it, and for what duration? |
| Sensitive | Financial data, identifiers, or context-sensitive info. | Are special permissions, reduced granularity, encryption, and audits required? |
| Secret/Credential | API keys, private keys, bearer tokens. | Why does this appear in the data flow; can it be eliminated entirely? |

Actual classification labels vary by organization. The goal is **tying each class to recipient controls and permissions**.

### 9.1. Field-Level Review

An export endpoint might return:

~~~json
{
  "learner_id": "U42",
  "learner_name": "Example A",
  "email": "learner@example.test",
  "course_id": "C17",
  "completion_percent": 85,
  "score_detail": [7, 8, 9],
  "support_notes": "..."
}
~~~

If the recipient needs only course completion counts, sending emails, detailed scores, and support notes is unnecessary. Replace with:

~~~json
{
  "course_id": "C17",
  "period": "2026-W45",
  "enrolled_count": 320,
  "completed_count": 274
}
~~~

Aggregate data can still allow inference if cohorts are small or rich filtering is available. Evaluate granularity and context.

### 9.2. Do Not Use Pseudonyms to Justify Over-Exporting

Replacing `user_id` with a pseudonymous code reduces some risk without making behavioral history anonymous. Rare combinations of timestamps, locations, and courses still enable linkage/re-identification. Data-sharing reviews must inspect **both quasi-identifiers and auxiliary data sources**.

## 10. Processing Purpose and Recipient Rights

Someone permitted to view data for learning support is not automatically entitled to use the same data for marketing or unrelated analytics.

A sharing contract should state:

~~~text
Data owner: tenant T9 / learning platform per assigned accountability
Recipient: teaching-analytics-service
Purpose: course progress statistics
Data fields: course_id, period, completion metrics
Exclusions: email, phone, access token, private support notes
Access mode: read-only API or aggregated reports
Tenant scope: T9
Retention: per approved policy
Onward sharing: only with separate approval
Audit: recipient, query/export, outcome
Revocation/Deletion: defined workflow and bounds
~~~

Reviews must check whether **actual recipient permissions** match commitments. A clause saying "do not re-export" does not stop copying if the system permits file downloads.

### 10.1. Sharing Access vs. Transferring Copies Are Two Different Mechanisms

**Granting view access**: recipients access data via APIs/apps; the system can re-check permissions and revoke future access.

**Transferring copies**: recipients download files or receive email attachments; copies persist outside the system. Revoking links or accounts **does not automatically delete delivered copies**.

State clearly which sharing mode is being designed. Where the system cannot technically restrict onward sharing or copy use, document residual risks and appropriate organizational/contractual measures.

## 11. Common Sharing Modes and Risks

| Sharing mode | Typical permissions needed | Core risks | Suggested controls |
|---|---|---|---|
| Self-view | Read self resource. | IDOR or exposed fields. | Resource authorization, response projection. |
| In-team sharing | Read permitted project/course. | Over-broad group roles, stale membership. | Team/resource relations, revocation, audits. |
| Cross-team sharing | Specific resource permissions. | Purpose and recipient creep. | Approvals, scope, TTL, reviews. |
| Cross-tenant sharing | Exceptional/explicit grant. | Customer data leaks. | Explicit consent/authz, tenant-bound grants, testing. |
| Share links | Read one resource within expiry. | Forwarded bearer links, leaked URLs. | Resource/action/TTL, optional identity binding. |
| Public links | Unauthenticated access per purpose. | Unintended public spread. | Opt-in, warnings, resource caps, expiration. |
| Exports | Download datasets. | High volume, hard-to-revoke copies. | Minimal data, quotas, step-up auth, audits, watermarks where fitting. |
| Vendor/API integrations | Agreed fields and purposes. | Onward sharing, retention, credential leaks. | Data contracts, token scopes, vendor reviews. |
| Support access | Temporary ticket-scoped access. | Staff abuse, missing accountability. | JIT, approvals, audits, session reviews. |

A design can support multiple sharing modes, yet needs **clear boundaries and default behaviors**. Never pick public links by default simply for ease of implementation.

## 12. Evaluating Public Links and Signed URLs

Share links often act as **bearer capabilities**: anyone possessing the link and satisfying resource-server checks exercises the grant within its lifetime.

### 12.1. Review Questions

1. Is the link issued only after verifying the owner's sharing rights?
2. Does it grant view-only, or also export, edit, or delete?
3. Is it bound to a specific resource/object?
4. Does it have an appropriate TTL and expiration policy?
5. Can the link be forwarded to others, and is that intended?
6. Is recipient authentication or session binding enforced for sensitive data?
7. Can individual links be revoked, or must callers wait for expiry?
8. Could the link leak via access logs, referrers, telemetry, emails, or clipboards?
9. If the file changes after issuance, which version does the link resolve to?
10. What happens if the owner loses access or the resource is deleted?

### 12.2. Grant Data Model

~~~text
grant_id             G17 (not the bearer secret)
resource_id          report R7
tenant_id            T9
action               report.read
issuer               share-link-broker
created_by           U42 (authenticated)
audience             download-endpoint
recipient_binding    optional; policy-dependent
issued_at            2026-11-07T10:00Z
expires_at           2026-11-07T10:15Z
status               active
max_uses             according to policy
~~~

When using object storage pre-signed URLs directly, pre-expiry revocation depends on provider features and signing keys. Never promise instant per-URL revocation if the architecture lacks an enforcement point to enforce it. **Revoking a link does not delete already-downloaded files.**

### 12.3. Keep Tokens Out of Logs

Share links, pre-signed URLs, and bearer tokens can be the access privilege itself. Never log them intact in logs, traces, crash dumps, analytics, tickets, or broad support channels. Log non-privileged `grant_id` values alongside issuance/redemption events for auditing.

## 13. Privileges to Grant and Revoke Sharing

Review not only **who can read**, but also **who can grant, extend, or revoke others' access**.

### 13.1. Sharing Management Matrix

| Action | Recommended conditions | Risk if overly broad |
|---|---|---|
| `share.create` | Owner or authorized role on resource; valid purpose. | Any user minting public links for private docs. |
| `share.extend` | Never exceed policy or original permissions. | Infinite TTLs or adding unintended recipients. |
| `share.transfer_owner` | Clear approvals/conditions, audits. | Hijacking documents or crossing tenants. |
| `share.revoke` | Appropriate owner/admin or authorized security ops. | Arbitrary revocations causing disruption or hiding abuse. |
| `share.list` | Only principals allowed to view grant lists. | Leaking recipient lists and sensitive metadata. |
| `share.export_all` | Strictly restricted, justified reason. | Bulk extraction of links/tokens or data. |
| `share.change_public` | Explicit authorization and warnings. | Flipping private to public via bad defaults. |

### 13.2. Review Indirect Privileges Too

A service lacking `share.create` yet permitted to edit DB ACLs can grant itself read access. A staff member allowed to change ownership can grant themselves exports. Reviews must trace **privilege paths**, not stop at public endpoint lists.

### 13.3. When Revocation Takes Effect

Contracts must state upon revocation:

- Are new requests rejected immediately from the authoritative source?
- How long do caches take to update?
- Do existing grants remain valid until TTL?
- Do running workers re-authorize?
- Are active download streams interrupted?
- How are copies already delivered to recipients handled?

No single "instant revocation" promise fits every resource and cache tier. Reviews must record **acceptable latency thresholds** matched to sensitivity.

## 14. Tenant Isolation and Cross-Tenant Data Sharing

In multi-tenant SaaS, tenant boundaries are among the highest-priority review targets. A single person may hold accounts in multiple tenants without permitting cross-linking or cross-exporting their data absent explicit authorization.

### 14.1. Unsafe Query Pattern

~~~sql
-- Insufficient: fetches report by ID without binding tenant.
SELECT * FROM reports WHERE id = :report_id;
~~~

A tenant-constrained query approach:

~~~sql
-- Illustrative: tenant_id comes from verified context and resource-level
-- authorization still must apply at the appropriate layer.
SELECT id, tenant_id, title, status
FROM reports
WHERE id = :report_id
  AND tenant_id = :verified_tenant_id;
~~~

SQL tenant predicates add value yet do not replace role, owner, or membership checks. Row-level security or separated data partitioning strengthen defense, though DB privileges and all admin/batch paths still require review.

### 14.2. Thorough Cross-Tenant Testing

- Tamper with `report_id` in HTTP requests.
- Tamper with `tenant_id` in bodies/headers/queries.
- Use valid T9 tokens against T12 resources.
- Call internal APIs directly bypassing the gateway.
- Enqueue T12 jobs using an unprivileged producer.
- Probe T12 object paths on storage/CDN.
- Apply T9 share links against T12 resources.
- Export aggregate datasets mixing multiple tenants.
- Poison/mis-key caches or search indexes across tenants.
- Remove a user from T9 and replay old capabilities or cached permissions.

### 14.3. Intentional Cross-Tenant Sharing

Some business models link organizations—for instance, a training partner sharing outcomes with an enterprise sponsor. That is a **policy-governed exception**:

- Source data owner identified.
- Data scope and target recipients explicitly defined.
- Authorized approvers identified.
- Purpose, duration, and onward sharing evaluated.
- Tokens/grants cannot exceed delegated scope.
- All access audited with contract-termination procedures.

Never implement this by disabling tenant filters across an entire endpoint.

## 15. Exports and Bulk Data Access

Permission to view one record does not imply permission to export **millions of records**. Bulk exports carry large blast radius, hard revocation, and routinely spawn external copies.

### 15.1. Export-Specific Review Checklist

1. Does the user hold export permission, or view-only?
2. Does the export truly need all fields or full historical ranges?
3. Are tenant, report, class, date range, and row count bounded?
4. Is step-up authentication or approval needed for sensitive data?
5. With what permissions and TTL are exports written to object storage?
6. Are download links scoped to proper recipients rather than exposing broad storage secrets?
7. Are rate limits and mass-enumeration defenses enforced?
8. Are creator, downloader, outcome, row count, and purpose audited?
9. What is temporary file retention?
10. Are deletion/revocation mechanisms available within system limits?
11. Does it fail closed when the policy engine or KMS errors?
12. Do workers or support accounts hold cross-tenant read privileges?

### 15.2. Export Lifecycle State Is a Contract

~~~text
REQUESTED -> AUTHORIZED -> QUEUED -> RUNNING -> COMPLETED
                      \                    -> FAILED
                       -> CANCELLED
~~~

Contracts must distinguish:

- **Accepted/Queued**: request persisted under defined guarantees.
- **Completed**: output generated and verified against defined criteria.
- **Downloaded**: a download occurred; does not prove how recipients used or deleted it.
- **Revoked**: future access blocked via actual enforcement mechanisms.

Never report Completed at enqueue time, and never equate deleting a link with deleting all copies.

## 16. Queues, Workers, and Privileges Outliving Requests

An asynchronous task may execute minutes after the initial request. User permissions, resource states, and policies may change in the meantime.

### 16.1. Two Review Models

| Model | Control approach | Trade-offs |
|---|---|---|
| **Re-authorize at execution** | Worker fetches committed job and re-evaluates policy/resource at run time. | Depends on policy service availability and fresh state access. |
| **Approved scoped capability** | Job carries a capability bounding resource/action/tenant/expiry/operation. | Requires protecting signers, anti-replay, and revocation design. |

Both beat workers holding long-lived user bearer tokens or trusting `authorized=true` message flags.

### 16.2. Review Message Provenance

Queues do not inherently prove producers hold business authorization. Consumers must:

- Restrict principals allowed to publish per topic.
- Validate schemas, source context, and job records.
- Verify tenant/resource/action before side effects.
- Handle duplicate deliveries idempotently.
- Defend against replay or stale events where needed.
- Omit unnecessary secrets or sensitive payloads from messages.
- Protect dead-letter queues and retry copies.

### 16.3. Failure Behavior

If workers cannot reach the policy service, never auto-open access. Hold jobs, move to pending states, retry with backoff, and fail explicitly. Mandatory audits may require durable persistence prior to commit; separate those from notifications retriable after business success.

## 17. Confused Deputy Risks in Data Sharing

**Confused deputy** arises when a privileged component is tricked by a lower-privilege caller into misusing its rights out of scope. This is a classic multi-service integration anti-pattern.

### 17.1. Example

A `preview-service` holds storage credentials reading all tenants. User T9 submits:

~~~json
{
  "object_key": "tenant/T12/reports/private.pdf",
  "format": "preview"
}
~~~

If the service trusts client-chosen `object_key`, it inadvertently serves T12 data even though the client lacks storage credentials.

### 17.2. How to Review and Redesign

- Clients specify resource IDs only, never arbitrary internal storage paths.
- Domain APIs load tenant-scoped resources and verify permissions.
- Preview-service receives scoped capabilities/read-only references bound to verified resources.
- Storage IAM narrows privileges, constraining prefixes/objects where feasible.
- Eliminate bypasses via CDNs, direct URLs, or internal APIs.
- Test with cross-tenant resource IDs, path traversal, redirects, and object substitution.

The crux is **a privileged service must never treat caller intent as granted authority**.

## 18. Sharing Data with Vendors and Partners

Data leaves via APIs, webhooks, file exports, emails, or analytics tools. All constitute data sharing, even if the team does not label them a "sharing feature."

### 18.1. Mandatory Questions

- Does the vendor genuinely need these fields?
- Are personal data, customer data, or secrets inside payloads?
- What are the usage purposes and sub-processors?
- Where and how long does the vendor store data, and is onward sharing allowed?
- How are credentials and webhook signing secrets stored, rotated, and revoked?
- Can vendor callbacks trigger sensitive side effects?
- Are signature verification, anti-replay, and state reconciliation enforced?
- Can sharing be halted and transferred data handled/deleted?
- Must vendor backups/exports/logs be tracked as residual risks?
- Who owns incident response and communications per process?

### 18.2. Webhooks Are Not Automatic Authority

A `payment.completed` or `report.shared` callback may carry a valid vendor signature, yet a valid signature verifies only **the message emitter** under that key model. Domain services must still verify:

- Does the event match a transaction/resource owned by this tenant?
- Where is committed business state stored?
- Is the event delayed, duplicated, or replayed?
- Does the downstream action need separate permissions?
- Can the vendor command role grants or public access? If not, reject.

## 19. Privacy by Design in Data-Sharing Reviews

Valid view rights do not justify exporting every field. Reviews unite **security** (who can access) and **privacy** (whether data is minimal and purpose-aligned).

### 19.1. Decisions to Clarify

- Is raw data needed, or do aggregates suffice?
- Can purpose-scoped pseudonyms replace raw user IDs?
- Can time, location, or cohort granularity be coarsened?
- Might free-text fields contain unexpected PII?
- Could recipients join datasets to re-identify individuals?
- Once purpose ends, is data deleted, aggregated, or retained under defined obligations?
- Are access/deletion/correction workflows supported under applicable rules?

### 19.2. Do Not Equate Encryption with Privilege Restriction

Encryption at rest and in transit are vital protections, yet do not prevent callers holding decryption keys or overly broad APIs from reading too much.

Similarly, UI masking does not protect data if export APIs or browser network responses still carry raw fields. Enforce policies at the **data source and every output boundary**.

## 20. Data Lifecycle and Post-Sharing Responsibilities

Every sharing flow creates operational obligations after "send."

~~~mermaid
flowchart LR
    C["Define purpose and data scope"] --> G["Approve and issue grant"]
    G --> T["Transmit/share"]
    T --> U["Recipient uses data"]
    U --> R{"Expired / revoked / deleted?"}
    R -->|Revoke| V["Block new access"]
    R -->|Delete| D["Delete or handle copies within control scope"]
    R -->|Keep| K["Check retention and permissions"]
    V --> A["Audit + reconciliation"]
    D --> A
    K --> A
~~~

### 20.1. Copy Locations to Inventory

| Where data may reside | Risk | Mitigation |
|---|---|---|
| Business DB | Source data / older versions. | Authorization, retention, audits. |
| Search index | Index holds disallowed fields. | Scope filters, deletion updates, policy rebuilds. |
| Cache/CDN | Content persists post-revocation. | TTLs, invalidation, tenant-scoped cache keys. |
| Object storage | Long-lived export files. | Lifecycles, private ACLs, bounded signed URLs. |
| Queue/DLQ | Payloads carry PII/tokens. | Minimization, access control, encryption, retention. |
| Analytics/BI | Secondary datasets easy to join. | Purpose scoping, field allowlists, access reviews. |
| Logs/traces | Raw requests, links, secrets. | Redaction/allowlists, protection, retention limits. |
| Backups | Deleted operational data persists. | Backup retention and restore procedures. |
| Vendors | Hard to revoke directly. | Data agreements, deletion workflows, feasible audits. |
| Recipient devices | Downloaded copies. | Technical-limit warnings, responsible-use processes. |

### 20.2. Reviewing Deletion Requests

When users request deletion or sharing contracts end:

1. Verify requester and processing basis.
2. Identify affected datasets, grants, exports, and recipients.
3. Separate source resources from downstream copies.
4. Apply deletion/hold requirements per legal obligations and live policies.
5. Handle caches, indexes, queues, objects, vendors, and backups within defined capabilities.
6. Track outcomes, incomplete items, and reconciliation.
7. Audit execution; never claim "all copies deleted" without evidence.

## 21. Special Privileges, Emergency Support, and Break-Glass

Products need customer support while preventing support teams from holding standing read access to everything.

### 21.1. Review Model

~~~text
Normal support:
  No default read access to sensitive tenant contents.

JIT access:
  Request -> verify ticket -> approval -> scoped temporary access
  -> privileged action -> audit -> expiry/revoke.

Break-glass:
  Reserved for genuine, pre-defined emergencies.
  Strong authentication, time bounds, alerts/monitoring,
  approvals or independent reviews scaled to risk and operations.
~~~

### 21.2. Review Questions

- Who can activate break-glass?
- Can anyone self-approve and suppress audits?
- Are emergency rights bounded to specific tenants or resources?
- Are there limits when the policy service is unavailable?
- Which actions are allowed (read, export, role changes, delete)?
- Are supervisors alerted with post-incident traceability?
- Is there a procedure to end access and rotate/invalidate credentials?

A "support button" hidden in the UI while the backend lets support impersonate any user unchecked is a major architectural flaw.

## 22. Reviewing Permission Changes Over Time

Distributed systems do not always observe identical policies simultaneously. Cached roles, signed capabilities, and queued jobs can persist after permissions change.

### 22.1. Alignment Points

| Change | Question |
|---|---|
| User leaves tenant | How fast are sessions, tokens, and permission caches invalidated? |
| Teacher stops teaching course | Do previously issued reports/capabilities still work? |
| Owner revokes share link | When do redemption endpoints learn of revocation? |
| File classification changes | Must old links be blocked immediately and re-checked? |
| Queued job | Re-authorize at run time or hold a bounded scoped grant? |
| Role downgraded | Are previously delegated sub-grants still valid? |
| Signing key compromised | Is there a plan to rotate/deny old tokens and assess blast radius? |
| Tenant suspended | Do search indexes, CDNs, storage, and workers block accordingly? |

### 22.2. Handling Stale Authorization

- Short cache TTLs plus invalidation where needed.
- Security-sensitive operations re-check authoritative sources per risk tier.
- Scoped capabilities embed expiry, audience, resource, nonce, or revocation state per design.
- Separate permission to enqueue jobs from permission to execute them.
- Never treat stale allow decisions as permanent proof.
- Test race conditions when permissions change concurrently with requests.

## 23. Anti-Patterns in Privilege and Sharing Reviews

**"Logged in means authorized."** Authentication never replaces authorization.

**"Admin role means access to every tenant."** Admins may administer one tenant, not the entire platform.

**"Unguessable resource IDs are secure."** Hard-to-guess IDs never replace resource authorization.

**"The gateway already checked."** Domain services still need resource authorization and bypass checks.

**"Internal services are trusted."** Workloads can be compromised and hold excess rights.

**"Message `authorized=true` means permitted."** Consumers must verify trusted emitters, resources, and live policies.

**"Share links are just URLs."** Bearer URLs are access credentials; logging or forwarding leaks access.

**"Revoking a link revokes the data."** Already-downloaded copies cannot be remotely wiped automatically.

**"We encrypt, so sharing is safe."** Callers holding decryption rights can still over-read.

**"Pseudonymous means anonymous."** Rare attributes and auxiliary data still enable inference.

**"Hiding a UI button is enough."** APIs, batches, and workers can still invoke actions.

**"Allow exports for support convenience."** Bulk exports need separate risk evaluation from viewing.

**"Everything gets audited."** Audits do not stop bad grants; audits must capture real outcomes, not clicks.

**"When policy engine fails, allow temporarily."** Unsanctioned fail-open creates severe vulnerabilities.

**"Unknown roles/actions use default."** Unknown permission values must fail safely, never grant broad access.

## 24. Step-by-Step Design Review Process

Structured reviews avoid subjective debates.

~~~mermaid
flowchart TD
    S["Define change and assets"] --> F["Data-flow + privilege inventory"]
    F --> T["Threat model + trust boundaries"]
    T --> P["Review policy, tenant, sharing"]
    P --> V["Negative tests + evidence"]
    V --> R{"Residual risk acceptable?"}
    R -->|No| C["Block / redesign / mitigate"]
    C --> P
    R -->|Yes| A["ADR + owner + sign-off"]
    A --> M["Monitor and re-review on change"]
~~~

### 24.1. Step 1 — Define Scope

- Which features change?
- Which assets are read/edited/exported/shared?
- Which components receive new privileges?
- Do tenant boundaries, recipients, vendors, retention, or classifications change?
- Which paths lie outside this review and why?

### 24.2. Step 2 — Inventory Actors, Privileges, and Data

Build the privilege matrix and data flows. Record real effective privileges across IAM, groups, ACLs, policies, DBs, and service accounts.

For each sharing path, record: **source → target → fields → purpose → authn/authz → TTL/retention → owner → audit → failure behavior**.

### 24.3. Step 3 — Assume Compromise / Attack

Consider at minimum:

- Clients altering IDs, roles, tenants, or request bodies.
- Valid tokens with wrong audience/resource.
- Compromised internal services.
- Recipients forwarding share links.
- Forged or duplicate jobs sent to export workers.
- Policy/KMS/identity provider timeouts.
- Permissions revoked mid-flight.
- Data copied to analytics/vendors.
- Support staff misusing access.

### 24.4. Step 4 — Build Layered Controls

Apply defense in depth across layers:

- Resource authorization at domain APIs.
- Tenant filters and controls at the data layer.
- Narrow IAM on storage/KMS/queues.
- Scoped credentials/capabilities for temporary tasks.
- Data minimization at producers and exports.
- Dedicated audits and detection on sensitive actions.
- Fail-secure handling on verification errors.
- Lifecycles for grants, caches, and copies.

### 24.5. Step 5 — Collect Evidence

"The team says we did it" is not evidence. Require:

- API contracts and state diagrams.
- Test matrices with pass/fail results.
- Verified excerpts of policies/permission scopes.
- Sample audit schemas and durable storage proofs.
- Evidence of IAM denials on cross-tenant attempts.
- Timeout, revocation, duplicate, and cross-tenant tests.
- Operations, rollback, and incident plans.

### 24.6. Step 6 — Decide and Monitor

Decisions may be:

- **Approved:** sufficient evidence, residual risks recorded.
- **Approved with conditions:** mandatory items must finish before defined milestones.
- **Blocked:** severe flaws or missing essential controls remain.
- **Needs clarification/review:** insufficient facts or evidence to conclude.

Never treat approval as proof the system has zero vulnerabilities. Reviews require re-check triggers when privilege scopes, recipients, vendors, or storage models change.

## 25. Risk Register and Blocker Criteria

### 25.1. Finding Record Template

~~~text
Finding ID: PRIV-07
Title: Export worker can read all tenants
Asset: Confidential tenant reports
Threat: Compromised or confused worker reads another tenant
Affected flow: Queue -> Export Worker -> Database/Object Storage

Evidence:
  - IAM role has storage read across all tenant prefixes
  - Job payload tenant_id is not verified against committed job
  - Cross-tenant negative test fails

Impact: Potential disclosure across tenants
Likelihood factors: untrusted job parameters; privileged worker account
Risk rating: High (example; subject to organizational methodology)

Required fixes:
  - Validate job/source/tenant/resource binding
  - Restrict worker IAM or use scoped capability
  - Add cross-tenant/forged-job tests
  - Add alerting for denied/mismatched accesses

Owner: Reporting Platform
Due: Before enabling export feature
Gate: BLOCK until tests and controls pass
Residual risk: If worker identity is compromised, limited in-tenant impact
~~~

### 25.2. When Should Deployment Be Blocked?

Common blocker criteria:

- Users can read/write another tenant's data.
- Public sharing is enabled by default for sensitive data without policy backing.
- Admin keys are sent to browsers or untrusted plugins.
- Export workers hold unbounded privileges and trust client-controlled paths directly.
- Sensitive operations lack resource-level authorization.
- An error path turns indeterminate policy decisions into allow.
- APIs let staff arbitrarily impersonate customers unchecked.
- Sensitive data is shared with vendors lacking defined purpose, rights, and scope.
- Revocation or grant bounds are missing despite strict business demands.
- Testing evidence cannot be provided for essential invariants.

Blocker thresholds depend on assets, environments, and authorized risk appetite. Exceptions require justified approvals—never simply "risk accepted" without owners and expirations.

## 26. Case Study: Progress Reports for Tenant Admins

**Context:** A learning platform serves tenants T9 and T12. Each has learners, teachers, and tenant admins. Tenant admins export learner progress within their org. Product wants to support share links for a training partner.

### 26.1. Initial Design

~~~text
API POST /reports/export
Request body: { tenant_id, report_id, include_all_fields }

Backend:
  - Checks only that user is logged in
  - Passes tenant_id and report_id to queue
Worker:
  - Uses DB account reading all reports
  - Trusts tenant_id from message
  - Writes files into a shared bucket
Notification:
  - Sends signed URL without short expiry
  - Logs full URL
~~~

### 26.2. Review Findings

| ID | Finding | Impact |
|---|---|---|
| F1 | Client self-asserts `tenant_id`. | Cross-tenant access risk. |
| F2 | Missing resource-level `report.export` authz. | Any logged-in user can export. |
| F3 | Worker reads all tenants and trusts queue payload. | Confused deputy, wide blast radius. |
| F4 | `include_all_fields` lacks data policy. | Exposes unnecessary PII. |
| F5 | Download URL is overly broad/long-lived and logged. | Leaks bearer links and data. |
| F6 | Missing revocation/expiry and export retention workflow. | Copies linger, stale access persists. |
| F7 | Missing who/what/why and outcome audits. | Weak investigation and accountability. |

### 26.3. Improved Design

~~~mermaid
sequenceDiagram
    participant U as Tenant Admin
    participant A as Report API
    participant P as Policy
    participant D as DB and Outbox
    participant Q as Queue
    participant W as Export Worker
    participant B as Download Broker
    participant S as Storage
    U->>A: Export report R7
    A->>A: Verify U, tenant, request
    A->>D: Load R7 within verified tenant
    D-->>A: Report metadata and classification
    A->>P: Authorize report.export on R7
    P-->>A: Allow or deny
    alt Allow
        A->>D: Commit scoped job + outbox + audit
        A-->>U: 202 accepted + operation_id
        D->>Q: Relay committed job event
        Q->>W: Deliver (may repeat)
        W->>W: Verify job, tenant, authz and idempotency
        W->>S: Store minimized export with scoped IAM
        W->>D: Commit completed outcome
        U->>A: Request download
        A->>P: Recheck download permission
        P-->>A: Allow or deny
        A->>B: Mint scoped, short-lived read grant
        B-->>U: Limited download capability
    else Deny
        A-->>U: No export job
    end
~~~

Control points:

1. **Report API** obtains principal and tenant from verified sources, never trusting request bodies.
2. **Policy** distinguishes `report.view`, `report.export`, and `share.create`.
3. **Data layer** always binds reports to tenant and classification.
4. **Queue/worker** verifies committed jobs, stays idempotent, and never trusts `authorized` booleans.
5. **Storage** enforces narrow IAM; exported files follow lifecycle policies.
6. **Download broker** mints dedicated grants post-authz, bounding action/resource/TTL.
7. **Audit** records issuance, export, redemption, denials, and grant changes per permissions.
8. **External parties** receive minimal data governed by purpose, retention, and onward-sharing policies.

### 26.4. Mandatory Tests

- T9 user changes `tenant_id` to T12.
- Learner role calls `report.export`.
- Worker receives event whose `report_id` mismatches committed job.
- Unauthorized producer injects job into queue.
- Role revoked before worker runs.
- Share link expires or is revoked.
- Redeeming R7 download grant for R8.
- Export file containing disallowed `support_notes` field.
- Temporarily disable policy engine/KMS and attempt export.
- Verify notification logs exclude signed URLs.
- Cross-tenant object paths rejected by storage IAM.
- API retry after timeout creates no duplicate exports.
- Cache/search index state after source revocation/deletion.

Check API responses, DB/storage side effects, and audits. Tests inspecting only status codes do not prove data wasn't wrongly exported.

## 27. Testing, Metrics, and Review Evidence

### 27.1. Minimum Test Matrix

| Group | Test | Expected result |
|---|---|---|
| Authentication | Call API with missing/invalid token. | Grants no authenticated permissions. |
| Authorization | User holds role yet lacks rights on R7. | Denies on that resource. |
| BOLA/IDOR | Swap ID to someone else's resource. | No data leaked. |
| Tenant isolation | T9 attempts accessing T12 via API/worker/storage. | Denied across relevant boundaries. |
| Privilege escalation | Actor injects `is_admin/owner`. | Self-declared claims ignored. |
| Delegation | Service B presents token/capability with wrong audience. | Denied. |
| Share links | Wrong resource, action, TTL, or status. | No unauthorized access. |
| Revocation | Revoke role/grant then re-invoke. | Meets committed revocation SLA. |
| Export | Strips unneeded PII fields. | Output contains allowlisted fields only. |
| Async worker | Duplicate, delayed, or forged jobs. | No out-of-scope or repeated side effects. |
| Fail secure | Policy/KMS unavailable. | Never fails open. |
| Vendor | Forged webhook, bad signature, replay. | Rejected or handled idempotently. |
| Logs | Payloads carrying bearer links/tokens. | Secrets scrubbed, absent from logs. |
| Lifecycle | Delete exports/caches/indexes. | Completes per policy with recorded state. |
| Support | Expired JIT, missing ticket/approval. | Denied, audited. |

### 27.2. Metrics and Signals to Monitor

- `authz_denied_total` by action and service.
- `cross_tenant_mismatch_total` and `object_access_denied_total`.
- `privileged_access_granted_total` by reason/role.
- `share_links_created`, `revoked`, `expired`, and `redeemed`.
- `public_link_exposure_warnings` or policy detections.
- `exports_created_total` by classification and scope.
- `export_download_lag`, `old_export_objects_total`.
- `policy_decision_errors_total` and `fallback_attempts_total`.
- `revoked_credentials_still_used_total` when detected.
- `unauthorized_data_fields_rejected_total`.
- `audit_source_missing`, `audit_ingestion_lag`.
- `vendor_data_transfer_failures` and `deletion_requests_pending`.

Avoid metric labels containing emails, raw user IDs, bearer tokens, or high-cardinality resource names. Detailed investigation data belongs in access-controlled audits; metrics track trends.

### 27.3. Negative Tests Are Strong Evidence

Proving "admins download the right report" shows only functional behavior. Security proof comes from confirming:

- Non-admins cannot download.
- T9 admins cannot download T12 reports.
- Workers cannot read resources outside jobs.
- Revoked or wrong-audience links fail.
- Policy timeouts never become allow.
- Exports exclude fields outside allowlists.

That turns least privilege into a measurable property.

## 28. Sample Review Minutes

~~~text
Review ID: DR-PRIV-007
Feature: Cross-team report sharing and export
Date: [review date]
Architecture owner: Reporting Team
Reviewers: Security, Privacy, Data owner, Platform

Scope:
  Browser, Report API, Policy, DB, Queue/Worker,
  Object Storage, Share Broker, Notification, Vendor.

Assets:
  Tenant reports, learner progress, personal data,
  signed download grants and operation audit.

Security invariants:
  I1. No cross-tenant read/export.
  I2. Export only with report.export on exact resource.
  I3. Worker cannot use arbitrary resource path.
  I4. Public link is opt-in with bounded scope/expiry.
  I5. Secret tokens are not in logs.
  I6. Revoke behavior and data copies are documented.

Reviewed privileges:
  - User RBAC + resource/tenant relationships
  - Service/workload IAM, storage and KMS
  - Delegated job rights, signed link rights
  - Admin/support/JIT operations

Reviewed sharing flows:
  - Internal report view
  - Export via worker
  - Link issuance/redemption
  - External vendor transfer
  - Cache, logs, backup, data deletion

Evidence:
  - Updated data flow diagram
  - Access matrix and policy snippets
  - Cross-tenant negative tests
  - Storage IAM scope test
  - Share link expiry/revocation test
  - Data minimization and audit schema review

Findings:
  F1: Worker storage IAM too broad       -> BLOCKER
  F2: Signed URL appears in error logs   -> BLOCKER
  F3: Export file retention not defined  -> ACTION

Decision: BLOCKED until F1/F2 remediated
Conditions:
  - Tests and configuration evidence attached
  - F3 owner, due date and release gate defined

Residual risks:
  - Recipients can retain data already downloaded
  - Temporary grants may remain valid until expiry
  - Vendor data deletion requires external workflow

Owners / Due:
  Reporting Platform / Security / Data owner
Review trigger:
  New tenant-sharing mode, new fields/vendor, altered IAM,
  change to link lifetime or privileged roles.
~~~

Minutes are a communication and traceability tool; they do not replace enforcing permissions in code/configs and running real tests.

## 29. Final Pre-Approval Checklist

- [ ] Feature goals, data, and recipients are clearly defined.
- [ ] Maps exist for actors, actions, resources, tenants, data fields, and trust boundaries.
- [ ] Privilege inventories cover users, service accounts, vendors, and support.
- [ ] Every grant is bounded by necessary action/resource/tenant/time/purpose.
- [ ] No broad administrative credentials are delivered to browsers or untrusted plugins.
- [ ] No paths exist for self-assigning roles, arbitrary impersonation, or out-of-scope delegation.
- [ ] Backends verify principals; never trust client-supplied `user_id`, `role`, or `tenant`.
- [ ] Domain APIs enforce resource-level authorization, not solely broad roles.
- [ ] Data layers, caches/search/storage preserve tenant isolation where applicable.
- [ ] Workers/batches/queues enforce scopes, emitter verification, idempotency, and timely permissions.
- [ ] Internal, public, cross-tenant, and vendor sharing have distinct policies.
- [ ] Share links enforce scope/action/TTL and revocation matching commitments.
- [ ] No default public sharing violates data classification.
- [ ] Export permissions are separated from view permissions where impacts differ.
- [ ] Exports contain only purpose-necessary fields/rows, with quotas and retention.
- [ ] Sensitive data stays out of logs, traces, DLQs, and analytics outside approved purposes.
- [ ] Copies across caches, CDNs, search indexes, objects, backups, and vendors are inventoried.
- [ ] Workflows exist for revoking, deleting, handling role changes, and managing shared data.
- [ ] Support/break-glass uses least privilege, JIT, auditing, and approvals where required.
- [ ] When policy/identity/KMS fails, sensitive operations never fail open.
- [ ] Negative tests cover BOLA/IDOR, cross-tenant, tokens, links, workers, and exports.
- [ ] IAM/cloud storage is verified via live actions, not config files alone.
- [ ] Audits capture decisions, grants, exports, downloads, and real outcomes.
- [ ] Alerts exist for special privileges, anomalous exports, cross-tenant denials, and missing audit sources.
- [ ] Owners, residual risks, release gates, and re-review triggers are documented.
- [ ] Deployment decisions carry evidence and appropriate sign-offs.

## 30. Practice Exercise

**Context:** An ed-tech SaaS prepares to ship a "share learner assessment report" feature. Tenant admins can send links to external instructors; product wants to ship data to the warehouse to calculate completion rates. A customer support tool also wants a "view as user" button.

Facts:

- User U42 belongs to T9; report R7 holds email, progress, grades, and support notes.
- API currently checks only `role=tenant_admin`, skipping `resource.tenant_id`.
- Export worker shares an account reading all objects in the bucket.
- Share links carry a 30-day TTL with no recipient binding.
- Warehouse ingests raw full JSON so analysts can pick fields later.
- Support impersonation lacks tickets or dedicated audits.
- Policy service can time out; API currently falls back to allow to protect availability.

### 30.1. Analysis Tasks

1. Identify at least six findings needing review and classify their risk levels.
2. Draw a privilege matrix for tenant admin, teacher, support, worker, warehouse, and external recipient.
3. Point out which trust boundaries lack checks.
4. Write three testable security invariants.
5. Fix the API so it never trusts `tenant_id` or `report_id` as sufficient proof.
6. Specify when `report.view`, `report.export`, and `share.create` are required.
7. Design a share grant with suitable action, resource, tenant, audience, and expiry.
8. Decide whether recipient identity binding is needed or a bearer link suffices, with trade-offs.
9. Propose data minimization for the warehouse; are raw emails/support notes needed?
10. Propose storage IAM controls and job source validation for the export worker.
11. Design JIT support access with tickets, approvals, expiry, and audits.
12. Define behavior when the policy service is unavailable and when user rights are revoked.
13. List at least eight negative tests required to PASS prior to release.
14. State how far already-downloaded data can be revoked.
15. Write a review outcome—approved, approved with conditions, or blocked—and why.

### 30.2. Reference Solution Guidance

- API lacking resource/tenant authorization is a BOLA/cross-tenant risk that must block.
- Worker IAM reading all tenants and trusting unverified jobs poses a confused deputy risk.
- 30-day bearer share links have wide blast radius; evaluate short TTLs, recipient binding, or broker-mediated redemption per sensitivity.
- Warehouse should ingest minimal schemas or aggregates rather than raw payloads filtered later.
- Impersonation requires JIT, independent audits, restricted rights, and monitoring.
- Policy timeouts must never turn unverified permissions into allow.
- View, export, and share rights differ and need distinct policies.
- Test API, worker, storage, links, and data appearing in logs/warehouses.
- Already-downloaded copies cannot be automatically revoked solely by revoking links.

## 31. Key Takeaways and Conclusion

**Reviewing privileges and data sharing** is a systems design activity, not merely skimming role lists or asking "is data encrypted?". Examine the **entire journey of privileges and data**: requesters, intermediary services, trust boundaries, real resources, copies, recipients, and what happens when permissions change.

High-quality review outputs have three hallmarks:

1. **Clear invariants:** state who holds which permissions on which resources, in which tenant, and for which purpose.
2. **Concrete mechanisms:** enforce via authentication, resource authorization, least privilege, scoped delegation, data minimization, failing securely, and auditing.
3. **Verifiable evidence:** negative tests, privilege matrices, data flows, IAM configs, storage test results, revocation/retention plans, and clear owners.

Before approving an architecture, ask: **"If a user swaps a resource ID, a worker is compromised, a link is forwarded, the policy service goes down, or data leaves the system, what properties does the system still protect and what empirical evidence proves it?"** A good design review turns that question into implemented and tested controls before the feature goes live.
