# Low risk recovery: account recovery at low risk

## 1. What does low risk mean?

Low risk recovery is the recovery branch for requests that have sufficient valid evidence, show no mandatory signs requiring elevated verification, and perform only a single permitted change. The goal is to help the account owner regain access with minimal required steps while still limiting opportunities for account takeover.

For example, Linh forgot her password but still holds her registered security key, still controls her verified recovery address, and has no account compromise alerts. The system can allow Linh to reset her password through a self-service flow. This does not mean Linh can remove MFA, change her recovery email, and register a new device in the same transaction.

Three concepts must be distinguished:

- **Request risk:** the likelihood that the request is being carried out by an attacker.
- **Evidence reliability:** what actually proves the requester has the right to recover.
- **Action impact:** which privileges or secrets will change if the request succeeds.

A request with few anomalies can still lack evidence. A valid piece of evidence also does not automatically permit every high-impact action. The "LOW" label must be bound to the specific account, transaction, and action.

NIST distinguishes fraud signals from authentication factors: signals like location or network can support a decision, but do not replace an authentication factor or automatically raise a transaction's assurance level. Thus, a familiar device and familiar IP only add context; they are insufficient to grant recovery permissions. [NIST SP 800-63B, Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b.html#aal)

## 2. Identify the action before classifying

In the account recovery module, users may lose a password, MFA, passkey, or an entire authentication device. These situations require separate policies because the remaining ability to prove control differs.

| Request | Remaining evidence in example | Applicable handling approach |
| --- | --- | --- |
| Forgot password | Registered backup security key and stable contact channel | Consider self-service branch for password reset only |
| Lost one passkey | Still has another passkey meeting authentication policy | Authenticate with the remaining passkey, then manage the lost method |
| Lost MFA app | Has a previously issued recovery code | Use MFA-recovery-specific policy; assess impact before granting permission |
| Lost all methods | Only remembers name, birth date, or public info | Route to additional verification workflow |
| Wants to change recovery email | Only controls the new email provided in the request | Insufficient basis to use the new email as recovery evidence |

The rows above are design examples, not rules that every account with the same set of evidence is approved. Administrative accounts, accounts with payment privileges, or organizational accounts may require higher assurance.

If the user can still log in using another valid method, the system should leverage the authentication method management workflow after re-authentication. There is no need to force every device-loss case through the full-access-loss recovery branch.

## 3. Conditions to enter the low-risk branch

The decision gate can be designed in three layers, applied in order.

### 3.1. Mandatory evidence conditions

The system predefines acceptable evidence types for each action. Evidence must be checked on the server, bound to the exact account, still valid, and not revoked.

For example, a security key assertion must be accepted by the system's verifier for the current transaction. The browser sending a `hasSecurityKey=true` field has no evidentiary value. Similarly, a string that looks like a recovery code is not a valid code until the server checks it and manages its usage.

Evidence created within the current request itself does not automatically become trusted history. An attacker can declare a new email and prove they control that email; this does not prove the new email belongs to the owner of the account being recovered.

### 3.2. Conditions for exclusion from the fast branch

In the illustrative policy, the following situations require switching branches:

- There is a report that an authentication method or the account is compromised.
- Recovery contact data recently changed or has an unverified pending change.
- Another recovery transaction is currently in progress for the same account.
- The requested action falls outside the approved self-service scope.
- Data needed for the decision is missing, or a service providing critical signals has errored.

"No alerts" differs from "did not receive alert data". The system needs to represent `KNOWN_CLEAR`, `ALERT`, and `UNKNOWN` states separately, rather than using a boolean that defaults to safe.

Switching branches does not necessarily mean rejecting the user. The system may request an independent piece of evidence, wait for data services to recover, or route to support per the appropriate policy.

### 3.3. Supporting signals

Only after mandatory conditions are satisfied does the system use contextual signals to evaluate anomaly levels.

| Signal | Supporting value | Limitations to understand |
| --- | --- | --- |
| Device that previously authenticated successfully | Shows continuity of usage environment | Cookies can be copied; machines can be shared or controlled |
| Commonly used network | Reduces some access location anomalies | Shared IPs, VPNs, and mobile networks create noisy signals |
| Previously verified recovery channel | Provides a contact path with history | Mailboxes or phone numbers can still be taken over |
| Few recent failed requests | Reduces signs of code brute-forcing in observation scope | Attacks can be distributed over time and infrastructure |
| Narrowly scoped action | Limits consequences if an error occurs | Password changes can still be sensitive actions |

Do not add points for multiple correlated signals as if they were independent pieces of evidence. Device cookies, browser sessions, and IP taken together from a compromised machine may all be controlled by a single attacker.

## 4. A bounded self-service flow

Consider an illustrative policy for a regular account:

- Only `RESET_PASSWORD` is supported in the fast branch.
- The user still has a registered authentication method meeting policy requirements.
- Notification channels and recovery data have no disputed changes.
- No signal forces routing to a suspected takeover handling workflow.
- After setting the password, the user logs in through the normal mechanism and continues to satisfy MFA if the account requires it.

~~~mermaid
flowchart TD
    A["Receive password reset request"] --> B["Create transaction and apply anti-abuse"]
    B --> C["Check evidence per policy"]
    C --> D{"Sufficient evidence?"}
    D -- "Not enough" --> E["Require additional verification"]
    D -- "Enough" --> F{"Any alert or unknown critical data?"}
    F -- "Yes" --> G["Switch branch and keep account protections"]
    F -- "No" --> H["Issue limited recovery grant"]
    H --> I["User confirms new password"]
    I --> J["Re-evaluate and apply atomic change"]
    J --> K["Revoke recovery grant, handle sessions, and notify"]
    K --> L["Log in per current policy"]
~~~

The outcome of the evaluation step is permission to continue a transaction, not yet a full login session. The UI should state the scope accurately: "You can reset your password" is clearer than "Identity has been fully verified".

If the user switches their request from password reset to MFA removal, the system must create a new decision for the new action. Do not reuse the low-risk label of the previous action.

## 5. Decision data must be bound to the transaction

A decision containing only `riskLevel=LOW` lacks the context for safe execution. The server needs to know who that decision is for, for what purpose, based on what evidence, and until when it remains valid.

Example internal structure:

~~~text
RecoveryDecision
  transactionId
  accountId
  action = RESET_PASSWORD
  result = ALLOW_RESTRICTED_RECOVERY
  policyVersion
  reasonCodes
  evidenceReferences
  evaluatedAt
  expiresAt
  accountSecurityVersion
~~~

`evidenceReferences` points to access-controlled verification results and does not contain raw tokens, recovery codes, or passwords. `accountSecurityVersion` is an illustrative mechanism to detect whether the account's security data has changed since the decision was made.

Reason codes may include `VALID_REGISTERED_AUTHENTICATOR`, `RECOVERY_CHANNEL_STABLE`, or `RECENT_RECOVERY_CHANGE`. Public responses do not need to disclose all of these codes, as they could help attackers infer operating conditions or account existence.

A risk score is also not a takeover probability if the system has not calibrated and evaluated it in a probabilistic sense. For example, `score=12` is only a value in an internal model; it should not be interpreted as "12% risk" without basis.

## 6. Tokens and limited recovery grants

OWASP recommends consistent responses for existing and non-existing accounts, rate-limiting automated requests, and protecting reset tokens with appropriate randomness, expiration, and single-use semantics. The low-risk branch still requires these foundational controls. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

In the illustrative design, a recovery token leads to a server-side record:

~~~text
RecoveryGrant
  grantId
  tokenDigest
  transactionId
  accountId
  allowedAction = RESET_PASSWORD
  expiresAt
  state = ISSUED | CONSUMED | REVOKED
  accountSecurityVersion
~~~

The raw token is a bearer secret carrying access rights; it must be protected in transit and kept out of logs or analytics data. For high-entropy random tokens, the server can look them up by digest or HMAC according to the chosen storage design. Short numeric codes require additional attempt limits because the search space is much smaller.

This grant only permits setting the password for the bound account. It does not permit:

- Re-selecting `accountId` via a browser-submitted parameter.
- Changing the recovery email or phone number.
- Disabling MFA or adding a new passkey.
- Reading account data, exporting data, or creating API keys.
- Extending the expiration automatically because the user reloads the page.

When using a cookie for a limited recovery session, separate its privilege scope from login sessions and apply appropriate state-changing request protections, such as CSRF protection. When using email links, opening the page should not automatically execute the password change: link scanners may visit the URL before the user does.

Expirations must be chosen based on the system's threat model and experience. "Token valid for 10 minutes" may be an illustrative value in a design, not a mandatory universal expiration for all systems.

## 7. Re-evaluate at the time of change

The initial decision may become invalid before the user clicks confirm. In the meantime, the user might report a lost device, the system might detect an intrusion, or recovery data might be modified from another session.

Below is pseudocode expressing processing order, not a complete implementation:

~~~text
completePasswordRecovery(rawToken, newPassword):
    validatePasswordPolicy(newPassword)
    preparedHash = passwordHasher.hash(newPassword)

    begin transaction
        grant = findGrantForUpdate(digest(rawToken))
        require grant exists
        require grant.state == ISSUED
        require currentTime < grant.expiresAt
        require grant.allowedAction == RESET_PASSWORD

        account = findAccountForUpdate(grant.accountId)
        require account.securityVersion == grant.accountSecurityVersion
        require account has no new blocking security event
        require required evidence remains valid

        set account.passwordHash = preparedHash
        increment account.securityVersion
        mark grant CONSUMED
        revoke other password-reset grants for account
        apply configured session invalidation
        append durable audit event
        append durable notification event
    commit transaction
