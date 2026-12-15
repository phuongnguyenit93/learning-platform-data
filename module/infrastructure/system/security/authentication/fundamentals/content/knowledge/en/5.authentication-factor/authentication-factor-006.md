# Single-Factor Authentication (SFA)

**Single-factor authentication (SFA)** is an authentication mechanism in which the system relies on **a single independent category of authentication factor** to verify whether a requester controls a credential bound to an account. The most familiar example is password login: the user declares an account and proves something they **know**. Another example is signing in solely with a cryptographic key on a device, where the server requests only proof of **possession** of the key without requiring user verification on the device.

SFA is the foundation to understand before studying MFA, passkeys, tokens, sessions, federated login, and account recovery. It suits certain low-risk needs, yet carries an explicit limitation: **when that single factor is leaked, hijacked, or used in place of the rightful owner, the system has no other independent factor left to check**. Secure design must therefore account for credentials, login transactions, post-login sessions, trust boundaries, and recovery paths.

## 1. Learning Objectives

After this lesson, you can:

1. Explain what constitutes **one authentication factor** and why one login step does not equal one factor.
2. Classify examples: passwords, one-time codes, email links, cryptographic keys, biometrics, passkeys, and passwords paired with security questions.
3. Diagram an SFA flow with **claimant**, **verifier**, **credential store**, and **session manager**.
4. Describe SFA threats: phishing, credential stuffing, brute force, replay, session hijacking, recovery channel spoofing, and endpoint abuse.
5. Design defense-in-depth when SFA must be used, while recognizing when to upgrade to MFA or phishing-resistant methods.
6. Write test criteria for login, expiration, replay, session locking, and account recovery.

## 2. Understanding the Word "Factor" Correctly

An authentication factor is **a category of evidence** used to prove control over a credential. Three common categories:

| Factor category | Meaning | Examples | Weaknesses to consider |
| --- | --- | --- | --- |
| **Knowledge** — something the user knows | Proving knowledge of a secret | Password, server-verified PIN | Can be guessed, leaked, shared, or entered into fake sites. |
| **Possession** — something the user has | Proving control of an enrolled device/key/channel | Cryptographic security key; device holding a private key; code sent to a registered channel in an appropriate context | Device, key, or delivery channel can be compromised; must prevent cloning/replay. |
| **Inherence** — trait of the user | Using a biometric trait for verification | Fingerprint, face | Sensor quality, anti-spoofing, privacy, and where data is processed matter greatly. |

Not every proof involving a device or communication channel automatically meets the assurance of an enrolled authenticator. For instance, **receiving an email** proves access to that mailbox at that moment—not legal identity or high-assurance account ownership.

### 2.1. Count Factors by Evidence Category, Not Screens

The following cases are commonly confused:

| Flow | Analysis |
| --- | --- |
| Username + password | **One knowledge factor**. The username is merely a claimed identifier. |
| Password + security question | Still relies solely on **knowledge**; two secrets do not create MFA. |
| Entering a password twice | One factor, checking the same evidence twice. |
| Entering only a TOTP code after picking an account | Can be an **OTP mechanism based on control of a secret/app**; a single code does not equal MFA without another independent factor. |
| Clicking only a login link sent via email | Typically authentication based on control of the **mailbox/link channel**, designed as a single-factor flow; assurance depends on mailbox and link protection. |
| WebAuthn requiring only **user presence** (UP) on the key/device, without user verification (UV) | May prove only control of **an authenticator**; check policy and protocol flags. |
| Passkey with on-device user verification (PIN/biometric) and cryptographic key proof | **Can be a multi-factor authenticator in a single gesture**, depending on enrollment, UV flag verification, and required assurance. Never assume all passkeys are SFA or all passkeys satisfy MFA by default. |
| Password + CAPTCHA | Still a single authentication factor; CAPTCHA limits automation, not another identity factor. |
| Password + IP/location/risk checks | Usually still SFA with **supplementary risk signals**. Environmental signals do not automatically become independent authentication factors. |

**Passwordless** means the user does not type a password; it **does not tell you** how many factors are used. Likewise, a "one-tap" UX may prove one or multiple factors within a single gesture.

## 3. What Does SFA Verify and What Does It Not Verify?

Suppose student An selects account `an@example.edu` and enters a password. The application checks the credential registered to that account. If verification succeeds, the application may establish a session for An.

What the system **can conclude**: the sender supplied evidence matching the account's credential.

