# Default Scope and Requested Scope

An order-management application calls the authorization server to request an access token. In the request, the application asks for `orders.read` and `orders.write`, yet the returned token is granted only `orders.read`. In another flow, the application omits the `scope` parameter and still receives read permission under default configuration. If the client assumes every requested permission was granted, or the API assumes tokens always hold read/write permissions, the system can misauthorize requests.

This lesson belongs to the **Scope** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. Its focus is distinguishing **default scope**, **requested scope**, and **granted scope** in OAuth 2.0/OpenID Connect (OIDC), as well as trust boundaries when issuing, validating, and using access tokens. This is part of the secure token lifecycle alongside JWT/opaque formats, access/refresh tokens, claims, audience, storage, revocation, and protection against token theft or replay.

After this lesson, you will be able to:

- Explain the meaning and configuration sources of default scope, requested scope, and granted scope.
- Determine exact behavior when a client **omits** `scope`, sends valid scopes, sends unauthorized scopes, or requests more permissions than granted.
- Distinguish scope from **audience/resource**, roles, object-level permissions, and user authentication requirements.
- Read and verify the `scope` field in token responses, JWT access tokens, or opaque token introspection responses.
- Design least-privilege scopes for web, mobile, service-to-service, and tasks requiring incremental authorization.
- Test cases of missing scopes, reduced scopes, revoked scopes, or clients mistakenly relying on requested scopes instead of granted scopes.

## 1. What Is Scope and Why Separate Its States?

In OAuth 2.0, **scope** is a mechanism to constrain the access boundaries a client requests and receives. A scope string can describe business capabilities like `orders.read`, `orders.create`, `payments.refund`, or standard/provider-specific names. **The meaning of each scope value is agreed upon by the authorization server and resource server via contract**; OAuth does not prescribe a universal business scope set for all applications.

Three core concepts:

| Concept | Question Answered | Source |
| --- | --- | --- |
| **Default scope** | If the request does not specify `scope`, is there a default permission set to process? | Configuration and policy of the authorization server (AS), potentially per client, grant, resource, or user |
| **Requested scope** | Which permissions is the client **asking for**? | The `scope` parameter in the authorization or token request, depending on grant |
| **Granted scope** | Which permissions does the AS actually **grant** to the token/grant? | Decision by the AS after evaluating client, subject, consent, policy, resource, and context |

These three values must not be conflated:

> **An authorization request is only a proposal; usable permissions must rely on the granted result and final verification at the API.**

For example, `seller-web` requests two scopes `orders.read orders.refund`. Policy permits `seller-web` only `orders.read`. The AS may grant fewer scopes depending on profile/policy or reject the request. In every case, the client must never "consider" `orders.refund` granted just because it appeared in the request.

Scope **does not replace** login. Authentication answers who has authenticated; OAuth authorization determines which resources a client may access with which permissions. A user who has completed MFA may still not be permitted to be granted `payments.refund`.

## 2. Scope Lifecycle from Request to API

```mermaid
flowchart TD
    C[Client starts OAuth flow] --> Q{Is scope parameter present?}
    Q -->|No| D[AS handles via default scope or rejection policy]
    Q -->|Yes| R[Requested scope]
    D --> P[Check policy and grant]
    R --> P
    P --> G{Does AS approve?}
    G -->|No| E[Return appropriate error, e.g., invalid_scope]
    G -->|Yes| T[Token with granted scope]
    T --> API[Client sends access token to right-audience API]
    API --> V[API verifies token, issuer, aud, expiry, and actual granted scope]
    V --> O[Check permissions by user / tenant / object]
    O --> A{Allowed?}
    A -->|Yes| OK[Execute task]
    A -->|No| DENY[Deny]
```

Each component has distinct responsibilities:

1. **Client** selects the scopes needed for a feature, sends the request, and inspects the issuance result.
2. **Authorization server** authenticates the client per client/grant type, evaluates policies, obtains consent when required, and decides whether to grant or deny scopes.
3. **Resource server** validates the access token issued for **that specific API** and requires appropriate scopes; then enforces business permissions on the resource.
4. **User/resource owner** may approve certain permissions when policy requires, yet consent cannot give a user permissions they do not already possess.

