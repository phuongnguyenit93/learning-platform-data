# OpenID Connect extends OAuth2 for identity

**OAuth 2.0 and OpenID Connect (OIDC) answer two related but distinct questions.** OAuth 2.0 is an **authorization framework**: which resources is a client allowed to access, with what scope of permissions, and using which access token? **OpenID Connect 1.0** builds on OAuth 2.0 to add an **identity layer**: who is the user authenticated by the OpenID Provider, which request session does the authentication result belong to, and which protocol checks allow the application to trust that result?

In a web application, the user selects "Sign in with organization account". The browser is directed to the **OpenID Provider (OP)** to authenticate and return to the application. After properly executing **Authorization Code Flow + PKCE**, the application can receive an **ID token** — a signed authentication proof intended for the **Relying Party (RP)**, i.e., the application signing the user in. If the application needs to call a business API, it uses an **access token** intended for that API, **not the ID token**.

```text
OAuth 2.0:
  "Which APIs can the client call and what can it do?"
      -> Access token with the corresponding audience/scope/policy.

OpenID Connect:
  "Which principal did the OP authenticate for this RP, at what time/context?"
      -> ID token whose signature, issuer, audience, expiration, etc. are verified by the RP.

Complete application:
  OIDC login -> RP establishes its own application session
  OAuth access token -> call resource server when appropriate permissions exist
```

**Do not oversimplify this to "OAuth is token-based login"**: an access token can be a token for a **service without an end user**, a token intended solely for another API, or one that contains no user-identifying information by contract. Receiving an access token does not by itself prove who the user is. OIDC defines the roles, endpoints, claims, and verification rules so that an application receives a meaningful **authentication result**.

This lesson belongs to the **OpenID Connect** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The module studies the trust model and lifecycle of JWT/opaque tokens, access/refresh tokens in authentication, authorization, and OAuth 2.0/OIDC; how to issue, validate claims, scope/audience, store, revoke, and prevent token theft/replay. This lesson focuses on **OIDC extending OAuth 2.0 for identity**, highlighting the boundaries between ID token, access token, identity authentication, application session, and resource access permissions.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain why **OAuth 2.0 by itself is not a login protocol**, and what OIDC adds.
2. Identify the **Relying Party**, **OpenID Provider**, **End-User**, **Authorization Server**, **Resource Server**, and user-agent.
3. Describe the OIDC Authorization Code Flow with `scope=openid`, `state`, **PKCE `S256`**, redirect URI, and code exchange.
4. Distinguish **ID token**, **access token**, **refresh token**, **authorization code**, and **session cookie** by purpose and intended recipient.
5. Explain the claims `iss`, `sub`, `aud`, `exp`, `iat`, `auth_time`, `nonce`, `acr`, `amr`, and `azp` where applicable.
6. Validate an ID token for the right **issuer, audience, signature/algorithm, expiry, nonce, authorized party**, and profile-required conditions.
7. Use **OIDC Discovery**, JWKS, and UserInfo without trusting unverified URLs or claims.
8. Design the **(issuer, subject)** identity key, avoid merging accounts by unverified `email`, and handle multi-provider/multi-tenant setups.
9. Distinguish OIDC login from **API authorization**, scope, audience, and resource policies.
10. Apply these principles in **Java/Spring Security**, sessions, logout, negative testing, and incident handling.

## 2. Why can't OAuth 2.0 be treated as login?

OAuth 2.0 defines how a client obtains and uses an **access token** to access a resource server. It **does not define a universal format** guaranteeing that an access token contains user identity and does not require every client to verify that an end user has logged in according to the application's own requirements.

### 2.1. Example of a valid access token that does not prove a user

```text
grant_type=client_credentials
client_id=nightly-report-job
aud=reports-api
scope=reports:generate
```

The token is validly issued by the AS for a background job, **with no interactive user**. If an application uses that token as the basis to create a session for a "logged-in user", the application is **confusing a service identity with an end-user identity**.

Even a token issued from a user-involved flow is **intended for the resource server**, not proof that any arbitrary RP is allowed to accept. With an opaque access token, the RP might not even understand the claims inside unless provided by the AS under a trusted protocol.

### 2.2. "Logging in via OAuth" can lead to token confusion

Suppose an RP receives a JWT access token with:

```json
{
  "iss": "https://id.example.test",
  "aud": "orders-api",
  "scope": "orders:read",
  "sub": "user-42"
}
```

This is only an **illustrative payload**, not a real token. The RP `web-client` **must not** treat this token as an ID token meant for itself:

- `aud=orders-api`: the token is meant for the **API**, not the RP.
- `sub` in an access token must be interpreted according to the **access-token profile** and grant.
- The token may carry RS-specific semantics or authentication conditions unsuitable for establishing a session at the RP.

**OIDC bridges this gap with the ID token and clear identity verification rules.**

### 2.3. Accurate comparison

| Attribute | OAuth 2.0 | OpenID Connect |
| --- | --- | --- |
| Primary goal | Resource access authorization | End-user identity authentication for an RP based on OAuth 2.0 |
| Central token | **Access token** | **ID token**, alongside access tokens per the flow |
| Intended recipient | Resource server per audience/grant | ID token is directed to the **OIDC client/RP** |
| Standard identity info | Not required by OAuth core | `iss` + `sub`, plus standardized authentication claims |
| How to request identity features | No unified marker in core | **`scope=openid`** triggers an OIDC request |
| Additional endpoints | Authorization/token endpoints depending on grant | UserInfo, discovery/JWKS, and OIDC metadata/claims |
| Verification | Access token per RS/profile | ID token validation at the RP per OIDC |
| Application session | Not automatically created by OAuth | The RP **establishes and manages its own session** after validation |
| API authorization | Access token + audience/scope/policy | **Still uses access tokens and separate RS checks** |

**OIDC does not replace OAuth 2.0.** OIDC extends OAuth flows to add authentication information; API authorization continues to have its own trust boundaries.

## 3. Roles and trust boundaries

In OIDC, we typically encounter:

- **End-User:** the individual who is the subject being authenticated.
- **Relying Party (RP):** the application that wants to verify the end user's identity via an OP; in OAuth terms, the RP is usually the **client**.
- **OpenID Provider (OP):** the party capable of authenticating the end user and issuing ID tokens; the OP assumes the role of **OAuth Authorization Server**.
- **Resource Server (RS):** the API protecting resources with access tokens.
- **User-agent:** the browser/system browser navigating between the RP and the OP. It is **not a fifth OAuth role**.

```mermaid
flowchart LR
    U[End-User] --> B[User-agent / Browser]
    B -->|1. authorize request| OP[OpenID Provider]
    OP -->|2. redirect code| B
    B -->|3. callback| RP[Relying Party]
    RP -->|4. token request + PKCE| OP
    OP -->|5. ID token + access token| RP
    RP -->|6. access token| RS[Resource Server]
    RS -->|7. API result / deny| RP
```

**Critical boundaries**:

1. **The OP authenticates the user** according to OP policy, which may use password, passkey, MFA, or an SSO session.
2. **The RP does not blindly trust a redirect callback** just because the URL contains `code`; it validates the transaction and tokens.
3. **The ID token is a message from the OP to the RP** once verified.
4. **The access token is a credential used at the RS**, not a universal pass for every RP/API.
5. **The RP session** is application-specific state, with its own lifecycle, CSRF, and cookie policies.

## 4. What components does OIDC add?

OIDC Core defines a set of core components:

| Component | Role |
| --- | --- |
| **`scope=openid`** | Marks the authorization request as an OpenID Connect request |
| **ID token** | Security token representing the end-user authentication result for the RP |
| **Standard claims** | `sub`, `name`, `email`, `email_verified`, `preferred_username`, etc. per contract |
| **UserInfo endpoint** | Standard API to fetch claims about the end user using an appropriately scoped access token |
| **Discovery metadata** | `issuer`, authorize/token/UserInfo/JWKS endpoints, capabilities |
| **JWKS** | Public keys enabling the RP to verify JWT ID token signatures |
| **Authentication request parameters** | `nonce`, `prompt`, `max_age`, `login_hint`, `acr_values` per OIDC semantics |
| **Authentication context** | `auth_time`, `amr`, `acr` when present/requested |
| **Logout/session specs** | Additional profiles for logout and session management |

**Not every ID token contains name, email, roles, or API permissions.** Which claims are issued depends on scopes, `claims` requests, consent, and OP policy. The RP must not assume `email` or `groups` will always be present.

## 5. `scope=openid`: the recognizable distinction

