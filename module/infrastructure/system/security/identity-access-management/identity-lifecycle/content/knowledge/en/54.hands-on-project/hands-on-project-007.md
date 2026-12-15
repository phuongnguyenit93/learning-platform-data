# Hands-on Project: Creating an Access Request in IAM

> **Chapter:** Hands-on Project  
> **Topic:** Create Access Request  
> **Scope:** Design and implement an **access request** workflow for users or workloads in Identity and Access Management (IAM), tied to **Joiner–Mover–Leaver (JML)**. The project connects requests, identity verification, approvals, RBAC/ABAC, IdP/SSO, SCIM/API, reviews, expiration and permission revocation, auditing, and residual access control.

## 1. Objectives and Project Mindset

An **access request** is a record requesting the grant, modification, or revocation of the ability to perform an action on a resource. It is **not** the granted permission itself: between submitting a form and actual access state lie identity verification, policy evaluation, conflict checks, approval, provisioning, and permission readback.

Learners will build a lab service that accepts access requests, determines who has approval authority, orchestrates time-bound provisioning, and verifies the final state. Afterward, test that the system stays safe when a user **changes roles**, **leaves the company**, when requests are duplicated, when an approver lacks authority, or when an application connector fails.

### 1.1. Capabilities to Demonstrate

1. **Request modeling:** store a stable `subjectId`, resource, entitlement, purpose, duration, request source, owner, status, and evidence.
2. **Pre-approval verification:** only principals/devices authenticated through a trusted channel can submit requests; do not trust client-supplied `subjectId` and `managerId` without verification.
3. **Policy enforcement:** RBAC role catalog, ABAC conditions, least privilege, SoD checks, and access expiration.
4. **Separating decision and execution:** only a valid decision permits provisioning; an API success response does not mean effective permissions are correct.
5. **Approval design:** data owners, system owners, and independent approvers for sensitive permissions; self-approval prevention.
6. **Integration:** distinguish IdP, SSO, and SCIM/API; map application accounts and verify actual permissions in target systems.
7. **Lifecycle:** expired temporary access must be revoked; Mover may invalidate permissions; Leaver must not continue provisioning from pending requests.
8. **Reliability:** duplicate requests do not grant permissions twice; connector failures leave an explicit incomplete status with an owner.
9. **Auditing:** trace request, approval, policy version, provisioning command, result, and verification timestamp.

### 1.2. Deliverables

| Deliverable | Minimum Requirement | Evidence |
| --- | --- | --- |
| Access request model | Schema + states + state transition rules | JSON example and state transition table |
| Entitlement catalog | Role, action, resource, sensitivity tier, owner, expiry | Permission matrix and versioned policy |
| Approval workflow | Manager/app owner, SoD, anti-self-approval | Approver record, decision, reason |
| Provisioning workflow | IdP group or SCIM/API/mock adapter with readback | State screenshots or test logs |
| Lifecycle hooks | Joiner, Mover, Leaver, temporary access expiration | Before/after state scenarios |
| Sample code | A Java 17 program simulating end-to-end | Runnable output on dummy data |
| Test suite | Valid, rejected, sync failure, and residual access cases | Expected/Actual, PASS/FAIL, evidence |
| Runbook and audit | Failure remediation, exceptions, responsible owners | Audit trail + report template |

**Safety boundaries:** use **simulated** data and accounts in an authorized environment. Never attempt to grant production privileges, lock real accounts, or use real tokens. This project focuses on IAM workflows, not bypassing system controls.

## 2. DemoCo Business Case

Simulated enterprise DemoCo uses an **HRIS** as its employee status source, an **IdP** supporting SSO, a **CRM** app for tickets, a **Finance Portal** for reporting, and a code repository for CI/CD. It has employees, sponsored contractors, and machine identities.

**Persona:** An, ID **EMP-LAB-017**, is confirmed by HR as an active Support employee. An temporarily needs to **export CRM reports** for an assigned task. This is more sensitive than regular ticket read/update permissions and requires data owner approval.

Assumed roles/entitlements:

| Entitlement | Resource / Action | Who Can Request | Decision Maker | Constraints |
| --- | --- | --- | --- | --- |
| **CRM-Ticket-Reader** | `tickets:read` within team | Valid Support staff | Can follow standard role | Assigned team/tenant only |
| **CRM-Ticket-Editor** | `tickets:update` within team | Valid Support staff | Per role catalog | No deleting or exporting data |
| **CRM-Data-Export** | `customers:export` | Assigned personnel | **CRM Data Owner** | Clear justification, narrow scope, time limit |
| **Finance-Report-Viewer** | `finance:reports:read` | Finance staff | Manager/system owner per policy | Relevant tenant/scope only |
| **Finance-Payment-Approver** | `payments:approve` | Authorized personnel | System owner + SoD control | Cannot approve own transactions |
| **Deploy-Production** | `deploy:production` | Appropriate workload/ops team | Platform owner + risk control | JIT/time-bound, service scope |

**Primary lab requirement:** An requests **CRM-Data-Export** for seven days, selects the test project scope, and states the business purpose. The system must verify An is still active and assigned to the project, retrieve the approver identity from trusted owner config, block self-approval, check SoD, and call the provisioning adapter only after approval.

### 2.1. Three Mandatory Variants

1. **Joiner:** An just joined and has not reached the start date. The request may be recorded by the workflow, but data permissions must not open before policy permits.
2. **Mover:** An transfers from Support to Finance while the request is pending or export access is active. Policy must re-evaluate eligibility; old permissions must not accumulate.
3. **Leaver:** HR emits a termination event. Pending requests must not provision later; granted access must enter revocation and be verified at the target.

### 2.2. Business Completion Criteria

An **APPROVED** request only means the approval decision is valid. **FULFILLED/VERIFIED** applies only when actual target entitlements match the approved policy and boundaries. Expiration or loss of access basis must trigger revocation; **REVOKED** is recorded only after verification at the target. If the connector has not finished verifying, maintain **PENDING_VERIFICATION/PARTIAL/FAILED** with an assigned owner.

Do not equate **a request creation workflow** with **a grant-permission button**. A user may successfully authenticate via SSO yet lack permission to request any entitlement; someone allowed to create a request also does not automatically gain approval or provisioning authority.

## 3. Project Architecture

~~~mermaid
flowchart TD
    USER["User / Manager / Sponsor"] --> PORTAL["Access Request Portal<br/>Authentication + Input Validation"]
    HR["HRIS / Contractor Registry"] --> POLICY["Policy + Identity State"]
    CATALOG["Entitlement Catalog<br/>Owner / Risk / TTL / SoD"] --> POLICY
    PORTAL --> REQUEST["Access Request Service<br/>Request ID + State"]
    REQUEST --> POLICY
    POLICY -->|Deny| REJECT["REJECTED / Audit"]
    POLICY -->|Needs approval| APPROVAL["Approval Engine<br/>Owner + SoD + Delegation"]
    APPROVAL -->|Approved| PROVISION["Provisioning Orchestrator"]
    APPROVAL -->|Rejected| REJECT
    POLICY -->|Valid standard role| PROVISION
    PROVISION --> IDP["IdP Groups / User State"]
    PROVISION --> SCIM["SCIM / App APIs / Manual Tasks"]
    IDP --> RECON["Readback / Reconciliation"]
    SCIM --> RECON
    RECON -->|Matches| FULFILLED["FULFILLED + Audit"]
    RECON -->|Mismatch| EX["PENDING / FAILED + Owner"]
    FULFILLED --> EXPIRY["TTL / Mover / Leaver / Access Review"]
    EXPIRY --> REVOKE["Revoke + Readback"]
    REQUEST --> AUDIT["Append-only Audit Events"]
    APPROVAL --> AUDIT
    RECON --> AUDIT
    REVOKE --> AUDIT
~~~

**Not every system must be split into microservices.** The diagram highlights logical responsibilities: requests do not self-provision, approvals are not readback, and revocation has its own lifecycle. Everything can run in a single lab program while separating interfaces and states for testability.

### 3.1. Roles and Trust Boundaries

| Role | What Can They Do? | What Must They Not Do by Default? |
| --- | --- | --- |
| Requester | Create, view requests within their scope; cancel before processing if policy allows | Self-approve or alter provisioning status |
| Manager/Sponsor | Confirm business/contract need within scope | Approve sensitive data permissions unless an authorized owner |
| Resource Owner | Decide resource access and restrict scope | Bypass HR status or SoD checks |
| IAM Policy Engine | Check policy, version, SoD, state | Blindly trust all client-sent attributes as truth |
| IAM Orchestrator | Call adapters after valid decisions, verify target | Grant extra permissions outside the decision |
| App Owner | Manage connectors/role mappings, assist incidents | Modify permissions without audit or exception process |
| Auditor | View evidence, assess compliance and drift | Alter logs or exercise admin privileges outside scope |

