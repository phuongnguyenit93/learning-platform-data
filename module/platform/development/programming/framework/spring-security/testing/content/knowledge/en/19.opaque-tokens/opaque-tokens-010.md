# Do Not Infer Real Introspection Works From a Mocked Principal

In a Spring Security OAuth2 Resource Server application, an opaque access token is typically validated by calling the Authorization Server's **OAuth 2.0 Token Introspection Endpoint**. However, when writing tests with `MockMvc`, you can attach a mocked `BearerTokenAuthentication` or `OAuth2AuthenticatedPrincipal` directly to the request. In that setup, an endpoint returning `200 OK` only proves **the application accepts the staged authentication**; it does not prove that an introspection call happened or that the token is actually still active.

This lesson belongs to the **SPRING_SECURITY_TESTING** module, focusing on verifying authentication, authorization, and HTTP protection on Servlet and Reactive applications using `spring-security-test`. The main topic is how to clearly distinguish three opaque-token testing levels: the `opaqueToken()` helper, mocking `OpaqueTokenIntrospector`, and **real HTTP introspection to a test server**. Only conclude that the issuing system confirmed a token when you have evidence at the exact boundary being tested.

## 1. How do opaque tokens and introspection work?

An opaque token is a string from which the Resource Server cannot infer trusted values simply by parsing its format. For example:

```http
GET /api/reports/current HTTP/1.1
Authorization: Bearer tkn_Q7p8k2...
```

With **opaque token** configuration, Spring Security processes the request in order:

1. `BearerTokenAuthenticationFilter` reads the Bearer token from the request.
2. `OpaqueTokenAuthenticationProvider` passes the token string to `OpaqueTokenIntrospector.introspect(rawToken)`.
3. The introspector makes a real HTTP call to the configured introspection endpoint, using the Resource Server's client credentials.
4. The Authorization Server returns a result containing `active` and fields such as `sub`, `scope`, `client_id`, and `exp`.
5. If valid, Spring Security creates a `BearerTokenAuthentication` carrying the `OAuth2AuthenticatedPrincipal` and authorities. When the required scope is missing, HTTP authorization denies access with `403 Forbidden`.

A typical introspection call per RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-credentials>
Content-Type: application/x-www-form-urlencoded

token=tkn_Q7p8k2...
```

The response might be:

```json
{
  "active": true,
  "sub": "alice",
  "scope": "reports.read",
  "client_id": "reporting-web",
  "exp": 1795600000
}
```

When the token is revoked, expired, or invalid, the introspection response is typically:

```json
{
  "active": false
}
```

In the default flow, `scope=reports.read` is converted into the `SCOPE_reports.read` authority. Controllers can accept `BearerTokenAuthentication` directly and access `getTokenAttributes().get("sub")`.

**The key point:** `OAuth2AuthenticatedPrincipal` is a **result object holding identity and attributes**. Tests can construct this object by hand. The mere presence of a principal in `SecurityContext` does not prove the request went through steps 2–4.

```mermaid
flowchart TD
    A["Test calls MockMvc endpoint"] --> B{"How is Authentication created?"}
    B -->|"with(opaqueToken())"| C["Directly creates BearerTokenAuthentication"]
    C --> H["SecurityContext and authority check"]
    B -->|"Header Authorization: Bearer"| D["BearerTokenAuthenticationFilter"]
    D --> E["OpaqueTokenAuthenticationProvider"]
    E --> F["OpaqueTokenIntrospector"]
    F --> G{"Which introspector?"}
    G -->|"Mockito mock"| M["Returns test-stubbed principal/exception"]
    G -->|"Real HTTP implementation"| N["POST /oauth2/introspect"]
    M --> H
    N -->|"active: true"| H
    N -->|"active: false"| Z["401 Unauthorized"]
    H --> I{"Has SCOPE_reports.read?"}
    I -->|"Yes"| J["200 OK"]
    I -->|"No"| K["403 Forbidden"]