**Default**, **requested**, and **granted** are different stages of an authorization decision, not three different token types.

## 3. Syntax and How Requested Scope Is Sent

Section 3.3 of RFC 6749 specifies the OAuth `scope` parameter as a **space-delimited list of scope values**. Scope values are **case-sensitive**, and exact semantics depend on the authorization server.

Logical example:

```text
scope = "orders.read orders.create"
```

In a URL, spaces must be encoded, typically as `%20` (or appropriate form encoding). An abbreviated authorization request:

```http
GET /authorize?response_type=code
    &client_id=orders-web
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
    &scope=orders.read%20orders.create
    &state=random-unpredictable-state
    &code_challenge=derived-challenge
    &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

The HTTP snippet is wrapped across lines for readability, not a copy-pasteable raw request line. In real implementations, clients should use a proper OAuth library, URL-encode correctly, and manage `state`, `redirect_uri`, and PKCE. **PKCE is not a scope**: it protects the authorization code exchange and does not grant the token more permissions.

A service-to-service token request may send `scope` in the body:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=prices.read
```

The example omits **client authentication**: the authorization server must still authenticate the workload/client according to policy such as mTLS, private-key JWT, workload identity, or appropriate credentials before issuing a token. Sending only `grant_type` and `scope` is insufficient.

### 3.1. Each Scope Name Is an Atomic Value

If an API defines `orders.read`, requesting `orders` does not automatically create `orders.read`. Likewise, `orders.read` and `orders.read.all` have no default hierarchical relationship. **Never grant permissions via prefix matching** such as `scope.startsWith("orders")`, `scope.includes("read")`, or wildcards when the system has not formally defined them.

Example scope string parsing:

```text
grantedScopes = parseSpaceDelimitedScopes("orders.read orders.update")

require(grantedScopes.contains("orders.read"))  // Exact full-value match check
// Do not use "orders.read" in rawString with ambiguous substring checks
```

Scope `Orders.Read` **differs from** `orders.read` when scope names are defined as case-sensitive. When processing strings, systems should use a contract-compliant parser and bound length/scope count to reject malformed input.

## 4. What Is Default Scope?

**Default scope** is the set of scopes an authorization server may apply when a request **omits the `scope` parameter**. According to Section 3.3 of RFC 6749, if the client omits this parameter, the AS **must** either process the request using a predefined default value **or** fail the request if no appropriate default exists.

Crucial point: **OAuth 2.0 does not define a fixed default scope set across all products.** Default values are determined by AS implementation and configuration, and may vary by client, resource, grant type, user, tenant, or organizational policy.

Suppose an AS has an illustrative configuration:

| Client | Resource | Default Scope if `scope` Omitted | Maximum Scopes Client May Request |
| --- | --- | --- | --- |
| `seller-web` | Orders API | `orders.read` | `orders.read`, `orders.create` |
| `reporting-service` | Reporting API | `reports.read` | `reports.read` |
| `payment-admin` | Billing API | Not configured | `payments.read`, `payments.refund` per additional policy |

When `seller-web` omits `scope`, the AS may apply `orders.read`. If `payment-admin` omits `scope` with no default configured, the AS may reject and require the client to specify explicit permissions. These are **configuration assumptions of the example**, not defaults of every OAuth provider.

### 4.1. Where Are Defaults Configured? Check AS Policy

An AS may determine defaults across multiple layers:

- **Client-level default**: each client is configured with different default scopes.
- **Grant-level default**: user flows vs. `client_credentials` have different issuance policies.
- **Resource-level default**: tokens for Orders API differ from tokens for Billing API.
- **User/tenant policy**: even for the same client, permitted permissions depend on the principal's role and tenant.
- **Organizational policy**: sensitive scopes are never granted without explicit request, consent, or approval.

Clients **should not guess defaults** by probing APIs or assuming they always represent the broadest permission set. If a provider varies defaults by version or tenant, integrations must document the contract and verify **actual granted scopes**.

### 4.2. Defaults Are Not Automatically Least Privilege

