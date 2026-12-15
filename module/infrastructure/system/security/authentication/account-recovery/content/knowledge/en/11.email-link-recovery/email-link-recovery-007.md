# Recovery link revocation

## 1. What privileges does link revocation revoke?

**Recovery link revocation** means invalidating the privileges carried by a link before its natural expiration time. Once a revocation decision has taken effect, anyone holding the link must not be able to use it to continue the action the system just prohibited.

For example, Lan requests a password reset link at 09:00. At 09:03, Lan discovers unauthorized access to their mailbox and requests invalidating existing recovery links. A link still stating "valid for 15 minutes" must not continue working until 09:15 once the system has confirmed successful revocation.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, revocation reduces account takeover risk when users lose passwords, MFA, passkeys, or authentication devices. It connects single-use token design with identity verification, risk assessment, anti-abuse, and session management. A timely revoked link must block the corresponding recovery privilege even if an attacker is already operating at the next step.

A key point is that the link may already have been exchanged for a **recovery grant**: temporary privilege to set a password or perform a specific recovery step. Blocking only the URL token while leaving an already-created grant active may fail to meet security objectives.

After this lesson, learners should be able to identify which events trigger revocation, revocation scopes, how to check validity on the server, and how to handle races between revocation and recovery completion.

## 2. Distinguishing expired, used, and revoked

| Concept | Cause | Meaning when user opens link |
|---|---|---|
| Expired | Server time has reached or passed `expiresAt` | Token is no longer usable, even if cleanup job has not run |
| Used | Token was successfully consumed per single-use design | Cannot exchange the same token again for a new grant |
| Revoked | A security or business decision actively invalidated the privilege | Cannot be used even if original time remains |
| Recovery completed | Final action has been accepted | Temporary privilege is closed; related links and grants must be handled per policy |

The first three conditions can coexist over time. A token used at 09:01 can still belong to a request revoked at 09:03. Consumption history should not be lost simply because a revocation decision happened afterward.

A simple model stores independent timestamps:

```text
EmailRecoveryChallenge
  id
  accountId
  tenantId
  purpose
  tokenDigest
  issuedEpoch
  contactId
  contactVersion
  expiresAt
  consumedAt       // null if token not yet exchanged
  revokedAt        // null if not individually revoked
  revocationReason // internal reason code
```

With this model, an email token is usable only when unconsumed, unrevoked, unexpired, and still matching related security state. Check expiration immediately upon receiving an action; deleting old rows via a background job is only data management.

Do not delete emails from a mailbox to represent revocation. Systems generally cannot retract every delivered or forwarded copy. What is mandatory is making the server reject the privilege carried by those copies.

## 3. Choose revocation scope before choosing storage

"Revoke the link" must be made concrete as the set of affected privileges.

| Scope | Example usage | Privileges to examine |
|---|---|---|
| One challenge | User cancels a specific request | The challenge's token and grants derived from it |
| One recovery request or transaction | A request flagged as fraudulent | All challenges and grants belonging to that request |
| One purpose on one account | Password reset completed | Old password reset privileges that could compete with the newly completed result |
| One contact channel or channel version | Old email changed or determined untrusted | Privileges issued based on the old channel |
| All recovery for an account | Account takeover risk detected | All recovery privileges in policy scope, including already-issued grants |
| Multiple accounts | Data or key compromise incident in a component | Strictly the identified affected privilege set; requires a dedicated operational procedure |

Tenant and account scope must be authenticated server-side. Receiving `challengeId` or `accountId` from a client does not prove the caller is authorized to revoke that object.

Revoking recovery privileges does not automatically mean revoking sign-in sessions, refresh tokens, access tokens, passkeys, or recovery codes. Each has its own lifecycle. If an incident demands handling those too, the plan must explicitly state the additional operations and completion proof.

## 4. Which events should trigger revocation?

### 4.1. Completing a security change

When a password reset succeeds, old related password-reset links and grants could become paths to overwrite the newly set password. An appropriate policy normally closes competing privileges for that purpose right inside completion processing.

If the system has multiple recovery types, define which types a password reset affects. Do not assume one shared policy fits changing MFA, registering a new passkey, and changing an email address.

### 4.2. Contact channel or trust level changes

An email being replaced, an address removed from an account, or a channel flagged as compromised are events requiring re-evaluation of privileges issued based on that channel. An unexpired token must not bypass the fact that the channel relationship has lost validity.

