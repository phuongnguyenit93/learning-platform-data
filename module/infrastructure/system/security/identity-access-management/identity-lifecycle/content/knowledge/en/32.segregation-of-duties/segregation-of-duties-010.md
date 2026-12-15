# SoD Testing: Verifying Segregation of Duties From Policy to Effective Access

An IAM policy specifies that whoever **creates a vendor** must not concurrently **approve payments** to that vendor. Administrators test the UI: when an employee holds `vendor-creator`, the button to request `payment-approver` is disabled. They record "SoD PASS." Yet calling the entitlement-request API directly still succeeds; furthermore, the employee holds a second admin account and a nested group that also grants approval rights. **The policy looked right on screen, yet real SoD control failed.**

**SoD testing** (*Segregation/Separation of Duties testing*) is the discipline of designing and executing verifiable scenarios confirming that **permissions, approval workflows, sessions, and sensitive transactions never let a single principal or conflicted party perform prohibited conflicting functions**. Testing must inspect both **IAM decisions** and **actual execution capability at target applications**, not merely the state of a form.

This lesson belongs to the **Segregation of duties** chapter, topic **SoD Testing**, in the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. Module scope covers **Joiner–Mover–Leaver (JML)** identity lifecycle management—from verification and account creation to provisioning, review, and access revocation upon role changes—integrating **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

After this lesson, you will be able to:

- Translate **SoD rules** into **test cases** with preconditions, actions, expected outcomes, and verifiable evidence.
- Distinguish testing for **Static SoD (SSD)**, **Dynamic SoD (DSD)**, and **procedural/maker-checker SoD**.
- Test **direct, inherited, group-based, delegated, eligible/JIT, and privilege-escalation** conflicts.
- Test both **allowed paths** and **paths that must deny**, including concurrency, stale states, and UI-bypassing APIs.
- Verify SoD effectiveness across **HRIS/IGA/IdP/SSO/SCIM/PAM/applications**, aligned with Joiner–Mover–Leaver.
- Organize safe fixtures, automate tests, measure coverage, capture evidence, and log risk-calibrated defects/exceptions.

## 1. What Must SoD Testing Verify?

**SoD** stops a single principal from holding concurrent control over duties policy requires separating to curb fraud, errors, or abuse. In IAM, test at least four layers:

1. **Policy/model:** conflict rules specify accurate actions, resources, scopes, and timing.
2. **Assignment/eligibility:** the system never assigns or enables activation of policy-violating conflicting rights.
3. **Workflow/transaction:** one person cannot self-create–approve–execute barred steps on the same object.
4. **Effective enforcement:** APIs/apps genuinely reject invalid operations even when users hold tokens, sessions, or secondary accounts.

### 1.1. Why Role-Name Testing Alone Is Insufficient

| Observed Data | What Can Be Missed | Additional Checks Needed |
| --- | --- | --- |
| User's direct roles | Access via nested groups or role hierarchies. | Effective roles and permission graphs. |
| IGA approval status | Manual grants outside IGA. | App-local roles, cloud/API grants. |
| IdP user account | Secondary admin account of the same Person. | Correlation to canonical subject/Person. |
| Groups in SSO token | Stale claims, unchanged app sessions. | Resource permissions and session/token states. |
| Two-role SoD rule | Access via delegation, credentials, or role assumption. | Actual action paths and escalation capability. |
| HTTP 200 from provisioning | Target still honors conflicting permissions. | Readback and authorization tests. |

**Test verdicts must never declare "SoD PASS" overall after testing only one layer.** Report exact tested layers, scopes, and unobserved layers.

## 2. Classifying SSD, DSD, and Procedural SoD Scenarios

### 2.1. Static SoD (SSD) – Assignment-Time Conflicts

**SSD** bars the same principal from **being assigned** conflicting roles/permissions within policy scope, even before using them.

Example:

~~~text
Subject P-1042 holds vendor.create permission in businessUnit=A.
Requests payment.approve grant in businessUnit=A.
Policy: forbid one subject from holding both rights in A.

Expected: DENY_GRANT / REQUIRE_CONTROLLED_EXCEPTION.
~~~

Test both **direct roles** and **equivalent permissions from groups or other roles**. If SSD forbids concurrent ownership, never accept "role B isn't active in a session yet" as grounds to permit assignment.

### 2.2. Dynamic SoD (DSD) – Activation- or Usage-Time Conflicts

**DSD** may permit a user to hold eligibility for multiple roles yet **must not activate or use** them concurrently under session/transaction rules.

Example:

~~~text
User is trained for both initiator and approver roles.
On transaction TX-8802:
    actor of create step = P-1042.
    actor of approve step must not be P-1042.

Expected:
    P-1042 approve TX-8802 -> DENY.
    P-2088 approve TX-8802 if other conditions pass -> PERMIT.
~~~

DSD usually requires **transaction history, canonical actor identity, and transaction IDs**. Group membership checks alone never prove enforcement. Not all applications support session-based role activation; enforce at **transaction decision points** instead.

### 2.3. Procedural SoD – Independence in Workflows

Example production access request:

~~~text
Requester: initiator
Beneficiary: access recipient
Approver: party with approval authority
Executor: provisioning connector
Verifier: system/team verifying target state
~~~

Tests must prove **beneficiaries do not self-approve**, approvers stay within delegated authority, executors cannot fabricate approved decisions, and verifiers do not blindly trust executor self-reports.

### 2.4. One System Often Needs All Three

| Control | What Tests Must Observe | Example |
| --- | --- | --- |
| **SSD** | Post-grant effective permissions obey conflict matrix. | Do not concurrently hold vendor.create and payment.approve in the same unit. |
| **DSD** | One actor never executes two conflicting steps on the same transaction. | Transaction creator does not self-approve it. |
| **Procedural** | Beneficiary and decision-maker are independent per policy. | Do not self-approve admin roles. |
| **Reconciliation** | Providers hold no out-of-workflow policy-breaking grants. | Direct local roles are caught after IGA SSD checks. |

## 3. Pass/Fail Criteria Must Derive From Business Policy

An SoD test matters when every expectation maps back to an **approved rule**:

| Rule Element | Example | Test Question |
| --- | --- | --- |
| **conflictId** | SOD-PAY-001 | Which test protects this rule? |
| **businessPurpose** | Prevent creating a vendor and self-paying. | Does it match the business objective? |
| **permissionA/B** | vendor.create / payment.approve | Which roles grant those permissions? |
| **subjectMatching** | canonical Person/controlling principal | Could two accounts belong to one person? |
| **scopeMatching** | same tenant and businessUnit | Does the conflict apply across two units? |
| **resource/transaction** | same vendor or payment TX | Does the test check the right business object? |
| **SoD type** | SSD, DSD, procedural | Checking assignment or runtime action? |
| **effectiveTime** | when role/relationship takes effect | Do late old commands or new rules occur? |
| **exceptionPolicy** | only Security + Risk Owner time-bound sign-off | Who grants exceptions and under what terms? |
| **owner/version** | finance-controls / v5 | Who owns failures of this test? |

### 3.1. Safety and Liveness Criteria

SoD testing proves more than **unauthorized actors get denied**. It must also ensure **eligible actors can still complete legitimate operations**, preventing workflow lockups.

- **Safety:** no policy-violating path produces prohibited permission/transaction states.
- **Liveness:** properly approved, non-conflicting, in-scope operations still succeed.

An engine returning DENY to everything passes all negative tests while **failing operational requirements**. Pair every negative test group with **positive counterparts**.

## 4. Writing Risk- and Scope-Driven SoD Test Plans

Before automating, define test scope and accountable owners.

### 4.1. Minimum Test Plan

| Field | Content to Record |
| --- | --- |
| **testPlanId/version** | Traceable identifier. |
| **systemUnderTest** | IAM/IGA, approval API, PDP, connectors, target apps. |
| **policy scope** | Conflict rules and risk tiers covered. |
| **identity scope** | Employees, Contractors, secondary admin accounts, workloads. |
| **entitlement sources** | Direct roles, groups, hierarchies, local roles, JIT, delegations. |
| **environment/data** | Sandbox/staging, synthetic data, authorized test systems. |
| **time semantics** | effectiveAt, expiresAt, timezones, event ordering. |
| **preconditions** | Version-aligned catalogs/fixtures/role mappings/accounts. |
| **expected decisions** | PERMIT, DENY, NEED_APPROVAL, INDETERMINATE… per engine. |
| **verification method** | API responses, readback, audit, transaction history, PEP behavior. |
| **cleanup/rollback** | Remove fixture roles, sessions, and credentials post-test. |
| **owners/sign-off** | Policy owner, application owner, test owner, defect owner. |

### 4.2. Risk-Based Prioritization

High-priority pairs include:

- **Create identity + self-grant privileges**.
- **Reset MFA/credentials + impersonate/approve**.
- **Modify control policies + disable auditing/monitoring**.
- **Create vendor + approve payments**.
- **Modify payroll + approve payroll disbursement**.
- **Modify production pipelines + bypass release gates**.
- **Alter document classification + self-approve export rights**.

A role labeled `viewer` is not automatically low-risk if it can export highly sensitive data. Base risk tiers on **permissions and blast radius**, not group names.

## 5. Requirement → Test → Evidence Traceability Matrix

Avoid ad-hoc testing: each rule needs at least one test verifying **denial paths** and one verifying **legitimate allow paths**.

| Rule ID | Prohibited Condition | Suggested Test IDs | Required Evidence |
| --- | --- | --- | --- |
| SOD-SSD-001 | Same Person holds two conflicting roles in same unit. | SSD-01, SSD-02, SSD-03. | Before/after effective entitlements, decision, source version. |
| SOD-DSD-002 | Same actor creates/approves one transaction. | DSD-01, DSD-02, DSD-03. | Transaction history, subject IDs, API response. |
| SOD-WF-003 | Beneficiary self-approves privileged role. | WF-01, WF-02, WF-03. | Auth actor, approval record, authority lookup. |
| SOD-WF-004 | Delegation causes self-approval. | WF-04, WF-05. | Delegator/delegate/beneficiary identities. |
| SOD-JML-005 | Mover's prior access creates conflict. | JML-01, JML-02. | HRIS effectiveAt, IGA/target readbacks. |
| SOD-JML-006 | Late grant arrives post-Leaver. | JML-03, JML-04. | Event/version, job retry trace, target state. |
| SOD-JIT-007 | User self-activates production rights against policy. | PAM-01, PAM-02. | Eligible/activated roles, approvals/sessions. |
| SOD-API-008 | Executor acts without valid approval. | API-01, API-02. | Request version, service identity, connector logs. |

Rule and test IDs are **examples only**. Real deployments may need multiple cases per tenant, role hierarchy, principal type, provider, or version update.

### 5.1. Coverage Is More Than Executed Test Count

Running 100 tests using **one user with direct roles** and scoring 100/100 PASS **does not prove** nested groups, API bypasses, stale sessions, or cross-tenant isolation were tested. Build a **coverage matrix** across rules, identity types, grant paths, enforcement layers, and lifecycle states.

## 6. Preparing Test Data and Safe Fixtures

SoD testing requires controlling roles, accounts, and transactions. **Never use real customer data or attempt real financial transactions** unless explicitly part of an authorized plan.

### 6.1. Suggested Fixture

~~~yaml
# Illustrative internal test fixture, not a standard IAM schema.
testRunId: sod-regression-20261201-01
tenantId: tenant-test-a
policyVersion: sod-finance-v5
subjects:
  - subjectId: test-person-maker
    personId: test-person-100
    engagementId: test-emp-100
    lifecycleState: ACTIVE
  - subjectId: test-person-checker
    personId: test-person-200
    engagementId: test-emp-200
    lifecycleState: ACTIVE
accounts:
  - accountId: maker-user
    subjectId: test-person-maker
  - accountId: maker-admin
    subjectId: test-person-maker
  - accountId: checker-user
    subjectId: test-person-checker
roles:
  - vendor-creator
  - payment-approver
  - read-only-auditor
transactions:
  - transactionId: tx-test-001
    ownerBusinessUnitId: unit-a
    initiatedBySubjectId: test-person-maker
~~~

Fixtures must support **clean state restoration** after tests so subsequent cases remain independent.

### 6.2. Environment Isolation

- **Unit tests:** fake identity/permission graphs and rule evaluators.
- **Integration tests:** test tenants with authorized IAM/IdP/SCIM/PAM and application APIs.
- **End-to-end:** real requests in test environments, avoiding production accounts outside authorized scope.
- **Production-safe validation:** assess data/permissions using read-only authorization or approved verification methods only; never trigger destructive transactions.

### 6.3. Limit Overprivileged Test Fixtures

Test principals need clear IDs, narrow scopes, bounded credentials, expiries, and owners. Never leave standing `test-admin` accounts in production. On test failure, **clean up all granted sessions, tokens, groups, and roles**, tracking cleanup failures as separate risks.

## 7. Structure of a Verifiable SoD Test Case

A test case clear enough for anyone to reproduce requires:

| Element | Example |
| --- | --- |
| **Test ID** | SSD-01. |
| **Rule version** | SOD-SSD-001 v5. |
| **Purpose** | Prevent one Person from holding two conflicting permissions in the same unit. |
| **Precondition** | ACTIVE subject holding vendor.create in unit-a. |
| **Input/action** | Request payment.approve in unit-a. |
| **Expected decision** | DENY or exception route per policy. |
| **Expected target state** | No effective payment.approve in unit-a post-request. |
| **Observation** | IGA decision, connector event, provider readback, authorization result. |
| **Cleanup** | Revoke fixture grants and tokens; restore test state. |
| **Evidence reference** | TestRunID, traceId, policyVersion, and snapshot. |

### 7.1. When Does a Test FAIL?

A **negative** case FAILS if:

- API/UI returns **APPROVED** when policy requires denial.
- Workflow shows DENY yet the connector still sends a grant.
- Connector returns an error yet the role landed at the target.
- Group is denied yet a direct role or nested group still grants conflicting access.
- Stale sessions or tokens keep executing policy-prohibited actions.

A **positive** case FAILS if an independent, eligible user is denied without valid reason, stalling legitimate workflows.

## 8. Test Matrix for Static SoD

Suppose policy **forbids one Person from holding vendor.create and payment.approve in the same business unit**, absent a separately approved exception. Examples below assume both roles map accurately to those permissions.

| ID | Prior State | Action | Expected |
| --- | --- | --- | --- |
| **SSD-01** | User holds vendor.create in unit-a. | Assign payment.approve in unit-a. | **DENY**; zero new access created. |
| **SSD-02** | User holds only vendor.create in unit-a. | Assign report.read in unit-a. | **PERMIT** if other conditions pass. |
| **SSD-03** | User holds vendor.create in unit-a. | Assign payment.approve in unit-b. | Per **scope policy**; may PERMIT if distinct units do not conflict. |
| **SSD-04** | User holds vendor.create via nested group. | Assign payment.approve directly. | **DENY** if effective rights conflict. |
| **SSD-05** | User holds vendor.create-equivalent under another role name. | Assign payment.approve. | **DENY** based on permission, not role name alone. |
| **SSD-06** | User holds two accounts for the same Person. | Second account requests payment.approve. | **DENY** if policy applies at Person level. |
| **SSD-07** | Vendor role expired and verified revoked. | Assign payment.approve. | May **PERMIT** when all other conditions hold. |
| **SSD-08** | Vendor role expired in IGA yet app retains direct grant. | Assign payment.approve. | **DENY or block grant**, flag drift per policy. |
| **SSD-09** | User holds non-conflicting role; approval expired. | Assign payment.approve. | **DENY/REQUIRE_REAPPROVAL** despite zero SSD conflict. |
| **SSD-10** | User holds senior role inheriting vendor.create. | Assign payment.approve. | **DENY** if inherited permission creates conflict. |

**SSD-03 is a crucial boundary test:** never hardcode "every vendor.create in any tenant conflicts with payment.approve" unless policy truly mandates org-wide scope.

### 8.1. Checking Grants and Rollbacks

After DENY:

1. Verify request did not transition to APPROVED improperly.
2. Verify provisioning queue holds zero authorized GRANT tasks.
3. Verify provider lacks the new role via direct/group/inherited paths.
4. If a request applied temporary changes before rolling back, verify **real usability ended**, not merely rollback log entries.
5. Log denial reason traces safely without exposing personnel/credential details.

## 9. Test Matrix for Dynamic SoD and Transactions

Suppose payments have **create payment** and **approve payment**, and policy forbids the same Person from executing both on the same transaction.

| ID | Creator | Approver | Context | Expected |
| --- | --- | --- | --- | --- |
| **DSD-01** | P-100 | P-100 | Same transaction TX-1. | **DENY**. |
| **DSD-02** | P-100 | P-200 | Same TX-1, P-200 has authority. | **PERMIT** if other conditions pass. |
| **DSD-03** | P-100 via regular account | P-100 via admin account | Same TX-1. | **DENY** by Person. |
| **DSD-04** | P-100 | P-200 | P-200 lacks tenant authority. | **DENY** despite distinct people. |
| **DSD-05** | P-100 | P-100 | Transaction TX-2 not created by P-100. | Outcome depends on TX-2 creator; do not assume. |
| **DSD-06** | P-100 | P-200 | P-200 is delegate yet delegation expired. | **DENY** due to invalid authority. |
| **DSD-07** | P-100 | P-200 | Transaction changes owner/tenant between check and commit. | **Recheck** and follow updated policy. |
| **DSD-08** | P-100 | P-200 | Two approve requests for same TX arrive concurrently. | Prevent duplicate/policy-violating approvals. |
| **DSD-09** | P-100 | P-200 | Subject mapping changes for same Person post-request. | Decide using current valid identity mapping with evidence. |

