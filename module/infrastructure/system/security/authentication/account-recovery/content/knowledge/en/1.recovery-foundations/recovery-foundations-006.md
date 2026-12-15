# Assumptions and Guarantees of an Account Recovery Flow

In the **Recovery Foundations** chapter, this lesson answers a fundamental question: **when a system allows a user to recover an account, what must be true for that decision to be safe, and what does the system actually guarantee?**

Account recovery is a way to re-establish access when a user loses a password, MFA, a passkey, or an authentication device. Because this flow can alter the evidence used to sign in, it is also a direct target for account takeover. A sound design must explicitly state assumptions about identity, communication channels, authentication factors, and system state before claiming that a recovery flow is secure.

The goal of this lesson is to build a **conditional security contract** for recovery: what evidence is accepted, which actions are authorized, which states must be invalidated, and which risks remain after the process finishes.

## 1. Distinguishing Assumptions, Guarantees, and Mechanisms

These three concepts are often mixed together in design documents:

| Concept | Question to Answer | Example |
| --- | --- | --- |
| Assumption | What is taken to be true for the trust decision to remain valid? | Whoever controls the registered mailbox is permitted to receive a password reset link. |
| Guarantee | If the assumptions hold, which property does the system commit to? | A password reset grant produces at most one successful password change before expiration. |
| Mechanism | Which component enforces or supports that commitment? | Random token, storing hash digest, checking expiration, and consuming the token in the same transaction as the password update. |

"Sends an email" describes a mechanism. It does not state whether the recipient is the account holder. "Has MFA" is also insufficient: one must know which factor remains active, which was lost, and whether recovery allows bypassing that factor.

The contract can be expressed as:

> Under assumptions A and against adversary behavior set T, controls C must maintain invariants G within the published scope.

This is not a formula for computing a security probability. It forces the designer to state the conditions and limits of the commitment.

For example, a system can guarantee a token cannot be reused once consumed. The system cannot deduce from that that the mailbox receiving the token was never compromised. The two conclusions depend on different evidence.

## 2. Identifying Exactly What Needs Recovery

"I cannot sign in" is a symptom, not a request type clear enough to grant permissions. Distinguish the capability that was lost from the change the user wants to make.

| Situation | Possible Remaining Evidence | Outcomes to Evaluate Separately |
| --- | --- | --- |
| Forgot password | Verified mailbox, usable passkey, MFA, or recovery code | Set a new password; decide separately whether to keep or terminate sessions. |
| Lost phone containing MFA app | Password, another security key, pre-issued backup code | Remove or replace the lost MFA factor; may require evidence stronger than knowing the password alone. |
| Lost device with passkey | Another passkey, accessible synced copy, pre-registered backup option | Enroll a new method and handle the lost device's credential when the platform allows suitable identification. |
| Lost both password and additional factor | An independent backup channel or policy-vetted evidence | Scoped recovery, additional verification, or rejection if no trustworthy basis remains. |
| Suspected account takeover | Trustworthy evidence remains, though contact info or credentials may have been modified | Handle as a security incident, examining both attacker changes and existing access rights. |

Regaining access to a passkey via a provider's sync mechanism also depends on that provider's account model and protections. An application service should not implicitly assume all passkeys can be recovered the same way.

A token holding `reset_password` permission does not implicitly hold `remove_mfa`, `change_email`, or `enroll_passkey` permissions. These actions alter different trust boundaries and require separate authorization decisions.

## 3. Starting from a Threat Model

Before choosing email, SMS, backup codes, or support workflows, describe what an attacker can do. For a typical service, capabilities to consider include:

- Knowing the victim's email, phone number, username, and public personal information.
- Sending many recovery requests, guessing codes, sending concurrent requests, and observing response differences.
- Having a leaked password without MFA; or having mailbox read access without a passkey.
- Holding an old session, an exposed recovery link, or a device the user just reported lost.
- Pressuring support teams, presenting forged evidence, or attempting to switch the result delivery channel.

Situations outside the protective scope of a specific flow must also be stated. If an attacker controls every channel used as evidence and every trusted device of the user, a self-service flow may no longer have a way to distinguish the two parties.

This is a boundary to place in policy, not an excuse to silently lower verification standards. The system can require another independent piece of evidence, route to appropriate manual checks, or deny recovery.

