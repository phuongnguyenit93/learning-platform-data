# User Identity Verification

## Learning Objectives

After this lesson, you can:

- Explain what **identity verification in authentication** is, who performs it, and what the system is verifying.
- Distinguish **identification**, **authentication**, **authorization**, and **session management**.
- Describe how passwords, OTPs, security keys, and passkeys/WebAuthn produce authentication evidence with different assurance levels.
- Trace the login flow via OpenID Connect (OIDC), understanding the roles of the Authorization Server/OpenID Provider, client, ID token, access token, and refresh token.
- Validate critical token trust constraints such as issuer, audience, subject, expiration, nonce, authentication time, and session state.
- Identify risks of impersonation, credential theft, and token copying/replay, and choose appropriate defensive controls.

## 1. What does “identity verification” actually mean?

When a person enters an account name and logs in, the system must answer two separate questions:

1. **Who is this person claiming to be?** For example: account `employee-42`. This is the **identification** step.
2. **Does this person present suitable evidence for the system to trust that they have the right to use that account?** This is the **authentication** step.

The evidence may be a password, a device holding a private key, an OTP code, or a combination of multiple factors. Successful authentication means the system has verified the evidence under a **specific method and policy** at a **specific point in time**. It is not a guarantee that the person in front of the screen is definitely the claimed individual in every context, nor does it grant unlimited access.

For example: employee A successfully logs in with a passkey at 08:00. At 09:00, A's account is locked; at 09:05, a previously issued access token has not yet expired. The fact that authentication once succeeded does not force the API to accept the request at 09:05. The API must enforce token validity policy, account status, and current permissions.

| Concept | Question to answer | Example |
| --- | --- | --- |
| Identification | Which account does the user want the system to recognize? | Entering a username or selecting an organization account. |
| Authentication | Is there valid evidence of control over the account/credential? | Verifying a password and passkey assertion. |
| Authorization | What is the subject/client permitted to do with this resource? | Allowing viewing assigned orders, denying viewing another team's orders. |
| Session | How does the system maintain login state and continuation conditions? | Session cookie expires, session is revoked after locking the account. |

**Important distinction:** An authenticated user does not automatically hold all permissions. A token with a valid signature does not automatically verify that the current request sender is the person who just logged in.

## 2. What is verified: account, authentication factors, and assurance level

In most web applications, the login flow verifies **control over factors bound to an account**, rather than directly verifying a person's full legal identity. To assert a full name, national ID, corporate representative status, and so on, the system needs an additional appropriate **identity proofing** process and lifecycle management for that information.

Authentication factors are commonly categorized as follows:

| Factor category | Examples | What it proves | Common limitations |
| --- | --- | --- | --- |
| **Something you know** (knowledge) | Password, PIN | Knowledge of the correct secret. | Can be guessed, reused, or leaked via phishing or malware. |
| **Something you have** (possession) | FIDO2 security key, OTP generator app, device holding a private key | Control of the device or associated secret. | Device can be lost; OTP can still be phished on a fake page. |
| **Something you are** (inherence) | Biometrics used to unlock a device | The current person passes local verification according to device policy. | Does not by itself prove legal identity to the server; must examine how the system generates and verifies the result. |

**MFA (multi-factor authentication)** requires evidence from two or more **suitably independent** factor categories. Two different passwords do not become MFA merely because there are two steps. A passkey protected by on-device user verification (PIN or biometrics) can satisfy multi-factor goals depending on the authenticator type and applied policy, but the assurance level must still account for the device, sync capability, and configuration.

Authentication is also affected by:

- **Phishing-resistant binding:** is the evidence bound to the real service's domain and the requesting session?
- **Replay protection:** can evidence from a previous authentication attempt be reused?
- **User presence/verification:** does the device require user interaction or local verification?
- **Authentication freshness:** how long has it been since the user actually authenticated, rather than merely refreshing a token?
- **Account recovery:** a weaker reset channel can undermine the assurance level of a strong login method.

