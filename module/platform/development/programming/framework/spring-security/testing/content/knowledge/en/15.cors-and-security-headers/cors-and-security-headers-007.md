# Limitations of MockMvc or WebTestClient Compared to Browser Policy Enforcement

> **Chapter:** CORS and Security Headers  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications.

## 1. Why a Passing HTTP Test Does Not Prove the Browser Accepts CORS

You write a MockMvc test sending `Origin: https://app.example.vn`, receive `200 OK`, and see the right `Access-Control-Allow-Origin`. Or WebTestClient calls the API and asserts all response headers. Those tests are essential, yet they **do not prove JavaScript in a browser can read the response**.

CORS has two related but distinct parts:

1. **Server side:** Spring processes CORS requests, checks origin, method, and headers; if valid, it emits `Access-Control-Allow-*` response headers.
2. **Browser side:** the browser enforces the Same-Origin Policy and CORS. It automatically sends preflight when needed, inspects response headers, decides whether to send the actual request, and decides whether to let JavaScript read the response.

MockMvc and WebTestClient can run the application's CORS filter. They help verify **the server's decisions** and the emitted headers. However, they are not a browser engine, do not enforce the Same-Origin Policy on test code, do not block test code from reading the body when CORS headers are missing, and do not fully simulate browser cookie policies.

Therefore, Spring Security testing should combine multiple layers:

- **MockMvc** for Servlet applications: tests the CORS filter, security filter chain, status, and response headers.
- **WebTestClient** for Reactive applications: tests the CORS WebFilter/security chain and response headers.
- **Browser end-to-end tests:** test real Fetch/XHR behavior, automatic preflight, JavaScript's ability to read responses, and cookies under browser policies.
- **Gateway/proxy tests:** when the system has a component in front of Spring that can alter response headers.

This lesson helps you know what each type of test proves, choose the right tool, and avoid over-concluding from an HTTP client that does not enforce CORS like a browser.

## 2. Server-Side CORS vs. Browser Enforcement

Suppose a frontend at `https://app.example.vn` calls an API at `https://api.example.vn`. These are two different origins because their hosts differ.

~~~mermaid
flowchart TD
    A["Frontend JavaScript calls cross-origin API"] --> B["Browser builds request / preflight"]
    B --> C["HTTP request arrives at Spring"]
    C --> D["Spring CORS filter / processor"]
    D --> E["Authentication, authorization, CSRF"]
    E --> F["HTTP response + CORS headers"]
    F --> G["Browser checks CORS response"]
    G -->|Allowed| H["JavaScript reads response"]
    G -->|Disallowed| I["Fetch/XHR throws CORS error"]
~~~

The diagram depicts the high-level flow. For a valid preflight, the CORS filter can respond immediately without running authentication/controller. For an actual request, the request proceeds through security filters before generating a response. Afterward, the browser must still validate the response headers.

### 2.1. What is the server responsible for?

Spring's CORS processor can:

- Read `Origin` and check the allowlist.
- For preflight, read `Access-Control-Request-Method` and `Access-Control-Request-Headers`.
- Reject invalid origins, methods, or headers.
- Return `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, `Access-Control-Allow-Credentials`, and related headers.
- Let valid actual requests proceed through authentication, authorization, CSRF, and the controller.

MockMvc/WebTestClient can verify these behaviors **if the test has bound the application's actual filter chain**.

### 2.2. What is the browser responsible for?

The browser:

- Decides whether a request needs a preflight based on method, headers, and content type.
- Automatically issues OPTIONS preflight when required.
- Inspects the preflight response to decide whether to send the actual request.
- Inspects the actual request's response to decide whether to share data with JavaScript.
- Manages cookies by Domain, Path, Secure, SameSite, expiration, and privacy policies.
- Enforces credentialed CORS restrictions, wildcard constraints, and exposed response headers.

A generic HTTP client can send any header and read the body regardless of CORS. That is expected behavior for non-browser clients; CORS is not a server-side caller authentication mechanism.

## 3. What Can MockMvc Prove?

### 3.1. What MockMvc tests well

MockMvc simulates Servlet requests/responses in a test environment and can run through DispatcherServlet along with registered filters. When using default `@SpringBootTest` and `@AutoConfigureMockMvc`, you can verify:

- Whether `CorsFilter` or Spring Security's integrated CORS is applied.
- Valid preflights are handled before authentication.
- Forbidden origins/methods/requested headers are rejected.
- Actual responses carry `Access-Control-Allow-Origin` and matching headers.
- Actual requests still undergo authentication, authorization, and CSRF.
- `@WithMockUser`, `jwt()`, `oauth2Login()`, and `oidcLogin()` create mocked security contexts that affect endpoints as expected.

Example:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class CorsServerTests {

    @Autowired
    MockMvc mvc;

    @Test
    void preflightChoOriginHopLe() throws Exception {
        mvc.perform(options("/api/profile")
                .header(HttpHeaders.ORIGIN, "https://app.example.vn")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://app.example.vn"));
    }
}
~~~

This test proves the server handled the OPTIONS request per CORS policy and emitted the expected header. It **does not prove a real browser automatically generated a preflight**, nor that JavaScript can read the response.

### 3.2. What MockMvc does not simulate

MockMvc does not run a browser engine. It does not:

- Enforce the Same-Origin Policy on JavaScript.
- Decide on preflight automatically like Fetch/XHR; tests must construct the OPTIONS request with preflight headers themselves.
- Prevent test code from reading the response body when `Access-Control-Allow-Origin` is missing.
- Apply Chrome/Firefox/WebKit cookie policies such as SameSite, third-party cookies, partitioning, or tracking prevention.
- Fully simulate TLS, DNS, sockets, reverse proxies, CDNs, and network routing.
- Prove browsers cache preflight results as expected.
- Verify redirect behavior, browser extensions, service workers, or CSP across the whole application.

MockMvc also does not automatically guarantee filters were added to the test. If using `MockMvcBuilders.standaloneSetup(...)` without attaching filters/security config, you may only be testing the controller. When verifying the filter chain, use the application context or explicitly configure all filters.

## 4. What Can WebTestClient Prove?

### 4.1. What WebTestClient tests well

WebTestClient is an HTTP testing client for Reactive applications and can also be used with some MVC applications. When bound to the application context with Spring Security, it can verify:

- CORS WebFilter or CORS inside `SecurityWebFilterChain`.
- OPTIONS preflight and actual requests.
- Response headers, status, and body.
- Mocked authentication/authorization using Spring Security Test utilities such as `mockUser()` or `mockJwt()`.
- Behavior when origins/methods/headers are rejected.

Example:

~~~java
@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveCorsServerTests {

    @Autowired
    WebTestClient client;

    @Test
    void preflightChoOriginHopLe() {
        client.options().uri("/api/profile")
            .header(HttpHeaders.ORIGIN, "https://app.example.vn")
            .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://app.example.vn");
    }
}
~~~

If using a manually built client, verify the binding mode:

- `bindToController(...)`: focuses on the declared controller/handler; does not automatically include the full application filter chain.
- `bindToApplicationContext(...)`: can attach WebFlux components in the application context; confirm security config/filters are applied.
- `bindToServer()`: sends HTTP to a running server; checks real network/server responses, yet the client still does not enforce CORS like a browser.

### 4.2. What WebTestClient does not simulate

Even when using `bindToServer()` and sending requests over real sockets, WebTestClient remains an HTTP client, not a browser. It does not automatically:

- Block response bodies due to CORS policy.
- Execute the full Fetch preflight algorithm.
- Enforce SameSite, third-party cookie policies, or browser privacy controls.
- Verify whether JavaScript can read custom response headers.
- Perform browser navigation, redirects, service workers, or CSP like a browser.

The same applies to `curl`, Postman, and other HTTP clients: they let you inspect server responses, not prove CORS was accepted by a browser.

## 5. Quick Comparison Across Testing Layers

| Tool | Runs Spring CORS/filters? | Browser auto-preflights? | Browser blocks JS reading response? | Browser cookie policy? |
| --- | --- | --- | --- | --- |
| MockMvc via application context | Yes, if filters are attached | No | No | No |
| WebTestClient bindToController | Only bound handler; depends on config | No | No | No |
| WebTestClient bindToApplicationContext | Yes, if context/filter chain applied | No | No | No |
| WebTestClient bindToServer | Yes, on live server | No | No | No |
| curl/Postman | Server handles if sent to server | No | No | Not per browser policy |
| Playwright/Selenium in browser | Yes, via real HTTP server | Yes | Yes | Yes, per browser/engine |

**The right choice:** MockMvc/WebTestClient verify Spring-side logic; browser E2E tests verify real frontend and browser behavior. The two layers complement each other.

## 6. Designing a Test Matrix for CORS

| Scenario | Spring test (MockMvc/WebTestClient) | Browser test |
| --- | --- | --- |
| Allowed origin | Check status and matching ACAO | Fetch resolves and JavaScript reads body |
| Forbidden origin, request needs preflight | OPTIONS rejected, no ACAO | Browser sends OPTIONS, skips actual request, fetch rejects |
| Forbidden origin, simple request | CORS processor handles actual request per policy | Browser may send request yet blocks JS from reading response |
| Forbidden method | Preflight rejected | Browser skips actual method after preflight fails |
| Forbidden header | Preflight rejected | Browser skips actual request after preflight fails |
| Credentialed request | Check explicit ACAO and ACAC true | Browser sends cookies if cookie policy permits |
| Exposed response header | Check Expose-Headers | JavaScript reads the exposed header |
| Missing authentication | Check 401/redirect and CORS headers | JavaScript reads error response if CORS headers are valid |
| Missing CSRF | Actual request blocked per CSRF policy | Real browser request rejected |
| Preflight cache | Check Max-Age/Vary | Verify browser behavior on repeated requests, noting browser cache caps |

### 6.1. Positive tests must prove both layers

At the Spring layer, verify:

- Allowed origin and exact ACAO header.
- Method and requested headers approved.
- Valid credentials policy if needed.
- Actual response carries the headers the frontend needs to read.

At the browser layer, verify:

- Fetch/XHR completes without throwing a CORS error.
- JavaScript can read status/body.
- Needed response headers are exposed.
- Cookies/session are actually sent if the test requires credentials.

### 6.2. Negative tests must distinguish two denial types

**Preflight rejected:** The browser sends OPTIONS, receives a response that fails CORS, and therefore does not send the actual request. This can be observed via Playwright's request events.

**Actual response not shared:** For certain simple requests, the browser may send the actual request first and only refuse to let JavaScript read the response. Do not conclude the request never reached the server merely because Fetch rejected.

## 7. Browser E2E with Playwright

Browser E2E tests verify CORS according to real browser engine behavior. The examples below use Playwright Test with three origins:

- Allowed frontend: `https://app.example.test`.
- Disallowed frontend: `https://blocked.example.test`.
- API: `https://api.example.test`.

