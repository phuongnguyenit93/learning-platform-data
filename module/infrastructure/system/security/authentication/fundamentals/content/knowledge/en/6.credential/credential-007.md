# Credential Binding — Binding Authentication Evidence to Identity

## 1. What Problem Does Credential Binding Solve?

In authentication, a **credential** is data or an evidence mechanism used to prove the right to authenticate an identity: a password, a passkey's private key, a TOTP secret, a key paired with a certificate, or a token in a given context. **Credential binding** is the process of **establishing and managing a trustworthy association between a credential or authenticator and the account/subject authorized to use it**.

For example, a user with account `u-1024` wants to register an additional passkey. The application cannot simply accept a public key sent by a browser and attach it to that account. First, the system must confirm that **the rightful account owner is permitted to request adding a credential**, then verify that the new credential was created and satisfies required checks, and finally store the binding record safely. Subsequent logins rely on that established binding record.

In the **Credential** chapter of **SECURITY_AUTHENTICATION_FUNDAMENTALS**, this topic connects passwords, MFA, passkeys, certificates, tokens, sessions, identity linking, and account recovery. It helps model **trust boundaries**, prevent phishing, replay, and enrollment-flow abuse, and design secure authentication across the full account lifecycle.

A secure system must answer four separate questions:

1. **Target identity:** which account, in which organization/tenant, will the new credential be bound to?
2. **Authority to request:** who is allowed to add, replace, or remove credentials for that account?
3. **Proof of possession/control:** has the requester proven control over the new credential through its corresponding mechanism?
4. **Lifecycle:** which login flows may use this credential, and how can it be disabled, replaced, or revoked?

**Key point:** knowing an identifier (email, username, user ID) **is not enough** to bind a credential to the account bearing that identifier. If allowed, an attacker only needs someone's email address to register their own login method onto the victim's account.

## 2. Distinguishing Commonly Confused Types of "Binding"

The word *binding* appears across multiple security layers. They are related yet not interchangeable:

| Concept | What Is Linked? | Purpose | Example |
| --- | --- | --- | --- |
| **Credential/authenticator binding** | Credential or authenticator to an account. | Tells the system which evidence is accepted for which account. | Registering a WebAuthn public key for `userId=1024`. |
| **Credential to website/RP** | Secret or cryptographic key to a usage scope. | Prevents misusing evidence on another service. | WebAuthn passkey bound to a website's **RP ID**. |
| **Device binding** | Credential or session to a specific device/device key. | Reduces risk of copying credentials elsewhere when architecture supports it. | Private key non-exportable from dedicated hardware. |
| **Session/token binding** | Session or token to a proof-of-possession key or protocol context. | Reduces value of a copied token. | Sender-constrained token using mTLS or DPoP in suitable OAuth designs. |
| **Account/identity linking** | External provider identity to an internal account. | Determines which local user a federated login belongs to. | Binding an OIDC `issuer + sub` pair to an internal account. |

**Passkeys can sync** across devices through platform providers. Therefore, having a WebAuthn credential properly bound to an account and RP ID **does not automatically prove it exists on only one physical device**. If policy demands binding to specific hardware, it must select and verify the appropriate authenticator type, attestation/proof mechanism, and restrictions—not infer them from the word "passkey."

Similarly, a password bound to an account does not mean the login session is protected from copying. Those are two distinct control layers.

## 3. Data Model and Trust Boundaries

An account can hold **multiple credentials**: a password, two security keys, a synced passkey, and a backup TOTP authenticator. Each credential needs its own management record to allow revoking one individually without locking the whole account.

~~~mermaid
flowchart LR
    U["User / device<br/>not trusted by default"]
    B["Browser / application"]
    V["Authentication server<br/>verifies request and evidence"]
    T[("Pending binding transaction<br/>challenge, account owner, expiry")]
    A[("Internal account<br/>account ID, tenant ID")]
    C[("Credential store<br/>ID, type, status, verification material")]
    S[("Session / token<br/>separate lifecycle")]
    U -->|"Evidence or action"| B
    B -->|"Request protected via TLS"| V
    V <--> T
    V <--> A
    V <--> C
    V -->|"Create session after login"| S
~~~

This is a logical diagram and does not require splitting into separate services. The **trusted server** decides which credentials may be added and how evidence is verified. The browser merely relays requests and responses; client-submitted values like `accountId`, `verified=true`, or `tenantId` must never serve as authority.

