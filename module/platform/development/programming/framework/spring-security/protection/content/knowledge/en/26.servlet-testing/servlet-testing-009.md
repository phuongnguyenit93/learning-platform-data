# Testing Headers on Success and Error Responses

> **Chapter:** Servlet Testing  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers with Spring Security, including CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.  
> **Focus:** In Spring Security Servlet, test security response headers not only on `200 OK`, but also on `204 No Content`, `302 Redirect`, `400 Bad Request`, `401 Unauthorized`, `403 Forbidden`, `404 Not Found`, and `500 Internal Server Error`. However, header policy depends on the **response owner**: responses passing through `SecurityFilterChain` can be protected by `HeaderWriterFilter`; responses produced by firewalls, Servlet containers, or gateways before the chain can differ.

## 1. Learning Outcomes

After this lesson, learners can:

1. Explain why security headers must be tested on **success responses, redirects, and error responses**.
2. Name headers typically written by default by Spring Security Servlet versus opt-in headers like `Content-Security-Policy`.
3. Distinguish `X-Content-Type-Options`, `X-Frame-Options`, `Cache-Control`, `Strict-Transport-Security`, `Content-Security-Policy`, `Referrer-Policy`, and `Permissions-Policy`.
4. Understand that `HeaderWriterFilter`/`HeaderWriter` writes headers inside the chain and does not guarantee coverage for every edge/container-owned response.
5. Use `MockMvc` to verify headers on 200, 204, 302, 400, 401, 403, 404, and 500 against controlled fixtures.
6. Verify HSTS appears only on requests treated as HTTPS per policy, without treating `secure(true)` as real TLS.
7. Write assertions for header presence, absence, exact values, or security-meaningful directives.
8. Separate CSRF 403, authorization 403, authentication 401/302, and MVC 400/404/500 errors.
9. Know how to test requests blocked before the handler by security filters, MVC-handled errors, and unhandled Servlet `ERROR` dispatches.
10. Distinguish CSP `frame-ancestors` from `X-Frame-Options` and distinguish CORS response headers from CSRF protection.
11. Write tests across diverse `SecurityFilterChain`s, including static resources, error pages, APIs, and browsers.
12. Diagnose cases where firewalls, WAFs, reverse proxies, or Servlet containers return responses before the header writer.
13. Analyze `Cache-Control` for private data, CSRF tokens/sessions, and static assets.
14. Verify security header behavior after login/logout, redirects, HTTP response commits, error mapping, and CORS.
15. Determine when HTTP/container/ingress/browser integration beyond MockMvc is needed.

## 2. Why Must Headers Be Tested Even When Requests Fail?

Suppose an application serves these requests:

| Request | Status per App | Expected Response Owner |
|---|---:|---|
| GET public page | 200 | MVC inside security chain |
| POST profile update with CSRF | 204 | MVC inside security chain |
| Unauthenticated access to private page | 302 to login | Authentication entry point |
| Unauthenticated API call | 401 | Authentication entry point |
| POST missing CSRF token | 403 | CSRF denial |
| USER accesses admin with valid CSRF | 403 | Authorization denial |
| JSON/form with invalid parameters | 400 | MVC binding/validation |
| Resource without a handler | 404 | MVC or container error handling |
| Controller returns controlled 500 | 500 | MVC response |
| WAF blocks request | 403 | Gateway before app |
| HTTP parser/container rejects | 400 or exception | Container before security chain |

If browsers receive an HTML error page lacking CSP while normal pages have it, script/frame injection surfaces on error pages can be overlooked. A 403 response containing personal data must also avoid shared caching. Conversely, a 200 status with proper headers does not prove all failure paths are safe.

### 2.1. Not Every Header Needs to Appear on Every Response

| Header | Purpose | Testing Notes |
|---|---|---|
| `Content-Security-Policy` | Browser restricts scripts/styles/frames | Requires opt-in and directive evaluation, not just presence |
| `X-Content-Type-Options: nosniff` | Restricts MIME sniffing | Assert `nosniff`, while `Content-Type` must still be right |
| `X-Frame-Options` | Mitigates framing/clickjacking | Check `DENY`/`SAMEORIGIN` per policy |
| `Strict-Transport-Security` | Browser remembers HTTPS for the host | Usually HTTPS-only; test value and scope |
| `Cache-Control` | Prevents caching sensitive data | For private/user-specific responses, usually requires `no-store` |
| `Referrer-Policy` | Limits URL info sent via `Referer` | Never assume it is enabled by default |
| `Permissions-Policy` | Restricts browser features | Assert only when explicitly configured |
| `Access-Control-Allow-Origin` | Browser CORS policy | Not a default header on every request |
| `Set-Cookie` | Cookie/session management | Not needed on every response; requires proper flags |

Do not treat `X-XSS-Protection` as a modern XSS-defense criterion: behavior varies across versions/browsers, whereas output escaping and a proper CSP are far more meaningful.

### 2.2. Header Presence Does Not Mean a Useful Policy

A CSP like `default-src *` or full of `unsafe-inline` exemptions can significantly widen attack surfaces. A `Cache-Control: public` header on an account response is hazardous even though the header exists. An HSTS `max-age=0` does not enforce long-term HTTPS.

**Verify names, values, and context**, not just header counts.

## 3. `HeaderWriterFilter` and Response Ownership

```mermaid
flowchart TD
    REQ["HTTP request"] --> EDGE{"Gateway/WAF/Servlet parser"}
    EDGE -- "Returns 4xx/5xx itself" --> EDGEERR["Edge/container response"]
    EDGE -- "Forwards request" --> FIREWALL["HttpFirewall + FilterChainProxy"]
    FIREWALL -- "Rejects before chain" --> FERR["RequestRejectedHandler / error response"]
    FIREWALL -- "Selects chain" --> HWF["HeaderWriterFilter + Security filters"]
    HWF --> CHECK{"AuthN / CSRF / AuthZ?"}
    CHECK -- "Denies" --> SERR["302/401/403 security response"]
    CHECK -- "Permits" --> MVC["DispatcherServlet"]
    MVC --> HANDLED["2xx/3xx/handled 4xx/500"]
    MVC --> ERROR["Unhandled exception / ERROR dispatch"]
    HANDLED --> HWFOUT["Chain header writers and commit"]
    SERR --> HWFOUT
    ERROR --> ERROROUT["Container error pipeline: test separately"]
    HWFOUT --> FINAL["Final response"]
    ERROROUT --> FINAL
    EDGEERR --> FINAL
    FERR --> FINAL
```

This diagram highlights **decision points** rather than guaranteeing an exact filter order across all versions/custom chains.

### 3.1. What Does `HeaderWriterFilter` Do?

`HeaderWriterFilter` invokes configured `HeaderWriter`s to add headers to responses for requests passing through the chain. Headers may be written upon response commit or upon filter completion depending on implementation. Thus many 2xx, 3xx, and 4xx application responses share the same policy, yet you cannot assume every HTTP response passes through the header writer.

### 3.2. Do Not Confuse Security Error Responses with MVC Exceptions

`ExceptionTranslationFilter` translates certain authentication/authorization exceptions into entry-point or access-denied responses; the CSRF filter can also reject before the controller. `@RestControllerAdvice` mainly handles exceptions thrown inside MVC, not every `RequestRejectedException`/firewall/gateway 403.

### 3.3. Response Commit Is a Critical Boundary

Once a Servlet response commits headers/body, downstream handlers cannot alter headers as if uncommitted. Filter wrappers and error dispatches can change where responses are written; thus final edge/container responses must be verified via HTTP tests, not solely from configured `HeaderWriter` lists.

## 4. Default Security Response Headers: Know Before Asserting

In modern Spring Security Servlet with header defaults enabled, common headers include:

| Header | Typical Value/Condition | Meaning |
|---|---|---|
| `Cache-Control` | Contains `no-cache, no-store, max-age=0, must-revalidate` | Prevents caching sensitive data by default |
| `Pragma` | `no-cache` | Legacy caching compatibility |
| `Expires` | `0` | Legacy caching restriction |
| `X-Content-Type-Options` | `nosniff` | Prevents unwanted MIME sniffing |
| `X-Frame-Options` | `DENY` | Restricts framing |
| `Strict-Transport-Security` | On secure requests | Browser HSTS |
| `X-XSS-Protection` | May be `0` or configured otherwise | Not a primary XSS defense |

Never assume Spring Security automatically emits `Content-Security-Policy`, `Referrer-Policy`, or `Permissions-Policy` for every app. Configure them appropriately and check per version.

### 4.1. `Cache-Control`: Check Directives Rather Than Exact String Order

For HTML/APIs holding account info, tokens, or user-specific data, `no-store` is usually needed. Directive order inside a header can vary or be augmented by gateways; tests should check `no-store` presence unless an API contract demands an exact string.

### 4.2. HSTS Is More Than Whether a Header Exists

`Strict-Transport-Security: max-age=...; includeSubDomains` affects subsequent visits. `includeSubDomains`/`preload` require evaluating every host/subdomain and TLS setup; never copy them blindly from another test. `secure(true)` in MockMvc simulates `isSecure()`, not real HTTPS.

### 4.3. Never Assume One CSP Fits Every Frontend

SPAs, server-rendered templates, and login pages have different script/style/font/CDN/frame needs. The CSP in this lesson is a simplified illustration; production needs nonces/hashes/trusted types/`connect-src`/`frame-ancestors` tailored to the threat model—never loosen `unsafe-inline` just to make UI run.

## 5. Dependencies and MockMvc Filter Integration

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

Or Maven (with Spring Boot dependency management):

```xml
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Examples use Java 17+/Spring Boot 3+/Spring Security Servlet 6+ common conventions. When upgrading, check compatible `spring-security-test` versions and official defaults/DSLs.

### 5.1. Boot MockMvc in the Spring Context

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityHeadersContractTest {

    @Autowired
    MockMvc mvc;
}
```

In supported Boot configurations, `@AutoConfigureMockMvc` normally adds filters to MockMvc (`addFilters=true` by default). However, URLs may enter a different chain if the app has multiple `SecurityFilterChain` beans.

### 5.2. Manually Building MockMvc Must Attach Spring Security

```java
@SpringBootTest
class ExplicitSpringSecurityMockMvcTest {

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

### 5.3. Never Test Security Headers with Filters Disabled

```java
// Unsuitable for verifying HeaderWriterFilter:
@AutoConfigureMockMvc(addFilters = false)
```

```java
// Standalone controller lacks a security chain by default:
MockMvc mvc = MockMvcBuilders
    .standaloneSetup(controller)
    .build();
```

Headers set manually by a controller can make assertions pass even when Spring Security filters are not running. Also verify CSRF/authorization canaries and the selected chain to prove tests traverse the right filter path.
## 6. Configuring a Servlet SecurityFilterChain with CSP and Referrer-Policy

This lesson uses a browser `SecurityFilterChain` with form-login and default CSRF; it configures explicit CSP/referrer so tests verify real behavior rather than assuming the framework generates CSP for every app.

```java
package example.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.HttpStatusEntryPoint;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

