# Multi-Factor Authentication (MFA)

> **Chapter:** Authentication factor  
> **Topic:** Multi-factor authentication  
> **Scope:** This lesson belongs to the `SECURITY_AUTHENTICATION_FUNDAMENTALS` module, focusing on identity authentication principles and secure login flow design. MFA is examined alongside credentials, passwords, passkeys, certificates, tokens, sessions, identity federation, account recovery, trust boundaries, phishing, replay, and login abuse.

## 1. What Problem Does MFA Solve?

**Multi-factor authentication (MFA)** requires a user to prove control over **at least two different authentication factor categories** within a single authentication process, according to system policy. The goal is that if one factor is leaked or compromised, an attacker must still defeat another independent factor.

For example, someone enters a password (something they **know**) and uses a security key via touch or on-device PIN verification (something they **have**, potentially paired with local user verification). If an attacker guesses the password without controlling the registered authenticator, the system must not issue a login session.

MFA is not an absolute guarantee. Attackers can trick users into entering OTPs on fake websites, flood push prompts until approved, hijack sessions after MFA finishes, or exploit weak recovery paths. Thus, **the purpose of MFA is to raise confidence in an authentication event within a specific threat model**, not to replace the rest of access control.

**Distinguish three layers:**

- **Identification:** locating the claimed account, such as username `linh` or an internal account ID.
- **Authentication:** verifying evidence from one or more authenticators bound to that account, including MFA policies.
- **Authorization:** deciding whether the principal in the authenticated session has permission for a specific resource or action.

An account that passed MFA still must never arbitrarily access another account's data.

### Learning Outcomes

Upon completing this lesson, learners can:

1. Correctly identify the three factor categories, distinguish multiple steps from multiple factors, and explain why **independence** matters.
2. Evaluate passwords, TOTP, SMS, push, passkeys/WebAuthn, security keys, and certificates for resistance to phishing, replay, and takeover.
3. Design MFA flows with server-side verification, attempt limits, session management, and *step-up* authentication.
4. Model the lifecycle of enrollment, replacement, revocation, authenticator recovery, and IdP trust boundaries.
5. Test abuse cases including MFA fatigue, real-time OTP relay, SIM swap, and MFA bypass.

## 2. Factor, Authenticator, and Credential Are Not the Same Concept

An **authentication factor** is the category of evidence a user must control. Three common categories:

| Factor category | Verification question | Examples | Characteristic risks |
| --- | --- | --- | --- |
| **Knowledge** | What secret does the user know? | Password, PIN, passphrase | Phishing, leaks, guessing, reuse, secret sharing. |
| **Possession** | What device or key does the user control? | FIDO2 key, TOTP app on device, smart card with private key | Device loss, secret cloning, device takeover, or insecure sync. |
| **Inherence** | What biometric trait does the user present? | Fingerprint, face, voice in an appropriate system | Sensor spoofing, error rates, privacy risk, and inability to rotate traits after exposure. |

An **authenticator** is the mechanism or medium used to generate or present evidence: a TOTP app, security key, passkey, smart card, or password mechanism. A **credential** is the registered data checked by the verifier, such as a password verifier, TOTP secret, passkey public key, or trust-bound certificate.

For example, the phone is the **device**, the TOTP app is the **authenticator**, the registered TOTP secret key is the **credential**, and the current 6-digit code is the **evidence**. Separating these layers enables accurate enrollment and revocation design.

**Biometrics should not be treated as a password sent to the server.** With passkeys, fingerprints/faces are typically verified locally only to unlock use of the private key; the remote app receives a cryptographic signature and authenticator flags. The server does not necessarily see biometric data.

### Two Steps Do Not Automatically Make Two Factors

- Password followed by "first pet's name?" → **two knowledge prompts**, not two independent factor categories.
- Two different passwords → still only knowledge.
- Password plus an emailed code can reduce risk in certain situations, yet **must not automatically be counted as independent MFA** if the inbox is accessible via the same compromised password or session.
- Password plus TOTP from a registered app typically provides two categories: knowledge + possession, though TOTP remains vulnerable to real-time phishing relay.
- A cryptographic key paired with local PIN/biometric verification can satisfy a multi-factor model on a single device if the solution genuinely protects the key, enforces local activation, and meets assurance requirements. **Not every phone unlock method automatically counts as MFA for an application.**

**Principle:** count **independent evidence categories**, not screens, notifications, or taps.

## 3. What Must an MFA Event Prove?

An MFA flow achieves its goal when the verifier can clearly answer:

1. **Which subject?** Evidence binds to the same trusted account ID.
2. **Which credential?** Each authenticator is enrolled for that exact account, unrevoked, and eligible.
3. **Which factors?** Completed steps genuinely belong to the factor categories required by policy.
4. **Which transaction?** The challenge, OTP, or push prompt belongs to the active pending flow, right user, right action, and has not expired.
5. **When?** Evidence and authentication outcome are fresh enough for this login or sensitive action.
6. **Who verified?** The conclusion is made by a trusted server/verifier, not a client-sent `mfaCompleted=true` flag.
7. **For how long?** The post-MFA session/token has appropriate lifetime, scope, revocation, and principal binding.

Flow model:

~~~mermaid
flowchart TD
    A["Client requests login"] --> B["Server looks up account per policy"]
    B --> C["Verify first factor"]
    C --> D{"Valid result?"}
    D -- "No" --> F["Reject and record anti-abuse signal"]
    D -- "Yes" --> E["Server creates time-bound MFA transaction"]
    E --> G["Registered authenticator generates evidence"]
    G --> H["Verifier checks additional factor"]
    H --> I{"Matches subject, policy, transaction?"}
    I -- "No" --> F
    I -- "Yes" --> J["Server establishes principal + assurance state"]
    J --> K["Issue valid session/token"]
    K --> L["Each API continues checking session and permissions"]
~~~

Distinguish **completing the first factor** from **being logged in**. Never issue a full-privilege session before mandatory MFA succeeds; if a temporary session is needed for the second step, strictly limit its capabilities.

## 4. Protective Strength of MFA Methods

A binary "MFA enabled" label reveals little about system strength. Methods vary widely in phishing and replay resistance.

| Method | Proof mechanism | Phishing-resistant by app origin? | Limitations to address |
| --- | --- | --- | --- |
| **TOTP app** | Short code derived from shared secret and time | **No**: can be relayed by a fake site within its validity window | Must throttle attempts, handle clock skew and replay; protect secret at enrollment and backup. |
| **HOTP** | Short code derived from shared secret and counter | **No** | Needs counter sync, attempt limits, and consumed-code tracking. |
| **SMS OTP** | Proof of access to an SMS channel at that time | **No** | SIM swap, forwarding, phishing, number reassignment, coverage/cost. |
| **Email OTP / link** | Proof of access to a mailbox or link | **No** by default | May depend on a compromised email account; weak independence if sharing secrets/sessions. |
| **Push approve/deny** | User approves request from registered app | **Not necessarily** | MFA fatigue, prompt bombing, accidental taps; improve via number matching and context. |
| **Push with transaction details** | User inspects and approves specific transaction | Depends on **how the transaction is bound** | If displaying only unverified client text, users can still be misled. |
| **FIDO2/WebAuthn / passkey** | Private key signs challenge for valid RP ID/origin | **Yes**, when RP ID/origin and protocol are verified | Must manage user verification, enrollment, devices, sync, revocation, and recovery. |
| **Smart card / client certificate** | Proof of private key control plus trust chain | Depends on protocol and server binding | Validate certificates, identity, purpose, revocation, key protection, and PIN. |

**Phishing-resistant authentication** is a specific technical property: evidence cannot trivially be relayed from a spoofed domain to the legitimate domain like an OTP code. MFA with TOTP is typically stronger than passwords alone against credential leaks, yet **not equivalent** to phishing-resistant MFA.

**Replay resistance** is distinct as well: a TOTP value can still be replayed within its valid window unless the server prevents reuse; in WebAuthn, the verifier generates a fresh random challenge per ceremony and verifies the signature against the registered key. Never equate "has an expiration" with "cannot be replayed."

### 4.1. Password Combined with OTP

This is common due to ease of rollout. After verifying the password verifier with a salted, appropriately expensive hash (e.g., Argon2id), the system requests an OTP from a registered authenticator.

For **TOTP**, the server and authenticator share a secret; standard algorithms derive time-based codes. Enforce step duration, reasonable clock-skew tolerance, attempt limits, and rejection of reused codes within their validity window. Avoid overly wide tolerance windows, which expand the set of valid codes. Protect the TOTP secret carefully server-side—do not confuse it with passwords, which require one-way verifiers.

For **SMS**, bind the code to the account, purpose, and pending request, with a short lifetime, attempt limits, and single-use consumption. SMS does not prove legal identity and does not protect against SIM swapping; high-risk environments should consider stronger methods.

**Beware single-device overlap:** if a password is autofilled and SMS codes arrive on that exact same compromised device, practical independence drops. Two physical devices are not always required, yet shared failure points must be analyzed.

### 4.2. Push MFA

