# Active Account State in the Account Recovery Model

In the **Account State Model** chapter, the **ACTIVE** state describes an account's position in the lifecycle managed by the service. It is the baseline state for evaluating sign-ins, feature usage, and access recovery. However, an active account does not mean that everyone requesting access is legitimate, that every credential is still usable, or that every session is trustworthy.

When a user forgets their password or loses an MFA factor, passkey, or authentication device, the account may remain `ACTIVE`. What has changed is the user's ability to prove access, or the level of risk the system needs to handle. Understanding this distinction helps design recovery without accidentally removing MFA, issuing overly broad sessions, or reactivating suspended accounts.

This lesson defines the meaning of `ACTIVE`, its accompanying conditions, the invariants that must hold, and how to handle a recovery request while the account remains active.

## 1. Defining ACTIVE with a Clear Contract

A useful definition for the illustrative model in this lesson is:

> `ACTIVE` means the account is not blocked by a lifecycle state for operations permitted by policy. Every operation must still pass the relevant authentication, authorization, risk, and business condition checks.

This definition must be specialized per product. For example, one service activates an account only after a required channel verification step; another allows the account to operate with a restricted set of features while awaiting profile completion. There is no single set of `ACTIVE` conditions applicable to every application.

Crucially, `ACTIVE` must not be used as proof substituting for the remaining conditions.

| When `ACTIVE` is observed, you can conclude | You cannot yet conclude |
| --- | --- |
| The account meets the service's active lifecycle definition at the time the state is read | The requester is the account owner. |
| Eligible operations may continue to be evaluated under policy | An arbitrary token or session has permission to use the account. |
| The recovery branch for active accounts may be evaluated | Recovery has been authorized or completed. |
| The account is not in a suspended or closed state in the illustrative model | There is no takeover risk, no compromised credential, and no additional restriction. |

Therefore, the condition `account.status == ACTIVE` is typically a necessary condition for certain actions, not a sufficient condition to allow them.

## 2. Distinguishing State Dimensions

A single `status` field can hardly express every security situation. At least the following dimensions should be distinguished conceptually, even if actual storage differs.

| State dimension | Question answered | Example values or data |
| --- | --- | --- |
| Account lifecycle | Is the account still allowed to operate under its relationship with the service? | `ACTIVE`, `SUSPENDED`, `CLOSED`. |
| Credentials and authentication factors | Which methods are enrolled, currently valid, or revoked? | Current password, enrolled TOTP, revoked passkey. |
| Authentication policy | What level of evidence is required for each action? | Sign-in requires MFA; changing a recovery channel requires re-authentication. |
| Session and authentication context | What permissions does the current request hold and what authentication level has it met? | Unauthenticated, full-factor session, restricted session, revoked session. |
| Recovery request | What step has a specific recovery attempt reached? | Pending evidence, grant issued, completed, expired. |
| Risk and additional restrictions | Are there signals or policies that alter how access is evaluated? | Suspected lost device, temporary email change block, additional checks required. |
| Business conditions | Which features is the user allowed to use based on role or product relationship? | Admin permissions, transaction permissions, organization scope. |

The values in the table are illustrative names. A service must publish the semantics and composition rules of the model it uses.

### 2.1. Account Is ACTIVE but the User Is Unauthenticated

Someone enters the email of an active account on the sign-in screen. The server finds an `ACTIVE` account, but has no valid proof yet that the request comes from an authorized party.

Even if the password is correct, the session may still be ineligible if policy requires MFA. Finding an active account must never be turned into a full session.

### 2.2. Account Is ACTIVE but a Credential Is No Longer Usable

An account can have multiple authentication methods. One revoked passkey does not revoke all other credentials, unless policy specifies otherwise. Likewise, changing a password does not require the account to transition to a different lifecycle state.

A user forgetting their password also does not mean the password record automatically becomes invalid. If the old password is still valid, someone else who knows it can still attempt to use it under current sign-in conditions.

### 2.3. Account Is ACTIVE but the Session Is Restricted

After verifying recovery evidence, the system may create a permission or session usable only for setting a new password. The account remains `ACTIVE`, yet that context does not have permission to view private data, change the email address, or remove MFA unless explicitly authorized.

Session permissions must be checked individually at every access point. Do not infer full login permissions from the account state or from the fact that the UI opened a recovery page.

