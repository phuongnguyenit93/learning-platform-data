# Credential Activation

## 1. What Is Credential Activation?

**Credential activation** is the process of transitioning a credential from a created or issued state—where it is not yet permitted for use—into an active state for authenticating a principal. Activation confirms that the credential has been configured for the intended account, that the user or device controls the authenticator, and that all mandatory security preconditions have been met.

A credential can be a password, passkey, security key, TOTP authenticator, push device, client certificate, or workload key. Activation mechanisms vary by credential type, but each must answer three questions: which principal is the credential bound to, who is allowed to complete activation, and what evidence does the system rely on to trust that credential.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, credential activation bridges identity proofing, account lifecycle, authentication factors, passkeys, certificates, sessions, and recovery. Creating a credential record in the database does not mean the credential is safe to use. If an activation link is stolen, someone else could register their own authenticator onto the victim's account and seize control of the account from the very start.

After this lesson, learners will be able to:

- Distinguish credential issuance, enrollment, activation, and authentication.
- Design an activation ceremony that binds a credential to the right principal.
- Protect activation tokens, challenges, QR codes, and delivery channels.
- Apply appropriate activation flows for passwords, passkeys, MFA, certificates, and devices.
- Verify proof of possession and enrollment preconditions.
- Manage pending, active, suspended, revoked, and expired states.
- Handle failed activations, retries, recovery, and security notifications.
- Test for replay, account binding flaws, phishing, race conditions, and credential takeover.

## 2. The Credential Lifecycle and Where Activation Fits

The credential lifecycle manages a credential from creation until expiration or revocation. Activation is one phase within that lifecycle.

| Phase | Meaning | Example |
| --- | --- | --- |
| **Provisioning / issuance** | Creating or distributing a credential or the information needed to enroll one | Generating an invitation, issuing a certificate request, or creating an enrollment record |
| **Enrollment** | Collecting the public key, verifier, or authenticator details to manage | Registering a passkey, TOTP seed, or public certificate |
| **Activation** | Verifying binding and prerequisites, then enabling the credential for use | Confirming a newly registered passkey, activating a hardware token |
| **Authentication** | Using an active credential to prove control | Signing a WebAuthn assertion, entering a password, or generating a TOTP code |
| **Rotation / replacement** | Replacing an old credential with a new one | Replacing a certificate or adding a new passkey |
| **Suspension** | Temporarily halting a credential upon suspicion or administrative request | Temporarily locking a misplaced security key |
| **Revocation / deletion** | Revoking permission to use the credential | Removing a passkey, revoking a certificate |
| **Expiration** | Credential expires according to policy | Certificate expiration, activation code TTL expiration |

Systems may combine enrollment and activation into a single transaction. Even when combined, keep the logical conditions distinct: credential material has been received, binding has been verified, and the active state is persisted only when all mandatory steps succeed.

### 2.1. Issuance Is Not Activation

For example, a system generates an invitation token for a new hire. That token only permits starting the enrollment flow within a time window. It is not yet a password, passkey, or official login credential. Similarly, generating a certificate request does not mean the certificate has been issued, trusted, and installed on the intended device.

Do not grant access merely because a credential record exists. The backend must enforce the credential's active state and policy during authentication.

### 2.2. Activation Is Not Ongoing Authentication

Activation sets up or unlocks a credential for future use. Authentication uses an active credential during a login or transaction. A user can complete passkey activation today and use that passkey many times afterward.

One successful activation does not automatically prove all subsequent logins are valid. Every authentication still requires a challenge, signature/verifier verification, session policy, and authorization.

## 3. Trust Binding: Tying a Credential to the Right Principal

The core risk of activation is binding a valid credential to the wrong account. An attacker could hijack another person's activation link, alter the recipient, or exploit a race condition to register an authenticator onto a principal they do not control.

An activation flow must bind:

- **Principal:** the subject/account resolved from a trusted source.
- **Credential type:** the allowed authenticator type for registration.
- **Enrollment transaction:** a unique transaction ID and server-side state.
- **Initiator:** the person or system requesting activation.
- **Proof of control:** evidence that the actor controls the authenticator or approved channel.
- **Policy:** requirements for identity proofing, reauthentication, MFA, or approval.
- **Expiry:** completion deadline.
- **Context:** the appropriate tenant, issuer, relying party, device, or environment.