Default scopes **can also be misconfigured too broadly**. For example, a reporting app only needs `orders.read`, yet the default includes `orders.write payments.refund`. If the client omits the `scope` parameter, the access token receives excessive privileges.

A safe principle is **making defaults fit common, non-sensitive needs or rejecting when no explicit scope is provided**, depending on architecture. For high-privilege tasks, requiring explicit scopes and dedicated policy checks is usually easier to audit.

## 5. Requested Scope: What Does the Client Want, and What Can the AS Decide?

Requested scopes are the values the client **proposes** at the authorization endpoint or token endpoint depending on grant type. The AS must evaluate whether the request is valid based on:

1. Is the client registered and eligible to request those scopes?
2. Do the grant type and target resource support those scopes?
3. Is the user/principal authorized to grant or use those permissions?
4. Are consent, authentication strength, or additional risk conditions required?
5. Do those scopes match the requested audience/resource?
6. Does current policy permit granting all, part, or requiring rejection?

Suppose `seller-web` sends:

```text
requested_scope = {"orders.read", "orders.create", "orders.refund"}
allowed_for_client = {"orders.read", "orders.create"}
allowed_for_user = {"orders.read"}
allowed_for_resource = {"orders.read", "orders.create", "orders.cancel"}

potential_grant = requested_scope
                  INTERSECT allowed_for_client
                  INTERSECT allowed_for_user
                  INTERSECT allowed_for_resource
# => {"orders.read"}
```

This is only an **illustrative model** for minimal permission intersection, **not a mandatory OAuth algorithm**. An AS may grant an allowed subset or reject outright per policy/implementation spec. Some AS implementations return `invalid_scope` when a scope is unknown, unauthorized, or outside policy. Clients must handle both outright rejection and partial issuance.

### 5.1. Unknown, Invalid, and Unauthorized Scopes

| Request | Situation | Outcome to Prepare For |
| --- | --- | --- |
| `orders.read` | Scope exists and client is allowed to request it | May be granted if policy is satisfied |
| `orders.read orders.write` | Client only has read permission | May be rejected or granted only `orders.read` per policy |
| `orders.fly` | Scope is undefined at the AS | Rejected, usually with invalid scope error |
| `payments.refund` | Sensitive scope, client not registered for it | Rejected per policy, not granted just because client asked |
| No `scope` | AS has an appropriate default | May grant default |
| No `scope` | AS has no appropriate default | Rejected |

**Do not arbitrarily add scopes outside requested/default and policy** just to make a client work. If a client lacks needed permissions, it must re-request via a valid flow or adjust functionality/UX; the resource server should never skip scope checks.

## 6. Granted Scope: The Source of Truth for Issued Permissions

**Granted scope** is the set of scopes the AS decides to issue for the token/grant. It may equal the requested scope, be narrower than the requested scope, or correspond to a default when the client made no specific request. An AS can also constrain by audience, lifetime, client, user, tenant, and token type.

In an OAuth 2.0 token response, the `scope` field follows an important rule from Section 5.1 of RFC 6749:

> The `scope` field in the token response is **optional if identical to the scope requested by the client**; **required if the granted scope differs from the requested scope**.

Example where the AS grants fewer permissions:

```json
{
  "access_token": "<opaque-or-jwt-access-token>",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

The client originally asked for `orders.read orders.create` yet received `scope=orders.read`. The client must treat order creation as **unauthorized** and should not attempt write operations with that access token.

If the client requests `orders.read` and the AS grants exactly `orders.read`, the AS may omit `scope` in the response per RFC 6749. The client should track its original request and provider contract to interpret this case, yet **never infer "all permissions" or "broadest default scope" just because the response omits the `scope` field**.

When the original request **omits `scope`**, an AS using defaults must have a way to communicate the actually granted scope per response/profile rules. The client must never assume defaults based on guesses from stale configurations.

### 6.1. Why Might the Token Response and Token Payload Differ?

Not every access token is a JWT; an opaque token can be an arbitrary string, so the client **cannot read claims** from the string. When using a JWT access token, the structure of `scope` and claims is defined by the token profile/contract, such as RFC 9068. The resource server must validate the token and scopes according to a trusted profile.

The client can rely on the **token response** to know which features are permitted to be requested; the **resource server** is the party enforcing permissions based on a valid access token (or introspection) and data policies. A client hiding the `Create Order` button for UX **is not an API security control**.

### 6.2. Principle of Restraint: Granted Scope Is Not the User's Maximum Permission

A manager has permission to create and cancel orders, yet an access token for a reporting feature only carries `orders.read`. The API must reject order-deletion requests using that token, even when the user holds the `manager` role. Conversely, a token with `orders.read` does not let a user read orders belonging to another tenant. Effective permission results from **token scope + principal permissions + object/tenant permissions + contextual policy**.

## 7. End-to-End Example: From Two Requested Scopes to One Granted Scope

Suppose an order-management SPA signs a user in via Authorization Code + PKCE. The client sends `scope=openid orders.read orders.create`, but the AS grants the user only read permission.

```mermaid
sequenceDiagram
    participant U as User
    participant C as SPA / OAuth client
    participant AS as Authorization server
    participant API as Orders API
    U->>C: Open application
    C->>AS: Authorize + PKCE + requested scope: openid orders.read orders.create
    AS->>U: Authenticate / consent per policy
    AS->>AS: Evaluate client, user, granted permissions
    AS-->>C: Redirect with authorization code + state
    C->>AS: Token request + code_verifier
    AS-->>C: access token + scope=openid orders.read
    C->>C: Notices orders.create is missing
    C->>API: GET /orders with access token
    API->>API: Verify iss, aud, exp, scope, object permissions
    API-->>C: List of orders permitted to read
```

In this example, `openid` enables OIDC, `orders.read` is an API permission, and `orders.create` was requested but **not granted**. If the client sends `POST /orders`, the API must reject it because the token lacks the write scope. Never write code assuming a successful login screen means every scope was granted.

**AS compatibility note:** whether partial scopes can be granted when mixing OIDC and APIs depends on the provider and contract. A provider may also reject the entire authorization request if a sensitive scope is disallowed.

## 8. Scope and Audience Are Two Independent Constraints

Scope answers **what can be done**; audience/resource answers **where the token may be presented**.

| Token | Audience | Scope | Valid Behavior |
| --- | --- | --- | --- |
| A | Orders API | `orders.read` | Request reads only at Orders API, per policy |
| B | Orders API | `orders.create` | Request creates only at Orders API, per policy |
| C | Pricing API | `prices.read` | Request price reads only at Pricing API |
| D | Billing API | `payments.refund` | Billing API only, subject to refund conditions |

Token D must not be accepted at Orders API even if it has a sensitive scope or a valid signature. APIs must verify `iss`, `aud`, `exp`, `nbf`, and token profile in addition to checking scope.

In OAuth 2.0, **Resource Indicators** (RFC 8707) allow a client to specify the target resource using the `resource` parameter if supported by the AS. For example:

```http
GET /authorize?response_type=code
    &client_id=orders-web
    &scope=orders.read
    &resource=https%3A%2F%2Fapi.example.com%2Forders
    &state=random-state
    &code_challenge=derived-challenge
    &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