@Configuration
@EnableWebSecurity
public class SecurityHeadersConfig {

    @Bean
    SecurityFilterChain browser(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET,
                    "/demo/ok",
                    "/demo/redirect",
                    "/demo/bad-request",
                    "/demo/server-error",
                    "/demo/needs-id",
                    "/login").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .exceptionHandling(ex -> ex
                .defaultAuthenticationEntryPointFor(
                    new HttpStatusEntryPoint(
                        HttpStatus.UNAUTHORIZED),
                    new AntPathRequestMatcher("/api/**")))
            .csrf(Customizer.withDefaults())
            .formLogin(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'self'; " +
                        "object-src 'none'; " +
                        "base-uri 'self'; " +
                        "frame-ancestors 'none'"))
                .referrerPolicy(referrer -> referrer
                    .policy(
                        ReferrerPolicyHeaderWriter.ReferrerPolicy
                            .STRICT_ORIGIN_WHEN_CROSS_ORIGIN)))
            .build();
    }
}
```

Design notes:

- CSP is configured via `contentSecurityPolicy(...)`; without it, tests asserting CSP rightly fail because the framework does not enable CSP by default.
- `Referrer-Policy` is also explicitly enabled via `referrerPolicy(...)`; do not require that assertion on an app that has not configured it.
- Other default writers generally remain active unless `defaultsDisabled()` or disabled writers are used.
- `HttpStatusEntryPoint(UNAUTHORIZED)` illustrates returning 401 for unauthenticated requests under `/api/**`, while the form-login entry point redirects 302 for browser URLs.
- The example uses **one chain** to minimize fixtures; it is **not** a JWT-only API blueprint, since endpoint credential models still follow the overall policy.
- `POST /demo/update` and `POST /admin/settings` require CSRF tokens by default.
- Real browsers and APIs may need **multiple chains**, separating login/cookies from stateless Bearer; multi-chain header testing is analyzed later.

### 6.1. Why Not Manually Declare Every Header in Controllers?

Security response headers are a cross-cutting policy across endpoints and statuses; placing them in the security chain avoids forgetting headers on 401/403 or 302 errors. Controllers can still add response-specific headers like `Location`, `Content-Type`, or custom cache policies; verify against conflicting header values.

### 6.2. Caution About CSP

The example CSP fits simple HTML/JSON. Apps with scripts, styles, frames, WebSockets, fonts, or CDNs need tailored directives. Never fix CSP-blocked UIs by blindly opening `unsafe-inline`/`*`. Use CSP nonces/hashes, report-only rollout phases, and separate browser DevTools checks.

### 6.3. Caution About `HeaderWriterFilter` and Exception Mapping

Header writers protect 403s from security filters and 500s returned directly by controllers. Yet if an exception propagates through the Servlet filter chain or triggers a container `ERROR` dispatch, the final response can differ; verify with HTTP integration tests rather than inferring from config alone.

## 7. Controller Fixture Producing 200/204/302/400/500

A simple controller lets us test headers without entangling database/service logic:

```java
package example.web;

import java.net.URI;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
class HeaderDemoController {

    @GetMapping("/demo/ok")
    ResponseEntity<Map<String, String>> ok() {
        return ResponseEntity.ok(
            Map.of("message", "ok"));
    }

    @GetMapping("/demo/redirect")
    ResponseEntity<Void> redirect() {
        return ResponseEntity.status(HttpStatus.FOUND)
            .location(URI.create("/demo/ok"))
            .build();
    }

    @GetMapping("/demo/bad-request")
    ResponseEntity<Map<String, String>> badRequest() {
        return ResponseEntity.badRequest()
            .body(Map.of("error", "bad_input"));
    }

    @GetMapping("/demo/server-error")
    ResponseEntity<Map<String, String>> serverError() {
        // Explicit 500 from controller; not an ERROR dispatch.
        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(Map.of("error", "internal_error"));
    }

    @GetMapping("/demo/needs-id")
    ResponseEntity<Map<String, Long>> needsId(
            @RequestParam("id") long id) {
        return ResponseEntity.ok(
            Map.of("id", id));
    }

    @GetMapping("/account")
    ResponseEntity<String> account() {
        return ResponseEntity.ok("account");
    }

    @GetMapping("/api/private")
    ResponseEntity<String> apiPrivate() {
        return ResponseEntity.ok("private");
    }

    @PostMapping("/demo/update")
    ResponseEntity<Void> update(
            @RequestParam("name") String name) {
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/admin/settings")
    ResponseEntity<Void> adminUpdate(
            @RequestParam("theme") String theme) {
        return ResponseEntity.noContent().build();
    }
}
```

`/demo/server-error` intentionally returns 500 via `ResponseEntity`, meaning Spring MVC produces a normal response. An unhandled exception or container error page follows a **different** path not covered by this test.

### 7.1. Ensure Auth Does Not Mask 404/400 in Tests

In Section 6's config, `GET /demo/needs-id` is public so missing its parameter reaches MVC and returns 400. For unmapped `GET /demo/not-mapped` which requires authentication by default, tests must use `with(user(...))` to reach MVC 404 instead of receiving a login redirect.

### 7.2. Do Not Forget CSRF on Valid POSTs

`POST /demo/update` is a private endpoint; a user with the right role lacking CSRF gets 403. Add `with(csrf())` only on the positive 204 test; keep a negative 403 test to prove the filter runs.

### 7.3. 302 Redirect Responses Also Need Policies

The redirect controller returns `Location: /demo/ok`; browser form-login redirects produce `Location: /login` or another URL per config. Verify security headers on both if responses traverse the same chain; evaluate CORS, caching, and cookies per request context.

## 8. Response Owner Matrix and Test Expectations

| Request | Auth / CSRF | Status per Fixture | Layer Producing Response |
|---|---|---:|---|
| `GET /demo/ok` | Anonymous public | 200 | MVC |
| `POST /demo/update` | USER + valid CSRF | 204 | MVC |
| `GET /demo/redirect` | Anonymous public | 302 | MVC redirect |
| `GET /account` | Anonymous | 302 login | Form-login entry point |
| `GET /api/private` | Anonymous | 401 | API-specific entry point |
| `POST /demo/update` | USER, missing CSRF | 403 | `CsrfFilter` |
| `POST /admin/settings` | USER + valid CSRF | 403 | Authorization |
| `GET /demo/bad-request` | Anonymous public | 400 | MVC explicit 400 |
| `GET /demo/needs-id` | Anonymous missing param | 400 | MVC argument resolver |
| `GET /demo/not-mapped` | USER | 404 | MVC no handler |
| `GET /demo/server-error` | Anonymous public | 500 | MVC explicit 500 |
| `GET /demo/crash` | May throw exception | 500 in Servlet container or exception propagates in MockMvc | Error dispatch/exception handling needs separate test |
| Malformed path/TRACE | Any | 400/403/exception | Firewall/parser may block before chain |
| Gateway WAF rule | Any | 403/502 per edge | Gateway/proxy |

### 8.1. Never Treat This Table as Every Spring App's Default Contract

Form login, API entry points, MVC advice, unmatched route statuses, and error dispatches can all be customized. Assertions in this lesson assume the configured fixture; adapt to your real application rather than copying statuses from another stack.

### 8.2. Header Differences by Status Are Expected

`Location` appears only on redirects; `WWW-Authenticate` depends on Basic/Bearer entry points and is absent in the `HttpStatusEntryPoint(401)` example. `Access-Control-Allow-Origin` belongs to CORS, not every default response. `Content-Type` may be absent on 204 or redirects, so never assert JSON content type across all statuses.

## 9. Testing Default Headers on 200 OK

Example using `@SpringBootTest` + `@AutoConfigureMockMvc` and Section 6's config:

```java
@Test
void okResponseContainsCoreSecurityHeaders()
        throws Exception {
    mvc.perform(get("/demo/ok"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "X-Frame-Options", "DENY"))
        .andExpect(header().string(
            "Cache-Control", containsString("no-store")))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("object-src 'none'")))
        .andExpect(header().string(
            "Referrer-Policy",
            "strict-origin-when-cross-origin"));
}
```

Imports:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

This tests the header writer on a success response; it **does not** prove HEAD/304/error pages share identical `Content-Type`/`Cache-Control`. Policy values will differ when an app intentionally permits iframes or applies different CSPs to HTML vs. static resources.

### 9.1. Test Key CSP Directives Directly

```java
mvc.perform(get("/demo/ok"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("frame-ancestors 'none'")))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("base-uri 'self'")));
```

`header().exists("Content-Security-Policy")` alone passes even if someone changes the policy to `default-src *`, so assert meaningful directives per your threat model.

### 9.2. Avoid Hardcoding Unverified Version Defaults

You can assert `X-Content-Type-Options: nosniff`/`X-Frame-Options: DENY` for the current fixture; for apps customizing frame options or disabling defaults, match the actual policy. `X-XSS-Protection` should not be a primary XSS criterion in modern apps.

## 10. POST 204 No Content Still Carries Security Headers

A successful mutation returning no body still carries security headers:

```java
@Test
void noContentPostHasSecurityHeaders()
        throws Exception {
    mvc.perform(post("/demo/update")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .param("name", "Alice"))
        .andExpect(status().isNoContent())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "X-Frame-Options", "DENY"))
        .andExpect(header().string(
            "Cache-Control", containsString("no-store")))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("object-src 'none'")));
}
```

A 204 success does not mean the response body is JSON; many controllers omit `Content-Type`. Never mechanically assert `content().contentType(MediaType.APPLICATION_JSON)` on `204 No Content`.

### 10.1. A CSRF Token Is a Request Requirement, Not a Mandatory Response Header

`with(csrf())` adds a submitted token to the test request. Spring Security **does not** have to add `X-CSRF-TOKEN` to every response by default. If the frontend fetches tokens via cookies/endpoints, that is a separate protocol; do not assert `X-CSRF-TOKEN` on every 204 response when not configured.

### 10.2. Negative Control: Missing CSRF Must Not Return 204

```java
mvc.perform(post("/demo/update")
        .with(user("alice").roles("USER"))
        .param("name", "Alice"))
    .andExpect(status().isForbidden());
```

Do not test only success headers; this canary ensures the CSRF filter is active. Blocked requests can still carry security headers, tested separately in the 403 section.

## 11. Shared Helper to Assert Chain Header Invariants

When multiple statuses share the same core policy, create a helper so new tests never omit a header:

```java
static void assertBrowserSecurityHeaders(
        MvcResult result) {
    MockHttpServletResponse response =
        result.getResponse();

    assertEquals("nosniff",
        response.getHeader("X-Content-Type-Options"));
    assertEquals("DENY",
        response.getHeader("X-Frame-Options"));

    String cache =
        response.getHeader("Cache-Control");
    assertNotNull(cache);
    assertTrue(cache.contains("no-store"));

    String csp =
        response.getHeader("Content-Security-Policy");
    assertNotNull(csp);
    assertTrue(csp.contains("object-src 'none'"));
    assertTrue(csp.contains("frame-ancestors 'none'"));

    assertEquals("strict-origin-when-cross-origin",
        response.getHeader("Referrer-Policy"));
}
```

Imports:

```java
import org.springframework.test.web.servlet.MvcResult;
import org.springframework.mock.web.MockHttpServletResponse;
import static org.junit.jupiter.api.Assertions.*;
```

Usage with MockMvc:

```java
mvc.perform(get("/demo/ok"))
    .andExpect(status().isOk())
    .andExpect(
        SecurityHeadersContractTest
            ::assertBrowserSecurityHeaders);
```

This uses `ResultMatcher` syntax via a method reference accepting `MvcResult`. In real projects, place the helper in a test support class or use `andExpectAll(...)` depending on Spring Test version.

### 11.1. Never Create a "Every Response Always Has All Headers" Helper

This helper applies to **browser responses belonging to the defined chain/config**. Never apply it unconditionally to gateway 403s, HTTP 304s, cached static assets, CORS preflights, or a chain with a different CSP. When policies differ, create named policy helpers rather than one vague "god assertion".

### 11.2. Asserting Policies Before Status Makes Failures Harder to Read

Assert status first, headers second. If a controller returns 302 instead of 200 because login is missing, the root cause is far clearer when the status failure appears first.
## 12. 302 Redirects: Headers on Login and Controller Redirects

There are at least two common redirect sources:

1. `GET /demo/redirect` returning `302 Location: /demo/ok` from MVC.
2. Anonymous `GET /account` leading to `302 Location: /login` from Spring Security's form-login entry point.

Both are handled in the sample browser chain and should share the appropriate security header policy.

### 12.1. Controller-Returned Redirects

```java
@Test
void mvcRedirectKeepsSecurityHeaders()
        throws Exception {
    mvc.perform(get("/demo/redirect"))
        .andExpect(status().isFound())
        .andExpect(header().string(
            "Location", "/demo/ok"))
        .andExpect(
            SecurityHeadersContractTest
                ::assertBrowserSecurityHeaders);
}
```

`Location` is a response-specific header, not from the security header writer. Redirects may or may not have a body/`Content-Type`; do not assert `application/json` on 302s.

### 12.2. Authentication Entry-Point Redirects

```java
@Test
void anonymousBrowserRedirectHasCoreHeaders()
        throws Exception {
    mvc.perform(get("/account"))
        .andExpect(status().is3xxRedirection())
        .andExpect(redirectedUrlPattern("**/login"))
        .andExpect(
            SecurityHeadersContractTest
                ::assertBrowserSecurityHeaders);
}
```

Precondition: form login is enabled, `/account` is protected, and no custom entry point returns JSON 401 instead of redirecting. If an API chain is selected instead, 302 would be a policy bug rather than a valid test requirement.

### 12.3. Redirect URLs Can Be Sensitive

A redirect with full CSP/HSTS can still suffer from open redirect or token leakage in `Location`. Test redirect host allowlists, reject untrusted `redirect_uri` values, and avoid embedding CSRF/JWT/session tokens in query strings. Security response headers **never replace URL validation**.

### 12.4. Do Not Follow Redirects When Inspecting the Intermediate Response

An HTTP client/browser may automatically follow 302 and show only the destination page's headers; MockMvc does not auto-follow redirects in `perform(...)`. When checking redirect security headers, assert on the **initial 302 response**, then issue a separate request if checking the login/target page.

## 13. 401 Unauthorized: Headers from Authentication Entry Points

With Section 6's config, anonymous `GET /api/private` maps to `HttpStatusEntryPoint(HttpStatus.UNAUTHORIZED)`. Test:

```java
@Test
void unauthorizedApiResponseRetainsSecurityHeaders()
        throws Exception {
    mvc.perform(get("/api/private"))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "Cache-Control", containsString("no-store")))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("frame-ancestors 'none'")));
}
```

This tests header behavior on an entry-point 401; no CSRF is needed because GET is safe.

### 13.1. `WWW-Authenticate` Depends on the Entry Point

A simple `HttpStatusEntryPoint(401)` does not emit a Basic/Bearer challenge. If an API uses OAuth2 Resource Server JWT, unauthenticated 401s usually carry `WWW-Authenticate: Bearer ...` per entry point; if using Basic, `WWW-Authenticate: Basic ...`. This is a **protocol authentication header**, not one of the CSP/cache headers.

A test dedicated to a Bearer API can do:

```java
mvc.perform(get("/api/private"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        "WWW-Authenticate", containsString("Bearer")));
```

**Precondition:** Apply this assertion only after replacing the fixture with a real Resource Server/Bearer entry point and configuring `JwtDecoder`. Do not apply it to Section 6's `HttpStatusEntryPoint` example.

### 13.2. 401 Differs from 403

401 typically indicates missing or invalid credentials, while 403 indicates an authenticated principal lacking permission, or a CSRF/CORS/business denial. Both responses can share CSP/nosniff/cache policies while differing in status code and rejecting source; test both.

### 13.3. Never Expose Sensitive Data in 401 Bodies

CSP and cache headers do not scrub data already sent; 401 bodies must not leak passwords/tokens, internal authentication state, or stack traces. Test error envelopes/redaction separately if the API defines a JSON error contract.

## 14. Missing-CSRF 403: Security Filter Rejects Before the Controller

`POST /demo/update` missing a token despite an authenticated user:

```java
@Test
void csrfForbiddenResponseRetainsCoreHeaders()
        throws Exception {
    mvc.perform(post("/demo/update")
            .with(user("alice").roles("USER"))
            .param("name", "Alice"))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "X-Frame-Options", "DENY"))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("object-src 'none'")))
        .andExpect(header().string(
            "Cache-Control", containsString("no-store")));
}
```

When `CsrfFilter` rejects, the `/demo/update` controller does not run. An `@RestControllerAdvice` written for MVC exceptions will not generate the error body for this response. Testing headers on the CSRF denial path catches disabled header writers or wrong chain selection.

### 14.1. Valid-CSRF Counterpart

```java
mvc.perform(post("/demo/update")
        .with(user("alice").roles("USER"))
        .with(csrf())
        .param("name", "Alice"))
    .andExpect(status().isNoContent());
