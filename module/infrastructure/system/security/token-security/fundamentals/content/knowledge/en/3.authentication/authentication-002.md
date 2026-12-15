# Authentication Factors and Post-Login Tokens

When a user logs in, the system needs two different things: **evidence to authenticate them** at login time and a **mechanism to maintain access** for subsequent requests. Passwords, security keys, or OTP codes may participate in authentication; session cookies and tokens issued afterward save the user from re-entering that evidence on every API call.

That seemingly small distinction shapes an application's security design. A login session protected by multi-factor authentication (**MFA**) can still be hijacked if an attacker obtains the session cookie or bearer access token. Conversely, a valid token does not prove that the person sending the request is the one who just typed a password or touched a fingerprint sensor. The system must validate **the issuer, lifetime, permissions, audience, and assurance level of the original authentication event** according to policy.

In this lesson from the **Authentication** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, we focus on the link between authentication factors and the token lifecycle in OAuth 2.0/OpenID Connect (OIDC), from initial authentication through session management, renewal, re-authentication requirements, and protection against stolen or replayed tokens.

After this lesson, you can:

- Recognize authentication factor categories and distinguish true MFA from multi-step checks belonging to only one factor category.
- Explain why **authentication factors**, **session cookies**, **access tokens**, **refresh tokens**, and **ID tokens** are not interchangeable.
- Understand how an authorization server turns login results into sessions and tokens for web/mobile apps.
- Interpret the OIDC claims `auth_time`, `amr`, and `acr` and their limitations when making security decisions.
- Design **step-up authentication** requirements, re-authentication for sensitive operations, and session termination/token revocation mechanisms.

## 1. Two Phases: Initial Authentication and Post-Login Use of Privileges

**Authentication** answers the question: *Who is proving control over this account or identity, and how trustworthy is the evidence?* **Authorization** answers: *What operations is the authenticated subject permitted to perform on which resources?*

A typical session consists of:

1. The user requests to log into the application.
2. The **Identity Provider (IdP)/authorization server** verifies one or more authentication factors and applies risk policies.
3. Upon successful authentication and authorization, the authoritative party creates a session and/or issues tokens.
4. The application uses a session cookie or access token to send subsequent requests.
5. The backend/API validates the presented credential, expiration, audience, access permissions, and business rules.
6. When a sensitive action is needed or the session is stale, the system may require the user to **re-authenticate** or **provide an additional authentication factor**.

```mermaid
flowchart TD
    U[User] --> AUTH[Login: prove authentication factor]
    AUTH --> IDP[IdP / Authorization server verifies evidence]
    IDP -->|Success| TOKEN[Issue session / token per policy]
    IDP -->|Failure| DENY[Deny login]
    TOKEN --> REQ[Application calls API]
    REQ --> CHECK[API validates token, scope, audience, resource permissions]
    CHECK -->|Sufficient permissions and assurance| ALLOW[Allow operation]
    CHECK -->|Needs stronger or fresher auth| STEP[Step-up / re-authentication]
    STEP --> IDP
    CHECK -->|Not permitted| REJECT[Reject]
```

**Key takeaway:** passwords, OTPs, or fingerprints do not need to accompany every API request. Instead, APIs rely on tokens or sessions issued by a trusted component, plus the API's own checks. Post-login credential usability depends on **possession of the token/session**, so tokens must be protected as high-value secrets.

## 2. What Is an Authentication Factor?

An **authentication factor** is a category of evidence used to prove control over an identity/account. The three classic categories are:

| Factor category | Question | Examples | Typical risks |
| --- | --- | --- | --- |
| **Something you know** | Does the user know the secret? | Password, PIN, passphrase | Phishing, password reuse, data breaches |
| **Something you have** | Does the user control the authenticator? | FIDO2 security key, OTP app, or device holding a cryptographic key | Device loss, secret theft or cloning, device compromise |
| **Something you are** | Does the user have matching biometric traits? | Fingerprint, face, iris | Sensor spoofing, false match errors, biometric data handling |

An **authenticator** is the concrete mechanism used to perform the authentication step: an OTP app, a FIDO2 device, a hardware-backed key, or a passkey manager. An authenticator may combine multiple factors, such as a cryptographic key on a device (possession) that requires the user to unlock it with a PIN or biometrics before signing a challenge.