A typical OIDC authentication request:

```http
GET /authorize?response_type=code
    &client_id=storefront-web
    &redirect_uri=https%3A%2F%2Fapp.example.test%2Flogin%2Foauth2%2Fcode%2Fstorefront
    &scope=openid%20profile%20email
    &state=STATE_FROM_CSPRNG
    &code_challenge=CHALLENGE_S256
    &code_challenge_method=S256
    &nonce=NONCE_FROM_CSPRNG HTTP/1.1
Host: id.example.test
```

Lines are split **for readability**; a real request must have a properly URL-encoded target. The values `STATE_FROM_CSPRNG`, `CHALLENGE_S256`, and `NONCE_FROM_CSPRNG` are **placeholders**, not sufficiently secure secrets.

### 5.1. Standard OIDC scopes

| Scope | Primary meaning |
| --- | --- |
| **`openid`** | Requests authentication under OIDC |
| **`profile`** | Requests basic profile claims such as `name`, `preferred_username`, `picture` per OP |
| **`email`** | Requests `email` and `email_verified` if granted |
| **`address`** | Requests address claims if granted |
| **`phone`** | Requests phone-related claims if granted |
| **`offline_access`** | Under OIDC, requests the ability to obtain a refresh token under appropriate conditions/consent/policy; does not automatically guarantee issuance |

Other scopes like `orders:read`, `payments:write` are typically system-specific **OAuth API scopes**, not identity claims in the ID token by themselves.

### 5.2. Requested scope is not granted scope

An RP might send:

```text
scope=openid profile email orders:write
```

The OP/AS may deny or restrict the grant. The client must check the **actually granted permissions**, token response, and token claims per contract. A request containing `orders:write` is not enough to conclude the API allows modifying orders.

### 5.3. `scope=openid` does not mean the user has logged in successfully

The request may still be awaiting authentication, MFA, consent, or be denied. The RP establishes an authenticated session **only after** the transaction callback is valid, code exchange succeeds, and **the ID token is fully validated**. Seeing `scope=openid` in the authorize URL is not proof of authentication.

## 6. OIDC Authorization Code Flow + PKCE step by step

For new systems, **Authorization Code Flow + PKCE `S256`** is the appropriate baseline choice for web/native/browser-based RPs under secure profiles. OIDC also has historical response types/flows (Implicit/Hybrid), but they pass identity/token messages over the front-channel and require separate checks. Do not choose Implicit Flow for a new application merely to save one token request step.

### Step 0 — RP registers at the OP

The OP provides a **client ID**, allowed redirect URI(s), client type, and client authentication method; the RP configures the trusted **issuer** and scope/profile. For example:

```text
issuer:            https://id.example.test
client_id:         storefront-web
redirect_uri:      https://app.example.test/login/oauth2/code/storefront
response_type:     code
scope:             openid profile email
PKCE method:       S256
```

### Step 1 — RP creates an authentication transaction

The RP creates:

- An unpredictable `state`, bound to the browser session/authorization transaction to prevent CSRF/callback confusion.
- A fresh PKCE `code_verifier` via CSPRNG, computing `code_challenge=S256(verifier)`.
- A fresh `nonce` if used/required by profile; it will be compared against the ID token's `nonce` claim when applicable.
- The **expected issuer, client ID, redirect URI, token endpoint** from trusted configuration.
- A short transaction lifetime, details to handle multi-tab flows, and one-time consumption.

The RP redirects the user-agent to the **OP's authorization endpoint** with `scope` containing `openid` and the challenge, **without** sending the verifier in the URL.

### Step 2 — OP authenticates the end user and resolves the grant

The OP validates the client/redirect request, the user's authentication session, MFA/passkey, consent, and related policies. The OP may reuse SSO if policy permits; or require reauthentication via `max_age`/`prompt`, `acr_values` conditions, or policy.

**Logging in with OIDC does not bypass the OP's authentication policy.** If MFA/step-up requirements are incomplete, the OP must not issue a completed authentication result for a request requiring that assurance level.

### Step 3 — OP redirects the authorization code back to the RP

```http
HTTP/1.1 302 Found
Location: https://app.example.test/login/oauth2/code/storefront?code=CODE_TEST_ONLY&state=STATE_FROM_CSPRNG
Cache-Control: no-store
```

The RP matches `state` against the actual started transaction, verifies issuer binding/mix-up defense, and rejects unfamiliar callbacks. **An authorization code is not an ID token** and is not sufficient to create a session.

### Step 4 — RP exchanges the code at the token endpoint

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&client_id=storefront-web&code=CODE_TEST_ONLY&redirect_uri=https%3A%2F%2Fapp.example.test%2Flogin%2Foauth2%2Fcode%2Fstorefront&code_verifier=VERIFIER_TEST_ONLY
```

This illustrates a **public client** request. With a **confidential client**, client authentication per the registered method (Basic, private_key_jwt, mTLS, etc.) is also required. All exchanges occur over HTTPS; `VERIFIER_TEST_ONLY` does not satisfy real PKCE syntax.

The OP/AS checks that the authorization code is unexpired, unused, matches the client and redirect URI, the PKCE verifier matches the challenge, and the grant remains valid, then returns a token response.

### Step 5 — RP validates the ID token

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "FAKE_ACCESS_TOKEN_FOR_API",
  "token_type": "Bearer",
  "expires_in": 600,
  "id_token": "FAKE_SIGNED_ID_TOKEN",
  "scope": "openid profile email"
}
```

Fake tokens cannot be decoded or used for real. **The RP must validate the ID token per OIDC before considering the user logged in**; an HTTP 200 response does not replace signature/issuer/audience/nonce checks.

### Step 6 — RP establishes the application session

Once the ID token is valid and account mapping/policy passes:

1. The RP determines the **(`iss`, `sub`)** identity key.
2. Applies account provisioning/linking policy, user status, and app permissions.
3. Creates/rotates the **application session** and sets a secure cookie for the browser.
4. Stores tokens appropriately, typically on the backend for web confidential client/BFF architectures.
5. Redirects the browser to a clean URL, containing no code, state, access, refresh, or ID token.

### Step 7 — Use a separate access token to call the API

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_ORDERS_API>
```

The Orders API verifies that the access token has the right `iss`, `aud`, `exp`, signature or opaque introspection, scope, and resource policy. The API does not use an ID token with `aud=storefront-web` as an access token.

```mermaid
sequenceDiagram
    actor U as End-User
    participant B as Browser
    participant RP as Relying Party
    participant OP as OpenID Provider
    participant API as Resource Server
    U->>B: Select Sign in
    B->>RP: GET /login
    RP->>RP: Generate state/nonce/verifier, store issuer transaction
    RP-->>B: Redirect authorize with scope=openid + S256 challenge
    B->>OP: GET /authorize
    OP->>U: Password/passkey/MFA/SSO/consent per policy
    U-->>OP: Complete authentication
    OP-->>B: Redirect code + state
    B->>RP: GET callback?code=...&state=...
    RP->>RP: Verify state + issuer + transaction
    RP->>OP: POST /token + code + PKCE verifier (+ client auth)
    OP-->>RP: ID token + access token (+ refresh if issued)
    RP->>RP: Validate ID token, map (iss, sub), establish session
    RP-->>B: Session cookie and clean URL
    RP->>API: Access token with matching audience/scope
    API-->>RP: API data or 401/403
