# Testing Filter Chains

## 1. Problem: green tests yet which filter does a real request go through?

A Spring Boot application has an order-reading API:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_test_read_42
```

The application uses **Spring Security Resource Server** and **OAuth 2.0 opaque access tokens**. The Resource Server (RS) uses **RFC 7662 token introspection** to query the Authorization Server (AS); then it maps the principal and checks issuer/audience, scope, expiration, and permissions on the order.

A developer has a test:

```java
mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken()))
    .andExpect(status().isOk());
```

The test PASSes, yet **has not proven**:

- The real `Authorization: Bearer ...` header is extracted and verified.
- `BearerTokenAuthenticationFilter` calls the right `OpaqueTokenIntrospector` and AS.
- The route enters the **right SecurityFilterChain** rather than a permissive chain or no chain at all.
- Expired/revoked or wrong-audience tokens are blocked with **401** and a Bearer challenge.
- Valid tokens lacking `orders.read` are denied **403**.
- The filter chain does not skip tenant/object authorization or let side effects run after 401.
- AS timeouts are not misinterpreted as expired tokens or fail-open.

**Spring Security Test's `opaqueToken()` supplies a mock principal for authorization tests, not evidence that real HTTP introspection occurred.**

The **“Testing Filter Chains”** lesson belongs to the **“Testing Spring Security”** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. The module aims to understand how opaque tokens differ from JWT, Resource Server verification via introspection, scope, audience, expiration, revocation, caching, and fault tolerance. This lesson turns those conditions into a **Spring Servlet security pipeline test suite** capable of catching misconfigurations.

**Message:** There must be **tests sending real Bearer headers through the filter chain**, alongside unit tests and mock-principal tests.

## 2. HTTP processing model through Spring Security filters

```mermaid
flowchart TD
    C[HTTP request] --> D[Servlet Filter registration]
    D --> P[DelegatingFilterProxy]
    P --> X[FilterChainProxy]
    X --> Q{First matching SecurityFilterChain}
    Q -->|Orders API| O[Orders bearer authentication]
    Q -->|Fallback| F[Fallback deny-by-default]
    Q -->|No chain matches| U[No Spring Security chain protection]
    O --> B[BearerTokenAuthenticationFilter]
    B --> I[OpaqueTokenIntrospector / AS]
    I --> S[Authenticated SecurityContext]
    S --> A[AuthorizationFilter]
    A --> M[Controller and business policy]