Do not treat every differing signal as a new authentication factor. IP address, approximate location, browser fingerprint, access time, and device risk score are primarily **contextual/risk signals**; they can help decide whether an additional authentication step is needed, but do not automatically prove an independent factor.

### 2.1. MFA Does Not Mean Multiple Input Screens

**MFA** requires evidence from **at least two independent factor categories** under the authentication model in use. **Two-step verification** merely refers to two steps; both steps may still belong to the same category.

| Login workflow | Assessment | Explanation |
| --- | --- | --- |
| Password + memorized PIN | **Not MFA** under the three classic categories | Both are "knowledge" factors |
| Password + TOTP code from an independent authenticator | **Typically MFA** | Combines "knowledge" with control of an OTP-generating authenticator |
| Password + OTP sent to email | **Not automatically strong MFA** | Must assess whether the email account is independent and secure; may be compromised via the same login channel |
| Password + SMS OTP | Uses two mechanisms, but **weak against phishing and phone number hijacking** | SMS is vulnerable to SIM swap/interception; not suitable for all risk levels |
| Passkey protected by on-device user verification | **Can provide multi-factor authentication depending on authenticator design and policy** | Cryptographic key proves control of authenticator; PIN/biometrics verify user locally |
| Password + security questions | **Not MFA** | Both are things the user knows; answers are often guessable or discoverable |

Do not judge assurance merely by counting input fields. Examine the **actual factors**, how the device/authenticator is enrolled, the verification mechanism, independence, account recovery paths, and phishing susceptibility.

### 2.2. Common Authentication Methods

**Passwords:** easy to deploy and familiar, yet exposed to credential stuffing, phishing, reuse, and brute force. Backends should use proper salted password hashing, rate limiting, and anomalous login monitoring. Passwords are not post-login tokens.

**TOTP:** an authenticator app computes time-based one-time codes from a shared secret. TOTP has a short window, but an attacker can trick users into entering codes on a fake site and immediately relay them. Attempt rate limiting, replay prevention for used codes within the window, and protecting authenticator re-enrollment remain necessary.

**Push approval:** the user approves on a registered device. Designs should help users confirm transaction context or number matching, defending against attackers spamming approval prompts to cause fatigue. A bare "Approve" button without context is a weak signal if users can tap it by mistake.

**FIDO2/WebAuthn/passkeys:** the authenticator signs a challenge with a private key, and the server verifies the signature against a registered public key; binding to RP ID/origin defends against phishing better than manually entered OTPs. PIN or biometrics are used to **unlock local key usage**, which does not mean the backend application directly receives fingerprint data. Phishing resistance depends on properly validating the challenge, origin/RP ID, and deployment policy.

**Standalone biometrics:** phone sensors alone usually serve local unlocking. For biometrics to serve as meaningful evidence in backend authentication, appropriate cryptographic mechanisms and session/device bindings are required; the backend must not trust a `biometricVerified=true` flag self-reported by an app.

## 3. After Authentication: What Does the Server Issue?

Authentication outcomes do not directly become permission to call every API. Typically there are several distinct credential types:

| Artifact | Who creates and validates it? | What is it used for? | Is it an authentication factor? |
| --- | --- | --- | --- |
| **Session cookie** | Web backend/IdP creates; backend checks session | Associates browser requests with a logged-in session | **No**. It is a session-maintaining credential |
| **Access token** | Authorization server issues; resource server/API validates | Allows the API to evaluate permissions by scope, audience, and policy | **No**. It is an authorization credential |
| **Refresh token** | Authorization server issues and accepts back | Obtains a new access token without re-authenticating every time | **No**. It is a renewal credential |
| **ID token (OIDC)** | OpenID Provider issues; OIDC client validates | Conveys identity authentication results to the intended client | **No**. It is a protected authentication assertion |
| **Password, OTP, key/passkey proof** | Authenticating party verifies during login | Proves an authentication factor | **Yes / used to prove a factor**, depending on specific design |

