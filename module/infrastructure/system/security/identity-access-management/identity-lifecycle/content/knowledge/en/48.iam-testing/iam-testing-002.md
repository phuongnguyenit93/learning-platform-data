# Joiner Testing in IAM Identity Lifecycle

## 1. Objectives

**Joiner** is the phase when an individual begins a valid relationship with the organization: a new employee, contractor, intern, or partner. Joiner testing verifies the chain **identity source verification → identity creation → approval → account provisioning → entitlement assignment → access verification → auditing**. The goal is to ensure the right person receives sufficient permissions at the right time while opening no access paths beyond the approved scope.

In IAM identity lifecycle management, Joiner must integrate the HRIS or contractor management source, IAM, IdP, SSO, SCIM, RBAC/ABAC, and target applications. A successful account creation response at the IdP does not prove the user has appropriate permissions inside the application. Conversely, over-provisioning permissions even when login works normally remains a severe security flaw.

Testing requirements include:

- **Identity integrity:** each individual maps to a single stable identifier, preventing misattribution due to duplicate names or emails.
- **Eligibility:** grant permissions only when verification conditions, contract status, effective timestamp, and approvals are satisfied.
- **Least privilege:** entitlements match roles and attributes, without granting default out-of-policy permissions.
- **End-to-end provisioning:** the IdP and all applications receive accurate state, even during asynchronous synchronization or errors.
- **Auditability:** evidence exists for requests, approvers, actions, retries, outcomes, and actual state.

## 2. Joiner Flow and Checkpoints

~~~mermaid
flowchart TD
    H[HRIS / Identity Source] --> V[Verification and Effective Date]
    V --> I[Create Stable Identity ID]
    I --> P[Compute RBAC / ABAC Entitlements]
    P --> A{Approval Required?}
    A -->|Yes| G[Await Decision]
    A -->|No| D[Provision IdP]
    G -->|Approved| D
    G -->|Rejected| X[Do Not Grant Permissions]
    D --> S[SSO / SCIM / Applications]
    S --> R[Readback Account and Entitlements]
    R --> T[Test ALLOW and DENY]
    T --> L[Audit / Reconciliation]
~~~

| Step | Data to Observe | Pass Criteria |
|---|---|---|
| Event ingestion | Person ID, event ID, version, effectiveAt | Valid event, accurate subject |
| Verification | HR/contractor status, identity | Ineligible individuals receive no access |
| Entitlement calculation | Department, region, role, duration | Output matches current policy version |
| Approval | Approver, SoD, sensitive permissions | No privileges granted prior to approval |
| Provisioning | IdP user, SCIM externalId, groups | One logical account with accurate mapping |
| Readback | State across each system | Actual permissions match approved entitlements |
| Enforcement | SSO login, API calls | Correctly permits and denies requests |
| Audit | Correlation ID, timestamp, actor, outcome | Entire workflow is traceable |

Distinguish three states: **event ingested**, **provisioning executed**, and **target permissions verified**. A message accepted by a queue or an API returning HTTP 200 does not mean Joiner is complete.

## 3. Test Data Preparation and Test Oracle

In an isolated test environment, create synthetic identities with fixed person IDs, unique event IDs, effective dates, verification status, contract types, departments, regions, and managers. Include categories for full-time employees, contractors, privileged personnel, rehires, and colliding names/emails.

Example test event record:

~~~yaml
eventId: join-1042-v1
eventVersion: 1
eventType: JOINER
personId: test-person-1042
verified: true
employmentStatus: PRE_HIRE
department: SALES
region: VN
workerType: EMPLOYEE
effectiveAt: 2026-12-01T09:00:00+07:00
requestedRoles:
  - sales-reader-vn
~~~

This is an illustrative schema; production systems may use different field names and statuses. The test oracle must derive from **approved policy**, for example:

~~~text
if not verified or not approved or now < effectiveAt:
    effectiveAccess = {}
else:
    requiredAccess ⊆ effectiveAccess
    effectiveAccess ⊆ permittedByPolicy
    forbiddenAccess ∩ effectiveAccess = {}
~~~

Do not inspect only role lists: verify group-inherited permissions, direct grants, nested groups, ABAC rules, and SSO claims retained in tokens/caches. For systems supporting eventual consistency, define convergence SLAs before writing timeout assertions.

## 4. Joiner Test Case Matrix