```

The diagram is a **conceptual flow**, not the complete list/order of actual filters. Spring also includes filters handling security context, exceptions, headers, CORS, CSRF, anonymous authentication, and various redispatch/async cases depending on configuration and version.

**Core questions:** which chain does `/api/orders/42` match, where is the token extracted from, who verifies it, who decides permissions, and is the Controller called or not?

## 3. Distinguishing easily confused components

| Component | Main job | Required tests |
| --- | --- | --- |
| `DelegatingFilterProxy` | Links Servlet container to the Spring security filter bean | Test filters are actually registered |
| `FilterChainProxy` | Picks chain based on request matchers | Test chain selection/priority |
| `SecurityFilterChain` | Group of security filters for a request domain | Test matcher, default policy |
| `BearerTokenAuthenticationFilter` | Extracts Bearer token and starts authentication flow | Header syntax, invalid token |
| `OpaqueTokenIntrospector` | Verifies via introspection and returns principal | RFC 7662 active/metadata/errors |
| `SecurityContext` | Holds authenticated principal in request scope | No context leak between requests |
| `AuthorizationFilter` | Enforces request authorization rules | 401/403, scope/HTTP methods |
| `ExceptionTranslationFilter` | Converts security exceptions to entry point/denied handler | Status, `WWW-Authenticate` |
| `@PreAuthorize` | Method authorization if enabled and proxy called | Tenant/object/action checks |

**Having a SecurityFilterChain bean does not mean every URL falls under that chain.** If `securityMatcher("/api/**")` misses `/internal/**` and there is no fallback, out-of-scope paths may remain unprotected by Spring Security.

**A 401 returned by a gateway does not prove the Spring filter ran.** Tests must make clear whether responses originated at the gateway, Servlet filter, method security, or business policy.

## 4. First-match semantics with multiple chains

`FilterChainProxy` uses the **first matching chain**; it does not combine multiple chains to accumulate rules:

```text
Chain @Order(1): /api/admin/**
Chain @Order(2): /api/**
Chain @Order(3): fallback

GET /api/admin/users -> admin chain
GET /api/orders/42   -> API chain
GET /health/live     -> fallback chain
```

If `/api/**` is ordered ahead of `/api/admin/**`, the admin chain might never be selected for admin routes. **Tests must check that ordinary users cannot call admin endpoints**, not just that valid admins receive 200.

**`securityMatcher` decides whether the chain is selected**, whereas `requestMatchers` inside `authorizeHttpRequests` only decides authorization **after the request has entered that chain**. `anyRequest()` is the catch-all rule **within the chain's scope**, not protecting URLs outside the matcher.

## 5. Opaque token authentication flow through the Bearer filter

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant F as BearerTokenAuthenticationFilter
    participant M as AuthenticationManager
    participant I as OpaqueTokenIntrospector
    participant A as Trusted Authorization Server
    participant Z as Authorization and business rules
    C->>F: Authorization Bearer T1
    F->>M: Authenticate bearer credential
    M->>I: introspect(T1)
    I->>A: POST /introspect with RS caller identity
    A-->>I: HTTP 200 plus active/claims
    I-->>M: Verified principal / authorities
    M-->>F: Authenticated context
    F->>Z: Continue protected request
    Z-->>C: Allowed or forbidden
```

Per RFC 7662, a successful response must contain Boolean `active`. `iss`, `aud`, `scope`, `sub`, and `exp` are optional per RFC yet **may be required by the AS–RS contract**. Spring's filter does not automatically enforce every application-specific issuer/audience/tenant policy; matching validators/decorators/authorizations are required.

An AS `{"active":false}` must lead to authentication failure, creating no principal. AS timeouts **do not prove a token is inactive**, yet the RS must still withhold permissions without a trusted result.

## 6. Which test layer proves what?

| Test layer | Needed to | Insufficient to prove |
| --- | --- | --- |
| Unit policy test | `iss`, `aud`, `exp`, scope, tenant functions | Actual HTTP/security chain |
| `MockMvc + opaqueToken()` | `hasAuthority`/method/Controller rules, principal mapping | Bearer filter/AS calls |
| `MockMvc + Bearer header + fake introspector` | Token extraction, chain choice, 401/403 | AS HTTP RFC 7662 wire contract |
| `MockMvc + Bearer header + HTTP AS stub` | Spring introspection HTTP transport, parser, caller credentials | AS authoritative grant state |
| AS+RS integration test | Issue→introspect→revoke→API | Multi-node/region propagation |
| Distributed/fault tests | Cache TTL, event races, replica lag/outage | Unsimulated failure modes |

A green test at a shallow layer **does not replace tests at deeper layers**. `opaqueToken()` cuts AS dependency in authorization tests, which is precisely why it can **skip HTTP token validation that needs separate testing**.

## 7. Dependencies and test environment

Spring Boot 3.x / Spring Security 6.x Servlet MVC example with Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

The snippet above covers dependencies only, excluding Boot plugin/BOM/Java toolchain. In this lesson, tests use Java 17. To test real HTTP introspection, use a **test AS/WireMock/MockWebServer** on a test address; never use production users' Bearer tokens or put RS client secrets into CI logs.

## 8. API protection model and explicit fallback

Resource Server has an orders API, one public endpoint inside the API, and live health:

```text
/api/public/ping              -> public
/api/orders/{id} GET          -> SCOPE_orders.read
/api/orders/{id} POST         -> SCOPE_orders.write
/api/unlisted                 -> deny
/health/live                  -> public via fallback
/internal/admin               -> deny via fallback
```

**Both positive and negative paths must be tested**, since a missing fallback can expose `/internal/admin`, while missing `denyAll` can expose new routes unintentionally. If a dedicated admin API is added, the specific admin chain must precede the general `/api/**` chain.

## 9. Java: configuring two SecurityFilterChains for meaningful tests

Illustrative **Spring Security 6.x Servlet** configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

  @Bean
  @Order(1)
  SecurityFilterChain apiChain(
      HttpSecurity http,
      OpaqueTokenIntrospector introspector) throws Exception {

    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/public/ping").permitAll()
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)))
        .build();
  }

  @Bean
  @Order(2)
  SecurityFilterChain fallbackChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health/live").permitAll()
            .anyRequest().denyAll())
        .build();
  }
}
```

**Assumptions to test:**

1. API chain matches `/api/orders/42` and runs before fallback.
2. `/api/public/ping` is permitted **when no Bearer token is sent**, yet an invalid attached token can still be rejected by the Bearer filter.
3. `/api/missing` is not opened thanks to `anyRequest().denyAll()`.
4. `/internal/admin` is denied by fallback, not sitting outside all chains.
5. `csrf.disable()` illustrates only a **stateless header-authenticated API**, unsuitable if the API also uses cookie-authenticated browser sessions.
6. `get("/api/orders/42")` with right scope still must pass **object authorization** in service/controller.
7. With multiple security chains, if fallback uses `denyAll` without an authentication mechanism, the exact 401/403 response may vary by entry point; **the primary invariant is no 2xx and Controller does not run**.

If implementing a dedicated admin chain, add `@Order(0)` with `securityMatcher("/api/admin/**")` and stricter policy. **Test which chain is selected**, not just the response payload.

## 10. `permitAll` does not mean skipping all filters

A public endpoint:

```http
GET /api/public/ping HTTP/1.1
Host: orders.example.test
```

can return 200 due to the `permitAll` rule.

Yet if the request carries an invalid token:

```http
GET /api/public/ping HTTP/1.1
Host: orders.example.test
Authorization: Bearer bad-test-token
```

**BearerTokenAuthenticationFilter** may still attempt to authenticate the presented token before permitAll authorization runs; the request may return 401. These two behaviors **do not contradict each other**.

**Minimum tests:**

| Request to public API | Expectation to clarify |
| --- | --- |
| No Authorization | `permitAll` allows |
| Active Bearer token | Allows if authentication succeeds |
| Invalid Bearer token | May return 401 due to authentication failure |
| Malformed Bearer syntax | May return 400/401 per resolver/entry point |
| CORS preflight without auth | Must not require token for OPTIONS preflight |

If product requirements demand public routes **ignore Bearer tokens even when invalid**, design a **separate chain or custom token resolver policy** and review security implications rather than expecting `permitAll` to exempt all authentication.

**Never use `web.ignoring()` indiscriminately** to “fix” public tests: bypassing all security filters can drop security headers, CORS integration, and intended protections.

## 11. BearerTokenResolver: testing token source and syntax

A standard request sends:

```http
Authorization: Bearer otk_example_T1
```

The filter must **pass the exact token value** to the introspector. Tests should cover:

- Missing `Authorization`.
- `Authorization: Bearer` missing token value.
- Syntactically valid Bearer header yet unknown token.
- Token strings differing in **case**; raw opaque tokens must not be lowercased.
- `Authorization: Basic ...` is not treated as a Bearer token.
- Sending both Bearer header and `access_token` query per resolver policy.
- Two or more Authorization headers, headers with invalid whitespace/control characters.
- Custom `BearerTokenResolver` if configured by the application (gateway or WebSocket handshakes).

**Never pass raw tokens as URL query parameters for normal APIs**. RFC 6750 mentions certain conditional transport methods yet discourages query-string tokens since they leak via logs, history, and referrers.

**A test merely confirming the Controller can read a header does not prove authentication.** When using a fake introspector, assert it was called with the **exact synthetic raw token**, unmodified.

## 12. Authentication state differs from authorization

| Input | Authentication | Authorization | HTTP per Bearer profile |
| --- | --- | --- | --- |
| No token, protected GET | Absent | Not evaluated | Usually 401 + Bearer challenge |
| Revoked Bearer token | Failed | Does not run | 401 `invalid_token` |
| Expired Bearer token | Failed | Does not run | 401 `invalid_token` |
| `active:true` yet wrong issuer/audience | Invalid for RS | Does not run | Usually 401 |
| Active token `orders.read`, GET orders | Succeeded | Meets route scope | May be 200 if object rights pass |
| Active token `orders.read`, POST orders | Succeeded | Missing `orders.write` | 403; `insufficient_scope` when appropriate |
| Active token, right scope, order belongs to other user | Succeeded | Business denied | 403/404 per app policy |
| AS introspection timeout | Could not verify | Do not grant access | Fail closed; 503 if matching handler exists |
| Active token yet invalid DPoP proof | Failed per bound profile | Does not run | Reject per token scheme |

**RFC 7662 introspection HTTP 200 + `{"active":false}` is an unsuccessful verification outcome**, not HTTP 200 for the protected API. Moreover, HTTP 401 from the AS when **RS caller secret is wrong** does not mean the user's access token expired.

**Do not use a test where a revoked token gets 403 for missing scope as proof of revocation.** The token must be proven valid for the route **before revocation**, then rejected by authentication after revocation.

## 13. Fixture set needed to test the chain

Name mock tokens clearly:

| Test token | Fake/AS state | Authorities | Goal |
| --- | --- | --- | --- |
| `test-read` | active | `SCOPE_orders.read` | GET success |
| `test-write` | active | `SCOPE_orders.write` | POST success |
| `test-revoked` | inactive/revoked | No principal | 401 |
| `test-expired` | expired | No principal | 401 |
| `test-unknown` | unknown | No principal | 401 |
| `test-wrong-aud` | AS active, audience=billing | RS validator rejects | 401 |
| `test-wrong-iss` | AS active, untrusted issuer | RS validator rejects | 401 |
| `test-wrong-scope` | active, `SCOPE_billing.read` | Wrong route scope | 403 |
| `test-other-owner` | active, orders scope | Owner mismatch | 403/404 |
| `test-timeout` | AS unavailable | No verification result | Fail closed |
| `test-dpop` | active, bound `cnf.jkt` | Per DPoP profile | Sender-binding negative tests |

**Fixture `test-read` must have properly owned order data**; if HTTP GET fails because the order does not exist or the user is not the owner, you are not measuring the chain properly.

**Include an independent control token U** in revocation tests: if after revoking T every token returns 401 due to an AS outage, a naive “T was rejected” test would PASS falsely.

## 14. Convenient authorization tests with `opaqueToken()`

Spring Security Test provides `SecurityMockMvcRequestPostProcessors.opaqueToken()`:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

To test scope permissions, **explicitly specify authorities** instead of leaving default principals/authorities ambiguous:

```java
mockMvc.perform(get("/api/orders/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_billing.read"))))
    .andExpect(status().isForbidden());
```

In this test, `opaqueToken()` creates an `Authentication` shaped like an opaque token **without sending a real Bearer header or making an HTTP call to the AS**. It fits testing **authorize rules** yet may bypass token extraction/introspection.

**Never report this test as “AS introspection end-to-end PASS”.**

## 15. `@WithMockUser` and `jwt()` do not replace `opaqueToken()`

Different test helpers:

| Test helper | Data created | Fits |
| --- | --- | --- |
| `@WithMockUser` | Fake user/password-like `Authentication` | General method/role authorization |
| `opaqueToken()` | Fake opaque-token OAuth2 `Authentication` | Opaque RS scope/principal authorization |
| `jwt()` | Fake JWT-based `Authentication` | JWT Resource Server rules/claim mapping |
| Bearer HTTP header + real/fake introspector | Traverses RS Bearer filter | Authentication/chain integration |

If the app uses opaque introspection yet tests with `jwt()`, a `hasAuthority("SCOPE_orders.read")` test can still PASS because authorities look the same. **That does not prove opaque token configuration is properly used in production.**

Likewise, `@WithMockUser(roles="ADMIN")` may make a route pass in tests even though the AS never supplies `ROLE_ADMIN`. **Do not infer mapping from OAuth scopes to Spring roles** without an explicit policy.

To test principal claims such as `sub`, `iss`, `aud`, and tenant with `opaqueToken()`, construct the right attributes/authorities in the post-processor and test method-security rules. To test the **trustworthiness** of those claims, AS HTTP integration is required.

## 16. MockMvc must actually register Spring Security filters

A basic integration setup:

```java
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersHttpSecurityIntegrationTest {

  @Autowired MockMvc mockMvc;

  @Test
  void contextStartsWithSecurityFilters() {
    // Các request assertions xuất hiện ở mục tiếp theo.
  }
}
```

**`@AutoConfigureMockMvc` integrates Servlet filters by default when configured normally**. If a test uses `@AutoConfigureMockMvc(addFilters = false)`, or manually builds `MockMvcBuilders.standaloneSetup(controller)` without applying Spring Security, requests can enter Controllers **without passing through the security chain**.

With `MockMvcBuilders.webAppContextSetup(context)`, use:

```java
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;

MockMvc mockMvc = MockMvcBuilders.webAppContextSetup(context)
    .apply(springSecurity())
    .build();
```

This is a **snippet**, needing `MockMvcBuilders`/`WebApplicationContext`/test setup imports. With `@WebMvcTest` slices, ensure the **real security config is imported** or tests must explicitly state they check only the MVC slice, rather than concluding all application chains are present.

**First setup check:** a protected GET without a token must be blocked, and the fake introspector must be called when a Bearer header is present. Otherwise, **do not declare filter-chain tests PASS**, even if all business assertions are green.

## 17. Fake introspector: testing filter extraction without calling AS

A fake `OpaqueTokenIntrospector` is useful for **filter-chain integration tests** because it returns principals only for predefined synthetic tokens. When the Bearer filter extracts tokens improperly, the test rejects.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentLinkedQueue;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class FakeOrdersIntrospector implements OpaqueTokenIntrospector {

  // Chỉ synthetic tokens; không dùng access tokens thật.
  private final ConcurrentLinkedQueue<String> observed =
      new ConcurrentLinkedQueue<>();
  private final Clock clock;

  public FakeOrdersIntrospector(Clock clock) {
    this.clock = clock;
  }

  public void clearCalls() {
    observed.clear();
  }

  public List<String> calls() {
    return List.copyOf(observed);
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String token) {
    observed.add(token);

    if ("test-revoked".equals(token)
        || "test-expired".equals(token)
        || "test-unknown".equals(token)) {
      throw new BadOpaqueTokenException("Inactive synthetic token");
    }

    if ("test-read".equals(token)) {
      return principal("orders.read");
    }
    if ("test-write".equals(token)) {
      return principal("orders.write");
    }
    if ("test-wrong-scope".equals(token)) {
      return principal("billing.read");
    }

    throw new BadOpaqueTokenException("Unknown synthetic token");
  }

  private OAuth2AuthenticatedPrincipal principal(String scope) {
    return new DefaultOAuth2AuthenticatedPrincipal(
        "test-user-17",
        Map.of(
            "sub", "test-user-17",
            "iss", "https://auth.example.test",
            "aud", List.of("https://orders.example.test"),
            "scope", scope,
            "exp", Instant.now(clock).plusSeconds(600)),
        List.of(new SimpleGrantedAuthority("SCOPE_" + scope)));
  }
}
```

**Intentional limits:**

- The fake has no HTTP, Client authentication, actual AS active state, or revocation store.
- The fake returns principals with pre-built attributes/authorities; **it does not test real AS JSON mapping**.
- `observed` records token values solely because these are **synthetic credentials in unit/integration tests**; **never do this in production logs**.
- `test-revoked` is always invalid; testing **before→after state transitions** needs a stateful fake or real test AS.
- Illustrative `exp` is generated dynamically at introspection time, so **it is unsuitable for testing expiry boundaries**. Use `Clock.fixed` and fixed expirations when testing TTL/expiry.

What the test proves is: **when a real request carries a Bearer header, Spring passed the raw token to the fake bean** and processed it into a principal or authentication failure. Never claim this fake proves RFC 7662.

## 18. Test configuration: register the fake bean only in tests

```java
import java.time.Clock;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration
public class FakeIntrospectorTestConfiguration {
  @Bean
  @Primary
  FakeOrdersIntrospector fakeOrdersIntrospector() {
    return new FakeOrdersIntrospector(Clock.systemUTC());
  }
}
```

Test context:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(FakeIntrospectorTestConfiguration.class)
class OrdersFilterChainIT {

  @Autowired MockMvc mvc;
  @Autowired FakeOrdersIntrospector fake;

  @BeforeEach
  void clearFake() {
    fake.clearCalls();
  }

  // HTTP assertions ở phần tiếp theo.
}
```

`@Primary` only matters when Spring **resolves dependency injection** by type; if the production chain directly wires another instance/bean, the fake might **not be used**. Hence tests must assert `fake.calls()` after requests.

**Never declare two `@Primary OpaqueTokenIntrospector` beans simultaneously**. In real applications, pick `@Qualifier` or controlled test bean overrides when multiple beans exist; ensure the fake exists only on the test classpath/profile and cannot be activated by Clients in production.

## 19. MockMvc: HTTP Bearer header and asserting the fake was called

Add tests to `OrdersFilterChainIT` from the previous section:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;

@Test
void readTokenCallsActualBearerFilter() throws Exception {
  mvc.perform(get("/api/orders/42")
          .header(HttpHeaders.AUTHORIZATION, "Bearer test-read"))
      .andExpect(status().isOk());

  assertThat(fake.calls()).containsExactly("test-read");
}

@Test
void missingBearerIsRejectedBeforeController() throws Exception {
  mvc.perform(get("/api/orders/42"))
      .andExpect(status().isUnauthorized());

  assertThat(fake.calls()).isEmpty();
}

@Test
void invalidBearerCallsFakeAndGetsRejected() throws Exception {
  mvc.perform(get("/api/orders/42")
          .header(HttpHeaders.AUTHORIZATION, "Bearer test-revoked"))
      .andExpect(status().isUnauthorized());

  assertThat(fake.calls()).containsExactly("test-revoked");
}
```

These are **method snippets** to add inside a test class, not a standalone Java file with top-level `@Test`. Furthermore, it assumes a Controller fixture returns 200 for `/api/orders/42` when the user is permitted to read; if the controller is missing or object policy blocks, the response will differ and **the test must fix the fixture**, never drop security assertions.

If `fake.calls()` is empty when a Bearer header was sent, suspect:

- Wrong `SecurityFilterChain` selected.
- Bearer filter not included in MockMvc.
- `@AutoConfigureMockMvc(addFilters=false)` or standalone setup.
- Chain using another introspector/AuthenticationManager.
- Earlier gateway/filter blocked or rewrote the header.

**Verifying both 401 and fake call count** catches cases where an arbitrary 401 hides the fact that the Bearer filter itself never ran.

## 20. Testing that Controller/repository do not run after authentication failure

Do not assert HTTP status alone. A revoked token must not trigger:

- Database writes or refunds.
- Message queue events or “success” business audit actions.
- File exports.
- Queries on another tenant's data.
- Side-effecting emails/background jobs.

A test Controller/service can install a **test-only spy/counter**:

```java
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
class TestOrderController {
  static final AtomicInteger calls = new AtomicInteger();

  @GetMapping("/{orderId}")
  String getOrder(@PathVariable String orderId) {
    calls.incrementAndGet();
    return "test-order-" + orderId;
  }
}
```

In the test:

```java
TestOrderController.calls.set(0);
// Call revoked synthetic token through MockMvc:
mvc.perform(get("/api/orders/42")
        .header(HttpHeaders.AUTHORIZATION, "Bearer test-revoked"))
    .andExpect(status().isUnauthorized());
assertThat(TestOrderController.calls.get()).isZero();
```

**This only illustrates a test technique**, not recommending static mutable counters in production Controllers. Parallel tests could contend on counters; prefer test spies/mock service fixtures or isolated contexts with proper lifecycle resets.

For scope/tenant/object denials, assert **business write paths do not run**; if object permissions are checked only after reading a row, repository reads may still run in a controlled way, so distinguish **read-for-authorization** from **forbidden side effects**.

## 21. Filter chain selection: testing every URL layer and HTTP method

For the two chains in section 9, test at minimum:

| Request | Expected chain | Expectation |
| --- | --- | --- |
| GET `/api/orders/42` | API | Requires `orders.read` |
| POST `/api/orders/42` | API | Requires `orders.write` |
| DELETE `/api/orders/42` | API | `denyAll` if no rule declared |
| GET `/api/public/ping` | API | Public without token |
| GET `/api/unknown` | API | `denyAll` |
| GET `/health/live` | Fallback | `permitAll` |
| GET `/internal/admin` | Fallback | `denyAll` |
| GET `/api/admin/users` | API (this sample) | `denyAll`; if dedicated admin chain exists, must match admin chain |
| GET `/api/orders/42/` | Depends on route/path matching | No auth bypass |
| GET `/api/orders/%2e%2e/admin` | Container normalization | No auth bypass via encoded paths |

**Encoded/normalized paths depend on Servlet container, firewall, and matcher version.** Do not rely solely on MockMvc if production reverse proxies/servlet paths normalize differently; add tests through a real web server when path-normalization boundaries are high risk.

### Inspecting chain matchers directly (as needed)

One can use the `FilterChainProxy`/`SecurityFilterChain` beans to inspect chain lists and matchers in integration tests. However, **testing `chain.matches(mockRequest)` directly does not prove full HTTP requests traverse the filters**, because context path, servlet path, and firewall normalization can differ. Use it as a supplement, not a replacement for MockMvc/real-server integration.

**Do not just check bean names or chain counts.** Chains may exist yet have wrong `@Order`, broad matchers shadowing narrow ones, or critical chains disabled by a test profile.

## 22. RFC 6750: asserting Bearer challenges at the right time

When a request lacks a token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
```

When a token is sent yet rejected by the AS/validator:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
```

When a token is valid yet lacks the required scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

Exact headers (realm, scope, and error_description) depend on configuration and contain optional fields. Tests should verify **status + Bearer scheme + error code when contract requires**, without depending on non-essential challenge parameter ordering.

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

mvc.perform(get("/api/orders/42")
        .header(HttpHeaders.AUTHORIZATION, "Bearer test-revoked"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        HttpHeaders.WWW_AUTHENTICATE, containsString("invalid_token")));
```

**Never send raw tokens, refresh tokens, or introspection caller secrets in `error_description` or JSON error bodies.** From `active:false`, never infer “token expired” alone to disclose internal AS state.

## 23. Testing 403: scope, tenant, and object policies are not revoked tokens

Spring scopes typically map:

```text
scope: "orders.read"
-> GrantedAuthority("SCOPE_orders.read")
```

Rule `hasAuthority("SCOPE_orders.write")` must reject a token having only `SCOPE_orders.read` when calling POST.

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

mvc.perform(post("/api/orders/42")
        .header(HttpHeaders.AUTHORIZATION, "Bearer test-read"))
    .andExpect(status().isForbidden());

assertThat(fake.calls()).containsExactly("test-read");
```

In a **stateless API with CSRF disabled** per the example, this 403 outcome is explained by the **authority rule**, not a missing CSRF token. When CSRF protection is enabled, POST missing a CSRF token can be denied **before reaching authorization**, causing “missing scope” tests to PASS falsely. Supply a CSRF test token when isolating scope decisions, and keep a separate test proving CSRF protection.

A user with `orders.read` can still be denied if the order belongs to another user or tenant. Do not attach `insufficient_scope` to every business object failure when missing scope was not the cause.

**Revocation tests** must include a positive control 200 before revocation and 401 after revocation; if the token already returned 403 for missing scope from the start, the test proves nothing about revocation.

## 24. Testing Principal and SecurityContext: no user leaks between requests

Dangerous bugs:

- Singletons/ThreadLocals retaining tenant/principal from an earlier request.
- Tests using global static `SecurityContextHolder` without clearing.
- Async tasks using the wrong user context.
- Controllers trusting `X-User-ID` headers instead of the verified principal.
- Custom authentication filters constructing `Authentication` even when introspection returned inactive.

A sequential test:

```text
Request A: Bearer test-read      -> authentication user-A
Request B: no Authorization      -> must be anonymous/unauthenticated
Request C: Bearer test-revoked   -> must not inherit user-A
Request D: Bearer test-write     -> authentication user-B (if fixture defines)
```

If requests B/C can still read A's data, there may be a `SecurityContext` leak, wrong user-keyed cache, or test setup retaining security context across requests.

**`MockMvc` processes mock requests in-process**, making it useful for catching several bugs, yet thread scheduling/async/reactive contexts differ from production. For WebFlux use **`WebTestClient` + reactive Spring Security context**, never applying Servlet tests directly to reactive apps.

## 25. HTTP introspection stub: testing the real RS→AS path

A fake introspector shows the filter is wired properly, yet does not test **HTTP requests to the AS**. When needing to test OAuth 2.0 introspection, run an **AS stub** (e.g., WireMock or MockWebServer) and let the RS use the **real introspector**.

```mermaid
sequenceDiagram
    autonumber
    participant T as Integration test
    participant F as Spring FilterChain
    participant I as Real OpaqueTokenIntrospector
    participant A as Stub AS HTTP server
    participant C as Orders controller/service
    T->>F: GET /api/orders/42 Bearer test-token
    F->>I: introspect(test-token)
    I->>A: POST /oauth2/introspect + RS caller auth
    A-->>I: HTTP 200 JSON active=true
    I-->>F: Validated principal and authorities
    F->>C: Authenticated request
    C-->>T: 200 if route/object checks pass
    T->>F: GET /api/orders/42 Bearer inactive
    F->>I: introspect(inactive)
    I->>A: POST /oauth2/introspect
    A-->>I: HTTP 200 JSON active=false
    I--xF: Bad/invalid opaque token
    F-->>T: 401 Bearer invalid_token
```

Tests must assert both directions:

1. RS sends `POST` to the **exact introspection URI**.
2. HTTP body uses `application/x-www-form-urlencoded` containing `token`; `token_type_hint`, if sent by the implementation, is only a hint.
3. AS caller authentication is sent over a trusted channel using an AS-supported method, such as Basic credentials dedicated to the RS.
4. `active:true` creates a principal per exact metadata/authority mapping.
5. `active:false` creates no principal and the protected request gets Bearer `invalid_token`.
6. Malformed AS responses, HTTP 429/5xx, timeouts/TLS errors **never become an authenticated principal**.
7. Never log raw tokens or Basic secrets from HTTP recorders.

**An AS stub does not prove the real AS token store changes on revocation**, unless the fixture has its own state machine. Testing RFC 7009 revocation needs a **dedicated AS integration test**.

## 26. WireMock-style stub example: active and inactive

Java snippet using **illustrative WireMock API** (without declared dependency/imports or test server lifecycle):

```java
// Pseudocode theo WireMock DSL; names/overloads cần khớp version.
stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withHeader("Content-Type", containing("application/x-www-form-urlencoded"))
    .withRequestBody(containing("token=test-read"))
    .willReturn(okJson("""
        {
          "active": true,
          "iss": "https://auth.example.test",
          "aud": ["https://orders.example.test"],
          "sub": "test-user-17",
          "scope": "orders.read",
          "exp": 2000000600
        }
        """)));

stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=test-revoked"))
    .willReturn(okJson("""
        { "active": false }
        """)));
```

**Notes before use:**

- `exp=2000000600` is only a **test timestamp**; set it in the future relative to the **test clock** or build fixtures dynamically so it does not expire when CI runs at another time.
- Use exact form-urlencoded matchers when testing the parser, **not just `containing("token=...")`**, if tokens contain characters needing URL encoding.
- The stub should check **RS caller authentication** without printing raw `Authorization: Basic ...`; WireMock request journals must be restricted/redacted.
- Never use a **fake `@Primary OpaqueTokenIntrospector`** and a real introspector simultaneously in one test and think real HTTP was called.
- Real introspectors may use `RestClient`/`RestOperations` depending on Spring version; test timeouts must be configured on the **exact HTTP client used by production**.
- `okJson`/DSL behavior depends on WireMock version; treat this as a stub configuration pattern, not a standalone runnable Java class.

Example Spring Boot properties pointing to test AS:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: http://127.0.0.1:18089/oauth2/introspect
          client-id: test-rs-orders
          client-secret: synthetic-test-only-secret
```

**`http://127.0.0.1` is for localhost test stubs only**; production must use an **HTTPS AS endpoint with certificate validation**. Test URIs/ports can be injected dynamically (e.g., `@DynamicPropertySource`) so parallel CI runs avoid port conflicts.

## 27. AS–RS contract: checking `active` and metadata of the right resource

Per RFC 7662, success:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "test-user-17",
  "exp": 2000000600
}
```

**`active` is mandatory per RFC 7662.** Remaining fields are optional per the standard yet may be **mandatory in the AS–RS contract**, especially issuer, audience, and expiry for the orders system.

Test scenarios:

| AS body | RS expectation under mandatory `iss/aud/exp` policy |
| --- | --- |
| `{"active":false}` | Reject; no further metadata needed |
| `{"active":true, ...valid fields...}` | May authenticate |
| `{}` | Contract violation; reject |
| `{"active":"true"}` | Wrong type; reject |
| `active:true` missing issuer | Reject when contract requires |
| `active:true` missing audience | Reject, do not fill in orders automatically |
| `active:true` with audience=billing | Reject even if scope has `orders.read` |
| `active:true` missing exp | Reject or conservative policy per AS–RS contract |
| `active:true` past exp | Reject per expiry policy |
| `active:true` yet scope `billing.read` | Authentication may pass; GET orders route returns 403 |

**Default Spring opaque introspection does not know every validation rule of your app.** If policy mandates issuer/audience/exp, write a **custom `OpaqueTokenIntrospector` decorator** or trusted verification layer and test it through the filter.

Do not treat `client_id` as a user ID or query orders using `sub` without an issuer namespace; two tokens sharing `sub` from different issuers are not automatically the same user.

## 28. Writing an introspector decorator and verifying it gets called

A decorator to enforce resource policy:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class OrdersPolicyIntrospector implements OpaqueTokenIntrospector {

  private final OpaqueTokenIntrospector delegate;
  private final Clock clock;

  public OrdersPolicyIntrospector(OpaqueTokenIntrospector delegate, Clock clock) {
    this.delegate = delegate;
    this.clock = clock;
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String token) {
    OAuth2AuthenticatedPrincipal p = delegate.introspect(token);

    if (!"https://auth.example.test".equals(p.getAttribute("iss"))
        || !forOrders(p.getAttribute("aud"))
        || !validExpiry(p.getAttribute("exp"))) {
      throw new BadOpaqueTokenException(
          "Opaque access token violates resource policy");
    }
    return p; // Không tự thêm scope/role chưa có trong trusted metadata.
  }

  private static boolean forOrders(Object value) {
    return (value instanceof String one
                && one.equals("https://orders.example.test"))
        || (value instanceof Collection<?> many
                && many.contains("https://orders.example.test"));
  }

  private boolean validExpiry(Object value) {
    final Instant expiry;
    try {
      if (value instanceof Instant instant) {
        expiry = instant;
      } else if (value instanceof Number seconds) {
        // Ví dụ chỉ nhận NumericDate nguyên giây theo contract.
        long count = new java.math.BigDecimal(
            seconds.toString()).longValueExact();
        expiry = Instant.ofEpochSecond(count);
      } else {
        return false;
      }
    } catch (NumberFormatException
             | ArithmeticException
             | java.time.DateTimeException invalid) {
      return false;
    }
    return expiry.isAfter(clock.instant());
  }
}
```

Code needs to handle fractional timestamps if the AS contract allows, multi-issuer trust registries, and dedicated sender binding. **This sample only illustrates orders token policy**, not a production-complete OAuth verifier.

**What tests must catch:** if the `OrdersPolicyIntrospector` bean is created yet `SecurityFilterChain` still injects the plain delegate, an `aud=billing` token could pass through. Hence HTTP tests with an AS stub returning **active true yet wrong audience**, expecting authentication failure, are essential.

## 29. AS errors: fail-closed responses without misattributing causes

The system must separate:

```text
RFC7662 HTTP 200 active=false:
  token not active for context -> reject

AS HTTP 401 / 403:
  RS introspection caller authentication/authorization failure
  -> verification unavailable / operational error

AS HTTP 429, 5xx, timeout, TLS error:
  no trusted state -> fail closed
  -> do not cache inactive as if AS had replied
```

Spring does not necessarily map all network errors to 503 by default. The library may wrap errors in `OAuth2IntrospectionException`/`AuthenticationException` per version; if the application wants to distinguish **401 invalid_token** from **503 verification_unavailable**, **typed exception classification and handlers** before/outside the MVC Controller plus confirming tests are required.

**A `@ControllerAdvice` alone is unreliable** because Bearer authentication occurs in the filter pipeline prior to the controller.

Fault-injection tests:

- Connect timeout, read timeout, and **total request deadline**.
- AS returning HTTP 429/500/503.
- AS returning 200 yet malformed JSON body or missing `active`.
- AS returning 401 due to wrong **RS caller secret** (do not conclude user token expired).
- TLS certificate mismatch, never falling back to HTTP.
- HTTP client pool saturation and retry storms.
- Expired cache plus unavailable AS → **no infinite stale-active usage**.

**Tests must prove zero protected side effects**, and client-facing responses conform to the app's error contract, not merely `status != 200`.

## 30. Introspection cache: filter chain tests must account for staleness

When a cache wrapper wraps `OpaqueTokenIntrospector`:

```text
BearerTokenAuthenticationFilter
  -> caching introspector
       -> hit: previously validated principal metadata
       -> miss: trusted AS introspection
  -> resource-specific token policy
  -> route authorization
```

**Never place policy/expiry logic where a cached principal can be returned directly and skip validation**. If the cache stores already-verified principals, keys/metadata must match trust context, TTL, and policy version; request-specific checks (tenant/object, DPoP/mTLS proof) still run on every request.

Tests:

1. Token T active, AS returns `active:true`, RS caches positive.
2. Call T again and assert AS QPS drops (depending on cache design).
3. Revoke T at AS, confirm **authoritative AS state** changed.
4. Check requests with T on each RS pod within the **revocation staleness budget**.
5. After TTL/invalidation, must be rejected.
6. AS timeout after TTL **must not extend stale positives**.
7. `exp` shorter than TTL must be a **hard deadline**.
8. If an event arrives while an in-flight load is still active, never re-cache stale data past contract.
9. Unrelated token U remains active, avoiding false PASS from a system-wide AS outage.

**Cache keys should not key solely on `sub`**: one user can hold multiple opaque tokens with differing `exp`, scopes, audiences, and revocation states. Use HMAC token fingerprints and separate trust partitions per issuer/resource/policy.

## 31. Sender-constrained tokens: filter chain does not automatically check every proof

Tokens may require:

- **DPoP RFC 9449:** `Authorization: DPoP ...` + signed DPoP proof containing `jti`, `iat`, `htm`, `htu`, `ath`, and nonce when applicable, public-key binding `cnf.jkt`.
- **mTLS RFC 8705:** `cnf["x5t#S256"]` binding the token to the certificate of the **Client→RS TLS channel**.

**`OpaqueTokenIntrospector` receives only the token string** and thus does not automatically possess the request's HTTP method, URL, proof JWT, and authenticated peer certificate. If the profile requires sender binding, a **request/TLS-aware authentication layer** and specialized tests are required.

| State | Proof/certificate | Expectation |
| --- | --- | --- |
| Token active, valid DPoP proof | Valid signature, right URL/method/ath/nonce/jti | May authenticate |
| Token revoked, valid proof | Even with valid proof | Deny |
| Token active, wrong key proof | Mismatches `cnf.jkt` | Deny |
| Token active, replayed DPoP proof | `jti` already used | Deny within replay window |
| Token active, wrong mTLS peer cert | Thumbprint mismatch | Deny |
| Token active, gateway forwards client-forged `X-Client-Cert` | Never trust spoofed header | Deny |

**Never treat a Bearer-only request with fake `opaqueToken()` as a DPoP/mTLS test**, and never auto-downgrade sender-bound tokens when the system lacks a proof filter. Verify the **filter chain has a real verifier, placed correctly, and is never bypassed on cache hits**.

## 32. CSRF tests: do not confuse CSRF 403 with missing-scope 403

CSRF (Cross-Site Request Forgery) is a defense layer for **requests using credentials automatically sent by browsers**, typically cookies/sessions. For **stateless APIs using Bearer tokens solely in Authorization headers**, an app may choose to disable CSRF after evaluating the threat model.

In the section 9 chain, `csrf.disable()` causes a POST missing `orders.write` to return 403 due to the **authority rule**, not a missing CSRF token. Yet a BFF app with browser cookies/sessions must never copy `csrf.disable()` unconditionally:

```text
Cookie-authenticated BFF / browser form:
  POST /orders/42
  no CSRF token
  -> CSRF filter may deny before method/route authorization.

Bearer-only stateless API:
  POST /api/orders/42
  Bearer token active, orders.read only
  -> route authority missing orders.write -> 403.
```

With a CSRF-enabled chain, to test scope **independently**, use Spring Security Test:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

mockMvc.perform(post("/orders/42")
        .with(csrf())
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isForbidden());
```

This is a **different assumed route and chain** because `/api/**` in the example disabled CSRF. In CSRF tests:

1. `POST` without a CSRF token is denied per cookie-auth policy.
2. `POST` with a CSRF token yet missing scope is still denied.
3. `POST` with a CSRF token, valid authentication, and right scope can reach the business layer.
4. Never use `with(csrf())` to make an invalid Bearer token valid.
5. CSRF bypasses/exclusions apply only to reviewed routes/credentials.

**If a missing-scope 403 test PASSes solely because a CSRF token was missing, it is a false-positive authorization test.** Also assert introspector invocation/CSRF reason or supply a CSRF test token to isolate the cause.

## 33. CORS preflight: OPTIONS may not carry a Bearer token

Browsers can send a preflight:

```http
OPTIONS /api/orders/42 HTTP/1.1
Host: orders.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

This request **normally contains no Bearer token** from the actual API call. CORS must be processed before authentication challenges per policy; otherwise browsers may block requests even with valid access tokens.

Spring can integrate CORS via:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource apiCorsConfiguration() {
  CorsConfiguration cors = new CorsConfiguration();
  cors.setAllowedOrigins(List.of("https://app.example.test"));
  cors.setAllowedMethods(List.of("GET", "POST"));
  cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
  cors.setAllowCredentials(false); // Ví dụ: Bearer-header-only API.

  UrlBasedCorsConfigurationSource source =
      new UrlBasedCorsConfigurationSource();
  source.registerCorsConfiguration("/api/**", cors);
  return source;
}
```

Wire into the API chain:

```java
// Trong HttpSecurity builder khi dùng cấu hình CORS:
// .cors(org.springframework.security.config.Customizer.withDefaults())
```

**This is an illustrative CORS design**, needing alignment with Spring version, proxies/ingress, and actual frontend credentials. Never use `allowedOrigins("*")` with credentials or return `Access-Control-Allow-Origin` arbitrarily.

Test cases:

| Preflight/request | Expectation |
| --- | --- |
| OPTIONS allowed origin, allowed method/header | No Bearer token required; proper CORS response |
| OPTIONS unknown origin | Rejected per CORS policy, leaks no content |
| OPTIONS requesting unallowed method | Grants no CORS permission |
| Real GET without token | Protected route still 401 |
| Real GET revoked Bearer | Protected route still 401, even with valid Origin |
| Real GET valid token | May be 200 per authorization |

**CORS is not authentication and does not replace OAuth 2.0 scope/audience.** Non-browser requests can call the API directly even if Origin is outside the allowlist. CORS tests verify browser/proxy policy behavior, not access privileges.

## 34. Method Security and object authorization need dedicated tests

A Controller may be passed by the filter with `SCOPE_orders.read`, yet the business service still needs to check **order ownership**. For example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;

@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
```

Illustrative service policy:

```java
@PreAuthorize(
    "hasAuthority('SCOPE_orders.read') " +
    "and @ordersPermission.canRead(authentication, #tenantId, #orderId)")
public OrderDto getOrder(String tenantId, String orderId) {
  return repository.findInTenant(tenantId, orderId)
      .map(OrderDto::from)
      .orElseThrow(OrderNotFoundException::new);
}
```

`ordersPermission`, `OrderDto`, `repository`, and `OrderNotFoundException` are **application abstractions**, not Spring defaults. `#tenantId` and `#orderId` require parameter names declared/retained by the compiler (e.g., `-parameters`) or appropriate annotation mechanisms.

Tests:

- Active token right scope, user permitted in Acme tenant and owner of order → may be 200.
- Active token right scope, different owner user → 403/404.
- Active token right scope, Beta tenant when user belongs only to Acme → 403/404.
- `@EnableMethodSecurity` omitted or service self-invocation bypasses proxy → negative tests must catch it.
- Business object cache key must include **authorized tenant/context**, not just orderId, if IDs collide across tenants.
- Revoked tokens must not reach service business paths even if the user previously had access.

**An `opaqueToken()` test helps check method-security conditions**, yet **does not prove that principal/tenant metadata was actually verified by the AS**. Test the AS→RS validator separately to verify trust provenance.

## 35. Servlet dispatches, async, and error paths: do not test REQUEST dispatch only

An API may return:

- Synchronous JSON.
- `Callable`/`DeferredResult`/`@Async`.
- File streams or server-sent events.
- Error dispatches (HTTP 500/404 pages).
- Internal forwards to another endpoint.

Cases to check:

1. **Authentication per request:** one `SecurityContext` never leaks to a new request on reused threads.
2. **Async:** context propagation and authorization on async execution match contract.
3. **Error dispatch:** error pages leak no metadata/principal/token; never accidentally enter a different chain.
4. **Forward:** creates no bypass path if route/method security assumes only one dispatcher type.
5. **SSE/WebSocket/streaming:** never rely indefinitely on one-time introspection if long-lived sessions have revocation/expiry requirements.
6. **Servlet path/context path:** gateway rewrites do not make matchers pick the wrong chain.

**Do not expect every Spring version to re-check the Bearer token on every redispatch/async continuation**; that behavior depends on filter chain/container. Test the application's **security contract**: exact tenant/identity, no credential leaks, new requests never inherit `Authentication`, and long-lived operations have approved reauthorization policies.

For **WebFlux**, use `SecurityWebFilterChain`/`WebTestClient` and **`ReactiveOpaqueTokenIntrospector`** instead of Servlet examples; concepts align yet classes and execution contexts differ.

## 36. Test isolation, concurrency, and anti-flaky practices

A suite can PASS each test individually yet FAIL when run in parallel because test state leaks:

```text
Test 1: fake introspector records token T1
Test 2: expects call list empty
Test 1/2 run concurrently on shared Spring context
-> shared call list/clock/cache -> flaky assertions.
```

Practices:

- Use **fixture resets** before each test or **isolated test contexts** for mutable state.
- Never put raw production tokens into fake maps or test reports.
- When testing token expiration, use `Clock.fixed` and future `exp` relative to the test clock; avoid long `Thread.sleep`.
- When testing caches, use `Ticker`/fake clocks and bounded expiries; never raise TTL to infinity for fast tests.
- With integration AS stubs, use **dynamic ports** or isolated processes to prevent CI parallel port collisions.
- Test concurrent refresh/AS load bugs with **barriers/latches** instead of random sleeps; set hard timeouts.
- Avoid indiscriminate `@DirtiesContext` if lighter state isolation works, yet use it when production configs/cache singletons cannot be safely reset.
- Ensure `@AutoConfigureMockMvc(addFilters=false)` never appears in security integration suites.
- Never let test profiles inject `permitAll` overrides over production policies and claim production filters were tested.
- Distinguish **filter tests** from **real web server/gateway tests**: MockMvc does not fully replace network ingress, TLS/mTLS, or proxy rewrites.

**A trustworthy PASSing test states setup, chain, HTTP input, whether introspector was called, expected status/challenge, and side effects**, not merely checking one controller DTO.

## 37. Filter chain test matrix: 72 scenarios to cover

The matrix focuses on **Spring Servlet Security + OAuth opaque Resource Server**. Cases tagged DPoP/mTLS, multiple chains, multi-tenant, or cache apply only when the application actually implements those features.

| ID | Input/scenario | Expectation to prove |
| --- | --- | --- |
| FC01 | GET protected route without Bearer | 401 Bearer challenge, controller does not run |
| FC02 | GET protected route with `test-read` | Filter calls introspector, may be 200 if right owner |
| FC03 | POST orders with `test-write` | Passes route scope, still checks business/CSRF profile |
| FC04 | GET with unknown token | 401 `invalid_token` |
| FC05 | GET with revoked token | 401 `invalid_token` |
| FC06 | GET with expired token | 401 `invalid_token`, rejects stale cache |
| FC07 | AS HTTP 200 `active:false` | Creates no Authentication |
| FC08 | AS HTTP 200 `active:true` full metadata | Creates principal with right authorities |
| FC09 | AS HTTP 200 missing boolean `active` | Contract error; fail closed |
| FC10 | AS HTTP 200 `"active":"true"` | Never coerces string into trusted boolean |
| FC11 | Token `active:true` wrong issuer | Custom RS policy rejects |
| FC12 | Token `active:true` audience=billing | Orders policy rejects |
| FC13 | Token `active:true` missing `exp` per contract | Rejects, never fills in |
| FC14 | Token `exp` before or equal to now | Rejects at exact boundary |
| FC15 | Token has `orders.read` on GET | Authority rule passes |
| FC16 | Token has `billing.read` only on GET orders | 403, do not confuse with revoked |
| FC17 | Token has `orders.read` only on POST | 403 missing `orders.write` |
| FC18 | Token has `orders.write` on GET without `orders.read` | Deny if contract does not imply read from write |
| FC19 | Token has right scope yet different order owner | 403/404 business authorization |
| FC20 | Token has right scope yet wrong tenant | 403/404; never use request header to grant access |
| FC21 | Active token yet user principal spoofed via Client header | Never trust `X-User-ID` |
| FC22 | Service token lacking user `sub` for user-bound route | Reject per principal-type policy |
| FC23 | `/api/orders/**` receives API chain | Fake introspector records exact token |
| FC24 | `/health/live` receives public fallback | May be 200 without token |
| FC25 | `/internal/admin` receives fallback deny | Not 2xx; controller does not run |
| FC26 | `/api/unknown` receives API chain deny | Never opens routes by default |
| FC27 | `/api/admin/**` when dedicated admin chain added | Admin chain takes proper precedence |
| FC28 | Reversed `@Order`, generic chain shadows admin chain | Test catches bypass |
| FC29 | Chain `securityMatcher` omits internal URL | Test catches unprotected path |
| FC30 | GET `/api/public/ping` without token | `permitAll` allows |
| FC31 | GET `/api/public/ping` invalid Bearer | Verify Bearer auth behavior prior to permitAll |
| FC32 | GET `/api/public/ping` active Bearer | Exact public response, no privilege escalation |
| FC33 | Syntactically malformed Bearer header | Creates no Authentication, exact resolver/entry point |
| FC34 | Multiple credential delivery methods | Reject per Bearer resolver policy |
| FC35 | Basic header sent to opaque Bearer resource | Never accepted as Bearer token |
| FC36 | Token with mixed case | Raw token never normalized |
| FC37 | GET with query `?access_token=...` | Not auto-accepted outside resolver contract |
| FC38 | `@AutoConfigureMockMvc(addFilters=false)` | Security suite detects/invalidates config |
| FC39 | `MockMvcBuilders.standaloneSetup` lacking security | Not treated as auth filter test |
| FC40 | `opaqueToken()` post-processor | Claimed only as authorization test, not HTTP introspection |
| FC41 | `jwt()` post-processor in opaque RS test | Not treated as testing opaque introspector |
| FC42 | `@WithMockUser` on scope route | Test recognizes mock authorities differ from OAuth principal |
| FC43 | Fake introspector not invoked by chain | Assert fake call count/synthetic token |
| FC44 | Production introspector bean wired instead of fake | Detects ineffective test configuration |
| FC45 | HTTP AS stub receives no introspection POST | Test FAILS, not looking only at controller status |
| FC46 | Wrong RS introspection caller secret | AS caller failure; not expired user token |
| FC47 | AS HTTP 429 | Dependency rate-limit handling, fail closed |
| FC48 | AS HTTP 500/503 | Dependency handling, no fake state cached |
| FC49 | AS read/connect timeout | Fail closed, classify outage |
| FC50 | AS TLS validation failure | No HTTP fallback/disabling TLS |
| FC51 | AS returns unparseable JSON | Fail closed, unauthenticated |
| FC52 | AS `active:false` and RS cache expired | 401 `invalid_token` |
| FC53 | Cached `active:true` yet `exp` reached | Reject despite cache hit |
| FC54 | AS revokes token before `exp` | RS rejects within revoke SLO |
| FC55 | AS outage after positive cache TTL | No infinite stale-allow |
| FC56 | Revoke-vs-cache-load race | Late active response does not violate invalidation/fencing contract |
| FC57 | Cache key by `sub` mixes T1/T2 | Test catches bug/requires per-token keys |
| FC58 | Token U distinct from revoked T | U stays active, rules out false positives |
| FC59 | OPTIONS preflight Origin allowed | Proper CORS response, no Bearer required if policy permits |
| FC60 | OPTIONS preflight Origin denied | Grants no invalid Access-Control-Allow-Origin |
| FC61 | Browser cookie POST without CSRF token | CSRF filter blocks if profile requires |
| FC62 | Bearer-only stateless POST right scope | No unexpected CSRF block per design |
| FC63 | POST missing scope while also missing CSRF | Test isolates 403 cause |
| FC64 | Method `@PreAuthorize` not enabled | Negative method auth test catches it |
| FC65 | Service self-invocation skips proxy | Does not bypass object/tenant authorization |
| FC66 | Two sequential HTTP requests different users | No SecurityContext leak |
| FC67 | Async/DeferredResult request | Exact identity/tenant context in continuation |
| FC68 | Error/forward dispatch | No data leak or chain bypass |
| FC69 | DPoP-bound token with valid proof | Request-specific sender verifier executes |
| FC70 | DPoP-bound token missing/wrong proof | Reject even if introspection active/cache hit |
| FC71 | mTLS-bound token wrong peer certificate | Reject, never trust forged proxy header |
| FC72 | Body/header/log trace contains raw token/Client secret | Security test FAILS; redaction verified |

### Which tests should be release gates

For a basic **Bearer-only opaque RS**, prioritize **FC01–FC18**, **FC23–FC26**, **FC30–FC31**, **FC33–FC36**, **FC38–FC49**, **FC52–FC55**, **FC58**, and **FC72**. Add other tests according to enabled features.

**A PASSing case needs expected chain, HTTP input, AS/fake state, expected status/challenge, and expected Controller/service side effects.** Explicitly label which tests use a real HTTP AS stub and which use mock principals only.

## 38. Case study: ordinary user enters admin API because test dropped filters

### 38.1. Context

An application has:

```text
GET /api/orders/42       -> orders.read
GET /api/admin/users     -> admin.read
GET /health/live         -> public
```

The development team has two filter chains:

```java
// Cấu hình sai thứ tự:
@Order(1)
SecurityFilterChain apiChain(...) {  // securityMatcher("/api/**")
  // only orders rules; permissive fallback in old version
}

@Order(2)
SecurityFilterChain adminChain(...) { // securityMatcher("/api/admin/**")
  // requires SCOPE_admin.read
}
```

Because the API chain matches `/api/admin/users` first, the admin chain **is not selected**. If the API chain has a legacy `anyRequest().permitAll()`, admin routes become accessible without authorization.

### 38.2. Why did the old tests stay green?

```java
@AutoConfigureMockMvc(addFilters = false)
class AdminControllerTest {
  @Test
  void adminPageWorks() {
    // test chỉ mong 200 khi mock user được cấp quyền bên ngoài filter
  }
}
```

**Two overlapping testing mistakes:**

1. The controller test uses `addFilters=false` so `FilterChainProxy` never executes.
2. Only checks **admin user gets 200**, with no negative test **ordinary user must get 403/401**.

An authorization test using `with(opaqueToken())` can also mask **introspection not running** if it only inspects controller output.

### 38.3. Fix plan and regression tests

Fix configuration:

```text
@Order(1): /api/admin/**  -> strict SCOPE_admin.read
@Order(2): /api/**        -> orders specific rules, deny-by-default
@Order(3): fallback       -> only explicit public routes, deny others
```

Tests:

| Request | Expectation |
| --- | --- |
| Active admin token right audience/scope, GET admin | 200 per business policy |
| Active orders token `orders.read`, GET admin | 403 missing admin authority |
| Inactive Bearer, GET admin | 401 `invalid_token` |
| No token, GET admin | 401 |
| Active orders token GET orders | 200 if right owner |
| No token GET internal unpublished route | Not 2xx |
| Test AS stub active true yet wrong admin audience | Reject |
| Fake introspector call count when sending Bearer | Exact chain/bean called |

**Note:** Specific admin routes may use **separate introspector profiles and distinct audiences**. If so, test that an orders token **cannot automatically work at admin** even with the same `sub` or AS issuer.

### 38.4. Adding tests to prevent configuration regressions

Verify the selected chain by more than output alone:

1. Send an **actual Bearer header** on the admin route.
2. Inject the **admin-specific test introspector** and verify calls.
3. Assert the orders introspector **does not receive** admin Bearer tokens when profiles are distinct.
4. Verify the admin chain precedes the API chain in configuration and live requests.
5. Use a **real HTTP AS stub** when proving AS caller audience/issuer policy.
6. Run tests via a **real embedded web server** for sensitive path-normalization/proxy behavior.
7. Set `anyRequest().denyAll()` on chains unless a route is genuinely permitted by policy.

**Lesson:** A “security unit test” that skips registering filter chains can PASS even when production authentication/authorization is bypassed. Suites must prove **right chain, right filter, right introspector, and right denial**, not just Controller 200.

## 39. Production checklist, runbook, and 35 anti-patterns

### 39.1. Filter-chain release gate checklist

| Check | Required PASS evidence |
| --- | --- |
| Does API chain match right paths/methods? | Positive/negative MockMvc HTTP Bearer tests |
| Is there a deny-by-default fallback chain? | Protected non-API/internal paths never 2xx |
| Is multi-chain order safe from generic matchers? | Admin-vs-API tests |
| Do tests run real Spring Security filters? | `@AutoConfigureMockMvc` with filters, call counts |
| Is `addFilters=false` absent from security ITs? | CI/static review |
| Not relying solely on `opaqueToken()` mocks? | Real Authorization header tests exist |
| Does resolver parse Bearer headers properly? | Fake introspector receives exact synthetic token |
| Does missing token produce a Bearer challenge? | 401 + `WWW-Authenticate` |
| Are invalid/revoked tokens blocked? | 401 `invalid_token`, controller does not run |
| Are wrong issuers/audiences blocked? | Real introspector + policy negative tests |
| Is RFC 7662 `active` checked accurately? | AS stub active:false/missing/invalid type |
| Are scopes mapped `SCOPE_*` accurately? | 200/403 route tests |
| No elevating `ROLE_ADMIN` from Client input? | Principal mapping/role tests |
| Does tenant/object authorization still exist? | Cross-user/tenant tests |
| Is method security safe from self-invocation bypass? | Proxy boundary negative tests |
| Do CSRF/CORS match Client auth model? | Cookie vs stateless Bearer tests |
| Is public permitAll with bad Bearer contract explicit? | Two-request test |
| Does preflight skip Bearer when CORS permits? | OPTIONS Origin/header tests |
| Does no request leave SecurityContext in the next request? | Sequential/concurrent context tests |
| Does the chain actually use the custom introspector bean? | Fake/spy call assertions |
| Are AS introspection HTTP parser/caller auth accurate? | Redacted stub AS request journal |
| Are AS timeout/5xx/RS caller 401 never treated as active? | Fault injection, fail closed |
| Are AS outages classified distinctly from invalid tokens? | HTTP error contract, metrics |
| Does cache TTL stay within exp/revocation budget? | Fake Clock/Ticker/revoke tests |
| Does stale positive cache avoid resurrecting after invalidation? | Barrier/race tests if events used |
| Do DPoP/mTLS request-bindings have dedicated verifiers? | Proof/cert negative tests |
| No tokens/secrets in logs, headers, or error bodies? | Log/API response redaction scan |
| Do test profiles avoid weakening authorization? | Compare production/test configurations |
| Are async/dispatch/stream semantics considered? | App-specific integration tests |
| Are production ingress/proxy rewrites tested? | Embedded web server/gateway tests |
| Does CI run tests concurrently without state leaks? | Repeat/parallel runs with resets |
| Are owners and safe rollbacks defined? | Reviewed incident/runbook & release gate |

**Never mark PASS with “Context loads” or “1 request returned 200”.** Each item needs **evidence**: which test ran, which chain was selected, which policy was verified, and which negative cases exist in the suite.

### 39.2. When the API unexpectedly returns 200 for an invalid Bearer token

Runbook:

1. **Confirm the real request** carried an invalid Bearer token to the right route, without another token injected by a proxy/BFF.
2. Record request ID, route, HTTP method, instance, and deployment version; **never log raw tokens**.
3. Check whether `FilterChainProxy` is registered with the Servlet container; whether filters were disabled by a config profile.
4. Check **matchers and `@Order`**: whether the route fell into a `permitAll` fallback or another chain.
5. Check whether `BearerTokenAuthenticationFilter` is actually enabled on the selected chain.
6. Check which header extracts the token and whether a **custom resolver** permits bypasses via another query/header.
7. Check the **exact `OpaqueTokenIntrospector` bean**; whether a fake/test bean leaked into production.
8. Verify AS `active:false` with the exact caller; do not infer active from AS 200 alone.
9. Check **stale active caches**, expiry, revocation TTL, and event races.
10. Check whether Controller/service **bypasses authentication** via `permitAll`, forwards, or custom filters.
11. **Contain** via deny-by-default/disabling endpoint or fixing chain order, never dropping introspection to save availability.
12. Run regression tests covering **missing/invalid/revoked tokens, ordinary-user admin access, wrong audience/issuer**.
13. Audit side effects/logs and exposed tenant data; execute incident response/privacy process if needed.

**Do not jump to “AS compromise”** if the root cause is a wrong `@Order`. Identify which boundary was bypassed before escalating.

### 39.3. When all APIs return 401 after deployment

1. Separate **401 RS Bearer invalid_token** from **AS HTTP 401 due to RS introspection caller credentials**.
2. Check AS introspection URI, Client secret version, TLS/hostname verification, network policy.
3. Check whether custom introspectors have the right **issuer/audience** contract for the environment or hardcoded the wrong URL.
4. Check AS `active:true`/`exp` data types and Spring token mapping after version upgrades.
5. Check whether filter chain selection has a generic deny-all ahead of the API chain.
6. Check **clock skew** and cache key policy epoch/key rotation.
7. Check whether CORS preflight requires authentication, breaking browsers while curl succeeds.
8. Check client refresh/invalid_grant behavior; never conclude all user sessions expired from an AS timeout.
9. Maintain **fail-closed** while fixing; never `permitAll` all protected APIs.
10. Roll back to a security-reviewed configuration and run the negative regression suite.

**An AS timeout or caller secret error does not prove access tokens expired.** If the app wants 503 for verification unavailable, build typed error mapping and tests rather than assuming Spring always returns the right status.

### 39.4. Common anti-patterns

1. **“`opaqueToken()` test PASS means AS introspection works.”** No; it fakes principals.
2. **“`@WithMockUser` suffices to test OAuth scopes.”** Not if authorities/claims differ from real tokens.
3. **“`jwt()` helps test opaque introspectors.”** Does not exercise the right token format/validation path.
4. **“`@AutoConfigureMockMvc(addFilters=false)` makes integration tests faster while still testing security.”** Wrong: drops filters.
5. **“Standalone MockMvc runs the full SecurityFilterChain automatically.”** Not unless security integration is applied.
6. **“One `SecurityFilterChain` bean protects all URLs.”** Not if its matcher narrows scope.
7. **“`anyRequest().denyAll()` in the API chain protects all app URLs.”** No; only URLs matching that chain.
8. **“Spring combines all matching chains.”** No; first matching chain wins.
9. **“`@Order` does not affect security.”** Broad chains can shadow narrow chains.
10. **“CORS allowed origin equals API permission.”** No: browser policy differs from authn/authz.
11. **“OPTIONS preflight always carries a Bearer token.”** Usually not; CORS must handle it properly.
12. **“`permitAll` automatically skips the Bearer authentication filter.”** Not necessarily.
13. **“`web.ignoring()` is like `permitAll` only cleaner.”** No: bypasses the entire security chain.
14. **“CSRF 403 proves missing scope.”** Wrong cause if CSRF blocked earlier.
15. **“Disabling CSRF is safe for every browser API.”** Not with cookie/session auth.
16. **“Controller reading Authorization header means introspection ran.”** No.
17. **“HTTP 200 from introspection means token active.”** No, could be `active:false`.
18. **“`active:true` means token works for any Resource Server.”** No: audience.
19. **“Scope `orders.read` proves user owns every order.”** No: object/tenant rights.
20. **“`client_id` is always the user ID.”** No: OAuth Client identity.
21. **“Expired token in cache stays valid until evicted.”** No: exp is a hard deadline.
22. **“Hashing cache keys verifies tokens by itself.”** No: lookup identifier only.
23. **“AS timeout equals `active:false`.”** No evidence of token state.
24. **“Wrong AS caller secret means user token revoked.”** No: caller authentication error.
25. **“Every security exception can be caught with `@ControllerAdvice`.”** Filters run before MVC.
26. **“No need to assert `WWW-Authenticate` once 401 is asserted.”** Missing Bearer semantics.
27. **“Any 401 proves the right introspector ran.”** No; may come from gateway/fallback.
28. **“Need DEBUG logging of raw tokens to test quickly.”** No: credential leakage.
29. **“Test principal having ROLE_ADMIN proves AS scope mapping works.”** Not when mocked.
30. **“Enabling DPoP/mTLS at AS automatically protects every RS.”** No: RS must verify per request.
31. **“Swapping in a fake bean without checking calls still counts as an integration test.”** Injection may have no effect.
32. **“Passing CORS preflight means token is active.”** No token in preflight.
33. **“Token revoke test PASSes because post-revoke request got 403.”** Might have been denied by scope from the start.
34. **“One pod blocking a revoked token means all pods block it.”** Not with local caches/replicas.
35. **“Green filter tests mean no proxy/TLS/network tests are needed.”** MockMvc does not replace the full ingress environment.

## 40. Self-check questions, design exercises, and takeaways

### 40.1. Self-check questions

1. How do `DelegatingFilterProxy`, `FilterChainProxy`, and `SecurityFilterChain` differ?
2. Why does having multiple `SecurityFilterChain`s not mean requests pass through every matching chain?
3. What bug can placing `/api/**` ahead of `/api/admin/**` create?
4. How does `securityMatcher` differ from `requestMatchers` inside `authorizeHttpRequests`?
5. Does `anyRequest().denyAll()` on one chain protect requests outside its `securityMatcher`?
6. Why should there be a deny-by-default fallback chain for undeclared routes?
7. What does `BearerTokenAuthenticationFilter` do vs `OpaqueTokenIntrospector`?
8. Which RFC 7662 field is mandatory in a successful introspection response?
9. Why is `active:true` insufficient for an RS when audience/issuer mismatch?
10. Why does scope `orders.read` not prove permission on another user's order?
11. By what anti-patterns can `SecurityContext` leak between requests?
12. What kind of evidence does Spring Security Test's `opaqueToken()` produce?
13. Why does an `opaqueToken()` POST not prove the real RS called the AS?
14. How does `jwt()` differ from `opaqueToken()` in OAuth tests?
15. How can `@WithMockUser(roles="ADMIN")` mask a bug mapping scopes into roles?
16. Why send `Authorization: Bearer test-token` to test token extraction?
17. If fake introspector call count is zero after a Bearer request, what could be wrong?
18. Why must 401 tests also verify `WWW-Authenticate`?
19. Does a 401 returned by a gateway prove Spring Security filters ran?
20. How does an active token missing `orders.write` calling POST differ from a revoked token calling POST?
21. How can a `permitAll` test without Bearer differ from a `permitAll` test carrying an invalid Bearer?
22. Why does `web.ignoring()` differ from `permitAll`?
23. How does `addFilters=false` affect security tests?
24. When using standalone MockMvc, what must be added to test Spring Security?
25. Should AS HTTP 200 `{"active":false}` create a principal?
26. Does AS HTTP 401 due to wrong RS caller secret prove the user token expired?
27. If AS times out, how must the RS preserve the fail-closed boundary?
28. Does `@ControllerAdvice` always catch authentication exceptions inside filters?
29. What situation arises when an opaque token is revoked while positive cache still has TTL?
30. Why can an introspection cache key based on `sub` mix token scopes/revocation states?
31. Does CORS preflight usually carry a Bearer token, and how must filters handle it?
32. Why can HTTP 403 on POST come from CSRF rather than missing scope?
33. When testing scope on a cookie-authenticated POST, why supply an appropriate CSRF token?
34. What do `@EnableMethodSecurity` and Spring proxy self-invocation imply for object authorization?
35. Why does a valid `SecurityFilterChain` in MockMvc not prove real mTLS peer certificates/ingress?
36. At which layers must DPoP proof and opaque access token introspection be verified?
37. How can a test asserting only `status()!=200` PASS falsely?
38. What races can parallel tests sharing a fake/cache cause?
39. When the AS–RS policy changes, which test proves the custom introspector is used by the chain?
40. In the case study, what were the two mistakes that left the admin API open while tests stayed green?

### 40.2. Exercise: designing a complete filter chain test suite

Assumed system:

```text
Authorization Server:
  https://auth.test.example
  opaque access token + RFC 7662 introspection

Resource Server:
  Spring Boot 3.x / Spring Security 6.x, Java 17, Servlet MVC

Routes:
  GET  /api/orders/{orderId}        -> orders.read
  POST /api/orders/{orderId}        -> orders.write
  GET  /api/admin/users             -> admin.read
  GET  /api/public/ping             -> public within API chain
  GET  /health/live                 -> public fallback
  ANY  /internal/**                 -> denied by fallback

Resource policies:
  trusted issuer = https://auth.test.example
  audience = https://orders.test.example
  token exp must be valid
  tenant and order ownership enforced by business service

Infrastructure:
  OAuth opaque introspection
  optional bounded positive cache
  HTTPS ingress
  optional DPoP/mTLS sender-binding
```

**Deliverables (12 components):**

1. Draw a **FilterChainProxy/chain-selection diagram**, marking generic and admin matchers, `@Order`, and fallback.
2. Write **`SecurityFilterChain` configuration** protecting routes and defaulting to deny, ensuring the admin matcher is not shadowed.
3. Write **`opaqueToken()` test helpers** testing read/write/admin authorities with mock principals, explicitly noting limitations.
4. Write a **fake `OpaqueTokenIntrospector`** accepting only synthetic tokens and verifying call counts from real Bearer HTTP requests.
5. Write **MockMvc integration tests** for missing token 401, invalid/revoked 401, valid read 200, wrong-scope 403, public 200, and fallback denied.
6. Write **AS HTTP stub tests** for `active:true`, `active:false`, missing `active`, wrong issuer/audience, expiry, and malformed JSON.
7. Write **error contract tests** separating invalid tokens, insufficient scope, wrong RS caller credentials, timeouts, and HTTP 429/5xx.
8. Test **CORS preflight** alongside real GET/POST and **CSRF** per Client choice of Bearer-only vs cookie/BFF.
9. Test **method/tenant/object authorization** using two-user/two-tenant fixtures, verifying zero DB/service side effects.
10. Test **revocation/caching**: warm positive entry, revoke at AS, validate TTL/invalidation, and no stale-allow on AS timeout.
11. If the system has DPoP/mTLS, test **per-request proof/certificates** and downgrade resistance; if absent, document out-of-scope.
12. Build a **release checklist and incident runbook** for wrong filter chain, 401 login spikes, AS outages, and security test profiles.

### 40.3. Evaluation criteria for the hands-on lab

A test suite is considered passing when:

- **There is proof `FilterChainProxy` selects the right chain** for every URL type, and fallback protects undeclared routes.
- **Real Bearer headers are used** in at least one integration test traversing `BearerTokenAuthenticationFilter`.
- **Introspector invocation is verified** with synthetic tokens; not merely asserting 401 from another filter.
- `opaqueToken()`/`jwt()`/`@WithMockUser` tests are properly labeled as **mock authentication/authorization tests**, not labeled “AS HTTP introspection PASS”.
- **RFC 7662 `active:false`, invalid issuer/aud/exp** create no principals; `active:true` does not auto-grant all permissions.
- **401 Bearer challenges, 403 missing scope, tenant/object denials, and AS verification unavailable** are tested at the right layers.
- **CORS/CSRF** are tested matching the browser credential model; CORS is never treated as API authorization.
- **Caching, revocation, DPoP/mTLS when applicable** do not bypass per-request security requirements.
- No test-only fakes or permissive `permitAll` leak into production configuration.
- Logs/CI artifacts never expose raw tokens, refresh tokens, Client secrets, or DPoP private keys.

**Takeaway:** **Testing filter chains in Spring Security** must prove HTTP requests are matched by **`FilterChainProxy` to the right `SecurityFilterChain`**, Bearer tokens are extracted by **`BearerTokenAuthenticationFilter`**, `OpaqueTokenIntrospector` **verifies via a trusted source or appropriately scoped test fake**, and **request authorization, method/tenant/object policies** run before allowing business operations. **`opaqueToken()` and `@WithMockUser` are useful only for testing mocked principals/authorities; they do not replace HTTP Bearer + introspection integration tests.** With multiple chains, **first-match, `@Order`, `securityMatcher`, and deny-by-default fallbacks** require negative tests. Distinguish **401 invalid tokens, 403 insufficient scope, CORS/CSRF denials, and AS dependency outages**, while protecting **expiration/revocation cache TTLs, issuer/audience, sender-binding, and security context isolation**. **A test suite that truly protects the system catches requests taking the wrong chain, skipping filters, bypassing validation, or executing side effects despite invalid tokens — rather than merely proving the Controller returns 200.**
