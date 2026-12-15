# Account Recovery Is a High-Risk Transaction

In the **Recovery Foundations** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, this lesson views account recovery as an identity-control-altering transaction. When a user loses a password, MFA, a passkey, or an authentication device, the system must create a path back into the account while controlling the risk of takeover.

A successful recovery request can replace a password, remove an authentication factor, enroll a new passkey, or switch the address receiving recovery codes. Those changes determine who can sign in in the future. Therefore, being able to send an email and check a code is only one part of the flow; the core problem is **what basis permits executing which change, within what scope, and at what time**.

## 1. Learning Objectives

After this lesson, you can:

- Explain why recovery must be evaluated as a sensitive transaction, even when no funds transfer or business data change occurs.
- Separate recovery request, verification evidence, authorization decision, and effective change into steps with clear boundaries.
- Design a transaction with scope, state, expiration, replay protection, and concurrency rules.
- Select controls commensurate with the impact of the change and the trustworthiness of the evidence.
- Define post-checks for authentication factors, login sessions, notifications, and logs.

## 2. What Is Being Transacted Is Account Control

Normal sign-in checks whether the user satisfies the active authentication policy. Recovery arises when part of that mechanism is no longer usable. If the system allows bypassing a lost factor, it is deciding an alternative way to re-grant access.

For example, an account uses a password and a TOTP app. An account holder forgetting their password while keeping their TOTP app is an entirely different situation from losing both the password and the TOTP device. A password reset email can assist the first scenario without needing to remove MFA. Using that same email to remove MFA too in the second scenario significantly alters the account's protection level.

Three questions must be distinguished:

| Question | Example | Design Implication |
| --- | --- | --- |
| What is the requester proving? | Control of the registered mailbox | Conclude strictly within the bounds of that evidence |
| What does the requester want to change? | Reset password; replace TOTP; enroll passkey | Each change type has its own scope and impact |
| After the change, what can they do? | Sign in; withdraw funds; administer organization | Business impact dictates subsequent protection requirements |

**Verifying one communication channel does not automatically prove full identity or authority to replace all authentication factors.** A mailbox may be compromised, a phone number may have been ported or taken over, and profile details may have been leaked.

Recovery also involves two kinds of harm that must be balanced:

- **False acceptance:** an attacker becomes the controller of the account.
- **False rejection:** a legitimate account holder is locked out, unable to access necessary data or services.

A design that merely adds many steps can increase false rejections while remaining vulnerable to social engineering via support. The goal is creating a recovery path that is grounded, controllable, and explainable.

## 3. Why Is This a High-Risk Transaction?

### 3.1. Recovery Can Alter the Root of Trust

Passwords, passkey public keys, TOTP secrets, and registered recovery methods all participate in determining who can access the account. Replacing one of those components can strip the holder of the old factor of access while granting access to the holder of the new factor.

Unlike editing UI settings or updating display preferences, recovery flaws can create long-lived access. Attackers typically want to add their own factor, change notification channels, or retain a login session even after the victim discovers the incident.

### 3.2. The Flow Starts Under Missing Evidence

In a normal transaction, the application can require re-authentication using an active factor. In recovery, that very factor may be lost. The system must evaluate alternative evidence without assuming it has equivalent quality.

Indicators such as a familiar IP, a previously used device, and activity history are useful for risk assessment, but are not absolute proof. IPs can be shared or change; device cookies can be stolen. Conversely, changing devices or traveling is not enough to conclude a user is an impostor.

### 3.3. Attackers May Control Part of the Ecosystem

Do not consider only two states: "real user" and "stranger with nothing." An attacker may already possess a leaked password, email read access, an old login session, copied recovery codes, or enough information to pressure support staff.

Consequently, a flow that seems reasonable under the assumption of a safe mailbox can fail when the mailbox is the compromised component. Risk assessment must consider which assets can be lost together.

### 3.4. Consequences Can Persist After the Flow Ends