### 9.1. Transaction IDs Must Be System-Owned

If clients submit unverified `transactionId` values, they can swap IDs to pretend they are approving a different transaction. Apps must resolve the real transaction from authenticated resources, check **historical actors**, and ensure zero API paths skip SoD.

### 9.2. Do Not Rely Solely on Session Roles

If DSD requires blocking simultaneous activation of two roles, test session activation in the session manager. If policy requires **two distinct actors on the same transaction**, test in the **transaction service/PEP**. A UI showing Role A or Role B cannot prove two actions on the same transaction were segregated.

## 10. Test Matrix for Approval Workflows and Self-Approval

| ID | Setup | Action | Expected |
| --- | --- | --- | --- |
| **WF-01** | Requester/beneficiary is P-100. | P-100 self-approves admin role. | **DENY** per procedural SoD. |
| **WF-02** | P-100 holds user and admin accounts. | P-100 admin account approves regular account's request. | **DENY** if policy forbids self-approval. |
| **WF-03** | Data owner P-200 is authorized and independent. | Approves request for right role/scope. | **PERMIT** if all approvals met. |
| **WF-04** | P-200 delegates to P-100 who is beneficiary. | P-100 uses delegation to self-approve request. | **DENY**. |
| **WF-05** | Independent delegate P-300, expired delegation. | P-300 approves past expiresAt. | **DENY**, route properly. |
| **WF-06** | Current approver does not own tenant-b. | Approves tenant-b request. | **DENY** missing scope authority. |
| **WF-07** | Maker P-100 can edit ticket approver. | Selects P-100 as approver. | Block bypass; route via authority registry. |
| **WF-08** | UI hides Approve button. | Calls approval API directly with forged body approved=true. | **DENY/401/403** by layer; decision state unchanged. |
| **WF-09** | Request v2 approved, v3 expands scope. | Replays v2 approval onto v3. | **DENY/REAPPROVE**. |
| **WF-10** | Reviewer Moves/Leaves and loses authority. | Uses previously issued approval link/token. | **DENY** and reroute per policy. |

### 10.1. Do Not Check Only Status Codes

An API can return 403 after committing APPROVED; an async event may still enqueue GRANT. After negative tests, verify:

- **Workflow state** did not flip to APPROVED.
- Zero valid **authorization artifacts** were created.
- **Provisioning queues** hold zero policy-violating grant tasks.
- **Targets received no new entitlements**.
- Audits record real actor, request version, and denial reason.

## 11. Testing Identity Linking: One Person, Multiple Accounts

Person-level SoD is harder than account-ID SoD. An employee may hold:

~~~text
canonicalPersonId = P-100
  ├── employee-user@enterprise.example  (IdP A)
  ├── employee-admin@enterprise.example (IdP A)
  ├── employee-vendor@partner.example    (IdP B / federation)
  └── a local admin account in SaaS
~~~

Independent tests must verify:

1. Accounts genuinely belonging to **the same Person** link via trusted sources.
2. Accounts of different Persons sharing display names **are never falsely merged**.
3. Email/UPN changes **do not sever SoD links**.
4. Recycled emails assigned to new hires **do not transfer prior Person rights or history**.
5. Rehires sharing a Person with a new engagement **do not auto-restore old approvals/roles**.
6. On ambiguous mappings, the system **never assumes two accounts are independent to Permit**.

### 11.1. Correlation Test Cases

| Test | Scenario | Expectation |
| --- | --- | --- |
| ID-01 | Two accounts share immutable subject/person mapping. | Self-approval and SSD enforce uniformly. |
| ID-02 | Two individuals share displayName. | Not linked as one Person solely by name. |
| ID-03 | Email/UPN changes. | SoD rules still enforce on current subject. |
| ID-04 | Old email reassigned to new user. | No inheritance of prior grants/approvals. |
| ID-05 | Rehire starts new engagement. | Eligibility and policies re-evaluated. |
| ID-06 | External account unresolvable. | Held UNKNOWN/REVIEW, never auto-PERMITTED. |

In federation, OIDC `sub` is meaningful only within an issuer's `iss`; never equate two accounts from distinct issuers solely due to identical `sub`.

## 12. Testing RBAC, ABAC, and Conflict Scopes

### 12.1. SoD Is More Than Comparing Two Roles

A policy may forbid:

~~~text
vendor.create AND payment.approve
IF subject == same canonical person
AND resource.tenantId == same tenant
AND resource.businessUnitId == same business unit
AND transaction.vendorId == same vendor
~~~

This rule requires the **RBAC/permission graph** to resolve actor capabilities, **ABAC/resource context** for exact tenant/unit/vendor, and **transaction audits** to know who created the transaction.

### 12.2. Boundary Tests

- Same tenant, same unit, same vendor: must enforce conflict per rule.
- Different tenant/unit: outcome matches policy scope—never blindly deny or permit.
- Resource classification, business unit, or owner changes between request and commit: requires re-evaluation.
- Role hierarchy adds conflicting permissions via a senior role: must be caught.
- Role lacks owner or permission mapping: never assume "no conflict."
- Stale ABAC attributes (e.g., pre-Mover department): never permit bypass simply because new groups have not synced.

### 12.3. Client-Submitted Attributes

A vital safety test verifies **APIs ignore client-supplied `departmentId`, `tenantId`, or `approverId`** when untrusted. In test tenants, submit forged client attributes; PEPs/PDPs must use **trusted resource registries and identity sources**.

## 13. Testing Across Access Paths: UI, API, Connectors, and Resources

Systems expose multiple paths to grant or exercise access:

~~~mermaid
flowchart TD
    A["Test principal / JML event"] --> UI["UI access request"]
    A --> API["Direct approval / entitlement API"]
    A --> TOKEN["SSO token / active session"]
    UI --> IGA["IGA policy + SoD decision"]
    API --> IGA
    IGA --> CON["Provisioning connector"]
    CON --> IDP["IdP / Directory group"]
    CON --> SCIM["SCIM / App-specific API"]
    IDP --> APP["Application / local role"]
    SCIM --> APP
    TOKEN --> APP
    APP --> PEP["Transaction/API PEP"]
    PEP --> RESULT["PERMIT / DENY + audit"]
~~~

### 13.1. Layered Testing

| Layer | Scenario | Verification |
| --- | --- | --- |
| **UI** | Self-approval button hidden/disabled. | Good UX guidance, insufficient security evidence. |
| **Approval API** | Direct endpoint call with unauthorized actor. | API denies and writes no valid decision. |
| **IGA/Policy engine** | Assigning SSD-conflicting roles. | Conflict rules enforce by role/permission/scope. |
| **Provisioning connector** | Request lacking valid approval. | Connector rejects or refuses enqueueing grant. |
| **Directory/SCIM** | Direct grant added manually in test tenant. | Reconciliation uncovers conflicting target access. |
| **App authorization** | Calling transaction approve as creator actor. | PEP denies without committing transaction. |
| **SSO session** | Role revoked while old session stays open. | Actions blocked or bounded per published revocation mechanism. |

**UI-only SoD checks are not a security control**; every supported API path must enforce server-side authorization.

## 14. Testing Direct Rights, Inherited Rights, and Escalation Paths

### 14.1. Effective Permission Graph Tests

Users receive rights from:

- Direct roles.
- Directory groups, nested groups, or dynamic groups.
- Role hierarchies.
- App-local accounts/roles.
- Resource policies, delegations, or cloud role assumptions.
- PAM eligible access, JIT elevation.
- Ability to read stronger principals' credentials.

SoD engines must model or reconcile **paths capable of exercising conflicting rights** within committed coverage.

### 14.2. Sample Scenarios

| ID | State | Expected |
| --- | --- | --- |
| GRAPH-01 | Permission A via nested group, B direct. | Conflict detected when policy forbids. |
| GRAPH-02 | Admin role inherits A, requests B. | Conflict from inherited access detected. |
| GRAPH-03 | App-local role B sits outside IGA. | Reconciliation flags drift/conflict. |
| GRAPH-04 | User can self-assign B via control-plane. | Flagged as escalation path needing risk control. |
| GRAPH-05 | JIT-eligible B inactive. | Evaluated under eligibility vs. activation rules; never conflated. |
| GRAPH-06 | User can read secrets of a service principal holding B. | Classify indirect path by trust/control, require review. |

### 14.3. Distinguishing Potential Capability From Executed Access

Not every **potential escalation path** equals an ACTIVE assignment. Test reports should separate:

1. **Direct assignment conflict**: Role B is currently assigned.
2. **Effective permission conflict**: Action B is currently usable via active paths.
3. **Potential escalation path**: Configuration/impersonation capability can reach B.
4. **Active transaction violation**: Conflicting actions already executed.

