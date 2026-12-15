# Provisioning Testing in IAM Identity Lifecycle

## 1. What is Provisioning and Why Test It?

**Provisioning** is the process of turning identity governance decisions into actual accounts, attributes, groups, and access permissions across target systems. In Identity and Access Management (IAM), this flow typically originates from an HR source (HRIS), partner management system, or approved access request, passing through an IAM orchestrator, Identity Provider (IdP), directories, the SCIM protocol, and application connectors. **Deprovisioning** is the process of disabling accounts or revoking permissions when grant conditions are no longer valid.

In the **Joiner–Mover–Leaver (JML)** model, provisioning does not merely create accounts during Joiner: during Mover, the system must update attributes, add new permissions, and remove legacy permissions; during Leaver, it must block access and revoke associated entitlements. Provisioning testing must therefore prove **desired state**, **executed actions**, and **effective permissions at the target application**.

Key outcomes:

- Right identity: stable `personId` or `externalId` mapping without misattribution on email changes or duplicate names.
- Right permissions: grant only entitlements satisfying RBAC/ABAC, approvals, least privilege, and Separation of Duties (SoD).
- Right time: honor start dates, role transfer times, termination dates, and synchronization SLAs.
- Right final state: permissions in the IdP and applications reflect the latest request, even across retries and out-of-order events.
- Evidenced: trace requests, approvals, policy decisions, connector responses, errors, and reconciliations.

A workflow reporting `SUCCESS` right after sending an HTTP request when the application has not created the account is a test failure. Conversely, provisioning the wrong person or over-provisioning permissions must also be caught even if the API returns `201 Created`.

## 2. Architecture and System Boundaries to Observe

~~~mermaid
flowchart LR
    H[HRIS / Identity Source] --> E[Event / Request]
    E --> I[IAM Orchestrator]
    P[Policy RBAC / ABAC] --> I
    A[Approval / SoD] --> I
    I --> D[IdP / Directory]
    D --> S[SSO Claims]
    I --> C[SCIM / API Connector]
    C --> T[Target Application]
    D --> R[Reconciliation]
    T --> R
    R --> Q{Matches Desired State?}
    Q -->|Yes| L[Audit Complete]
    Q -->|No| F[Alert / Retry / Remediation]
~~~

Distinguish meaningful boundaries when designing tests:

| Boundary | Inputs / Outputs | Risks to Test |
|---|---|---|
| Source → IAM | Person, status, version, effectiveAt | Missing data, duplicate IDs, wrong timing |
| IAM → Policy | Role, department, attributes, exceptions | Wrong entitlement calculation, unblocked SoD |
| IAM → IdP | Account, groups, attributes, status | Wrong tenant creation, incorrect group mapping |
| IAM → SCIM/API | Create, update, deactivate, membership | Partial failure, timeout, rate limit |
| IdP → SSO → App | Subject, claims, tokens, and sessions | Stale claims, permission caches, app still allows |
| App → Readback | User status and effective permissions | False success reporting, residual access |
| Audit → Monitoring | Correlation ID, outcome, SLA | Unalerted failures or untraceable actions |

Systems may process via queues and eventual consistency. Testing must define policy-based deadlines rather than demanding every target update inside a single transaction.

## 3. Building Test Data and Desired State

Use synthetic identifiers in test environments. A minimal provisioning dataset should include: eligible new hires, role changers, leavers, time-bound contractors, users with special grants, users with changed emails, pre-existing accounts, non-SCIM applications, and failing connectors.

Example request:

~~~yaml
requestId: req-7001
eventId: join-7001-v1
version: 1
personId: test-person-7001
action: JOINER
effectiveAt: 2026-12-01T09:00:00+07:00
attributes:
  department: SALES
  region: VN
  workerType: EMPLOYEE
approvedEntitlements:
  - crm.customer.read.vn
  - sales.dashboard.read
targets:
  - idp
  - crm
  - analytics
~~~

This is an illustrative schema, not a fixed API contract. Each test case should capture three logical snapshots:

1. **Desired state:** status and permissions permitted by policy/approval at the effective time.
2. **Reported state:** what the IAM system and connectors claim to have executed.
3. **Observed state:** accounts, groups, direct grants, and actual access capabilities at each target.

The critical condition is `observed effective grants == approved desired grants` after the convergence deadline, accounting for approved exceptions and valid inherited permissions. Prior to the deadline, `PENDING` may be valid; remaining incorrect past the deadline must fail.