The UI reporting "password changed successfully" does not prove the account is safe. Old refresh tokens, sessions on a lost device, or standalone API credentials may still work if the system lacks a policy to handle them.

The recovery scope therefore includes the post-change access state. For integration credentials, their relationship to the incident and the impact of revocation must be examined separately; do not assume changing a password automatically handles every type of credential.

## 4. Threat Modeling Before Designing Steps

A useful exercise is identifying assets, adversary capabilities, trust boundaries, and attack success conditions.

| Component | Question to Answer | Example in Recovery |
| --- | --- | --- |
| Assets | Which permissions or data need protection? | Permission to enroll new factors; personal data; admin account |
| Adversary capabilities | What does the adversary already have? | Old password, mailbox, session cookies, or profile details |
| Trust boundaries | Which inputs are untrusted? | Browser, API requests, webhooks, or notes from support |
| Attack goal | What makes the account compromised? | Removing MFA and enrolling the adversary's passkey |
| Operational impact | How can the system be abused? | Mass email sending, user lockouts, overloading support queues |

In particular, examine **multi-step composition**. If email permits resetting a password, the new password permits changing the email, and the new email permits removing MFA, each step may look valid on its own while the chain creates an account takeover path from a single mailbox.

Evaluate the full set of permissions a requester can accumulate across a chain of operations, rather than looking only at the current screen.

## 5. Separating Four Concepts Commonly Collapsed into One

### 5.1. Recovery Request

This is the claim: "I want to recover this account." Knowing an email or account name only helps route the request. It does not yet permit changing credentials, revoking the account holder's sessions, or invalidating another valid request.

Initiating a request should have cheap impact on account state while being resource-controlled. If merely entering an email invalidates active sessions, an adversary can use recovery as a way to disrupt service.

### 5.2. Evidence

Evidence is what is checked to substantiate a decision: using a registered recovery code, proving possession of a still-active authenticator, or completing a verification workflow suited to the service.

Evidence must have provenance, a timestamp, and a scope. Verification that occurred long ago should not be reused indefinitely for every future change.

Two pieces of evidence depending on the same compromised component do not produce real independence. For instance, an email link and a second code also sent to the same mailbox do not equate to two independent factors.

### 5.3. Recovery Authorization Decision

The system compares evidence against the requested action, policy, and risk context. The result may be allowing, requiring additional evidence, routing to manual handling, waiting per policy, or rejecting.

A low risk score does not itself grant permission to replace an authentication factor. If a request lacks mandatory evidence, a familiar device must not be used to arbitrarily waive that requirement.

### 5.4. Effective Change

This is when the password, authentication factor, or access rights actually change. Before this step, conditions that may have changed must be re-checked: expiration, request state, allowed scope, the account's security version, and whether evidence has already been used or revoked.

Separating these four concepts prevents mistakes like "having a token means you can do anything" or "support approved it so the API doesn't need to check anymore."

## 6. What Must a Recovery Transaction Bind?

One can envision each request stored as a server-side record:

```text
RecoveryTransaction
  id                       # Request identifier, does not itself act as a secret
  account_id               # Target account determined by the server
  action                   # E.g.: RESET_PASSWORD or REPLACE_TOTP
  state                    # Current state
  created_at / expires_at  # Time bounds
  verified_evidence        # Reference to evidence and verification timestamp
  policy_version           # Policy used for evaluation
  authorization_expires_at # Expiration of the authorization decision
  account_security_version # Marker to detect competing security changes
  continuation_secret_hash # Verifier for continuation secret, if any
  completed_at             # Completion timestamp, if any
```

This is an illustrative model, not a mandatory schema. What matters are the following bindings:

- **Right account:** changing `account_id` in the URL or body must not transfer recovery permissions to another account.
- **Right action:** password reset permission does not allow removing MFA, changing email, or enrolling extra factors outside the approved scope.
- **Right transaction:** evidence and continuation secrets must bind to the corresponding request, not merely check that a token exists somewhere.
- **Right time:** transaction, evidence, and authorization must all remain valid per policy; use server-side time.
- **Right state:** cancelled, expired, or completed requests must not revert to a state holding change permissions.
- **Right security context:** changes to factors, contact channels, or account state after evaluation must be detected and handled.

Hard binding to IP is not required to achieve these goals. Overly strict IP binding can break flows on mobile networks. Use IP as a signal and rely on protected recovery session secrets and server state to control continuation permissions.

If the approved action is registering a specific key, the completion request must match the verified data for that key. Do not let the client switch to a different action or target after passing evaluation.

## 7. Lifecycle: Long Business Transaction, Short Data Commits

A recovery transaction may span multiple browser openings, support exchanges, or waiting periods. Do not hold a database transaction open throughout that time. Persist business state and use short database transactions only at state transitions requiring atomicity.

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> PROVING: Collect evidence
    PROVING --> AUTHORIZED: Eligible per policy
    PROVING --> PENDING_REVIEW: Additional review needed
    PENDING_REVIEW --> AUTHORIZED: Approved
    PENDING_REVIEW --> REJECTED: Insufficient grounds
    AUTHORIZED --> COMMITTED: Apply change and consume permission
    REQUESTED --> EXPIRED: Timed out
    PROVING --> EXPIRED: Timed out
    PENDING_REVIEW --> EXPIRED: Timed out
    AUTHORIZED --> EXPIRED: Timed out
    REQUESTED --> CANCELLED: Valid cancellation
    PROVING --> CANCELLED: Valid cancellation
    PENDING_REVIEW --> CANCELLED: Valid cancellation
    AUTHORIZED --> CANCELLED: Valid cancellation
    COMMITTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    REJECTED --> [*]
```

The diagram shows the primary states. In implementation, a request needing more evidence can continue in `PROVING`; a decision invalidated because the account changed can be cancelled or re-evaluated under clear policy.

### Invariants to Maintain

1. Before `AUTHORIZED`, there is no permission to change the target credential.
2. `AUTHORIZED` only grants permission to perform a specific action within a specific time limit.
3. Only one completion is produced from the same recovery permission.
4. Changing the credential and marking the transaction complete must remain consistent with each other.
5. A completed request cannot be used to change credentials a second time.
6. Session state and post-commit deliverables must have durable handling.

`AUTHORIZED` should not equate to full sign-in. If the browser needs to continue, a limited recovery session can be issued strictly for necessary endpoints. That session must not read account data, change email, create API keys, or bypass still-active MFA.

When a password reset flow does not include replacing MFA, the user must still satisfy the sign-in policy after the password is changed. If the product allows transitioning forward after recovery, creating an access session requires a separate decision on evidence and privilege level.

## 8. Single-Use Tokens Are Scoped Capabilities

Recovery links or codes typically contain a secret that the holder can use to advance. Protect this secret like a short-lived credential.

### 8.1. Required Properties

- Generated using a cryptographic random source, with a value space large enough to resist guessing under the system's threat model.
- Server-enforced expiration; not just a JavaScript countdown in the UI.
- Bound to the right account, transaction, purpose, and usage step.
- Single-use and revocable, even when the token has a valid signature.
- Absent from logs, analytics tools, support tracking histories, or content sent to third parties.

For high-entropy random tokens, storing a hash or HMAC for lookup limits secret exposure if stored data is read. For manually entered codes with a small space, a plain hash alone does not eliminate offline guessing risk; appropriate storage protection and online attempt limits must be designed. Do not infer that "hashed" means every type of code is protected equally.

### 8.2. Distinguishing Verification Tokens from Completion Permissions

A design may use an email token to exchange for a limited recovery session, then use that session to submit the final change. In that case there are two distinct events:

1. Consume the email token once to create a scoped continuation permission.
2. Consume the continuation permission once when committing the change.

Do not reuse an email token as a temporary password across every endpoint. If using one token for the entire transaction, still define the exact consumption time and completion conditions.

Avoid making security changes or consuming tokens solely via a `GET` request opening a link. Email security scanners or link preview features may visit the link before the user does. The landing page can display the next step; the intentional action uses `POST`, checks state, and applies CSRF protection matching how the session is stored.

The token-receiving page must also limit URL leakage: do not embed unnecessary tracking resources, control referrers, and clean the URL once the token is exchanged for a limited session. Tokens should not be written to access logs even at the proxy layer.

### 8.3. Single-Use Must Be Guaranteed Under Concurrency

The following pseudocode is not secure enough:

```text
if token.used == false:
    change_password()
    token.used = true
