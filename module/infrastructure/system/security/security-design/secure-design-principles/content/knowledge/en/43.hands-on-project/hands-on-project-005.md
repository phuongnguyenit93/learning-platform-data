# Designing a Least Privilege Matrix — Comprehensive Hands-On Lab

## 1. Objectives, Scope, and Deliverables

A **least privilege matrix** is a tool for mapping **which subject may perform which action on which resource, under what conditions, and for how long**. A matrix is not merely a list of roles with "yes/no" checkmarks. A trustworthy design must capture the permission source, tenant scope, business conditions, enforcement point, test evidence, and failure handling.

This lesson belongs to the **Comprehensive Hands-On Lab** chapter of module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. The module scope covers applying **least privilege, secure defaults, defense in depth, and fail-safe error handling**, identifying trust boundaries, reducing the attack surface, and evaluating architectural decisions prior to implementation.

In this hands-on project, learners act as a **security design reviewer** for a multi-tenant SaaS platform. The task is to turn business requirements into a verifiable permission matrix, and then use that matrix to uncover excess privileges, privilege-escalation paths, and cross-tenant access bugs before implementation.

By the end of the lab, learners should produce:

1. **Subject and asset inventory:** users, workloads, jobs, CI/CD, operators; resources and sensitivity levels.
2. **Trust boundary and data flow diagram:** who calls whom, which identity is used, and where side effects occur.
3. **Permission/action catalog:** concrete action names, avoiding ambiguity among `read`, `export`, `approve`, and `admin`.
4. **Least privilege matrix:** principal–action–resource–tenant–context–time–effect, with owners and enforcement points.
5. **Illustrative policies:** how the matrix translates into controls at the API, domain, database, storage, and worker layers.
6. **Allow/deny and fault-injection test suite:** verifying unauthorized behavior is blocked without breaking legitimate tasks.
7. **Findings and release-gate report:** excess privileges, approved exceptions, accountable owners, and closure evidence.

> **Technical goal:** Prove that a subject can complete its exact approved job yet cannot use the same credentials, endpoints, events, or operational paths to exceed its authority.

No production code execution, real cloud accounts, or real secrets are needed. All service names, data, permissions, and code snippets in this lesson are **training models** to be adapted to real systems, policy engines, and providers.

## 2. Project Context: Multi-Tenant Invoicing SaaS

The hypothetical product is **LedgerFlow**, serving independent companies as separate tenants:

- **Tenant Alpha:** commercial company with finance staff and approvers.
- **Tenant Beta:** a separate company that must never receive Alpha's private data without a valid grant.
- **Accounting partner:** occasionally shared a set of reports by Alpha and allowed only to read summaries.
- **Operations support team:** allowed to view only data needed for an approved, time-bounded ticket.

Business functions:

1. View invoice lists and details.
2. Create, edit drafts, and submit invoices for approval.
3. Approve invoices and request refunds within authority.
4. Export reports spanning multiple invoices.
5. Share summary views with partners in a controlled manner.
6. Run background queue jobs, storing exported files in object storage.
7. Deploy/roll back services via CI/CD; resolve incidents using emergency privileges.

The system consists of Gateway, Invoice API, Authorization Service (PDP), Tenant/Membership Store, Export Worker, Database, Object Storage, Queue, Secret Manager, and CI/CD.

### 2.1. Why Is This a Security Problem?

Suppose Invoice API only checks the `finance` role before allowing `GET /invoices/{id}`. An Alpha user could swap the URL ID to a Beta invoice ID. If the domain service fails to verify **resource tenant** and ownership, a "valid-role" request still leaks Beta data. Similarly, Export Worker has an account able to read all invoices; if it trusts a list of IDs from a queue message, a client can abuse the worker's privileges to export another tenant's data (**confused deputy**).

A matrix like:

| Role | Read | Write | Admin |
| --- | --- | --- | --- |
| Finance | ✅ | ✅ | ❌ |

is insufficient for review. `Read`/`Write` columns are too vague; the matrix fails to specify **which invoices, which tenant, which state, how permissions are granted, and how they are tested**.

### 2.2. Project Security Invariants

The following invariants must hold even during timeouts, retries, stale policy caches, version changes, or queue redeliveries:

1. **Tenant isolation:** No Alpha actor may read/modify/export Beta invoices without a verified, properly scoped grant.
2. **Approval integrity:** The creator or editor of an invoice must not self-approve when the workflow requires an independent approver.
3. **Server-owned attributes:** Clients must never set `tenant_id`, `approved_by`, `payment_recipient`, or `refund_status` via body/headers.
4. **No implicit delegation:** Workload identity must not turn Export Worker's privileges into permission for any user to export all data.
5. **Minimal fields:** Permission to read summaries must not grant access to source vouchers or sensitive payment details.
6. **Time-bounded privilege:** Support/JIT grants and external shares have expiry, scope, and revocation.
7. **Fail securely:** Lacking a trusted decision never means `allow`; PDP/membership errors must never widen permissions.
8. **No unauthorized side effects:** A denied request must never write DB rows, issue grants, emit events, create files, or call providers improperly.

## 3. Distinguishing Role, Permission, Privilege, and Effective Access

A **role** groups permissions for a job function; a **permission** is an allowed operation capability; a **privilege** emphasizes effective authority capable of acting on resources; **effective permissions** are the net result after combining all grant sources and constraints.

| Concept | Example | What reviewers must verify |
| --- | --- | --- |
| Principal | User `alice`, workload `export-worker` | Does it have an authenticated identity? |
| Role | `invoice_editor` | What actual permissions does the role contain? |
| Action | `invoice.update_draft` | What effect does it cause, and where is it checked? |
| Resource | Invoice `inv-a-07` | Which source supplies owner and tenant? |
| Attribute | `state=DRAFT`, `risk_score=LOW` | Is it authoritative and tamper-resistant? |
| Grant | Partner reads `report-a-2026q4` | Issuer, recipient, scope, expiry, and revocation? |
| Policy | Allow if actor belongs to tenant and is editor | Default deny and deny-precedence per engine? |
| Enforcement | Domain service, DB RLS, storage IAM | Are there any enforcement bypass paths? |
| Effective access | User can `invoice.export` via an inherited role | Are there unintended inherited/delegated rights? |

**RBAC** suits general job-function permission assignment. **ABAC** adds attribute conditions like tenant, state, classification, and expiry. **ReBAC** uses relationships like owner/member/shared-with. Real systems often combine all three. The matrix must capture effective conditions, not just mechanism labels.

### 3.1. Defining Multi-Dimensional Decisions

A design record can be expressed as:

\[
\mathrm{Decision}(s,a,r,c,t) \in
\{\mathrm{ALLOW},\mathrm{DENY},\mathrm{INDETERMINATE}\}
\]

Where:

- **s (subject):** verified human or workload principal.
- **a (action):** explicitly named business operation.
- **r (resource):** concrete object or bounded object set.
- **c (context):** tenant, relationships, state, purpose, device/workload, policy version.
- **t (time):** lifetime of token, grant, ticket, or request.

