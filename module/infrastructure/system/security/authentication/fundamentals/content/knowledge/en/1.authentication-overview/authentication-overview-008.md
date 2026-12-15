# Authentication Learning Roadmap

Authentication is the process of verifying whether a subject controls the identity evidence they claim to possess. In real-world systems, it is far more than a login screen: from account creation, credential issuance and management, prompting for additional authentication factors, issuing sessions or tokens, federating with an identity provider, to when users lose a device and need to recover access—every step creates a trust boundary.

This lesson outlines a **learning roadmap for authentication from fundamentals to system design**. Learners will systematically study passwords, MFA, passkeys, certificates, sessions, tokens, identity federation, and account recovery; while learning how to defend against phishing, replay, and login abuse and validate authentication flows through threat modeling.

## 1. Destinations of the Roadmap

Upon completion, you will be able to:

1. **Distinguish identity, authentication, and authorization**; identify who asserts identity, who verifies it, and who makes access decisions.
2. **Select risk-appropriate authentication mechanisms**: passwords, OTP, authenticator apps, security keys, passkeys, or certificates.
3. **Design credential lifecycles**: enrollment, secure storage, usage, rotation, revocation, and recovery.
4. **Explain sessions and tokens**: issuance, verification, refresh, expiration, logout, theft prevention, and replay defense.
5. **Read and design a federated login flow** using OpenID Connect (OIDC), understanding the boundary between OAuth 2.0 and login.
6. **Draw trust boundaries and threat models** for login, MFA, federated login, and account recovery; propose concrete security tests.
7. **Evaluate user experience** without trading off security: measured error handling, fallback methods, accessibility, and incident monitoring.

This is a **knowledge-dependency roadmap**, not a checklist of technologies to memorize. A technology only becomes meaningful when you understand what it checks, which components it trusts, and how it responds if a component is compromised.

## 2. Knowledge Map: Concepts to Keep Separate

| Concept | Question to Answer | Example |
| --- | --- | --- |
| Identification | Who does the subject claim to be? | Entering an account name or picking an organization account. |
| Identity proofing | What basis ties a real person/entity to the digital identity? | Document-matching process when opening an account requiring legal verification. |
| Credential enrollment | Which account is the authentication evidence registered to? | Binding a new passkey after sufficiently strong authentication. |
| Authentication | Can the subject prove control over the credential? | Verifying a password or WebAuthn signature. |
| Authorization | What is the authenticated subject allowed to do? | Only administrators can modify policies. |
| Session | How does the system maintain context after authentication? | Session cookie with expiration and revocation capability. |
| Federation | Under what conditions does the app trust assertions from another identity system? | App accepts a valid ID token from an OpenID Provider. |
| Recovery | How is access regained when credentials are lost? | Using backup codes or a verified recovery workflow. |

**Three foundational questions** when inspecting any mechanism:

- **What is the evidence?** A memorized secret, a possessed device/key, or biometric traits used to unlock an authenticator? Local biometrics do not automatically imply the server receives or stores biometric data.
- **Who verifies the evidence?** The application server, a dedicated identity service, an authenticator, a CA, or a federated partner?
- **What remains trustworthy after authentication?** The server may issue a session/token, yet proof of a successful login does not make every subsequent request automatically safe or authorized.

### 2.1. Viewing the System Through Trust Boundaries

~~~mermaid
flowchart LR
    U["User / device"] --> B["Browser or app"]
    B -->|Credential or authentication request| AS["Authentication service"]
    AS -->|Verify / update| CS[("Credential store")]
    AS -->|Session or token| B
    B -->|Cookie / access token| API["Resource server / API"]
    API -->|Validate session or token| V["Verifier / session store"]
    AS <-->|Identity federation when applicable| IDP["External identity provider"]
~~~

The diagram above is a conceptual model and does not imply every credential passes through the application: with WebAuthn, the authenticator signs a challenge bound to origin/RP ID; with federated login, the application redirects to the identity provider. The connecting arrows are where to ask: **can data be modified, copied, replayed, stolen, or forged by another party?**

When analyzing a flow, mark at least four boundaries: **user device ↔ browser/app**, **application ↔ authentication service**, **authentication service ↔ credential/key store**, and **application ↔ external identity system**. Network, process, origin, and administrative boundaries may differ; a TLS connection only protects part of the problem.

## 3. Learning Sequence and Deliverables