These hosts must map to the test application or dev environment; the frontend must be served from the exact origin for the browser to apply CORS. The examples use a GET endpoint with a custom header to force a preflight. Test endpoints should avoid mutating data.

### 7.1. Valid origin: browser auto-preflights and JavaScript reads response

~~~typescript
import { test, expect } from "@playwright/test";

test("browser allows valid origin and reads response", async ({ page }) => {
  await page.goto("https://app.example.test");

  const result = await page.evaluate(async () => {
    const response = await fetch(
      "https://api.example.test/api/cors-probe",
      {
        method: "GET",
        headers: { "X-Client-Probe": "browser-test" },
        credentials: "include"
      }
    );

    return {
      status: response.status,
      body: await response.json(),
      requestId: response.headers.get("X-Request-ID")
    };
  });

  expect(result.status).toBe(200);
  expect(result.body.ok).toBe(true);
  expect(result.requestId).toBeTruthy();
});
~~~

Here, `X-Client-Probe` is not a CORS-safelisted request header, so the browser automatically sends a preflight. If the API permits the origin, method, and header, preflight succeeds and the actual GET is sent. `credentials: "include"` asks the browser to include applicable credentials; cookies are only sent if logged in and permitted by cookie policy. `X-Request-ID` is readable from JavaScript only if the server exposes that header.

### 7.2. Forbidden origin: preflight fails and actual request is not sent

~~~typescript
import { test, expect } from "@playwright/test";

test("browser does not send actual request after rejected preflight", async ({ page }) => {
  const apiRequests: string[] = [];

  page.on("request", request => {
    if (request.url().startsWith("https://api.example.test/api/cors-probe")) {
      apiRequests.push(request.method());
    }
  });

  await page.goto("https://blocked.example.test");

  const outcome = await page.evaluate(async () => {
    try {
      await fetch("https://api.example.test/api/cors-probe", {
        method: "GET",
        headers: { "X-Client-Probe": "browser-test" }
      });
      return "resolved";
    } catch (error) {
      return "rejected";
    }
  });

  expect(outcome).toBe("rejected");
  expect(apiRequests).toContain("OPTIONS");
  expect(apiRequests).not.toContain("GET");
});
~~~