A mobile app displays "Login requested—approve or deny?". While convenient, it is vulnerable to **push bombing**: an attacker who knows the password spams requests hoping the user mistakenly taps approve.

Helpful controls include number matching tying the challenge to the login screen, displaying app name and context, rate limiting prompts, providing a clear deny button, blocking anomalous retries, logging, and alerting. Number matching cuts accidental approvals, yet **does not guarantee phishing resistance if a fake site tricks the user into entering the matching number**.

For sensitive actions, requiring confirmation of specific details (such as recipient and amount) cryptographically bound to the transaction may be better than a generic "Approve."

### 4.3. Passkeys, WebAuthn, and Security Keys

Passkeys rely on public-key cryptography. During registration, the authenticator generates a key pair; the server stores the **public key and credential ID**, while the authenticator holds and protects the private key per product characteristics. At login, the server generates a fresh challenge, the authenticator signs data bound to the **RP ID**, and the client supplies the **origin**. The server verifies the challenge, signature, RP ID, origin, operation type, user presence (**UP**), and user verification (**UV**) per policy.

- **UP (user presence)** indicates a physical/presence gesture such as touching the device; it does not mean the user was verified with a PIN or biometric.
- **UV (user verification)** indicates the authenticator performed local user verification via its mechanism. This is vital when using passkeys for user-verified sign-in.
- A **synced passkey** can appear across devices via a key management ecosystem; RP ID phishing resistance is preserved by design, though assurance evaluation and recovery differ from hardware-bound private keys.
- **Device-bound credentials** with hardware key protection may satisfy stricter policies in certain environments, depending on attestation and device governance.

Signing in with a passkey using UV can deliver a **passwordless** experience performing multi-factor authentication within a single authenticator, depending on properties, configuration, and assurance standards. There is no need to force a password entry just to create two screens if the authenticator already meets the authentication goal.

### 4.4. Certificates, Smart Cards, and Enterprise Environments

In some enterprise systems, smart cards or private-key tokens are paired with a PIN. Protocols like mTLS prove the connecting party controls the private key matching the certificate, yet **a valid certificate does not automatically prove the current human operator is the person issued the account**. Issuance policy, subject binding, key protection, chain validation, key usage, expiration, and revocation are all required. To count as MFA, evaluate the PIN or secondary activation mechanism as well.

## 5. Resistance to Phishing, Replay, and Session Hijacking

MFA must be evaluated within the threat model of the entire login session.

~~~mermaid
flowchart LR
    A["Attacker"] --> B["Steals password"]
    B --> C["Phishing proxy relays OTP"]
    C --> D["Verifier accepts login"]
    D --> E["Issues cookie / token"]
    E --> F["Attacker uses session"]
    G["RP-ID-bound Passkey/WebAuthn"] -. "Blocks relaying signature across fake domain" .-> C
    H["Session protection, XSS/CSRF, revocation, step-up"] -. "Limits post-login abuse" .-> F
~~~

An **adversary-in-the-middle (AiTM)** attack can stand up a spoofed site and relay both passwords and OTPs to the real service nearly instantaneously. The user completes both steps, yet the attacker captures the session cookie. Thus:

- **Standard TOTP/SMS/push** stop reliance on a leaked password alone, yet remain exposed to real-time phishing.
- **WebAuthn/passkeys** use challenges and RP ID/origin binding to prevent valid proofs for the real RP from being generated via a fake origin, provided they are properly implemented.
- **Post-MFA cookies/tokens** remain sensitive assets. If a device has malware, XSS occurs, or a server is compromised, attackers can exploit the session without re-entering factors.
- **Step-up** limits damage when an attacker holds an aged session and tries sensitive operations, though it does not replace token controls and authorization.

MFA does not prevent bugs like **IDOR/BOLA**, where an API lets account A access B's resources even though A signed in validly. Every request must still verify authorization by principal and object.

## 6. MFA Flow Architecture Across Trust Boundaries

Consider an administrative app using password and TOTP. Components include an untrusted browser, authentication service, credential store, session service, and business APIs.

~~~text
Browser                           Authentication service               Credential store
   |                                      |                                  |
   |-- username + password -------------->|                                  |
   |                                      |-- look up account per policy --->|
   |                                      |<-- password verifier -----------|
   |                                      |-- verify password                |
   |<-- MFA transaction (restricted) -----|                                  |
   |                                      |                                  |
   |-- TOTP + MFA transaction ----------->|                                  |
   |                                      |-- fetch TOTP secret / status --->|
   |                                      |<-- credential metadata ---------|
   |                                      |-- check OTP + anti-replay        |
   |<-- new session cookie ---------------|                                  |
   |                                      |                                  |
   |-- request + cookie ----------------------------------------------------> API
   |                                                      API checks session
   |                                                      + resource perms
