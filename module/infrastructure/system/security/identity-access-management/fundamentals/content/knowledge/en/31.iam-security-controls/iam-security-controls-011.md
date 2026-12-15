# Protect recovery flow

## 1. Account recovery is a path for re-granting control

A system can have strong passwords, MFA, and phishing-resistant methods yet still suffer account takeover via the "Forgot password" button. If the recovery process allows someone lacking sufficient proof to change passwords, remove MFA, or attach a new authenticator, the login protections are bypassed.

**Protect recovery flow** means securing the entire process of regaining access when a user loses or cannot use their current authentication method. The goal is to help the rightful subject recover their account while preventing others from exploiting the workflow to seize control.

Common scenarios include:

- Forgetting a password while still controlling another authentication method.
- Losing a phone, security key, or authenticator.
- Losing access to the registered email or phone number.
- Suspecting account compromise and needing to replace credentials.
- Requiring manual support because no valid self-service method remains.

Each case involves different evidence and risk levels. Never collapse all of them into a single action of "send a link via email and unlock the entire account".

## 2. Distinguishing recovery operations

| Operation | What changes | What must not be automatically inferred |
| --- | --- | --- |
| Password reset | Password-based login secret | The user is permitted to skip MFA |
| Single-factor recovery | Ability to use one authentication method | Allowed to add any method without checks |
| Changing recovery address | Where future evidence or notifications are sent | The new address proves ownership of the old account |
| Full account recovery | Ability to re-establish control per policy | Restores all prior business permissions automatically |
| Compromised account remediation | Credentials, sessions, and related changes | Changing the password suffices to cut off all attacker access |

A password reset token should permit only that exact purpose. If a user still must satisfy MFA to sign in, resetting the password does not automatically turn into an MFA-completed session.

Similarly, restoring sign-in access is not a process for re-granting previously revoked administrative roles. After recovery, resource access permissions must still be evaluated against current state.

## 3. Threat model of recovery flows

Abuse paths to account for include:

- Probing addresses or usernames to determine who is registered.
- Sending numerous recovery requests to harass or disrupt users.
- Guessing, stealing, replaying, or concurrently using recovery tokens.
- Compromising the mailbox or phone number used as the recovery path.
- Using a hijacked session to swap recovery channels or add an attacker's MFA.
- Persuading the helpdesk to bypass MFA using public info or time pressure.
- Exploiting links bound to the wrong account, wrong tenant, or wrong purpose.
- Leaving existing sessions, tokens, or authenticators active after the victim resets their password.

The process needs answers for both an attacker who knows nothing about the account and someone who controls partial victim information. Knowing an old password or reading one email is not always sufficient for every security change.

## 4. Designing the flow state by state

A self-service flow can be divided as follows:

```text
Recovery request
        |
        v
Intake and abuse controls
        |
        v
Deliver evidence via legitimately linked method
        |
        v
Verify evidence + account + purpose + validity
        |
        v
Permit only the bounded recovery action
        |
        v
Record change + consume evidence + handle related sessions
        |
        v
Notify, audit, and return to appropriate access flow
```

The "request submitted" state does not mean the sender is the account owner. Simply sending a recovery email should not automatically reset the password, wipe MFA, or terminate all active sessions; otherwise, outsiders could cause disruption merely by knowing an account address.

The "recovery token verified" state does not necessarily equal "full application session established". A short-lived recovery session can be issued permitting only the designated operation, followed by requiring policy-compliant sign-in once finished.

This prevents a token meant for a narrow operation from turning into full application access.

## 5. Receiving requests without disclosure or disruption

### 5.1. Responses that avoid unnecessary account confirmation

A generic message might say:

> If a matching eligible account exists, recovery instructions will be sent via the registered method.

Do not return names, account status, full addresses, or lists of MFA factors to any unverified caller. Response content, error codes, and noticeable timing differences must all be reviewed in anti-enumeration design.

Generic responses do not mean pretending delivery succeeded in all internal situations. The system still needs failure and processing observability for operations, without exposing sensitive details to unauthorized callers.

### 5.2. Multi-dimensional rate control

Limits can evaluate the account or request identifier, network source, and other abuse signals. Limiting by IP alone may fail against distributed sources while impacting multiple users sharing NAT.

Do not design account lockouts that are easily triggered solely by external recovery requests. Distinguish delivery throttling, evidence-attempt throttling, and actual account status.

When multiple requests occur, define token validity rules. You may keep only a bounded number of valid requests or use a recovery version to govern validity, while understanding the trade-off: invalidating old tokens on every new request can be abused to block users from completing recovery. Policy must balance limiting lingering evidence against practical recoverability.

## 6. Recovery tokens must be bounded capabilities

