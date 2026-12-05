# Testing Real Browser Behavior Beyond Checking Header Strings

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. The Right Header Does Not Prove the Browser Protects Properly

Suppose a Spring Boot application has an integration test:

~~~java
mockMvc.perform(get("/dashboard"))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("script-src 'self'")
    ));
~~~

A PASS proves the server returns a string containing `script-src 'self'`. However, it **does not prove**:

- Same-origin external JavaScript actually loads and executes.
- Unauthorized inline scripts, event handlers, or `eval` are blocked by the browser.
- Valid CSS, images, fonts, API connections, and forms are not broken by the policy.
- Final HTML passing through a reverse proxy/CDN carries the same CSP as Spring's response.
- No other enforcing CSP intersects with this policy.
- Nonces/hashes in headers match the **HTML the browser actually receives**.
- Browsers support the specific directives and enforce them on target versions.

**Content Security Policy (CSP) is a policy enforced by the browser in the document's context.** Spring Security helps emit headers, while browser behavior must be tested separately. Merely seeing a header also does not prove an application has no XSS vulnerabilities.

Lesson objectives:

1. Design a test suite covering both **allowed behaviors** and **behaviors that must be denied**.
2. Combine MockMvc/WebTestClient, DevTools, `SecurityPolicyViolationEvent`, and browser automation.
3. Verify `script-src`, `style-src`, `img-src`, `connect-src`, `form-action`, `base-uri`, and nonce/hash cases.
4. Distinguish Report-Only from enforcing CSP and from CORS, CSRF, authentication, HTTP, or network errors.
5. Diagnose differences across Servlet, WebFlux, origin, CDN, cache, and real browsers.

## 2. Three Layers of Evidence to Combine

A quality test suite must answer three distinct questions:

| Layer | What Is Verified | Typical Tools | Limitations |
|---|---|---|---|
| **A. Server response** | Does the HTML route carry the right CSP header? | MockMvc, WebTestClient, HTTP clients | Does not run JS/CSS or prove browser blocking |
| **B. Browser behavior** | Code runs/is blocked, requests are attempted, UI changes | DevTools, Playwright/Selenium | Does not verify full business logic or server security |
| **C. End-to-end functionality** | Do login, APIs, forms, uploads, and checkout still work with CSP on? | Browser E2E and backend logs | Does not cover every attack variant |

~~~mermaid
flowchart TD
    A[Define allowed and forbidden behaviors] --> B[Verify HTML headers]
    B --> C[Run browser]
    C --> D[Measure DOM and network effects]
    D --> E[Read CSP violations, Console, status]
    E --> F{Does evidence match expectations?}
    F -- No --> G[Distinguish CSP, CORS, CSRF, auth, cache, network errors]
    G --> B
    F -- Yes --> H[Verify business flows and target browsers]
~~~

A solid test requires **at least two signals**. For example, the script block produces no DOM effect **and** a `script-src` violation fires with `disposition: "enforce"`. Seeing only that a script did not run could be caused by HTTP 404 or a JavaScript syntax error.

Conversely, a page "running normally" does not prove CSP blocks dangerous sources; the application might be running `Content-Security-Policy-Report-Only` or `'unsafe-inline'`.

## 3. Building an Expectation Matrix Before Running the Browser

Choose an illustrative policy for a test page at `http://localhost:8080`:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; script-src-attr 'none'; style-src 'self'; style-src-attr 'none'; img-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
~~~

This policy intentionally uses same-origin JS/CSS files, disallows inline scripts/handlers, disallows cross-origin images or APIs, and disallows object/embed.

| Case | What to Test? | What Should CSP Do? | Evidence to Capture |
|---|---|---|---|
| S1 | JS `/js/csp-lab.js` | Allow | Script updates DOM |
| S2 | Inline `<script>` without nonce/hash | Block | No effect + violation |
| S3 | Inline `onclick` | Block | Click does not run handler + violation |
| C1 | CSS file `/css/csp-lab.css` | Allow | Expected computed style |
| C2 | Inline `<style>` | Block | Computed style keeps baseline value + violation |
| I1 | Same-origin image | Allow | `naturalWidth > 0` and HTTP success |
| I2 | Image outside `img-src` | Block | `img-src` violation, not merely a blank image |
| N1 | `fetch("/csp-lab/ping")` | Allow | Valid response + DOM updates |
| N2 | `fetch` to host outside `connect-src` | Block | `connect-src` violation |
| F1 | Same-origin form | Allowed by CSP | HTTP submits cleanly if CSRF/auth align |
| F2 | Cross-origin form | Block | `form-action` violation and no external submit |

When expanding tests, add cases for nonces, hashes, WebSockets, `base-uri`, `frame-src`/`frame-ancestors`, Report-Only, and caching. Do not cram every behavior into a single test, as failures become hard to isolate.

## 4. A Lab Page with Both Positive and Negative Controls

Example HTML for use in **an environment you control**:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>CSP Browser Lab</title>
  <link rel="stylesheet" href="/css/csp-lab.css">

  <!-- CSS block intentionally violating style-src -->
  <style>.inline-style-target { color: rgb(220, 38, 38); }</style>