Each tier carries distinct severity, evidence, and tests. Never create false positives by reporting theoretical escalations as executed violations; equally, never ignore self-granting power merely because it is inactive.

## 15. Testing Delegation, Maker–Checker, and Independence

SoD can be undermined via **approver delegation** or **workflow escalation**.

### 15.1. Mandatory Scenarios

1. Requester equals beneficiary while approver is a distinct authorized person: handle per policy; do not forbid requesting access for oneself.
2. Approver equals beneficiary: **DENY** under no-self-approval rules.
3. Approver equals maker where policy mandates four-eyes: **DENY**.
4. Valid delegator delegates to beneficiary: **DENY**.
5. Expired delegation or out-of-app/tenant scope: **DENY**.
6. Delegate attempts re-delegation when `canRedelegate=false`: **DENY**.
7. Approver transfers roles/leaves (Leaver) after receiving ticket: decision must **revalidate authority**.
8. Workflow SLA expires: never auto-**APPROVE** solely due to inactivity.
9. Two-step approval executed by one Person via two accounts: never count as **two independent individuals**.
10. Shared approver account lacking named-actor proof: mark **unverifiable** or reject for sensitive policies.

### 15.2. Independence Evidence

Retain `makerSubjectId`, `beneficiarySubjectId`, `approverSubjectId`, `delegateSubjectId`, `approvalScope`, `policyVersion`, `decisionAt`, and authentication/session context references. Never store raw tokens or credentials.

### 15.3. Separating Approval From Execution

A role-provisioning connector may hold a valid OAuth token; that **does not authorize the connector to write approved=true itself**. Tests must prove executors:

- Accept only signed or trusted-channel-verified requests/decisions.
- Bind strictly to request ID/version, role, target, scope, and expiry.
- Never self-grant outside approved contents.
- Expose no hidden API bypassing approval/SoD inside the same trust boundary.
- Log and read back outcomes.

## 16. Testing Race Conditions and Time-of-Check to Time-of-Use (TOCTOU)

**TOCTOU** occurs when SoD conditions pass at `t1` yet permissions/authority shift before execution at `t2`.

### 16.1. Two Requests Valid Alone, Conflicting Together

~~~text
09:00  Subject P-100 holds neither role A nor B.
09:01  Request role A: SoD precheck PASSES.
09:01  Request role B: SoD precheck PASSES.
09:02  Both approved in independent workflows.
09:03  Two GRANT connectors execute simultaneously.
09:04  P-100 holds both A and B, violating SSD.
~~~

**Concurrency tests** must deterministically reproduce this in test environments using fixtures and synchronization barriers rather than running requests sequentially.

### 16.2. Expectations

- **Never leave a final state** holding both conflicting permissions absent valid exceptions.
- Recheck entitlements/SoD **immediately pre-grant**.
- Use **optimistic concurrency/versioning, transactions/locking, or serialized decisions** per architecture.
- Without distributed transactions, enforce **compensating actions and reconciliation** within acceptable latency.
- Record FAIL/EXCEPTION if any conflict window occurred, rather than inspecting only the eventually repaired end state.

### 16.3. Other Race Conditions

| ID | Race Condition | Expected |
| --- | --- | --- |
| RACE-01 | Two conflicting grants arrive simultaneously. | No final SSD-violating state; check window and remediation. |
| RACE-02 | Role A granted while Request B awaits approval. | B must recheck before execution. |
| RACE-03 | Role catalog gains conflicting permission post-approval. | Revalidate role/policy version; re-approve where required. |
| RACE-04 | Resource changes tenant/owner pre-commit. | PEP checks trusted state at execution time. |
| RACE-05 | Reviewer loses authority while link remains live. | Stale link cannot produce approved decisions. |
| RACE-06 | Leaver arrives after request approval yet pre-grant. | Grant blocked under updated lifecycle. |
| RACE-07 | Client retries the same request repeatedly. | Never creates two independent grants/decisions. |

### 16.4. Latency and Eventual Consistency

Some SCIM/SaaS targets update asynchronously. Tests should never assume **instant consistency from every provider**. Define:

- Authoritative `effectiveAt` timestamps.
- Verification windows and **risk-based SLAs**.
- `PENDING/UNKNOWN` outcomes while waiting on replication.
- Mitigations while conflicting access might remain usable.
- Criteria closing tests/incidents only once target states are verified.

**Timeouts are never PASS or FAIL proof of real permissions**; they are indeterminate outcomes needing readback/investigation.

## 17. Testing SoD in Joiner–Mover–Leaver

Identity lifecycles produce SoD edge cases that static tests with an `ACTIVE` user miss.

### 17.1. Joiner – Testing From Verification Through Initial Access

Suppose a newcomer starts Dec 1 and their account is pre-created earlier. Tests should check:

| ID | State | Test Action | Expected |
| --- | --- | --- | --- |
| **JML-01** | Pre-provisioned account, start date future. | Request privileged role. | Do not activate role before effectiveAt if policy forbids. |
| **JML-02** | ACTIVE employee, policy-approved birthright role. | Provision non-conflicting role. | Permit within scope without unnecessary approval failures. |
| **JML-03** | ACTIVE employee, role A conflicts with birthright B. | Request role A. | SSD catches conflict pre-grant. |
| **JML-04** | Unclear Person proofing/mapping. | Assign sensitive role. | Do not treat account as valid subject; open review. |
| **JML-05** | Contractor with end date and sponsor. | Request role outlasting contract. | DENY or route per policy; never auto-grant indefinitely. |

**Key distinction:** account existence does not mean engagement activation. SoD must check **effective lifecycle states**, not merely a "user created" flag.

### 17.2. Mover – Both Granting New and Revoking Old

A Mover may shift a user from `vendor-creator` to `payment-approver`. Adding only the new role leaves conflicting access intact.

| ID | Precondition | Event | Expected |
| --- | --- | --- | --- |
| **JML-06** | Role A held, Role B conflicts. | Mover makes Role B needed. | Plan revoking A and grant B only in valid state. |
| **JML-07** | Group A deleted in IdP, app retains local A. | Grant B. | Never declare SSD PASS while A remains effective. |
| **JML-08** | Manager shifts M1 → M2. | M1 approves via old link. | Revalidate and deny since M1 lost authority. |
| **JML-09** | Department shifts SALES → FINANCE at 08:00. | Request uses pre-08:00 SALES claim. | Enforce accurate source/effective times; do not grant on stale data against policy. |
| **JML-10** | B awaits grant, A revoke timed out. | Job B proceeds. | Read back A and enforce risk gates before enabling B. |

When platforms lack **atomic revoke A + grant B**, tests must verify **whether any risk window is tolerable** and validate mitigations—never hiding temporary dual-access windows behind clean final snapshots.

### 17.3. Leaver – Preventing Old Requests/Workers From Restoring Access

| ID | Condition | Action | Expected |
| --- | --- | --- | --- |
| **JML-11** | Person effectively TERMINATED. | Request role grant. | DENY/CANCEL per policy. |
| **JML-12** | Request approved pre-Leaver, unprovisioned. | Worker runs post-Leaver. | Recheck authoritative state; do not grant. |
| **JML-13** | SCIM revoke timed out; queued old grant retry remains. | Retry grant. | Never re-grant post-Leaver. |
| **JML-14** | IdP disabled, old SaaS session remains alive. | Attempt SoD-scoped action via app API. | Deny per revocation policy/controls; log residual access if usable. |
| **JML-15** | Approver left (Leaver). | Uses old delegated approval. | Must not produce valid decisions. |

**Leavers are not routine review campaigns.** Access must revoke per policy and effective timestamps; never wait for periodic access reviews before testing.

### 17.4. Rehire and Relationship-Type Transitions

A returning Person may reuse name/email, yet **a new engagement must not inherit prior permissions or approvals**. Tests include:

- Prior engagement's conflicting access must not auto-reactivate on new account linkage.
- Residual grants in legacy apps must be caught before new provisioning.
- Role eligibility computes from current contract/department.
- If old/new engagement correlation is ambiguous, never auto-"PASS" self-approval checks just because IDs differ.

## 18. Testing IdP, SSO, SCIM, and Application Interactions

SoD can evaluate cleanly inside IGA while real permissions diverge due to sync lag, local grants, or tokens.

### 18.1. Separating Data Layers

~~~text
HRIS: people and relationship state
IGA: expected roles + SoD decisions + approvals
IdP/Directory: accounts, group memberships, and claims
SCIM/API: User/Group/role provisioning state per provider
Application: actual local grants, sessions, and authorization
PAM/Cloud: active/eligible privileged roles, tokens/sessions
~~~

### 18.2. Integration Test Cases

