# Possession Factor

In identity authentication, a **possession factor** (*something you have*) is a category of evidence based on the login requester **controlling an object, device, or medium that holds a registered authentication secret or key**. Examples include a FIDO2 security key, a phone running a TOTP generator app, a smart card holding a private key, or a device receiving login approval prompts.

A possession factor helps the system verify that the person signing in has access to an authenticator previously bound to the identity. However, **holding a phone** or **knowing a phone number** is not enough: the system needs **verifiable evidence** bound to the right user, the right authentication event, and the right service.

This lesson belongs to the **Authentication factor** chapter in the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module. Its goal is to explain the nature of the possession factor; compare OTP, push, passkeys, security keys, and certificates; identify risks such as phishing, replay, device theft, and login abuse; and design secure enrollment, verification, and recovery for authenticators.

## 1. Distinguishing Possession from Other Factors

The three factor categories are commonly described as follows:

| Category | Question | Examples | Typical limitations |
| --- | --- | --- | --- |
| **Knowledge** | What do you know? | Passwords, memorized PINs. | Can be exposed via phishing, reuse, or guessing. |
| **Possession** | What medium do you control? | FIDO2 keys, TOTP apps, smart cards. | Can be lost, stolen, or cloned if secrets are extracted. |
| **Inherence** | Who are you by verified trait? | Fingerprints, faces via a suitable biometric verifier. | Sensor quality, anti-spoofing, and template protection affect outcomes. |

**MFA (multi-factor authentication)** requires evidence from **at least two independent factor categories** according to assurance requirements. Two TOTP codes from two apps are still both possession factors; using two devices does not automatically create two factor categories. Conversely, a single authenticator may combine multiple factors during one usage flow: for example, a hardware key requiring the user to enter a PIN or pass a biometric check on the device before signing a request.

Distinguish **factors** from **authentication steps**. A flow with two secret prompts or two code entries is not necessarily MFA. The system must evaluate which medium can be attacked, which evidence is independent, and whether the verifier genuinely requires both factors.

### 1.1. "Having a Device" Differs from "Proving Control"

Data such as phone name, IP address, user-agent, tracking cookies, or device fingerprints are merely **contextual signals**. They can assist risk detection, but on their own they do not prove control of a registered authenticator.

Stronger evidence typically requires the device to **produce a response that an attacker without the valid secret/key cannot easily forge**: such as an OTP computed from a registered secret, or a digital signature over a server challenge. The server must confirm that this response matches a valid registration and has not been misused out of context.

### 1.2. "Possessing a Medium" Differs from "Being the Legitimate Owner"

A valid signature with a key proves the signer controls use of that key; it does not by itself prove a legal name, employment status, or permission to access every resource. Binding the medium to the correct user identity/account during **enrollment** and enforcing authorization after sign-in remain the system's responsibilities.

## 2. Common Possession Factor Mechanisms

| Mechanism | Object/medium controlled | What does the server verify? | Security characteristics |
| --- | --- | --- | --- |
| **HOTP** | Token/app holding a shared secret. | OTP from secret and counter. | Single-use short code; must resist guessing and reuse. |
| **TOTP** | App or token holding a shared secret. | OTP from secret and time interval. | Easy to deploy, but codes can be phished or relayed in real time. |
| **Push approval app** | Registered device/app and its authentication key/channel. | Response to a specific login request. | Convenient UX; vulnerable to *push fatigue* if blind approvals are allowed. |
| **SMS OTP / voice call** | Control over receiving messages at a phone number. | Code sent via telecom network. | Depends on SIM, carrier, number porting, forwarding/hijacking; generally weaker than FIDO2. |
| **FIDO2/WebAuthn security key** | Authenticator holding a service-bound private key. | Signature over challenge plus origin-binding data. | Strong phishing resistance when properly implemented; private key can reside in protected hardware. |
| **Device passkey** | Control over a public-key credential, device-bound or synced. | WebAuthn signature, RP ID/origin checks, and appropriate flags. | Phishing-resistant; must distinguish device-bound from syncable passkeys. |
| **Smart card / client certificate** | Card, token, or device holding a private key. | Proof of possession of the key matching an accepted certificate. | Suited for centrally managed environments; quality depends on key management and certificate checks. |