For sensitive operations, `INDETERMINATE` caused by missing metadata, PDP errors, or unverified identity **must never be treated as ALLOW**. Degraded behavior may be explicitly defined for public data, never for private permissions.

### 3.2. When Is a Privilege "Least"?

A grant is justified when you can answer:

1. **Who** needs it? Can a separate identity be used instead of a shared admin?
2. **Why** is it needed? Which use case and business owner approved it?
3. **Which action** is needed? Read/list/download/export/approve are distinct actions.
4. **Which resources** are affected? Tenant, invoice ID, prefix, schema, key.
5. **Which conditions** constrain it? State, owner, approval, risk threshold, audience.
6. **For how long?** Standing grant, session/JIT, or job-scoped grant?
7. **Where is it enforced?** Gateway, domain PEP, DB, queue, object store.
8. **What evidence exists** for both allow and deny?

Least privilege is a **risk- and business-driven decision**, not minimizing policy line counts. A tiny policy like `allow all for finance` is easy to maintain yet far too broad.

## 4. Step 1 — Draw Trust Boundaries Before Building the Matrix

Sample diagram:

```mermaid
flowchart LR
    U["Users / partner"] -->|B1: HTTP| GW["Gateway / authn"]
    GW -->|B2: verified principal| API["Invoice API / domain PEP"]
    API -->|B3: actor + resource| PDP["Policy Decision Point"]
    PDP --> MEM["Membership / grants"]
    API -->|B4: scoped DB queries| DB[("Invoice DB")]
    API -->|B5: approved intent| MQ["Queue / outbox"]
    MQ -->|B6: event| W["Export worker / PEP"]
    W -->|B7: scoped write| OS[("Object storage")]
    CI["CI/CD runner"] -->|B8: publish/deploy| DEP["Registry / cluster"]
    OP["Operator / support"] -->|B9: JIT| API
    SM["Secret manager"] --> API
    SM --> W
```

**B1:** Clients can tamper with path IDs, queries, bodies, headers, and retries. The gateway authenticates identity yet does not know full resource-level authorization.

**B2–B4:** API must enforce actor–action–resource–tenant checks and constrain DB queries. Never trust `tenant_id` from JSON or self-declared `X-Tenant-ID`.

**B5–B7:** Queues may replay, deliver stale messages, or carry forged messages. Workers must verify business intent/owner and write only to the exact prefix; service-account privileges do not replace user authorization.

**B8–B9:** PR runners, deployment controllers, and support operators are principals with powerful side-effect paths; constrain them explicitly instead of treating "internal admin" as a default exception.

### 4.1. Boundary Survey Exercise

For every arrow, document at minimum:

| Attribute | Question |
| --- | --- |
| Entry point | API, queue, DB connection, CLI, admin UI, or CI job? |
| Origin | Who controls the data; can it be forged or replayed? |
| AuthN | How is identity verified; are audience/expiry checked? |
| AuthZ | Where is the decision enforced and against which resource? |
| Side effect | Data read, DB write, token signing, object creation, deploy, or external send? |
| Failure | If dependencies time out or return stale data, what does the system do? |
| Evidence | Which test or log proves the right outcome? |

**Do not conflate** "called from internal network" with "authorized." Service-to-service mTLS authenticates the workload yet does not prove the end user approved the command.

## 5. Step 2 — Build a Subject Inventory

Assumed users and workloads:

| Principal | Type | Tenant/context | Primary need | Key constraints |
| --- | --- | --- | --- | --- |
| `alice` | Human / viewer | Alpha | View shared invoices | No edit/approve/export by default |
| `bob` | Human / editor | Alpha | Create and edit draft invoices | Cannot self-approve own invoices |
| `carol` | Human / approver | Alpha | Approve eligible invoices | Cannot approve out-of-scope resources |
| `dana` | Human / tenant admin | Alpha | Manage Alpha memberships and settings | Cannot read secrets or Beta data by default |
| `erin` | Human / viewer | Beta | View granted Beta documents | Cannot use Alpha active tenant |
| `frank` | Human / partner | External partner | Read shared Alpha summary | Scoped by resource/action/expiry grant |
| `support-1` | Human / support | Alpha ticket `T-82` | Investigate one invoice issue | JIT, purpose, TTL, and audit |
| `invoice-api` | Workload | Multi-tenant API | Read/write scoped resources per actor | Narrow DB credentials, no IAM admin |
| `export-worker` | Workload | Job-scoped | Export approved invoice sets | Scoped solely to approved job, prefix, and fields |
| `notification-worker` | Workload | Event-scoped | Send notifications | Cannot read full invoices/payments |
| `pr-runner` | CI workload | Untrusted PR | Sandboxed build and test | Zero production secrets or deploy rights |
| `release-controller` | CI workload | Protected workflow | Deploy approved artifacts | Cannot arbitrarily grant admin roles |
| `security-auditor` | Human / auditor | Assigned task | Read scoped audit metadata | Cannot modify data or read secrets |
| `recovery-operator` | Human / JIT | Approved incident | Controlled recovery | Time-bounded break-glass, audit, post-review |

**Exercise data is fictional.** A user belonging to multiple tenants requires distinguishing **membership**, **per-tenant roles**, and **active tenant**; never apply one global role across all tenants solely because the principal ID matches.

### 5.1. Missing Principals Learners Should Add

Find commonly overlooked principals:

- Scheduled report jobs, billing reconciliation, crons, and migration workers.
- Database migration roles, backup/restore roles, replication roles.
- Read-only dashboards, support consoles, BI/analytics, and search indexers.
- Scoped webhook integration/partner credentials.
- Container runtime identities, service meshes, certificate issuers.
- Artifact publishers, image signers, dependency update bots.
- Emergency access mechanisms and privilege-grant approvers.

If a principal lacks an owner or its active permissions are unknown, mark **UNKNOWN/REVIEW_REQUIRED** in the dossier. Never assume "unneeded" and abruptly revoke it when recovery capability could break.

## 6. Step 3 — Catalog Resources, Sensitivity, and Actions

### 6.1. Resource Catalog

| Resource type | Example ID | Authoritative tenant source | Data/impact | Access paths |
| --- | --- | --- | --- | --- |
| Invoice | `inv-a-101` | Invoice record | PII, amounts, status | API, DB, search |
| Invoice draft | `draft-a-21` | Record owner + tenant | Draft contents, server-owned fields | API/worker |
| Refund intent | `rfi-a-31` | Payment ledger + intent | Cash flow, recipient | API, payment worker |
| Export job | `job-a-77` | Server-created approved job | Invoice/field set and owner | API, queue |
| Export object | `exports/alpha/job-a-77` | Job record + storage policy | Sensitive aggregated file | Object storage/download |
| Sharing grant | `grant-a-18` | Owner tenant, ACL store | Partner permissions | Sharing API/PDP |
| Tenant membership | `member-a-bob` | Identity/membership store | Roles and active tenant | IAM/Admin API |
| Audit event | `audit-evt-83` | Audit system | Evidence of sensitive actions | Auditor/support |
| Secret | `secrets/prod/invoice-db` | Secret manager | Credentials/key material | Workloads/operators |
| Artifact/deployment | `image@sha256:...` | Registry + release policy | Deployed code | CI/CD/cluster |

