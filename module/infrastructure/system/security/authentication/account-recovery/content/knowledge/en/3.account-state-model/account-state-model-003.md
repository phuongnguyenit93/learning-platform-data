# Suspended Account State

## 1. What Does Suspended Account State Mean?

**Suspended is a state in which the right to use an account is restricted by an active decision of the system or an authorized party.** The user may still remember their password, possess their passkey, and prove control of the account, yet still not be allowed to use the account normally.

The core point is separating two questions:

1. Does the requester have enough evidence to be treated as having control of the account?
2. Is the account currently permitted to perform the requested action?

Successful authentication or recovery can answer the first question within the flow's scope. It does not automatically erase the suspension decision to answer the second question.

For example, an account is suspended due to suspected compromise. The account owner receives a backup code and successfully sets a new password. The system may still need to finish handling compromised factors, old sessions, or a review step before allowing full access. If another suspension decision by an organization administrator exists at the same time, resolving the security incident does not automatically lift that decision.

This lesson belongs to the **Account State Model** chapter, within the scope of designing account recovery when a user loses a password, MFA, passkey, or authentication device. The focus is modeling `SUSPENDED` so recovery helps legitimate users regain authentication capability while still upholding active restrictions.

After this lesson, you should be able to:

- Distinguish account suspension from login locks, lost authentication factors, and session expiration.
- Identify which operations are blocked and which may be permitted during suspension.
- Separate account state from recovery request state and credential state.
- Describe entry conditions, exit conditions, and authority to lift a suspension.
- Explain why password changes or session revocation alone are not enough to enforce this state.

## 2. Distinguishing from Commonly Confused States

State names may differ across products. Therefore, define behaviors rather than merely picking a word from an enum.

| Situation or state | Common meaning | Relationship to account recovery |
| --- | --- | --- |
| Forgotten password | User lacks a usable credential | May need a password reset; account is not necessarily suspended |
| Lost MFA or device | User cannot complete normal authentication method | May need factor replacement; does not automatically make the account suspended |
| Login locked or rate limited | A login path is locked or throttled due to failed attempts or abuse signals | Has its own unlock conditions; does not necessarily change whole-account state |
| Suspended | An active decision restricts account usage | Recovery must respect this decision and not automatically reopen access |
| Disabled or deactivated | Account disabled under an administrative model or user choice | Requires separate reactivation rules; do not infer from the name that it matches `SUSPENDED` |
| Deleted | Account has entered deletion under the data lifecycle | Credential recovery rights must not automatically revive the account |
| Session expired | A session is no longer valid | May only need re-login if the account and other conditions permit |
| Recovery pending | A recovery request is being processed | Is a request state; does not implicitly represent an account suspension state |

The word "suspended" ("tạm đình chỉ") does not mean every suspension has a fixed duration or automatically ends after some time. A decision can persist until review conditions are met. If a product supports auto-expiration, the timing and applicable conditions must be clearly specified.

Conversely, do not use `SUSPENDED` as a catch-all name for every sign-in failure. Doing so leaves engineering teams unable to tell whether the user needs to recover a password, wait out a rate limit, or resolve an administrative decision.

## 3. Separating Distinct State Axes

### 3.1. Four Objects to Distinguish

A suspended account can still have a valid password and a pending recovery request. These states coexist because they describe different objects.

| Object | Illustrative states | Question answered |
| --- | --- | --- |
| Account and access policy | Normal, suspended, disabled, deleted | Within what scope is the account allowed to be used? |
| Credentials | Valid, revoked, needs replacement | Is it accepted for authentication? |
| Recovery request | Created, verifying, authorized, completed, expired | Where is the recovery workflow and what actions are permitted? |
| Session or access token | Mechanism-valid, restricted, revoked, expired | How can already-granted access still be used? |

`recovery_request.status = COMPLETED` does not imply `account.state = ACTIVE`. Two changes may be linked only if a separate policy allows it, with explicitly checked conditions.

### 3.2. An Account Can Be Subject to Multiple Restrictive Decisions

A `suspended = true` flag can indicate access should be blocked, but cannot explain who is permitted to unblock it and why. When multiple reasons exist, setting the flag to `false` can easily delete another party's restriction by mistake.

One modeling approach is retaining active **holds** (restrictive decisions) and deriving effective access state from them:

```text
account_id: A-EXAMPLE-73
lifecycle_state: ENABLED
effective_access_state: SUSPENDED

active_holds:
  - hold_id: H-SECURITY-11
    reason: SUSPECTED_ACCOUNT_TAKEOVER
    owner: SECURITY_REVIEW
  - hold_id: H-ORG-08
    reason: ORGANIZATION_ADMIN_SUSPENSION
    owner: ORGANIZATION_ADMIN
```

This is a conceptual model, not a mandatory structure. `ENABLED` describes the account's baseline lifecycle; `SUSPENDED` is the effective access state caused by existing holds. If a single status column is chosen, the system still needs to store enough reason and authority metadata to avoid accidental removal.

In the example, once the security team finishes handling the incident, it may release only the hold within its authority. While the organization admin's hold remains active, the account still does not return to normal usage.

## 4. Suspension Reasons and Restriction Scope

### 4.1. Reason Is Input to Policy

Illustrative reasons may include suspected account takeover, detected abuse, organization admin request, or awaiting a review step. Each service must define reasons appropriate to its model.

A reason is not only for displaying messages. It affects:

- Which operations remain allowed during suspension.
- What evidence is needed to perform recovery.
- Which contact channels remain trustworthy if there are indicators of compromise.
- Who is allowed to review or lift the restriction.
- Conditions for handling sessions, old factors, and subsequent permissions.

Do not return full risk codes, detection signals, or investigation notes to unauthenticated parties. The UI must provide appropriate guidance without leaking account data or ways to evade controls.

### 4.2. Action Matrix for an Illustrative Policy

The following example assumes suspension blocks ordinary business usage, while the service still offers a limited support and recovery path. This is not the default configuration for every product.

| Action | When the account is suspended | Conditions to clarify |
| --- | --- | --- |
| Use normal session to read or edit business data | Blocked per the example's suspension policy | Enforce where resources are served, not only on the login screen |
| Request a new full access session | Not granted | Correct password or passkey is insufficient to override account state |
| Submit a recovery request | May be accepted per policy | Response avoids account enumeration; acceptance is not permission to make changes |
| Verify evidence for recovery | May be permitted within a limited scope | Does not automatically create normal sessions or lift restrictions |
| Set a new password | May be permitted if the holds' policies allow | Changes the credential while preserving suspension decisions |
| Replace MFA or enroll a new passkey | Not implicitly permitted | Requires separate permission for the exact operation and matching evidence |
| Change recovery email | Sensitive operation, not automatically granted by password-change permission | Must consider compromise of old channel and permission to attach a new one |
| View status notice or submit review appeal | Possible via a restricted path | Disclose only information the current actor is permitted to see |
| Create API keys or grant admin permissions | Blocked in the example | Recovery paths must not become privilege escalation paths |
| Lift suspension | Only authorized persons or mechanisms | Requires separate conditions and decision audit trail |

A product may allow suspended accounts read-only access to certain data. In that case, the permitted resources and actions must be specified. The phrase "read-only" does not guarantee safety if an API exporting sensitive data remains broader than intended.

## 5. When Does an Account Enter the Suspended State?

### 5.1. Entry Decisions Must Have Basis and Authority

Suspension may be applied by a detection mechanism meeting policy criteria or by an authorized administrative actor. The decision record must be sufficient to know which account was affected, the reason, scope, decision maker, and timestamp.

If a review or expiration timestamp exists, it must be stored and interpreted consistently. A "review-by" timestamp differs from an "auto-remove restriction" timestamp. Do not use the same field and leave different components to interpret it differently.

### 5.2. A Recovery Request Is Not by Itself Grounds for Suspension

Unauthenticated parties may know an identifier and initiate a recovery request for someone else's account. If every request automatically suspended the account or revoked all sessions, an attacker could cause loss of access for victims without proof of ownership.

Abuse signals can trigger rate limits, additional checks, or a protective decision under policy. However, accepting a request must be distinguished from having sufficient grounds to restrict the account. Never assume the party starting recovery has authority to control the target account's state.

### 5.3. Suspension Takes Effect on Already-Granted Access

Changing a database field is not enough if APIs continue accepting issued sessions without checking current restrictions. You must specify how enforcement applies to browser sessions, mobile apps, long-lived tokens, and other access paths within the account's scope.

If state propagation has latency, the specification must explicitly state that limit. Do not claim the account is blocked everywhere immediately while services can still act on stale state data.