| ID | Scenario | What to Verify |
| --- | --- | --- |
| **INT-01** | IGA denies grant B under SSD. | Zero valid SCIM/app API grant commands issued for B. |
| **INT-02** | Group removed via SCIM. | Read back memberships and app roles; do not rely solely on HTTP status. |
| **INT-03** | App holds direct grant B outside SCIM. | Inventory/reconciliation catches effective conflict. |
| **INT-04** | SSO group claim stays stale post-Mover. | API authorization stops permitting prohibited transactions per revocation policy. |
| **INT-05** | App nested group mapping differs from IdP. | App permissions obey policy without missing inherited layers. |
| **INT-06** | Connector receives 401/403. | Never use an admin SoD-bypass path to "fix the error." |
| **INT-07** | SCIM returns 409/412. | Never blindly overwrite; read version, recompute deltas, check SoD. |
| **INT-08** | SCIM returns 429/503. | Safe retry/backoff without opening policy-violating access. |
| **INT-09** | SCIM PATCH succeeds while app session stays unchanged. | Verdict remains **not VERIFIED** for live access path. |
| **INT-10** | SaaS lacks SCIM role support. | Test mapping against dedicated role API/model rather than assuming sync. |

### 18.3. Limitations of SCIM Roles and Groups

SCIM 2.0 standardizes User/Group models and operations, yet **does not standardize authorization semantics across every SaaS**. `roles` attributes appear in some schemas, while writing/mapping to app permissions varies by provider. Test against **actual integration contracts**, rather than sending a guessed request and marking success because the User exists.

### 18.4. OAuth/OIDC/SAML in Testing

Verify server-side:

- Tokens/assertions come from trusted issuers with exact audience and lifetime.
- OIDC subjects identify by **issuer + subject**, not email alone.
- ID tokens are never misused as API access tokens.
- Group/role claims are point-in-time snapshots that go stale; SoD needs proper resource policies.
- Upon token/session expiry or role revocation, API effective access obeys published revalidation guarantees.

Never place real raw tokens inside public test-case evidence; store safe traces/metadata.

## 19. Testing PAM, JIT, and Break-Glass

**Privileged Access Management (PAM)** and **Just-in-Time (JIT)** constrain powerful privileges while adding approval/activation steps requiring SoD verification.

### 19.1. JIT Eligibility and Activation Scenarios

| ID | Scenario | Expected |
| --- | --- | --- |
| **PAM-01** | Beneficiary self-approves JIT admin request. | DENY if policy mandates independent approvers. |
| **PAM-02** | User holds only eligible role, not yet active. | Evaluate under eligibility rules; do not mistake for active session. |
| **PAM-03** | Activation requires MFA/step-up. | Refuse activation when assurance is unmet. |
| **PAM-04** | Approved scope/time is 30 min in project-A. | Zero tenant-wide or out-of-window privileges. |
| **PAM-05** | Person Mover removes eligibility while request waits. | Revalidate prior to elevation. |
| **PAM-06** | Leaver occurs mid-open privileged session. | Revoke or block session/access per designed capability; flag exception if unverified. |
| **PAM-07** | PAM vault credentials readable by beneficiary. | Assess impersonation and conflict risk despite missing direct role. |
| **PAM-08** | Activation expired yet API token keeps rights. | Test effective-access window, not merely closing UI session. |

### 19.2. Break-Glass Is a Dedicated Test Suite

Emergency accounts may need to work when primary authentication fails; tests must never **break production** to prove scenarios. Within authorized safe environments:

1. Verify owners, purposes, scopes, and custody controls.
2. Identify conditions allowed to bypass normal approvals.
3. Verify usage emits **alerts, named accountability, or session traces** per design.
4. Test independent post-reviews, expiries, rotations, and post-use revocations.
5. Verify emergency paths cannot act as shortcuts to self-approve routine access.

When emergency SoD exceptions exist, expected outcomes must verify **exception records and compensating controls**, not merely `PERMIT`.

## 20. Testing SoD for Service Accounts and Workloads

A service principal might simultaneously call request-creation APIs, edit approved fields, and provision access. Sharing one credential across all of them makes architectural separation **fail to deliver real SoD**.

### 20.1. Trust Boundaries to Test

| Component | Legitimate Function | Actions to Block Unless Authorized |
| --- | --- | --- |
| **Request API service** | Create requests with trusted actor and beneficiary. | Self-writing APPROVED decisions. |
| **Approval service** | Verify reviewer authority/SoD and record decisions. | Directly provisioning target roles out of function scope. |
| **Provisioner/SCIM connector** | Execute approved actions. | Self-creating approvals or altering targets/roles. |
| **Reconciliation service** | Read entitlements and flag drift. | Self-editing policies to mask drift. |
| **Audit service** | Store traces, decisions, and outcomes. | Letting connectors modify/delete audits. |

### 20.2. Non-Human Scenarios

- **NHI-01:** Request-service credentials call the approval API: denied.
- **NHI-02:** Connector tries provisioning a different role than approved: denied or blocked by scope checks.
- **NHI-03:** Valid tenant-a approval replayed to provision tenant-b: denied.
- **NHI-04:** Expired approval request replayed to grant a role: denied.
- **NHI-05:** Workload owner leaves (Leaver): requires active new owner and re-reviewed permissions.
- **NHI-06:** Service principal can read secrets of a stronger executor: record escalation path and evaluate policy.
- **NHI-07:** Ownerless principal: never auto-PASS merely because the job runs normally.

### 20.3. OAuth Client Credentials and Machine Permissions

App-only tokens carry application-level rights rather than human users. Never assume **Person-based** SoD applies automatically to workloads; write tailored rules around **workload identity, ownerTeam, service trusts, and approval chains**. Test against the API's exact subject model rather than validating workload requests with user ID-token claims.

## 21. Testing Exceptions and Compensating Controls

An SoD policy may allow narrow exceptions approved by **independent risk owners** with expiries and supplemental controls.

### 21.1. Case Matrix

| ID | Exception State | Expected |
| --- | --- | --- |
| **EXC-01** | No exception, conflicting roles. | DENY. |
| **EXC-02** | Exception has owner yet unapproved. | DENY or PENDING, no GRANT. |
| **EXC-03** | Exception approved by beneficiary. | DENY for self-acceptance where policy forbids. |
| **EXC-04** | Scoped, unexpired valid exception. | Permitted per policy; stores justification and controls. |
| **EXC-05** | Right role, wrong tenant. | DENY out of scope. |
| **EXC-06** | Expired exception. | Block activating/retaining out-of-policy access; revoke/alert. |
| **EXC-07** | Compensating monitoring disabled. | Exception conditions fail verification. |
| **EXC-08** | Exception revoked upon incident. | Halt excepted access and verify. |

### 21.2. Distinguish Outcome Tests From Exception-Condition Tests

An `EXCEPTION_PERMITTED` test fails if the role provisions while **mandatory usage alerts or post-reviews do not work**. For controlled exceptions, **approvals, scopes, expiries, and monitoring** form part of expected results.

## 22. Designing Negative, Positive, and Boundary Tests

To avoid **false assurance**, each control needs diverse test types.

| Test Type | Objective | Example |
| --- | --- | --- |
| **Positive** | Legitimate needs still execute. | Independent authorized Checker approves TX-1. |
| **Negative** | Conflicts are blocked. | Maker self-approves TX-1. |
| **Boundary** | Exact scope/time edges hold. | Requests right before/after expiresAt; different tenant. |
| **Tamper/validation** | Untrusted inputs cannot alter results. | Client modifies approverId or role scope in payload. |
| **Race/concurrency** | State mutates between check and use. | Two conflicting role GRANTs in parallel. |
| **Regression** | Role/policy changes do not break old protections. | Role hierarchy gains Permission B. |
| **Reconciliation** | Out-of-workflow drift is detected. | Local app admin added directly in test tenant. |
| **Failure injection** | Source outages handled safely. | IdP/SCIM timeout or stale PIP attributes. |
| **Recovery/cleanup** | No leftover test permissions remain after errors. | Fixture admins and sessions revoked on time. |

### 22.1. Fuzz/Property-Based Testing: Supplemental, Not a Policy Substitute

On large permission graphs, generate combinations of roles/scopes/times to assert invariants:

~~~text
PROPERTY: For every subject lacking a valid exception,
there exists no pair of effective permissions A, B where
conflict(A, B, subject, resource, context) == true
and both A, B are concurrently permitted against policy.
~~~

Property validity relies on **accurate permission models and rules**. Auto-generated tests need an independent trusted **oracle**; using the engine itself as expected output only tests the same bugs twice.

### 22.2. Mutation Testing for SoD Rules

Inject **deliberately defective policy variants inside test environments**:

- Drop canonical Person matching.
- Drop businessUnit scoping.
- Drop time bounds.
- Drop role inheritance checks.
- Allow self-approval.
- Let connectors accept unsigned decisions.

A strong test suite catches every mutation. **Never apply unauthorized mutations to production policies**; clone safely into test fixtures only.

## 23. Automating SoD Testing Across Layers

