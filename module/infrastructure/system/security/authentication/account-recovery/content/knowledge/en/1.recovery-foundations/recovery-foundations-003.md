# Recovery versus Authorization: Account Recovery and Authorization Boundaries

In the **Recovery Foundations** chapter, a foundational principle is: **permission to recover an authentication factor does not automatically become permission to perform every action of the account**. If a system treats clicking a password reset link as sufficient to transfer funds, change administrators, or disable all layers of protection, the recovery flow has become a bypass for account takeover.

This lesson falls within `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`: designing secure recovery when users lose a password, MFA, a passkey, or an authentication device. The focus is on distinguishing evidence obtained during recovery from the permissions the system is allowed to grant afterward.

After this lesson, you will be able to:

- Distinguish authentication, authorization, and account recovery.
- Correctly identify the subject, operation, and scope of a recovery permission.
- Design single-use tokens without turning them into full-privilege login sessions.
- Control sessions, MFA, and sensitive actions after recovery.
- Recognize authorization flaws commonly found in recovery APIs and customer support tools.

## 1. Three Different System Questions

### Authentication: Who Is Making the Request?

**Authentication** checks whether the requester proves control over an accepted identity or authentication factor. Examples: signing in with a password, proving possession of a passkey's private key, or providing a code from an MFA device.

The authentication result binds a principal to a specific context: which factors were used, when, and which restrictions apply. A valid cookie does not mean the user just completed MFA; nor does it mean the current device still belongs under the account holder's control.

### Authorization: What Is This Principal Allowed to Do in the Current Context?

**Authorization** decides whether a specific request is permitted to execute. The decision typically depends on the principal, resource, operation, ownership relationship, tenant, account state, and authentication context.

For example, a signed-in user may be allowed to read their own profile but not someone else's. An administrator of organization A does not thereby administer organization B. Someone authorized to transfer funds may still need to re-authenticate before a sensitive transaction.

### Recovery: Can Access to This Account Be Re-Established?

**Account recovery** handles cases where a user can no longer use one or more normal authentication methods. The system must evaluate alternative evidence to decide whether to permit repairing the access path.

Recovery typically leads to operations such as resetting a password, replacing a lost authenticator, enrolling a new passkey, or resetting MFA. Each operation has a different impact level, so each needs a separate authorization decision within the recovery domain.

| Concept | Question to Answer | Example Result | Must Not Be Implicitly Inferred |
|---|---|---|---|
| Authentication | What did the requester prove? | Proved possession of a registered passkey | Has permission to access every resource |
| Authorization | Is this operation allowed on this resource? | Allowed to edit own account's billing address | Allowed to skip re-authentication at all times |
| Recovery | Is there sufficient evidence to repair this access path? | Allowed to reset password for an identified account | Completed MFA or allowed to change roles |

Recovery does not sit outside the authorization system. It is a special operational domain with its own authorization policy because the user may not be able to sign in via normal means.

## 2. Distinguishing Requester, Target Account, and Evidence

In a recovery request, clearly separate the following entities:

- **Requester:** the party submitting the current request; may be unauthenticated or may be an attacker.
- **Target account:** the account whose authentication method needs recovery.
- **Evidence:** data helping evaluate the request, such as a token sent to a registered channel, a recovery code, or confirmation via a support process.
- **Recovery permission:** a limited permission granted by the server after accepting evidence.
- **Business permissions:** permissions to read data, administer, process payments, or perform other application functions.

An email address entered by a requester is merely lookup information. It is not yet evidence of account control. When the system sends a link to the registered address and the link is used, the direct evidence is that the operator holds the token delivered via that channel. This is not enough to establish with certainty that they are the real-world account holder.

This distinction matters when an email has been compromised, a mailbox is shared, mail is forwarded, or a token is leaked. The system must limit conclusions strictly to the evidence obtained.

### Example: Regular User and Support Agent

Lan loses her phone and cannot use MFA. Lan requests account recovery support. The support agent is a principal signed in to an internal tool; Lan's account is the target account.

An agent having permission to view support tickets does not mean they are allowed to disable Lan's MFA. Ticket-viewing permission, evidence-collection permission, and authenticator-replacement approval permission must be checked separately. For high-privilege accounts, the process may require a second approver independent of the agent handling the ticket.

If the agent sends a recovery token to Lan, that token must also not carry permissions to access the agent's internal tools. It only represents the approved recovery operation on the exact target account.

## 3. Two Authorization Decisions Must Be Kept Separate

A useful conceptual model is:

```text
Recovery decision = RecoveryPolicy(
    target account,
    requested recovery operation,
    verified evidence,
    account state,
    context and risk
)

Business decision = BusinessPolicy(
    current session principal,
    operation and resource,
    existing permissions,
    tenant and ownership,
    authentication level and post-recovery restrictions
)
```

This is a separation-of-responsibilities model, not a scoring formula to use directly in production. Policy must specify which evidence suits each operation and the consequences of wrongful acceptance.

A password reset request can be accepted while a money transfer request remains rejected due to unmet MFA or being in a post-recovery restriction period. Those two outcomes are completely consistent.

```mermaid
flowchart TD
    A[Recovery request] --> B[Look up account and verify evidence]
    B --> C{Policy allows recovery operation?}
    C -->|No| D[Reject or require stronger evidence]
    C -->|Yes| E[Grant limited recovery permission]
    E --> F[Execute only the allowed change]
    F --> G[Sign in or create session per policy]
    G --> H{Check authorization for each business request}
    H -->|Pass| I[Allow specific operation]
    H -->|Fail| J[Reject or require additional authentication]
```

One cannot force every recovery flow to already have a full login session: that would create a loop because the user has lost their login method. Instead, recovery endpoints have specialized checks for the corresponding evidence and operation. An exception to normal login requirements must not become an exception to all authorization checks.

## 4. Recovery Permission Is a Narrowly Scoped Capability

After accepting evidence, the system can create a **recovery grant**—that is, a limited recovery permission record. This is a design pattern name, not a requirement to use a specific token format.

A grant should clearly describe:

| Attribute | Meaning |
|---|---|
| Target account | Internal identifier determined and bound by the server |
| Operation | For example `password.reset`, `mfa.replace`, or `passkey.enroll` |
| Purpose and usage venue | Only the corresponding recovery flow or endpoint is accepted |
| Expiration | Time after which the grant is no longer valid, checked using server time |
| Usage state | Unused, used, or revoked |
| Binding context | Recovery case, tenant if applicable, and security state version |
| Approval basis | Evidence type and policy decision, for verification and auditing |

The token handed to the user can be a random string carrying no business meaning. The server keeps the grant record and stores only the hash of the token when appropriate for the model. The token must be generated with a cryptographic random generator, have sufficient entropy, be unpredictable, expire, and be single-use.

Using a signed token does not itself solve the single-use requirement. If replay protection and early revocation are needed, the system still needs a way to manage usage state or an equivalent mechanism.

### Binding Account and Operation on the Server Side

Suppose an API receives a request:

```json
{
  "recoveryToken": "<opaque-secret>",
  "newPassword": "<new-password>"
}
```

The server looks up the token to obtain the target account and confirms the grant allows `password.reset`. The client must not be permitted to change the target account by adding `userId`, changing tenant, or injecting `role` into the payload.

If the API still includes an account identifier in the path, that identifier must match the grant. Omitting the identifier from the payload removes one source of confusion, but does not replace server-side authorization checks.

A password reset token is invalid for an MFA-disabling endpoint, even when both endpoints belong to the same service. Sharing a token-parsing mechanism must not drop purpose verification.

### What a Password Reset Grant Must Not Automatically Confer

- Admin roles, permissions of another tenant, or access to resources not belonging to the account.
- An "MFA completed" state.
- Permission to change the recovery email to an arbitrary address.
- Permission to add or delete arbitrary authenticators or create API keys.
- Permission to reopen an account suspended by an administrative decision.

A temporary lockout from wrong password attempts and an administrative suspension are two different states. A recovery flow may handle the first state according to policy, but must not implicitly clear the second state.

## 5. Which Evidence Fits Which Operation?

No single type of recovery evidence is always sufficient for every account and every change. Account authority, remaining factors, independence between channels, and the likelihood that an evidence channel is compromised must be considered.

| Evidence or Situation | What It Can Support Evaluating | Limitations to Recognize |
|---|---|---|
| Token via registered email | Possession of a token sent through that email channel | Email may be compromised; does not implicitly prove MFA |
| Pre-issued recovery code | Possession of a backup secret | Code may be copied; must be single-use and protected at rest |
| Another passkey still usable | Control of a registered authenticator | Must verify per protocol and policy; do not bypass authorization for sensitive changes |
| Active session | Existence of a valid session per the system | Session may be stolen or authenticated long ago |
| Personal info like date of birth | Supplementary data for a ticket | May be public or leaked; should not be the sole decisive evidence |
| Vetted support ticket | Outcome of a specific verification process | Quality depends on the process, approver, and anti-spoofing capability |

Two steps sharing a single point of control do not necessarily create two independent pieces of evidence. For example, sending two links to the same mailbox does not eliminate the risk that the mailbox is compromised. Similarly, asking personal questions and then sending an email does not ensure a trust level equivalent to a still-secure authenticator.

