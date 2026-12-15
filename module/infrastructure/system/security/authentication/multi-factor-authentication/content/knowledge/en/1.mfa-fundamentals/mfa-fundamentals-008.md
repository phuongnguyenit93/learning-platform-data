# Components and Authentication Flows from Application to MFA Verifier

**Multi-Factor Authentication (MFA)** is the process of verifying identity using **at least two factors from independent categories**: something the user **knows**, something the user **possesses**, and something the user **is**. In a real-world system, MFA is more than a screen asking for a six-digit code. Behind that screen sit the application, login session, identity service, security policy, verifier, and the user's authentication device or method (*authenticator*).

This topic belongs to **Multi-Factor Authentication Fundamentals**. It focuses on the question: **How does a login request travel from an application to an MFA verifier, who checks the evidence, and who holds authority to issue an access session?** Diagrams and examples use general security concepts, independent of any programming language, mobile platform, or application framework.

After studying this lesson, you can accurately identify each component's role, describe MFA enrollment and verification flows, distinguish TOTP, push, and WebAuthn/FIDO2 methods, and recognize potential points for session hijacking, request spoofing, replay, or verification bypass.

## 1. MFA Is Verifying Factors, Not Counting Screens

Three common authentication factor categories:

| Factor Category | Meaning | Examples | Key Understanding |
| --- | --- | --- | --- |
| **Knowledge** | User proves knowledge of a secret. | Password, independent PIN. | Two passwords still belong to the **same category**, not forming MFA by themselves. |
| **Possession** | User proves control of an object or authentication key. | Security key, app holding TOTP seed, device storing private key. | Control/possession must be verified, not merely asking whether the user owns a phone. |
| **Inherence** | User proves a physical/behavioral trait. | Fingerprint, face when appropriately verified. | Biometrics alone does not automatically create two factors. |

Additional signals are also used in **contextual authentication** (*risk/context signals*), such as IP, approximate location, time, or familiar device. They help evaluate risk yet **do not automatically become an independent MFA factor**. Likewise, entering a password twice merely repeats the same evidence type.

### Classification Examples

| Experience | Is It MFA? | Rationale |
| --- | --- | --- |
| Password + TOTP from registered authenticator app | **Can be MFA** | Combines knowledge with possession if proof of token/seed control is properly designed and protected. |
| Password + another password | **No** | Both are knowledge. |
| Password + security question | **No** | Security questions also rely on knowledge and are often easily guessed. |
| FIDO2 security key requiring on-device PIN/biometric verification | **Can be multi-factor auth with one authenticator** | Key possession + on-device user verification; assurance still depends on policy, key type, and verification output. |
| Face ID or fingerprint used to unlock a passkey | **Not merely biometrics sent to a website** | Biometrics are typically checked **locally** to unlock key usage; the website receives cryptographic proof. |
| Password + email containing a link when email shares access mechanisms or is compromised | **Should not be assumed two independent factors** | Independence and mailbox control must be evaluated. |
| Password + "remembered device" skipping re-check | **Not inherently a new MFA** | This may be a policy waiving/reducing verification checks based on session or risk. |

**MFA and "two-step" are not completely synonymous.** A workflow may have multiple steps while still checking only knowledge. Conversely, a passkey unlocked via local user verification can take one interaction yet satisfy multi-factor requirements depending on authenticator type and policy.

## 2. Components in an MFA Architecture

Systems can colocate components in one service or split them across multiple services. What matters are **roles and trust boundaries**, not product names.

| Component | Primary Role | What Not to Assume |
| --- | --- | --- |
| **User / Subscriber** | Account owner requesting sign-in or an action requiring verification. | Merely seeing a prompt does not prove the user approved a legitimate request. |
| **Client / User agent** | Browser, mobile app, or client mediating interactions with the service. | Clients are never absolute trust sources; client-supplied data must be verified server-side. |
| **Application / Relying Party (RP)** | Provides resources, requires authentication, and decides app permissions from trusted results. | RP need not directly know the user's TOTP seed or private key. |
| **Identity Provider (IdP) / Authentication Server** | Authenticates users, enforces policy, may orchestrate factors, and issues assertions/tokens to RPs. | IdP may integrate the verifier within the same system; it need not be a separate service. |
| **MFA Policy / Risk Engine** | Decides which method, assurance level, and when step-up is required. | Risk scores do not prove identity or replace verification. |
| **MFA Verifier** | Verifies authenticator evidence: OTP, cryptographic signature, confirmed push challenge per rules. | Not just "comparing codes"; some methods require checking origin, challenge, public key, and device state. |
| **Authenticator** | Device, software, or hardware generating evidence from protected secrets/keys. | Not synonymous with a code-entry screen. Devices may verify users locally. |
| **Credential / Authenticator Registry** | Stores account ↔ authenticator bindings, public keys, protected seeds, policies, and metadata. | Does not store users' FIDO/WebAuthn private keys on the RP/IdP. |
| **Session & Token Service** | Establishes, refreshes, revokes, and binds sessions after successful authentication. | Passing one challenge is not perpetual access permission. |
| **Audit / Monitoring** | Records enrollment, verification, reset, failures, and anomalous activity. | Never store raw OTPs, seeds, passwords, or sensitive raw assertions in logs. |

