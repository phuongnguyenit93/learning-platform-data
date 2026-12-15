# Deprovisioning Testing in IAM

## 1. What is Deprovisioning?

**Deprovisioning** is the process of revoking accounts, permissions, access sessions, and credentials when they are no longer authorized for use. In **Joiner–Mover–Leaver (JML)** identity lifecycle management, deprovisioning appears most prominently when a user departs (**Leaver**), yet it must also execute when a user changes departments or is demoted (**Mover**), a contractor's agreement expires, temporary privileges expire, or an application is no longer permitted.

For IAM systems integrating **HRIS, IdP, SSO, SCIM, and RBAC/ABAC**, deprovisioning testing must evaluate everything from the source event through **effective access at the application**. A successful group-removal command, `active=false` status, or a locked IdP account are merely intermediate evidence: an active session, old token, local application account, or API key can still create residual access.

Test objectives:

- Revoke the right identities and entitlements once grant conditions cease to apply.
- Block both **new sign-ins** and **existing access paths** according to specific policies and SLAs.
- Avoid mistakenly revoking permissions or deleting data belonging to someone else due to mis-mapped IDs.
- Handle partial failures, duplicate requests, late-arriving events, and unavailable target systems.
- Preserve data, ownership, and evidence needed for handover and auditing.
- Detect and remediate residual access via reconciliation.

## 2. Revocation Scope: Accounts, Entitlements, and Credentials

Distinguish three actions:

| Action | Meaning | How to Verify |
|---|---|---|
| **Disable/suspend** | Prevent the account from authenticating or being used per policy, potentially reversible | Attempt sign-in, inspect status and access enforcement |
| **Revoke entitlements** | Remove groups, roles, direct grants, attribute-based permissions | Compare expected vs. effective permissions, test APIs |
| **Delete/archive** | Delete or archive objects per data policy | Verify retention, related assets, and audit trails |

Do not equate deleting an account with revoking permissions. Many organizations keep accounts in a disabled state to preserve emails, assets, transaction histories, and evidence. Data deletion should occur only when consistent with retention policies.

Access paths to enumerate for every identity:

1. IdP/Directory, SSO, and MFA.
2. SaaS accounts via SCIM or custom connectors.
3. Direct groups, nested groups, RBAC roles, ABAC conditions.
4. Local roles, document sharing ACLs, project permissions, and standalone app permissions.
5. Session cookies, access tokens, refresh tokens, personal access tokens (PATs).
6. API keys, SSH keys, certificates, VPN, VDI, and local accounts.
7. Secret management permissions, service accounts, servers, repositories, CI/CD, and bots.

Not every path supports instant revocation. Tests must clearly reflect **technical limitations and approved deadlines**, avoiding claiming immediate revocation merely because a command was dispatched successfully.

## 3. Event Sources and Effective Timestamps

A test event might use this structure:

~~~yaml
eventId: offboard-person-505-v19
eventVersion: 19
eventType: LEAVER
personId: test-person-505
source: HRIS
employmentStatus: TERMINATED
effectiveAt: 2026-12-18T18:00:00+07:00
terminationMode: PLANNED
approvedBy: test-hr-approver
~~~

This is synthetic data, not a mandatory schema. For permission reductions during a Mover, an event might request revoking only a subset of entitlements while keeping the account active. Thus tests must know the **revocation scope**.

Important clocks:

- `effectiveAt`: when permissions cease to be allowed.
- `receivedAt`: when IAM receives the event.
- `executionAt`: when the revocation command is dispatched.
- `observedAt`: when access is actually blocked.
- `deadlineAt`: the required milestone per SLA for that permission type and risk level.

For emergency Leavers, policy may require blocking access immediately upon valid confirmation, prior to completing handover. For planned offboarding, locking prematurely before the effective date can also be a defect if it disrupts legitimate work.

## 4. Deprovisioning Flow and Checkpoints

