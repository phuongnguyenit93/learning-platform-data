# Binding Enrollment Transactions to Specific Accounts, Authenticators, and Purposes

**Authenticator enrollment/binding** is the process of establishing an association between **an account** and **an authenticator** so that the authenticator can generate proof in subsequent authentications. This is a high-risk operation: if an attacker manages to bind their own authenticator to a victim's account, subsequent authentications can become a nominally valid takeover path.

Displaying a QR code, asking the user to click "Add device," and saving a new credential is not enough. The system must guarantee **enrollment for the right account, the right authenticator, the right purpose, in the right session, and within the valid lifetime**. Each request must have server-controlled state, evidence, and activation conditions managed by the *verifier*.

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter of the **Multi-Factor Authentication (MFA)** security module. It describes general principles applicable to TOTP, WebAuthn/FIDO2, hardware keys, and push approval apps, independent of specific programming languages or platforms.

## 1. What Must Be Bound?

A secure enrollment transaction must establish at least the following bindings:

| Binding | Meaning | Risk If Missing |
| --- | --- | --- |
| **Account binding** | The new credential is bound to **the target account determined server-side**. | Credential added to another account due to session switching, request tampering, or identifier mix-up. |
| **Authenticator binding** | The device/app/key actually proves control of the credential to be enrolled. | Attacker supplies their own device ID, push token, or public key without verification. |
| **Purpose binding** | Request is restricted solely to **adding a factor**, **replacing a factor**, **recovery**, or a specific task. | A login challenge gets used to enroll, or a recovery privilege turns into administrative access. |
| **Session and initiator binding** | Request was created from a session authorized to operate on that account. | Another browser or session reuses an enrollment token to add a device. |
| **Lifetime and single-use** | Enrollment challenge/token is unexpired and neither completed nor cancelled. | Replay after enrollment finishes, or reusing leaked links/QRs. |
| **Assurance policy** | User reauthenticated or passed required checks before adding a new factor. | Someone holding only a leaked password adds a second factor themselves. |

The **three central bindings** of this lesson are **account – authenticator – purpose**. The remaining constraints prevent them from being swapped across sessions or over time.

### Distinguishing Three Identifiers

- **Account ID:** stable internal account identifier on the service side; never take it from an arbitrary browser-sent parameter and trust it blindly.
- **Enrollment transaction ID:** identifier for **one enrollment request**, carrying an expiration and state; distinct from an activated credential.
- **Credential ID:** identifier of the authenticator/credential post-enrollment, used to look up the public key, TOTP seed, or metadata needed for verification.

For example, the same `account-17` can enroll two FIDO2 keys—`credential-A` and `credential-B`—through **two distinct enrollment transactions**. Do not use one vague device identifier in place of all three identifier types.

## 2. Functional Model and Trust Boundaries

```mermaid
flowchart TD
    U["Account owner"] --> C["Client / browser holding session"]
    C --> I["IdP / Account Service"]
    I --> P["Enrollment Policy / Step-up"]
    P --> T["Enrollment Transaction Store"]
    I --> V["MFA Verifier"]
    V <--> T
    V <--> R["Credential Registry"]
    C <--> A["New Authenticator<br/>TOTP / FIDO2 / Push"]
    A -. "Proof of possession, registration<br/>via protected flow" .-> V
    V --> I
    I --> N["Audit & security notifications"]
```

Functions may reside in one system or across multiple services. What matters is **who holds decision authority**:

1. **Account service/IdP** determines whether the account and current session are authorized to request enrollment.
2. **Policy engine** demands reauthentication (*reauthentication/step-up*) based on privileges and risk level.
3. **Enrollment service/verifier** issues challenges, validates proof from the authenticator, and manages state.
4. **Credential registry** stores credentials in **active** state only after all conditions pass.
5. **Application (Relying Party – RP)** may delegate enrollment to an IdP, yet must understand the outcome and associated privileges.

**The client is never an absolute source of truth.** An `account_id` parameter, a "Verified" button, or a JSON payload claiming `verified=true` cannot replace server-side decisions.