For example: receiving an OTP via SMS proves the user is able to receive messages on that phone number at that time, but does not by itself confirm the person holding the phone is the person declared in the profile; SMS is also exposed to SIM swapping, phishing, and message interception risks.

## 3. Participating parties and trust boundaries

In an application architecture using OAuth 2.0/OIDC, there are typically:

- **End-user:** performs login and may consent to permissions depending on context.
- **Client / Relying Party (RP):** the application wanting to log the user in, such as an order management portal.
- **Authorization Server (AS) / OpenID Provider (OP):** performs or coordinates user authentication and issues tokens according to the protocol.
- **Resource Server (RS):** the API receiving access tokens to protect data or business operations.
- **Account/policy source:** stores account status, credentials, roles, resource permissions, and session revocation state.

In OIDC, the client typically **trusts authentication information verified by the OP** if the OP is the configured trusted source and the message/token passes validation checks. The client does not necessarily hold passwords itself or implement the organization's MFA itself.

~~~mermaid
flowchart LR
    U[User] -->|Log in| OP[OpenID Provider]
    OP -->|Authentication result / ID token| C[Client application]
    OP -->|Access token| C
    C -->|Request + access token| API[Resource Server / API]
    API -->|Check current permissions when needed| P[Policy / account status]
~~~

**Trust boundary:** The client must verify that the result comes from the **right OP** and was issued **for that client itself**; the API must validate an access token intended **for the API**, and must not trust an ID token merely because it was signed by the same organization.

OAuth 2.0 is primarily an **authorization framework**; having an OAuth access token alone does not constitute a complete login protocol. **OIDC** adds an identification/authentication layer (notably the ID token and verification rules), enabling applications to sign users in via an identity provider.

## 4. Password authentication: from evidence to outcome

For a password-based system, a straightforward workflow may look like this:

1. The client uses an HTTPS connection to send the account name and password to the authoritative authentication component.
2. The server looks up the credential record and verifies the password using a **salted password hashing mechanism designed for passwords** (such as Argon2id with appropriate parameters). Never store plaintext, and never use reversible encryption just to retrieve the password.
3. The server enforces brute-force controls, disabled-account checks, additional factors, or risk checks according to policy.
4. Once authentication satisfies requirements, the system establishes session state and may issue tokens suitable for the target application.
5. Each subsequent request is processed according to **session/token validity** and **authorization policy**; do not infer that the password was just re-entered.

For example, failed login messages should avoid disclosing details such as "account exists but password is wrong" to outsiders. Rate limiting must consider account, network address, device, and behavior to mitigate credential stuffing without easily causing mass account lockouts.

**Never place passwords into JWTs, access tokens, logs, or URL parameters.** If the client is a web application, prefer login flows designed for that application rather than collecting and forwarding user passwords across multiple services.

### Why is a correct password still not the final conclusion?

A leaked password can be entered correctly by an attacker. The server verifies that *the sender knows the password*, but has no definitive proof that they are the account owner. Therefore, it is necessary to evaluate additional context, encourage phishing-resistant MFA, and have lock/revocation procedures when account takeover is detected.

## 5. MFA, OTP, passkeys, and WebAuthn

### 5.1. OTP adds evidence but is not immune to phishing

TOTP typically relies on a shared secret between the server and an authenticator app to generate a code valid for a short time window. The server must verify the code, limit attempt counts, and consider mechanisms to prevent reusing the same code within the validity window as designed.

For example, an attacker sets up a fake login page, tricks the user into entering their password and TOTP code, and immediately relays both values to the real site. Both factors are **valid**, yet the party using them with the real service may be the attacker. Therefore, "having MFA" does not mean "phishing-resistant".

### 5.2. Passkey/WebAuthn verifies using cryptographic keys

When registering a passkey, the authenticator creates or manages a key pair associated with the service. The server stores the **public key** and relevant credential metadata; the private key is protected by the authenticator. At login:

1. The server generates a **fresh, cryptographically strong, time-limited challenge**.
2. The client asks the authenticator to produce an **assertion** bound to the challenge and service context information.
3. The authenticator verifies user presence/user verification according to policy (e.g., touching a security key, entering a PIN, or local biometrics).
4. The server verifies the signature using the registered public key, challenge, **origin**, **RP ID**, and required flags/state.
5. If checks pass and the account is still permitted to sign in, the server recognizes the authentication event.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / Client
    participant RP as Relying Party
    participant A as Authenticator

    U->>B: Choose sign in with passkey
    B->>RP: Login request
    RP-->>B: Fresh challenge + WebAuthn options
    B->>A: Request assertion for RP
    A->>U: Request user presence / local verification
    U-->>A: Confirm
    A-->>B: Signed assertion
    B->>RP: Send assertion
    RP->>RP: Verify signature, challenge, origin, RP ID, policy
    RP-->>B: Authentication succeeded or rejected
~~~

**Biometrics here are usually used only locally** to unlock key usage; the server does not need to receive fingerprint or facial images. WebAuthn provides phishing resistance because the credential and verification are bound to the **originating service (RP)**, unlike a user manually typing an OTP into any arbitrary page.

The full credential lifecycle must be managed: registering additional keys, losing a device, disabling a key, domain changes, or account recovery. If the recovery flow only requires an easily compromised email address, overall security can be weaker than the primary passkey flow.

## 6. From user authentication to logging in via OIDC

A common flow for web applications is the **OIDC Authorization Code Flow with PKCE**, with the Authorization Server/OpenID Provider acting as the authenticating party. The application can create its own session after receiving and validating the result.

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client/Relying Party
    participant OP as OpenID Provider
    participant API as Resource Server

    U->>C: Choose to log in
    C->>C: Generate state + PKCE code_verifier/challenge, nonce if used
    C-->>U: Redirect to authorization endpoint
    U->>OP: Authenticate (e.g., passkey + MFA policy)
    OP-->>C: Redirect to exact redirect_uri + authorization code + state
    C->>C: Verify state, bind login session
    C->>OP: Exchange code at token endpoint + code_verifier
    OP-->>C: ID token + access token (+ refresh token if issued)
    C->>C: Verify ID token, create application session
    C->>API: Call API with appropriate access token
    API-->>C: Data if token and permissions are valid
~~~

Each component has a distinct role:

- **Authorization code** is a short-lived code exchanged for tokens at the token endpoint; it is not direct evidence authorizing API calls.
- **PKCE** binds the code exchange to the party that initiated the request, reducing the risk of code interception/theft.
- **state** binds the redirect response to the initial login request, defending against several CSRF/session-mixup attacks. It must be randomly generated, verified, and bound to the right session.
- **nonce** in OIDC, when sent, must be checked against the value in the ID token to bind the returned token to the request; usage rules depend on flow and configuration.
- **ID token** conveys information about the authentication event from the OP to the client.
- **Access token** is used for a Resource Server with the matching audience/scope; it is not an ID token.
- **Refresh token**, if issued, is used to obtain a new access token per policy; it must not be used as a token to access business APIs.

If an application uses cookie-based sessions, receiving a valid ID token is usually just **input to establish the application session**. The session cookie then has its own lifecycle, bindings, and revocation mechanism. A browser holding an old ID token should not be treated as proof that the user is currently present.

## 7. What does an ID token prove and how must it be validated?

An ID token is typically a JWT signed by the OP so the client can receive authentication details. An **illustrative payload**:

~~~json
{
  "iss": "https://login.example.test",
  "sub": "user-8672",
  "aud": "orders-web-client",
  "iat": 1760000000,
  "exp": 1760000300,
  "auth_time": 1759999980,
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:multi-factor",
  "nonce": "random-request-bound-value"
}
~~~

This is **not a complete ID token**: the payload lacks a header, signature, or encryption envelope. The values are fabricated for illustration, not real accounts or secrets. Do not conclude a token is trustworthy simply because its payload can be *decoded*.

