# Separating admin and auditor — Separation of duties in authorization systems

## Learning objectives

After this lesson, learners can:

1. Explain **separation of duties (SoD)** and why **system administration permissions** must be separated from **independent auditing permissions**, never treating an `admin` role as permission to bypass all policies.
2. Distinguish **static SoD** (preventing conflicting role combinations at assignment time) and **dynamic SoD** (preventing one actor from performing conflicting steps within the same transaction/workflow).
3. Build an **admin – auditor – approver – role steward** matrix, and design audit-read, finding-creation, and configuration-change permissions following **least privilege**, scoped to the right tenant and object.
4. Enforce SoD at **server-side PEP/PDP/PIP**, preventing self-assignment of roles, auditor impersonation, audit-trail tampering/deletion, self-approved changes, and infrastructure privileges bypassing policy.
5. Implement controls across APIs, databases, audit pipelines, approval workflows, and break-glass; write TypeScript/SQL code, audits, and tests for fail closed, TOCTOU, and multi-tenancy.

## 1. Why should admin and auditor be separated?

In a multi-tenant system, an **admin** typically configures the system, manages accounts, assigns certain permissions, and operates the service. An **auditor** verifies whether those changes comply with policy, inspects logs, evaluates evidence, and records independent findings.

If one person or the same set of credentials both **executes changes** and **controls all evidence of those changes**, the ability to detect errors and abuse drops. Someone with improper permissions could intentionally alter configuration and then delete or conceal related logs.

**Separation of duties** divides functions with conflicting interests so a single subject cannot **self-execute, self-approve, and self-audit** a sensitive activity when policy requires independent control.

### Brief example

Suppose tenant `T-A` has:

- Minh: `tenant_admin`, responsible for configuration and member permissions.
- Lan: `auditor`, permitted to view authorized logs and record audit reports.
- Ha: `change_approver`, independently approves sensitive changes.

Minh proposes disabling a data-protection rule. Policy requires Ha to approve before the API executes, and reliable logs are sent to storage that Minh **cannot modify or delete**. Lan can inspect who proposed, who approved, what was actually updated, and whether errors occurred.

**Key takeaway:** An auditor is not necessarily the approver for every change. In this model, the approver is a separate role both to preserve **audit independence** and to avoid giving the auditor power to modify the system they are auditing.

### SoD is an authorization layer, not merely an org chart

~~~text
Subject:  Minh, tenant_admin in T-A
Action:   tenant.securitySetting.update
Resource: security setting C-1 of T-A
Context:  change request CR-18, valid approval

PERMIT when:
  Minh has update permission in T-A
  AND C-1 genuinely belongs to T-A
  AND CR-18 matches exact version/change content
  AND approver is a different person with approval authority
  AND audit obligation can be reliably fulfilled
  AND all other constraints pass

Minh must not use admin rights to impersonate an auditor,
self-confirm CR-18, or delete audit events.
~~~

SoD ties into **subject – action – resource – context**, RBAC/ABAC, tenants, objects, and transaction lifecycles. A successful login only reveals **who is calling**; it never grants permission to perform conflicting actions.

## 2. Distinguishing roles and duties

A minimal design may include:

| Role | Primary duty | Permissions typically considered | Should not hold by default |
| --- | --- | --- | --- |
| `tenant_admin` | Operate tenant and delegated configuration | `tenant.settings.read`, `tenant.settings.update`, `membership.invite` | Modify/delete raw audits, grant arbitrary roles, self-approve sensitive changes |
| `auditor` | Independent assessment, evidence lookup, filing findings | `audit.events.read`, `audit.finding.create` | Modify security settings, modify/delete audit events, alter policy under audit |
| `change_approver` | Approve change requests within limits/scope | `change.approve` | Become requester and self-approve the same change |
| `security_role_steward` | Govern sensitive role-grant workflows as delegated | `privilegedRole.request` or `privilegedRole.grant` under separate controls | Bypass SoD, grant disallowed self-permissions, alter logs |
| `viewer` | Read ordinary data within granted scope | `tenant.settings.read` or appropriate read rights | Admin writes, audit investigations, role grants |

This is an **illustrative matrix**, not a "standard" role set for every enterprise. In small environments, one person may wear multiple hats at different times, provided corresponding **conflict rules, activation conditions, approvals, and audits** exist.

### Auditors read audit logs; they do not own the logs

The system should separate:

~~~text
audit.events.read       -> read events within authorized scope
audit.finding.create    -> create independent observations/findings
audit.report.publish    -> publish reports via workflow

audit.events.append     -> only trusted audit ingestion service
audit.events.update     -> never exposed via normal APIs
audit.events.delete     -> never exposed via normal APIs
audit.retention.change  -> specialized workflow, dual control
~~~

An auditor may edit **their own report drafts** per policy, but must never **alter raw evidence**. An admin may access certain operational metadata to troubleshoot incidents, yet **that does not grant access to all investigation content or deleting trails**.

## 3. How does SoD differ from least privilege and deny by default?

The three principles reinforce one another:

| Principle | Objective | Example |
| --- | --- | --- |
| **Least privilege** | Each role gets only necessary permissions | Tenant admin lacks `audit.events.delete` |
| **Separation of duties** | Prevent one actor from controlling conflicting steps | Change proposer cannot self-approve that change |
| **Deny by default** | Without a final Permit, do not execute | Function `audit.events.update` has no Allow rule so it is blocked |

SoD does not solve all of authorization. A valid auditor in `T-A` still cannot access `T-B` logs without proper authorization scope. An admin permitted to edit settings cannot edit every field in sensitive records or transfer ownership of another customer's assets.

## 4. Static SoD: separating conflicting role combinations

**Static SoD (SSoD)** is checked **when assigning/maintaining roles**. A policy may forbid a user from simultaneously holding `tenant_admin` and `auditor` **in the same tenant and audit scope**.

~~~text
Example SSoD:
  NOT (
    activeRole(user, T-A, tenant_admin)
    AND activeRole(user, T-A, auditor)
  )
~~~

If Minh is an active `tenant_admin` in `T-A`, a request to assign `auditor` to Minh in `T-A` must be rejected or routed through a role-transition workflow that **revokes the old role, invalidates old sessions, satisfies any cooling-off period if needed, and only then grants the new role**.

### Conflict scope matters

Suppose Minh is admin in `T-A` and is nominated as auditor for `T-B`:

- Under a **tenant-only SoD policy**, holding two roles across two tenants may be valid.
- If Minh holds **platform-wide infrastructure permissions** allowing him to alter `T-B` data/logs, acting as `T-B`'s auditor is still not independent, even if application roles do not overlap.
- If auditing requires independence at the **company or platform level**, policy may prohibit combinations broader than a single tenant.

Therefore, specify whether conflicts operate at the **tenant, organization, resource, service-group, or platform** level rather than comparing two role strings.

### Role hierarchy and group assignments

If `platform_admin` inherits `tenant_admin` permissions, or an `operations` group implicitly grants `audit.events.admin`, SoD must evaluate **effective permissions** after role hierarchy/group membership. Checking only directly assigned roles can miss equivalent privileges inherited from another role.

### Time-bound roles

Suspended or expired roles are no longer active assignments. However, **deleting a role row in the database does not necessarily stop old sessions/tokens** if tokens carry long-lived permission claims. Role transitions must revoke sessions, caches, or tokens via an appropriate mechanism.

## 5. Dynamic SoD: separating actors across steps of the same transaction

**Dynamic SoD (DSoD)** evaluates **who performed which steps in a transaction**, typically when executing real actions.

Sensitive workflow example:

~~~mermaid
flowchart TD
    A["Minh creates change request CR-18"] --> B["Pending independent approval"]
    B --> C{"Approver differs from requester and has permission?"}
    C -->|No| X["Deny / do not execute"]
    C -->|Yes| D["Ha approves exact change/version"]
    D --> E["Admin PEP rechecks role + approval + status"]
    E --> F{"Final Permit?"}
    F -->|No| X
    F -->|Yes| G["Commit change + audit/outbox"]
    G --> H["Lan (auditor) inspects evidence and logs finding"]