This test proves browser behavior for requests needing preflight: OPTIONS is sent; because preflight is denied, GET is not sent. If the test used a simple GET without non-safelisted headers, the browser might send GET first and only block JavaScript from reading the response. In that case, expecting "no GET" would be wrong.

### 7.3. Simple request from forbidden origin: server can still receive the request

~~~typescript
import { test, expect } from "@playwright/test";

test("simple request can reach server even though browser blocks JS from reading", async ({ page }) => {
  await page.goto("https://blocked.example.test");

  const outcome = await page.evaluate(async () => {
    try {
      const response = await fetch(
        "https://api.example.test/api/public-probe"
      );
      return "readable:" + response.status;
    } catch (error) {
      return "cors-rejected";
    }
  });

  expect(outcome).toBe("cors-rejected");
});
~~~

This GET adds no custom headers and may not require a preflight. The browser may send the actual request to the server yet refuse to share the response with JavaScript because ACAO is invalid. Therefore:

- A Fetch rejection does not prove the server never processed the request.
- Do not perform data-mutating actions via simple requests assuming CORS will block the request.
- State-changing endpoints must be protected by authentication, authorization, CSRF, and proper HTTP semantics.

### 7.4. Limitations of browser tests

Browser tests verify the behavior of one specific browser engine and environment. They do not automatically prove all browsers, privacy configurations, or production networks behave identically. Run critical cases across the browser engines your product supports (e.g., Chromium, Firefox, WebKit), especially when using cross-site cookies.

Do not hardcode expectations about preflight counts in cache-dependent tests: browsers may cache preflight per `Access-Control-Max-Age` while imposing their own caps. Create a fresh browser context or use distinct endpoints/headers to reduce cache interference when testing first-time behavior.

## 8. Cookies and Credentials: Only Browser Tests Verify Them End-to-End

MockMvc can attach `MockHttpSession` or mock cookies to a request. WebTestClient can send cookies via its client API. Both check how the server receives cookies and handles sessions, yet neither enforces full browser policies.

Browsers check these conditions:

- Frontend uses `credentials: "include"` (Fetch) or `withCredentials = true` (XHR).
- Server returns an explicit `Access-Control-Allow-Origin`, not a wildcard when credentials mode is include.
- Server returns `Access-Control-Allow-Credentials: true`.
- Cookie matches Domain, Path, Secure, SameSite, and expiration.
- Browser permits third-party cookies in the test context.
- CSRF token is supplied and sent per the application's mechanism.

Example server test verifying headers:

~~~java
mvc.perform(get("/api/profile")
        .header(HttpHeaders.ORIGIN, "https://app.example.vn")
        .session(existingSession))
    .andExpect(status().isOk())
    .andExpect(header().string(
        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
        "https://app.example.vn"))
    .andExpect(header().string(
        HttpHeaders.ACCESS_CONTROL_ALLOW_CREDENTIALS, "true"));
~~~

This test checks that the server processes the session attached to the request. It does not prove the browser will send the session cookie in a cross-site context. You need browser E2E after performing login in the same browser context, then calling the API with the appropriate credentials mode.

Do not use `@WithMockUser` to claim cookies were tested. That annotation creates a mock security context; it does not exercise Set-Cookie, browser cookie storage, and browser cookie transmission.

## 9. Other Limitations Beyond CORS

### 9.1. Redirects and preflight

Redirects during preflight/actual chains can behave differently across browsers and server setups. If the API or proxy redirects HTTP to HTTPS, changes hosts, or reroutes endpoints, test with a browser test through production-like URLs. MockMvc can verify server redirect status/location, yet cannot verify how browsers follow redirects and apply CORS across the whole chain.

### 9.2. Cache and Vary

MockMvc/WebTestClient can verify emitted `Access-Control-Max-Age` and `Vary`. They do not prove browsers cache preflights identically across engines, nor do they simulate CDN/proxy caches. Inspect responses through the gateway and run browser tests repeating requests in an appropriate context.

### 9.3. HTTPS, proxies, and actual origins

MockMvc tests have no TLS handshake. WebTestClient `bindToServer()` can connect over HTTP/HTTPS to a server, yet is still not a browser. If production uses TLS termination at a gateway, forwarded headers, Secure cookies, or origin rewrites, test through the gateway with a real browser.

### 9.4. CSP, service workers, and other browser policies

