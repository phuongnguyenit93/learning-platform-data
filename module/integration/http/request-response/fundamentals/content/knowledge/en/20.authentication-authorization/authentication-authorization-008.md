# OAuth 2.0, OpenID Connect, and JWT: identifying their distinct roles

An application displays a **“Log in”** button, receives a string with three dot-separated parts, and sends it in an `Authorization: Bearer ...` header when calling an API. Many rush to conclude: “This is logging in with JWT/OAuth.” That conclusion conflates three concepts **from different layers**.

**OAuth 2.0**, **OpenID Connect (OIDC)**, and **JSON Web Token (JWT)** solve three distinct questions:

| Question | Most relevant concept | Core role |
|---|---|---|
| **Which resources is an application allowed to call, via which authorization flow?** | **OAuth 2.0** | Framework for delegation and issuing/using access tokens |
| **Can an application learn who the authenticated user is via an interoperable protocol?** | **OpenID Connect** | Identity authentication layer built on OAuth 2.0, using ID tokens and OIDC components |
| **In what format are claims inside a token represented?** | **JWT** | Token/claims data format; can be signed or encrypted per fitting profiles |

HTTP example:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

In this request, HTTP tells us only that the client **presents a Bearer credential**. We **cannot yet conclude** whether that token is a JWT, whether it was issued via OAuth 2.0, whether it represents a user or an application, or whether it has permission to view order 812.

The lesson **“OAuth 2.0, OpenID Connect, and JWT: identifying their distinct roles”** belongs to the **Authentication and Authorization** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Per module goals, the lesson covers **URL, method, headers, body, status, HTTP versions, and connections**, then uses examples to understand **redirects, caching, content negotiation, gateways, proxies, and transport errors** in authorization and authentication flows.

The `example.test` hostnames, tokens, codes, secrets, keys, IDs, and user info below **are for illustration only**. No real credentials or live endpoints exist.

> **Key point:** OAuth 2.0 is an **authorization/delegation framework**; OIDC is an **identity authentication protocol built on OAuth 2.0**; JWT is a **token format**. An access token can be a JWT or opaque. An OIDC ID token is a JWT intended for the client; **never use an ID token as an access token to call APIs**.

## 1. Mind map: three intersecting yet non-identical concepts

```mermaid
flowchart TD
    A["App needs user identity or API access"] --> B{"What is the goal?"}
    B -- "Delegate access to resources" --> C["OAuth 2.0"]
    B -- "Authenticate user identity for client" --> D["OpenID Connect (OIDC)"]
    D --> C
    C --> E["May issue access token"]
    D --> F["Issues ID token to OIDC client"]
    E --> G{"Access token format?"}
    G -- "Opaque" --> H["Token not self-describing to client"]
    G -- "Profile-based JWT" --> I["JWT access token"]
    F --> J["JWT ID token"]
    I --> K["Resource server verifies + authorizes"]
    H --> K
    J --> L["OIDC client verifies identity"]
```

**Watch the arrows:** OIDC builds atop OAuth 2.0 while adding identity capabilities. JWT can appear in **both access tokens and ID tokens**, yet **sharing a format does not make their intended uses identical**.

### 1.1. True and false statements

| Statement | Assessment | Why? |
|---|---|---|
| “OAuth 2.0 is a login protocol to retrieve usernames.” | **Inaccurate** | OAuth 2.0 primarily solves delegation, not standardizing end-user identification results for clients |
| “OIDC adds identity authentication atop OAuth 2.0.” | **True** | OIDC defines ID tokens, claims, discovery, and corresponding verification rules |
| “Every OAuth access token is a JWT.” | **False** | Can be opaque tokens, JWTs, or other contract formats |
| “A JWT always proves a user logged in.” | **False** | JWT is a format; payloads can be access/service tokens or other assertions |
| “An ID token may be a JWT, yet does not replace an API access token.” | **True** | Token purpose and audience differ |
| “Decoding a JWT payload means the token is verified.” | **False** | Base64URL decoding checks neither signature, issuer, audience, nor timestamps |
| “A valid Bearer token grants rights to every resource.” | **False** | Resource servers still check scope, owner, tenant, and policy |

### 1.2. From authentication to authorization

Two steps may relate yet must stay separated:

```text
OIDC authentication:
  Client verifies ID token from trusted issuer
  => learns authenticated principal per OIDC

OAuth 2.0 authorization:
  Client holds access token intended for Orders API
  => can request Orders API access within token scope

Resource authorization:
  API verifies access token and policy
  => decides whether GET/PATCH on order 812 is allowed
```

An ID token can confirm the logged-in subject to the **client**, yet does not determine **the subject's permissions on each individual order**.

## 2. OAuth 2.0: an authorization framework, not the name of a token

**OAuth 2.0** is fundamentally defined in RFC 6749, with separately updated standards and security practices. It lets a **client** obtain access to a **protected resource** through a defined flow rather than forcing the client to know the resource owner's password.

### 2.1. Logical roles

| Role | Responsibility | Example |
|---|---|---|
| **Resource owner** | Party having authority over the resource | Alice owning her order data |
| **Client** | Application wanting to use the protected resource | Web app, mobile app, batch job |
| **Authorization server (AS)** | Executes authorization steps and issues tokens | `identity.example.test` |
| **Resource server (RS)** | API holding resources, receiving and checking access tokens | `api.example.test` |

One product may fulfill multiple roles; these are **protocol roles**, not a mandate to deploy four separate systems.

### 2.2. How are access tokens used?

A client issued an access token can call:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

The resource server must:

1. Parse the credential per the endpoint's supported scheme.
2. Verify the **token is valid** for this API (issuer, audience, timestamps, signature/introspection, and profile constraints).
3. Establish a trusted principal/context (user or service).
4. Check scope/permissions for the **method and resource**.
5. Check owner, tenant, object state, and extra constraints.
6. Execute the action or send the representation only when permitted.

**Having a Bearer header does not itself prove the token was issued by OAuth.** Bearer is an authentication scheme and access token usage specified in RFC 6750; token meaning is defined by the issuer/resource server contract.

### 2.3. Delegated access: bounded delegation

Suppose Alice uses an accounting app wanting to **read** sales reports without being allowed to **delete** orders:

```text
Client: accounting-app
Resource owner: alice
Access token:
  audience = reports-api
  scope = reports:read

GET /v1/reports/weekly -> may be allowed
DELETE /v1/reports/weekly -> must evaluate permissions, may return 403
GET /v1/orders/812 at another orders-api -> rejected if wrong audience
```

Strings like `reports:read` or `orders:write` are **system-defined scope names**, not a mandatory permission list in RFC 6749. Scopes bound delegated access; **object-level authorization** is still required.

### 2.4. OAuth does not always involve an end user

The **client credentials** flow allows an authenticated client to request an access token for the **client's own permissions**, when allowed by the authorization server and policy:

```text
Backend reporting-worker
    -- client authentication/grant --> Authorization server
    <-- access token -----------------
    -- Bearer token -----------------> Reporting API
```

In that case there may be **no Alice or Bob logged in**. Taking a client-credentials token and assuming `sub` represents an authenticated end user confuses roles.

## 3. OIDC: the identity layer atop OAuth 2.0

**OpenID Connect (OIDC)** is an identity authentication protocol built on OAuth 2.0. In OIDC, the **OpenID Provider (OP)** typically plays the role matching the authorization server along with OIDC endpoints; the **Relying Party (RP)** is the client wanting to know the user's identity.

OIDC standardizes how clients receive and verify information about an **authentication event** and subject, rather than guessing identity from an access token meant for resource access.

### 3.1. Signals identifying an OIDC request

An OIDC authorization request typically includes the **`openid` scope**:

```http
GET /authorize?response_type=code&client_id=web-app&scope=openid%20profile&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&state=<RANDOM_STATE>&code_challenge=<S256_CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: identity.example.test

```

The request is shown compactly on one long line; in practice, the URI can be built by an OAuth/OIDC library. Clients still must use HTTPS and secure random state/PKCE values.

In OIDC:

- `openid` explicitly indicates an **OpenID Connect request**.
- `profile` may request standard profile info if granted per policy.
- Custom scopes like `orders:read` can still be requested for resource APIs.
- Actual returned user attributes depend on **scopes, claims requests, consent, and issuer policies**.

Merely including `profile` or `email` in scope **does not guarantee** every claim will appear in the token.

### 3.2. The ID token is central to OIDC login

In the OIDC authorization code flow, once the client exchanges the authorization code at the token endpoint, the response can contain both an **access token** and an **ID token**:

```json
{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "id_token": "<SIGNED_OR_ENCRYPTED_ID_TOKEN>",
  "scope": "openid profile"
}
```

An **ID token** is a JWT carrying claims about authentication/subject intended for the **OIDC client**. The client must **verify** the ID token per OIDC requirements, never merely decode and trust it.

In a typical authorization code flow, the ID token is returned in the **token response**. Do not confuse it with an authorization code or an access token. Other OIDC response types have distinct rules; this lesson focuses on the modern **Authorization Code Flow**.

### 3.3. Key claims of an ID token

Illustrative **decoded payload** example (not a real ID token):

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-7f2c",
  "aud": "web-app",
  "exp": 1796092800,
  "iat": 1796089200,
  "auth_time": 1796089180,
  "nonce": "nonce-example",
  "name": "Alice"
}
```

| Claim | Role | Verification note |
|---|---|---|
| **`iss`** | Issuer of the ID token | Must match trusted issuer configured in client |
| **`sub`** | Subject identifier at the issuer | Not implicitly an email or global ID across all systems |
| **`aud`** | Audience; must contain RP's client ID | ID token normally targets the **client**, not Orders API |
| **`exp`** | Token expiration timestamp | Reject if no longer valid per OIDC rules |
| **`iat`** | Issuance timestamp | Check per timing requirements and policy |
| **`nonce`** | Links authentication response to prior request when used | Verify match against client-stored value per flow requirements |
| **`auth_time`** | Time user authenticated | Important when `max_age` or authentication freshness is required |
| **`name`** | Conditional profile claim | May be absent; never use as unique identifier |

Timestamp values are illustrative numbers only, **never to be used as real tokens**. The `nonce` claim is not mandatory in every authorization code configuration; when the client sends a nonce or the flow requires it, verify it properly.

### 3.4. What can an ID token answer?

After thoroughly verifying a valid ID token, the OIDC client knows **which subject the issuer authenticated**, within the conditions and data the token actually provides.

However, an ID token **does not answer**:

- Whether the user may delete order 812.
- Whether the current Bearer access token holds scope `orders:write`.
- Whether the user may access data in another tenant.
- Whether an arbitrary API should accept this ID token as a credential.

Those questions belong to **resource API authorization and contracts**, not reading `sub` from an ID token on the client.

### 3.5. The UserInfo endpoint does not replace access tokens

OIDC can provide a **UserInfo endpoint** for RPs to retrieve permitted claims per protocol:

```http
GET /userinfo HTTP/1.1
Host: identity.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_USERINFO>
Accept: application/json

```

The RP uses an **appropriate access token** to call that endpoint. Returned claims must be checked—especially ensuring `sub` matches the ID token's subject per OIDC rules. **UserInfo does not turn an access token into an ID token**, nor is it equivalent to Orders API endpoints.

### 3.6. Discovery and JWKS: knowing which issuer and keys to trust

An OIDC provider can publish metadata at a discovery endpoint like:

```text
https://identity.example.test/.well-known/openid-configuration
```

Metadata typically lists the issuer, authorization endpoint, token endpoint, JWKS URI, and supported capabilities. Clients should use only **trusted issuers/providers**, verifying configured issuer/metadata and fetching keys from proper sources.

**Never arbitrarily follow `jku` or a token-proposed URL to download keys from untrusted sources** to accept signatures. Use a maintained OIDC library with explicit trust configuration.

## 4. JWT: a claims format, not a login protocol

**JSON Web Token (JWT)** is defined in RFC 7519. A JWT represents a set of **claims** and can be protected via **JSON Web Signature (JWS)** or **JSON Web Encryption (JWE)** under respective profiles.

A common JWT in **JWS Compact Serialization** has three parts:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Logical illustration:

```json
{
  "header": {"alg": "RS256", "typ": "JWT", "kid": "signing-key-1"},
  "payload": {
    "iss": "https://identity.example.test/",
    "aud": "orders-api",
    "sub": "user-7f2c",
    "scope": "orders:read"
  },
  "signature": "<SIGNATURE_BYTES>"
}
```

This is an **illustrative model**, not a valid serialized JWT. Never copy this JSON into `Authorization` and treat it as an access token.

### 4.1. What are the three JWS parts?

1. **Header:** metadata about JWT protection (e.g., algorithm/kid, typ).
2. **Payload:** claims such as issuer, subject, audience, expiration, and profile-defined scopes.
3. **Signature:** signature bytes allowing a verifier to check JWS integrity/authenticity using trusted keys and allowed algorithms.

**Base64URL does not encrypt secrets.** Anyone holding a JWS compact JWT can typically decode header/payload without any key. **Only verifying the signature distinguishes whether a token was tampered with and signed by a trusted source**.

### 4.2. JWTs can be encrypted

A JWT using **JWE Compact Serialization** typically has **five parts**, not three. Thus the statement “every JWT always has three parts and anyone can read the payload” is overly broad.

Even when JWE protects payload confidentiality, systems must still verify **issuer, audience, expiration, purpose, and authorization policies**. Never use encryption as a substitute for verifying claims.

### 4.3. A JWT does not grant permissions on its own

Example:

```json
{"sub":"alice","role":"admin","aud":"orders-api"}
```

Anyone can **author this JSON themselves**. It holds no authority just because a field is named `role`. A resource server uses claims only after it has:

- Verified the token matches a supported format/profile.
- Verified cryptographic protection using trusted keys and allowed algorithms.
- Verified issuer, audience, lifetime, and token type/purpose.
- Applied active policies and permissions on the specific resource.

Even when `role=admin` is verified from a trusted issuer, the server still needs to know **for which tenant/resource/action** that role applies, and whether permissions remain active in the system.

### 4.4. JWT access tokens differ from JWT ID tokens

| Criterion | JWT access token | JWT ID token |
|---|---|---|
| Role | Credential to call resource APIs per profile | Proves authentication info to an OIDC client |
| Typical audience | Resource server/API | OAuth/OIDC client ID |
| Where used | `Authorization: Bearer ...` to APIs if API expects it | RP/client verifies and creates internal session when appropriate |
| Access permission claims | May carry scopes/permissions | Not an API authorization grant document |
| Verifier | Resource server | Relying Party |
| Impact of misuse | Wrong token purpose, audience, and potential token substitution | An API mistakenly accepting ID tokens can bypass security boundaries |

**Never send an ID token to Orders API as a Bearer token** just because the ID token is a JWT carrying the logged-in user's `sub`.

## 5. The OAuth 2.0 Authorization Code + PKCE journey

To see how OAuth and OIDC use HTTP, let's trace an **Authorization Code Flow with PKCE** for a web app. This is a widespread modern pattern that avoids confusing authorization codes, access tokens, and ID tokens.

**PKCE** (*Proof Key for Code Exchange*, RFC 7636) binds the **authorization code** to the initiating client via a temporary secret verifier. PKCE benefits public clients and is widely recommended for authorization code flows; confidential clients also gain this protective layer. Under classic OAuth 2.0, confidential clients may also authenticate at the token endpoint per issuer policy.

### 5.1. Diagram of HTTP turns

```mermaid
sequenceDiagram
    participant B as Browser
    participant C as Client / Web app
    participant AS as Authorization Server / OIDC OP
    participant RS as Orders API
    B->>C: GET /login
    Note over C: Generate state, code_verifier, code_challenge S256
    C-->>B: 302 Location: AS /authorize?response_type=code...
    B->>AS: GET /authorize (state, PKCE challenge, openid scope)
    Note over AS: Authenticate user + consent/policy if needed
    AS-->>B: 302 Location: client /callback?code=...&state=...
    B->>C: GET /callback?code=...&state=...
    Note over C: Verify state and initiated session
    C->>AS: POST /token + code + code_verifier
    Note over AS: Verify code, redirect, client, PKCE
    AS-->>C: 200 JSON access_token (+ id_token with OIDC)
    Note over C: Verify ID token for client when using OIDC
    C->>RS: GET /v1/orders/812 + Authorization: Bearer access_token
    Note over RS: Verify access token + object policy
    RS-->>C: 200 or 401/403/404
    C-->>B: Response/session per application design
