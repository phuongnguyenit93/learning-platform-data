# Client

## Learning objectives

In the **OAuth2 roles** chapter of the token security module, the **Client** is the application requesting access to protected resources through an **Authorization Server (AS)** according to system policy. A Client may serve a user, operate under a service's own identity, or also act as a Resource Server in another interaction. Understanding the Client accurately prevents a common design mistake: seeing an application with a `client_id` or holding an access token and automatically assuming it is an **authenticated user** or **a party allowed to call any API**.

After this lesson, you will be able to:

1. Define the **Client** role and distinguish it from the **Resource Owner**, **Authorization Server**, and **Resource Server** in OAuth 2.0.
2. Explain **public client**, **confidential client**, `client_id`, client authentication, and why JavaScript/mobile code cannot keep a client secret as a true secret.
3. Trace the Client in **Authorization Code + PKCE** and **Client Credentials** flows, distinguishing delegated access from application/service access.
4. Understand **access token**, **refresh token**, and **OIDC ID token** by their proper recipients and purposes; distinguish `client_id`, `sub`, `aud`, and `scope`.
5. Design client registration, redirect URIs, permission scopes, token storage, rotation, and protection against token theft/replay.
6. Analyze the Client across **SPA**, **native/mobile**, **web backend/BFF**, and **microservices**, along with testing scenarios.

## 1. Who is the Client in OAuth 2.0?

OAuth 2.0 describes four primary roles:

| Role | Core responsibility | Example |
|---|---|---|
| **Resource Owner** | Entity capable of granting access to protected resources under the system model. | A user who owns order data; sometimes another entity depending on the system. |
| **Client** | Application requesting access to resources, with appropriate permission or authorization context. | The Spend Insights app reading a user's order history. |
| **Authorization Server (AS)** | Authenticates/authorizes per the appropriate flow, evaluates policy, and issues access tokens. | `https://auth.example.test`. |
| **Resource Server (RS)** | Stores/serves protected resources, receives and verifies access tokens, and enforces permissions. | Orders API at `https://api.example.test`. |

**Client is not synonymous with user.** A reporting app can call the Orders API **on behalf of** a consenting user; here the client is the app, while the principal/resource owner is represented separately depending on the flow and profile. A scheduled background service is also a Client when it requests a token using its own identity, even with **no interacting end user**.

### A concrete context

~~~text
User:                user-123
Client application:  spend-insights-web
Authorization Server: https://auth.example.test
Resource Server:     Orders API, audience orders-api
Purpose:             View orders that user-123 is permitted to see
~~~

In this model:

- The user interacts with the application and may be asked by the AS to sign in/consent.
- The Client requests the `orders:read` permission for the Orders API.
- The AS decides whether to grant access and issues a token with appropriate audience/scope.
- The Client presents the **access token** to the Orders API.
- The Orders API verifies the token and checks the principal's permissions on **each individual order**.

### Role diagram

~~~mermaid
flowchart LR
    U["Resource Owner (user)"] -->|"Interacts / consents when required"| C["Client: Spend Insights"]
    C -->|"Authorization request / token request"| AS["Authorization Server"]
    AS -->|"Authorization code / access token per flow"| C
    C -->|"Access token + API request"| RS["Resource Server: Orders API"]
    RS -->|"Permitted data"| C
    AS -.->|"Issuance rules, verification keys, or introspection"| RS
~~~

This is a **conceptual** diagram: in Authorization Code, the browser also performs redirects between the Client and AS; not every arrow represents a backend-to-backend HTTP call.

## 2. Roles are relationships in an interaction, not fixed labels

A service can act as a **Resource Server** for an incoming request, yet become a **Client** when calling another service.

Example:

~~~text
Shop Frontend (Client A)
    -> Orders API (Resource Server for A)
         -> Billing API (Resource Server for Orders)
~~~

The Orders API is an RS when receiving an access token from the frontend, while simultaneously becoming a Client toward Billing when it needs to call the Billing API. This role change **does not automatically allow Orders to forward the frontend's token to Billing**.

| Relationship | Party acting as Client | Party acting as RS | Token required |
|---|---|---|---|
| Shop calls Orders | Shop/BFF | Orders API | Token with audience matching Orders. |
| Orders calls Billing | Orders service | Billing API | Token issued for Billing per appropriate grant/policy. |
| Billing calls Audit | Billing service | Audit API | Token intended for Audit if Audit requires an access token. |

The AS and RS **may also be deployed together** within a single software system, yet the two responsibilities—issuing and receiving—remain distinct. Never treat a service being "internal" as a reason to skip issuer, audience, or permission checks.

**Rule:** determine roles **per call** and **per trust boundary**. Do not use the single word "client" to conflate the user, browser, backend, service, and registered application.

## 3. How is a Client registered with the Authorization Server?

Before a Client uses OAuth flows, the AS must know **which client** is registered and **which kinds of requests** it is permitted to make. This configuration is commonly called **client registration**.

Illustrative descriptor example:

~~~yaml
# Illustrative metadata, not a mandatory format for any specific AS.
client_id: spend-insights-web
client_type: confidential
allowed_grant_types:
  - authorization_code
redirect_uris:
  - https://app.example.test/login/oauth2/code/spend-insights
allowed_resources:
  - orders-api
allowed_scopes:
  - openid
  - profile
  - orders:read
require_pkce: true
client_authentication_method: private_key_jwt
~~~

Such configuration typically helps the AS control:

1. **`client_id`:** the application's registered identifier, used to identify the client in requests.
2. **Client type:** `public` or `confidential` depending on the ability to protect credentials in the deployment environment.
3. **Grant types:** whether the client may use `authorization_code`, `client_credentials`, or other supported grants.
4. **Redirect URIs:** registered destinations for returning authorization responses, validated per protocol rules.
5. **Client authentication:** for a confidential client, authenticating the client at the token endpoint using a supported method.
6. **Resources/audiences and scopes:** which APIs the client may request tokens for, and the maximum permissions it can ask for.
7. **Additional policies:** PKCE, TTL, refresh tokens, assurance levels, consent/admin approval, and sender-proof requirements.

**`client_id` is not a secret.** It is included in OAuth requests and is often visible to the browser. Never treat a caller knowing `client_id=spend-insights-web` as proof that the request truly originated from Spend Insights' code or servers.

### Redirect URIs must be strictly managed

The AS must match the redirect URI against registered values according to the applicable profile's rules; never let a caller arbitrarily direct the authorization code to an attacker's host. Standard-defined exceptions (such as certain native loopback flows) must also be enforced accurately rather than turned into arbitrary wildcards.

Dangerous example:

~~~text
Registered: https://app.example.test/callback
Requested:  https://attacker.example.org/collect
~~~

If the AS accepts arbitrary `redirect_uri` values, an attacker can steal the authorization response. The Client itself must also avoid creating open-redirect endpoints that others could abuse when constructing callback URLs.

## 4. Public client vs. confidential client

OAuth classifies clients by **their ability to keep credentials confidential**, not merely by whether the app is "internal", "third-party", or uses HTTPS.

### Public client

A **public client** cannot securely keep long-lived credentials like a client secret hidden from users of the execution environment. Examples:

- A **Single-Page Application (SPA)** running JavaScript in a browser.
- A **native/mobile app** installed on a user's device.
- A desktop application or device whose deployment environment cannot protect a shared secret.

If you embed:

~~~javascript
// NO security value: the secret is exposed in code distributed to the user.
const clientId = "shop-spa";
const clientSecret = "THIS_IS_NOT_A_SECRET_IN_THE_BROWSER";
~~~

anyone inspecting the bundle or analyzing the application can extract the client secret. **Adding a client secret does not turn an SPA into a confidential client.** Public clients must use appropriate protections such as **Authorization Code + PKCE**, managed redirect URIs, state/CSRF defenses, and careful token storage.

### Confidential client

A **confidential client** can protect credentials in an environment it controls, such as:

- A web backend running on managed server infrastructure.
- A BFF holding tokens and performing token exchanges server-side.
- A service-to-service daemon with properly protected secrets, private keys, or client certificates.

Client authentication may use `client_secret_basic`, `private_key_jwt`, or mTLS when supported by the AS and suitable for policy. **Not every confidential client needs to use the same method.**

### Comparison table

| Property | Public Client | Confidential Client |
|---|---|---|
| Typical execution environment | Browser, user's device. | Controlled backend/service. |
| Static client secret | Cannot be kept as a true secret. | Can be protected if managed properly. |
| `client_id` | Public. | Also a public identifier, not a secret. |
| Client authentication at token endpoint | Cannot rely on a shared secret embedded in the app. | Required per registered method when profile/AS mandates it. |
| Authorization Code + PKCE | Critical safeguard when using the code flow. | Should also apply PKCE per modern security policy. |
| Token storage | Must account for XSS, compromised devices, lifecycle. | Can hold tokens/secrets on the backend, still requires protection. |
| Primary risks | Token/code exposure, XSS, deep-link/callback hijacking. | Secret/key leakage, SSRF, logs, overly broad system permissions. |

**Architectural note:** a web product with both a JavaScript frontend and a BFF backend is not necessarily described by a single client type across all components. If the **BFF** itself is the OAuth Client performing code exchange and holding credentials, that OAuth client component can be confidential; the JavaScript frontend remains an untrusted environment for storing secrets.

## 5. The Client in Authorization Code + PKCE

This is the common flow when an application serves users. The Client does not ask the user to enter their password into the app to obtain tokens directly; it **redirects the user to the Authorization Server** to complete authentication and authorization decisions.

### Main steps

1. The Client generates **`state`** bound to the authorization request session and a random **`code_verifier`**, computing `code_challenge` per PKCE.
2. The Client sends the browser to the AS authorization endpoint with `client_id`, `redirect_uri`, `scope`, `state`, PKCE, and `resource` if supported by the AS.
3. The AS authenticates the user and evaluates user consent/policy as needed.
4. The AS returns an **authorization code** via the verified redirect URI, along with values allowing the Client to correlate the response with the request.
5. The Client verifies `state` and profile/issuer requirements, then exchanges the code at the token endpoint using `code_verifier`; confidential clients also authenticate if required.
6. The AS verifies the code is bound to the right client/redirect/PKCE, grant, and policy; issues an access token and possibly a refresh token per policy.
7. The Client calls the RS with an access token of the right audience/scope, and the RS enforces data-level authorization.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Browser
    participant Client as OAuth Client / BFF
    participant AS as Authorization Server
    participant RS as Orders API
    User->>Browser: Selects View orders
    Browser->>Client: GET /connect
    Client->>Client: Generates state, code_verifier/code_challenge
    Client-->>Browser: Redirects to AS authorize
    Browser->>AS: Authorization request with client_id, scope, state, PKCE
    AS->>User: Authentication / consent if needed
    AS-->>Browser: Redirects to registered callback with code + state
    Browser->>Client: GET callback with code + state
    Client->>Client: Validates state and authorization response
    Client->>AS: POST token with code, verifier + client auth if applicable
    AS-->>Client: Access token for Orders API
    Client->>RS: Authorization: Bearer access token
    RS->>RS: Validates issuer, audience, scope, and order permissions
    RS-->>Client: Permitted data
