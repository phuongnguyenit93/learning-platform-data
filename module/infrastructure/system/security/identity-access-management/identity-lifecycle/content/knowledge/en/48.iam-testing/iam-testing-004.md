# Leaver Testing in IAM Identity Lifecycle

## 1. What is a Leaver and Testing Objectives

**Leaver** is the phase when an identity ends an employment relationship, contract, or service entitlement. In the **Joiner–Mover–Leaver** lifecycle, Leaver is when the system must block access, revoke permissions, and control all residual access paths. Employee offboarding, contractor expiration, or incident-driven termination all require appropriate workflows.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, Leaver testing must span IAM, the HRIS source, Identity Provider (IdP), single sign-on (SSO), SCIM, RBAC/ABAC, SaaS applications, resource permissions, service accounts, and auditing. **Disabling an account at the IdP is a necessary step in many architectures, but insufficient alone to prove the departing user no longer has access.** Unexpired tokens, existing sessions, local accounts, API keys, and direct resource shares can all create alternative access paths.

Testing objectives:

- Process only valid Leaver requests for the right person, at the right time, and at the right urgency level.
- Block new logins and disable permissions that are no longer authorized.
- Revoke sessions and credentials according to each application's technical capabilities, risk policy, and SLA.
- Remove inherited and direct permissions without leaving orphan accounts or residual access.
- Transfer ownership of assets, jobs, and service accounts without causing unplanned disruption.
- Retain complete evidence of actions, per-target outcomes, errors, retries, and final state verification.

## 2. Leaver Categories and Timing Policies

No single revocation sequence fits every scenario. Examples:

| Scenario | Characteristics | Test Questions |
|---|---|---|
| Planned offboarding | End date known in advance | Do permissions remain valid before the end boundary and get revoked on time? |
| Emergency termination | Immediate access blocking per policy | Are new logins and high-priority access paths blocked within strict deadlines? |
| Contract expiration | Has `contractEndAt` | Are permissions prevented from lingering due to sync lag or timezone errors? |
| Temporary suspension | May be restored after review | Does suspension block the intended scope without accidentally deleting data? |
| Contractor project end | May still work on other projects | Are entitlements revoked by project scope per organizational Leaver definition? |
| Rehire after Leaver | Former employee returns with new approval | Are historical out-of-policy permissions prevented from auto-restoring? |

Clearly define `effectiveAt`, `receivedAt`, `processedAt`, `verifiedAt`, and the reference clock. **Request received** does not equal **effective access blocked**. SLAs must not be guessed: they must come from organizational requirements, especially for applications supporting only self-contained tokens or asynchronous synchronization.

## 3. Data Model and Test Oracle

Simulated event example:

~~~yaml
eventId: leaver-302-v21
eventVersion: 21
eventType: LEAVER
personId: test-person-302
employmentStatus: TERMINATED
terminationType: PLANNED
effectiveAt: 2026-12-20T18:00:00+07:00
approvedBy: test-hr-01
sourceSystem: HRIS
~~~

Field names are illustrative only. `personId` must be stable; never infer whom to lock via email or display name. Test forged events, missing verification, stale versions, duplicate `eventId`, wrong time zones, and conflicting state transitions.

The oracle for an effective Leaver can be defined as follows:

~~~text
effectiveAt <= now
identity.status = TERMINATED
newInteractiveSignIn = DENY
approvedInteractiveGrants = {}
allUnapprovedEffectiveGrants = {}
existingSessions comply with revocation policy and SLA
ownedServiceAccounts have valid replacement owner or approved disposition
audit and reconciliation evidence are complete
~~~

These conditions require adjustment for shared identities, retention obligations, data access still permitted under legal processes, and service configurations. Do not delete work data simply because an account is disabled; data retention and access permissions are separate concerns.

## 4. Leaver Flow and Verification Points

