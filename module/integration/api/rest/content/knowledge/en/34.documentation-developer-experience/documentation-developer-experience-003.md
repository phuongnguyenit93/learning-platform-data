# Describing Authentication, Authorization, and Test Environments

A partner reads the **POST /v1/orders** documentation, obtains an access token, and sends schema-valid JSON, yet the API returns **403 Forbidden**. The partner does not know whether the token lacks a scope, the account does not belong to the tenant, or the order is in a state that forbids modification. When retrying on the sandbox, the production token is rejected; when integration finally succeeds, the request accidentally hits the real payment service. This is a **developer experience** and unclear **security contract** failure, not merely an authentication error.

This lesson belongs to the **Documentation and Developer Experience** chapter of the **INTEGRATION_API_REST** module. We build documentation that enables developers to **authenticate themselves, understand permission boundaries, use the sandbox, and test the HTTP contract** before release. Examples are based on REST resources/URIs/methods/statuses, OpenAPI 3.1, OAuth2/OIDC, Java/Spring Security, error handling, idempotency, and integration testing.

## 1. Goals and Standards of Executable Documentation

After this lesson, you can:

1. Distinguish **authentication (AuthN)**, **authorization (AuthZ)**, **OAuth2 scopes**, **roles**, per-**resource** permissions, and **tenant isolation**.
2. Clearly describe **credential types, where to obtain tokens, issuer, audience, expiry, scopes, and HTTP transmission rules** for each client type.
3. Express security policies in **OpenAPI securitySchemes/security** along with business rules that schemas alone cannot capture.
4. Document **401, 403, 404, 429, WWW-Authenticate, and Problem Details**, with reproducible examples.
5. Build a **sandbox isolated from production** in terms of identity, data, side effects, quotas, and test account lifecycle.
6. Create an **HTTP/curl quickstart** and **Spring Security** examples consistent with the published contract.
7. Design tests that guard synchronization across **docs – OpenAPI – gateway – backend – sandbox**, including authorization and error flows.

Complete API documentation must answer six questions before the first request:

| Question from the integrator | Documentation must include |
|---|---|
| Where do I send requests? | Per-environment base URLs, TLS, version/path, and availability status |
| Who am I? | Client type, identity/credential provisioning process, token subject |
| How do I get a token? | Proper OAuth2/OIDC flow, issuer/authorization/token endpoints, PKCE when applicable |
| What can this token do? | Scopes, tenant/resource ownership, state and policy constraints |
| What happens on failure? | Statuses, stable error codes, challenges, retries, correlation IDs, and remediation |
| How do I test safely? | Sandbox, test data, mocked side effects, quotas, resets, idempotency, and limits |

**Documentation is part of the API contract.** If code returns 404 to hide another tenant's resource while docs promise 403, or the gateway requires scope **orders:write** while OpenAPI lists **orders:create**, learners cannot write reliable integration tests and technical support cannot triage failures.

## 2. Authentication and Authorization Are Not Synonymous

**Authentication** verifies the identity of the caller and credential. **Authorization** decides whether the current action is allowed on a **specific resource**, given context such as tenant, owner, state, time, and policy. A token with a **valid signature that has not expired** may still lack permission to modify someone else's order.

~~~mermaid
flowchart TD
    C["Developer / client application"] --> I["OAuth2/OIDC identity provider"]
    I -->|Access token| C
    C -->|HTTPS + Authorization Bearer| G["API gateway"]
    G -->|Validate token / coarse scope| A["Orders API / Spring Security"]
    A -->|Tenant, owner, state, policy| D["Domain / database"]
    D -->|Authorized result| R["HTTP response"]
    D -->|Reject safely| E["401 / 403 / 404 / 409"]
~~~

**Not every client uses the same flow:**

| Client/use case | Typically suitable model | What needs explanation |
|---|---|---|
| Interactive web app with users | **Authorization Code + PKCE** with OAuth2/OIDC, or **BFF + cookie session** | Redirect URIs, PKCE, session/CSRF, and logout |
| Mobile/native | Authorization Code + PKCE via system browser | Do not embed client secrets in distributed applications |
| Backend-to-backend with no user | **Client Credentials** with service principal | Granted permissions per service; **does not impersonate a user** |
| External system sending webhooks | Webhook signatures/mTLS or dedicated service-to-service mechanism | Signature verification, replay window, tenant mapping |
| Public API reading public resources | May not require credentials | Rate/abuse controls and public data boundaries |

**OAuth2** is an authorization/access-token issuance framework. When standard verification of a logged-in user's identity is needed, use **OpenID Connect (OIDC)** on top of OAuth2. **An ID token does not replace an access token** sent to a resource server. Client credentials do not prove a specific end user stands behind the request; APIs requiring user consent/ownership must not accept a service token as a user token without an explicit delegation policy.

### 2.1. An Access Token Is a Bearer Credential

Example API requiring an access token in the header:

~~~http
GET /v1/orders/57337722-1111-4444-8888-999999999999 HTTP/1.1
Host: sandbox-api.example.test
Authorization: Bearer <sandbox-access-token>
Accept: application/json
~~~

**Never place access tokens in query strings**, URLs, logs, screenshots, or source code committed to Git. Enforce **HTTPS**, protected credential storage, and least-privilege grants. Refresh tokens, if issued by the provider, have their own lifetime and rotation/revocation policies; do not assume every client receives a refresh token or can use one indefinitely.

