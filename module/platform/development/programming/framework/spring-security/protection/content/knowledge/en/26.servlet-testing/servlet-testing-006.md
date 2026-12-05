# Using csrf().useInvalidToken() for Invalid Token Cases

> **Chapter:** Servlet Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers with Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure Servlet/Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.  
> **Focus:** With Spring Security Test for Servlet, `MockMvc.perform(post(...).with(csrf().useInvalidToken()))` simulates **a request that submits a CSRF token, yet the token is invalid**. Unlike omitting `csrf()` altogether (a missing-token request), this variant proves Spring Security does not merely check for token presence, but **validates the token value**.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the meaning of `SecurityMockMvcRequestPostProcessors.csrf().useInvalidToken()` in `spring-security-test`.
2. Distinguish **missing CSRF token**, **invalid CSRF token**, and **valid CSRF token**, with tests for all three cases.
3. Use `csrf().useInvalidToken()` to send an invalid token via a **request parameter** and `csrf().asHeader().useInvalidToken()` to send an invalid token via an **HTTP header**.
4. Understand why arbitrary dummy tokens via `.param("_csrf","abc")`/`.header("X-CSRF-TOKEN","abc")` do not completely replace the helper when deterministic tests are needed.
5. Verify that an authenticated browser POST with an invalid token is blocked by the CSRF filter; verify the controller/service causes zero side effects.
6. Include a positive control `with(csrf())` or `with(csrf().asHeader())` proving the handler **is permitted to run** with the same user, payload, and valid role.
7. Distinguish a 403 from `CsrfFilter` from a 403 due to missing roles, CORS, method security, or business authorization.
8. Explain why `permitAll()` does not exempt CSRF; anonymous public POSTs can still require tokens.
9. Test form login/logout with invalid tokens, especially since CSRF failures can mask password authentication tests.
10. State the responsibilities of `CsrfTokenRepository`, `CsrfTokenRequestHandler`, masked/XOR tokens, and deferred tokens.
11. Write integration tests fetching a token from the server/session A and then submitting a tampered token or replaying it in session B **without relying solely on helpers**.
12. Explain the CSRF risks of cookies/sessions and the conditions under which a Bearer-only API can have a different CSRF policy.
13. Know why browser preflight OPTIONS is not equivalent to an actual POST carrying a CSRF header.
14. Diagnose failures when a negative invalid-token test returns 200/302/401/404 instead of 403.
15. State MockMvc's limitations relative to Servlet containers, reverse proxies, browser cookies, CORS, CSP/HSTS, and WebFlux.

## 2. The Core Line: Sending an Invalid Token Instead of a Missing Token

Example:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice")
        .with(csrf().useInvalidToken()))
    .andExpect(status().isForbidden());
```

Meaning of each component:

- `post("/account/profile")` creates an unsafe request subject to the browser chain's CSRF protection.
- `with(user("alice").roles("USER"))` mocks an authenticated principal; it **does not** generate a CSRF token.
- `param("displayName", "Alice")` supplies valid business input to avoid confusion with binding errors.
- `with(csrf().useInvalidToken())` attaches an **invalid CSRF token** to the test request. By default, the submitted token sits in the **request parameter** (typically `_csrf`).
- `status().isForbidden()` expects 403 from the CSRF filter under standard Servlet config; to confirm the rejection source, pair it with a valid counterpart and verify side effects.

Compared to a request completely missing a token:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice"))
    .andExpect(status().isForbidden());
```

Same 403 status, yet **the simulated cause differs**: one request submits no token; the other submits a token that fails to match the expected token. The server must reject both.

Valid-token control:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice")
        .with(csrf()))
    .andExpect(status().isNoContent());
```

The third test proves the handler runs when CSRF is valid, separating "controller always returns 403" from CSRF validation genuinely rejecting invalid tokens.

### 2.1. Summary Table

| MockMvc Setup | Token Submitted? | Valid? | Expected Result in Browser Chain |
|---|---|---|---|
| No `csrf()` call | No | N/A | Typically 403 (missing token) |
| `with(csrf().useInvalidToken())` | Yes | No | Typically 403 (invalid token) |
| `with(csrf().asHeader().useInvalidToken())` | Yes, via header | No | Typically 403 |
| `with(csrf())` | Yes, via parameter | Yes | CSRF passes; permissions/handler decide |
| `with(csrf().asHeader())` | Yes, via header | Yes | CSRF passes; permissions/handler decide |
| Arbitrary `.param("_csrf","abc")` | Yes | Unsure | Accepted only if matching expected token and handler |

**Never conclude:** "We got 403 so `CsrfFilter` definitely works." Missing user roles, wrong API chains, CORS, or custom controllers can also return 403.

## 3. Attack Context: Why Must Invalid Tokens Be Rejected?

A web application using session cookies can be triggered by an external site into performing state-changing requests. The browser automatically attaches cookies per `SameSite`/site rules, while the attacker normally cannot read a valid session-bound CSRF token from the application's origin.

In that threat model, tokens need three properties:

1. **Not merely present syntactically**: the client must submit the token matching the repository/handler.
2. **Not guessable or readable from untrusted origins**: tokens are issued/used per session/cookie/site context and protected from leaks.
3. **Rejected when wrong or stale**: an arbitrary submitted token, a rotated token, or a token from another context must never substitute for the expected token.

A broken implementation like "if `_csrf` parameter is non-null, allow" is vulnerable; the `csrf().useInvalidToken()` negative test is designed to catch such relaxation within the scope of application-level CSRF filter testing.

### 3.1. CSRF Is Not Authentication

A CSRF token **grants no identity** and does not prove a user is authorized to modify data. An invalid token must be rejected even when principal `alice` is authenticated; a valid token does not make an anonymous user authenticated.

### 3.2. CORS and SameSite Do Not Replace Invalid-Token Tests

CORS restricts cross-origin JavaScript from reading responses and using certain cross-origin request patterns; it does not replace token validation. `SameSite` cookies mitigate some scenarios, yet do not eliminate all request forgery cases—especially across subdomains, browser/site behaviors, and credential paths.

## 4. Servlet Processing Flow: Three Rejection Points to Distinguish

```mermaid
flowchart TD
    R["MockMvc POST /account/profile"] --> FILTER["Spring Security FilterChainProxy"]
    FILTER --> MATCH{"Does request match a chain with CsrfFilter?"}
    MATCH -- "No" --> BYPASS["May reach MVC without CSRF protection"]
    MATCH -- "Yes" --> UNSAFE{"Does CSRF matcher require a token?"}
    UNSAFE -- "No" --> NEXT["Authentication/authorization"]
    UNSAFE -- "Yes" --> EXPECTED["CsrfTokenRepository and request handler"]
    EXPECTED --> COMPARE{"Does submitted token match expected token?"}
    COMPARE -- "Missing" --> MISS["403 missing CSRF"]
    COMPARE -- "Invalid" --> INVALID["403 invalid CSRF"]
    COMPARE -- "Valid" --> NEXT
    NEXT --> AUTH{"Logged in and authorized?"}
    AUTH -- "No" --> DENY["302 login / 401 / 403"]
    AUTH -- "Yes" --> MVC["DispatcherServlet → Controller → Service"]
```

`FilterChainProxy` picks the matching security chain; `CsrfFilter` checks the request matcher and token. When the token is invalid, it typically throws `InvalidCsrfTokenException` routed through access-denied handling; when missing, it may throw `MissingCsrfTokenException`. Code/status details depend on Spring Security version and custom handlers.

**Important:** A `403` can also come from `AuthorizationFilter`/method security; to test a role rule, supply valid CSRF first. To test invalid CSRF, use a principal with sufficient role and valid input so no other failure masks the outcome.

### 4.1. Safe vs. Unsafe HTTP Methods

Under common default CSRF matchers in Servlet, `GET`, `HEAD`, `OPTIONS`, and `TRACE` are treated as safe methods; `POST`, `PUT`, `PATCH`, and `DELETE` typically require a CSRF token when CSRF is enabled on the chain.

If you attach `with(csrf().useInvalidToken())` to a GET, the filter **may skip token validation** because GET is not required by the matcher; the test still returns 200. That does not mean the CSRF filter failed to detect a bad token—only that the method did not require a token under the matcher.

**Never put state mutations on GET** just because default CSRF ignores GET.

## 5. Spring Security Test Variants to Know

Servlet test API:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
```

Variants:

```java
// Request submits no token via helper.
mvc.perform(post("/account/profile"));

// Valid token via request parameter:
mvc.perform(post("/account/profile")
        .with(csrf()));

// Invalid token via request parameter:
mvc.perform(post("/account/profile")
        .with(csrf().useInvalidToken()));

// Valid token via HTTP header:
mvc.perform(post("/account/profile")
        .with(csrf().asHeader()));

// Invalid token via HTTP header:
mvc.perform(post("/account/profile")
        .with(csrf().asHeader().useInvalidToken()));
```

`csrf()` returns a `RequestPostProcessor` for MockMvc. Both `asHeader()` and `useInvalidToken()` are test-request builder options; they **do not alter production protection configuration**.

