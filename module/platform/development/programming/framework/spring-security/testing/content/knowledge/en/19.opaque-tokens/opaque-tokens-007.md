# Handling active=false, Missing Scopes, or Missing Required Data

When an API uses an **opaque access token**, the token string is just an identifier that the Resource Server usually cannot decode on its own to learn the user, permissions, or expiration. Instead, the API sends the token to the Authorization Server's **introspection endpoint** to receive the result: whether the token is still active, who it belongs to, and which scopes were granted.

This lesson belongs to the **Opaque token** chapter of the **SPRING_SECURITY_TESTING** module. The focus is verifying real authentication, authorization, and HTTP protection using Spring Security on Servlet with **MockMvc** and `spring-security-test`; the end of the lesson contrasts this with testing on Reactive using **WebTestClient**. We will distinguish three scenarios that can easily be confused:

1. Introspection returns `{"active":false}`: the token is **not authenticated**.
2. Introspection returns `{"active":true}` but **lacks the required scope**: the token may be authenticated, yet **not authorized** for a given endpoint.
3. Introspection returns `{"active":true}` but **lacks information required by the application**, such as `tenant_id` or `sub`: we must distinguish optional standard fields from additional API validation policies.

The goal is to test allowed and denied cases along the exact `Authorization: Bearer ...` path, without guessing from a single status code.

## 1. Opaque tokens and introspection responses

A request typically involves two separate HTTP legs:

```text
Client                         Resource Server                  Authorization Server
  |                                   |                                    |
  | GET /api/orders                   |                                    |
  | Authorization: Bearer opa-123     |                                    |
  |---------------------------------->|                                    |
  |                                   | POST /oauth2/introspect            |
  |                                   | token=opa-123                       |
  |                                   |----------------------------------->|
  |                                   |            {"active":true,...}     |
  |                                   |<-----------------------------------|
  |              200 / 403 / 401      |                                    |
  |<----------------------------------|                                    |
```

Introspection typically sends the token in an `application/x-www-form-urlencoded` body; the Resource Server authenticates to the Authorization Server using the configured mechanism, such as HTTP Basic with a client ID and client secret. Never expose this client secret to the browser.

Example of a **valid** introspection response per RFC 7662:

```json
{
  "active": true,
  "sub": "alice",
  "client_id": "web-client",
  "scope": "orders:read profile:read",
  "exp": 1893456000
}
```

And a response for a token that is no longer active:

```json
{
  "active": false
}
```

**Key distinction:** HTTP `200 OK` from the **introspection endpoint** only means the Authorization Server successfully answered the introspection request. A body with `active:false` still indicates the token is invalid; the Resource Server must reject that bearer token. Never infer `API HTTP 200` from `introspection HTTP 200`.

Per RFC 7662, `active` is the required boolean in a successful introspection response. Fields like `scope`, `client_id`, `username`, `token_type`, `exp`, `iat`, `nbf`, `sub`, `aud`, and `iss` are supplemental and may be absent depending on the token type and provider. By specification, `scope` is a **space-separated string of scopes**, such as `"orders:read profile:read"`.

### Expected behavior matrix

Suppose the API has `GET /api/profile` requiring only authentication and `GET /api/orders` requiring `SCOPE_orders:read`:

| Introspection response | `/api/profile` | `/api/orders` | Explanation |
| --- | --- | --- | --- |
| `{"active":false}` | 401 | 401 | Token is not authenticated |
| `{"active":true,"sub":"alice"}` | 200 | 403 | Authenticated, but missing `orders:read` |
| `{"active":true,"sub":"alice","scope":"orders:read"}` | 200 | 200 | Has the required permission |
| `{"active":true,"sub":"alice","scope":"profile:read"}` | 200 | 403 | Has another scope, not `orders:read` |
| `{"active":true}` | Depends on introspector and identity contract | Depends on introspector/permissions | Do not assume missing every optional field yields 401 |
| `{"active":true,"sub":"alice"}`, but API **requires** `tenant_id` | Rejected **if the API installs a custom check** | Rejected **if the API installs a custom check** | `tenant_id` is an application rule, not a required RFC 7662 field |

The 401/403 codes above assume the default HTTP bearer security chain and endpoints configured as shown. In real applications, custom handlers or rules may alter error responses; tests must match the product's actual HTTP contract.

## 2. Three verification layers that should not be conflated

