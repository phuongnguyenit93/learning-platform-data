# Accessing Principal in Method Security

**Chapter:** Principals and Authorities  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

A Resource Server (RS) using **opaque access tokens** can verify tokens using **OAuth 2.0 Token Introspection (RFC 7662)**, convert metadata into an `OAuth2AuthenticatedPrincipal`, and attach `Authentication` to `SecurityContext`. However, a token with `active:true`, scope `orders:read`, and acceptance by the HTTP filter **does not mean** the caller may read all orders. The system must still check **principal, audience, tenant, operation permission, and permission on the specific resource**.

Spring Security **Method Security** enforces those checks at the **Java method boundary**, typically at the service/domain layer, through `@EnableMethodSecurity`, `@PreAuthorize`, `@PostAuthorize`, and policy beans. Unlike protecting only URLs in `SecurityFilterChain`, method security can protect a business operation called from multiple Controllers, message handlers, or entry points — **provided the call actually goes through Spring Security's interception mechanism**.

The lesson **"Accessing Principal in Method Security"** explains how to read `Authentication` and principal from `SecurityContext` in SpEL expressions, use `sub`/`client_id`/`tenant_id` reliably, map scopes to authorities, design **object-level authorization** against BOLA/IDOR, and test scenarios including **self-invocation, AS outages, caching, revocation, DPoP/mTLS, and privacy**. Examples clearly distinguish **applicable code** from **policy-illustrative code**.

> **Scope:** Spring Security **Servlet Resource Server 6.x/7.x**, Java 17+, and Spring-managed service methods. `@EnableMethodSecurity` is the modern mechanism; `@EnableGlobalMethodSecurity` belongs to the legacy generation. Details of proxying, expressions, authorities/factors, or exception handling must be verified with the deployed version. Reactive WebFlux has a different security context and interception/reactor context mechanism; do not copy `ThreadLocal` handling verbatim from this lesson.

## 1. Why is method security needed if HTTP routes are already protected?

Suppose a user owns order `order-42` and has a token:

```json
{
  "active": true,
  "sub": "ord_sub_alice",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "tenant_id": "tenant-a",
  "exp": 2000000600
}
```

HTTP rule:

```java
.requestMatchers(HttpMethod.GET, "/orders/**")
    .hasAuthority("SCOPE_orders:read")
```

This rule checks **general order-reading capability**. It **does not know yet** that `order-99` belongs to `ord_sub_bob` or another tenant. If the Controller calls `orderRepository.findById(orderId)` and immediately returns data, user Alice could try replacing `42` with `99` and read a resource not belonging to her (**Broken Object Level Authorization – BOLA / IDOR**).

Method security allows adding conditions at the service:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders:read') and " +
    "@orderAuthorization.canRead(authentication, #orderId)")
