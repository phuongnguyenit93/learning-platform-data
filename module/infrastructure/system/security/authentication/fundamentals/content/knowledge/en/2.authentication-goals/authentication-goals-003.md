# Reducing Unauthorized Access

## 1. Why Is This a Core Authentication Goal?

**Unauthorized access** occurs when a subject uses a system, account, or resource without corresponding permission. In practice, attackers may know leaked passwords, spoof login pages, hijack user sessions, exploit account recovery processes, or abuse unintended account linking. Consequently, placing a login form in front of an application is not enough to prevent unauthorized access.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, we explore how to use credentials, passwords, multi-factor authentication (MFA), passkeys, certificates, tokens, and sessions to verify identity, while also securing identity-linking and account-recovery flows. With the goal of **reducing unauthorized access**, the critical design question is:

> What evidence is sufficiently trustworthy for the system to trust that this request genuinely comes from the claimed subject, at the current time and in the current context?

Three concepts often appear together but address different problems:

| Concept | Question to answer | Example |
| --- | --- | --- |
| **Identification** | Who does the subject claim to be? | Entering username alice@example.com. |
| **Authentication** | Is there sufficiently trustworthy evidence for that claim? | Verifying a passkey or password with MFA. |
| **Authorization** | What is the authenticated subject allowed to do? | Alice may view only her own invoices. |

A validly authenticated session **does not** automatically grant access to all data. Conversely, API authorization checks cannot save a system if an attacker has already compromised an account that legitimately holds the permissions. Both layers of defense must work together.

The practical goal is not to claim absolute elimination of all attacks. The goal is to **reduce the likelihood of success, limit damage when one layer fails, detect anomalous behavior, and provide a way to revoke access**.

## 2. Identifying Assets, Adversaries, and Trust Boundaries

Before choosing a login mechanism, identify what needs protection:

- **Authentication evidence:** passwords, passkey or certificate private keys, OTP codes, recovery codes.
- **Login persistence data:** session IDs, access tokens, refresh tokens, and cookies.
- **Sensitive operations:** adding login devices, changing passwords, altering MFA methods, linking identity providers, changing emails, and recovering accounts.
- **Target data and functions:** personal profiles, transactions, enterprise data, and permission-gated APIs.

Attackers do not necessarily break cryptography. They usually target weaker links: reusing passwords leaked from other services, tricking users into entering OTPs, stealing cookies, sending bulk password guesses, or manipulating support workflows to take over accounts.

### Trust Boundary Diagram

~~~mermaid
flowchart LR
    U["User / browser<br/>(untrusted environment)"]
    E["Application entry point<br/>TLS, abuse prevention"]
    A["Authentication service<br/>verifies evidence"]
    I[("Identity and<br/>credential store")]
    S[("Session / token store<br/>and revocation state")]
    R["Resource API<br/>checks permissions"]
    U -->|"Credential or challenge response"| E
    E --> A
    A <--> I
    A <--> S
    E -->|"Request with session"| R
    R -->|"Verify session / permissions"| S
~~~

The diagram is a conceptual model and does not mandate deploying separate services. The critical boundary lies between **client-supplied data** and **server-verified decisions**:

1. The client may send an account name, credential, token, or UI flag, but must never decide “logged in” or “is administrator”.
2. The server must verify authentication evidence using an appropriate mechanism; all sensitive actions rely on the verified result.
3. Every request to a protected resource must validate the session/token and enforce corresponding permissions.
4. Data from external Identity Providers (IdPs) must be validated for signature, issuer, audience, expiration, and proper identity mapping, rather than trusting anything displayed in the browser.

**Key insight:** even if passwords are well protected, if the “forgot password” path allows account takeover using publicly available information, the trust boundary is still broken.

## 3. Pathways Leading to Unauthorized Access

