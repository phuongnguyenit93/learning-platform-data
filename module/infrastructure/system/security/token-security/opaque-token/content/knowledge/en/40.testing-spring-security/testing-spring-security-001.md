# MockMvc with Bearer Tokens

## 1. Problem: green tests while the API still accepts invalid tokens

A Spring Boot Resource Server (RS) exposes:

```http
GET /api/documents/42 HTTP/1.1
Authorization: Bearer opq_SYNTHETIC_ACCESS_TOKEN
```

The API uses Spring Security to verify an **opaque access token** through **Authorization Server (AS)** introspection (RFC 7662), converts the scopes granted by the AS into Spring Security authorities, and then checks permissions on the endpoint and each data object. A unit test that only calls the controller directly:

```java
DocumentDto result = controller.readDocument("42");
assertNotNull(result);
```

proves nothing about `Authorization`, `BearerTokenAuthenticationFilter`, `OpaqueTokenIntrospector`, HTTP 401/403, audience/scope, or the ability to reject revoked tokens.

A second test using:

```java
mockMvc.perform(get("/api/documents/42")
        .with(opaqueToken()))
    .andExpect(status().isOk());
```

is an improvement because it goes through MockMvc and has a security context, but **`opaqueToken()` is a test post-processor that creates a mock authentication**, **not proof that the real RS called AS introspection**. If in reality `introspection-uri` is misconfigured, RS credentials are invalid, or the code skips checking `active=false`, a test using `opaqueToken()` can still pass.

**The two test types complement each other:**

1. **Mock authentication/authorization tests:** use Spring Security Test `opaqueToken()` to simulate a verified principal, checking scopes, tenants, authorities, controllers, method security, and object ACLs.
2. **Bearer pipeline/integration tests:** send a **raw synthetic `Authorization: Bearer T`** with the full Spring Security filter chain and a mocked or HTTP-mocked introspector to test token parsing, introspection integration, `active=false`, `401 invalid_token`, `403 insufficient_scope`, caching, timeout, and revocation.

This lesson belongs to the **Testing Spring Security** chapter, **MockMvc with bearer tokens** topic, **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module. Scope: the OAuth 2.0 opaque access token mechanism, distinguishing it from JWT, how the Resource Server verifies validity via introspection and manages scope, audience, expiration, revocation, caching, and fault tolerance.

> **Key message:** A `with(opaqueToken())` test proves the **authorization path when a mocked principal is already present**; a raw `Authorization: Bearer` test with a mocked introspector/AS proves the **Bearer authentication path**. One type must not be used to replace the other.

## 2. Learning objectives

After this lesson, the learner can:

1. Explain how MockMvc simulates Servlet requests/responses and where its limits lie.
2. Distinguish between `spring-security-test` `opaqueToken()`, `jwt()`, `user()`, and a raw Bearer header.
3. Configure `@SpringBootTest` + `@AutoConfigureMockMvc` with security filters.
4. Configure a `@WebMvcTest` controller slice along with the required security configuration.
5. Use `SecurityMockMvcRequestPostProcessors.opaqueToken()` to simulate scope authorities and introspection attributes.
6. Use `@MockitoBean` or `@MockBean` according to the dependency version line to mock `OpaqueTokenIntrospector`.
7. Send a raw Bearer token through `BearerTokenAuthenticationFilter` and assert that the introspector is called.
8. Verify AS `active=true`/`active=false` per RFC 7662 and Bearer errors per RFC 6750.
9. Assert status, `WWW-Authenticate`, response JSON, principal, AS call count, and **no side effects** when denied.
10. Test scope/audience/issuer/tenant/object permissions independently.
11. Test `@PreAuthorize` with `@EnableMethodSecurity` and avoid proxy/self-invocation bypasses.
12. Simulate expiration, revocation, cache TTL, stale-write races, AS timeouts, and 429/5xx.
13. Not use `MockMvc` or `opaqueToken()` to claim TLS, CORS proxies, or HTTP wire format outside the test scope have been tested.
14. Use synthetic test fixtures without exposing raw production tokens/Client secrets.
15. Build a regression test matrix and a CI strategy that verifies both correctness and security.

**Technical scope:** Java 17+, Spring Boot 3.x and Spring Security 6.x, Servlet/MVC. Test code needs to be adjusted to the exact dependency version, especially `@MockitoBean` (Spring Framework 6.2+, typically in Spring Boot 3.4+) versus `@MockBean` (older Spring Boot lines). Spring WebFlux uses `WebTestClient` and reactive security test processors, and **does not** use MockMvc verbatim.

## 3. Four important components of a real request

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant F as BearerTokenAuthenticationFilter
    participant P as OpaqueTokenAuthenticationProvider
    participant I as OpaqueTokenIntrospector
    participant AS as Authorization Server
    participant A as Authorization / Controller

    C->>F: GET /api/documents/42, Authorization Bearer T
    F->>F: Resolve Bearer credential
    F->>P: Authenticate bearer token
    P->>I: introspect(T)
    I->>AS: HTTPS POST /introspect, token=T
    AS-->>I: active=true, scope, aud, exp, metadata
    I-->>P: Verified OAuth2AuthenticatedPrincipal
    P-->>F: Authenticated principal and authorities
    F->>A: Scope/tenant/object authorization checks
    A-->>C: 200 or 403/404 if policy denied
