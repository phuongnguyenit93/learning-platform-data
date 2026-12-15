# Testing Authorization Policy in IAM Identity Lifecycle

## 1. Objectives and Scope

An **authorization policy** is the set of rules deciding **which actions an identified subject may perform on which resources, under what context**. Authentication (AuthN) verifies identity; authorization (AuthZ) enforces permissions. A user who logs in successfully via SSO must still be denied when calling APIs outside approved entitlements.

Within the **IAM testing** chapter of module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`, authorization testing must closely track the **Joiner–Mover–Leaver (JML)** lifecycle. Joiners receive least-privilege permissions per role; Movers gain new permissions and lose old ones; Leavers lose access once no valid relationship remains. Updates across HRIS, IAM, IdP, SCIM, and applications may experience delays or partial failures. Therefore, testing must observe both **policy decisions** and **effective permissions at enforcement points**.

Testing objectives include:

1. Subjects, actions, resources, and contexts are evaluated under the right policy version.
2. Approved permissions are allowed; unapproved permissions are denied.
3. RBAC, ABAC, direct grants, inherited permissions, exceptions, and Separation of Duties (SoD) are handled consistently.
4. JML state changes are reflected across all applications within SLA.
5. No residual access remains from nested groups, old sessions, stale tokens, or ACLs outside the IdP.
6. Every decision carries sufficient audit evidence to explain, reconcile, and remediate discrepancies.

## 2. Permission Decision Model: Subject, Action, Resource, Context

An authorization check request can be described using four components:

~~~json
{
  "subject": {
    "personId": "test-person-720",
    "employmentStatus": "ACTIVE",
    "department": "SALES",
    "region": "VN",
    "roles": ["sales-reader"]
  },
  "action": "customer.read",
  "resource": {
    "type": "crm-customer",
    "id": "test-customer-31",
    "region": "VN",
    "ownerGroup": "sales-vn"
  },
  "context": {
    "time": "2026-12-03T10:00:00+07:00",
    "deviceTrusted": true
  }
}
~~~

This is illustrative data, not a fixed schema. An **RBAC** system typically maps `roles` to permitted action sets. An **ABAC** system also compares subject, resource, and context attributes—such as allowing only VN-region staff to read VN customer data. Both can be combined.

The **Policy Decision Point (PDP)** produces a decision (ALLOW/DENY or specialized results); the **Policy Enforcement Point (PEP)** actually blocks or permits the request; the **Policy Information Point (PIP)** supplies required attributes. When caching is used, when the PDP decides and when the PEP enforces may diverge.

~~~mermaid
flowchart LR
    U[Authenticated Client] --> E[PEP: API Gateway / Service]
    E --> D[PDP: Evaluate Policy]
    I[PIP: HRIS / IdP / Attributes] --> D
    P[Policy & Approved Exceptions] --> D
    D -->|ALLOW| E
    D -->|DENY| E
    E --> R[Protected Resource]
    E --> L[Audit Decision + Enforcement]
~~~

Tests must verify **two distinct layers**: the PDP returns the expected decision and the PEP enforces that decision properly. A PDP returning DENY while the API still returns data is a critical failure, even if IAM logs appear correct.

## 3. Building an Independent Policy Oracle

A **test oracle** computes expected outcomes independently without merely copying outputs from the system under test. First obtain the approved policy baseline: roles, permissions, ABAC conditions, deny/allow precedence, exceptions, effective dates, and conflict resolution rules.

Illustrative policy example:

| Condition | Expected |
|---|---|
| Active VN Sales employee reads VN CRM | ALLOW |
| VN Sales employee reads other region's CRM | DENY |
| Sales exports full customer dataset | DENY |
| Finance reads reports within approved duties | ALLOW |
| Subject has `employmentStatus=TERMINATED` | DENY for interactive access |
| Unapproved administrative role | DENY administrative permissions |
| Mandatory authorization attribute missing | DENY per fail-closed policy |
| Approved, unexpired exception | ALLOW within exception scope |
| Expired exception | DENY permissions granted solely via exception |

Simple oracle model:

~~~text
expected(subject, action, resource, context):
    if lifecycleStatus(subject) not in allowedStates:
        return DENY
    if anyApplicableExplicitDeny(subject, action, resource, context):
        return DENY
    if approvedGrantApplies(subject, action, resource, context):
        return ALLOW
    return DENY
~~~

The ordering above is a **deny-overrides policy example**, not a universal specification for every policy engine. If a product uses another combining algorithm, the oracle must reflect the approved configuration. Distinguish **lacking permission** from **attribute lookup error**: systems generally must fail closed when critical authorization data is missing, logging an incident rather than silently permitting access.

## 4. Designing Test Data and Access Matrices

Create synthetic identities: pre-effective Joiner, active employee, transferring employee, suspended user, Leaver, user with special privileges, expiring contractor, and service principal. Create resources with varying owners, data regions, and sensitivity levels. Resources must contain dummy data to verify APIs do not leak unauthorized information.

| Subject | Action | Resource | Expected Outcome |
|---|---|---|---|
| Active VN Sales | `customer.read` | VN Customer | ALLOW |
| Active VN Sales | `customer.read` | SG Customer | DENY |
| Active VN Sales | `customer.export.all` | CRM | DENY |
| Active Finance | `report.read` | Scoped Finance report | ALLOW |
| Active Finance | `iam.role.admin` | IAM role | DENY |
| Sales before start date | `customer.read` | VN Customer | DENY |
| Leaver | `customer.read` | VN Customer | DENY |
| Report-read-only service principal | `report.delete` | Finance report | DENY |

To avoid testing only the "happy path," pair every ALLOW case with a corresponding DENY case. For multi-tenant apps, test identical resource IDs belonging to another tenant to uncover **Broken Object Level Authorization (BOLA)**. For APIs with sensitive fields, check **field/attribute-level permissions** and write operations, not just HTTP GET.

## 5. Testing RBAC: Roles, Inheritance, and Direct Grants

RBAC may assign permissions via direct roles, group mappings, inherited roles, or nested groups. Verify:

- Approved roles hold exact permission sets without inadvertently containing admin privileges.
- Multi-role users receive the union of permissions per actual policy algorithms.
- Nested groups or inherited roles do not yield out-of-scope permissions.
- Revoking a direct role is insufficient if permissions persist through another group.
- Mapping updates in IdP/SCIM actually alter permissions inside the application.
- Direct in-app permissions are discovered and managed as a distinct entitlement source.

For example, user `test-person-720` is removed from `sales-admin` at the IdP yet retains `crm.export.all` via a local role. A test checking only IdP membership might PASS, whereas an export API test must FAIL and catch the residual access.

Reconcile **effective grants** against **approved grants**:

~~~text
actual = resolveDirectAndInheritedGrants(subject, applications)
expected = approvedPermissions(subject, policyVersion, effectiveTime)
unexpected = actual - expected
missing = expected - actual
PASS when unexpected = {} and missing = {}
~~~

The `actual` set must incorporate application-specific permissions and indirect grant paths, not merely IdP group lists.

## 6. Testing ABAC: Attributes, Data Boundaries, and Time

ABAC evaluates subject, resource, action, and environment attributes. For every decision-driving attribute, construct equivalence classes and boundary values:

| Attribute | Positive Case | Negative / Boundary Case |
|---|---|---|
| `region` | Subject and resource both VN | Different region, null, invalid string |
| `department` | Department matching permission | Old department, wrong code |
| `contractEndAt` | Before deadline | At deadline and past deadline |
| `classification` | Matching access level | Resource more sensitive than allowed |
| `deviceTrusted` | Eligible device | False, missing, or unverified value |
| `projectId` | Same approved project | Resource belonging to another project |

Test time zones, exact comparisons at `effectiveAt`, and changes near policy refresh boundaries. If ABAC relies on token claims, a session issued prior to Mover may still hold `region=VN` even after HRIS transferred the user elsewhere. Tests must verify the PEP stops honoring stale privileges past the defined SLA.

**Never trust client-submitted attributes** unless verified by the server. For instance, a request body specifying `department=FINANCE` must never self-elevate privileges. Test tampering with untrusted claims/headers and verify decisions still rely on verified attribute sources.

## 7. Testing Separation of Duties and Temporary Privileges

**Separation of Duties (SoD)** prevents a subject from holding or exercising conflicting permissions, such as both creating and approving the same payment when policy forbids it. Test at two levels:

1. **Static SoD:** when assigning roles, IAM detects the conflict and rejects or requires an exception approval.
2. **Dynamic SoD:** when executing a transaction, the PEP enforces conditions such as preventing the creator from approving the same transaction, even if both roles are validly held.

A temporary exception requires an approver, justification, scope, expiration, and audit trail; tests must prove the exception applies strictly within scope and expires on time. For privileged access, test real permissions in the console/API after approval, after expiry, and when the subject changes roles.

## 8. JML: Permission Transitions and Event Ordering

### Joiner

New hires may have accounts created before their start date without operational permissions. After verification and approval, grant least-privilege entitlements by role and attributes. Tests must verify both sufficient access and denial of out-of-scope actions.

### Mover

User transfers from Sales to Finance: expect Finance permissions added and invalid Sales permissions removed. Check direct grants, nested groups, ABAC caches, tokens holding stale claims, and API access during transition windows. If a grace period is needed to retain old permissions, allow it only when explicitly specified by policy/exception.

### Leaver

Once Leaver takes effect, block interactive access and handle app permissions, sessions, and credentials within SLA. Do not rely solely on SCIM `active=false`; use pre-Leaver sessions/tokens to attempt reading real resources.

### Duplicate or Out-of-Order Events

~~~text
v10 JOINER: SALES
v11 MOVER: FINANCE
v12 LEAVER: TERMINATED

Arrival order: v10, v12, v11
Final expectation: TERMINATED; late event v11 must not re-grant FINANCE.
~~~

The system needs versioning or authoritative source verification before restoring permissions. Replaying the same event must never generate duplicate grants or unintended permissions.

## 9. Testing Policy Across IdP, SSO, SCIM, and Applications

IdP/Directory typically provides groups, roles, and attributes; SCIM synchronizes them to applications; SSO carries identity/claims in sessions. Application PEPs may inspect token claims or query permissions in real time.

Required checks:

1. **Policy engine:** PDP returns accurate decisions for requests built from policy data.
2. **IdP mapping:** groups, roles, claims, and key attributes match the source of truth.
3. **SCIM provisioning:** group updates/permission revocations are received and read back accurately by applications.
4. **Tokens/sessions:** stale claims do not grant expired permissions; timeouts, refreshes, and revocations follow design.
5. **API enforcement:** ALLOW requests genuinely succeed; DENY requests return no data and mutate no resources.
6. **Local grants:** accounts holding local roles do not create bypasses around central policy.
7. **Failure behavior:** when the policy engine or PIP fails, the application follows its approved failure mode and never accidentally fails open for sensitive resources.

For APIs returning `401 Unauthorized` when unauthenticated or `403 Forbidden` when lacking permission, distinguish the failing layer. Tests should not assert HTTP codes alone: verify sensitive data is unexposed and write operations produce no side effects.

## 10. Authorization Test Case Matrix

| ID | Scenario | Expected | Priority |
|---|---|---|---|
| Z01 | Valid role accesses in-scope resource | ALLOW | High |
| Z02 | Insufficient role calls sensitive action | DENY | Very High |
| Z03 | Change resource ID to another tenant | DENY, no data leaked | Very High |
| Z04 | Nested group grants unexpected permissions | Excess entitlement detected | Very High |
| Z05 | Claim/attribute missing or wrong type | Safe decision per policy | High |
| Z06 | ABAC region change | No access to old region past SLA | Very High |
| Z07 | Pre-effective Joiner | No access granted | Very High |
| Z08 | Mover role change | New permissions added, old revoked | Very High |
| Z09 | Leaver with stale session/token | No access beyond deadline | Very High |
| Z10 | Static or dynamic SoD violated | DENY or approved exception | Very High |
| Z11 | Privileged exception expired | DENY outside permitted window | Very High |
| Z12 | SCIM update fails on one target | Partial failure, alert, reconciliation | High |
| Z13 | Stale event arrives after Leaver | Grants not reactivated | Very High |
| Z14 | Local grant persists post-IdP group removal | Residual access detected at API | Very High |
| Z15 | PIP/PDP unavailable | Handled per failure policy, no bypass | Very High |
| Z16 | Service principal calls out-of-scope API | DENY | High |

Beyond ALLOW/DENY decisions, tests must verify accurate policy versions, resources, timestamps, access outcomes, and audit correlation IDs.

## 11. End-to-End Test Automation

Python pseudocode illustrating policy and enforcement testing. Clients, `eventually`, and `policy` are test harness abstractions, not standard APIs:

~~~python
def test_authorization_after_mover(hris, iam, crm, finance, policy):
    person_id = "test-person-720"
    event = {
        "eventId": "mover-720-v18",
        "personId": person_id,
        "type": "MOVER",
        "version": 18,
        "department": "FINANCE",
        "approved": True,
        "effectiveAt": policy.test_effective_at,
    }
    hris.publish(event)

    eventually(
        lambda: finance.request_as(person_id, "report.read").allowed,
        timeout_seconds=policy.grant_sla_seconds,
    )
    eventually(
        lambda: crm.request_as(person_id, "customer.read.vn").denied,
        timeout_seconds=policy.revoke_sla_seconds,
    )
    assert crm.request_as(person_id, "customer.export.all").denied
    assert iam.audit_contains(event_id=event["eventId"])

    hris.publish(event)
    assert iam.identity_count(person_id) == 1
~~~

To test session-induced residual access, retain a token/session issued before Mover and re-invoke the prohibited API. For resource IDs, test both authorized IDs and IDs owned by other users/tenants. Never substitute a policy mock for real PEP testing.

## 12. Auditing, Reconciliation, and Completion Criteria

Every authorization test result must trace:

- **Intent:** policy, roles/attributes, exceptions, approvals, and JML events.
- **Decision:** how and why the PDP decided, policy version, and relevant conditions.
- **Execution:** IdP/SCIM updates, API enforcement, execution outcomes, and sync errors.
- **Observation:** effective permissions, ALLOW/DENY access checks, convergence times, and SLA variance.
- **Remediation:** residual access findings, owners, corrective actions, and readback outcomes.

Never log plaintext access tokens, passwords, private keys, or unnecessary personal data. On authorization errors, API messages should avoid leaking the existence of unauthorized resources, depending on security design.

A test suite passes when decisions and enforcement both reflect policy, positive and negative cases exist, JML transitions stay within SLA, excess grants in target systems are caught, and audit evidence is complete. Never treat an IAM group record alone as sufficient proof that application permissions have been revoked.

## 13. Hands-on Exercise

Simulate employee `test-person-720` in Sales VN holding VN CRM read permissions; later transferring to Finance and offboarding. The system consists of an HRIS, IdP, SCIM-enabled CRM, and Finance application.

1. Write a policy matrix for `customer.read`, `customer.export.all`, `finance.report.read`, and `finance.payment.approve`.
2. Create RBAC/ABAC test cases covering same-region, cross-region, cross-tenant resources, missing attributes, and unapproved roles.
3. Test pre-effective Joiner, then active Joiner; record ALLOW/DENY results.
4. Dispatch a Mover event, measuring when Finance permissions arrive and CRM permissions are revoked.
5. Keep a direct CRM grant and an old session to prove reconciliation and API tests uncover residual access.
6. Dispatch Leaver and then replay an old Mover; verify Finance permissions are not restored.
7. Export a table with `caseId, subject, action, resource, context, policyVersion, expected, actual, observedAt, evidence, outcome`.

Tie every discrepancy to data source, policy decision, provisioning, or enforcement to fix root causes. The value of **authorization policy testing** lies in proving **the right person is permitted the right action on the right resource under the right conditions at the right lifecycle stage**, while preventing residual access.
