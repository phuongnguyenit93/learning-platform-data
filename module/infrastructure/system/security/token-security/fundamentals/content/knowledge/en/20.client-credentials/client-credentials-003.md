# Client scope and audience

A background service `invoice-worker` needs to read orders in order to issue invoices. This service has no interactive user on each run: it uses the **OAuth 2.0 Client Credentials grant** to request an access token from the authorization server (AS), then calls the `Orders API`. If the token is only granted **`scope=orders.read`** and **`aud=https://api.example.test/orders`**, the service must not be able to use that token to execute payments at the `Payments API` or approve orders.

What happens if an attacker steals the token? **Audience** restricts which resource servers may accept the token; **scope** restricts which actions may be considered for authorization at that resource server. However, with an unexpired **Bearer access token**, whoever holds the token can still attempt actions **within what was actually granted**. Thus, these two values are **least privilege** layers, not a solution against replay of a stolen token.

This lesson belongs to the **Client credentials** chapter of the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. We will build a service-to-service trust model, distinguish client identity from user identity, understand requested scope versus granted scope, specify audience/resource with RFC 8707 when appropriate, verify JWT or opaque access tokens, implement Spring Security, and test scenarios involving wrong permissions, wrong audience, credential leaks, or revocation.

## 1. What is the Client Credentials grant used for?

The **Client Credentials grant**, defined in RFC 6749 §4.4, allows a **confidential client** authenticated by the AS to receive an access token to access resources under the client's own control, or within an authorization scope pre-arranged with the AS.

Key characteristics:

- The client is typically a **backend service, worker, scheduled job, or integration system** capable of keeping client credentials reasonably secure.
- No authorization endpoint, browser redirect, `response_type=code`, or user consent click is required for **each token request**.
- The client calls the **token endpoint** directly over TLS with `grant_type=client_credentials`.
- The AS authenticates the client via its registered method and decides the **granted scope and resource/audience** per policy.
- The access token is presented by the client to the **resource server (RS)**. The RS must still verify the token and authorize the endpoint/resource.
- Per RFC 6749, **a refresh token should normally not be issued** for the Client Credentials grant; the client can request a new access token directly using its credentials when needed.

**Do not equate service identity with user identity.** `invoice-worker`'s token only represents a client/service per contract, not that every operation was directly authorized by `user-123` in an active login session.

### Examples of systems using client credentials

| Client | Task | Reasonable illustrative scope | Intended resource |
|---|---|---|---|
| `invoice-worker` | Read finalized orders to generate invoices | `orders.read` | Orders API |
| `inventory-sync` | Read inventory changes | `inventory.read` | Inventory API |
| `nightly-reporter` | Read aggregated report data | `reports.read` | Reports API |
| `payment-reconciler` | Reconcile payment status | `payments.reconcile` | Payments API |
| `order-admin-job` | Process privileged business operations | Only required operation scope, with extra policy | Orders API |

The client/scope names here are illustrative application contracts, **not** standardized OAuth names.

## 2. Distinguishing client identity, principal, and resource owner

OAuth 2.0 defines the roles **resource owner**, **client**, **authorization server**, and **resource server**. With Client Credentials:

- **Client** is authenticated by the AS at the token endpoint, e.g., `client_id=invoice-worker`.
- **Resource owner** is not necessarily an interactive end user; access rights may be based on the client's own resources or a pre-arranged authorization agreement.
- **AS** decides whether the client may receive a token for a specific resource and scope.
- **RS** decides whether that token may execute a request against specific data.

```mermaid
sequenceDiagram
    autonumber
    participant C as invoice-worker / Confidential Client
    participant AS as Authorization Server
    participant RS as Orders Resource Server
    participant DB as Orders Data
    C->>AS: POST /token grant_type=client_credentials
    Note over C,AS: Authenticate client + request scope orders.read / resource Orders
    AS->>AS: Check client registration, grant permission, scope, and resource
    AS-->>C: Access token with granted audience/scope
    C->>RS: GET /api/orders/ready-to-invoice + Bearer token
    RS->>RS: Validate token, aud, scope, service policy
    RS->>DB: Query data within allowed boundaries
    DB-->>RS: Order list
    RS-->>C: Result
```

### Are `sub` and `client_id` synonymous?

Do not assume they are always identical:

- `client_id` identifies the OAuth client authorized by the AS; in the RFC 9068 JWT access token profile, this claim has specific semantics.
- `sub` is the subject per the issuer/profile contract. For client credentials, it may represent the **client/service**; some ASs map it to a different identifier.
- Do not take `sub` from a service-to-service token and assume there is a **logged-in end user**.
- If the system has multiple issuers/tenants, principal identification must bind **issuer + client identity + tenant/context** per policy, rather than trusting an arbitrary `sub` string alone.

**Principle:** a service principal permitted to call an API at the service level **does not automatically possess a user's permissions**. If acting on behalf of a user is needed, a delegation mechanism or token exchange supported by the AS must be used by design; never spoof a user ID in a header.

## 3. The Client Credentials token request

A confidential client calls the **token endpoint** directly using `application/x-www-form-urlencoded`. Simplified example:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTH_PLACEHOLDER

grant_type=client_credentials&scope=orders.read
```

The Basic header here is a **placeholder** representing client authentication. In production, the AS may support `client_secret_basic`, `private_key_jwt`, mTLS, or another method per registration and profile. Never pass client secrets in URLs/query strings or log raw `Authorization` headers.

An illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "ACCESS_TOKEN_PLACEHOLDER",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read"
}
```

The access token may be **JWT or opaque**. The response does not necessarily surface `aud` in the outer JSON; audience may be carried inside the JWT or in introspection metadata, depending on the AS–RS contract. **Never infer audience solely from the token endpoint's hostname.**

### Can `scope` be omitted in the request?

Per OAuth 2.0, `scope` in a token request is an optional parameter. When the client does not request a specific scope, the AS may apply a **default scope** or reject per policy. For security:

- Do not design a default of "all client scopes" if the job only needs one permission.
- Test the **actually granted** scope, especially when the client omits `scope`.
- Do not assume scopes listed in client registration are automatically granted to the current token.
- When the returned scope differs from the requested scope, the client must honor the **granted scope** and not ignore the reduction in permissions.

## 4. Scope limits action types, not user roles