### 5.1. Parameter and Header Are Two Delivery Paths for Submitted Tokens

In common configurations:

- `HttpSessionCsrfTokenRepository`: parameter `_csrf`; HTTP header `X-CSRF-TOKEN`.
- `CookieCsrfTokenRepository`: cookie `XSRF-TOKEN`; HTTP header `X-XSRF-TOKEN`.

Names and resolution can be customized; never hardcode when an app uses a different repository/request handler. `useInvalidToken()` combines with `asHeader()` to test whichever path the real frontend uses.

### 5.2. Invalid Does Not Mean Completely Absent

`.with(csrf().useInvalidToken())` intentionally submits **an invalid value** through test abstraction. Do not treat it as the sole way to test `MissingCsrfTokenException`; to test missing tokens, **omit the token**.

To test an HTTP response mapper distinguishing "token missing" from "token invalid" in a custom app, you may need to inspect the exact exception via filter-level tests/logs/mapped error codes. A shared 403 status for both does not prove the mapper distinguishes them.

### 5.3. Helpers Do Not Submit Real Credentials

`csrf().useInvalidToken()` does not test passwords, session login, or JWT signatures. Use `@WithMockUser`/`with(user())` to place an authenticated principal in the test security context, or send real login/Bearer requests in another integration test.

## 6. Setting Up Dependencies for Servlet MockMvc

Gradle Kotlin DSL example:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}

tasks.test {
    useJUnitPlatform()
}
```

Gradle Groovy DSL:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}

test {
    useJUnitPlatform()
}
```

Maven in a project using Spring Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Use `spring-security-test` in the same version family as runtime `spring-security-web/config`. APIs in examples fit common Spring Security 6+/Spring Boot 3+; when upgrading, verify packages/deprecations and test support. Requires JUnit Jupiter and Spring MVC Test on the classpath.

**Dependencies only provide helpers—they do not automatically attach Servlet security filters to every MockMvc builder.**

## 7. Attaching the Security Filter Chain to MockMvc Before Testing Invalid Tokens

Typical Spring Boot integration test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class CsrfInvalidTokenTest {

    @Autowired
    MockMvc mvc;
}
```

In Boot versions supporting this annotation, `@AutoConfigureMockMvc` normally adds Servlet filters from the application context (`addFilters=true` by default). Still verify that the real security config loads and URLs match the CSRF-enabled chain.

When building manually:

```java
@SpringBootTest
class ExplicitFilterMockMvcTest {

    @Autowired
    WebApplicationContext context;

    MockMvc mvc;

    @BeforeEach
    void setup() {
        mvc = MockMvcBuilders
            .webAppContextSetup(context)
            .apply(springSecurity())
            .build();
    }
}
```

Imports:

```java
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
```

### 7.1. Setups That Mislead Learners

```java
// Intentionally omits filters from Boot MockMvc:
@AutoConfigureMockMvc(addFilters = false)
```

```java
// Builds controller only without pulling FilterChainProxy:
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(controller)
    .build();
```

If security filters do not run, the submitted invalid token is ignored completely: the controller returns 204/200 per its own logic. **Never "fix" tests by removing `useInvalidToken()` and concluding the app is safe.**

### 7.2. Canary Test When Filters Actually Run

Create a private POST with a sufficiently privileged principal and valid payload:

- `without csrf` → 403.
- `with csrf().useInvalidToken()` → 403.
- `with csrf()` → 204.

With identical URL/handler/identity, these three probes observe CSRF validation. To prove the exact filter ran, inspect filter setup/chain selection, logs, and business side effects alongside statuses.

### 7.3. `@WebMvcTest` Needs the Right Security Config

An MVC slice may load security defaults differing from production if custom `SecurityFilterChain`/`CsrfTokenRepository` beans are not imported. If a test expects invalid CSRF 403 while production disables CSRF for that endpoint, the slice can give misleading conclusions. Import the actual policy under test or use `@SpringBootTest`. Standalone MockMvc is only for controller unit tests unless filters are explicitly integrated properly.

## 8. Configuring the Servlet SecurityFilterChain for the Fixture

Let us use a browser chain with form login, sessions, and CSRF enabled:

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class BrowserCsrfSecurityConfig {

    @Bean
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/login", "/csrf", "/public/**")
                    .permitAll()
                .requestMatchers(HttpMethod.POST,
                    "/public/feedback").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }
}
```

The fixture is designed to exercise these cases:

| URL | Authorization Rule | For POST, CSRF? |
|---|---|---|
| `GET /account` | Authenticated | Not required under default matcher |
| `POST /account/profile` | Authenticated | Yes |
| `POST /public/feedback` | `permitAll` | Yes |
| `POST /admin/settings` | `ROLE_ADMIN` | Yes |
| `POST /login` | Form login processing | Yes |
| `POST /logout` | Logout | Yes |
| `GET /csrf` | Public token-issuing endpoint | No submitted token required |

### 8.1. Note That `permitAll()` and CSRF Are Different Layers

`requestMatchers(...).permitAll()` governs HTTP authorization only. `CsrfFilter` can still reject an anonymous POST to a public URL if a token is missing or invalid. If a public frontend has a POST form, issue a token for the anonymous form per policy.

### 8.2. Security Headers Do Not Replace Token Validity

`Content-Security-Policy`, `X-Content-Type-Options`, `Strict-Transport-Security`, session cookie flags, and the HTTP firewall complement browser/HTTP defense. A strong CSP does not make an invalid CSRF token valid; HSTS does not replace CSRF validation either.

## 9. Controller Fixture with Measurable Side Effects

Define a domain service interface so tests verify rejections happen before any mutation:

```java
package example.web;

public interface ChangeRecorder {
    void profileUpdated(String displayName);
    void adminSettingsUpdated(String theme);
    void feedbackSaved(String message);
}
```

Controller:

```java
package example.web;

import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.*;

@RestController
class BrowserController {

    private final ChangeRecorder recorder;

    BrowserController(ChangeRecorder recorder) {
        this.recorder = recorder;
    }

    @GetMapping("/account")
    ResponseEntity<String> account() {
        return ResponseEntity.ok("account");
    }

    @PostMapping("/account/profile")
    ResponseEntity<Void> update(
            @RequestParam String displayName) {
        recorder.profileUpdated(displayName);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/public/feedback")
    ResponseEntity<Void> feedback(
            @RequestParam String message) {
        recorder.feedbackSaved(message);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/admin/settings")
    ResponseEntity<Void> admin(
            @RequestParam String theme) {
        recorder.adminSettingsUpdated(theme);
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/csrf")
    Map<String, String> csrf(
            @RequestAttribute("_csrf") CsrfToken csrfToken) {
        return Map.of(
            "parameterName", csrfToken.getParameterName(),
            "headerName", csrfToken.getHeaderName(),
            "token", csrfToken.getToken());
    }
}
```

The app/test must supply a `ChangeRecorder` bean; you can use a test implementation or Mockito mock in the test context matching your Spring Boot version (`@MockBean` in older versions, `@MockitoBean` in newer versions). Positive examples expect 204 **only when both controller and recorder exist**.

### 9.1. Why Is a Valid Payload Required?

If `update(@RequestParam String displayName)` lacks its parameter, MVC returns 400 once CSRF passes. If an invalid-CSRF test omits the payload, invalid and valid requests could diverge due to validation; keep `.param("displayName","Alice")` across every case in the comparison pair.

### 9.2. When Blocked by the CSRF Filter, the Controller Must Not Run

A proper 403 must **not invoke** `recorder.profileUpdated(...)`. If a Mockito mock is injected into the controller, verify zero interactions after negative cases and one interaction after the valid positive case. Reset mock history between tests.

## 10. First Three Tests: Missing, Invalid, Valid

```java
@SpringBootTest
@AutoConfigureMockMvc
class InvalidCsrfTripletTest {

    @Autowired
    MockMvc mvc;

    @Test
    void missingTokenIsForbidden() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidTokenIsForbidden() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice")
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void validTokenCanReachController() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice")
                .with(csrf()))
            .andExpect(status().isNoContent());
    }
}
```

Imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

### 10.1. Why Does an Invalid-Token Negative Test Need a Positive Control?

If the endpoint always returns 403 due to role mismatch or a controller always denying, both invalid and valid return 403, making the invalid test "pass" without proving CSRF. The positive `with(csrf())` must reach the controller/204 with the exact same user/path/input so token validity is clearly the sole variable.

### 10.2. Crucial Check: Invalid Tokens Cause No Mutations

If the controller invokes `recorder`, a test can add:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice")
        .with(csrf().useInvalidToken()))
    .andExpect(status().isForbidden());

verify(recorder, never()).profileUpdated(anyString());
```

Meaningful only if `recorder` is a **truly injected** mock bean, has no leftover interactions from other tests, and the positive case definitely invokes it. Never let an unrelated mock that is always "never called" give a false sense of security.
## 11. Invalid Token in Request Parameter vs. Invalid Token via HTTP Header

`csrf().useInvalidToken()` defaults to sending the invalid submitted token as a **request parameter**. When an AJAX/JSON frontend sends CSRF tokens in headers, test the `csrf().asHeader().useInvalidToken()` variant.

### 11.1. Invalid Parameter

```java
@Test
void invalidParameterTokenMustBeRejected()
        throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