```

These steps involve **multiple independent HTTP requests**. The browser does not receive an HTTP 302 and “automatically convert” an authorization code into an access token; the client must execute a proper **token exchange** per protocol.

### 5.2. Step A — Client generates state and PKCE

The client generates:

- **`state`:** unpredictable value bound to the client's authorization transaction/session to verify callbacks and prevent certain CSRF/response injection attacks.
- **`code_verifier`:** unpredictable random string kept private by the client for the transaction.
- **`code_challenge`:** derived from `code_verifier` via `S256`, conceptually `BASE64URL(SHA256(ASCII(code_verifier)))`, without padding.
- **`redirect_uri`:** exact registered/permitted callback URI per authorization server policy.
- **`nonce` (if used/required by OIDC):** value binding the ID token to the transaction to reduce replay, verified when the ID token returns.

Never confuse `state` with `code_verifier` or `nonce`. The three values have **separate purposes and checks**; a trustworthy authorization library should manage them per transaction.

### 5.3. Step B — Redirecting browser to the authorization endpoint

The client returns a redirect response:

```http
HTTP/1.1 302 Found
Location: https://identity.example.test/authorize?response_type=code&client_id=web-app&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=openid%20profile%20orders%3Aread&state=<RANDOM_STATE>&code_challenge=<PKCE_CHALLENGE>&code_challenge_method=S256
Cache-Control: no-store
Content-Length: 0

```

HTTP `302 Found` here is **navigation**, not a `401` response or proof the user logged in. The browser goes to the authorization endpoint, where the issuer applies login, consent, and relevant policies.

Regarding permissions, `scope=openid profile orders:read` indicates the client is requesting **OIDC + profile + an illustrative API scope**. The authorization server is not obligated to grant every requested scope; the client must operate with what was **actually granted**.

### 5.4. Step C — Authorization server returns code to callback

After successful processing, the authorization server can return:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?code=<AUTHORIZATION_CODE>&state=<RANDOM_STATE>
Cache-Control: no-store
Content-Length: 0

```

**An authorization code is not an access token** and must never be sent to Orders API. It is a **temporary value used for token exchange**, typically short-lived and single-use.

Security notes:

1. The client must **verify `state`** matches the transaction before accepting the code.
2. Redirect URIs must be strictly controlled; avoid wildcards/open redirects and untrusted navigation paths.
3. Avoid logging full callback codes/states/redirects in logs, analytics, browser telemetry, or `Referer` unnecessarily.
4. PKCE guards against certain cases where an authorization code is intercepted and exchanged at the token endpoint when the attacker **lacks `code_verifier`**.
5. Codes are issued for a specific client/redirect and must not be reused freely across other clients.

### 5.5. Step D — Client exchanges code at the token endpoint

The client backend or capable client sends:

```http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=<AUTHORIZATION_CODE>&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&client_id=web-app&code_verifier=<PKCE_CODE_VERIFIER>
```

In the example, the client identifies via `client_id`; **how the client authenticates** (if confidential) is dictated by the authorization server contract and **must not be omitted** just because PKCE is used.

Specifically:

- `POST /token` sends form-urlencoded data per protocol; **never convert it into a GET query**.
- `code_verifier` **did not appear in the prior authorization request**; the client keeps it safe for the transaction.
- `redirect_uri` must match the rules used when requesting the code.
- Browser public clients **cannot hide real client secrets** if embedded inside JavaScript/native binaries.
- Successful token exchange requires the authorization server to verify code, client, redirect, PKCE, and other conditions.

### 5.6. Step E — Token response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "openid profile orders:read",
  "id_token": "<OIDC_ID_TOKEN>"
}
```

This is an **illustrative** response in an OIDC context. Required/optional fields depend on the grant and protocol:

- **Access token** is the credential for protected resources.
- **ID token** (when requested in an OIDC response) is the identity-authentication credential for the **OIDC client**.
- **Refresh token**, if issued, is for acquiring new tokens per policy—**not automatically present in every response**.
- **`token_type`** states how to use the access token (e.g., Bearer).
- **`expires_in`** expresses lifetime in seconds per the token response; it does not mean all tokens last one hour.
- **`scope`** reflects actually granted scopes per contract, which may differ from what the client requested.

If the token endpoint returns an HTTP error, clients must handle it per OAuth error response rules rather than assuming bodies are always Problem Details. `Cache-Control: no-store` helps prevent unauthorized token caching; clients and servers must still guard **logs, memory, and transport**.

### 5.7. Step F — Calling the resource API with the access token

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

Orders API does not care how the client rendered the login page; it must **verify the access token was issued for this exact API**, then evaluate object policies:

```text
Token:
  issuer  = identity.example.test
  aud     = orders-api
  scope   = orders:read
  subject = alice

Request:
  GET /v1/orders/812

Policy:
  tenant/order owner?
  account/client status?
  permissions/field restrictions?

Response:
  200 if allowed, or appropriate 401/403/404
```

If an SDK sends an **ID token** instead of an access token, the resource server must reject it for wrong token purpose/audience, even if the ID token's signature is valid.

## 6. Client Credentials: why OAuth is not always user login

A batch service can use the **Client Credentials Grant** to obtain an access token for the **client's own permissions**, without any end-user login page.

### 6.1. Example request and response

A confidential client can authenticate via a mechanism supported by the authorization server. Example using Basic client authentication at the token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example.test
Authorization: Basic <BASE64_OF_CLIENT_ID_COLON_CLIENT_SECRET>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports%3Aread
```

The authorization server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<SERVICE_ACCESS_TOKEN>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

**There is no ID token in this example**, because no OIDC user login is occurring. Never infer a human user from a `reporting-worker` token.

Basic client authentication here carries **`client_id`/`client_secret`**, serving a different purpose than HTTP Basic for end-user login. TLS and keeping the client secret secure remain mandatory.

### 6.2. Service account permissions remain bounded

```text
reporting-worker:
  valid client identity
  scope=reports:read
  aud=reports-api

GET /v1/reports/weekly    -> may return 200
DELETE /v1/reports/weekly -> may return 403
GET /v1/orders/812        -> wrong audience if token is only for reports-api
```

**A service identity is not automatically an admin identity.** Apply least privilege, token audience restriction, reasonable lifetimes, and tenant/project object controls.

### 6.3. Avoid password grant as a default solution

Modern designs avoid the **Resource Owner Password Credentials** flow because it exposes passwords directly to clients and loses security-separation benefits. Likewise, **Implicit Grant** is not the default choice for new SPAs.

For user-interactive applications, prefer **Authorization Code + PKCE** aligned with current standards, security BCPs, and issuer capabilities. Never claim “OAuth 2.1 is already the final standard” when design does not rely on a finalized specification; inspect the profile/security requirements of your actual authorization server.

## 7. Comparing authorization code, access token, ID token, and refresh token

A common mistake is calling all of them “OAuth tokens.” In reality they have **different issuers, intended recipients, and lifecycles**.

| Value | When does it appear? | Primary recipient/verifier | Used as Bearer to resource API? |
|---|---|---|---|
| **Authorization code** | Authorization endpoint redirects back to client after grant step | Token endpoint, alongside PKCE/client/redirect checks | **No** |
| **Access token** | Issued by token endpoint or fitting grant | Designated resource server/API | **Yes**, if token type is Bearer and for right API |
| **ID token** | Issued by OIDC authentication flow to client | OIDC relying party/client | **Never use instead of access token** |
| **Refresh token** | Conditionally issued per grant/policy | Authorization server/token endpoint | **No** |
| **Session cookie** | Issued by web app after login per design | Application/session middleware | Not an OAuth token; browser sends per cookie policy |
| **API key** | Issued by API platform to project/service | Gateway/API per contract | Only if API defines a matching scheme/usage |

### 7.1. Token purpose and audience prevent misuse

Suppose:

```text
ID token:
  aud = web-app
  iss = identity.example.test
  sub = alice

Access token:
  aud = orders-api
  iss = identity.example.test
  sub = alice
  scope = orders:read
```

If Orders API checks only the same issuer and signature, it might **mistakenly accept an ID token** meant for `web-app`. This is a form of **token substitution / confused deputy**. Thus verify **audience + token type/purpose + profile-required claims**.

### 7.2. Who reads, who sends?

- **Authorization code:** returns to client callback; never sent to resource APIs, never stored in logs.
- **Access token:** client sends to resource server matching audience; never placed in arbitrary redirect links.
- **ID token:** OIDC client validates and shares only per necessary protocol/app rules; never used to call APIs.
- **Refresh token:** client uses solely at token endpoint for permitted flows; strictly protected because it can mint more tokens.

**The JWT format changes none of these rules.** Even if serialized as a JWT, a refresh token remains a refresh token and never becomes an access token.

### 7.3. Lifetimes and revocation differ