```

Two requests can both read `false`. Additionally, a failure between the two statements can leave the password changed while the token is not marked used.

Conditional state transitions or appropriate locking within a database transaction are needed. If token consumption and writing the change are in the same transaction, a write failure must roll back the consumption as well. If the token was exchanged for an intermediate permission in an earlier step, that intermediate permission must also be stored durably and have its own lifecycle.

## 9. Evaluating According to Impact and Evidence Quality

No single fixed number of steps suits every service. A forum and an account with infrastructure admin privileges have different takeover consequences. Even the same service may need different policies for resetting a password versus replacing all authentication factors.

The table below illustrates how to pose policy questions, not a default configuration to copy into production:

| Request | Evidence or Situation | Handling to Consider |
| --- | --- | --- |
| Forgot password, MFA still present | Valid recovery channel; MFA still active | Allow password reset within that scope; continue requiring MFA on sign-in |
| Lost one passkey, another authenticator remains | Can authenticate with the remaining method | Authenticate appropriately before removing or replacing the lost factor |
| Lost all factors, only email remains | Only proved mailbox access | Evaluate whether grounds are sufficient for this account type; may need another verification path |
| Replace factor for privileged account | High potential damage | Consider stronger evidence, separation-of-duties review, and post-recovery restrictions |
| Multiple attempts and anomaly signals | Evidence insufficient or contradictory | Rate-limit, gather more grounds, or route to review |

### Mandatory Conditions Differ from Risk Signals

They should be represented separately:

```text
Allowed to complete =
  mandatory evidence satisfies requirements
  AND action is within approved scope
  AND permission is still valid
  AND account state permits
  AND risk controls are satisfied
```

A familiar IP or previously seen device may reduce the need for additional checks per policy, but does not replace mandatory evidence merely because a composite score looks good.

When a risk evaluation service is unavailable, pre-designed fallback behavior is required. Do not automatically waive protective conditions; route to a restricted flow or wait for review if policy allows.

### Waiting Periods Are Useful When They Have a Clear Purpose

A waiting period can create an opportunity to send notifications, detect anomalies, and intervene before changing sensitive factors. It is more effective when notifications reach a still-trustworthy channel and there is a genuine incident-response path.

Waiting long does not itself create extra evidence. If the adversary controls both the mailbox and contact channels, waiting does not solve the fundamental problem. Waiting duration must tie to impact, detection capability, and user recovery needs, rather than being applied arbitrarily to every request.

An objection or cancellation request is also an input to evaluate. Do not assume the party clicking "this wasn't me" is always the account holder, especially when that session or channel may be compromised. The intervention path must not become a way to lock a victim indefinitely via unauthenticated requests.

## 10. The Commit Point Must Defend Against Concurrent Changes

Between verification and completion, many events can occur: the account holder changes email, replaces MFA, cancels the request, or completes another recovery transaction. Correct checks at the start of the flow do not guarantee the decision remains valid at the end.

One approach is storing the account's security version at evaluation time and re-checking it at commit. Every relevant security change increments that version. The security version detects when an old decision may no longer fit; it does not necessarily have to be the same data field used to invalidate sessions.

The pseudocode below illustrates password reset in a system managing credentials and recovery state in the same database:

```text
# Outside transaction: validate input shape, password policy,
# and compute password_hash using an approved password hashing algorithm.