```

The AS decides how to map the requested resource into `aud` without having to copy the raw URL verbatim. Never use a scope like `orders.read` instead of checking `aud`, or rely on `aud` while skipping scope checks.

## 9. Do Default/Requested Scopes in OIDC Differ from OAuth?

OIDC is an identity authentication layer built on OAuth 2.0. In OIDC, **the `openid` scope has special meaning**: clients use this value in authorization requests to request OIDC processing. Standard scopes such as `profile`, `email`, `address`, and `phone` describe requests for groups of user information per OIDC; they **do not turn into API business data read/write permissions**.

Example:

```text
scope = "openid profile email orders.read"
```

| Scope | Typical Meaning | Must NOT Be Assumed |
| --- | --- | --- |
| `openid` | Triggers an OIDC authentication request, receiving identity via appropriate flow | Grants permission to call every API |
| `profile` | Requests standard profile claims per OIDC and policy | Reads all business customer data |
| `email` | Requests email-related claims per OIDC | Email is always verified or sufficient as an authorization key |
| `offline_access` | Requests offline access capability when user is absent, per OIDC/AS policy | Guaranteed to receive a refresh token |
| `orders.read` | Business scope defined by Orders API | Reads every order across all tenants |

**`openid` should not be treated as a universal OAuth default.** If an AS adds `openid` automatically via custom configuration, that is a product-specific contract. Clients wanting standard OIDC behavior must send requests per OIDC rules rather than guessing default scopes.

### 9.1. `offline_access` and Refresh Tokens

OIDC defines `offline_access` to request the ability to receive a refresh token for offline access per policy. However, requesting `offline_access` **does not guarantee** the AS will issue a refresh token: it still depends on consent, client type, grant, configuration, and refresh token protection. Some providers have their own ways of issuing refresh tokens.

**A refresh token is not an access token**, is not sent to resource servers, and does not prove re-authentication with MFA. When a client renews an access token, the new permissions must still remain within the granted grant/policy boundaries.

## 10. Default/Requested Scopes by Client Type

### 10.1. Web with Backend or BFF

A Backend-for-Frontend (BFF) can store OAuth access/refresh tokens server-side while the browser uses a session cookie with appropriate `Secure`, `HttpOnly`, and `SameSite` attributes. The BFF should request scopes per feature: reporting needs `orders.read`, creation needs `orders.create` per policy. **Do not request broad permission sets just in case** for pages that might never be used.

If a BFF relies on undocumented default scopes, an AS configuration change can accidentally broaden permissions. Contracts and inspecting token responses help detect changes.

### 10.2. Single-Page Application (SPA)

An SPA is a **public client** and cannot safely hide a client secret in JavaScript. It should use Authorization Code + PKCE and request minimal scopes for the right API. Access tokens in the browser risk XSS theft/abuse; store tokens in memory or use a BFF when appropriate and restrict scope/TTL to limit impact.

If the AS returns reduced scopes, the SPA adjusts the UI to avoid prompting the user for unauthorized actions, **while the API must still enforce real checks**.

### 10.3. Mobile

Android/iOS apps are also public clients, typically using Authorization Code + PKCE with the system browser. Refresh tokens, if issued, should be stored using Keychain/Keystore and appropriate policies. Clients must track granted scopes and never use scopes from the initial request to assume still-valid permissions after refresh or policy changes.

### 10.4. Service-to-Service

In `client_credentials`, a service is a technical principal authenticated by the AS via an appropriate mechanism. Default scopes can differ per service and resource. For example, `inventory-service` only needs `prices.read` and should not be granted `prices.write` or `users.admin` by default.

```text
client_id = inventory-service
requested_scope = "prices.read"
resource = pricing-api
granted_scope = "prices.read"  # if policy permits
```

With Client Credentials, a refresh token is usually unnecessary: the service authenticates to request a new access token. Cache tokens by **client, audience, scope, and expiry**, and avoid using an API A access token for API B.

## 11. Incremental Authorization: Request Additional Permissions Only When Needed

An application initially only displays orders, and later enables a refund feature. Instead of requesting `orders.read payments.refund` right when the user logs in, the client can **request additional scopes** when the user actually initiates the refund feature, if the AS supports this model.

```mermaid
flowchart LR
    START[User opens order view page] --> READ[Request orders.read]
    READ --> VIEW[Read permitted orders]
    VIEW --> CLICK[User selects refund]
    CLICK --> NEWAUTH[Additional authorization request for payments.refund]
    NEWAUTH --> POLICY[AS evaluates client, user, consent, and policy]
    POLICY -->|Granted| REFUND[Appropriate token/permission to evaluate refund]
    POLICY -->|Denied| STOP[Do not execute refund]