A default `CsrfTokenRepository` typically uses parameter `_csrf`, though names can be customized. The test helper reads metadata matching test integration; in real token-issuance tests, read `CsrfToken.getParameterName()` from the server.

### 11.2. Invalid Header

```java
@Test
void invalidHeaderTokenMustBeRejected()
        throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf().asHeader().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

In common session-repository configs, the header name is typically `X-CSRF-TOKEN`; with cookie repositories, typically `X-XSRF-TOKEN`. Never mix up the two names. HTTP header names are case-insensitive, yet `X-CSRF-TOKEN` and `X-XSRF-TOKEN` are **two different headers**.

### 11.3. Positive Header Control

```java
@Test
void validHeaderTokenAllowsRequestToProceed()
        throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf().asHeader()))
        .andExpect(status().isNoContent());
}
```

An invalid-header test without a valid-header counterpart could be fooled by a custom `CsrfTokenRequestHandler` that supports no headers at all. Two tests both using `asHeader()` and differing only by invalid/valid raise confidence.

### 11.4. Token Location Matrix

| Submitted Value | Location | Test API | Expected per Fixture |
|---|---|---|---|
| None | None | Omit CSRF helper | 403 |
| Invalid | Parameter | `csrf().useInvalidToken()` | 403 |
| Valid | Parameter | `csrf()` | 204 |
| Invalid | Header | `csrf().asHeader().useInvalidToken()` | 403 |
| Valid | Header | `csrf().asHeader()` | 204 |

This reflects the sample browser chain policy with a valid principal and payload; an API using a CSRF-disabled chain may not follow this matrix. Never reuse an API-chain fixture and conclude all browser CSRF works.

## 12. Why Is Hardcoding `_csrf=abc` or `X-CSRF-TOKEN: abc` Insufficient?

Example:

```java
// Literal token with no matching expected value:
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice")
        .param("_csrf", "abc"))
    .andExpect(status().isForbidden());
```

Without a matching valid expected token in the repository, an arbitrary literal does not become valid. Similarly:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice")
        .header("X-CSRF-TOKEN", "abc"))
    .andExpect(status().isForbidden());
```

**Differences in purpose:**

- `csrf().useInvalidToken()`: uses Spring Security's testing API to intentionally generate a mismatched submitted token, avoiding reliance on a fixed string.
- Manually set `.param(...)`/`.header(...)`: tests the client wire protocol or a real server-issued token. To be sure it is "wrong", you must know the expected token/session/cookie in use.
- GET real token → alter one byte/swap token → POST: tests token issuance/rotation and request handler integration in the client flow.

### 12.1. Never Write Fake CSRF Checks in Controllers

Do not do this:

```java
// Flawed defense model if checking presence alone:
if (request.getParameter("_csrf") != null) {
    recorder.profileUpdated("Alice");
}
```

Spring Security's CSRF filter validates the submitted value against the expected value via repository/handler—not a business controller checking "is parameter present". Invalid tests must fail if code relaxes policy to presence-only checks; negative controls must also verify the controller is not invoked.

### 12.2. When Testing Headers, Avoid Sending Both a Valid Parameter and an Invalid Header

A real request could send both a CSRF parameter and a header. Depending on `CsrfTokenRequestHandler`, the header may take precedence when present. To test an **invalid header**, never accidentally attach `with(csrf())` (valid parameter) on the same request, as it can mask the cause or make results precedence-dependent.

Test them separately:

- Invalid parameter, **no** CSRF header.
- Invalid header, **no** CSRF parameter.
- Valid parameter or valid header as controls.

If an app intentionally accepts both simultaneously, define the precedence/security policy and write dedicated tests for conflict cases.

## 13. Do Not Put an Invalid Token on a GET and Conclude CSRF Is Broken

This example is not an effective negative test under the default matcher:

```java
mvc.perform(get("/account")
        .with(user("alice").roles("USER"))
        .with(csrf().useInvalidToken()))
    .andExpect(status().isOk());
```

A safe GET usually **does not require CSRF validation**. It still returns 200 when sent an invalid token because Spring Security does not treat GET as unsafe by default. The same holds for `HEAD`/`OPTIONS`/`TRACE` under the default matcher.

If an app configures a custom matcher requiring tokens on other methods, outcomes must follow that matcher. Never treat a state-changing GET as "safe" merely because `CsrfFilter` does not block it.

### 13.1. Cover All of POST/PUT/PATCH/DELETE

A regression suite should cover every method that actually mutates data:

```java
@Test
void patchWithInvalidTokenIsForbidden()
        throws Exception {
    mvc.perform(patch("/account/profile")
            .with(user("alice").roles("USER"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"New\"}")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}

@Test
void deleteWithInvalidTokenIsForbidden()
        throws Exception {
    mvc.perform(delete("/account/sessions/old")
            .with(user("alice").roles("USER"))
            .with(csrf().asHeader().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

Ensure matching endpoints/handlers exist for positive counterparts; here invalid tokens are typically blocked before MVC mapping, so even a non-existent route can return 403. **Without a positive case sending a valid token to the actual handler**, you cannot claim the suite tests protection for the real operation.

### 13.2. A Custom CSRF Matcher Checking Only POST Is Dangerous When PUT/PATCH/DELETE Exist

Anti-pattern example:

```java
// DO NOT copy verbatim to production if PUT/PATCH/DELETE
// also mutate state: this matcher checks only POST.
http.csrf(csrf -> csrf.requireCsrfProtectionMatcher(
    request -> "POST".equals(request.getMethod())));
```

If the app exposes DELETE/PUT/PATCH while the matcher checks only POST, those requests can mutate data without tokens. Running invalid-token tests across each unsafe method catches unprotected gaps; design policies around method semantics and threat-modeled exceptions.

## 14. `permitAll()` Does Not Exempt Valid CSRF Token Requirements

In the sample browser config:

```java
.requestMatchers(HttpMethod.POST, "/public/feedback")
    .permitAll()