**Not every mechanism in this table offers the same assurance level.** Systems must evaluate phishing resistance, secret exportability/cloning, device unlock mechanisms, enrollment workflows, and revocation.

## 3. OTP in Possession Factors: HOTP and TOTP

### 3.1. Why Is OTP Treated as Proof of Control?

When enrolling TOTP, the authenticator app and the server share a **shared secret**. The app computes a code from the secret and current time step; the server recomputes it to compare. If the secret is securely stored only inside the registered medium, entering the correct code signals that the person signing in has access to that medium.

- **HOTP (HMAC-based One-Time Password):** the code depends on a secret and a synchronized counter.
- **TOTP (Time-based One-Time Password):** the code depends on a secret and a time interval, typically every 30 seconds; 6 digits is a common configuration, though not mandatory.

TOTP does not require the authenticator app to send the code directly to the server. The phone and server independently derive the code from the shared secret. Consequently, if an attacker **steals the TOTP seed** (root secret), they can replicate code generation without holding the original phone.

```mermaid
sequenceDiagram
    participant U as User
    participant A as TOTP App
    participant S as Authentication Service
    Note over A,S: Enrollment: both parties share the same secret
    U->>A: Open app to retrieve code
    A-->>U: TOTP code for current time step
    U->>S: Submit code and login context
    S->>S: Compute code from secret; check rate limits
    S->>S: Verify code has not already been used
    S-->>U: Accept or reject
```

### 3.2. Security Limitations of OTP

1. **Vulnerable to real-time phishing:** A fake login site can prompt for the code and immediately relay it to the real service before it expires.
2. **Replay risk:** A TOTP code remains valid during a time window. If the server only compares values without blocking reuse, one code can be used multiple times.
3. **Short codes are guessable without rate limiting:** At 6 digits, code length alone cannot stop automated brute-force guessing.
4. **Secrets can be extracted:** Seed exposure through enrollment QR screenshots, insecure backups, malware, or logging breaks the possession assumption.
5. **Clock drift:** Servers usually tolerate small skew so users can sign in; wider tolerance windows require stricter attempt and replay controls.

**Implementation rules:** Store secrets encrypted or protected by proper key management; never log seeds or QR codes; rate-limit attempts per account, authenticator, and source; prevent replay by tracking consumed code state; maintain reasonable time synchronization; and avoid overly wide tolerance windows.

### 3.3. Pseudocode for TOTP Verification with Replay Protection

The following pseudocode illustrates logical steps only, not a replacement for standard TOTP libraries or production transaction handling:

```text
verifyTotp(user, authenticator, code, now):
    require authenticator belongs to user and is ACTIVE
    enforceRateLimit(user, authenticator, requestContext)

    # Standard library computes candidate codes within a small window
    matches = findMatchingTotpSteps(
        decryptProtectedSeed(authenticator.seedRef),
        code,
        now,
        permittedClockSkew
    )
    if matches is empty:
        recordFailedAttempt()
        return REJECT

    # Execute under an appropriate transaction/lock so two concurrent
    # requests cannot both consume the same time step.
    step = chooseAllowedUnusedStep(matches, authenticator.lastUsedStep)
    if step is absent:
        return REJECT_REPLAY

    atomicallyStoreLastUsedStep(authenticator.id, step)
    return ACCEPT
```

Some designs use other anti-replay structures, but **checking and recording consumption must be atomic**. For data protection, never store successful OTP codes in plaintext. Do not claim TOTP is "phishing-resistant": the code itself is not bound to the target domain.

## 4. Security Keys, WebAuthn, and Passkeys

### 4.1. Proving Control with Asymmetric Keys