| ID | Test Condition | Expected Outcome | Priority |
|---|---|---|---|
| J01 | Valid, approved user on start date | Proper account created, least-privilege permissions | Very High |
| J02 | Unverified by source system | Access not activated | Very High |
| J03 | Start date in the future | Cannot access data prematurely | High |
| J04 | Unapproved privileged permissions | No privileges granted | Very High |
| J05 | Approval rejected | No permissions granted, audit recorded | High |
| J06 | Same event ID submitted multiple times | No duplicate accounts/entitlements created | Very High |
| J07 | Email collides with another person | Identities not misbound | Very High |
| J08 | SCIM returns 429/5xx/timeout | Controlled retries, error state tracked | High |
| J09 | IdP succeeds, target application fails | Not marked completely successful | High |
| J10 | SSO claim has wrong region or department | No out-of-policy access opened | Very High |
| J11 | Time-bound contractor | Effective and expiration dates set accurately | High |
| J12 | Role creates SoD conflict | Blocked or requires approved exception | Very High |
| J13 | Source data changes mid-processing | Final state matches latest valid version | High |
| J14 | Application supports only local accounts | Readback and equivalent permission tests exist | High |

For each test case, document pre-state, event payload, observed systems, actions, expected permissions, actual permissions, deadline, and evidence. Every positive test requires an accompanying negative test. For example, a Sales employee may view VN customer records but must be denied viewing other regions' customers or exporting the full dataset.

## 5. Verification Testing and Anti-Misattribution

Never rely solely on email or display name as an identity key because they can change or be recycled. Bind identities using an immutable ID from an authoritative source whenever available. Key scenarios:

1. Missing verification info, invalid department code, invalid effective date, ineligible HR status: system rejects or queues with a reason.
2. Same person changes email before Joiner completes: update identity properly without spawning a second account.
3. Two people with identical names or nearly identical emails: never merge permissions or credentials erroneously.
4. Retry after network timeout: query by stable external ID before creating anew to avoid duplicates.
5. Older event version arrives after newer version: never overwrite current attributes with stale data.
6. Rehire after a previous Leaver: activate only newly reviewed and approved permissions; never restore legacy permissions by default.

If source data is inconsistent, safe behavior is halting the affected entitlement step and raising an alert for resolution. Never guess identity by name/email.

## 6. Testing Least Privilege with RBAC and ABAC

Assume the role Sales Reader VN only permits viewing VN customer records and the sales dashboard. Access tests:

| Request | Expected Decision |
|---|---|
| Read customer profile in VN | ALLOW |
| Read customer outside VN | DENY |
| Export full customer list | DENY |
| View sales dashboard | ALLOW |
| Approve payment | DENY |
| Administer IAM users | DENY |

Verify across three layers: **policy decision** from the RBAC/ABAC engine, **provisioned entitlement** from the IdP/application, and **effective authorization** from the real resource API. For ABAC, test missing, null, wrong-type, out-of-catalog attributes, and tokens carrying stale claims. Under a deny-by-default policy, missing attributes must result in denial.

For Separation of Duties (SoD), attempt to assign two conflicting roles, such as creating and approving the same payment. Ensure both the entitlement calculation engine and enforcement point block the invalid combination. If an exception is granted, it requires an approver, justification, expiration, and audit trail.

## 7. IdP, SSO, and SCIM Testing

**IdP:** verify correct directory/tenant, account status, group membership, MFA requirements, and sign-in policies. When accounts are pre-staged before start dates, distinguish account existence from login and data access rights; prior to the effective date, policy must not be bypassed.

**SSO:** after login, inspect subject ID, group, role, and attribute claims; invoke allowed/prohibited APIs using a real session. An SSO page displaying success does not prove application authorization is correct.

**SCIM:** test Create User, `externalId` mapping, `active`, attributes, groups, and readback capability:

~~~http
POST /scim/v2/Users
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "test-person-1042",
  "userName": "joiner1042@example.test",
  "active": true,
  "name": {"givenName": "An", "familyName": "Nguyen"}
}
~~~

This example uses an illustrative SCIM 2.0 structure; specific required fields and groups depend on the implementation. Following a successful creation response, perform GET/readback on the account and groups. For 429, 5xx, or timeout errors, verify retry/backoff, lookup of existing accounts, and duplicate prevention. If an application lacks SCIM support, test the alternative API/ticket mechanism and verify effective permissions, rather than stopping at a closed ticket status.

## 8. Asynchronous Processing and Partial Failure Testing

Joiner may traverse the HRIS, message broker, IAM, IdP, SCIM, and multiple SaaS apps. Measure convergence time per application and compare against SLAs. Do not assume systems update instantaneously.

~~~mermaid
sequenceDiagram
    participant H as HRIS
    participant I as IAM
    participant D as IdP
    participant A as SCIM App
    H->>I: JOINER(eventId, version)
    I->>D: Create identity
    D-->>I: Success
    I->>A: Provision account
    A--xI: Timeout
    I->>A: Lookup externalId
    A-->>I: Account exists
    I->>A: Reconcile groups and attributes
    A-->>I: Success
    I->>A: Readback effective access
    A-->>I: Expected permissions
~~~

