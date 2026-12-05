# Mocking `OpaqueTokenIntrospector` to Control Results and Errors

When a Spring Security API receives `Authorization: Bearer <access-token>`, the token can be an **opaque token**: a string that does not carry locally readable/verifiable information like a JWT. The Resource Server typically must ask an OAuth2 Authorization Server via **token introspection** whether the token is still valid, who it belongs to, and what permissions it holds. This is also an important boundary in testing: we need to verify that the API behaves properly when introspection succeeds, returns an invalid token, or encounters an outage.

In the **`SPRING_SECURITY_TESTING`** module, the goal is to verify authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications. This lesson uses **MockMvc on a Servlet application** to send a bearer token over real HTTP while **mocking `OpaqueTokenIntrospector`**. That allows you to proactively construct introspection results and errors while still executing the security filter chain, authentication provider, controllers, and authorization rules.

After this lesson, learners will be able to:

- Precisely explain the role of `OpaqueTokenIntrospector` in an OAuth2 Resource Server and how it differs from `JwtDecoder`.
- Register a mock introspector as a bean in the Spring test context, send a token via header, and `verify(introspector).introspect(rawToken)`.
- Construct an `OAuth2AuthenticatedPrincipal` with `sub`, attributes, and authorities for each scenario.
- Verify `200 OK`, `401 Unauthorized`, `403 Forbidden`, and the `WWW-Authenticate` header corresponding to each branch.
- Distinguish an **invalid/expired token** error from a **connection failure to the introspection endpoint**, and recognize the limits of mocking.
- Choose correctly between the `opaqueToken()` request post-processor and a mock introspector; know how to map this to WebFlux's `ReactiveOpaqueTokenIntrospector` / `mockOpaqueToken()`.

## 1. How is an opaque token authenticated?

The client sends an access token string over HTTP. In production, `OpaqueTokenIntrospector` typically calls an introspection endpoint per OAuth2 Token Introspection (RFC 7662), using the resource server's credentials to retrieve token metadata. The response might contain:

```json
{
  "active": true,
  "sub": "alice",
  "scope": "profile reports.read",
  "client_id": "reporting-ui",
  "exp": 1790000000
}
```

`active: true` means the Authorization Server reports that the token is active at the time of introspection. The standard introspector library processes the received data, creates an `OAuth2AuthenticatedPrincipal`, and maps matching scopes into authorities, usually prefixed with `SCOPE_`. If the token is revoked/expired/invalid, the introspector rejects it; the API must not grant identity or permissions to that token.

In Spring Security Servlet, the processing chain can be pictured as follows:

```mermaid
flowchart TD
    A["MockMvc: GET /api/me"] --> B["Spring Security Filter Chain"]
    B --> C["BearerTokenAuthenticationFilter"]
    C --> D{"Has Bearer token?"}
    D -->|No| E["AuthenticationEntryPoint → 401"]
    D -->|Yes| F["BearerTokenAuthenticationToken"]
    F --> G["OpaqueTokenAuthenticationProvider"]
    G --> H["OpaqueTokenIntrospector.introspect(rawToken)"]
    H -->|Returns OAuth2AuthenticatedPrincipal| I["BearerTokenAuthentication"]
    I --> J{"Has required authority?"}
    J -->|Yes| K["Controller → 200"]
    J -->|No| L["AccessDeniedHandler → 403"]
    H -->|BadOpaqueTokenException| M["Bearer authentication failed → 401"]
```

The test point **replaced by Mockito** is the `introspect(rawToken)` call. Header parsing, filter chain execution, `Authentication` creation, and authorization enforcement still run according to the application's Spring Security configuration.

| Component | Role | Still runs for real when mocking the introspector? |
| --- | --- | --- |
| `BearerTokenAuthenticationFilter` | Reads the `Authorization: Bearer ...` header and creates an authentication request | Yes |
| `OpaqueTokenAuthenticationProvider` | Calls the introspector and converts the result into an `Authentication` | Yes |
| `OpaqueTokenIntrospector` | Validates the token and returns an `OAuth2AuthenticatedPrincipal` | **Mocked** |
| `SecurityContextHolder` | Holds the request's `Authentication` in Servlet | Yes |
| `AuthorizationFilter` | Checks endpoint access permissions | Yes |
| Introspection HTTP endpoint | Verifies `active`, scope, expiration, and revocation at the identity provider | **Not called** |