```

If both missing-token and valid-token requests return 403, suspect role errors, controller bugs, or request handler issues. If missing-token returns 204, filters may not be running or CSRF is disabled. A bare 403 status does not prove the right failure owner.

### 14.2. Invalid Tokens Also Return 403

```java
mvc.perform(post("/demo/update")
        .with(user("alice").roles("USER"))
        .with(csrf().useInvalidToken())
        .param("name", "Alice"))
    .andExpect(status().isForbidden());
```

Missing differs from invalid; never assume `MissingCsrfTokenException` and `InvalidCsrfTokenException` map identically across every version/custom repository. Header policies normally should not differ across those two denial reasons.

### 14.3. Browsers May Hide Error Bodies When CORS Fails

If a cross-origin SPA makes an unsafe call and the actual 403 lacks a matching `Access-Control-Allow-Origin`, DevTools/JavaScript may see a CORS error instead of reading the 403 body. That is separate from response CSP/nosniff/cache; never "fix" it by disabling CSRF.

## 15. Missing-Role 403: Still Uses the Chain's Header Policy

`POST /admin/settings` with Alice holding role USER and valid CSRF passes the CSRF filter and is then rejected by authorization because of `hasRole("ADMIN")`:

```java
@Test
void accessDeniedResponseStillHasHeaders()
        throws Exception {
    mvc.perform(post("/admin/settings")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .param("theme", "dark"))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "X-Frame-Options", "DENY"))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("frame-ancestors 'none'")));
}
```

### 15.1. Two 403s Do Not Prove the Same Layer

```java
// CSRF denial even though ADMIN has sufficient role:
mvc.perform(post("/admin/settings")
        .with(user("root").roles("ADMIN"))
        .param("theme", "dark"))
    .andExpect(status().isForbidden());

// Role denial once CSRF is valid:
mvc.perform(post("/admin/settings")
        .with(user("alice").roles("USER"))
        .with(csrf())
        .param("theme", "dark"))
    .andExpect(status().isForbidden());

// Both conditions satisfied:
mvc.perform(post("/admin/settings")
        .with(user("root").roles("ADMIN"))
        .with(csrf())
        .param("theme", "dark"))
    .andExpect(status().isNoContent());
```

Header tests should cover both failure owners alongside the positive admin case proving the controller exists and no policy unconditionally returns 403.

### 15.2. Custom `AccessDeniedHandler` Can Write a Different Response

If the app uses a custom `AccessDeniedHandler` returning a JSON error body, also check `Content-Type`/error codes and verify headers are not overwritten. Handlers must not carelessly call `response.reset()` after security headers were written; test actual commit/dispatch behavior.

## 16. MVC 400 Bad Request: Error Responses Need Headers Too

Controller `GET /demo/bad-request` intentionally returns a 400:

```java
@Test
void explicitBadRequestContainsHeaders()
        throws Exception {
    mvc.perform(get("/demo/bad-request"))
        .andExpect(status().isBadRequest())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "Cache-Control", containsString("no-store")))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("object-src 'none'")));
}
```

This does not prove every `400` from Servlet parsers/firewalls also carries CSP. The test measures an **MVC-owned 400** once the request has entered the security chain.

### 16.1. 400 from a Missing `@RequestParam`

```java
@Test
void bindingErrorBadRequestKeepsHeaders()
        throws Exception {
    mvc.perform(get("/demo/needs-id"))
        .andExpect(status().isBadRequest())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "Cache-Control", containsString("no-store")));
}
```

Because GET is safe under the CSRF matcher and the public path is `permitAll`, the failure arises from MVC parameter resolution. On a private endpoint when anonymous, the response would be 302/401 before reaching MVC.

### 16.2. Invalid Input Errors Must Not Leak Secrets

400 responses should return error codes/messages without leaking tokens, internal database column/schema names, or private request bodies. Security headers do not redact bodies automatically. With `@Valid`/validation advice, check JSON envelopes and headers per response contract.

## 17. 404 Not Found: Unmapped Routes Can Still Enter the Chain

An authenticated GET matching no controller:

```java
@Test
void mvcNotFoundCanRetainHeaders()
        throws Exception {
    mvc.perform(get("/demo/not-mapped")
            .with(user("alice").roles("USER")))
        .andExpect(status().isNotFound())
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("object-src 'none'")));
}
```

Depending on Spring MVC static resource mappings/error resolvers, a 404 may come from MVC handler mapping or the static-resource resolver; the request still traverses the security chain if selected. A 404 returned by a CDN proxy **will not** necessarily share those headers.

### 17.1. Anonymous GET to an Unmapped Route Can Redirect to Login

```java
mvc.perform(get("/demo/not-mapped"))
    .andExpect(status().is3xxRedirection());