A recovery token is sensitive evidence: whoever controls it may be permitted to perform the corresponding operation. Tokens need sufficient randomness, generated via a cryptographic random number generator and unpredictable during their validity window.

A server-side record might contain:

```text
recoveryRequestId
tokenDigest
accountId
tenantOrIdentityScope
purpose = password-reset
issuedAt
expiresAt
consumedAt
recoveryVersion
```

This is an illustrative model. Fields must be interpreted alongside the system's identity source and account scope.

Critical constraints include:

- **Exact account:** a token issued for A must not modify B's password by altering a parameter.
- **Exact purpose:** an email-verification or password-reset token must not disable MFA or grant admin roles.
- **Bounded lifetime:** validity matched to sensitivity and delivery channel, never indefinite.
- **Single use:** once completed, the evidence must not allow repeating the change.
- **Invalidatable:** the system can revoke requests or invalidate related evidence when needed.
- **Protected at rest:** avoid storing or logging plaintext tokens unnecessarily; for sufficiently strong random tokens, store a digest or protected verification value per design.

Self-contained tokens are not inherently single-use merely because they carry a signature and expiration. Controlling prior usage or early revocation requires state or an equivalent enforcing mechanism.

Never send tokens to an arbitrary caller-supplied address instead of a legitimately linked channel. A new address proves only that the caller controls the new address after verification, not that they own the old account.

## 7. Protecting links and token usage

Recovery links should be constructed from a configured application origin or controlled source. Never read arbitrary `Host` headers, redirect parameters, or caller-sent URLs to decide where to embed tokens.

Example link structure:

```text
https://accounts.example/reset?token=<opaque-recovery-token>
```

This is an illustrative URL. Tokens in URLs can appear in browser history, monitoring systems, proxies, or elsewhere depending on configuration, so those leakage vectors must be controlled. The recovery page should not leak tokens to third-party assets or log raw sensitive URLs.

Also account for email scanners, link previewers, or browsers prefetching URLs before the user clicks. Never reset a password or consume evidence merely upon receiving a `GET` request to the link.

Executing the change requires an explicit confirmation step, appropriate request method, and server-side evidence verification. For session/cookie flows, also protect against request forgery and bind the operation to the right transaction; never assume the presence of a cookie means the user initiated the change.

If exchanging a token for a restricted recovery session, that session needs bounded lifetime and permissions. Recovery evidence or recovery sessions must not be accepted at unrelated business APIs.

## 8. Token consumption and credential updates must be consistent

A common bug is checking that a token is unused, updating the password, and only then marking it used in a separate step. Two concurrent requests can both pass the initial check.

An atomic mechanism or equivalent concurrency control is needed so only one valid operation completes. Pseudocode example:

```text
resetPassword(rawToken, newPassword):
    enforceRecoveryAttemptLimits()
    digest = recoveryTokenDigest(rawToken)
    request = recoveryRequests.findByDigest(digest)
    require request exists

    validateNewPasswordPolicy(newPassword)
    passwordHash = passwordHasher.hash(newPassword)

    transaction:
        current = recoveryRequests.lockAndReload(request.id)
        account = accounts.lockAndReload(current.accountId)

        require current.purpose == "password-reset"
        require current.consumedAt is null
        require current.expiresAt > trustedCurrentTime()
        require current.recoveryVersion == account.recoveryVersion
        require account.isEligibleForThisRecovery

        accounts.replacePasswordHash(account.id, passwordHash)
        recoveryRequests.markConsumed(current.id)
        accounts.advanceRecoveryVersion(account.id)
        securityActions.recordRequiredFollowUp(account.id)

    return RECOVERY_CHANGE_COMMITTED
```

This is pseudocode, not a complete implementation. Records must be scoped properly; run validation before resource-intensive work and re-check any mutable conditions at write time. `passwordHash` must be computed using an appropriate password-storage mechanism.

In the example, incrementing `recoveryVersion` invalidates older outstanding evidence. Another system might choose a different mechanism, provided clear rules govern outstanding requests after successful recovery.

If handling sessions or token revocation in external systems, a local database transaction does not automatically cover all of that. Persist follow-up work durably, retry on failure, and monitor status. Never report "all sessions revoked" merely because a revocation request was enqueued.

## 9. Protecting MFA recovery and recovery-channel changes

### 9.1. Avoid turning password reset into MFA removal

Someone who forgot their password yet retains another factor can follow a different flow from someone who lost all methods. Never automatically remove MFA just because password reset completed.

When a user reports losing an authenticator, verify via backup methods or a policy-compliant recovery workflow. Sending a single link to a compromised inbox and wiping all MFA allows attackers to bypass that protection layer via that exact path.

Single-use backup codes must be protected, tracked for consumption, and prevented from double-use on concurrent requests. If codes are exposed, there must be a way to invalidate and re-issue them through an appropriate flow.