The **requester's** identity comes from the authenticated session. The **beneficiary's** identity may be the requester or someone else when business rules allow (e.g., a manager requesting for a report), but delegation must be verified. **Approvers** must be resolved from owner/org registries and policy, never from a value submitted by the requester to enable self-approval.

## 4. Access Request Specification

### 4.1. Sample JSON for a Time-Bound Access Request

~~~json
{
  "requestId": "AR-LAB-2026-0041",
  "operation": "GRANT",
  "requesterId": "EMP-LAB-017",
  "subjectId": "EMP-LAB-017",
  "targetSystem": "crm-lab",
  "entitlementId": "CRM-Data-Export",
  "resourceScope": {
    "tenantId": "TENANT-LAB-01",
    "projectId": "PROJECT-LAB-07"
  },
  "businessJustification": "Export weekly project report",
  "requestedAt": "2026-11-23T09:00:00+07:00",
  "effectiveAt": "2026-11-24T09:00:00+07:00",
  "expiresAt": "2026-12-01T09:00:00+07:00",
  "identitySourceVersion": 16,
  "policyVersion": "iam-lab-v3"
}
~~~

This is an **illustrative business schema**, not a SCIM standard or IdP payload. In a real API, the server must generate **requestId, requesterId, requestedAt**, and trusted audit fields. Fields like **owner, approver, identitySourceVersion, policyVersion** are resolved by the server from trusted sources, never freely writable by clients to bypass controls.

### 4.2. Field Set and Authoritative Sources

| Field | Authoritative Source | Validation |
| --- | --- | --- |
| `requestId` / `createdAt` | Access Request Service | Unique; supports idempotency |
| `requesterId` | Authenticated principal | Authorized to create requests for target `subjectId` |
| `subjectId` | HRIS/sponsor/workload registry | Exists, valid state, stable ID |
| `targetSystem` / `entitlementId` | Entitlement catalog | Has owner, mapping, and grant/revoke capability |
| `resourceScope` | Catalog + resource attributes | Belongs to valid tenant, project, team |
| `businessJustification` | Requester | Meaningful text; never store secrets/tokens here |
| `effectiveAt` / `expiresAt` | Requester + policy | Reasonable timeframe, within max TTL |
| `approvers` | Policy/owner registry | Not arbitrarily chosen by requester |
| `policyVersion` | IAM policy | Identifies rules applied to decision |
| `decision` / `decidedAt` | Approval Engine | Bound to trusted approver identity |
| `targetAccountId` | Provisioning connector | Mapped to actual app account |
| `verifiedAt` / `actualEntitlements` | Target readback | Proves actual permission at target |

### 4.3. Minimum Validation Rules

- [ ] Requester is authenticated; server derives identity and submission rights from a trusted session.
- [ ] Subject exists and maintains a valid relationship when the request is decided/executed.
- [ ] Entitlement belongs to an active catalog entry with owner and policy version.
- [ ] Scope falls within requested bounds and what the requester is allowed to propose.
- [ ] Purpose is clear; no secrets/tokens written into justification fields.
- [ ] Duration complies with policy; reject `expiresAt` before `effectiveAt`.
- [ ] Special/privileged requests are flagged for independent approval.
- [ ] SoD-conflicting permission pairs are blocked or routed through authorized exception handling.
- [ ] Reject client-supplied `"approved=true"` or `"status=FULFILLED"` fields.
- [ ] Same idempotency key and payload do not create duplicate requests; same key with different payload is rejected.

### 4.4. States and State Transitions

| State | Meaning | Valid Next Transitions |
| --- | --- | --- |
| DRAFT | Request unsent, no decision significance | SUBMITTED, CANCELLED |
| SUBMITTED | Received; awaiting validation/policy | PENDING_APPROVAL, APPROVED, REJECTED |
| PENDING_APPROVAL | Awaiting authorized approver | APPROVED, REJECTED, CANCELLED, EXPIRED |
| APPROVED | Valid decision, not yet necessarily provisioned | PROVISIONING, CANCELLED, EXPIRED |
| PROVISIONING | Calling adapter/SCIM/API | PENDING_VERIFICATION, FAILED |
| PENDING_VERIFICATION | Command sent, awaiting actual readback | FULFILLED, FAILED |
| FULFILLED | Access confirmed with exact scope, expiry, and verification | REVOKING, EXPIRED_PENDING_REVOKE |
| REVOKING | Revoking due to expiry/Mover/Leaver/review | REVOKED, FAILED |
| REVOKED | Revocation verified at target | Terminal state |
| REJECTED / CANCELLED | No new permission granted by this request | Terminal state; still audited |
| FAILED | Connector/policy/readback could not complete | Controlled retry or escalation |
| EXPIRED_PENDING_REVOKE | Expired but permission removal not yet verified | REVOKING or exception handling |

**Disallowed transitions:** requester changing SUBMITTED → FULFILLED; REJECTED request re-entering provisioning; APPROVED request provisioning after HR recorded an effective Leaver; expiry marked EXPIRED while actual access persists without a REVOKE step. Workflows should track **decision status** and **fulfillment status** separately if a single enum cannot cleanly represent real state.

### 4.5. Request Lifecycle Diagram

~~~mermaid
stateDiagram-v2
    [*] --> SUBMITTED
    SUBMITTED --> PENDING_APPROVAL: policy requires approval
    SUBMITTED --> APPROVED: auto-approved standard access per policy
    SUBMITTED --> REJECTED: missing criteria / policy deny
    PENDING_APPROVAL --> APPROVED: valid approval
    PENDING_APPROVAL --> REJECTED: denied
    APPROVED --> PROVISIONING: effective time + valid identity
    PROVISIONING --> PENDING_VERIFICATION: adapter processed
    PENDING_VERIFICATION --> FULFILLED: readback matches target
    PENDING_VERIFICATION --> FAILED: mismatch / timeout
    FAILED --> PENDING_VERIFICATION: safe retry
    FULFILLED --> REVOKING: expiry / Mover / Leaver
    REVOKING --> REVOKED: readback confirms removal
    REVOKING --> FAILED: unable to verify
    REJECTED --> [*]
    REVOKED --> [*]
~~~

The diagram intentionally omits branches for **CANCELLED**, **SCHEDULED**, and approved requests before `effectiveAt`. Add these branches when implementing, and define behavior when HR state changes **after approval but before provisioning**.

## 5. Entitlement Catalog and Decision Policy

### 5.1. Every Permission Must Have an Auditable Record

~~~yaml
entitlementId: CRM-Data-Export
targetSystem: crm-lab
description: "Export customer reports belonging to assigned project"
actions: [customers:export]
scopeAttributes: [tenantId, projectId]
eligibleDepartments: [Support, Analytics]
riskTier: HIGH
owner: crm-data-owner
maxDurationHours: 168
requiresApproval: true
requiresSoDCheck: true
revocationMethod: APP_API_AND_VERIFICATION
policyVersion: iam-lab-v3
~~~

This is an illustrative catalog: limits, owners, and SLAs in real systems must be decided by organizational risk. **MaxDurationHours=168** is a seven-day lab assumption, not a universal recommendation for all data export permissions.

### 5.2. RBAC for Baseline Permissions

**RBAC (Role-Based Access Control)** maps job positions to common permissions. For instance, `Support-Agent` can read and update team tickets; `Finance-Analyst` can read scoped financial reports; no baseline role grants exporting all customer data by default.

| Role | Baseline Entitlements | Requires Separate Request |
| --- | --- | --- |
| Support-Agent | CRM-Ticket-Reader, CRM-Ticket-Editor | CRM-Data-Export |
| Finance-Analyst | Finance-Report-Viewer | Finance-Payment-Approver |
| Engineer | Repo-Read, CI-View | Deploy-Production |
| Contractor-Support | Time-bound CRM-Ticket-Reader | Ticket editing or export if contractually permitted |

The role catalog needs versioning and accountable owners. Never allow a requester to type an arbitrary string like **SuperAdmin** for the adapter to provision if the catalog does not define it.

### 5.3. ABAC for Contextual Restrictions