In OAuth 2.0, **scope** represents the access scope the AS grants to the access token. The exact meaning of scope strings is system-defined and must be **agreed upon by client–AS–RS**.

Example of an Orders API:

| Scope | Action that may be considered | What is NOT automatically granted |
|---|---|---|
| `orders.read` | Read orders. | Cannot read all tenants, cannot modify state. |
| `orders.create` | Create orders. | Cannot approve or delete orders. |
| `orders.update` | Modify order data per policy. | Cannot bypass ownership/limit rules. |
| `orders.approve` | Evaluate approval operations. | Cannot bypass assignment rules or dual-control checks. |
| `orders.cancel` | Evaluate order cancellation. | Cannot automatically skip order state or tenant rights. |
| `orders.export` | Export data within permitted boundaries. | Does not default to exporting all sensitive information. |

**Scope is not a role:** `orders.approve` is a request regarding token actions; roles such as `FINANCE_OPERATOR` or `ORDER_MANAGER` may exist in another policy layer. Client Credentials does not inherently carry end-user roles. The RS may combine scope with a **service allowlist, verified roles/authorities, tenant, and business policies**.

### Requested scope vs granted scope

A client may request:

```text
scope=orders.read orders.approve
```

But the AS grants only:

```text
scope=orders.read
```

If the client uses the token to call an endpoint requiring `orders.approve`, the RS must deny it. The fact that the client asked for that scope **is not proof of authorization**.

The AS must also reject or downscope when the client requests scopes outside its registered permissions. **Never let clients self-select permissions by appending scope strings to the request**.

## 5. Scope syntax and semantics require exact matching

Per OAuth 2.0, scopes are commonly represented as **space-delimited tokens**, and scope values are case-sensitive.

Example:

```text
orders.read orders.update payments.read
```

At the RS, parse into a **set of values** and check against policy; never use substring matching:

```java
// Unsafe: "orders.read-all" could match "orders.read".
boolean wrong = rawScope.contains("orders.read");

// Correct: authorities/scopes parsed from a verified access token.
boolean hasRequired = grantedScopes.contains("orders.read");
```

Do not assume:

- `orders.*` works as a wildcard unless the system explicitly defines and enforces that semantics.
- `orders.read-all` automatically includes `orders.read`.
- `orders.write` automatically includes `orders.approve`.
- `Orders.Read` equals `orders.read`.
- `payments.charge` works at the Orders API merely because it shares the issuer.

If you want composite scopes or permission mapping, define an **explicit policy at the RS/authorization layer**, rather than relying on similar-looking names.

### AND and OR when a route needs multiple permissions

| Route/operation | Example policy | Interpretation |
|---|---|---|
| GET `/api/orders/{id}` | `orders.read` | Requires read scope. |
| POST `/api/orders/{id}/approve` | `orders.approve` | Requires approve scope. |
| POST `/api/orders/{id}/export` | `orders.read` **AND** `orders.export` | Must possess both scopes. |
| GET `/api/reports/summary` | `reports.read` **OR** policy-defined equivalent permission | One of the policy options suffices. |

**Do not default to combining scopes with OR**. The business route decides whether all or one of the permissions are needed; scope is only a verified input.

## 6. Audience answers "which API is this token for?"

**Audience** identifies the **intended recipient** of a token, typically the `aud` claim in a JWT access token or the corresponding field in introspection. For access tokens, audience usually binds the credential to one or more **resource servers**.

Suppose there are three APIs:

| API | Illustrative resource identifier | Audience checked by the API |
|---|---|---|
| Orders API | `https://api.example.test/orders` | `https://api.example.test/orders` |
| Payments API | `https://api.example.test/payments` | `https://api.example.test/payments` |
| Inventory API | `https://api.example.test/inventory` | `https://api.example.test/inventory` |

The strings above are **illustrative logical/URI identifiers**; real endpoints do not strictly need matching hostnames/paths. The AS and RS must maintain a **consistent contract** for each audience.

A token with:

```json
{
  "iss": "https://id.example.test",
  "aud": "https://api.example.test/orders",
  "scope": "orders.read"
}
```

**Orders API** may proceed to evaluate the request if the token is verified and meets all other conditions. **Payments API** must reject it because the audience does not match, even if the token carries a valid signature from the same AS.

**Merely adding `aud` to a token without the RS checking it provides zero protection.**

### Audience is not identical to client ID

This is a critical distinction:

- `client_id=invoice-worker` identifies **who requested the token**.
- `aud=https://api.example.test/orders` identifies **which resource server is intended to receive the token**.
- `scope=orders.read` identifies **which actions are authorized for consideration**.

A JWT with `aud=invoice-worker` is not automatically valid for the Orders API merely because `invoice-worker` is the client calling the API; semantics must follow the **access-token profile** and AS–RS contract. In OIDC, the `aud` of an **ID token** points to the **client/RP**. An RS must never accept an ID token as an access token.

## 7. RFC 8707: specifying the resource when requesting a client credentials token

**OAuth 2.0 Resource Indicators** (RFC 8707) defines the `resource` parameter so a client can specify the intended resource where the access token will be used.

Example requesting a token for the Orders API:

```http
POST /oauth2/token HTTP/1.1
Host: id.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic CLIENT_AUTH_PLACEHOLDER

grant_type=client_credentials&scope=orders.read&resource=https%3A%2F%2Fapi.example.test%2Forders
```

Key points:

1. **The AS must support resource indicators** for `resource` to be handled per the standard/contract.
2. `resource` is a **requested resource identifier**, not a command forcing the AS to grant whatever audience the client picks.
3. The AS must verify whether the client is permitted to request a token for that resource; otherwise reject or handle per policy.
4. The AS may set the access token's audience based on the resource indicator per its profile; **the RS only trusts the audience actually issued by the AS**.
5. When the client omits `resource`, the AS may apply a registered default resource/audience; overly broad defaults increase the blast radius.
6. A request may contain **multiple resource indicators** if supported by the AS/flow, though issuing multi-audience tokens requires clear policy and risk assessment.

Under RFC 8707, a resource identifier must be an absolute URI without a fragment; never turn user-supplied URLs into resources trusted by the AS without an allowlist.

### Setting audience according to need

A job that only reads the Orders API should receive a **single-audience** token for the Orders API. If the same job needs the Payments API, consider **requesting a separate token** for the Payments resource with exact scopes, rather than issuing one broad-privilege multi-audience token for all APIs.

