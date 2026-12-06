# Securing APIs with a Resource Server, Object-Level Authorization, and Tenant Isolation

A REST API can validate JWTs properly, return `401 Unauthorized` when tokens are missing, and still suffer from a critical vulnerability: user Alice changes a UUID in the URL and reads Bob's order. A multi-tenant application faces an even bigger risk: a token belonging to tenant A simply swaps `X-Tenant-Id` or `tenantId` in JSON to write data into tenant B. These are forms of **Broken Object Level Authorization (BOLA/IDOR)** and **missing tenant isolation**. Neither JWT signatures nor `hasRole("USER")` annotations solve them.

This **integrated exercise** belongs to module **INTEGRATION_API_REST**, where learners design resources, URIs, HTTP methods and status codes, JSON/OpenAPI contracts, pagination, idempotency, authentication, authorization, error handling, and API tests with Java/Spring. The exercise uses **Spring Boot 3, Spring Security 6, OAuth2 Resource Server, and PostgreSQL** to build a multi-tenant orders API. Learners must demonstrate three independent lines of defense: **trusted tokens**, **functional permissions**, and **per-record authorization within the right tenant**.

> **Desired outcome:** requests without a token receive `401`; tokens lacking scope receive `403`; tokens with scope accessing another user's or another tenant's object receive no data and mutate no state; only authorized users acting on valid resources read or write successfully. This is an observable contract, not merely security config that looks right.

## 1. Context, Objectives, and Lab Scope

Suppose a commerce platform serves multiple businesses. Each business is a **tenant**. Users within the same tenant can hold different permissions:

- **Customer:** creates their own orders, lists their own orders, and reads/cancels owned orders when status permits.
- **Tenant admin:** reads all orders **within their own tenant** if the token holds `orders.admin`; has zero access to other tenants.
- **Integration service:** receives an access token issued by the identity provider with least-privilege scopes; client credentials must never become cross-tenant superuser access.

In this example, an access token represents **one active tenant** via the `tenant_id` claim. If a user belongs to multiple tenants, they switch tenants and obtain a fresh access token scoped to that tenant; never trust client-modified tenant values in headers, paths, or bodies. In real systems, how tenant claims, memberships, and admin privileges are issued is governed by the organization's identity provider and authorization service.

### 1.1. Objectives Upon Completion

1. Configure the resource server to verify JWT signatures against a trusted JWKS, plus `iss`, `aud`, `exp`, `nbf`, and the issuer's required access-token format.
2. Use `SecurityFilterChain` to protect HTTP methods and endpoints by scope without leaving unintended public routes.
3. Enforce **object-level authorization** in the service/data layer: owners or tenant admins can access objects **within the right tenant**.
4. Prevent `tenantId`/`ownerId` spoofing via request bodies, query params, or headers, and block mass assignment.
5. Enforce tenant filtering directly in database queries, including list/pagination/cancel operations, rather than filtering in memory after fetching everything.
6. Test the `401`/`403`/`404`/`2xx` matrix, tenant isolation, replay/idempotency, race conditions, and real JWT validation.
7. Emit useful logs/metrics/traces without leaking tokens, PII, or the existence of forbidden resources.

### 1.2. Deliverables to Hand Over

| Item | Output | Acceptance criteria |
| --- | --- | --- |
| API contract | Table of endpoints, requests/responses, and errors, expressible as OpenAPI | Never accepts tenant/owner from untrusted input |
| Security config | Spring Security OAuth2 Resource Server | Invalid JWTs rejected; only matching scopes reach handlers |
| Domain/data | Orders with tenant, owner, and state | Queries, unique/indexes, and transactions enforce boundaries |
| Authorization service | Logic checking principal, tenant, and owner/admin | Zero cross-tenant reads/writes even with guessed IDs |
| Error handling | Consistent `401`/`403`/`404`/`409`/Problem Details | No internal leaks or disclosure of forbidden object existence |
| Tests | Unit, MockMvc, DB integration, token validation, and smoke tests | Positive and negative cases plus side-effect assertions |
| Operations docs | Permission table, runbook, logs/metrics, and assumptions | Reproducible with remaining risks documented |

You do not need to build a standalone OAuth2/OIDC server. The resource server **consumes access tokens** issued by an authorization server; this exercise focuses on token verification and enforcing authorization inside the API.

## 2. Distinguishing Authentication, Function Authorization, and Object Authorization

A single request passes through multiple decisions:

~~~mermaid
flowchart TD
    A["HTTP request + Bearer token"] --> B{"JWT signature / issuer / audience / expiry valid?"}
    B -- "No" --> C["401 Unauthorized"]
    B -- "Yes" --> D{"Has scope for HTTP action?"}
    D -- "No" --> E["403 Forbidden"]
    D -- "Yes" --> F["Extract tenant from verified token"]
    F --> G["Query record with tenant_id = token tenant"]
    G --> H{"Object exists in tenant?"}
    H -- "No" --> I["404 Not Found"]
    H -- "Yes" --> J{"Owner or tenant admin permitted?"}
    J -- "No" --> K["404 to conceal existence per policy"]
    J -- "Yes" --> L["Run business logic and return 2xx/409"]
~~~

**Authentication** proves the request presents a token meeting validation rules; it does not prove the caller may access a specific order. **Function-level authorization** checks whether the token carries the scope for the operation, e.g., `orders.read`. **Object-level authorization** verifies the retrieved order belongs to the tenant and the principal is authorized for it.

| Mechanism | Example check | Cannot replace |
| --- | --- | --- |
| Token authentication | Valid JWT signature, `iss`, `aud`, and lifetime | Object-level permissions |
| Scope/authority | `SCOPE_orders.write` for `POST` order creation | Permission to cancel Bob's order |
| Tenant isolation | `WHERE tenant_id = :verifiedTenant` | Permission to read all orders inside the tenant |
| Object authorization | `owner_id == sub` or tenant admin | Token validation and endpoint authorization |
| Database constraints | `UNIQUE`, foreign keys, `@Version` | Access control; constraints do not know who the user is |

Never place all authorization solely in controllers or UIs. Clients can call APIs directly; other controllers, scheduled workers, GraphQL resolvers, or new export endpoints might accidentally skip a check. Service and data access layers must enforce strict boundaries backed by regression tests.

## 3. Threat Model for a Multi-Tenant API

### 3.1. Assets to Protect

- Order data: pricing, status, items, customer details, owner, and tenant.
- Capabilities to create/cancel orders, reserve inventory, charge payments, and emit events.
- Tokens, sessions, and principal identity attributes.
- Paginated results, exports/downloads, caches, and async jobs that could hold tenant data.

### 3.2. Adversarial Behaviors to Test