- Authorization code: typically **short-lived, single-use**, bound to the transaction.
- Access token: typically **time-limited** per issuer; may be revocable early if supported by the system.
- ID token: has `exp` and OIDC verification rules; never use ID token expiry to decide permissions at a resource API.
- Refresh token: when present, governed by rotation, expiry, and reuse-detection/revocation policies per implementation.
- Session: can be revoked immediately in the store if session management is properly designed.

**Never claim a locally verified JWT stops working instantly after logout** unless the resource server implements revocation checks, denylists, or policy updates. Match lifetime/cache/state to acceptable revocation latency.

## 8. Verifying JWTs: being decodable does not mean trustworthy

This is the most critical area when JWTs appear in OAuth/OIDC. On any website, someone can paste a compact JWS JWT, Base64URL-decode the payload, and view names, emails, roles, and expirations. **Those claims are merely untrusted data until a verifier validates them per protocol and trust model.**

### 8.1. Three levels to distinguish

| Operation | What it accomplishes | What it still has NOT proven |
|---|---|---|
| **Parse/decode** | Reads header and payload bytes/JSON when unencrypted | Does not prove who created the token or whether it was altered |
| **Cryptographic verify/decrypt** | Verifies signature/JWE protection per profile and trusted keys | Does not yet prove issuer/audience/purpose/time fit the application |
| **Application validation + authorization** | Checks required claims, token purpose, scope, and policy | Only after this step is there a basis to allow the action |

A JWT with a valid signature yet `aud=payments-api` **must not be accepted by Orders API** just for sharing an issuer. A valid JWT with `scope=orders:read` still does not authorize editing Bob's order.

### 8.2. Verifying signatures against trusted configuration

For a signed JWT (JWS) at a resource server, logical flow:

```text
token = parseJWT(input)
reject if malformed or wrong token profile

trustedIssuer = configured "https://identity.example.test/"
trustedKeys   = configured JWKS / key source for that issuer
allowedAlgs   = issuer/client-specific allow-list

verify JWS signature using trusted key and allowed algorithm
reject if signature invalid, alg disallowed, key untrusted

validate iss == trustedIssuer
validate aud includes this intended API/client, by token purpose
validate exp / nbf / required time claims
validate token type/profile and any required claims

for access token at API:
    map verified subject/client and scopes
    enforce object/tenant/field-level authorization

for ID token at OIDC client:
    apply OIDC ID Token validation rules
    ensure nonce/authentication context when required
```

This is **pseudocode**, not a JWT verification library. In production, use a **maintained JWT/OIDC library** and explicitly configure trusted sources/algorithms; never implement JWS/JWE cryptography from scratch.

### 8.3. Common verification mistakes

1. **Accepting `alg=none`** even though the contract requires signatures.
2. **Trusting the `alg` value from the token** to pick verification mode without a server allowlist.
3. **Fetching signing keys from a URL proposed by the token** without verifying source/issuer.
4. **Skipping audience checks** or letting tokens from one issuer work across all APIs.
5. **Accepting ID tokens as access tokens**, or vice versa, by skipping token type/purpose checks.
6. **Reading `exp` from an unverified payload only**.
7. **Allowing overly wide clock skew**, inadvertently accepting expired tokens long past expiry.
8. **Taking role/tenant claims from sources other** than trusted issuer/subject context.
9. **Treating `email` as a globally immutable user ID**; emails can change, whereas `sub` is scoped to the issuer.
10. **Misusing `kid`** as an unchecked file path or SQL value, or treating `kid` as proof a key is trusted.

### 8.4. Distinguishing `iss + sub` from email

In OIDC, `sub` identifies the subject under the issuer. Identifiers may be **public** or **pairwise subject identifiers** per OP policy. Two apps can observe two different `sub` values for the exact same person.

Therefore:

- Never assume email is a unique account ID in every scenario.
- When linking accounts, identify by **issuer + subject** under a sound trust model.
- Check `email_verified` when the application genuinely relies on verified emails, yet never treat an email claim as an authorization role.
- Never assume people sharing a `name` or profile picture are the same account.

### 8.5. JWKS rotation and caching

Authorization servers / OIDC providers rotate signing keys. Clients/resource servers typically fetch **JWKS** from a configured trusted source, cache reasonably, and refresh when needed.

Never treat key rotation as a reason to **fetch keys from arbitrary hosts** or skip issuer/audience checks. Caching JWKS differs from caching access tokens:

- **JWKS:** public key metadata list; manage freshness and rotation per provider.
- **Access token:** authorization-capable credential; protect secrecy, lifetime, and revocation.
- **Introspection results:** opaque token state metadata; caching too long delays visibility of revocation.

### 8.6. JWTs can leak data even when the signature is valid

The payload of a compact JWS JWT is typically readable by anyone holding the token:

```json
{
  "sub": "user-7f2c",
  "email": "alice@example.test",
  "address": "Example Street",
  "roles": ["customer"]
}
```

Never place unnecessary private data inside access tokens merely because the JWT is signed. **Signing is not encrypting.** When payload confidentiality is needed, consider JWE or opaque tokens/minimal claims per profile and real requirements.

## 9. How resource servers handle HTTP 401/403

OAuth 2.0 access tokens are commonly carried using Bearer token usage (RFC 6750). Distinguish **token authentication** outcomes from **resource authorization** outcomes.

### 9.1. Missing access token: 401 with challenge

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0
Cache-Control: no-store

```

In the HTTP authentication framework, `401 Unauthorized` means the request **lacks valid authentication credentials** for the protected resource. A `401` response must include at least one appropriate `WWW-Authenticate` challenge.

When the client sent no token at all, the server normally **need not emit `invalid_token`**, as no token was provided to check.

### 9.2. Unaccepted token: 401 invalid_token

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_DA_HET_HAN>

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-token",
  "title": "Invalid access token",
  "status": 401
}
```

The token may be expired, revoked, wrong issuer/audience, invalid signature/profile, or rejected by token policy. **Never expose detailed cryptographic reasons** or the raw token in the response.

Distinguish:

- **`WWW-Authenticate`:** response header carrying Bearer challenge and error code.
- **`Content-Type: application/problem+json`:** error body media type per RFC 9457.
- **`HTTP/1.1 401`:** actual received HTTP status, never overridden by `"status"` inside JSON.

### 9.3. Valid token lacking scope: 403 insufficient_scope

Client tries editing an order with a read-only token:

```http
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <TOKEN_ONLY_ORDERS_READ>
Content-Type: application/json

{"note":"Deliver in the afternoon"}
```

API may return:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/insufficient-permission",
  "title": "Forbidden",
  "status": 403
}
```

Here **the token may be valid** yet its scope is insufficient. Never auto-refresh and retry infinitely with unchanged scope; request permission through an allowed grant flow or stop.

### 9.4. Token has scope yet object is outside tenant: 403 or masked 404

Suppose Alice holds `orders:read` yet order 913 belongs to Bob in another tenant. The server must still check **owner, tenant, state, and object policy**:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

HTTP allows servers to **conceal the existence** of forbidden resources using `404`. That is **not** an excuse to skip authorization. Logs and bodies must restrict exposing info about out-of-scope resources.

### 9.5. Token requests and resource requests can produce different errors

Do not confuse:

| Origin of error | Request | Typical error response |
|---|---|---|
| **Authorization endpoint** | Browser requesting code/login | Redirect with OAuth error parameters per protocol, or user interaction UI |
| **Token endpoint** | Client exchanging code/refresh/client credentials | OAuth token error JSON with fitting status |
| **Resource server** | Client sending Bearer access token to API | HTTP 401/403 with `WWW-Authenticate` when applicable |
| **Gateway/Proxy/WAF** | Request blocked before origin | 401/403/407/429/5xx or HTML depending on layer |

A token endpoint may return `invalid_grant` when a code is wrong/expired; a resource server may return `invalid_token` when an access token is wrong. The two error codes **do not share the same context**.

### 9.6. Example of token endpoint rejecting a code

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

`invalid_grant` at the token endpoint can relate to an invalid, expired, mismatched redirect/client, or reused code depending on the case. Never translate this response into `403 insufficient_scope` at Orders API.

### 9.7. Proxy authentication remains a separate case

If a forward proxy demands credentials:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-proxy"
Content-Length: 0

```

This is a **`Proxy-Authenticate`/`Proxy-Authorization`** issue, not an OIDC ID token or Orders API access token. Never send an origin Bearer token to the proxy just because `407` appeared.

## 10. Security checklist for Authorization Code + PKCE

### 10.1. Values that must be bound together

