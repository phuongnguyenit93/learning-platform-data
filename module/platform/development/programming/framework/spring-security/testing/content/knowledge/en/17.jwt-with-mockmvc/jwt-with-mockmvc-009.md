# Invoking the Real Authority Converter to Test Custom Mapping Rules

When testing an API protected by JWT, the key condition is not merely "having a token grants access", but **which authorities the JWT claims are turned into**. An application might accept `scope`, `scp`, `roles`, `app_roles`, or nested claims, then apply renaming rules, prefixes, role normalization, and combine multiple authority sources. If a test injects `ROLE_REVIEWER` directly into the `SecurityContext`, a bug in the claim-to-`GrantedAuthority` converter can still slip through.

In the **SPRING_SECURITY_TESTING** module, we use `spring-security-test` to verify authentication, authorization, and HTTP protection on Servlet and Reactive applications. This lesson belongs to the **JWT with MockMvc** chapter and focuses on three levels of testing: calling the **real converter** directly to prove mapping rules; passing that same converter into MockMvc's `jwt()`; and sending `Authorization: Bearer ...` through the filter chain to confirm **the application configuration actually uses the converter**. Both allowed and denied cases must be tested.

## 1. The Problem: Token Claims Differ from the Authorities Spring Security Checks

Suppose the system issues a JWT with an illustrative payload:

```json
{
  "sub": "user-42",
  "scope": "documents.read",
  "app_roles": ["reviewer"]
}
```

The application defines these rules:

| Source in JWT | Mapping rule | Required authority |
| --- | --- | --- |
| `scope: "documents.read"` | Keep Spring Security's default scope mapping | `SCOPE_documents.read` |
| `app_roles: ["reviewer"]` | Uppercase allowlisted roles and add `ROLE_` | `ROLE_REVIEWER` |
| `app_roles: ["viewer"]` | Same rule, without reviewer permission | `ROLE_VIEWER` |
| `app_roles: ["super_admin"]` | Role not on the allowlist | No authority produced from this role |
| Missing claim or wrong data type | Ignore invalid parts, do not guess permissions | No corresponding authority |

Two demo endpoints:

- `GET /api/documents` requires `hasAuthority("SCOPE_documents.read")`.
- `GET /api/reviews` requires `hasRole("REVIEWER")`; Spring Security looks for the `ROLE_REVIEWER` authority.

The default `JwtGrantedAuthoritiesConverter` typically reads `scope` or `scp` and converts each scope into `SCOPE_...`. It **does not automatically know** business rules for `app_roles`. Thus, even if a JWT contains `"app_roles": ["reviewer"]`, a test that supplies `ROLE_REVIEWER` directly does not prove that this mapping logic actually ran.

On a Servlet resource server, the complete configuration verification flow looks like:

```mermaid
flowchart TD
    A[MockMvc sends Authorization: Bearer token] --> B[BearerTokenAuthenticationFilter]
    B --> C[JwtAuthenticationProvider]
    C --> D[JwtDecoder]
    D --> E[JwtAuthenticationConverter]
    E --> F[Real AppRolesAuthoritiesConverter]
    F --> G[Authentication containing GrantedAuthority]
    G --> H{AuthorizationFilter: sufficient authority?}
    H -->|Yes| I[HTTP 200]
    H -->|No| J[HTTP 403]
```

If the request lacks matching credentials or the JWT is rejected by the decoder, the authentication flow typically ends with **401 Unauthorized**. If authenticated with a valid JWT that lacks the authority demanded by the endpoint, the outcome is typically **403 Forbidden**. Custom filters, entry points, or access-denied handlers can alter responses; the following examples use standard resource server behavior.

## 2. Implementing a Single Converter Shared by the Application and Tests

Create a `Converter<Jwt, Collection<GrantedAuthority>>` responsible for merging default scope authorities with the custom roles list. In this example, `app_roles` must be a list of strings; values are recognized only if they belong to `REVIEWER` or `VIEWER`.