Never assume that an API gateway sharing a hostname means **every backend behind it shares a single audience**. A gateway may authenticate the incoming call, yet each resource server still needs its own authorization boundary.

## 8. Combining scope and audience into a two-dimensional policy

A service may be allowed to read orders without writing them; another token may query Payments without touching Orders. **Audience and scope are two independent axes**.

| Token | Audience | Scope | GET Orders | Approve Orders | POST Payment |
|---|---|---|---|---|---|
| T1 | Orders API | `orders.read` | May be considered | Missing scope | Wrong audience |
| T2 | Orders API | `orders.read orders.approve` | May be considered | May be considered | Wrong audience |
| T3 | Payments API | `payments.read` | Wrong audience | Wrong audience | Missing payment scope |
| T4 | Payments API | `payments.charge` | Wrong audience | Wrong audience | May be considered |
| T5 | Orders and Payments API | `orders.read payments.charge` | May be considered | Missing scope | May be considered |

**"May be considered"** means it has **only passed the audience/scope check**, not that resource access is already permitted. The RS still verifies issuer, signature/status, expiration, service identity, tenant, data policies, limits, and other business rules.

```mermaid
flowchart TD
    Q[Client credentials access token arrives at Orders API] --> V{Valid credential and token type?}
    V -- No --> D[401: invalid_token]
    V -- Yes --> A{aud contains Orders API?}
    A -- No --> D
    A -- Yes --> S{scope sufficient for action?}
    S -- No --> F[403: insufficient_scope]
    S -- Yes --> C{Service principal permitted for this operation?}
    C -- No --> N[403/404 per policy]
    C -- Yes --> T{Tenant, resource, limits valid?}
    T -- No --> N
    T -- Yes --> P[PERMIT]
```

**A valid signature does not prove the audience/scope is right.** The right scope does not prove the client is permitted to read every tenant's data. And a sufficiently privileged Bearer token can still be used within its bounds by whoever steals it.

## 9. How does the AS decide what permissions to grant a client?

A realistic issuance policy should maintain a **client–grant–resource–scope matrix**:

| Client | Allowed grant | Allowed resource | Max scope | Additional policy |
|---|---|---|---|---|
| `invoice-worker` | `client_credentials` | Orders API | `orders.read` | Only orders "ready for invoice"; assigned tenants. |
| `inventory-sync` | `client_credentials` | Inventory API | `inventory.read` | Read inventory for corresponding business domain. |
| `payment-reconciler` | `client_credentials` | Payments API | `payments.read payments.reconcile` | No `payments.charge`. |
| `reporting-job` | `client_credentials` | Reports API | `reports.read` | Only data approved for reporting export. |

**The token issuance flow should check:**

1. Is the client registered and active?
2. Is the client authentication method valid for the registration?
3. Is the client permitted to use `client_credentials`?
4. Does the requested resource/audience belong to the client's allowed list?
5. Are the requested scopes granted to the client **for that resource**?
6. Do tenant policies, partner agreements, environment, deadlines, and assurance levels allow it?
7. Is the new token bounded to **strictly the granted scope**, no broader than the request/policy?
8. Are token issuance events safely audited without storing raw secrets?

Never build a token-issuing mechanism where "the AS accepts any `scope` and `resource` sent by an authenticated client." **Client authentication only proves who the client is; authorization grant policy decides what the client may do and where**.

### Default scopes are also permissions requiring control

If the client omits scope, the AS should not automatically grant all configured permissions merely as a technical default. Default scopes must be reviewed like any other permission, especially for partner integration clients and lightly monitored batch jobs.

## 10. JWT tokens in Client Credentials: reading claims accurately

A JWT access token under an appropriate profile might carry this illustrative payload:

```json
{
  "iss": "https://id.example.test",
  "sub": "service:invoice-worker",
  "client_id": "invoice-worker",
  "aud": "https://api.example.test/orders",
  "scope": "orders.read",
  "iat": 1795410000,
  "exp": 1795410600,
  "jti": "random-token-reference"
}
```

This is **an example JSON payload only**, not a complete signed JWT. Timestamps illustrate a 600-second duration. Never place real token strings or signing keys in documentation.

### Claims and interpretation limits

| Claim | Usable meaning | What NOT to infer |
|---|---|---|
| `iss` | Issuer that issued the token. | That any HTTPS issuer is trustworthy. |
| `client_id` | OAuth client identified by the AS per profile. | That this client holds every scope on the AS. |
| `sub` | Subject/service principal per AS contract. | That an end user is logged in. |
| `aud` | Intended recipient resource server(s). | That a valid signature allows any API to accept it. |
| `scope` | Granted permission scope. | Access rights to every tenant/record. |
| `exp`, `nbf`, `iat` | Time-validity rules per profile. | That a revoked token is instantly known to the RS. |
| `jti` | Token identifier per profile, useful for correlation/denylist. | That logging raw tokens is safe, or global uniqueness if not guaranteed by issuer. |

RFC 9068 defines a **JWT Profile for OAuth 2.0 Access Tokens**, including specific checks for token type, issuer, audience, and claims. However, not every JWT issued by an AS necessarily follows RFC 9068; the RS must use the profile agreed upon by the AS and RS rather than blindly forcing one schema onto every provider.

**Specifically:** in client credentials, if `sub` is a service identifier, never map it to an end-user name in audits or business authorization. If an API only permits end users on a given route, enforce a policy rejecting service tokens on that route.

## 11. Opaque tokens still require audience and scope

An AS may issue an opaque access token instead of a JWT. The RS should not attempt to Base64-decode or guess permissions from an opaque string; it can use **RFC 7662 Token Introspection** from a trusted AS.

Example introspection response:

```json
{
  "active": true,
  "iss": "https://id.example.test",
  "client_id": "invoice-worker",
  "sub": "service:invoice-worker",
  "aud": "https://api.example.test/orders",
  "scope": "orders.read",
  "exp": 1795410600
}
```

On the RS side:

- Connect to a **trusted configured** introspection endpoint with caller authentication/authorization and TLS.
- Check `active=true` along with claims/metadata mandated by policy.
- Check **audience and scope just as with JWT**, not merely because the AS returned HTTP 200.
- Distinguish service principals from user principals, and check tenant/resource policies.
- Set caching TTL carefully: caching `active=true` can delay revocation enforcement.
- When the AS/introspection fails, do not default to allowing every request; apply fail-closed or validated still-valid cache per policy.

