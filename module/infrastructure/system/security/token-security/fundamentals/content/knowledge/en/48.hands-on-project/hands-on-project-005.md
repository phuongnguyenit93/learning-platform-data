# Map Scopes to Authorities

## 1. Hands-on Problem

A system has an Authorization Server that issues access tokens to applications and a set of Spring Boot Resource Servers that receive requests. Tokens carry OAuth scopes, such as `orders:read` or `inventory:read`. Inside the application, Spring Security needs a clear set of **GrantedAuthority** instances to decide which endpoints may be called.

If each controller parses the scope string itself, splits on whitespace, and performs comparisons manually, authorization logic becomes duplicated, hard to review, and prone to divergence across APIs. If scopes are mapped arbitrarily to roles, a narrow scope can accidentally turn into broad administrative privileges. This project builds a Resource Server with an explicit scope contract, maps allowed scopes into application authorities, and applies those authorities in URL authorization, method security, and testing.

This lesson belongs to the **Hands-on Project** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The project brings together trust models and secure token lifecycles, JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, issuers, claims, scopes, audiences, storage, and revocation. The implementation focuses on access tokens at the Resource Server; refresh tokens are handled at the Authorization Server/Client according to their respective roles.

Upon completion, learners can:

1. Distinguish OAuth scopes from Spring Security authorities and roles.
2. Design a scope → authority mapping table following the principle of least privilege.
3. Configure Spring Security Resource Server to convert scopes in a JWT into `GrantedAuthority` instances.
4. Validate issuer, audience, lifetime, and signature before granting permissions.
5. Protect endpoints using `hasAuthority` and `@PreAuthorize`.
6. Write unit tests, integration tests, and negative tests for missing permissions or out-of-context tokens.

## 2. Scenario and Project Scope

Build part of an order management system consisting of two APIs:

- **Orders API:** read orders, create orders, and cancel orders.
- **Inventory API:** read inventory.

The Authorization Server issues access tokens to clients. The Resource Server validates the token and then converts scopes into internal authorities.

### 2.1. Scope Contract

| OAuth Scope | Application GrantedAuthority | Business Permission |
| --- | --- | --- |
| `orders:read` | `ORDER_READ` | Read orders. |
| `orders:write` | `ORDER_WRITE` | Create orders. |
| `orders:cancel` | `ORDER_CANCEL` | Cancel orders. |
| `inventory:read` | `INVENTORY_READ` | Read inventory. |

This mapping is an allowlist. Only declared scopes produce authorities. Unknown scopes, misspelled scopes, or scopes not yet supported by the application must not automatically turn into permissions.

### 2.2. What the Project Does

- Receives Bearer access tokens from HTTP requests.
- Verifies JWT signature, issuer, audience, and timestamps.
- Reads the space-delimited `scope` string claim.
- Converts known scopes into application authorities.
- Applies authorities to endpoints and methods.
- Returns 401 when the token is invalid; returns 403 when the token is valid but lacks permissions.

### 2.3. What Is Out of Scope

The project does not build an Authorization Server, does not issue refresh tokens, and does not implement user login mechanisms. In production, the issuer is responsible for issuing tokens; the Resource Server is responsible for validating tokens and enforcing permissions for its APIs.

## 3. Overall Architecture

~~~mermaid
flowchart LR
    C[OAuth Client] -->|Bearer access token| RS[Spring Resource Server]
    AS[Authorization Server] -->|JWT + scope| C
    RS --> V[JWT Decoder / Validators]
    V -->|Valid JWT| M[Scope-to-Authority Converter]
    M --> A[GrantedAuthority]
    A --> Z[URL / Method Authorization]
    Z --> API[Orders API / Inventory API]
    Z -->|Missing authority| D[403 Forbidden]
    V -->|Token invalid| U[401 Unauthorized]
~~~

Processing flow:

1. Client sends a request with `Authorization: Bearer <access-token>`.
2. Spring Security Resource Server extracts the Bearer token.
3. JWT decoder verifies the signature and validators such as issuer, audience, `exp`, and `nbf`.
4. `JwtAuthenticationConverter` invokes the scope → authority converter.
5. Spring builds an `Authentication` containing the `GrantedAuthority` list.
6. Authorization rules check required authorities.
7. The controller runs only when the request is authorized.

