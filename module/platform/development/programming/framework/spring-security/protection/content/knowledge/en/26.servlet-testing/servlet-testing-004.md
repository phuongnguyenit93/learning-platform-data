# Using csrf() to Send a Valid Token in a Parameter

> **Chapter:** Servlet Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser protection in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and sessions; applying Servlet and Reactive configurations, testing attack scenarios, and diagnosing deployment conflicts.  
> **Focus:** In `spring-security-test` for Servlet, `MockMvc.perform(post(...).with(csrf()))` sends a **valid CSRF token via a request parameter by default**. This is a request post-processor, **not a login action**, does not grant roles, and does not prove a real browser received, stored, and submitted the token properly.

## 1. Learning Outcomes

After this lesson, learners can:

1. Accurately explain the role of `SecurityMockMvcRequestPostProcessors.csrf()` in Spring Security Test.
2. Describe the CSRF request parameter (typically `_csrf`) and why tokens are checked by `CsrfFilter`/`CsrfTokenRepository` on unsafe HTTP methods.
3. Write MockMvc `POST` tests with `.with(csrf())`, without a token, and with an invalid token; distinguish their effects on HTTP 403 and the controller.
4. Know that `csrf()` defaults to sending via a **parameter**, whereas `csrf().asHeader()` sends via a **header**; understand the difference from `.param("_csrf", "arbitrary-string")`.
5. Distinguish the authenticated principal supplied by `@WithMockUser`/`user()` from the CSRF token supplied by `csrf()`.
6. Separate CSRF failures from authentication and authorization using a request matrix of anonymous/USER/ADMIN × missing/invalid/valid token.
7. Understand that `permitAll()` does not automatically exempt `CsrfFilter`; GET usually does not require CSRF, while POST/PUT/PATCH/DELETE on a browser chain usually do.
8. Create `SecurityFilterChain`, controller, and Spring Boot/MockMvc fixtures to guarantee security filters actually run during tests.
9. Use `csrf()` appropriately for form-urlencoded, JSON POST, multipart upload, and login/logout cases, choosing the token delivery mechanism that matches the real frontend.
10. Verify server-issued tokens via GET → POST in the same session without relying solely on the test helper; recognize token masking, lazy issuance, cookie repositories, and SPAs.
11. Diagnose why a POST that already includes `csrf()` still returns 302, 403, 400, 404, or 500.
12. Distinguish Bearer-header-only APIs from browser cookie sessions, and distinguish Servlet `MockMvc` from Reactive `WebTestClient`.

## 2. One Line of Code Worth Understanding Precisely

Core example:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isNoContent());
```

In this request:

- `post("/account/profile")` creates a `MockHttpServletRequest` with HTTP method POST.
- `user("alice").roles("USER")` creates a mock authenticated principal for the test request; it **does not** generate a CSRF token.
- `csrf()` generates/attaches a CSRF token considered valid for the test, **by default placing the token in a request parameter** rather than a header.
- `andExpect(status().isNoContent())` is only accurate if the request passed through the security filters and a handler fixture returns 204. If the controller returns another status, assertions must match the app's contract.

Try removing the user while keeping the token:

```java
mvc.perform(post("/account/profile")
        .with(csrf()))
    .andExpect(status().is3xxRedirection());
```

With a browser form-login chain, the token may be valid yet an anonymous user still needs to log in: Spring Security typically redirects to `/login`. With an API entry point, it may return 401 instead of 302. **Having a token does not mean having an identity.**

Try keeping the user and removing the token:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());
```

When the browser chain enables CSRF, `CsrfFilter` can block a tokenless POST even though the user is authenticated. **Having an identity does not mean CSRF is valid.**

### 2.1. True and False Statements About `csrf()`

| Statement | True/False | Why |
|---|---|---|
| `with(csrf())` gives a POST a valid CSRF token in MockMvc | True | Test support attaches matching token/expected token data for the request |
| By default `csrf()` sends the token via a request parameter | True | Header delivery is the `asHeader()` variant |
| `csrf()` automatically logs a user in | False | Does not create an `Authentication` |
| `csrf()` automatically grants `ROLE_ADMIN` or JWT scopes | False | Does not replace authorization |
| `csrf()` guarantees the controller executes | False | Auth, roles, validation, routing, and business rules can still block |
| `csrf()` proves the frontend fetched the token from the server | False | The helper creates a test token; it does not simulate the full browser lifecycle |
| `csrf()` makes the CSRF filter run if MockMvc omits the security chain | False | The helper only modifies the request; it does not register filters |
| `csrf()` and `csrf().asHeader()` are always equivalent for the real frontend | False | The frontend must follow the actual request handler, token repository, and contract |

## 3. Why Does the CSRF Filter Demand a Token on Unsafe Requests?

A browser application using session cookies typically faces CSRF risk because the browser **automatically sends credentials**. An external site can trigger a form POST to the app regardless of whether it knows if the user is logged in. The browser does not need to let the attacker read the response for a state-changing action to occur.

A CSRF token is separate proof required by the server on unsafe requests. In a typical model, the server issues/stores an expected token and the client echoes it via parameter or header; if missing or mismatched, the request is rejected.

```mermaid
flowchart TD
    T["MockMvc: POST /account/profile"] --> F["CsrfFilter in Servlet SecurityFilterChain"]
    F --> M{"Does HTTP method require CSRF?"}
    M -- "No: GET/HEAD/OPTIONS/TRACE by default" --> NEXT["Continue to authentication/authorization/MVC"]
    M -- "Yes: POST/PUT/PATCH/DELETE..." --> TOKEN{"Do expected and submitted tokens match?"}
    TOKEN -- "Missing/invalid" --> DENY["403 CSRF access denied"]
    TOKEN -- "Valid" --> NEXT
    NEXT --> AUTH{"Authenticated? Authorized?"}
    AUTH -- "No" --> BLOCK["302 login / 401 / 403 per policy"]
    AUTH -- "Yes" --> MVC["Controller and service"]
```

This diagram illustrates typical behavior, not a rigid order for all custom filters or handlers. `CsrfFilter` can block before `AuthorizationFilter`; thus a 403 POST does not prove a role rule was evaluated.

### 3.1. "Safe HTTP Methods" Does Not Mean Every GET Is Harmless

Spring Security's common CSRF default skips `GET`, `HEAD`, `OPTIONS`, and `TRACE`; other methods are checked when the chain enables CSRF. Applications must never place state-changing operations on GET simply because GET does not require a token.

### 3.2. CSRF Replaces Neither Authentication Nor Ownership

A valid user with a CSRF token still needs permission to edit a specific profile or resource. If a controller relies solely on a client-supplied ID to update someone else's order, `csrf()` does not stop IDOR/BOLA. Separate authorization at URL/method/service layers and owner/tenant checks are required.

## 4. What Is Servlet Spring Security Test's `csrf()`?

