# Credential Submission — Submitting Authentication Evidence

> **Chapter:** Authentication flow  
> **Topic:** Credential submission

**Credential submission** is the stage in a login flow where the client delivers **authentication evidence** to the component authorized to verify it. For passwords, the evidence is typically a password sent over a TLS channel to the authentication server. For OTP, it is a short, time-limited code. For passkeys/WebAuthn, the client sends a **signed response** to a fresh challenge, never sending the private key. For client certificates, proof of key possession is generated during the TLS handshake. For Identity Provider (IdP) login, the application relies on the authentication result provided by the IdP rather than collecting the IdP's password.

This difference clarifies an essential principle: **not every credential is "submitted" as a reusable secret**. Designing a secure submission step requires understanding the type of evidence, where it is verified, how it is bound to the session and purpose, and the trust boundaries it crosses.

This lesson focuses on the credential submission step within the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module: spanning passwords, MFA, passkeys, and certificates through sessions/tokens, phishing prevention, replay mitigation, login abuse defenses, and transport protection. Credential verification, session issuance, and authorization checks are referenced to place submission in proper context, though they remain distinct decisions.

## 1. Learning outcomes

After this lesson, learners will be able to:

1. Explain accurately where **credential submission** sits in an authentication flow and why it must not be equated with successful authentication.
2. Distinguish the data transmitted in password, OTP, passkey/WebAuthn, client certificate, and federated OIDC login flows.
3. Model trust boundaries across the UI, browser/app, reverse proxy, backend, authentication service, and IdP.
4. Design secure submission requests over TLS, preventing secret leakage via URLs, logs, analytics, browser storage, and intermediaries.
5. Identify phishing, replay, credential stuffing, login CSRF, user enumeration, and MFA bypass paths.
6. Define server behavior upon receiving credentials: validation, rate limiting, challenge binding, error handling, logging, step transitions, and session issuance.

## 2. Placing submission within the full authentication flow

An authentication flow typically consists of these steps:

1. **Initiation:** the client requests login; the server identifies the method, account/tenant, and risk context if needed.
2. **Challenge or form issuance:** the server issues a challenge, temporary login session, or appropriate form; some methods require no separate pre-submission challenge.
3. **Credential submission:** the client delivers evidence or a challenge response to the **proper verifier/IdP**.
4. **Verification:** the verifier checks the evidence, account status, origin, expiration, anti-abuse controls, and MFA/step-up requirements.
5. **Session/token issuance:** only after all conditions pass does the trusted component issue a session or appropriately scoped token.
6. **Authorization:** the API checks permissions for the specific action and resource when an access request arrives.

~~~mermaid
flowchart LR
    A["Initiate login"] --> B["Receive method / challenge"]
    B --> C["Credential submission"]
    C --> D{"Verifier accepts?"}
    D -->|"Insufficient assurance"| E["MFA / step-up"]
    E --> C
    D -->|"Failed"| F["Controlled error response"]
    D -->|"Qualified"| G["Issue session/token"]
    G --> H["API authorization check"]
~~~

**Submitting a credential does not grant access.** A structurally valid request can still be rejected due to a wrong password, expired challenge, locked account, high risk, or an additional authentication requirement. Only the authoritative server decides authentication state; the client cannot validate a request using a self-declared flag such as **isAuthenticated = true**.

### 2.1. What is submitted, where, and who verifies it?

| Method | Evidence transmitted | Where verified | Critical distinction |
| --- | --- | --- | --- |
| **Password** | Password string to authentication endpoint over TLS | Authentication service against password verifier | Sending a password over TLS does not permit logging or storing it on the client |
| **TOTP** | Time-based one-time code; optionally with challenge context | Server owning or authorized to verify the TOTP secret | OTP can be phished/replayed within its validity window |
| **SMS/email OTP** | Code received via an out-of-band channel, then entered into the verification flow | Server checks issued code and request state | Channel control does not prove legal identity or phishing resistance |
| **Passkey/WebAuthn** | Credential ID, authenticator data, client data, signature, and required metadata | RP/WebAuthn verifier checks challenge, origin/RP ID, public key | **Never sends the private key**; evidence is bound to the RP |
| **Client certificate / mTLS** | Certificate chain and signing proof during the TLS handshake | TLS endpoint verifies chain, identity, and proof of possession | A public certificate is not a secret and does not grant permissions on its own |
| **OIDC SSO** | User authenticates at the IdP; application receives an authorization code/result | IdP verifies credentials; RP verifies protocol response | RP never receives the IdP password in standard flows |

When designing APIs, explicitly document each data type, who is authorized to receive it, its lifetime, and which intermediaries will inspect the request.