Scopes do not replace token validation. The converter is only invoked in the authentication pipeline after the JWT is accepted by the decoder.

## 4. Distinguish Scope, Authority, and Role

The three concepts are related but not identical:

| Concept | Meaning | Example |
| --- | --- | --- |
| OAuth scope | Permission or scope granted to the client in the access token | `orders:read` |
| Spring `GrantedAuthority` | Permission Spring Security uses to make authorization decisions | `ORDER_READ` |
| Role | Group of permissions in an organizational/application model | `ROLE_ORDER_OPERATOR` |

A scope typically represents a permission granted to a client for a resource. An authority is an internal representation used by the application to protect endpoints or methods. A role can bundle multiple authorities, but an administrative role should not be inferred from a simple read/write scope.

### 4.1. How Spring Security Handles Scopes by Default

When using Resource Server JWT with default configuration, Spring Security typically converts values in the `scope` claim (or `scp` claim depending on token structure) into authorities prefixed with `SCOPE_`.

Example:

| Scope in Token | Default Authority |
| --- | --- |
| `orders:read` | `SCOPE_orders:read` |
| `orders:write` | `SCOPE_orders:write` |

In that case, you can write `hasAuthority("SCOPE_orders:read")`. This project uses business-oriented authority names like `ORDER_READ` to decouple the internal contract from the issuer's scope naming convention. Both approaches are valid as long as they are defined, tested, and applied consistently.

Do not use `hasRole("ORDER_READ")` if the converter produces `ORDER_READ`: `hasRole` typically prepends the `ROLE_` prefix automatically. Use `hasAuthority("ORDER_READ")`, or intentionally create `ROLE_...` authorities if designing a role model.

## 5. Design the Access Token Contract

Sample JWT for the Orders API:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-1842",
  "aud": ["orders-api"],
  "iat": 1893452400,
  "exp": 1893452700,
  "jti": "token-8b71",
  "scope": "orders:read inventory:read"
}
~~~

This is an illustrative payload; JWT signatures are generated by the issuer and must never be bypassed in real systems. `aud` must include the target resource server. If the same token needs to call multiple APIs, the architecture must explicitly define the audience/resources per profile; do not assume every API accepts the same token.

### 5.1. Scope Rules

- Scopes are case-sensitive strings; the contract must enforce consistent spelling.
- The `scope` claim is commonly a space-delimited string of scopes.
- Some issuers use an array `scp` claim; support it only if the issuer's contract specifies it.
- Do not split scopes on commas unless the issuer explicitly issues them in that format.
- Do not infer `orders:write` or `ROLE_ADMIN` from `orders:read` using heuristic rules.
- Scopes unrecognized by the application may be ignored; they must not create new authorities.
- If policy requires accepting only known scopes, a dedicated validator can be added to reject tokens containing out-of-contract scopes.

### 5.2. Audience Rules

A valid scope with the wrong audience must still be rejected. For example, a token carrying `orders:read` intended only for `inventory-api` must not be accepted to call the Orders API. Authority mapping cannot fix an audience mismatch and must not replace audience validation.

## 6. Suggested Project Structure

Example packages:

~~~text
src/main/java/com/example/security/
  config/
    SecurityConfig.java
    JwtDecoderConfig.java
  authorization/
    ScopeToAuthorityConverter.java
    ScopeAuthorityMapping.java
  orders/
    OrdersController.java
  inventory/
    InventoryController.java

src/test/java/com/example/security/
  authorization/
    ScopeToAuthorityConverterTest.java
  integration/
    ScopeAuthorizationIntegrationTest.java
~~~

Required dependencies:

- Spring Boot Web.
- Spring Security.
- OAuth2 Resource Server.
- Spring Security Test.
- JUnit 5 and AssertJ (or an equivalent assertion library).

Spring Boot and Spring Security versions must align with the project's BOM. The APIs in the examples follow the Spring Security 6 model; if your project uses a different version, verify method signatures before copying.

## 7. Declare the Scope Mapping Table