~~~

### Example authorization request

~~~http
GET /authorize?response_type=code&client_id=spend-insights-web&redirect_uri=https%3A%2F%2Fapp.example.test%2Fcallback&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders&state=<STATE_PLACEHOLDER>&code_challenge=<S256_CHALLENGE>&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

This is an **abbreviated request for explanation**, not a runnable request with placeholder values. `resource` is a parameter from **RFC 8707** when supported by the AS, not necessarily supported by default on every AS. The AS may map the resource URI to the `orders-api` audience per contract.

### Distinguishing state, PKCE, consent, and client authentication

| Mechanism | Primary function | Does not replace |
|---|---|---|
| **`state`** and session binding | Binds the authorization response to the request, helping prevent CSRF/login mix-up by design. | Does not protect an authorization code stolen outside the PKCE context. |
| **PKCE** | Binds the authorization code to the `code_verifier` generated and held by the client for the transaction. | Not a user password and does not make a client confidential. |
| **User consent** | Approves granting permissions to the client when required by the system. | Does not override client/tenant policies. |
| **Client authentication** | Proves a confidential client's identity at the token endpoint. | Does not prove the user has permissions on individual records. |
| **Audience/scope** | Restricts which API and which operations a token is intended for. | Does not replace object-level authorization at the RS. |

Never use an empty `state`, a static `code_verifier` across all users, or arbitrary redirect URIs. If a Client supports **multiple Authorization Servers**, it must also defend against **authorization server mix-up** and verify the issuer of authorization responses/tokens per profile.

## 6. The Client in the Client Credentials grant

Not every Client needs a signed-in user. A scheduled invoice-processing service can request an **access token for the application itself** using the `client_credentials` grant.

Example:

~~~text
Client:          billing-worker
Grant:           client_credentials
Resource:        https://api.example.test/billing
Requested scope: billing:read
Principal:       service/client identity per AS contract
Absent:          End-user consent for each token request
~~~

~~~mermaid
sequenceDiagram
    participant Worker as Billing Worker (Client)
    participant AS as Authorization Server
    participant API as Billing API
    Worker->>AS: Token request + client authentication + scope/resource
    AS->>AS: Verifies client, grant, audience/scope policy
    AS-->>Worker: Access token aud=billing-api
    Worker->>API: Authorization: Bearer service access token
    API->>API: Verifies issuer, audience, scope, and service permissions
    API-->>Worker: Result per policy
~~~

An illustrative token request:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <ENCODED_CONFIDENTIAL_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=billing%3Aread&resource=https%3A%2F%2Fapi.example.test%2Fbilling
~~~

`Authorization: Basic` is only one **client authentication method** for a correspondingly configured confidential client; production must use TLS, protect credentials, avoid logging secrets, and may use stronger methods such as private-key JWT or mTLS. `resource` depends on AS support for RFC 8707.

### Key differences

- **No end user** participates in each token request; the AS grants permissions based on **client/service policy**.
- The token does not automatically contain `sub=user-123` or represent a user account that called an upstream API.
- The Resource Server must check the **service principal** and application permissions, not treat `client_id` as a user ID.
- RFC 6749 states that refresh tokens **should not normally** be issued in `client_credentials`; the client typically uses its own credentials to request a new access token when needed.
- If a service needs to act **on behalf of a user**, design policy-governed delegation or token exchange rather than acquiring a broad-privilege service token to impersonate user permissions.

**Misconception:** "Client Credentials is just Authorization Code without a login screen." False: the two grants have **different principal contexts and authorization boundaries**.

## 7. Client ID, subject, audience, and scope: who is who in a token?

A JWT access token issued by an AS under a supported profile may contain:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "client_id": "spend-insights-web",
  "aud": "orders-api",
  "scope": "orders:read",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900
}
~~~

**This is only an illustrative payload**: it is not a signed access token and cannot be used to call an API.

| Claim/attribute | Question answered | Example |
|---|---|---|
| **`iss`** | Who issued the token and must be trusted by the RS? | `https://auth.example.test`. |
| **`sub`** | Which subject does the token describe per profile? | User or service principal determined by the AS. |
| **`client_id`** | Which OAuth Client did the AS associate with this token issuance? | `spend-insights-web`. |
| **`aud`** | Which Resource Server/recipient is allowed to accept the token? | `orders-api`. |
| **`scope`** | Which access scopes were granted to the token? | `orders:read`. |
| **`iat`, `nbf`, `exp`** | When was the token issued, and when does it become valid/expire? | NumericDate in Unix seconds. |

Key takeaways:

1. `client_id` **is not `sub`**. The Client is the application; the subject is the principal described by the token per policy/grant.
2. `client_id` **is not `aud`**. The Client receives/holds the token, whereas the **Resource Server** is the audience of the access token in this scenario.
3. `scope` **is not a list of all current permissions of the user**; it is the scope the AS granted to the client under the grant.
4. A valid `sub` **does not prove the bearer presenting the token is that user**. The token may have been copied or replayed.
5. JWT access tokens are not required to share the exact same structure across all systems; for **opaque access tokens**, metadata may be obtained by the RS via trusted introspection rather than a JWT payload.

