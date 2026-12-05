# Distinguishing Identity Mocking from Providing a CSRF Token

> **Chapter:** Servlet Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. Learners practice Servlet/Reactive configuration, web attack testing, and diagnosing conflicts between defense layers.  
> **Focus:** In `MockMvc`, `@WithMockUser`, `user()`, or `jwt()` creates a **mock authenticated identity**; `csrf()` generates and submits an **anti-CSRF token for the test request**. These two helpers answer different questions. Having a user does not mean having a CSRF token, and having a CSRF token does not mean the sender is logged in.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain that authentication, authorization, and CSRF protection are independent checks, even though rejection from any of them can return 403.
2. Understand the roles of `@WithMockUser`, `@WithUserDetails`, `with(user())`, `with(authentication(...))`, `with(jwt())`, and `with(csrf())` in `spring-security-test`.
3. Predict the status of the same browser POST when varying the principal (anonymous/USER/ADMIN) and the CSRF token (missing/valid/invalid).
4. Know why an authenticated request missing CSRF usually returns 403, whereas an anonymous request with valid CSRF still requires authentication.
5. Write MockMvc tests using `csrf()`, `csrf().asHeader()`, and `csrf().useInvalidToken()` in the right context.
6. Prove that `permitAll()` does not automatically disable CSRF, and a public GET does not replace testing a state-changing POST.
7. Distinguish testing CSRF tokens via test helpers from testing the real lifecycle of issuing, storing, and receiving tokens from the server, session, cookie, or SPA.
8. Isolate CSRF failures from role/scope failures by keeping other preconditions valid and verifying the controller/service does not run when blocked.
9. Test form login/logout using CSRF in a browser session while understanding `@WithMockUser`'s limits regarding password/login flows.
10. Analyze when a Bearer-only API can disable CSRF, and why cookie authentication, CORS, `SameSite`, or `with(jwt())` do not by themselves settle the entire threat model.
11. Diagnose 302/401/403/404 errors caused by chain matchers, filter setup, token repositories, token handlers, or controllers.
12. Recognize differences between Servlet `MockMvc` and Reactive `WebTestClient` so the two test APIs are never mixed.

## 2. Each Defense Layer's Question

A browser sends:

```http
POST /account/profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=...
Content-Type: application/x-www-form-urlencoded

displayName=Alice
```

There are at least three security questions:

| Layer | Question | Deciding Data |
|---|---|---|
| **Authentication** | Who is the valid principal on this request? | Valid session/cookie or credential verified by authentication filter/context |
| **CSRF protection** | Does an unsafe request using browser auto-credentials carry a valid anti-forgery token? | Token sent via parameter/header, compared against the token stored/issued by `CsrfTokenRepository` and request handler |
| **Authorization** | Does that principal have permission to modify this profile/access this resource? | Roles/authorities/resource permissions and business rules |

**A CSRF token does not authenticate identity.** It is a defense against forged requests under a threat model with browser auto-sent credentials; it does not grant ADMIN privileges. **Authentication does not prove the account owner intentionally initiated the request.** A logged-in browser can be tricked by another page into submitting a cross-site POST if the application lacks proper CSRF protection.

### 2.1. Why Is a Session Cookie Alone Still Dangerous?

A malicious page can cause a user's browser to submit a form to another origin. The browser may attach cookies automatically depending on `SameSite`, cookie scope, and browser conditions. The attacker does not necessarily need to read the HTTP response; merely causing a state change is enough.

A CSRF token is bound to the server session/context and required on unsafe requests to prove the sender holds a valid token that an attacker cannot easily guess or read from another origin.

CORS alone does not replace CSRF: a simple form POST can be sent by a browser without triggering a preflight. `SameSite` cookies mitigate some scenarios, but do not replace application-, subdomain-, and browser-specific CSRF evaluation.

### 2.2. Layers Can Reject at Different Stages

```mermaid
flowchart TD
    A["MockMvc POST /account/profile"] --> B["Spring Security Servlet filters"]
    B --> C{"CSRF filter: does unsafe request have valid token?"}
    C -- "No" --> D["403 Missing/Invalid CSRF (may precede authorization)"]
    C -- "Yes" --> E{"Is there an authenticated principal?"}
    E -- "No" --> F["Entry point: login 302 or API 401"]
    E -- "Yes" --> G{"Role / authority / business permission?"}
    G -- "No" --> H["403 or business-level denial"]
    G -- "Yes" --> I["Controller / service executes"]
```

This diagram is a conceptual model for a browser chain with CSRF enabled; actual filter order/handlers and error handling can change final status details. In particular, `CsrfFilter` can block before `AuthorizationFilter`, so receiving 403 is **not** enough to prove a role rule works.

## 3. Two Independent Axes in Spring Security Test

Keep this combination in mind:

```text
           Authentication (who?)
  anonymous          authenticated USER        authenticated ADMIN
       \                     |                         /
        \                    |                        /
         +-------------------+-----------------------+
                             |
                 CSRF token (valid proof?)
                 missing / invalid / valid
                             |
                Authorization + controller
```

In MockMvc:

- `@WithMockUser(username = "alice", roles = "USER")` or `.with(user("alice").roles("USER"))` configures **Authentication/SecurityContext**.
- `.with(csrf())` configures the **CSRF token attached to the request** via test support.
- `.with(csrf().asHeader())` sends the token in a header instead of a request parameter.
- `.with(csrf().useInvalidToken())` simulates an invalid token.
- Omit `csrf()` when testing a request **missing a token**; if a shared helper already added a token, the test no longer tests missing CSRF.

A request can carry both a principal and a token:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isNoContent());
```

However, the two helpers never "merge" into one mechanism; dropping either one tests a different failure path.

## 4. Tool Table: Which Helper Supplies What?

| Spring Security Test API | What It Supplies | What It **Does Not** Supply/Test |
|---|---|---|
| `@WithMockUser` | Mock Authentication in the test's SecurityContext | CSRF token; password verification; login form |
| `@WithAnonymousUser` | Anonymous SecurityContext for the test | CSRF token |
| `@WithUserDetails` | Authentication from configured `UserDetailsService` | POST login/password check; CSRF token |
| `with(user("alice"))` | User-style mock Authentication for one request | CSRF token, real session login flow |
| `with(authentication(auth))` | Custom Authentication object | CSRF token; whether `AuthenticationProvider` actually creates it |
| `with(jwt())` | Mock `JwtAuthenticationToken` and authorities/claims | CSRF token; JWT signature, issuer, expiry, audience |
| `with(httpBasic("alice","pw"))` | `Authorization: Basic` header for auth filter if enabled | Does not auto-login; does not add CSRF token |
| `with(csrf())` | Request CSRF token matching test repository/handler | Authentication, role, JWT, ownership |
| `with(csrf().asHeader())` | Test token via header | Authentication; whether browser actually reads/sends token |
| `with(csrf().useInvalidToken())` | Invalid CSRF token | Authentication; does not replace missing-token test |
| `with(anonymous())` | Anonymous principal for current request | CSRF token |

If a test named `authenticatedUserCanPost` uses `@WithMockUser` without `csrf()`, and the POST returns 403, **that may be the expected behavior** of the browser chain — not Spring Security "forgetting the user".

### 4.1. `roles` and `authorities` Are Not Equivalent

`@WithMockUser(roles = "ADMIN")` and `user("alice").roles("ADMIN")` generate `ROLE_ADMIN` by convention. In a Resource Server, scope `orders.read` is typically mapped to `SCOPE_orders.read`. Testing role ADMIN does not automatically grant read scope.

When you want a principal without an authority mismatch, declare exact authorities:

```java
.with(user("alice").authorities(
    new SimpleGrantedAuthority("SCOPE_orders.read")))
```

This is still a user-style mock Authentication; a controller expecting `@AuthenticationPrincipal Jwt` requires a mock JWT via `jwt()`.

## 5. Set Up MockMvc Properly Before Discussing CSRF

Even with `with(csrf())`, if MockMvc **is not running Spring Security Servlet filters**, that token does not prove `CsrfFilter` was invoked.

A typical Spring Boot test configuration:

```java
@SpringBootTest
@AutoConfigureMockMvc
class CsrfVsIdentityTest {

    @Autowired
    MockMvc mvc;

    @Test
    void testExample() throws Exception {
        mvc.perform(get("/account")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk());
    }
}
```

Gradle Kotlin DSL dependencies:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Standalone Maven dependency for Spring Security Test when using Spring Boot dependency management:

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Do not pin a mismatched version of `spring-security-test` relative to the Spring Security runtime. Spring Boot starters/test annotations may change packages or configuration styles in newer versions; examples follow common Spring Security 6+/Spring Boot 3+ conventions.

### 5.1. Manually Building MockMvc Must Call `springSecurity()`

```java
@SpringBootTest
class ManualSecurityMockMvcTest {