| Stage | Core Content | Prerequisites | Self-Verification Deliverable |
| --- | --- | --- | --- |
| 0 | Foundational language and threat modeling | Basic HTTP, HTTPS, cookies | Draw actors, assets, and trust boundaries. |
| 1 | Identity and credential lifecycle | Stage 0 | Describe enrollment, issuance, rotation, and revocation of credentials. |
| 2 | Passwords and login endpoint protection | Stage 1 | Sketch secure password login and test cases. |
| 3 | MFA, passkeys, WebAuthn | Stage 2 | Compare phishing/replay resistance across methods. |
| 4 | Certificates and service-to-service authentication | Stages 0–3 | Distinguish server TLS, mTLS, and user authentication. |
| 5 | Sessions, cookies, tokens, and logout | Stages 2–3 | Design session lifecycle, refresh, and revocation. |
| 6 | OAuth 2.0, OIDC, and identity federation | Stage 5 | Draw Authorization Code + PKCE flow and token verification rules. |
| 7 | Recovery, account linking, and factor changes | Stages 1–6 | Model recovery paths with appropriate assurance. |
| 8 | Defense, monitoring, and end-to-end design | All prior stages | Complete a threat model, test suite, and sample design doc. |

You can use **8 weeks at roughly 4–6 hours/week** as a reference pace: week 1 for stages 0–1, week 2 for stage 2, week 3 for stage 3, week 4 for stages 4–5, week 5 for stage 6, week 6 for stage 7, and weeks 7–8 for stage 8 and the capstone project. With less time, preserve the dependency order and stretch the pace; there is no need to study every standard to the same depth upfront.

## 4. Stage 0 — Read the Problem Correctly Before Picking Tech

**What to learn:** HTTP request/response, HTTPS/TLS, origin and cookies; client/server; authentication versus authorization; to what extent an adversary may control devices, networks, fake websites, leaked credentials, or dependent servers. Learn the terms **threat actor**, **asset**, **attack surface**, **trust boundary**, **security control**, and **residual risk**.

**Practice:** Take a hypothetical **StudyHub** app with students, instructors, and admins. Diagram a student logging in and viewing their profile. List assets to protect: user identity, credentials, session cookies, tokens, profile info, and admin rights. Mark where the browser sends data, where the server verifies it, and where the system makes authorization decisions.

**Pass this stage when:** You can demonstrate that "knowing an email" is not authentication proof; "being logged in" does not inherently grant admin rights; a request with a valid cookie still needs resource-level permission checks.

## 5. Stage 1 — Identity and Credential Lifecycle

**What to learn:** Account registration, verifying control of email/phone if needed, linking internal account IDs with external identifiers, credential enrollment and removal, changing contact info, account locking, permission revocation, and data deletion per product requirements. Distinguish **stable account identifiers** from mutable attributes like email or display name.

**Design principle:** A verified email can serve as a contact/recovery channel, yet should not be the immutable primary key for linking accounts. Adding a new credential, changing a phone number, or changing MFA methods are sensitive operations: require recent authentication commensurate with risk, notify of changes, and provide mechanisms to handle actions not initiated by the account owner.

**Practice:** Draw a state machine: **newly created account → credentialed → active → needs re-verification → locked/revoked → closed**. For each transition, record the actor, required evidence, and logs to retain.

**Pass this stage when:** You can describe how to stop attackers from taking over an account by arbitrarily adding credentials or changing recovery addresses.

## 6. Stage 2 — Passwords: From Storage to Login

**What to learn:** Passwords are a *something you know* factor. On the server, store a **password verifier** produced by a password-derivation function with a unique random salt per password and appropriate cost parameters (prefer Argon2id where supported; scrypt/bcrypt when compatibility requires). Do not store plaintext passwords or bare fast hashes like SHA-256. Transport needs TLS; never write passwords into logs, analytics, or URLs.

Basic flow:

1. Receive identifier and password over HTTPS; validate input and apply request limits accounting for account, IP/source, device, and risk of accidental lockouts.
2. Look up the account and check the verifier with a dedicated function, avoiding leaking account existence via error text or overly obvious processing differences.
3. If the account requires MFA, create a **pending login transaction**, time-limited and bound to this login attempt. Do not issue a fully authenticated session yet.
4. Once sufficient evidence is verified, create a new session and log the security event; never let the client pick session IDs or permissions.

~~~text
POST /login
  check request rate limits
  look up account and verifier
  if invalid -> return generic login error
  if MFA needed -> create short-lived challenge, do not issue full session
  if authentication complete -> create new server-side session
~~~

**Practice:** List test cases for wrong password, repeated failures, non-existent account, leaked password, password change, concurrent logins, and upgrading hash cost parameters. Evaluate why permanently locking accounts after a few wrong attempts can be abused by attackers to cause denial of service.