Do not accept and trust a subject ID, email, tenant ID, or credential owner submitted by the browser. The server must retrieve the principal from the previously created and approved invitation transaction.

~~~mermaid
flowchart TD
    A[Request to create credential] --> B[Resolve principal from trusted source]
    B --> C[Create enrollment transaction]
    C --> D[Distribute challenge / activation token]
    D --> E[User proves control]
    E --> F[Validate authenticator and binding]
    F --> G{Policy and proof satisfied?}
    G -- No --> H[Keep pending or cancel transaction]
    G -- Yes --> I[Consume challenge atomically]
    I --> J[Mark credential active]
    J --> K[Audit and notification]
~~~

### 3.1. Account and Tenant Binding

In multi-tenant systems, credentials must be bound to the right principal within the right tenant. The same email address may appear across multiple organizations; do not use email as the sole identifier to select an account.

For federated identities, mapping must rely on issuer and subject per contract. For internal accounts, use a stable internal subject ID. If a credential is shared across multiple accounts or users, establish an explicit ownership model and policy; do not create implicit bindings based on the currently logged-in device.

### 3.2. Reauthentication Before Adding a Credential

Adding a password reset method, passkey, or new MFA factor can change how an account is recovered. Therefore, an already signed-in user must prove control over the current account before enrolling an additional credential.

For high-risk actions, policy may require:
- Reauthentication with an existing credential.
- Step-up with MFA or a phishing-resistant method.
- Verification via an independent, previously registered channel.
- Administrator or sponsor approval.
- Notification to existing channels after activation.

Do not allow a weak or freshly recovered session to add a strong authenticator and immediately remove all previous credentials without controls.

## 4. Activation Ceremony

An **activation ceremony** is the sequence of steps executed by the user, client, authenticator, and server to establish a credential. A well-designed ceremony is clear, verifiable, and does not rely on shared secrets or out-of-band actions that lack binding.

General steps:

1. Identify the principal and check account status.
2. Verify that the requester is authorized to activate the credential.
3. Create an enrollment transaction and random challenge.
4. Distribute activation details over a policy-approved channel.
5. The user performs the action on the authenticator.
6. The server validates the proof, challenge, origin/issuer, or corresponding data.
7. Verify the credential is not already registered to another principal if policy requires uniqueness.
8. Consume the transaction once and record the credential in the active state.
9. Send notifications and persist an audit event.
10. Invalidate activation tokens, challenges, and temporary data no longer needed.

### 4.1. Activation Tokens

An activation token is a temporary credential permitting continuation of enrollment. It must be protected like a bearer secret:

- Generated via a cryptographically secure random generator.
- High entropy and unpredictable from user ID or timestamp.
- Short-lived with a restricted purpose.
- Bound to the principal, credential type, and enrollment transaction.
- Single-use; consumption must be atomic.
- Store a hash/HMAC server-side where appropriate; avoid storing raw tokens unnecessarily.
- Never log tokens in application logs, analytics, referrers, or crash reports.
- Revocable when a user reports a leaked link or requests a new link.

Tokens in URLs can leak into browser history, proxy logs, or `Referer` headers. Use HTTPS, set an appropriate `Referrer-Policy`, avoid loading third-party resources on the activation page, and exchange the token for server-side state as soon as it is validated. Avoid keeping the token in the URL once the transaction is established whenever possible.

### 4.2. One-Time Use and Race Conditions

Two concurrent requests could validate the same activation token before either consumes it. If check and update are not atomic, the same token could activate two credentials or create two principals.

Use a database transaction or conditional update so only one request transitions the enrollment from pending to consumed/active. Subsequent duplicate requests must be rejected or return the already-completed state without repeating side effects.

### 4.3. Distribution Channels

The activation delivery channel depends on the assurance level and account type:

| Channel | Appropriate When | Limitations |
| --- | --- | --- |
| **Verified email** | Low- or medium-risk onboarding with clear recipient binding | Mailbox may be compromised or forwarded |
| **SMS/voice** | Confirming phone number access in permitted flows | SIM swap, number recycling, and interception |
| **In-person handoff** | Hardware credentials or privileged environments | Requires recipient verification and handoff audit |
| **Administrator/sponsor workflow** | Employees, contractors, or organization-managed devices | Insider risk and mistaken approval |
| **Existing authenticated session** | User already strongly authenticated adding a credential | Session may be hijacked; requires reauthentication/step-up |
| **Device management channel** | Certificates or workload/device credentials | Enrollment agent and management plane must be protected |

Do not use the same weak channel to create an account, confirm identity, and activate a privileged credential if the threat model requires independent evidence.

## 5. Password Activation

Password activation typically allows users to set an initial password or replace a temporary password with a secret of their own choosing.

A typical workflow:

1. Verify the enrollment/activation transaction and principal.
2. Check that the user is not locked and the transaction has not expired.
3. Receive the password over TLS.
4. Check the password policy and blocklists of common/breached passwords.
5. Hash using an appropriate password hashing scheme with a unique salt and configured cost factors.
6. Store the credential verifier and mark the credential active in the same logical transaction.
7. Invalidate the activation token.
8. Send a notification that the password has been set.

Never store passwords in plaintext, never use reversible encryption for support convenience, and never use a fast standalone hash like SHA-256 for password storage. Use dedicated password hashing such as Argon2id, scrypt, or bcrypt per current recommendations and platform capabilities; parameters should be benchmarked and updated over time.

### 5.1. Temporary Passwords

If an organization issues a temporary password, it must have a short lifetime, be distributed over a protected channel, and require replacement per policy. However, a temporary password is still a stealable secret; do not send the password and username together over the same unprotected channel.

Avoid predictable patterns like dates of birth, employee IDs, or company names. It is better to let users set their own password through a protected activation transaction, or prefer passkeys when appropriate.

### 5.2. Password Activation Does Not Strongly Prove Identity

Someone who sets a password proves they had access to the activation flow at that moment. If the activation flow relies on a weak email or a forwarded invitation, the new password may be bound to the wrong person's account. Identity proofing and account binding must be addressed before or during the ceremony per risk policy.

## 6. Passkey and WebAuthn Activation

Passkey enrollment generates a key pair: the private key resides in the authenticator, and the public key is stored by the relying party. Activation completes when the server verifies the registration response and saves the credential bound to the correct account.

A basic WebAuthn flow:

1. The user is already signed in or has completed onboarding proofing.
2. The server generates a random challenge bound to the principal and transaction.
3. The client invokes WebAuthn credential creation with the RP ID, user identity, and policy-permitted options.
4. The authenticator generates a credential key pair and returns an attestation/registration response.
5. The server verifies the challenge, origin, RP ID hash, type, credential ID, and signature/attestation per policy.
6. The server stores the public key, credential ID, and required metadata; it never receives or stores the private key.
7. The server consumes the challenge and transitions the credential to active.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Authenticator
    participant S as Relying Party Server
    U->>B: Choose to add passkey
    B->>S: Request registration options
    S-->>B: Challenge + RP/user options
    B->>A: WebAuthn create()
    A->>A: Generate key pair and user verification
    A-->>B: Attestation / credential response
    B->>S: Submit registration response
    S->>S: Verify challenge, origin, RP ID, and response
    S->>S: Store public key + credential ID
    S-->>B: Activation succeeded
~~~

### 6.1. Validating the Registration Response

The server must verify per WebAuthn:
- The challenge matches and has not been used.
- The origin is in the RP's exact allowlist.
- The RP ID hash matches the expected RP ID.
- The type and client data match the ceremony type.
- The credential ID does not collide or belong to another account per policy.
- Attestation is evaluated per trust policy; do not assume all attestations must be trusted or all authenticators provide the same assurance.
- User verification satisfies requirements if policy requires it.
- The algorithm and key type are in the allowlist.
- The enrollment transaction is still pending and bound to the right principal.

Do not implement WebAuthn verification by merely reading client-side JSON. Use a maintained, specification-compliant server-side library.

### 6.2. Attestation and User Verification

Attestation can provide details about the authenticator model or provenance depending on format and trust metadata. Depending on the product, an RP can use attestation to enforce device policies. Many consumer services do not need to identify specific models and may accept `none` attestation.