Do not scatter scope and authority strings across controllers. Create a centralized mapping table:

~~~java
package com.example.security.authorization;

import java.util.Map;

public final class ScopeAuthorityMapping {

    private ScopeAuthorityMapping() {
    }

    public static final Map<String, String> SCOPE_TO_AUTHORITY = Map.of(
        "orders:read", "ORDER_READ",
        "orders:write", "ORDER_WRITE",
        "orders:cancel", "ORDER_CANCEL",
        "inventory:read", "INVENTORY_READ"
    );
}
~~~

This table is a security contract. When adding a new scope, review:

1. Which issuer grants the scope and to which clients?
2. Which resource servers are permitted to accept the scope?
3. What operations does the corresponding authority allow?
4. Which endpoints/methods use the authority?
5. Which positive and negative tests prove the permissions are accurate?

Do not auto-generate authorities by uppercasing scopes or replacing `:` characters. Automatic name translation easily creates unintended privileges when the issuer introduces new scopes.

## 8. Write ScopeToAuthorityConverter

The converter reads scopes from the JWT and produces only authorities present in the allowlist. The example supports the standard string `scope` claim and the array `scp` claim per some issuers' contracts.

~~~java
package com.example.security.authorization;

import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import java.util.Arrays;

import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Component;

@Component
public final class ScopeToAuthorityConverter
        implements Converter<Jwt, Collection<GrantedAuthority>> {

    private final Map<String, String> scopeMapping =
        ScopeAuthorityMapping.SCOPE_TO_AUTHORITY;

    @Override
    public Collection<GrantedAuthority> convert(Jwt jwt) {
        Set<GrantedAuthority> authorities = new LinkedHashSet<>();

        for (String scope : extractScopes(jwt)) {
            String authority = scopeMapping.get(scope);
            if (authority != null) {
                authorities.add(new SimpleGrantedAuthority(authority));
            }
        }

        return authorities;
    }

    private Set<String> extractScopes(Jwt jwt) {
        Set<String> scopes = new LinkedHashSet<>();

        Object scopeClaim = jwt.getClaims().get("scope");
        Object scpClaim = jwt.getClaims().get("scp");
        if (scopeClaim instanceof String scopeValue) {
            Arrays.stream(scopeValue.trim().split("\\s+"))
                .filter(value -> !value.isBlank())
                .forEach(scopes::add);
        } else if (scpClaim instanceof Collection<?> values) {
            for (Object value : values) {
                if (value instanceof String scope && !scope.isBlank()) {
                    scopes.add(scope);
                }
            }
        }

        return scopes;
    }
}
~~~

Key points to note:

- `LinkedHashSet` deduplicates scopes and preserves deterministic ordering for readable tests.
- Mapping creates authorities only when the scope is in the allowlist.
- Malformed claim types grant no permissions.
- Unknown scopes are ignored; if no required authority remains, the request is denied at the authorization layer.
- The converter does not verify signature, issuer, audience, or expiry; those belong to the JWT decoder/validators.

If the issuer only uses the `scope` claim, you can drop the `scp` branch to keep the contract minimal. When both claims appear, the example prioritizes string `scope` and falls back to `scp` only if `scope` is not a string; pick one canonical format matching the issuer contract. Do not support multiple claim formats "just in case" without a concrete issuer contract and corresponding tests.

## 9. Wire the Converter into JwtAuthenticationConverter

Spring Security uses `JwtAuthenticationConverter` to convert a valid JWT into an `Authentication`. Configure the custom authority converter:

~~~java
@Bean
JwtAuthenticationConverter jwtAuthenticationConverter(
        ScopeToAuthorityConverter scopeConverter) {

    JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();
    converter.setJwtGrantedAuthoritiesConverter(scopeConverter);
    converter.setPrincipalClaimName("sub");
    return converter;
}
~~~

`sub` is used as the principal name in the example. If the system needs a different identifier, choose a stable, trustworthy claim that avoids confusing user subjects with client/workload identities.

Do not put sensitive data into the principal name or logs just because a claim is present. The principal is an identifier for the security context; it does not replace audit actor/workload metadata.

