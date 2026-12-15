# Identity tokens and login credentials

When a user clicks **"Sign in with company account"**, the application may receive an **ID token** containing `sub`, `iss`, `aud`, and information related to the authentication event. That **does not mean the application received the user's password**, nor does it mean the ID token can be used to call every API. To design authentication and authorization systems properly, separate:

1. **Login credentials:** proof the user presents to the identity system, such as a password, passkey, or MFA response.
2. **ID token (OpenID Connect):** the user authentication result issued by an **OpenID Provider** to a specific **OIDC client**, in the form of a verifiable token.
3. **Access token:** a credential issued for the client to access a **resource server/API** within defined permission boundaries and intended recipients.

This lesson belongs to the **Token types** group of the token security module, focusing on the relationship between **ID tokens, user identity, login flows, and session lifecycles** in OAuth 2.0/OpenID Connect (OIDC). At the same time, it clarifies requirements for validating claims, audience, storage, preventing token theft/replay, and avoiding token misuse.

## 1. What exactly is an "Identity token"?

In the context of **OpenID Connect Core 1.0**, the standard name commonly used is **ID token**. It is a **JWT** containing **claims about a user authentication event** issued by an **OpenID Provider (OP)** and sent to a **Relying Party (RP)/OIDC client**. The ID token helps the RP determine:

- **Who was authenticated by the OP?** The `sub` claim identifies the user subject within the issuer's identifier namespace.
- **Who issued the proof?** The `iss` claim identifies the OP/issuer.
- **Which application is the proof intended for?** The `aud` claim must include the `client_id` of the receiving RP.
- **Until when is the token valid?** `iat` and `exp` represent the issued-at and expiration timestamps.
- **When and how did authentication happen?** Context-dependent claims like `auth_time`, `acr`, and `amr` can describe the time, assurance class, and authentication method.

**An ID token serves identity authentication for the client.** It is **not** a password, OTP code, refresh token, session ID, and **not** the access token that a resource server typically requires.

An ID token is normally signed as a **JWS**; some OIDC configurations also use **JWE** for encryption. **Signed JWTs are not encrypted by default**: claims in the payload are usually readable via Base64url decoding. Therefore, do not put passwords, OTPs, secret keys, or unnecessary sensitive data in an ID token.

### 1.1. Who trusts whom?

| Component | Role | What can be trusted after proper validation |
| --- | --- | --- |
| **End user** | Person performing login | Authentication result at the OP, per the method and policy applied by the OP |
| **OpenID Provider (OP)** | Authenticates the user, issues ID tokens | Signs/issues tokens and provides metadata/public keys to the client |
| **OIDC client (RP)** | Application wanting to sign in the user | Only trusts the ID token after full validation and binding to the initiated login session |
| **Resource server/API** | Protects resources | Trusts **access tokens** with valid issuer/audience/permissions; does not use ID tokens as API passes |

Even when the OP and API belong to the same company, **the token's intended recipient still matters**. An ID token intended for RP `portal-web` is not automatically valid when sent to `payments-api`.

## 2. What are login credentials and where do they live?

"Login information" in practice can refer either to **credentials used to prove identity** or to **profile data of a logged-in user**. These two meanings must be distinguished:

| Concept | Examples | Function | Should it go into an ID token? |
| --- | --- | --- | --- |
| **Login credential** | Password, OTP code, private key for passkey | Helps the OP authenticate the user | **No** — never put secret values in tokens |
| **Authentication event** | User authenticated at 10:00 using an accepted method | Describes a successful authentication event | Can be represented via `auth_time`, `acr`, `amr` |
| **Identity claims** | `sub`, `name`, `preferred_username`, `email`, `email_verified` | Identifies and displays user information | May be included per scope, issuance policy, and consent |
| **Application session** | Session ID in a cookie pointing to a server-side session | Maintains logged-in state in the application | Separate mechanism; not identical to an ID token |
| **Authorization claims** | Scope, role/permission, tenant | Supports authorization decisions when sourced and defined reliably | Must not be treated automatically as API permissions just because they appear in an ID token |

For example, a user uses a **passkey/WebAuthn**: the browser/device creates a signature over a challenge during the authentication flow; **the private key never needs to leave the device**. The OP verifies the response and may issue an ID token to the client. The ID token is **not a copy** of the passkey or raw WebAuthn assertion.

