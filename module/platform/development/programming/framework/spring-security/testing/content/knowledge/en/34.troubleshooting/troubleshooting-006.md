# 302 to the Login Page While the Test Expects 401 by Default

A Spring Security test can fail with a message like `Status expected:<401> but was:<302>`. Usually this is **not a MockMvc bug**. The application is treating the anonymous request like a **browser that should be redirected to the login page**, while the test assumes by default that the endpoint is an **API expected to return `401 Unauthorized`**.

Both responses can be valid depending on the application's HTTP contract:

- For web pages protected by **form login**, a `302 Found` response with `Location: /login` is typically the expected behavior.
- For REST APIs using **HTTP Basic, Bearer JWT, or opaque tokens**, an unauthenticated request should usually receive `401 Unauthorized`, with an appropriate `WWW-Authenticate` header matching the configured mechanism.
- For an **authenticated request lacking permission**, the response is typically `403 Forbidden`; if an unsafe method lacks CSRF, `CsrfFilter` can also return `403` before reaching authorization.

In the **Troubleshooting** chapter of the **SPRING_SECURITY_TESTING** module, we will identify **what generates the 302 status**, why the test expected 401, when to update the **assertion**, and when to fix the **security configuration**. Primary examples use Spring Boot 3.x, Spring Security 6.x, Java 17+, Servlet, and `MockMvc`; later sections compare `WebTestClient`, Reactive, and JWT/OAuth2/OIDC.

## 1. Read the Symptom Before Changing Code

Suppose the test is written as:

```java
@Test
void anonymous_whenReadingReports_isUnauthorized() throws Exception {
    mvc.perform(get("/reports"))
        .andExpect(status().isUnauthorized());
}
```

Yet in reality:

```text
Expected status: 401
Actual status:   302
Location:        /login
```

`status().isUnauthorized()` is **only an assertion**. It does not tell Spring Security to pick HTTP 401, configure an entry point, or turn a web page into an API. `MockMvc` runs the filters and application as configured; if the filter chain chooses to redirect, a 302 result is a signal to verify the route's **contract**.

A quick diagnostic step:

```java
mvc.perform(get("/reports"))
    .andDo(print())
    .andExpect(status().is3xxRedirection())
    .andExpect(redirectedUrl("/login"));
```

Required imports:

```java
import static org.springframework.test.web.servlet.result.MockMvcResultHandlers.print;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
```

In this example, `/login` is the default URL when form login is configured and the app has no custom context path. If the app uses a custom login page, `Location` will differ. **Do not switch the expectation to 302 before confirming the endpoint is truly a form-login web page.**

## 2. Where Does Spring Security Decide Between 302 and 401?

In the Servlet stack, an unauthenticated request to a protected region is typically handled via `ExceptionTranslationFilter` and an appropriate **`AuthenticationEntryPoint`**.

```mermaid
flowchart TD
    A["HTTP request enters SecurityFilterChain"] --> B{"Passes authentication/authorization?"}
    B -->|"Allowed"| C["Controller -> business status"]
    B -->|"Requires authentication"| D["ExceptionTranslationFilter or auth error handler"]
    D --> E{"Selected AuthenticationEntryPoint"}
    E -->|"LoginUrlAuthenticationEntryPoint"| F["302 Location: /login"]
    E -->|"BasicAuthenticationEntryPoint"| G["401 WWW-Authenticate: Basic ..."]
    E -->|"BearerTokenAuthenticationEntryPoint"| H["401 WWW-Authenticate: Bearer ..."]
    E -->|"HttpStatusEntryPoint/custom handler"| I["Status per API contract"]
    B -->|"Authenticated, lacks permission"| J["AccessDeniedHandler -> typically 403"]
    A --> K{"POST/PUT/DELETE rejected by CSRF?"}
    K -->|"Yes"| L["Typically 403 before controller"]
```

This diagram summarizes common cases. Spring Security has multiple filters that can emit authentication errors; not **every** 401/302 response flows through a single call path. Still, `AuthenticationEntryPoint` is the key concept when diagnosing login redirects.