## 3. Why Is Factor Enrollment a Sensitive Operation?

A normal sign-in uses an **already-trusted credential** to prove identity. By contrast, factor enrollment **creates a new authentication path for the future**.

### Typical Attack Path

```mermaid
flowchart LR
    A["Attacker knows victim's password"] --> B["Signs in passing first factor"]
    B --> C{"Does adding a new factor<br/>require strong reauthentication?"}
    C -->|No| D["Attacker enrolls their own authenticator"]
    D --> E["New credential is activated"]
    E --> F["Attacker can authenticate later"]
    C -->|Yes| G["Blocked when valid proof is missing"]
```

Even a system mandating MFA for sign-in can fail if **the factor management page**, **device-addition API**, or **lost-device recovery path** allows bypassing that requirement.

Hence, distinguish:

- **Authentication:** proving identity to create or elevate a session.
- **Enrollment:** registering a new authenticator for a verified identity.
- **Replacement:** replacing an existing authenticator, typically accompanied by revoking the old one.
- **Recovery:** regaining authentication capability when enrolled authenticators are unusable.
- **Authorization:** deciding who is permitted to enroll or change factors for which account.

These actions may share UI patterns yet **must never share privileges or challenges by default**.

## 4. Structure of an Enrollment Transaction

Enrollment transactions should be managed **server-side** with a durable record or equivalent state.

| Logical Field | Purpose |
| --- | --- |
| `transaction_id` | Random, unpredictable identifier for a single enrollment transaction. |
| `account_id` | Account determined server-side from session/authorization. |
| `initiator_session_id` | Bound to the initiating session; handled properly if session expires or is revoked. |
| `purpose` | E.g., `ADD_AUTHENTICATOR`, `REPLACE_AUTHENTICATOR`, or `RECOVERY_ENROLLMENT`. |
| `authenticator_type` | E.g., `WEBAUTHN`, `TOTP`, `PUSH`; cannot be swapped mid-flow. |
| `challenge` or `nonce` | Cryptographic random value tailored to the method's verification. |
| `created_at`, `expires_at` | Time limits for the entire workflow. |
| `required_assurance` | Policy on authentication recency, method used, UV, or extra approval. |
| `proposed_credential` | Public key/seed metadata awaiting verification, **not yet usable for sign-in**. |
| `status` | State `PENDING`, `VERIFIED`, `ACTIVE`, `EXPIRED`, `CANCELLED`, or `FAILED`. |
| `attempt_count` | Limits code guessing, device pairing tries, and request abuse. |
| `audit_context` | Minimal investigation metadata: initiator, timestamp, outcome, method. |

This is an **illustrative data model**, not a mandatory NIST/WebAuthn schema. Never store plaintext secrets, OTPs, session tokens, or biometric data in audit logs.

### Two Decisive Principles

**Never let the client re-pick the account at completion.** If the account was fixed when creating the transaction, the server must never switch credential ownership just because the completion payload contains a different `account_id`.

**Never switch purpose across steps.** A transaction created to add TOTP must not be used to replace an admin passkey; a restricted-privilege recovery transaction must not self-escalate into a privileged sign-in.

## 5. Transaction Lifecycle: From Request to Activation