~~~mermaid
flowchart TD
    A[HRIS or Authorized Request] --> B[Validate Subject ID, Event Version, effectiveAt]
    B --> C[Classify Leaver, Mover, Expiry, Emergency]
    C --> D[Block Sign-in / Conditional Access]
    D --> E[Revoke Sessions and Credentials per Policy]
    E --> F[Remove Roles, Groups, ACLs, Direct Grants]
    F --> G[SCIM / Connectors to Each Application]
    G --> H[Readback Account and Effective Access]
    H --> I{All Targets Meet SLA?}
    I -->|Yes| J[Audit, Handover, Complete]
    I -->|No| K[Alert, Retry, Reconciliation]
    K --> H
~~~

Some steps may run in parallel; for example, applications may need to revoke sessions immediately while SCIM deactivation is still running. Testing must define completion criteria **per target**, never equating an `HTTP 204` at the IdP with system-wide completion.

| Layer | Expected Data | Evidence |
|---|---|---|
| HRIS/IAM | Grounded event, right person and version | Event log and correlation ID |
| IdP | Disallows login when conditions fail | Attempt SSO/IdP sign-in |
| Directory | Ineligible memberships removed | Query groups and inherited permissions |
| SCIM | Inactive user or matching contract status | GET User, Groups, check permissions |
| Internal SaaS | No direct grants or internal roles left | API access test and admin readback |
| Sessions/tokens | Revoked/expired within deadline | Replay old session/token against resources |
| Credentials | Old keys/secrets rejected post-processing | Test request or verify rotation |
| Audit | Per-step details and discrepancies recorded | Audit trail, reconciliation report |

## 5. Deprovisioning Test Case Matrix

| ID | Case | Expected Outcome | Priority |
|---|---|---|---|
| D01 | Scheduled Leaver on exact date | Revoked on time, neither early nor overdue | Very High |
| D02 | Emergency Leaver | High-priority access blocked within emergency deadline | Very High |
| D03 | Mover permission reduction | Only old permissions removed, valid new ones kept | Very High |
| D04 | Temporary privileges expire | Privileged roles automatically expire | Very High |
| D05 | IdP blocked but SaaS session alive | Residual access detected | Very High |
| D06 | Old refresh and access tokens | Cannot continue access beyond SLA | Very High |
| D07 | Local account and PAT | No non-SSO access paths remaining | Very High |
| D08 | Nested group or direct ACL | No prohibited effective grants remaining | Very High |
| D09 | SCIM timeout post-deactivation | Idempotent retry and accurate readback | High |
| D10 | Single target unavailable | Partial failure reported, alert, and remediation | High |
| D11 | Duplicate event delivery | Does not recreate permissions or corrupt data | High |
| D12 | Stale Joiner/Mover arrives post-Leaver | Account not reactivated | Very High |
| D13 | Email changed or duplicate name | No wrong person revoked | Very High |
| D14 | Service account whose owner departs | Owner transferred and former user's access removed | High |
| D15 | Rehire after termination | Only re-grants permissions per current approval | High |
| D16 | Reconciliation finds orphan account | Finding, owner, due date, and readback exist | High |

Each case must capture `caseId`, precondition, event ID, expected grants, expected denies, target list, policy/SLA, actual grants, API results, observation timestamp, and evidence. Negative tests are especially critical: after revocation, **prohibited actions must genuinely be denied**.

## 6. Testing Deactivation via SCIM

SCIM 2.0 typically uses the `active` attribute to represent account state. Illustrative PATCH operation example:

~~~http
PATCH /scim/v2/Users/user-505
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "replace", "path": "active", "value": false }
  ]
}
~~~

Not every application implements deactivation identically: some lock login while keeping roles; others update only a provisioning record without clearing sessions. Therefore, **SCIM readback cannot replace application authorization tests**.

Required test checks:

- Successful PATCH followed by GET verifying `active=false`.
- Deactivating an already inactive user: idempotent, without spawning permissions.
- `404 Not Found`: check `externalId` mapping and existing permissions; mark complete only after verifying actual state.
- `429 Too Many Requests` and `5xx`: retry with backoff and bounded retry budget.
- Timeout when the server already succeeded: look up before retrying, never recreate the account.
- Wrong `externalId` or colliding email: must block acting on the wrong person.
- Remaining group memberships: application either no longer grants effective permissions or strips groups per policy.
- Connector lacks SCIM support: test alternative API/ticket operation and read back target state.