```

## 7. What is an ID token? Do not confuse it with an access token

An **ID token** is a **JWT** containing claims about the **authentication event** and end user, issued by the OP for the RP to verify. It is usually a **digitally signed JWS** and in certain profiles can also be **encrypted as a JWE**; it must be handled according to registration/profile rather than assuming every token has three `header.payload.signature` segments.

### 7.1. Example ID token payload

```json
{
  "iss": "https://id.example.test",
  "sub": "opaque-stable-subject-4217",
  "aud": "storefront-web",
  "exp": 1800000600,
  "iat": 1800000000,
  "auth_time": 1799999950,
  "nonce": "NONCE_TEST_ONLY",
  "amr": ["pwd", "otp"],
  "acr": "urn:example:assurance:level2"
}
```

This is an **illustrative payload**, not a real signed token. Timestamps, `acr`, and `amr` are example data only; do not infer a standard MFA level from custom strings. A real ID token must satisfy OIDC and OP profile requirements.

### 7.2. Key claims

| Claim | Meaning | What the RP must watch for |
| --- | --- | --- |
| **`iss`** | Issuer identifier of the OP | Must match the expected issuer **exactly** |
| **`sub`** | End-user identifier scoped to the issuer, never reassigned | Use together with `iss` to map the account; do not treat as email |
| **`aud`** | Audience including the RP client ID | Must contain the **current client ID** in the audience set |
| **`exp`** | ID token expiration | Do not accept expired ID tokens |
| **`iat`** | Time the ID token was issued | Check reasonableness per profile/clock policy |
| **`auth_time`** | When the end user was authenticated by the OP | Used for `max_age`/reauth and authentication age requirements |
| **`nonce`** | Binds the ID token to the authentication request | If sent/required, match against the nonce stored in the transaction |
| **`acr`** | Authentication Context Class Reference | Only trust values with clear contract/semantics evaluated by policy |
| **`amr`** | Authentication Methods References | Indicates authentication methods represented by the OP, not a role/permission by itself |
| **`azp`** | Authorized party in certain multi-audience scenarios | Check per OIDC rules if present/required |
| `at_hash` | Hash of the access token per certain response types/profiles | Check when required by profile/flow |
| `c_hash` | Hash of the authorization code per certain response types/profiles | Check when required by profile/flow |

Not every optional claim will be present. Missing `amr` or `acr` does not by itself prove the user did not use MFA, but **if the application requires proof of a specific authentication level**, missing required claims must be handled by appropriate policy, never guessed.

### 7.3. `sub` is not an email, username, or phone number

An email can be renamed, reused, or have different verification rules across providers. `sub` is defined as an identifier within the `iss` namespace, using **public/pairwise subject** per OP configuration. The identifier to store for the RP is the **(`iss`, `sub`) pair**.

```text
OP-A:
  iss = https://id-a.example.test
  sub = 10042

OP-B:
  iss = https://id-b.example.test
  sub = 10042

=> DO NOT automatically treat these as the same user.
```

Even two RPs sharing the same OP **must not require `sub` to be equal** when the OP uses pairwise subject identifiers for different sector identifiers. That is a privacy protection feature, not a bug.

### 7.4. An ID token does not carry API permissions by default

`aud=storefront-web` states that the **ID token is for the RP**, not that the user has scope `orders:delete`. Using an ID token at a resource server is **token-type confusion**. Conversely, sending an access token `aud=orders-api` to an RP and trying to treat it as login is also a boundary violation.

## 8. ID token validation steps at the RP

An ID token must be treated as **untrusted data until all validation succeeds**. A `decodeBase64(payload)` function only reads data; it **does not** verify the signature or issuer.

### 8.1. Validate issuer and trusted key source

The RP must know the **expected issuer** from reliably configured registration/discovery, e.g. `https://id.example.test`. The ID token `iss` must match that identifier per OIDC. Do not pick the JWKS fetch URL using an unverified `iss`/`jku`/`x5u` string from the token, as that can cause the RP to load keys from an attacker's server.

**In principle:** the RP has pinned trust to the issuer/OP metadata and fetches public keys only from that issuer's **trusted JWKS URI**.

### 8.2. Validate signature, algorithm, and key selection

- Use an appropriate JOSE/JWT/OIDC library; verify the ID token signature against **registered/allowed** algorithms.
- Reject `alg=none` when the flow/profile requires signing.
- Do not let the token choose the algorithm or confuse symmetric/asymmetric keys (**algorithm confusion**).
- Use `kid` to look up keys from the **trusted JWKS**, never treating `kid` as an attacker-controlled path or URL.
- Support key rotation with caching and sensible TTL; when no matching key exists, **fail closed** instead of skipping signature verification.
- For JWE, properly handle the decryption layer and JWT validation per registration/profile.

### 8.3. Validate audience and authorized party

The ID token `aud` must contain the **RP's `client_id`**. When multiple audiences or the `azp` claim are present, the RP applies checks per OIDC Core, especially when there are multiple recipients and a different authorized party:

```text
expected client_id = storefront-web
ID token aud = ["other-web-client"]
=> REJECT

ID token aud = ["storefront-web", "partner-client"]
ID token azp = "partner-client"
=> Do not accept blindly; check azp per OIDC/profile
   and the RP's expected client identifier.
```

Do not use substring or prefix matching on `aud`. A validly signed ID token **intended for another RP** is still not proof of login for this application.

### 8.4. Validate expiration and authentication age

- `exp` must still be valid, with bounded clock skew.
- `iat` must not be ignored arbitrarily; check reasonable freshness and reject excessively old ID tokens per policy.
- If the RP requested `max_age` or `auth_time`, check `auth_time` and authentication age appropriately.
- If the application needs fresh reauthentication for a sensitive operation, **do not infer from `iat` that the user just reauthenticated**: `iat` is token issuance time, not `auth_time`.

### 8.5. Validate nonce when applicable

`nonce` is a value the RP places in the authentication request to bind the ID token to the request per OIDC. In Authorization Code Flow, `nonce` is not required in every case under OIDC Core, but if the RP sent a nonce or the profile requires it, the ID token must contain it and **match exactly** the stored transaction value.

**Never take the nonce from the callback URL and treat it as the expected nonce**; it must be compared against data generated by the RP before the request.

### 8.6. ID token validation is more than "valid JWT signature"

```text
verifySignature(idToken, trustedJwks) == true
  IS NOT ENOUGH.

The RP still needs:
  iss == expectedIssuer
  aud includes expectedClientId
  exp/iat/auth_time valid per policy
  nonce matches transaction (if used/required)
  azp / token profile valid where applicable
  transaction/state/PKCE and issuer binding valid
  user/account policy permits establishing session
```

## 9. `state`, PKCE `S256`, and OIDC `nonce` do not replace one another

| Value | Who generates? | Where transmitted? | Purpose |
| --- | --- | --- | --- |
| **`state`** | RP/client | Authorize request ↔ callback | Binds callback to transaction/browser, prevents CSRF/session confusion |
| **`code_verifier`** | RP/client | Token request only | Secret proving authority to exchange the authorization code |
| **`code_challenge`** | RP/client derived from verifier | Authorize request | PKCE commitment that OP/AS binds to the authorization code |
| **`nonce`** | RP/client | Authentication request and ID token claim when applicable | Binds the ID token to the authentication request |
| **Issuer binding** | RP from registration | Stored in transaction, checked on authorization response/token | Prevents authorization server mix-up |

`state` belongs to the **authorization response**, `code_verifier` belongs to **code exchange**, and `nonce` belongs to **ID token/authentication replay binding**. For a secure web protocol, design each layer according to the threat model and profile rather than dropping state because nonce is present or dropping PKCE because a confidential client is used.

### 9.1. Login CSRF flaw

An attacker tries to inject an OAuth callback from another transaction into the victim's browser. If the RP does not check `state` and transaction/session, the victim may be logged into an unintended account (*session swapping*), leading to data leakage when the victim enters information.

**Mitigation:** single-use `state`, session-bound, PKCE, issuer binding, never creating a session from a raw callback.

### 9.2. ID token replay flaw

An attacker takes a valid ID token from another transaction and tries to use it as a new login result. The signature is still valid, but the token may **not belong to the current RP request** or may be past its freshness window. Nonce (when used), transaction binding, token audience, expiry, and session policy reduce the risk.

### 9.3. Authorization code interception flaw

An attacker steals the code from the URL/callback but does not know `code_verifier`. When the OP/AS enforces PKCE `S256` and proper code binding, the code alone is insufficient to obtain tokens. **PKCE does not protect if the verifier is also leaked** via XSS/logs/storage or if the client sends it to the wrong endpoint.

## 10. UserInfo endpoint: fetching user claims with an access token

OIDC defines the **UserInfo Endpoint** — a standard OP resource server where the RP fetches information about the authenticated end user once granted appropriate permissions.

Illustrative request:

```http
GET /userinfo HTTP/1.1
Host: id.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_USERINFO>
```

Illustrative response:

```json
{
  "sub": "opaque-stable-subject-4217",
  "name": "Nguyen Example",
  "preferred_username": "example.user",
  "email": "user@example.test",
  "email_verified": true
}
```

In practice, the response may contain fewer claims depending on OP/scope/consent; some profiles use signed/encrypted responses. **Do not require every OP to return email or profile.**

### 10.1. The `sub` rule at UserInfo

The RP must verify that **`sub` in the UserInfo response matches the verified ID token `sub` exactly** before using claims from UserInfo. Otherwise, profile data for another subject might be consumed due to token mix-up, client cache bugs, or an incorrect response source.