```mermaid
stateDiagram-v2
    [*] --> PENDING: Create transaction after authz check
    PENDING --> PROOF_RECEIVED: Receive proof from authenticator
    PROOF_RECEIVED --> VERIFIED: Verification succeeds
    PROOF_RECEIVED --> PENDING: Invalid proof, attempts remain
    PENDING --> FAILED: Attempt limit exceeded
    PROOF_RECEIVED --> FAILED: Limit exceeded or policy violated
    PENDING --> EXPIRED: Expired
    PROOF_RECEIVED --> EXPIRED: Expired
    PENDING --> CANCELLED: User cancels / session revoked
    VERIFIED --> ACTIVE: Atomically write credential and close transaction
    VERIFIED --> CANCELLED: No longer eligible for activation
    ACTIVE --> [*]
    FAILED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

The diagram depicts logical states. Activating the credential and marking the transaction consumed must be **consistent and concurrency-safe**; two completion requests must never create two unintended credentials or share one enrollment token.

### Standard Workflow

1. **Initiate:** account owner requests adding a method in a valid session; service resolves account ID itself.
2. **Authorize:** verify eligibility to add a factor; require reauthentication/step-up if needed.
3. **Create transaction:** record account, purpose, authenticator type, challenge, TTL, and `PENDING` status.
4. **Provision/challenge:** supply required data to the authenticator over a secure channel without granting login rights to the pending credential.
5. **Collect proof:** receive an OTP proving seed possession or a verifiable WebAuthn/device response.
6. **Verify:** validate account, purpose, challenge, status, attempt count, session rights, and method requirements.
7. **Atomic activation:** create the active credential on the right account, consume the transaction, and prevent replay.
8. **Post-check:** send security notification, record audit, guide backup methods, and clean up incomplete enrollment sessions.

**Never activate a credential solely because the provisioning screen was opened** or the push gateway reported a notification sent.

## 6. Method-Specific Binding

All transactions need account/purpose binding, yet **proof of authenticator possession differs** by technology.

### 6.1. TOTP Enrollment

For TOTP (RFC 6238), the verifier generates a new **secret seed** for the exact account and transaction; the authenticator app imports the seed via QR or provisioning URI.

```text
Server creates transaction:
  account       = account-17
  purpose       = ADD_TOTP
  transaction   = enroll-opaque-01
  seed          = random secret used only for pending credential
  expires_at    = short policy lifetime
  state         = PENDING

User scans QR code into authenticator
          |
User enters displayed TOTP code
          |
Verifier checks code, transaction expiry, and attempt limit
          |
Valid   --> write active credential, close transaction
Invalid --> do not activate; enforce attempt limits
```

**Non-negotiable requirements:**

- Generate seeds from a cryptographic random source, **unique per credential**; never reuse seeds across accounts or failed transactions.
- QR/provisioning URIs **contain the sensitive seed**. Limit display and never push them into analytics, logs, tickets, or unintended URL history.
- Verify the test code against **the seed of the exact pending transaction**, never a seed from another account.
- Enforce **rate limiting** and a reasonable time window; a valid code for an expired transaction is still insufficient.
- If the transaction cancels/fails, **destroy the pending seed** per policy. A seed leaked during enrollment must not be reactivated.
- If multiple tabs open TOTP transactions simultaneously, confirm precisely **which transaction** is completing.

TOTP **is not origin-bound phishing-resistant**: codes can be captured and relayed by an attacker. For high-risk accounts, policy may require WebAuthn/FIDO2 or stronger authenticators instead of relying on TOTP alone.

### 6.2. WebAuthn/FIDO2 or Passkey Enrollment

In WebAuthn registration, the RP/verifier generates a random **challenge** and specifies the exact **RP ID**, allowed origin, account, and policy requirements. The authenticator creates a credential and returns registration data containing the **public key**, credential ID, authenticator data, and attestation details if present.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client / Browser
    participant RP as RP / IdP
    participant A as FIDO2 Authenticator
    U->>C: Add passkey
    C->>RP: Request enrollment in authorized session
    RP->>RP: Determine account, purpose, step-up
    RP-->>C: WebAuthn creation options + challenge
    C->>A: WebAuthn create() for RP ID
    A->>A: Create credential; enforce UP/UV per policy
    A-->>C: Credential ID + public key + authenticator data
    C->>RP: Send registration result
    RP->>RP: Verify challenge, origin, RP ID, flags, policy
    RP->>RP: Bind public key to exact account/transaction
    RP-->>C: Success, send security notification
```

**Verifier must validate:**