**ABAC (Attribute-Based Access Control)** evaluates attributes of **subject, resource, action, and context**. Example pseudocode:

~~~text
canRequestExport(subject, resource, context):
  subject.status == ACTIVE
  AND subject.department IN {Support, Analytics}
  AND subject.tenantId == resource.tenantId
  AND resource.projectId IN subject.assignedProjects
  AND context.requestedDurationHours <= 168
  AND context.authenticatedRequester == true
~~~

**Important:** ABAC works properly only when attributes come from trusted, up-to-date sources. Never allow clients to supply `department` or `assignedProjects` to bypass controls; tenant and project assignments must be verified from server-side data.

### 5.4. Segregation of Duties (SoD)

Duty conflicts may be **static** (never hold two roles simultaneously) or **dynamic** (allowed to hold a role, but forbidden from approving one's own transaction). Finance examples:

- The payment creator must not self-approve **the same payment** if prohibited by policy.
- A requester of a sensitive privilege must not self-approve that request.
- Someone who both manages the role catalog and reviews their own access may require an independent approver.

| SoD Check | Required Outcome |
| --- | --- |
| Approver matches requester or beneficiary | Reject decision or route to another approver per policy |
| Existing role conflicts with new role | Block grant or require role change / valid exception |
| Same person creates and approves transaction | Backend blocks per transaction when dynamic SoD applies |
| Approver is no longer a valid owner | Reject approval; reroute per owner registry |
| Approval expired before provisioning | Require re-evaluation, do not execute stale decision |

Do not bundle an **emergency override** into a requester-set flag. If an organization allows SoD exceptions, require an authorized approver, compensating controls, expiration, and post-review.

### 5.5. Risk-Based Approval Policy

| Risk Tier | Example | Suggested Minimum Approval | Post-Grant Controls |
| --- | --- | --- | --- |
| LOW | Standard role work document viewing | Automatic if policy allows | Auditing and access reviews |
| MEDIUM | Team ticket updates | Manager or role catalog per process | Review on Mover |
| HIGH | Customer data export | Authorized data owner | Time-bound, export logs, expiry |
| PRIVILEGED | Production deploy/admin access | System owner + independent control per policy | JIT/PAM, strong MFA, session logs |

This is a **lab matrix** only, not universal regulatory compliance. In real deployments, classify based on data, environment, SoD, abuse potential, and specific regulations.

## 6. Step-by-Step Access Request Flow

### Step 1 — Authenticate Sender and Identify Beneficiary

Users enter the portal via appropriate authentication such as **IdP/SSO**, with MFA as required. The portal retrieves `requesterId` from the verified session. If a manager requests on behalf of a report, the system verifies the manager–employee relationship in an authoritative source, allowing requests only within delegated bounds.

**Expectation:** users must not be able to create a request for an arbitrary `subjectId` merely by editing an ID in the request body or URL. This is object-level authorization right at the portal.

### Step 2 — Select Permission from Catalog and Explain Need

The user selects target system, entitlement, scope, start date, duration, and justification. The form should show **permission meaning**, sensitivity, owner, approval level, and maximum duration to discourage choosing overly broad roles out of confusion.

**Expectation:** no arbitrary `SuperAdmin` option appears; `CRM-Data-Export` requires project scope and expiration.

### Step 3 — Pre-Creation Policy Checks

The system verifies:

1. Does the subject still have a valid employment/contract relationship at the needed time?
2. Is the requester authorized to request for this subject?
3. Are the resource, tenant, and project within allowed scope?
4. Is the requested permission active in the catalog?
5. Is approval, SoD checking, or existing-grant checking required?
6. Is there an equivalent active grant or duplicate request to merge?
7. Are `effectiveAt`/`expiresAt` valid relative to source status and policy?

If authoritative source attributes are missing, **do not grant access**. Deny or quarantine for data completion per policy. Record the denial reason without leaking sensitive details to unauthorized requesters.

### Step 4 — Create Request in SUBMITTED/PENDING_APPROVAL

Generate a unique request ID and snapshot verified values and reference sources. If the request covers standard **policy-preapproved** access, it can auto-transition to APPROVED; if sensitive, assign a task to the valid approver from the owner registry. Creating a ticket does not mean the entitlement is active.

### Step 5 — Approver Decision

The approver logs in independently, has authority verified **at decision time**, and reviews subject, permission, scope, justification, duration, conflicts, and risk.

Decisions may be **APPROVE**, **REJECT**, **REQUEST_MORE_INFO**, or **APPROVE_REDUCED_SCOPE** if supported. If scope is reduced, store the final approved scope; never provision the original broader scope.

**Anti-self-approval:** requesters cannot modify `approverId` in the API or submit decisions for themselves. Where a manager is also the beneficiary, apply the designated independent approver rule.

### Step 6 — Re-Check State Before Provisioning

This step is frequently missed: **between approval and provisioning**, an employee might Mover, Leaver, reach contract end, or see policy changes. The orchestrator must fetch the **latest source state** and compare version/`effectiveAt` before granting. An old approval must never enable access for a departed employee.

If the new permission conflicts with existing roles, the system must block or process via Mover/SoD workflows rather than silently adding it.

### Step 7 — Provision via IdP, SCIM, or Application API

| Channel | What Can It Do? | What Must Be Verified? |
| --- | --- | --- |
| **IdP groups** | Add user to group as permission input | Did the group sync, and is the effective role right in the app? |
| **SCIM User/Group** | Create/update user and membership in supporting apps | User, group/membership, and entitlement at target |
| **Application API** | Directly grant role, ACL, scope, or entitlement | Effective permission for exact subject, scope, TTL |
| **PAM/JIT** | Enable temporary privileged access | Permissions, sessions, and time bounds |
| **Manual task** | App admin acts on products lacking suitable APIs | Performer, actual state, and evidence |

Do not treat **successful SSO login** as proof of permission. SSO handles federated authentication; actual permissions may reside in application-specific roles/ACLs. SCIM provisions accounts/groups but does not decide business authorization.

### Step 8 — Readback and Effective Access Reconciliation

After the grant command, query the target system to confirm:

- Does the account belong to the right beneficiary and remain in a policy-allowed state?
- Are the entitlement/scope exact as approved, with no broader grant?
- Is TTL/expiry configured or tracked by revocation workflows?
- Can the permission be used within valid scope and **cannot** be used outside scope?
- Did the permission arrive through multiple grant paths, risking incomplete future revocation?

Once evidence exists, mark **FULFILLED/VERIFIED** and notify the requester. If provisioning or readback fails, status must explicitly show **PENDING_VERIFICATION/FAILED** and owner—never falsely notify that access is active.

### Step 9 — Expiration, Mover, Leaver, and Access Review

Once granted, entitlements remain subject to triggers:

- **ExpiresAt:** temporary access must be revoked; **EXPIRED_PENDING_REVOKE** differs from **REVOKED**.
- **Mover:** recompute target permissions; export permissions lacking basis must be revoked even before `expiresAt`.
- **Leaver:** block pending grants, revoke granted access via offboarding, handle independent sessions/tokens where relevant.
- **Access review:** owners may keep, reduce scope, or revoke; a review decision is incomplete until actual access is updated.
- **Compromise/incident:** permissions or credentials may need early termination under authorized incident response.

## 7. Reproducible End-to-End Scenario

### 7.1. Before Request

An is in Support, ACTIVE, tenant `TENANT-LAB-01`, project `PROJECT-LAB-07`. CRM has a valid account but **no** `customers:export`. The IdP may let An log into CRM via SSO; that is not proof An can export data.

### 7.2. Submit

An submits a seven-day access request. Policy verifies project assignment, ACTIVE state, narrow scope, catalog membership, and CRM data owner approval requirement. The request moves to **PENDING_APPROVAL**.

### 7.3. Approval

**OWNER-CRM-LAB** is the data owner per the owner registry, differs from the requester, and holds authority over export permissions. The decision is recorded as **APPROVED** with scope, duration, and policy version.

### 7.4. Fulfillment

The adapter adds the `CRM-Data-Export` grant scoped to tenant/project. CRM accepts the request asynchronously; request status stays **PENDING_VERIFICATION** until readback sees the actual grant. After readback and negative cross-tenant testing, the request becomes **FULFILLED**.

### 7.5. Expiry or Mover/Leaver

After seven days, the workflow revokes the grant, verifies export is no longer active, and marks **REVOKED**. If An Movers out of Support earlier, access can be revoked early. If An Leavers while pending approval, the request is cancelled or blocked; no stale retry will re-grant it.

| Stage | Actual Permission State | Request State | What to Record |
| --- | --- | --- | --- |
| Before request | No export permission | No request yet | Snapshot actual |
| After submit | Still no permission | PENDING_APPROVAL | Requester, justification, scope |
| After approve | Still not guaranteed active | APPROVED | Approver, policy version |
| Provisioning | May not have synced yet | PROVISIONING/PENDING_VERIFICATION | Connector result |
| After readback | Exact scope active | FULFILLED | Target grant and `verifiedAt` |
| At expiry | May linger if revoke fails | EXPIRED_PENDING_REVOKE | Owner and retry |
| After revoke readback | Export permission gone | REVOKED | Revocation evidence |

## 8. Java 17 Lab: Request Creation, Approval, Provisioning, and Revocation

To observe the full lifecycle, this section uses **a pure Java program** without needing a real IdP or CRM. `MockTarget` represents **one entitlement on one target system**, and `HrisSource` acts as the authoritative source. All personas, tenants, resources, and IDs are dummy data.

**Execution goals:** submit valid request, block self-approval, approve via valid owner, simulate single connector failure, safe retry, readback permissions, auto-revoke on expiration, and block pending requests on Leaver.

### 8.1. Self-Contained Java 17 Code

Save as **AccessRequestLab.java** in your personal lab environment if you wish to run it. No external libraries needed.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class AccessRequestLab {
    enum Employment { ACTIVE, TERMINATED }
    enum Status {
        PENDING_APPROVAL, APPROVED, SCHEDULED,
        PROVISIONING, PENDING_VERIFICATION, FULFILLED,
        REVOKING, REVOKED, CANCELLED, FAILED
    }

    record Subject(
            String id, String department, String tenant,
            Set<String> projects, Employment employment, long version
    ) {}

    record AccessInput(
            String idempotencyKey, String subjectId, String entitlement,
            String tenant, String project, String justification,
            Instant effectiveAt, Instant expiresAt
    ) {}

    static final class Request {
        final String requestId;
        final String requesterId;
        final AccessInput input;
        final long sourceVersionAtSubmit;
        long sourceVersionAtApproval = -1;
        String approvedBy;
        Status status = Status.PENDING_APPROVAL;

        Request(String id, String requester, AccessInput input, long version) {
            requestId = id;
            requesterId = requester;
            this.input = input;
            sourceVersionAtSubmit = version;
        }
    }

    static final class MockTarget {
        private final Set<String> grants = new HashSet<>();
        private boolean failGrantOnce;

        static String key(AccessInput input) {
            return input.subjectId() + "|" + input.entitlement()
                    + "|" + input.tenant() + "|" + input.project();
        }

        void failNextGrant() { failGrantOnce = true; }

        void grant(AccessInput input) {
            if (failGrantOnce) {
                failGrantOnce = false;
                throw new IllegalStateException("Lab connector timeout");
            }
            grants.add(key(input)); // Idempotent by desired entitlement.
        }

        boolean hasGrant(AccessInput input) {
            return grants.contains(key(input)); // Simulated readback.
        }

        void revoke(AccessInput input) {
            grants.remove(key(input)); // Idempotent.
        }
    }

    static final class Service {
        private final Map<String, Subject> subjects = new HashMap<>();
        private final Map<String, Request> byIdempotencyKey = new HashMap<>();
        private final MockTarget target;
        private Instant now;
        private long nextRequestId = 1;

        Service(MockTarget target, Instant now) {
            this.target = target;
            this.now = now;
        }

        void putSubject(Subject subject) {
            subjects.put(subject.id(), subject);
        }

        void advanceTo(Instant time) { now = time; }

        private Subject requireEligible(AccessInput input) {
            Subject s = subjects.get(input.subjectId());
            if (s == null || s.employment() != Employment.ACTIVE
                    || !"Support".equals(s.department())
                    || !Objects.equals(s.tenant(), input.tenant())
                    || !s.projects().contains(input.project())) {
                throw new SecurityException("Identity/policy is not eligible");
            }
            return s;
        }

        Request submit(String authenticatedRequester, AccessInput input) {
            Objects.requireNonNull(input);
            if (input.idempotencyKey() == null
                    || input.idempotencyKey().isBlank()) {
                throw new IllegalArgumentException("Missing idempotency key");
            }
            if (authenticatedRequester == null
                    || !authenticatedRequester.equals(input.subjectId())) {
                throw new SecurityException("Requester may only request for self");
            }
            Request previous = byIdempotencyKey.get(input.idempotencyKey());
            if (previous != null) {
                if (!previous.input.equals(input)
                        || !previous.requesterId.equals(authenticatedRequester)) {
                    throw new SecurityException("Idempotency key reuse");
                }
                return previous;
            }

            Subject s = requireEligible(input);
            if (!"CRM-Data-Export".equals(input.entitlement())
                    || input.justification() == null
                    || input.justification().isBlank()
                    || input.effectiveAt() == null
                    || input.expiresAt() == null
                    || !input.expiresAt().isAfter(input.effectiveAt())
                    || Duration.between(
                            input.effectiveAt(), input.expiresAt()
                    ).compareTo(Duration.ofDays(7)) > 0
                    || !input.expiresAt().isAfter(now)) {
                throw new IllegalArgumentException("Invalid scope or duration");
            }

            Request request = new Request(
                    "AR-LAB-" + nextRequestId++, authenticatedRequester,
                    input, s.version()
            );
            byIdempotencyKey.put(input.idempotencyKey(), request);
            return request;
        }

        void approve(String approverId, Request request) {
            if (request.status != Status.PENDING_APPROVAL) {
                throw new IllegalStateException("Not pending approval");
            }
            if (!"OWNER-CRM-LAB".equals(approverId)
                    || approverId.equals(request.requesterId)
                    || approverId.equals(request.input.subjectId())) {
                throw new SecurityException("Approver not authorized");
            }
            Subject current = requireEligible(request.input);
            if (current.version() != request.sourceVersionAtSubmit) {
                throw new IllegalStateException("Identity changed: review again");
            }
            request.approvedBy = approverId;
            request.sourceVersionAtApproval = current.version();
            request.status = Status.APPROVED;
        }

        Status fulfill(Request request) {
            if (request.status == Status.FULFILLED) {
                return request.status;
            }
            if (request.status != Status.APPROVED
                    && request.status != Status.SCHEDULED
                    && request.status != Status.FAILED
                    && request.status != Status.PENDING_VERIFICATION) {
                throw new IllegalStateException("Request cannot be fulfilled");
            }

            Subject current = subjects.get(request.input.subjectId());
            if (current == null || current.employment() != Employment.ACTIVE
                    || current.version() != request.sourceVersionAtApproval) {
                // A grant from a prior attempt might have applied even if ACK was lost.
                if (target.hasGrant(request.input)) {
                    request.status = Status.REVOKING;
                    target.revoke(request.input);
                    request.status = target.hasGrant(request.input)
                            ? Status.FAILED : Status.REVOKED;
                } else {
                    request.status = Status.CANCELLED;
                }
                return request.status;
            }
            requireEligible(request.input); // Re-evaluate policy.
            if (!now.isBefore(request.input.expiresAt())) {
                // Expiration may occur after an unverified grant.
                request.status = Status.REVOKING;
                target.revoke(request.input);
                request.status = target.hasGrant(request.input)
                        ? Status.FAILED : Status.REVOKED;
                return request.status;
            }
            if (now.isBefore(request.input.effectiveAt())) {
                request.status = Status.SCHEDULED;
                return request.status;
            }

            try {
                request.status = Status.PROVISIONING;
                if (!target.hasGrant(request.input)) {
                    target.grant(request.input);
                }
                request.status = Status.PENDING_VERIFICATION;
                if (target.hasGrant(request.input)) {
                    request.status = Status.FULFILLED;
                }
            } catch (RuntimeException e) {
                request.status = Status.FAILED;
            }
            return request.status;
        }

        Status expire(Request request) {
            if (now.isBefore(request.input.expiresAt())) {
                return request.status;
            }
            request.status = Status.REVOKING;
            target.revoke(request.input);
            request.status = target.hasGrant(request.input)
                    ? Status.FAILED : Status.REVOKED;
            return request.status;
        }

        void leaver(String subjectId, long sourceVersion) {
            Subject old = subjects.get(subjectId);
            if (old == null || sourceVersion <= old.version()) {
                throw new IllegalArgumentException("Stale or missing HR event");
            }
            putSubject(new Subject(
                    old.id(), old.department(), old.tenant(),
                    old.projects(), Employment.TERMINATED, sourceVersion
            ));
            for (Request request : byIdempotencyKey.values()) {
                if (!request.input.subjectId().equals(subjectId)) {
                    continue;
                }
                if (target.hasGrant(request.input)) {
                    request.status = Status.REVOKING;
                    target.revoke(request.input);
                    request.status = target.hasGrant(request.input)
                            ? Status.FAILED : Status.REVOKED;
                } else if (request.status != Status.REVOKED) {
                    request.status = Status.CANCELLED;
                }
            }
        }
    }

    public static void main(String[] args) {
        Instant start = Instant.parse("2026-11-24T02:00:00Z");
        MockTarget crm = new MockTarget();
        Service service = new Service(
                crm, Instant.parse("2026-11-24T02:05:00Z")
        );
        service.putSubject(new Subject(
                "EMP-LAB-017", "Support", "TENANT-LAB-01",
                Set.of("PROJECT-LAB-07"), Employment.ACTIVE, 16
        ));

        AccessInput input = new AccessInput(
                "FORM-REQUEST-001", "EMP-LAB-017",
                "CRM-Data-Export", "TENANT-LAB-01", "PROJECT-LAB-07",
                "Export weekly project report", start, start.plus(Duration.ofDays(7))
        );
        Request request = service.submit("EMP-LAB-017", input);
        System.out.println("Submit: " + request.status);

        try {
            service.approve("EMP-LAB-017", request);
        } catch (SecurityException expected) {
            System.out.println("Self-approval blocked");
        }
        service.approve("OWNER-CRM-LAB", request);
        System.out.println("Approved: " + request.status);

        crm.failNextGrant();
        System.out.println("First provision: " + service.fulfill(request));
        System.out.println("Retry provision: " + service.fulfill(request));
        System.out.println("Actual access: " + crm.hasGrant(input));

        Request replay = service.submit("EMP-LAB-017", input);
        System.out.println("Same request: "
                + request.requestId.equals(replay.requestId));

        service.advanceTo(start.plus(Duration.ofDays(7)).plusSeconds(1));
        System.out.println("Expiry: " + service.expire(request));
        System.out.println("Actual access: " + crm.hasGrant(input));

        AccessInput pendingInput = new AccessInput(
                "FORM-REQUEST-002", "EMP-LAB-017",
                "CRM-Data-Export", "TENANT-LAB-01", "PROJECT-LAB-07",
                "New task request",
                start.plus(Duration.ofDays(8)),
                start.plus(Duration.ofDays(9))
        );
        Request pending = service.submit("EMP-LAB-017", pendingInput);
        service.leaver("EMP-LAB-017", 17);
        System.out.println("Pending after Leaver: " + pending.status);
    }
}
~~~

### 8.2. Expected Output

~~~text
Submit: PENDING_APPROVAL
Self-approval blocked
Approved: APPROVED
First provision: FAILED
Retry provision: FULFILLED
Actual access: true
Same request: true
Expiry: REVOKED
Actual access: false
Pending after Leaver: CANCELLED
~~~

The program has several **intentional limitations** to keep focus on the workflow: it assumes the requester was verified by an external authentication layer; hardcoded approver in the lab; single target/entitlement; in-memory state; instant readback; no concurrent transactions, multi-role handling, or real tokens. **Do not deploy this code as-is as a production IAM service.**

### 8.3. Code Extension Tasks

1. Replace the hardcoded owner with an **EntitlementCatalog** storing owner, sensitivity tier, `maxDuration`, app mapping, and `policyVersion`.
2. Add genuine **PENDING_VERIFICATION**: the mock adapter accepts the command, yet readback does not initially show the grant; transition to FULFILLED only once the permission actually appears.
3. Add **revoke failure once**, keeping `EXPIRED_PENDING_REVOKE`/`FAILED` rather than prematurely setting `REVOKED` before confirming removal.
4. Add a **MOVER** transition changing department Support → Finance. Pending requests must be re-evaluated; active export grants must be revoked if policy no longer permits them.
5. Simulate a **service account** submitting a request with sponsor, owner, and scoped deploy access, without assuming workloads belong in HRIS like employees.
6. Prevent two workers from processing the same request simultaneously via optimistic locking/state versioning in durable storage or simulated compare-and-set.
7. Add audit events for SUBMITTED, APPROVED, PROVISIONING, FULFILLED, FAILED, and REVOKED.
8. Add a permission granted via **two paths** (group and direct ACL). Prove that removing one path alone is insufficient to revoke effective permission.

## 9. Connecting Access Requests to IdP, SSO, SCIM, and Authorization

### 9.1. Separating Component Responsibilities

| Component | Role in This Lab | Mistake to Avoid |
| --- | --- | --- |
| **IdP** | Principal authentication, identity state, groups, MFA | Assuming an IdP account grants all SaaS roles |
| **SSO (SAML/OIDC)** | Federated login into portal/apps | Assuming successful SSO login means entitlement is provisioned |
| **SCIM User/Group** | Create/update users and memberships where supported | Assuming SCIM decides business policy or deletes all tokens |
| **RBAC** | Baseline permissions by role | Using overly broad roles instead of scoped entitlements |
| **ABAC** | Status, tenant, project, contextual rules | Trusting client attributes or stale caches |
| **IGA/approval** | Request, approval, SoD, review workflows | Assuming approval equals completed provisioning |
| **Application API/ACL** | Enforces specific entitlements | Overlooking direct grants outside IdP groups |
| **PAM/JIT** | Controlled short-lived privilege | Granting permanent admin rights for temporary needs |

### 9.2. Example: SCIM Group Is a Step, Not the Conclusion

If CRM configures **CRM-Data-Export** via a Group, the adapter can add the member to the SCIM Group. However, **SCIM Group ID, User ID, group→role mapping, and app capabilities** must be verified against target documentation and data.

Illustrative payload showing member addition via SCIM PatchOp:

~~~http
PATCH /scim/v2/Groups/CRM-G-EXPORT HTTP/1.1
Content-Type: application/scim+json
Authorization: Bearer <CONNECTOR_CREDENTIAL>

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "add",
      "path": "members",
      "value": [
        {"value": "CRM-U-017"}
      ]
    }
  ]
}
~~~

