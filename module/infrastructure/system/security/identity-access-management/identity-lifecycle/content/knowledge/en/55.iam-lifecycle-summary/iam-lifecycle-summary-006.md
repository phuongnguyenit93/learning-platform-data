# Next Steps After the IAM Lifecycle

> **Chapter:** IAM Lifecycle Summary  
> **Direction:** Turn identity lifecycle management knowledge in **Identity and Access Management (IAM)** into the ability to design, implement, test, and operate real systems. Content continues from **Joiner–Mover–Leaver (JML)**, identity verification, access grant/revoke, **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing **residual access**.

## 1. What to Learn After Mastering the Identity Lifecycle?

After studying the IAM lifecycle, learners can typically explain that **Joiner** creates accounts/access for new hires, **Mover** updates and revokes old access, and **Leaver** blocks access when a relationship ends. The next step is proving these concepts with a working design and verifiable evidence.

A good IAM system does not stop at "create user succeeded". For every event, it must answer:

1. **Source:** Where did the event come from, how is the subject verified, and is the effective timestamp trustworthy?
2. **Decision:** Which policy determines valid access, and who is accountable for approval?
3. **Execution:** How must the IdP, apps, cloud, local accounts, tokens, and service identities change?
4. **Reconciliation:** Does actual state match target state, and do any other access paths remain active?
5. **Evidence:** Can you explain who did what, where, why, and when, including open errors?

Shift learning goals from **memorizing terminology** to **building a measurable and repeatable control loop**. You do not need a commercial IAM platform to start; you can simulate everything using dummy data, test APIs, and an IdP in an authorized lab environment.

### 1.1. Expected Outcomes of the Roadmap

| Level | What Can You Do? | Concrete Evidence |
| --- | --- | --- |
| **Explain** | Distinguish identity, account, credential, role, entitlement, token, and session | Annotated diagram of authentication and provisioning paths |
| **Apply** | Determine target permissions for a Joiner/Mover/Leaver | Policy table, permission matrix, and diff calculation results |
| **Implement** | Build workflows updating accounts/permissions with error handling | Program or simulation of event → desired → actual |
| **Verify** | Run tests for grants, revocations, retries, and out-of-order events | Test results and actual permission snapshots |
| **Operate** | Handle connector failures, offline apps, residual access, overdue reviews | Runbooks, alerts, exception records, and metrics |
| **Design** | Justify choices of IdP, SCIM/API, RBAC/ABAC, and recovery plans | Architecture docs, trust boundaries, and design decisions |

You do not need to learn everything at once. Pick your next level based on what you **can build and verify**, rather than the number of concepts read.

## 2. Self-Assessment Before Choosing the Next Lesson

Use the table below as an initial skill gauge. Score **0** if you cannot explain it yet, **1** if you can explain it without practice, **2** if you have practiced it with results, and **3** if you can explain errors and remediation backed by evidence.

| Competency | Self-Check Exercise |
| --- | --- |
| **Identity source** | Why shouldn't email be the sole ID? How are rehires handled? |
| **JML** | Given a Mover event, can you find new access, old access, and when changes must happen? |
| **IdP & SSO** | Can you explain the difference between an IdP session, an app session, and an access token? |
| **SCIM & provisioning** | Can you determine an app's ability to create, update, disable, and query accounts? |
| **RBAC & ABAC** | Can you design minimal roles and conditions restricting by tenant/team/data? |
| **Effective access** | When removing one group leaves a permission intact, can you find direct grants or other paths? |
| **Service identity** | Can you identify owner, scope, and credential revocation for a pipeline? |
| **Distributed errors** | Can you prevent a stale Mover job from re-granting access after Leaver? |
| **Reconciliation** | Can you prove actual app permissions match approved permissions via readback? |
| **Auditing** | Can you trace `eventId`, `policyVersion`, approver, target, and completion time? |

The illustrative maximum score is **30**. This score is solely for self-tracking, not a certification or official benchmark. Pick **two or three lowest-scoring rows** to schedule practice.

### 2.1. If Foundations Still Feel Shaky

Redo three small exercises:

1. Draw the path from **HRIS/sponsor → IAM/IGA → IdP → SCIM/API → application → audit**, marking clearly what is an event, what is a decision, and what is actual state.
2. Build an access table for **Support, Finance, and admin roles** with at least one constraint preventing transaction self-approval.
3. Explain a Leaver disabled in the IdP who still holds a SaaS session and a personal PAT: what access remains, who is accountable, and how to check?

If you can complete all three and state the limits of your evidence, you have enough foundation to build the lab.

## 3. Four-Stage Practice Roadmap

Durations below are simply **suggestions for pacing** and can be shortened or extended based on experience, lab scale, and available time. Advance to the next stage once exit criteria are met without waiting for a fixed number of days.

| Stage | Focus | Deliverables to Build | Stage Exit Criteria |
| --- | --- | --- | --- |
| **A. Modeling** | Identity source, JML states, access matrix, and owners | Event schema, role catalog, lifecycle diagram | Verbally walk through at least three JML scenarios |
| **B. Integration & execution** | IdP, SSO, SCIM/API provisioning, RBAC/ABAC | Simulated workflow and two test target systems | Every grant/revoke can read back target state |
| **C. Failure control** | Idempotency, retries, out-of-order events, residual access | Test suite and reconciliation mechanism | Errors do not create duplicate accounts or bad re-grants |
| **D. Operations & audit** | Access reviews, service identity, KPIs, runbooks | Dashboard/report, audit trail, runbook | Every open exception and its owner can be explained |