begin database transaction
    lock account row
    lock recovery_transaction row
    # All related write paths must follow the same defined lock order.

    assert recovery.account_id == account.id
    assert recovery.state == AUTHORIZED
    assert recovery.action == RESET_PASSWORD
    assert server_now < recovery.expires_at
    assert server_now < recovery.authorization_expires_at
    assert continuation_secret_is_valid(recovery, supplied_secret)
    assert recovery.account_security_version == account.security_version
    assert current_policy_still_allows_this_change(recovery, account)

    account.password_hash = prepared_password_hash
    account.security_version += 1

    apply_session_policy_for_this_recovery(account)
    recovery.state = COMMITTED
    recovery.completed_at = server_now
    invalidate_other_recovery_permissions_for_account(account)

    append_audit_event_without_secrets()
    enqueue_notification_in_outbox()
commit database transaction

# Return success only after commit succeeds.
# Worker sends notifications from outbox and retries on transient errors.
```

The `assert` statements are conditions checked and enforced on the server side, not instructions to trust values sent by the browser. Secrets provided by the browser must be compared using appropriate security mechanisms; the effective action field is the one stored by the server.

Four points require attention:

- **Two different transactions can also compete.** Locking only individual recovery records is insufficient. Changes on the same account must be serialized or use an equivalent atomic version-checking mechanism.
- **Do not cancel a valid request merely because a new unverified request arrives.** If the system invalidates every token the instant someone enters an email, an adversary can continuously block the account holder from completing recovery. Request replacement policy must weigh trust levels and abuse prevention.
- **Sending email does not belong inside the data transaction.** An outbox stores the intent to send alongside the commit, enabling retries when the email service fails. Notification failure should not cause the system to report that the password has not changed when it actually has.
- **Distributed systems require dedicated design.** If credentials live at another identity provider, a local transaction does not make network calls atomic. Durable intermediate states, safely retryable operations, and outcome reconciliation are needed before reporting completion.

For retried requests after a lost response, the server can return the completed result for the same context authorized to track the transaction, without performing the change a second time. An idempotency key does not itself grant recovery permission and does not replace verifying continuation permission.

## 11. Sessions Are Part of the Recovery Outcome

Session policy must answer: if a device was lost or a session was stolen, can that entity still access the account after recovery?

| Case | What Needs to Be Decided |
| --- | --- |
| User only forgot password | Revoke all sessions or choose another scope per service policy? |
| Device holding authenticator was lost | Which sessions and credentials on that device must be invalidated? |
| Signs of account compromise exist | How broadly to revoke, including which refresh tokens and related permissions? |
| User still has a valid authentication method | Can that method be used to recover while maintaining appropriate authentication requirements? |

Changing a password does not automatically invalidate all issued access tokens. For self-contained tokens, define how revocation or session version is checked, remaining lifetime, and where checks are enforced. If the system relies solely on token expiration, understand clearly the window during which old access remains valid.

In multi-service systems, specify revocation-state propagation latency. For sensitive operations, checking the latest security state rather than trusting stale caches may be required. Do not promise "immediate global logout" if the architecture does not actually guarantee it.

If using a session counter or revocation timestamp, every relevant token-acceptance point must enforce that rule. Incrementing a database field without anything checking it does not achieve actual revocation.

After recovery, permission to change factors or perform subsequent sensitive operations must still be evaluated under current assurance level. A limited recovery session should not silently become a session with full authority to withdraw funds or administer an organization.

## 12. Preventing Abuse Without Creating Ways to Lock Out Victims

Recovery flows typically accept requests from unauthenticated users. They must protect account information, system resources, and the account holder's ability to recover.

### Avoid Disclosing Account Existence

Initiation responses can use a neutral message, such as: "If the information matches an eligible account, the system will send next instructions." Do not return a list of registered factors to an unverified requester.

Examine HTTP status codes, response shapes, resend behavior, and observable timing differences. Adding a fixed sleep does not by itself resolve all disclosure channels; asynchronous processing and consistent response paths must be designed together.

### Limit Across Multiple Resource Dimensions

Apply controls across appropriate dimensions: target account, request source, transaction, code attempts, and overall service traffic. Limiting solely by IP can miss distributed attacks and impact users sharing a network.

Avoid letting multiple wrong external entries permanently lock the account or automatically revoke all active sessions. An abused challenge or transaction can be invalidated while preserving another controlled recovery path for legitimate users.

CAPTCHA, if used, is an automation-reduction layer; it does not verify account ownership. Similarly, a support agent receiving a phone call is not sufficient evidence to replace authentication factors.

### Keep the Same Boundaries During Manual Handling

Support staff need procedures specifying accepted evidence types, action scopes, approval authority, and logs. If support has an unconstrained "bypass all" button, a well-protected automated flow can still be bypassed via social persuasion.

For sensitive cases, separate the person evaluating evidence from the person approving the change. Manual decisions must also be bound by the system to a specific transaction, action, and expiration, and then re-checked at commit time.

Do not ask users to paste passwords, active OTPs, or recovery codes into support chats. Collect just enough verification data per procedure, and restrict access and retention periods for sensitive data.

## 13. Notifications and Logs Aid Detection and Investigation

Notifications should distinguish events: request initiated, sensitive change pending, and change completed. Send notifications to channels registered prior to the change per appropriate policy; a new address just supplied by the requester does not automatically become a trusted alert channel.

Content should explain the event type, timestamp, and remediation path if the recipient did not initiate the request. Do not put recovery tokens into alert notifications or duplicate secrets across multiple channels. Incident-response paths must work even when the user cannot sign in.

Investigative logs should suffice to reconstruct decisions without storing secrets:

```text
event_type: recovery.committed
transaction_id: rec_illustrative_42
account_ref: internal_account_reference
action: RESET_PASSWORD
policy_version: illustrative_policy_v3
evidence_refs: [verified_evidence_reference]
decision_reason_code: REQUIRED_EVIDENCE_SATISFIED
session_policy: REVOKE_EXISTING_SESSIONS
occurred_at: server_timestamp
```

The field names and values above are illustrative only. Do not log tokens, OTPs, new passwords, session cookies, or full URLs containing secrets. Device details, network info, and personal verification data also require appropriate access controls and retention periods.

Useful metrics include completion rate, expiration rate, wait time, blocked attempt counts, and post-recovery takeover incidents. A high completion rate alone is insufficient to conclude safety; a high rejection rate also does not prove good controls.

## 14. End-to-End Example: Losing Both Password and TOTP Device

Suppose Mai has an account managing payments for a team. The account uses a password, a TOTP app, and a verified email. Mai loses her phone, does not remember her password, yet still has access to her email. At the same time, an attacker may have obtained Mai's mailbox password.

### A Flow Vulnerable to Takeover

1. Requester receives a link via email.
2. The link allows setting a new password.
3. After setting the password, the system creates a full login session.
4. That session allows removing TOTP, changing email, and adding a passkey without requiring further evidence.
5. Old sessions and refresh tokens remain intact.

Here, the system turned email access into permission to replace every layer of protection. Even though step 1 technically used an expiring single-use token, the permission chain is disproportionate to the account's impact.

### Evaluating as a Transaction

First, the server determines the action: resetting the password or also replacing the TOTP factor. The email link only proves mailbox control within the defined scope. If permitted to reset the password from that evidence, completing this step still does not automatically remove TOTP or create a full-privilege session.

To replace TOTP, the service evaluates additional evidence per the account type's policy. If Mai still has a registered recovery code, the system can verify it via a pre-designed path. If not, another verification path approved for the service is needed; do not assume asking date of birth or a few profile questions is enough.

If policy requires review and a waiting period, the decision only permits replacing TOTP within an expiring transaction. The system sends alerts to appropriate pre-existing channels, provides an incident-handling path, and re-checks account state before completion.

When writing the change, the server applies session policy suitable for device loss and suspected intrusion, consumes the recovery permission, invalidates related old recovery permissions, and records notification events. The user continues signing in under the validly established new mechanism.

The decisive point is not "was the email received?", but **whether existing evidence authorizes this change on this account**. If grounds are insufficient, the system must leave the state incomplete and provide a clear path forward, rather than lowering requirements just to finish the flow.

## 15. Design Flaws to Recognize

| Flaw | Why It Is Dangerous | Principle to Fix |
| --- | --- | --- |
| Password reset automatically removes MFA | A weak channel can replace all protection mechanisms | Separate scope and conditions for each action |
| Trusting `account_id` or `action` from client after verification | Can switch permission to another account or operation | Use server-stored bindings |
| Signed token means no state needed | Signatures do not inherently prevent reuse or ensure revocation | Maintain replay controls, expiration, and transaction state |
| Reading `used = false` then writing in two separate ops | Two requests can both complete | Use atomic state transitions alongside credential updates |
| Checking conditions only when opening the link | Decision can become stale before writing the change | Re-check at the commit point |
| New request always cancels all old requests | Adversary can block victim's recovery by sending continuously | Design request replacement alongside abuse controls |
| Changing password but ignoring sessions | Someone holding a session can continue accessing | Have revocation policy enforced at token-acceptance points |
| Adding multiple steps through the same mailbox | Creates no additional independent evidence | Evaluate dependencies among pieces of evidence |
| Manual approval without scope and expiration | Old decisions can be reused or expanded in scope | Bind approvals to the transaction and verify at completion |

## 16. Self-Check Exercises

### Scenario 1: What Is Email Sufficient For?

An account uses a password and passkey. The "forgot password" flow sends an email link, then automatically deletes all passkeys so the user "won't get stuck." Identify which permissions were granted beyond the evidence and separate the actions again.

**Reference Hint:** resetting a password and deleting passkeys are two different changes. If policy allows email to assist setting a new password, that does not prove email is sufficient grounds to delete other factors. The flow must keep its scope and maintain a separate path for lost factors.

### Scenario 2: Two Requests Completing Simultaneously

Two tabs submit different new passwords from the same transaction. Both see an unused token. Point out the condition that must be checked within one atomic operation and the expected outcome.

**Reference Hint:** only one transition from authorized-to-complete to completed may succeed. Changing the password, consuming the permission, and updating security state must be consistent. The remaining request must not overwrite the password afterward; the response must handle the already-completed case without granting additional permissions.

### Scenario 3: Account Changes While Waiting

A TOTP replacement request was approved. Before the requester finishes, the account holder changes the contact channel and reports a lost device via support. Should the system rely solely on the initial approval decision?

**Reference Hint:** no. This is a security-context change that must be detected via versioning or an equivalent mechanism. The old request must be cancelled or re-evaluated per policy. The incident report must also be verified via proper procedure, not by automatically trusting any call.

## 17. Questions to Answer Before Considering the Design Complete

- Which actions are allowed at each step, and which require separate evidence?
- What does each piece of evidence prove, how long does it remain valid, and which channel does it depend on?
- How is recovery permission bound to the account, transaction, action, and state?
- Can two concurrent requests or two different transactions on the same account produce two changes?
- Do security changes occurring during a waiting period invalidate old decisions?
- After completion, how are sessions, refresh tokens, related credentials, and old recovery requests handled?
- If sending notifications or calling an identity provider fails, how does the system determine actual outcome and retry?
- Do legitimate users have a path forward when losing a factor, while adversaries cannot use unverified requests to lock them out?

A trustworthy recovery design must connect evidence to specific change permissions, maintain bindings all the way to commit, and handle subsequent access state. Tokens, confirmation screens, and emails are only meaningful when they enforce those boundaries together.