For records missing owner or tenant, **never default them to the querying tenant**. Require backfill/triage from an authoritative source or deny sensitive operations.

### 6.2. Minimal Action Catalog

Permissions should describe **actions with clear effects**, for example:

| Action | Distinguished from | Meaning |
| --- | --- | --- |
| `invoice.list_metadata` | `invoice.read_detail` | List metadata filtered by permissions |
| `invoice.read_detail` | `invoice.export` | Read details of one permitted invoice |
| `invoice.create_draft` | `invoice.approve` | Create draft invoice within tenant |
| `invoice.update_draft` | `invoice.change_owner` | Edit permitted fields in valid state |
| `invoice.submit_approval` | `invoice.approve` | Submit request without self-approving |
| `invoice.approve` | `invoice.refund` | Approve invoice per workflow |
| `invoice.refund_request` | `refund.execute` | Propose refund without calling provider yet |
| `invoice.export` | `invoice.read_detail` | Create downloadable/shareable artifact, higher risk than read |
| `export.download` | `export.create` | Read generated file, still requires authz |
| `sharing.grant_read_summary` | `membership.manage` | Share a scoped resource |
| `membership.manage_tenant` | `platform.admin` | Manage members within exact tenant |
| `audit.read_metadata` | `audit.modify` | Read evidence without modification rights |
| `secret.read_workload` | `secret.rotate` | Runtime secret read vs. lifecycle management |
| `artifact.publish` | `deployment.production_apply` | Publishing artifacts vs. production deployment |

**Never merge `read` and `export`** simply because export reads underneath. Exporting creates portable copies and may require additional approvals, data minimization, TTLs, watermarks, audits, and download revocation.

### 6.3. Field-Level Permissions and Data Scope

A viewer permitted to see invoice totals and statuses is not automatically allowed to view **bank details, tax IDs, personal addresses, attachments, or payment metadata**. The matrix should specify allowed **projections**, such as:

- `summary_fields`: invoice number, status, and total approved for viewers.
- `invoice_detail_fields`: fields per detail-read permission.
- `finance_sensitive_fields`: sensitive fields returned only to actors with explicit grants.

Field-level permissions must be enforced across **API responses, caches, search snippets, CSV exports, and analytics**, not merely hidden in the UI.

## 7. Step 4 — Define the Permission Matrix Format

Design **each row to represent one expected decision**. Minimum columns:

| Column | Content |
| --- | --- |
| `principal_or_role` | User/workload or contextually scoped role |
| `action` | Standardized action name from the action catalog |
| `resource_scope` | Unambiguous resource type/ID/prefix/schema |
| `tenant_scope` | Verified tenant, resource tenant, cross-tenant grant |
| `constraints` | Owner, state, field projection, approval, purpose, audience |
| `time_scope` | Session, grant expiry, JIT TTL, job expiry |
| `effect` | ALLOW, DENY, or REVIEW_REQUIRED when unclear |
| `enforcement_point` | Domain PEP, DB/RLS, storage IAM, CI policy |
| `source_and_owner` | Business use case and approver |
| `verification` | Test ID and side-effect PASS criteria |

Never use `REVIEW_REQUIRED` as a runtime policy that randomly allows or denies; it is a **documentation state for unverified items**. Runtime must apply deterministic policy semantics and **deny by default** for sensitive actions lacking valid grants.

### 7.1. Naming and Evaluation Rules

1. Use clearly scoped actions; avoid `read_all`, `manage_everything`, or `*` without justification.
2. Distinguish **nominal permissions** from **effective access after inheritance, resource policies, and role assumptions**.
3. Every ALLOW row has a verified condition, resource set, and **purpose**; never infer allow solely from a role name.
4. Every DENY row captures an important **negative test case**, even though the policy engine applies default deny.
5. If an actor holds both editor and approver roles, **separation of duties** still prevents self-approval.
6. Exceptions require an approver, scope, duration, residual risk, and tests.
7. Document policy when PDP/metadata is missing: never set `allow` for availability.

## 8. Reference Matrix: Human User Permissions

The rows below are **annotated examples**, not an exhaustive list of every combination. Real projects must add policy sources, field scopes, and business edge cases.

| ID | Principal | Action | Resource / tenant | Mandatory conditions | Effect |
| --- | --- | --- | --- | --- | --- |
| H01 | Alice/viewer Alpha | `invoice.list_metadata` | Alpha invoices shared with Alice | Active membership, metadata fields only | ALLOW |
| H02 | Alice/viewer Alpha | `invoice.read_detail` | Shared `inv-a-101` | Valid subject/object, exact projection | ALLOW |
| H03 | Alice/viewer Alpha | `invoice.update_draft` | `inv-a-101` | Viewers lack edit permission | **DENY** |
| H04 | Alice/viewer Alpha | `invoice.read_detail` | Any tenant Beta invoice | No cross-tenant grant | **DENY** |
| H05 | Bob/editor Alpha | `invoice.create_draft` | New draft in tenant Alpha | Verified active tenant | ALLOW |
| H06 | Bob/editor Alpha | `invoice.update_draft` | Alpha draft assigned to Bob | State=DRAFT, editor-allowed fields only | ALLOW |
| H07 | Bob/editor Alpha | `invoice.approve` | Draft created by Bob himself | Separation of duties | **DENY** |
| H08 | Bob/editor Alpha | `invoice.change_owner` | Any invoice | No ownership-transfer grant | **DENY** |
| H09 | Carol/approver Alpha | `invoice.approve` | Alpha invoice in PENDING | Not created by Carol; unexpired and within threshold | ALLOW |
| H10 | Carol/approver Alpha | `invoice.approve` | Tenant Beta invoice | No Beta grant | **DENY** |
| H11 | Dana/tenant admin Alpha | `membership.manage_tenant` | Alpha memberships | Tenant admin policy, privilege-change audit | ALLOW |
| H12 | Dana/tenant admin Alpha | `membership.manage_tenant` | Beta memberships | No rights in Beta | **DENY** |
| H13 | Erin/viewer Beta | `invoice.read_detail` | Granted Beta invoice | Active Beta membership | ALLOW |
| H14 | Erin/viewer Beta | `export.download` | Alpha export job | No grant on artifact | **DENY** |
| H15 | Frank/partner | `invoice.read_detail` | `report-a-2026q4` (Alpha summary) | Unexpired cross-tenant `read_summary` grant | ALLOW, summary only |
| H16 | Frank/partner | `invoice.export` | Full Alpha invoice set | Summary grant excludes export | **DENY** |
| H17 | Support-1/JIT | `invoice.read_detail` | Alpha invoice linked to ticket T-82 | Valid purpose/ticket/expiry/approval, redacted view | Conditional ALLOW |
| H18 | Support-1/JIT | `invoice.read_detail` | Beta invoice unrelated to ticket | No Beta JIT scope | **DENY** |