With password + OTP login, the OP verifies them under its own protocol/policy. The OIDC client typically only sees the **result of the authentication event**, without needing to know or store the user's password/OTP.

### 2.1. Client ID and client secret are not user login credentials

An OAuth client can prove the **application's** identity to the OP/authorization server using `client_secret`, `private_key_jwt`, or mTLS when exchanging an authorization code. That is **client authentication**. It differs from **user authentication**, where the OP checks the user's password, passkey, or MFA.

A public application like a SPA/mobile app can use **Authorization Code + PKCE** without a client secret; lacking a secret **does not prevent users from logging in via OIDC**. `client_id` is a public identifier of the application, not a user password, and does not by itself prove the client has been authenticated.

## 3. How does an ID token differ from an access token, refresh token, and session?

| Type | Purpose | Intended recipient | Contents/format | Proper usage |
| --- | --- | --- | --- | --- |
| **ID token** | Conveys info about **user authentication** to the RP | **OIDC client** whose `client_id` is in `aud` | JWT with OIDC claims | Validate ID token to establish/evaluate login at the client |
| **Access token** | Authorizes the client to call permitted resources | **Resource server/API** matching `aud` | JWT or opaque | Sent per protocol, typically `Authorization: Bearer ...`; API verifies permissions |
| **Refresh token** | Requests new access tokens within the grant | **Authorization server/token endpoint** | Usually opaque; optional | Protect carefully, rotate/revoke per policy |
| **Session ID** | Looks up application or OP login session | Server owning the session | Typically a random opaque string | Browser may send via `Secure; HttpOnly` cookie |
| **Login credential** | Proves user identity to the OP | Login system/IdP | Password, passkey assertion, OTP... | Only used in the proper authentication flow; not sent to APIs as an access token |

Role diagram:

~~~mermaid
flowchart LR
    U["User"] -->|"Password / passkey / MFA"| OP["OpenID Provider"]
    OP -->|"ID token: aud = client_id"| C["OIDC client / RP"]
    OP -->|"Access token: aud = API"| C
    C -->|"Authorization: Bearer access_token"| API["Resource server / API"]
    C -->|"App session cookie (if any)"| B["Browser"]
    B -->|"Session cookie"| C
    OP -->|"Refresh token (if issued)"| C
~~~

In a backend-for-frontend (BFF) deployment, OAuth tokens can be kept on the backend while the browser only holds a session cookie. In a SPA/native app, the client performs the token exchange itself using flows designed for public clients; token storage must account for the environment and risks.

**Do not use an access token to infer OIDC login just because the token has `sub`**, unless following an explicitly designed authentication protocol/profile. Similarly, **do not send an ID token as a Bearer token to an API**: even with a valid signature, an ID token typically has the **OIDC client** as its audience, not the API, and does not properly represent API authorization scopes.

## 4. When is an ID token issued? The Authorization Code + PKCE flow

Suppose an application `portal-web` wants users to log in via `https://login.example.com`:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant C as portal-web (OIDC client)
    participant OP as OpenID Provider / AS
    participant API as Resource API
    U->>B: Select Sign In
    B->>C: GET /login
    C-->>B: Redirect /authorize (openid, state, nonce, PKCE)
    B->>OP: Authorization request
    OP->>U: Request identity proof per policy
    U-->>OP: Complete password / passkey / MFA
    OP-->>B: Redirect to callback with authorization code + state
    B->>C: Send callback code and state
    C->>C: Verify state, retrieve transaction code_verifier
    C->>OP: POST /token with code, code_verifier; client auth if needed
    OP-->>C: ID token + access token (possibly refresh token)
    C->>C: Validate ID token and link user to app account
    C-->>B: Set app session cookie if using backend
    C->>API: Access token with proper audience and scope
    API-->>C: Data per permission policy
~~~

### 4.1. Requiring `scope=openid` to make it OIDC

Example authorization request (wrapped across lines for readability; in actual HTTP it is a single URL):

~~~text
GET https://login.example.com/authorize
  ?response_type=code
  &client_id=portal-web
  &redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback
  &scope=openid%20profile%20email
  &state=<random-state>
  &nonce=<random-nonce>
  &code_challenge=<S256-challenge>
  &code_challenge_method=S256