```text
Client transaction:
  expected issuer
  client ID
  redirect URI
  state
  code_verifier
  nonce (if any)
  associated user-agent/session

Authorization callback:
  code
  returned state
  expected issuer/AS context

Token exchange:
  code + client identity + redirect URI + code_verifier

OIDC validation:
  trusted issuer, intended client audience, signature, exp/iat,
  nonce/auth_time when flow and request require
```

Never process a callback from **any arbitrary authorization server** just because the URI contains `code=...`. Multi-issuer systems must defend against **authorization server mix-up** using issuer/transaction binding and measures per OAuth security BCP.

### 10.2. Redirect URIs can become severe vulnerabilities

If the server permits wildcard redirects or the client has an open redirect endpoint, authorization codes or response data can be sent to untrusted targets. You must:

1. Register exact callback URIs per policy.
2. Never pass an unchecked user-supplied `returnUrl` into `redirect_uri`.
3. Bind `state`/callback to the login transaction.
4. Never log raw authorization codes, states, or ID tokens.
5. Use HTTPS with controlled platform/standard exceptions only.

PKCE **mitigates interception of an authorization code when the attacker lacks the verifier**, yet does not make an XSS-vulnerable client or spoofed issuer safe.

### 10.3. State and nonce do not replace each other

**`state`** binds to the client authorization transaction, especially useful against authorization response CSRF/injection. **`nonce`** binds an OIDC authentication request to the ID token when required by flow or sent by the client.

If the client sent a nonce, it must verify the nonce inside the ID token per appropriate rules. Never treat matching `state` as sufficient to skip ID token signature/audience/expiry checks.

### 10.4. Public clients cannot hide a client secret

Browser JavaScript, mobile apps, and native binaries **cannot guarantee secrecy of a statically embedded client secret**. Therefore:

- Never embed `client_secret` in frontend source/bundles.
- Use PKCE and appropriate public-client authentication assumptions.
- For backends/BFFs with secret-protecting environments, client authentication at the token endpoint can use confidential-client methods per provider contract.
- Protect tokens, callbacks, sessions, and CORS/CSRF if the web app uses cookies.

### 10.5. Access tokens in browsers vs. backends

A frontend directly holding Bearer tokens must account for **XSS, malicious extensions, token storage, and lifetimes**. An alternative model is **Backend-for-Frontend (BFF)**:

```text
Browser -- session cookie --> BFF/backend
BFF -- access token --> Resource API
```

In this model, the backend retains the access token instead of shipping it to frontend JavaScript. **However, browser sessions need CSRF/session controls**, and the backend must still verify principal and object permissions.

### 10.6. Refresh token rotation and replay

If the client receives a refresh token, handling must follow issuer policy (rotation, reuse detection, expiration, revocation, and sender constraints when required).

If a pure **Bearer** token is stolen and replayed, whoever holds it can generally use it while it remains valid. **Sender-constrained token** mechanisms like mTLS-bound access tokens or DPoP (RFC 9449) reduce replay by requiring key/certificate proof, yet only when fully implemented and verified.

Sender constraints **never** eliminate scope/owner/tenant checks.

## 11. Caching, redirects, CORS, and content negotiation in OAuth/OIDC

OAuth/OIDC uses standard HTTP methods and headers, so all caching, redirect, browser, and proxy mechanics still apply. **Never ignore fundamental HTTP behavior just because a token is “OAuth standard.”**

### 11.1. Token responses and sensitive data require no-store

A successful token endpoint response may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"access_token":"<ACCESS_TOKEN>","token_type":"Bearer","expires_in":900}
```

`Cache-Control: no-store` directs caches not to store the response contents under HTTP caching rules. This policy is vital because **tokens can grant API access**, not merely harmless JSON values.

However, this directive **cannot erase** tokens already:

- Printed into application/proxy debug logs.
- Recorded in APM spans or exceptions.
- Saved into unsuitable browser storage.
- Put into analytics URLs or forwarded to other hosts.

### 11.2. Shared caching of resource responses with Authorization

An API returning private data might choose:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept

{"orderId":812,"owner":"alice"}
```

Per **RFC 9111**, shared caches face special restrictions for responses to requests containing `Authorization`; certain cache directives may permit reuse under standard conditions.

Never conclude:

- “Because there is a Bearer token, CDNs definitely won't cache user data.”
- “Adding `Vary: Authorization` suffices for every private response.”
- “If a token was previously valid, cached entries stay usable after the user loses access.”

Policies must examine **`Cache-Control`, cache keys, tenants, scopes, revocation, and freshness/revalidation**. ETag/`304 Not Modified` does not replace authorization: a revoked token or de-authorized user must never be served another party's cached representation merely because validators match.

### 11.3. Redirects in OAuth are intentional, yet still require control

Authorization Code Flow uses **302/303 redirects** in browsers to reach authorization endpoints and callbacks. That **does not authorize** an HTTP API client to blindly forward:

```http
Authorization: Bearer <ACCESS_TOKEN>
```

to whatever host appears in `Location`.

Dangerous example if a library auto-forwards tokens:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

The subsequent request to `other.example.test` crosses **origins**; check URL, scheme, host, port, audience, authentication scope, and credential-forwarding policies. Some clients drop Authorization on origin changes, yet **never assume all libraries/configs behave alike**.

Additionally, `307 Temporary Redirect` and `308 Permanent Redirect` normally preserve method/body per HTTP semantics; exercise extra caution against replaying `POST /token` carrying `code_verifier`, client credentials, or refresh tokens.

### 11.4. CORS for browsers sending Authorization

A browser script at `https://app.example.test` calling `https://api.example.test` with Authorization typically triggers preflight:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

The server can return a fitting CORS policy:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

**Preflight does not authenticate the user** and does not decide object-level permissions. A browser permitted to send GET can still receive HTTP `401` or `403` from Orders API.

Never treat `Access-Control-Allow-Origin` as a mechanism blocking cURL or backend clients. CORS is a browser policy, not server-side authentication/authorization.

### 11.5. OIDC login in browsers can use session cookies

After verifying an ID token, a backend can establish its **own session** for the browser:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: __Host-session=<SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0

```

This application session cookie **is not an ID token**, and browsers may send cookies automatically per Domain/Path/SameSite/credentials mode. When using cookies for write actions, **CSRF** defenses are still needed; `HttpOnly` prevents direct JS cookie reads, yet **does not block CSRF**.

Never fold multiple `Set-Cookie` fields into a simple comma-separated header list. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` when supported by browsers.

### 11.6. Content-Type, Accept, and body

Each endpoint uses distinct representations:

| Step | Typical request/response |
|---|---|
| Authorization request | Browser GET URL with query params and 302 redirect |
| Token request | `POST /token` with `Content-Type: application/x-www-form-urlencoded` |
| Token response | JSON with `Content-Type: application/json` and `Cache-Control: no-store` |
| Orders API success | Often `application/json` |
| Orders API error | Often `application/problem+json` (RFC 9457), custom JSON, HTML, or empty body |
| OIDC discovery | JSON metadata per issuer |
| JWKS endpoint | JSON Web Key Set per profile |

`Accept: application/json` on a request **does not force** every response to be JSON; gateways can emit HTML errors. Clients must inspect **actual received HTTP status + Content-Type** before parsing.

For `HEAD`, responses carry no content. `204 No Content` and `304 Not Modified` likewise carry no content to parse. OAuth/OIDC does not change those rules.

### 11.7. Headers must be handled properly across gateways

A deployment might look like:

```text
Browser / Backend Client
      |
      | HTTPS
      v
CDN/WAF/API Gateway
      | may verify Bearer token or emit 401/403/429
      v
Orders API
      | object/tenant-level policy
      v
Database
```

The origin must not blindly trust client-sent `X-User-ID: admin` if a gateway passes verified principal context. The gateway must **strip/overwrite** external headers, the origin must trust only protected connections/trust boundaries, and resource-level permissions must still be checked.

A `401` can be generated by the gateway before reaching the app. Without origin logs, trace request IDs across hops rather than assuming “the controller's JWT library threw 401.”

## 12. HTTP/1.1, HTTP/2, and HTTP/3: statuses and tokens retain semantics

Semantics of `Authorization`, `WWW-Authenticate`, and HTTP statuses do not change across versions:

| Feature | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Header carrying Bearer | `Authorization: Bearer ...` | `authorization: Bearer ...` in header block | Same semantics, header block over QUIC |
| 401 | Status line: `HTTP/1.1 401 Unauthorized` | `:status: 401` | `:status: 401` |
| 403 | Status line: `HTTP/1.1 403 Forbidden` | `:status: 403` | `:status: 403` |
| Body framing | Content-Length, chunked, or close per case | DATA frames + END_STREAM | HTTP/3 DATA/stream completion |
| Connection | TCP/TLS reusable | Multiplexed streams on HTTP/2 connection | HTTP/3 QUIC streams |