### Password, MFA, Passkey, and Device Have Different Consequences

Resetting a password changes a secret used for sign-in. Replacing MFA can remove the protection layer preventing someone who knows the password from accessing the account. Enrolling a new passkey can hand a long-term sign-in credential to whoever holds the new private key.

Therefore, the system should not use a single "email verified" decision to permit all three changes simultaneously. Stronger evidence, additional checks, or an approval workflow may be needed for replacing MFA and enrolling passkeys after losing all authenticators.

Passkey recovery typically means permitting enrollment of a new passkey through the system's process, not deriving or reconstructing the lost private key. If another passkey remains active or a provider synced the passkey to another device, the user may still have a sign-in path; the system should check that possibility before applying the all-factors-lost workflow.

Unmarking a "trusted device" also does not mean all sessions on that device have been revoked. Device state, credential state, and session state may be managed by different mechanisms.

## 6. Designing a Recovery Lifecycle with Clear Boundaries

A flow can use the following conceptual states:

```text
REQUESTED -> EVIDENCE_PENDING -> APPROVED -> APPLIED
                     |              |
                     v              v
                 REJECTED      EXPIRED / REVOKED
```

In a simple system, it is not necessary to store all of these states in separate tables. What must be preserved is the meaning of each step and the transition conditions.

### Step 1: Accepting Requests Without Disclosing Accounts

The recovery initiation endpoint usually has no signed-in user. Account enumeration must be mitigated with an appropriate response, such as "If a matching account exists, instructions will be sent to the registered channel."

Using the same message alone is not enough if HTTP status codes, processing times, or side-channel responses expose clear differences. At the same time, rate limiting across multiple signals is needed to reduce guessing and harassment emails. An arbitrary request source must not be allowed to permanently lock a victim's account.

The channel receiving the token must come from the account's verified configuration, not from a new address the requester just submitted.

### Step 2: Verifying Evidence and Issuing a Properly Scoped Grant

The server checks evidence, expiration, purpose, account state, and risk policy. Insufficient evidence can lead to requiring additional steps or routing to an appropriate support process; it should not be handled by silently lowering verification requirements.

Do not put secret tokens into logs, telemetry, or audit content. Browser-based links must be designed to limit leakage via referrers, third-party resources, and navigation history. Serve only over protected connections.

### Step 3: Applying the Change and Consuming the Permission Atomically

When executing the change, the server must re-verify the grant and consume the grant within the same transaction or an equivalent guarantee mechanism. Two concurrent requests must not both succeed using the same recovery permission.

Reading a valid token and then updating the password in a separate transaction can create a race window: both requests see the "unused" state. A `used` flag is only meaningful if checking and flipping the flag are synchronized with the credential change.

For simple flows, a common design is marking the token used only when the credential change succeeds. If the system exchanges the token for a recovery session in an earlier step, the exchange must be one-time, and the recovery session must also retain the limits on account, operation, expiration, and usage count.

Do not use a `GET` request opening a link to directly reset a password or disable MFA. Email link scanners may visit the URL before the user does. State-changing operations need an intentional submission step properly protected; if cookie-based, CSRF must be considered.

### Step 4: Controlling Post-Change Access

After successful application, the system invalidates recovery permissions that are no longer appropriate, handles old sessions, and sends notifications to established channels per policy. Notifications help detect incidents; they do not replace pre-change verification.

Re-authentication may be required or a restricted session established depending on the recovery type. If MFA is retained, subsequent sign-ins must still satisfy MFA. Do not automatically mark MFA as satisfied merely because the password was just reset.

## 7. Password Reset API Design Example

The following example illustrates an account with a separate password and MFA. Policy permits using an email token to change the password; replacing MFA is a different flow. The example is not a complete production library.

A grant record might include:

```text
RecoveryGrant:
  token_hash
  subject_id
  tenant_id
  operation = password.reset
  expires_at
  used_at
  revoked_at
  recovery_version_at_issue
```

Here, `recovery_version_at_issue` binds the token to the account's recovery state at issuance time. On each relevant security change, the system increments the version so old grants can no longer be used according to chosen policy.

The pseudocode below uses a server-side record and transaction locking:

```text
complete_password_reset(request):
    validate_request_shape_and_size(request)
    enforce_abuse_limits(request.context)
    validate_new_password_against_policy(request.new_password)

    token_hash = digest_high_entropy_token(request.recovery_token)
    new_password_hash = password_hasher.hash(request.new_password)

    transaction:
        grant = lock_grant_by_hash(token_hash)
        require grant exists
        require grant.operation == "password.reset"
        require grant.used_at is null
        require grant.revoked_at is null

        account = lock_account(grant.subject_id, grant.tenant_id)
        require account exists
        require account_policy_allows_password_recovery(account)
        require grant.recovery_version_at_issue == account.recovery_version
        require grant.expires_at > server_time_now()

        account.password_hash = new_password_hash
        account.recovery_version += 1
        account.session_version += 1
        grant.used_at = server_time_now()

        revoke_refresh_sessions_for(account.id, account.tenant_id)
        append_security_event_without_secrets(
            account.id, grant.id, "password_reset_completed"
        )
        enqueue_security_notification(account.id)
    commit

    return password_reset_completed_with_login_required
```

`digest_high_entropy_token` and `password_hasher` serve two different kinds of secrets. Human-chosen passwords require a proper password hashing algorithm with cost parameters; they must not be replaced by a fast hash simply because the example uses a digest to look up a random token.

When implementing, the system must establish a consistent lock order, handle transaction conflicts, and bound hashing costs to avoid overload. Error responses for invalid, expired, or used tokens should be designed so as not to leak unnecessary sensitive information.

Notable properties of the example:

1. Target account and tenant come from the stored grant, not from client input.
2. Only the `password.reset` operation is accepted.
3. Expiration and usage state are checked when applying the change, under synchronization.
4. Password change, grant consumption, and security state updates occur within one transaction.
5. Roles are not overwritten, MFA is not disabled, and a full-privilege session is not created from a recovery token.
6. Notifications are placed in a durable queue within the transaction; actual delivery can happen after commit to avoid losing events.

The `session_version` variable only enforces revocation if components accepting sessions actually check it. A self-contained access token for which resource services only check signature and expiration will not automatically become invalid just because a database version changed.

If sessions or refresh tokens reside in another system, a local transaction cannot cover the entire revocation task. Coordination mechanisms such as durable events, version checks at authorization enforcement points, and clear failure handling are needed. Do not claim immediate system-wide revocation when the architecture does not guarantee it.

## 8. Post-Recovery Sessions Must Reflect Actual Trust Level

Successful recovery alters security state, but cannot eliminate all uncertainty about who is operating. The system must clearly decide which sessions remain and what new sessions are allowed to do.

### Distinguishing Session Types

| Type | Purpose | Necessary Limits |
|---|---|---|
| Recovery session | Continue a recovery ticket or operation | Can only call permitted recovery APIs |
| Restricted post-recovery session | Allow the user to finish signing in or re-establish protection | Block actions lacking conditions; retain recovery-origin metadata |
| Normal usage session | Access functionality under active policy | Still check permissions, tenant, resource, and re-authentication requirements |

Do not convert a recovery grant into a normal access token merely by renaming the token type. If choosing automatic sign-in after recovery, the system must still make a distinct decision about the created session, authentication level, and access scope.

A policy might allow viewing security settings after additional verification, while temporarily blocking changing recovery channels, exporting all data, creating access keys, or changing administrators. Restrictions must be enforced on the server. Hiding buttons on the UI does not prevent a client from calling APIs directly.

### What to Revoke and When?

- **Grants and recovery codes:** mark used codes; invalidate related grants when security state renders them untrustworthy.
- **Refresh sessions:** revoke within the chosen policy scope, especially when account takeover is suspected.
- **Access sessions:** verify actual invalidation mechanisms, including server-side sessions or self-contained tokens.
- **Lost authenticators:** handle separately within the flow permitted to replace or revoke that factor.
- **Device trust flags:** review when a device is lost or trust level changes.

Not every product chooses the same revocation policy. What is mandatory by design is clearly specifying the scope, effective timing, and remaining access during any transition window.

A waiting period before sensitive actions can reduce an attacker's ability to alter every setting immediately after recovery. However, the passage of time is not authentication evidence. If a required authenticator is still missing, waiting out a timer does not automatically satisfy that requirement.

## 9. Flaws That Turn Recovery into a Privilege Bypass

| Design Flaw | Consequence Scenario | How to Keep the Boundary |
|---|---|---|
| Valid token accepts arbitrary `userId` | Using one's own token to change someone else's password | Bind account via server data and verify every related identifier |
| Not checking token purpose | Password reset token used to delete MFA | Check operation and usage venue at each endpoint |
| Treating "email verified" as "MFA satisfied" | Mailbox compromiser bypasses MFA layer | Record exact evidence type and require appropriate factors |
| Reusing tokens or having race conditions | Attacker replays token after account holder | Consume atomically, expire, and invalidate on state changes |
| Restricting only in the UI | Calling API directly to perform hidden actions | Enforce authorization and restrictions on the server |
| Support staff have an uncontrolled disable-protection button | Social engineering staff or abusing internal privileges | Separate permissions, log audit trails, require independent approval when needed |
| Ignoring tenant in support tools | Accidentally recovering an account with the same email in another organization | Explicitly specify account and tenant in tickets, grants, and authorization decisions |
| Still trusting old sessions after an incident | Thief holding a session continues accessing | Revoke via mechanisms enforced at session acceptance points |