    @Autowired
    WebApplicationContext context;

    MockMvc mvc;

    @BeforeEach
    void setUp() {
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
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;
import static org.springframework.security.test.web.servlet.setup.SecurityMockMvcConfigurers.springSecurity;
```

### 5.2. Two Sources of False-Positive Tests

- `@AutoConfigureMockMvc(addFilters = false)`: Boot omits Servlet filters from the context when configuring MockMvc. POSTs with or without `csrf()` can both reach the controller because `CsrfFilter` never runs.
- `MockMvcBuilders.standaloneSetup(controller).build()`: tests only the MVC handler without automatically attaching Spring Security. Even `@WithMockUser` does not prove the HTTP security chain.

If you want a **controller-only unit test**, both approaches can be used intentionally; never report them as CSRF integration tests. To prove CSRF blocks requests, keep filters enabled and write negative + positive tests against the same fixture.

## 6. Sample Servlet Application to Distinguish Identity and Token

Let us build a browser MVC application using form login/session with these requirements:

| Endpoint | HTTP Authorization | CSRF on Unsafe Requests |
|---|---|---|
| `GET /account` | Authenticated | Not required for GET |
| `POST /account/profile` | Authenticated | Required |
| `POST /public/feedback` | `permitAll()` | **Still required** |
| `POST /admin/settings` | Role ADMIN | Required |
| `GET /csrf` | Public; returns test token for same-origin UI | GET does not need a token to call, yet creates/issues one |
| `GET /login` | Public | GET does not need a token |
| `POST /login` | Login processing | Normally requires a token by default if CSRF is enabled |
| `POST /logout` | Logout | Normally requires a token by default if CSRF is enabled |

### 6.1. Security Configuration for the Browser Fixture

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
                .requestMatchers(HttpMethod.POST,
                    "/public/feedback").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp ->
                    csp.policyDirectives(
                        "default-src 'self'; object-src 'none'; " +
                        "base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }
}
```

Key points to note:

- `csrf(Customizer.withDefaults())` protects unsafe methods via the default CSRF matcher; no `permitAll()` rule disables token verification.
- `formLogin()` and `session` handle authentication; the CSRF token is a separate layer.
- `/admin/**` requires role ADMIN after CSRF passes.
- Never use `csrf().disable()` to fix an authenticated POST test that is missing a token.
- CSP/header writers continue to execute for `permitAll()` public paths if the request passes through the chain and the response is uncommitted.

### 6.2. Controller Fixture with Measurable Side Effects

```java
package example.web;

import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.*;

@RestController
class BrowserCsrfController {

    private final ProfileChangeRecorder recorder;

    BrowserCsrfController(ProfileChangeRecorder recorder) {
        this.recorder = recorder;
    }

    @GetMapping("/account")
    String account() {
        return "account";
    }

    @PostMapping("/account/profile")
    ResponseEntity<Void> changeProfile() {
        recorder.profileChanged();
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/public/feedback")
    ResponseEntity<Void> feedback() {
        recorder.feedbackReceived();
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/admin/settings")
    ResponseEntity<Void> adminSettings() {
        recorder.adminSettingsChanged();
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

`ProfileChangeRecorder` is a test-supplied interface/domain service fixture; a real application should provide a corresponding bean. The `GET /csrf` handler here only demonstrates same-origin CSRF token issuance: **do not** cache responses containing tokens and never open credentialed CORS to arbitrary origins. Calling `token.getToken()` also triggers deferred token loading in Spring Security configurations using lazy tokens.

Under Spring Security 6, the token presented to clients may be XOR-masked by the request handler; do not assume it equals the raw value stored in the session/cookie. Details are analyzed in the real token issuance section.

### 6.3. What Does This Fixture Help Prove?

- A valid POST returns **204** and invokes `recorder`.
- A POST blocked by CSRF/authorization returns **403** (per standard config), and `recorder` is **not** called.
- An anonymous GET `/account` usually receives **302 login**, even though CSRF is not missing.
- An anonymous POST `/public/feedback` **with** CSRF is permitted; without a token it still returns 403.

To run the Java examples, you need Spring Boot/Security dependencies, the test service bean, and a user store if testing real form login. Tests using only `with(user())` do not submit a real password, yet the security context must still be properly initialized.

## 7. Testing `@WithMockUser`: Has Identity, Lacks CSRF

Test example:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void authenticatedUserStillNeedsCsrfOnPost()
        throws Exception {
    mvc.perform(post("/account/profile"))
        .andExpect(status().isForbidden());
}
```

`@WithMockUser` only makes the `Authentication` authenticated in the test. It **does not** generate a CSRF request parameter/header. Spring Security can still reject at `CsrfFilter`.

Same user, adding the token:

```java
@Test
@WithMockUser(username = "alice", roles = "USER")
void authenticatedUserWithCsrfCanPost()
        throws Exception {
    mvc.perform(post("/account/profile")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

These two tests do not check whether Alice can log in with a real password. They test that **even when a principal is already present**, CSRF remains an independent requirement for unsafe browser requests.

### 7.1. Class-Level `@WithMockUser`

```java
@WithMockUser(username = "alice", roles = "USER")
class AccountCsrfTests {

    @Autowired MockMvc mvc;

    @Test
    void getDoesNotRequireCsrf() throws Exception {
        mvc.perform(get("/account"))
            .andExpect(status().isOk());
    }

    @Test
    void postStillRequiresCsrf() throws Exception {
        mvc.perform(post("/account/profile"))
            .andExpect(status().isForbidden());
    }
}
```

A class-level annotation sets a default test principal, **not** a default CSRF token. It can also cause a test that looks anonymous to actually run authenticated; for anonymous cases, use a separate test class or `@WithAnonymousUser`.

### 7.2. `@WithUserDetails` Does Not Auto-Supply a Token Either

`@WithUserDetails("alice")` loads the principal via `UserDetailsService` in the test context. It is useful when you want roles from a real store, yet it **does not submit a password through the login filter** and **does not automatically generate a CSRF token** for POSTs.

A proper form-login/session security test suite must also separately test the authentication filter, session fixation/cookie behavior, and token issuance if those fall within test scope.

## 8. `user()` Applies per Request; `csrf()` Applies to That Request's Token

For MockMvc request post-processors:

```java
@Test
void useTwoIndependentPostProcessors()
        throws Exception {
    mvc.perform(post("/account/profile")
            .with(user("alice").roles("USER"))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

Imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

When omitting only `with(csrf())`:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());
```

When omitting only the principal (while keeping CSRF):

```java
mvc.perform(post("/account/profile")
        .with(anonymous())
        .with(csrf()))
    .andExpect(status().is3xxRedirection());
```

In the sample browser form-login chain, an anonymous request with valid CSRF passes `CsrfFilter` and is then redirected to the login page by the authentication entry point. If an app uses an API entry point returning 401 or a custom handler, the status will differ; the **invariant** is that a CSRF token does not create an authenticated principal.

### 8.1. Why Does Helper Order Usually Not Matter?

Whether you write `.with(user(...)).with(csrf())` or reorder non-conflicting helpers, security depends on **the Authentication placed in the test security context** and **the CSRF token attached to the request**. However, if custom request post-processors overwrite session/headers/attributes, order may matter; keep setup explicit and test concrete cases.

### 8.2. Tokens Are Not Directly Tied to Roles

A USER-role user can hold a valid CSRF token yet still be forbidden from updating admin settings. A valid token satisfies the CSRF condition; it does not grant `ROLE_ADMIN`. Never change rule order just to "fix" a 403 test caused by a missing role.

## 9. Forms of `csrf()` in Spring Security Test

### 9.1. Default Token via Request Parameter

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isNoContent());
```

In Spring Security Test, `csrf()` generates token/test request data so the request satisfies CSRF validation for the supported configuration. This is **not** the same as a real browser extracting a token from HTML/cookies and sending it back properly.

### 9.2. CSRF Token via HTTP Header

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .with(csrf().asHeader()))
    .andExpect(status().isNoContent());
```

Useful for testing an SPA sending the CSRF token via a header per the token handler config. The actual header name depends on `CsrfToken.getHeaderName()`/repository and version; do not assume the production header name solely because the helper passed.

### 9.3. Invalid CSRF Token

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .with(csrf().useInvalidToken()))
    .andExpect(status().isForbidden());
```

This tests an **incorrect token**, distinct from omitting the token entirely.

### 9.4. Header with Invalid Token

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER"))
        .with(csrf().asHeader().useInvalidToken()))
    .andExpect(status().isForbidden());
```

When an app picks a custom `CsrfTokenRepository` or custom `CsrfTokenRequestHandler`, verify how the helper and repository interact in your version/configuration. Never modify a production handler to make a test helper pass if real clients use a different flow.

### 9.5. To Test a Missing Token, **Do Not Use `csrf()`**

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());
```

Do not add `csrf()` inside a shared helper applied to **every** test and then write a `missingCsrfIsRejected` test; that test would no longer be missing a token. Separate factories for valid and invalid requests.

## 10. Identity × CSRF Token Matrix

For `POST /account/profile` requiring only authentication (not role ADMIN), with browser form-login and CSRF per Section 6:

| Identity | Missing CSRF | Invalid CSRF | Valid CSRF |
|---|---|---|---|
| Anonymous | 403 at CSRF before authentication (typical) | 403 CSRF | 302 login (or other entry point) |
| Authenticated USER Alice | 403 CSRF | 403 CSRF | 204 handler |
| Authenticated ADMIN | 403 CSRF | 403 CSRF | 204 handler |

For `POST /admin/settings` adding the ADMIN rule:

| Identity | Missing CSRF | Invalid CSRF | Valid CSRF |
|---|---|---|---|
| Anonymous | 403 CSRF | 403 CSRF | 302 login |
| USER Alice | 403 CSRF | 403 CSRF | 403 authorization |
| ADMIN | 403 CSRF | 403 CSRF | 204 handler |

**Note:** Status codes illustrate a Servlet form-login app with matching handlers/test fixtures; custom `AccessDeniedHandler`, entry points, and error handling can alter status/body. What matters is that the **reason** changes intentionally across cells.

### 10.1. Why Is a Matrix Stronger Than a Single Test?

If you only assert that `POST /admin/settings` from USER without CSRF returns 403, the test still passes even if `hasRole("ADMIN")` is deleted: CSRF still blocks first. Only the **USER + valid CSRF → 403 authorization** cell tests the ADMIN permission, while **ADMIN + missing CSRF → 403 CSRF** tests the token separately.

### 10.2. A Positive Case Is a Mandatory Control

There must be at least one **ADMIN + valid token → handler executes** cell; otherwise three 403 tests could pass simply because the endpoint/controller does not exist, the config always denies, or the database fails. Assert status **and** side effects to confirm the request actually reached the use case.

## 11. Separating CSRF 403 from Authorization 403 in Code

Assuming `/admin/settings` in the Section 6 fixture returns 204 when ADMIN has a valid token:

```java
@Test
void userWithValidCsrfStillCannotUpdateAdmin()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("alice").roles("USER"))
            .with(csrf()))
        .andExpect(status().isForbidden());
}

@Test
void adminWithoutCsrfStillCannotUpdate()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("root").roles("ADMIN")))
        .andExpect(status().isForbidden());
}

@Test
void adminWithCsrfCanUpdate()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("root").roles("ADMIN"))
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

The first test keeps CSRF **valid**, so an HTTP 403 points to authorization/handler policy rather than missing CSRF in the sample setup. The second test keeps role **ADMIN**, so 403 points to CSRF. The third test is the positive control.

### 11.1. Using a Mock Service to Verify Side Effects

If the controller calls an actually injected `ProfileChangeRecorder` mock bean:

```java
mvc.perform(post("/admin/settings")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isForbidden());

verify(recorder, never()).adminSettingsChanged();
```

For ADMIN + valid token, verify `adminSettingsChanged()` is called exactly once. Reset mock history before each test. Configure Mockito/test beans appropriately for your Spring Boot version; an unused mock makes `never()` pass trivially without proving security blocked the call.

### 11.2. CSRF 403 Can Occur Before the Controller and `@ControllerAdvice`

CSRF is a Servlet security filter. It can write the response before `DispatcherServlet` invokes any controller, so MVC `@ControllerAdvice` is not a catch-all for CSRF failures. If the app needs uniform JSON 403 responses, configure an `AccessDeniedHandler`/entry point or filter-level mechanism rather than relying solely on MVC advice.

## 12. `permitAll()` Does Not Mean CSRF-Exempt

In the sample configuration:

```java
.authorizeHttpRequests(auth -> auth
    .requestMatchers(HttpMethod.POST, "/public/feedback")
        .permitAll()
    .anyRequest().authenticated())
.csrf(Customizer.withDefaults())
```

An anonymous browser POST to `/public/feedback`:

```java
@Test
void anonymousPublicPostWithoutCsrfIsForbidden()
        throws Exception {
    mvc.perform(post("/public/feedback"))
        .andExpect(status().isForbidden());
}

@Test
void anonymousPublicPostWithCsrfIsPermitted()
        throws Exception {
    mvc.perform(post("/public/feedback")
            .with(csrf()))
        .andExpect(status().isNoContent());
}
```

This directly proves **CSRF does not depend on an authenticated principal**: an endpoint that is public for authorization can still require CSRF if an unsafe action poses a browser forgery risk.

Conversely, `GET /public/info` or `GET /account` does not require a CSRF token by default because GET is treated as a safe method. If a GET mutates state, that is an HTTP method design flaw; do not paper over it by forcing `csrf()` onto GET tests and calling it safe.
## 13. Safe Methods, Unsafe Methods, and the CSRF Request Matcher

Spring Security Servlet CSRF protection uses a request matcher to decide which requests require a token. By common default, `GET`, `HEAD`, `TRACE`, and `OPTIONS` are considered safe methods; others—including `POST`, `PUT`, `PATCH`, and `DELETE`—are checked for CSRF when the chain enables CSRF.

| HTTP Method | With Default CSRF Matcher | What to Remember |
|---|---|---|
| GET | No CSRF token required | Never design a GET that mutates state |
| HEAD | No CSRF token required | Never use HEAD to trigger sensitive operations |
| OPTIONS | No CSRF token required | CORS preflight still has its own origin/method/header policy |
| TRACE | No CSRF token required | Evaluate whether server/proxy should support TRACE; never use for business mutations |
| POST | Requires CSRF token on browser session chain | `permitAll()` does not exempt it |
| PUT/PATCH | Requires token on browser session chain | Do not overlook SPA update actions |
| DELETE | Requires token on browser session chain | Never assume DELETE is "REST so CSRF-exempt" |

Test:

```java
@Test
@WithMockUser
void safeGetWorksWithoutCsrfToken() throws Exception {
    mvc.perform(get("/account"))
        .andExpect(status().isOk());
}

@Test
@WithMockUser
void unsafePostIsDeniedWithoutCsrfToken()
        throws Exception {
    mvc.perform(post("/account/profile"))
        .andExpect(status().isForbidden());
}
```

A `GET /delete-account` that mutates data **is a method-semantics design bug** and must not be considered safe simply because the default CSRF matcher ignores GET. For state-changing endpoints, use the proper HTTP method and keep CSRF if browser auto-credentials are used.

### 13.1. A Custom `requireCsrfProtectionMatcher` Can Open Holes

Some apps use a custom matcher:

```java
http.csrf(csrf -> csrf
    .requireCsrfProtectionMatcher(request ->
        "POST".equals(request.getMethod())));
```

This is an **under-protected example** if the app also uses PUT/PATCH/DELETE to mutate state: this matcher only checks POST. Do not copy it to production. If you need a specialized policy, start from the default matcher, design threat-modeled exceptions, and test **all unsafe methods**.

### 13.2. `permitAll` Alone Is Not Enough for Webhooks or Machine-to-Machine APIs

A webhook receiving POSTs might not use cookie/session authentication, yet if it falls under a browser chain with CSRF enabled, it will still require a token. Design a separate chain or endpoint/credential-model exception and verify webhook authentication (signature/timestamp/replay protection) accordingly. Never blanket `csrf().disable()` across the whole browser chain just for one webhook.

## 14. Form Login and Logout: Token Is Separate from Username/Password

Spring Security Servlet's default form login uses a POST to process username/password. When CSRF is enabled, the login POST typically needs a token; **having the right password does not guarantee login succeeds if CSRF is missing**.

### 14.1. Testing Login POST Without CSRF

```java
@Test
void formLoginWithoutCsrfIsRejected() throws Exception {
    mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "correct-password"))
        .andExpect(status().isForbidden());
}
```

This snippet requires proper form-login config and test user store. A request missing CSRF can be blocked **before `UsernamePasswordAuthenticationFilter` verifies the password**. A 403 status does not mean the password was wrong.

### 14.2. Testing Login with Token but Wrong Password

```java
@Test
void formLoginWithCsrfAndWrongPasswordFails()
        throws Exception {
    mvc.perform(post("/login")
            .param("username", "alice")
            .param("password", "wrong-password")
            .with(csrf()))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrlPattern("**/login?error"));
}
```

Here CSRF is provided so the **authentication provider gets a chance to check the password**. The `/login?error` pattern is the default form-login convention; a custom failure handler may return JSON/401 or a different URL. Without CSRF, a wrong-password test might return 403 and **fail to test password verification**.

### 14.3. Correct Login with Token: Verify Session, Not Just Redirect

```java
@Test
void formLoginWithCsrfCanAuthenticate()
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

    mvc.perform(get("/account").session(session))
        .andExpect(status().isOk());
}
```

Requires user/password fixtures, `PasswordEncoder`/`AuthenticationProvider`, and session-based security context persistence. Failed logins **can also redirect**, so check `Location` per contract and a follow-up private request. If session fixation protection rotates the session ID, retrieve the session **after login** instead of arbitrarily reusing the old session.

### 14.4. Logout Also Usually Needs CSRF

```java
mvc.perform(post("/logout")
        .session(session)
        .with(csrf()))
    .andExpect(status().is3xxRedirection());