```mermaid
flowchart TD
    A["GET /api/orders with Bearer token"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["OpaqueTokenAuthenticationProvider calls OpaqueTokenIntrospector"]
    C --> D{"Introspection confirms active=true?"}
    D -- "No" --> E["401: no valid authentication"]
    D -- "Yes" --> F["Build OAuth2AuthenticatedPrincipal and authorities"]
    F --> G{"Has SCOPE_orders:read?"}
    G -- "No" --> H["403: authenticated, missing permission"]
    G -- "Yes" --> I["200: endpoint is called"]
```

Keep three responsibilities separate:

- **Authentication:** whether the token is accepted by the Authorization Server. `active=false` is an authentication failure, typically returning 401.
- **Authorization:** whether the authenticated principal holds the required authority. `active=true` without `SCOPE_orders:read` typically leads to 403 on an endpoint requiring that scope.
- **Business data constraints:** whether the application requires `tenant_id`, `account_id`, `sub`, or `aud`. Fields optional by RFC may be mandatory by **API policy**; validate explicitly at the right layer and fail closed safely when required data is missing.

A plain `.authenticated()` rule **does not require any specific scope**. To reject an `active=true` token missing a scope, the endpoint must enforce a permission constraint such as `.hasAuthority("SCOPE_orders:read")`.

## 3. Configuring a Resource Server on Servlet

With Spring Boot 3.x, use the appropriate dependencies:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")

    // Test-only: simulate the introspection endpoint over local HTTP.
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
```

Illustrative configuration when connecting to a real Authorization Server:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: resource-api
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
```

This is an opaque-token configuration; do not use `jwt.issuer-uri` assuming an opaque token carries self-decodable claims. In production, store client secrets using proper secret management, use HTTPS, and configure the exact provided introspection endpoint. The tests in the next section **override the URI with a local HTTP server**, rather than calling `auth.example.test`.

Example `SecurityFilterChain` and controller:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@Configuration
class OpaqueSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(HttpMethod.GET, "/api/orders")
                    .hasAuthority("SCOPE_orders:read")
                .requestMatchers(HttpMethod.GET, "/api/profile")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(Customizer.withDefaults()))
            .build();
    }
}

@RestController
class ApiController {

    @GetMapping("/api/orders")
    String orders() {
        return "orders";
    }