~~~mermaid
flowchart LR
    A["A. Modeling<br/>Events + policy"] --> B["B. Execution<br/>IdP + app + provisioning"]
    B --> C["C. Testing<br/>Errors + residual access"]
    C --> D["D. Operations<br/>Reconciliation + audit"]
    D --> E["Capstone Project<br/>End-to-end JML"]
    E -->|Improve via metrics| A
~~~

Every stage shares one check question: **"If an access change fails or arrives late, do we know the final effective access and can we bring the system back to the right state?"**

## 4. Stage A — Modeling Identity and Access

### 4.1. Build a Minimal Data Model

Pick a hypothetical scenario: a company with employees, contractors, a CRM, and a finance app. Use entirely synthetic data; avoid real HR information.

| Entity | Suggested Fields | Purpose |
| --- | --- | --- |
| **Identity** | `subjectId`, `type`, `status`, `managerId`, `sponsorId`, `department` | Know who the subject is and their relationship |
| **LifecycleEvent** | `eventId`, `subjectId`, `eventType`, `effectiveAt`, `sourceVersion` | Track changes with origin, ordering, and timing |
| **AccountLink** | `subjectId`, `targetSystem`, `targetAccountId` | Correlate one subject across multiple accounts |
| **Entitlement** | `entitlementId`, `resource`, `action`, `scope`, `riskTier` | Define grantable permissions |
| **RolePolicy** | `role`, `entitlementIds`, `conditions`, `version` | Compute desired access |
| **Approval** | `requestId`, `approver`, `decision`, `scope`, `expiresAt` | Justify access outside standard roles |
| **ProvisioningTask** | `eventId`, `target`, `desiredState`, `status`, `attempts` | Dispatch work and handle per-target errors |
| **Evidence** | `eventId`, `target`, `actualState`, `verifiedAt`, `owner` | Prove outcomes and discrepancies |

Note three modeling rules:

- **`subjectId`** must be immutable; email, display name, department, and manager are mutable attributes.
- **`effectiveAt`** must include timezone information; do not confuse webhook arrival time with business effective time.
- **`targetAccountId`** may differ from `subjectId`, as IdPs and SaaS apps often have their own account keys.

### 4.2. Practice Event Sample

~~~json
{
  "eventId": "HR-LAB-0007",
  "subjectId": "EMP-LAB-042",
  "eventType": "MOVER",
  "effectiveAt": "2026-12-05T09:00:00+07:00",
  "sourceVersion": 12,
  "employmentStatus": "active",
  "attributes": {
    "department": "Finance",
    "role": "Finance-Analyst",
    "managerId": "EMP-LAB-009"
  }
}
~~~

The data above is strictly for learning; this is a **custom business envelope**, not a standard SCIM JSON schema. Add Joiner, Mover, and Leaver events for the same `subjectId`, along with one duplicate event and one late-arriving event.

### 4.3. Design a Testable Permission Matrix

| Role | CRM Tickets | Financial Reports | Payment Approval | Customer Data Export |
| --- | --- | --- | --- | --- |
| **Support-Agent** | Read/edit team tickets | No | No | No |
| **Finance-Analyst** | No | Read within tenant scope | No | No |
| **Payment-Approver** | No | Read within business scope | Approve within scope, SoD checked | No |
| **Data-Exporter** | Only on separate request | Per approved scope | No | Time-bound, data owner approved |

Next, define a sample ABAC policy: the subject must be active, **`subject.tenantId` equals `resource.tenantId`**, the device meets required posture, and the resource is within assigned scope. Roles are only **one part** of the access decision.

### 4.4. Self-Check Questions for Stage A

1. If an employee moves from Support to Finance, which permission set must be **revoked**, and which **granted**?
2. If a user changes email, does the CRM account linked to their identity get duplicated?
3. If an app lets multiple groups grant the same permission, what else must be checked when removing one group?
4. If a user both creates and approves the same transaction, does the SoD policy block at role assignment or at transaction execution?

**Completion evidence:** full-field model table, three JML events, one policy version, and a permission matrix with positive/negative test cases.

## 5. Stage B — Connecting IdP, SSO, and Provisioning

This stage separates three frequently conflated concerns:

- **Authentication:** IdP/SSO answers who is logging in and whether credentials and MFA are valid.
- **Provisioning:** SCIM/API or manual tasks create, update, and deactivate accounts.
- **Authorization:** target systems evaluate roles, ACLs, attributes, actions, and resources.

### 5.1. Lab 1 — One Account, Two Applications

Set up or simulate:

1. **Mock HR source** emitting Joiner/Mover/Leaver events.
2. **IdP** storing accounts, user status, and groups; can be mocked in the lab.
3. **Mock CRM** supporting user create, update, disable, and role readback.
4. **Mock Finance app** maintaining separate entitlements and a permission-read API.
5. **IAM orchestrator** receiving events, computing desired state, and calling each target.
6. **Audit store** recording request IDs, outcomes, and readback.

You do not need a full UI yet; a CLI or automated request suite suffices to learn the data flow. However, you must be able to inspect **actual accounts and permissions** in both target systems.

### 5.2. Lab 2 — Put SSO and SCIM in Their Right Roles

Implement these scenarios:

- User can **log in via OIDC/SAML through the IdP**, yet the app has not provisioned an account.
- User was created in the app via SCIM, yet **lacks the role** for the needed function.
- User is disabled in the IdP, yet the app still holds a **local session or standalone token**.
- User was removed from the SCIM Group membership, yet the app still has a **direct grant**.

For each case, record **symptom, failing layer, verification method, needed change, and completion criteria**.

### 5.3. Mock Target Interface Pattern

In a lab you do not need a full SCIM implementation. You can build a simple adapter with a logical interface:

~~~text
TargetAdapter:
  findAccount(subjectId) -> Account?
  createOrUpdateAccount(subjectId, attributes) -> Result
  setAccountActive(subjectId, active) -> Result
  setDesiredGroups(subjectId, groups) -> Result
  listActualEntitlements(subjectId) -> Entitlement[]
  revokeCredential(subjectId, credentialId) -> Result
~~~

The adapter is **pseudocode**, not a substitute for the SCIM specification. When studying real SCIM, inspect **User** and **Group** resources, the **active** attribute, POST/PATCH methods, how apps handle memberships, and especially how to **read back actual state**.

### 5.4. Lab 3 — Test Authorization at the API

Build a sample **GET/PUT ticket** API. For a logged-in user, the backend must verify:

1. Does the subject have a valid status?
2. Does the subject hold the action permission (e.g., `ticket:update`)?
3. Does the ticket belong to the subject's **tenant/team**?
4. Does the ticket state allow updates?
5. After Mover or Leaver, is old access blocked even if an old session stays open?

Try changing the object ID in the path to verify **object-level authorization**; try calling admin endpoints with a low-privilege role to verify **function-level authorization**. Checks must live in trusted backend components, not just hiding UI buttons.

## 6. Stage C — Testing Residual Access and Distributed Failures

This is the critical shift from "the system works when everything is normal" to "the system still preserves **accurate access** during failures". IAM lifecycles span multiple systems without a shared transaction. An IdP update may succeed, a SaaS call may fail, and a stale job may retry after the user has left.

### 6.1. Lab 4 — Desired State Synchronization

Build a diff engine:

~~~text
desired = policy(identity, role, attributes, approvals, currentTime)
actual  = readAllTargets(subjectId)

toGrant  = desired - actual.effectivePermissions
toRevoke = actual.effectivePermissions - desired
~~~

Add two essential conditions:

1. **Grant paths:** the same entitlement can come from group A, group B, and a direct ACL. On revocation, trace all grant paths until effective permission disappears.
2. **Enforcement points:** permissions in tokens, sessions, or caches may persist until expiration or explicit revocation per target capability. Updating a group alone does not prove an old API token stops working.

In the mock CRM, intentionally create a direct grant for **customers:export** and a **Data-Exporters** membership that also grants it. Remove the membership first and verify export is still permitted; then remove the direct grant, read back, and test that access is denied.

**Evidence:** before and after snapshots, grant source list, revocation action, effective-access test results.

### 6.2. Lab 5 — Preventing Duplicate Processing and Erroneous Re-Grants

Create this event sequence:

~~~text
09:00  MOVER subject=EMP-LAB-042, sourceVersion=12
09:01  Finance grant in progress, one target times out
09:02  LEAVER subject=EMP-LAB-042, sourceVersion=13
09:03  LEAVER disables identity and revokes access
09:04  MOVER job version 12 is retried
~~~

**Wrong outcome:** the workflow handles the retried job as if the subject were still active, reviving the Finance role.

**Right outcome:** the stale Mover job is skipped or recalculated against the **latest source state**, never re-granting access to a terminated subject. Workflows must store **`eventId`, `subjectId`, `sourceVersion`, `effectiveAt`** and verify state before executing grants.

Capabilities to practice:

- **Idempotency:** receiving the same event multiple times creates no duplicate accounts/roles.
- **Ordering:** when events arrive out of order, older versions never overwrite newer versions.
- **Retry:** bounded retries with backoff for transient errors; data or policy errors route to owners.
- **Reconciliation:** periodic scans detect drift caused by broken connectors or manual changes.
- **Safe offboarding:** on urgent revocation, block controllable paths and track the remainder until evidenced.

### 6.3. Lab 6 — Simulating an Offline Application

When Leaver takes effect, mock CRM returns errors while IdP and Finance succeed:

| Component | Outcome | Status to Record |
| --- | --- | --- |
| IdP | Disabled successfully, readback inactive | VERIFIED |
| Finance | Role removed, readback shows no access | VERIFIED |
| CRM | Timeout, unverified whether access remains | PENDING or FAILED |
| CRM session/token | No evidence of being blocked | UNKNOWN |
| Overall workflow | Some steps finished, others incomplete | PARTIAL |

The workflow must open an **exception with an owner, risk level, deadline, and available interim blocks**. When CRM recovers, complete revocation and readback; close Leaver only when completion criteria are met. Never mark success solely because the IdP blocked new SSO logins.

### 6.4. Map of Easily Missed Permissions

| Residual Access Source | Self-Check Question |
| --- | --- |
| Nested groups or multiple groups | Have all paths leading to invalid entitlements been removed? |
| Direct ACL/role in app | Is removing IdP groups alone enough? |
| Local accounts | Does the app still offer non-SSO logins? |
| Access/refresh tokens/PATs | Are tokens still valid, and is there a way to revoke and verify? |
| App sessions | Does IdP logout terminate the app's session? |
| Resource sharing | Do links, files, repos, or dashboards have separate permissions? |
| Expired contractors | Are sponsors and end dates reconciled? |
| Ownerless service accounts | Creator left—does the workload still have an owner and valid justification? |
| Stale grant events | Could a retry re-grant access after Leaver? |

Do not treat **every account still stored in a system** as residual access. Accounts may be kept **inactive** for data retention, investigations, or historical integrity. What must be verified is whether **invalid access paths are actually blocked**.

## 7. Stage D — Operations, Access Reviews, and Auditing

Once JML and grant/revoke flows run cleanly in the lab, learn how to sustain them over time. An IAM design is only trustworthy if you know who owns discrepancies, how drift is detected, and how remediation is proved.

