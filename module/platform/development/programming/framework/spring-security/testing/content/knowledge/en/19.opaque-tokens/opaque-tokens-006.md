# Sending a Real Bearer Token to Test the Path Through the Introspector

In an application using OAuth2 Resource Server, a test with `opaqueToken()` can return `200 OK` even when no request ever reaches the introspection endpoint. That happens because `spring-security-test`'s `opaqueToken()` pre-populates a `BearerTokenAuthentication` into the security context. To verify the **authentication path of a bearer token**, you must send the actual token string in the HTTP header and observe Spring Security calling `OpaqueTokenIntrospector` (Servlet) or `ReactiveOpaqueTokenIntrospector` (Reactive).

This lesson belongs to the **Opaque token** chapter of the **SPRING_SECURITY_TESTING** module, focusing on testing HTTP authentication and authorization using `MockMvc`, `WebTestClient`, and `spring-security-test`. The token values in the examples are opaque strings created specifically for tests: no valid JWT is needed, no production tokens are used, and no real identity provider is called.

## 1. Distinguishing mocked identity from sending a bearer token

The two requests below look identical to the controller, yet they verify two different behaviors:

~~~java
// Pre-populates an authenticated user. Does not call the introspector.
mockMvc.perform(get("/api/profile")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_profile.read"))))
    .andExpect(status().isOk());

// Bearer header goes through the security filter and introspector.
mockMvc.perform(get("/api/profile")
        .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-live-001"))
    .andExpect(status().isOk());
~~~

In the first example, `SecurityMockMvcRequestPostProcessors`'s `opaqueToken()` directly establishes an appropriate identity for authorization testing. That test **does not prove** that a client token is extracted, verified, or checked for `active` status.

In the second example, `BearerTokenAuthenticationFilter` processes the `Authorization: Bearer opaque-live-001` header and passes the token to the authentication mechanism. When the Resource Server is configured for opaque tokens, `OpaqueTokenAuthenticationProvider` calls `OpaqueTokenIntrospector.introspect("opaque-live-001")`. The authentication outcome depends on what the introspector returns.

The word **real** in "sending a real bearer token" refers to **how the token is sent over HTTP and routed through the real security processing path**. There is no need to include secrets, active production tokens, or external network calls in tests.

~~~mermaid
sequenceDiagram
    participant Client as MockMvc/WebTestClient
    participant Filter as Security filter chain
    participant Intro as OpaqueTokenIntrospector
    participant IdP as Introspection endpoint
    participant API as Controller
    Client->>Filter: GET /api/profile + Authorization: Bearer opaque-live-001
    Filter->>Intro: introspect("opaque-live-001")
    Intro->>IdP: POST /introspect, token=opaque-live-001
    IdP-->>Intro: {"active":true,"sub":"alice","scope":"profile.read"}
    Intro-->>Filter: OAuth2AuthenticatedPrincipal
    Filter->>API: Valid Authentication + sufficient permissions
    API-->>Client: 200 OK
~~~

Resource Servers typically send introspection requests via HTTP `POST` with an `application/x-www-form-urlencoded` body containing the `token` field. They may use HTTP Basic with the **Resource Server's client ID and client secret** when calling the authorization server. That is *outbound* authentication from the Resource Server to the IdP, distinct from the *inbound* Bearer header from the client.

## 2. What is confirmed after introspection?

For example, the authorization server returns JSON for an active token:

~~~json
{
  "active": true,
  "sub": "alice",
  "scope": "profile.read profile.write",
  "client_id": "web-client",
  "token_type": "Bearer"
}
~~~

Spring Security creates an `OAuth2AuthenticatedPrincipal` from the valid result. Standard scopes are mapped into authorities prefixed with `SCOPE_`: `profile.read` corresponds to `SCOPE_profile.read`. When authentication succeeds, a Servlet controller can receive `BearerTokenAuthentication`; WebFlux can likewise use the corresponding principal.

| Scenario | Typical HTTP response with Bearer Resource Server |
| --- | --- |
| No Bearer sent to a protected endpoint | `401 Unauthorized`; introspector is not called |
| Token `active=true`, sufficient scope | `200 OK`; introspector is called |
| Token `active=false` or revoked | `401 Unauthorized` |
| Token `active=true` but missing authority | `403 Forbidden` |
| Introspection endpoint timeout / HTTP 5xx | Authentication cannot complete; exact HTTP code depends on error handling, may be a server error |
| `opaqueToken()` creates an identity with sufficient permissions | May return `200`, but the introspector is not called |

Distinguishing `401` (unauthenticated) from `403` (valid identity, insufficient permissions) is essential. When introspection fails, the system must not automatically treat the token as valid; however, do not hardcode `401` assertions for **every** network error because infrastructure exceptions may be handled differently.

Introspection also supports tokens shaped like JWTs if the Resource Server is configured to verify via introspection. The token value is passed to the introspector as a string; having three dot-separated parts does not automatically cause `JwtDecoder` to be used.

## 3. Creating a Servlet application for the test

For Spring Boot using Spring MVC, an example Gradle Kotlin DSL dependency block:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testImplementation("org.wiremock:wiremock-standalone:3.13.2")
}
~~~

Illustrative Java configuration for the application:

~~~java
@Configuration
class OpaqueSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/profile")
                    .hasAuthority("SCOPE_profile.read")
                .requestMatchers("/api/admin")
                    .hasAuthority("SCOPE_admin")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()))
            .build();
    }
}

