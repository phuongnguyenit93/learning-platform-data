# API Token Consumption and Resource Verification Flow

In a Keycloak-based system, an application obtains an access token from the authorization server and then sends that token to the API holding the resource. The API verifies the token and enforces access policies before processing the request. These two stages serve different roles: Keycloak decides whether to issue a token; the API decides whether that token authorizes performing a specific operation on a specific resource.

This lesson presents flows using OAuth 2.0 and OpenID Connect from a language-agnostic perspective. The principles apply to web applications, mobile applications, API gateways, internal services, and multi-tenant systems.

## 1. Roles in an API Request

| Component | Responsibility | Example |
| --- | --- | --- |
| User | Authorizes the application to act within their context | Employee viewing an invoice |
| Client | Initiates token acquisition flows and calls APIs | Employee portal, mobile app, background job |
| Keycloak | Authenticates subjects and clients per flow, applies policies, and issues tokens | `workforce` realm |
| Resource server | Exposes APIs, verifies tokens, and enforces authorization | Invoice service |
| Business data source | Holds data required to make resource access decisions | Invoice owner, tenant, record state |

A Keycloak client is a protocol and access-control configuration model, not necessarily synonymous with a single process. A system may register separate clients for a web UI, a mobile app, and an integration worker.

### 1.1. Access Token, ID Token, and Refresh Token

- **Access token** is presented to a resource server to access APIs within granted scope.
- **ID token** provides the client with information about user authentication in OpenID Connect. Do not use an ID token in place of an access token to call APIs.
- **Refresh token** is sent to the token endpoint to request new access tokens according to session and client policy. Do not send refresh tokens to business APIs.

A token with a valid signature is not necessarily the token type an API needs. For example, an ID token may be validly signed by Keycloak, yet its audience is the login client rather than the invoice API. The resource server must verify both the purpose and constraints of the token.

## 2. Choosing a Token Flow by Actor

### 2.1. With a User: Authorization Code Flow

The application redirects the user to Keycloak to log in. After successful authentication, Keycloak sends an authorization code to the registered redirect URI. The client exchanges the code for tokens at the token endpoint.

PKCE binds the code exchange to the client that initiated the request using a `code_verifier` and `code_challenge` pair. Public clients such as mobile apps or browser-based apps cannot hold a long-lived client secret confidentially. These client types must use appropriate mechanisms such as Authorization Code Flow with PKCE.

A backend capable of holding secrets can authenticate the client at the token endpoint using the configured method while also using PKCE when required by flow design. `state`, `nonce` when using OIDC, and redirect URI validation each serve distinct roles; PKCE does not replace all login flow checks.

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant C as Application client
    participant K as Keycloak
    participant R as Resource API
    U->>C: Open feature requiring login
    C-->>U: Redirect to authorization endpoint
    U->>K: Log in, complete MFA if required
    K-->>U: Redirect to redirect URI with code
    U->>C: Deliver authorization code to client
    C->>K: Exchange code, send code_verifier and client auth if needed
    K-->>C: Access token and flow-appropriate tokens
    C->>R: Authorization: Bearer access_token
    R->>R: Verify token and resource permissions
    R-->>C: Data or access error
```

In an application running entirely in the browser, browser-side code itself may perform the token request if the architecture chooses that pattern. In a backend-serving-UI model, the backend can hold tokens and use protected session cookies for browser communication. The two models differ in token management and attack surface, yet the backend API still must verify the credential passed to it.

### 2.2. Without a User: Client Credentials

A background job can obtain a token using Client Credentials when acting under its own service identity. In Keycloak, this flow is typically tied to the service account of an appropriately configured client.

```mermaid
sequenceDiagram
    participant J as Reconciliation job
    participant K as Keycloak
    participant R as Invoice API
    J->>K: Client Credentials + client authentication
    K-->>J: Service identity access token
    J->>R: Bearer access token
    R->>R: Verify token and service permissions
    R-->>J: Authorized result