## 3. Trust boundary model for a submission

Suppose a student logs into a learning platform using a password:

~~~mermaid
flowchart LR
    U["User"] --> C["Browser / native app<br/>Not trusted by default"]
    C -->|"HTTPS: credential submission"| G["Reverse proxy / BFF"]
    G -->|"Protected internal channel"| A["Authentication service"]
    A -->|"Verify against verifier"| V[("Credential store")]
    A -->|"Result and policy"| S[("Session store")]
    A -->|"Set-Cookie or valid result"| G
    G --> C
    X["Analytics / logs / tracing"] -.->|"Never capture raw credentials"| G
~~~

Questions to resolve before implementation:

- **Is the client trustworthy?** Browser JavaScript, native apps, extensions, malware, and requests from HTTP tools can all be altered. Do not assume a genuine-looking form guarantees a legitimate request.
- **Is the credential sent to the right origin?** URL/host, TLS certificate, redirect flow, and login domain configuration must match. A phishing UI can harvest passwords before any real HTTPS request reaches your system.
- **Where does TLS terminate?** The reverse proxy sees plaintext after TLS decryption. Proxies, middleware, service meshes, and APM tools must be included in the secret protection model.
- **Which systems are allowed to verify?** The backend should forward data only over necessary protected connections; never broadcast passwords/OTPs across multiple microservices.
- **Which principal is the server authenticating?** Tenant, login transaction, account lookup, and challenge must be resolved by the server, never taken solely from an arbitrary client-supplied attribute.

**Trust boundary** is not synonymous with "internal network". A compromised internal service can spoof headers or requests if the backend lacks service authentication and strict forwarding contracts.

## 4. Passwords: from form to verifier

A password is a **reusable secret**: if an attacker obtains the plaintext, they can reuse it until the password changes or the account is protected by other layers. Thus, submitting a password safely means minimizing everywhere the secret can be observed or retained.

### 4.1. Web login forms

Forms should use HTTPS and submit via **POST** to the authentication endpoint. If sent as JSON, the password goes in the request body; if form-encoded, it still belongs in the body.

~~~http
POST /auth/login HTTP/1.1
Host: login.example.org
Content-Type: application/json

{
  "identifier": "student@example.org",
  "password": "sample-password-for-illustration"
}
~~~

This is an **illustrative request** only, not a password for real systems. Every field in the request is untrusted until verified by the server. The endpoint must enforce maximum body size, accepted HTTP methods and content types, identifier validation, and safe error handling.

**Never put passwords in URLs**, query strings, fragments, paths, custom headers, redirect parameters, or analytics payloads. URLs can appear in browser history, proxy logs, referrers, monitoring tools, and error reports. **POST does not encrypt data by itself**: TLS protects data in transit; servers and proxies can still see plaintext after decryption.

### 4.2. What should and shouldn't the frontend do?

- Render the form on the exact origin; use dedicated password input fields, supporting password managers and autofill properly.
- Allow pasting and long passwords; avoid blocking password managers or forcing on-screen virtual keyboards under the false assumption of higher security.
- Never store passwords in **localStorage**, sessionStorage, IndexedDB, URLs, analytics state, customer-support session replays, or telemetry records.
- Do not treat character masking during input as transport protection. Browsers still hold the value in memory during entry; avoid extending retention or accidentally exporting it.
- Restrict third-party scripts on login pages, deploy CSP, and prevent XSS; if malicious script runs on the login page, it can read the password before submission.
- Never echo the password back in responses or keep it in global app state after login; avoid leaking sensitive values in error messages.

For native apps, validate server TLS certificates properly, protect UI layers, and keep passwords out of analytics or crash reports. **Never disable TLS certificate validation to work around environment issues**; doing so opens the door to man-in-the-middle attacks.

### 4.3. What does TLS protect?

TLS provides transport confidentiality and integrity between the **actual TLS endpoints**: preventing network eavesdropping/tampering when certificates and server hostnames are verified properly using strong protocol versions/cipher suites. TLS **does not** prevent:

- A phishing site on a different domain that also holds a valid HTTPS certificate;
- Malicious JavaScript or browser extensions reading data before submission;
- Authorized TLS-terminating proxies inadvertently logging request bodies;
- Server compromise or applications storing passwords inappropriately;
- Credential stuffing using password lists leaked from other services.

Therefore, submission design must combine TLS, client/server hardening, logging controls, phishing resistance, and abuse mitigation.

## 5. How does the server receive passwords?

An authentication endpoint must not jump straight from "body contains password" to "return session". It must process the request in a controlled sequence.