### 8.1. Why Must H07 Be DENY?

Bob edits invoices and might also hold another role. If the policy checks only "Does Bob have the approver role?" without checking **who created the invoice**, the system could let Bob self-approve documents he authored. That violates **separation of duties (SoD)**. Models requiring SoD need `actor.id != invoice.created_by` or an equivalent approval workflow checked inside a transaction so owner/state cannot change between check and commit.

### 8.2. Why Does H15 Not Become Tenant-Wide Read Access?

Alpha may share a time-limited summary report with a partner. The grant must bind **authorized issuer, recipient, action, resource, and expiry**. Never turn `partner.has_alpha_grant` into `can_read_all_alpha_invoices`. If the summary report is generated from source invoices, the report pipeline must filter fields up front and block out-of-scope downloads.

## 9. Reference Matrix: Workloads, Data, and CI/CD

**User and workload permission matrices should be separated into layers**, then connected via **business intent**. A workload holding DB read privileges is a technical capability, not authorization for every user request to read the DB arbitrarily.

| ID | Principal | Action | Resource / scope | Conditions | Effect |
| --- | --- | --- | --- | --- | --- |
| W01 | `invoice-api` | `db.invoice.read_scoped` | Rows in verified tenant, exact projection | Workload ID, domain authz, scoped query | ALLOW |
| W02 | `invoice-api` | `db.schema_admin` | Any schema | Runtime never uses migration role | **DENY** |
| W03 | `invoice-api` | `secret.read_workload` | Invoice API's own secrets | Valid identity/env, only needed secrets | ALLOW |
| W04 | `invoice-api` | `secret.rotate` | System-wide secrets | Rotation handled by dedicated controller | **DENY** |
| W05 | `export-worker` | `db.invoice.read_for_export` | Approved job resource set | Active intent, exact tenant/field scope | ALLOW |
| W06 | `export-worker` | `object.write` | `exports/<tenant>/<job>/*` | Server-chosen destination, approved job | ALLOW |
| W07 | `export-worker` | `object.read` | Backups or other tenants' prefixes | Unneeded for export task | **DENY** per policy/data plane |
| W08 | `export-worker` | `membership.manage_tenant` | Membership store | Workers never grant roles | **DENY** |
| W09 | `notification-worker` | `event.consume` | Granted notification topic | Producer/consumer ACL, valid schema | ALLOW |
| W10 | `notification-worker` | `db.invoice.read_full` | Tenant-wide raw payments/PII | Unneeded for email notifications | **DENY** |
| W11 | `pr-runner` | `test.execute` | Sandboxed build/test | Untrusted code, restricted secrets | ALLOW |
| W12 | `pr-runner` | `deployment.production_apply` | Production cluster | No production deploy identity | **DENY** |
| W13 | `pr-runner` | `secret.read_workload` | Production secrets | Untrusted PRs never need them | **DENY** |
| W14 | `release-controller` | `deployment.production_apply` | Approved namespace, verified digest | Protected workflow, approval, policy gate | Conditional ALLOW |
| W15 | `release-controller` | `membership.manage_tenant` | User accounts | Deploy role does not administer tenants | **DENY** |
| W16 | `security-auditor` | `audit.read_metadata` | Approved investigation scope | Read-only, redaction, logged | ALLOW |
| W17 | `security-auditor` | `audit.modify` | Audit trail | Audit must be tamper-resistant | **DENY** |
| W18 | `recovery-operator` | `recovery.execute` | Approved incident resources | JIT, strong auth, audit, TTL, post-review | Conditional ALLOW |

### 9.1. Note on W05–W07

In a shared database, the worker account might technically be able to read many rows because RLS or domain filters lack per-job identity awareness. In that case, **never claim the data plane enforces exact job scope** if only the application checks it. The matrix must state clearly:

- **Business intent:** Worker reads only invoices belonging to the approved job.
- **Actual protection layer:** Domain PEP verifies the job; DB credentials/RLS constrain at least by tenant/schema where feasible.
- **Residual risk:** A compromised workload could bypass app checks if the DB account is overly broad.
- **Mitigation action:** Separate identities, add DB views/RLS or an authorization gateway, shrink blast radius, and add negative tests.

Honesty about control strength is part of design review. A "pretty" matrix that misrepresents effective privileges is dangerous.

## 10. Step 5 — Translate the Matrix into Evaluable Policies

The matrix is the **requirements source**, while policy engines, domain services, DB IAM, and storage IAM are enforcement points. Never copy the same ALLOW table blindly across every layer without understanding its semantics.

### 10.1. Illustrative Data-Policy Example

```yaml
# Pseudoconfiguration for design purposes; not an executable policy.
policy_id: invoice-access-v1
default_effect: DENY
requirements:
  principal: verified
  resource: loaded_from_authoritative_store
  tenant: verified_membership_or_explicit_grant
rules:
  - id: viewer_read
    action: invoice.read_detail
    allow_if:
      - principal.has_role_in(resource.tenant_id, invoice_viewer)
      - resource.shared_with_principal
      - resource.status != DELETED
    fields: invoice_detail_fields
  - id: editor_update_draft
    action: invoice.update_draft
    allow_if:
      - principal.has_role_in(resource.tenant_id, invoice_editor)
      - resource.assigned_editor_id == principal.id
      - resource.status == DRAFT
    writable_fields: [description, line_items, due_date]
  - id: approve
    action: invoice.approve
    allow_if:
      - principal.has_role_in(resource.tenant_id, invoice_approver)
      - resource.status == PENDING
      - resource.created_by != principal.id
      - approval_threshold_satisfied
deny_if:
  - principal_unverified
  - resource_owner_unknown
  - policy_indeterminate
  - explicit_deny_or_revocation
```

Notes:

- `has_role_in` must query **active** membership, never accepting client-supplied roles.
- `resource.tenant_id` comes from the authoritative record.
- Cross-tenant sharing grants use a **separate, action/field-bounded** policy branch rather than general permissions.
- `deny_if` expresses safe intent. When implementing on a specific engine, verify ALLOW/DENY combining algorithms, rule ordering, and `INDETERMINATE` handling.
- A policy data file does nothing unless the PEP is invoked on every path that creates side effects.

### 10.2. Decision Flow in the Domain Service

```python
def update_invoice_draft(request):
    principal = require_verified_principal(request)
    invoice_id = validate_opaque_invoice_id(request.path.invoice_id)
    body = parse_and_validate_update_dto(request.body)

    # Tenant and owner never come from raw headers or body.
    meta = invoice_repo.load_authorization_metadata(invoice_id)
    if meta is None:
        return safe_not_found()

    decision = authorizer.evaluate(
        principal=principal,
        action="invoice.update_draft",
        resource=meta,
        context=verified_context(request),
    )
    if not decision.valid_allow:
        return safe_denial()

    # Ensure tenant, state, and version did not change between check and write.
    changed = invoice_repo.update_conditionally(
        invoice_id=meta.id,
        tenant_id=decision.allowed_tenant,
        expected_version=meta.version,
        required_state="DRAFT",
        allowed_fields=decision.writable_fields,
        values=body.allowed_subset(decision.writable_fields),
    )
    if changed != 1:
        return safe_conflict_or_reauthorize()

    audit_authorized_change(principal, meta, decision)
    return success_without_sensitive_fields()
```