In the default configuration, the successful authentication result is a `BearerTokenAuthentication`; its principal has type `OAuth2AuthenticatedPrincipal`. This is a key distinction from `JwtAuthenticationToken` when a Resource Server uses `JwtDecoder`. An opaque token can have any format, even a string that looks like a JWT: what decides in this lesson is the **configured introspection mechanism**, not the number of segments in the token string.

## 2. How does mocking the introspector differ from `spring-security-test`'s `opaqueToken()`?

Spring Security Test lets you simulate an authenticated user via:

```java
mockMvc.perform(get("/api/me")
        .with(opaqueToken().attributes(attrs ->
                attrs.put("sub", "alice"))))
        .andExpect(status().isOk());
```

Here `opaqueToken()` is `SecurityMockMvcRequestPostProcessors.opaqueToken()`. It pre-populates a mocked `BearerTokenAuthentication` for the request; **it does not need a Bearer header, does not call `OpaqueTokenIntrospector`, and does not contact the Authorization Server**.

If your only goal is testing authorization or controllers given an existing principal, this approach is simple and sensible. However, if you want to verify **reading a bearer token from the header and calling the right introspector**, you must send the header and mock the **introspector bean**:

```java
when(introspector.introspect("opaque-active"))
        .thenReturn(principal);

mockMvc.perform(get("/api/me")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer opaque-active"))
        .andExpect(status().isOk());

verify(introspector).introspect("opaque-active");
```

| Approach | Sends raw bearer token? | Introspector called? | Good for testing |
| --- | --- | --- | --- |
| `.with(opaqueToken())` | Not needed | No | Authorization and controllers with a mocked opaque identity |
| `.with(jwt())` | Not needed | No | Authorization with a mocked `JwtAuthenticationToken` |
| `.with(user(...))` / `@WithMockUser` | Not needed | No | Permissions by mocked username/password user |
| HTTP `Authorization: Bearer ...` + mock introspector | Yes | Yes | Bearer resolution, authentication provider, authorities, 200/401/403 |
| HTTP bearer + mock introspection server | Yes | Yes | HTTP client, serialization, `active`, timeouts, credentials, and real mapping |

Do not use `opaqueToken()` to claim a test verified token introspection. Testing an endpoint with a mocked principal is a different layer of evidence.

## 3. Sample Servlet application using an Opaque Token Resource Server

The examples target **Java 17+ / Spring Boot 3.x / Spring Security 6.x** with `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-test`, and `spring-security-test`. Bean mocking APIs can vary across versions; below we use `@TestConfiguration` + Mockito to avoid depending on `@MockBean`/`@MockitoBean`.

Place the application, configuration, and controller classes in a package scanned by Spring Boot. In a real Java project, each `public class` should be placed in a Java file of the same name.

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OpaqueDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(OpaqueDemoApplication.class, args);
    }
}
```

### Protecting two endpoints with scopes

`GET /api/me` requires an authenticated user; `GET /api/reports/monthly` requires `SCOPE_reports.read`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OpaqueApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/api/**")
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/api/reports/**")
                        .hasAuthority("SCOPE_reports.read")
                        .anyRequest().authenticated())
                .sessionManagement(session ->
                        session.sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                .oauth2ResourceServer(oauth ->
                        oauth.opaqueToken(Customizer.withDefaults()))
                .build();
    }
}
```

Depending on the application, you may also configure CSRF, exception handlers, `OpaqueTokenAuthenticationConverter`, or multiple `SecurityFilterChain` beans. Here all example requests are GET, so we focus solely on introspection and permissions; `securityMatcher("/api/**")` means this example scopes the chain to URLs starting with `/api/`.

**Production** needs real introspection configured via an `OpaqueTokenIntrospector` bean or Spring Boot-compatible properties such as `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri/client-id/client-secret`. **The tests below** provide a dedicated mock introspector, so no HTTP requests go to an Identity Provider.