### 2.4. Account Is ACTIVE but Has a Pending Recovery Request

A recovery request is an object with its own lifecycle. It can expire, be cancelled, or be rejected while the account continues operating normally.

If every click on "forgot password" switched the entire account into a login-blocking state, an outsider knowing only the email address could cause disruption. Creating a request is not enough to make security changes that impact the account.

## 3. An Illustrative State Snapshot

The following example represents conceptual server-side data, not a mandatory schema and not data the browser is allowed to self-declare:

```json
{
  "accountId": "acct_A",
  "lifecycleState": "ACTIVE",
  "securityVersion": 42,
  "sessionEpoch": 7,
  "authenticationPolicy": {
    "mfaRequiredForLogin": true
  },
  "credentials": [
    { "id": "pwd_9", "type": "PASSWORD", "state": "ENABLED" },
    { "id": "totp_3", "type": "TOTP", "state": "ENABLED" },
    { "id": "pk_2", "type": "PASSKEY", "state": "REVOKED" }
  ],
  "recoveryRestriction": "NONE",
  "pendingRecoveryRequestIds": ["req_18"]
}
```

How to read this snapshot:

- The account is active along the lifecycle dimension.
- Policy still requires MFA for sign-in; a pending recovery request does not remove that requirement.
- Passkey `pk_2` has been revoked, even though the account remains `ACTIVE`.
- A request `req_18` exists, but this alone does not provide enough information to conclude it has been verified or granted.
- No field in the snapshot proves the current request belongs to the account owner.

`securityVersion` and `sessionEpoch` serve different purposes in this model. The security version helps detect evidence or grants based on stale state. The session epoch can be used to invalidate an entire generation of sessions when policy requires full revocation. If only specific sessions should be revoked, a more targeted revocation model is needed rather than mechanically incrementing the account-wide epoch.

Version numbers are only useful if the relevant components update and check them consistently. Adding a column to the database does not automatically guarantee revocation or replay protection.

## 4. Accompanying Conditions Before Allowing an Action

An access decision can be viewed as a combination of multiple condition groups:

```text
Allow action when:
    account lifecycle permits the action
    AND valid evidence or session for the target account
    AND authentication level meets current policy
    AND granted permission covers the exact action
    AND current security restrictions do not block the action
    AND relevant business conditions are satisfied
```

This is a logical expression, not a requirement that every API query data in the same order. Internal decision results must be distinguished from public responses so as not to accidentally leak whether an account exists or what state it is in.

| Action | Role of ACTIVE | Remaining conditions to check |
| --- | --- | --- |
| Start sign-in | Allows evaluation to proceed along the normal branch of the model | Credentials, additional factors, attempt limits, and risk policy. |
| Read private data | Confirms only the lifecycle condition | Session, target account, read permissions, current restrictions. |
| Initiate recovery | Allows evaluating the appropriate recovery branch | Anti-spam, public response, eligible channel; credentials not yet changed. |
| Set a new password via recovery | Does not allow bypassing authorization | Grant bound to the right account and action, unexpired, unused, baseline state still valid. |
| Replace or remove MFA | Does not prove the claimant has sufficient authority | Evidence commensurate with impact, factor replacement policy, and handling of old credentials. |
| Enroll a new passkey | Does not automatically allow adding a sign-in method | Enrollment permission, protocol checks, and binding the credential to the right account. |
| Change recovery channel | Does not prove the new address is trustworthy | Change permission, verification of new channel, handling of old channel, and risk signals. |

### 4.1. Do Not Use ACTIVE to Bypass MFA

Suppose a claimant receives a password reset token via email. If policy accepts that token only for changing the password, the account being `ACTIVE` does not grant the token additional permission to remove TOTP or issue an MFA-satisfied session.

Losing a password and losing MFA are different scenarios. Choosing the wrong permission scope here can turn recovery into a way to bypass the authentication requirements the account uses.

### 4.2. Do Not Use ACTIVE to Assert There Is No Compromise

An attacker may hold a valid session for an `ACTIVE` account. When there is evidence of an incident, the system needs to handle the related sessions, credentials, and permissions according to policy, rather than treating lifecycle state as a signal that everything is safe.

