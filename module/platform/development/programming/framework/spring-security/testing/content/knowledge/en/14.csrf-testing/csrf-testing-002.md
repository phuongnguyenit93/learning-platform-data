# Missing Token, Valid Token, and Invalid Token Cases

When testing CSRF in **Spring Security Testing**, the three foundational cases that belong together are **no CSRF token sent**, **valid CSRF token sent**, and **invalid CSRF token sent**. They prove both sides of the protection mechanism: the server rejects state-changing requests without valid CSRF proof, while allowing requests with the right token to proceed to authentication, authorization, and business processing.

In this module, we use `spring-security-test` to verify HTTP behavior with **MockMvc on Servlet** and **WebTestClient on Reactive**. Mock identities (`@WithMockUser`, `mockUser()`, `jwt()`, `oauth2Login()`, etc.) serve a different purpose from a CSRF token: *being authenticated* does not mean *having passed the CSRF check*.

## 1. What do the three test cases actually prove?

Suppose `POST /demo/change-email` is handled by a security chain with **CSRF enabled**, the matcher requires a token for `POST`, the endpoint exists, and the test account has permission to perform the update.

| Test case | Attached token state | Expected CSRF outcome | Meaning |
| --- | --- | --- | --- |
| Missing token | No form parameter or header containing a CSRF token | Rejected, typically **403 Forbidden** | A protected request cannot pass when the token is missing. |
| Valid token | Token present matching the expected value in the request/session context | Passes the CSRF check | Must still pass authorization and business logic; for example, returning **204 No Content** on a successful update. |
| Invalid token | Token present but wrong value, does not match expected token, or used in the wrong context | Rejected, typically **403 Forbidden** | The mere presence of a string in a header/parameter is not sufficient. |

The status codes above describe standard test scenarios with `CsrfFilter` and Spring Security's default access denied handler. An application can customize error handling. In that case, also verify the project-specific response or behavior, and confirm that the controller/service does not modify any data.

The most common pitfall is that **403 does not by itself prove the cause is CSRF**. A request can also be rejected due to insufficient permissions, missing authentication, or another filter. Therefore, the three test cases must use the **same HTTP method, path, access permissions, and input data**; only the CSRF token state should vary. Only when the valid-token case succeeds under the exact same conditions do the two negative cases serve as reliable control evidence.

## 2. Prerequisite: the test environment must actually enable CSRF

The following Servlet example has an endpoint returning `204` on a successful update. The policy requires an authenticated user and keeps CSRF enabled with the default configuration.

```java
@Configuration
@EnableWebSecurity
class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/demo/change-email").authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults());

        return http.build();
    }
}

@RestController
class DemoProfileController {

    @PostMapping("/demo/change-email")
    ResponseEntity<Void> changeEmail() {
        // In a real application: validate input and save changes.
        return ResponseEntity.noContent().build();
    }
}
```

For the test code to reflect the configuration above, assume these beans are part of the application loaded by `@SpringBootTest` and `MockMvc` has security filters registered via `@AutoConfigureMockMvc`. The examples omit `import` statements in the configuration/controller section for readability.

Before testing, confirm four conditions:

1. `POST /demo/change-email` matches a `SecurityFilterChain` with CSRF enabled; it is not in `ignoringRequestMatchers(...)` or an exemption matcher.
2. `POST` is a method that requires a token in this configuration. By default, Spring Security exempts `GET`, `HEAD`, `OPTIONS`, and `TRACE` from CSRF, while requiring it for other methods.
3. The test user is logged in and authorized to perform the operation. `@WithMockUser` keeps this condition constant.
4. The endpoint returns a deterministic success status, here `204`, to distinguish a request that passed security from one blocked by a filter.

If CSRF has been disabled or the endpoint is CSRF-exempt, a request without a token can proceed normally. In that case, `403` is not the right expectation; adjust the test based on the real policy.

## 3. Servlet: three control cases with MockMvc

Test dependencies must include `spring-security-test`. With Maven, the corresponding dependency is:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Gradle:

```groovy
testImplementation 'org.springframework.security:spring-security-test'
```

The following test uses Spring Security's request post-processors:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfTokenCasesTest {

    @Autowired
    MockMvc mvc;

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void withoutToken_isForbidden() throws Exception {
        mvc.perform(post("/demo/change-email"))
            .andExpect(status().isForbidden());
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void withValidToken_succeeds() throws Exception {
        mvc.perform(post("/demo/change-email").with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void withInvalidToken_isForbidden() throws Exception {
        mvc.perform(post("/demo/change-email")
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }
}
```

### Case A — Missing token

```java
mvc.perform(post("/demo/change-email"))
    .andExpect(status().isForbidden());
```

The request has a mock user thanks to `@WithMockUser` but **no** `_csrf` parameter or CSRF header. `CsrfFilter` evaluates the matcher, looks for the token in the request, and rejects it when no valid value is found.

In another test, if you intentionally omit an authenticated user, the application may return `401` or redirect to login, depending on the entry point and filter order. That makes the failure cause harder to isolate. Fix the identity when you need to focus on the CSRF mechanism.

### Case B — Valid token

```java
mvc.perform(post("/demo/change-email").with(csrf()))
    .andExpect(status().isNoContent());
```

`csrf()` generates and attaches a token matching Spring Security Test's mechanism. When the request carries a valid token, the CSRF filter lets it proceed. `204` comes from the demo controller; `csrf()` **does not itself return `204`** and does not guarantee sufficient permissions. If the authorization rule is `hasRole("ADMIN")` while the mock user only has `USER`, a request with a valid token will still return `403` due to authorization.

This is the crucial baseline case: it confirms the endpoint exists, is invoked with the same method and identity, and can execute after passing CSRF. In a real application, you should also verify data changes or expected service invocations.

### Case C — Invalid token

```java
mvc.perform(post("/demo/change-email")
        .with(csrf().useInvalidToken()))
    .andExpect(status().isForbidden());
```

`csrf().useInvalidToken()` intentionally sends a wrong token. This case simulates a request **containing data shaped like a CSRF token that is invalid**; it differs from sending no token at all. It verifies that the server does not merely check for the presence of the header or parameter.

There is no need to pick a random string yourself and guess the CSRF header name to write a negative case for MockMvc; the post-processor handles request preparation so the test intent stays clear.

## 4. Sending tokens via parameter and header

By default, MockMvc's `csrf()` attaches the token as a request parameter. You can test the header flow using `asHeader()`:

```java
@Test
@WithMockUser
void validHeader_isAccepted() throws Exception {
    mvc.perform(post("/demo/change-email")
            .with(csrf().asHeader()))
        .andExpect(status().isNoContent());
}

@Test
@WithMockUser
void invalidHeader_isRejected() throws Exception {
    mvc.perform(post("/demo/change-email")
            .with(csrf().asHeader().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

In web applications, HTML forms usually send the CSRF token via a hidden input, while JavaScript clients usually send it via a header. Neither approach changes the requirement that *the token must match the value the server expects*. Parameter/header names and token storage depend on the `CsrfTokenRepository` and request handler configuration: for example, `HttpSessionCsrfTokenRepository` and `CookieCsrfTokenRepository` do not share the same storage model.

These post-processors serve **server-side testing**. They do not replace real browser tests that fetch the token from the server, persist cookies/sessions, and send the token on the next request. For UIs using the `XSRF-TOKEN` cookie, the `X-XSRF-TOKEN` header may need corresponding handling; do not assume copying the cookie value to the header always works across every Spring Security configuration, especially when the request handler encodes or masks token values.

## 5. Testing over real HTTP: keeping the session consistent and changing one variable

When testing over HTTP, Playwright, RestAssured, or a `WebTestClient` connected to a live server, you must simulate the full token-issuing flow to accurately assert the **invalid token** case.

For example, if an application has a page/form or endpoint that provides a CSRF token, and the user logs in using a session cookie:

1. Log in or establish a session as supported by the application; keep the cookie jar.
2. Call a valid page/form or endpoint to obtain the CSRF token for **that exact session**. Save the token and cookies.
3. Send `POST` with the authenticated cookie/session but **without** the CSRF token: expect rejection.
4. Send `POST` with the same context, sending the **real token** via the configured parameter/header: expect the request to pass CSRF and reach the controller.
5. Send `POST` with the same context, sending a **modified token** (for example, changing one character) using the exact parameter/header name: expect rejection.

If the application rotates tokens in certain situations, re-fetch the token before the corresponding test. Do not use a token from session A to prove the valid flow for session B. A cross-session token can serve as an **additional negative case**, but do not mix it into the wrong-token-value control check.

A conceptual set of requests:

```text
Logged-in session: Cookie: SESSION=<same-session>
Actual token obtained from app: <valid-csrf-token>

A. POST /demo/change-email
   Cookie: SESSION=<same-session>
   [no CSRF header/parameter]               -> rejected

B. POST /demo/change-email
   Cookie: SESSION=<same-session>
   X-CSRF-TOKEN: <valid-csrf-token>         -> proceeds

C. POST /demo/change-email
   Cookie: SESSION=<same-session>
   X-CSRF-TOKEN: <altered-csrf-token>       -> rejected
```

The cookie name, header name, and token retrieval method in the example are illustrative placeholders; replace them with the actual configuration when running. If the endpoint uses `Authorization: Bearer ...`, you still must check whether CSRF is enabled in the chain; using JWT/OAuth2/OIDC does not automatically mean CSRF is disabled.

## 6. Reactive: control cases with WebTestClient

WebFlux applications use `SecurityWebFilterChain` and `ServerHttpSecurity`. In tests bound directly to the Spring application context, `SecurityMockServerConfigurers.springSecurity()` wires up security processing, `mockUser()` simulates an identity, and `csrf()` attaches a valid token.

Suppose a **Reactive** application has the same `POST /demo/change-email` path, a chain with CSRF enabled, and a controller returning `204`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveCsrfTokenCasesTest {

    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void missingToken_isForbidden() {
        client.mutateWith(mockUser("alice"))
            .post().uri("/demo/change-email")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void validToken_succeeds() {
        client.mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/demo/change-email")
            .exchange()
            .expectStatus().isNoContent();
    }
}
```

When you need to test an **invalid token on WebFlux**, run a test against the application's real repository and session: retrieve the token issued by the application for the current session, send a request with the same session while altering the token value in the appropriate header/parameter, and verify the request is rejected. This clearly tests the *wrong value* case instead of accidentally testing *never having had a token*. Servlet helpers such as `csrf().useInvalidToken()` in `SecurityMockMvcRequestPostProcessors` are not used with `WebTestClient`; the two toolkits have different APIs.

If `WebTestClient` connects over HTTP to a running server rather than binding to the application context, do not assume `mutateWith(csrf())` can automatically handle the full browser cookie/session and token-fetching lifecycle. Test using the real HTTP flow in the previous section.

## 7. When results differ from expectations: find the root cause before changing the test

| Symptom | Possibilities to check | How to verify |
| --- | --- | --- |
| Missing token returns `204` | CSRF disabled, request does not match CSRF matcher, a different chain is selected, or filters are not running in the test | Inspect `SecurityFilterChain`/`SecurityWebFilterChain`, `csrf.disable()`, matchers, and client setup. |
| Missing token returns `401` or redirect | Request is unauthenticated, or an entry point intervenes | Fix the identity with `@WithMockUser`/`mockUser()`; check filter order and status codes in the real app. |
| Valid token still returns `403` | Missing permissions, token does not match session/repository, header/parameter mismatch, or another rule rejects it | Check user authorities, session, field names, token repository, and security filter chain. |
| Invalid token is still accepted | Endpoint is CSRF-exempt; request hits a different chain; test skips security filters | Test the same request without a token, check exemptions, `@AutoConfigureMockMvc`, and security config. |
| MockMvc tests always return `200/204` even without a token | `standaloneSetup` used without Spring Security, or `addFilters = false` | Configure MockMvc with `springSecurity()` or run an integration test loading the real filters. |
| Tests fail intermittently depending on execution order | Session/token state leaking across tests, shared data dependencies, or token rotation | Isolate context per test; keep cookies/tokens synchronized and reset data appropriately. |

For an application with multiple chains, inspect the chain **selected for the specific request under test**. `/api/**` endpoints may have a different CSRF policy than `/web/**`; calling `csrf.disable()` in one chain says nothing about the remaining chains. For requests using `permitAll()`, only the **authorization** rule is relaxed; CSRF may still require a token.

## 8. Raising test quality: protect data, not just status codes

A reliable test suite also verifies that **rejected requests cause no side effects**. For example, with an email-change feature:

- Record the test account's initial email.
- Send a request without a token and read the email back: it must remain unchanged.
- Send a request with an invalid token and read the email back: it must remain unchanged.
- Send a request with a valid token, sufficient permissions, and valid input, then read the email back: it must change as expected.

If writing unit/integration tests with a mocked service, you can use Mockito to verify the service is **not invoked** in the two negative cases and **invoked exactly once** in the positive case; in real integration tests, prefer checking data state. This guards against bugs where a controller executes part of an operation before the system returns an error response.

Beyond the core trio, add meaningful variations for your specific configuration:

| Variation | Objective |
| --- | --- |
| Valid token in header and valid token in form parameter | Confirm the token submission paths the application actually supports. |
| Token belonging to another session | Detect acceptance of tokens from the wrong session context. |
| Missing token on a safe `GET` request | Prove `GET` is not blocked by CSRF under the default matcher, if the endpoint has a GET handler. |
| Valid token but user lacks permissions | Verify CSRF and authorization are two independent check layers. |
| `POST` to an intentionally CSRF-exempt endpoint | Confirm the exemption matches the exact path; still verify webhook/signature validation or other appropriate protections. |
| Sending an invalid token on a request with mock JWT/OAuth2/OIDC | Verify CSRF according to the actual chain configuration, not by inferring outcomes from the authentication type alone. |

With `jwt()`, `oauth2Login()`, `oidcLogin()`, or `@WithMockUser`, the rule remains: **authentication mutators establish the authentication context; the CSRF token must be provided separately if the chain requires it**. Applications may design Bearer-token APIs without CSRF because they do not rely on browser-sent credentials, but you must look at the actual configuration and threat model before setting test expectations.

## 9. Self-check exercise

A Servlet application has `POST /account/avatar`, `POST /integrations/webhook`, and `GET /account/avatar`. CSRF is enabled by default, with `/integrations/webhook` declared in `ignoringRequestMatchers`. The avatar endpoints require login.

Predict the outcome of the following five requests **assuming matching handlers exist**:

1. Authenticated user, `POST /account/avatar`, no token.
2. Authenticated user, `POST /account/avatar`, `.with(csrf())`.
3. Authenticated user, `POST /account/avatar`, `.with(csrf().useInvalidToken())`.
4. Authenticated user, `GET /account/avatar`, no token.
5. `POST /integrations/webhook`, no token, permitted by authorization configuration.

**Answer:** (1) rejected by CSRF; (2) passes CSRF and proceeds to the avatar handler; (3) rejected by CSRF; (4) no CSRF token required under the default matcher; (5) not blocked by CSRF due to the configured exception. Specific HTTP success status codes for (2), (4), and (5) can only be confirmed once you know the controller and other policies.

## Key Takeaways

The three cases — **missing token – valid token – invalid token** — form the minimum control set to prove CSRF is active on a given endpoint. Keep method, path, identity, permissions, and session constant when comparing; use MockMvc's `csrf()`/`csrf().useInvalidToken()` or WebTestClient's `csrf()` according to application type; verify both HTTP responses and side effects. When results are unexpected, start from the actual chain, matcher, repository, and authentication mechanism before altering test expectations.
