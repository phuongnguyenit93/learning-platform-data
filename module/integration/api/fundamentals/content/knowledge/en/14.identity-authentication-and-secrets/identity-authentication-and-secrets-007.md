# Conceptual OAuth 2.0 for Third-Party and Inter-System Access Delegation

> **Chapter:** Identity, Authentication, and Secrets  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

Imagine a sales platform wants to integrate with a shipping service. When an employee clicks **"Connect shipping account"**, the platform needs permission to read and create shipments within an appropriate scope, yet **it must never ask the employee to hand over their shipping-service password to the sales platform**. Meanwhile, another system—an internal background worker syncing shipment statuses without an interactive user—also needs controlled access to the API.

**OAuth 2.0** provides an authorization framework allowing a client to obtain an **access token** to access protected resources according to defined permissions and policies. It separates the **party owning/managing access**, the **application requesting access**, the **token-issuing service**, and the **API protecting the data**. However, OAuth 2.0 does not automatically solve user login, user identity, per-order permissions, or secure token storage; those parts must be designed alongside it.

In the `INTEGRATION_API_FUNDAMENTALS` module, an API is a **communication contract between systems**. For secure integrations, authorization must tie into HTTP request–response semantics, metadata, error handling, security, compatibility, operations, and reliability. This lesson focuses on OAuth 2.0 at the **conceptual and contract-design level**, not on building an authorization server from scratch.

After this lesson, you will be able to:

1. Distinguish **authentication** (verifying identity) from **authorization** (deciding access permissions).
2. Explain the four roles in OAuth 2.0: resource owner, client, authorization server, and resource server.
3. Trace **authorization code + PKCE** and **client credentials** flows across participating parties.
4. Distinguish access tokens, refresh tokens, authorization codes, client credentials, scopes, audiences, and resource permissions.
5. Explain why a valid token **does not mean** the caller is allowed to access every record.
6. Describe `401`, `403`, `WWW-Authenticate`, and token endpoint error responses.
7. Identify essential safeguards for redirect URIs, state, PKCE, TLS, token storage, refresh, revocation, and trust boundaries.
8. Draft a minimal API contract and test suite covering users, applications, API gateways, and resource servers.

## 1. The problem OAuth 2.0 helps solve

In an uncontrolled integration, application A might ask users to enter their **username and password for service B** directly into A. When that happens:

- A sees or stores the password, expanding exposure risk.
- B cannot easily grant "read shipments only" without exposing everything else.
- To revoke the integration, users may have to change their password.
- Audit logs cannot easily separate A's actions from direct user actions.
- Multiple clients sharing credentials cannot be scoped or revoked individually.

OAuth 2.0 shifts the model: a client can receive **access authorization evidence** (an access token) issued by an authorization server within the scope and policies of the granting system. When interactive, the user authenticates and approves/follows authorization rules at the authority managing permissions, rather than handing passwords to the client.

**OAuth does not always require a user consent screen.** An authorization server can rely on enterprise policy, admin grants, or non-interactive grant types with no resource owner present. Consent is one implementation option, not the sole principle.

### 1.1. Same API call, different sources of authority

| Scenario | Who/what initiates? | Where does permission come from? |
| --- | --- | --- |
| Employee links warehouse software to a shipping service | User via integration app | Authorization flow tied to the user and grant policy. |
| Backend worker calls rate-calculation API under app account | Service with no user at a screen | Client identity and application access policy. |
| Mobile app accesses user profile | App on user's device | Appropriate authorization code + PKCE flow, plus resource permissions. |
| Web app calls API after user login | Web app / backend | Must separate login session from API access token. |

Never issue a "system-wide admin" token merely to save integration effort when only reading a few orders is needed.

## 2. Four core roles in OAuth 2.0

| Role | Responsibility | Example |
| --- | --- | --- |
| **Resource owner** | Entity capable of granting or governing access to protected resources; often a user in interactive flows. | Employee / shipping account owner per org policy. |
| **Client** | Application requesting access and presenting access tokens to the API. | Integrated sales platform. |
| **Authorization server** | Handles authorization, authenticates via suitable mechanisms, issues tokens. | Service's identity/authorization server. |
| **Resource server** | API storing/serving protected resources and validating tokens plus access rights. | Shipping API returning shipment lists. |

In practice, an organization or infrastructure cluster may deploy the authorization server and resource server together; **their logical roles remain distinct**. The resource server is not where clients send user passwords to obtain tokens.

### 2.1. Relationship diagram

```mermaid
flowchart LR
    O[Resource owner] -->|Authorizes per policy| A[Authorization server]
    C[OAuth client] -->|Requests authorization or token| A
    A -->|Issues access token| C
    C -->|HTTPS + access token| R[Resource server / API]
    R -->|Verifies token and permissions| R
    R -->|Returns data or error| C
```

Simplified diagram: in the authorization code flow, the resource owner's **browser** participates in redirects; the authorization server also authenticates the user and applies consent policies if needed. In the client credentials flow, **no user** may be involved at token issuance time.

### 2.2. Trust boundaries cannot be bypassed

A client **cannot** self-declare "I am admin, issue an admin token." The authorization server decides granted permissions based on client registration, organizational policy, resource owner, and grant method. The resource server validates the token and then **enforces permissions on the target resource** using its own authoritative data.

## 3. Authentication does not equal authorization

- **Authentication:** verifying who a principal is or proving an identity/key via an appropriate mechanism.
- **Authorization:** deciding which actions a principal or application may perform on which resources.
- **OAuth 2.0:** a framework for **delegated resource authorization**, not a complete user-authentication protocol simply because an access token exists.
- **OpenID Connect (OIDC):** an identity layer built on OAuth 2.0 defining **ID tokens**, claims, and rules for clients to properly authenticate users.

Never use an **access token** intended for an API as **proof of user login** in another app just because it looks like a JWT. If you need "Sign in with X," design around an identity protocol like OIDC, validating issuer, audience, nonce, and related requirements.

### 3.1. Three questions that must stay separate

Suppose a request arrives:

```http
GET /v1/shipments/shp_501 HTTP/1.1
Host: shipping.example.test
Authorization: Bearer <access-token-redacted>
```

The resource server must separate:

1. **Is the token trustworthy and valid for this API?**
2. **Which operations does the token permit?** For example, `shipments.read`.
3. **Is the subject or client permitted to view `shp_501` specifically?** Which tenant owns the shipment, who may see it, and has access been revoked?

A valid token with scope `shipments.read` **must not automatically see every shipment across all tenants**.

## 4. From business permissions to scope and audience