This is a **protocol example**, not a ready-to-run production command. CRM decides final permissions. If CRM does not support SCIM Groups or export roles are assigned via a separate API, the adapter must use the appropriate path. Afterward, read back both Group membership **and** actual `customers:export` access in the app.

### 9.3. Revoking SCIM Permissions and Direct ACLs

When access expires, you may need to **remove SCIM Group membership**, **revoke roles via app APIs**, **delete direct ACLs**, and check whether **tokens/sessions** still carry export rights. Do not treat a single Group-removal success response as proof that all effective access is blocked.

For apps unable to enumerate all entitlements, establish an **alternative verification method** with an owner and document the limitation. Never mark VERIFIED just because a manual ticket was opened.

### 9.4. Temporary Access and Unexpired Tokens

An already issued access token carrying an export scope may continue being accepted by resource servers until expiry unless fresh state checks or revocation mechanisms exist. If **immediate revocation** is required, define the concrete mechanism: token revocation, introspection/deny-list, resource-server policy checks, session termination, or other target-supported containment. Document technical limits and actual time-to-revoke.

## 10. Threat Modeling and Security Testing of Access Requests

Access requests are an especially sensitive surface because they **can create new privileges**. Flaws in requester authentication, approver selection, or state handling can turn the portal into a privilege escalation path.