| Component / mechanism | Common scenario | Typical response |
| --- | --- | --- |
| `LoginUrlAuthenticationEntryPoint` | Unauthenticated web page access with `formLogin()` | 302 with `Location` to login page |
| `BasicAuthenticationEntryPoint` | API requiring HTTP Basic, missing/rejected credentials | 401 with `WWW-Authenticate: Basic ...` challenge |
| `BearerTokenAuthenticationEntryPoint` | Resource Server accepting bearer tokens | 401 with `WWW-Authenticate: Bearer ...` |
| `AccessDeniedHandler` | Authenticated, insufficient authority | Usually 403 |
| `CsrfFilter` and access denied handling | POST with missing or invalid CSRF | Usually 403 |
| Business / MVC handler | Controller explicitly redirects after an action | 302/303 per application logic, **not necessarily a login redirect** |

**401 and 403 are not synonymous.** An anonymous request to a protected resource should normally be **prompted to authenticate**; an authenticated user lacking `ROLE_ADMIN` should be **denied authorization**. CSRF is an orthogonal axis: a missing CSRF token can yield 403 even on anonymous requests, preventing a POST test from measuring what you thought.

## 3. Why Does formLogin() Produce 302?

With form login, an application typically wants to send the browser to a page where the user enters credentials. When not logged in, `LoginUrlAuthenticationEntryPoint` issues a **redirect** rather than returning JSON `401`.

Simple web configuration example:

```java
@Bean
SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/public/**").permitAll()
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}
```

In this illustrative setup, an anonymous GET `/reports` typically receives:

```http
HTTP/1.1 302 Found
Location: /login
```

Meanwhile, GET `/login` is served by Spring Security's default generated login page when the application defines no custom login page. A 302 response **does not mean the user logged in successfully**; it only indicates that the interactive authentication flow has begun.

If the app customizes `formLogin(form -> form.loginPage("/sign-in"))`, the redirect points to `/sign-in` when the corresponding route is properly configured. In tests, verify the actual `Location` rather than hardcoding `/login` if the product changed the URL.

### When Both formLogin and httpBasic Are Enabled

Some projects enable both mechanisms on the **same filter chain**:

```java
http
    .formLogin(Customizer.withDefaults())
    .httpBasic(Customizer.withDefaults());
```

Spring Security can select an `AuthenticationEntryPoint` using **request matchers** and **content negotiation**, including the `Accept` header, browser-like requests, or API requests. For example, `Accept: text/html` may be routed to the login page, whereas API clients may receive an HTTP Basic challenge.

Therefore, in a mixed model, looking only at an endpoint name like `/api/...` is not enough. Check **which filter chain matched**, the configured entry points, and specific request headers; do not assume every GET without `Authorization` on that chain always returns 302 or always returns 401.

## 4. Diagnose with a Small Request Instead of Weakening Security

Before changing anything, gather three facts: **status**, **routing headers**, and **entry point configuration**.

```java
MvcResult result = mvc.perform(get("/reports")
        .accept(MediaType.TEXT_HTML))
    .andDo(print())
    .andReturn();

int status = result.getResponse().getStatus();
String location = result.getResponse().getHeader("Location");
String challenge = result.getResponse().getHeader("WWW-Authenticate");

System.out.printf("status=%d; location=%s; challenge=%s%n",
    status,
    location == null ? "<none>" : "<present>",
    challenge == null ? "<none>" : "<present>");
```

Import `org.springframework.http.MediaType` and `org.springframework.test.web.servlet.MvcResult`, along with `get`/`print` as above. Do not print session cookies, access tokens, passwords, `Authorization` headers, or sensitive authentication payloads into CI logs. For local troubleshooting, `andDo(print())` is useful, but restrict output whenever requests carry real credentials.

Interpreting the output:

- **302 + login page Location**: the request likely went through a web entry point. Inspect route/chain and endpoint contract.
- **401 + `WWW-Authenticate: Basic`**: the HTTP Basic entry point most likely handled it.
- **401 + `WWW-Authenticate: Bearer`**: the OAuth2 Resource Server/Bearer entry point most likely handled it.
- **302 to IdP or `/oauth2/authorization/...`**: likely an **OAuth2 login redirect**, not a form-login `/login` redirect.
- **302 to a business URL**: inspect the controller, success handler, and redirect logic; 302 does not prove on its own that the user is unauthenticated.
- **403**: inspect CSRF and authorities before concluding it is an authentication failure.