For **JWTs**, the resource server must verify **signature, issuer (iss), audience (aud), exp/nbf timestamps, trusted algorithms/keys, and scopes/authorities**. **Decoding a JWT payload is just reading JSON, not verifying its signature.** For **opaque tokens**, the API/gateway typically uses introspection over a trusted channel or a verification mechanism provided by the issuer; clients must not rely on decoding tokens to decide permissions. A token whose audience is Service A is not automatically valid for the Orders API.

### 2.2. Scopes, Roles, and Resource Permissions

**Scopes** describe the level of delegated authorization granted to a token, such as **orders:read, orders:write, reports:export**; **roles** are internal permission groups like **viewer, operator, admin**, usually bound to an organization/tenant. They are not automatically identical. In documentation, specify which scope allows calling a route as well as **additional domain conditions**.

| Action | Minimum scope | Domain rules to enforce |
|---|---|---|
| GET /v1/orders | orders:read | List only orders within the tenant and assigned scope |
| GET /v1/orders/{id} | orders:read | Tenant + owner or delegated read permission |
| POST /v1/orders | orders:write | Cart belongs to principal/tenant, is eligible, and not yet checked out |
| PATCH /v1/orders/{id} | orders:write | Tenant/owner, state allows modification, If-Match/version |
| POST /v1/reports | reports:export | Tenant has entitlement, quota, and data limits |

**BOLA/IDOR:** an API returning 200 when a caller knows another tenant's resource UUID is an authorization bug, even if the token is valid and holds **orders:read**. In documentation, do not just write "requires authentication"; distinguish **route-level scopes** from **object-level checks**. Never trust a client-supplied `tenantId`/`actorId` in the body or query instead of the verified principal.

**Business state** is also a condition: a customer authorized to edit orders whose order is already **SHIPPED** may receive **409 Conflict**; if `If-Match` is stale, return **412 Precondition Failed**; these are not automatically 403 errors. Error codes help clients distinguish "need to request permission" from "need to reload state".

### 2.3. 401, 403, and 404 Need Clear Rules

| Scenario | Typically appropriate status | Meaning for the developer |
|---|---|---|
| Missing/invalid/expired bearer token | **401 Unauthorized** | Obtain a valid token; check issuer/audience/time |
| Valid token, missing scope/permission | **403 Forbidden** | Different permissions needed; retrying identically will not succeed |
| Resource does not exist or is not disclosed | **404 Not Found** | Do not confirm the existence of out-of-scope resources |
| Body fails validation | **400 Bad Request** | Fix the request per schema |
| Business state conflict | **409 Conflict** | Reconcile state; do not wastefully request a new token |
| Conditional update If-Match unsatisfied | **412 Precondition Failed** | Read latest representation and resolve conflict |
| Temporary rate limit | **429 Too Many Requests** | Wait per Retry-After and retry budget |
| Temporary dependency/gateway failure | **502/503/504** depending on layer | Backoff, preserve idempotency/check operation before retrying |

**401** per HTTP semantics requires a **WWW-Authenticate** challenge matching the scheme; for OAuth2 Bearer, **RFC 6750** defines values such as **invalid_token** and **insufficient_scope**. **403 is not a prompt to log in again** if the principal is already authenticated, and **404 may be used to conceal forbidden resources** under a consistent policy. APIs should not return lists of other users' scopes or expose sensitive internal policy details.

## 3. Putting Security into OpenAPI 3.1 and Business Prose

OpenAPI describes **credential mechanisms** and **per-operation security requirements**. It **does not execute JWT validation itself** and cannot fully express every owner, tenant, or data-state relationship. Therefore, combine **machine-readable schemas** with developer-facing explanations and permission matrices.

### 3.1. Integrator-Focused OpenAPI Example

This is an illustrative **OpenAPI 3.1.0** excerpt. **example.test** hosts are dummy addresses for presentation, **not callable live environments**. Before publishing, replace them with real provisioned and tested endpoints.

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
  description: >
    APIs for tenant-scoped orders. Use an OAuth2 access token;
    ID tokens are not accepted as API credentials.
servers:
  - url: https://sandbox-api.example.test
    description: Sandbox; test data only
  - url: https://api.example.test
    description: Production; real business effects
components:
  securitySchemes:
    ordersOAuth:
      type: oauth2
      description: >
        Use Authorization Code + PKCE for user-driven clients.
        Use Client Credentials only for permitted service actions.
      flows:
        authorizationCode:
          authorizationUrl: https://sandbox-id.example.test/oauth2/authorize
          tokenUrl: https://sandbox-id.example.test/oauth2/token
          scopes:
            orders:read: Read orders in authorized tenant scope
            orders:write: Create or update permitted orders
        clientCredentials:
          tokenUrl: https://sandbox-id.example.test/oauth2/token
          scopes:
            orders:read: Read orders assigned to service principal
  schemas:
    Problem:
      type: object
      properties:
        type: { type: string, format: uri-reference }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
        code: { type: string }
      required: [type, title, status]
