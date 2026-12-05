# Completing the Mock, Real-HTTP, and Browser Test Suite

## 1. Practice Context and Goals

In the **Integrated Practice** section of the **SPRING_SECURITY_HTTP_PROTECTION** module, the final task is building a test suite capable of proving that HTTP and browser defenses work properly in a **Spring Security** system. Coverage spans CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions/cookies, and access control across both Servlet and Reactive stacks.

A MockMvc test returning `403 Forbidden` proves a request was rejected inside the simulated environment. It **does not** prove the reverse proxy forwards headers properly, the browser blocks inline scripts, or the delivered cookie carries `Secure`. Conversely, a browser reporting "blocked by CORS" **does not** prove server-side data remained unchanged.

This practice uses **three complementary verification tiers**:

1. **In-process simulation:** MockMvc for Servlet and WebTestClient bound to the ApplicationContext for WebFlux. Focuses on filter chains, authentication, authorization, CSRF, CORS, and security headers inside the test environment.
2. **Real HTTP over network ports:** clients sending requests to a running app through an HTTP server, TLS terminator, or reverse proxy. Focuses on sessions/cookies, final response headers, URL normalization, forwarding, and integration mismatches.
3. **Real browser:** Playwright or an equivalent browser driver. Focuses on CSP, HSTS, browser-enforced CORS, iframes, cookie behavior, and user journeys.

The deliverable is **a reproducible test suite** containing both valid flows and simulated attacks, a coverage table, behavioral evidence, clear PASS/FAIL criteria, and a method to diagnose disagreements across the three tiers.

> All `*.example.test` addresses and endpoints below are illustrative. Run tests against an authorized staging environment or test fixture using test accounts and synthetic data. Never treat expected results in documentation as live verification of an unexecuted system.

## 2. Selecting the Sample System and Clarifying Protection Boundaries

Suppose the system consists of two applications:

- **Servlet Portal** at `https://portal.example.test` using Spring MVC, form login, and `JSESSIONID` session cookies. Routes: `GET /login`, `GET /dashboard`, `POST /settings/email`, `POST /logout`, and `GET /admin`. After a valid email update, the endpoint returns `204 No Content`.
- **Reactive API** at `https://api.example.test` using Spring WebFlux and bearer JWT authentication. `GET /api/me` requires scope `profile:read`. JavaScript at `https://portal.example.test` is allowed to call the API with an `Authorization` header via exact CORS configuration.
- **Reverse proxy** at the public boundary terminates HTTPS and forwards requests to the apps; it can modify `Host`, `X-Forwarded-Proto`, response headers, and cookies.
- **Frontend assets:** `/js/app.js`, `/css/app.css`; optionally an SDK from an approved CDN.

For the portal, CSRF is critical because browsers auto-attach session cookies. For an API accepting only bearer tokens explicitly added by JavaScript to `Authorization`, CSRF depends on real auth mechanics: **consider omitting CSRF only when certain no cookie, HTTP Basic, or other auto-sent credential authenticates that path**.

~~~mermaid
flowchart LR
    M["MockMvc / WebTestClient<br/>in-process simulation"]
    H["HTTP client<br/>networked requests"]
    B["Real browser<br/>Playwright"]
    F["Spring Security chain"]
    P["Reverse proxy / TLS"]
    S["Session, API, data"]
    R["Evidence report"]

    M --> F
    H --> P --> F
    B --> P
    F --> S
    M --> R
    H --> R
    B --> R
~~~

The three tiers differ in **which software actually participates**. MockMvc does not fully simulate TLS, the Servlet container, or reverse proxies; WebTestClient bound to ApplicationContext does not exercise network sockets; HTTP clients do not enforce CSP/CORS like browsers; Playwright tests browsers without replacing direct server access-control tests.

### 2.1. Hypotheses to Refute Through Testing

| ID | Threat | Safe Behavior to Prove |
|---|---|---|
| T01 | POST email change using session with missing/wrong CSRF token | Data unchanged; valid token for matching session succeeds |
| T02 | Unknown origin requests CORS API | Denied read permission; valid origin receives exact CORS headers |
| T03 | Page runs injected script or foreign-origin script | Enforced CSP blocks payload; legitimate scripts still run |
| T04 | Admin page embedded inside another site's frame | Browser blocks frame rendering per `frame-ancestors`/X-Frame-Options |
| T05 | HTTPS/HSTS config fails to reach browser | Final HTTPS response carries policy; redirects and browser behavior verified |
| T06 | Session cookie lacks secure flags or ID stays fixed on login | Cookie has expected flags; session fixation protection rotates ID |
| T07 | Old session still accesses data after logout | Old session loses authentication |
| T08 | Abnormal path bypasses filters or matchers | Request rejected or never reaches sensitive content |
| T09 | Reactive API grants access without token or scope | Accurate 401/403; valid-scope token succeeds |
| T10 | Headers/proxy diverge across routes or status codes | Final response headers verified on normal HTML, errors, login, redirects |