~~~

- `scope=openid` makes the request follow **OpenID Connect**; an OAuth 2.0 request with only regular API scopes **does not automatically return an ID token**.
- `state` helps the client match the authorization response to the initiated request; it must be generated unpredictably, stored/bound properly, and verified at callback.
- `nonce` binds the received ID token to the prior authentication request. With Authorization Code Flow, `nonce` can be used; **if sent, it must match the `nonce` claim in the ID token**. In other flows, `nonce` may be mandatory per OIDC.
- PKCE's `code_challenge`/`code_verifier` help prevent authorization code theft; they **do not replace** ID token validation or prove the user authentication method.
- `redirect_uri` must match registration and be bound to the code; do not accept callbacks from arbitrary addresses.

### 4.2. Exchanging tokens over a server-to-server channel when a backend exists

Abbreviated token request example:

~~~http
POST /token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <confidential-client-credentials>

grant_type=authorization_code&code=<one-time-code>&redirect_uri=https%3A%2F%2Fportal.example.com%2Fcallback&code_verifier=<original-verifier>
~~~

In a confidential client configuration, `Authorization: Basic` contains the **application's** client credentials, not the user's password. Public clients typically do not send a client secret and must still have their code, PKCE, redirect URI, and grant conditions checked by the AS.

**Illustrative** response example, with all tokens as placeholders:

~~~json
{
  "access_token": "<access-token-for-api>",
  "token_type": "Bearer",
  "expires_in": 900,
  "id_token": "<signed-oidc-id-token>",
  "scope": "openid profile email"
}
~~~

In practice, the OP may also provide a `refresh_token` when the flow, client type, and policy allow. Do not assume every OIDC login always includes a refresh token or always includes all profile claims in the ID token.

## 5. Reading an ID token's contents accurately

Suppose after decoding the **payload for inspection** (insufficient for verification), we see:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "user-4f7a1",
  "aud": "portal-web",
  "exp": 1795411200,
  "iat": 1795410600,
  "auth_time": 1795410300,
  "nonce": "<random-nonce>",
  "acr": "urn:example:acr:passkey",
  "amr": ["webauthn"],
  "name": "Linh Nguyen",
  "email": "linh@example.com",
  "email_verified": true
}
~~~

This is **not a valid signed JWT**; it is merely JSON for discussing claims. The Unix timestamps are illustrative numbers; they only carry meaning when verified against real time and a valid signing key.

| Claim | Requirement | Accurate understanding |
| --- | --- | --- |
| `iss` | Required | Issuer of the ID token. Match exactly against the configured OP; **never trust a URL self-reported by the request**. |
| `sub` | Required | User subject identifier within the issuer's context; use together with `iss` as the account-linking key. |
| `aud` | Required | Audience containing the RP's `client_id`; can be a string or an array. |
| `exp` | Required | Token is no longer acceptable after this timestamp, aside from a very small policy-defined clock skew allowance. |
| `iat` | Required | Timestamp when the ID token was issued; **not when the user last entered an authentication factor**. |
| `auth_time` | Conditional | Timestamp when the OP actively authenticated the user; must be checked when using `max_age` or requiring recent authentication. |
| `nonce` | Flow/request-dependent | Match against the nonce sent in the authorization request if present; binds the token to the transaction. |
| `acr` | Optional/policy | Authentication Context Class Reference, system-defined value; there is no universal strong/weak ordering across all issuers. |
| `amr` | Optional/policy | Authentication Methods References used; e.g., OTP, passkey... per OP semantics. |
| `azp` | Conditional | Authorized party; must be checked when applying OIDC rules for multiple audiences. |
| `name`, `email` | Optional | Profile info; may change or be absent, should not be used as a stable ID. |
| `email_verified` | Optional | OP asserts it verified the email per its process; does not guarantee the email is immutable or that the user has all permissions. |

### 5.1. `sub` is more important than email for linking accounts

Suppose an application stores users under the key `email = linh@example.com`. Later, that email changes ownership, or another IdP presents the same address. If the application auto-links purely based on email, it may **wrongfully grant access to the account**.

Federated login keys should be based on the **verified `(iss, sub)` pair**, for example:

~~~text
issuer  = https://login.example.com
subject = user-4f7a1
localAccountId = 6842
~~~