**Pass this stage when:** You can explain the difference between cost-tuned hashing and decryptable encryption, while designing defenses against credential stuffing and password spraying without needlessly harming legitimate users.

## 7. Stage 3 — MFA and Passkeys: Raising Authentication Assurance

**What to learn:** MFA combines **independent factor categories**: something you know (password/PIN), something you have (device, security key), and something you are (biometrics). Two passwords or a password plus a security question do not automatically make two factors. Biometrics usually unlock an authenticator device and require examining where matching occurs.

| Method | What to Understand | Typical Risks / Limitations |
| --- | --- | --- |
| SMS OTP | Time-limited code sent to a phone number | SIM swapping, code theft, phishing; carrier dependency. |
| App-based TOTP | Code generated from shared secret and time | Can be entered on a fake site and used immediately; must protect the secret and block reuse. |
| Push confirmation | Device approves login request | Push bombing, accidental approval; show transaction context/binding when possible. |
| FIDO2 security key / passkey | Authenticator signs challenge with private key; server verifies with public key | Strong phishing resistance via RP ID/origin binding; still must protect sessions, enrollment, and recovery. |

With **WebAuthn**, the server registers the credential's public key and issues a **fresh, unpredictable, single-use or replay-protected challenge** for each authentication. The authenticator signs challenge data bound to the relying party; the server verifies the challenge, origin, RP ID hash, signature, and required flags per policy. **The private key is never sent to the server**. Passkeys may sync across devices via platform ecosystems; assurance levels of syncing and recovery mechanisms must be evaluated separately when defining policy.

**Practice:** Design two paths for StudyHub: **password + TOTP** and **passkey**. For each path, diagram factor enrollment, usage, and device loss. Explain why a fake login page can capture a TOTP code yet struggles to use a WebAuthn signature for the legitimate domain when hosted at a spoofed origin.

**Pass this stage when:** You can distinguish standard MFA from **phishing-resistant** methods and recognize that MFA cannot fix a stolen session cookie or an overly weak factor-enrollment flow.

## 8. Stage 4 — Certificates and Machine-to-Machine Authentication

**What to learn:** In standard TLS, browsers inspect the **server certificate** to authenticate the server and establish a secure channel; this **does not authenticate end users**. With **mutual TLS (mTLS)**, the client also presents a certificate and proves private-key possession, fitting certain machine-to-machine, managed-device, or enterprise models. Understand certificate chains, trust stores, domain/SAN names, expiration, issuance, key rotation, and revocation.

**Practice:** Diagram a worker service calling an internal API over mTLS. Separate two decisions: **is the client certificate trusted?** and **which endpoints is that service identity allowed to call?** Document how certificates are distributed and rotated before expiry.

**Pass this stage when:** You stop confusing website TLS certificates with user account login, and stop treating "TLS handshake succeeded" as proof sufficient to grant all application permissions.

## 9. Stage 5 — Sessions, Cookies, and Tokens

After authentication, the application must maintain login state across requests. Two common models:

- **Reference sessions:** the browser holds an unpredictable random value, and the server maps it to a session record with identity, permissions/context, expiration, and revocation status.
- **Self-verifiable tokens (e.g., signed JWTs):** the resource server verifies the signature and required claims such as issuer, audience, expiration, and not-before if present; permissions and revocation policies still need design. Opaque tokens are also common and can be checked via the issuer/introspection system.

**What to learn:** Session fixation, cookie theft, CSRF, XSS, access tokens, refresh tokens, token replay, lifetimes, idle timeouts, and absolute timeouts. Distinguish **access tokens** used to call resources from **ID tokens** used by client apps to receive authentication event details from OIDC; an ID token is not an arbitrary API access pass.

Example session cookie for an HTTPS web app:

~~~http
Set-Cookie: __Host-session=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

This is an illustrative example, not a complete configuration for every app. The **__Host-** prefix requires **Secure**, **Path=/,** and no **Domain** attribute. **HttpOnly** limits JavaScript from reading the cookie; **Secure** sends only over HTTPS; **SameSite** reduces some cross-site cookie transmission scenarios yet does not replace CSRF controls when needed. For state-changing requests, use appropriate CSRF defenses such as CSRF tokens and/or Origin checks depending on architecture. XSS can still perform actions under the user's session even without reading an HttpOnly cookie.