- Challenge matches **the credential creation transaction** and has not been consumed.
- Origin and **RP ID hash** conform to WebAuthn rules.
- Credential/attestation structural format validates properly per standard.
- Credential ID/public key are valid; **the private key is never sent** to the RP.
- **User Presence (`UP`)** and **User Verification (`UV`)** meet policy. If local user verification is required, request and verify `UV`.
- Authenticator attributes such as **`BE`/`BS`**, attestation, or hardware protection only when policy requires; never assume `BE=0` certifies high assurance by itself.
- Account and purpose have not changed between generating options and processing the registration response.

**Never treat merely receiving a public key as sufficient proof.** What matters is that the public key/credential was created during **the exact WebAuthn registration ceremony**, validated, and bound to the right account.

### 6.3. Push Approval Device Enrollment

For push-approval apps, two parallel aspects usually exist: **pairing the device** and **authorizing the device for approvals**.

- A device/installation ID or **push delivery token** only identifies a notification endpoint, **not proof of possessing the authenticator**.
- Issue a dedicated credential per install/device; if a private key is protected on-device, the verifier stores the public key and requires a signed challenge response.
- Pairing codes/QRs must be **random, expiring, single-use**, opening only that exact transaction.
- The new authenticator may need local user verification per policy before completing pairing.
- Post-pairing, the system sends a test challenge to confirm responses from the exact **device and account**, rather than trusting `delivered` from a push gateway.

**Number matching** can help users compare enrollment screens across primary and secondary devices, yet **short digits cannot be the sole proof of possession**. Where high assurance is required, cryptographic evidence and phishing-resistant enrollment workflows are needed.

## 7. QRs, Deep Links, and Cross-Device Enrollment

MFA enrollment may use a laptop as the **initiating device** and a phone as the **new authenticator**. This is where **account and purpose** mix-ups happen most easily: the phone might be signed into a different account, or a QR from an attacker's session might be handed to a victim to scan.

### Conceptual Secure Pairing Flow

```mermaid
sequenceDiagram
    actor U as User
    participant L as Laptop - Account A session
    participant S as Enrollment Service
    participant M as Mobile Authenticator
    U->>L: Choose add device for Account A
    L->>S: Create enrollment transaction after step-up
    S-->>L: Expiring, purpose-scoped pairing code/QR
    U->>M: Scan QR inside authenticator
    M->>S: Fetch transaction context over protected channel
    S-->>M: Display service, account hint, purpose
    U->>M: Inspect and confirm exact account/purpose
    M->>M: Create credential or prove possession
    M->>S: Proof bound to transaction
    S->>S: Verify & atomically consume transaction
    S-->>L: Confirm device added for Account A
```

To prevent **cross-account binding** and **QR phishing**:

1. **Clearly display service name and target account** on both screens using server-controlled data.
2. **Display explicit purpose**: "Add authenticator app," "Add passkey," "Replace device"—never a vague "Confirm."
3. Never let QRs/deep links carry **permanent credential-creation rights**; they only start/continue a time- and state-bound transaction.
4. The new authenticator must prove credential possession within **that exact transaction**, not merely scan the QR.
5. Never move the credential to **another account** if the phone is signed into a different account or the client submits a new account ID.
6. When a QR is exposed, expired, or consumed, the server must **reject replay**.
7. If the user cancels on the laptop, late responses from the phone **must not activate the credential**.

### Anti-Pattern to Avoid

A user has account A open, while another window is signed into account B. The app submits pairing results with a client-chosen `account_id=B`, and the server saves the credential under that field. Without checking against the original transaction, the credential gets bound to the wrong account.

**Correct approach:** the transaction created for **A** is the source of truth for the account. Every completion must cross-check A; reject inconsistent requests and start a fresh flow instead of "editing" the account on an existing transaction.

## 8. Protecting Transaction Purpose and Privileges

An enrollment request must not only match the right account: it must also match the **approved operation type**.