```java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Set;

import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

public final class AppRolesAuthoritiesConverter
        implements Converter<Jwt, Collection<GrantedAuthority>> {

    private static final Set<String> ALLOWED_ROLES =
            Set.of("REVIEWER", "VIEWER");

    private final JwtGrantedAuthoritiesConverter scopes =
            new JwtGrantedAuthoritiesConverter();

    @Override
    public Collection<GrantedAuthority> convert(Jwt jwt) {
        Set<GrantedAuthority> result =
                new LinkedHashSet<>(scopes.convert(jwt));

        Object claim = jwt.getClaim("app_roles");
        if (!(claim instanceof Collection<?> roles)) {
            return result;
        }

        for (Object value : roles) {
            if (!(value instanceof String rawRole)) {
                continue;
            }
            String role = rawRole.trim().toUpperCase(Locale.ROOT);
            if (ALLOWED_ROLES.contains(role)) {
                result.add(new SimpleGrantedAuthority("ROLE_" + role));
            }
        }
        return result;
    }
}
```

Key things worth testing in this class:

1. `scopes.convert(jwt)` preserves Spring Security's standard `scope`/`scp` mapping.
2. `jwt.getClaim("app_roles")` reads decoded JWT data directly rather than pulling roles from a mock account.
3. `instanceof Collection<?>` prevents treating an arbitrary string as a role list.
4. `Locale.ROOT` ensures locale-independent uppercasing; `ALLOWED_ROLES` limits mapped roles per the demo policy.
5. `LinkedHashSet` deduplicates authorities when multiple claims yield the same authority.

**Trust boundary:** the converter is solely responsible for mapping. Checking signatures, issuer, expiration, audience, or other JWT constraints belongs to `JwtDecoder` and validation configuration. Only map roles from a JWT already trusted by the application. The allowlist above is illustrative; production systems must clearly define which issuer/claims are permitted to grant which roles.

## 3. Wiring the Converter into the Right Spring Security Flow

Create the converter bean and configure `JwtAuthenticationConverter` to use it. The Java DSL example below is for Spring Security Servlet (Spring Security 6+), using `GET` endpoints to isolate JWT/authority concerns from CSRF on mutating methods.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class JwtApiSecurityConfig {

    @Bean
    AppRolesAuthoritiesConverter appRolesAuthoritiesConverter() {
        return new AppRolesAuthoritiesConverter();
    }

    @Bean
    JwtAuthenticationConverter jwtAuthenticationConverter(
            AppRolesAuthoritiesConverter authorityConverter) {

        JwtAuthenticationConverter converter =
                new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(authorityConverter);
        // Keep the default principal name: the "sub" claim.
        return converter;
    }

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http, JwtAuthenticationConverter jwtConverter)
            throws Exception {

        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/documents")
                    .hasAuthority("SCOPE_documents.read")
                .requestMatchers(HttpMethod.GET, "/api/reviews")
                    .hasRole("REVIEWER")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(jwt -> jwt.jwtAuthenticationConverter(jwtConverter))
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .build();
    }
}
```

`JwtAuthenticationConverter` converts a `Jwt` into an `AbstractAuthenticationToken`, whereas `AppRolesAuthoritiesConverter` only converts a `Jwt` into a collection of `GrantedAuthority`. The two converters handle two different layers. Creating a dedicated bean and passing it to `jwt.jwtAuthenticationConverter(jwtConverter)` ensures the resource server uses the exact rules you wrote. Merely defining the `AppRolesAuthoritiesConverter` bean without wiring it into the resource server is not enough.

Mock controller for observing authorization:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class JwtDemoController {

    @GetMapping("/api/documents")
    String documents() {
        return "documents";
    }

    @GetMapping("/api/reviews")
    String reviews() {
        return "reviews";
    }
}
```

