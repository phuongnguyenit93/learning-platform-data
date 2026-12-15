# MFA factor enrollment — Secure enrollment for accounts

## 1. What is MFA factor enrollment?

**MFA factor enrollment** is the process of binding a new authenticator to an account so the system can use it in subsequent authentication attempts. The authenticator can be a TOTP code generator app, a FIDO2 security key, a passkey, a push app, a cryptographic key-holding device, or a policy-permitted OTP channel.

For example: an employee already signed into the corporate portal with a passkey wants to add a backup security key. The server requires re-authentication using the existing factor, creates a WebAuthn challenge dedicated to the account and transaction, and the browser instructs the authenticator to create a credential. The server verifies the response, stores the credential ID along with the public key, and only then marks the new factor as active. The account owner receives a notification that a security key was just added.

In the **Enrollment** chapter of the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson connects credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. Learners need to design an enrollment process with clear trust boundaries, verify authenticator possession, and defend against phishing, replay, login abuse, and account takeover.

Factor enrollment is a **critical security change**. If an attacker compromises a weak login session and adds their own authenticator, they can maintain access after the account owner changes their password. Therefore, the server must verify the requester has authority to modify the account, verify the new factor actually works, and manage revocation/replacement safely.

## 2. MFA and factor categories

MFA (*Multi-Factor Authentication*) requires proof from at least two independent factor categories:

| Factor category | Nature | Examples |
| --- | --- | --- |
| **Something you know** | A secret the user memorizes. | Password, passphrase, remotely verified PIN. |
| **Something you have** | Control over a physical device or credential carrier. | Security key, TOTP authenticator, device holding a private key. |
| **Something you are** | Biometric traits verified by an authenticator. | Fingerprint or facial recognition on a device. |

Two passwords are not MFA because both belong to the "something you know" category. A password plus a security question likewise does not create two independent factors. A PIN or biometric used locally to unlock a passkey is typically a user verification step at the authenticator; the server receives cryptographic proof rather than the PIN or raw biometric data.

### Distinguishing factors from contact channels

A phone number or email is a contact attribute. When a system sends an OTP to that address and the user enters the code back, the system is checking channel access at that moment. This neither proves legal identity nor makes SMS/email a phishing-resistant method.

Policy must clearly classify the assurance level of each method:

| Method | Characteristics | Key limitations |
| --- | --- | --- |
| SMS OTP | Code sent to a registered phone number. | SIM swap, forwarding, phishing, and carrier dependence. |
| Email OTP | Code sent to a mailbox. | Depends on email security; may coincide with the recovery channel. |
| TOTP | Time-based code from a shared secret. | Can be phished and relayed while the code remains valid. |
| Push approval | Approval request in an app. | Vulnerable to MFA fatigue; requires intent confirmation and request limits. |
| FIDO2/passkey | Public-key proof bound to RP ID/origin. | Requires proper enrollment, device protection, and recovery. |
| Client certificate | Proves control of the private key matching a certificate. | Requires PKI, key protection, chain checks, and certificate lifecycle management. |

Not all factors share the same phishing resistance. When a system requires high assurance, prefer properly implemented passkeys/WebAuthn or FIDO2 security keys; do not allow a weak fallback branch to undermine overall assurance.

## 3. Enrollment is a transaction with trust boundaries

An enrollment flow typically involves the user, browser/app, account management service, authenticator, credential store, and notification system:

~~~mermaid
flowchart LR
    U["User"]
    C["Browser / app<br/>untrusted client"]
    S["Enrollment service<br/>verifies permissions and transaction"]
    P[("Account + session<br/>security policy")]
    E[("Enrollment transaction<br/>challenge, purpose, expiry")]
    V[("Authenticator registry<br/>credentials and status")]
    A["Authenticator<br/>TOTP / passkey / push"]
    N["Notification service"]
    U --> C
    C <--> S
    S <--> P
    S <--> E
    S <--> V
    C <--> A
    S --> N
    N --> U
~~~

The server decides which account is modified, which enrollment transaction is active, and whether the new factor is permitted to activate. The client only transports data; it must never set MFA status, account ID, tenant, or factor privileges on its own.

