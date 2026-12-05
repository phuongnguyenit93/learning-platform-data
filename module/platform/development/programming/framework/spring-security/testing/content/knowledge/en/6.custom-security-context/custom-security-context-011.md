# Distinguishing Mocked Identities from Runtime Identity Conversion

## 1. A Valid Principal in Tests Does Not Prove the Authentication Flow That Produces It

In Spring Security, a test can place a prebuilt `Authentication` into `SecurityContext` and invoke a service or send a request with `MockMvc`. This is very helpful for testing authorization: a user with `invoice:read` can read their tenant's invoices, while someone lacking permission or belonging to another tenant is denied.

However, a real running application must **convert incoming authentication credentials into the identity used by authorization**. For example:

- `AuthenticationProvider` checks username/password and creates an authenticated `Authentication`.
- Resource Server decodes a JWT, validates the token, and converts claims/scopes into a principal and authorities.
- OAuth2/OIDC login fetches user details via `OAuth2UserService`/`OidcUserService` and maps authorities.
- A custom authentication mechanism converts verified credentials into a custom `Authentication` or domain principal.

`@WithSecurityContext` normally builds an already-authenticated token directly for tests. It does not run those conversion steps on its own. Consequently, an authorization test using a mocked principal can stay green even when the production converter mis-maps `tenant_id`, drops a permission, or constructs the wrong principal type.

In the **SPRING_SECURITY_TESTING** module, this lesson draws a crisp distinction between two goals: **mocking an identity to test authorization** and **testing how the application converts credentials into a runtime identity**. Both are necessary, yet they answer two different questions.

After this lesson, you will be able to:

1. Describe the flow from credential/token to authenticated `Authentication` and `SecurityContext`.
2. Recognize which parts of the runtime authentication flow `@WithSecurityContext`, `authentication()`, and `jwt()` bypass.
3. Unit test a converter that maps JWT claims/scopes into authorities.
4. Test `AuthenticationProvider`, `OAuth2UserService`, `OidcUserService`, or `GrantedAuthoritiesMapper` at the right boundary.
5. Write integration tests through the filter chain with a decoder/provider test double to confirm the converter is invoked.
6. Choose the right tests for authorization, token validation, and full OAuth2/OIDC login.

## 2. Two Different Paths: Prebuilt Context vs. Runtime Authentication

### 2.1. The Mocked Test Path

With `@WithSecurityContext`, the listener calls the factory and installs the result into the test context:

```mermaid
flowchart TD
    A[@WithSecurityContext annotation] --> B[WithSecurityContextFactory]
    B --> C[Mocked principal + authorities]
    C --> D[Authenticated Authentication]
    D --> E[SecurityContext]
    E --> F[Test service / MockMvc / method security]
    F --> G[Check authorization]
```

This path starts from an identity chosen by the test. It is useful when the question is: *given a caller who already holds this principal and these permissions, does the application allow the action?*

### 2.2. The Runtime Path of a Real Authenticated Request

For a request carrying credentials or a bearer token, filters extract authentication material, hand it to the authentication mechanism, and place the verified result into the security context:

```mermaid
flowchart TD
    A[HTTP request with credential/token] --> B[Security filter]
    B --> C[AuthenticationConverter / token extraction]
    C --> D[AuthenticationManager]
    D --> E[AuthenticationProvider / decoder]
    E --> F[Verify credential or token]
    F --> G[Runtime principal + authorities]
    G --> H[Authenticated Authentication]
    H --> I[SecurityContext]
    I --> J[Authorization rules]
    J --> K[Controller / service]
```

The runtime path answers a different question: *are incoming credentials/tokens verified, and how is verified data converted into a principal and authorities?*

| Aspect | Prebuilt context test | Runtime authentication |
| --- | --- | --- |
| Starting point | Test-created annotation or authentication | Credentials/token in the request |
| Who builds the principal | Factory or test helper | Application's provider, converter, user service, or auth code |
| Password/token signature verification | Usually skipped | Performed by the corresponding provider/decoder |
| Mapping claims/roles/permissions | Test can pre-assign authorities | Production converter/mapper is responsible |
| Core question | Is authorization right for this identity? | Is the runtime identity built accurately from inputs? |
| Typical tools | `@WithSecurityContext`, `@WithMockUser`, `authentication()`, `jwt()` | `AuthenticationManager`, filter chain, decoder/provider, and integration tests |