```text
Verified ID token:
  iss = https://id.example.test
  sub = subject-A

UserInfo response:
  sub = subject-B

=> REJECT UserInfo claims. Do not merge 2 users.
```

**A UserInfo response does not replace ID token validation.** It is a source of supplementary claims using an access token per policy. If another API returns JSON with `email` and `name`, that does not make that API an OP or make its JSON an ID token.

### 10.2. `email_verified` does not mean high-assurance identity proofing

`email_verified=true` only indicates the OP verified the email address by the OP's own method. It **does not** prove legal identity/KYC, rights over any organization's data, or managed employee status in an enterprise.

Do not automatically merge two important accounts solely because two OPs return the same email. When linking is required, use a workflow with appropriate proof/step-up and account-takeover controls.

## 11. OIDC Discovery, issuer metadata, and JWKS

An RP should not guess OP endpoints from URL strings; OIDC Discovery defines metadata so the client knows the **issuer**, authorization endpoint, token endpoint, JWKS URI, UserInfo endpoint, and supported capabilities.

Example:

```http
GET /.well-known/openid-configuration HTTP/1.1
Host: id.example.test
Accept: application/json
```

Illustrative metadata:

```json
{
  "issuer": "https://id.example.test",
  "authorization_endpoint": "https://id.example.test/authorize",
  "token_endpoint": "https://id.example.test/oauth2/token",
  "userinfo_endpoint": "https://id.example.test/userinfo",
  "jwks_uri": "https://id.example.test/.well-known/jwks.json",
  "response_types_supported": ["code"],
  "subject_types_supported": ["public", "pairwise"],
  "id_token_signing_alg_values_supported": ["RS256"]
}
```

This is **hypothetical metadata**, not a real server. Fields, algorithms, and endpoints depend on OP configuration.

### 11.1. Discovery must have a trust anchor

If an application accepts arbitrary user input as `issuer-uri` and fetches metadata/JWKS automatically, an attacker can stand up a **rogue issuer**, trick the RP into trusting ID tokens signed by their keys, or cause SSRF. You must:

1. Maintain a **trusted allowlist/registration** of permitted issuer(s).
2. Verify that the `issuer` value in metadata **matches the configured issuer**.
3. Use HTTPS/TLS, URL validation, and SSRF protections per the threat model.
4. Read JWKS from the issuer's trusted URI, not from self-asserted `jku`/`x5u` in a token.
5. Support key rotation with caching and safe updates; never disable signature validation when encountering an unknown `kid`.

### 11.2. JWKS and key rotation

An OP's public keys may be published via a **JSON Web Key Set (JWKS)**. The RP uses the key matching the algorithm/key ID to check ID token signatures. You must handle:

- Multiple active keys during a rotation window.
- Cache TTL aligned with the key rollover policy.
- Allowed signing algorithms, rejecting `none` or confusion.
- Never allowing `kid` to become a path injection, SQL query, or arbitrary fetch URL.
- Fail closed if the signature/issuer cannot be verified.

### 11.3. Multiple OPs must not mix trust

```text
Enterprise OP: https://employee-id.example.test
Consumer OP:   https://consumer-id.example.test
```

The RP must store expected issuer/client ID/token endpoint **per authorization transaction**. An ID token validly signed by the Consumer OP must **not** be treated as an employee token simply because both OPs have a user with the same email. When using authorization response issuer identification (RFC 9207) or distinct redirect URIs to prevent mix-up, verify them per profile.

## 12. Account mapping: the identity key is (`iss`, `sub`)

When the RP first receives a valid ID token, it must decide which internal account that user corresponds to. **Do not use only `email`, `preferred_username`, or `name` as the identity key**: they can change, collide, be reclaimed, or span multiple OPs.

### 12.1. Identity mapping data design

A reference model:

```text
users:
  id              = internal immutable user identifier
  status          = ACTIVE | SUSPENDED | DELETED
  app_roles       = assigned by trusted application policy

federated_identities:
  issuer          = exact OIDC issuer identifier
  subject         = exact subject from verified ID token
  user_id         = foreign key to users.id
  linked_at       = time of verified linking

UNIQUE(issuer, subject)
```

At login time:

1. Validate the ID token per OIDC, including issuer/client audience.
2. Extract the **verified** (`iss`, `sub`) and look up the trusted mapping.
3. If none exists, apply **provisioning/account-linking policy**; do not implicitly merge by email alone.
4. Check whether the internal user is disabled, tenant membership, and application policy.
5. Establish the session after all mandatory checks succeed.

One internal user may link multiple identities from different OPs **when a controlled linking process exists**. That does not mean two OPs are automatically equally trusted or have equivalent `acr` levels.

### 12.2. Public and pairwise subject identifiers

**Public subject identifier:** the OP may return the same `sub` for an end user to multiple RPs per policy.

**Pairwise subject identifier:** the OP generates different identifiers per RP/sector identifier to reduce the ability of applications to correlate user activity across one another. Both are valid `sub` values per the OP. The RP must not infer an internal user from the format of `sub` or require other applications to receive the same string.

```text
User at OP X:
  RP Finance: sub = pairwise-finance-9da4
  RP Sales:   sub = pairwise-sales-f1b0

=> Do not conclude two different subs are two different people
   without a verified identity-linking process.
```

### 12.3. Multi-tenant and enterprise accounts

In a SaaS application, one user may hold memberships across multiple tenants. Identity (`iss`, `sub`) identifies the user; it **does not automatically determine the current tenant or admin permissions**. A trusted entitlement/SCIM/role policy source is needed:

```text
authentication:
  issuer + subject verified

authorization:
  user active?
  belongs to requested tenant?
  role/permission valid for this action?
  owns or may access requested resource?
```

If the OP issues `groups` or `roles` claims, the RP uses them only if a clear **trust contract, mapping, and validation** exist. A `name=Administrator` or an `email` with a corporate suffix does not grant admin permissions by itself.

## 13. Authentication context: `auth_time`, `amr`, `acr`

OIDC transmits more than `sub`; in some flows, the RP needs to know **whether the user authenticated recently** or **met the required assurance level**.

### 13.1. `iat` differs from `auth_time`

- `iat`: time the ID token was **issued**.
- `auth_time`: time the OP **authenticated the end user**.

If the browser already had an SSO session from several hours earlier, the OP can issue a **new** ID token without asking the user to re-enter credentials. Therefore:

```text
iat = 12:00        (new ID token)
auth_time = 08:00  (earlier SSO authentication)

Requirement: "authenticated within the last 5 minutes"
=> Cannot look only at iat.
```

### 13.2. `max_age` and `prompt=login`

The RP can send `max_age` to limit the maximum age of authentication at the OP. When `max_age` is present, OIDC requires `auth_time` in the ID token so the RP can verify the result. For reauthentication needs, `prompt=login` asks the OP to prompt for login again per its semantics; **the RP must still inspect the result** instead of trusting a query parameter it sent.

```text
scope=openid
response_type=code
max_age=300
prompt=login
```

Parameters may have other constraints/effects depending on the OP profile. Do not use `max_age` to express business permissions or replace the RP's session timeout policy.

### 13.3. `amr` is not a universal MFA claim by itself

`amr` can be an array of method references such as `pwd`, `otp`, `hwk`, `fpt` per registry/issuer. An implementation must not assume that **any two values in the array represent compliant MFA**, or that a token lacking `amr` definitely means the user did not use MFA.

### 13.4. `acr` is meaningful only within a trust contract

`acr` represents the authentication context class satisfied by the OP; the meaning of specific values must be agreed upon by the OP and RP. For example, `urn:example:assurance:high` **does not automatically equate to a recognized NIST/FIDO level** if it is merely an application-defined string.

If a payment endpoint requires high assurance, the RP:

1. Defines the mandatory policy and trusted OP.
2. Requests/negotiates appropriate `acr_values` or `claims` per OP profile.
3. After OIDC login, verifies `acr`, `auth_time`, and required indicators **on the verified ID token**.
4. Rejects or sends the user through step-up if unsatisfied; never fabricates `mfa=true` from query/front-end inputs.

### 13.5. `prompt=none`

`prompt=none` asks the OP for **no user interaction**; if silent authentication/consent cannot complete, the OP must return an appropriate OIDC error such as `login_required`, `consent_required`, or `interaction_required` as applicable.

A client must not infinitely retry `prompt=none` when the browser blocks third-party cookies or the OP has no session. Transition to an interactive flow when appropriate instead of dropping state/nonce or token verification.

## 14. OIDC and sessions: successful login is not API authorization