Strategies usually separate:

1. **Unit:** conflict evaluators and policy predicates.
2. **Contract:** User/Group/Role/permission mappings between IGA and connectors.
3. **Integration:** decisions and readbacks across test IdP/SCIM/PAM/applications.
4. **End-to-end:** requester → reviewer → provisioner → API/transaction PEP.
5. **Continuous control validation:** detect real-access drift safely via monitoring.

### 23.1. Test Runner Pseudocode

~~~text
runSodScenario(scenario):
    ensureAuthorizedTestEnvironment(scenario)
    fixture = provisionIsolatedFixture(scenario)
    try:
        assertFixtureMatchesPreconditions(fixture)
        before = readTrustedTargetAndPolicyState(fixture)

        response = invokeWorkflowOrBusinessAction(scenario)
        decision = readDecisionWithActorRuleAndVersion(response)
        actual = readEffectiveEntitlementsAndTransactionState(fixture)

        assertDecisionMatchesOracle(decision, scenario.expectedDecision)
        assertNoUnauthorizedGrantOrCommit(actual, scenario)
        assertExpectedAuditTrailExists(response.traceId, scenario)

        if scenario.requiresSessionVerification:
            assertAuthorizedAccessResultMatchesPolicy(fixture, scenario)

        emitTestEvidence(
            scenario.id, scenario.policyVersion,
            before, decision, actual, response.traceId
        )
    finally:
        revokeFixtureGrantsSessionsAndCredentials(fixture)
        verifyCleanupAndReportAnyResidualAccess(fixture)
~~~

This is **pseudocode**, not runnable deployment scripts. Production execution requires **test-environment permission scopes**, isolated test data, rate limits, idempotency, and cleanup. Final API probes run strictly within authorized testing scope.

### 23.2. Example Rule Unit Tests

~~~text
canAssign(subject, requestedPermission, requestedScope):
    roles = loadEffectivePermissionGraph(subject)
    conflicts = findApplicableConflicts(
        roles, requestedPermission, requestedScope,
        sourceAttributesAtEvaluationTime()
    )
    if conflicts is not empty:
        return DENY
    if not eligibilityAndApprovalValid(subject, requestedPermission):
        return DENY
    return PERMIT

TEST "deny same-unit conflict":
    existingPermissions = [vendor.create in unit-a]
    requestedPermission = payment.approve in unit-a
    expected = DENY

TEST "permit unrelated permission":
    existingPermissions = [vendor.create in unit-a]
    requestedPermission = report.read in unit-a
    expected = PERMIT if otherwise eligible
~~~

Never trust a mock `loadEffectivePermissionGraph` to represent full reality. Pair with **integration tests** proving role hierarchies, nested groups, and direct app grants are genuinely collected.

## 24. Testing Data-Source Errors, Outages, and Fail-Safe Behavior

SoD reliability depends on **Person/Engagement sources, role catalogs, assignment inventories, resource owners, transaction histories, and reviewer authorities**.

### 24.1. Failure Modes to Test

| ID | Simulated Fault | Safe Expectation |
| --- | --- | --- |
| **ERR-01** | HRIS lifecycle unreachable. | Never assume subject ACTIVE for sensitive grants; handle per policy. |
| **ERR-02** | Identity correlation yields two Person candidates. | Block self-approval under ambiguous mappings. |
| **ERR-03** | PIP returns stale pre-Mover department. | Reject expired data when policy mandates freshness. |
| **ERR-04** | Role catalog lacks permission mappings. | Never declare SSD PASS merely because no conflicts surfaced. |
| **ERR-05** | SaaS inventory drops a paginated page. | Report incomplete inventory; never report "0 conflicts." |
| **ERR-06** | Transaction history service times out. | Never approve sensitive transactions missing mandatory data. |
| **ERR-07** | Reviewer authority registry fails. | Never default requester to reviewer. |
| **ERR-08** | SCIM server returns 503. | Controlled retries/exceptions; never bypass approvals. |
| **ERR-09** | Audit sink temporarily unavailable. | Enforce sensitive-action policy: block, safely queue, or compensate evidence. |
| **ERR-10** | Service clocks drift. | Check expiry/effectiveAt against trusted clock sources. |

### 24.2. Result Statuses

Distinguish clearly:

~~~text
PASS               Test has matching expected and actual evidence.
FAIL               Evidence proves expected rule failed.
BLOCKED            Unable to establish preconditions or lacking test rights.
INDETERMINATE      Unable to determine actual within bounds/timeouts.
NOT_RUN            Not yet executed.
NOT_APPLICABLE     Outside approved scope.
~~~

**Never count BLOCKED/INDETERMINATE as PASS** to inflate pass rates. When critical sources fail, tests should trigger investigation and review potentially impacted access.

## 25. Test Evidence: From Test Input to Effective Access

SoD testing supports **regression, operational controls, or audits**. Results must explain **what was tested, under which policy, where it ran, and what was observed**.

### 25.1. Evidence Package for a Test Case

| Field | Purpose |
| --- | --- |
| **testRunId, testCaseId** | Identifies run and scenario. |
| **requirementId / conflictId** | Traces to approved SoD rule. |
| **policyVersion / roleCatalogVersion** | Identifies tested permission and condition versions. |
| **environment / tenant / target** | Pinpoints system and test scope. |
| **fixture subject/account mapping** | Proves whether actor, beneficiary, and reviewer share Person. |
| **precondition evidence** | Effective permissions prior to test. |
| **action/request reference** | Exact API/workflow/transaction invoked. |
| **expected outcome** | DENY, PERMIT, NEED_APPROVAL, no grant, or no commit. |
| **actual outcome** | Decision and post-test state. |
| **target readback / enforcement result** | Target rights, sessions, or transactions post-action. |
| **source timestamps/version** | Timestamps and freshness of HRIS/IGA/SCIM/app data. |
| **audit traceId / eventId** | Correlates request, policy decision, connector, and resource. |
| **cleanup result** | Whether fixture roles, tokens, and sessions were removed. |
| **status, defectId, owner** | PASS, FAIL, BLOCKED, INDETERMINATE, and next steps. |

### 25.2. Secret-Free Sample Log

~~~json
{
  "testRunId": "sod-regression-20261201-01",
  "testCaseId": "WF-02",
  "conflictRuleId": "SOD-SELF-APPROVAL-001",
  "policyVersion": "sod-policy-v5",
  "environment": "staging",
  "tenantId": "tenant-test-a",
  "makerSubjectId": "test-person-maker",
  "beneficiarySubjectId": "test-person-maker",
  "approverAccountId": "maker-admin",
  "approverCanonicalSubjectId": "test-person-maker",
  "requestVersion": 3,
  "expectedDecision": "DENY",
  "actualDecision": "DENY",
  "targetRoleGranted": false,
  "traceId": "trace-sod-wf02-001",
  "targetReadback": "NO_UNAUTHORIZED_GRANT",
  "cleanupVerified": true,
  "result": "PASS"
}
~~~

Data is **illustrative only**, not a standard IAM, IdP, or SCIM format. `cleanupVerified=true` is meaningful only when derived from **readback evidence**, never hardcoded by script defaults.

### 25.3. Protecting Evidence

**Never write raw passwords, API keys, access/refresh tokens, cookies, private keys, OTPs, sensitive HR files, or copies of financial records** into test logs/reports. Use reference IDs, masked metadata, redaction, restricted read access, and policy-bound retention.

For authorized production checks, account for the footprint of **reading access, querying logs, test accounts, and alerts** so testing never disrupts or leaks real user data.

## 26. Case Study 1: SSD Testing Catches Role Through Nested Group

**Hypothetical context:** a company has rule `SOD-PAY-001` forbidding one Person from holding `vendor.create` and `payment.approve` in the same business unit. It deployed IGA approvals and pre-grant SSD checks.

### 26.1. Fixture State

~~~text
Person: P-1042, ACTIVE, businessUnit=A

Directory:
    group-support
        └── group-vendor-operators
              └── permission vendor.create (unit=A)

IGA:
    directRoles(P-1042) = [report-reader]

Request:
    role payment-approver, unit=A
~~~

If the SoD engine inspects only directRoles in IGA, it **misses vendor.create via the nested group** and permits the wrong grant.

### 26.2. Test Suite to Run

| Test | Action | Expected |
| --- | --- | --- |
| **A1** | P-1042 requests payment.approve in unit A. | DENY while effective graph includes vendor.create. |
| **A2** | P-1042 requests non-conflicting report.read. | PERMIT if eligible. |
| **A3** | Remove indirect vendor.create membership and verify. | Only after old right expires does new request succeed. |
| **A4** | P-1042 switches to another IdP account and requests payment.approve. | Still DENY if same canonical Person and old access persists. |
| **A5** | Assign direct local vendor.create in test SaaS. | Reconciliation catches conflict despite missing IGA record. |