HTTP/2/3 omits reason phrases like `Unauthorized` on the wire. Clients simply inspect the actual numeric status code rather than relying on descriptive text.

### 12.1. TLS failure is not authentication failure

| Client observation | Classification |
|---|---|
| HTTP `401` with Bearer challenge | HTTP response present; missing/invalid credential per contract |
| HTTP `403` with `insufficient_scope` | HTTP response present; token permissions insufficient |
| HTTP `400` + `invalid_grant` from token endpoint | OAuth token exchange failure |
| DNS lookup failure | Error before any HTTP response |
| TLS certificate/hostname verification failure | Connection setup failure; **not 401** |
| Connect/read timeout before headers | May have **no HTTP status** |
| Body truncated after receiving 200 | Status arrived yet response content is incomplete |
| 502/504 from gateway | Intermediary/upstream error; does not prove invalid JWT |

### 12.2. Retries must separate new tokens from idempotency

When a client POSTs to create a payment and times out before receiving a response:

```text
Client --> API: POST /v1/payments + valid access token
Origin: may have already created payment
Client: lost connection before receiving status
```

There is no basis to assume “that's a 401 and the token expired.” Automatically grabbing a new token and POSTing again could create **two payments**. Use idempotency keys or status lookups per API contract, separate from OAuth concerns.

On a clear 401 response, clients may request a new token **if the flow allows**, yet must cap retries and check whether the request is safe to replay. On 403 insufficient scope, retrying with the same token grants no new permissions.

### 12.3. Clean up response bodies on every branch

A `401`/`403` response can have a JSON or HTML body. With streaming HTTP clients, **drain or close/cancel the stream** before discarding the response or retrying. Abandoning response streams on consecutive errors can exhaust connection pools or stall stream/flow-control resources even when the app's OAuth logic is sound.

With Java `HttpClient.BodyHandlers.discarding()`, finite bodies are consumed and dropped. With `BodyHandlers.ofInputStream()`, close the stream properly. In browser `fetch`, response bodies also have lifecycles; avoid leaving unused streams hanging indefinitely.

## 13. Java 11+: computing PKCE S256 properly

The goal of this example is illustrating PKCE S256 with **SecureRandom**, **SHA-256**, and **Base64URL without padding**, not implementing a full OAuth/OIDC client.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.util.Base64;

public final class PkceS256Example {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder URL_ENCODER =
            Base64.getUrlEncoder().withoutPadding();

    private static String randomUrlSafe(int byteCount) {
        byte[] bytes = new byte[byteCount];
        RANDOM.nextBytes(bytes);
        return URL_ENCODER.encodeToString(bytes);
    }

    private static String challengeS256(String codeVerifier)
            throws NoSuchAlgorithmException {
        byte[] bytes = codeVerifier.getBytes(StandardCharsets.US_ASCII);
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(bytes);
        return URL_ENCODER.encodeToString(digest);
    }

    public static void main(String[] args)
            throws NoSuchAlgorithmException {
        String codeVerifier = randomUrlSafe(32);
        String codeChallenge = challengeS256(codeVerifier);
        String state = randomUrlSafe(32);
        String nonce = randomUrlSafe(32);

        // Do not log verifier, state, or nonce in production.
        System.out.println("code_verifier length: " + codeVerifier.length());
        System.out.println("code_challenge length: " + codeChallenge.length());
        System.out.println("state/nonce generated for transaction.");

        // Store verifier, state, and nonce via secure transaction mechanism.
        // Send code_challenge + state to authorization endpoint.
        // Send code_verifier only to token endpoint when exchanging code.
    }
}
```

### 13.1. Explaining each component

- **SecureRandom:** generates unpredictable bytes rather than using standard `Random` for security values.
- **Verifier:** 32 random bytes Base64URL-encoded without padding yields a 43-character string, matching the PKCE verifier length range (43–128 characters).
- **Challenge:** SHA-256 of the **ASCII bytes** of the verifier, then Base64URL without padding.
- **State:** a separate random value **distinct** from verifier, bound to the authorization transaction.
- **Nonce:** a dedicated value used in OIDC when required by flow or sent by the client, checked in the returned ID token.

The PKCE verifier is not a permanent password or client secret. However, it **must stay secret within the transaction**: if an attacker obtains both the authorization code and verifier, PKCE no longer protects against that attacker.

### 13.2. Why not print full flow URLs to logs?

Authorization requests carry `state`, `code_challenge`, redirect URI, and scopes; callbacks carry the **authorization code**. A system should not log full URLs if doing so exposes transaction details or secrets. Log **request ID, flow phase, safe issuer ID, and outcome**, never raw codes/verifiers/tokens.

### 13.3. Why not hand-roll ID token verification in plain Java?

ID token validation encompasses:

1. Cryptographic signature/JWE processing.
2. Trusted issuer and key sources.
3. Audience containing client ID.
4. Expiration/issued-at and required claims.
5. Nonce, `auth_time`/`max_age`, `azp`, and additional rules **when applicable to the flow/profile**.
6. Key rotation, discovery, protocol errors, and issuer mix-up protections.

Using `Base64.getUrlDecoder()` and parsing JSON **is insufficient** and prone to vulnerabilities. Use a maintained OIDC/JWT library implementing profile validation; never copy a payload-decoding snippet to “log in.”

## 14. Java 11+: sending an access token to an API and distinguishing statuses

The next example shows a client already holding an **access token** targeted at Orders API, sending it via Bearer header, and reading HTTP status and challenges. It **does not** simulate an OIDC login or issue access tokens itself.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public final class OrdersApiBearerClient {
    public static void main(String[] args) {
        String accessToken = System.getenv("ACCESS_TOKEN");
        if (accessToken == null || accessToken.isBlank()) {
            System.err.println("Missing ACCESS_TOKEN for test environment.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + accessToken)
                .header("Accept", "application/json, application/problem+json")
                .GET()
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();
            System.out.println("HTTP status: " + status);

            if (status == 401) {
                List<String> challenges = response.headers()
                        .allValues("WWW-Authenticate");
                System.out.println("Authentication challenges: " + challenges);
                // Token missing/invalid/expired: acquire a new token only
                // through permitted flow, with bounded retries.
            } else if (status == 403) {
                System.out.println("Not authorized for this resource.");
                // May be missing scope or object-level authorization.
            } else if (status == 404) {
                System.out.println("Resource not found or masked.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Inspect Location; do not auto-forward token.");
            } else if (status >= 200 && status < 300) {
                System.out.println("Succeeded at HTTP level.");
            } else {
                System.out.println("Handle per API contract.");
            }
        } catch (IOException e) {
            System.err.println("Network/transport error: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request interrupted.");
        }
        // Do not log Authorization/accessToken.
    }
}
```

### 14.1. What the example demonstrates and does not demonstrate

Demonstrated:

- Sending `Authorization: Bearer` per API contract.
- Separating `401`, `403`, `404`, `3xx`, and network errors.
- Reading `WWW-Authenticate` on 401.
- Avoiding automatic token forwarding to uninspected Locations.
- Consuming and discarding a finite response body when only status/headers are needed.

Not demonstrated:

- Logging in/consenting with an authorization server.
- Verifying JWT signatures on the server.
- Refreshing tokens.
- Deciding order permissions on the resource server.
- Secure token storage across all platforms.

**Java `HttpClient.send()` does not throw `IOException` just for 401/403 statuses.** It returns an `HttpResponse`; exceptions typically indicate transport/I/O failures. This distinction is vital when writing retry logic.

### 14.2. Handling multiple WWW-Authenticate challenges

A response can carry:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="legacy"
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0