@RestController
class ProfileController {
    @GetMapping("/api/profile")
    Map<String, String> profile(BearerTokenAuthentication authentication) {
        return Map.of("subject", authentication.getName());
    }

    @GetMapping("/api/admin")
    String admin() {
        return "ADMIN";
    }
}
~~~

These classes belong to the same Spring Boot application and are within component scan scope. Key imports include `HttpSecurity`, `SecurityFilterChain`, `Customizer`, `BearerTokenAuthentication`, `@Configuration`, `@Bean`, `@RestController`, and `@GetMapping`.

Spring Boot can auto-configure an HTTP introspector using property settings:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://idp.example.test/oauth2/introspect
          client-id: resource-server
          client-secret: test-only-placeholder
~~~

This is an illustrative configuration only. In tests, `@DynamicPropertySource` will replace the URI with a local WireMock HTTP server and set test-specific client credentials. In real applications, keep client secrets out of source code; a custom `OpaqueTokenIntrospector` bean can replace the introspector auto-configured from these properties.

## 4. MockMvc with WireMock: testing HTTP introspection end-to-end

WireMock simulates the authorization server while still receiving **real HTTP requests from the Resource Server's introspector**. The test below uses the configuration and controller from section 3, starts a server on a random port, and points Spring Boot to that endpoint. Place the class in `src/test/java` of the Spring Boot application.