```

With CSRF enabled, logout usually goes through POST; verify afterward that the session is invalidated or a new request is no longer authenticated. Once `MockHttpSession` is invalidated, do not reuse it to simulate post-logout requests.

Never use `@WithMockUser` as proof that form login/logout/session fixation really work: the annotation injects a test principal directly and bypasses the password filter.

## 15. Issuing and Using Real Tokens: `csrf()` Is Not an End-to-End Flow

`with(csrf())` is a tool for testing **CSRF filter authorization/validation**. It does not prove:

- That a login/form GET generated a token and rendered it properly for the browser.
- That the token was stored in `HttpSessionCsrfTokenRepository` or a cookie repository properly.
- Whether the browser preserves the required session/cookie between GET and POST.
- That HTML forms/JavaScript read the server token properly and send the right header/parameter.
- That Spring Security's request handler (including XOR masking/lazy loading) decodes the real token properly.
- Whether the token is rotated after authentication/logout per policy.

To test the real token lifecycle, perform a **GET to obtain a token and then POST reusing that token and the same session** without calling `with(csrf())` on the POST.

### 15.1. Token-Issuing Endpoint in the Sample Controller

Section 6 includes:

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

This returns the `CsrfToken` placed on the request by the security filter/request handler rather than inventing an arbitrary UUID. `token.getToken()` can trigger deferred token loading. Use this illustrative endpoint only with a same-origin frontend; enforce `Cache-Control: no-store`, check CORS credentials, and never allow attacker origins to read responses containing tokens.

In HTML MVC apps, instead of a JSON endpoint, the server may render the token into hidden form fields or meta tags. In SPAs, the source may be a cookie/endpoint and matching header; design accordingly.

### 15.2. Test GET → Fetch Token → POST Without `csrf()`

```java
@Test
void serverIssuedCsrfTokenWorksWithSameSession()
        throws Exception {
    MockHttpSession session = new MockHttpSession();

    MvcResult issued = mvc.perform(get("/csrf")
            .session(session))
        .andExpect(status().isOk())
        .andExpect(header().exists("Cache-Control"))
        .andReturn();

    String json = issued.getResponse().getContentAsString();
    String parameterName =
        JsonPath.read(json, "$.parameterName");
    String token = JsonPath.read(json, "$.token");

    mvc.perform(post("/account/profile")
            .session(session)
            .with(user("alice").roles("USER"))
            .param(parameterName, token))
        .andExpect(status().isNoContent());
}
```

Typical imports:

```java
import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

