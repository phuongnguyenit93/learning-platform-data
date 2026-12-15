# Recovery Flow — Secure Account Access Recovery

## 1. What Is Account Recovery?

**Account recovery** is the process that helps users regain access when they cannot authenticate using their existing credentials or authenticators. Common causes include a forgotten password, a lost phone, a lost passkey or security key, lost access to an email address or phone number, a broken device, a compromised account, or an MFA method that is no longer available.

For example, an employee loses their phone containing an authenticator app and can no longer sign in to the company portal. The system needs to verify that the requester is genuinely the account owner, revoke the lost factor, grant permission to enroll a new authenticator, and protect existing sessions and tokens. If the system simply sends a password reset link to an email address that an attacker has already compromised, the recovery process hands the account over to the attacker.

In the **Account recovery** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, the recovery flow connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners need to model trust boundaries, choose recovery evidence commensurate with risk, and defend against phishing, replay, social engineering, and login abuse.

**Recovery is a high-risk authentication and security-change workflow.** The fact that a user cannot currently sign in does not mean the system is allowed to lower its verification standards. Recovery must prove account control using appropriate evidence, restrict privileges during the recovery window, and conclude by re-establishing credentials and sessions according to policy.

## 2. Distinguishing Account Recovery from Related Processes

| Process | Goal | Example |
| --- | --- | --- |
| **Password reset** | Set a new password when the user forgets it or when the password is revoked. | Using a recovery token to set a new password. |
| **MFA/factor recovery** | Recover or replace a lost authenticator. | Revoking an old phone and enrolling a new passkey. |
| **Account recovery** | Restore overall control of the account, potentially covering passwords, MFA, email, and sessions. | A user loses all sign-in factors and requires identity verification. |
| **Step-up recovery** | Help complete a step-up authentication request when the required factor is unavailable. | Using a backup security key before a sensitive operation. |
| **Account unlock** | Lift a lock or hold status according to policy after verification. | Clearing a risk hold after investigating anomalous sign-ins. |
| **Identity proofing** | Verify identity according to a defined assurance level and workflow. | Cross-checking HR records or completing an in-person verification workflow. |

A successful password reset does not necessarily mean full account recovery is complete. If an attacker has already added a passkey, changed the recovery email, or created an API key, changing only the password may fail to regain control. Recovery must inspect all related credentials and security state.

## 3. Goals and Design Principles

A sound recovery flow should achieve the following goals:

1. **Verify the rightful subject:** the requester possesses sufficiently trustworthy evidence to make account changes.
2. **Enforce least privilege:** a recovery transaction only permits approved actions and does not create a full-privilege administrative session.
3. **Prevent replay:** tokens, verification codes, and challenges are single-use, time-bounded, and bound to the right purpose.
4. **Prevent account disclosure:** public responses do not help attackers enumerate existing accounts or credential states.
5. **Controlled credential restoration:** a new credential only becomes active after it has been verified.
6. **Proper asset revocation:** lost factors, sessions, and related tokens are handled according to incident policy.
7. **Independent notification:** the account owner can detect unauthorized recovery via a previously verified channel.
8. **Auditability:** record the actor, timestamp, evidence at the metadata level, decision, and changes made.

No single recovery method fits every account. Required evidence depends on account sensitivity, the impact if an attacker succeeds, the type of credential lost, and the remaining independent verification sources.

## 4. Trust Boundaries and Components

Recovery can involve the user, browser/app, recovery service, IdP, credential store, notification service, and helpdesk:

~~~mermaid
flowchart LR
    U["User"]
    C["Browser / application"]
    R["Recovery service<br/>policy + transaction"]
    I["Identity provider<br/>credential verification"]
    D[("Account / credential store")]
    N["Notification service"]
    H["Helpdesk / approver"]
    A[("Audit / risk engine")]
    U <--> C
    C <--> R
    R <--> I
    R <--> D
    R --> N
    H -->|"Controlled workflow"| R
    R --> A
    N --> U
~~~

**User/client** initiates the request and submits evidence. The client must never self-assert an account ID, recovery status, or verification result.

**Recovery service** creates the transaction, enforces policy, verifies evidence, and orchestrates changes. It must derive the principal from trusted data rather than from client-supplied parameters.