OIDC delivers an **authentication result** to the RP, but does not automatically manage each application's cookie session. After a valid ID token, the RP can establish an **application session** so the browser does not have to resend the ID token on every HTTP request.

### 14.1. Three distinct lifecycles

| Object | Managing party | Function | Upon expiration/revocation |
| --- | --- | --- | --- |
| **OP SSO session** | OP | Login state at the IdP | May require reauthentication |
| **RP application session** | RP | Browser logged into this application | RP logout, idle/absolute timeout, session revoke |
| **Access/refresh tokens** | AS + client/RS | Permission to call APIs/exchange tokens per grant | `exp`, rotation, revocation, client/grant policy |

**The three lifecycles do not synchronize automatically.** An OP logout does not necessarily clear RP session cookies immediately without an integration mechanism; an RP logout also does not always revoke every issued access token.

### 14.2. RP session cookies

For a server-side web app, cookies typically need:

- `Secure` over HTTPS.
- `HttpOnly` so JavaScript cannot read the cookie.
- `SameSite` compatible with OIDC GET or `form_post` callbacks, combined with CSRF protection.
- Scoped `Domain`/`Path`, session rotation after login, and appropriate timeouts.
- Storing access/refresh tokens in a server-side store when the architecture supports it, avoiding stuffing tokens into cookies/URLs arbitrarily.

`SameSite=Lax` is usually compatible with top-level GET callbacks but **does not automatically fit cross-site `form_post`**; evaluate response mode and correlation cookies. `HttpOnly` mitigates cookie reading, not every request triggered by XSS.

### 14.3. Logout requires dedicated design

Related components:

- **Local RP logout:** terminate the application session and clean up authorized client/token stores per policy.
- **RP-Initiated Logout:** redirect the user-agent to the OP's end-session endpoint if supported by OP/profile, using safe parameters.
- **Front-Channel/Back-Channel Logout:** separate mechanisms notifying the RP of OP logout events if implemented.
- **Token revocation:** ask the AS to revoke refresh/access tokens per supported mechanisms and policies.

Do not assume calling the RP's `/logout` automatically invalidates externally copied tokens. With offline JWT access tokens, without a denylist/introspection/session binding, they may remain valid until `exp`.

### 14.4. Clean URL after callback

A callback carrying an authorization code and `state` should not load analytics or external scripts before being processed. Upon completion, the RP redirects the browser to a clean URL:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
```

Do not include `id_token`, `access_token`, `refresh_token`, or `code_verifier` in `Location`. Set an appropriate `Referrer-Policy`, disable logging of full callback URIs, and avoid creating an open redirect via an arbitrary `next` parameter.

## 15. OIDC token lifecycle: ID, access, and refresh

### 15.1. ID token: used by the RP to authenticate

The ID token is an **authentication result** for the RP. It has a lifetime and must be validated upon receipt; it is not a token usable for calling arbitrary APIs. An expired ID token does not necessarily terminate the RP session at that exact instant, because the RP session has its own policy and may require reauthentication/step-up based on risk.

### 15.2. Access token: used to call resource servers

An access token can be a **JWT access token** (e.g., RFC 9068 profile) or an **opaque token**. The resource server verifies:

- Token type, issuer, and signature/JWKS or introspection.
- `aud` is the current resource, validity period, and revocation status per profile.
- Granted scopes/permissions, actor/client/user subject semantics, tenant/ownership.
- Sender-constrained proof (mTLS/DPoP) if the token is bound.

**Never use an ID token as `Authorization: Bearer` for business APIs.**

### 15.3. Refresh token: not automatically granted by using OIDC

The OP/AS **may** issue a refresh token if flow and policy allow. `offline_access` is an OIDC scope requesting offline access under certain conditions, but **it does not guarantee a refresh token is always issued**. Some OPs require consent, confidential clients, rotation, sender constraining, or specific policies.

A leaked refresh token can allow an attacker to obtain new access tokens continuously. You must:

- Store it in a protected client area, preferring server-side when possible.
- Rotate when supported/required by the AS, detecting reuse/replay per policy.
- Bind to client/grant/scope, TTL, and account/session risk.
- Revoke upon logout, lost device, password change, or incident per policy.
- Never send refresh tokens to resource servers or browser analytics.

### 15.4. JWT/opaque does not determine whether login is right or wrong

A JWT access token only means it can be self-verified per its profile; **it does not turn it into an ID token**. An opaque access token does not mean the user is "anonymous" or "authenticated": authorization context is per AS/RS and grant. RP login relies on a **validated OIDC authentication result**, not on whether a token string contains two dots.

## 16. OIDC across web, SPA, native, and server-to-server

### 16.1. Server-side web RP

- Backend keeps `state`/PKCE verifier, exchanges the code at the token endpoint, and validates the ID token.
- RP creates a cookie session for the browser; access/refresh tokens can remain backend-side.
- Backend calls APIs with an access token of the right audience/scope.
- Must protect against CSRF, session fixation, cookie theft, proxy misconfiguration, and token logging.

### 16.2. SPA/public browser RP

- Use Authorization Code + PKCE; **never embed a client secret** in JavaScript.
- Keep transaction/nonce/verifier bound to the session and protect the origin from XSS.
- Access/refresh tokens in the browser increase exposure if XSS or a third-party script is compromised.
- Consider a **BFF** to keep tokens and code exchange on the backend if the threat model warrants it.
- CORS on the token endpoint may be needed for SPAs, **but does not replace** redirect URI, PKCE, state, and token validation.

### 16.3. Native mobile/desktop RP

- Per RFC 8252, use an **external user-agent/system browser** rather than an embedded WebView so the user authenticates at the OP.
- Callback via app-claimed HTTPS, private-use URI scheme, or loopback with port exceptions per platform/profile.
- Use PKCE `S256` to protect codes intercepted via custom scheme/loopback.
- Do not let the app collect the OP password, and do not hardcode a client secret as a trustworthy secret.

### 16.4. Client Credentials M2M is not OIDC user login

A job using:

```text
grant_type=client_credentials
client_id=inventory-worker
```

Normally has no end user, authorization code, or user OIDC ID token. If an API accepts an M2M access token, that is **service authentication/authorization**, not human OIDC login. Do not create a fake user session from a client-credentials `sub`.

## 17. Java/Spring Security: OIDC login for a web RP

Spring Security **OAuth2 Client/OIDC Login** supports discovery, Authorization Code Flow, ID token validation, and OIDC user info via configuration. Prefer standard libraries; do not hand-roll a JWT/OIDC validator by calling `split(".")` and parsing JSON.

### 17.1. Client registration configuration

Example Spring Boot server-side RP:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          company-login:
            provider: company-op
            client-id: storefront-web
            client-secret: REPLACE_WITH_SECRET_MANAGER_VALUE
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - email
        provider:
          company-op:
            issuer-uri: https://id.example.test
```

**Do not commit real secrets** or leave placeholders in production configs. How Spring emits PKCE/nonce, client authentication, and validation depends on version/client registration; verify that **Authorization Code + PKCE `S256`** is enforced per the RP/OP environment policy, even for confidential clients. The rendered `redirect-uri` after expanding `baseUrl` must match registration at the OP exactly.

