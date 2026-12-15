# Testing method protection with tokens in Spring Security

## 1. Why is testing successful endpoints still insufficient?

In Spring Security, HTTP-layer protection (`SecurityFilterChain`) controls incoming requests to the application, whereas **method security** enforces permissions before or after invoking a Java method. With an OAuth 2.0 Resource Server, the client sends an **access token**, the system verifies the token, extracts claims (`sub`, `scope`/`scp`, `aud`, …), converts them into `GrantedAuthority` instances, and then evaluates expressions such as `@PreAuthorize` and `@PostAuthorize`.

For example, an access token with the `orders.write` scope may permit access to a POST route. However, the order-approval business logic also requires the `ORDER_APPROVER` role and permission on that specific order. If you only test the HTTP happy path without actively testing missing-permission cases, a future change could accidentally expose a direct service call without adequate protection.

This lesson focuses on **testing method protection with tokens**, within the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module: understanding the trust chain of JWT/opaque tokens, access/refresh tokens, scopes, audiences, validity windows, revocation, and the limitations of mocking techniques when testing authorization.

After this lesson, you will be able to:

- Write tests for `@PreAuthorize`, `@PostAuthorize`, and `hasAuthority`/`hasRole` expressions.
- Use `spring-security-test` with `MockMvc` and `jwt()` to simulate a user authenticated with a JWT access token.
- Test claim-to-`GrantedAuthority` mapping, ensuring unexpected claims/roles do not escalate privileges.
- Distinguish method testing from testing the **verification of signature, issuer, audience, and validity window** of a real Bearer token.
- Design negative test cases: missing token (401), invalid token (401), valid token lacking permissions (403), wrong owner, and wrong tenant.
- Extend testing to opaque tokens via introspection and understand stolen or replayed token risks.

## 2. Two layers of protection to test

```mermaid
flowchart TD
    A["HTTP request /api/orders/{id}"] --> B["BearerTokenAuthenticationFilter"]
    B --> C{"Token verified?"}
    C -->|"No: missing/invalid/expired"| D["401 Unauthorized"]
    C -->|"Yes"| E["JwtAuthenticationToken or BearerTokenAuthentication"]
    E --> F["Authorities from claims / introspection"]
    F --> G["HTTP authorization: authenticated()"]
    G --> H["Controller calls Spring Service bean"]
    H --> I{"@PreAuthorize"}
    I -->|"Missing permission"| J["403 Forbidden"]
    I -->|"Sufficient permission"| K["Execute method"]
    K --> L{"@PostAuthorize (if any)"}
    L -->|"Fails"| J
    L -->|"Passes"| M["Return result"]
```

The diagram shows the basic flow; in practice, `@PreAuthorize` and `@PostAuthorize` operate via Spring AOP interceptors/proxies. **The service must be invoked through a Spring-managed bean** for interceptors to apply. Manually instantiating `new OrderService()` and calling its method will not verify that method security works.

| Testing layer | Target | Common tools | Automatically verifies JWT signature? |
| --- | --- | --- | --- |
| Method-level | `@PreAuthorize`, `@PostAuthorize` expressions, permitted objects | Spring bean + `@WithMockUser` or `SecurityContext` | No |
| HTTP + mock JWT | Controller invokes proxied service; scopes/roles and 401/403 status codes | `MockMvc` + `jwt()` | No |
| HTTP + real Bearer JWT | Bearer header, `JwtDecoder`, digital signature, `iss`, `aud`, `exp`, authority converter, method security | `MockMvc` + JWT signed by test key | Yes, if a real decoder is properly configured |
| HTTP + real opaque token | `OpaqueTokenIntrospector`, `active`, scopes, method authorization | HTTP request + introspection test server | No JWT signature to verify; relies on introspection |

> `jwt()` in `spring-security-test` creates an `Authentication` for testing. It does **not** pass the token through the resource server's JWT verification pipeline. Consequently, a test using `jwt()` can return 200 even if the `exp` claim is in the past, `iss` is wrong, or the token has no valid signature.

## 3. End-to-end scenario: reading and approving orders

Suppose the `orders-api` has two operations:

