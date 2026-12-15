# Authenticator Revocation

## 1. What Does Authenticator Revocation Mean?

**Authenticator revocation** is ending the ability to use a registered authenticator or credential to authenticate within a managed scope. The object may still physically exist, yet the system no longer accepts the corresponding authentication relationship.

For example, someone loses a security key. The key can still generate valid signatures using its internal private key, yet the service must reject the revoked credential. **Valid cryptographic evidence does not mean the credential is still permitted for use.**

In NIST SP 800-63B-4, invalidation is described as removing the binding between an authenticator and a subscriber account. Circumstances such as compromise, user request, or loss of eligibility are reasons this lifecycle action is required. [NIST SP 800-63B-4, Invalidation](https://pages.nist.gov/800-63-4/sp800-63b.html#invalidation).

In practical IAM design, the word "revoke" can apply to many objects: authenticators, certificates, sessions, tokens, or permissions. This article focuses on authenticators while pointing out related objects that must be handled separately to avoid leaving open access paths.

## 2. Distinguishing Actions Commonly Lumped Together as "Revoke"

| Action | Primary Object | What Is Not Automatically Guaranteed |
|---|---|---|
| Revoke an authenticator | Authenticator/credential binding to account | All already-created sessions end |
| Revoke a certificate | Certificate status in PKI trust mechanism | All verifiers have received the updated status |
| Revoke a refresh token | Credential for requesting new tokens | All issued access tokens immediately become invalid |
| Terminate a session | Session state in the corresponding system | Authenticator can no longer log in again |
| Revoke membership or role | Principal permissions within resource scope | User cannot log into other scopes |
| Lock an account | Ability to use the account per policy | Credentials in external systems are deleted |
| Delete app on device | Local installation or local data | Copies of credentials or registrations on the server are gone |

For example, deleting an OTP app on a phone does not prove the verifier stopped accepting the old seed. If the seed was ever copied, another copy can still generate codes until that relationship is invalidated at the authentication point.

Conversely, disabling a credential on the server does not necessarily wipe data on a lost device. The immediate objective is stopping that credential from continuing to be accepted; wiping data or handling the device is a separate task.

### Expiration Differs from Revocation

Expiration occurs according to a scheduled lifetime. Revocation is a decision to stop acceptance prior to or independently of that lifetime.

An unexpired certificate may already be revoked. An authenticator without an expiration date still requires revocation capability. Therefore, never use expiration checks in place of current status.

## 3. Determining the Exact Scope: One Credential or the Whole Account?

An account may have multiple authentication methods:

```text
Account U-204
    + Credential C-11: carried security key
    + Credential C-12: registered passkey
    + Credential C-13: OTP app
    + Backup method per policy
    + Multiple issued sessions and grants
```

If a user only loses key C-11, the system can revoke C-11 individually, keeping the remaining methods if there is no evidence of broader compromise. If the account was taken over and the attacker added a new credential, revoking only the lost key may be insufficient.

Handling scope must follow the event:

| Event | Scope to Review |
|---|---|
| Loss of a clearly identified key | That key's credential and related activity |
| Exposed OTP seed | Registrations using that seed and at-risk sessions |
| Exposed client certificate private key | Certificate, registration, principal, and related connections |
| Account compromise | All credentials, sessions, grants, recovery changes, and permissions |
| Employee offboarding | Organizational account, authenticators, memberships, and linked systems |
| Planned device replacement | Old credential to stop accepting, new credential safely bound |

Do not widen the scope arbitrarily, yet do not narrow it merely because the authenticator management UI only has a single "Remove" button.

### One Device Does Not Always Equal One Credential

A hardware key can hold credentials for many services; revoking at service A does not automatically revoke at B. One device can also hold multiple credentials belonging to the same or different accounts.

With synced credentials, multiple devices can use the same credential per platform mechanics. When the server revokes that credential's registration, the goal is rejecting all assertions from that registration, not just one phone with a display name in the UI.

If devices hold distinct credentials, revoke every registration in incident scope. To "revoke a device," the system must model the device-to-credential link; user-chosen labels are insufficient as solid evidence.

## 4. When Is Revocation or Suspension Needed?

Common reasons include:

- User reports loss, theft, or loss of control over the authenticator.
- Substantial evidence or suspicion of key, seed, or credential exposure.
- Credential was bound to the wrong account or added without authorization.
- Account is no longer eligible for use under organizational lifecycle.
- Authenticator was replaced or retired.
- Policy no longer accepts the authenticator type or its protection properties.

A system may support **suspension**—temporarily pausing acceptance while verifying. Suspension and revocation need distinct semantics; do not merely rename the same state in the UI.

Example application-defined model:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Credential bound successfully
    ACTIVE --> SUSPENDED: Suspended per policy
    SUSPENDED --> ACTIVE: Authorized reactivation
    ACTIVE --> REVOKED: Revocation decision
    SUSPENDED --> REVOKED: Confirmed revocation
    ACTIVE --> EXPIRED: Lifetime expired if applicable
```

This is an illustrative state machine, not a mandatory set of states for every standard or product.

In this design, `REVOKED` is a terminal state for the old registration. If access needs to be restored, create a new registration relationship through an authorized workflow. Do not "undo revoke" on a credential confirmed compromised just to make support workflows faster.

If suspension permits restoration, appropriate conditions, authorized actors, and evidence are required. The suspended credential itself should not be the sole evidence to reactivate itself.

## 5. Who May Request Revocation?

A revocation operation can cause loss of access for a legitimate user. Therefore, revocation endpoints must be protected as security-state-changing operations, not unauthenticated utilities.

Actors that policy may authorize:

| Actor | Example Granted Permission |
|---|---|
| User | Revoke their own authenticator after appropriate authentication |
| Support staff | Handle loss reports within authorized workflows |
| IAM administrator | Revoke credentials of subjects within managed scope |
| Incident response team | Emergency disablement under approved conditions |
| Lifecycle system | Revoke upon offboarding or loss of eligibility |

Do not check only that the actor is logged in. Verify whether the actor has permission to affect the **exact account, credential, tenant, and environment**.

### Do Not Force Users to Prove Identity with What They Lost

If a user reports key C-11 lost, the workflow cannot always require using C-11 to confirm. Another valid authenticator or a designed recovery workflow can be used.

Verification level must balance the risk of erroneous lockout against the risk of continuing to accept a compromised credential. There is no single fixed rule like "every revocation must use current MFA" for every scenario.

In emergencies, policy may allow blocking immediately first and verifying further afterward. That must be pre-designed, scoped, audited, and given a follow-up path rather than improvised by a support agent.

### The Last Authenticator Needs Special Handling

Removing the last authenticator can leave the account with no login path. The UI must explain the consequence and valid recovery paths.

However, never keep a compromised authenticator active merely because it is the last method. The design can lock access and route to secure recovery, depending on the event and policy.

Never automatically drop MFA requirements or enable a weaker method just so the user can log back in right after revocation.

## 6. Data for Managing Registrations and Revocation Requests

A minimal model might include:

```yaml
authenticatorRegistration:
  id: authn-reg-011
  principalId: user-204
  tenantScope: organization-alpha
  type: public-key-authenticator
  credentialReference: cred-internal-011
  state: REVOKED
  stateVersion: 18
  boundAt: "2026-11-01T08:00:00Z"
  revokedAt: "2026-11-20T03:10:00Z"
  revocationReason: REPORTED_LOST
  revocationRequestId: revoke-803
  revokedBy: user-204
```

This is simulated data for explanation. `credentialReference` is not a private key, seed, or raw token. Different credential types may need additional namespaces or scopes, such as relying party or issuer.

A distributed request also needs per-target tracking:

```text
revoke-803
    + credential store: version 18 applied
    + authentication node A: version 18 received
    + authentication node B: awaiting confirmation
    + session service: requested scope completed
    + token service: out of scope or separate status
```

"Out of scope" differs from "unknown." If the token service is excluded from a request, document the reason based on contract rather than skipping it due to missing integration.

### Retaining Audit Trails Without Keeping Unnecessary Secrets

The system may remove the registration from active credentials or keep a disabled record for auditing. Storage must meet data policies and prevent accidental reactivation.

There is no need to retain active OTP seeds or private keys merely to prove revocation occurred. Retaining metadata, request IDs, timestamps, and handling evidence suffices.

## 7. Revocation Workflow from Request to Enforcement Confirmation

A workflow can be organized into these steps:

1. Receive request and identify actor, account, registration, and reason.
2. Verify authority and determine affected scope.
3. Record revocation decision in the authoritative state source.
4. Block new authentication decisions from continuing to use that registration.
5. Propagate changes to caches, nodes, or related services.
6. Handle sessions, tokens, and grants per decided scope.
7. Notify via appropriate channels and retain audit trails.
8. Verify enforcement at mandatory enforcement points.
9. Close the request only when completion criteria are met.

Distinguish **request received**, **central state changed**, and **targets enforced**. A successful HTTP response does not automatically mean all three.

Example internal response contract:

```json
{
  "requestId": "revoke-803",
  "registrationId": "authn-reg-011",
  "authoritativeState": "REVOKED",
  "stateVersion": 18,
  "enforcementStatus": "PROPAGATING"
}
```

This is not a protocol standard schema. It illustrates not claiming system-wide completion while targets remain un-updated.

### Repeated Requests Must Have Clear Behavior

Clients or background jobs may retry due to lost responses. Revoking the same registration multiple times must not produce inconsistent states or accidentally reactivate the credential.

Use request IDs and idempotent handling. Returned results should let callers tell that the request already exists, its current state, and what remains pending.

A retry must not wipe the original `revokedAt` or overwrite the initial actor in a way that corrupts the audit trail. If additional scope is requested, record it as a linked decision rather than silently rewriting history.

## 8. Enforcement by Authenticator Type

| Type | Primary Revocation Point | Additional Checks Needed |
|---|---|---|
| Public-key credential | Stop accepting corresponding registration or public key | Credential caches, in-flight assertions, other credentials on same device |
| Seed-based OTP | Stop using old registration/seed for verification | Seed copies, currently accepted code windows |
| Password | Replace or disable verifier per event | Sessions, recovery, other credentials; password reset policy |
| Client certificate | Internal registration and certificate status mechanism per model | CRL/OCSP if applicable, caches, open connections, and TLS sessions |
| Push authenticator | Disable device binding or corresponding key | Pending push requests and related registration tokens |
| Recovery codes | Disable code or code set per policy | Issued but unused codes, replay possibilities |

Not every type shares the same revocation endpoint or mechanism. An application managing multiple methods needs suitable adapters or execution contracts while keeping orchestration and auditing consistent.

### Public-Key Credentials and WebAuthn

A relying party can stop accepting a credential on the server. Merely dropping the credential from a client-side hint list is insufficient; assertions using a revoked credential must still be rejected by the server.

WebAuthn distinguishes server-side credential deregistration from user deletion on the authenticator. Those scenarios are described separately under decommissioning. [W3C WebAuthn, Decommissioning](https://www.w3.org/TR/webauthn-3/#sctn-decommissioning).

A properly signed assertion from a revoked registration must not create a new session. The server must check current status rather than relying solely on a previously loaded public key.

### Certificates and Open Connections

Certificate revocation must reach verifiers per the deployed mechanism. Never assume every TLS endpoint checks revocation status with identical freshness.

Established connections can also persist after state changes. If protection requirements demand rapid blocking, combine application-layer principal checks, connection handling, cache controls, and TLS session policies.

### Seeds and Copied Data

Deleting a seed on one device does not delete copies someone else already has. The effective control point at the verifier is stopping acceptance of the old registration and running a valid re-binding workflow if needed.

Similarly, revoking a biometric registration or biometrically activated credential does not "alter the user's body." If biometric data was exposed, that remains a separate data-protection issue.

## 9. Avoiding Race Conditions Between Authentication and Revocation

Suppose an authentication node reads a registration at 10:00:00 and begins signature verification. At 10:00:01, the registration is revoked. At 10:00:02, the node finishes verification and creates a session based solely on the stale read.

The signature may be completely valid, yet the session-creation decision used stale state.

A design must define the effective decision point. With a shared transactional data store, re-check state and version right at session creation, coordinating with revocation via locking or appropriate conditional updates.

Illustrative pseudocode:

```java
Registration candidate = registrations.find(registrationId);
if (candidate == null) {
    return deny("UNKNOWN_REGISTRATION");
}

ValidatedProof proof = protocolVerifier.verify(
        response, expectedTransaction, candidate);

return transactions.run(tx -> {
    Account account = tx.lockAccount(candidate.principalId());
    Registration current = tx.lockRegistration(candidate.id());

    if (!account.isActive()
            || !current.isActive()
            || current.version() != candidate.version()) {
        return deny("AUTHENTICATOR_STATE_CHANGED");
    }

    return tx.createSession(
            account.id(),
            current.id(),
            current.version(),
            proof.authenticationContext());
});
```

This is pseudocode, not a complete Java library. It assumes revocation follows the same transaction rules and locking order, and that session creation falls within the consistency boundary described. Full protocol checks remain executed by the verifier.

If the session was created before the revocation effective point, it becomes an existing session and must be handled under session policy. If the session-creation decision happens after that point within the same consistency model, the revoked credential must be rejected.

If the session store and credential store reside in separate systems, simply wrapping a function named `transaction` does not create a global transaction. You need version contracts, events, re-checks, or a centralized decision point.

### Old Challenges Must Not Revive a Credential

A challenge issued while the credential was active can be answered after revocation. The verifier must not reason "the issued challenge was valid, so the credential is still permitted."

Pending push requests or incomplete step-up transactions must also be handled. Late responses must not re-open authentication capability for an old registration.

## 10. Sessions, Tokens, and Federation Need Separate Scope

After authenticating, users typically use sessions or tokens rather than presenting the authenticator on every request. Thus, revoking an authenticator does not automatically block every subsequent request.

The design team must answer:

| Question | Example Decision Needed |
|---|---|
| Terminate sessions created by the affected credential? | Act on sessions whose provenance can be identified |
| Terminate all account sessions? | May be needed when an incident affects the whole account |
| Revoke refresh tokens or grants? | Determined by scope and provenance relationships |
| How long are already-issued access tokens accepted? | Per enforced status checks and lifetimes |
| Are SSO sessions at the IdP affected? | Per IdP capability and contract |
| How are sessions at individual relying parties handled? | Notification, status checks, or session-closure mechanisms |

If the system does not retain enough association between sessions and authentication evidence, do not claim you can terminate exactly "every session of that exact key." Broader scope or documented limits may be necessary.

A session can also be elevated later using a different authenticator. Thus, if policy wants to act by authentication provenance, the data model must reflect that context rather than storing only one `lastCredentialId` field and guessing all relationships.

### OAuth Token Revocation Is a Separate Mechanism

RFC 7009 specifies token revocation and notes policies affecting related tokens or grants. HTTP 200 may also be returned when the submitted token was already invalid; the response does not prove the token existed or that every API synchronized instantly. [RFC 7009, Revocation Response](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.2).

For self-contained access tokens verified locally by APIs, premature blocking requires appropriate state mechanisms or coordination. Revoking only the refresh token does not automatically make all issued access tokens stop working immediately.

Do not substitute browser logout for authenticator handling. If the authenticator remains accepted, whoever holds it can log back in.

## 11. State Propagation in Distributed Systems

A multi-node architecture must manage both authoritative state and enforced state:

```mermaid
flowchart LR
    R[Authoritative request] --> A[Registration store]
    A --> O[State change event]
    O --> N1[Authentication node A]
    O --> N2[Authentication node B]
    O --> S[Session service]
    O --> T[Token service if in scope]
    N1 --> V[Track and verify targets]
    N2 --> V
    S --> V
    T --> V
```

If using events, handle:

- Duplicate event deliveries.
- Out-of-order event arrivals.
- Consumers pausing and recovering.
- Nodes restarting with stale caches.
- Failures after writing state but before publishing the event.
- A target reporting receipt without actually applying it.
- Insufficient data to identify which credential to disable.

One approach uses an outbox written in the same transaction as central state. Consumers process idempotently by event ID and state version. This is a design choice; it does not guarantee completion without retries, tracking, and target verification.

### Do Not Let Stale Events Reverse a Revoke

For example, a node applied version 18 as `REVOKED`, and later receives a version 17 event saying `ACTIVE`. It must follow version rules rather than blindly treating the latest-arriving message as the new state.

If policy allows reactivating a suspension, that must be an authorized state transition with a new version. Never use an old event to simulate reactivation.

### Caches Need Bounded Staleness

Event invalidation speeds up updates yet can be lost or delayed. TTLs or supplemental synchronization mechanisms establish another bound, though queue lag, sync time, and behavior when the state store is unreachable must be accounted for.

A node caching `ACTIVE` must not keep trusting it indefinitely merely because it once held valid data. Design must state when data is too stale and which actions must be blocked or require re-checking.

## 12. Measuring Time to Effect and Completion Criteria

At least three timestamps must be distinguished:

```text
requested_at: revocation request received
committed_at: decision written at authoritative source
enforced_at(target): target enforced per confirmation criteria
```

Latency from request to each target can be measured:

```text
revocation_latency(target) =
    enforced_at(target) - requested_at
```

If a target has not confirmed, the value is not 0 seconds; it is pending, overdue, or unknown. Overall request status completes only when all mandatory targets meet criteria.

Hypothetical requirement example: block new logins on every node within 60 seconds, while closing related sessions is tracked under a separate target. The two targets must have separate labels and evidence.

Confirmation criteria can combine applied version status, checks at decision points, and authorized negative probes. A "message received" acknowledgment does not necessarily prove the matcher, verifier, or access cache is using the new state.

When measuring via periodic probes, observed rejection time establishes enforcement only within measurement precision. Do not claim accuracy finer than sampling frequency and clock reliability allow.

Never display percentiles solely over completed requests. Track open requests, unknown targets, and the oldest incomplete request age; otherwise, a stuck request disappears from metrics.

## 13. Notifications and Audit

Notifications help users spot unwanted revocations or incidents they were unaware of. Notification channels should be chosen from authoritative configuration, not solely a new address supplied in the revocation request.

Notifications should convey:

- Change type and credential described clearly enough to recognize.
- Timestamp or request reference ID.
- Expected impact on access.
- How to respond if the user did not perform or recognize the change.

Never send seeds, private keys, raw tokens, or sensitive recovery data in notifications.

An audit event can record:

```text
eventId
requestId
actorPrincipalId
subjectPrincipalId
registrationReference
scope
reasonCode
previousState
newState
stateVersion
requestedAt
committedAt
targetEnforcementResults
policyVersion
```

Actor and subject can differ. A support agent revoking a user's key must be recorded accurately as the authorized actor rather than masquerading as a self-service user action.

Listing authenticators, revoking, changing recovery, and exporting history all require appropriate authorization. Never let a tenant Alpha user infer tenant Beta credentials via management endpoints.

## 14. Testing Revocation with Negative Scenarios

| Scenario | Outcome to Verify |
|---|---|
| Revoked credential produces valid proof | Does not create new login |
| Challenge issued pre-revoke, answered post-revoke | Current status is still checked |
| Credential removed only from frontend hints | Direct API call still blocked by server |
| Two requests revoke the same registration | Consistent result; original audit trail preserved |
| Actor modifies someone else's registration ID | Denied per authority |
| Node has stale cache | Meets defined staleness bound and enforcement target |
| Old ACTIVE event arrives after new REVOKED | State is not reversed |
| Consumer restarts | Does not reload revoked credential as active |
| OTP seed was copied | Codes from all copies of old registration rejected |
| One device holds multiple independent credentials | Handling scope matches inventory and incident |
| Last authenticator compromised | Disabled; recovery does not silently downgrade protection |
| Credential revoked while sessions remain | Behavior matches session policy, not inferred from revoke |
| One target unconfirmed | Overall request not falsely marked complete |
| Notification delivery fails | Tracked and retried; does not revive credential |

Testing must use authorized accounts, credentials, and environments. Never put real keys or tokens into reports; use references and redacted evidence.

Beyond positive tests confirming valid credentials log in, test that **no-longer-valid** credentials are actually rejected at the right point. That is the core objective of revocation.

## 15. Common Pitfalls

| Pitfall | Problem |
|---|---|
| Deleting data on device counts as revoke | Verifier or other copies may still work |
| Checking only the signature | Ignores current acceptance state |
| Equating revoke with full logout | Sessions and tokens have separate lifecycles |
| Waiting for credential expiration | Fails premature-blocking requirements |
| Turning off MFA after revoking | Can create a weaker access path |
| Requiring lost authenticator to report loss | User cannot complete the process |
| `ACTIVE` caches with no age limit | Stale state can be trusted indefinitely |
| Publishing event equals completion | Lacks evidence targets enforced it |
| Restoring compromised credentials for convenience | Can reopen an exposed access path |
| Omitting handling metadata | Hard to investigate who revoked, what scope, and when |

When designing authenticator revocation, always define **the revoked object, the authoritative decision source, enforcement points, derived state to clean up, and completion evidence**. Missing any of those parts can leave an operation updating management records without actually ending access as intended.