### Example Binding Record

~~~text
CredentialBinding
  account_id:        u-1024
  tenant_id:         org-27
  credential_id:     <unique credential ID>
  credential_type:   webauthn_public_key
  verification_data: <public key and required verification info>
  status:            active | revoked
  created_at:        <enrollment timestamp>
  last_used_at:      <most recent usage timestamp, if any>
  label:             "My security key"
~~~

This example illustrates **business data** only. Never store passkey private keys on the server. For passwords, store only a **password-hashing verifier** (e.g., Argon2id with salt and proper parameters). For TOTP, the server must protect the shared secret at rest per key/encryption policy. Never write credentials, recovery codes, or raw tokens to logs.

Common data constraints include:

- Credential IDs / external identifiers must be **unique within protocol scope**, preventing silent ownership transfer to another account.
- Each record explicitly specifies account owner and **tenant**; queries and updates must enforce both scopes together.
- Statuses `active`, `revoked`, and audit metadata sufficient for revocation and investigation without exposing secrets.
- Finalizing a binding write must be **atomic** so two concurrent responses cannot create conflicting bindings violating policy.

## 4. Credential Binding Lifecycle

Credential binding does not occur only at account creation. It spans a lifecycle:

| Stage | Critical Security Tasks |
| --- | --- |
| **Bootstrap** | Identify the legitimate account owner when no credential exists yet or when a new account is provisioned. |
| **Enrollment / binding** | Verify authority to request and proof of control over the new credential; write the binding. |
| **Authentication** | Verify evidence against the exact credential, account, application, and transaction. |
| **Addition / replacement (rotation/rebinding)** | Add new credentials while preserving valid access and limiting stranger takeover risk. |
| **Revocation** | Invalidate lost, compromised, or no-longer-permitted credentials. |
| **Recovery** | Allow the account owner to regain access if all ordinary methods are lost, without opening a door to attackers. |

Each stage may demand **different assurance levels**. For instance, an older login session might suffice to view a profile, yet adding a new passkey or changing a recovery channel requires recent reauthentication, owner notification, and risk checks.

### Three Starting Points Requiring Different Handling

**New account:** the system has no prior credential to require reauthentication. It needs an **initial trust-establishment workflow** per system policy: protected invitation, contact-channel ownership check, identity proofing at suitable assurance, or admin provisioning. Email verification proves only mailbox control at that moment, not real-world identity.

**Active account:** already has a login method. Before binding a new credential, verify the existing session, require **step-up/re-authentication** when needed, and bind the credential-addition request strictly to that session's account.

**Account having lost all credentials:** this is a **recovery** path and cannot simply apply the same re-auth procedure as when a user still holds a credential. Use pre-issued recovery codes or alternative verification workflows with attempt limits, event logging, and risk controls; never auto-issue a new credential based solely on a username or guessable security questions.

## 5. Five Conditions for Trustworthy Binding

A binding workflow can be evaluated against five conditions:

1. **Subject correctly identified:** the server reads the account ID from a verified session or bootstrap transaction, never from an arbitrary browser-chosen parameter.
2. **Requester has authority:** adding credentials requires sufficiently strong authentication proportional to risk, with CSRF checks or appropriate transaction binding.
3. **New credential verified:** depending on credential type, control over the secret, private key, or channel must be proven; receiving an identifier string alone is insufficient.
4. **Evidence bound to a fresh transaction:** challenges/verification codes have adequate entropy, short lifetimes, and single-use rules, bound to the account, action type, and context.
5. **Result stored and signaled safely:** atomic writes, blocking duplicate bindings or ID hijacking, audit logging, notifications of critical changes, and revocation support.

Not every protocol implements these five conditions with the same kind of challenge. **Passwords** rely on an established secret and creation/change policies; **TOTP** requires confirming a code generated from the new secret; **WebAuthn** uses a registration ceremony with challenges and origin/RP ID checks; **certificates** require proof of private key possession and a matching trust chain.

## 6. Binding by Credential Type