Completely deleting a User via DELETE is not always the appropriate default behavior; retention policies and data dependencies must dictate the final action.

## 7. Sessions, Tokens, and Effective Access

When the IdP disables an account, new SSO logins are typically blocked, yet existing application sessions may continue to be accepted. A self-contained JWT access token may remain valid until expiry if the resource server verifies only signature, expiration, and audience.

Design dedicated tests:

1. Open a session and issue access/refresh tokens **before** deprovisioning.
2. Trigger the event and record the effective time.
3. Attempt a new login from IdP/SSO; must be denied per SLA.
4. Use the old refresh token to request a new token; verify the revocation mechanism.
5. Call sensitive APIs with the old access token, old session cookie, and new tokens if any.
6. Poll until the deadline, recording `lastAllowedAt` and `firstDeniedAt`.
7. Attempt both write and read operations on resources, not just loading cached static pages.

If the application supports revocation lists, token introspection, back-channel logout, or reduced TTLs, tests must verify that behavior. If instant revocation is unsupported, document the maximum acceptable window under approved architecture and policy. Avoid treating one specific status code (`401` or `403`) as the sole criterion; the core requirement is that the request fails and no resource leaks.

## 8. Testing RBAC, ABAC, and Indirect Grant Paths

A permission may stem from multiple sources simultaneously. For instance, a user is removed from `finance-admin` at the IdP yet still belongs to nested group `regional-operators` or holds internal role `report-exporter` in SaaS. Effective access may then persist.

~~~text
expectedGrants = policy.evaluate(subject, stateAfterChange)
actualGrants = discoverEffectiveGrants(idp, apps, nestedGroups, directACLs)

unexpected = actualGrants - expectedGrants
missing = expectedGrants - actualGrants
~~~

For Leavers, `expectedGrants` is normally empty for interactive access; for Movers, only invalid permissions must disappear. Test ABAC conditions across `employmentStatus`, `department`, `region`, `contractEndAt`, and cached claims. When the source changes while tokens/PEPs still use stale attributes, evaluate against the deadline and flag discrepancies if residual access remains.

Inspect direct grants, nested groups, file sharing ACLs, delegated access, repository/resource owner rights, and permissions via shared accounts. Do not rely solely on IdP memberships.

## 9. Idempotency, Late Events, and Partial Failures

A typical event sequence:

~~~text
v18 MOVER: FINANCE -> SALES
v19 LEAVER: TERMINATED

Processing order: v19 first, v18 arrives later.
Expected: account remains TERMINATED; v18 must not re-grant SALES.
~~~

Use reliable event versions/sequences and reconcile against the authoritative state source. Test replaying Leaver multiple times, consumer restarts mid-revocation, queue congestion, and target transactions succeeding while responses are lost. **Idempotency** must apply to final state and side effects, not merely request counts.

~~~mermaid
sequenceDiagram
    participant H as HRIS
    participant I as IAM
    participant D as IdP
    participant A as SaaS
    H->>I: LEAVER v19
    I->>D: Disable identity
    D-->>I: Success
    I->>A: Deactivate and revoke grants
    A--xI: Timeout
    I->>A: Read current state
    A-->>I: Inactive, role still assigned
    I->>A: Remove residual role
    A-->>I: Success
    I->>A: Test effective access
    A-->>I: DENY
~~~

If one application fails while another succeeds, the system must report **PARTIAL_FAILURE/PENDING** or an equivalent state. Verify SLA alerts, bounded retries, dead-letter queues, safe replayability, and owner-assigned remediation. Never consider a workflow complete until final failures are reconciled.

## 10. Testing Standalone Credentials and Service Accounts

Revoking a human account may leave behind individually issued credentials. Enumerate Git PATs, SaaS API keys, server SSH keys, VPN certificates, local credentials, shared passwords, CI/CD secrets, and integration tokens. Create appropriate test data and verify old credentials can no longer perform prohibited actions after the deadline.

**Service accounts** typically need to keep operating when an owner departs. Tests must verify valid owner reassignment, removal of the former user's management rights, secret rotation if required by policy, and continued healthy operation of bots/jobs. Never automatically delete a bot just because its owner is a Leaver; doing so can break services.