## 4. Testing Account Creation (Create / Joiner)

For creation flows, verify:

- Unverified requests or those missing mandatory approvals do not result in active accounts with access rights.
- Accounts are created in the right tenant/organization and linked via an immutable key, not solely by email.
- Username, name, `externalId`, manager, department, and region map accurately to applications.
- Groups or roles are assigned per policy without automatically granting default admin rights.
- Pre-effective-date permissions follow policy (accounts may be pre-staged without allowing access yet).
- Connector creating the user successfully while failing group assignment must report an incomplete state.
- When replaying a request, no second account or duplicate entitlements are produced.

Example: a Sales employee in VN must be able to view VN CRM records and be denied when accessing other regions' CRM, exporting full datasets, or approving payments. A successful SSO login is only partial evidence; API tests must verify both allowed and forbidden actions.

## 5. Testing Attribute and Permission Updates (Update / Mover)

Movers may simultaneously change `department`, `region`, `manager`, roles, and contract duration. Test both single-field and concurrent multi-field updates. First calculate pre/post permission sets:

~~~text
before = {crm.read.vn, crm.export.limited, sales.dashboard}
desired_after = {finance.report.read, finance.dashboard}

to_add = desired_after - before
to_remove = before - desired_after

unexpected = actual_after - desired_after
missing = desired_after - actual_after

PASS when both unexpected and missing are empty
~~~

In practice, permissions can stem from multiple sources: dynamic groups, nested groups, RBAC, ABAC conditions, or direct in-app assignments. Testing must cover all paths to **effective permissions**. If a user transfers roles while an SSO token still holds old claims, check access via the old session against the approved SLA.

When a new role creates an SoD conflict, such as holding both `payment.create` and `payment.approve`, the system must reject it or require an approved exception. Verify this rule both in the policy engine and at the application enforcement point.

## 6. Testing Deactivation and Revocation (Deactivate / Leaver)

Leaver flows typically must halt new sign-ins, disable target accounts, remove entitlements, and handle tokens/sessions. Verification scope:

| Layer | Test | Pass Criteria |
|---|---|---|
| IdP | New sign-in post-Leaver | Denied within SLA |
| SCIM | `active=false` and account status | Read back accurately |
| Groups and roles | Remove memberships, direct grants | No prohibited effective permissions remain |
| SSO | Issued cookies/sessions | Cannot continue access past deadline |
| Access/refresh tokens | Attempt reuse of old tokens | Follows revocation/expiry mechanism and SLA |
| Local account | Login bypassing SSO | Blocked per revocation scope |
| API key / PAT / SSH key | Call API or connect with old credentials | Credentials appropriately revoked/rotated |
| Service account ownership | Individual owner departs | Handover completed, no former owner access |

A self-contained JWT access token may remain valid until `exp` when the application verifies only its signature. Tests must reflect actual policy and architecture; do not assume IdP disablement instantly invalidates every token. If early revocation is unsupported, the system must evaluate token lifetimes, in-app blocking conditions, and residual risk.

## 7. Testing the SCIM 2.0 Protocol

SCIM typically exposes `Users` and `Groups` resources along with create, read, update, search, and membership operations. Account creation example:

~~~http
POST /scim/v2/Users
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
  "externalId": "test-person-7001",
  "userName": "test7001@example.test",
  "active": true,
  "name": {"givenName": "An", "familyName": "Nguyen"}
}
~~~

Account deactivation example:

~~~http
PATCH /scim/v2/Users/user-7001
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    {"op": "replace", "path": "active", "value": false}
  ]
}
~~~

These are illustrative examples and must be adapted to the SCIM server's schema, identification scheme, and PATCH capabilities. Do not infer from a success response that the application killed sessions; perform GET/readback and access checks.

Key SCIM test categories:

1. Create a new user, GET correct id/attributes, assign groups, and read back.
2. Update a single attribute and verify remaining attributes are not unintentionally overwritten.
3. PATCH groups to add/remove members, verifying duplicate members are avoided.
4. Deactivate a user and verify the application blocks corresponding access.
5. Search/filter/pagination returns the right user; `externalId` mapping never drifts to another person.
6. Retry after timeout when the server already created the account: client must look up before attempting creation again and handle `409 Conflict` properly.
7. `429 Too Many Requests`, `5xx`, connection drop: bounded backoff, error recorded upon retry exhaustion.
8. `404 Not Found`: verify whether the account was legitimately deleted or mapping broke; never assume deprovisioning succeeded without verifying actual permissions.