An `Authentication` object with `isAuthenticated() == true` merely indicates that the object is marked authenticated. When a test creates this object directly, that flag does not prove a password or token signature was ever checked.

## 3. Which Test Helpers Bypass Runtime Conversion?

| Helper | What it helps you test | What you cannot conclude from the helper alone |
| --- | --- | --- |
| `@WithMockUser` | Authorization with simple username/roles/authorities | That `UserDetailsService`, password encoder, or provider ran properly |
| `@WithSecurityContext` | Principal, authentication type, and authorities built by the factory | Whether the runtime converter/provider builds that same identity |
| `MockMvc` `.with(authentication(auth))` | A specific request with a prebuilt authentication | Whether filters can authenticate real credentials/tokens |
| `MockMvc` `.with(jwt())` | Endpoint handling JWT principal/claims/authorities in a mock request | Whether the production JWT decoder/validator verifies signature/issuer/audience or whether a custom converter runs as expected |
| `WebTestClient` `mockAuthentication(...)` | Authorization in a Reactive pipeline with a supplied authentication | Real bearer token authentication or custom provider flow |
| `oauth2Login()` / `oidcLogin()` | Controllers and policies receiving `OAuth2User`/`OidcUser` | Whether authorization code exchange, token endpoint, or OIDC provider worked |

Whenever a helper lets you pass authorities explicitly, those authorities are test inputs. The test does not prove the production converter generated them. To test the converter, invoke the converter directly or send a request through the filter/provider configured to use that converter.

## 4. End-to-End Example: Mapping a JWT to Invoice-Reading Permissions

Suppose a Resource Server receives a JWT access token with these claims:

```json
{
  "sub": "u-42",
  "tenant_id": "tenant-a",
  "scope": "profile",
  "permissions": ["invoice:read"]
}
```

The application must build a `JwtAuthenticationToken` with the `SCOPE_profile` authority from the scope and `invoice:read` from the permissions claim. The endpoint then checks both the permission and the tenant. The crucial piece to verify is that the converter reads the right claims and emits the exact authority strings.

### 4.1. Configuring the Converter in the Application

```java
package com.example.security;

import java.util.ArrayList;
import java.util.Collection;

import org.springframework.core.convert.converter.Converter;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;

public final class InvoiceJwtAuthenticationConverter
        implements Converter<Jwt, AbstractAuthenticationToken> {

    private final JwtGrantedAuthoritiesConverter scopeConverter =
            new JwtGrantedAuthoritiesConverter();

    @Override
    public AbstractAuthenticationToken convert(Jwt jwt) {
        Collection<GrantedAuthority> authorities = new ArrayList<>(
                scopeConverter.convert(jwt));

        Collection<String> permissions = jwt.getClaimAsStringList("permissions");
        if (permissions != null) {
            permissions.stream()
                    .map(SimpleGrantedAuthority::new)
                    .forEach(authorities::add);
        }

        return new JwtAuthenticationToken(jwt, authorities, jwt.getSubject());
    }
}
```

`JwtGrantedAuthoritiesConverter` handles scopes by default conventions, typically turning `profile` into `SCOPE_profile`; the rest maps permissions in the claim into verbatim authorities. `JwtAuthenticationToken` retains `Jwt` as the token/JWT principal; `getToken()` is where the `tenant_id` claim is read.

Register the converter in `SecurityFilterChain`:

```java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        InvoiceJwtAuthenticationConverter jwtConverter) throws Exception {

    return http
            .authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/api/**").authenticated()
                    .anyRequest().permitAll())
            .oauth2ResourceServer(resourceServer -> resourceServer
                    .jwt(jwt -> jwt.jwtAuthenticationConverter(jwtConverter)))
            .build();
}
```

This is an illustrative Servlet Resource Server configuration. The application also needs a valid `JwtDecoder` configured (such as issuer/JWK set or a decoder bean). Do not register the converter bean yet forget to wire it into `oauth2ResourceServer().jwt(...)`; if the filter chain does not use the converter, standalone converter tests may pass while runtime requests still use the default converter.

## 5. Unit Testing the Converter Directly