**Oracle principle:** every test must pre-define preconditions, the request, system state impact, expected response, and observable evidence. "Returned 403" alone cannot distinguish CSRF, authorization, firewall, or proxy-tier blocks.

## 3. Dividing Responsibilities Cleanly Across the Three Tiers

| Behavior | MockMvc / WebTestClient | Real HTTP | Real Browser |
|---|---|---|---|
| Missing CSRF token | **Primary:** verify 403 and unchanged data | **Supplementary:** real token/cookie over wire | **Supplementary:** form rendered, token sent |
| Authorization and JWT | **Primary:** chain permissions | **Primary:** signature, issuer/audience, real token | Verifies login/API call journey |
| CORS preflight | Inspects filter config | Checks status/headers behind proxy | **Primary:** browser grants/denies response read |
| CSP and inline scripts | Confirms header carries policy | Checks final policy | **Primary:** scripts blocked/executed |
| Clickjacking | Confirms header | Checks headers behind proxy | **Primary:** iframe does not render |
| HSTS | Checks only under `secure(true)` | Checks header and redirects | Verifies browser policy caching |
| Cookie `Secure`/`HttpOnly`/`SameSite` | Checks `Set-Cookie` in test | Inspects cookie behind proxy | **Primary:** browser stores/sends per policy |
| Session rotation/logout | Tests filter/state logic | Checks whether real credential still works | Checks full login/logout cycle |
| HTTP firewall/path encoding | Checks matchers, preliminary rejection | **Primary:** path through proxy and real server | Supplements with browser navigation |
| Headers on error/redirect pages | Tests selected routes | **Primary:** final response per route | Confirms user-facing error handling |

You do not have to duplicate every test across all three tiers. It is better to assign one **primary source of truth** per behavior and cross-check at boundaries prone to drift.

## 4. Preparing Environment, Fixtures, and Test Data

### 4.1. Define a Testable Contract

Before writing tests, agree on the sample application's contract:

| Endpoint | Valid Condition | Expected Result |
|---|---|---|
| `GET /login` | Accessible before login | HTTP 200, login form |
| `GET /dashboard` | Session-authenticated | HTTP 200, accurate CSP |
| `POST /settings/email` | Valid session, valid CSRF token, valid email | HTTP 204, email updated |
| `GET /admin` | Session with ADMIN role | HTTP 200 |
| `POST /logout` | Valid session and CSRF token | Invalidates session, redirects per design |
| `GET /api/me` | Valid JWT with `SCOPE_profile:read` | HTTP 200, subject-matched data |
| `GET /api/me` | No JWT | HTTP 401 |
| `GET /api/me` | Valid JWT lacking scope | HTTP 403 |

If your real app returns 200/302 instead of 204 or uses different scope names, update the test oracle to match the real contract. Never alter server behavior solely to satisfy an arbitrary sample assertion.

### 4.2. Fixture Setup

Prepare:

1. Regular user account `learner`, admin account `admin-test`, and a second user to catch cross-user data leaks.
2. Initial email record readable after POST; negative tests must verify **zero side effects**, not just status codes.
3. A staging-only fixture page such as `/test-fixtures/csp-inline` containing **an inline script intentionally placed by QA** to prove CSP blocks it; the fixture must serve the same CSP policy as production HTML.
4. A foreign-origin fixture site such as `https://attacker.example.test` hosting an iframe and a form targeting the portal.
5. One valid CORS origin: `https://portal.example.test`. Requests from `https://attacker.example.test` act as negative cases.
6. Valid TLS certificates in the runtime environment, traffic routed through the proxy, and a direct-to-app comparison path if needed.

**Isolation:** never use real user accounts; clean up test data afterward; record build version, config revision, browser version, and stack (Servlet or Reactive). Automated tests must be independent: reset state or transactions cleanly without relying on prior test order.

### 4.3. Test Dependencies

For Spring Boot, the two standard dependency sets are `spring-boot-starter-test` and `spring-security-test` matching the app version. WebTestClient needs reactive test components, and Playwright needs its browser runtime and config. Snippets below follow the `SecurityFilterChain`/`SecurityWebFilterChain` generation of Spring Security; align imports, packages, and starters to your exact version.

Do not add extra dependencies just to duplicate behaviors already covered equivalently; prioritize tests that catch real regressions.

## 5. Tier 1 — MockMvc: Testing Spring Security Servlet

### 5.1. Sample Configuration to Trace Test Paths

