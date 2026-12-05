# Testing Allowed Scripts, CSP-Blocked Scripts, and Violation Reports

**Content Security Policy (CSP)** is a browser defense layer that lets an application declare **which script sources and execution mechanisms are permitted**. When a Spring Boot page returns `Content-Security-Policy: script-src 'self'`, the browser allows JavaScript loaded from **the page's own origin** while blocking inline `<script>` blocks, inline event handlers, and `<script src>` tags pointing to unlisted origins. Just as importantly, CSP has two distinct modes to test separately: **enforce** (actually blocks) and **report-only** (reports violations without blocking under that policy).

During testing, never collapse **"JS file downloaded"**, **"script executed"**, **"browser blocked execution"**, and **"server received a report"** into one conclusion. A script may never be downloaded due to CSP; a JS response may return `200` yet never execute; a violation may appear in Console with zero HTTP reports because report delivery is **best-effort**. Conversely, a page using a report-only policy will still execute scripts flagged as violations.

This lesson belongs to the **Browser Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, focusing on CSRF, CORS, HTTP security headers, CSP, HSTS, the HTTP firewall, sessions, and security scenario testing across Spring Security **Servlet and Reactive**. The main lab uses Spring Boot 3.x, Spring Security Servlet 6.x, Java 17+, a secondary local origin, and Playwright; all scenarios use dummy resources controlled by the learner.

**After this lesson, you will be able to:** verify same-origin external scripts run while inline and cross-origin scripts are blocked by CSP; distinguish `script-src` from `script-src-elem`, `script-src-attr`, and `default-src`; measure enforce vs. report-only CSP, Console output, and `securitypolicyviolation` events; safely receive `report-uri`/Reporting API payloads; understand nonces, hashes, and `strict-dynamic`; separate CSP from CORS, SRI, MIME checks, sandboxes, HTTPS, and CSRF; write controlled MockMvc/Playwright tests; and evaluate reverse-proxy deployments.

## 1. Threat model: how does CSP reduce harm from unwanted scripts?

Web apps contain many input surfaces: comments, search boxes, product descriptions, rich text, or third-party data. If that data is improperly rendered as HTML/JavaScript, an attacker can try to execute scripts within the application's origin (**cross-site scripting, XSS**). CSP does not fix missing output escaping or injection bugs, yet provides **defense in depth** that restricts paths for loading and executing scripts.

For example, when a page returns:

```http
Content-Security-Policy: default-src 'none'; script-src 'self'; object-src 'none'; base-uri 'none'
```

modern browsers typically behave as follows:

| Element on the page | Allowed by `script-src 'self'`? | Explanation |
| --- | --- | --- |
| `<script src="/lab/assets/allowed.js"></script>` | **Yes**, if other policies allow it | Same origin and valid path |
| `<script>console.log("inline")</script>` | **No** | Inline script lacks a nonce/hash or `'unsafe-inline'` |
| `<button onclick="doSomething()">` | **No** | Inline event handler restricted; `script-src-attr` nuances apply |
| `<script src="http://127.0.0.1:8081/foreign.js"></script>` | **No** | Different origin and not on the allow-list |
| `eval("...")` / `new Function("...")` | **No** under this policy | Lacks `'unsafe-eval'` |
| Legitimate JS using `addEventListener(...)` | **Yes** | Listener registered from an already-allowed script |

**Never treat CSP as your sole XSS defense.** Continue context-aware output escaping/encoding, use safe templates/sanitizers, avoid injecting untrusted HTML, and maintain proper authentication, authorization, CSRF, and cookie/session protections. A CSP-trusted script containing a DOM XSS flaw can still cause harm.

### Ethical and security boundaries of the lab

Every "blocked script" here merely updates a dummy HTML status line or logs to `console.log`—it **never harvests cookies, tokens, account data, or contacts third-party hosts**. Test only on local or HTTPS test systems you control. CSP violation reports can carry sensitive URLs or excerpts; receiving endpoints must treat incoming reports as **untrusted data**.

## 2. Five layers to observe when testing script CSP

```mermaid
flowchart TD
    A["HTML creates script element or inline code"] --> B{"Does CSP policy allow it?"}
    B -- "No" --> C["Browser blocks request/execution and creates violation"]
    B -- "Yes" --> D["Can dispatch JavaScript GET"]
    D --> E{"HTTP/network/MIME/SRI all valid?"}
    E -- "No" --> F["Script fails to run for non-CSP reason"]
    E -- "Yes" --> G["Script executes"]
    C --> H["Console and securitypolicyviolation event"]
    H --> I["report-uri/report-to if deliverable"]
    G --> J["App/UI updates"]
```

| Layer | What to confirm | Evidence |
| --- | --- | --- |
| **Policy** | Which `Content-Security-Policy` header reached the browser—enforce or report-only? | Network → Response Headers |
| **Network** | Did external JS send an actual GET, and with what MIME/status? | Network → JS/All |
| **Execution** | Did the script actually run, update the DOM, or attach handlers? | UI/DOM and Playwright |
| **Violation** | Which CSP directive triggered, and what did the browser report? | Console, `securitypolicyviolation` event |
| **Reporting** | Did the server receive reports and handle them safely? | Endpoint telemetry; never assert exact report counts |

**A script blocked by CSP may never dispatch a GET to the script origin.** Conversely, the browser may receive a JavaScript response and still refuse to **execute** it due to MIME type, SRI, or another check. Never use HTTP `200` alone to claim CSP allowed a script to run.

## 3. `Content-Security-Policy` vs. `Content-Security-Policy-Report-Only`

Two HTTP response header names are easily confused:

```http
Content-Security-Policy: script-src 'self'
```

**Enforce** header: violations are blocked by the browser per policy, alongside supported error/telemetry reporting.

```http
Content-Security-Policy-Report-Only: script-src 'self'; report-uri /lab/csp-reports
```

**Report-only** header: violations are detected and reported, yet **this report-only policy does not block execution**. If the same response also carries an **enforcing CSP**, that enforcing policy can still block the script.

| Scenario | Inline script without nonce/hash | Console | HTTP report |
| --- | --- | --- | --- |
| Enforce CSP `script-src 'self'` only | **Blocked** | Usually logs violation | May be sent if policy declares a reporting endpoint |
| Report-only CSP `script-src 'self'` only | **Executes** unless blocked elsewhere | Usually logs report-only warning | May be sent if endpoint declared |
| Both enforce and report-only | Follows **enforce** policy | May log both notices | Depends on both policies and delivery |
| No CSP | Not blocked by CSP | No CSP violation from that policy | No CSP report from that policy |

**Report-only is not XSS protection.** It is useful for measuring compatibility before tightening enforcement. Never leave a policy **solely** in report-only mode in production and claim the app blocks untrusted scripts.

## 4. Directives governing which scripts are permitted

| Directive / source expression | Role |
| --- | --- |
| `script-src` | Overall rules for script sources and certain execution modes |
| `script-src-elem` | Rules specifically for `<script>` elements when declared; falls back per CSP |
| `script-src-attr` | Rules specifically for inline script attributes like `onclick` when declared |
| `default-src` | Fallback for many fetch directives, including scripts when more specific directives are absent |
| `'self'` | **The document's exact origin**: matching scheme, host, and port |
| `'none'` | Allows no sources for that directive |
| `https://cdn.example.test` | Specific allowed origin by scheme/host (and port if specified) |
| `'nonce-<value>'` | Allows inline/external script elements carrying a matching nonce per CSP |
| `'sha256-<base64>'` | Allows inline script content matching that exact hash |
| `'strict-dynamic'` | Propagates trust from nonce/hash-trusted scripts to dynamically loaded scripts in CSP3 |
| `'unsafe-inline'` | Allows inline execution broadly; avoid general use |
| `'unsafe-eval'` | Allows eval/string-to-code mechanisms normally blocked by CSP; avoid |
| `report-uri` / `report-to` | Configures violation reporting; **does not** alter which scripts run |

### `default-src` is not a no-op

If a response specifies only:

```http
Content-Security-Policy: default-src 'self'
```

many browsers apply `'self'` as a **fallback for scripts**. Inline `<script>` blocks remain blocked without a nonce/hash or inline permission; not all scripts are allowed. Once you declare `script-src` explicitly, follow CSP3 **fallback and precedence rules** (`script-src-elem`/`script-src-attr`) rather than looking only at `default-src`.

### `script-src 'self'` does not mean same-site

A page at `http://localhost:8080` and a JS file at `http://localhost:8081` have different **origins** due to port, even though they are usually same-site. `'self'` does not allow port 8081. Likewise, `https://app.example.test` and `https://cdn.example.test` may share a site yet are **different origins**; allowing that CDN requires explicit policy configuration.

## 5. Inspect headers on the right response: the hosting document's policy

For:

```html
<script src="http://127.0.0.1:8081/foreign.js"></script>
```

the `script-src` policy deciding whether that file loads and executes is the **CSP of the document containing the script tag**—e.g. the response for `http://localhost:8080/lab/enforce`—**not** any CSP header attached separately to `foreign.js` by the static server. A JS resource returning `200` with no CSP header of its own can still be blocked by the parent document's CSP.

When debugging, open Network → select the **Document** `/lab/enforce` or `/lab/report-only` → check **Response Headers**. Then inspect the script request. If CSP blocked loading beforehand, the foreign URL may show no actual GET or appear as `blocked:csp` depending on browser. Never open `foreign.js` directly in a tab and claim it runs inside the page.

## 6. Lab architecture: one document, two policies

We intentionally share **one HTML template** across two routes so differences in behavior stem from the response policy:

| Component | URL | Function |
| --- | --- | --- |
| **Enforce** page | `http://localhost:8080/lab/enforce` | Runs self-hosted script; blocks inline and foreign scripts |
| **Report-only** page | `http://localhost:8080/lab/report-only` | Logs violations yet **does not block** scripts under that policy |
| Self-hosted script | `http://localhost:8080/lab/assets/allowed.js` | Updates UI via `addEventListener` |
| Observer script | `http://localhost:8080/lab/assets/observer.js` | Captures `securitypolicyviolation` early |
| Foreign test script | `http://127.0.0.1:8081/foreign.js` | Sets a single marker in dummy HTML |
| Report sink | `POST http://localhost:8080/lab/csp-reports` | Receives reports and only increments a counter |
| Report telemetry | `GET http://localhost:8080/lab/report-stats` | Reads received report count |
| Dedicated nonce page (extension) | `http://localhost:8080/lab/nonce` | Demonstrates a fresh nonce per response |

