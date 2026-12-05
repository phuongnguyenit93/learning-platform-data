# Evaluating Outcomes with Threat Models, Configurations, and Behavioral Evidence

## 1. Objectives of the Integrated Evaluation Practice

In **SPRING_SECURITY_HTTP_PROTECTION**, a Spring Security configuration is considered effective only when backed by evidence proving it defends against the exact threats present in the **target deployment context**. Seeing `csrf(Customizer.withDefaults())`, a CSP header, or a green test message is not enough to conclude the full path across the browser, reverse proxy, Spring Security, and handler is protected as intended.

This practice weaves together everything covered on **CSRF, CORS, security headers, CSP, HSTS, HTTP firewalls, sessions, and cookies** into a repeatable evaluation workflow for both Servlet and Reactive stacks.

After this lesson, learners will be able to:

1. Identify assets to protect, adversaries, attacker capabilities, trust boundaries, and expected impact.
2. Link each threat scenario to its corresponding Spring Security configuration and a testable security requirement.
3. Assemble evidence from actual configuration, HTTP requests/responses, automated tests, and browser behavior.
4. Distinguish `PASS`, `FAIL`, and `INCONCLUSIVE` (insufficient evidence), and articulate residual risk.
5. Produce an acceptance report traceable from threats to tests and deployment decisions.

**Guiding rule:**

> Every claim of "protected" must answer three questions: **Which threat is being mitigated? Which configuration governs that execution path? What evidence shows an attacker fails to achieve their goal while legitimate users continue operating normally?**

This guide presents **scenarios and expected outcomes** for learners to execute themselves. Illustrative PASS/FAIL examples are not live measurements of a running application.

## 2. Sample System and Evaluation Scope

Suppose two services are deployed behind a reverse proxy:

- **Servlet Application** at `https://portal.example.test`: Spring MVC, form login, `JSESSIONID` session cookie, pages `/dashboard`, `/account/email`, and `/admin/`. State-changing operations use the login cookie and a CSRF token.
- **Reactive Service** at `https://api.example.test`: Spring WebFlux, APIs `/api/me` and `/api/reports`, authenticated via bearer tokens in the `Authorization` header with no session cookie auth. Browsers at `https://portal.example.test` are allowed to call the API when CORS permits.
- **Reverse Proxy/CDN** terminates TLS, forwards requests to the apps, and may add or alter HTTP response headers.
- **External Services** integrated for business needs, such as an analytics SDK and vendor API endpoint; the exact source inventory must be documented.

`example.test` domains are illustrative and do not represent a real system. Servlet and Reactive are treated as two distinct apps or chains; confirm exact boundary divisions against your real architecture.

~~~mermaid
flowchart TB
    Attacker["Attacker's website"]
    Browser["User's browser"]
    Proxy["Reverse proxy / TLS"]
    MVC["Spring MVC + Session cookie"]
    API["Spring WebFlux + Bearer token"]
    Data["Account / report data"]
    External["External SDK and API"]

    Attacker -. "send cross-site request / embed frame / inject script" .-> Browser
    Browser -->|"HTTPS: portal.example.test"| Proxy
    Browser -->|"HTTPS: api.example.test"| Proxy
    Browser -->|"load approved source"| External
    Proxy --> MVC
    Proxy --> API
    MVC --> Data
    API --> Data
~~~

### 2.1. Assets to Protect

| Asset | Security Property to Preserve | Consequence of Compromise |
|---|---|---|
| Login session | Not stolen, misused, fixed in advance, or kept active after logout | Session hijacking and modifying user data |
| State-changing actions | Executed only by authenticated, authorized principals with CSRF validation when cookie-based | Unauthorized email, permission, or config changes |
| Page content and DOM | Never executes scripts injected by untrusted parties | XSS, reading browser-side data, issuing requests under the active session |
| API data | Authentication, authorization, and cross-origin read restrictions | Data leakage through APIs or privilege escalation |
| Transport and cookies | HTTPS, security headers, and cookie flags preserved across proxies | Credential leaks, downgrades, or missing protections |
| Paths and security filters | Consistent path normalization across proxy, container, firewall, and matchers | Authorization bypasses from inconsistent URL parsing |

### 2.2. Threat Actors, Capabilities, and Trust Boundaries

A strong threat model defines **what an attacker can actually do**. For example:

- **Controller of a cross-origin website:** can induce a victim's browser to visit URLs, submit forms, or attempt JavaScript API reads; cannot be assumed to read `HttpOnly` cookies or guess valid CSRF tokens.
- **Content injector into data fields:** can inject dangerous HTML/JS strings into a display name or comment; requires evaluating both output encoding and CSP.
- **Arbitrary HTTP requester:** can craft paths, methods, headers, cookies, or tokens directly against the server without browser CORS restrictions.
- **Compromised external dependency:** could alter SDK code served from an allowlisted host; requires assessing the trust granted to that code.
- **Infrastructure drift:** a reverse proxy may misreport schemes, strip headers, cache HTML containing nonces, or decode paths differently from the app.

**Trust boundaries to verify:**

1. Untrusted input → HTML/DOM.
2. External origins → browser holding an active app session.
3. Browser → reverse proxy/TLS → security filter chain → controller.
4. Servlet cookie authentication → state-changing endpoints.
5. Reactive bearer authentication → authorized resources.
6. External CDN/SDK → script execution privileges and API access.

No single control covers every boundary. For example, **CORS stops unauthorized-origin scripts from reading responses**, but does not prove a side-effecting POST is guarded against CSRF; **CSP restricts scripts and resources**, but does not replace output encoding or server-side authorization.

## 3. Turning the Threat Model into Testable Hypotheses

STRIDE helps brainstorm threat categories (spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege), yet a practical evaluation report must state **concrete attack paths**. For instance, "Attacker controls a cross-origin site while the victim is logged in and submits a form POST changing the email" is clearer than "spoofing risk."

Each threat item records: ID, asset, entry point, preconditions, impact, control, test, and residual risk.

| ID | Threat Hypothesis and Preconditions | Expected Control | Minimum Behavioral Evidence |
|---|---|---|---|
| T01 | Victim logged into Servlet via cookie; foreign site submits POST changing email without CSRF token | CSRF token on state-changing operations; matching cookie config | Tokenless POST rejected; valid-token POST succeeds |
| T02 | Foreign-origin script tries reading response from a CORS-protected endpoint | Exact CORS allowlist; server-side auth and authz | Foreign preflight receives no access; valid origin gets exact headers; unauthenticated access denied |
| T03 | Attacker injects `<script>` / inline event handlers into HTML fields | Output encoding, avoiding dangerous sinks, matching CSP | Injected script does not execute; valid internal scripts still run |
| T04 | Attacker embeds admin page inside an iframe to lure clicks | `frame-ancestors 'none'`; optionally paired with `X-Frame-Options: DENY` | Real browser refuses to render page in iframe |
| T05 | User connects over HTTP or proxy drops HTTPS policies | Edge TLS and HTTP→HTTPS redirect; HSTS on HTTPS | HTTPS response carries HSTS; HTTP redirects; live proxy flow verified |
| T06 | Session ID stays fixed across login or cookies lack protective flags | Session fixation protection; `Secure`, `HttpOnly`, `SameSite` | Pre/post-login session ID rotates when pre-login session existed; live response cookies carry expected flags |
| T07 | URLs with semicolons, encoded paths, or odd separators parse inconsistently across tiers | `StrictHttpFirewall`, explicit matchers, consistent canonicalization | Abnormal requests rejected or blocked from protected resources; canonical URLs still work |
| T08 | After logout, old session still reaches protected pages | Logout invalidation and clearing auth state | Perform valid logout; replaying old cookie fails to read protected content |
| T09 | Reactive API accepts missing bearer tokens or skips permission checks | Authentication and authorization in `SecurityWebFilterChain` | Missing token returns 401; under-scoped token returns 403; valid authorized token succeeds |
| T10 | Errors, redirects, or out-of-chain routes omit required security headers | Coverage across routes/chains and header checks on final responses | Headers verified on normal HTML, errors, login routes, and behind proxy |

This table is an **initial threat register** that evolves as new findings emerge. Add application-specific items such as WebSockets, payment iframes, CSP nonces, credentialed CORS, or multiple `SecurityFilterChain`s.

### 3.1. Prioritizing Risks

To prioritize testing, teams can use a simple scoring scale **without treating it as an absolute metric**:

- `Likelihood` from 1 to 5: from hard to exploit to readily exploitable in the current architecture.
- `Impact` from 1 to 5: from minor impact to losing control of critical data or sessions.
- `Risk = Likelihood × Impact`, scoring 1 to 25.