```

## 2. Three levels of opaque token testing

| Level | What the test does | Passes through Bearer filter | Calls introspector | Sends HTTP introspection |
| --- | --- | :---: | :---: | :---: |
| 1. `with(opaqueToken())` | Attaches a mocked principal and authorities directly to the request | Not via token-verification path | No | No |
| 2. Mock `OpaqueTokenIntrospector` | Sends a real Bearer header to the app, mocks `introspect` | Yes | Yes, but mocked | No |
| 3. HTTP introspector + local fake server | Sends a Bearer header and uses a real introspector connecting to a stub endpoint | Yes | Yes | Yes |
| 4. Test Authorization Server integration | Uses tokens issued/revoked by a test server | Yes | Yes | Yes, against issuer |

Level 1 is good for **authorization** and principal-consumption logic. Level 2 is good for the Bearer flow, exception mapping, and verifying `introspect(rawToken)` is called properly. Level 3 verifies the HTTP contract, HTTP Basic client credentials, form body, and `active` handling. Only Level 4 verifies **token status according to a real issuing system**.

To read a test accurately, ask: *Where does the principal data come from? Is there evidence that `introspect` ran? Is there evidence that the HTTP endpoint received the request?*

## 3. Sample Servlet application used throughout the lesson

Examples use Java 17+, Spring Boot, Spring MVC, Spring Security OAuth2 Resource Server, JUnit 5, and `spring-security-test`. Java snippets omit `package`/`import` statements to focus on behavior; use the corresponding imports for your project's library versions.

Core Gradle dependencies:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-resource-server'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

Controller returning a result only when the Resource Server has a `BearerTokenAuthentication` and the caller is permitted:

```java
@RestController
@RequestMapping("/api/reports")
class ReportController {

    @GetMapping("/current")
    Map<String, String> current(BearerTokenAuthentication authentication) {
        String subject =
            (String) authentication.getTokenAttributes().get("sub");

        return Map.of(
            "subject", subject,
            "result", "report-visible"
        );
    }
}
```

Configuration requiring the `SCOPE_reports.read` authority:

```java
@Configuration
class ResourceServerSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/reports/current")
                    .hasAuthority("SCOPE_reports.read")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults())
            )
            .build();
    }
}
```

In a real deployment, HTTP introspection can be configured via properties:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: reporting-api
          client-secret: REPLACE_WITH_ENV_SECRET
```

Never place production secrets in source code or test docs. `client-id` and `client-secret` here are used by the **Resource Server to authenticate to the introspection endpoint**, distinct from the user's Bearer token.

In Servlet tests, `@SpringBootTest` and `@AutoConfigureMockMvc` typically load the security HTTP filters. The application context also needs a valid `OpaqueTokenIntrospector` bean; it can come from production configuration or a test `@MockitoBean` annotation. **Having the bean in the context does not mean a real introspection call takes place.**

## 4. Level 1: `opaqueToken()` creates a mocked principal