| Behavior | Example | Vulnerability if undefended |
| --- | --- | --- |
| Guessing object IDs | Alice swaps `/orders/{aliceId}` for Bob's UUID | BOLA/IDOR: reading or modifying another user's order |
| Swapping tenant in body | `{"tenantId":"tenant-b",...}` | Mass assignment / cross-tenant write |
| Spoofing headers | `X-Tenant-Id: tenant-b` | Tenant spoofing if server trusts header |
| Valid issuer, wrong audience | Token issued for `billing-api` calls `orders-api` | Token substitution / confused deputy |
| Expired or not-yet-valid token | Past `exp` / future `nbf` | Forged valid login |
| Bad signature/`alg:none`/forged `kid` | Tampered JWT payload or untrusted key pointer | Signature bypass or improper trust |
| Missing scope | Token with only `orders.read` calls `POST` | Broken Function Level Authorization |
| Injecting forbidden fields | `ownerId`, `status:"SHIPPED"` during creation | Mass assignment, privilege/state escalation |
| Unscoped pagination | `GET /orders?cursor=...` | Data leakage via lists, counts, or cursors |
| Cancel/modify race | Two requests update the same order | Lost updates, duplicate side effects |
| Retrying same intent twice | Dropped response then resending `POST` | Duplicate order/charge |
| Cache mixing principals/tenants | Cache key uses only URI | Serving another user's cached response despite service checks |

Unguessable IDs like UUIDs only reduce random guessing; they are **not an authorization control**. IDs leak through logs, links, emails, analytics, events, and frontend bugs. Tests must use a **known existing ID** from another tenant to verify protection, not merely a non-existent random UUID.

## 4. API Specification for the Exercise

Assume base path `/api/v1`; all business endpoints require a bearer access token. Sample scopes are `orders.read`, `orders.write`, and `orders.admin`. Spring Security maps `scope` claims into `SCOPE_`-prefixed authorities by default; real scope names depend on your issuer.

| Method/path | Required scope | Who is permitted | Success | Primary failures |
| --- | --- | --- | --- | --- |
| `POST /api/v1/orders` | `orders.write` | Creates order for `sub`, tenant from token | `201 Created` + `Location` | `400` validation, `401`, `403`, `409` idempotency |
| `GET /api/v1/orders` | `orders.read` **or** `orders.admin` | Customers: own list; admins: tenant list | `200 OK`, paginated | `401`, `403` |
| `GET /api/v1/orders/{id}` | `orders.read` **or** `orders.admin` | Owner or tenant admin of that tenant | `200 OK` | `401`, `403`, `404` |
| `POST /api/v1/orders/{id}/cancel` | `orders.write` | Owner or tenant admin per policy | `200 OK` with new status | `401`, `403`, `404`, `409` |

Exercise policy: **for an order outside the caller's readable scope, the API returns `404`** to conceal its existence. For calling an endpoint without the required scope, return **`403`**. This is a design choice; another system may return `403` for inaccessible same-tenant resources if disclosing existence is acceptable. What matters is a clear, consistent, tested policy.

### 4.1. Request/Response JSON

Client creates an order, **forbidden from supplying** tenant or owner:

~~~http
POST /api/v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: "create-order-92"
Content-Type: application/json

{
  "skuId":"11111111-1111-4111-8111-111111111111",
  "quantity":2
}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Location: /api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f
Content-Type: application/json
Cache-Control: no-store

{
  "id":"8c9b4ca4-2211-4cd0-a949-d176bcb8e35f",
  "status":"PENDING",
  "quantity":2
}
~~~

The example omits `tenantId`/`ownerId` if unneeded by the client; doing so does not replace tenant-scoped queries. `Idempotency-Key` can be required on order creation if the system guarantees safe replays. If this exercise's scope leaves the idempotency store incomplete, explicitly mark it as a **mandatory pre-production extension**, and never claim idempotency just because a header exists.

### 4.2. Error Contract

Application errors can use Problem Details:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/order-not-found",
  "title":"Order not found",
  "status":404,
  "code":"ORDER_NOT_FOUND"
}
~~~

Never include real tenant existence, true owner, SQL, stack traces, tokens, internal addresses, or forbidden resource IDs in error bodies. For `401`, resource servers normally return `WWW-Authenticate: Bearer ...`; for `403` missing scopes, `insufficient_scope` may appear depending on configuration. Error messages should be concise and non-disclosing. Security filters generate `401`/`403` **before controllers execute**, so `@RestControllerAdvice` does not automatically handle them.

## 5. Solution Architecture and Layer Responsibilities

~~~mermaid
flowchart LR
    C["Client"] -->|"Bearer access token"| S["Spring Security FilterChain"]
    S -->|"JwtDecoder: signature/iss/aud/time"| A["Controller + @Valid DTO"]
    A --> P["OrderService: object authorization"]
    P --> R["Repository: tenant-scoped query"]
    R --> D[("PostgreSQL")]
    S -.->|"JWKS cache/fetch"| I["Trusted Identity Provider"]
    M["Metrics, logs, traces"] -.-> S
    M -.-> P
~~~

Separation of responsibilities:

- **Identity provider / authorization server** issues JWT access tokens and determines the user, active tenant, and scopes. The API **must not** self-sign fake tokens to "prove" it is a resource server.
- **Resource server filter chain** verifies the JWT, maps scopes to authorities, and decides which **endpoint types** may be invoked.
- **Controller** binds/validates requests and extracts identity from Spring Security, ignoring user/tenant fields in JSON.
- **Service** enforces object-level permissions and business rules, never assuming the UI hid unauthorized buttons.
- **Repository/DB** always scopes queries by tenant; DB constraints and transactions protect concurrency and consistency.
- **Observability/tests** prove both responses and side effects rather than testing a single annotation in isolation.

### 5.1. Suggested Component Structure

~~~text
security/
  SecurityConfig.java
  JwtDecoderConfig.java
  AccessContext.java
orders/
  OrderController.java
  PlaceOrderRequest.java
  OrderReceipt.java
  OrderService.java
  OrderRepository.java
  OrderEntity.java
  OrderErrors.java
test/
  OrderSecurityMvcTest.java
  OrderTenantIsolationIT.java
  JwtVerificationIT.java
~~~

This tree illustrates **class names and exercise deliverables**, not a mandatory package layout. All snippets here must be combined with imports, beans, schemas, and project configuration; snippets marked "outline" are not a turnkey runnable repository.

## 6. Initializing the Spring Boot OAuth2 Resource Server

Gradle dependencies (assuming Spring Boot dependency management without mixing Spring versions manually):

~~~gradle
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-web"
    implementation "org.springframework.boot:spring-boot-starter-security"
    implementation "org.springframework.boot:spring-boot-starter-oauth2-resource-server"
    implementation "org.springframework.boot:spring-boot-starter-validation"
    implementation "org.springframework.boot:spring-boot-starter-data-jpa"
    runtimeOnly "org.postgresql:postgresql"

    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.security:spring-security-test"
    testImplementation "org.springframework.boot:spring-boot-testcontainers"
    testImplementation "org.testcontainers:junit-jupiter"
    testImplementation "org.testcontainers:postgresql"
}
~~~

With OAuth2 Resource Server JWT, Spring Boot/Security pulls in the required JOSE/JWT verification libraries when the starter is installed. Never add a custom JWT library in a controller to parse payloads and treat unverified claims as trusted.

Example configuration in `application.yml`:

~~~yaml
security:
  jwt:
    issuer: https://idp.example.test/realms/commerce
    jwk-set-uri: https://idp.example.test/realms/commerce/protocol/openid-connect/certs
    audience: orders-api

spring:
  datasource:
    url: jdbc:postgresql://db:5432/orders
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  jpa:
    open-in-view: false