paths:
  /v1/orders:
    get:
      operationId: listOrders
      summary: List authorized orders
      description: >
        Reads only orders visible to the caller's tenant and
        business permissions. Scope alone does not grant access
        to another tenant's resources.
      security:
        - ordersOAuth: [orders:read]
      parameters:
        - in: query
          name: limit
          schema: { type: integer, minimum: 1, maximum: 100, default: 20 }
      responses:
        '200':
          description: Authorized list; obey pagination contract
        '401':
          description: Missing, expired or invalid access token
          headers:
            WWW-Authenticate:
              schema: { type: string }
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/Problem' }
        '403':
          description: Authenticated but not permitted
          content:
            application/problem+json:
              schema: { $ref: '#/components/schemas/Problem' }
    post:
      operationId: createOrder
      summary: Create an order
      description: >
        Requires access to the cart in the caller's tenant.
        A service token cannot impersonate an end user without
        an explicitly supported delegation policy.
      security:
        - ordersOAuth: [orders:write]
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema: { type: string, minLength: 8, maxLength: 128 }
          description: Stable per logical order, scoped to tenant and caller
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                cartId: { type: string, format: uuid }
              required: [cartId]
              additionalProperties: false
      responses:
        '201':
          description: Order committed; Location identifies new resource
          headers:
            Location:
              required: true
              schema: { type: string, format: uri-reference }
        '400':
          description: Invalid request or missing idempotency key
        '401':
          description: Bearer credential is missing or invalid
        '403':
          description: Valid credential but required permission missing
        '409':
          description: Cart conflict or idempotency key reused with new input
        '429':
          description: Request rate limit reached
          headers:
            Retry-After:
              schema: { type: string }
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: Read an order in authorized scope
      security:
        - ordersOAuth: [orders:read]
      parameters:
        - in: path
          name: orderId
          required: true
          schema: { type: string, format: uuid }
      responses:
        '200': { description: Visible order representation }
        '401': { description: Authentication required }
        '403': { description: Missing authorization }
        '404': { description: Not found or not visible }
~~~

**Important limitation of the example:** **authorizationUrl/tokenUrl** currently point to sandbox. In production documentation, provide **the corresponding issuer spec/metadata** or a mechanism to select the right server+security metadata; changing **servers.url** alone in OpenAPI **does not change the token endpoint**. Each environment must use access tokens with that environment's **issuer/audience**; never copy sandbox tokens into production.

When supporting multiple credential types, OpenAPI lets you define additional schemes:

~~~yaml
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
    partnerApiKey:
      type: apiKey
      in: header
      name: X-Partner-Key
~~~

**This is a standalone excerpt**; do not paste it verbatim into a file that already has **components** without merging the structure properly. **bearerFormat: JWT** is a formatting hint, not a directive forcing validators to check signatures or audiences. An **API key**, if supported, must have its own creation/rotation/revocation rules, scope, and storage; do not treat a key as a user or share one across tenants. Never publish schemes not genuinely supported by the backend.

### 3.2. Logic of Security Requirements in OpenAPI

~~~yaml
# At operation level: requires scope orders:read.
security:
  - ordersOAuth: [orders:read]

# Two independent alternatives: credential A OR credential B.
security:
  - ordersOAuth: [orders:read]
  - bearerAuth: []

# Within the same object is an AND condition (if supported by the system).
security:
  - partnerApiKey: []
    ordersOAuth: [orders:read]

# Overrides root security: this operation requires no credentials.
security: []
~~~

**Each array element under `security` is OR; multiple schemes inside one object are AND.** For OAuth2/OpenID Connect, the scope list inside an object describes **scopes required simultaneously** (depending on the actual permission model), so do not list multiple scopes arbitrarily if the backend only requires one. **`security: []`** on an operation **overrides root-level security**, so misuse can expose a sensitive endpoint publicly. Test both the spec and enforcement to avoid mistakes.

### 3.3. What OpenAPI Needs Supplemented in Prose

- **Who gets credentials:** how to register an application, scope approval, client secret rotation, contacts, and validity period.
- **Permission boundaries:** actor and tenant extracted from the verified token, permitted roles, owner/beneficiary, and valid states.
- **Environments:** base URLs, issuer/audience, JWKS/discovery, certificates/TLS, quotas, test accounts, and sandbox data.
- **HTTP errors:** stable Problem Details, 401/403/404 examples, Retry-After, correlation IDs, idempotency on retry.
- **Permission lifecycle:** revoking scopes/tokens, changing roles, locking accounts, and how ongoing queries behave when tenant permissions change.
- **Reliability:** 201/202, Location, asynchronous states, retries, and post-timeout reconciliation.

Read permission via **GET** does not imply update permission via **PATCH**. An SDK auto-generated from OpenAPI can attach the Authorization header properly, but **it cannot infer all row-level access conditions** if the docs only mention `bearerAuth`. Permission docs must contain both **allowed** and **denied** examples.

## 4. Writing Error Responses Clear Enough for Developers to Self-Correct

Example when access token is missing:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://sandbox-api.example.test/problems/unauthorized",
  "title": "Authentication required",
  "status": 401,
  "code": "UNAUTHENTICATED"
}
~~~

Example when token is present but **invalid or expired**:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://sandbox-api.example.test/problems/invalid-token",
  "title": "Invalid access token",
  "status": 401,
  "code": "INVALID_TOKEN"
}
~~~

A valid token missing the required scope may return:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://sandbox-api.example.test/problems/forbidden",
  "title": "Insufficient permission",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE"
}
~~~

The challenges above follow **RFC 6750** examples for bearer tokens; error descriptions should provide **safe** information only, without leaking internals. If a command is rejected due to **BOLA**, documentation may specify **404** to conceal existence, rather than confirming that the order ID is real but belongs to another tenant. Never return **JWTs, sensitive user profiles, policy engine internals, or stack traces** in Problem Details.

**Error code names are a versioned contract:** clients can rely on **code** for stable handling, whereas **detail** is a human-readable message that may be localized and changed. For 429, send `Retry-After` only when a reasonable wait policy exists; for 503, `Retry-After` is a hint during temporary unavailability, not a guarantee that the retry will succeed. Include a request/trace ID generated/controlled at a trusted edge to aid reconciliation; do not use tokens as correlation IDs.