**IdP/credential service** verifies credentials, manages authenticators, and issues verified context.

**Credential store** persists the state of passwords, passkeys, TOTP, certificates, recovery codes, and other factors. Changes must have atomic control.

**Notification service** sends notifications to previously verified channels. A channel newly changed during recovery must not be treated by default as a trusted channel for alerting the account owner.

**Helpdesk/approver** only participates when required by policy. Support staff must never bypass verification on their own or ask users to read out passwords, OTPs, recovery codes, or private keys.

## 5. Classifying Recovery Scenarios

Before selecting a flow, the system needs to classify what was lost and which methods remain under the user's control:

| Scenario | Remaining methods | Typical recovery direction |
| --- | --- | --- |
| Forgotten password | Active passkey or MFA | Authenticate with a remaining factor and then set a new password. |
| Lost TOTP phone | Backup passkey/security key or recovery code | Verify with a backup method, revoke the old binding, and re-enroll. |
| Lost passkey on one device | Another passkey or backup authenticator | Use an active credential, confirm the lost device, and revoke the old credential. |
| Lost all MFA factors | Recovery code or helpdesk/identity proofing | Enhanced recovery, potentially with dual control and a waiting period. |
| Lost email access | Passkey/MFA or independent channel | Verify through another method; do not send a recovery link to an email no longer controlled. |
| Account compromise | Potentially no trusted factors remaining | Incident recovery: temporary hold, revoke sessions/tokens, independent verification, and review changes. |
| Account locked by risk policy | Credentials exist but are on hold | Verify activity, resolve the risk hold, and unlock with auditing. |
| Organizational account | Identity/HR governance and managed devices | Internal workflow with approval, separating requester and approver. |

Do not let users pick the weakest method solely for convenience. Recovery policy determines which methods are acceptable for each account type and action.

## 6. Recovery Transaction Lifecycle

A recovery transaction should have explicit states:

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> PendingVerification: Create transaction
    PendingVerification --> Verified: Evidence meets policy
    PendingVerification --> Rejected: Evidence fails
    PendingVerification --> Expired: Expired
    PendingVerification --> Cancelled: Cancelled
    Verified --> RecoveryInProgress: Allow approved changes
    RecoveryInProgress --> Completed: Commit credential/session
    RecoveryInProgress --> Failed: Error requiring handling
    Completed --> [*]
    Rejected --> [*]
    Expired --> [*]
    Cancelled --> [*]
    Failed --> PendingVerification: Restart per policy
~~~

State meanings:

- **Requested:** request received; account control has not yet been proven.
- **PendingVerification:** waiting for a code, credential, approval, or identity proofing.
- **Verified:** evidence has satisfied policy for a specific purpose; does not implicitly grant a full session.
- **RecoveryInProgress:** currently replacing/resetting credentials or revoking factors.
- **Completed:** permitted changes have been committed and the user receives next-step instructions.
- **Rejected/Expired/Cancelled:** transaction closed; tokens/challenges must not be reused.
- **Failed:** processing error; must determine whether a safe retry is possible or a new transaction is required.

### Transaction Constraints

Each transaction should be bound to:

- Principal/account and tenant resolved from a trusted source.
- Specific purpose: reset password, replace factor, recover account, or unlock.
- Initiating session or context, if any.
- Required evidence and minimum assurance level.
- Random transaction ID, challenge/token verifier, and expiration time.
- Attempt counter, resend counter, and source limits.
- Current state and policy version.
- Notification channel verified prior to recovery.

A password reset token must not be usable to change an email address, add a passkey, or create an API key if the transaction does not permit it. Purpose binding prevents a recovery token from becoming a general-purpose credential.

## 7. Initiating Recovery Without Disclosing Accounts

Public recovery pages should not reveal whether an account exists. For example, a user enters an email or username; the system returns a generic message:

> If this information is associated with an eligible account, recovery instructions will be sent via a verified channel. Please check your inbox or registered contact method.

Do not return distinct messages such as "email does not exist," "account does not have MFA enabled," or "this address is locked" before the user is appropriately verified.

### Enumeration Controls