Several fields besides `active` are **optional in RFC 7662**. If required information to verify audience/scope/client is missing, the RS must rely on another trusted mechanism or reject, never treating "missing scope as all scopes."

## 12. What must the resource server verify?

At the Orders API, verification should include these layers:

1. **Token format and type:** accept only access tokens per the AS–RS profile; reject refresh tokens or ID tokens.
2. **Issuer/trust anchor:** issuer is on the allowlist; never fetch JWKS from a URL self-declared in the token/header.
3. **Authenticity:** JWT signature and allowlisted algorithms/keys; or trusted opaque introspection/status.
4. **Lifetime and state:** `exp`, `nbf` if applicable, revocation/denylist when needed.
5. **Audience:** token is intended for the Orders API; **exact** resource identifier match.
6. **Scope:** token possesses required scopes for the operation, matched atomically and case-sensitively.
7. **Client/service policy:** is the client allowed to invoke this operation or is it user-only?
8. **Tenant and object:** do the order and resources belong to a tenant/unit the service is allowed to access?
9. **Quotas/rate limits and business conditions:** do not derive permissions purely from the token.
10. **Audit:** log issuer/client, action, resource, and decision without exposing raw tokens.

Never use rules like:

```java
// Dangerous: skips checking aud, scope, and policy.
if (jwtSignatureValid) {
    allowEverything();
}
```

A JWT signature only proves the token was not tampered with and was signed by the corresponding key; **it does not prove the token is meant for this API or carries sufficient permissions**.

## 13. Spring Security 6.x: OAuth client using Client Credentials

A Spring Boot backend can configure an OAuth2 Client registration for service-to-service calls:

```yaml
spring:
  security:
    oauth2:
      client:
        registration:
          invoice-worker:
            provider: internal-idp
            client-id: "INVOICE_WORKER_CLIENT_ID"
            client-secret: "CLIENT_SECRET_FROM_SECRET_STORE"
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope: orders.read
        provider:
          internal-idp:
            issuer-uri: "https://id.example.test"
```

The values `INVOICE_WORKER_CLIENT_ID`/`CLIENT_SECRET_FROM_SECRET_STORE` are **placeholders**, not real secrets. In production, retrieve secrets from environment variables/secret managers under proper governance; never commit them to git, container images, or public config files.

**Important:** configuring `scope: orders.read` does not mean the Spring OAuth2 Client automatically sends **`resource=https://api.example.test/orders`** per RFC 8707. This requires AS support and dedicated configuration/contract for resource indicators or audience mapping per client. Never assume audience merely from registering a scope.

### Using `OAuth2AuthorizedClientManager` for service jobs

In a servlet/backend service not tied to an HTTP user request, a common pattern is:

```java
@Configuration
public class ServiceTokenClientConfig {

    @Bean
    OAuth2AuthorizedClientManager serviceAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClients) {

        OAuth2AuthorizedClientProvider provider =
                OAuth2AuthorizedClientProviderBuilder.builder()
                    .clientCredentials()
                    .build();

        AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
                new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                    registrations, authorizedClients);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
```

This is an illustrative Spring Security 6.x configuration, omitting `import` statements and persistence setup. It enables the manager to use the Client Credentials provider; **it does not automatically solve** audience scoping, client secret protection, cross-node cache synchronization, mTLS/`private_key_jwt`, backoff, auditing, or handling token endpoint outages.

Pattern for using a service principal to request an access token:

```java
@Service
public class InvoiceOrdersClient {

    private final OAuth2AuthorizedClientManager manager;
    private final RestClient restClient = RestClient.create();

    public InvoiceOrdersClient(
            OAuth2AuthorizedClientManager manager) {
        this.manager = manager;
    }

    public String loadReadyOrders() {
        OAuth2AuthorizeRequest request =
                OAuth2AuthorizeRequest
                    .withClientRegistrationId("invoice-worker")
                    .principal("invoice-worker-service")
                    .build();

        OAuth2AuthorizedClient authorized = manager.authorize(request);
        if (authorized == null || authorized.getAccessToken() == null) {
            throw new IllegalStateException("Access token unavailable");
        }

        String accessToken = authorized.getAccessToken().getTokenValue();

        return restClient.get()
                .uri("https://api.example.test/orders/ready-to-invoice")
                .headers(h -> h.setBearerAuth(accessToken))
                .retrieve()
                .body(String.class);
    }
}
```

The example uses Spring Framework 6.1+ `RestClient` and assumes a `String` response; it is not a full production client. Real applications require endpoint URLs from trusted configuration, TLS, timeouts/retries/circuit breakers, no header/token logging, caching/isolation by client+principal, 401/403 handling, and business data authorization. The manager can reuse the authorized client depending on the configured store. In multi-node systems, evaluate token caching, race conditions, and storage permissions.

**Never use a fake user principal** in `OAuth2AuthorizeRequest` to imply the token carries user permissions. The principal string here serves as the key managing the authorized client within the OAuth2 Client machinery; the grant remains **client credentials**.

## 14. Spring Security 6.x: RS checking audience and scope

An Orders API accepting JWT access tokens must validate audience **in addition to issuer and signature**. Example policy requiring `aud=https://api.example.test/orders`:

```java
@Configuration
@EnableMethodSecurity
public class OrdersApiSecurity {

    @Bean
    JwtDecoder jwtDecoder() {
        String issuer = "https://id.example.test";
        String expectedAudience = "https://api.example.test/orders";

        NimbusJwtDecoder decoder =
                NimbusJwtDecoder.withIssuerLocation(issuer).build();

        OAuth2TokenValidator<Jwt> standard =
                JwtValidators.createDefaultWithIssuer(issuer);

        OAuth2TokenValidator<Jwt> audience = token -> {
            boolean matches = token.getAudience() != null
                    && token.getAudience().contains(expectedAudience);

            return matches
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token", "Audience mismatch", null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                standard, audience));

        return decoder;
    }

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/*/approve")
                .hasAuthority("SCOPE_orders.approve")
            .anyRequest().denyAll());

        http.oauth2ResourceServer(rs ->
            rs.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
```