### Controller reading `BearerTokenAuthentication` results

```java
import java.util.Map;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.server.resource.authentication.BearerTokenAuthentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OpaqueApiController {

    @GetMapping("/api/me")
    Map<String, Object> me(BearerTokenAuthentication authentication) {
        return Map.of(
                "name", authentication.getName(),
                "subject", authentication.getTokenAttributes().get("sub"),
                "authorities", authentication.getAuthorities().stream()
                        .map(GrantedAuthority::getAuthority)
                        .toList()
        );
    }

    @GetMapping("/api/reports/monthly")
    String report(BearerTokenAuthentication authentication) {
        return "report for " + authentication.getName();
    }
}
```

`getTokenAttributes()` retrieves metadata attached to the principal after introspection. `getName()` retrieves the identity name supplied by the principal. When constructing a mock principal, we control the name, attributes, and authorities to highlight the difference between **user information** and **access permissions**.

## 4. Creating a mock `OpaqueTokenIntrospector` bean

A stable way to set up the test context is to define the introspector bean as a Mockito mock and inject that exact bean into the test:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import static org.mockito.Mockito.mock;

@TestConfiguration(proxyBeanMethods = false)
class MockIntrospectionConfiguration {
    @Bean
    @Primary
    OpaqueTokenIntrospector testIntrospector() {
        return mock(OpaqueTokenIntrospector.class);
    }
}
```

`@Primary` is useful when multiple candidates exist in the test context; however, it will not help if the security chain creates its own introspector or is explicitly wired with another instance, such as `.opaqueToken(opaque -> opaque.introspector(otherInstance))`. In that case, ensure the test replaces the exact **instance used by the filter chain**.

On Spring Framework versions with `@MockitoBean`, an alternative is:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@MockitoBean
OpaqueTokenIntrospector introspector;
```

`@MockitoBean` belongs to supported Spring Test versions (e.g., Spring Framework 6.2+); older applications can use Spring Boot's `@MockBean` per their compatible version. **Use only one mock declaration strategy per bean** to avoid accidentally creating two introspectors where Mockito records calls on a different bean than the one Spring Security uses.

## 5. MockMvc test suite: valid, invalid, and under-privileged tokens

The goal of the following test class is to **keep running the real authentication filter** while controlling each branch via `when(introspector.introspect(token))`. In this example, `MockIntrospectionConfiguration` is the test configuration class from the previous section.

```java
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.hasItem;
import static org.hamcrest.Matchers.startsWith;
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
        OpaqueDemoApplication.class,
        MockIntrospectionConfiguration.class
})
@AutoConfigureMockMvc
class OpaqueIntrospectionMvcTest {

    @Autowired MockMvc mockMvc;
    @Autowired OpaqueTokenIntrospector introspector;

    private static OAuth2AuthenticatedPrincipal principal(
            String name, String authority, String scope) {
        return new DefaultOAuth2AuthenticatedPrincipal(
                name,
                Map.of(
                        "sub", name,
                        "scope", scope,
                        "active", true
                ),
                AuthorityUtils.createAuthorityList(authority)
        );
    }

    @BeforeEach
    void resetBeforeEachTest() {
        reset(introspector);
    }

    @Test
    void activeToken_returns200AndPrincipal() throws Exception {
        when(introspector.introspect("opaque-profile"))
                .thenReturn(principal(
                        "alice", "SCOPE_profile", "profile"));

        mockMvc.perform(get("/api/me")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer opaque-profile"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.name").value("alice"))
                .andExpect(jsonPath("$.subject").value("alice"))
                .andExpect(jsonPath("$.authorities",
                        hasItem("SCOPE_profile")));

        verify(introspector).introspect("opaque-profile");
    }

    @Test
    void tokenWithRequiredScope_returns200() throws Exception {
        when(introspector.introspect("opaque-reports"))
                .thenReturn(principal(
                        "bob", "SCOPE_reports.read", "reports.read"));

        mockMvc.perform(get("/api/reports/monthly")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer opaque-reports"))
                .andExpect(status().isOk())
                .andExpect(content().string("report for bob"));

        verify(introspector).introspect("opaque-reports");
    }

    @Test
    void activeTokenWithoutRequiredAuthority_returns403()
            throws Exception {
        when(introspector.introspect("opaque-profile-only"))
                .thenReturn(principal(
                        "alice", "SCOPE_profile", "profile"));

        mockMvc.perform(get("/api/reports/monthly")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer opaque-profile-only"))
                .andExpect(status().isForbidden());

        verify(introspector).introspect("opaque-profile-only");
    }

    @Test
    void revokedOrInvalidToken_returns401() throws Exception {
        when(introspector.introspect("opaque-revoked"))
                .thenThrow(new BadOpaqueTokenException(
                        "Token is inactive"));

        mockMvc.perform(get("/api/me")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer opaque-revoked"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string(
                        HttpHeaders.WWW_AUTHENTICATE,
                        containsString("invalid_token")));

        verify(introspector).introspect("opaque-revoked");
    }

    @Test
    void absentBearer_returns401WithoutIntrospection()
            throws Exception {
        mockMvc.perform(get("/api/me"))
                .andExpect(status().isUnauthorized())
                .andExpect(header().string(
                        HttpHeaders.WWW_AUTHENTICATE,
                        startsWith("Bearer")));

        verifyNoInteractions(introspector);
    }
}
```