~~~

Checks at completion must rely on server state. The browser must not self-declare `risk=LOW` and instruct the backend to skip verification.

Record locking or a conditional update helps prevent two concurrent requests from using the same recovery grant. The actual mechanism must suit the database; the goal is that only one change can consume the grant.

Password hashing can be performed before the short transaction, but the endpoint needs load limiting to avoid resource exhaustion. Do not place network email-sending tasks inside a lock-holding transaction. A durable outbox event can be written in the same transaction, then sent and retried externally.

If signal data resides outside the transactional database, appropriate freshness checks and change-detection mechanisms are required. A local version field does not automatically cover all events from external systems.

## 8. Post-recovery sessions

Password reset and session control are two parts of the same security outcome. If old sessions remain active with privileges, changing the password may not cut off another actor's access path.

The illustrative policy in this lesson chooses:

1. Complete the password change and invalidate remaining reset grants.
2. Revoke refresh tokens and sessions according to the defined scope.
3. End the limited recovery session.
4. Require the user to log in again with the new password and existing MFA.
5. Send notification of the change over an appropriate registered channel.

OWASP recommends having the user log in through the normal mechanism after setting the password, while also handling invalidation of existing sessions. [OWASP, User Resets Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password)

For self-contained access tokens, revoking refresh tokens does not necessarily invalidate already-issued access tokens immediately. The system must explicitly define how revocation is enforced, such as checking the account's security version upon receiving requests, managing server-side sessions, or accepting a bounded and evaluated validity window.

Do not grant an MFA bypass simply because the password reset operation succeeded. If the user also lost MFA, that is a separate recovery request with its own conditions.

## 9. Three scenarios clarifying boundaries

### Scenario A: forgot password, still holds security key

Linh uses a familiar browser and still has a registered security key. The server verifies the key for the current transaction, sees no disputed security changes, and account policy allows the self-service branch.

The system issues a `RESET_PASSWORD` grant. After changing her password, Linh logs in again through the MFA-enforcing workflow. The familiar device supports assessment; the evidence from the key and the action's policy are the basis for the granted permission.

### Scenario B: familiar IP but lost all methods

Nam uses his home network so the IP address looks normal. Nam no longer has his password, recovery codes, or registered authentication methods.

A familiar IP cannot make up for missing evidence. The system switches to additional verification. This decision does not assert that Nam is an attacker; it reflects that the fast branch lacks sufficient basis.

### Scenario C: new alert arrives during recovery

A request initially qualifies for a password reset. Before completion, the account owner reports suspected compromise from another channel.

The system flags the security event and revokes or blocks use of the pending recovery grant. The next confirmation attempt must check the new state and route to the suspected-compromise handling workflow. Do not continue simply because the earlier evaluation returned `LOW`.

## 10. Operating the fast branch and incident handling

The self-service branch needs rate limits across multiple dimensions such as account, request source, transaction, and verification endpoint. IP-only limits can miss distributed attacks or cause trouble for multiple users sharing a network.

When the email service goes down, the system should not allow changing passwords without evidence just to maintain completion rates. When the risk service does not respond, the system needs to distinguish mandatory data from optional signals; unknown mandatory data must lead to waiting or switching branches.

Useful metrics include:

- Legitimate user completion rate and completion time.
- Branch-switch rate, broken down by cause rather than a single aggregate number.
- Count of expired, revoked, or re-attempted grants.
- Count of unauthorized recovery reports after a successful transaction.
- Latency or missing-data rate from signal-providing services.

A high completion rate alone is not enough to prove a policy is safe. It must be viewed alongside compromise reports, detection latency, and impact on user groups with less stable environments such as mobile networks or shared devices.

Store signal data for clear purposes with restricted access. A convenient recovery branch does not need to collect unlimited device history or precise location. Data stored in logs should be sufficient to explain decisions and investigate incidents, while avoiding secrets that could be used to perform recovery.

## 11. Design exercise

An account has a verified recovery email, a device cookie created six months ago, and four password reset requests in a short period. The user requests changing their password and removing MFA because they just lost their phone.

Determine:

1. Which security actions must the request be split into?
2. Which signals are contextual, and what evidence can verify recovery rights?
3. Does an old cookie prove the current user is the account owner?
4. Which policy determines eligibility for MFA recovery?
5. If only password change is allowed, which privileges must the backend block during the recovery session?
6. When a compromise report arrives before the confirmation step, how must the initial decision change?

An appropriate design plan must specify the mandatory evidence for each action, branch-switching conditions, and server-side privilege enforcement mechanisms. Merely labeling the entire request "low risk" does not resolve those questions.