| Purpose | Typical Authority / Conditions | Must Never Escalate Into |
| --- | --- | --- |
| **`ADD_AUTHENTICATOR`** | Account owner with strong session authorized to add factors. | Altering account roles or revoking all other authenticators. |
| **`REPLACE_AUTHENTICATOR`** | Reauthentication; identifies old credential to replace. | Auto-resetting unrelated factors. |
| **`RECOVERY_ENROLLMENT`** | Recovery flow with dedicated identity verification, scoped rights. | Full administrative session before recovery finishes. |
| **`ENROLL_HARDWARE_KEY_FOR_ADMIN`** | Meets stricter policy, suitable device/attestation when needed. | Accepting any software OTP method as a substitute. |
| **`ADD_BACKUP_METHOD`** | Permits adding backup factor per policy. | Creating an uncontrolled bypass around the primary factor. |

### Why Must Challenges Match Their Purpose?

If a challenge was created for **sign-in**, it proves an authenticator answered an authentication request. It **does not grant permission to add a new authenticator**. Likewise, a recovery link cannot be used to approve privilege escalation or mint out-of-scope privileged sessions.

Each transaction needs a **server-fixed purpose**, immutable via query parameters, deep links, or UI screens. Policy may mandate **recent reauthentication near the action time**, even if the user legitimately signed in hours earlier.

## 9. Critical Technical Invariants

A trustworthy enrollment system must uphold these invariants:

1. **Account immutability:** the account at completion must equal the account locked at initiation.
2. **Purpose immutability:** the operation completing must match the authorized operation type.
3. **Proven credential possession:** never rely solely on device ID, QR scan, or an unverified public key.
4. **No premature activation:** unverified credentials must remain pending or be cancelled.
5. **Server-enforced expiration:** expired transactions cannot complete even if the client keeps the screen open.
6. **Single consumption:** one transaction/challenge must never mint multiple unintended credentials.
7. **Session/authorization binding:** revoking or de-authorizing the initiating session must block completion per policy.
8. **Assurance compliance:** enrolled methods and proof methods must align with the risk group.
9. **No secrets in logs:** seeds, OTPs, pairing tokens, session cookies, and private keys must never enter regular logs.
10. **Revocability:** created credentials must have distinct IDs/states for revocation and auditing.

### Language-Agnostic Pseudocode

```text
begin_enrollment(session, purpose, authenticator_type):
    account = resolve_account_from_trusted_session(session)
    require session.valid
    require authorize(session.subject, account, purpose)
    require reauthentication_meets_policy(session, purpose)
    require authenticator_type_allowed(account, purpose)

    transaction = create_pending_transaction(
        account_id = account.id,
        initiator_session_id = session.id,
        purpose = purpose,
        authenticator_type = authenticator_type,
        challenge = cryptographically_random_challenge(),
        expires_at = short_policy_ttl(),
        attempt_limit = policy_limit()
    )
    return protected_enrollment_options(transaction)


complete_enrollment(session, transaction_id, proof):
    transaction = load_pending_transaction(transaction_id)
    require transaction.exists_and_not_expired
    require transaction.bound_to_authorized_session_or_recovery_context(session)
    require transaction.account_id == resolve_account_from_trusted_context(session)
    require transaction.purpose_is_still_authorized
    require transaction.attempts_remaining

    result = verify_method_specific_proof(
        transaction.authenticator_type,
        transaction.challenge,
        transaction.account_id,
        proof
    )
    if not result.valid:
        record_failure_without_sensitive_data()
        return DENY

    # Execute within server consistency/transaction boundary
    success = atomically_activate_credential_and_consume_transaction(
        account_id = transaction.account_id,
        purpose = transaction.purpose,
        credential = result.verified_credential,
        require_transaction_still_pending = true
    )
    if not success:
        return DENY

    notify_account_owner_and_audit()
    return ENROLLED_FOR_THIS_ACCOUNT_ONLY
```

This **pseudocode illustrates security conditions**, not a ready-made library or implementation. For recovery, `resolve_account_from_trusted_context` must use a **verified recovery context**, not an under-privileged regular sign-in session. Methods need specialized verifiers—never use a "code matches = done" helper for WebAuthn or push.

### Concurrency and Atomic Updates