### 3.1. Do Not Collapse Different Access-Loss Types into One Risk Level

Someone who forgot their password yet still holds a passkey differs from someone who knows a password and wants to remove all MFA. Someone receiving a recovery email differs from someone holding a strong session that just re-authenticated.

Similarly, accounts with administrative privileges or sensitive transaction capabilities may require a different policy from accounts storing only UI preferences. Evidence requirements must connect to the **impact of post-recovery actions**, rather than looking solely at the "forgot password" screen.

## 4. Building an Assumption Ledger Before Writing Commitments

A useful assumption needs a scope, an owning person or component, and handling when it no longer holds.

| Assumption | Why Needed | Signs of Violation | How to Design Response |
| --- | --- | --- | --- |
| Evidence-receiving channel was bound to the account by a trustworthy process | Avoid sending recovery permissions to an unverified address or one just changed unauthorizedly | Result-receiving email was recently changed in a suspicious session | Check change history, apply separate policy for new channels, and use independent evidence when needed. |
| User still controls at least one accepted piece of evidence | Provides grounds to re-grant access | Lost mailbox, device, and backup codes alike | Stop self-service branch; do not substitute easily guessed personal questions. |
| Evidence pieces called independent do not depend on a single point of failure | Avoid double-counting the same trust source | Both email and MFA codes are accessible from the same stolen device | Evaluate dependencies among factors, not just count steps. |
| Recovery secrets are unpredictable and not leaked via the app | Prevent those without evidence from forging recovery permissions | Token appears in logs, analytics tools, or URL sharing history | Restrict where secrets appear, invalidate leaked evidence, and treat as an incident. |
| Single-use state is updated consistently | Maintain invariants under multiple requests or servers | Two requests both change credentials using one grant | Consume grant and apply security change in one atomic state transition. |
| Clocks and expiration checks fit the design | Limit window during which evidence is usable | Node accepts expired token or transaction uses stale check results | Use a consistent time source for decisions and check expiration at state transition time. |
| Manual support path obeys the same security goals | Prevent a backdoor outside self-service | Staff bypass evidence because the requester urges them | Restrict permissions, verify per policy, log decisions, and separate approvals when needed. |

Do not simply write "email is safe." A more concrete statement is: "this branch accepts control of the verified mailbox as evidence for resetting the password, while not granting permission to remove MFA." Then mailbox compromise is a clearly recognized risk.

### 4.1. Channel Assumptions Must Include Time

An email address verified years ago may have been abandoned or transferred. A phone number can change users. A once-trusted device may have just been stolen.

Therefore, "registered" does not mean "forever trustworthy." Policy should weigh recency of changes, intrusion signals, and user reachability. Behavioral or device data can support risk decisions; they do not automatically replace sufficiently strong authentication evidence.

### 4.2. Notification Channels and Authorization Channels Have Different Roles

A "password was just changed" notification helps detect an incident. It does not prove who performed the change. Conversely, a link in an email used to grant password-reset permission is a security secret that must be protected like a narrowly scoped credential.

Separating these two roles avoids falsely concluding that adding a notification email strengthened identity verification.

## 5. Building Verifiable Guarantees

### 5.1. Grant Only the Verified Permission

After evidence is accepted, the system should produce a clearly scoped recovery permission, commonly called a **recovery grant**. A grant is an authorization outcome in the recovery flow; it is not necessarily a separate token sent to the browser and is not implicitly a full sign-in session.

A grant should bind to:

- The target account determined on the server side.
- The allowed action type, such as password reset only.
- The evidence type and policy used to grant permission.
- Expiration timestamp, used state, or cancelled state.
- The account's security state version if the design needs to detect changes occurring after the grant was issued.

Do not take the target account from a parameter swapped by the browser at the final step and apply another account's grant. Nor should a password-reset grant be used as a session authorized to change every authentication method.

### 5.2. A Single-Use Permission Produces at Most One Successful Outcome

"Single-use" must be defined by server state, not merely by the UI hiding a button after clicking.

For example, two requests A and B both submit a valid token:

1. Both can arrive at the server almost simultaneously.
2. If both read `used = false` before updating, both can succeed in an unsynchronized implementation.
3. Therefore, checking conditions, modifying credentials, and marking the grant used must belong to the same transaction or equivalent atomic mechanism.