### 9.2. Changing email or phone number is a security change

A signed-in session lacking sufficient level or freshness should not arbitrarily change recovery channels. Require re-authentication or appropriate additional evidence before linking a new channel.

Verifying a new email proves ability to receive mail at that address. It does not replace verifying that the requester is the subject authorized to modify the account.

Notifications via the old channel or an independent channel can help detect unauthorized changes. However, post-event notification is not pre-event authorization; the old channel may also be lost or compromised. If using cooling-off periods, temporary restrictions, or change cancellation, define clear rules and enforce validity.

### 9.3. Provide backups without opening arbitrary weak paths

Backup methods aid recovery when a device is lost, yet must be evaluated as real access paths. Overall protection can be governed by the easiest-to-abuse alternative path.

For privileged accounts, independent approvers, stricter verification, or temporary permission restrictions during recovery may be needed. Never let one person use two accounts of their own to create the appearance of independent approval.

## 10. Helpdesk, federated accounts, and workload identities

### 10.1. Assisted recovery via support

The helpdesk needs clear rules on permitted scope, required evidence, escalation triggers, and approvers. Urgency, senior titles, or knowing internal trivia do not replace proof of account ownership.

Do not rely on birth dates, public addresses, or a manager's name as sole proof. Verification must fit the relationship and data the organization actually manages, while collecting only necessary data.

Sensitive support actions must be attributed to the performing staff member. Support personnel do not need to know the user's new password or hold the user's MFA codes to complete the workflow.

### 10.2. SSO or federated accounts

If an application relies on an external identity provider, clarify who owns authentication methods and who holds recovery authority. An application should not create a new local password path just to bypass the identity provider's policies without an approved model.

Re-linking accounts after recovery must also preserve the exact identity and tenant. Matching emails or display names alone is insufficient to merge two subjects or transfer permissions across identity sources.

### 10.3. Workload identities

For services or pipelines, losing a secret typically leads to rotation, re-issuance, or revocation workflows grounded in workload identity and management infrastructure. Never use a personal mailbox or an individual employee's admin account as the default recovery path for all services.

Upon re-issuance, verify which workloads remain valid, where the old secret still works, and whether new permissions match only the required scope.

## 11. Actions after successful recovery

After a verified change, the system must enforce policies on remaining access rights. Scope may include:

- Local application sessions and related sessions at the identity system.
- Access tokens, refresh tokens, and other renewal mechanisms.
- Old authenticators, backup codes, and outstanding recovery requests.
- Keys or other credentials attached to the account during the suspected window.
- Recovery-channel, permission, or security setting changes needing review.

Compromised accounts require different handling from routine forgotten passwords. Do not assume all sessions should stay alive, nor assume changing a password automatically terminates them. Explicit policy and enforcement mechanisms are required.

In particular, unexpired self-contained tokens may keep being accepted by resources lacking state updates or additional revocation mechanisms. Verify actual blocking latency rather than only checking that the login page rejects the old password.

Completion notifications must give users enough information to recognize the change and report it if unauthorized. Never include new passwords or secret tokens in notifications.

## 12. Auditing and verification scenarios

Logs should trace from the recovery request to the executed change and follow-up tasks. Useful fields often include request ID, account and scope, purpose, evidence source, outcome, timestamp, support agent if any, and correlation ID.

Never log raw tokens, passwords, backup codes, or unnecessary sensitive verification data. Access to recovery evidence and logs must also be restricted.

| Scenario | What to confirm |
| --- | --- |
| Requests for existing vs. nonexistent accounts | Account details cannot be easily inferred from unintended responses |
| Sending many requests targeting one victim | Does not alter credentials or lock all sessions merely on request initiation |
| Swapping account ID or tenant paired with a token | Token affects only the bound account and scope |
| Using a token for the wrong purpose | Password-reset token cannot remove MFA or grant permissions |
| Expired or already-consumed token | No longer permits changes |
| Two concurrent requests using the same token | Only a single valid operation completes |
| Email scanner opens link before user | Does not alter account or consume token on GET alone |
| Client supplies arbitrary host or redirect | Token is never sent to caller-controlled addresses |
| Old session requests changing recovery channel | Required to meet proper security conditions |
| Someone who lost admin role recovers login | Does not automatically regain revoked roles |
| Session revocation in external system fails | Tracked state, retries, and verification; no false completion report |
| Caller pressures helpdesk without sufficient proof | Process is not bypassed due to social engineering |

Recovery flows are protected when every step holds its boundary: intake is not verification, tokens allow only the exact operation, changes are recorded consistently, and remaining access is handled with evidence. Recoverability must serve the account owner without becoming an easier route for someone else to take over that account.
