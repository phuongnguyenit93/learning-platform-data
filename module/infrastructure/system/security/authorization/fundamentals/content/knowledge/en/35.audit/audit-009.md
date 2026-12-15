# Audit Review: Reviewing Authorization Evidence

## Lesson Objectives

After this lesson, learners can:

1. Explain how **audit review** in an authorization system differs from collecting audit logs, monitoring alerts, and checking one user's permissions.
2. Identify the evidence required to evaluate granted permissions, policy changes, and access allow or deny decisions.
3. Execute a review workflow from scoping and entitlement reconciliation to anomaly investigation, remediation, and re-verification.
4. Spot issues such as excessive permissions, stale entitlements, unauthorized cross-tenant access, missing server-side enforcement, and missing audit trails.
5. Produce conclusions with accountable owners, verifiable evidence, and repeatability.

## 1. What Is an Audit Review?

In the **Security Authorization Fundamentals** module, authorization is the step deciding whether a **subject** is permitted to perform an **action** on a **resource** within a specific **context**. Authentication only establishes identity; a validly signed-in account can still be denied reading another tenant's data.

**Audit review** is the deliberate examination of **existing permissions**, **permission/policy changes**, and **actual access evidence** to answer three questions:

- **Are permissions appropriate?** Who holds what permissions, from what source, for which resources and tenants, and is there still a valid business need?
- **Were access decisions correct?** When requests occurred, did server-side enforcement apply the actually effective policy?
- **Are things accountable and remediable?** Who approved, what data proves it, how are discrepancies fixed, and who verifies the fix?

Collecting logs is an input prerequisite, not a review outcome. A log line showing `ALLOW` only tells you the system rendered an allow decision; **it does not prove the decision was right**. Reviewers must reconcile against policies, data owners, approved entitlements, and conditions at the time access occurred.

| Activity | Core question | Output |
|---|---|---|
| Audit logging | What events did the system record? | Timestamped records with subject, action, target, decision, correlation IDs |
| Monitoring/alerting | Are there anomalies needing immediate action? | Alerts, incidents, operational signals |
| Access review/recertification | Do permissions granted to users or services remain necessary? | Keep, revoke, narrow, or re-approve access |
| **Authorization audit review** | Are permissions, policies, and enforcement consistent, valid, and verifiable? | Findings, evidence, remediation actions, verification, and sign-off |

Audit reviews can run **periodically** (e.g., quarterly for standard access), **risk-based** (more frequently for administrative or data-export access), or **event-triggered** (role changes, departures, policy updates, unusual access, incidents). Specific cadences must be chosen and documented by each organization; no single cadence suits every system.

## 2. Review Scope in an Authorization System

Reviewers must examine both **permission state** and **access decisions over time**.

| Review target | What to reconcile | Common risks |
|---|---|---|
| User identities, service accounts, API clients | Active status, owner, tenant, lifecycle | Departed accounts retain access; unowned service accounts |
| Roles and groups (RBAC) | Memberships, assigned roles, derived permissions, direct grants | Overbroad roles, privilege creep across group moves, excess access |
| Attributes and conditions (ABAC) | Tenant, department, resource state, time, device, environment | Stale/wrong attributes, bypassed conditions, trusting client data |
| Object-level permissions | Owners, sharing, ACLs, sharing expirations | Unrelated users still reading/editing specific resources |
| Tenant boundaries | `actorTenant`, `resourceTenant`, approved exceptions | IDOR/BOLA, accessing other customers' data |
| Policies and enforcement points | Policy version, server check locations, default deny | Endpoints, jobs, exports, or internal paths skipping authorization |
| Sensitive privileges | Admin, impersonation, role changes, bulk exports, break-glass | Standing privileges or lacking approvals and traceability |
| Logs and evidence | Completeness, integrity, request correlation | Unable to reconstruct who accessed what and why |

For RBAC, do not check only role names—**expand roles into actual permitted actions**. For ABAC, evaluate attribute values and rules at the **request timestamp**, because today's state may differ from the past. For object-level and multi-tenant access, checking permissions on a generic endpoint is insufficient: the same `read` action can yield different results on resource A vs. resource B.

Ensure coverage of easily overlooked paths: REST/GraphQL, background jobs, message consumers, batch exports, direct service-to-service queries, internal APIs, and admin tools. Hidden UI buttons never replace server-side authorization checks.

## 3. Required Evidence

Before drawing conclusions, identify **data sources**, **time windows**, **policy versions**, and **accountable owners**. A review may draw on:

| Source | Minimum evidence | Used to verify |
|---|---|---|
| Identity/HR systems or service account registry | Stable ID, status, owner, tenant, offboarding date | Whether the subject remains valid |
| Current entitlement store and change history | Roles, direct grants, ACLs, scopes, expirations, granter, grant/revoke times | Which permissions were active at the target time |
| Policy repository or policy registry | Policy ID, version, edits, reviews/approvals | Which exact rules applied |
| Authorization decision logs | Subject, action, resource, tenant, ALLOW/DENY, reason, request/correlation ID | How the decision was computed |
| Server/API gateway execution logs | Endpoint/job, execution outcome, response status, request ID | Whether the decision was enforced or bypassed |
| Exception request/approval tickets | Requester, approver, rationale, scope limits, expiration | Whether sensitive or cross-tenant access was justified |
| Tests, deployment config, endpoint inventory | Denial tests, cross-tenant tests, enforcement-point checks | Uncovering unprotected execution paths |

A useful audit event typically needs: `occurred_at` (UTC), `request_id`, `actor_id`, `actor_tenant_id`, `action`, `resource_type`, `resource_id` or protected identifier, `resource_tenant_id`, `decision`, `reason_code`, `policy_id`, `policy_version`, `enforcement_result`, and emitter source. When decisions rely on dynamic attributes, retain a reference to an attribute snapshot/version sufficient to reconstruct context.

Example of a **synthetic record with sensitive data redacted**:

```json
{
  "occurred_at": "2026-11-20T08:12:31Z",
  "request_id": "req-7b19",
  "actor_id": "user-042",
  "actor_tenant_id": "tenant-a",
  "action": "invoice.export",
  "resource_type": "invoice",
  "resource_id": "inv-518",
  "resource_tenant_id": "tenant-b",
  "decision": "ALLOW",
  "enforcement_result": "PERMITTED",
  "reason_code": "role.finance_export",
  "policy_id": "invoice-access",
  "policy_version": "v12",
  "source": "billing-api"
}
```

This is a **signal requiring investigation**, not automatic proof of a vulnerability: the reviewer must verify whether `user-042` held an approved, time-bounded, properly scoped cross-tenant support permission. If approvals are missing or policy forbids it, that represents a tenant-boundary breach to remediate.

**Evidence quality:** synchronize clocks, use stable IDs, record both `ALLOW` and `DENY`, correlate decision logs with execution logs, and record log outage windows. Protect logs from unauthorized edits/deletes via access controls, durable storage, and risk-appropriate tamper detection. Never write access tokens, passwords, session secrets, personal data payloads, or full document contents into audit logs. Only authorized personnel may access evidence; retention and deletion must follow applicable policy.

If auditing is mandatory for privileged actions, the design must define behavior when log storage fails (e.g., durable queuing or denying the action per risk policy). Never silently ignore lost logs and treat evidence as complete.

## 4. A Repeatable Audit Review Workflow

```mermaid
flowchart TD
    A["Define scope and criteria"] --> B["Collect snapshots and logs"]
    B --> C["Reconcile permissions, policies, approvals"]
    C --> D["Investigate discrepancies and verify enforcement"]
    D --> E["Document findings and prioritize remediation"]
    E --> F["Revoke access / fix policy / fix code"]
    F --> G["Retest and verify evidence"]
    G --> H["Sign off, archive record, schedule next review"]
    D -->|Missing data| B
```

### Step 1 — Frame Questions, Scope, and Criteria

Specify systems/tenants/endpoints, time window, permission groups, data sources, and reviewers. Define **valid permissions** up front under least privilege: which job roles require which actions, resources, conditions, and durations. Priority sensitive privileges include permission grants, policy edits, impersonation, sensitive data reads, and bulk exports.

Example scope: “Review all `invoice.export` permissions in November, including direct grants, Finance roles, service accounts, customer support exceptions, and all `ALLOW` events.”

### Step 2 — Capture Snapshots and Verify Completeness

Export principals, roles/ACLs/grants, tenants, policy versions, permission grant/revoke events, decision logs, and execution logs over the same window. Check source coverage, duplicate/missing events, clock skew, and log read permissions. **Current permission state is insufficient to infer historical permissions**; you need change history or timestamped snapshots.

If logs or change histories are missing, mark an **evidence limitation** and actively seek supplementary verification; never rate something “passed” merely because no anomalies appeared.

### Step 3 — Reconcile Entitlements Against Need and Approval

