# What Is Authentication?

> **Chapter:** The Big Picture  
> **Scope:** Security Authentication Fundamentals

## Learning Objectives

After this lesson, you will be able to:

1. Explain what **authentication** is and how it differs from **identification**, **identity proofing**, and **authorization**.
2. Describe how a system verifies a credential and maintains login state using a session or token.
3. Recognize the roles of passwords, MFA, passkeys, digital certificates, federated login, and account recovery.
4. Identify the trust boundaries in an authentication flow, along with risks such as phishing, replay, password guessing, and session hijacking.
5. Ask the right design questions when building or evaluating an application's login mechanism.

## 1. Which Question Does Authentication Answer?

**Authentication (AuthN)** is the process by which a system checks evidence to evaluate whether the subject requesting access actually controls the authentication factor bound to the **claimed identity**. A subject can be a person, a service, or a device.

Example: When An enters a password on an online store's login page, An claims to be the account `an@example.com`. The server compares the login evidence against the information registered for that account. If the check succeeds, the server has a basis to handle subsequent requests under An's account identity.

A subtle point: a successful login **does not automatically prove that the person operating the client is the real-world An**. It proves that the operator satisfies the authentication method configured for the account, with a certain level of assurance. If the password is compromised, someone else can also pass the check. Checking government-issued IDs or verifying a real person when opening an account is a separate activity, commonly called *identity proofing*.

| Concept | Core Question | Example |
| --- | --- | --- |
| **Identification** | "Who are you claiming to be?" | Entering a username or email address |
| **Identity proofing** | "Is this account actually tied to the claimed person or organization?" | Verifying ID documents when opening a bank account |
| **Authentication (AuthN)** | "Do you have valid evidence to use that identity?" | Verifying a password, passkey signature, or MFA |
| **Authorization (AuthZ)** | "What is this identity allowed to do?" | An employee can only view orders belonging to their own branch |
| **Accounting/Auditing** | "Who performed which action, and when?" | Logging login events and critical operations |

Someone can **log in validly yet lack permission** to delete data. When an API returns `401 Unauthorized`, the request typically lacks valid authentication evidence; `403 Forbidden` typically means the server understands the identity/context but denies access. The status code name `401` is misleading, yet authentication and authorization remain two separate decisions.

## 2. Components That Make Up an Authentication Event

To understand a login system, separate the following components:

| Component | Meaning | Example |
| --- | --- | --- |
| **Subject / claimant** | The entity requesting to be authenticated | User, backend process, IoT device |
| **Identity / identifier** | The identity record and how it is referenced | Internal user ID, username, linked email |
| **Authenticator** | What the subject possesses, knows, or embodies to produce evidence | Password, OTP generator app, private key in a passkey |
| **Credential** | Data/information binding an identity to an authentication mechanism or evidence | Password verification record, registered public key, digital certificate |
| **Verifier** | The component that checks the evidence | Login service, WebAuthn service, certificate verification server |
| **Session / token** | The mechanism allowing subsequent requests to carry authentication context | Session cookie, access token |

The terms *credential* and *authenticator* are sometimes used interchangeably in product documentation. What matters in design is knowing **which secret or key is used, who holds it, where the evidence is verified, and which account the system links the result to**.

Three common categories of authentication factors:

- **Something you know (knowledge):** passwords, PINs. Security questions are usually weak because answers can be guessed or found publicly.
- **Something you have (possession):** a device holding a private key, a hardware security key, an app that receives/generates verification codes.
- **Something you are (inherence):** fingerprints, facial recognition, or other biometric traits.

**MFA (multi-factor authentication)** requires evidence from **at least two independent factor categories**. Two passwords do not make two factors. A password combined with a TOTP code from an authenticator app is a common example. With passkeys, biometrics typically **unlock the private key on the device**; the server receives a cryptographic signature, without needing to receive fingerprint or facial images. How a passkey's assurance level is classified also depends on the device, user verification policy, and how keys are stored or backed up.

## 3. How Does a Login Flow Happen?