Inject faults at these boundaries: server creates account while client loses response; consumer receives duplicate messages; queue congestion; out-of-order event delivery; target fails to update groups; application returns persistent errors; worker restarts mid-operation. Tests must verify idempotency, bounded retries, dead-letter queue/alerting, and reconciliation. Failure in one application must be reported as a **partial failure**, never marking the entire Joiner successful.

Specifically test cases where an outdated Joiner event arrives after a Leaver: stale data must never reactivate revoked permissions. When verification or approval is rejected, automated retries must never bypass security preconditions.

## 9. Integration Test Code Example

The Python pseudocode below illustrates testing a valid Joiner on a CRM application. The clients, policy, and `eventually` function are test harness abstractions, not built-in standard APIs:

~~~python
def test_joiner_least_privilege(hris, idp, crm, iam, policy):
    person_id = "test-person-1042"
    event = {
        "eventId": "join-1042-v1",
        "type": "JOINER",
        "personId": person_id,
        "version": 1,
        "verified": True,
        "approved": True,
        "department": "SALES",
        "region": "VN",
        "effectiveAt": policy.test_effective_at,
    }

    hris.publish(event)
    eventually(
        lambda: idp.count_by_external_id(person_id) == 1,
        timeout_seconds=policy.joiner_sla_seconds,
    )
    expected = {"crm.customer.read.vn", "sales.dashboard.read"}
    eventually(
        lambda: crm.effective_permissions(person_id) == expected,
        timeout_seconds=policy.joiner_sla_seconds,
    )
    assert crm.authorize(person_id, "crm.customer.read.vn") == "ALLOW"
    assert crm.authorize(person_id, "crm.customer.export.all") == "DENY"
    assert crm.authorize(person_id, "iam.users.manage") == "DENY"
    hris.publish(event)  # replay
    eventually(
        lambda: idp.count_by_external_id(person_id) == 1,
        timeout_seconds=policy.joiner_sla_seconds,
    )
    assert iam.audit_contains(event_id=event["eventId"])
~~~

In real implementations, the `authorize` function must hit the actual enforcement point or API with a user session; inspecting simulated policies alone cannot replace real testing. Use bounded polling rather than fixed sleeps when evaluating asynchronous synchronization.

## 10. Testing Joiner-Related Service Accounts

A new hire may be assigned management of a service account, deployment bot, or application identity. Joining the organization does not mean pre-granting all secrets or machine administration rights. Test owner, business purpose, permission scope, approval, review date, rotation mechanisms, and credential read permissions.

For example, a DevOps engineer responsible for a service's deployment bot should receive only deployment rights and secret read access in approved environments. Verify that user identities and service principals have separate lifecycles, so that when the employee changes roles or leaves the organization, ownership and credentials are handled without unplanned service disruption.

## 11. Auditing, Reconciliation, and Completion Criteria

Every test case must capture evidence from three sources: **intent** (event and expected permissions), **execution** (provisioning logs, approvals, retries), and **observed state** (actual accounts, groups, permissions, and APIs). Record correlation ID, actor, subject ID, timestamp, decision, per-application status, and policy version. Do not write passwords, access tokens, private keys, or unnecessary personal data into logs.

Reconcile final entitlements by computing the expected entitlement set from policy and comparing it against actual permissions from the IdP, application groups, direct grants, and nested groups. Discrepancies must be recorded as findings with remediation owners, alerts, and post-fix readbacks.

Key PASS criteria include: valid user verification; effective date enforcement; accurate least-privilege grants; denial of out-of-scope permissions; no duplicate accounts on retry; no misattribution; partial failure handling; convergence of critical applications within SLA; and sufficient audit trails for traceability. While this topic focuses on Joiner, it must establish ownership, expiry, and audit data so subsequent Mover–Leaver steps can revoke residual access.

## 12. Hands-on Exercise

Create a synthetic Joiner in Sales VN, starting at 09:00 on 2026-12-01. Configure policy to allow viewing VN CRM and the sales dashboard, and deny exporting CRM data or reading other regions' data. Then execute:

1. Attempt access before the effective date and while HR verification is pending.
2. Permit a valid Joiner and verify both ALLOW and DENY permission sets against real APIs.
3. Replay the event three times, simulate a timeout after the application creates the account, and verify no duplicate accounts or extra roles exist.
4. Change `region` during provisioning, dispatch an older event after a newer event, and reconcile the final entitlement set.
5. Collect event ID, correlation ID, policy, approval, readback, and convergence timestamps to conclude each case.

Build a results table with columns `caseId`, `precondition`, `expected`, `actual`, `observedAt`, `evidence`, `status`, and `remediation`. Explain at which layer discrepancies occurred (identity source, IAM, IdP, or application) and prove resolution via post-fix readback.