~~~

Architectural invariants:

1. **Pending MFA state** holds only the account, verified first factor, allowed next methods, challenge/transaction, expiration, and attempt counter; it never grants full login access.
2. **MFA transaction** is server-generated with an unpredictable ID bound to the exact account, method, and login context; never accept client-asserted `accountId` or `mfaPassed`.
3. **Each authenticator** belongs to the right account and is active. A user cannot use account A's TOTP to complete account B's login.
4. **Privilege is granted only** after the verifier checks all conditions and marks the transaction consumed; completion must behave consistently under concurrent requests.
5. **Session IDs are created or rotated** upon completing authentication to prevent session fixation; sessions carry expiration, revocation, and cookie/token protections.
6. **Resource permissions** are still enforced in every API; finishing MFA does not grant blanket privileges.

For browser session cookies, apply `Secure`, `HttpOnly`, and `SameSite` appropriately, defend against CSRF as needed, and mitigate XSS. For access tokens, check signature/introspection, issuer, audience, timestamps, scopes, and permissions; an unexpired token may still lack the assurance required for a sensitive action.

### Pseudocode Example: Server Verifying Additional Factor

~~~java
MfaResult completeMfa(String pendingTransactionId, String submittedOtp) {
    PendingAuth tx = pendingStore.requireActive(pendingTransactionId);

    // Rate-limit attempts before verification across account, IP,
    // device, and transaction per anti-abuse policy.
    abuseGuard.checkAllowed(tx.accountId(), tx.id(), requestContext);

    Account account = accountStore.requireActive(tx.accountId());
    TotpAuthenticator totp =
        authenticatorStore.requireEnabledTotp(account.id(), tx.factorId());

    // Standard TOTP verification; verifier must also block reuse within
    // the same time step and handle concurrency atomically.
    VerificationResult result =
        totpVerifier.verifyOnce(totp, submittedOtp, clock.now());

    if (!result.accepted()) {
        abuseGuard.recordFailure(tx.id(), account.id());
        throw genericAuthenticationFailure();
    }

    // Complete once. Used or expired transactions cannot be reused.
    pendingStore.completeAtomically(tx.id());

    Principal principal = new Principal(
        account.id(), tx.tenantId(), tx.primaryMethod(),
        "TOTP", clock.now());

    return sessionService.createFreshAuthenticatedSession(principal);
}
~~~

This is **responsibility pseudocode**, not a complete implementation: to prevent race conditions, *used OTP* state and *completed MFA transaction* state must be enforced atomically in storage. Production implementations should use vetted TOTP/WebAuthn/IdP libraries rather than rolling custom cryptography from examples.

If the verifier validates TOTP but fails to persist single-use consumption, or marks a transaction complete before checking account status, replay or improper session issuance can occur. Handle rollback, idempotency, and atomicity properly with your data store.

## 7. Enrolling Authenticators: The Decisive Link in MFA Strength

No matter how strong MFA is, it can be bypassed if attackers are permitted to **enroll a new factor** on a victim's account. Adding, replacing, and removing authenticators must be treated as sensitive operations.

### 7.1. Adding TOTP

1. The user has an authenticated session at an appropriate trust level and, when needed, **re-authenticates** before changing security settings.
2. The server generates a **new TOTP secret** and a short-lived enrollment transaction bound to the account and session. Display the secret only over a protected channel; keep it out of analytics and logs.
3. The user's authenticator app scans the QR code containing the secret; the server requires entering a valid code to prove setup succeeded.
4. Only after verifying the code and checking for conflicts does the server activate the authenticator for the account.
5. Log an audit event, notify about the new factor over an appropriate channel, and provide safe backup options.
6. If enrollment is canceled or times out, delete or invalidate the pending secret; avoid leaving "half-enrolled" credentials usable for login.

**Caution:** attackers can inject fake QR codes into compromised UIs or steal the secret during setup. Bind the operation to the right account and session, mitigate CSRF, protect the UI, and never accept a client-asserted "scanned" callback.

### 7.2. Enrolling Passkeys and Hardware Keys

The RP generates a registration challenge, the browser invokes WebAuthn, and the server validates challenge, origin, RP ID, credential details, and authenticator policies before storing **credential ID, public key, and needed metadata** for the account. The private key is never sent to the server. Policy may require UV, suitable authenticator properties, or attestation in managed environments; never trust a client merely sending `uv=true` without verifying protocol-authenticated data.