### 17.2. Filter chain for login

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OidcWebSecurity {
    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/public/**", "/error").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2Login(Customizer.withDefaults());

        return http.build();
    }
}
```

This is a basic web RP example without app-specific role/tenant mapping, CSRF customization, success/failure handlers, session/logout, network timeouts, and security headers. **Never disable CSRF or ID token verification** just to make the flow run easily.

### 17.3. Reading identity from the verified OIDC principal

In a protected controller after login:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.Map;

@RestController
class MyIdentityController {
    @GetMapping("/me")
    Map<String, String> me(@AuthenticationPrincipal OidcUser user) {
        if (user == null || user.getIdToken() == null) {
            throw new IllegalStateException("OIDC login is required");
        }

        String issuer = user.getIdToken().getIssuer().toString();
        String subject = user.getSubject();
        // Query internal mapping using (issuer, subject), not email.
        return Map.of(
            "identity_provider", issuer,
            "subject", subject
        );
    }
}
```

This snippet reads `OidcUser` **created by Spring Security after OIDC processing**; it does not accept a self-asserted JWT from a request body. In production, returning raw `iss`/`sub` to every client is not always necessary if the app doesn't need it; prefer returning an **internal user ID** or policy-approved profile fields. Never turn `OidcUser.getEmail()` into a primary key.

### 17.4. Internal user mapping and authorization

Service logic pattern:

```java
record FederatedIdentity(String issuer, String subject) {}

AppUser resolveUser(OidcUser oidcUser) {
    FederatedIdentity key = new FederatedIdentity(
        oidcUser.getIdToken().getIssuer().toString(),
        oidcUser.getSubject());

    AppUser user = federatedIdentityRepository
        .findInternalUserByIssuerAndSubject(key)
        .orElseThrow(AccountNotProvisionedException::new);

    if (!user.isActive()) {
        throw new AccountDisabledException("Account is not active");
    }
    return user;
}
```

**This is Java pseudocode/design**; the classes/repository/exceptions are application abstractions. Enforce a unique constraint on (`issuer`, `subject`), transactions, and a separate account-linking flow; never auto-grant admin permissions from `email` or unstandardized profile fields.

### 17.5. Reverse proxy and callback URLs

If an RP runs behind gateway `https://app.example.test` while the internal backend receives HTTP `localhost:8080`, misconfigured `{baseUrl}` and forwarded headers can generate an `http://` redirect URI that fails OP registration matching.

Trust `Forwarded`/`X-Forwarded-*` headers **only from a managed proxy**; never allow an attacker to supply `X-Forwarded-Host` and trick the RP into routing callbacks to an attacker domain. Register public HTTPS URIs with exact paths and hostnames, avoiding broad wildcard hosts.

## 18. Java/Spring Resource Server: the OAuth part remains independent

After an OIDC RP logs a user in, it may call `orders-api`. The resource server must have its own configuration; do not accept ID tokens merely because they share the same issuer as access tokens.

### 18.1. Spring Resource Server JWT

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.test
```

`issuer-uri`/JWKS is the foundation of token verification, **but is not enough to confirm the right audience in every configuration**. You must also validate `aud`, token type, scope, and resource policy.

### 18.2. Illustrative audience validator

```java
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;

public final class OrdersAudienceValidator
    implements OAuth2TokenValidator<Jwt> {

    @Override
    public OAuth2TokenValidatorResult validate(Jwt jwt) {
        if (jwt.getAudience().contains("orders-api")) {
            return OAuth2TokenValidatorResult.success();
        }
        return OAuth2TokenValidatorResult.failure(
            new OAuth2Error("invalid_token", "Wrong audience", null)
        );
    }
}
```

The validator must be **combined with the default issuer/expiry validators** when configuring `JwtDecoder`, not replace the entire chain with audience validation alone. Token type/profile validation and scope/resource authorization are also required. Opaque tokens should use introspection or another AS/RS-supported method.

### 18.3. A user-facing endpoint must not blindly allow M2M tokens

If an API sees both user-issued and service-issued bearer tokens, `sub` alone does not indicate whether the principal is a **USER** or a **SERVICE**. The API needs clear token profile/grant semantics and policies, rather than looking up `sub=inventory-job` in a users table or letting it read user data.

## 19. Common vulnerabilities when turning OAuth into login

### 19.1. Decoding JWT without verifying

Wrong:

```java
// WRONG: parsing the token payload without verifying signature/issuer/audience.
String[] parts = token.split("\\.");
String json = new String(
    java.util.Base64.getUrlDecoder().decode(parts[1]));
String user = parseSub(json);
createSession(user);
```

An attacker can alter the payload if the application skips signature checks. **Use a vetted OIDC/JWT library and verify fully before creating a session.**

### 19.2. Accepting an access token as an ID token

A token with `aud=orders-api` is sent to the RP `web-client`. If the RP accepts it just because `iss` and signature are valid, the RP broke the audience/type boundary. **Reject**; an ID token must be intended for the right client and match the OIDC profile.

### 19.3. Accepting another client's ID token

An ID token validly signed by the OP with `aud=mobile-client` is invalid for the RP `admin-console` to use for login. Never treat two clients belonging to the same organization as an excuse to skip audience checks.

### 19.4. Account linking by email

Two OPs return `email=user@example.test`, where one party does not verify email ownership to the level required by the RP. The RP merges accounts and grants sensitive access. **Prevention:** identify via (`iss`, `sub`); linking requires verification/step-up and policy.

### 19.5. ID token replay or nonce mismatch

If the RP sent a nonce, an ID token missing or mismatching nonce must be rejected. If the RP accepts an ID token from another transaction, an attacker can exploit login swapping/replay, even if the token signature is still valid.

### 19.6. Issuer mix-up

An RP supports multiple OPs but chooses the token endpoint from an untrusted `provider` callback parameter. The code/verifier could be sent to the wrong AS, or the RP could accept an ID token from the wrong OP for that login. **Bind expected issuer/token endpoint/client ID to the transaction**, and verify authorization response issuer per profile and ID token `iss`.

### 19.7. Open redirect and callback leak

The OP allows wildcard/prefix `redirect_uri`, or the RP callback allows `next=https://evil.test`. The code can leak to an unauthorized host, along with log/referrer risks. **Exact redirect URI registration**, minimal callbacks, and redirecting only to controlled internal routes are required.

### 19.8. Misusing `acr`/`amr`

The RP receives `amr=["pwd"]` and turns it into `mfa=true` because the company "assumes all logins use MFA by default". A sensitive endpoint then relies on that false value. **Accept only context with sufficient proof per OP/profile**, never fabricating claims or skipping step-up.

### 19.9. Token theft via the browser

An SPA stores long-lived refresh/access tokens in JavaScript-readable storage, and XSS reads them. PKCE does not stop an already-copied token. **Mitigate XSS, restrict third-party scripts, shorten token lifetimes, use refresh rotation/sender constraints, consider BFF**, and protect logging.

### 19.10. `alg`, `kid`, `jku` vulnerabilities

The application lets the JWT header decide the algorithm and public key location; an attacker supplies their own key and signs a fake ID token. **Pin issuer/JWKS trust**, enforce allowed algorithms, never fetch arbitrary key URLs, and never let `kid` steer path/URL resolution.

## 20. OIDC authentication test matrix

| Test case | Input/context | Expected result |
| --- | --- | --- |
| Valid OIDC Code + PKCE | Scope openid, valid state/issuer, valid code/verifier, valid ID token | Create RP session per policy |
| OAuth code flow without `openid` | Not an OIDC request | Do not assume ID token/user login |
| Callback missing state | RP created a state | Reject before token exchange |
| Callback wrong state | No matching transaction | Do not create session |
| Code from another tab | Verifier/nonce does not belong to transaction | Reject |
| Code replay | Already-used code | OP token endpoint rejects |
| Wrong code verifier | PKCE mismatch | Do not issue tokens |
| Different OP issuer | Multi-provider mix-up | RP rejects callback/token |
| Invalid ID token signature | Forged JWT | Do not log in |
| JWT `alg=none` violating policy | No valid signature | Reject |
| Self-designated JWKS key in token | Attacker `jku` host | Do not fetch/trust arbitrary keys |
| Wrong ID token `iss` | Token from another OP | Reject |
| Wrong ID token `aud` | Intended for another client | Reject |
| Inappropriate `azp` | Multi-audience differing from expected client | Reject per OIDC rules |
| Expired ID token | `exp` before now | Reject |
| Anomalous `iat` | Token time violates policy | Reject or audit per policy |
| Wrong/missing nonce | RP sent a nonce | Reject |
| `max_age` requested | Stale/expired or missing `auth_time` | Do not accept unsatisfied reauth |
| Unmet ACR | App requires a different assurance profile | Reject/step-up |
| UserInfo `sub` differs from ID token | Profile mix-up | Discard UserInfo claims, reject identity merge |
| Two OPs with same `sub` | Different issuers | Two separate identity keys |
| Two OPs with same email | No verified link | Do not auto-merge accounts |
| ID token sent to API | `aud=RP` not API | RS rejects |
| Access token sent as ID token | `aud=API` not RP | RP rejects |
| Client Credentials service token | No end user | Do not create user login |
| Ungranted API scope | RP requested extra `orders:write` | API does not self-grant |
| Tenant mismatch | Valid user not belonging to tenant | 403 or application policy denial |
| Wrong cookie SameSite | Cross-site callback lacking correlation | Fail closed; fix cookie/flow, never drop state |
| Invalid redirect URI | Unregistered callback | OP rejects, never redirects to rogue host |
| OP JWKS rotation | Valid new `kid` from issuer | Safely refresh cache and verify |
| JWKS network outage | Cannot verify token | Fail closed, never skip signature check |
| Raw tokens in logs | DEBUG/app/proxy/APM | Security test flags failure |

### 20.1. Negative-path testing must inspect side effects

For an ID token with wrong audience/signature/nonce, do not assert only HTTP 401/400. Also verify:

1. **No authenticated session** or new account mapping is created.
2. No roles/tenant memberships are granted.
3. No refresh token/authorized client is saved from the rejected transaction.
4. UserInfo is not called with a token not bound to a valid authentication result.
5. Raw code/state/nonce/tokens are not written to logs.
6. No arbitrary redirect occurs to an attacker-supplied `next`.

### 20.2. JUnit/Spring test: unprovisioned account

Some Spring Security Test versions support mocking `oidcLogin()` to test application authorization. However, mocking an OIDC principal **does not prove production ID token signature validation works**. Separate tests with an OP/JWT/JWKS test environment are required.

```java
// Pseudocode testing the identity mapping service: uses fixtures, not built-in APIs.
@Test
void loginWithUnknownIssuerSubjectDoesNotBecomeAdmin() {
    VerifiedOidcIdentity identity = verifiedIdentity(
        "https://other-op.example.test", "subject-123");

    assertThrows(AccountNotProvisionedException.class,
        () -> accountResolver.resolve(identity));

    verifyNoInteractions(adminRoleGrantService);
    verifyNoInteractions(sessionEstablishmentService);
}
```

**`verifiedIdentity`**, `accountResolver`, and the test services are illustrative abstractions. Integration tests must verify the RP **does not trust self-asserted identity** from HTTP inputs.

### 20.3. End-to-end test across OP, RP, and RS

1. RP starts the OIDC flow with `openid`, `state`, PKCE `S256`, and nonce when applicable.
2. User authenticates at the test OP, completing MFA/consent per policy.
3. OP returns the code to the registered redirect URI.
4. RP validates state, issuer, and exchanges the code with the right verifier.
5. RP validates the ID token, maps (`iss`, `sub`), and establishes an internal session.
6. RP calls the resource API with an **access token** of the right audience/scope.
7. Sending the ID token instead of the access token to the API → RS rejects.
8. Repeat with wrong issuer, client audience, nonce, expired ID token, mismatched UserInfo `sub`, and wrong tenant.
9. Test logout/token revocation boundaries and confirm log sinks contain no raw tokens.

## 21. Troubleshooting OIDC in operations

| Symptom | Common cause | Safe resolution |
| --- | --- | --- |
| `redirect_uri_mismatch` | Wrong URI scheme/path/host registration, reverse proxy misconfiguration | Verify exact URI and trusted forwarded headers |
| Login loop | Lost state/nonce/session cookie, callback fails and restarts | Check SameSite/TTL/session, never drop state |
| `invalid_grant` | Code expired/already used, wrong PKCE verifier or redirect URI | Start a new transaction; verify binding |
| `invalid_client` | Wrong client secret/key/cert, expired registration | Rotate/fix credentials with approval |
| Invalid ID token signature | JWKS rotation, wrong issuer, or forged token | Check trusted issuer/key cache; fail closed |
| `invalid_issuer` | Metadata/ID token issuer differs from config | Fix issuer registration, never accept arbitrary issuers |
| Audience mismatch | ID token intended for another client | Fix client registration, never disable aud |
| Nonce mismatch | Wrong transaction, multi-tab/SPA storage overwrite | Store nonce per transaction, never bypass |
| UserInfo sub mismatch | Mixed access token/user/OP | Reject UserInfo claims, check token binding |
| Wrong new account | Linking by email/username | Use (`iss`, `sub`) and linking policy |
| User can log in but API returns 401 | Wrong access token audience/issuer/type/expiry | Fix resource indicator/token issuance/RS config |
| User can log in but API returns 403 | Missing scope/role/tenant/resource permission | Check policy, never "relax JWT validation" |
| OP reports `login_required` | `prompt=none` without an SSO session | Present an appropriate interactive flow |
| Step-up failed | `acr`/`auth_time` unsatisfied | Require reauth/MFA, never fabricate claims |
| RP logged out but API still accepts token | Token not revoked/expired | Design revoke/denylist/introspection/TTL |

### 21.1. Logging enough to debug without leaking credentials

Illustrative event:

```json
{
  "event": "oidc_login_rejected",
  "client_registration": "company-login",
  "expected_issuer_ref": "company-op",
  "reason_code": "NONCE_MISMATCH",
  "result": "DENIED",
  "request_id": "test-request-208"
}
```

Never log raw `code`, `state`, `nonce`, PKCE verifier, access/refresh/ID tokens, `Authorization` headers, session cookies, client secrets/`client_assertion`, or full callback URIs. Log **reason code**, registration name, request ID, and controlled timing.

## 22. Identity and token incident response

### 22.1. Forged ID token accepted due to skipped signature verification

If an RP ever created sessions from ID tokens decoded as JSON only:

1. Enable/enforce full ID token validation, issuer/audience/algorithm pinning; **fail closed** on key errors.
2. Identify erroneously created sessions/accounts, revoke related sessions/authorized clients, and review stored access/refresh tokens.
3. Audit account linking and role/tenant grants elevated against policy.
4. Inspect logs/audits using safe references without pasting raw ID tokens into tickets.
5. Add negative tests for unsigned tokens, wrong issuer/audience, nonce, and forged UserInfo claims.

### 22.2. Compromised refresh token or session cookie

- **Refresh token:** allows an attacker to mint new access tokens; revoke the grant/token family, handle rotation reuse, and assess downstream APIs.
- **RP session cookie:** allows an attacker to hijack the RP session even without an ID token; rotate/invalidate sessions and check CSRF/XSS.
- **Access token:** copied bearer tokens can be replayed until expiry/revocation; assess audience/scope and sender constraints.
- **Client secret:** an attacker can request tokens under client-allowed grants; rotate/disable the credential, not just revoke access tokens.

These credentials have **different threat models**; one generic logout command cannot be assumed to invalidate them all.

### 22.3. Compromised OP or broken issuer trust

If an OP/signing key is compromised, the blast radius spans every RP trusting that issuer/key, not just one account. You may need to disable the issuer/keys, block new logins, invalidate suspect sessions, audit mappings, and coordinate rotation/incident response. Never let an uncontrolled metadata URL automatically expand the set of trusted issuers.

## 23. Practice exercises

### Exercise A — Where do OAuth and OIDC differ?

Given two scenarios:

1. `nightly-report-job` requests an access token via `client_credentials` to call `reports-api`.
2. A user selects "Sign in", the RP requests `scope=openid profile`, and receives and validates an ID token after Authorization Code + PKCE.

Identify which scenario has proof of **end-user authentication** under OIDC. Why must scenario 1 not create a user session?

### Exercise B — Token classification

```text
authorization_code = CODE_TEST
id_token.aud = storefront-web
access_token.aud = orders-api
refresh_token = REFRESH_TEST
browser_cookie = SESSION_TEST
```

Explain **who receives, what it is used for, who verifies, and why** these credential/code types **cannot be interchanged**.

### Exercise C — Validating an ID token

RP `storefront-web` registered issuer `https://id.example.test` and sent nonce `N1`. Token A:

```json
{
  "iss": "https://id.example.test",
  "sub": "person-100",
  "aud": "other-client",
  "nonce": "N1",
  "exp": 1800000600
}
```

Assuming the signature is valid and the token is unexpired at test time, may the RP accept it? Why is **wrong audience** a bug?

### Exercise D — UserInfo subject mismatch

A verified ID token has `sub=person-A`; the UserInfo endpoint returns `sub=person-B` and person B's email.

How must the RP handle this? Why isn't trusting UserInfo solely because it uses HTTPS or returns JSON from the OP enough?

### Exercise E — Two OPs, same email

An employee OP and a community OP both return `email=alice@example.test`, but with different (`iss`, `sub`) pairs. Design an account mapping/linking workflow that prevents account takeover; define when user confirmation/step-up is needed and who may grant roles.

### Exercise F — Distinguishing `iat` and `auth_time`

A user has had an SSO session since 08:00. The OP issues an ID token at 12:00. A sensitive endpoint requires authentication within the last 10 minutes.

Can `iat=12:00` be used to allow the action? Describe how the RP requests reauthentication and validates `auth_time`/`max_age`.

### Exercise G — PKCE, state, and nonce

Create a table of three attacks:

1. A callback from another flow is injected into the victim's browser.
2. An authorization code is intercepted, but the attacker lacks the verifier.
3. An ID token from an old authentication request is replayed.

Assign the appropriate **state/transaction**, **PKCE**, and **nonce/ID token validation** mechanisms and explain why no single value replaces all three.

### Exercise H — RP login succeeds but API returns 401/403

An ID token with `aud=storefront-web` is validated successfully by the RP. An access token with `aud=orders-api` has scope `orders:read`. The user calls `POST /orders/42/delete`.

Explain: what does successful login prove; why must the API not accept the ID token; why does having an access token still not allow deleting the order?

### Exercise I — Spring Security OIDC login

Using `spring.security.oauth2.client.registration` and `issuer-uri`:

1. Configure `scope=openid`, client registration, and exact redirect URI.
2. Verify PKCE `S256`/state/nonce per the version/profile in use.
3. After login, extract (`iss`, `sub`) from the verified `OidcUser` to map the user.
4. Use a disabled user test to prove roles/admin are not self-granted.
5. Verify callback logs contain no code/nonce/tokens.

### Exercise J — Logout threat model

The RP terminates the cookie session, yet the access JWT remains valid for another 15 minutes and the stored refresh token has not been revoked. Describe the three lifecycles, token replay risk, and the revocation/denylist/TTL mechanisms needed depending on security objectives.

## 24. Secure OIDC implementation checklist

- [ ] Understand that **OAuth 2.0 is authorization**, **OIDC is the identity layer**; never use an access token alone as a login result.
- [ ] RP selects a **trusted issuer/OP** from registration/allowlist, checking discovery `issuer` and JWKS URI.
- [ ] OIDC authentication request contains **`scope=openid`**, appropriate response type, and exact registered redirect URI.
- [ ] Use Authorization Code + **PKCE `S256`** per modern OAuth profiles; never expose `code_verifier` in browser URLs/logs.
- [ ] Each transaction has `state`, issuer, client ID, redirect URI, verifier, and nonce when used/required; enforce TTL and one-time consumption.
- [ ] OP completes authentication/consent/MFA/step-up per policy **before issuing results**.
- [ ] RP validates callback state/issuer transaction before token request; never create a session solely from `?code=...`.
- [ ] RP validates **ID token**: signature/trusted JWKS, allowed algorithm, `iss`, `aud`, `azp` where applicable, `exp`/`iat`, and `nonce` when used/required.
- [ ] Reject `alg=none`/header-designated key locations violating registration/profile; key rotation must fail closed.
- [ ] RP uses **(`iss`, `sub`)** to map accounts, never auto-keying by email/name.
- [ ] If using UserInfo, **`sub` must match the verified ID token**; claims must not elevate privileges beyond policy.
- [ ] When MFA assurance/reauth is needed, verify `acr`/`auth_time`/`amr` per a **defined OP contract**, never inferring from `iat` or query parameters.
- [ ] Application session, OP SSO session, and access/refresh token lifecycles are designed separately with logout/revoke policies.
- [ ] RP cookies have `Secure`/`HttpOnly`/`SameSite` and CSRF/session fixation protection matching callback response mode.
- [ ] Access tokens are used only at **resource servers with matching audience**, scope, and resource authorization policy; APIs reject ID tokens/refresh tokens.
- [ ] Resource server verifies issuer, signature or opaque introspection, token type, `aud`, expiry, scope, tenant, and sender binding where applicable.
- [ ] Never place ID/access/refresh tokens, codes, state, nonce, verifier, or client secrets into URLs, logs, analytics, or crash reports/tickets.
- [ ] Never merge two issuers by matching email, and never mistake a Client Credentials service principal `sub` for an end user.
- [ ] If supporting multiple OPs, enforce issuer binding/mix-up defense; never read the token endpoint from an untrusted callback/query.
- [ ] Prevent the RP callback from becoming an open redirect; trust reverse proxy `Host`/`Forwarded` headers only from trusted sources.
- [ ] Tested wrong issuer/audience/nonce/signature/algorithm, UserInfo `sub` mismatch, CSRF, code replay, and key rotation.
- [ ] Tested logout/token revocation, token cache, multi-tab, cookie SameSite, session refresh, and no-credential logging.

## 25. Self-check questions

**1. Does OAuth 2.0 by itself define user login via access tokens?** No. OAuth 2.0 is an authorization framework; OIDC standardizes the identity layer and ID token for RPs.

**2. What is `scope=openid` used for?** Marking an OIDC authentication request, not by itself proving the user has finished logging in.

**3. Who is the RP?** The Relying Party, the application consuming authentication results from an OpenID Provider; typically the OAuth client.

**4. How does the OP relate to an OAuth AS?** The OP provides OIDC identity services and performs the OAuth Authorization Server function for the flow.

**5. How does an ID token differ from an access token?** An ID token represents an authentication event for the RP; an access token is a credential to call resource servers per audience/scope.

**6. Must an ID token always contain email?** No. `sub` is the mandatory standard identifier; profile/email claims depend on scope and OP.

**7. What key should store a user's stable identifier?** **(`iss`, `sub`)**, not just `sub` or `email`.

**8. Can an OP return different `sub` values for the same user across two RPs?** Yes, using pairwise subject identifiers.

**9. Why doesn't `email_verified=true` prove KYC/membership?** It only indicates email verification status per the OP, not legal identity assurance or internal permissions.

**10. If an RP receives a validly signed ID token with the wrong `aud`, may it log the user in?** No. The token is not intended for the current client.

**11. If an RP sends a nonce, what must it do?** Check that the ID token has a matching nonce for the transaction; reject if wrong or missing.

**12. Does `iat` prove the user just re-entered their password?** No. That is token issuance time; `auth_time` reflects authentication time.

**13. Is `amr=["pwd","otp"]` an admin permission?** No. It describes authentication methods per OP semantics, not an authorization permission.

**14. Does `acr` mean "strong MFA" across all issuers?** No. OP/RP agreement on meaning and evaluation policy is required.

**15. Are `state` and PKCE the same as nonce?** No. They bind different steps of authorization/authentication.

**16. What if UserInfo `sub` differs from the ID token?** Do not use those UserInfo claims; do not merge subjects by mistake.

**17. Can an ID token JWT be decoded without verification to get `sub`?** Technically decodable, **but its contents must never be trusted** for login before comprehensive verification.

**18. Does Spring `oauth2Login()` automatically grant permission to modify every order?** No. App policy and the resource server must check scope/permissions separately.

**19. Does RP logout automatically revoke issued JWT access tokens?** Not necessarily. Token revocation/denylist/TTL and separate OP/RP sessions must be designed.

**20. Does Client Credentials prove an end user logged in?** No. It represents a client/service principal per grant/policy, distinct from OIDC user authentication.

## 26. Standard references

- **OpenID Connect Core 1.0:** ID token, standard claims, UserInfo, `nonce`, `acr`/`amr`/`auth_time`, authentication request, and validation.
- **OpenID Connect Discovery 1.0:** `.well-known/openid-configuration`, OP metadata, issuer, endpoints, JWKS, and client discovery.
- **OpenID Connect RP-Initiated Logout 1.0:** RP-requested logout per OP support.
- **OpenID Connect Back-Channel Logout 1.0 / Front-Channel Logout 1.0:** profiles for communicating logout events between OP and RP.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Authorization Code Grant, clients, authorization/token endpoints, and scopes.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** `code_verifier`, `code_challenge`, and `S256`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting flows, redirects, PKCE, token leakage, and mix-up.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer binding in the authorization response.
- **RFC 8252 — OAuth 2.0 for Native Apps:** external user-agents and redirects in native clients.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT access token format, claims, and validation at the resource server.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** access token transport and protecting Bearer credentials.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying opaque access tokens at the RS.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation mechanism per AS support.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** AS metadata; distinguishing and using the right discovery profile.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegation/on-behalf-of when genuinely required by the system.
- **OWASP OAuth 2.0 Security Cheat Sheet:** implementation controls for OAuth/OIDC login, tokens, and clients.

**Conclusion:** **OIDC extends OAuth 2.0 from granting resource access to providing a standardized identity authentication result for RPs.** `scope=openid`, **ID tokens**, issuer/subject, UserInfo, Discovery/JWKS, and authentication context checks let applications know **who the OP authenticated and whether that result is intended for that specific application**. Yet only when the **ID token is validated**, callback/state/PKCE/issuer match, and account mapping and app policies pass may the RP create a login session. **An ID token does not replace an access token**, and successful login does not automatically grant API permissions: the resource server must still check audience, scope, expiration, and resource permissions. Protect tokens, cookies, client credentials, logout, and revocation across the entire lifecycle to prevent theft, replay, and identity confusion.