Consider a web application using passwords and server-side sessions. The simple model below shows the **trust boundaries** to observe:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser (untrusted)
    participant A as Authentication server
    participant D as Credential store
    participant S as Session store
    U->>B: Enter identifier and password
    B->>A: POST /login over HTTPS
    A->>D: Fetch password verification record
    D-->>A: Hash and required parameters
    A->>A: Verify password and risk policy
    opt Policy requires MFA
        A-->>B: Request additional evidence
        B->>A: Respond to MFA challenge
        A->>A: Verify MFA
    end
    A->>S: Create session bound to user ID
    A-->>B: Set-Cookie: session ID (protected by cookie flags)
    B->>A: GET /profile with session cookie
    A->>S: Verify session is still valid
    S-->>A: User ID and session context
    A-->>B: Return data if authorized
```

The steps carry different security meanings:

1. **Enrollment/setup:** an account is created, and an authenticator is registered and linked to the identifier. This is when you must define who is allowed to attach an additional passkey or MFA device.
2. **Claim and verification (authentication):** the subject claims an account, then proves control over the corresponding authenticator. The server must verify the evidence on the trusted side of the system, rather than merely trusting a verification result sent by the browser.
3. **Establishing login context:** the server creates a session or issues an appropriate token; subsequent requests use this context for a bounded period.
4. **Checking permissions on each action:** even when a session is valid, the API must still decide whether the account is allowed to view or modify a specific resource.
5. **Termination and handling risk changes:** logout, expiration, password change, device loss, account lockout, or anomaly detection may require revoking sessions/tokens or re-authenticating.

### Server-Side Pseudocode Example

```text
POST /login(identifier, password):
    if request_is_rate_limited(identifier, request_context):
        return generic_login_failure()

    account = find_account(identifier)
    # For non-existent accounts, a dummy check path is still needed
    # to limit leaking account existence via response timing.
    password_ok = verify_password_hash_or_dummy(account, password)

    if not password_ok or account_is_blocked(account):
        record_failed_attempt_safely()
        return generic_login_failure()

    if additional_factor_required(account, request_context):
        complete_and_verify_mfa_challenge()

    session_id = create_random_server_side_session(account.id)
    set_cookie("session", session_id,
               HttpOnly=true, Secure=true, SameSite="Lax")
    record_success_without_logging_secrets()
    return success()

GET /orders/{order_id}:
    user = require_valid_session()
    order = load_order(order_id)
    require_permission(user, "read", order)
    return order