In OAuth, **scope** expresses the access range requested by a client and potentially granted by the authorization server. Scopes are system-defined strings, such as:

```text
shipments.read
shipments.create
shipments.cancel
orders.read
```

There is no universal scope catalog forcing every API to use these exact names. Contracts must explain precisely which operations each scope allows, and whether access depends on tenant, user, role, or resource state.

### 4.1. Requested scope differs from granted scope

A client may **request** `shipments.read shipments.create`, yet the authorization server **grants** only `shipments.read` per policy. Clients must rely on the **actual grant/token response** and API outcomes, never assuming every requested permission was granted.

| Concept | Question |
| --- | --- |
| **Requested scope** | Which capabilities did the client ask for? |
| **Granted scope** | Which capabilities did the authorization server allow? |
| **Audience / resource** | Which **target API or resource group** is the token intended for? |
| **Subject / client identity** | Which subject/client does the token represent or bind to? |
| **Object-level authorization** | Given that scope, may the caller act on this specific record? |

### 4.2. Audience prevents using tokens on the wrong API

An access token might be issued to call **Shipping API**, not **Payment API**. If both APIs check signatures only and **skip verifying audience/target**, one service's token could be accepted by the other. Resource servers must confirm tokens were issued **for them** according to the active mechanism and token profile.

**Token format does not dictate everything present:** a JWT access token can carry an `aud` claim; an opaque token can be checked via introspection or equivalent backend mechanism. What matters is that **each API accepts only tokens intended for it**.

### 4.3. Scope does not replace tenant and object checks

Two requests with the same token carrying `shipments.read`:

```text
GET /v1/shipments/shp_own_tenant    → May be permitted.
GET /v1/shipments/shp_other_tenant  → Must be denied/hidden per policy.
```

The authorization server may grant broad **operation-category** access, whereas the resource server decides access based on **identity, ownership, tenant, and state**. This is essential to prevent BOLA/IDOR in APIs.

## 5. OAuth artifacts: do not confuse them

| Artifact | Purpose | Notes |
| --- | --- | --- |
| **Authorization code** | Short-lived, single-use code exchanged for tokens at the token endpoint in the authorization code flow. | Not an access token; must bind to client/redirect URI and PKCE per flow. |
| **Access token** | Authorization credential presented by the client to the resource server. | Has lifetime/scope/target audience; must be protected against leaks. |
| **Refresh token** | Lets the client request new access tokens per authorization server policy. | Not for calling resource APIs; may not always be issued. |
| **Client credential** | Proves a confidential client's identity to the authorization server, e.g., secret or private key. | Not used in place of an access token when the API expects an OAuth bearer token. |
| **ID token** | In OIDC, delivers user authentication identity info to the exact client. | Not used as an access token to call resource servers unless another spec explicitly defines so. |
| **`state`** | Binds the authorization request to the redirect callback, helping defend against CSRF and session mix-ups when used properly. | Not an access token; must be generated and verified per session. |
| **PKCE `code_verifier`** | Temporary high-entropy random secret for one authorization code exchange. | Not a long-lived client secret; never sent to the resource server. |

Many tokens are **bearer tokens**: anyone possessing the token can use it within its scope without extra key proof, unless sender constraints apply. Access tokens must therefore be kept confidential and transmitted over secure channels.

### 5.1. JWT vs. opaque is an implementation choice

Hypothetical token examples:

```text
Bearer <opaque-access-token>
Bearer <JWT-access-token>
```

Clients generally **do not need to parse** access tokens to learn permissions or lifetimes beyond what the token endpoint/contract publishes. JWTs let resource servers verify signatures and claims locally; opaque tokens require introspection or another lookup mechanism. **JWT is just a format**, not automatically synonymous with valid tokens or secure authorization.

## 6. Foundational grant flows to know

| Flow / grant | Typical scenario | Characteristics |
| --- | --- | --- |
| **Authorization Code + PKCE** | Web, mobile, and desktop apps where a user goes through the authorization server. | Redirects user; receives code then exchanges for tokens; PKCE mitigates code interception. |
| **Client Credentials** | Backend/service-to-service calls with no direct user involvement. | Client authenticates to the authorization server and receives an app-scoped token. |
| **Refresh Token** (using refresh token grant when issued) | Sustains access without re-prompting the user whenever an access token expires. | Depends on refresh, rotation, revocation policies, and client type. |
| **Device Authorization Grant** (extension if supported) | Input-constrained devices like TVs/CLIs. | User completes interactive login on another device; must follow spec rules. |
| **Implicit Grant** | Legacy flow returning access tokens directly via browser redirect. | **Avoid for new applications**; prefer authorization code + PKCE. |
| **Resource Owner Password Credentials** | Legacy flow handing user passwords to the client. | **Never use in new designs**; defeats avoiding password sharing and carries high risk. |

Never choose a flow by framework name or because an old SDK example uses it. Evaluate whether the client can hold secrets, whether a user is present, who owns the resource, which API the token targets, and current security requirements.

## 7. Authorization Code + PKCE: overview of a user flow

Suppose a user in an order-management app wants to let the app read shipments from a shipping provider.

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser / App
    participant C as OAuth Client
    participant A as Authorization Server
    participant R as Shipping API
    U->>C: Select Connect shipping service
    C->>C: Generate state, code_verifier, code_challenge
    C->>B: Redirect to authorization endpoint
    B->>A: Authorization request + client_id + scope + state + PKCE challenge
    A->>U: Authenticate and apply policy/consent if needed
    U->>A: Complete required steps
    A-->>B: Redirect to registered URI with code and state
    B->>C: Deliver code/state to client
    C->>C: Verify state and request session
    C->>A: Token request + code + code_verifier + client auth if required
    A->>A: Verify code, client, redirect, and PKCE
    A-->>C: Access token, expiry, scope; refresh token if issued
    C->>R: GET /v1/shipments + Authorization Bearer
    R->>R: Verify token, scope, and data permissions
    R-->>C: 200 or appropriate 401/403 error