Illustrative example: T01 likelihood 4 × impact 4 = 16; T04 likelihood 3 × impact 3 = 9. Record the **rationale** for each score and update it once evidence arrives. A severe-impact scenario must never be signed off merely because the average score across other tests is high.

## 4. Traceability Map: Threat → Configuration → Test

All three evaluation angles must link via the same threat ID.

~~~mermaid
flowchart LR
    Threat["T01: POST email change from foreign site"]
    Config["CSRF applied to /account/email<br/>session cookie protected"]
    Positive["Authenticated POST + valid token<br/>succeeds per contract"]
    Negative["Authenticated POST, missing/invalid token<br/>403 and data unchanged"]
    Evidence["Raw response + test log<br/>DB state + revision ID"]
    Decision["PASS / FAIL / INCONCLUSIVE<br/>Residual risk"]

    Threat --> Config
    Config --> Positive
    Config --> Negative
    Positive --> Evidence
    Negative --> Evidence
    Evidence --> Decision
~~~

Traceability table for reports:

| Threat | Configuration to Verify | Negative Test | Positive Test | Evidence to Archive |
|---|---|---|---|---|
| T01 | CSRF enabled on Servlet chain, POST route not exempted | Missing/bad token → 403, data unchanged | Valid token → succeeds | Config + token-redacted request/response + before/after data state |
| T02 | CORS source for `/api/reports/**`, no credentialed wildcards | Foreign origin gets no `Access-Control-Allow-Origin` | Approved origin gets exact headers; auth/authz still enforced | Raw preflight headers + browser console/network |
| T03 | CSP on HTML responses plus output encoding | Simulated inline script does not run | Internal script bundle runs cleanly | Page headers + DevTools screenshot/console + DOM probe |
| T04 | `frame-ancestors` in CSP | Foreign-origin iframe fails to render protected page | Top-level page loads normally | Frame console error + embedded response headers |
| T05 | TLS, redirects, and HSTS | HTTPS not downgraded to HTTP once HSTS cached | HTTPS login works | HTTP redirect + HTTPS headers + browser check |
| T06 | Cookie flags, session rotation/logout | Old cookie/session ID retains no access post-logout | Fresh login establishes valid session | ID-redacted `Set-Cookie` + login/logout trace |
| T07 | HTTP firewall and request matchers | Abnormal path fails validation | Canonical URL hits right endpoint | Path test log + response and matched route |
| T09 | WebFlux `SecurityWebFilterChain` for API | Missing/under-scoped token rejected | Valid token with required scope succeeds | WebTestClient/HTTP traces + authorization outcome |

**Never reason backward from a header to complete protection.** Seeing `Content-Security-Policy` does not prove DOM XSS is eliminated; seeing 403 does not prove CSRF fired if authentication or CORS rejected the call earlier. Always verify **starting preconditions** and **the exact rejecting mechanism**.

## 5. Mapping Against Spring Security Servlet Configuration

### 5.1. Illustrative Configuration for a Session-Backed Portal