| Credential | Material Bound to Account | Verification at Binding | Specific Risks |
| --- | --- | --- | --- |
| **Password/passphrase** | Password verifier (hash, salt, KDF params). | Authorized owner sets/changes password via verified flow; password policy enforced. | Weak/reused passwords, offline cracking if hash leaks; password change via weak recovery. |
| **TOTP authenticator** | Per-enrollment shared secret, metadata. | Generate new secret over protected channel; user enters valid, unexpired TOTP code; activate only after verification. | QR/secret photographed or copied, OTP phished, same secret used in multiple places, code replayed in time window. |
| **Passkey/WebAuthn** | Credential ID, public key, RP ID, and needed metadata. | WebAuthn registration ceremony: challenge, origin, RP ID, user presence/verification flags, attestation per policy. | Skipping challenge/origin checks; attacker adding passkey via hijacked session; mistaking synced passkeys for single-device keys. |
| **Hardware security key** | Public key/credential ID bound to RP, policy-supporting attributes. | WebAuthn/FIDO2 or key-possession verification protocol. | Lost device, need replacement policy and backup codes; attestation meaning varies by requirement. |
| **Client cert / mTLS** | Certificate or public key and approved identity mapping. | Verify PKI chain, validity/policy, and private key **proof of possession** via handshake/challenge. | Trusting `subject`/CN as an absolute username; skipping revocation or key rotation; private key copied. |
| **IdP identity** | Protocol-verified identifier pair, e.g., `issuer + sub` in OIDC. | Complete OIDC/SAML, check issuer, audience/recipient, signature, context, then link to internal account per policy. | Merging accounts by email; trusting wrong IdP; skipping transaction checks or tenant confusion. |

### 6.1. Binding Passwords and Protecting Password Changes

The server neither needs nor should keep a copy of the raw password to prove binding. When a user sets or changes a password, the server **verifies authority to perform the action**, validates the new password against policy, and stores its verifier. A verifier record typically stores the algorithm, parameters, unique salt, and hash output, bound to the exact account ID.

Leaked old passwords or lost devices do not equal authority to mint a new password. If a "change password" endpoint checks only a stolen old session cookie, an attacker can set their own secret as a valid login method. Enforce reauthentication and handle existing sessions after password changes per policy.

### 6.2. Binding TOTP Properly

Example of a user enabling TOTP while logged in:

1. Server checks the account owner's permission to enable MFA, potentially requiring reauthentication.
2. Server generates a **unique, unpredictable secret**, creates a **pending** record, and displays a QR code or setup string over a protected HTTPS channel.
3. User adds the secret to an authenticator app and submits a currently valid TOTP code.
4. Server verifies the code against the **pending** secret, enforcing attempt limits, time-window tolerance, and code-reuse rules per policy.
5. Only when valid does the server activate the binding for the exact account, clear or invalidate the pending record, and notify of the MFA change.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as App
    participant S as Server
    U->>A: Request to add TOTP
    A->>S: Send request in authenticated session
    S->>S: Check permission and create pending secret
    S-->>A: Return QR/secret over protected channel
    A-->>U: Display for scanning
    U->>A: Enter code shown on authenticator
    A->>S: Verify code against pending transaction
    S->>S: Check OTP, expiry, attempt limit, replay
    S-->>A: If valid: activate binding and notify
~~~

Merely **displaying a QR code does not prove** the user set up the authenticator: a valid code must be verified before marking binding successful. Because TOTP uses a shared secret, there is no guarantee it exists on only one device; anyone copying the QR or secret can generate codes too. TOTP codes can also be phished/relayed in real time, so they do not match WebAuthn's phishing resistance.

### 6.3. Binding Passkeys with WebAuthn

In WebAuthn, the application (Relying Party — **RP**) asks the browser to create a credential for that specific RP. The authenticator creates or selects key material; the **RP stores the public key and credential ID**, while the authenticator manages the private key. Subsequent login authentication is a signature over a fresh challenge, not a client claiming "I have a passkey."

A typical registration flow:

1. The server identifies the account/tenant and verifies the requester is allowed to **add a passkey**; creates a short-lived random challenge and binds the transaction to the account, session, and RP policy.
2. The server sends `PublicKeyCredentialCreationOptions` with the challenge, **RP ID**, user handle, and appropriate user verification / hardware preferences.
3. The browser and authenticator execute `navigator.credentials.create(...)`; the browser returns registration data containing client data and the attestation object.
4. The server verifies the ceremony type (`webauthn.create`), challenge from the pending transaction, **origin**, RP ID hash, and required flags such as user presence / user verification. If policy requires attestation to verify authenticator properties, the server must verify attestation against an appropriate trust chain.
5. The server extracts the credential ID and public key from the **verified** data, checks that the credential ID is not already claimed by another record, consumes the single-use transaction, and saves the binding to the account/tenant.
6. Log the credential change, send a notification, and allow a friendly label; never treat user-entered labels as authentication data.