What the system **cannot automatically conclude**: that the person is definitely the real-world An, was not tricked into entering the password on a spoofed website, is not using a compromised device, or is permitted to perform every action in the app. Those questions belong respectively to **identity proofing**, fraud prevention, and **authorization**.

### 3.1. Components and Trust Boundaries

~~~mermaid
flowchart LR
    C["User / device (claimant)"] -->|"Presents credential over protected channel"| V["Verifier / authentication service"]
    V -->|"Reads verifier or public key"| S[("Credential store")]
    V -->|"Auth outcome"| M["Session manager"]
    M -->|"Session cookie or token"| C
    C -->|"Request with session"| R["Application / API"]
    R -->|"Validates session and authorization"| M
~~~

This diagram shows logical functions; real systems may combine or split them across services. Identify the boundaries:

- **Device/browser → authentication service:** credentials can be leaked, swapped, entered on a fake origin, or replayed.
- **Authentication service → credential store:** stored data and access paths require protection; arbitrary applications should not have excessive secret-reading privileges.
- **Authentication service → session management:** issue authenticated sessions only after criteria pass; never trust client-asserted roles or auth results.
- **Session → resource:** every request must verify the session/token and **check authorization separately**, never skipping per-resource checks just because the user is signed in.

With email links or WebAuthn, this flow adds intermediate participants: the email system or authenticator performs part of the proof. Model those additional trust boundaries during design.

## 4. Common SFA Variants

### 4.1. Password-Only Login

**How it works:** the user identifies an account and sends a password over HTTPS; the server compares against a stored **password verifier** and decides whether to issue a session.

**Strengths:** ubiquitous, easy to integrate, requires no dedicated authentication hardware. **Limitations:** users reuse passwords, choose weak secrets, or fall for phishing; attackers replay breached credential lists across services.

Baseline defenses to learn:

1. Protect transport with HTTPS/TLS and keep passwords out of URLs, logs, analytics, and error messages.
2. Store password verifiers using an expensive password derivation function such as **Argon2id**, with a **unique random salt** per password; use scrypt/bcrypt where compatibility requires. Avoid plaintext, reversible encryption unless strictly necessary, or fast hashes alone like SHA-256.
3. Support long passwords and password managers; check against weak/breached passwords per policy; avoid forced periodic rotation without evidence of compromise.
4. Throttle and monitor login attempts across multiple signals (account, IP, behavior, timing) to resist brute force and credential stuffing; prevent adversaries from trivially locking out legitimate users permanently.
5. Return generic error messages for invalid logins; avoid leaking account existence via error text or exploitable response differences.
6. Upon success, create a **fresh random session**; keep session management, authorization, and anomalous login monitoring distinct.

Systems must also support upgrading password hash parameters over time, properly verified password changes, and session revocation when compromise is suspected.

### 4.2. Email Magic-Link Login

The application generates a **random, unpredictable token** and emails a login URL to the registered address. The user opens the link; the server checks the token, expiration, consumed status, and associated account before issuing a session.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant E as Registered Mailbox
    U->>A: Request login link
    A->>A: Create short-lived token, store secure verifier
    A->>E: Send email containing link
    E-->>U: User opens link
    U->>A: Present link/token
    A->>A: Check account, TTL, single-use status
    A-->>U: Create session if valid
~~~

This is **passwordless** but not automatically MFA: if the mailbox is compromised or the link leaks, an adversary can bypass authentication. Controls to evaluate include high token entropy, short lifetime, single-use enforcement, email rate limits, keeping tokens out of logs and analytics, and an appropriate `Referrer-Policy` to prevent referrer leakage.

**Practical UX note:** mail clients, anti-phishing scanners, or URL prefetchers may open URLs automatically. Prevent a passive scan from **consuming and completing login**; consider requiring an explicit confirmation gesture after opening the link, combined with binding to the initiating session when appropriate. Define behavior explicitly when a user starts on device A and opens email on device B.

### 4.3. OTP-Only or App/Device Code Login

OTPs have limited validity; **TOTP** is time-based while **HOTP** is counter-based. If an app accepts only an OTP code to log in without another independent factor, do not call that flow MFA.

Security depends on how the code source is enrolled, where the secret is protected, code uniqueness, attempt limits, time/counter synchronization, and preventing **reuse of an already accepted OTP**. For short codes, the server must limit attempts because the code space is small. OTPs can be phished in real time; being "one-time" does not make them **phishing-resistant**.