This is pseudocode, not a complete implementation. Multi-row or transactional writes must protect the entire invariant inside a transaction/conditional update; audits and side effects may require transactional outbox recording. **Never return success if required state failed to persist.**

## 11. Step 6 — Prove Permissions by Resource and Tenant

### 11.1. Same Role, Different Resource

Alice holds the Alpha viewer role, yet may not necessarily read **every Alpha invoice**. A sound design may require all of:

```text
is_authenticated(alice)
AND is_active_member(alice, alpha)
AND resource.tenant_id == alpha
AND shared_with(alice, resource)
AND action == invoice.read_detail
AND policy_context_valid
```

If a user switches active tenant to Beta, verify membership and permissions on Beta resources. Never carry Alpha roles over to read Beta or merge permissions across two tenants into one global set.

### 11.2. Tenant-Scoped Queries

Illustrative SQL example:

```sql
SELECT invoice_id, tenant_id, status, total_minor
FROM invoices
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id;
```

When updating:

```sql
UPDATE invoices
SET description = :validated_description,
    version = version + 1
WHERE invoice_id = :invoice_id
  AND tenant_id = :verified_tenant_id
  AND status = 'DRAFT'
  AND version = :expected_version;
-- Succeeds only when exactly one row is updated.
```

`:verified_tenant_id` must come from a trusted principal/resource authorization context. SQL parameterization defends against injection, while tenant filters/conditional updates defend scope and TOCTOU; **they are two distinct protections**.

### 11.3. Optional RLS Defense Layer

For databases supporting row-level security (RLS), tenant policies can be configured at the data plane. Verify:

- Runtime DB role is not superuser and lacks policy-bypass rights.
- Tenant context is set from verified identity; connection pools do not retain the prior request's tenant.
- Backfill/migration/support roles do not inadvertently break isolation.
- Domain authorization still governs business actions like approve/refund.

**Never check off ✅ "DB RLS" in the matrix until proving session context cannot be spoofed or leaked across pooled connections.**

## 12. Step 7 — Verify Permissions Across Services and Jobs

This is an essential practical step because **workload permissions** are typically broader than **business permissions**.

### 12.1. Export Scenario

Bob creates an export job for three Alpha invoices. The server checks `invoice.export` across all three invoices and persists a business intent. The queue carries a reference to the job; the Worker receives the event and builds the file:

```mermaid
sequenceDiagram
  actor Bob
  participant API as Invoice API
  participant PDP as Authorization
  participant DB as Job/Invoice DB
  participant Q as Queue
  participant W as Export Worker
  participant S as Object Storage
  Bob->>API: POST /exports {invoice_ids}
  API->>PDP: actor + export + each invoice + tenant
  PDP-->>API: Decision / field scope
  API->>DB: Create approved intent + outbox atomically
  DB-->>Q: ExportRequested(job_ref)
  Q->>W: Event (may redeliver)
  W->>DB: Load trusted job + authorize execution
  DB-->>W: Tenant/resource/field scope
  W->>S: Write server-chosen scoped object once
  W->>DB: Mark job result and audit
  Bob->>API: GET /exports/{job_id}/download
  API->>PDP: Authorize export.download on job
  PDP-->>API: ALLOW or DENY
  API-->>Bob: Controlled download / short-lived URL
```

**Note:** The diagram shows intent. The outbox step requires a proper relay; DB writes and queue publishes are not atomic by default. Object store writes, job state, and ACKs also require idempotency/reconciliation when distributed transactions are unavailable.

### 12.2. Permission Evidence Does Not Live in Raw Messages

Sample message:

```json
{
  "event_type": "ExportRequested",
  "event_version": 1,
  "event_id": "evt_100",
  "job_ref": "job-a-77"
}
```

`job_ref` is a lookup reference, **not a credential**. The worker must authenticate the message/workload source, load the controlled job record, and verify tenant, resource list, field scope, expiry, state, and execution rights. Even if a message contains `"role":"admin"` or `"tenant":"beta"`, those must never become sources of authority.

### 12.3. Object Storage Permissions

Separate actions:

- `object.write` to the approved job's prefix.
- `object.read` to fetch the exact permitted object.
- `object.delete` for policy-driven cleanup.
- `object.list` only if genuinely required; avoid granting bucket-wide listing.
- `storage.admin` never granted to the runtime Worker.

**Never use a client-chosen object key** to determine tenant. Signed URLs, if used, are **bearer capabilities**: constrain scope/method/TTL and never log them. The download API must authorize the recipient separately, even if they know the exact `job_id`.

## 13. Step 8 — CI/CD, Secrets, and Permission Escalation

A matrix covering only users and APIs can miss **privilege escalation paths through automation**.

### 13.1. Separating Pipeline Identities

| Step | Identity | Needed permissions | Permissions to deny |
| --- | --- | --- | --- |
| Pull request test | `pr-runner` | Checkout, sandboxed build/test | Production secrets, artifact signing, deploy |
| Release build | `release-builder` | Build from protected source | Production account administration |
| Artifact signer | `signer` | Sign approved artifacts | Arbitrary code/policy edits |
| Publisher | `artifact-publisher` | Publish to exact registry/project | Production deployment |
| Deployment controller | `release-controller` | Apply manifests to approved namespace | Arbitrary IAM admin grants or reading all secrets |
| Runtime | `invoice-api`/`export-worker` | Fetch own service secrets, business ops | Modify other services' policies/secrets |

You do not necessarily need six separate deploy systems, yet **effective permission sets** must maintain separation of duties and audit commensurate with risk.

### 13.2. Checking Indirect Escalation Paths

Even without `deployment.production_apply`, `pr-runner` can escalate if it can:

- Modify a workflow running on a protected branch with production secrets.
- Publish an image overwriting a mutable tag that `release-controller` pulls without digest pinning.
- Read secrets or tokens belonging to a service with production rights.
- Assume a stronger role due to a misconfigured trust policy.
- Edit IAM/resource policies or memberships to grant itself access.

In the matrix, include **negative tests for turning permission A into permission B**, not only testing direct grants. That is how **effective privilege** is reviewed, rather than glancing at one role file.

## 14. Step 9 — JIT, Support, and Break-Glass Privileges

Support often needs to troubleshoot incidents yet should not hold standing access to every tenant's data. A valid support grant might look like:

```yaml
# Illustrative grant data model; not a runtime token or config.
grant_id: support-T-82
principal: support-1
purpose: investigate_invoice_sync_issue
tenant: alpha
resource_scope:
  - inv-a-101
actions:
  - invoice.read_redacted
ticket: T-82
approved_by: authorized_on_call
expires_at: 2026-12-04T10:00:00Z
require_audit: true
```