For instance, a user logs in with a password and TOTP and receives an access token. **A bearer access token does not become two-factor just because MFA occurred during issuance.** Anyone holding that token can try to use it if the API only checks bearer presentation; lifetimes must be limited, storage secured, audience/permissions validated, and sender-binding mechanisms considered where appropriate.

Another important distinction:

- **Token purpose:** access token, refresh token, ID token.
- **Token format:** JWT (can be signed and have claims validated) or opaque (requires lookup/introspection per system contract).
- **Presentation mechanism:** bearer token (whoever holds the token can use it) or token bound to the sender's key/certificate (e.g., DPoP, mTLS).

These three dimensions are independent. JWT **is not synonymous** with access token, and JWT signing **does not encrypt** the payload: claims in a standard signed JWT can be read by anyone possessing the token. A refresh token is likewise not proof that the user just performed MFA.

## 4. Example Flow: OIDC Login with MFA and API Calls

Consider an HR web application. An employee initiates login through an OpenID Provider (OP). The OP requires a passkey or password plus TOTP per policy. The application uses **Authorization Code Flow + PKCE** to receive results and tokens; a backend can act as a BFF to keep OAuth tokens server-side.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant APP as Web backend / OIDC client
    participant OP as OpenID Provider
    participant API as HR API
    U->>B: Choose to log in
    B->>APP: Start login
    APP-->>B: Redirect to authorization endpoint
    B->>OP: Authorization request + PKCE + state + nonce
    OP->>U: Require password/passkey and MFA per policy
    U->>OP: Provide valid evidence
    OP-->>B: Redirect with authorization code + state
    B->>APP: Callback returns authorization code
    APP->>OP: Exchange code + code_verifier (authenticate client if required)
    OP-->>APP: ID token + access token (+ refresh token if issued)
    APP->>APP: Verify ID token and create application session
    APP-->>B: Session cookie Secure; HttpOnly
    B->>APP: GET /profile with session cookie
    APP->>API: Authorization: Bearer access token
    API->>API: Validate issuer, audience, exp, scope, data permissions
    API-->>APP: Permitted data
    APP-->>B: Display information
```

In this flow:

1. **OP/IdP** verifies authentication factors. The application neither needs nor should re-collect OTPs or passwords from post-login redirects.
2. **OIDC client** validates the OIDC response, including issuer, audience/client ID, expiration, signature, `nonce` where applicable, and request session binding (`state`); PKCE protects the authorization code exchange.
3. **Resource server** validates an **access token intended for that API itself**; never substitute an ID token.
4. The backend issues its **own session cookie** after successful login. The cookie proves the browser holds a session; it does not contain mandatory MFA proof and must not be equated with an OAuth token.

**PKCE, `state`, and `nonce` are not authentication factors.** They are protocol mechanisms protecting against code theft, response swapping, and certain replay/mix-up attacks, depending on the step. Similarly, HTTPS protects transport but does not prove the user completed MFA.

## 5. Which Claims Does OIDC Use to Represent Authentication Info?

OIDC defines claims that help clients understand **when user authentication occurred, by which methods, and at what assurance context**.

| Claim | Meaning | Remember |
| --- | --- | --- |
| `auth_time` | Time when **the user was authenticated**, Unix timestamp in seconds | Distinct from `iat` – when the token was issued |
| `amr` | Authentication Methods References: list of authentication methods used | Values describe methods; **do not by themselves establish** assurance level or independence of factors |
| `acr` | Authentication Context Class Reference: identifier of authentication assurance class/context | Meaningful only when client and OP have a **clear contract** on assurance level and assignment rules |
| `iat` | Time the ID token was issued | A new ID token does not necessarily mean the user just re-entered authentication factors |
| `iss`, `aud`, `exp`, `sub` | Issuer, intended client recipient, expiration, subject | Must be validated per ID token/OIDC verification rules |

Example **illustrative ID token payload** after the OP authenticates a user with password and OTP. This is not a real JWT; the application may trust claims only after verifying the token from the configured issuer:

```json
{
  "iss": "https://login.example.com",
  "sub": "user-412",
  "aud": "hr-web-client",
  "iat": 1760000300,
  "exp": 1760003900,
  "auth_time": 1760000000,
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:multi-factor",
  "nonce": "request-bound-random-value"
}
```

Suppose the API returns a new token whose `iat` is 1 hour after login. That **does not prove** the user just passed an MFA step. To check authentication freshness, reference `auth_time` from a trusted OP against the current time and maximum allowed age, rather than inspecting `iat` alone.

`amr=["pwd","otp"]` may record two methods, but if the client and OP have not agreed on how OTP is enrolled/verified, one should not infer an assurance level sufficient for fund transfers or changing recovery keys. `acr` in the example is a **hypothetical system URN**, not a universal standard assurance level across all providers. An API typically **cannot read the ID token directly**, because the ID token's `aud` is the OIDC client, not the API. When an API needs assurance context, the system must have a secure forwarding contract, such as an access token containing claims asserted by the authorization server, token exchange, or session state lookup via a trusted component.

**What not to do:**

- Trust arbitrary headers like `X-MFA: true`, JSON fields like `mfaPassed`, or `auth_time` self-reported by the browser/mobile app.
- Read `amr` from a JWT without verifying signature, issuer, audience, and token type.
- Hardcode `acr` meanings from provider A onto provider B without a shared agreement.
- Treat a newly refreshed access token's `iat`, refresh token usage time, or app reopen time as proof of fresh login.

## 6. Authentication Assurance vs. Authorization Scope

A user may be very strongly authenticated yet **lack permission** to view another person's payroll. Conversely, an access token carrying the `payroll.write` scope by policy may still **lack sufficient authentication assurance** to change a payroll bank account number.

| Security question | Related data/policy | Example |
| --- | --- | --- |
| **Who is logged in?** | Identity `sub` from trusted OP, session state | Employee `user-412` |
| **How strongly authenticated?** | `acr`, `amr`, OP mechanism, assurance policy | MFA/phishing-resistant method per agreement |
| **How recently authenticated?** | `auth_time` and freshness policy | Operation requires re-auth within the last 5 minutes |
| **Which API can the app call?** | `aud`, issuer, token type | `https://api.example.com/payroll` |
| **What can it do?** | Scope/role and API policy | `payroll.read` or `payroll.change-bank-account` |
| **On which data?** | Owner, tenant, business relationship | Only change one's own payroll bank account |