</head>
<body>
  <h1>Testing CSP</h1>
  <p id="external-status">not run yet</p>
  <p class="inline-style-target">Reference text color</p>

  <button id="inline-button" type="button"
          onclick="document.documentElement.dataset.inlineHandler='executed'">
    Inline handler
  </button>

  <button id="same-origin-fetch" type="button">Same-origin fetch</button>
  <button id="outside-fetch" type="button">Unlisted fetch</button>

  <img id="allowed-image" src="/images/csp-ok.svg" alt="Valid image">
  <img id="blocked-image"
       src="https://outside.example.invalid/pixel.png"
       alt="Unlisted image">

  <script src="/js/csp-lab.js" defer></script>

  <!-- Script without nonce/hash; must be blocked under enforcing policy -->
  <script>
    document.documentElement.dataset.inlineScript = "executed";
  </script>
</body>
</html>
~~~

Sample CSS file:

~~~css
/* /css/csp-lab.css */
.inline-style-target { color: rgb(0, 0, 0); }
~~~

Valid image the demo must serve at `/images/csp-ok.svg`:

~~~xml
<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24">
  <rect width="24" height="24" fill="navy"/>
</svg>
~~~

Trusted JavaScript from `/js/csp-lab.js`:

~~~javascript
document.getElementById("external-status").textContent = "external ok";

document.getElementById("same-origin-fetch")
  .addEventListener("click", async () => {
    try {
      const response = await fetch("/csp-lab/ping");
      document.documentElement.dataset.sameOriginFetch =
        response.ok ? "ok" : "http-error";
    } catch (error) {
      document.documentElement.dataset.sameOriginFetch = "failed";
    }
  });

document.getElementById("outside-fetch")
  .addEventListener("click", async () => {
    try {
      await fetch("https://outside.example.invalid/collect");
      document.documentElement.dataset.outsideFetch = "completed";
    } catch (error) {
      document.documentElement.dataset.outsideFetch = "failed";
    }
  });
~~~

`outside.example.invalid` is a simulated host with no real service, preventing accidental data transmission to external systems. Since that host can fail DNS even if CSP permits it, **never use request failure alone as CSP evidence**. A matching violation is required. For allowed request tests, use an actual endpoint controlled by the team.

**Explaining the controls:** the allowed external script updates `#external-status`; the blocked inline script must not set `dataset.inlineScript`; clicking the inline handler must not set `dataset.inlineHandler`. External CSS sets black text, whereas the inline CSS block sets red text; if inline is blocked, computed style stays black. The valid image counts as a positive control only when the file is actually served with HTTP success.

## 5. Configuring Spring Security Servlet for the Lab Page

Spring MVC/Servlet example. If the project already has authorization or multiple security chains, merge these rules into the real architecture rather than creating a second competing chain:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class CspLabServletSecurity {

    public static final String POLICY =
        "default-src 'none'; " +
        "script-src 'self'; " +
        "script-src-attr 'none'; " +
        "style-src 'self'; " +
        "style-src-attr 'none'; " +
        "img-src 'self'; " +
        "font-src 'self'; " +
        "connect-src 'self'; " +
        "object-src 'none'; " +
        "base-uri 'none'; " +
        "form-action 'self'; " +
        "frame-ancestors 'none'";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(
                "/csp-lab",
                "/csp-lab/ping",
                "/js/csp-lab.js",
                "/css/csp-lab.css",
                "/images/csp-ok.svg"
            ).permitAll()
            .anyRequest().authenticated()
        );

        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(POLICY)
            )
        );

        // Do not disable CSRF, CORS, HSTS, or session protection to test CSP.
        return http.build();
    }
}
~~~

Controller for the HTML page and ping endpoint:

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ResponseBody;

@Controller
public class CspLabController {

    @GetMapping("/csp-lab")
    public String page() {
        return "csp-lab"; // templates/csp-lab.html
    }

    @GetMapping("/csp-lab/ping")
    @ResponseBody
    public String ping() {
        return "pong";
    }
}
~~~

Only responses passing through the matching security chain receive headers from that configuration. A CSP header on `/csp-lab/ping` (JSON or text) **does not set the policy for HTML**; verify the `GET /csp-lab` response separately.

## 6. Spring Security Reactive/WebFlux Configuration

With Reactive/WebFlux, use `ServerHttpSecurity` and `SecurityWebFilterChain`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class CspLabReactiveSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        String policy =
            "default-src 'none'; " +
            "script-src 'self'; " +
            "script-src-attr 'none'; " +
            "style-src 'self'; " +
            "style-src-attr 'none'; " +
            "img-src 'self'; " +
            "font-src 'self'; " +
            "connect-src 'self'; " +
            "object-src 'none'; " +
            "base-uri 'none'; " +
            "form-action 'self'; " +
            "frame-ancestors 'none'";

        http.authorizeExchange(exchanges -> exchanges
            .pathMatchers(
                "/csp-lab",
                "/csp-lab/ping",
                "/js/csp-lab.js",
                "/css/csp-lab.css",
                "/images/csp-ok.svg"
            ).permitAll()
            .anyExchange().authenticated()
        );

        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(policy)
            )
        );
        return http.build();
    }
}
~~~

The HTML page and ping endpoint are served by Reactive controllers/views in the application. CSP semantics **do not change** between Servlet and WebFlux because the browser enforces the policy. If frontend HTML is served by a CDN while WebFlux returns only JSON/SSE, CSP must be emitted **on HTML from the CDN**, not solely on the API.

## 7. MockMvc/WebTestClient: Verifying Headers Within Scope

Servlet:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

mockMvc.perform(get("/csp-lab"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("script-src-attr 'none'")
    ))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("connect-src 'self'")
    ));
~~~

WebFlux:

~~~java
webTestClient.get()
    .uri("/csp-lab")
    .exchange()
    .expectStatus().isOk()
    .expectHeader()
    .valueMatches(
        "Content-Security-Policy",
        ".*script-src 'self'.*"
    );
~~~

These two tests only verify **header values**. They do not run a CSS engine, execute JavaScript, or prove the browser rejects requests outside the allowlist. When a route requires login, tests must set up valid authentication to inspect the actual HTML response rather than simply receiving 302/401/403.

Use server tests to catch wrong header names, missing directives, unexpected policy mutations, or misconfigured chains. Then use browsers to verify **runtime behavior** and **business impact**.

## 8. Manual Observation with DevTools

In the lab environment:

1. Open `/csp-lab` in a supported browser and open DevTools.
2. In **Network**, select the **Document** request. Read both `Content-Security-Policy` and `Content-Security-Policy-Report-Only` in full. Do not confuse CSP on scripts/APIs with the HTML page's CSP.
3. Check whether `csp-lab.js`, `csp-lab.css`, and `csp-ok.svg` actually loaded successfully.
4. Check `#external-status`: the allowed JavaScript file must update its text to `external ok`.
5. Check `document.documentElement.dataset.inlineScript`: it must remain unset (not `executed`).
6. Click the inline handler button: `dataset.inlineHandler` must remain unset.
7. In **Computed Styles**, inspect the color of `.inline-style-target`. The sample policy blocks the inline style block, so the color declared in the external CSS file applies.
8. Click both fetch buttons; cross-check Network and Console to distinguish the permitted same-origin request from the unauthorized external host.
9. Record the browser/version, the directive actually triggering the violation, and the `report`/`enforce` status.

A message might look like:

~~~text
Refused to execute inline script because it violates
the following Content Security Policy directive: "script-src 'self'".
~~~

However, **Console strings are not a stable API across browsers**. Wording and formatting differ across Chromium, Firefox, WebKit, and versions. For automated tests, rely on DOM/network effects and structured violation data.

### Unsubstantiated Inferences

- **"The script didn't run, so CSP blocked it."** A script can fail to run due to HTTP 404, JavaScript syntax errors, wrong MIME type, or import errors.
- **"The page has no errors, so CSP is strict."** The page might be using Report-Only or a policy allowing both trusted and injected code.
- **"There's a Failed to fetch error, so connect-src blocked it."** CORS, DNS, TLS, proxies, or servers could be the cause.
- **"No Console warning appeared, so no violation occurred."** Listener/logging, browser support, and Console filters can differ.

That is why tests need **positive controls, negative controls, and violation signals**, not just a single observation.

## 9. SecurityPolicyViolationEvent: Reading Violations as Structured Data

Browsers can fire a `securitypolicyviolation` event whenever a CSP policy is evaluated as violated. Illustrative listener:

~~~javascript
document.addEventListener("securitypolicyviolation", event => {
  console.log({
    effectiveDirective: event.effectiveDirective,
    violatedDirective: event.violatedDirective,
    blockedURI: event.blockedURI,
    disposition: event.disposition,
    originalPolicy: event.originalPolicy,
    sourceFile: event.sourceFile,
    lineNumber: event.lineNumber
  });
});
~~~

| Field | What Information It Provides | Testing Notes |
|---|---|---|
| `effectiveDirective` | Directive that actually governed the check | Helpful when `script-src-elem`/`-attr` or fallbacks apply |
| `violatedDirective` | Directive reported by the browser as violated | Formatting may vary across browsers |
| `blockedURI` | Blocked destination or content type | Do not assume full URLs, queries, or sensitive data appear |
| `disposition` | `"enforce"` or `"report"` | Separates enforcement from observation |
| `originalPolicy` | Policy string that produced the violation | Important when a response carries multiple CSPs |
| `sourceFile`, `lineNumber` | Source location provided by browser | May be absent or imprecise |
| `sample` | Content snippet when reporting samples are enabled | May be empty; avoid collecting sensitive data |

**When the listener is attached matters greatly.** If the listener is added inside a `defer` JavaScript file, the browser may already have encountered a blocked inline script block earlier; early events can be missed. For manual tests, place the listener in a valid early-running external script. For automation, `page.addInitScript` can install instrumentation before the page runs.

Installing a listener via Playwright browser instrumentation **does not prove instrumentation scripts are permitted by CSP as page scripts**. It merely lets the test capture events; tests proving source lists must use scripts actually loaded along the application path.

Additionally, field support, event frequency, and event types can vary by browser/version. Do not assert exact fixed counts when a page triggers multiple simultaneous violations.

## 10. Playwright: Automating Script Behavior Tests

Playwright can drive real browsers and inspect DOM/network state. Examples below use JavaScript with `@playwright/test`; the backend remains Java Spring Boot. These snippets are **lesson examples**, not mandatory commands to run.

### 10.1. Attaching the Listener Before the Page Loads

~~~javascript
import { test, expect } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
    window.__cspEvents = [];

    document.addEventListener("securitypolicyviolation", event => {
      window.__cspEvents.push({
        effectiveDirective: event.effectiveDirective,
        blockedURI: event.blockedURI,
        disposition: event.disposition,
        originalPolicy: event.originalPolicy
      });
    });
  });
});
~~~

`window.__cspEvents` is test instrumentation prepared for the document, **not a production API**. If a page contains iframes, multi-document routes, or client-side navigation, track which document and timestamp produced each event.

### 10.2. External Script Runs, Inline Script Is Blocked

