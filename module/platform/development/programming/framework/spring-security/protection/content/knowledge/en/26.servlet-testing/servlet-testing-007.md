# Testing Missing-Token Requests and Safe Methods

> **Chapter:** Servlet Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts.  
> **Focus:** In Spring Security Servlet, HTTP requests with **unsafe methods** such as POST/PUT/PATCH/DELETE normally undergo CSRF checks; if a submitted token is missing, `CsrfFilter` usually rejects them. Conversely, the default CSRF request matcher treats GET/HEAD/OPTIONS/TRACE as **safe methods** and requires no submitted token. This **does not** exempt authentication, authorization, CORS, the HTTP firewall, or the obligation for safe methods to remain side-effect-free.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain what a **missing-CSRF-token request** is and distinguish it from invalid and valid tokens in Spring Security Test.
2. Understand `CsrfFilter.DEFAULT_CSRF_MATCHER` and the default safe-method list: `GET`, `HEAD`, `OPTIONS`, and `TRACE`.
3. Know why `POST`, `PUT`, `PATCH`, and `DELETE` normally require tokens on a CSRF-enabled browser session chain.
4. Write `MockMvc` tests verifying that a tokenless POST is rejected while an equivalent POST with `with(csrf())` proceeds.
5. Verify GET/HEAD/OPTIONS require no token when permitted by the app; never equate "no CSRF needed" with "anonymous access allowed".
6. Distinguish why `TRACE` requires no token from the CSRF matcher yet can still be rejected by `StrictHttpFirewall`, Servlet containers, or proxies.
7. Avoid putting state-changing operations in GET or other safe methods to bypass CSRF.
8. Explain why `permitAll()` affects only authorization and does not exempt public POSTs from CSRF.
9. Configure MockMvc properly so security filters actually participate, avoiding false positives from `addFilters=false`.
10. Isolate missing-CSRF 403s from missing-permission, CORS, or business-rule 403s using positive/negative controls.
11. Test CORS preflight OPTIONS without a CSRF token while ensuring the actual POST still requires CSRF, authentication, and authorization.
12. Understand the role of `CsrfTokenRepository`, lazy/deferred CSRF tokens, sessions/cookies, and presenting tokens to browsers.
13. Recognize that login/logout POSTs, HTML forms, AJAX/JSON, and multipart uploads can all require tokens.
14. Organize a method × token × principal test matrix, verifying zero side effects when blocked.
15. Know MockMvc's limitations and when Servlet HTTP servers, gateways, or browser tests are needed.

## 2. Two Distinct Questions: Does the Request Need a Token, and Is the Token Valid?

Separate CSRF security into two decisions:

- **Question A:** Does this request match `requireCsrfProtectionMatcher`? By default, unsafe HTTP methods require CSRF and safe methods do not.
- **Question B:** If CSRF is required, does the request's submitted token match the expected token handled by `CsrfTokenRepository`/`CsrfTokenRequestHandler`?

A GET without a token is not rejected by CSRF because Question A answers **no**; a POST without a token typically gets 403 because Question A answers **yes**, and Question B fails.

```mermaid
flowchart TD
    R["Servlet request enters SecurityFilterChain"] --> M{"Does CSRF matcher require a token?"}
    M -- "GET/HEAD/OPTIONS/TRACE: no by default" --> NEXT["Check authentication/authorization, CORS, MVC"]
    M -- "POST/PUT/PATCH/DELETE: yes by default" --> T{"Valid submitted token?"}
    T -- "Missing" --> DENY1["403 from CSRF protection"]
    T -- "Invalid" --> DENY2["403 from CSRF protection"]
    T -- "Valid" --> NEXT
    NEXT --> A{"Valid authentication and authorization?"}
    A -- "No" --> DENY3["302 login / 401 / 403"]
    A -- "Yes" --> HANDLER["Controller and service"]
```

This diagram illustrates a typical CSRF-enabled browser chain. An earlier filter (CORS, firewall, or custom filter) may commit a response early; once committed, not every subsequent filter or MVC handler runs.

### 2.1. "No Token" Must Be Expressed Accurately

For a MockMvc test, a request **missing a submitted CSRF token** supplies no CSRF value via parameter or header:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice"))
    .andExpect(status().isForbidden());
```

Do not call `.with(csrf())`, `.with(csrf().asHeader())`, or manually attach `_csrf`/`X-CSRF-TOKEN`. Note that in a real app, a token may already exist in the server repository while **the client omits submitting it**; that is still a missing *submitted* token request.

### 2.2. Missing Token Differs from Invalid Token

```java
// Submits no token.
post("/account/profile")
    .param("displayName", "Alice");

// Submits a token that is intentionally wrong.
post("/account/profile")
    .param("displayName", "Alice")
    .with(csrf().useInvalidToken());

// Submits a valid token.
post("/account/profile")
    .param("displayName", "Alice")
    .with(csrf());
```

Both of the first two cases can return 403, yet they test different goals. Do not call `csrf().useInvalidToken()` in a test named `missingCsrfTokenIsRejected`; that helper **already adds a token**.

## 3. Safe HTTP Methods in the Default CSRF Matcher

Spring Security Servlet commonly uses a request matcher equivalent to:

```java
// Conceptual model explaining the rule, not framework source code.
boolean requiresCsrf(String method) {
    return !Set.of("GET", "HEAD", "TRACE", "OPTIONS")
        .contains(method);
}
```

This list reflects how `CsrfFilter.DEFAULT_CSRF_MATCHER` classifies methods requiring CSRF checks. Do not copy this explanatory snippet as a production custom matcher if your app needs special method handling or custom policies.

| Method | Does Default CSRF Matcher Require a Token? | Remaining Responsibilities |
|---|---|---|
| GET | **No** | Authentication, authorization, CORS/headers, **must not cause mutations** |
| HEAD | **No** | Access control matching GET; produces no response body |
| OPTIONS | **No** | CORS preflight / `Allow` header / access per config |
| TRACE | **No** at CSRF matcher level | Should usually be rejected by HTTP firewall/container/proxy; never treat as a public endpoint |
| POST | **Yes** | CSRF + authentication/authorization + validation |
| PUT | **Yes** | CSRF when using browser session credentials; ownership/resource permissions |
| PATCH | **Yes** | CSRF when using browser session credentials; payload validation |
| DELETE | **Yes** | CSRF when using browser session credentials; never delete unowned resources |
| Extension methods | Usually **yes** if outside the safe allowlist | Firewall/parser may reject method before CSRF |

**Safe** in this context refers to **HTTP semantics** — the client does not expect the request to change application state. It never means "no authentication needed" or "no security headers needed". Ensure business side effects never live inside GET, HEAD, OPTIONS, or TRACE.

### 3.1. Why Does a Tokenless POST Usually Return 403 Even When Logged In?

Authentication and CSRF are two independent checks. A session cookie can be auto-attached by the browser, so knowing the user is Alice does not prove Alice intentionally initiated the browser request. The token adds anti-forgery proof per the threat model.

### 3.2. Why Can an Authenticated GET Return 200 Without a Token?

Under the default matcher, GET needs no submitted token. If the user is authorized to read the endpoint, the request reaches the handler and returns 200. **When anonymous**, a private GET returns 302 login or 401 due to authentication, not CSRF.

### 3.3. Safe Methods Can Still Be Used by the Server to Issue Tokens

A GET rendering an HTML form or `GET /csrf` can cause the framework to issue a token for the client's next POST. That differs from the GET **submitting** a token to pass validation. "GET needs no CSRF" does not mean requests never generate or store CSRF tokens.

## 4. Testing `CsrfFilter.DEFAULT_CSRF_MATCHER` Directly

You can unit-test matcher logic **without starting a controller**:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.web.csrf.CsrfFilter;

import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class DefaultCsrfMatcherTest {

    @Test
    void safeMethodsDoNotRequireCsrf() {
        for (String method :
                List.of("GET", "HEAD", "OPTIONS", "TRACE")) {
            MockHttpServletRequest request =
                new MockHttpServletRequest();
            request.setMethod(method);

            assertFalse(
                CsrfFilter.DEFAULT_CSRF_MATCHER.matches(request),
                method + " should not require CSRF");
        }
    }

    @Test
    void unsafeMethodsRequireCsrf() {
        for (String method :
                List.of("POST", "PUT", "PATCH", "DELETE")) {
            MockHttpServletRequest request =
                new MockHttpServletRequest();
            request.setMethod(method);

            assertTrue(
                CsrfFilter.DEFAULT_CSRF_MATCHER.matches(request),
                method + " should require CSRF");
        }
    }
}
```

**Scope of this test:** it proves the default CSRF request matcher's behavior directly on a request object. It **does not** prove the application uses the default matcher or that `CsrfFilter` actually runs inside Servlet `FilterChainProxy`.

If production configures a custom `requireCsrfProtectionMatcher`, test the actual matcher wired into production config rather than only the default constant.

### 4.1. TRACE Is a Common Trap When Explaining "Safe"

`TRACE` is in the list where the default **CSRF matcher requires no token**, yet Spring Security's default `StrictHttpFirewall` normally **disallows TRACE** because the firewall's allowed HTTP method list is stricter. Web servers/proxies also often disable TRACE.