SMS and email codes inherit delivery-channel weaknesses; do not assume these channels ensure independence or suit high-risk accounts. Base policy on actual assurance requirements.

### 4.4. Device Key/Certificate-Only Login

A device can prove possession of a **private key** by signing a challenge. The server stores the public key to verify without ever receiving the private key. A client may use **mTLS** to prove control of a private key matching a trusted client certificate; the service must still map that machine identity and enforce authorization.

If the system checks only key possession without requiring another independent factor, this is a possession-based SFA flow. Assurance further depends on whether the key is hardware-backed, non-exportable, enrolled reliably, and safely rotated or revoked.

In WebAuthn, distinguish **user presence (UP)** from **user verification (UV)**. UP indicates an interaction such as touching a key; UV indicates the authenticator verified the user locally (e.g., PIN or biometric). The server must check flags matching policy. **A passkey with UV can satisfy multi-factor requirements in one authenticator**, so one cannot assume "signing in with one passkey" is always SFA.

### 4.5. Biometric-Only Login

Fingerprints and faces are usually used to **unlock a local authenticator on the device**, not sent to a server as templates for direct comparison. If a system verifies biometrics itself as sole evidence, it must address presentation attack detection, matching error rates, sensitive data handling, credential replacement, and fallback on failure.

In modern design, analyze **verification architecture and key protection** rather than assuming "uses a fingerprint, therefore secure." Unlike a password, a biometric trait cannot be rotated at will after exposure.

## 5. Analyzing the SFA Lifecycle Through an Example

Consider a hypothetical **CoursePortal** system where students access course materials. Students sign in using a **unique password**. Instructor accounts manage grades and more sensitive data, so the app must evaluate separate step-up requirements.

### 5.1. Credential Enrollment

The app creates a stable account ID, confirms necessary contact details, and sets a policy-compliant password. Passwords are handled only over protected channels; the server stores a salted verifier with appropriate cost parameters. Actions like **changing a password, adding a passkey, or changing a recovery email** require sufficiently recent verification rather than blindly trusting an existing cookie.

### 5.2. Safe Login

~~~text
Client -> HTTPS POST /login { identifier, password }
Server:
  check rate limits and abuse signals
  look up account + password verifier
  verify using dedicated password verification function
  if invalid:
      return generic login error, log appropriate event
  if valid:
      decide whether step-up is needed for sensitivity/risk
      if needed -> start additional verification transaction
      if qualified -> create fresh, unpredictable server-managed session ID
      return protected session cookie
Every request:
  validate session and permissions on requested resource
~~~

This pseudocode illustrates **control ordering**, not production code. Abuse detection should not rely solely on a single IP because many legitimate users share NAT; nor should differing errors for "account not found" vs. "wrong password" leak unnecessary details.

### 5.3. Maintaining and Terminating Sessions

For a web app using reference session cookies, an illustrative configuration is:

~~~http
Set-Cookie: __Host-session=<random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- **Secure** requires HTTPS transport; **HttpOnly** prevents normal JavaScript from reading the cookie; **SameSite** mitigates certain cross-site request scenarios.
- The **`__Host-`** prefix requires **Secure**, **Path=/,** and no **Domain** attribute, tightening cookie scope.
- Still defend against **CSRF** (e.g., CSRF tokens and/or Origin validation) and **XSS**, as malicious scripts can issue actions within the session even without reading an HttpOnly cookie.
- After login or privilege elevation, regenerate/rotate the session ID to prevent **session fixation**; enforce idle timeouts, absolute timeouts, logout, and revocation per policy.
- If using access tokens or JWTs, validate signature, issuer, audience, expiration, and required claims on the recipient side; never confuse signature validation with immediate revocation. Stolen tokens remain exploitable while valid unless additional bindings exist.

### 5.4. Account Recovery

When a student forgets their password, the system may send a reset link via a registered channel. However, if recovery is too weak, attackers bypass the login screen entirely. Recovery tokens must be unpredictable, short-lived, single-use, and rate-limited for sending and guessing; credential changes should be logged and notified to the owner. Consider revoking older sessions upon password reset.

More importantly, if a system upgrades from passwords to MFA, **recovery must upgrade to a commensurate assurance level**. You cannot claim MFA protection if support staff can disable MFA using a single piece of public data.

## 6. Threat Model for Single-Factor Authentication