- Keep status codes and response bodies consistent across existing and non-existing accounts where appropriate.
- Avoid obvious timing differences between branches.
- Rate-limit by normalized identifier, source, and system-wide.
- Do not send OTPs/emails repeatedly; enforce cooldowns and anti-abuse controls.
- Do not display full phone numbers or email addresses; if needed, show only a masked portion after passing appropriate verification.
- Do not allow username-check, resend-code, or recovery-status endpoints to become enumeration APIs.

Generic messaging does not mean withholding useful information altogether. Once the user proves control over a channel or credential, the system can provide more specific guidance.

## 8. Selecting Recovery Evidence

Evidence must be independent of the lost factor and strong enough for the impact of the action:

| Evidence | Value | Limitations |
| --- | --- | --- |
| Backup passkey/security key | Cryptographic proof bound to RP/origin. | Only useful if the credential is still active and the user still controls the device. |
| Another TOTP authenticator | Proves control of the enrolled secret. | Vulnerable to phishing/replay within the time window if controls are lacking. |
| Recovery code | Pre-issued backup secret, typically single-use. | Bearer secret that can be copied or stored insecurely. |
| Previously verified email | Proves mailbox access at the time of verification. | Mailbox may be compromised or shared with other workflows. |
| Phone number/SMS | Proves ability to receive codes via the current number. | SIM swap, forwarding, and phishing; not strong phishing-resistant evidence. |
| Managed device | Can provide device identity/posture per policy. | A valid device alone does not prove the person holding it is the account owner. |
| Helpdesk/identity proofing | Can verify via independent sources and organizational workflows. | Time-consuming; vulnerable to social engineering or insider abuse if controls are weak. |

Do not mechanically combine two weak channels into one strong piece of evidence. For example, email and SMS can both be compromised via a single device or a single carrier account. Evaluate actual independence and the assurance level of each factor.

## 9. Recovery Using One-Time Links or Codes

For password resets or channel verification, the system may issue a random token:

- Generate tokens with a CSPRNG and sufficient entropy.
- Store a verifier/hash of the token rather than the plaintext token whenever the architecture allows.
- Bind the token to the account, purpose, transaction, and expiry.
- Allow single use only; consume atomically.
- Do not place tokens in logs, analytics, or referrers.
- Do not allow a token to switch accounts or purposes via client parameters.
- Revoke the token when the transaction is cancelled, superseded, or when risk is detected.

Recovery links are typically sent via a previously verified channel. The landing page receiving the token must use HTTPS, restrict third-party resources, set an appropriate `Referrer-Policy`, and avoid loading unnecessary scripts that could read the URL containing the token.

### Preventing Token Consumption by Link Scanners

Some email systems automatically open links to scan for safety. If a GET request immediately consumes the recovery token and changes the password, a link scanner can render the link unusable for the legitimate user.

A better design:

1. GET only opens a confirmation page and performs preliminary checks without making security changes.
2. The user actively confirms via a POST action.
3. The server verifies the token, transaction, and CSRF binding, then consumes the token atomically.
4. The page does not leak the token into analytics/referrers or third-party resources.

Never use GET to perform state-changing actions.

## 10. Password Recovery and Password Reset

A password reset flow can include:

1. The user submits a recovery request.
2. The server returns a generic response and checks rate limits.
3. If the account is eligible, the server creates a short-lived token bound to the account and purpose.
4. Send the link to a previously verified channel.
5. The user opens the link and actively confirms on an HTTPS page.
6. The server verifies the token is unexpired/unused, the transaction is still valid, and the CSRF protection passes.
7. The user sets a new password complying with the password policy.
8. The server hashes the password using a dedicated password hashing algorithm and commits the change.
9. Revoke reset tokens, sessions, and refresh tokens per policy; send a change notification.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant R as Recovery service
    participant D as Account store
    participant N as Notification
    U->>B: Request password reset
    B->>R: Identifier + request metadata
    R->>R: Rate limit and generic response
    R->>D: Check eligibility
    R->>R: Create purpose-bound token
    R->>N: Send link to verified channel
    N-->>U: Recovery instructions
    U->>B: Open link and confirm
    B->>R: POST token + transaction + CSRF
    R->>R: Verify and atomically consume token
    R->>D: Store new password hash
    R->>D: Revoke old state per policy
    R-->>B: Complete and prompt sign-in
~~~

### Password Policy