In WebAuthn/FIDO2, the authenticator creates or uses a **public/private key pair** scoped to the relying party (RP, authentication service). The server stores the public key and associated credential metadata; the private key signs a fresh challenge during authentication.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / Device
    participant K as Authenticator
    participant S as RP Server
    U->>S: Request sign-in
    S-->>B: Random challenge, login options
    B->>K: Request credential use for RP
    K->>U: Prompt for user presence / verification
    U->>K: Touch key, PIN, or biometric if required
    K-->>B: Signature and authenticator data
    B->>S: WebAuthn assertion
    S->>S: Verify challenge, origin, RP ID, signature, and required flags
    S-->>U: Create session if account is valid
```

When properly implemented, WebAuthn provides **phishing resistance** because credentials are bound to the service identity: the browser/platform and authenticator cooperate to scope key usage by RP ID, while the server validates origin, RP ID, and challenge. An attacker operating a spoofed domain cannot simply capture a code or signature and replay it to sign in on the legitimate domain as happens with OTP phishing.

The server must verify at least the conditions applicable to the authentication flow:

- Credential ID matches a valid registration for the expected account/subject; verify using the public key saved at registration.
- Challenge is random, bound to the **exact login session**, unused, and unexpired.
- `origin` and RP ID match configuration; signed data and signature are valid.
- **User presence** and **user verification** flags satisfy policy. If user verification is required, actually validate the UV flag rather than merely trusting that UI was shown.
- Credential and account statuses are active; evaluate additional risk signals per policy.

Information such as the *signature counter* can help detect anomalies when the authenticator provides meaningful values; however, a counter cannot serve as sole proof of key cloning because many syncable passkeys or authenticators do not maintain a strictly increasing counter.

### 4.2. Is a Passkey Always a "Key Sitting on One Phone"?

No. A **passkey** is a WebAuthn credential offering a passwordless sign-in experience; it may exist as **device-bound** (the key is tied to a specific device or hardware module) or **syncable** (synchronized across devices through a credential management ecosystem).

Both can offer phishing resistance through RP binding. However, assurances regarding **key export/cloning**, sync ecosystems, cloud account recovery, screen locks, and device management **differ**. Never assume every passkey proves a *single physical device* is present or achieves the same hardware assurance level.

**User verification** on an authenticator may use a PIN, biometrics, or another local mechanism. Biometrics are typically verified on-device; web applications do not need and should not collect fingerprint templates or facial images to verify on the server. When requiring MFA, evaluate the authenticator type, UV flag, key protection, and overall assurance policy rather than drawing conclusions solely from the word "passkey."

### 4.3. Certificates and Smart Cards

In client certificate or smart card authentication, a public certificate binds a public key to an identity issued under a PKI policy, while the private key resides on a token, card, or device. The server validates the trust chain and applicable certificate constraints, and still requires proof that the connecting party **controls the private key**.

**A certificate alone does not prove possession:** anyone can copy a public certificate. There must be an operation using the private key (such as signing a challenge or completing an mTLS handshake) plus verification that this key is validly mapped to the account or service identity.

For service-layer mTLS, the credential can prove **workload** identity; it does not authenticate the human operating a host or replace user login.

## 5. Push and Out-of-Band Codes

### 5.1. Push Approval

A mobile authenticator app can receive a prompt such as "Are you signing in?" and return a response to the server. This acts as a reliable possession factor only when the response is tied to a **registered device/key** and a **specific login transaction**.

A generic **Approve** button is highly susceptible to *MFA fatigue* (attackers repeatedly trigger requests until the user taps approve). Good design should:

- Clearly display the service name, context, location, or device when the information is meaningful and comes from a trusted source.
- Bind the request to a pending challenge or transaction that expires and can be consumed only once.
- Require **number matching** or transaction detail confirmation where appropriate; avoid automatic approvals.
- Rate-limit push notifications, block or escalate checks on anomalous approvals, and let users report "This wasn't me."

Number matching curbs blind tapping, but **does not on its own provide WebAuthn-equivalent phishing resistance** if an attacker can trick the user into confirming the attacker's transaction.

### 5.2. SMS OTP, Voice Calls, and Email

Codes delivered over SMS can represent proof sent to a device/phone number controlled by the user, but protection is weakened by **SIM swapping, number porting, number recycling/reassignment, message forwarding, malware, and telecom infrastructure attacks**. Entering the right phone number or holding a SIM does not automatically prove the original account owner is present.

Email OTP proves the requester could read a message in a mailbox at that moment; it does not automatically qualify as an **independent possession factor**, because email access may rely on the same password or an already active browser session. MFA evaluation must inspect the **origin and independence of factors**, rather than merely counting code delivery channels.

Both SMS and email OTPs can be phished or relayed and generally **lack cryptographic origin binding**. When high assurance or strong phishing resistance is needed, prefer WebAuthn/FIDO2 and risk-appropriate mechanisms.

## 6. Real-World Risks and Mitigations

| Threat | How it occurs | Controls to focus on |
| --- | --- | --- |
| **Phishing / adversary-in-the-middle** | Fake site collects TOTP/SMS codes or pressures the user to approve push prompts to complete the attacker's session. | Prefer RP-bound WebAuthn; do not treat standard OTP or push as phishing-resistant. |
| **Replay** | An old code/challenge/response is resubmitted within its validity window. | Random single-use challenges; mark TOTP codes consumed; short lifetimes and atomic transactions. |
| **Code guessing (brute force)** | Bots try many 6-digit OTPs or repeatedly trigger requests. | Rate-limit by account/authenticator/source; anomaly detection; temporary lockouts with anti-DoS policy. |
| **Lost or stolen device** | Someone picks up a token/phone and attempts access. | Device lock, user verification, lost-device reporting and credential revocation, registered backups. |
| **Secret cloning** | TOTP seed or private key is exported/stolen from backups, QR codes, or malware. | Protect seeds/keys, prefer hardware protection when required, control backups and logs. |
| **SIM swap / number reassignment** | Attacker receives legitimate SMS intended for the previous owner. | Avoid SMS as the sole factor for sensitive actions; verify and alert on number changes. |
| **Push fatigue** | Flood of notifications causes accidental approval. | Push throttling, number matching, transaction context, suspicious-request detection and reporting. |
| **Enrollment hijacking** | An attacker holding an active session attaches their own authenticator. | Re-authentication/step-up, source checks, out-of-band notifications, auditing, and revocation capability. |
| **Recovery weaker than login** | Support staff or a "forgot MFA" flow allows device replacement via easily compromised email/SMS alone. | Risk-commensurate recovery, extra verification, limits, and change monitoring. |
| **Tenant / account boundary confusion** | A credential from user A is mapped to account B. | Scope authenticator binding strictly to subject/account, verify status and tenant server-side. |

**Session attacks differ from possession-factor attacks.** Someone may sign in with a strong security key, yet have their session cookie stolen afterward. You must protect cookies/tokens, bound lifetimes, control sessions, and re-authenticate before sensitive actions—not merely harden OTP entry.

## 7. Enrollment, Usage, and Revocation of Authenticators

A possession factor is only trustworthy when the **credential lifecycle** is tightly governed, because "bound to an account" is a security decision.

```mermaid
flowchart TD
    A["Authenticated account or valid signup"] --> B["Request to add possession factor"]
    B --> C{"Re-auth / step-up required?"}
    C -- "Yes" --> D["Complete additional proof"]
    C -- "No" --> E["Begin enrollment"]
    D --> E
    E --> F["Register new secret/key per protocol"]
    F --> G["Test proof of authenticator control"]
    G --> H{"Proof and binding succeeded?"}
    H -- "No" --> X["Abort and do not activate"]
    H -- "Yes" --> I["Activate credential for exact account and tenant"]
    I --> J["Notify change, write audit log"]
    J --> K["Monitor, support backup and revocation"]