```mermaid
flowchart LR
    E["Document /lab/enforce"] -->|script-src 'self'| S["/lab/assets/allowed.js"]
    E -->|Inline / foreign.js| X["Browser BLOCK + violation"]
    R["Document /lab/report-only"] --> S
    R -->|Inline / foreign.js| Y["Browser RUN + report-only violation"]
    X --> Z["POST /lab/csp-reports best effort"]
    Y --> Z
    E --> T["GET /lab/report-stats"]
    R --> T
```

The lab runs strictly on loopback, uses no real accounts or services, and loads no external CDN libraries. **JavaScript on the foreign origin performs only a harmless DOM update to reveal the difference**, making no external network calls.

## 7. Servlet `SecurityFilterChain`: separating enforce and report-only

With Spring Boot 3.x / Spring Security 6.x, include:

```text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-thymeleaf
spring-boot-starter-test       (test scope)
spring-security-test          (test scope)
```

`application.properties` for the **lab**:

```properties
server.port=8080
server.servlet.session.cookie.http-only=true
```

Configure `CspLabSecurity.java`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class CspLabSecurity {

    // Policy kept identical across both modes intentionally.
    private static final String POLICY =
        "default-src 'none'; " +
        "script-src 'self'; " +
        "connect-src 'self'; " +
        "img-src 'self'; " +
        "style-src 'self'; " +
        "object-src 'none'; " +
        "base-uri 'none'; " +
        "form-action 'self'; " +
        "report-uri /lab/csp-reports";

    @Bean
    @Order(1)
    SecurityFilterChain reportOnlyLab(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/lab/report-only")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(POLICY)
                    .reportOnly()))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain enforcedLab(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/lab/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            // Automatic browser reports carry no CSRF token.
            // Exempt ONLY the report sink; never disable CSRF globally.
            .csrf(csrf -> csrf
                .ignoringRequestMatchers("/lab/csp-reports"))
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(POLICY)))
            .build();
    }
}
```

**Explanation of decisions:**

1. The `@Order(1)` chain matches **only** `/lab/report-only` and emits `Content-Security-Policy-Report-Only` with `script-src 'self'`. Inline and foreign scripts run because **this policy** does not block them.
2. The `@Order(2)` chain matches the remaining lab paths, emits enforcing `Content-Security-Policy`, and retains Spring Security's default security headers.
3. `permitAll()` merely avoids login in the lab **without disabling CSRF** on other POSTs. Only `POST /lab/csp-reports` is CSRF-exempt so browsers can deliver tokenless violation reports. Treat that endpoint strictly as an **untrusted ingestion sink**, never as a business write API.
4. `report-uri /lab/csp-reports` is same-origin, avoiding unnecessary cross-origin report delivery issues in the lab. Delivery can still be blocked by browser extensions, privacy rules, or network drops.
5. `.contentSecurityPolicy(...)` does not mean `script-src` is enabled automatically in every Spring Security app. **You configure CSP explicitly**, whereas Spring Security defaults cover headers like XFO and `X-Content-Type-Options`.

**Scope:** this configuration assumes Spring Security 6.x providing `reportOnly()` on `ContentSecurityPolicyConfig`. Check the exact API/version you use and **verify the emitted response header name** rather than assuming a bean configuration guarantees runtime output.

### Why not send both enforce and report-only in the same test?

If one response carries an **enforcing CSP** blocking inline scripts alongside a **report-only CSP** flagging inline scripts, the inline script **will not run**, masking report-only behavior. To cleanly isolate report-only's "report without blocking" behavior, `/lab/report-only` **must not receive another stricter enforcing script policy**. Reverse proxies can accidentally inject an enforcing policy, so always check the final response.

### CORS and CSRF do not replace CSP

A **classic script** `<script src="http://127.0.0.1:8081/foreign.js">` can be loaded and executed by the browser **without ACAO**, provided CSP allows it. For module scripts or `fetch`, CORS rules differ. `CsrfFilter` primarily guards unsafe HTTP requests and does not stop inline JavaScript from running. CSP script policy is a distinct defense layer from CORS and CSRF.

## 8. Controller serving shared HTML and minimal report collection

Create `CspLabController.java`:

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseBody;

@Controller
public class CspLabController {

    private final AtomicInteger reportsReceived = new AtomicInteger();

    @GetMapping({"/lab/enforce", "/lab/report-only"})
    String page() {
        // Identical response body; policy differs by filter chain.
        return "csp-lab";
    }

    @PostMapping("/lab/csp-reports")
    @ResponseBody
    ResponseEntity<Void> collectReport(
            @RequestBody(required = false) String body) {

        // Application-level demo limit. Production must enforce body size
        // limits at server/proxy, rate-limit, and validate JSON schema.
        if (body == null || body.length() > 12_000) {
            return ResponseEntity.status(
                HttpStatus.PAYLOAD_TOO_LARGE).build();
        }

        // DO NOT log body; it may contain document-uri,
        // blocked-uri, source-file, and untrusted input.
        reportsReceived.incrementAndGet();
        return ResponseEntity.noContent().build();
    }

    @GetMapping("/lab/report-stats")
    @ResponseBody
    ResponseEntity<Map<String, Integer>> reportStats() {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "reportsReceived", reportsReceived.get()));
    }
}
```

**Important:** `reportsReceived` counts only HTTP requests arriving at the endpoint. It is **not** the exact violation count, because a single Reporting API request can batch **multiple reports**, browsers dedupe/batch them, or offline/privacy/adblock settings drop them. `@RequestBody String` keeps the demo concise; a production collector must bound body size **before buffering**, validate schema/content type, cap cardinality, and scrub stored data under a retention policy.

In this lesson we **never** store `document-uri`, `blocked-uri`, URL queries, cookies, or stack traces. Any client can forge POSTs to an unauthenticated/CSRF-exempt report sink; **never drive authorization decisions or security incident actions solely from report telemetry without independent verification**.

### Why exempt only the report sink from CSRF?

Browsers dispatch CSP violation reports automatically without attaching an app's `_csrf` hidden field or CSRF header. Leaving the default CSRF matcher on `/lab/csp-reports` causes report requests to fail with `403`, dropping telemetry. Apply a **narrow exemption** strictly to the non-mutating collector endpoint—never infer that app POST routes can omit CSRF.

In production, protect report receivers against **spam and DoS** with rate and payload-size limits, never fetch or callback `blocked-uri`, and never implicitly trust client-supplied `document-uri` values.

## 9. Lab HTML: creating one allowed script and three violation cases

Create `src/main/resources/templates/csp-lab.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>CSP script lab</title>
</head>
<body>
  <h1>Enforce vs Report-Only — CSP script</h1>
  <p>Current path:
    <output id="route">Unknown</output>
  </p>

  <p>External same-origin:
    <output id="external-status">NOT run</output>
  </p>
  <p>Inline script:
    <output id="inline-status">NOT run</output>
  </p>
  <p>External cross-origin:
    <output id="foreign-status">NOT run</output>
  </p>
  <p>Inline onclick handler:
    <output id="handler-status">NOT run</output>
  </p>
  <p>Violation event:
    <output id="violation-status">Not received</output>
  </p>

  <button id="safe-click">Listener from same-origin JS</button>
  <button id="inline-click"
          onclick="document.querySelector('#handler-status').textContent='RAN'">
    Inline onclick
  </button>

  <!-- Same-origin observer runs BEFORE violation cases. -->
  <script src="/lab/assets/observer.js"></script>

  <!-- Inline script blocked by enforcing CSP. -->
  <script>
    document.querySelector("#inline-status").textContent = "RAN";
  </script>

  <!-- Valid external JS from the document's own origin. -->
  <script src="/lab/assets/allowed.js"></script>

  <!-- Classic script from another origin: blocked by enforce. -->
  <script src="http://127.0.0.1:8081/foreign.js"></script>
</body>
</html>
```

In the lab, every URL points to one of two HTTP servers you own. **Never load JS from unknown external sites**, never embed real analytics SDKs in test measurements, and never place personal account data on the page.

### Four details to watch

- The same-origin external script loads from `/lab/assets/allowed.js`, permitted by `script-src 'self'`.
- Inline `<script>...</script>` lacks a nonce/hash and is blocked under **enforce**.
- The inline attribute `onclick="..."` is blocked under enforce; test by **clicking the button**, not just inspecting HTML attributes.
- The foreign **classic script** on `127.0.0.1:8081` differs in origin from `localhost:8080`, so `script-src 'self'` blocks it. Under **report-only**, it can run without the foreign server sending ACAO due to how classic `<script src>` tags load.

**Do not swap "cross-origin" and "cross-site":** CSP `'self'` checks **origin**, not schemeful site. Nor should you confuse `script-src 'self'` with `frame-ancestors 'self'`: they govern entirely different actions.

## 10. Allowed JavaScript file: no inline handler needed

Create `src/main/resources/static/lab/assets/allowed.js`:

```javascript
"use strict";

document.querySelector("#route").textContent = location.pathname;
document.querySelector("#external-status").textContent = "RAN";

// addEventListener registered from valid JS,
// without needing onclick="" in HTML.
document.querySelector("#safe-click").addEventListener("click", () => {
  document.querySelector("#external-status").textContent =
    "CLICKED via valid listener";
});
```

Because the script tag sits at the end of `<body>` **after the UI elements**, `querySelector` finds them immediately. In layouts using `defer` or modules, check DOM readiness timing.

When opening **both** `/lab/enforce` and `/lab/report-only`, the same-origin external script must update:

```text
External same-origin: RAN
```

If not, do not immediately blame CSP blocking: inspect Network status, MIME type, URL/context path, caching, and Console JavaScript errors. This is your **positive control** proving CSP isn't misconfigured so tightly that all scripts fail.

## 11. Observer: capturing `securitypolicyviolation` early

Create `src/main/resources/static/lab/assets/observer.js`:

```javascript
"use strict";

const recentViolations = [];

document.addEventListener("securitypolicyviolation", event => {
  // Store bounded metadata only; never log blockedURI/documentURI
  // since they may contain sensitive URLs.
  const item = {
    directive: event.effectiveDirective,
    disposition: event.disposition,
    lineNumber: event.lineNumber
  };
  recentViolations.push(item);

  const output = document.querySelector("#violation-status");
  if (output) {
    output.textContent =
      `${recentViolations.length} event; ` +
      `directive=${item.directive}; disposition=${item.disposition}`;
  }
});
```

Because `observer.js` precedes the inline and foreign scripts in HTML, its listener registers **before subsequent scripts violate CSP**. Even so, `securitypolicyviolation` is not a **100% guaranteed** telemetry channel across all browsers or timings; a policy might block something before the observer loads.

**Key fields to distinguish:**

- `event.disposition` is typically `"enforce"` or `"report"` (report-only).
- `event.effectiveDirective` may be `script-src-elem` or `script-src-attr` depending on violation type and browser; never hard-code checking only `script-src`.
- `event.blockedURI` and `event.documentURI` can leak URLs. This lesson displays only **directive/disposition** and event count.

The observer itself is a **CSP-permitted script**; if you later restrict `script-src`, `script-src-elem`, SRI, or add a proxy CSP, the observer could be blocked too. Server reports and DevTools remain essential independent checks.

## 12. Cross-origin static server: completely harmless JavaScript file

Create a standalone folder on your lab machine:

```text
csp-foreign-script-lab/
  foreign-server.mjs
```

File `foreign-server.mjs`:

```javascript
import http from "node:http";

const foreignScript = `
  "use strict";
  document.querySelector("#foreign-status").textContent = "RAN";
  window.__foreignLabScriptRan = true;
`;

http.createServer((request, response) => {
  if (request.method === "GET" &&
      request.url === "/foreign.js") {
    response.writeHead(200, {
      "Content-Type": "text/javascript; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff"
    });
    response.end(foreignScript);
    return;
  }

  response.writeHead(404, {
    "Content-Type": "text/plain; charset=utf-8"
  });
  response.end("Not found");
}).listen(8081, "127.0.0.1", () => {
  process.stdout.write("Foreign JS lab at 127.0.0.1:8081\n");
});
```

Run in that folder:

```bash
node foreign-server.mjs
```

**`Access-Control-Allow-Origin` is intentionally omitted** on the foreign script response. With a **classic `<script src>`**, the browser can fetch and execute cross-origin scripts **without CORS response headers** whenever the document's CSP allows. With **module scripts**, `fetch`, `crossorigin`, or some SRI setups, CORS rules differ; never overgeneralize.

The server binds only IPv4 loopback `127.0.0.1`. If your system uses IPv6 or the port is busy, configure loopback accordingly; **never** bind to LAN/internet interfaces just for a lab. In this lab, both port 8080 and port 8081 belong strictly to the learner.

### Why omit ACAO on the foreign script?

Because the objective is **proving CSP blocks a classic script even when the file exists and serves HTTP 200**, while **report-only lets that script run**. Adding CORS does not fix a `script-src 'self'` violation and only muddies the concepts. If you later switch to `<script type="module">`, build a separate test checking CORS and MIME properly.

## 13. Experiment A: enforcing CSP runs self external, blocks inline and foreign

Start Spring Boot on port 8080 and the Node server on `127.0.0.1:8081`. Open a clean test browser context/profile and visit:

```text
http://localhost:8080/lab/enforce
```

Keep DevTools **Network → All** and **Console** open, enabling **Preserve log** and **Disable cache** as needed.

### Expected UI outcomes

| Element | Expected result |
| --- | --- |
| `#external-status` | **`RAN`** from `allowed.js` |
| `#inline-status` | Remains `NOT run` |
| `#foreign-status` | Remains `NOT run` |
| `#handler-status` after clicking | Remains `NOT run` |
| `#violation-status` | Usually displays an event with `disposition=enforce` after violations |
| `#safe-click` after clicking | External status changes to `CLICKED via valid listener` |

The document response must carry:

```http
Content-Security-Policy: default-src 'none'; script-src 'self'; connect-src 'self'; img-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; report-uri /lab/csp-reports
```

Whitespace or formatting may vary if infrastructure normalizes headers, yet verify all key directives and the **correct enforcing header name**.

### How Network and Console views differ

- GET `/lab/assets/observer.js`: **sent**, script runs, attaches listener.
- GET `/lab/assets/allowed.js`: **sent**, script runs, updates UI.
- Inline `<script>`: **no separate file URL to GET**, blocked at **execution**.
- Inline `onclick`: click occurs, yet **the handler is blocked from executing by CSP**.
- Foreign `<script src="http://127.0.0.1:8081/foreign.js">`: browser can block before fetching; the foreign server **may receive zero GETs**. If Network displays a `blocked:csp` entry, never mistake it for an HTTP status from the foreign server.
- Console logs notices like `Refused to execute inline script` or `Refused to load the script` citing the violated directive. Exact wording varies across browsers and versions.

**Accurate conclusion:** **permitted scripts and blocked scripts can coexist on the same document**. CSP is not a master switch disabling all JavaScript; it restricts sources and execution forms per policy.

### What if even the self-hosted external script is blocked?

Check HTTP `200`, MIME `text/javascript`, `X-Content-Type-Options`, path, any `script-src-elem` directive, SRI, and syntax errors. If a proxy adds a second policy stricter than `script-src 'self'`, even self-hosted scripts can be blocked. Never "quick-fix" with `'unsafe-inline'` before finding the root cause.

## 14. Experiment B: report-only logs violations without blocking

In a **fresh browser context** or isolated tab unaffected by earlier state, visit:

```text
http://localhost:8080/lab/report-only
```

The **document** response must contain:

```http
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self'; connect-src 'self'; img-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; report-uri /lab/csp-reports
```

and **no** enforcing `Content-Security-Policy` applying equivalent script restrictions.

### Expected outcomes

| Item | Under enforce | Under report-only |
| --- | --- | --- |
| Same-origin JS | Runs | Runs |
| Inline `<script>` | Blocked | **Runs** |
| Inline `onclick` after click | Blocked | **Runs** |
| Foreign classic script | Blocked | **Runs** if loaded cleanly |
| `securitypolicyviolation` | `disposition=enforce` | Usually `disposition=report` |
| Server report | May be sent | May be sent |

Under report-only, `Inline script` and `External cross-origin` in the UI change to `RAN`. Clicking **Inline onclick** also updates `handler-status`. Console still prints warnings for the **report-only policy**; seeing a warning **does not mean the script was blocked**.

**Note:** if the browser cannot load `foreign.js` because the server is down, MIME is wrong, TLS/network fails, or another enforcing policy exists, the script still won't run. Report-only means only that **the report-only policy did not block it**; all other loading and execution rules still apply.

### Never treat report-only as permissive protection

When rolling out CSP in production, run report-only temporarily to discover legitimate scripts flagged by the candidate policy, then switch to enforce with tested allow-lists/nonces/hashes. **Never** build security assumptions on report-only "letting scripts run", because report-only provides **zero execution protection**.

## 15. Experiment C: inline event handlers vs. `addEventListener`

Two handler styles look similar in UI behavior yet behave very differently under CSP:

```html
<!-- Inline attribute: violates CSP script-src 'self'. -->
<button onclick="doAction()">Inline onclick</button>

<!-- No inline JS; listener attached from an allowed script. -->
<button id="safe-action">External listener</button>
<script src="/lab/assets/actions.js"></script>
```

Inside `/lab/assets/actions.js`:

```javascript
document.querySelector("#safe-action").addEventListener(
  "click", () => {
    console.log("Ran from CSP-permitted external script");
  }
);
```

When `script-src 'self'` is enforced without loosening inline attributes, **the listener attached by the permitted external script runs**, while the inline attribute is rejected. This is the primary reason to **eliminate inline handlers** across a codebase rather than adding `'unsafe-inline'`.

### `javascript:` URLs and `eval`

Patterns such as:

```html
<a href="javascript:doAction()">Link using javascript: URL</a>
```

or:

```javascript
eval("doAction()");
```

are likewise restricted by CSP; never build UIs or templating around them under a strict script policy. Replace them with normal routes/links, `addEventListener`, ES modules, and parsers that never evaluate code strings.

### `script-src-attr` can differ from `script-src-elem`

If you configure:

```http
Content-Security-Policy: script-src 'self'; script-src-attr 'none'; script-src-elem 'self'
```

the browser applies separate policies to **inline attributes** vs. **script elements**. Testing only `<script src>` does not prove `onclick` was blocked. Likewise, widening `script-src-elem` beyond `script-src` gives script elements different behavior from inline evaluation APIs. Test every execution surface in your app.

## 16. Experiment D: observing browser violation reports

When the policy specifies:

```http
Content-Security-Policy: script-src 'self'; report-uri /lab/csp-reports
```

the browser **may** send a POST to the report sink. A legacy payload typically looks like:

```json
{
  "csp-report": {
    "document-uri": "http://localhost:8080/lab/enforce",
    "effective-directive": "script-src-elem",
    "violated-directive": "script-src-elem",
    "blocked-uri": "inline",
    "disposition": "enforce",
    "status-code": 200
  }
}
```

This is a **structural example**, not a guarantee that every field or value appears identically. Browsers may truncate or omit `blocked-uri`, source-file, line/column, samples, and URIs for privacy. `status-code` inside the report refers to the associated document/response—**not the status of the report POST itself**.

A legacy `report-uri` POST typically sends:

```http
POST /lab/csp-reports HTTP/1.1
Content-Type: application/csp-report

{"csp-report":{...}}
```

The lab endpoint replies `204 No Content`. In the browser, open DevTools → Network → All and filter `csp-reports` to see if requests fired. **Never export unsanitized HAR files**, because payloads can contain `document-uri`, `blocked-uri`, or source excerpts.

### Why can report counts be lower than violation counts?

- Browsers may batch, dedupe, rate-limit, or delay reports.
- Extensions or privacy settings may suppress reporting.
- Requests can drop on fast tab close, navigation, offline state, or reporting cache limits.
- Policies lacking a valid `report-uri`/`report-to` emit no network reports even when Console shows violations.
- Multiple reports can arrive in a single Reporting API request.
- Violations surfaced to JS via `securitypolicyviolation` do **not guarantee** a network report succeeded.