## 10. Configure Resource Server and Authorization

~~~java
@Configuration
@EnableMethodSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(
            HttpSecurity http,
            JwtAuthenticationConverter jwtAuthenticationConverter)
            throws Exception {

        return http
            // Only disable CSRF when this is a stateless API using Bearer tokens,
            // not authenticating via browser cookies/sessions.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("ORDER_READ")
                .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                    .hasAuthority("ORDER_CANCEL")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("ORDER_WRITE")
                .requestMatchers(HttpMethod.GET, "/api/inventory/**")
                    .hasAuthority("INVENTORY_READ")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(jwt -> jwt
                    .jwtAuthenticationConverter(jwtAuthenticationConverter)))
            .build();
    }
}
~~~

Matcher ordering matters. The specific matcher for cancellation must be placed before the general POST matcher; otherwise, cancel requests could be evaluated against `ORDER_WRITE`. When designing real endpoints, clearer HTTP methods/paths can help avoid overlap.

A controller can also use method security to protect business operations:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrdersController {

    @GetMapping
    @PreAuthorize("hasAuthority('ORDER_READ')")
    public List<OrderDto> findOrders() {
        return List.of();
    }

    @PostMapping
    @PreAuthorize("hasAuthority('ORDER_WRITE')")
    public OrderDto createOrder(@RequestBody CreateOrderRequest request) {
        return new OrderDto();
    }

    @PostMapping("/{id}/cancel")
    @PreAuthorize("hasAuthority('ORDER_CANCEL')")
    public void cancelOrder(@PathVariable String id) {
    }
}
~~~

The controller example returns dummy data to focus on security. In real applications, the service layer must also check permissions on individual orders, tenants, and resources; `ORDER_READ` does not automatically allow reading orders across all tenants.

## 11. Verify Issuer and Audience

A token with matching scopes must still be rejected if it is not signed by a trusted issuer or is not intended for the current API.

Example configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com

app:
  security:
    required-audience: orders-api
~~~

`issuer-uri` enables Spring to configure the metadata/JWKS source and issuer/time validators as configured. API-specific audience validation must be added. Example bean for Spring Security 6:

~~~java
@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://identity.example.com";
    String requiredAudience = "orders-api";

    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withIssuerLocation(issuer).build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audience = jwt -> {
        if (jwt.getAudience().contains(requiredAudience)) {
            return OAuth2TokenValidatorResult.success();
        }
        OAuth2Error error = new OAuth2Error(
            "invalid_token",
            "Required audience is missing",
            null
        );
        return OAuth2TokenValidatorResult.failure(error);
    };

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(issuerAndTime, audience));
    return decoder;
}
~~~

These validators gate the token before authority mapping has any meaning. If the project already has a `JwtDecoder` bean, integrate the audience validator into the existing decoder rather than creating a second conflicting bean. JWKS, algorithms, and issuer configuration must come from trusted config; never load `jku` or arbitrary key URLs from the token for verification.

The YAML and bean above use the same illustrative issuer and audience. In real applications, bind these two values from environment-specific configuration (such as `@ConfigurationProperties`) rather than keeping literals in source code; only one `JwtDecoder` bean should be responsible for token validation.

## 12. Protect Permissions at the Business Layer

An authority is usually an API-level or action-group permission. It is rarely sufficient on its own to decide whether the caller can operate on a specific record.

For example:

- `ORDER_READ` allows invoking the read-orders operation.
- The service must still verify that the order belongs to a tenant the subject is authorized to access.
- `ORDER_CANCEL` allows invoking the cancel operation, but may require checking order status and approver policy.
- A service token with inventory read authority is not implicitly allowed to view inventory data for every tenant.

Verified principal/claims can be extracted to pass subject and tenant context into domain authorization. Never use `tenant_id` from a request body as proof of authorization; it must be checked against trusted claims or server-side policies.

## 13. Unit Tests for ScopeToAuthorityConverter

### 13.1. Known Scopes Are Mapped

~~~java
class ScopeToAuthorityConverterTest {

    private final ScopeToAuthorityConverter converter =
        new ScopeToAuthorityConverter();