### Distinguishing IdP, Authenticator, and Verifier

The **authenticator** is what the user controls: e.g., a TOTP app, FIDO key, or on-device passkey authenticator. The **verifier** is the side **checking the evidence** produced by the authenticator. The **IdP** may own the verifier, call an external MFA service, or embed those functions internally.

In a centralized identity model, the RP application often **only needs to receive trusted authentication outcomes** from the IdP and apply access policies. If an application builds its own login and MFA, IdP/verifier/session functions may live inside the application backend. The difference is **separation of responsibilities**, not always having three separate servers.

## 3. Overall Diagram: From Application to MFA Verifier

```mermaid
flowchart LR
    U["User"] --> C["Browser / App"]
    C --> RP["RP Application"]
    RP --> IDP["IdP / Authentication Server"]
    IDP --> PE["Policy / Risk Engine"]
    PE --> VER["MFA Verifier"]
    VER <--> REG["Credential / Authenticator Registry"]
    C <--> AUTH["User's Authenticator"]
    C --> IDP
    AUTH -. "OTP or cryptographic proof<br/>per protocol" .-> C
    VER --> IDP
    IDP -. "Trusted result / assertion" .-> RP
    RP --> SESS["Application session and access permissions"]
    IDP --> AUD["Audit / Security Monitoring"]
    RP --> AUD
```

The diagram shows **functional flow**, not necessarily every required network connection. For example:

- With **TOTP**, the authenticator generates a code on the device; the user types it into the client, and the client sends it over a protected channel to the verifier.
- With **WebAuthn/passkeys**, the browser and authenticator collaborate to create a **challenge signature**; the verifier checks the signature and RP ID/origin constraints. The private key is never sent to the verifier.
- With **push approval**, the verifier/IdP may send a notification via a push service to the device, yet both request and response must be bound to the **specific login transaction**.

### Three Basic Trust Boundaries

1. **Client ↔ RP/IdP:** all client inputs and states can be spoofed. Require TLS, protocol-level anti-CSRF/replay defenses, and server-side validation.
2. **IdP ↔ Verifier / credential store:** only authorized services may check/read authenticator data; enforce service authentication, authorization, and audits.
3. **IdP ↔ RP:** RP must verify outcome, issuer/audience, signature, expiration, and required authentication level; never trust an `"MFA passed"` string sent by the client.

If IdP and verifier run in the same process, boundary 2 still exists in **functional and data access controls**, even without separate HTTP requests.

## 4. Flow 1 — Factor Registration (*enrollment/binding*)

Before TOTP codes or passkeys can be used, the system must **bind the authenticator to the right account**. Enrollment is typically more sensitive than routine login because if an attacker enrolls their own device, they gain persistent control over future authentications.

### Logical Steps

1. The user signs in to a **sufficiently trusted session** and requests adding an authenticator.
2. RP/IdP requires **re-authentication or step-up** if adding a factor is high-risk.
3. The system creates an **enrollment transaction** with an ID, expiration, account binding, and pending status.
4. The verifier prepares enrollment data appropriate to the authenticator type.
5. The user completes the step on their device or authenticator app.
6. The verifier checks **proof of possessing the new authenticator**; not merely checking that a QR or screen was opened.
7. The system marks the factor active for that exact account, records an audit event, and sends a notice via a trusted channel.
8. Recovery methods or backup devices are configured per policy without skipping identity checks.

### TOTP Case

The verifier generates a random **shared secret** and binds it to the account, method, credential ID, and verification policy. The authenticator app imports the secret via QR code or a protected provisioning flow. A TOTP code generated by the app must be verified **before activating** that method.

Key security requirements:

- Use a suitable cryptographic random source; never use predictable strings or share secrets across accounts.
- Expose/provision the secret only inside the active enrollment session and avoid leaking it into analytics, browser history, caches, logs, or unintended screenshots.
- Protect TOTP seeds at the verifier with encryption at rest, service authorization, and proper key management; because the secret is needed to compute valid codes, **it cannot simply be replaced with a one-way password hash** like a password.
- Verify an initial code to prove the user actually set up the authenticator.
- Bound enrollment time and retry counts; cancel incomplete transactions.

### WebAuthn/Passkey Case

The verifier/RP generates a random **challenge** bound to the account and expected RP ID/origin. The client uses the WebAuthn API to interact with the authenticator. The authenticator creates or uses a key pair and returns registration data including the **public key** and fields needed for verification.

The verifier validates the challenge, RP ID/origin, and registration structure per standard; the private key stays protected inside the authenticator or supported passkey mechanism. Policy may also check user verification, authenticator type, attestation, and required attributes. **Attestation is not always mandatory**; policies may differ between consumer apps and high-assurance systems.

Never collect or transmit **fingerprint/face images** to the backend merely to use WebAuthn. Biometric verification, if used to unlock the authenticator, typically occurs **on the device**.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Client
    participant IDP as IdP / Policy
    participant V as MFA Verifier
    participant A as Authenticator
    U->>C: Request adding a method
    C->>IDP: Enrollment request in valid session
    IDP->>IDP: Check re-auth / step-up
    IDP->>V: Create enrollment transaction for account
    V-->>C: Time-bounded challenge / provisioning data
    C->>A: Set up authenticator
    A-->>C: Registration evidence / credential
    C->>V: Submit registration evidence
    V->>V: Verify and bind credential
    V-->>IDP: Enrollment succeeded/failed
    IDP-->>C: Confirmation and security notice
