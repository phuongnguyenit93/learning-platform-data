# Testing Introspection Success, Inactive Tokens, and Service Failures

An OAuth2 Resource Server may accept **opaque access tokens**: the client sends a bearer string that the Resource Server cannot decode locally like a JWT. To decide whether the token is valid, the application calls the Authorization Server's **token introspection endpoint**, receiving the `active` status and associated metadata. This flow introduces a critical security dependency: **the HTTP path from the application to the introspection service**.

This lesson belongs to the **Integrated Practice** chapter of the `SPRING_SECURITY_TESTING` module, where learners verify authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive stacks with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, mock JWT/OAuth2/OIDC helpers, and allow/deny scenarios. Our focus here is **three introspection outcomes that must be distinguished and tested independently**:

1. **Success:** introspection returns `active: true`, the Resource Server constructs an Authentication and checks scopes/authorities before executing business logic.
2. **Inactive token:** introspection returns `active: false`, the Resource Server rejects the request, and business logic does not run.
3. **Service failure:** the introspection endpoint returns 5xx, times out, is unreachable, or sends malformed responses. The Resource Server must **never grant access when token validity is unknown**, while observing and handling the operational failure per application contract.

> **Core principle:** "Introspection returned `active: false`" is a verdict about the **token**; "unable to reach or parse the introspection service" is a failure of **authentication infrastructure**. Both must fail closed, yet they must not be conflated in logging, alerting, retries, HTTP status mapping, or incident triage.

## 1. Understanding the Role of Token Introspection

In an OAuth2 Resource Server using opaque tokens, the general flow is:

```http
GET /api/reports/q4 HTTP/1.1
Host: resource-server.test
Authorization: Bearer opaque-token-value
```

The Resource Server does not guess token validity merely by inspecting string format. Instead, `opaqueToken()` configures Spring Security to extract the bearer credential and invoke `OpaqueTokenIntrospector` (Servlet) or `ReactiveOpaqueTokenIntrospector` (Reactive).

```mermaid
flowchart TD
    A["GET /api/reports/q4; Authorization: Bearer T"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["OpaqueTokenAuthenticationProvider"]
    C --> D["OpaqueTokenIntrospector.introspect(T)"]
    D --> E["POST introspection endpoint with client credentials"]
    E --> F{"Introspection result"}
    F -- "200, active=true" --> G["Create OAuth2AuthenticatedPrincipal + authorities"]
    G --> H{"Has SCOPE_reports.read?"}
    H -- Yes --> I["Controller/service: HTTP 200"]
    H -- No --> J["HTTP 403"]
    F -- "200, active=false" --> K["No valid Authentication created: typically HTTP 401"]
    F -- "HTTP 5xx / timeout / malformed JSON" --> L["Auth infrastructure failure: must not grant access"]
    L --> M["Config-dependent error path: do not assume same 503 as IdP"]
```

RFC 7662 introspection normally uses an **HTTP POST** with a form body carrying the `token` parameter. The Authorization Server also authenticates the **introspection client** via dedicated credentials/mechanisms; these are not the end user's username and password.

Example response for an active token:

```json
{
  "active": true,
  "sub": "alice",
  "client_id": "reports-client",
  "scope": "reports.read",
  "token_type": "Bearer"
}
```

Example response for an inactive token:

```json
{
  "active": false
}
```

An inactive response is not required to reveal whether the token expired, was revoked, was malformed, or lacked scopes. Test authors **must not require the Authorization Server to return `sub`/`scope` when `active=false`**. A secure Resource Server denies access whenever introspection fails to certify the token as active.

### Distinguishing Access Tokens from ID Tokens

Introspection in this lesson applies to **Bearer Access Tokens** received by the Resource Server via the `Authorization` header. It does not test `oauth2Login()`/`oidcLogin()` login flows, OIDC ID Token signatures, or local JWT decoding. Even a JWT-shaped string can be handled through introspection if configured that way; **the configured authentication mechanism**, not string length, determines which steps tests must exercise.

## 2. Three Test Layers, Three Different Claims

| Layer | What Does the Test Send? | Calls the App's Introspector? | Real HTTP to Introspection Stub? | What It Proves |
|---|---|---|---|---|
| **A.** `MockMvc.with(opaqueToken())` / `WebTestClient.mutateWith(mockOpaqueToken())` | Mock opaque-token Authentication attached to the request | **No** | **No** | Authorization and controllers **post-authentication**. |
| **B.** Bearer header + mocked `OpaqueTokenIntrospector` | Bearer token and stubbed interface response | **Yes, calls mock bean** | **No** | Bearer filter, authority mapping, behavior when introspector returns principal or throws. |
| **C.** Bearer header + real introspector + HTTP stub | Real request via `Authorization: Bearer ...` | **Yes, real bean** | **Yes** | POST introspection, client auth, `active` true/false, service errors, and HTTP authorization. |

**No single layer replaces the others.** Use A for rapid multi-scope matrices; B to simulate rare branches and inspect wiring; C to verify real wire protocol and fail-closed scenarios. A Layer A test passes even if the introspection URI is wrong, client secret is invalid, or the network is down, because A never invokes introspection.

### Which HTTP Statuses Should Be Expected?

| Condition in Default Chain | Common Resource Server HTTP Status | Meaning |
|---|---|---|
| Missing bearer token | **401** | No valid Authentication present. |
| `active=false` | **401** | Bearer token is invalid or no longer active. |
| `active=true` yet missing `SCOPE_reports.read` | **403** | Authenticated, but lacking required authority. |
| `active=true` and sufficient scope | **200** (or 2xx per endpoint) | Permitted; business logic returns result. |
| Introspection endpoint returns 503/timeout | **Depends on exception mapping** | Must not treat token as active; upstream 503 **does not automatically** become HTTP 503 to the client. |

With default Spring Security, missing/invalid bearer errors typically go through `BearerTokenAuthenticationEntryPoint`. For upstream outages, exceptions may travel through authentication failure handling or bubble up as server errors depending on the introspector, HTTP client, and custom exception handling. Write **dedicated tests for the HTTP error contract during auth service outages** rather than arbitrarily asserting `401` or `503` based on the Authorization Server's status.