```

### 7.1. Enrollment

1. **Identify the right subject:** Adding a factor must bind to an authenticated principal/account, or a verified initial onboarding flow. Never let the client specify an arbitrary target account and bind a key to it.
2. **Verify assurance level:** For sensitive changes, require re-authentication with a currently trusted method and check the current session for anomalies. An old session cookie alone may be insufficient.
3. **Generate registration data over a secure channel:** For TOTP, generate the seed with a secure RNG and deliver it over a protected channel; for WebAuthn, use a random challenge bound to the session and RP.
4. **Confirm possession:** Require entering a TOTP code generated from the new seed or completing the WebAuthn credential creation ceremony, verifying the response before activation.
5. **Store minimally and support revocation:** Track status, creation timestamp, user-assigned device label, and protected public key/secret metadata; retain necessary change history.
6. **Notify and monitor:** Send alerts whenever a method is added, removed, or replaced. Provide a way to report unauthorized changes.

A TOTP QR code is a mechanism for **transferring a secret during enrollment**, not a shareable secret. A screenshot of a QR code allows multiple people to generate valid OTPs.

### 7.2. Login and Step-Up

During normal sign-in, the application first identifies the requested account or identity, then accepts only authenticators that are **bound and active**. When a session is created, record the authentication context: timestamp, authenticator type, and verified authentication level. Never log raw OTPs, seeds, or private keys.

**Step-up authentication** requires stronger or fresher evidence for high-risk actions, such as changing a recovery phone number, adding a new passkey, modifying admin privileges, or exporting sensitive data. Seeing that a user signed in with TOTP yesterday is insufficient to conclude the current transaction is authenticated at the required level.

### 7.3. Lost Devices, Backups, and Recovery

- Allow users to enroll backup methods per policy, such as two security keys or an appropriate passkey.
- Maintain a lost-device workflow involving risk-appropriate account ownership verification, revocation of the old authenticator, re-enrollment, and review of active sessions.
- Backup/recovery codes are recovery secrets that must be protected, single-use, and rate-limited; do not arbitrarily count them as an independent MFA factor category.
- When recovery methods change, consider notifications to known channels, waiting periods, or manual review if risk warrants it.
- Never allow support "MFA bypass" workflows based on easily harvested public facts or an inadequately verified email.

## 8. Designing MFA Is More Than "Adding a Code"

Suppose an application uses a password and TOTP. This generally constitutes two factor categories (knowledge + possession), **provided** the TOTP seed is protected independently of the password and recovery workflows do not undermine the second factor.

Many scenarios can weaken this protection:

- The user stores both their password and TOTP seed in the same compromised location; both pieces of evidence can be stolen together.
- A phishing site captures the password and relays the TOTP; MFA raised attack cost but did not stop real-time phishing.
- After password sign-in, the system allows disabling MFA using only access to an email inbox already open on the same device.
- An API validates an inappropriate access token and ignores principal/account, tenant, and authorization policies.

For authenticators supporting local **user verification** (such as a passkey using a PIN or biometrics), entering a PIN or biometric check does not mean the server received a PIN secret. The authenticator verifies locally and produces cryptographic evidence; the server verifies the flags and signature per policy. This can satisfy multi-factor requirements within a single authenticator, but it must rely on verified capabilities and assurance levels rather than merely a UI prompt saying "touch to continue."

Policies can be tiered by risk:

| Scenario | Reference design direction |
| --- | --- |
| Personal account, low risk | Support passkeys, usable sign-in, session protection, and controlled recovery. |
| Employee account | Prefer managed-friendly WebAuthn/passkeys; evaluate MFA, device policies, and revocation. |
| Admin account or sensitive operations | Prefer phishing-resistant authenticators, re-auth/step-up, monitoring, and strict recovery. |
| Service/workload account | Use workload-bound keys or certificates with secret/key lifecycle management; do not treat as human MFA. |

These are architectural guidelines; final choices must reflect the system's threat model, assurance requirements, and operational capabilities.

## 9. Practical Scenario: Learning Platform Tricked into Push Approval

**Context:** An internal training platform uses a password and mobile push notifications for sign-in. An attacker obtains employee An's password from a phishing page and repeatedly attempts to log in. An's phone receives numerous "Approve sign-in?" alerts lacking specific transaction details. Eventually, An taps approve just to make the alerts stop.

**Trust Boundary Analysis:**

1. **The password was compromised:** The system received a valid knowledge factor, yet that did not prove the requester was actually An.
2. **Push lacked clear context:** The attacker initiated the request. An's legitimate device still sent an "approve" response for **the attacker's session**.
3. **MFA had two factors yet fell to manipulation:** The second piece of evidence came from An's device, but the user was tricked into approving the wrong transaction. Having MFA does not make every mechanism automatically phishing-resistant.
4. **Once the attacker obtains a session:** The service needs anomalous login monitoring, session locking/revocation, user alerts, and incident response.

**Improved Design:**

- Rate-limit consecutive push requests, enforce number matching or easily verifiable transaction context, and provide an explicit "I did not request this sign-in" option.
- For sensitive accounts, prefer phishing-resistant WebAuthn/passkeys and enforce user verification per policy.
- Protect adding/removing push devices with re-authentication, notifications, and audit logging.
- Never equate authenticating the right device with authorization: after login, the server must still enforce account, tenant, and permission checks.

**Open question:** If the app replaces push with SMS OTP, does the real-time phishing risk disappear? **No.** An attacker can collect the code on a fake site and relay it immediately; moreover, SMS carries number hijacking and SIM-swap risks.

## 10. Checklist for Selecting and Implementing a Possession Factor

- [ ] Define which mediums qualify as possession authenticators and what evidence proves control.
- [ ] Distinguish OTP, push, passkeys, FIDO2 keys, smart cards, and certificates; do not equate their phishing resistance.
- [ ] Bind every credential to the **exact identity/account, tenant, and active status**; never trust client-asserted identifiers.
- [ ] For TOTP/HOTP, protect seeds, enforce rate limits, prevent replay, handle clock skew or counter sync, and never log secrets/OTPs.
- [ ] For WebAuthn, verify challenge, origin, RP ID, signature, registered credential, and UP/UV flags per policy.
- [ ] For push, bind requests to a specific transaction, limit spam, and provide clear approval context.
- [ ] Protect enrollment/replacement/removal with re-authentication when required, auditing, and notifications.
- [ ] Provide backup, lost-device, recovery, and session revocation workflows commensurate with account risk.
- [ ] Evaluate factor independence when claiming MFA; do not infer independence from the number of screens or codes.
- [ ] Enforce step-up and authorization on sensitive operations; protect post-login cookies/tokens.
- [ ] Test real-time phishing relay, same-window TOTP replay, OTP brute-forcing, unauthorized authenticator enrollment, and tenant switching.

## 11. Self-Check Questions

**1. Is a phone merely appearing on a "trusted devices" list sufficient as a possession factor?**  
Not by default. A device list or fingerprint is typically a risk signal; verifiable proof of control over a registered authenticator is required.

**2. Do two different TOTP apps form two-factor MFA?**  
No. Both prove the same possession factor category; MFA requires combining independent factor categories.

**3. Why does TOTP fail to stop real-time phishing?**  
The code is not cryptographically bound to the service domain. A fake site can capture the code and relay it before it expires.

**4. Why does WebAuthn provide better phishing resistance than OTP?**  
Credentials and signatures are scoped to a specific RP context; the browser and server validate RP ID, origin, and challenge. Material captured on a fake domain cannot easily become valid proof on the real domain.

**5. Is a public certificate alone enough to prove possession?**  
No. Control of the corresponding private key must be proven, and the key/certificate binding to a valid identity must be verified.

**6. When a phone is lost, why shouldn't an admin account's MFA be disabled via email alone?**  
Email can be compromised or accessed from an already hijacked session. Recovery must enforce verification commensurate with the account's value and handle old authenticators and active sessions.

**7. Does a login using a strong security key still require authorization?**  
Yes. Authentication proves control of the authenticator; authorization determines which resources the account and principal may access within the correct tenant.

**Key takeaway:** A possession factor delivers value when the system verifies **control over a registered authenticator**, prevents evidence reuse, and binds proof to the **right identity, service, and time**. Actual protection also depends on phishing resistance, key/secret storage, and the full lifecycle of enrollment, use, replacement, revocation, and recovery.