This example uses `spring-boot-starter-web`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-test`, and `spring-security-test`. The snippets assume the configuration and controller reside in packages scanned by the Spring Boot application. In production, configure a real `JwtDecoder` and validation rules matching your token issuer.

## 4. Level 1: Calling the Real Converter Directly to Verify Output Data

This is the fastest test to verify the exact mapping rules. Build a `Jwt` with the real claims you intend to support and call `convert` on the same converter class used by the application:

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppRolesAuthoritiesConverterTest {

    private final AppRolesAuthoritiesConverter converter =
            new AppRolesAuthoritiesConverter();

    @Test
    void mapsScopeAndCustomRole() {
        Jwt token = Jwt.withTokenValue("unit-test-token")
            .header("alg", "RS256")
            .subject("user-42")
            .claim("scope", "documents.read")
            .claim("app_roles", List.of("reviewer"))
            .build();

        Set<String> mapped = converter.convert(token)
            .stream()
            .map(GrantedAuthority::getAuthority)
            .collect(Collectors.toSet());

        assertEquals(
            Set.of("SCOPE_documents.read", "ROLE_REVIEWER"),
            mapped
        );
    }

    @Test
    void ignoresUnrecognizedRoleAndWrongClaimType() {
        Jwt token = Jwt.withTokenValue("wrong-type-token")
            .header("alg", "RS256")
            .subject("user-42")
            .claim("app_roles", "reviewer") // Wrong type: must be a list.
            .build();

        assertEquals(Set.of(), converter.convert(token)
            .stream()
            .map(GrantedAuthority::getAuthority)
            .collect(Collectors.toSet()));
    }
}
```

This test catches typos in claim names, wrong prefixes, dropped scopes, unexpected casing, or granting roles outside the allowlist. It does **not** yet prove `SecurityFilterChain` uses this converter and does not test HTTP status codes. Hence the next levels are needed.

## 5. Level 2: Passing the Real Converter into MockMvc's `jwt()`