| Threat | What does the attacker need? | Impact | Core controls |
| --- | --- | --- | --- |
| **Phishing** | Trick user into entering secret/code on fake site | Unauthorized login if credential is used promptly | Move to phishing-resistant authenticators when needed; session protection, anomaly monitoring, user education. |
| **Credential stuffing** | Breached email/password lists | Takeover of accounts reusing passwords | Password managers, unique passwords, breached-password checks, rate limiting, monitoring. |
| **Brute force / password spraying** | Ability to submit many attempts | Discover weak passwords or disrupt login | Multi-dimensional rate limiting, risk-aware throttling, generic error messages, anomaly detection. |
| **Code / link replay** | Previously captured OTP or token | Reuse evidence if verifier accepts it | Single-use or anti-replay challenges/OTPs, short TTLs, attempt limits, context binding. |
| **Email / SMS channel takeover** | Control over mailbox or phone number | Magic-link login, OTP capture, or unauthorized recovery | Backup channel policy, change alerts, stronger auth for sensitive actions. |
| **Verifier store breach** | Unauthorized database access | Offline password cracking | Argon2id/scrypt/bcrypt, unique salts, least-privilege access, monitoring, incident response. |
| **Session hijacking** | Valid session ID or access token | Bypass initial authentication | Secure cookies, TLS, XSS defense, token TTLs, session detection/revocation, re-auth when needed. |
| **Session fixation** | Ability to force victim onto an attacker-known session ID | Session takeover once victim signs in | Generate a fresh session ID upon authentication and privilege changes. |
| **Recovery abuse** | Weakness in credential reset flow | Takeover without knowing old credential | Commensurate recovery proof, secure tokens, attempt limits, alerts. |

**Key point:** perimeter controls (TLS, rate limits, CAPTCHA, monitoring) are valuable, yet do not turn a single password into MFA. Once the sole factor is compromised, those controls only reduce likelihood or abuse duration—they do not supply an independent second proof.

## 7. When Is SFA Enough, and When Must You Upgrade?

Decisions must reflect **risk, protected assets, and applicable compliance requirements**, not merely UI convenience.

| Hypothetical context | Design direction |
| --- | --- |
| Viewing public content with no account or private data | Authentication may not be needed. |
| Accounts with low-sensitivity personalization features | SFA can be a starting point if abuse, session, and recovery controls are solid; still plan paths to stronger methods. |
| Changing recovery email, password, payment method, or enrolling new credentials | Require **reauthentication / step-up** based on risk and sensitivity; a valid cookie alone is typically insufficient. |
| Accessing sensitive data, fund transfers, admin, production systems | Prefer appropriate MFA, especially **phishing-resistant** methods, plus authorization and monitoring. |
| Service-to-service APIs | Authenticate workloads with keys/certificates/tokens under lifecycle and scope controls; evaluate assurance and trust models separately from end users. |

### 7.1. Does Risk-Based Authentication Turn SFA into MFA?

Not necessarily. A system may inspect IP, device info, location, access velocity, and behavior to **deny, add friction, or trigger step-up**. If those signals are only used for risk scoring without verifying an independent factor, the flow remains SFA-based.

When risk requires MFA, the system must genuinely verify an appropriate additional factor or use a verified multi-factor authenticator; never mark "MFA passed" merely because a risk engine returned a low score.

### 7.2. Migrating from SFA to MFA

A practical rollout roadmap:

1. **Understand and measure current risks:** login incidents, password reuse, account recovery, admin accounts, and data protection requirements.
2. **Prioritize methods:** support phishing-resistant passkeys/WebAuthn where appropriate; if using TOTP, understand the anti-phishing limits of typed codes.
3. **Secure enrollment:** allow adding/removing factors only after recent authentication, send change alerts, and protect backup credentials.
4. **Adjust sessions and step-up:** distinguish newly logged-in sessions, stepped-up sessions, and time since last authentication; enforce server-side checks before sensitive actions.
5. **Design lost-device recovery:** recovery must match account policy, support users, and resist social engineering.
6. **Measure outcomes:** login completion rates, recovery volume, false lockouts, anomaly alerts, and accessibility.

## 8. Practice: Evaluating Three Designs

### Case A — Vocabulary Learning Website

Users enter an email and password to view study history. The system uses TLS, stores Argon2id verifiers, throttles login attempts, and issues session cookies.