`sub` is defined to be unique and never reassigned **within the issuer's scope**. It may be a **pairwise subject identifier**, meaning the same user has different `sub` values across different clients/sectors to protect privacy. Do not compare `sub` values from two different issuers as if they share one identifier space.

If linking multiple accounts/IdPs is needed, there must be a **dedicated account linking workflow** with appropriate ownership verification. `email_verified=true` can be a signal, but is **not sufficient on its own** to merge accounts containing sensitive data.

### 5.2. `acr`, `amr`, and `auth_time` do not mean access permissions

An ID token stating `amr=["pwd","otp"]` can indicate which methods were used, but the level of assurance depends on the OP's implementation and policy. A specific `acr` carries meaning only when the RP and OP have agreed on what that context requires.

If a sensitive transaction requires **step-up authentication**, the application can request `max_age` or `acr_values` in the authorization request. Afterward, it must inspect the actual `auth_time`/`acr` values; **do not infer "just did MFA" purely from the token's `iat` or `exp`**.

`scope`/`roles` claims, if present in an ID token via vendor extensions, **do not automatically become API access policy**. APIs need an access token with the right audience and checks on scope, tenant, ownership, and resource policy.

## 6. Secure ID token validation process

**Decoding a JWT is just reading data; validation is what produces trustworthy proof.** An application must not grab `sub`, `email`, or `role` from an unverified payload and create a user session.

### 6.1. Technical checklist for OIDC clients

1. **Pin the trusted issuer** for the initiated login flow. Fetch metadata from the configured OP's discovery endpoint using HTTPS and enforce controls against issuer mix-up.
2. **Fetch trusted verification keys** from the issuer's JWKS per controlled metadata; do not download keys from an arbitrary URL specified by an untrusted token/header.
3. **Verify signature/encryption and algorithm** matching client/OP configuration. Do not accept `alg=none` or arbitrarily switch algorithms just because the JWT header says so; select the key matching `kid` from the issuer's JWKS.
4. **Match `iss`** exactly against the expected issuer.
5. **Match `aud`** to ensure it contains the RP's `client_id`. If the token has multiple audiences, apply OIDC `azp` validation rules; if `azp` is present, verify it matches the client per profile requirements.
6. **Check timestamps**: `exp` has not passed, `iat` is reasonable; check `auth_time` when policy requires. Allow only small, strictly bounded clock skew.
7. **Check `nonce`** against the value bound to the authorization request session if a nonce was sent; use comparison and single-use management per policy.
8. **Check flow-specific bindings**: e.g., `at_hash`/`c_hash` linking hashes when required by the OIDC flow/profile. Do not blindly apply one flow's rules to all flows.
9. **Link the user via verified `(iss, sub)`**, then apply login policies, account status, tenant, and re-authentication requirements if needed.
10. **Create an appropriate application session** if the architecture uses sessions; configure cookie and lifecycle independently of ID token expiration.

For JWE ID tokens, the client must decrypt with the appropriate key and still satisfy authentication/claims validation requirements per configuration. Using a battle-tested OIDC library helps handle complex cases properly, such as key rotation, algorithm validation, and flow variants.

### 6.2. Illustrative backend pseudocode

The snippet below illustrates the **validation order**, not raw JWT handling code. The `oidcLibrary.validateIdToken` call represents a trusted OIDC library already configured with issuer, client ID, and verification keys:

~~~java
// Pseudocode: the library must validate signature, iss, aud, exp,
// alg/kid, nonce, and OIDC flow requirements before returning a result.
VerifiedIdToken verified = oidcLibrary.validateIdToken(
    tokenResponse.idToken(),
    trustedIssuerConfig,
    clientId,
    loginAttempt.expectedNonce()
);

// Use only verified information.
String externalAccountKey =
    verified.issuer() + "|" + verified.subject();

// Application policy must decide whether the account is active,
// whether the user may sign in, or whether step-up is needed.
LocalUser user = accountRepository.findByExternalIdentity(
    verified.issuer(), verified.subject()
);
if (user == null || !user.isEnabled()) {
    throw new LoginDeniedException();
}

applicationSession.createFor(user.id());
~~~

**Do not** implement this as:

~~~java
// WRONG: parse payload and trust email/sub to sign in.
String email = decodeJwtPayload(idToken).get("email");
loginAs(email);
~~~

An attacker can forge a JSON payload with someone else's email if the application skips verifying the signature, issuer, audience, nonce, or token lifetime.

## 7. Fetching additional data from the UserInfo endpoint

An ID token must contain the minimum required claims; it does not necessarily contain all of `name`, `picture`, `address`, `phone_number`, or `email`. OpenID Connect provides the **UserInfo endpoint** for the client to retrieve user claims it is authorized to access.

~~~http
GET /userinfo HTTP/1.1
Host: login.example.com
Authorization: Bearer <access-token-authorized-for-userinfo>
~~~

Example returned data:

~~~json
{
  "sub": "user-4f7a1",
  "name": "Linh Nguyen",
  "email": "linh@example.com",
  "email_verified": true
}
~~~

When using UserInfo, the client **must verify that `sub` in the response matches the `sub` of the verified ID token exactly**. Otherwise, the client could attach one person's profile to another person's session. UserInfo may have signing/encryption mechanisms per configuration; if not, TLS and retrieval channel protection are critical.

OIDC scopes such as `profile`, `email`, `phone`, and `address` describe requested claim groups. The client must still respect consent, OP policy, and the possibility of missing claims; **requesting a scope does not guarantee every claim is always returned**.

Do not treat profile data as equivalent to permissions:

- `email_verified=true` states email status per the OP; it does not prove the user is an administrator.
- `name` and `preferred_username` can change; do not use them as security primary keys.
- `picture` or profile URLs are external data; guard against untrusted content when displaying them.
- A `role` from a custom claim only carries meaning when the system has defined its source, intended recipient, and specific authorization rules.

## 8. After validating the ID token, how does the login session work?

The ID token is normally used **at the session-creation / identity-assertion boundary**, while subsequent requests do not necessarily need to send the ID token. There are two common models:

### 8.1. Website with a backend and session cookies

After the backend validates the ID token, the application can create a server-side session and set a cookie:

~~~http
HTTP/1.1 302 Found
Location: /dashboard
Set-Cookie: __Host-app-session=<random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

Subsequent browser requests send the session cookie per policy. The backend **looks up the session and checks permissions** for each operation. The ID token does not need to be sent on every request; nor should the server confuse cookie expiration, ID token expiration, and session expiration.

In the example, the `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain`; `HttpOnly` prevents JavaScript from reading the cookie directly, but **does not prevent all XSS**. Automatically sent cookies can still pose **CSRF** risks; `SameSite`, CSRF tokens, or appropriate Origin checks are required.

### 8.2. SPA or native app

The client can receive and process the ID token to build user state, but should not treat the JWT as a public profile database or API access key. In a SPA, tokens in `localStorage` can be read by malicious JavaScript via XSS; keeping tokens in memory reduces persistence, though it is not immune to active XSS.

Mobile apps should use appropriate platform secure storage (such as OS key/credential stores), system-browser login flows, and Authorization Code + PKCE. For web apps needing to reduce exposure of OAuth tokens to JavaScript, a **BFF** managing tokens on the backend is worth considering.

## 9. Lifecycle: login, refresh, step-up, logout, and revocation

A common mistake is treating the ID token's `exp` as the "login session lifetime." In reality, there are **multiple independent clocks**:

| Clock/state | Representation | Effect when expired or revoked |
| --- | --- | --- |
| **ID token** | `exp` | Cannot use that token to verify a new login after expiration; does not automatically delete an already-established app session |
| **Authentication event** | `auth_time`, `acr` | May be too old/insufficient for step-up, even while the session and access token remain valid |
| **Access token** | `exp` or introspection status | API rejects expired/invalid tokens; does not dictate the entire RP session |
| **Refresh token / grant** | AS policy | Cannot request new tokens if the refresh token is revoked; old access tokens may still be valid |
| **Application session** | Server-side expiry, session revocation, cookie | App requests are no longer accepted once the server session is invalidated |
| **SSO session at OP** | OP cookie/session | Affects subsequent authorization requests; does not automatically log out every RP session |

### 9.1. Refresh tokens do not create a new user authentication event