**Note on route matcher ordering:** above, `GET /api/orders/**` and `POST /api/orders/*/approve` use different HTTP methods and do not overlap. With multiple routes sharing the same method, declare matchers from most specific to most general; avoid a broad matcher opening more access than intended. `anyRequest().denyAll()` helps block routes without declared policies.

This is an **illustrative pattern**, not a full production policy. You must validate access-token type/profile (e.g., RFC 9068 when applicable), signing algorithms, JWKS, clock skew, service-principal policy, multi-issuer, tenant, and object authorization. For opaque tokens, configure `OpaqueTokenIntrospector` and check audience from trusted metadata; `active=true` with default scope mapping **does not automatically prove the audience matches**.

### Spring scope mapping

Spring Security typically converts `scope`/`scp` from a verified access token into `GrantedAuthority` values like:

```text
scope claim: "orders.read orders.approve"

authorities:
  SCOPE_orders.read
  SCOPE_orders.approve
```

The `SCOPE_` prefix is a framework convention, **not a prefix the AS must embed in the access token**. An AS using a custom schema must be mapped properly via a converter and tested against real tokens.

## 15. Scope and audience are still not enough: service-level authorization

Suppose a token has the Orders API audience and `orders.read` scope, yet the service is only permitted to read orders for `tenant-a`. If the API trusts an arbitrary query parameter:

```http
GET /api/orders?tenant=tenant-b HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_PLACEHOLDER
```

and returns `tenant-b` data, the API suffers from **Broken Object Level Authorization (BOLA)/tenant isolation failure**. Scope authorizes the *action type*, not *all permitted records*.

A sound design should apply:

- Map **issuer + client identity** to an internal service principal.
- Check whether the principal is in the **allowlist/policy** for the called operation.
- Resolve **tenant or organization** from a verified source; never trust a caller-supplied `X-Tenant-Id` header.
- Automatically filter data at the repository/service layer by permitted tenant/partner scope.
- Verify object relationships and business conditions (status, limits, time).
- Apply **least privilege** to service accounts; never default to a global admin account for all jobs.
- For multi-tenant systems, choose **per-tenant clients** or bind tenants in tokens/server-side policy per your threat model.

Service pseudocode example:

```java
public List<Order> readReadyOrders(
        VerifiedServicePrincipal principal) {

    requireScope(principal, "orders.read");
    requireClientAllowed(principal.issuer(), principal.clientId());
    Set<String> permittedTenants = servicePolicy.tenantsFor(principal);

    return orderRepository.findReadyForInvoicing(permittedTenants);
}
```

These classes/functions **are system pseudocode**, not built-in Spring APIs. Key idea: the tenant list comes from **trusted policy**, not a query parameter sent by the service itself.

## 16. When one service calls multiple APIs: do not forward across wrong audiences

Suppose `invoice-worker` needs to:

1. Read Orders API with `orders.read`.
2. Write reconciliation results to Payments API with `payments.reconcile`.

Sound design:

```mermaid
flowchart LR
    W[invoice-worker] -->|Client Credentials: resource Orders, scope orders.read| AS[Authorization Server]
    AS -->|AT-Orders aud Orders| W
    W -->|Bearer AT-Orders| O[Orders API]
    W -->|Client Credentials: resource Payments, scope payments.reconcile| AS
    AS -->|AT-Payments aud Payments| W
    W -->|Bearer AT-Payments| P[Payments API]
```

Avoid obtaining **AT-Orders** and forwarding it to the Payments API just to "save a second token request." The Payments API must reject it due to the wrong `aud`.

### Multi-audience tokens

A JWT may have multiple audiences:

```json
{
  "aud": [
    "https://api.example.test/orders",
    "https://api.example.test/payments"
  ],
  "scope": "orders.read payments.reconcile"
}
```

This does not mean multi-audience tokens are always invalid. If AS/RS policies accept them, each API may evaluate the token against its own audience. However, **one leaked token can then be used across multiple APIs**, so blast radius must be assessed. When there is no clear need, **per-resource tokens** usually isolate permissions and simplify revocation.

For a service **A calling B on behalf of a user**, that is no longer simply "forwarding a Client Credentials token." It may require **OAuth 2.0 Token Exchange** (RFC 8693) or another grant/delegation supported by the AS to preserve user delegation and target audience boundaries.

## 17. Access token vs refresh token in Client Credentials

Client Credentials typically uses client authentication directly to request a new access token when needed:

```text
Client holds registered credential (secret/key/certificate)
   -> POST token endpoint with grant_type=client_credentials
   -> receives short-lived access token
   -> calls API
   -> token nears expiration
   -> calls token endpoint again using client credential
```

**Per RFC 6749 §4.4.3, a refresh token SHOULD NOT be included in a Client Credentials response.** This is a standard recommendation, not a mathematical assertion that no AS can ever issue one in any extension. Do not assume a client credentials token response contains a refresh token, and never embed a user's refresh token into a service job.

Three distinct credentials:

| Credential | Recipient | Protection |
|---|---|---|
| **Client secret/private key/certificate** | AS token endpoint during client authentication. | KMS/secret manager/HSM or appropriate store, rotation, access control, never embed in public clients. |
| **Access token** | Resource server with matching audience. | HTTPS, short TTL, narrow scope/aud, no logging, sender constraint when needed. |
| **Refresh token** (if system uses it in another flow) | AS token endpoint. | Rotation/sender constraint, grant binding, revocation, secure storage. |

**Protecting the client credential is even more critical than protecting a single access token.** If an attacker steals the client secret or private key and can authenticate as the client, they can continually request new access tokens with the client's permissions until the credential is revoked/rotated or AS policy blocks it.

## 18. Client authentication methods and token theft

Client Credentials relies on the AS authenticating the client using a registered mechanism. Options include:

| Method | How the client proves identity | Pros / limitations |
|---|---|---|
| `client_secret_basic` | Sends client ID/secret in HTTP Basic over TLS. | Easy integration; symmetric secret can be copied, requires vault and rotation. |
| `client_secret_post` | Sends secret in form body per AS contract. | May increase body logging risk; requires redaction and TLS. |
| `private_key_jwt` | Client signs a JWT client assertion with trusted private key. | Avoids transmitting symmetric secret; requires key management, replay prevention, assertion `aud`/`exp`. |
| **mTLS client authentication** | Client proves possession of certificate private key over TLS. | Strong protection in PKI-managed infrastructure, but requires proper proxy/cert lifecycle. |