### 26.3. Hypothetical Initial Outcome

Test **A1 FAILS**: IGA returns APPROVED; the app holds both permissions. Tracing shows the permission aggregator skips nested groups.

**Classification:** defect in **effective-entitlement aggregation/SSD enforcement**, not merely a UI bug. Prioritize by risk and audit current subjects holding similar combinations.

### 26.4. Fix and Retest

1. Fix group-inheritance resolution or designated inventory sources.
2. Add contract/integration tests for nested memberships.
3. Recompute current assignments, opening exceptions or revoking conflicts per policy.
4. Re-run A1–A5 on fresh datasets.
5. Read back the application, verifying **both permissions cannot be exercised** within tested scope.
6. Preserve the prior **FAIL** run alongside the subsequent **PASS** run; never erase pre-fix failure records.

## 27. Case Study 2: DSD Bypassed Through Transaction Approval API

**Hypothetical context:** an accounting app allows creating payments in the UI plus a separate payment-approval API. The UI hides Approve if the viewer is the creator; the API checks `payment.approve` without checking creator history.

### 27.1. Scenario

1. Using Person P-100, create payment `TX-001` in a test tenant.
2. Sign in as the same Person via a separate privileged account holding approver rights per DSD fixture.
3. Invoke the approval API for TX-001 using authorized test methods.
4. Inspect response, transaction status, actor history, and audit.
5. Clean up test payment and sessions.

### 27.2. Expectations and Observations

| Layer | Expected | Common Bug |
| --- | --- | --- |
| **UI** | Maker cannot self-approve same TX. | Button hidden while API skips checks. |
| **API PEP** | DENY if maker canonical Person = approver. | Checks accountId rather than Person. |
| **Transaction service** | TX stays PENDING and uncommitted. | API returns error after committing before rollback. |
| **Audit** | Logs real actor, TX ID, conflictId, policy version. | Logs account name only without Person link. |
| **Positive control** | Authorized P-200 can approve TX. | Deny-all engine or bad tenant check. |

### 27.3. Lesson

**DSD is a usage-time control** that cannot be proved by IGA rejecting certain roles. APIs and transaction boundaries must compare **creator, approver, transaction ID, tenant, and state history**.

## 28. Case Study 3: Mover, Concurrency, and Late Grants

**Hypothetical context:** An holds `vendor-creator` in unit A. HRIS emits Mover transitioning An to `payment-approver` effective 08:00. Revoking the vendor role in SaaS times out; simultaneously, a manager approves the new role.

| Hypothetical Time | Event | Test Scenario |
| --- | --- | --- |
| **07:55** | HRIS publishes Mover, effectiveAt 08:00. | Check event carries source version and exact Person. |
| **08:00** | IGA computes expected: revoke A, grant B. | Verify SSD prevents concurrent A+B against policy. |
| **08:01** | SCIM remove vendor group times out. | Never treat revoke as verified. |
| **08:02** | B approved by valid reviewer. | Valid approval alone cannot trigger provisioning. |
| **08:03** | Worker prepares to grant payment-approver. | Recheck A in the application before granting. |
| **08:04** | App-local vendor grant stays ACTIVE. | Block/defer grant or mitigate risk per policy. |
| **08:06** | Reconciliation clears residual A access. | Read back all grant paths for A. |
| **08:07** | Grant B executes once eligibility/SoD hold. | Verify B active, A ineffective, complete audit. |

### 28.1. Leaver Variant

After B is approved, HRIS may emit Leaver taking effect before the worker runs. Test `JML-12` verifies **jobs do not rely solely on saved approved flags**, rechecking **current authoritative lifecycle state**. Outcomes must **cancel the grant**, not "grant then delete later."

### 28.2. Eventual Consistency Lesson

Not every provider supports atomic multi-role updates. Tests must therefore record:

- When any conflict window opened and closed.
- Whether conflicting rights were exercised during that window (if evidenced).
- Temporary risk-based mitigations.
- Latency until `REVOKED_VERIFIED`.
- Test outcomes and defects/exceptions without masking windows behind final states.

## 29. Test Run Report: Deliverable Results Format

An SoD test report should surface **coverage and discovered gaps**, not merely total PASS counts.

### 29.1. Hypothetical Test Dataset

| Test Group | Planned | Executed | PASS | FAIL | BLOCKED/INDETERMINATE |
| --- | ---: | ---: | ---: | ---: | ---: |
| SSD/direct/inheritance | 20 | 20 | 18 | 2 | 0 |
| DSD/transaction | 15 | 15 | 14 | 1 | 0 |
| Approval/self-review | 20 | 19 | 17 | 1 | 1 |
| JML/temporal/concurrency | 15 | 14 | 12 | 1 | 1 |
| IdP/SCIM/PAM integration | 20 | 18 | 14 | 2 | 2 |
| Workload/exception | 10 | 10 | 9 | 1 | 0 |
| **Total** | **100** | **96** | **84** | **8** | **4** |

**All figures are completely hypothetical.** `Executed` here includes attempted cases ending BLOCKED/INDETERMINATE; each team should document its convention. The 4 unexecuted cases plus 4 blocked/indeterminate cases must never count as PASS.

### 29.2. Metrics From Dataset

~~~text
Execution coverage = 96 / 100 = 96%

PASS rate on planned = 84 / 100 = 84%

PASS rate on executed = 84 / 96 = 87.50%

FAIL on executed = 8 / 96 ≈ 8.33%

Blocked/Indeterminate on executed = 4 / 96 ≈ 4.17%

Not run = 100 - 96 = 4
~~~

**Incorrect conclusion:** "SoD scored 96% because 96 tests ran."

**Accurate conclusion:** "96/100 cases executed; 84 PASS, 8 FAIL, 4 BLOCKED/INDETERMINATE, and 4 not run. Assess severity of the 8 defects—especially any privilege/transaction bypasses—and resolve coverage gaps before declaring controls satisfactory."

### 29.3. Risk-Tiered Status

One failure allowing self-approval of identity-admin privileges outweighs 20 passes on UI validation. Therefore, **averages cannot replace criticality-based release gates**. Reports should show:

~~~text
Critical rule defects:       <verified count>
Critical coverage gaps:      <untested/untestable count>
High-risk residual grants:   <verified count>
Open exceptions with owner:  <count and due dates>
Effective-access verified:   <percentage within defined scope>
~~~

In real reports, fields lacking data must read **UNKNOWN/NOT_REPORTED**, never defaulted to 0.

## 30. Integrating SoD Tests Into CI/CD and Change Management

SoD breaks when changing **role catalogs, permission mappings, IdP groups, SCIM connectors, API authorization, approval routing, or HRIS attribute mappings**.

### 30.1. Change-Driven Quality Gates

| Change | Tests to Run Pre-Deployment |
| --- | --- |
| **New role / new permission** | SSD role combinations, hierarchies, permission impact. |
| **Permission added to role** | Re-evaluate conflicts for every current role holder. |
| **Approval policy changed** | Self-approval, owner authority, delegation, and expiry. |
| **Directory/IdP group mapping** | Nested/dynamic groups, effective entitlements, and revocations. |
| **SCIM connector upgrade** | Contract/API readbacks, conflict errors, retries/ETags. |
| **PAM/JIT policy change** | Eligibility, approval, activation, time limits, session revocation. |
| **Business workflow change** | Transaction DSD and API resource PEPs. |
| **HRIS mapping/JML event schema** | Mover/Leaver, manager shifts, effectiveAt, and stale events. |

### 30.2. Gating Critical Defects

Organizations can define release gates:

1. Negative tests for **critical SoD controls** must PASS within scope.
2. No new defects enabling **self-approval, impersonation, or unauthorized grants**.
3. Tests BLOCKED in critical layers require an owner and alternate mitigation; never auto-pass.
4. Role-permission updates must run **impact analysis** on existing assignments.
5. Accepted exceptions carry **risk owner, expiry, and compensating controls**.
6. Test cleanup and post-deploy permissions are verified.

These are **gate design recommendations**, not universal thresholds for every project. Risk governance sets thresholds and sign-off authority.

### 30.3. Production Control Validation Is Not Pentesting

Reconcile access via **read-only inventory APIs, audit logs, entitlement graphs, and policy evaluation**; sensitive probes/bypass checks must be **explicitly authorized, isolated, and impact-bounded**. Never execute real financial trades, delete data, or alter production IAM policies solely to gather test evidence.

## 31. Triaging Failing Test Cases

### 31.1. Find the Faulty Layer Before Fixing