Spring Security Test provides `SecurityMockMvcRequestPostProcessors.opaqueToken()`. It initializes a `BearerTokenAuthentication` with a simple `OAuth2AuthenticatedPrincipal` and places that authentication on the test request. By default, the helper uses `sub=user` and `SCOPE_read`; we customize it for the scope under test.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OpaquePrincipalMockMvcTest {

    @Autowired MockMvc mvc;

    @MockitoBean OpaqueTokenIntrospector introspector;

    @Test
    void principalGiảCóQuyềnNhưngKhôngIntrospect() throws Exception {
        mvc.perform(get("/api/reports/current")
                .with(opaqueToken()
                    .attributes(attrs -> attrs.put("sub", "alice"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_reports.read")
                    )
                ))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"));

        verifyNoInteractions(introspector);
    }

    @Test
    void principalGiảThiếuQuyềnBị403() throws Exception {
        mvc.perform(get("/api/reports/current")
                .with(opaqueToken()
                    .attributes(attrs -> attrs.put("sub", "bob"))
                    .authorities(
                        new SimpleGrantedAuthority("SCOPE_inventory.read")
                    )
                ))
            .andExpect(status().isForbidden());

        verifyNoInteractions(introspector);
    }
}
```

`@MockitoBean` belongs to Spring Framework 6.2+; on older Spring Boot versions, use the matching `@MockBean`. Here the mock exists only so the application has an introspector bean to start the Resource Server. We do not stub `introspect` because the helper builds the authentication **before the Resource Server needs to read a token**.

Observation: both the `200` and `403` tests validate the policy, yet `verifyNoInteractions(introspector)` proves **no introspection occurred**.

You can also supply a principal constructed entirely by the test:

```java
OAuth2AuthenticatedPrincipal fake =
    new DefaultOAuth2AuthenticatedPrincipal(
        "alice",
        Map.of("sub", "alice", "tenant_id", "tenant-a"),
        AuthorityUtils.createAuthorityList("SCOPE_reports.read")
    );

mvc.perform(get("/api/reports/current")
        .with(opaqueToken().principal(fake)))
    .andExpect(status().isOk());
```

Even if the test adds `attrs.put("active", true)`, that merely puts an entry into a fake map—**it is not an RFC 7662 introspection response**. Even a real revoked token string has no effect on tests using this helper.

### `@WithMockUser` and manually built principals also do not prove introspection

`@WithMockUser` typically creates a `UsernamePasswordAuthenticationToken`, different from an opaque-token Resource Server's `BearerTokenAuthentication`. A `@WithMockUser(authorities = "SCOPE_reports.read")` test can verify authorization at another endpoint, but does not verify Bearer tokens or introspection. With a controller requiring `BearerTokenAuthentication` like the example, `@WithMockUser` can even produce an incompatible principal type.

`@WithSecurityContext`, `.with(authentication(...))`, or directly manipulating `SecurityContextHolder` carries the same meaning: supplying a mocked authentication. To conclude that a token was validated, a different test level is required.

## 5. Level 2: mocking `OpaqueTokenIntrospector` while traversing the Bearer filter

Unlike Level 1, the test now sends a **real Bearer header** to the application. `BearerTokenAuthenticationFilter` extracts the raw token and calls the provider. Mockito returns an `OAuth2AuthenticatedPrincipal` for a specific token or throws an exception.

```java
@SpringBootTest
@AutoConfigureMockMvc
class MockedIntrospectorMvcTest {

    @Autowired MockMvc mvc;

    @MockitoBean OpaqueTokenIntrospector introspector;

    private static OAuth2AuthenticatedPrincipal fakePrincipal(
            String sub, String authority) {
        return new DefaultOAuth2AuthenticatedPrincipal(
            sub,
            Map.of("sub", sub),
            AuthorityUtils.createAuthorityList(authority)
        );
    }

    @Test
    void headerBearerGọiĐúngIntrospectorMock() throws Exception {
        when(introspector.introspect("opaque-active"))
            .thenReturn(fakePrincipal("alice", "SCOPE_reports.read"));

        mvc.perform(get("/api/reports/current")
                .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-active"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"));

        verify(introspector).introspect("opaque-active");
    }

    @Test
    void tokenĐãGiảLậpXácThựcNhưngThiếuScope() throws Exception {
        when(introspector.introspect("opaque-limited"))
            .thenReturn(fakePrincipal("bob", "SCOPE_inventory.read"));

        mvc.perform(get("/api/reports/current")
                .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-limited"))
            .andExpect(status().isForbidden());

        verify(introspector).introspect("opaque-limited");
    }

    @Test
    void tokenBịTừChốiTrả401() throws Exception {
        when(introspector.introspect("opaque-revoked"))
            .thenThrow(new BadOpaqueTokenException("Token inactive"));

        mvc.perform(get("/api/reports/current")
                .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-revoked"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, containsString("Bearer")
            ));

        verify(introspector).introspect("opaque-revoked");
    }
}
```

In this example, `BadOpaqueTokenException` simulates a token deemed invalid. **Do not equate token errors with infrastructure errors**: timeouts, DNS failures, HTTP 5xx, or wrong introspection credentials may be reported as service errors, not necessarily `401`.

Level 2 verifies that the filter extracts `opaque-active` properly and the application translates the authentication outcome into `200`/`403`/`401` per the fixture. However, **no HTTP POST goes to the Authorization Server**, because `when(...).thenReturn(...)` intercepts right at the introspector interface.

Specifically, `fakePrincipal` assigns `SCOPE_reports.read` directly; it does not prove that the HTTP introspector implementation can convert a `"scope":"reports.read"` response into that authority. To verify real mapping, keep the real introspector implementation or unit-test the authority-mapping logic separately.

## 6. Level 3: real introspector making HTTP calls to a test server

To obtain evidence of HTTP introspection, the test must use the **real `OpaqueTokenIntrospector` implementation**, replacing only the external Authorization Server endpoint with a test HTTP server such as WireMock.

The test can then observe the full journey:

- The `Authorization: Bearer opaque-active` header is received by the Resource Server.
- The introspector issues an HTTP `POST` to the configured path.
- The HTTP request contains form field `token=opaque-active` and the right Basic client credentials.
- JSON `active: true`, `scope: reports.read` produces an authorized authentication.
- JSON `active: false` is rejected without Mockito throwing an exception.

### 6.1. Example with WireMock 3

Add WireMock to `testImplementation` dependencies matching your library version. Do not register `@MockitoBean OpaqueTokenIntrospector` in this test: that is essential for executing the real introspector.

The example below assumes the Resource Server uses **Spring Boot auto-configuration from `spring.security.oauth2.resourceserver.opaquetoken.*`**, without overriding the introspector via a custom bean/DSL.

```java
@SpringBootTest
@AutoConfigureMockMvc
class HttpIntrospectionContractTest {