~~~

An actor may simultaneously hold **both propose and approve permissions** across different workflows, yet policy **forbids them from self-approving their own change**. That is DSoD, even when SSoD is not applied at the role level.

~~~text
PERMIT change.approve IF
  actor authenticated
  AND activeMembership(actor, change.tenantId)
  AND hasPermission(actor, change.tenantId, change.approve)
  AND change.status == pending
  AND change.requestedBy != actor.id
  AND change content/hash/version matches exact version to approve
  AND actor not excluded by additional conflicts of interest

ELSE: do not approve.
~~~

**Never compare `displayName` or email instead of immutable IDs** to determine two independent people. When impersonation, delegation, or service accounts exist, check **real actor**, **effective subject**, delegator, and related constraints; otherwise an admin could act twice under two apparent identities.

### Maker–checker differs from independent auditor

The **checker/approver** may be Ha, responsible for authorizing the change to execute. The **auditor** is Lan, who afterward evaluates the evidence and control quality. All three may need separation: **maker – checker – auditor**.

A company might involve an auditor in approvals in special cases, but must then reassess **the independence of someone auditing an activity they approved**. Do not assume auditors should sign off on every admin operation.

## 6. Specific conflicts between admin and auditor

| Sensitive action | Risk if controlled by same actor | Recommended rule |
| --- | --- | --- |
| Changing security policy | Open permissions and legitimize via report | Admin deploys per independent approval, auditor only inspects evidence |
| Granting `auditor` role | Admin assumes auditor identity to hide actions | Separate role steward/approval, check SSoD |
| Granting `tenant_admin` role | Auditor grants self ability to alter audited system | Check conflicts on both direct and inherited roles |
| Deleting/editing audit logs | Cover up unauthorized operations | Grant no update/delete; store immutably and separate storage permissions |
| Changing audit retention | Shorten evidence retention window | Separate retention-change policy, independent review, audit |
| Changing system clock | Falsify timestamps or event ordering | Trusted time source, drift detection, restrict privileges |
| Altering log pipeline | Temporarily pause logging before sensitive actions | Separate deployment permissions, health/alerts, tamper controls |
| Self-approving changes | Neutralize two-person control | DSoD: requester differs from approver |
| Editing findings/reports after publication | Hide conclusions | Versioned/append-only publication, workflow-controlled edits |
| Impersonating auditor | Use investigation read access or fabricate findings | Scoped impersonation, real actor, audit, usually forbidden for admins |
| Administering audit KMS | Read/alter/forge event chain via technical privileges | Separate key/storage operators from audit readers, least privilege |

**Separating roles in the application database is insufficient** if the admin still holds direct credentials to run `DELETE FROM audit_events`, manage the entire log bucket, or rotate signing keys without independent control.

## 7. Separating permissions in both application **and** infrastructure

A realistic design spans multiple layers:

| Layer | Admin may need | Auditor may need | How to separate permissions? |
| --- | --- | --- | --- |
| Application API | Manage settings/tenant members in scope | Query audit events, create findings | Separate actions, tenant-scoped PEP |
| Identity/IAM | Propose ordinary role grants | Never self-grant admin/auditor | Independent role steward and sensitive-grant controls |
| Database | Edit necessary config tables | Read-only view of authorized logs | Never grant DB owner/superuser to these roles |
| Audit collector | Emit events or check pipeline health | Query verified evidence | Append-only ingestion, separate reader |
| Object storage | Operate app buckets | Read authorized logs | Retention lock/WORM as required, prevent admin deletion |
| KMS/key management | App keys in scope | Never automatically decrypt all secrets | Separate use/rotate/delete rights on audit and approval keys |
| Monitoring | Adjust certain operational alerts per policy | View alerts, verify findings | Audit every alert-rule change |
| Incident response | Limited break-glass during incidents | Independent post-incident review | TTL, monitoring, preserve evidence |

Not every technology offers strong immutability. **WORM/retention locks, object versioning, append-only APIs, and remote replication** each have distinct limitations and parameters. Design against the adversary's actual capabilities: application admin, database owner, cloud storage admin, or global root infrastructure admin.

### Why "admin has no Delete Log button" is not enough

If an admin has database superuser privileges or collector-configuration rights, they can:

1. Disable audit logging.
2. Execute unauthorized changes.
3. Delete or edit log rows.
4. Re-enable auditing and watch the UI as if nothing happened.

Therefore, the independence boundary must sit at **credentials and infrastructure privileges**, not just the UI. Mechanisms detecting logging gaps and verifying integrity must remain outside the unilateral control of the audited admin.

## 8. A trustworthy audit trail does not mean "nobody can commit fraud"

A useful audit trail should answer:

- **Who** made the request: real actor, effective subject if any?
- **What** was done: canonical action/permission, resource, tenant, fields?
- **Under which policy**: version, rule, effect, reason code?
- **Approved by whom**: change request, approver, expiration?
- **How it executed**: DB write succeeded, conflicted, or never ran?
- **Can evidence be altered**: who can append, read, change retention, delete?

### Event data model