~~~java
import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OpaqueBearerMvcTest {

    private static final WireMockServer idp =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        idp.start(); // Port is ready before Boot reads dynamic properties.
    }

    @DynamicPropertySource
    static void introspectionProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> idp.baseUrl() + "/oauth2/introspect");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "resource-server");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "demo-secret");
    }

    @Autowired
    MockMvc mvc;

    @BeforeEach
    void resetServer() {
        idp.resetAll();
    }

    @AfterAll
    static void shutdown() {
        idp.stop();
    }

    private static void active(String token, String subject, String scopes) {
        idp.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withBasicAuth("resource-server", "demo-secret")
            .withFormParam("token", equalTo(token))
            .willReturn(okJson("""
                {
                  "active": true,
                  "sub": "%s",
                  "scope": "%s"
                }
                """.formatted(subject, scopes))));
    }

    private static void inactive(String token) {
        idp.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withBasicAuth("resource-server", "demo-secret")
            .withFormParam("token", equalTo(token))
            .willReturn(okJson("{\"active\":false}")));
    }

    @Test
    void bearerHeaderReallyCallsIntrospection() throws Exception {
        active("opaque-live-001", "alice", "profile.read");

        mvc.perform(get("/api/profile")
                .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-live-001"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"));

        // Evidence of an HTTP POST to the introspection endpoint.
        idp.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=opaque-live-001")));
    }

    @Test
    void inactiveTokenIsRejected() throws Exception {
        inactive("opaque-revoked-001");

        mvc.perform(get("/api/profile")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer opaque-revoked-001"))
            .andExpect(status().isUnauthorized());

        idp.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=opaque-revoked-001")));
    }

    @Test
    void activeTokenWithoutAdminScopeReturns403() throws Exception {
        active("opaque-read-only", "alice", "profile.read");

        mvc.perform(get("/api/admin")
                .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-read-only"))
            .andExpect(status().isForbidden());

        idp.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect")));
    }

    @Test
    void missingBearerDoesNotCallIntrospection() throws Exception {
        mvc.perform(get("/api/profile"))
            .andExpect(status().isUnauthorized());

        idp.verify(0, postRequestedFor(urlEqualTo("/oauth2/introspect")));
    }

    @Test
    void opaqueTokenMockBypassesIntrospection() throws Exception {
        mvc.perform(get("/api/profile")
                .with(opaqueToken()
                    .attributes(a -> a.put("sub", "mock-user"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_profile.read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("mock-user"));

        idp.verify(0, postRequestedFor(urlEqualTo("/oauth2/introspect")));
    }

    @Test
    void revokedBetweenRequestsIsRejectedOnSecondRequest()
            throws Exception {
        active("opaque-switch-001", "alice", "profile.read");

        mvc.perform(get("/api/profile")
                .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-switch-001"))
            .andExpect(status().isOk());

        idp.resetAll();
        inactive("opaque-switch-001");

        mvc.perform(get("/api/profile")
                .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-switch-001"))
            .andExpect(status().isUnauthorized());

        idp.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect")));
    }
}
~~~

Java 17+ supports the text block syntax used in this example. When adapting to a real application, ensure the context uses the target introspector and real Spring Security filter chain. Custom extensions such as caching, principal converters, or another filter chain can change the execution path; adjust tests to match the application's configuration.

In `bearerHeaderReallyCallsIntrospection`, checking `200` alone is not enough: `idp.verify(...)` proves the introspector sent a request carrying the **exact token value**. The WireMock stub only returns `active=true` JSON when the endpoint, Basic credentials, and `token` form field match. That additionally verifies the Resource Server's client authentication configuration toward the authorization server.

`activeTokenWithoutAdminScopeReturns403` shows that introspection succeeded, yet `scope=profile.read` does not grant `SCOPE_admin`. `opaqueTokenMockBypassesIntrospection` serves as a control: it still gets `200`, while HTTP introspection receives **0 requests**. `revokedBetweenRequestsIsRejectedOnSecondRequest` illustrates a token becoming invalid between two requests; this outcome assumes no custom introspection cache in the Resource Server.

## 5. When you only need to verify that the filter calls the introspector

If a test only needs to prove that the **bearer string is passed properly into the introspector interface** without checking HTTP traffic to the IdP, you can replace the introspector with an object that records invocations:

~~~java
final class RecordingIntrospector implements OpaqueTokenIntrospector {
    private final List<String> received = new CopyOnWriteArrayList<>();

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        received.add(token);
        if (!token.equals("opaque-known-001")) {
            throw new BadOpaqueTokenException("inactive");
        }
        return new DefaultOAuth2AuthenticatedPrincipal(
            "alice",
            Map.of("sub", "alice", "scope", "profile.read"),
            List.of(new SimpleGrantedAuthority("SCOPE_profile.read")));
    }

    List<String> receivedTokens() {
        return List.copyOf(received);
    }
}

@TestConfiguration
class RecordingIntrospectionConfig {
    @Bean
    RecordingIntrospector introspector() {
        return new RecordingIntrospector();
    }
}
~~~

Import this configuration into **a separate integration test class**, ensuring the `RecordingIntrospector` bean is used by the Resource Server. When the test calls:

~~~java
mvc.perform(get("/api/profile")
        .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-known-001"))
    .andExpect(status().isOk());

assertThat(recordingIntrospector.receivedTokens())
    .containsExactly("opaque-known-001");
~~~

...the test verifies Bearer header → filter → introspector. However, this type of test **does not verify** the form body, Basic credentials, timeouts, HTTP errors, or JSON parsing. Do not mix this bean with the WireMock HTTP introspector in the same test context without an explicit bean selection mechanism.

`BadOpaqueTokenException` is the exception reserved for invalid opaque tokens at the introspection layer. Using it in a fake introspector simulates a rejected token without calling an authorization server.

## 6. WebFlux: using WebTestClient to go through the Reactive introspector

Reactive applications use `SecurityWebFilterChain` and `ReactiveOpaqueTokenIntrospector`:

~~~java
@Configuration
@EnableWebFluxSecurity
class ReactiveOpaqueSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/profile")
                    .hasAuthority("SCOPE_profile.read")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()))
            .build();
    }
}

@RestController
class ReactiveProfileController {
    @GetMapping("/api/profile")
    Mono<Map<String, String>> profile(
            @AuthenticationPrincipal OAuth2AuthenticatedPrincipal principal) {
        return Mono.just(Map.of("subject", principal.getName()));
    }
}
~~~

Just like Servlet, when Spring Boot has the properties `spring.security.oauth2.resourceserver.opaquetoken.introspection-uri`, `client-id`, and `client-secret`, a WebFlux application can auto-configure a Reactive HTTP introspector. In tests, the Reactive Resource Server can point to WireMock with `@DynamicPropertySource` as in section 4. Subsequent `WebTestClient` calls **do not** use `mockOpaqueToken()`:

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "spring.main.web-application-type=reactive"
)
@AutoConfigureWebTestClient
class ReactiveOpaqueBearerTest {

    @Autowired
    WebTestClient client;

    // Before the test, configure WireMock and DynamicPropertySource
    // as in the Servlet section: opaque-reactive-live -> active=true,
    // sub=bob, scope=profile.read;
    // opaque-reactive-revoked -> active=false.

    @Test
    void activeBearerIsAcceptedThroughReactiveIntrospection() {
        client.get()
            .uri("/api/profile")
            .headers(h -> h.setBearerAuth("opaque-reactive-live"))
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.subject").isEqualTo("bob");

        // Verify WireMock received a POST containing this token.
    }

    @Test
    void inactiveBearerIsRejected() {
        client.get()
            .uri("/api/profile")
            .headers(h -> h.setBearerAuth("opaque-reactive-revoked"))
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

The Reactive test section illustrates the request and assertions; to run standalone, add the WireMock fixture and dynamic properties as in section 4, and use a WebFlux application containing both `ReactiveOpaqueSecurity` and `ReactiveProfileController`. In projects that have both MVC and WebFlux dependencies, `spring.main.web-application-type=reactive` prevents accidentally running the test on the Servlet stack.

When you only want to test the Bearer → Reactive introspector path without standing up an HTTP server, you can use a test bean:

~~~java
@Bean
ReactiveOpaqueTokenIntrospector reactiveIntrospector() {
    return token -> {
        if ("opaque-reactive-live".equals(token)) {
            return Mono.just(new DefaultOAuth2AuthenticatedPrincipal(
                "bob",
                Map.of("sub", "bob"),
                List.of(new SimpleGrantedAuthority("SCOPE_profile.read"))));
        }
        return Mono.error(new BadOpaqueTokenException("inactive"));
    };
}
~~~

`ReactiveOpaqueTokenIntrospector.introspect(token)` returns `Mono<OAuth2AuthenticatedPrincipal>`. You can use an `AtomicReference<String>` or a spy to verify the token value sent by `WebTestClient` to the introspector. This tests the in-application authentication path, not the HTTP request from the introspector to the IdP.

Conversely, Spring Security Test's `mockOpaqueToken()` pre-populates authentication for Reactive tests. It is useful when focusing on permissions and controller logic, but does not prove that a bearer token passed through introspection.

## 7. Essential test cases to include

| Case | How to build input | Expected outcome / evidence |
| --- | --- | --- |
| Missing bearer | GET protected endpoint without `Authorization` | `401`; 0 introspector calls |
| Active token with sufficient scope | Bearer token; IdP returns `active=true` and matching `scope` | `200`; introspection called with exact token |
| Inactive/revoked token | Bearer token; IdP returns `active=false` | `401`; introspection called |
| Active token missing scope | Authenticated bearer token lacking required authority | `403`; not confused with `401` |
| Mocked authentication | `opaqueToken()` or `mockOpaqueToken()` | Authorization test; no real introspection |
| Wrong Bearer scheme | `Authorization: Basic ...` to a Bearer-only API | Not authenticated by the opaque-token introspector |
| Malformed Bearer header | Empty header, multiple conflicting tokens | Rejected by bearer resolver; not every case reaches introspector |
| IdP returns 503 / timeout | WireMock simulates service failure | Access not granted unauthenticated; record HTTP status per policy |
| Token changes state | Same value returns `active=true` on call 1, `active=false` on call 2 | Revocation takes effect per cache/introspection policy |

In applications supporting multiple authentication methods (session, Basic, Bearer...), a request can still succeed through another method if the test does not isolate the right filter chain. Confirm that the API under test actually requires the Bearer Resource Server and does not accept an identity pre-attached by a fixture.

If writing `POST`, `PUT`, or `DELETE` tests on Servlet, account for CSRF. A `403` can come from a missing CSRF token if CSRF is enabled, and does not prove introspection failed. The examples here use `GET` to stay focused on bearer authentication and authorization.

Major application customizations such as custom authority converters, introspection caching, extra audience checks, or a multi-issuer introspector also require dedicated tests. An `active=true` response does not automatically prove a token is suitable for every API; endpoints must still enforce relevant permissions and policies.

## 8. Common mistakes when writing tests

**Asserting only HTTP `200`.** A request with `@WithMockUser` or `opaqueToken()` can also return `200`. Combine HTTP assertions with verifying that the introspector received the token or WireMock received the `POST`.

**Mocking the introspector and claiming IdP connectivity was tested.** Mockito or a recording fake only checks the interface call path; it does not verify client credentials, HTTP body, timeouts, or network responses. To verify networking, use WireMock or a controlled integration environment.

**Confusing client → API headers with API → IdP headers.** The client sends `Authorization: Bearer <token>`. During introspection, the Resource Server may send HTTP Basic with its client ID/secret to the IdP and the token in the form body. These two authentications serve different purposes.

**Calling a real IdP in every unit/integration test.** That introduces dependencies on live tokens, networking, rate limits, and external data. Use test opaque tokens and a local introspection server for deterministic results; reserve real IdP testing for a separately managed integration environment.

**Confusing `active=false` with missing scope.** `active=false` is an authentication failure, typically returning `401`. `active=true` without `SCOPE_admin` is an authorization failure, typically returning `403`.

**Assuming all tokens are JWTs.** Opaque-token mode uses introspection and does not require a token with three dot-separated segments. Do not use `jwt()` to prove an opaque string went through the introspector.

**Ignoring caching and revocation behavior.** A custom introspector or gateway may cache results. When testing revocation, define the TTL and when the cache refreshes; do not assume every system queries the IdP on every request.

**Forgetting to test infrastructure errors.** If the IdP returns errors or times out, the Resource Server must block unauthenticated requests. The observed HTTP status code may vary by exception handler configuration; document expectations before locking down assertions.

## 9. Practice

1. Use WireMock to return `active=true` with `sub=alice` and `scope=profile.read` for token `opaque-live-001`. Send the Bearer header with MockMvc, assert `200`, and verify the exact token value in the introspection POST.
2. Use `opaque-revoked-001` receiving `active=false`. Assert `401` and verify introspection was called exactly once.
3. Use a valid token that only has `profile.read` scope to call `/api/admin` requiring `SCOPE_admin`. Assert `403` and explain the difference from the inactive-token case.
4. Write a test with `opaqueToken()` having the same `sub` and scope, then assert WireMock received **0 requests**. State what this test verifies and what it does not.
5. Replace the introspection server with `RecordingIntrospector` to verify the exact Bearer string reached the interface. Compare with the WireMock test when you also need to verify HTTP Basic and the form body.
6. With WebFlux, send a header via `WebTestClient`, using `ReactiveOpaqueTokenIntrospector` or WireMock to prove the token was introspected. Then try `mockOpaqueToken()` and note the difference.
7. Configure WireMock to switch a token from `active=true` to `active=false` between two requests. Observe behavior without caching and with introspection caching.
8. Have WireMock return HTTP 503 or malformed body. Verify the application denies access when unauthenticated, while recording the project's status/error contract.

Learners complete this lesson when they can independently demonstrate the chain **HTTP Bearer header → security filter → introspector → active/authorities result → access decision**. `opaqueToken()` and `mockOpaqueToken()` remain suitable for authorization testing, while a Bearer request routed through the introspector tests the token authentication path.

### References

- [Spring Security — Servlet Resource Server: Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — MockMvc Testing Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html)
- [Spring Security — Reactive Resource Server: Opaque Token](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html)
- [WireMock — Request Matching](https://wiremock.org/docs/request-matching/)