Therefore **never make exact HTTP report counts a required assertion in browser CI**. Verify allowed/blocked scripts via the DOM and policy headers; treat network reporting as **supplementary, best-effort telemetry**.

### Safe check step

Open another same-origin page:

```text
http://localhost:8080/lab/report-stats
```

When reports were delivered, you may see:

```json
{"reportsReceived":3}
```

The number above is **illustrative**—it can differ or be `0` depending on browser. Never conclude "CSP isn't working" merely because the counter stayed at zero. Check the response CSP, Console violations, and DOM execution first.

## 17. `report-uri` vs. Reporting API `report-to`: different formats

Modern setups can use two ways to declare report destinations:

**Legacy syntax — CSP `report-uri`:**

```http
Content-Security-Policy: script-src 'self'; report-uri /lab/csp-reports
```

The browser sends a JSON object wrapped in `{"csp-report": {...}}` with MIME type `application/csp-report`.

**Reporting API — `Reporting-Endpoints` + CSP `report-to`:**

```http
Reporting-Endpoints: csp-endpoint="/lab/csp-reports"
Content-Security-Policy: script-src 'self'; report-to csp-endpoint; report-uri /lab/csp-reports
```

Browsers supporting Reporting API can send a **JSON array of reports** with MIME type `application/reports+json` and fields like `type`, `url`, and `body`. Illustrative payload:

```json
[
  {
    "type": "csp-violation",
    "url": "http://localhost:8080/lab/enforce",
    "body": {
      "effectiveDirective": "script-src-elem",
      "blockedURL": "inline",
      "disposition": "enforce"
    }
  }
]
```

This is a structural illustration, **not the sole JSON schema** across every browser/version. Support for `report-to`, `Reporting-Endpoints`, endpoint security rules, and precedence over `report-uri` varies by browser; clients supporting `report-to` often **ignore `report-uri` when both appear**. Never assume both formats fire on every violation.

### Why does the lab prefer `report-uri`?

Because this lesson focuses on **CSP script execution** and enforce vs. report-only behavior. Same-origin `report-uri` POSTs are easy to observe across environments; once comfortable, expand to `Reporting-Endpoints` and build a collector supporting **both legacy and Reporting API formats**.

### Collectors must treat reports as untrusted data

An incoming report request can contain:

- `document-uri`: URL where the violation occurred, possibly containing sensitive query parameters.
- `blocked-uri`/`blockedURL`: URL of the rejected resource, possibly truncated or omitted.
- `source-file`, `line-number`, `column-number`, `sample`: location metadata, occasionally carrying code snippets.
- `effective-directive`, `original-policy`, `disposition`: policy metadata.

Because the endpoint lacks user authentication/CSRF, **external clients can forge payloads**; never treat report counts as absolute proof of attack, never automatically fetch `blocked-uri`, never retain raw payloads indefinitely, and never forward report data to third-party analytics without a privacy review.

## 18. CSP nonces: allowing deliberate inline scripts while blocking the rest

In server-side rendered apps, legitimate inline scripts (e.g. bootstrap configuration) are sometimes necessary. Rather than enabling `'unsafe-inline'`, CSP can issue a per-response **nonce**:

```http
Content-Security-Policy: script-src 'nonce-BASE64_RANDOM_VALUE'
```

Matching HTML:

```html
<script nonce="BASE64_RANDOM_VALUE">
  document.querySelector("#status").textContent = "RAN";
</script>

<!-- Missing nonce: blocked by CSP script policy. -->
<script>
  document.querySelector("#status").textContent = "Should NOT run";
</script>
```

**A nonce must be unpredictable, have high entropy (typically at least 128 bits), and be regenerated on every single response.** It must match between the CSP header and the permitted script's `nonce` attribute. Never hard-code a static nonce in source control, never reuse one nonce across the app, and never derive it from untrusted client input.

### Standalone lab integration: adding a dedicated nonce chain

Because the main lab enforces `script-src 'self'` on `/lab/**`, a nonce endpoint must not emit **an extra CSP nonce alongside the old strict CSP**; with two enforcing policies, both are enforced and inline scripts remain blocked. Add a **higher-priority** chain to `CspLabSecurity` from Section 7:

```java
@Bean
@org.springframework.core.annotation.Order(0)
SecurityFilterChain nonceLab(HttpSecurity http) throws Exception {
    // Match strictly this route; controller sets the dynamic CSP.
    return http
        .securityMatcher("/lab/nonce")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().permitAll())
        .build();
}
```

This chain matches only `/lab/nonce`, bypassing the `/lab/**` chain's `script-src 'self'`. **All other default security headers remain active**, and CSRF is untouched. We emit the nonce CSP **directly in the controller response** because only the response generator knows the newly created nonce.

Create `NonceCspController.java`:

```java
import java.security.SecureRandom;
import java.util.Base64;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class NonceCspController {

    private final SecureRandom random = new SecureRandom();

    @GetMapping("/lab/nonce")
    ResponseEntity<String> noncePage() {
        // Fresh 128 random bits for EVERY response.
        byte[] bytes = new byte[16];
        random.nextBytes(bytes);
        String nonce = Base64.getEncoder().encodeToString(bytes);

        String policy = "default-src 'none'; " +
            "script-src 'nonce-" + nonce + "'; " +
            "object-src 'none'; base-uri 'none'; " +
            "frame-ancestors 'none'";

        String html = """
            <!doctype html>
            <html lang="en">
            <head><meta charset="utf-8"><title>Nonce lab</title></head>
            <body>
              <p id="status">NOT run</p>
              <script nonce="%s">
                document.querySelector("#status").textContent =
                  "NONCE OK";
              </script>
              <script>
                document.querySelector("#status").textContent =
                  "SCRIPT WITHOUT NONCE";
              </script>
            </body>
            </html>
            """.formatted(nonce);

        return ResponseEntity.ok()
            .contentType(MediaType.TEXT_HTML)
            .cacheControl(CacheControl.noStore())
            .header("Content-Security-Policy", policy)
            .body(html);
    }
}
```

**Result:** opening `http://localhost:8080/lab/nonce` changes status to **`NONCE OK`**, while the second (nonceless) inline script is blocked—without needing `'unsafe-inline'`.

### Risks when implementing nonces

- The nonce must be **fresh on every response**, while the header and HTML of **that response** match.
- Template caches or CDNs must never serve cached HTML carrying a stale nonce mismatched against the CSP header; use `no-store` or synchronized caching.
- With multiple enforcing CSP headers, scripts must pass **all** of them; a matching nonce on only one policy is insufficient.
- Never place a nonce on untrusted HTML or allow attackers to inject `nonce` attributes.
- Never log nonces/tokens/session IDs alongside report payloads. A nonce is a per-response capability, not an auth cookie.
- Browsers may hide `nonce` attributes from standard DOM script inspection in some contexts; never rely on reading `nonce` attributes from JS as a security check.

**Never equate a CSP nonce with a CSRF token.** A nonce authorizes **a specific script to run in a document**, whereas a CSRF token proves an unsafe HTTP request carries context-bound data issued by the app. They serve distinct functions and never replace one another.

## 19. CSP hashes: suited for truly static inline scripts

When inline script content never varies per request, CSP can allow it via the **hash of that exact script body**:

```html
<p id="hash-status">NOT run</p>
<script>document.querySelector("#hash-status").textContent = "HASH OK";</script>
```

Given the content **inside** `<script>...</script>`:

```javascript
document.querySelector("#hash-status").textContent = "HASH OK";
```

compute SHA-256 over the **exact UTF-8 bytes of the inline content, excluding `<script>` tags**, then Base64-encode it. For example, in Node.js:

```javascript
import { createHash } from "node:crypto";

const exactScript =
  'document.querySelector("#hash-status").textContent = "HASH OK";';

const value = createHash("sha256")
  .update(exactScript, "utf8")
  .digest("base64");

console.log(`script-src 'sha256-${value}'`);
```

Put the computed value in the header:

```http
Content-Security-Policy: script-src 'sha256-<BASE64_HASH_FROM_EXACT_CONTENT>'
```

`<BASE64_HASH_FROM_EXACT_CONTENT>` is a **placeholder**, not a valid hash to copy literally. Hashes are **sensitive to spaces, newlines, indentation, CRLF vs. LF, casing, and template-engine rendering**. To avoid mismatches, compute hashes from the **final rendered HTML script bytes received by the browser**, not unbuilt TypeScript or Java source.

### When should you pick hashes over nonces?

Hashes fit small, **immutable** bootstrap snippets or static bundles. Nonces fit SSR pages whose inline data changes per request, provided nonce delivery stays synchronized. For most modern apps, the easiest strategy to maintain remains **moving JavaScript into external modules/bundles** under strict CSP.

### Hashing inline handlers is a different matter

`onclick="..."` and `javascript:` URLs are not automatically allowed by standard script hashes. CSP defines `'unsafe-hashes'` subject to conditions and browser support, yet it should not be your first choice for keeping legacy inline attributes. Prefer **removing inline handlers** in favor of `addEventListener`.

## 20. `strict-dynamic`: trusting scripts loaded by a nonce/hash bootstrap

Under CSP3, you may see:

```http
Content-Security-Policy: script-src 'nonce-<PER_RESPONSE_NONCE>' 'strict-dynamic' 'self' https:
```

When a CSP3 browser sees a valid nonce/hash, `'strict-dynamic'` propagates trust from the permitted bootstrap script to scripts it **dynamically loads using a trusted loader pattern**; host allow-lists such as `'self'`/`https:` are **ignored in that CSP3 check** while remaining as fallbacks for older browsers.

**Danger if misunderstood:** `'strict-dynamic'` does not guarantee dynamically loaded scripts are safe. If a trusted bootstrap reads a script URL from attacker-controlled input and appends `<script src=...>`, it becomes a gadget loading untrusted code. Audit bootstrap loaders and manage dependencies/supply chain rather than trusting the header alone.

### Nonce, hash, and `strict-dynamic` are not "turn on everything at once"

Choose policies matching your real frontend architecture:

- **Same-origin external scripts:** start with `script-src 'self'` and eliminate inline handlers.
- **SSR inline bootstrap:** issue random per-response nonces or hashes for fixed snippets.
- **Audited dynamic loader:** consider `'strict-dynamic'` with clear understanding of trust propagation and fallbacks.
- **Third-party CDNs:** allow-list only justified origins, consider SRI, pin versions, and roll out with report-only first.