    private static final WireMockServer idp =
        new WireMockServer(WireMockConfiguration.options().dynamicPort());

    static {
        idp.start();
    }

    @Autowired MockMvc mvc;

    @DynamicPropertySource
    static void config(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> idp.baseUrl() + "/oauth2/introspect"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "client-test"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "test-only-secret"
        );
    }

    @BeforeEach
    void reset() {
        idp.resetAll();
    }

    @AfterAll
    static void stop() {
        idp.stop();
    }

    @Test
    void activeTokenĐượcIntrospectQuaHttp() throws Exception {
        idp.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withBasicAuth("client-test", "test-only-secret")
            .withRequestBody(containing("token=opaque-active"))
            .willReturn(okJson("""
                {
                  "active": true,
                  "sub": "alice",
                  "scope": "reports.read"
                }
                """))
        );

        mvc.perform(get("/api/reports/current")
                .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-active"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"));

        idp.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=opaque-active")));
    }

    @Test
    void inactiveTokenĐượcServerThôngBáoTrả401() throws Exception {
        idp.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withBasicAuth("client-test", "test-only-secret")
            .withRequestBody(containing("token=opaque-revoked"))
            .willReturn(okJson("""
                {"active": false}
                """))
        );

        mvc.perform(get("/api/reports/current")
                .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-revoked"))
            .andExpect(status().isUnauthorized());

        idp.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=opaque-revoked")));
    }

    @Test
    void activeNhưngThiếuScopeTrả403() throws Exception {
        idp.stubFor(post(urlEqualTo("/oauth2/introspect"))
            .withBasicAuth("client-test", "test-only-secret")
            .withRequestBody(containing("token=opaque-limited"))
            .willReturn(okJson("""
                {
                  "active": true,
                  "sub": "bob",
                  "scope": "inventory.read"
                }
                """))
        );

        mvc.perform(get("/api/reports/current")
                .header(HttpHeaders.AUTHORIZATION, "Bearer opaque-limited"))
            .andExpect(status().isForbidden());

        idp.verify(1, postRequestedFor(urlEqualTo("/oauth2/introspect"))
            .withRequestBody(containing("token=opaque-limited")));
    }
}
```

WireMock static imports like `post`, `postRequestedFor`, `urlEqualTo`, `containing`, and `okJson` live in `com.github.tomakehurst.wiremock.client.WireMock`. `WireMockServer` and `WireMockConfiguration` live under `com.github.tomakehurst.wiremock`. Spring/JUnit/MockMvc imports are omitted. Depending on your WireMock version, the stubbing API may vary slightly, so match the chosen dependency.

A stub with `withBasicAuth(...)` forces the Resource Server to send the right credentials. `idp.verify(...)` confirms the server actually received an HTTP POST containing the raw token. Combining these two is far stronger than `andExpect(status().isOk())` alone.

If the production application already defines a `@Bean OpaqueTokenIntrospector` or `oauth2.opaqueToken().introspector(custom)`, test properties may not replace that implementation. Ensure the bean/filter chain actually uses the local URL before claiming you tested HTTP introspection.

**Important limitation:** WireMock genuinely receives HTTP requests, yet it is a **simulated server**. This test proves the HTTP exchange protocol and the Resource Server's reaction to JSON; it does not prove that `opaque-active` was issued by a production Authorization Server.

### 6.2. Observing request, response, and authenticated state together

There are at least three complementary assertion layers:

| Assertion | What does it prove? |
| --- | --- |
| `status().isOk()` / `isUnauthorized()` / `isForbidden()` | The system responds according to the scenario |
| `jsonPath("$.subject")` | The principal/attributes actually reached the controller |
| `idp.verify(postRequestedFor(...))` | HTTP introspection left the Resource Server and reached the test server |
| Stub requiring `withBasicAuth(...)` | The introspection call's client credentials match |
| Stub with `active:false` | The implementation handles an "inactive" response from the HTTP endpoint |

For tokens containing characters requiring URL encoding, do not rely solely on `containing("token=")` while ignoring the value. Inspect the decoded form parameter. If the system caches introspection, HTTP call counts may differ from request counts; design fixtures and assertions around the cache policy rather than assuming every request triggers a POST.

### 6.3. Error branches worth expanding

| Case | Outcome to verify |
| --- | --- |
| `active: true`, has `reports.read` | Allowed `200` |
| `active: true`, only has `inventory.read` | Authenticated but missing permission, `403` |
| `active: false` | Invalid token, typically `401` |
| Introspection endpoint returns 401 due to wrong client credentials | Introspection client auth failure; do not automatically treat as inactive token |
| Endpoint timeout / HTTP 5xx | Authentication service failure; HTTP mapping depends on application configuration |
| JSON response missing `active` or wrong type | Introspector must handle invalid payloads safely |
| Custom scopes from issuing system | Test the actual converter/wrapper producing authorities |
| Endpoint uses caching | Check call count/TTL; note revoked tokens may not reflect immediately |

Do not use generic Mockito exceptions as proof of HTTP 5xx behavior or real client timeouts. To test timeouts or wire errors, reproduce that behavior on the server stub and test the running implementation.

## 7. What is needed to prove introspection against a real Authorization Server?

A staging or test Authorization Server allows verifying token issuance/revocation and introspection end-to-end. Scenario:

1. Register a test resource-server client with the real introspection endpoint, access permissions, and dedicated client credentials.
2. Obtain an opaque access token using a real OAuth2 flow suitable for the test environment.
3. Send that token via HTTP `Authorization: Bearer <raw-token>`, without attaching the `opaqueToken()` helper.
4. Observe that the Resource Server queries the configured endpoint and receives `active:true`; test policies against the returned scopes.
5. Revoke the token at the Authorization Server, resend the request, and verify `active:false` / matching authentication failure; account for caching and TTL.
6. Redact/strip tokens and client secrets from logs, test reports, and CI artifacts.

Results from staging are evidence of **integration with the issuer configured in staging**. They do not automatically cover production if production uses different endpoints, credentials, token policies, or caching.

## 8. Misinterpretations to avoid

### 8.1. Naming a helper test "token is valid"

```java
@Test
void tokenIsValid() throws Exception {
    mvc.perform(get("/api/reports/current")
            .with(opaqueToken()
                .authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))))
        .andExpect(status().isOk());
}
```

The test only proves the helper builds an authorized authentication. A more accurate name is `simulatedPrincipalWithRequiredScopeIsAllowed`. No raw token exists, and no `active` status was verified.

### 8.2. Adding `active=true` to a mocked principal

```java
mvc.perform(get("/api/reports/current")
        .with(opaqueToken()
            .attributes(attrs -> {
                attrs.put("sub", "alice");
                attrs.put("active", true);
            })
            .authorities(new SimpleGrantedAuthority("SCOPE_reports.read"))
        ))
    .andExpect(status().isOk());