You can temporarily enable logging in a test environment:

```properties
logging.level.org.springframework.security=DEBUG
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
```

Use detailed logging only in controlled dev/CI environments, and filter out tokens, sessions, and personal data. Log messages help identify which filter chain handled a request, but log formats **should never become brittle assertions** as they can change across Spring Security versions.

## 5. Separating Web and API Contracts: Configuring Two SecurityFilterChains

If the product serves both browsers and APIs, an easily verifiable approach is configuring chains with explicit matchers:

- `/api/**`: illustrative HTTP Basic, returning `401` when Authentication is missing.
- `/web/**`: form login, redirecting `302` to `/login` when unauthenticated.
- `/public/**`: public, no authentication required.

With Spring Boot 3.x, Spring Security 6.x:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Security configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SplitEntryPointSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain apiChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin").hasRole("ADMIN")
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        return http
            // Do not restrict to /web/**: fallback chain also handles
            // GET /login and POST /login created by form login.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .requestMatchers("/web/admin").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .build();
    }
}
```

Here only requests **matching `/api/**`** enter `apiChain` due to `@Order(1)`; remaining requests fall through to the fallback chain. `/login` must flow through the chain containing `formLogin()`, otherwise the default login page and login processing filter will not function properly.

This is an **illustrative configuration**, not a recommendation to replace Bearer JWT with HTTP Basic in production. For a Resource Server, swap the API mechanism to `.oauth2ResourceServer(oauth2 -> oauth2.jwt(...))`, configure the matching decoder/issuer, and preserve the Bearer entry point.

Sample controller:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class EntryPointDemoController {

    @GetMapping("/api/reports")
    String apiReports() {
        return "api-reports";
    }

    @GetMapping("/web/reports")
    String webReports() {
        return "web-reports";
    }

    @GetMapping("/api/admin")
    String apiAdmin() {
        return "api-admin";
    }

    @GetMapping("/web/admin")
    String webAdmin() {
        return "web-admin";
    }

    @PostMapping("/web/reports")
    ResponseEntity<String> createWebReport() {
        return ResponseEntity.status(HttpStatus.CREATED)
            .body("created");
    }

    @GetMapping("/public/ping")
    String ping() {
        return "pong";
    }
}
```

The controller does not return 302 or 401 itself. That decision lives inside Spring Security before an anonymous request is allowed to reach the controller. Thus, tests can verify the **right entry point** independently of business data.

## 6. MockMvc Tests for 302, 401, and 403 with Proper Preconditions

Below is a test suite using the **real `SecurityFilterChain`** in ApplicationContext, avoiding `standaloneSetup` without integrated filters:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.startsWith;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class EntryPointContractTests {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymous_whenReadingWebReports_redirectsToLogin()
            throws Exception {
        mvc.perform(get("/web/reports"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/login"));
    }

    @Test
    void anonymous_whenReadingApiReports_isUnauthorized()
            throws Exception {
        mvc.perform(get("/api/reports"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE, startsWith("Basic ")));
    }

    @Test
    void anonymous_whenOpeningGeneratedLoginPage_isAllowed()
            throws Exception {
        mvc.perform(get("/login"))
            .andExpect(status().isOk());
    }

    @Test
    void authenticatedUser_whenReadingWebReports_isAllowed()
            throws Exception {
        mvc.perform(get("/web/reports")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(content().string("web-reports"));
    }

    @Test
    void authenticatedUser_whenReadingApiReports_isAllowed()
            throws Exception {
        mvc.perform(get("/api/reports")
                .with(user("alice").roles("USER")))
            .andExpect(status().isOk())
            .andExpect(content().string("api-reports"));
    }

    @Test
    void authenticatedUserWithoutAdminRole_whenReadingApiAdmin_isForbidden()
            throws Exception {
        mvc.perform(get("/api/admin")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void authenticatedUserWithoutAdminRole_whenReadingWebAdmin_isForbidden()
            throws Exception {
        mvc.perform(get("/web/admin")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void authenticatedUserWithoutCsrf_whenPostingWebReport_isForbidden()
            throws Exception {
        mvc.perform(post("/web/reports")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void authenticatedUserWithCsrf_whenPostingWebReport_isCreated()
            throws Exception {
        mvc.perform(post("/web/reports")
                .with(user("alice").roles("USER"))
                .with(csrf()))
            .andExpect(status().isCreated())
            .andExpect(content().string("created"));
    }

    @Test
    void anonymous_whenReadingPublicPing_isAllowed()
            throws Exception {
        mvc.perform(get("/public/ping"))
            .andExpect(status().isOk())
            .andExpect(content().string("pong"));
    }
}
```

Interpreting the results accurately:

| Test | Identity and conditions | Expected | Cause |
| --- | --- | --- | --- |
| `anonymous_whenReadingWebReports_redirectsToLogin` | Anonymous GET web | 302 | Form login entry point |
| `anonymous_whenReadingApiReports_isUnauthorized` | Anonymous GET API | 401 + Basic challenge | API HTTP Basic entry point |
| `anonymous_whenOpeningGeneratedLoginPage_isAllowed` | GET login page | 200 | Login page must be accessible |
| `authenticatedUser_whenReadingWebReports_isAllowed` | Valid mock principal | 200 | Authentication present |
| `authenticatedUser_whenReadingApiReports_isAllowed` | Valid mock principal | 200 | API authorization succeeds |
| `authenticatedUserWithoutAdminRole_whenReadingApiAdmin_isForbidden` | Authenticated, missing role | 403 | `hasRole("ADMIN")` |
| `authenticatedUserWithoutAdminRole_whenReadingWebAdmin_isForbidden` | Authenticated, missing role | 403 | Web admin rule |
| `authenticatedUserWithoutCsrf_whenPostingWebReport_isForbidden` | Has user, missing CSRF | 403 | CSRF protects POST method |
| `authenticatedUserWithCsrf_whenPostingWebReport_isCreated` | Has user and CSRF | 201 | Controller allowed to create |
| `anonymous_whenReadingPublicPing_isAllowed` | Anonymous GET public | 200 | `permitAll()` |

**Test scope:** `spring-security-test`'s `.with(user("alice"))` and `.with(csrf())` mock the user and CSRF token inside MockMvc; these tests measure **filter chain decisions** and do not prove that passwords, JWT signatures, or real login flows were verified.

If you want to verify HTTP Basic credentials, add a test using `.with(httpBasic("alice", "correct-password"))` with an actual test `UserDetailsService`/password encoder; do not use `user()` and call it a "password authentication test."

## 7. Test Expects 401 but Receives 302: Where Should You Fix It?

There is no single fix for every case. Determine the **endpoint contract** first:

| Context | Is 302 right? | Resolution |
| --- | --- | --- |
| Private web page where browsers should go to login | **Yes** | Update test to expect redirect and assert `Location` |
| Standard REST API needing 401/challenge when token is absent | **No**, if contract requires 401 | Fix `SecurityFilterChain`/entry point for the API |
| One chain has both form and Basic; test sends `Accept: text/html` | Possibly | Check matcher/content negotiation and send matching client headers |
| API captured by fallback form-login chain due to wrong matcher | Usually **no** | Fix `@Order`, `securityMatcher`, and route scope |
| Request to OAuth2/OIDC endpoint requiring interactive login | 302 may be right | Verify redirect to login/authorization endpoint and session/state |
| Already-logged-in request still gets 302 | Needs investigation | Check whether Authentication actually attached to request and session/cookie validity |
| POST lacking CSRF while test expects redirect/401 | Cannot infer from auth | Supply valid CSRF to measure authentication, or test CSRF separately |
| `@WebMvcTest` loads partial config, unexpected 302 | Likely slice config | Import right security config or use `@SpringBootTest` to measure full chain |
| API returns 302 from a business controller redirect | Not necessarily auth-related | Inspect handler/controller instead of entry point |

If a **web page** is designed to use form login, the test can be written as:

```java
@Test
void anonymous_whenOpeningSettings_redirectsToLogin()
        throws Exception {
    mvc.perform(get("/settings"))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrl("/login"));
}
```

If an **API** is designed to return 401, do not change the test to 302 just to pass CI. Find why the API picked the wrong login entry point: `formLogin()` configured on the API chain, matcher ordering, or exception-handling configuration. After fixing, keep the 401 test and add 200/403 controls.

### Fixing the API Contract Without Breaking Web Login

Placing `apiChain` as in section 5 is one example. If the API uses JWT, configure the matching chain:

```java
@Bean
@Order(1)
SecurityFilterChain jwtApiChain(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .build();
}
```

This **replaces** the Basic API chain in section 5—do not define two `@Order(1)` beans with the same `/api/**` matcher. To start up, configure `JwtDecoder` and matching trust material/issuer. Bearer endpoints typically return 401 with `WWW-Authenticate: Bearer` for tokenless requests instead of redirecting to `/login`.

When an API must return only a status code without a Basic challenge, you can configure an entry point like `HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED)` for the designated matcher. However, if the API follows HTTP Basic or OAuth2 Bearer, **do not strip `WWW-Authenticate`** just to make a test match 401: the challenge is part of the protocol contract.

## 8. Diagnose Filter Chains and Matchers First

When multiple chains exist, Spring Security selects the **first chain matching the request**, ordered by `@Order` or equivalent configuration. Once a chain is chosen, Spring Security **does not automatically run another chain** just because the first chain lacks the expected authentication mechanism.

An easy-to-break configuration example:

```java
@Bean
@Order(1)
SecurityFilterChain webFirst(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/**")
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .build();
}

@Bean
@Order(2)
SecurityFilterChain apiSecond(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(a -> a.anyRequest().authenticated())
        .httpBasic(Customizer.withDefaults())
        .build();
}
```

Here, `webFirst` matches **every path**, including `/api/reports`. `apiSecond` is never selected for `/api/**`. Even though the API chain defines `httpBasic()`, requests still receive a form-login redirect.

Fix: place the **specific** `/api/**` matcher before the **fallback** chain, as in section 5.

Beyond matcher ordering, check:

1. **Servlet path and context path**: Is `/api/reports` actually the path the matcher inspects? Proxies or `spring.mvc.servlet.path` can affect matching.
2. **HTTP method**: `requestMatcher(HttpMethod.GET, "/api/**")` does not cover POST; verify all protected routes.
3. **Public endpoints**: `/login`, OAuth2/OIDC callbacks, static assets, and error pages need proper policies. If redirected to themselves, the app can hit a **redirect loop**.
4. **Filter order**: `ExceptionTranslationFilter`, `AuthorizationFilter`, and authentication filters vary by chain/config.
5. **Custom entry points**: `.exceptionHandling(...)` can override default form/Basic/Bearer behavior.
6. **Test setup**: `@AutoConfigureMockMvc(addFilters = false)` or `MockMvcBuilders.standaloneSetup(...)` do not represent the production filter chain; never "fix" issues by dropping filters.

A reliable testing path is `@SpringBootTest + @AutoConfigureMockMvc` for Servlet integration where `MockMvc` runs Spring Security filters. With `@WebMvcTest`, import only necessary beans and verify exactly which chain is present in the slice. Do not rely on slice defaults to infer production behavior when configurations differ.

## 9. 401, 403, and CSRF: The Next Pitfall After Fixing 302

An anonymous GET test is a great way to isolate authentication because GET normally does not need a CSRF token. When testing POST, however, a request without valid CSRF can be rejected **before reaching authorization rules**.

Example of a misleading test conclusion:

```java
@Test
void anonymous_whenPostingReport_isUnauthorized() throws Exception {
    // Misleading if missing CSRF causes 403 before reaching the login entry point.
    mvc.perform(post("/web/reports"))
        .andExpect(status().isUnauthorized());
}
```

If the goal is to prove **an anonymous request cannot create a report**, there are two distinct checks:

```java
// Verify missing CSRF is blocked.
mvc.perform(post("/web/reports"))
    .andExpect(status().isForbidden());

// Verify unauthenticated handling once CSRF is satisfied.
mvc.perform(post("/web/reports").with(csrf()))
    .andExpect(status().is3xxRedirection())
    .andExpect(redirectedUrl("/login"));
```

For a form-login chain like section 5, those two expectations cleanly illustrate both causes. **Do not conclude that 403 on an anonymous POST without CSRF proves the API enforces role checks**, and do not disable production CSRF just because a test expects 302/401.

In a stateless Resource Server accepting only client-sent `Authorization: Bearer` headers, the CSRF threat model differs. However, if the app uses cookies/sessions where browsers automatically attach credentials, CSRF must be designed and tested explicitly.

## 10. Diagnosing RequestCache, Sessions, and Post-Login Redirects

In form login, beyond the redirect **to** the login page, there is also the redirect **after** successful login back to the originally requested URL. Do not confuse the two signals:

```text
(1) GET /web/reports while anonymous
    -> 302 Location: /login
    -> May save initial request via RequestCache

(2) POST /login with credentials + valid CSRF/session
    -> If authentication succeeds: may 302 back to /web/reports
    -> If authentication fails: typically 302 to /login?error

(3) GET /web/reports with authenticated session
    -> 200 per policy
```

**Status 302 appears when unauthenticated, when login succeeds, and when login fails.** To evaluate a flow, inspect `Location`, session state, and the next endpoint rather than just `is3xxRedirection()`.

With `MockMvc`, `MockHttpSession` can be retained and passed across test steps; over real HTTP, use server-issued session cookies (such as `JSESSIONID` on Servlet) following their real lifecycle. `@WithMockUser` does not create a real HTTP login session for other applications to reuse.

Common causes of unexpected 302s in tests:

- The test assumes a session exists yet invokes MockMvc with a **new request lacking the session**.
- An older session expired or authentication was cleared after logout.
- The redirect URL includes a `contextPath`, scheme, or reverse-proxy host differing from the test's hardcoded string.
- The browser/client follows redirects automatically, causing the test to inspect the final response instead of the initial 302. Configure the client or record the redirect chain to inspect the **original response**.
- A class-level `@WithMockUser` makes an "anonymous test" no longer anonymous; keep fixtures independent.

## 11. OAuth2/OIDC: Not Every Redirect Goes to /login

With `oauth2Login()`, an anonymous request to a login-protected page may redirect through one of these steps:

- A login or client-registration selection page.
- `/oauth2/authorization/{registrationId}` if the app initiates a specific login flow.
- The IdP's authorization endpoint once Spring Security generates an authorization request.

Thus, a `302` in an OAuth2/OIDC client **does not automatically mean a form-login bug**. Configurations with multiple registrations or custom login pages redirect to different URLs. Distinguish **internal** redirects from **IdP** redirects, preserving `state`, session, `redirect_uri`, and PKCE/`nonce` when applicable.

Specifically:

- `oauth2Login()` and `oidcLogin()` in MockMvc simulate post-login Authentication; they **do not** perform authorization code/token exchange or verify ID tokens.
- Tests for real login flows must verify the initial redirect, callback code/state, token exchange, ID token/JWKS/nonce (OIDC), session/cookies, and failure cases.
- Do not attach `oauth2Login()` and use HTTP 200 to claim that the 302 redirect flow to the IdP works.
- If an API is meant to return 401 instead of sending browsers to an IdP, use a dedicated security chain and entry point for the API rather than forcing interactive flows onto API clients.

A good test name is `anonymous_whenOpeningBrowserDashboard_redirectsToOidcLogin()`, rather than `anonymous_whenCallingApi_isUnauthorized()` if what is actually tested is starting browser SSO.

## 12. JWT/Opaque Tokens: WWW-Authenticate Matters as Much as Status

With an OAuth2 Resource Server, `BearerTokenAuthenticationEntryPoint` typically returns 401 with a challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
```

If a token is present yet invalid, the challenge may include `error="invalid_token"` depending on Spring Security configuration. A validated JWT lacking sufficient authority typically leads to 403, potentially with `insufficient_scope` under Bearer-specific handling.

Resource Server HTTP tests should distinguish:

| Request | Typical expectation | Component actually verified |
| --- | --- | --- |
| No Bearer token, protected route | 401 | Authentication entry point |
| Expired/bad signature/wrong issuer token | 401 | `JwtDecoder` and validation when sending a real JWT |
| Opaque token introspected as `active=false` | 401 | Real introspection if hitting test endpoint |
| Valid token lacking scope | 403 | Authorization / authority mapping |
| Valid token with sufficient scope | 200/201/204 | Request permitted and business logic |
| Anonymous browser visiting form-login page | 302 | Web login entry point, **not Resource Server** |

`SecurityMockMvcRequestPostProcessors.jwt()` and `opaqueToken()` **bypass real bearer-token verification** by supplying a mock Authentication. Therefore, to test "invalid-signature JWT returns 401," send a real JWT in `Authorization` so the decoder runs; do not use `.with(jwt())` and claim signatures were checked.

Similarly in Reactive, `mockJwt()`/`mockOpaqueToken()` apply only to mock servers controlled by `WebTestClient`; with `bindToServer()`, requests must carry a real bearer token for the server to verify.

## 13. Reactive WebTestClient: Same Symptom, Different Stack

In Spring WebFlux, `SecurityWebFilterChain` uses reactive authentication entry points and `ServerWebExchange`, rather than Servlet's `HttpServletRequest` or `ExceptionTranslationFilter`. Yet the diagnostic logic remains identical: **web form login can redirect, while Basic/Bearer API authentication typically returns 401**.

Example of a WebFlux application with form login protecting `/web/reports`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveRedirectTroubleshootingTests {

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
    void anonymous_whenOpeningWebPage_redirectsToLogin() {
        client.get().uri("/web/reports")
            .exchange()
            .expectStatus().is3xxRedirection();
    }

    @Test
    void authenticatedUser_whenOpeningWebPage_isAllowed() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .get().uri("/web/reports")
            .exchange()
            .expectStatus().isOk();
    }
}
```

This example assumes the WebFlux app's `SecurityWebFilterChain` has `formLogin()` enabled with an appropriate login URL, and the web controller returns 200. **Do not run this class verbatim inside the Servlet app from section 5** or treat `MockMvc` and `WebTestClient` setups as drop-in replacements. When testing a Reactive Bearer API, build the corresponding chain and assert 401 + challenge on anonymous requests.

You can use:

```java
client.get().uri("/api/reports")
    .exchange()
    .expectStatus().isUnauthorized();
```

**Only expect 401 if the WebFlux API configuration actually selects a Basic/Bearer entry point or an entry point returning 401.** If a form-login chain captures the route, the test will again observe 302 and need matcher analysis just like Servlet.

## 14. Repeatable Diagnostic Workflow for CI

A short workflow that avoids treating symptoms by changing policy:

1. **Verify the request**: method, path, servlet path, context path, `Accept`, `Content-Type`, Authorization header, session/cookie, and CSRF (record safe metadata only).
2. **Inspect the response before editing the test**: status, `Location`, `WWW-Authenticate`, response content type; check whether redirects are followed automatically.
3. **Confirm the test stack**: does `MockMvc` have the real filter chain? Does `@WebMvcTest` slice differ from `@SpringBootTest`? Is `WebTestClient` bound to context or server?
4. **Identify the first matching filter chain**: `@Order`, `securityMatcher`, `/api/**` routes vs. web fallback.
5. **Identify the `AuthenticationEntryPoint`**: form login `LoginUrlAuthenticationEntryPoint`, Basic, Bearer, or custom handler; check content negotiation if multiple mechanisms share one chain.
6. **Separate missing authentication from missing permission**: anonymous GET to measure login behavior, then authenticated under-privileged user for 403.
7. **Isolate CSRF**: when measuring POST authorization, supply valid CSRF; keep a separate test for missing/invalid CSRF.
8. **Check session/login redirects**: distinguish redirect to login, login success, and login failure; do not only assert 302.
9. **Decide what to fix**: if the web contract is redirect, update expectations; if the API contract is 401, fix the chain/entry point instead of editing the test to hide a regression.
10. **Lock down behavior with control tests**: web anonymous -> 302, API anonymous -> 401, under-privileged user -> 403, authorized user -> 200, POST missing CSRF -> 403.
11. **Keep CI readable**: name tests clearly with identity/action/decision, e.g., `anonymous_whenReadingApiReports_isUnauthorized` and `anonymous_whenReadingWebReports_redirectsToLogin`.
12. **Do not print secrets to logs/artifacts**: mask tokens, cookies, and authorization codes; retain only error types and sanitized URLs.

This can be summarized as a decision tree:

```text
Test expects 401 but receives 302
  |
  +-- Is Location the login page?
  |      |
  |      +-- Yes -> Is this route intentionally web/form login?
  |      |            |
  |      |            +-- Yes -> fix assertion: 302 + Location
  |      |            |
  |      |            +-- No  -> check matcher + API AuthenticationEntryPoint
  |      |
  |      +-- No  -> check OAuth2/OIDC redirect, success handler,
  |                   business redirect, or reverse proxy
  |
  +-- Are you testing a POST without CSRF?
  |      |
  |      +-- Yes -> supply CSRF to test login/authorization separately
  |
  +-- Does the request already hold a real session/Authentication?
         |
         +-- No  -> ensure the case is genuinely anonymous
         +-- Yes -> check 403/roles, session restoration, or other filters
```

## 15. Lab Exercises

1. Build a form-login app with protected `GET /web/reports`. Write an anonymous test expecting 401 to observe the failure, use `andDo(print())` to find `Location`, then update the test to the `302 -> /login` contract.
2. In the same app, add an `/api/**` chain using HTTP Basic before the web fallback. Write an anonymous API test expecting 401 and `WWW-Authenticate: Basic`.
3. Reverse the chain order so `/**` precedes `/api/**`. Observe that the API may get redirected to the login page; restore the specific matcher first.
4. Enable both `formLogin()` and `httpBasic()` on one chain in a test environment. Send `Accept: text/html` and `Accept: application/json`; verify the actual entry point for your version/config without guessing.
5. Write `authenticatedUserWithoutAdminRole_whenReadingApiAdmin_isForbidden` and a passing `ROLE_ADMIN` test. Explain why both differ from anonymous 401.
6. POST `/web/reports` anonymously without CSRF. Record the real status, then send `.with(csrf())` to isolate the login redirect branch. Never disable production CSRF just to pass the test.
7. Run a `@WebMvcTest` loading only the controller and compare which security config enters the context against `@SpringBootTest`. Identify why statuses can differ.
8. For OAuth2/OIDC Login, write tests verifying the redirect starting the authorization flow and a callback with an invalid `state`; distinguish pre-login 302 from post-callback failure redirects.
9. For a JWT Resource Server, write two tests: anonymous gets 401 + Bearer challenge, and a signed token with the wrong issuer is rejected with 401 by the decoder. Do not use `jwt()` and claim the issuer was verified.
10. Use `WebTestClient` in a WebFlux form-login app. Compare anonymous 302 with `mockUser("alice")` 200; then use a `bindToServer()` client with real credentials to verify HTTP behavior.
11. Build a CI failure-tracking table with method, route, identity, `Accept`, expected status, actual status, `Location`, and selected chain. For each case, decide whether to fix the test or the security config.

## 16. Takeaways

- **Both 302 to `/login` and 401 can be right**: the decision depends on whether the contract is web form login or API authentication.
- **`status().isUnauthorized()` does not configure Spring Security.** It only asserts the output of the running filter chain.
- **`AuthenticationEntryPoint` is the key**: form login typically redirects, HTTP Basic/Bearer typically return 401; a single chain with multiple mechanisms may use matchers/content negotiation.
- **`SecurityFilterChain` order matters**: the first chain matching the request wins. `/**` before `/api/**` can capture APIs by mistake.
- **302 does not mean logged in.** Inspect `Location`, session state, and subsequent requests; distinguish login redirects, OAuth2 redirects, and business redirects.
- **403 is a different branch from 401/302**, and CSRF can trigger 403 before authentication or authorization is evaluated as expected.
- **Mock authentication is not real HTTP verification.** `@WithMockUser`, `user()`, `jwt()`, and `oauth2Login()` speed up policy tests but do not replace passwords, decoders, or OAuth2/OIDC callbacks.
- **Use separate configurations for web and API when contracts differ**, preserve production protections, and never add `permitAll()` or `.csrf().disable()` just to make a test green.
- **Name tests by identity, action, and decision** so CI immediately highlights regressions in redirects or HTTP statuses.

In **SPRING_SECURITY_TESTING**, the question to ask when a test gets 302 instead of 401 is not "how do I force MockMvc to return 401?", but rather **"which filter chain and entry point is this request hitting, and do callers actually expect a login page or an API response?"** Once you pinpoint those three facts, you can fix the right test or security configuration without accidentally weakening security.