The helper belongs to Spring Security Test's **request post-processors**:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
```

Usage:

```java
mvc.perform(post("/account/profile").with(csrf()));
```

`.with(csrf())` runs as MockMvc prepares `MockHttpServletRequest`. It adds a matching CSRF token so the request satisfies test-supported CSRF validation when security checks run. By default, **the submitted token is placed in a parameter** named after `CsrfToken.getParameterName()` — typically `_csrf`.

Contrast these two mechanisms:

- `http.csrf(...)` in Spring Security config: enables and configures the application's *CSRF filter policy*.
- `csrf()` in a MockMvc test: generates *test request data* carrying a CSRF token to pass the policy when other conditions hold.

One side is **protection**, and the other is **submitted proof that the request is valid**.

### 4.1. Flow Before and After Adding the Helper

```mermaid
sequenceDiagram
    participant Test as MockMvc test
    participant Processor as csrf() post-processor
    participant CSRF as CsrfFilter
    participant Auth as HTTP Authorization
    participant MVC as Controller
    Test->>Processor: POST /account/profile + with(csrf())
    Processor-->>Test: Request with valid CSRF parameter
    Test->>CSRF: MockHttpServletRequest
    CSRF->>CSRF: Compare token against expected token per repository/handler
    alt Token missing or invalid
      CSRF-->>Test: 403
    else Token valid
      CSRF->>Auth: Continue
      alt User/role unauthorized
        Auth-->>Test: 302 / 401 / 403
      else Authorized
        Auth->>MVC: Invoke handler
        MVC-->>Test: Application-defined response
      end
    end
```

Internal details of the test helper, repository, and request handler can vary by Spring Security version/customization; never rely on fixed token values or invoke private framework internals directly.

## 5. Creating a Test Project with Dependencies in the Proper Scope

An illustrative Servlet Spring Boot application uses Spring MVC/Security and Spring Security Test.

Gradle Kotlin DSL:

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

Maven (when using Spring Boot dependency management) needs the test dependency:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Running Spring Security 6+/Boot 3+ tests requires compatible JUnit Jupiter, Spring MVC Test, Spring Security Test, and application dependencies. Never pin a `spring-security-test` version out of sync with the Spring Security runtime; APIs/deprecations may differ in newer releases.

**Note:** Adding the dependency does not automatically attach `FilterChainProxy` to MockMvc. You must set it up properly as shown next.

## 6. Ensuring the Spring Security Filter Chain Actually Runs in MockMvc

Common Spring Boot setup:

```java
@SpringBootTest
@AutoConfigureMockMvc
class BrowserCsrfMockMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void placeholder() throws Exception {
        // Tests will be implemented in the following sections.
    }
}
```

In matching Boot versions, `@AutoConfigureMockMvc` automatically adds Servlet filters from the application context to MockMvc; `addFilters` defaults to `true`. When the app has Spring Security config, `springSecurityFilterChain` is wired into the request path.

When building MockMvc manually:

```java
@SpringBootTest
class ManualBrowserCsrfMockMvcTest {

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

Typical imports:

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

### 6.1. Two Configurations That Cause False "Green" Tests

```java
// Intentionally omits filters in a Boot MockMvc test:
@AutoConfigureMockMvc(addFilters = false)
```

and:

```java
// Controller-only: does not automatically include the Spring Security chain:
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(controller)
    .build();
```

If POSTs return 204 whether `csrf()` is present or not, suspect the CSRF filter is not running, the chain does not match, or CSRF is disabled — **never** conclude the helper made CSRF safe.

### 6.2. `@WebMvcTest` Does Not Include Full Production Policy by Default

`@WebMvcTest` creates an MVC slice. Depending on Boot version, it may apply security auto-configuration while missing custom security beans, token repositories, or controller/service dependencies. For real integration testing, import the exact `SecurityFilterChain` or use `@SpringBootTest`; do not rely on whatever default security chain happens to load in a slice.

### 6.3. An Essential Canary

Against a POST with a handler returning 204 when permitted, write **two tests differing only in CSRF**:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());

mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isNoContent());
```

When the two tests produce the expected contrasting outcomes, that is far stronger behavioral evidence than injecting `@WithMockUser` or asserting a single 403 status.

## 7. Sample Servlet SecurityFilterChain: Form Login, Session, and CSRF

Using the browser security chain, state-changing POSTs require a token:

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
    SecurityFilterChain browser(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/login", "/csrf", "/public/**")
                    .permitAll()
                .requestMatchers(HttpMethod.POST,
                    "/public/feedback").permitAll()
                .requestMatchers("/admin/**")
                    .hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; object-src 'none'; " +
                    "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }
}
```

Policy:

- `GET /account` requires an authenticated principal, **not** CSRF under the default matcher.
- `POST /account/profile` requires an authenticated principal **and** a CSRF token.
- `POST /public/feedback` has `permitAll()` in authorization yet **still requires a CSRF token**.
- `POST /admin/settings` requires role ADMIN and valid CSRF.
- `POST /login` and `POST /logout` normally remain under CSRF protection when enabled.

**Never** disable CSRF across the browser chain just so `@WithMockUser`/`post()` tests missing a token return 200.

### 7.1. Where Is the Token When a Browser Submits a Form?

In the common default configuration, `CsrfToken.getParameterName()` is `_csrf`. An HTML form renders a corresponding hidden field:

```html
<form method="post" action="/account/profile">
  <input type="text" name="displayName" value="Alice" />
  <input type="hidden" name="_csrf" value="SERVER_ISSUED_TOKEN" />
  <button type="submit">Save</button>
</form>
```

`SERVER_ISSUED_TOKEN` is an explanatory placeholder; **never use this literal** to send real requests. With Spring Security 6, the request handler may supply a **masked token** to HTML; do not assume the hidden field holds the raw token from the server repository.

### 7.2. The Configuration Above Is Not Enough to Test Real Login/Passwords

Testing real form login requires a `UserDetailsService`/`AuthenticationProvider`/`PasswordEncoder` and test users. Tests using `with(user())` only need a mock principal and do not submit a password; this lesson focuses on CSRF parameters, so keep the two goals distinct.

## 8. Controller Fixture: Endpoints Returning 204 Are Needed to Test "Success"

Create a controller backed by a test service so only permitted requests cause side effects:

```java
package example.web;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
class AccountController {

    private final ChangeRecorder recorder;

    AccountController(ChangeRecorder recorder) {
        this.recorder = recorder;
    }

    @GetMapping("/account")
    String account() {
        return "account";
    }

    @PostMapping("/account/profile")
    ResponseEntity<Void> updateProfile(
            @RequestParam String displayName) {
        recorder.recordProfileChange(displayName);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/public/feedback")
    ResponseEntity<Void> feedback(
            @RequestParam String message) {
        recorder.recordFeedback(message);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/admin/settings")
    ResponseEntity<Void> adminSettings(
            @RequestParam String theme) {
        recorder.recordAdminTheme(theme);
        return ResponseEntity.noContent().build();
    }
}
```

`ChangeRecorder` is an interface/domain test fixture requiring a separate bean, not auto-generated in the example. Tests expecting 204 must supply valid `displayName`, `message`, or `theme` values. If a required parameter is missing, MVC may return **400** even when CSRF passed; that does not mean `csrf()` failed.

### 8.1. Minimal Fixture Interface

```java
public interface ChangeRecorder {
    void recordProfileChange(String displayName);
    void recordFeedback(String message);
    void recordAdminTheme(String theme);
}
```

In the test context you can supply a mock bean or an implementation recording side effects per test. Older Spring Boot versions use `@MockBean`; newer branches may use `@MockitoBean`. Never assume mock bean annotations share the same package/API across all versions.

### 8.2. Observing Side Effects Is Stronger Than Status Alone

When CSRF is missing, do not only check `403`; verify `recordProfileChange(...)` was never called. With a valid token and authenticated user, verify the recorder was invoked once, or with a real repository check that the data updated.

A mock not actually injected into the controller makes `verifyNoInteractions` pass meaninglessly; verify fixture wiring.