### Severe anti-pattern example

~~~text
if token.client_id == "trusted-web":
    allow any admin operation
~~~

`client_id` can be useful to verify which client is permitted to use an API, but **it cannot replace scope, principal, audience, user/service permissions, or per-resource permissions**. Even a bearer token issued by the AS to a valid client can be stolen.

## 8. OAuth Client and OpenID Connect Relying Party

**OAuth 2.0** focuses on **resource access authorization**. **OpenID Connect (OIDC)** adds a user identity authentication layer. In OIDC, the Client is often referred to as a **Relying Party (RP)**.

When a Client requests the `openid` scope per OIDC, the AS acts as an **OpenID Provider (OP)** and can issue an **ID token** for the RP to verify the authentication result.

| Token | Where used | Typical content/meaning |
|---|---|---|
| **Access token** | Presented by the Client to the **Resource Server** per granted audience and scope. | API request authorization, may be JWT or opaque. |
| **ID token** | Processed by the **OIDC Client/RP** to determine user authentication results per profile. | Claims such as `iss`, `sub`, `aud=client_id`, `exp`; may include `nonce`, `auth_time`. |
| **Refresh token** | Presented by the Client at the **AS token endpoint** to obtain new tokens when allowed. | Sensitive credential maintaining the grant, not a token for calling an RS. |

An illustrative ID token payload:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "spend-insights-web",
  "iat": 1893456000,
  "exp": 1893456900,
  "nonce": "<CLIENT_REQUEST_NONCE>"
}
~~~

The Client/RP must verify the ID token strictly per the OIDC profile: issuer, audience, signature, expiration, `nonce` if required/applicable, and related flow checks. **Never send an ID token to the Orders API instead of an access token** just because both tokens are signed by the same OP. The Orders API is not the audience of this ID token.

In an OIDC app, the Client can use verified `(iss, sub)` to link internal accounts. Never use `email` as an immutable principal key or grant permissions merely because an email domain appears corporate.

## 9. A Client may request scopes, not grant them

A Client may request:

~~~text
requested = {orders:read, orders:write, payments:refund}
~~~

The AS must evaluate **client registration, resource, tenant, user, consent, grant, and policy**. Example:

~~~text
client_allowed = {orders:read, orders:write}
user_entitled  = {orders:read, orders:write}
tenant_policy  = {orders:read}
user_consented = {orders:read}

result: only orders:read can be granted under the illustrative policy
~~~

The AS may grant a narrower set of scopes or reject the entire request; **the Client must never self-escalate scopes** by tampering with request parameters or editing a JWT payload.

### Resource/audience is controlled by the AS

With RFC 8707, a Client can pass `resource` to indicate the desired target:

~~~text
resource=https://api.example.test/orders
scope=orders:read
~~~

The AS checks whether that target is permitted by policy and issues an access token with the appropriate audience, e.g., `aud=orders-api`. **`resource` and `aud` do not have to be identical strings**; mapping is determined by the AS/profile.

A Client cannot self-declare `aud=billing-api` and turn a token issued by the AS for Orders into a Billing token. Conversely, the Billing API must not accept a token just because it shares an issuer or has a similarly named scope.

### Consent is one condition, not unlimited authority

A user may consent to a Client viewing orders, but **cannot grant beyond** their own entitlements or tenant policy. An app consented for `orders:read` does not automatically receive `orders:write`. A first-party app or one with admin consent might omit a prompt every time, yet must still have its permissions bounded by the AS and RS.

## 10. How should the Client receive, store, and use tokens?

### Access tokens must go to the right Resource Server

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_ORDERS>
~~~

The RS checks:

- The token comes from a **trusted issuer**, with a properly configured JWT signature/key or trusted opaque token introspection.
- The **audience** targets the Orders API, not Billing or an OIDC client.
- `exp`, `nbf`, token type, revocation status, and sender proof if required.
- The `orders:read` scope was genuinely granted; owner/tenant permissions on order 42.

### Refresh tokens are not access tokens

The Client may receive a refresh token depending on the AS and policy. It is a credential used at the **token endpoint**, never sent with `Authorization: Bearer` to business APIs:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN_PLACEHOLDER>&client_id=<PUBLIC_CLIENT_ID>
~~~

The request above illustrates a **public client** and is simplified; if the refresh token is bound to sender proof or the AS requires extra checks, they must all be performed. For confidential clients, the AS also requires client authentication per the registered method; never assume passing `client_id` alone suffices.

A refresh token may only be used to request scopes within the authorized grant per policy; **it never expands permissions**. Refresh tokens require stronger lifecycle protection, rotation/reuse detection, secure storage, and revocation.

### Storage responsibility by environment

| Client type / model | Storage approach to consider | Risks to mitigate |
|---|---|---|
| **Web BFF/confidential** | Keep access/refresh tokens on the backend; browser holds only an opaque session ID in an `HttpOnly; Secure` cookie. | CSRF, XSS acting through the session, session fixation, backend secret leakage. |
| **SPA/public** | Minimize token lifetime in JavaScript; consider BFF or in-memory tokens when architecture requires. | XSS reading/using tokens, refresh policy, cross-origin issues, CSRF if cookies are used. |
| **Native/mobile/public** | OS secure storage/keystore, external system browser for authorization per best practices. | Backups, deep-link interception, malware, compromised devices, rotation. |
| **Backend service/confidential** | Secret manager/keystore, restrict access, never write tokens to logs. | Client credential leaks, long-lived tokens, overly broad service permissions. |