| Business operation | Method security condition |
| --- | --- |
| `GET /api/orders/{id}` | Access token has `SCOPE_orders.read` **and** `sub` is the order owner |
| `POST /api/orders/{id}/approve` | Has both `SCOPE_orders.write` **and** `ROLE_ORDER_APPROVER` |

A valid JWT issued by the IdP might contain:

```json
{
  "iss": "https://idp.example.org",
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders.read orders.write",
  "app_roles": ["approver"],
  "exp": 1810000000
}
```

This is an **illustrative payload**, not a JWT you can send directly. The API trusts its contents only after `JwtDecoder` verifies the signature, issuer, audience, and timestamp constraints; then a custom authorities converter maps `app_roles: ["approver"]` to `ROLE_ORDER_APPROVER`. This contract must be agreed upon between the IdP and the API rather than guessing role names.

### 3.1. Enabling method security and defining rules

Assume the project includes `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, and a `JwtDecoder` configured for the IdP. Add `spring-security-test` and `spring-boot-starter-test` in `test` scope. Maven example:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Servlet Security configuration using Spring Security 6+:

```java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.DelegatingJwtGrantedAuthoritiesConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity // Enables @PreAuthorize and @PostAuthorize.
public class OrderSecurityConfig {

    @Bean
    Converter<Jwt, Collection<GrantedAuthority>> orderAuthoritiesConverter() {
        JwtGrantedAuthoritiesConverter scopes = new JwtGrantedAuthoritiesConverter();
        scopes.setAuthoritiesClaimName("scope");
        scopes.setAuthorityPrefix("SCOPE_");

        Converter<Jwt, Collection<GrantedAuthority>> roles = jwt -> {
            Set<GrantedAuthority> result = new LinkedHashSet<>();
            Object raw = jwt.getClaim("app_roles");
            if (raw instanceof Collection<?> entries) {
                for (Object entry : entries) {
                    // Grant only authorities defined in orders-api's contract.
                    if ("approver".equals(entry)) {
                        result.add(new SimpleGrantedAuthority("ROLE_ORDER_APPROVER"));
                    }
                }
            }
            return result;
        };
        return new DelegatingJwtGrantedAuthoritiesConverter(scopes, roles);
    }

    @Bean
    JwtAuthenticationConverter orderJwtAuthenticationConverter(
            Converter<Jwt, Collection<GrantedAuthority>> orderAuthoritiesConverter) {
        JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(orderAuthoritiesConverter);
        return converter;
    }