Therefore:

- Checking `CsrfFilter.DEFAULT_CSRF_MATCHER.matches(mockRequestTRACE) == false` properly illustrates the CSRF classification.
- **Do not** expect `MockMvc.perform(request(TRACE,...))` to return 200 in a real app; it can hit `RequestRejectedException` or an error-handler response before the CSRF filter runs.
- Never relax `StrictHttpFirewall` just to prove TRACE is safe per the CSRF matcher.
- "TRACE needs no CSRF" **never means** "enable TRACE for public traffic".

## 5. Setting Up a Project for Servlet Security Testing

For Spring Boot MVC/Servlet, you need Spring MVC, Spring Security, and Spring Security Test.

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

Maven in an application using Spring Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Use a `spring-security-test` version matching the Spring Security runtime. Examples follow familiar Spring Security 6+/Spring Boot 3+ style; packages/configuration can vary across versions, so check your project's APIs when upgrading.

**Having the dependency does not mean MockMvc runs the filter chain automatically.** Configure Spring Security Test integration properly as shown next.

## 6. MockMvc Must Run the Real Servlet SecurityFilterChain

A full Spring Boot application test:

```java
@SpringBootTest
@AutoConfigureMockMvc
class CsrfMethodContractTest {

    @Autowired
    MockMvc mvc;
}
```

In matching Spring Boot configurations, `@AutoConfigureMockMvc` normally adds Servlet filters from the context with `addFilters=true` by default. When the app has Spring Security config, `FilterChainProxy` processes requests if registered.

If building MockMvc manually from `WebApplicationContext`:

```java
@SpringBootTest
class ManualSecurityMockMvcTest {

    @Autowired
    WebApplicationContext context;

    MockMvc mvc;

    @BeforeEach
    void init() {
        mvc = MockMvcBuilders
            .webAppContextSetup(context)
            .apply(springSecurity())
            .build();
    }
}
```

Key imports:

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

### 6.1. When Are Tests "Green" Yet Lacking CSRF Protection?

```java
// Only for testing Controllers without Servlet filters:
@AutoConfigureMockMvc(addFilters = false)
```

Or:

```java
// Standalone does not automatically load the Spring Security chain.
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(controller)
    .build();
```

If a tokenless POST returns 204 when it should return 403, check `addFilters`, `springSecurity()`, `@Order`/`securityMatcher`, `web.ignoring()`, or `csrf().disable()` before concluding Spring Security is not protecting the route.

### 6.2. `@WithMockUser` Is Also Insufficient If Filters Are Unattached

`@WithMockUser` mocks Authentication in the test security context; it does not attach `CsrfFilter`. Merely having a `FilterChainProxy` bean in the Spring context does not prove the test builder uses it either. Missing-token negative and valid-token positive tests are both behaviors that must be measured.

## 7. Illustrative Browser SecurityFilterChain Configuration

Let us use a browser chain with form login/session, keeping default CSRF and explicit URL authorization:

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
                    "/login", "/csrf", "/public/**").permitAll()
                .requestMatchers(HttpMethod.OPTIONS,
                    "/public/methods").permitAll()
                .requestMatchers(HttpMethod.POST,
                    "/public/feedback").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; object-src 'none'; " +
                        "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }
}
```

Under this policy:

| Request | HTTP Authorization | Default CSRF |
|---|---|---|
| GET `/account` | Authenticated | No token required |
| HEAD `/account` | Authenticated | No token required |
| OPTIONS `/public/methods` | Public | No token required |
| GET `/public/methods` | Public | No token required |
| POST `/account/profile` | Authenticated | Token required |
| PUT/PATCH `/account/profile` | Authenticated | Token required |
| DELETE `/account/profile` | Authenticated | Token required |
| POST `/public/feedback` | Public per authorization | **Still** requires token |
| POST `/admin/settings` | `ROLE_ADMIN` | Token required |
| POST `/login` | Form-login processing | Normally requires token |
| POST `/logout` | Logout | Normally requires token |

### 7.1. Why Does `permitAll()` Not Equal `ignoring()`?

`permitAll()` is an authorization outcome inside a running security chain; `CsrfFilter` can still require tokens on POSTs before authorization. By contrast, `web.ignoring()` skips the security chain for matching requests, typically dropping security filters/header writers along that path. Never use `ignoring()` to fix missing CSRF on a public POST.

### 7.2. Private GET/HEAD Still Must Be Authenticated

The default CSRF matcher requires no token for GET/HEAD, yet `anyRequest().authenticated()` still applies. An anonymous private GET redirects to login rather than becoming public just because the method is safe.

### 7.3. CORS Is Not Enabled in This Configuration

The example above suits same-origin or tests without CORS. When testing cross-origin preflights, add an allowlisted `http.cors(...)`/`CorsConfigurationSource`. Never expect an OPTIONS request with `Origin` to be CORS-approved simply because it needs no CSRF.

## 8. Controller and Service Fixture with Measurable Side Effects

A missing-CSRF test must prove **zero data mutations**, not just 403. Create a recorder interface:

```java
package example.web;

public interface MutationRecorder {
    void profileCreated(String displayName);
    void profileReplaced(String displayName);
    void profilePatched(String displayName);
    void profileDeleted();
    void feedbackSaved(String message);
    void adminThemeChanged(String theme);
}
```

Illustrative controller:

```java
package example.web;

import java.util.Map;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.*;

@RestController
class CsrfMethodController {

    private final MutationRecorder recorder;

    CsrfMethodController(MutationRecorder recorder) {
        this.recorder = recorder;
    }

    @GetMapping("/account")
    ResponseEntity<String> account() {
        return ResponseEntity.ok("account");
    }

    @GetMapping("/public/methods")
    ResponseEntity<String> publicMethodsGet() {
        return ResponseEntity.ok("safe");
    }