The `jwt()` request post-processor in `spring-security-test` has an overload `authorities(Converter<Jwt, Collection<GrantedAuthority>>)`. Pass the application's real converter bean instead of duplicating the mapping algorithm inside the test.

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class JwtWithRealConverterMockMvcTest {

    @Autowired MockMvc mvc;
    @Autowired AppRolesAuthoritiesConverter realConverter;

    @Test
    void jwtPostProcessorUsesActualAuthorityMapping() throws Exception {
        Jwt token = Jwt.withTokenValue("test-token")
            .header("alg", "RS256")
            .subject("user-42")
            .claim("app_roles", List.of("reviewer"))
            .build();

        mvc.perform(get("/api/reviews")
                .with(jwt().jwt(token).authorities(realConverter)))
            .andExpect(status().isOk());
    }
}
```

Here `jwt().jwt(token)` supplies the mock `Jwt` to the request; `authorities(realConverter)` **invokes the real converter's mapping method** on that `Jwt`. MockMvc still traverses the HTTP authorization check, so a role mapping bug causes the test to stop returning `200`.

However, clearly distinguish the coverage boundaries:

- `jwt().authorities(new SimpleGrantedAuthority("ROLE_REVIEWER"))` **skips the mapping algorithm** because the test decides the result instead of the converter.
- `jwt().jwt(token)` without a custom converter passed uses the test post-processor's authority builder; never assume it discovers and runs the application's custom converter bean automatically.
- `jwt().jwt(token).authorities(realConverter)` does run the converter, yet `jwt()` **injects a mock `JwtAuthenticationToken` into the context**, so it does not prove `BearerTokenAuthenticationFilter`, `JwtDecoder`, and the `JwtAuthenticationConverter` wiring in production configuration are all hooked up properly.

To test that final link, send a request carrying a real bearer header to MockMvc.

## 6. Level 3: Sending a Bearer Request Through the Filter Chain, Mocking Only JwtDecoder

In a Spring Boot integration test, replace the `JwtDecoder` bean with a Mockito mock to specify which token decodes to which `Jwt`. **Keep the real converter beans and `SecurityFilterChain` configuration intact**. Because the request carries an `Authorization: Bearer ...` header, Spring Security must pass through the bearer filter, authentication provider, and the application's converter.

The example below uses `@MockitoBean` and `@MockitoSpyBean` (Spring Framework 6.2+/Spring Boot 3.4+). On older Spring Boot versions, use the matching mock declaration mechanism for that version without altering the test logic. `@MockitoSpyBean` lets you verify the real converter ran rather than relying solely on HTTP status codes.

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.ArgumentMatchers.same;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.response.SecurityMockMvcResultMatchers.authenticated;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class JwtAuthorityMappingIntegrationTest {

    @Autowired MockMvc mvc;

    @MockitoBean JwtDecoder jwtDecoder;

    @MockitoSpyBean AppRolesAuthoritiesConverter realConverter;

    private Jwt token(String tokenValue, String scope, List<String> roles) {
        return Jwt.withTokenValue(tokenValue)
            .header("alg", "RS256")
            .subject("user-42")
            .claim("scope", scope)
            .claim("app_roles", roles)
            .build();
    }

    @Test
    void bearerTokenWithReviewerClaimIsAllowed() throws Exception {
        Jwt decoded = token("valid-reviewer", "documents.read",
                            List.of("reviewer"));
        when(jwtDecoder.decode("valid-reviewer")).thenReturn(decoded);

        mvc.perform(get("/api/reviews")
                .header(HttpHeaders.AUTHORIZATION, "Bearer valid-reviewer"))
            .andExpect(status().isOk())
            .andExpect(authenticated().withUsername("user-42"));

        verify(jwtDecoder).decode("valid-reviewer");
        verify(realConverter).convert(same(decoded));
    }

    @Test
    void authenticatedUserWithoutReviewerRoleGets403() throws Exception {
        when(jwtDecoder.decode("viewer-only"))
            .thenReturn(token("viewer-only", "documents.read",
                              List.of("viewer")));

        mvc.perform(get("/api/reviews")
                .header(HttpHeaders.AUTHORIZATION, "Bearer viewer-only"))
            .andExpect(status().isForbidden());
    }

    @Test
    void scopeFromJwtGrantsDocumentAccess() throws Exception {
        when(jwtDecoder.decode("scope-only"))
            .thenReturn(token("scope-only", "documents.read", List.of()));

        mvc.perform(get("/api/documents")
                .header(HttpHeaders.AUTHORIZATION, "Bearer scope-only"))
            .andExpect(status().isOk());
    }

    @Test
    void reviewerRoleAloneDoesNotGrantDocumentScope() throws Exception {
        when(jwtDecoder.decode("role-only"))
            .thenReturn(token("role-only", "", List.of("reviewer")));

        mvc.perform(get("/api/documents")
                .header(HttpHeaders.AUTHORIZATION, "Bearer role-only"))
            .andExpect(status().isForbidden());
    }

    @Test
    void missingBearerTokenGets401() throws Exception {
        mvc.perform(get("/api/reviews"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void rejectedJwtGets401BeforeAuthorityMapping() throws Exception {
        when(jwtDecoder.decode("invalid-token"))
            .thenThrow(new BadJwtException("invalid JWT"));

        mvc.perform(get("/api/reviews")
                .header(HttpHeaders.AUTHORIZATION, "Bearer invalid-token"))
            .andExpect(status().isUnauthorized());
    }
}
```

In the first test, the **two `verify` calls** provide direct evidence: MockMvc reached `JwtDecoder.decode("valid-reviewer")` and then invoked **the exact `AppRolesAuthoritiesConverter` bean used by the application**. Simultaneously, `200` proves the converted authorities satisfy `hasRole("REVIEWER")`. With only `ROLE_VIEWER`, the request is authenticated but denied with `403`; when the bearer token is missing or the decoder rejects the JWT, the request is unauthenticated and rejected with `401`.