| Attack type | How attackers proceed | Primary risk | Typical mitigation layers |
| --- | --- | --- | --- |
| **Credential stuffing** | Trying account/password pairs leaked elsewhere in bulk. | Successful login due to user password reuse. | Passkeys, MFA, anomalous login detection, multi-dimensional rate limiting. |
| **Password spraying / brute force** | Trying a few common passwords across many accounts, or repeatedly guessing one account. | Exploiting weak passwords and unlimited attempt capacity. | Block weak/leaked passwords, rate controls per account and source, alerts. |
| **Phishing and OTP relay** | Directing users to fake sites, capturing passwords and OTP codes nearly in real time. | Attacker completes a valid login. | Origin-bound passkeys/WebAuthn, user awareness, device and session controls. |
| **Replay** | Replaying captured authentication evidence or messages. | System accepts stale evidence. | Nonce-backed challenges, short lifetimes, one-time checks, and context binding. |
| **Session / token hijacking** | Extracting cookies or tokens from compromised devices, apps, or logs. | Bypassing login and sometimes MFA. | Cookie/token protection, appropriate TTLs, session detection and revocation, re-authentication for sensitive actions. |
| **Account recovery abuse** | Compromising email, phone number, recovery codes, or manipulating support. | Changing credentials and locking out the owner. | Abuse-resistant recovery flows, change alerts, strong verification, and revoking old sessions. |
| **Incorrect identity linking** | Binding an external login identity to an internal account they do not own. | Account takeover via SSO/social login. | Validate stable issuer and subject, require proof of ownership and re-authentication when linking. |

These controls do not replace each other. **MFA** helps when a password leaks but does not by itself stop a stolen session; **rate limiting** reduces bulk guessing but does not address users entering passwords and OTPs on a phishing site; **short-lived tokens** limit abuse duration but do not ensure initial token issuance was secure.

## 4. Designing Defenses Across the Identity Lifecycle

### 4.1. Enrollment and credential setup

At account creation time, the system must control how an identity is bound to authentication methods:

- Verify control of email addresses or phone numbers when using them as contact or recovery channels. Receiving an email **only proves mailbox control at that point in time**, not legal identity.
- If using passwords, encourage long, unique passwords and support password managers. On the server, store **salted password hashes** using a dedicated algorithm like Argon2id, scrypt, or bcrypt properly configured; never store plaintext or reversible encryption for reuse.
- If using FIDO2/WebAuthn passkeys, the server stores the **public key** and credential metadata; the private key is protected within the authenticator or platform key sync mechanism. At login, the authenticator signs challenge data, and the server checks the signature, challenge, origin, RP ID, and related policy requirements.
- Protect **enrolling additional credentials** as well. If someone holding a stolen session can add a new passkey without re-authentication, they can maintain long-term access.

### 4.2. Login and multi-factor verification

A password is **something the user knows**; a device/security key is **something the user has**; biometrics usually unlock a local authenticator rather than sending raw biometric data to the server.

**MFA** combines appropriate factor categories so a leaked password alone is insufficient to log in. However, MFA methods vary in phishing resistance:

| Mechanism | Strengths | Limitations to understand |
| --- | --- | --- |
| Password only | Ubiquitous, easy to integrate. | Can be guessed, reused, or phished. |
| Password + TOTP code | Reduces the impact of a leaked password alone. | Codes can be phished and relayed within the validity window. |
| Password + SMS OTP | Adds a step beyond password alone. | Relies on phone numbers; vulnerable to SIM swap and phishing. |
| Passkey / WebAuthn security key | Cryptographic key-based authentication bound to legitimate website/app; strong phishing resistance. | Requires managing devices, syncing, and secure key recovery/enrollment workflows. |
| Client certificates in mTLS | Useful for device or system-to-system authentication. | Requires managing key lifecycles, certificates, CA trust, and revocation; does not by itself prove the human operator. |

Passkeys with proper user verification can meet strong authentication requirements without needing a password. Avoid forcing users into a phishable code after every passkey authentication by default; choose assurance levels matching system requirements and operation risk.

To mitigate **large-scale automated login attempts**, deploy layered controls:

1. Limit attempts by **account, source, and device/context signals**, even across multi-server deployments.
2. Apply progressive delays, additional challenges, or selective blocking on anomalous signals; avoid indefinite account lockouts based on a single IP or a few wrong guesses, which attackers can exploit for denial of service.
3. Keep error responses uniform enough to limit **account enumeration** via message content, error codes, or exploitable timing differences.
4. Never treat IP, location, or device fingerprint as standalone identity evidence; they are only signals supporting risk evaluation.

### 4.3. Protecting sessions and tokens after login