~~~

The URLs, database name, and environment variables are examples and contain no real secrets. In real environments, issuer/JWKS URIs must come from trusted configuration over HTTPS with proper certificate verification. Never select `jwk-set-uri` from an unverified `iss` or `jku` header inside the JWT. You can use Spring Boot's standard `spring.security.oauth2.resourceserver.jwt.issuer-uri`, though this exercise defines a custom `JwtDecoder` bean to demonstrate explicit **audience** validation; never configure two conflicting decoders without understanding bean precedence.

## 7. Verifying JWT Signature, Issuer, Audience, and Lifetime

A JWT access token may contain claims like:

~~~json
{
  "iss":"https://idp.example.test/realms/commerce",
  "sub":"alice",
  "aud":["orders-api"],
  "exp":1795000000,
  "nbf":1794990000,
  "iat":1794990000,
  "scope":"orders.read orders.write",
  "tenant_id":"tenant-a",
  "token_use":"access"
}
~~~

This payload is **illustrative only**, not a signed or live-valid token. Access is never granted simply because someone passes a base64 string containing `"tenant_id":"tenant-a"`; the decoder must verify signature under trusted keys/algorithms, issuer, audience, and timestamps. `sub` is meaningful only within its issuer's namespace (with multiple issuers, use a composite identifier or stable internal mapping).

### 7.1. Decoder Restricting Key Source and Audience

Example using Spring Security 6:

~~~java
@Configuration
public class JwtDecoderConfig {

    @Bean
    JwtDecoder jwtDecoder(
            @Value("${security.jwt.issuer}") String issuer,
            @Value("${security.jwt.jwk-set-uri}") String jwks,
            @Value("${security.jwt.audience}") String audience) {

        NimbusJwtDecoder decoder =
            NimbusJwtDecoder.withJwkSetUri(jwks)
                .jwsAlgorithm(SignatureAlgorithm.RS256)
                .build();

        OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
            jwt.getAudience().contains(audience)
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Invalid audience",
                        null));

        OAuth2TokenValidator<Jwt> accessTypeValidator = jwt ->
            "access".equals(jwt.getClaimAsString("token_use"))
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Token is not an access token",
                        null));

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(issuer),
                audienceValidator,
                accessTypeValidator));

        return decoder;
    }
}
~~~

Imports omitted for brevity: `@Configuration`, `@Bean`, `@Value`, `NimbusJwtDecoder`, `SignatureAlgorithm`, `Jwt`, `JwtValidators`, `OAuth2TokenValidator`, `OAuth2TokenValidatorResult`, `DelegatingOAuth2TokenValidator`, `OAuth2Error`. `JwtValidators.createDefaultWithIssuer` checks standard timestamps and issuer claims per configuration; verify exact behavior in your Spring Security version. The decoder restricts to **RS256** in this example; align the algorithm with your identity provider policy and never trust arbitrary `alg` values from token headers.

`token_use` is a **convention-specific** claim used only if your chosen issuer emits it. If your issuer uses `typ=at+jwt` or another access-token indicator, adapt validation to the issuer contract rather than requiring an absent claim. In particular, never accept OIDC ID tokens (intended for clients) in place of access tokens just because they carry a valid signature.

### 7.2. What Must Be Verified?

| Component | Required check | Risk if omitted |
| --- | --- | --- |
| Signature | Valid signature against trusted JWKS | Client tampers with roles/tenants |
| `alg` | Only configured algorithms (e.g., RS256) | Algorithm confusion / `none` attack |
| `iss` | Exact configured issuer | Accepting tokens from other systems |
| `aud` | Contains the orders API audience | Reusing tokens issued for another API |
| `exp`/`nbf` | Temporal validity with bounded clock skew | Expired or future tokens accepted |
| `sub` | Present and validly formatted identity | Cannot distinguish owners |
| `scope` | Issuer-granted scopes only; never from body | Privilege escalation |
| `tenant_id` | Trusted claim + authorization policy | Cross-tenant access |
| Token type | Access token per provider convention | Accepting ID/refresh tokens by mistake |
| JWKS/rotation | Safe key fetch/cache, `kid`/rotation handling | Verification failure or trusting wrong key |

Do not validate `aud` with naive substring matching when issuers emit an audience array, and never trust `iss` merely because hosts share a suffix. When issuers rotate keys, ensure JWKS caching allows overlap windows/TTLs and handles identity-provider outages gracefully. Multi-issuer setups must cleanly isolate trust sources and tenant namespaces.

## 8. `SecurityFilterChain`: Protecting Routes by Scope

In this lab, the API is called with `Authorization: Bearer ...` and **never uses cookies to authenticate these endpoints**. Configuration:

~~~java
@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http)
            throws Exception {
        return http
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/api/v1/orders", "/api/v1/orders/*")
                    .hasAnyAuthority(
                        "SCOPE_orders.read", "SCOPE_orders.admin")
                .requestMatchers(HttpMethod.POST,
                    "/api/v1/orders")
                    .hasAuthority("SCOPE_orders.write")
                .requestMatchers(HttpMethod.POST,
                    "/api/v1/orders/*/cancel")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

Example uses Spring Security 6 with imports `HttpSecurity`, `HttpMethod`, `SessionCreationPolicy`, `AbstractHttpConfigurer`, and `Customizer`. This is a **single default filter chain covering the whole application**: only listed endpoints are accessible, and `anyRequest().denyAll()` blocks everything else, including Actuator, Swagger, or newly added unapproved routes. If public liveness or management endpoints are needed, configure explicit policies and protect management ports. When splitting into multiple `SecurityFilterChain`s with separate `securityMatcher`s, **verify matchers and chain ordering**, and retain a catch-all chain so paths are never accidentally left unprotected.

`csrf(...disable)` **is valid only for genuinely stateless APIs using client-provided bearer headers**, without session cookies or equivalent ambient credentials. If the same app hosts browser endpoints with cookie sessions, configure CSRF per filter chain rather than disabling it globally. Being stateless **does not eliminate all CSRF** if any browser-auto-sent credentials remain.

### 8.1. Scopes and Roles Are Not Object Permissions

`hasAuthority("SCOPE_orders.read")` alone does not prove Alice may view Bob's order. It only permits **calling the read endpoint type**. Even adding `@PreAuthorize("hasAuthority('SCOPE_orders.read')")` on the service still requires checking owner and tenant in queries/domain rules.

`orders.admin` here grants admin rights **within the token's tenant**, not across the entire database. Never let `SCOPE_orders.admin` bypass the tenant filter. If genuine cross-tenant super-admin workflows exist, build dedicated APIs, trust policies, auditing, and approval paths rather than silently loosening shared queries.

### 8.2. CORS and Error Statuses

If a frontend at `https://app.example.test` calls the API from a browser, configure a strict CORS allowlist for required origins/methods/headers; CORS allows browsers to read responses under valid rules, **it never authenticates** callers. `curl` ignores browser CORS entirely. Never combine `Access-Control-Allow-Origin: *` with credentials, and never trust `Origin` as tenant proof.

Requests missing tokens typically receive **`401`** from the bearer authentication entry point. Valid tokens lacking authority receive **`403`**. BOLA rejections after passing scope checks return **`404`** per this exercise's policy. Avoid global handlers that turn every `AccessDeniedException` into `200` or wrong codes.

## 9. Tenant Claim and `AccessContext`: Single Source of Truth

We need a verified context object passed through services, constructed exclusively from the Spring Security-verified principal:

~~~java
public record AccessContext(
        String subject,
        String tenantId,
        boolean tenantAdmin) {

    public static AccessContext from(
            Jwt jwt, Authentication authentication) {
        String subject = jwt.getSubject();
        String tenant = jwt.getClaimAsString("tenant_id");

        if (subject == null || subject.isBlank()
                || tenant == null || tenant.isBlank()) {
            throw new AccessContextException(
                "Missing valid identity or tenant");
        }
        boolean admin = authentication.getAuthorities().stream()
            .anyMatch(a ->
                a.getAuthority().equals("SCOPE_orders.admin"));
        return new AccessContext(subject, tenant, admin);
    }
}
~~~

`AccessContextException` is an illustrative application exception. This code assumes the `Jwt` parameter is the **principal produced by `JwtDecoder`**; never call unauthenticated `JWT.decode(...)` and pass it to this factory. In production, validate `tenant_id`/`sub` inside an **authentication validator or converter** so tokens missing required claims fail consistently at the authentication boundary (`401`) instead of triggering `500`. In this lesson, the factory highlights the data source and check boundary clearly.

If your organization stores tenant memberships and revokes access immediately, `tenant_id`/scopes inside a JWT may be **stale until the token expires**. For sensitive actions, perform authoritative membership/entitlement lookups or use short-lived tokens with proper revocation mechanisms. A valid signature does not mean a principal stays a tenant member forever.

### 9.1. Never Accept Tenant from JSON or Headers

**Wrong:**

~~~java
@PostMapping("/api/v1/orders")
OrderReceipt create(@RequestBody CreateOrderRequest request) {
    return orders.create(
        request.tenantId(), request.ownerId(),
        request.skuId(), request.quantity());
}
~~~

If clients control `tenantId`/`ownerId`, they can forge orders under other users or other tenants. Checking `hasAuthority("SCOPE_orders.write")` cannot fix this flaw.

**Right in principle:**

~~~java
public record PlaceOrderRequest(
    @NotNull UUID skuId,
    @Min(1) int quantity) {}

@PostMapping("/api/v1/orders")
ResponseEntity<OrderReceipt> create(
        @AuthenticationPrincipal Jwt jwt,
        Authentication authentication,
        @Valid @RequestBody PlaceOrderRequest request) {
    AccessContext access = AccessContext.from(jwt, authentication);
    OrderReceipt created = orders.create(access, request);

    return ResponseEntity
        .created(URI.create(
            "/api/v1/orders/" + created.id()))
        .body(created);
}
~~~

`orders` is the injected application service; `OrderReceipt` is a public DTO. Clients send only permitted business inputs; tenant and owner are set server-side from `AccessContext`. With Jackson request records, unknown fields may be ignored depending on deserialization settings, which **does not make them permitted fields**. You may choose to reject unknown properties on sensitive endpoints to flag clients sending unauthorized `tenantId`/`ownerId`; above all, never bind them into entities.

## 10. Data Layer: Tenant Filters Must Live in Queries

Illustrative entity:

~~~java
@Entity
@Table(name = "purchase_order")
public class OrderEntity {
    @Id
    private UUID id;

    @Column(name = "tenant_id", nullable = false, updatable = false)
    private String tenantId;

    @Column(name = "owner_id", nullable = false, updatable = false)
    private String ownerId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(nullable = false)
    private UUID skuId;

    @Column(nullable = false)
    private int quantity;

    @Version
    private long version;

    // Constructors, getters, and domain methods omitted.
}

public enum OrderStatus {
    PENDING, CANCELLED, SHIPPED
}
~~~

Fields immutable after creation should be enforced in both domain and database; `updatable=false` in ORM reduces mistakes but **does not replace database constraints and SQL audits**. Real schemas should include indexes like `(tenant_id, owner_id, created_at, id)` for listings, composite tenant foreign keys where appropriate, and tested migrations.

Repositories must expose scoped methods:

~~~java
public interface OrderRepository
        extends JpaRepository<OrderEntity, UUID> {

    Optional<OrderEntity> findByIdAndTenantId(
        UUID id, String tenantId);

    Page<OrderEntity> findByTenantIdAndOwnerId(
        String tenantId, String ownerId, Pageable pageable);

    Page<OrderEntity> findByTenantId(
        String tenantId, Pageable pageable);
}
~~~

**Never rely on `findById(id)`** hoping every caller remembers to check `tenantId`. Scoping queries by tenant upfront prevents cross-tenant reads at the data layer and reduces the chance of list/aggregate queries omitting filters. For multi-table joins, include tenant keys in join conditions to avoid matching duplicate IDs or joining across tenants. In single-schema multi-tenant PostgreSQL setups, you can add **Row-Level Security (RLS)** as defense-in-depth; ensure tenant session variables bind per transaction/connection and test HikariCP connection reuse. RLS does not replace owner/admin authorization inside the application.

### 10.1. Illustrative SQL Migration

~~~sql
CREATE TABLE purchase_order (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    owner_id VARCHAR(128) NOT NULL,
    sku_id UUID NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(32) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_order_tenant_owner_created
    ON purchase_order
    (tenant_id, owner_id, created_at DESC, id DESC);

CREATE INDEX idx_order_tenant_created
    ON purchase_order
    (tenant_id, created_at DESC, id DESC);
~~~

These indexes support the lab's common queries, yet must be verified against real query plans, cardinality, and workloads rather than treated as mandatory production templates. Even with globally unique UUID `id`s, always query by tenant to enforce access boundaries. Schemas may also use composite keys `(tenant_id, id)` when enforcing same-tenant foreign keys depending on domain needs.

## 11. Object-Level Authorization in the Service

A clear pattern: **query scoped by tenant first, then check owner/admin right before returning or mutating the object**.

~~~java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderReceipt get(
            AccessContext access, UUID orderId) {
        OrderEntity order = repository
            .findByIdAndTenantId(orderId, access.tenantId())
            .orElseThrow(OrderNotFoundException::new);

        requireCanAccess(access, order);
        return toReceipt(order);
    }

    @Transactional(readOnly = true)
    public Page<OrderReceipt> list(
            AccessContext access, Pageable pageable) {
        Page<OrderEntity> orders = access.tenantAdmin()
            ? repository.findByTenantId(
                access.tenantId(), pageable)
            : repository.findByTenantIdAndOwnerId(
                access.tenantId(), access.subject(), pageable);
        return orders.map(this::toReceipt);
    }

    @Transactional
    public OrderReceipt cancel(
            AccessContext access, UUID orderId) {
        OrderEntity order = repository
            .findByIdAndTenantId(orderId, access.tenantId())
            .orElseThrow(OrderNotFoundException::new);

        requireCanAccess(access, order);
        if (order.getStatus() == OrderStatus.SHIPPED) {
            throw new OrderStateConflictException();
        }
        if (order.getStatus() == OrderStatus.PENDING) {
            order.cancel();
        }
        return toReceipt(order);
    }

    private void requireCanAccess(
            AccessContext access, OrderEntity order) {
        if (!access.tenantAdmin()
                && !order.getOwnerId().equals(access.subject())) {
            throw new OrderNotFoundException();
        }
    }

    private OrderReceipt toReceipt(OrderEntity order) {
        return new OrderReceipt(
            order.getId(), order.getStatus().name(),
            order.getQuantity());
    }
}

public record OrderReceipt(
    UUID id, String status, int quantity) {}
~~~

This is an **exercise solution skeleton**, relying on getters/domain methods and exceptions to be added. `OrderService.create` for section 9.1's controller must also be implemented by learners: take `tenantId` and `subject` from `AccessContext`, create the order transactionally, validate business constraints, and disallow client-specified owner/tenant. `@Version` provides optimistic concurrency on JPA updates, while optimistic lock failures should map per contract (e.g., `409`, or `412` with `If-Match`).

In the code above, cancelling an already-`CANCELLED` order simply returns the current state; this simple policy avoids repeated side effects. With real fulfillment/payments, cancellation must coordinate inventory and external effects via transactions/outbox/idempotent workflows rather than just setting an enum.

### 11.1. Why Not Query the Whole DB and Filter in Java?

**Wrong:**

~~~java
List<OrderEntity> all = repository.findAll();
return all.stream()
    .filter(o -> o.getTenantId().equals(access.tenantId()))
    .filter(o -> access.tenantAdmin()
        || o.getOwnerId().equals(access.subject()))
    .toList();
~~~

This loads cross-tenant data into memory and risks leaks via exceptions, metrics, caches, serialization, or a refactor that forgets `.filter(...)`. It also breaks pagination: if the DB paginates **before** Java filters, pages come back short, cursors/totals skew, or system-wide counts leak. **Push tenant/owner predicates into SQL queries** from the start.

### 11.2. Tenant Admin Does Not Mean Super-Admin

In `list`, tenant admins may call `findByTenantId(tenant)`—**never** `findAll()`. In `get`, tenant admins bypass the owner check yet still pass through `findByIdAndTenantId`. Every new endpoint (search, export, order items, refunds) must obey the same rule. Getting `GET` right says nothing about `PATCH`/`DELETE` in another controller.

### 11.3. Both `403` and `404` Must Prevent Side Effects

When a token lacks scope, Spring Security blocks before the controller and returns `403`. When a token has scope yet targets an out-of-scope resource, the service returns `404`. **Both cases must guarantee zero DB mutations, inventory reservations, emitted messages/events, or external payment calls.** Asserting only HTTP status without inspecting side effects is insufficient proof of safety.

## 12. Implementing List, Detail, and Cancel Controllers

Controller example reusing the verified `AccessContext`:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderService orders;

    public OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping
    Page<OrderReceipt> list(
            @AuthenticationPrincipal Jwt jwt,
            Authentication auth,
            @PageableDefault(size = 20) Pageable pageable) {
        return orders.list(AccessContext.from(jwt, auth), pageable);
    }

    @GetMapping("/{id}")
    OrderReceipt getOne(
            @AuthenticationPrincipal Jwt jwt,
            Authentication auth,
            @PathVariable UUID id) {
        return orders.get(AccessContext.from(jwt, auth), id);
    }

    @PostMapping("/{id}/cancel")
    OrderReceipt cancel(
            @AuthenticationPrincipal Jwt jwt,
            Authentication auth,
            @PathVariable UUID id) {
        return orders.cancel(AccessContext.from(jwt, auth), id);
    }
}
~~~