User verification (UV) is the step where the authenticator locally verifies the user, such as via device PIN or biometrics. It differs from user presence and from identity proofing. The RP must check the corresponding flag in authenticator data if policy requires UV.

### 6.3. Synced and Device-Bound Passkeys

Passkeys may be synced across a provider ecosystem or bound to a specific device/security key. Synced models improve usability, but organizations must understand credential recovery, ecosystem accounts, and sync behavior. Do not assume all passkeys are hardware-bound or carry identical assurance.

If sensitive data requires a managed hardware authenticator, policy must enforce attestation/managed device verification and an appropriate issuance process. Do not infer that property just because the UI shows a passkey icon.

## 7. MFA and Authenticator Activation

MFA enrollment may include TOTP, push authenticators, security keys, SMS, or other methods. Activation must prove the user controls the new method and bind it to the right account.

### 7.1. TOTP Activation

For TOTP:
1. The server generates a random secret for the account and enrollment transaction.
2. Display the QR code/`otpauth` URI over TLS in a verified session.
3. The user scans it with an authenticator app.
4. The user enters the current code.
5. The server checks the code against the secret and allowed time window.
6. If valid, the server activates the factor and stores the encrypted secret.
7. The enrollment QR/secret is removed from display state and never logged.

Do not mark TOTP active merely upon displaying the QR code. The user might not have scanned it or may have scanned it incorrectly. Require proof via a valid code before activation.

The TOTP secret must be protected because the server needs to compute codes to verify them. Encrypt at rest, separate key management, restrict read access, and never log the secret. Do not apply one-way password hashing to a secret that the server must read back for verification.

### 7.2. Push Authenticator Activation

Push enrollment may require installing an app, linking a device, and confirming a pairing code. Activation must bind device registration to the account and transaction. Pairing codes must be random, short-TTL, single-use, and must not allow an attacker to enroll a device onto another account merely by knowing a code.

After activation, push notifications must display sufficient context for the user to recognize the request. Number matching or explicit challenges help mitigate MFA fatigue and push bombing. Push approval does not inherently resist phishing if a user is tricked into approving.

### 7.3. Security Keys

FIDO2/WebAuthn security keys are typically enrolled through the passkey/security key ceremony. If the organization issues physical keys, record the handoff, serial/asset reference if applicable, recipient, and status. A serial number is not a credential and does not replace cryptographic proof.

If multiple factors or backup factors are required, activation must verify each factor separately. Do not treat adding a phone number as a recovery channel as equivalent to activating strong MFA.

### 7.4. Recovery Codes

Recovery codes are backup credentials. When issuing them:
- Generate codes with sufficient entropy.
- Display them only once after authentication.
- Store an appropriate verifier/hash for checking; do not store plaintext.
- Make each code single-use and consume atomically.
- Warn the user to store them safely.
- Allow generating a new set and revoking the old set via a reauthentication flow.
- Audit issuance and usage events without logging the code values.

## 8. Certificate and Device Credential Activation

Certificate-based authentication typically involves generating a key pair, submitting a Certificate Signing Request (CSR), verifying the requester, issuing the certificate, and installing it on the device/workload.

A typical process:

1. Identify the principal or device/workload identity from a managed source.
2. Generate the key pair in a TPM, secure enclave, HSM, or appropriate keystore.
3. Generate a CSR containing the public key and subject/SAN per policy.
4. The Registration Authority verifies the requester, device posture, tenant, and issuance authorization.
5. The CA issues a certificate with appropriate subject, SAN, key usage, extended key usage, and validity.
6. The certificate is installed into the keystore; the private key does not leave the protected boundary if architecture supports it.
7. The client performs a handshake or proof-of-possession.
8. The server/PKI records the active status and maps the certificate to the principal.

### 8.1. Do Not Confuse the Certificate with the Private Key

A certificate contains the public key and CA-signed metadata. The private key is the secret used to prove control. Activation must confirm the device holds the corresponding private key, not merely that it received the certificate file.

Do not send private keys over email or tickets. If the private key is generated on the device, prefer non-exportable keys when the threat model demands it. A CSR carries only the public key and requested attributes; the CA must validate subject/SAN and issuance authorization.

### 8.2. Device Binding