**Mock scope:** `@MockitoBean JwtDecoder` does not actually verify signatures, `iss`, `aud`, `exp`, or `nbf`. This test confirms integration across the HTTP filter, decoder **interface**, converter, and authorization. To test real decoding, signatures, and validation, you need a real `JwtDecoder` with test keys/JWK and validly or invalidly signed tokens. Never call a test using a mocked decoder a "JWT signature verification test".

## 7. Allow and Deny Matrix

Placing these cases side by side highlights the difference between **authentication** errors and **authorization** errors:

| Bearer token | `scope` | `app_roles` | Endpoint | Expected |
| --- | --- | --- | --- | --- |
| Valid | `documents.read` | `["reviewer"]` | `GET /api/reviews` | **200** due to `ROLE_REVIEWER` |
| Valid | `documents.read` | `["viewer"]` | `GET /api/reviews` | **403** missing `ROLE_REVIEWER` |
| Valid | `documents.read` | `[]` | `GET /api/documents` | **200** due to `SCOPE_documents.read` |
| Valid | Empty | `["reviewer"]` | `GET /api/documents` | **403** role does not substitute for scope |
| Valid | Empty | `["super_admin"]` | `GET /api/reviews` | **403** non-allowlisted role grants no authority |
| No header | — | — | `GET /api/reviews` | **401** |
| Rejected by `JwtDecoder` | — | — | `GET /api/reviews` | **401** |

An additional test case should pass `app_roles` as a string `"reviewer"` instead of an array. Under these rules, `ROLE_REVIEWER` must not be created. This catches silent claim-format changes from the identity provider.

When asserting the **exact** authority list, do so at the converter layer as in Section 4. In MockMvc, the `Authentication`'s authority set may include framework-internal entries depending on the Spring Security version; HTTP assertions should focus on the required permissions and allow/deny outcomes.

## 8. Choosing the Right Testing Strategy

| Approach | Runs custom mapping rules? | Tests JWT resource server wiring? | Best suited for |
| --- | --- | --- | --- |
| Unit test `converter.convert(jwt)` | **Yes** | No | Thoroughly testing claims, types, prefixes, normalization, allowlists |
| MockMvc `.with(jwt().authorities(...))` with hardcoded authorities | **No** | No | Testing an endpoint with known authorities |
| MockMvc `.with(jwt().jwt(jwt).authorities(realConverter))` | **Yes** | No | Combining real mapping with fast HTTP policy checks |
| MockMvc + `Authorization: Bearer` + mock `JwtDecoder` | **Yes**, if wired right | **Yes** | Verifying filter, authentication provider, converter, and 401/403 |
| Bearer + real `JwtDecoder` + signed token | **Yes** | **Yes** | Adding signature, issuer, expiration, and JWT validation checks |

A practical choice for most projects is keeping unit tests for many claim variations, using `jwt().authorities(realConverter)` for fast policy checks, and having at least one bearer test through the filter chain to confirm the converter is wired properly. This avoids building JWT signing infrastructure for dozens of tests while ensuring misconfigured converters do not slip through.

## 9. Common Pitfalls and Extensions

### Rewriting Conversion Rules Inside the Test

Typical mistake:

```java
mvc.perform(get("/api/reviews")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("ROLE_REVIEWER"))))
    .andExpect(status().isOk());
```

This request only proves the endpoint permits a pre-assigned authority. If production code accidentally changes from `app_roles` to `roles`, the test stays green. Use the real converter as shown in Sections 4–6 to verify conversion rules.

### Confusing `hasRole` and `hasAuthority`