The appropriate guarantee is **at most one successful state transition**. It does not mean there is always exactly one success response returned to the user: the server may have committed while the response was lost on the network. The flow needs to handle retries without letting a used token create a second security change.

### 5.3. Permissions Must Have Limits and Invalidation Conditions

A short TTL reduces the window during which a leaked secret remains useful, but does not replace randomness, narrow scope, or replay protection. Legitimate users may also need time to receive emails and switch devices, so expiration must be chosen based on risk and practical experience.

Beyond expiration, specify events that invalidate a grant. For example:

- The user completes a recovery that modifies related credentials.
- The system confirms an incident and cancels pending grants.
- A security change renders the evidence or state the grant relied upon no longer valid.

Not every email resend must cancel all old links. That is a policy choice balancing safety and disruption risk. Whichever policy is chosen, grants must be bound by clear rules once a recovery completes.

### 5.4. Public Responses Limit Account State Disclosure

At initiation, a response like the following can be used:

> If the information matches an eligible account, the system will send recovery instructions.

The guarantee lies not only in the wording. HTTP status codes, response size, latency, rate-limiting behavior, and side branches can also disclose whether an account exists.

The goal should be stated as reducing account guessability across examined observable channels, then verified in practice. Do not promise "un-enumerable" simply because two pages show the same message. Once the user has presented valid evidence, more specific guidance can be provided within the scope just proven.

### 5.5. Controlling Old Access Rights After Recovery

Changing a password does not automatically make all old access rights disappear. Browser sessions, refresh tokens, access tokens, trusted devices, backup codes, passkeys, and other system credentials must be examined individually.

A verifiable commitment might be:

> When recovery for suspected takeover completes, the system revokes sessions and refresh tokens within the policy scope. Services block old access tokens within a published maximum latency, depending on revocation-checking mechanisms or remaining token lifetime.

If access tokens are verified independently without checking revocation status, revoking refresh tokens only stops issuing new tokens; already-issued access tokens may still work until expiration. Blocking them sooner requires an appropriate mechanism at the enforcement point.

When a user merely forgot their password with no signs of intrusion, session policy may differ. When a device is lost or an attacker is suspected of being signed in, keeping all sessions usually fails the goal of regaining control.

## 6. Distinguishing Safety Properties from Liveness

A recovery design must balance two goal groups:

| Group | Example Guarantee | Condition or Limit |
| --- | --- | --- |
| Safety | Someone knowing only the email cannot change the password. | Knowing email is not treated as ownership evidence; support paths must obey too. |
| Safety | A password-reset grant cannot remove MFA. | Every change-executing API must check exact permission scope. |
| Safety | A used grant cannot create another change. | Decision and state update must be atomic across all intake points. |
| Liveness | Someone with valid evidence retains a usable recovery path. | Depends on infrastructure, delivery channels, and verification policy; cannot guarantee completion when all components fail. |
| Liveness | Strangers cannot easily lock a victim's recovery path by sending requests. | Rate limiting must account for denial-of-service against the target account. |

Do not revoke sessions or remove authentication factors simply because someone submitted a "forgot password" request. Initiation does not prove ownership. If high-impact actions happen before proof, outsiders can disrupt a victim's account.

Conversely, relaxing verification just so every request completes defeats the goal of protecting the account. There are cases where the right outcome is not yet being able to re-grant access.

## 7. States and Trust Boundaries of a Sample Flow

The following diagram is a conceptual model; a production system may have multiple evidence branches and risk checks.

```mermaid
stateDiagram-v2
    [*] --> Requested: Receive request
    Requested --> AwaitingEvidence: Apply abuse controls
    AwaitingEvidence --> Authorized: Verify evidence and grant narrow permission
    Authorized --> Restricted: Policy requires wait time or extra check
    Restricted --> Ready: Additional conditions satisfied
    Authorized --> Ready: Eligible to change
    Ready --> Completed: Change and consume permission atomically
    AwaitingEvidence --> Expired: Expired
    Authorized --> Invalidated: Cancelled or base state no longer valid
    Restricted --> Invalidated: Conditions unmet or cancelled
    Ready --> Invalidated: Expired or commit conditions failed
    Completed --> [*]
    Expired --> [*]
    Invalidated --> [*]
```

Important boundaries in this model:

- `Requested` only indicates someone made a request, without confirming identity.
- `Authorized` indicates permission exists for a defined action, not equivalent to full permissions of a normal session.
- `Restricted` and `Ready` must not skip expiration or grant-revocation checks at the commit step.
- `Completed` is recorded only when required security state has been updated consistently per the contract.

If a separate API can change email or remove MFA with only the request identifier, the invariant has been broken even if the main UI follows the above states properly.

### 7.1. Distinguishing Waiting Periods from Identity Evidence

A waiting period can create an opportunity for the account holder to see alerts, cancel suspicious requests, or let support assess risk. By itself it does not prove the requester is the account holder.

Therefore, do not write a rule saying "waiting long enough is definitely safe." If an attacker holds the compromised mailbox throughout the wait window, waiting does not make that evidence source independent or stronger.

## 8. Example: From Vague Promises to a Concrete Contract

Suppose a service has a password, TOTP, and backup codes issued during MFA setup. The service permits using a verified email to reset the password.

An overly broad statement is:

> Because there is a recovery email, users can always safely retrieve their accounts.

This statement ignores mailbox loss, mailbox compromise, MFA, and old access rights. It can be replaced by the following contract:

| Branch | Accepted Evidence | Granted Permission | Guarantee Limits |
| --- | --- | --- | --- |
| Forgot password | Valid link sent to verified email under current policy | Set new password once within grant expiration | Does not permit removing TOTP; subsequent sign-in must satisfy existing MFA. |
| Lost TOTP but has backup code | Password plus an unused backup code per service policy | Grant permission to replace TOTP and update backup code set | Backup codes must not be stored on the same point of failure as the lost factor for real independence. |
| Lost both TOTP and backup codes | Additional evidence permitted by policy, if any | Decided via separate vetting branch | Email alone does not automatically become sufficient evidence to remove MFA. |
| Suspected takeover | Sufficient evidence for incident-handling branch and risk assessment | Recovery accompanied by handling sessions, factors, and suspicious changes | Do not merely change password and assume all old access is blocked. |

The policy in the table is illustrative, not a universal configuration for all products. The takeaway is that each branch has explicit inputs, permission scope, and limits.

### 8.1. When the Mailbox Is Compromised

If an attacker can read reset emails, they can satisfy the mailbox-control assumption of the first branch. A sufficiently long, single-use token still cannot fix the fact that the evidence source itself was compromised.

If this branch only changes the password and retains the TOTP requirement at sign-in, it does not directly give the attacker permission to bypass TOTP. However, the attacker can still disrupt the victim's password sign-in. Both takeover risk and disruption risk must be evaluated, while ensuring every other path also enforces MFA.

### 8.2. When the User Loses All Evidence

Providing full name, date of birth, or easily discoverable information is insufficient to infer account ownership. A document-matching workflow must also specify what link it proves to the original account, how verification quality is ensured, and how data is handled.

For accounts not originally linked to real-world identity, knowing a requester's legal identity does not necessarily prove that account belongs to them. If no trustworthy evidence or suitable alternative policy exists, denying re-issuance of access is a limitation that must be acknowledged.

## 9. Expressing Invariants in Engineering Design

A short set of invariants can be written for all components to enforce together:

```text
G1. Initiating recovery does not alter account credentials or permissions.
G2. A grant is only valid for the server-bound account_id and action.
G3. Expired, used, or cancelled grants must not commit changes.
G4. One grant produces at most one successful security state transition.
G5. Every path modifying the same credential type must apply the same authorization policy.
G6. Post-commit, old access rights are handled within the published scope and latency.
G7. Logs suffice for investigation without containing secrets usable for recovery.
```

The pseudocode below illustrates the placement of the atomic decision. This is a transaction model, not production code:

```text
completePasswordRecovery(rawToken, proposedPassword):
    validatePasswordPolicy(proposedPassword)
    newPasswordHash = hashPasswordWithApprovedPasswordHasher(proposedPassword)
    tokenDigest = digestHighEntropyToken(rawToken)

    begin transaction
        grant = lockGrantByDigest(tokenDigest)
        require grant exists

        account = lockAccount(grant.accountId)
        require grant.action == RESET_PASSWORD
        require grant.usedAt is null and grant.revokedAt is null
        require grant.expiresAt > trustedCurrentTime()
        require grant.securityVersion == account.securityVersion
        require recoveryPolicyStillAllows(grant, account)

        account.passwordHash = newPasswordHash
        account.securityVersion = account.securityVersion + 1
        grant.usedAt = trustedCurrentTime()

        invalidateOtherGrantsAccordingToPolicy(account)
        applyTransactionalSessionChanges(account, recoveryPolicy)
        appendAuditEventWithoutSecret(account, grant)
        enqueuePostCommitEffectsThroughTransactionalOutbox(account)
    commit transaction

    return recoveryCompletedWithoutFullLoginSession
```

Here, the token represents verified evidence or a grant issued under a policy branch. Risk analysis and evidence verification must be designed prior to this; one cannot simply add a token string and assume all assumptions hold.

Several points to understand from the example:

- Concurrency on grant state and account state must be prevented. Related transactions need a consistent lock order; locking or conditional updates depend on the storage engine.
- Checking security version helps detect grants based on stale state. Every place changing related state must increment or check the version by convention for this mechanism to be meaningful.
- Password hashes and token hashes have different purposes. High-entropy random tokens can be compared via an appropriate digest; passwords and short codes require different storage, attempt limits, and protections.
- Effects in systems outside the transaction, such as sending notifications or updating a separate session service, need reliable replay mechanisms. An outbox helps avoid losing post-commit events; it does not itself guarantee every service applied revocation immediately.
- Completion output may direct the user to normal sign-in or a restricted state, depending on policy. Do not automatically grant a full session if recovery evidence is insufficient for that privilege level.

### 9.1. The Contract Must Reach Enforcement Points

If `securityVersion` incremented in the database but an API still accepts old access tokens without checking the version or revocation, incrementing the version has not blocked access at that API.

Therefore, the guarantee description must connect all the way from the source of truth to enforcement points: where the version is read, how long caches hold it, how the system reacts when the state source is unreachable, and what the maximum latency is. Do not claim instant revocation if the architecture cannot enforce it.

## 10. Supporting Mechanisms and Their Limits

| Mechanism | Supported Property | What the Mechanism Does Not Alone Prove |
| --- | --- | --- |
| Strong random token | Hard to guess recovery permission via random attempts | The token recipient is the rightful account holder. |
| Storing only token digest | Reduces direct usability of leaked stored token data | The token cannot leak via email, URL, browser, or logs. |
| TTL | Limits how long evidence remains valid | The token was not used by an attacker within the window. |
| Atomic consumption | Prevents multiple commits using the same grant | All evidence granting the permission is trustworthy. |
| Rate limiting and risk assessment | Reduces code guessing, spam, and resource abuse | Distributed attacks or false user lockouts cannot happen. |
| Security change notifications | Supports detection and response | The user reads notifications in time or can reverse all consequences. |
| Waiting periods | Creates a window for observation, inspection, or policy cancellation | Identity is more strongly verified just because time passed. |
| Manual review | Evaluates evidence outside automated branches | Staff are immune to spoofing or manual evidence is always strong enough. |

For tokens in URLs, control logs, redirects, third-party resources, and sending URLs as referrers. Mail security link scanners may also open URLs automatically. Therefore, a `GET` action to open a page should not automatically alter credentials or finish consuming recovery permissions. Changes need an intentional confirmation step and appropriate request protection; if using cookies to maintain permissions, examine CSRF as well.

## 11. Abuse Prevention Without Turning Recovery into an Account-Lockout Tool

Recovery is an attack surface exploitable even when an attacker does not obtain the account. They can send emails continuously, exhaust valid code attempts, or flood support tickets.

When building the contract, specify:

- Which dimensions quotas apply to, such as request source, target account, evidence, and global service limits.
- Which situations only slow down or block suspicious requests, and which actually change account state.
- When users may resend, resume a still-valid request, or switch to other evidence.
- Whether quota responses disclose account existence.
- Whether a stranger can repeatedly invalidate a victim's pending evidence by requesting new tokens.

For short codes, attempt limits and expiration are essential parts of the design. For long random tokens, spam, secret leakage, and delivery-system abuse must still be considered. One cannot pick a single measure and conclude all anti-abuse properties are achieved.

## 12. Testing the Contract with Concrete Scenarios