```

The `active=true` entry is just part of a map set by the test, not a server-verified RFC 7662 response. `OpaqueTokenIntrospector` was never called.

### 8.3. Mixing `opaqueToken()` with an `Authorization` header

If a request has both `.with(opaqueToken())` and `Authorization: Bearer garbage`, the flow depends on filter order and how the test security context is applied. Avoid drawing conclusions from such an ambiguous setup. Use one of two clear approaches:

- Policy testing: `.with(opaqueToken())`, **no** Bearer header.
- Token-processing testing: send a Bearer header, configure a mock or real HTTP introspector, **no** helper.

### 8.4. Disabling filters in a security test

`@AutoConfigureMockMvc(addFilters = false)` or plain `standaloneSetup(controller)` can let controller tests run without traversing the Resource Server filter chain. When testing introspection or `401/403` at the HTTP boundary, keep Spring Security filters enabled. When building `MockMvc` manually from the application context:

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

### 8.5. Confusing `@WithMockUser`, JWT, and OIDC login

`@WithMockUser` primarily creates a `UsernamePasswordAuthenticationToken`. `jwt()` creates a mocked `JwtAuthenticationToken` for JWT Resource Servers; `opaqueToken()` creates a mocked `BearerTokenAuthentication` for opaque Resource Servers. `oauth2Login()` and `oidcLogin()` are for OAuth2/OIDC Client login. None of these helpers verify that HTTP introspection reached the Authorization Server.

When a Resource Server is configured for opaque introspection, the token string format does not dictate verification: even a JWT-looking string can be sent to the introspection endpoint. When configured with a JWT decoder instead, that is a separate verification mechanism requiring separate tests.

### 8.6. Skipping real claim mapping, permissions, and caching

When mocking an `OAuth2AuthenticatedPrincipal` that already has `SCOPE_reports.read`, the test does not verify how scopes from the JSON response are mapped. If the system uses `roles`, `tenant_id`, or a custom introspector wrapper, test the real bean at the appropriate level. With introspection caching, a revoked token may go undetected until cache expiry; tests should define the expected policy.

## 9. Extending to Reactive / `WebTestClient`

In WebFlux, the corresponding helper is `SecurityMockServerConfigurers`'s `mockOpaqueToken()`, and the introspection bean is `ReactiveOpaqueTokenIntrospector` (distinct from Servlet's `OpaqueTokenIntrospector`).

```java
webTestClient
    .mutateWith(mockOpaqueToken()
        .attributes(attrs -> attrs.put("sub", "alice"))
        .authorities(new SimpleGrantedAuthority("SCOPE_reports.read")))
    .get()
    .uri("/api/reports/current")
    .exchange()
    .expectStatus().isOk();