Challenges can bind to `contactVersion` at issuance. When the version changes, old privileges are rejected. Grants exchanged from challenges must also preserve or verify the corresponding binding, otherwise old tokens can effectively live on in another form.

### 4.3. User or operations actively canceling

An authenticated user can request canceling a suspicious transaction. Support or administrators can revoke following proper verification and authorization workflows. Record the actor, scope, reason, and effective timestamp of the decision.

For disabling recovery globally, authentication requirements and controls should correspond to the impact. If a user lost all factors, an alternative verification workflow is needed; do not skip permission checks merely because the action is called "cancel."

### 4.4. Unverified resend requests

Anyone knowing an email address can submit recovery requests repeatedly. If every new request immediately revokes all old tokens and grants, that party can continuously disrupt the account owner's recovery.

Resends need a dedicated policy: rate limits, defining which challenges are superseded, and keeping the experience clear when messages arrive out of order. Do not let an unauthenticated initiation operation arbitrarily cancel grants that the real user has already verified and is using.

## 5. Two ways to represent revocation and when to combine them

### 5.1. Marking revocation per object

To revoke a specific challenge, the server can set `revokedAt` and an internal reason. When processing a token, that state must be read from a trusted data source.

If the challenge already spawned a grant, the revocation operation must invalidate grants derived from it or require every grant use to check the source challenge's revocation mark. Looking only at `consumedAt` is insufficient: a consumed token is the normal state after creating a grant, whereas `revokedAt` is a decision blocking continuation.

```text
RecoveryGrant
  id
  accountId
  tenantId
  purpose
  sourceChallengeId
  issuedEpoch
  contactVersion
  expiresAt
  usedAt
  revokedAt
```

A valid grant does not require its source challenge to still be "unconsumed." It requires the source not to be revoked per policy, security bindings to remain valid, and the grant itself to be unused, unrevoked, and unexpired.

### 5.2. Incrementing the recovery privilege version

To revoke an entire scope, a version counter called **recovery epoch** can be maintained. Each challenge and grant stores the epoch at issuance. A privilege is valid only if that version still equals the current epoch of the exact scope.

```text
Current state:
  account = A
  purpose = PASSWORD_RESET
  currentEpoch = 18

Challenge C and grant G issued at epoch 18.

Revoke all password reset privileges for A:
  currentEpoch: 18 -> 19

Result:
  C.issuedEpoch = 18 != 19 -> reject
  G.issuedEpoch = 18 != 19 -> reject
```

This method avoids updating individual records to create logical effect. Even so, displayed status and audit logs must be able to explain that a token without an individual `revokedAt` has still become invalid due to an epoch change.

The epoch's scope must be explicit: all recovery for the account or per individual purpose. Using one global counter can cause broader impact than intended. Counters must avoid reusing old values during data restores or account migrations.

The two approaches can be combined: individual revocation marks for single challenges, epochs for scope-wide revocation, and channel versions to block privileges based on old emails. Validity checks must enforce all relevant constraints rather than picking one check and skipping the rest.

### 5.3. Self-contained tokens do not support revocation on their own

An unexpired JWT with a valid signature may already have been revoked from a business standpoint. If a verifier checks only the signature and `exp`, updating a row in the Recovery API does not invalidate the JWT at that verifier.

To revoke before expiration requires a state-check mechanism such as a token-ID denylist, comparing versions at an authoritative source, or introspection. Opaque tokens also require looking up and checking the right state; looking random does not solve revocation by itself.

Short lifetimes only bound the risk window. They do not replace revocation when the product has committed to invalidating privileges immediately after an event.

## 6. Blocking races between revocation and link usage

### 6.1. Check-then-write can let actions slip through

Consider two concurrent requests:

```text
T1: read token, see not revoked
T2: revoke token and return success
T1: based on stale read, issue grant or change password
```

If T1 does not re-check inside a protected update boundary, revocation may have reported success while the old privilege is still exercised. A similar issue arises when a token is exchanged for a grant before a revocation event, and the grant is then checked only for expiration.

### 6.2. Choosing a common serialization point

A design can lock by account and purpose in the database. Revocation, token exchange, grant issuance, and action completion flows must coordinate over the same state source with consistent lock ordering.

Pseudocode for scope-wide revocation:

```text
BEGIN TRANSACTION
  scope = lockRecoveryScope(tenantId, accountId, purpose)
  require caller is authorized for this scope

  previousEpoch = scope.currentEpoch
  scope.currentEpoch = previousEpoch + 1
  record audit event with scope, actor, reason and new epoch
  record outbox event if other components need notification
COMMIT

return revocation confirmed for this scope
```