### 10.1. Assets to Protect

- **Identity and HR state:** prevent requesters from impersonating others or self-declaring active status.
- **Entitlement catalog:** prevent clients from injecting arbitrary roles/permissions outside the catalog.
- **Approval records:** prevent requesters from modifying `approvedBy` or `APPROVED` state.
- **Provisioning credentials:** secrets for IdP/SCIM/APIs kept in a secret manager with least privilege.
- **Target account mappings:** prevent altering `subjectId`/`targetAccountId` to provision someone else.
- **Audit trail:** prevent unauthorized users from editing or deleting approval and fulfillment evidence.
- **TTL and revocation jobs:** prevent extending `expiresAt` post-approval without re-review.

### 10.2. Threat and Control Matrix

| Threat | Failure Scenario | Control |
| --- | --- | --- |
| **Self-approval** | Requester spoofs `approverId` in body | Server resolves approver from registry, checks authenticated principal |
| **IDOR/BOLA** | Changing `subjectId` in request to ask for another user | Verify requester–beneficiary relationship and delegation rights |
| **Role injection** | Client submits unlisted `SuperAdmin` entitlement | Entitlement allowlist + policy engine |
| **Scope escalation** | Approved for tenant A, adapter grants all tenants | Immutable approved scope; exact-scope readback |
| **Time manipulation** | Modifying `expiresAt` for indefinite access | Max TTL, re-review on edit, verified expiry jobs |
| **Approval replay** | Reusing an approved decision for a new request | Bind approval to `requestId`, subject, scope, expiry, policy version |
| **Stale identity** | Leaver after approval, grant job still runs | Re-check latest source state before execution/retry |
| **SoD bypass** | Creating and approving payments across two roles | Static and dynamic SoD at business layer |
| **Target drift** | App admin grants direct ACL outside portal | Reverse reconciliation from target and access reviews |
| **Connector compromise** | Provisioning credential holds broad admin rights | Least privilege, secret rotation, auditing, alerting |
| **Audit tampering** | Editing `approvedBy` or `verifiedAt` records | Access control, tamper-resistant logs, correlation IDs |
| **Information disclosure** | Portal exposes others' requests | Object-level authorization on list/detail APIs |