```

Because the browser config specifies `anyRequest().authenticated()`, security requires login before MVC determines no route exists. To test 404, supply an authenticated principal or configure matching policies for unknown paths.

### 17.2. Never Bypass the Security Chain Just to Use 404 to Hide Authorization

An app may intentionally return 404 instead of 403 to avoid revealing resource existence, yet authorization must still run inside the chain/service. Never use `web.ignoring()` and return 404 from a controller as a substitute for security policies.

### 17.3. Clients Must Not Cache Errors Containing Private Data

A 404 error page containing personalized hints, request IDs, or usernames may need `Cache-Control: no-store`. A purely generic static 404 at a CDN may have its own caching strategy; evaluate privacy and response ownership rather than blindly applying one global value.

## 18. 500 Returned Directly from Controller: Has Headers, Yet Does Not Test Unhandled Exceptions

For `GET /demo/server-error` returning `ResponseEntity.status(500)`:

```java
@Test
void controllerGenerated500KeepsSecurityHeaders()
        throws Exception {
    mvc.perform(get("/demo/server-error"))
        .andExpect(status().isInternalServerError())
        .andExpect(content().contentTypeCompatibleWith(
            MediaType.APPLICATION_JSON))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"))
        .andExpect(header().string(
            "Cache-Control", containsString("no-store")))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("object-src 'none'")));
}
```

This is a case of an **explicit MVC-produced 500**, where the request enters the security chain and returns through normal filter processing. It is not equivalent to:

- An unhandled `NullPointerException`.
- An exception thrown in a filter before `HeaderWriterFilter`.
- `sendError(500)` triggering a container `ERROR` dispatch.
- Dropped connections/partially committed responses.
- A gateway returning 502/503 on upstream failure.

### 18.1. Why Can MockMvc Throw an Exception Instead of Returning a 500 `MvcResult`?

With a simple controller:

```java
@GetMapping("/demo/crash")
String crash() {
    throw new IllegalStateException(
        "simulated failure");
}
```

Without `@ControllerAdvice` or an exception resolver, `mvc.perform(get("/demo/crash"))` can throw a `ServletException`/root exception directly to the test instead of producing a 500 response through a Servlet container error page as over the network. Never assert `status().isInternalServerError()` on an unhandled exception without knowing your MockMvc error-handling behavior.

### 18.2. Testing Real 500s Through an HTTP Server

Use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with an embedded Servlet container, send a real HTTP request to the throwing endpoint, and inspect final status/headers/cache/body. This tests the HTTP error pipeline that explicit MockMvc 500s miss; behind a gateway, add staging ingress tests too.

## 19. 401/403/404/500: When Are Different Header Policies Needed?

Responses can share CSP/nosniff/frame policies while differing in response-specific details:

| Status | Response-Specific Headers to Consider | Do Not Assume |
|---|---|---|
| 200 HTML | CSP, `Content-Type`, cache by sensitivity | `Set-Cookie` on every request |
| 204 | CSP/nosniff if written by chain; no body | JSON `Content-Type` always present |
| 302 | `Location`, login cookies/session, CSP/cache policy | 302 body is JSON |
| 400 | `Content-Type` and error envelope, `no-store` if private | Controller headers on every parser error |
| 401 | `WWW-Authenticate` per authentication scheme | Every 401 is a Bearer challenge |
| 403 | `no-store`, CSP on browser pages, CORS error mapping if applicable | Every 403 is from `CsrfFilter` |
| 404 | Cache policy per route/data | Every CDN 404 gets Spring Security headers |
| 500 | `no-store`, generic body, trace redaction | Every container/gateway 500 passes through MVC |

### 19.1. CORS Headers Can Cause Browsers to Mask Statuses

When a cross-origin SPA performs an unsafe request, backend 401/403 responses may be surfaced to JavaScript as CORS errors if they lack a policy-compliant `Access-Control-Allow-Origin`. Test both **preflight** and **actual responses**, not just a CSP header on errors.

### 19.2. Error Bodies Must Never Leak Internal Details

Even with CSP/HSTS present, stack traces, SQL errors, or secrets in JSON 500s are still leaks. Test API error envelopes/redaction separately, and ensure 401/403 never reveal internal user existence or password semantics.
## 20. HSTS: Test Both HTTPS Success and HTTPS Errors

`Strict-Transport-Security` is a browser policy requiring subsequent visits to use HTTPS for the host over a specified duration. Spring Security's HSTS writer normally **writes only when the request is recognized as secure**, not on every HTTP request.

### 20.1. Simulated HTTPS with MockMvc

```java
@Test
void secureOkResponseContainsHsts()
        throws Exception {
    mvc.perform(get("/demo/ok").secure(true))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Strict-Transport-Security",
            containsString("max-age=")));
}
```

Condition: the default HSTS writer is enabled in the chain. If the app disabled HSTS in Spring because the edge owns HSTS, move this assertion to a public-ingress integration test.

### 20.2. HSTS on CSRF 403 Under HTTPS

```java
@Test
void secureCsrfForbiddenResponseContainsHsts()
        throws Exception {
    mvc.perform(post("/demo/update")
            .secure(true)
            .with(user("alice").roles("USER"))
            .param("name", "Alice"))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
            "Strict-Transport-Security",
            containsString("max-age=")))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"));
}
```

The same chain's header writer typically runs on both 200 and security 403 responses, yet verify exact response ownership. A 403 returned by a CDN/WAF before the backend is not tested here.

### 20.3. HSTS on 302 Login Redirects

```java
mvc.perform(get("/account").secure(true))
    .andExpect(status().is3xxRedirection())
    .andExpect(header().string(
        "Strict-Transport-Security",
        containsString("max-age=")));
```

If a user first visits the host over HTTPS and gets redirected to login, the browser can record HSTS from that valid HTTPS response. Do not wait until post-login pages to check the policy.

### 20.4. Plain HTTP Lacks Spring-Written HSTS

```java
@Test
void insecureMockRequestHasNoSpringHsts()
        throws Exception {
    mvc.perform(get("/demo/ok").secure(false))
        .andExpect(status().isOk())
        .andExpect(header().doesNotExist(
            "Strict-Transport-Security"));
}
```

This matches HSTS semantics: browsers only honor HSTS delivered over valid HTTPS. If a production edge explicitly adds HSTS elsewhere, network HTTP responses might carry the header though browsers ignore it. Asserting HSTS absence here applies only to the **Spring chain fixture**, not a requirement that "no HTTP response ever contains the header".

### 20.5. Why Is `X-Forwarded-Proto: https` Insufficient in MockMvc?

`header("X-Forwarded-Proto", "https")` does not guarantee `request.isSecure()` becomes true unless trusted forwarded-header handling is configured. Forwarded headers sent by **untrusted clients** can be spoofed; trust them only when set/sanitized by trusted ingress. `secure(true)` simulates secure state for filter unit/integration tests, while TLS/ingress behavior must be tested separately.

### 20.6. Check `max-age` Value, Not Just Header Name

If app HSTS policy requires at least 1 year, parse `max-age` in the header and assert the exact seconds. Configuring `includeSubDomains`/`preload` is an infrastructure decision—never enable blindly just because an example did. `max-age=0` clears HSTS policy, so a bare `header().exists(...)` test can pass without protecting users.

## 21. Content-Security-Policy: Check Directives on Success and Error

CSP mitigates certain script/content injection scenarios by restricting allowed sources in browser documents. CSP does not sanitize HTML output itself and replaces neither output encoding, XSS hardening, nor validation.

### 21.1. Verifying CSP Accurately per Policy

```java
@Test
void htmlPolicyDirectivesAppearOnSuccess()
        throws Exception {
    mvc.perform(get("/demo/ok"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("default-src 'self'")))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("object-src 'none'")))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("base-uri 'self'")))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("frame-ancestors 'none'")));
}
```

This is a JSON response in the fixture, yet CSP is primarily meaningful for **HTML documents**. To prove browser enforcement, verify real HTML pages or browser E2E rather than relying solely on a JSON response.

### 21.2. Do Security 403 and MVC 400 Have CSP?

```java
mvc.perform(post("/demo/update")
        .with(user("alice").roles("USER"))
        .param("name", "Alice"))
    .andExpect(status().isForbidden())
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("frame-ancestors 'none'")));

mvc.perform(get("/demo/bad-request"))
    .andExpect(status().isBadRequest())
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("frame-ancestors 'none'")));
```

If a custom error handler resets/commits the response differently, headers may diverge; track down the response owner. Never sprinkle arbitrary CSP headers inside controllers to mask filter misconfiguration.

### 21.3. Success and Error Policies Must Align When Sharing an HTML Shell

If an app renders the same HTML layout for 200 and 403 error pages, CSP policies should reflect the same threat model (potentially differing in per-response script nonces). An HTML error page containing inline scripts without a nonce will be blocked by CSP; that may be the intended protection rather than a reason to disable CSP on error pages.

### 21.4. Report-Only CSP Differs from Enforcing CSP

`Content-Security-Policy-Report-Only` observes violations without blocking like an enforcing policy. Tests must check the **exact header name** and meaning: if enforcement is required, Report-Only alone fails. You may roll out report-only before enforcing per plan, yet never treat the two modes as equivalent.

### 21.5. CSP Fixes Neither Open Redirects, JSON Leakage, Nor CSRF

A redirect to an attacker domain, JSON leaking secrets, or a tokenless POST remains vulnerable even if the response includes CSP. Write dedicated tests for business/security behavior; header checks are only one slice of assurance.

## 22. Frame Policy: `X-Frame-Options` and CSP `frame-ancestors`

Clickjacking defense typically combines:

- `X-Frame-Options: DENY` or `SAMEORIGIN` for legacy browser support.
- `Content-Security-Policy: frame-ancestors 'none'` or an allowed origin list as the modern policy.

In the fixture, both forbid framing:

```java
mvc.perform(get("/demo/ok"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "X-Frame-Options", "DENY"))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("frame-ancestors 'none'")));
```

### 22.1. Test Clickjacking Even on Login and Error Pages

HTML login/checkout/error pages must not be frameable from untrusted origins unless the threat model permits it. Frame headers on a 302 response do not replace checking the 200 HTML login page and 403/500 error pages. Use browser E2E or inspect real HTML endpoints to confirm the final policy.

### 22.2. When an App Needs Same-Origin Framing

When business requirements intentionally embed a dashboard in an iframe, adjust both CSP `frame-ancestors 'self'` and `X-Frame-Options: SAMEORIGIN` consistently. Never test `DENY` when real config uses `SAMEORIGIN`; enforce the invariant "no framing by attacker origins" rather than hardcoding the wrong policy.

### 22.3. Do Not Confuse `frame-src` with `frame-ancestors`

`frame-src` restricts which iframes **your page loads**, whereas `frame-ancestors` restricts **who may embed your page**. Clickjacking tests must check `frame-ancestors`, not just `frame-src`.

## 23. `X-Content-Type-Options` and `Content-Type` on Errors

`X-Content-Type-Options: nosniff` prevents browsers from interpreting resources under an unexpected MIME type, particularly during script/style MIME mismatches. Yet it never replaces the server sending the right `Content-Type`.

### 23.1. Asserting `nosniff` on Success/Error

```java
for (String path :
        List.of("/demo/ok",
                "/demo/bad-request",
                "/demo/server-error")) {
    mvc.perform(get(path))
        .andExpect(header().string(
            "X-Content-Type-Options", "nosniff"));
}
```

Import `java.util.List`. Test each status individually if you prefer clearer failure messages; the loop illustrates reducing duplication.

### 23.2. Check `Content-Type` by Body, Not by Status Alone

```java
mvc.perform(get("/demo/ok"))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON));