~~~mermaid
sequenceDiagram
    participant U as User
    participant R as RP/server
    participant B as Browser
    participant K as Authenticator
    U->>R: Add passkey in trusted session
    R->>R: Create challenge and account-bound transaction
    R-->>B: Registration options (challenge, RP ID, UV...)
    B->>K: webauthn.create with challenge
    K->>K: Create credential and perform user verification
    K-->>B: Registration data, credential ID, public key
    B->>R: Submit response
    R->>R: Verify challenge, origin, RP ID, flags, and attestation per policy
    R->>R: Atomically store credential ID and public key
    R-->>U: Confirm passkey registered
~~~

**Two important distinctions:**

- **Proof of possession:** credential creation and WebAuthn response verification provide proof for the registration ceremony. During **login** (`webauthn.get`), the RP further checks the signature with the stored public key, a fresh challenge, origin, RP ID, and related flags. The two ceremonies serve distinct purposes.
- **Attestation differs from user verification:** attestation, when requested and verified, speaks to authenticator properties/provenance under a trust policy; user verification (UV) indicates the authenticator checked the user via its local mechanism. A system may accept **attestation none** by policy and still verify WebAuthn registration validly.

Do not assume the **signature counter** always increments on every passkey, especially with synced passkeys; this value may not support key-cloning detection in all cases. Read and handle signals according to authenticator characteristics rather than locking out valid users on faulty counter assumptions.

### 6.4. Binding Certificates and Federated Identities

**X.509 certificates** typically provide a public key and CA-signed attributes; the certificate file itself can be public. The server must check **proof of private key control** (e.g., in mTLS), trust chain, intended key usage, validity dates, and suitable revocation policies, then map the trusted certificate/key to a registered subject or device. Never auto-grant privileges to anyone matching a `CN` string or email in a certificate.

With **federated identity**, the primary credential may reside at an IdP rather than the local app. The RP receives verified OIDC/SAML messages and uses a stable issuer-scoped identifier to bind the external identity to a local account. Specifically, **a matching email is insufficient to auto-merge accounts**: emails can change, be recycled, or be verified under different policies across IdPs. Linking flows must prove control over both the internal account and external identity commensurate with risk.

## 7. Transaction Binding to Prevent Replay and Account Mismatch

A secure system does not just verify that **evidence could be valid**, it verifies that **the evidence was produced for the exact current request**.

Suppose a server accepts the same verification code multiple times, or fails to bind an add-passkey transaction to the logged-in account. An attacker could replay an old response, swap IDs in the request, or trick a victim into registering a credential onto an attacker-controlled account.

A pending binding transaction record can be modeled as:

~~~text
PendingCredentialBinding
  transaction_id:   <unpredictable ID>
  account_id:       u-1024
  tenant_id:        org-27
  purpose:          add_webauthn_credential
  challenge:        <fresh random value>
  initiated_by:     <sufficiently trusted session/context>
  created_at:       <creation timestamp>
  expires_at:       <expiration timestamp>
  consumed:         false
~~~

Checks that must run **server-side**:

- Match the challenge/code against the **pending transaction**, verifying exact purpose, account, and tenant; never let the client switch the target account.
- Check expiration and consumed status; a succeeded response must never be processed twice.
- Check **origin/RP ID** for WebAuthn, or issuer/audience/nonce/state for federation per protocol; never use these concepts interchangeably.
- Write and transition state atomically so two concurrent requests cannot both succeed.
- Combine CSRF protection and appropriate SameSite/Origin checks when endpoints rely on browser session cookies.

**Replay-resistant challenges do not replace authority checks on the request.** An attacker holding a stolen session can still initiate a brand-new challenge. Therefore, adding credentials is a sensitive action requiring reauthentication, risk signals, notifications, or enhanced controls.

## 8. Pseudocode: Adding a Passkey to an Active Account

The example below illustrates a server architecture managing binding in two steps. This is **design-oriented pseudocode**, not a complete WebAuthn library. In production, use a maintained WebAuthn library to handle CBOR, client data, attestation, flags, and protocol checks.