For each principal, compute effective permissions = role/group permissions + direct grants + ACLs/relationships + ABAC conditions + authorized exceptions. Cross-check against owners, duties, tenants, approvals, and expirations; check for unintended inheritance. Specifically hunt for:

- Departed, disabled, or unowned principals still holding permissions.
- Overly broad direct permissions or roles, or standing admin access instead of bounded temporary access.
- Expired exceptions that still grant access.
- Shared service accounts accessing multiple tenants without clear boundaries.
- Users able to self-grant, self-approve, and exercise the same sensitive privilege (lacking separation of duties).

Never assume permissions unused over a period are unnecessary; confirm with the business owner, especially for emergency-only rights.

### Step 4 — Verify Decisions and Enforcement Points

Sample by risk: all sensitive permission changes, all cross-tenant accesses, large exports, sudden spikes; then take representative samples of normal traffic. For each event, reconstruct `subject + action + resource + context + policy_version`, compute what the result **should have been**, and compare against actual decisions and execution.

Test both **allowed paths** and **denied paths**: Tenant A users must not read Tenant B private invoices, users with `invoice.read` only must not `invoice.export`, and revoked accounts must be blocked promptly per the system's revocation semantics. Test real endpoints, jobs, and export flows—not UI screenshots.

Example query to find **candidate** cross-tenant accesses (PostgreSQL; tables and columns illustrative):

```sql
SELECT a.occurred_at, a.request_id, a.actor_id,
       a.actor_tenant_id, a.resource_tenant_id,
       a.resource_id, a.action, a.policy_version
FROM authorization_audit AS a
WHERE a.decision = 'ALLOW'
  AND a.enforcement_result = 'PERMITTED'
  AND a.actor_tenant_id IS DISTINCT FROM a.resource_tenant_id
  AND NOT EXISTS (
    SELECT 1
    FROM approved_cross_tenant_access AS x
    WHERE x.actor_id = a.actor_id
      AND x.resource_tenant_id = a.resource_tenant_id
      AND x.action = a.action
      AND x.valid_from <= a.occurred_at
      AND a.occurred_at < x.valid_until
      AND (x.resource_id IS NULL OR x.resource_id = a.resource_id)
  );
```

This query assumes the exceptions table holds active approvals verified for scope, owner, and status. Global services, delegated tasks, shared resources, or unassigned-tenant actors must be modeled and reviewed separately. **A row returned by the query is an investigative lead, not automatically a violation.** Conversely, events absent from the query do not prove safety: an endpoint might skip logging or skip calling authorization checks altogether.

### Step 5 — Document and Prioritize Findings

Each finding needs at least: finding ID, triggering behavior/condition, blast radius, timestamps, evidence with trace IDs, expected policy, actual decision, severity and rationale, remediation owner, due date, and status. Prioritize by **exploitability, sensitivity, resource scope, tenant count, and impact**, not raw log volume.

For instance, successful unauthorized access to another tenant's data generally warrants high priority because it breaks data isolation. Over-provisioned permissions with zero observed usage remain a discrepancy to fix; “never used” does not eliminate risk. If signs point to an active incident, escalate immediately to incident response rather than waiting for the review cycle to close.

### Step 6 — Remediate, Verify, and Sign Off

Depending on root cause, revoke grants, narrow role scopes, terminate sessions/tokens if needed, fix stale attributes, patch policies, or add missing enforcement on endpoints/jobs. Record who applied every change and when; avoid altering historical data to make results look “clean.”

Reviewers verify via **post-fix permission state**, **negative tests**, **fresh logs**, and **policy alignment**. Business owners approve still-needed permissions; security teams or independent reviewers confirm closure of high-severity findings. Owners of sensitive privileges must not self-approve their own permissions. Finally, record the next review date and archive the case in an access-controlled store.

## 5. Practical Scenario: Invoice Export Access in a Multi-Tenant SaaS

An invoicing system has `tenant-a` and `tenant-b`. Role `viewer` permits only `invoice.read` within one's own tenant; `finance` permits `invoice.export` within one's tenant; support staff may access customer tenants only with properly scoped temporary approval.