```

**Conceptual flow:** for browser-only/mobile apps, managing the verifier, handling redirects, and storing tokens must fit a **public client** architecture. For web apps with a backend, code exchange typically happens on the backend. PKCE works for both public and confidential clients; it **does not by itself authenticate a public client's identity**.

### 7.1. Redirecting to the authorization endpoint

Example request (domains and identifiers are hypothetical):

```http
GET /oauth2/authorize?response_type=code&client_id=shipping-console&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&scope=shipments.read%20shipments.create&state=st_Kr8qX5A4Y9&code_challenge=E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM&code_challenge_method=S256 HTTP/1.1
Host: auth.shipping.example.test
```

Key parameters:

- `response_type=code`: requests an authorization code.
- `client_id`: registered client identifier, **not a secret**.
- `redirect_uri`: registered/policy-allowed callback URI.
- `scope`: capabilities the client is requesting.
- `state`: client-generated random value bound to the authorization session.
- `code_challenge` and `code_challenge_method=S256`: challenge derived from `code_verifier` for verification during code exchange.

The `state` value here is illustrative; implementations need unpredictable, high-entropy values and trustworthy session binding/verification. **Never use fixed values like `state=123` in production.**

### 7.2. What does PKCE protect?

The client generates a **strong random `code_verifier`**, computes `code_challenge` via `S256`, and sends the challenge when requesting the authorization code. When exchanging the code for a token, the client must present `code_verifier`. The authorization server verifies the verifier matches the challenge bound to that authorization code.

Significance: if an attacker intercepts the **authorization code** without having `code_verifier`, exchanging the code for tokens fails. PKCE **does not replace** redirect URI validation, state/CSRF checks, TLS, confidential client authentication, or post-issuance token protection.

### 7.3. Authorization server redirects back to the redirect URI

After processing authorization, the authorization server redirects:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/oauth/callback?code=AUTH_CODE_REDACTED&state=st_Kr8qX5A4Y9
Cache-Control: no-store
```

The client must:
1. Verify `state` matches the initiated authorization session;
2. Reject codes tied to a different session/user;
3. Exchange the code at the **token endpoint** per the appropriate flow;
4. Never log raw codes/tokens in analytics, public URL logs, or tickets;
5. Never use the authorization code itself as an API access token.

Authorization codes are short-lived and single-use per flow requirements. Redirect URIs must be strictly validated to prevent leaking codes to attacker-controlled addresses.

### 7.4. Exchanging the code for a token

Public client example (without `client_secret`):

```http
POST /oauth2/token HTTP/1.1
Host: auth.shipping.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=authorization_code&code=AUTH_CODE_REDACTED&redirect_uri=https%3A%2F%2Fapp.example.test%2Foauth%2Fcallback&client_id=shipping-console&code_verifier=dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

The `code_verifier`/`code_challenge` pair in this example demonstrates a valid `S256` PKCE pair. The token endpoint also checks that the code matches the client, redirect URI rules, and other constraints.

For a **confidential client**, the authorization server also requires appropriate **client authentication** per registration, such as a client secret via a supported method or a private-key signature. Never copy a public-client sample and drop confidential client authentication.

Response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_REDACTED",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "shipments.read shipments.create",
  "refresh_token": "REFRESH_TOKEN_REDACTED"
}
```

Fields, scopes, and lifetimes are **illustrative**. `refresh_token` **is not guaranteed to always be issued**. Never expose real tokens in documentation, logs, screenshots, or sample code. If using PKCE in a web frontend, design token storage and XSS/CSRF protections appropriately.

## 8. Calling the Resource Server with an access token

After obtaining the token, the client sends it in the header:

```http
GET /v1/shipments?limit=20 HTTP/1.1
Host: api.shipping.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

A successful response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "shipmentId": "shp_501",
      "status": "IN_TRANSIT"
    }
  ]
}
```

At the resource server, before returning data:
- Verify the token was issued by a trusted authority and targets this API;
- Check expiration, revocation status, and acceptance policy;
- Check scopes/permissions matching the method/operation;
- Check per-record and per-tenant permissions;
- Apply business rules, rate limits, and data validation like any other request.

**An access token is not a pass to skip API validation.** Even with a valid token, JSON payloads can still fail schema checks, resources may not exist, and updates can still conflict.

### 8.1. Accessing the right method is not enough

Suppose an access token has `shipments.read`:
- `GET /v1/shipments` may be allowed within the subject's tenant.
- `POST /v1/shipments` may return `403` because `shipments.create` is missing.
- `GET /v1/shipments/shp_other_tenant` must be blocked/hidden per policy, despite having `shipments.read`.

Never collapse all three cases into `401` or return out-of-scope resource lists.

## 9. Client Credentials: application authorization, not logging in as a user

In backend-to-backend integrations, no user may be sitting at a screen. For example, an hourly worker syncs shipment statuses. The worker is a **confidential client** capable of authenticating to the authorization server and receiving an application-scoped token.

```mermaid
sequenceDiagram
    autonumber
    participant W as Sync Worker - confidential client
    participant A as Authorization server
    participant R as Shipping API
    W->>A: POST /token grant_type=client_credentials + client authentication
    A->>A: Authenticate client, apply scope/audience policy
    A-->>W: Access token + expiry + granted scope
    W->>R: GET /v1/shipments + Bearer access token
    R->>R: Validate token, scope, tenant/app authorization
    R-->>W: Data within granted scope
```

Example token request from a **confidential client** using a server-supported client authentication method:

```http
POST /oauth2/token HTTP/1.1
Host: auth.shipping.example.test
Authorization: Basic BASE64_CLIENT_CREDENTIALS_REDACTED
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=shipments.read
```