In this test class, `@AutoConfigureMockMvc` must keep the security filter chain active; if `addFilters = false` is used accidentally, the results will no longer reflect the bearer authentication path. `@BeforeEach` resets the Mockito mock between tests sharing the context; tests sharing this mock should not run concurrently while resetting/stubbing in parallel.

**Meaning of the three assertion types:**

1. `status().isOk()/isUnauthorized()/isForbidden()` checks the HTTP response.
2. `jsonPath(...)` or `content().string(...)` verifies that the controller actually receives the expected identity after introspection.
3. `verify(introspector).introspect("...")` confirms that the filter and provider passed the **exact raw bearer token** to the introspector.

If a 401 test **without a header** passes while `verifyNoInteractions(introspector)` also passes, that is the right behavior: the request has no bearer token, so there is no token string to introspect. For requests with the header, `verify(...)` is concrete evidence that the request flowed through the right component.

### Interpreting 200 / 401 / 403 results

| Scenario | Mock introspector result | HTTP result | Conclusion |
| --- | --- | --- | --- |
| No bearer sent | No call to introspector | `401` | No authenticated identity |
| Revoked bearer | Throws `BadOpaqueTokenException` | `401` | Authentication failed; token rejected |
| Valid bearer, missing report permission | Principal has `SCOPE_profile` | `403` | Authentication succeeded, authorization denied |
| Valid bearer, has report permission | Principal has `SCOPE_reports.read` | `200` | Authentication and authorization succeeded |
| Valid bearer, calling `/api/me` | Any principal accepted | `200` | Endpoint only requires `authenticated()` |

These outcomes assume the default Resource Server configuration and entry point/denied handler from the example. Applications with custom exception handlers or multiple security chains may return different statuses; in that case, tests must follow that URL's actual contract.

## 6. Controlling scopes and authorities in the right place

Real introspection responses commonly contain a `scope` claim:

```json
{
  "active": true,
  "sub": "alice",
  "scope": "profile reports.read"
}
```

`SpringOpaqueTokenIntrospector` or a real introspector implementation can convert scopes into `SCOPE_profile` and `SCOPE_reports.read` authorities. However, **when mocking the `introspect()` method directly**, the test must supply **authorities inside `OAuth2AuthenticatedPrincipal`** for them to take effect. Simply setting the `"scope": "reports.read"` attribute and returning a principal with an empty authority list is not equivalent to running the real introspector implementation's mapping.

For example:

```java
// Has "scope" attribute, but the principal does NOT have the corresponding authority.
OAuth2AuthenticatedPrincipal noAuthority =
        new DefaultOAuth2AuthenticatedPrincipal(
                "alice",
                Map.of(
                        "sub", "alice",
                        "scope", "reports.read",
                        "active", true),
                AuthorityUtils.NO_AUTHORITIES
        );

when(introspector.introspect("opaque-without-authority"))
        .thenReturn(noAuthority);

mockMvc.perform(get("/api/reports/monthly")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer opaque-without-authority"))
        .andExpect(status().isForbidden());
```

With a standard converter/provider configuration that uses the principal's authorities, this is how you test the difference between **scope metadata** and **permissions granted to the Authentication**. If the application customizes `OpaqueTokenAuthenticationConverter` to re-read attributes and build authorities itself, results must be verified against the actually configured converter.

To simulate multiple permissions, pass all required authorities to the principal:

```java
OAuth2AuthenticatedPrincipal multiScope =
        new DefaultOAuth2AuthenticatedPrincipal(
                "alice",
                Map.of(
                        "sub", "alice",
                        "scope", "profile reports.read",
                        "active", true),
                AuthorityUtils.createAuthorityList(
                        "SCOPE_profile", "SCOPE_reports.read")
        );
```

Do not confuse `hasRole("reports.read")` with `hasAuthority("SCOPE_reports.read")`. `hasRole` usually prepends `ROLE_`, whereas Resource Server scopes typically use the `SCOPE_` prefix. A 403 after introspection may simply be due to a permission rule mismatching the authority, unrelated to token revocation.

**Regarding principal name:** The `DefaultOAuth2AuthenticatedPrincipal(name, attributes, authorities)` constructor lets you control `getName()` independently of the `sub` value in metadata. The examples use `alice` for both to show a simple contract. If the server uses `username`, `client_id`, or a custom claim as the name, explicitly define and test the mapping rule.

## 7. Invalid token errors vs. introspection infrastructure errors

Two error groups should be distinguished in API design and tests.

### 7.1. Inactive, invalid, or revoked tokens

With a standard introspector, an `active: false` response prevents the token from authenticating. When mocking the **`introspect` method**, simulate this with the exception representing an invalid token:

```java
when(introspector.introspect("opaque-inactive"))
        .thenThrow(new BadOpaqueTokenException(
                "Token is inactive"));
```

This is the `401 Unauthorized` branch under the standard bearer entry point, which may include a challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
```

The header may contain additional realm/error descriptions or other values depending on configuration. Avoid hard-matching the entire header if the application requirement is simply indicating an invalid token; asserting that it contains `invalid_token` is usually more resilient.

**Do not simulate inactive tokens by returning a principal with `active: false` and expecting 401.** When Mockito is configured to **return a principal**, it has already bypassed the real introspector's `active` check. The provider may continue treating that result as authenticated. Such a test risks creating the false impression that Spring Security ignores revoked tokens in production.

### 7.2. Introspection endpoint timeout or unavailability

Connection issues, client authentication failures at the introspection endpoint, or unreadable responses can be represented by `OAuth2IntrospectionException` or another HTTP/implementation library exception. This is an **inability to verify token validity**, distinct from a definitive `active: false` conclusion.

```java
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;

when(introspector.introspect("opaque-unchecked"))
        .thenThrow(new OAuth2IntrospectionException(
                "Introspection service unavailable"));