**`HttpOnly`** blocks JavaScript from reading cookies via normal APIs, but **does not stop XSS from sending requests** where the browser automatically attaches cookies. **`Secure`** restricts the browser to sending cookies over HTTPS; it does not encrypt cookies on disk. When cookies act as credentials, **CSRF protection** remains essential.

### Never put tokens in URLs

Bearer tokens in URL queries can end up in browser history, logs, proxies, analytics, and Referer headers. Prefer the `Authorization` header or an intentionally designed session cookie mechanism; never pass access/refresh tokens in URL query strings. Authorization codes must also be exchanged promptly, verified with PKCE, and never logged or reused.

## 11. The Client in SPA, native, BFF, and microservices

### 11.1. SPA running in a browser

An SPA is a **public client** when browser JavaScript directly performs the OAuth Client role. If it must request tokens directly, use Authorization Code + PKCE as supported by the AS and protect callbacks, state, and token storage. **Never embed secrets** into the JavaScript bundle.

Because XSS can steal or abuse existing access tokens, consider a **BFF** when the application has a trusted backend and needs stronger session isolation. DPoP can reduce the impact of a single copied token, though same-origin XSS can still instruct the client environment to use its keys.

### 11.2. Native/mobile app

Native apps are public clients in most designs because users control the device where the app is installed. Per best practices, use an **external user-agent/system browser** for authorization rather than collecting passwords inside an embedded WebView; use Authorization Code + PKCE. Redirects via app links/universal links or loopback must be verified per platform/profile to reduce the risk of another app intercepting the authorization response.

Do not treat a shared client secret packaged inside an APK/IPA as a secret. Store credentials using appropriate OS secure storage/keystore, protect refresh tokens, and support logout/rotation.

### 11.3. Web Backend for Frontend (BFF)

A BFF can act as a **confidential OAuth Client**: it keeps client credentials and access/refresh tokens on the backend, using a host-only session cookie with `HttpOnly; Secure; SameSite` for the browser.

~~~mermaid
sequenceDiagram
    actor U as User
    participant Browser
    participant BFF as Web BFF (OAuth Client)
    participant AS as Authorization Server
    participant RS as Orders API
    U->>Browser: Opens app and signs in
    Browser->>BFF: Start login
    BFF->>AS: Authorization Code + PKCE flow via browser
    AS-->>BFF: Code and token response via redirect/token steps
    BFF->>BFF: Stores tokens server-side, creates session
    BFF-->>Browser: Set-Cookie session HttpOnly + Secure
    Browser->>BFF: GET /orders + session cookie
    BFF->>BFF: Session/CSRF/authorization checks
    BFF->>RS: Sends access token with proper audience
    RS-->>BFF: Authorized data
    BFF-->>Browser: Appropriately filtered response
~~~

This diagram simplifies the redirects; the BFF must not skip `state`, PKCE, issuer/authorization response validation, client auth (if applicable), or consent/policy. **A BFF does not eliminate CSRF or XSS action risks**; it mainly reduces direct exposure of OAuth tokens in JavaScript.

### 11.4. Microservices calling each other

An Orders service can be an RS to the browser and simultaneously a Client when calling Billing:

~~~text
Browser -> Orders:
  token audience = orders-api

Orders -> Billing:
  needs token audience = billing-api
  and scope appropriate for Billing
~~~

Options when Orders calls Billing:

| Model | How it works | Important limitation |
|---|---|---|
| **Client Credentials** | Orders calls Billing using the Orders service's own identity/permissions. | Does not automatically carry the calling user's permissions. |
| **Token Exchange (RFC 8693)** | AS evaluates exchanging the token to issue a token with the right downstream audience/scope. | Not manual JWT editing; AS must support it and prevent privilege escalation. |
| **System delegated/on-behalf-of** | Preserves user context across downstream calls if supported by AS/profile. | Must verify subject, actor/client, audience/scope, and owner/tenant. |
| **Intentional multi-audience token** | Multiple RSs accept it if explicitly issued by AS and policy. | Expands blast radius if leaked; each RS still validates independently. |

**Never disable audience validation** on Billing just to forward a token with `aud=orders-api`. Being allowed to call an API does not mean a service can fabricate user principals or request arbitrary scopes.

## 12. Client authentication is not user authentication

When a confidential Client authenticates to the AS at the token endpoint, the AS knows a party proved the credentials of that client. This is **different** from user authentication and **different** from the client having permission over data.

~~~text
client authentication:
  "This is the registered service spend-insights-backend."

user authentication:
  "End-user user-123 was authenticated by the OP/AS via the required mechanism."

authorization:
  "This client is granted orders:read for this principal/context,
   and is user-123 permitted to read order-42?"
~~~

### Client authentication methods and considerations

| Method | Idea | Protections needed |
|---|---|---|
| **Client secret** | Client knows secret and presents it per registered method, usually at TLS token endpoint. | Never hardcode/log; rotate; only use where secrets can be kept. |
| **Private Key JWT** | Client signs an assertion with a registered private key. | Key lifecycle, assertion audience, expiration/`jti`, and AS policy. |
| **mTLS client authentication** | Client proves possession of a TLS client certificate's key when connecting to the AS. | Certificate trust, TLS termination, rotation, identity mapping. |