This code **supplements** the `POST create` snippet in section 9.1; do not register two controller classes mapping the same routes in one application context. `@PageableDefault` only sets a default; learners must also **cap max page size**, allowlist sort fields, standardize cursors or page indexes, and avoid sorting by sensitive columns. Returning Spring Data's `Page` directly ties JSON shape to the framework; production APIs should define explicit response page DTOs matching OpenAPI.

Never trust `?tenantId=tenant-b`, `X-Tenant-Id`, or `ownerId` in requests to change filtering. If a public API includes `/tenants/{tenantId}/orders`, compare the path tenant against the verified `AccessContext.tenantId` **and** still pass the verified tenant down into queries; the path is client-supplied context, not a credential.

## 13. Error Handling and Information Protection

A `@RestControllerAdvice` can map domain exceptions:

~~~java
@RestControllerAdvice
public class OrderErrors {
    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound(
            OrderNotFoundException ignored) {
        ProblemDetail body =
            ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        body.setTitle("Order not found");
        body.setProperty("code", "ORDER_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .contentType(MediaType.valueOf("application/problem+json"))
            .header(HttpHeaders.CACHE_CONTROL, "no-store")
            .body(body);
    }

    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> conflict(
            OrderStateConflictException ignored) {
        ProblemDetail body =
            ProblemDetail.forStatus(HttpStatus.CONFLICT);
        body.setTitle("Order state conflict");
        body.setProperty("code", "ORDER_STATE_CONFLICT");
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .contentType(MediaType.valueOf("application/problem+json"))
            .body(body);
    }
}
~~~

Security filter `401`/`403` responses can happen outside MVC `@ControllerAdvice`. To standardize their JSON, configure `AuthenticationEntryPoint` and `AccessDeniedHandler` in Spring Security while keeping `WWW-Authenticate` headers and bearer-auth semantics intact. Never collapse all `401`/`403` into `404`: missing-scope route rejections differ in policy from hidden objects.

On DB constraint or optimistic-lock errors, return only published stable codes—never SQL states, queries, stack traces, or other tenant IDs. If enabling `server.error.include-message=always` or public debug endpoints, audit for information disclosure.

## 14. Test Matrix: Proving All Three Defenses

Define deterministic fixtures seeded in PostgreSQL:

| User | Token tenant | Authorities | Sample resource |
| --- | --- | --- | --- |
| Alice | `tenant-a` | `orders.read orders.write` | `order-A1` owned by Alice |
| Bob | `tenant-a` | `orders.read orders.write` | `order-A2` owned by Bob |
| Admin A | `tenant-a` | `orders.admin orders.write` | Permitted to read/cancel within tenant A per policy |
| Charlie | `tenant-b` | `orders.read orders.write` | `order-B1` owned by Charlie |
| Viewer | `tenant-a` | `orders.read` | Read-only permission |

Fixtures must use real persisted IDs for `order-A1`, `order-A2`, and `order-B1`; if cross-tenant tests only query non-existent random UUIDs, they can pass even when tenant checks are completely missing.

### 14.1. Request and Response Matrix

| Request | Expected | Additional evidence |
| --- | --- | --- |
| GET without bearer | `401` | Never reaches service |
| GET with bad token signature | `401` | Rejected by decoder |
| GET with expired/`nbf` future token | `401` | Rejected by decoder |
| GET with valid signature, wrong `aud` | `401` | Rejected by audience validator |
| GET missing `orders.read/admin` | `403` | Never reaches read handler |
| Alice GET `order-A1` | `200` | Valid JSON, no internal fields leaked |
| Alice GET Bob's `order-A2` | `404` | Bob's ownership not leaked |
| Alice GET tenant B's `order-B1` | `404` | Tenant B not leaked |
| Admin A GET `order-A2` | `200` | Admin within tenant A |
| Admin A GET `order-B1` | `404` | Admin A cannot cross tenants |
| Alice GET list | `200` | Contains only Alice's orders |
| Admin A GET list | `200` | Contains A1/A2, excludes B1 |
| Alice POST create without write scope | `403` | Order count unchanged |
| Alice POST create sending `tenantId=tenant-b` | No order created in tenant B | Input rejected or ignored per contract; uses tenant A |
| Alice POST cancel `order-A2` | `404` | A2 state unchanged |
| Admin A POST cancel `order-B1` | `404` | B1 state unchanged |
| Alice cancels own `SHIPPED` order | `409` | Order unchanged |
| Alice cancels own `PENDING` order | `200` | Moves to `CANCELLED` in tenant A |
| Retry with same `Idempotency-Key`/payload | Replay per contract | No second order or reservation |

Statuses in this table follow the **lab exercise policy**. If implementing another policy, document the rationale and update OpenAPI and tests together so controllers and security configs never contradict each other.

## 15. MockMvc Tests: Scopes and Object Permissions

Spring Security Test provides `jwt()` to synthesize a `JwtAuthenticationToken` for **testing authorization** without calling an IdP. This is right for HTTP authorization tests, yet **does not verify real JWT signatures, issuer, or audience**.

Example:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationIT {
    @Autowired MockMvc mvc;

    static RequestPostProcessor bearer(
            String subject, String tenant, String... scopes) {
        List<GrantedAuthority> authorities =
            Arrays.stream(scopes)
                .map(scope -> (GrantedAuthority)
                    new SimpleGrantedAuthority("SCOPE_" + scope))
                .toList();

        return jwt()
            .jwt(token -> token.subject(subject)
                .claim("tenant_id", tenant)
                .claim("aud", List.of("orders-api")))
            .authorities(authorities);
    }

    @Test
    void missingBearerReturns401() throws Exception {
        mvc.perform(get("/api/v1/orders/" + TestIds.ORDER_A1))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void missingReadScopeReturns403() throws Exception {
        mvc.perform(get("/api/v1/orders/" + TestIds.ORDER_A1)
                .with(bearer("alice", "tenant-a", "orders.write")))
            .andExpect(status().isForbidden());
    }

    @Test
    void aliceCannotReadBobsOrder() throws Exception {
        mvc.perform(get("/api/v1/orders/" + TestIds.ORDER_A2)
                .with(bearer("alice", "tenant-a", "orders.read")))
            .andExpect(status().isNotFound());
    }

    @Test
    void tenantAdminCannotReadOtherTenant() throws Exception {
        mvc.perform(get("/api/v1/orders/" + TestIds.ORDER_B1)
                .with(bearer("admin-a", "tenant-a", "orders.admin")))
            .andExpect(status().isNotFound());
    }
}
~~~

This is an **integration test skeleton**: `TestIds` and database fixtures must be created separately with accurate owners/tenants; JUnit, Spring Test, Java collections, `RequestPostProcessor`, `GrantedAuthority`, and static MockMvc/Security Test imports are omitted. `@SpringBootTest` may require Testcontainers/PostgreSQL or a test datasource with the real schema. Never pass `@AutoConfigureMockMvc(addFilters=false)` on these tests, as that disables security filter verification.

### 15.1. Testing List/Pagination to Catch Indirect Leaks

~~~java
@Test
void aliceListContainsOnlyHerOrders() throws Exception {
    mvc.perform(get("/api/v1/orders")
            .param("page", "0")
            .param("size", "20")
            .with(bearer("alice", "tenant-a", "orders.read")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.content[0].id")
            .value(TestIds.ORDER_A1.toString()))
        .andExpect(jsonPath("$.totalElements").value(1));
}
~~~

This example assumes the fixture gives Alice exactly one order and the endpoint returns Spring Data's `Page` JSON shape. In production, paged responses may use a custom DTO, so adjust JSON assertions to match the contract. Do not inspect only the first element: verify **all items, totals, `nextCursor`/links, sorting, and subsequent pages** stay within tenant/owner boundaries. Test `size=1000000`, unknown sort fields, cursors from tenant B, and mutated query parameters to verify pagination never crosses boundaries.

### 15.2. Inspecting Request Bodies and Side Effects

Example forbidden write attempt when code rejects unknown fields:

~~~http
POST /api/v1/orders HTTP/1.1
Authorization: Bearer <alice-access-token>
Content-Type: application/json

{
  "skuId":"11111111-1111-4111-8111-111111111111",
  "quantity":1,
  "tenantId":"tenant-b",
  "ownerId":"bob",
  "status":"SHIPPED"
}
~~~

Tests must assert **no order appears in tenant B or owned by Bob**. Depending on contract, the request may be rejected with `400` due to unknown fields or accepted while ignoring those fields; crucially, those fields must never grant privileges or alter ownership. On `403`/`404` rejections, query the DB afterward to prove no status, inventory, or payment/outbox changes occurred. Checking HTTP status alone is insufficient.

## 16. Testing Real JWTs: Separating from Spring Security Test's `jwt()`

This is a common confusion: `.with(jwt())` bypasses parsing and signature verification of an actual bearer string. It injects an already-authenticated principal to test authorization. To verify the decoder, test with a **real HTTP `Authorization` header** carrying tokens signed by a test private key against a trusted test JWKS.

### 16.1. Two Distinct Test Groups

| Group | How to implement | What it proves |
| --- | --- | --- |
| Authorization behavior | `jwt()` test post-processor + DB fixtures | Scope, tenant, owner/admin policies, and responses |
| Token verification | Compact JWT signed with test private key + real decoder / test JWKS | Signature, issuer, audience, expiry, nbf, alg, access-token type |

You can spin up a test JWKS HTTP server in the integration test or inject a `NimbusJwtDecoder` configured with a test `JWKSet` into the Spring context, provided trust settings and validators match production. **Never use a mock decoder that blindly returns a `Jwt`** and claim signature checks passed.

Minimum scenarios:

1. Valid JWT signed by private key matching trusted JWKS with valid `iss/aud/exp/nbf` → passes authentication.
2. Modify one character in payload while keeping old signature → `401`.
3. Token signed by a key absent from configured JWKS → `401`.
4. Token with valid issuer but audience `billing-api` → `401`.
5. Token from another issuer even if signed by an accessible key → `401`.
6. Token with past `exp` or future `nbf` → `401` (accounting for configured clock skew).
7. ID token/refresh token or wrong `token_use` per issuer → `401`.
8. Token missing `tenant_id` or `sub` → consistently rejected at the authentication boundary.
9. JWKS rotation: old and new keys work during overlap window; revoked/retired keys stop working once cache policy expires.

Tests should also check `WWW-Authenticate` on bearer auth failures per actual configuration. Never dump real tokens or test private keys into logs/CI artifacts; test keys are strictly for test environments and never reused as production secrets.

### 16.2. Never Trust Client-Supplied Claims

Threat:

~~~http
GET /api/v1/orders/8c9b4ca4-2211-4cd0-a949-d176bcb8e35f HTTP/1.1
Authorization: Bearer <alice-token-tenant-a>
X-Tenant-Id: tenant-b
X-User-Id: admin-a
~~~

The resource server must extract `tenant_id`/`sub` from the **verified JWT**, never from easily spoofed headers like these. If a system sits behind an API gateway using internal identity headers instead of JWTs, that requires a **different trust model**: mTLS/authenticated proxy, stripping/overwriting external headers, and blocking direct client access to backends. This exercise verifies bearer tokens directly at the API resource server and never trusts proxy identity headers.

## 17. Testing Against Real PostgreSQL: Tenant Isolation and Consistency

Controller tests do not prove real SQL queries are always properly scoped. Run integration tests with PostgreSQL Testcontainers, migrations, and clear fixtures:

~~~java
@Testcontainers
@SpringBootTest
class OrderTenantIsolationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired OrderService service;
    @Autowired OrderRepository repository;

    @Test
    void sameUuidNeverCrossesTenantBoundary() {
        AccessContext alice =
            new AccessContext("alice", "tenant-a", false);

        assertThatThrownBy(() ->
            service.get(alice, TestIds.ORDER_B1))
            .isInstanceOf(OrderNotFoundException.class);
    }
}
~~~

`@ServiceConnection` requires Spring Boot 3.1+ with Testcontainers dependencies. Real tests need fixture setup via migrations/repositories, cleanup, imports, and proper transaction semantics. A test calling the service directly with a constructed `AccessContext` is a **service authorization test**, not a token verification test; combine it with the `SecurityFilterChain` tests in section 15 and JWT decoder tests in section 16.

### 17.1. Critical Database Scenarios

- Alice/tenant A reads `order-A1`; Alice cannot read A2 or B1.
- Admin A reads A1/A2; cannot read B1.
- Bob cannot cancel A1; transaction writes nothing.
- Both tenants share identical `skuId`s or external customer numbers: joins must include tenant keys and never mix rows.
- Soft-deleted/archived orders stay hidden from lists; "search all" queries never drop permission filters.
- Paging/sorting/filtering never expose global counts or tenant B cursors.
- DB optimistic locking prevents lost updates; map `ObjectOptimisticLockingFailureException` or equivalent per contract.
- Order creation persists tenant/owner from `AccessContext` and reserves stock via atomic tenant-scoped queries.

If using RLS as a second defense layer, ensure transactions use `SET LOCAL app.tenant_id` or equivalent transaction-scoped session settings so values never leak to the next request when HikariCP reuses connections. Do not test only a single request and conclude RLS works; alternate Alice tenant A → Charlie tenant B on **the same pool** and across exception/rollback paths.

### 17.2. Never Substitute "Unguessable UUIDs" for Scoped Queries

A high-quality BOLA test always targets **a real existing object belonging to another user** using a valid bearer principal with the right scope. Testing a non-existent ID allows both secure and BOLA-vulnerable implementations to return `404`. Always seed `order-B1` in the database and attempt access as Alice and Admin A.

## 18. Tenant Leaks Beyond Standard GET Endpoints

An API may lock down `GET /orders/{id}` yet still leak across other paths. Broaden your review:

| Path | Risk | Mitigation |
| --- | --- | --- |
| Search/filter/sort | Query omits `tenant_id` or filters after paging | Tenant-scoped SQL and limit/sort allowlists |
| Aggregations/counts | Global order counts or revenue across DB | Group/count by tenant and permissions |
| Batch APIs | Another tenant's ID mixed into an ID list | Authorize every ID inside the verified tenant |
| Export/download | Shared storage paths or guessable URLs | Owner/tenant metadata checks before issuing signed URLs |
| Idempotency store | Global key replays another tenant's response | Namespace by tenant + caller + operation |
| Cache/ETag | Cache key uses only `orderId`/URI | Include tenant/principal/permission when representations differ |
| Async jobs | Worker lacks HTTP thread's JWT | Persist verified tenant/principal in job metadata + revalidate appropriately |
| Event consumers | Event lacks tenant or maps wrong account | Trusted/validated tenant in events + idempotency |
| Error messages | Echoing true owner/tenant in `403`/`404` | Conceal existence per policy |
| Logs/traces | Bearer tokens or raw PII logged | Redaction, least privilege, retention |
| Admin/debug/Actuator | Endpoints left outside security chain | Default deny, management port/network policy |

### 18.1. Idempotency and Tenants

When adding `Idempotency-Key` to `POST /orders`, namespace the shared store by `(tenant, caller, operation, key)` with a payload fingerprint. Persist the idempotency outcome inside the same transaction as order creation, or use a durable state machine with recovery. If the first attempt committed and the response dropped, a retry hitting another replica reads the stored record and returns the same resource without creating a duplicate order. A local `ConcurrentHashMap`/cache cannot ensure this.

### 18.2. Caching Can Break Authorization Even When Services Are Secure

If `GET /api/v1/orders/{id}` returns different representations by owner, permission, or field-level policy, a URI-only cache key can serve user 1's copy to user 2. Set `Cache-Control: no-store` for sensitive data unless a safe private caching strategy is explicitly designed; internal caches must key by tenant/principal/authorization context with proper invalidation. Test requesting the same URI across two principals to catch leaks.

### 18.3. Async Workers Need Explicit Identity Context

Never pass `SecurityContextHolder` to a background thread and expect it to survive restarts. Persist the **verified** tenant/principal in job metadata with auditing, access checks, and policy-based revalidation if permissions can be revoked. Workers run under minimal service credentials while still enforcing the job's tenant/owner boundaries. When queues deliver messages multiple times, side effects must be idempotent.

## 19. Iterative Verification Workflow

Do not start with hundreds of E2E tests. Build up in observable stages:

### Round A — Contract and Data

Define resources/URIs, scopes, owner/admin policy, DB schema, fixtures, and error responses. Use basic controller tests to verify `201`/`200`/`400`/`409`, JSON, and `Location`. Finalize the "out-of-scope object read = 404" policy before writing tests.

### Round B — JWT and Endpoint Scopes

Configure Resource Server, JWT decoder, issuer/audience/type validation, and `SecurityFilterChain`. Test `401` missing token, `401` invalid token, `403` missing scope, and `2xx` with scope. Use real test JWTs for the decoder; use `jwt()` for authorization behavior.

### Round C — Tenant and Object Permissions

Add `AccessContext`, tenant-scoped repositories, and owner/admin checks. Seed Tenant A/B fixtures; write cross-user and cross-tenant negative tests. Confirm zero data leaks and zero side effects.

### Round D — Consistency and Extensions

Add pagination caps, status conflicts, optimistic locking, shared-store idempotency, cache/job/export security, and real-DB integration tests. Rehearse lost responses/retries and multi-replica behavior if covered in your scope.

### Round E — Operations

Enable metrics, redacted structured logs, JWT/JWKS/DB error dashboards, rate limits, and timeouts. Verify routing/gateway/TLS/secret configs in staging. Write runbooks for `401` spikes after key rotation, `403` spikes after policy changes, cross-tenant incidents, and recovery.

## 20. Common Implementation Mistakes

1. **Verifying JWTs and trusting everything afterward:** authentication without scope, owner, or tenant checks.
2. **Putting `@PreAuthorize` only on controllers:** another service or repository caller can still return cross-tenant data.
3. **Trusting `tenantId` in headers/bodies:** clients can craft direct HTTP requests bypassing the UI.
4. **Checking owner before filtering tenant:** risks leaking objects or missing list/search filters; tenant must filter queries upfront.
5. **Using global `findById`:** shifts authorization burden onto every caller remembering to check.
6. **Treating `orders.admin` as system-wide admin:** tenant admins must never cross tenant boundaries.
7. **Using UUIDs as access tokens:** IDs are not secrets and leak frequently.
8. **Equating decoded tokens with valid tokens:** base64 JSON proves neither signature, issuer, nor audience.
9. **Assuming `with(jwt())` tests signatures:** it mocks an already-authenticated principal.
10. **Leaving new endpoints out of security matchers:** routes or Actuator/debug endpoints accidentally exposed.
11. **Disabling all CSRF/CORS protections blindly:** cookie-based browsers remain vulnerable to CSRF; CORS is not auth.
12. **Returning `403` for hidden objects with tenant/owner details:** breaks existence-concealment policy.
13. **Filtering tenants after pagination:** leaks or corrupts counts, cursors, and page contents.
14. **Caching private responses by URI alone:** serves stale or wrong-tenant data after ownership/tenant changes.
15. **Running async jobs without tenant context:** workers run with broad credentials on the wrong tenant.
16. **Executing side effects before object checks:** returns `403`/`404` while mutating DB or payment state.
17. **Assuming token roles stay valid forever:** membership, revocation, and expiry need explicit policies.
18. **Using RLS without resetting tenant context across pooled connections:** leaks tenant access across requests.

## 21. Advanced Practice Tasks

**Task 1 — Add order cancellation.** Implement `POST /orders/{id}/cancel` allowing only the owner or tenant admin to cancel `PENDING` orders in their tenant. Return `409` on `SHIPPED`; return `404` if Bob cancels A1 or Admin A cancels B1. Verify DB state stays unchanged on rejections, and test optimistic locking when two requests cancel simultaneously.

**Task 2 — Time-of-issuance permissions.** Alice is removed from tenant A while holding a JWT valid for 10 more minutes. Propose a token-lifetime/revocation policy or authoritative membership lookup on sensitive actions. Write a test proving the system meets the chosen revocation SLA.

**Task 3 — Multi-tenant user.** Alice belongs to tenants A and B, yet her token carries `tenant_id=tenant-a`. Design a tenant-switching flow through the identity provider to issue a fresh token, rejecting `X-Tenant-Id: tenant-b` paired with token A. Test token B and prove tenant A privileges do not carry over to B.

**Task 4 — Search/export and caching.** Add `GET /orders?status=PENDING&limit=...` and an export job. Data, counts, cursors, cache keys, job metadata, and signed download URLs must all be tenant/owner-scoped. Inject tenant B's cursor and tenant B's download URL, and confirm logs never expose internal paths.

**Task 5 — Token confusion.** Stand up a test JWKS and sign tokens with valid `iss` but `aud=billing-api`, missing `tenant_id`, expired `exp`, `token_use=id`, and tampered payloads. Every request must fail per authentication policy; contrast this against `jwt()`-only tests.

**Task 6 — RLS as defense-in-depth.** Enable PostgreSQL Row-Level Security on `orders` in a test environment. Bind tenant context per transaction and compare with service-level scoping. Test alternating tenant A/B requests on the same connection pool, exception/rollback paths, background jobs, and admin policies.

**Task 7 — Auditing and observability.** Design logs carrying request ID, actor, controlled tenant reference, action, object type, allow/deny decision, and error code. Never log bearer tokens or raw PII; evaluate metric cardinality and keep `404` responses minimal.

**Task 8 — Public contract testing.** Through a staging gateway, send valid, expired, wrong-audience, and missing-scope tokens; probe cross-tenant IDs and verify `401`/`403`/`404` and HTTPS/TLS. Compare results with MockMvc and confirm zero side effects.

### 21.1. Suggested Grading Rubric

| Criterion | Suggested weight | Required evidence |
| --- | ---: | --- |
| JWT verification (signature/iss/aud/time/token type) | 20% | Decoder configuration and real-token tests |
| Function-level authorization/scopes | 15% | Endpoint matrix, `401`/`403` tests |
| Tenant isolation in queries & object authorization | 30% | SQL/repository/service, cross-user/cross-tenant BOLA tests |
| HTTP contract, input validation & error policy | 10% | OpenAPI/MockMvc, `2xx`/`4xx`, Problem Details |
| Transactions/concurrency/idempotency | 10% | DB integration tests, negative side-effect assertions |
| Multi-layer tests, logging & operations | 15% | Isolated fixtures, E2E/smoke tests, runbook |

These weights are **guidance for organizing the exercise**, not a replacement for project security standards. Any bug permitting cross-tenant reads or writes is an **automatic acceptance blocker**, regardless of high scores elsewhere.

## 22. Pre-Acceptance Security Review Checklist

- [ ] Every business endpoint enforces authentication per a defined trust model; no route escapes `SecurityFilterChain`.
- [ ] Resource server trusts only the configured issuer's JWKS and validates signature, algorithm, `iss`, `aud`, `exp`, `nbf`, and token type.
- [ ] Missing/invalid tokens return `401`; valid tokens lacking scope return `403`; `jwt()` tests are not mistaken for signature checks.
- [ ] `tenant_id` and `sub` come from the verified token, never from client-supplied headers, bodies, or paths.
- [ ] `orders.admin` applies strictly within the verified tenant and never disables the tenant filter.
- [ ] Repository queries for lists/details/updates include tenant predicates; regular users also enforce owner filters/checks.
- [ ] Fixtures and tests include **real** orders owned by Bob/tenant B to catch BOLA rather than testing non-existent UUIDs.
- [ ] Paging, counting, searching, sorting, exports, downloads, jobs, and caches all enforce tenant/owner isolation.
- [ ] JPA entities are never bound directly from requests (preventing mass assignment); clients cannot set owner, tenant, or status arbitrarily.
- [ ] Every `403`/`404` response causes zero unintended side effects; DB state, inventory/outbox, and external actions are verified.
- [ ] Object permissions are checked immediately before mutations; concurrency/`@Version`/unique constraints and idempotency have real tests.
- [ ] JWT scope/tenant membership has explicit lifetime/revocation policies; key rotation and issuer outages are addressed.
- [ ] CSRF is disabled only on APIs free of ambient cookie credentials; CORS is never treated as authentication.
- [ ] Error bodies, logs, and metrics leak no tokens, other tenants, object owners, internal hosts, or unnecessary PII.
- [ ] Real JWT decoder tests, MockMvc authorization tests, PostgreSQL tenant-isolation tests, and gateway smoke tests are present.
- [ ] Health/Actuator/debug/admin endpoints have explicit policies and are never accidentally public.

**Conclusion:** Securing a multi-tenant REST API takes more than verifying a JWT. The resource server checks **who presented a trusted token**, scopes determine **which operations can be called**, and tenant-scoped queries plus object authorization determine **which specific records can be touched**. Only when all three defenses are tested against real records across multiple users and tenants—with negative side-effect assertions and a consistent HTTP contract—do you have real evidence against BOLA and cross-tenant access.