Pseudocode for completing an action:

```text
BEGIN TRANSACTION
  scope = lockRecoveryScope(tenantId, accountId, purpose)
  grant = lockGrant(grantReference)
  source = loadSourceChallenge(grant.sourceChallengeId)

  require grant is bound to this account, tenant and purpose
  require grant.usedAt == null and grant.revokedAt == null
  require serverNow < grant.expiresAt
  require grant.issuedEpoch == scope.currentEpoch
  require source has not been revoked for this action
  require contact version and account policy are still valid

  apply permitted recovery change
  mark grant used
  invalidate competing rights according to policy
  persist audit and required outbox events
COMMIT
```

This is pseudocode about consistency, not a complete database implementation. When revoking an individual challenge, the revocation flow must also use synchronization compatible with completion and token exchange flows. In multi-datastore designs, equivalent guarantees are needed rather than assuming a local transaction spans every system.

The outcome is determined by the protected commit order:

- If revocation commits first, any action using the old privilege must be rejected.
- If a valid action commits first, revocation cannot make that change "never have happened." Escalate to incident handling if the change shows signs of being unauthorized.
- Two completion requests using the same grant must not produce two successful changes.

Revocation is a control that blocks remaining privileges. It is not an undo operation for a changed password, a restoration of removed factors, or a retrieval of data an attacker already read.

## 7. Caches, multi-region deployments, and effect latency

A system may store challenges in a database while caching epochs or revocation state across many nodes. If a node still uses stale cache after revocation is confirmed, the link may keep working for some window.

Guarantees must be explicitly defined:

| Check design | Consequences to account for |
|---|---|
| Every sensitive action reads authoritative source with appropriate consistency guarantees | Revocation takes effect cleanly at the defined commit point |
| Checking from cache with TTL | Creates a stale-state acceptance window without additional measures |
| Asynchronous revocation event propagation | Events may arrive late, duplicate, or need retries; cannot assume instant effect everywhere |
| Reading lagging replicas | May see an old epoch even though the primary already incremented the version |

At the recovery completion point, direct verification at the authoritative source or routing the action to the node owning the account state can be required. Publishing events remains helpful for clearing caches and updating UIs, but should not be the sole blocking layer if the security requirement is immediate effect upon confirmation.

If required state cannot be read, sensitive actions should fail closed temporarily rather than granting privileges based on data of unknown validity. The UI can report a transient error and allow retrying; never turn an infrastructure fault into proof that an account does not exist.

When an architecture provides only eventual consistency, document and measure that window honestly. Do not report "invalidated system-wide" while another region still accepts old tokens without a blocking mechanism.

## 8. Revocation must not become a disruption tool

### 8.1. Protecting revocation management endpoints

Cancellation or revocation endpoints are state-changing operations. They require authorization, object binding, and proper CSRF protection when using cookies. Do not implement a GET with revocation side effects merely to embed a "Cancel request" link in an email.

The email may contain a link to a cancellation confirmation page, yet the initial GET must not alter privileges. Scanners or someone accidentally opening the message should not automatically abort the user's process.

If using a dedicated token for cancellation, separate its purpose and scope from tokens used for recovery. A token to cancel one request must not grant password-change rights, nor automatically permit locking all recovery for the account.

Being able to read an alert email is insufficient to perform every account administration action, especially when the mailbox itself might be compromised. Cancellation scope and verification requirements must be designed according to disruption risk.

### 8.2. Idempotency and public responses

Sending the same revocation command multiple times must not reactivate privileges or cause out-of-scope side effects. With epoch-based revocation, an appropriate operation/idempotency identifier allows recognizing a retry as the same decision rather than inadvertently impacting new privileges issued after the first decision.

Do not disclose the count of active links or target identifiers through unauthenticated endpoints. Public responses must avoid helping callers enumerate accounts. Authenticated management interfaces can provide fuller details within authorized scope.

## 9. Handling queued emails and already-delivered links

A challenge may be revoked while the email is still in the queue. The sending worker should re-verify send eligibility against current state before building or handing the message to the provider. This reduces delivering links guaranteed to be unusable.

However, a race can still occur between the final check and when the provider accepts the message. An email already handed off to external infrastructure may still be delivered after revocation. Therefore, security must rest on privilege checks at use time, not on an ability to guarantee delivery cancellation.