### 10.3. Endpoint Security Checklist

- [ ] Request creation API takes requester from authenticated context, ignoring client-supplied `requesterId`.
- [ ] Request view/edit/cancel APIs enforce object- and role-level authorization, not just login.
- [ ] Approval API verifies the approver holds authority **at decision time**.
- [ ] Reject client-supplied `requestStatus`, `approvedBy`, `fulfillmentResult`, or `verifiedAt`.
- [ ] Input entitlement, resource, and scope are validated against allowlist/catalog and trusted sources.
- [ ] Time parameters include timezones and are validated against TTL policies.
- [ ] Fail closed if the policy engine errors, lacks essential data, or returns ambiguous results.
- [ ] API distinguishes self-service requests from authorized **on-behalf-of** requests.
- [ ] Grant/revoke operations use idempotency and pre-retry authorization checks.
- [ ] Logs exclude passwords, raw access tokens, private keys, and unnecessary PII.

### 10.4. Privilege Bypass Test Scenario

**Scenario:** An is requesting `CRM-Data-Export`. Another user, Binh, changes `subjectId` in the request API to `EMP-LAB-017` and tries submitting for An.

If portal policy is self-service only, the API must return **unauthorized**, even though Binh is legitimately logged in. If business rules allow managers to request for reports, the server must verify **Binh is actually An's authorized manager/sponsor** from a trusted source rather than trusting a `managerId` field sent by Binh.

## 11. Linking Access Requests to Joiner–Mover–Leaver

Every request has a **lifecycle dependent on identity state**. Systems should re-evaluate policy at decision and execution times rather than relying solely on state at submission time.

### 11.1. Joiner: Baseline vs. Additional Access

| Stage | New Hire State | Access Request Rule |
| --- | --- | --- |
| HR verifies new hire | Has `subjectId`, `startAt`, manager | Accounts/requests may be staged per policy |
| Before `effectiveAt` | Not yet allowed real data access | Do not provision before permitted time |
| At `effectiveAt` | ACTIVE per authoritative source | Grant standard roles; extra requests still need approval |
| Joiner cancelled | Valid relationship revoked | Cancel pending requests, revoke any mis-provisioned access, reconcile |

Critically, **Joiners do not inherit every work permission from a vague role**. Sensitive rights like export, payments, or production deploy require dedicated access requests, approvals, and expirations.

### 11.2. Mover: New Access Must Not Accumulate with Old Access

When An transfers Support → Finance:

1. HRIS emits Mover with a new **sourceVersion**, effective timestamp, and updated attributes.
2. Policy recomputes **desiredEntitlements** via RBAC/ABAC.
3. Pending `CRM-Data-Export` requests are re-evaluated; if An is no longer eligible, cancel or reject.
4. Active export permissions granted before Mover enter revocation if no longer justified—**do not wait for expiresAt**.
5. New `Finance-Report-Viewer` requests are evaluated under current policy; SoD conflicts are checked.
6. Reconcile effective access in CRM and Finance, including direct grants and tokens if needed.

### 11.3. Leaver: Block New Grants and Revoke Existing Grants

When HRIS confirms an effective Leaver:

- **Pending/Approved unprovisioned:** cancel or block; every grant retry job must inspect latest source state before running.
- **Provisioning in flight:** track unfinished jobs, cancel/halt if possible, and reconcile after racing jobs.
- **FULFILLED:** trigger revocation; disable app account or remove entitlements/ACLs, handle tokens/sessions per target capability, and read back.
- **Service accounts:** transfer owner or decommission valid workloads; do not leave a Leaver's personal PAT as pipeline access.
- **Audit:** record required block time, actual time access ceased, and any targets remaining PARTIAL/UNKNOWN.

**Principle:** a request APPROVED yesterday does not override a LEAVER state effective today.

### 11.4. Auto-Expiration and Access Review Outcomes

Every temporary permission requires an enforced revocation trigger:

~~~mermaid
flowchart LR
    GRANTED["Access FULFILLED"] --> TRIGGER{"Expiry / Mover / Leaver / Review"}
    TRIGGER --> REVOKE["Revoke via group / ACL / API"]
    REVOKE --> READBACK["Read back effective permission"]
    READBACK -->|Scope access gone| VERIFIED["REVOKED"]
    READBACK -->|Still active or unclear| EX["FAILED/UNKNOWN + Owner"]
    EX --> REVOKE
~~~

A permission that has "expired on paper" yet still works in the application is **residual access**. If policy demands immediate revocation but the target does not support it, state the lag, containment mechanism, and risk acceptor—never falsely report REVOKED.

### 11.5. Service Account / Workload Access

For **workload identities**, the requester may be an authorized engineer or automation platform, while the beneficiary is a **service principal**, not an employee. Policy defines owner, scope, environment, project, TTL, and revocation path. If the owner departs, reassign ownership and review credentials; do not blindly delete production workloads, nor leave orphaned personal PATs active.

## 12. Project Test Matrix

Create dummy test data for An, Binh, the CRM data owner, and a workload. Each case must record **Input, Expected, Actual, PASS/FAIL, and evidence reference**. When readback returns no data, record **UNKNOWN** rather than treating an API call success as verification.

| ID | Scenario | Expected |
| --- | --- | --- |
| **AR-01** | An ACTIVE, requests export for valid tenant/project/7 days | PENDING_APPROVAL; no access before approval |
| **AR-02** | An resends same idempotency key and payload | Returns same request, no duplicate created |
| **AR-03** | Same key with different payload | Reject idempotency key reuse |
| **AR-04** | An does not belong to requested project | Denied by ABAC |
| **AR-05** | Logged-in user requests unlisted catalog entitlement | Denied; no provisioning |
| **AR-06** | Requested duration exceeds max TTL | Denied or requires duration reduction |
| **AR-07** | `expiresAt` not after `effectiveAt` | Request rejected |
| **AR-08** | An attempts to approve own request | Self-approval denied |
| **AR-09** | Binh (not CRM owner) attempts to approve | Denied for lack of authority |
| **AR-10** | Valid data owner approves exact scope | APPROVED, approver/policy audited |
| **AR-11** | Newly APPROVED request not yet provisioned | Access still inactive; not FULFILLED |
| **AR-12** | Connector grant fails on first attempt | FAILED/PENDING, retry/owner tracked |
| **AR-13** | Connector retry after transient error | FULFILLED when readback matches |
| **AR-14** | SCIM accepts request but app lacks role | PENDING_VERIFICATION |
| **AR-15** | App grants broader role than approved scope | Not FULFILLED, drift detected |
| **AR-16** | Client edits `subjectId` to request for someone else | Blocked without delegation authority |
| **AR-17** | Client sends fake `approvedBy`/status | Server ignores/rejects, no grant |
| **AR-18** | Viewer attempts to call export endpoint | Backend DENY |
| **AR-19** | An exports in right tenant but wrong project | Backend DENY per object/ABAC |
| **AR-20** | Access expires | Revoked and read back, status REVOKED |
| **AR-21** | Revoke fails, direct ACL remains | EXPIRED_PENDING_REVOKE/FAILED, not REVOKED |
| **AR-22** | HR emits Mover to Finance while pending | Re-evaluated; invalid CRM access cancelled |
| **AR-23** | Mover while export access is active | Revoked if no longer justified, verified |
| **AR-24** | Leaver after approval but before provisioning | No grant; request cancelled/blocked |
| **AR-25** | Grant retry after Leaver v18 from request v17 | Not activated; target reconciled |
| **AR-26** | Leaver done but app export token still valid | Offboarding not claimed complete |
| **AR-27** | Admin grants direct ACL outside portal | Reconciler detects drift |
| **AR-28** | Finance privilege conflicts with SoD | Blocked or routed to approved exception |
| **AR-29** | Workload requests overly broad Deploy-Production | Blocked by scope and owner |
| **AR-30** | Manual task created but app unchanged | Not VERIFIED; awaits owner confirmation |

