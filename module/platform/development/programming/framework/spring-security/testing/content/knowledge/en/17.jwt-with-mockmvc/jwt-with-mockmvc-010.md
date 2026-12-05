# Mocking `JwtDecoder` to Test Bearer Tokens with MockMvc

In a Servlet application using Spring Security OAuth2 Resource Server, a request with an `Authorization: Bearer ...` header must pass through bearer token extraction, JWT decoding/validation, and claim-to-`Authentication` conversion before authorization runs. When writing tests, we sometimes want to **keep the real HTTP processing and security filter chain intact**, while pre-determining whether token decoding succeeds or fails. The right technique is **mocking the `JwtDecoder` bean**.

This is a practical scenario in the **`SPRING_SECURITY_TESTING`** module: verifying authentication, authorization, and HTTP protection with `spring-security-test` on Servlet and Reactive applications using MockMvc, WebTestClient, SecurityContext, and mock JWT/OAuth2/OIDC utilities. This lesson focuses on **Servlet + MockMvc + JWT Resource Server**; Reactive equivalents are compared only at the end to prevent mixing the two APIs.

After this lesson, you will be able to:

- Send a bearer token in an HTTP header via `MockMvc` so `BearerTokenAuthenticationFilter` extracts it just like in a real request.
- Have `JwtDecoder.decode(rawToken)` return a `Jwt` with predetermined claims or throw a decoding exception.
- Verify `200 OK`, `401 Unauthorized`, and `403 Forbidden` based on authentication and authorization outcomes.
- Prove with Mockito that the request invoked the decoder with the **exact bearer token string**, while clearly distinguishing this test from `.with(jwt())` or `@WithMockUser`.
- Identify the boundary: mocking the decoder does **not** prove cryptographic signatures, expiration, issuer, or audience were verified by a real decoder.

## 1. Placing the Mock at the Right Spot in the Security Chain

A request to `GET /api/me` with a bearer header is essentially processed by Spring Security along this chain:

```mermaid
flowchart TD
    A["MockMvc: GET /api/me"] --> B["Spring Security FilterChain"]
    B --> C["BearerTokenAuthenticationFilter"]
    C --> D{"Bearer token found?"}
    D -->|No| E["No bearer authentication created"]
    E --> F["AuthorizationFilter blocks protected endpoint"]
    F --> G["AuthenticationEntryPoint: 401"]
    D -->|Yes| H["BearerTokenAuthenticationToken"]
    H --> I["JwtAuthenticationProvider"]
    I --> J["JwtDecoder.decode(rawToken)"]
    J -->|Valid Jwt returned by mock| K["JwtAuthenticationConverter"]
    K --> L["JwtAuthenticationToken + authorities"]
    L --> M{"Sufficient authorities?"}
    M -->|Yes| N["Controller: 200"]
    M -->|No| O["AccessDeniedHandler: 403"]
    J -->|BadJwtException| P["invalid_token: 401"]
```

In this test, **only `JwtDecoder` is mocked**. `MockMvc` still sends the request through the Spring Boot–integrated filter chain; `BearerTokenAuthenticationFilter` still reads the header; `JwtAuthenticationProvider` still calls the decoder; `JwtAuthenticationConverter` still builds `JwtAuthenticationToken`; and authorization still checks authorities per the application's configuration.

The central call is:

```java
when(jwtDecoder.decode("token-read"))
        .thenReturn(decodedJwt);

mockMvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION, "Bearer token-read"))
        .andExpect(status().isOk());

verify(jwtDecoder).decode("token-read");
```

Here, `token-read` is a test string representing a bearer token; because the decoder is mocked, it is **not a three-part JWT with a valid signature**. It is still read from the header by the bearer resolver and passed to the decoder. With a real decoder, this string would fail JWT syntax and signature checks.

### Distinguishing from `.with(jwt())`

`spring-security-test` also provides `SecurityMockMvcRequestPostProcessors.jwt()`:

```java
mockMvc.perform(get("/api/me").with(jwt()
                .jwt(jwt -> jwt.subject("alice")
                        .claim("scope", "profile"))))
        .andExpect(status().isOk());
```

With `.with(jwt())`, the test post-processor prepares a `JwtAuthenticationToken` directly in the request's security context. This is a fast way to test **authorization once a JWT identity already exists**. It does not require sending an `Authorization: Bearer ...` header, does not invoke `JwtDecoder.decode()`, and does not prove the bearer resolver works. Conversely, mocking `JwtDecoder` and sending a bearer header exercises token extraction and the authentication provider in the filter chain.

| How the test request is built | Bearer header present? | Is `JwtDecoder.decode()` called? | What is verified? |
| --- | --- | --- | --- |
| `.with(jwt())` | Not needed | No | Mock principal/claims/authorities and endpoint authorization |
| `.with(user("alice"))` or `@WithMockUser` | Not needed | No | Authorization with a mock `UsernamePasswordAuthenticationToken` |
| `Authorization: Bearer token-read` + mock `JwtDecoder` | Yes | Yes, if the matching Resource Server filter chain runs | Bearer extraction, provider, claim-to-authority conversion, HTTP outcome |
| `Authorization: Bearer <real JWT>` + real decoder | Yes | Yes | Deeper integration path, including validators configured on the decoder |

This distinction is especially critical when the test goal is **"does the request actually extract the bearer token and pass the raw token to `JwtDecoder`?"**. Using `jwt()` to prove that yields a false positive regarding test coverage.

## 2. Configuring the Servlet Application Under Test

The examples below assume Java 17+, Spring Boot 3.x, Spring Security 6.x, and the dependencies `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-test`, and `spring-security-test`. For other Spring Boot/Spring Security versions, adjust package imports and configuration accordingly.

The application exposes two endpoints:

1. `GET /api/me`: accessible to any authenticated bearer token.
2. `GET /api/reports/monthly`: requires the `SCOPE_reports.read` authority.

In the snippets below, place the application class, security configuration, and controller in packages scanned by Spring Boot, with each `public class` in its own Java file.

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class JwtMvcDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(JwtMvcDemoApplication.class, args);
    }
}
```

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class JwtApiSecurityConfig {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/api/**")
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/api/reports/**")
                        .hasAuthority("SCOPE_reports.read")
                        .anyRequest().authenticated())
                .sessionManagement(session -> session
                        .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .oauth2ResourceServer(resourceServer ->
                        resourceServer.jwt(Customizer.withDefaults()))
                .build();
    }
}
```

`securityMatcher("/api/**")` scopes this example's filter chain to `/api/**` URLs. If the application has other URLs requiring protection, define appropriate filter chains for them; this example shows only the JWT API portion under test.

`JwtApiSecurityConfig` omits creating a `JwtDecoder` to avoid tying tests to an external JWK Set URL or Identity Provider. **In production**, the application must configure a real decoder (such as via `issuer-uri`/`jwk-set-uri` or a trusted `JwtDecoder` bean). **In tests**, we supply a mock decoder bean using a `@TestConfiguration`.

```java
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class JwtApiController {
    @GetMapping("/api/me")
    Map<String, Object> me(Authentication authentication) {
        JwtAuthenticationToken token =
                (JwtAuthenticationToken) authentication;
        return Map.of(
                "name", token.getName(),
                "subject", token.getToken().getSubject(),
                "authorities", token.getAuthorities().stream()
                        .map(GrantedAuthority::getAuthority)
                        .toList());
    }

    @GetMapping("/api/reports/monthly")
    String monthlyReport(Authentication authentication) {
        return "monthly report for " + authentication.getName();
    }
}
```

The controller intentionally accepts `Authentication` and reads details from `JwtAuthenticationToken` so tests confirm the resource server actually converted the request into a JWT identity. With the default converter, `Authentication#getName()` typically comes from `sub`, while `scope: "reports.read"` becomes the `SCOPE_reports.read` authority.

## 3. Setting Up `@SpringBootTest` and Mocking the `JwtDecoder` Bean