~~~javascript
test("external script runs while un-nonced inline script is blocked", async ({ page }) => {
  const response = await page.goto("http://localhost:8080/csp-lab");
  expect(response).not.toBeNull();
  expect(response.status()).toBe(200);

  const policy = response.headers()["content-security-policy"];
  expect(policy).toContain("script-src 'self'");

  await expect(page.locator("#external-status")).toHaveText("external ok");

  const inlineExecuted = await page.evaluate(
    () => document.documentElement.dataset.inlineScript
  );
  expect(inlineExecuted).toBeUndefined();

  const violations = await page.evaluate(() => window.__cspEvents);
  expect(violations.some(v =>
    v.effectiveDirective.startsWith("script-src") &&
    v.disposition === "enforce"
  )).toBe(true);
});
~~~

This combines **positive control + negative control + violation event**. It is far stronger than checking header strings alone or checking only that a variable stayed unset.

### 10.3. Inline Event Handler Is Blocked

~~~javascript
test("inline onclick is refused", async ({ page }) => {
  await page.goto("http://localhost:8080/csp-lab");

  await page.locator("#inline-button").click();

  const handlerRan = await page.evaluate(
    () => document.documentElement.dataset.inlineHandler
  );
  expect(handlerRan).toBeUndefined();

  const violations = await page.evaluate(() => window.__cspEvents);
  expect(violations.some(v =>
    ["script-src-attr", "script-src"].includes(v.effectiveDirective) &&
    v.disposition === "enforce"
  )).toBe(true);
});
~~~

In browsers supporting CSP Level 3, `script-src-attr` governs event handlers. When unsupported or omitted, `script-src` governs via fallback. Thus the test allows either directive name across browsers; the security assertion still demands that the handler **never executes**.

### 10.4. Allowed Fetch and Unlisted Fetch

~~~javascript
test("connect-src allows same-origin and blocks external source", async ({ page }) => {
  await page.goto("http://localhost:8080/csp-lab");

  await page.locator("#same-origin-fetch").click();
  await expect.poll(() => page.evaluate(
    () => document.documentElement.dataset.sameOriginFetch
  )).toBe("ok");

  await page.locator("#outside-fetch").click();
  await expect.poll(() => page.evaluate(
    () => document.documentElement.dataset.outsideFetch
  )).toBe("failed");

  const violations = await page.evaluate(() => window.__cspEvents);
  expect(violations.some(v =>
    v.effectiveDirective === "connect-src" &&
    v.disposition === "enforce"
  )).toBe(true);
});
~~~

Note: `outsideFetch === "failed"` **is insufficient** to conclude CSP acted. Because the sample host has no valid DNS, you need the `connect-src` violation with `disposition: "enforce"` as asserted above.

### 10.5. Valid CSS and Images

~~~javascript
test("external CSS and same-origin image work", async ({ page }) => {
  await page.goto("http://localhost:8080/csp-lab");

  const color = await page.locator(".inline-style-target")
    .evaluate(element => getComputedStyle(element).color);
  expect(color).toBe("rgb(0, 0, 0)");

  const width = await page.locator("#allowed-image")
    .evaluate(image => image.naturalWidth);
  expect(width).toBeGreaterThan(0);

  const violations = await page.evaluate(() => window.__cspEvents);
  expect(violations.some(v =>
    v.effectiveDirective.startsWith("style-src") &&
    v.disposition === "enforce"
  )).toBe(true);
});
~~~

Black text comes from **the external CSS file**, while the inline block specifies red. Computed style therefore shows the difference when inline CSS is blocked. Fixtures must be stable: if the external stylesheet 404s or another CSS rule overrides it, fix the fixture before drawing conclusions.

Similarly, `naturalWidth > 0` is meaningful only when `/images/csp-ok.svg` exists and loads cleanly. An empty `img` due to 404 does not prove `img-src` blocked it; to test an unlisted image, check the dedicated `img-src` violation.

## 11. Report-Only Must Have Tests with Different Expectations from Enforcement

Switch the lab page header to:

~~~http
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self'; script-src-attr 'none'; style-src 'self'; img-src 'self'; connect-src 'self'; object-src 'none'; report-uri /_csp/report
~~~

When **no other enforcing CSP exists**:

- The inline script block can execute even while the candidate policy reports a violation.
- Inline `onclick` can execute and emit a violation with `disposition: "report"`.
- Resources outside the allowlist can be attempted even while the candidate policy reports violations.
- Browsers may send reports asynchronously to the collector, without guaranteeing one POST per violation.

Example test in a dedicated lab setup, assuming `localhost:8081` emits only Report-Only CSP:

~~~javascript
test("Report-Only logs without blocking script", async ({ page }) => {
  const response = await page.goto("http://localhost:8081/csp-lab");

  const reportOnly = response.headers()[
    "content-security-policy-report-only"
  ];
  expect(reportOnly).toContain("script-src 'self'");

  const executed = await page.evaluate(
    () => document.documentElement.dataset.inlineScript
  );
  expect(executed).toBe("executed");

  const events = await page.evaluate(() => window.__cspEvents);
  expect(events.some(v =>
    v.effectiveDirective.startsWith("script-src") &&
    v.disposition === "report"
  )).toBe(true);
});
~~~

`localhost:8081` is a **separate test server configuration prepared in advance**, not created automatically by Playwright. If the page also carries an enforcing CSP blocking inline code, expecting the script to run will fail; that is an environment/header-pipeline issue, not a bug in Report-Only.