With HTTP Basic, the real value must follow OAuth client authentication encoding rules, not the placeholder above. Client credentials must be **stored in a secret manager**, transmitted only over TLS, and excluded from code repositories and logs. Alternative client authentication options include private-key JWTs or mTLS when supported by infrastructure and the authorization server.

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "APP_ACCESS_TOKEN_REDACTED",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "shipments.read"
}
```

The client credentials grant **typically does not issue a refresh token**; the client simply requests a fresh token when needed per policy. Never assume this token carries an employee's `sub` or delegated user permissions. Depending on profile, the subject may represent the client/service principal.

### 9.1. When should client credentials NOT be used?

Never use client credentials simply by letting an SPA or mobile app hold a **`client_secret`**. Secrets embedded in browser JavaScript or user-installed mobile binaries **cease to be confidential client secrets**. When actions must reflect a specific user's permissions, use an appropriate user-context flow instead of swapping in broad app-level privileges for all users.

## 10. Public clients, confidential clients, and application secrets

The ability to keep secrets depends on the **client's runtime environment**, not whether it is called a "web app."

| Client type | Can it hold a client secret? | Common design choices |
| --- | --- | --- |
| **Backend server** running in controlled infrastructure | Yes, with proper config/secret management. | Confidential client + authorization code/PKCE or client credentials depending on scenario. |
| **Single-page app running in a browser** | Not trustworthy for holding long-lived secrets. | Public client with authorization code + PKCE; or BFF keeping tokens server-side where appropriate. |
| **Native mobile/desktop app distributed to users** | Embedded secrets cannot be treated as confidential. | Public client + authorization code + PKCE and safe redirect handling. |
| **CLI / input-constrained device** | Depends on runtime location and key management. | Authorization code + PKCE or device flow if suitable and supported. |

### 10.1. Client ID is not a password

`client_id` is an OAuth client identifier, typically exposed openly in authorization requests. **Never treat knowing a client ID as proof of client authentication.** Confidential clients require dedicated client authentication; public clients rely on flow controls/PKCE and suitable protections, though they cannot guarantee that only legitimate app installs know the client ID.

### 10.2. Secrets and access tokens are separate layers

- **Client secret** authenticates a confidential client to the authorization server.
- **Access token** is authorization proof presented to the resource server.
- **Refresh token** requests new access tokens per policy.
- **User password** belongs to the authorization server's authentication system and must not be handed arbitrarily to clients.
- **Authorization server signing keys** must never be shared with clients just to let clients mint tokens.

Leaks of a client secret, access token, or refresh token each have different impacts and remediations. Have rotation and revocation procedures tailored to each type.

## 11. Resource Servers verify tokens under a trust contract

An access token does not carry authority merely because a header begins with `Bearer`. The resource server needs an established **trust model** with the authorization server, token format, and verification mechanism.

### 11.1. When JWT access tokens are verified by the resource server

If the architecture uses **JWT access tokens** under an agreed profile, the resource server generally checks:

1. **Valid signature** using trusted keys and an allowed algorithm, never letting untrusted input dictate algorithms.
2. **Issuer (`iss`)** matching a configured trusted authorization server.
3. **Audience (`aud`)** including the appropriate API/resource.
4. **Timestamps** such as `exp`, `nbf`, and bounded clock skew.
5. **Token type/profile** where applicable, preventing confusion with ID tokens or other token types.
6. **Scopes/permissions** sufficient for the operation.
7. **Client/subject/tenant** and per-object permissions against authoritative data.

A validly signed JWT **can still lack permissions**. Conversely, a token from a valid issuer whose `aud` names another API is **invalid for this resource server**.

### 11.2. When tokens are opaque

If the token is an opaque string, the resource server can query the authorization server or a trusted component via **token introspection** when supported to determine whether the token is active, along with scope, subject, audience, and expiry. The resource server must **protect the channel and credentials** used for introspection—never expose an unauthenticated introspection endpoint allowing anyone to probe tokens.

Caching introspection results lowers latency but raises the question: **how long until token revocation takes effect** with caching? This is an explicit security/performance trade-off with no single default duration for every API.

### 11.3. Never infer permissions from self-declared request fields

Clients may send `tenantId`, `role`, or `X-User-Id` in bodies or headers. Those values are never an authoritative permission source unless produced by a dedicated trusted mechanism. APIs must rely on verified tokens/identity context and the resource server's authorization data.

## 12. Distinguishing HTTP 401 and 403 with bearer tokens

These two codes are often confused:

| Scenario | Typically appropriate response | Meaning |
| --- | --- | --- |
| Missing required credential | **`401 Unauthorized`** with appropriate `WWW-Authenticate` challenge. | Must provide/prove valid credentials. |
| Expired, forged, rejected, or wrong-audience token | **`401 Unauthorized`**; may include `invalid_token` per Bearer challenge. | Credential rejected for this API. |
| Valid token lacking operation scope | **`403 Forbidden`**; may include `insufficient_scope`. | Credential recognized, yet lacks required capability. |
| Token has scope, but caller cannot see another tenant's shipment | **`403` or `404`** per resource-existence hiding policy. | Object-level permissions denied. |
| Invalid body type or field validation error with valid token | **`400` or `422`** per API taxonomy. | Payload error, not authentication error. |
| Token-issuing system unavailable | Infrastructure error, e.g., **5xx** depending on failure point. | Never convert into `401` to mask a dependency outage. |

### 12.1. Example with missing access token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="shipping-api"
Content-Type: application/problem+json

{
  "type": "https://api.shipping.example.test/problems/auth-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTH_REQUIRED"
}
```

The Bearer challenge per protocol rules signals that the API requires appropriate authentication; the `code` extension field in the body is an application convention.

### 12.2. Invalid token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="shipping-api", error="invalid_token"
Content-Type: application/problem+json

{
  "type": "https://api.shipping.example.test/problems/invalid-token",
  "title": "Access token was not accepted",
  "status": 401,
  "code": "INVALID_ACCESS_TOKEN"
}
```

Clients can attempt to obtain a fresh token via supported mechanisms if expired and policy allows. Never infinitely retry a token rejected for wrong issuer/audience or revoked permissions.

### 12.3. Insufficient scope

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="shipping-api", error="insufficient_scope", scope="shipments.create"
Content-Type: application/problem+json

{
  "type": "https://api.shipping.example.test/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE"
}
```

`scope` in the challenge can inform the client what capability is needed for the operation, though it does not mean the client **is entitled to request any scope it wants**. The authorization server still decides per policy. For object-level authorization errors, avoid exposing another tenant's IDs or objects in messages.

## 13. Errors at authorization and token endpoints

Distinguish **errors while requesting grants/exchanging tokens** from **errors while calling protected APIs**.