**Detailed explanation:**

1. `GET /csrf` enters the browser security chain and creates/issues a token for the client; the response completes before the POST.
2. The test shares one `MockHttpSession` so `HttpSessionCsrfTokenRepository` can validate the server-side token on the next request.
3. The test reads `parameterName` and the presented token value returned by the server rather than guessing the raw token.
4. The POST sends the token like a browser form with the same session and a mock principal; the authentication step itself is still **mocked** by `user()`.
5. To also test real login, submit a POST `/login` with the server-issued token, inspect the post-auth session and token, then submit the follow-up POST.

If the app uses `CookieCsrfTokenRepository`, another session strategy, a custom handler, or different response encoding, adjust the test to replicate the exact cookie/header flow. A CSRF token masked for presentation may differ from the raw token in the repository; the test must submit the **actual client-issued value**, not read the repository directly and assume they match.

### 15.3. Verify Tokens from Another Session Are Rejected

Create session A, `GET /csrf` to obtain token A, then POST with session B lacking a matching server-side token and an authenticated principal. With a normal session repository, token A is rejected in session B, expecting 403. This is an important negative control confirming the token is not just "any arbitrary string".

With a cookie repository, design a case where **the cookie and header do not match**, rather than only swapping `MockHttpSession`, because the expected token storage location differs.

## 16. Token Repositories, Request Handlers, and Spring Security 6 Lazy/XOR

CSRF is not simply "comparing a token string in a controller". Servlet `CsrfFilter` coordinates:

- `CsrfTokenRepository`: generates, stores, and loads the expected token (e.g., `HttpSessionCsrfTokenRepository` or `CookieCsrfTokenRepository`).
- `CsrfTokenRequestHandler`: exposes the token on the request and extracts the client-submitted token from headers/parameters appropriately.
- `requireCsrfProtectionMatcher`: decides which methods/paths require CSRF.
- Access denied handling: rejects missing/invalid tokens or related security errors.

### 16.1. Session Repository

The common default for Servlet CSRF is `HttpSessionCsrfTokenRepository`. With browser form login, the session repository holds the expected token server-side while the form/header carries the presented value submitted back by the client.

Suppose Alice's token resides in session A; an attacker makes Alice's browser send a request without knowing the valid token. A POST carrying the session cookie without the token is blocked; being authenticated does not exempt it.

### 16.2. Cookie Repository and SPAs

When JavaScript frontends need to read a CSRF cookie, one option is:

```java
@Bean
SecurityFilterChain browser(HttpSecurity http)
        throws Exception {
    CookieCsrfTokenRepository repo =
        CookieCsrfTokenRepository.withHttpOnlyFalse();

    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/csrf").permitAll()
            .anyRequest().authenticated())
        .csrf(csrf -> csrf
            .csrfTokenRepository(repo))
        .formLogin(Customizer.withDefaults())
        .build();
}
```

**This only illustrates repository selection, not a complete production SPA config.** `withHttpOnlyFalse()` allows JavaScript to read the CSRF cookie, increasing exposure if XSS occurs; protect origins with CSP, prevent XSS, and check cookie flags/HTTPS/SameSite. If the frontend does not need to read the cookie, keep `HttpOnly` per proper design.

### 16.3. XOR Masking and Raw Tokens from Cookies

In Spring Security 6, `XorCsrfTokenRequestAttributeHandler` is commonly used to protect tokens rendered into HTML via BREACH-mitigation masking. The token value a client sees in a form may be a **masked token**, differing from the expected raw token in the repository.

An SPA reading a raw token from a CSRF cookie and sending it in a header may require a `CsrfTokenRequestHandler` **configured for both paths**: handling raw header tokens appropriately while continuing to support masked form tokens/lazy loading. Never assume switching to `CookieCsrfTokenRepository.withHttpOnlyFalse()` alone suffices for every SPA across every version.

When testing:

- `with(csrf())` can let `CsrfFilter` pass even when the production frontend cookie/header flow is broken.
- Add HTTP/browser tests that receive real cookies, read the raw token per client policy, and send the exact header.
- Verify session/cookie rotation after login/logout.
- Never disable XOR/BREACH protection globally just to get past a test failure; configure the request handler and wire protocol accurately.

### 16.4. Deferred/Lazy CSRF Tokens

Modern Spring Security may **not generate/save a token on every GET** until the token is actually accessed. Therefore, testing `GET /public` and immediately asserting a CSRF cookie exists can fail falsely when the controller does not call `csrfToken.getToken()` or the frontend has not requested a token.

Use an endpoint/form that accesses the token to trigger issuance; verify values per the real handler. After authentication/logout, strategies may clear old tokens, requiring an SPA to fetch a fresh token before the next unsafe request.