Two `complete` requests may arrive nearly simultaneously, or a `cancel` request may race with `complete`. Guarantee that a transaction has **only one valid final outcome**. Mechanisms include database transactions, row locks, compare-and-swap, or equivalent consistency models.

A successful completion whose network response drops **must not allow the client to resend the request and mint a second credential**. Clients should query state or start a new transaction per policy rather than turning single-use tokens into multi-use tokens to smooth over UX errors.

## 10. Threat Model: Common Failure Paths

| Threat | How It Happens | Core Control |
| --- | --- | --- |
| **Cross-account enrollment** | Switching accounts client-side or across multiple tabs misbinds the result. | Account ID locked server-side and verified at completion. |
| **Enrollment CSRF** | Signed-in browser is tricked into an unwanted credential-addition request. | Architectural CSRF defense, origin/session binding, intent confirmation, step-up. |
| **QR/pairing phishing** | Attacker sends pairing code from their session to victim to scan or vice versa. | Display service/account/purpose on both sides, single-use challenge, proof, confirmation policy. |
| **Replay enrollment token** | Old link/QR/challenge resubmitted. | TTL, server state, atomic consumption. |
| **Device-ID spoofing** | Client claims device paired using copyable identifier alone. | Proof of possession; never use push token as sole factor. |
| **Purpose confusion** | Using login token to create credentials or recovery to escalate privileges. | Purpose binding and per-action authorization checks. |
| **Session switching** | Initiated for A, switched to B before confirmation. | Verify session/account at both start and finish; reject inconsistent state. |
| **Prematurely active factor** | QR opened or push sent -> credential accepted. | Activate only after method-specific verification. |
| **Recovery bypass** | Knowing leaked password/email alone lets attacker add a new authenticator. | Identity verification/step-up, helpdesk controls, auditing. |
| **Complete/cancel race** | Two requests write state concurrently; late request still activates. | Transaction/lock/CAS and irreversible terminal states. |
| **Exposed enrollment seed/token** | URLs, QRs, analytics, logs, tickets contain sensitive data. | Never log/expose secrets, use protected channels and least privilege. |
| **Non-compliant authenticator** | Privileged group needs hardware keys yet enrolls weaker credential. | Check authenticator type, UV/attestation/assurance when applicable. |

No single measure blocks this entire table. Organizations must combine **identity workflows – verifiers – transaction data – authorization – operations**.

## 11. Post-Enrollment Recovery and Lifecycle

Factor enrollment does not end at `ACTIVE`. Systems must also handle **lost devices, adding backups, replacing methods, and revocation**.

### When Replacing a Device

1. Check whether the account holder still has a **trusted method** to reauthenticate.
2. If yes, require appropriate step-up before adding the new method.
3. Create a **new transaction** with purpose `REPLACE_AUTHENTICATOR`, specifying the old credential if policy requires.
4. Verify proof of possession of the new authenticator.
5. Activate the new and **revoke the old** in a sequence designed to stay secure while avoiding self-lockout.
6. Notify and audit; review active sessions if signs of compromise appear.

### When Losing All Factors

Never use "no device available" as justification to allow direct enrollment using only a leaked password. Require a **recovery** flow verified to an appropriate assurance level—potentially single-use recovery codes, backup authenticators, controlled support channels, or extra approval for high-risk accounts.

**Recovery transactions must stay scoped**: used to complete recovery and enroll new credentials, never granting access to sensitive data or administrative functions before assurance is restored.

### Revoking Credentials

- Lost/suspected-compromised credentials must enter **revoked/disabled** state and be rejected by the verifier on new sign-ins.
- Enrollment and revocation details must be retained sufficiently for auditing per retention policy.
- For synced passkeys, revoking a credential at the **RP** differs from deleting copies on devices or sync vaults; to block logins to the RP, disable the credential on the RP side.
- For TOTP, suspected-exposed seeds must be replaced with new seeds; **never "rename" a credential and keep using the old seed**.
- When account takeover is suspected, consider revoking live sessions/tokens, not just the authenticator.