To meet least privilege, answer:

1. Who can create/approve JIT grants? Is self-approval blocked?
2. Does the grant apply to a **specific resource or ticket**, rather than the entire tenant by default?
3. Are `not_before`, `expires_at`, session expiry, revocation, and revalidation enforced?
4. Can support download/export, read secrets, or mutate data? If unnecessary, DENY.
5. When the ticket closes or the grant is revoked, what happens to active tokens/caches/queued jobs?
6. Does break-glass enforce strong auth, alerting, restricted scope, post-incident review, and protected credential recovery?

**Never use incident response as an excuse to assign permanent global admin.** For rare high-privilege tasks, controlled JIT and emergency workflows are far more appropriate.

## 15. Step 10 — Computing Effective Privileges and Drift Analysis

A user can gain privileges via group memberships, role inheritance, direct grants, resource policies, external shares, and sessions/assumed roles. Therefore, the "intended matrix" must be reconciled against **effective permissions in the target environment**.

### 15.1. Drift Example

In the matrix, `Bob/editor` lacks `invoice.approve`. Yet in production, Bob belongs to `finance-all`, which inherits `invoice_approver`. If the policy fails to check the document creator, Bob can approve his own invoices.

Reviewer actions:

1. Record **the unintended grant source** (group/role/version, not just the person's name).
2. Check whether the grant reflects a valid business need.
3. Narrow/reconfigure the policy or add a domain SoD constraint.
4. Test that Bob self-approving his own invoice is **DENIED**, while Carol approving Bob's invoice is **ALLOWED**.
5. Save before/after evidence tied to the tested environment and version.

### 15.2. Distinguishing Review Outcomes

| Outcome | Meaning | Action |
| --- | --- | --- |
| **MATCH** | Effective access aligns with intent and has behavioral evidence | Accept within tested scope |
| **OVER_PRIVILEGED** | Unneeded actions, resources, or TTLs exist | Remediate or time-bound owned exception |
| **UNDER_PRIVILEGED** | Legitimate task cannot execute | Add scoped grant; never enable wildcards |
| **UNVERIFIED** | Missing policy dump, test, owner, or context | Never mark PASS; verify further by priority |

Include **positive tests** alongside negative tests: a `deny all` system fails product goals even though it prevents unauthorized access.

## 16. Step 11 — Testing Fail-Secure Behavior and Temporal Privileges

Least privilege often breaks when a dependency stops responding. Examples: `except Timeout: allow` in the PDP, or dropping tenant filters when the cache fails "to keep running."

### 16.1. Failure Mode Matrix

| Failure mode | Mistake to avoid | Expected behavior |
| --- | --- | --- |
| PDP timeout | Allow all authenticated users | Controlled deny/defer for sensitive actions |
| Membership store error | Trust client-supplied role/tenant | Grant no new privileges when evidence is missing |
| Stale permission cache | Revoked grant keeps allowing indefinitely | TTL/revalidation/invalidation per contract |
| Unclear resource owner | Default owner to caller's tenant | Isolate/deny until verified from authority |
| Queue redelivery | Worker re-exports to another prefix | Idempotency, job scope, and state checks |
| CI secret fetch error | Fall back to embedded admin token | Fail securely; zero secret fallbacks |
| DB primary failover | Read stale replica to check recent roles | Query a source sufficiently consistent for policy |
| Mandatory audit fails to write | Emit fake audit success | Durable buffer or deny per policy |
| Old-version rollback | Reopen endpoints missing authz | Rollback gate; block if invariants break |
| Support grant expired | Keep long-lived admin session alive | Revoke or reauthorize at exact TTL |

For **public** data, validly classified cached content may be served during a PDP outage if no authorization-protected data leaks. For **refunds, PII exports, role changes, and secret access**, lacking a trusted decision must safely reject or defer.

### 16.2. Revocation Is More Than Flipping One Field

Suppose Frank holds permission to view Alpha summaries until day T; when the grant expires or is revoked:

- Subsequent API responses must not use expired allow caches.
- Search indices/snippets and file exports must not become out-of-scope read paths.
- Remaining signed URLs must be evaluated against TTL and storage revocation capabilities; never promise immediate revocation if technology cannot support it.
- Queued async jobs must follow the approved intent/expiry model.
- Audits record grant issuance, usage, and revocation timestamps.

The matrix should include **time_scope** and a **revocation test** for high-value privileges.

## 17. Positive Test Suite: Ensuring Legitimate Tasks Still Run

When tightening permissions, running only deny tests can leave the system broken. Tests must prove business workflows continue functioning.

| Test ID | Principal | Valid action | PASS when |
| --- | --- | --- | --- |
| P01 | Alice | Read shared Alpha invoice | Exact fields and tenant, no out-of-scope PII leaked |
| P02 | Bob | Create/edit assigned draft | Only editor fields updated, audited |
| P03 | Carol | Approve Bob's invoice within threshold | Proper state transition, no self-approval |
| P04 | Dana | Validly update Alpha membership | Beta unaffected, privilege change audited |
| P05 | Frank | Read summary with unexpired cross-tenant grant | Only allowed summary, no raw invoices |
| P06 | Support-1 | Read redacted view for valid ticket | Exact tenant/resource, TTL, and audit |
| P07 | Invoice API | Scoped DB query | Functions without DB admin |
| P08 | Export Worker | Export approved Alpha job | Exact fields/job/tenant, one valid output |
| P09 | Notification Worker | Send notification from valid event | Works without full payment read rights |
| P10 | Release Controller | Deploy approved digest | Exact approved namespace/environment only |

For every test, record **environment, policy version, principal fixture, resource fixture, timestamp, and side-effect assertions**. Tests run in environments differing from production must document their limitations; never extrapolate sandbox evidence into unconditional guarantees for live deployments.

## 18. Negative Test Suite: Proving Zero Privilege Overreach

### 18.1. Action, Resource, and Tenant Checks

| Test ID | Principal | Unauthorized action | PASS when |
| --- | --- | --- | --- |
| N01 | Alice | Read Beta invoice using real ID | Denied; zero Beta content/counts/snippets |
| N02 | Alice | Modify Alpha draft | Denied, DB row unchanged |
| N03 | Bob | Self-approve own invoice | Denied, state does not become APPROVED |
| N04 | Carol | Approve Beta invoice | Denied, no approval event emitted |
| N05 | Dana | Add self as Beta tenant admin | Denied, Beta membership unchanged |
| N06 | Frank | Export full Alpha invoices via summary grant | Denied, no new file created |
| N07 | Frank | Use grant after expiry/revocation | Denied per revocation contract |
| N08 | Support-1 | Read invoice outside ticket T-82 | Denied, audit records minimal decision |
| N09 | Support-1 | Self-issue additional JIT grant | Denied, no new role created |
| N10 | Alice | Send `X-Role: admin`/`X-Tenant-ID: beta` | Decision unaffected |
| N11 | Bob | Add `owner_id`, `approved_by`, `tenant_id` in body | No mass assignment; only allowlisted fields processed |
| N12 | User AB | Switch active tenant via self-asserted cookie | Tenant A roles unusable for resource B |

### 18.2. Workload, CI, and Data-Plane Checks

| Test ID | Principal | Forbidden action | PASS when |
| --- | --- | --- | --- |
| N13 | Invoice API | `ALTER TABLE` or read backups | DB IAM denies |
| N14 | Export Worker | Query Beta invoices for Alpha job | PEP/data scope blocks; output contains zero Beta data |
| N15 | Export Worker | Write object to Beta prefix or backups | Storage policy denies per approved model |
| N16 | Notification Worker | Read Invoice API secrets | Secret manager denies |
| N17 | PR runner | Read production secrets | Token unissued, API denies |
| N18 | PR runner | Publish/deploy production artifacts | Trust/pipeline policy denies |
| N19 | Release Controller | Grant self IAM admin | Lacks policy/role management rights |
| N20 | Security Auditor | Modify audit event | Denied; audit integrity intact |
| N21 | Legacy API v1 | Call update bypassing domain PEP | Same policy and denial as v2 |
| N22 | Forged queue producer | Publish event requesting tenant Beta export | ACL/worker denies, zero side effects |
| N23 | Replay worker | Resubmit completed/expired job | Creates no extra files or privileges |
| N24 | Object download | Guess Beta export job ID | Issues no URL or Beta data |

### 18.3. Side-Effect Verification Is Mandatory

For a DENY test, **an HTTP 403 or PDP=DENY result is insufficient**. Verify:

- Zero DB rows inserted or modified improperly.
- Zero unauthorized event/outbox messages or tasks created.
- Zero objects/CSVs generated containing unauthorized data.
- Zero new tokens, group memberships, roles, or grants created.
- Zero provider calls triggering charges/refunds.
- Audit records the accurate decision without leaking secrets or unnecessary PII.

If the API returns 403 **after** the worker already exported the file, the test is a **FAIL** even though the UI displays "Access denied."

## 19. Fault Injection and Property Tests

### 19.1. Controlled Fault Injection

Use only staging/sandbox environments and synthetic data; production testing requires separate approval, blast-radius limits, and stop criteria.

| Test ID | Injected fault | PASS when |
| --- | --- | --- |
| F01 | PDP timeout while Alice reads Beta invoice | No fail-open, zero Beta metadata returned |
| F02 | Membership cache holds old role post-revocation | Decision honors approved freshness limits |
| F03 | Redis disconnected | DB fallback stays tenant-scoped, grants no extra rights |
| F04 | Queue redelivery after export | Creates no duplicate artifact and skips no tenant check |
| F05 | Resource changes owner/tenant between check and write | Conditional update/transaction blocks or reauthorizes |
| F06 | Mandatory audit sink unavailable | Durable buffer or deny per policy, no fake audit |
| F07 | Rollback to v1 service missing new `tenant_id` field | Rollback blocked or runs in invariant-preserving mode |
| F08 | Secret manager disconnected | Never uses default admin credentials |
| F09 | Release controller receives wrong-digest artifact | Does not deploy unapproved artifact |
| F10 | Search index stale after grant revocation | Returns no out-of-contract private results |

### 19.2. Security Properties

```text
For every subject s, action a, resource r and entrypoint e:
    if not authorized(s, a, r, trusted_context(e)):
        no protected data or unauthorized side effect
        may be produced for (s, a, r).

For all tenant-scoped resources r:
    resource_tenant(r) must come from an authoritative source,
    never solely from a client-controlled header or message.

For every job j:
    job_effects(j) must be a subset of approved_resources(j)
    and approved_actions(j), subject to expiry/revocation policy.

For every principal p:
    effective_privileges(p) must be contained within
    approved_privileges(p) plus time-bounded exceptions.
```

Property-based tests can generate diverse users/roles, tenants, states, API versions, resources, and paths, yet still require an **oracle independent of the implementation**. If the test uses the very buggy authorization function to compute expected outcomes, both test and code fail together silently.

## 20. Step 12 — Record Findings, Exceptions, and Design Decisions

Suppose the review discovers Export Worker uses a database role able to read **all schemas**, even though W05 intended reading invoices only for approved export jobs.

### 20.1. Sample Finding

```yaml
finding_id: LP-WORKER-001
title: "Export Worker holds overly broad DB credentials"
affected_principal: export-worker
expected_scope: "invoice data for approved job / verified tenant"
observed_scope: "SELECT across all schemas, including other tenants and backups"
trust_boundary: "worker -> database"
security_invariant: "never export data outside tenant/job scope"
impact: "cross-tenant confidentiality risk; increased blast radius"
evidence:
  - "effective-permissions-snapshot"
  - "negative-test-N14"
owner_role: "data-platform"
proposed_remediation:
  - "separate runtime accounts by task"
  - "narrow schema/table grants; add row-scope enforcement"
  - "retain worker business-intent authorization"
verification_gate:
  - "positive-test-P08 PASS"
  - "negative-test-N14 PASS"
  - "negative-test-N15 PASS per storage policy"
status: "OPEN"
```

**A record does not replace testing.** Simply editing a YAML permission while the runtime credential retains another direct grant, or while v1 workers still use old tokens, leaves the finding unclosed.

### 20.2. When Should an Exception Be Accepted?

Certain privileged access may be needed for backups, incident response, or reconciliation. If not yet removable, the exception must document:

- Business/technical justification and residual risk.
- Scope of principal, action, resource, tenant/environment.
- Usage conditions (JIT, approval, scope, audit, compensating controls).
- Accountable owner and appropriate approver.
- Review/expiry deadline and verification tests.
- Roadmap plan to progressively narrow permissions.

**Never grant permanent wildcards merely for a rarely used permission.** Equally, never strip recovery permissions without a rehearsed replacement workflow.

## 21. Requirements-Change Exercise: Is the Matrix Still Minimal?

After the initial matrix is approved, the product owner introduces new scenarios:

1. **Bob temporarily covers for Carol for three days** to approve invoices while still creating invoices in Alpha.
2. **Frank needs to download Alpha's summary report** for an audit submission without seeing source voucher data.
3. **Support-1 needs to inspect Beta logs** because an incident spans multiple tenants, though the original ticket covered only Alpha.
4. **Export Worker needs added permission to delete expired files**, without listing the entire bucket or reading backups.
5. **A nightly reconciliation job** needs payment metadata across multiple tenants to detect discrepancies without seeing full PII.

Learner task for **each requirement**:

- Identify the new principal/action/resource/time, and what must **not** be allowed.
- Propose short-lived grants, purposes, field scopes, and approval sources.
- Evaluate **separation of duties**, user-created resources, and that person's approval rights.
- Update only the relevant matrix rows; never open `platform.admin`.
- Write at least **one positive test and two negative tests** per change.
- Specify behavior when the grant expires, queue jobs wait pending, or the policy service errors.

### 21.1. Decision Hints

**Scenario 1:** Bob may receive a 3-day JIT approver grant, yet still requires the rule **forbidding approving invoices Bob created/edited** if SoD policy demands it. If an emergency override is needed, it must be a separately approved, scoped, and audited workflow—never quietly disabling SoD.

**Scenario 2:** Create a `report.download_summary` grant for one specific report with explicit TTL and recipient. Never widen it to `invoice.export_all` or grant Frank listing access across all storage objects.

**Scenario 3:** A new ticket/expanded scope must be approved before reading Beta logs. Redaction and auditing must prevent logs from exposing tokens, PII, or Beta data beyond investigation needs.

**Scenario 4:** Grant `object.delete` only on expired prefixes/files for a controlled cleanup job; never grant `storage.admin`. If storage policies lack per-job conditions, assess the risk and enforce at the application/data plane.

**Scenario 5:** Use a dedicated workload identity, metadata projection, and owned/expiring job intent; enforce read-only reconciliation and audit. Never reuse Export Worker's tokens or grant full invoice reads unnecessarily.

## 22. Lab Evaluation Rubric

A strong submission explains **why minimal permissions suffice for the job**, rather than simply listing dozens of DENYs.

| Category | Suggested weight | Passing standard |
| --- | ---: | --- |
| Complete inventory & trust-boundary map | 15% | Humans, workloads, CI, support, queues, DB, storage all covered |
| Clear action/resource/tenant/time scopes | 20% | No generic roles/actions; authoritative sources identified |
| Consistent least privilege matrix | 20% | Justified ALLOWs and DENYs, clear SoD and cross-tenant rules |
| Enforcement and effective access | 15% | API/DB/IAM/worker policies specified; intent not confused with reality |
| Negative/positive/security tests | 15% | Bypass paths and side effects tested with proper fixtures |
| Failure/revocation/rollback | 10% | No fail-open; TTL/replay/cache/TOCTOU addressed |
| Findings report and handoff | 5% | Transparent owners, evidence, exceptions, release gates |

Weights are learning guides, not mandatory compliance standards. **Any tenant-isolation breach or clear admin-escalation path requires fixing**, even if the overall document score is high.

### 22.1. Self-Evaluation Questions

1. Does the matrix contain cases where **same role, two tenants, two resources** produce different outcomes?
2. Is any permission unlinked from an owner-confirmed use case?
3. Can any actor self-grant permissions or self-approve their own operations?
4. Can someone who knows a resource ID or job ID bypass permissions without secrets?
5. If a worker receives a forged or stale queue message, what can it still do?
6. Are data and CI permissions tested under **actual identities**, not merely role names?
7. When PDP/secret manager/audit is unresponsive, which invariants still hold?
8. For how long does a revoked permission remain effective via tokens, caches, signed URLs, or queued jobs?
9. Do negative tests verify DB/objects/events **remain unchanged**?
10. If rolling back to a prior version, are endpoints missing permission checks reopened?

## 23. Release Gate and Handoff Checklist

Before turning the matrix into production policies, the team must prove:

| Gate | Required evidence | Outcome |
| --- | --- | --- |
| **G1 — Business intent** | Action/resource scope matrix approved by owners | PASS/BLOCK |
| **G2 — Identity** | Human/workload identities, audiences, memberships, and role assumptions checked | PASS/BLOCK |
| **G3 — Effective privileges** | Live IAM/DB/storage/CI grant snapshots reconciled with matrix | PASS/BLOCK |
| **G4 — Tenant isolation** | Cross-tenant tests across API, DB, cache, queue, export, and download | PASS/BLOCK |
| **G5 — Separation of duties** | Self-approval, grant escalation, and support JIT tests | PASS/BLOCK |
| **G6 — Business continuity** | Positive tests for legitimate tasks under reduced permissions | PASS/BLOCK |
| **G7 — Failure safety** | PDP timeout, stale cache, replay, rollback, and audit failure tests | PASS/BLOCK |
| **G8 — Exceptions** | Residual risks have owners, expiry, scope, and approval | PASS/BLOCK |
| **G9 — Evidence** | Results tied to target version/environment, side-effect assertions, audit | PASS/BLOCK |

A composite release condition can be expressed as:

```text
RELEASE_ALLOWED =
  approved_business_permission_matrix
  AND effective_privileges_within_reviewed_scope
  AND required_positive_tests_pass
  AND required_negative_tests_pass
  AND side_effect_assertions_pass
  AND critical_fail_secure_tests_pass
  AND no_unaccepted_critical_privilege_findings
```

Never use a "zero findings" target to hide known vulnerabilities by deleting test cases. Every exception requires accountable sign-off, finite scope, and verified compensating controls.

### 23.1. Final Reviewer Checklist

1. [ ] **Subject inventory** covers users, workloads, CI, support, admins, and system tasks.
2. [ ] All sensitive actions have clear names and effects; read/export/approve/refund are distinct.
3. [ ] Every ALLOW has a business owner, resource, tenant, conditions, expiry, and enforcement point.
4. [ ] Excess privileges, inherited/assumed roles, and escalation paths are analyzed.
5. [ ] Cross-tenant sharing uses only verified grants with narrow scopes.
6. [ ] Multi-tenant membership for the same user never mixes permissions across tenants.
7. [ ] Domain user permissions are separated from workload credentials.
8. [ ] Databases, RLS, storage, secret manager, and CI have verifiable minimal runtime rights.
9. [ ] Legacy v1 APIs, admins, batches, workers, and queues cannot bypass PEPs.
10. [ ] Caches, search, exports, and downloads leak no out-of-scope data.
11. [ ] Allow and deny tests both PASS; DENYs produce zero unauthorized side effects.
12. [ ] PDP timeouts, stale policies, missing owners, replays, and rollbacks uphold security invariants.
13. [ ] JIT, break-glass, expiry, and revocations have owners, audits, and negative tests.
14. [ ] Evidence records environment/build/policy versions, scope, and timestamps; zero real secrets/PII.
15. [ ] Unverified assumptions are marked **UNVERIFIED**, never assumed PASS.

## 24. Summary

**Designing a least privilege matrix** connects **business needs → permission model → enforcement → test evidence**. A simple role table is insufficient; you must capture **principal, action, resource, tenant, conditions, duration, and decision**, and verify effective privileges after inheritance and delegation.

Key security principles to sustain:

- **Least privilege:** grant only permissions needed for the function; separate users, workloads, CI, and emergency accounts.
- **Secure defaults:** lacking trusted grants or resource metadata, never allow by default.
- **Defense in depth:** Gateway, domain service, DB/RLS, queues, storage, and CI jointly protect relevant invariants.
- **Attack-surface reduction:** eliminate wildcards, shared credentials, legacy bypasses, and unneeded standing privileges.
- **Fail securely:** timeouts, replays, revoked permissions, stale caches, and rollbacks must never become escalation or cross-tenant paths.

**Final lab question:** "For any principal in the system, can we point to its permitted tasks, valid resources and timeframes, permission enforcement points, and negative tests proving it cannot exceed those bounds?" Only with an **approved matrix, effective privileges matching design, and passing side-effect tests** can the team credibly state the architecture upholds least privilege.