    @Test
    void mapsKnownScopesToApplicationAuthorities() {
        Jwt jwt = Jwt.withTokenValue("test-token")
            .header("alg", "RS256")
            .claim("scope", "orders:read inventory:read")
            .build();

        Set<String> authorities = converter.convert(jwt).stream()
            .map(GrantedAuthority::getAuthority)
            .collect(Collectors.toSet());

        assertThat(authorities)
            .containsExactlyInAnyOrder("ORDER_READ", "INVENTORY_READ");
    }
}
~~~

### 13.2. Unknown Scopes Produce No Authority

~~~java
@Test
void ignoresUnknownScopes() {
    Jwt jwt = Jwt.withTokenValue("test-token")
        .header("alg", "RS256")
        .claim("scope", "orders:read platform:super-admin")
        .build();

    Set<String> authorities = converter.convert(jwt).stream()
        .map(GrantedAuthority::getAuthority)
        .collect(Collectors.toSet());

    assertThat(authorities).containsExactly("ORDER_READ");
    assertThat(authorities).doesNotContain("ROLE_ADMIN", "PLATFORM_SUPER_ADMIN");
}
~~~

### 13.3. Whitespace, Duplicates, and `scp` Claim Handling

~~~java
@Test
void parsesWhitespaceAndDeduplicatesScopes() {
    Jwt jwt = Jwt.withTokenValue("test-token")
        .header("alg", "RS256")
        .claim("scope", "  orders:read   orders:read  ")
        .build();

    assertThat(converter.convert(jwt))
        .extracting(GrantedAuthority::getAuthority)
        .containsExactly("ORDER_READ");
}

@Test
void supportsScpArrayWhenIssuerContractUsesIt() {
    Jwt jwt = Jwt.withTokenValue("test-token")
        .header("alg", "RS256")
        .claim("scp", List.of("orders:write", "inventory:read"))
        .build();

    assertThat(converter.convert(jwt))
        .extracting(GrantedAuthority::getAuthority)
        .containsExactlyInAnyOrder("ORDER_WRITE", "INVENTORY_READ");
}
~~~

The unit tests above test pure mapping logic. They do not verify JWT signatures, issuer, audience, or that Spring Security actually invokes the converter in the filter chain.

## 14. Integration Tests for Authorization

Integration tests must send requests through the Security Filter Chain to prove the converter is wired properly.

Conceptual example using MockMvc and a mocked `JwtDecoder` in tests:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ScopeAuthorizationIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    JwtDecoder jwtDecoder;

    @Test
    void readScopeCanCallGetOrders() throws Exception {
        given(jwtDecoder.decode("test-token"))
            .willReturn(jwt("test-token", "orders:read"));

        mockMvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer test-token"))
            .andExpect(status().isOk());
    }

    @Test
    void readScopeCannotCreateOrder() throws Exception {
        given(jwtDecoder.decode("test-token"))
            .willReturn(jwt("test-token", "orders:read"));

        mockMvc.perform(post("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer test-token")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"item\":\"book\"}"))
            .andExpect(status().isForbidden());
    }

    private Jwt jwt(String token, String scope) {
        return Jwt.withTokenValue(token)
            .header("alg", "RS256")
            .claim("iss", "https://identity.example.com")
            .claim("aud", List.of("orders-api"))
            .claim("sub", "user-1842")
            .claim("scope", scope)
            .build();
    }
}
~~~

This is an integration test of the authorization chain, but because `JwtDecoder` is mocked, it does not prove real signature verification. Additional tests with a test issuer/JWKS or a real configured decoder are required to verify signature, issuer, audience, and expiry.

### 14.1. 401 and 403 Expectations

| Scenario | Typically Expected HTTP Status | Reason |
| --- | --- | --- |
| No Bearer token sent to an authenticated endpoint | 401 | No valid `Authentication` present. |
| Token with invalid signature/issuer/audience or expired | 401 | Token failed authentication. |
| Valid token missing required authority | 403 | Authenticated, but not authorized for the operation. |
| Token with valid scope and mapped authority | 200/201/204 per endpoint | Both authentication and authorization succeed. |