## 8. Idempotency, Event Ordering, and Final State

Provisioning often consumes webhooks or upstream events. Sources may send duplicates, events may arrive out of order, or consumers may restart. Every request should carry a stable ID and reliable version/sequence to avoid restoring stale permissions.

~~~text
v10 JOINER: SALES
v11 MOVER: SALES -> FINANCE
v12 LEAVER: TERMINATED

Queue arrival order: v10, v12, v11
Final expectation: TERMINATED; must not restore FINANCE permissions from v11.
~~~

Testing **idempotency** goes beyond counting users; check role/group memberships, audit logs, and side effects like email invites, approval requests, or tickets. Reprocessing an event may emit additional log entries, but must never produce extra grants or duplicate identities.

When encountering a stale event, the processor must skip it or recompute against the latest source state. Tests must verify final outcomes at the application rather than just queue status.

## 9. Partial Failures, Retries, and Compensation

Suppose the IdP creates an account successfully while the CRM returns `500`. IAM must record per-target status, retry safely, or raise remediation tasks. If rollback is applied, verify rollback does not strip pre-existing valid permissions.

~~~mermaid
sequenceDiagram
    participant H as HRIS
    participant I as IAM
    participant D as IdP
    participant A as CRM via SCIM
    H->>I: JOINER v1
    I->>D: Create identity
    D-->>I: Success
    I->>A: Create user
    A--xI: Timeout
    I->>A: Lookup by externalId
    A-->>I: User exists, missing group
    I->>A: Reconcile desired groups
    A-->>I: Success
    I->>A: Readback and authorization test
    A-->>I: Expected grants
~~~

Faults to inject include lost response after server processing, rate limits, connector network drop, queue congestion, dead-letter queues, duplicate events, bad mapping data, concurrent update conflicts, and targets supporting only manual operations. Testing must verify:

- Retries use backoff, are bounded, and never bypass approvals.
- States such as `PENDING`, `PARTIAL_FAILURE`, `FAILED`, or equivalents reflect reality honestly.
- Alerts fire and owners are assigned upon SLA breach or retry budget exhaustion.
- Reconciliation brings final state into policy compliance; prohibited permissions are never auto-granted upon replay.
- If compensation exists, compensating actions must not accidentally revoke unrelated valid entitlements.

## 10. Provisioning Test Case Matrix

| ID | Scenario | Expected | Priority |
|---|---|---|---|
| P01 | Valid, approved Joiner | User created with exact grants | Very High |
| P02 | Unverified Joiner | No active permissions granted | Very High |
| P03 | Create user with colliding email | Identities not misbound | Very High |
| P04 | Duplicate Create event | Single logical account, no duplicate grants | Very High |
| P05 | Mover role change | New permissions granted, old removed | Very High |
| P06 | ABAC attribute change | No access outside region/department | Very High |
| P07 | Role creates SoD conflict | Denied or requires approved exception | Very High |
| P08 | Effective Leaver | Login blocked, deactivated and revoked within SLA | Very High |
| P09 | Existing stale token/session | Access ends per revocation/expiry policy | Very High |
| P10 | Timeout after server created user | Lookup and reconcile, no duplicate created | High |
| P11 | Single application failure | Partial failure reported and remediated | High |
| P12 | Out-of-order event | Stale state not restored | Very High |
| P13 | Nested group retains permissions | Residual grant detected | Very High |
| P14 | Connector lacks SCIM support | Verified via API/ticket and access test | High |
| P15 | Service account owner changes | Owner and secrets handed over per policy | High |
| P16 | Reconciliation detects excess permissions | Finding created, fixed, and read back | Very High |

Each test case must record `caseId`, initial state, request/event, policy version, expected state, target systems, timeout/SLA, actual result, evidence, and remediation. For sensitive permissions, emphasize **negative assertions**: the user must be blocked from performing forbidden actions.

## 11. End-to-End Test Automation Example

Python pseudocode uses test clients and an `eventually` function to await convergence. These abstractions must be supplied by the test harness:

~~~python
def test_provisioning_joiner_idempotent(hris, idp, crm, iam, policy):
    person_id = "test-person-7001"
    event = {
        "eventId": "join-7001-v1",
        "version": 1,
        "type": "JOINER",
        "personId": person_id,
        "verified": True,
        "approved": True,
        "department": "SALES",
        "region": "VN",
        "effectiveAt": policy.test_effective_at,
    }
    hris.publish(event)

    eventually(
        lambda: idp.count_by_external_id(person_id) == 1,
        timeout_seconds=policy.provisioning_sla_seconds,
    )
    expected = {"crm.customer.read.vn", "sales.dashboard.read"}
    eventually(
        lambda: crm.effective_permissions(person_id) == expected,
        timeout_seconds=policy.provisioning_sla_seconds,
    )
    assert crm.authorize(person_id, "crm.customer.read.vn") == "ALLOW"
    assert crm.authorize(person_id, "crm.export.all") == "DENY"

    hris.publish(event)  # Replay the same event.
    eventually(
        lambda: idp.count_by_external_id(person_id) == 1,
        timeout_seconds=policy.provisioning_sla_seconds,
    )
    assert iam.audit_contains(event_id=event["eventId"])
~~~

Beyond the above, write equivalent tests for Mover (comparing pre/post permission sets) and Leaver (testing new logins, target permissions, old sessions, and credentials). The `authorize` call should check real enforcement points or APIs; a mock reflecting only policy calculation does not prove application-level permissions.

## 12. Testing Service Accounts, Secrets, and Ownership

Not every principal is an HRIS employee. Service accounts or machine identities require separate owner governance, purpose, entitlements, approval workflows, review periods, and secret rotation policies. When an owner transfers roles or leaves, test that:

1. A new owner is validly assigned, avoiding orphaned service principals.
2. The former owner can no longer view or manage secrets, API keys, or deployment rights.
3. Bot permissions remain aligned with business needs; service accounts running critical workloads are not blindly deleted.
4. Credential rotation runs when policy requires; legitimate consumers keep working and old keys are rejected.
5. Machine permissions are not accidentally granted to human user identities simply because they share an organizational group.

## 13. Auditing, Reconciliation, and Acceptance Criteria

For every provisioning command, collect evidence from **intent** (request source, approvals, policy), **execution** (actions, connectors, retries), and **observed state** (readback at IdP/applications, authorization results). Correlation IDs link asynchronous steps; logs must avoid storing passwords, access tokens, private keys, and unnecessary personal data.

Reconciliation can be computed as:

~~~text
expected = policy.calculate(sourceIdentities, approvedExceptions)
actual = inventory.effectiveAccess(idp, directories, applications)

unexpected = actual.grants - expected.grants
missing = expected.requiredGrants - actual.grants
orphanAccounts = actual.activeAccounts - expected.activeAccounts
~~~

For discrepancies, create findings/tickets with an owner, priority, deadline, and post-fix readback. Distinguish locked accounts holding data required for retention from accounts retaining live access; never automatically delete archived data just because an account is absent from the active HRIS list.

A provisioning test suite is accepted when it thoroughly covers create/update/deactivate, permissions and attributes, critical applications, integration failures, retry/idempotency, out-of-order event handling, tokens/sessions, local accounts, service identities, and reconciliation. PASS verdicts must rest on **policy-compliant effective permissions at target systems within SLA**, not merely HTTP status codes.

## 14. Comprehensive Hands-on Exercise

Simulate employee `test-person-7001` in Sales VN, later transferring to Finance, and finally leaving the company. The landscape includes an HRIS, IdP, SCIM-enabled CRM, and a reporting tool using a custom API. Construct three events—Joiner v1, Mover v2, and Leaver v3—then execute:

1. Joiner: create the correct identity, grant VN CRM permissions, and deny data export.
2. Mover: grant Finance permissions, remove CRM permissions; verify both local roles and stale token claims.
3. Leaver: block new logins, strip grants, and retry with old sessions, tokens, and API keys.
4. Dispatch event v2 after v3 completes; confirm Finance permissions are not resurrected.
5. Trigger a SCIM timeout after a successful operation; verify retries and reconciliation.
6. Shut down the reporting app connector; verify partial failure, alerts, handling, and readback.
7. Export a report with `caseId, desired, observed, timestamp, deadline, evidence, outcome, remediation`.

The goal is proving **the right person, right account, right permissions, right time, and zero residual access after status changes**, evidenced at the actual applications enforcing permissions.