~~~text
receive_password_submission(request):
    require_protected_channel(request)
    enforce_method_content_type_size_limits(request)
    validate_request_shape(request)
    context = resolve_tenant_and_login_transaction(request)
    enforce_rate_and_abuse_controls(context, request)

    account = lookup_account_without_trusting_client_role(request.identifier, context)
    credential_result = verify_password_with_server_side_verifier(account, request.password)
    if credential_result is not valid or account is not eligible:
        record_redacted_security_event("login_failed", context)
        return generic_failure

    if policy_requires_additional_factor(account, context):
        return create_server_controlled_mfa_step(account, context)

    session = create_fresh_authenticated_session(account, context)
    record_redacted_security_event("login_succeeded", context)
    return deliver_session_securely(session)
~~~

This **pseudocode** expresses core responsibilities, not production-ready code. A real system must handle concurrent transactions, network errors, timing, CSRF, account lockout, auditing, and proper configuration.

### 5.1. Password verifiers and secret handling

The server should match passwords against a **slow, salted password hash** using a dedicated password hashing algorithm such as Argon2id with managed cost parameters. Never store plaintext or use a fast general-purpose hash (e.g., SHA-256) as a password verifier. If using a pepper, manage it separately within a secret/key management system.

The server only needs the plaintext password in memory for the duration of verification; never write it to databases, logs, exception messages, or message queues. In managed runtimes, zeroing every memory copy cannot always be strictly guaranteed, so **avoid making extra copies and avoid retaining them**.

### 5.2. Error responses that do not leak accounts

Returning "Email does not exist" distinctly from "Incorrect password" can expose user lists. Usually a generic error for an invalid identifier/password pair is preferred, limiting detail on public endpoints. Consider timing and other signals such as error codes, response latency, rate limits, or MFA state.

Never return password hashes, salts, peppers, security configuration details, or internal validation reasons. Logging may record normalized reason codes for investigation, without exposing them to clients or including secrets.

## 6. OTP and MFA: submitting codes still requires context

In MFA, credential submission may happen **multiple times** within a single login transaction: password first, then TOTP/SMS OTP, push challenge, or WebAuthn. Passing the first factor must never issue a full-assurance session when policy mandates another factor.

### 6.1. TOTP

TOTP codes are generated from a shared secret and current time. When the user submits a code, the verifier checks the expected code within an acceptable time window, enforces attempt limits, and controls code reuse within the same window per factor policy.

~~~http
POST /auth/challenges/totp/verify HTTP/1.1
Host: login.example.org
Content-Type: application/json

{
  "login_transaction": "opaque-server-issued-handle",
  "otp": "123456"
}
~~~

**The code in the example is dummy data.** The transaction handle must be unpredictable or properly protected, time-limited, and bound to the server-controlled account/method. The server itself must track the "first factor passed" state; never trust a **passwordVerified** flag sent by the client.

TOTP codes are short-lived secrets; attackers can phish them in real time and replay them before expiration. TOTP supports MFA, yet **is not an origin-bound phishing-resistant method** like WebAuthn.

### 6.2. SMS OTP, email OTP, and push

- **SMS OTP:** account for SIM swapping, number porting/recycling, message interception, and phishing. An OTP sent to a phone number does not prove employee status or legal identity.
- **Email OTP:** security depends on the email account and delivery channel. If email is also a weak recovery path for the account, evaluate circular risk.
- **Push approval:** the user does not necessarily enter a code; the device receives a challenge and submits approval. Prevent **push fatigue**, display transaction context, consider number matching, and rate-limit prompts.

On the server, MFA challenges must be bound to the **exact subject, session/transaction, purpose, and expiration**. Never permit a code issued for changing an email address to satisfy a login challenge, or apply an MFA result from account A to account B.

### 6.3. Recovery codes are not ordinary OTPs

Recovery codes are typically single-use backup credentials; if leaked, an attacker can use the recovery path to hijack the account. When accepting one, verify exact account scope, unused status, and attempt limits; mark consumption atomically so two concurrent requests cannot both succeed. Never log codes, never return used codes, and send appropriate recovery notifications.

## 7. Passkeys/WebAuthn: submitting assertions, not private keys

Passkeys/WebAuthn fundamentally change submission: the browser and authenticator produce a signed response to a **fresh challenge from the Relying Party (RP)**. The private key stays inside the authenticator or platform key storage/sync mechanism and is **never sent to the web app or server**.