Each enrollment transaction must be bound to:

- **Principal and tenant:** taken from the verified session; never trust client-submitted IDs.
- **Purpose:** adding TOTP, enrolling a passkey, binding a push device, or verifying an OTP channel.
- **Initiating session:** the session must be active, permitted to manage credentials, and satisfy step-up requirements.
- **Challenge/transaction ID:** random, unpredictable, single-use, and time-limited.
- **Authenticator type:** the specific method the user chose; never share challenges across multiple types.
- **Status:** pending, verified, active, expired, cancelled, or revoked.
- **Attempt counter:** limits retries and resends to prevent brute force/DoS.

## 4. Verifying permission before adding a factor

### 4.1. Accounts with existing factors

For logged-in accounts, the server must verify the session is valid, the principal is active, and the user has permission to manage authenticators. Adding, removing, or replacing a factor usually requires **re-authentication/step-up close to the time of the operation**.

Require stronger step-up when:

- The session has existed for a long time or was restored from a device.
- There are signs of anomalous login, a new device, or high risk.
- The user adds their first factor, removes their last factor, or changes recovery channels.
- The account holds administrative privileges or accesses sensitive data.
- The user requests disabling a phishing-resistant method or switching to a weaker method.

Merely re-entering a password is not always sufficient. If the password may have been phished, require verification with a stronger existing factor or a recovery workflow with commensurate assurance.

### 4.2. New accounts without MFA yet

New accounts require a trustworthy bootstrap process to attach the first factor. Examples:

- A time-limited registration invitation bound to a verified address/recipient.
- Administrator provisioning via a controlled internal process.
- The user verifies an organization-approved contact channel, then enrolls a passkey/MFA per policy.
- A pre-provisioned device through device and identity management workflows.

Email verification proves only mailbox access at that moment. It does not automatically prove legal identity or corporate account ownership. If the mailbox is compromised, an attacker can exploit weak bootstrapping to enroll their own factor.

### 4.3. Preventing CSRF and IDOR

For cookie-based web applications, endpoints for starting, verifying, and cancelling enrollment must enforce CSRF protection. Use CSRF tokens bound to the session/transaction, verify Origin/Referer per policy, and configure `SameSite` cookies appropriately. Never use GET to add or remove factors.

Never trust account IDs or tenant IDs sent by the browser. The server derives the principal from the verified session and checks authorization on every request. If a client swaps an ID to bind an attacker's authenticator to a victim's account, that is an IDOR/account substitution vulnerability.

## 5. Lifecycle of an enrollment

A secure enrollment flow splits into stages:

1. **Initiate:** the user requests to add a factor; the server verifies session, permissions, and step-up.
2. **Create pending transaction:** the server creates a transaction ID/challenge bound to account, tenant, session, purpose, and expiry.
3. **Provision:** the server and authenticator exchange data per the chosen method's protocol.
4. **Prove possession/control:** the user submits a code or cryptographic response proving they set up the authenticator.
5. **Verify:** the server validates challenge, origin, expiration, replay, and policy.
6. **Activate:** the server persists the credential and transitions it to active atomically.
7. **Notify and recover:** notify the account owner, provide appropriate recovery methods, and update the factor list.

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Create transaction
    Pending --> Verified: Valid proof
    Pending --> Expired: Timeout reached
    Pending --> Cancelled: User cancelled
    Verified --> Active: Commit credential
    Verified --> Expired: Failed to complete commit
    Active --> Revoked: Revoked
    Expired --> [*]
    Cancelled --> [*]
    Revoked --> [*]
~~~

**Pending is not active.** A factor awaiting verification must not be used for login, satisfying MFA, or account recovery. If the user closes the tab, times out, or fails verification, the server must close the transaction and clean up pending data per policy.

### Crucial invariants

- A transaction belongs to only one principal, tenant, purpose, and initiating session.
- Challenges are generated by a CSPRNG and consumed only once.
- One credential must not be bound concurrently to multiple accounts outside policy.
- Activation occurs only after the server verifies the proof.
- Retries and concurrent requests must not activate twice or bypass attempt limits.
- Infrastructure errors must not fail open and transition enrollment to active.