### 13.1. Token endpoint reports invalid code

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_grant"
}
```

`invalid_grant` can reflect an expired or already-used authorization code, redirect/client mismatch, or unmet grant conditions; inspect secure server logs to identify the exact cause. Token endpoints also return errors such as `invalid_client`, `invalid_request`, `unsupported_grant_type`, or `invalid_scope` as applicable. **Never place codes, verifiers, or real client secrets into public error logs.**

### 13.2. User denies authorization

In redirect flows, the authorization server can return an error like `access_denied` to a valid redirect URI along with `state` when appropriate. The client must verify `state` and display a suitable message. This is not evidence of a technical fault at the resource server API.

### 13.3. Lost responses

If a token endpoint or API connection drops before the client receives a response, the client **cannot automatically tell** whether the authorization code was already exchanged. Authorization codes are single-use; never blindly retry assuming the code remains unused. SDKs/clients must follow the authorization server's error/recovery rules, starting a new authorization transaction if necessary.

## 14. Token lifetimes, refresh, and permission revocation

Access tokens generally have **bounded lifetimes**, chosen based on risk policy, operational cost, and refresh capability.

- `expires_in` in the token response indicates advertised validity duration in seconds per the token endpoint definition.
- `exp` in a JWT (if present) enables checking expiration time, without replacing other validity checks.
- **Refresh tokens** can be presented to the token endpoint to obtain fresh access tokens; not every flow/client receives refresh tokens.
- When a user disconnects an app, credentials leak, or roles change, the system needs clear **revocation policies and effective enforcement timing**.

### 14.1. Refresh tokens are sensitive secrets

Refresh tokens can outlive access tokens and therefore require:
- Storage in a protected area suitable for the client type;
- Transmission exclusively to the token endpoint over TLS per protocol;
- Bounded scope/session lifetimes and anomaly detection;
- **Rotation and reuse detection** or appropriate sender-constraining, especially for public clients per modern security practices;
- Revocation upon logout, unlinking, or detected compromise per policy.

### 14.2. Refresh request example

```http
POST /oauth2/token HTTP/1.1
Host: auth.shipping.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=REFRESH_TOKEN_REDACTED&client_id=shipping-console
```

This is a **public client example** where the authorization server supports and issued a refresh token for that client. Confidential clients must perform client authentication per registration; refresh token defenses may also require device/key binding or rotation.

If the token endpoint returns a new refresh token, the client must follow rules to **replace, store, and never reuse the old token** per contract. Never treat a refresh token like an "everlasting password."

### 14.3. Self-contained JWTs and immediate revocation

A JWT access token verified offline by a resource server can still validate by signature and timestamp after permissions are revoked unless the system implements status checks or tight lifetimes. Hence you must weigh **short token lifetimes, introspection/revocation-aware checks, or dynamic permission policies** based on risk.

Never promise "instant access token revocation across all APIs" if services still cache permissions/tokens or validate purely offline.

## 15. Security layers that cannot be skipped

OAuth 2.0 is an authorization framework; using it securely requires protecting surrounding layers.

| Risk | Consequence | Defensive design |
| --- | --- | --- |
| **Authorization code interception** | Others try exchanging the code for tokens. | Authorization code + **PKCE S256**, exact redirect URI, short-lived single-use codes. |
| **Login CSRF / session mix-up** | Binds authorization outcome to the wrong session. | Random `state`, session binding, callback verification; OIDC mechanisms when needed. |
| **Uncontrolled Redirect URI** | Code redirected to an attacker-controlled host. | Register and match URIs strictly per policy; prevent open redirects. |
| **Access token leak** | Token abused as bearer credential. | TLS, secure storage, no query strings/logs, least-privilege scopes, bounded expiry. |
| **Refresh token leak** | Attacker mints new access tokens. | Protected storage, rotation/reuse detection or sender-constraining, revocation. |
| **Client secret in SPA/mobile** | Secret gets extracted. | Treat as public client; never rely on embedded secrets. |
| **Missing audience check** | Token for API A accepted at API B. | Validate issuer/audience/token profile at resource server. |
| **Overly broad scopes** | Client holds excess capabilities. | Least privilege, granular scopes, controlled grants. |
| **BOLA/IDOR** | Valid token reads another tenant's resources. | Per-resource and per-tenant authorization in the API. |
| **XSS/CSRF in web apps** | Token theft or session/cookie abuse. | Appropriate web architecture, CSP/XSS defense, CSRF protection, secure cookies, authorization. |
| **Token replay** | Stolen access token reused from elsewhere. | Short lifetimes, monitoring, consider sender-constrained tokens like mTLS/DPoP when warranted. |
| **Secrets logged** | Tokens, codes, verifiers appear in monitoring/tickets. | Redaction, secret management, log retention and access controls. |

### 15.1. Never pass access tokens in URL queries

Avoid:

```text
GET /v1/shipments?access_token=SECRET_VALUE
```

URLs land in server logs, browser history, referrers, and analytics. For bearer tokens, normally use `Authorization: Bearer ...` over TLS per applicable standards. Never place tokens in sample code, Git, tickets, or error messages.

### 15.2. CORS is not OAuth authorization

CORS is enforced by **browsers** to govern cross-origin JavaScript access. It does not grant scopes, validate tokens, or stop non-browser backend clients from calling an API. A CORS-allowed origin still needs valid tokens and resource permissions. Conversely, backend-to-backend APIs may need OAuth without needing CORS.

### 15.3. TLS and reverse proxies

Intermediary components must protect tokens in transit; if a gateway terminates TLS and forwards internal requests, trusted channels, proper header forwarding, and Authorization log redaction are required. Never let external requests inject identity headers that backend services trust as gateway-verified; enforce trust boundaries and signed/authenticated contexts when needed.

## 16. Choosing application architectures for safe token storage

### 16.1. Web app with backend / BFF

One architecture is **backend-for-frontend (BFF)**:
- The browser holds only a secure session cookie per application policy;
- The backend acts as the OAuth client and keeps access/refresh tokens server-side;
- The backend calls resource APIs on the browser's behalf;
- Session cookies require appropriate `Secure`, `HttpOnly`, and `SameSite` flags, plus **CSRF protection** suited to usage.

BFF reduces direct exposure of tokens to browser JavaScript, yet **does not eliminate all risks**: XSS can still abuse active sessions if UI policies and CSRF controls are missing.

### 16.2. SPA running entirely in the browser

If using a public client in the browser, prefer authorization code + PKCE with protections aligned to modern architectures. Never embed client secrets, and never use implicit grant in new designs. Decisions on storing access and refresh tokens must address XSS risk, page reloads, multi-tab sync, session lifetimes, and authorization server policies. Never assume `localStorage` is secure storage for sensitive credentials.

### 16.3. Mobile / native clients

Use the system browser / OS authorization agent per platform guidelines, registered/secure redirects, PKCE, and device secure credential storage. Never bundle a confidential client secret inside the app package. When receiving redirects via custom URI schemes, consider hijacking risks from other apps on the platform; app/universal links or equivalent safeguards mitigate this risk.

### 16.4. Service-to-service

Workers/backends use confidential clients, secret stores or key-based client authentication, narrow scopes, bounded token caching, and credential rotation. Never log tokens; avoid having every API call hit the token endpoint when proper expiry-aware caching can reduce load and latency.

## 17. Interaction between API Gateway and Resource Server

Real deployments often place an API gateway in front of services:

```mermaid
flowchart LR
    C[OAuth Client] -->|Bearer token over HTTPS| G[API Gateway]
    G -->|Enforce edge policies| G
    G -->|Forward trusted identity context| S[Shipping Resource Server]
    S -->|Check scope and object permissions| S
    S --> D[(Business data)]
    A[Authorization Server] -->|Metadata / keys / introspection via trusted channel| G
    A -->|Metadata / keys / introspection if needed| S