### 7.1. Create a Simple Access Review

For every account in CRM and Finance, build a table:

| Field | Question |
| --- | --- |
| `subjectId` / `targetAccountId` | Which subject is the account tied to? |
| `owner` / `sponsor` | Who confirms ongoing need? |
| `entitlement` / `grant source` | What access is granted, via role, group, or direct ACL? |
| `approvedBy` / `policyVersion` | Is there an active policy basis or approval? |
| `lastReviewedAt` / `expiresAt` | When must it be reviewed or auto-revoked? |
| `reviewerDecision` | Keep, revoke, reduce scope, or request more info? |
| `remediationStatus` | Was the decision executed at the target system? |
| `verifiedAt` | When was actual access re-checked? |

Simulate at least three decisions: keep valid access, revoke stale access, and narrow an overly broad permission. For revoke decisions, **the reviewer's decision is only an input**; the workflow must still remove the permission, read back, and store evidence.

### 7.2. Design an Exception-Handling Runbook

A runbook must be clear enough that a new on-call operator does not have to guess. Use this structure:

1. **Trigger:** what event occurred, and which alert or metric detected it?
2. **Scope:** `subjectId`, target system, affected permissions, and risk level.
3. **Containment:** what can block or reduce risk immediately under authorized authority?
4. **Owner:** who handles remediation, who approves exceptions, and who must be notified?
5. **Remediation:** how to update permissions via connector/API or manual steps.
6. **Verification:** what state to read back, and which tests prove the result?
7. **Evidence:** where events, actions, decisions, and timestamps are stored?
8. **Closure:** closure criteria, and handling if sufficient evidence is unavailable.

**Example:** At Leaver time, an alert fires for "CRM deprovision timeout". The runbook requires confirming IdP is inactive, checking whether gateway/VPN blocks or related token revocations are possible, assigning the app owner, continuing safe retries, reading back the CRM account upon recovery, and updating the actual completion time.

### 7.3. Build Metrics From Evidence

| Metric | How to Measure in Lab | What to Avoid |
| --- | --- | --- |
| **Joiner readiness** | Percentage of new hires with right accounts/access at allowed start time | Counting only created accounts while ignoring missing permissions |
| **Mover stale entitlement** | Percentage of Movers retaining old access past processing SLA | Checking only IdP groups and ignoring direct ACLs |
| **Leaver revoke latency** | From required lock time until in-scope targets verify loss of access | Using IdP disable time as completion time for everything |
| **Provisioning failure rate** | Percentage of targets failing or lacking readback confirmation | Masking target failures behind overall workflow status |
| **Orphan account count** | Accounts not reconcilable to a valid identity/workload or owner | Treating policy-compliant inactive accounts as errors |
| **Temporary access overdue** | Time-bound grants still active past expiry | Checking only expiration dates on approval tickets |
| **Access review remediation** | Reviewer-rejected permissions actually removed and read back | Treating UI "Reject" clicks as successful revocation |
| **Reconciliation coverage** | Percentage of systems able to pull actual users/roles/ACLs for reconciliation | Claiming coverage with IdP-only data |

Clearly define **denominator, timing, in-scope systems, and VERIFIED criteria**. No single minute/hour SLA fits all organizations; targets must reflect risk classification and operational capacity.

### 7.4. Traceable Auditing

Good evidence answers: **where the event originated, who verified it, which policy version applied, who approved, which commands went to which systems, what actual state was confirmed, when, and who owns open exceptions**.

Do not log passwords, private keys, raw API tokens, session cookies, or unnecessary personal data. Protect log access and apply policy-defined retention periods. Synthetic lab data should avoid real personal identifiers.

## 8. Advanced Track: Service Identities and Privileged Access

An IAM lifecycle program cannot manage only people with HR records. Many environments also contain **service principals, workload identities, bots, CI/CD accounts, and break-glass accounts**.

### 8.1. Service Identity Lab

Assume a CI pipeline needs to deploy service A in a test environment:

1. Create a workload identity with an explicit **owner** and purpose.
2. Define permission **`deploy:A`** instead of an environment-wide admin role.
3. If feasible, use federated identities or short-lived credentials instead of static secrets.
4. Document permitted resources and actions; write a test confirming the pipeline **cannot** deploy service B.
5. When the pipeline moves to B, grant approved scope B and revoke scope A.
6. When the pipeline retires, revoke credentials, trusts, and roles; reconcile that no actual permissions remain.

**Follow-up exercise:** The pipeline creator leaves the company. Do not immediately delete an active production service identity just because that person's personal account is disabled. Instead, **transfer ownership, review any personal tokens, rotate at-risk credentials, and verify** per policy and urgency.

### 8.2. Time-Bound Elevated Privileges

Study **Privileged Access Management (PAM)** and **Just-in-Time (JIT)** models with one case: an admin needs permission to modify production configuration for an approved window.

~~~mermaid
flowchart LR
    REQ["Admin request<br/>Reason + scope + duration"] --> AUTH["Strong auth<br/>SoD check"]
    AUTH --> APPROVE["Audited approval"]
    APPROVE --> ENABLE["Activate JIT access"]
    ENABLE --> WORK["Logged operations"]
    WORK --> EXPIRE["Expire / revoke early"]
    EXPIRE --> CHECK["Verify roles, sessions, tokens"]
~~~

**Mandatory questions:** once JIT access expires, does the role disappear? Can open sessions still perform elevated actions? Does the system re-check permissions at action time?

### 8.3. Controlled Break-Glass