## 5. Designing Test Environments Isolated from Production

A **sandbox** is an environment for integrators to learn, uncover bugs, and test against the contract **without causing real business effects**. It is not production with an extra **test=true** flag in JSON, unless the system has a proven isolation design. A trustworthy sandbox must separate **identity, credentials, data, downstream side effects, quotas, and operational permissions**.

| Characteristic | Sandbox | Internal Staging | Production |
|---|---|---|---|
| Illustrative Base URL | https://sandbox-api.example.test | https://staging-api.example.test | https://api.example.test |
| Identity provider | **Sandbox issuer**, test accounts | Staging issuer/test federation | Production issuer |
| Audience | **orders-api-sandbox** | orders-api-staging | orders-api |
| Credentials | Test client, test scopes, clear TTL | CI/internal credentials | Approved live client credentials |
| Data | Synthetic, resettable/seedable | Internal test data | Real customer data |
| Payment/SMS/email | Stub or test mode **no real dispatch** | Partner integration sandbox | Real side effects |
| Quota | Published test limits | Load-test capacity | Real contract/billing/quotas |
| Stability | Scheduled reset/maintenance | Release-candidate validation | Committed SLO |
| Accessibility | Authorized developers | Internal team/CI | Per production procedures |

**The URLs, issuers, and audiences in the table are illustrative hypotheses.** Published documentation must supply **active** provider parameters so developers do not guess or reuse example endpoints. If a sandbox JWT works in production, the environment boundary is broken; production resource servers must reject tokens with the wrong **iss/aud/key/trust policy**, even when scope names match.

### 5.1. Test Identities and Permissions

Developers need a concrete procedure: register an application, receive a **test client ID**, obtain a **client secret only for confidential clients**, register redirect URIs for user flows, pick test tenants and scopes, and activate/deactivate applications. Do not send client secrets via public email/chat or markdown docs. An OAuth2-capable sandbox should publish:

- **Authorization endpoint, token endpoint, issuer, JWKS/discovery URL**, supported grant types, available scopes, and token lifetimes.
- **PKCE S256** for public clients and user-driven flows; allowlisted redirect URIs tested against the provider's exact URI matching policy.
- Whether **refresh tokens**, refresh token rotation, revocation/introspection, logout, and token reuse detection are supported.
- **Test personas** with distinct permissions: viewer, editor, admin of tenant A; locked/no-scope user; tenant B to test BOLA.
- **Scope approval process**: how to request more permissions, who approves, when tokens reflect updates; changing permissions does not necessarily update an already-issued token.

**Authorization Code + PKCE**: the client generates a high-entropy **code_verifier**, sends **code_challenge** computed as **BASE64URL(SHA256(code_verifier))**, and proves possession of the verifier when exchanging the authorization code for a token. **PKCE does not replace client authentication** for confidential clients; it protects the authorization code. Mobile/SPAs must not embed a shared client secret and call it secure. When using BFF cookies, docs must describe session/CSRF/SameSite/HttpOnly/Secure and keep tokens confined to the backend.

### 5.2. Data, Side Effects, and Reproducible Fixtures

A minimal fixture set might include:

| Test subject | Fixture state | Purpose |
|---|---|---|
| Tenant A, viewer | Has scope orders:read | GET permitted, POST returns 403 |
| Tenant A, editor | Has scope orders:write and valid owner | POST/GET within tenant |
| Tenant B, editor | Valid permissions in tenant B | Test cross-tenant 404/403 |
| Cart A1 | OPEN, belongs to editor A | POST creates order returning 201 |
| Cart A2 | CHECKED_OUT | POST returns 409 |
| Order A3 | SHIPPED, version=4 | PATCH conflicts or precondition fails |
| Test payment | Triggerable success, decline, timeout | Test 202/async reconciliation |

Provide **test data seeding/reset** with access control and idempotency: resetting tenant A must not wipe tenant B's test data or disrupt another team's concurrent run. State clearly whether fixture IDs are stable, data TTL, periodic cleanup schedules, and risks of parallel test runs. For webhooks, docs must cover test event types, delivery/retry, test signing secrets, signature verification, and replay; never send test webhooks to production payment-receiving URLs.

**Do not copy raw production customer data** to make the sandbox "realistic". When realistic data is needed, use evaluated synthetic/anonymized datasets verified against re-identification and restrict access. Test environments must have no silent path to **real payment charges, real email/SMS, real inventory, or real user accounts**. If integrating a payment provider's test mode, explicitly document that only test credentials/methods are accepted and how to verify no real funds move.

### 5.3. Limits and Intentional Faults

Sandboxes generally have lower capacity than production. Publish **RPS/burst, per-test-tenant/client quotas, max payload, pagination limits, timeouts, concurrent job limits, maintenance windows, and reset schedules**. Requests exceeding rate limits return **429** with an accurate `Retry-After`; a sandbox under maintenance should return **503**, not label it as developer abuse.

Allow controlled **fault simulation** such as payment declines, upstream timeouts, or webhook retries via **separately authorized** test fixtures/endpoints. Never put query parameters like **forceSuccess=true** on production endpoints as a way to test failures; never let callers toggle debug flags that expose stack traces or tokens. Sandboxes need log/trace correlation so developers can share a request ID with support without sending secrets.

### 5.4. Managing Multiple Environment Versions

Sandbox may run newer releases ahead of production for compatibility testing, but documentation must state **OpenAPI version, API version, deploy/version notices, breaking-change lists, and deprecation schedules**. Intentional differences belong in a capability matrix, not hidden behind 404 errors. If changing issuer, JWKS/algorithm, OAuth flow, cookies, or scope names, provide a migration guide and run tests before cutover.