~~~text
beginAddPasskey(authenticatedSession, requestContext):
    account = requireValidSession(authenticatedSession)
    require account.active
    require authorizedForCredentialChanges(account, authenticatedSession)
    require recentEnoughAuthenticationOrStepUp(account, requestContext)
    require abusePolicy.allows(account, requestContext)

    tx = createPendingTransaction(
        purpose = "add_passkey",
        accountId = account.id,
        tenantId = account.tenantId,
        sessionBinding = authenticatedSession.id,
        challenge = secureRandomChallenge(),
        expiresSoon = true
    )

    return generateWebAuthnRegistrationOptions(
        challenge = tx.challenge,
        rpId = configuredRpId(),
        userHandle = stableOpaqueUserHandle(account),
        userVerification = policy.requiredUserVerification()
    )

finishAddPasskey(authenticatedSession, transactionId, response):
    account = requireValidSession(authenticatedSession)
    tx = requireActivePendingTransaction(transactionId)
    require tx.accountId == account.id
    require tx.tenantId == account.tenantId
    require tx.sessionBinding == authenticatedSession.id
    require tx.purpose == "add_passkey"
    require tx.notExpired and not tx.consumed

    verified = webAuthnLibrary.verifyRegistrationResponse(
        response = response,
        expectedChallenge = tx.challenge,
        expectedOrigin = configuredAllowedOrigin(),
        expectedRpId = configuredRpId(),
        requireUserPresence = true,
        requireUserVerification = policy.requiredUserVerification(),
        attestationPolicy = configuredAttestationPolicy()
    )
    require verified.valid
    require not credentialIdAlreadyRegistered(verified.credentialId)

    atomicTransaction:
        consumePendingTransaction(tx)
        insertCredentialBinding(
            accountId = account.id,
            tenantId = account.tenantId,
            credentialId = verified.credentialId,
            publicKey = verified.publicKey,
            status = "active",
            metadata = verified.allowedMetadata
        )

    auditWithoutSecrets("credential_added", account.id)
    notifyAccountOwnerOfNewCredential(account.id)
    return success()
~~~

Mandatory properties in this example:

1. **Account ID comes from the verified session** and pending transaction; the client cannot choose `accountId` at completion.
2. **Step-up policy is independent of registration verification.** Even a WebAuthn registration with a valid challenge does not prove the session operator is the rightful owner permitted to add login methods.
3. **The transaction is consumed once** and the credential saved atomically. In real apps, duplicate-credential checks must also be enforced by a **database unique constraint**, not merely calling `credentialIdAlreadyRegistered` beforehand.
4. **The browser response is untrusted input.** Only data parsed and verified by the library may be used to store the public key, credential ID, and metadata.
5. **Private keys are never uploaded to the server.** In WebAuthn, the server retains the public key for verifying future login signatures.

## 9. Attack Vectors Against Credential Binding

| Vulnerability | Scenario | Core Defense |
| --- | --- | --- |
| **Unauthorized enrollment** | Attacker hijacks a session and adds their passkey or TOTP to the victim's account. | Risk-based reauthentication, permission checks, change notifications, session revocation upon incident. |
| **IDOR / wrong account owner** | Endpoint reads `userId` from request; user A binds a credential to user B's account. | Derive account/tenant from server-verified context; enforce authorization on every action. |
| **Replay** | Re-submitting an already-used registration response or OTP code. | Short-lived challenges, single-use state, transaction binding, replay checks, and atomic transactions. |
| **Cross-origin / RP confusion** | Reusing WebAuthn evidence for a different origin or RP. | Check origin and RP ID against trusted config; never accept arbitrary client URLs. |
| **Credential reassignment** | A credential ID belonging to account A gets re-registered onto B. | Unique constraints, reject hijacking; handle legitimate transfers via approved workflows. |
| **TOTP setup leak** | QR secret photographed or logged; stranger generates OTPs. | Show only over protected channel, never log, protect at rest, verify before activating, support revocation. |
| **Federated account takeover** | Another IdP supplies an email matching an existing account; app auto-merges. | Link by verified stable identifier; verify ownership of the internal account. |
| **Recovery bypass** | Support caller knowing only a name/email gets issued a replacement credential. | Recovery workflow with independent evidence, anti-social-engineering checks, and auditing. |
| **Delete-last-factor** | User or attacker removes the final remaining login method. | Warnings, reauthentication checks, require a valid remaining recovery path. |
| **Race condition** | Two concurrent requests complete the same transaction or insert duplicate bindings. | Atomic transactions and storage-layer unique constraints. |
| **Tenant confusion** | Tenant A's credential accepted in tenant B merely due to matching usernames. | Store and verify tenant ID together with account/issuer/scope. |