```

The diagram groups steps functionally. With WebAuthn, browsers interact via standard APIs; with TOTP, users enter a test code from the authenticator. **Never design a generic enrollment API by stripping out constraints unique to each method.**

## 5. Flow 2 — MFA Login (*authentication flow*)

A sign-in may begin with a password, a multi-factor authenticator, or another policy-accepted method. The following typical example uses **password + second factor**, yet result-management logic is similar when using a policy-accepted multi-factor authenticator.

### Standard Flow via IdP

```mermaid
sequenceDiagram
    actor U as User
    participant C as Browser / App
    participant RP as RP Application
    participant IDP as IdP / Auth Service
    participant P as Policy Engine
    participant V as MFA Verifier
    participant A as Authenticator
    U->>C: Open protected resource
    C->>RP: Access without active session
    RP-->>C: Redirect to valid login flow
    C->>IDP: Request authentication
    IDP->>IDP: Verify first factor
    IDP->>P: Evaluate required auth level
    P-->>IDP: Require MFA / appropriate method
    IDP-->>C: Start time-limited MFA challenge
    C->>A: Obtain evidence from authenticator
    A-->>C: OTP / WebAuthn assertion / approval
    C->>V: Submit challenge-bound evidence
    V->>V: Verify account, challenge, replay, expiration
    V-->>IDP: Verification result
    IDP->>IDP: Complete auth session per policy
    IDP-->>C: Valid protocol assertion / result
    C->>RP: Complete valid callback
    RP->>RP: Verify assertion and create app session
    RP-->>C: Authorized resource returned
```

**Never create a full login session after password success alone if policy still requires MFA.** If the system needs a pre-MFA state to track context, that state must be **strictly scoped**, allowing only completing the challenge and granting no access to sensitive resources.

### Server-Side States That Should Exist in the Flow

| State | Meaning | Permitted Rights |
| --- | --- | --- |
| `UNAUTHENTICATED` | Insufficient identity evidence. | Public operations or initiating login only. |
| `PRIMARY_VERIFIED` | First factor confirmed; MFA pending. | Only continue/abort auth flow; no business permissions granted. |
| `MFA_CHALLENGE_ISSUED` | Challenge created for the right account and transaction. | Submit evidence, cancel, or expire on timeout. |
| `MFA_VERIFIED` | Verifier confirmed valid, un-replayed evidence. | Lets IdP finalize result; not a global system pass by itself. |
| `AUTHENTICATED` | Auth policy satisfied; session properly established. | Access per application permissions and session lifetime. |
| `EXPIRED / REVOKED / FAILED` | Transaction expired, revoked, or unsuccessful. | Cannot complete using the old challenge. |

This is a **logical state model**, not mandatory enum names from NIST, OIDC, or a specific IdP product. Implementations may use other names while preserving the security invariants.

## 6. Flow 3 — TOTP: From Time-Based Code to Verifier

**Time-Based One-Time Password (TOTP)** is specified in RFC 6238, built upon HOTP (RFC 4226). Authenticator and verifier share a **secret** and compute codes by time step; many implementations use roughly a **30-second** step, though algorithm, digit count, and acceptance window must match agreed configuration.

### Participating Components

- Authenticator on device holding TOTP seed and reasonably accurate time.
- Client entering user-visible code; code travels over TLS to the authentication service.
- Verifier holding the credential's seed, algorithm, time step, allowed clock skew config, and anti-replay data.

### TOTP Verification Process

1. IdP identifies the **exact account** that passed the prior step or resolves the exact authentication transaction.
2. Client sends the user-entered code alongside valid challenge/transaction context.
3. Verifier retrieves the seed of the account's credential and derives expected codes within the **accepted time window**.
4. Compares codes in a manner limiting timing side channels, enforcing attempt limits and brute-force defenses.
5. Ensures **an accepted code cannot be reused within its valid window**, per anti-replay policy.
6. Returns only a **verified outcome** bound to account, transaction, and timestamp; never returns the seed or expected code to the client.

**Conceptual example:**

```text
Account: account-42 (illustrative value)
Credential: totp-device-1
Server time window: current ± allowed_skew
Submitted code: 6 digits from user
Verifier:
  - check valid session/challenge
  - check attempt limit
  - compare against registered credential
  - reject replayed or expired codes
  - mark challenge completed if valid