```

Even though anonymous access is permitted by authorization, unsafe POSTs still require a token:

```java
@Test
void publicPostWithInvalidCsrfIsForbidden()
        throws Exception {
    mvc.perform(post("/public/feedback")
            .param("message", "Hello")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}

@Test
void publicPostWithValidCsrfIsAllowed()
        throws Exception {
    mvc.perform(post("/public/feedback")
            .param("message", "Hello")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

This test pair is strong because **no Authentication is injected**. Invalid tokens are still rejected, while valid tokens pass `permitAll()` authorization. It proves the CSRF condition is independent of whether the user has logged in.

### 14.1. Must Tokens Be Issued for Anonymous Public Forms?

Yes, if a public POST form falls under CSRF protection. The server can render the token into a hidden form field or issue it via an appropriate endpoint/response. Without a mechanism for anonymous users to obtain a valid token, public forms cannot be submitted; that is a client-server design task, not a reason to turn off CSRF.

### 14.2. Webhooks Not Using Browser Credentials Are a Separate Threat Model

A machine-to-machine webhook authenticating solely via HMAC signatures, timestamps, and anti-replay—without accepting browser auto-credentials—need not require browser CSRF tokens. Design a CSRF exception/chain tightly scoped to the webhook matcher rather than disabling CSRF across the entire browser chain just because a webhook POST returned 403.

## 15. CSRF 403 Differs from Authorization 403 Despite Identical Status

For `POST /admin/settings`, the controller requires ADMIN; the CSRF filter checks tokens before authorization:

| Principal | CSRF Token | Expected Status | Rejecting Layer |
|---|---|---|---|
| Anonymous | Missing | 403 per browser fixture | CSRF |
| Anonymous | Valid | 302 login | Authentication |
| USER | Invalid | 403 | CSRF |
| USER | Valid | 403 | Role |
| ADMIN | Invalid | 403 | CSRF |
| ADMIN | Valid | 204 | Handler |

Two tests both returning 403 with different goals:

```java
@Test
void adminWithInvalidTokenIsDeniedByCsrf()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .param("theme", "dark")
            .with(user("root").roles("ADMIN"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}

@Test
void userWithValidTokenIsDeniedByRole()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .param("theme", "dark")
            .with(user("alice").roles("USER"))
            .with(csrf()))
        .andExpect(status().isForbidden());
}
```

Positive control:

```java
@Test
void adminWithValidTokenCanReachHandler()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .param("theme", "dark")
            .with(user("root").roles("ADMIN"))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

**A common mistake:** Testing only USER + invalid CSRF returning 403 still passes if `hasRole("ADMIN")` is deleted, because CSRF blocks earlier. To prove the role rule, **you must supply valid CSRF**.

### 15.1. Do Not Confuse `roles` and `authorities`

`user("alice").roles("USER")` generates `ROLE_USER` by convention. For OAuth2 Resource Servers, scope authorities are typically `SCOPE_orders.read`; roles and scopes are not interchangeable. When testing CSRF on browser role routes, pick the right principal type and sufficient role so authority mismatches never obscure negative results.

## 16. Anonymous with Invalid CSRF vs. Anonymous with Valid CSRF

Anonymous + invalid token test:

```java
@Test
void anonymousInvalidTokenIsStillRejected()
        throws Exception {
    mvc.perform(post("/account/profile")
            .param("displayName", "Alice")
            .with(anonymous())
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

In the sample browser chain, the CSRF filter returns 403 **before the authentication entry point**. If testing anonymous with a valid token:

```java
@Test
void anonymousValidTokenMustStillLogIn()
        throws Exception {
    mvc.perform(post("/account/profile")
            .param("displayName", "Alice")
            .with(anonymous())
            .with(csrf()))
        .andExpect(status().is3xxRedirection());
}
```

Those are two independent failure paths. Being CSRF-valid does not make anonymous authenticated; an invalid token can be blocked before a login redirect occurs.

Custom handlers or API entry points may return 401/403 differently, so inspect your exact security config/expected response owner instead of copying statuses from an incompatible project.

## 17. JSON/AJAX: Invalid Header Tokens Are More Realistic Than Invalid Parameters

An SPA typically sends a JSON body and a CSRF token via header:

```http
POST /account/json-profile HTTP/1.1
Cookie: JSESSIONID=...
Content-Type: application/json
X-CSRF-TOKEN: <server-issued-token>

{"displayName":"Alice"}
```

Create a JSON controller fixture:

```java
record ProfileUpdate(String displayName) {}

@PostMapping("/account/json-profile")
ResponseEntity<Void> updateJson(
        @RequestBody ProfileUpdate input) {
    recorder.profileUpdated(input.displayName());
    return ResponseEntity.noContent().build();
}
```

Invalid-header test:

```java
@Test
void ajaxJsonPostWithWrongCsrfHeaderIsForbidden()
        throws Exception {
    mvc.perform(post("/account/json-profile")
            .with(user("alice").roles("USER"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Alice\"}")
            .with(csrf().asHeader().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

Valid-header counterpart:

```java
@Test
void ajaxJsonPostWithValidCsrfHeaderReachesHandler()
        throws Exception {
    mvc.perform(post("/account/json-profile")
            .with(user("alice").roles("USER"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Alice\"}")
            .with(csrf().asHeader()))
        .andExpect(status().isNoContent());
}
```

`csrf().useInvalidToken()` via parameter can also be rejected by the filter even on a JSON body, since the helper adds a request parameter independently of the body. Yet if the frontend **only sends headers**, test with headers to match the real path. Never write JSON `{"_csrf":"token"}` assuming `CsrfFilter` parses JSON fields; a custom handler would require dedicated design.

### 17.1. The Header Name Is Not Always `X-CSRF-TOKEN`

Session repositories typically use `X-CSRF-TOKEN`; cookie repositories typically use `X-XSRF-TOKEN`. The `asHeader()` test helper picks up matching metadata, yet a frontend hardcoding the wrong header name will still get 403 in production. Add wire-contract tests with the exact header name/value the real client sends when using an SPA.

## 18. Multipart, File Uploads, and Invalid Tokens

A file upload form is also an unsafe request:

```java
@Test
void multipartUploadWithInvalidCsrfMustBeRejected()
        throws Exception {
    MockMultipartFile image = new MockMultipartFile(
        "file", "avatar.png", "image/png",
        new byte[] {1, 2, 3});

    mvc.perform(multipart("/account/avatar")
            .file(image)
            .with(user("alice").roles("USER"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

If the frontend sends tokens in headers:

```java
mvc.perform(multipart("/account/avatar")
        .file(image)
        .with(user("alice").roles("USER"))
        .with(csrf().asHeader().useInvalidToken()))
    .andExpect(status().isForbidden());
```

Requires a `@PostMapping("/account/avatar")`/`MultipartFile` handler and a positive test with a valid token. Invalid tokens can be blocked before MVC parsing/handlers; MockMvc multipart builds a mock request and thus does not prove resource allocation in a real Servlet container.

**Production risk:** When the CSRF token sits inside a multipart body, the parser may have to run before the CSRF filter to extract the parameter; file bytes/temp storage might be processed before CSRF rejects. Header-based CSRF for uploads can be simpler, depending on browser/gateway/header policies. Add real HTTP upload tests to verify filter order, parser limits, and zero side effects.

## 19. Form Login: Invalid Tokens Block Before Password Checks

POST `/login` normally falls under CSRF when the browser form-login chain enables CSRF. Test:

```java
@Test
void loginWithCorrectPasswordButInvalidCsrfIsRejected()
        throws Exception {
    mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "correct-password")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

A 403 does not prove the password was wrong; `CsrfFilter` can terminate the request before `UsernamePasswordAuthenticationFilter`. To test password verification, supply **valid CSRF**:

```java
@Test
void wrongPasswordWithValidCsrfReachesAuthFilter()
        throws Exception {
    mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "wrong-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrlPattern("**/login?error"));
}
```

The failure URL follows the default form-login convention; custom handlers may return another status/URL. Requires an appropriate test user store and `PasswordEncoder`.

### 19.1. Invalid Token on Login Creates No Authenticated Session

After an invalid-CSRF login 403, do not assert 403 alone; verify no authenticated session/security context was stored and a subsequent private `GET /account` still requires login. Having a `MockHttpSession` object in a test does not prove a principal was authenticated.

### 19.2. Correct Login + Valid CSRF Needs Verification

```java
MvcResult login = mvc.perform(post("/login")
        .param("username", "alice")
        .param("password", "correct-password")
        .with(csrf()))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession session =
    (MockHttpSession) login.getRequest().getSession(false);

assertNotNull(session);

mvc.perform(get("/account").session(session))
    .andExpect(status().isOk());
```

Failed logins can also return 302; inspect `Location`/session and a subsequent private request to confirm success. When session fixation protection rotates the session ID, use the post-login session.

## 20. Logout: Invalid Tokens Must Not Arbitrarily Terminate Sessions

In a CSRF-enabled browser chain, POST logout normally requires a valid token:

```java
@Test
void logoutWithInvalidCsrfIsRejected()
        throws Exception {
    mvc.perform(post("/logout")
            .with(user("alice").roles("USER"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

This test proves CSRF validation rejects the logout request, yet because `with(user())` mocks the principal, it **does not** test real session login/logout. To verify session invalidation, perform a real login, keep the session, POST logout with an invalid token and verify the session/access remains intact per policy; then repeat with valid CSRF to log out and verify a new request is no longer authenticated.

```java
mvc.perform(post("/logout")
        .session(authenticatedSession)
        .with(csrf()))
    .andExpect(status().is3xxRedirection());
```

Session tests must create `authenticatedSession` from a real form-login fixture rather than assuming a pre-existing variable. Once logout invalidates the session, never unconditionally reuse the old session object for subsequent requests.

### 20.1. Token Lifecycle After Login/Logout

Spring Security can use `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` to clear the expected token upon authentication/logout. With deferred/lazy loading, an SPA may need to GET a fresh token after login/logout. Reusing an old token and getting 403 is a **stale token** scenario, distinct from a missing token.

When writing negative stale-token tests, capture real tokens before/after lifecycle events rather than using `csrf().useInvalidToken()` alone and claiming you proved rotation.
## 21. CSRF Token Repositories and Request Handlers: Why Is a Token "Invalid"?

In Servlet Spring Security, CSRF protection typically consists of:

- `CsrfTokenRepository`: creates, stores, and loads the expected token, such as `HttpSessionCsrfTokenRepository` or `CookieCsrfTokenRepository`.
- `CsrfTokenRequestHandler`: exposes the token on the request and resolves the submitted token from parameter/header, possibly handling XOR masking.
- `CsrfFilter`: consults the request matcher to determine which methods/paths need CSRF and compares submitted vs. expected tokens.
- Access-denied handling: decides the HTTP status/body when tokens are missing/invalid.

Invalid tokens can arise from multiple situations:

| Situation | Expected Token | Submitted Token | Conceptually Right Outcome |
|---|---|---|---|
| Browser omits CSRF | Present/generated | None | Deny |
| Client sends random string | Current session/cookie token | Mismatch | Deny |
| Client reuses token from another session | Session B's token | Session A's token | Deny |
| SPA sends old token after rotation | New token | Old token | Deny |
| Client sends raw cookie token while handler expects masked | Raw expected cookie token | Raw header decoded under wrong representation | Can deny until contract is aligned |
| Client sends wrong header name | Valid token in repository | Request handler finds nothing | Deny |
| Matching token/handler | Matching token | Submitted value resolved properly | CSRF passes; auth/roles still checked |

### 21.1. `HttpSessionCsrfTokenRepository`

With browser form-login/sessions, the repository normally stores the expected token in `HttpSession`. A GET issuing a token in session A followed by a POST in session A with that token must pass CSRF. Sending session A's token with session B must be rejected because session B's expected token does not match.

**Never claim `csrf().useInvalidToken()` proves session-bound isolation.** It only simulates an invalid submitted token in test abstraction; proving real isolation requires two sessions and server-issued tokens.

### 21.2. `CookieCsrfTokenRepository`

An SPA may receive an `XSRF-TOKEN` cookie, with JavaScript reading it and sending `X-XSRF-TOKEN` when the cookie is non-HttpOnly by design. The expected token resides in the cookie rather than being bound simply to `MockHttpSession`.

Thus "session A to B" token tests only make sense for a session repository. For a cookie repo, construct mismatched cookie/header cases and test omitting the CSRF cookie from the request.

### 21.3. Never Treat Token Presence as Valid

An effective test suite must prove requests submitting invalid values are denied. If custom CSRF protection only checks that a parameter/header **exists** before allowing, that is a design flaw; when using Spring Security's built-in `CsrfFilter`, never write your own "CSRF check" inside a controller instead of the framework.

## 22. Deferred Tokens and XOR Masking: Raw, Masked, and Stale Tokens

In modern Spring Security, CSRF tokens can be **deferred/lazy**: a GET that never touches the token avoids generating/storing one. `XorCsrfTokenRequestAttributeHandler` can also expose a **masked token** to mitigate BREACH in HTML/forms.

### 22.1. Why Can Form Tokens Differ from Repository Tokens?

The raw expected token in the session/cookie may be masked (XOR masking) before HTML rendering. The browser submits the masked value; the request handler unmasks it before comparing against the expected value. Therefore "raw token and submitted string differ" does not automatically mean the token is invalid. **Invalid** means the handler's resolved submitted value fails to match the expected token.

Do not write a negative test asserting "raw ≠ masked gives 403" when the handler is designed to accept masked tokens; positive tests should submit the real browser-issued value.

### 22.2. Lazy Token Issuance

A `GET /public/info` that does not touch the token may create no cookie/session token. A `GET /csrf` calling `csrfToken.getToken()` triggers issuance under deferred strategies. Asserting "every GET must set an XSRF cookie" is false under many configs.

### 22.3. SPAs Using Raw Cookie Tokens via Headers

When a frontend reads the raw CSRF cookie and sends `X-XSRF-TOKEN`, yet the default request handler expects an XOR-masked representation, POSTs may return 403 even though the cookie and header text match. Configure the request handler to support raw headers alongside masked form parameters if that is your app's contract.

Never disable CSRF or XOR protection globally to silence an integration test 403; determine which representation the frontend/client sends and how Spring Security resolves it.

### 22.4. Invalid Tokens After Login/Logout Can Be Expected Behavior

Authentication/logout can clear expected tokens. A client reusing a pre-login token to POST after login will be rejected; the client must fetch a fresh token per policy. Negative test `csrf().useInvalidToken()` simulates a bad value, yet **does not prove** token rotation is implemented properly.

## 23. End-to-End Tests in MockMvc: Valid Server-Issued Token Then Intentionally Tampered

Use the sample controller's GET token-issuing endpoint, then POST **without** `with(csrf())` to ensure the submitted value originates from the server.

### 23.1. GET Token Then Valid POST in Same Session

```java
@Test
void serverIssuedTokenWorksInSameSession()
        throws Exception {
    MockHttpSession session = new MockHttpSession();

    MvcResult issued = mvc.perform(get("/csrf")
            .session(session))
        .andExpect(status().isOk())
        .andReturn();

    String json = issued.getResponse()
        .getContentAsString();

    String parameterName =
        JsonPath.read(json, "$.parameterName");
    String submittedToken =
        JsonPath.read(json, "$.token");

    mvc.perform(post("/account/profile")
            .session(session)
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .param(parameterName, submittedToken))
        .andExpect(status().isNoContent());
}
```

Imports:

```java
import com.jayway.jsonpath.JsonPath;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
```

This is a **token issuance → submission** test. `with(user())` still mocks authentication; the test does not verify real password login.

### 23.2. Intentionally Submitting a Value Differing from the Server-Issued Token

In the same session, test a tampered value:

```java
@Test
void modifiedServerIssuedTokenIsRejected()
        throws Exception {
    MockHttpSession session = new MockHttpSession();

    MvcResult issued = mvc.perform(get("/csrf")
            .session(session))
        .andExpect(status().isOk())
        .andReturn();

    String json = issued.getResponse()
        .getContentAsString();

    String parameterName =
        JsonPath.read(json, "$.parameterName");
    String validToken =
        JsonPath.read(json, "$.token");

    // Append a character so the submitted value definitely
    // differs from the server-issued string; do not log the token.
    String wrongValue = validToken + "x";

    mvc.perform(post("/account/profile")
            .session(session)
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .param(parameterName, wrongValue))
        .andExpect(status().isForbidden());
}
```

If the handler uses XOR masking, appending a character may make the masked value fail decoding or decode differently from expected; either way it must be rejected. Avoid logging secrets in assertion failures/CI artifacts.

**This differs from `csrf().useInvalidToken()`**: the wrong token is derived from a real issued token. Thus the test simultaneously verifies token issuance, session persistence, and the request handler.

### 23.3. Token from Session A Sent in Session B

With `HttpSessionCsrfTokenRepository`:

```java
@Test
void tokenFromAnotherSessionIsRejected() throws Exception {
    MockHttpSession firstSession = new MockHttpSession();
    MockHttpSession secondSession = new MockHttpSession();

    MvcResult first = mvc.perform(get("/csrf")
            .session(firstSession))
        .andExpect(status().isOk())
        .andReturn();

    String json = first.getResponse().getContentAsString();
    String parameterName =
        JsonPath.read(json, "$.parameterName");
    String tokenFromFirst =
        JsonPath.read(json, "$.token");

    mvc.perform(post("/account/profile")
            .session(secondSession)
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .param(parameterName, tokenFromFirst))
        .andExpect(status().isForbidden());
}
```

This expectation applies only when the expected token is tied to the session; cookie/custom repos need different scenarios. Never share a single global mutable token/session across tests and accidentally let tokens match across sessions.

### 23.4. Testing Issued Tokens via HTTP Header

If the client uses headers, read `headerName` and `token` from GET and then POST:

```java
String headerName =
    JsonPath.read(json, "$.headerName");

mvc.perform(post("/account/profile")
        .session(session)
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice")
        .header(headerName, submittedToken))
    .andExpect(status().isNoContent());
```

This continues logically once `json`, `session`, and `submittedToken` are obtained from the same-session GET. With a custom handler expecting raw headers while GET returns a masked token, the flow differs; test the exact representation **the frontend uses**.

## 24. Testing Raw-Header CSRF Cookies: Mismatches Must Be Blocked

With `CookieCsrfTokenRepository` and an SPA request handler supporting raw-header tokens, a real flow can be:

1. GET endpoint/form emits the `XSRF-TOKEN` cookie.
2. Browser stores CSRF cookie and session cookie per policy.
3. JavaScript reads the raw cookie token when `HttpOnly=false`.
4. Actual POST returns the CSRF cookie and `X-XSRF-TOKEN` header.
5. Backend compares the submitted raw header with the expected token from the cookie.

### 24.1. Positive Cookie/Header Counterpart

```java
@Test
void cookieTokenWithMatchingHeaderCanPass()
        throws Exception {
    MvcResult issued = mvc.perform(get("/csrf"))
        .andExpect(status().isOk())
        .andReturn();

    Cookie csrfCookie = Arrays.stream(
            issued.getResponse().getCookies())
        .filter(c -> "XSRF-TOKEN".equals(c.getName()))
        .findFirst()
        .orElseThrow();

    mvc.perform(post("/account/profile")
            .cookie(csrfCookie)
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .header("X-XSRF-TOKEN", csrfCookie.getValue()))
        .andExpect(status().isNoContent());
}
```

Imports `jakarta.servlet.http.Cookie` and `java.util.Arrays`. This test requires **`CookieCsrfTokenRepository` + a raw-header-capable handler**; it cannot run unmodified against Section 8's default session fixture.

### 24.2. Negative Cookie/Header Mismatch

```java
mvc.perform(post("/account/profile")
        .cookie(csrfCookie)
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice")
        .header("X-XSRF-TOKEN", "wrong-token"))
    .andExpect(status().isForbidden());
```

If the CSRF cookie is omitted, there is no expected token from the same source and the request must also be rejected under cookie repository policy. Never hardcode a literal header value and treat it as valid without matching CSRF cookie/session state.

### 24.3. Why Do Test Helpers Sometimes Mask SPA Bugs?

`with(csrf().asHeader())` synthesizes a valid token via test abstraction even if the real frontend sends an old header name, lacks the cookie, or uses a broken raw/XOR handler. A real cookie/header test + negative mismatch catches bugs helpers do not simulate.

### 24.4. JavaScript-Readable Token Cookies Increase XSS Risk

`CookieCsrfTokenRepository.withHttpOnlyFalse()` can be used when SPAs need JS to read the CSRF cookie. However, it increases XSS impact; combine with CSP, output escaping, HTTPS, cookie flags, content security policy, and origin isolation. A CSRF token replaces neither XSS defense nor session/authentication.

## 25. CORS Preflight and Invalid CSRF Tokens Are Two Separate Tests

A cross-origin SPA sending JSON with a custom CSRF header usually triggers a preflight:

```http
OPTIONS /account/profile HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Preflight only declares **header names** intended for the actual POST; it typically carries no CSRF token value. Spring Security's default CSRF matcher requires no token on OPTIONS.

Therefore:

- OPTIONS preflight with a bad Origin/headers can be rejected by CORS.
- Valid OPTIONS preflight can return 200 **without JWT/session/CSRF**.
- Actual POST from an allowlisted Origin still requires authentication, a valid CSRF token, and the right role.
- Calling `csrf().useInvalidToken()` on OPTIONS is not an appropriate test for proving the backend rejects POSTs with invalid CSRF tokens.

### 25.1. Testing Valid Preflight

When the application has enabled a CORS source on the browser chain:

```java
@Test
void preflightForCsrfHeaderCanBeAccepted()
        throws Exception {
    mvc.perform(options("/account/profile")
            .header("Origin", "https://client.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "content-type,x-csrf-token"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Access-Control-Allow-Origin",
            "https://client.example.com"));
}
```

**Precondition:** Section 8's browser chain config does not call `cors()` yet; to run this test, add a `CorsConfigurationSource` allowlisting origin, method, headers, and (for cross-origin cookie auth) credentials policy. Do not assume preflight passes in an app without CORS enabled.

### 25.2. Actual POST with Valid Origin Yet Invalid CSRF

```java
@Test
void allowedOriginDoesNotMakeInvalidCsrfValid()
        throws Exception {
    mvc.perform(post("/account/profile")
            .header("Origin", "https://client.example.com")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf().asHeader().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

Even though CORS allows the Origin, the CSRF filter must still reject the invalid token value on the POST.

### 25.3. CORS Headers and Session Cookies Do Not Grant Tokens

A browser holding a session cookie does not necessarily hold a valid CSRF token. CORS allow-credentials and `SameSite` rules do not replace token matching. Never enable wildcard origins for credentialed requests to "fix" tests; inspect actual requests, cookie path/domain/Secure/SameSite, and request handlers.

## 26. Bearer-Only APIs Differ from Browser Sessions, Yet Never Confuse Scopes

An API relying solely on client-attached `Authorization: Bearer ...`—accepting no browser auto-sent sessions/cookies/Basic—has a different CSRF threat model. After evaluation, the API chain may omit CSRF while the browser chain retains it.

Example:

```java
@Configuration
@EnableWebSecurity
public class ApiAndBrowserSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            // Applies only to pure Bearer APIs,
            // without browser auto-credentials.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/csrf").permitAll()
                .anyRequest().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

Requires OAuth2 Resource Server/JWT dependencies and an appropriate `JwtDecoder`; HTTP Basic/session cookies must not sneak in as authenticated paths on the API chain once CSRF is exempted.

### 26.1. Do Not Write "Invalid CSRF API POST Must 403" When the API Intentionally Exempts CSRF

```java
mvc.perform(post("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority(
                "SCOPE_orders.write")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"book\"}"))
    .andExpect(status().isCreated());
```

Omit `csrf()` because the API chain is designed to exempt CSRF, yet it still requires JWT write scope and business authorization. `jwt()` only creates a mock JWT authentication and does not verify JWT signatures.

If you intentionally add `csrf().useInvalidToken()` to this API and the request still proceeds, that **may be right per policy**, not automatically a vulnerability. Proper protection must be checked per chain and credential model.

### 26.2. Two Negative Controls for the API

```java
// No JWT -> 401 per Resource Server entry point.
mvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"book\"}"))
    .andExpect(status().isUnauthorized());

// JWT has only read scope -> 403 authorization.
mvc.perform(post("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority(
                "SCOPE_orders.read")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"book\"}"))
    .andExpect(status().isForbidden());
```

If an API POST with a Bearer token gets CSRF 403, check whether the URL hit the browser fallback or if the API supports cookie authentication. Never turn off browser CSRF globally to fix a routing issue.

### 26.3. REST/JSON Does Not Automatically Prove CSRF Exemption

A JSON endpoint still carries CSRF risk if browsers auto-send `JSESSIONID` or Basic authentication credentials. Evaluate the **credential source** and real cross-site triggering risk rather than inferring from `/api/**` or `Content-Type`.
## 27. Security Headers, HSTS, Firewall, and Sessions Do Not Replace CSRF

HTTP protection has multiple layers. Even when testing negative CSRF, recognize other layers that can generate responses before or after `CsrfFilter`.

| Layer | Primary Responsibility | What It Does Not Prove |
|---|---|---|
| CORS | Governs browser cross-origin access | Does not replace CSRF token checks |
| CSP | Restricts script/style/frame sources in HTML documents | Does not authorize POSTs |
| HSTS | Enforces HTTPS on browsers for the host per policy | Does not validate CSRF tokens |
| Nosniff | Reduces MIME sniffing | Does not identify users |
| Cookie `Secure`/`HttpOnly`/`SameSite` | Controls browser cookie behavior | Does not cover every CSRF threat alone |
| HTTP firewall | Rejects malformed paths/methods before the chain | Does not replace token repository comparisons |
| CSRF | Checks submitted vs. expected token on unsafe requests | Does not replace authentication/roles/ownership |
| Authentication | Verifies principal | Does not mean CSRF token is valid |
| Authorization/ownership | Checks URL/method/resource permissions | Does not validate tokens automatically |

### 27.1. A CSRF 403 Can Still Carry CSP

When Spring Security's header writers run inside the browser chain:

```java
@Test
void invalidCsrfResponseCanRetainBrowserCsp()
        throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden())
        .andExpect(header().exists(
            "Content-Security-Policy"));
}
```

The CSP assertion relies on Section 8's headers config. Responses created by the HTTP firewall, Servlet container, or gateway **before `HeaderWriterFilter`** may lack CSP. Seeing CSP on a 403 does not prove CSRF worked if the 403 came from another controller; a positive counterpart is still required.

### 27.2. HSTS in MockMvc Only Simulates Secure Requests

```java
mvc.perform(get("/login").secure(true))
    .andExpect(header().exists(
        "Strict-Transport-Security"));
```

`secure(true)` only sets mock `HttpServletRequest.isSecure()`—it does not create real TLS or verify proxy forwarded schemes or browser HSTS caches. This is independent of invalid-CSRF tests.

### 27.3. Firewall Errors Can Occur Before `CsrfFilter`

An anomalous encoded URL/path can be rejected by the HTTP parser, WAF, or `StrictHttpFirewall` before the CSRF filter checks tokens. Another 400/403 status might come from the firewall, not invalid CSRF. When investigating, inspect the exact URL/method/dispatcher/selected chain rather than guessing from status alone.

## 28. Complete Test Suite Focused on Invalid CSRF

The class below illustrates a smoke/regression suite for **missing, invalid, and valid tokens**, headers, and roles. It uses `BrowserCsrfSecurityConfig` and `BrowserController` from Sections 8–9; to run, supply a `ChangeRecorder` bean/handler and real Spring Security filters.

```java
@SpringBootTest
@AutoConfigureMockMvc
class InvalidCsrfContractTest {

    @Autowired
    MockMvc mvc;

    @Test
    void missingTokenDenied() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidParameterTokenDenied() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice")
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void validParameterTokenReachesHandler() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice")
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void invalidHeaderTokenDenied() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice")
                .with(csrf().asHeader().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void validHeaderTokenReachesHandler() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice")
                .with(csrf().asHeader()))
            .andExpect(status().isNoContent());
    }

    @Test
    void anonymousInvalidTokenDenied() throws Exception {
        mvc.perform(post("/account/profile")
                .param("displayName", "Alice")
                .with(anonymous())
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousValidTokenStillRequiresLogin()
            throws Exception {
        mvc.perform(post("/account/profile")
                .param("displayName", "Alice")
                .with(anonymous())
                .with(csrf()))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void publicPostInvalidTokenDenied() throws Exception {
        mvc.perform(post("/public/feedback")
                .param("message", "Hello")
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void publicPostValidTokenCanBeSubmitted()
            throws Exception {
        mvc.perform(post("/public/feedback")
                .param("message", "Hello")
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void adminInvalidTokenDeniedEvenWithRole()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .param("theme", "dark")
                .with(user("root").roles("ADMIN"))
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void userValidTokenStillLacksAdminRole()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .param("theme", "dark")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminValidTokenReachesAdminHandler()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .param("theme", "dark")
                .with(user("root").roles("ADMIN"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void safeGetDoesNotRequireCsrf() throws Exception {
        mvc.perform(get("/account")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk());
    }
}
```

Suggested imports:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

### 28.1. Checklist Before Claiming Tests Are Valid

1. Does MockMvc have Spring Security Servlet filters attached?
2. Does the browser `SecurityFilterChain` have `CsrfFilter`, and does the request match that chain?
3. Do the `ChangeRecorder` bean/handler fixtures exist, and do positive tests return 204?
4. Are `displayName`/`message`/`theme` supplied so handlers do not return 400?
5. Does `with(user())` supply the right authenticated principal and role for the CSRF test goal?
6. Does the negative test differ from the valid test only in token validity, not path/role/body?
7. Are both invalid parameter and invalid header covered if the frontend uses both protocols?
8. Could CORS or the HTTP firewall block the request before CSRF?
9. Do tests use a profile/test config matching production policy; does `@WebMvcTest` import the right custom config?
10. Did you verify zero business side effects when the token is invalid?

### 28.2. When a Mutation Leaves Negative Tests Unchanged

If you intentionally disable CSRF in **an isolated test branch**, invalid/missing tests must **fail** because the handler runs and returns 204 (assuming valid controller/role/payload). If those tests still return 403, another layer may be rejecting and masking CSRF regressions; fix the fixture so the positive counterpart passes before trusting negative results.

Never leave a CSRF-disabled config in production just for coverage experiments.

## 29. Troubleshooting Unexpected Outcomes from Invalid-Token Tests

| Symptom | Possible Cause | Distinguishing Check |
|---|---|---|
| `useInvalidToken()` returns 204 | CSRF disabled, matcher exempted, MockMvc lacks filters, request entered API chain | Check setup/chain + missing/valid controls |
| Invalid token returns 302 login | CSRF not applied or entry point runs first under custom filters | Check selected chain, form login, token repository |
| Invalid token returns 401 Bearer | API Resource Server caught request and rejected auth | Check JWT chain/matcher/credentials |
| Invalid token returns 403 yet valid also returns 403 | Missing role/authority, custom handler, token helper mismatch | Test valid with ADMIN/positive handler |
| Invalid token returns 400 | Parser/firewall/validation rejected before/after CSRF | Inspect request/body/path/error handler |
| Invalid token returns 404 | Handler missing after CSRF passed | Create proper controller fixture |
| GET invalid token returns 200 | GET is safe; CSRF matcher requires no token | Test POST/PUT/PATCH/DELETE |
| Public `permitAll` invalid token returns 403 | CSRF still applies | Test anonymous valid token returning 204 |
| Admin USER invalid token 403 despite broken admin rule | CSRF masks role rule | USER + valid CSRF test |
| Invalid header 403 yet valid header also 403 | Header name/request handler/XOR/custom repository mismatch | GET token metadata + raw/masked check |
| Stale SPA token after login returns 403 | Token rotation/clearing | GET fresh token then POST |
| Token from another session still passes | Test uses global token/cookie repo or helper regenerates expected token | Check session binding/repository |
| Browser CORS error with no POST | Preflight disallows header/credentials | OPTIONS browser logs/edge headers |
| MockMvc passes yet gateway strips header | Proxy/WAF rewrite | Staging ingress HTTP request |
| Invalid CSRF 403 yet recorder still called | Security runs after side effect or broken fixture wiring | Verify zero interactions/DB state |
| `@WithMockUser` test passes, real login fails | Mock principal bypasses login/password flow | Test POST login with valid CSRF |
| JWT API invalid CSRF not blocked | API chain intentionally disables CSRF | Check threat model, JWT/role negative tests |
| MockMvc GET token cookie empty | Deferred/lazy token never loaded | Call `token.getToken()` on valid endpoint |
| Invalid token on multipart fails with 404 | Different multipart filter/route fixture | Positive upload counterpart and HTTP test |

### 29.1. Layer-Specific Diagnostic Logs Without Raw Tokens

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.access=DEBUG
logging.level.org.springframework.security.web.authentication=DEBUG
```

Log levels and output vary by Spring Security version. In controlled debug environments, log only request ID, HTTP method/path, selected chain, redacted principal, boolean CSRF-present, and status. Never log token values, `JSESSIONID`, `XSRF-TOKEN` cookies, passwords, or Bearer JWTs to CI artifacts.

### 29.2. Seven-Step Investigation

1. **Check Setup** — Does MockMvc have a real filter chain or only standalone/controller-only?
2. **Check Chain** — Does the request match the CSRF-enabled browser chain or the CSRF-disabled API Resource Server?
3. **Check Method** — Does GET/OPTIONS actually require a token under the matcher?
4. **Check Submitted Value** — Parameter/header name, missing/invalid/valid, raw/XOR-masked representation?
5. **Check Expected Value** — Which session/cookie repo, and has the token been lazy-issued/rotated?
6. **Check Principal/Role/Handler** — Is it authenticated, does it have sufficient authority, and do payload/route exist so the positive case passes?
7. **Check Environment** — Do CORS preflight, gateway header stripping, HTTP parsers, browser cookies, and response ownership differ from MockMvc?

If you see 403, **never** flip CSRF policy to disabled to "fix" it. Pinpoint the rejecting layer and fix the test fixture or client/server contract.

## 30. Real-World Checks Beyond MockMvc Scope

MockMvc is powerful for testing Servlet security filters, yet it **starts no HTTP listener** and runs no real browser. Test at the Servlet container, ingress/gateway, and browser levels for:

- Raw URL encoding, HTTP parsers, percent decoding, semicolons/double slashes/path normalization.
- HTTP firewall and WAF/proxy responses generated before Spring Security.
- Servlet filter registrations for `ERROR`/`FORWARD`/`ASYNC` dispatches.
- TLS termination/forwarded headers, HSTS on public HTTPS origins.
- Cookie `Domain`/`Path`/`Secure`/`HttpOnly`/`SameSite`, credentialed CORS, and session persistence.
- Browser CSP enforcement, JS XSS hazards, and CSRF cookie exposure.
- Real HTML form hidden CSRF fields and token rotation across login/logout.
- SPA raw cookie header/XOR request handlers, cross-origin preflights, and actual POSTs.
- Multipart upload file-size/parser/temp storage/filter order.
- Distributed session caches, session fixation, logout invalidation.
- JWT signatures/issuers/audiences/expiry with a real decoder on Bearer APIs.

### 30.1. Real HTTP Integration Test Skeleton

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RealServletCsrfTest {
    // Use TestRestTemplate or HTTP client:
    // GET form/CSRF endpoint -> retain cookie/session;
    // POST with valid token -> allow;
    // POST with tampered token or another session's token -> reject.
}
```

An embedded Servlet server test alone does not verify reverse proxies/CDNs; for public traffic, add staging ingress tests.

### 30.2. Illustrative HTTP Commands

```bash
# Inspect public login/form response without auto-following redirects.
curl -i https://app.example.com/login

# POST without CSRF; no session yet so may be blocked
# by CSRF/authentication depending on config:
curl -i -X POST https://app.example.com/account/profile \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data 'displayName=Alice'

# CORS preflight declares header names only, no CSRF value:
curl -i -X OPTIONS https://app.example.com/account/profile \
  -H 'Origin: https://client.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
```

URLs are examples only; never put real production users/tokens in shared commands/logs. `curl` does not enforce browser CORS/CSP/`SameSite`, so use DevTools/E2E when verifying browser behavior.

### 30.3. Reactive WebFlux Uses Different Test APIs

WebFlux has `CsrfWebFilter`, `SecurityWebFilterChain`, `ServerCsrfTokenRepository`, and tests via `WebTestClient`/`SecurityMockServerConfigurers`. Never use Servlet `MockMvc` or `SecurityMockMvcRequestPostProcessors.csrf().useInvalidToken()` to claim WebFlux is tested.

A WebFlux test requires reactive security config and reactive test helpers; invalid-CSRF cases may need to send a mismatched header/parameter per `ServerCsrfTokenRepository` instead of copying Servlet's post-processor chain verbatim.
## 31. Practice Exercises

### Exercise A — Missing, Invalid, and Valid Token Trio

Create `POST /account/profile` with authenticated Alice and payload `displayName=Alice`. Write three tests differing only in token:

- Omit `csrf()`.
- `with(csrf().useInvalidToken())`.
- `with(csrf())`.

Expect 403, 403, and 204 per the browser fixture. Explain why the invalid test has independent value and cannot replace the missing test.

### Exercise B — Invalid Parameter and Invalid Header

Write the pair:

```java
with(csrf().useInvalidToken())
with(csrf().asHeader().useInvalidToken())
```

With the same user/method/path, verify 403. Add positive `csrf()` and `csrf().asHeader()`. When an SPA frontend uses headers only, identify which test accurately represents the wire protocol.

### Exercise C — Never Confuse CSRF with Identity Mocking

Use `@WithMockUser` or `with(user())` on a private POST. Prove an authenticated principal still gets 403 when CSRF is invalid. Then keep a valid token while switching to anonymous and observe the login redirect/401 per entry point.

### Exercise D — Separating CSRF 403 from Role 403

For `POST /admin/settings`:

1. ADMIN + invalid CSRF → 403 due to CSRF.
2. USER + valid CSRF → 403 due to missing role.
3. ADMIN + valid CSRF → 204.

Verify `ChangeRecorder.adminSettingsUpdated` is never called in the first two cases. Analyze why USER + invalid CSRF does not prove the ADMIN rule.

### Exercise E — Public `permitAll()` Form

Make `POST /public/feedback` `permitAll()`. Send anonymous + invalid CSRF expecting 403; anonymous + valid CSRF expecting 204. Explain why public authorization does not bypass security filters.

### Exercise F — GET Cannot Serve as an Invalid-CSRF Canary

Send an authenticated `GET /account` with `csrf().useInvalidToken()`. Observe GET still returns 200 under the default matcher. Then move that mutation behavior to POST/PUT and verify bad tokens are blocked.

### Exercise G — Tampered Real Token

GET `/csrf` to obtain token/parameter name, preserve the same `MockHttpSession`, POST with the right token without using the helper → 204; then alter the token by appending a character and POST → 403. Why does this test issuance + validation rather than just helper behavior?

### Exercise H — Token from Another Session

With `HttpSessionCsrfTokenRepository`, create sessions A/B. GET issues token A; POST uses session B and token A. Verify rejection. Contrast why this case must change when using `CookieCsrfTokenRepository`.

### Exercise I — SPA Raw Cookie Header

Configure `CookieCsrfTokenRepository` + a raw-header-capable request handler, obtain the `XSRF-TOKEN` cookie, and POST with `X-XSRF-TOKEN`. Matching cookie/header → passes; wrong header or omitted cookie → rejected. Check why `csrf().asHeader().useInvalidToken()` does not itself verify cookie issuance.

### Exercise J — Stale Token After Login

GET a token before login; POST login with a valid token and verify the session. Fetch the post-login token per policy. Compare POSTs with the old vs. new token; distinguish 403 due to token rotation from 403 due to lost authentication. Do not use helpers generating fresh valid tokens on every request when testing real rotation.

### Exercise K — Invalid Token on Logout

Log in for real and hold the session. POST logout with invalid CSRF, ensuring the session is not unintentionally terminated; POST logout with a valid token, verifying session invalidation and that subsequent private requests lose access.

### Exercise L — CORS Preflight and Actual POST

For a cross-origin SPA, verify valid OPTIONS Origin/`Access-Control-Request-Headers` without sending a CSRF value. Then an actual POST from the allowlisted Origin with an invalid CSRF token in the header must return 403. Do not drop the security chain for OPTIONS arbitrarily.

### Exercise M — Multipart/PATCH/DELETE

Write positive and invalid-CSRF negative tests for JSON PATCH, resource DELETE, and multipart upload. Document handler fixtures/expected statuses, then add real HTTP server tests for multipart parsers/filter order.

### Exercise N — JWT-Only APIs Need No Browser-Style Invalid-CSRF Tests

Configure two chains: stateless Bearer-only API and CSRF-enabled browser session. Verify API POST requires JWT write scope while browser POST with invalid CSRF is blocked. State when an API legitimately exempts CSRF per threat model and when cookies/Basic change that threat model.

### Exercise O — Mutation/Regression Test

In a **test-only branch**, disable browser CSRF and re-run invalid/missing/valid tests. Both negative tests must FAIL as the handler executes. Try changing the ADMIN rule to `permitAll()`, ensuring the USER + valid CSRF test catches the regression. Restore protections immediately afterward.

### Exercise P — Diagnosing a False-Positive 403

Create a faulty fixture: a controller always returning 403 or insufficient USER role, making the invalid test pass while the valid test also returns 403. Fix the fixture so the valid counterpart returns 204. Explain why omitting a positive control makes CSRF tests untrustworthy.

## 32. Self-Check Questions

**1. What is `csrf().useInvalidToken()` used for?**  
Simulating a request submitting an invalid CSRF token, to verify Spring Security rejects bad tokens on unsafe requests.

**2. How does it differ from omitting `csrf()`?**  
Omitting the helper creates a missing-token case; `useInvalidToken()` creates a case where a token is submitted yet invalid via test abstraction.

**3. Where is the invalid token submitted by default?**  
In a request parameter (usually named `_csrf`) of the MockMvc request.

**4. How do you send an invalid token via an HTTP header?**  
`csrf().asHeader().useInvalidToken()`.

**5. Why do you need a `with(csrf())` positive counterpart?**  
To confirm the same principal/path/payload reaches the handler when the token is valid, avoiding false 403s from another layer.

**6. If a GET with an invalid token still returns 200, is it a CSRF bug?**  
Not necessarily; GET is usually excluded from the default CSRF matcher. Test unsafe methods that truly need protection.

**7. Does `@WithMockUser` automatically grant a CSRF token?**  
No. Mock authentication and submitted CSRF tokens are two independent things.

**8. Does an anonymous request with a valid token become authenticated?**  
No. The entry point will still redirect to login/return 401 if the URL is private.

**9. Why can `permitAll()` still return 403 when the token is invalid?**  
Because `permitAll()` only governs authorization; `CsrfFilter` still applies per method/chain.

**10. Does USER + invalid CSRF on an ADMIN route returning 403 prove the role rule?**  
No. CSRF can block before authorization; test USER + valid CSRF to verify the role rule.

**11. Is `.param("_csrf","abc")` equivalent to `useInvalidToken()`?**  
Not completely. A literal string is only invalid if it does not match the expected token and handler; the dedicated helper gives deterministic negative tests.

**12. How do you verify a tampered real server-issued token is rejected?**  
GET the token from the server, keep the same session/cookie, alter the submitted value, and POST without the `csrf()` helper; assert 403 and zero side effects.

**13. Is a token from session A valid in session B?**  
With a typical session repository, no; with cookie/custom repositories, verify binding based on where that design stores the expected token.

**14. Is an XOR-masked token differing from the raw repository token always invalid?**  
No. The request handler unmasks valid representations before comparing with the expected token.

**15. Why might an SPA sending a raw cookie token in a header still get 403?**  
The frontend may use the wrong header name, omit the cookie, hold a stale token, or the handler may expect an XOR-masked representation; verify the contract and repository.

**16. Does CORS preflight need to submit a CSRF token value?**  
Normally no. OPTIONS declares header/method names; the actual unsafe POST submits the token.

**17. If `csrf().useInvalidToken()` on a Bearer-only API returns 201, is that always a vulnerability?**  
No. The API chain may intentionally exempt CSRF when accepting only client-controlled Bearer headers and no browser auto-credentials.

**18. Does login with the right password and invalid CSRF returning 403 prove the password was wrong?**  
No. CSRF can reject before password authentication runs.

**19. Why must invalid-CSRF logout tests use a real session?**  
Because mock principals do not test token/session invalidation; a negative logout must verify an authenticated session is not terminated unintentionally.

**20. Does having the `spring-security-test` dependency mean MockMvc automatically runs the filter chain?**  
No. Boot filter auto-config or `webAppContextSetup(...).apply(springSecurity())` is needed as appropriate.

**21. Why does an invalid-token 403 not guarantee `CsrfFilter` ran?**  
403 can come from CORS/authorization/method security/controllers; verify the chain, valid counterpart, and side effects.

**22. Why must raw CSRF tokens never be logged in tests?**  
To avoid leaking tokens in CI artifacts/logs. Log boolean presence, request IDs, and statuses instead of secret values.

**23. Do HSTS, CSP, or SameSite replace invalid-token tests?**  
No. They are separate browser/HTTP layers that complement rather than replace submitted-token matching.

**24. Does WebFlux use Servlet MockMvc's `csrf().useInvalidToken()`?**  
No. Reactive uses `WebTestClient`/`CsrfWebFilter`/`ServerCsrfTokenRepository` and their corresponding test APIs.

## 33. Architectural Takeaways

- **`with(csrf().useInvalidToken())` simulates an invalid CSRF token** on Servlet MockMvc requests, submitting via request parameter by default.
- **To submit an invalid header, use `csrf().asHeader().useInvalidToken()`.** Match whichever submission path the real frontend uses.
- **Missing, invalid, and valid are three distinct cases.** Keep request/principal/payload identical and vary only CSRF; require a passing positive control to rule out false 403s.
- **Having a user does not exempt CSRF, and having CSRF grants no permissions.** Test ADMIN roles using valid CSRF; test invalid CSRF using sufficiently privileged users/roles.
- **`permitAll()` does not remove `CsrfFilter`.** Public POSTs with bad tokens are still rejected if the browser chain enables CSRF.
- **Invalid tokens must be blocked before business mutations.** Verify zero side effects in controllers/services/repositories, not just HTTP status.
- **Unsafe-method coverage must include POST/PUT/PATCH/DELETE per real routes.** GET typically skips submitted-token checks under the default CSRF matcher; never put mutations on GET.
- **`CsrfTokenRepository` and `CsrfTokenRequestHandler` define the expected/submitted token protocol.** Sessions, cookies, lazy issuance, XOR masking, and rotation can render old-context tokens invalid.
- **`useInvalidToken()` does not verify the entire frontend token lifecycle.** Add tests that GET a server-issued token and POST valid/invalid/cross-session tokens, or test SPA cookie raw-header mismatches.
- **CORS preflight is not the actual POST CSRF check.** Allowed Origins do not validate bad tokens; `SameSite`/CSP/HSTS do not replace this check.
- **Pure Bearer-header APIs can omit CSRF per threat model**, yet endpoints accepting browser sessions/cookies still need separate evaluation; never infer from names like REST/JSON.
- **MockMvc must genuinely run the Spring Security filter chain**, supplemented with real HTTP/ingress/browser tests for cookies, proxies, multipart, TLS, CSP/HSTS, and Servlet dispatches.