~~~mermaid
flowchart TD
    H[HRIS / Authorized Source] --> V[Validate Identity, Version, effectiveAt]
    V --> P[Assess Urgency Level]
    P --> B[Block New Sign-ins at IdP]
    B --> S[Revoke / Limit Sessions and Tokens]
    S --> D[SCIM / Connector Deprovision Applications]
    D --> G[Remove Groups, Roles, Direct Grants, and Credentials]
    G --> O[Handover Service Accounts, Data, and Assets]
    O --> R[Readback State and Test Access]
    R --> Q{Access Paths Remaining?}
    Q -->|No| A[Close Workflow with Audit]
    Q -->|Yes| E[Alert, Remediation, Retry]
~~~

Some steps may run in parallel, or emergency access blocking may precede administrative steps. When designing tests, separate **revocation command dispatched** from **effective access terminated**. Verification must happen at the access control enforcement point, not solely on a user status screen.

| Layer | Test | Expected Outcome |
|---|---|---|
| HRIS / IAM | Valid event, correct ID, version | No wrong-person processing or stale events |
| IdP | New sign-in with old credentials | Denied post-effective time per SLA |
| SSO | Pre-departure session, refresh token | Complies with revocation/expiry policy |
| SCIM | `active` state and groups at application | User disabled and holds no entitlements |
| Local account | Non-SSO login | Blocked if account is in revocation scope |
| API / PAT | Use issued token or API key | Not allowed past deadline |
| SSH / VPN | Remote login, device, certificate | Credentials and sessions handled per policy |
| RBAC / ABAC | Roles, nested groups, attribute caches | No invalid effective access remaining |
| Service account | Owner, secret, automation | Former user's access removed, owner transferred |
| Audit | Correlation ID and per-connector outcomes | Evidence exists and partial failures detected |

## 5. Leaver Test Case Matrix

| ID | Scenario | Expected | Priority |
|---|---|---|---|
| L01 | Standard offboarding on effective date | Login blocked, entitlements removed on time | Very High |
| L02 | Emergency Leaver | Critical permissions blocked within emergency SLA | Very High |
| L03 | Contract expiration | No permissions remaining after end date | Very High |
| L04 | Active SSO session | Session cannot continue access past deadline | Very High |
| L05 | Existing access/refresh tokens | Revoke/expiry per design, no new refresh issued | Very High |
| L06 | Application local account | No independent login path left | Very High |
| L07 | API key, PAT, or SSH key | Credential revoked or rotated per policy | Very High |
| L08 | IdP group removed, local role remains | Residual access detected and remediated | Very High |
| L09 | SCIM timeout after update applied | Idempotent retry, accurate final state | High |
| L10 | Replayed Leaver event | Does not duplicate destructive actions or reopen access | High |
| L11 | Stale Mover/Joiner arrives late | Does not reactivate terminated identity | Very High |
| L12 | Email change or duplicate name | No wrong person locked, no account missed | Very High |
| L13 | Service principal owner departs | Owner, permissions, and secrets handed over per policy | High |
| L14 | Former employee rehired | Only new permissions granted after verification and approval | High |
| L15 | Target connector down | Alert raised, incomplete status, and remediation | Very High |
| L16 | Data requiring post-offboarding retention | Evidence retained and handed over per policy | High |

Every test case needs preconditions, inputs, expected state, deadline, actual state, access test results, and evidence. **Negative assertions** are mandatory: a Leaver event passes only when the user genuinely can no longer execute prohibited actions.

## 6. Testing IdP, SSO, Sessions, and Tokens

This testing group is frequently underestimated. When an account is disabled at the IdP, the user may be unable to initiate new logins yet still hold an application session cookie or an offline-validated JWT access token.

Test separately:

1. **New login:** use previously valid username/password or authentication method; must be denied once deactivation takes effect.
2. **Refresh tokens:** old refresh tokens must not mint new access tokens after revocation per policy.
3. **Existing access tokens:** call APIs with a token issued before the event; observe when endpoints stop accepting it. If a resource server validates only signature and expiry, tokens may survive until expiration; the system must have an appropriate SLA and mechanisms such as short-lived tokens, introspection, revocation lists, or event-driven session invalidation.
4. **SSO and local sessions:** sign in to the application before Leaver, then try loading sensitive pages and performing write operations. Verify global logout if supported by the architecture; the application must block within the deadline.
5. **Devices and remote access:** test VPN, SSH, VDI, cached credentials, and certificates per the governed inventory.
6. **Break-glass or privileged accounts:** do not accidentally assume all admin roles are tied solely to HR accounts; inspect principals, approvals, and separately managed access channels.