## 6. Partner Quickstart: From Credentials to First Request

The goal of the quickstart is for a developer to complete one **happy path and one failure path** in the sandbox without asking support to provision fake data manually. The commands below are **Bash/curl** examples; **example.test** addresses are not reachable without a real sandbox, and environment variables must be supplied by the appropriate credential system.

### Step 1 — Obtain Permissions and Select the Right Environment

Register a **sandbox client**, confirm the flow for your application type, test tenant, granted scopes, and OAuth2 endpoints. Check the **OIDC discovery / issuer metadata** published by the provider; do not guess the token URL from the API base URL. Never disable TLS certificate validation or copy a production client secret into a sandbox shell.

### Step 2 — Obtain an Access Token for a Service Client

The **client_credentials** example grants only **orders:read** per the illustrative OpenAPI. Confidential clients store secrets on the server/in a secure secret manager; the script below avoids printing the token to the terminal:

~~~bash
export SANDBOX_API="https://sandbox-api.example.test"
export SANDBOX_TOKEN_URL="https://sandbox-id.example.test/oauth2/token"

# SANDBOX_CLIENT_ID and SANDBOX_CLIENT_SECRET are issued separately by the test system.
# Never put these two values in Git, shell history, or screenshots.
TOKEN_RESPONSE="$(curl --fail-with-body --silent --show-error \
  --request POST "$SANDBOX_TOKEN_URL" \
  --user "$SANDBOX_CLIENT_ID:$SANDBOX_CLIENT_SECRET" \
  --data-urlencode "grant_type=client_credentials" \
  --data-urlencode "scope=orders:read")"
SANDBOX_ACCESS_TOKEN="$(printf '%s' "$TOKEN_RESPONSE" | jq -r '.access_token')"
unset TOKEN_RESPONSE
~~~

The example assumes **curl/jq** are installed and the issuer supports HTTP Basic client authentication for confidential clients. In practice, follow the client authentication mechanism published by the provider; **never** use `client_credentials` in browser/mobile apps that would embed secrets. Tokens in process memory and shell environments remain secrets: do not enable shell tracing `set -x`, do not paste full commands containing secrets into tickets/chats, keep session lifetimes short, and unset variables after testing.

### Step 3 — Call GET with the Issued Token

~~~bash
curl --include --silent --show-error \
  -H "Authorization: Bearer $SANDBOX_ACCESS_TOKEN" \
  -H "Accept: application/json" \
  "$SANDBOX_API/v1/orders?limit=20"
~~~

Expect **200 OK** with orders the **service principal** is genuinely authorized to read, or **403** if scopes/entitlements are missing. **Do not assume `client_credentials` represents an end user** or guarantees listing every endpoint/order across all tenants. On expiration, obtain a new token using a supported grant; on wrong audience/issuer, request a token from the right issuer/environment rather than manually editing the JWT.

### Step 4 — Create an Order with a User-Driven Token

Because the OpenAPI example grants **orders:write** only to the Authorization Code flow, first sign in as an **editor test persona** via **Authorization Code + PKCE** per issuer instructions, then use the **access token targeted at the Orders API**. Do not use an ID token. The order creation request requires a stable **Idempotency-Key** across retries:

~~~bash
export SANDBOX_CART_ID="11111111-2222-4333-8444-555555555555"
export IDEM_KEY="sandbox-order-5eb24ca7-c2e4-4bd1"

curl --include --silent --show-error \
  -X POST "$SANDBOX_API/v1/orders" \
  -H "Authorization: Bearer $SANDBOX_USER_ACCESS_TOKEN" \
  -H "Idempotency-Key: $IDEM_KEY" \
  -H "Content-Type: application/json" \
  --data "{\"cartId\":\"$SANDBOX_CART_ID\"}"
~~~

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/57337722-1111-4444-8888-999999999999
Cache-Control: no-store
Content-Type: application/json

{"id":"57337722-1111-4444-8888-999999999999","status":"PENDING"}
~~~

**Return 201 only after commit** once the order resource has been created. For processing that has only been durably accepted, return **202 Accepted** with an operation/job URI and polling instructions; 202 does not promise payment succeeded. If a request times out after server commit, the client retries **with the same key and payload**, without generating a new key or charging twice. To reconcile, GET the Location or operation ID. On idempotency replay, status/headers/body are returned per the published contract without creating a new order.

### Step 5 — Test Failure Paths and Clean Up the Environment

Call POST with a persona holding only **orders:read** to observe **403/INSUFFICIENT_SCOPE**; request an order belonging to another tenant to observe **404/403 information hiding** per policy; test a token from the wrong environment to observe **401/INVALID_TOKEN**. When receiving **429**, slow down and honor `Retry-After`; do not spam to "prove the API is secure". After testing, reset tenant fixtures via the provided mechanism, revoke any exposed test tokens/secrets, and clear shell variables.

**The quickstart checklist passes** when a newcomer can: obtain a token using a valid flow, observe 200 within their tenant, create resources per permissions, understand 401/403/404, handle retries safely, and know where to send a request ID when seeking support.

## 7. Java/Spring Security Must Enforce Exactly What the Documentation Promises

The examples below target **Java 17, Spring Boot 3, Spring Security 6** for a **resource server using OAuth2 Bearer tokens**. The samples illustrate the boundaries to verify: a real project needs Spring Web, Validation, Spring Security, OAuth2 Resource Server, repositories, and consistent CORS/exception responses. Do not treat excerpts as standalone runnable systems.