When adding a second passkey, still verify control over the **current account** and bind the new credential to the exact transaction. Supporting multiple valid methods reduces lockouts, yet never allow adding a new device solely through an inadequately assured email.

### 7.3. Revocation, Device Replacement, and Auditing

An authenticator may be lost, revoked upon employee offboarding, or replaced when upgrading hardware. The server must update status, stop accepting revoked credentials, consider revoking existing sessions, and audit additions/removals/replacements. Admin accounts should require approvals or stronger re-authentication when changing methods.

## 8. Recovery and Fallbacks: Bypass Paths That Undermine MFA

Users lose phones, security keys, and TOTP apps. A system without recovery locks users out; an overly easy recovery path becomes an **MFA bypass shortcut**.

Evaluate options at the same risk level:

| Recovery option | Benefits | Risks and controls |
| --- | --- | --- |
| **Registered backup authenticator** | Reduces reliance on manual support | Must be enrolled while the account is in a trusted state; support revocation if lost. |
| **Single-use recovery codes** | Works when devices are lost, even offline | Strong entropy per code, hashed/securely checked server-side where suitable, single-use, rate-limited; instruct storing off the primary device. |
| **Admin support process** | Handles loss of all devices | Verify multiple appropriate signals, separation of duties/approvals when needed, anti-social engineering, full audit trail. |
| **Email/SMS reset** | Convenient and accessible | Not equivalent to phishing-resistant authenticators; evaluate channel hijacking, email/SIM takeover, post-reset restrictions, extra checks. |
| **Organizational channel recovery** | Leverages internal processes | Only as strong as employee verification, identity checks, and operator permissions. |

A **recovery code** is an emergency secret for recovery flows; do not treat it as multi-factor proof equivalent to a passkey in all cases. Policies should separate **normal sign-in**, **access recovery**, and **removing/replacing MFA**.

Good recovery processes should:

- Identify the account via an identifier, while **never** treating an identifier as proof of ownership.
- Require evidence commensurate with the impact of issuing new credentials; apply cooling-off periods, notification channels, or manual review in high-risk cases.
- Prevent support staff from disabling MFA based solely on name, email, birth date, or lookupable details.
- Audit who requested recovery, policy evidence/decision, timestamp, which credentials were disabled, and which sessions were revoked; never log plaintext tokens or secrets.
- Notify security changes via existing trusted channels when available, enabling users to contest unauthorized changes.
- Handle scenarios where an attacker locks an account before the legitimate owner intervenes.

**Check principle:** strong phishing-resistant MFA helps little if a "Lost my device" feature lets someone replace MFA using just a compromised email inbox.

## 9. Step-Up Authentication for Sensitive Actions

Not every request needs re-authentication. Someone who signed in with MFA may view routine content, whereas changing passwords, transferring funds, adding login devices, disabling MFA, or bulk exporting data may demand **fresher and stronger authentication**.

Example:

~~~text
10:00 — Login via password + TOTP: creates session S1.
11:30 — User opens profile page: session S1 satisfies policy.
11:31 — User requests adding a new passkey:
         Server sees latest auth is too old for this action.
         -> Starts step-up bound to session S1 and the action.
11:32 — User completes WebAuthn on the real domain.
         Server checks challenge and freshness, updates session
         assurance metadata per policy.
11:33 — Server permits adding passkey after checking permissions
         and active transaction state.
~~~

For high-impact transactions, **transaction authorization** may be required: confirming specific details (e.g., recipient/amount) via a mechanism preventing tampering after confirmation. Simply asking for a fresh OTP and then allowing arbitrary actions indefinitely may fall short.

**Do not confuse session age with authentication age.** Refreshing a token at 11:30 does not mean the user re-authenticated at 11:30. Maintain `auth_time` or equivalent metadata recording actual credential verification time, alongside verified methods and assurance levels.

Example policy:

| Action | Example requirement | Rationale |
| --- | --- | --- |
| Viewing general content | Valid session, no step-up needed | Lowers friction while still enforcing authorization. |
| Viewing sensitive personal info | Session with appropriate, reasonably fresh MFA | Limits abuse of stolen sessions. |
| Changing recovery email | Re-authenticate with strong authenticator, notify change | Curtails lifecycle account takeover. |
| Adding/removing passkeys or MFA | Re-authentication, anti-CSRF, risk checks, audit | Protects credential management paths. |
| Financial approvals / admin privileges | Phishing-resistant method, bound transaction, strict policy | High impact of compromise. |

Timeouts and methods in this table are design examples; organizations must calibrate to their threat models and compliance mandates.