Do not assume `HTTP 401` is always the sole outcome: an endpoint may return `403` because the user still authenticates yet no longer holds authorization. What matters is that the action is prevented at the enforcement point and no resource data is leaked.

## 7. Testing SCIM, Groups, and Direct Grants

For SCIM-enabled applications, a common deprovisioning method is setting `active=false` on the User and adjusting memberships. Illustrative example:

~~~http
PATCH /scim/v2/Users/user-302
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "replace", "path": "active", "value": false }
  ]
}
~~~

How an application handles `active=false`, API locks, and sessions depends on the implementation; you must read back state and test effective permissions. Some applications do not automatically strip roles when an account becomes inactive, so reconciliation must distinguish *account state* from *effective access*.

Also test:

- SCIM server returns `429`, `500`, disconnects, or times out after applying the change: retry with backoff, lookup, do not recreate the account or falsely log success.
- Wrong `externalId` mapping or changed email: must not act on the wrong person.
- IdP removes groups while application keeps direct grants: inspect internal roles, document shares, and project memberships.
- Multiple applications synchronizing concurrently: failure in one must surface a partial failure state.
- Connector lacks deactivate support: alternative API/ticket flow exists with readback evidence; closing a ticket alone does not constitute PASS.

## 8. Credentials and Non-IdP Access Paths

Leaver must also test standalone credentials:

| Type | Risk | Test |
|---|---|---|
| Personal access token | Token accesses Git or SaaS post-departure | Call API with old PAT post-revocation |
| API key | Key persists outside SSO | Make request with old key |
| SSH key | Server/repository access | Connect and authenticate with old key |
| Client certificate | Device or VPN still authenticates | Attempt connection with old certificate |
| Local password | Application bypasses IdP | Sign in directly post-disable |
| Shared credential | Secret previously known by departing user | Verify rotation and secret read access |
| Long-lived session | Session outlives IAM state | Attempt read/write actions with old cookie |

Secret rotation may require safe rollout to avoid service disruption. Testing proves old credentials are no longer accepted after rolling out new keys while legitimate consumers continue operating.

## 9. Asynchronous Handling, Idempotency, and Stale Events

In event-driven systems, Leaver must remain safe under late delivery, duplicates, and partial processing. A dangerous scenario:

~~~text
t1: LEAVER(person-302, version=21) is executed.
t2: IdP and SaaS access is locked.
t3: MOVER(person-302, version=20) arrives late.

Expected: MOVER v20 must not restore permissions.
~~~

Use reliable versions/sequences or verify against the authoritative state source before granting permissions. Never infer business order from message delivery order. When replaying the same Leaver, the final state must be idempotent; removing permissions repeatedly must not cause critical business errors or spawn new accounts.

~~~mermaid
sequenceDiagram
    participant H as HRIS
    participant I as IAM
    participant D as IdP
    participant A as Application
    H->>I: LEAVER v21
    I->>D: Disable account
    D-->>I: Success
    I->>A: SCIM deactivate
    A--xI: Timeout
    I->>A: Lookup current state
    A-->>I: active=false, role remains
    I->>A: Remove residual grants
    A-->>I: Success
    I->>A: Test access and readback
    A-->>I: DENY
~~~

Test dead-letter queues, bounded retries, SLA alerts, and periodic reconciliation. If an application cannot be processed yet, the workflow must report an incomplete state and route for remediation; avoid declaring total success.

## 10. Testing Service Accounts and Handover

A departing employee may own service accounts, CI/CD bots, API integrations, repositories, operational groups, or scheduled jobs. These objects may need to keep running after Leaver. Tests must prove personal access is revoked, ownership is transferred to a valid person/group, credential rotation is evaluated, and the former user retains no secret management access.

For example, `person-302` owns a deployment bot: after Leaver, the Platform team becomes the valid owner, the former employee can no longer view secrets or trigger deployments, and the bot keeps deploying normally under its dedicated machine permissions. Never automatically delete a service account merely because its owner leaves without evaluating dependencies and a handover plan.