## 3. Sample Servlet Application: Resource Server and Scoped Endpoint

Examples use Java 17+, Spring Boot 3.x / Spring Security 6.x with `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-test`, and `spring-security-test`.

### SecurityFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ReportResourceServerSecurity {
    @Bean
    SecurityFilterChain resourceServer(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(
                                HttpMethod.GET, "/api/reports/**")
                        .hasAuthority("SCOPE_reports.read")
                        .requestMatchers(
                                HttpMethod.GET, "/api/identity")
                        .authenticated()
                        .anyRequest().denyAll())
                .oauth2ResourceServer(oauth2 ->
                        oauth2.opaqueToken(Customizer.withDefaults()))
                .build();
    }
}
```

`hasAuthority("SCOPE_reports.read")` checks the exact authority string. Under the default introspector, the `scope` string in the response maps to `SCOPE_`-prefixed authorities. If your app customizes the introspector or converter, test the **production mapping** rather than pre-attaching the desired authority.

We use GET to avoid mixing in 403s from CSRF on writes. If the system includes POST/PUT/DELETE, add dedicated CSRF cases matching the Resource Server policy (especially for Bearer-only APIs not using cookie authentication).

### Controller and Observable Service

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

interface ReportReader {
    String read(String id);
}

@Service
class DefaultReportReader implements ReportReader {
    @Override
    public String read(String id) {
        return "report-" + id;
    }
}

record IdentityResponse(String subject, String clientId) {}

@RestController
class ReportController {
    private final ReportReader reader;

    ReportController(ReportReader reader) {
        this.reader = reader;
    }

    @GetMapping("/api/reports/{id}")
    String report(@PathVariable String id) {
        return reader.read(id);
    }

    @GetMapping("/api/identity")
    IdentityResponse identity(
            @AuthenticationPrincipal
            OAuth2AuthenticatedPrincipal principal) {
        return new IdentityResponse(
                principal.getAttribute("sub"),
                principal.getAttribute("client_id"));
    }
}
```

Here, the HTTP filter chain enforces report-read authorization **before** the controller calls `ReportReader`. Thus, tests can mock `ReportReader` to confirm unauthorized or inactive requests **never invoke business logic**. If permissions live in `@PreAuthorize` on the service itself, keep that service as a real bean so the method-security proxy is not bypassed.

`@AuthenticationPrincipal OAuth2AuthenticatedPrincipal` fits bearer opaque tokens after introspection; it will not bind a `@WithMockUser` mock principal the same way. Reading `sub`/`client_id` claims from the introspection response lets tests prove identity attributes actually flowed into the Authentication.

## 4. Configuring Introspection URI and Credentials

With Spring Boot OAuth2 Resource Server, the framework can auto-configure the introspector from properties:

```properties
spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=https://identity.example.test/oauth2/introspect
spring.security.oauth2.resourceserver.opaquetoken.client-id=reports-resource-server
spring.security.oauth2.resourceserver.opaquetoken.client-secret=REPLACE_WITH_SECRET_FROM_VAULT
```

This is an **illustrative configuration**, not a live URI or real credential for running tests. Production requires HTTPS and secure secret management. **Never point CI at a production introspection endpoint** to avoid network flakiness, real user data exposure, quotas, and leaking access tokens.

In integration tests, replace the URI with a **loopback HTTP stub** on a random port and use test-only client ID/secret values. The goal is to verify:

- The Resource Server sends a valid **HTTP POST** passing the token in the form body.
- The request sends the configured **client authentication** (e.g., Basic auth, not end-user credentials).
- `active:true` produces an Authentication; `active:false` is rejected.
- HTTP 5xx, timeouts, or malformed responses **never open access to business logic**.

## 5. Self-Contained HTTP Introspection Stub Using the JDK

To avoid needing an external Authorization Server, use JDK's `com.sun.net.httpserver.HttpServer` (`jdk.httpserver` module) as a lightweight HTTP fixture. You can swap it for WireMock or MockWebServer if your project already uses them.

```java
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

final class LocalIntrospectionServer implements AutoCloseable {

    record Reply(int status, String json) {}

    private final HttpServer server;
    private final AtomicReference<Reply> reply =
            new AtomicReference<>(new Reply(200, "{\"active\":false}"));
    private final AtomicInteger calls = new AtomicInteger();
    private final AtomicReference<String> method = new AtomicReference<>();
    private final AtomicReference<String> auth = new AtomicReference<>();
    private final AtomicReference<String> body = new AtomicReference<>();

    LocalIntrospectionServer() throws IOException {
        server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/introspect", exchange -> {
            calls.incrementAndGet();
            method.set(exchange.getRequestMethod());
            auth.set(exchange.getRequestHeaders()
                    .getFirst("Authorization"));
            body.set(new String(
                    exchange.getRequestBody().readAllBytes(),
                    StandardCharsets.UTF_8));

            Reply response = reply.get();
            byte[] bytes = response.json()
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(
                    response.status(), bytes.length);
            try (var output = exchange.getResponseBody()) {
                output.write(bytes);
            }
        });
        server.start();
    }

    String url() {
        return "http://127.0.0.1:"
                + server.getAddress().getPort() + "/introspect";
    }

    void respond(int status, String json) {
        reply.set(new Reply(status, json));
        calls.set(0);
        method.set(null);
        auth.set(null);
        body.set(null);
    }

    int calls() { return calls.get(); }
    String method() { return method.get(); }
    String authorization() { return auth.get(); }
    String requestBody() { return body.get(); }

    @Override
    public void close() {
        server.stop(0);
    }
}
```

This stub holds one shared response and captures the latest request details, so tests sharing it must **run sequentially** or use isolated fixtures. It does not simulate a full production Authorization Server. Never treat a stub that blindly returns `active:true` as proof tokens are secure; the aim here is to test **how the Resource Server handles introspection service responses**.