## 6. Recovery Flows While the Account Is Suspended

### 6.1. Goal: Recover the Right Capability, Preserve the Right Restrictions

Suppose policy permits a suspended account to reset its password to mitigate risk from an exposed password. The right outcome is that the password is changed, the recovery token is consumed, and corresponding session policies are applied. There is no implicit step transitioning the account back to normal operation.

```mermaid
flowchart TD
    A[Account is suspended] --> R[Receive recovery request]
    R --> P{Does policy allow this operation?}
    P -->|No| N[Reject or route to appropriate handling]
    P -->|Yes| V[Check evidence and risk]
    V --> D{Conditions met?}
    D -->|Not yet| W[Wait, review, or terminate]
    D -->|Met| C[Apply authorized change]
    C --> S[Apply session and credential policies]
    S --> H[Preserve active suspension decisions]
    H --> E[Notify recovery outcome]
```

Evaluating whether to lift the suspension is a separate decision after or alongside the flow above. Not every request requires manual review; that depends on policy.

### 6.2. Lost Password, MFA, and Passkey Have Different Scopes

| Incident | Action that may be needed | What must not be assumed |
| --- | --- | --- |
| Forgotten password | Set new password after sufficient evidence | New password invalidates the suspension reason |
| Lost MFA app | Replace factor via permitted workflow | Knowing the password suffices to remove MFA and reopen the account |
| Lost device with passkey | Use another key or appropriate recovery flow to re-enroll | Enrolling a new passkey means all restrictions are lifted |
| Device may have been used by someone else | Handle affected credentials and sessions | Merely adding a new factor removes all old access |
| Recovery email may be compromised | Evaluate alternative proof and contact paths per policy | Sending another code to the same email creates independent evidence |

Even when evidence suffices for an operation, suspension decisions may still disallow that operation at the current time. Completion conditions are the combination of recovery permission and current account policy.

### 6.3. Recovery Sessions Are Limited Permissions

A service may use a separate session for entering evidence, setting a password, or re-enrolling a factor. This session must be bound to the specific account, purpose, and action. It must not inherit full business permissions merely because the user completed a verification step.

If a suspended account is only allowed to open a status page and set a password, the corresponding APIs must enforce that limit. Hiding menus or routing users to a dedicated page does not create an authorization boundary.

## 7. Conditions for Lifting a Suspension

### 7.1. Successful Recovery Can Be a Necessary Condition in a Policy

For holds caused by suspected compromise, policy may require verifying control, changing affected credentials, and handling related sessions. Completing those tasks may satisfy part or all of the conditions for an authorized mechanism to review lifting the security hold.

However, if the suspension reason is an organization admin decision or unresolved abuse, resetting the password does not answer that question. Users also must not switch authentication paths to evade a decision currently applied to the account.

### 7.2. Lifting Only the Decision Within Authority

A restriction-removal operation needs to identify:

- Which decision is being released and which actor has authority to do so.
- Which conditions were met, based on what evidence or remediation outcome.
- Whether other holds, disabled states, or deleted states still prevent access.
- What policy governs the next sign-in and sensitive actions afterward.

Do not run a generic "set account to ACTIVE" command after every user support interaction. Effective state must be evaluated from the conditions currently still holding true.

### 7.3. Do Not Revive Revoked Secrets or Sessions

Lifting a suspension does not automatically make old passwords, disabled passkeys, used backup codes, or revoked tokens valid again. Those objects have their own lifecycles.

If policy requires signing in again with a currently valid method, reopening the account only allows starting that process. Do not automatically turn a recovery session into a full session or restore all pre-suspension sessions.

## 8. Enforcing State Where Permissions Are Issued and Used

### 8.1. Checking at Login Is Not Enough

Someone may already hold a session created before the account was suspended. If only the login screen is blocked, they can still call APIs using that session.

Policy enforcement points may include:

- Issuing new sessions or tokens.
- Refreshing access using refresh tokens.
- Processing business requests with existing sessions or access tokens.
- Completing recovery operations or credential changes.
- Access paths acting on behalf of the account such as API keys, if within suspension scope.

Not every system shares the same architecture. What matters is that paths exercising permissions within the suspension scope all obey the same effective decision.

### 8.2. Revocation and State Checks Complement Each Other