### 7.1. Passkey authentication flow

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / Platform
    participant A as Authenticator
    participant R as Relying Party Server
    U->>B: Choose passkey login
    B->>R: Request WebAuthn options
    R-->>B: Fresh challenge + RP/UV policy
    B->>A: navigator.credentials.get with publicKey options
    A->>A: Verify key usage authorization, sign
    A-->>B: Assertion: ID, authenticatorData, signature...
    B->>R: Send assertion over HTTPS
    R->>R: Verify challenge, origin/RP ID, signature, policy
    R-->>B: Result and session if valid
~~~

Typical fields sent back to the RP include **credential ID**, **authenticatorData**, **clientDataJSON**, **signature**, and sometimes **userHandle**. There is no private key in the response. The server looks up the registered public key and verifies:

1. The challenge matches an unused, server-issued, unexpired request;
2. **Origin** in client data and **RP ID hash** match configuration and context;
3. Operation type is authentication, and the signature verifies under the credential's public key;
4. User presence/user verification flags satisfy policy;
5. The credential maps to a valid, unrevoked subject; signals such as signature counters are handled per authenticator characteristics.

A challenge must be bound to the **initiated authentication transaction/session**; never accept replayed assertions. Enforce verification on the server, never only in JavaScript. Requiring appropriate user verification raises assurance, though authenticator compatibility and recovery options must be factored in.

### 7.2. Why does WebAuthn resist phishing?

The authenticator generates evidence tied to the legitimate site's **RP ID/origin**. A spoofed website on another domain generally cannot ask the authenticator to sign validly for the real RP ID. This contrasts sharply with typing passwords/OTPs into a visually identical phishing page.

Phishing resistance does not eliminate all risk. If an established session is stolen, recovery flows are weak, or an attacker enrolls a new authenticator via a hijacked session, the account can still be compromised. Sessions, adding/removing passkeys, and recovery paths all require protection.

## 8. Client certificates: submission happens in the TLS handshake

In **mutual TLS (mTLS)**, the server requests a client certificate. The client presents the certificate and proves private-key possession via signatures bound to the TLS handshake. Application code normally does not send the private key inside an HTTP body.

~~~mermaid
flowchart LR
    C["Client with certificate + private key"] -->|"mTLS handshake"| G["TLS terminator / gateway"]
    G -->|"Verify chain, SAN, EKU, proof of possession"| M["Map principal"]
    M -->|"Protected context"| A["API authorization"]
~~~

Checks must cover: trusted anchor/allowed CA, chain, validity period, appropriate Key Usage/EKU, SAN containing the **expected identity**, revocation policy, and proof of possession. Seeing a CA-signed certificate alone is insufficient to determine the principal or its permissions.

If TLS terminates at a gateway, the backend **does not directly observe the client handshake**. Headers carrying client certificate metadata are trustworthy only if the gateway strips/overwrites any identically named client-supplied headers, the backend authenticates the gateway, and the forwarding channel has integrity. An **X-Client-Cert** header sent directly from the Internet proves zero possession of a private key.

Authorization is still required at the application layer. A `report-worker` workload holding a valid certificate is not thereby allowed to call refund APIs if it is only authorized to read reports.

## 9. SSO: the application delegates the user to an IdP

With **OpenID Connect (OIDC)**, the application typically never receives the IdP password. The user authenticates directly at the IdP, and the application receives the outcome via protocol messages. This is a key choice for reducing the footprint of systems handling sensitive credentials.

A typical Authorization Code flow with PKCE:

1. The RP creates a login transaction, **state**, PKCE **code verifier/challenge**, and nonce when required.
2. The browser redirects the user to the configured IdP's authorization endpoint with the exact registered **redirect URI**.
3. The user submits password/passkey/MFA to the **IdP**, not to the RP.
4. The IdP returns an **authorization code** to the redirect URI, bound to the transaction and protocol constraints.
5. The RP verifies state, exchanges the code using the code verifier at the token endpoint, and validates the ID token's issuer, audience, signature, expiration, and required claims.
6. The RP maps **issuer + subject** to an internal identity and establishes the application session per policy.

~~~mermaid
sequenceDiagram
    participant U as Browser / User
    participant R as Relying Party
    participant I as Identity Provider
    U->>R: Choose SSO login
    R-->>U: Redirect + state + PKCE challenge
    U->>I: Authenticate at IdP (credential sent to IdP)
    I-->>U: Redirect to RP with authorization code
    U->>R: Code + state
    R->>I: Code + PKCE verifier to token endpoint
    I-->>R: Token response
    R->>R: Verify, map subject, create session
    R-->>U: Application session
~~~

An **authorization code is not a password**, yet it remains sensitive, short-lived, and must not be leaked or reused. Callback bugs such as login CSRF, missing state/PKCE, overly broad redirect URIs, or issuer mix-up can lead to session hijacking even when credential entry at the IdP was secure.