```

**Requesting additional scope does not mean additional permission is granted.** Consent, re-authentication, MFA, or approval may be required. After receiving the new token, the API still checks scope and transaction permissions: is the user allowed to refund that order, is the amount within limits, and does the order state allow it?

When elevating permissions, avoid bundling everything into a single token with an overly broad audience. Separate access tokens for sensitive APIs, action-specific scopes, short lifetimes, and appropriate token exchange/delegation mechanisms can be used.

## 12. Scopes in Refresh Tokens and Token Exchange

### 12.1. Renewing with a Refresh Token

Per Section 6 of RFC 6749 on OAuth 2.0, when using a refresh token, the client **may** send the `scope` parameter to request a narrower scope. The requested scope must not include permissions beyond what the resource owner originally granted; if the client omits `scope`, the scope is treated as the originally granted scope per standard rules, while the AS must still enforce current policy.

Illustrative example:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token>&scope=orders.read
```

In real deployments, refresh tokens must be protected and **the client must be authenticated when policy requires**; the example omits these details. The AS may issue a narrower-scoped access token per supported mechanisms, and a refresh token cannot be used to quietly request `payments.refund` if that scope was never granted through a valid flow. Downscoping support and error behavior also depend on the provider; the client must inspect the result.

If a user's role is removed, a refresh token remaining on a device **does not mean** the AS should re-issue the old permissions. Current policy, grant revocation, and session limits must be applied upon issuance.

### 12.2. Token Exchange Between Services

When service A receives a token intended for A and needs to call service B, A should not forward the wrong-audience token verbatim to B. OAuth 2.0 Token Exchange (RFC 8693) can be used when supported by the AS to obtain a new token with the target audience/resource and appropriate scope under managed delegation or impersonation mechanisms.

```mermaid
sequenceDiagram
    participant CLIENT as Client
    participant A as Orders API
    participant AS as Authorization server
    participant B as Billing API
    CLIENT->>A: Token aud=Orders, scope=orders.read
    A->>A: Verify token and downstream call permissions
    A->>AS: Request token exchange for Billing API, scope=billing.summary.read
    AS->>AS: Verify source token, actor, target, and policy
    AS-->>A: Token aud=Billing, granted scope per policy
    A->>B: Call API with token intended for Billing
    B->>B: Verify issuer, audience, expiry, scope, policy
    B-->>A: Permitted data
```

Token exchange **does not guarantee on its own** that the output token always has reduced permissions. The AS must strictly validate the request and policy. In particular, a service holding a high-privilege technical token must still check the original user's permissions and data objects to avoid **confused deputy** issues.

## 13. Scope in JWT Access Tokens and Opaque Tokens

### 13.1. JWT Access Token

If the AS uses JWT access tokens per an appropriate profile, the payload may look like:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web",
  "scope": "orders.read",
  "iat": 1795000000,
  "nbf": 1795000000,
  "exp": 1795000900
}
```

This is an example of a **decoded payload**, not a token you can trust without cryptographic verification. The resource server must verify the signature with a trusted issuer's key, allowed algorithms, `iss`, `aud`, `exp`, `nbf`, and token type/profile before using `scope` per contract.

Signed JWTs normally have a Base64URL **readable** payload, not confidential encryption. Avoid putting secrets, unnecessary PII, or overly broad permissions into tokens; limit TTL and protect tokens during transmission/storage.

### 13.2. Opaque Access Token

An opaque token does not let the client or API read claims directly from the string. The API can use the AS's **token introspection** endpoint (RFC 7662) or a trusted lookup mechanism to determine status, scope, client, audience, and expiration.

Illustrative introspection response:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "orders-web",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "exp": 1795000900
}
```

The API must verify `active`, audience, scope, and policy conditions, and secure the introspection channel. Caching results can speed up processing, yet introduces latency upon revocation or permission changes. **Never infer a default scope simply because an opaque token has active status.**

### 13.3. Scope Is a Necessary Condition, Not Full Authorization

For example, a token has `scope=orders.read`, yet the user requests `GET /orders/9001` belonging to another tenant. The API must deny it because the token does not allow bypassing owner/tenant permissions. If an API receives `scope=orders.create` while the account status is locked, the AS/resource server must enforce the appropriate status policy.

## 14. Implementing Scope Checks at the Resource Server

An API should enforce **deny by default**: allow only when the credential is valid, matches the right audience, and holds sufficient permissions for the specific operation.

Pseudocode for reading an order:

```text
token = readBearerToken(request.headers.Authorization)

claims = verifyAccessToken(
    token,
    trustedIssuer = "https://auth.example.com",
    expectedAudience = "https://api.example.com/orders",
    allowedAlgorithms = ["RS256"],
    trustedJwks = configuredIssuerJwks
)
if claims is invalid:
    return 401 Unauthorized

grantedScopes = parseSpaceDelimitedScopes(claims.scope)
if "orders.read" not in grantedScopes:
    return 403 Forbidden

order = loadOrder(request.orderId)
if order is missing:
    return 404 Not Found

if !policy.canReadOrder(claims.sub, order.tenantId, order):
    return 403 Forbidden  # or 404 to avoid disclosing existence

return 200 OK with allowedFields(order)
```

This is pseudocode; real systems must use access token verification libraries, scope parsers, owner/tenant policies, and token type validation matching the provider. **Never read claims from an unverified JWT to make permission decisions**, and never automatically accept an OIDC ID token in place of an access token.

### 14.1. Distinguishing 401 and 403

- **401 Unauthorized** is typically used when the token is missing, invalid, expired, has the wrong audience, or the credential cannot be authenticated.
- **403 Forbidden** is typically used when authenticated yet lacking sufficient scope/business permissions. For Bearer Tokens per RFC 6750, the API may return `WWW-Authenticate` and the `insufficient_scope` error per protocol.
- **404 Not Found** may be used per policy to avoid revealing the existence of an object the user is not permitted to view.