```

This example is **in a WebFlux application with a `SecurityWebFilterChain` and a `WebTestClient` configured with `springSecurity()`**. `mockOpaqueToken()` builds an authentication in the reactive security context; it **does not** call real introspection.

To test the Reactive Bearer path, send an `Authorization: Bearer ...` header via `WebTestClient`, use a mock `ReactiveOpaqueTokenIntrospector` or real HTTP implementation, and verify the exact call/HTTP request just as in Servlet.

## 10. Practice exercise and evaluation checklist

Practice with the same `/api/reports/current` endpoint across all three levels:

1. Run tests with `opaqueToken()`: `alice` with `SCOPE_reports.read` receives `200`, `bob` lacking permission receives `403`. `verifyNoInteractions(introspector)` must PASS.
2. Switch to sending a Bearer header and mocking `OpaqueTokenIntrospector`: `verify(introspector).introspect(rawToken)` must PASS. Try returning principals with right/wrong scopes and throwing `BadOpaqueTokenException`.
3. Remove the mock; configure the real HTTP introspector with WireMock. Stub `active:true` and `active:false`, check `200/401`, and use `idp.verify(...)` to prove a real HTTP POST reached the stub server.
4. Test an `active:true` token with the wrong scope; confirm `403` differs from `401` for a rejected token.
5. Try HTTP 5xx, timeouts, and custom authority mapping to understand remaining test boundaries.

| What is verified | `opaqueToken()` | Mock introspector | HTTP introspector + WireMock |
| --- | :---: | :---: | :---: |
| Controller reads principal | Yes | Yes | Yes |
| Authority-based authorization | Yes | Yes | Yes |
| Bearer header is processed | No | Yes | Yes |
| `introspect(rawToken)` is actually called | No | Yes, mocked | Yes, real implementation |
| HTTP POST to introspection endpoint | No | No | Yes |
| JSON `active:false` is handled | No | Error simulated only | Yes |
| Introspection client credentials/body | No | No | Yes |
| Token issued or revoked by real Authorization Server | No | No | No; needs dedicated integration test |

**Completion criteria:** Tests using a mocked principal only prove behavior *after authentication already exists*. Tests using a mocked introspector prove Spring Security invokes the right interface and handles stubbed results. Only tests using a real HTTP introspector + WireMock provide evidence of protocol-level introspection calls. Answering "Has the real Authorization Server recognized or revoked this token?" requires an integration test against the issuing system.

## References

- [Spring Security — Testing OAuth 2.0 (Servlet)](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, attributes, authorities, and mocked principals in `MockMvc`.
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, `BearerTokenAuthentication`, `active`, scopes, configuration.
- [Spring Security — Reactive Testing OAuth 2.0](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockOpaqueToken()` with `WebTestClient`.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection endpoint requests and `active` responses.