Native apps using OAuth/OIDC should use the **OS-provided system browser** per platform guidance; never collect IdP passwords via an in-app form or embed a webview capable of observing credentials. An **OAuth access token is not an ID token**; APIs must accept only access tokens with matching issuer, audience, token type, scopes, and validity conditions.

## 10. Defending against phishing and credential interception

Attackers can build login interfaces visually identical to the legitimate system, trick users into entering passwords and OTPs, and immediately replay them to the real service. An HTTPS certificate on a fake site **does not prove it is the right site**.

| Control | Protection | Limitations |
| --- | --- | --- |
| **TLS + hostname verification** | Protects against eavesdropping/tampering on the channel to the chosen origin | Does not stop users from navigating to a spoofed origin |
| **HSTS** | Enforces HTTPS for domains covered by policy | Does not turn a spoofed domain into the legitimate domain |
| **Origin-bound password manager/autofill** | Reduces typing into wrong domains when credentials are bound per site | Depends on user behavior and setup; not an absolute guarantee |
| **Passkeys/WebAuthn** | Binds assertions to RP ID/origin, blocking credential phishing | Does not replace session/recovery protection |
| **Proper IdP/RP separation** | Reduces how many apps directly see passwords | IdP and redirect flows must still be protected |
| **Script restrictions/CSP, anti-XSS** | Reduces credential theft on the legitimate page itself | Cannot replace server controls and browser protections |

Telling users to "check the padlock" is inadequate: phishing sites also have HTTPS. System design should prioritize technically phishing-resistant methods while locking down recovery, password reset, and authenticator enrollment flows.

## 11. Replay defense at the right layer

**Replay** is the reuse of previously valid evidence or messages. During submission, distinguish:

| Evidence type | How replay can happen | Mitigation |
| --- | --- | --- |
| **Password** | Reusing a leaked password later | Phishing-resistant MFA, unique passwords, anti-stuffing, rotation upon compromise |
| **TOTP** | Attacker reuses code within validity window | Attempt limits, single-use within window, upgrade to phishing-resistant methods |
| **Recovery code** | Two requests race to spend the same code | Atomic single-use consumption, reject spent codes |
| **WebAuthn assertion** | Resubmitting a signed assertion from a past flow | Fresh single-use challenge, bound to transaction/origin/RP ID |
| **mTLS proof** | Copying transcript/signature from a prior handshake | Standard TLS binds signatures to the active handshake |
| **Authorization code** | Re-exchanging a stale or stolen code | Single-use code, short TTL, PKCE, exact redirect URI |
| **Bearer token** | Replaying a token captured post-login | Short TTL, storage protection, revocation, sender-constrained tokens where needed |

TLS prevents wire eavesdropping, yet **does not turn a password into a one-time password**. A phished password can still be used from another device. Likewise, mTLS does not automatically stop replay of a **duplicate money transfer** inside a valid session; business logic requires idempotency keys or proper transaction confirmation.

### 11.1. Binding requests to context

When submission relies on a challenge, the server should maintain minimum attributes:

- An unpredictable **challenge_id / transaction_id** with a clear expiration;
- Server-controlled subject/tenant or account selection state;
- **purpose** such as login, step-up, reset-password, enroll-passkey;
- Required method and assurance level;
- Attempt count and used/expired/canceled status;
- Binding to the initiating session, origin/RP ID, or device as required by the protocol.

Never accept a challenge generated for **verify_email** as valid proof for **login**. For sensitive single-use messages, enforce atomic state/transactions so two racing requests cannot both succeed.

## 12. Defending against brute force and credential stuffing

**Credential stuffing** replays username/password pairs harvested from other breaches. **Brute force** tries many values to guess secrets. Because submission is a public entry point, relying solely on CAPTCHAs or locking an entire account after a few failures can fall short and cause denial of service for legitimate users.

Controls should work together based on risk:

1. **Multi-dimensional rate limiting:** by account, source, IP/network, device/session, tenant, and behavioral signals; never trust client-supplied IP headers.
2. **Anomaly detection:** many accounts targeted from one source, one account targeted from many sources, unusual failure velocity.
3. **Controlled responses:** curb user enumeration, keep errors consistent, and avoid leaking internal timing.
4. **MFA/passkeys:** limit blast radius of leaked passwords, favoring phishing-resistant methods at higher risk.
5. **Breached-password checks:** check new passwords against leaked password datasets using privacy-preserving methods.
6. **Fair abuse friction:** use progressive delays, challenges, or risk-based throttling so attackers cannot easily lock out victim accounts.
7. **Monitoring and response:** secret-redacted logs, distributed attack detection, alerting, and tuning policies when false positives hit real users.