- Allow long passwords and passphrases; avoid overly restrictive maximum length limits.
- Check against common or breached passwords using a privacy-preserving mechanism.
- Use Argon2id, scrypt, or bcrypt with appropriate parameters and a unique salt.
- Do not use raw MD5/SHA-256 directly to store passwords.
- Do not send new passwords via email or messaging.
- Do not log passwords or password hashes in telemetry systems.

Do not force arbitrary periodic password rotation when there is no sign of compromise or policy requirement. After recovery, users should be guided to use a password manager and enable passkeys/MFA.

## 11. MFA and Passkey Recovery

### Lost TOTP Authenticator

- Use a backup passkey/security key or a pre-issued recovery code.
- Verify the evidence, revoke the old TOTP binding, and enroll a new secret.
- The new secret only becomes active after the user enters a valid code.
- Never resend the old TOTP secret via email or helpdesk.

### Lost Passkey/Security Key

- Verify using another passkey or an approved recovery flow.
- Check the credential ID and state on the server.
- Revoke the credential on the lost device after verifying authorization.
- Enroll a new passkey via a WebAuthn registration ceremony.
- Send a notification to a previously verified channel.

### Lost Push Authenticator

- Verify using an enrolled independent factor.
- Revoke the old device binding and associated registration keys/tokens.
- Enroll the new device through a time-bounded challenge.
- Rate-limit push requests and avoid approving enrollment solely because the user holds an old session.

### Multi-Factor Loss Recovery

If a user simultaneously loses their password, email, and MFA, those pieces of evidence are no longer independent. Identity proofing or an approved organizational workflow may be required. Do not allow resetting all factors sequentially through the same mailbox suspected of compromise.

## 12. Identity Proofing and Helpdesk-Assisted Recovery

When a user has no backup factors remaining, the system may need to verify identity through an independent source:

- Protected HR records or organizational identity systems.
- Administrator/manager confirmation under a workflow with separation of duties.
- Provisioned and managed corporate devices.
- In-person verification workflow or an approved identity proofing provider.
- Cross-checking records according to the required assurance level and legal requirements.

Do not assume identity documents or easily searchable personal information are strong enough evidence on their own. Personal data can be leaked; workflows must verify authenticity, prevent forgery, and undergo privacy review.

### Helpdesk Controls

- Verify requests through official support channels.
- Never ask for passwords, OTPs, recovery codes, or private keys.
- Separate the initiator and the approver for high-risk actions (dual control).
- Issue recovery invitations/tokens with a short TTL, bound to purpose/account, and single-use.
- Restrict support staff privileges; do not allow them to view secrets or directly create user sessions.
- Audit the actor, approver, reason, timestamp, and outcome.
- Notify the account owner via an independent previously verified channel.

If evidence is insufficient, the helpdesk must deny or escalate the verification. Operational pressure, caller title, or personal details must not override the process.

## 13. Waiting Periods and Post-Recovery Notifications

Some high-risk changes may require a waiting period before they can be used for sensitive actions:

- Adding a passkey after helpdesk recovery.
- Changing a recovery email or phone number.
- Disabling MFA or changing protection methods.
- Creating administrative credentials or API keys.
- Moving an account to a new device when old factors are lost.

During the waiting period:

- Notify a channel verified prior to recovery.
- Display the change type, timestamp, and device without exposing secrets.
- Allow the account owner to report if they did not initiate the request.
- Optionally restrict sensitive transactions or revoke sessions suspected of compromise.
- Do not include tokens, QR codes, OTPs, recovery codes, or secrets in notifications.

A waiting period does not replace identity verification. It is a damage-mitigation layer that creates an opportunity to detect unauthorized recovery. Durations and exceptions must follow risk policy rather than setting a single blanket number for every account.

## 14. Sessions, Tokens, and Credentials After Recovery

Recovery must inspect all assets that could allow an attacker to maintain access:

| Asset | Action per policy |
| --- | --- |
| Old password | Replace password hash; reject old credential. |
| Lost passkey/TOTP/push | Revoke the corresponding binding or credential. |
| Recovery token/code | Consume, revoke, or replace the code set; prevent replay. |
| Active sessions | Revoke suspected compromised sessions or all sessions per incident policy. |
| Refresh token family | Revoke if tokens may have been exposed or tied to a compromised session. |
| Access tokens | Use short TTLs, introspection/denylist, or a revocation mechanism if earlier invalidation is needed. |
| API keys/client credentials | Review credentials created by the account; revoke unrecognized or unneeded keys. |
| Recovery transaction | Close, consume, or expire; do not reuse challenges. |