**Practice:** Describe post-login session creation, **rotating session IDs on privilege change or authentication completion**, logout, logout across all devices, expired session handling, and session handling on password/credential change. If using refresh tokens, learn refresh token rotation and reuse detection; consider sender-constrained tokens like DPoP or mTLS when the threat model calls for it.

**Pass this stage when:** You know where to validate tokens, avoid placing access tokens in URLs, pick token storage by client model, and explain why logout with self-contained JWTs demands explicit lifetime or revocation strategies.

## 10. Stage 6 — Federated Login: OAuth 2.0 and OpenID Connect

**What to learn:** **OAuth 2.0** is an **authorization** framework enabling a client to obtain scoped access to resources; **OpenID Connect (OIDC)** builds an **identity authentication** layer on OAuth 2.0. Consequently, "having an access token" is not enough to infer who the user is or how they authenticated. SAML is another federation approach common in enterprise integrations; learn assertions, issuers, audiences, and trust configuration before implementing.

For modern web or mobile apps, master **Authorization Code Flow + PKCE** first. Understand the roles of user agent, client, authorization server/OpenID Provider, and resource server; the **state** parameter binding responses to requests, **nonce** in OIDC contexts to stop ID token replay, PKCE binding the authorization code to the initiating client, and exact redirect URI matching rules.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as StudyHub App
    participant I as OpenID Provider
    U->>A: Select federated login
    A->>I: Redirect with state, PKCE, and OIDC parameters
    I->>U: Authenticate per IdP policy
    I-->>A: Return authorization code and state
    A->>I: Exchange code with code_verifier at token endpoint
    I-->>A: Return tokens per scope and protocol
    A->>A: Validate issuer, audience, signature, expiration, nonce, and context
    A-->>U: Create app session for linked identity
~~~

This is a simplified flow. In implementation, the app must verify state before using callback results, protect client credentials when present, validate the ID token per protocol rules, and link only via trusted **issuer + subject**. Email or display names can change, collide, or be unverified; **never merge two accounts merely because emails match**.

**Practice:** Sketch a "Sign in with Organization" screen and callback; list what happens if state is wrong, code is reused, redirect URI is invalid, issuer is unexpected, or the user logs in via a different IdP than before. Add a re-authentication workflow when linking an additional identity to an existing account.

**Pass this stage when:** You can explain which providers the app actually trusts, how login results are verified, and the account takeover risk of faulty account linking.

## 11. Stage 7 — Account Recovery and Fallback Weaknesses

**What to learn:** Lost passwords, lost phones, lost passkeys, device upgrades, email changes, and lost IdP access create distinct recovery cases. A system with phishing-resistant passkeys that allows resetting all credentials via weak security questions will have its effective protection capped by that recovery path.

A recovery process must answer:

1. **What is the fallback evidence?** Single-use backup codes, a pre-registered secondary credential, support verification workflows, or other controls commensurate with account risk.
2. **Which channel is controlled?** Email/SMS is a communication channel; receiving a message is not automatically sufficient for all accounts and all access tiers.
3. **What properties do recovery tokens have?** Unpredictable, short-lived, single-use, securely stored/verified, absent from logs; attempt limits and result notifications.
4. **What happens after recovery?** Consider revoking or re-checking sessions, notifying via registered channels, requiring re-enrollment of needed factors, and delaying sensitive actions when risk is high.

**Practice:** For a StudyHub administrator account, design two cases: holding one backup security key versus losing all devices. Diagram system decisions, when support staff may intervene, evidence to retain, and how to prevent attackers from exploiting support to bypass MFA.

**Pass this stage when:** You can evaluate the full account lifecycle across **both the strongest login path and the weakest recovery path**, not just the login screen.

## 12. Stage 8 — Mapping Mechanisms to Attack Patterns

| Scenario | Exploited Boundary | Defenses to Learn and Test |
| --- | --- | --- |
| Phishing for passwords/OTP | User → fake website | Phishing-resistant methods like WebAuthn; user guidance; anomalous login monitoring. |
| Credential stuffing / password spraying | Login endpoint → credential store | Non-reused passwords, leaked-password checks per policy, multi-signal rate limiting, anomaly detection. |
| Replay of OTP, challenge, or authorization code | Client → verifier/callback | Short-lived non-reusable challenges, transaction binding, PKCE/state/nonce per context, expiration checks. |
| Session hijacking/fixation | Browser → application | HTTPS, protected cookies, ID regeneration on login/elevation, XSS defense, timeout and revocation management. |
| CSRF | Other website → browser with cookies | Appropriate SameSite, CSRF token/Origin check, never use GET for state-changing actions. |
| Token used at wrong recipient | Client/API → resource server | Validate issuer, audience, signature, expiration, scope/permissions, and client binding if present. |
| Account theft via recovery | Requester → recovery workflow | Commensurate recovery evidence, alerts, attempt limits, controls on sensitive actions. |
| Erroneous identity linking | Application → external IdP | Link via subject + issuer, validate ID token, require re-authentication when changing links. |