## 10. Identity Federation and MFA in SSO/OIDC Environments

In federated login, an **Identity Provider (IdP)** performs authentication and the **Relying Party (RP)** receives assertions via a protocol such as OpenID Connect. Never let the client self-assert "passed MFA at IdP."

The RP must complete the protocol flow properly, verify token signatures and required claims—issuer, audience, expiry, nonce, state/PKCE where applicable—and map the external identity by **(issuer, subject)** to an internal account. Matching email addresses alone is insufficient for automatic account linking.

An IdP may include:

- **`amr` (Authentication Methods References):** methods used during authentication, if issued and semantically agreed upon by both parties.
- **`acr` (Authentication Context Class Reference):** authentication assurance class/context under a mutual definition.
- **`auth_time`:** timestamp of the last meaningful authentication for freshness policies, when present and verified in a trusted assertion.

**Never assume any `amr: ["mfa"]` claim satisfies every RP policy.** The RP and IdP must explicitly agree on methods, assurance levels, validity, step-up handling, and security expectations. The RP still governs its own application sessions and data authorization.

When step-up is needed, the RP can request it from the IdP per protocol capabilities, then **re-verify the returned assertion** before elevating assurance. Never elevate assurance merely because a redirect returned successfully.

When users sign in through multiple IdPs, an identity at IdP A and one at IdP B are not automatically the same person. Linking requires a controlled workflow with proof from both the internal account and the new identity.

## 11. Preventing Login Abuse and Protecting Privacy

MFA endpoints themselves form an attack surface: adversaries can drain SMS budgets, lock out legitimate users, spam thousands of push prompts, or probe which accounts have MFA enabled.

Controls generally need to work together:

- **Multi-dimensional rate limiting:** by account, normalized identifier, IP, device, phone number, transaction, and network source. Never block solely by IP since attackers distribute IPs.
- **OTP entry and resend caps:** expire challenges, invalidate prior requests per policy, and reject reuse of completed codes/transactions.
- **Measured error responses:** avoid exposing to unauthenticated callers whether an account exists, which factors are enrolled, or where lockout occurred, while keeping UX helpful for valid users.
- **Anomaly detection:** repeated password failures, device switches, suspicious SIM changes, rapid geo shifts, push floods, unfamiliar device enrollment, heavy recovery attempts. Risk signals alone do not prove identity.
- **Cautious lockout and recovery policies:** hard global lockouts after a few bad guesses enable denial of service; use progressive throttling and safe support paths.
- **Channel protection:** TLS, CSRF defense for cookies, CSP and XSS mitigation, secure session cookies, and never logging passwords, OTPs, QR secrets, reset links, or bearer tokens.
- **Contextual security alerts:** notify on added factors, disabled MFA, unusual resets, and high-risk logins without leaking excess personal data.

**Usability and accessibility are part of security.** Requiring a smartphone for everyone excludes users without one; forcing unsuitable MFA drives credential sharing or support dependency. Offer at least one strong, accessible backup option without lowering the entire system to the weakest method.

## 12. Evaluating Assurance Instead of Binary MFA On/Off

Standards such as **NIST SP 800-63B** define Authentication Assurance Levels (AAL). Knowing a flow has "two steps" is insufficient to claim compliance with a specific AAL. Evaluate **authenticator types, replay/phishing resistance, channel protection, enrollment/revocation lifecycle, session rules, recovery, and related requirements** of the applicable standard.

An internal requirements matrix might look like:

| User group | Primary threat model | Suggested control direction |
| --- | --- | --- |
| Learner accounts | Leaked passwords, email compromise, lost devices | Encourage passkeys; support MFA and controlled recovery. |
| Staff accessing sensitive data | Large-scale phishing, session hijacking, data leaks | Prefer phishing-resistant methods, step-up, risk-based session and device controls. |
| System administrators | Targeted attacks, privilege escalation | Mandate cryptographic phishing-resistant methods, protected authenticators, privilege separation, auditing. |
| Service/workload accounts | API key leaks, caller spoofing | Machine auth via mTLS or workload identity, short-lived/rotated keys; do not force human OTP models. |

For **service-to-service** authentication, "human MFA" is usually the wrong model. Use workload identities, certificates, or policy-issued tokens; still enforce anti-replay, key protection, audience binding, and API authorization.

**Design decisions should start from risk**, then select testable methods and technical controls. "MFA enabled" is a single configuration flag, not a security verdict.

## 13. Common MFA Design Mistakes