## 6. Enrolling a TOTP authenticator

TOTP generates short-lived codes from a shared secret and time. The server generates the secret, the user adds it to an authenticator app, and then enters a code to prove proper setup.

### Process

1. The server verifies session and step-up.
2. Generate a unique random secret for the transaction, storing it in a pending record.
3. Generate a provisioning URI/QR and display it over HTTPS within the right session.
4. The user scans the QR or enters the secret into their authenticator.
5. The authenticator displays a TOTP code; the user enters it into the application.
6. The server verifies the code using the pending secret, a bounded time window, and attempt limits.
7. If valid, the server stores the secret with appropriate protection and activates the binding.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as Enrollment server
    participant A as Authenticator app
    U->>B: Choose add TOTP
    B->>S: Initiate in stepped-up session
    S->>S: Generate secret and pending transaction
    S-->>B: Provisioning QR over HTTPS
    B-->>U: Display QR
    U->>A: Scan QR
    A-->>U: Generate current code
    U->>B: Enter verification code
    B->>S: Code + transaction ID
    S->>S: Check code, expiry, attempts, and replay
    S->>S: Activate credential atomically
    S-->>B: Enrollment succeeded
~~~

### Security requirements

- The secret must be generated with a CSPRNG, have sufficient entropy, and be unique per binding.
- The QR/secret must be shown only to someone verified to modify the account.
- Never write provisioning URIs, QRs, secrets, or OTPs to logs, analytics, crash reports, or support tickets.
- Activate only after a valid code is verified; displaying a QR does not prove the user added the secret.
- The time window must accommodate clock skew without being overly broad.
- Limit code entry attempts and resends; consider rejecting already-consumed codes within the same time step.
- The secret must be protected at rest, e.g., encrypted with a securely managed key, since the server must verify future codes.
- When revoking a binding, invalidate it on the server and apply related session/token revocation policies.

TOTP is phishable: an attacker can spoof a login page, capture the password and OTP, and relay them to the real service while the code remains valid. Thus TOTP adds a layer of defense but lacks WebAuthn's strong phishing resistance.

## 7. Enrolling passkeys and FIDO2 security keys

Passkeys/WebAuthn use cryptographic key pairs. The authenticator holds the private key; the server stores the credential ID and public key. During enrollment, the server creates a challenge and verifies the authenticator's response.

### Registration ceremony

1. The server verifies the requester has permission to add a passkey.
2. Generate a random challenge bound to principal, session, and pending transaction.
3. Send `PublicKeyCredentialCreationOptions` containing RP ID, user handle, challenge, and user verification/attestation policy.
4. The browser calls the WebAuthn API; the authenticator creates the credential and returns a registration response.
5. The server uses a trusted WebAuthn library to verify challenge, origin, RP ID hash, user presence/user verification flags, and attestation per policy.
6. Verify the credential ID is not already bound improperly; store the public key and metadata.
7. Commit the credential as active and notify the account owner.

~~~mermaid
sequenceDiagram
    participant U as User
    participant R as RP / server
    participant B as Browser
    participant K as Authenticator
    U->>R: Add passkey after step-up
    R->>R: Create challenge bound to account
    R-->>B: PublicKeyCredentialCreationOptions
    B->>K: navigator.credentials.create()
    K->>K: Generate key pair, verify user locally
    K-->>B: Credential ID + public key + attestation data
    B->>R: Registration response
    R->>R: Verify challenge, origin, RP ID, flags, attestation
    R->>R: Store public key and activate
    R-->>U: Passkey added
~~~

### Necessary checks

- The challenge must match the pending transaction and be unused.
- The origin must belong to the allowlist; the RP ID hash must match the configured RP ID.
- User presence and user verification must satisfy policy.
- Attestation is processed per policy: some systems accept `none`; systems requiring specific devices must verify the corresponding attestation chain/metadata.
- The server stores only the public key and credential metadata, never the passkey's private key.
- Do not assume all synced passkeys reside on only one device or that signature counters always increment.