When a client uses a refresh token to obtain a new access token, the AS may not require user interaction. Therefore, **the `iat` of the new token must not be used in place of `auth_time`** to conclude the user just re-authenticated. If an operation requires "authenticated within 5 minutes," the client must perform an appropriate re-authentication/step-up flow and check fresh evidence.

### 9.2. Application logout and SSO logout

**Local logout** typically invalidates the application's session and deletes the corresponding cookie. **Logout at the OP** can be a separate process; across multiple RPs, logging out of one application does not automatically log out of all of them.

OIDC logout mechanisms such as RP-Initiated Logout/Front-Channel/Back-Channel have their own requirements. In some flows `id_token_hint` is used to hint the login session to the OP during logout, which **does not turn the ID token into an access token or refresh token**. Still-valid tokens and other sessions must be handled according to actual revocation/logout policies.

### 9.3. What if an ID token is stolen?

ID tokens can contain private identifying info and, in flawed implementations, be used for **replay** to establish unauthorized sessions. You must:

1. Exchange tokens only over HTTPS and trusted endpoints; keep ID tokens out of URLs/logs/analytics or error messages.
2. Protect callbacks with `state`, PKCE, and `nonce` per flow; prevent a token from one login attempt from being used in another login attempt.
3. Verify issuer, audience, signature, timestamps, and claims before creating a session; bind to a valid authorization transaction.
4. Apply storage limits, session lifecycles, and monitoring; consider revoking sessions if account/credential compromise is detected.
5. Minimize identifying claims in the token; encrypt if content confidentiality is required and supported by the profile/OP.

**A JWS signature prevents altering a token without the signing key**, but it does not make the token confidential or stop someone from resending a valid copy. Client bindings, nonces, and session management help reduce the risk of out-of-context usage.

## 10. Common security mistakes

### 10.1. Accepting an ID token from another application

Suppose an ID token has `aud=mobile-app`, while the web portal has `client_id=portal-web`. If the portal only checks the signature and skips audience validation, it could accept a token **not intended for it**.

**Right way:** verify that `aud` contains the expected client ID, and handle `azp` where applicable. A token with a valid signature but wrong `aud` must be rejected.

### 10.2. Using an ID token to call an API

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <id-token-aud-portal-web>
~~~

**Wrong:** ID tokens are created for RPs to verify login events. APIs must require an **access token** with the proper audience, verifying issuer, signature/introspection, scope/permissions, and ownership. Accepting ID tokens at an API introduces **token substitution** risk.

### 10.3. Only decoding the payload and trusting `email` or `role`

**Wrong:** Base64url contents of a JWT can be read and forged arbitrarily if signature checks are skipped. Even a verified ID token does not turn `email` into a permanent identifier key, nor turn a custom `role` into permissions on every API.

**Right way:** full OIDC validation, `(iss, sub)` account key, checking roles/permissions in the resource-owning system.

### 10.4. Not matching `nonce` or `state`

**Wrong:** an ID token belonging to a different login attempt could be attached to an active login flow if the client fails to bind the response and token to the initiated request. Skipping `state` checks can also introduce login CSRF risks.

**Right way:** generate unpredictable values, store them securely per transaction, verify the callback and `nonce` in the ID token when sent; invalidate used or expired transactions.

### 10.5. Accepting signing keys from untrusted token headers

**Wrong:** automatically downloading keys from a URL inside a JWT header supplied by an attacker can cause the application to verify the signature with the attacker's key. Matching `kid` alone without pinning the issuer/JWKS is also unsafe.

**Right way:** obtain JWKS from the **configured issuer**, restrict algorithms/key types, and handle `kid` and rotation using a vetted library.

### 10.6. Auto-linking accounts by email

**Wrong:** two different OPs both return `email=linh@example.com`; the application auto-merges into an existing account purely by email. This can create account takeover vulnerabilities if the email no longer belongs to the same person or verification processes differ.

**Right way:** `(iss, sub)` is the external identity key; linking additional accounts requires independent action/verification and an audit trail.

### 10.7. Treating an unexpired token as recently authenticated

**Wrong:** the ID token's `exp` is still valid, yet `auth_time` was hours ago; a password change operation requires re-authentication within 5 minutes.

**Right way:** request appropriate `max_age` or ACR, check `auth_time`/`acr` in the authentication result, and verify evidence required by the API per profile.

## 11. Practical scenarios for self-check