`scope` represents permissions granted to the client/token for resources. `acr`/`amr` relate to **authentication context**. Both types of information require the right **issuer and audience**; they are never interchangeable.

In multi-API systems, `aud` also prevents **token substitution**: a token issued for the Reporting API must not be accepted by the Accounting API merely because the signature is valid and `sub` matches. Every resource server must validate its own audience, issuer, expiration, and permissions.

## 7. Step-Up Authentication: When Initial Login Is Not Enough

**Step-up authentication** requires adding or raising the authentication level when a user performs a sensitive action. **Re-authentication** requires authenticating again to obtain sufficiently fresh evidence, using the same or a different method per policy. The two concepts overlap but are not identical: logging in again with a single password still may not meet a phishing-resistant MFA requirement.

For example, an HR system allows viewing profiles with a regular login session, but **changing a payroll bank account** requires a phishing-resistant method and a sufficiently fresh authentication event.

```mermaid
flowchart TD
    R[POST /payroll/bank-account] --> VT[Validate access token: issuer, audience, expiry]
    VT -->|Invalid| E401[401: valid token required]
    VT -->|Valid| AUTHZ[Check scope, subject, and data permissions]
    AUTHZ -->|Insufficient permissions| E403[403: forbidden]
    AUTHZ -->|Permitted| ASSUR[Check verified authentication context]
    ASSUR -->|Low level or stale auth| STEP[Require step-up at IdP]
    STEP --> NEW[Token/session refreshed after auth]
    NEW --> ASSUR
    ASSUR -->|Sufficient level and freshness| CHANGE[Allow bank account change]
```

A possible design workflow:

1. The API or BFF detects that the token/session is valid but **does not meet the authentication assurance policy** for the operation.
2. The application initiates an OIDC flow to the OP requesting the appropriate context or freshness. OIDC supports `max_age` to request an authentication age limit, `prompt=login` to request re-authentication, and `acr_values` to **request** a specific authentication context.
3. The OP decides how to satisfy it, such as a passkey with user verification or additional MFA, and issues the result per policy.
4. The client validates the new ID token, especially `auth_time` when freshness is required and `acr` when an assurance contract exists, then updates the trusted session/context.
5. The API permits the operation only when **the token or assurance context the API actually trusts** satisfies policy; while still checking scope, data permissions, and transaction replay defenses.