```

This is **illustrative pseudocode**, not a complete implementation. A real system must also handle CSRF, session lifecycle, consistency across multiple servers, access control for data stores, credential changes, attack monitoring, and edge cases. The `SameSite=Lax` cookie attribute helps mitigate some CSRF risks but does not replace all CSRF defenses; cookie policy must be tailored to the application's flows.

## 4. Common Authentication Methods

| Method | How It Proves Identity | Advantages | Limitations / Risks to Know |
| --- | --- | --- | --- |
| **Password** | Proves knowledge of a shared secret | Ubiquitous, supported across many devices | Prone to reuse, phishing, credential stuffing, password guessing |
| **TOTP / one-time code** | Provides a code from a registered authenticator | Adds a layer beyond passwords | Codes can still be tricked into a fake site; has a time window and replay risk |
| **Push MFA** | Approves a request on a device | Easy to use | Vulnerable to *MFA fatigue* if users can repeatedly tap approve; should use number matching / contextual signing |
| **SMS OTP** | Proves control over a messaging channel | Widely available | Risks of SIM swapping, phone number hijacking, message interception, and phishing |
| **Passkey / WebAuthn** | Private key signs a challenge bound to the website origin; server verifies with the public key | Strong phishing resistance due to binding to the legitimate domain; no shared secret on the server | Must design enrollment, syncing or backup devices, revocation, and recovery |
| **Digital certificate / mTLS** | Proves possession of the private key matching a certificate and trust chain | Well-suited for machines, internal services, managed devices | Requires managing issuance, private keys, expiration, and certificate revocation |

**Passwords should be stored using a dedicated password-hashing algorithm**, with a unique salt per record and appropriate cost parameters (e.g., Argon2id; in specific environments, scrypt or PBKDF2 may be used for compatibility requirements). Do not store plaintext passwords, do not use reversible encryption merely for comparison, and do not use a bare fast hash like SHA-256 for passwords. Hashing limits damage if the database is breached, but it cannot rescue a password entered into a phishing site.

**Passkeys** belong to the FIDO2/WebAuthn family. At registration, the application stores a public key linked to the account. At login, the authenticator signs a fresh challenge with the private key. The server verifies the signature, challenge, origin/RP ID information, and related policies. The private key is never sent to the server. Because the challenge is bound to the legitimate website, a fake login page cannot easily obtain evidence that can be replayed against the real website.

**Certificates and machine keys** often authenticate *workloads* or devices, not just human users. For example, two services call each other over mTLS to verify the peer endpoint. That still does not replace **authorization**: an identified service should still only be granted the minimum operations it needs.

## 5. Sessions and Tokens: What Happens After AuthN?

Authenticating at login does not mean every subsequent HTTP request resends the password. The application needs a way to carry the authenticated context.

### Server-Side Sessions with Cookies

The server generates a **random, unpredictable session ID** and stores a mapping to the account and session state. The browser automatically sends the session cookie on matching requests. The server looks up the session and checks whether it is still valid or revoked before processing the request.

Useful cookie attributes include `Secure` (sent only over HTTPS), `HttpOnly` (restricts JavaScript from reading the cookie value), and `SameSite` (reduces certain cases of cross-site cookie transmission); you should also set an appropriately narrow `Domain`/`Path` scope, rotate/renew the session ID on privilege elevation, and set reasonable expiration times. **XSS remains dangerous even with `HttpOnly`**, because malicious script running on the page can still make requests under the current session.

### Access Tokens and Refresh Tokens

APIs and distributed applications can use short-lived **access tokens** to call resources. **Refresh tokens** (if used) obtain new access tokens and must be tightly protected, with proper rotation and revocation mechanisms. Tokens can be opaque strings looked up on the server or self-contained tokens such as signed **JWTs**.

- A signed JWT verifies integrity and the issuer, **not encryption of its contents by default**. Do not put secrets in the payload just because it is signed.
- The token recipient must verify the signature using a trusted key, allowed algorithms, `iss` (issuer), `aud` (audience), `exp` (expiration), and conditions like `nbf`/scopes where applicable. Never make authorization decisions from a decoded payload without verifying it.
- A **bearer token** is accepted based on whoever holds the token: if leaked, anyone else can use it while it remains valid. Mechanisms that bind a token to the key holder can reduce this risk.
- Logout or permission changes require a strategy to handle remaining token validity: short lifetimes, revocation, session checks, or equivalent mechanisms. JWTs do not inherently provide instant revocation.

| When to Consider? | Server-Side Session | Access Token |
| --- | --- | --- |
| Traditional web application | Usually simple and easy to revoke | May not be needed |
| API called across multiple services | Requires a session sharing/lookup mechanism | Convenient if audience verification and scoping are done properly |
| When credentials are compromised | Revoke the session ID on the server side | Must account for expiration, storage location, and token revocation mechanisms |

**A token does not replace the initial authentication step.** It is an artifact or access proof issued based on an authentication context that already occurred. Likewise, an access token intended for API A must not be accepted by API B merely because the signature is valid: **the intended audience (`aud`) and granted permissions** must be checked.

## 6. Federated Login and Identity Management

Not every application stores passwords itself. With **federated login / single sign-on (SSO)**, the application (*relying party/client*) redirects the user to an **Identity Provider (IdP)** to authenticate. After completion, the application receives the protocol result, verifies it, and creates its own session.

A common approach in web applications is **OpenID Connect (OIDC)** built on OAuth 2.0. In OIDC, the *ID token* carries claims about the authentication event and identity for the intended client; the *access token* is for accessing resources with granted permissions. **OAuth 2.0 is primarily an authorization framework, not a user authentication protocol by itself**. Do not take an arbitrary access token as proof that a user has logged into your application.

Example: You click "Sign in with Provider X". The application redirects to X, receives the response at the callback, checks `state` and `nonce` as required, verifies the issuer/audience, and completes a secure authorization code exchange (typically Authorization Code + PKCE). The application then links X's identifier, such as the `(issuer, subject)` pair, to an internal user ID.

**Account linking** is an easy place to make mistakes: two accounts sharing the same display email do not necessarily belong to the same subject. Email addresses can change, be unverified, or be recycled. When attaching a new login provider to an existing account, require valid authentication of the existing account and, depending on risk, **step-up authentication**. Prefer a stable identifier issued by the IdP rather than matching solely by email.

## 7. Trust Boundaries and Threat Model

View an authentication flow through the question: **"Which component is allowed to trust which evidence?"**

```mermaid
flowchart LR
    U["User / device"] -->|"Interaction, credential"| B["Browser / client app"]
    B -->|"HTTPS + login request"| V["Authentication service"]
    V <-->|"Lookup / verification"| C[("Credential store")]
    V -->|"Issue session or token"| B
    B -->|"Cookie / access token"| API["Resource API"]
    API -->|"Verify context + authorization"| R[("Business data")]