mvc.perform(get("/demo/bad-request"))
    .andExpect(status().isBadRequest())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON));
```

A bodyless `204` need not carry `Content-Type`. Browser HTML error pages may be `text/html`, while API JSON errors may be `application/problem+json` or `application/json`. Never hardcode every error as JSON when an app uses a different MVC/view/error pipeline.

### 23.3. Avoid MIME Confusion and XSS on Static Content

If users upload SVG/HTML and the server serves a dangerous `Content-Type` with `Content-Disposition: inline`, `nosniff` does not provide full content isolation on its own. Use a separate domain, `Content-Disposition: attachment` where appropriate, CSP sandboxing, and MIME/content validation; test real browser behavior when upload/download is a risk area.

## 24. `Cache-Control` on Private Data, Errors, and Static Assets

Spring Security's defaults typically add anti-caching headers to responses traversing the chain. Yet effective caching policies must account for resource types and the response-writing layer.

### 24.1. Why Do 403/500 Errors Need `no-store`?

A 403/500 can occasionally contain user info, CSRF tokens, sanitized diagnostics, request correlations, or personalized error pages. Shared caches must never store and serve them to other users. Tests on private-app 403/500s should verify `Cache-Control: no-store` per policy.

```java
@Test
void privateErrorResponsesAreNotCacheable()
        throws Exception {
    mvc.perform(post("/demo/update")
            .with(user("alice").roles("USER"))
            .param("name", "Alice"))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
            "Cache-Control", containsString("no-store")));

    mvc.perform(get("/demo/server-error"))
        .andExpect(status().isInternalServerError())
        .andExpect(header().string(
            "Cache-Control", containsString("no-store")));
}
```

### 24.2. Responses Carrying CSRF/Session Tokens Need Dedicated Cache Checks

A `GET /csrf` or HTML form carrying a session-specific CSRF token must never be cached across users by a public CDN. Check `Cache-Control` alongside cookie/session issuance; Spring Security's default `no-store` is usually suitable, yet gateways can override or mis-key caches.

### 24.3. Static Assets Need Not Use `no-store`

Versioned/immutable CSS/JS/images can intentionally be cached long-term for performance. A blanket default `no-store` on static assets can hurt performance, whereas stripping all security headers via `web.ignoring()` can drop chain `nosniff`/frame/CSP.

Explicitly separate sensitive browser HTML/API caching from static asset caching strategies; test `Cache-Control` per resource type and response owner rather than forcing `no-store` onto every public image/font/JS file.

### 24.4. `304 Not Modified` Is a Distinct Response Path

HTTP conditional GETs can return `304` with representation metadata/cache headers per RFC and server settings. Never blindly reuse 200 `Content-Type`/body assertions; inspect `ETag`/`Last-Modified`, `Cache-Control`, and security headers of the **actual resource handler**, plus HTTP tests to see if gateways alter headers.

### 24.5. `Cache-Control` Is Neither CORS Policy Nor Authentication

A `Cache-Control: no-store` response still leaks data if authorization is broken. CSP does not replace `no-store`. Never treat header count as the sole metric for privacy.

## 25. `Referrer-Policy` and `Permissions-Policy` Must Be Explicitly Declared

In Section 6's fixture, `Referrer-Policy: strict-origin-when-cross-origin` is configured:

```java
@Test
void configuredReferrerPolicyAppears()
        throws Exception {
    mvc.perform(get("/demo/ok"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Referrer-Policy",
            "strict-origin-when-cross-origin"));
}
```

Apps carrying tokens, PII, or filters in URL queries may need a stricter policy. Setting `Referrer-Policy` never justifies putting secrets in query strings: they can still leak via logs, history, analytics, or proxies.

### 25.1. `Permissions-Policy` Is Not a Spring Security Default

To disable browser geolocation/camera/microphone, configure an explicit writer:

```java
import org.springframework.security.web.header.writers.StaticHeadersWriter;

// Add inside the .headers(headers -> ...) section of
// the exact SecurityFilterChain under test:
headers.addHeaderWriter(
    new StaticHeadersWriter(
        "Permissions-Policy",
        "geolocation=(), camera=(), microphone=()"));
```

This is an illustrative fragment to place in the exact DSL scope, not a standalone bean. Depending on Spring Security version, dedicated DSLs/writers may exist; the key is **opt in and verify syntax**.

### 25.2. Test `Permissions-Policy` When Configured

```java
mvc.perform(get("/demo/ok"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Permissions-Policy",
        containsString("camera=()")));
```

If you have not added this writer, **do not assert the header exists**. Browser support/feature defaults vary; header syntax tests verify server output only, not that every browser environment blocks the camera API.

### 25.3. Enable CORP/COOP/COEP Headers Only with a Threat Model

`Cross-Origin-Resource-Policy`, `Cross-Origin-Opener-Policy`, and `Cross-Origin-Embedder-Policy` support cross-origin isolation, yet enabling them carelessly can break popups, embeddings, or third-party resources. If used, test per route/type and browser behavior rather than tossing them into a context-free "must have all headers" checklist.
## 26. CORS Headers on Preflight, Success, and Error

CORS is a browser access policy, **distinct** from CSP/CSRF. A response with `Content-Security-Policy` does not allow an SPA on another origin to read the API; dedicated CORS headers and credential policies are required.

Suppose an SPA at `https://client.example.com` calls backend `https://app.example.com` using cookie sessions. A JSON POST with a custom CSRF header may trigger a preflight:

```http
OPTIONS /demo/update HTTP/1.1
Origin: https://client.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

OPTIONS preflight declares **header names**, without sending the actual POST's CSRF token value. The default CSRF matcher needs no token on OPTIONS. CORS must handle preflight before authentication blocks it.

### 26.1. CORS Source for the Browser Fixture

Add a specific allowlist configuration to security config when cross-origin SPAs are needed:

```java
@Bean
CorsConfigurationSource browserCors() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(
        List.of("https://client.example.com"));
    cors.setAllowedMethods(
        List.of("GET", "POST", "OPTIONS"));
    cors.setAllowedHeaders(
        List.of("Content-Type", "X-CSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/demo/**", cors);
    return source;
}
```

Inside the browser chain's `HttpSecurity`:

```java
.cors(cors -> cors.configurationSource(browserCors()))
```

Imports:

```java
import java.util.List;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
```

This fragment must be wired into the exact security config, not treated as an entire app configuration. `allowCredentials(true)` requires `Access-Control-Allow-Origin` to be an explicit origin, never wildcard `*`. Browser cookie flags and `fetch(..., { credentials: "include" })` still depend on `SameSite`/`Secure`/site relationship; CORS **does not** force browsers to send cookies.

### 26.2. Successful Preflight Test Needs No CSRF Token

```java
@Test
void allowedPreflightReturnsCorsHeaders()
        throws Exception {
    mvc.perform(options("/demo/update")
            .header("Origin", "https://client.example.com")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "content-type,x-csrf-token"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Access-Control-Allow-Origin",
            "https://client.example.com"))
        .andExpect(header().string(
            "Access-Control-Allow-Credentials", "true"));
}
```

This test requires CORS config enabled as in Section 26.1. Never add `csrf()` to OPTIONS to "pass preflight".

### 26.3. Rejected Preflights May Lack `HeaderWriterFilter`'s CSP

```java
@Test
void unknownOriginDoesNotGetCorsPermission()
        throws Exception {
    mvc.perform(options("/demo/update")
            .header("Origin", "https://attacker.example")
            .header("Access-Control-Request-Method", "POST")
            .header("Access-Control-Request-Headers",
                "content-type,x-csrf-token"))
        .andExpect(status().isForbidden())
        .andExpect(header().doesNotExist(
            "Access-Control-Allow-Origin"));
}
```

Spring's CORS processor normally returns 403 on invalid preflight; custom CORS processors/gateways may return another status. Because the CORS filter can write the response **before `HeaderWriterFilter` runs**, do not assume CSP/HSTS/nosniff are present on every preflight 403. If public edges require security headers on those responses, verify at the actual CORS/edge layer.

### 26.4. Actual POST with Allowed Origin Missing CSRF Still Returns 403

```java
@Test
void actualCorsPostStillRequiresCsrf()
        throws Exception {
    mvc.perform(post("/demo/update")
            .header("Origin", "https://client.example.com")
            .with(user("alice").roles("USER"))
            .param("name", "Alice"))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
            "Access-Control-Allow-Origin",
            "https://client.example.com"));

    mvc.perform(post("/demo/update")
            .header("Origin", "https://client.example.com")
            .with(user("alice").roles("USER"))
            .param("name", "Alice")
            .with(csrf().asHeader()))
        .andExpect(status().isNoContent());
}
```

A 200 preflight waives neither CSRF, authentication, nor authorization on the POST. `with(user())` mocks a principal and does not prove real browser cookies/sessions are sent; add browser/HTTP integration to verify credentials.

### 26.5. Do Not Add `Access-Control-Allow-Origin` to Requests Without an `Origin`

```java
mvc.perform(get("/demo/ok"))
    .andExpect(status().isOk())
    .andExpect(header().doesNotExist(
        "Access-Control-Allow-Origin"));
```

When CORS processes per request `Origin`, same-origin responses without an `Origin` header need no CORS allow-origin. Never assert allow-origin across all success/error responses, and never enable wildcard origins for credentialed traffic.

## 27. Multiple `SecurityFilterChain`s: Test Headers per Chain

An app can have:

- A form-login/session browser chain with CSP, `X-Frame-Options`, cache-control, and HSTS.
- A stateless Bearer/JWT API chain with a different authentication entry point, JSON errors, and its own header policy.
- Special handling for Actuator/management endpoints or static resource paths.

`FilterChainProxy` selects the **first matching chain** in order; headers come from the chain **actually selected**, never inherited automatically from later chains.

### 27.1. Another Chain Can Lack CSP Even When the Browser Chain Has It

Conceptual example:

```java
@Bean
@Order(1)
SecurityFilterChain apiChain(HttpSecurity http)
        throws Exception {
    return http
        .securityMatcher("/api/**")
        // Example only for genuinely Bearer-only APIs.
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth -> oauth
            .jwt(Customizer.withDefaults()))
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(
                    "default-src 'none'; frame-ancestors 'none'")))
        .build();
}