Passkeys provide strong phishing resistance via RP ID/origin binding, yet enrollment can still be hijacked if an attacker controls a sufficiently privileged session. Step-up via an existing factor, transaction binding, notifications, and secure recovery remain essential.

## 8. Enrolling push authenticators

Push MFA uses an app bound to the account to receive verification requests. Enrolling a push device must prove the new device is genuinely controlled by someone authorized to modify the account.

A typical process includes:

1. The user installs the official authenticator app and initiates device binding from a stepped-up session.
2. The app generates a device key or registration credential per protocol.
3. The server creates a challenge/transaction and sends time-limited binding info.
4. The app proves control of the key or registration token.
5. The server verifies the device, binds the public key/device binding to the principal, and activates it.
6. The user labels the device; the server sends an authenticator-added notification.

Never treat a sent or received push as approval. To mitigate MFA fatigue:

- Rate-limit push requests and apply cooldowns.
- Use number matching or intent confirmation where appropriate.
- Display enough context for users to recognize anomalous requests.
- Provide a button to deny/report uninitiated requests.
- Disallow push enrollment based solely on a stale session or weak verification code.

## 9. Enrolling SMS and email OTP

When a system permits SMS/email as a supplemental verification method, control over receiving codes on the new channel must be verified before activation.

### Enrollment flow

1. The user enters the new phone number or email.
2. The server normalizes and validates format, throttling code dispatches.
3. Generate a random OTP bound to account, purpose, and transaction; store a verifier with expiration.
4. Send the OTP to the new channel.
5. The user enters the code; the server checks correctness, expiration, non-reuse, and remaining attempts.
6. Activate the binding if policy permits and notify the account owner.

### Limitations

- SMS is susceptible to SIM swap, forwarding, or phishing.
- Email depends on mailbox security; if the mailbox is also the sole recovery channel, risk concentrates.
- Short OTPs require rate limits per account, transaction, source, and device.
- Never reveal whether an email/phone number already exists on another account.
- Do not allow changing a contact channel and immediately using that newly changed channel to prove ownership of the old account.

Phone numbers/emails are code-delivery channels, not legal identity proofs. Evaluate their assurance across the entire MFA and recovery policy.

## 10. Recovery codes and backup factors

Users can lose devices or lose access to their authenticator. Therefore, the enrollment flow should prepare backup methods right when enabling MFA.

Recovery codes can be designed as follows:

- Generate a set of random codes with sufficient entropy; each code is single-use.
- Display after successful enrollment and instruct the user to store them safely.
- The server stores an appropriate verifier/hash instead of plaintext wherever possible.
- When used, consume the code atomically to prevent replay.
- When generating a new set, invalidate all old codes.
- Notify when a recovery code is used or the set is regenerated.

Recovery codes are backup credentials and should not be substantially weaker than the account's protection level. Never store codes in the same account's email, unprotected screenshots, or shared files. Never use easily researched security questions to disable MFA.

Other backup methods may include a second passkey, a backup security key, or an identity-verified and approved recovery workflow. Each method must have clear assurance, limits, and auditing.

## 11. Replacing, adding, and removing factors

Enrollment does not end when the first factor is added. Users need to manage the authenticator lifecycle:

### Adding a backup factor

- Require re-authentication with an active factor.
- Create a dedicated transaction for the new authenticator.
- Verify control before activation.
- Notify the account owner and update inventory.

### Replacing a device

If the user still has a valid factor, re-authenticate and then enroll the new device. Once the new factor is working, the user can revoke the old device. Never remove the old factor before the new factor is verified, unless an incident mandates immediate revocation.

### Removing a factor

- Require sufficiently strong step-up.
- Verify the account retains suitable login/recovery methods.
- Disallow removing the last factor if doing so leaves the account unable to authenticate per policy.
- For sensitive accounts, additional approval or a waiting period may be needed for high-risk changes.
- Send notifications and log audit events.

### When compromise is suspected

Revoke unrecognized authenticators and related sessions/tokens, and inspect changes to recovery email/phone and newly created credentials. Reset root credentials if there are signs of exposure; then re-enroll using a trustworthy recovery workflow.

## 12. Attacks targeting MFA enrollment