The following test suite translates commitments into observable criteria. These are scenarios to verify during implementation; this lesson does not claim any specific system passes them.

| Scenario | Observable Outcome Needed | Related Guarantee |
| --- | --- | --- |
| Submit requests for existing and non-existent accounts | Public response aligns with published anti-guessing goal | Limit enumeration. |
| Use A's grant and change account ID to B | Cannot modify B; target is server-bound | Account scope. |
| Use password reset grant to call MFA removal API | Rejected due to wrong permission | Action scope. |
| Submit two concurrent completion requests with the same grant | At most one change commits | Single-use. |
| Token expires right before commit step | Does not commit based on stale expiration check | Time limit. |
| Grant was cancelled or base version changed | Cannot reuse obsolete grant | State-based invalidation. |
| Server commits but response is lost | Retry causes no second change; user has suitable continuation path | Retry safety. |
| Stranger merely submits recovery request | Does not automatically remove MFA, change password, or revoke victim's sessions | No pre-verification changes. |
| Complete compromised-account handling branch | Old sessions and tokens blocked per committed scope and timing | Old-access revocation. |
| Mail scanner opens URL before user | Credentials unchanged and recovery not yet auto-completed | Separate link opening from security change. |
| Notification or session service transiently fails post-commit | Necessary events not lost; latency tracked and handled | Cross-system consistency. |
| Escalate from self-service to support | No bypass of evidence based solely on storytelling or public info | Policy consistency. |

Investigative logs should show which requests were created, which policy branch was used, which changes succeeded, which grants were rejected, and which sessions were handled. Do not log raw tokens, backup codes, OTPs, or other secret data. If recording sensitive identity evidence, ensure appropriate purpose, access rights, and retention periods.

## 13. Statements That Should Be Rewritten

| Vague Statement | Evaluable Phrasing |
| --- | --- |
| "Recovery is safe because there's email." | "Control of the verified mailbox is accepted for action X; actions Y and Z require other evidence." |
| "Token is single-use." | "At most one security-changing transaction commits with this grant, even under concurrent requests." |
| "Changing password signs out everywhere." | "Listed session and token types are revoked; enforcement at each service falls within defined latency bounds." |
| "Two steps means equivalent to MFA." | "Evidence is evaluated for independence and control level; screen count does not represent factor count." |
| "Support will verify everyone." | "Support only grants permissions when internally published evidence criteria are met; lacking evidence may result in rejection." |
| "Just wait long enough." | "Waiting periods create opportunities for detection and intervention, while authorization decisions still rely on valid evidence." |

## 14. Applied Exercise

A user reports losing their phone. On the phone are a TOTP app, an email login session, and the service's passkey. The user knows the service password and asks to receive an email link to remove MFA.

Write a short contract for this scenario:

1. List which evidence can still be used and which depends together on the lost phone.
2. Separate permissions to reset password, remove TOTP, and enroll a new passkey into distinct decisions.
3. State conditions to accept independent evidence, such as backup codes stored elsewhere per policy.
4. Identify which old sessions, credentials, or grants need handling if there are signs the device fell into someone else's hands.
5. State the outcome when insufficient evidence remains, rather than assuming every request must succeed.

An appropriate analysis direction is not counting email and TOTP on the same phone as two independent trust points. Knowing the password has value per policy, but does not implicitly infer permission to remove an additional factor set up to protect against password exposure. Post-recovery permissions must reflect the quality of evidence that actually remains.

## 15. Contract Template for Design Use

Before implementing a recovery branch, fill out the following description:

```text
Type of access loss:
Action to authorize:
Impact level of the action:
Accepted evidence and registration provenance:
Assumptions on control, independence, and freshness of evidence:
Adversary behaviors in scope:
Account and action scope of the grant:
Expiration, single-use rules, and invalidation conditions:
Controls on code attempts, resending, spam, and disruption:
Old access rights to handle and maximum latency:
Permissions granted immediately upon completion:
Notifications, logs, and continuation when responses are lost:
Outcome when assumptions fail or evidence is insufficient:
Scenarios used to verify each guarantee:
```

A contract is only useful when every commitment has a clear condition and is enforced across all paths capable of modifying the account. That is the foundation for selecting tokens, verifying identity, preventing abuse, and managing sessions without inadvertently creating an account takeover path through the recovery mechanism.