**Visibility and operations:** Log successful/failed logins, attempts to add or remove credentials, MFA changes, recovery, session issuance/revocation, and anomalous logins with minimal required data. Restrict log access, avoid storing secrets/tokens/passwords, monitor failure rates, and set reasonable alert thresholds. Detection systems must also weigh **false positives**: protections should not lock out large numbers of legitimate users.

## 13. Capstone Project: Designing Authentication for StudyHub

**Context:** StudyHub has three roles: students, instructors, and administrators; it includes a web client, an API, and a background job calling internal services. Students can use passkeys or password + MFA; instructors can link their school IdP; administrators must re-authenticate before sensitive actions. These are hypothetical design-practice requirements, not a default configuration for every product.

### 13.1. Design Document Deliverables to Complete

1. **Identity model:** immutable internal account ID; lists of identifiers, credentials, and IdP links; permission rules per role.
2. **Sequence diagrams:** registration, password + MFA login, passkey login, OIDC login, session refresh, logout, and recovery. Clearly mark challenge sources, verification points, and trusted data.
3. **Session/token rules:** suitable session types for web/API, lifetimes, rotation and revocation methods, per-request permission checks, re-authentication policy.
4. **Threat model:** at least one threat at every trust boundary, impact, controls, and residual risk.
5. **Test suite:** covering success paths, failure paths, and safely simulated attack behaviors in a test environment.

### 13.2. Example Testable Acceptance Criteria

| Test Case | Expected Outcome |
| --- | --- |
| Stranger knows email but enters wrong password repeatedly | Cannot log in; endpoint limits abuse without revealing account existence. |
| Correct password but incomplete MFA | Does not receive a full-privilege session; pending transaction expires or cancels safely. |
| Replaying an old WebAuthn challenge | Rejected by the system's anti-replay mechanism. |
| Using a token whose audience differs from StudyHub API | API rejects it. |
| Accessing an admin route with a student session | Rejected by server-side authorization checks. |
| Logging in and reusing an old unauthenticated session ID | Cannot elevate the pre-login session into the new authenticated session. |
| Linking callback has wrong state or unknown issuer | Does not complete login or link account. |
| Reusing an already consumed recovery link | Link is no longer valid. |
| Account owner deletes their last credential | System prevents self-lockout or requires a safe replacement workflow. |
| Background job presents a valid certificate lacking required permissions | Internal API denies the action. |

### 13.3. A Design Review Pass

Walk through every diagram as an attacker: "What if I have a leaked password without the device?", "What if I have the session cookie without the password?", "What if a user visits a spoofed site?", "What if the IdP returns an unexpected subject?", "What if all recovery factors are lost?" Every question must lead to **a verifiable system behavior**, rather than a vague promise that "security is handled."

## 14. Self-Assessment and Next Steps

Test yourself by answering these questions without checking notes:

1. How do authentication, authorization, and identity proofing differ?
2. Why is storing only a SHA-256 hash of a password insufficient?
3. Why can OTPs be phished while WebAuthn resists phishing?
4. Who does a server TLS certificate authenticate? When is mTLS used?
5. How can session cookies and access tokens be attacked after a user passes MFA?
6. How do OAuth 2.0 and OIDC differ in purpose? What must be verified in an ID token?
7. Why can linking two accounts by matching email lead to account takeover?
8. How does a weak recovery path undermine a strong login mechanism?
9. How would you test defenses against replay, login abuse, and session fixation?
10. In a new design, how do you identify trust boundaries before picking libraries or protocols?

If you cannot answer a question, return to **the relevant stage and update your StudyHub diagrams**. If you can answer it but haven't proven it with test cases, keep practicing. **Completing the roadmap** means you can explain your choices, draw accurate flows, pinpoint trust boundaries, and demonstrate the system's defensive behavior.

Paths for deeper study beyond fundamentals: **WebAuthn/FIDO2 and passkey lifecycles; OAuth 2.0/OIDC security best practices; NIST SP 800-63 on identity and authentication assurance; OWASP Authentication, Session Management, and Forgot Password Cheat Sheets**. Read current versions of standards documents before applying them to a specific product. In real-world design, tailor choices to account types, action sensitivity, client platforms, and your team's operational capacity.