### 16.5. Avoid Inventing an Arbitrary "CSRF Token"

Do not do this:

```java
// NOT a way to prove CsrfFilter accepts tokens.
mvc.perform(post("/account/profile")
        .header("X-CSRF-TOKEN", "12345"))
    .andExpect(status().isNoContent());
```

If the server has no matching expected token in the repository, an arbitrary header string is meaningless. Either the CSRF test helper or the real token issuance lifecycle must produce a compatible **expected/submitted** pair; a random string is not self-validating.

## 17. Logout/Login Can Invalidate the Previous Token

Beyond login POSTs needing CSRF, token lifecycle also involves Spring Security strategies:

- `CsrfAuthenticationStrategy` may invalidate the prior token upon authentication.
- `CsrfLogoutHandler` may clear the token on logout.
- Lazy token loading means a new cookie/token is not necessarily emitted immediately in the redirect response.
- An SPA may need to call a CSRF token endpoint or trigger issuance **after login/logout** to obtain a fresh token for subsequent requests.

### 17.1. A Test Helper Can Hide Token-Refresh Bugs

Calling `with(csrf())` on every POST supplies a valid token through test abstraction. It can cause tests to miss that a real frontend keeps sending a stale post-login token.

Add an integration flow:

1. GET form/token.
2. POST login with the current CSRF token and valid password.
3. Follow redirect/keep the real post-login session.
4. Fetch the fresh token per UI/API mechanism.
5. POST the protected operation with the fresh token.
6. Logout with a valid token and verify access is lost.
7. Verify the old token cannot be reused against policy.

When testing, distinguish the **cause of 403**: a token rejected because it was rotated does not mean the principal lost authentication. Inspect CSRF logs/test responses and state/side effects.

## 18. CORS, SameSite, and CSRF in Cross-Origin SPAs

Suppose an SPA at `https://client.example.com` calls a backend at `https://api.example.com` with cookies. The browser involves independent layers:

- CORS: does the server allow the client origin to read responses and send the corresponding headers/methods per browser policy?
- Cookie domain/path/SameSite/Secure: will the browser automatically attach cookies in that cross-site/same-site context?
- CSRF: does the unsafe operation carry a valid token in a header/parameter?
- Authentication: is the session cookie accepted by the server, and who is the principal?
- Authorization: is the principal allowed to perform the operation?

### 18.1. Preflight Is Not an Authenticated POST