**Never require an exact HTTP POST count at the collector per violation.** Reporting may be batched, throttled, delayed, or unsupported in a browser. Test browsers via runtime behavior and events; test collectors via dedicated integration tests, supplemented by an end-to-end reporting smoke test in target browsers when appropriate.

## 12. Nonce: Testing Same-Response Matching and Freshness

A test checking only:

~~~http
Content-Security-Policy: script-src 'self' 'nonce-REQUEST_VALUE'
~~~

does not prove nonces work securely. Verify:

1. A real nonce is generated with strong randomness, fresh for **each HTML response needing a nonce**.
2. The CSP header and trusted `<script>`/`<style>` tags share **the same nonce** in that response.
3. Scripts with a matching nonce run; scripts lacking a nonce or with a wrong nonce are blocked.
4. Two independent HTML requests produce different nonces with overwhelming probability.
5. Proxies/caches never replay HTML carrying a stale nonce or swap headers without updating the body.

Playwright example assuming `/csp-nonce-lab` generates dynamic nonces:

~~~javascript
test("header and HTML share nonce; subsequent response gets fresh nonce", async ({ page }) => {
  const first = await page.goto("http://localhost:8080/csp-nonce-lab");
  const policyA = first.headers()["content-security-policy"];
  const htmlA = await first.text();

  const matchA = /'nonce-([A-Za-z0-9+/=_-]+)'/.exec(policyA);
  expect(matchA).not.toBeNull();
  const nonceA = matchA[1];
  expect(htmlA).toContain('nonce="' + nonceA + '"');

  // Reload must fetch a genuinely new HTTP response; control route caching.
  const second = await page.reload();
  const policyB = second.headers()["content-security-policy"];
  const htmlB = await second.text();
  const matchB = /'nonce-([A-Za-z0-9+/=_-]+)'/.exec(policyB);
  expect(matchB).not.toBeNull();

  const nonceB = matchB[1];
  expect(htmlB).toContain('nonce="' + nonceB + '"');
  expect(nonceB).not.toBe(nonceA);
});
~~~

This tests the **header–HTML contract**; pair it with tests confirming nonced scripts **actually execute** and un-nonced scripts are blocked. Two different enforcing CSPs can cause a script whose nonce matches one policy to still be blocked by the other.

**DOM quirk note:** some browsers mask nonce values from `element.getAttribute("nonce")`; the IDL property `element.nonce` may expose it as expected. Comparing against **raw response HTML** as above avoids browser attribute-hiding quirks.

For dynamic HTML containing nonces, govern shared caching. Two independent requests must never receive the exact same cached HTML carrying an old nonce; revisiting a page via *back-forward cache* can restore an existing document rather than proving the server sent a fresh response.

## 13. Hash: Actual Content Must Match Character-for-Character

For a static script:

~~~html
<script>window.appReady = true;</script>
~~~

the server can declare a CSP hash:

~~~http
Content-Security-Policy: script-src 'self' 'sha256-ACTUAL_BASE64_DIGEST'
~~~

`ACTUAL_BASE64_DIGEST` is a **placeholder** and must be replaced with the real Base64 digest of `window.appReady = true;`. Hashes exclude opening/closing tags and are not hex strings. When template formatters, minifiers, CDNs, or build tools add whitespace or alter code, digests can stop matching.

| Test | What to Verify in the Browser |
|---|---|
| Inline script whose content matches the hash | Runs if no other policy blocks it |
| Content changes while policy keeps old hash | Blocked if no other allowance applies |
| Hash placed in `script-src` while `script-src-elem` is separate | Must inspect the directive actually governing scripts |
| Hash of `<script>` while `onclick` is unauthorized | Handler remains blocked |
| CDN alters inline script content post-build | Can trigger CSP failures on public paths |

A server-side integration test can re-hash content inside **rendered HTML** and match it against CSP. Still, browser tests are required to confirm execution on matching hashes and blocking on mismatched hashes. Simply seeing `'sha256-'` in the header is insufficient.

## 14. Testing the Exact Resource Type and Effective Directive

CSP governs distinct resource types and behaviors. Never infer from a hostname that all requests go through the same directive:

| Behavior | CSP Directive to Inspect | Appropriate Browser Signal |
|---|---|---|
| `<script src>` | `script-src-elem` → `script-src` → `default-src` | Script runs / is refused |
| Inline `<script>` | `script-src-elem` → `script-src` | Inline code effect / no effect |
| `onclick`/`onerror` | `script-src-attr` → `script-src` | Handler runs / is refused |
| Stylesheet/`<style>` | `style-src-elem` → `style-src` | Computed style |
| `style="..."` | `style-src-attr` → `style-src` | Style attribute applies / fails |
| `<img>` and CSS background image | `img-src` → `default-src` | Image displays, matching violation |
| `@font-face` font | `font-src` → `default-src` | Font actually downloads and renders |
| `fetch`/XHR | `connect-src` → `default-src` | Connection violation + Network |
| WebSocket/SSE/Beacon | `connect-src` → `default-src` | Browser allows / blocks connection |
| HTML form submit | `form-action` | Submits to valid / invalid destination |
| `<base href>` | `base-uri` | `document.baseURI` and relative URLs |
| Iframe loaded by page | `frame-src` and matching fallback | Frame loads / is blocked |
| Page embedded by another website | `frame-ancestors` | Parent page can / cannot frame it |

Note: `base-uri`, `form-action`, and `frame-ancestors` **do not fall back from `default-src`**. Hence tests checking only `default-src 'none'` do not prove those behaviors are restricted.

### 14.1. WebSocket and SSE

JavaScript example:

~~~javascript
const ws = new WebSocket("wss://events.example.net/live");
const events = new EventSource("https://api.example.net/events");
~~~

Both connections fall under `connect-src`. When they are **not** in the allowlist, tests should verify violations. Once allowed by CSP, the browser can still fail to connect if a proxy breaks WebSocket upgrades, WSS/TLS fails, SSE lacks CORS, authentication fails, or the server rejects `Origin`.

**Frontend CSP does not replace Origin validation on WebSocket servers.** Another website is not subject to your app's CSP. When testing cross-site WebSocket hijacking in a lab, verify the server's rejection decision independently of the connecting page's CSP.

### 14.2. Fonts and Canvas

A font CDN allowed by `font-src` can still be blocked by **CORS**. A cross-origin image allowed by `img-src` and displayed visibly on the page can still *taint* a canvas if JavaScript attempts pixel reads without loading the image under proper CORS mode.

Tests should separate:

1. Whether CSP permits the resource URL.
2. Whether the browser fetches a properly formatted HTTP response.
3. Whether CORS/data-reading permissions succeed.
4. Whether the UI/feature actually uses the resource successfully.

## 15. Testing form-action and base-uri on Dedicated Pages

These two directives are especially easy to overlook because they have no fallback from `default-src`.

### 15.1. Form Submit

Demo page:

~~~html
<form id="internal-form" action="/csp-lab/submit" method="post">
  <input name="memo" value="demo">
  <button type="submit">Submit internal</button>
</form>

<form id="outside-form"
      action="https://outside.example.invalid/submit"
      method="post">
  <input name="memo" value="demo">
  <button type="submit">Submit external</button>
</form>
~~~

With `form-action 'self'`, the browser is forbidden from submitting to hosts outside the allowlist. Prove the result with a **`form-action` violation**, not merely because navigation failed on a non-existent test host.

A `<button formaction="...">` can override the form's `action` destination. If the product uses that attribute, test every effective chosen destination.

**CSP is not CSRF protection.** A same-origin POST can be allowed by CSP yet receive HTTP 403 from Spring Security due to a missing CSRF token. For valid functional tests, supply proper tokens and authentication rather than disabling CSRF app-wide just to make tests pass.

### 15.2. Base URI

A test page has:

~~~html
<head>
  <base href="https://outside.example.invalid/assets/">
</head>
<body>
  <a id="relative-link" href="help">Help</a>
</body>
~~~

With `base-uri 'none'`, the browser must not apply this tag's base URL. Tests should inspect `document.baseURI`, the link's resolved address, and the `base-uri` violation. Do not merely check whether `<base>` exists in the DOM: CSP can refuse **applying** the base URL without deleting the element.

For consistent testing, use a document containing only the single `<base>` tag under test. If an earlier base tag already exists, adding another later may have no URL effect due to HTML ordering rules.

## 16. frame-src and frame-ancestors Test Two Opposite Directions

~~~text
Page A --<iframe src=B>--> Page B
    A's frame-src controls whether A loads B.
    B's frame-ancestors controls who is allowed to embed B.
~~~

If Page B returns:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

host Page A on a controlled test origin and attempt to embed B. Expected outcome: the browser refuses to render B inside the frame due to `frame-ancestors`.

**Control setup:** if Page A simultaneously has `frame-src 'none'`, A itself blocks loading the iframe before B's policy is fully evaluated. To verify B's `frame-ancestors`, Page A must have a policy allowing the embedding attempt.

`frame-ancestors` must be tested using **enforcing CSP**. Never assume that seeing no reports in Report-Only proves clickjacking protection works.

## 17. Separating CSP from Network Errors and Other Spring Security Mechanisms

| Symptom | CSP Signal | Other Causes to Check |
|---|---|---|
| `fetch` fails | `connect-src` violation with `enforce` | CORS, DNS, TLS, server 401/403/500 |
| WebSocket fails to open | `connect-src` violation | Proxy upgrade, WSS, Origin, authentication |
| Form POST fails | `form-action` violation | CSRF token, permissions, route, server |
| JS does not run | `script-src` or `script-src-elem` violation | Wrong MIME, 404, module import failure, syntax error |
| Handler does not run | `script-src-attr` violation | Click did not fire, buggy code |
| CSS does not apply | `style-src` violation | CSS selector, specificity, 404 |
| Font missing | `font-src` violation | Font CORS, missing glyphs, broken file |
| Image missing | `img-src` violation | CDN 404, expired signed URL, corrupt file |
| Blank iframe | `frame-src`/`frame-ancestors` violation | `X-Frame-Options`, iframe sandbox, HTTP error |
| HTTPS page loads HTTP | Related CSP policy may exist | Browser blocks mixed content independently |

Several mechanisms interact at once. For instance, if HTML's CSP has `connect-src 'self'` disallowing an external API, the browser still will not connect even if API CORS is configured properly. Conversely, adding the API to `connect-src` does not fix missing CORS headers on the API.

For HTML responses behind a TLS reverse proxy, distinguish the browser's public origin from internal upstream addresses. `'self'` is evaluated by the browser against the open document's origin, not against internal Spring container names.

**Never disable CORS, CSRF, HSTS, cookie/session protection, or HTTP firewall to resolve a failing CSP test.** Pinpoint the real root cause and fix the right layer.

## 18. Testing Behind Proxies/CDNs: Why Origin PASSES Yet Public FAILS?

Spring Security might return:

~~~http
Content-Security-Policy: script-src 'self' 'nonce-ONE_RESPONSE_NONCE'
~~~