```

This token does not represent a logged-in employee. If the API needs to know which user triggered an operation, do not arbitrarily attach a `user_id` header and treat it as an identity verified by Keycloak.

Each service should have an appropriate identity and scoped permissions. Sharing a single broadly privileged client across all integrations makes permission scoping, revocation, and auditability difficult.

### 2.3. Do Not Collect User Passwords Just to Call APIs

Do not design applications that collect a user's Keycloak password and forward it to the token endpoint as the default way to obtain tokens. Doing so increases the number of places exposed to passwords and does not fit many MFA or identity federation mechanisms. Use redirect-based login flows so Keycloak fulfills its authentication responsibility.

## 3. Token Contract Between Keycloak and APIs

Before writing a verifier, agree on a minimal contract:

```text
Trusted issuer: https://id.example.com/realms/workforce
API audience: invoices-api
Expected read permission: invoices:read scope or defined role
Tenant policy: verify membership and resource tenant
Signature algorithms: allowlist per deployment configuration
Clock skew: small, bounded, and monitored
```

The scope and audience names here are design examples. Keycloak does not automatically emit these exact values simply because an API has a similar name. Configure clients, client scopes, protocol mappers, and audiences according to the chosen model, then inspect actual tokens.

An illustrative payload might contain:

```json
{
  "iss": "https://id.example.com/realms/workforce",
  "sub": "8e25b650-7b29-4c4d-a8fb-e0f67bb69c21",
  "aud": ["invoices-api"],
  "azp": "employee-portal",
  "exp": 1922353800,
  "iat": 1922353500,
  "scope": "openid invoices:read",
  "resource_access": {
    "invoices-api": {
      "roles": ["invoice-reader"]
    }
  }
}
```

This is an illustrative payload only, not a signed token and not a template claiming every Keycloak token contains these claims. Claim structure depends on protocol mappers, client scopes, and realm configuration.

Distinguish key fields:

- `iss` identifies the token issuer.
- `sub` identifies the subject within the issuer's context; do not assume it is a username or email.
- `aud` identifies intended token recipients and may be a string or an array.
- `azp` may indicate the authorized client associated with the token in the usage model. Do not use it in place of API audience validation.
- `exp` is the expiration time, expressed as a JWT NumericDate.
- `scope` usually expresses granted scopes, though how they map to API permissions must be defined.
- Roles in claims such as `realm_access` or `resource_access` exist only according to corresponding configuration; the API must read from the right location and the right client.

Two realms can use the same `sub` value. For systems accepting multiple issuers, the `(iss, sub)` pair is generally a clearer identifier basis than `sub` alone.

## 4. Client Sending an Access Token to an API

The standard way to send a bearer token is via an HTTP header:

```http
GET /invoices/INV-1042 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

A bearer token allows whoever holds it to use it within the conditions the token permits. Therefore, protect tokens from theft and unintended disclosure:

- Use HTTPS on legs requiring transport protection.
- Avoid putting tokens in URLs, as URLs readily appear in logs, browser history, and analytics systems.
- Do not write raw tokens into logs or error messages.
- Do not send a token to a service merely because it has an internal URL; consider audience and required permissions.
- Restrict token storage locations and access permissions according to client architecture.

CORS controls certain cross-origin browser behaviors. CORS does not replace token verification and does not prevent non-browser clients from calling the API.

## 5. Resource Server Verifying JWTs Locally

If the access token is a signed JWT and the system chooses local verification, the API needs a maintained verification library with explicit trust configuration. Base64URL-decoding to read JSON is not signature verification.

### 5.1. Required Verification Sequence

A verifier must perform checks matching the token contract:

1. Parse the well-formed bearer token, enforce size limits, and reject malformed input.
2. Select issuer configuration from a pre-configured allowlist of trusted issuers.
3. Permit only approved signature algorithms; do not accept arbitrary algorithms merely because the token header requests them.
4. Select the verification key from the corresponding trusted key set and verify the signature.
5. Verify the issuer matches an allowed issuer exactly.
6. Verify the audience contains the identifier of the receiving API.
7. Check `exp`, `nbf` if present, and other policy time constraints, with bounded clock skew.
8. Verify token type and required claims per the deployment contract.
9. Only after verification succeeds, use claims as inputs to access decisions.

Internal execution order within a library may vary, yet acceptance must satisfy all conditions. Data parsed from a token prior to verification remains untrusted data.

```text
authorize(request, resource):
    token = extractBearerToken(request)
    verified = verifier.verify(token, configuredTrust)
    required = permissionFor(request.method, request.route)

    requirePermission(verified, required)
    requireTenantMembership(verified.subject, resource.tenant)
    requireResourcePolicy(verified.subject, resource)

    return allow
```

This is pseudocode illustrating responsibility boundaries. A library providing only a `decode()` function does not fulfill the role of `verifier.verify()`.

### 5.2. Discovery and JWKS

For an OIDC realm, discovery metadata may be published at a path such as:

```text
https://id.example.com/realms/workforce/.well-known/openid-configuration
```

Metadata specifies the issuer and endpoints, including `jwks_uri`. JWKS contains public keys for verifying corresponding signatures. Private keys used for signing tokens must remain within the token-issuing infrastructure.

APIs should fetch metadata from pre-configured trusted issuers. Do not construct a URL from an arbitrary `iss`, `jku`, or `x5u` inside a token and fetch from it. Doing so can trick the API into trusting an attacker's key or sending requests to unintended destinations.

If multiple realms are supported, map allowed issuers to verification configurations. Do not turn multi-tenant support into accepting any issuer whose URL resembles Keycloak's structure.

### 5.3. Key Caching and Key Rotation