## 12. Observability and Protecting Enrollment Data

Useful security events include:

| Event | Appropriate Details to Log | Never Log |
| --- | --- | --- |
| Enrollment started | Timestamp, minimized account/transaction ID, purpose, credential type. | TOTP seeds, QR provisioning URIs, access/session tokens. |
| Step-up required | Required check type and high-level outcome. | Passwords, OTPs, sensitive raw WebAuthn assertions. |
| Proof verification | Pass/fail, general reason code, attempt count. | Plaintext secrets or material used to compute codes. |
| Credential activation | Credential ID, authenticator type, actor, timestamp. | Private keys, biometric templates, unnecessary PII. |
| Cancellation/expiration | Transaction ID, reason, timestamp. | Pairing codes, live challenges. |
| Replacement/revocation | Old/new credential, actor role, approval if any. | Recovery codes and recovery tokens. |

Beyond protecting logs, you must:

- Restrict read access to the **credential registry**, TOTP seeds, and enrollment transaction store.
- Use TLS/authenticated channels to exchange challenges and proofs; protect sessions and CSRF architecturally.
- Set reasonable TTLs; purge/invalidate pending data upon expiration.
- Send **notifications when adding/removing factors** via a trusted channel not established solely by the new enrollment itself.
- Be able to find and invalidate **suspicious pending transactions** when takeover is detected.
- Monitor metrics on rejected enrollments/recoveries, new device additions, and method changes in privileged groups.

**Never treat encryption at rest as a substitute for authorization checks or account/purpose binding.** A well-encrypted TOTP seed bound to the wrong account is still a security vulnerability.

## 13. Enrollment Binding Test Matrix

Tests must inspect **transaction records, credential registry, and sessions** post-operation, not just a UI "Enrollment successful" message.

| Test Scenario | Expected Outcome |
| --- | --- |
| Account A owner enrolls authenticator properly | Active credential created only for **A** after valid proof. |
| Initiated on A, client switches to account B before completing | Rejected if session/account no longer match; never misbound to B. |
| Client tampers with `account_id` in completion request | Server ignores/rejects value outside transaction; ownership unchanged. |
| Proof submitted for a different transaction on same account | Rejected if challenge/purpose mismatch. |
| Account A's proof submitted for B's transaction | Cross-account binding rejected. |
| Login challenge used to enroll authenticator | Rejected for **wrong purpose**. |
| Expired transaction yet valid OTP/signature | Rejected; credential not active. |
| Cancelled transaction then late response arrives | Rejected; not activated. |
| Same pairing code re-sent after completion | Replay rejected; no second credential created. |
| Two concurrent completion requests | At most one activation/consumption succeeds. |
| Skipping reauthentication when adding factor for admin | Blocked by enrollment policy. |
| TOTP QR displayed yet confirmation code unentered | Credential stays pending; login with that seed disallowed. |
| TOTP proof submitted for another transaction's seed | Rejected; never searches other seeds to "rescue" the transaction. |
| WebAuthn registration has wrong origin/RP ID/challenge | Rejected; active credential not saved. |
| WebAuthn lacks UV when policy mandates UV | Rejected or routes through required additional verification. |
| Arbitrary public key submitted without WebAuthn proof | Rejected; public key alone is not proof of possession. |
| Push gateway reports delivered yet app hasn't proved device | Authenticator not activated. |
| New device impersonated via device ID/push token | Rejected lacking valid credential proof. |
| Initiated device replacement yet switched `purpose` to recovery | Rejected; requires new transaction under right policy. |
| Recovering MFA in a recovery-only context | No full admin privileges granted before prerequisites pass. |
| Revoked authenticator attempts reuse | Verifier rejects every new auth with that credential. |
| Enrollment API lacking proper CSRF/session defense | Test catches and blocks unintended operation. |
| Multiple tabs initiate enrollment concurrently | System isolates transactions without mixing accounts/challenges. |
| Log event contains QR/seed/OTP/pairing token | Flagged as data-control failure; production logs must hold no secrets. |