`hasRole("REVIEWER")` checks `ROLE_REVIEWER` by default; `hasAuthority("SCOPE_documents.read")` checks the exact string `SCOPE_documents.read`. Having a role named `reviewer` in the JWT does not mean Spring Security automatically finds `ROLE_REVIEWER`. Cross-check all three places: claim name, output authority string, and authorization expression.

### Overcomplicating a Single-Claim Converter

If permissions live in a single flat claim `"permissions": ["read", "write"]`, you can immediately use:

```java
JwtGrantedAuthoritiesConverter permissions =
        new JwtGrantedAuthoritiesConverter();
permissions.setAuthoritiesClaimName("permissions");
permissions.setAuthorityPrefix("PERM_");
```

When you need both default `scope` and custom claims, combine converters using `DelegatingJwtGrantedAuthoritiesConverter` or write a composite converter as in the example. Nested claims like `realm_access.roles` require navigating the nested `Map`/list structure properly (or using a converter strategy that supports nested expressions) rather than calling `getClaim("realm_access.roles")` and assuming the framework interprets dot paths automatically.

### Using `@WithMockUser` to Conclude JWT Mapping Works

`@WithMockUser(roles = "REVIEWER")` creates a test identity and matching authority; it works well for policies independent of authentication type. However, it does not build a `Jwt`, run `JwtDecoder`, or call `JwtAuthenticationConverter`. These are two different test goals.

### Testing the Wrong Layer or Wrong Security Chain

With `@WebMvcTest`, import the right security configuration and related beans into the slice if testing converter/wiring. With `@SpringBootTest` + `@AutoConfigureMockMvc`, ensure Spring Security filters are actually active. If the application has multiple `SecurityFilterChain`s, send requests matching the `securityMatcher` of the chain configured as the resource server. Passing `jwt()` to a request is not proof that the production chain was invoked.

### Distinguishing Servlet and Reactive

This lesson uses Servlet `MockMvc` and `JwtDecoder`. For WebFlux, the equivalents are `WebTestClient`, `SecurityWebFilterChain`, `ReactiveJwtDecoder`, and the converter configured in `ServerHttpSecurity.oauth2ResourceServer().jwt()`. Reactive tests' `mockJwt()` also simulates `Authentication` and can bypass real decoding flows; keep the same distinction between **mocking identity** and **sending a bearer request through the security chain** when writing Reactive tests.

## 10. Practice Exercise

Update the mapping rule so a JWT with `app_roles: ["reviewer", "viewer"]` produces both `ROLE_REVIEWER` and `ROLE_VIEWER` without duplicates. Then add cases for:

1. `app_roles: ["REVIEWER", "reviewer"]` still produces only a single `ROLE_REVIEWER` authority.
2. `app_roles: ["super_admin"]` cannot call `GET /api/reviews`.
3. A token with only `scope: "documents.read"` can read documents but cannot call the reviews endpoint.
4. `app_roles: "reviewer"` (wrong data type) produces no role authority.
5. Temporarily remove `jwt.jwtAuthenticationConverter(jwtConverter)` from an experimental test config: converter unit tests and `jwt().authorities(realConverter)` tests may still pass, but the bearer test going through the filter must catch the broken wiring with `403`.

**Passing criteria:** you can pinpoint where `JwtGrantedAuthoritiesConverter` and `JwtAuthenticationConverter` sit, invoke the real converter in MockMvc, distinguish `401` from `403`, and use at least one `Authorization: Bearer` request to prove the custom mapping rule is used by the actual `SecurityFilterChain`.

### References

- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): mechanics of `JwtDecoder`, `JwtAuthenticationProvider`, `JwtAuthenticationConverter`, and authority conversion.
- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `jwt()` post-processor and authentication mocking boundaries.
- [JwtRequestPostProcessor Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/test/web/servlet/request/SecurityMockMvcRequestPostProcessors.JwtRequestPostProcessor.html): `authorities(Converter<Jwt, Collection<GrantedAuthority>>)` overload.