Do not rely on **device fingerprints, user agents, IP geolocation, or device labels** as sole proof that a user controls an authenticator. Those attributes change, can be spoofed, or are shared across users; they belong as **supporting risk signals**.

## 10. Revoking, Replacing, and Recovering Credentials

### 10.1. Lost Device or Suspected Compromise

Suppose a user loses a security key, yet still has another passkey:

1. Log in using the remaining valid credential, then **reauthenticate** at the assurance level required for method management.
2. List credentials bound to the account using friendly names, creation times, or last-used times; never expose secrets.
3. Select the lost credential and **revoke** its binding record server-side.
4. Enroll a new credential through a verified ceremony. Replacement does not need to revive the lost credential.
5. Audit, send notifications, and review any sessions/tokens possibly issued via the suspected compromised credential, revoking them per policy.

Revoking a binding server-side blocks **new logins** using that credential. If a valid session was created prior to revocation, that session may continue operating; a separate session policy is needed to handle it. For certificates, additional PKI lifecycle measures, revocation lists, or certificate status checks may be required depending on architecture.

### 10.2. Losing All Login Methods

In this situation, one cannot simply ask to "reauthenticate with an existing credential." A **pre-designed recovery workflow** is needed: strong single-use recovery codes, backup credentials, trusted human/process verification, or methods aligned with the account's assurance level.

For high-privilege accounts, changing credentials via recovery may impose extra controls such as waiting periods, out-of-band confirmation, role-based approval, and clear notifications. Avoid security questions based on easily discoverable info, static codes, or bypassing verification simply because the requester claims "I lost my phone."

### 10.3. Password Reset and Changing Email/IdP

**Password reset** effectively replaces the account's credential. The new binding must be established via sufficiently trustworthy recovery evidence and a short-lived, single-use reset token; afterward, handle old sessions as needed.

**Changing an email or IdP** affects access and recovery paths. This modifies contact attributes or identity links; never auto-bind a new credential to an old account simply because an email address matched. Verify ownership explicitly via clear flows and notify on high-risk changes.

## 11. Credential Binding and Token/Session Protection

After a credential is verified at login, the application typically issues a **session cookie** or **access token**. These are distinct objects from the original login credential:

~~~text
Credential bound to account
             |
             v
Verify credential at current login
             |
             v
Issue session/token with separate scope and lifetime
             |
             v
API verifies session/token and resource permissions
~~~

**Bearer tokens** can generally be used by whoever holds them. An attacker who steals a token may not need to know the password or possess the passkey. Cookie protections (appropriate `Secure`, `HttpOnly`, `SameSite`), TTL, refresh token rotation, session revocation, and reauthentication for sensitive actions must still be designed separately.

In some OAuth systems, **sender-constrained access tokens** bind tokens to the sender's key, such as via **mTLS** or **DPoP**, reducing the utility of merely copying the token string. With DPoP, the receiver must also verify the proof against the request, key, timestamp, single-use proof identifier, and related binding fields per the specification. This is **token binding** at the token-usage layer; it **does not replace** securely binding login credentials to accounts.

This distinction is vital when designing SSO/federation: the IdP authenticates the identity and the app verifies protocol outputs, yet the app must still manage its own credentials/links, sessions, and resource access rights.

## 12. Design Scenario: Allowing Employees to Add a Passkey

An internal portal already uses password + TOTP. The engineering team wants employees to add passkeys for faster login and phishing reduction. Initial proposal:

> The user opens Security Settings, clicks "Add passkey," the server saves the public key from the WebAuthn response, and displays "Success."

The proposal misses critical checks. If a session cookie is stolen, a stranger could add their passkey. If the callback is not bound to account/tenant and challenge, a response could be misapplied to another transaction. If writes are not atomic, duplicate bindings could occur.

### Layered Deployable Design