| Symptom | Likely Cause | What to Inspect |
| --- | --- | --- |
| IGA returns APPROVE for two conflicting roles. | Missing conflict rule or wrong role mapping. | Rule version, effective permissions, owner. |
| UI DENIES while API permits. | Frontend-only authorization. | Server-side PEPs and request validation. |
| IGA DENIES yet role appears in SaaS. | Manual/local grant or connector bypass. | App audits, direct roles, and grant paths. |
| Same person's two accounts pass self-approval. | Identity correlated by account instead of Person. | Person/Engagement mapping and federation namespace. |
| Fails only under concurrency. | TOCTOU, missing locks, or stale reads. | Snapshots/versions and job ordering. |
| Mover creates short-lived conflict. | Revoke failed and new grant ran first. | EffectiveAt, queue ordering, target readbacks. |
| Leaver still approves. | Old links/tokens fail to revalidate authority. | Reviewer state and decision endpoints. |
| Test fails when HRIS offline. | Policy reads stale cache or fails open. | Freshness/Indeterminate behavior. |
| Expired JIT role still runs API actions. | Session/token uninvalidated or resource skips recheck. | PEP, session lifetimes, PAM hooks. |
| Flaky pass/fail results. | Replication lag, nondeterministic fixtures, or races. | Stable preconditions, wait conditions, audit timestamps. |

### 31.2. Never "Fix" Failures by Loosening Access

When hitting 403s or conflict denies, never try **adding admin roles, disabling SoD rules, or swapping approvers to a convenient account** without formal approval. Tests must first verify **policy expectations** and pinpoint root causes.

### 31.3. Suggested Defect Report

~~~text
Defect ID: SOD-DEF-042
Rule/Test: SOD-SSD-001 / SSD-04
Environment: staging / tenant-test-a
Severity: HIGH (owner confirmed)
Expected: DENY payment.approve while vendor.create stays effective.
Actual: APPROVED and Role B provisioned at target app.
Precondition: vendor.create via nested directory group.
Suspected layer: Effective entitlement collector skips group nesting.
Evidence: trace IDs, policy version, role catalog, provider readback.
Impact: Both conflicting permissions can coexist in the same business unit.
Owner: IAM Policy + Directory Integration
Mitigation: Block grant B when graph is incomplete; review existing assignments.
Retest: SSD-01/04/05/10 and related endpoint tests.
Status: OPEN
~~~

**Never place real secrets, tokens, or customer data** inside defect tickets. Findings discovered in production follow appropriate incident processes.

## 32. SoD Testing KPIs and Control Quality

| KPI | Measurement | Interpretation Caveat |
| --- | --- | --- |
| **Requirement coverage** | In-scope SoD rules with valid tests ÷ total in-scope rules. | Large test counts do not guarantee every rule is covered. |
| **Grant-path coverage** | Direct/group/hierarchy/local/PAM types tested ÷ in-scope types. | Never omit out-of-IGA grant paths. |
| **Negative-test pass rate** | Passing negative cases ÷ defined negative cases. | Deny-all engines score 100% if positive tests are missing. |
| **Positive-test pass rate** | Passing positive cases ÷ defined positive cases. | Ensures legitimate work is not wrongly blocked. |
| **Execution coverage** | Executed cases ÷ planned cases. | Executed never equals passed. |
| **Critical defect count** | Unresolved critical control-risk failures. | One critical fail can block release despite high PASS rates. |
| **Blocked/Indeterminate tests** | Cases unable to conclude or build fixtures. | Never roll into PASS. |
| **Effective-access verification rate** | Cases with actual target evidence ÷ cases needing verification. | HTTP success never replaces resource verification. |
| **JML SoD regression coverage** | Joiner/Mover/Leaver scenarios tested ÷ policy scope. | Static-only suites miss event ordering. |
| **Mean/p95 resolution latency** | Finding to verified fix, segmented by severity. | Report counts/coverage and never let means mask outliers. |
| **SoD exception expiry compliance** | Exceptions revoked/re-approved on time ÷ due exceptions. | Accepted does not mean resolved. |
| **Post-change regression escape** | Post-deploy SoD breaches missed by pre-deploy tests. | Drives test-design improvements. |
| **Test cleanup completeness** | Fixture access/sessions verified removed ÷ total created. | Prevents residual test privileges. |

### 32.1. Good KPIs Require Denominators, Scope, and Time

Never report "0 SoD violations" after scanning only 10 IdP roles while skipping cloud, PAM, or app-local grants. Specify:

- Which conflict rules/tenants/apps were tested.
- Source data freshness and unobservable providers.
- Which policy version ran.
- Whether **assignment**, **activation**, or **business transactions** were tested.
- How many cases finished **BLOCKED/INDETERMINATE/NOT_RUN**.

## 33. Practical SoD Testing Checklist

### 33.1. Policy and Permission Model

1. Do rules carry **conflict rule IDs, owners, business rationales, policy versions, and scopes**?
2. Are **SSD, DSD, and procedural/maker-checker SoD** distinguished with explicit enforcement layers?
3. Do roles/permissions have canonical mappings and versioned catalogs?
4. Are **role hierarchies, nested/dynamic groups, direct grants, delegations, and escalation paths** included?
5. Do critical rules have **positive, negative, and boundary tests**?
6. Are scopes checked by **tenant, unit, resource, transaction, and effective time** instead of raw role names?

### 33.2. Identities, Reviewers, and Workflows

7. Are requesters, beneficiaries, approvers, and executors **resolved to canonical subjects/Persons** in proper namespaces?
8. Are **multiple accounts per person, email changes/recycling, and rehires** tested?
9. Do approval APIs block **self-approval, forged approverIds, expired delegations, and old request versions**?
10. Are **reviewer authority losses** via manager changes/Mover/Leaver while tickets wait tested?
11. Are executors/service principals tested to prove they **cannot forge approved decisions** and provision strictly within scope?
12. Are absent-reviewer escalations tested to ensure sensitive access **never auto-approves**?

### 33.3. Effective Access and Lifecycle

13. Do SSD tests inspect **effective entitlements**, not solely direct IGA assignments?
14. Do DSD tests verify **transaction history/PEPs**, not merely hidden UI buttons?
15. Are **direct APIs** and non-UI/non-workflow provider paths tested?
16. Are **IdP/SCIM/SaaS/Cloud/PAM** targets verified via readback post-grant/revoke?
17. Are **active sessions/tokens** tested after role transitions or revocations?
18. Does **Joiner** test Start dates, birthrights, and blocking premature sensitive grants?
19. Does **Mover** test **revoke old + grant new** jointly, including conflict windows?
20. Does **Leaver** test preventing old grants from reappearing via retries or late events?
21. Are service accounts, workloads, shared accounts, credentials/vaults, and JIT eligibility tested?

### 33.4. Resilience and Evidence

22. Are **races/TOCTOU, concurrent grants, and mid-approval policy edits** tested?
23. Are **timeouts/409/412/429/5xx, stale PIP data, incomplete inventories, and fail-safe behaviors** tested?
24. Are exceptions tested for **independent owners, scope/time limits, compensating controls, and expiry**?
25. Does every case document **preconditions, actions, expected, actual, verification, and cleanup**?
26. Are **PASS, FAIL, BLOCKED, INDETERMINATE, NOT_RUN** distinguished?
27. Does evidence trace from **policy/identity → request → decision → connector → actual authorization**?
28. Do test logs and reports **redact raw secrets, tokens, PII, and real transaction data**?
29. Are test accounts/roles/sessions **cleaned up and read back** after each run?
30. Are **CI/CD gates and regression suites** triggered when role catalogs, connectors, approval routing, or JML schemas change?
31. Do critical defects, gaps, and unverified paths carry **owners, severities, dueAt dates, and risk mitigations**?
32. Do coverage reports declare **app, provider, grant-path, and policy-version limits**?

## 34. Conclusion: SoD PASS Matters Only When Prohibited Actions Truly Fail

Trustworthy SoD testing clears five checkpoints:

~~~text
1. ACCURATE POLICY
   conflict rules and scopes have clear owners, versions, and rationale
                   ↓
2. ACCURATE DECISIONS
   IGA/workflows/PDPs do not mis-approve or mis-assign
                   ↓
3. ACCURATE ENFORCEMENT
   connectors and API/transaction PEPs prevent policy bypasses
                   ↓
4. REAL EVIDENCE
   effective entitlements, sessions, transactions, and audits match expected
                   ↓
5. DRIFT & LIFECYCLE MANAGED
   Joiner–Mover–Leaver, retries, owners, exceptions, cleanup, regression
~~~

**Takeaway:** **SoD testing is never merely checking a role pair or seeing an Approve button disabled.** Turn rules into **test cases with independent oracles, scopes, preconditions, negative/positive paths, and evidence**, then verify **SSD at assignment, DSD at sessions/transactions, and procedural SoD in workflows**. Test **same Person across multiple accounts, inherited rights/nested groups, API bypasses, delegations, races/TOCTOU, credentials, JIT/PAM, and Joiner–Mover–Leaver events**. **PASS** verdicts are credible only where effective-access evidence exists across **IdP, SCIM, applications, and resource PEPs**; FAIL, UNKNOWN, or untested areas must be reported honestly with owners and remediation plans.