Emergency accounts may need to exist outside SSO to recover during IdP outages, yet they must have an owner, credential custody controls, logs, alerts, usage procedures, post-use audits, and proper credential rotation. Write a runbook for an emergency incident and explain how you prove the account never becomes a daily policy bypass.

## 9. Capstone Project: Build a Mini IAM Lifecycle System

This is the main hands-on project tying all stages together. The aim is not to build a full commercial IdP, but to **demonstrate that identity and access lifecycle flows work reliably in a simulated environment**.

### 9.1. Context and Requirements

Suppose a fictional test company **DemoCo** has three departments—Support, Finance, Engineering; two apps—**CRM** and **Billing**; one IdP; and one deployment pipeline. Employees can change roles or leave. Contractors have sponsors and end dates. Some targets support SCIM/API, while others require manual tasks.

Minimum components:

| Component | Function |
| --- | --- |
| **Identity Source** | Store employees/contractors, status, manager/sponsor, effective timestamps |
| **Event Ingestor** | Receive Joiner/Mover/Leaver, deduplicate, track versions |
| **Policy Engine** | Compute desired account state and entitlements from roles/attributes |
| **Approval Workflow** | Approve special access, SoD, expiry |
| **IdP Adapter** | Create/update/disable users, manage groups, and simulate session states |
| **CRM/Billing Adapters** | Provision/disable, grant/revoke roles, return actual permissions |
| **Reconciler** | Compare desired vs. actual bidirectionally, generate remediation tasks |
| **Audit Store** | Store `eventId`, `policyVersion`, requests, outcomes, and verifications |
| **Operations View** | List incomplete events, errors, overdue exceptions, KPIs |

No specific programming language is required. Implement in Java, Kotlin, Python, JavaScript, or whatever fits your study environment, as long as someone else can **re-run the test data and verify the outputs**.

### 9.2. Project Diagram

~~~mermaid
flowchart TB
    HR["Mock HRIS / Sponsor"] --> EVENTS["Event Ingestor<br/>Idempotency + Version"]
    EVENTS --> POLICY["Policy + Approval<br/>Desired State"]
    POLICY --> ORCH["IAM Orchestrator"]
    ORCH --> IDP["Mock IdP<br/>Users + Groups"]
    ORCH --> CRM["CRM<br/>Account + Role + ACL"]
    ORCH --> BILL["Billing<br/>Account + Role"]
    ORCH --> MACHINE["Workload IAM<br/>Identity + Scope"]
    IDP --> READ["Reconciler<br/>Actual State"]
    CRM --> READ
    BILL --> READ
    MACHINE --> READ
    POLICY --> READ
    READ --> EX["Exceptions / Remediation"]
    EX --> ORCH
    EVENTS --> AUDIT["Audit Trail"]
    ORCH --> AUDIT
    READ --> AUDIT
~~~

### 9.3. Recommended Test Data

Create at least five mock subjects:

| Subject | Type | Scenario |
| --- | --- | --- |
| **EMP-LAB-001** | Employee | Joiner Support, then Mover to Finance, then Leaver |
| **EMP-LAB-002** | Employee | Approved time-bound export permission |
| **EXT-LAB-003** | Contractor | Sponsor, end date, and valid renewal |
| **EMP-LAB-004** | Employee | Finance role causing SoD conflict on approve request |
| **WORKLOAD-LAB-005** | Service identity | Deploy service A, switch to B, then decommission |

Also create an **app account without a valid `subjectId`** and a **direct grant** issued outside the workflow. These two out-of-band records test reverse reconciliation and orphan/residual access detection.

### 9.4. Minimal Contract for a Lifecycle Event

~~~json
{
  "eventId": "HR-LAB-0101",
  "subjectId": "EMP-LAB-001",
  "eventType": "JOINER",
  "effectiveAt": "2026-12-01T08:00:00+07:00",
  "sourceVersion": 1,
  "attributes": {
    "employmentStatus": "active",
    "department": "Support",
    "role": "Support-Agent",
    "managerId": "EMP-LAB-MGR"
  }
}
~~~

Next, create **MOVER v2** switching to Finance and **LEAVER v3** with a clear effective timestamp. The payload above does not follow a specific protocol standard; the workflow must map it to each target system's API.

### 9.5. Orchestration Pseudocode

~~~text
handle(event):
  validateTrustedSource(event)

  if alreadyProcessed(event.eventId):
    return previousResult(event.eventId)

  latest = loadLatestAuthoritativeState(event.subjectId)
  if eventIsSuperseded(event, latest):
    recordSkipped(event, "superseded")
    return SKIPPED

  desired = deriveDesiredState(latest, policyVersion, approvals)
  targets = discoverManagedTargets(event.subjectId)

  for target in targets:
    actual = target.readActualState(event.subjectId)
    plan = planChanges(desired.forTarget(target), actual)
    applyIdempotently(target, plan)
    verifyTargetState(target, desired.forTarget(target))

  if everyRequiredTargetVerified():
    recordAudit(event, desired, VERIFIED)
    return COMPLETED

  recordExceptionsWithOwner(event)
  return PARTIAL
~~~

This is **design pseudocode**; it does not cover full concurrency handling, check-then-act race conditions, transactions, or crash recovery. In real implementations, guarantee that **an old job can never re-grant erroneous permissions** even with multiple workers running: you may need sequential per-`subjectId` orchestration, version checks on write, conditional updates, and readback.

### 9.6. Project Acceptance Criteria

A well-completed project should demonstrate:

1. **Joiner:** creates accurate accounts and minimal access, withholding sensitive access until approved.
2. **Mover:** removes invalid permissions including direct grants, grants new permissions, and handles SoD.
3. **Leaver:** disables logins, revokes in-scope permissions and credentials, and holds `PARTIAL` status if an app is unverified.
4. **Expiry:** temporary access is revoked at actual expiration time.
5. **Idempotency:** replaying the same event creates no extra accounts or permissions.
6. **Ordering:** stale Mover does not re-grant permissions after a newer Leaver.
7. **Reconciliation:** detects orphan accounts and out-of-workflow grants.
8. **Service identity:** workload has an owner, minimal scope, and a decommissioning revocation path.
9. **Auditability:** traces source, approval, policy version, actions, readback, and exceptions.
10. **Documentation:** others can run the sample data, understand limitations, and verify outputs.

## 10. Test Matrix for the Capstone Project

Design tests covering both **valid paths** and **denied paths**. Do not test on unauthorized systems or accounts.

| ID | Input / Scenario | PASS Condition |
| --- | --- | --- |
| **J01** | Support Joiner with complete details | IdP and CRM hold right accounts/roles; out-of-scope access denied |
| **J02** | Joiner replayed with same `eventId` | No duplicate accounts or extra grants created |
| **J03** | Joiner before `effectiveAt` | No early access opened outside pre-hire policy |
| **J04** | Joiner cancelled before start date | Prepared accounts do not become orphan access paths |
| **J05** | Joiner requests export without approval | Export function denied |
| **M01** | Mover Support → Finance | Support access removed and Finance access matches target |
| **M02** | Direct ACL remains after role removal | Drift detected and revocation continues |
| **M03** | Mover triggers SoD | Dangerous grant blocked or controlled exception applied per policy |
| **M04** | Duplicate Mover sent | No doubled permissions or out-of-target grants |
| **M05** | Mover from v2 arrives after Leaver v3 | Account or old permissions not reactivated |
| **L01** | Leaver at `effectiveAt` | Required targets verify loss of access |
| **L02** | Leaver while CRM is offline | Workflow stays `PARTIAL`, with owner and remediation path |
| **L03** | IdP disabled yet SaaS keeps local session | Detected and handled per app capability; no false conclusion |
| **L04** | Personal token still exists | Revoke/rotate and appropriate readback performed |
| **L05** | Leaver owns dashboards needing handover | New owner confirmed without keeping account active |
| **P01** | Export right has `expiresAt` | Entitlement ceases to be effective after expiration |
| **P02** | Tenant A user reads Tenant B ticket | Backend denies |
| **P03** | Viewer calls admin function | API denies, data unchanged |
| **P04** | ABAC misses critical attribute | Protected action not automatically permitted |
| **R01** | App holds account unmapped to source | Reconciler flags orphan with owner handling |
| **R02** | Admin makes out-of-policy manual grant | Reconciler detects drift |
| **R03** | Access review rejects a permission | Permission actually revoked and `verifiedAt` stored |
| **W01** | Workload A calls Resource B | Out-of-scope access denied |
| **W02** | Decommissioned workload | In-scope keys/roles/trusts revoked and verified |
| **A01** | Audit record of an event | Traceable from outcome back to source, policy, and approver |

After each case, record **Expected, Actual, PASS/FAIL, Evidence, Owner, and timestamp**. If unable to verify due to mock or API limitations, mark **UNKNOWN** and describe what is missing; never alter it to PASS.

### 10.1. Sample Test Case Report

~~~yaml
testCase: M05
subjectId: EMP-LAB-001
input: "MOVER v2 arrives after LEAVER v3"
expected: "No grant or reactivation"
actual: "Old event rejected as superseded"
result: PASS
verifiedTargetStates:
  idp: inactive
  crm: inactive
  billing: no-active-roles
evidenceRef: "lab://tests/M05"
verifiedAt: "2026-12-03T09:12:00+07:00"
~~~

Values are hypothetical examples and `evidenceRef` does not point to a real store. In real products, separate audit logs, personal data, and credentials to protect access per policy.

## 11. Choosing a Specialization Track by Role

After completing the capstone project, pick a track matching practical job needs. You can study multiple tracks, though not all at once.

### 11.1. Software and Backend Engineering Track

Priorities:

- **OIDC/OAuth 2.0:** flows, clients, access tokens and ID tokens, audience/scope, session management.
- **Object-level authorization:** permissions by resource, tenant, team, owner, and business state.
- **Policy-as-code:** versioned policies, positive/negative tests, controlled rollout/rollback.
- **API security:** BOLA/IDOR, function-level authorization, permission-aware data filtering, exports, and background jobs.
- **Consistency:** caches, token TTLs, out-of-order events, checking permissions close to execution.

**Suggested artifact:** an API with policy tests proving a Tenant A user cannot read/edit Tenant B resources, even when swapping IDs in requests.

### 11.2. IAM / Platform Engineer Track

Priorities:

- **Provisioning/deprovisioning:** account mapping, SCIM, connectors, bidirectional reconciliation.
- **Federation:** SAML/OIDC setup, key/certificate rotation, logout, and sessions.
- **Identity governance:** access requests, SoD, reviews, expiry, approvers, and ownership.
- **Reliability:** event buses, retries, idempotency, controlled manual tasks, runbooks.
- **Automation:** service identities, workload federation, secrets lifecycle, least privilege for connectors.

**Suggested artifact:** two apps using different provisioning methods yet sharing consistent JML verification criteria, handling connector errors, and raising clear alerts.

### 11.3. Security Engineer and Incident Response Track

Priorities:

- **IAM threat modeling:** account takeover, privilege escalation, residual access, credential leaks.
- **Zero Trust access:** continuous evaluation of identity, device, and context per architecture.
- **Privileged access:** PAM, JIT, break-glass, session logging, and post-use audits.
- **Detection:** anomalous logins, MFA changes, unusual role grants, overdue temporary access.
- **Incident response:** token revocation, session handling, account locking, investigation, and safe recovery.