Actual responses may be standardized by an exception handler or API gateway, but missing-permission failures must never turn into successful responses.

## 15. Project Test Matrix

| ID | Case | Expected Result |
| --- | --- | --- |
| SCOPE-001 | `orders:read` | Produces `ORDER_READ`. |
| SCOPE-002 | `orders:write` | Produces `ORDER_WRITE`. |
| SCOPE-003 | `orders:cancel` | Produces `ORDER_CANCEL`. |
| SCOPE-004 | `inventory:read` | Produces `INVENTORY_READ`. |
| SCOPE-005 | Multiple valid scopes | Produces the corresponding set of authorities. |
| SCOPE-006 | Unknown scope | Produces no authority. |
| SCOPE-007 | Duplicate scope | Authority appears only once. |
| SCOPE-008 | Extra whitespace | Parsed per contract, creates no empty scopes. |
| SCOPE-009 | Wrong type for `scope` claim | Grants no authorities from malformed claim. |
| SCOPE-010 | Array `scp` claim | Processed only if specified by issuer contract. |
| SCOPE-011 | Wrong case | Does not match mapping if contract is case-sensitive. |
| SCOPE-012 | No scopes | Authentication may succeed, but cannot call endpoints requiring authorities. |
| SCOPE-013 | Has `orders:read`, calls GET Orders | Allowed if other validators pass. |
| SCOPE-014 | Has `orders:read`, calls POST Orders | 403. |
| SCOPE-015 | Has `orders:write`, calls POST Orders | Allowed if other validators pass. |
| SCOPE-016 | Has `orders:write`, calls GET Orders | 403 if `orders:read` is absent. |
| SCOPE-017 | Has `inventory:read`, calls Orders API | 403. |
| SCOPE-018 | Token with wrong audience | 401; converter cannot grant permissions to bypass it. |
| SCOPE-019 | Token with wrong issuer/signature | 401. |
| SCOPE-020 | Expired token or before `nbf` | 401 per time validator. |
| SCOPE-021 | Valid scope but tenant does not belong to subject | Denied by domain authorization. |
| SCOPE-022 | URL matchers and `@PreAuthorize` | Both layers enforce consistently. |
| SCOPE-023 | Client passes token in query string | API rejects this token transport per policy. |
| SCOPE-024 | Raw token appears in logs | Log hygiene test must detect and fail. |

## 16. Try Calling the API

Assume the application runs locally and you have a test JWT signed by a test issuer. Never use production tokens in terminals, documentation, or test fixtures.

Request to read orders:

~~~http
GET /api/orders HTTP/1.1
Host: localhost:8080
Authorization: Bearer <test-access-token-with-orders-read>
~~~

Request to create an order:

~~~http
POST /api/orders HTTP/1.1
Host: localhost:8080
Authorization: Bearer <test-access-token-with-orders-write>
Content-Type: application/json

{
  "item": "book"
}
~~~

Vary the scopes in the test token to observe 200/201 when the authority matches and 403 when the authority is missing. If the token has the scope but the wrong audience, 401 is expected because the decoder must reject it before authorization is evaluated.

## 17. Common Pitfalls When Mapping Scopes

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Using `hasRole` for authorities without `ROLE_` prefix | Permissions fail to match as expected | Use `hasAuthority` or intentionally standardize role prefixes. |
| Using raw scopes in one controller and internal authorities in another | Inconsistent authorization rules | Choose one contract and centralize mapping. |
| Auto-uppercasing every scope | New scopes can grant unintended privileges | Use an explicit scope → authority allowlist. |
| Trusting scope claims before verifying the JWT | Forged tokens can self-declare permissions | Convert only after the decoder validates the token. |
| Omitting audience checks | Tokens meant for other APIs get accepted | Add a per-resource-server audience validator. |
| Confusing 401 with 403 | Hard to distinguish authentication errors from permission errors | Invalid tokens return 401; missing authorities return 403 per contract. |
| Using `ORDER_READ` to read all tenants | API authority mistaken for permission over all records | Check tenant/resource at the domain layer. |
| Mapping `admin` to overly broad admin roles | Narrow scope turns into system-wide privilege | Isolate privileged policies and require separate approvals/trusted claims. |
| Ignoring unknown scopes without monitoring | Issuer contract changes go unnoticed | Add metrics/alerts for out-of-allowlist scopes if needed. |
| Testing the converter without testing the filter chain | Converter may not actually be wired into the Resource Server | Write MockMvc integration tests using Bearer authentication. |