```

This is **not a complete production algorithm**. Real systems must follow the RFCs for HOTP/TOTP calculations, hash type, clock handling, time bounds, seed protection, and suitable policies.

### TOTP Risks and Limits

- **Phishing and real-time proxies:** users can be tricked into entering codes on fake pages, and attackers immediately forward valid codes to the real site. TOTP **is not phishing-resistant**.
- **Seed theft:** anyone holding the seed can generate future codes; protect QR codes during enrollment and secrets at the verifier.
- **Replay:** a valid code within its short interval can still be reused if the verifier fails to track usage.
- **Clock drift:** can cause errors for legitimate users; accept only necessary skew windows rather than widening indefinitely to "cut down complaints."
- **Incomplete independence:** if a phone or password manager holds both passwords and seeds and is compromised, both factors can be lost together.

Never emit TOTP seeds, active codes, provisioning QRs, or decrypted secrets into telemetry, application logs, emails, or support tickets.

## 7. Flow 4 — WebAuthn/FIDO2 and Passkeys: Proving via Cryptographic Keys

With **WebAuthn**, the verifier needs no shared OTP seed with the device. Instead, the authenticator holds a **private key**, while the server stores the **public key and credential ID** linked to the account. At sign-in, the server sends a random challenge and receives a **signed assertion**.

```mermaid
sequenceDiagram
    actor U as User
    participant C as Browser / App
    participant V as WebAuthn Verifier
    participant A as Authenticator / Passkey
    U->>C: Choose sign in with passkey
    C->>V: Request authentication options
    V-->>C: Challenge + RP ID + policy
    C->>A: WebAuthn get() for current origin
    A->>A: Check user presence / user verification
    A-->>C: Signature and authenticator data
    C->>V: Assertion + credential ID + client data
    V->>V: Verify challenge, origin, RP ID hash
    V->>V: Verify signature, flags, policy, and replay
    V-->>C: Authentication succeeded or failed
```

### What Must the Verifier Check?

- **Challenge** belongs to the exact login attempt, is unexpired, and was not used before.
- **Origin** reported by client must be in the RP's valid origin set.
- **RP ID hash** in authenticator data must match the expected RP ID.
- **Credential ID** must be recognized and bound to the right account (or securely resolved in usernameless flows).
- **Signature** must validate against the stored public key.
- **User Presence (UP)** and **User Verification (UV)** flags must meet policy requirements; **UV does not mean the server receives raw biometric data**.
- **Authenticator metadata/counter** evaluated per authenticator characteristics. Do not treat a non-incrementing counter as automatic proof of fraud, since synced passkeys and authenticators manage counters differently.
- Challenge is closed; session is upgraded only after valid verification.

### Why Does WebAuthn Resist Phishing Better Than TOTP?

WebAuthn signatures are bound to the **RP ID and origin** handled by browser/authenticator. A fake site on another domain cannot simply ask the authenticator to produce a valid assertion for the real site's RP ID and forward it intact like a generic TOTP code. That is why FIDO2/WebAuthn is preferred when **phishing-resistant authentication** is needed.

Even so, systems must guard against **session theft, malware, XSS, social engineering during authenticator resets, and weak recovery flows**. "Phishing-resistant" does not mean "unhackable."

### Are Passkeys MFA?

One cannot conclude from the word "passkey" alone. A passkey can be **single-factor cryptographic** or **multi-factor cryptographic** depending on authenticator type, key protection, and whether **user verification** is properly required/checked. A passkey using local PIN/biometrics to unlock the key can satisfy two factors in one interaction. High-assurance environments must also check device binding, key syncability, attestation, and target AAL policies.

## 8. Flow 5 — Push Approval and Out-of-Band Verification

In push methods, the IdP/Verifier triggers a request to an authenticator app on a registered device. The user is asked whether to approve sign-in.

Basic flow:

1. A valid login transaction is created on the server.
2. The verifier creates a time-limited **request ID/challenge** bound to the account, session, and registered device.
3. The push service delivers a notification to the device. **Push delivery is not authentication proof.**
4. The on-device app displays needed details such as service, requesting device, time, or **number matching/transaction details**.
5. The user confirms the legitimate prompt; the device/app replies over an authenticated, protected channel.
6. The verifier checks the signature/credential or protocol-required proof, transaction status, timing, replay, and policy.
7. The server completes **that exact matching request**, not all pending requests for the same account.

### Push Fatigue Risk

If attackers know the password, they can repeatedly trigger push prompts hoping the user accidentally taps "Approve." **Number matching**, displaying device/service details, rate-limiting requests, and anomaly alerts reduce risk. However, **they do not automatically turn a standard push flow into cryptographically phishing-resistant authentication**.

Provide a clear deny button, request frequency limits, and an "I didn't try to sign in" reporting path. When a user denies a suspicious prompt, the system can raise risk scores, halt related challenges, emit security alerts, and prompt account inspection.

### Where Does SMS/Voice OTP Fit?

Codes via SMS or voice remain used in some services due to ubiquity, yet carry risks of **SIM swap, number hijacking, call forwarding, phishing, and telecom network risks**. Under modern guidance, this method has limitations and should not be the preferred choice for high-risk systems when stronger options like FIDO2/WebAuthn exist. Never treat phone number ownership as permanent proof of device possession.

## 9. When Applications Use an IdP: How Are MFA Results Conveyed?

In many systems, applications do not verify OTP or WebAuthn themselves. **The IdP performs authentication**, and the application receives results via a federated identity protocol, such as **OpenID Connect (OIDC)** or SAML. Picking the right protocol does not turn an app into an IdP; it only defines how the RP trusts results.

### OIDC Authorization Code Flow Example

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser / Client
    participant RP as Relying Party
    participant IDP as OpenID Provider
    participant V as MFA Verifier
    U->>B: Open application
    B->>RP: Request sign-in
    RP->>RP: Generate state, nonce, PKCE per flow
    RP-->>B: Redirect to IdP
    B->>IDP: Authorization request over TLS
    IDP->>V: Perform MFA per policy
    V-->>IDP: Verified outcome
    IDP-->>B: Redirect back to callback with authorization code
    B->>RP: Callback with code and state
    RP->>RP: Verify state / redirect binding
    RP->>IDP: Exchange code at token endpoint per protocol
    IDP-->>RP: Tokens / ID token
    RP->>RP: Verify signature, issuer, audience, time, nonce
    RP->>RP: Check auth context / assurance level
    RP-->>B: Create secure session cookie
```