```

Do not automatically assume `401` for **every** `OAuth2IntrospectionException`. How the exception is handled by `OpaqueTokenAuthenticationProvider` and the final response can depend on the Spring Security version, exception translation layer, and configured handlers. For timeouts/infrastructure failures, many applications choose an appropriate server error response (e.g., 503 when a policy exists) and must never fail open to grant access.

When designing dedicated tests for infrastructure errors:

1. Define a **fail-closed policy**: never create an `Authentication` that permits access.
2. Document the application's expected status/error contract for upstream failures before asserting.
3. Separately test the logic converting exceptions into responses if the application has a custom `AuthenticationEntryPoint` or handler.
4. Avoid exposing raw tokens, client secrets, or full internal exceptions in logs or error bodies.

The example only illustrates how to stub the error; do not assume a fixed HTTP code for an environment whose error policy has not been defined.

### 7.3. Unexpected values from mocks

If Mockito is not stubbed for a token, the mock may return `null`. This is not a valid introspection result to use as an "inactive" case. It can cause programming errors or confusing outcomes depending on the version. Explicitly stub a successful return or exception for every case; use `verify(...)` to see which token was actually passed to the introspector.

## 8. Comparing mock introspector tests with real introspection tests

Mocking `OpaqueTokenIntrospector` **does not** call an RFC 7662 endpoint. Thus, this test proves the Resource Server's Bearer flow and authorization, but does not prove client credentials, HTTPS, request encoding, `active` handling, scope parsing, or timeout handling of the introspection client.

| Behavior | Mocking `OpaqueTokenIntrospector` with Mockito | Real introspection via HTTP test server |
| --- | --- | --- |
| Bearer header extracted by filter | Yes | Yes |
| Provider calls `introspect(rawToken)` | Can `verify` | Can observe server requests |
| 200/401/403 after authentication/authorization | Yes | Yes |
| Mapping principal/authorities returned by mock | Yes | No mock needed; tests real mapping |
| HTTP form sent to introspection endpoint | No | Yes |
| Client authentication for endpoint | No | Yes |
| Handling `active: true/false` response | Only simulated via return/exception | Yes |
| Handling network errors, timeouts, malformed payloads | Only simulated via exception | Can be verified more end-to-end |
| Real token revocation at Authorization Server | No | Needs an appropriate IdP environment |

When you need to test the real introspection client, you can use an HTTP stub server such as WireMock or MockWebServer to return predefined introspection payloads; in that setup, **do not mock `OpaqueTokenIntrospector`**. Keep test credentials and stub endpoints local. For enterprise APIs, it is good practice to have both fast 200/401/403 tests with Mockito and a few integration tests covering response parsing, scope mapping, and upstream error cases.

## 9. Reactive: matching the right `WebTestClient` API

WebFlux uses **`ReactiveOpaqueTokenIntrospector`**, which returns `Mono<OAuth2AuthenticatedPrincipal>`. It differs from the synchronous Servlet interface. With `WebTestClient` and `SecurityWebFilterChain`, the corresponding mock approach is:

```java
import reactor.core.publisher.Mono;

when(reactiveIntrospector.introspect("reactive-active"))
        .thenReturn(Mono.just(principal));

webTestClient.get()
        .uri("/api/me")
        .header(HttpHeaders.AUTHORIZATION, "Bearer reactive-active")
        .exchange()
        .expectStatus().isOk();

verify(reactiveIntrospector).introspect("reactive-active");
```

This snippet illustrates the **reactive call path**; running it standalone requires a WebFlux application context, a mock `ReactiveOpaqueTokenIntrospector` bean, a `SecurityWebFilterChain` configured with `oauth2ResourceServer(...opaqueToken...)`, a bound `WebTestClient`, and the corresponding endpoint.

For a rejected token, you can stub:

```java
when(reactiveIntrospector.introspect("reactive-inactive"))
        .thenReturn(Mono.error(
                new BadOpaqueTokenException("inactive")));
```

Spring Security Test also supports `mockOpaqueToken()` for `WebTestClient`:

```java
webTestClient.mutateWith(mockOpaqueToken()
                .attributes(attrs -> attrs.put("sub", "alice")))
        .get()
        .uri("/api/me")
        .exchange()
        .expectStatus().isOk();