```

- **The client application is an untrusted zone.** Users or malware can modify JavaScript, payloads, headers, clocks, HTTP status codes, and submitted values. Authentication/authorization decisions must be verified on a trusted party.
- **The network is a boundary that must be protected.** HTTPS/TLS protects data in transit when configured, used, and verified properly. Do not put passwords or tokens into URLs, access logs, or analytics tools.
- **Credential stores and keys are sensitive assets.** Restrict access, encrypt sensitive data appropriately, store secrets in a secrets management system, and log events without including passwords/tokens.
- **Third-party systems are also trust boundaries.** When accepting results from an IdP, you must verify the correct issuer, signature, audience, and authentication flow state.
- **Every recovery path or additional authenticator creates an entry point into the account.** Ultimately, system security depends on the weakest path that allows someone to regain control of an account.

### Typical Threats

| Threat | What Does the Attacker Do? | Primary Defenses |
| --- | --- | --- |
| **Phishing / AiTM** | Tricks users into entering passwords/MFA on a fake site or proxies login to steal the session | Origin-bound Passkey/WebAuthn; user education; session protection; risk detection |
| **Credential stuffing** | Tests bulk username/password pairs leaked from elsewhere | Unique passwords, MFA, multi-dimensional rate limiting, anomaly monitoring |
| **Password spraying / brute force** | Tries a few common passwords across many accounts or many guesses against one account | Reasonable blocking/throttling, weak-password checks at creation, per-account and per-source monitoring |
| **MFA fatigue** | Bombards the user with push prompts so they accidentally approve | Number matching, verifying request details, push rate limits, fraud reporting mechanisms |
| **Replay** | Captures a valid code/signature/message and reuses it | Fresh random single-use challenges, short lifetimes, context binding, OTP reuse prevention |
| **Session hijacking / token theft** | Steals cookies, tokens, or exploits XSS to take over the login context | Secure cookies, TLS, XSS/CSRF defenses, session expiration/revocation, re-authentication on high risk |
| **Account recovery abuse** | Hijacks recovery email/SMS channels or manipulates support workflows to reset authenticators | Checking multiple appropriate signals, anti-enumeration, attempt limits, notifications, and session revocation |

**Replay differs from brute force.** Brute force attempts to *guess* evidence; replay *reuses* existing evidence. A fresh, random, single-use WebAuthn challenge prevents old signatures from being replayed. With TOTP, the server must limit attempts and enforce a policy accepting a code within its time window while preventing unlimited reuse within the same window.

**Required assurance depends on context.** Reading public news, signing into a personal account, and approving a wire transfer do not carry the same risk. For sensitive operations, the system may require **reauthentication/step-up** close to the time of execution, using phishing-resistant authenticators, transaction confirmation, and additional controls. Relying solely on an "already logged in" state from days earlier may not be enough.

## 8. Account Recovery Is Part of Authentication

Users can forget passwords, lose a phone containing passkeys, or lose access to an MFA device. If the recovery process lets a stranger easily replace the authentication method, strong protections at login become ineffective.

A typical password reset flow needs to:

1. Accept the request **without revealing whether the account exists** in visible messages; apply rate limiting and abuse detection.
2. Send a reset link or code over a registered channel using a sufficiently strong random token that is **short-lived and single-use**, without leaking the token into third-party logs or URLs.
3. Verify the token server-side; allow resetting the secret and enforce appropriate checks on the new password.
4. Revoke or consider revoking affected sessions, refresh tokens, and authenticators; notify of the change via a trusted channel and let the user respond if they did not initiate it.
5. For high-value accounts, add secure backup recovery mechanisms, risk checks, and impersonation-resistant support procedures.

For passkeys, decide upfront whether to support **multiple passkeys, backup hardware keys, synced passkeys, recovery codes**, or verification through support workflows. Each choice trades off user experience, recoverability, and account takeover risk.

## 9. Scenario Exercise: Designing Login for an Admin Portal

A company has an order administration portal. Staff log in to view orders; managers can approve refunds; a background service automatically syncs orders from the warehouse system.

Place each decision at the right layer:

| Need | Decision to Consider | Why? |
| --- | --- | --- |
| Staff prove they belong to an assigned account | Enterprise SSO or passkey/MFA per policy | Provides AuthN evidence; reduces reliance on reused passwords |
| Manager approves a high-value refund | Per-transaction permission check and step-up authentication when needed | Initial AuthN does not prove permission or intent for every transaction |
| Browser maintains login state | Time-bounded session, protected cookies, clear logout/revocation | Avoids constant credential prompts while keeping risk manageable |
| Warehouse service calls API | Service identity via mTLS or dedicated scoped token with least privilege | Machines should not log in using shared employee passwords |
| Staff member loses their phone | Secure recovery flow with verification and notification | Prevents "account recovery support" from becoming a backdoor |
| Staff member leaves the company | Disable access, revoke sessions/tokens and associated authenticators | An identity that was once valid does not remain authorized forever |

**Analyzing a common mistake:** The frontend hides the "Refund" button if the user is not a manager, but the `/refund` API only checks whether a session exists. Regular staff can still call the API directly. That is an **authorization bug**, even though authentication succeeded. The API must verify the subject's permission for the specific operation and object on the server side.

## 10. Design and Self-Review Checklist

When building an authentication flow, ask yourself:

- **Identity:** Is the subject a human, service, or device? Which identifier is stable? How is the identity registered/verified initially?
- **Authenticator:** Who holds the secret/key? Is it phishing-resistant? How is each authenticator enrolled, replaced, and revoked?
- **Verifier:** Where does the system verify evidence? Does it use random challenges, replay protection, brute-force limits, and responses that avoid leaking account information?
- **Session/token:** To whom is it issued, where is it used, how long does it live, and how is it revoked? Are issuer/audience/signature/permissions properly verified on tokens?
- **Trust boundaries:** Which components cannot be trusted directly? How are TLS, cookies, signing keys, credential stores, and IdP callbacks protected?
- **Permissions and risk:** Does the API check permissions **per resource and action**? When is re-authentication or an extra factor required?
- **Account lifecycle:** How are forgotten passwords, lost devices, SSO linking, employee offboarding, and suspected account compromise handled?
- **Operational visibility:** Are security events logged, anomalies alerted, and investigations supported without logging secrets/tokens?

### Quick Review Questions

1. Why is entering the right password insufficient to prove a person's real-world identity?
2. What is the difference between successful authentication and having permission to access a resource? Give an example of a bug caused by mixing the two.
3. Why are passkeys more phishing-resistant than a password paired with a standard TOTP code?
4. If a JWT has a valid signature but its `aud` is for another service, should the current API accept it? Why or why not?
5. If recovery only requires calling a helpdesk and reading a date of birth, what happens to the value of strong MFA?

## Conclusion

Authentication is **the process of verifying evidence to bind an access request to an identity at an appropriate level of assurance**. It starts with authenticator enrollment, occurs at login, continues through sessions/tokens, and still requires protection during identity linking, privilege elevation, and account recovery. A secure authentication system must understand **who is presenting evidence, who is verifying it, whether the evidence can be stolen or replayed, where trust boundaries lie, and how long that context remains valid**. After authentication, every critical resource still requires separate authorization.