For short OTP codes, attempt limiting is vital due to the small value space. For WebAuthn, challenges and public-key signatures provide stronger verification, yet challenge-issuance, credential-registration, and recovery endpoints can still be spammed and require abuse controls.

## 13. Cookies, CSRF, CORS, and login sessions

Credential submission normally occurs before an authenticated session exists, yet the browser may already hold an anonymous cookie or temporary login session. Common pitfalls:

### 13.1. Session fixation

If the server keeps the same session ID before and after password verification, an attacker may force the victim onto a known session ID. **Issue a fresh session ID** upon successful login or privilege elevation; manage prior sessions and challenge state consistently.

### 13.2. Login CSRF

In some flows, an attacker can force a victim's browser to log into the **attacker's account** without the victim noticing. Victim data is then written into the wrong account, causing leakage or confusion. Verify flow initiation via **CSRF tokens, state**, origin checks, and appropriate guards; never assume a login endpoint is safe just because the user has no session yet.

### 13.3. CSRF, SameSite, and CORS

- Session cookies should use **Secure**, **HttpOnly**, and appropriate **SameSite**, with TTL and narrow domain/path per design.
- For cookie-authenticated state-changing operations, **CSRF tokens** and Origin/Referer checks may be necessary. SameSite is a supporting layer, not a universal replacement for all CSRF defenses.
- **CORS** controls which origins may read responses via browser APIs under specific conditions; it is **not an authentication, authorization, or complete CSRF defense mechanism**.
- Avoid overly permissive CORS configurations for credentialed requests; never trust Origin or Referer as a user identity.

### 13.4. Post-submission response

Upon success, the server issues a session or token per architecture. For web apps, **server-side session cookies or a Backend for Frontend** often avoids exposing access tokens directly in JavaScript. For native apps, tokens belong in platform-provided secure storage with proper TTL, refresh, and revocation.

Never return raw passwords, OTPs, private keys, or recovery codes in responses. Never put access tokens in URLs; limit leakage via referrers, history, or third parties. Subsequent APIs must **check authorization**, even with a valid session.

## 14. Error handling and safe retries

Submission design requires clear states for success, failure, expiration, and next-step prompts. Returning a generic code to the client does not prevent the server from logging a **secret-redacted reason code** for operations.

| Scenario | Safe behavior |
| --- | --- |
| Wrong password or nonexistent account | Response does not aid account enumeration; increment abuse counters |
| Malformed / oversized request | Controlled rejection; never log bodies containing secrets |
| Challenge expired | Require a fresh challenge; reject stale responses |
| Repeated wrong OTPs | Enforce attempt limits; invalidate the challenge per policy |
| WebAuthn origin/RP ID mismatch | Reject; log redacted security event; never relax policy |
| Invalid SSO state or spent code | Reject callback; establish no session |
| Verifier service temporarily unavailable | Return appropriate service error; never fail open |
| Account suspended | Issue no session; offer support/recovery path per policy |
| Existing session present | Explicitly govern re-login, principal switch, assurance upgrade, or logging out current session |

**Avoid excessive automatic credential retries.** Browsers, clients, and gateways may retry timed-out requests; for single-use credentials, retries must respect transaction semantics. Protect the server so one successful verification does not accidentally mint two sessions or consume state inconsistently. If a session was created yet the response was lost, the client should have a safe way to check status rather than assuming re-sending the old OTP is valid.

## 15. Where credentials can leak unintentionally

When handling login requests, systems span many layers beyond the authentication service:

| Location | Common risk | Mitigation |
| --- | --- | --- |
| **Browser/Frontend** | Analytics capturing inputs, session replay reading passwords, third-party scripts | Mask inputs and sensitive fields in telemetry; restrict scripts/CSP |
| **Reverse proxy/WAF** | Access or debug logs recording request bodies or secret headers | Redact fields, disable login body logging, restrict log access |
| **API middleware** | Dumping full requests on validation failure | Log error codes + minimal metadata, never dump bodies |
| **APM/tracing** | Span tags or exception captures storing passwords/OTPs/tokens | Scrub sensitive fields prior to export |
| **Message queue** | Placing passwords into login events for async processing | Publish secret-stripped events only; keep verification inside trusted boundary |
| **Database/cache** | Storing plaintext or challenges without TTLs, hard-to-revoke state | Strong password verifiers, TTLs, single-use codes, strict storage ACLs |
| **Support/admin tools** | Staff viewing raw requests or asking customers for OTPs | Support processes never request passwords/OTPs; limit audit views |
| **Mobile crash reports** | Bodies and tokens attached to stack traces | Strip secrets from crash context, control collected telemetry |