```

Responsibilities can be split in multiple ways:

1. Gateway verifies signature/audience and blocks invalid tokens; resource server handles per-shipment permissions.
2. Gateway runs token introspection and passes **trusted identity context** to the service via a secure internal protocol.
3. Resource server validates tokens directly on every request; gateway handles routing and rate limiting.

**Never let a service trust a header like `X-User-Id` from the Internet** without guaranteeing it was set by an authenticated component and protected in transit. Even when the gateway validates tokens, the resource server must know **which guarantees come from the gateway and which it must check itself**, avoiding responsibility gaps.

### 17.1. Gateway failures are not token failures

If a gateway cannot reach the authorization server for token introspection, that is an infrastructure failure. Do not unconditionally return `401 invalid_token`, misleading consumers into thinking they need to log in again. Return `503` or an appropriate 5xx per contract and configuration while failing closed so **invalid tokens are never permitted**. Public messages must not leak secrets or internal topology.

## 18. OAuth in OpenAPI and contract documentation

OpenAPI can describe OAuth 2.0 security schemes so consumers understand required flows and scopes per operation.

Example describing **authorization code** and **client credentials** with hypothetical scopes:

```yaml
openapi: 3.1.0
info:
  title: Shipping API
  version: 1.0.0
servers:
  - url: https://api.shipping.example.test
components:
  securitySchemes:
    shippingOAuth:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://auth.shipping.example.test/oauth2/authorize
          tokenUrl: https://auth.shipping.example.test/oauth2/token
          scopes:
            shipments.read: Read authorized shipments
            shipments.create: Create shipment requests
        clientCredentials:
          tokenUrl: https://auth.shipping.example.test/oauth2/token
          scopes:
            shipments.read: Read shipments using application permissions
paths:
  /v1/shipments:
    get:
      summary: List shipments within permitted scope
      security:
        - shippingOAuth:
            - shipments.read
      responses:
        "200":
          description: Shipment list
        "401":
          description: Missing or invalid token
        "403":
          description: Insufficient permissions for request