| Risk | Scenario | Mitigations |
| --- | --- | --- |
| **Enrollment hijacking** | Attacker hijacks weak session and adds their authenticator. | Step-up with existing factor, risk assessment, notifications, and session revocation. |
| **CSRF** | External page triggers factor add/remove via victim's cookie. | CSRF tokens, Origin/Referer, `SameSite`, and server-side permission checks. |
| **IDOR/account substitution** | Client swaps account/tenant ID to misbind credential. | Derive principal from session; check authorization on every request. |
| **QR/secret leakage** | TOTP secret exposed via logs, screenshots, or support. | Never log/cache, display only in the right session, and verify before activation. |
| **OTP brute force** | Attacker guesses verification codes. | Short TTL, attempt limits, multi-dimensional rate limits, and monitoring. |
| **Replay** | Resubmitting already-used OTP or WebAuthn response. | Single-use challenges/codes, atomic consumption, and TTL. |
| **MFA fatigue** | Continuous pushes to trick victim into accidental approval. | Cooldowns, number matching, context, and reporting unrecognized requests. |
| **Recovery bypass** | Weak email/security questions used to enroll a new factor. | Commensurate recovery assurance, strong backup codes, and auditing. |
| **Delete-last-factor** | Attacker deletes the last factor after hijacking a session. | Step-up, require alternative method, alerts, and risk-based delays. |
| **Race conditions** | Two concurrent requests activate or consume the same challenge. | Atomic transactions, unique constraints, and controlled state transitions. |
| **Downgrade** | Attacker forces user to switch to weaker SMS/email. | Assurance floor, change approval, and no silent fallbacks. |
| **Support impersonation** | Attacker poses as employee asking helpdesk to add a factor. | Independent verification workflow, dual control, and support auditing. |

**Fallback is part of the MFA policy.** If a system advertises phishing-resistant passkeys yet falls back to password-only login whenever passkeys fail, attackers will target the weakest branch. Every backup method must be evaluated under the same threat model.

## 13. Pseudocode: enrolling TOTP with pending state

The following snippet describes processing order and invariants. This is pseudocode, not a production implementation:

~~~text
beginTotpEnrollment(session):
    account = requireValidSession(session)
    require account.active
    require canManageAuthenticators(account, session)
    require recentStepUpWithExistingFactor(account, session)
    require abusePolicyAllows(account)

    tx = createPendingTransaction(
        accountId = account.id,
        tenantId = account.tenantId,
        sessionId = session.id,
        purpose = "enroll_totp",
        secret = secureRandomTotpSecret(),
        expiresAt = shortExpiry()
    )

    return showProvisioningQrOnce(tx.secret)

confirmTotpEnrollment(session, transactionId, code):
    account = requireValidSession(session)
    tx = loadPendingTransaction(transactionId)
    require tx.accountId == account.id
    require tx.tenantId == account.tenantId
    require tx.sessionId == session.id
    require tx.purpose == "enroll_totp"
    require tx.notExpired and not tx.consumed
    require tx.attemptsRemaining

    if not verifyTotp(tx.secret, code, allowedTimeWindow):
        incrementAttemptsAtomically(tx)
        return genericFailure()

    atomically:
        consumeTransaction(tx)
        storeProtectedTotpBinding(account.id, tx.secret, status="active")

    notifyAccountOwner("MFA method added")
    return enrollmentSuccess()
~~~

Real implementations must use a trusted TOTP library, encrypt secrets at rest, limit attempts, and prevent replay and race conditions. Display the QR exactly once in the appropriate transaction; never log the secret. If the database commit fails, never report success or leave a partially active record.

## 14. Testing enrollment