Unit testing the converter is the fastest way to verify claim-to-authority mapping without booting a server or decoding tokens over the network.

```java
package com.example.security;

import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;

import static org.assertj.core.api.Assertions.assertThat;

class InvoiceJwtAuthenticationConverterTests {

    private final InvoiceJwtAuthenticationConverter converter =
            new InvoiceJwtAuthenticationConverter();

    @Test
    void mapsScopePermissionAndSubject() {
        Instant now = Instant.parse("2026-01-15T10:00:00Z");
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("u-42")
                .claim("tenant_id", "tenant-a")
                .claim("scope", "profile")
                .claim("permissions", java.util.List.of("invoice:read"))
                .issuedAt(now)
                .expiresAt(now.plusSeconds(600))
                .build();

        JwtAuthenticationToken authentication =
                (JwtAuthenticationToken) converter.convert(jwt);

        assertThat(authentication).isNotNull();
        assertThat(authentication.getName()).isEqualTo("u-42");
        assertThat(authentication.getToken().getClaimAsString("tenant_id"))
                .isEqualTo("tenant-a");
        assertThat(authentication.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactlyInAnyOrder("SCOPE_profile", "invoice:read");
        assertThat(authentication.isAuthenticated()).isTrue();
    }
}
```

This test proves the converter maps `scope`, `permissions`, `sub`, and the tenant claim as expected. It does not prove the JWT is validly signed, `iss`/`aud` are valid, or the production decoder can verify tokens. `Jwt.withTokenValue(...)` simply builds a JWT object for testing.

Add negative cases for the converter: missing `permissions` claim, empty claim, unrelated scopes, and permissions not granted by policy. If the converter is designed to reject malformed claim types or invalid values, test the corresponding exception/behavior. Never grant default permissions when a claim is absent.

## 6. Verifying the Converter Runs in the Runtime Filter Chain

Unit testing the converter does not prove `SecurityFilterChain` wired up the converter properly. You can write an integration test using a bearer token request while replacing `JwtDecoder` with a test bean returning a fixed JWT. That way, the filter, `JwtAuthenticationProvider`, and registered converter still run; only signature verification is replaced by the decoder test double.

Example local test decoder:

```java
@TestConfiguration
class JwtDecoderTestConfiguration {

    @Bean
    JwtDecoder jwtDecoder() {
        return token -> Jwt.withTokenValue(token)
                .header("alg", "none")
                .subject("u-42")
                .claim("tenant_id", "tenant-a")
                .claim("scope", "profile")
                .claim("permissions", List.of("invoice:read"))
                .issuedAt(Instant.parse("2026-01-15T10:00:00Z"))
                .expiresAt(Instant.parse("2026-01-15T10:10:00Z"))
                .build();
    }
}
```

Test sending a bearer token through the filter chain:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Import(JwtDecoderTestConfiguration.class)
class JwtRuntimeConversionTests {

    @Autowired
    MockMvc mvc;

    @Test
    void bearerRequestUsesConfiguredConverter() throws Exception {
        mvc.perform(get("/api/tenants/tenant-a/invoices")
                .header(HttpHeaders.AUTHORIZATION, "Bearer test-token"))
                .andExpect(status().isOk());
    }