```

This is a **condensed specification**: it omits response schemas, pagination, error schemas, tenant access rules, security response headers, and OAuth client registration. Crucially, declaring a scope in OpenAPI **does not replace resource-server enforcement of scopes and object-level authorization**. `authorizationUrl`/`tokenUrl` serve their respective flows; OIDC discovery is a separate mechanism if supported.

### 18.1. Responsibilities of an API contract

A usable integration specification must publish:
- Authorization server and endpoints per environment;
- Client registration, redirect URIs, and supported client types;
- Allowed flows and PKCE/client authentication requirements;
- Scopes and audience/resource indicators if implemented;
- HTTP codes and error schemas for invalid tokens / missing scopes;
- Expired token replacement, lifetimes, and revocation behavior;
- Rate limits, tenant isolation, and per-resource permissions;
- Credential protection rules and what **must never** enter logs or support tickets;
- Versioning changes for security schemes and migration policies.

Consumers should never have to guess scopes by trial-and-error calls against endpoints.

## 19. OAuth and delegation across a chain of services

An integration chain may look like:

```text
Browser user → Sales frontend → Sales backend → Shipping API → Carrier API
```

Question: **Should Shipping API forward the Sales frontend's original access token straight to Carrier API?**

Not by default. Access tokens typically carry an **audience** and scopes tailored to a specific resource server. Sending Shipping API's token to Carrier API violates audience boundaries, crosses trust boundaries, and risks privilege leakage. Design one of the appropriate patterns instead:

- Shipping service uses its **own client credentials** to call Carrier API under application permissions.
- When delegated user permissions truly must span multiple hops, use **token exchange / on-behalf-of mechanisms** supported by the authorization servers/APIs, binding audience, scope, subject, and consent/policy properly.
- For business tracking, pass an **operation ID** across calls without copying user tokens.

**Never write user tokens directly into queues for async workers to reuse hours later** without designed protections, expiration handling, refresh, and authorization. Short-lived tokens may expire before the worker runs.

### 19.1. User-delegated vs. app-only authorization

| Aspect | User-delegated access | App-only access |
| --- | --- | --- |
| Permission context | Tied to a user/resource owner and granted policy. | Bound to application identity/permissions or service principal. |
| Typical flow | Authorization code + PKCE. | Client credentials. |
| Auditing | Must distinguish the user and the client acting on their behalf. | Must clearly record which app/service performed the action. |
| Security | Never mix user identity with broader application permissions. | Never infer a logged-in user exists. |
| Resource-level checks | Still mandatory per resource/tenant. | Still mandatory per app permissions and tenant. |

App-only never means "automatically all-powerful." Both the authorization server and resource API must constrain service permissions.

## 20. Operations, compatibility, and reliability

OAuth directly affects latency, availability, and error handling:

- **Token issuance latency:** token minting speed impacts login and integration startup flows.
- **Token caching:** reduces token endpoint traffic, but must handle expiry, clock skew, and revocation.
- **Key rotation:** resource servers must update verification keys via a trusted mechanism without extended downtime.
- **Secret rotation:** client credentials must rotate with policy-defined overlap windows; never hardcode secrets in source code.
- **Authorization service outage:** introspection/metadata failures can impact multiple APIs; failure policies must never accidentally accept invalid tokens.
- **Rate limiting:** token endpoints and resource APIs need throttling to protect against client refresh storms or concurrent retry bursts.
- **Observability:** log auth outcomes, issuer/audience mismatches, missing scopes, and redirect mismatches by error code and request ID, yet **never log raw access/refresh tokens, verifiers, or secrets**.
- **Compatibility:** changing scope names, audiences, token formats, or grant types can break clients even when business HTTP payloads remain unchanged.

### 20.1. Do not assume JWTs verify themselves forever

If the authorization server rotates signing keys, resource servers need a trusted update channel (e.g., protected/trusted JWKS) and proper cache/rotation handling. Tokens validly signed by a revoked key require clear handling. Switching token format between JWT and opaque can also break clients/services **if they depend on uncontracted internal details**.

### 20.2. Security and UX when tokens expire

A UI may receive `401 invalid_token` when an access token expires. The client should recover via valid flows (refreshing if granted and allowed), avoiding infinite identical retries. If refresh fails because authorization was revoked, the client should prompt re-authorization or surface disconnection cleanly. Never "fix" expiration by making tokens live indefinitely.

## 21. Testing API integrations with OAuth 2.0

Effective testing examines both the **authorization server** and the **resource server**:

| Scenario | What to verify |
| --- | --- |
| Client requests permitted scopes | Token response states granted scopes per contract. |
| Public client uses authorization code + PKCE | Only matching `code_verifier` exchanges the code; wrong verifier fails. |
| Callback `state` mismatch | Client refuses to bind token/outcome to the wrong session. |
| Unregistered redirect URI | Authorization server rejects per policy without redirecting codes to unauthorized URIs. |
| Valid client credentials | Token issued within app scope, no user interaction needed. |
| Missing access token on API call | `401` with appropriate Bearer challenge. |
| Expired / wrong-audience access token | `401 invalid_token` or corresponding error; no data returned. |
| Valid token lacking scope | `403 insufficient_scope` when semantically accurate. |
| Token with valid scope, wrong tenant | API denies/hides object; zero data leakage. |
| ID token sent as API access token | Resource server rejects wrong token type/audience/profile. |
| Revoked or reused refresh token | Authorization server enforces revocation/reuse defense without granting unauthorized access. |
| Client secret rotation | Client and authorization server transition cleanly without exposing secrets. |
| Authorization server temporarily unavailable | API/gateway handles infrastructure error safely without defaulting tokens to valid. |
| Tokens leaked in logs or URLs | Redaction controls and static/runtime tests detect violations. |

### 21.1. Testing without real production credentials

In test environments:
- Use test-dedicated registered clients and test resources.
- Mint test tokens signed/issued/targeted **for trusted test servers** to test validation; never embed production secrets.
- Test expiration using controlled clocks/mocks or test tokens.
- Never print full tokens in CI logs, failure screenshots, or artifacts.

**Never use production tokens to test an API capable of real creation/payments** unless explicitly authorized with controlled side effects.

## 22. Given–When–Then acceptance criteria

### AC-01 — Authorization code bound to session state

```gherkin
Given a client initiates an OAuth authorization request with state S
And the browser is redirected to the authorization server
When the callback returns an authorization code with a state different from S
Then the client refuses to complete login/session linking
And does not exchange the code for tokens for the mismatched session
```

### AC-02 — Wrong PKCE verifier cannot exchange code

```gherkin
Given an authorization code was issued with an S256 PKCE challenge
When the token endpoint receives the code with a non-matching code_verifier
Then the authorization server rejects the token request
And does not return an access token for the invalid request
```

### AC-03 — No client secret in public clients

```gherkin
Given an SPA is registered as a public OAuth client
When the application initiates the authorization code flow
Then it neither requires nor relies on a client_secret embedded in the JavaScript bundle
And the client uses PKCE alongside proper redirect and state rules
```

### AC-04 — Client Credentials receive only application permissions

```gherkin
Given a worker is registered as a confidential client with shipments.read
When the worker authenticates to the token endpoint using client credentials
Then the issued token is scoped to application permissions per policy
And the resource server does not fabricate a nonexistent user's permissions
```

### AC-05 — Missing Bearer token

```gherkin
Given the Shipping API requires a valid access token
When a client calls GET /v1/shipments without Authorization
Then the API returns 401 per contract
And the response includes an appropriate WWW-Authenticate Bearer challenge
And no protected data is returned
```

### AC-06 — Wrong audience rejected

```gherkin
Given a validly signed access token issued for the Payment API
When a client uses that token to call the Shipping API
Then the Shipping API rejects the token for incorrect audience/target
And does not access shipment data
```

### AC-07 — Missing scope distinguished from invalid token

```gherkin
Given a client holds a valid access token with scope shipments.read
When the client calls POST /v1/shipments requiring shipments.create
Then the API denies authorization, typically with 403
And the response does not treat the token as forged merely for lacking scope
```

### AC-08 — Object-level permissions still require checking

```gherkin
Given a caller holds a valid access token with scope shipments.read
And shipment X belongs to another tenant the caller is not permitted to access
When the caller requests GET /v1/shipments/X
Then the resource server denies or hides X per policy
And leaks no data from the other tenant
```

### AC-09 — Refresh tokens are not sent to resource APIs

```gherkin
Given a client has a refresh token and an expired access token
When the client needs to continue calling the Shipping API
Then the client uses the refresh token at the token endpoint per policy if permitted
And never puts the refresh token in Authorization Bearer when calling the Shipping API
```

### AC-10 — Permission revocation has an enforced mechanism

```gherkin
Given an administrator revokes a client's permissions at the authorization server
When the client continues using an existing token or requests a new one
Then the system adheres to published revocation and cache policies
And does not promise instant revocation if caches still carry a validity window
And every request remains subject to resource permission checks
```

### AC-11 — Infrastructure errors never become default permits

```gherkin
Given the resource server must verify tokens with a trusted component
And that component is temporarily unavailable
When a client calls an API requiring token verification
Then the system does not skip checks and grant default access
And responses and logs reflect an infrastructure failure per contract
```

### AC-12 — Tokens do not leak in logs

```gherkin
Given a client calls the API with an access token and a request fails
When the gateway/service writes logs and emits an error response
Then logs, traces, and public responses contain no verbatim access or refresh tokens
And request IDs plus error codes suffice for authorized investigation
```

## 23. Practical exercise: connecting a learning platform to a certificate service

**Context:** A learning platform has three components:

- A web application where instructors connect their accounts on a certificate service.
- A backend worker syncing certificate lists on a schedule.
- A Certificate API returning certificate lists and accepting certificate-issuance requests within permission scope.

Supported operations:

```text
GET  /v1/certificates                 → certificates.read
POST /v1/certificate-requests        → certificates.issue
GET  /v1/certificate-requests/{id}   → certificates.read
```

Both scopes describe only capability types; the API must verify **tenant, course, account, and learner eligibility**. A certificate request can be processed asynchronously and return `202 Accepted`, so the final certificate outcome must be queried separately.

### 23.1. Design tasks

1. Map the **four OAuth roles** to this problem. Where is the user/instructor, which app is the client, where is the token issuer, and which is the resource API?
2. Choose a user-facing flow for the web app; describe state, redirect URI, PKCE, and safe access token storage.
3. For the backend worker, explain when to use **client credentials** and why you cannot assume the worker inherits instructor permissions.
4. Define minimum scopes for listing certificates vs. creating issuance requests.
5. Describe resource-level authorization checks for another tenant's certificate.
6. Write a `GET /v1/certificates` request with a bearer token plus two error responses for **invalid token** and **insufficient scope**.
7. Explain token refresh/revocation when an instructor disconnects and when service credentials rotate.
8. Write a minimal OpenAPI security scheme, noting what OpenAPI cannot enforce automatically.
9. Configure logging/tracing without leaking tokens and describe impact if the authorization server goes down.
10. Write three Given–When–Then criteria: wrong redirect URI, right-scope token on wrong tenant, and read-only worker attempting to call issue.

### 23.2. Example request and outcomes

An instructor authorizes, and the client receives an access token with `certificates.read`; API call:

```http
GET /v1/certificates?limit=20 HTTP/1.1
Host: certs.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