## 9. First Test: Valid Token in a Request Parameter

Here is the core test for this topic:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ParameterCsrfTest {

    @Autowired
    MockMvc mvc;

    @Test
    void validCsrfParameterAllowsAuthenticatedPost()
            throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .param("displayName", "Alice")
                .with(csrf()))
            .andExpect(status().isNoContent());
    }
}
```

Key imports:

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

Step-by-step explanation:

1. `post("/account/profile")` chooses the unsafe POST method.
2. `with(user("alice").roles("USER"))` supplies a mock authenticated principal.
3. `param("displayName", "Alice")` supplies the business input matching the controller's `@RequestParam`.
4. `with(csrf())` adds a valid CSRF token to the test request parameter.
5. `CsrfFilter` lets the request proceed, authenticated authorization passes, and the controller runs and returns 204.

**Note:** `param("displayName", ...)` is a **business parameter**, whereas the CSRF parameter is added automatically by the helper. Do not confuse them or hardcode a token absent from the repository.

### 9.1. Asserting the CSRF Parameter Exists When Demonstrating

With the default `_csrf` token parameter name, you can inspect the request after the helper runs:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice")
        .with(csrf()))
    .andExpect(status().isNoContent())
    .andExpect(result -> assertNotNull(
        result.getRequest().getParameter("_csrf")));
```

Add `import org.junit.jupiter.api.Assertions.assertNotNull;`. This test demonstrates the **request parameter** rather than asserting a fixed token value. If the app uses a custom `CsrfTokenRepository` with a different parameter name, check the real config's `CsrfToken.getParameterName()` instead of hardcoding `_csrf`.

### 9.2. Why Should You Not Assert a Specific Token String?

Tokens are usually random, may be XOR-masked, or rotate across the session lifecycle. Asserting an exact string makes tests brittle, misses the goal, and can accidentally log sensitive tokens. Assert behavior instead: missing/invalid tokens are blocked; valid tokens are accepted; the controller executes only when both authentication and CSRF pass.

### 9.3. Sending via Parameter Differs from Sending Inside a JSON Body

In MockMvc, `.with(csrf())` attaches a parameter to the request object; a controller reading JSON via `@RequestBody` still lets the security CSRF filter see that test parameter, **even though a real browser/SPA does not send a parameter that way**. For JSON SPAs, tokens are usually sent in headers and require separate verification of how the client fetches and submits the real token.

## 10. Three Essential Tests: Missing, Invalid, Valid

Same controller, same user, same business input — vary only CSRF:

```java
@Test
void missingCsrfIsForbidden() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice"))
        .andExpect(status().isForbidden());
}

@Test
void invalidCsrfIsForbidden() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}

@Test
void validCsrfParameterIsAccepted() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

The three cases prove distinct things:

- **Missing:** the request submits no token; `CsrfFilter` must reject.
- **Invalid:** the request submits a bad token; `CsrfFilter` must reject.
- **Valid:** the request submits a valid token; CSRF protection lets it proceed, though authorization/controllers can still block for other reasons.

Do not test only the valid case. If CSRF is turned off, the valid case still returns 204; only **missing/invalid negative tests** catch a disabled defense layer.

### 10.1. 403 Is Not Always Caused by CSRF

If the request uses a user lacking a role, an invalid `@Valid` body, or a controller that returns 403 itself, `status().isForbidden()` may pass for another reason. To prove **the CSRF filter specifically**, keep principal, roles, business parameters, and handler fixtures valid; pair with a 204 valid counterpart and verify zero side effects on missing/invalid tokens.

### 10.2. Invalid-Token Tests Must Not Leak Token Values

Never log raw CSRF tokens in test diagnostics. You may log method/path and a `csrfPresent` boolean, never store secrets in CI artifacts or persistent debug logs. Example tokens in documentation are placeholders only.
## 11. `csrf()` Sends a Parameter; `csrf().asHeader()` Sends a Header

Distinguish **where the token is submitted**, not only whether it is valid:

| Helper / Action | Where Is the Token? | Purpose |
|---|---|---|
| `with(csrf())` | Request parameter (usually `_csrf`) | Simulates an HTML form with a hidden field |
| `with(csrf().asHeader())` | HTTP header per `CsrfToken.getHeaderName()` | Simulates an SPA/AJAX client using a CSRF header |
| `with(csrf().useInvalidToken())` | Parameter, invalid token | Tests CSRF rejecting an invalid parameter token |
| `with(csrf().asHeader().useInvalidToken())` | Header, invalid token | Tests rejecting an invalid header token |
| Without `with(csrf())` | No CSRF token added | Tests a request missing a token |
| `.param("_csrf", "abc")` | Literal parameter | **Does not guarantee** matching the expected token |
| GET fetches token, POST keeps session + `.param(...)` | Server-issued parameter | Tests issuance and session/token binding |

Parameter and header examples side by side:

```java
// Request parameter (Spring Security Test default):
mvc.perform(post("/account/profile")
        .param("displayName", "Alice")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isNoContent());

// HTTP header (for clients sending CSRF token in a header):
mvc.perform(post("/account/profile")
        .param("displayName", "Alice")
        .with(user("alice").roles("USER"))
        .with(csrf().asHeader()))
    .andExpect(status().isNoContent());
```

Both pass only if `CsrfFilter` and the handler accept the corresponding submission mechanism, the request is authenticated, and the controller fixture exists.

### 11.1. A CSRF Header Does Not Make CORS Valid Automatically

If an SPA at `https://client.example.com` calls the backend cross-origin, a CSRF header like `X-CSRF-TOKEN` may trigger a CORS preflight. The gateway/backend must allow the origin, method, and requested header; **CORS allow** does not grant state-changing authority, and **passing CSRF** does not grant cross-origin read access.

### 11.2. Invalid Header Token to Test the Right Failure Path

```java
mvc.perform(post("/account/profile")
        .param("displayName", "Alice")
        .with(user("alice").roles("USER"))
        .with(csrf().asHeader().useInvalidToken()))
    .andExpect(status().isForbidden());
```

If the real frontend uses a CSRF header, include both positive and negative header tests. Parameter-only tests can miss bugs in a custom `CsrfTokenRequestHandler` meant for SPAs.

## 12. `.param("_csrf", "abc")` Differs from `with(csrf())`

An arbitrary literal does not become a valid CSRF token on its own:

```java
// Failing example unless the server issued/stored an expected token matching "abc".
mvc.perform(post("/account/profile")
        .param("displayName", "Alice")
        .param("_csrf", "abc")
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());
```

The server must hold a matching **expected token** in its repository/handler; simply having a parameter named `_csrf` is not enough. Use `csrf()` when you want the helper to prepare a valid token for a filter/authorization test, and use a **server-issued token** when testing real frontend/form issuance.

### 12.1. Business Parameters Are Not Security Parameters

```java
post("/account/profile")
    .param("displayName", "Alice") // Data for @RequestParam.
    .with(csrf());                 // CSRF token, a separate parameter by default.
```

If the controller requires `displayName` and the test supplies only `csrf()`, CSRF may pass and MVC will return 400 for the missing required parameter. Never "fix" a 400 by disabling CSRF; supply valid business input.

### 12.2. Do Not Hardcode Fixed Token Values in Test Snapshots

Tokens are typically random, may be masked, or rotate per session/login/logout. Never hardcode a literal token across tests or log raw tokens to CI. Testing allowed/denied behavior is much more stable evidence.