**A client assertion used to authenticate a client at the token endpoint differs from a JWT access token sent to an API.** `aud` on an assertion typically targets the token endpoint/AS per profile; `aud` on an access token targets the resource server. Never use an access token as a client assertion or vice versa.

Baseline practices:

- Each service has its **own client identity**; avoid sharing an organization-wide secret.
- Store secrets in a **secret manager**, restrict reads by workload identity, and keep them out of repos/docker images/logs.
- Rotate credentials systematically, optionally supporting a short controlled overlap for zero-downtime deployment.
- For private keys, protect signing operations, restrict algorithms, and prevent assertion replay per profile requirements.
- Enforce token issuance rate/quotas and monitor anomalies by client ID.
- When a credential leaks, revoke/rotate the credential and evaluate issued access tokens, rather than merely clearing the client cache.

## 19. Scope/audience reduce damage but do not prevent Bearer replay

Suppose an attacker steals:

```text
AT-1: aud = Orders API
      scope = orders.read
      expires_in ≈ 10 minutes
```

If the RS checks properly:

- `Payments API` rejects AT-1 due to **wrong audience**.
- `POST /api/orders/42/approve` rejects due to **missing `orders.approve`**.
- `GET /api/orders/42` **can still succeed** if the service principal is allowed to read that order.

Therefore, restricting audience/scope is a way to **shrink the blast radius**, not a mechanism to distinguish a legitimate token presenter from an attacker holding a stolen Bearer token copy.

Additional controls:

1. **HTTPS/TLS** between client–AS and client–RS; verify server certificates.
2. **Short-lived access tokens**, least privilege, avoiding overly broad multi-audience issuance.
3. **Confidential token storage**, never writing raw tokens to logs, traces, error reports, URLs, or support tickets.
4. **Sender-constrained access tokens** such as mTLS certificate-bound tokens (RFC 8705) or DPoP (RFC 9449) when AS/RS/client support the proper profile.
5. **Revocation/denylist/introspection** based on risk; note that self-contained JWTs live until `exp` without a revocation channel.
6. **Audit/rate limiting/alerting** by client, issuer, audience, operation, and tenant.
7. **Credential rotation and blast-radius review** if client secret/private key is compromised.

Sender-constrained tokens also have limits: if an attacker obtains both the token and the bound private key, or controls the client runtime, abuse remains possible. DPoP/mTLS do not replace audience, scope, or object permission checks.

## 20. 401 and 403 when an API receives a client credentials access token

| Scenario | Typical result | Why |
|---|---|---|
| No access token sent to protected API | `401 Unauthorized` | Missing credential. |
| Token invalid signature, issuer, type, audience, or expired | `401 Unauthorized` | Token invalid for this RS. |
| Opaque introspection returns `active=false` | `401 Unauthorized` | Token no longer recognized by AS. |
| Token valid but missing `orders.read` | `403 Forbidden` | Credential present but insufficient scope. |
| Token has enough scope but service cannot access tenant | `403` or `404` | Resource/tenant policy denies. |
| Token has enough scope but operation is user-only | `403 Forbidden` | Service client fails principal-type policy. |

Per RFC 6750, the RS can return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

or when the token is valid but lacks permission:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.approve"
```

When **no token is present**, the challenge usually does not need `invalid_token`. Never return raw tokens, client secrets, or sensitive claims in error bodies/logs for debugging.

**The token endpoint has different error codes than resource APIs:** failed client authentication may return `invalid_client`; invalid grant/scope/resource may yield `unauthorized_client`, `invalid_scope`, `invalid_target` (under RFC 8707), or other contextual errors. Do not treat every token endpoint error as an API HTTP `401 invalid_token`.

## 21. Common implementation errors

| Mistake | Consequence | Right approach |
|---|---|---|
| Using `client_credentials` to fake user login. | Corrupted audit/user authorization, user data leak. | Treat client as service principal; use user delegation when needed. |
| Granting `scope=admin` by default to all services. | Leaked token has overly broad powers. | Granular scopes per operation and client policy. |
| AS issues every scope requested by client after auth. | Compromised client can request extra permissions. | Grant/resource/scope matrix on AS. |
| Skipping audience check at RS. | Token from another API accepted cross-service. | Exact audience validation. |
| Using `client_id` instead of `aud` to select RS. | Confuses token requester with token recipient. | Distinguish client ID and resource identifier. |
| Substring scope check `contains("orders.read")`. | Easily misaccepts `orders.read-all`. | Parse set and match atomically. |
| Checking only scope, skipping tenant/owner. | BOLA or cross-tenant data leak. | Business authorization in service/repository. |
| Allowing any request with a valid JWT signature. | Skips issuer/type/time/aud/scope. | Full access-token profile validation. |
| Opaque `active=true` accepted regardless of audience. | Accepts tokens intended for other APIs. | Validate introspection metadata and authorization. |
| Forwarding Orders token to Payments API. | Wrong audience, increases token exposure. | Request an appropriate token for Payments. |
| Using one multi-audience token for every service. | Single leak affects multiple resource servers. | Narrow per-resource tokens when feasible. |
| Storing client secret in source repo or image. | Attacker with secret can mint new tokens. | Secret manager and credential rotation. |
| Embedding client secret in SPA/mobile and calling it confidential. | Secret can be extracted. | Client credentials only for workloads able to protect credentials. |
| Assuming refresh token is always in the response. | Non-standard client token lifecycle. | Client credentials normally requests new AT via client auth. |
| Ignoring cache/clock skew/revocation. | Token accepted after being revoked. | TTL, revocation policy, and cache invalidation when needed. |
| Logging `Authorization` or client assertion. | Credential leak and replay. | Redact, use safe trace/token references. |
| Granting sensitive scopes without business checks. | Privilege escalation despite valid scope. | Limits, separation of duties, approvals, and audit policies. |

## 22. Client scope and audience test matrix

Assume a trusted AS with issuer `https://id.example.test`, `invoice-worker` is only allowed `orders.read` for `https://api.example.test/orders`, access token lifetime is 10 minutes; Orders API checks audience, scope, and tenant.