In the example below, the chain configures form login, default CSRF protection, and admin role separation. Adjust URLs and policies to fit your real application.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class PortalSecurityConfig {

    private static final String CSP = String.join("; ",
        "default-src 'self'",
        "script-src 'self'",
        "style-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "frame-ancestors 'none'",
        "form-action 'self'"
    );

    @Bean
    SecurityFilterChain portalSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/login", "/assets/**", "/error").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated()
            )
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .cors(Customizer.withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/login?logout")
            )
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId())
            )
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(CSP))
                .frameOptions(frame -> frame.deny())
                .httpStrictTransportSecurity(hsts -> hsts
                    .maxAgeInSeconds(86400)
                    .includeSubDomains(false)
                )
            );

        return http.build();
    }
}
~~~

**What evidence to look for when reading the config?**

- T01: `csrf(Customizer.withDefaults())` governs the chain handling `POST /account/email`, with no matcher accidentally exempting it.
- T03: `script-src 'self'` disallows inline scripts, `eval()`, and unknown hosts. Verify the UI and login pages do not rely on blocked inline JS/CSS.
- T04: `frame-ancestors 'none'` protects HTML pages; `X-Frame-Options: DENY` reinforces anti-framing in supporting browsers.
- T05: HSTS emits on requests recognized as HTTPS. `max-age=86400` suits rollout trials; adopt longer TTLs and `includeSubDomains` only after confirming all hostnames serve HTTPS.
- T06: `changeSessionId()` prevents session fixation on supporting Servlet containers; tests must still confirm a pre-login session existed prior to login.
- T07: config preserves Spring Security's default `StrictHttpFirewall`; verify live requests behind the reverse proxy.
- T08: with CSRF enabled, default logout requires a POST with a valid token. Verify session invalidation and replay resistance with the old cookie.

This snippet **does not yet include** reverse proxy HTTP→HTTPS redirects, TLS termination, or cookie properties—those belong to deployment verification. With multiple `SecurityFilterChain` beans, requests run only the first chain matching `securityMatcher`; map which chain serves each URL before evaluating.

### 5.2. Cookies and Sessions in Servlet Applications

Example Spring Boot session cookie config:

~~~yaml
server:
  servlet:
    session:
      cookie:
        http-only: true
        secure: true
        same-site: lax
~~~

When running HTTPS at the reverse proxy and HTTP between proxy and app, configure controlled forwarded-header handling across trusted infrastructure. Inspect `Set-Cookie` on **the final response received by the browser**, not just YAML files.

Evaluation significance:

| Attribute / Mechanism | What It Guarantees | What It Does Not Guarantee |
|---|---|---|
| `Secure` | Browser sends cookie only over HTTPS-capable channels | Does not solve XSS or CSRF |
| `HttpOnly` | JavaScript cannot read the cookie via `document.cookie` | XSS can still call APIs under the active browser session |
| `SameSite=Lax` | Blocks cookie sending on many cross-site subrequests | Does not replace CSRF tokens; safe top-level navigations may still attach cookies |
| Rotate session ID on login | Prevents pre-fixing a victim onto an attacker-known session ID | Does not prove sessions cannot be stolen elsewhere |
| Invalidate session on logout | Old session token loses authentication for future requests | Does not automatically purge caches or tokens in external systems |

For a meaningful session fixation test, establish a **pre-login session** (e.g., loading the page to obtain a CSRF token), record an anonymized identifier, log in, and verify the ID changes. Observing a brand-new cookie when no pre-login session existed does not prove rotation.

### 5.3. CORS for an Endpoint Serving One Trusted Origin

CORS is a browser policy required on APIs accessed by cross-origin scripts. Servlet example allowing only `https://reports.example.test` to call `/api/reports/**` with cookies:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://reports.example.test"));
    config.setAllowedMethods(List.of("GET", "POST"));
    config.setAllowedHeaders(List.of("Content-Type", "X-CSRF-TOKEN"));
    config.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/reports/**", config);
    return source;
}
~~~

This example applies **specifically to a Servlet endpoint genuinely needing credentialed CORS**. For the bearer-only Reactive API from Section 2, configure CORS inside the Reactive service strictly for needed origins—never register a Servlet bean in a pure WebFlux app.

A cross-origin request allowed by CORS **is never exempt from CSRF** if the browser auto-sends a session cookie on state-changing calls. `Access-Control-Allow-Credentials: true` also never replaces authentication or authorization.

## 6. Mapping Against Reactive and Choosing CSRF Strategy

In **Spring WebFlux**, equivalent logic lives inside `SecurityWebFilterChain` using `ServerHttpSecurity`. If an API **strictly** accepts explicit client-sent bearer tokens in `Authorization`, with zero cookies, HTTP Basic, or other auto-sent browser credentials, disabling CSRF on that route group may be justified after verifying assumptions.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain apiSecurity(ServerHttpSecurity http) {
    return http
        .authorizeExchange(exchange -> exchange
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll()
        )
        .oauth2ResourceServer(oauth2 -> oauth2
            .jwt(Customizer.withDefaults())
        )
        // Appropriate only when the API is genuinely bearer-only,
        // with no cookie or Basic authentication.
        .csrf(csrf -> csrf.disable())
        .cors(Customizer.withDefaults())
        .headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(
                    "default-src 'none'; object-src 'none'; frame-ancestors 'none'"
                )
            )
        )
        .build();
}
~~~

Assumes a configured `JwtDecoder` or issuer/JWK for the resource server and a matching Reactive CORS source. CSP headers on a JSON API never substitute for CSP on the portal's **HTML documents**—the HTML document response controls page script loading.

Rules for evaluating CSRF decisions:

| Endpoint Auth Mechanism | Credentials Auto-Sent by Browser? | Evaluation Guidance |
|---|---|---|
| Form login + session cookie | Yes, subject to `SameSite` and context | Keep CSRF tokens on state-changing operations |
| Browser-managed HTTP Basic | Possibly | Evaluate CSRF; do not drop by default |
| Client-added bearer token in header | Normally no | Can omit CSRF if **all** auth paths are strictly bearer-only |
| Mixed bearer + session cookie API | Yes on cookie paths | Evaluate per chain/route; never generalize bearer-only exemptions to cookie-authenticated endpoints |

T09 requires testing **authentication and authorization** independently. An API returning 401 when unauthenticated can still have broken authorization if User A's token can read User B's data.

## 7. Designing Tests That Sufficiently Prove Behavior

Every test case must specify:

1. **Preconditions:** account, roles, active session, source origin, HTTPS, token, and initial data state.
2. **Action:** HTTP method, URL, headers, body, and execution origin (browser, HTTP client, MockMvc, WebTestClient).
3. **Expected outcome:** HTTP status, headers, cookies, DOM, or data changes.
4. **Observation:** actual output, timestamp, app version, and attached evidence.
5. **Interpretation:** what the test proved or did not prove, and any remaining untested paths.

### 7.1. Positive/Negative Matrix

| Test ID | Condition and Action | Expected Result | Threat |
|---|---|---|---|
| B01 | Valid login, POST email change **missing** CSRF token | 403; email unchanged | T01 |
| B02 | Same POST with valid CSRF token from active session | Succeeds per API contract; email updates cleanly | T01 |
| B03 | Replay CSRF token from session A into session B | Rejected; data unchanged | T01 |
| B04 | Preflight from foreign origin to CORS endpoint | No matching `Access-Control-Allow-Origin` granted | T02 |
| B05 | Preflight from approved origin with allowed method/headers | Exact CORS headers, no wildcard with credentials | T02 |
| B06 | Allowed CORS origin calls API without authentication | 401/appropriate auth denial | T02/T09 |
| B07 | Inject nonce-less/hash-less inline script into CSP-protected HTML | Does not run; browser fires CSP violation | T03 |
| B08 | Valid internal script loads from approved source | Runs normally; zero unexpected violations | T03 |
| B09 | Admin page framed inside attacker's page | Browser refuses to render iframe | T04 |
| B10 | Load document over HTTPS behind reverse proxy | HSTS, CSP, and expected headers present | T05/T10 |
| B11 | Establish pre-login session, log in, compare session IDs | ID rotates | T06 |
| B12 | Valid POST logout, replay old cookie against `/admin/` | Access denied | T08 |
| B13 | Request path with encoded segments or `;` ambiguity | Rejected or unable to bypass authorization | T07 |
| B14 | Reactive API request missing bearer token | 401 | T09 |
| B15 | API request with valid token lacking role/scope | 403 or contract-compliant denial | T09 |
| B16 | API request with valid token and permissions | Succeeds without leaking out-of-scope data | T09 |

For B01/B03, **verify data remained unchanged**: a 403 can still be returned after a side effect occurred if processing order is broken. For B12, never inspect only the logout redirect; replay the old credential against a genuinely protected endpoint.

### 7.2. MockMvc: Verifying CSRF, Permissions, and Response Headers

The snippets below are illustrative templates requiring matching endpoints and test dependencies (`spring-security-test`, JUnit, `spring-boot-starter-test`).

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class PortalSecurityBehaviorTest {

    @Autowired
    MockMvc mvc;

    @Test
    void changingEmailWithoutCsrfIsForbidden() throws Exception {
        mvc.perform(post("/account/email")
                .with(user("alice").roles("USER"))
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .param("email", "other@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void changingEmailWithValidCsrfIsAllowed() throws Exception {
        mvc.perform(post("/account/email")
                .with(user("alice").roles("USER"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .param("email", "new@example.test"))
            .andExpect(status().isOk()); // Assumes handler returns 200 on success.
    }

    @Test
    void ordinaryUserCannotAccessAdmin() throws Exception {
        mvc.perform(get("/admin/")
                .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
    }

    @Test
    void httpsHtmlResponseContainsExpectedHeaders() throws Exception {
        mvc.perform(get("/login").secure(true))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("frame-ancestors 'none'")
            ))
            .andExpect(header().string(
                "Strict-Transport-Security",
                containsString("max-age=86400")
            ));
    }
}
~~~

For B02, adjust `200` to match the real endpoint contract and assert the stored data updated accurately. For B01, back with a test database and confirm the record stayed untouched. `with(user(...))` simulates MockMvc authentication and **does not** prove browser cookie-based login flows. `with(csrf())` supplies a test token without proving the live UI submits tokens properly.

### 7.3. WebTestClient: Verifying Reactive API Authentication

Example for an API endpoint `GET /api/me` requiring a bearer token:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class ApiSecurityBehaviorTest {

    @Autowired
    WebTestClient client;

    @Test
    void missingBearerTokenIsUnauthorized() {
        client.get()
            .uri("/api/me")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
~~~

This test does not verify token signatures, audiences, expiration, or business permissions. To prove T09, add valid-claim test/real tokens plus invalid, expired, under-scoped, and cross-user resource access cases.

### 7.4. HTTP and Reverse Proxies: Inspecting the Final Response

Example checking HTTPS response headers:

~~~bash
curl -sS -D - -o /dev/null https://portal.example.test/login
~~~

Inspect `Content-Security-Policy`, `Strict-Transport-Security`, `X-Content-Type-Options`, `X-Frame-Options` (if emitted), `Cache-Control`, and `Set-Cookie` when a session is actually created. **Never** conclude cookie settings are broken simply because `/login` did not initialize a session or emit `Set-Cookie`.

Checking CORS preflight from an untrusted origin:

~~~bash
curl -sS -i -X OPTIONS \
  "https://portal.example.test/api/reports/summary" \
  -H "Origin: https://untrusted.example.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Expect no `Access-Control-Allow-Origin` for `https://untrusted.example.test`; depending on config, the server returns 403 or omits browser read permissions. Never equate "missing CORS headers" with "the server blocks cross-site requests." Simple form POSTs can still be sent, which is why B01 must be tested separately.

Preflight from a trusted origin runs the same command with `Origin: https://reports.example.test`, expecting `Access-Control-Allow-Origin: https://reports.example.test` and, when using credentialed CORS, `Access-Control-Allow-Credentials: true`. Actual POSTs still must pass auth, authz, and CSRF.

Verifying HTTP→HTTPS and HSTS requires observing both the **edge** and the browser. Browsers accept HSTS only over valid HTTPS and apply it only after remembering the host (unless preloaded). Thus a passing HTTP→HTTPS redirect does not prove HSTS works, nor does HSTS protect the very first plaintext HTTP request.

### 7.5. Browser: CSP, Iframe, Cookie, and Session Behavior

CSP is a browser-enforced policy requiring real browsers or browser automation. At minimum:

- Open **Network**, select the HTML document response, and record the final CSP across `/login`, `/dashboard`, `/admin/`, and error pages.
- Open **Console**, inject a nonce-less/hash-less inline script in a controlled test fixture, verify it does not run, and note the reported `effective-directive`.
- Exercise normal app flows; confirm required scripts, CSS, and APIs work with zero unexpected CSP violations.
- Create a cross-origin page embedding `<iframe src="https://portal.example.test/admin/">`; confirm the browser blocks rendering via `frame-ancestors` or `X-Frame-Options`.
- In DevTools → Application/Storage → Cookies, verify `Secure`, `HttpOnly`, and `SameSite` on session cookies, then confirm ID rotation on login and invalidation on logout.
- Use Network to check CORS requests/responses: inspect `Origin`, preflight, `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, and browser console errors if any.

**Interpretation note:** An endpoint returning 200 to `curl` while being blocked by browser CORS is not contradictory: `curl` does not enforce the browser security model. MockMvc can verify a CSP header is emitted, yet cannot prove scripts were blocked.

## 8. Standardizing Evidence and Confidence Levels

A rigorous report combines evidence **across multiple tiers**, linked by test IDs and deployment revisions.

| Evidence Type | Examples | Proves | Limitations |
|---|---|---|---|
| Source config | `SecurityFilterChain`, `SecurityWebFilterChain`, proxy config, cookie properties | Intended defenses and matcher scope | May differ from runtime config or be overridden by proxies |
| Spring tests | `MockMvc`/`WebTestClient` with assertions | Filter chain/server behavior in test harness | Does not replace production browser/proxy checks |
| Raw HTTP capture | Status, CSP/HSTS/CORS/`Set-Cookie` behind proxy | HTTP policies real users receive | Presence of headers does not prove browser enforcement |
| Browser capture | Console, Network, iframe blocks, cookie flags | Live browser policy enforcement | Sensitive to browser version, profile, extensions, cache state |
| Data evidence | Pre/post-POST DB snapshots, session replay | Proves side effects were blocked or permitted properly | Requires isolated synthetic data, never production PII |
| Logs/traces | Request ID, matched route, rejection reason | Distinguishes CSRF/authz/firewall/CORS | Logs may miss upstream blocks or leak secrets if unredacted |

### 8.1. Single-Test Record Template

Each test should record:

~~~yaml
testId: B01
threatId: T01
environment: staging
appVersion: "<commit-or-build-id>"
configVersion: "<config-revision>"
timestampUtc: "<ISO-8601>"
precondition: "Authenticated via session cookie; initial email recorded"
action: "POST /account/email missing CSRF token"
expected:
  httpStatus: 403
  dataChanged: false
observed:
  httpStatus: "<observed-status>"
  dataChanged: "<observed-true-or-false>"
evidence:
  - "HTTP request/response with cookies and tokens redacted"
  - "Before/after data comparison"
verdict: "PASS|FAIL|INCONCLUSIVE"
residualRisk: "<describe-residual-risk>"
owner: "<assignee>"
~~~

This is a **results template**—never fill placeholders with guessed outcomes. Archive evidence at execution time including build ID, browser version where relevant, and proxy state. When running probes against production, use only authorized test accounts and synthetic data.

### 8.2. Never Leak Secrets in Evidence

Before archiving HARs, screenshots, or logs:

- Mask/redact `Cookie`, `Set-Cookie`, bearer tokens, CSRF tokens, session IDs, real emails, and sensitive query parameters.
- Retain header/attribute **names** and required comparison results. For session fixation, state "pre- and post-login IDs differ" alongside non-usable hashes or labels rather than raw session IDs.
- Restrict access permissions, retention windows, and sharing scope on evidence files. Never place credentials or tokens in paths, commits, or screenshots.

## 9. Analyzing Outcomes and Residual Risks

### 9.1. Verdict Assignment Rules

| Verdict | When to Assign | Example |
|---|---|---|
| **PASS** | Exact preconditions met, observed behavior matches expectations, verifiable evidence attached | Tokenless POST returns 403 **and** data stayed unchanged; valid-token POST succeeds |
| **FAIL** | A critical security invariant is violated, or a valid flow is unexpectedly blocked | Unknown origin receives CORS permission; admin iframe still renders |
| **INCONCLUSIVE** | Insufficient evidence or test failed to traverse the target path | Request returned 401 before reaching CSRF checks; checked CSP header without a browser |
| **NOT_APPLICABLE** | Threat does not apply and documented boundaries prove why | API uses zero cookies and accepts only bearer headers: cookie-CSRF scenarios do not apply |

Never merge `NOT_APPLICABLE` into `PASS`. A test failing due to broken scripts, fixtures, or environment issues also never counts as `PASS`; fix preconditions and re-run.

### 9.2. Interpreting Three Classic Scenarios

**Scenario A — Header present, browser still executes malicious script.** CSP failed T03. Likely due to `'unsafe-inline'`, missing directives, `Report-Only` mode, an HTML route omitting the header, or execution inside an allowed script. Mark `FAIL` for that XSS defense goal and diagnose root cause before editing the policy.

**Scenario B — Browser reports CORS blocked, yet data was modified.** This is **not** a pass for T01. CORS only stops foreign-origin scripts from reading responses; browsers can still dispatch side-effecting requests. Check route CSRF and auth, data state, `SameSite` cookies, and simple form submissions.

**Scenario C — Tokenless POST returns 403, but the route enforces login.** Without a valid session, 403 may not prove CSRF ran. Re-run with an authenticated session carrying a valid cookie while omitting the token, and compare against a valid-token POST in the same session.

### 9.3. Acceptance Summary Table Template

| Threat | Priority | Config Verified | Positive | Negative | Browser/Edge | Verdict | Residual Risk |
|---|---|---|---|---|---|---|---|
| T01 | High | Yes/No | B02 | B01, B03 | Browser form | Pending data | Scope of CSRF exceptions |
| T02 | High | Yes/No | B05, B06 | B04 | Browser CORS | Pending data | Endpoints outside allowlist |
| T03 | High | Yes/No | B08 | B07 | CSP Console | Pending data | Scripts from trusted sources |
| T04 | Medium | Yes/No | Top-level load | B09 | Browser iframe | Pending data | Frame routes outside chain |
| T05 | High | Yes/No | HTTPS load | HTTP downgrade | Edge + browser | Pending data | First visit before HSTS |
| T06/T08 | High | Yes/No | Fresh login | B11, B12 | Cookie/browser | Pending data | Sessions/tokens on external services |
| T07 | High | Yes/No | Canonical URL | B13 | Proxy + app | Pending data | Infrastructure canonicalization |
| T09 | High | Yes/No | B16 | B14, B15 | API trace | Pending data | Per-resource permissions |

This table is a **reporting skeleton**—never mark "Yes" or `PASS` before collecting real observations. Every residual risk needs an owner and disposition: fix config, redesign, narrow scope, add compensating controls, or formally accept with justification.

## 10. When Is a Deployment Ready for Sign-Off?

A practical set of acceptance criteria:

1. **Traceability:** every critical threat has an owner, security requirement, responsible config, and tests linked by ID.
2. **Coverage:** sensitive flows (login, state mutations, admin, logout, data APIs, proxied HTML) have both valid and invalid test cases.
3. **Behavior:** high-priority items show `PASS` with supporting data and browser/edge evidence; zero unresolved critical `FAIL`s.
4. **Configuration consistency:** source config, runtime chains, and proxy headers align; any CSRF/CORS/CSP exceptions document clear rationale.
5. **Residual risk:** limitations of each test are documented, and open issues have assignees, remediation plans, and review dates.
6. **Reproducibility:** includes app/config versions, test fixtures, reproduction steps, and redacted logs.

**Never rely on pass percentages alone.** For example, 19/20 passing tests still fails acceptance if the 20th proves regular users can alter admin roles. Conversely, a CSP report triggered by a user's browser extension can be triaged accurately without blocking release if the product still protects its defined scenarios.

### 10.1. Per-Environment Handover Checklist

| Item | Local/CI | Staging | Production |
|---|---|---|---|
| Filter chain unit/integration tests | Mandatory | Re-run per build | Enforced by deployment pipeline |
| Cookies/HSTS behind TLS edge | Simulatable, insufficient for final sign-off | Mandatory live check | Monitor and regress-test on proxy changes |
| Real-browser CSP/CORS | Smoke test | Full coverage on core flows | Monitor violation reports and alerts |
| Firewall path normalization | App/container test | Real proxy test | Monitor anomalous rejections and regressions |
| Session login/logout | Controlled test | Session and data state test | Canary/smoke with synthetic test account |
| Third-party changes | Dependency review | Verify origins/features | Track versions, origins, and violation reports |

## 11. Final Practice Exercises

### Exercise 1: Auditing a "We Are Secure" Report

A deployment team submits four pieces of evidence:

- Source code contains `csrf(Customizer.withDefaults())`.
- A POST with no cookie and no CSRF token returned 403.
- The `/login` response includes `Content-Security-Policy`.
- Calling the API with `curl` returns 200 even with another `Origin` header.

Evaluate which claims sufficiently prove T01, T02, and T03, and which lack prerequisites. **Hint:** a cookieless POST does not prove CSRF protects logged-in sessions; a CSP header does not prove browser enforcement; `curl` does not enforce browser CORS.

### Exercise 2: Completing Evidence from the Threat Model

Pick three threats—T01, T03, and T09—and build for each:

1. A concrete attack hypothesis with preconditions.
2. The governing configuration snippet and matched chain/route.
3. One negative test, one positive test, and before/after observations.
4. Evidence captured from the right tier (Spring tests, browser, or proxied HTTP).
5. A `PASS`, `FAIL`, or `INCONCLUSIVE` verdict assigned only **after** executing the test.

### Exercise 3: Investigating a Post-Change Regression

After introducing a new CDN, the page's main script still runs while the analytics SDK stops sending events, with the browser Console reporting a `connect-src` violation. Simultaneously, an API endpoint returns 403 on valid form submissions.

Trace the two issues independently: check CSP origins for `connect-src`, and for the form 403, inspect live requests and logs to determine whether it is CSRF, authentication, authorization, or an HTTP firewall rejection. Never blanket-add origins to CSP or disable CSRF just to turn tests green.

### Submission Criteria

Submissions must include a **threat → control → test → evidence table**, condensed configs for relevant chains/routes, test scripts with preconditions, redacted screenshots/raw HTTP captures, and residual risk notes. A reviewer should be able to pick any threat ID and trace the complete chain: threat → actual configuration → test → observation → verdict.

## 12. References

- [Spring Security — Servlet Exploit Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/index.html)
- [Spring Security — Reactive Exploit Protection](https://docs.spring.io/spring-security/reference/reactive/exploits/index.html)
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/)
- [OWASP Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html)
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP)