Revoking refresh tokens stops minting new tokens via that mechanism, but does not necessarily invalidate already-issued access tokens immediately. With self-contained tokens, a valid signature shows only that the token passes the corresponding cryptographic check, not that the account is currently allowed to use all permissions in the token.

A system may combine server-side session state, account state checks, security versions, revocation lists, or suitable lifetimes. Specific choices must state their enforcement scope and delay.

A security version field is effective only if permission-accepting points actually compare it against authoritative state or a synchronization mechanism meeting requirements. Adding a version number to a token without checking it does not make suspension effective.

### 8.3. Federated Login Does Not Override Local State

A user may authenticate successfully at an external identity provider while the application account is suspended. The application still needs to check local account state and policy before issuing or allowing use of permissions.

Conversely, suspending a local account does not mean the application suspended the entire account at the identity provider or other services. Responsibility boundaries must be clearly defined.

## 9. Consistency When State Changes Mid-Flow

### 9.1. Permissions Reviewed Yesterday May Not Suffice Today

A recovery request may be initiated while the account is operating normally, yet before completion the account gets suspended. If the final step trusts only the earlier decision, it may grant permissions contrary to current policy.

The reverse case also requires handling: an account just had one restriction lifted, yet gained a new restriction from another source. A stale review record must not overwrite a newer state.

Therefore, the change-execution step must re-check current conditions and handle concurrency consistently. The UI displaying a "Complete" button does not prove conditions still hold.

### 9.2. Illustrating the Completion Decision of an Operation

```text
begin transaction
    read and protect consistency of account, request, and recovery grant
    verify target account and request purpose
    verify token is unexpired, unused, and unrevoked
    evaluate active restrictions for the exact requested action
    if not permitted: make no changes
    if permitted:
        perform only the authorized credential change
        consume the single-use grant within the same consistency boundary
        preserve unreleased suspension decisions
        record event and session-handling work per policy
commit
```

This is pseudocode describing requirements, not a transaction implementation for every architecture. Locks, version-conditional updates, or equivalent mechanisms may be used. Lifting a suspension must check separate authority and conditions, and must not be folded into the password-change branch merely for convenience.

In systems split across services, credential changes, session revocation, and notification delivery may not share the same database transaction. In that case, reliable job delivery, idempotent retry handling, and appropriate intermediate states are needed. Announce completion only for guarantees the system has actually fulfilled.

## 10. End-to-End Example: Two Coexisting Suspension Reasons

### 10.1. Context

Huong's account has two holds placed on it. The security team suspended it because they suspect her phone is being used by someone else. The organization admin also suspended the account's application usage rights in a separate decision. Huong lost the device containing her OTP, but still has backup codes stored separately.

The example's policy allows Huong to go through a limited recovery path, replace the affected credential, and not use business data during suspension.

### 10.2. Expected Progression

| Milestone | Event | State and correct outcome |
| --- | --- | --- |
| T0 | Two holds active | Effective access state is `SUSPENDED`; scoped business paths are blocked |
| T1 | Huong creates an OTP replacement request | Request is in verifying state; do not automatically lift or add suspensions merely due to request |
| T2 | Evidence meets policy | Grant limited permission for OTP replacement only; do not issue a normal session |
| T3 | Replace OTP and handle related factors and sessions | Recovery request completes per conditions; account holds remain preserved |
| T4 | Security team confirms incident remediation conditions met | Release only the security hold within the team's authority |
| T5 | Organization admin hold still exists | Account remains `SUSPENDED`, even though Huong has a new OTP |
| T6 | Organization admin releases hold per workflow | If no other blocking conditions remain, account may be allowed to sign in again per policy |

At T3, an appropriate message is "Authentication method replaced; account remains restricted from use" if the actor is allowed to see that information. A message saying "Account reopened" would misstate the result.

If between T2 and T3 a new hold appears disallowing factor replacement, the final step must evaluate the new policy. Do not rely solely on a previously created temporary grant to bypass current decisions.

### 10.3. Mistakes to Avoid in the Example

A handler saying "on OTP change success, set `suspended = false`" would accidentally drop the admin hold as well. This bug stems from treating recovery completion and permission to use the account as the same event.

Similarly, lifting a suspension and then reactivating all old sessions could bring a lost device back into use. Revocation states of previously handled sessions and credentials must be preserved.

## 11. Common Modeling Mistakes