~~~json
{
  "eventId": "evt-301",
  "requestId": "req-301",
  "actorId": "user-minh",
  "effectiveSubjectId": "user-minh",
  "action": "tenant.securitySetting.update",
  "resourceId": "C-1",
  "tenantId": "T-A",
  "policyId": "security-setting-update.v2",
  "decision": "Permit",
  "approvalId": "CR-18",
  "approvedBy": "user-ha",
  "executionOutcome": "Succeeded",
  "resourceVersionBefore": 4,
  "resourceVersionAfter": 5,
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

This event is an example. Never log tokens, passwords, private keys, or full secret values. When exact change proof is needed, log a **hash/digest of the canonicalized diff**, version, or pointer to a controlled change record; digests should not be treated as confidentiality protection for low-entropy content.

### Decision and execution outcome are different

~~~text
Authorization decision: Permit
Execution outcome:    Conflict (not committed)

Authorization decision: Deny
Execution outcome:    NotExecuted

Authorization decision: Permit
Execution outcome:    Succeeded
~~~

A log saying only "Permitted" **does not prove the change committed**. Auditors must cross-check execution outcomes, data versions, and event pipelines to evaluate evidence.

### Append-only, WORM, and hash chains

- **Append-only interface:** collector accepts appends, exposes no API to update/delete received events.
- **WORM/retention lock:** restricts modifying/deleting records during the retention window per storage capabilities, permissions, and configuration.
- **Hash chain/signatures:** help *detect* tampering or reordering of events if keys/verification anchors are managed independently.
- **Independent replication/anchoring:** push root hashes or replicas to a zone outside the audited admin's control.
- **Monitoring:** alert on disabled log ingestion, retention changes, sequence gaps, or clock skew.

**A hash chain alone does not prevent log deletion**: if an actor can edit the logs, root hash, and keys, they can rebuild a forged chain. Assurance depends on **separating admin privileges, keys, verification anchors, and storage mechanisms**.

## 9. Independent governance and auditing architecture

~~~mermaid
flowchart LR
    A["Tenant Admin"] -->|Change request| C["Admin API / PEP"]
    P["Independent Approver"] -->|Approve per scope| W["Change Workflow"]
    C --> D["PDP: RBAC + SoD + tenant + approval"]
    W --> D
    D -->|Final Permit| S["Config Service + DB"]
    S -->|Trusted events/outbox| I["Audit Ingestion Service"]
    I --> L["Protected Audit Store"]
    U["Auditor"] -->|audit.events.read| E["Audit Reader API / PEP"]
    E -->|Read-only scoped| L
    U -->|audit.finding.create| F["Separate Findings Store"]
    C -->|Denied attempt metadata| I
~~~

**Admin API** and **Audit Reader API** may run on the same platform, but must use **separate policies/actions and separate credentials/storage privileges**. Reviewers/auditors have no write path into original audit events. Finding records are **audit assessments**, leaving source events untouched.

### Sample request lifecycle

~~~mermaid
sequenceDiagram
    participant M as Minh / Admin
    participant E as Admin API / PEP
    participant I as Role + Approval PIP
    participant D as PDP
    participant B as Config DB
    participant L as Protected Audit
    participant U as Lan / Auditor
    M->>E: PATCH setting C-1 / CR-18
    E->>E: Authenticate actor + resolve tenant/resource
    E->>I: Active role, SoD, approval + version
    I-->>E: Verified data
    E->>D: subject/action/resource/context
    D-->>E: Permit / Deny / Indeterminate
    alt Final Permit
        E->>B: Transaction conditional update + outbox
        B-->>E: Commit or Conflict
        B-->>L: Audit ingestion/reconciliation
        E-->>M: Result
    else No Permit
        E-->>M: Do not execute
    end
    U->>L: Read-only via Audit PEP
    L-->>U: Scoped immutable events
~~~

The database → audit store arrow in the diagram represents a **designed pipeline**, not a claim that two systems commit atomically on their own. Address **event delivery, durability, retries, ordering, idempotency, and gap detection**. If policy requires durable audit evidence **before a change takes effect**, an asynchronous consumer without additional guarantees may be insufficient.

## 10. Policies for admin and auditor

A policy may define these action groups:

~~~text
tenant.settings.read
tenant.settings.update
membership.invite
membership.grantRole
change.approve
audit.events.read
audit.finding.create
audit.report.publish
privilegedRole.grant
audit.retention.change
~~~

### Admin modifying sensitive settings

~~~text
PERMIT tenant.settings.update IF
  authenticated(actor)
  AND activeMembership(actor, setting.tenantId)
  AND roleGrants(actor, setting.tenantId, tenant.settings.update)
  AND actor has no SoD conflict in applicable scope
  AND verifiedTenantContext == setting.tenantId
  AND approvedChange.tenantId == setting.tenantId
  AND approvedChange.resourceId == setting.id
  AND approvedChange.action == tenant.settings.update
  AND approvedChange.requestedBy == actor.id
  AND approvedChange.approvedBy != actor.id
  AND approver held valid authority at evaluation time
  AND approvedChange is still valid and matches proposed diff/version
  AND mandatory audit obligation is available

ELSE: do not update.
~~~

Not **every** setting requires two approvers: products can separate `normal setting` from `security-critical setting`. For sensitive actions, explicitly state the approval step and matching fields; never open a branch saying "admin has permission so skip approval."

### Auditor reading audit events

~~~text
PERMIT audit.events.read IF
  authenticated(actor)
  AND activeMembership(actor, auditRecord.tenantId)
  AND roleGrants(actor, auditRecord.tenantId, audit.events.read)
  AND actor has no applicable SoD conflict
  AND verifiedTenantContext == auditRecord.tenantId
  AND validAuditCase(actor, auditRecord.tenantId, scope)
  AND appropriate field-level projection applied

ELSE: do not disclose auditRecord.
~~~

An auditor may need to inspect audits across multiple tenants; that must be an **explicit scope in the assignment/case**, not "holding auditor role in one tenant reads every tenant." Audits can contain sensitive user, IP, and request data; apply masking, retention, and legitimate-purpose checks.

### Auditor creating findings

~~~text
PERMIT audit.finding.create IF
  authenticated(actor)
  AND validAuditCase(actor, tenant, scope)
  AND roleGrants(actor, tenant, audit.finding.create)
  AND immutableEventReference belongs to authorized scope
  AND source audit event is not modified

ELSE: do not create finding.
~~~

A finding is a **separate resource** with its own owner, state, and permissions (draft/published, comment, retract). Never edit the original event merely to "revise a conclusion."

### Granting roles

~~~text
PERMIT membership.grantRole IF
  authenticated(actor)
  AND roleGrants(actor, targetTenant, membership.grantRole)
  AND activeMembership(actor, targetTenant)
  AND targetUser valid in targetTenant
  AND requestedRole in grantableRoles(actor, targetTenant)
  AND new effective role combination does not violate SSoD
  AND no self-escalation or approval bypass
  AND step-up/independent approval satisfied if role is sensitive

ELSE: do not assign role.
~~~

**Permission to invoke `grantRole` does not mean permission to grant every role.** A normal `tenant_admin` may only grant `viewer` or `editor`; granting `auditor` or a new `tenant_admin` requires a role steward or independent approval.

## 11. Trusted attributes and data boundaries

| Attribute | Trusted source | Must not be inferred from |
| --- | --- | --- |
| `actor.id` | Verified authentication/session | JSON `userId`, impersonation headers |
| `roleAssignments` | Tenant IAM/PIP by scope and validity | `roles=["auditor"]` from client |
| `setting.tenantId` | Config DB/source of truth | Browser-supplied `tenantId` |
| `change.requestedBy` | Workflow service recorded at creation | Editable `submittedBy` field |
| `change.approvedBy` | Approval service after authenticating approver | "approved" checkbox or email header |
| `change.contentHash/version` | Diff canonically hashed/bound by workflow | New request content mismatching old approval |
| `auditCase.scope` | Case service/approved assignment | Arbitrary `caseId` |
| `SoD conflicts` | Role policy and effective assignments, including inherited roles | Comparing a single raw role string |
| `auditStoreHealth` | Trusted monitoring/ingestion service | `logging=true` from frontend |

If an actor has a valid impersonation session, evaluate both **real identity** and **represented identity**. Never use a user impersonating an independent auditor to perform audit checks on that actor's own actions.

## 12. Illustrative SQL schema for roles, SoD, and workflows

This is a simple PostgreSQL model. The tables do not include every audit, approval, or identity constraint of a production system.

~~~sql
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE roles (
    role_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    permission_id TEXT NOT NULL,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    status TEXT NOT NULL
      CHECK (status IN ('active', 'revoked')),
    granted_by TEXT NOT NULL,
    expires_at TIMESTAMPTZ,
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

CREATE TABLE sod_role_conflicts (
    role_a TEXT NOT NULL REFERENCES roles(role_id),
    role_b TEXT NOT NULL REFERENCES roles(role_id),
    scope_kind TEXT NOT NULL
      CHECK (scope_kind IN ('tenant', 'platform')),
    PRIMARY KEY (role_a, role_b, scope_kind),
    CHECK (role_a <> role_b)
);

CREATE TABLE change_requests (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    action_name TEXT NOT NULL,
    requested_by TEXT NOT NULL,
    proposed_content_hash TEXT NOT NULL,
    expected_resource_version BIGINT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('pending', 'approved', 'rejected', 'used')),
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 1,
    CHECK (approved_by IS NULL OR approved_by <> requested_by)
);
~~~

**Do not confuse schema with complete enforcement.**

- `sod_role_conflicts` describes conflicting pairs, **but does not automatically prevent** two assignment rows from coexisting. Check inside transactions serialized/locked by user–scope or use an appropriate safe constraint mechanism.
- A role may **inherit** another role's permissions; conflict tables must apply to the **effective** role/permission set, not only raw roles.
- `approved_by <> requested_by` is a DB guardrail, yet does not verify whether the approver has permissions, is still active, or is impersonating the requester.
- `proposed_content_hash` is only useful if computed under a canonical rule and bound to resource/tenant/action/version and trusted sources.
- Foreign keys, row-level security, and audits work alongside policies, never replacing them.

### Querying role/permission within a tenant

~~~sql
SELECT 1
FROM tenant_memberships AS m
JOIN tenant_role_assignments AS a
  ON a.user_id = m.user_id
 AND a.tenant_id = m.tenant_id
JOIN role_permissions AS rp
  ON rp.role_id = a.role_id
WHERE m.user_id = :authenticated_actor_id
  AND m.tenant_id = :verified_resource_tenant_id
  AND m.status = 'active'
  AND a.status = 'active'
  AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
  AND rp.permission_id = :canonical_action
LIMIT 1;
~~~

A returned row only confirms the actor holds the **action permission** in the tenant. `tenant.settings.update` still needs approval, resource version, static/dynamic SoD, and audit obligations.

### Checking conflicts before granting auditor

~~~sql
SELECT EXISTS (
  SELECT 1
  FROM tenant_role_assignments AS a
  WHERE a.user_id = :target_user_id
    AND a.tenant_id = :target_tenant_id
    AND a.status = 'active'
    AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
    AND a.role_id = 'tenant_admin'
) AS target_is_active_admin;
~~~

If `target_is_active_admin=true` and SSoD policy forbids admin+auditor in one tenant, **do not grant auditor**. However, this check must sit inside an **atomically serialized** process; if two grant requests run concurrently, both could see "no conflicting role yet" and both insert.

### Transaction pattern preventing concurrent role grants

~~~sql
BEGIN;

-- Acquire lock on the fixed membership record of target in tenant.
-- Both admin-grant and auditor-grant paths must lock this exact row.
SELECT 1
FROM tenant_memberships
WHERE user_id = :target_user_id
  AND tenant_id = :verified_target_tenant_id
  AND status = 'active'
FOR UPDATE;

-- Application verifies exactly 1 row was locked, then rechecks:
-- 1) actor has grant permission and role is in grantable set;
-- 2) target has no conflicting effective roles;
-- 3) all required approvals/step-up are valid.
-- Only then INSERT/UPDATE assignment and audit/outbox.