For device credentials, specify what the credential binds to:
- A specific user.
- A managed device.
- A workload/service.
- A specific tenant or environment.

Do not automatically transfer a certificate from one device to another. When a device is lost, replaced, or retired, revoke the certificate and associated sessions/credentials per policy.

## 9. State Machine and Activation Status

A state model helps prevent the use of unverified credentials.

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Active: Proof and policy satisfied
    Pending --> Expired: TTL expired
    Pending --> Revoked: Enrollment cancelled
    Active --> Suspended: Risk / temporary lock
    Suspended --> Active: Reviewed and re-enabled
    Active --> Revoked: Revoked
    Active --> Expired: Expired
    Expired --> [*]
    Revoked --> [*]
~~~

| State | Meaning | Usable for Authentication? |
| --- | --- | --- |
| **Pending** | Enrollment created but proof not yet completed | No |
| **Active** | Activation succeeded, permitted by policy | Yes, per policy |
| **Suspended** | Temporarily halted due to risk, admin, or user request | No |
| **Expired** | Credential or enrollment validity period elapsed | No |
| **Revoked** | Permanently revoked or requires re-enrollment | No |
| **Compromised** | Signs of exposure or loss of control | No; requires incident/recovery |

Do not allow transitioning from pending to active based solely on a client flag. State transitions must be decided server-side after proof verification. For recoverable credentials, re-enabling requires a clear verification and audit process.

## 10. Activation Failures, Retries, and Idempotency

Activation may fail because a user enters a wrong OTP, closes the browser, uses an unsupported authenticator, the CA rejects a CSR, the network drops, or a token expires.

Design requirements:
- Assign every enrollment a unique transaction ID.
- Retries must not unintentionally create multiple active credentials.
- Rate-limit attempts and challenge issuance.
- Distinguish transient errors from permanent errors.
- Do not leak secrets or sensitive details in error messages.
- Allow cancelling and creating a new enrollment after verifying the principal.
- Consume tokens/challenges atomically.
- Clean up expired pending enrollments.
- Audit failure reasons using safe reason codes.

Example pseudocode:

~~~text
function activateCredential(request):
    tx = loadEnrollmentTransaction(request.transactionId)
    require(tx.status == "pending")
    require(tx.expiresAt > serverNow())
    require(tx.principalId == authenticatedPrincipal())
    require(tx.credentialType == request.credentialType)

    proof = verifyCredentialProof(request, tx.challenge)
    require(proof.valid)

    beginTransaction()
      consumeChallengeOnce(tx.id)
      ensureCredentialNotConflicting(proof.credentialId, tx.principalId)
      saveCredential(tx.principalId, proof.publicMaterial, status="active")
      markEnrollmentCompleted(tx.id)
      appendAuditEvent("credential_activated", tx.id)
    commitTransaction()

    notifyPrincipal(tx.principalId)
~~~

This pseudocode illustrates concepts only. Production implementations must handle concurrency, rollbacks, outbox/notification delivery, key management, and protocol-specific verification libraries.

### 10.1. Partial Failures

If a credential has been persisted as active but sending the notification fails, do not create a second credential on retry. Use a transactional outbox or separate notification state to retry delivery without repeating activation.

If enrollment fails after the CA issues a certificate but before the device installs it, implement a revocation/cleanup workflow or state-tracked resumption. Do not leave orphaned certificates active indefinitely.

## 11. Activation and Account Recovery

Activation and recovery are closely linked because a new credential can become the sole path to regain access to an account.

Principles:
- Require sufficiently strong evidence before adding a recovery credential.
- Notify previously registered channels when a new credential is added.
- Apply a delay or restrict sensitive actions after activation depending on risk.
- Do not allow an email/phone newly added in a suspicious session to serve as sole recovery proof.
- Allow users to report unauthorized credential additions.
- Revoke newly added credentials and associated sessions when fraudulent activation is confirmed.
- Retain credential history for investigation and to prevent improper identifier reuse.

If a user loses all credentials, recovery requires an appropriate identity proofing workflow. Never bypass activation policy merely because a support agent wants to help a user log in quickly.

## 12. Notifications and Audit

After a credential is activated, the user should be notified of the credential type, timestamp, and enough identifying device/characteristic details without exposing secrets.