| Mistake | Why it is dangerous | How to fix |
| --- | --- | --- |
| UI-only enforcement: client sends `mfaPassed=true` | Bypassing the UI bypasses MFA | Server tracks/verifies MFA transaction and sets principal after validation. |
| Issuing full session after password while waiting for OTP | APIs can be called prior to OTP | Use strictly scoped temporary sessions; elevate privileges only after MFA. |
| Using account A's OTP for B's transaction | Evidence swapping leads to takeover | Bind credential, account, purpose, and transaction server-side. |
| Accepting TOTP twice in the same window | Replay completes multiple logins | Record consumed time step per authenticator atomically. |
| Unlimited guesses on 6-digit codes | Vulnerable to brute force | Rate-limit per account/transaction and throttle. |
| Contextless "Approve" push prompts | Fatigue causes accidental approval | Number matching, context, prompt caps; prefer phishing-resistant auth if risk is high. |
| Enrolling new factors with only a leaked password | Attackers enroll persistent MFA | Re-authentication, risk checks, alerts, and auditing. |
| Disabling MFA via weak support checks | Shortcut around MFA | Assurance-matched recovery, approvals, checks, and auditing. |
| Retaining high assurance on tokens after weak recovery | Recovery breaks auth context | Reset assurance level, timestamps, sessions, and permissions post-recovery. |
| Blindly trusting unconfigured/unverified IdP MFA claims | Attackers forge messages or abuse weak IdPs | Verify protocol, issuer, audience, token, and agreed `acr`/`amr`. |
| Assuming password + SMS resists phishing | AiTM relays codes | Prefer WebAuthn/passkeys for phishing-exposed accounts. |
| Neglecting post-MFA session protection and AuthZ | Stolen sessions or IDOR exploits | Protect cookies/tokens, session lifetimes, step-up, and per-API authorization. |

### Scenario: Valid OTP, Still Insecure

Suppose user A requests an OTP to **change email**, while user B is at the **login** step. The server keeps only a flat `otp -> valid` table without purpose or account. An attacker grabs A's code and submits it in B's transaction. If the server checks only existence and expiration, it issues a session for B.

Design records like:

~~~text
challenge_id: random, unpredictable
account_id:   acc-A
purpose:      CHANGE_EMAIL
authenticator_id: A's registered authenticator
expires_at:   ...
attempts:     ...
consumed_at:  ...
~~~

With **server-generated OTPs**, binding lives right in the challenge record. With **time-based TOTP**, the code itself carries no challenge ID or purpose; the server must maintain a **pending login transaction** bound to the account/authenticator and reject reuse of accepted codes per policy. The two code types cannot blindly share the exact same storage model.

## 14. Designing an MFA Flow from Requirements to Testing

Consider an account management system with three groups: learners, support staff, and administrators. Goals are stopping password-leak takeovers, resisting targeted phishing for admins, and allowing recovery after device loss.

### Step 1: Identify Assets and Trust Boundaries

- Assets: learner data, personal profiles, support privileges, token signing keys, admin APIs.
- Untrusted zone: browsers, user-installed apps, client-submitted fields, and potentially monitored networks.
- Trusted zone: verifiers, protected credential stores, session service, authorization engine; for SSO, specify trusted IdPs and protocols.
- High-risk actions: credential changes, adding IdPs, removing MFA, granting admin rights, mass data exports.

### Step 2: Select Methods per Group

- **Learners:** allow passkeys; support password + TOTP or other risk-appropriate methods; safe backups so changing phones does not lock out users.
- **Support staff:** prefer phishing-resistant methods, enforce appropriate MFA before accessing sensitive records; audit support actions.
- **Administrators:** mandate cryptographic phishing-resistant methods, require re-authentication for privileged actions, and enable rapid revocation if devices are lost.

### Step 3: Define Authentication States

~~~text
ANONYMOUS
  |
  | verify primary authenticator
  v
PRIMARY_VERIFIED / PENDING_MFA
  |
  | verify registered additional authenticator
  v
AUTHENTICATED (principal, auth_time, methods/assurance)
  |
  | action requires fresher/stronger authentication
  v
STEP_UP_REQUIRED
  |
  | successful verifier-bound challenge
  v
AUTHENTICATED_WITH_STEP_UP
  |
  | logout / expiry / revocation
  v
ENDED
~~~

Never set `AUTHENTICATED` merely because a username is known or an MFA screen was rendered. State must be checked server-side and match the session's actual privileges.

### Step 4: Define Acceptance Criteria