| Step | Control | Reason |
| --- | --- | --- |
| 1. Open add-passkey screen | Verify session and credential-management permission for **this** account. | Blocks IDOR and unauthorized access. |
| 2. Reauthenticate | Require TOTP or existing method at suitable assurance, checking session age and risk signals. | A stolen older cookie alone is insufficient to add a new credential. |
| 3. Initiate WebAuthn | Create random challenge, pending transaction, bound to account/tenant/session/RP ID, short expiry. | Ensures evidence belongs to one specific registration attempt. |
| 4. Verify response | Verify WebAuthn payload with a trusted library, origin, RP ID, challenge, and UV/attestation policy. | Prevents accepting forged or cross-site responses. |
| 5. Save binding | Use unique constraint, atomic transaction, `active` status. | Prevents replay, duplicate writes, or reassigning credentials across accounts. |
| 6. Finalize | Notify of new credential, audit log, and show revocation controls. | Aids anomaly detection and incident response. |

### Two Counterexamples to Distinguish

**Scenario A:** An employee uses a synced passkey on their phone and later signs in on a laptop through ecosystem-supported syncing. That **is not automatically a binding bug**: the credential can still be valid for the exact RP/account. If policy mandates non-exportable hardware keys, choose and verify the matching authenticator type.

**Scenario B:** An employee lends an unlocked phone to someone else, who uses the open session to click "Add passkey." Without reauthentication or sensitive-action controls, that person can add their own credential even though the new WebAuthn ceremony is completely valid. **Cryptographic validity of the new credential does not prove authority to add credentials to the account.**

## 13. Observability, Operations, and Testing

Binding-related events should be traceable:

- Requests starting and completing credential enrollment; credential type; outcome, timestamp, account/tenant, and correlation transaction ID.
- Failed, expired, or replayed TOTP codes or challenges; rate-limit / anti-abuse threshold triggers.
- Adding, removing, or changing credentials or recovery channels; changes from unfamiliar environments/devices.
- Logins using newly added credentials and revocation events after detected compromise.

Logs should hold **minimal necessary metadata**, avoiding passwords, TOTP seeds, OTP codes, recovery codes, tokens, raw session IDs, or private key material. Use internal identifiers or access-controlled audit trails for investigations.

Test negative cases prior to release:

1. User A alters `accountId` to B in the registration completion request: **must be rejected**.
2. WebAuthn response has the right challenge yet wrong origin/RP ID: **must be rejected**.
3. Re-submitting an already-processed response or expired transaction: **must be rejected**.
4. Two concurrent requests register the same credential ID on two accounts: **must never write two active bindings**.
5. Wrong initial TOTP code or unverified pending secret: **must not activate MFA**.
6. Revoking one passkey: that credential **cannot open new logins**, while other valid passkeys on the account still work.
7. User loses all credentials: must go through an **approved recovery flow**, never self-adding a passkey via name/email alone.

## 14. Self-Check Questions

**Question 1.** Why does the server need to know *who is permitted to add a passkey* before checking the WebAuthn response?

**Hint:** The registration ceremony verifies the new credential for the RP; it does not prove the active session belongs to the rightful account owner.

**Question 2.** After a user scans a QR code to enable TOTP, should `status=active` be set immediately?

**Hint:** Not yet. Require a valid TOTP code generated from the pending secret to confirm setup capability before activating.

**Question 3.** Can two accounts sharing the same email from two different IdPs automatically share a credential?

**Hint:** No. Protocol verification and external identity linking require stable keys and a process confirming ownership of the internal account.

**Question 4.** If a lost passkey's binding is deleted, do all previously created sessions expire immediately?

**Hint:** Not necessarily. Credential and session lifecycles differ; separate revocation mechanisms or bounded session lifetimes are required.

**Question 5.** Why does a synced passkey not equate to a credential locked to a single physical device?

**Hint:** Platforms can sync key material, making the credential usable across multiple devices. Requiring non-exportable keys is a separate policy and verification capability.

## 15. Remember

**Credential binding is the trust decision governing which authentication evidence belongs to which account, who may establish that link, and how long the evidence remains valid.** Secure binding requires accurately identifying the account owner, verifying authority to add/change credentials, proving control via an appropriate mechanism, binding evidence to transactions against replay, storing state atomically, and maintaining revocation/recovery workflows. This forms the foundation on which passwords, MFA, passkeys, certificates, and federated identities can operate within a secure authentication system.