Avoid opening `'unsafe-inline'`, wildcard `*`, `data:`, or `'unsafe-eval'` just to silence a library warning. Each one weakens CSP's protection—especially around injection sinks.

## 21. `unsafe-inline`, `unsafe-eval`, and conditional loosening

A tempting shortcut is changing:

```http
Content-Security-Policy: script-src 'self'
```

into:

```http
Content-Security-Policy: script-src 'self' 'unsafe-inline' 'unsafe-eval'
```

That **defeats CSP's primary goal** by permitting dangerous JavaScript execution paths: inline code at injection points and string execution via eval-like APIs. Note that when nonces or hashes are present, how browsers interpret `'unsafe-inline'` depends on CSP level and source expressions—never treat it as a harmless catch-all flag.

**Remediation steps in priority order:**

1. Convert inline event handlers (`onclick=...`) to `addEventListener` inside trusted JS files.
2. Move substantial inline logic into versioned external JavaScript files.
3. For unavoidable inline bootstraps: use **per-response nonces** or hashes for immutable snippets.
4. Remove `eval`, `new Function`, `setTimeout("code string")`, and string-evaluating templates.
5. Audit third-party libraries and choose CSP-compatible dependencies instead of loosening `script-src` globally.
6. Run report-only to catch missed legitimate paths, then enforce and verify in browsers.

Never derive nonces from a static secret or the session ID to "simplify" generation. Nonces must be fresh cryptographic random values per response, not session tokens.

## 22. CSP is not CORS, SRI, MIME checking, or sandboxing

| Mechanism | Symptom | What it controls |
| --- | --- | --- |
| **CSP `script-src`** | `Refused to load/execute ... because ... CSP` | Which script sources and execution forms may load/run |
| **CORS** | `Access-Control-Allow-Origin`, preflights, read errors | Cross-origin permissions for Fetch APIs and module scripts |
| **Subresource Integrity (SRI)** | `integrity="sha384-..."` mismatch | Whether fetched resource bytes match the expected hash |
| **MIME + `nosniff`** | Script response has wrong `Content-Type` | Browser refuses to execute non-JS MIME types |
| **Iframe `sandbox`** | Frame cannot run scripts without `allow-scripts` | Capabilities granted inside an iframe |
| **CSP `connect-src`** | `fetch`/WebSocket to an origin blocked | Network connections from scripts, **not** `<script src>` generally |
| **CSP `worker-src`** | Worker/Service Worker registration denied | Worker script sources, with CSP fallbacks |
| **Mixed content / TLS / HSTS** | HTTPS page calls HTTP, scheme redirects/upgrades | Transport security and actual request URLs |
| **HTTP firewall/CSRF/auth** | HTTP 400/401/403 from backend API | Server-side request filtering |

### Classic scripts vs. module scripts

A classic tag:

```html
<script src="http://127.0.0.1:8081/foreign.js"></script>
```

can load cross-origin under **report-only** even without ACAO. By contrast:

```html
<script type="module"
        src="http://127.0.0.1:8081/module.js"></script>
```

requires valid CORS headers to load cross-origin alongside proper MIME and CSP. If a module fails to run, check whether it was a **CSP violation** or a **CORS/network/MIME error**—never blindly add the origin to `script-src` and assume it's fixed.

### SRI verifies bytes; it does not grant CSP permission

```html
<script src="/lab/assets/allowed.js"
        integrity="sha384-<VALID_HASH>"
        crossorigin="anonymous"></script>
```

This is a **placeholder** example. `integrity` does not let a script bypass `script-src`, nor does a CSP allow-list excuse a wrong SRI hash. Cross-origin resources using SRI also require CORS so the browser can verify bytes. Never put dummy hashes in production code.

### CSP `connect-src` can also block custom JS reporting calls

If an app sends custom telemetry via `fetch("/api/log")`, that request obeys `connect-src`. **Browser CSP violation reports** via `report-uri`/Reporting API follow their own browser delivery rules rather than JS `fetch()`. In the lab, `connect-src 'self'` lets observer scripts read `/lab/report-stats` if needed without opening external origins.

## 23. Scripts from CDNs, analytics, or extensions: avoid overly broad allow-lists

Production apps often load Google Tag Manager, analytics, consent managers, chat widgets, or CDN bundles. Enabling CSP typically surfaces reports from these sources.

**Classify before changing policy:**

- Was the script intentionally loaded by the app, with an owner and security review?
- Was it injected by a transitive dependency or a user's browser extension?
- Is it an inline framework bootstrap or a sign of injection?
- Can the CDN script change without version pinning or SRI?
- Does the allow-listed origin host **multiple tenants** or untrusted uploads?
- If using `'strict-dynamic'`, does the nonce/hash-trusted bootstrap constrain dynamic script URLs?

Never add an unfamiliar domain to `script-src` just because it showed up in a CSP report. Reports can reflect unintended scripts, extensions, browser quirks, or forged POSTs.

### Why host-based allow-lists alone can fall short

A trusted CDN host may serve files from thousands of unrelated projects or user uploads. If an attacker can host or control a script path on an allow-listed host, CSP has a **trusted-origin bypass**. For high assurance, combine version pinning, SRI where applicable, nonces/hashes, audited `strict-dynamic`, and avoiding untrusted multi-tenant script origins.

## 24. CSP reports are not the sole source of truth

Violations appear across three main channels:

| Channel | Strengths | Limitations |
| --- | --- | --- |
| **DevTools Console** | Immediate error visibility, shows effective directive | Wording/format varies across browsers; not a central system log |
| **`securitypolicyviolation` event** | In-page script can capture early metadata | Observer script can itself be blocked; not guaranteed delivery |
| **`report-uri` / `report-to`** | Centralized server telemetry | Best-effort; can be delayed, dropped, forged, or carry sensitive data |

A sound CSP rollout **combines** all three channels with functional checks:

```text
Do legitimate scripts actually run?
Are disallowed scripts actually blocked?
Do critical UI flows still work?
Are enforce/report-only response headers right?
Are violations grouped by directive and source?
Is telemetry bounded and sanitized?
```

**Never declare a policy safe just because zero reports arrived.** Pages may not have been exercised along the failing path, browsers may block reporting, or the policy header may be misconfigured. Conversely, a spike in report counts doesn't prove an attack—it can reflect a newly deployed legitimate script missing from the policy.

## 25. Which CSP response applies across redirects, errors, and proxies?

Suppose a user visits `/lab/enforce` and the backend redirects:

```text
GET /lab/enforce
    -> 302 Location: /login
GET /login
    -> 200 OK + different CSP
```

The **final document** `/login` carries its own CSP and may allow or block scripts differently from `/lab/enforce`. When debugging, enable Preserve log and inspect the **final Document response** the browser renders. CSP on a redirect response never guarantees the final document carries the policy you expected.

Behind gateways or CDNs, the browser may receive:

```http
Content-Security-Policy: script-src 'self'
Content-Security-Policy: script-src 'none'
```

Multiple enforced CSP policies apply **simultaneously**; scripts must satisfy **every active policy**. Here `script-src 'none'` blocks even self-hosted scripts. Adding a second "broader allow-list" header **never relaxes** a stricter enforcing header.

### CSP-emitting layers to check

- Spring Security `SecurityFilterChain` and headers configuration.
- Custom `Filter`/`OncePerRequestFilter` or response wrappers.
- Spring MVC/WebFlux controllers setting CSP directly.
- Nginx, Apache, API gateways, ingress, CDNs, and reverse proxies.
- Error dispatches, fallback pages, login redirects, and caching layers.

**Never edit every layer at once.** Inspect the final response in Network, identify where each header originated, and establish a single clear ownership model for CSP. With nonces, caches and proxies must keep header and HTML synchronized on **the exact same response**.

## 26. Diagnosing HTTP 200 when scripts still do not run

| Symptom | Likely cause group | How to verify |
| --- | --- | --- |
| `allowed.js` GET `200`, yet `external-status` unchanged | JS error, MIME, SRI, extra CSP | Console, Response Headers, resource body |
| Inline doesn't run, Console shows CSP violation | Enforcing `script-src`, missing nonce/hash | Document CSP, script element |
| Inline **runs**, yet Console warns | Report-only mode | `Content-Security-Policy-Report-Only` header |
| Foreign classic JS shows no GET | CSP blocked source pre-network | Document `script-src`, Console |
| Foreign JS GET `200`, yet doesn't run | MIME/SRI/JS error/extra CSP | `Content-Type`, `nosniff`, `integrity`, Console |
| Cross-origin module script doesn't run | CORS/MIME/CSP | `Access-Control-Allow-Origin`, module network entry |
| `onclick` fails, external listener works | Inline event handler blocked by CSP | `script-src-attr`, click behavior |
| `eval` throws, external file works | Missing `'unsafe-eval'` | Eval-like API / Console |
| `securitypolicyviolation` missing | Observer failed to load or registered too late | Network `observer.js`, Console |
| Report stats stay `0` | Browser dropped/blocked report, endpoint bug | Network POST/`report-uri`/`report-to`, CSRF exemption |
| Report endpoint returns `403` | Route missed CSRF exemption, auth, or firewall | Filter chain/matcher, method, error source |
| CSP report arrived, yet UI didn't change | Enforce **successfully** blocked script | DOM + Console + network |
| Works locally, fails in production | Proxy injected CSP, origin change, CDN, caching | Final headers and redirect chain |
| HTTP localhost works, HTTPS fails | Mixed content, `Secure`, CSP scheme/source | Final request URL, HSTS/TLS |
| Script blocked inside iframe | Sandbox or in-frame CSP | Iframe `sandbox`, child document CSP |

### A reproducible investigation workflow

1. Identify the **document URL** and origin (scheme + hostname + port).
2. Inspect the **document's Response Headers**: enforce CSP, report-only CSP, multiple policies.
3. Classify the script as **external classic, module, inline block, inline attribute, eval, or dynamic loader**.
4. Check the effective directive and allow-list/nonce/hash/`strict-dynamic`.
5. Locate any actual script GET; check status, MIME, SRI, and browser errors.
6. Verify DOM markers or real feature execution rather than relying on Network `200`.
7. Use Console + `securitypolicyviolation` + report sink as corroborating evidence without asserting exact report counts.
8. Rule out redirects, proxies, caches, iframe sandboxes, and browser extensions before changing policy.
9. In production, analyze risk, roll out via report-only/allow-lists, and enforce carefully.