| ID | Scenario | Expected result |
|---|---|---|
| CC01 | Valid client authenticates, requests `client_credentials` with `orders.read` and Orders resource. | AS issues token if policy allows. |
| CC02 | Wrong client secret or locked client. | AS rejects client authentication. |
| CC03 | Public client without Client Credentials permission calls token endpoint. | AS rejects per client/grant policy. |
| CC04 | `invoice-worker` requests unpermitted `orders.approve`. | AS rejects or refuses to grant beyond policy. |
| CC05 | Client requests `payments.charge` for Payments API outside resource allowlist. | AS rejects or handles per policy, does not self-grant. |
| CC06 | Client omits `scope`. | Applies reviewed default or rejects, never defaults to full privilege. |
| CC07 | AS grants narrower scope than requested. | Client/RS uses only the granted scope. |
| CC08 | Token `aud=Orders` calls Orders GET with `orders.read`. | Permitted if remaining policies pass. |
| CC09 | Token `aud=Orders` sent to Payments API. | Payments rejects due to wrong audience. |
| CC10 | Token `aud=Payments` sent to Orders API despite valid signature. | Orders rejects. |
| CC11 | Token has right audience but lacks `orders.approve`. | Approve endpoint rejects with `403`. |
| CC12 | Token has `orders.read-all`, route requires `orders.read`. | Rejected unless explicit mapping exists. |
| CC13 | Token has `Orders.Read` instead of `orders.read`. | Not treated as equivalent. |
| CC14 | JWT has right audience but invalid signature. | RS rejects. |
| CC15 | JWT has valid signature but issuer not on allowlist. | RS rejects. |
| CC16 | Token expired or `nbf` in the future. | RS rejects per time policy. |
| CC17 | OIDC ID token sent in place of access token. | RS rejects wrong token type/audience. |
| CC18 | Refresh token sent to business API. | RS rejects wrong token purpose. |
| CC19 | Opaque introspection `active=true` with different audience. | RS rejects. |
| CC20 | Opaque introspection `active=false`. | RS rejects. |
| CC21 | AS/introspection unavailable and no valid cache exists. | RS does not automatically `PERMIT`. |
| CC22 | Token has right scope but client lacks service-level policy. | RS rejects. |
| CC23 | Token has `orders.read` but queries another tenant. | RS rejects by tenant/owner. |
| CC24 | Client credentials token calls route reserved for logged-in users. | RS rejects by principal-type policy. |
| CC25 | Client tries adding `X-User-Id` header to spoof a user. | RS ignores or verifies against trusted authorization source; no impersonation. |
| CC26 | Client needs Orders and Payments, uses separate tokens for the two resources. | Both APIs receive matching token/audience; no cross-use. |
| CC27 | Multi-audience token issued per policy. | Test each API, permission boundary, and blast-radius risk. |
| CC28 | Bearer token copied while still valid. | Token holder can use it within granted aud/scope unless sender-constrained. |
| CC29 | mTLS/DPoP-bound access token missing valid sender proof. | RS rejects. |
| CC30 | Client secret leaked; AS only revokes current access token. | Test reveals attacker can still request new tokens using old credential; rotate/revoke client credential. |
| CC31 | JWT revoked while RS checks only signature/`exp`. | Test demonstrates remaining validity window without denylist. |
| CC32 | Introspection cache holds `active=true` after revocation. | Assess lag against TTL/invalidation; do not claim instant revocation. |
| CC33 | Scope in Spring converter fails to map to authority. | Integration test catches it, does not open route by default. |
| CC34 | New route lacks matcher/permission. | `anyRequest().denyAll()` blocks it. |
| CC35 | Client secret/access token appears in logs/tracing. | Redaction/security test fails. |
| CC36 | `client_credentials` API rate limiting per service/tenant. | Prevents overload per policy without replacing authorization. |
| CC37 | AS accepts arbitrary `resource` unbound to client. | Security test detects and requires resource allowlist. |
| CC38 | New access token with broader scope than client grant/registration. | AS must reject/restrict; no privilege escalation. |

### Testing across layers

- **AS/token endpoint integration tests:** client authentication, grant permissions, resource indicators, actual granted scopes, JWT/opaque issuance, TTL, and grant/resource errors.
- **Resource server integration tests:** JWT signature, issuer, `aud`, type/time, scope, opaque introspection, tenant/owner/service policy.
- **Spring Security authorization tests:** endpoint matchers, `SCOPE_` mapping, default deny; do not confuse mock principals with real JWT validation.
- **Secret/storage tests:** scanning git/configs, vault access policies, secret rotation, log redaction, timeouts, and revocation.
- **Security/incident tests:** token theft, multi-audience, replay, denylist/introspection caching, DPoP/mTLS proof validation.
- **Service-to-service end-to-end tests:** Orders token rejected at Payments, service job cannot spoof users, and audits separate client principals from user principals.

Using `@WithMockUser` or Spring Security Test `jwt()` proves rule/authority mapping, **not that an actual access JWT has a valid signature/audience or that the AS checked scope before issuing**. Test with real tokens signed by a test AS or mocked introspection matching a clear contract.

## 23. Auditing and responding when credentials are compromised

Events to log: `CLIENT_TOKEN_REQUESTED`, `CLIENT_AUTH_FAILED`, `TOKEN_ISSUED`, `AUDIENCE_MISMATCH`, `SCOPE_DENIED`, `SERVICE_POLICY_DENIED`, `CLIENT_CREDENTIAL_ROTATED`, or `TOKEN_REVOKED`.

| Audit field | Purpose |
|---|---|
| `trace_id`, `event_id`, UTC timestamp | Correlate requests across AS, client, and RS. |
| Verified `issuer`, `client_id` | Identify trusted service principal. |
| `resource/audience`, granted scope references | Understand token bounds and policy decisions. |
| `operation`, `tenant_ref`, `resource_ref` | Investigate data impact. |
| `decision`, `reason_code`, `policy_version` | Distinguish invalid tokens from missing scope or wrong tenant. |
| `grant_ref`, safe token reference/digest | Correlate lifecycle without storing raw tokens. |

**Never log raw access tokens, client secrets, private keys, mTLS private keys, client assertion JWTs, or Authorization headers**. Logging systems may be read by many teams; storing secrets there increases theft/replay risk.

### When a token leak is detected