| Evidence | Observation | Expected | Review action |
|---|---|---|---|
| E1: `user-011`, role `viewer`, tenant A, `invoice.read` invoice A → ALLOW | Right tenant, right action | ALLOW | Keep as valid baseline sample |
| E2: `user-011`, role `viewer`, tenant A, `invoice.export` invoice A → ALLOW | Role grants read only | DENY | Check direct grants, role mapping error, or unguarded endpoint; revoke/fix and retest |
| E3: `user-042`, tenant A, `invoice.export` invoice B → ALLOW, no valid exception found | Cross-tenant | DENY | Priority investigation; restrict access, check policy and affected data scope |
| E4: `svc-report`, `invoice.export` right, no owner, unused 120 days | Access persists without accountable owner | Keep only if confirmed needed | Find owner, inspect schedules, narrow scope or revoke per process |
| E5: `user-057`'s role revoked, yet requests after revocation still ALLOW | Likely stale cache/token | Per defined revocation effective time | Check timing and propagation mechanism; fix if beyond allowed bound |

For E2, the reviewer should pull `request_id`, inspect decision and API logs, and check roles/grants at **that exact timestamp**. If the PDP returned `DENY` yet the API still served data, the bug lies in the **Policy Enforcement Point (PEP)**. If the PDP returned `ALLOW` contradicting approved roles, inspect effective entitlements, attribute data, and policies. Those two causes require different fixes.

Sample finding record:

```text
Finding: AUTH-REV-017
Scope: billing-api / tenant-b / invoice.export
Timestamp: 2026-11-20T08:12:31Z
Evidence: req-7b19, grant snapshot 2026-11-20, policy invoice-access v12
Expected: DENY absent a valid cross-tenant exception
Actual: ALLOW + PERMITTED; no approval found
Classification: urgent investigation needed; assess impact before finalizing severity
Owner: Billing team + IAM team
Remediation: close wrong access path; fix policy/PEP or grant per root cause
Verification: cross-tenant requests DENY; valid same-tenant requests still ALLOW
Conclusion: close only after evidence exists and independent reviewer confirms
```

## 6. Verification Questions and Effectiveness Metrics

For a review itself to be auditable, it must answer at minimum:

1. **Who** reviewed, **what** was reviewed, over **which time window**, and under **which policy versions**?
2. Were entitlements approved, properly tenant/object-scoped, time-bounded, and justified?
3. Were any access paths missing enforcement, producing improper `ALLOW`s, or showing suspicious `DENY`s needing investigation?
4. Was evidence sufficient to support conclusions? Which log gaps remain unassessed?
5. To whom were findings assigned, when were they fixed, and what did post-fix tests show?
6. Who signed off on conclusions, what exceptions remain open, and when is the next review?

Useful periodic metrics include: percentage of sensitive privileges reviewed on time; orphaned/expired grant count; percentage of findings remediated and verified; mean time to close findings by risk; percentage of endpoints/jobs with authorization evidence; missing-log or missing-correlation-ID rates. **Good metrics never replace evidence checks:** reviewing 100% of logged lines means nothing if an export flow emits zero logs.

## 7. Common Mistakes

- **Inspecting only `DENY` logs.** False `ALLOW`s are direct risk; compare decisions against what should have been allowed.
- **Comparing only against current roles.** Changes to grants, attributes, and policies make historical evaluation inaccurate without time-indexed data.
- **Asking only the user whether they still need access.** Business owners and independent approvers must check against job scope; avoid self-approval.
- **Collapsing tenant and organization into one generic permission.** Evaluate tenant and per-object rules, especially for shared resources.
- **Assuming a log line means access was blocked.** Prove the decision was enforced server-side; PDP logs do not replace PEP outcome logs.
- **Treating missing data as “no problem.”** Document observation gaps and schedule telemetry/testing improvements.
- **Closing findings immediately upon revoking a grant.** Re-test denied paths, valid paths, and cache/token lag; retain before-and-after remediation evidence.

## 8. Self-Assessment Exercise

Suppose a reviewer discovers `svc-export` has permission to export data across all tenants because a newly deployed policy took effect; exports show `ALLOW` logs, yet no approval record exists for system-wide scope.

**Prompt:** Name at least three additional evidence sources to gather, one immediate risk-containment step, two post-fix verification tests, and who must sign off on the result.

**Solution hint:** Reconcile service identity/owner, grant history, deployed policy version, request logs, and approval tickets; temporarily narrow scope or block cross-tenant exports per incident procedure; test `svc-export` on an authorized tenant (should ALLOW) and another tenant (must DENY), checking both PEP and PDP logs; require business owner and independent reviewer sign-off. If actual impact remains unknown, explicitly mark “undetermined” and continue investigating rather than declaring everything safe.

**Completion criteria:** An authorization audit review meets standards when **scope and criteria are clear**, **evidence is sufficient and traceable**, **permissions and decisions are reconciled against policy at the exact point in time**, **discrepancies have owners**, and **remediation is verified prior to closure**.