An account with no detected compromise can still be under attack. Conversely, an unverified risk signal should not automatically give outsiders the ability to suspend the account.

## 5. Invariants of the Recovery Branch for ACTIVE Accounts

The following invariants define this branch more clearly:

| Invariant | Practical meaning |
| --- | --- |
| Initiating recovery does not prove ownership | Do not change credentials, remove factors, or revoke sessions solely because a public request was received. |
| ACTIVE is not authentication evidence | Every permission to make changes must still rest on appropriate evidence and policy. |
| Target and action are bound server-side | A grant for A must not modify B; a password reset grant must not change the email address. |
| MFA policy exists independently of recovery requests | Do not automatically delete factors or extra requirements when navigating to a recovery screen. |
| Single-use permission produces at most one successful change | Checks and updates must be race-safe, not just hiding a button in the UI. |
| Completing recovery does not implicitly alter lifecycle state | A credential-change-only branch must preserve the current lifecycle decision. |
| Security conditions that may change must be re-evaluated at commit time | Do not commit based on a stale `ACTIVE` snapshot. |
| Old sessions are handled by explicit policy | Commit only to permission types and revocation delays that the architecture can enforce. |

An invariant is not necessarily a database column. It is a property that every path capable of performing the same action must uphold, including user interfaces, internal APIs, background jobs, and support workflows.

## 6. Which Events Keep ACTIVE, and Which Require a Lifecycle Decision?

Designers should model events and effects rather than collapsing every access issue into a new account state.

| Event | State dimension typically affected | Interpretation in the illustrative model |
| --- | --- | --- |
| User forgets password | User's ability to provide evidence; recovery request | The account can remain `ACTIVE`; the old password is not automatically invalidated. |
| Stranger submits reset request | Counters and request lifecycle | Not sufficient grounds to change account or credential state. |
| Recovery token expires | Recovery grant or request | Does not automatically expire the account. |
| New password authorized and committed | Credential, security version, sessions per policy | Can remain `ACTIVE`; validity of old permissions must be evaluated. |
| Loss of a device holding a passkey | Credential, device session, and risk assessment | Does not mean all passkeys or all methods become invalid. |
| Evidence of compromise | Security restrictions, credentials, sessions; possibly lifecycle | Response scope must be decided by policy and appropriate authority. |
| Suspension by valid administrative decision | Account lifecycle | Transitions to a state like `SUSPENDED`; ordinary recovery must not reverse it. |
| Account closure | Lifecycle and data retention policy | Do not treat an unexpired reset token as permission to reopen the account. |

Minimal lifecycle example:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Service activation conditions completed
    ACTIVE --> ACTIVE: Valid recovery changes credentials only
    ACTIVE --> SUSPENDED: Authorized suspension decision
    SUSPENDED --> ACTIVE: Separate reactivation workflow approved
    ACTIVE --> CLOSED: Valid closure process
    SUSPENDED --> CLOSED: Valid closure process
```

The diagram intentionally does not use a recovery token as a condition to transition from `SUSPENDED` to `ACTIVE`. Recovering a credential and restoring an account's active privileges are two distinct decisions.

A service may allow certain verification or credential-change steps even while an account is suspended. If it chooses to do so, it must define a separate branch with explicit permissions; doing so still does not implicitly lift the suspension or grant ordinary service access.

### 6.1. Separating Request State from Account State

An example progression:

```text
Account:           ACTIVE ------------------------------------ ACTIVE
Recovery request:  REQUESTED -> EVIDENCE_VERIFIED -> GRANTED -> COMPLETED
Credential:        old password ------------------------------- new password
Session:           apply keep-or-revoke decision per policy
```

If the request fails, the progression may be:

```text
Account:           ACTIVE ------------------------- ACTIVE
Recovery request:  REQUESTED -> EXPIRED
Credential:        unchanged by this request
Session:           unchanged solely because the request expired
```

The steps in these two timelines illustrate responsibilities and do not require having those exact state values in the database. The key point to preserve is that the failure of a request does not decide the entire account lifecycle.

## 7. Security Restrictions While the Account Remains ACTIVE

An account may need restrictions on certain actions while still being considered active. For example, after a verified high-risk recovery branch, the system allows a password change but temporarily requires additional checks before changing contact channels or performing high-impact operations.

This can be represented by a mode such as `RECOVERY_RESTRICTED` on the security dimension. It should be clearly documented:

- Which actions are blocked, which require additional authentication, and which remain allowed.
- Entry conditions for the mode, who has authority to set it, and what evidence serves as the basis.
- Exit conditions, expiration time if any, and behavior when additional checks fail.
- Relationship to suspension state, administrative permissions, and other business limits.
- Which sessions receive the restriction and where enforcement occurs.

Do not simply add a `restricted=true` flag and leave each API to interpret it on its own. An API that forgets to check the flag becomes a bypass path around the restriction.

### 7.1. Restrictions Must Not Be Overridden by ACTIVE

A rule such as the following is insufficient:

```text
if account.lifecycleState == ACTIVE:
    allowChangeRecoveryEmail()