    @Test
    void bearerRequestCannotCrossTenant() throws Exception {
        mvc.perform(get("/api/tenants/tenant-b/invoices")
                .header(HttpHeaders.AUTHORIZATION, "Bearer test-token"))
                .andExpect(status().isForbidden());
    }
}
```

This test requires importing `JwtDecoder`, `Jwt`, `List`, `Instant`, `HttpHeaders`, `@TestConfiguration`, `@Bean`, `@Import`, `MockMvc`, and the matchers/request builders. The application configuration must wire `InvoiceJwtAuthenticationConverter` into the filter chain and the endpoint must check `invoice:read` and the JWT's tenant. Both requests pass through the bearer token filter and decoder test double, thereby verifying that the converter is connected to the runtime path.

Limitation: the decoder test double returns a prebuilt JWT, so this test does **not** verify real signatures or issuer/audience. To test token validation, add an integration test with a real `JwtDecoder` and fixed test signing keys or a test JWK server. Never use production keys or credentials in tests.

## 7. Username/Password: Mocking a Principal vs. Testing `AuthenticationProvider`

`@WithUserDetails` or a custom `@WithSecurityContext` can create an authentication holding `UserDetails`, yet they do not invoke `AuthenticationManager.authenticate(...)`. When you need to test the password encoder, disabled/locked accounts, or how the provider creates the principal, test the provider/manager separately.

Example contract test for the provider:

```java
@Test
void providerAuthenticatesValidCredentials() {
    Authentication request =
            UsernamePasswordAuthenticationToken.unauthenticated("alice", "secret");

    Authentication result = authenticationProvider.authenticate(request);

    assertThat(result.isAuthenticated()).isTrue();
    assertThat(result.getPrincipal()).isInstanceOf(AppUserPrincipal.class);
    assertThat(result.getName()).isEqualTo("alice");
    assertThat(result.getCredentials()).isNull();
    assertThat(result.getAuthorities())
            .extracting(GrantedAuthority::getAuthority)
            .contains("invoice:read");
}
```

This test calls the real provider with local or controlled mock dependencies. Add cases for wrong passwords, nonexistent users, locked/disabled accounts, and mis-mapped authorities. Never log passwords or credentials in assertion messages.

When you need to verify an entire login request through the filter chain, submit username/password to the login endpoint or use the application's authentication mechanism and inspect the response/session. Calling the provider directly does not prove filters extract request parameters properly or create sessions properly.

## 8. OAuth2/OIDC: Testing User Services and Mappers Rather Than Only Installing Principals

For OAuth2 login, `oauth2Login()` sets up a context with `OAuth2User`; `oidcLogin()` sets up a context with `OidcUser`. They are great for testing controllers, method security, and mapping once the principal is present.

However, runtime login involves additional steps:

- `OAuth2LoginAuthenticationFilter` handles the authorization response callback.
- `OAuth2UserService` loads user attributes from the UserInfo endpoint if configured.
- The OIDC flow uses `OidcUserService` and the corresponding ID token/UserInfo.
- `GrantedAuthoritiesMapper` may translate provider authorities into application permissions.
- `OAuth2AuthenticationToken` holds the principal and authorities after authentication completes.

Therefore, if an application maps `groups = ["finance"]` to `ROLE_FINANCE`, unit test the mapper directly with group inputs and assert the exact output authorities. If a custom `OAuth2UserService` attaches `tenantId` or `userId`, test that service with mocked OAuth2 user request/token responses. Calling `oidcLogin()` alone and asserting the controller does not prove the custom `OidcUserService` or authorization code exchange ever ran.

| Goal | Suitable test |
| --- | --- |
| Controller reads `OidcUser` properly | `oidcLogin()` / `mockOidcLogin()` |
| Controller reads `OAuth2User` properly | `oauth2Login()` / `mockOAuth2Login()` |
| IdP groups are mapped into application roles | Unit test `GrantedAuthoritiesMapper` |
| Custom user service adds tenant or attributes | Unit test `OAuth2UserService`/`OidcUserService` with mocked responses |
| Callback, code exchange, and token validation | Integration test with a test authorization server or dedicated provider |

Do not treat an access token, an ID token, and a Resource Server JWT as the same object. OIDC login typically produces an `OAuth2AuthenticationToken` with `OidcUser` as the principal; a Resource Server bearer token typically produces a `JwtAuthenticationToken` with `Jwt` as the token/principal. Tests must use the exact type consumed by production code.

## 9. Matrix for Choosing Test Types

| What you need to prove | Technique | Assertions to observe |
| --- | --- | --- |
| Invoice-reading permission for an already-identified user | `@WithSecurityContext` + method/HTTP test | `200` with right permission and tenant; `403` when missing permission/wrong tenant |
| Custom factory builds the right principal | Unit test `createSecurityContext` | Principal class and fields, exact authorities |
| JWT claims map into the right authorities | Unit test `JwtAuthenticationConverter` | `SCOPE_*`, permissions, and subject per rules |
| JWT converter is actually wired into the filter chain | Bearer token request with test `JwtDecoder` | Request traverses filter/provider and policy receives converter-built authorities |
| JWT signature/issuer/audience/expiration are verified | Integration test with real decoder and test-key-signed tokens | Valid tokens accepted; invalid tokens rejected |
| Password/provider builds the right principal | Unit test provider or `AuthenticationManager` | Principal, erased credentials, authorities, and appropriate exceptions |
| OAuth2/OIDC principal/authorities map properly | Test user service/mapper; integration flow when needed | `OAuth2User`/`OidcUser` and output authorities |
| End-to-end authorization code/OIDC login | Integration test with a test authorization server | Redirect, callback, code exchange, and token validation |

A well-balanced test suite typically has three layers: unit tests for converters/providers/mappers, fast authorization tests with mocked identities, and a focused set of integration tests verifying the filter chain/decoder/login flow. You do not need to run a full identity provider flow for every `hasAuthority` check.

## 10. Common Errors and How to Diagnose Them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `@WithSecurityContext` test passes but bearer request fails | Runtime converter/provider produces a different principal or authority than fixture | Assert converter/provider output, then test through the filter chain |
| `jwt()` test passes despite wrong permission claim | Test explicitly passed authorities, skipping production mapping | Test the converter directly and send a bearer request with a decoder test double |
| `tenant_id` claim is in JWT but policy sees empty tenant | Converter or policy reads the wrong claim name/type | Assert `getToken().getClaimAsString("tenant_id")` and test mapping |
| Scope exists yet policy rejects it | Actual authority has `SCOPE_` prefix or custom converter differs | Assert the output authority list and align policy strings |
| `oidcLogin()` passes yet real login fails | Test helper skips authorization code exchange/UserInfo/token validation | Add integration tests with a test authorization server |
| Runtime principal differs from mock principal | Production uses a custom converter/provider while factory builds something else | Align the factory with the real contract or test authorization with the exact token subtype |
| Bearer request returns `401` before reaching controller | Decoder rejects token or bearer token converter is missing | Check header, decoder, issuer/JWK, and sanitized security logs |
| Bearer test returns `403` | Authentication succeeded, yet authorities/tenant fail policy | Check converter and policy; distinguish from `401` authentication failure |

When diagnosing, proceed in order: does the request carry credentials/token; does the filter extract them properly; does the provider/decoder verify them; which principal/authorities does the converter build; what does the authorization policy evaluate. Do not edit a fixture to grant extra permissions just to force a runtime test to pass.

## 11. Practice Exercise

For the multi-tenant invoice-reading API, complete these steps:

1. Write an authorization test with `@WithSecurityContext` for principal `u-42`, tenant `tenant-a`, authority `invoice:read`; confirm matching tenant succeeds and mismatched tenant is denied.
2. Write a unit test for `InvoiceJwtAuthenticationConverter`; confirm `scope` and `permissions` map accurately.
3. Add a test when the `permissions` claim is absent; do not grant `invoice:read` by default.
4. Use a test `JwtDecoder` returning a fixed JWT and send `Authorization: Bearer ...` through `MockMvc`; confirm the runtime converter is called.
5. Create a separate decoder/validator test with JWTs signed by a test key to verify valid tokens and invalid signatures.
6. If using username/password, test `AuthenticationProvider` with valid password, wrong password, and locked account.
7. If using OIDC, test `GrantedAuthoritiesMapper` or `OidcUserService` first; write end-to-end flows only when callback/provider verification is needed.

### Self-Assessment Questions

- Why does `isAuthenticated() == true` inside a factory not prove credentials were verified?
- Which step of the Resource Server runtime does a `jwt()` test with explicit authorities skip?
- How do you prove a custom `JwtAuthenticationConverter` configured on the filter chain actually runs?
- Why should converter tests be separated from JWT signature tests?
- What does `oidcLogin()` verify, and what does it leave unverified about the authorization code flow?
- When a request returns `403`, how do you inspect the converter and policy to distinguish insufficient permission from an authentication bug?

## References

- [Spring Security — Testing Method Security and `@WithSecurityContext`](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security — JWT Authentication Converter](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [Spring Security — Testing OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Reactive Web Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)

Mocked identities let you test authorization quickly and deterministically. Runtime identity conversion must be tested separately at the converter, provider, user service, or actual filter chain. Separating these two goals lets tests confirm both that policies admit the right users and that claim, role, permission, or principal mapping bugs are caught before reaching real requests.