while the proxy adds:

~~~http
Content-Security-Policy: script-src 'self'
~~~

If the browser receives **two enforcing CSPs**, an inline script carrying a valid nonce for the first policy can still be blocked by the second policy. A MockMvc test inspecting only Spring's CSP will miss this issue.

| Measurement Point | Method | What to Verify |
|---|---|---|
| **Origin** | MockMvc, WebTestClient, or HTTP to staging upstream | Headers emitted by Spring |
| **Public path** | Playwright, DevTools, HTTP client via proxy/CDN | All final CSPs and served HTML body |
| **Cache hit** | Controlled repeated GETs monitoring cache metadata | HTML and header share version; no unintended nonce reuse |
| **Cache miss** | Request through edge with controlled cache state | Matches origin output |
| **Error pages** | 404/500, login, redirects | Target HTML pages still carry proper protection |

### Two Common Nonce Caching Bugs

1. **CDN replays both headers and body** with an old nonce: the script may keep running, yet the nonce is no longer fresh per served response.
2. **CDN serves stale body while proxy swaps in a new nonce header**: script tags carry the old nonce that mismatches CSP and get rejected.

Verify with two **genuinely new HTML HTTP requests**, rather than navigating back via *back-forward cache* and assuming the server returned a fresh response.

### ETag and 304

When the browser receives `304 Not Modified`, it can combine response metadata with cached body content per HTTP rules. Never inspect a bodyless 304 response alone and conclude whether nonces/hashes match. Identify **the actual HTML used by the browser**, the final policy, and the cache version.

For personalized HTML carrying nonces, consider avoiding shared caches via appropriate cache policies (e.g., `Cache-Control: no-store` when required). For static HTML with external scripts or CSP hashes on immutable code, caching is generally simpler.

### Multiple Policies and Report-Only

~~~http
Content-Security-Policy: script-src 'self' https://static.example.net
Content-Security-Policy: script-src 'self'
Content-Security-Policy-Report-Only: script-src 'none'
~~~

A script from the CDN can be blocked by the second enforcing policy even though the first allows it. The Report-Only policy only logs within its supported scope. When testing, record all headers and `disposition` values rather than reading one value and assuming "the last header overrides earlier ones."

## 19. Organizing CI Tests and Reducing Flakiness

Separate test tiers by timing and cost:

| Test Type | When to Run | Key Focus |
|---|---|---|
| Header unit/integration | Every security config change | HTML routes, header types, directives |
| Browser smoke | Every frontend build | Valid JS/CSS/images work; inline blocked |
| Browser CSP matrix | Before policy rollout | Directives across multiple browsers |
| Nonce/hash contract | When changing SSR/templates/build/cache | Header–body same response; fresh nonce; valid hash |
| Proxy/CDN integration | On staging before production | Final CSP, 200/302/404/304, caching |
| End-to-end business flows | Before/after enforcement | Login, checkout, upload, API, SSO |

Playwright can target Chromium, Firefox, and WebKit engines for the browsers your product supports. However, **support for CSP Level 3, the Reporting API, and event details can differ**. Never assume a PASS on Chromium represents every browser.

To reduce flaky tests:

- Use fixtures and endpoints managed by your team; never depend on public CDNs for positive controls.
- Never assert exact Console strings or violation event ordering during parallel loads.
- Never use fixed sleeps instead of waiting for DOM state, requests, or events.
- Never require collectors to receive exactly one POST per violation, since reports can arrive asynchronously or batched.
- Set up proper test data and permissions; never use production accounts or real sensitive data.
- Nonce tests must control caching and inspect genuinely fresh HTTP responses.
- Name tests after real evidence, e.g., `blocksUnapprovedInlineScript`, not `preventsEveryXss`.
- When testing frames/cross-origin/WebSockets, use a clearly configured multi-origin test setup.

## 20. Diagnosing Flawed Tests and Fixing Root Causes

| Observed Result | Risk of Wrong Conclusion | How to Re-Verify |
|---|---|---|
| Header contains `script-src 'self'` | Assuming inline scripts are definitely blocked | Measure DOM and enforcing violations |
| Script does not run | Assuming CSP protected the page | Check JS request, 404, syntax, MIME, and Console |
| External fetch fails | Assuming `connect-src` blocked it | Check `effectiveDirective` and `disposition` |
| External image fails to show | Assuming `img-src` blocked it | Check CSP events and Network |
| Listener captures no events | Assuming no violation happened | Attach early; check browser support |
| Report-Only reports violation | Assuming it already blocked | Test runtime effect and enforcing CSP separately |
| CSP collector gets no POST | Assuming policy is inactive | Check collector, async reporting, browser support |
| Nonce matches one header | Assuming script definitely runs | Check for a second CSP and browser execution |
| Back navigation keeps old nonce | Assuming CDN reused nonces | Distinguish bfcache from HTTP reload |
| Inline CSS fails to change UI | Assuming style was blocked | Use reference computed style and violation |
| Same-origin form returns 403 | Assuming `form-action` blocked it | Check CSRF/authorization on server |
| Origin test PASSES, public FAILS | Assuming Spring code is wrong | Inspect proxy, CDN, cache, and error pages |
| PASSES on one browser | Assuming coverage is complete | Test other target browsers |
| Many reports from odd URLs | Assuming domain needs adding to CSP | Verify features, extensions, and source trust |

### Four-Step Debugging Workflow