To test retries, concurrency, rate limiting, or timeouts, use a fixture scripted per request, controllable clocks/latency, and matching assertions. Avoid long `Thread.sleep` calls to force network timeouts in routine CI tests.

## 6. Spring Boot and MockMvc Calling Real HTTP Introspection

We load `SecurityFilterChain` from section 3, the controller, and Spring Boot's property-configured introspector. **Do not replace `OpaqueTokenIntrospector` with Mockito in this test class**, because we need to prove the Resource Server actually issues HTTP requests to the introspection endpoint.

The sample app can use this entry point:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ReportResourceServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(
                ReportResourceServerApplication.class, args);
    }
}
```

The test class uses `@DynamicPropertySource` to inject the loopback stub's URI **before Spring constructs the introspector**:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK,
        properties = {
                "spring.security.oauth2.resourceserver.opaquetoken.client-id=test-client",
                "spring.security.oauth2.resourceserver.opaquetoken.client-secret=test-secret"
        })
@AutoConfigureMockMvc
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OpaqueTokenIntrospectionHttpTest {

    static final LocalIntrospectionServer STUB = startStub();

    private static LocalIntrospectionServer startStub() {
        try {
            return new LocalIntrospectionServer();
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }

    @DynamicPropertySource
    static void introspectionProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
                "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri",
                STUB::url);
    }

    @Autowired
    MockMvc mvc;

    @MockitoBean
    ReportReader reports;

    @BeforeEach
    void prepareResponse() {
        STUB.respond(200, "{\"active\":false}");
    }

    @AfterAll
    static void stopStub() {
        STUB.close();
    }

    // Place @Test methods from sections 7–9 in this class.
}
```

`@MockitoBean` belongs to Spring Framework 6.2+ / Spring Boot 3.4+; on older stacks, use the supported mock-bean alternative. **Mock only `ReportReader`**, never `OpaqueTokenIntrospector` or the Spring Security filter chain. The test assumes configuration and controller classes are within `ReportResourceServerApplication`'s component scan.

`@DirtiesContext(AFTER_CLASS)` has a **specific** reason here: at the end of the class we stop the local HTTP stub, so a Spring `ApplicationContext` caching that port's introspection URI must not be reused by another class. This is not how individual test tokens are cleaned up. In production suites, use a properly managed shared stub/server lifecycle and drop `@DirtiesContext` if unnecessary.

### Key Detail When Using MockMvc

`@AutoConfigureMockMvc` with security filters enabled runs the Spring Security Servlet filter chain. When using `MockMvcBuilders.webAppContextSetup(context)` manually, apply `.apply(springSecurity())`. `MockMvcBuilders.standaloneSetup(controller)` does not assemble the full filter chain and is unsuitable for proving HTTP Bearer introspection works.

A request using `.with(opaqueToken())` or `@WithMockUser` **does not exercise HTTP bearer introspection**. In the integration tests below, send only:

```java
mvc.perform(get("/api/reports/q4")
        .header(HttpHeaders.AUTHORIZATION, "Bearer allow-read"));
```

Never attach mock authentication onto that request; doing so can allow the request without ever calling the introspection endpoint.

## 7. Success Case: active=true, Sufficient Scope, Business Logic Runs

The introspection stub returns an active access token with user metadata and the required scope:

```java
@Test
void activeTokenWithReadScope_allowsRequest() throws Exception {
    STUB.respond(200, """
        {
          "active": true,
          "sub": "alice",
          "client_id": "reports-client",
          "scope": "reports.read",
          "token_type": "Bearer"
        }
        """);

    when(reports.read("q4")).thenReturn("report-q4");

    mvc.perform(get("/api/reports/q4")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer allow-read"))
            .andExpect(status().isOk())
            .andExpect(content().string("report-q4"));

    verify(reports).read("q4");
    assertThat(STUB.calls()).isEqualTo(1);
    assertThat(STUB.method()).isEqualTo("POST");
    assertThat(STUB.requestBody())
            .contains("token=allow-read");
}
```

This forms a continuous chain of evidence:

1. Client sends a **Bearer token** to the Resource Server.
2. Resource Server sends an **HTTP POST introspection** request forwarding that exact token to the stub.
3. The `active=true` and `scope=reports.read` response produces an Authentication with the expected authority.
4. Security filters allow the request, the controller calls `ReportReader`, and the HTTP response returns the expected body.

If a test checks only 200, a misconfigured `permitAll()` would still pass. Asserting `STUB.calls() == 1` and `verify(reports)` proves both introspection and business execution occurred. If retries are configured, the **HTTP call count** may differ from 1; adjust the assertion deliberately rather than assuming no retries.

### Verifying HTTP Client Authentication

With the example's client ID and secret, the introspection request typically uses HTTP Basic. You can assert:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

String expectedBasic = "Basic " + Base64.getEncoder()
        .encodeToString(
                "test-client:test-secret".getBytes(
                        StandardCharsets.UTF_8));