    @GetMapping("/api/profile")
    String profile() {
        return "profile";
    }
}
```

With the default introspector, scopes returned in the `scope` attribute are typically mapped to `GrantedAuthority` instances prefixed with `SCOPE_`. For example, `"orders:read profile:read"` provides `SCOPE_orders:read` and `SCOPE_profile:read`. Without `scope`, no order-reading permission is generated automatically.

## 4. Testing real HTTP introspection with MockMvc

The goal is to preserve the real path from the `Authorization` header through `BearerTokenAuthenticationFilter` to `OpaqueTokenIntrospector`. We mock **only the Authorization Server** using `MockWebServer`; Spring Security still sends the HTTP introspection request and parses the returned JSON itself. This differs from pre-populating a principal via `spring-security-test`'s `opaqueToken()`.

The example assumes the project has a `@SpringBootApplication` scanning the classes from section 3. The following test uses JUnit 5, Spring Boot 3.x, and a loopback HTTP server:

```java
import java.io.IOException;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OpaqueIntrospectionHttpTests {

    private static final MockWebServer introspectionServer = startServer();

    @Autowired
    MockMvc mvc;

    private static MockWebServer startServer() {
        try {
            MockWebServer server = new MockWebServer();
            server.start();
            return server;
        } catch (IOException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    @DynamicPropertySource
    static void introspectionProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
            () -> introspectionServer.url("/introspect").toString());
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-id",
            () -> "resource-api-test");
        registry.add(
            "spring.security.oauth2.resourceserver.opaquetoken.client-secret",
            () -> "local-test-secret");
    }

    @AfterAll
    static void shutdown() throws IOException {
        introspectionServer.shutdown();
    }

    private static void reply(String responseJson) {
        introspectionServer.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody(responseJson));
    }

    @Test
    void inactiveTokenReturns401EvenThoughIntrospectionHttpReturns200()
            throws Exception {
        reply("""
            {"active":false}
            """);

        mvc.perform(get("/api/profile")
                .header(HttpHeaders.AUTHORIZATION, "Bearer inactive-token"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void activeTokenWithoutScopeCannotReadProtectedOrders()
            throws Exception {
        reply("""
            {"active":true,"sub":"alice"}
            """);

        mvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer no-scope-token"))
            .andExpect(status().isForbidden());
    }

    @Test
    void activeTokenWithoutScopeStillPassesAuthenticatedOnlyRoute()
            throws Exception {
        reply("""
            {"active":true,"sub":"alice"}
            """);

        mvc.perform(get("/api/profile")
                .header(HttpHeaders.AUTHORIZATION, "Bearer no-scope-token"))
            .andExpect(status().isOk())
            .andExpect(content().string("profile"));
    }

    @Test
    void activeTokenWithRequiredScopeCanReadOrders()
            throws Exception {
        reply("""
            {"active":true,"sub":"alice","scope":"orders:read"}
            """);

        mvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer read-token"))
            .andExpect(status().isOk())
            .andExpect(content().string("orders"));
    }

    @Test
    void otherScopeDoesNotGrantOrdersRead()
            throws Exception {
        reply("""
            {"active":true,"sub":"alice","scope":"profile:read"}
            """);

        mvc.perform(get("/api/orders")
                .header(HttpHeaders.AUTHORIZATION, "Bearer other-scope-token"))
            .andExpect(status().isForbidden());
    }
}
```

Each test enqueues exactly **one response** in the HTTP mock server queue and triggers exactly **one request** through introspection. This example suits sequential test execution; when running tests in parallel, isolate the server/fixture per test or synchronize so responses are not swapped between test cases.

### Why are these assertions meaningful?

1. **`inactiveTokenReturns401EvenThoughIntrospectionHttpReturns200`:** the mock Authorization Server returns HTTP 200 with body `active=false`. Spring Security must reject the bearer token, so the Resource Server returns 401.
2. **`activeTokenWithoutScopeCannotReadProtectedOrders`:** introspection states the token is active, but the principal lacks `SCOPE_orders:read`. Spring Security passes authentication and blocks at authorization, returning 403.
3. **`activeTokenWithoutScopeStillPassesAuthenticatedOnlyRoute`:** the same under-scoped token still reaches an endpoint requiring only `authenticated()`; this clearly proves **missing scope does not mean inactive token**.
4. **`activeTokenWithRequiredScopeCanReadOrders`:** both authentication and authorization succeed.
5. **`otherScopeDoesNotGrantOrdersRead`:** a valid scope with a different name cannot substitute for the required scope.

In products with customized scope mapping, inspect the actual authorities and adjust assertions to match the application's contract. Never assume the string `"orders:read"` is a role or an unprefixed authority if the default configuration produces `SCOPE_orders:read`.

### Verifying the introspection request was sent

If you want stronger verification of the HTTP exchange, you can inspect the request received by the mock server:

```java
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.RecordedRequest;

RecordedRequest captured =
    introspectionServer.takeRequest(1, TimeUnit.SECONDS);

assertThat(captured).isNotNull();
assertThat(captured.getPath()).isEqualTo("/introspect");
assertThat(captured.getBody().readUtf8())
    .contains("token=inactive-token");
```

Place this snippet after the MockMvc call in an appropriate test, adding static import `org.assertj.core.api.Assertions.assertThat`. The token may be URL-encoded in the body; for `inactive-token` as in the example, the string remains easy to spot. If you want to verify HTTP Basic, inspect the `Authorization` header of the **introspection request to the mock server** without logging client secrets.

## 5. Missing data: distinguishing protocol standard from API contract

This is an area where tests are very easy to write incorrectly. In RFC 7662, `active` is the core field; `sub`, `scope`, and `tenant_id` **are not universally mandatory fields** for every token type. Service-to-service tokens may have `client_id` without an end user in `sub`. `tenant_id` is an application-specific claim, not an RFC-mandated field.

There are three groups to handle differently:

| Missing information | How to interpret | Testing rule |
| --- | --- | --- |
| `active` or `active` is not a valid boolean | Introspection response fails the minimum contract | Must not authenticate token as `active=true`; test error per library and policy |
| `scope` in an `active=true` response | May be a token granted no scopes | `authenticated()`-only endpoints may allow it; scope-protected endpoints must block it |
| `sub`, `tenant_id`, `aud`, or required app data | May be optional by protocol yet mandatory by business rules | Define a clear contract; if missing, add a validator and write tests for it |

**Do not blindly write a test claiming "`active=true` without `sub` is always 401"** when no corresponding check exists. Behavior depends on how the introspector builds the principal, how the Resource Server uses the identity, and application rules. An endpoint checking only authorities can behave differently from an endpoint requiring `sub` to query user data.

### Example: API requiring `tenant_id`

Suppose this is a multi-tenant API and the design requires every token accessing the API to have a non-blank `tenant_id`. We can **wrap the real introspector** to reject the token right after introspection succeeds but before creating the `Authentication`.

Example for Spring Security 6.x with `NimbusOpaqueTokenIntrospector`:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

@Configuration
class StrictIntrospectionConfig {

    @Bean
    OpaqueTokenIntrospector strictIntrospector(
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
            @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String clientSecret) {

        OpaqueTokenIntrospector delegate =
            new NimbusOpaqueTokenIntrospector(uri, clientId, clientSecret);

        return token -> {
            OAuth2AuthenticatedPrincipal principal = delegate.introspect(token);
            String tenantId = principal.getAttribute("tenant_id");

            if (tenantId == null || tenantId.isBlank()) {
                throw new BadOpaqueTokenException(
                    "Missing tenant_id required by this API");
            }
            return principal;
        };
    }
}
```

This configuration is an **alternative** to Boot's auto-configured introspector; do not define it alongside another `OpaqueTokenIntrospector` bean in the same scope without explicit bean selection. When declaring this bean in the test application, update the introspection fixtures of passing cases to include `"tenant_id":"tenant-a"`.

After adding the validator, you can write these test cases:

```java
@Test
void activeTokenMissingMandatoryTenantIsRejected() throws Exception {
    reply("""
        {"active":true,"sub":"alice","scope":"orders:read"}
        """);

    mvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer no-tenant-token"))
        .andExpect(status().isUnauthorized());
}

@Test
void tokenWithMandatoryTenantAndScopeIsAccepted() throws Exception {
    reply("""
        {
          "active": true,
          "sub": "alice",
          "scope": "orders:read",
          "tenant_id": "tenant-a"
        }
        """);

    mvc.perform(get("/api/orders")
            .header(HttpHeaders.AUTHORIZATION, "Bearer complete-token"))
        .andExpect(status().isOk());
}
```

These two tests only hold when the application activates `StrictIntrospectionConfig` or an equivalent setup. The purpose of `BadOpaqueTokenException` is to turn a data-contract violation into a token authentication failure. If the product treats a missing tenant as an **authorization** error or handles it per endpoint, design the matching rule and status instead of copying this snippet mechanically.

**Place rules close to the validated data source:** validation of `tenant_id`, `aud`, or `client_id` should occur before the application accesses sensitive resources. Never turn a missing value into a default tenant or treat a blank string as a valid tenant.

## 6. Why mocked `opaqueToken()` is not enough to prove `active=false`

`spring-security-test` provides the `opaqueToken()` post-processor to attach a principal and authorities to MockMvc's security context. It is a good tool for testing **authorization** without calling the Authorization Server:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.opaqueToken;

mvc.perform(get("/api/orders")
        .with(opaqueToken().authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read"))))
    .andExpect(status().isOk());
```

Crucially, this snippet can return 200 even though the real application would reject a bearer token with `active=false`, because `opaqueToken()` **skips sending the token to the introspection endpoint**. Likewise, `@WithMockUser` and `@WithSecurityContext` mock identities to test authorization, not introspection results.

Split tests into two clear goals:

- **Fast access-permission tests:** use `opaqueToken()` with specific authorities to verify `hasAuthority`, `hasRole`, URL rules, and method security.
- **Opaque token authentication tests:** send a real `Authorization: Bearer ...` header, return varied introspection JSON from an HTTP mock server, and verify 401, 403, and 200 statuses; add tests for timeouts, HTTP errors, and missing data if the application relies on them.

Do not name a test using `opaqueToken()` "inactive token is rejected"; this helper has no ability to verify `active=false` with an issuer.

## 7. Edge cases to test

| Case | Risk of superficial testing | Proper way to test |
| --- | --- | --- |
| Introspection returns 200 with `active=false` | Only asserting upstream HTTP 200 and assuming token is valid | Assert HTTP 401 from the Resource Server |
| Introspection returns `active=true` without `scope` | Always expecting 401, skipping authorization step | Assert 403 for scope-protected endpoints and 200 for authenticated-only endpoints |
| Introspection returns `active=true` with a different scope | Accepting any scope string | Check exact `SCOPE_<scope>` authority |
| Introspection missing `active` or wrong type | "Fail open" if only checking field presence | Ensure token is never authenticated as active |
| Introspection timeout / HTTP 5xx | Confusing provider outage with `active=false` | Verify error handling, monitoring, and HTTP contract separately; do not assume 401 for all system errors |
| Introspection missing `tenant_id` required by API | Reading null, using default tenant, accessing wrong data | Enable contract validator and assert rejection |
| Token has read scope, request requires write scope | Checking `authenticated()` only | Assert 403 against `SCOPE_orders:write` |
| Tests only call `opaqueToken()` | HTTP introspection never runs | Maintain an additional test suite using real bearer headers |

Be careful to distinguish an **invalid token** (`active=false`) from an **unavailable introspection service** (timeout, network error, HTTP 5xx). Both must avoid granting access without proof, though error reporting and operational observability do not have to be identical.

Introspection may be cached per application configuration. If caching is used, tests must control cache lifetime or use distinct tokens per case. Otherwise, a previously cached `active=true` token can make it look like a new `active=false` response was ignored, when the application never called introspection again.

## 8. Connection to Reactive and WebTestClient

On Spring WebFlux, the security concepts are equivalent, though the processing flow uses `SecurityWebFilterChain` and `ReactiveOpaqueTokenIntrospector`. `WebTestClient` is well suited for sending bearer tokens over test HTTP:

```java
// When WebTestClient is bound to the WebFlux application
// and ReactiveOpaqueTokenIntrospector is configured:
webTestClient.get()
    .uri("/api/orders")
    .headers(headers -> headers.setBearerAuth("no-scope-token"))
    .exchange()
    .expectStatus().isForbidden();
```

`mockOpaqueToken()` tests in Reactive also create a mocked authentication, useful for permission checks, but do not verify an `active=false` response from HTTP introspection. To verify remote introspection, configure `ReactiveOpaqueTokenIntrospector` to point to a mock HTTP server or use an equivalent fixture on the reactive stack.

With JWT it is different: the API can typically verify signatures and claims locally. With an opaque token, the API generally has to trust the **introspection** result (directly or through controlled caching). When comparing against OAuth2/OIDC, do not assume a JWT-shaped token and an opaque token follow the same authentication path.

## 9. Practice exercises

1. Run the `active=false` case and explain why the introspection endpoint returns HTTP 200 while the API returns HTTP 401.
2. Have `/api/profile` use `authenticated()` and `/api/orders` use `hasAuthority("SCOPE_orders:read")`. Return the same `active=true` response without `scope`, then compare 200 and 403.
3. Change `scope` to `"profile:read orders:write"`. Predict the result of GET `/api/orders`, then confirm with MockMvc.
4. Add `StrictIntrospectionConfig` requiring `tenant_id`. Write one test where missing tenant is rejected and one where matching tenant and scope are accepted.
5. Have introspection return `{"active":true,"scope":"orders:read"}` without `sub`. Observe the specific behavior of your introspector version, then determine whether the API actually requires `sub`.
6. Simulate the Authorization Server returning HTTP 503. Verify the application does not grant access without an authentication result; document how the application reports system errors.
7. Write an authorization test using `opaqueToken()`, then write a test for the same endpoint using a bearer token and HTTP mock server. State which layer each test verifies.

## 10. Takeaways

- **`active=false` is not a low-privilege token; it is an unauthenticated token.** The Resource Server rejects it even when HTTP introspection returns 200.
- **`active=true` does not mean all permissions.** Missing the required scope usually yields 403 on an authority-protected endpoint, while an endpoint requiring only `authenticated()` may still allow it.
- **Not every absent attribute is a protocol error.** Clearly distinguish data required by the RFC from data required by the business contract, and add validators accordingly.
- **Mocking authentication differs from testing introspection.** `opaqueToken()` and `@WithMockUser` help test authorization; verifying `active=false` for real requires going through the introspector with a bearer token.
- **Check the right source of the HTTP status.** HTTP 200 from the Authorization Server differs from HTTP 200 from the API; 401 for failed authentication differs from 403 for missing permissions.

In **SPRING_SECURITY_TESTING**, a meaningful opaque-token test suite needs to prove all three: **whether the token is accepted or rejected, which authorities the principal receives, and whether business-critical data is present**. Only by separating these three questions can you avoid accidentally granting access or wrongly rejecting valid users.