The API returns the permitted list:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    { "certificateId": "cert_123", "status": "ISSUED" }
  ],
  "pageInfo": {
    "nextCursor": null
  }
}
```

If the client attempts `POST` when the token only holds `certificates.read`:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="certificate-api", error="insufficient_scope", scope="certificates.issue"
Content-Type: application/problem+json

{
  "type": "https://certs.example.test/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE"
}
```

Even if the instructor holds `certificates.issue`, the client **is still not automatically allowed to issue certificates for every learner**. The API must check issuance rights in the right course/tenant and whether the learner completed requirements.

## 24. Common misunderstandings

| Misunderstanding | Consequence | Accurate understanding |
| --- | --- | --- |
| "OAuth 2.0 is login itself." | Using access tokens like ID tokens; authenticating users in the wrong context. | OAuth is for authorization; OIDC adds the identity layer. |
| "Having an access token lets you read all resources." | BOLA/IDOR, cross-tenant data leaks. | Check both scope **and** resource-level authorization. |
| "Scopes requested by the client are guaranteed to be granted." | Client calls unpermitted operations. | Check actual granted scopes/policies. |
| "Client ID is a client secret." | Confusing client identification with client authentication. | Client ID is typically public; confidential clients authenticate separately. |
| "SPAs/mobile apps can keep a client secret." | Secret gets extracted. | Use public clients and PKCE / appropriate architectures. |
| "PKCE replaces state, redirect checks, and TLS." | CSRF/redirect/token leak vulnerabilities remain. | Combine layered defenses across the flow. |
| "Implicit or password grant is a quick win for new apps." | Security and compatibility risks. | Prefer authorization code + PKCE or appropriate modern flows. |
| "Sending bearer tokens in query strings is fine." | Tokens leak to logs/history/referrers. | Use the Authorization header over TLS. |
| "JWTs are good tokens so issuer/audience checks aren't needed." | Tokens accepted on wrong targets or confused with ID tokens. | Validate signature, claims, profile, and permissions. |
| "Refresh tokens call APIs just like access tokens." | Misuse and exposure of long-lived secrets. | Refresh tokens belong solely at the token endpoint. |
| "Client credentials mean an admin user is logged in." | App-only permissions confused with user-delegated access. | Record exact client/service principal and application scope. |
| "CORS already blocks other origins so auth isn't needed." | Backends are unaffected by browser CORS. | OAuth/authz are completely independent of CORS. |
| "Gateway validated the token so the service skips per-order checks." | Unauthorized resource access. | Pin down per-layer duties and enforce object-level checks. |
| "JWT revocation always takes effect instantly." | Permissions linger until TTL/cache expires. | Match revocation policies, expiry, and dynamic checks to reality. |
| "Changing scopes isn't a breaking change since JSON didn't change." | Older clients lose access / break integrations. | Govern OAuth contract changes and migrations. |
| "Pass the original user token to every downstream service." | Audience mismatch, wider credential exposure. | Use tokens/credentials tailored to each resource and trust boundary. |
| "Log tokens to speed up debugging." | Credentials leak in monitoring/tickets. | Log request IDs, errors, and redacted metadata. |

## 25. Checklist before publishing an OAuth 2.0 integration

- [ ] Identified resource owner, client, authorization server, and resource server for every journey.
- [ ] Separated **API access authorization** from **user identity authentication / OIDC**.
- [ ] Selected flows based on client environment and user presence; avoided risky legacy grants in new projects.
- [ ] User-facing apps use authorization code + PKCE where appropriate; clients handle state, redirect URIs, and callbacks securely.
- [ ] Public clients never rely on embedded client secrets for authentication.
- [ ] Confidential clients authenticate to the token endpoint per registration with properly managed secrets/keys.
- [ ] Scopes follow **least privilege**, with required scopes clearly stated per operation.
- [ ] Clients distinguish requested scope from granted scope.
- [ ] Access tokens target proper audiences/resources; resource servers reject wrong issuer/audience/type/expiry.
- [ ] JWTs are validated per exact profile and allowed algorithms; opaque tokens use trusted introspection if needed.
- [ ] Every request enforces per-object/per-tenant authorization, not broad scopes alone.
- [ ] `401` and `403` responses return appropriate Bearer challenges and semantic error codes.
- [ ] Token endpoint errors are separated from protected API errors and infrastructure failures.
- [ ] Access/refresh tokens, authorization codes, verifiers, and client credentials never appear in URLs, logs, or tickets.
- [ ] Refresh, expiration, rotation, and revocation align with client type and risk level.
- [ ] XSS/CSRF, browser cookie, redirect URI, and CORS policies operate independently of OAuth authorization.
- [ ] Downstream call policies prevent forwarding wrong-audience tokens or out-of-scope user tokens.
- [ ] API gateway and services agree on token verification, identity context, and resource-level auth boundaries.
- [ ] Fail-closed behavior and safe infrastructure error messages apply when tokens cannot be verified.
- [ ] Logs/traces use request IDs, permitted client IDs/subjects, audits, and redaction instead of raw credentials.
- [ ] Token expiry, caching, key/secret rotation, token-service outages, and rate limits are tested.
- [ ] OpenAPI documents security schemes, scopes, and responses; implementations enforce all published rules.
- [ ] Changes to scopes, audiences, policies, token formats, or grants are governed as integration contract changes.
- [ ] Tests cover valid tokens, missing tokens, wrong audiences, missing scopes, wrong tenants, bad PKCE/state, and revoked access.
- [ ] Consumers have clear guidance for disconnecting, re-authorizing, and handling errors without sharing passwords with third parties.

**Key takeaway:** OAuth 2.0 is not "a login token format," but an **authorization framework across client, authorization server, and resource server**, with or without an interactive user. Clients receive scoped access tokens, yet **APIs must still validate token integrity, intended target, required scopes, and permissions on specific resources**. Choosing the right grant flow, protecting credentials, returning accurate HTTP errors, and managing permission lifecycles make integrations secure, reliable, operable, and compatible.
