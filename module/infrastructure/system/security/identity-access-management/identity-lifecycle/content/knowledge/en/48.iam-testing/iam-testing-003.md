# Mover Testing in IAM Identity Lifecycle

## 1. What is a Mover?

In the **Joiner–Mover–Leaver (JML)** model, a **Mover** is an event where an active identity changes role, department, organizational unit, work location, contract type, manager, or responsibilities. Mover testing verifies the entitlement update process when identity attributes change, particularly **revoking permissions that are no longer valid**. Someone transferring from Sales to Finance may receive new financial reporting permissions while losing unneeded Sales permissions.

In the IAM identity lifecycle management module, changes may traverse HR data sources (HRIS), IAM, the Identity Provider (IdP), SSO, SCIM, and internal applications. Access decisions may be computed via RBAC (roles) or ABAC (attributes). The testing objective is to prove the identity is updated accurately, new permissions are granted on time, and no residual access remains from retained legacy groups, old sessions, direct grants, or inherited permissions.

A Mover flow passes only when three conditions hold simultaneously:

1. **Identity continuity:** the same person retains a stable identity without accidentally creating a new account.
2. **Post-change permissions match policy:** necessary permissions are granted, and unneeded old permissions are removed within the allowed timeframe.
3. **Effective permissions verified:** the IdP, applications, APIs, SSO sessions, and enforcement components no longer permit revoked actions.

## 2. Mover Event Model and Expected Entitlement Set

Example employee `person-204` transferring from Sales in Vietnam to Finance:

~~~yaml
eventId: mover-204-v12
eventVersion: 12
eventType: MOVER
personId: person-204
effectiveAt: 2026-12-10T09:00:00+07:00
previous:
  department: SALES
  region: VN
  managerId: manager-1
current:
  department: FINANCE
  region: VN
  managerId: manager-2
approvalId: approval-finance-204
~~~

This is illustrative data; field names and statuses may differ in real systems. `personId` must remain stable when email or display name changes. Use `eventVersion` or another ordering mechanism to discard stale events.

Example entitlement set:

~~~text
before = {
  "crm.customer.read.vn",
  "crm.export.limited",
  "sales.dashboard.read"
}
after_expected = {
  "finance.report.read",
  "finance.dashboard.read"
}

add    = after_expected - before
remove = before - after_expected
unexpected_after = after_actual - after_expected
missing_after    = after_expected - after_actual

PASS when both unexpected_after and missing_after are empty
~~~

Where shared permissions or approved exceptions exist, `after_expected` must include them alongside their effective durations. **Never assume all old permissions must vanish**: retained permissions must be grounded in current policy, not caused by the system accidentally skipping revocation.

## 3. Mover Flow to Test

~~~mermaid
flowchart TD
    H[HRIS / Change Source] --> V[Validate Event and Version]
    V --> P[Compute New Entitlements from RBAC / ABAC]
    P --> S{SoD / Privilege Approval}
    S -->|Allowed| C[Plan Grant and Revocation]
    S -->|Unapproved| B[Hold in Controlled State]
    C --> I[Apply Changes at IAM / IdP]
    I --> A[SCIM / Application APIs]
    A --> R[Readback Final State]
    R --> T[Test ALLOW and DENY Permissions]
    T --> Q{Matches Policy?}
    Q -->|Yes| L[Audit Success]
    Q -->|No| F[Alert, Retry, Remediation]
~~~

Systems may update permissions transactionally, via workflows, or through eventual consistency. Test cases must specify the event effective time, grant deadline for new permissions, and revocation deadline for old permissions. For sensitive permissions, priority should favor revoking before granting conflicting permissions, aligned with operational policy and business continuity requirements.

| Component | What to Observe | Risks |
|---|---|---|
| HRIS / Source of Truth | Person ID, new role, effective date, version | Missing, delayed, duplicate, or out-of-order events |
| IAM Policy | Role/attribute-based entitlements, exceptions | Stale policy or miscalculation |
| Approval / SoD | Approver, conflicting permissions, expiry | Granting privileges without approval |
| IdP / Directory | Groups, account state, claims | Retaining legacy memberships |
| SCIM / Connector | Update user, PATCH group, provision/deprovision | Partial failure, duplicate retry, bad mapping |
| SSO / Tokens | Issued claims and sessions | Stale claims remain valid |
| Applications | Direct grants, internal roles, API authorization | Residual permissions despite updated IdP |
| Audit / Reconciliation | Event, decision, outcome, actual/expected | Failure to detect or trace discrepancies |

## 4. Mover Test Matrix