| Claim | Meaning | Careful usage |
| --- | --- | --- |
| **iss** | The OP that issued the token. | Exact match against the issuer configured via a trusted channel; do not accept an arbitrary issuer from user-supplied data. |
| **sub** | Subject identifier scoped to the OP. | Use the **(iss, sub)** pair as the identifier key when linking accounts; do not assume email is an immutable identifier. |
| **aud** | Client permitted to receive the ID token. | Must include the application's **client_id**; also handle `azp` and related OIDC rules when multiple audiences are present. |
| **iat** | Time the token was issued. | Distinguish from the time the user actually authenticated. |
| **exp** | Expiration deadline for accepting the ID token. | Reject expired tokens, allowing a small clock skew per policy. |
| **auth_time** | Time the user most recently authenticated according to the OP. | Used for re-authentication/freshness policies; not when an access token was merely refreshed. |
| **amr** | References to authentication methods used, if provided by the OP. | Interpret according to the OP's contract; do not look at a string alone and assume MFA or desired assurance was met. |
| **acr** | Authentication context class, if provided by the OP. | Only trust assurance levels defined and committed to by the OP; verify whether business requirements are satisfied. |
| **nonce** | Value binding the ID token to the authentication request, if used. | Must match the nonce the client generated and stored in the corresponding session. |

To accept an ID token, the client must apply **flow-appropriate OIDC validation rules**, including issuer, audience, trusted signature/algorithm and keys, validity window, and required binding fields. When conditions do not match, reject it even if the JWT is syntactically well-formed.

Illustrative pseudocode:

~~~text
handleOidcCallback(callback, loginAttempt):
    require callback.state == loginAttempt.state

    tokens = exchangeAuthorizationCode(
        code = callback.code,
        codeVerifier = loginAttempt.codeVerifier,
        redirectUri = configuredRedirectUri
    )

    id = verifyIdToken(
        tokens.idToken,
        trustedIssuer = configuredIssuer,
        allowedAlgorithms = configuredAlgorithms,
        expectedAudience = configuredClientId,
        trustedKeys = configuredProviderKeys
    )
    require id.isWithinValidityWindow
    require id.nonce == loginAttempt.nonce if nonce was sent
    require additionalOidcClaimsAreValid(id)  // e.g. azp when applicable
    require requiredAuthenticationAssuranceSatisfied(id, loginAttempt.policy)
    require localAccountIsEligible(id.iss, id.sub)

    session = createApplicationSession(id.iss, id.sub)
    return session
~~~

This is a conceptual algorithm, not a complete authentication library. In real implementations, use a well-maintained OIDC library that validates tokens and mitigates redirect/response attacks per standard. Avoid allowing tokens to select verification algorithms outside the system's allowlist or fetching keys from arbitrary URLs specified by the token.

### Why not use email as the sole proof of identity?

An email address can change, be reassigned, or be unverified in the source system. The `email_verified` claim, if present, reflects the OP's conclusion under its policy at the applicable time; it does not guarantee the person using the token today still controls the mailbox. When linking accounts across providers, apply matching policies and additional verification to avoid merging the wrong users.

## 8. User authentication differs from API access token verification

Consider three layers of actions:

1. **The OpenID Provider authenticates the user** when they enter a password, use a passkey, or complete MFA.
2. **The client verifies the authentication result** using the ID token and establishes an application session according to policy.
3. **The Resource Server verifies request access** using the access token and data policy.

An access token may be a **JWT** (the API can typically verify signatures and claims locally) or an **opaque token** (the API typically looks up/introspects validity). This is the **token format/verification method**, whereas "access token", "refresh token", and "ID token" are different **protocol roles**.

Order management API example:

~~~http
GET /api/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer <access-token>
~~~