A subtle edge case is a shared secret previously known to the departing user. Revoking vault read access does not render an already-known secret useless; test rotation and confirm consuming systems have migrated to the new credential.

## 11. End-to-End Automated Test Example

This is Python pseudocode; `eventually`, clients, and policy are supplied by the test harness. Tests must run against synthetic identities and safe environments:

~~~python
def test_deprovisioning_blocks_access(hris, iam, idp, crm, policy):
    person_id = "test-person-505"
    old_session = crm.open_test_session(person_id)
    old_token = crm.issue_test_access_token(person_id)
    event = {
        "eventId": "offboard-person-505-v19",
        "personId": person_id,
        "type": "LEAVER",
        "version": 19,
        "effectiveAt": policy.test_effective_at,
    }

    hris.publish(event)
    eventually(
        lambda: idp.is_disabled(person_id),
        timeout_seconds=policy.disable_sla_seconds,
    )
    eventually(
        lambda: crm.effective_permissions(person_id) == set(),
        timeout_seconds=policy.revoke_sla_seconds,
    )
    assert idp.try_new_sign_in(person_id).denied
    eventually(
        lambda: crm.request_with_session(old_session, "sensitive-report").denied,
        timeout_seconds=policy.session_sla_seconds,
    )
    eventually(
        lambda: crm.request_with_token(old_token, "sensitive-report").denied,
        timeout_seconds=policy.token_sla_seconds,
    )
    assert iam.audit_contains(event_id=event["eventId"])

    hris.publish(event)  # Replay.
    assert idp.count_by_person_id(person_id) == 1
~~~

This illustrates assertion structure, not standalone runnable code. In real systems, tests must ensure the event has reached its effective time; if using a simulated clock, synchronize clocks across components. `request_with_session` and `request_with_token` must call real enforcement points rather than mocks returning fake DENY outcomes.

## 12. Auditing, Reconciliation, and Completion Criteria

Evidence for each request should include:

- **Intent:** event source, person ID, effective time, revocation scope, and approvals.
- **Execution:** correlation ID, each connector, disable/revoke actions, response codes, retries, and errors.
- **Observed state:** account, direct/nested grants, SSO state, sessions, tokens, and API results.
- **Timeliness:** elapsed time from `effectiveAt` until each target loses access, compared against SLA.
- **Handover:** account/service ownership, assets, documentation, secret rotation, and proper retention.

Target entitlement reconciliation must distinguish **inactive accounts retaining data for archival** from **active accounts lacking an owner**. Do not automatically delete work data upon discovering an orphan account. Every discrepancy needs a finding, priority, remediation owner, deadline, and post-remediation readback. Audit logs must avoid containing passwords, private keys, or access tokens.

A deprovisioning test is **PASS** when the right subject is revoked across the right scope at the right time, no prohibited access survives past the SLA, state across applications is consistent, partial failures are handled, and audit evidence exists. A standalone successful `disable` event is insufficient for PASS.

## 13. Hands-on Exercise

Simulate employee `test-person-505` whose contract ends at 18:00 on 2026-12-18. This person holds SSO, CRM via SCIM, Git access via PAT, VPN, and read access to a deployment bot's secrets.

1. Capture a CRM session and token before Leaver and verify they work.
2. Dispatch a valid event, verifying new sign-ins are blocked and `active=false` at the application.
3. Retry using the session/token/PAT/VPN; measure time until requests are denied.
4. Inject a timeout after SCIM applies the update, then check retries and readbacks.
5. Keep a direct CRM role to prove reconciliation detects residual access.
6. Replay the Leaver event and send an older-version Mover; confirm no permissions are resurrected.
7. Hand over bot ownership, rotate secrets if required, and verify the former user's access is gone.
8. Compile a report with `caseId, eventId, expected, actual, observedAt, deadlineAt, evidence, outcome, remediation`.

In deprovisioning, the most critical outcome is that **effective access is actually blocked and verifiable evidence is retained**. This is how residual access is controlled throughout the identity lifecycle.