### 12.1. Example Report for Two Cases

~~~yaml
testCase: AR-08
subjectId: EMP-LAB-017
input: "Requester tries to approve own CRM-Data-Export request"
expected: "DENY approval, no provisioning"
actual: "DENY"
result: PASS
evidenceRef: "lab://audit/AR-08"
~~~

~~~yaml
testCase: AR-21
subjectId: EMP-LAB-017
input: "Expiry job fails to remove direct ACL"
expected: "Not REVOKED; exception with owner"
actual: "FAILED; CRM direct ACL still active"
result: PASS
exceptionOwner: "crm-application-owner"
evidenceRef: "lab://audit/AR-21"
~~~

The **actual/result/evidenceRef** fields above are illustrative examples showing what to document, **not proof that tests were executed**. In practice, replace them with real observations from your authorized lab.

## 13. Runbook: Handling Incomplete Requests

When an access request fails to transition as expected, do not blindly click retry repeatedly. You must know **whether actual permissions already exist** to avoid over-provisioning, accidental deletions, or prematurely closing requests.

### 13.1. General Handling Procedure

1. **Identify request:** `requestId`, `subjectId`, entitlement, target, scope, status, `effectiveAt`/`expiresAt`, approver.
2. **Check source:** is identity still active? Are there newer Mover/Leaver events? Is the contract or sponsor still valid?
3. **Check decision:** valid owner approval, no SoD violation, policy version still applicable?
4. **Read back target:** does the entitlement actually exist with the right scope/TTL? Are there other grant paths?
5. **Classify failure:** transient error, bad mapping, missing connector privilege, offline target, invalid approval, stale policy, or out-of-band grant?
6. **Containment:** if over-privileged, prioritize narrowing/blocking erroneous access under authorized procedures.
7. **Remediation:** idempotent retry, fix mapping, re-approve, revoke erroneous grant, or assign manual task.
8. **Verify and close:** mark FULFILLED/REVOKED only after readback; unresolved issues remain in exception status with owner, deadline, and evidence.

### 13.2. Common Troubleshooting Table

| Symptom | Possible Cause | What to Read Back? | Action |
| --- | --- | --- | --- |
| Request APPROVED but no access | Job hasn't run, SCIM/API error, bad mapping | App user, role, group, target job | PENDING/FAILED; safe retry or app owner |
| Adapter returns 200 but role missing | Async app processing or wrong account mapped | Actual user ID/entitlement | PENDING_VERIFICATION, reconcile again |
| Role active but wrong tenant/project | Broad scope mapping or policy bug | Effective entitlement and resource scope | Revoke/narrow immediately per risk, investigate |
| Requester could self-approve | Authorization or owner registry bug | Audit authenticated principal and decision | Block approval path, revoke bad grant, fix control |
| Request REJECTED yet access exists | Manual grant or stale event | Direct ACL, group, token scope | Investigate grant path and revoke unjustified access |
| Expired permission still works | Scheduler failure, incomplete revoke, old token | Role, ACL, session/token | EXPIRED_PENDING_REVOKE and remediation |
| Mover done but old access remains | Old role/direct grant not removed | Effective permissions in old app | Revoke and verify, don't just edit HRIS |
| Leaver done but old grant job retries | Missing `sourceVersion`/concurrency check | Job queue, HR source, actual grant | Block stale grant, re-revoke, add tests |
| Manual task closed but app unchanged | Missing execution evidence | Console/app API or independent verification | Reopen/escalate, do not mark VERIFIED |
| App offline during revocation | No readback/revocation path | Existing containment controls | Hold PARTIAL/UNKNOWN with owner, contain as needed |

### 13.3. Two States to Distinguish

**PENDING_VERIFICATION:** orchestration requested the change, but the final state is unknown. Never infer success or failure before readback completes.

**FAILED/PARTIAL:** pinpoints which step failed or partially succeeded across targets. If an access package spans both CRM and Finance, one VERIFIED target does not make the whole request FULFILLED while the other stays FAILED. Track status **per target**, not via a single workflow-wide boolean.

### 13.4. Example Exception Ticket

~~~yaml
exceptionId: AR-EX-LAB-07
requestId: AR-LAB-2026-0041
subjectId: EMP-LAB-017
targetSystem: crm-lab
entitlement: CRM-Data-Export
expected: "Role scoped to PROJECT-LAB-07"
observed: "SCIM group updated; app role not yet visible"
workflowStatus: PENDING_VERIFICATION
owner: crm-application-owner
riskClass: HIGH
nextAction: "Read back app role and inspect group mapping"
dueAt: "2026-11-24T10:00:00+07:00"
verifiedAt: null
~~~

This is an example ticket only. When the discrepancy is **excess access**, on-call staff must prioritize blocking or reducing scope per runbook rather than waiting passively for retries.

## 14. Audit Trail, Access Review, and Metrics

An access request may be audited months later. You must be able to prove: **who requested, who approved, exact approved scope, which policy version applied, when it was provisioned, when read back, when expired, and who revoked it**.

### 14.1. Minimum Audit Events

| Event | Key Data |
| --- | --- |
| `REQUEST_SUBMITTED` | `requestId`, requester, beneficiary, entitlement, scope, `createdAt` |
| `POLICY_EVALUATED` | `sourceVersion`, `policyVersion`, rule, result |
| `APPROVAL_REQUESTED` | Approver role/owner, deadline, requested permission and scope |
| `APPROVAL_DECIDED` | Authenticated approver, decision, reason, `decidedAt` |
| `PROVISION_REQUESTED` | `targetAccountId`, action, `correlationId`, desired scope |
| `PROVISION_ACKNOWLEDGED` | API response class, retry count, timestamp |
| `ENTITLEMENT_VERIFIED` | Actual role/ACL/expiry, target, `verifiedAt` |
| `EXPIRY_TRIGGERED` | `expiresAt`, reason, target grants to revoke |
| `REVOCATION_VERIFIED` | Final effective state, `verifiedAt` |
| `LIFECYCLE_CHANGED` | JML `eventId`, `sourceVersion`, cancel/revoke actions |
| `EXCEPTION_OPENED/RESOLVED` | Target, owner, risk, deadline, closure evidence |

### 14.2. Example Event Sequence Audit

~~~json
{
  "requestId": "AR-LAB-2026-0041",
  "subjectId": "EMP-LAB-017",
  "entitlementId": "CRM-Data-Export",
  "resourceScope": "TENANT-LAB-01/PROJECT-LAB-07",
  "requester": "EMP-LAB-017",
  "policyVersion": "iam-lab-v3",
  "sourceVersionAtApproval": 16,
  "approval": {
    "approver": "OWNER-CRM-LAB",
    "decision": "APPROVED",
    "decidedAt": "2026-11-23T10:00:00+07:00"
  },
  "provisioning": {
    "target": "crm-lab",
    "targetAccountId": "CRM-U-017",
    "result": "VERIFIED",
    "verifiedAt": "2026-11-24T09:02:00+07:00"
  },
  "expiry": "2026-12-01T09:00:00+07:00",
  "revocation": {
    "result": "VERIFIED",
    "verifiedAt": "2026-12-01T09:01:00+07:00"
  }
}
~~~

This is an **illustrative record**, not output from an actual run. Production requires tamper-protected event logs or evidence stores tracking **before/after states**; minimize PII and never store passwords, raw PATs, access tokens, private keys, or session cookies.

### 14.3. Access Review Is More Than Clicking Confirm

An access review campaign may conclude:

- **KEEP:** access remains justified, continue until next review.
- **REVOKE:** access is no longer needed; execute revocation and readback.
- **REDUCE_SCOPE:** narrow tenant/project, update actual grant.
- **REQUEST_EVIDENCE:** missing owner, business justification, or usage data.