public OrderDto getOrder(@P("orderId") UUID orderId) {
    // Thực thi chỉ khi cả scope và chính sách sở hữu đều đạt.
    return orderRepository.getOrderDto(orderId);
}
```

The example assumes `orderAuthorization` is an application-defined bean and `@P` is the Spring Security annotation helping SpEL locate parameters by name. We will implement these concretely in later sections.

### Not "URL security OR method security"

| Layer | Question checked | Example |
|---|---|---|
| **Resource Server filter** | Was the credential authenticated by a trusted AS? | Opaque token has `active:true` via introspection. |
| **HTTP authorization** | Which URL/method requires authentication and which scope? | GET `/orders/**` requires `SCOPE_orders:read`. |
| **Method security** | Is the service operation permitted for this principal? | `getOrder(orderId)` requires scope and ownership. |
| **Repository/domain policy** | Which record belongs to the exact subject and tenant at operation time? | SQL query restricts `tenant_id` and `owner_subject`. |

**Prefer defense in depth**, rather than "if we have `@PreAuthorize`, drop HTTP security." No single layer automatically replaces all the others.

## 2. How does the principal from opaque introspection enter a method?

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant A as Method Security Interceptor
    participant S as OrderService
    participant DB as Order Repository
    C->>F: Authorization: Bearer A
    F->>I: Verify opaque token A
    I->>AS: POST /introspect + RS credential
    AS-->>I: active=true, sub, scope, aud, tenant, exp
    I-->>F: OAuth2AuthenticatedPrincipal
    F->>F: Create Authentication and SecurityContext
    F->>A: Invoke proxied service method
    A->>A: Evaluate @PreAuthorize using Authentication
    A->>DB: Check record owner + tenant
    DB-->>A: Ownership/tenant match?
    alt Authorization passes
      A->>S: Invoke getOrder(orderId)
      S-->>C: Allowed order result
    else Authorization fails
      A-->>C: AccessDeniedException / denial
    end
```

In a standard Servlet pipeline:

1. `BearerTokenAuthenticationFilter` extracts the Bearer credential from the request.
2. `AuthenticationManager` picks the right provider, typically `OpaqueTokenAuthenticationProvider` when using opaque-token mode.
3. `OpaqueTokenIntrospector` calls AS and returns `OAuth2AuthenticatedPrincipal` after verifying the token.
4. Provider builds `BearerTokenAuthentication`; filter sets `SecurityContext` for the request.
5. Spring Method Security interceptor **reads the current `Authentication`** and evaluates the expression before letting the method run.
6. The method runs after the check (for `@PreAuthorize`) or the result is checked after invocation (for `@PostAuthorize`).

**Method security does not introspect the raw token again itself**. It typically relies on the `Authentication` established along the request path. Therefore, the **freshness** of token state depends on how authentication/filters/caches are designed; never assume a method annotation checks AS right at the moment business logic runs.

## 3. `Authentication`, `principal`, and `authorities` in SpEL

Expressions in `@PreAuthorize` use a **security evaluation context**. Important objects:

| Name in expression | Meaning | Used for |
|---|---|---|
| **`authentication`** | Current `Authentication` in `SecurityContext`. | Checking principal, authorities, name, authenticated state. |
| **`principal`** | Principal of the current `Authentication`. | Reading subject or attributes when types match. |
| **`hasAuthority("...")`** | Checks a `GrantedAuthority` by exact name. | Scope-to-authority and application permissions. |
| **`hasAnyAuthority(...)`** | Checks one of several authorities. | Policies accepting multiple permissions. |
| **`hasRole("ADMIN")`** | Checks role with default prefix `ROLE_`, unless configured otherwise by the app. | Role authorization mapped explicitly from a trusted source. |
| **`#orderId`, `#tenantId`** | Method parameters referenced by name in SpEL. | Calling policy beans to check specific resources. |
| **`returnObject`** | Result after method call (some post-authorization expressions). | `@PostAuthorize` checking return value. |

**Do not equate `principal` with username.** With opaque tokens, the principal is typically `OAuth2AuthenticatedPrincipal`, which may carry a pseudonymous `sub`, `client_id`, and AS-provided attributes.

### Information-reading expressions

```java
// Kiểm scope đã được Spring ánh xạ:
@PreAuthorize("hasAuthority('SCOPE_orders:read')")

// Chỉ minh họa expression đọc subject; phải có contract đảm bảo kiểu:
@PreAuthorize("principal.attributes['sub'] == #expectedSubject")

// Giao toàn bộ kiểm thuộc tính + quyền cho một policy bean:
@PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
```

The three annotations above are **independent examples**, not placed stacked on the same method expecting all conditions to combine. When logic is complex or needs DB queries, a **policy bean** is easier to test and less error-prone than long SpEL strings.

## 4. Enabling method security properly

Spring Security 6+/7 uses:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
public class MethodSecurityConfiguration {
}
```

`@EnableMethodSecurity` enables applying appropriate method security annotations, including `@PreAuthorize` and `@PostAuthorize` under default configuration. **Do not assume Spring Boot enables method security merely because the OAuth2 Resource Server starter is present.** Declare it and write proxy tests.

### Compared to legacy configuration

```java
// Cấu hình thế hệ cũ, không phải lời khuyên cho dự án mới:
// @EnableGlobalMethodSecurity(prePostEnabled = true)

// Cách hiện đại:
@EnableMethodSecurity
```

Method security typically uses **Spring AOP / method interception** on Spring beans. This brings requirements around **proxies, method visibility, cross-bean calls, and transaction boundaries** analyzed closely in section 17.

### Application prerequisites

- The service is a Spring-managed bean (`@Service`, `@Component`, or `@Bean`).
- A security context containing a valid `Authentication` exists when the service is invoked.
- The annotation is placed on a method/class **actually visible to the interceptor**.
- Calls pass **through the Spring-managed proxy**, not bypassed via `new` or `this.method()`.
- Spring Security dependencies and test setup match the Spring Boot BOM.

## 5. Configuring the Resource Server before using the principal

Method security uses the current authentication, so **opaque token authentication** must be properly configured at the HTTP layer.

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
```

`application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH_INTROSPECTION_URI}
          client-id: ${OAUTH_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

These three settings serve **RS → AS introspection**. `client-id`/`client-secret` are RS's credentials permitted by AS to inspect tokens, **not** the API caller's Bearer token.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class HttpResourceSecurity {

    @Bean
    SecurityFilterChain resourceApi(HttpSecurity http) throws Exception {
        http
            .sessionManagement(s -> s
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults()));

        return http.build();
    }
}
```

This is a **Servlet HTTP-layer configuration**. Method security protects **service methods**, without replacing responsibility for URL authorization, HTTP methods, and appropriate CSRF policies. If the app has auto-sent cookies/sessions, **never copy `csrf.disable()` blindly**.

### What if `@EnableMethodSecurity` is missing?

`@PreAuthorize` placed on a service **is not necessarily enforced** if method security is disabled or calls bypass interception. Always write integration tests confirming **methods are actually rejected when lacking permissions**.

## 6. Scope and authority: which one to check on methods?

RFC 7662 introspection may return:

```json
{
  "active": true,
  "scope": "orders:read orders:write",
  "sub": "ord_sub_alice",
  "aud": ["api://orders"]
}
```

In Spring Security's opaque-token pipeline, scopes are typically mapped to `GrantedAuthority` with prefix `SCOPE_`:

```text
scope = "orders:read orders:write"

authorities:
  SCOPE_orders:read
  SCOPE_orders:write
```

Use exact checks:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderDto readOrder(UUID id) {
    return repository.load(id);
}

@PreAuthorize("hasAuthority('SCOPE_orders:write')")
public void updateOrder(UUID id, UpdateOrderCommand command) {
    // ...
}
```

**Do not use `hasRole("orders:read")` when the real authority is `SCOPE_orders:read`**. `hasRole` usually handles the `ROLE_` prefix, suitable when the application mapped roles per policy. `hasAuthority` checks the exact authority name.

### Two warnings

1. `orders:read` is a general operation permission; it **does not prove** ownership of `order-99`.
2. Spring Security may add **authentication factor authorities** in newer versions/authentication flows; do not write tests assuming `getAuthorities().size()` always equals the scope count.

## 7. `sub`, `client_id`, `username`, and `getName()` differ

AS may return:

```json
{
  "active": true,
  "sub": "ord_sub_alice",
  "username": "linh.nguyen",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

| Attribute | Identification | Risk if misused |
|---|---|---|
| **`sub`** | Subject per AS. May be an audience/tenant-scoped pseudonym. | Mixing subjects across issuers/tenants or treating all subjects as human users. |
| **`username`** | Login/display name; can change or be reused. | Using as ownership key, causing bugs on rename; leaking PII. |
| **`client_id`** | OAuth Client issued the token. | Treating Client as user, misauthorizing machine-to-machine grants. |
| **`authentication.getName()`** | Name determined by authentication/principal implementation. | Assuming it always equals `sub` or email across all custom converters. |

### Do not verify permissions using username from URL

```http
GET /orders?username=linh.nguyen HTTP/1.1
Authorization: Bearer opa_TOKEN_B
```

If code uses `@PreAuthorize("#username == authentication.name")`, security will depend on **how `name` is constructed**, which may not equal user ID. Better: never accept username as a basis for granting permissions; use trusted `sub`/tenant and verify object permissions in the DB.

### Client Credentials Grant

With tokens issued via `client_credentials`, there may be **no user `sub`**. User-subject-based authorization must not create a fake user or fall back to a request-supplied username. The system needs a separate **service principal policy** (based on `client_id`, audience, scope, and service permissions).

## 8. `@AuthenticationPrincipal` in Controllers is not magic for services

`@AuthenticationPrincipal` is typically used by the **Spring MVC argument resolver** to inject the principal into **Controller handler methods**:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProfileController {

    @GetMapping("/me")
    public String me(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        Object sub = principal.getAttribute("sub");
        return sub instanceof String s ? s : "subject-not-provided";
    }
}
```

**Do not assume this annotation auto-injects parameters when you call an ordinary Java service method**:

```java
// KHÔNG đúng nếu trông chờ lời gọi service() tự inject principal:
public OrderDto serviceMethod(
        @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
    // Java caller vẫn phải cung cấp tham số.
    return null;
}
```

At the service layer, method security **reads authentication from SecurityContext to evaluate expressions**. If business code needs the principal, use a collaborator retrieving `Authentication` from context through a dedicated API or pass an **`ActorContext` constructed in a trusted layer**.

### Appropriate patterns

- **Controller:** `@AuthenticationPrincipal` when presenting attributes in an authorized response.
- **Service authorization:** `@PreAuthorize("@policy.canRead(authentication, #orderId)")`.
- **Domain logic:** actor/policy context sourced from trusted `Authentication`, never directly from Client-declared queries/headers.

Do not return the entire `principal.getAttributes()` as JSON just because the Controller can inject it.

## 9. Method security expressions with parameters: `#orderId`

In SpEL, `#orderId` references a **method parameter**. However, parameter names must be reliably discoverable by the framework from bytecode or annotations. When built without `-parameters` metadata, method security may not know parameter names.

**Explicit approach:** annotate names with `@P`:

```java
import java.util.UUID;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;

public interface SecuredOrderQueries {

    @PreAuthorize("@orderAuthorization.canRead(authentication, #orderId)")
    OrderDto getOrder(@P("orderId") UUID orderId);
}
```

The interface example illustrates parameter naming only. In implementations, place annotations where supported by your project's proxy mode/interface/implementation setup and verify with integration tests.

### Using compiler `-parameters` configuration

In Java builds, retaining parameter name metadata also helps SpEL discovery:

```gradle
tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += "-parameters"
}
```

**Do not depend on `arg0`/`arg1` names across builds**. For critical method security, `@P` or testing parameter discovery prevents policies from silently failing to work properly.

### Parameter data is untrusted by default

`#orderId` comes from Controller/Client input, merely identifying the **object ID the user wants to act on**, not proof of authorization. Policy must match that ID against a record **fetched with subject/tenant constraints**.

## 10. Designing a policy bean for object-level authorization

Keep SpEL short, placing verification logic inside an **independently testable** bean. Example policy verifying **principal, audience, tenant, and owner**:

```java
import java.util.Collection;
import java.util.UUID;

import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Component;

@Component("orderAuthorization")
public final class OrderAuthorization {

    private static final String EXPECTED_AUDIENCE = "api://orders";
    private final OrderRepository orders;

    public OrderAuthorization(OrderRepository orders) {
        this.orders = orders;
    }

    public boolean canRead(Authentication auth, UUID orderId) {
        if (auth == null || !auth.isAuthenticated() || orderId == null) {
            return false;
        }
        if (!(auth.getPrincipal() instanceof OAuth2AuthenticatedPrincipal p)) {
            return false;
        }

        Object subValue = p.getAttribute("sub");
        Object tenantValue = p.getAttribute("tenant_id");
        Object audienceValue = p.getAttribute("aud");

        if (!(subValue instanceof String subject) || subject.isBlank()) {
            return false;
        }
        if (!(tenantValue instanceof String tenantId) || tenantId.isBlank()) {
            return false;
        }

        boolean correctAudience =
                EXPECTED_AUDIENCE.equals(audienceValue)
                || (audienceValue instanceof Collection<?> audiences
                        && audiences.contains(EXPECTED_AUDIENCE));
        if (!correctAudience) {
            return false;
        }

        // Repository method trả true chỉ khi tất cả điều kiện cùng đúng.
        return orders.existsByIdAndTenantIdAndOwnerSubject(
                orderId, tenantId, subject);
    }
}
```

**Code assumptions:** `OrderRepository` is an application repository with method `existsByIdAndTenantIdAndOwnerSubject(UUID, String, String)`; AS granted `sub`, `aud`, and extension `tenant_id` under a trust contract. If the app uses only user tokens, the principal type guard above fits; if the API also accepts service principals, a **separate policy for service identities** is needed. The audience field is configured **internally**, never taken from Client requests.

### Why return `false` when metadata is missing?

- Do not assign default subject/tenant if AS omits required fields.
- Do not use `username` from the URL as a fallback for `sub`.
- Do not accept tenant from external `X-Tenant-Id` without verification.
- Do not read data and "filter by username" after side effects already occurred.

**Rule:** missing mandatory authorization data → **grant no permission**. Infrastructure errors should be clearly observable; never flip to `true` to "keep the system running."

## 11. Combining scope with a policy bean in `@PreAuthorize`

### Service with read method

```java
import java.util.UUID;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.parameters.P;
import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderRepository orders;

    public OrderQueryService(OrderRepository orders) {
        this.orders = orders;
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders:read') and " +
        "@orderAuthorization.canRead(authentication, #orderId)")
    public OrderDto getOrder(@P("orderId") UUID orderId) {
        // Chỉ gọi khi scope + subject + tenant + owner đều hợp lệ.
        return orders.getOrderDto(orderId);
    }
}
```

**Deployment conditions:** `OrderRepository#getOrderDto` and `OrderDto` belong to the project's domain model. The policy bean is injected by Spring, `@EnableMethodSecurity` is enabled, and calls to `getOrder` go through the **Spring proxy**.

### Controller calling service through the bean

```java
import java.util.UUID;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    private final OrderQueryService orders;

    public OrderController(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping("/orders/{orderId}")
    public OrderDto read(@PathVariable UUID orderId) {
        return orders.getOrder(orderId);
    }
}
```

When HTTP routes are protected and the Controller calls `orders.getOrder(...)` on the Spring bean, the Method Security interceptor gets the chance to evaluate the annotation. **Never instantiate `new OrderQueryService(...)` inside a Controller** as that can bypass the Spring proxy and dependency lifecycle.

### Do not check scope with substring

```text
SAI: rawScope.contains("read")
ĐÚNG: hasAuthority("SCOPE_orders:read")
```

Scopes may have lookalike names, such as `orders:read-own` vs `orders:read-all`. **Exact authority matching** avoids granting wrong permissions via substring matches.

## 12. Data-write policies and TOCTOU risks

For read operations, checking `existsBy...` in policy and then calling `getOrderDto` can leave a **time gap** between ownership check and data retrieval; permissions can change in that window. For **write/refund/order cancellation** operations, TOCTOU risk is even more critical.

### Pattern to avoid for writes

```text
1. @PreAuthorize hỏi DB: user còn là owner?
2. Một giao dịch khác chuyển ownership/order state.
3. Service cập nhật bằng UPDATE orders SET ... WHERE id = :id
4. Update vẫn thành công dù owner đã đổi.
```

### Safer pattern: atomic authorization predicate

```sql
-- SQL minh họa; các tên cột chỉ là ví dụ.
UPDATE orders
SET status = 'CANCELLED'
WHERE id = :order_id
  AND tenant_id = :verified_tenant
  AND owner_subject = :verified_subject
  AND status = 'PENDING';
```

Check **updated row count**: if `0`, do not claim the operation succeeded. The values `verified_subject`/`verified_tenant` must come from a trusted principal/authorization contract, **not** from a Client-sent request body. Scope rule `SCOPE_orders:write` should still remain on `@PreAuthorize`.

### Transactions and consistency

- Use transactions/isolation appropriate to the business logic; do not assume all interceptors run in the exact same order across every version.
- Ensure read queries also **filter by tenant and owner**, or execute a policy read inside an appropriate snapshot.
- For sensitive actions, verify permissions at the time of **performing side effects**, not just when rendering UI buttons.
- If messages/events are emitted, publish only **after** valid changes commit under a transactional outbox/transaction boundary design.

**Method security is a policy boundary, not an automatic provider of database atomicity.**

## 13. Audience and issuer must be checked before object authorization

A token with `active:true` from AS yet intended for `payments-api` **must not be used** at `orders-api`.

```json
{
  "active": true,
  "sub": "pay_sub_alice",
  "scope": "payments:read",
  "aud": ["api://payments"]
}
```

Ideally, RS rejects wrong-audience tokens at the **introspector/validator** layer before method security runs. The policy bean in section 10 also checks audience as **defense in depth**, but audience validation should not depend on whether each service method remembers to add the check.

### Audience-checking introspector decorator

```java
import java.util.Collection;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    public AudienceCheckingIntrospector(
            OpaqueTokenIntrospector delegate, String expectedAudience) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        OAuth2AuthenticatedPrincipal p = delegate.introspect(rawToken);
        Object aud = p.getAttribute("aud");

        boolean valid = expectedAudience.equals(aud)
                || (aud instanceof Collection<?> values
                        && values.contains(expectedAudience));
        if (!valid) {
            throw new BadOpaqueTokenException(
                    "Token audience does not match Resource Server");
        }
        return p;
    }
}
```

This is an **illustrative implementation for an RS with a fixed audience**. In a gateway serving multiple backends, expected audience must come from the **authenticated target route**, not self-declared headers/queries. Beyond audience, **issuer/AS, tenant boundary, token type, expiration, and sender-binding policies** must be fixed per contract.

### Do not infer issuer from opaque strings

Opaque tokens are not guaranteed to carry a trustworthy `iss` field. Configure **AS/introspection endpoints per trust domain** and do not let Clients supply arbitrary endpoint URLs; misconfiguration can lead to **SSRF or leaking raw tokens**.

## 14. Principal type: do not assume it is always a user

Method security can receive multiple `Authentication` types if the application supports multiple mechanisms:

| Mechanism | Common principal | Policy notes |
|---|---|---|
| Opaque Resource Server | `OAuth2AuthenticatedPrincipal` in `BearerTokenAuthentication`. | Claims/authorities from introspection. |
| JWT Resource Server | `Jwt`/principal in `JwtAuthenticationToken`. | Claims verified by `JwtDecoder`. |
| Username/password/session | `UserDetails` or custom principal. | Does not have `sub`/`aud` by default. |
| Client Credentials Grant | Service/Client principal per AS contract. | Does not necessarily have a user subject. |
| Anonymous | Anonymous principal/`AnonymousAuthenticationToken`. | Must not be treated as a valid user token for private data. |

**Do not write `(OAuth2AuthenticatedPrincipal) authentication.getPrincipal()` and assume every route always uses opaque tokens** if the same API also permits sessions or JWTs. Policy code should **type-check/fail-closed** or define an adapter converting each authentication mechanism into a trusted `ActorContext`.

### Custom principal/converter

If the application uses `OpaqueTokenAuthenticationConverter` to create a custom `Authentication` type, expressions like `principal.attributes['sub']` may no longer work. Before changing the converter, test all related `@PreAuthorize` annotations and ensure policy beans receive actors matching the expected schema.

### Do not put Client ID into user permissions

`client_id=orders-web` identifies the OAuth Client, **not proving** the user is Alice. For user-bound ownership, `sub` or an identity mapping from an authorized AS/identity service is needed. For service-to-service access, use a separate policy for service principals.

## 15. `@PostAuthorize`: checking results after the method runs

`@PostAuthorize` is usable when the authorization decision **depends on the return value**. Conceptual example:

```java
import org.springframework.security.access.prepost.PostAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {

    private final OrderRepository repository;

    public OrderReadService(OrderRepository repository) {
        this.repository = repository;
    }

    @PostAuthorize(
        "returnObject != null and " +
        "returnObject.ownerSubject == principal.attributes['sub']")
    public OrderView loadOrder(UUID orderId) {
        return repository.loadOrderView(orderId);
    }
}
```

**Assumption:** `OrderView` has a matching `ownerSubject` JavaBean property/getter and `principal` is an `OAuth2AuthenticatedPrincipal` with `sub` per contract. The example is intentionally simplified, **not yet checking tenant/audience/scope**; it is not a complete production protection template.

### When should it NOT be used?

- **Never use `@PostAuthorize` alone for writes, sending emails, payments, or publishing events**: side effects may already happen before the annotation denies access.
- With sensitive data, the method has already loaded an unauthorized record before checking; limit leak potential via logs, external calls, or caches.
- With large DB queries, post-authorization does not replace **subject/tenant-scoped queries**.
- Do not assume `returnObject` always has an `ownerSubject` field; verify types/contracts.

**Prefer checking before fetching or modifying data** via `@PreAuthorize` + repository predicates; use `@PostAuthorize` as an auxiliary policy layer where appropriate.

## 16. `@PostFilter` and `@PreFilter`: not a replacement for safe queries

Spring Security can filter collections based on expressions:

```java
import java.util.List;
import org.springframework.security.access.prepost.PostFilter;

@PostFilter(
    "filterObject.ownerSubject == principal.attributes['sub']")
public List<OrderView> loadCandidateOrders() {
    return repository.loadCandidateOrders();
}
```

**Meaning:** the produced result is filtered against the SpEL condition before returning to the caller. However:

- The repository may still have **read all data** across many users; wasting resources and raising log/cache side-effect risks.
- Pagination, total counts, sorting, or stream handling can be wrong/skewed when filtering post-query.
- `@PostFilter` does not make up for reading sensitive data via unconstrained queries.
- When returning mutable objects, check for side-effect risks while processing the collection.

`@PreFilter` filters input collections **before the method runs**, yet also should not be used to "silently drop" objects the user cannot modify and report overall success. For important batch commands, usually **reject the entire request when part of it is unauthorized** per business contract.

**Better pattern for private lists:** repository queries already filtered by `tenant_id` and `owner_subject` from the trusted principal, plus method security checking scopes.

## 17. AOP proxies and self-invocation: the bug that skips annotations

Most Spring Method Security relies on **method interception via Spring AOP proxies**. If one method in the same bean calls another method via `this.`, the internal call may **bypass the proxy**, causing `@PreAuthorize` on the target method **not to execute**.

### Dangerous example

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class BadOrderService {

    public void controllerCallsThis() {
        // Self-invocation: có thể bypass interception của @PreAuthorize.
        this.restrictedOperation();
    }

    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public void restrictedOperation() {
        // Side effect nhạy cảm.
    }
}
```

If the Controller calls `controllerCallsThis()`, the annotation on `restrictedOperation()` **is not guaranteed proof** the policy is enforced. Similar issues appear when:

- Using `new Service()` instead of a Spring-managed bean.
- Using `private` or `final` methods that cannot be intercepted under the proxy strategy.
- Calling a method outside the scope of the generated proxy.
- Placing annotations on interfaces/implementations unseen by the interceptor under configuration without testing.

### Better organization

```java
@Service
public class SecuredOrderWriter {
    @PreAuthorize("hasAuthority('SCOPE_orders:write')")
    public void restrictedOperation() {
        // ...
    }
}

@Service
public class OrderWorkflow {
    private final SecuredOrderWriter writer;

    public OrderWorkflow(SecuredOrderWriter writer) {
        this.writer = writer;
    }

    public void perform() {
        writer.restrictedOperation(); // Call sang Spring bean/proxy.
    }
}
```

**Note:** splitting beans does not eliminate all bugs by itself. Beans must be Spring-managed, proxies generated, methods/classes interceptable, and the security context populated with the right authentication. Verify **the method is actually denied** in tests, not just that the annotation exists in source.

### Should AspectJ be used instead of proxies?

Some method security configurations can use other weaving/interception mechanisms to handle self-invocation, but configuration, builds, and debugging are more complex. For most applications, **structuring boundaries across Spring beans and testing proxies** is easier to maintain; do not switch mechanisms just to patch an internal call without evaluating the impact.

## 18. Method security, transactions, and mid-execution permission changes

Both `@Transactional` and `@PreAuthorize` rely on interception. **Advice ordering** can affect when the policy queries the DB and when the transaction starts. Do not assume all rules execute in the same transaction without verifying configuration.

### Business risk

```text
T0: principal đã xác thực, scope=orders:write
T1: @PreAuthorize kiểm owner của order-42 -> true
T2: quyền owner bị thay đổi bởi transaction khác
T3: method update order-42 bằng ID trần
T4: side effect xảy ra dưới quyền đã thay đổi
```

Ways to mitigate:

- **Atomic SQL predicates** for writes, checking tenant/owner/status in the same update.
- Use appropriate transactions and isolation, combined with optimistic locking/version columns when needed.
- For ultra-sensitive operations, consider **revalidation at use time** per policy and AS/authorization service reachability.
- If immediate permission changes are mandatory, measure and handle **stale principal/introspection caches**.
- Never dispatch external side effects before confirming authorization and transaction state.

**Spring Method Security does not automatically guarantee serializability or unchanging permissions from start to end of a request.**

## 19. Handling 401, 403, and method security outcomes

| Situation | Detecting layer | Common outcome |
|---|---|---|
| No Bearer token on protected HTTP route. | Filter/HTTP security. | **401** with Bearer challenge per config. |
| Token expired/revoked/`active:false`. | Opaque introspector/provider. | **401** `invalid_token` commonly. |
| Valid token lacking `SCOPE_orders:read`. | HTTP rule or `@PreAuthorize`. | **403** for authenticated caller. |
| Valid scope yet does not own `order-42`. | Policy bean/method security. | **403** or domain-specific 404 per anti-enumeration policy. |
| Missing mandatory principal type/`sub`/tenant. | Policy bean. | **Grant no permission**; error code must be mapped appropriately. |
| AS introspection timeout/500. | Dependency in authentication phase. | **Fail closed**, optionally custom 503; do not assume default. |
| Service method called outside HTTP, no SecurityContext. | Method security. | Exception/denial per active mechanism, **not automatically an HTTP response**. |

Normally, Spring Security throws `AccessDeniedException` when a method is denied. In web requests, exception translation/handlers map this to an HTTP response. In **scheduled jobs, message consumers, or tests calling services directly**, Java exceptions may appear instead of HTTP 403.

### Errors are not authentication

A downed repository must not be caught and turned into `true` inside `canRead(...)`. Policy may throw a dependency error; the critical result is **not running the protected action**. If the API needs to distinguish outages from missing permissions, configure safe exception handling and proper monitoring.

### Do not let error messages leak identity

```text
KHÔNG NÊN:
  "Alice không được xem đơn hàng 42 của Bob."

NÊN:
  "Bạn không có quyền truy cập tài nguyên này."
```

Authorized audits may record actor reference, route, decision, and request ID — never copying raw tokens, usernames/emails, or full principal attributes into routine logs.

## 20. SecurityContext across threads/async and scheduled tasks

In Servlet applications, `SecurityContextHolder` typically uses a strategy binding context to the **current thread**. If code hands off to executors, `@Async`, event consumers, or scheduled jobs, **do not assume the request context automatically exists on the new thread**.

### Risk example

```java
// Minh họa anti-pattern, không copy cho nghiệp vụ nhạy cảm:
@Async
public void processLater(UUID orderId) {
    // Authentication hiện tại có thể null/khác thread gọi.
    // Không được mặc định quyền user đã được truyền.
    orderWriter.restrictedOperation();
}
```

Design approaches:

1. For tasks needing the current user's permissions, use **Spring-supported security context delegation/propagation** such as `DelegatingSecurityContextExecutor` or matching wrappers, and understand token lifespan/freshness.
2. For background service tasks, use a **least-privilege service principal**, never spoofing an end-user.
3. Avoid passing an `Authentication` holding **raw bearer credentials** into long-lived queues; the token may expire/revoke before execution.
4. For async operations with side effects, re-check permissions against an **approved authorization snapshot/intent** or contract-appropriate revalidation mechanism.
5. **Do not set `MODE_INHERITABLETHREADLOCAL` as a global "fix"** without evaluating thread pools, context leakage, and concurrent requests.

In **reactive applications**, security context relates to Reactor context, not inferred from Servlet ThreadLocal. Pick APIs matching your actual stack.

## 21. Privacy: do not turn SpEL/Policy into a PII leak point

Opaque access tokens limit claims readable directly from the token string, yet introspection responses and `OAuth2AuthenticatedPrincipal` may still contain:

```json
{
  "active": true,
  "username": "linh.nguyen",
  "sub": "linh.nguyen@example.test",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["api://orders"]
}
```

If a custom method security handler logs `authentication.principal.attributes` on denial, PII can be recorded on every failed access attempt.

### Data minimization policy

- AS returns only **metadata RS needs** to check permissions; pseudonymous `sub` can replace username/email.
- Never put raw `Authentication`, bearer tokens, or `principal.attributes` into exceptions/error responses.
- Never use `SHA256(username)` as a public correlation ID: usernames have low entropy and are vulnerable to dictionary attacks.
- Use random `request_id` to correlate logs; user audits need **authorized internal identifiers with retention policies**.
- Audience-scoped subject aliases reduce one linking channel, **not absolute anonymity**.
- If profile display is needed, use a separately authorized Profile API rather than abusing introspection/Principal.

### Tenant and subject can be sensitive data

Even `sub="ord_sub_7x9q"` can allow **correlating requests of the same subject** within `orders-api`. Do not return aliases in responses or logs unnecessarily, and do not reuse global subjects across independent RSs when unneeded.

## 22. How does introspection caching affect method security?

Method security inspects an `Authentication` built from previously verified metadata. If RS caches `active:true`, tokens revoked at AS may still be accepted during the cache window.

```text
T0: AS phát opaque token A, exp=T0+600
T1: RS introspect A -> active=true, scope=orders:read
T2: RS cache metadata trong positive TTL
T3: AS revoke A vì user logout/incident
T4: RS cache hit -> Authentication vẫn có SCOPE_orders:read
T5: @PreAuthorize cho kiểm tiếp theo scope + owner
T6: Cache invalidated/expires -> introspect lại -> active=false
```

**`@PreAuthorize` cannot detect a revoked token itself** if the filter uses a policy-stale cached `Authentication`. One valid ownership check does not prove the token remains active.

### Safe TTL bounds

```text
remaining_token_lifetime = max(0, exp - now)
positive_cache_ttl = min(
    local_ttl,
    AS_permitted_ttl,
    remaining_token_lifetime,
    revocation_freshness_budget
)

if HTTP_response_has_Cache_Control_no_store:
    do_not_cache()
```

TTL bounds are an **implementation contract**, not mandatory RFC 7662 fields. If `exp` is missing and no fallback TTL contract exists, consider not caching. Never use raw tokens as log/metric labels; cache keys must distinguish issuer/tenant/audience and introspection caller permissions.

### During AS outage

Proceed only with **verified metadata still within permitted cache lifetime**; without valid evidence, **fail closed**. Never create a new `Authentication` or add `SCOPE_*` from the HTTP request when introspection fails.

## 23. DPoP/mTLS-bound tokens and method-level access

Opaque tokens can be **plain bearer tokens** or **sender-constrained tokens**. AS may return metadata like:

```json
{
  "active": true,
  "aud": ["api://orders"],
  "scope": "orders:read",
  "cnf": {
    "jkt": "DEMO_JWK_THUMBPRINT"
  }
}
```

**Method security does not turn `cnf.jkt` into proof-of-possession**. With **DPoP (RFC 9449)**, RS must verify the signed DPoP proof, `htm`, `htu`, `iat`, `ath`, `jti`/nonce, and matching key thumbprint; with **mTLS-bound tokens (RFC 8705)**, RS must match the authenticated Client TLS certificate against the binding.

### Verification boundaries

| What needs checking | Appropriate place |
|---|---|
| Token active/issuer/exp/revocation | Introspection/Resource Server authentication. |
| DPoP proof/certificate binding for HTTP request | RS/gateway request authentication middleware. |
| Scope and service operation permission | HTTP authorization + method security. |
| Current subject/tenant/ownership | Policy bean/domain/repository. |

If a route requires a sender-bound token, **do not let a raw Bearer token through just because `@PreAuthorize` saw the right scope**. Proof checks must complete before the method is allowed to execute.

## 24. Testing method security properly: must invoke through the Spring bean

**Unit testing `OrderAuthorization.canRead`** can construct a fake principal and stub repository. However, **to test that `@PreAuthorize` actually works**, you must invoke a **Spring-managed proxied service bean**, never plain `new OrderQueryService(...)`.

### Standalone policy bean unit test

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.TestingAuthenticationToken;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;

class OrderAuthorizationUnitTest {

    @Test
    void onlyOwnerInCorrectTenantAndAudienceMayRead() {
        var repo = mock(OrderRepository.class);
        var policy = new OrderAuthorization(repo);
        UUID id = UUID.randomUUID();

        var principal = new DefaultOAuth2AuthenticatedPrincipal(
                "ord_sub_alice",
                Map.of(
                    "sub", "ord_sub_alice",
                    "tenant_id", "tenant-a",
                    "aud", List.of("api://orders")),
                List.of());
        var auth = new TestingAuthenticationToken(
                principal, "test-only", "SCOPE_orders:read");
        auth.setAuthenticated(true);

        when(repo.existsByIdAndTenantIdAndOwnerSubject(
                id, "tenant-a", "ord_sub_alice")).thenReturn(true);

        assertTrue(policy.canRead(auth, id));
        assertFalse(policy.canRead(auth, UUID.randomUUID()));
    }

    @Test
    void refusesIncorrectAudience() {
        var repo = mock(OrderRepository.class);
        var policy = new OrderAuthorization(repo);
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
                "ord_sub_alice",
                Map.of(
                    "sub", "ord_sub_alice",
                    "tenant_id", "tenant-a",
                    "aud", List.of("api://payments")),
                List.of());
        var auth = new TestingAuthenticationToken(principal, "test-only");
        auth.setAuthenticated(true);

        assertFalse(policy.canRead(auth, UUID.randomUUID()));
        verifyNoInteractions(repo);
    }
}
```

The example uses JUnit 5 + Mockito and the **`OrderRepository` domain interface** from section 10. `TestingAuthenticationToken` is a **fixture marked authenticated**, not proving real AS introspection; never use it in place of production authentication. In tests, also add cases for missing `sub`/`tenant_id`, wrong principal type, and repository returning false.

### Test more than `canRead` returning true

A policy may be right while `@PreAuthorize` never runs due to self-invocation/unproxied bean. To prove interception, write a **Spring context integration test** invoking the service bean with authentications holding different authorities and observing **`AccessDeniedException`/zero side effects**.

## 25. `@WithMockUser` and `opaqueToken()` differ

Spring Security Test provides multiple helpers. Pick the right one:

| Test helper | What it creates | When to use |
|---|---|---|
| **`@WithMockUser`** | Mock user authentication with username/authorities. | Testing simple rules like `hasAuthority(...)`; **lacks OAuth2 principal attributes by default**. |
| **`opaqueToken()` in MockMvc** | Mock opaque-token authentication/principal for Servlet requests. | Testing `@PreAuthorize` and business policies using `sub`/`aud`/`tenant_id`. |
| **Mock HTTP AS / WireMock** | An actual introspection endpoint called by the HTTP client. | Testing HTTP POST, RS credentials, parsing `active`, timeouts, errors, revoked tokens. |
| **Integration test invoking Spring bean** | Triggers method security interception. | Proving proxies and method annotations truly deny/allow. |

### What are `@WithMockUser`'s limitations?

```java
@WithMockUser(authorities = "SCOPE_orders:read")
@Test
void methodWithOnlyScopeRuleCanPass() {
    // Có authority SCOPE_orders:read.
    // Nhưng principal mặc định thường là Spring Security UserDetails,
    // KHÔNG phải OAuth2AuthenticatedPrincipal có sub/aud/tenant.
}
```

Because `OrderAuthorization` requires `OAuth2AuthenticatedPrincipal`, testing this policy with `@WithMockUser` can result in denial—**accurate to the type guard**, yet failing to prove the OAuth2 flow. Use `opaqueToken()` or set up the exact `Authentication` in the test security context.

### MockMvc with `opaqueToken()`

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderMethodSecurityMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void ownerWithScopeCanRead() throws Exception {
        mvc.perform(get("/orders/00000000-0000-0000-0000-000000000042")
                .with(opaqueToken()
                    .attributes(a -> {
                        a.put("sub", "ord_sub_alice");
                        a.put("tenant_id", "tenant-a");
                        a.put("aud", List.of("api://orders"));
                    })
                    .authorities(new SimpleGrantedAuthority(
                            "SCOPE_orders:read"))))
            .andExpect(status().isOk());
    }

    @Test
    void missingScopeIsDenied() throws Exception {
        mvc.perform(get("/orders/00000000-0000-0000-0000-000000000042")
                .with(opaqueToken()
                    .attributes(a -> {
                        a.put("sub", "ord_sub_alice");
                        a.put("tenant_id", "tenant-a");
                        a.put("aud", List.of("api://orders"));
                    })
                    .authorities()))
            .andExpect(status().isForbidden());
    }
}
```

**Example conditions:** the test app has `GET /orders/{orderId}` accepting `UUID` and an order fixture `00000000-0000-0000-0000-000000000042` belonging to `ord_sub_alice` in `tenant-a`. MockMvc `opaqueToken()` **does not introspect via AS**, so do not use this test to claim AS networking/security is configured properly.

### Test the full proxy, not just status

For `POST /orders`, if scope is missing or owner is wrong, assert **no new DB row/event/side effect** in addition to HTTP `403`. Do not rely solely on the Controller returning an error, as side effects could have occurred if policy ran too late.

## 26. Integration test with mock AS and end-to-end verification

To test **real method security together with opaque authentication**, use a mock HTTP AS returning introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.test.example
Authorization: Basic <TEST_RS_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=opa_TEST_ACCESS_TOKEN
```

```json
{
  "active": true,
  "sub": "ord_sub_alice",
  "scope": "orders:read",
  "aud": ["api://orders"],
  "tenant_id": "tenant-a",
  "exp": 2000000600
}
```

Tests must confirm:

1. Servlet filter actually extracts the Bearer token and calls the right `OpaqueTokenIntrospector`.
2. AS receives **form-encoded POST** and RS's own credentials over HTTPS/appropriate test environment.
3. `active:false` creates no authenticated principal; no method invocation is permitted.
4. Active tokens missing scope, with wrong `aud`, wrong tenant, or wrong owner are rejected.
5. AS timeout/500, wrong-type `active` JSON, or missing required metadata → **fail closed**.
6. Cache TTL/revocation window satisfies policy; expired tokens past `exp` are rejected.
7. AOP self-invocation or missing `@EnableMethodSecurity` is caught by method-denial tests.
8. Requests from a second entry point (batch/message handler) also do not bypass policy when holding an appropriate security context.

**Test environments** use fake users/tokens/secrets; never send production tokens to a mock AS. When simulating DB/network outages, observe **authorization decisions** and **side effects**, without logging raw tokens.

## 27. Method Security with principal test matrix

| ID | Scenario | Expected result |
|---|---|---|
| **M01** | No token and HTTP route requires authentication. | 401, protected service not permitted. |
| **M02** | Introspection `active:false`. | Authentication fails, service does not run. |
| **M03** | Active token, right audience/scope, right owner/tenant. | `@PreAuthorize` permits read. |
| **M04** | Active token lacking `SCOPE_orders:read`. | Denied, no side effects. |
| **M05** | Read scope present yet order belongs to another subject. | Denied, returns no data. |
| **M06** | Right subject yet different tenant. | Denied, prevents cross-tenant access. |
| **M07** | Active token yet `aud=api://payments`. | Denied before resource access. |
| **M08** | AS returns empty or missing `sub`. | Does not fall back to username. |
| **M09** | Principal is `UserDetails` instead of OAuth2 principal. | Type guard rejects or dedicated policy used. |
| **M10** | Client Credentials token without user subject. | Dedicated service policy used; user-bound policy rejects. |
| **M11** | Client sends `X-User-Id` or `?username=admin`. | Does not alter actor from AS. |
| **M12** | Method called via Spring bean/proxy. | `@PreAuthorize` executes and checks authorities. |
| **M13** | Method called via `this.securedMethod()`. | Test detects bypass risk; refactor structure. |
| **M14** | Spring Method Security not enabled. | Test fails when policy is unenforced. |
| **M15** | Method argument lacks name metadata. | `@P` or `-parameters` helps SpEL resolve properly. |
| **M16** | `@PostAuthorize` on method with side effects. | Design fixed; no late checks after writes. |
| **M17** | Repository owner changes between pre-check and update. | Atomic SQL predicate prevents unauthorized update. |
| **M18** | Token revoked while positive cache remains active. | Denial lag stays within cache/revocation SLA. |
| **M19** | AS outage and cache TTL expired. | Fail closed, grants no temporary principal. |
| **M20** | Expired token yet record remains in Token Store. | Grants no permissions. |
| **M21** | DPoP-bound token missing/mismatched proof. | Sender-bound route rejects. |
| **M22** | Service runs on `@Async` thread lacking context. | Must not inherit stale principal or fail open. |
| **M23** | `@WithMockUser` has right scope yet lacks opaque principal. | OAuth2 type guard policy rejects. |
| **M24** | MockMvc `opaqueToken()` passes. | Only proves method/authz test, not AS integration. |
| **M25** | Logs print full `authentication.principal.attributes`. | Detected and PII/metadata redacted. |
| **M26** | `hasRole("orders:read")` instead of `hasAuthority("SCOPE_orders:read")`. | Test catches wrong role/scope mapping. |
| **M27** | `@PostFilter` on multi-tenant list. | Does not replace DB query with subject/tenant predicate. |
| **M28** | Update row count unchecked on UPDATE with ownership predicate. | Test detects unauthorized update/false success report. |

### Checklist for tests evaluating annotation enforcement

Every method security test must distinguish **"annotation exists in code"** from **"annotation is actually evaluated by the interceptor"**. In denial tests, verify the method **did not run** or the DB **did not change**, rather than only asserting an HTTP status. Also verify the Spring test context enables `@EnableMethodSecurity` and injection receives a **proxied bean**.

## 28. Anti-patterns and fixes

| Anti-pattern | Consequence | Better practice |
|---|---|---|
| Using only `@PreAuthorize("isAuthenticated()")` for all resources. | Valid token yet user reads other users' data. | Scope + audience + object ownership + tenant. |
| Checking only `hasAuthority("SCOPE_orders:read")` and reading by ID. | BOLA/IDOR. | Policy bean + repository predicate. |
| Reading `X-User-Id` as trusted principal. | Identity spoofing. | Use verified principal from AS/SecurityContext. |
| Treating `authentication.getName()` as always email. | Wrong identity mapping. | Define contract for `sub`, `client_id`, name. |
| Inferring username from `client_id` for Client Credentials. | Wrong subject in audit/authorization. | Dedicated service principal policy. |
| Calling secured method via `this.method()`. | Bypasses AOP advice. | Separate Spring beans/proxies and test interception. |
| Using `new Service()` in Controller. | No Spring-managed proxy. | Dependency injection. |
| Putting `@PreAuthorize` on private/final methods assuming it runs. | Policy may not block. | Public interceptable methods; verify proxy strategy. |
| Using `@PostAuthorize` for payments/writes. | Side effects may run before denial. | `@PreAuthorize` + atomic DB predicate. |
| Using `@PostFilter` instead of SQL scoped queries. | Reads unauthorized data, breaks performance/pagination. | Constrain query by tenant/subject from the start. |
| Writing long SpEL with queries and arbitrary casts. | Hard to review/test, runtime errors. | Policy bean with explicit inputs/outputs. |
| Forgetting `@P`/`-parameters`. | `#orderId` may fail to resolve. | Parameter name metadata + tests. |
| Mapping any `roles` claim to `ROLE_ADMIN`. | Privilege escalation. | Allowlist from trusted AS/audience. |
| Creating a default authenticated principal on AS timeout. | Fail open. | Grant no permissions without valid proof. |
| Caching active tokens past `exp`/revocation SLA. | Revoked/expired tokens remain usable. | TTL/invalidation and multi-node tests. |
| Skipping `aud` check because `active:true`. | Token for another RS misused. | Audience validation before service. |
| Putting raw bearer tokens in async jobs. | Leak/replay, token expires before job runs. | Service identity/re-authorization per intent. |
| Logging `Authentication` and full principal attributes. | Leaks PII and raw credentials. | Redaction, separate audit references. |
| Testing only `@WithMockUser` to verify opaque principals. | Skips checking claims/AS flow. | `opaqueToken()` + HTTP mock AS. |

## 29. Implementation checklist and review questions

Before using principals in method security for an opaque Resource Server:

1. **Enable `@EnableMethodSecurity`** and confirm service methods are Spring-proxied/intercepted.
2. **Configure opaque-token Resource Server** properly, calling introspection over HTTPS with RS's own credentials.
3. **Understand principal origin**: `Authentication` from SecurityContext, principal typically `OAuth2AuthenticatedPrincipal` with AS-verified metadata.
4. **Distinguish `principal`, `authentication`, `attributes`, `getName()`, and `GrantedAuthority`**; do not treat all metadata as permissions.
5. **Use `hasAuthority("SCOPE_...")`** for scopes; `hasRole` only when trusted `ROLE_*` mapping exists.
6. **Define policies for `sub`/`client_id`/`username`**, never assuming Client Credentials tokens have end-users.
7. **Check audience/issuer/tenant** before using `sub` as an owner key.
8. **Invoke a policy bean from `@PreAuthorize`** with `Authentication` and `#orderId`/`@P` to check object permissions.
9. **Use proper DB predicates/transactions** for data mutations; do not merely pre-check and update by bare ID.
10. **Do not rely on `@PostAuthorize` to stop side effects**, and do not use `@PostFilter` instead of row-level data isolation.
11. **Guard against AOP self-invocation** and private/final/interception mismatches; verify via integration tests through Spring-managed beans.
12. **Manage SecurityContext across async/thread boundaries** explicitly; never copy raw tokens into long-lived jobs.
13. **Respect exp/revocation/caching**; AS outages must never produce authenticated success.
14. **For DPoP/mTLS-bound tokens**, separate proof/certificate verification must precede method calls.
15. **Minimize PII/logging**; do not return/log full principal attributes without purpose.
16. **Test across layers**: policy bean unit tests, method proxies, MockMvc `opaqueToken()`, and HTTP introspection mock AS.

### Review questions

**1. Is having `SCOPE_orders:read` enough to read `/orders/99`?**  
No. You must verify the principal/tenant has permission for order `99`; scope is only one condition.

**2. In `@PreAuthorize`, how do `principal` and `authentication` differ?**  
`authentication` is the full Spring Security `Authentication`; `principal` is the subject inside authentication, which in the opaque-token pipeline is usually `OAuth2AuthenticatedPrincipal`.

**3. Does `@AuthenticationPrincipal` on a service method parameter auto-inject the principal when called from Java?**  
No. The Spring MVC argument resolver typically handles this annotation in Controllers; services need intentionally passed security context/actors and method security interceptors.

**4. Why is `this.securedMethod()` dangerous?**  
It may bypass the Spring AOP proxy; `@PreAuthorize` on the target method may not run. Structure bean boundaries and verify via integration tests.

**5. When should `@PostAuthorize` be used?**  
When permission must depend on the **returned object** and the method executes no dangerous side effects prior to denial. For writes, prefer pre-authorization and atomic DB predicates.

**6. Is `@WithMockUser` equivalent to opaque-token authentication?**  
No. It typically creates `UserDetails`-based authentication, which can lack `OAuth2AuthenticatedPrincipal` and introspection metadata. `opaqueToken()` creates a closer fixture for authorization tests, though it still does not call AS.

**7. Does `@PreAuthorize` automatically notice a just-revoked token when RS caches active metadata?**  
No. Method security uses the current `Authentication`; freshness depends on the designed TTL/invalidation or revalidation.

**8. If AS returns `cnf.jkt`, does method security check the DPoP proof automatically?**  
No. Token binding must be verified at the appropriate request authentication middleware; annotations only inspect authentication/authorities afterward.

**Core takeaway:** **The principal in method security is the authenticated input deciding *who may perform which operation on which resource***. With opaque tokens, metadata comes from **AS introspection**; method security uses `Authentication` and `OAuth2AuthenticatedPrincipal` in `SecurityContext` to verify **scope, subject, tenant, and object permissions**. Making policy truly effective requires **`@EnableMethodSecurity`, Spring AOP interception on the actual call path, trusted policy beans, safe queries/transactions, and tests proving no bypass**. Defense must still include **audience, expiration, revocation, cache freshness, privacy, and DPoP/mTLS where applicable**.

### Standards and Spring Security references

- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — Opaque Token Resource Server (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — Testing OAuth2](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security API — OAuth2AuthenticatedPrincipal](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/core/OAuth2AuthenticatedPrincipal.html)
- [Spring Security API — OpaqueTokenIntrospector](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html)
- [Spring Security API — EnableMethodSecurity](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/config/annotation/method/configuration/EnableMethodSecurity.html)
- [Spring Security API — PreAuthorize](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/access/prepost/PreAuthorize.html)
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