Fields such as **Authorization**, **Cookie**, **Set-Cookie**, **password**, **otp**, **recovery_code**, **assertion**, or login-capable payloads require special handling in logs and telemetry. WebAuthn responses do not contain private keys, yet remain sensitive transaction-bound evidence; do not collect them indefinitely simply because "there is no password".

### 15.1. Appropriate audit objectives

An audit event can record timestamp, method type, endpoint name, success/failure status, resolved internal subject, tenant, policy version, reason category, and correlation ID. IP or device metadata should follow privacy access and retention policies.

**Never log password hashes in place of plaintext**: password hashes are also security-sensitive material that enables offline attacks if leaked. Audits should record "password verification failed", not the value checked.

## 16. End-to-end example: learning platform

A learning platform supports three login methods: password + TOTP, passkey, and university SSO. Users may share the same internal account while authenticating via different methods.

### 16.1. Password + TOTP

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Auth Service
    participant V as Credential Store
    participant S as Session Store
    B->>A: POST /auth/login (identifier + password)
    A->>V: Verify password verifier
    V-->>A: Valid
    A-->>B: Require MFA + transaction handle
    B->>A: POST /auth/mfa (transaction + TOTP)
    A->>A: Verify TOTP, expiration, attempts, binding
    A->>S: Create new session with full assurance
    A-->>B: Set-Cookie secure session
~~~

The first response must not issue a full-privilege authenticated session, because policy requires TOTP. The MFA transaction must bind to the exact account, and codes submitted against another transaction must be rejected per policy.

### 16.2. Passkey

The student chooses passkey login. The server issues a fresh challenge and publicKey options; the browser invokes the WebAuthn API; the authenticator enforces user presence/verification as required and returns an assertion. The server checks signature, origin/RP ID, challenge, credential ID, and account status, then establishes a session. If an attacker copies a prior response and replays it, the challenge is no longer valid so the request is rejected.

### 16.3. University SSO

An instructor clicks "Sign in with University". The app redirects to the university's IdP, where the user submits credentials. The app receives an authorization code, verifies state/PKCE and the ID token, and maps **issuer + sub** to an internal user ID. If two universities share similar email addresses, **never auto-merge accounts by email**.

### 16.4. Device replacement and recovery

A student loses the phone holding TOTP. There must be no frontend-toggled "Skip MFA" button. A dedicated recovery workflow verifies sufficient proof, evaluates risk, allows enrolling a new authenticator, notifies of changes, and revokes affected sessions/credentials. **Recovery code** submission must enforce attempt limits and single-use consumption, as it is itself a submission capable of transferring account control.

## 17. Testing credential submission security

Engineering teams should test **success, failure, wrong context, and attack behavior**. The scenarios below can run in test environments using synthetic accounts.

| Test area | Scenario | Expected outcome |
| --- | --- | --- |
| **Transport** | Login over HTTP or TLS without hostname verification | Blocked or safely redirected per design; no password sent over unprotected channel |
| **Request** | Password in query string, oversized body, wrong content type | Dangerous shapes rejected; secrets never logged |
| **Password** | Wrong password, nonexistent identifier, malformed input | Fails safely; does not facilitate account enumeration |
| **Rate limiting** | Repeated password attempts on one account / many accounts | Abuse controls and monitoring engage; avoid trivial mass lockout |
| **MFA binding** | Account A's TOTP submitted into account B's transaction | Rejected |
| **OTP replay** | Resubmitting a code already accepted within the active window | Rejected per single-use/anti-replay policy |
| **WebAuthn** | Stale assertion, wrong challenge, wrong origin or RP ID | Rejected; no session issued |
| **mTLS** | Certificate lacking expected SAN/EKU, unknown CA, missing private key | Handshake/authentication rejected |
| **Gateway** | Client directly injects spoofed X-Client-Cert header | Never accepted as an authenticated identity |
| **OIDC** | Wrong callback state, PKCE mismatch, spent code, wrong issuer/audience | Callback rejected, no session created |
| **Session** | Retaining pre-login session ID, altering role from client | Session ID rotated; client role ignored for authorization |
| **Telemetry** | Logging/tracing/crash reporting enabled on login paths | No raw passwords, OTPs, tokens, or cookies appear |
| **Recovery** | Spent, expired, wrong-purpose, or concurrently submitted code | Access recovery denied |

### 17.1. Simulated transaction verification logic