Revoking a password or a single authenticator does not automatically invalidate all issued sessions and access tokens. Credentials, sessions, and tokens have separate lifecycles. Define which events revoke which asset types and ensure every verifier enforces the updated state.

### Post-Recovery Sessions

Some systems allow users to establish a new session after recovery completes. That session should be created from a fresh authentication event with appropriate assurance and a new session ID. Do not upgrade an old session to authenticated merely because a recovery transaction transitioned to verified.

For severe incidents, revoke all sessions and require re-signing in on every device. Users should be clearly notified and able to view and revoke remaining sessions and credentials.

## 15. Account Linking and Federated Identities in Recovery

A user may sign in through multiple IdPs or hold multiple linked accounts. Recovery must avoid identity confusion:

- Use a verified issuer + subject pair as the stable federation identifier per contract.
- Do not link accounts solely on matching email addresses; emails can change, be recycled, or remain unverified.
- Changing or unlinking an IdP requires reauthentication and auditing.
- Do not allow a recovery token for account A to link credentials to account B.
- When an external IdP is compromised or a linked account is revoked, evaluate dependent sessions and links.
- For multi-tenant systems, verify membership and permissions in the exact tenant.

If a user loses access to an external IdP, the RP application should not automatically create a new identity with the same email and merge data automatically. A linking/recovery workflow with subject verification and risk-based approval is required.

## 16. Attacks Targeting Account Recovery

| Risk | Scenario | Mitigation |
| --- | --- | --- |
| **Recovery phishing** | Fake page harvests tokens, OTPs, or recovery codes. | Official domain, purpose-bound tokens, notifications, and guidance not to share codes. |
| **Account enumeration** | Endpoint leaks account existence via response or timing. | Generic responses, rate limits, and side-channel checks. |
| **Email takeover** | Attacker compromises the mailbox and resets password/MFA. | Independent evidence; do not use email as sole recovery for high-assurance accounts. |
| **SIM swap** | Attacker hijacks the phone number to receive OTPs. | Do not rely solely on SMS; step-up and independent channel notifications. |
| **Helpdesk social engineering** | Attacker impersonates an employee requesting an MFA reset. | Dual control, independent verification, least privilege, and auditing. |
| **Token replay** | Used recovery link/token is resubmitted. | Short TTL, single-use, and atomic consumption. |
| **Token leakage** | Token appears in URLs, logs, `Referer`, or analytics. | Redaction, `Referrer-Policy`, no third-party scripts on token pages. |
| **Recovery chaining** | A weak channel is used to change email, then the new email resets MFA. | Do not let a newly changed channel prove the old account; assurance floor and cooldown. |
| **Session hijacking** | Attacker uses a hijacked session to start recovery. | Step-up, risk checks, session binding, and independent notification. |
| **Credential persistence** | Attacker added a passkey/API key, while the victim only changed the password. | Credential inventory, revoke unfamiliar factors/keys and related sessions/tokens. |
| **Race condition** | Two requests simultaneously consume a token or change credentials. | Atomic transactions, unique constraints, and idempotency. |
| **Notification suppression** | Attacker changes the notification channel before recovery. | Send alerts to the old/independent channel with a dispute window. |
| **Insider abuse** | Internal staff perform unauthorized account recovery. | Separation of duties, immutable audit logs, and alerts on anomalous support behavior. |

**Recovery chaining** is especially dangerous: an attacker compromises one weak channel, uses it to change a second channel, and then uses the second channel to replace all remaining credentials. Policy must evaluate evidence independence and change history, not just verify each step in isolation.

## 17. Pseudocode: Secure Recovery Transaction

The pseudocode below illustrates processing principles; it does not replace vetted cryptographic libraries, identity proofing, or battle-tested transaction systems:

~~~text
requestRecovery(identifier, purpose, requestContext):
    applyGlobalAndIdentifierRateLimits(identifier, requestContext)
    account = lookupAccountWithoutPublicDisclosure(identifier)

    if account is eligible:
        tx = createRandomTransaction(
            accountId = account.id,
            tenantId = account.tenantId,
            purpose = allowlistedPurpose(purpose),
            requiredAssurance = recoveryPolicy(account, purpose),
            expiresAt = shortExpiry(),
            status = "pending_verification"
        )
        token = generateHighEntropyOneTimeToken()
        storeTokenVerifierBoundToTransaction(token, tx)
        notifyPreviouslyVerifiedChannel(account, token)

    return genericPublicResponse()

completeRecovery(txId, token, evidence):
    tx = loadTransaction(txId)
    require tx.status == "pending_verification"
    require tx.notExpired
    require tokenMatchesTransactionAndPurpose(token, tx)
    require evidenceMeetsRecoveryPolicy(evidence, tx)
    require accountAndTenantStillEligible(tx)

    atomically:
        consumeTokenAndEvidence(tx, token, evidence)
        markTransaction(tx, "verified")
        applyOnlyApprovedCredentialChanges(tx)
        revokeLostFactorsAndRelatedSessionsAccordingToPolicy(tx)
        closeOrRevokeRelatedRecoveryTransactions(tx.accountId)

    notifyPreviouslyVerifiedChannel(tx.accountId)
    return recoveryCompletedWithNextSteps()
~~~

In a real implementation:

- Tokens must be verified via a verifier/hash rather than plaintext comparisons in logs.
- Tokens, evidence, and transactions must be consumed atomically to prevent replay and race conditions.
- Each purpose has its own policy; resetting a password must not automatically permit changing an email or adding a passkey.
- Do not create a full-privilege session solely because recovery reached verified status.
- If committing credentials succeeds but notification fails, maintain a retryable and auditable state rather than blindly rolling back or falsely reporting full completion.
- Never log raw identifiers, tokens, or secrets; use correlation IDs and minimized account references.

## 18. Real-World Scenario: Compromised Account and Lost MFA

An employee receives an unfamiliar sign-in alert. An attacker may have obtained their password and added an authenticator to the account. The employee no longer has access to their old phone and requests recovery.

### Items to Check

| Component | Question |
| --- | --- |
| Password | Could the password have been exposed? Should it be reset and checked for credential reuse? |
| MFA inventory | Are there new authenticators or unrecognized devices? |
| Recovery channels | Were email addresses or phone numbers recently changed? |
| Sessions | Are there sessions from anomalous devices or sources that need revocation? |
| Tokens/API keys | Are there new refresh tokens, API keys, or client credentials? |
| Federation links | Are there new IdP/account links or subject changes? |
| Audit | Who made the changes, when, and through which workflow? |

### Response Flow

1. Place sensitive operations on hold and open an incident recovery workflow.
2. Verify the employee via an organization-approved independent source.
3. Lock or revoke authenticators, sessions, and tokens showing signs of attacker control.
4. Reset the password using a recovery flow with short-lived, single-use tokens.
5. Inspect and remove unfamiliar passkeys, API keys, certificates, or identity links.
6. Re-enroll MFA/passkeys after verifying device control.
7. Create a new session with the appropriate context; do not reuse suspected compromised sessions.
8. Notify of the outcome, provide a credential inventory, and guide the user to review recent activity.

Changing only the password without checking authenticators, API keys, and sessions can leave the attacker with persistent access. Post-compromise recovery must address all persistence paths.

## 19. Testing Account Recovery

| Scenario | Expected outcome |
| --- | --- |
| Non-existent account identifier | Public response does not reveal account status. |
| Valid, unexpired recovery token with matching purpose | Permits only the action approved by the transaction. |
| Wrong, expired, or already used token | Rejected; no credential changes made. |
| Password reset token used to add a passkey | Rejected due to purpose mismatch. |
| Two concurrent requests using the same token | Only one request consumes successfully. |
| Client alters account/tenant ID | Server rejects due to transaction binding mismatch. |
| Link scanner opens GET | Does not consume the token or alter credentials. |
| User actively POSTs confirmation | Verifies token/CSRF before committing. |
| Recently changed email/phone | Not immediately usable as sole evidence for recovering the old account. |
| Already used recovery code | Replay rejected. |
| Helpdesk missing approver | Does not issue a recovery token or reset MFA. |
| Unverified new authenticator | Remains pending; cannot be used to sign in. |
| Unfamiliar credential already exists | Recovery checks inventory and revokes per incident policy. |
| Old sessions/tokens after reset | Revoked/restricted per policy; not assumed to expire automatically. |
| Notification service failure | Controlled retry and clear audit; does not pretend delivery succeeded. |
| Account disabled during recovery | Transaction cancelled/suspended per policy. |
| IdP/credential store unavailable | Does not fail-open or mark as verified. |
| Distributed recovery requests | Rate limiting and risk detection operate across multiple dimensions. |