### 7.1. Route-Level Authentication and Scopes

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class OrdersApiSecurity {
    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http) throws Exception {
        return http.authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                        "/v1/orders", "/v1/orders/*")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.POST, "/v1/orders")
                    .hasAuthority("SCOPE_orders:write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                    oauth2.jwt(Customizer.withDefaults()))
            .sessionManagement(session ->
                    session.sessionCreationPolicy(
                            SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf.disable())
            .build();
    }
}
~~~

Spring Resource Server typically maps OAuth2 JWT **scope** claims to authorities prefixed with **SCOPE_**; check the issuer's actual claims and converter mapping if the issuer uses **scp, roles, or permissions** differently. **Disabling CSRF** in the example **is valid only for strictly bearer-only APIs that never authenticate writes via cookies**. If browser sessions/BFF exist, enable CSRF protection on write routes and configure CORS/cookies separately; never copy this setting blindly to every app.

**anyRequest().denyAll()** is deny-by-default in this example; real applications must intentionally declare other routes, dedicated actuator/probes, and PATCH/DELETE methods if supported. Denying by default is far safer than letting a newly added endpoint become accessible with any arbitrary token.

### 7.2. Pinning Issuer and Audience per Environment

~~~properties
# Illustrative values for the sandbox profile; DO NOT use when running production.
security.jwt.issuer=https://sandbox-id.example.test
security.jwt.audience=orders-api-sandbox
~~~

Example decoder verifying issuer and audience:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtClaimValidator;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
class OrdersJwtDecoderConfig {
    @Bean
    NimbusJwtDecoder jwtDecoder(Environment environment) {
        String issuer =
                environment.getRequiredProperty("security.jwt.issuer");
        String expectedAudience =
                environment.getRequiredProperty("security.jwt.audience");

        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withIssuerLocation(issuer).build();
        OAuth2TokenValidator<Jwt> issuerAndTime =
                JwtValidators.createDefaultWithIssuer(issuer);
        OAuth2TokenValidator<Jwt> audience =
                new JwtClaimValidator<List<String>>(
                        "aud",
                        values -> values != null
                                && values.contains(expectedAudience));
        decoder.setJwtValidator(
                new DelegatingOAuth2TokenValidator<>(
                        issuerAndTime, audience));
        return decoder;
    }
}
~~~

**Note:** the decoder fetches metadata/JWKS from a trusted issuer, so the environment must explicitly configure networking, certificates, caching/rotation, and trust boundaries. JWT validation also requires policies on **accepted algorithms/keys**, scopes, and appropriate nbf/exp/skew; reject tokens using **alg=none** or client-supplied issuer URLs. Sandbox and prod must have **separate configurations**; never enable multiple issuers just for "testing convenience". If the system uses opaque tokens, use proper introspection instead of this decoder.

### 7.3. Service Enforcing Per-Order Authorization

A GET route requiring **orders:read** is necessary but not sufficient. The backend must still restrict by **tenant/owner** and domain policies:

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

record VerifiedActor(UUID tenantId, String subject) {}
record OrderSummary(UUID id, String status) {}

interface VerifiedActorResolver {
    // Accepts only a Jwt already verified by the resource server.
    VerifiedActor fromJwt(Jwt jwt);
}

interface OrderViewRepository {
    // SQL query must filter by tenant + principal or delegated permissions.
    Optional<OrderSummary> findVisible(
            UUID tenantId, String subject, UUID orderId);
}

@RestController
@RequestMapping("/v1/orders")
class OrderReadController {
    private final VerifiedActorResolver actors;
    private final OrderViewRepository orders;