## 18. Security and Operational Requirements

- Accept tokens only from configured trusted issuers.
- Verify signatures and permit only approved algorithms.
- Validate audience/resource, `exp`, `nbf`, and token profile.
- Use a scope allowlist; never auto-grant authorities for unknown claims.
- Distinguish scopes, authorities, roles, and domain permissions.
- Never store or log raw access tokens, refresh tokens, or Authorization headers.
- Never cache authorities/tokens across different subjects, tenants, audiences, or client contexts.
- Monitor unknown scopes, JWT validation errors, 401/403 counts, and mapping changes.
- Review mapping updates as security changes; update tests at the same time.
- When a scope is revoked, account for already-issued tokens, caches, and revocation mechanisms per the issuer/resource server architecture.

A scope-to-authority converter is only one link in authorization. It does not replace identity verification, data-level permission checks, tenant isolation, or token revocation processes.

## 19. Acceptance Criteria and Deliverables

The project is considered complete when all of the following are present:

1. Scope → authority table reviewed by owners and under version control.
2. Resource Server validates JWTs before mapping authorities.
3. Issuer, audience, and timestamps are validated.
4. Converter maps only scopes in the allowlist.
5. Endpoints/methods consistently use `hasAuthority` or `@PreAuthorize`.
6. Unit tests cover valid scopes, unknown scopes, duplicates, whitespace, and malformed claim types.
7. Integration tests pass through the Security Filter Chain, proving 200/403 per permissions.
8. Negative tests prove tokens with wrong signature/issuer/audience/expired status return 401.
9. Domain authorization tests exist for tenant/resource isolation.
10. Logs and test outputs contain no bearer tokens or secrets.

Deliverables:

- Source code for scope mapping and JWT authentication converter.
- Security configuration and audience validator.
- Sample Orders/Inventory endpoints.
- Unit test and integration test reports.
- Scope contract documentation, permission table, and instructions for adding new scopes.

## 20. Extending the Project

After completing the baseline version, you can extend:

- **Opaque tokens:** replace the JWT decoder with introspection, then reuse the same authority mapping on attributes confirmed by the authorization server.
- **Role mapping:** add a dedicated role claim with an allowlist and `ROLE_` prefix; do not mix roles with scopes if their semantics differ.
- **Tenant-aware authorization:** verify tenant and resource ownership at the service layer.
- **Policy engine:** integrate a policy decision point for dynamic permissions based on subject, actor, resource, and context.
- **Revocation:** measure delay when an access token/grant is revoked and introspection caches are refreshed.
- **Audit:** record subject, client/actor, audience, authority decision, resource, and correlation ID without logging raw tokens.

## 21. Conclusion and References

Mapping scopes to authorities establishes a clear boundary between permissions issued by the issuer in an access token and permission names used by the application to protect APIs. An explicit allowlist prevents newly introduced scopes from accidentally turning into new privileges. Spring Security can convert a JWT into an `Authentication`, but the Resource Server must still verify signature, issuer, audience, and lifetime before using scopes to make decisions.

When implementing, test both directions: valid tokens with the right authorities are granted access, and tokens with wrong audience/signature or missing scopes are rejected. API authorities must also be combined with tenant/resource checks at the business layer. This keeps token permissions aligned with the actual context of each request.

References:

- **RFC 6749 — OAuth 2.0 Authorization Framework:** defines scopes in authorization requests and access token contexts.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** how to transmit and protect Bearer access tokens.
- **RFC 7519 — JSON Web Token:** JWT structure and registered claims.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** JWT profile for access tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking opaque token status.
- **Spring Security Reference — OAuth 2.0 Resource Server JWT:** JWT decoders, authentication converters, and authority mapping.
- **Spring Security Reference — Method Security:** protecting methods with `@PreAuthorize` and authorities.