This is a conceptual diagram of **a server-side client**. For public clients/native apps, PKCE usage and token storage differ in detail; follow protocol specs and maintained libraries.

### What Must the RP Verify Itself?

- Verify the **ID token signature** against the IdP's trusted keys and allowed algorithms.
- Check **issuer (`iss`)**, **audience (`aud`)**, and timestamps like `exp`; verify `nonce` when sent and other mandatory OIDC conditions.
- Verify `state` in the callback to protect the response flow, use PKCE per current best practices, and guard authorization codes from theft or substitution.
- Bind callback/redirect URIs to registered configurations, use TLS, and protect sessions.
- Inspect `acr`, `amr`, and `auth_time` **if emitted by the IdP and the RP is configured to trust those claims**. Not all IdPs map "MFA achieved" identically.
- Enforce application **authorization** after authentication: passing MFA does not grant admin roles or access to a resource.

**Crucial point:** the RP **must never trust** query parameters, headers, or JSON sent by the client saying `mfa_verified=true`. MFA status must come from **server-verifiable results** bound to the right user, transaction, timestamp, assurance level, and purpose.

## 10. Flow 6 — Additional Authentication for Sensitive Actions (*step-up authentication*)

A user may already be validly logged in yet need re-authentication when performing high-risk actions: changing a password, adding an authenticator, transferring funds, exporting sensitive data, or altering access rights.

### Example

A user signed in with a password two hours ago and wants to change recovery methods:

1. RP determines the action requires **fresher authentication or higher assurance**.
2. RP initiates a challenge or asks the IdP for step-up, while **preserving transaction context**.
3. IdP/Verifier checks valid MFA evidence, matching session, and expiration.
4. RP verifies step-up results, including `auth_time`/`acr` or equivalent assertion where applicable, before executing the operation.
5. Step-up results are **scoped in target and duration** per policy; never reused indefinitely for unrelated operations.

MFA done at initial sign-in may suffice for some operations; yet for high-risk actions, policy may mandate **fresh authentication** or **transaction-specific approval**.

### What Is Transaction Binding?

When requiring additional auth for a specific high-value action—such as changing a payout bank account—the challenge should bind to **server-normalized transaction details**, not merely the user account.

If a user confirms "sign in to the app" while an attacker can swap transaction details afterward, that is a gap in **transaction binding**. For sensitive actions, display details requiring confirmation and use protocol-sound signing/verification to prove **the user consented to that exact operation**.

## 11. Verifier Design: Mandatory Conditions Before Returning Success

A secure verifier does more than answer "is the code right?". It checks **right credential, right account, right transaction, right timeframe, and right policy**.

### Minimum Checks

| Check Group | Example |
| --- | --- |
| **Identity binding** | Credential/TOTP seed/public key belongs to the requested account. |
| **Challenge binding** | Returned evidence matches an active challenge/session/transaction. |
| **Freshness** | Challenge and response are unexpired; `auth_time` satisfies step-up rules. |
| **Replay protection** | Challenge completes only once; TOTP is blocked from reuse within accepted window. |
| **Credential status** | Method is unrevoked, unlocked, and meets organizational policy. |
| **Rate limiting** | Limits code guessing, failed retries, push resends, enumeration, and abuse. |
| **Origin/RP binding** | For WebAuthn, verify origin, RP ID hash, signature, and flags. |
| **User verification policy** | Verify UP/UV or equivalent when required. |
| **Concurrency control** | Two concurrent requests must not both "consume" a single-use challenge. |
| **Audit** | Log success/failure, method, timestamp, and minimal account/transaction IDs without logging secrets. |

### Challenge State Machine

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> VERIFIED: Valid proof, policy met
    ISSUED --> FAILED: Attempts exceeded limit
    ISSUED --> EXPIRED: Timed out
    ISSUED --> CANCELLED: Cancelled by user/IdP
    VERIFIED --> CONSUMED: Completed exact transaction
    FAILED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    CONSUMED --> [*]
```

This is an **illustrative** state machine, not a standard protocol with fixed enum names. In real implementations, server-side state transitions must be **atomic** to prevent parallel requests from reusing the same proof.

### Language-Independent Pseudocode

```text
function verify_mfa(transaction_id, submitted_proof):
    txn = get_transaction(transaction_id)

    if txn is missing or txn.expired or txn.consumed:
        return DENIED

    if rate_limit_exceeded(txn.account, txn.source, txn.method):
        return DENIED

    credential = load_active_credential(txn.account, txn.credential_id)
    if credential is missing or method_not_allowed(txn.policy, credential):
        return DENIED

    result = method_specific_verify(
        credential,
        txn.challenge,
        txn.expected_origin_or_context,
        submitted_proof
    )

    if not result.valid:
        record_failure_without_sensitive_proof()
        return DENIED

    if not atomically_consume_transaction_and_proof(txn, result):
        return DENIED

    record_success_without_sensitive_proof()
    return VERIFIED_FOR_THIS_ACCOUNT_TRANSACTION_AND_POLICY