1. Stop the leak source, redact logs/tracing, restrict read permissions, and purge copies per data procedures.
2. Identify issuer, client identity, audience, scope, issuance/expiration times, and involved RSs using verified sources.
3. Revoke tokens/grants per AS capabilities; apply denylist/introspection invalidation if needed.
4. Review **PERMITTED requests**, not just blocked 401/403 requests.
5. Assess business data/tenant access and operational impact during the token's valid window.
6. If a **client secret/private key** leaked, rotate/revoke the credential itself, and address issued tokens and related clients/services.
7. Tighten least privilege: narrow scopes, audience, TTL, and improve sender constraints when appropriate.

A self-contained JWT access token already issued can still be accepted by an RS until `exp` if the RS lacks an independent revocation check. Revoking the client secret blocks new token issuance but **does not guarantee all old access tokens become invalid immediately**.

## 24. Practice scenarios

### Scenario A — Valid token, wrong audience

`invoice-worker` is issued a token with `aud=https://api.example.test/orders`, `scope=orders.read`. For convenience, the service forwards the same token to `https://api.example.test/payments`.

**Question:** Can the Payments API allow it because the same AS issued the token?

> **No.** Audience binds the token to the granted resource. The Payments API must reject any token lacking its audience, even if the issuer and signature are valid.

### Scenario B — Requested scope is not the grant

The client sends `scope=orders.read orders.approve`, but the AS response indicates only `orders.read` was granted. The job calls the approve route.

**Question:** Can you rely on the requested scope?

> **No.** The actually granted scope is inside the verified access token/metadata. The Orders API must deny approve due to missing `orders.approve`.

### Scenario C — Service token treated as a user token

A service holds a token with `client_id=invoice-worker` and `sub=service:invoice-worker`. The API requires a logged-in user, yet the code uses `sub` as a user ID.

**Question:** What is the risk?

> Principal semantics confusion, potentially leading to impersonation/authorization bypass or inaccurate audits. The API must distinguish services from end users and choose an appropriate grant/delegation when acting on behalf of a user.

### Scenario D — AS grants multiple audiences by default

An AS issues tokens valid for Orders, Payments, and Inventory even though the client only needs Orders. The token gets logged in gateway logs.

**Question:** How do you reduce the blast radius?

> Configure resource/scope policies so tokens are scoped strictly to the Orders API whenever feasible; use short TTLs, redaction, and revocation. When an attacker obtains a multi-audience token, every API accepting it may be impacted within its scopes.

### Scenario E — Secret leaked, only token cache cleared

Operators discover `invoice-worker`'s client secret was committed. They clear the job's access token cache and restart the service.

**Question:** Is the incident over?

> **Not yet.** Anyone holding the secret can still request new access tokens from the AS. You must revoke/rotate the client credential, investigate issued access tokens, constrain the grant, and eliminate the leak source.

### Scenario F — Self-contained JWT after revocation

The AS revokes `invoice-worker`'s grant, yet the Orders API only checks signature, audience, and `exp` of existing JWTs.

**Question:** Does the API immediately know the grant was revoked?

> **Not necessarily.** The JWT may still pass validation until `exp` without a denylist or state check. Clear revocation latency commitments and matching enforcement mechanisms are required.

### Self-check

1. Does `client_credentials` represent the client or an end user? When is another delegation needed?
2. Why does client authentication not automatically allow the client to request any scope/resource?
3. What is the difference between requested scope and granted scope in a token response?
4. How does an access token's audience differ from `client_id` and an ID token's audience?
5. What problem does RFC 8707 `resource` solve, and what must the AS still check?
6. Why request two narrow access tokens for two APIs instead of forwarding one multi-audience token?
7. How must an RS handle a JWT with a valid signature but wrong `aud`?
8. Is an opaque token with `active=true` sufficient to permit an API call?
9. Why does scope `orders.read` not automatically allow reading every tenant's orders?
10. Should a Client Credentials token contain a refresh token per RFC 6749?
11. How does leaking an access token differ from leaking a client secret/private key?
12. How do JWT access tokens and opaque tokens differ regarding revocation/caching?
13. Under what conditions do DPoP/mTLS restrict token replay?
14. Why does testing scope mapping with a mock principal not prove signature/audience validation?

## 25. Takeaways

- **Client Credentials grant** serves **confidential client/service-to-service** calls, without automatically representing a logged-in user. The client sends `grant_type=client_credentials` to the token endpoint and is authenticated by the AS.
- **Scope answers "what actions may the token be considered for?"**, **audience answers "which API may receive the token?"**. Both must be policy-granted by the AS and verified by the RS from the **verified token/metadata**.
- **Requested scope is not granted scope**. Clients do not gain permissions merely by requesting scopes in a token request or because AS metadata lists `scopes_supported`.
- **`client_id` differs from `aud`**: the client is the token requester; the audience is the receiving resource server. OIDC ID tokens and access tokens also serve different audiences and purposes.
- **RFC 8707 `resource`** lets the client indicate its intended resource; the AS must still check the resource allowlist and issue policy-compliant tokens. Never forward tokens across mismatched audiences.
- **JWT/opaque access tokens** still require validation: issuer, signature/introspection, token type, expiration, audience, scope, and resource/tenant permissions.
- **Client Credentials typically does not issue refresh tokens** per RFC 6749 recommendations; clients can obtain new access tokens using their own credentials.
- **Protecting client secrets/private keys is paramount** because credential exposure allows minting new tokens. Use a secret manager, rotation, TLS, auditing, and least privilege.
- **Scope and audience shrink the blast radius, not prevent Bearer token replay**. Short TTLs, revocation/denylists/introspection, and sender constraints like DPoP/mTLS add protection.
- **APIs must deny by default when permissions are missing** and distinguish service principals from user principals, enforcing controls per operation, tenant, and business resource.

### Standard references

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): §4.4 Client Credentials grant, token request/response, scopes, and client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting access tokens, `invalid_token`, and `insufficient_scope`.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): `resource` parameter, resource/audience binding.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile, issuer, audience, `scope`, and `client_id`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, scope, audience, and client metadata for opaque tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation and propagation limits.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): endpoint discovery and AS capabilities.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens/audiences when supported by the AS under delegation contracts.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): token security, least privilege, audience binding, and preventing token theft/replay.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication](https://www.rfc-editor.org/rfc/rfc8705) and [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): mTLS client authentication and binding access tokens to key holders.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID token/`aud` and distinguishing client identity from API access.
- [Spring Security — OAuth 2.0 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html) and [Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): configuring Client Credentials, authorized-client managers, and JWT validation in Spring.