~~~text
verify_second_factor(login_transaction, submitted_code):
    tx = load_transaction_for_update(login_transaction)
    if tx is missing or tx.expired or tx.consumed:
        return generic_failure
    if tx.purpose != "LOGIN_MFA" or tx.account.status != ACTIVE:
        return generic_failure
    if tx.attempts_exceeded:
        return generic_failure

    outcome = verify_otp_for_account(tx.account.id, submitted_code)
    if not outcome.valid or outcome.already_accepted:
        increment_attempts_and_log_without_secret(tx)
        return generic_failure

    atomically_mark_otp_and_transaction_as_consumed(tx, outcome)
    return complete_login_for_account(tx.account.id, tx.assurance)
~~~

This is a logical model, not a prescription for specific database mechanics. It emphasizes: **transaction, account, purpose, expiration, attempt count, and code must be bound together on the server**; replay defense requires atomicity.

## 18. Scenario exercise

A development team runs an HTTPS login page. When a user clicks "Log in", the frontend sends **POST /login?email=...&password=...**, and the gateway writes the full URL to access logs. The server returns **mfaPassed = false** to the client; the frontend displays a TOTP form, and the client sends **mfaPassed = true** in the next request. The backend relies on that flag to issue a 24-hour JWT. APIs read the **role** claim from the JWT without checking current permission status. The login page embeds an analytics plugin capturing input events. When TOTP fails, the response specifies "account does not exist" or "incorrect TOTP code".

**Tasks:**

1. Diagram the data flow and identify **at least six trust boundaries or potential leak/spoofing points**.
2. Redesign credential submission so passwords travel only in the request body over TLS, never in URLs, logs, or analytics.
3. Propose a **server-controlled MFA transaction** mechanism: account, purpose, expiration, attempt limit, status, and completion rule.
4. Explain why a 24-hour JWT with a role claim does not guarantee up-to-date permissions, even with a valid signature.
5. Select phishing/replay mitigations if the application adds passkey support.
6. Write test cases proving that setting **mfaPassed = true** from the client cannot bypass MFA, and the same OTP cannot be reused outside policy.

**Self-review hint:** use TLS with proper origin validation; keep credentials out of URLs; mask inputs and telemetry; track MFA transactions server-side; issue sessions only after sufficient assurance; give JWTs audience/TTL and permission refresh rules; for WebAuthn, verify fresh challenges, origin, RP ID, signature, and flags.

## 19. Pre-production checklist for submission

1. **Is the credential type clear?** Password, OTP, assertion, certificate proof, or IdP result; is it clear who receives and verifies it?
2. **Are endpoints correct and protected?** TLS, hostname verification, redirects, proxies, and internal channels properly configured?
3. **Is submitted data safe?** No secrets in URLs, logs, telemetry, local storage, frontend error reports, or message queues.
4. **Does the server determine state authoritatively?** Never trust client-declared MFA flags, roles, account IDs, or assurance levels.
5. **Are challenges properly bound?** Matching account/tenant, purpose, session, origin/RP ID, TTL, attempt limit, and single-use where applicable.
6. **Are phishing/replay addressed?** Choose risk-appropriate methods; never assume TLS stops all phishing or password reuse.
7. **Is login abuse controlled?** Multi-dimensional rate limits, alerts, anti-enumeration, and avoiding victim lockouts as DoS.
8. **Are there MFA and recovery bypasses?** Adding/removing authenticators, changing recovery channels, and account resets are commensurately protected.
9. **Are sessions/tokens issued at the right time?** After verifier success and sufficient assurance, with proper TTL, audience, cookies, and revocation.
10. **Do APIs enforce authorization?** Successful authentication does not grant all roles; subject and resource states are always evaluated against policy.

## 20. Key takeaways

- **Credential submission is delivering evidence to the verifier; it is not the "login succeeded" decision.**
- For **passwords/OTPs**, the client transmits a secret that can be leaked or reused; protect transport, temporary storage, logs, and intermediaries.
- For **WebAuthn/passkeys**, the client submits a signed assertion over a challenge bound to RP ID/origin; **never send the private key**.
- For **mTLS**, proof of possession happens in the TLS handshake; certificate headers forwarded from a gateway are trustworthy only when the proxy boundary is secured.
- For **OIDC**, user credentials go to the IdP; the RP must protect callbacks and verify codes/tokens per protocol.
- **Phishing, replay, credential stuffing, and context-binding flaws** must be mitigated at the right layer; TLS cannot substitute for strong MFA, challenge binding, abuse controls, and authorization.

A solid authentication flow design knows precisely **which evidence is submitted, to whom, across which boundaries, under which context it is verified, and when a session may be issued**. When these invariants are enforced on trusted components, credential submission will not become a conduit for leaking secrets or bypassing remaining authentication controls.