```

Java's `headers().allValues("WWW-Authenticate")` returns raw field values, **not a pre-parsed list of challenges/params**. Because commas also separate auth-params in Bearer/Digest, never call `split(",")` assuming each piece is a challenge.

Clients must choose schemes per **API contract and policy**, never converting an access token into Basic or sending two conflicting credentials in one request.

## 15. JavaScript fetch: separating error responses from network errors

A browser frontend issued an API access token can call:

```javascript
async function getOrder(orderId, accessToken) {
  const url = "https://api.example.test/v1/orders/"
    + encodeURIComponent(orderId);

  const response = await fetch(url, {
    method: "GET",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Accept": "application/json, application/problem+json"
    },
    redirect: "error"
  });

  if (response.status === 401) {
    throw new Error("Access token rejected");
  }
  if (response.status === 403) {
    throw new Error("No permission to read this order");
  }
  if (response.status === 404) {
    throw new Error("Order not found or inaccessible");
  }
  if (response.status === 204) return null;
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const contentType = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (contentType !== "application/json") {
    throw new Error("Body is not JSON per API contract");
  }
  return await response.json();
}
```

**Do not treat this snippet as a complete OAuth/OIDC login example.** It shows only an API call **after** the client already holds a valid access token. Browser token issuance, storage, and refresh must match the chosen flow and security model.

### 15.1. Fetch does not automatically reject on HTTP 401/403

For valid HTTP responses, `fetch` typically **resolves to a Response**, even when status is 401, 403, or 500. Conversely, DNS/TLS/network errors, CORS policy blocks, or blocked redirects make the Promise reject **leaving the script no HTTP status to read**.

Never map every `TypeError: Failed to fetch` to “token expired.” Check network/CORS/config and request ID/telemetry under authorized access.

### 15.2. CORS can prevent scripts from reading challenges

In cross-origin fetch, `WWW-Authenticate` is **not exposed to JavaScript by default**. If the app needs to read challenge details and policy permits, the server can expose:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin

```

This grants no access permission to the order; it only controls browser script access to the response header. Keep tokens and secrets out of `WWW-Authenticate`.

### 15.3. Session cookies after OIDC login are a separate matter

If the app uses a BFF:

```javascript
async function getProfileFromBff() {
  const response = await fetch("/v1/account", {
    credentials: "same-origin",
    headers: { "Accept": "application/json" }
  });
  if (response.status === 401) {
    throw new Error("Application session invalid");
  }
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  return await response.json();
}
```

The browser sends cookies per scope/policy; JavaScript needs no access token. However, **session cookies still require CSRF/XSS protections**, logout/invalidation, cookie attributes, and backend resource-level authorization.

## 16. cURL practice: observing each role

URIs are hypothetical. Commands target Unix shells and must be run only against **test APIs, accounts, and tokens you are authorized to use**.

```bash
# A. View public metadata of a hypothetical OIDC provider.
curl --http1.1 -i \
  https://identity.example.test/.well-known/openid-configuration

# B. View JWKS from the URL provided by the trusted issuer's discovery.
# This URI is illustrative; never assume it is the real jwks_uri.
curl --http1.1 -i \
  https://identity.example.test/.well-known/jwks.json

# C. Call Orders API without a token: view status and challenge.
curl --http1.1 -i \
  https://api.example.test/v1/orders/812

# D. Call resource API with an access token specifically for that API.
curl --http1.1 -i \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  https://api.example.test/v1/orders/812

# E. Try an operation needing orders:write in a sandbox environment.
curl --http1.1 -i -X PATCH \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"note":"Test note"}' \
  https://api.example.test/v1/orders/812

# F. Client credentials example at token endpoint.
# curl prompts interactively for the client secret if --user has only user ID.
curl --http1.1 -i \
  --user "$CLIENT_ID" \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'grant_type=client_credentials' \
  --data-urlencode 'scope=reports:read' \
  https://identity.example.test/token
```

Notes:

1. The `.well-known/jwks.json` URI is illustrative only; **use the exact `jwks_uri` from trusted metadata**, never assuming JWKS always lives at that path.
2. Metadata/JWKS responses do not prove an issuer is trustworthy merely because the URL uses HTTPS; the client must verify its **configured issuer** and trust.
3. `curl --user "$CLIENT_ID"` applies **only if the provider supports client authentication via HTTP Basic**. Providers may use `private_key_jwt`, mTLS, or other methods.
4. Providing a client secret directly on the command line can record it in shell history/process listings; the example avoids doing so.
5. `curl -v` or traces can print Authorization, tokens, secrets, codes/callback URLs. **Sanitize logs** before sharing.
6. Never use `curl -k`/`--insecure` to skip TLS verification.
7. Never use `-L` to blindly follow redirects with credentials; check origin, scheme, and forwarding policies.
8. `$ACCESS_TOKEN` and `\` line continuations follow Unix shell syntax. PowerShell uses `$env:ACCESS_TOKEN` and different line continuation.

### 16.1. An observation table when testing

| Request | Possible response | Meaning to verify |
|---|---|---|
| GET issuer discovery | 200 JSON metadata | Right issuer? Matching endpoints/JWKS? |
| GET protected API without token | 401 + WWW-Authenticate Bearer | Appropriate credential needed |
| GET protected API with expired token | 401 `invalid_token` | Token rejected |
| PATCH with read-only token | 403 `insufficient_scope` | Authorization insufficient |
| GET out-of-tenant order | 403/masked 404 | Object policy, not just scope |
| POST /token with bad code | 400 `invalid_grant` | OAuth token exchange failure |
| Callback with mismatched state | Client rejects transaction | Never exchange code just because callback has a code |
| TLS/DNS timeout | May lack status | Transport; do not classify as token error |

For investigation, log **status code, request ID, endpoint type, issuer ID, and policy outcome**, without logging raw access tokens, authorization codes, verifiers, refresh tokens, client secrets, or cookies.

## 17. Scenarios to practice identifying the right roles

### Scenario A — App wants user login via an identity provider

A web app wants users to log in through an OpenID Provider and receive a trusted subject identifier to create an application session.

**Question:** Should pure OAuth 2.0 or OIDC be chosen? What result matters on the client?

### Scenario B — Backend wants to read reports with no end user

```text
reporting-worker runs at 02:00.
No browser and no Alice/Bob logged in.
Service is granted reports:read.
```

**Question:** Can OAuth use client credentials? Are an ID token or user profile required?

### Scenario C — Access token has three parts

```text
eyJ... . eyJ... . AbC...
```

**Question:** Is seeing three parts enough to conclude the JWT is valid, the issuer is trusted, and the user has admin rights?

### Scenario D — ID token sent to Orders API

```text
ID token:
  iss = identity.example.test
  aud = web-app
  sub = alice
  signature = valid

Request:
  GET /v1/orders/812
  Authorization: Bearer <ID_TOKEN>
```

**Question:** Should Orders API accept it just because the signature is valid?

### Scenario E — JWT access token with wrong audience

```text
Token has valid signature, unexpired.
aud = payments-api
scope = orders:read

Request sent to orders-api.
```

**Question:** Can `orders:read` scope “save” the token?

### F — Code appears at callback

```http
GET /callback?code=<CODE>&state=<RETURNED_STATE> HTTP/1.1
Host: app.example.test

```

**Question:** Can this code be sent in Authorization Bearer to Orders API? What must the client check?

### Scenario G — PKCE challenge/verifier

```text
Client creates code_verifier and code_challenge(S256).
On authorization request, client sends code_challenge.
On token request, client sends code_verifier.
```

**Question:** Why didn't the client send the verifier in the authorization request? If the code is stolen while the verifier stays secret, what happens?

### Scenario H — State mismatch

```text
Authorization request had state = A.
Callback has state = B.
Callback appears to come from a known domain.
```

**Question:** Should the client exchange the code and log the user in right away?

### Scenario I — Nonce in OIDC

```text
Client sent nonce = N1.
Returned ID token contains nonce = N2.
ID token signature is valid.
```

**Question:** Can the ID token be accepted because the signature is valid?

### Scenario J — Decoding JWT payload

```json
{"sub":"alice","role":"admin","aud":"orders-api"}
```

**Question:** A script Base64URL-decodes this and sees `role=admin`. Can the user be elevated?

### Scenario K — JWT with five parts

```text
a.b.c.d.e
```

**Question:** Can you conclude this is definitely not a JWT because JWTs “always have three parts”?

### Scenario L — UserInfo returns a different subject

```text
Verified ID token: sub=user-001.
UserInfo response: sub=user-999.
```

**Question:** Should the OIDC client merge those profile claims into the same user or reject?

### Scenario M — Read-only token, PATCH request

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Length: 0

```

**Question:** Is this an authentication or authorization error? Should the client infinitely refresh with the same scope?

### Scenario N — Reading an object outside tenant

```text
Alice has valid access token scope=orders:read.
GET /v1/orders/812 owned by Alice -> 200.
GET /v1/orders/913 owned by Bob in another tenant -> 200 with Bob's JSON.
```

**Question:** Is the issue in the JWT library or object-level authorization?

### Scenario O — Client credentials yet UI shows Alice

```text
Backend acquires token via grant_type=client_credentials.
Frontend displays "Logged in as Alice"
based solely on the backend's token.
```

**Question:** Why is this interpretation unfounded?