| Mistake | Consequence | Design principle |
| --- | --- | --- |
| A suspension flag storing no reason or authority | Unknown who may lift it; easy to delete restrictions by mistake | Store decisions and release conditions explicitly |
| Every forgot-password request suspends the account | Outsiders can cause loss of access for victims | Separate request intake from account restriction decisions |
| Password reset completion automatically sets account active | Recovery becomes a bypass around suspension decisions | Separate credential changes from lifting restrictions |
| Blocking only new sign-ins | Old sessions and tokens still work unexpectedly | Enforce at relevant permission issuance and usage points |
| Lifting one reason deletes all reasons | One party releases holds outside its authority | Evaluate all currently active decisions |
| Trusting a decision cached from the start of the flow | Mid-flow state changes are ignored | Re-check current conditions when executing the operation |
| Allowing recovery sessions to call all APIs | Narrowly authorized actor gets full usage rights | Bind account, purpose, and scope server-side |
| Lifting suspension makes used tokens valid again | Old secrets can be reused | Maintain independent lifecycles for tokens, sessions, and credentials |
| Sending full internal reasons to unauthenticated parties | Leaks account state or detection signals | Provide information commensurate with current authentication level and permissions |

## 12. What Must the Specification Answer?

A good specification does not stop at "a suspended account cannot log in." It must clarify:

1. **Semantics:** which decisions create this state, and do they block the whole account or a specific scope?
2. **Enforcement points:** how are old sessions, refresh tokens, APIs, and federated access paths handled?
3. **Allowed exceptions:** which status pages, review appeals, or recovery actions may proceed?
4. **Evidence:** what suffices to perform each recovery action while suspended?
5. **Authority:** who may release each hold and what conditions must be met?
6. **Consistency:** how are changes in account state while a request is in flight handled?
7. **Outcome:** when is recovery considered complete, and when is normal account usage permitted?
8. **Traceability:** how are suspension, recovery, release, and session-handling events logged without storing secrets?

Scenarios to anticipate include a correct password while the account is suspended, a recovery link issued prior to a new hold, multiple coexisting holds, and completion requests retried after network errors. These scenarios clarify expected behavior, rather than being new state names to add mechanically.

## 13. Self-Check

### Scenario 1: New Password Set Successfully

An account is suspended by an organization administrator. The user successfully sets a new password via an allowed path. Should the account automatically transition to `ACTIVE`?

**Suggested answer:** No. Permission to reset a password does not mean permission to lift an administrative decision. The account may be used under policy only after the corresponding hold is released by an authorized mechanism.

### Scenario 2: Session Created Before Suspension

The system rejects all new logins, yet a previously issued token can still call business APIs. Can the suspension state be said to be fully enforced under a business-blocking policy?

**Suggested answer:** Not yet. You must check all points where issued permissions are used, revocation mechanisms, and update latency. Blocking new session issuance handles only part of the access paths.

### Scenario 3: Lifting One of Two Holds

The security team resolves the incident, while the admin hold remains active. Should access return to normal?

**Suggested answer:** No. Lifting one decision does not invalidate another. Effective access state must be computed from all remaining conditions.

### Scenario 4: Account Suspended Mid-Flow

The user received an MFA replacement token, yet before completion a new hold appears disallowing factor changes. Does an unexpired token suffice to proceed?

**Suggested answer:** Not automatically. Being unexpired is only one condition. The execution step must apply current policy to the exact action and account.

### Scenario 5: Outsider Submits Recovery Requests

Someone knows a victim's email and submits many forgot-password requests. Should the system suspend the account and revoke all sessions each time?

**Suggested answer:** Submitting a request should not be treated as permission to cause that change. Apply abuse controls and risk assessment per policy to avoid creating a tool to deny access to legitimate users.

## 14. Key Takeaways

- `SUSPENDED` is about account usage rights being restricted; the user may still possess valid credentials.
- Accounts, recovery requests, credentials, and sessions have separate state axes.
- Successful recovery does not automatically lift a suspension, change roles, or reopen all business permissions.
- Every restrictive decision needs a clear reason, scope, authority, and release condition.
- Controls must be effective at permission issuance and usage paths, including permissions issued before suspension.
- Recovery completion steps must evaluate current state and not overwrite newer decisions.
- Lifting a suspension does not revive revoked tokens, sessions, or credentials.