| ID | Scenario | Expected Outcome | Priority |
|---|---|---|---|
| M01 | Transfer Sales to Finance | Gains Finance permissions, loses Sales permissions outside exceptions | Very High |
| M02 | Transfer Finance back to Sales | Retains no Finance permissions | Very High |
| M03 | Manager change only, no policy change | Causes no unnecessary permission grants/revocations | Medium |
| M04 | Region change VN to SG under ABAC | Can no longer view VN data if policy forbids | Very High |
| M05 | Promotion to privileged role | Granted only after valid approval | Very High |
| M06 | Demotion / temporary privilege expiry | Privileges revoked on time | Very High |
| M07 | New role creates SoD conflict | Blocked or requires approved exception | Very High |
| M08 | Replayed Mover event | No duplicate groups or workflows | High |
| M09 | Stale event version arrives late | Old permissions not restored | Very High |
| M10 | Mover and Leaver near-concurrent | Leaver takes precedence to block access per policy | Very High |
| M11 | SCIM fails on one application | Reports partial failure, retries, and reads back | High |
| M12 | IdP removed group, API still allows | Residual access detected | Very High |
| M13 | User changes email during Mover | Identity preserved, no duplicate account created | High |
| M14 | Contractor changes owner / contract type | Applies new entitlements and expiration | High |
| M15 | New person assumes service account ownership | Approved handover, no secret scope expansion | High |

Each case requires at least one positive assertion (new permissions work) and one negative assertion (revoked permissions are no longer accessible). Reading group lists alone is insufficient.

## 5. Testing New Grants and Revocation of Old Permissions

For a Mover involving both additions and removals, test both branches independently:

**Granting new permissions**

- Compute accurate new roles or attributes per the current policy version.
- Grant sensitive permissions only once approval and SoD checks complete.
- Propagate changes through the IdP and applications; read back permissions at targets.
- Use a fresh login session or real API calls to prove new functionality works.

**Revoking old permissions**

- Remove invalid roles and groups, including nested groups.
- Remove direct permissions inside applications if previously assigned outside IAM.
- Check permission caches, SSO tokens carrying stale claims, and active sessions against policy deadlines.
- Attempt revoked operations using an old session; requests must be denied within the deadline.
- Reconcile entitlements after connectors complete to detect residual grants.

For example, an employee is removed from the `sales-admin` group at the IdP, yet an application still grants `crm.export.all` through a local role. Testing the data export API must catch this revocation failure. If tests only inspect groups at the IdP, this defect goes unnoticed.

## 6. Testing RBAC, ABAC, Inherited Groups, and SoD

### RBAC

New roles must align with new responsibilities. Test permissions inherited from parent roles, dynamic groups, and nested groups. A group may be removed directly while the user still receives permissions through another group; tests must evaluate **effective grants**, not merely direct memberships.

### ABAC

With ABAC, permissions depend on attributes like `department`, `region`, `contractType`, `deviceTrust`, or `resourceOwner`. Test single-attribute and simultaneous multi-attribute updates. Missing, null, wrong-type, or unsynchronized IdP attributes must be handled under a fail-safe policy, typically deny-by-default. Also test previously issued tokens containing stale claims from before the update.

### Separation of Duties

An employee transferring to Finance might retain `payment.create` from an old role while requesting `payment.approve`. If policy forbids holding both simultaneously, the Mover flow must detect and reject the conflicting grant or require a time-bound exception. Tests must check both policy engine state and application enforcement.

## 7. Testing SSO, SCIM, and Target Applications

**IdP/SSO:** verify groups/roles after changes, new claim mapping, token refresh timing, and session invalidation capability. A JWT access token may continue to be accepted until expiration if the application verifies only its signature; do not assume removing a group immediately invalidates all tokens. Set revocation thresholds according to actual architecture and SLAs.

**SCIM:** test user attribute updates, group memberships, and application states. SCIM may use PATCH/PUT depending on server capabilities. Illustrative example of removing a member from a group via SCIM PATCH:

~~~http
PATCH /scim/v2/Groups/group-sales
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"user-204\"]"
    }
  ]
}
~~~

Illustrative payloads depend on the application's SCIM capabilities; confirm the server supports filters in PATCH paths. After the update, call GET on the group and test permissions at the application. If the server times out after applying the change, retries must be idempotent or include a lookup/reconcile step to prevent erroneous state.

**Local applications:** some applications rely on internal roles without full SCIM synchronization. Test via APIs or admin interfaces and perform real actions; if operational tickets must be used, verify target state rather than relying solely on ticket status.

## 8. Asynchronous Mover, Out-of-Order Events, and Resilience

Events may be delivered twice, arrive out of order, or stall at a connector. A dangerous sequence:

~~~text
t1: MOVER(version=12, SALES -> FINANCE) is processed
t2: LEAVER(version=13) has disabled access
t3: MOVER(version=11) arrives late and tries to re-grant SALES

Expected: LEAVER state still governs; SALES must not be re-granted.
~~~

Verify final state using reliable versions/sequences or by checking authoritative source data at execution time. Never treat queue arrival order as sole proof of business event order.