**Client authentication does not prevent access token theft/replay at the RS.** With a bearer access token, an attacker holding an unexpired copy can still use it within its granted scope without knowing the client secret used to obtain it. If the threat model requires restricting copied tokens, the AS/RS can deploy **DPoP (RFC 9449)** or **mTLS certificate-bound access tokens (RFC 8705)**; the RS must verify the corresponding proof/certificate.

## 13. What should the Resource Server trust about a Client?

A token may be validly signed by the AS, yet the RS must still independently verify **issuer, audience, lifetime, and permissions**. For a JWT access token:

~~~mermaid
flowchart TD
    A["Client presents access token to API"] --> B{"Valid token type and structure?"}
    B -- No --> R1["401 / Deny"]
    B -- Yes --> C{"Trusted issuer, signature/key/algorithm?"}
    C -- No --> R1
    C -- Yes --> D{"Correct API audience, valid exp/nbf/status?"}
    D -- No --> R1
    D -- Yes --> E{"Client permitted to call API per policy, if required?"}
    E -- No --> R2["403 / Deny"]
    E -- Yes --> F{"Required action scope granted?"}
    F -- No --> R2
    F -- Yes --> G{"Principal permitted on object/tenant?"}
    G -- No --> R2
    G -- Yes --> OK["Allow within policy boundaries"]
~~~

For opaque tokens, verification may use **token introspection (RFC 7662)** against a trusted AS, checking `active`, audience, scope, subject, and status per contract. Never rely on token length or a caller-supplied `client_id` string in the request.

### Pseudocode for Orders API

~~~text
handle(GET /orders/{id}, request):
    rawToken = parseExpectedAccessToken(request)
    if missing or malformed:
        return 401

    token = verifyWithTrustedIssuerOrIntrospection(rawToken)
    if token invalid or not token.active:
        return 401
    if not token.audienceContainsExactly("orders-api"):
        return 401

    if policy.restrictsClients and not policy.clientAllowed(token.clientId):
        return 403
    if "orders:read" not in token.grantedScopes:
        return 403

    order = loadOrderFromDatabase(id)
    if order absent:
        return 404
    if not canRead(token.principal, order, currentTenantPolicy):
        return 403

    return 200 with authorized order fields
~~~

If the API requires DPoP/mTLS proof, it must additionally verify sender binding while accepting the token, **never** falling back to bearer when proof is missing or invalid. The pseudocode above omits cryptographic details; use vetted middleware and libraries.

### Java example: `client_id` does not replace user permissions

~~~java
import java.util.Objects;
import java.util.Set;

record VerifiedAccessToken(
    String subject,
    String clientId,
    Set<String> audiences,
    Set<String> scopes,
    String tenantId,
    boolean active
) {}

record Order(String id, String ownerId, String tenantId) {}

final class OrderAccessPolicy {
    static boolean canRead(VerifiedAccessToken token, Order order) {
        if (token == null || order == null || !token.active()) {
            return false;
        }
        if (token.audiences() == null
                || !token.audiences().contains("orders-api")
                || token.scopes() == null
                || !token.scopes().contains("orders:read")) {
            return false;
        }
        if (token.clientId() == null
                || !Set.of("shop-web", "spend-insights-web")
                    .contains(token.clientId())) {
            return false;
        }
        return token.subject() != null
                && token.tenantId() != null
                && Objects.equals(token.subject(), order.ownerId())
                && Objects.equals(token.tenantId(), order.tenantId());
    }
}
~~~

`VerifiedAccessToken` **must only be constructed by a layer that has already verified** the access token, issuer, audience, lifetime, token type, and any required bindings. This example shows reading an order **on behalf of a user**, which is not appropriate by default for a client-credentials service principal; service flows need their own policy. `Order` must be loaded from a trusted data source rather than trusting ownership claimed by the client in the request body.

A caller must not be allowed to set `X-Client-Id: shop-web` or `X-User-Id: user-123` headers to gain authorization. Those fields are only trustworthy when produced by a **trusted gateway/security context** under controlled mechanisms, not self-asserted Internet metadata.

## 14. How must the Client protect its tokens, secrets, and sessions?

| Risk | Common mistake | Key control |
|---|---|---|
| **Client secret exposure** | Hardcoding secrets in SPAs, APKs, repositories, or logs. | Public clients use no fake shared secret; confidential clients use vault/keystore and rotation. |
| **Authorization code interception** | Omitting PKCE, hijackable callbacks, codes leaking into logs. | Authorization Code + PKCE, exact redirect URI, state and response validation. |
| **Access token theft** | Storing tokens carelessly, putting them in URLs/logs, long TTLs/broad scopes. | Limit storage exposure, redaction, narrow TTL/scope/audience, use BFF where appropriate. |
| **Refresh token theft** | Refresh tokens sitting long-term in frontend without rotation/revocation. | Protect refresh tokens per client type, rotation/reuse detection or sender binding per policy. |
| **Bearer replay** | Assuming JWT signatures prevent token copying. | TLS, sender-constrained tokens when needed, revocation/anomaly detection. |
| **Token substitution** | Sending ID tokens or another API's access tokens to Orders. | Separate token types, issuers, audiences, and scopes. |
| **Confused deputy** | Service trusts any caller with a valid `client_id` as having full access. | Validate delegation, principal, service permissions, and object/tenant checks. |
| **Consent phishing** | User approves a spoofed app requesting sensitive scopes. | Verify clients, clear consent UI, policy/admin approval. |
| **CSRF/session hijacking** | Auth cookies lacking SameSite/CSRF; failing to invalidate sessions. | HttpOnly/Secure/SameSite, CSRF token/Origin, session rotation/server-side logout. |