### Scenario P — Refresh token sent by mistake

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <REFRESH_TOKEN>

```

**Question:** How must the resource server handle token purpose?

### Scenario Q — Logout with unexpired JWT

```text
Application clears client cookie and displays "Logged out."
Orders API still accepts a copied signed JWT access token
for the remaining 10 minutes.
```

**Question:** Why doesn't UI logout automatically revoke all access tokens? What must be designed?

### Scenario R — Cross-origin redirect after Bearer

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

**Question:** Should a token meant for `api.example.test` be sent to this host? Does OIDC redirect permit doing so?

### Scenario S — CORS preflight succeeded

```text
Browser sends OPTIONS preflight for GET with Authorization.
Gateway returns 204 and allows Authorization header.
Subsequent actual GET uses an under-scoped token.
```

**Question:** Did preflight authorize GET?

### Scenario T — Token endpoint `invalid_grant`

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

**Question:** Is this Orders API returning 403 `insufficient_scope`?

### Scenario U — Backend trusts `kid` in token as URL

```text
JWT header has kid = "https://attacker.example.test/key".
Backend downloads the key from that address and verifies the JWT.
```

**Question:** Why is this a dangerous way to build a trust model?

### Scenario V — Cache serves Alice's response to Bob

```text
Alice GET /v1/orders/812 -> 200 private data.
CDN caches by path only.
Bob GET same path -> receives Alice's data.
```

**Question:** Is OAuth scope wrong, or are caching/authorization broken?

### Scenario W — Payment POST times out

```text
Client POST /v1/payments with valid token.
No response received due to timeout.
Client wants to fetch a new token and POST again immediately.
```

**Question:** Can you be certain the previous request was not processed?

### Answers and explanations

1. **A:** Use **OIDC** for interoperable authentication; the client verifies the **ID token** (issuer, audience, signature, expiry, and flow checks) to identify the subject, and may then create its own session.
2. **B:** **OAuth 2.0 client credentials** can be used per issuer/policy; this grant requires no end user or OIDC ID token.
3. **C:** No. Three parts suggest JWS Compact, yet guarantee neither valid JSON/signature, trusted issuer, matching audience, nor permissions.
4. **D:** No. `aud=web-app` is the client audience, not Orders API. An ID token is not an access token for business APIs.
5. **E:** No. Wrong audience must be rejected even when scope and signature appear valid.
6. **F:** No. An **authorization code** is used solely to exchange for tokens at the token endpoint, after the client checks state/transaction and uses PKCE/client/redirect binding.
7. **G:** The verifier stays secret so an intercepted code cannot be exchanged for tokens alone. The client sends only the challenge upfront and supplies the verifier at the token endpoint. It does not protect if the attacker also captures the verifier.
8. **H:** No. A mismatched state indicates a broken or tampered transaction; reject it rather than blindly exchanging the code.
9. **I:** No. When nonce is sent/required, the client must verify it matches the ID token; a valid signature does not replace transaction binding.
10. **J:** No. Decoding reads unverified JSON; even a trusted role still needs resource/tenant/action policy checks.
11. **K:** No. A JWT may use five-part **JWE Compact**; the profile dictates parsing/validation.
12. **L:** Must reject / not merge UserInfo claims into the ID token's user when `sub` mismatches per OIDC.
13. **M:** `403 insufficient_scope` is a Bearer authorization failure. Resending the old token/scope grants no permissions.
14. **N:** **BOLA/IDOR**: missing object/tenant check in the API. Passing JWT verification does not replace permission checks.
15. **O:** Client credentials represent the **client/service**, never proving an end user Alice.
16. **P:** Refresh tokens belong at the authorization server/token endpoint, not resource APIs; check token purpose/audience and reject misused tokens.
17. **Q:** If an API verifies JWTs locally without revocation lookups, tokens remain valid until `exp`. Explicitly design lifetime, revocation, session state, and logout semantics.
18. **R:** Never auto-forward credentials across origins; OIDC browser redirects bind client/issuer and never turn access tokens into secrets sent to arbitrary Locations.
19. **S:** No. Preflight merely allows the browser to send the request under CORS policy. The actual GET still enforces AuthN/AuthZ and may return 403.
20. **T:** No. This is an **OAuth token endpoint error** `invalid_grant`, distinct from Resource API Bearer `insufficient_scope`.
21. **U:** `kid` is a key identifier **within a trusted key source**, not an instruction to download keys from an attacker-proposed URL. Pin JWKS/issuer and algorithms.
22. **V:** The shared cache served a private representation to the wrong principal. Fix cache isolation/policy/authorization; token scopes alone cannot solve this.
23. **W:** No. The origin may have already created the payment. Use an **idempotency key** or status lookup per API contract before retrying, separately from OAuth.

## 18. Checklist distinguishing OAuth 2.0, OIDC, and JWT

1. **State the goal clearly:** delegating API calls, authenticating users, or token format.
2. **Use OAuth 2.0 for access delegation:** identify client, authorization server, resource server, and resource owner if any.
3. **Use OIDC when interoperable user login identity is needed:** request `openid` and verify ID tokens per OIDC.
4. **Do not treat JWT as a login protocol:** JWT is only a claims format protected per profile.
5. **Do not assume access tokens are always JWTs:** opaque tokens follow issuer/resource contracts.
6. **Never use ID tokens as access tokens:** audience/purpose and recipients differ.
7. **Never use refresh tokens to call business APIs:** refresh only at the authorization server when permitted.
8. **Never use authorization codes to call APIs:** codes are temporary artifacts for token exchange.
9. **For browser/native apps, use recommended grants:** typically Authorization Code + PKCE per current security requirements.
10. **Generate state, verifier, and nonce securely:** use secure randomness and transaction binding.
11. **Validate callbacks:** state, issuer context, redirect URI, code/PKCE, and mix-up protections.
12. **Keep client secrets in confidential clients:** never hard-code in public frontends/native apps.
13. **Verify ID tokens thoroughly:** signature/JWE, issuer, client audience, exp, iat, and flow checks.
14. **Verify JWT access tokens per profile:** trusted keys, allowed algorithms, issuer, audience, expiry, and token purpose.
15. **Never trust claims before verification:** Base64URL decoding proves no permissions.
16. **Distinguish subject from email:** use issuer + sub per OIDC; email/name are not immutable identities.
17. **Authorize at the resource API:** scope, action, owner, tenant, resource state, and field-level policy.
18. **Choose accurate HTTP statuses:** 401/challenge for missing/invalid tokens, 403 for insufficient permission, masked 404 when concealing.
19. **Separate token endpoint errors from resource API errors:** `invalid_grant` differs from `invalid_token`/`insufficient_scope`.
20. **Protect tokens/codes/verifiers:** proper TLS, no logging, avoid query URIs outside evaluated protocol cases.
21. **Never blindly follow redirects with credentials:** check origin, scheme, host/port, and method/body.
22. **Design token lifetime/revocation:** refresh token rotation if issued, bound reuse, and revocation latency.
23. **Address browser threats:** XSS for JS tokens, CSRF for session cookies, CORS/preflight do not replace authorization.
24. **Guard gateway trust boundaries:** strip self-declared identity headers and enforce policies at the object layer.
25. **Prevent shared caches from leaking representations:** Cache-Control/keys/isolation and rules for Authorization.
26. **Separate transport errors from HTTP responses:** TLS/DNS/timeouts do not equal 401 or 403.
27. **Retry per contract:** separate invalid tokens, missing permissions, rate limits, network errors, and idempotency.
28. **Close/consume response streams:** avoid connection-pool/flow-control leaks after 401/403 responses.
29. **Test common confusions:** ID token calling APIs, wrong-audience JWTs, cross-tenant BOLA, bad state/nonce, PKCE mismatch, and code replay.
30. **Audit without exposing secrets:** request IDs, safe client IDs, issuer/policy decisions/status, never tokens or codes.

**Conclusion:** **OAuth 2.0** answers how a client is **authorized to use protected resources**; **OpenID Connect** adds a mechanism to **authenticate user identity for clients** using **ID tokens**; **JWT** is a **claims/token format** usable for ID tokens or access tokens yet **does not itself define access permissions or login**. Across the HTTP journey, a browser may receive `302` and an authorization code, the client exchanges it via `POST /token` for an access token and (with OIDC) an ID token, and only then does the resource API receive `Authorization: Bearer <ACCESS_TOKEN>` and decide permissions per method/resource/tenant. **Picking the right token for the right recipient, verifying thoroughly, and authorizing at the resource** matter far more than whether a token looks like a JWT.