The string `<access-token>` is an illustrative placeholder, not a real token value. If it is a JWT, the API must check at least the conditions required by the protocol and policy: **issuer, algorithm/signature, audience = orders-api, expiration, token type, and scope**. If it is an opaque token, the API must use a trusted introspection endpoint/system, including active status and equivalent constraints. Afterward, the API must still check **current permissions for order 123**.

Do not conclude "the user just authenticated" simply because an unexpired access token was received. An attacker can send a stolen copy of a bearer token; the application may also have just used a refresh token to obtain a new access token **without new interactive authentication**.

| Fact | What can be concluded? | What cannot yet be concluded? |
| --- | --- | --- |
| User entered the right password | The sender knew the password at the time of checking. | The sender is definitely the account owner or was not phished. |
| Valid passkey assertion | The authenticator controls the appropriate key and met the verified challenge/conditions. | The user's legal identity was freshly verified at all times. |
| Valid ID token for the client | A trusted OP issued information about an authentication event, per verified claims. | The ID token is permitted to call all APIs or the current session has not been revoked. |
| Valid access token for the API | The token is accepted by the API within the defined scope and validity window. | The token sender is the original user or has permissions on all resources. |
| Refresh token accepted | The client is eligible to receive a new token under policy at processing time. | The user just re-authenticated or access rights are permanent. |

## 9. Authentication freshness and step-up authentication

An application often lets a user view an order list after logging in, but requires additional authentication before:

- Changing a recovery email or resetting an MFA method.
- Adding a new security key/passkey.
- Exporting sensitive data, executing a payment, or changing administrative privileges.
- Performing an operation showing anomalous device, location, or behavioral signals.

That is **step-up authentication**: raising authentication requirements when risk increases or an action demands a higher assurance level.

In OIDC, an application can use `max_age` to request a limit on the age of the authentication event and check `auth_time` in the returned ID token per protocol rules. When requesting a specific authentication class, `acr_values` can be used if the OP supports it, and **the result must be confirmed via the appropriate claim** rather than assuming sending the parameter caused the OP to satisfy it.

Example:

~~~text
Business rule: action "add passkey"
- Application session must be valid.
- Account must not be locked.
- User must satisfy sufficiently strong authentication.
- The qualifying authentication event must be fresh within policy threshold.
- If not satisfied: redirect to OP to re-authenticate, verify OIDC result.
- Only then allow adding the new credential.
~~~

Distinguish `iat` (when the token was issued) from `auth_time` (when the user authenticated). When an access token is refreshed using a refresh token, a newer `iat` does not necessarily mean a newer `auth_time`.

## 10. Session and token lifecycle after authentication

A successful login creates a **time-bounded trust state**, usually comprising a session at the OP, a session at the application, and one or more tokens serving different purposes.

~~~mermaid
stateDiagram-v2
    [*] --> Unauthenticated
    Unauthenticated --> Authenticated: Credential / passkey accepted
    Authenticated --> ActiveSession: Establish session and issue tokens
    ActiveSession --> ActiveSession: Access token valid / appropriate refresh
    ActiveSession --> ReauthRequired: Freshness or assurance level insufficient
    ReauthRequired --> ActiveSession: Re-authentication succeeded
    ActiveSession --> Invalidated: Expired, revoked, account locked
    ReauthRequired --> Invalidated: Failed to meet policy
    Invalidated --> Unauthenticated: New login if still permitted
~~~

Key principles:

- **Access token:** limited lifetime, specific audience and scope; may require revocation checks or dynamic permission checks when policy demands rapid propagation of changes.
- **Refresh token:** used only with the Authorization Server; must be well protected, lifetime-limited, with rotation or sender-binding considered per client type and policy.
- **ID token:** used only by the authorized receiving client to process OIDC results; never substitutes for an access token in API calls.
- **Application session:** may be represented by a session ID in a cookie; must enforce time limits, logout handling, session fixation protection, security bindings, and revocation policies.
- **Account lock or privilege removal:** must clearly define the mechanism and latency with which the OP, client, and Resource Server learn of the change; do not rely solely on the remaining lifetime of a JWT.