### How do narrow scopes and audiences help?

If a token issued for `orders-api` with only `orders:read` leaks, the Billing API must reject it for wrong audience, and Orders must reject unauthorized write operations. **This only reduces blast radius**; it does not prove the presenter is the original Client while the token remains a bearer token.

### Revocation and changing permissions

Clients must not assume a future `exp` guarantees the user is not locked, consent was not withdrawn, or roles have not changed. The AS/RS can apply appropriate TTLs, refresh grant revocation, token introspection/denylists, session versions, or live permission checks for sensitive actions. With locally verified JWTs, permission revocation is **not automatically instantaneous** unless the RS checks state.

### Logging/audit

Record safe audit trails such as verified `client_id`, issuer, audience, action, outcome, and reason codes per policy; **never log raw access tokens, refresh tokens, client secrets, authorization codes, or session cookies**. Client IDs are generally not secrets, yet you should still avoid leaking other sensitive information through logs.

## 15. Misconceptions about OAuth Clients

| Misconception | Why is it wrong? | Correct understanding |
|---|---|---|
| "The Client is the signed-in user." | The Client is the application; the user is a separate principal. | Distinguish `client_id` from `sub`/principal. |
| "Knowing `client_id` authenticates the Client." | `client_id` is a public identifier. | Confidential clients require proper client authentication; public clients use measures like PKCE. |
| "An SPA with a client secret becomes confidential." | Secrets embedded in browser code can be extracted. | An SPA acting directly as OAuth Client is a public client. |
| "PKCE is a user login mechanism." | PKCE binds code exchange to the verifier. | The AS must still authenticate the user/policy when needed. |
| "Client Credentials represents an end user." | The grant can rely solely on service identity/permissions. | Never assign a user ID automatically to a service token. |
| "Once consented, the Client gets all of the user's permissions." | Consent and scope are bounded by policy/grant/resource. | The AS only grants the permitted subset. |
| "An AS-signed ID token can be used as an access token." | ID tokens target the OIDC RP; audience is usually the client ID. | The RS requires an access token with the proper audience. |
| "A Client issued an Orders token can forward it to Billing." | Billing may not be in the audience. | Obtain a Billing token via an AS-supported flow. |
| "A single Client also being an RS is a contradiction." | Roles depend on each interaction. | Orders can be an RS to the frontend and a Client to Billing. |
| "Client auth proves bearer tokens were not stolen." | An attacker can replay a leaked access token without the client secret. | Use sender proof when needed and protect token lifecycle. |
| "A token with `scope=orders:read` reads every order." | Scope does not replace ownership/tenant checks. | The RS enforces object-level authorization. |
| "Not issuing a refresh token means the Client can never get new tokens." | The Client can re-run the appropriate grant/flow. | Distinguish original grant, refresh, and policy. |

## 16. Client and token test matrix

Assume the trusted AS has two clients: `spend-insights-web` (granted `orders:read` per user) and `billing-worker` (granted `billing:read` per service). Orders API validates `aud=orders-api` and owner/tenant.

| Scenario | Expected outcome | Reason |
|---|---|---|
| Spend Insights performs Code + PKCE, user consents, AS grants `orders:read` | **May issue access token** if policy passes. | Client, grant, user, audience, and consent align. |
| Spend Insights requests `payments:refund` outside registration | **Does not grant scope**. | Request cannot exceed client/tenant policy. |
| Public SPA sends embedded code secret claiming to be confidential | **Reject that assumption**. | Publicly distributed secrets do not prove client identity. |
| Authorization response directed to unregistered redirect URI | **Reject per protocol**. | Prevents sending codes to the wrong destination. |
| Client exchanges code with wrong `code_verifier` | **Reject token request**. | PKCE fails. |
| Client authenticated user but lacks required consent | **Do not grant access** for consent-required scopes. | Login does not substitute for consent. |
| Billing Worker uses properly configured Client Credentials | **May issue service token** for Billing. | App-only grant per policy. |
| Billing Worker injects `sub=user-123` into desired payload | **Must not be trusted**. | Clients cannot unilaterally decide AS token subjects. |
| Token with `client_id=spend-insights-web` but `aud=billing-api` sent to Orders | **Reject**. | Audience mismatch. |
| OIDC ID token `aud=spend-insights-web` used to call Orders | **Reject**. | Wrong token purpose/audience. |
| Orders token has valid issuer/audience/scope but different owner | **Reject**. | Missing object-level authorization. |
| Orders forwards token `aud=orders-api` to Billing | **Billing rejects**. | Wrong target token; requires a new appropriate token. |
| Valid `client_id` but expired access token | **Reject**. | Client identity does not override `exp`. |
| Unexpired token while refresh grant was revoked | **Do not issue new tokens** under revoked grant; handle existing tokens per RS policy. | Refresh grants and issued access tokens have distinct lifecycles. |
| Unexpired bearer access token is copied | **Replay risk exists**. | Client authentication does not bind the presenter at the RS. |

Testing must cover **both valid and invalid client types**, bad redirects, wrong issuers, mismatched state/PKCE, disallowed grants, wrong audiences, missing scopes, wrong tenants, session logout, rotated secrets, and stolen tokens. In integration tests, verify both the client/AS and the Resource Server—testing only one side does not prove end-to-end flow security.

## 17. Practice scenarios