Notifications may include:
- The credential type just added.
- Device name or user-assigned label.
- Timestamp and approximate location if policy allows, noting that location may be imprecise.
- Instructions if the user did not perform the action.
- How to revoke the credential or contact support via the official domain.

Never include private keys, TOTP seeds, recovery codes, or activation tokens in notifications. Avoid unprotected sensitive action links; if a revoke button is provided, require reauthentication and anti-CSRF checks.

Audit events should record:
- Principal reference and internal credential ID.
- Credential type and enrollment transaction ID.
- Request source and appropriate issuer/tenant/device context.
- Creation, activation, or failure timestamps.
- Proof method and policy decision.
- Actor/service that performed the action.
- Outcome and reason code.

Never log passwords, activation tokens, private keys, TOTP seeds, recovery codes, full certificate private material, or session cookies. Apply appropriate masking, access controls, and retention.

## 13. Threat Model for Credential Activation

| Threat | How It Happens | Controls |
| --- | --- | --- |
| **Activation link theft** | Attacker obtains link via email, browser history, or logs | Short TTL, one-time use, referrer policy, and transaction binding |
| **Wrong-account binding** | Attacker's credential bound to victim's principal | Server-side principal, reauthentication, and proofing |
| **Activation replay** | Reusing an already consumed token/challenge | Atomic consume, nonce, and expiry |
| **Phishing** | User tricked into entering secret or completing ceremony on fake domain | Passkey origin binding, clear domain, and training |
| **MFA fatigue** | User approves unsolicited push enrollment/request | Number matching, rate limits, and context display |
| **QR/seed leakage** | TOTP QR or secret photographed or logged | TLS, short-lived enrollment, no-store, and redaction |
| **Credential collision** | Credential ID/key bound to multiple principals against policy | Uniqueness checks and transactions |
| **Race condition** | Concurrent requests activate the same transaction | Database transactions and conditional state transitions |
| **Device substitution** | Certificate/token installed on a different device | Device binding, key attestation/management per policy |
| **Insider activation** | Admin activates a credential for the wrong person | Separation of duties, approval, and audit |
| **Recovery takeover** | New credential creates a weak recovery path | Re-proofing, notifications, and delay/step-up |
| **Stale pending enrollment** | Old enrollment can still complete after account changes | TTL, revoking pending transactions, and state checks |

## 14. Example: New Employee Passkey Activation

A new employee has been verified by HR and their account has been created in a scheduled state. On their start date, the user opens the invitation to set up a passkey.

Flow:

1. The identity platform verifies the joiner transaction is still valid, matches the principal, and has reached the start date.
2. The user completes the onboarding verification step per policy.
3. The server creates a WebAuthn challenge bound to the subject ID, RP ID, and enrollment transaction.
4. The browser invokes the authenticator to create a passkey.
5. The authenticator generates the private key in a protected environment and returns public credential data.
6. The server verifies the challenge, origin, RP ID hash, credential ID, and user verification.
7. The server checks that the credential is not bound to another principal per uniqueness policy.
8. The transaction is consumed once; the passkey transitions to active.
9. The account is activated if other conditions such as start date, approval, and MFA policy are satisfied.
10. The user receives a notification that the passkey was added and can use it for the next login.

If the browser closes after the authenticator generates the key but before the server receives the response, the enrollment may remain pending or failed. The user can start a new transaction; never infer a credential is active merely because the device showed success.

~~~mermaid
sequenceDiagram
    participant U as Employee
    participant W as Browser
    participant RP as Identity Service
    participant A as Authenticator
    U->>W: Open invitation
    W->>RP: Confirm enrollment transaction
    RP->>RP: Check principal, start date, and policy
    RP-->>W: WebAuthn challenge + RP options
    W->>A: Create passkey
    A-->>W: Public credential response
    W->>RP: Submit registration response
    RP->>RP: Verify origin, RP ID, challenge, and UV
    RP->>RP: Consume transaction and store public key
    RP-->>W: Credential active
    RP-->>U: Security notification
~~~

## 15. Testing Credential Activation