When a connector fails, the system must show what succeeded, what failed, retry counts, and who owns remediation. If revoking sensitive permissions fails persistently, test alerting and supplemental blocking mechanisms per policy. After replay or remediation, reconcile the entire entitlement set to ensure no excess grants remain.

~~~mermaid
sequenceDiagram
    participant H as HRIS
    participant I as IAM
    participant D as IdP
    participant A as Application
    H->>I: MOVER v12 (Sales -> Finance)
    I->>D: Remove Sales / Add Finance
    D-->>I: Updated
    I->>A: Synchronize changes
    A--xI: Timeout
    I->>A: Read current roles
    A-->>I: Sales still present
    I->>A: Retry removal and add
    A-->>I: Success
    I->>A: Verify effective access
    A-->>I: Finance allowed, Sales denied
~~~

## 9. Mover Test Automation Example

The following Python pseudocode describes an integration test. The clients and `eventually` are test harness abstractions, not built-in APIs:

~~~python
def test_sales_to_finance_revokes_old_access(hris, iam, idp, crm, finance, policy):
    person_id = "person-204"
    before = crm.effective_permissions(person_id)
    assert "crm.customer.read.vn" in before

    event = {
        "eventId": "mover-204-v12",
        "personId": person_id,
        "type": "MOVER",
        "version": 12,
        "department": "FINANCE",
        "effectiveAt": policy.test_effective_at,
        "approved": True,
    }
    hris.publish(event)

    eventually(
        lambda: finance.authorize(person_id, "finance.report.read") == "ALLOW",
        timeout_seconds=policy.mover_grant_sla_seconds,
    )
    eventually(
        lambda: crm.authorize(person_id, "crm.customer.read.vn") == "DENY",
        timeout_seconds=policy.mover_revoke_sla_seconds,
    )
    assert crm.authorize(person_id, "crm.export.all") == "DENY"
    assert iam.audit_contains(event_id=event["eventId"])

    hris.publish(event)  # Idempotency test.
    eventually(
        lambda: idp.count_by_person_id(person_id) == 1,
        timeout_seconds=policy.mover_grant_sla_seconds,
    )
~~~

In real tests, invoke APIs with real user sessions or tokens to verify authorization. If permissions are cached, run an additional test using a session issued before the Mover event; tests creating only new sessions can overlook residual access.

## 10. Testing Service Account Ownership Handover

When a Mover changes the system owner, verify account ownership, secret access, automation management rights, and handover mechanisms. A service account does not necessarily need deletion when an employee switches roles; however, the former owner must lose control if no longer responsible, and the new owner must receive only approved permissions.

For example, an engineer leaves the Platform team: read access to the deployment bot's secrets must be revoked, a new owner assigned, and credentials rotated if required by policy. Retry reading secrets and invoking the deployment API using the old credentials to detect surviving access paths. Ensure automated jobs continue running under the new ownership and permissions.

## 11. Auditing, Reconciliation, and PASS Criteria

For each Mover, retain the following evidence:

1. **Intent:** source event, user, effective time, old/new state, version, and approval.
2. **Policy:** expected pre/post entitlement sets, role/attribute rationale, and approved exceptions.
3. **Execution:** correlation ID, IdP/SCIM logs, failures, retries, and per-target results.
4. **Observed access:** membership readback, application permissions, ALLOW/DENY test results, and existing sessions.
5. **Timeliness:** timestamps for granting new permissions, revoking old permissions, and convergence time against SLA.

~~~text
unexpected = actual_effective_grants - approved_effective_grants
missing    = approved_required_grants - actual_effective_grants

PASS if unexpected = {} and missing = {}
     and all prohibited access attempts return DENY within SLA.
~~~

Take care not to write access tokens, passwords, secrets, or unnecessary personal data into logs. When reconciliation uncovers residual access, file a finding, assign a remediation owner, and perform post-fix readback; never mark a test PASS solely because the provisioning workflow returned success.

## 12. Hands-on Exercise

Simulate employee `person-204` transferring from Sales VN to Finance on 2026-12-10. Before Mover, the user can view VN CRM; after Mover, they can view Finance reports and cannot read VN CRM. Perform the following:

1. Construct pre/post permission sets, covering direct permissions, nested groups, and ABAC attributes.
2. Execute a valid Mover, checking Finance ALLOW and CRM DENY against real APIs.
3. Intentionally retain a local Sales role in CRM and verify reconciliation detects the excess grant.
4. Replay the Mover event, send an older event version after a newer version, and check idempotency.
5. Simulate a Leaver occurring before an outdated Mover is processed; prove the stale event does not reactivate the account.
6. Test an SSO session created prior to the Mover; measure time until old permissions are denied against SLA.

Record results in a table with `caseId, expected, actual, observedAt, evidence, outcome, remediation`. Analyze discrepancies across HRIS source, entitlement engine, IdP, SCIM, or application. Mover testing achieves its goal when **new permissions are sufficient, old permissions are no longer effective, and no privilege accumulation occurs across role changes**.