Example response for an access token missing a scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders.create"
```

This is an example of error reporting per OAuth Bearer; whether to disclose the exact required scope in the response must align with security policy and API documentation.

## 15. Common Mistakes with Default and Requested Scopes

| Mistake | Consequence | Right Design |
| --- | --- | --- |
| Omitting `scope` thinking AS grants no rights if absent | AS may grant an unexpectedly broad default | Actively request minimal scope and know default policies |
| Assuming requested scopes are always granted | Client runs features lacking permissions and may handle errors wrongly | Inspect token response and actually granted permissions |
| Assuming absent `scope` field in token response means full permissions | Privilege escalation due to misinterpretation | Apply RFC/profile rules, track requested scope, never infer permissions |
| Matching scopes via substring/prefix | `orders.read.all` mistaken for `orders.read` | Parse scope set and compare full values, case-sensitively |
| Bundling all resources into one default token | Token becomes usable at more APIs than necessary | Restrict audience and scope per API |
| Using ID token to call API | Wrong purpose and audience | Resource server accepts only proper-profile access tokens |
| `admin` role bypasses scope check | Token gets expanded beyond granted scope | Check scope, user role, and object permissions simultaneously |
| Having read scope allows viewing all data | BOLA/IDOR, leaking other tenants' data | Check owner, tenant, and current data |
| Refresh token always exchanges into higher-privilege token | Privilege escalation via token renewal | Enforce grant and AS policy; elevate permissions only via valid flows |
| Logout or role change invalidates all JWTs immediately | Old tokens may still be usable until `exp` | Appropriate TTL, revocation/policy checks |

## 16. Case Study: Default Scope Exposes Unintended Permissions

Suppose the AS configures the default for `sales-dashboard` as:

```text
default = {"orders.read", "customers.read", "orders.cancel"}
```

The dashboard only needs to view order statistics, yet the client omits the `scope` parameter completely. The AS applies the default; the access token is granted order-cancellation permissions as well. If the token is stolen via XSS, an attacker gains the ability to call cancel endpoints (even though the API still must check user permissions per order).

**Improvement:** set minimal defaults or require clients to declare scopes for risky tasks; the dashboard sends `scope=orders.read` and uses only tokens intended for Orders API. The API still checks `aud`, `scope`, and owner/tenant. This does not eliminate XSS, but **reduces the impact of a stolen token**.

### Testing Five Variations

| Request Variation | Hypothetical AS Outcome | What Client/API Must Do |
| --- | --- | --- |
| Omit `scope` | Default `orders.read` | Confirm actual grant; read only if policy permits |
| Request `orders.read` | Grants exactly `orders.read` | Client can show view feature; API verifies |
| Request `orders.read orders.cancel` | Grants only `orders.read` | Client does not treat `orders.cancel` as granted |
| Request `orders.cancel` when disallowed | Rejects with scope/policy error | Handle failure, do not bypass permissions |
| Request `orders.read` for Billing API | AS rejects or applies separate policy | Do not use Orders API scopes for Billing API |

These are **simulated assumptions** of an AS; reality also depends on grant, resource, policy, and how the provider reports errors. These cases must be tested on the specific integration.

## 17. Testing and Monitoring Plan

To prevent regressions when scope policies change, test:

1. **Omitting `scope`** when the AS has a default and when it has none; verify both token response contents and actually granted permissions.
2. **Valid/contract scopes**: client requests a permission and receives exactly that permission; API allows the matching operation.
3. **Out-of-policy scopes**: attempt to request permissions outside what the client/user is allowed; AS must reject or issue a subset per contract.
4. **Unknown/wrong-case scopes**: must not be misinterpreted as valid names.
5. **Granted narrower than requested**: client does not execute denied features; API also blocks requests lacking scope.
6. **Token response omitting `scope`** when granted equals requested: client understands standard rules and provider contract.
7. **Wrong audience**: a token with the right scope but meant for another API must still be rejected.
8. **Right scope, wrong owner/tenant**: API must deny, including list queries, exports, or batch operations.
9. **Refresh with narrower scope**: succeeds only if supported by the AS per rules; never escalates beyond the grant.
10. **Role change/account lock/grant revocation**: access token and refresh token behavior follows designed TTL/revocation rules.
11. **Copied/replayed tokens**: limit risk with HTTPS, secure storage, TTL, anomaly detection, or sender-constrained tokens.

Monitor controlled audit events for **client ID, resource/audience, requested scope, granted scope, issuer, issuance/denial outcome, endpoint, and policy reason**. Never log raw access/refresh tokens or unnecessary personal data. Persistent mismatches between requested and granted scopes can indicate misconfiguration or policy changes.

## 18. Checklist for OAuth/OIDC Designers

Before going to production, answer:

1. **What are the default scopes and where are they configured?** Do they depend on client, grant, resource, or user/tenant? Who owns changes?
2. **What happens if `scope` is omitted?** Does the AS grant defaults or reject? Are there documentation and explicit tests?
3. **Are requested scopes minimal?** Does the client ask only for scopes needed by active features or request everything just in case?
4. **How are granted scopes determined?** Does the client properly handle the `scope` field in token responses and partial-grant responses?
5. **Are scope and audience separated?** Does each API accept only tokens intended for itself with the right operation permissions?
6. **Is there a clear scope naming contract?** Are names case-sensitive, parsed as a list, and free of prefix matching?
7. **Are object-level permissions checked?** Read scopes never skip owner, tenant, field-level, or business-state checks.
8. **Is OIDC used properly?** `openid`, `profile`, `email` differ from API permissions; `offline_access` does not guarantee refresh tokens.
9. **How are refresh and delegated access constrained?** Does the AS block escalating scope beyond grant/policy, and do downstream tokens carry the right audience?
10. **How are changes handled while tokens remain valid?** Are TTL, introspection, revocation, refresh rotation, and self-contained JWT handling appropriate?
11. **What if a token leaks?** Are scopes and audiences narrow enough, and are token theft/replay defenses plus detection/revocation in place?

**Key point to remember:** the `scope` a client **requests** is not yet the scope **granted**; a **default** scope exists only per authorization server configuration and has no universal OAuth value set. APIs should rely only on access tokens verified for right issuer, audience, expiration, and actually granted scope, and continue verifying the principal's permissions on the specific resource. This design maintains the **least privilege** principle across the token lifecycle.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Section 3.3 on scope, Section 5.1 on token response, Section 6 on refresh token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `insufficient_scope` and API request handling.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting resource/audience.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): token exchange and delegation.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): claims of JWT access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): metadata and scopes of opaque tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token/grant revocation.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting authorization codes.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern security practices for OAuth.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `openid`, claim-requesting scopes, and `offline_access`.