COMMIT;
~~~

**Important:** This is a **transaction skeleton**, lacking the `INSERT` or full conflict queries, and **does not guarantee SoD if other code paths skip the lock**. Every grant/revoke path for conflicting roles must share the mechanism, protect role hierarchy/group changes too, and handle appropriate isolation. Never grant clients permission to execute this SQL directly.

## 13. Separating audit read and write permissions at the data layer

Systems may use a dedicated audit event store. Illustrative PostgreSQL example:

~~~sql
CREATE TABLE audit_events (
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    actor_id TEXT NOT NULL,
    action_name TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    decision TEXT NOT NULL,
    execution_outcome TEXT NOT NULL,
    payload JSONB NOT NULL,
    PRIMARY KEY (tenant_id, event_id)
);

-- Merely one layer of application DB-permission defense.
REVOKE ALL ON audit_events FROM PUBLIC;

-- DB roles created and controlled by infrastructure;
-- reader and writer permissions must be separated from app permissions.
GRANT SELECT ON audit_events TO audit_reader_db_role;
GRANT INSERT ON audit_events TO audit_ingestion_db_role;
~~~

In real setups, inspect default schema privileges, sequences, functions, triggers, table ownership, and high-privilege roles. **A DB owner/superuser/BYPASSRLS or storage administrator can bypass simple GRANTs.** Thus, **practical independence** requires separating ownership of the database/audit storage and adding immutability/monitoring mechanisms outside the audited admin's control.

### Audit reader scoped by tenant and case

Read-only query example:

~~~sql
SELECT event_id, occurred_at, actor_id,
       action_name, resource_id,
       decision, execution_outcome
FROM audit_events
WHERE tenant_id = :verified_audit_case_tenant_id
  AND occurred_at >= :verified_case_from
  AND occurred_at < :verified_case_until
ORDER BY occurred_at, event_id
LIMIT :page_size;
~~~

This query is **insufficient** without verifying the auditor holds a valid case and masking fields in `payload` if needed. Clients must never choose tenant/time ranges outside case scope and use a broad `audit_reader_db_role` to extract data.

### RLS when needed

Row-Level Security can be applied to `audit_events`, provided you:

- Set tenant context from the verified server, never from unvalidated headers.
- Isolate connections/transactions so tenant context never leaks across pooled connections.
- Audit which database roles can bypass RLS.
- Never allow auditors to run arbitrary raw SQL or `SELECT` unmasked payloads via API.
- Confirm logs retained for legal/forensic audits are not lost when a user leaves a tenant.

RLS restricts rows, **but does not automatically guarantee integrity, non-repudiation, or infrastructure-wide SoD**.

## 14. TypeScript: admin–auditor and SoD decisions

The policy example below separates `tenant_admin`, `auditor`, and `change_approver`, without exposing `audit.events.update`. Actor, roles, and approvals are assumed verified by PIP.

~~~ts
type Role = "tenant_admin" | "auditor" | "change_approver" | "viewer";

type Action =
  | "tenant.settings.read"
  | "tenant.settings.update"
  | "audit.events.read"
  | "audit.finding.create"
  | "change.approve";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type Resource =
  | {
      kind: "tenant-setting";
      id: string;
      tenantId: string;
      version: number;
      sensitive: boolean;
    }
  | {
      kind: "audit-event";
      id: string;
      tenantId: string;
    }
  | {
      kind: "audit-finding";
      id: string;
      tenantId: string;
      auditEventId: string;
    }
  | {
      kind: "change-request";
      id: string;
      tenantId: string;
      requestedBy: string;
      status: "pending" | "approved" | "rejected" | "used";
    };

type VerifiedApproval = {
  id: string;
  tenantId: string;
  resourceId: string;
  requestedBy: string;
  approvedBy: string;
  approved: boolean;
  expectedResourceVersion: number;
  expiresAtMs: number;
  changeDigestMatches: boolean;
  approverWasAuthorized: boolean;
};