Example OIDC authorization request (abbreviated, parameters formatted for readability and must be URL-encoded in real requests):

```http
GET /authorize?response_type=code
    &client_id=hr-web-client
    &scope=openid%20profile
    &redirect_uri=https%3A%2F%2Fhr.example.com%2Fcallback
    &state=unguessable-state
    &nonce=unguessable-nonce
    &code_challenge=challenge-value
    &code_challenge_method=S256
    &max_age=300
    &acr_values=urn%3Aexample%3Aassurance%3Amulti-factor HTTP/1.1
Host: login.example.com
```

`max_age=300` signals that the client requests an authentication no older than 300 seconds; **this is a protocol request**, and the client must verify the returned result rather than trusting that sending the parameter sufficed. `prompt=login` requests re-authentication, yet **does not automatically enforce MFA**. `acr_values` may only be honored according to the OP's capabilities and configuration; systems need a policy contract, handling for when the OP fails to meet the requested level, and must **deny** the operation when assurance is not met.

OAuth 2.0 also has [RFC 9470](https://www.rfc-editor.org/rfc/rfc9470) describing a signal from a resource server that user authentication at a higher level or greater freshness is needed. Illustrative **HTTP challenge** (used only when the client/authorization server supports this protocol):

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="insufficient_user_authentication",
  acr_values="urn:example:assurance:multi-factor",
  max_age="300"
```

This is a step-up request; **it does not grant additional data permissions**. If the user lacks `payroll.write`, performing MFA again still cannot magically create new scopes or owner/tenant rights.

## 8. An Unexpired Token Does Not Mean Authentication Is Fresh Enough

Consider the following timeline:

| Time | What happened | Correct conclusion |
| --- | --- | --- |
| 09:00 | User enters password + TOTP; OP records `auth_time=09:00` | Authentication matching policy occurred at 09:00 |
| 09:10 | First access token expires; client uses refresh token to get a new token | The new token proves **the session/grant is still accepted**, not fresh MFA at 09:10 |
| 11:30 | Client still has a session and wants to change payroll bank account | Must evaluate **authentication freshness**, regardless of whether the current access token has expired |
| 11:31 | OP requires additional authentication and issues a new result | Proceed only after validating the new result and operation permissions |

**Access token TTL**, **session idle timeout**, **absolute session timeout**, **refresh token lifetime**, and **maximum authentication age** are distinct time boundaries. They must be designed consistently but must never substitute for one another.

A self-contained JWT access token embeds claims at issuance time. If permissions, account lock status, or required assurance change, an old token may still validate until `exp` if there is no status check/revocation mechanism. Therefore, for sensitive business operations, systems may need to look up current session/policy state or apply short TTLs, revocation lists, introspection, session-managing gateways, or appropriate token exchange.

## 9. JWT, Opaque Tokens, and Trustworthiness of Authentication Claims

A resource server may receive a **JWT access token** or an **opaque access token**, but must never interpret a `mfa=true` value inserted by the client into an arbitrary string.

### 9.1. For JWT access tokens

The API must validate at minimum according to the token profile/contract:

1. The token arrives via an allowed channel, typically `Authorization: Bearer ...` over HTTPS.
2. The signature is valid using keys of the **preconfigured issuer**; the algorithm is in an allowlist, rejecting `alg=none` or keys fetched from untrusted locations referenced by the token itself.
3. `iss`, `aud`, `exp`, `nbf`, and token type/profile match the API. `iat` is checked when policy requires.
4. Scope/role is sufficient to **consider** the endpoint, followed by checks against actual data permissions such as owner and tenant.
5. If the API needs MFA assurance/freshness, use only claims/context confirmed by a trusted issuing component **and** carrying agreed semantics.
6. If the token uses DPoP or mTLS, verify proof-of-possession of the key/certificate and binding to the exact request; do not simply read a `cnf` claim and allow through.

Example pseudocode for a sensitive endpoint:

```text
access = verifyAccessToken(
    request.Authorization,
    issuer = "https://login.example.com",
    audience = "https://api.example.com/payroll",
    allowedAlgorithms = ["RS256"],
    trustedIssuerKeys = configuredJwks
)
if access is invalid:
    return 401

if "payroll.change-bank-account" not in access.scopes:
    return 403

if !policy.canChangeOwnBankAccount(access.sub, request.employeeId):
    return 403

authentication = getTrustedAuthenticationContext(access, serverSession)
if !policy.hasRequiredAssurance(authentication.acr):
    return requireStepUp()
if now() - authentication.auth_time > policy.maxAuthenticationAge:
    return requireFreshAuthentication()

return changeBankAccountWithTransactionProtections(request)
```

In the pseudocode, `getTrustedAuthenticationContext` is a **system-specific contract**: it may rely on claims issued by the OP/AS inside the access token or look up a trusted backend. This function must **not** read self-asserted information from the request. `auth_time` must be tied to the right subject's authentication and session context; APIs must not assume every OAuth provider includes these claims in access tokens.

### 9.2. For opaque access tokens

Opaque tokens cannot be parsed directly by the API to extract MFA claims. The API must rely on introspection or state lookup from a trusted component, confirming `active=true`, issuer/audience, and permissions per contract. If authentication assurance is not present in the introspection response, **another trusted assurance propagation/lookup mechanism** is required rather than inferring assurance from the token simply being active.

Caching introspection responses can introduce revocation latency and delay assurance updates. Systems handling high-risk operations should size cache lifetimes around actual revocation/state-change requirements, not purely performance optimization.

## 10. Do Authentication Factors Protect Tokens After Login?

MFA reduces the likelihood of an attacker logging in using a single compromised factor, yet **does not automatically prevent reuse of stolen tokens or sessions**. This is the difference between **protecting token issuance** and **protecting token usage**.

| Scenario | Where does MFA help? | Post-login controls needed |
| --- | --- | --- |
| Attacker knows the password | MFA can block login with password alone | Phishing resistance, account recovery controls, anomaly monitoring |
| XSS reads bearer token in an SPA | Prior MFA **does not** stop token reuse | Minimize JS token storage, CSP/XSS defense, short TTL, BFF where suitable |
| Session cookie hijacked via malware | Attacker can impersonate the session without re-entering OTP | `HttpOnly`, `Secure`, `SameSite` cookies, session binding/monitoring, step-up for sensitive actions |
| Refresh token stolen | Attacker may attempt to obtain new access tokens | Refresh token rotation, reuse detection, token family revocation, session time limits |
| API accepts wrong-`aud` token | MFA does not fix resource validation bugs | Validate issuer, audience, token type, signature, scope, and object permissions |
| Attacker replays bearer access token | MFA does not bind the token to the original sender | TLS, short-lived access tokens, monitoring, DPoP/mTLS where appropriate |

### 10.1. Web: cookies and browsers

In a **backend-for-frontend (BFF)** architecture, the backend holds access/refresh tokens while the browser receives a session cookie. Cookies should carry appropriate `Secure`, `HttpOnly`, `SameSite` attributes and minimal host/path scope; where possible use the `__Host-` prefix correctly (no `Domain`, `Path=/`, `Secure`). After login/step-up, consider **rotating the session ID** to mitigate session fixation. State-changing operations require CSRF protection (tokens, Origin checks, or suitable controls); XSS must still be prevented because malicious script in the page can make unauthorized requests using the session.

In pure-frontend SPAs, tokens stored in `localStorage`/`sessionStorage` can be read by malicious script during XSS. Keeping access tokens in memory reduces persistence, though it does not eliminate XSS. PKCE protects the authorization code, **not the issued access token**.

### 10.2. Mobile: protecting long-lived credentials

iOS/Android apps are **public clients** and cannot safely embed a shared `client_secret` inside the app bundle. Typically they use Authorization Code + PKCE with the **system browser**, strictly validated redirect URIs, then store refresh tokens/long-lived credentials in Keychain/Keystore and keep access tokens in memory when possible. Local locking with fingerprint/PIN can restrict reuse of stored credentials after the user leaves the device, but does not mean the OP re-authenticated the user or updated `auth_time`.

On logout, the system should clear local credentials, revoke refresh tokens/server sessions, and have a policy for still-unexpired access tokens. Simply clearing UI state or in-memory tokens **does not invalidate copies of tokens already stolen by an adversary**.

### 10.3. Sender-constrained tokens are not user MFA

DPoP and mTLS can bind an access token to a key or certificate for which the client must prove possession when calling the API. This reduces the risk of another party using a **copied token** without the corresponding key. However, client proof-of-possession **does not by itself prove the user authenticated with two factors**, and does not replace `acr`/`auth_time` when business logic demands re-authentication.

## 11. Refresh Tokens, Timeouts, and Risks of Overly Long Sessions

An initially strong MFA session can still persist too long if refresh tokens are renewed indefinitely. Distinguish:

- **Access token lifetime:** how long the API may accept an access token per contract.
- **Refresh token lifetime/rotation:** how long and under what conditions the client may request new access tokens.
- **Idle timeout:** session limit when the user is inactive for an extended period.
- **Absolute timeout:** limit on total session duration regardless of activity.
- **Authentication freshness:** age of an authentication event satisfying specific assurance, evaluated via trusted `auth_time` or IdP session state.

**Refresh token rotation** replaces the refresh token on every successful use, invalidates the previous one, and can detect reuse of an old token. Upon detecting **reuse**, the authorization server can revoke the related refresh token group (token family), terminate the session, and require re-login. Concurrent refreshes must be handled to avoid false positives caused by race conditions.

For self-contained JWT access tokens verified offline by APIs, **revoking a refresh token does not automatically and immediately revoke unexpired access tokens**. When immediate blocking is required, design session-state checks/denylists/introspection, shorten TTLs, or add another server-side mechanism. For opaque tokens, introspection can reflect revocation status, subject to caching behavior.

**Example:** an employee authenticated with a passkey at 08:00. Throughout the day the app uses a refresh token to obtain access tokens multiple times. By 16:00, a new token may still allow viewing low-sensitivity data per policy, yet changing bank details may demand a fresh authentication event. A new access token issued at 15:59 **is not proof** of re-auth at that time.

## 12. Account Recovery and Changing Authentication Factors

An MFA policy is only as strong as **its weakest recovery path**. If a user registers a security key yet can replace it by answering guessable security questions, an attacker can bypass MFA. Therefore, adding/removing authenticators, switching devices, changing passwords, resetting accounts, or disabling MFA must generally be treated as high-risk operations.

A sound workflow requires:

1. **Protecting new factor enrollment:** require a valid session and sufficiently recent authentication at the appropriate level; confirm new device/key additions via an already trusted channel when needed.
2. **Protecting recovery:** use single-use recovery codes or controlled identity recovery procedures, limit attempts, write audit logs, and notify on critical changes.
3. **Incident response:** lock or remove lost authenticators, revoke associated sessions/refresh tokens, and address unexpired access tokens via available mechanisms.
4. **Anomaly monitoring:** detect new authenticator registrations, logins from unknown devices, refresh token reuse, MFA fatigue, and OTP relaying.
5. **Preventing privilege escalation:** do not allow a stolen cookie/token to self-enroll a new factor solely because the session is active; require step-up based on fresh evidence and proper policy.

Do not store OTP codes, TOTP shared secrets, unprotected recovery codes, or raw tokens in logs/analytics. Systems should design support workflows for users who lose authenticators while maintaining appropriate identity-proofing standards.

## 13. Authentication Factors in Service-to-Service: A Different Case

When `inventory-service` calls `pricing-api` using OAuth 2.0 **Client Credentials grant**, there is typically **no human entering a password, OTP, or fingerprint**. The authorization server authenticates the **client/workload** using a protected secret, mTLS, private-key JWT, or workload identity/managed identity, and issues an access token with the appropriate audience and scopes.

```mermaid
sequenceDiagram
    participant I as inventory-service
    participant AS as Authorization server
    participant P as pricing-api
    I->>AS: client_credentials + workload authentication
    AS-->>I: Access token (aud=pricing-api, scope=prices.read)
    I->>P: GET /prices + access token
    P->>P: Verify token, scope, service identity, and policy
    P-->>I: Permitted prices
```

This is **client/workload authentication**, with no `auth_time` of a human who just performed MFA. Do not assume every token represents a user or that `sub` is always a user ID. If a backend acts **on behalf of a user** and the transaction requires user assurance, design valid delegation/token exchange/on-behalf-of flows, propagate trusted subject/assurance info, and enforce corresponding policies. Do not forward a token meant for API A directly to API B when the audience is invalid.

Keys or certificates used for workload authentication are also critical credentials: manage via a secret manager or workload identity, rotate, restrict permissions, and never commit to source code, CI logs, or container images.

## 14. Three Design Analysis Scenarios

### Scenario A: Account takeover despite MFA

An employee logged in with password + TOTP. The browser received a session cookie. An XSS vulnerability allowed malicious script to call the email-change endpoint right inside the authenticated session. Because the attacker **is operating within a valid session context**, prior MFA alone is insufficient to block the operation. Fix XSS, enforce authorization, require re-authentication for critical changes, confirm transactions, and revoke sessions showing signs of compromise.

### Scenario B: Fresh token, stale assurance

A mobile app was issued a refresh token after the user logged in with a passkey. Six hours later, the app successfully refreshes an access token and requests a money transfer. The API must not infer from the access token's `iat` that the user just authenticated with a passkey. It must check trusted context and demand step-up/re-auth if the transaction's freshness limit is exceeded.

### Scenario C: Has scope, still lacks permission

An API receives a properly signed JWT access token with `aud=orders-api`, `scope=orders.read`, and qualifying `acr`. The client sends `GET /orders/42`, but order 42 belongs to a different tenant. The API must reject it (typically 403 or 404 to avoid disclosing existence). **Strong MFA and a valid token do not bypass owner/tenant checks.**

## 15. Checklist When Designing Authentication and Tokens

Before deploying to production, clearly verify:

1. **Factors:** Which authentication factors does login rely on? Are they genuinely independent? How phishing-resistant are they? Do recovery paths weaken the MFA requirement?
2. **Authenticating party:** Which component checks factors, protects authenticator enrollment, and records authentication events? Who is allowed to assert `acr`, `amr`, and `auth_time`?
3. **Sessions/tokens:** Do browsers/apps/services receive session cookies, ID tokens, access tokens, or refresh tokens? Who validates each type? Where are they stored and when do they expire?
4. **Trust boundaries:** Does the API verify issuer, audience, token type, signature/introspection, timestamps, scope, and owner/tenant permissions? Does it mistakenly trust self-reported client headers/claims?
5. **Step-up:** Which operations require stronger or fresher authentication? Which assurance policy do the OP and API share, and how is compliance proven?
6. **Session termination:** What happens on logout, account lock, factor change, or suspected token compromise to sessions, refresh tokens, and unexpired access tokens?
7. **Post-login defenses:** Are XSS, CSRF, token theft/replay, refresh reuse, session fixation, and object-level privilege abuse adequately controlled?

Rule to remember: **authentication factors prove identity or account control at the time of authentication; tokens/sessions issued afterward maintain a bounded trust relationship.** API security requires both layers: understanding **which authentication event occurred** and verifying **to whom the current credential was issued, for what purpose, on which resource, and until when**.

## References

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) – ID token, `auth_time`, `acr`, `amr`, `max_age`, `prompt`, `acr_values`.
- [RFC 8176 – Authentication Method Reference Values](https://www.rfc-editor.org/rfc/rfc8176) – `amr` values and semantics.
- [RFC 6749 – The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749) – Roles, grants, and access tokens.
- [RFC 7636 – Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636) – Protecting authorization codes.
- [RFC 8252 – OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252) – OAuth flows for mobile/native apps.
- [RFC 9068 – JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068) – JWT access token contract.
- [RFC 9470 – OAuth 2.0 Step Up Authentication Challenge Protocol](https://www.rfc-editor.org/rfc/rfc9470) – Step-up signaling from resource servers.
- [RFC 9449 – OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449) – Binding tokens to sender keys.
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700) – Current OAuth security practices.
- [W3C Web Authentication: WebAuthn](https://www.w3.org/TR/webauthn-3/) – Authentication using public-key credentials and authenticators.