Operational components must agree on:

- Mail delivery retries must not issue a new challenge to "replace" a revoked challenge without a permitted request and policy.
- Resend jobs must preserve the exact approved account, purpose, channel, and version.
- Token data in outbox tables, dead-letter queues, and logs must be protected according to the secret's lifecycle.
- Deleting mail-sending payloads must not erase required audit evidence; audits do not need to store plaintext tokens.

When a user opens an already-delivered email whose privilege was revoked, the page can state:

> This link can no longer be used. You can restart the recovery process or contact support if you suspect unusual activity.

There is no need to publicly disclose that revocation occurred due to suspected mailbox compromise, an account investigation, or which staff member executed it. Detailed reasons belong to role-restricted internal data.

## 10. Timeline example

Suppose the system uses per-purpose epochs for password reset and checks the epoch both during token exchange and during completion with the grant.

| Timestamp | Event | Relevant state |
|---|---|---|
| 09:00 | Issue challenge C1 for Lan | `C1.issuedEpoch=18`, unconsumed |
| 09:01 | Lan confirms link and receives G1 | C1 consumed; `G1.issuedEpoch=18` |
| 09:02 | C1 is reopened on another device | No new grant created because token is used |
| 09:03 | Authenticated revocation operation commits | Current epoch increments to 19 |
| 09:04 | Holder of G1 submits new password | Rejected because grant is at epoch 18 |
| 09:05 | New request issued per policy | New challenge records epoch 19 |

If only token C1 had been marked used without checking the epoch or source of G1, the holder of G1 could still change the password at 09:04. This is why the set of privileges to close must be defined rather than handling only the token string in the email.

If a valid password change committed at 09:02:59 while revocation committed at 09:03:00, revocation does not reverse the earlier outcome. When compromise is suspected, session revocation, locking sensitive actions, and re-verification procedures must be evaluated separately.

## 11. Auditing and design verification criteria

A revocation audit event can include the operation request ID, actor, tenant, internal account reference, scope, reason code, prior/new epoch, and commit timestamp. For individual revocations, log the appropriate challenge or request reference.

Do not log plaintext tokens, new passwords, or full recovery URLs. Reference IDs can still correlate an individual's activity, so restrict readers and retention periods. If revoking by epoch, do not report an "updated links" count as proof of effect when no per-row updates actually occurred.

Key evaluation scenarios:

| Scenario | Desired outcome |
|---|---|
| Unexpired token revoked before grant exchange | No grant issued |
| Token exchanged for grant, then source request revoked | Grant cannot complete if within revocation scope |
| Revocation and token exchange run concurrently | Outcome follows serialization point; no usable grant created after the corresponding revocation decision |
| Revocation and password change run concurrently | Re-checked inside update boundary; clear determination of which transaction wins |
| Two completions using the same grant | No two successful changes |
| Email changes after issuance | Privileges based on old channel version blocked per policy |
| Initiation endpoint called repeatedly | Does not arbitrarily cancel verified grants of the real user |
| Node or replica holds stale cache | Sensitive execution point does not accept old privileges past effective commitment |
| Unable to read revocation state store | Do not allow actions under unverifiable state |
| Scanner opens cancellation path via GET | No security state changes occur |
| Retry of same revocation decision after a new challenge exists | Does not accidentally turn an old retry into a new revocation decision |
| Email entered provider before revocation | May still be delivered, yet link grants no privilege when opened |

Operational metrics can track propagation latency, revocation errors, state-read errors, and counts of privilege usage rejected after revocation. Avoid using emails or tokens as metric labels and avoid interpreting every click on an old link as an attack.

## 12. Applied exercise

Lan has an MFA-enabled account and a backup email. The system issues a password reset link, and Lan exchanges the link for a grant. Support receives a report of suspected mailbox compromise and executes a revocation command. At the exact same time, a new-password POST is being processed on another node.

Propose a design and explain:

1. Which tokens, grants, purposes, and sign-in sessions does the revocation command affect?
2. Which state source decides whether the privilege remains valid, and may the node handling the POST rely on stale cache?
3. What conditions must be re-checked before committing the password change?
4. If the password change committed before revocation, what additional incident-response actions should be considered?
5. How do you prevent outsiders from repeatedly resending emails to disrupt Lan's recovery?

A complete design must state the scope and effective point of revocation, while blocking all live privileges derived from links within that scope. Database state has security meaning only when every privilege-issuing and privilege-consuming point checks it consistently.