    OrderReadController(
            VerifiedActorResolver actors, OrderViewRepository orders) {
        this.actors = actors;
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    OrderSummary read(@PathVariable UUID orderId,
                      @AuthenticationPrincipal Jwt jwt) {
        VerifiedActor actor = actors.fromJwt(jwt);
        return orders.findVisible(
                    actor.tenantId(), actor.subject(), orderId)
                .orElseThrow(() -> new ResponseStatusException(
                    HttpStatus.NOT_FOUND, "Order not found"));
    }
}
~~~

**VerifiedActorResolver** must look up **tenant membership, principal type, and delegation rights** per the contract, rather than blindly parsing an **X-Tenant-Id** header or trusting self-asserted claims. If a service token does not represent an owner user, the repository needs a dedicated service principal policy; never take a service token's **subject** and assume it is a `userId`. When implementing **tenant administrator** reads of member orders, document and check the role/permission within the tenant rather than dropping the tenant filter from the query.

Returning **404** for invisible orders is an option to avoid disclosing existence; **missing scopes still typically return 403 from the security filter**. Documentation must state this consistently. Statuses **409/412** are for conflict/version errors, and must not be replaced by 403 simply because business rules forbid edits.

### 7.4. Spring and Proxies Must Unify Security Errors

When a gateway also validates JWTs, the backend and gateway must agree on **issuer/audience/scopes**. Avoid situations where the gateway lets a request through only for Spring to return 403 due to a mismatched authority name, or where the gateway returns HTML 401 while Spring returns JSON 401. For public APIs, define an **application/problem+json** schema with stable error codes for errors produced by each layer, while preserving **WWW-Authenticate** on bearer challenges. Never forward tokens to untrusted services, and never use spoofable browser identity headers as internal authentication.

## 8. Testing Docs and Sandbox as a Product

**A green OpenAPI doc does not mean authorization is safe.** Test **schemas, real responses, per-resource permissions, test environments, and side effects**. A minimal test matrix:

| Test | Request/fixture | Expectation |
|---|---|---|
| Missing Authorization | GET order | **401** + appropriate WWW-Authenticate |
| JWT wrong signature/issuer/audience | GET sandbox with token from another issuer | **401**, no data returned |
| Expired/future-nbf JWT | GET with time-invalid token | **401**, not "lenient" in sandbox |
| Valid issuer/aud, missing orders:read | GET order | **403** or insufficient scope challenge |
| Tenant A reads order B | GET orderId B as persona A | **404/403** per policy, no leak of tenant/owner B |
| Viewer persona creates order | POST /v1/orders | **403**, no order created |
| Editor persona creates order A | Valid POST + new key | **201 + Location**, row committed |
| POST times out then retries same key | Two HTTP attempts, same payload | One logical order, no duplicate side effect |
| Same key, different body | Two POSTs with different cartId | Conflict per contract, no overwrite of prior result |
| Checked-out cart | POST with closed cart fixture | **409**, no second order created |
| 429/quota | Exceed published sandbox threshold | **429 + Retry-After**, not disguised as infra error |
| Web browser + cookie route | Preflight/cookie POST in BFF | Proper CORS/CSRF/SameSite |
| Sandbox payment | Trigger success/decline/timeout | **No real charge**, status/webhook per contract |
| Sandbox token in production | Use sandbox JWT on prod boundary test | Rejected **401**; no shared keys/issuers |
| Revoked permissions | Revoke/change role during test | Behavior matches token TTL/permission refresh policy |

For **OpenAPI contract tests**, lint YAML/security scheme structure, verify unique operationIds, response schemas, and defined statuses. With **MockMvc + spring-security-test**, test route filters and domain authz. However, the **`jwt()` test postprocessor builds a mock authentication** and does not verify real signatures, expiry, issuer, or audience; add integration tests against a **test JWKS/IdP**, badly signed tokens, and cross-environment tokens.

### 8.1. MockMvc for Scopes and Resource Permissions

Example test skeleton assuming **OrderReadController**, the JWT security chain above, resolver/repository beans, and a Spring Boot context:

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersAccessContractTest {
    @Autowired MockMvc mvc;
    private static final String URL = "/v1/orders/"
            + "57337722-1111-4444-8888-999999999999";

    @Test
    void missingTokenReturns401() throws Exception {
        mvc.perform(get(URL))
                .andExpect(status().isUnauthorized())
                .andExpect(header().exists("WWW-Authenticate"));
    }

    @Test
    void tokenWithoutReadScopeReturns403() throws Exception {
        mvc.perform(get(URL).with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_orders:write"))))
                .andExpect(status().isForbidden());
    }
}
~~~

The test above **requires the `spring-security-test` dependency and a context implementing the needed beans**; a test JWKS or **test `JwtDecoder` override** may be needed so the context starts without calling a dummy issuer. It does not yet test tenant isolation because the route stops before the service when scopes are missing. Tenant A/B tests must use a **valid `orders:read` token** and try to read order B with a real fixture; verify **no record B appears in the response, logs, or Problem Details**. Test against a **real database or Testcontainers** to catch queries accidentally omitting the tenant filter.

### 8.2. Testing Production vs. Simulated Environment Boundaries

Test issuer/audience separation with test tokens: a validly signed sandbox token **must not** work in production; a token with the right scope but wrong audience must still return **401**. Ensure production never accidentally loads a sandbox issuer profile or disables validation for a demo. For tests going through a gateway/reverse proxy, verify **public HTTPS URLs, CORS, Location, WWW-Authenticate, Retry-After**, not just the controller directly.

A sandbox test returning payment success must simultaneously verify **the payment provider sandbox/test mode**, zero callbacks to production, zero real SMS/emails sent, and tenant-scoped cleanup. Attach a **test run identifier** and store safe results/trace IDs for failure analysis; parallel test runs must not reset each other's fixtures. When a test fails, developers should have enough info to reproduce it without sending access tokens to support.

## 9. Troubleshooting and Documentation Lifecycle

Never end a guide with "if errors occur, contact support". A self-diagnosis table eliminates many back-and-forth exchanges:

| What the developer sees | Check first | Do not do |
|---|---|---|
| **401 invalid_token** | Token still valid? Issuer matches env? aud=Orders API? Valid JWT signature/key? | Disable JWT validation or edit claims manually |
| **403 insufficient_scope** | Was client granted the scope? Does new token contain it? Are there extra domain checks? | Retry repeatedly with the same token |
| **404 even though ID exists** | Different tenant/owner? Resource deleted? Does the API hide existence? | Use an admin token to bypass isolation |
| **POST 409** | Cart already checked out? Reused Idempotency-Key with different payload? | Swap keys carelessly and create duplicates |
| **429** | Quota per tenant/client/route? Retry-After? | Increase parallel retries causing bursts |
| **502/503/504** | Gateway/upstream/status; might operation have committed? | Conclude payment didn't run based on timeout |
| **CORS blocked** | Origin/credentials/preflight/allowlist; browser auth route? | Use wildcard CORS + credentials or disable CSRF |
| Sandbox has no data | Were seeds reset? Correct persona/tenant? Valid cursor/filter? | Copy production data into sandbox |

When filing a support ticket, include **UTC time, environment, route template, HTTP status, code, request/trace ID, suitably masked operation ID, and reproduction steps**. Never send bearer tokens, client secrets, refresh tokens, Authorization/Cookie headers, card data, or full personal payloads. Support needs trace-ID log lookup with appropriate retention/auditing rather than asking developers to disclose secrets.

### 9.1. Keeping OpenAPI, SDK, and Sandbox Synchronized

An API change should follow this flow:

~~~text
Business/security policy change
    -> update OpenAPI + authz prose + examples
    -> validate spec and generated SDK
    -> negative auth and cross-tenant tests
    -> sandbox deploy + executable quickstart
    -> staging contract checks through gateway
    -> version/deprecation notice for production
    -> monitoring and support/runbook updates
~~~

**CI gates** should catch: endpoints missing security requirements, docs claiming public access when the backend requires JWT, renamed scopes, wrong-environment auth endpoints, 401 without challenge, 403/404 responses diverging from policy, and failing curl samples. Distinguish **breaking** changes—removing scopes, changing token audience/issuer, changing tenant visibility, or changing base URLs—from merely adding examples. Never promise the sandbox is "identical to production" if dependencies, quotas, and deploy schedules differ; publish those differences.

Every example should have an **owner, version, expected status, fixture dependency, and instructions to run in sandbox**. SDK examples should handle idempotency, timeouts, retries/backoff, and pagination per contract. For deprecations, provide **dates, migration guides, documentation links, and support windows**, rather than forcing clients to guess from a sudden 404.

## 10. Exercise: Write an Integration Guide for the Orders API

A provider wants to let three client groups call the Orders API: **web BFF**, **mobile app**, and **partner backend**. The `/v1/orders` resource has tenant isolation; GET requires **orders:read**, POST requires **orders:write**, and customers may only modify their own orders before status SHIPPED. Sandbox must allow testing payment success/failure without moving real money. The API uses **Idempotency-Key** for order creation and returns **201 after commit**.

Submit:

1. **Client – flow – credential matrix:** Authorization Code + PKCE, client credentials, and BFF cookie/CSRF; explain why mobile must not contain a client secret.
2. **OpenAPI 3.1:** securitySchemes, security on GET/POST, 201 Location, and 401/403/404/409/429; state tenant permissions that the spec alone cannot express.
3. **Environment table:** separate sandbox/prod base URLs, issuers/audiences, test users, token TTLs, limits, and simulated side effects.
4. **Two HTTP examples:** GET 200 with proper scope, POST 201 with Idempotency-Key; plus one **403 insufficient_scope** and one **404 hiding another tenant's resource**.
5. **5-step quickstart:** register test client, obtain token per flow, call endpoints, handle errors, reset/cleanup.
6. **Java/Spring Security:** route scope checks, JWT issuer/audience, and tenant/owner-scoped queries; state the BFF CSRF policy.
7. **Eight tests:** wrong issuer/audience, missing scope, cross-tenant, POST retry, cart conflict, 429, payment sandbox, and credential leak prevention.

**Verification hints:** simulate personas **viewer A**, **editor A**, **editor B**. Viewer A has a valid token but POST must return 403; editor A getting order B sees nothing of B; sandbox tokens do not work in prod; payment tests produce zero real side effects. POST timeout after commit needs operation reconciliation or retry with the same key, never creating a new order. If Swagger UI has an "Authorize" button, flows and redirect URIs must be properly configured; never invite users to paste a production client secret into a browser.

## 11. Checklist and References

- [ ] Documentation distinguishes **AuthN, AuthZ, OAuth2 scopes, roles, and tenant/owner policies**.
- [ ] Each client knows its **grant type, token endpoint, issuer, audience, expiry, scopes, storage**, and provisioning/revocation flow.
- [ ] OpenAPI operations have accurate **security**; **OR/AND** is understood, and `security: []` is not misused on sensitive endpoints.
- [ ] HTTP **401 + WWW-Authenticate, 403, 404, 409, 412, 429/Retry-After** have examples and stable error codes.
- [ ] Sandbox/prod isolate **issuers, credentials, data, payments/webhooks, quotas, and resets**; no real PII or side effects.
- [ ] Quickstart covers success/failure paths, fixtures, idempotency, and how to get support without sending secrets.
- [ ] Spring Security validates **issuer/audience/scopes**; domain service checks **tenant/owner/state**.
- [ ] CI runs **OpenAPI lint, security contract, JWT integration, BOLA, CORS/CSRF, and sandbox safety tests**.
- [ ] Docs/SDK/spec/version/migration notices are updated together per release, with owner and review date.

References: **OpenAPI Specification 3.1**, https://spec.openapis.org/oas/v3.1.0.html; **OAuth 2.0 Framework RFC 6749**, https://www.rfc-editor.org/rfc/rfc6749.html; **OAuth 2.0 Bearer RFC 6750**, https://www.rfc-editor.org/rfc/rfc6750.html; **PKCE RFC 7636**, https://www.rfc-editor.org/rfc/rfc7636.html; **OAuth 2.0 Authorization Server Metadata RFC 8414**, https://www.rfc-editor.org/rfc/rfc8414.html; **OpenID Connect Core**, https://openid.net/specs/openid-connect-core-1_0.html; **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html; **RFC 9457 Problem Details**, https://www.rfc-editor.org/rfc/rfc9457.html; **Spring Security OAuth2 Resource Server**, https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html; **OWASP API Security Top 10**, https://owasp.org/API-Security/.

**Conclusion:** Useful API documentation does not stop at an **Authorize** button in Swagger. It must connect **client identity → environment-issued token → scopes → resource permissions → HTTP responses → safe testing**. When OpenAPI, Spring Security, gateway, sandbox, and quickstarts describe **the same testable contract**, developers integrate faster without sacrificing tenant isolation, secret safety, or business correctness.