**Scenario A — Federated login.** An application receives a valid ID token from issuer `https://login.example.com`, with `sub=user-4f7a1`, `email=linh@example.com`. The database already has an account using local password login with the same email. Should they be merged automatically?

**Analysis:** Not by default. The client can identify the external identity by `(iss, sub)`; linking to a local account must go through an ownership verification workflow. Email is a profile attribute, not a global security linking key.

**Scenario B — API receives an ID token.** An ID token has a valid signature, `aud=portal-web`, `sub=user-4f7a1`. The client sends the token to `orders-api`, and the API verifies the signature and returns data.

**Analysis:** The API ignored audience and token purpose. It must reject the ID token, require an access token for `orders-api`, and check scope and resource permissions.

**Scenario C — Reading a token before verification.** The frontend reads `role=admin` from a JWT sent by the user in a query string, then shows the admin screen, and the backend also accepts `role=admin` self-reported by the client.

**Analysis:** The UI is untrusted; even more critically, the backend must never rely on unverified claims or client-asserted roles. Authentication and authorization must be checked server-side using trusted sources.

**Scenario D — Refresh and step-up.** A user signs in with a passkey at 08:00. At 16:00, the client uses a refresh token to get a new access token with `iat=16:00`; the API requires re-authentication within 5 minutes.

**Analysis:** Refreshing does not prove the user just authenticated. A new interactive flow at the OP and `auth_time` evidence meeting policy are required.

**Scenario E — Mismatched UserInfo.** The verified ID token has `sub=user-4f7a1`, but UserInfo returns `sub=user-99999`, with the same display email.

**Analysis:** Do not accept UserInfo to update the session/account. The response `sub` must match the ID token exactly; a matching email is insufficient.

**Scenario F — Logout.** The user clicks logout, and the backend deletes the app session. An old ID token still sits on the device and its `exp` has not passed.

**Analysis:** A time-valid ID token does not mean a terminated session should be restored. The client must manage session lifecycles, login attempts, and old token handling; an out-of-context ID token must not recreate a session.

## 12. Implementation checklist

1. **Distinguish types properly:** login credentials for the OP to authenticate users, ID tokens for the RP, access tokens for APIs, refresh tokens for the AS.
2. **Use OIDC when federated login is needed:** include `scope=openid` and an appropriate flow; prefer Authorization Code + PKCE; confidential clients authenticate with the AS per configuration.
3. **Bind transactions:** verify `state`, PKCE, redirect URI, and `nonce` when used; reject tokens belonging to other sessions.
4. **Full validation:** trusted issuer, signature/algorithm/JWKS, `aud`, `azp` when applicable, `exp`, `iat`, nonce, and flow-specific claims.
5. **Local accounts keyed by `(iss, sub)`:** do not auto-merge by email or display name; check account status.
6. **Do not treat profiles as permissions:** `email_verified`, `name`, `acr`, and custom roles must be interpreted according to appropriate sources and policies.
7. **Separate sessions and tokens:** session/cookie expiration, ID token expiration, access token expiration, and refresh grants are designed independently yet consistently.
8. **Protect credentials:** TLS, avoid URLs/logs, appropriate storage, minimize sensitive claims, handle XSS/CSRF and revocation lifecycles.
9. **Step-up when needed:** compare `auth_time`/`acr` per policy; refresh tokens or a newer `iat` do not replace user re-authentication.
10. **Test failure paths:** wrong issuer/audience, forged tokens, wrong nonce/state, untrusted JWKS keys, ID token sent to API, mismatched UserInfo `sub`, and logout/replay.

## 13. References

- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): defines ID tokens, required claims, UserInfo, Authorization Code Flow, and validation.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): OP metadata, issuer, and `jwks_uri` for RP verification configuration.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): structure and meaning of JWT claims such as `iss`, `sub`, `aud`, `exp`, `iat`.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access token profile, helping distinguish access token verification at resource servers.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): measures to strengthen security during authorization and token handling.

**Key takeaway:** **An ID token is proof of a user authentication event issued by an OP to a specific OIDC client; login credentials are what the user uses to prove identity to the OP; an access token is an API access credential.** Only after verifying the issuer, signature, audience, expiration, and flow bindings can a client trust the identity from an ID token. Successful login still does not replace per-resource authorization checks.