```

It ignores request permissions, authentication freshness, post-recovery restrictions, and verification of the new address.

In a model with multiple state dimensions, clear composition rules are required. An active restriction must not disappear just because a processing branch sees `ACTIVE`. Similarly, a recovery grant must not be used to override a suspension decision if that branch lacks authority to handle suspensions.

### 7.2. Distinguishing Rate Limits, Attempt Lockouts, and Suspension

Limits on sending recovery emails, limits on guessing a code, or temporarily slowing down a source are anti-abuse controls. They are not necessarily account lifecycle states.

If a product uses the word "lock", it must specify what is being locked: password attempts, a token, a session, sensitive operations, or the entire account. Ambiguity can cause recovery to accidentally unlock a limit outside its scope, or allow an outsider to lock an entire account through repeated failed attempts.

## 8. Completing Recovery While Preserving Lifecycle State

Assume the illustrative branch allows resetting a password only while the account remains `ACTIVE`. A grant has already been issued for the right account and action through a prior evidence-checking process.

The pseudocode below focuses on the state update boundary and is not complete production code:

```text
completePasswordRecovery(grantHandle, proposedPassword):
    validatePasswordPolicy(proposedPassword)
    newPasswordHash = hashWithApprovedPasswordHasher(proposedPassword)
    grantReference = resolveProtectedGrantReference(grantHandle)

    begin transaction
        account = lockAccount(grantReference.accountId)
        grant = lockRecoveryGrant(grantReference.grantId)

        require grant.accountId == account.id
        require account.lifecycleState == ACTIVE
        require grant.action == RESET_PASSWORD
        require grant.usedAt is null and grant.revokedAt is null
        require grant.expiresAt > trustedCurrentTime()
        require grant.expectedSecurityVersion == account.securityVersion
        require currentPolicyAllowsRecoveryCommit(account, grant)

        account.passwordHash = newPasswordHash
        account.securityVersion = account.securityVersion + 1
        grant.usedAt = trustedCurrentTime()

        invalidateRelatedGrantsAccordingToPolicy(account)
        applyTransactionalSessionPolicy(account, grant)
        markRecoveryRequestCompleted(grant.requestId)
        appendSecurityEventWithoutSecrets(account, grant)
        enqueueExternalEffectsThroughTransactionalOutbox(account)
    commit transaction

    return passwordChangedWithoutImplicitFullLogin