The option below uses `@TestConfiguration` combined with Mockito to avoid depending on mock-bean registration mechanisms that vary across Spring Boot versions. `@SpringBootTest` loads the application context, and `@AutoConfigureMockMvc` routes requests through the security filter chain:

```java
import java.time.Instant;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.jwt.BadJwtException;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.hasItem;
import static org.hamcrest.Matchers.startsWith;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.reset;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(classes = {
        JwtMvcDemoApplication.class,
        JwtDecoderMvcTest.MockDecoderConfiguration.class
})
@AutoConfigureMockMvc
class JwtDecoderMvcTest {
    @Autowired
    MockMvc mockMvc;

    @Autowired
    JwtDecoder jwtDecoder;

    @TestConfiguration(proxyBeanMethods = false)
    static class MockDecoderConfiguration {
        @Bean
        @Primary
        JwtDecoder testJwtDecoder() {
            return mock(JwtDecoder.class);
        }
    }

    @BeforeEach
    void resetDecoderBeforeEachTest() {
        reset(jwtDecoder);
    }

    private static Jwt decodedJwt(
            String tokenValue, String subject, String scope) {
        Instant now = Instant.now();
        return Jwt.withTokenValue(tokenValue)
                .header("alg", "RS256")
                .subject(subject)
                .claim("scope", scope)
                .issuedAt(now.minusSeconds(60))
                .expiresAt(now.plusSeconds(300))
                .build();
    }

    @Test
    void validBearerToken_isDecoded_andProvidesPrincipal() throws Exception {
        when(jwtDecoder.decode("token-profile"))
                .thenReturn(decodedJwt(
                        "token-profile", "alice", "profile"));

        mockMvc.perform(get("/api/me")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer token-profile"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.name").value("alice"))
                .andExpect(jsonPath("$.subject").value("alice"))
                .andExpect(jsonPath("$.authorities",
                        hasItem("SCOPE_profile")));

        verify(jwtDecoder).decode("token-profile");
    }

    @Test
    void tokenWithRequiredScope_canReadProtectedReport()
            throws Exception {
        when(jwtDecoder.decode("token-reports"))
                .thenReturn(decodedJwt(
                        "token-reports", "bob", "reports.read"));

        mockMvc.perform(get("/api/reports/monthly")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer token-reports"))
                .andExpect(status().isOk())
                .andExpect(content().string("monthly report for bob"));

        verify(jwtDecoder).decode("token-reports");
    }

    @Test
    void decodedTokenWithoutRequiredScope_gets403() throws Exception {
        when(jwtDecoder.decode("token-no-scope"))
                .thenReturn(decodedJwt(
                        "token-no-scope", "alice", "profile"));

        mockMvc.perform(get("/api/reports/monthly")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer token-no-scope"))
                .andExpect(status().isForbidden());

        verify(jwtDecoder).decode("token-no-scope");
    }

    @Test
    void decoderRejectsBearerToken_gets401() throws Exception {
        when(jwtDecoder.decode("token-invalid"))
                .thenThrow(new BadJwtException(
                        "Invalid JWT signature"));

        mockMvc.perform(get("/api/me")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer token-invalid"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string(
                        HttpHeaders.WWW_AUTHENTICATE,
                        containsString("invalid_token")));

        verify(jwtDecoder).decode("token-invalid");
    }

    @Test
    void missingBearerHeader_gets401_withoutCallingDecoder()
            throws Exception {
        mockMvc.perform(get("/api/me"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string(
                        HttpHeaders.WWW_AUTHENTICATE,
                        startsWith("Bearer")));

        verifyNoInteractions(jwtDecoder);
    }
}
```

Notes on test organization:

- `MockDecoderConfiguration` creates a single `JwtDecoder` bean as a Mockito mock; `@Primary` ensures it takes precedence if another bean of the same type exists in the sample configuration. If production configuration has multiple distinct beans, qualifiers or wiring may need adjustment.
- `reset(jwtDecoder)` in `@BeforeEach` clears stubs and invocation history between test cases sharing the Spring application context. Avoid resetting beans shared concurrently by parallel tests.
- `decodedJwt(...)` constructs a **mock decoder output**, not a signed token. The `alg: RS256` header is merely metadata on the `Jwt` object; no signing or cryptographic verification takes place.
- `@AutoConfigureMockMvc` registers the application's filters by default. If a test configuration explicitly disables filters (`addFilters = false`), results no longer prove `BearerTokenAuthenticationFilter`/authorization ran.
- The example requires no network access and calls no OAuth2 Authorization Server, OIDC Provider, or JWK Set endpoint. All success and failure branches are controlled by `JwtDecoder` stubs.

### Using `@MockitoBean` Where Supported by the Framework

In Spring Framework 6.2 and compatible Spring Boot versions, you can replace the mock-creating `@TestConfiguration` with Spring Test's `@MockitoBean` annotation:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
JwtDecoder jwtDecoder;
```

Choose **only one mock-bean registration mechanism** per test. Never mix `@MockitoBean` and a Mockito bean from `@TestConfiguration` without a clear reason, as it can create duplicate beans or make it ambiguous which bean the filter chain actually uses. In older Spring Boot 3.x releases, `@MockBean` lives in `org.springframework.boot.test.mock.mockito`, though APIs and deprecation policies vary by version.

## 4. Reading Each HTTP Outcome Carefully

The scenarios above distinguish **missing token**, **token rejected by decoder**, **valid token missing permissions**, and **accepted token with sufficient permissions**.

| Request to `/api/...` | `JwtDecoder` behavior | Expected HTTP | Nature of result |
| --- | --- | --- | --- |
| No `Authorization` header | Not called | `401 Unauthorized` | No identity for a URL requiring authentication |
| `Bearer token-invalid` | Throws `BadJwtException` | `401 Unauthorized` | Bearer token rejected during authentication |
| `Bearer token-no-scope` | Returns `Jwt` with `scope=profile` | `403 Forbidden` | Authenticated, but missing `SCOPE_reports.read` |
| `Bearer token-reports` | Returns `Jwt` with `scope=reports.read` | `200 OK` | Authenticated with sufficient permission |
| `Bearer token-profile` to `/api/me` | Returns `Jwt` with `scope=profile` | `200 OK` | Endpoint only requires authenticated |

**401** and **403** represent two distinct branches in the pipeline. When the decoder throws `BadJwtException`, `JwtAuthenticationProvider` treats the token as invalid and the resource server uses the bearer entry point to respond with 401. If the decoder returns a `Jwt` with a valid identity lacking the required authority, authorization blocks it with 403.

`WWW-Authenticate` is an important header in bearer authentication. Missing tokens usually produce a `Bearer` challenge; invalid tokens may include `error="invalid_token"`. Exact header content can vary by realm, exception message, or configured handlers. Tests should assert only what belongs to the HTTP contract under test; avoid pinning entire internal error messages unless the application guarantees them.

Not every `JwtException` means an invalid bearer token. In common Spring Security versions, `BadJwtException`/`JwtValidationException` map to invalid-token errors; other decoder errors may indicate authentication service or infrastructure failures. Therefore, do not throw an arbitrary `JwtException` and assume `401`. To simulate a **JWT rejected by validation**, throw the appropriate specialized exception.

## 5. How Spring Security Converts Claims into Authorities

After the mock decoder returns a `Jwt`, the resource server's converter still runs. With the default converter, scope claims are usually read from `scope` or `scp`:

```json
{
  "sub": "alice",
  "scope": "profile reports.read",
  "iss": "https://id.example.test",
  "aud": ["reporting-api"]
}
```

The default result looks roughly like:

```text
Authentication: JwtAuthenticationToken
Authentication.name: alice
Authorities:
  - SCOPE_profile
  - SCOPE_reports.read