**Scenario A — SPA with a secret.** A team places `client_secret` in a minified JavaScript variable and registers the SPA as a confidential client. Is this safe?

**Explanation:** No. Users can inspect the bundle or runtime program. The client cannot prove the secret remains confidential. Use a public client configuration with Authorization Code + PKCE, or move credentials into a BFF backend.

**Scenario B — Confusing Client with subject.** The Resource Server sees `client_id=shop-web` and `sub=user-123` in a token. Which field should it use to look up order ownership?

**Explanation:** Under a delegated token contract, the verified `sub` describes the principal/user; `client_id` identifies the application that received the token. Never use client ID to conclude the user owns an order, and still check actual tenant/permissions.

**Scenario C — Client Credentials used for a user.** The Orders service holds a service token with permission to read Billing. A user not permitted to read invoices asks Orders to return another person's invoice. Can Orders use its service permission to return it?

**Explanation:** No. The service token lets Orders call Billing within service bounds, but does not authorize disclosing that data to the user. Orders/Billing need policy checks covering actor, user, and data objects to prevent confused deputy vulnerabilities.

**Scenario D — Straying ID token.** An OIDC Client holds ID token `aud=shop-web` and access token `aud=orders-api`. It sends the ID token to Orders API because the ID token contains `sub`. What happens?

**Explanation:** Orders must reject it. An ID token is authentication evidence for the OIDC Client/RP, not access authorization for the Orders API.

**Scenario E — Same AS, different API.** Orders and Billing trust the same Authorization Server. A Client holds a token with `aud=orders-api`, `scope=orders:read`. Can it be used at Billing?

**Explanation:** No. A token targeting Billing with appropriate scope is needed; for downstream calls, use client credentials, token exchange, or an AS-permitted delegation mechanism.

**Scenario F — User revokes consent.** A user disconnects a client, yet an issued JWT access token still has `exp` 10 minutes in the future. The RS only verifies signature and expiration. Can the token still be used?

**Explanation:** Possibly. The AS must block new grants/refreshes; if older tokens must expire rapidly, the RS needs appropriate revocation/state checks. Clients and users must understand the effect of disconnect/logout.

**Scenario G — DPoP and XSS.** An SPA uses DPoP-bound access tokens. An attacker can execute JavaScript in the logged-in origin and instruct the client to generate proofs. Does DPoP prevent all unauthorized actions?

**Explanation:** No. DPoP helps when the attacker **only has a copy of the token without access to the private key**. Same-origin XSS can make the client use keys within the compromised context; XSS prevention and authorization remain essential.

**Scenario H — One service, two roles.** Orders receives a token from Shop, then needs to send an email via the Notifications API. Can it be an RS and a Client at the same time?

**Explanation:** Yes. Roles depend on the call: Orders is an RS toward Shop and a Client toward Notifications. Each relationship must use the right credentials, audience, and policy.

## OAuth Client design checklist

1. **Identify roles accurately:** separate Client, Resource Owner, AS, and RS; document the role per interaction.
2. **Register the right type:** public/confidential based on ability to protect credentials; never embed secrets in SPAs/mobile apps.
3. **Constrain client registration:** redirect URIs, grant types, resources/audiences, scopes, client authentication, and PKCE per policy.
4. **Use appropriate flows:** Authorization Code + PKCE for user interaction; Client Credentials for service permissions; never use service tokens to impersonate users.
5. **Distinguish tokens:** access tokens go to RS; OIDC ID tokens go to RP; refresh tokens go to the AS token endpoint.
6. **Separate `client_id`, `sub`, `aud`, `scope`:** client is not subject, audience is not the access token's client ID, and scope is not blanket permission on all objects.
7. **Apply least privilege:** AS evaluates user/tenant consent and policy; never automatically grant every scope a client requests.
8. **Protect authorization responses:** state, PKCE, redirect URI, issuer/mix-up checks, and code bindings where applicable.
9. **Store tokens and secrets safely:** BFF/vault/OS keystore as appropriate; never log secrets/access/refresh tokens, never put tokens in URLs.
10. **Design the lifecycle:** TTL, refresh rotation, client credential rotation, session logout, revocation, and changing permissions.
11. **Verify at the Resource Server:** signature/introspection, issuer, audience, `exp`/`nbf`, type, scope, proof if needed, and owner/tenant permissions.
12. **Design downstream calls explicitly:** client credentials, token exchange, or delegation via the AS; never forward tokens with wrong audiences.
13. **Test failure paths:** wrong grants, wrong client types, exposed secrets, bad redirects/PKCE/state, wrong audiences/scopes, misused ID tokens, replay, BOLA, and cross-tenant access.

## Key takeaways

**An OAuth 2.0 Client is an application requesting access to protected resources—never automatically the user or the Resource Server.** `client_id` identifies the application but **is not a secret**; public clients cannot use embedded secrets to prove identity; confidential clients must protect and authenticate credentials per registration. In user flows, the Client uses **Authorization Code + PKCE** and respects consent/policy; in `client_credentials`, it receives **application** permissions without automatically representing a user. Access tokens may only be used with the right **issuer, audience, scope, lifetime, and purpose**; the Resource Server must still enforce record/tenant authorization. Proper storage, refresh handling, revocation, and sender-constraining reduce theft and replay risks, yet **never turn the Client into a party permitted to do everything**.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OpenID Connect Core 1.0 — Relying Party and ID Token](https://openid.net/specs/openid-connect-core-1_0.html)