| Test Case | Expected Result |
| --- | --- |
| Valid activation token, matching principal | Allowed to proceed with enrollment |
| Expired token | Rejected and requires a new transaction |
| Already used token | Does not activate a second time |
| Modified or guessed token | Rejected, rate-limited, and audited |
| Principal A's token used in B's session | Rejected |
| Mismatched tenant or credential type | Rejected |
| Two concurrent activation requests | Only one transaction completes |
| Wrong passkey challenge | Registration rejected |
| Wrong WebAuthn origin/RP ID | Rejected |
| Credential ID already bound to another account | Rejected or reviewed per policy |
| Required user verification missing | Not activated |
| Invalid or expired TOTP code | Not activated |
| TOTP secret displayed but unconfirmed | Remains pending |
| Certificate without proof of possession | Not activated |
| Expired certificate or untrusted issuer | Rejected |
| Notification fails after activation | Retry notification without creating duplicate credential |
| Account suspended during enrollment | Activation rejected |
| Invitation revoked | Pending transaction cannot complete |
| Recovery after credential activation | Separate proofing and policy enforced |
| Audit event | Contains no password, token, seed, or private key |

## 16. Review Checklist

| Question | Sign of Good Design |
| --- | --- |
| Is the principal resolved from a trusted source? | Owner is not accepted from the client |
| Does activation have its own transaction? | Clear ID, TTL, state, and purpose |
| Do tokens/challenges have high entropy? | CSPRNG, expiry, and single-use |
| Is the delivery channel aligned with risk? | Recipient binding and independent proof when needed |
| Is reauthentication required before adding credentials? | Current session meets policy |
| Is proof of possession verified? | Passkey assertion/registration, TOTP code, or certificate proof |
| Is WebAuthn fully validated? | Challenge, origin, RP ID, signature, and UV per policy |
| Are private keys protected? | Never sent to or stored on server when key belongs to authenticator |
| Are TOTP seeds protected? | Encrypted, key management, and log redaction |
| Are credential states explicit? | Pending is unusable; active only after proof |
| Are replay and race conditions prevented? | Atomic consume, uniqueness, and transactions |
| Are failures/retries idempotent? | No duplicate credentials created |
| Is recovery impact evaluated? | New credentials do not become a bypass |
| Are notifications and audits in place? | User alerted; logs contain no secrets |
| Is revocation/cleanup supported? | Expired pending and compromised credentials handled |
| Are negative cases tested? | Wrong principal, wrong origin, expired, replay, and concurrent requests |

### Self-Check Scenarios

**Scenario 1:** The server has created a pending passkey record. Can login with that credential be allowed yet?

**Answer:** No. The server must verify the registration response, challenge, origin, RP ID, and policy conditions before transitioning it to active.

**Scenario 2:** A user scans a TOTP QR code but has not entered a verification code. Should the factor become active?

**Answer:** No. The QR code only distributes the secret; the server must verify a valid code to prove the authenticator was configured properly.

**Scenario 3:** Employee A's activation link is opened in Employee B's session. Can the credential be activated for A?

**Answer:** Only if the transaction and proofing policy verify the right recipient; do not rely on B's session or browser-submitted principal data. If binding cannot be proven, reject it.

**Scenario 4:** A certificate has been signed by the CA, but the private key is not on the intended device. Is the credential active?

**Answer:** It should not be. Certificate issuance alone does not prove the device holds the corresponding private key; proof of possession and device binding are required.

**Scenario 5:** Two requests submit the same activation token almost simultaneously. Can both activate credentials?

**Answer:** No. State transitions and token consumption must be atomic; only one request may complete.

**Scenario 6:** Email notification fails after the credential becomes active. Should we roll back and create a different credential on retry?

**Answer:** Not by default. Activation and notification need separate states; retrying notification must not repeat credential creation.

## 17. Key Takeaways

**Credential activation is the step that verifies and opens a credential for use after issuance or enrollment.** It must bind the credential to the right principal, verify proof of control, protect activation tokens/challenges, and transition to active only after the server verifies all conditions.

Each credential type has its own ceremony: passwords require setting a secure verifier; passkeys require WebAuthn registration validation; TOTP requires code confirmation; certificates require proof of possession and a trust chain; devices require owner binding. Use explicit states, one-time transactions, idempotency, recovery controls, notifications, and auditing to prevent credentials from being activated erroneously or hijacked from the start.