```

By default, the converter splits the `scope` string on whitespace and prepends `SCOPE_` to each authority. Thus, the rule:

```java
.requestMatchers("/api/reports/**")
.hasAuthority("SCOPE_reports.read")
```

matches `.claim("scope", "reports.read")` in the mock decoder. Conversely, `.hasRole("reports.read")` does not match because `hasRole` looks for an authority prefixed with `ROLE_`.

If production uses a custom converter—for example, reading authorities from `permissions` or `roles` claims—the mock decoder tests must return the exact claim structure defined by that converter's contract. Do not replace the test with `jwt().authorities(...)` if the goal is proving the **real converter** derives the right authorities from the token.

Example when the application defines a `permissions` claim containing a list of strings:

```java
JwtGrantedAuthoritiesConverter permissions =
        new JwtGrantedAuthoritiesConverter();
permissions.setAuthoritiesClaimName("permissions");
permissions.setAuthorityPrefix("");

JwtAuthenticationConverter converter =
        new JwtAuthenticationConverter();
converter.setJwtGrantedAuthoritiesConverter(permissions);

http.oauth2ResourceServer(oauth2 -> oauth2.jwt(jwt ->
        jwt.jwtAuthenticationConverter(converter)));
```

Then a rule `hasAuthority("reports:read")` pairs with:

```java
Jwt custom = Jwt.withTokenValue("token-custom")
        .header("alg", "RS256")
        .subject("alice")
        .claim("permissions", java.util.List.of("reports:read"))
        .build();

when(jwtDecoder.decode("token-custom")).thenReturn(custom);
```

In this customized setup, place the converter configuration in the real security chain. **Do not create a test-only converter** that behaves differently from production. Include tests for matching scopes, empty scopes, wrong claim types, and multiple authorities.

## 6. What Mocking the Decoder Tests and What It Skips

Once a stub returns a `Jwt`, `JwtAuthenticationProvider` assumes the result already passed decoding. Validations normally performed by the decoder do not re-run merely because those properties exist on the `Jwt`.

| Aspect of behavior | Covered by mocking `JwtDecoder`? | How to supplement tests |
| --- | --- | --- |
| Accepting `Authorization: Bearer` header | Yes, when using MockMvc + real filter chain | Test with/without header; verify `decode(rawToken)` |
| Invoking the right `JwtDecoder` bean | Yes | Mockito `verify(jwtDecoder).decode(...)` |
| Mapping claims to authorities | Yes, when using the real converter | Return `Jwt` with `scope`/`scp`/custom claims and assert 200/403 |
| URL/method authorization | Yes | Test granted and missing permissions |
| Cryptographic JWT signature verification | **No** | Test a real decoder with test keys/test JWKs |
| `exp`/`nbf`, issuer, audience validation | **Not automatically** | Test `JwtDecoder` with real validators |
| JWK rotation, HTTP calls to IdP/JWKS | **No** | Separate integration tests with a mock JWKS server |
| Session/OIDC login/browser redirects | Outside this bearer resource server test | Test `oauth2Login()`/OIDC separately |

For instance, if you set `expiresAt(Instant.now().minusSeconds(60))` on the `Jwt` object and configure the mock decoder to **return** that object, the test does not prove the system rejects expired JWTs in production. To simulate the rejection branch, make the mock **throw the matching exception**; to verify the real validator, use a real decoder.

### Two-Tier Expired Token Testing

**Filter/authorization tier using a mock:** verify how the application responds when the decoder decides a token is expired:

```java
when(jwtDecoder.decode("expired-token"))
        .thenThrow(new BadJwtException("JWT expired"));

mockMvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer expired-token"))
        .andExpect(status().isUnauthorized());