```http
OPTIONS /account/profile HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

Preflight typically lacks the real unsafe request's session cookie/CSRF token. The CORS filter runs early to return allow-origin/method/header when policy permits. `CsrfFilter` does not require tokens on OPTIONS by default.

### 18.2. Test Preflight and POST as Two Separate Tests

```java
@Test
void corsPreflightNeedsPolicyButNotCsrfToken()
        throws Exception {
    mvc.perform(options("/account/profile")
            .header("Origin", "https://client.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "content-type,x-csrf-token"))
        // Status/headers depend on the application's CORS config.
        .andExpect(header().exists(
            "Access-Control-Allow-Origin"));
}
```

This test is **only valid when the browser chain has a CORS configuration** for the origin/method/headers used; the Section 6 fixture has not enabled CORS yet, so add a proper CORS source before running it. An actual POST still needs session authentication and a CSRF token; preflight 200 cannot serve as evidence the POST is allowed.

### 18.3. CORS Replaces Neither CSRF Nor Login

An attacker can trigger a simple cross-site form POST without needing JS to read the response or triggering a preflight, depending on browser/cookie policies. Therefore, never cite an `allowedOrigins` allowlist as a reason to disable CSRF for browser cookie auth.

Conversely, a Bearer token explicitly attached by JS in the `Authorization` header is not auto-sent by browsers like cookies; a **purely Bearer** API's CSRF threat model differs, as shown next. Still, XSS, token theft, and CORS must remain controlled.

### 18.4. Never Assume `SameSite=Lax` Solves All CSRF

`SameSite` depends on same-site definitions (schemeful site), HTTP methods, top-level navigation, subdomains, browser exceptions, and cookie policy. Combine proper cookie flags, CSRF tokens, Origin/Referer checks where appropriate, and HTTPS. A MockMvc test does not simulate browser cookie enforcement; browser/edge integration is required.

## 19. Bearer-Only APIs Differ from Browser Cookies: Do Not Decide CSRF by the Name "REST"

For APIs using OAuth2 Resource Server, clients typically send:

```http
POST /api/orders HTTP/1.1
Authorization: Bearer <jwt>
Content-Type: application/json

{"sku":"book"}
```

The Bearer token is explicitly added to the header by the client, not automatically attached by a browser session cookie. When an API **accepts only this credential style**, uses no cookies/Basic/browser auto-credentials, and has an evaluated threat model, a stateless chain can exempt the API from CSRF.

### 19.1. Two Chains Separated by Credential Type

```java
@Configuration
@EnableWebSecurity
public class ApiAndBrowserCsrfConfig {

    @Bean
    @Order(1)
    SecurityFilterChain api(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/api/**")
            // Only for APIs genuinely using pure Bearer headers.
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

Key imports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
```

**Runtime requirements:** Requires Spring Security OAuth2 Resource Server/JWT and an appropriate `JwtDecoder`. The app must not rely on browser cookie authentication on the API chain. Spring Security `STATELESS` governs that chain's `SecurityContext`/session behavior, but does not prevent other components from creating a session.

### 19.2. Testing Bearer API POST Without CSRF

```java
@Test
void bearerOnlyApiCanPostWithoutCsrfToken()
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

The fixture requires a handler returning 201. The test proves **the API chain's CSRF policy is exempted by design** when a mock JWT principal is present; it **does not** prove JWT signature, issuer, or audience, because `with(jwt())` bypasses the decoder.

### 19.3. Two Mandatory Negative Tests

```java
@Test
void apiWithoutBearerIsUnauthorized() throws Exception {
    mvc.perform(post("/api/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"book\"}"))
        .andExpect(status().isUnauthorized());
}

@Test
void apiWithoutWriteScopeIsForbidden()
        throws Exception {
    mvc.perform(post("/api/orders")
            .with(jwt().authorities(
                new SimpleGrantedAuthority(
                    "SCOPE_orders.read")))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"book\"}"))
        .andExpect(status().isForbidden());
}
```

If an anonymous API POST unexpectedly returns 403 CSRF, the request may be entering the browser fallback instead of the API chain, the API chain may not have disabled CSRF per the threat model, or a custom CSRF filter is applying. **Never** fix it by `permitAll` on all POSTs.

### 19.4. Mixing Bearer and Cookies Changes the Conclusion

If an API URL accepts both Bearer headers and browser auto-sent session cookies/HTTP Basic, requests can still suffer from CSRF. Never disable CSRF solely because an endpoint is named `/api/**` or returns JSON. Inspect **which credential sources actually establish an authenticated principal** on every chain and all side-effecting paths.

With an SPA using browser sessions + JSON, a CSRF token is normally still required. Labels like `REST`, `AJAX`, `fetch`, or `Axios` do not determine the threat model.

## 20. `jwt()`, `@WithMockUser`, and `httpBasic()`: Limits of Authentication Tests

### 20.1. `jwt()` Is a Mock JWT Authentication

```java
mvc.perform(get("/api/orders/42")
        .with(jwt()
            .jwt(j -> j.subject("alice"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

This test supplies a `JwtAuthenticationToken` with principal/authorities, useful for testing controller/method authorization. It does not parse signatures/claims from a raw HTTP Bearer token.

Do not test "invalid signature" like this:

```java
// WRONG goal: jwt()'s tokenValue does NOT call JwtDecoder.
.with(jwt().jwt(j -> j.tokenValue("bad-signature")))
```

To test bad tokens, send a real header:

```java
mvc.perform(get("/api/orders/42")
        .header("Authorization", "Bearer invalid-jwt"))
    .andExpect(status().isUnauthorized());
```

Requires a Resource Server chain and a decoder that rejects invalid tokens. To test production signature/issuer/audience, use a real `JwtDecoder` with controlled keys/JWKS, not a mock decoder that accepts every string.

### 20.2. `@WithMockUser` May Not Match Resource Server's Principal Type

A controller accepting `@AuthenticationPrincipal Jwt jwt` expects a `Jwt` principal; `@WithMockUser` usually creates a user/string principal, not a `Jwt`. Therefore, for JWT endpoints use `jwt()` for scope/principal-type tests rather than only setting a username.

### 20.3. `httpBasic()` Only Sets the Basic Header

```java
mvc.perform(get("/basic/resource")
        .with(httpBasic("alice", "wrong-password")))
    .andExpect(status().isUnauthorized());
```

This test only verifies Basic authentication **if the security chain enables HTTP Basic and an `AuthenticationProvider` actually processes that credential**. The browser form-login fixture in Section 6 and the Bearer chain in Section 19 do not enable Basic. If Basic is not enabled, the status may not reflect password validity.

### 20.4. Mock Identities Must Align with the Target CSRF Test

- When testing "USER missing CSRF", use `with(user())` and **do not** use `csrf()`.
- When testing "USER has CSRF but lacks ADMIN", use `with(user(...).roles("USER"))` **with** `csrf()`.
- When testing "anonymous with token", use `with(anonymous()).with(csrf())`.
- When testing "Bearer API without CSRF", use the actual API chain and `jwt()`; do not use a browser form chain pretending to be a JWT API.
- When testing "invalid JWT", send a real Authorization header, **not** `jwt()`.

## 21. Security Headers, CSP, and HSTS Do Not Replace CSRF

Browser-session apps should include complementary headers:

- `Content-Security-Policy` restricts scripts/styles/frames in HTML documents, helping reduce certain XSS risks.
- `X-Content-Type-Options: nosniff` helps prevent browsers from MIME-sniffing incorrectly.
- `Strict-Transport-Security` instructs browsers to keep using HTTPS for the host on valid HTTPS responses.
- `Cache-Control`/cookie attributes must be considered for private content/sessions.

These are **independent layers**; none of them makes a POST missing a CSRF token acceptable or safe.

### 21.1. Testing CSP on CSRF Denial

```java
@Test
@WithMockUser
void csrf403MayStillHaveConfiguredCsp()
        throws Exception {
    mvc.perform(post("/account/profile"))
        .andExpect(status().isForbidden())
        .andExpect(header().exists(
            "Content-Security-Policy"));
}
```

If the request enters a browser chain with a header writer, a CSRF 403 can still carry CSP. However, responses rejected by a gateway/firewall before the header writer may lack headers; identify the response owner. A present CSP header **does not** prove CSRF success or authorization success.

### 21.2. HSTS Tests in MockMvc Are Not End-to-End HTTPS

```java
mvc.perform(get("/login").secure(true))
    .andExpect(header().exists(
        "Strict-Transport-Security"));
```

`secure(true)` only sets `HttpServletRequest.isSecure()` in the mock; it does not create real HTTPS or test TLS termination, trusted forwarded headers, or browser HSTS policy. If HTTPS terminates at a reverse proxy, final proxy responses may differ.

### 21.3. CSRF Responses Should Not Leak Tokens or Secrets

When returning 403 errors, avoid exposing raw CSRF tokens, session cookies, JWTs, passwords, stack traces, or repository details in bodies/logs. You can return a JSON error code and correlation ID, while ensuring status/body/headers accurately reflect the rejecting layer.

## 22. Bad Test Fixtures Can Cause Misreading of 403 Causes

A good test suite **does not just assert a status**—it identifies the layer being tested.

| Situation | How the Test Can Mislead the Author |
|---|---|
| Browser POST missing CSRF and missing role | CSRF 403 hides broken authorization |
| `@WithMockUser` yet MockMvc omits filters | Controller can return 200 even when CSRF isn't running |
| `csrf()` added to all requests in test setup | "Missing CSRF test" is no longer missing a token |
| Valid POST yet controller does not exist | 404 does not prove CSRF rejected |
| `@WithMockUser` on a JWT-only controller | Principal type differs from production JWT |
| `with(jwt())` used to test invalid signature | Bypasses `JwtDecoder` |
| `@WebMvcTest` fails to import right security chain | Test may run a default chain differing from production |
| `@AutoConfigureMockMvc(addFilters = false)` | Spring Security Servlet filters do not run |
| `standaloneSetup(controller)` without security | Tests only the controller |
| Mock recorder service not injected into controller | `verifyNoInteractions` passes falsely |
| Raw cookie token sent in header while handler expects XOR | Backend returns 403 even with token in repository |
| GET does not emit token due to lazy loading | Test expecting cookie on every GET fails falsely |
| Stale token after login/logout | 403 due to token lifecycle, not lost authentication |
| Public `permitAll` POST without CSRF | Valid 403 from CSRF, not broken `permitAll` |
| CORS preflight OK, actual POST 403 | CORS permission does not grant CSRF/authentication/role |

### 22.1. Prefer Controlled Comparisons on the Same Request

For `/account/profile`, vary **only CSRF** between two tests (keeping user, method, payload, and session identical); for `/admin/settings`, keep CSRF valid and vary roles. For JWT APIs, keep method/path identical and vary read/write scopes; never change HTTP method and token type simultaneously and then attribute the result to one filter.

### 22.2. Verify the Filter Chain Actually Executes

`@AutoConfigureMockMvc` in supported versions adds filters to MockMvc by default; do not confuse it with `@AutoConfigureMockMvc(addFilters = false)`. If building manually, use:

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(context)
    .apply(springSecurity())
    .build();
```

A canary: an authenticated browser POST missing CSRF must return 403, while with CSRF it enters the handler. If both return 204, the CSRF filter is likely not applying; inspect chain registration/matchers/disabled config and handler fixtures. If both return 403, inspect authorization/handler/CSRF repository/CSRF request handler.

### 22.3. MVC Test Slices Differ from Full Integration

`@WebMvcTest` can test controller mappings and Spring Security filters if the right config/test beans are imported. Yet a slice with a mocked service does not prove the real service's ownership query or method security. Use `@SpringBootTest + @AutoConfigureMockMvc` to test HTTP filters integrated with services; use real HTTP tests when TLS/container/proxy matters.

## 23. Diagnosing 302, 401, 403, and CSRF Exceptions

### 23.1. One Status Can Have Multiple Causes

| HTTP Response | Possible Source | Distinguishing Check |
|---|---|---|
| 302 `Location: /login` | Browser form-login entry point | Add mock user, keep token policy |
| 401 Bearer | API authentication entry point | Check JWT chain, challenge header, token |
| 403 CSRF | Missing/invalid token in `CsrfFilter` | Same principal, add `csrf()` and try invalid token |
| 403 authorization | Missing role/authority | Keep valid CSRF, vary role/scope |
| 403 CORS | Unknown origin/preflight rejected | OPTIONS Origin + requested method/headers |
| 403 business | Service/method authorization | Check ownership/tenant/side effects |
| 404 | Controller/resource missing or intentionally hidden out of scope | Check handler mapping/service outcome |
| 400 | Validation/HTTP firewall/parser | Check payload/path, do not assume CSRF |

In common default configurations, `MissingCsrfTokenException` and `InvalidCsrfTokenException` trigger access denied handling. Still, if an app has a custom response handler, status/body can change; verify **behavior**, not just exception class names.

### 23.2. Logging When Suspecting CSRF

```properties
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.access=DEBUG
logging.level.org.springframework.security.web.authentication=DEBUG
```

Never leave TRACE enabled long-term in production. Never log CSRF token values, raw `Authorization` headers, cookies/session IDs, passwords, or sensitive request bodies; log request ID, method/path, safe principal ID, token present/absent (never content), selected chain, response source, and status.

### 23.3. Seven-Step Diagnostic Workflow

1. **Does MockMvc have security filters attached?** Check `@AutoConfigureMockMvc`/`springSecurity()` and the selected `SecurityFilterChain`.
2. **Is the request an unsafe method?** `GET`/`HEAD`/`TRACE`/`OPTIONS` usually do not require tokens under the default CSRF matcher; `POST`/`PUT`/`PATCH`/`DELETE` usually do.
3. **Are you mocking a user or sending real credentials?** `@WithMockUser`/`user()` differs from login POST/JWT Bearer decoding.
4. **How is the token sent?** Missing, parameter, header, masked, or raw cookie; which session/cookie repo holds the expected token?
5. **Has CSRF passed yet?** Keep the same request/principal, add valid CSRF, and check handler/side effects.
6. **Is authorization still blocking?** Keep valid token, vary USER/ADMIN/scope/resource owner.
7. **Is the error from another layer?** CORS, firewall, gateway, error dispatch, content validation; test real HTTP/browser responses if needed.

### 23.4. Never Fix Failures by Disabling CSRF

If a `@WithMockUser` POST returns 403, the normal test fix is adding `with(csrf())` to requests **expected to succeed**, not changing production config to `csrf().disable()`. If an endpoint genuinely faces no CSRF threat (webhook/Bearer-only), design a verified exception/separate chain while keeping browser session endpoints protected.

## 24. Reactive WebFlux: Similar Two Conditions, Different Test API

On WebFlux, HTTP security is a `SecurityWebFilterChain` configured via `ServerHttpSecurity` with identity stored in the Reactor Context. `MockMvc`, `HttpSecurity`, Servlet `CsrfFilter`, and Servlet request post-processors are **not** the corresponding test APIs.

Reactive tests use `WebTestClient` and `SecurityMockServerConfigurers`, for example:

```java
@SpringBootTest
class ReactiveCsrfContrastTest {

    @Autowired ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient
            .bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void authenticatedReactivePostWithoutCsrfIsDenied() {
        client.mutateWith(mockUser("alice"))
            .post().uri("/account/profile")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void authenticatedReactivePostWithCsrfIsAllowed() {
        client.mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/account/profile")
            .exchange()
            .expectStatus().isNoContent();
    }
}
```

Imports come from `org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.*` along with `WebTestClient`, Spring Test context, and JUnit. **This is a separate example for a WebFlux fixture** with an `/account/profile` handler, `CsrfWebFilter`, and matching session policy; it does not run in the Servlet app from earlier sections.

The core lesson remains the same: `mockUser()` creates authentication, `csrf()` supplies a CSRF token for the test exchange, and the two helpers do not substitute for each other. However, the reactive implementation uses `CsrfWebFilter`, `ServerCsrfTokenRepository`, and `ServerWebExchange`/Reactor Context; never take `HttpSessionCsrfTokenRepository` from Servlet and drop it into `ServerHttpSecurity`.
## 25. Regression Matrix: Test Both Identity and CSRF

A test suite must not stop at "has user, POST 200". Cover the boundaries that actually need protection:

| Scenario | Principal/Credential | CSRF Token | Expected per Example | What Is Verified |
|---|---|---|---|---|
| GET private account | Anonymous | None | 302 login | Authentication |
| GET private account | USER | None | 200 | Safe GET needs no token |
| GET private account | USER | Present | 200 | Adding token grants no new privilege |
| POST private profile | Anonymous | Missing | 403 CSRF | Missing token |
| POST private profile | Anonymous | Valid | 302 login | Token does not replace authentication |
| POST private profile | USER | Missing | 403 CSRF | Authenticated is not token-exempt |
| POST private profile | USER | Invalid | 403 CSRF | Invalid token |
| POST private profile | USER | Valid | 204 | Both conditions satisfied |
| POST private profile | ADMIN | Valid | 204 | Higher role does not need a different token |
| POST public feedback | Anonymous | Missing | 403 CSRF | `permitAll` does not exempt CSRF |
| POST public feedback | Anonymous | Valid | 204 | Anonymous can still supply a valid token |
| POST admin settings | USER | Valid | 403 authorization | Missing role even with valid CSRF |
| POST admin settings | ADMIN | Missing | 403 CSRF | Having role still requires token |
| POST admin settings | ADMIN | Valid | 204 | Positive control |
| POST login | Valid username/password | Missing | 403 CSRF | Auth credentials do not exempt CSRF |
| POST login | Wrong username/password | Valid | Login failure | Password checked after CSRF |
| POST login | Valid username/password | Valid | Login success | Real form login |
| POST logout | Authenticated session | Missing | 403 CSRF when enabled | Logout protection |
| POST logout | Authenticated session | Valid | Logout success | Session invalidation |
| POST Bearer-only API | JWT write scope | None | 201 | CSRF exemption per threat model |
| POST Bearer-only API | No JWT | None | 401 | Authentication independent of CSRF |
| POST Bearer-only API | JWT missing write scope | None | 403 authorization | Scope policy |
| Cross-origin OPTIONS | Preflight no credentials | None | CORS contract | Preflight needs no CSRF |
| Browser POST from allowed origin | Session USER | Missing | 403 CSRF | CORS does not replace token |
| Browser POST from allowed origin | Session USER | Valid | Per authorization | CORS + CSRF + auth |
| Session A token in session B | Authenticated | Mismatched | 403 CSRF | Token repository binding |
| POST with old token after login/logout | Authenticated/changed | Stale | Per rotation policy, usually blocked | Token lifecycle |
| User has CSRF and scope, unowned order | Authenticated | Valid if browser policy requires | Business 403/404 | CSRF does not replace ownership |

**This is the contract for the illustrative configurations**, not a fixed status across all applications. With custom entry points, `AccessDeniedHandler`, login/logout handlers, or domain error mappings, status/body may vary; preserve the invariants: never grant out-of-scope access and never perform side effects before all preconditions pass.

### 25.1. Minimal Suite Must Fail If Any Protection Layer Is Removed

Design a **positive + negative pair** for each layer:

- CSRF: USER POST missing token 403, USER + valid token 204.
- Authentication: anonymous + valid token still must log in, USER + valid token enters handler.
- Authorization: USER + valid CSRF to ADMIN 403, ADMIN + valid CSRF 204.
- Token validity: invalid CSRF 403, valid CSRF 204.
- Token issuance: GET token from server, POST same session passes; different session fails.
- CORS: valid-origin preflight handled, unknown origin disallowed.
- Bearer API: JWT without write scope 403, JWT with right scope allowed; CSRF exempted per API threat model.
- Resource-level authorization: authenticated user with role still cannot view another user's resource.

If disabling CSRF in a test branch leaves both CSRF tests passing, the suite has a **false positive**: the POST may still return 403 from authorization, or the handler may not exist.

## 26. Focused Integration Test Class Covering Three Protection Layers

Below is a concise example using `BrowserCsrfSecurityConfig`, `BrowserCsrfController`, and the `ProfileChangeRecorder` fixture. It demonstrates **two requests with the same authenticated identity but different CSRF**, as well as **two requests with the same valid token but different roles**:

```java
@SpringBootTest
@AutoConfigureMockMvc
class IdentityAndCsrfContractTest {

    @Autowired
    MockMvc mvc;

    @Test
    void authenticatedPostWithoutCsrfIsDenied() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void authenticatedPostWithCsrfIsAllowed() throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void invalidCsrfIsDeniedEvenWhenAuthenticated()
            throws Exception {
        mvc.perform(post("/account/profile")
                .with(user("alice").roles("USER"))
                .with(csrf().useInvalidToken()))
            .andExpect(status().isForbidden());
    }

    @Test
    void anonymousWithCsrfMustStillAuthenticate()
            throws Exception {
        mvc.perform(post("/account/profile")
                .with(anonymous())
                .with(csrf()))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void publicPostWithoutCsrfIsStillDenied()
            throws Exception {
        mvc.perform(post("/public/feedback"))
            .andExpect(status().isForbidden());
    }

    @Test
    void publicPostWithCsrfWorksForAnonymous()
            throws Exception {
        mvc.perform(post("/public/feedback")
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void userWithValidCsrfCannotWriteAdminSettings()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isForbidden());
    }

    @Test
    void adminWithCsrfCanWriteAdminSettings()
            throws Exception {
        mvc.perform(post("/admin/settings")
                .with(user("root").roles("ADMIN"))
                .with(csrf()))
            .andExpect(status().isNoContent());
    }

    @Test
    void safeGetAuthenticatedDoesNotNeedCsrf()
            throws Exception {
        mvc.perform(get("/account")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk());
    }

    @Test
    void anonymousGetCannotAccessPrivateAccount()
            throws Exception {
        mvc.perform(get("/account"))
            .andExpect(status().is3xxRedirection());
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

**Preconditions:** The test application context must have the `ProfileChangeRecorder` bean (mock or test implementation), the Section 6 handler/controller, the browser security configuration, and the exact entry points shown in the example. Tests do not auto-create data/domain beans unless configured. Status 204 is only accurate when the corresponding controller is defined.

### 26.1. Why Keep Negative Tests?

If you only run `authenticatedPostWithCsrfIsAllowed` and it passes, a system with CSRF disabled across the entire browser chain would also pass. The **missing** and **invalid** token tests must fail when CSRF is turned off; that is what proves regression coverage.

If you only run `userWithValidCsrfCannotWriteAdminSettings` and it passes, a handler that always returns 403 would also pass. You need **ADMIN + valid token → 204** as a positive control.

### 26.2. Verifying the Controller Is Not Called When CSRF Rejects

If `recorder` is a Mockito mock bean injected into the controller, you can add:

```java
mvc.perform(post("/account/profile")
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());

verify(recorder, never()).profileChanged();
```

After a POST with valid CSRF, verify `profileChanged()` was called once per fixture. Reset mock history appropriately before tests. A mock not actually injected makes `never()` pass meaninglessly.

### 26.3. Controlled Mutation Experiment

In an isolated test branch, temporarily disable CSRF on the browser chain to verify that negative tests `missingCsrfIsDenied`/`invalidCsrfIsDenied` **fail**. Restore the config afterward; never ship weak config to production. Similarly, try `permitAll` on ADMIN to verify the USER + valid CSRF negative test catches it. A strong test suite must fail when a defense layer is removed.

## 27. Practice Exercises

### Exercise A — Three Variants on the Same Browser POST

With authenticated Alice and `POST /account/profile`, write three tests: missing token, invalid token, and valid token. Keep request body/role identical; assert 403/403/204 and that `recorder` is invoked only in the valid case.

### Exercise B — Token Is Not Identity

Send `POST /account/profile` with `with(anonymous()).with(csrf())`; prove login is still required. Then replace anonymous with `with(user("alice").roles("USER"))` while keeping the token to get 204.

### Exercise C — Role Does Not Replace Token

Send `POST /admin/settings` with USER + valid CSRF, ADMIN + missing CSRF, and ADMIN + valid CSRF. For each case, explain **which layer** blocks or allows it.

### Exercise D — Public POST Still Requires CSRF

Create `POST /public/feedback` with `permitAll()`. Write an anonymous POST without token (403) and an anonymous POST with token (204). Explain why CSRF does not depend on an authenticated principal.

### Exercise E — Testing Server-Issued CSRF Tokens

Create a `GET /csrf` endpoint, extract `token`/`parameterName`, keep `MockHttpSession`, and POST in the same session with the server-issued token without using `with(csrf())`. Create a second session, replay the token, and verify rejection per repository policy.

### Exercise F — Form Login and Token Rotation

Test login POST without CSRF is rejected; login with right password and CSRF authenticates; fetch a fresh token post-auth if the strategy clears the prior token; POST profile using the new token. Add logout and verify access revocation and token lifecycle per config.

### Exercise G — SPA Cookies and XOR Handler

Configure `CookieCsrfTokenRepository` with an appropriate request handler design. Compare raw header tokens read from cookies against masked tokens in HTML/forms, verifying the SPA sends the right header without relying solely on `csrf().asHeader()`. Add browser integration for cookies/CORS.

### Exercise H — CORS Does Not Replace CSRF

Configure a same-site or cross-site SPA per your trust model. Test preflight OPTIONS from an allowed Origin and an unknown Origin. Then send an actual POST with session but without CSRF, proving it is still rejected even after CORS preflight succeeds.

### Exercise I — Header-Only Bearer API

Configure a dedicated `/api/**` JWT Resource Server without cookie authentication; test that a POST with write-scope JWT and no CSRF proceeds, missing JWT returns 401, and missing scope returns 403. Explain why an API using session cookies cannot copy this conclusion.

### Exercise J — Mock Authentication vs. Real Credentials

Test `with(jwt())` to verify scopes; then send a raw JWT with a bad signature via the Authorization header to a real decoder/test key. Test `@WithMockUser` alongside a wrong-password login POST to see two distinct kinds of evidence.

### Exercise K — Tests Break When Filters Are Removed

In a test-only configuration, enable `@AutoConfigureMockMvc(addFilters = false)` to observe CSRF tests losing meaning; restore proper filter setup and explain which canary proves the security chain runs.

### Exercise L — Three Kinds of 403

Intentionally trigger 403s from missing CSRF, missing role (with valid CSRF), and service/tenant permission (with auth + CSRF). For each case, inspect logs/side effects and explain why asserting `status().isForbidden()` alone is insufficient.

### Exercise M — WebFlux Contrast

Write `WebTestClient` tests for a reactive browser POST: `mockUser()` without CSRF → forbidden, `mockUser() + csrf()` → handler. List the different packages/types between Servlet `MockMvc` and Reactive `WebTestClient`.

## 28. Self-Check Questions

**1. Does `@WithMockUser` automatically supply a CSRF token for POSTs?**  
No. It creates a test authenticated principal/`SecurityContext`; the token must be provided separately or fetched from the server per real flow.

**2. Does `with(csrf())` automatically log a user in?**  
No. It only supplies a matching CSRF token for the test request, without authenticating identity.

**3. Why can an authenticated USER POST without CSRF return 403?**  
Because `CsrfFilter` blocks unsafe requests before controller/authorization completes.

**4. Can an anonymous request with a valid token POST to a protected profile?**  
No. Passing CSRF does not replace authentication; a form-login chain will redirect to login.

**5. Does `permitAll()` on POST feedback disable CSRF?**  
No. `permitAll()` is an authorization rule; CSRF is an independent filter.

**6. Why does USER POST to admin without CSRF → 403 fail to prove the ADMIN role rule works?**  
CSRF can block before authorization; you need USER + valid CSRF to test the role rule.

**7. What is the difference between `csrf().asHeader()` and default `csrf()`?**  
The helper sends the CSRF token via header vs. request parameter in the test request; neither authenticates the user.

**8. Is `useInvalidToken()` the same as testing a completely missing token?**  
No. One supplies a bad token, the other omits the token; test both.

**9. Does a normal GET need a CSRF token?**  
Normally no under the default matcher. Never use GET to perform mutations.

**10. Is a login POST with the right password guaranteed to log in without CSRF?**  
No. CSRF can reject before password authentication runs.

**11. Why does a passing `with(csrf())` test not prove an SPA sends tokens properly?**  
Because the helper does not simulate real cookie issuance, browser header handling, lazy/XOR masking, and token refresh.

**12. Is `CookieCsrfTokenRepository.withHttpOnlyFalse()` always enough for SPAs on Spring Security 6?**  
No. You must also consider raw header/XOR request handlers, deferred loading, and cookie/CORS/security policies.

**13. Should CSRF be disabled for every JSON REST API?**  
No. Decide based on credential/threat model; APIs relying on browser auto-credentials still face CSRF risk.

**14. Does `with(jwt())` verify real signature/expiry/audience?**  
No. It builds a mock JWT authentication; use a Bearer header + real decoder for credential verification.

**15. Is a 403 in MockMvc enough to prove `CsrfFilter` ran?**  
No. Authorization, CORS, controllers, or services can also return 403.

**16. When must you use HTTP/browser integration beyond MockMvc?**  
When testing cookie flags, `SameSite`, trusted proxy/CORS, TLS/HSTS, browser token issuance/refresh, and gateway behavior.

**17. Why must a token from session A sent with session B be rejected under a session repository?**  
Because the expected token is stored/bound to session A; token A is not session B's expected token.

**18. Does Reactive use Servlet `CsrfFilter` and `MockMvc`?**  
No. WebFlux uses `CsrfWebFilter`/`ServerCsrfTokenRepository` and `WebTestClient`.

## 29. Architectural Takeaways

- **Mocking identity and supplying a CSRF token are two independent actions:** `@WithMockUser`/`user()`/`jwt()` affect test authentication; `csrf()`/`csrf().asHeader()` affect anti-CSRF tokens.
- **Authenticated does not mean CSRF-valid.** A browser POST with a user but missing/invalid token can still be blocked; an anonymous request with valid CSRF must still authenticate for private endpoints.
- **CSRF grants neither roles nor scopes.** USER + valid CSRF still cannot access ADMIN endpoints; role tests must keep tokens valid.
- **`permitAll()` does not disable CSRF**, and a GET not needing CSRF is no proof a POST is protected.
- **Test missing, invalid, and valid tokens** with positive/negative pairs on the same endpoint to avoid false-positive 403s from another filter.
- **`with(csrf())` does not test real issuance/cookies/sessions.** When needed, write a GET fetching the server token followed by a same-session POST, test cross-session rejection, and verify post-login/logout refresh.
- **Cookie repositories, lazy tokens, and XOR masking require the exact wire protocol**, especially for SPA raw cookies/headers; never weaken production protection just because test helpers pass while browsers fail.
- **Pure Bearer-header APIs have a different CSRF threat model than browser session cookies**, yet CSRF should only be disabled when auto-credentials are truly rejected; CORS replaces neither authentication nor CSRF.
- **MockMvc must actually attach the Spring Security filter chain**, and JWT/user mocks do not test login/passwords or JWT signatures.
- **Servlet and WebFlux use different test/filter APIs**; the same two-condition principle applies, but never copy classes/matchers across stacks.
- **Verify security through behavior and side effects**, not status 403 alone: blocked requests must not mutate data, and valid requests must execute only for the right role and resource.