This is a **defensive test suite**. Use only authorized accounts, devices, and environments; never use another person's credentials to test enrollment or recovery.

## 14. Three Analysis Scenarios

### Scenario A — User Scans an Unknown-Origin QR

A user receives an "Account verification" link from someone claiming to be support and is asked to scan a QR with an authenticator app.

**Issue:** the QR could lead to an attacker-initiated transaction differing from what the user thinks they are doing. If the UI only says "Paired successfully" without confirming **service, account, and purpose**, the user might unwittingly add a credential to the wrong place or approve an unwanted request.

**Countermeasure:** display server-verified details, permit continuing only transactions properly initiated through the official flow, and educate users **never to scan enrollment QRs from untrusted messages**.

### Scenario B — Creating TOTP for Account A Yet Confirming from Session B

A user has two accounts A and B on the same system. They generate a QR for A, switch tabs, and sign into B before entering the TOTP code.

**Checkpoint:** the transaction started for A has a fixed account. If screen B submits proof for A's transaction, the server must verify authorization context and **must not save A's seed as B's credential**. It can prompt switching back to session A or cancel the transaction.

**Lesson:** using the right seed is insufficient; **account and session must match**.

### Scenario C — Attacker Exploits "Lost Device" Button

Someone holding a valid password enters the recovery flow and tries to enroll a new passkey to unlock administrative privileges.

**Checkpoint:** the recovery purpose carries restricted permissions, requires sufficiently strong identity verification, and cannot escalate directly into admin rights. The new credential activates only once recovery and proof of possession finish; old sessions/credentials must be evaluated against risk.

**Lesson:** **recovery paths** must carry controls commensurate with adding a new login method.

## 15. Design and Operations Checklist

- [ ] Account ID resolved from trusted server-side session/authorization context.
- [ ] Every enrollment has a **dedicated transaction ID**, state, TTL, and strong challenge/nonce.
- [ ] **Immutable purpose**: add, replace, recovery, or privileged factor enrollment.
- [ ] Explicitly record authenticator type, policy, and step-up/reauthentication requirements.
- [ ] Prevent clients from altering account, purpose, or policy in completion requests.
- [ ] Credentials stay pending until the method **proves possession** successfully.
- [ ] TOTP verifies the first code against the transaction's unique seed; QR/seed never enter logs.
- [ ] WebAuthn verifies challenge, origin, RP ID, credential structure, UP/UV, and applicable policies.
- [ ] Push/QR pairing never treats delivery tokens, device IDs, or "scanned" as sufficient proof.
- [ ] For cross-device enrollment, clearly display **service, account, and purpose** where the user confirms.
- [ ] Defenses against CSRF/session misuse, replay, races, timeouts, and late responses.
- [ ] Credential activation and transaction consumption are **atomic/consistent**.
- [ ] Recovery workflows never silently lower protection or self-grant privileged sessions.
- [ ] Replacement and revocation have distinct credential IDs, security alerts, and auditing.
- [ ] OTP codes, seeds, secret QRs, private keys, cookies, and pairing tokens never enter logs.
- [ ] Wrong account, wrong purpose, wrong challenge, expiration, and reuse scenarios tested.
- [ ] Guidance exists for lost devices, backup factors, and accessibility support.
- [ ] Organization can investigate **who added which method, to which account, under which flow** without logging secrets.

**Conclusion:** Secure MFA enrollment is not just appending a row to a device list. The system must create a **strictly scoped enrollment transaction**, binding **the exact account, exact authenticator, and exact purpose**, and activating the credential only after checking authority and proof of possession. This discipline must hold across tab switches, device swaps, network drops, recovery flows, and concurrent requests. Only when bindings and lifecycles are server-enforced does MFA truly lower account takeover risk instead of accidentally opening a new entry path for attackers.

### References

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [W3C WebAuthn Level 3 — Registration Ceremony](https://www.w3.org/TR/webauthn-3/)
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238)
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html)