| Scenario | Expected result |
| --- | --- |
| Valid session, step-up satisfied | Can initiate pending transaction. |
| Expired session or locked account | Cannot start or complete enrollment. |
| Client alters account ID/tenant ID | Server rejects or ignores client values; never binds to wrong principal. |
| Incorrect or expired TOTP | Not activated; attempt counter increments. |
| Valid TOTP but transaction already consumed | Replay rejected. |
| QR displayed but not yet verified | Factor remains pending, unusable for login. |
| Invalid WebAuthn origin/RP ID/challenge | Registration response rejected. |
| Push merely sent | Not active until device proves binding and user completes required step. |
| OTP sent to new phone/email but not entered correctly | Channel not activated. |
| Two concurrent confirm requests on the same transaction | Only one request commits. |
| Recovery code already used | Rejected on subsequent use. |
| User removes the last factor | Blocked or requires sufficiently trusted backup method. |
| Database/IdP error during verification | Factor not activated fail-open. |
| New factor added successfully | Audited and secret-free notification sent. |

### Experience and operations testing

- Users understand how to store recovery codes before finishing setup.
- Users can cancel a pending transaction and restart when a challenge/QR expires.
- Support staff cannot view TOTP secrets, OTPs, or recovery codes.
- The UI clearly displays method, device label, and registration timestamp.
- Notifications contain no QRs, secrets, OTPs, or tokens.
- Logs distinguish success, failure, expiration, rate limiting, and system errors without logging raw secrets.

## 15. MFA enrollment design checklist

- [ ] Define factors, assurance levels, and required phishing resistance.
- [ ] Verify principal and permission to modify credentials before enrollment.
- [ ] Require re-authentication/step-up based on sensitivity and risk.
- [ ] Bind the transaction to account, tenant, session, purpose, and expiry.
- [ ] Generate secrets/challenges with a CSPRNG and prevent replay.
- [ ] Transition to active only after the server verifies proof from the authenticator.
- [ ] Keep TOTP secrets, QRs, OTPs, and recovery codes out of logs/analytics.
- [ ] Verify WebAuthn challenge, origin, RP ID, user presence/verification, and attestation per policy.
- [ ] Enforce rate limits, intent confirmation, and channel controls on push/SMS/email.
- [ ] Provide sufficiently strong, single-use, protected recovery codes or backup methods.
- [ ] Ensure fallbacks do not silently lower the minimum assurance level.
- [ ] Audit, notify, and support revocation when adding/removing/replacing factors.
- [ ] Test CSRF, IDOR, replay, race conditions, timeouts, and dependency failures.
- [ ] Define session/token policies after adding or revoking a factor.

## 16. Self-check questions

**Question 1.** Why shouldn't the server mark TOTP active immediately when displaying the QR?

**Hint:** The QR only holds the provisioning secret; it does not yet prove the user added the exact secret into their authenticator. A valid code must be verified before activation.

**Question 2.** Why does adding a passkey require step-up even though the user is already logged in?

**Hint:** The current session may be stale or compromised. Adding a passkey creates a new login path, so the requester must prove authority to modify the account.

**Question 3.** How does TOTP differ from WebAuthn in phishing resistance?

**Hint:** TOTP codes can be relayed while still valid; WebAuthn binds proof to origin/RP ID and resists phishing far better when properly implemented.

**Question 4.** If a user loses their MFA device, should MFA be disabled solely based on email and username?

**Hint:** No. Requires a sufficiently trustworthy, abuse-resistant, audited, and notified recovery workflow.

**Question 5.** Why must pending enrollment bind to an account derived from the server?

**Hint:** Prevents the client from swapping account/tenant to attach an attacker's factor to a victim's account.

**Question 6.** Why must two concurrent confirmation requests be tested?

**Hint:** If challenge consumption and credential commit are not atomic, both requests may pass or create duplicate bindings.

**Question 7.** Why should SMS/email OTP not be described as a phishing-resistant method?

**Hint:** Codes can be entered by the user into a fake site and relayed; the channel also depends on carrier/mailbox security.

## 17. Takeaways

**MFA enrollment is the process of binding a new credential to an account and must be protected as a security-modifying operation.** The server must verify the account owner, require appropriate step-up, create a pending transaction bound to the right principal/tenant/session, verify control over the authenticator, and only then activate atomically. TOTP, passkeys, push, and SMS/email differ in assurance and phishing resistance; recovery codes, device replacement, factor removal, fallbacks, and notifications are all part of the enrollment lifecycle. Good design prevents attackers from adding their own factors while enabling legitimate users to safely maintain and recover access.