Successful login is only the **beginning** of a request sequence. If an attacker obtains a session ID or bearer token, they can access resources without re-entering credentials.

For **cookie-based browser sessions**, a typical design requires:

- Delivery over HTTPS; setting **Secure**, **HttpOnly**, and **SameSite** attributes appropriate to the application flow.
- Generating unpredictable session IDs with a cryptographic random generator; rotating the session ID on login or privilege elevation to reduce session fixation.
- Enforcing session lifetimes, idle timeouts where appropriate, plus logout and server-side session revocation capabilities.
- Protecting state-changing requests against **CSRF** when cookies are sent automatically, e.g., with CSRF tokens and appropriate Origin/Referer checks. `SameSite` helps reduce risk but should not be the sole control for all scenarios.

For **access tokens/refresh tokens**:

- Accept tokens only over secure channels; never put tokens, verification codes, passwords, or recovery codes in URLs, logs, or analytics tools.
- If the token is a JWT, validate the signature using trusted algorithms/keys, along with **issuer**, **audience**, expiration, and required claims; never just decode the payload and trust its contents.
- Design access tokens with appropriate lifetimes; protect refresh tokens more tightly, rotate or sender-constrain tokens when architecture permits, and provide compromise detection/revocation.
- For both cookie/sessions and tokens, require re-authentication when changing credentials, adding authenticators, transferring funds, exporting sensitive data, or performing high-risk actions.

**OAuth 2.0** is primarily an authorization framework, whereas **OpenID Connect (OIDC)** adds an identity authentication layer. An access token used to call an API is not inherently proper evidence for an application to conclude who just logged in; obtaining identity from OIDC requires properly validating the ID token and protocol context.

### 4.4. Account recovery and linking

Recovery is an **alternative authentication path**. Consequently, its checks cannot be set so weak that they nullify MFA or passkeys used in normal login.