@Bean
@Order(2)
SecurityFilterChain browserChain(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .formLogin(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(
                    "default-src 'self'; " +
                    "object-src 'none'; " +
                    "frame-ancestors 'none'")))
        .build();
}
```

**This is an alternative configuration**—do not drop it into an app already holding Section 6's browser chain bean and expect results to match automatically. The API chain requires OAuth2 Resource Server dependencies, a `JwtDecoder`, and a credential model free of auto-sent cookies. This browser chain omits public route rules purely to illustrate per-chain CSP.

### 27.2. Testing Distinct Policies on API 401 and Browser 302

```java
// Only when using the configured API Resource Server chain:
mvc.perform(get("/api/private"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("default-src 'none'")));

// With the browser form-login fallback:
mvc.perform(get("/account"))
    .andExpect(status().is3xxRedirection())
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("default-src 'self'")));
```

In apps with a unified policy, shared headers can be checked across both; what matters is having tests **representing every chain**. A browser 200 carrying CSP does not prove an API 401 from another chain carries CSP.

### 27.3. Unmatched Chains and `web.ignoring()`

If a path is not covered by any security chain, or uses `web.ignoring()` for static/public paths, that chain's Spring Security headers are not written. Proxies/servers may still emit some headers. Therefore tests must distinguish:

- `permitAll()`: the chain still runs; `HeaderWriterFilter` normally applies.
- `web.ignoring()`: skips the chain for matching requests; Spring header writers do not run.
- No matching chain: expected security policies are lost if the app lacks a fallback.

### 27.4. Never Use `permitAll()` to Assume CSRF Is Unneeded

A public POST permitted by authorization can still be rejected by the CSRF filter. To test public POST success/headers, supply a valid token per session/browser policy. Never disable CSRF across the whole chain just to make header tests pass.

## 28. Servlet `ERROR` Dispatch and Unhandled Exceptions

When a controller throws an exception not handled by an MVC resolver, the Servlet container can dispatch the request to `/error` with `DispatcherType.ERROR` or render its own error page. That path differs from a controller explicitly returning `ResponseEntity.status(500)`.

### 28.1. Explicit 500 Tests Are Insufficient

```java
// Controller returns status:
@GetMapping("/demo/server-error")
ResponseEntity<?> fail() {
    return ResponseEntity.status(500)
        .body(Map.of("error", "internal_error"));
}
```

That response follows the normal MVC flow. Contrast:

```java
// Exception not handled by an MVC resolver:
@GetMapping("/demo/crash")
String crash() {
    throw new IllegalStateException(
        "simulated failure");
}
```

In MockMvc, `perform(get("/demo/crash"))` can throw the exception directly to the test **without** running full embedded Servlet container `ERROR` dispatch as in real HTTP requests.

### 28.2. Authorization of `ERROR` Dispatches Needs Separate Review

In some Spring Security/Servlet setups, security filters run again for `DispatcherType.ERROR`. If `/error` is blocked by `anyRequest().authenticated()`, a 500 error page can turn into 401/403/302, obscuring the original failure.

One option for apps whose error dispatches must render proper error responses:

```java
import jakarta.servlet.DispatcherType;

http.authorizeHttpRequests(auth -> auth
    // Only when appropriate for the application.
    .dispatcherTypeMatchers(DispatcherType.ERROR).permitAll()
    .anyRequest().authenticated());
```

This is an illustrative fragment. `permitAll()` on `ERROR` dispatches does not drop all headers or allow clients to spoof Servlet dispatcher types; it governs chain authorization when the container issues an `ERROR` dispatch. Do not use `web.ignoring("/error")` by default if you want to retain security headers.

### 28.3. Does `HeaderWriterFilter` Run During `ERROR` Dispatches?

It depends on filter registrations/dispatcher types, chain matching, whether the response already committed, and how the container renders error pages. The header writer may have written headers on the original `REQUEST`, may write again on `ERROR` dispatch, or may never run if failure happened before the chain. **Never claim** every unhandled 500 carries CSP just because an explicit 500 in MockMvc does.

### 28.4. What Should Real HTTP Tests Verify?

- Final HTTP status of `GET /demo/crash`: 500, or turned into a login redirect?
- CSP/nosniff/frame/cache, plus HSTS over HTTPS.
- Zero exposure of stack traces, server versions, absolute paths, or SQL credentials.
- Error endpoints never inadvertently expose personal data via CORS/caching.
- No duplicate or conflicting headers written by both app and edge.
- If a response partially commits, logging still allows diagnosis without assuming headers can be rewritten.

## 29. `HttpFirewall`, WAFs, and Errors Before `HeaderWriterFilter`

Spring Security Servlet provides `HttpFirewall`/`StrictHttpFirewall` to inspect paths, methods, and anomalous characters. `RequestRejectedException` may be handled by `RequestRejectedHandler` around the security chain. WAFs/reverse proxies/HTTP parsers can reject **before requests ever reach the application**.

### 29.1. Why Might a Firewall 400 Lack CSP?

If the request never entered `HeaderWriterFilter`, Spring's CSP header writer never got to execute. Header policies for WAF/parser-owned errors must be configured and tested at the edge layer when protecting browser-facing error pages. Do not claim it is a chain CSP bug when the response never entered the chain.

### 29.2. Anomalous URLs/HTTP Methods Need Dedicated Negative Tests

Cases include encoded slashes, double slashes, semicolons, path traversals, TRACE, or invalid HTTP methods. Many trigger `RequestRejectedException`/container parse errors rather than a 400 `MvcResult`. Never disable `StrictHttpFirewall` just to force every request to reach controllers.

### 29.3. Identical 403s Have Different Response Owners

- CSRF 403: request may have entered `HeaderWriterFilter`; CSP/cache/nosniff normally present per config.
- Authorization 403: normally inside the chain.
- CORS preflight 403: `CorsFilter` may respond early before `HeaderWriterFilter`.
- WAF 403: external to the app, not written by Spring headers.
- Business 403: controller/service responds after authentication/CSRF.

To diagnose, compare method/path/Origin, selected chain, correlation ID, response headers, and server/edge logs. Never infer the source from status alone.

## 30. Tests Prone to False Positives or False Negatives

### 30.1. Asserting Only Header Name Existence

```java
// Weak: policy could be overly permissive.
mvc.perform(get("/demo/ok"))
    .andExpect(header().exists(
        "Content-Security-Policy"));
```

A CSP header containing overly broad `unsafe-inline`/`*` passes existence checks while failing the threat model. Assert specific directives and verify browser enforcement when needed.

### 30.2. Asserting HSTS on Simulated Plain HTTP

```java
// Wrong expectation under Spring's common HSTS writer:
mvc.perform(get("/demo/ok").secure(false))
    .andExpect(header().exists(
        "Strict-Transport-Security"));
```

Use `secure(true)` to test the app's HSTS writer, then test public HTTPS via ingress. Never fake forwarded headers from untrusted clients to force results.

### 30.3. Asserting Every 401 Is a Bearer Challenge

A custom `HttpStatusEntryPoint(401)` does not emit `WWW-Authenticate: Bearer`. If a real API uses Resource Server, test challenges on that chain; do not apply it to browser 302s or generic 401s.

### 30.4. Asserting CSP on Every Firewall/Container/Edge Error

Spring's header writer is not guaranteed to run when requests are rejected before the chain. If business policy mandates security headers on all public error responses, configure and test them at the layer owning each response (WAF/ingress/container).

### 30.5. Disabling Filters While Asserting Controller-Added Headers

`@AutoConfigureMockMvc(addFilters=false)` or standalone builders skip `HeaderWriterFilter`. Tests need CSRF/authorization controls and must verify security-config header policies, not just custom controller headers.

### 30.6. Using One Helper for JSON, HTML, 204, 304, and Static Assets

Core nosniff/frame/HSTS may overlap, yet `Content-Type`, cache-control, CORS, `Location`, `WWW-Authenticate`, `Set-Cookie`, and CSP can differ by response type/chain. Split assertions into meaningful named helpers: browser HTML, private API JSON, redirect, asset, and error response.
## 31. Regression Suite Focused on Statuses and Security Headers

The test class below consolidates key contracts from Sections 6–7's fixture. It requires a Spring Boot context with `SecurityHeadersConfig` and `HeaderDemoController`, plus `MockMvc` with security filters attached.

```java
@SpringBootTest
@AutoConfigureMockMvc
class SecurityHeadersStatusMatrixTest {

    @Autowired
    MockMvc mvc;

    @Test
    void success200HasCoreHeaders() throws Exception {
        mvc.perform(get("/demo/ok"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
            .andExpect(header().string(
                "X-Frame-Options", "DENY"))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("object-src 'none'")));
    }

    @Test
    void success204HasCoreHeaders() throws Exception {
        mvc.perform(post("/demo/update")
                .with(user("alice").roles("USER"))
                .with(csrf())
                .param("name", "Alice"))
            .andExpect(status().isNoContent())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
            .andExpect(header().string(
                "Cache-Control", containsString("no-store")));
    }