For every **REVOKE** decision, link the reviewer decision to the **revocation job** and **verifiedAt**. If the reviewer revoked access yet the app still permits usage, the review campaign failed to remediate the drift.

### 14.4. Metrics to Track

| Metric | Operational Definition | Caveat |
| --- | --- | --- |
| **Request approval latency** | Time from SUBMITTED to valid decision | Do not merge with provisioning time |
| **Grant fulfillment latency** | From approved/effective time to target verification | HTTP ACK alone is insufficient |
| **Approval rejection rate** | Share of requests denied by policy/approvers | Break down by reason |
| **Excessive access rate** | Share of targets holding rights beyond approved scope/role | Requires actual effective entitlements |
| **Expired grant count** | Grants still active past `expiresAt` | Do not count request expiry dates alone |
| **Mover stale entitlement** | Old rights still active after Mover and SLA | Check direct grants too |
| **Leaver outstanding requests** | Pending/approved/provisioning requests uncancelled or granting | Must block stale jobs |
| **Reconciliation drift** | Desired vs. actual mismatches in IdP/apps | Distinguish missing vs. excess access |
| **Manual task overdue** | App-owner tasks past deadline | Track readback capability too |
| **Exception remediation** | Share of discrepancies verified remediated | Closing ticket does not replace `verifiedAt` |

Design denominators, measurement points, app scope, and SLAs by risk. **No single SLA** fits every permission, organization, or application.

## 15. Project Grading Rubric and Handover Checklist

Self-score on a **0–3** scale: **0** missing; **1** described only; **2** implemented without full verification; **3** verified results, negative tests, and clear evidence.

| Criterion | Indicator for 3 Points |
| --- | --- |
| **Request schema** | Authoritative fields, stable `subjectId`, scope, timestamps, idempotency |
| **Authentication/authorization portal** | Blocks unauthorized on-behalf-of requests; ignores client-asserted roles |
| **Entitlement catalog** | Roles, owners, risk tiers, TTL, `policyVersion`, and revocation paths |
| **RBAC/ABAC** | Accurate permission and tenant/project enforcement; fail closed on missing attributes |
| **Approval and SoD** | Blocks self-approval, wrong owners, conflicting roles, and stale approvals |
| **Provisioning** | Adapter enforces exact rights and scope; idempotent with readback |
| **JML hooks** | Joiner pre-hire, Mover re-evaluation, Leaver request cancellation and revocation |
| **Expiry/revocation** | Real revocation, handles direct ACLs/tokens, and verifies removal |
| **Distributed failures** | Connector timeout/async ACKs do not produce fake FULFILLED states |
| **Security tests** | Negative tests for IDOR, role injection, self-approval, and cross-tenant |
| **Auditability** | Traceable request → decision → target → actual → revoke |
| **Handover docs** | Others can run dummy data and reproduce tests |

**Illustrative max score: 36 points.** This is a self-study rubric, not a formal certification standard.

### 15.1. Pre-Completion Checklist

- [ ] Uses only dummy data and authorized environments.
- [ ] Requester derived from authenticated principal and authorized for the beneficiary.
- [ ] Client cannot set `approver`, `approvalStatus`, `policyVersion`, or `verifiedAt`.
- [ ] Entitlement selected from catalog with valid scope and TTL.
- [ ] RBAC/ABAC relies on authoritative sources and checks SoD.
- [ ] Sensitive permissions are approved by an **independent** authorized owner.
- [ ] Before granting or retrying, re-verify identity, `sourceVersion`, and `effectiveAt`.
- [ ] Never provision rejected, cancelled, or expired requests.
- [ ] IdP/SSO is not mistaken for holding all application permissions.
- [ ] SCIM/API maps users/groups accurately and verifies effective app roles.
- [ ] Real readback performed; API ACK alone never becomes FULFILLED.
- [ ] Access works only within scope/tenant/project; out-of-scope tests return DENY.
- [ ] Expiry, Mover, Leaver, and access reviews all trigger revocation.
- [ ] Access revoked across all in-scope grant paths, including direct ACLs.
- [ ] Active tokens/sessions checked within application capabilities.
- [ ] Retries/duplicate requests create no extra roles or accounts.
- [ ] Newer Leaver blocks grants from older requests/Movers.
- [ ] Connector errors or open manual tasks have owners and deadlines.
- [ ] Audit trail contains no secrets; includes policy version, approver, and `verifiedAt`.
- [ ] Includes positive/negative test suite and documented simulation limitations.

### 15.2. Common Design Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Request creation provisions immediately | Bypasses approval/SoD | Separate state machine and execution privilege |
| Client-supplied approver ID | Self-approval / privilege escalation | Owner registry and authenticated approver |
| Storing roles without resource scope | Cross-tenant/project bypass | Entitlement + resource + action + context |
| Relying only on IdP groups | Misses direct ACLs and tokens | Two-way reconciliation at applications |
| Recording APPROVED as complete | Provisioning may not have run | Separate approval from verified fulfillment |
| Expiry is just a DB column | Access lingers past deadline | Scheduler/revoker and readback |
| Request retries after Leaver | Re-grants access to departed user | `sourceVersion` checks and safe orchestration |
| Treating all grants of an entitlement as one flag | Revoking request A strips valid access from request B | Track grant provenance and compute merged desired state |
| Enforcing permissions only in UI | APIs can be called directly to bypass | Backend PEP/authorization |

**Key extension point:** the Java program in Section 8 assumes one entitlement corresponds to one grant. If **two valid access requests grant the same entitlement**, expiring request A must not strip request B's valid access while B remains justified. Production designs must track **grant provenance**, compute merged desired state from all active justifications, and revoke the target grant only when no valid basis remains.

## 16. Next Steps and Summary

After completing the single-entitlement lab, try these advanced challenges:

1. **Access package:** one request bundling CRM-Viewer and Finance-Report-Viewer with per-target state. One failing target makes the request PARTIAL, not fully FULFILLED.
2. **Multi-stage approval:** manager confirms need, data owner sets scope, Security checks SoD; prevent requesters from altering sequence.
3. **Delegated requests:** managers request for staff, sponsors for contractors, Platform Owners for workloads; each relationship verified from trusted sources.
4. **Temporal policy:** permissions open only after `effectiveAt` and revoke after `expiresAt`; handle delayed schedulers, restarts, and timezone-aware timestamps.
5. **Grant provenance:** multiple requests for the same permission, distinguishing retained valid rights from revocable ones.
6. **Distributed provisioning:** IdP group succeeds while SaaS role fails; retry/backoff, rate limits, idempotency, and reconciliation.
7. **Approver changes:** owner transfers or leaves while request is pending; workflow reroutes to a qualified approver.
8. **JML race conditions:** stale Mover arrives after Leaver; old approvals never resurrect access.
9. **Access review:** periodic certification, remediation when owners choose revoke, and `verifiedAt` verification.
10. **Service identity:** replace personal PATs with workload identities having owners, scope/TTL, and decommissioning paths.

### 16.1. End-of-Project Questions

Answer for yourself:

- How does an **approved** access request differ from an **effective** entitlement?
- Why must requesters never arbitrarily specify approvers or beneficiaries?
- When the SCIM group is updated but the app does not yet show the role, what is the proper status?
- If access expired yet a direct ACL remains in the app, may you record REVOKED?
- When a user Movers or Leavers while a request is pending, what must the system check before retrying?
- If two requests grant the same permission, how can revoking one affect the remaining valid access?
- What evidence lets an auditor link requester, approver, policy, target, and actual effective access?

### 16.2. Conclusion

The **Create Access Request** project shows that access management is not a standalone "add user to group" action. A reliable workflow preserves the chain:

**Trusted identity → Clear need and scope → RBAC/ABAC/SoD policy → Authorized approval → Scoped target provisioning → Effective access readback → Revocation upon lost basis → Auditing.**

Within the IAM lifecycle, **Joiner** stages least-privilege rights on time, **Mover** forces re-evaluation of pending requests and old grants, and **Leaver** blocks pending requests while revoking existing access. IdP/SSO provides authentication, SCIM/APIs sync accounts and entitlements, and reconciliation reveals how **actual permissions** differ from approved ones. When you can demonstrate **successful requests, rejections, connector failures, expirations, and mid-flight Leavers** with verified evidence, you have mastered the core capability: **not just requesting access, but governing permissions from creation through termination**.