```

`mockOpaqueToken()` pre-populates an identity in the security context to test access control, much like `opaqueToken()` in MockMvc. To observe the introspector invocation from a Bearer header, use an **HTTP header + mock `ReactiveOpaqueTokenIntrospector`**. Do not use `MockMvc` with reactive security filters or substitute synchronous `OpaqueTokenIntrospector` for `ReactiveOpaqueTokenIntrospector` assuming they are equivalent.

## 10. Common mistakes when testing opaque tokens

**Disabling security filters and expecting introspection to run:** With `@AutoConfigureMockMvc(addFilters = false)` or a standalone MockMvc setup without a security filter chain, requests can reach controllers without bearer authentication. Check the test configuration and verify `introspect(...)` is actually called.

**Using `opaqueToken()` to verify header handling:** This post-processor injects a pre-built authentication. It does not check header parsing, perform introspection, or catch introspector bean misconfigurations.

**Mocking the wrong bean:** The production chain might specify `introspector(customInstance)` or use a differently configured bean; the mock injected into the test is not guaranteed to be the instance used by the provider. Use `verify(...)`, inspect wiring, and avoid duplicate beans for the same purpose.

**Setting only the `scope` attribute without adding authorities:** A mocked principal must carry authorities matching how the application's converter/provider behaves. Never assume a mock reuses the real introspector's scope-mapping logic.

**Returning `active: false` as a "failed login" principal:** That data has already crossed the introspector boundary. To simulate an inactive token, stub `BadOpaqueTokenException`; testing how `active` is read belongs in tests of the real introspector.

**Confusing 401 and 403:** 401 typically indicates a missing or unauthenticated token. 403 typically occurs after identity is established but permissions are missing. A POST missing CSRF can also return 403; separate CSRF tests from bearer tests.

**Treating every introspection error as a bad token:** Network/timeout errors do not tell you whether a token is active or inactive. Design the API to fail closed and check statuses against the error contract rather than always asserting 401.

**Leaking tokens in test logs:** Opaque token strings can be sensitive secrets in practice. Use non-production test constants and avoid logging headers or introspection responses containing production tokens, even on test failures.

**Using mock tests to claim real token revocation is tested:** A mock can throw errors on demand, but it does not prove the Authorization Server actually rejects revoked tokens. That requires integration tests or a test IdP environment.

## 11. Verification checklist and practice exercises

A MockMvc test suite with `OpaqueTokenIntrospector` should include:

- GET without a Bearer header: 401 and `verifyNoInteractions(introspector)`.
- GET with a valid Bearer: mock returns principal, 200 response, correct principal details, `verify(introspector).introspect(rawToken)`.
- GET on a scope-protected route: principal with sufficient authority returns 200; principal missing the authority returns 403.
- GET with an inactive/revoked token: mock throws `BadOpaqueTokenException`, API returns 401.
- At least one test actually sending a **Bearer header** and a quick authorization test using `opaqueToken()` to separate their scopes.
- If there is an error policy for introspection timeouts, verify upstream errors separately without letting requests bypass authorization.
- If there is a custom `OpaqueTokenAuthenticationConverter`, verify principal/authorities are mapped properly from the introspection result.

**Exercise 1:** Add endpoint `GET /api/audit` requiring `SCOPE_audit.read`. Write three tests: a token without the audit scope, a token with the audit scope, and an inactive token. Each test must verify that the raw token was introspected.

**Exercise 2:** Create a principal with attribute `"scope": "reports.read"` but `AuthorityUtils.NO_AUTHORITIES`. Predict the status when accessing `/api/reports/monthly` under the example configuration, run the test, and explain why the result differs from returning a principal that already has `SCOPE_reports.read`.

**Exercise 3:** Try using `.with(opaqueToken())` instead of the Bearer header in `activeToken_returns200AndPrincipal`. Observe why the endpoint can still return 200 while Mockito records no call to `introspect(...)`.

**Exercise 4:** Design an integration test using a mock HTTP introspection server returning `active: false`. Compare what extra behavior is verified compared to a Mockito test throwing `BadOpaqueTokenException`.

### References

- [Spring Security — OAuth2 Resource Server Opaque Token (Servlet)](https://docs.spring.io/spring-security/reference/6.5/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Testing OAuth2 with MockMvc](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Opaque Token (Reactive)](https://docs.spring.io/spring-security/reference/6.5/reactive/oauth2/resource-server/opaque-token.html)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)

When you need to verify that a **Bearer token flows from the header to the authentication provider and produces authentication/authorization outcomes**, mocking `OpaqueTokenIntrospector` is the right seam. When you need to verify that **the Authorization Server returns active/inactive tokens, scope mapping, and introspection client HTTP errors**, you must test the real introspector implementation with a stub endpoint or suitable integration environment. Separating these two responsibilities keeps Spring Security tests aligned with what each layer actually owns.