Also check ownerless accounts: reconciliation must detect them and create prioritized findings. For long-lived privileged permissions, require verified approvals and appropriate expiration dates.

## 11. Integration Test Pseudocode Example

The following pseudocode illustrates publishing an event and verifying effective permissions. The clients, policy, and `eventually` function are test harness abstractions, not built-in standard APIs:

~~~python
def test_leaver_revokes_effective_access(hris, idp, crm, iam, policy):
    user_id = "test-person-302"
    old_session = crm.create_test_session(user_id)
    old_token = crm.issue_test_access_token(user_id)
    event = {
        "eventId": "leaver-302-v21",
        "personId": user_id,
        "type": "LEAVER",
        "version": 21,
        "effectiveAt": policy.test_effective_at,
    }
    hris.publish(event)

    eventually(
        lambda: idp.is_disabled(user_id),
        timeout_seconds=policy.disable_sla_seconds,
    )
    eventually(
        lambda: crm.effective_permissions(user_id) == set(),
        timeout_seconds=policy.deprovision_sla_seconds,
    )
    assert idp.try_new_sign_in(user_id).denied
    eventually(
        lambda: crm.request_with_session(old_session, "sensitive-report").denied,
        timeout_seconds=policy.session_revoke_sla_seconds,
    )
    eventually(
        lambda: crm.request_with_token(old_token, "sensitive-report").denied,
        timeout_seconds=policy.token_revoke_sla_seconds,
    )
    assert iam.audit_contains(event_id=event["eventId"])

    hris.publish(event)  # Replay the same event.
    assert idp.count_by_person_id(user_id) == 1
~~~

The test harness must account for `effectiveAt` before evaluating SLAs, verify sessions/tokens against real APIs, and avoid logging secret/token values. For applications not supporting immediate access token revocation, `token_revoke_sla_seconds` must reflect approved real-world limits while applying appropriate risk mitigations.

## 12. Auditing, Reconciliation, and PASS Conditions

A Leaver test record must link:

1. **Intent:** request source, person ID, termination basis, effective time, approval.
2. **Execution:** correlation ID, each disable/revoke command, response, failure, retry, actor.
3. **Observed access:** account state, groups, direct grants, sessions/tokens, API checks at each application.
4. **Timeliness:** timestamps for blocking new logins, entitlement convergence, and session termination against SLA.
5. **Handover:** account/service ownership, retained data, credential changes, and operational evidence.

Periodic reconciliation can be expressed as:

~~~text
expectedActiveIdentities = sourceOfTruth.activeIdentities()
observedIdentities       = enumerateIdentities(allApplications)
orphanAccounts = observedIdentities - expectedActiveIdentities
residualGrants = actualEffectiveGrants - approvedEffectiveGrants
~~~

Not every `orphanAccount` can be deleted immediately because data must be retained per regulations; tests must distinguish accounts retaining active access, locked accounts preserving data, and accounts needing investigation. A Leaver achieves PASS when **the right subject is revoked on time, no prohibited access paths remain, all exceptions and failures are handled, data is properly handed over, and audit and readback are complete**.

## 13. Hands-on Exercise

Simulate employee `test-person-302` leaving at 18:00 on 2026-12-20, previously holding SSO, CRM, VPN, Git PAT, and read access to a deployment bot's secrets. Execute:

1. Create a CRM session and a token prior to the Leaver event; record their lifetimes.
2. Dispatch a valid Leaver and verify no new SSO logins succeed post-effective time.
3. Retry using the session, token, PAT, and VPN, measuring time until access is denied.
4. Simulate a SCIM timeout after the application disables the account; verify retries create no duplicate records and permission readback is empty.
5. Send an older-version Mover after Leaver; verify the account is not reactivated.
6. Hand over deployment bot ownership, rotate secrets if required, and test the former user's permissions alongside bot operation.
7. Generate a reconciliation report with `caseId, expected, actual, observedAt, deadline, evidence, outcome, remediation`.

Whenever an application still accepts an old session or standalone credential, record an effective revocation failure even if the IdP reports `disabled`. This is a vital criterion for reducing **residual access** and securely concluding the identity lifecycle.