A page can fail due to Content Security Policy (`connect-src`), service workers, mixed content, or browser privacy controls even when server CORS is right. MockMvc/WebTestClient do not enforce these policies. Browser DevTools and E2E tests help distinguish CORS errors from errors in other browser mechanisms.

## 10. Layered Testing Strategy

| Layer | Tool | What to test | What not to conclude |
| --- | --- | --- | --- |
| Unit/configuration | Test `CorsConfiguration` or policy helpers | Allowlist, methods, headers, credential flags | That the filter chain is wired properly |
| Servlet integration | MockMvc + application context | CORS filter, SecurityFilterChain, status/headers, authn/authz/CSRF | That browsers accept CORS or send cookies |
| Reactive integration | WebTestClient + WebFlux context | CORS WebFilter/security chain, status/headers, security context | That browsers accept CORS or send cookies |
| Browser E2E | Playwright/Selenium | Auto-preflight, Fetch/XHR, JS response access, cookie behavior | That every browser/production network is identical |
| Environment E2E | Browser via gateway/CDN | End-of-route headers, proxy, TLS, cache, redirects | That other environment configs were tested |

A pipeline can be split into:

1. Run fast MockMvc/WebTestClient tests on every backend change.
2. Run browser E2E for critical CORS flows in CI.
3. Run a browser matrix across supported engines on a schedule or before releases.
4. Run extra checks through gateway/staging when changing proxies, TLS, cookies, or CDNs.

You do not need the entire browser matrix in every unit test; select high-risk scenarios to keep pipelines stable with clear signals.

## 11. Diagnosing Failures from the Right Layer

| Symptom | Check on Spring side | Check on browser side |
| --- | --- | --- |
| MockMvc passes yet Fetch fails CORS | Did the test attach the right filters? Does ACAO match the real origin? | Network: preflight/actual response and Console |
| WebTestClient passes yet actual request not sent | Are Allow-Methods/Headers right? | Did preflight response satisfy all requirements? |
| Server returns 200, Fetch rejects | Does response have ACAO? Any redirect? | CORS, CSP, mixed content, redirect |
| Cookie missing from request | Was server session/cookie created? | credentials include, SameSite, Secure, Domain, third-party policy |
| JavaScript cannot read X-Request-ID | Did server emit the header? | Does Expose-Headers list the header? |
| Simple GET from unknown origin still hits access log | Was CORS actual request response blocked from sharing? | Browser may have sent GET then blocked response |
| OPTIONS returns 401 | Does CORS filter run before authentication? | Check preflight response and security logs |
| Passes in-app yet fails in staging | Does app response have right headers? | Did gateway/CDN/TLS/cache alter the response? |

Always record three separate facts: **what request the browser sent**, **what response the server returned**, and **what data JavaScript was allowed to read**. They are not synonymous.

## 12. Practice Exercise and Completion Criteria

A system has frontend `https://app.example.test`, a second disallowed frontend `https://blocked.example.test`, and API `https://api.example.test`. The API allows the first origin to send GET with `X-Client-Probe`, while returning `X-Request-ID` for the frontend to read.

Perform the following:

1. Write MockMvc tests for valid preflight, preflight from a forbidden origin, and actual response. Verify the real CORS filter ran.
2. Write the WebTestClient equivalent if the API uses WebFlux; verify the security web filter chain is bound to the client.
3. Write a Playwright test from the valid frontend sending Fetch with the custom header so the browser auto-preflights, and verify JavaScript reads both the body and `X-Request-ID`.
4. Write a Playwright test from the forbidden origin sending a request requiring preflight; verify OPTIONS appears and the actual request is not sent.
5. Write an additional simple GET from the forbidden origin; verify Fetch rejects while understanding the actual request may have reached the server.
6. If using session cookies, log in within the browser context, call the API with `credentials: "include"`, and verify the cookie is actually sent under supported browser conditions.
7. Run tests through gateway/staging if proxies or TLS termination affect CORS.

**Completion criteria:** you can accurately explain that MockMvc/WebTestClient prove Spring-side CORS decisions, whereas browser E2E tests prove browser CORS enforcement and JavaScript response access. You know when a failed preflight prevents the actual request, when a simple request may still reach the server, and why cookie/browser testing requires its own layer.

**Key takeaway:** Do not use an HTTP test client's `200 OK` result to conclude CORS works in browsers. Test the server filter chain with MockMvc/WebTestClient and test browser enforcement with E2E on real browser engines.