1. **Identify the behavior:** did code fail to run, a request fail, the page fail to render, or a business flow break?
2. **Read structured causes:** `effectiveDirective`, `disposition`, HTTP status, Console errors, and network traces.
3. **Use controls:** does the exact same resource type from an allowed source work?
4. **Trace the response path:** which HTML, security chain, proxy, cache, browser, and policy version produced the result?

Only then decide whether to update code, CSP source lists, API settings, or infrastructure. Above all, never automatically add domains seen in violations to allowlists.

## 21. Sample Security Test Report Template

For reviewable testing, reports should specify environment and evidence:

| Field | Example |
|---|---|
| Route | `GET /csp-lab` |
| Environment | Staging behind reverse proxy |
| Browser | Configured CI Chromium build |
| Enforcing CSP | `script-src 'self'; script-src-attr 'none'` |
| Report-Only | None, or separate candidate version |
| Positive control | Same-origin JS sets `external-status = external ok` |
| Negative control | Inline script does not set `dataset.inlineScript` |
| CSP violation | `script-src-elem`/`script-src`, `disposition: "enforce"` |
| Internal API result | GET ping HTTP 200, UI updates status |
| Conclusion | PASS for **defined behaviors**, does not guarantee against all XSS |

If FAIL, also record the final CSP headers, route URL, browser/version, resource/network status, which policy blocked it, and differences between origin and public paths. Never log tokens, cookies, personal data, or unnecessary full query strings.

**A passing browser test does not prove the entire system is secure:** authorized JavaScript can still contain DOM XSS, same-origin endpoints can lack authorization, and other channels (images, forms, iframes) may require dedicated directives. CSP must combine with code review, HTML escaping/sanitization, CORS, CSRF, HSTS, HTTP firewall, and session protection.

## 22. Capstone Practice Exercise

**Context:** A Spring Boot dashboard has passing CSP header tests, yet production occasionally blocks scripts and occasionally does not. Use real browsers to find the cause and prove the policy.

1. Build `/csp-lab` with an external script, inline script, inline handler, external/inline CSS, valid image, and fetch buttons.
2. Configure enforcing CSP via Spring Security **Servlet**, then create an equivalent setup with **WebFlux**. Do not disable CSRF/CORS/session protections.
3. Write MockMvc/WebTestClient tests checking the HTML route header and explain why header tests alone are insufficient.
4. Open DevTools and record the runtime effect of each resource type alongside matching violations.
5. Use Playwright to automatically assert that the external script runs, inline scripts/handlers are blocked, same-origin fetch succeeds, and unlisted fetch triggers a violation.
6. Set up a separate Report-Only environment; compare `disposition: "report"` against `"enforce"` and inline script execution outcomes.
7. Add a dynamic nonce page; read headers and HTML from **the same response** and verify two independent HTTP requests get distinct nonces.
8. Create a static inline script with a CSP hash; alter whitespace without updating the hash to build a negative test case.
9. Test `form-action`/`base-uri` on dedicated pages. Distinguish CSP-blocked form submissions from 403 POSTs caused by CSRF.
10. Test iframes or WebSockets if relevant to the system; check both browser policy and server decisions.
11. Route traffic through a test proxy/CDN public path, create two enforcing CSPs or desynchronized nonce body/headers, and show why origin-only tests missed it.
12. Produce a summary report table with browser, received headers, behavior, CSP events, and E2E outcomes for critical features.

### Self-Assessment Questions

1. Why does `containsString("script-src 'self'")` fail to prove inline scripts are blocked?
2. What errors other than CSP can prevent a script from running?
3. Why do tests need both a same-origin script running and an unpermitted inline script being rejected?
4. Which `SecurityPolicyViolationEvent` fields help distinguish enforcement from Report-Only?
5. Why can a late-registered listener miss violations during HTML parsing?
6. Why is a non-existent host not strong enough negative evidence for `connect-src`?
7. When `script-src-attr` is absent or unsupported by a browser, which directive acts as fallback?
8. Why must nonce tests compare headers and body from **the exact same HTTP response**?
9. How does back/forward cache differ from an HTTP cache hit in nonce testing?
10. Why can an inline script hash break after a build/minification step?
11. Does `form-action` replace CSRF tokens? Why or why not?
12. How do `frame-src` and `frame-ancestors` govern opposite embedding directions?
13. Why should collectors not be required to receive exactly one report per violation?
14. When origin PASSES yet browser-via-CDN FAILS, which layers should be inspected?
15. Can a second enforcing CSP reject a script permitted by the first policy?
16. Why is testing in a single browser insufficient to conclude CSP Level 3 works across all browsers?

## 23. Key Takeaways

**Checking CSP header strings is necessary, yet insufficient.** A trustworthy CSP test suite must prove **legitimate resources work, unauthorized behaviors are rejected by browsers, and the policy actually sits on HTML responses**. Combine MockMvc/WebTestClient with DevTools, `SecurityPolicyViolationEvent`, Playwright, and functional testing. A violation with `disposition: "report"` only indicates observation; enforcement tests must verify real blocking.

When using nonces/hashes, inspect **both header and HTML from the same response**, then verify browser behavior. With reverse proxies/CDNs or multiple CSPs, test the **final public path** and caching, not just Spring configuration. Distinguish CSP from CORS, CSRF, authentication, DNS, HTTPS/HSTS, and HTTP errors. Within `SPRING_SECURITY_HTTP_PROTECTION`, CSP is a risk-mitigation layer complementing safe HTML handling, HTTP firewalls, and session protection—never proof that all XSS has been eliminated.