**Fix script sources and code first rather than loosening CSP globally to silence warnings.** Overly permissive policies erase warnings at the cost of weakening XSS defenses.

## 27. MockMvc: verifying enforce/report-only headers per route

MockMvc accurately verifies **response headers emitted by Spring Security** and the report collector endpoint; it **does not execute browser CSP checks on scripts**. Assume the configuration and templates from Sections 7–11 exist.

Create `CspHeadersMvcTest.java`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class CspHeadersMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void enforcePageUsesEnforcedCspHeader() throws Exception {
        mvc.perform(get("/lab/enforce"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("script-src 'self'")))
            .andExpect(header().string(
                "Content-Security-Policy",
                containsString("report-uri /lab/csp-reports")))
            .andExpect(header().doesNotExist(
                "Content-Security-Policy-Report-Only"))
            .andExpect(content().string(
                containsString("External same-origin")));
    }

    @Test
    void reportOnlyPageHasReportOnlyButNoEnforcePolicy()
            throws Exception {
        mvc.perform(get("/lab/report-only"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Content-Security-Policy-Report-Only",
                containsString("script-src 'self'")))
            .andExpect(header().doesNotExist(
                "Content-Security-Policy"))
            .andExpect(content().string(
                containsString("Inline script")));
    }

    @Test
    void sameOriginScriptIsAvailableAsJavaScript()
            throws Exception {
        mvc.perform(get("/lab/assets/allowed.js"))
            .andExpect(status().isOk())
            .andExpect(content().string(
                containsString("addEventListener")));
    }

    @Test
    void reportingEndpointAcceptsBrowserPayloadWithoutCsrf()
            throws Exception {
        // Dummy payload to test the route, not a live browser report.
        String sample = """
            {"csp-report":{
                "effective-directive":"script-src-elem",
                "blocked-uri":"inline",
                "disposition":"enforce"
            }}
            """;

        mvc.perform(post("/lab/csp-reports")
                .contentType("application/csp-report")
                .content(sample))
            .andExpect(status().isNoContent());

        mvc.perform(get("/lab/report-stats"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.reportsReceived").isNumber());
    }
}
```

These are **server-side tests**—they do not prove a browser executed or blocked any script. To verify real UI/script execution, run browser tests like Playwright in Section 28. Also remember that if a production proxy appends an enforcing CSP downstream of Spring Boot, MockMvc **cannot see** that final browser header.

### Do not mistake report endpoint tests for "browser auto-reporting" tests

`mvc.perform(post(...))` directly sends a synthetic payload to the controller. It proves only the **CSRF exemption and `204` POST route**. It does not prove `securitypolicyviolation` fired, the browser dispatched a report, or what exact JSON a real browser sends. For live reporting, inspect DevTools/Network and remember delivery is best-effort.

### Optional test for the nonce endpoint

If you added the `@Order(0)` nonce chain and `NonceCspController`, verify each GET issues a fresh nonce synchronized with the HTML:

```java
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.springframework.test.web.servlet.MvcResult;

@Test
void nonceChangesBetweenResponsesAndMatchesHtml()
        throws Exception {
    MvcResult first = mvc.perform(get("/lab/nonce"))
        .andExpect(status().isOk())
        .andReturn();
    MvcResult second = mvc.perform(get("/lab/nonce"))
        .andExpect(status().isOk())
        .andReturn();

    Pattern nonceInHeader =
        Pattern.compile("'nonce-([^']+)'");

    String firstPolicy = first.getResponse()
        .getHeader("Content-Security-Policy");
    String secondPolicy = second.getResponse()
        .getHeader("Content-Security-Policy");

    Matcher m1 = nonceInHeader.matcher(firstPolicy);
    Matcher m2 = nonceInHeader.matcher(secondPolicy);
    org.junit.jupiter.api.Assertions.assertTrue(m1.find());
    org.junit.jupiter.api.Assertions.assertTrue(m2.find());

    String n1 = m1.group(1);
    String n2 = m2.group(1);
    org.junit.jupiter.api.Assertions.assertNotEquals(n1, n2);
    org.junit.jupiter.api.Assertions.assertTrue(
        first.getResponse().getContentAsString()
            .contains("nonce=\"" + n1 + "\""));
}
```

Place this test method **inside a Spring Boot/MockMvc test class with matching imports**, not as a standalone Java file. `n1 != n2` confirms per-response random nonce generation in the lab.

## 28. Playwright: real browser verification of script execution and blocking

Set up tooling in a **separate test project** with Node.js:

```bash
npm install --save-dev @playwright/test
npx playwright install chromium
```

With Spring Boot running on port 8080 and the Node foreign server on port 8081, create `tests/csp-script.spec.ts`:

```typescript
import { test, expect } from "@playwright/test";

const API = "http://localhost:8080";

test("enforce: self script runs, inline and foreign are blocked",
  async ({ page }) => {
    await page.goto(`${API}/lab/enforce`);

    // Same-origin script is allowed.
    await expect(page.locator("#external-status"))
      .toHaveText("RAN");

    // Inline script without nonce/hash and foreign classic script
    // are both blocked by enforcing policy.
    await expect(page.locator("#inline-status"))
      .toHaveText("NOT run");
    await expect(page.locator("#foreign-status"))
      .toHaveText("NOT run");

    // Inline event handler blocked; external listener works.
    await page.locator("#inline-click").click();
    await expect(page.locator("#handler-status"))
      .toHaveText("NOT run");

    await page.locator("#safe-click").click();
    await expect(page.locator("#external-status"))
      .toHaveText("CLICKED via valid listener");

    const header = await page.evaluate(() => {
      // Page JS has no API to read the full response headers
      // of the current document. Return path to avoid confusion.
      return location.pathname;
    });
    expect(header).toBe("/lab/enforce");
  }
);

test("report-only: scripts still run despite violations",
  async ({ page }) => {
    await page.goto(`${API}/lab/report-only`);

    await expect(page.locator("#external-status"))
      .toHaveText("RAN");
    await expect(page.locator("#inline-status"))
      .toHaveText("RAN");

    // Foreign classic script on local Node server, valid JS MIME.
    await expect(page.locator("#foreign-status"))
      .toHaveText("RAN");

    await page.locator("#inline-click").click();
    await expect(page.locator("#handler-status"))
      .toHaveText("RAN");
  }
);

test("CSP nonce allows a specific inline script",
  async ({ page }) => {
    // Requires the /lab/nonce route added in Section 18.
    await page.goto(`${API}/lab/nonce`);
    await expect(page.locator("#status"))
      .toHaveText("NONCE OK");
  }
);
```

**Split out the nonce test if `/lab/nonce` hasn't been added yet**; it is an optional extension rather than a prerequisite for the enforce and report-only tests.

### Why are DOM markers better than report counts?

The enforce test proves allowed scripts **ran** and forbidden scripts **did not run** via DOM state. The report-only test proves scripts ran even while the policy flagged violations. That is the core requirement. CSP reports are **best-effort**, subject to privacy/network drops, and should not require exact count assertions.

### Do not rely on `page.on("pageerror")` to catch CSP violations

Scripts blocked by CSP do not necessarily throw uncaught in-page JavaScript exceptions like `ReferenceError` or `TypeError`. Browsers normally log CSP notices to **Console** and dispatch `securitypolicyviolation` events. `page.on("pageerror")` catches uncaught JS errors, **not** response CSP enforcement.

## 29. Playwright: inspecting Console, response headers, and violation events

Add a test/check recording **non-sensitive metadata**:

```typescript
test("records CSP header and violation disposition",
  async ({ page }) => {
    const consoleKinds: string[] = [];

    page.on("console", message => {
      const text = message.text();
      // Classify only; never log full URLs or source snippets.
      if (text.includes("Content Security Policy") ||
          text.includes("Content-Security-Policy")) {
        consoleKinds.push(message.type());
      }
    });

    const response = await page.goto(`${API}/lab/enforce`);
    expect(response?.status()).toBe(200);

    const headers = response!.headers();
    expect(headers["content-security-policy"])
      .toContain("script-src 'self'");
    expect(headers["content-security-policy-report-only"])
      .toBeUndefined();

    // Observer loaded before violating inline script.
    await expect(page.locator("#violation-status"))
      .toContainText("disposition=enforce");

    // Console text format varies across browsers.
    // On supporting engines, consoleKinds serves as extra
    // telemetry—DO NOT assert exact counts.
    expect(consoleKinds).toBeDefined();
  }
);
```

`response.headers()` is read by Playwright automation at the tool layer, **not via an in-document `fetch` API**. Normal web pages cannot inspect the raw response headers of the **current document navigation** via `location`. The test highlights those two privilege levels clearly.

### Capturing `securitypolicyviolation` before navigation

To collect page-level events early, Playwright can install an init script **before navigation**:

```typescript
await page.addInitScript(() => {
  (window as any).__cspEvents = [];

  document.addEventListener("securitypolicyviolation", event => {
    (window as any).__cspEvents.push({
      directive: event.effectiveDirective,
      disposition: event.disposition
    });
  });
});

await page.goto(`${API}/lab/enforce`);

const events = await page.evaluate(() =>
  (window as any).__cspEvents as Array<{
    directive: string;
    disposition: string;
  }>
);

console.log(events.map(event => event.disposition));
```

This is a **Playwright test snippet**, not TypeScript loaded via an app `<script src>`. Event capture can also vary by browser; if empty, check policy, DOM, and Console before drawing conclusions.

### Avoiding flaky reporting tests

Do not write:

```typescript
// AVOID in CI:
// expect(reportCountAfter).toBe(reportCountBefore + 3);
```

Browsers may send fewer/more reports or batch violations. Test the receiver directly with MockMvc **and** inspect a live POST in DevTools during manual checks, without making report delivery timing a brittle functional gate.

## 30. Workflow for rolling out CSP to an existing production app

On a large legacy app full of inline scripts, flipping straight to enforcing `script-src 'self'` will break the frontend. A safer rollout is **measure, classify, refactor, verify, then enforce**:

```mermaid
flowchart TD
    A["Inventory current scripts/CSP"] --> B["Deploy narrow report-only policy"]
    B --> C["Collect bounded, sanitized violation telemetry"]
    C --> D{"Violations from legitimate scripts or anomalies?"}
    D -- "Legitimate" --> E["Refactor to external JS/nonce/hash, tune policy deliberately"]
    D -- "Anomalous" --> F["Investigate XSS/supply chain/extensions"]
    E --> G["Test critical flows across browsers"]
    F --> G
    G --> H["Enforce on subset of traffic/routes"]
    H --> I["Monitor functional errors and violations"]
    I --> J["Expand enforcement, keep regression tests"]
```

### Step 1 — Inventory execution sources

Catalog scripts across HTML templates, frontend bundles, inline event handlers, third-party scripts, SSO/checkout widgets, modules, dynamic loaders, and eval-like template engines. **Never** search solely for literal `<script>` strings in source; code can be generated by builds, SSR, libraries, or runtime loaders.

### Step 2 — Use report-only for measurement

Deploy `Content-Security-Policy-Report-Only` with your target `script-src`, sending reports to a rate-limited, sampled, sanitized receiver with bounded retention. Because some violations never report back, combine telemetry with **functional RUM**, Console checks, and end-to-end tests.

### Step 3 — Classify and refactor the app

Group reports by directive, route, script category, and reviewed source. Convert inline event handlers to `addEventListener`, move dynamic inline snippets to nonces/hashes, and eliminate or audit eval-like APIs. **Never** add domain wildcards or `'unsafe-inline'` just to clear unexplained warnings.

### Step 4 — Test thoroughly before enforcing

Cover login/logout, CSRF forms, SPA navigation, checkout, iframes, error pages, and live JS flows. Confirm CSP does not block CSRF token bootstrapping or legitimate request scripts. **CSP never handles CSRF for your app**; test frontend and backend together.

### Step 5 — Enforce per route or traffic slice

Start with low-dependency pages, verify browser support and final CSP headers behind reverse proxies, and alert on functional regressions—without rolling back solely over noisy report counts; weigh real user error rates alongside security reviews.

### Step 6 — Keep a regression suite

Any frontend or CDN release can introduce new inline scripts, loaders, or dependencies. Maintain **allowed + blocked + report-only** tests plus nonce/cache/proxy checks in CI. For a security policy, verifying **what is prevented from running** matters just as much as verifying **what runs**.

## 31. Relationship between CSP and CSRF, CORS, sessions, HSTS, and firewalls

| Defense layer | Primary problem | Why it does NOT replace script CSP |
| --- | --- | --- |
| **CSP `script-src`** | Which JavaScript may load and run in the document | Topic of this lesson; mitigates certain XSS paths |
| **Output encoding/sanitization** | Stops data from being parsed as HTML/script | CSP is defense in depth, never a substitute for safe output handling |
| **CSRF tokens** | Stops forged unsafe requests carrying ambient cookies | Does not control whether inline JavaScript runs |
| **CORS** | Whether cross-origin scripts may read API responses | Does not block classic script includes governed by CSP |
| **Cookie `SameSite`/`HttpOnly`** | Limits cross-site cookie sending / JS cookie reads | Does not prevent same-origin XSS scripts from acting as the user |
| **HTTPS/HSTS** | Protects transport / enforces HTTPS upgrades | Does not decide which inline scripts are trusted |
| **HTTP firewall** | Blocks malformed URLs/headers at the server | Does not control JS already loaded in the browser |
| **XFO/CSP `frame-ancestors`** | Prevents unauthorized framing / clickjacking | Does not govern external/inline scripts inside the document |
| **SRI** | Verifies exact bytes of a subresource | Does not govern allowed script origins/types via CSP |
| **Trusted Types** | Restricts dangerous DOM XSS sinks in supporting browsers | Complements CSP rather than replacing `script-src`/sanitization |

### XSS can undermine CSRF token protection

If an attacker runs JavaScript inside the **application's origin**, that script can interact with the DOM and CSRF tokens used by legitimate UI code to issue same-origin requests. Reducing XSS exposure is therefore vital even when CSRF protection is active. Still, **CSP cannot guarantee stopping every XSS**—eliminate injection sinks, protect sessions, and enforce server-side authorization.

### `HttpOnly` does not protect all data from malicious scripts

An `HttpOnly` session cookie cannot be read via `document.cookie`, yet same-origin scripts can still **issue authenticated requests carrying browser-attached cookies** or read any app data accessible to the user. Never treat "cannot steal the cookie" as sufficient XSS safety.

### CSP `frame-ancestors` and `script-src` have different scopes

This policy:

```http
Content-Security-Policy: frame-ancestors 'none'
```

blocks embedding, **not** inline scripts. Conversely:

```http
Content-Security-Policy: script-src 'self'
```

restricts scripts **without** governing who may iframe the page. When an app needs both, declare both explicitly and test navigations, embedded widgets, and error pages.

## 32. Spring Security Reactive/WebFlux: identical browser semantics, different APIs

**Browsers enforce CSP**, so `Content-Security-Policy`, `Content-Security-Policy-Report-Only`, `script-src`, nonces/hashes, reporting, and `securitypolicyviolation` behave **identically** whether the backend uses Spring MVC/Servlet or Spring WebFlux/Reactive.

| Servlet in lab | Reactive/WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `CsrfFilter` | `CsrfWebFilter` |
| `HttpServletRequest` | `ServerWebExchange` |
| `HttpSession` | `WebSession` |
| Servlet `Filter`/`OncePerRequestFilter` | Reactive `WebFilter` |
| `MockMvc` | `WebTestClient` |
| MVC `@Controller` | WebFlux handler or reactive controller |

Illustrative **enforcing** CSP config for WebFlux:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveCspSecurity {

    @Bean
    SecurityWebFilterChain cspWebFlux(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/lab/**").permitAll()
                .anyExchange().denyAll())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'none'; " +
                        "script-src 'self'; " +
                        "connect-src 'self'; " +
                        "object-src 'none'; " +
                        "base-uri 'none'; " +
                        "report-uri /lab/csp-reports")))
            .build();
    }
}
```

This is a **single enforcing chain example**, not a full WebFlux app: to separate report-only and the CSP report collector, add matching route chains, a **narrow CSRF exemption strictly for the report sink**, body size bounds, safe telemetry, and response tests. Never copy `HttpSecurity`, `MockMvc`, or `HttpServletRequest` directly into Reactive code.

### Reactive receivers must avoid unnecessary blocking

In WebFlux, the CSP report endpoint can consume `Mono`/`Flux` or JSON non-blockingly while keeping payload limits, rate limiting, and sanitization. Never log payloads with source URLs or make outbound requests to client-supplied URLs. When using `WebSession`, never require report callers to hold a session or CSRF token; report requests are **untrusted telemetry**.

### Use `WebTestClient` for headers, Playwright for execution

`WebTestClient` cleanly verifies enforce and report-only CSP headers on documents. It **does not enforce CSP** like a browser. Reuse the Playwright suite from Section 28 when switching from Servlet to WebFlux, updating HTML URLs/paths if needed.

## 33. CI/CD testing strategy

To prevent regressions, separate three test layers:

| Layer | Right tool | What it checks |
| --- | --- | --- |
| **Server contract** | MockMvc / WebTestClient | Route-level CSP headers, narrow CSRF exemption for report sink, synced nonces |
| **Browser behavior** | Playwright / DevTools | Self JS runs, inline/foreign blocked under enforce, report-only does not block |
| **Deployment integration** | Browser via real HTTPS/proxy | Final headers, cache/nonce alignment, CDNs, redirects, error pages, SSO/checkout |

A **minimal, non-misleading test suite** verifies:

1. GET enforce document carries `Content-Security-Policy` with `script-src 'self'`.
2. GET report-only document carries `Content-Security-Policy-Report-Only` and no equivalent enforcing script policy.
3. Enforcing browser loads `allowed.js` and blocks inline scripts, foreign scripts, and inline handlers.
4. Report-only browser runs those scripts when network/MIME permit.
5. Observer distinguishes `disposition` where supported (without treating dropped events as broken policy).
6. Report sink accepts test payload with `204` without disabling CSRF app-wide.
7. Nonce demo (if enabled) emits fresh nonces per response and runs nonced scripts.
8. Production/proxies do not inject a conflicting second CSP or cache HTML mismatched with nonce headers.

Never require **exactly three HTTP violation reports**: browser reporting is best-effort. If testing reporting end-to-end, use a separate suite with explicit timeouts/environment guards rather than making report counts a brittle gate.

## 34. Scenario-based hands-on exercises

### Exercise A — Permitted script from self origin

Open `/lab/enforce`, inspect `allowed.js` in Network and `#external-status` in the UI, then click the button wired by external JS.

**Expected result:** same-origin JS loads with proper MIME and status `200`, UI shows `RAN`, and clicking the safe button updates it to `CLICKED via valid listener`. Explain why `'unsafe-inline'` is unnecessary for `addEventListener`.

### Exercise B — Blocked inline `<script>`

On the same page, inspect `#inline-status`, Console, and `#violation-status`.

**Expected result:** the inline script does not run under enforcing `script-src 'self'`, UI stays `NOT run`, and the browser logs a violation. Inline scripts have no external file URL—**do not look for a GET** to a nonexistent file.

### Exercise C — Inline handlers vs. loaded scripts

Click `#inline-click`, then click `#safe-click`, watching both status lines.

**Expected result:** `onclick` is restricted, whereas the listener attached by valid external JS executes. Explain `script-src-attr` and why inline event handlers should be removed.

### Exercise D — Cross-origin classic script under enforcing policy

Open DevTools and inspect `<script src="http://127.0.0.1:8081/foreign.js">` on `/lab/enforce`.

**Expected result:** the foreign script does not run; the browser blocks the request pre-network and reports a CSP violation. Do not add ACAO and claim it bypassed `script-src`; classic `<script src>` follows different rules from `fetch`/modules.

### Exercise E — How does report-only differ from enforce?

Open `/lab/report-only` with the same HTML. Check inline status, foreign status, and inline click.

**Expected result:** they run when resources load cleanly, even though Console or violation events record **report-only**. Verify the document carries `Content-Security-Policy-Report-Only` and **no other enforcing script policy**.

### Exercise F — Is the violation report receiver completely trustworthy?

Observe `POST /lab/csp-reports` in Network and `/lab/report-stats` after several violations. Send a **dummy payload with no sensitive data** via MockMvc.

**Expected result:** the receiver returns `204` on request arrival; report count may differ from violation count. Explain why any client can forge reports and why the endpoint needs body limits, rate limits, and sanitization.

### Exercise G — Proper per-response CSP nonce

Add the nonce chain and controller from Section 18, load `/lab/nonce` twice, and compare headers and HTML.

**Expected result:** nonces differ across responses while matching between header and permitted script within each response; the nonced script runs while the nonceless script is blocked. Never serve static cached HTML containing fixed nonces from a CDN.

### Exercise H — CSP hash changes when whitespace changes

Take a static inline script, compute SHA-256 Base64 over its **exact contents**, and configure `script-src 'sha256-...'`. Then add a single newline inside the script tags.

**Expected result:** the old hash no longer matches differing bytes, and the browser blocks execution. Explain why hashing must run on final rendered script output rather than unbuilt TypeScript.

### Exercise I — Two conflicting enforcing CSP policies

In an isolated lab copy, inject a second CSP from a test reverse proxy:

```http
Content-Security-Policy: script-src 'none'
```

**Expected result:** even self-hosted `allowed.js` stops running; `script-src 'self'` on the other policy **cannot unlock** `'none'`. Never fix this by adding wildcards to the first policy.

### Exercise J — `script-src-elem` and `script-src-attr`

Test a policy with `script-src-elem 'self'` and `script-src-attr 'none'`, comparing external scripts against inline handlers.

**Expected result:** self external scripts run while `onclick` is rejected. Explain fallback from `script-src` and why testing external scripts alone does not cover inline attributes.

### Exercise K — CORS does not solve every CSP issue

In a test copy of the page, convert the foreign classic script to a **module script**, then compare Console/Network between CSP vs. CORS/MIME errors.

**Expected result:** distinguish browser blocking via `script-src` from CORS module loading errors; a script blocked earlier by CSP may hide expected CORS errors. Never grant broad CORS credentials to unknown origins.

### Exercise L — CSP inside iframes and sandboxes

In a test copy of the app, embed the page in an iframe allowed by `frame-ancestors`, then add `sandbox` without `allow-scripts`.

**Expected result:** the child displays HTML while scripts are blocked by the sandbox. Never blame `script-src 'self'` when a sandbox itself disables script execution.

### Exercise M — HSTS/mixed content and actual script URLs

In an HTTPS test setup with valid certificates, test an HTTP script from an HTTPS page; observe whether the browser blocks or upgrades the request before CSP checks the final URL.

**Expected result:** pinpoint the exact failing layer (mixed content, HSTS/upgrade, CSP, network) without disabling HTTPS/HSTS to force a pass.

### Exercise N — Minimal non-leaking test report

Write a report covering three cases: allowed external script, blocked inline CSP, and report-only. Record only route, directive, disposition, resource category, method/status if any, UI marker, and conclusion—never raw report payloads, cookies, tokens, or sensitive URL queries.

**Expected result:** another engineer can reproduce the test without credentials, raw HARs, or raw violation reports.

## 35. Self-check questions

1. What does CSP `script-src` govern, and which XSS defenses does it NOT replace?
2. Why can `Content-Security-Policy-Report-Only` report violations while inline scripts still run?
3. When both enforce and report-only appear on one response, which policy decides blocking?
4. Does `script-src 'self'` permit scripts on the same site with a different port?
5. Why is inline `<script>` blocked while external same-origin scripts still run?
6. How do `onclick="..."` and external `addEventListener` differ under CSP?
7. How can `script-src-elem` and `script-src-attr` produce different outcomes?
8. If `script-src` is omitted, what effect does `default-src` have?
9. Does the **document's** CSP or the `.js` file's CSP decide whether a script runs inside the document?
10. If the browser reports `blocked:csp`, did the foreign server necessarily receive a GET?
11. Why doesn't HTTP `200` on a script file guarantee the script executed?
12. Why do classic `<script src>` and module scripts differ regarding CORS?
13. Which metadata inside `securitypolicyviolation` events requires sanitization?
14. How does `event.disposition` differ between enforce and report-only?
15. Why don't server report counts always equal the number of `securitypolicyviolation` events?
16. Do `report-uri` and Reporting API `report-to` use the same JSON format?
17. Can a CSP reporting endpoint trust incoming payloads as genuine browser reports?
18. Why might a CSP collector need a narrow CSRF exemption?
19. Why must you never disable CSRF application-wide just to accept CSP reports?
20. How often must a CSP nonce be randomly generated, and why must header and HTML stay synchronized?
21. How do a CSP nonce and a CSRF token differ in purpose?
22. Which exact bytes does a CSP hash cover, and why does adding a newline break the hash?
23. How does `strict-dynamic` alter script trust propagation?
24. Why is a trusted loader reading URLs from untrusted input still dangerous under `strict-dynamic`?
25. What risks arise from adding `'unsafe-inline'`/`'unsafe-eval'` to "fix CSP"?
26. If `allowed.js` fails inside a `sandbox` iframe, what do you check first?
27. Does CSP `connect-src` govern whether `<script src>` executes?
28. How do wrong SRI and wrong CSP `script-src` differ in Network and Console?
29. Why can a second enforcing CSP block a script that the first CSP permitted?
30. When migrating from Servlet to WebFlux, which test APIs change and which browser behaviors stay identical?
31. Can MockMvc prove a browser blocked inline script execution?
32. Which distinct layers do Playwright `page.goto()` and `page.evaluate()` verify?
33. Why shouldn't exact CSP report counts be used as a CI gate?
34. If report-only logs a script from an unfamiliar domain, should you automatically add that domain to your allow-list?
35. How do you distinguish CSP violations from mixed content, MIME `nosniff`, SRI, and module CORS errors?

## 36. Acceptance checklist for CSP script and reporting tests

| Item | PASS criterion |
| --- | --- |
| Scope | Uses only non-sensitive scripts/resources in a learner-controlled lab |
| Document origin | Scheme, hostname, and port recorded; same-site not confused with same-origin |
| Enforce header | `Content-Security-Policy` carries exact script directives |
| Report-only header | `Content-Security-Policy-Report-Only` isolated from stricter enforcing policies |
| Self-hosted external JS | GET succeeds, valid MIME, updates DOM markers |
| Inline block | Blocked under enforce; can run under report-only |
| Inline attributes | `onclick` blocked independently; external `addEventListener` works |
| Foreign classic script | Blocked under enforce by origin; runs under report-only if network/MIME allow |
| `script-src-elem/attr` | Specific directives and fallbacks verified when customized |
| Network | Pre-GET blocking separated from fetched-but-unexecuted files |
| Console | CSP violation evidence checked when available without brittle string matching |
| `securitypolicyviolation` | `effectiveDirective` and `disposition` checked with bounded data collection |
| Report URI | Declared where telemetry is needed; delivery treated as best-effort |
| Report endpoint | Narrow CSRF exemption only; returns 204; zero business side effects |
| Payload safety | Size/rate bounded, validated, redacted, retention-scoped; never fetches blocked URLs |
| Reporting API | `report-uri` vs. `report-to`/`Reporting-Endpoints` formats and support distinguished |
| Nonce | When used, strong per-response randomness and header/HTML sync verified |
| Hash | When used, computed on exact final inline bytes; no placeholder strings used |
| `strict-dynamic` | Used only after auditing trusted loaders and fallbacks |
| `unsafe-inline/eval` | Never added casually to silence warnings |
| MIME/SRI | Fetch/execution failures not misattributed to CSP |
| CORS/CSRF | Classic cross-origin scripts not confused with `fetch`/business POSTs |
| Iframe/sandbox | Sandbox script blocks not confused with `script-src` blocks |
| HTTPS/HSTS | Final scheme/resources verified without lowering TLS security |
| Proxy/caching | Final response free of conflicting CSPs; nonce and HTML never desynced |
| MockMvc/WebTestClient | Verifies response contract without claiming to simulate browser execution |
| Playwright | Verifies DOM markers for allowed, blocked, and report-only |
| Browser compatibility | Browser/version, CSP reporting support, and differences recorded |
| Anti-flakiness | No exact report count assertions; races/caches isolated cleanly |
| Conclusion | Allowed scripts run, disallowed scripts blocked on enforce, report-only only reports |

**Remember:** **CSP script testing requires two clear controls**: valid external scripts **must run**, while policy-violating inline/foreign scripts **must not run under enforce**. With `Content-Security-Policy-Report-Only`, those scripts **can still execute** while being logged as violations. Trace **document CSP header → actual resource request → browser execution/DOM → Console and `securitypolicyviolation` → HTTP reports (best effort)** before concluding the policy works as intended. Never relax `script-src` or disable CSRF/CORS/session defenses just to make warnings disappear.

## 37. References

- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy): overview of CSP policies and directives.
- [MDN — CSP `script-src`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src): inline, nonce/hash, eval, strict-dynamic, and allowed JS sources.
- [MDN — CSP `script-src-elem`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src-elem) and [MDN — CSP `script-src-attr`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src-attr): distinguishing script elements from inline attributes.
- [MDN — Content-Security-Policy-Report-Only](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy-Report-Only): report-only monitoring without blocking under that policy.
- [MDN — CSP `report-uri`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/report-uri) and [MDN — CSP `report-to`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/report-to): violation reporting and support differences.
- [MDN — SecurityPolicyViolationEvent](https://developer.mozilla.org/en-US/docs/Web/API/SecurityPolicyViolationEvent): event metadata and `disposition`.
- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity): byte-level resource verification distinct from CSP.
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): defense-in-depth policies, rollouts, and CSP anti-patterns.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring CSP in `HttpSecurity`.
- [Spring Security — WebFlux HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): CSP on the Reactive stack.
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/): specification of directives, fallbacks, and reporting.

**Applicability scope:** these Java/HTML/JavaScript/TypeScript examples are **lab samples**, not copy-paste production configs. Before deploying, verify APIs for your exact Spring Security version, browser support, required scripts, reporting endpoint URLs, final headers through proxies, and your app's threat model. Completing STEP 4 covers writing the lesson content; **academic verification, running builds, and integration testing in real projects** belong to separately coordinated steps.