Illustrative Servlet security chain:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class PortalSecurityConfig {

    @Bean
    SecurityFilterChain portalSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/js/**", "/css/**", "/error").permitAll()
                .requestMatchers("/admin", "/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId())
            )
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; " +
                    "script-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "frame-ancestors 'none'"
                ))
                .frameOptions(frame -> frame.deny())
            );

        return http.build();
    }
}
~~~

This is an example chain. Spring Security emits several default headers, yet **CSP must be configured per app**. With multiple `SecurityFilterChain` beans, verify chain ordering and `securityMatcher`: each request runs only the first matching chain. Never assume a route is protected simply because a config bean exists.

### 5.2. Positive and Negative CSRF Tests

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfServletTest {

    @Autowired MockMvc mvc;

    @Test
    void signedInUserCannotPostWithoutCsrf() throws Exception {
        mvc.perform(post("/settings/email")
                .with(user("learner").roles("USER"))
                .param("email", "new@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void signedInUserCannotPostWithInvalidCsrf() throws Exception {
        mvc.perform(post("/settings/email")
                .with(user("learner").roles("USER"))
                .with(csrf().useInvalidToken())
                .param("email", "new@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void signedInUserCanPostWithValidCsrf() throws Exception {
        mvc.perform(post("/settings/email")
                .with(user("learner").roles("USER"))
                .with(csrf())
                .param("email", "new@example.test"))
            .andExpect(status().isNoContent());
    }
}
~~~

Here `POST /settings/email` is assumed to return 204. In a real project, align request encoding, validation, permissions, and exact HTTP result with the controller.

**Essential verification:** query the email before and after from a repository or meaningful test double to prove the two rejected requests **made zero data changes** and the valid-token request **updated it accurately**. Reset state between tests. Checking only 403 could mask rejections caused by missing login or roles, rendering the negative CSRF test meaningless.

`with(user(...))` creates a MockMvc authentication; it **does not fully simulate browser cookies/sessions created by a real login**. `with(csrf())` supplies a test-appropriate token to exercise filter logic; supplement with real HTTP/browser tests verifying actual rendered forms and cookies.

### 5.3. Testing Authorization and Headers

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class PortalHeadersAndAccessTest {

    @Autowired MockMvc mvc;

    @Test
    void ordinaryUserCannotReadAdmin() throws Exception {
        mvc.perform(get("/admin")
                .with(user("learner").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void dashboardHasCspAndFrameProtection() throws Exception {
        mvc.perform(get("/dashboard")
                .with(user("learner").roles("USER"))
                .secure(true))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("frame-ancestors 'none'")))
            .andExpect(header().string("X-Frame-Options", "DENY"));
    }

    @Test
    void secureLoginResponseHasHsts() throws Exception {
        mvc.perform(get("/login").secure(true))
            .andExpect(status().isOk())
            .andExpect(header().exists("Strict-Transport-Security"));
    }
}
~~~

In MockMvc, `secure(true)` marks the request as HTTPS for the filter chain without creating a real TLS socket. Spring Security emits HSTS on secure responses per config and defaults; asserting the header in MockMvc only proves the filter layer emitted it under simulated conditions.

Note: MVC redirects or view handlers may return different statuses than shown here—adjust tests to match your contract rather than asserting `status().isOk()` universally on login/logout routes.

### 5.4. Signs a MockMvc Suite Is Creating False Confidence

| Sign | Why It Is Insufficient | How to Supplement |
|---|---|---|
| Every test uses `@WithMockUser` or `with(user(...))` | Skips real login, cookie rotation, and logout | Real HTTP/browser tests with server-issued sessions |
| Asserts only 403 status | Does not verify rejection reason or unchanged data | Check principal/route, logs, and DB state |
| Tests only `GET /dashboard` | Misses login, error, admin, and redirect routes | Full URL + status code matrix |
| Seeing CSP header marked as "XSS PASS" | MockMvc does not execute JavaScript | Browser test against inline-script fixture |
| HSTS tested only with `secure(true)` | Does not verify TLS or proxy config | `curl` HTTPS through edge plus browser test |
| Weird path blocked in MockMvc | Container or proxy may normalize URLs differently | Send raw HTTP via `--path-as-is` through proxy |

## 6. Tier 1 — WebTestClient: Testing Spring Security Reactive

### 6.1. A `SecurityWebFilterChain` for a Bearer API

Example for a **bearer-JWT-only** API with no session-cookie authentication:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.http.HttpMethod;

@Bean
SecurityWebFilterChain apiChain(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchanges -> exchanges
            .pathMatchers(HttpMethod.GET, "/api/me")
                .hasAuthority("SCOPE_profile:read")
            .anyExchange().authenticated()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults()))
        .csrf(csrf -> csrf.disable())
        .cors(Customizer.withDefaults())
        .build();
}
~~~

`csrf(...disable())` applies strictly under the bearer-only premise. For WebFlux endpoints using form login or cookie authentication, evaluate CSRF and test tokens just like Servlet—never generalize "stateless API so disable CSRF" blindly across all APIs.

When `cors(Customizer.withDefaults())` is enabled, provide a matching CORS configuration using **Reactive** types, not Servlet's `UrlBasedCorsConfigurationSource`:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(
        List.of("https://portal.example.test"));
    config.setAllowedMethods(List.of("GET", "OPTIONS"));
    config.setAllowedHeaders(
        List.of("Authorization", "Content-Type"));

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", config);
    return source;
}
~~~

With explicit bearer headers and no cross-origin cookies, `allowCredentials(true)` is omitted here. If cookies are required, design carefully, avoid `Access-Control-Allow-Origin: *` with credentials, and re-evaluate CSRF.

### 6.2. Binding WebTestClient to ApplicationContext

At the mock tier, bind `WebTestClient` directly to the Spring `ApplicationContext` with Spring Security test support:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ApiReactiveSecurityTest {

    @Autowired ApplicationContext context;
    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    @Test
    void withoutTokenIsRejected() {
        client.get().uri("/api/me")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void tokenWithoutScopeIsForbidden() {
        client.mutateWith(mockJwt().authorities(
                new SimpleGrantedAuthority("SCOPE_other")))
            .get().uri("/api/me")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void tokenWithRequiredScopeSucceeds() {
        client.mutateWith(mockJwt().authorities(
                new SimpleGrantedAuthority("SCOPE_profile:read")))
            .get().uri("/api/me")
            .exchange()
            .expectStatus().isOk();
    }
}
~~~

Assumes `GET /api/me` exists and returns 200 when authorized. `mockJwt()` tests **authorization rules** in Spring Security; it **does not prove JWT signatures are verified, issuers/audiences match, or expired tokens fail**. Cover those with decoder integration tests or real networked bearer HTTP tests.

### 6.3. Testing CORS at the Mock Tier

With the CORS bean above, verify preflight independently:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

// client configured as in Section 6.2.
@Test
void allowedOriginReceivesCorsHeader() {
    client.options().uri("/api/me")
        .header(HttpHeaders.ORIGIN,
            "https://portal.example.test")
        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
        .exchange()
        .expectHeader().valueEquals(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
            "https://portal.example.test");
}

@Test
void untrustedOriginIsNotGrantedCorsAccess() {
    client.options().uri("/api/me")
        .header(HttpHeaders.ORIGIN,
            "https://attacker.example.test")
        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
        .exchange()
        .expectHeader().doesNotExist(
            HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN);
}
~~~

These are **methods added to the test class** owning `client`, not a separate Java class. A rejected preflight may return 403 or omit allow headers depending on configuration; the key oracle is granting no access to foreign origins.

CORS is not authorization. Even for an allowed origin, the API must still return 401/403 without valid auth/permissions. `curl` with a forged `Origin` still hits the server: browsers enforce CORS on script reads.

## 7. Tier 2 — Real HTTP Tests from an Out-of-Process Client

Real HTTP testing runs the app on an HTTP(S) port, ideally mirroring the staging path:

~~~text
HTTP client
    -> DNS / HTTPS / reverse proxy
    -> Servlet container or Netty
    -> Spring Security chain
    -> Controller/Handler
    -> Data store
~~~

Examples use `curl` (on Windows PowerShell, call `curl.exe` to avoid PowerShell's `curl` alias). Commands target the test environment and **never** pass `-k/--insecure`, because skipping TLS verification invalidates HTTPS verification.

### 7.1. Inspecting Final HTTPS Responses and Headers

~~~bash
curl -sS -D - -o /dev/null \
  "https://portal.example.test/login"
~~~

In the output, verify:

- `Content-Security-Policy` vs. `Content-Security-Policy-Report-Only`: **distinguish** Enforce from reporting-only; only Enforce blocks execution.
- `Strict-Transport-Security`: present on HTTPS responses with policy-aligned `max-age`, `includeSubDomains`, and rollout timing.
- `X-Content-Type-Options: nosniff`, `X-Frame-Options` if used, `Referrer-Policy`, `Cache-Control`: compare against requirements.
- `Set-Cookie`: check when the endpoint actually issues cookies; many GETs do not create a new session.
- `Location` on redirects: confirm accurate scheme/host behind the reverse proxy.

For login-protected `/dashboard`, a cookieless request receives 302 or 401 and **does not** prove dashboard headers. Use a real logged-in session when inspecting the 200 dashboard response.

If multiple CSP headers exist, browsers intersect all enforced policies; a stricter header can block scripts permitted by the app's own policy. Always inspect final proxied responses, not just Spring beans.

### 7.2. Testing CORS Preflight Over the Network

Valid origin:

~~~bash
curl -sS -i -X OPTIONS \
  "https://api.example.test/api/me" \
  -H "Origin: https://portal.example.test" \
  -H "Access-Control-Request-Method: GET" \
  -H "Access-Control-Request-Headers: authorization"
~~~

Invalid origin:

~~~bash
curl -sS -i -X OPTIONS \
  "https://api.example.test/api/me" \
  -H "Origin: https://attacker.example.test" \
  -H "Access-Control-Request-Method: GET" \
  -H "Access-Control-Request-Headers: authorization"
~~~

Confirm the valid origin receives `Access-Control-Allow-Origin: https://portal.example.test` with expected methods/headers, while the foreign origin receives no allow headers. Actual requests must still validate the bearer token. Verify preflight runs **before** auth enforcement when required by CORS, as preflights omit bearer tokens.

**Limitation:** `curl` inspects only HTTP responses. Proving browsers block foreign-origin JavaScript from reading responses requires browser tests. Simple HTML form POSTs can still be dispatched without read permission; CORS never replaces CSRF.

### 7.3. Testing CSRF with Real Cookies and Tokens

For a form-login portal, run a **single-session** HTTP sequence:

1. GET `/login`, save the cookie jar, and extract the server-issued CSRF token from the form or token endpoint.
2. POST login with test credentials, cookie jar, and valid CSRF token; confirm login succeeds.
3. POST `/settings/email` while logged in, **omitting the CSRF token**, while sending the valid cookie.
4. Confirm rejection and verify the email **did not change**.
5. POST again with a valid token from that session; confirm the email updated.
6. Replay another session's token or a tampered token; confirm rejection.
7. Log out and replay the old cookie against a protected route; confirm access is denied.

`curl --cookie-jar`, `--cookie`, and `--data-urlencode` work here, though token extraction depends on form rendering (hidden input, header, cookie repo, etc.). Never copy real token values or passwords into docs or logs. With deferred tokens or custom request handlers, follow the live flow instead of assuming a `_csrf` input always exists.

**Do not invalidate the test's purpose:** an unauthenticated POST returning 403 does not prove CSRF protects logged-in users from mutations. Verify authentication and permissions first before running the negative CSRF probe.

### 7.4. Testing URLs and HTTP Firewall Behind a Proxy

To expose mismatches across URL normalization tiers, send crafted requests to restricted routes—variants with semicolons, duplicate slashes, URL-encoded slashes, or double encoding—alongside canonical URLs:

~~~bash
curl --path-as-is -i \
  "https://portal.example.test/admin/..;/dashboard"
~~~

This is a single probe with an abnormal path; **do not assume** every server returns the same status code. One stack returns 400/403, a proxy rejects it, or an app normalizes prior to matching. The oracle must confirm **zero authorization bypasses and zero privileged content leaks**.

Compare requests logged at the proxy (when viewable) against which handler/controller actually executed. Recording only "HTTP 404" while a sensitive handler ran could hide a bug. Preserve `Host`, scheme, encoded paths, and methods within authorized diagnostic logs.

## 8. Tier 3 — Browser Testing with Playwright

The browser tier is indispensable for CSP, CORS, HSTS, and iframes. Examples below use Playwright Test with TypeScript, `baseURL` pointing to staging, and fixture-provisioned test accounts with no hardcoded passwords in the repo.

### 8.1. Browser Test Setup

Minimal config example:

~~~ts
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  use: {
    baseURL: 'https://portal.example.test',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    ...devices['Desktop Chrome']
  },
  retries: 1,
  timeout: 30_000
});
~~~

In CI, limit sensitive data in traces and HARs—traces capture HTML, cookies, and requests. Run against dedicated automation data and enforce artifact retention policies.

### 8.2. Proving CSP Actually Blocks Inline Scripts

Expose a staging route `/test-fixtures/csp-inline` serving HTML under the **exact same enforced CSP** as the portal, containing an inline script without a nonce/hash:

~~~html
<h1>CSP fixture</h1>
<script>window.__cspProbeRan = true;</script>
<script src="/js/app.js" defer></script>
~~~

The inline script must be blocked while `'self'` `/js/app.js` loads cleanly. Before navigating, attach a listener in Playwright for CSP violation events:

~~~ts
import { test, expect } from '@playwright/test';

test('CSP blocks inline script on live HTML', async ({ page }) => {
  await page.addInitScript(() => {
    (window as any).__violations = [];
    document.addEventListener('securitypolicyviolation', (event) => {
      (window as any).__violations.push(event.effectiveDirective);
    });
  });

  await page.goto('/test-fixtures/csp-inline');

  const result = await page.evaluate(() => ({
    ran: Boolean((window as any).__cspProbeRan),
    directives: (window as any).__violations as string[]
  }));

  expect(result.ran).toBe(false);
  expect(result.directives.some((name) =>
    name.startsWith('script-src'))).toBe(true);
});
~~~

Ensure no other script sets `__cspProbeRan`. Note that scripts inserted via `innerHTML` do not execute **even without CSP**; never rely solely on `innerHTML` script injection as a CSP test. Place the inline script directly in parser-evaluated HTML.

With nonce/hash CSP, include one un-nonced/un-hashed script and one properly nonced/hashed script as a positive control. Remember `Report-Only` lets scripts execute while firing violation events: always verify the **Enforce** header.

### 8.3. Verifying Clickjacking Protection via Iframe

Create a fixture page at `https://attacker.example.test/frame-check`:

~~~html
<h1>External origin</h1>
<iframe
  src="https://portal.example.test/admin"
  title="admin-iframe">
</iframe>
~~~

When opened in a browser, CSP `frame-ancestors 'none'` or `X-Frame-Options: DENY` must prevent the admin document from rendering inside the frame. Capture the framing rejection in DevTools/Playwright and verify sensitive content never renders inside the frame.

**Do not expect the `<iframe>` DOM element to vanish:** browsers keep the `<iframe>` node while refusing to render the target document. Assert that the target document failed to load as a valid frame and check headers on **the embedded page's response**. If `/admin` redirects to `/login` when logged out, also run the test with an authenticated session rather than proving only that `/login` blocks framing.

### 8.4. Verifying Real Cookies and Sessions

In a browser context logged in with a fixture account:

~~~ts
import { test, expect } from '@playwright/test';

test('session cookie has expected attributes', async ({ page }) => {
  // Login must run via real login fixture/helper
  // before the assertions below.

  const cookies = await page.context().cookies(
    'https://portal.example.test');
  const session = cookies.find((cookie) =>
    cookie.name === 'JSESSIONID');

  expect(session).toBeDefined();
  expect(session?.secure).toBe(true);
  expect(session?.httpOnly).toBe(true);
  expect(session?.sameSite).toBe('Lax');
});
~~~

Cookie name and `SameSite` policy depend on your configuration; check requirements and confirm the cookie was actually issued in the session before failing. To verify rotation, record a pre-login session identifier, perform real login, compare the post-login ID, then log out and attempt accessing a protected route with the old cookie.

Never save raw cookie values in screenshots, CI logs, or commits. Playwright `storageState` files contain session tokens; protect them as secrets and never share publicly.

### 8.5. Verifying CORS from a Cross-Origin Context

Navigate to `https://attacker.example.test` and run `fetch` against the API:

~~~ts
import { test, expect } from '@playwright/test';

test('unknown origin cannot read API via fetch', async ({ page }) => {
  await page.goto('https://attacker.example.test/cors-check');

  const outcome = await page.evaluate(async () => {
    try {
      await fetch('https://api.example.test/api/me', {
        method: 'GET',
        credentials: 'omit',
        headers: { Authorization: 'Bearer invalid-test-token' }
      });
      return 'resolved';
    } catch {
      return 'rejected';
    }
  });

  expect(outcome).toBe('rejected');
});
~~~

Normally `Authorization` triggers preflight and CORS rejects the foreign origin. **To make the test meaningful:** confirm the API emits no CORS allow-origin for this origin. Both missing CORS and network/TLS errors reject `fetch`, so inspect DevTools/Network evidence to confirm the cause.

To verify the **allowed origin**, visit `https://portal.example.test` and call the API with a valid test bearer token. Observe preflight (if any), HTTP 200, and valid payload. Testing a foreign origin with a dummy token does not prove secrecy for **valid tokens**; test CORS isolation independently of auth using a valid test token in tightly controlled staging while inspecting server statuses/headers in parallel. Never equate "CORS blocked reading" with "the server didn't process the request."

### 8.6. HSTS and Browser Behavior

Verify two separate requirements:

- **Delivery:** final HTTPS document responses include `Strict-Transport-Security` with policy-compliant `max-age`, preserved through proxies.
- **Enforcement:** after caching HSTS for the test host, navigating to `http://portal.example.test` upgrades to HTTPS inside the browser.

Browsers accept HSTS only over valid HTTPS, and **the very first HTTP visit before HSTS is cached** still relies on safe edge redirects. HSTS preload is a separate deployment commitment and cannot be inferred from a single redirect test.

Never mutate or wipe HSTS state on a shared browser profile. Use an isolated browser context/profile per integration run and check how your runner manages state before asserting persistent HSTS behavior.

## 9. Complete Matrix: Test IDs, Tiers, Oracles, and Evidence

| Test ID | Check | Primary Tier | Expected Result | Evidence |
|---|---|---|---|---|
| M01 | POST with mock session, missing CSRF | MockMvc | 403, data unchanged | Assertion + repository snapshot |
| M02 | POST with invalid CSRF token | MockMvc | 403, data unchanged | Assertion + repository snapshot |
| M03 | POST with valid token | MockMvc | 204, data updated | HTTP + repository snapshot |
| M04 | Regular user calls `/admin` | MockMvc | 403 | Status + role used |
| M05 | Simulated HTTPS receives CSP/HSTS | MockMvc | Headers present accurately | Header assertions |
| M06 | Reactive API missing JWT | WebTestClient | 401 | Test assertion |
| M07 | Mock JWT missing scope | WebTestClient | 403 | Test assertion |
| M08 | Mock JWT with valid scope | WebTestClient | 200 | Test assertion + subject-matched body |
| M09 | Foreign-origin preflight | WebTestClient | No CORS allow-origin emitted | Preflight assertion |
| M10 | Allowed-origin preflight | WebTestClient | Exact allow-origin emitted | Preflight assertion |
| H01 | HTTPS HTML behind reverse proxy | Real HTTP | CSP/HSTS/cookie/headers match | Raw proxied response |
| H02 | Session login + email change missing CSRF | Real HTTP | Rejected, data unchanged | Redacted cookie jar + before/after data |
| H03 | Login + email change with valid token | Real HTTP | Succeeds | HTTP + data state |
| H04 | Preflight for both origins | Real HTTP | Accurate CORS decision | Both raw responses |
| H05 | Unusual path encoding | Real HTTP | Zero authorization bypass | Status + route logs |
| H06 | Logout then replay old session | Real HTTP | Protected content denied | Before/after HTTP |
| H07 | Real JWT missing/bad sig/expired/bad scope | Real HTTP | Rejected per failure type | Decoder/API status + safe logs |
| B01 | Inline script blocked by CSP | Browser | Does not run, violation logged | Playwright + Console |
| B02 | Valid script executes normally | Browser | Runs with zero unexpected violations | Browser/network |
| B03 | Admin page in cross-origin iframe | Browser | Target document does not render | Console + frame observation |
| B04 | Session cookie and login/logout flow | Browser | Flags, rotation, invalidation valid | Cookie metadata + behavior |
| B05 | Foreign origin calls API via fetch | Browser | Cannot read response via CORS | Browser Network + Console |
| B06 | Allowed origin calls API | Browser | CORS permits, authz enforced | Browser Network |
| B07 | Cached HSTS upgrades HTTP to HTTPS | Browser | Browser upgrades safely | Browser network/state |
| B08 | Error/redirect pages preserve required headers | Browser + HTTP | Headers and behavior consistent | Final headers + UI |

This suite covers the module's scope; adapt it to your real architecture, policies, and endpoints. You do not need every test on both Servlet and Reactive if a threat applies to only one stack.

### 9.1. Test Acceptance Criteria

Each test records:

- **Precondition:** login state, permissions, initial data, origin, scheme, app/config revision.
- **Action:** HTTP method, URL, headers, body, or browser interaction.
- **Expected outcome:** status/headers, DOM, session, data state, and security rationale.
- **Observed outcome:** actual evidence with timestamp and environment.
- **Verdict:** `PASS`, `FAIL`, `INCONCLUSIVE`, or `NOT_APPLICABLE` with justification.

Never mark `PASS` simply because an expected status matched if it occurred for the wrong reason. For example, B05 `fetch` rejecting due to a TLS certificate error is `INCONCLUSIVE` for CORS, not `PASS`.

## 10. Pipeline Automation with Sensible Gates

A practical pipeline:

~~~mermaid
flowchart TD
    Commit["Commit app and config"]
    Unit["MockMvc / WebTestClient<br/>in-process suite"]
    Stage["Deploy build to staging<br/>TLS + proxy + test data"]
    HTTP["Live HTTP tests<br/>headers / session / firewall / JWT"]
    Browser["Playwright<br/>CSP / iframe / CORS / HSTS"]
    Report["Aggregate results and evidence"]
    Gate{"Critical FAIL<br/>or missing evidence?"}
    Accept["Candidate accepted"]
    Block["Block release / investigate"]

    Commit --> Unit --> Stage --> HTTP --> Browser --> Report --> Gate
    Gate -->|Yes| Block
    Gate -->|No| Accept
~~~

Run mock tests frequently since they are fast and close to code. Run real HTTP and browser suites against production-like deployments before releases and whenever proxies, security chains, CSP, CORS, sessions, or external SDKs change.

Evidence-backed ways to reduce test flakiness:

1. Reset fixtures and data between cases; mint per-run test accounts/tokens where needed.
2. Eliminate test-order dependencies; wait on explicit conditions (selectors/network responses) rather than fixed `sleep`s.
3. Pin CI browser/runtime versions appropriately and record upgrades.
4. Avoid cramming all UI checks into one giant test—failures become hard to attribute across CSP, CORS, auth, and backend.
5. Separate infrastructure outages (DNS, TLS, staging down) from security FAILs; bound infra retries and mark `INCONCLUSIVE` if unverified.
6. Never disable TLS checks or open wildcard CORS just to turn CI green.

## 11. Diagnosing Disagreements Across the Three Tiers

| Symptom | Likely Explanation | Next Check |
|---|---|---|
| MockMvc has HSTS, HTTPS `curl` lacks it | Proxy strips header, route skipped chain, or edge config differs | Inspect upstream and edge raw headers plus forwarded scheme |
| MockMvc has CSP, Playwright still runs inline scripts | Policy is `Report-Only`, different HTML route, inline allowed, or bad fixture | Inspect document response, enforced `Content-Security-Policy`, script source |
| WebTestClient CORS passes, browser `fetch` fails | Preflight sends extra headers, redirect, token/authz, TLS, or edge rewrites CORS | Network tab + raw preflight and actual request |
| `curl` from foreign origin reads API, browser fails | `curl` ignores same-origin policy/CORS | Never conclude CORS failed because `curl` read the body; check CORS headers |
| Tokenless POST returns 403, yet data changed | Side effect ran before filter or test misread data | Trace handlers/filters, transactions, async events, and write timing |
| Session flags right in config, browser lacks `Secure` | TLS offload, forwarded scheme, or cookie issued by another service | Inspect `Set-Cookie` behind proxy and issuing component |
| Mock HTTP firewall passes, proxied path bypasses | Proxy and app decode paths differently or matchers diverge | Trace raw path and matched route at every tier |
| CSP blocks SDK after upgrade | SDK added new scripts, iframes, connections, or origins | Triage CSP violations by directive and check vendor release notes |
| Browser login passes, JWT integration fails | Browser tests use cookies while API expects bearer-only | Verify exact credentials per route and chain |
| Logout passes, yet old cookie/token still returns 200 on API | API uses bearer tokens unaffected by portal logout | Redefine logout/revocation scope per architecture |

When investigating, trace in order: **actual network path → matched chain → final headers → browser behavior → data state**. Passing at an earlier tier never invalidates a bug caught at a later tier.

### 11.1. Pinpointing Fault Ownership

- Wrong status code or authorization in MockMvc/WebTestClient: check chain matchers, authorization rules, and test fixtures.
- Wrong headers or paths over real HTTP: check reverse proxies, app servers, forwarding, and staging config drift.
- Broken CSP/CORS/HSTS browser behavior: check document responses, script origins, preflights, browser policies, and origin/credentials.
- Corrupted data state after a rejected response: check business logic, transactions, async workers, and filter ordering.

## 12. Evidence Reporting and Completion Criteria

Minimum execution record:

~~~yaml
runId: "<run-id>"
appRevision: "<git-commit-or-build-id>"
configRevision: "<config-revision>"
environment: "staging"
browserVersion: "<if-browser-used>"
testId: "H02"
threatId: "T01"
description: "POST email change with valid session but missing CSRF token"
precondition: "Logged in cleanly, initial email recorded"
expected:
  httpStatus: 403
  dataChanged: false
observed:
  httpStatus: "<observed-value>"
  dataChanged: "<true-or-false>"
evidence:
  - "http-request-response-redacted.txt"
  - "test-data-before-after-redacted.txt"
verdict: "PASS|FAIL|INCONCLUSIVE"
owner: "<assignee>"
residualRisk: "<remaining-limit-or-risk>"
~~~

Replace placeholders with **real observations**. When archiving responses, HARs, traces, or screenshots, redact cookies, bearer tokens, CSRF tokens, real emails, and sensitive payloads. A redacted HTTP transcript preserving headers, request IDs, methods, and outcomes is proper evidence—never archive raw session secrets.

### 12.1. Practice Acceptance Criteria

The test suite design is complete when:

1. Every applicable threat T01–T10 has at least one clear **negative test**, matching positive controls where needed, and state checks beyond HTTP status.
2. For CSRF, tests prove **valid-session requests missing/with bad tokens fail with zero data mutations**, while valid-token business requests succeed.
3. For CORS, HTTP tests verify both allowed and foreign preflights, and browser tests confirm read access is granted/denied accordingly, with auth/authz tested separately.
4. For CSP and clickjacking, real browsers confirm unapproved scripts fail to execute and sensitive pages never render in frames while valid assets still run.
5. For HSTS, cookies, and sessions, final HTTPS responses and browser/login/logout flows are verified.
6. For the HTTP firewall, both normal and abnormal paths run through **the real proxy** with zero authorization bypasses.
7. For Reactive bearer APIs, missing tokens, missing scopes, valid scopes, and at least one real HTTP test for signatures/expiry/claims are included per design.
8. Reports show observed `PASS`/`FAIL`/`INCONCLUSIVE` verdicts, build/config IDs, and residual risks without folding unexecuted cases into `PASS`.

**Critical reminder:** never use an aggregate "95% tests green" rate to wave through an open critical flaw. A CSRF gap on privilege changes or an authorization bypass must be resolved regardless of passing header tests.

## 13. Final Exercises

**Exercise A — Write the Smallest Meaningful Suite.** Pick the Servlet portal with `POST /settings/email`. Design three MockMvc tests (missing token, invalid token, valid token), one real HTTP flow using cookies and tokens from login, and one browser test submitting the real form. For each test, specify before/after data checks and explain when a 403 result **is insufficient to prove CSRF**.

**Exercise B — Testing CORS and Reactive APIs.** Design WebTestClient tests for `profile:read` scope and allowed/disallowed origin preflights; inspect final responses with `curl` and test `fetch` from both origins in Playwright. Explain why `mockJwt()` does not verify token signatures and why `curl` getting 200 does not prove CORS is broken.

**Exercise C — Post-Deploy Regression Investigation.** On staging, MockMvc passes CSP/HSTS, yet the browser still executes inline scripts on an error page and the cookie lacks `Secure`. Trace the error-route chain, `Enforce` vs. `Report-Only` CSP, reverse proxy, HTTPS detection, and `Set-Cookie` behind the proxy. Specify the tests you will add so this never recurs.

**Exercise D — Acceptance Report.** Map T01–T10 to matching M/H/B tests; run available tests in an authorized environment; fill in redacted results and evidence. Record at least one residual risk and one currently inconclusive test along with a plan to gather the missing evidence.

## 14. References

- [Spring Security — Testing (Servlet)](https://docs.spring.io/spring-security/reference/servlet/test/index.html)
- [Spring Security — Testing (Reactive)](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
- [Spring Security — Protection Against Exploits (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/index.html)
- [Spring Security — Protection Against Exploits (Reactive)](https://docs.spring.io/spring-security/reference/reactive/exploits/index.html)
- [Spring Security — HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Playwright — Writing Tests](https://playwright.dev/docs/writing-tests)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