**Assessment:** This is **knowledge-based SFA**. Technical controls reduce risk but do not defeat all phishing or compromised passwords. Propose a recovery mechanism and ways to encourage passkey adoption without locking users out.

### Case B — Internal Dashboard

Employees enter a password, answer "First pet's name?", and pass a CAPTCHA. The developer claims "three steps equals three factors."

**Assessment:** The claim is false. Passwords and security questions are both **knowledge**; CAPTCHA is not an authentication factor. For important internal data, replace with an appropriate multi-factor authenticator or combine independent factors matched to the threat model.

### Case C — Passkey in an Admin App

The application uses WebAuthn with fresh challenges, verifies signature and RP ID/origin, requires **UV**, and validates the UV flag per policy. The user performs one gesture on the device.

**Assessment:** The gesture count is one, yet **one cannot conclude it is single-factor**. The authenticator proves key control and performs local user verification; depending on assurance standards and implementation, this can serve as **a multi-factor authenticator**. Enrollment, recovery, sessions, and authorization still need protection.

## 9. Test Checklist for an SFA Flow

| Test case | Expected result |
| --- | --- |
| Valid identifier with wrong password | No session issued; error avoids leaking sensitive details. |
| Non-existent identifier | No useful enumeration leakage via errors or noticeably different processing times. |
| Rapid or distributed password attempts | System enforces anti-abuse controls and logs events without locking out masses of valid users. |
| Valid login | Fresh session ID created; never reuse a client-supplied unauthenticated session ID. |
| Reusing an already consumed or expired magic link | Link rejected; no additional session created. |
| Opening a magic link with an automated URL scanner | Passive scanning alone does not complete login. |
| Reusing an already accepted OTP | Code rejected by anti-replay policy. |
| Calling an API with an expired or wrong-audience token | API denies access. |
| Student session calling an admin API | API denies access for lack of authorization despite valid authentication. |
| Reusing a revoked session after logout | Access denied. |
| Requesting password/email change on an aged session | System demands re-authentication or step-up commensurate with risk. |
| Resetting password with an already consumed recovery token | Rejected; relevant events logged and alerted. |

Tests involving brute force, replay, or session hijacking must be run only against **authorized test accounts and environments** with appropriate rate caps.

## 10. Capstone Exercise

**Assignment:** Design single-factor login for CoursePortal v1, then write a plan to elevate protection for instructors.

Deliverables:

1. A **sequence diagram** from credential entry to first resource access.
2. A **credential lifecycle** table: enrollment, verification, change, revocation, and recovery.
3. A **trust boundary** map with at least five testable threats.
4. **Session** rules covering creation, timeouts, logout, cookie/token protection, and authorization.
5. A decision matrix for **keeping SFA vs. moving to MFA** by account sensitivity, with matching recovery flows.

Challenge your design with questions: "If a student's password leaks, what controls still hold?", "If the mailbox is hijacked, can the account be taken over?", "If a malicious script runs in the browser, is HttpOnly enough?", "If a user logs in with a passkey, did the server verify the UV flag?"

## 11. Self-Check Questions

1. Why do username + password count as one factor?
2. When can a magic link be a single-factor flow, and what is its biggest risk?
3. Why is password + security question not MFA?
4. What is the difference between **user presence** and **user verification** in WebAuthn?
5. Why are "passwordless" and "single-factor" not synonymous?
6. What defense layers are needed beyond checking the password?
7. How do a phished credential and a stolen session differ in attack path?
8. Why can recovery nullify the protection of a strong login flow?
9. Under SFA, before which actions should the system require step-up?
10. What test cases prove your anti-replay controls work?

**Self-review benchmark:** A solid design explains **what evidence is verified, who verifies it, which boundaries are trusted, what happens when the sole factor is compromised, and how sessions and recovery are protected**. If any of these questions remain unanswered, choosing a library or login UI template is premature.

### Further Reading

- **NIST SP 800-63** (digital identity and authenticator assurance guidelines): to understand authenticator classifications and assurance requirements.
- **OWASP Authentication Cheat Sheet, Password Storage Cheat Sheet, Session Management Cheat Sheet, and Forgot Password Cheat Sheet**: for implementation control checklists.
- **W3C Web Authentication (WebAuthn)** and **FIDO Alliance**: to understand UP/UV, public-key credentials, phishing resistance, and passkeys.
- **OWASP ASVS**: to translate design requirements into application verification criteria.

In production implementations, always verify current standard versions, device characteristics, your threat model, and applicable compliance requirements.