    @RequestMapping(path = "/public/methods",
                    method = RequestMethod.OPTIONS)
    ResponseEntity<Void> publicMethodsOptions() {
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/account/profile")
    ResponseEntity<Void> create(
            @RequestParam String displayName) {
        recorder.profileCreated(displayName);
        return ResponseEntity.noContent().build();
    }

    @PutMapping("/account/profile")
    ResponseEntity<Void> replace(
            @RequestParam String displayName) {
        recorder.profileReplaced(displayName);
        return ResponseEntity.noContent().build();
    }

    @PatchMapping("/account/profile")
    ResponseEntity<Void> patch(
            @RequestParam String displayName) {
        recorder.profilePatched(displayName);
        return ResponseEntity.noContent().build();
    }

    @DeleteMapping("/account/profile")
    ResponseEntity<Void> deleteProfile() {
        recorder.profileDeleted();
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/public/feedback")
    ResponseEntity<Void> feedback(
            @RequestParam String message) {
        recorder.feedbackSaved(message);
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/admin/settings")
    ResponseEntity<Void> settings(
            @RequestParam String theme) {
        recorder.adminThemeChanged(theme);
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/csrf")
    Map<String, String> csrf(
            @RequestAttribute("_csrf") CsrfToken token) {
        return Map.of(
            "parameterName", token.getParameterName(),
            "headerName", token.getHeaderName(),
            "token", token.getToken());
    }
}
```

`MutationRecorder` must have a bean implementation or test mock genuinely injected into the controller. To run tests, supply matching routes and payloads per fixture; do not expect 204 if the controller does not exist or required parameters are missing.

### 8.1. Why Do GET and OPTIONS Endpoints Not Call the Recorder?

They are read-only/safe handlers. Under the default CSRF matcher, safe methods have no token check; if a developer sneaks `recorder.profileDeleted()` into a GET, Spring Security **will not** automatically add CSRF validation to rescue bad API semantics.

### 8.2. Why Do Mock Recorders Need Positive Controls?

If a tokenless POST test returns 403 and `verifyNoInteractions(recorder)` passes, yet `recorder` is a mock never injected into the controller, the test passes meaninglessly. Add a valid-CSRF POST test that actually invokes `recorder.profileCreated("Alice")` to confirm wiring and side-effect coverage.

### 8.3. `GET /csrf` Does Not Mean GET Needs a Submitted Token

This endpoint issues tokens for same-origin clients/forms. Calling `token.getToken()` triggers deferred/lazy loading when active. Token-bearing responses need a proper cache policy, must never be exposed via credentialed CORS to attacker origins, and must never be logged. It is strictly a fixture for testing client issuance flows, not an authorization secret.
## 9. POST Missing Submitted CSRF Token: Foundational Negative Test

Same URL, authenticated user, and valid business input:

```java
@Test
void missingTokenDeniesAuthenticatedPost() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice"))
        .andExpect(status().isForbidden());
}
```

No `with(csrf())`, no `.param("_csrf",...)`, and no CSRF header. This tests a missing **submitted** token, even if the repository may have generated an expected token.

To rule out 403 from the controller/authorization:

```java
@Test
void validTokenLetsSameRequestReachHandler() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

### 9.1. Comparison with Invalid Token

```java
@Test
void invalidTokenDeniesSamePost() throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf().useInvalidToken()))
        .andExpect(status().isForbidden());
}
```

Three distinct cases: missing → 403; invalid → 403; valid → 204. When testing a missing token, **do not** call `csrf().useInvalidToken()`: that helper attaches a wrong token rather than simulating a missing one.

### 9.2. `@WithMockUser` Does Not Include a Token

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void mockPrincipalStillNeedsCsrfToken() throws Exception {
    mvc.perform(post("/account/profile")
            .param("displayName", "Alice"))
        .andExpect(status().isForbidden());
}
```

An authenticated test principal and a CSRF token are two independent conditions. `@WithMockUser` neither submits form login/passwords nor supplies `_csrf` parameters or `X-CSRF-TOKEN` headers.

## 10. Safe GET: Needs No CSRF, Still Needs Authentication

```java
@Test
void authenticatedGetWithoutTokenWorks() throws Exception {
    mvc.perform(get("/account")
            .with(user("alice").roles("USER")))
        .andExpect(status().isOk())
        .andExpect(content().string("account"));
}
```

Omitting a submitted token is **correct**, because GET is not required by the default CSRF matcher. Yet an anonymous private GET still must log in:

```java
@Test
void anonymousGetStillNeedsLogin() throws Exception {
    mvc.perform(get("/account"))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrlPattern("**/login"));
}
```

In a browser form-login chain, the entry point typically redirects; in a Bearer API chain, an anonymous private GET returns 401. **CSRF-safe does not mean authorization-public.**

### 10.1. Public GET

```java
@Test
void publicGetWorksWithoutCsrfOrUser() throws Exception {
    mvc.perform(get("/public/methods"))
        .andExpect(status().isOk())
        .andExpect(content().string("safe"));
}
```

Here `permitAll()` authorization opens the public URL, while the CSRF matcher exempts GET. These are two separate policies; do not use one 200 status to prove both without inspecting the config.

### 10.2. GET with an Invalid Token Can Still Return 200

```java
@Test
void safeGetIgnoresInvalidSubmittedCsrf() throws Exception {
    mvc.perform(get("/account")
            .with(user("alice").roles("USER"))
            .with(csrf().useInvalidToken()))
        .andExpect(status().isOk());
}
```

This test **does not** prove the CSRF filter missed an attack: GET is not a method requiring tokens under the default matcher. Never use a GET with an invalid token as a canary for POST CSRF protection.

## 11. HEAD: Requires No Token, Yet Authorization Still Applies

HEAD shares semantics with GET and carries no response body in real HTTP. Spring MVC typically serves HEAD via the matching GET mapping.

```java
@Test
void authenticatedHeadDoesNotNeedCsrf() throws Exception {
    mvc.perform(head("/account")
            .with(user("alice").roles("USER")))
        .andExpect(status().isOk());
}

@Test
void anonymousHeadPrivateStillRequiresLogin() throws Exception {
    mvc.perform(head("/account"))
        .andExpect(status().is3xxRedirection());
}
```

Do not assume `MockMvc` fully replicates network HEAD body handling, since there is no real Servlet HTTP listener. More importantly, a `@GetMapping` serving HEAD may still invoke its service; if a GET handler mutates state, that violates safe method semantics and risks being triggered via HEAD.

## 12. OPTIONS: Distinguishing Method Discovery from CORS Preflight

There are two common kinds of OPTIONS requests:

- Ordinary OPTIONS requesting method/metadata information.
- CORS preflight: OPTIONS carrying `Origin`, `Access-Control-Request-Method`, and usually `Access-Control-Request-Headers`.

The default CSRF matcher requires no token for either. Still, CORS processors, authorization, and MVC handlers can reject them.

### 12.1. OPTIONS Without Origin in the Fixture

```java
@Test
void ordinaryOptionsWithoutTokenCanPass() throws Exception {
    mvc.perform(options("/public/methods"))
        .andExpect(status().isNoContent());
}
```

This test relies on `@RequestMapping(method=OPTIONS)` and `permitAll()` authorization in the fixture. It does not test cross-origin CORS.

### 12.2. Preflight OPTIONS Does Not Send a CSRF Token Value

```http
OPTIONS /account/profile HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

The `Access-Control-Request-Headers` header only **declares the names** of headers the real POST intends to send; it contains no CSRF token to validate. CORS must handle preflight early without demanding cookies/login/CSRF on standard preflights.

### 12.3. OPTIONS Can Still Return 403 Due to CORS

If the Origin is missing from the allowlist, preflight can be rejected even though `CsrfFilter` requires no token. That is a **CORS denial**, not missing CSRF. Never blanket-ignore OPTIONS from the security chain if `CorsFilter` itself lives in that chain, or CORS processing will be lost.

## 13. TRACE: Safe in the CSRF Matcher, Usually Blocked by the Firewall

`TRACE` sits in the default CSRF safe allowlist, yet `StrictHttpFirewall` normally disallows TRACE under its default allowed-methods policy; Servlet containers or proxies often disable it too.

```java
@Test
void traceExcludedFromCsrfMatcherEvenIfFirewallRejectsIt() {
    MockHttpServletRequest req =
        new MockHttpServletRequest();
    req.setMethod("TRACE");
    assertFalse(CsrfFilter.DEFAULT_CSRF_MATCHER.matches(req));
}
```

Testing the matcher directly is completely different from testing HTTP TRACE end-to-end. **Never** expect TRACE to return 200 in full-chain MockMvc; it may raise `RequestRejectedException` or an error-handler response before `CsrfFilter` runs. Never relax the firewall to permit TRACE simply because it appears in the safe-methods group.

## 14. PUT and PATCH Without a Token Must Be Blocked

A browser application mutating data through REST methods also needs CSRF when using auto-sent credentials (cookies/sessions).

### 14.1. PUT — Missing and Valid Pair

```java
@Test
void putMissingCsrfIsForbidden() throws Exception {
    mvc.perform(put("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice"))
        .andExpect(status().isForbidden());
}

@Test
void putWithCsrfCanReplaceProfile() throws Exception {
    mvc.perform(put("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

### 14.2. PATCH — Missing and Valid Pair

```java
@Test
void patchMissingCsrfIsForbidden() throws Exception {
    mvc.perform(patch("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice"))
        .andExpect(status().isForbidden());
}

@Test
void patchWithCsrfCanModifyProfile() throws Exception {
    mvc.perform(patch("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

If a test suite covers only POST, a broken custom `requireCsrfProtectionMatcher` can leave PUT/PATCH exposed. Write negative/positive pairs for **every unsafe method the app accepts**, not just methods directly submitted by HTML forms.

## 15. DELETE Missing Token: Never Fix with GET /delete

```java
@Test
void deleteMissingCsrfIsForbidden() throws Exception {
    mvc.perform(delete("/account/profile")
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden());
}

@Test
void deleteWithCsrfCanReachHandler() throws Exception {
    mvc.perform(delete("/account/profile")
            .with(user("alice").roles("USER"))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

A valid CSRF token does not prove owner permission, so deleting another user's resource must still be blocked by authorization/services. Never convert it to GET to dodge tokens: link previews, crawlers, or attacker pages could accidentally trigger the mutation.

## 16. Method × Token Matrix for the Browser Fixture

Assuming the security config and controller from Sections 7–8 are loaded, requests have a sufficiently privileged principal for private URLs, payloads are valid, and the default CSRF matcher applies:

| Request | Missing Token | Invalid Token | Valid Token |
|---|---|---|---|
| GET `/account` (USER) | 200 | 200 | 200 |
| HEAD `/account` (USER) | 200 | 200 | 200 |
| OPTIONS `/public/methods` (anonymous) | 204 | 204 | 204 |
| POST `/account/profile` (USER) | 403 | 403 | 204 |
| PUT `/account/profile` (USER) | 403 | 403 | 204 |
| PATCH `/account/profile` (USER) | 403 | 403 | 204 |
| DELETE `/account/profile` (USER) | 403 | 403 | 204 |
| POST `/public/feedback` (anonymous) | 403 | 403 | 204 |
| POST `/admin/settings` (ADMIN) | 403 | 403 | 204 |
| POST `/admin/settings` (USER) | 403 from CSRF | 403 from CSRF | 403 from role |

TRACE is omitted from the HTTP status matrix because firewalls/containers typically block it before CSRF. The standalone `CsrfFilter.DEFAULT_CSRF_MATCHER` test already shows how it is classified.

### 16.1. Statuses Depend on Entry Points/Error Handlers

An app with a custom `AccessDeniedHandler`, `AuthenticationEntryPoint`, CORS filter, or different controller responses may not use these exact 200/204/302/403 codes. The goal is the *security invariant*: unsafe mutations without tokens are blocked; safe requests do not unnecessarily demand submitted tokens from CSRF; authentication and roles still apply.

## 17. Missing CSRF Differs from Missing Authentication

The browser form-login fixture yields this matrix:

| Principal | Missing CSRF on Private POST | Valid CSRF on Private POST |
|---|---|---|
| Anonymous | Typically 403 CSRF before login | Typically 302 login |
| Authenticated USER | 403 CSRF | 204 handler |
| Authenticated ADMIN | 403 CSRF | 204 handler |

```java
@Test
void anonymousMissingCsrfCanFailBeforeLogin() throws Exception {
    mvc.perform(post("/account/profile")
            .param("displayName", "Alice")
            .with(anonymous()))
        .andExpect(status().isForbidden());
}

@Test
void anonymousValidCsrfStillNeedsAuthentication()
        throws Exception {
    mvc.perform(post("/account/profile")
            .param("displayName", "Alice")
            .with(anonymous())
            .with(csrf()))
        .andExpect(status().is3xxRedirection());
}
```

If the goal is testing the **authentication entry point**, send valid CSRF so CSRF 403 does not mask it. If the goal is testing a **missing token**, use an authenticated user with sufficient privileges and valid payload. Never vary method, principal, and payload at once and then attribute a 403 to one specific filter.
## 18. `permitAll()` Does Not Exempt Public POSTs from CSRF

The public feedback endpoint in the fixture is `permitAll()` for HTTP authorization:

```java
.requestMatchers(HttpMethod.POST, "/public/feedback")
    .permitAll()
```

Yet POST is still an unsafe method, so the default CSRF filter requires a submitted token.

```java
@Test
void anonymousPublicPostWithoutCsrfIsRejected()
        throws Exception {
    mvc.perform(post("/public/feedback")
            .param("message", "Hello"))
        .andExpect(status().isForbidden());
}

@Test
void anonymousPublicPostWithCsrfCanSucceed()
        throws Exception {
    mvc.perform(post("/public/feedback")
            .param("message", "Hello")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

These two tests are particularly instructive: both are **anonymous**, differing only in the CSRF token. Public forms can receive server-issued tokens even before a user logs in. CSRF tokens grant no identity, and `permitAll()` does not remove `CsrfFilter`.

### 18.1. Public Form GET vs. Public Form POST Are Two Different Things

A `GET /public/feedback-form` normally needs no **submitted** token, yet must **render/issue** a token if the follow-up form POST needs CSRF. If the frontend forgets the hidden field, real browser POSTs will 403 even though MockMvc `with(csrf())` tests pass.

### 18.2. Never Use `web.ignoring()` to Skip CSRF

`web.ignoring()` bypasses the security chain, stripping authentication, headers, and CSRF for that path. If an endpoint truly uses no browser auto-credentials (a signed webhook), design a narrowly scoped exception or separate chain rather than dropping HTTP protection globally just to make one public POST pass.

## 19. Distinguishing CSRF 403 from ADMIN Role 403

At `POST /admin/settings`, missing tokens and missing roles can both yield 403:

| Identity | Token | Expected | Layer to Check |
|---|---|---|---|
| ADMIN | Missing | 403 | CSRF |
| ADMIN | Valid | 204 | Controller |
| USER | Valid | 403 | Role authorization |
| USER | Missing | 403 | CSRF, does not prove role |
| Anonymous | Valid | 302 login | Authentication |

```java
@Test
void adminWithoutTokenIsDenied() throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("root").roles("ADMIN"))
            .param("theme", "dark"))
        .andExpect(status().isForbidden());
}

@Test
void userWithValidTokenStillCannotUpdateAdmin()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("alice").roles("USER"))
            .param("theme", "dark")
            .with(csrf()))
        .andExpect(status().isForbidden());
}

@Test
void adminWithValidTokenCanUpdateAdmin()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("root").roles("ADMIN"))
            .param("theme", "dark")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

If you only have a USER + missing token 403 test, `hasRole("ADMIN")` could be deleted and the test would still pass because CSRF rejects first. To test roles, provide valid CSRF. To test missing CSRF, provide a sufficiently privileged user.

### 19.1. HTTP Status Does Not Prove Owner/Tenant Permissions

Even when a user holds a valid role and valid CSRF, resource ownership checks remain necessary in services/repositories. Alice may still need to receive 403/404 when trying to modify Bob's order. Passing CSRF/HTTP authorization tests does not replace IDOR/BOLA tests.

## 20. Tokenless Form Login POST: Passwords May Not Even Be Checked

A login form normally processes POST `/login`. When CSRF is enabled in the browser chain, **the login POST also needs a token** under the default matcher.

```java
@Test
void loginWithoutCsrfIsDeniedBeforePasswordCheck()
        throws Exception {
    mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "correct-password"))
        .andExpect(status().isForbidden());
}
```

Seeing 403 here does not mean the password is wrong: CSRF can block before the authentication filter runs.

### 20.1. Testing a Wrong Password Requires Supplying a Valid Token

```java
@Test
void wrongPasswordWithCsrfReachesLoginFailure()
        throws Exception {
    mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "wrong-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrlPattern("**/login?error"));
}
```

Requires a test `UserDetailsService`/`PasswordEncoder` and the default form-login failure URL, or adjustment for a custom handler. Only with valid CSRF can you say the password was actually checked.

### 20.2. Successful Login Must Verify the Post-Login Session

```java
@Test
void loginWithCsrfCreatesAuthenticatedSession()
        throws Exception {
    MvcResult result = mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "correct-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) result.getRequest().getSession(false);
    assertNotNull(session);

    mvc.perform(get("/account").session(session))
        .andExpect(status().isOk());
}
```

A 302 redirect can be login success **or failure**. Check `Location`, the session, and subsequent access to a private resource. `@WithMockUser` does not prove password/login filters/session fixation work.

## 21. Logout POST Missing CSRF: Do Not Confuse with GET Logout

Spring Security Servlet form-login configs normally require POST `/logout` with CSRF when CSRF is enabled. Test:

```java
@Test
void logoutPostWithoutCsrfIsDenied() throws Exception {
    mvc.perform(post("/logout")
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden());
}
```

This tests filter behavior with a mock principal, **not** whether a real login session is preserved or destroyed. To test logout protection end-to-end, log in for real, keep the session, attempt a tokenless logout POST (must not log out), then send logout with a valid token and verify session invalidation.

### 21.1. Never Trigger Sensitive Logout via GET

If an app allows tokenless GET logout, an external page can force browsers to end sessions without user intent. Under Spring Security's default behavior with CSRF enabled, logout uses POST; never relax to GET logout just to avoid CSRF on links/forms.

### 21.2. Tokens Can Rotate After Login/Logout

Spring Security can use `CsrfAuthenticationStrategy`/`CsrfLogoutHandler` to clear the expected token after authentication/logout events. With lazy tokens, clients may need to GET a fresh token. A post-login POST missing a token returning 403 does not prove the user lost authentication.

## 22. HTML Forms: GET Issues Token, POST Must Submit Token

A server-rendered form should include the Spring-Security-supplied hidden CSRF field:

```html
<form action="/account/profile" method="post">
  <input name="displayName" value="Alice" />
  <input type="hidden" name="_csrf"
         value="SERVER_ISSUED_TOKEN" />
  <button type="submit">Save</button>
</form>
```

`SERVER_ISSUED_TOKEN` is a placeholder only; **never** copy this literal into a test as a valid token.

### 22.1. `csrf()` in MockMvc Can Hide Missing-Input Template Bugs

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice")
        .with(csrf()))
    .andExpect(status().isNoContent());
```

This test proves the CSRF filter admits valid test requests; it **does not** prove the GET form template contains the hidden `_csrf` field or that browsers submit it. UI tests must GET the rendered form, parse the actual token/cookie, and POST in the same session without `with(csrf())`.

### 22.2. Token Repository and Request Handler Determine Names/Values

The default parameter name is typically `_csrf`, though it comes from `CsrfToken.getParameterName()`. Under Spring Security 6, form tokens may be XOR-masked and differ from the raw expected token in the session/cookie. When testing real HTML flows, submit the value the server **exposes to the client**, not the raw repository value.

## 23. JSON/AJAX: Missing CSRF Header Is Also a Missing Submitted Token

An SPA sending JSON bodies may choose a CSRF header:

```http
POST /account/json-profile HTTP/1.1
Cookie: JSESSIONID=...
Content-Type: application/json
X-CSRF-TOKEN: <server-issued-token>

{"displayName":"Alice"}
```

When the browser uses session cookies and a CSRF-enabled chain, requests lacking a CSRF header/parameter must still be rejected. MockMvc test:

```java
@Test
void jsonPostWithoutCsrfHeaderIsDenied()
        throws Exception {
    mvc.perform(post("/account/json-profile")
            .with(user("alice").roles("USER"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Alice\"}"))
        .andExpect(status().isForbidden());
}
```

Requires `@PostMapping("/account/json-profile")` and a valid JSON handler fixture for the positive case.

### 23.1. Positive Header Counterpart

```java
@Test
void jsonPostWithCsrfHeaderCanProceed()
        throws Exception {
    mvc.perform(post("/account/json-profile")
            .with(user("alice").roles("USER"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"displayName\":\"Alice\"}")
            .with(csrf().asHeader()))
        .andExpect(status().isNoContent());
}
```

`with(csrf())` defaults to sending via parameter even with a JSON body; that test can pass yet **fail to prove** the real frontend sends a parameter. If the JSON client always uses headers, test with `csrf().asHeader()` and real token issuance/header names.

### 23.2. A JSON Property Named `_csrf` Is Not Automatically a Servlet Request Parameter

```json
{"displayName":"Alice","_csrf":"some-value"}
```

A JSON property in the body is not automatically read by default `CsrfFilter` as a `_csrf` request parameter. If an app has a custom `CsrfTokenRequestHandler`, verify the protocol explicitly; do not assume the controller's JSON parser feeds tokens to the security filter before the controller executes.

## 24. Multipart File Upload: Missing Token and Filter Order

Uploads via multipart POST are also unsafe requests:

```java
@Test
void multipartUploadWithoutCsrfIsDenied()
        throws Exception {
    MockMultipartFile image = new MockMultipartFile(
        "file", "avatar.png", "image/png",
        new byte[] {1, 2, 3});

    mvc.perform(multipart("/account/avatar")
            .file(image)
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden());
}
```

Positive counterpart with an appropriate upload endpoint/fixture:

```java
mvc.perform(multipart("/account/avatar")
        .file(image)
        .with(user("alice").roles("USER"))
        .with(csrf().asHeader()))
    .andExpect(status().isNoContent());
```

A multipart handler may sit outside Section 8's sample controller, so create `@PostMapping("/account/avatar")` accepting `MultipartFile` and returning 204 on success; do not expect positive cases to pass without creating the handler.

### 24.1. Why Do Uploads Need Real Servlet Tests?

When a CSRF token resides in a multipart body, the parser may need to run before `CsrfFilter` to extract the parameter, causing bytes/temp files to be processed **before the request is rejected**. Header CSRF can be simpler for uploads, subject to frontend/gateway/CORS constraints. MockMvc's multipart mock does not fully replicate parsers, temp files, limits, or Servlet filter ordering.

## 25. Lazy/Deferred CSRF Tokens: Expected Token Differs from Submitted Token

Spring Security can create/store CSRF tokens in a **deferred** manner: only when the application accesses `CsrfToken.getToken()` does the expected token materialize in the repository.

This leads to an important distinction:

- The server may not have created a token on a normal GET yet, and the GET still returns 200 because the CSRF matcher demands no submitted token.
- A GET rendering a form/`GET /csrf` can issue a token to the client for use in a POST.
- A POST arriving where the client **sends no submitted token** must still be rejected, even if no expected token existed beforehand and it was lazily generated.
- Session/cookie strategies can affect exception subtypes, token creation, and response cookie behavior; never rely on a single exception class name as proof.

### 25.1. `MissingCsrfTokenException` and `InvalidCsrfTokenException`

Spring Security defines exception types for missing/invalid token scenarios. Exact classification in the implementation can depend on **the token's state in the repository/deferred token** in addition to the submitted value. Therefore never claim every headerless `POST` always throws the exact same exception subtype across all versions/configs. For this module, the core contract is that **unsafe requests without valid tokens are rejected** and produce zero side effects.

### 25.2. Tokens Can Be Presented in XOR-Masked Form

`XorCsrfTokenRequestAttributeHandler` in Spring Security 6 can expose masked CSRF tokens to mitigate compression side channels like BREACH. The raw expected token in the repository can differ from the string sent by HTML forms; the request handler is responsible for decoding the submitted representation. Never compare the raw string directly and call a token "wrong" when the handler accepts valid masked values.

+### 25.3. Session Repository vs. Cookie Repository

With `HttpSessionCsrfTokenRepository`, the expected token is stored per `HttpSession`; browsers submit the token via form parameter or header, while the session cookie helps the server look up the expected token. If a POST carries only the session cookie without **submitting a token**, the request must still be rejected.

With `CookieCsrfTokenRepository`, the expected token is stored in a dedicated CSRF cookie (conventionally `XSRF-TOKEN`); frontends can submit the value via `X-XSRF-TOKEN`. The CSRF cookie is **not** the `JSESSIONID` login cookie. Even if the cookie holds the expected token, an unsafe request without the header/parameter must still be rejected.

For SPAs sending raw CSRF cookie tokens on Spring Security 6, ensure `CsrfTokenRequestHandler` resolves raw header tokens compatibly alongside XOR-masked form values. `with(csrf())` and `with(csrf().asHeader())` test filter behavior, **not** whether browsers properly emit, store, and send cookies/tokens. Add a GET token/cookie → POST with/without submitted header test to verify the real wire contract.

## 26. Fetching Real Tokens from the Server Then POSTing Without Test Helpers

An advanced test suite tests **token issuance + submission**, rather than only behavior where helpers supply tokens.

### 26.1. `GET /csrf` Fetching the Real Value and Parameter Name

The sample controller has:

```java
@GetMapping("/csrf")
Map<String, String> csrf(
        @RequestAttribute("_csrf") CsrfToken token) {
    return Map.of(
        "parameterName", token.getParameterName(),
        "headerName", token.getHeaderName(),
        "token", token.getToken());
}
```

This illustrative endpoint serves a same-origin frontend. Token-bearing responses need a safe cache policy—specifically never shared across sessions by CDNs/shared caches, and never readable by attacker origins via credentialed CORS.

### 26.2. GET → POST in the Same Session

```java
@Test
void issuedTokenCanBeSubmittedWithSameSession()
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
    String token =
        JsonPath.read(json, "$.token");

    mvc.perform(post("/account/profile")
            .session(session)
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .param(parameterName, token))
        .andExpect(status().isNoContent());
}
```

Typical imports:

```java
import com.jayway.jsonpath.JsonPath;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
```

This assumes `HttpSessionCsrfTokenRepository` and a flow retaining the expected token in `MockHttpSession`. If the app uses a cookie repo, preserve the corresponding cookie; if a custom request handler uses raw headers instead of masked parameters, adjust the submitted representation to match the real contract.

### 26.3. Same-Session POST Without Submitting the Token

Even after GETting a token, a subsequent request must still be rejected if the client omits the token:

```java
mvc.perform(post("/account/profile")
        .session(session)
        .with(user("alice").roles("USER"))
        .param("displayName", "Alice"))
    .andExpect(status().isForbidden());
```

This is a critical test: the server already created the expected token yet **the client forgot to submit it**. Having the cookie/session alone never replaces the submitted-token requirement on unsafe requests.

### 26.4. POSTing Session A's Token in Session B

With a session repository, fetch session A's token, then submit it in session B. It must be rejected per token repository binding. With a cookie repository, construct a wrong/missing cookie case rather than only swapping `MockHttpSession`.

### 26.5. `csrf()` Does Not Prove Forms/SPAs Fetch Tokens Properly

The helper attaches a valid submitted token to mock requests even if the GET form template omits the hidden field or the SPA fails to refresh cookies. A server-issued GET token → real POST in the same session/cookie is a separate test layer and should not be confused with CSRF filter unit/integration tests.
## 27. CORS Preflight OPTIONS Needs No CSRF Yet Needs a Proper CORS Policy

When a frontend at `https://client.example.com` sends a JSON POST with `X-CSRF-TOKEN` to `https://app.example.com`, the browser may send a preflight first:

```http
OPTIONS /account/profile HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Preflight only declares **intended method/header names**, carrying no actual POST CSRF token. The default CSRF matcher requires no token on OPTIONS. Still, the CORS filter/source must allow the declared Origin/method/headers.

### 27.1. Sample CORS Configuration with a Tight Allowlist

Add to security config:

```java
@Bean
CorsConfigurationSource browserCors() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(
        List.of("https://client.example.com"));
    config.setAllowedMethods(
        List.of("GET", "HEAD", "POST", "PUT",
                "PATCH", "DELETE", "OPTIONS"));
    config.setAllowedHeaders(
        List.of("Content-Type", "X-CSRF-TOKEN"));
    config.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/**", config);
    return source;
}
```

Add to the chain:

```java
http.cors(cors -> cors.configurationSource(browserCors()));
```

Suggested imports:

```java
import java.util.List;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
```

Credentialed CORS must never use `Access-Control-Allow-Origin: *`; use an explicit allowlist. Cookie `SameSite`, `Secure`, Domain/Path, and client `fetch(..., { credentials: "include" })` must still align. A CORS policy **neither creates CSRF tokens** nor logs users in.

### 27.2. Positive Tokenless Preflight

```java
@Test
void allowedCorsPreflightNeedsNoCsrfToken()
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

Condition: the browser chain has a CORS source enabled; do not run this on a config lacking CORS and expect 200 just because OPTIONS is safe. The POST controller is not invoked by preflight.

### 27.3. Negative Preflight for Untrusted Origin

```java
@Test
void untrustedOriginMustNotBeAllowed()
        throws Exception {
    mvc.perform(options("/account/profile")
            .header("Origin", "https://attacker.example")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "content-type,x-csrf-token"))
        .andExpect(status().isForbidden())
        .andExpect(header().doesNotExist(
            "Access-Control-Allow-Origin"));
}
```

Spring's CORS processor typically returns 403 for invalid preflights; gateways/custom policies may return another status. The invariant to check is that untrusted Origins **never** receive credentialed CORS allow-origin.

### 27.4. A 200 Preflight Does Not Make a Tokenless POST Valid

```java
@Test
void actualCorsPostStillNeedsCsrf()
        throws Exception {
    mvc.perform(post("/account/profile")
            .header("Origin", "https://client.example.com")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice"))
        .andExpect(status().isForbidden());

    mvc.perform(post("/account/profile")
            .header("Origin", "https://client.example.com")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice")
            .with(csrf().asHeader()))
        .andExpect(status().isNoContent());
}
```

`with(user())` only mocks an authenticated principal without simulating browser session cookies. To test credentialed CORS end-to-end, use a browser/HTTP client with a cookie jar that preserves sessions.

## 28. Customizing the CSRF Matcher: Protecting Safely per Threat Model

By default Spring Security requires CSRF on any method outside the safe allowlist. You can override via `requireCsrfProtectionMatcher` or exclude specific paths with `ignoringRequestMatchers`. However, a faulty matcher can open unprotected gaps.

### 28.1. Anti-Pattern: Checking Only POST

```java
// ILLUSTRATES AN INCOMPLETE CONFIG: never copy to production
// if PUT/PATCH/DELETE also mutate state.
http.csrf(csrf -> csrf.requireCsrfProtectionMatcher(
    request -> "POST".equals(request.getMethod())));
```

With that matcher, `PUT`/`PATCH`/`DELETE` need no tokens while the controller still mutates data. Section 16's test matrix catches this because negative tests for those methods suddenly return 204.

### 28.2. An Endpoint Exception Is Not Public by Default

For an external HMAC webhook that uses no browser auto-credentials, you can scope a chain/CSRF exception strictly by path and method, **after** verifying signature/timestamp/replay:

```java
// Use only if /webhooks/external is protected by
// an appropriate machine-to-machine authentication mechanism.
http.csrf(csrf -> csrf
    .ignoringRequestMatchers("/webhooks/external"));
```

This is a fragment, not a full production policy. Never widen the exception to `"/**"` or `"/api/**"` simply because endpoints return JSON. Tests must verify an unsigned webhook is rejected by the other auth layer while browser POSTs still require CSRF.

### 28.3. Test the Matcher *Actually in Use*, Not Just the Default Constant

If the app configures a custom CSRF matcher, unit tests against `CsrfFilter.DEFAULT_CSRF_MATCHER` still pass without proving the production matcher is right. Write HTTP integration tests on real URLs/methods, including methods outside the expected allowlist, near-prefix URLs, and matching security chains.

### 28.4. Never Require Tokens on GET to Compensate for Side-Effecting GETs

If `GET /transfer?amount=...` transfers money, that is an HTTP API design flaw. Do not fix it superficially by forcing tokens onto GET; switch to an appropriate unsafe method, enforce CSRF/authorization/ownership, and test that GET causes zero side effects.

## 29. Bearer-Only APIs Can Have a Separate CSRF Policy—Never Infer from "REST"

The CSRF threat model depends on whether browser credentials are auto-sent. An API accepting only client-attached `Authorization: Bearer ...` headers—and no auto-sent browser sessions/Basic credentials—may omit CSRF after evaluation.

### 29.1. Splitting Two SecurityFilterChains by Credential

```java
@Configuration
@EnableWebSecurity
class ApiAndBrowserSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/**")
            // Only when the API truly uses no auto-sent browser credentials.
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session
                .sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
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
    SecurityFilterChain browser(HttpSecurity http)
            throws Exception {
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

Requires Spring Security OAuth2 Resource Server/JWT dependencies and a `JwtDecoder`; do not treat this snippet as a runnable fixture without matching controllers/API beans.

### 29.2. A Bearer API POST Without CSRF Token Can Still Be Valid

```java
mvc.perform(post("/api/orders")
        .with(jwt()
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders.write")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"book\"}"))
    .andExpect(status().isCreated());
```

In an API chain intentionally designed without CSRF, omitting `with(csrf())` on POST is **per policy**, not a vulnerability. Yet JWT authentication/authorization and business ownership remain mandatory.

`with(jwt())` creates a mock JWT principal without verifying signature/expiry/issuer/audience; send raw Bearer headers and a real decoder to test credentials.

### 29.3. API Negative Controls Differ from CSRF

```java
mvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"book\"}"))
    .andExpect(status().isUnauthorized());

mvc.perform(post("/api/orders")
        .with(jwt().authorities(
            new SimpleGrantedAuthority(
                "SCOPE_orders.read")))
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"book\"}"))
    .andExpect(status().isForbidden());
```

If a tokenless API POST returns CSRF 403 when you expected 401 Bearer, check chain selection. The request may have fallen into the browser fallback. Never disable browser CSRF to "fix" a wrong API matcher.

### 29.4. JSON/REST Does Not Equal CSRF-Exempt

If a JSON endpoint accepts session cookies, HTTP Basic, or browser auto-sent credentials, it still carries CSRF risk. Never use `/api/**` naming to blindly disable CSRF without checking every real authentication path.

## 30. Headers, CSP, HSTS, Firewall: Added Safety, Never a CSRF Substitute

HTTP protection layers have distinct scopes:

| Layer | Value | Does Not Replace |
|---|---|---|
| CSRF | Blocks unsafe requests missing/invalid tokens | Authentication/authorization |
| CORS | Governs cross-origin browser access | CSRF, owner checks |
| CSP | Restricts script/style/frame sources for HTML documents | Token requirements |
| `X-Content-Type-Options` | Reduces MIME sniffing | Roles/CSRF |
| HSTS | Directs browsers to always use HTTPS for the host per policy | Token/session matching |
| HTTP firewall | Rejects malformed path/method requests | CSRF business protection |
| Cookie flags | Restricts browser cookie behavior | Evaluating CSRF across topologies |

### 30.1. A 403 CSRF Response Can Still Carry Security Headers

```java
@Test
void csrfDenialMayStillHaveConfiguredCsp()
        throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .param("displayName", "Alice"))
        .andExpect(status().isForbidden())
        .andExpect(header().exists(
            "Content-Security-Policy"));
}
```

The fixture's browser chain configures CSP. Still, responses produced by the firewall/gateway before the header writer may lack CSP; do not assume every 403 always carries security headers.

### 30.2. HSTS with `secure(true)` Does Not Test Production HTTPS

```java
mvc.perform(get("/login").secure(true))
    .andExpect(header().exists(
        "Strict-Transport-Security"));
```

`secure(true)` simulates the secure request attribute in MockMvc; it does not test TLS termination, reverse proxy forwarded schemes, browser HSTS caching, or final CDN/gateway headers. When behind a reverse proxy, test via public HTTPS ingress.

### 30.3. The HTTP Firewall Can Block Requests Before CSRF

HTTP method TRACE, unusual encoded URLs, semicolons/double slashes, and path normalization can be rejected by the firewall/container before `CsrfFilter`. When testing missing tokens, use normal URLs and valid methods to avoid conflating with HTTP firewall rejections.

## 31. Consolidated Regression Test Class for Basic Contracts

Below is a class focusing on missing tokens, safe methods, and authorization. It assumes Section 7's browser config, Section 8's controller/recorder fixtures, and proper security filter integration.

```java
@SpringBootTest
@AutoConfigureMockMvc
class CsrfMissingAndSafeMethodsTest {

    @Autowired
    MockMvc mvc;

    @Test
    void privateGetWithUserDoesNotNeedCsrf()
            throws Exception {
        mvc.perform(get("/account")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk());
    }

    @Test
    void anonymousPrivateGetStillRedirects()
            throws Exception {
        mvc.perform(get("/account"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void privateHeadWithUserDoesNotNeedCsrf()
            throws Exception {
        mvc.perform(head("/account")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk());
    }

    @Test
    void ordinaryOptionsDoesNotNeedCsrf()
            throws Exception {
        mvc.perform(options("/public/methods"))
            .andExpect(status().isNoContent());
    }

    @Test
    void postMissingTokenIsForbidden() throws Exception {
        mvc.perform(post("/account/profile")
                .param("displayName", "Alice")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void postValidTokenReachesHandler() throws Exception {
        mvc.perform(post("/account/profile")
                .param("displayName", "Alice")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void putMissingTokenIsForbidden() throws Exception {
        mvc.perform(put("/account/profile")
                .param("displayName", "Alice")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void patchMissingTokenIsForbidden() throws Exception {
        mvc.perform(patch("/account/profile")
                .param("displayName", "Alice")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void deleteMissingTokenIsForbidden() throws Exception {
        mvc.perform(delete("/account/profile")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousPublicPostStillNeedsCsrf()
            throws Exception {
        mvc.perform(post("/public/feedback")
                .param("message", "Hi"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/public/feedback")
                .param("message", "Hi")
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void userWithValidCsrfCannotWriteAdmin()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .param("theme", "dark")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminMissingCsrfCannotWriteAdmin()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .param("theme", "dark")
                .with(user("root").roles("ADMIN")))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminWithCsrfCanWriteAdmin()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .param("theme", "dark")
                .with(user("root").roles("ADMIN"))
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

### 31.1. Conditions for the Test Suite to Run Properly

- Browser `SecurityFilterChain` and matching controller/recorder beans load; MockMvc includes security filters.
- GET/HEAD `/account` return 200; public OPTIONS returns 204.
- POST/PUT/PATCH/DELETE controllers return 204 with valid input when authenticated and CSRF passes.
- `/admin/settings` requires ADMIN and is not permitted globally by another chain.
- Do not use `@AutoConfigureMockMvc(addFilters=false)` or a security-less standalone builder.
- For CORS preflight, add Section 27's tests **only when** a CORS policy is enabled.
- All database/mock fixtures are independent with no leftover interactions from earlier tests.

### 31.2. Adding Side-Effect Assertions

If `MutationRecorder` is a genuinely injected Mockito mock bean:

```java
mvc.perform(post("/account/profile")
        .param("displayName", "Alice")
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());

verify(recorder, never()).profileCreated(anyString());
```

In the positive case with `with(csrf())`, verify `profileCreated("Alice")` was called once. Reset mock history between tests. If the mock is not injected into the controller, a passing negative `never()` proves nothing.

### 31.3. Regression Mutation

In an isolated test branch, disable CSRF on the browser chain: missing-token negative tests must fail as the controller returns 204. Change `hasRole("ADMIN")` to `permitAll()`: the USER + valid CSRF test must fail. A mutation that **causes no test to fail** signals a coverage gap, not proof the protection is unnecessary. Restore policies after experimenting; never ship weak configs to production.

## 32. Troubleshooting When "Missing Token Does Not Return 403"

| Symptom | Hypothesis | Check |
|---|---|---|
| Tokenless POST returns 204 | CSRF disabled, filter absent, matcher exempted, or wrong chain | Filter setup + selected chain + canaries |
| Tokenless POST returns 302 login | Anonymous entry point ran, CSRF not applied or custom filter order | Keep authenticated principal and retest |
| Tokenless POST returns 401 Bearer | Request hit API Resource Server chain | `securityMatcher`, JWT auth, CSRF policy |
| Tokenless POST returns 403 yet valid token also 403 | Role/custom CSRF handler, service denial | USER/ADMIN controls and positive handler |
| Tokenless GET returns 302 | Missing authentication, not CSRF | `with(user())` on GET |
| Tokenless HEAD returns 401 | API authentication policy | Supply credentials, do not add `csrf()` |
| Tokenless OPTIONS returns 403 | CORS Origin/method/header disallowed or authorization | Distinguish ordinary OPTIONS vs. preflight |
| Tokenless TRACE throws `RequestRejectedException` | `StrictHttpFirewall` blocks method | Matcher unit test; never relax firewall |
| Tokenless PUT/PATCH returns 204 | Custom CSRF matcher checks only POST | Test all unsafe methods |
| Tokenless public `permitAll` POST returns 403 | CSRF protection still runs | Public POST + valid token counterpart |
| CORS preflight 200 yet actual POST 403 | POST missing CSRF/auth/role | Separate actual request tests |
| Server GET issues token yet unsubmitted POST still 403 | Expected behavior when submitted token is missing | GET issuance then POST valid counterpart |
| Browser form always 403 even though MockMvc `csrf()` passes | Template omits hidden token or stale session/token | GET form → POST same session |
| SPA header token returns 403 | Wrong header name, raw/XOR handler/cookie missing | GET cookie → POST header wire contract |
| Login with right password yet missing CSRF returns 403 | CSRF blocks before login filter | POST login + valid CSRF |
| Status 400/404 after adding CSRF | MVC parser/controller route/validation | Fix handler/payload, do not relax security |
| CSP/HSTS headers missing on edge response | Different header writer/proxy/TLS scheme | Browser/HTTPS ingress test |

### 32.1. Never Rely Solely on HTTP Status

CSRF, authorization, CORS, firewalls, and business handlers can all return 403. To prove CSRF specifically, test **missing/valid pairs** with identical method/path/principal/payload; inspect selected chain, token repository, controlled logs, and service side effects.

### 32.2. Controlled Debug Loggers

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.access=DEBUG
logging.level.org.springframework.security.web.authentication=DEBUG
```

Never leave TRACE enabled long-term in production. Never log raw CSRF tokens, `JSESSIONID`, `XSRF-TOKEN`, Bearer headers, passwords, or sensitive data. Log correlation ID, method/path, selected chain, token-present boolean, status, and response owner.

### 32.3. Seven-Step Procedure

1. **Filter registration:** Does `@AutoConfigureMockMvc` add Spring Security filters? Was `addFilters=false` accidentally used?
2. **Chain selection:** Does the request enter the CSRF-enabled browser chain or stateless JWT API?
3. **Method/matcher:** Is this truly an unsafe request under the active matcher?
4. **Submitted token:** Is the request missing a header/parameter or submitting a bad token? Is a shared helper unexpectedly attaching CSRF?
5. **Expected token:** Are session/cookie repository, lazy-issued tokens, XOR representations, and rotation aligned?
6. **Authentication/authorization/handler:** Does the user have rights, does the controller exist, is the payload valid, and are side effects zero when blocked?
7. **Network/browser:** If MockMvc passes while UI fails, inspect Origin/preflight, cookie flags, proxies, raw requests, and final HTTPS responses.

## 33. MockMvc Limitations and Testing Outside Servlet Mocks

MockMvc simulates Servlet requests/responses and invokes configured Spring MVC/Security filters, yet runs no real HTTP listener/container/proxy/browser.

### 33.1. What MockMvc Tests Well

- CSRF filter rejecting unsafe requests missing/invalid tokens and accepting valid tokens.
- Default CSRF matcher safe-method classification at unit level.
- Authentication/authorization applied separately on safe vs. unsafe URLs.
- Backend CORS behavior when Spring CORS config actually loads.
- Session/CSRF token issuance flows at `MockHttpSession`/mock cookie level.
- HTTP headers written by Spring Security on the test chain's responses.
- Controller/service side effects with test beans.

### 33.2. What Requires HTTP Server/Ingress/Browser

- Servlet filter registrations for `DispatcherType.REQUEST/ERROR/FORWARD/ASYNC`.
- HTTP parsers, encoded paths, repeated slashes, firewall/WAF normalization.
- TLS termination, HSTS, reverse proxy forwarded headers.
- Browser `SameSite`/`Secure`/`HttpOnly` cookie rules and cross-origin credentials.
- CSP enforcement, XSS risks, and tokens leaked via HTML/JS.
- Login/logout session fixation, distributed session storage.
- Actual multipart parsing, resource limits, and temp file creation.
- CDN/gateway header rewrites, caching of CSRF token responses.
- Real browser preflight/actual POST CORS and token refresh.

### 33.3. Real Servlet Integration Skeleton

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CsrfRealHttpIntegrationTest {
    // HTTP client storing cookies/sessions:
    // GET form/CSRF endpoint -> fetch token.
    // GET private with cookie: auth rule.
    // Tokenless POST with valid session -> reject.
    // Valid-token POST in same session -> process.
}
```

Embedded Servlet server tests cannot verify ingress/CDN if a gateway sits in front. For edge behaviors, use staging ingress and appropriate browser automation.

### 33.4. Contrasting with WebFlux

WebFlux uses `SecurityWebFilterChain`, `ServerHttpSecurity`, `CsrfWebFilter`, `ServerCsrfTokenRepository`, and `WebTestClient`. Safe/unsafe and missing-token principles still apply, yet **never** use `MockMvc` or Servlet `CsrfFilter.DEFAULT_CSRF_MATCHER` in place of reactive integration tests. For Reactive, use the corresponding test helpers/packages to verify `mockUser()` and CSRF tokens on reactive exchanges.
## 34. Practice Exercises

### Exercise A — Tokenless POST

Create `POST /account/profile` with an authenticated user and valid payload, **without** `csrf()`. Verify 403 and that `recorder` is not called. Send a second request differing only by `with(csrf())`, verify 204, and assert `recorder` is called once.

### Exercise B — Distinguishing Missing Token from Invalid Token

Write three tests—`missingCsrf`, `invalidCsrf`, and `validCsrf`—on the same route/payload/identity. Prove both missing and invalid are rejected while valid proceeds. Explain why `csrf().useInvalidToken()` is not a missing-token test.

### Exercise C — Unit-Testing the Default CSRF Matcher

Use `CsrfFilter.DEFAULT_CSRF_MATCHER.matches(...)` and `MockHttpServletRequest` for GET, HEAD, OPTIONS, TRACE, POST, PUT, PATCH, and DELETE. Assert safe=false and unsafe=true. Do not infer matcher behavior from TRACE's HTTP status.

### Exercise D — Tokenless Private GET

Send `GET /account` anonymously and authenticated, both without a CSRF token. Observe the form-login redirect for anonymous and 200 for the logged-in user. Explain how CSRF differs from authentication.

### Exercise E — Tokenless Private HEAD

Test HEAD on an authenticated GET mapping without CSRF. Add anonymous HEAD and confirm authentication is still required. Check a service spy to ensure GET/HEAD cause zero mutations.

### Exercise F — Ordinary OPTIONS and CORS Preflight

Create a public explicit OPTIONS handler requiring no token. Then enable a CORS allowlist, verifying OPTIONS with valid Origin/method/headers succeeds while unknown Origins are rejected. Verify a tokenless actual POST is still rejected even after preflight 200.

### Exercise G — TRACE and StrictHttpFirewall

Prove the default matcher skips TRACE via unit test, while full HTTP/Spring Security can block TRACE at the firewall. Never enable TRACE just to force 200. Write a short paragraph distinguishing the two layers.

### Exercise H — PUT, PATCH, DELETE

For profile-mutating endpoints, write missing-CSRF negative tests for each method and positive counterparts with `with(csrf())`. If a custom matcher protects only POST, which tests catch the regression?

### Exercise I — Public `permitAll()` Feedback

Set public `POST /public/feedback` to `permitAll()`. Test tokenless anonymous POST returns 403 and valid-token anonymous POST returns 204. Why does public authorization not disable `CsrfFilter`?

### Exercise J — ADMIN Role

Create three tests: ADMIN + missing CSRF → 403; USER + valid CSRF → 403 role; ADMIN + valid CSRF → 204. For each case, identify the rejecting layer and side effects.

### Exercise K — Form Login/Logout

Send a tokenless `POST /login` with valid username/password and observe 403. Send login with a valid token and wrong password to verify auth failure; login with right password and token to create a session. Verify tokenless logout does not terminate the session against policy; valid-CSRF logout revokes access.

### Exercise L — Real HTML Form

GET the form page, read the server-rendered hidden token and session cookie, and POST that value without `with(csrf())`. Remove the hidden field in a test branch to prove the real form breaks even though MockMvc helper tests pass.

### Exercise M — Session Expected Token vs. Submitted Token

Call `GET /csrf` to create a token in session A. POST in session A omitting the submitted token must return 403; submitting the real token returns 204. Submitting session A's token in session B must be rejected under a session repository.

### Exercise N — SPA JSON and Header

Write a JSON POST missing CSRF header → 403 and with `csrf().asHeader()` → 204. Also test an invalid header. Verify the real frontend sends the header name matching the repository and never assumes JSON `_csrf` properties are read by the filter.

### Exercise O — Multipart Upload

Use `MockMultipartFile` to test tokenless upload rejection; valid CSRF + valid handler succeeds. Test on a real HTTP server to inspect multipart parser/filter order and ensure no file is written when rejected.

### Exercise P — Bearer-Only API

Configure a stateless JWT-only API chain and a CSRF-enabled browser chain. A write-scope JWT POST without CSRF token proceeds on the API, while a tokenless browser session POST returns 403. Explain the threat-model criteria without inferring from the name REST.

### Exercise Q — Pinpointing the Source of 403

Trigger distinct 403s from CSRF, roles, CORS, and business authorization. For each scenario, use positive counterparts and inspect service calls to isolate the cause; never rely on status alone.

### Exercise R — Experimental Mutation

In a **test-only** branch, turn off browser CSRF and observe missing-token tests fail as the controller executes. Try relaxing `hasRole("ADMIN")` to confirm negative role tests detect it. Restore protections after the exercise; never push broken config to production.

### Exercise S — Proxy/Browser Checks

Run preflight and actual POST through staging ingress. Use DevTools to inspect cookies/sessions, Origin, CSRF headers, response headers, redirects, and HTTPS scheme; compare against MockMvc. Never log or share real tokens or user credentials.

## 35. Self-Check Questions

**1. What is meant by a request missing a CSRF token?**  
The client omits sending a submitted token via parameter/header on a CSRF-protected request, even if the server already holds an expected token.

**2. Which methods does the default CSRF matcher consider safe?**  
GET, HEAD, OPTIONS, and TRACE.

**3. Which methods normally require CSRF?**  
POST, PUT, PATCH, DELETE, and methods outside the default safe allowlist when entering a CSRF-enabled chain.

**4. Does a tokenless GET returning 200 mean CSRF is disabled?**  
No. Normal GETs are not required to carry tokens by the default CSRF matcher.

**5. Is it normal for an anonymous private GET to return 302 login even without needing CSRF?**  
Yes. Authentication/authorization are independent of CSRF.

**6. Is HEAD exempt from authorization because it has no body?**  
No. HEAD still accesses resource metadata and must obey access policies.

**7. Must OPTIONS preflight send a CSRF token value?**  
Normally no. Preflight only declares Origin, requested method, and requested header names.

**8. Does an OPTIONS returning CORS 403 prove CSRF blocked it?**  
No. The default CSRF matcher requires no token on OPTIONS; the CORS processor can reject origins/methods/headers.

**9. Why is TRACE in the safe allowlist yet full HTTP requests may reject it?**  
Because `StrictHttpFirewall`/containers/proxies can forbid TRACE before the CSRF filter runs.

**10. Is a `@WithMockUser` POST without `csrf()` returning 403 abnormal?**  
No. Mocking an authenticated principal does not submit a CSRF token.

**11. Why do we need the pair of POST missing 403 and valid 204 tests?**  
To rule out other causes of 403 and prove the handler runs when a valid token is present.

**12. Is `csrf().useInvalidToken()` a way to create a missing-token request?**  
No. It submits an **invalid** token; the missing case must submit no token.

**13. Can a public `permitAll()` POST still return 403 without a token?**  
Yes. Public authorization does not remove the CSRF filter.

**14. What is the risk if a custom CSRF matcher checks only POST?**  
PUT/PATCH/DELETE can mutate data without tokens in a browser-session app.

**15. Should DELETE be turned into GET to avoid CSRF?**  
No. That violates safe method semantics and creates cross-site triggering risks.

**16. Does USER missing CSRF on an ADMIN route returning 403 prove the ADMIN role is enforced?**  
No. CSRF can reject first. Supply USER + valid CSRF to test the role rule.

**17. Does login with the right password and missing CSRF returning 403 prove the password was wrong?**  
No. The login filter may not have been reached yet.

**18. If an expected token exists in the session, will a POST omitting a submitted token succeed?**  
No, if the request requires CSRF; the client must validly submit the token.

**19. Can a GET form issue a token even though GET needs no submitted token?**  
Yes. Issuing a token for a subsequent POST differs from validating a submitted token on GET.

**20. Why does a passing `with(csrf())` test not prove an HTML template is right?**  
The helper attaches a token to the mock POST even if the form lacks the hidden field.

**21. Can `XorCsrfTokenRequestAttributeHandler` cause the form token to differ from the raw repository token?**  
Yes. The handler decodes valid masked representations upon submission.

**22. When can a JSON API omit CSRF?**  
When the threat/credential model shows the API truly accepts only client-attached Bearer headers and no browser auto-credentials.

**23. Is `@AutoConfigureMockMvc(addFilters=false)` suitable for CSRF integration tests?**  
No. It omits Servlet filters from MockMvc auto-registration.

**24. If a tokenless POST still returns 204, what should you check first?**  
Filter registration, selected chain, disabled CSRF/ignoring matcher, method/path, and test fixture.

**25. Does having CSP/HSTS mean CSRF is properly tested?**  
No. Those are separate protection layers.

**26. Does `MockMvc` test `SameSite` cookies and TLS termination identically to real browsers?**  
Not completely. Real HTTP/browser/ingress integration is needed for those behaviors.

**27. Why verify the service causes zero side effects when tokens are missing?**  
To prove the request was stopped before mutation, avoiding trusting a 403 returned by a handler after mutating data.

**28. Does WebFlux use `MockMvc` or Servlet `CsrfFilter`?**  
No. It uses `WebTestClient`, `CsrfWebFilter`, and corresponding reactive security components.

## 36. Architectural Takeaways

- **Testing CSRF starts with which methods require tokens**: GET/HEAD/OPTIONS/TRACE are treated as safe by the default CSRF matcher; POST/PUT/PATCH/DELETE typically require tokens.
- **Safe in the CSRF matcher does not mean public.** Authentication, authorization, CORS, headers, and the HTTP firewall can still block.
- **TRACE is a nuance to explain carefully**: treated as safe by the matcher yet usually rejected by `StrictHttpFirewall`/containers/proxies. Never enable TRACE just to make tests "green".
- **POSTs missing submitted tokens must be rejected on CSRF-enabled browser chains.** Test the same request with valid `csrf()` as a positive control.
- **Missing differs from invalid.** Omitting tokens and calling `csrf().useInvalidToken()` are two distinct test cases, even when both return 403.
- **`@WithMockUser`/`user()` does not supply CSRF tokens.** When testing CSRF, use a sufficiently privileged principal; when testing authentication/roles, supply valid CSRF so filters do not mask results.
- **`permitAll()` does not disable CSRF**; public POSTs still require tokens if the matcher applies. Public GETs submit no tokens yet can issue tokens for form POSTs.
- **Never perform mutations in GET/HEAD/OPTIONS/TRACE.** CSRF exemption relies on HTTP safe-method semantics and cannot rescue poorly designed APIs.
- **CORS preflight OPTIONS needs no CSRF value**, yet the actual POST from an allowlisted origin still requires authentication, CSRF, and business permissions.
- **Session/cookie expected tokens do not replace submitted tokens.** GETting a token followed by a tokenless POST must still be blocked; end-to-end issuance tests must preserve the right session/cookie.
- **Bearer-only APIs can exempt CSRF under their own threat model**, never inferred from names like REST/JSON; browser-session endpoints still need proper protection.
- **MockMvc must genuinely integrate the Servlet `SecurityFilterChain`**; negative/positive pairs and zero-side-effect assertions carry far more weight than a bare 403 status.
- **Add real HTTP/browser tests when needed** for TLS, `SameSite`, CORS credentials, proxies, multipart parsers, and Servlet dispatcher registrations.