Logging out of the UI only clears certain client-side state. If a token was copied beforehand, server-side mechanisms are needed to reduce or terminate usability: revoking sessions/refresh tokens, introspection, denylists, or short-lived tokens combined with additional permission checks.

### Token storage and transmission

- Transmit credentials and tokens over HTTPS/TLS; never put tokens in URLs, logs, telemetry, or error messages.
- For web apps, consider a backend-managed token model and session cookies with **Secure, HttpOnly, SameSite** as required. Automatically sent cookies need appropriate CSRF protections; HttpOnly alone does not block XSS from performing actions on the user's behalf.
- For native device clients, use platform-provided secure credential storage whenever possible.
- Limit token scope, lifetime, and privileges; bind tokens to the sender (DPoP/mTLS) when appropriate to reduce the value of stolen copies.
- Consider refresh token rotation and anomalous reuse detection, while handling legitimate concurrent refresh requests according to system design.

## 11. Risks of impersonation, theft, and replay

| Risk | Scenario | Defensive controls |
| --- | --- | --- |
| **Credential stuffing** | Attacker tries passwords leaked from other services. | Unique passwords, passkey/MFA support, risk-based rate limiting, behavioral monitoring. |
| **Phishing and adversary-in-the-middle login proxy** | User enters password and OTP on a fake page; attacker relays them. | Prefer phishing-resistant WebAuthn/FIDO2, protect login paths, training, and anomaly monitoring. |
| **Session/token theft** | XSS, logs, or compromised device expose a bearer token. | XSS defense, secure storage, avoid logging tokens, short token TTL, detection and revocation; consider sender-constrained tokens. |
| **WebAuthn or protocol replay** | An old assertion/token is resent. | Single-use/time-limited challenges, verify origin/RP ID; validate nonce, state, and PKCE where applicable. |
| **Login CSRF or session confusion** | Attacker causes victim's browser to log into another account or consume an OIDC response for the wrong request. | Bind state/nonce to initiating session; exact registered redirect URIs; use compliant OIDC libraries. |
| **Improper account linking** | Application merges two accounts from different issuers solely on matching email. | Use `iss` + `sub` and properly verified account-linking workflows. |
| **Stale privileges cached in token** | Employee changes roles after a JWT was issued. | Check current resource permissions, revocation/session state mechanisms, define latency bounds for dynamic permissions. |
| **Weak account recovery** | Attacker compromises recovery email and adds a new credential. | Protect recovery workflows, notify on changes, limit risk, and require additional verification for sensitive actions. |

One crucial pitfall to avoid: **a digital signature verifies integrity and signing key origin**, not that the HTTP request sender legitimately controls the account. With a bearer token, anyone who picks up the complete token can attempt valid requests; replay defense requires sender-binding or state/challenge mechanisms appropriate to the protocol and action.

## 12. End-to-end example: login and order access

Suppose a company operates three components:

- `login.example.test`: OpenID Provider authenticating employees.
- `portal.example.test`: web application for order management.
- `orders.example.test`: API protecting orders.

### Scenario A — Valid login, resource access granted

1. Employee A logs in via the OP using a passkey; the server successfully verifies the challenge and credential.
2. Portal receives the authorization code via the registered redirect, checks `state`, exchanges the code with PKCE, and validates the ID token.
3. Portal uses the `(iss, sub)` pair to identify the employee account, verifies account eligibility, and creates a session.
4. Portal calls the Orders API using an **access token intended for the Orders API**.
5. The API checks issuer, token signature/status, audience, expiration, and scope `orders:read`, then verifies A is authorized to view order 123.
6. The API returns the data if all conditions pass.

### Scenario B — Valid login, but permission revoked