## 13. HTML Forms: How Parameters Map to Hidden Inputs

Browser sends:

```http
POST /account/profile HTTP/1.1
Cookie: JSESSIONID=...
Content-Type: application/x-www-form-urlencoded

displayName=Alice&_csrf=<server-issued-token>
```

MockMvc expressing form parameters:

```java
@Test
void formUrlEncodedPostWithValidCsrfParameter()
        throws Exception {
    mvc.perform(post("/account/profile")
            .contentType(MediaType.APPLICATION_FORM_URLENCODED)
            .param("displayName", "Alice")
            .with(user("alice").roles("USER"))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

In MockMvc, `.param(...)` sets fields directly on `MockHttpServletRequest`. It **does not** prove raw HTTP form bytes are parsed by the Servlet container identically to production. If concerned about encoding/content-length/parsers, add integration tests through a real HTTP server.

### 13.1. Real HTML Forms Must Render the Server Token

```html
<form method="post" action="/account/profile">
  <input type="text" name="displayName" value="Alice">
  <input type="hidden" name="_csrf" value="TOKEN_FROM_SERVER">
  <button type="submit">Save</button>
</form>
```

`TOKEN_FROM_SERVER` is illustrative only, not a value to submit. Under Spring Security 6, the form token may be XOR-masked by the request handler; use the actually rendered value rather than assuming the raw repository token.

### 13.2. Why Does Passing `csrf()` Not Confirm the Template Is Correct?

The helper attaches the parameter even if the HTML template forgot the hidden field. Therefore you need two layers of testing: helper POST tests to verify the CSRF filter, and GET-form (or E2E) tests to confirm the server emitted the token, the form includes the right field, and the browser submits it in the same session.

## 14. JSON POST: A Passing Parameter Test Does Not Prove SPA Protocol Compliance

A JSON controller:

```java
@PostMapping("/account/json-profile")
ResponseEntity<Void> updateJson(
        @RequestBody ProfileUpdate body) {
    recorder.recordProfileChange(body.displayName());
    return ResponseEntity.noContent().build();
}