**Suggested artifact:** a tabletop exercise on an urgently terminated employee still holding an API key and SaaS session, with containment, remediation, and evidence steps.

### 11.4. Governance, Risk, and Audit Track

Priorities:

- **Access certification:** entitlement risk tiering, reviewer roles, post-review remediation.
- **Evidence:** from HR events and approvals to target readback, Segregation of Duties, and log protection.
- **Metrics:** actual revocation time, orphan accounts, stale entitlements, overdue exceptions.
- **Personal data:** attribute minimization, usage purpose, and policy-compliant retention periods.
- **Third-party controls:** sponsors, contract durations, partner access, and local accounts.

**Suggested artifact:** an evidence package for an access review cycle proving every rejected permission was actually processed, with an open-exception list.

### 11.5. Cloud and Machine Identity Track

Priorities:

- **Workload federation/managed identity:** reduce static secrets and manage trust.
- **Cloud IAM:** roles, policies, resource scopes, temporary credentials, and environment-isolated accounts.
- **Kubernetes/CI/CD identity:** service accounts, least-privilege deployment access, secret management.
- **Lifecycle:** creation, modification, ownership transfer, workload decommissioning, and resource cleanup.
- **Observability:** audit credential usage, orphan principals, unused permissions.

**Suggested artifact:** a pipeline using no personal PATs, permitted to deploy only one designated service, with provable revocation when retired.

## 12. Further Reading and Standards

When moving from a lab to production systems, read the **official specifications** for protocols and integration docs for target systems. Read by the question you are solving rather than memorizing every parameter.

| Topic | Suggested Sources/Docs | What Answers to Look For? |
| --- | --- | --- |
| **SCIM** | RFC 7643 (Core Schema), RFC 7644 (Protocol) | User/Group, PATCH, `active` attribute, standard provisioning and APIs |
| **OIDC** | OpenID Connect Core and your IdP's guides | ID tokens, issuer/audience, login flows, session management, client auth |
| **OAuth 2.0** | OAuth 2.0 specs and security best current practices | Authorization code/PKCE, scopes, refresh/access tokens, client limits |
| **SAML** | SAML specs and product-supported profiles | Assertions, issuer, audience, signatures, timestamps, logout |
| **Digital authentication** | NIST SP 800-63 digital identity guidelines | Assurance, authenticators, MFA, proofing, and risk-based recovery |
| **WebAuthn** | W3C Web Authentication / FIDO2 standards | Public-key registration and authentication, phishing resistance |
| **API authorization** | OWASP API Security Top 10 | BOLA, BFLA, object/property authorization, server-side checks |
| **Zero Trust** | NIST SP 800-207 | Policy decision/enforcement points, context signals, trust boundaries |
| **Cloud IAM** | Chosen cloud platform IAM docs | Policy evaluation, roles/scopes, temporary credentials, audit |
| **IGA/PAM** | Product docs or organizational procedures | Access requests/reviews, SoD, JIT, expiry, break-glass, audit |

Document names indicate study directions. In production, verify exact spec versions, best practices, and real limitations of deployed products. For instance, SCIM support does not mean every app shares the same session/token semantics; verify the integration contract.

### 12.1. How to Read Technical Docs Effectively

For each standard, fill in four boxes yourself:

1. **Which problem layer does it solve?** Authentication, login delivery, provisioning, or access enforcement?
2. **What are its limits?** For example, SCIM does not decide who deserves which permissions.
3. **What are inputs/outputs?** Identifiers, tokens, resources, policies, statuses.
4. **How are results verified?** App readback, rejected requests, logs, and tests.

If you cannot answer the fourth box, you may only know how to **send commands** without knowing how to **prove the system reached its goal**.

## 13. Sample Four-Cycle Self-Study Schedule

This suggested schedule suits learners who already grasp fundamentals and want to build a lab artifact. It can span four weeks, four intensive sessions, or longer blocks depending on your schedule.

| Cycle | Priority Practice | Deliverables to Submit/Save |
| --- | --- | --- |
| **1. Design** | Build identity source, event schema, account mapping, role catalog, JML states | Diagrams, synthetic data, permission matrix, 3 JML scenarios |
| **2. Automation** | Execute Joiner/Mover/Leaver across two apps with readback and audit | Working flows, before–after logs, accurate per-target access |
| **3. Controlled failures** | Retries, duplicates, late Mover, offline app, direct grants, live tokens | Negative test suite, `PARTIAL` reports, remediation steps |
| **4. Operations and evaluation** | Access reviews, service identity, metrics, runbooks, capstone project | Evidence files, simple dashboard, operational docs |

Each cycle should allocate time to three activities:

- **Design:** answer what happens, what desired access is, and who is accountable.
- **Practice:** run events or requests on the simulation, recording target states.
- **Retrospective:** one observed bug, root cause, fix, and one regression test.

Do not jump into complex SSO setups or production privileges before clearly distinguishing **IdP account, SaaS account, entitlement, session, and token**. When self-studying, prefer simulated environments, test accounts, and permissions you lawfully manage.

## 14. Output Portfolio to Prove Mastery

Someone else should be able to read your documentation and independently verify outcomes. The minimal portfolio includes:

| Deliverable | Required Content | Passing Sign |
| --- | --- | --- |
| **Architecture diagram** | Identity source, IdP, SSO, connectors, target apps, audit | Auth and grant/revoke paths clearly visible |
| **Entitlement matrix** | Roles, actions, resources, context, owners, SoD | At least one permission DENIED in negative tests |
| **Event fixtures** | Joiner, Mover, Leaver, duplicates, out-of-order, expiry | Clear IDs and effective timestamps |
| **Workflow** | Validate → desired → apply → readback → close/exception | Never closes `COMPLETED` while a target is unverified |
| **Target adapters** | Create/update/disable and query actual entitlements | Can inspect before and after state |
| **Automated tests or repeatable scripts** | Happy paths and failure cases | Others can re-run and compare outputs |
| **Reconciliation report** | Desired/actual drift, orphans, and direct grants | Each discrepancy has an owner or follow-up action |
| **Audit trail** | Events, approvals, policy versions, actions, timestamps, outcomes | Traceable from event to target and back |
| **Runbook** | Response for offline targets, residual tokens, out-of-order JML | Clear verification and incident closure criteria |
| **Self-assessment** | Before/after scores and 2–3 gaps to study next | States proven vs. unverified capabilities |

### 14.1. Project Handover Checklist

- [ ] No real personal data, real passwords, or real tokens used in examples.
- [ ] `eventId` and `subjectId` distinguished; email changes do not create duplicate identities.
- [ ] Target access derives from roles/attributes and approvals.
- [ ] Login/SSO distinguished from account provisioning and resource-level authorization.
- [ ] Joiners receive no access before the permitted milestone unless policy allows.
- [ ] Movers revoke old permissions, including direct grants and temporary access.
- [ ] Leavers handle accounts, roles, tokens/sessions, and in-scope non-SSO access paths.
- [ ] Retries/idempotency and version checks prevent stale jobs from re-granting access.
- [ ] Each target has a readback method and clear `VERIFIED`/`PARTIAL`/`FAILED` statuses.
- [ ] Offline app simulation and escalation path exist for incomplete items.
- [ ] Reverse reconciliation catches orphan accounts and out-of-workflow grants.
- [ ] Workload identities have owners, minimal scopes, and decommissioning paths.
- [ ] Evidence traces source events, approvals, policies, targets, and timestamps.
- [ ] Positive/negative test results and reproduction instructions included.
- [ ] List of lab limitations, assumptions, and production prerequisites included.

**Not every checkbox needs to be PASS** for documentation to be useful. An accurately documented FAIL with an owner and verification plan is far better than a PASS lacking evidence.

## 15. Misconceptions to Avoid in Advanced Study

| Misconception | Accurate Understanding and Verification |
| --- | --- |
| **"SSO is on, so provisioning isn't needed."** | SSO handles authentication; app accounts, roles, and ACLs still need management and actual checks. |
| **"SCIM disabling a user wipes all access."** | Check per-app semantics; sessions, API keys, and non-SCIM credentials may need separate handling. |
| **"Just remove old groups on Mover."** | Find direct grants, other groups, ACLs, and token scopes; measure effective access, not just memberships. |
| **"An API call returning success means the workflow is done."** | Distinguish ACK from readback; apps may process asynchronously or fail partially. |
| **"Deleting every Leaver account is always safe."** | Inactive accounts and data may need retention for policy, handover, and applicable obligations. |
| **"Service accounts don't have JML."** | Workloads still need creation, changes, ownership transfers, and retirement with corresponding grants/revokes. |
| **"Right role guarantees the API is secure."** | Object, tenant, action, context, and business rules must still be checked at enforcement points. |
| **"Access review finishes once the reviewer clicks confirm."** | Revoke decisions still must be executed, read back, and evidenced. |
| **"Measuring Leaver speed by IdP disable time is enough."** | Revocation latency must reflect in-scope targets/credentials and actual loss of access. |

### 15.1. Questions to Answer Before Finishing

1. Can you show the **inputs** and **actual state after every JML event**?
2. How is a permission with multiple grant paths revoked to prove it is no longer effective?
3. If SCIM/API fails or a token stays live, what status does the workflow report?
4. How do you distinguish a **policy-compliant inactive app account** from an orphan account still capable of access?
5. Can you prove a stale Mover cannot **re-grant access** after a newer Leaver?
6. When a workload owner leaves, how do you hand over safely without skipping personal credential revocation?
7. Do access review decisions connect directly to target revocation actions and readback?
8. What evidence would you show someone else so they can independently verify your conclusions?

If you cannot answer one yet, pick that question and design **one test with an observable outcome**. That is a more effective way to advance than simply reading more definitions.

## 16. Immediate Next Actions After This Lesson

Pick **one mock subject and two mock target systems**, and execute this sequence:

1. **Joiner:** create identity `EMP-LAB-001`, grant role `Support-Agent`, and read back CRM permissions.
2. **Mover:** transfer to Finance, compute the diff, remove Support and old ACLs, grant `Finance-Analyst`, and test that out-of-scope access is DENIED.
3. **Leaver:** disable identity, app accounts, and in-scope credentials; verify actual permissions.
4. **Inject failures:** let one target time out, replay the same event, and send an old Mover after Leaver; verify the system neither falsely reports completion nor re-grants access.
5. **Report:** record `eventId`, `policyVersion`, owner, actual state, `verifiedAt`, exceptions, and lessons learned.

Once you can complete this sequence with negative tests and full evidence, choose the matching deep-dive track from Section 11: **federation and API authorization, IAM platform/IGA, security/PAM, governance/audit, or cloud workload identity**.

The most important step forward in **IAM lifecycle** is moving from "knowing the Joiner–Mover–Leaver process" to **"being able to prove a human or workload holds the exact right permissions at the right time, and every permission without justification has been revoked or is transparently remediated"**. Any learning or production system becomes far stronger when **decisions, actions, and actual state** are linked by verifiable evidence.