### Operational and Privacy Testing

- Do not log passwords, OTPs, recovery tokens, recovery codes, cookies, or private keys.
- Notifications are sent to previously verified channels.
- Audit records include actor, approver, policy version, transaction reference, and changes.
- Users can cancel recovery and report requests they did not initiate.
- Support staff cannot view secrets and cannot unilaterally bypass dual control.
- Test resilience when email/SMS/IdP/notification services experience outages.
- Measure recovery success rate, turnaround time, fraud signals, and false positives.

## 20. Recovery Flow Design Checklist

- [ ] Distinguish password reset, MFA recovery, factor replacement, account recovery, and account unlock.
- [ ] Classify the cause and remaining controlled credentials before selecting policy.
- [ ] Public responses prevent account enumeration.
- [ ] Select sufficiently independent recovery evidence meeting the assurance floor.
- [ ] Bind transactions to principal, tenant, purpose, policy version, and expiry.
- [ ] High-entropy, short-lived, single-use tokens/challenges consumed atomically.
- [ ] GET performs no security changes and does not consume recovery tokens.
- [ ] Notification channels are those verified prior to recovery; do not trust newly changed channels.
- [ ] Recovery does not automatically grant a full-privilege session or bypass step-up.
- [ ] New passwords are hashed with a dedicated algorithm; passwords are never sent over email.
- [ ] New TOTP/passkey/push only activates after enrollment verification.
- [ ] Helpdesk enforces independent verification, least privilege, dual control, and auditing.
- [ ] Waiting period, notifications, and dispute capability exist for high-risk changes.
- [ ] Inspect credential inventory, account links, API keys, and certificates after compromise.
- [ ] Revoke sessions, refresh tokens, and lost credentials per clear policy.
- [ ] Test for replay, enumeration, recovery chaining, CSRF, IDOR, and race conditions.
- [ ] Logs support investigation without containing raw secrets or tokens.

## 21. Self-Check Questions

**Question 1.** Why can account recovery be more dangerous than a normal sign-in?

**Hint:** Recovery permits changing credentials and persistence mechanisms; a successful attacker can take over the account long-term.

**Question 2.** Why must a recovery token be bound to a purpose?

**Hint:** It prevents a password reset token from being used to change an email, add a passkey, or perform other actions outside the approved scope.

**Question 3.** Why shouldn't a recovery link be sent to an email address newly changed within the same recovery flow?

**Hint:** An attacker could change the contact channel and then use that very channel to prove account ownership.

**Question 4.** Why shouldn't GET consume a recovery token?

**Hint:** Email security scanners or link previews can automatically open the link. Active confirmation via POST with CSRF protection is required.

**Question 5.** After a password reset, is it necessary to inspect passkeys and API keys?

**Hint:** Yes. An attacker may have added other credentials or keys; changing only the password does not revoke those access paths.

**Question 6.** Why does the helpdesk need dual control for high-risk recovery?

**Hint:** It reduces the risk that a single staff member subjected to social engineering or abusing privileges can unilaterally grant control of an account.

**Question 7.** Does successful recovery automatically mean the user has the assurance required for every operation?

**Hint:** No. Recovery evidence only carries meaning per policy; sensitive actions still require the corresponding authentication context and authorization.

## 22. Key Takeaways

**Account recovery is a process for restoring account control using sufficiently trustworthy evidence, not a shortcut to bypass authentication.** Systems must classify lost credentials, choose recovery methods meeting the assurance floor, create transactions bound to the right principal/tenant/purpose, use short-lived single-use tokens, defend against enumeration/replay/social engineering, and replace or revoke credentials under strict control. After recovery, inspect all authenticators, account links, sessions, refresh tokens, and API keys that could be abused; notify via independent channels, audit thoroughly, and require dedicated step-up/authorization before sensitive actions.