type Context = {
  activeTenantId: string;
  nowMs: number;
  stepUpVerified: boolean;
  auditCaseAuthorized: boolean;
  mandatoryAuditReady: boolean;
  approvedChange: VerifiedApproval | null;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_ACTIONS: Readonly<Record<Role, readonly Action[]>> = {
  tenant_admin: ["tenant.settings.read", "tenant.settings.update"],
  auditor: ["audit.events.read", "audit.finding.create"],
  change_approver: ["change.approve"],
  viewer: ["tenant.settings.read"]
};

function violatesStaticSoD(roles: readonly Role[]): boolean {
  return roles.includes("tenant_admin") && roles.includes("auditor");
}

function roleCanRequest(
  roles: readonly Role[],
  action: Action
): boolean {
  return roles.some(role =>
    ROLE_ACTIONS[role]?.includes(action) === true
  );
}

function decideAccess(input: {
  actor: Actor;
  action: string;
  resource: Resource;
  membership: Membership | null;
  context: Context;
}): Decision {
  const { actor, action, resource, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!membership || membership.userId !== actor.id ||
      membership.tenantId !== resource.tenantId ||
      membership.status !== "active" ||
      context.activeTenantId !== resource.tenantId) {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  // Example policy: forbid this role pair from coexisting in one tenant.
  if (violatesStaticSoD(membership.roles)) {
    return deny("CONFLICTING_ADMIN_AUDITOR_ROLES");
  }

  if (action !== "tenant.settings.read" &&
      action !== "tenant.settings.update" &&
      action !== "audit.events.read" &&
      action !== "audit.finding.create" &&
      action !== "change.approve") {
    return deny("NO_EXPLICIT_ALLOW_FOR_ACTION");
  }

  if (!roleCanRequest(membership.roles, action)) {
    return deny("MISSING_FUNCTION_PERMISSION");
  }

  if (action === "tenant.settings.read") {
    if (resource.kind !== "tenant-setting") return deny("WRONG_RESOURCE");
    return { effect: "Permit", ruleId: "tenant-setting-read.v1" };
  }

  if (action === "tenant.settings.update") {
    if (resource.kind !== "tenant-setting") return deny("WRONG_RESOURCE");
    if (!context.mandatoryAuditReady) return deny("AUDIT_UNAVAILABLE");
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");

    // Example policy: only sensitive settings require independent approval.
    if (resource.sensitive) {
      const a = context.approvedChange;
      if (!a || !a.approved || !a.approverWasAuthorized ||
          !a.changeDigestMatches ||
          a.tenantId !== resource.tenantId ||
          a.resourceId !== resource.id ||
          a.requestedBy !== actor.id ||
          a.approvedBy === actor.id ||
          a.expectedResourceVersion !== resource.version ||
          !Number.isSafeInteger(context.nowMs) ||
          !Number.isSafeInteger(a.expiresAtMs) ||
          a.expiresAtMs <= context.nowMs) {
        return deny("INDEPENDENT_APPROVAL_REQUIRED");
      }
    }
    return { effect: "Permit", ruleId: "tenant-setting-update.v1" };
  }

  if (action === "audit.events.read") {
    if (resource.kind !== "audit-event") return deny("WRONG_RESOURCE");
    if (!context.auditCaseAuthorized) {
      return deny("AUDIT_CASE_REQUIRED");
    }
    return { effect: "Permit", ruleId: "audit-event-read.v1" };
  }

  if (action === "audit.finding.create") {
    if (resource.kind !== "audit-finding") return deny("WRONG_RESOURCE");
    if (!context.auditCaseAuthorized) {
      return deny("AUDIT_CASE_REQUIRED");
    }
    return { effect: "Permit", ruleId: "audit-finding-create.v1" };
  }

  if (action === "change.approve") {
    if (resource.kind !== "change-request") return deny("WRONG_RESOURCE");
    if (resource.status !== "pending") return deny("NOT_PENDING");
    if (resource.requestedBy === actor.id) return deny("SELF_APPROVAL");
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");
    return { effect: "Permit", ruleId: "change-approve-independent.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Limitations that must be understood accurately:**

1. Roles in `membership.roles` are loaded from tenant IAM/PIP, **never from the client**. If role hierarchy/groups grant equivalent admin/auditor permissions, the adapter must evaluate conflicts on effective permissions.
2. `auditCaseAuthorized` must bind **exact actor + tenant + event/finding scope + expiration**, not be an arbitrary request boolean.
3. `mandatoryAuditReady` is a trusted signal of obligation readiness, **not proof that the audit has been durably written**. Handlers and pipelines must still complete audit logging before claiming success.
4. `approvedChange` must be verified from a trusted workflow, and `changeDigestMatches` must bind **exact diff, action, tenant, resource, and version**, never trusting client data.
5. The policy here expresses only a **tenant admin–auditor conflict pair**; platform-wide SoD, infrastructure permissions, delegation, acting roles, and just-in-time access must be checked separately.

### SoD is more than checking a role string

If Minh does not hold the `auditor` role yet holds `audit_db_owner` credentials or equivalent log-management permissions, `violatesStaticSoD` still returns `false`. That **does not mean Minh is independent from the auditor**. Check effective privileges across both identity and infrastructure systems, not merely an application role array.

## 15. TypeScript: preventing self-escalation when granting roles

This function is an **additional condition check** for the `membership.grantRole` action. It does not replace verifying that the actor holds grant permission in the tenant or the role-granting workflow.

~~~ts
type GrantRoleInput = {
  actorId: string;
  targetUserId: string;
  tenantId: string;
  requestedRole: Role;
  // Active roles after expanding hierarchy/groups.
  targetEffectiveRoles: readonly Role[];
  grantableRoles: readonly Role[];
  independentApprovalValid: boolean;
};

function canGrantRole(input: GrantRoleInput): boolean {
  // Sensitive roles must pass through steward + approval,
  // never letting ordinary admins self-grant/switch these roles.
  const sensitiveRole = input.requestedRole === "tenant_admin" ||
    input.requestedRole === "auditor" ||
    input.requestedRole === "change_approver";

  if (!input.grantableRoles.includes(input.requestedRole)) return false;
  if (input.actorId === input.targetUserId && sensitiveRole) return false;
  if (sensitiveRole && !input.independentApprovalValid) return false;

  const resultingRoles = [
    ...input.targetEffectiveRoles,
    input.requestedRole
  ];
  if (violatesStaticSoD(resultingRoles)) return false;

  return true;
}
~~~

**Never use this pure function alone at an endpoint.** For real requests, `tenantId`, target ID, grantable roles, existing roles, and approvals must be loaded from authoritative sources, and role assignments written inside a race-safe transaction. Check target membership, tenant scope, and role status too. If an admin can directly edit the role assignment table, every check on this API can be bypassed.

### Special case: transitioning from admin to auditor

Someone transitioning from admin to auditor must never do:

~~~text
INSERT auditor;
DELETE tenant_admin;   // Window in between has conflicting privileges.
~~~

The workflow must enforce **revoking the old role first or atomic replacement in a transaction**, invalidating privileged sessions/credentials and caches, checking conflicts after computing effective roles, and sometimes requiring a cooling-off period or another independent auditor for past admin actions.

## 16. Server-side PEP for sensitive configuration changes

The snippet below illustrates a handler with role/approval/SoD checks and commit-time re-verification.

~~~ts
async function updateSensitiveTenantSetting(
  request: Request,
  settingId: string
) {
  // auth, db, pip, audit, response: illustrative interfaces.
  const actor = await requireAuthenticatedActor(request);
  const tenantId = await resolveVerifiedTenantContext(actor, request);

  let setting: {
    id: string; tenantId: string; version: number;
    sensitive: boolean;
  } | null;
  let membership: Membership | null;
  let approval: VerifiedApproval | null;

  try {
    setting = await db.findSettingInTenant(settingId, tenantId);
    if (!setting) return notFound();
    membership = await pip.loadVerifiedMembership(actor.id, tenantId);
    // Change content is validated/normalized first.
    const change = await parseCanonicalSettingChange(request);
    approval = await pip.loadVerifiedApprovalForChange({
      actorId: actor.id,
      tenantId,
      settingId: setting.id,
      proposedChangeDigest: change.digest,
      expectedVersion: setting.version
    });

    const nowMs = Date.now();
    const ctx: Context = {
      activeTenantId: tenantId,
      nowMs,
      stepUpVerified: actor.stepUpVerified,
      auditCaseAuthorized: false,
      mandatoryAuditReady: await audit.isMandatorySinkReady(),
      approvedChange: approval
    };

    const decision = decideAccess({
      actor: { id: actor.id, authenticated: true },
      action: "tenant.settings.update",
      resource: {
        kind: "tenant-setting",
        ...setting
      },
      membership,
      context: ctx
    });

    if (decision.effect !== "Permit") {
      await audit.recordDeniedAttemptBestEffort({
        actorId: actor.id, tenantId,
        action: "tenant.settings.update",
        resourceId: setting.id
      });
      return forbidden();
    }

    return await db.transaction(async tx => {
      // Once transaction starts, lock and reload membership,
      // approval, setting version, and SoD conflicts.
      const fresh = await tx.loadAndLockAuthorizationFacts({
        actorId: actor.id,
        tenantId,
        settingId
      });

      const freshDecision = decideAccess({
        actor: { id: actor.id, authenticated: true },
        action: "tenant.settings.update",
        resource: fresh.setting,
        membership: fresh.membership,
        context: {
          ...ctx,
          nowMs: Date.now(),
          approvedChange: fresh.approval
        }
      });
      if (freshDecision.effect !== "Permit") {
        return forbidden();
      }

      const updated = await tx.updateSettingConditionally({
        settingId,
        tenantId,
        expectedVersion: fresh.setting.version,
        canonicalChange: change
      });
      if (!updated) return conflict();

      await tx.markApprovalUsed(fresh.approval.id);
      await tx.appendProtectedOutbox({
        eventType: "tenant.setting.updated",
        actorId: actor.id,
        tenantId,
        settingId,
        approvalId: fresh.approval.id,
        resourceVersionAfter: updated.version
      });
      return ok({ id: settingId, version: updated.version });
    });
  } catch {
    // Policy/PIP/DB errors never turn into Permit.
    return serviceUnavailable();
  }
}
~~~

This is **structured TypeScript pseudocode**, not an off-the-shelf library. Production implementations must ensure:

- `loadAndLockAuthorizationFacts` uses locking/isolation compatible with all mutations on settings, assignments, and related approvals.
- `updateSettingConditionally` binds **tenant, resource, version, action, and valid approval** per contract, not just `WHERE id=?`.
- `markApprovalUsed` and the update must be **atomic** so one approval cannot be reused for two changes.
- `appendProtectedOutbox` is only the starting step: the pipeline needs delivery/retry/independent durable audit matching defined obligations and guarantees.
- If a failure occurs after commit but before sending the HTTP response, do not infer from HTTP `503` that nothing changed; idempotency/reconciliation is required.
- Never let exception text leak credentials, sensitive setting content, or secret diffs into responses.

**Timing question:** if `change.approvedBy` has their permission revoked after approving but before commit, policy must decide whether historical approvals remain valid or require approver re-verification. Make that rule explicit rather than letting the handler use any old approval by default.

## 17. TOCTOU, concurrency, and approval reuse

### Race 1 — Two people grant roles simultaneously

~~~text
T1: Request A tries to grant tenant_admin to Minh.
T2: Request B tries to grant auditor to Minh.
T3: A and B both check: Minh has no conflicting role yet.
T4: A inserts admin, B inserts auditor.
=> SSoD violation unless serialized by user/tenant.
~~~

Mitigation: shared transaction lock or safe constraint/procedure, rechecking **effective roles** before commit. If using JIT activation, check currently active session roles even when assignments are stored as "eligible."

### Race 2 — Approving change A yet executing change B

~~~text
ApprovedChange CR-18:
  setting C-1, tenant T-A, version 4,
  changeDigest = hash("MFA required = true")

Admin request submits:
  setting C-1, version 4,
  changeDigest = hash("MFA required = false")
~~~

Never Permit solely because `CR-18.status=approved`. Approvals must **bind to content, resource, action, tenant, and version**. A consumed or expired approval must never be reused arbitrarily.

### Race 3 — Admin switches roles after auditor starts viewing

If Lan is reading audits under a valid case and her auditor membership is revoked, pagination/streaming APIs must not keep honoring an infinite Permit. Define freshness policies, token scopes, cursor TTLs, and re-evaluation points. Cached results for an auditor must never be served to a viewer.

### Race 4 — Creating a log with no matching transaction

An audit service might record "change succeeded" before the database commits. If the DB rolls back, the log is false. Distinguish `Attempted`, `Authorized`, `Committed`, and `RolledBack`, and design transaction/outbox/consumer reconciliation. Audit evidence strength depends on accurately reflecting these states.

## 18. Two-person approval workflow (*four-eyes principle*)

For security-critical actions, a typical flow is:

1. **Maker/admin** states the request and diff.
2. System verifies the maker holds propose permission in the tenant.
3. **Independent checker** inspects content, scope, limits, and approves.
4. Approval is bound to **resource/action/tenant/diff/version/expiry**.
5. **Executor/admin API** rechecks permissions and consumes the approval once.
6. Change is committed with reliable audit/outbox.
7. **Auditor** inspects logs and creates findings/reports afterward if discrepancies exist.

### Who counts as "another person"?

Do not compare only two user IDs shown in the UI:

- Forbid actors from self-approving via aliases, service accounts, or impersonation if SoD rules treat them as the same controlling subject.
- Check that the approver has no business conflict of interest if policy requires.
- Record real actor, effective subject, account origin, and delegation mechanism.
- For delegated approvals, policy must specify how conflicts between delegator and delegatee are handled.

### Reviewers must not alter evidence either

A checker may Approve/Reject a change request, but must not edit maker-submitted content **after approval** without creating a new version. If a checker wants to tweak the diff, the workflow should return to the maker or open a new proposal version.

## 19. Break-glass and operating under staffing shortages

During a severe incident, policy may let an admin use **break-glass** to adjust settings when regular approvers are unavailable. This is an **explicit exception workflow**, not a permanent way to skip SoD.

Controlled break-glass should include:

| Control | Example |
| --- | --- |
| Eligibility | Only qualified on-call personnel |
| Authentication | Strong step-up, separate JIT credential/session |
| Scope | Only actions/resources/tenants needed for incident recovery |
| Time-bound | Fast automatic expiry, never retaining broad roles indefinitely |
| Justification | Incident ID and specific reason |
| Monitoring | Independent alert on activation and on execution |
| Evidence | Independent audit pipeline; source logs never disabled or edited |
| Review | Post-incident review by auditor or uninvolved reviewer |
| Revocation | Disable emergency privileges, revoke tokens/caches, re-verify settings |

**Never force an auditor to modify the system just to fill an admin gap.** In small organizations, separation can be achieved via external reviewers, waiting periods, JIT privileges, and post-incident audits, while explicitly documenting residual risk. A scenario where one person holds all cloud root credentials and audit locks cannot be solved purely through application-level roles.

## 20. Tenant isolation and audit scope

One user may be:

- Admin of `T-A`.
- Auditor of `T-B`.
- Viewer in a third tenant.

Policies must check each assignment and **the resource's real tenant**. An auditor of `T-B` gains no permission to read `T-A` logs; an admin of `T-A` cannot switch tenant context to `T-B` to modify settings.

### Platform auditor case

A platform-level auditor may be assigned to audit a group of tenants, yet still requires **engagement/case scope**, time range, event types, and sensitive-data permissions. Never use a rule "role auditor ⇒ SELECT all audit logs system-wide" in a multi-tenant platform.

### Audit resources involving subjects from another tenant

An event may record a cross-tenant sharing action. When an audit event involves `sourceTenantId=T-A` and `recipientTenantId=T-B`, the system must define:

- Who may read which parts of the event?
- Which tenant owns the event?
- Which actor/recipient fields need masking?
- Should separate audit records be generated for each tenant?

Never take either tenant ID from the request body to expose the entire event. Scope policies and field-level projections are required.

## 21. Independent auditors must also be controlled

Separation of permissions does not exempt auditors from security controls:

- Auditors may see IPs, user IDs, resource names, anomalies, and personal data in logs.
- Audit cases require approved purpose, scope, and time range.
- Exporting audit events should be a dedicated action with row and field limits.
- Auditors must not alter original audit events, while creating findings/reports needs anti-spam, anti-tampering, and publishing workflows.
- Auditors should never view private keys, tokens, passwords, or secret payloads simply because they are auditing.
- Investigation data needs retention, audit-of-audit access, download checks, and sharing controls.

**Auditing the auditor:** an auditor's queries against sensitive data must themselves emit events to a trusted channel, enabling other authorized personnel to detect out-of-scope access.

## 22. Admin–Auditor SoD test matrix

Assume:

- Minh is an active `tenant_admin` in `T-A`.
- Lan is an active `auditor` in `T-A`, with case `AC-10`.
- Ha is an active `change_approver` in `T-A`.
- Phuc is an active `tenant_admin` in `T-B`.
- Setting `C-1` belongs to `T-A`, `sensitive=true`, version 4.
- CR-18 was created by Minh, approved by Ha, matches action/resource/tenant/diff/version, and is unexpired.
- Event `EV-11` belongs to `T-A`; event `EV-21` belongs to `T-B`.

| Request / scenario | Expected | Reason |
| --- | --- | --- |
| Minh updates `C-1` with valid CR-18, step-up, and audit ready | **Permit** | Admin, independent approval, right scope |
| Minh updates `C-1` without approval | **Deny** | Sensitive change needs checker |
| Minh self-approves CR-18 | **Deny** | Dynamic SoD forbids self-approval |
| Minh changes diff while keeping CR-18 | **Deny** | Approval does not match content |
| Minh uses approval meant for resource `C-2` | **Deny** | Approval targets wrong resource |
| Minh uses expired/already-used approval | **Deny** | Do not reuse old certificates |
| Minh uses admin role to call `audit.events.read` | **Deny** unless separately permitted | Admin does not imply auditor permission |
| Minh calls `audit.events.delete` | **Deny / no endpoint** | No explicit allow |
| Lan reads `EV-11` under case `AC-10` | **Permit** | Auditor holds valid case and scope |
| Lan reads `EV-11` after case expires | **Deny** | Lacks valid context |
| Lan updates `C-1` | **Deny** | Auditor lacks admin permission |
| Lan alters `EV-11` or changes actor in log | **Deny** | Raw evidence must not be altered |
| Lan creates a finding citing valid `EV-11` | **Permit** | Finding is a separate resource |
| Lan reads `EV-21` belonging to `T-B` | **Deny** | Different tenant/case scope |
| Phuc updates `C-1` using `T-B` admin role | **Deny** | Roles do not cross tenants |
| Assign additional auditor role to Minh in `T-A` | **Deny** | Static SoD conflict |
| Minh holds auditor in `T-B` yet controls `T-B` log infra | **Needs extra control** | Cross-scope independence not guaranteed by app roles |
| Mandatory audit pipeline is down | **Do not commit sensitive action** per policy | Obligation unmet |
| Admin role revoked between PDP and commit | **Do not commit against policy** | Transaction/freshness |
| Two concurrent requests grant admin and auditor to new user | **Do not leave both active** | Atomic/serialized grant |
| Admin impersonates auditor to view case | **Deny** without explicit valid delegation | Real actor remains bound by SoD |
| Valid break-glass for incident | Per exception policy, **independent audit** | Never turn exception into wildcard admin |

### Unit tests with `node:test`

Assume types, `decideAccess`, and `canGrantRole` from sections 14–15 are properly imported:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;
const actor: Actor = { id: "minh", authenticated: true };
const admin: Membership = {
  userId: "minh", tenantId: "T-A",
  status: "active", roles: ["tenant_admin"]
};
const setting: Resource = {
  kind: "tenant-setting", id: "C-1",
  tenantId: "T-A", version: 4, sensitive: true
};
const approval: VerifiedApproval = {
  id: "CR-18", tenantId: "T-A", resourceId: "C-1",
  requestedBy: "minh", approvedBy: "ha",
  approved: true, expectedResourceVersion: 4,
  expiresAtMs: now + 50_000,
  changeDigestMatches: true,
  approverWasAuthorized: true
};
const context: Context = {
  activeTenantId: "T-A", nowMs: now,
  stepUpVerified: true, auditCaseAuthorized: false,
  mandatoryAuditReady: true, approvedChange: approval
};

function effect(input: {
  actor?: Actor;
  action?: string;
  resource?: Resource;
  membership?: Membership | null;
  context?: Context;
} = {}): Decision["effect"] {
  return decideAccess({
    actor: input.actor ?? actor,
    action: input.action ?? "tenant.settings.update",
    resource: input.resource ?? setting,
    membership: input.membership === undefined
      ? admin : input.membership,
    context: input.context ?? context
  }).effect;
}

test("admin requires independent approval to update sensitive setting", () => {
  assert.equal(effect(), "Permit");
  assert.equal(effect({
    context: { ...context, approvedChange: null }
  }), "Deny");
});

test("cannot self-approve, use wrong version, or wrong diff", () => {
  for (const bad of [
    { ...approval, approvedBy: "minh" },
    { ...approval, expectedResourceVersion: 3 },
    { ...approval, changeDigestMatches: false },
    { ...approval, expiresAtMs: now - 1 }
  ]) {
    assert.equal(effect({
      context: { ...context, approvedChange: bad }
    }), "Deny");
  }
});

test("admin cannot invoke audit reader functions", () => {
  const ev: Resource = {
    kind: "audit-event", id: "EV-11", tenantId: "T-A"
  };
  assert.equal(effect({
    action: "audit.events.read", resource: ev
  }), "Deny");
  assert.equal(effect({
    action: "audit.events.delete", resource: ev
  }), "Deny");
});

test("auditor with case can view logs, cannot update settings", () => {
  const auditor: Actor = { id: "lan", authenticated: true };
  const auditorMembership: Membership = {
    userId: "lan", tenantId: "T-A",
    status: "active", roles: ["auditor"]
  };
  const ev: Resource = {
    kind: "audit-event", id: "EV-11", tenantId: "T-A"
  };
  assert.equal(effect({
    actor: auditor,
    action: "audit.events.read",
    resource: ev,
    membership: auditorMembership,
    context: { ...context, auditCaseAuthorized: true }
  }), "Permit");
  assert.equal(effect({
    actor: auditor,
    action: "tenant.settings.update",
    resource: setting,
    membership: auditorMembership
  }), "Deny");
});

test("cannot hold admin and auditor simultaneously in same tenant", () => {
  assert.equal(effect({
    membership: { ...admin, roles: ["tenant_admin", "auditor"] }
  }), "Deny");
  assert.equal(canGrantRole({
    actorId: "steward", targetUserId: "minh", tenantId: "T-A",
    requestedRole: "auditor",
    targetEffectiveRoles: ["tenant_admin"],
    grantableRoles: ["auditor"],
    independentApprovalValid: true
  }), false);
});

test("T-A auditor cannot read T-B events", () => {
  assert.equal(effect({
    actor: { id: "lan", authenticated: true },
    action: "audit.events.read",
    resource: {
      kind: "audit-event", id: "EV-21", tenantId: "T-B"
    },
    membership: {
      userId: "lan", tenantId: "T-A",
      status: "active", roles: ["auditor"]
    },
    context: { ...context, auditCaseAuthorized: true }
  }), "Deny");
});

test("unavailable audit obligation => do not update", () => {
  assert.equal(effect({
    context: { ...context, mandatoryAuditReady: false }
  }), "Deny");
});

test("approver cannot self-approve change they proposed", () => {
  const approver: Actor = { id: "ha", authenticated: true };
  const change: Resource = {
    kind: "change-request", id: "CR-18", tenantId: "T-A",
    requestedBy: "ha", status: "pending"
  };
  const membership: Membership = {
    userId: "ha", tenantId: "T-A",
    status: "active", roles: ["change_approver"]
  };
  assert.equal(effect({
    actor: approver,
    action: "change.approve",
    resource: change,
    membership
  }), "Deny");
});
~~~

Unit tests only verify **the policy function against assumed-verified inputs**. They do not prove tokens cannot be forged, database grants cannot be bypassed, audit stores are genuinely immutable, or transactions handle concurrency properly. Test across real entry points and infrastructure.

## 23. Integration testing and fault injection

| Scenario | Mandatory observation |
| --- | --- |
| Admin calls `audit.events.update/delete` API directly | No API Permit and original event unchanged |
| Auditor modifies security settings | No update, no "Succeeded" event emitted |
| Admin sends `roles=["auditor"]` in body | Server ignores/rejects self-declared role |
| Admin grants auditor to self | No active assignment created |
| Two admin/auditor grant flows run concurrently | No conflicting role pair exists after commit |
| Role inheritance/groups create indirect admin rights | SoD still detects effective permissions |
| Other-tenant auditor queries `T-A` audit records | Returns no unauthorized content, counts, or metadata |
| Admin alters setting differing from approved diff | Does not commit |
| Approval used twice in parallel | At most one valid execution per workflow |
| Requester and approver are same actor via impersonation | No self-approval via aliases/effective subject |
| PDP/PIP/approval service timeout | Never defaults to Permit, zero side effects |
| Mandatory audit sink unavailable | Action blocked per policy and monitoring alerted |
| DB transaction rolls back after Permit | Audit distinguishes Permit/Conflict from Succeeded |
| Cache holds old role/approval after revocation | Never reused past freshness/scope |
| Admin with DB infra access tries deleting audit | Independent mechanism detects/blocks per chosen threat model |
| Break-glass after TTL expires | Emergency privileges no longer usable |
| Admin changes retention rule then deletes logs | Retention change needs separate policy/approval/immutable evidence |
| Auditor exports logs containing sensitive data | Exact field/time/tenant/case scope enforced |

### Test "no side effects", not just HTTP status

After a request is rejected, verify:

~~~text
HTTP:              No unauthorized fields or resources returned.
Config DB:         No change to setting, version, or permissions.
IAM/Role DB:       No conflicting assignment generated.
Approval DB:       No approval consumed or forged.
Audit source:      Original events untouched/undeleted.
Outbox/Queue:      No fake "Succeeded" event emitted.
Storage/KMS:       No unauthorized retention reduction or key change.
Finding store:     No fake report created by unauthorized actor.
~~~

Testing only HTTP `403` is insufficient: a handler might update the database or trigger a webhook before returning an error.

### Controlled race-condition test

~~~text
1. Create CR-18 and setting C-1 version 4.
2. Minh's R1 evaluates -> Permit.
3. Pause R1 at barrier before UPDATE.
4. R2 revokes admin role or revokes approval, commits.
5. Resume R1.
6. Verify R1 does not commit against policy or within defined
   consistency/revocation contract.
7. Cross-check audit decision, execution outcome, and version.
~~~

If policy requires revocations to take effect immediately at commit, appropriate locking/isolation or version checks on assignments/approvals are required. Simply loading roles before the transaction and trusting them indefinitely is insufficient.

## 24. Case study: security settings and audit reports

A SaaS system has:

~~~text
Tenant T-A:
  Minh: tenant_admin
  Lan: auditor
  Ha: change_approver
  Phuc: viewer

Tenant T-B:
  Binh: tenant_admin
  Hoa: auditor

Resources:
  T-A: security setting S-1, audit EV-101, change CR-18
  T-B: security setting S-9, audit EV-901
~~~

Minh wants to disable the step-up authentication requirement for `T-A`'s export function. CR-18 proposes changing `requireStepUp=true` to `false`, targeting `S-1` version 7. Ha is authorized to review CR-18. Lan has an audit case assessing export-policy changes. Minh also has permissions to deploy application code, **but cannot directly modify audit storage**.

### Questions

1. Why shouldn't Minh self-approve CR-18, even as tenant admin?
2. As auditor, should Lan directly update `S-1` to "fix" the dangerous configuration?
3. If Minh is additionally granted auditor in `T-A` via the `grantRole` API, how should the system respond?
4. If Minh is auditor in `T-B` while holding cloud credentials capable of deleting `T-B`'s audit logs, do application roles suffice to prove independence?
5. If Ha approved version 7 yet `S-1` moved to version 8, may the deployment request still use CR-18?
6. If Minh changes the diff after Ha approved, which check catches it?
7. If the audit pipeline fails after PDP Permit but before commit, what must policy do?
8. If during an incident Ha is unavailable to approve, how should break-glass be bounded?
9. When Lan views `T-A` audits, why are case/field authorization and auditing of log views still needed?
10. How do you test that two concurrent role-grant requests cannot create an admin+auditor conflict?

### Solution hints

1. **Dynamic SoD:** maker must not act as checker, reducing risk of altering policies and legitimizing the action.
2. **Not via auditor rights.** Lan can issue a finding, recommend remediation, or route a request to admin/incident workflows; never use audit permissions to bypass change policy.
3. **Deny under static SoD** when both roles would be active in the same scope; role transitions must revoke the old role and corresponding sessions.
4. **No.** Actual cloud/storage permissions break independence; separate infrastructure privileges, keys, and log stores.
5. **Not automatically.** Approvals must match expected version or be re-evaluated per policy.
6. The canonical hash/digest of the diff bound to resource/action/tenant/version will mismatch; PDP/PEP denies.
7. If durable auditing is a mandatory obligation, **do not commit when unmet**, log an error state, and apply retry/reconciliation mechanisms.
8. JIT permissions, incident purpose, short TTL, step-up, monitoring outside admin control, and independent post-review.
9. Audits contain sensitive data; auditors may only view authorized tenant/case/time range and fields, and reading audits must also be traceable.
10. Use shared transaction/locking, check conflicts after computing effective roles, run concurrency tests, and verify DB state post-commit.

### Design practice

Design an endpoint `POST /tenants/:tenantId/privileged-roles/grant` meeting these requirements:

- Only a role steward authorized in the tenant may propose granting a sensitive role.
- Target membership must be active; role must be in the grantable catalog.
- `tenant_admin` and `auditor` cannot both be active in the same tenant.
- No self-granting of sensitive roles.
- Independent approval must bind to recipient, tenant, role, and time.
- Record audit and revoke/invalidate role caches upon change.

Write at least ten negative tests, including client-declared roles, cross-tenant, two concurrent requests, reused approval, suspended target, conflicting inherited role, PDP timeout, audit sink failure, stale token, and impersonation.

## 25. Admin–auditor separation implementation checklist

- [ ] Define admin, auditor, independent approver, and role steward duties per business needs.
- [ ] Separate permissions for system config, role management, viewing audits, creating findings, changing retention, and writing raw audits.
- [ ] Distinguish static SoD (conflicting roles) from dynamic SoD (conflicting steps within a transaction).
- [ ] Define conflict scope across tenant, organization, and platform; account for real infrastructure privileges.
- [ ] Include role hierarchy, groups, and JIT activation in **effective permissions**.
- [ ] Give admins no path to modify/delete raw audit events; auditors read via controlled views/APIs.
- [ ] Give audit ingestion dedicated identities/credentials; keep storage, keys, and retention outside audited admins' unilateral control.
- [ ] Configure hash chains/WORM/retention/independent replication per threat model and verify integrity.
- [ ] Enforce explicit maker–checker on sensitive changes, binding approvals to diff, action, resource, tenant, and version.
- [ ] Prevent proposers from self-approving via aliases, impersonation, or delegation against policy.
- [ ] Make role grants a dedicated action checking `grantableRoles`, self-escalation, and static SoD.
- [ ] Use transactions in role-grant APIs preventing concurrent grants from forming conflicting pairs.
- [ ] Enforce PEP policies on the server, never relying on hidden UI buttons or client-supplied roles in the body.
- [ ] Source resource tenants and audit cases from trusted stores, never trusting URLs/headers as permission proof.
- [ ] Block auditors from reading other tenants' logs or sensitive fields outside their case/permissions.
- [ ] Independently audit auditors' access to logs.
- [ ] Without Permit, satisfied audit obligations, or healthy PDP/PIP, **do not execute**.
- [ ] Implement transaction/outbox/ingestion ensuring logs accurately reflect decisions and executions.
- [ ] Maintain revocation/cache invalidation/TTL mechanisms when roles, approvers, cases, or policies change.
- [ ] Bound break-glass with reason, TTL, limits, monitoring, and independent post-review.
- [ ] Test static/dynamic SoD, cross-tenant, role hierarchy, approval reuse, concurrent grants, and TOCTOU.
- [ ] Inspect DB, queues, logs, caches, storage, and audit outcomes, not just HTTP status.
- [ ] Never log tokens/secrets or leak unauthorized audit information in responses.

## 26. Key takeaways

**Admins and auditors must be separated so operators do not simultaneously hold unilateral control over the evidence of their own actions.** Admins may change configurations within granted permissions and approvals; auditors may inspect evidence and file findings **but must never alter/delete raw audit events or modify the system solely using the auditor role**. Static SoD forbids conflicting role combinations; dynamic SoD prevents self-approval or controlling conflicting steps within one transaction. To yield Permit, the system must evaluate **subject – action – resource – context**, tenant, effective permissions, approvals, SoD, and obligations at the **server-side PEP**. Independence is truly meaningful only when **audit storage, IAM, credentials, keys, and infrastructure privileges** are also separated, verifiable, and monitored. Without a valid final Permit or trusted evidence, the system must **deny by default / fail closed**, backed by tests ensuring **no conflicting roles, altered audit records, or unauthorized side effects**.