A flaw can take the form of a **confused deputy**: a high-privilege service or employee is steered by a requester to act on another account. The requester only has permission to start a ticket, yet the system uses internal privileges to perform an operation that ticket was not authorized for.

The way to prevent this is checking the relationship between evidence, ticket, target account, and operation right before executing the change. The fact that an endpoint runs under a service account able to update all users is no reason to skip this binding check.

## 10. Real-World Scenario: Lost Phone but Still Has Email

Mai uses a password and an MFA app on her phone for a store administrator account. Her phone is lost, Mai still has access to her registered email, but has no sufficiently trusted login session on another device.

A flawed design lets Mai click an email link, reset her password, automatically disable MFA, and then sign in with her existing admin role. Someone who compromises the mailbox can execute that exact sequence. The risk is not that the admin role was escalated; even obtaining all of Mai's existing privileges using weaker evidence is already a recovery policy failure.

A design that separates decisions handles it as follows:

1. Check whether Mai still has a recovery code, another passkey, or an accepted authenticator.
2. If policy permits, the email token only grants permission to reset the password. The account still requires MFA.
3. When Mai needs to replace MFA, open a separate flow with evidence and approval commensurate with an admin account. Do not mark MFA complete based on the password reset step.
4. Once approved, issue an expiring, single-use permission to replace the authenticator, bound to the exact account, tenant, and ticket.
5. Enroll the new factor, handle the lost factor, revoke sessions per policy, and send security notifications via appropriate channels.
6. Only grant a usage session once conditions are met; actions like changing store owner or creating API keys still go through authorization checks and corresponding authentication requirements.

If Mai has no sufficiently strong remaining evidence, the system may not yet permit completing recovery and must use the designed additional verification process. "The user needs urgent access" is not evidence that the requester is the account holder.

Analyzing this scenario requires looking at both sides: do not make the all-factors-lost flow easy to exploit, while simultaneously preparing recovery codes, backup authenticators, and support procedures in advance so legitimate users have a practical recovery path.

## 11. Design Self-Check

The following questions help inspect the boundary between recovery and authorization:

1. After each verification step, what exactly does the system conclude about the requester?
2. Which operation does the newly granted permission allow, on which account, in which tenant, and until when?
3. Can the client switch the target account, operation, role, or code-delivery channel using submitted data?
4. Is a password reset token accepted by another endpoint?
5. Can two concurrent requests using the same token both succeed?
6. When opening an email link, can a link scanner cause a security state change?
7. Does resetting a password inadvertently disable MFA, enroll an extra passkey, or create a full-privilege session?
8. After the change, where are old sessions actually revoked and which parts may still remain valid?
9. Which operations are support staff allowed to collect evidence for, approve, and apply?
10. Do admin accounts or high-impact accounts have a commensurate recovery policy?

### Short Exercise

**Prompt:** An API accepts `resetToken`, `targetUserId`, `newPassword`, `disableMfa`, and `role`. The server only checks that the token is unexpired, then updates all submitted fields and returns an access token.

**Suggested Analysis:**

- There is no guaranteed binding between the token and `targetUserId`, risking affecting the wrong account.
- `disableMfa` is a different operation from changing a password and requires separate authorization.
- `role` is a business authorization attribute, outside the scope of credential reset.
- Checking expiration alone does not ensure the token is single-use, for the right purpose, or unrevoked.
- The returned access token does not reflect missing authentication conditions and restrictions.

**Fix Direction:** The endpoint only accepts data necessary for changing the password, retrieves the account and operation from the server-side grant, verifies completely, and then atomically consumes the grant alongside the change. MFA, roles, and login sessions are handled by separate decisions with explicit policies.

## 12. Principles to Uphold

Account recovery is a process of re-granting the ability to prove identity under abnormal conditions. Recovery evidence should lead to a specific, expiring, and tightly controlled repair permission.

A properly bounded design always answers three questions: **what was proven, what is allowed to be repaired, and what may be accessed afterward**. When those three answers are stored and checked separately, the system can support users who lost a password, MFA, a passkey, or a device while maintaining necessary authorization controls.