verify(jwtDecoder).decode("expired-token");
```

This test only simulates the **rejection decision**. To test the expiration validator itself, instantiate a real decoder with a test key and `JwtTimestampValidator`, craft a test JWT with a past `exp`, and confirm `decode()` throws `JwtValidationException` or the corresponding exception. Likewise, test issuer/audience using genuinely configured validators; attaching `iss` or `aud` claims to a `Jwt` returned by Mockito cannot replace that verification.

## 7. Common Test Design Mistakes

### 7.1. Mocking `SecurityFilterChain` or Disabling Filters

If a test disables Spring Security filters, bearer headers never pass through `BearerTokenAuthenticationFilter`. A 200 response might simply mean the controller was called directly. Keep `@AutoConfigureMockMvc` with the real filter chain and verify `JwtDecoder.decode()` was invoked.

### 7.2. Using `.with(jwt())` and Then Calling `verify(decoder).decode(...)`

`jwt()` supplies test authentication directly. No token extraction from headers or decoding occurs, so `verify` assertions will fail even if the endpoint returns 200. To test the decoder, send a regular bearer header.

### 7.3. Using `@WithMockUser` for Endpoints That Only Accept JWT

`@WithMockUser` creates a username/password-style test principal, not a `JwtAuthenticationToken`. If an endpoint only checks `authenticated()`, the test might still pass without reflecting the API's JWT mechanism. When a controller expects `JwtAuthenticationToken`, the principal type may not even match. Use a bearer request + mock decoder to test the real flow.

### 7.4. Getting Authority Prefixes Wrong

`.claim("scope", "reports.read")` normally yields `SCOPE_reports.read`. A rule configured with `hasRole("reports.read")` looks for `ROLE_reports.read` and denies access. Check the claim converter and authority rule before assuming the decoder failed.

### 7.5. Asserting Only HTTP Status Without Verifying Decoder Calls

A `401` test when the header is missing can pass even if the resource server never reaches the decoder, because the client lacks an identity. Always add `verify(jwtDecoder).decode(expectedRawToken)` when a bearer header is sent and `verifyNoInteractions(jwtDecoder)` when it is absent to ensure the boundary is actually exercised.

### 7.6. Confusing Authentication Errors with IdP Connection Failures

Mockito can throw arbitrary validator or runtime errors, but production distinguishes invalid tokens from JWK/decoder outages. When simulating bad signatures, `BadJwtException` is appropriate. When simulating infrastructure errors, inspect your custom handlers and error contracts rather than assuming every exception returns 401.

### 7.7. Forgetting CSRF When Expanding Tests to POST

The examples above only use GET. A POST/PUT/DELETE request may be blocked by the CSRF filter if CSRF remains enabled in the application, even when the bearer token decodes cleanly. Distinguish token/authorization tests from CSRF tests and configure CSRF appropriately for your authentication model (especially if the app also serves browser cookies/sessions). Never assume using JWT automatically eliminates CSRF concerns in every architecture.

### 7.8. Mixing Multiple Security Chain Configurations

An application may have multiple `SecurityFilterChain`s with distinct `securityMatcher`s and orders. If the test URL is not handled by the Resource Server chain, the decoder may never be called. Confirm the request hits the protected route and that test configuration does not accidentally replace the production chain.

## 8. When to Use MockMvc vs. WebTestClient?

This lesson targets **Servlet + MockMvc**; the pipeline uses `BearerTokenAuthenticationFilter`, `JwtDecoder`, and `JwtAuthenticationToken`. In Spring WebFlux, the equivalents are `AuthenticationWebFilter`/reactive security chains and `ReactiveJwtDecoder`, with `WebTestClient` issuing requests. You cannot inject a synchronous `JwtDecoder` bean into a reactive pipeline and expect Reactive filters to use it.

| Servlet / MockMvc | Reactive / WebTestClient |
| --- | --- |
| `JwtDecoder.decode(String)` returns `Jwt` | `ReactiveJwtDecoder.decode(String)` returns `Mono<Jwt>` |
| Mockito `when(decoder.decode("x")).thenReturn(jwt)` | Mockito `when(decoder.decode("x")).thenReturn(Mono.just(jwt))` |
| MockMvc sends `Authorization: Bearer x` | WebTestClient sends `Authorization: Bearer x` |
| Test shortcut `.with(jwt())` | Test shortcut `mutateWith(mockJwt())` |
| Servlet security filters | Reactive security web filters |

Conceptual reactive example, assuming a WebFlux application context, `SecurityWebFilterChain`, and a mocked `ReactiveJwtDecoder` bean:

```java
when(reactiveJwtDecoder.decode("token-reactive"))
        .thenReturn(Mono.just(decodedJwt));