```

This minimal flow is for an opaque bearer Resource Server. In a real implementation, there are also `FilterChainProxy`, resolver, authentication manager, security context, CSRF/CORS, exception handlers, tracing, cache, and many other filters.

### 3.1. Does MockMvc run the entire Spring Security filter chain?

**Yes, if integrated properly.** In Spring Boot, `@AutoConfigureMockMvc` normally registers the filter chain, unless `addFilters=false` has been configured or a `standaloneSetup` without Spring Security was built manually. With manual MockMvc, `MockMvcBuilders.webAppContextSetup(context).apply(springSecurity()).build()` is typically required.

### 3.2. Which part does `opaqueToken()` replace?

The test post-processor creates an authenticated principal and SecurityContext for the request. It **does not itself perform** an HTTPS introspection call, does not check AS Client credentials, does not exercise the token store/AS revocation, and does not test `BearerTokenResolver` extracting the raw token header.

### 3.3. Which part does the raw Bearer header replace?

Sending a `.header(HttpHeaders.AUTHORIZATION, "Bearer " + T)` request makes the filter read the credential like an HTTP request. If the test context uses a mock `OpaqueTokenIntrospector`, it tests the **filter/provider→introspector contract** but still **does not** test wire-level AS HTTP requests/TLS. Only if the test uses an HTTP fake AS server does it test both client transport and JSON parsing.

### 3.4. Multiple testing levels do not mean the more tests the better

Choose tests by risk and cost: many fast authorization tests with `opaqueToken()`, a mandatory set of raw-header integration tests, plus a number of E2E tests with an AS test instance/revocation/caching.

## 4. Test levels matrix: what is and is not proven?

| Test approach | Authorization filter/controller | Bearer header parser | Introspector invoked | HTTP to AS | Real revoke/expiry |
|---|---|---|---|---|---|
| Call controller method directly | Not by default | No | No | No | No |
| MockMvc + `with(opaqueToken())` | Possibly, when filter config is right | **No** | **No** | **No** | Simulated outcomes only |
| MockMvc raw header + mocked `OpaqueTokenIntrospector` | Yes | **Yes** | **Yes** | **No** | Via mock scenarios |
| MockMvc raw header + fake AS HTTP endpoint | Yes | Yes | Yes | **Yes** (local wire HTTP) | Via fake AS state |
| E2E HTTP server + AS staging/test | Yes, on deployed stack | Yes | Yes | Yes, possibly real TLS | When AS/test harness supports |
| Unit test cache/validator and fake clock | Per invoked layer | Not by default | Not by default | No | Tests TTL/races per model |

**Do not turn “200 when mocking principal” into “Bearer validation is production-grade”.**

## 5. From OAuth scope to Spring Security authority

Illustrative introspection response:

```json
{
  "active": true,
  "scope": "documents:read documents:write",
  "sub": "user-42",
  "client_id": "web-portal",
  "aud": "https://documents-api.example.com",
  "exp": 1893456000
}
```

Spring Security Resource Server usually maps scopes from introspection into authorities with the `SCOPE_` prefix:

```text
"documents:read"  -> SimpleGrantedAuthority("SCOPE_documents:read")
"documents:write" -> SimpleGrantedAuthority("SCOPE_documents:write")
```

However, actual mapping can be customized; tests must **assert the exact authority** used by the implementation. `ROLE_ADMIN` is different from `SCOPE_documents:write`.

### 5.1. Do not look only at the `scope` attribute in a fake principal

A test might set `attributes.put("scope","documents:write")` while authorities remain `SCOPE_read` or other fixed authorities. If authorization uses `hasAuthority`, a metadata string alone does not guarantee testing permissions as intended.

### 5.2. Scope does not replace object authorization

A user with `SCOPE_documents:read` must also be allowed to read document 42: tenant, ownership, and domain policies can deny. Test the two layers separately to avoid false confidence.

### 5.3. Audience is a validation condition for the RS

A token active at the AS but with `aud=billing-api` must not be used at the Documents API. `opaqueToken()` does not automatically check audience; if a test directly assigns an authenticated principal, that test **cannot prove the aud validator runs**.

## 6. Protected API example for exercises

Suppose a service supports:

| Route | Method | Required scope | Additional policy |
|---|---|---|---|
| `/api/documents/{id}` | GET | `documents:read` | Tenant + document ACL. |
| `/api/documents` | POST | `documents:write` | Membership + create policy. |
| `/api/documents/{id}` | DELETE | `documents:delete` | Authorized owner/admin. |
| `/api/admin/keys` | POST | `admin:rotate` | Fresh verification + elevated approval. |
| `/health` | GET | Public by architecture. | Do not expose protected APIs. |

### 6.1. Safe by default

Undefined route/method → deny. Do not use `anyRequest().authenticated()` as a fallback if write endpoints have not had their scopes evaluated.

### 6.2. Test policies must reflect business invariants

A GET reading an Alpha document where the real ID belongs to Beta must be denied, even if the path/opaque token “looks right”. Denied POST/DELETE must not write to the DB or emit messages.

## 7. Maven/Gradle dependencies configuration for MockMvc

Gradle Kotlin DSL example (versions managed by the Spring Boot BOM):

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

### 7.1. Notes for Spring Boot 3.x

- Spring Boot 3.x uses Java 17+.
- `spring-security-test` must match the main Spring Security version.
- `spring-boot-starter-test` provides JUnit Jupiter, AssertJ, Mockito, and Spring Test per the BOM.
- To test AS HTTP wire, WireMock or OkHttp MockWebServer can be added to **testImplementation** with an appropriate version; these two libraries are not automatically included in every Starter.
- With Spring Boot 3.4+ / Spring Framework 6.2+, `@MockitoBean` is preferred for mocking beans; older Boot versions may use `@MockBean`. **Do not put both on the same field.**

### 7.2. Example imports for `opaqueToken()`

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

Each `import static` above is a valid Java line. Snippets in later sections may omit imports to focus on testing; add the appropriate imports according to the project.

## 8. Configuring Spring Boot Resource Server with opaque introspection

Example `application.yml`:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Spring Boot configures opaque token introspection, but **does not by default check tenant/object ACLs for you or create an introspection cache with TTL/revocation SLO**.

### 8.1. Secrets

RS Client credentials are used to call AS introspection. Do not commit production `client-secret`, do not print configurations to logs/CI/test results, and do not use the production AS in unit tests.

### 8.2. Test config and mock AS

Raw-header tests have two options:

1. Replace `OpaqueTokenIntrospector` with a Mockito bean, returning an `OAuth2AuthenticatedPrincipal` / throwing an exception based on T.
2. Use a fake HTTP AS and `@DynamicPropertySource`/test properties pointing `introspection-uri` to the fake server. This option tests **HTTP form + Client authentication + JSON parser**, at additional setup cost.

### 8.3. Issuer and audience

An opaque token does not self-expose issuer/audience via its string; the RS needs verified metadata/policy from the AS. `aud` may be a string/collection per the AS contract; if the validator requires `aud` and the AS does not return it, it must reject per policy rather than assuming it is valid.

## 9. Sample SecurityFilterChain for tests

A simple `SecurityFilterChain`:

```java
package example.docs.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            // Chỉ dùng khi API Bearer stateless không dựa cookie/session.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            ))
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/api/documents/**")
                    .hasAuthority("SCOPE_documents:read")
                .requestMatchers(HttpMethod.POST, "/api/documents")
                    .hasAuthority("SCOPE_documents:write")
                .requestMatchers(HttpMethod.DELETE, "/api/documents/**")
                    .hasAuthority("SCOPE_documents:delete")
                .requestMatchers(HttpMethod.POST, "/api/admin/keys")
                    .hasAuthority("SCOPE_admin:rotate")
                .requestMatchers(HttpMethod.GET, "/health").permitAll()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(Customizer.withDefaults())
            );
        return http.build();
    }
}
```

**Not yet production-complete:** needs endpoint/object policy, AS timeout/TLS, audience/issuer/type checks, admin fresh-only, DPoP/mTLS if applicable, CSRF for cookie auth, and request matcher validation. Subsequent tests separate authentication and authorization to uncover those gaps.

### 9.1. Configure the filter chain instead of only testing the controller

If a test slice does not import `ApiSecurityConfiguration` or fakes a different chain, a `200` test may only prove a policy that does not match production. Test bootstrap must explicitly state which chain is loaded.

### 9.2. Use `@EnableMethodSecurity` when testing `@PreAuthorize`

If business policies live in service annotations, the test context must enable real method security and invoke through the Spring proxy, without calling internal methods via `this` where proxy interception is bypassed.

## 10. Three common ways to initialize MockMvc

### 10.1. `@SpringBootTest` + `@AutoConfigureMockMvc`

```java
@SpringBootTest
@AutoConfigureMockMvc
class DocumentApiIntegrationTest {
    @Autowired MockMvc mockMvc;
}
```

Loads the application context; usually includes Spring Security filters. Suitable for raw Bearer integration tests, though startup is slower than a controller slice.

### 10.2. `@WebMvcTest` for controller slice

```java
@WebMvcTest(DocumentController.class)
@Import(ApiSecurityConfiguration.class)
class DocumentControllerSliceTest {
    @Autowired MockMvc mockMvc;
}
```

Loads the MVC slice and imported security config; requires mocking service dependencies so the controller can be instantiated. Do not assume all production filters, introspector, or method security are loaded like a full context.

### 10.3. Manual `webAppContextSetup`

```java
MockMvc mockMvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(springSecurity())
    .build();
```

Requires appropriate `org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity` static import. If `standaloneSetup` is used without adding security integration, `opaqueToken()` may create a test context while security filters do not verify tokens as in production.

### 10.4. Warning about `addFilters=false`

`@AutoConfigureMockMvc(addFilters = false)` removes registered filters and can make controller tests pass while Bearer security does not execute at all. Do not use it for authentication/authorization tests; if used for pure controller tests, explicitly state it is outside security scope.

## 11. First test: READ scope allowed with `opaqueToken()`

Use real single-line static imports in Java source:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

In a test class that already has `MockMvc`:

```java
@Test
void readDocumentWithReadScopeIsAllowed() throws Exception {
    mockMvc.perform(
            get("/api/documents/42")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_documents:read")
                ))
        )
        .andExpect(status().isOk());
}
```

**What this test can prove:** when MockMvc is integrated with the full security filter chain and the controller/service stub is ready to return data, a request with a **mock authenticated principal** having `SCOPE_documents:read` passes through the right `GET` route.

**What the test does not prove:** raw header is parsed, token exists in AS, AS HTTP 200 `active=true`, `exp` has not expired, `aud` matches, refresh/revocation, caller credential, or external TLS.

### 11.1. Controller/service can still return 404

`status().isOk()` only passes if the business layer has document 42. In a controller slice, stub the service to return properly; otherwise, the test may return 404 due to missing dataset even though authentication/authorization passed. Distinguish test fixture failures from security failures.

### 11.2. Do not let tests pass “falsely” due to `permitAll`

There must be negative tests on the same URL **without a token** and with a **token missing scope**; if all return 200, the test does not prove the security policy works.

### 11.3. Use exact authorities

`SimpleGrantedAuthority("SCOPE_documents:read")` differs from `SimpleGrantedAuthority("documents:read")` and `ROLE_documents:read`. Tests must reflect the actual authority mapper.

## 12. Testing missing scope: `403 Forbidden`

```java
@Test
void readDocumentWithoutReadScopeIsForbidden()
    throws Exception {

    mockMvc.perform(
            get("/api/documents/42")
                .with(opaqueToken().authorities(
                    new SimpleGrantedAuthority("SCOPE_documents:write")
                ))
        )
        .andExpect(status().isForbidden());
}
```

Simulates an active token that only has write, without read. The route requires `SCOPE_documents:read`, so it must deny.

### 12.1. AS introspection is not needed for this test

`opaqueToken()` already creates a mock verified principal; it tests route authorization quickly. This is a valid test **for authorization logic**, not a test of active token state.

### 12.2. Assert the controller is not invoked

If using a Mockito service bean, add `verifyNoInteractions(documentService)` when 403 comes from the security filter. If the controller is invoked and only then returns 403, unauthorized side effects could occur.

### 12.3. Role and scope are two different authority types

If a route uses `hasRole("ADMIN")` while the test passes `SCOPE_admin`, it still gets 403. Verify the right convention instead of “just adding ROLE_ADMIN” to make the test pass.

## 13. Testing missing Bearer authentication: `401 Unauthorized`

For a protected route:

```java
@Test
void readDocumentWithoutBearerIsUnauthorized()
    throws Exception {

    mockMvc.perform(get("/api/documents/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("Bearer")
        ));
}
```

With proper Bearer Resource Server configuration, HTTP 401 typically includes a Bearer challenge **without attaching `error=invalid_token` when no credentials were sent at all**, consistent with RFC 6750.

### 13.1. When the test unexpectedly returns 200

Check:

- `addFilters=false`?
- Test uses `standaloneSetup` missing the security filter?
- `/api/documents/**` matcher is wrong?
- Controller has `@WithMockUser` in the class/test context?
- Is there a global mock authentication making every request always authenticated?
- Did another filter chain select `permitAll`?

### 13.2. When the test unexpectedly returns 403

Check CSRF if this is a POST/PUT using session/browser auth, not to be confused with Bearer authentication. GET usually avoids CSRF distractions in 401 tests.

### 13.3. Challenge is a Client contract

Do not only assert 401; test `WWW-Authenticate` so the Client can distinguish an authentication challenge from an authorization deny and a generic proxy error.

## 14. Setting principal attributes from `opaqueToken()`

Business logic may read `sub`, `tenant_id`, or additional metadata from the principal:

```java
@Test
void alphaTenantPrincipalCanReadAlphaDocument()
    throws Exception {

    mockMvc.perform(
            get("/api/tenants/alpha/documents/42")
                .with(opaqueToken()
                    .attributes(attributes -> {
                        attributes.put("sub", "user-42");
                        attributes.put("tenant_id", "alpha");
                        attributes.put(
                            "aud",
                            "https://documents-api.example.com"
                        );
                    })
                    .authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_documents:read"
                        )
                    )
                )
        )
        .andExpect(status().isOk());
}
```

### 14.1. Do not confuse “setting an attribute” with “AS verification”

Data in `attributes` is **created by the test code itself**, not introspected by the AS. If the application has an audience/tenant validator in the introspector, an `opaqueToken()` test can completely bypass that validator.

### 14.2. Right tenant still requires checking object ACL

In the example, the test returns 200 only if document 42 belongs to Alpha and the principal is allowed to read it. A negative test is needed with the same principal but a document belonging to Beta or private.

### 14.3. Do not use raw user PII in fixtures

Use synthetic `user-42`, `alpha`, `doc-42`; avoid production `sub`, tenant names, access tokens, or Client secrets.

## 15. When a custom principal is needed instead of just attributes

Spring Security Test can use a custom `OAuth2AuthenticatedPrincipal`:

```java
Map<String, Object> attributes = Map.of(
    "sub", "user-42",
    "tenant_id", "alpha",
    "scope", "documents:read"
);

List<GrantedAuthority> authorities = List.of(
    new SimpleGrantedAuthority("SCOPE_documents:read")
);

OAuth2AuthenticatedPrincipal principal =
    new DefaultOAuth2AuthenticatedPrincipal(
        "user-42", attributes, authorities
    );
```

Use with `opaqueToken().principal(principal)` when the test API/library version has the corresponding overload; otherwise, use `attributes(...)`/`authorities(...)` as in section 14.

### 15.1. Principal name mapping must be tested

`authentication.getName()` is not always the `sub` claim across all custom introspectors/providers. A custom principal might use `client_id` for Client Credentials. Write assertions for both principal name and metadata.

### 15.2. M2M does not by default have a human `sub`

Test Client Credentials with a dedicated service identity. Do not fake every M2M request as `user-42` and believe production method security works.

### 15.3. Be careful with meta-authorities in tests

`@WithMockUser(roles="ADMIN")` mocks a user different from an OAuth opaque principal; it must not be used to claim a real token has an admin scope.

## 16. Minimal controller and domain service for the examples

An illustrative Java contract:

```java
package example.docs.api;

public record DocumentDto(String id, String title) {}
```

```java
package example.docs.api;

public interface DocumentService {

    DocumentDto findByIdForPrincipal(
        String id, String principalName
    );

    DocumentDto createForPrincipal(
        String title, String principalName
    );
}
```

```java
package example.docs.api;

import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/documents")
public class DocumentController {

    private final DocumentService service;

    public DocumentController(DocumentService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public DocumentDto read(
        @PathVariable String id,
        Authentication authentication
    ) {
        return service.findByIdForPrincipal(
            id, authentication.getName()
        );
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public DocumentDto create(
        @RequestBody Map<String, String> body,
        Authentication authentication
    ) {
        return service.createForPrincipal(
            body.get("title"),
            authentication.getName()
        );
    }
}
```

### 16.1. This is an illustrative controller, not complete domain authorization

`DocumentService` must enforce data access/tenant ACL in a real application. READ/WRITE scopes alone in `SecurityFilterChain` do not ensure every document belongs to the right tenant.

### 16.2. 403/404 can come from different layers

403 scope deny comes from the filter chain, 403/404 object-level comes from service policy. Test status **and** service interactions to know which layer actually blocked.

### 16.3. GET test with stubbed data

```java
when(documentService.findByIdForPrincipal(
    "42", "user-42"
)).thenReturn(new DocumentDto("42", "Example"));
```

This makes GET return 200 if security permits. Depending on the `opaqueToken()` principal name, set the name `user-42` explicitly so the stub matches.

## 17. `@WebMvcTest`: controller slice with MockMvc

A slice test:

```java
@WebMvcTest(DocumentController.class)
@Import(ApiSecurityConfiguration.class)
class DocumentControllerMvcTest {

    @Autowired
    MockMvc mockMvc;

    // Spring Boot 3.4+ / Spring Framework 6.2+:
    @MockitoBean
    DocumentService documentService;

    // Cung cấp dependency bảo mật cho test slice.
    // .with(opaqueToken()) không gọi mock introspector này.
    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @Test
    void authenticatedReaderCanRead() throws Exception {
        when(documentService.findByIdForPrincipal(
            eq("42"), anyString()
        )).thenReturn(new DocumentDto("42", "Test"));

        mockMvc.perform(
                get("/api/documents/42")
                    .with(opaqueToken().authorities(
                        new SimpleGrantedAuthority(
                            "SCOPE_documents:read"
                        )
                    ))
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("42"));
    }
}
```

### 17.1. Choose the right mocking annotation by version

- Spring Framework 6.2+ / Boot 3.4+: `org.springframework.test.context.bean.override.mockito.MockitoBean`.
- Older Spring Boot: `org.springframework.boot.test.mock.mockito.MockBean` (deprecated in newer lines).
- Do not use `@MockitoBean` if the dependency does not provide it.
- Do not use both simultaneously for the same bean.

### 17.2. `@WebMvcTest` is not a full production context yet

Security chain/controller advice/filters may be included/excluded depending on slice config; import explicitly as needed. Use `@SpringBootTest` for integration tests requiring AS client configuration, actual introspection bean, and multiple layers.

### 17.3. Tests with a mocked service do not prove DB tenant predicates

To test real repository/security ACLs, use integration tests on an appropriate repository/DB schema; do not merely verify that a mock method was called.

## 18. When is `.with(opaqueToken())` the best choice?

It fits when the test question is:

- Does an authenticated request with `SCOPE_documents:read` pass the GET route?
- Is an authenticated request missing scope given 403?
- Does method security read `authentication.getAuthorities()` correctly?
- Does a principal with `tenant_id=alpha` cause the policy to permit the right tenant?
- Does the domain layer reject a document from another tenant?
- Does the API response sanitize sensitive principal attributes?
- Is multi-tenant grant parsing from **already verified metadata** enforced properly?

It **does not** replace:

- Raw Bearer parser tests.
- AS HTTP 200 `active=false` tests.
- Actual OpaqueTokenIntrospector HTTP/mTLS tests.
- Audience validation performed **before the principal is created**.
- Revocation propagation, token cache TTL, AS failure behavior.
- Sender-constrained proof verification at filter/hop.
- Token issuance/refresh flows from AS.

### 18.1. Test names should describe the exact scope

Prefer naming `readWithMockOpaquePrincipalSucceeds` rather than `realOpaqueTokenValidatedByAs` if the test only uses `opaqueToken()`.

### 18.2. Do not lump all tests into one happy path

Every positive test should have negative companions: missing token, missing scope, wrong tenant, object deny, or wrong audience in the raw header suite.

## 19. Sending raw `Authorization: Bearer` with MockMvc

A test going through the Bearer filter:

```java
@Test
void rawBearerHeaderIsPassedToIntrospector()
    throws Exception {

    mockMvc.perform(
        get("/api/documents/42").header(
            HttpHeaders.AUTHORIZATION,
            "Bearer synthetic-access-42"
        )
    ).andExpect(status().isOk());

    verify(introspector).introspect("synthetic-access-42");
}
```

**Mandatory condition:** `introspector` is a mock bean/spy registered in the Spring test context, configured to return the right principal, and `DocumentService` has test data. If stubbing is missing, the test may receive 401/500/404 instead of expected.

### 19.1. Do not mix `with(opaqueToken())` and raw Bearer in the same authn test

When a test already injects a mock authentication, the Bearer filter may not be used as intended or test results may mix contexts. Separate tests into two distinct groups.

### 19.2. Bearer grammar has limits

`synthetic-access-42` fits standard Bearer grammar. Do not use test tokens containing spaces/newlines expecting the fake AS to be called; the parser may reject beforehand.

### 19.3. Should raw test tokens be kept out of logs even if synthetic?

Synthetic constants can exist in test source, yet log redaction should still be ensured: if future tests accidentally use real tokens from the environment, the logging path must not print bearer values.

## 20. Spring Boot integration test with mocked `OpaqueTokenIntrospector`

An illustrative test class using Spring Framework 6.2+:

```java
package example.docs.security;

import static org.hamcrest.Matchers.containsString;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class RawBearerSecurityTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @MockitoBean
    DocumentService documentService;

    @Test
    void activeBearerCanReadDocument() throws Exception {
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
            "user-42",
            Map.of(
                "sub", "user-42",
                "scope", "documents:read",
                "aud", "https://documents-api.example.com"
            ),
            List.of(new SimpleGrantedAuthority(
                "SCOPE_documents:read"
            ))
        );

        when(introspector.introspect("synthetic-valid"))
            .thenReturn(principal);

        when(documentService.findByIdForPrincipal(
            "42", "user-42"
        )).thenReturn(new DocumentDto("42", "Example"));

        mockMvc.perform(get("/api/documents/42")
                .header(HttpHeaders.AUTHORIZATION,
                    "Bearer synthetic-valid"))
            .andExpect(status().isOk());

        verify(introspector).introspect("synthetic-valid");
        verify(documentService).findByIdForPrincipal(
            "42", "user-42"
        );
    }

    @Test
    void missingBearerIsUnauthorized() throws Exception {
        mockMvc.perform(get("/api/documents/42"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                containsString("Bearer")
            ));
        verifyNoInteractions(documentService);
    }
}
```

**Classes `DocumentService`/`DocumentDto`** belong to the illustrative application package in section 16 and require proper imports. Actual project configuration must have `ApiSecurityConfiguration` and the controller bean; if the app context needs additional beans/config properties, handle them separately in the test profile.

### 20.1. What does the mock bean do?

`@MockitoBean OpaqueTokenIntrospector` replaces/registers the mock in the application test context. The Bearer filter/provider still runs; when reaching `introspect("synthetic-valid")`, Mockito returns `DefaultOAuth2AuthenticatedPrincipal`. This tests **filter/provider wiring**, without a real HTTP call to the AS.

### 20.2. Do not mock the entire filter chain

If `SecurityFilterChain` is mocked or filters are disabled, raw header tests do not prove authentication. Mock the **dependency boundary** (`OpaqueTokenIntrospector`) and keep real security filters.

### 20.3. Choose exact principal class/authorities

Explicit `DefaultOAuth2AuthenticatedPrincipal` with `sub` and `SCOPE_documents:read` reduces confusion. The `scope` attribute does not automatically guarantee authorities; set both consistently in the fixture.

### 20.4. When wanting to test the AS HTTP request

At the next layer, replace the Mockito introspector with **real NimbusOpaqueTokenIntrospector** calling a fake HTTP AS. No longer mock the AS parser/Client authentication.

## 21. Testing inactive raw tokens: AS-confirmed invalid and RS 401

In a test with mocked `OpaqueTokenIntrospector`:

```java
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;

@Test
void inactiveBearerIsRejectedWithChallenge() throws Exception {
    when(introspector.introspect("synthetic-inactive"))
        .thenThrow(new BadOpaqueTokenException(
            "Token is not active"
        ));

    mockMvc.perform(get("/api/documents/42")
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer synthetic-inactive"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("invalid_token")
        ));

    verify(introspector).introspect("synthetic-inactive");
    verifyNoInteractions(documentService);
}
```

`BadOpaqueTokenException` is the abstraction for an **inactive token** when the delegate/introspector knows the authoritative result. In integration with a fake AS, the negative case must stem from **AS HTTP 200 + JSON `{"active":false}`**, not by simulating AS HTTP 401.

### 21.1. Exact meaning of the test

It tests the **Provider/Filter mapping** from mocked inactive outcome to RS response. It **does not yet prove** the real AS HTTP parser distinguishes `active=false` from timeout.

### 21.2. Do not put raw tokens into assertion messages

The mock token in the example is synthetic. In real CI, do not print the `Authorization` header into test failure reports or request dumps if there is a chance real credentials are used.

### 21.3. Do not assert all Spring versions behave identically

If `WWW-Authenticate` differs due to a custom entry point or version, adjust the test per the desired RFC6750 contract and root cause; do not delete the header assertion just to “make the test pass”.

## 22. Testing active raw Bearer missing scope: 403

```java
@Test
void activeBearerWithoutWriteScopeIsForbidden()
    throws Exception {

    var principal = new DefaultOAuth2AuthenticatedPrincipal(
        "user-42",
        Map.of("sub", "user-42", "scope", "documents:read"),
        List.of(new SimpleGrantedAuthority(
            "SCOPE_documents:read"
        ))
    );

    when(introspector.introspect("synthetic-read-only"))
        .thenReturn(principal);

    mockMvc.perform(post("/api/documents")
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer synthetic-read-only")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"Example\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(documentService);
}
```

**Condition:** `SecurityFilterChain` uses a stateless API and CSRF disabled for Bearer-only API as in section 9. If CSRF is active, POST 403 may come from a missing CSRF token rather than scope; see section 29.

### 22.1. Why assert the service did not run?

A controller might call the service and then throw 403; checking HTTP status alone does not detect side effects. `verifyNoInteractions(documentService)` confirms blocking before the business operation in this test.

### 22.2. Check `WWW-Authenticate` and `insufficient_scope`

When Spring uses the appropriate `BearerTokenAccessDeniedHandler`, the 403 response for an authenticated Bearer may include `error="insufficient_scope"`. Add header assertions according to **production contract/config**. Object/tenant denial does not necessarily carry `insufficient_scope`.

### 22.3. A different scope is not enough

`SCOPE_documents:write-all` is not automatically equivalent to `SCOPE_documents:write`; require `hasAuthority` to check exact strings.

## 23. Testing wrong audience and issuer: do not pretend there is a validator via `opaqueToken()`

An illustrative AS response:

```json
{
  "active": true,
  "aud": "https://billing-api.example.com",
  "iss": "https://auth.example.com",
  "scope": "documents:read",
  "exp": 1893456000
}
```

If a test does:

```java
mockMvc.perform(get("/api/documents/42")
    .with(opaqueToken().attributes(a ->
        a.put("aud", "https://billing-api.example.com")
    )));
```

it can still create an **authenticated principal** and skip custom introspector audience validation. Therefore, do not use this example to prove wrong audience is blocked.

### 23.1. Unit test the real validator

Standalone decorator example:

```java
import java.util.Collection;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class AudienceCheckingIntrospector
        implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final String expectedAudience;

    AudienceCheckingIntrospector(
        OpaqueTokenIntrospector delegate,
        String expectedAudience
    ) {
        this.delegate = delegate;
        this.expectedAudience = expectedAudience;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        OAuth2AuthenticatedPrincipal p =
            delegate.introspect(token);
        Object aud = p.getAttribute("aud");

        boolean accepted =
            (aud instanceof String s
                && expectedAudience.equals(s))
            || (aud instanceof Collection<?> list
                && list.contains(expectedAudience));

        if (!accepted) {
            throw new BadOpaqueTokenException(
                "Token not intended for this resource"
            );
        }
        return p;
    }
}
```

Use a fake delegate returning an active principal with `aud=billing-api` and assert the decorator throws `BadOpaqueTokenException`; with `aud=documents-api` it returns the principal. **This is still a validator unit test**; a raw Bearer integration test is needed to prove the production bean actually uses the decorator.

### 23.2. Strict AS metadata contract

RFC 7662 does not require every AS to return `aud` or `iss`. If the RS requires those fields, AS/RS must define a trusted contract; if missing, reject or use an equivalent trusted binding, **never silently accept by default**.

### 23.3. Issuer is a trusted source

An opaque token should not be self-parsed like a JWT to obtain `iss`. Select the trusted AS/introspection endpoint from configuration, not from a Client-controlled header/token prefix that can lead to SSRF/token exfiltration.

### 23.4. Test audience collections

The AS may represent `aud` as a string/list depending on profile. Test both exact string and collection, and reject `documents-api.attacker.test`, prefix/suffix collisions, and case ambiguity.

## 24. Testing tenant and object-level authorization with mock principal

Suppose application policy reads `tenant_id` from the verified principal, then checks membership and document ownership.

Test according to the table:

| Token tenant | Path tenant | Resource tenant | Scope | Expectation |
|---|---|---|---|---|
| Alpha | Alpha | Alpha | read | May be 200 if ACL permits. |
| Alpha | Beta | Beta | read | 403/safe 404. |
| Alpha | Alpha | Beta | read | 403/safe 404, do not leak Beta record. |
| Alpha | Alpha | Alpha | write only | 403 for GET. |
| Alpha | Alpha | Alpha private | read | 403/safe 404 per ACL. |

### 24.1. `opaqueToken()` helps test domain policy

```java
mockMvc.perform(get("/api/tenants/alpha/documents/42")
    .with(opaqueToken()
        .attributes(a -> {
            a.put("sub", "user-42");
            a.put("tenant_id", "alpha");
        })
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_documents:read"
        ))))
    .andExpect(status().isOk());
```

But there must be a **real tenant-aware policy** in the test context. If the controller method does not invoke tenant authorization, a 200 test only demonstrates a gap.

### 24.2. Deliberate cross-tenant Object ID

Create Beta document ID `beta-42` and request `/api/tenants/alpha/documents/beta-42`. Assert it does not read/return the Beta record, even though the fake principal has Alpha and read scope.

### 24.3. Do not use user ID as tenant

`sub=user-42` is not a tenant binding; verify tenant from a verified extension/registry per profile. Client header `X-Tenant-ID: beta` does not grant Beta permissions by itself.

## 25. MockMvc with `@PreAuthorize` and method security

A service:

```java
@Service
public class DocumentBusinessService {

    @PreAuthorize(
        "hasAuthority('SCOPE_documents:read')"
    )
    public DocumentDto readDocument(String id) {
        return repository.findById(id)
            .map(DocumentDto::from)
            .orElseThrow();
    }
}
```

Configuration:

```java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {}
```

### 25.1. Method security must be enabled in the context

If a slice test does not import `@EnableMethodSecurity`, annotations may be ignored; a 200 test does not prove method authorization.

### 25.2. Test goes through the proxy

A direct `new DocumentBusinessService(...)` does not go through the Spring AOP security proxy. If a service method invokes internally via `this.readDocument(...)`, depending on proxy configuration, method interception may not run. Test through the Spring-managed bean.

### 25.3. Mocked service tests do not prove service method security

If a test uses `@MockitoBean DocumentBusinessService`, Mockito can replace the service proxy/method, preventing `@PreAuthorize` on the real method from executing. Dedicate a separate integration test with a real service + fake repository.

### 25.4. Do not confuse method-level 403 with CSRF

With POST when CSRF is enabled, 403 may arrive before the method runs. Test GET/method authz first, then test CSRF separately.

## 26. Testing `WWW-Authenticate` and HTTP error semantics

Some requests and responses consistent with RFC 6750:

| Request | Typical RS response |
|---|---|
| No token on protected GET | 401 Bearer challenge, usually without `error`. |
| Raw token AS confirmed `active=false` | 401 `invalid_token`. |
| Bearer syntax malformed/multiple methods | 400 `invalid_request` per protocol mapping. |
| Active token but missing scope | 403 `insufficient_scope`. |
| Active token but object denied | 403 or safe 404, not necessarily `insufficient_scope`. |
| AS HTTP 401 invalid caller credentials | Dependency/config failure; do not conclude bearer is inactive. |
| AS timeout/429/5xx | Fail closed; custom 503 mapping if designed. |

### 26.1. Test header, not just status

```java
mockMvc.perform(get("/api/documents/42")
        .header(HttpHeaders.AUTHORIZATION,
                "Bearer synthetic-inactive"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        HttpHeaders.WWW_AUTHENTICATE,
        containsString("invalid_token")
    ));
```

### 26.2. Do not put secrets/PII into error descriptions

Verify headers/body do not contain the token string, subject email, RS Client secret, internal AS endpoint, or detailed messages like “revoked by admin at...”.

### 26.3. When multiple errors occur simultaneously

A request with an expired token and missing scope must be rejected by authentication first, without leaking required scopes to an invalid credential. Verify filter/security decision order with integration tests.

### 26.4. Do not infer status mapping backwards from exception names

`BadOpaqueTokenException`, `OAuth2IntrospectionException`, or AS transport exceptions may be handled differently by Spring depending on version/configuration. Do not change tests to expect 401 for everything if the desired policy is 503 for dependency outages; implement an appropriate translator.

## 27. Testing missing token, malformed token, and multiple credentials

A simple test:

```java
@Test
void noBearerReturnsChallenge() throws Exception {
    mockMvc.perform(get("/api/documents/42"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().exists(
            HttpHeaders.WWW_AUTHENTICATE
        ));
}
```

Additional cases:

```text
Authorization absent
Authorization: Bearer
Authorization: Bearer abc def
Authorization: Basic ...
Authorization: Bearer abc + query access_token=xyz
Two Authorization headers with conflicting values
Huge Authorization header
Unsupported auth scheme
```

### 27.1. Bearer resolver behavior can differ

`DefaultBearerTokenResolver` has policies regarding header/form/query, some options disabled by default. Malformed cases may return 400, 401, or be rejected by the container depending on parser/hardening; test **protocol/security invariants** and status matching config rather than claiming all default to 400.

### 27.2. Do not send malformed Bearer to AS if the parser already rejected it

Verify `introspector.introspect(...)` is not called for requests blocked right at the header parser.

### 27.3. Test duplicate headers carefully

The MockMvc request builder may merge header values differently from a real HTTP container. Certain ambiguity/HTTP smuggling cases require embedded server/proxy E2E tests, not just MockMvc.

## 28. Testing POST, PUT, DELETE and protecting business side effects

POST request example:

```java
@Test
void writeWithoutWriteScopeNeverCallsService()
    throws Exception {

    mockMvc.perform(post("/api/documents")
            .with(opaqueToken().authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_documents:read"
                )
            ))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"Not allowed\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(documentService);
}
```

### 28.1. HTTP 403 is not enough

A service might already write to the DB and then an exception is mapped to 403. Verify repository side effects = 0, published events = 0, calls to external APIs = 0.

### 28.2. DELETE and route gaps

If `SecurityFilterChain` only matches GET/POST while `DELETE` falls into `anyRequest().authenticated()`, a read access token can call DELETE. Use `denyAll` by default and test each method.

### 28.3. Bypass via alternate URLs

Test trailing slashes, encoded paths, duplicate slashes, alternate API versions, servlet context paths, route fallbacks, and method overrides according to the security gateway/framework. Do not rely on a single happy-path URL.

### 28.4. Idempotency and retries

A client refreshing after 401 and automatically retrying a write can cause duplicate mutations if the first request executed side effects before failing the response. Test transactional/no-side-effect denials and idempotency keys when business requires them.

## 29. CSRF and Bearer tokens in MockMvc

If the application is a **pure stateless API** authenticating only via Authorization Bearer headers, it can be designed so CSRF protection is not needed for those endpoints. However, if cookies/sessions or automatically sent browser credentials are used, CSRF must not be disabled mechanically.

### 29.1. When CSRF is still active

A POST with a valid authenticated principal/scope may receive `403` **because a CSRF token is missing**. This does not prove the scope policy works.

Spring Security Test has:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

mockMvc.perform(post("/api/documents")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_documents:write")
    ))
    .with(csrf())
    .contentType(MediaType.APPLICATION_JSON)
    .content("{\"title\":\"Allowed with csrf\"}"));
```

### 29.2. Write two independent test types

- CSRF enabled: with/without `csrf()` → tests CSRF policy.
- Scope authorization: supply valid CSRF if needed, then vary READ/WRITE scopes.

### 29.3. Do not disable CSRF in tests to hide production behavior

If production requires CSRF, tests must maintain parity. Only `csrf.disable()` in both production/tests when the architecture is genuinely stateless Bearer with no automatically sent credentials.

## 30. CORS, preflight, and authentication

Browsers may send an `OPTIONS` preflight before a Bearer API request, especially with Authorization headers/cross-origin requests.

### 30.1. MockMvc CORS test example

```java
mockMvc.perform(options("/api/documents")
    .header(HttpHeaders.ORIGIN, "https://web.example.com")
    .header(
        HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET"
    )
    .header(
        HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS, "authorization"
    ));
```

Requires matching `allowedOrigins/methods/headers` CORS policy and Spring Security CORS integration; do not let preflight get 401 due to filter order if browsers need to access the API.

### 30.2. CORS is not authentication

Preflight tells whether the browser is allowed to send a cross-origin request; it **does not verify a Bearer token** and grants no scopes. The actual request must still undergo Bearer validation/authorization.

### 30.3. MockMvc does not replace browser E2E

Verify headers with MockMvc, then run browser/cross-origin tests if behavior of Fetch, redirects, cookies, and proxies must be guaranteed.

## 31. Fake HTTP Authorization Server: testing the introspection wire contract

A mocked `OpaqueTokenIntrospector` suffices for filter/provider wiring, but cannot check:

- Does the RS send `POST /introspect` to the right endpoint?
- Does the body have `application/x-www-form-urlencoded` and is `token` URL-encoded properly?
- Does the RS caller use the right `Basic`/mTLS/private_key_jwt profile?
- Is the AS JSON Boolean `active` parsed properly?
- Is `active=false` confused with HTTP 401?
- Is HTTP redirect/TLS/timeout/body-size handling safe?

Use **WireMock**, **MockWebServer**, or an internal fake AS for this test suite. The fake AS accepts only **synthetic tokens** and test credentials.

### 31.1. WireMockServer test fixture example

With the corresponding WireMock version/API (do not assume it is already included in Spring Boot Starter):

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest
@AutoConfigureMockMvc
class RealIntrospectionHttpTest {

    static final WireMockServer as =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        as.start();
    }

    @DynamicPropertySource
    static void asProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> as.baseUrl() + "/oauth2/introspect"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "rs-test-client"
        );
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "synthetic-test-secret"
        );
    }

    @BeforeEach
    void resetAs() {
        as.resetAll();
    }

    @AfterAll
    static void stopAs() {
        as.stop();
    }

    // @Autowired MockMvc mockMvc; test methods ở phần sau.
}
```

**Do not attach `@MockitoBean OpaqueTokenIntrospector` in this fixture.** The goal is to let the Resource Server use a real HTTP-capable introspector, pointing it to the fake AS endpoint.

### 31.2. Limitations of the example

- Testing a fake AS over local HTTP loopback **does not prove production TLS/mTLS**. To test HTTPS certificate trust, use an HTTPS test server and separate truststore.
- `WireMockServer` lifecycle needs management during parallel test execution/context caching to avoid stopping the server while the context is still reused.
- Exact WireMock artifact/package and APIs may differ between 2.x/3.x. Choose an appropriate dependency version.
- If production declares a custom `OpaqueTokenIntrospector` bean, Boot properties might not be used to create the default HTTP introspector. Tests must configure/verify the actual production bean.
- Controller/service stubs must still exist so GET returns 200 after authentication.

### 31.3. Assert the outbound form, not just RS status

Use `as.verify(...)` to verify the POST URL and `Content-Type` form, RS caller authentication, and that the request body contains the synthetic token. Do not print the full form body to CI logs if real tokens might be present.

## 32. Fake AS `active=true`: contract test

A WireMock stub:

```java
as.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing("token=synthetic-active"))
    .willReturn(okJson(
        "{\"active\":true,"
      + "\"scope\":\"documents:read\","
      + "\"sub\":\"user-42\","
      + "\"aud\":\"https://documents-api.example.com\","
      + "\"exp\":1893456000}"
    )));
```

Then send:

```java
mockMvc.perform(get("/api/documents/42")
        .header(HttpHeaders.AUTHORIZATION,
            "Bearer synthetic-active"))
    .andExpect(status().isOk());
```

If the controller/service stub returns the appropriate document and AS/RS resource policy matches, verify next:

```java
as.verify(1, postRequestedFor(
        urlEqualTo("/oauth2/introspect")
    )
    .withRequestBody(containing(
        "token=synthetic-active"
    ))
);
```

### 32.1. Test `scope` → authorities

Ensure `scope="documents:read"` from the AS maps to `SCOPE_documents:read` required by the GET route. If production has a different custom mapper, assert the authority mapped according to the design.

### 32.2. Test AS caller credentials

The fake AS can require Basic auth test credentials (`withBasicAuth` or matching header), then verify the RS sends them properly. `HTTP 401` on the **AS caller** is a config failure, not user token `active=false`.

### 32.3. Verify tokens do not leak via redirected hosts

When WireMock returns 302/307 Location to a synthetic external host, the introspection client must not forward the raw access token/RS secret outside the trusted origin. This is a transport security integration test requiring real HTTP client configuration.

### 32.4. Do not confuse AS active with full authorization

AS `active=true` is not enough if `aud` is wrong or scope is missing. The fake AS contract suite must have negative tests for that metadata and corresponding policy implementations.

## 33. Fake AS `active=false`: testing 200 → 401 semantics

Stub:

```java
as.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .withRequestBody(containing(
        "token=synthetic-inactive"
    ))
    .willReturn(okJson("{\"active\":false}")));
```

Request:

```java
mockMvc.perform(get("/api/documents/42")
        .header(HttpHeaders.AUTHORIZATION,
            "Bearer synthetic-inactive"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        HttpHeaders.WWW_AUTHENTICATE,
        containsString("invalid_token")
    ));
```

### 33.1. Why is this a mandatory regression test?

A simple bug like `if(asHttpStatus==200) active=true` can let revoked tokens into the API. Real JSON parsing/AS HTTP status tests must catch it.

### 33.2. Do not require the AS to return a revocation reason

RFC 7662 allows the AS not to disclose why `active=false`. The RS must not infer “token unknown” or “admin revoked” solely from this result.

### 33.3. Do not invoke the controller

Assert the fake document service/repository is not called and there are no DB mutations. If the security filter blocks properly, business logic does not run.

### 33.4. Multi-instance issue

Node A might have an active cache while Node B just introspected inactive. Test distributed invalidation/tombstones and revocation SLO in an integration/E2E suite, not just one MockMvc context.

## 34. Fake AS HTTP 401/429/5xx: separating token-state and dependency errors

| AS response on `POST /introspect` | What the RS must understand internally | What must not be done |
|---|---|---|
| HTTP 200 `active=false` | Confirmed inactive. | Do not permit. |
| HTTP 401 | RS introspection caller may have wrong credentials. | Do not negative-cache token as revoked. |
| HTTP 403 | Caller permission/config error. | Do not conclude user token is invalid. |
| HTTP 429 | AS capacity/rate limit. | Do not cache as inactive, do not retry infinitely. |
| HTTP 503 | AS unavailable. | Do not create principal or open `permitAll`. |
| Connect/read timeout | No token-state result yet. | Do not assume `active=true`. |
| TLS hostname mismatch | Trust/integrity failure. | Do not disable TLS, do not use unknown AS. |
| HTTP 200 `"active":"true"` | Protocol/schema error. | Do not coerce to Boolean. |

### 34.1. Stub AS caller 401

```java
as.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse().withStatus(401)));
```

The test should assert **no authenticated principal** and **no negative cache write as “inactive”**. The status the RS returns to the Client depends on the framework's exception/error translator; if the contract wants safe 503, implement and test the proper mapping instead of assuming Spring returns 503 automatically.

### 34.2. Stub AS 429/503

```java
as.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(aResponse().withStatus(503)));
```

Measure bounded HTTP attempts/retries, latency budget, circuit breaker, and eventual fail-closed behavior. Do not use tests to keep calling the AS until it responds successfully if the timeout budget has elapsed.

### 34.3. Stub malformed response

```java
as.stubFor(post(urlEqualTo("/oauth2/introspect"))
    .willReturn(okJson("{\"active\":\"true\"}")));
```

Requires strict parser/schema validation, creating no authenticated principal. If the actual library does not meet strict policy, build a validator wrapper or contract test in the right place.

### 34.4. Separate negative cache

Do not store AS HTTP 401/429/503 or malformed JSON as `active=false`. After AS recovery, a previously valid token must be introspected again rather than continuing to be denied due to a fake inactive entry.

## 35. Fake AS and `@DynamicPropertySource`: config drift risk

A test may point `introspection-uri` to the fake AS via a property, yet production has an explicit bean:

```java
@Bean
OpaqueTokenIntrospector customIntrospector(...) {
    // Custom HTTP client, caching, metadata policy...
}
```

In that case Boot auto-configuration may “back off”, and the property does not route the custom bean to the fake AS as the test expects.

### 35.1. Verify the right bean is called

Trace/spy the dependency boundary or verify the fake AS request count. If raw Bearer returns 200 yet the fake AS receives 0 calls and cache has no snapshot, the test may have bypassed real verification.

### 35.2. Do not mock the HTTP stack as well when testing the wire contract

Mocking `OpaqueTokenIntrospector` is fine for filter/provider tests; but if the goal is Basic auth/form-urlencoded/status handling, a real HTTP client + fake AS must be used.

### 35.3. Do not use real Client secrets

Values such as `rs-test-client`/`synthetic-test-secret` are fake. Production secrets must not appear in test configs, snapshots, WireMock request journal attachments, or CI artifacts.

### 35.4. Resource Server with multiple issuers

If AS routing follows a trusted issuer/tenant, fake AS fixtures must cover routes/issuers and ensure no token exfiltration to untrusted endpoints due to a request-supplied issuer.

## 36. Expiration: testing `now >= exp` and cache deadline

The introspection response `exp` is Unix epoch seconds if provided by the AS per contract. Tests must verify:

- Token expiry occurs between two requests.
- Cache TTL remains yet token `exp` has expired.
- `now==exp` is rejected.
- Clock skew/RF time consistency is checked per policy.
- L2→L1 promotion does not reset the deadline.
- AS outage after `cacheNotAfter` must deny.

### 36.1. Fake Clock instead of sleep

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock beforeExpiry = Clock.fixed(
    Instant.parse("2030-01-01T00:00:04Z"),
    ZoneOffset.UTC
);

Clock atExpiry = Clock.fixed(
    Instant.parse("2030-01-01T00:00:05Z"),
    ZoneOffset.UTC
);
```

The application should inject `Clock` for expiry comparisons so tests avoid `Thread.sleep(6000)`. Timers use monotonic time for latency; epoch `exp` needs a trusted wall-clock/Clock.

### 36.2. Unit testing fixed deadlines

```java
static boolean usable(
    Instant now,
    Instant cacheNotAfter,
    Instant tokenExp
) {
    return now.isBefore(cacheNotAfter)
        && now.isBefore(tokenExp);
}
```

Test `usable(exp, cacheDeadline, exp)==false`; test `usable(cacheDeadline, cacheDeadline, tokenExp)==false`. The results serve as low-level invariants; issuer/audience/revoke scope policies must be tested separately.

### 36.3. `opaqueToken()` does not automatically simulate expiry semantics

Putting `attributes.put("exp", oldTime)` inside `opaqueToken()` does not guarantee authorization will be rejected, because the test postprocessor already injected an authenticated principal. To test expiry validation, invoke the actual validator/cache/introspector path or a custom policy check with dedicated tests.

### 36.4. Missing `exp` per contract

RFC 7662 does not require every response to contain `exp`. If the app requires an upper bound for caching and the AS does not provide one, it must fail closed on cache eligibility or use a verified alternative bound; do not cache positives indefinitely.

## 37. Revocation and stale cache: requires tests higher than `opaqueToken()`

An end-to-end revocation test:

```mermaid
sequenceDiagram
    autonumber
    participant TC as Test Client
    participant RS as Resource Server
    participant AS as Fake/Instrumented AS
    participant C as RS Verified Cache

    TC->>AS: Issue synthetic opaque token T
    TC->>RS: Request Bearer T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>C: Cache verified snapshot
    TC->>AS: Revoke T, record authoritative commit
    AS-->>TC: Revocation accepted
    AS-->>RS: Trusted invalidation event if supported
    TC->>RS: Request Bearer T again
    RS-->>TC: 401 invalid_token by approved deadline
```

### 37.1. Do not treat AS revoke HTTP 200 as proof the RS has blocked

Positive caches/AS replica propagation can keep a token active at the RS for some period. Measure **AS authoritative commit → last RS deny** against the defined SLO.

### 37.2. Synthetic revoke probes

Use synthetic tokens, a protected no-side-effect endpoint, poll nodes/regions, record polling resolution, and verify every serving RS actually denied. Do not put raw tokens into metrics/logs.

### 37.3. In-flight stale write

```text
T0: RS starts introspection active at version 11.
T1: AS commits revoke at version 12.
T2: Cache tombstone version 12 applied.
T3: Old active response version 11 returns.
T4: Cache must REJECT writing old active result.
```

Test with concurrency barriers/controlled futures, assert atomic CAS/version fencing or equivalent policy; a single MockMvc request is insufficient to prove cross-node races.

### 37.4. Cache invalidation policy

A known revoked token must beat a cached active snapshot; do not use “prefer cached principal if AS active=false/timeout” to boost hit ratio.

## 38. Caching and single-flight: checking the exact remote call count

Suppose 50 requests with the same synthetic token T arrive concurrently on a cache miss:

- With single-flight, expected AS logical introspection operations can be =1.
- Without it, 50 calls can cause a thundering herd.
- Retries increase HTTP attempts differently from the number of logical verifications.
- An OPEN circuit breaker reduces HTTP calls, which is not a “cache hit”.

### 38.1. Concurrency tests must check thread safety

Use `CountDownLatch`/`CyclicBarrier`/`CompletableFuture` in a unit/integration concurrency harness, independent of thread ordering. `MockMvc` can dispatch requests from multiple test threads, but context/reset and mock stubbing must be thread-safe per framework.

### 38.2. Tests must not bleed test token state across methods

Reset fake AS states, cache entries, revocation tombstones, and timers between tests. If state persists, running tests in a different order can yield wrong results.

### 38.3. AS calls on cache hit

If a valid token is cached, call count tests must distinguish first miss (AS call), subsequent hits (no AS call), and fresh-only routes (AS call despite cache entry).

### 38.4. Do not count retries/circuit breakers as “cache savings”

Measure `ASAttemptsPerRequest`, positive usable hits, coalesced waiters, failures, and API p99 separately.

## 39. Sender-constrained tokens: limits of MockMvc

With DPoP RFC 9449 or mTLS-bound access tokens RFC 8705, merely sending:

```http
Authorization: Bearer synthetic-token
```

does not prove presenter binding.

### 39.1. DPoP proof needs dedicated testing

If the app supports DPoP, test the right authorization scheme/profile, proof JWT signature, `htm`/`htu`/`iat`/`jti`/`ath`, nonce, and replay detection. `with(opaqueToken())` **does not automatically generate a valid DPoP proof**.

### 39.2. mTLS at the gateway

MockMvc does not perform a real end-to-end TLS handshake. A request certificate attribute can be attached to test application logic, yet HTTPS/mTLS/gateway integration tests are still required to verify the trust boundary and stripping of spoofed proxy headers.

### 39.3. No downgrade

A DPoP-bound token with `active=true` must not be accepted as an ordinary bearer just because the test mocks the principal and omits the proof filter; create negative tests for missing/replayed proofs.

## 40. HTTP infrastructure outside MockMvc scope

MockMvc simulates the Servlet stack within the same JVM; it does not fully replace:

- Embedded server HTTP parser (duplicate headers, chunking, request smuggling).
- Real TLS/ALPN/mTLS/hostname verification.
- Reverse proxy `Authorization` forwarding, stripping, re-encoding.
- Browser Cookies/CORS behavior, redirects, CDN caches.
- Cross-service network timeouts/partial writes and HTTP/2 multiplexing.
- Kubernetes DNS/service mesh/network policies.
- Multi-region AS/cache consistency and incident failover.

### 40.1. When to use `@SpringBootTest(webEnvironment=RANDOM_PORT)`?

When real HTTP requests to an embedded server are needed to verify network headers/TLS config as far as possible. `TestRestTemplate` or `WebTestClient` HTTP mode can be used, though if WebFlux is not this stack, pick an appropriate client. Still requires an AS test fixture.

### 40.2. Why keep MockMvc

MockMvc is faster than embedded-server E2E for many authorization tests, integrates with Spring MVC filters, and fits a per-PR regression suite. Combine multiple test layers rather than substituting one for another.

## 41. MockMvc with Bearer tokens test matrix: 100 scenarios

This matrix is **recommended regression coverage**, not a requirement that each case be a separate test method. Parameterized tests, unit policy tests, raw-header MockMvc integration, and E2E can be combined by goal. Each case must identify the **appropriate test layer**, security invariant, and fixture.

| # | Group | Scenario | Mandatory expectation |
|---|---|---|---|
| 1 | Setup | `@AutoConfigureMockMvc` with full security filters. | Protected GET without token returns 401. |
| 2 | Setup | `addFilters=false` in security test. | Test/review detects filter bypass. |
| 3 | Setup | `standaloneSetup` missing `springSecurity()`. | Test must not be used as security evidence. |
| 4 | Setup | `@WebMvcTest` does not import production policy. | Test bootstrap fails/warns of scope mismatch. |
| 5 | Setup | Context has multiple `SecurityFilterChain`. | Selects right chain by matcher/order. |
| 6 | Setup | Route does not match GET/POST/DELETE policy. | `denyAll` fallback, no permit. |
| 7 | Setup | Spring Security Test dependency version mismatch. | Build/test identifies incompatibility. |
| 8 | Setup | `@MockitoBean` on older Boot. | Switch to supported `@MockBean`, do not drop test. |
| 9 | Setup | Tests run in random order. | Isolation, no cached principal from previous method. |
| 10 | Setup | Unintended `@WithMockUser` present. | Test detects authenticated context leakage. |
| 11 | Mock auth | `opaqueToken()` with `SCOPE_documents:read` GET. | Scope route passes when business fixture is valid. |
| 12 | Mock auth | `opaqueToken()` with WRITE scope only GET. | 403, service does not run. |
| 13 | Mock auth | `opaqueToken()` with READ scope only POST. | 403, no DB mutation. |
| 14 | Mock auth | `opaqueToken()` with READ + WRITE. | Only matching method is permitted. |
| 15 | Mock auth | `attributes.scope=write` while authorities READ only. | Does not auto-grant write. |
| 16 | Mock auth | Authority `documents:read` missing `SCOPE_`. | Does not match `SCOPE_documents:read` route. |
| 17 | Mock auth | Authority `ROLE_ADMIN` vs `SCOPE_admin:rotate`. | Do not confuse role with scope. |
| 18 | Mock auth | `opaqueToken()` with `sub=user-42`. | Principal/name/domain mapping matches contract. |
| 19 | Mock auth | M2M principal without human `sub`. | Service identity authorization works properly. |
| 20 | Mock auth | Fake principal with expired `exp`. | Do not claim expiry was tested if validator was bypassed. |
| 21 | HTTP | Valid raw Bearer header. | Filter/provider calls introspector once. |
| 22 | HTTP | Missing Authorization header. | 401 Bearer challenge, no AS call. |
| 23 | HTTP | `Authorization: Bearer` without value. | Parser rejects; no principal created. |
| 24 | HTTP | Bearer with invalid whitespace. | Reject according to resolver/profile. |
| 25 | HTTP | Unsupported auth scheme. | No opaque Bearer principal created. |
| 26 | HTTP | Duplicate Authorization headers. | Reject ambiguity; note MockMvc limits. |
| 27 | HTTP | Token in query/form and header simultaneously. | Reject invalid_request if profile blocks multiple mechanisms. |
| 28 | HTTP | Overly long Authorization header. | Bounded rejection, no token log. |
| 29 | HTTP | Mixed-case scheme/header edge. | Proper Bearer/HTTP parsing per implementation. |
| 30 | HTTP | Public GET `/health` without Bearer. | Only public route permitted, protected still 401. |
| 31 | AS | Fake AS HTTP 200 `active=true`. | Principal authenticated after trusted metadata validation. |
| 32 | AS | Fake AS HTTP 200 `active=false`. | RS 401 invalid_token; no business execution. |
| 33 | AS | Fake AS HTTP 401 caller auth. | Do not treat token as globally revoked; fail closed. |
| 34 | AS | Fake AS HTTP 403 caller unauthorized. | Do not negative-cache user token. |
| 35 | AS | Fake AS HTTP 429. | Bounded retry/backoff, no fake inactive. |
| 36 | AS | Fake AS HTTP 503. | Fail closed/approved verified fallback only. |
| 37 | AS | Fake AS connect timeout. | No principal; latency bounded. |
| 38 | AS | Fake AS read timeout. | No unbounded retry; no raw token logs. |
| 39 | AS | TLS certificate/hostname mismatch. | Fail closed, no trust-all workaround. |
| 40 | AS | Untrusted 307 redirect. | No credential forwarding to external host. |
| 41 | AS | AS JSON `"active":"true"`. | Protocol failure, do not coerce Boolean. |
| 42 | AS | AS JSON missing `active`. | Reject malformed introspection. |
| 43 | AS | AS JSON `"active":null`. | Reject malformed introspection. |
| 44 | AS | Oversized/deep JSON response. | Bounded parser/body size, no resource exhaustion. |
| 45 | AS | Wrong content type/JSON body. | Strict contract as configured; fail closed. |
| 46 | AS | Request form missing `token`. | Wire-contract test fails. |
| 47 | AS | RS missing Basic/mTLS caller credential. | AS caller-auth failure detected. |
| 48 | AS | `token_type_hint` mismatches actual kind. | Kind validation, no blind accept. |
| 49 | AS | Fake AS not called despite raw Bearer. | Detect wrong bean/mock/cached path. |
| 50 | AS | Fake AS calls > expected due to retries. | Counts/timing measured and justified. |
| 51 | Token | Opaque handle does not look like JWT. | Do not use JWT split/parser by default. |
| 52 | Token | Refresh token sent to RS. | Reject token-type substitution. |
| 53 | Token | OIDC ID token sent as access token. | Reject wrong token purpose. |
| 54 | Token | Billing audience at Documents. | Reject wrong audience. |
| 55 | Token | Audience has attacker hostname suffix. | Exact audience matching. |
| 56 | Token | Multi-audience list contains intended resource. | Policy checks exact collection entry. |
| 57 | Token | Audience missing when contract requires it. | Reject or trusted alternative, no silent accept. |
| 58 | Token | Issuer AS-A in AS-B trust domain. | Reject issuer mix-up. |
| 59 | Token | Token `exp` in the past. | No principal/deny regardless of cache. |
| 60 | Token | `now==exp` boundary. | Expired. |
| 61 | Scope | READ-only token using DELETE. | 403; no side effect. |
| 62 | Scope | Token `read-all` vs required `read`. | Exact matching, no substring. |
| 63 | Scope | Token `ROLE_ADMIN` needing `SCOPE_admin:rotate`. | 403 unless explicit mapping. |
| 64 | Scope | AS returns scope attr, no matching authorities. | No silent permission grant. |
| 65 | Scope | Opaque principal malformed scope value. | Reject per contract; no privilege escalation. |
| 66 | Tenant | Alpha token requests Beta route. | Deny tenant mismatch. |
| 67 | Tenant | Alpha token Alpha path but Beta resource. | Deny; tenant-scoped repository predicate. |
| 68 | Tenant | Client spoofs `X-Tenant-ID=beta`. | Header cannot override verified tenant. |
| 69 | Tenant | Alpha membership revoked. | Deny within policy freshness SLO. |
| 70 | Tenant | Correct tenant but private document. | ACL denial, no data leak. |
| 71 | Method | `@EnableMethodSecurity` not enabled. | Test detects missing AOP enforcement. |
| 72 | Method | Real service proxied through Spring. | `@PreAuthorize` evaluated. |
| 73 | Method | Service completely mocked. | Do not use as proof of real method security. |
| 74 | Method | Self-invocation bypass. | Regression test detects internal call path. |
| 75 | Method | Service method throws AccessDenied. | 403/safe 404, no side effects. |
| 76 | CSRF | Cookie-auth POST missing CSRF. | 403 for CSRF reason, do not attribute to scope. |
| 77 | CSRF | Cookie-auth POST with `csrf()`. | Passes CSRF, tests authz separately. |
| 78 | CSRF | Stateless Bearer-only POST. | CSRF policy matches architecture, no hidden bypass. |
| 79 | CORS | Allowed preflight OPTIONS. | CORS headers/filters match policy. |
| 80 | CORS | Disallowed origin. | No cross-origin access per policy. |
| 81 | Cache | L1 valid positive snapshot reused. | Full validation, AS calls suppressed as designed. |
| 82 | Cache | L1/L2 entry `cacheNotAfter` passed. | No usable cache hit. |
| 83 | Cache | Token exp before cache deadline. | Token expiration wins. |
| 84 | Cache | L2→L1 promotion resets TTL. | Test fails: fixed deadline invariant. |
| 85 | Cache | AS confirmed inactive after positive cache. | Invalidate/tombstone, reject. |
| 86 | Cache | AS 401/429/5xx negative-cached. | Regression catches incorrect classification. |
| 87 | Cache | Stale active response arrives after revoke. | Version/fencing blocks resurrection. |
| 88 | Cache | Random invalid token spray. | Negative cache bounded, AS rate limited. |
| 89 | Cache | Multiple concurrent requests same token miss. | Single-flight call count expected. |
| 90 | Cache | Circuit breaker open suppresses AS calls. | No fake cache hit or principal. |
| 91 | Client | 401 invalid_token triggers bounded refresh. | At most one coordinated refresh/retry. |
| 92 | Client | 403 insufficient_scope triggers refresh storm. | Regression catches bug; permission workflow. |
| 93 | Client | 400 malformed Bearer treated as expired. | No inappropriate refresh. |
| 94 | Client | Retry POST after lost response. | No duplicate business mutation without idempotency. |
| 95 | Bound | DPoP token missing proof. | Reject per DPoP profile, no Bearer downgrade. |
| 96 | Bound | DPoP proof replayed `jti`. | Deny proof, no global false revoke assumption. |
| 97 | Bound | mTLS-bound token no matching client cert. | Deny; separate real TLS tests required. |
| 98 | Privacy | HTTP error contains raw token/Client secret. | Redaction test fails deployment. |
| 99 | E2E | Issue → introspect → revoke → deny across RS. | Revocation SLO, no stale accept. |
| 100 | E2E | AS outage → fail closed → recovery. | No fake inactive negative cache, correct authn restored. |

### 41.1. Do not turn 100 rows into 100 brittle tests

Group with `@ParameterizedTest` using expected errors/roles where sensible, creating reusable fixtures. Still keep tests independent for HTTP protocol parsing, AS dependency, method security, and cache races since they traverse different integration layers.

### 41.2. Assertions must cover both security and side effects

A minimal denial test:
- HTTP status and Bearer challenge if applicable.
- Principal not created from invalid token.
- Introspector calls exact count; AS/HTTP mock calls in the right place.
- No unauthorized DB mutations/downstream calls/events.
- No raw tokens/RS secret/PII in response/logs/metrics.
- TTL/revoke state not erroneously written.

### 41.3. MockMvc does not prove gateway and TLS

Cases requiring physical HTTP/TLS/proxy should be labeled **E2E/embedded-server**, not pretending `MockMvc` is a network test.

## 42. Case study A — `opaqueToken()` green, production `introspection-uri` wrong

### 42.1. Scenario

A Spring Boot team only has tests:

```java
mockMvc.perform(get("/api/documents/42")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_documents:read")
        )))
    .andExpect(status().isOk());
```

After deployment, every real Bearer request receives 401/500 because the RS points `introspection-uri` to a nonexistent path or sends the wrong Client secret.

### 42.2. Why didn't the tests catch the bug?

`opaqueToken()` injects a mock authenticated principal. It does not call AS, does not use `client-id`/`client-secret`, and does not parse HTTP `active`. The tests only prove route authorization within the test context.

### 42.3. Fix by test layer

- Keep `opaqueToken()` tests for fast scope/role/ACL checks.
- Add raw Bearer + mocked introspector tests to prove filter/provider wiring.
- Add raw Bearer + fake AS HTTP tests for URI, Client authentication, form body, and response parser.
- Add a deployment smoke test against AS health/introspection test tenant with a synthetic token if policy permits.
- Keep production secrets in a secret manager, do not commit to tests.

### 42.4. Lesson

**“Mock principal is permitted” does not equal “opaque token introspection works”.** Test names and coverage reports must reflect this boundary.

## 43. Case study B — `@AutoConfigureMockMvc(addFilters=false)` hides a public route

### 43.1. Scenario

A developer writes:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = false)
class DocumentsTest {
    // GET /api/documents/42 without token -> 200
}
```

All controller tests pass; real Spring Security deployment has a wrong `@Order` and a new route `/api/v2/documents/**` falls into `permitAll`.

### 43.2. Root cause

The tests intentionally removed all filters. They did not check authentication, scopes, Bearer challenge, CSRF, request matcher order, or `SecurityFilterChain` selection.

### 43.3. Fix

- Security tests use default `@AutoConfigureMockMvc` with filters.
- Assert no-token protected request 401, wrong scope 403, correct scope 200.
- Test every route/method/API version and fallback deny.
- If controller-only tests need `addFilters=false`, name them clearly `ControllerSerializationTest` and **do not count them as security evidence**.

### 43.4. Lesson

**MockMvc can integrate Spring Security; you must actually enable and test the filter chain.**

## 44. Case study C — Testing wrong audience with `opaqueToken()` and still getting 200

### 44.1. Scenario

A team wants to prove a Billing token is rejected by the Documents API:

```java
mockMvc.perform(get("/api/documents/42")
    .with(opaqueToken()
        .attributes(a ->
            a.put("aud", "https://billing-api.example.com"))
        .authorities(new SimpleGrantedAuthority(
            "SCOPE_documents:read"
        ))))
    .andExpect(status().isOk());
```

Someone sees the test pass, assumes the app accepts the wrong audience, and changes scopes instead.

### 44.2. What the test actually did

It created a fake authentication context; the audience validator in `OpaqueTokenIntrospector` might never be invoked. Thus 200 **does not by itself prove** the production validator has a bug, nor does it **prove** the validator is safe.

### 44.3. Fix

Unit test `AudienceCheckingIntrospector` with a principal having `aud=billing-api`, asserting rejection. Then run a raw Bearer integration test with the actual validator bean and a fake AS returning active=true wrong aud, expecting 401/deny per policy. Reserve 403 for valid tokens with insufficient scope.

### 44.4. Lesson

**Constraints validated prior to principal creation must be tested through the real principal-creation path.**

## 45. Case study D — AS HTTP 401 mistaken for revoked token

### 45.1. Scenario

The Authorization Server rotates the RS client secret. The only fake AS integration test covers `active=false`, missing the AS 401 caller auth case. In production, a custom introspector:

```java
// PHẢN VÍ DỤ: mọi 401 AS bị biến thành token inactive.
if (asResponse.statusCode() == 401) {
    return inactivePrincipalOrNegativeCacheEntry();
}
```

Valid access tokens get negative-cached as revoked, and Clients refresh continuously.

### 45.2. Root cause

Mixed up **RS→AS caller authentication** with **Client→RS token status**. `HTTP 200 {"active":false}` is the valid introspection state response.

### 45.3. Fix

Test three independently:
- Fake AS HTTP 200 active=false → RS 401 invalid_token.
- Fake AS HTTP 401 caller → dependency/config failure, do not write negative cache.
- Fake AS HTTP 503/timeout → fail closed, bounded policy.

Verify recovery after secret rotation is not blocked by erroneous negative entries.

### 45.4. Lesson

**The same HTTP status on two hops does not mean the same event.**

## 46. Case study E — Spring Method Security not enabled in test slice

### 46.1. Scenario

Service:

```java
@PreAuthorize("@tenantPolicy.canRead(authentication, #tenantId, #docId)")
public DocumentDto read(
    String tenantId, String docId
) { ... }
```

`@WebMvcTest` imports the controller without enabling method security/loading the real service proxy, only mocking the service to return a document. An Alpha token with `documents:read` retrieves a Beta document in production because an internal call path does not go through the tenant policy as intended.

### 46.2. Root cause

The controller slice test checks the HTTP route, not `@PreAuthorize` on the real service; security annotations are not intercepted in the test context or are bypassed by self-invocation.

### 46.3. Fix

- Test `@EnableMethodSecurity` and the service bean/proxy in an integration context.
- Use a fake repository but **real tenant policy and service**.
- Test Alpha token + Beta document ID is denied even though route scope is sufficient.
- Assert repository query tenant predicate and zero unauthorized side effects.
- Test self-invocation/async execution paths.

### 46.4. Lesson

**Service method authorization is only proven when the actual advised method executes through the Spring proxy in tests.**

## 47. Case study F — POST 403 due to CSRF while team thinks scope guards well

### 47.1. Scenario

Security configuration still has CSRF enabled. Test:

```java
mockMvc.perform(post("/api/documents")
    .with(opaqueToken().authorities(
        new SimpleGrantedAuthority("SCOPE_documents:read")
    )))
    .andExpect(status().isForbidden());
```

The test passes, yet a request carrying write scope also gets 403 due to CSRF, while another production path bypassing CSRF has a loose scope policy.

### 47.2. Root cause

The test only checks HTTP status without knowing **which filter** denied. It does not prove the route requires `documents:write`.

### 47.3. Fix

If the architecture is cookie-auth with CSRF, include `.with(csrf())` in scope tests; run CSRF negative tests separately. If the API is truly stateless Bearer-only, configure CSRF per architecture and test accordingly. Verify service interactions and authority variants.

### 47.4. Lesson

**A right 403 does not necessarily come from the authorization condition you intended to test.**

## 48. Case study G — Cache expired yet mock principal still returns 200

### 48.1. Scenario

The team wants to test an expired token:

```java
mockMvc.perform(get("/api/documents/42")
    .with(opaqueToken()
        .attributes(a -> a.put("exp", 1L))
        .authorities(
            new SimpleGrantedAuthority("SCOPE_documents:read")
        )))
    .andExpect(status().isOk());
```

A reviewer sees the test pass and says “Spring ignores `exp`”. In production the real custom introspector has an expiry guard, yet a cache TTL bug might remain untested.

### 48.2. Issue

`opaqueToken()` injects authentication post-validation and does not promise to check `exp` automatically. The test above is not at the token expiry validation layer.

### 48.3. Fix

- Unit test validator/cache fixed deadlines using a fake `Clock`.
- Raw Bearer + fake AS `exp` in the past.
- End-to-end synthetic revocation tests.
- Assert TTL does not reset on L2→L1 promotion.
- Check in-flight stale writes do not override tombstones.

### 48.4. Lesson

**Credential expiry/revocation must be tested where verified authentication state originates, not on an already-authenticated fake principal.**

## 49. Case study H — Sender-bound token accepted because tests only use mock Bearer

### 49.1. Scenario

AS issues a DPoP-bound access token. Resource Server wants to check DPoP proof on every request, yet one code path only uses the cached introspection principal. All tests use `with(opaqueToken())`, so none test the proof header, `ath`, or replayed `jti`.

### 49.2. Risk

An attacker with a raw token can replay it without possessing the DPoP private key. With mTLS-bound tokens, Client certificate binding can also be skipped when gateway forwarding is misconfigured.

### 49.3. Fix

- Unit tests for DPoP proof parser, signature, `htm`/`htu`/`ath`/`jti`/nonce.
- Raw HTTP integration with the configured DPoP-auth flow.
- Embedded-server/gateway TLS tests for certificate forwarding/trust.
- Negative cases for missing proof, wrong method/URI, replay, and wrong cert.
- Do not downgrade sender-bound tokens to ordinary Bearer when proof is missing.

### 49.4. Lesson

**A mock principal only proves permissions once authenticated; sender proof is an independent piece of evidence for the current request.**

## 50. Runbook when MockMvc security tests are green yet production fails

### Step 1 — Identify what question each test actually answers

Classify tests into `mock principal authorization`, `raw Bearer + mocked introspector`, `raw Bearer + HTTP fake AS`, `E2E/proxy/TLS`. If reports only contain `opaqueToken()` tests, real introspection cannot yet be claimed tested.

### Step 2 — Check security filters in the test context

Look for `@AutoConfigureMockMvc(addFilters=false)`, `standaloneSetup`, missing `springSecurity()`, global `@WithMockUser`, mocked `SecurityFilterChain`, or `permitAll` test profiles. Run a no-token GET test; protected routes must reject.

### Step 3 — Check the raw Bearer header path

Send `Authorization: Bearer synthetic-valid` via MockMvc. Verify `OpaqueTokenIntrospector.introspect("synthetic-valid")` is invoked. If not, inspect request matchers, filter chain order, and authentication manager.

### Step 4 — Check that the right introspector bean is used

If production has a custom `OpaqueTokenIntrospector`, Boot properties might not affect it. Check bean wiring/mocked decorator vs delegate; do not assume default auto-configuration applies when a custom bean exists.

### Step 5 — Compare AS HTTP status with RS HTTP status

Fake AS `HTTP 200 {"active":false}` must lead to RS credential rejection. AS HTTP 401 caller credential is not an expired user token. AS 429/503/timeout must not be negative-cached as inactive.

### Step 6 — Check scope authority mapper

Does AS scope `documents:read` become `SCOPE_documents:read`? Does a custom mapper/claim parser accidentally grant `ROLE_ADMIN` or merge tenant scopes? Test READ/WRITE and exact matching.

### Step 7 — Check issuer/audience/token type

AS active=true is not enough. Send synthetic wrong audience/wrong issuer/refresh token, verify validator denies; do not rely on `opaqueToken()` tests that already inject a principal.

### Step 8 — Check tenant/object ACL

Test Alpha token on Beta, Beta document ID on Alpha path, membership removal, object owner/private ACL. Verify repository tenant predicates, not just HTTP status.

### Step 9 — Check `@EnableMethodSecurity` and proxies

If method policy is `@PreAuthorize`, ensure the test context has the real bean/proxy and calls through Spring. `@MockitoBean` on a service can mask internal method security.

### Step 10 — Distinguish CSRF/CORS

POST 403 may come from CSRF before scope. CORS preflight OPTIONS returning 401 can stop browsers from calling the real API; test according to the proper stateless Bearer/cookie architecture.

### Step 11 — Check cache, expiry, revocation

Cache snapshots need fixed deadlines below token `exp` and the revocation budget; tombstones must beat stale active writes. Test with fake Clock/AS revocation/concurrency, not just adding an `exp` attribute in `opaqueToken()`.

### Step 12 — Check AS outage mapping

If AS times out, RS must fail closed without creating a principal or negative-caching the token as revoked. If the contract wants 503, verify failure translation sits in the authentication filter/provider path rather than only MVC ControllerAdvice.

### Step 13 — Check Client refresh/retry

Client 401 invalid_token may perform bounded refresh; 403 insufficient_scope must not auto-refresh. With refresh rotation use single-flight, and with POST idempotency avoid duplicate side effects.

### Step 14 — Check proxy, TLS, and network outside MockMvc

If backend tests are green yet production browsers/proxies fail to send the Authorization header, embedded-server/gateway E2E, certificate forwarding/mTLS, and CORS tests are needed. MockMvc does not simulate physical networks.

### Step 15 — Check secrets/log privacy

Do not print raw tokens, RS Client secrets, full introspection responses, or subject/tenant PII. Fake AS request journals/test failures need redaction if test fixtures contain sensitive data.

### Step 16 — Record regressions and re-tier the test suite

Add reproducible negative cases, name according to the tested boundary, tag owner/version/dependency. CI fast tests + HTTP wire contract tests + selected E2E/chaos; do not skip security assertions to “fix flaky tests”.

## 51. Code review and test review checklist

### 51.1. Test setup and framework

1. Is `spring-security-test` major/minor compatible with the app's Spring Security?
2. Do `@SpringBootTest`/`@WebMvcTest` match the scope of the test?
3. Does MockMvc actually have the Spring Security filter chain registered?
4. Is `addFilters=false` avoided for proving Bearer authentication?
5. Is `standaloneSetup` without Spring Security integration avoided as security evidence?
6. Is there a negative test on a protected route without a token?
7. Are valid and invalid scopes tested on the same route?
8. Is `denyAll` fallback tested for unknown methods/routes?
9. If multiple `SecurityFilterChain` exist, are `@Order`/`securityMatcher` tested?
10. Is `@EnableMethodSecurity` loaded when needed?
11. Do `@PreAuthorize` tests run a real proxied service, not just a mocked service?
12. Is there no accidental `@WithMockUser`/`@WithSecurityContext` attaching a global principal?
13. Is `@MockitoBean` vs `@MockBean` compatible with dependency version?
14. Are cache/mocks reset between tests; are parallel tests deterministic?
15. Does test code avoid depending on test ordering/real clock sleeps?

### 51.2. Mock principal and scope authorization

16. Is `opaqueToken()` clearly described as mock authentication, not AS introspection?
17. Are authorities explicitly set to match `SCOPE_...`?
18. Do tests avoid merely changing the `scope` attribute and assuming authorities update automatically?
19. Is `ROLE_` vs `SCOPE_` tested so they are not confused?
20. Is a read token tested not to write/delete?
21. Are Tenant ID/subject/client ID in the principal synthetic with proper semantics?
22. Are there object ACL/ownership negative tests even with valid scope?
23. Are Client Credentials tested without assuming user `sub`?
24. Is a mock `exp` attribute not treated as expiry validation?
25. Do controller tests returning 200 have genuinely valid stubbed service/document data?

### 51.3. Raw bearer/introspection HTTP

26. Are there raw `Authorization: Bearer T` tests passing through real filter/provider?
27. Is `OpaqueTokenIntrospector` verified to be called with synthetic T?
28. Is there a fake AS HTTP wire test for form-urlencoded `token` and RS caller auth?
29. Is AS `HTTP 200 {"active":false}` → RS 401 tested?
30. Is AS `HTTP 200 {"active":true}` → scope mapping tested?
31. Is AS HTTP 401/403 caller auth ≠ user token inactive tested?
32. Is AS HTTP 429/503/timeout fail-closed tested?
33. Is there a strict parser test for String/missing/null `active`?
34. Is AS introspection endpoint URI from trusted config, not Client-controlled?
35. Is there a test for no untrusted redirects/token exfiltration?
36. Are wrong issuer/audience/type tested?
37. Are HTTP status + `WWW-Authenticate` verified for 401/403?
38. Is fake HTTP AS test not used to claim production TLS was verified?
39. Are malformed/multiple Bearer mechanisms and header size tested?
40. Is RS HTTP 401 distinguished from AS HTTP 401 in observability?

### 51.4. Lifecycle, cache, and resilience

41. Is token expiry `now >= exp` tested using a fake Clock?
42. Does a cached snapshot have an absolute `cacheNotAfter` that does not reset?
43. Does a known revoke/tombstone beat cached `active=true`?
44. Is stale in-flight active write after revoke fenced?
45. Does negative cache only store AS confirmed inactive, not AS outages?
46. Do cache key/trust policies include appropriate issuer/audience/tenant context?
47. Are AS call count/negative cache admission/single-flight checked?
48. Do critical routes have fresh-only policy if needed?
49. Does AS outage on cache miss fail closed without creating a principal?
50. Is there a revocation SLO test across multiple RS nodes/regions when needed?

### 51.5. Browser, sender proof, operations

51. Are CSRF tests separated from scope tests per cookie/Bearer architecture?
52. Is CORS preflight tested for allowed/disallowed origins?
53. Is there an embedded-server/proxy test for Authorization header forwarding?
54. For DPoP/mTLS, are request-specific proof/certificate tests separated?
55. Are sender-bound tokens not downgraded to ordinary Bearer when proof is missing?
56. Does Client 401 refresh have bounded retry and single-flight?
57. Does Client 403 insufficient_scope avoid infinite refreshes?
58. Are business writes not retried without idempotency guarantees?
59. Are test fake tokens absent from production logs/metric labels?
60. Does CI tier fast/contract/E2E and report coverage truthfully?

### 51.6. Test acceptance rules

**Do not mark PASS merely because the “expected status code matches”.** Verify whether:

- The status was emitted by the right security control?
- The principal was created from verified evidence or a mock?
- The controller/service/DB performed any forbidden operation?
- The expected AS/introspector call path was actually used?
- Tokens/credentials were exposed in responses or logs?

## 52. Self-check questions and answers

**1. Does `opaqueToken()` send an HTTP request to the Authorization Server?**  
No. It creates a mock authentication for MockMvc, without calling AS introspection.

**2. Why does a `with(opaqueToken())` test still pass when production `introspection-uri` is wrong?**  
Because the test injects the principal, bypassing AS transport, Client auth, and JSON parser.

**3. How to prove `BearerTokenAuthenticationFilter` receives the raw header?**  
Send `Authorization: Bearer synthetic-token` through MockMvc with the full filter chain, and verify the introspector is called with that token.

**4. Does a mocked introspector verify HTTP Basic caller authentication to the AS?**  
No. That requires a real HTTP introspector pointing to a fake AS or an HTTP integration suite.

**5. What is `@WebMvcTest` suitable for?**  
Fast controller/MVC slices with imported security config and mocked collaborators; not equivalent to a full application context.

**6. What is `@SpringBootTest` + `@AutoConfigureMockMvc` suitable for?**  
Testing real security filters/provider wiring, multi-bean integration, and the raw Bearer request path.

**7. Is `addFilters=false` valid for proving authentication?**  
No, because it removes the filters.

**8. Does `standaloneSetup` automatically run full security filters?**  
Not by default; it requires configuring security integration or using webAppContextSetup + `springSecurity()`.

**9. What authority does `scope=documents:read` usually become?**  
`SCOPE_documents:read`, depending on custom mappers; do not use `ROLE_documents:read` unless policy requires it.

**10. Does changing only the `scope` principal attribute guarantee changing authorities?**  
No. Set `opaqueToken().authorities(...)` explicitly and test the actual mapper separately.

**11. Why does `@WithMockUser` not replace `opaqueToken()`?**  
It mocks user authentication rather than an OAuth2 opaque bearer principal.

**12. What status is expected when a token is missing on a protected GET?**  
Usually 401 Bearer challenge, without automatically attaching `invalid_token` when no credentials are present.

**13. Active token with read scope only, calling POST write?**  
Typically 403 `insufficient_scope`, provided CSRF/other policies were not an earlier denial reason.

**14. Why is a lone 403 insufficient to prove scope policy?**  
CSRF, object ACL, and method authorization can also return 403. Verify reason, fixture, and zero side effects.

**15. Is AS HTTP 200 `{"active":false}` an authentication success?**  
No. HTTP success of introspection is not an active token. RS rejects.

**16. Does AS HTTP 401 mean the user access token expired?**  
No. RS Client credentials/permissions may be wrong; do not negative-cache the token.

**17. Can an AS timeout on a cache miss be given a fake principal?**  
No. Fail closed, using the configured availability mapping.

**18. Can AS HTTP 200 `"active":"true"` be treated as active=true?**  
Not under a strict RFC 7662 Boolean contract; test malformed JSON.

**19. Why shouldn't a JWT parser be used to read an opaque token?**  
An opaque handle is not required to have JWT structure, so the RS normally introspects via the AS.

**20. Does setting an expired `exp` in `opaqueToken()` cause the filter to reject automatically?**  
Not guaranteed, because the principal is already mocked post-validation; test validator/caching separately.

**21. Why must wrong audience be tested at the introspector?**  
`opaqueToken()` can bypass audience verification prior to principal creation.

**22. Can `@PreAuthorize` be skipped when the service is mocked?**  
Yes. Test the real proxied service/method security in a context with `@EnableMethodSecurity` enabled.

**23. Does MockMvc verify a real mTLS handshake?**  
No. Separate embedded-server/proxy/TLS tests are needed.

**24. Does `opaqueToken()` automatically check DPoP proof per request?**  
No. DPoP/mTLS sender constraints have their own verification layer.

**25. Why must business side effects be asserted to equal 0 on denial?**  
An endpoint might already write data before returning an error; status 403 does not guarantee no mutation.

**26. Should the Client refresh on every 401 infinitely?**  
No. Base it on Bearer challenge/grant policy, bounding retries and single-flight refresh rotation.

**27. Does 403 insufficient_scope resolve itself by refreshing the token?**  
No. Appropriate authorize/consent/role policy is needed; refresh does not escalate scope by itself.

**28. Does a high cache hit rate prove revocation is safe?**  
No. SLO, tombstones, fixed expiry, and synthetic revoke probes are needed.

**29. What if the fake AS receives 0 HTTP calls despite RS returning 200 in a raw-header test?**  
Check wrong bean/mock/cache/filter bypass. The test has not yet proven the HTTP contract.

**30. What is the most important rule when testing MockMvc Bearer?**  
**State precisely which security boundary is mocked and which boundary was actually tested.**

## 53. Hands-on labs by level

### 53.1. Lab A — Scope tests using `opaqueToken()`

Create a GET/POST Documents API with `SCOPE_documents:read/write`. Test read allowed, write missing scope denied, no token denied. Assert service no-interaction on failure.

### 53.2. Lab B — Raw Bearer and mocked introspector

Use `@SpringBootTest`/`@AutoConfigureMockMvc`, mock `OpaqueTokenIntrospector` returning `DefaultOAuth2AuthenticatedPrincipal` for synthetic tokens. Send raw `Authorization`, verify the exact token is passed to `introspect`.

### 53.3. Lab C — AS inactive and AS caller HTTP 401

Use fake AS: `HTTP 200 {"active":false}` for synthetic inactive, HTTP 401 for wrong RS Client secret. Test the two distinct error classes; do not negative-cache caller auth failures.

### 53.4. Lab D — Bearer challenge

Test missing token, invalid token, insufficient scope. Assert `WWW-Authenticate` and status per RFC6750/config. Error description contains no token or PII.

### 53.5. Lab E — Audience validator

Write `AudienceCheckingIntrospector`; test wrong aud in unit test, then raw Bearer with fake AS active=true wrong aud and the real decorator bean. Do not use `opaqueToken()` tests as proof the validator was called.

### 53.6. Lab F — Cross-tenant object authorization

Alpha principal with read scope, Beta document ID passed into Alpha route. Assert 403/safe 404, tenant-scoped database query, and no data leakage.

### 53.7. Lab G — Method security proxy

`@PreAuthorize` on service, enable `@EnableMethodSecurity`, invoke real bean via Spring proxy. Test insufficient permissions with real service and fake repository, without mocking the service being validated.

### 53.8. Lab H — CSRF vs scope

With CSRF enabled, POST with write scope but missing CSRF can return 403. Add `.with(csrf())` to prove scope policy separately; keep CSRF enabled if the architecture uses cookie auth.

### 53.9. Lab I — Expiry/revoke cache

Use injected `Clock`, test `now>=exp`, `now>=cacheNotAfter`, revocation tombstones, and stale in-flight responses. Do not extend cache deadlines after AS timeout.

### 53.10. Lab J — WireMock HTTP contract

Fake AS returns `active=true`, `active=false`, malformed, AS 401, 429, 503. Assert form-urlencoded body, Basic caller credentials, bounded HTTP attempts, and error classification.

### 53.11. Lab K — DPoP/mTLS

Test proof-missing, wrong `ath`/`htm`/`htu`, replayed `jti`/nonce, and wrong client certificate. Do not treat mock principal `opaqueToken()` as a sender proof test.

### 53.12. Lab L — CI coverage by trust boundary

PR fast suite: `opaqueToken()` + raw-header mocked introspector. Security-module suite: fake AS HTTP contract. Release suite: embedded-server/proxy/TLS/revocation concurrency and privacy scans. Report **which path is real, which path is mocked**.

## 54. References

- [Spring Security Reference — Testing OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()`, `jwt()`, and authorities/attributes.
- [Spring Security Reference — MockMvc Setup](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/setup.html): `springSecurity()` and MockMvc integration.
- [Spring Security Reference — Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector` and Resource Server.
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer request processing.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `SecurityFilterChain` and filters.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): scope/route policy.
- [Spring Security Reference — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity`/`@PreAuthorize`.
- [Spring Boot Reference — Testing Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): `@SpringBootTest`, `@WebMvcTest`/MockMvc.
- [Spring Framework — Test Bean Overrides](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/bean-overriding.html): `@MockitoBean` and test beans.
- [WireMock Documentation](https://wiremock.org/docs/): HTTP stubs, verification, dynamic ports.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): Boolean `active`, optional metadata, and caller authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `WWW-Authenticate`, `invalid_request`/`invalid_token`/`insufficient_scope`.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): scope, grants, AS/RS/Client.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke/propagation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): audience constraints.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT comparison.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): security, refresh rotation and access-token constraints.
- [RFC 8705 — OAuth 2.0 Mutual-TLS](https://www.rfc-editor.org/rfc/rfc8705): mTLS-bound tokens.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof/replay.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): object/tenant isolation.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, default deny.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): token and PII redaction.

**Limitations:** Snippets/metric names serve as learning materials and test fixtures; they are not compiled implementations in this repository. API constructors, `@MockitoBean`, WireMock class/HTTP mappings, and Spring versions must be checked against actual dependencies. `opaqueToken()` does not automatically produce AS HTTP introspection, expiry/revocation, DPoP proof, or TLS validation.

## 55. Conclusion: MockMvc must prove the right part of Bearer security

To test a Spring Security Resource Server using **OAuth 2.0 opaque access tokens**:

1. **Fast authorization suite:** `with(opaqueToken())` mocks a verified principal, declares exact `SCOPE_...` authorities and attributes, and checks routes, method security, and tenant/object ACLs.
2. **Raw Bearer suite:** Sends `Authorization: Bearer T` through the real `SecurityFilterChain` and mocked `OpaqueTokenIntrospector`, checking parser/filter/provider, authenticated principal, HTTP 401/403/`WWW-Authenticate`.
3. **AS HTTP contract suite:** Points the actual introspector/HTTP client to a fake AS, checking POST form, RS caller credential, `active=true/false`, malformed JSON, AS 401/429/5xx/timeout, and fail-closed.
4. **Lifecycle suite:** Fake Clock, `exp`, immutable cache TTL, revoke/tombstones, stale-write fencing, single-flight, AS outage/recovery, and revocation SLO.
5. **External trust-boundary suite:** Embedded-server/browser/gateway/TLS/mTLS/DPoP tests, since in-process MockMvc does not replace testing the real network/proxy/security edge.
6. **Assert more than status:** Check denial reasons, introspector calls, authority/tenant/object policy, and **no business side effects** when blocked.
7. **Honesty about coverage:** Name tests by mock vs real path; do not drop filters, do not use production secrets, and do not equate `opaqueToken()` tests with introspection validation.

**A good MockMvc suite does more than prove “a request with a fake principal returns 200”. It must work together with raw Bearer and AS contract tests to ensure access tokens are accepted only with trustworthy verification evidence, and any unauthorized or unverifiable request is safely rejected.**