    @Test
    void mvcRedirect302HasCoreHeaders()
            throws Exception {
        mvc.perform(get("/demo/redirect"))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().string(
                "Location", "/demo/ok"))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("frame-ancestors 'none'")));
    }

    @Test
    void loginRedirect302HasHeaders() throws Exception {
        mvc.perform(get("/account"))
            .andExpect(status().is3xxRedirection())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void apiAnonymous401HasHeaders() throws Exception {
        mvc.perform(get("/api/private"))
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                "Cache-Control", containsString("no-store")))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("object-src 'none'")));
    }

    @Test
    void missingCsrf403HasHeaders() throws Exception {
        mvc.perform(post("/demo/update")
                .with(user("alice").roles("USER"))
                .param("name", "Alice"))
            .andExpect(status().isForbidden())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("object-src 'none'")));
    }

    @Test
    void role403HasHeaders() throws Exception {
        mvc.perform(post("/admin/settings")
                .with(user("alice").roles("USER"))
                .with(csrf())
                .param("theme", "dark"))
            .andExpect(status().isForbidden())
            .andExpect(header().string(
                "X-Frame-Options", "DENY"));
    }

    @Test
    void explicit400HasHeaders() throws Exception {
        mvc.perform(get("/demo/bad-request"))
            .andExpect(status().isBadRequest())
            .andExpect(header().string(
                "Cache-Control", containsString("no-store")))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void binding400HasHeaders() throws Exception {
        mvc.perform(get("/demo/needs-id"))
            .andExpect(status().isBadRequest())
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void mvc404HasHeaders() throws Exception {
        mvc.perform(get("/demo/not-mapped")
                .with(user("alice").roles("USER")))
            .andExpect(status().isNotFound())
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("frame-ancestors 'none'")));
    }

    @Test
    void explicit500HasHeaders() throws Exception {
        mvc.perform(get("/demo/server-error"))
            .andExpect(status().isInternalServerError())
            .andExpect(header().string(
                "Cache-Control", containsString("no-store")))
            .andExpect(header().string(
                "X-Content-Type-Options", "nosniff"));
    }

    @Test
    void secure200HasHsts() throws Exception {
        mvc.perform(get("/demo/ok").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Strict-Transport-Security",
                containsString("max-age=")));
    }

    @Test
    void secure403HasHsts() throws Exception {
        mvc.perform(post("/demo/update")
                .secure(true)
                .with(user("alice").roles("USER"))
                .param("name", "Alice"))
            .andExpect(status().isForbidden())
            .andExpect(header().string(
                "Strict-Transport-Security",
                containsString("max-age=")));
    }

    @Test
    void insecure200HasNoSpringHsts() throws Exception {
        mvc.perform(get("/demo/ok").secure(false))
            .andExpect(status().isOk())
            .andExpect(header().doesNotExist(
                "Strict-Transport-Security"));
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

import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

### 31.1. Exact Scope of the Regression Suite

The suite measures headers on requests **that entered the security chain** per fixture. It does not replace browser CSP enforcement, real TLS, Servlet `ERROR` dispatches, WAF/gateway error pages, or separate chains. Never set `@AutoConfigureMockMvc(addFilters=false)` just to speed up tests.

### 31.2. When Header Tests Fail Despite the Right Status

Check whether `HeaderWriterFilter` ran, whether the selected chain configures that header, whether the request is secure or insecure, and whether MVC/controllers/exception entry points vs. CORS/firewall created the response. If a custom filter writes an error response before the header writer, fix ordering/ownership rather than manually sprinkling headers into controllers.

### 31.3. Mutation Canaries

In a test-only branch, remove the CSP writer and verify CSP tests fail. Disable default headers and watch nosniff/frame/cache assertions fail. Disable CSRF and watch the missing-token 403 POST test fail. Never keep weakened configs in production.

## 32. Quick Diagnostic Table

| Symptom | Likely Cause | Distinguishing Check |
|---|---|---|
| 200 has CSP, 403 lacks CSP | Request hit another chain, CORS/firewall returned before header writer, custom response reset | Inspect selected filters/response owner |
| 302 login lacks nosniff | Header writer bypassed for entry point path, missing filter setup | Test controller 200 and login 302 in same chain |
| 401 lacks `WWW-Authenticate` | Using `HttpStatusEntryPoint`, not Basic/Bearer | Check authentication scheme before asserting |
| API 401 has different CSP from browser 200 | Multiple `SecurityFilterChain`s with distinct header configs | Test per chain rather than forcing one policy |
| CSRF 403 still has CSP | Security-owned response inside chain | Verify valid-CSRF positive counterpart |
| Unknown-Origin CORS 403 lacks CSP | `CorsFilter` can respond before `HeaderWriterFilter` | Check CORS policy rather than blaming CSP |
| HSTS absent in HTTP MockMvc | `isSecure()=false` | Try `secure(true)`, then verify real HTTPS |
| HSTS missing over HTTPS via proxy | Forwarded scheme untrusted/unconfigured or edge owns HSTS | Check trusted ingress and public response |
| HSTS present yet `max-age=0` | Policy clears HSTS or misconfigured | Parse directive/value instead of `exists` alone |
| CSP allows broad `unsafe-inline` | Policy not hardened, legacy scripts | Use nonces/hashes and policy tests |
| 204 lacks `Content-Type` | No response body so `Content-Type` optional | Do not assert JSON by default |
| MVC 400 has headers, parser 400 lacks them | Parser/container rejects before security chain | HTTP server/edge test |
| Anonymous 404 turns into 302 login | Authorization runs before MVC mapping | Try `with(user())`/authenticated |
| Explicit 500 has CSP, unhandled 500 lacks it | Different `ERROR` dispatch/commit path | `RANDOM_PORT` real HTTP test |
| Static CSS/JS has `Cache-Control: no-store` | Spring defaults applied to everything | Design dedicated asset cache policy |
| Static assets lack nosniff | `web.ignoring()` or proxy-owned response | Test static resource route/edge |
| `Referrer-Policy` missing | Not opted in or different chain | Configure explicitly before asserting |
| `Permissions-Policy` missing | Custom writer not added | Expect only when policy is configured |
| CORS response lacks `Allow-Origin` | Missing Origin, Origin rejected, wrong CORS source/chain | Separate preflight and actual requests |
| Duplicate CSP/HSTS headers | App and Servlet/proxy both writing | Inspect raw ingress response headers |
| Security tests pass yet browser still clickjacked | Real HTML CSP/frame policy differs from API JSON | Browser HTML/E2E framing test |

### 32.1. Seven-Step Investigation Procedure

1. **Response owner:** was the response produced by MVC, a Spring Security entry point/denied handler, CORS, firewall, container, or gateway?
2. **Request shape:** what are the method/path/Origin, HTTP vs. HTTPS, headers, authenticated principal, and CSRF token?
3. **Chain selection:** which `securityMatcher`/`@Order` wins, or is there `web.ignoring()`/no chain?
4. **Filter registration:** does MockMvc include `springSecurityFilterChain` and `HeaderWriterFilter`?
5. **Header policy:** is the header default or opt-in, is a writer disabled or customized, and do values fit the threat model?
6. **Error path:** explicit status or exception/`ERROR` dispatch; did the response commit or get modified by forwarded/edge headers?
7. **HTTP/browser verification:** compare final headers via staging ingress/DevTools, verifying real CSP/HSTS/cookie/cache enforcement.

### 32.2. Logging Must Be Safe

```properties
logging.level.org.springframework.security.web.FilterChainProxy=TRACE
logging.level.org.springframework.security.web.header=DEBUG
logging.level.org.springframework.security.web.csrf=DEBUG
logging.level.org.springframework.security.web.access=DEBUG
```

Logger names/details vary by version. Enable temporarily in test/staging; never log raw `JSESSIONID`, CSRF tokens, JWTs, passwords, sensitive request bodies, or private user data. Use request/correlation IDs, status, chain owner, method/path, secure flag, and emitted header names for debugging.

## 33. Testing Beyond MockMvc: HTTP, Gateways, and Browsers

MockMvc invokes Servlet requests/responses in the test context without launching an HTTP listener, TLS termination, real browser, or reverse proxy. Thus several invariants cannot be proven by MockMvc alone.

### 33.1. Real HTTP Test for Unhandled Errors

Example skeleton:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RealErrorResponseHeadersTest {
    // Use HTTP client/TestRestTemplate/Java HttpClient:
    //
    // GET /demo/crash via embedded Servlet container;
    // capture request ID and inspect final 500 response.
    // Assert CSP/nosniff/cache if the error pipeline/edge
    // is configured to guarantee those headers.
    // Verify body leaks no stack traces or secrets.
}
```

To test HTTP 500, you need `@GetMapping("/demo/crash")` throwing an exception unhandled by MVC advice in the test context. If custom controller advice converts it to a handled 500, that tests something else—not container error dispatch.

### 33.2. Real HTTPS Testing Through Ingress

Test against a public staging hostname over real TLS:

- HSTS appears on 200/302/401/403/404/500 **responses returned by ingress** when the contract requires it.
- `Strict-Transport-Security` carries `max-age` and `includeSubDomains`/`preload` per infrastructure decisions.
- Browsers receive and enforce CSP on HTML documents, not just JSON APIs.
- Forwarded schemes never trust client-spoofed headers.
- Gateways never overwrite headers with weaker policies.
- Proper `Cache-Control` exists on user-specific data and error pages.
- CORS preflight/actual responses match credentials/Origin allowlists.
- Cookie `Secure`/`HttpOnly`/`SameSite`/Domain/Path are proper and never leaked in logs.
- WAF/HTTP firewall 400/403 responses carry error header policies enforced by the layer owning those responses.

### 33.3. Illustrative curl Commands

```bash
# Compare final headers on a public HTTPS endpoint:
curl -sS -D - -o /dev/null https://app.example.com/demo/ok

# Inspect response created by an API entry point:
curl -sS -D - -o /dev/null https://app.example.com/api/private

# CORS preflight:
curl -i -X OPTIONS https://app.example.com/demo/update \
  -H 'Origin: https://client.example.com' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'
```

URLs are illustrative; `curl` does not enforce CSP/CORS/HSTS/`SameSite` like browsers. To test real browser policies, use DevTools/E2E rather than only reading response headers. Never place real production sessions/tokens in shared commands/logs.

### 33.4. Separate Edge Tests for WAF/404/502

A URL blocked by a WAF or returning proxy 502 will not necessarily carry Spring Security headers. If the product requires headers on those responses, configure them at the CDN/gateway and write HTTP integration tests for those failure paths rather than expecting Spring's `HeaderWriterFilter` to process responses it does not own.

### 33.5. Reactive WebFlux Contrast

In WebFlux, requests pass through `SecurityWebFilterChain`/`ServerHttpSecurity`, security headers are written by reactive filters, and tests use `WebTestClient`. The goals across success/error/HTTPS/CORS/edge remain similar, yet **never** use `MockMvc` or Servlet `HeaderWriterFilter` as reactive test APIs. If a module spans both Servlet and Reactive, maintain two suites matching each runtime stack.
## 34. Practice Exercises

### Exercise A — Testing Core Headers on GET 200

Use `GET /demo/ok`. Assert `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Cache-Control` containing `no-store`, CSP containing `object-src 'none'`, and `Referrer-Policy` per config. Remove the header writer in a test-only branch to watch the regression test fail.

### Exercise B — Testing POST 204 After CSRF

Send `POST /demo/update` with a user and `with(csrf())`, expecting 204 and core headers. Do not assert JSON `Content-Type` or body on 204 if the handler emits no content. Missing token must return 403.

### Exercise C — Two Kinds of Redirects

Test `GET /demo/redirect` returning `302 Location: /demo/ok` and anonymous `GET /account` redirecting to login. Assert security headers on **the 302 responses themselves**, without auto-following redirects and inspecting only the target page.

### Exercise D — API 401 and Basic/Bearer Challenges

With the `HttpStatusEntryPoint(401)` fixture, test 401 + CSP/nosniff/cache. Switch to an API Resource Server test fixture using Bearer and assert `WWW-Authenticate: Bearer ...`. Why shouldn't Bearer challenge be asserted on every 401?

### Exercise E — CSRF 403 vs. Authorization 403

Write the pair: POST missing CSRF with an authenticated user, and POST with valid CSRF lacking `ROLE_ADMIN`. Both return 403, yet inspect their response headers and distinct causes. Add ADMIN + valid CSRF → 204.

### Exercise F — Handler MVC 400 and Binding 400

Test a controller returning explicit `ResponseEntity.badRequest()`. Test a GET endpoint missing a required `@RequestParam` so MVC generates 400. Check `Cache-Control`/nosniff and explain why HTTP-parser 400s can differ.

### Exercise G — 404 After Authentication

Send an unmapped GET with `with(user())` to reach MVC 404, asserting CSP/nosniff. Send the same URL anonymously and observe the login redirect; explain why an unknown path does not guarantee 404 when security rejects first.

### Exercise H — Explicit 500 vs. Real Exception

Test `GET /demo/server-error` returning 500 with core headers. Add an endpoint throwing an unhandled exception and compare MockMvc behavior against a `RANDOM_PORT` HTTP test. Check whether error dispatches produce different responses/headers.

### Exercise I — HSTS on 200, 302, and 403

Use `secure(true)` for success, login redirect, and missing-CSRF 403. Assert HSTS carries `max-age` per policy. With `secure(false)`, verify the app writer emits no HSTS. Never treat MockMvc as TLS.

### Exercise J — Verifying HSTS Values and Proxies

Test a staging HTTPS ingress with reverse-proxy TLS termination. Verify final HSTS on public responses, valid `max-age`/`includeSubDomains`, and trusted forwarded headers. Never trust client-spoofed `X-Forwarded-Proto`.

### Exercise K — CSP on HTML Errors

Create an HTML error page using the app's layout. Verify CSP has `frame-ancestors 'none'` and `object-src 'none'`; open the page in a browser test to check CSP enforcement. Never assert CSP on a JSON 500 alone and conclude HTML error pages are safe.

### Exercise L — `Referrer-Policy` and `Permissions-Policy`

Configure `Referrer-Policy: strict-origin-when-cross-origin` and `Permissions-Policy: camera=(), geolocation=()` if your app uses those policies. Write tests checking values on 200/403. Explain why opt-in headers must not be assumed as defaults.

### Exercise M — Error Body Redaction

Produce 400/401/403/500 API responses with an error envelope. Verify bodies leak zero passwords, JWTs, CSRF tokens, stack traces, or DB paths, while asserting `Cache-Control` and `Content-Type`. Explain why security headers cannot scrub data already leaked in response bodies.

### Exercise N — CORS Preflight and Actual POST

Enable a CORS allowlist for an SPA. OPTIONS needs no CSRF and returns Allow-Origin/Methods/Headers when valid. Actual POST from an allowed Origin missing CSRF still returns 403. Test untrusted Origins receive no allow-origin. Never demand CSP on every preflight rejection.

### Exercise O — Multiple Chains

Configure a JWT-only API chain and a browser session chain with different CSPs. Verify anonymous API 401 uses the API CSP while anonymous browser 302 uses the browser CSP. Swap `@Order` in a test branch to observe chain shadowing caught.

### Exercise P — Static Asset Caching

Create a versioned JavaScript/CSS resource. Design `Cache-Control` for the asset and verify nosniff/`Content-Type` per policy. Contrast with private HTML `no-store`; never apply one cache expectation to every resource.

### Exercise Q — Firewall Errors and WAF Errors

Send a URL/HTTP method rejected by `StrictHttpFirewall` or a staging WAF. Identify the response owner via logs; verify final security headers at the right layer. Never disable the firewall just to force CSP tests to pass.

### Exercise R — `ERROR` Dispatcher

Using an embedded Servlet container, send a GET to a throwing endpoint. Check whether `DispatcherType.ERROR` affects authorization and header writers. If `/error` redirects to login, design a proper error-dispatch policy without dropping all security filters.

### Exercise S — Early Response Commit

Use a controlled test-only handler that intentionally commits the response before throwing an exception (never on a production endpoint). Observe final HTTP status/headers and server logs. Explain why committed responses cannot arbitrarily revise CSP/cache or status.

### Exercise T — Mutation Test

In a test-only branch, remove CSP, remove the referrer writer, disable default headers, change HSTS policy, disable CSRF, and drop filter registration one by one. Record which tests fail; restore configs immediately afterward and never leave weak configs in production.

## 35. Self-Check Questions

**1. Why must security headers also be tested on error responses?**  
Error pages can contain HTML, private data, or be framed/cached; a working happy path does not prove failure paths are safe.

**2. Which layer does `HeaderWriterFilter` belong to?**  
It is a filter in the Spring Security Servlet chain using `HeaderWriter`s to add security response headers.

**3. If `HeaderWriterFilter` is in the app, does every HTTP 403 carry CSP?**  
No. WAFs, CORS filters, the HTTP firewall, or containers can generate responses before the header writer or outside the app.

**4. Is CSP enabled by default in Spring Security?**  
No. It normally must be explicitly configured per frontend/threat model.

**5. What value does `X-Content-Type-Options` normally use?**  
`nosniff`.

**6. What is the common default for `X-Frame-Options`?**  
`DENY` when header defaults apply and are not customized.

**7. How does CSP `frame-ancestors` differ from `frame-src`?**  
`frame-ancestors` controls which pages may embed your document; `frame-src` controls which iframes your document may load.

**8. Why not assert only that a CSP header exists?**  
An overly broad policy still emits the header; test meaningful directives and browser enforcement when appropriate.

**9. When does HSTS normally appear?**  
When Spring Security sees the request as HTTPS/secure and the HSTS writer is enabled; also verify public HTTPS behavior.

**10. Does MockMvc's `secure(true)` perform TLS?**  
No. It only simulates the request secure flag.

**11. Is HSTS `max-age=0` equivalent to a long-term HTTPS requirement?**  
No. It usually means clearing the HSTS policy, so checking header existence alone is insufficient.

**12. Must a 204 always include a JSON `Content-Type`?**  
No. 204 has no response body, so `Content-Type` may be absent.

**13. Is a CSRF token a mandatory response header on every 204 POST?**  
No. The CSRF filter checks submitted request tokens; token issuance via forms/cookies/endpoints is a separate protocol.

**14. How does a 302 login redirect differ from a controller 302?**  
The response source differs: security entry point vs. MVC. Both may share core security headers while differing in `Location`/cookies.

**15. Does every 401 carry `WWW-Authenticate: Bearer`?**  
No. Challenge headers depend on the entry point/Basic/Bearer; a simple `HttpStatusEntryPoint` need not emit one.

**16. Does a missing-CSRF 403 differ from a missing-`ROLE_ADMIN` 403?**  
The CSRF filter checks tokens while authorization checks permissions; identical status does not prove identical source.

**17. If an anonymous GET to an unknown path returns 302 login instead of 404, is that abnormal?**  
No. Authorization can reject before MVC handler mapping; use an authenticated request to test MVC 404.

**18. Does an explicit `ResponseEntity.status(500)` test unhandled `ERROR` dispatches?**  
No. That is an intentionally returned MVC response, unlike an exception routed to the container error pipeline.

**19. Why might MockMvc throw an exception instead of returning 500?**  
It does not always fully simulate container error dispatches; unresolved exceptions can propagate to the test.

**20. For which responses is `Cache-Control: no-store` important?**  
User-specific data, tokens, private HTML/APIs, and certain error responses; public static assets can use different policies.

**21. Are `Referrer-Policy` and `Permissions-Policy` always included in defaults?**  
No. Expect them only when the app explicitly configures them.

**22. Is CORS `Allow-Origin` the same as CSP or CSRF?**  
No. CORS governs cross-origin browser access; CSP restricts resource/script policies; CSRF validates unsafe request tokens per threat model.

**23. Does preflight OPTIONS need a submitted CSRF token?**  
Normally no. It declares intended methods and header names; the actual POST sends the token value.

**24. Where can a CORS 403 lacking CSP come from?**  
`CorsFilter` may reject before `HeaderWriterFilter`; identify the response owner.

**25. Why do multiple `SecurityFilterChain`s need separate header tests?**  
The first matching chain is selected, and each chain can configure different headers and entry points.

**26. Does `web.ignoring()` make Spring Security headers disappear?**  
It skips the security chain for the request, so that chain's header writers do not run; proxies/servers might still write other headers.

**27. What if CSP on 200 is right yet browsers still report CSP violations on the login page?**  
Login/error pages may use different HTML/sources/nonces; inspect the real browser document and the CSP policy applied to that route.

**28. Which tests verify real TLS/proxies/HSTS?**  
HTTP/HTTPS integration via public staging ingress and browsers, not MockMvc `secure(true)` alone.

**29. If security headers are right yet the error body leaks a stack trace, is it safe?**  
No. Test body redaction, privacy, authentication, and caching separately.

**30. How do you know a header regression test is not a false positive?**  
Real filters run, the right chain is selected, positive/negative checks cover all response owners, policy values are asserted, and HTTP/browser tests supplement where needed.

## 36. Architectural Takeaways

- **Security headers are not just for 200.** Test 204, 302, 400, 401, 403, 404, and 500 per response owner.
- **`HeaderWriterFilter` operates inside the Servlet `SecurityFilterChain`**, so browser successes/errors from the chain and MVC can share core headers. Responses from WAFs/firewalls/containers before the chain may need policies at another layer.
- **Defaults do not include every header.** Nosniff, frame/cache/HSTS are common defaults, whereas CSP/`Referrer-Policy`/`Permissions-Policy` require explicit configuration depending on version and threat model.
- **HSTS depends on HTTPS.** MockMvc `secure(true)` tests Spring's writer behavior, not TLS, forwarded headers, or browser HSTS caches. Test public ingress separately.
- **CSP must assert directives, not just existence.** Check `object-src`, `base-uri`, `frame-ancestors`, nonces/hashes/`connect-src` per real UI; CSP on JSON does not replace HTML/browser tests.
- **`X-Frame-Options` and CSP `frame-ancestors` should align** to curb clickjacking, including on login/error pages.
- **`Cache-Control` depends on data sensitivity and resource type.** Private responses/error pages may need `no-store`; static immutable assets use different caching strategies.
- **401/403 carry headers too, yet for different reasons.** Missing/valid CSRF pairs, USER/ADMIN privilege tests, and API authentication entry points separate response owners.
- **Explicit controller 500s differ from unhandled exceptions via `ERROR` dispatch.** MockMvc cannot replace real Servlet container tests, especially once responses commit.
- **CORS is a separate policy.** Preflight OPTIONS submits no CSRF token value; actual POSTs still need authentication/CSRF, and CORS denials can occur before the header writer.
- **Multiple security chains must be tested individually.** `permitAll()` stays in the chain, whereas `web.ignoring()` or no matching chain can cause Spring Security headers to vanish.
- **Regression suites must test both policies and filter setup.** A header present on a response proves neither that the chain actually ran nor that the policy is strict enough.
- **Use HTTP/HTTPS/ingress/browser integration when needed** to verify TLS/HSTS, CSP enforcement, proxy-owned errors, cookies, caching, Servlet error pages, and static resources.