APIs typically cache JWKS to avoid calling Keycloak on every request. When encountering an unknown `kid`, the verifier may refresh the key set under rate-limited controls.

Operational requirements include:

- Partition caches per issuer to avoid mixing keys across realms.
- Rate-limit refreshes when encountering repeated invalid `kid` values.
- Enforce timeouts and explicit error handling when fetching keys.
- Never skip signature verification when keys cannot be retrieved.
- Coordinate key rotation with issued token lifetimes and API key cache durations.

If the required key is already cached and still permitted by policy, the API can continue verifying valid tokens while Keycloak is temporarily unreachable. If a new key appears that the API has not yet fetched, corresponding tokens may be rejected. Continuing during an outage does not mean an API may accept unverified tokens.

## 6. Verification via Introspection

Introspection is how a resource server asks the authorization server about a token's status. With Keycloak, the realm endpoint typically takes the form:

```text
https://id.example.com/realms/workforce/protocol/openid-connect/token/introspect
```

The resource server authenticates to the endpoint using a configured and permitted client authentication method. This credential must be protected like a service secret.

A high-level exchange:

```http
POST /realms/workforce/protocol/openid-connect/token/introspect HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: <configured client authentication method>

token=<url-encoded-access-token>
```

The response may contain `active` along with token attributes returned by the server. The API accepts the request only when a valid response from the trusted endpoint shows the token is active and all required API constraints are satisfied.

`active: true` does not prove the user can read every resource. The API still must check that the token is intended for its resource, within valid timeframes, and carries required permissions per contract. If the response does not provide enough information needed by policy, do not infer missing attributes.

### 6.1. Comparing the Two Verification Methods

| Criterion | Local JWT verification | Introspection |
| --- | --- | --- |
| Primary processing path | API checks signature and claims | API calls trusted endpoint to check token |
| Latency | Typically low, no remote call per request | Depends on network and endpoint response time |
| Keycloak dependency at serve time | Needed to fetch or refresh keys, depending on cache state | Direct on uncached checks |
| Current state visibility | Limited for already-issued tokens | Can reflect server state per deployment policy |
| Caching | Caches public keys | Can cache responses with appropriate bounds |
| Suitability | Systems needing independent processing with self-contained tokens | Systems needing server-side token checks or opaque tokens |

Introspection is not a guarantee of instantaneous revocation in every case. Verify how Keycloak handles that token type and session state, as well as any caching duration at the gateway or API.

If caching introspection responses, cache duration must align with revocation requirements and must not extend beyond token validity. When the endpoint errors, the API must not turn a connection failure into `active: true`.

## 7. From a Valid Token to Resource Permissions

The API needs to distinguish three questions:

1. **Is the credential valid?** Do signature or introspection, issuer, audience, and expiration meet requirements?
2. **Does the subject have permission for the action?** For instance, does it have `invoices:read` or the `invoice-reader` role?
3. **Does that permission apply to this specific resource?** For instance, does the invoice belong to an authorized tenant or within the subject's management scope?

For example, a user holding the `invoice-reader` role is not entitled to read every invoice of every company on the same platform. The API must query or inspect business data to determine tenant ownership and access scope.

Do not take `tenant_id` from a client-supplied URL or header and treat it as proof of tenant membership. That value is only a request input. It must be checked against trusted identity and policy.

### 7.1. Scopes and Roles Can Coexist

Scopes describe grants issued to a token in the OAuth model; roles describe permission classifications in an identity model. An API may use scopes, roles, or both, provided the contract is clear.

Example:

```text
GET /invoices/{id}
    requires invoices:read scope
    and permission to read invoices in the corresponding tenant

POST /invoices/{id}/approve
    requires invoice-approver role
    and check that the approver is not the invoice creator
```

The separation-of-duties condition in the second example is a business policy. Assigning a role in Keycloak alone does not enforce this rule inside the application's database.

### 7.2. MFA and Authentication Strength

Do not assume every token originated from an MFA login. If an API requires proof of authentication context or freshness, corresponding claims and issuance policies must be agreed upon, such as using `acr`, `amr`, or `auth_time` when appropriately configured.

APIs should only make decisions based on the agreed and verified semantics of these claims. Seeing a field whose name relates to MFA is not enough to conclude a business requirement was satisfied.

## 8. Token Expiration, Refresh, and Session Termination

Access tokens have finite lifetimes. Upon expiration, clients obtain new tokens according to their mechanism:

- Clients with a user session can use a refresh token if allowed by flow and policy.
- Clients using Client Credentials typically request a new access token with service identity when needed.
- If refresh is no longer valid, the client may need to re-initiate the login flow.

Business APIs do not accept refresh tokens to exchange them on a client's behalf as default behavior. The component responsible for holding refresh tokens and interacting with the token endpoint must be clearly defined in the architecture.