    @Bean
    SecurityFilterChain ordersSecurityFilterChain(
            HttpSecurity http, JwtAuthenticationConverter converter) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/orders/**").authenticated()
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(jwt -> jwt.jwtAuthenticationConverter(converter)));
        return http.build();
    }
}
```

In this lesson, the HTTP configuration requires only an authenticated request so all business conditions are evaluated at the method level. If the application has CSRF enabled (the default for stateful web apps), POST tests must supply a CSRF token; the tests below use `.with(csrf())`. For pure cookie-free Bearer-token APIs, CSRF may be configured according to the project's architecture, after evaluating the actual authentication mechanisms before disabling it.

### 3.2. Service with pre- and post-invocation guards

The following service uses fixed data to focus on authorization. In a real application, results come from a repository with consistent tenant/owner checks:

```java
import org.springframework.security.access.prepost.PostAuthorize;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

public record OrderView(String id, String ownerSubject, String status) {}

@Service
public class OrderService {

    @PreAuthorize("hasAuthority('SCOPE_orders.read')")
    @PostAuthorize("returnObject.ownerSubject() == authentication.name")
    public OrderView findById(String id) {
        // Sample test data illustrating two owners.
        return switch (id) {
            case "42" -> new OrderView("42", "user-42", "PENDING");
            case "99" -> new OrderView("99", "user-99", "PENDING");
            default -> throw new IllegalArgumentException("Unknown demo order");
        };
    }

    @PreAuthorize(
        "hasAuthority('SCOPE_orders.write') and hasAuthority('ROLE_ORDER_APPROVER')")
    public void approve(String id) {
        // Execute approval business logic after passing method security.
    }
}
```

`@PreAuthorize` blocks before the method executes, suitable for operations with side effects. `@PostAuthorize` checks the result after the method runs; use it for read queries like the example above, and do not rely on it to protect write operations that produce side effects. With `JwtAuthenticationToken`, `authentication.name` is typically the `sub` claim; if the application configures a different `principalClaimName`, tests must reflect that choice.

The controller invokes the Spring-injected `OrderService`, allowing the method-security proxy to operate:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final OrderService service;

    public OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public OrderView find(@PathVariable String id) {
        return service.findById(id);
    }

    @PostMapping("/{id}/approve")
    public ResponseEntity<Void> approve(@PathVariable String id) {
        service.approve(id);
        return ResponseEntity.noContent().build();
    }
}
```

When placing these classes into a project, put each public class/record in an appropriately named Java file. The following examples assume the Spring Boot application scans these beans, enables the resource server, and configures the decoder needed to boot the context.

## 4. Testing HTTP + methods with MockMvc and mock JWTs

This is a fast approach to protect authorization policies during refactoring. Test both success paths and denied paths.

### 4.1. Helper building Authentication from claims

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Collection;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

@SpringBootTest
@AutoConfigureMockMvc
class OrderMethodSecurityHttpTest {
    @Autowired MockMvc mvc;
    @Autowired Converter<Jwt, Collection<GrantedAuthority>> orderAuthoritiesConverter;

    private RequestPostProcessor token(
            String subject, String scope, String... appRoles) {
        return jwt()
            .jwt(builder -> builder
                .subject(subject)
                .claim("scope", scope)
                .claim("app_roles", List.of(appRoles)))
            .authorities(orderAuthoritiesConverter);
    }

    @Test
    void ownOrderWithReadScopeReturns200() throws Exception {
        mvc.perform(get("/api/orders/42")
                .with(token("user-42", "orders.read")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.ownerSubject").value("user-42"));
    }

    @Test
    void missingReadScopeReturns403() throws Exception {
        mvc.perform(get("/api/orders/42")
                .with(token("user-42", "orders.write")))
            .andExpect(status().isForbidden());
    }

    @Test
    void cannotReadAnotherUsersOrderEvenWithScope() throws Exception {
        mvc.perform(get("/api/orders/99")
                .with(token("user-42", "orders.read")))
            .andExpect(status().isForbidden());
    }

    @Test
    void approverWithWriteScopeCanApprove() throws Exception {
        mvc.perform(post("/api/orders/42/approve")
                .with(token("user-42", "orders.write", "approver"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void writeScopeAloneCannotApprove() throws Exception {
        mvc.perform(post("/api/orders/42/approve")
                .with(token("user-42", "orders.write"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void approverRoleAloneCannotApprove() throws Exception {
        mvc.perform(post("/api/orders/42/approve")
                .with(token("user-42", "", "approver"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void unknownRoleDoesNotGrantApproval() throws Exception {
        mvc.perform(post("/api/orders/42/approve")
                .with(token("user-42", "orders.write", "super_admin"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void noTokenReturns401() throws Exception {
        mvc.perform(get("/api/orders/42"))
            .andExpect(status().isUnauthorized());
    }
}
```

Key observations:

1. `jwt().jwt(builder -> ...)` lets the test populate `sub` and desired claims; `.authorities(orderAuthoritiesConverter)` runs the **application's real converter on the mock JWT**. That catches errors in claim names, prefixes, or allowlists. Passing `.authorities(new SimpleGrantedAuthority(...))` directly skips claim mapping.
2. `@SpringBootTest` loads the Spring context, so the controller calls the `OrderService` with Spring method security applied. With `@WebMvcTest`, if `OrderService` is replaced by a mock, `@PreAuthorize` on the real service is not tested; to test service-level rules, use the real bean or an appropriate slice configuration.
3. `.with(csrf())` prevents POST requests from being blocked by CSRF before reaching `@PreAuthorize`. If a test expects 403 for missing permissions yet actually gets 403 from CSRF, the test can pass as a **false positive**.
4. The final test verifies the system blocks unauthenticated requests. Here no Bearer JWT goes through a parser/decoder; the authentication context is supplied directly by Spring Security Test.

### 4.2. Testing the converter separately for malformed claim data

The converter also needs independent tests for missing claims, wrong types, and unapproved values:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Collection;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

class AuthoritiesConverterTest {

    private final OrderSecurityConfig config = new OrderSecurityConfig();

    @Test
    void badRoleShapeNeverGrantsApproverRole() {
        Jwt jwt = Jwt.withTokenValue("test-only")
            .header("alg", "RS256")
            .subject("user-42")
            .claim("scope", "orders.write")
            .claim("app_roles", "approver") // Wrong type: list expected.
            .build();

        Collection<GrantedAuthority> converted =
            config.orderAuthoritiesConverter().convert(jwt);

        Set<String> names = converted.stream()
            .map(GrantedAuthority::getAuthority)
            .collect(Collectors.toSet());
        assertEquals(Set.of("SCOPE_orders.write"), names);
    }

    @Test
    void allowedRoleIsMappedAlongsideScope() {
        Jwt jwt = Jwt.withTokenValue("test-only")
            .header("alg", "RS256")
            .subject("user-42")
            .claim("scope", "orders.read")
            .claim("app_roles", List.of("approver", "unknown"))
            .build();

        Set<String> names = config.orderAuthoritiesConverter()
            .convert(jwt).stream()
            .map(GrantedAuthority::getAuthority)
            .collect(Collectors.toSet());
        assertEquals(
            Set.of("SCOPE_orders.read", "ROLE_ORDER_APPROVER"), names);
    }
}
```

JWTs created with `Jwt.withTokenValue` in tests are unit-test objects; `header("alg", "RS256")` only adds metadata and **does not generate an RS256 signature**. These tests cannot be used to assert that validation mechanisms are secure.

## 5. Testing the service directly when HTTP is not needed

To verify method security expressions independently of controllers, obtain the `OrderService` bean from the Spring context and populate `SecurityContext` using `@WithMockUser`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class OrderServiceMethodSecurityTest {
    @Autowired OrderService service; // Bean with method security proxy.

    @Test
    @WithMockUser(
        username = "user-42",
        authorities = {"SCOPE_orders.read"})
    void allowsOwnerToRead() {
        assertEquals("42", service.findById("42").id());
    }

    @Test
    @WithMockUser(
        username = "user-42",
        authorities = {"SCOPE_orders.read"})
    void rejectsOtherOwner() {
        assertThrows(AccessDeniedException.class,
            () -> service.findById("99"));
    }

    @Test
    @WithMockUser(
        username = "user-42",
        authorities = {"SCOPE_orders.write"})
    void rejectsApprovalWithoutRole() {
        assertThrows(AccessDeniedException.class,
            () -> service.approve("42"));
    }
}
```

`@WithMockUser` creates a `UsernamePasswordAuthenticationToken`, **not** a `JwtAuthenticationToken`. It works when expressions depend only on `authentication.name` and the authority list. If the method reads `Jwt`, `authentication.tokenAttributes`, or claims like `tenant_id`, construct a `JwtAuthenticationToken` with matching claims or use HTTP tests with `jwt()` to avoid testing the wrong model.

Furthermore, Spring AOP proxies usually do not intercept internal calls like `this.approve(...)` from another method in the **same class**. To verify real protection, invoke through the proxied bean and also test internal entry points that can trigger sensitive actions.

## 6. When must real JWTs be used in tests?

Mocking `jwt()` suffices to test **method rules**, but does not prove the entire access token trust chain. The following flaws could go unnoticed:

- JWT has an altered signature or is signed by an untrusted key.
- The `iss` claim differs from the configured issuer.
- The `aud` claim does not contain resource `orders-api`.
- `exp` has expired or `nbf` is not yet valid.
- Algorithm/`kid` headers do not satisfy decoder configuration.
- Malformed Bearer header or sent over an unsupported channel.

To test these conditions, send an HTTP request that is **real with respect to the processing pipeline**:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.http.HttpHeaders;

String signedAccessToken = tokenFixture.issueSignedJwt(
    "user-42", "orders-api", "orders.read"); // Test utility holding a private key.

mvc.perform(get("/api/orders/42")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + signedAccessToken))
    .andExpect(status().isOk());
```

`tokenFixture.issueSignedJwt(...)` above is **pseudocode representing a test signed-JWT generator**, not a Spring Security API. A real fixture can use `NimbusJwtEncoder` with a dedicated test RSA key pair, `JwsHeader`, and `JwtClaimsSet`. The Resource Server must use `NimbusJwtDecoder` or a real decoder configured with the **test public key**, issuer, and corresponding audience validator. The request then passes through `BearerTokenAuthenticationFilter` and `JwtDecoder` just as in production.

Core example of generating test tokens with Spring Security:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.security.oauth2.jwt.JwsHeader;

String issueSignedToken(JwtEncoder testEncoder, String subject, String audience) {
    Instant now = Instant.now();
    JwtClaimsSet claims = JwtClaimsSet.builder()
        .issuer("https://idp.example.org")
        .subject(subject)
        .audience(List.of(audience))
        .issuedAt(now)
        .expiresAt(now.plusSeconds(300))
        .claim("scope", "orders.read")
        .build();

    JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256).build();
    return testEncoder
        .encode(JwtEncoderParameters.from(header, claims))
        .getTokenValue();
}
```

For this test to be meaningful, `testEncoder` must be initialized with a test private key, and `JwtDecoder` with the matching public key and system validators. Never stub a fake `JwtDecoder` that blindly returns any JWT and call it a signature test. If another test forces the decoder to throw an exception, that test verifies only **error handling**, not cryptography.

Tests needed at this layer:

| Token sent in Bearer header | Expected outcome |
| --- | --- |
| JWT signed with right key, right `iss`, `aud`, `exp`, and sufficient authorities | Method invoked per permissions |
| JWT with invalid signature / not signed by trusted key | 401 |
| Expired JWT or `nbf` in the future | 401 |
| JWT with wrong issuer | 401 |
| JWT with audience `billing-api` instead of `orders-api` | 401 |
| Valid JWT lacking `orders.read` | 403 on route requiring read permission |
| Valid JWT with scope, but `sub` differs from order owner | 403 via `@PostAuthorize` |

**Important note on audience:** Not every default decoder configuration enforces the application's desired audience policy. Explicitly declare an audience validator—such as configuring `spring.security.oauth2.resourceserver.jwt.audiences` if supported by your Spring Boot version, or a dedicated `OAuth2TokenValidator<Jwt>`—and write tests confirming JWTs meant for other APIs are rejected. With multiple issuers/keys, each trust path must also be tested against the token issuance contract.

## 7. Testing opaque tokens and introspection

Opaque access tokens do not carry a JWT payload for the resource server to verify locally. The resource server calls `OpaqueTokenIntrospector` to check `active` status and retrieve attributes/scopes from the authorization server. Method security still evaluates the `GrantedAuthority` instances granted after introspection.

Spring Security Test supports `opaqueToken()` to supply a mock principal/authorities; example testing just the HTTP + method layer:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.springframework.security.core.authority.SimpleGrantedAuthority;

mvc.perform(get("/api/orders/42")
    .with(opaqueToken()
        .attributes(attrs -> attrs.put("sub", "user-42"))
        .authorities(new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

This assumes the API is configured as an **opaque-token resource server** rather than JWT; `opaqueToken()` only simulates a user accepted by introspection. To test revocation, send requests with a real Bearer token through a mock introspection endpoint (e.g., a test HTTP server):

1. Token `T1` returns `active: true` with scope `orders.read` → read method executes when authorized.
2. Token `T2` returns `active: false` → 401 before method security.
3. Token `T3` returns `active: true` without required scope → 403.
4. If introspection results are cached, test the propagation delay after changing `active` status and verify the application's caching policy.

Never send a **refresh token** to an HTTP API to invoke business methods. Refresh tokens belong to token-exchange flows at the authorization server; testing refresh token rotation/reuse detection is a separate test group. For self-verified JWTs, denying a method by permission does not prove the access token was revoked: test revocation mechanisms, short lifetimes, denylists, or token introspection separately per design.

## 8. Negative test matrix before release

| Scenario | Expected outcome | Appropriate test layer |
| --- | --- | --- |
| Missing Bearer token | 401 | HTTP |
| Token with invalid signature/expired/wrong issuer | 401 | HTTP + real decoder |
| Token intended for another audience | 401 | HTTP + audience validator |
| Has `SCOPE_orders.read`, order owner matches `sub` | 200 | MockMvc `jwt()` + method |
| Has read scope, order owner differs from `sub` | 403 | MockMvc `jwt()` + method |
| Has `ROLE_ORDER_APPROVER` only, lacks write scope | 403 | MockMvc `jwt()` + method |
| Has write scope only, lacks approver role | 403 | MockMvc `jwt()` + method |
| Both write scope and approver role present | 204 | MockMvc `jwt()` + method |
| Unknown role like `super_admin` | Does not automatically grant `ROLE_ORDER_APPROVER` | Unit converter + HTTP |
| `app_roles` claim wrong type or null | Grants no role authority | Unit converter |
| Opaque token no longer `active` | 401 | HTTP + introspection |
| Right role/scope, wrong tenant | 403 | Method + tenant-aware access policy |

Note on HTTP status codes: typically **401** means the request could not be authenticated or the token is invalid, while **403** means authenticated but lacking permissions. Actual returned status codes also depend on `AuthenticationEntryPoint`, `AccessDeniedHandler`, exception types, and security filter configuration. When a test fails, inspect the entry point response and relevant logs to identify which layer blocked the call.

Mistakes that make tests look green while providing little value:

- **Testing only 200:** Fails to catch overly broad newly granted roles. Add cases missing each condition individually and cross-owner cases.
- **Using `@WithMockUser(roles="ADMIN")` for every test:** `roles` prepends `ROLE_`, whereas `authorities` uses literal strings. If production checks `SCOPE_orders.write`, tests must provide the exact `SCOPE_orders.write`.
- **Mocking the service in `@WebMvcTest`:** Tests only the controller; `@PreAuthorize` on the real service does not run.
- **Using `new OrderService()`:** Bypasses the Spring AOP proxy, producing misleading method security test results.
- **Omitting `@EnableMethodSecurity`:** Annotations are ignored while happy-path tests still pass. Negative cases are critical for catching this.
- **Using `jwt().authorities(...)` with hand-built authorities:** Useful for isolating method policies, yet fails to verify the custom claim converter works. Add converter tests as in section 4.2.
- **Confusing 403 from CSRF with 403 from method security:** On POSTs, handle CSRF in the test before concluding the annotation is blocking properly.
- **Believing `jwt()` verifies signatures:** It is a test context helper that bypasses the decoder. Real-token tests as in section 6 are required.
- **Forgetting tenant or resource ownership checks:** Roles/scopes are coarse-grained permissions; individual order data still requires object access policies.

## 9. Practice exercises

Try extending the example:

1. Add a `tenant_id` claim to the JWT and a `tenantId` property to `OrderView`. Protect the method so users cannot read orders belonging to another tenant. Write tests for both same-tenant and cross-tenant cases.
2. Change the IdP configuration from `scope` to `scp`. Write a test proving the old converter misses the new scope; update the converter and verify no roles outside the allowlist are granted.
3. Generate a JWT signed by a test key with `aud = billing-api`. Write a test expecting 401 when sent to `orders-api`, then verify the audience validator is actually enabled.
4. Add a rule allowing `ROLE_ORDER_APPROVER` to approve only `PENDING` orders. Test 403 when state is invalid or return a business error per application contract; clearly distinguish authentication, authorization, and state rules.
5. Write an opaque introspection test returning `active: false` and verify the service is never invoked.

### Key takeaways

Testing token-based method security must answer two distinct questions: **"Inside the application, do authorities and claims actually block the right methods?"** and **"Are external tokens properly verified before those authorities are trusted?"** `@WithMockUser` and `jwt()` answer the first question quickly and cleanly; real Bearer requests passing through `JwtDecoder` or `OpaqueTokenIntrospector` answer the second. A trustworthy test suite must cover permitted cases, denied cases, malformed claims, and the boundaries among scope, role, audience, and resource owner.

### References

- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security Reference — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security Reference — Testing OAuth 2.0 Resource Servers](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security Reference — JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security Reference — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