```

This pseudocode only illustrates **layered verification responsibilities**, not production code to copy. Each method has its own standards and protections; never roll custom OTP generators/verifiers or WebAuthn parsers when audited, maintained standard libraries exist.

## 12. Login Sessions After MFA: Do Not Confuse Authentication and Authorization

After the IdP or verifier confirms MFA, the application must still handle **session management**:

- Create or upgrade sessions server-side / via verified tokens; prevent **session fixation** by rotating session identifiers by design.
- Cookies need **Secure**, **HttpOnly**, **SameSite** policies and proper domain/path scoping; all exchanges use TLS.
- Set expiration times and idle timeouts matched to risk; enforce re-authentication for actions needing freshness.
- On logout, credential revocation, or risk detection, provide workflows to **revoke or invalidate sessions** and tokens per protocol capabilities.
- Never place access tokens, refresh tokens, OTP seeds, or sensitive assertions in URLs, analytics, or logs.
- Check resource permissions **after** authentication: MFA answers "to what level was this user authenticated?", not "can this user do everything?".

### Distinction Examples

| Situation | Correct Conclusion |
| --- | --- |
| Verifier returns MFA success | Only proves one account/transaction per policy; RP still must receive trusted results. |
| OIDC ID token has a valid signature | RP still must verify issuer, audience, time, nonce, and auth level if required. |
| User passed MFA yet lacks admin rights | Must deny admin tasks per **authorization**. |
| Session token stolen after MFA | MFA does not stop attackers from abusing stolen sessions; session security and monitoring are required. |
| "Remember this device" enabled | Can be a policy reducing auth prompts; not fresh factor proof for every session. |

## 13. Failures, Timeouts, and Account Recovery

### Common Failure Cases

| Incident | Category | Safe Behavior |
| --- | --- | --- |
| User enters wrong TOTP | Verification failure | Return generic message, rate-limit, allow bounded retries. |
| TOTP clock skew | Time synchronization | Guide time sync; do not widen acceptance windows indefinitely. |
| Expired WebAuthn challenge | Freshness failure | Issue fresh challenge; never reuse stale challenges. |
| User taps deny on push | Explicit denial | Terminate related request; optionally escalate risk alert. |
| Device offline | Availability failure | Do not silently downgrade to weaker methods; use policy-driven recovery. |
| Lost phone/authenticator | Recovery required | Re-verify identity; use backup factor/recovery codes via secure workflow. |
| Account has no enrolled devices | Enrollment/recovery state | Do not silently skip MFA; use approved bootstrapping or recovery workflow. |
| Concurrent MFA requests | Concurrency/race | Bind each request to a distinct challenge and consume atomically. |
| Excessive failed attempts | Abuse/rate limit | Throttle, alert; design to avoid easy DoS via account lockouts. |
| Changing method on hijacked session | Account takeover risk | Require re-authentication/step-up and notify via trusted channel. |

### Recovery Is Part of Authentication Architecture

Users lose devices, change phones, or lose passkey access. If "Forgot MFA" only asks for a password before enrolling a new authenticator, an attacker knowing the password can **bypass all MFA** via recovery.

Prepare:

1. Pre-registered **backup factors**, prioritizing sufficiently strong methods.
2. Single-use **recovery codes**, issued and stored safely; servers should protect them like secrets and prevent replay.
3. Risk-appropriate **identity verification workflows** when the user lacks any remaining factor.
4. **Alerts on adding/removing/resetting authenticators** sent to registered channels still controlled by the user.
5. **Support privilege limits**, helpdesk action audits, and approval controls for sensitive accounts.
6. **Revoking old authenticators and related sessions** per policy following incidents.

Do not treat possessing an email address or phone number as sufficient identity proof for all accounts. Recovery can become the **weakest attack vector** in the entire system.

## 14. Choosing Methods by Risk and Experience

| Method | Strengths | Risks / Limitations | Good Fit to Consider |
| --- | --- | --- | --- |
| **WebAuthn / security key / passkey** | Public-key cryptography, origin/RP ID binding, convenient, phishing-resistant. | Must manage enrollment/recovery, authenticator types, UV, and device/sync policy. | Priority when phishing resistance and good UX are needed. |
| **TOTP in authenticator app** | Independent of SMS, works offline on device, broadly deployed. | Real-time phishing; seed protection and anti-replay are vital. | Step up in security over passwords alone when WebAuthn is unavailable. |
| **Push approval** | Fast UX, can show transaction context. | Push fatigue, accidental taps, relies on service/device and binding mechanisms. | Environments with enrolled apps, number matching, and abuse controls. |
| **SMS/voice OTP** | High user reach. | SIM swap, number porting, phishing, telecom infrastructure risks. | Limited/backup option per risk policy; avoid prioritizing for high assurance. |
| **Hardware OTP token** | Dedicated device, no smartphone needed. | Lifecycle management, device loss, and phishing/replay defenses. | Environments needing dedicated hardware or lacking passkey support. |
| **Recovery codes** | Recovery when authenticators are lost. | Can be copied/stolen; not a routine login factor. | Single-use under strict recovery workflows. |

**Strength does not come from technology names alone.** A strong method paired with easily hijacked enrollment/recovery can still result in poor security. Method choice must consider **accessibility**, usability for people with disabilities, users lacking smartphones, weak-network regions, and operational costs.

## 15. Boundary and Data-Path Design Checklist

For a new MFA system or when assessing an existing one, verify:

| Question | Rationale |
| --- | --- |
| Does the RP verify factors itself or delegate to an IdP? | Determines where verifiers, keys, and audit duties live. |
| Can the client supply self-asserted `mfa_passed` status? | Avoids trusting evidence from an untrusted client. |
| Do challenges have account binding, transaction ID, expiry, and one-time use? | Prevents cross-account abuse, replay, and race conditions. |
| By what protocol are MFA results passed from IdP to RP? | Ensures issuer/audience/signature/callback validation. |
| Where are credentials/seeds stored and permissioned? | Limits blast radius if the verifier system is breached. |
| Are OTP codes or push requests rate-limited? | Curbs brute force and push fatigue. |
| Does WebAuthn verify origin, RP ID, UV, and signature? | Never confuse receiving an assertion with validating it. |
| Is the session upgraded only after MFA and per policy? | Avoids skipping MFA or granting privileges prematurely. |
| Do sensitive actions have step-up/freshness/transaction binding? | Prevents abusing stale sessions for high-risk actions. |
| Is recovery as strong as business risk requires? | Prevents attackers bypassing MFA. |
| Do logs contain OTPs, seeds, recovery codes, or sensitive assertions? | Reduces leaks in observability pipelines. |
| Are revocation paths for devices, credentials, sessions, and alerts present? | Limits damage upon lost devices or suspicious logins. |

## 16. Case Exercises: Isolating Faults in an MFA Flow

### Scenario A — Valid Password, Valid TOTP, Yet No Session Created

**Observation:** user enters everything, verifier returns success, yet RP stays on the login page.

**Boundary-by-boundary analysis:**

- Did the MFA verifier confirm the **right account and transaction**?
- Did the IdP mark authentication complete for the **same session**?
- If using OIDC, did the callback carry valid `state`, and was the authorization code exchanged for tokens for the right client?
- Did the RP successfully validate the ID token, nonce, and auth context?
- Was the session cookie created and sent with matching domain/path/SameSite?

**Conclusion:** verifier success is necessary, **not sufficient** to guarantee an RP session. Never fix this by skipping token checks or loosening callback validation.

### Scenario B — User Not Signing In Yet Receives Repeated Push Prompts

**Observation:** numerous Approve alerts appear without any login attempt by the user.

**Analysis:** an attacker likely knows the first authentication step and is attempting push fatigue, or another session/device bug exists. The user should **deny**, report via official channels; the system throttles requests, logs security events, and may force rotation of compromised credentials per workflow.

**Lesson:** push delivery **is not proof the user created the request**; verifiers should trust only evidence bound to valid transactions and intentional confirmation.

### Scenario C — Fake Site Captures TOTP Code and Logs In

**Observation:** user types TOTP on a spoofed domain, and the attacker immediately uses the code on the real site.

**Analysis:** TOTP verifies possession of a shared secret yet **does not bind codes to the website origin**. TLS on the real site cannot protect users if they actively type codes into a fake site.

**Lesson:** adopt phishing-resistant solutions like WebAuthn/FIDO2 alongside user training—never conclude "MFA is on so phishing is impossible."

### Scenario D — MFA Login Succeeds, Yet Changing Authenticator Is Denied

**Observation:** user signed in validly yet cannot add a new security key.

**Analysis:** policy may demand **fresh authentication** or step-up for modifying factors. That is proper protective behavior, not necessarily a bug.

**Lesson:** past successful authentication does not grant unrestricted authority to alter account security settings.

### Scenario E — Right Passkey Used, Yet WebAuthn Reports Origin Error

**Observation:** browser generates assertion, yet verifier rejects it.

**Analysis:** check exact RP ID, registered origin for the environment, reverse proxies, domain aliases, TLS, and challenge data. **Never disable origin or RP ID checks** just to make assertions pass; that is the core phishing defense.

## 17. Functional and Security Testing Across the Entire Flow

An MFA test plan must observe at least four stages: **enrollment → authentication → step-up → recovery**. Each stage must test both success and failure paths.

| Scenario | Security Expectation |
| --- | --- |
| Successful authenticator enrollment | Method binds to exact account after proving possession and sufficient add authority. |
| Expired enrollment | Stale QR/challenge cannot complete enrollment. |
| Incomplete MFA login | Cannot access MFA-protected resources. |
| Valid TOTP within window | Accepted once for exact account/transaction per policy. |
| Wrong TOTP or excessive retries | Denied/rate-limited; leaks no seed or account info. |
| Resubmitting already-accepted TOTP | Rejected per replay policy within valid window. |
| WebAuthn assertion with invalid signature | Rejected; no session created. |
| WebAuthn assertion with wrong origin/RP ID | Rejected; never skip binding checks. |
| Resubmitting completed challenge | Cannot complete a second time. |
| Denied push | Login disallowed; appropriate security event logged. |
| OIDC callback with altered `state`/`nonce`/audience | RP rejects invalid callback/token. |
| Session upgraded before MFA | Test must catch and fail this. |
| Expired step-up window | Prompts fresh auth for sensitive action. |
| MFA reset via under-verified request | Blocked and audited. |
| Revoked device | Old credential rejected; linked sessions/tokens handled per policy. |
| Users needing accessibility support | Reasonable alternatives available without stripping committed protection levels. |

**Never perform security testing against others' accounts or unauthorized systems.** Use lab accounts, staging verifiers, and test credentials with no access to real data.

### Operational Metrics to Monitor

- Enrollment success/failure rates by method.
- MFA success/failure rates and errors from devices or clock drift.
- Push denial frequency, requests per unit time, and fatigue signals.
- Recovery/reset request counts, handling times, and helpdesk anomalies.
- Share of users with phishing-resistant methods or backup factors.
- Verifier/IdP latency and timeouts—without sacrificing replay/rate limiting for lower latency.
- Count of revoked sessions and suspicious login alerts.

Logs must avoid storing OTPs, TOTP seeds, private keys, recovery codes, or raw biometrics. Record only minimal metadata for security, with explicit access controls and retention limits.

## 18. Common Misconceptions

**"MFA literally means sending OTPs via SMS."** False. SMS OTP is just one method with distinct limits. MFA is a requirement on **factor categories and verified evidence**.

**"The RP application must store every user's TOTP seed."** Not necessarily. In a centralized IdP model, the IdP's verifier can manage credential data while the RP receives only verified results.

**"Authenticator and verifier are the same thing."** False. The authenticator generates evidence; the verifier checks it against context and policy. They may belong to one product yet hold distinct roles.

**"Entering a valid OTP grants access to any API."** False. A valid authenticated session, transaction checks, and separate **resource authorization** are required.

**"With WebAuthn, checking origin or challenge isn't needed."** False. Those are core checks defending against replay, phishing, and out-of-context assertions.

**"Biometrics in passkeys are sent to the server for matching."** Usually false. With FIDO/WebAuthn, biometric/PIN verification typically occurs on the device to unlock key use; the server verifies the cryptographic assertion.

**"Push number matching definitely resists phishing."** False. It mitigates some push fatigue/accidental tap risks yet lacks cryptographic origin binding like WebAuthn.

**"Recovery codes are unprotected shortcuts."** False. Recovery is the most sensitive path; codes must be single-use, protected, audited, and backed by proportional identity verification.

**"MFA stops all session theft."** False. Attackers can hijack authenticated sessions; session security, re-authentication, and monitoring are required.

## 19. Knowledge Acceptance Checklist

- [ ] Explain the three factor categories—knowledge, possession, and inherence—and distinguish two-step from multi-factor.
- [ ] Identify user, client, RP, IdP, policy engine, MFA verifier, and authenticator in a system diagram.
- [ ] State **where evidence is generated** and **where evidence is verified** for TOTP, push, and WebAuthn.
- [ ] Distinguish enrollment/authenticator binding, regular sign-in, step-up, and recovery.
- [ ] Understand time-bounded challenges, account/session/transaction binding, and anti-replay.
- [ ] Understand credential registries bind accounts to authenticators; with WebAuthn, servers store public keys rather than private keys.
- [ ] Distinguish phishable OTPs from origin/RP-bound WebAuthn.
- [ ] Know that push delivery or SMS delivery alone does not prove user approval.
- [ ] Understand RPs must verify IdP assertions/tokens; never trust client-sent `mfa_verified` flags.
- [ ] Distinguish authentication and authorization; passing MFA grants no admin roles.
- [ ] Know how to validate `state`, `nonce`, issuer, audience, and expiration in suitable OIDC flows.
- [ ] Describe freshness and transaction-binding policies for high-risk actions.
- [ ] Recognize risks of replay, brute force, credential theft, session theft, push fatigue, and recovery bypasses.
- [ ] Propose appropriate rate limiting, auditing, credential/session revocation, and recovery workflows.
- [ ] Never store OTPs, seeds, private keys, recovery codes, or raw biometrics in ordinary logs.
- [ ] Describe MFA flows in **programming-language-independent** security terminology.

**Conclusion:** A secure MFA flow starts with an **application requesting an authentication level**, passes through **IdP/policy**, has **authenticator evidence checked by a verifier**, and ends with a **trusted outcome bound to the right user, session, timestamp, and purpose**. Security does not come from adding another code box, but from trust boundaries, credential binding, anti-replay, session authority, and recovery workflows. Mastering these components enables designing and assessing MFA for websites, mobile apps, internal accounts, and access systems in general.

### Standards and Guidance References

- [NIST SP 800-63B – Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/)
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/)
- [RFC 6238 – TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238)
- [RFC 4226 – HOTP: HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226)
- [OpenID Connect Core 1.0 – Authentication and ID Tokens](https://openid.net/specs/openid-connect-core-1_0.html)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