| Test case | Expected behavior |
| --- | --- |
| Valid password, wrong OTP | No full session issued; record failure and throttle. |
| Valid OTP for wrong account or authenticator | Reject; do not elevate privileges. |
| Valid OTP on expired challenge | Reject. |
| Resubmitting an already consumed OTP/challenge | Reject per protocol single-use enforcement. |
| Two parallel requests completing one transaction | Only one succeeds; consistent final state. |
| Client sends `mfaPassed=true` | Ignored / has no effect. |
| Switching account between password and MFA steps | Old transaction rejected for the new account. |
| Pre-MFA temporary session calls data API | Denied. |
| Passkey from disallowed origin | WebAuthn verification rejects. |
| Passkey signing consumed challenge or wrong RP ID | Reject. |
| Attacker spams push requests | Rate limits and MFA-fatigue protections engage. |
| Admin with stale auth attempts to add a passkey | Fresh step-up required. |
| IdP omits contracted `acr` | RP treats MFA policy as unsatisfied. |
| Lost authenticator triggers recovery | Policy proof/approvals required; audited and old factors/sessions revoked as needed. |
| MFA-verified account A requests unauthorized resource B | API denies access for missing permissions. |
| Revoked session token presented | Rejected despite earlier MFA success. |

### Step 5: Operational Monitoring

Track MFA completion rates by method, failure counts, denied pushes, TOTP clock-skew failures, recovery volume, lockouts, time-to-revocation for lost authenticators, and anomalous factor additions. Separate **phishing/abuse** issues from **UX/accessibility** issues during analysis. Logs may include internal account IDs or event codes, yet must never store OTPs or secrets for debugging convenience.

## 15. Case Study and Knowledge Check

### Case Study: Accountant's Password Compromised

Lan is a company accountant. The system uses password + SMS OTP. Attackers build a convincing spoofed website, capture Lan's password, and prompt Lan for the OTP. The OTP is relayed immediately to the legitimate site, the attackers extract the session cookie, and they open the payout recipient change feature.

**Questions to resolve:**

1. Why was the system compromised despite requiring two factors?
2. Which method improves phishing resistance, and why?
3. Once attackers steal the session cookie, what controls can still limit harm?
4. Before changing a payout account, what should the system require beyond "is logged in"?
5. If Lan loses her device, what bypasses must the recovery workflow avoid?

**Analysis:** The phishing proxy relayed both password and SMS OTP in real time, proving **typed-code MFA does not guarantee phishing resistance**. Enforcing RP ID/origin-bound passkeys/WebAuthn blocks generating valid assertions from fake domains; still, session hijacking requires session controls, XSS mitigation, anomaly detection, and revocation. Before changing payout recipients, enforce appropriate permissions, strong re-authentication, and, if policy requires, transaction-bound confirmation. Recovery must never rely solely on lookupable personal info or a compromised email.

### Knowledge Check Questions

1. Why is password + security question not necessarily MFA?
2. What is the difference between an authentication factor, an authenticator, and a credential?
3. Does TOTP resist phishing as well as WebAuthn? Explain with an example.
4. Why might an unexpired OTP still have to be rejected?
5. Which risk does number matching solve, and which risk does it leave unsolved?
6. Distinguish user presence (UP) from user verification (UV) in WebAuthn.
7. Why is weak support-driven password/account reset dangerous even with strong MFA?
8. How does `auth_time` differ from when an access token was refreshed?
9. Why should an RP verify `acr`/`amr` against IdP policy instead of trusting any `"mfa"` string?
10. Why can an MFA-authenticated account still suffer from IDOR?

**Answer hints:** (1) Both are knowledge; (2) factor is the evidence category, authenticator is the mechanism, credential is the registered verification data; (3) TOTP can be relayed, WebAuthn binds RP ID/origin; (4) already used, wrong account, wrong transaction/purpose, or out of policy; (5) reduces blind push approvals, does not stop all phishing; (6) UP proves presence gesture, UV proves local user verification; (7) attackers swap credentials via recovery; (8) refresh tokens do not prove fresh authentication; (9) claims mean only what trust contracts and protocols enforce; (10) MFA authenticates the principal, whereas each resource permission must be checked separately.

## 16. Key Takeaways

**MFA is truly about combining appropriate, independent categories of authentication evidence, verified in the right context, for the right account, under a risk policy.** When choosing methods, distinguish ordinary MFA from phishing-resistant MFA; design must cover client–verifier boundaries, authenticator enrollment, anti-replay, sessions/tokens, SSO, step-up authentication, and recovery. When reviewing any flow, always ask:

> **What two factors were verified? Who trusts that result? Can the evidence be relayed or replayed? How is the session protected, and is there any enrollment or recovery path that lets an attacker bypass these protections?**