1. Employee A authenticates successfully at 10:00 and receives an access token expiring at 10:10.
2. At 10:03, an administrator revokes access permissions for order 123's group.
3. At 10:04, A or someone holding a copy of the bearer token calls the API with the unexpired token.
4. The API may find that **the token is still cryptographically and temporally valid**, yet must **deny access to order 123** if policy requires reflecting permission revocation at call time.
5. To meet this requirement, the API needs a current authorization source or sufficiently fast change detection; merely reading old scopes/roles from a JWT will not satisfy immediate revocation.

### Scenario C — User must re-authenticate

1. Portal has a valid session and an unexpired access token, yet the user wants to add a new passkey.
2. Policy requires a strong and sufficiently fresh authentication event.
3. Portal sends the user to the OP to re-authenticate, then validates the result along with `auth_time` and required assurance level.
4. Only when account, session, operation permissions, and freshness all satisfy policy does Portal permit adding the new credential.

These three scenarios show that **identity verification**, **session maintenance**, and **access decisions** follow one another but cannot substitute for one another.

## 13. Design and verification checklist

When implementing user verification for a token-based system, establish:

1. **Identity source:** Which identity providers are trusted? How are `iss` and `sub` used to prevent impersonation/mislinking?
2. **Authentication methods:** Password, OTP, passkey, or other mechanism? Are brute-force, phishing, replay, and recovery protected?
3. **Assurance level:** Which actions require MFA or re-authentication? Are `auth_time`, `acr`, and `amr` verified per the OP's conventions?
4. **OIDC:** Are appropriate flows, PKCE, state, nonce when applicable, fixed redirect URIs, and a trusted ID token validation library used?
5. **Token separation:** Does the client consume ID tokens for authentication results while APIs accept only access tokens of the right type, issuer, audience, and scope?
6. **Lifecycle:** How are access tokens, refresh tokens, and sessions bounded and revoked? What is the maximum propagation delay for account locks/privilege removals?
7. **Storage:** Are credentials and tokens kept out of URLs, logs, and XSS-readable storage? Are appropriate CSRF defenses applied to cookies?
8. **Negative-case testing:** Have expired tokens, wrong-audience tokens, mismatched nonce/state, replayed codes, locked accounts, mid-session permission changes, and copied tokens been tested?

### Self-Check

**Question 1.** A user enters the correct password; can we conclude with certainty that they are the account owner?

No. The system has verified that the sender **knows the password**, but passwords can be stolen. The assurance level of factors and authentication context must be evaluated.

**Question 2.** Portal receives an ID token properly signed by the OP, but `aud` is a different client application. Should the user be logged in with that token?

No. An ID token must be issued for the receiving client itself under OIDC rules. A valid signature does not replace audience verification.

**Question 3.** The user authenticated 60 minutes ago; the application just obtained a new access token using a refresh token. Can we treat the user as having authenticated within the last minute?

No. A newly issued access token does not necessarily involve a new user authentication event. For policies requiring recent authentication, inspect `auth_time` evidence and perform step-up when needed.

**Question 4.** An API receives an access token with scope `orders:read`, but the user lost permission to read order 123. Should access be allowed?

No, if current policy requires permission on that specific order. Scope is a necessary condition under token authorization; the API must still check resource-specific permissions.

## Conclusion

User identity verification is the process of checking **evidence that the sender controls a credential bound to an account**, under a specific method, point in time, and assurance level. OAuth 2.0/OIDC helps convey and consume that result across components with clear trust boundaries: the OP authenticates, the client validates the ID token, and the Resource Server validates the access token and access permissions.

An authentication result does not become a permanent pass. Every system must design session/token lifetimes, validate issuer/audience/claims, require re-authentication for sensitive actions, revoke access when state changes, and defend against stolen or replayed tokens. Valid evidence at one point in time only has meaning within the **exact scope and context** the system verified.

### References

- [OpenID Connect Core 1.0 — Authentication, ID Token, and Validation Rules](https://openid.net/specs/openid-connect-core-1_0.html)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [Web Authentication: WebAuthn Level 3 — W3C](https://www.w3.org/TR/webauthn-3/)
- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