assertThat(STUB.authorization()).isEqualTo(expectedBasic);
```

These credentials are **test-only**, never production IdP secrets. Never print this header to logs. If your Authorization Server uses another client authentication method (such as `private_key_jwt` or mTLS), verify that exact mechanism instead of **forcing Basic everywhere**.

### Verifying Claims Flow from Introspection into Authentication

```java
@Test
void activeToken_exposesPrincipalAttributes() throws Exception {
    STUB.respond(200, """
        {
          "active": true,
          "sub": "alice",
          "client_id": "reports-client",
          "scope": "reports.read"
        }
        """);

    mvc.perform(get("/api/identity")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer whoami-token"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject").value("alice"))
            .andExpect(jsonPath("$.clientId")
                    .value("reports-client"));

    assertThat(STUB.calls()).isEqualTo(1);
    assertThat(STUB.requestBody())
            .contains("token=whoami-token");
}
```

The `/api/identity` endpoint confirms Spring built `OAuth2AuthenticatedPrincipal` from the **introspection response**; `sub` and `client_id` do not come from the raw token string or client query parameters.

### Active Token Without Required Scope Must Receive 403

```java
@Test
void activeTokenWithoutReadScope_isForbidden()
        throws Exception {
    STUB.respond(200, """
        {
          "active": true,
          "sub": "alice",
          "scope": "reports.write"
        }
        """);

    mvc.perform(get("/api/reports/q4")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer write-only"))
            .andExpect(status().isForbidden());

    assertThat(STUB.calls()).isEqualTo(1);
    verifyNoInteractions(reports);
}
```

Both tests above have `active:true` yet **different scopes**. This proves successful authentication does not automatically mean successful authorization. Testing only an active token returning 200 can miss over-permissioning bugs.

## 8. Inactive Case: active=false Must Be Rejected Without Entering Business Logic

The introspection endpoint may return HTTP 200 with JSON `{"active": false}`. This **is not an Authorization Server HTTP error**; it is a **valid protocol response stating the token is unusable**.

```java
@Test
void inactiveToken_isRejectedWith401() throws Exception {
    STUB.respond(200, """
        {
          "active": false
        }
        """);

    mvc.perform(get("/api/reports/q4")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer revoked-token"))
            .andExpect(status().isUnauthorized());

    assertThat(STUB.calls()).isEqualTo(1);
    assertThat(STUB.requestBody())
            .contains("token=revoked-token");
    verifyNoInteractions(reports);
}
```

A compliant `OpaqueTokenIntrospector` treats `active:false` as an invalid token and never returns an authenticated principal. Under Spring Security's standard Bearer entry point, the Resource Server returns 401; `WWW-Authenticate` may carry `invalid_token` depending on the path and configuration.

### Control Case: Missing Bearer Token Must Not Call Introspection

```java
@Test
void missingBearerToken_returns401_withoutIntrospection()
        throws Exception {
    mvc.perform(get("/api/reports/q4"))
            .andExpect(status().isUnauthorized());

    assertThat(STUB.calls()).isZero();
    verifyNoInteractions(reports);
}
```

Without a Bearer header, the application has no token to introspect. A system calling introspection even when no token is present wastes load and usually signals a misdesigned filter or adapter.

### Inactive Differs from Missing Scope

Do not pass an under-privileged principal and expect 401. **403** usually means `active:true` and authenticated, yet lacking the matching authority. **401** usually means the token is missing or unaccepted. To avoid false greens, always test all three branches:

- `active:true` + `reports.read` → **200** and business logic runs.
- `active:true` + `reports.write` → **403** and business logic does not run.
- `active:false` → **401** and business logic does not run.

## 9. Introspection Service Failure: Fail Closed, Do Not Misassume HTTP Status

Introspection service failures take several forms:

- Authorization Server returns `503 Service Unavailable` or `500 Internal Server Error`.
- HTTP client cannot connect, DNS fails, or connection times out.
- Introspection endpoint returns `401 Unauthorized` because **the introspection client credentials** are wrong.
- Endpoint returns `200`, yet the body is invalid JSON or misses required fields.
- Service responds too slowly, exceeding the timeout budget.

These failures **are not equivalent to an inactive token**. With `active=false`, the Authorization Server successfully answered that the token is unusable. With HTTP 503, the Resource Server **does not know** whether the token is active. Never convert "unknown" into "active".

### 9.1. Upstream Introspection Returns 503

We verify the **real HTTP call** happens and business logic does not run. Exception handling varies across configurations (authentication failure, server error, or propagated exception), so the example accepts **HTTP status >= 400 or a `ServletException` with a cause**. It does not assume upstream 503 automatically equals Resource Server HTTP 503.

```java
import jakarta.servlet.ServletException;

@Test
void introspectionService503_mustNotAllowBusinessOperation()
        throws Exception {
    STUB.respond(503, """
        {
          "error": "temporarily_unavailable"
        }
        """);

    try {
        MvcResult result = mvc.perform(get("/api/reports/q4")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer possibly-valid-token"))
                .andReturn();

        assertThat(result.getResponse().getStatus())
                .isGreaterThanOrEqualTo(400);
    } catch (ServletException failure) {
        // Some configurations propagate auth service errors
        // instead of translating directly into an HTTP response.
        assertThat(failure.getCause()).isNotNull();
    }

    assertThat(STUB.calls()).isEqualTo(1);
    verifyNoInteractions(reports);
}
```

This assertion checks the **fail-closed** principle without imposing an error mapping absent from the sample config. If your API contract mandates returning **503** or **502** on IdP outage, configure consistent exception translation/entry points first, then write a strict test asserting exact status, headers, and body per contract. Never change a test expectation to match an accidental 401 if the product requires separating infrastructure outages from invalid tokens.

**Security note:** An upstream failure **must never** cause the system to skip introspection and return 200 on a "best-effort" basis for protected APIs. If caching introspection results to survive brief outages, define strict policies for TTL, revocation risk, and key isolation, and test stale-cache scenarios explicitly.

### 9.2. HTTP 200 with Malformed JSON

Not every HTTP 200 from the introspection endpoint means authentication succeeded. The body must parse cleanly and `active` must be a true boolean:

```java
@Test
void invalidJsonFromIntrospection_mustNotGrantAccess()
        throws Exception {
    STUB.respond(200, "not-json");

    try {
        MvcResult result = mvc.perform(get("/api/reports/q4")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer suspect-token"))
                .andReturn();

        assertThat(result.getResponse().getStatus())
                .isGreaterThanOrEqualTo(400);
    } catch (ServletException failure) {
        assertThat(failure.getCause()).isNotNull();
    }

    assertThat(STUB.calls()).isEqualTo(1);
    verifyNoInteractions(reports);
}
```

Similarly, add cases where `active` is missing or wrong-typed (such as the string `"true"` instead of a boolean) if the project writes a **custom introspector**. A test must never assume HTTP 200 implies returning a principal when JSON does not confirm active status.

### 9.3. Wrong Introspection Client Credentials

Do not confuse:

```text
Authorization: Bearer opaque-user-token
```

in the request to the **Resource Server** with:

```text
Authorization: Basic base64(introspection-client-id:client-secret)
```

in the request **from the Resource Server to the Authorization Server**. If the introspection client secret is wrong, the Authorization Server rejects the HTTP introspection call itself; every bearer token then fails verification, which does not mean every user token was revoked.

To test this, configure the stub to inspect the `Authorization` header and return 401 when client credentials mismatch. Verify the Resource Server **runs no business logic** and logs/alerts the dependency failure at the right severity. If retries exist, ensure permanent credential errors do not trigger tight retry loops that amplify load and risk secret exposure.

### 9.4. Timeouts and Unreachable Endpoints

A reliable timeout test should not depend on OS defaults or `Thread.sleep(30000)`. Instead:

1. Configure bounded connect/read/response timeouts on the **HTTP client actually used by the introspector**.
2. Use an HTTP stub with controlled delay or a fake HTTP transport capable of throwing scripted timeout errors.
3. Send a protected request with a bearer token, expect failure within a reasonable deadline, and verify **no data/side effects**.
4. If the app uses a circuit breaker or retries, verify call counts, time budgets, backoff, and retry stop conditions.
5. Verify the success path recovers once the stub recovers; avoid leaving a tripped circuit breaker open across the rest of the suite.

In Spring Security 6.x, configuring the introspector's HTTP client varies by version; use the API matching your runtime library rather than setting timeouts on an unrelated HTTP client. If a test must assert an exact HTTP 503 from the app, include the **corresponding exception-mapping configuration**.

## 10. Mocking the Introspector: Verifying Wiring Without HTTP

Sometimes a test needs to exercise introspection error handling without spinning up an HTTP stub. Replace `OpaqueTokenIntrospector` with a mock to verify the path:

```text
Authorization: Bearer T
    -> BearerTokenAuthenticationFilter
    -> OpaqueTokenAuthenticationProvider
    -> introspector.introspect(T) (Mockito)
    -> Authentication / authorization / error
```

Example **in a separate test class**:

```java
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core
        .DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection
        .BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection
        .OpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest(properties = {
        "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=http://127.0.0.1:9/unused",
        "spring.security.oauth2.resourceserver.opaquetoken.client-id=test-client",
        "spring.security.oauth2.resourceserver.opaquetoken.client-secret=test-secret"
})
@AutoConfigureMockMvc
class MockOpaqueTokenIntrospectorTest {
    @Autowired MockMvc mvc;

    @MockitoBean
    OpaqueTokenIntrospector introspector;

    @Test
    void bearerIsPassedToIntrospector_andReadScopeWorks()
            throws Exception {
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
                "alice",
                Map.of(
                        "sub", "alice",
                        "scope", "reports.read"),
                List.of(new SimpleGrantedAuthority(
                        "SCOPE_reports.read")));

        when(introspector.introspect("stubbed-valid"))
                .thenReturn(principal);

        mvc.perform(get("/api/reports/q4")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer stubbed-valid"))
                .andExpect(status().isOk());

        verify(introspector).introspect("stubbed-valid");
    }

    @Test
    void mockRejectsToken_returns401() throws Exception {
        when(introspector.introspect("stubbed-invalid"))
                .thenThrow(new BadOpaqueTokenException(
                        "Inactive token"));

        mvc.perform(get("/api/reports/q4")
                        .header(HttpHeaders.AUTHORIZATION,
                                "Bearer stubbed-invalid"))
                .andExpect(status().isUnauthorized());

        verify(introspector).introspect("stubbed-invalid");
    }
}
```

This mock class assumes the app already defines `ReportResourceServerSecurity`, the controller, and a `ReportReader` bean. It **does not test the URI, Basic client credentials, upstream HTTP status, or JSON `active` parsing**: all of those are bypassed when the introspector is a Mockito mock. `@MockitoBean` was introduced in Spring Framework 6.2; on older versions, use the matching mock-bean mechanism.

**Do not extrapolate from mocks:** If `thenReturn(principal)` includes an `active=false` attribute while still granting read authority, the test still allows access because the mock **simulated a successful introspection outcome**. To test RFC 7662 `active=false` handling, use the **real introspector** (Layer C) or unit test a custom implementation parsing raw JSON. In Layer B, inactive tokens are represented by **throwing an exception**, not returning a principal carrying a fake flag.

## 11. spring-security-test's opaqueToken(): Fast, Yet Skips Introspection

In `MockMvc`, Spring Security Test provides `SecurityMockMvcRequestPostProcessors.opaqueToken()` to place a mock `BearerTokenAuthentication` on the request:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.opaqueToken;

mvc.perform(get("/api/reports/q4")
        .with(opaqueToken()
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reports.read"))))
        .andExpect(status().isOk());
```

This is a great way to **rapidly test authorization rules and controller behavior once a token is assumed valid**. It does not send an HTTP `Authorization: Bearer ...` header for introspection; the real `OpaqueTokenIntrospector` could be completely broken and this test would still pass. Therefore:

- Use `opaqueToken()` for wide matrices of authorities and business payloads.
- Use a mocked `OpaqueTokenIntrospector` to keep the bearer filter path without HTTP introspection.
- Use the real introspector + HTTP stub when testing `active:true/false`, client authentication, HTTP failures, or response mapping.

Never attach `opaqueToken()` to the **same request** intended to test sending a bearer token to introspection; pre-populating an Authentication can bypass the authentication path under test or produce misleading results.

## 12. WebFlux: Same Policy, Using ReactiveOpaqueTokenIntrospector

In WebFlux, the filter chain is `SecurityWebFilterChain` and the interface is `ReactiveOpaqueTokenIntrospector` returning `Mono<OAuth2AuthenticatedPrincipal>`. Never use Servlet `OpaqueTokenIntrospector`, `MockMvc` post-processors, or ThreadLocal `SecurityContextHolder` to test Reactive requests.

### Illustrative SecurityWebFilterChain and Controller

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveReportSecurity {
    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers(
                                HttpMethod.GET, "/reactive/reports/**")
                        .hasAuthority("SCOPE_reports.read")
                        .anyExchange().denyAll())
                .oauth2ResourceServer(oauth2 ->
                        oauth2.opaqueToken(Customizer.withDefaults()))
                .build();
    }
}
```

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveReportController {
    @GetMapping("/reactive/reports/{id}")
    Mono<String> report(@PathVariable String id) {
        return Mono.just("report-" + id);
    }
}
```

This is **a separate sample WebFlux application**; do not merge it into the earlier Servlet MVC app and assume the same filters run. For a real `ReactiveOpaqueTokenIntrospector`, configure the Reactive Resource Server's introspection URI/client credentials via the matching Spring Boot properties and point to the same loopback HTTP stub.

### Reactive Test with WebTestClient and a Mock Introspector

```java
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.HttpHeaders;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core
        .DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection
        .BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection
        .ReactiveOpaqueTokenIntrospector;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.MOCK,
        properties = {
                "spring.main.web-application-type=reactive",
                "spring.security.oauth2.resourceserver.opaquetoken.introspection-uri=http://127.0.0.1:9/unused",
                "spring.security.oauth2.resourceserver.opaquetoken.client-id=test-client",
                "spring.security.oauth2.resourceserver.opaquetoken.client-secret=test-secret"
        })
class ReactiveIntrospectionTest {
    @Autowired ApplicationContext context;

    @MockitoBean
    ReactiveOpaqueTokenIntrospector introspector;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void activePrincipalWithScope_isAllowed() {
        var principal = new DefaultOAuth2AuthenticatedPrincipal(
                "alice",
                Map.of("sub", "alice", "scope", "reports.read"),
                List.of(new SimpleGrantedAuthority(
                        "SCOPE_reports.read")));
        when(introspector.introspect("reactive-valid"))
                .thenReturn(Mono.just(principal));

        client.get()
                .uri("/reactive/reports/q4")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer reactive-valid")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("report-q4");

        verify(introspector).introspect("reactive-valid");
    }

    @Test
    void inactiveToken_isRejected() {
        when(introspector.introspect("reactive-inactive"))
                .thenReturn(Mono.error(
                        new BadOpaqueTokenException("Inactive token")));

        client.get()
                .uri("/reactive/reports/q4")
                .header(HttpHeaders.AUTHORIZATION,
                        "Bearer reactive-inactive")
                .exchange()
                .expectStatus().isUnauthorized();

        verify(introspector).introspect("reactive-inactive");
    }
}
```

These tests preserve the **Reactive bearer authentication flow**, yet because the introspector is mocked, they do not verify HTTP POST, credentials, or `active:false` JSON parsing. They simulate `Mono.just(principal)` and `Mono.error(...)` outcomes. To test **real HTTP wire protocol in WebFlux**, remove `@MockitoBean`, start `LocalIntrospectionServer` from section 5, point the introspection URI property to the stub via `@DynamicPropertySource`, and send bearer tokens the same way.

### WebFlux Means Never Assuming a Mono Alone Proves Authentication

When directly testing a reactive service returning `Mono`, you must subscribe and observe a terminal signal, e.g., `StepVerifier.create(publisher).expectError(...).verify()`. Merely creating a Publisher or calling `StepVerifier.create(...)` without `verify()` does not trigger the pipeline. With `WebTestClient.exchange()`, the request executes through the full HTTP pipeline.

`SecurityMockServerConfigurers.mockOpaqueToken()` attaches a mock Authentication to a WebFlux request:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOpaqueToken;

client.mutateWith(mockOpaqueToken()
                .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reports.read")))
        .get()
        .uri("/reactive/reports/q4")
        .exchange()
        .expectStatus().isOk();
```

This is Layer A, **bypassing `ReactiveOpaqueTokenIntrospector`**. Use it when testing post-authentication authorization, never to claim introspection succeeded or introspection outages are handled properly.

## 13. Token Status Changing Between Two Requests

A token may be active on the first request and revoked before the next. When the Resource Server **performs introspection per request as in the sample configuration without caching**, a test can flip the stub from `active:true` to `active:false` within the same scenario.

```java
@Test
void revokedTokenIsRejectedOnNextRequest_whenNoCache()
        throws Exception {
    STUB.respond(200, """
        {
          "active": true,
          "sub": "alice",
          "scope": "reports.read"
        }
        """);
    when(reports.read("q4")).thenReturn("report-q4");

    mvc.perform(get("/api/reports/q4")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer token-to-revoke"))
            .andExpect(status().isOk());

    // Simulate the Authorization Server revoking the token.
    STUB.respond(200, "{\"active\":false}");

    mvc.perform(get("/api/reports/q4")
                    .header(HttpHeaders.AUTHORIZATION,
                            "Bearer token-to-revoke"))
            .andExpect(status().isUnauthorized());

    assertThat(STUB.calls()).isEqualTo(1);
    verify(reports).read("q4");
}
```

In this example, `STUB.respond(...)` also **resets the counter**, so `STUB.calls()==1` at the end counts only the **second request**. To assert both requests, check `calls()==1` after the first request or keep a cumulative counter. `verify(reports).read("q4")` confirms the service ran only on the valid request; you can write `verify(reports, times(1)).read("q4")` to make the count explicit.

**If the application caches introspection results**, do not blindly expect "revocation takes effect on the very next request". Caches may use TTLs, token/issuer-scoped keys, and an intentional revocation window. Tests must verify the **real contract** regarding expiration timing, cache invalidation, and stale-token exposure. Never disable caching just to make a revocation test pass if production relies on caching.

### Introspection Does Not Automatically Replace Domain Validators

An `active:true` response does not mean every token attribute fits the API being called. Depending on the introspector and custom policies, the application may still need to check:

- **Audience/resource:** was the token issued for this Resource Server?
- **Issuer/Authorization Server:** which trusted source issued the introspection result?
- **Client ID:** which OAuth client owns the token, and is it restricted from certain operations?
- **Expiration, not-before:** did the introspection server enforce time bounds per contract, or must the Resource Server check further?
- **Scope/permission/tenant:** which scopes map to authorities, and is tenant membership active?

Never assume a default introspector **automatically enforces your application's audience, issuer, or tenant rules** solely because `active=true`. When policies require those checks, write explicit custom validators/policies and test with `active:true` responses carrying mismatched claims.

Distinguish two easily confused values: `client-id=test-client` in Resource Server properties is the **identity used to authenticate HTTP calls to the introspection endpoint**. The `"client_id":"reports-client"` claim inside the response identifies the **OAuth client bound to the access token**; these two values can differ and must not be conflated in tests.

## 14. Consolidated Test Matrix

| Scenario | Introspection Response | Resource Server Expectation | Additional Evidence |
|---|---|---|---|
| A. Active token, valid scope | 200, `active:true`, `scope:reports.read` | **200** | Introspection called, service executes. |
| B. Active token, missing scope | 200, `active:true`, `scope:reports.write` | **403** | Introspection called, service **does not** execute. |
| C. Inactive token | 200, `active:false` | **401** | No valid principal, service does not execute. |
| D. Missing bearer | Endpoint not called | **401** | Introspection call count is 0. |
| E. Introspection service error | HTTP 503/500 | **Non-2xx**, or intentional mapped error | No business logic; dependency error recorded. |
| F. Wrong client credentials | Introspection returns 401 | Must not grant access | Distinguish client auth failure from inactive token. |
| G. Malformed body | HTTP 200 + invalid JSON | Must not grant access | Parse/validation error never becomes success. |
| H. Timeout / connection lost | No valid response received | Must not grant access; bounded timeout | Deadline, retry budget, observability. |
| I. Token revoked between requests | `active:true` then `active:false` | Second request denied **when uncached** | Cache/revocation policy verified. |
| J. Active token, wrong audience/tenant | 200, `active:true`, mismatched claim | Per extra policy, typically denied | Real validator/custom mapping tested. |
| K. Post-auth permissions only | `opaqueToken()` mock Authentication | 200/403 per authority | **Do not claim introspection ran**. |
| L. Reactive inactive token | `Mono.error(BadOpaqueTokenException)` in mock test | **401** | Subscribed via `WebTestClient`, mock invoked. |

A practical regression suite splits tests into two groups:

- **Fast, isolated:** broad coverage using `opaqueToken()`/`mockOpaqueToken()` for scope/role combinations and business logic; targeted tests with a mock introspector to verify bearer filter wiring.
- **Protocol integration:** mandatory tests with a real HTTP introspection stub for `active=true`, `active=false`, service outages, client credentials, malformed bodies, and timeouts.

Do not turn every fast test into a heavy integration test, yet never rely exclusively on mock authentications and assume the system fails safely during an Authorization Server outage.

## 15. Diagnosing Wrong Results and False Greens

### Diagnosing by HTTP Status and Trace

| Symptom | Possibilities to Investigate | Clear Verification Step |
|---|---|---|
| `active:false` yet API returns 200 | Security chain doesn't guard route, test attached mock Auth, or custom introspector fails open | Remove post-processor, send Bearer header, verify stub is called. |
| Introspection stub receives zero requests | `@WithMockUser`/`opaqueToken()` bypassed it, `permitAll` URL, missing security filter | Inspect `SecurityFilterChain`, `MockMvc` setup, and `STUB.calls()`. |
| `active:true` yet API returns 401 | Malformed Bearer header, introspection client auth failed, JSON parse/claim error, wrong URI in config | Inspect form request, Basic auth header, and stub response before blaming token validity. |
| `active:true` yet returns 403 | Scope not mapped to required authority, or stricter URL rule | Compare `SCOPE_reports.read` against actual authorities. |
| Introspection returns 503 and API also returns 503 | Likely custom mapping; do not assume default across versions | Assert exact response contract, logs/metrics, and zero business execution. |
| Introspection returns 503 and API returns 401 | Infrastructure failure mapped to authentication failure | Check exception/entry point; do not report all user tokens as revoked. |
| HTTP 200 with `active:true` yet controller sees null principal | Principal type/controller contract mismatch, wrong filter, or different test mock | Inspect `Authentication`, `OAuth2AuthenticatedPrincipal`, and claims. |
| Second request stays active after stub flips to false | Introspection cache, reused context/stub state, or request skipped introspector | Check `STUB.calls()`, cache policy, and token-specific keys. |
| Test fails only in CI | Fixed stub port collision, parallel tests mutating shared stub, stale URI cached in context | Bind port 0, isolate state, align lifecycles, and run isolated tests. |

### Debugging Without Leaking Access Tokens

1. Confirm the **Resource Server request** carries `Authorization: Bearer ...` to the right endpoint.
2. Confirm the **introspection stub** receives a POST with form parameter `token` and the proper client authentication.
3. Confirm the stub returns valid `Content-Type`/JSON/schema; `active` is boolean and scopes follow the expected format.
4. Inspect `Authentication.getClass()`, principal, and authorities inside the request test (never read `SecurityContextHolder` outside the filter lifecycle and guess).
5. Verify authorization filters execute before the controller; on denied branches, call `verifyNoInteractions(service)` or re-query the DB to confirm zero side effects.
6. For upstream errors, inspect exceptions, metrics, and Resource Server HTTP mapping; never conflate infrastructure failures with invalid tokens.
7. Re-run the full A–H suite after fixing, not just the single previously failing test.

Safe logs may capture **error type, upstream status code, endpoint name, request correlation ID, and timestamps**, never raw bearer tokens, Basic client secrets, or full introspection responses containing PII. If operational logs need to distinguish tokens, use a non-replayable identifier compliant with security policy.

## 16. Protecting Introspection in Production

These tests are valuable beyond code correctness—they highlight vital operational security practices:

### Never Fail Open

A broken implementation might catch all exceptions and fabricate a default principal:

```java
// WRONG: never treat an introspection failure as a valid token.
try {
    return delegate.introspect(token);
} catch (Exception ex) {
    return principalWithAllPermissions();
}
```

Doing so turns an Authorization Server outage into an authentication bypass. Service-failure tests **must fail** if such logic is ever introduced. If caching fallback is desired during outages, enforce strict policies on prior validated data, TTLs, permissions, revocation, and per-Authorization-Server isolation—never mint fresh permissions when upstream fails.

### Never Treat active=true as a Blank Check for All APIs

`active=true` proves only that the introspection server recognizes the token under its contract. Authorization must still verify scopes/permissions matching the **target resource**. A token with `scope=reports.write` must not read `/api/reports/q4`; a 403 test is mandatory.

In multi-tenant or multi-API architectures, also validate audience/resource indicators, issuer/tenant, or client policies. Encode those rules explicitly and write **`active=true` yet unauthorized** tests to catch over-broad permissions.

### Securing the Introspection Channel

- Production must use `https://` with proper TLS/hostname verification; use `http://127.0.0.1` strictly for test stubs.
- Manage introspection client ID and secret as server credentials; never expose them to frontends or logs.
- Configure bounded timeouts and retry limits so a slow IdP does not exhaust threads or connections per client request.
- Monitor `active=false` rates **separately** from HTTP 5xx/timeouts and client credential errors.
- Consider rate limiting and resource guards against attackers flooding random tokens to trigger introspection storms.
- If caching introspection, key caches by token and issuer/tenant as needed, and define TTL and revocation policies.
- Periodically test revoked tokens, insufficient-scope tokens, service disconnects, and recovery—not just one high-privilege active token.

### When an App Has Multiple SecurityFilterChains

If `/api/**` uses opaque tokens while `/admin/**` uses form login or another chain uses JWT, tests must exercise the **first matching chain**. Never apply `.with(opaqueToken())` to a URL owned by a form-login chain and assume introspection works. With multiple chains using `@Order`/`securityMatcher`, test both chain selection and HTTP introspection on the **route actually guarded by the Resource Server**.

## 17. Fixture Isolation and CI

A simple HTTP introspection stub can make tests flaky if concurrent tests mutate its response:

| Noise Source | Symptom | Mitigation |
|---|---|---|
| Fixed port with parallel CI workers | Port bind failure or hitting wrong stub | Bind `127.0.0.1:0` so the OS picks an ephemeral port. |
| Parallel tests sharing `STUB.respond(...)` | Inactive case unexpectedly sees `active=true` from sibling test | Run sequentially in class or use per-test stub instances/scripts. |
| Cached Spring context keeps stopped stub URI | Subsequent test class connects to dead port | Align context/stub lifecycles or use `@DirtiesContext(AFTER_CLASS)` at the boundary. |
| Pointing tests at real introspection endpoint | CI depends on external network, quotas, production tokens/certs | Use a trusted local HTTP stub in tests; run production verification separately under approval. |
| Tests check only HTTP 200 | Misses inactive/revoked/outage regressions | Require negative and service-failure cases. |
| No side-effect assertions | Controller might execute before rejection | Use Mockito verify or database checks per business action. |
| Very long timeouts | CI suite hangs when stub stalls | Configure bounded HTTP client timeouts and test deadlines. |

`@DirtiesContext` in section 6 is used because the context holds a **dynamic URI pointing to a server stopped after the class**, not because individual requests vary JSON responses. Never slap `@DirtiesContext` onto every `@Test` while leaving a shared stub intact; reloading the context does not fix parallel response races.

When suites also share databases, Redis, or queues, isolate or reset that state independently. Closing an `ApplicationContext` does not roll back committed DB transactions, flush Redis token caches, or drain queues.

## 18. Completion Checklist for Introspection Testing

- [ ] Confirmed the real application uses **opaque token introspection**, not confused with a JWT decoder or OAuth2/OIDC login.
- [ ] Distinguished test layers: `opaqueToken()` mock Authentication, mocked introspector interface, and real introspector over HTTP.
- [ ] `MockMvc` or `WebTestClient` runs the real Spring Security filter chain; HTTP introspection tests send `Authorization: Bearer ...` without pre-attaching mock Authentication.
- [ ] HTTP stub handles **POST**, form parameter `token`, and expected client authentication.
- [ ] `active:true` with sufficient scope returns 200 and executes business logic.
- [ ] `active:true` with missing scope returns 403 and does not execute business logic.
- [ ] `active:false` returns 401 per default Bearer entry point and does not execute business logic.
- [ ] Missing Bearer header skips introspection and is denied access to protected routes.
- [ ] Introspection service 5xx, timeout, or malformed body **never grants access**; Resource Server HTTP status matches **real exception handling**.
- [ ] Dedicated test distinguishes wrong introspection client credentials from an inactive user token when diagnostics require it.
- [ ] If caching or revocation is used, validity windows are defined and post-revocation token rejection is tested.
- [ ] If audience, tenant, issuer, or custom permission mappings exist, tests include `active:true` with invalid attribute values.
- [ ] Tests use no production endpoints, tokens, or secrets; HTTP stub lifecycle is clean with zero parallel races.
- [ ] Raw bearer tokens, Basic client secrets, and PII claims are never logged; dependency error metrics/traces are appropriate.
- [ ] Reactive tests use `ReactiveOpaqueTokenIntrospector`/`Mono`/`WebTestClient` rather than Servlet post-processors or ThreadLocal `SecurityContextHolder`.
- [ ] Suite covers positive, negative, and side-effect assertions rather than a wall of plain 401/403 checks.

## 19. Conclusion

**Opaque-token introspection must be tested as a network-dependent authentication protocol**, not merely as a way to attach roles to `SecurityContext`. Three critical outcomes share clear boundaries:

- `active=true`: authentication succeeded; proceed to **scope and data-policy authorization** (200 or 403).
- `active=false`: Authorization Server reports the token invalid/revoked; **reject without running business logic** (typically 401).
- Introspection service error: token cannot be verified; **never grant access**, and handle as an infrastructure failure per the app's HTTP contract, logging, and monitoring.

Within `SPRING_SECURITY_TESTING`, combining `MockMvc`/`WebTestClient`, `spring-security-test`, mocked introspectors, and a local HTTP stub covers both **fast authorization matrices** and **real wire introspection**. A trustworthy test checks more than status codes: it proves the right request reached introspection, the right data was processed, and sensitive logic never runs when tokens are rejected or authentication services fail.