### 8.1. Avoiding Retry Loops

If an API returns an expired-token error, the client may refresh once per design and retry the appropriate operation. Do not refresh indefinitely on every `401`, as the root cause may be a wrong issuer, wrong audience, or invalid credential.

Write requests need mechanisms to avoid duplicate execution on retry, such as business-level idempotency. Successfully refreshing a token does not indicate how far the previous request progressed on the server.

When multiple concurrent requests detect an expiring token simultaneously, the client should coordinate to avoid competing refreshes. This is especially important when refresh token rotation or reuse limits are enabled.

### 8.2. Logout and Access Token Revocation

Logout can end session state depending on flow and configuration, yet an API that only verifies JWTs locally does not automatically receive notifications of every session change. Issued access tokens may continue being accepted by APIs until expiration unless an enforcement mechanism is implemented by the API.

A requirement such as "locking an account must block access within one minute" must be engineered into concrete limits: token lifetime, how APIs check status, introspection caching, and session termination processes. Do not simply flip a flag in the admin UI and assume all APIs notice immediately.

## 9. API Gateways and Downstream Services

A gateway can verify tokens, enforce rate limits, and reject invalid requests early. However, downstream services still need a clear trust model.

If a service receives tokens directly, it must verify them according to its own audience and permissions. If the gateway forwards an internal identity representation instead of the token, protect the transport channel and prevent external clients from spoofing identity headers. Services should trust only assertions arriving from authorized components over controlled connections.

In a call chain where service A calls service B, do not forward the original access token out of habit. Check:

- Does the original token include B's audience?
- Does B need the user's context, or only A's service identity?
- Do permissions in the token exceed what the downstream call needs?
- Is the chosen delegation or token exchange mechanism properly configured and controlled?

Token exchange can be part of a supported and properly configured architecture, though it is not an automatic step appearing in every API flow.

## 10. Meaningful Error Handling

| Scenario | Typically appropriate API behavior | Client handling |
| --- | --- | --- |
| Missing bearer token on protected resource | `401 Unauthorized`, appropriate challenge | Initiate authentication or supply token |
| Unverifiable or expired token | `401 Unauthorized`, `invalid_token` where applicable | Controlled refresh or re-login |
| Valid token lacking action permission | `403 Forbidden`, `insufficient_scope` where appropriate | Do not retry with same permissions; handle missing access |
| Valid token, out-of-scope resource | Reject per resource disclosure policy | Display appropriate result, do not escalate privileges |
| Required verification infrastructure failing | Service error reflecting actual state | Bounded retry based on operation type |

Do not turn all errors into `403`, as clients will not be able to distinguish missing authentication from insufficient permissions. Nor should signing key details, raw tokens, or internal account state be returned to untrusted callers.

A high-level bearer challenge response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Cache-Control: no-store
```

Detailed diagnostic messages for operators belong in controlled logs correlated with a request ID instead of leaking sensitive details in responses.

## 11. End-to-End Verification Scenarios

A single successful API call proves only the happy path. You must also test "almost right" tokens that must be rejected.

| Test input | Expected observed outcome |
| --- | --- |
| Access token with right issuer, audience, and permissions | Succeeds within authorized resource scope |
| ID token from the same login | Rejected as an assertion not matching the API contract |
| Access token with valid signature but different audience | Rejected |
| Token from a realm not on the trusted list | Rejected |
| JWT with modified payload or signature | Rejected |
| Token expired beyond allowed clock skew | Rejected |
| Valid token missing required scope or role | Rejected due to insufficient permissions |
| Valid token from tenant A accessing tenant B's data | Rejected per resource policy |
| Repeated unknown `kid` values | Rejected without causing unbounded JWKS reloads |
| Normal signing key rotation | New tokens accepted after key update; old tokens per validity policy |
| Keycloak unavailable while API has valid cached keys | Behavior matching committed local verification model |
| Introspection failure or timeout | Never accept token simply because check could not complete |

For each case, record HTTP status, latency, number of calls to Keycloak, and non-token trace identifiers. These checks help separate token-issuance configuration bugs from verification bugs and business authorization bugs.

## 12. Reading an API Request Along the Decision Chain

When analyzing a rejected request, determine in order:

1. Which flow did the client use to obtain an access token, and for which subject?
2. Which realm actually issued the token, for which audience, and with what permissions?
3. Which issuer and keys does the API trust, or which introspection endpoint does it call?
4. Did the token fail credential verification, expiration, audience, or permissions?
5. If the token is valid, which policy governs access to the specific resource?
6. Do refresh, logout, and cache behaviors align with permission revocation requirements?

This chain connects Keycloak configuration with API behavior: issuing the right token, delivering it to the right target, verifying the right constraints, and enforcing permissions on the right resources. Every step must be explicit so successful login leads to controlled access across the entire system.