```

Key takeaways from the example:

1. The target account is bound by the grant and server-side state, not taken arbitrarily from a claimant's parameter at the final step.
2. `ACTIVE` is checked during the commit decision, not only at the earlier email-sending step.
3. State conditions and updates must use a race-consistent mechanism. Related paths that update lifecycle or security state must also coordinate through the same lock, versioning, or appropriate conditional update mechanism.
4. There is no `account.lifecycleState = ACTIVE` statement. This branch is not responsible for reactivating accounts.
5. Do not delete MFA policies, enrolled factors, or other restrictions unless a separate action has been explicitly authorized.
6. The pseudocode starts from an issued grant. Upstream design must still ensure single-use evidence cannot be reused to mint multiple unauthorized grants.
7. Out-of-transaction effects, such as sending notifications or revoking permissions in other services, require reliable delivery and completion tracking.

`resolveProtectedGrantReference` only helps locate the grant through the system's protected mechanism. Finding an ID is not enough: the grant must still be authenticated and fully checked during the decision step. Do not put raw tokens, new passwords, or backup codes into logs to aid lookup.

### 8.1. When State Changes Between Token Issuance and Use

Consider the sequence:

```text
T0: Account A is ACTIVE; the system issues an expiring reset grant.
T1: A valid decision suspends A.
T2: The claimant uses the unexpired reset grant.
```

If step T2 checks only the token signature or expiration, it may act on a state that is no longer valid. In the illustrative branch, completion must be rejected because the account no longer satisfies the `ACTIVE` condition.

Do not fix this by setting `ACTIVE` back at the end of the recovery function. The suspension decision at T1 belongs to a different authority boundary. If the account is later allowed to operate again, whether old grants are retained must follow designed invalidation rules; do not assume all old grants become valid again.

### 8.2. When the Server Commits but the User Receives No Response

Request state and completion records must enable the system to distinguish "not yet executed" from "executed but response lost." Retrying must not cause a second password change from an already-consumed grant.

A completion result tied to the operation may be supported through an appropriate mechanism, or the user may be directed back to sign-in. Either way, display only details within the authorized scope. Do not store raw passwords or raw tokens as deduplication data.

## 9. Sessions, Tokens, and the Meaning of ACTIVE After Recovery

An account may remain `ACTIVE` both before and after recovery while its effective access permissions change substantially.

For example, when handling a suspected takeover, policy may require:

- Revoking old sessions and refresh tokens within a defined scope.
- Cancelling pending recovery grants that share a baseline state that is no longer valid.
- Revoking lost or compromised credentials once sufficient grounds and authority exist.
- Issuing only a restricted context for the next step if evidence is insufficient for normal sign-in.
- Notifying via an eligible channel and recording events for investigation.

Not every forgotten-password case must carry the same policy. Decisions should be tied to incident signals, evidence types, and the impact of the re-issued permissions.

### 9.1. Account State Does Not Replace Revocation Mechanisms

If an access token is verified independently without checking revocation state, changing a password or incrementing a version in the database does not automatically block that token at the API. Revoking refresh tokens prevents issuing new tokens through that mechanism, but already-issued access tokens may remain usable until expiration without additional checks.

To use `sessionEpoch` or a versioning mechanism to block old sessions, permission enforcement points must check it against a trusted state source, with clear caching and latency policies. The same applies if the service needs to block requests when an account is no longer `ACTIVE`.

An evaluable commitment is: "session types X and Y are revoked upon completion; APIs enforce revocation within a maximum delay of Z under the designed mechanism." Saying "the account is ACTIVE with a new password so it is safe" does not describe which old permissions were blocked.

### 9.2. Do Not Automatically Elevate a Recovery Context to Full Sign-In

If proving access to an email token is sufficient only for resetting a password, a recovery session should not automatically be marked as having completed MFA. After changing the password, the flow can require signing in and satisfying still-valid factors, or continuing into another properly authorized recovery branch.

Post-recovery access must reflect actual evidence and policy, not the fact that the account has the same `ACTIVE` value before and after the change.

## 10. Three Practical Scenarios

### 10.1. Forgotten Password While Still Having MFA

Mai does not remember her password, still has access to her verified mailbox, and still has her TOTP app.

- The account can remain `ACTIVE`; a reset request is created separately.
- The email token is verified and grants permission only to set a new password per policy.
- At commit time, the system re-checks lifecycle state and grant usability.
- The MFA requirement is not removed. The next sign-in still satisfies current policy.
- Old sessions are handled according to the policy chosen for this scenario.

Here, the lifecycle state does not need to toggle back and forth just to represent that the user forgot and then reset a credential.

### 10.2. Lost Phone with MFA and Email Session

Nam reports losing a phone containing TOTP, an email session, and a passkey. The account is currently `ACTIVE`.

Nam's public request is not enough to automatically revoke all permissions. However, if evidence and incident assessment confirm device risk, the system needs to evaluate each credential and session within the affected scope.

Email and TOTP both accessible from the lost phone should not be mechanically counted as two independent trust sources against a device-control threat. A backup factor protected elsewhere may support a separate branch, depending on policy.

`ACTIVE` does not answer which evidence Nam still controls, what the person who picked up the device can do, or whether sufficient authority exists to remove MFA. Those questions belong to evidence, risk, and authorization. The service also needs to understand its ability to identify and revoke its passkey credentials, rather than assuming one passkey corresponds uniquely to one physical device.

### 10.3. Valid Token but Account Suspended

Lan receives a reset link while the account is `ACTIVE`. Before using the link, the account is suspended by a valid administrative decision.

In the active-account-only branch, an unexpired token is not enough to complete the action. The system must use the current state and must not issue a normal session. Reactivation, if any, belongs to a separate workflow.

The response to the claimant should follow the service's display policy. Detailed reasons can be logged internally without necessarily disclosing account state to anyone entering an email address.

## 11. Common Modeling Mistakes

| Mistake | Why it is wrong | Remediation |
| --- | --- | --- |
| `ACTIVE` used synonymously with "signed in" | Account state and request context are two different objects | Check session, evidence, and permissions separately. |
| Making the account inactive as soon as a reset request arrives | Outsiders can create requests without evidence | Track recovery requests separately and limit impact before verification. |
| Reset completion always sets `status = ACTIVE` | Can reverse suspensions or account closures outside authority | Preserve lifecycle state in credential-change-only branches; check conditions at commit. |
| Account is ACTIVE so every credential is valid | Credentials have their own state and scope | Check the specific credential and current policy. |
| Token checked once so no need to re-check state | Grants can expire, be revoked, or rely on stale state | Check and update consistently at execution time. |
| Recovery session used as a full session | Evidence may suffice only for a narrow change | Constrain permissions and enforce checks at every API. |
| Incrementing version without APIs reading the version | Source data is not connected to permission enforcement points | Design checking mechanisms and specific latency bounds. |
| Support automatically reactivates when a password reset succeeds | Credential-change permission expanded into lifecycle-change permission | Separate policies and authorities; record corresponding decisions. |

## 12. Model Verification Criteria

The following scenarios serve as inputs to implementation verification; they do not assert that a specific system already meets requirements.

| Scenario | Observable property |
| --- | --- |
| Unauthenticated user submits reset request for an ACTIVE account | Does not automatically change credentials, remove MFA, or create a full session. |
| A recovery request expires | Account and other permissions do not change solely because this request expired. |
| Using A's grant with B's account ID | Does not modify B; target is bound by trusted state. |
| Using a password reset grant to call an MFA change operation | Rejected due to mismatched permission scope. |
| Two requests attempt to complete the same grant | At most one security change is committed. |
| Account suspended after grant issuance but before commit | ACTIVE-only branch does not complete and does not reverse the suspension. |
| A credential is revoked while the account remains ACTIVE | That credential is not accepted just because the account is active. |
| A restricted session on an ACTIVE account | Cannot use permissions outside the session's scope. |
| Recovery committed but notification service temporarily fails | Required events are redelivered without losing track of the change. |
| Policy requires revoking old sessions | Access control points enforce the exact published scope and latency bounds. |
| Support workflow performs the same action | Does not bypass lifecycle, evidence, and authority constraints. |

Logs must suffice to tell which account, which request, which action, and which policy led to the decision. Before-and-after state, relevant versions, and session enforcement outcomes help investigate race conditions or anomalous changes. Do not log passwords, raw tokens, OTPs, or backup codes.

## 13. Applied Exercise

An account has `lifecycleState = ACTIVE`, requires MFA, and has an old login session. The user has received a password reset token. While awaiting completion, the system receives two events: an unverified lost-phone report and a valid suspension decision from an authorized team.

Describe:

1. Which event should only be recorded on the request or risk assessment, and which actually changes the lifecycle?
2. May a request that read `ACTIVE` earlier commit the reset without re-checking?
3. Why does the reset token not automatically carry permission to remove MFA or lift the suspension?
4. In which component should the old session be handled, and under which decision?
5. After a reactivation workflow, is the old grant still usable, and what rules decide this?

An appropriate direction is to keep the unverified loss report separate from the authorized suspension decision; read trusted state at execution time; prevent reset from automatically setting `ACTIVE`; and evaluate grant and session validity through explicit invalidation policies. If every event merely overwrites a single `status` field, the system will struggle to maintain these boundaries.

When designing a recovery branch for active accounts, always specify three things: the lifecycle meaning of `ACTIVE`, the evidence and permissions required for the action, and the state that must be re-checked when changes are committed. Doing so enables access recovery without turning a baseline state into a pass around all security controls.