- Issue recovery codes/links with sufficient randomness, short lifetimes, single use, and bound to a specific account/flow; store verification records securely if auditing is needed.
- Never use security questions based on easily discoverable data (hometown, relatives' names, etc.) as a sole factor.
- Handle forgot-password requests with responses that do not disclose account existence; rate-limit dispatch frequency to prevent spam and enumeration.
- Send notifications when changing credentials, recovery addresses, MFA, or upon suspicious logins; for sensitive accounts, consider delays or enhanced checks on high-risk changes.
- After confirming an account takeover incident or completing sensitive recovery, revoke old sessions/tokens as appropriate and provide ways to view and sign out devices.
- When linking Google, enterprise, or another IdP login, bind by the verified **stable issuer + subject** pair. Never automatically merge solely because emails match across two accounts; require proof of control over both the existing account and the new identity commensurate with risk.

## 5. Example of a Controlled Login Flow

Suppose a record management service allows login via password + TOTP or passkey. Someone attempts repeated logins to an employee account from an unfamiliar network.

~~~mermaid
flowchart TD
    A["Receive login request"] --> B{"Abuse limit<br/>exceeded?"}
    B -->|Yes| X["Delay / temporary block<br/>and record signal"]
    B -->|No| C["Verify credential<br/>on server"]
    C -->|Invalid| F["Return generic error<br/>and log failure"]
    C -->|Valid| D{"Policy requires<br/>additional verification?"}
    D -->|Yes| E{"Additional factor /<br/>challenge valid?"}
    E -->|No| F
    E -->|Yes| G["Create fresh session<br/>with valid scope"]
    D -->|No| G
    G --> H["Return secure cookie/token<br/>log login event"]
    H --> I["Each API continues checking<br/>session and permissions"]
~~~

The pseudocode below illustrates the **decision order**, not complete production-ready code:

~~~text
login(request):
    signals = collectAbuseSignals(request)  // account, source, attempt rate, context
    if abusePolicy.denies(signals):
        audit("login_restricted", sanitizedMetadata)
        return genericLoginFailureOrRetryLater()

    account = findAccountByIdentifier(request.identifier)
    credentialValid = verifyCredentialSafely(account, request.proof)
    // When the account does not exist, still handle in a way that limits info leakage.
    if not credentialValid:
        audit("login_failed", sanitizedMetadata)
        return genericLoginFailure()

    if policy.requiresAdditionalProof(account, signals, request.proof):
        if not verifyFreshAdditionalProof(account, request):
            audit("login_failed", sanitizedMetadata)
            return genericLoginFailure()

    session = createFreshSession(account.id, policy.allowedAssurance())
    audit("login_succeeded", sanitizedMetadata)
    return responseWithProtectedSession(session)
~~~

In production implementations, **verifyCredentialSafely** for passwords must use a proper hash verification algorithm, while for passkeys it must validate WebAuthn signatures and context. Factor classification and assurance level must be based on actually verified evidence; never trust client-sent values like `mfa=true`. Handle concurrency, limit OTP guesses, and ensure single-use/expired challenges are never accepted again.

**Two contrasting scenarios:**

- **Attacker has a password from a data breach:** if the account requires TOTP, they lack sufficient evidence to complete login. Origin-bound passkeys also reduce password phishing risk from the start. Yet these mechanisms must be paired with abuse detection to prevent thousands of attempts.
- **Attacker has a session cookie from a malware-infected device:** the login screen and MFA may not even be triggered. Token protection, session revocation, and re-authentication for sensitive operations are the direct controls in this scenario.

## 6. Measuring Effectiveness Without Breaking Usability

Increasing how often passwords or OTPs are prompted does not equate to higher security. A good design balances **attack resistance**, **usability**, and **legitimate recovery**.

Track the following signal groups, with data minimized or anonymized per privacy policy:

| Group | Measurement question | Interpretation |
| --- | --- | --- |
| Anomalous logins | How many automated attempts, password spraying, or credential stuffing waves are detected? | Reflects attack pressure and observability; rising numbers alone do not prove declining security. |
| Confirmed unauthorized access | How many account, session, or API compromise incidents are verified? | Measures actual outcomes; distinguish from unverified alerts. |
| Credential protection level | How many accounts have MFA/passkeys; which methods resist phishing well? | Measures coverage and defense quality, not just factor counts. |
| Response effectiveness | How long does it take from detection to revoking compromised sessions/credentials? | Measures damage containment capability. |
| Impact on legitimate users | What are login success rates, false lockouts, MFA drop-off, and recovery completion? | Detects overly strict controls creating friction or driving up support tickets. |

Authentication logs must suffice for investigation: timestamp, event type, minimized source/context, outcome, and correlation ID. **Never log raw passwords, OTPs, recovery codes, cookies, or tokens.** Alerting systems should distinguish legitimate failed attempts from attack campaigns; a shared office IP address may represent many users.

## 7. Self-Checking a Design

Consider an internal application with these characteristics:

1. Employees log in using password and SMS OTP.
2. Each successful login creates a session cookie lasting 30 days.
3. Changing the recovery phone number only requires a currently valid session.
4. The “log out” button deletes the cookie in the browser, but the server does not invalidate the session.

Identify at least three pathways enabling an attacker to continue unauthorized access. One analysis:

- **SIM swap or OTP phishing:** password + SMS is not strongly phishing-resistant; consider passkeys or security keys for accounts needing high assurance.
- **Cookie theft:** a long-lived leaked session remains usable; consider appropriate lifetimes, context binding where suitable, monitoring, and server-side revocation.
- **Changing recovery channel:** a hijacked session can switch the recovery number to the attacker's number; this operation should require re-authentication, notifications, and risk controls.
- **Logout without session revocation:** copied cookies remain valid; the server needs session state or a revocation mechanism aligned with the token architecture.

When reviewing another flow, use five fixed questions:

1. **Who is asserting identity, where does the evidence come from, and who actually verifies it?**
2. **Can the evidence be guessed, copied, phished, or replayed?**
3. **After login, how are sessions/tokens protected, expired, and revoked?**
4. **If a device or credential is lost, is the recovery path easier to abuse than login?**
5. **If one layer of defense fails, how does the system detect, contain scope, and respond?**

## 8. Key Takeaways

Reducing unauthorized access is a **goal spanning the entire authentication lifecycle**. The system must verify the right identity at login time, resist guessing and phishing, protect sessions/tokens on every request, preserve security during account linking or recovery, and continue enforcing permissions at the target resource. No single factor suffices for every situation; secure design comes from establishing proper trust boundaries and combining control layers aligned with threats.