webTestClient.get()
        .uri("/api/me")
        .header(HttpHeaders.AUTHORIZATION, "Bearer token-reactive")
        .exchange()
        .expectStatus().isOk();

verify(reactiveJwtDecoder).decode("token-reactive");
```

This is purely an API comparison; running the Reactive example requires setting up a `ReactiveJwtDecoder` bean, a WebFlux security chain, and a compatible `WebTestClient`. `mockJwt()`, like Servlet's `jwt()`, mainly serves tests with mock authentication; it does not replace verifying whether the decoder is invoked from a bearer header.

## 9. Strategy for Combining Test Types

To cover both HTTP behavior and cryptographic validation, organize three complementary test groups:

1. **Fast authorization:** use `spring-security-test`'s `jwt()` to test many combinations of principals, scopes, and permissions without crafting raw tokens.
2. **Bearer pipeline with MockMvc:** mock `JwtDecoder` and send `Authorization` headers to confirm filters extract tokens, decoders are called, converters run, and HTTP returns 200/401/403.
3. **Real decoder/validation or integration:** use test keys, genuinely signed JWTs, and real validators/test JWKs to verify signature, `exp`, `nbf`, issuer/audience, and error reporting.

An example test suite should include at least:

| Test case | Input | Minimum assertions |
| --- | --- | --- |
| Missing bearer | No `Authorization` header | `401`; decoder not called |
| Valid bearer for authenticated-only endpoint | Decoder returns `Jwt` with `sub` | `200`; right principal; `decode(rawToken)` called |
| Bearer with required scope | Decoder returns `Jwt` with matching `scope` | `200`; authority generated by converter |
| Bearer missing scope | Decoder returns `Jwt` missing required authority | `403`; decoder still called |
| Bearer rejected by decoder | Decoder throws `BadJwtException` | `401`; challenge carries appropriate token error |
| Expired token or wrong issuer | Real decoder + real validators in separate test | Decoder rejects per validation rules |

In practice, a `jwt()`-only suite efficiently guards authorization rules, but **cannot detect misconfigured bearer resolvers or decoder wiring**. Conversely, a mock-decoder suite verifies the Resource Server pipeline while avoiding JWK/IdP complexity. Both should coexist alongside real-decoder tests when the system must verify token security end-to-end.

## 10. Self-Check Questions

**1. Why does a `.with(jwt())` test return 200 while `verify(jwtDecoder).decode(...)` sees zero invocations?** Because `jwt()` constructs authentication directly on the request; it skips reading a bearer token from the header and never calls the decoder.

**2. Sending `Bearer abc` with a mock decoder returning a `Jwt` having `scope=profile`, while the endpoint requires `SCOPE_reports.read`. Which status?** Under the default resource server and handlers, the request is authenticated but lacks the required authority, returning `403 Forbidden`.

**3. How does throwing `BadJwtException` from the decoder differ from returning a `Jwt` without the scope?** Throwing the exception fails authentication, usually returning `401`; returning a `Jwt` succeeds authentication and leaves authorization to decide `200` or `403`.

**4. A mock decoder test returns a `Jwt` with an expired `exp` yet the controller still executes. Does that prove Spring Security ignores expiration in production?** No. The mock replaced the very decoder/validator step responsible for rejecting expired JWTs.

**5. How do you verify `BearerTokenAuthenticationFilter` actually passed the token to the decoder?** Send an `Authorization: Bearer token-x` header to an endpoint covered by the Resource Server chain, then `verify(jwtDecoder).decode("token-x")`. Combine status/body assertions and ensure security filters are not disabled.

When using MockMvc to test JWTs, **placing the mock at `JwtDecoder`** lets you control authentication outcomes while keeping bearer token extraction, claim conversion, and HTTP authorization intact. Pair status assertions with `verify(decoder)` and isolate signature/validator verification into real-decoder tests so every test answers a clear, observable security question.