record ProfileUpdate(String displayName) {}
```

MockMvc can add a CSRF parameter independently of the JSON body:

```java
@Test
void jsonPostCanPassWithTestCsrfParameter()
        throws Exception {
    mvc.perform(post("/account/json-profile")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Alice\"}")
            .with(user("alice").roles("USER"))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

With matching config, `CsrfFilter` reads the parameter attached to the mock request by the post-processor even though the JSON has no CSRF property. This is a valid filter-behavior test, yet **does not prove a real SPA sends a parameter outside the body**.

### 14.1. If the Frontend Uses a Header, Test the Header

```java
mvc.perform(post("/account/json-profile")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"displayName\":\"Alice\"}")
        .with(user("alice").roles("USER"))
        .with(csrf().asHeader()))
    .andExpect(status().isNoContent());
```

To verify the end-to-end protocol, know which endpoint/cookie issues the token, the header name, and how the request handler processes raw/masked tokens. `csrf().asHeader()` is still a test helper and does not simulate all browser cookies and CORS.

### 14.2. A JSON `_csrf` Property Does Not Automatically Become a Servlet Parameter

```json
{"displayName":"Alice","_csrf":"TOKEN"}
```

Merely adding a `_csrf` JSON field does not make Spring Security's default Servlet CSRF filter parse JSON bodies for tokens. Use parameters/headers per contract or a carefully designed, tested custom handler; avoid having filters arbitrarily consume streaming request bodies.

## 15. Multipart: Parameter Tokens and File Upload Processing Order

MockMvc multipart POST:

```java
@Test
void multipartAvatarRequiresCsrf() throws Exception {
    MockMultipartFile file = new MockMultipartFile(
        "file", "avatar.png", "image/png",
        new byte[] {1, 2, 3});

    mvc.perform(multipart("/account/avatar")
            .file(file)
            .with(user("alice").roles("USER"))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

Imports: `org.springframework.mock.web.MockMultipartFile` and `MockMvcRequestBuilders.multipart`. Requires a controller accepting `MultipartFile` and a test file-storage service returning 204. The illustrative bytes are not a real image; test MIME/size/storage policies separately.

Negative:

```java
mvc.perform(multipart("/account/avatar")
        .file(file)
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());
```

In production, placing the token inside a multipart body can require multipart parsing **before** `CsrfFilter`; bytes/temp files might be processed before CSRF rejects, impacting resources. Consider sending the token in a header or query/parameter per your threat model and multipart architecture, and enforce upload size limits at edge/server. MockMvc's multipart mock does not verify real Servlet container parsers or filter order.

## 16. `permitAll()` Does Not Exempt POSTs from CSRF

In the sample config, `POST /public/feedback` is public for authorization:

```java
.requestMatchers(HttpMethod.POST, "/public/feedback")
    .permitAll()
```

Yet the CSRF filter still runs:

```java
@Test
void publicPostWithoutCsrfIsDenied() throws Exception {
    mvc.perform(post("/public/feedback")
            .param("message", "Hello"))
        .andExpect(status().isForbidden());
}

@Test
void publicPostWithCsrfParameterIsAccepted() throws Exception {
    mvc.perform(post("/public/feedback")
            .param("message", "Hello")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

An anonymous request **can still hold a valid CSRF token** when the server issues tokens for public forms. A token is not proof of login.

### 16.1. Webhooks and Machine-to-Machine Calls Need Dedicated Design

If a POST webhook authenticates solely via sender signature and **does not rely on browser cookies/auto-credentials**, its CSRF threat model differs from browser forms. Create a dedicated policy/chain, test signature/timestamp/replay protection, and scope any CSRF exception strictly to that URL; never turn off CSRF for the entire browser chain just to let a webhook through.

## 17. Distinguishing CSRF 403 from Missing-Role 403

For `POST /admin/settings` requiring ADMIN and CSRF:

| Principal | CSRF | Expected per Fixture | Layer to Observe |
|---|---|---|---|
| USER | Missing | 403 | CSRF |
| USER | Valid | 403 | Role authorization |
| ADMIN | Missing | 403 | CSRF |
| ADMIN | Invalid | 403 | CSRF |
| ADMIN | Valid | 204 | Controller |
| Anonymous | Valid | 302 login | Authentication |

Write three tests sharing the same path/business parameters:

```java
@Test
void userCannotWriteAdminEvenWithCsrf() throws Exception {
    mvc.perform(post("/admin/settings")
            .param("theme", "dark")
            .with(user("alice").roles("USER"))
            .with(csrf()))
        .andExpect(status().isForbidden());
}

@Test
void adminWithoutCsrfIsForbidden() throws Exception {
    mvc.perform(post("/admin/settings")
            .param("theme", "dark")
            .with(user("root").roles("ADMIN")))
        .andExpect(status().isForbidden());
}

@Test
void adminWithCsrfCanWrite() throws Exception {
    mvc.perform(post("/admin/settings")
            .param("theme", "dark")
            .with(user("root").roles("ADMIN"))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

If you only have a USER + missing CSRF test returning 403, it still passes **even if someone deletes the ADMIN rule**, because CSRF blocks first. To test roles, supply valid CSRF; to test CSRF, supply a principal with sufficient authority.

### 17.1. Using a Service Spy/Mock to Verify No Side Effects

If `ChangeRecorder` is a Mockito mock properly injected into the controller:

```java
mvc.perform(post("/admin/settings")
        .param("theme", "dark")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isForbidden());

verify(recorder, never()).recordAdminTheme(anyString());
```

Tests must reset mock history and include the positive case calling `recorder` for ADMIN + valid token. An uninjected mock makes `never()` pass trivially without proving anything.

## 18. Authenticated Users and CSRF Tokens Do Not Substitute for One Another

`@WithMockUser` or `with(user())` creates only the mock `SecurityContext`/Auth, while `csrf()` creates the submitted CSRF token. Use the pair:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void mockUserWithoutCsrfStillForbidden() throws Exception {
    mvc.perform(post("/account/profile")
            .param("displayName", "Alice"))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser(username = "alice", roles = "USER")
void mockUserWithCsrfAccepted() throws Exception {
    mvc.perform(post("/account/profile")
            .param("displayName", "Alice")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

With anonymous + token:

```java
mvc.perform(post("/account/profile")
        .param("displayName", "Alice")
        .with(anonymous())
        .with(csrf()))
    .andExpect(status().is3xxRedirection());
```

In a browser form-login chain, the token passes yet anonymous must log in; a Bearer API chain may return 401. `@WithUserDetails` likewise only loads a principal from the store without submitting a form password or adding a token.

### 18.1. Test Request Post-Processors Along One Axis at a Time

Keep the user fixed and vary only the token to test CSRF. Keep the token valid and vary only the role to test authorization. If you change method, path, principal, and CSRF simultaneously, a 403 fails to pinpoint which condition caused the rejection.
## 19. Login/Logout: `csrf()` Lets the Password Filter Run After CSRF

Spring Security Servlet's default form-login handles username/password via a POST. When CSRF is enabled, that request is also an unsafe method.

### 19.1. Password Present, CSRF Missing

```java
@Test
void loginWithoutCsrfIsRejected() throws Exception {
    mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "correct-password"))
        .andExpect(status().isForbidden());
}
```

A 403 here **does not prove the password was wrong**: `CsrfFilter` may have terminated the request before `UsernamePasswordAuthenticationFilter` authenticated.

### 19.2. Valid Token, Wrong Password

```java
@Test
void loginWrongPasswordWithCsrfStillFails()
        throws Exception {
    mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "wrong-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrlPattern("**/login?error"));
}
```

This example assumes default form login with `/login?error` as the failure URL; a custom authentication failure handler may use another status/URL. With valid CSRF, the authentication filter finally gets to process username/password. The test requires a real `UserDetailsService`/`PasswordEncoder` and test user.

### 19.3. Correct Password + Valid CSRF Parameter

```java
@Test
void loginWithCsrfThenAccessPrivatePage()
        throws Exception {
    MvcResult login = mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "correct-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) login.getRequest().getSession(false);

    assertNotNull(session);

    mvc.perform(get("/account")
            .session(session))
        .andExpect(status().isOk());
}
```

**Never conclude login succeeded from 302 alone**: failure redirects can also be 302. Check the redirect target, session, and subsequent private request. After session fixation protection, the session ID may rotate; use the post-login session. Tests using `with(csrf())` still do not verify that the real frontend retrieves the token from the login form/page.

### 19.4. Logout Also Needs CSRF When Enabled

```java
mvc.perform(post("/logout")
        .session(session)
        .with(csrf()))
    .andExpect(status().is3xxRedirection());
```

Verify session invalidation and that a subsequent request is no longer authorized, not just the redirect. The CSRF token may be cleared after login/logout and require re-issuance depending on strategy.

## 20. Testing Real Server-Issued Tokens: GET → POST Parameter

`with(csrf())` suits filter/protection tests. Yet when verifying **the client receives and echoes the token**, use a server-issued token instead of the helper on the POST.

### 20.1. Illustrative Test-Only/Same-Origin Token Endpoint

Add to the controller:

```java
@GetMapping("/csrf")
Map<String, String> csrfToken(
        @RequestAttribute("_csrf") CsrfToken token) {
    return Map.of(
        "parameterName", token.getParameterName(),
        "headerName", token.getHeaderName(),
        "token", token.getToken());
}
```

Imports: `java.util.Map`, `org.springframework.security.web.csrf.CsrfToken`, and `org.springframework.web.bind.annotation.RequestAttribute`.

This illustrates controlled token issuance for a frontend. Token-bearing responses must avoid intermediary caching, set appropriate cache-control, never expose tokens to untrusted cross-origin readers, and never appear in logs. `token.getToken()` also triggers deferred token generation when the version/config uses lazy tokens.

### 20.2. Same Session, POST Using the Issued Parameter

```java
@Test
void serverIssuedCsrfParameterWorksWithoutTestHelper()
        throws Exception {
    MockHttpSession session = new MockHttpSession();

    MvcResult issued = mvc.perform(get("/csrf")
            .session(session))
        .andExpect(status().isOk())
        .andReturn();

    String response = issued.getResponse()
        .getContentAsString();

    String parameterName =
        JsonPath.read(response, "$.parameterName");
    String submittedToken =
        JsonPath.read(response, "$.token");

    mvc.perform(post("/account/profile")
            .session(session)
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .param(parameterName, submittedToken))
        .andExpect(status().isNoContent());
}
```

Suggested imports:

```java
import com.jayway.jsonpath.JsonPath;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
```

Explanation:

1. `GET /csrf` issues a token for the request, and the session stores the expected token via the common `HttpSessionCsrfTokenRepository`.
2. The test reads **the parameter name** and **the client-visible value** rather than hardcoding `_csrf` or a literal token.
3. The POST keeps the same `MockHttpSession` and submits the token via `.param(parameterName, submittedToken)`.
4. `with(user())` still mocks authentication — this is a **token issuance/session flow test**, not an end-to-end password/login test.
5. With a cookie repository or custom handler, adapt cookie preservation and request extraction to the real contract.

In Spring Security 6, `CsrfToken.getToken()` exposed on the request may be an **XOR-masked token**, distinct from the raw expected token. Submit the real value emitted by the endpoint rather than reading the raw token from the repository and assuming equivalence.

### 20.3. Token from Session A Must Be Rejected in Session B

With a session-based repository, create two distinct `MockHttpSession` instances: GET token A in session A; submit that token in an authenticated POST using session B. Because session B's expected token does not match, `CsrfFilter` must reject it.

**Important:** With `CookieCsrfTokenRepository`, swapping only `MockHttpSession` is insufficient because the expected token lives in a cookie; design a mismatched cookie/header/parameter negative test instead of assuming session binding.

### 20.4. Why Not Use `with(csrf())` in the Issuance Test?

If the POST still calls `.with(csrf())`, the helper may generate a valid token independently of the earlier GET, so a broken GET endpoint or form missing a token would still pass. To prove issuance, the POST must submit **the value extracted from the prior response**.

## 21. `CsrfTokenRepository`, Lazy Tokens, and XOR Masking

In Servlet Spring Security, CSRF protection coordinates:

- `CsrfTokenRepository`: creates/stores/loads the expected token (typically `HttpSessionCsrfTokenRepository` or `CookieCsrfTokenRepository`).
- `CsrfTokenRequestHandler`: exposes the token on the request and decodes/extracts the submitted token from parameter/header.
- `CsrfFilter`: decides which HTTP methods require token checking and rejects missing/invalid ones.
- Authentication, HTTP authorization, and business services retain their own responsibilities.

### 21.1. The Parameter Name Need Not Always Be `_csrf`

In common defaults, `CsrfToken.getParameterName()` is `_csrf`. Repositories/custom handlers can rename it or change extraction. `.with(csrf())` handles Spring Security Test's supported configurations, yet real issuance tests should read `parameterName` from the server to avoid hardcoding.

### 21.2. Lazy Tokens: Not Every GET Creates a Cookie/Token

Modern Spring Security can defer token creation until the application actually reads it. Thus a `GET /public` that neither renders a form nor accesses the token may emit no CSRF cookie/session entry. To test issuance, hit an endpoint/form that actually invokes `csrfToken.getToken()`.

### 21.3. XOR Masking/BREACH Protection

`XorCsrfTokenRequestAttributeHandler` masks the raw token when exposed in HTML forms to mitigate side-channel attacks like BREACH. The token in a hidden input can change on every response even when the repository's expected token stays the same. A test comparing the raw repository token string directly against the rendered form token can fail on a false model.

The right approach is testing server-issued tokens through the real request handler: GET form/endpoint, read the submitted value, POST within the same session/context.

### 21.4. Cookie Repositories in SPAs Have Different Characteristics

`CookieCsrfTokenRepository.withHttpOnlyFalse()` works when frontends must read the CSRF cookie via JavaScript, though allowing JS cookie access raises XSS impact. Pair with CSP, HTTPS/SameSite, origin isolation, zero sensitive data in logs, and request handlers distinguishing raw cookie tokens from masked form tokens.

Never assume changing the repository alone suffices for all Spring Security 6 SPAs; use an appropriate custom handler when frontends send raw tokens in headers, and test the real cookie/header flow. `csrf().asHeader()` can pass in a mock while real browsers fail with 403 if handler/encoding expectations mismatch.

### 21.5. Authentication/Logout Can Reset Tokens

Spring Security includes strategies/handlers such as `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` that invalidate stale tokens on those events. Frontends may need to GET a fresh token after login/logout, especially with lazy tokens. Never reuse an old token across sessions and mistake a resulting 403 for "lost authentication".

## 22. Bearer-Only APIs: When CSRF Parameters Are Not Required

A stateless API authenticating solely via client-attached Bearer headers has a different threat model from browser session cookies. If it **does not accept browser auto-sent credentials** (cookies/Basic/sessions), CSRF can be disabled specifically in the API chain after threat evaluation.

```java
@Configuration
@EnableWebSecurity
public class ApiAndBrowserSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            // Only for pure Bearer APIs, without cookie auth.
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
                .requestMatchers("/login").permitAll()
                .anyRequest().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

Requires OAuth2 Resource Server/JWT, `JwtDecoder`, and business controller fixtures. `@Order` keeps the API chain ahead of the browser fallback.

### 22.1. Bearer API Proceeds Without `csrf()`

```java
@Test
void bearerApiPostCanProceedWithoutCsrfToken()
        throws Exception {
    mvc.perform(post("/api/orders")
            .with(jwt()
                .jwt(j -> j.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_orders.write")))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"book\"}"))
        .andExpect(status().isCreated());
}
```

The test uses `with(jwt())` to construct mock JWT authentication; it **does not** verify signature, issuer, or audience. A POST can omit CSRF in this designed API chain, yet still needs valid JWT/authorities and business authorization.

### 22.2. Two Mandatory Negative Controls

```java
mvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"book\"}"))
    .andExpect(status().isUnauthorized());

mvc.perform(post("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"book\"}"))
    .andExpect(status().isForbidden());
```

If an API POST without JWT returns 403 CSRF, check chain matcher/order or whether the API URL accepts browser auto-credentials. **Never disable CSRF across the browser chain** just to make API tests pass.

### 22.3. JSON APIs Are Not Automatically CSRF-Exempt

An `/api/**` endpoint accepting browser-attached `JSESSIONID` or HTTP Basic still faces CSRF risk; labels like REST/JSON do not decide. If both cookies and Bearer are supported on the same URL, evaluate every authentication path and browser behavior.

## 23. CORS, SameSite, and CSP/HSTS: Layers That Do Not Replace `csrf()`

Cross-origin browsers enforce multiple independent decisions:

| Mechanism | What Does It Solve? | What It Does Not Replace |
|---|---|---|
| CORS | Which Origins' JS may read responses/call APIs per browser rules | CSRF, authentication, and owner authorization |
| SameSite cookies | Limits when browsers auto-send cookies based on site context | Full CSRF token policy across all browsers/topologies |
| CSRF | Unsafe request carries submitted token matching expected token | Login, roles/scopes, business ownership |
| CSP | Which script/style/frame sources an HTML document may load | CSRF and HTTP authorization |
| HSTS | Browsers stick to HTTPS for the host | CSRF and session authentication |
| HTTP firewall | Rejects malformed URL/method requests before the chain | CSRF token validation and resource ownership |

### 23.1. Preflight Is Not a Token-Bearing POST

```http
OPTIONS /account/profile HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Preflight typically carries neither the session cookie nor the real POST's CSRF token; Spring Security's default CSRF matcher does not require a token on OPTIONS. An API/browser chain with a proper CORS policy handles preflight early, while the subsequent POST must still authenticate and submit CSRF if cookie auth is used.

**The Section 7 fixture has not configured CORS yet**, so preflight tests must add `CorsConfigurationSource`/`http.cors(...)` with origin/method/header allowlists before expecting allow-origin headers.

### 23.2. An HTML GET Can Need CSP Even Without Needing CSRF

`GET /login` usually needs no CSRF token, yet its HTML response should carry an appropriate CSP and `X-Content-Type-Options`. A POST rejected with CSRF 403 can still carry security headers written by `HeaderWriterFilter` before commit. A CSP header does not prove CSRF succeeded.

### 23.3. MockMvc `secure(true)` Does Not Test Real HTTPS

```java
mvc.perform(get("/login").secure(true))
    .andExpect(header().exists(
        "Strict-Transport-Security"));
```

Only simulates `request.isSecure()`, not TLS termination, forwarded headers, browser-recorded HSTS, or CDN/gateway-generated responses. Use HTTP/browser integration when edge security is the goal.
## 24. Sample MockMvc Test Class: Testing Parameter Tokens Across Boundaries

The class below uses `BrowserCsrfSecurityConfig`, `AccountController`, and a `ChangeRecorder` test bean. Tests expecting 204 require the Section 8 controller fixture and matching parameters. All tests run with the application context's Spring Security Servlet filters—**never** with `addFilters=false`.

```java
@SpringBootTest
@AutoConfigureMockMvc
class CsrfRequestParameterContractTest {

    @Autowired
    MockMvc mvc;

    @Test
    void validParameterTokenAllowsAuthenticatedPost()
            throws Exception {
        mvc.perform(post("/account/profile")
                .param("displayName", "Alice")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void tokenIsSubmittedAsRequestParameterByDefault()
            throws Exception {
        mvc.perform(post("/account/profile")
                .param("displayName", "Alice")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent())
            .andExpect(result -> assertNotNull(
                result.getRequest().getParameter("_csrf")));
    }

    @Test
    void authenticatedWithoutTokenGets403() throws Exception {
        mvc.perform(post("/account/profile")
                .param("displayName", "Alice")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidParameterTokenGets403() throws Exception {
        mvc.perform(post("/account/profile")
                .param("displayName", "Alice")
                .with(user("alice").roles("USER"))
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void headerAlternativeCanAlsoBeAccepted()
            throws Exception {
        mvc.perform(post("/account/profile")
                .param("displayName", "Alice")
                .with(user("alice").roles("USER"))
                .with(csrf().asHeader()))
            .andExpect(status().isNoContent());
    }

    @Test
    void validTokenDoesNotAuthenticateAnonymous()
            throws Exception {
        mvc.perform(post("/account/profile")
                .param("displayName", "Alice")
                .with(anonymous())
                .with(csrf()))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void publicPostStillRequiresToken() throws Exception {
        mvc.perform(post("/public/feedback")
                .param("message", "Hello"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/public/feedback")
                .param("message", "Hello")
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void userCannotCallAdminEvenWithValidToken()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .param("theme", "dark")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminStillNeedsToken() throws Exception {
        mvc.perform(post("/admin/settings")
                .param("theme", "dark")
                .with(user("root").roles("ADMIN")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminWithTokenCanCallHandler() throws Exception {
        mvc.perform(post("/admin/settings")
                .param("theme", "dark")
                .with(user("root").roles("ADMIN"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void safeGetDoesNotNeedToken() throws Exception {
        mvc.perform(get("/account")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk());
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
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

### 24.1. Conditions for This Test Class to Be Meaningful

1. `BrowserCsrfSecurityConfig` or the actual browser policy under test must load with CSRF enabled.
2. MockMvc must integrate the Spring Security filter chain.
3. `AccountController` and the `ChangeRecorder` bean must exist; positive controller paths return 204.
4. The default CSRF parameter name must be `_csrf` for the explicit assertion in the second test; with a custom repository/handler, adjust checks to match real token metadata.
5. Never use a custom `AccessDeniedHandler` with a different contract and then claim the illustrative statuses are universal invariants.
6. When checking side effects, reset Mockito mocks or fixture data between tests.
7. CSRF helper tests **do not prove the production frontend** emits/receives/submits hidden inputs accurately.

### 24.2. Why Is This Suite Stronger Than a Single `with(csrf())` Request?

If someone disables browser CSRF, positive tests still pass, yet **missing/invalid** tests fail. If someone drops the ADMIN rule, the USER + valid-CSRF negative test fails. If someone removes authentication, the anonymous + valid-CSRF test changes. This is a **counter-proof matrix** that catches weakened protections.

## 25. Diagnosing Statuses Once `csrf()` Has Been Added

| Symptom | Possibilities | How to Identify |
|---|---|---|
| `POST with(csrf())` still 403 | Missing role, different custom CSRF handler/repository, wrong chain, method security, or business 403 | Keep ADMIN role, compare valid vs. invalid, inspect selected chain/logs |
| `POST with(csrf())` returns 302 | CSRF passed, yet anonymous needs login | Add `with(user())`, inspect `Location` |
| `POST with(csrf())` returns 401 | API authentication entry point; request unauthenticated | Check API/browser chains and credentials |
| `POST with(csrf())` returns 400 | Missing `@RequestParam`, invalid JSON, or validation | Supply valid business input, check MVC binding |
| `POST with(csrf())` returns 404 | Missing controller/resource | Create proper fixture, do not loosen security |
| `POST with(csrf())` returns 405 | Method not mapped | Check `@PostMapping` and path |
| `POST with(csrf())` returns 500 | Service/database/fixture error | Inspect stack/error mapping; do not blame CSRF |
| Missing token still returns 204 | CSRF disabled, MockMvc lacks filters, or path exempted | Check `addFilters`, matchers, `csrf().ignoringRequestMatchers` |
| Invalid token still returns 204 | CSRF filter not applied or buggy custom handler | Negative tests, TRACE, and filter setup |
| Parameter passes yet header fails | Custom `CsrfTokenRequestHandler` or wrong header name/format | Inspect GET token metadata and request handler |
| Helper passes yet HTML form fails | Template fails to render hidden token or stale session/token | GET form → POST same session |
| Helper passes yet SPA fails | Raw cookie token vs. XOR handler, missing CORS header, `SameSite` | Cookie/header E2E tests |
| GET does not emit CSRF cookie | Deferred token not accessed | Check `CsrfToken.getToken()` at form/endpoint |
| Login has CSRF yet redirects to error | Wrong password or auth provider/redirect handler | Check login failure/success path |
| Logout has CSRF yet user stays authenticated | Different session/cookie/token source | Check session invalidation and post-logout requests |
| Browser POST uses cookies yet CSRF-less API test passes | Test targeted Bearer chain or inaccurate threat model | Verify actual URL's credential types |

### 25.1. Check the Selected Chain First

A `POST /account/profile` must enter the browser chain containing `CsrfFilter`. If `@Order` or `securityMatcher` sends it into the stateless API chain (CSRF disabled), a tokenless test may return 200. A `POST /api/orders` hitting the browser fallback may get 403 CSRF even when the API uses Bearer JWTs.

**Never replace `with(csrf())` by disabling CSRF** to fix chain-selection bugs. Verify URLs after gateway rewrites, filter registrations, and first-matching chains.

### 25.2. Enable Short-Term Diagnostics Without Logging Secrets

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.access=DEBUG
logging.level.org.springframework.security.web.authentication=DEBUG
```

Loggers and messages depend on Spring Security version. Log only request ID, method/path, dispatcher type, selected chain, boolean token present/valid outcome, and status; **never log token strings, session cookies, passwords, or JWTs**. Lower log levels after investigation.

### 25.3. Six-Step Procedure

1. Does MockMvc have Spring Security filters attached?
2. Is the request an unsafe method hitting the right browser chain?
3. Is the CSRF token missing, invalid, parameter, or header? Which repository holds the expected token?
4. With the same principal and payload, does valid `csrf()` reach the controller?
5. If still blocked, which authentication/role/service/validation rule caused it?
6. If the helper passes while browsers fail, inspect issuance/cookies/hidden inputs/headers, CORS, proxy, and `SameSite` via real HTTP/E2E.

## 26. MockMvc Scope and When Real HTTP Is Needed

`MockMvc` is well suited for testing Servlet `CsrfFilter` behavior, security chains, and controller mappings, yet does not simulate every production factor.

### 26.1. What MockMvc Tests Well

- Request parameters carrying valid CSRF tokens via `with(csrf())`.
- Missing/invalid tokens rejected per chain policy.
- Roles/authentication still enforced when tokens are valid.
- Request post-processors for form, JSON, and multipart with fixtures.
- GET issuance → POST with mock session at the Servlet security context level.
- Header/security result assertions for filters attached to MockMvc.

### 26.2. What Requires Real HTTP/Browser Integration

- Real HTML templates rendering hidden CSRF fields, browsers following redirects and submitting forms.
- Cookie `Secure`/`HttpOnly`/`SameSite`, domain/path, reverse proxy TLS termination.
- Cookie-based SPA raw token/header/XOR request handlers and CORS preflights.
- Multipart filter order, raw request body parsing, upload resource limits.
- CSRF token refresh after login/logout via real session cookies.
- Servlet filter registration across `ERROR`/`FORWARD`/`ASYNC` dispatches.
- CDN cache/`no-store` on responses containing CSRF tokens.
- Backend/gateway URL rewriting and request normalization.
- Browser CSP enforcement and HSTS over public HTTPS origins.

A real-server integration test can use:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CsrfRealServletHttpTest {
    // Use TestRestTemplate or an appropriate HTTP client:
    // GET form/token, preserve cookies, POST form-urlencoded.
}
```

If the app sits behind a gateway/proxy/CDN, test through **staging ingress**, not just the random-port backend.

### 26.3. Staging Request Examples (Without Real Tokens)

```bash
# Inspect form/login headers without auto-following redirects:
curl -i https://app.example.com/login

# Request missing CSRF, without session:
curl -i -X POST https://app.example.com/account/profile \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data 'displayName=Alice'
```

These commands only illustrate request shape; to truly test CSRF vs. auth, supply a valid session cookie/identity and a server-issued token. Never send production tokens/cookies/passwords into public logs. `curl` does not enforce CORS/CSP or `SameSite` like browsers.

## 27. Practice Exercises

### Exercise A — Valid CSRF Parameter

Write a test for `POST /account/profile` with `.with(user("alice"))`, `.param("displayName", "Alice")`, and `.with(csrf())`. Assert 204 and that the request carries the default CSRF parameter.

### Exercise B — Change Only One Variable

Keep path, method, principal, and business input identical. Run three tests—missing, invalid, and valid token—expecting 403/403/204 and zero side effects in the first two.

### Exercise C — Parameter vs. Header

Compare `csrf()` and `csrf().asHeader()` on the same controller. Create invalid-token cases for both, identify which mode the real frontend uses, and write matching negative tests.

### Exercise D — Hardcoding an Invalid Token

Try `.param("_csrf","abc")` without fetching the expected token and explain why it returns 403. Then use `GET /csrf` to obtain the server-issued value and POST with `.param(parameterName, token)` in the same session.

### Exercise E — `permitAll()` Does Not Replace CSRF

Set `POST /public/feedback` to `permitAll()`. Verify anonymous without token gets 403, while anonymous with `csrf()` + valid message gets 204.

### Exercise F — Role Differs from CSRF

Create three tests—USER + valid CSRF, ADMIN + missing CSRF, ADMIN + valid CSRF—for `POST /admin/settings`. Identify which filter/policy causes each 403 and verify the recorder does not run when blocked.

### Exercise G — Real HTML Form

Render an HTML form with a hidden input from `CsrfToken`. Write a test that GETs the form and POSTs in the same session without using the helper on the POST, confirming the form actually emits the token.

### Exercise H — JSON SPA

Write JSON POST tests with `csrf()` and `csrf().asHeader()`. Add browser/HTTP integration receiving real cookies/tokens, sending the CSRF header, and checking CORS preflight if cross-origin.

### Exercise I — Multipart Upload

Create a `MockMultipartFile` and test upload with valid/missing tokens. Compare behavior against a real Servlet server where multipart parsing/filter order differs, without uploading sensitive files.

### Exercise J — Login/Logout

POST login without CSRF (403); with CSRF and wrong password enters the failure handler; with CSRF and right password creates a session. POST logout with token and verify access is revoked.

### Exercise K — Bearer-Only API

Configure a cookie-less JWT API chain and a CSRF-protected browser fallback. Verify API POST with write-scope JWT and no `csrf()` proceeds; browser POST without CSRF still returns 403. Write a threat-model justification rather than inferring from the name REST.

### Exercise L — Anti-Regression

In a test-only branch, try removing Spring Security filters or disabling browser CSRF and observe missing/invalid CSRF negative tests fail. Restore the proper config; never push weakened configs to production.

## 28. Self-Check Questions

**1. Where does `csrf()` send the token by default in Servlet MockMvc?**  
In a request parameter, usually named `_csrf` per default token metadata.

**2. What do you use to send the CSRF token via a header?**  
`csrf().asHeader()`.

**3. Does `with(csrf())` create an authenticated principal?**  
No. Separate authentication is needed, such as `@WithMockUser`, `user()`, or real credentials.

**4. Does `@WithMockUser` automatically send a CSRF token on POSTs?**  
No. It creates a mock principal without attaching a CSRF parameter/header.

**5. Why can a POST with `csrf()` still return 403?**  
Missing role/scope, incompatible custom CSRF handler/repository, method security, or business denial; isolate the cause.

**6. Why is `.param("_csrf", "abc")` usually invalid?**  
Because that string does not match the expected token stored by the server.

**7. Why do you need three tests: missing, invalid, and valid?**  
To detect a disabled CSRF filter and distinguish absent tokens from wrong tokens.

**8. Does `permitAll()` disable CSRF for POSTs?**  
No. Authorization and CSRF are two independent layers.

**9. Does a GET normally require CSRF by default?**  
Normally no. GET must obey safe method semantics and perform no mutations.

**10. Does `csrf()` on a JSON POST prove an SPA really sends the token properly?**  
No. The helper can add a request parameter in the mock even when the SPA sends tokens via header/cookie.

**11. Is a login POST with the right password guaranteed to succeed without CSRF?**  
No. CSRF can reject before the login filter runs.

**12. Why must issuance tests fetch the token from GET and POST without `csrf()`?**  
To verify the token is issued by the server and submitted back accurately in the same context, without the helper masking GET bugs.

**13. Can Spring Security 6 send a masked token in forms?**  
Yes. The XOR token request handler can produce a representation differing from the raw repository value.

**14. Is `CookieCsrfTokenRepository.withHttpOnlyFalse()` always enough for SPAs?**  
No. You must also consider raw header token/XOR handlers, lazy loading, XSS, CORS, and cookie policies.

**15. When can an API omit CSRF?**  
When the credential/threat model shows the API truly uses only client-supplied Bearer headers and accepts no browser auto-credentials.

**16. Why can a public anonymous POST still require a token?**  
Because `permitAll()` only governs authorization; it does not skip `CsrfFilter`.

**17. Does MockMvc `secure(true)` test production TLS/HSTS?**  
No. It only simulates the request secure flag; HTTPS edge/browser tests are required.

**18. Why does omitting security filters from MockMvc make CSRF tests worthless?**  
Because `with(csrf())` only modifies the request; if `CsrfFilter` never runs, no CSRF validation is tested.

## 29. Architectural Takeaways

- **In Servlet MockMvc, `with(csrf())` sends a valid token via a request parameter by default.** The common name is `_csrf`, though code must respect `CsrfToken.getParameterName()`.
- **`csrf()` differs from `csrf().asHeader()`.** Parameters fit hidden form fields; headers fit many SPA/AJAX clients, depending on the request handler.
- **A valid token does not mean a user is logged in or authorized.** Pair `user()`/`@WithMockUser` separately with `csrf()`, and test authorization/resource ownership independently.
- **Test missing, invalid, and valid tokens on the same request.** Negative tests must fail if the CSRF filter is disabled; positive cases prove the handler can run.
- **`permitAll()` does not exempt CSRF**, and safe GETs do not mean unsafe POSTs can skip tokens.
- **Do not hardcode `_csrf=abc` and expect a valid token.** The helper creates test tokens; to test real issuance, GET the server token and POST in the same session/cookie with the issued value.
- **JSON/multipart must be checked against the real client protocol.** A green MockMvc parameter test does not prove browser/SPA/cookie/header handling or upload filter order works.
- **Spring Security 6 lazy/XOR/cookie token lifecycles must be understood for SPAs.** Never weaken security just because test helpers pass while browsers fail.
- **Pure Bearer-only APIs can have a different CSRF policy from browser sessions**, but every real credential path must be evaluated before exempting.
- **MockMvc must actually run the Spring Security filter chain.** Security Test helpers do not register filters automatically; HTTP/server/browser integration covers what mocks cannot.
