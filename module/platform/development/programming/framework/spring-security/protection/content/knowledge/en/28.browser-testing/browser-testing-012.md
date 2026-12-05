# Choosing Evidence Across Responses, Console Output, and Observed Behavior

In browser security testing, a **`403 Forbidden`** line does not prove by itself that CSRF blocked an attack; a Console line reporting a **Content Security Policy (CSP)** violation does not prove by itself that the script was blocked; and a button whose UI does not change does not guarantee that the server rejected the data mutation. Each signal describes **a different layer** of the HTTP–browser–application flow.

This lesson explains how to select, collect, and cross-check **three categories of evidence**: **HTTP responses (Response)**, **browser Console/policy violations (Console)**, and **observable behavioral outcomes (Behavior)**. The goal is not to capture as many screenshots as possible, but to gather enough evidence to answer: *which defense was enforced, which request actually occurred, what did the browser decide, and did the allowed or forbidden action cause a backend side effect?*

This lesson belongs to the **Browser Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module: applying HTTP and browser defenses with Spring Security — CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, sessions/cookies — across **Servlet and Reactive** stacks, testing web attack scenarios in labs, and detecting security conflicts at deployment time.

Examples use **Spring Boot 3.x, Spring Security Servlet 6.x, Java 17+, MockMvc, Playwright**, and controlled loopback origins. The Reactive section uses `ServerHttpSecurity` and `WebTestClient`. Never test against unauthorized accounts, websites, or systems; all lab state uses dummy data with no payments, personal information, or real-world impact.

**After this lesson, learners will be able to:**

1. Choose the right evidence for a security hypothesis instead of checking only an HTTP status or one Console screenshot.
2. Distinguish **a sent request**, **a server response**, **what the browser allows to be read/rendered/executed**, and **whether server state actually changed**.
3. Test paired controls — an **allowed path passing** and a **violating path blocked** — verifying zero side effects.
4. Read preflight/actual requests, redirects, `Set-Cookie`/Request Cookies, CSP, XFO, HSTS, and network errors accurately.
5. Collect DevTools/Playwright/MockMvc/WebTestClient evidence with provenance and timestamps without exposing cookies, tokens, or user data.
6. Write reproducible **PASS / FAIL / INCONCLUSIVE** conclusions that accurately attribute the layer at fault.

## 1. Why Does a Single Piece of Evidence Often Lead to Wrong Conclusions?

Consider four examples:

| Observed symptom | Premature conclusion | Why it is insufficient |
| --- | --- | --- |
| POST to `/api/change` returns `403` | CSRF protection works properly | May be due to missing permissions, wrong route, HTTP firewall, CORS preflight, or server validation |
| CSP Console prints `Refused to execute inline script` | Malicious code was definitely blocked | Policy may be **Report-Only**, merely warning while the script still runs |
| `<iframe>` request returns `200` | The frame rendered | `X-Frame-Options` or `frame-ancestors` may block rendering **after receiving the response** |
| User sees login failure after redirect | Cookie was blocked by SameSite | Cookie may have been sent while the session expired, OIDC state mismatched, or proxy rewrote `Path`/`Domain` |

Each signal is **useful**, yet lacks context from the other layers. Only after proving the actual path of the request and post-operation state can you distinguish a working security mechanism from an application error that accidentally produced the same symptom.

### A mindset shift

Do not ask in isolation:

> "Did it return 403?"

Ask instead:

> "Was the POST sent? What returned 403? Did the browser allow JavaScript to read the response? Was the controller invoked? Did state change? Does a valid POST with a CSRF token succeed?"

A **negative test without a positive control** easily produces false greens: if the endpoint always returns `403` due to an app bug or misconfigured security chain, every "attack test" looks blocked, yet legitimate business actions fail too.

## 2. The Response — Console — Behavior Evidence Triangle

<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 820 330" role="img" aria-label="Three evidence groups Response Console Behavior forming cross-verification">
  <rect x="3" y="3" width="814" height="324" rx="18" fill="#f8fafc" stroke="#cbd5e1"/>
  <path d="M 410 58 L 180 262 L 640 262 Z" fill="#dbeafe" stroke="#2563eb" stroke-width="3"/>
  <circle cx="410" cy="70" r="55" fill="#1d4ed8"/>
  <circle cx="180" cy="260" r="55" fill="#0f766e"/>
  <circle cx="640" cy="260" r="55" fill="#a16207"/>
  <text x="410" y="62" text-anchor="middle" font-size="17" fill="#ffffff" font-weight="bold">Response</text>
  <text x="410" y="82" text-anchor="middle" font-size="12" fill="#ffffff">HTTP / Headers</text>
  <text x="180" y="254" text-anchor="middle" font-size="17" fill="#ffffff" font-weight="bold">Console</text>
  <text x="180" y="274" text-anchor="middle" font-size="12" fill="#ffffff">Browser policy</text>
  <text x="640" y="254" text-anchor="middle" font-size="17" fill="#ffffff" font-weight="bold">Behavior</text>
  <text x="640" y="274" text-anchor="middle" font-size="12" fill="#ffffff">DOM / Server state</text>
  <text x="410" y="182" text-anchor="middle" font-size="17" fill="#1e3a8a" font-weight="bold">Controls + conclusion</text>
  <text x="410" y="205" text-anchor="middle" font-size="13" fill="#334155">What was sent, blocked, and actually changed?</text>
</svg>

**Response** answers: what did the server and browser exchange over the wire? Includes URL/method/status, redirect chain, HTTP request/response headers, CSP/XFO/CORS, cookie *presence or absence*, caching/TLS. In DevTools, some requests **receive no HTTP response** because the browser blocks them before hitting the network.

**Console** answers: what did the browser detect? Examples include CSP violations, `Refused to frame`, CORS errors, mixed-content warnings, JS exceptions, MIME/SRI errors, and cookie-blocked reasons. Not every event is logged to the Console, and formatting is unstable across browsers.

**Behavior** answers: did the software **do or refrain from doing** what the test checks? For example, a valid script updates the DOM while a forbidden script does not run; an allowed frame renders while a forbidden frame stays blank; a forged POST **leaves state unchanged** while a valid POST updates state; cookies/sessions persist in the right contexts.

| Group | Commonly used direct evidence | What it does not prove alone |
| --- | --- | --- |
| Response | `HTTP 403`, `Content-Security-Policy`, `X-Frame-Options`, `Access-Control-Allow-Origin`, Request Cookies | Whether the controller had a side effect or the browser rendered |
| Console | CSP violation, CORS error, `SecurityError`, `TypeError`, cookie warning | What the actual response held and whether server state changed |
| Behavior | DOM marker, API state readback, authorization outcome, script executed flag | Whether blocking happened at the intended security layer |

**Not all three need to succeed every time**. A request blocked by `frame-src 'none'` **before the network** has no child HTTP response; a CSRF request submitted via an HTML form may produce no Console error. Choose the evidence **that can reasonably exist for the defense under test**, and document the boundaries explicitly.

## 3. Start From a Hypothesis and Acceptance Criteria, Not From DevTools

Before clicking anything in a test, define:

1. **Hypothesis:** which mechanism should allow or reject which action?
2. **Resource:** URL, origin, method, browser navigation/fetch type, security chain/endpoint.
3. **Initial conditions:** session, cookies, CSRF token, CSP header, browser context, dummy data.
4. **Positive control:** a valid action **must** succeed.
5. **Negative control:** a policy-violating action **must** be rejected.
6. **Evidence to collect:** which response/console/behavior signals are directly observable.
7. **PASS criteria:** expected outcome for both positive and negative cases; server state untouched by the negative case.
8. **INCONCLUSIVE criteria:** request never reached the backend, page failed to load, browser telemetry was missing, or environment error occurred.

Example hypothesis:

> "With CSRF enabled on Spring Security Servlet, a POST modifying a note without a token is rejected, **and** the note in the session remains unchanged; a POST in the same session with a valid token must succeed."

Expected evidence:

| Case | Response | Console | Behavior |
| --- | --- | --- | --- |
| POST missing CSRF | Actual POST `403` | Likely **no** CSP/CORS error | Note unchanged |
| Valid POST | Actual POST `200` | No blocking browser policy errors | Note changes to new dummy value |

Relying solely on a `403` status for the negative case without running the positive control is insufficient.

## 4. Pinpoint Four Observation Points in the Browser–Server Chain

```mermaid
sequenceDiagram
    participant U as User / Playwright
    participant B as Browser
    participant S as Spring Security / Server
    participant D as Application state
    U->>B: Click / Form submit / fetch / iframe
    Note over B: CSP/CORS/SameSite/mixed content may block or alter request
    opt Request is sent
      B->>S: Method + URL + request headers/cookies
      S->>S: FilterChain / CSRF / firewall / authorization
      opt Controller runs
        S->>D: Read/write state
      end
      S-->>B: Status + response headers/body
    end
    Note over B: CSP/XFO/CORS/SOP may block render/read/execute
    B-->>U: Console + DOM + UI/UX
    U->>S: Cross-check state via safe read-only endpoint
```

Ordering in the diagram is conceptual: some browser policies evaluate pre-network and others post-response. **You must know whether the actual request reached the backend**, what response the backend returned, whether the browser allowed the script/iframe to use it, and whether state changed.

### "No HTTP response" does not mean "server returned 403"

When the browser blocks a request before sending it (for example, CSP `frame-src 'none'` or a failed CORS preflight preventing the actual POST), there is no actual HTTP response from the target endpoint. DevTools may show `blocked:csp`, `(failed)`, or an empty status. **Never turn those UI states into HTTP status codes**.

### "Network 200" does not mean "JavaScript can read the body"

With cross-origin `fetch`, the server may receive the request and return HTTP `200`, yet the browser forbids scripts from reading the body due to CORS. Likewise, an iframe receiving `200` HTML can still be prevented from rendering by XFO/CSP `frame-ancestors`; an external script receiving `200` can still be stopped from executing by MIME/SRI or CSP.

## 5. Every Security Conclusion Needs a Proof Chain

Example of a weak claim:

> "CSRF is safe because the request returned 403."

Verifiable claim:

> "On Chromium version X, a POST to `/lab/change` without a CSRF token reached the right security chain and returned `403`; a subsequent server-side readback confirmed the marker did not change; a POST in the same session with a valid token returned `200` and updated the marker. Therefore, in this measured scenario, `CsrfFilter` prevents tokenless mutation without blocking valid requests."

Avoid concluding beyond the evidence: one tokenless POST case in a lab **does not prove every CSRF vector in the system is protected**; one valid CSP nonce on one route **does not prove all XSS across the site is eliminated**.

### How should confidence levels be recorded?

| Verdict | Criteria |
| --- | --- |
| **PASS** | Evidence covers the exact request/policy path, positive and negative controls pass, real state matches |
| **FAIL** | Policy-violating action executes or causes a side effect, or a valid action is blocked by the configuration under test |
| **INCONCLUSIVE** | Browser request never occurred, test environment errored, state could not be read, proxy altered policy, or evidence cannot distinguish causes |
| **NOT APPLICABLE** | That evidence group cannot reasonably exist in the scenario (e.g., Console CSP errors for a normal server-side POST) |

**INCONCLUSIVE is not FAIL, and certainly not PASS.** A test that failed to dispatch the negative request may not claim the defense successfully blocked it.

## 6. Response Evidence: Reading HTTP Requests, Responses, and Redirect Chains Correctly

In DevTools → **Network**, filter by **Document/Fetch/XHR/All** as appropriate. Record completely:

| Field to record | Reason |
| --- | --- |
| **Actual URL + HTTP method** | `OPTIONS` is not an actual `POST`; iframe GET differs from top-level GET |
| **Initiator / top-level origin** | Identifies which script/form/iframe/redirect triggered the request |
| **Essential request headers** | `Origin`, `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`, Content-Type; Cookie present/absent |
| **Response status** | `200`, `204`, `302`, `400`, `401`, `403` are clues, not conclusions |
| **Response headers** | CSP, XFO, CORS, HSTS, `Set-Cookie`, cache controls |
| **Redirect history** | Initial endpoint may `302` to a login/error page with a different policy |
| **Resource type** | Document, script, image, iframe, preflight, and fetch carry different semantics |
| **Non-sensitive body/metadata** | Verify expected state or app error code when needed |

**Never inspect `Set-Cookie` alone and conclude the browser sent the cookie.** `Set-Cookie` is a **server response directive to store a cookie**; the browser can reject it, or store it yet omit it on subsequent requests due to `Domain`, `Path`, `Secure`, `SameSite`, expiry, or third-party storage rules.

### Separate three cookie questions

1. **Did the response include `Set-Cookie`?** Which cookie and attributes did the server ask the browser to store?
2. **Did the cookie jar store it?** Does DevTools Application/Storage show the cookie or any blocked reasons?
3. **Did the actual request include `Cookie`?** Did the specific request under inspection send that session cookie?

Only Step 3 proves the browser sent the cookie **on that specific request**. If the server cannot find the session despite the Request Cookie being present, check session storage/expiry/restarts/load balancers rather than immediately blaming SameSite.

### Interpreting `401`, `403`, and `400` accurately

- `401 Unauthorized` typically relates to an authentication challenge or missing credentials, though many apps customize error mapping.
- `403 Forbidden` may come from CSRF `AccessDeniedException`, authorization, app policy, or a custom handler; **the status alone does not name a single cause**.
- `400 Bad Request` may come from malformed requests, `StrictHttpFirewall`, or controller validation; **never assume** every firewall violation returns 400, since entry points and exception handling can be customized.

To attribute a failure to CSRF, verify the security chain, presence/absence of expected/actual tokens, server-side tests, or safe events/metrics. Never treat `403` alone as proof.

## 7. Security Headers: Proof of Server Declaration, Not Browser Enforcement

| Header / directive | What it proves at the response layer | What else is needed to prove defense |
| --- | --- | --- |
| `Content-Security-Policy: script-src ...` | Document received an enforced policy | Policy-violating script actually **does not run**; valid script **does run** |
| `Content-Security-Policy-Report-Only` | Browser was asked to report violations | Script **may still run**; never claim enforcement |
| `X-Frame-Options: DENY` | Response forbids framing | Browser does not render child inside iframe |
| CSP `frame-ancestors 'none'` | Child restricts ancestors | Browser refuses to render child, even on HTTP 200 |
| CSP `frame-src 'none'` on parent | Parent refuses to load iframes | Browser may **not even send child GET** |
| `Strict-Transport-Security` | HTTPS response declares HSTS policy | Browser subsequently uses HTTPS per policy and environment |
| `Access-Control-Allow-Origin` | Server declares which origin may read the response | Does browser let script read it? Do preflight and credentials align? |
| `Cache-Control: no-store` | Server forbids storing the response | Do caches/proxies/bfcache actually obey it? |
| `Set-Cookie: ... SameSite=Lax` | Server requests cookie with SameSite | Is the cookie stored and sent in the tested contexts? |
| `Referrer-Policy` | Response defines referrer transmission rules | Actual `Referer` on target request and navigation type |

### One request can carry multiple policies

Multiple enforced CSP headers can apply **simultaneously**, producing an effective allowlist **narrower** than any single policy alone. If the backend issues CSP for a nonce while a gateway injects `script-src 'none'`, backend MockMvc tests can PASS while a real browser blocks scripts.

**Final source of truth:** the response received by the browser through proxy/gateway/CDN, not merely the `SecurityFilterChain` bean or headers mocked in MockMvc.

## 8. Console Output: Browser Decision Trail, Not an Absolute Audit Log

Common messages:

```text
Refused to execute inline script because it violates CSP ...
Refused to frame ... because an ancestor violates frame-ancestors ...
Access to fetch at ... from origin ... has been blocked by CORS policy ...
Mixed Content: ... requested an insecure resource ...
Refused to execute script because its MIME type is not executable ...
```

These are **illustrative phrasings**, not stable strings to copy into assertions. Browser engines and versions change wording, attach URLs, source lines, effective directives, or stack traces differently.

### Categorizing Console events by layer

| Console signal | Likely reflects | Do not infer |
| --- | --- | --- |
| CSP `Refused to execute` | Enforced CSP blocked a script | That the script was a real exploit, or all scripts were blocked |
| CSP `[Report Only]` | Reporting a violation against a trial policy | That the script was blocked |
| `Refused to frame` | XFO or `frame-ancestors` blocked rendering | That the server did not process the request |
| CORS error | Browser denied script access to response or preflight failed | That the backend definitely avoided side effects |
| JS `TypeError: Failed to fetch` | Fetch promise rejected for one of many reasons | That the server returned specifically 500 or 403 |
| `SecurityError` reading iframe DOM | SOP/sandbox restricted DOM access | That the frame definitely failed to render |
| Cookie warning | Cookie rejected/blocked/partitioned by policy | That the entire session/auth was lost |
| Mixed content / CSP upgrade | URL/scheme or browser policy blocked a resource | That Spring Security emitted `403` |

A browser may **emit no Console message at all** for a server-side error like a CSRF `403` on a normal top-level form POST. In that case, the Console column in your report is **"not applicable / no direct signal"**, not "CSP worked."

### Console text can contain sensitive data

Violation messages, `blocked-uri`, stack traces, or fetch URLs can expose query parameters, access tokens, or identifying details. Never paste raw Console logs or HARs into public tickets. When reporting, keep only the **error category, effective directive, disposition, sanitized origin/route**, and reproduction steps.

## 9. Enforced CSP, Report-Only, and the `securitypolicyviolation` Event

Two response headers:

```http
Content-Security-Policy: script-src 'self'
```

```http
Content-Security-Policy-Report-Only: script-src 'self'; report-uri /csp-reports
```

mean very different things. The enforce header **blocks** scripts violating the policy. The report-only header **does not block** anything; it only asks the browser to flag/report violations. If both are sent together, the enforced policy can still block regardless of report-only.

A browser supporting `securitypolicyviolation` can emit an event:

```javascript
document.addEventListener("securitypolicyviolation", event => {
  // Record safe metadata only; do not log blockedURI/documentURI or source.
  const summary = {
    directive: event.effectiveDirective,
    disposition: event.disposition
  };
  console.log("CSP violation category:", summary);
});
```

This observer must live inside a script **already allowed by CSP** and register its listener early enough; if the observer itself is blocked by the policy, no script event fires even though the browser blocks other scripts.

**Never rely on CSP violation report counts to measure security outcomes:** browsers can batch, drop, rate-limit, privacy-block, or skip network delivery. A violation can appear in the Console without a POST report; report-only can send violation reports while the script still executes. Always check **DOM/behavior** to confirm enforcement.

## 10. Behavior: Observable Functional Measurement Independent of UI Tricks

Behavior has two layers:

1. **Browser-side:** did the element render, did the script update the DOM, did navigation proceed, was the error shown accurately?
2. **Server-side:** did the request mutate a session/order/note record or trigger an outbound action?

For actions with side effects, Layer 2 is paramount. A frontend can display "Error 403" even after the backend processed the POST and CORS hid the response, or after a retry caused duplicate writes. Therefore, provide a **read-only endpoint in the lab to inspect whether state changed**, or use structured metrics/audit logs in authorized environments.

### Choosing the right behavioral indicator

| Test | Positive control | Negative control |
| --- | --- | --- |
| CSRF | POST with valid token updates dummy state | POST with missing/invalid token leaves state unchanged |
| CSP `script-src` | Trusted script updates DOM | Policy-violating inline script does not update DOM |
| CSP nonce | Script with valid nonce runs | Script with wrong/missing nonce does not run |
| iframe | Allowed origin renders child content | Denied origin does not render child content |
| CORS | Allowlisted frontend reads dummy response | Disallowed origin cannot read response, even if request reaches server |
| HSTS | Browser switches to HTTPS after learning policy | No plaintext HTTP request for covered host when supported by env |
| SameSite | Same-site request carries session cookie | Policy-restricted cross-site request omits cookie; inspect actual request |
| HTTP firewall | Valid URL is handled by route | Firewall-rejected URL never reaches controller |
| Session | Valid session reads marker | Expired session / missing cookie sees no marker |

**Positive and negative controls must share comparable conditions**: the same backend route/security chain, environment, and corresponding user/session; vary only the parameter under test (CSRF token, source origin, CSP policy, iframe ancestor). Changing multiple variables at once makes root-cause attribution impossible.

## 11. Designing a Baseline and Controlled Violation Tests

A reproducible sequence:

```mermaid
flowchart TD
  A["Clean browser context + lab server ready"] --> B["Initialize dummy state"]
  B --> C["Positive control: valid request"]
  C --> D{"Does valid case work?"}
  D -- "No" --> E["INCONCLUSIVE: fix environment/test setup"]
  D -- "Yes" --> F["Reset state or open fresh test session"]
  F --> G["Negative control: change only one condition"]
  G --> H["Capture actual request + response"]
  H --> I["Capture Console when applicable"]
  I --> J["Read back state/DOM"]
  J --> K{"Does outcome match contract?"}
  K -- "Yes" --> L["PASS within measured scope"]
  K -- "No" --> M["FAIL or INCONCLUSIVE, state root cause"]
```

For example, when testing `SameSite=Lax`, first prove the cookie **was stored and sent on a same-site request**, then issue the cross-site request; if the cookie was never stored in the first place, seeing a later request omit it **does not prove SameSite blocked it**.

When testing CSP, first confirm a trusted script **actually executes**. If all JavaScript fails because the server failed to serve assets or returned a wrong MIME type, a test showing "inline script blocked by CSP does not run" becomes meaningless.

## 12. Comprehensive Lab: One Test Application for All Three Evidence Groups

To make every measurement reproducible, run a Spring Boot Servlet application on:

```text
http://localhost:8080
```

Endpoints in a **dedicated lab project**:

| Endpoint | Method | Purpose | Security expectation |
| --- | --- | --- | --- |
| `/lab/start` | GET | Create `HttpSession` and dummy marker | `200`; session established in browser |
| `/lab/state` | GET | Read marker, **without creating a new session** | `200`; measure side effects |
| `/lab/form` | GET | Render form with hidden CSRF token | `200`; template includes `_csrf` |
| `/lab/form-no-csrf` | GET | Form with same action intentionally missing token in lab | Used as negative control |
| `/lab/change` | POST | Update dummy note in session | Valid token proceeds; missing token returns `403` |
| `/lab/csp` | GET | Page with valid external script and disallowed inline script | External runs, inline blocked by CSP |
| `/lab/assets/probe.js` | GET | Valid same-origin JavaScript | Allowed by `script-src 'self'` |
| `/lab/frame` | GET | Child HTML intentionally forbidding embedding | Returns `200` directly; iframe stays blank |
| `/lab/frame-parent` | GET | Same-origin parent HTML actively creating an iframe | Child blocked by **child's** policy |

The lab holds only a dummy note string such as `initial` or `valid-updated`. Use no real user cookies/tokens, perform no billable operations, and write no external data.

**Example file structure** (guide only so learners can create their own lab; STEP 4 worker only writes the current Markdown lesson):

```text
src/main/java/example/evidence/
  EvidenceSecurityConfig.java
  EvidenceLabController.java

src/main/resources/templates/
  evidence-form.html
  evidence-csp.html

src/main/resources/static/lab/assets/
  probe.js

src/test/java/example/evidence/
  EvidenceMvcTest.java

browser-tests/
  evidence.spec.ts
```

### Why not use production endpoints?

For CSRF and session tests, we need a request that **can genuinely mutate state** when given a valid token as a positive control. Using dummy data verifies responses and behavior without risking real accounts, orders, or production state. Security tests must always have explicit ownership and authorization.

## 13. Spring Security Servlet: Configuration Scoping the Tests

Assuming dependencies:

```text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-thymeleaf
spring-boot-starter-test       (test scope)
spring-security-test          (test scope)
```

Create `EvidenceSecurityConfig.java`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class EvidenceSecurityConfig {

    @Bean
    SecurityFilterChain evidenceChain(HttpSecurity http)
            throws Exception {

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/lab/**").permitAll()
                .anyRequest().denyAll())

            // Keep CSRF enabled: POST /lab/change requires a token.
            .csrf(csrf -> {})

            .headers(headers -> headers
                .frameOptions(frame -> frame.deny())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'none'; " +
                        "script-src 'self'; " +
                        "frame-src 'self'; " +
                        "object-src 'none'; " +
                        "base-uri 'none'; " +
                        "form-action 'self'; " +
                        "frame-ancestors 'none'")));

        return http.build();
    }
}
```

**Explanation:**

- `permitAll()` lets lab GETs and valid POSTs run without login, while **never bypassing `CsrfFilter`**. CSRF still checks unsafe requests.
- CSP `script-src 'self'` allows same-origin script files to run; inline scripts without a nonce/hash **are blocked**.
- XFO `DENY` and CSP `frame-ancestors 'none'` on the child response **forbid iframe rendering**. `frame-src 'self'` on the parent document permits issuing the same-origin iframe GET so we can prove the child's policy is what blocks rendering, rather than the parent blocking pre-network.
- `object-src 'none'` and `base-uri 'none'` shrink other surfaces; same-origin form actions are permitted.
- Other Spring Security default headers remain active per configuration/version; CSP here is **explicitly added**, not enabled with this policy by default across all apps.

`csrf -> {}` in the DSL preserves the default configuration; you can also **omit** `.csrf(...)` altogether to use Servlet defaults. **Never** call `.csrf(csrf -> csrf.disable())` for the lab, or the tokenless `403` test loses its meaning.

### Warning about lab code contents

Public `/lab/**` routes are safe only for dummy data. A real system requires proper authentication/authorization and an intentional CORS allowlist; never apply `permitAll()` to business endpoints merely for test convenience. Nor should labs expose attack endpoints or record real user information.

## 14. Controller: Measuring Side Effects via Session State

Create `EvidenceLabController.java`:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseBody;
import org.springframework.web.server.ResponseStatusException;

@Controller
public class EvidenceLabController {

    private static final String NOTE_KEY = "EVIDENCE_LAB_NOTE";

    @GetMapping("/lab/start")
    @ResponseBody
    ResponseEntity<Map<String, Object>> start(
            HttpServletRequest request) {

        HttpSession session = request.getSession(true);
        session.setAttribute(NOTE_KEY, "initial");

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "initialized", true,
                "note", "initial"));
    }

    @GetMapping("/lab/state")
    @ResponseBody
    ResponseEntity<Map<String, Object>> state(
            HttpServletRequest request) {

        // Important: do not create a new session when only reading state.
        HttpSession session = request.getSession(false);
        Object note = session == null
            ? null : session.getAttribute(NOTE_KEY);

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "hasLabState", note != null,
                "note", note == null ? "NO_STATE" : note.toString()));
    }

    @GetMapping("/lab/form")
    String form() {
        return "evidence-form";
    }

    @GetMapping("/lab/form-no-csrf")
    String formNoCsrf() {
        return "evidence-form-no-csrf";
    }

    @PostMapping("/lab/change")
    @ResponseBody
    ResponseEntity<Map<String, Object>> change(
            HttpServletRequest request,
            @RequestParam("note") String note) {

        HttpSession session = request.getSession(false);
        if (session == null ||
                session.getAttribute(NOTE_KEY) == null) {
            throw new ResponseStatusException(
                HttpStatus.UNAUTHORIZED, "Lab not initialized");
        }

        if (note.length() > 80) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Note too long");
        }

        session.setAttribute(NOTE_KEY, note);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("updated", true, "note", note));
    }

    @GetMapping("/lab/csp")
    String cspPage() {
        return "evidence-csp";
    }

    @GetMapping("/lab/frame-parent")
    String frameParent() {
        return "evidence-frame-parent";
    }

    @GetMapping(
        value = "/lab/frame",
        produces = MediaType.TEXT_HTML_VALUE)
    @ResponseBody
    String frame() {
        return """
            <!doctype html><html lang="en">
            <head><meta charset="utf-8"></head>
            <body><h2 data-testid="frame-child">
              Document for direct opening only, do not embed
            </h2></body></html>
            """;
    }
}
```

### Why use `getSession(false)` for readback?

When testing whether **the browser omitted the session cookie** due to `SameSite` or session expiry, calling the default `getSession()` can **create a new session** and distort the evidence. `getSession(false)` ensures `NO_STATE` is returned if no lab session exists yet, without fabricating a marker.

### Still measure responses on the exact request

GET `/lab/state` is a **read-only endpoint**. After a rejected POST, checking state proves **no mutation occurred**. However, never treat this GET as proof that cookies were sent on the **preceding POST**; cookie presence must be observed on the actual POST in Network.

## 15. Same-Origin Form: Creating a Valid CSRF POST Control

Create template `src/main/resources/templates/evidence-form.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="utf-8">
  <title>Evidence Lab — CSRF</title>
</head>
<body>
  <h1>Valid form POST with Spring Security CSRF</h1>

  <form method="post" action="/lab/change">
    <label for="note">Test note</label>
    <input id="note" name="note"
           value="valid-updated" maxlength="80" required>

    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit">Submit valid POST</button>
  </form>
</body>
</html>
```

In typical Servlet CSRF setups, Spring Security exposes `_csrf` to the request/view. `th:name` and `th:value` retrieve the parameter name and token from `CsrfTokenRequestHandler`. With Spring Security 6.x's default XOR handler, the token rendered in the view may be a **masked token**, while the server stores the expected token via `CsrfTokenRepository`.

**Note:** this example uses a plain HTML `action` and an explicit hidden CSRF field to avoid accidentally injecting **duplicate fields with the same name** when a template engine auto-inserts CSRF via `th:action`. In apps with a non-`/` context path, generate URLs accordingly.

### What should the valid test do?

1. Visit `/lab/start` in a clean browser context to initialize the session marker.
2. Open `/lab/form` in **the same browser context**, ensuring the form renders with a hidden `_csrf` field.
3. Submit the form. The actual POST carries the session cookie (if browser policy permits) and the CSRF field.
4. Expected response is `200`; GET `/lab/state` returns `note=valid-updated`.

This is the **positive baseline**: the route genuinely mutates state on a valid request. If this baseline fails, never conclude that a `403` on the negative CSRF test proves protection works properly.

### Negative control must change only one variable

Attempt a POST in the **same session** **without sending a CSRF token**:

```http
POST /lab/change HTTP/1.1
Host: localhost:8080
Content-Type: application/x-www-form-urlencoded
Cookie: JSESSIONID=<REDACTED>

note=forged
```

This is an illustrative request; **never record real cookies/tokens in docs or logs**. Expected response is typically `403` from Spring Security before the controller, and GET `/lab/state` does **not** change to `forged`.

### Negative-control form sending an actual POST without CSRF

Create `src/main/resources/templates/evidence-form-no-csrf.html` in the lab project:

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Negative CSRF lab</title></head>
<body>
  <form method="post" action="/lab/change">
    <input name="note" value="forged" maxlength="80">
    <!-- Intentionally omit hidden _csrf in lab. -->
    <button type="submit">Submit POST without token</button>
  </form>
</body>
</html>
```

Open `/lab/form-no-csrf` **in the same browser context after `/lab/start`**, click submit, and observe the **actual POST**. If it returns `403`, GET `/lab/state` in that context must still return `initial` (assuming no prior valid POST ran). This control does not rely on browser automation crafting a standalone API request with a different cookie jar. Never deploy a tokenless dummy route in a production application.

## 16. CSP Lab: A Loaded Response Does Not Mean Scripts Executed

Create template `src/main/resources/templates/evidence-csp.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Evidence Lab — CSP</title>
</head>
<body>
  <h1>Allowed and disallowed scripts</h1>
  <p>External same-origin: <output id="safe">NOT run</output></p>
  <p>Inline script: <output id="unsafe">NOT run</output></p>

  <script src="/lab/assets/probe.js"></script>

  <!-- No nonce/hash; blocked by script-src 'self'. -->
  <script>
    document.querySelector("#unsafe").textContent = "HAS run";
  </script>
</body>
</html>
```

Create `src/main/resources/static/lab/assets/probe.js`:

```javascript
"use strict";
document.querySelector("#safe").textContent = "HAS run";
```

The `/lab/csp` document response includes:

```http
Content-Security-Policy: default-src 'none'; script-src 'self'; frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
```

**Response:** the browser receives HTML `200`, and same-origin external `probe.js` loads with `200`.

**Console:** a CSP violation for the inline script may appear, because the enforced policy lacks a nonce/hash or `'unsafe-inline'`.

**Behavior:** `#safe` becomes `HAS run` while `#unsafe` stays `NOT run`. Together, these markers prove the browser executed the valid script and blocked the policy-violating inline script.

If `#safe` also fails to run, do not declare CSP successful: `probe.js` may have returned 404 or wrong MIME type, JavaScript may be disabled, a second policy may be present, or the template route may be broken. If `#unsafe` runs, check whether the response sent **Report-Only** or a looser policy instead of looking only at Console warnings.

## 17. iframe Lab: HTTP 200, Console "Refused to frame", Blank Behavior

The `/lab/frame` response from the security chain carries:

```http
X-Frame-Options: DENY
Content-Security-Policy: default-src 'none'; script-src 'self'; frame-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'
```

When **opening** `http://localhost:8080/lab/frame` **directly** in a tab, the document renders because there is no framing ancestor. When a same-origin document embeds:

```html
<iframe title="Denied frame"
        src="/lab/frame"></iframe>
```

**Response:** the child GET can still return `200` with normal HTML content.

**Console:** the browser may log `Refused to frame...` due to `X-Frame-Options: DENY`/`frame-ancestors 'none'`.

**Behavior:** the `<iframe>` element **remains in the parent DOM**, yet the inner document **does not render** the `data-testid="frame-child"` marker.

`frame-src 'self'` in the **parent's** CSP allows the same-origin iframe request to be issued; the **child's** policy prevents rendering. If the parent has `frame-src 'none'`, the child GET may **never be sent**; in that case attribute blocking to the parent, not the child.

### A technical detail worth remembering

`iframe.onload` does not confirm successful child rendering; browsers can fire `load` even when framing is blocked for security reasons. Likewise, an `HTTP 200` does not prove the child rendered, and a `SecurityError` when the parent reads a cross-origin child's DOM can simply reflect SOP rather than a framing block.

Create `src/main/resources/templates/evidence-frame-parent.html` so the browser navigates the iframe naturally without automation injecting scripts:

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Frame evidence lab</title></head>
<body>
  <h1>Same-origin parent</h1>
  <iframe id="blocked-frame" title="Denied frame"
          src="/lab/frame" width="540" height="180"></iframe>
</body>
</html>
```

Open `/lab/frame-parent`; the parent's `frame-src 'self'` permits the **GET request**, while the child enforces `frame-ancestors 'none'`/XFO `DENY` and refuses to render. This is a crisp control distinguishing **HTTP 200** from **the browser's framing decision**.

## 18. CORS Lab: HTTP Response Exists, Yet JavaScript Cannot Read It

**CORS is a classic test requiring both Response and Behavior**. A page at:

```text
http://127.0.0.1:8081
```

calling `http://localhost:8080/lab/state` is **cross-origin**. The Spring Security lab in Section 13 configures no CORS allowlist and emits no `Access-Control-Allow-Origin` for origin 8081.

```javascript
async function tryReadCrossOrigin() {
  try {
    const response = await fetch(
      "http://localhost:8080/lab/state",
      { mode: "cors", credentials: "omit" }
    );
    return await response.json();
  } catch (error) {
    // Do not print sensitive URLs or full stack traces.
    return { readable: false, kind: "CORS_OR_NETWORK" };
  }
}
```

For this GET without preflight:

- **Network:** the browser can send the actual `GET`, and the server returns `200` with dummy JSON.
- **Console:** the browser logs a CORS error because the response lacks a matching ACAO header.
- **Behavior:** JavaScript on origin 8081 **cannot read the body**; the `fetch` promise rejects, typically with `TypeError`.

**Never conclude "the request never reached the server" solely from `TypeError: Failed to fetch`.** Especially for state-changing requests, the browser may have sent the request and the server may have executed it **before CORS prevented JavaScript from reading the response**.

### Preflight changes the proof chain

A cross-origin request with a non-CORS-safelisted method or header can trigger a preflight:

```http
OPTIONS /lab/change HTTP/1.1
Origin: http://127.0.0.1:8081
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

If preflight is denied by CORS, the browser normally **never sends the actual POST**. Check whether **separate `OPTIONS` and `POST` requests** appear; an `OPTIONS` returning `403` is not `CsrfFilter` blocking an actual POST by default.

| Situation | Response evidence | Console evidence | Behavior evidence |
| --- | --- | --- | --- |
| Simple cross-origin GET missing ACAO | GET may return `200` | CORS error | JS cannot read JSON |
| Preflight OPTIONS fails | OPTIONS errors/lacks CORS headers | Preflight/CORS warning | **Actual POST not sent** |
| Preflight passes, actual POST lacks CSRF | OPTIONS succeeds, POST returns `403` | CORS may allow or hide error body depending on headers | Server state **unchanged** |
| Actual POST valid, response lacks ACAO | POST may return `200` | Browser logs CORS | **State may have changed**, even though JS cannot read response |

**Note:** CORS is not a substitute for CSRF protection. Cross-origin form POSTs or simple requests can still reach the backend; Spring Security must check CSRF tokens/authorization on cookie-authenticated unsafe requests.

### `Origin` and preflight are not guaranteed on every request

Browsers may omit `Origin` on some navigations/GETs, and `Sec-Fetch-Site` or Fetch Metadata headers are not sent identically by every client. Record only headers **actually observed**, rather than filling in expected values to make a report look complete.

## 19. SameSite/Cookies: When Response, Console, and Behavior Diverge

Session cookies marked `SameSite=Lax`, `Strict`, or `None; Secure` obey browser policies based on **site-for-cookies**, top-level navigation, HTTP method, and resource type. `SameSite` differs from the `Same-Origin Policy` and does not use ports as site boundaries the way origins do.

Consider two pairs:

```text
Source page http://localhost:8081
      -> API http://localhost:8080
  Cross-origin yet typically same-site (only ports differ).

Source page http://127.0.0.1:8081
      -> API http://localhost:8080
  Cross-origin and typically cross-site (different hostnames).
```

| Question | Best evidence |
| --- | --- |
| Which cookie did the server set? | Actual `Set-Cookie` response, recording attributes only |
| Did the browser accept the cookie? | Storage/Application + blocked reasons |
| Did the browser send it on the specific iframe/fetch/form? | **Request Cookies of that exact actual request** |
| Does the server still hold a session? | Read-only endpoint using `getSession(false)` |
| Is the user still authenticated? | Appropriate auth/authorization endpoint, not `JSESSIONID` alone |

**Diagnostic error example:** an iframe shows no content, Console logs `Refused to frame`, and Network shows `200` with cookies present. That is framing policy, not SameSite. Conversely, if the iframe **renders a login page** and the iframe GET lacks the session cookie in Network, investigate SameSite/third-party cookie policy or session scope — do not alter XFO first.

### `SameSite=None; Secure` must be tested with proper HTTPS

Some browsers treat localhost/loopback specially, and third-party cookies may still be blocked or partitioned even when marked `None; Secure`. Never generalize production conclusions from a plain HTTP localhost check. Test over HTTPS with real hostnames and trusted certificates, comparing **same-origin**, **same-site cross-origin**, and **cross-site iframe/fetch**, recording browser/version/policy.

### Why is Console not primary evidence for SameSite?

Blocked cookies may appear as warnings in Network/Issues/Application rather than standard Console logs, or show no prominent warning at all. **Request Cookie presence + server session outcome** is far more reliable than a generic warning line. Never copy or log raw cookie values; record only `present=true/false`.

## 20. HSTS: The Browser Can Upgrade to HTTPS Before Any HTTP Response Occurs

HTTP Strict Transport Security (HSTS) is declared on a valid HTTPS response:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Once a browser has learned the HSTS policy for a hostname (or the host is on the preload list), navigating to `http://...` can be **internally upgraded to HTTPS** before making any HTTP network request. DevTools may display an internal redirect/upgrade; **that is not necessarily a server-sent HTTP 301/302**.

| Evidence | What it indicates |
| --- | --- |
| HTTPS response contains `Strict-Transport-Security` | Server declares HSTS policy |
| Final navigation in Network uses HTTPS | Browser/redirect switched to HTTPS; check the upgrade source |
| No plaintext HTTP request seen | Consistent with HSTS/upgrade, given a proper baseline |
| Console mixed-content/HSTS warning | A browser policy may have intervened |
| HTTPS page/assets load properly | Post-upgrade behavior succeeds |

### Avoid attributing every upgrade to HSTS

A site can switch to HTTPS because of:

- HSTS cache or preload list;
- an HTTP redirect response from the server;
- browser HTTPS-First / HTTPS-Only mode;
- CSP `upgrade-insecure-requests`;
- a link already generated directly as `https://` by the app.

Seeing a final `https://` URL alone does not prove HSTS caused it. Identify the **source of the upgrade** and the HSTS state of the browser context.

**Never clear HSTS for a production domain or use an untrusted certificate as a "quick test."** Only test HSTS on a lab HTTPS hostname you control, with a valid certificate and known context/configuration. HSTS has a persistent duration and `includeSubDomains` can affect broad scopes; always control the blast radius.

## 21. HTTP Firewall: When Requests Are Rejected Before Reaching the Controller

`StrictHttpFirewall` in Spring Security Servlet rejects certain requests containing unusual URLs, HTTP methods, or characters depending on configuration. Such a request may never reach a controller:

```mermaid
flowchart TD
  A["Browser/client sends URL"] --> B["Servlet container / proxy"]
  B --> C["Spring Security HttpFirewall"]
  C --> D{"Accepted by firewall?"}
  D -- "No" --> E["RequestRejectedException / configured error handling"]
  D -- "Yes" --> F["FilterChain / Authorization / CSRF"]
  F --> G["Controller if permitted"]
```

**Response:** may be `400` or another response depending on the Servlet container, `RequestRejectedHandler`, Spring Security version, and proxy; never assume every firewall rejection returns one fixed status.

**Console:** normal browser navigations may emit no dedicated security message. Unusual URLs may be encoded or blocked by the browser **before sending**, failing to produce the request the test intended.

**Behavior:** prove **the controller was not invoked** for the rejected request, while an equivalent valid URL reaches the controller. Use server-side tests (`MockMvc` with the Spring Security filter chain) plus metrics or a spy on a dummy route in the lab environment.

### Why distinguish raw URL from processed URL?

Proxies, Servlet containers, and browsers can normalize or percent-decode paths before `StrictHttpFirewall` evaluates them. Capturing only what was typed into the address bar without checking the actual request target can falsely suggest the firewall blocked a URL pattern **that never reached the firewall**. For malformed HTTP cases that browsers cannot emit directly, use a dedicated lab HTTP client and record **raw request target + proxy processing**, rather than relying on Playwright alone.

## 22. Login/Logout, Session Rotation, and `403` After Authentication

When a SPA logs in successfully yet its next POST receives `403`, causes can include an old CSRF token, session ID rotation, omitted cookie, authorization rules, or CORS. **Never attribute the root cause from status code alone.**

| Layer | Evidence |
| --- | --- |
| Session | Request Cookie present? Which session did the server observe (without logging raw ID)? |
| CSRF | Does the request follow the expected token strategy? Stale token after login/logout? |
| Authorization | Are SecurityContext, authentication, and authorities valid? |
| HTTP | Actual POST status, redirect/error handler, headers |
| Browser | Relevant Console CSP/CORS/cookie errors? |
| Behavior | Does a valid API call update state while a failing request leaves state untouched? |

Spring Security Servlet includes **session fixation protection** and CSRF token strategies tied to login/logout; tokens may rotate or clear around those transitions. The frontend should **re-acquire the CSRF token per application workflow** rather than blindly retrying sensitive POSTs upon seeing `403`.

### Never make logout a GET just for "easier testing"

Logout is a state-changing operation; when using session cookies and CSRF, enforce the designed HTTP method and token checks. Do not downgrade logout to GET or disable CSRF simply because an external-site browser test cannot trigger it.

## 23. Matrix for Selecting Evidence by Security Mechanism

| Defense / scenario | Response to inspect | Console to inspect | Behavior that must be verified |
| --- | --- | --- | --- |
| CSRF Servlet POST | Actual POST `403`/`200`; context-appropriate token | Usually optional | State unchanged without token, updated with valid token |
| CSP script enforce | Document CSP, script GET if present | Violation showing directive/disposition | Trusted script runs, violating script does not run |
| CSP report-only | `Content-Security-Policy-Report-Only` header | Report-only warning | Violating script **may still execute** |
| CSP nonce | Header nonce ↔ HTML on each response | Violation on wrong nonce | Nonced script runs; wrong/missing nonce does not |
| iframe XFO/CSP | Child `200` + XFO/`frame-ancestors` | `Refused to frame` if logged | Child stays unrendered; allowed control renders |
| Parent `frame-src 'none'` | May have **no child GET** | Parent CSP violation | Child never loads; do not blame child headers |
| CORS simple GET | GET response/ACAO | CORS error | JS cannot read body if CORS fails |
| CORS preflight fail | OPTIONS headers/status, **no actual POST** | Preflight warning | No side effects since POST never ran |
| Cross-site simple POST | Actual POST/CSRF | CORS may only block reading | **Server state** matters more than UI |
| HSTS | HTTPS STS + navigation chain | Mixed content/upgrade if logged | HTTPS genuinely used post-policy |
| SameSite cookie | Set-Cookie + **Request Cookie** | Cookie issue if logged | Session marker per browser context |
| Firewall rejection | Proxy/container/Spring response | Optional | Controller never invoked |
| Cache-Control | Response cache headers, 200/304 | Optional | Sensitive data/nonces not improperly reused |
| XFO/SOP DOM | Frame headers, origin | `SecurityError` if parent reads DOM | Frame may render while parent cannot read DOM |

### Priority order when an evidence source is missing

If Console logs no event while Response/Behavior are clear, you may still conclude **within the measured scope** and write "Console: no signal required." If the browser blocked a request pre-network, record "Response from target endpoint: none because request was not sent" rather than inventing a synthetic response. If server side effects cannot be measured, a POST test risks being **INCONCLUSIVE**; never mark PASS simply because the UI showed an error message.

## 24. DevTools: A Reproducible Evidence-Collection Workflow

Across Chrome, Edge, and Firefox, exact tab names vary slightly by version, but follow this sequence:

1. Use a **clean browser profile/test context**, disable unneeded extensions, and record browser/version and third-party cookie settings.
2. Open DevTools **before** acting; Network → **All**, enable **Preserve log** if the action triggers navigations/redirects, and toggle Disable cache when measuring fresh responses.
3. Capture **initial conditions**: route, session marker via read-only endpoint, origin, scheme, cookie attributes (never copy values).
4. Perform **one single action**: click/submit/fetch/iframe, with no unrelated requests in between.
5. Locate the **actual request** by URL/method/resource type. For CORS, separate OPTIONS preflight from GET/POST; for redirects, inspect each hop and the final document.
6. Record Response: status, CSP/CORS/XFO/HSTS, security headers, Request Cookie **presence**, and blocked reasons; never print raw `Set-Cookie`/`Cookie` values.
7. Open Console/Issues to classify browser policy errors; capture effective directive or category, **never turn exact message prose into CI assertions**.
8. Check **behavior**: DOM markers/frame rendering, `fetch` readability, session note readback, controller invocation if instrumented, or safe side effects.
9. Repeat **positive and negative controls** in clean contexts, changing only one variable.
10. Record PASS/FAIL/INCONCLUSIVE along with supporting evidence and applicability limits.

### Network only logs events after it is opened

If Console or Network is opened **after** navigation completes, requests or violations can be missing. Never cite an empty log as proof the browser sent nothing. Open tools before reproducing, and inspect initiators, service workers, and cache state.

### `Preserve log` does not disable all caching

`Preserve log` keeps entries across navigations; it **does not guarantee** every load triggers a fresh HTTP response. Disable cache in DevTools or use isolated browser contexts, check status/size/from cache, and for nonces verify **two separate HTTP 200 HTML responses**.

### Risks with screenshots and HAR files

Network screenshots can expose `Cookie`, `Authorization`, CSRF tokens, or query strings; HAR files routinely include request/response bodies, credentials, and URLs. Share only **sanitized copies**, or text reports extracting solely needed fields. Use dummy data in labs to reduce exposure from the start.

## 25. Small Cross-Origin Source Page to Practice CORS

A real CORS check must originate from **another real origin**, not merely a hand-typed `Origin` header in an HTTP client. Create a **lab-only** Node.js static server bound to loopback port 8081:

```text
evidence-source-lab/
  source-server.mjs
```

Create `source-server.mjs`:

```javascript
import http from "node:http";

const html = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>CORS evidence source</title></head>
<body>
  <h1>Cross-origin source: 127.0.0.1:8081</h1>
  <button id="probe">Call cross-origin GET</button>
  <output id="result">Not called</output>
  <script>
    document.querySelector("#probe").addEventListener(
      "click", async () => {
        try {
          const response = await fetch(
            "http://localhost:8080/lab/state",
            { mode: "cors", credentials: "omit", cache: "no-store" }
          );
          const data = await response.json();
          document.querySelector("#result").textContent =
            data.hasLabState ? "Readable" : "No marker";
        } catch {
          document.querySelector("#result").textContent =
            "Cannot read response";
        }
      }
    );
  </script>
</body>
</html>`;

http.createServer((request, response) => {
  if (request.method === "GET" &&
      request.url === "/source.html") {
    response.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff"
    });
    response.end(html);
    return;
  }

  response.writeHead(404, {
    "Content-Type": "text/plain; charset=utf-8"
  });
  response.end("Not found");
}).listen(8081, "127.0.0.1", () => {
  process.stdout.write("Evidence source on loopback:8081\n");
});
```

Run it:

```bash
node source-server.mjs
```

Then visit:

```text
http://127.0.0.1:8081/source.html
```

Click the button and inspect **Network → actual GET** to `http://localhost:8080/lab/state`: the server can return `200` with JSON while JavaScript renders **"Cannot read response"** and Console logs CORS because the lab omits ACAO. That demonstrates **Response 200 + Console CORS error + Unreadable behavior**.

**Never open CORS with `Access-Control-Allow-Origin: *` just to turn a negative test green.** If you want to add a cross-origin positive control, configure a tight allowlist for the test origin and verify `fetch` reads cleanly; never apply broad CORS to APIs serving sensitive data.

### When `localhost:8081` is unreachable

The Node server binds to IPv4 `127.0.0.1`; some environments resolve `localhost` to `::1` first. The example already uses `127.0.0.1` as the source URL, avoiding that mismatch. Never change the listener to `0.0.0.0` or expose the port publicly to work around loopback issues.

## 26. Before Automating: Classify Which Evidence Can Be Captured

Playwright exposes events for:

- **`request`**: the browser initiated an observable request;
- **`response`**: an HTTP response arrived (does not prove scripts can read its body);
- **`requestfinished`**: the request completed at the network layer;
- **`requestfailed`**: the request failed at network/browser level (may be CORS/blocked/canceled depending on case);
- **`console`**: messages emitted by the page or browser;
- **`pageerror`**: uncaught JavaScript exceptions in the page;
- **DOM/frame assertions**: whether markers or child elements exist/render properly.

**No single event replaces all three evidence groups.** For instance, `requestfinished` does not prove a script executed, `pageerror` does not consistently catch CSP violations, `response` HTTP `200` does not prove CORS passed, and `getByTestId()` does not prove server state stayed unchanged.

### Automation holds higher privileges than page scripts

Playwright's `frameLocator` can inspect the DOM of a **rendered cross-origin** iframe even though parent JavaScript is barred by SOP. Playwright's `response.body()` can read an HTTP response via browser automation even when page `fetch` is blocked by CORS. In reports, distinguish **what the test tool can see** from **what page scripts are permitted to do**.

### API request context differs from browser navigation

`page.request`/`context.request` is an HTTP client API inside the test runner; it cannot replace link clicks, form submissions, or in-page `fetch` calls when testing SameSite/CORS/Fetch Metadata. Tests involving **site-for-cookies** must execute inside a real browsing context and observe actual requests.

## 27. Playwright Recorder: Capturing Response and Console Metadata per Test Case

In a **separate Node.js test project**:

```bash
npm install --save-dev @playwright/test
npx playwright install chromium
```

Example helper in `browser-tests/evidence.spec.ts`:

```typescript
import { test, expect, Page } from "@playwright/test";

const APP = "http://localhost:8080";

type EvidenceRow =
  | { kind: "response"; method: string; path: string; status: number }
  | { kind: "request-failed"; method: string; path: string }
  | { kind: "console"; category: string };

function pathOnly(rawUrl: string): string {
  try {
    const url = new URL(rawUrl);
    // Keep only path in lab; never copy query strings or tokens.
    return url.pathname;
  } catch {
    return "(unavailable)";
  }
}

function attachEvidence(page: Page): EvidenceRow[] {
  const rows: EvidenceRow[] = [];

  page.on("response", response => {
    const request = response.request();
    if (!request.url().startsWith(`${APP}/lab/`)) return;
    rows.push({
      kind: "response",
      method: request.method(),
      path: pathOnly(request.url()),
      status: response.status()
    });
  });

  page.on("requestfailed", request => {
    if (!request.url().startsWith(`${APP}/lab/`)) return;
    rows.push({
      kind: "request-failed",
      method: request.method(),
      path: pathOnly(request.url())
    });
  });

  page.on("console", message => {
    const value = message.text().toLowerCase();
    // Categorize only: never record raw messages that may contain URLs.
    let category = "other";
    if (value.includes("content security policy") ||
        value.includes("content-security-policy")) {
      category = "csp";
    } else if (value.includes("cors")) {
      category = "cors";
    } else if (value.includes("frame")) {
      category = "framing";
    }
    if (category !== "other") {
      rows.push({ kind: "console", category });
    }
  });

  return rows;
}
```

**Store only allowed metadata**: never use `console.log(request.headers())`, never print `Cookie`, `Set-Cookie`, `Authorization`, `_csrf`, CSP nonces, query strings, or full production HTML. In real apps with PII in URL paths, **normalize paths into route templates** rather than retaining paths with user IDs.

### Why doesn't the helper declare PASS by itself?

It only **records traces**; it lacks the semantics to decide correctness. `response:200` might come from `/lab/csp` while inline scripts failed to run; `console:csp` might come from a report-only policy. **PASS can only be determined from a specific scenario together with behavioral assertions and baselines.**

### Don't turn Console events into a rigid default requirement

Console messages have no stable format and can be absent depending on browser/environment. The `category` field is best-effort; CSP tests must include `#safe`/`#unsafe` behavioral assertions. If you want to assert `securitypolicyviolation`, install an allowed observer early enough and inspect directive/disposition rather than exact wording.

## 28. Playwright: CSRF Tests Must Check Side Effects of Both Valid and Invalid POSTs

Append to `browser-tests/evidence.spec.ts` after the Section 27 helper:

```typescript
test("CSRF: valid form updates session note",
  async ({ page }) => {
    const rows = attachEvidence(page);

    const start = await page.goto(`${APP}/lab/start`);
    expect(start?.status()).toBe(200);

    await page.goto(`${APP}/lab/form`);

    const [posted] = await Promise.all([
      page.waitForResponse(response =>
        response.url() === `${APP}/lab/change` &&
        response.request().method() === "POST"),
      page.getByRole("button", {
        name: "Submit valid POST"
      }).click()
    ]);

    expect(posted.status()).toBe(200);

    const state = await page.goto(`${APP}/lab/state`);
    expect(state?.status()).toBe(200);
    const data = await state!.json();
    expect(data.hasLabState).toBe(true);
    expect(data.note).toBe("valid-updated");

    expect(rows.some(row =>
      row.kind === "response" &&
      row.path === "/lab/change" &&
      row.status === 200)).toBe(true);
  }
);

test("CSRF: missing token is rejected and note remains unchanged",
  async ({ page }) => {
    const rows = attachEvidence(page);
    await page.goto(`${APP}/lab/start`);
    await page.goto(`${APP}/lab/form-no-csrf`);

    const [posted] = await Promise.all([
      page.waitForResponse(response =>
        response.url() === `${APP}/lab/change` &&
        response.request().method() === "POST"),
      page.getByRole("button", {
        name: "Submit POST without token"
      }).click()
    ]);

    expect(posted.status()).toBe(403);

    // 403 response is one piece of evidence; state readback is independent
    // proof that the business action did not execute.
    const state = await page.goto(`${APP}/lab/state`);
    const data = await state!.json();
    expect(data.hasLabState).toBe(true);
    expect(data.note).toBe("initial");

    expect(rows.some(row =>
      row.kind === "response" &&
      row.path === "/lab/change" &&
      row.status === 403)).toBe(true);
  }
);
```

**Each test receives an isolated Playwright browser context from the default fixture**, preventing an earlier valid POST from mutating the note seen by the negative test. If you intentionally share a browser context for speed, reset the session note and verify the baseline explicitly.

### All three evidence groups in the CSRF test

| Group | Positive | Negative |
| --- | --- | --- |
| Response | POST `200` | POST `403` |
| Console | No browser policy message needed | No browser policy message needed |
| Behavior | GET state returns `valid-updated` | GET state still returns `initial` |

**Never assert `403` alone**; a controller throwing `403` after writing state would make the test falsely PASS without readback. And if an actual POST was never sent because preflight/CSP stopped it, the test **must not claim CSRF blocked it**.

## 29. Playwright: CSP Must Prove Allowed Script Execution and Disallowed Script Blocking

Continue in the test file:

```typescript
test("CSP enforce: trusted script runs, inline script is blocked",
  async ({ page }) => {
    const rows = attachEvidence(page);
    const document = await page.goto(`${APP}/lab/csp`);

    expect(document?.status()).toBe(200);
    const csp = document!.headers()[
      "content-security-policy"
    ];
    expect(csp).toContain("script-src 'self'");

    await expect(page.locator("#safe"))
      .toHaveText("HAS run");
    await expect(page.locator("#unsafe"))
      .toHaveText("NOT run");

    const scriptResponse = rows.find(row =>
      row.kind === "response" &&
      row.path === "/lab/assets/probe.js");

    expect(scriptResponse).toMatchObject({
      kind: "response", status: 200
    });

    // Console CSP violation is supporting evidence,
    // without forcing exact wording or a fixed message count.
  }
);
```

**The distinction:** Response proves the page received the policy and the external file loaded cleanly. DOM markers prove the allowed script **ran** while the violating inline script **did not**. Console violations serve only as supporting signals. If the document only had `Content-Security-Policy-Report-Only` with no enforced policy, the inline script could execute; the test must verify the exact header name.

### Why not check `pageerror` instead of CSP Console?

A script blocked by CSP may not emit an uncaught JavaScript exception. `page.on("pageerror")` mainly captures runtime exceptions from executing scripts; CSP violations typically show up as Console/security events. Verify headers and behavior first rather than treating zero `pageerror` events as proof of CSP enforcement.

## 30. Playwright: An iframe Returns 200 Yet Refuses to Render

Positive control: document `/lab/frame` **opens directly**. Negative control: the document **does not render when embedded** by `/lab/frame-parent` due to XFO/CSP.

```typescript
test("XFO/CSP: HTML opens directly yet cannot be iframed",
  async ({ page }) => {
    const direct = await page.goto(`${APP}/lab/frame`);
    expect(direct?.status()).toBe(200);
    await expect(page.getByTestId("frame-child"))
      .toBeVisible();

    const rows = attachEvidence(page);
    const childResponseReady = page.waitForResponse(
      response => response.url() === `${APP}/lab/frame`);

    await page.goto(`${APP}/lab/frame-parent`);
    const child = await childResponseReady;
    expect(child.status()).toBe(200);

    const headers = child.headers();
    expect(headers["x-frame-options"]).toBe("DENY");
    expect(headers["content-security-policy"])
      .toContain("frame-ancestors 'none'");

    // Iframe element remains in the parent DOM.
    await expect(page.locator("#blocked-frame"))
      .toHaveCount(1);

    // Yet the child document fails to render inside it.
    await expect(page.frameLocator("#blocked-frame")
      .getByTestId("frame-child"))
      .toHaveCount(0);

    expect(rows.some(row =>
      row.kind === "response" &&
      row.path === "/lab/frame" &&
      row.status === 200)).toBe(true);
  }
);
```

**Accurate conclusion:** the **child's** framing policy prevented rendering in the tested scenario; the `200` response does not contradict that finding. Where the browser logs a Console violation, you gain extra confirmation of the cause. When another parent sets `frame-src 'none'`, the child GET may not happen at all; in that case **attribute the cause to the parent's CSP**, not the child's XFO.

### Why does `frameLocator` work across origins?

Playwright automation can inspect the DOM of a **rendered** iframe even cross-origin, whereas JavaScript inside the parent page remains bound by SOP. Here, the iframe was blocked from rendering, so no child marker exists. Never mistake test-runner visibility for DOM access possessed by the parent web page.

## 31. Playwright: CORS Response Exists Yet Browser Script Cannot Read It

Ensure the Node source server from Section 25 is running and Spring Boot has no CORS allowlist for this origin:

```typescript
test("CORS: GET returns 200 yet cross-origin script cannot read body",
  async ({ page }) => {
    const rows = attachEvidence(page);
    await page.goto(
      "http://127.0.0.1:8081/source.html");

    const actualGetReady = page.waitForResponse(
      response =>
        response.url() === `${APP}/lab/state` &&
        response.request().method() === "GET"
    );

    await page.locator("#probe").click();
    const response = await actualGetReady;
    expect(response.status()).toBe(200);

    // This reflects source page JavaScript behavior,
    // not Playwright's response.body() privilege.
    await expect(page.locator("#result"))
      .toHaveText("Cannot read response");

    expect(rows.some(row =>
      row.kind === "response" &&
      row.path === "/lab/state" &&
      row.status === 200)).toBe(true);
  }
);
```

This is a **cross-origin simple GET** requiring no preflight under the current setup. The browser dispatches the actual GET and receives `200`, yet the source page cannot read JSON due to missing ACAO. Inspect the Console to corroborate CORS without asserting exact error prose.

### Automation testing trap

If test code calls `await response.json()` on Playwright's `Response` object, it **can read the body using automation privileges** even when page `fetch` was blocked by CORS. Therefore **never** use Playwright's `Response.json()` to prove page scripts bypassed CORS. Assert the **UI marker updated by the source script**, as shown above.

### When does the CORS test need adjustment?

If the application already configures global CORS via MVC, a gateway, or Spring Security, the response may carry ACAO and let the script read it — invalidating the negative control's premise. Use an origin **genuinely excluded from the allowlist** in your controlled environment; never alter expected results just to make the test PASS.

## 32. MockMvc: Verifying HTTP Contracts and Unchanged State After CSRF Rejection

MockMvc excels at **isolating server-layer causes**, letting you test the `SecurityFilterChain` with exact sessions and CSRF tokens independent of browser cookie policies or UI code.

Example `EvidenceMvcTest.java` (add `spring-security-test` to test dependencies):

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class EvidenceMvcTest {

    @Autowired
    MockMvc mvc;

    MockHttpSession startedSession() throws Exception {
        MvcResult started = mvc.perform(get("/lab/start"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.note").value("initial"))
            .andReturn();

        return (MockHttpSession)
            started.getRequest().getSession(false);
    }

    @Test
    void csrfMissingBlocksBeforeStateMutation() throws Exception {
        MockHttpSession session = startedSession();

        mvc.perform(post("/lab/change")
                .session(session)
                .param("note", "forged"))
            .andExpect(status().isForbidden());

        mvc.perform(get("/lab/state").session(session))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.hasLabState").value(true))
            .andExpect(jsonPath("$.note").value("initial"));
    }

    @Test
    void csrfValidAllowsSameStateMutation() throws Exception {
        MockHttpSession session = startedSession();

        mvc.perform(post("/lab/change")
                .session(session)
                .with(csrf())
                .param("note", "valid-updated"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.updated").value(true));

        mvc.perform(get("/lab/state").session(session))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.note").value("valid-updated"));
    }
}
```

**Significance:** both tests hit the same state-changing route, varying only the **CSRF token**, and verify both response status and server state. `SecurityMockMvcRequestPostProcessors.csrf()` prepares a valid CSRF request for MockMvc, avoiding mistakes with masked vs. raw tokens in Spring Security 6.x.

### MockMvc cannot replace Playwright for SameSite/CORS

`.session(session)` binds `MockHttpSession` directly at test discretion; it **does not simulate whether a browser sends `JSESSIONID` on a cross-site form POST**. Nor does MockMvc enforce SOP/CORS like browser script execution. Thus a `POST 200` in MockMvc **does not** prove a cross-origin SPA frontend can read the response or pass browser cookie policies.

### A `403` test remains ambiguous without proper controls

If an endpoint is denied authorization by another filter chain, a tokenless test also returns `403`. You need the **positive control** with `.with(csrf())` succeeding and changing state to build confidence that the token was the deciding variable. In multi-chain apps, add assertions or diagnostics verifying which chain matched, or unit tests for filters/handlers when needed.

## 33. MockMvc: Confirming CSP/XFO Headers Without Claiming Browser Rendering

Add these tests to the **same class** from Section 32:

```java
import static org.hamcrest.Matchers.containsString;

@Test
void cspDocumentHasEnforcedScriptPolicy() throws Exception {
    mvc.perform(get("/lab/csp"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("script-src 'self'")))
        .andExpect(content().string(
            containsString("id=\"unsafe\"")));
}

@Test
void deniedFrameHasXfoAndAncestorsRestriction()
        throws Exception {
    mvc.perform(get("/lab/frame"))
        .andExpect(status().isOk())
        .andExpect(header().string(
            "X-Frame-Options", "DENY"))
        .andExpect(header().string(
            "Content-Security-Policy",
            containsString("frame-ancestors 'none'")));
}
```

These are **additional methods inside the Java class that already has imports and the `MockMvc` field**, not a standalone file. They verify Spring Security's **HTTP contract**:

- `/lab/csp` serves an enforced script policy declared by the server.
- `/lab/frame` carries two anti-framing layers.

Yet they **do not prove by themselves** that the browser blocked the inline script, refused to render the iframe, or that a proxy did not inject another CSP. That remains the job of Playwright/DevTools in Sections 29–30.

### Never print `Set-Cookie` lists into test output

Server tests may need to assert cookie **attributes**, never persisting raw cookie/session values in test output. If a failing assertion dumps all response headers, scrub logs before sharing. With real user data, never attach unsanitized HTML bodies or tokens.

## 34. WebFlux/Reactive: Same Evidence Model, Different Server-Side APIs

With Spring Security Reactive, browser rules **stay identical**: CSP scripts, CORS, SameSite, HSTS, and iframes are still enforced by the browser. Only the Java stack changes:

| Servlet | Reactive/WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `CsrfFilter` | `CsrfWebFilter` |
| `HttpServletRequest` | `ServerWebExchange` |
| `HttpSession` | `WebSession` |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| `MockMvc` | `WebTestClient` |
| Servlet filter/controller error handling | Reactive filter/handler error handling |

An **illustrative Reactive lab** configuration for CSP:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveEvidenceSecurity {

    @Bean
    SecurityWebFilterChain evidenceWebFlux(
            ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/lab/**").permitAll()
                .anyExchange().denyAll())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "default-src 'none'; " +
                        "script-src 'self'; " +
                        "frame-ancestors 'none'")))
            .build();
    }
}
```

This is **only an illustrative CSP chain**, not a full WebFlux port of the Servlet lab with session notes and Thymeleaf. In Reactive apps, POSTs with CSRF and state require `WebSession`, `ServerCsrfTokenRequestHandler`, reactive handlers, and matching setup. Never copy `HttpServletRequest` or `MockMvc` into WebFlux.

In a **separate WebFlux project** containing only `spring-boot-starter-webflux` and Spring Security Reactive, add a sample route so tests hit a real endpoint:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveEvidenceController {

    @GetMapping(value = "/lab/csp",
                produces = MediaType.TEXT_HTML_VALUE)
    Mono<String> csp() {
        return Mono.just("""
            <!doctype html><html lang="en">
            <head><meta charset="utf-8"></head>
            <body><p>Reactive CSP evidence</p></body>
            </html>
            """);
    }
}
```

If an application pulls in both Servlet and WebFlux starters, Spring Boot may pick the Servlet stack; verify the lab app actually runs on **Reactive** before writing WebFlux tests.

### `WebTestClient` measures responses; the browser measures enforcement

Example server test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveEvidenceHeaderTest {

    @Autowired
    WebTestClient webTestClient;

    @Test
    void cspHeaderPresentWhenEndpointExists() {
        webTestClient.get()
            .uri("/lab/csp")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueMatches(
                "Content-Security-Policy", ".*script-src 'self'.*");
    }
}
```

This test uses the sample Reactive route and security config above, assuming both are component-scanned and Spring Boot runs on the **WebFlux stack**. End-to-end verification still requires Playwright to prove **scripts actually run or get blocked in the browser**, rather than inferring enforcement from `WebTestClient.expectHeader`.

### WebFlux session and state readback

In WebFlux, `exchange.getSession()` can return a reactive `WebSession` object even when no session has been started yet. Never conclude from "a `WebSession` object exists" that the browser sent an existing session cookie. When measuring markers, distinguish an **already started/existing** session, identifier/cookie presence (without raw logging), and actual stored state. Design read probes to avoid initializing new state just to measure.

## 35. False Positives and False Negatives in HTTP/Browser Testing

**False positive:** a test reports that a defense worked when it did not actually prove that claim.

**False negative:** a test reports a security failure that actually stems from test setup, browser compatibility, or another layer.

| Scenario | Risk type | How to fix the test |
| --- | --- | --- |
| POST always returns 403 due to authorization; test marks CSRF PASS | False positive | Add valid-token POST + state readback |
| CSP script fails to run due to 404; test marks CSP PASS | False positive | Include a trusted script that genuinely runs |
| Blank iframe caused by parent `frame-src 'none'`; test marks child XFO PASS | False positive | Check for actual child GET and Response Headers |
| Cookie was never stored; test claims SameSite blocked it | False positive | Verify cookie jar and same-site positive control |
| CORS fetch rejects; test concludes server never wrote data | False positive | Inspect actual request and server state |
| Playwright reads JSON response; test claims page JS bypassed CORS | False positive | Assert page JS/DOM marker instead |
| Report-only logs CSP violation; test says script was blocked | False positive | Inspect exact header name and DOM execution |
| Browser auto-upgrades via HSTS; test thinks server sent HTTP 301 | False positive | Distinguish internal upgrade from redirect chain |
| Browser serves stale cached HTML; test thinks app sent wrong CSP | False negative | Fetch fresh HTTP 200 and check cache headers |
| Extension blocks script; test blames server CSP | False positive | Use a clean profile and inspect effective policy |
| `iframe.onload` fires despite block; test marks framing PASS | False positive | Check child DOM/frame rendering |
| `SecurityError` on parent reading cross-origin DOM; test calls iframe blocked | False positive | Separate SOP from framing |
| Firewall test URL normalized by browser before sending | Inconclusive | Run raw HTTP test in lab + check server filter metrics |
| Console lacks CSP report; test marks CSP FAIL | False negative | Rely on response policy + browser behavior + Console when present |

### Decision rule when evidence conflicts

When Response, Console, and Behavior disagree:

1. Verify all three belong to **the same request, document, and navigation**.
2. Check for interfering **redirects**, service workers, caches, preflights, or retries.
3. Check whether browser automation privileges bypassed SOP/CORS unavailable to page scripts.
4. Check whether "behavior did not happen" resulted from an unrelated error (404/MIME/JS exception).
5. If still indistinguishable, record **INCONCLUSIVE** and specify the follow-up measurement needed; never guess-edit security configs.

## 36. Writing Concise Yet Verifiable Evidence Reports

A solid security report normally includes:

| Field | What to record |
| --- | --- |
| **Test ID / scenario name** | e.g., `CSRF-NEGATIVE-POST-01` |
| **Hypothesis** | POST without token is blocked by CSRF; state stays unchanged |
| **Environment** | Browser/version, Spring Security/Spring Boot version, local/staging, proxy |
| **Source and target** | Source origin, target route, method, request type, no secrets |
| **Baseline setup** | Session marker verified, CSRF enabled, initial state `initial` |
| **Positive control** | POST with valid token returns 200 and updates state |
| **Request/Response** | Actual POST 403, relevant headers, cookie/token presence |
| **Console** | "Not applicable" or violation category; never paste raw URLs/tokens |
| **Behavior** | GET state stays `initial` after negative POST |
| **Verdict** | PASS/FAIL/INCONCLUSIVE + conclusion scope |
| **Limitations** | Browser X only / Servlet only / no proxy / single-node only |

### Copyable report template

```text
TEST_ID: CSRF-NEGATIVE-POST-01
SCOPE: Spring Security Servlet lab, endpoint /lab/change
HYPOTHESIS: POST without CSRF token is rejected without mutation
BROWSER: Chromium (record exact version when executed)
SOURCE_ORIGIN: http://localhost:8080
TARGET: POST /lab/change
BASELINE_STATE: note=initial, session-present=true
POSITIVE_CONTROL: POST with valid token -> 200; note changed
NEGATIVE_REQUEST: POST without token -> actual request observed
RESPONSE: 403 Forbidden; security chain confirmed by test setup
CONSOLE: Not required for server-side CSRF decision
BEHAVIOR: note remains initial after negative POST
RESULT: PASS within this controlled scenario
LIMITS: No reverse proxy or reactive stack in this run
SENSITIVE_DATA: No raw cookies, tokens or Authorization captured
```

**This is an expected-output template**, not a claim that the lab ran in STEP 4. When actually executed, record observed browser/versions and timestamps, and never leave "PASS" unfilled with real evidence.

### Do not retain raw HARs or console dumps indefinitely

HARs can hold `Authorization`, session cookies, CSRF tokens, request bodies, user IDs, and personal response data. If an internal bug report truly requires a HAR, scrub and manually audit sensitive fields before sharing. Every log and test artifact needs clear access scope, retention period, and ownership.

### Correlation IDs are strictly for tracing

To link an HTTP request to server metrics/logs, you may use a **non-secret request correlation ID** generated by the server or internal protocol. It is **not a session ID**, grants no data access, and must never act as an authentication token. If any trace ID might contain personal info, sanitize it before sharing.

## 37. Hands-On Exercises with PASS Criteria

### Exercise A — Why is POST 403 insufficient to prove CSRF?

Run both `/lab/form` and `/lab/form-no-csrf` against the same Spring Security setup, each starting from session marker `initial`.

**PASS:** record actual POST status, hidden `_csrf` presence/absence (never the value), post-POST GET state, and a positive control. Never conclude from `403` alone.

### Exercise B — A CSRF failure that produces no Console violation

Submit a tokenless POST from a top-level form. Open Console and Network.

**PASS:** verify the POST was sent, the server returned `403`, and state stayed unchanged. If Console shows no CSP/CORS violation, mark "N/A" for Console evidence. Never interpret silence as "the browser did not send the request."

### Exercise C — CSP logs a violation while the trusted script still runs

Open `/lab/csp` and inspect the CSP header, GET `/lab/assets/probe.js`, `#safe`, and `#unsafe`.

**PASS:** the trusted external script executes and the violating inline script does not; Console may report a CSP violation. Separate the resource's HTTP 200 from execution rights.

### Exercise D — Report-Only does not block by itself

In a controlled lab copy, replace the **enforced CSP** with **`Content-Security-Policy-Report-Only`** using the same `script-src`.

**PASS:** distinguish the `disposition=report` warning from behavior where the inline script **can still run**; never label it "blocked" merely because Console logged a violation.

### Exercise E — An iframe is blocked despite HTTP 200 on the child

Open `/lab/frame` directly, then open `/lab/frame-parent`.

**PASS:** the direct document renders; inside the iframe the child receives `200` and XFO/CSP deny headers yet **does not render**. Explicitly note that the iframe element itself remains in the parent DOM.

### Exercise F — Parent blocks before hitting the network

In a test copy of the parent, add CSP `frame-src 'none'` and compare Network before vs. after.

**PASS:** if the child GET is not sent, attribute blocking to the **parent CSP**; never blame child `frame-ancestors` when no child response occurred.

### Exercise G — Cross-origin GET returns 200 yet scripts cannot read it

Start the static Node source server on 8081 and click the CORS GET button.

**PASS:** Network captures actual GET `/lab/state` and `200` if processed by the server; source script reports unreadable response and Console logs CORS. Explain why Playwright's `response.json()` does not reflect page-script permissions.

### Exercise H — Preflight is not the actual POST

In a test backend with controlled CORS policy, trigger a cross-origin POST with `Content-Type: application/json` and a custom header requiring preflight.

**PASS:** log OPTIONS and actual POST separately; when preflight fails, never claim CSRF rejected an actual POST that was never sent.

### Exercise I — SameSite: cookie stored yet not sent

Using a test HTTPS hostname you own, issue an appropriately scoped Lax/Strict cookie and test both a same-site positive request and a cross-site iframe/fetch.

**PASS:** distinguish `Set-Cookie`, cookie jar storage, and actual Request Cookies; verify the server-side session marker. Never log raw cookies or conclude from one warning.

### Exercise J — HSTS and internal upgrades

In an HTTPS lab with a valid certificate, visit a host serving HSTS, then attempt an HTTP navigation within the policy-primed context.

**PASS:** prove whether the HTTPS switch came from browser HSTS or a server redirect/HTTPS-First, without confusing an internal upgrade for a server `301`/`302`.

### Exercise K — StrictHttpFirewall and controller invocation

In the authorized Servlet lab, test one valid URL and one URL configured to be rejected by the firewall; use server metrics or a test double to verify controller invocation.

**PASS:** rejected requests never invoke the controller while valid routes succeed; record the actual configured status without assuming "always 400."

### Exercise L — Sessions across login and logout

In a lab app with mock authentication, inspect POSTs across login/logout where the CSRF token may rotate.

**PASS:** separate request cookie/session, expected/actual CSRF token, security chain, and post-POST state; never blindly relax SameSite if cookies were already sent properly.

### Exercise M — Missing evidence channel

Run a case producing a Console CSP warning where no HTTP violation report arrives due to browser privacy settings.

**PASS:** recognize report delivery as best-effort; evaluate using the CSP header and DOM outcome rather than marking FAIL simply because the report endpoint saw no POST.

### Exercise N — Multi-browser consistency

Repeat CSRF/CSP/iframe/CORS checks across Chromium, Firefox, and WebKit where supported; record versions and browser policies.

**PASS:** avoid asserting exact Console wording; keep response/behavior assertions consistent and document third-party cookie or Console differences.

### Exercise O — Reproducible, zero-leak report

Write a report following Section 36 for two PASS cases and one INCONCLUSIVE case containing only source origin, route template, method, status, policy type, and dummy markers.

**PASS:** the report includes hypothesis, controls, evidence, verdict, and limits, with **no** cookies, CSRF tokens, access tokens, or raw HAR dumps.

## 38. Self-Check Questions

1. Why is `403 Forbidden` insufficient by itself to prove CSRF works?
2. Why can a negative test that always receives `403` be a false positive?
3. What distinct questions do Response, Console, and Behavior each answer?
4. When is writing "Not applicable" in the Console column legitimate?
5. When can the browser block a request without any HTTP response from the target server?
6. At which step does `Set-Cookie` differ from Request Cookies?
7. How do you prove the browser stored a cookie yet omitted it on the actual request?
8. Do `401`, `403`, or `400` uniquely identify which Spring Security filter failed?
9. Why must you inspect the redirect chain as well as the final document response?
10. Does `Content-Security-Policy-Report-Only` block inline scripts?
11. Why might a script resource returning HTTP 200 still fail to execute?
12. Which two directions do CSP `frame-ancestors` and `frame-src` control?
13. Why does the iframe element staying in the parent DOM not prove the child rendered?
14. Why is `iframe.onload` insufficient proof that framing succeeded?
15. Why might a `SecurityError` when a parent reads an iframe DOM simply indicate SOP?
16. Can CORS forbid JavaScript from reading a `200` response?
17. Why does a CORS failure not prove an unsafe POST avoided server side effects?
18. How does a preflight `OPTIONS` differ from an actual `POST`?
19. Does `credentials: "include"` force the browser to send a cookie blocked by SameSite?
20. Why don't `Sec-Fetch-Site` or `Origin` appear on every request?
21. How does an HSTS internal upgrade differ from a server-side HTTP 301/302 redirect?
22. Why does seeing a final `https://` URL alone not prove HSTS caused it?
23. Does an HTTP firewall rejecting an unusual URL always return 400?
24. Why might testing raw malformed URLs from a browser differ from what reaches the firewall?
25. Can `MockMvc` simulate a browser's CORS, SOP, or third-party cookie rules?
26. Why does Playwright reading a response body not prove page scripts bypassed CORS?
27. `WebTestClient` serves Reactive apps, so what still requires browser testing?
28. When should a test conclude INCONCLUSIVE rather than PASS or FAIL?
29. Why shouldn't CSP network report counts be mandatory CI assertions?
30. Which metadata should a security bug report keep, and what must it strip?
31. Why do you need a clean browser profile when testing CSP and cookies?
32. If the app emits headers different from what the browser receives via CDN, which is the final evidence source?
33. Why is reading GET state with `getSession(false)` better than creating a new session when measuring SameSite?
34. How might a valid post-login POST fail due to CSRF token rotation?
35. To conclude "CSP `script-src` enforces properly," what positive and negative controls are needed?

## 39. Response–Console–Behavior Acceptance Checklist

| Item | PASS condition |
| --- | --- |
| Test authorization | Only authorized lab/staging systems tested, with dummy data |
| Hypothesis | Explicit statement of the protective policy under test |
| Scenario | Source origin, target route, method, and navigation/fetch type recorded |
| Baseline | Session/state and preconditions verified |
| Positive control | Valid action genuinely succeeds |
| Negative control | Policy-violating action is rejected by the intended mechanism |
| HTTP actual request | Preflight separated from actual request; GET/POST and iframe/navigation distinguished |
| HTTP status | Status read from real response, never inferred from `(blocked)` |
| Response headers | CSP/XFO/CORS/HSTS/cookie/cache inspected per defense |
| Redirect chain | Every hop and the final document inspected |
| Request Cookies | Presence/absence recorded only, never raw values |
| Cookie storage | `Set-Cookie`, cookie jar, and Request Cookies checked separately |
| Console | Useful error category/directive/disposition noted without copying sensitive URLs |
| Console absence | Silence never turned into a PASS verdict |
| CSP enforce | Allowed script runs; policy-violating script does not |
| CSP report-only | Script never claimed blocked solely from report-only warnings |
| Frame | Verified whether child actually rendered, not just HTTP 200 |
| CORS | Measured **page-script** read access, not automation privileges |
| CSRF | Missing token is rejected **and** causes zero side effects |
| HSTS | Internal upgrades distinguished from redirects; real HTTPS verified |
| Session | State readback avoids creating new sessions spuriously |
| Firewall | Confirmed whether request reached the controller per setup |
| Network failure | No HTTP status fabricated when request was unsent or got no response |
| Cache | Cached/service-worker/bfcache responses not mistaken for fresh ones |
| Security chain | Correct matcher/order/filter verified before assigning cause |
| Proxy/CDN | Browser receives intended final headers with no unexpected CSP/redirects |
| Browser/version | Environment and privacy/extension policies recorded when relevant |
| Automation | Response, Console, DOM, and state measured independently |
| Verdict | Evidence-backed PASS / FAIL / INCONCLUSIVE with explicit limits |
| Report | Reproducible without leaking secrets, PII, or raw HARs |

**Remember:** **Response tells what server and browser exchanged; Console tells what the browser warned about or refused; Behavior proves what action actually occurred or was prevented.** No single source suffices for every scenario. Choose evidence aligned with the threat model, always include valid and violating controls, cross-check the actual request against server state or the DOM, and only then issue PASS, FAIL, or INCONCLUSIVE.

## 40. References and Scope

- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): request tokens, `CsrfFilter`, MockMvc, and CSRF scenarios.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): CSP, XFO, HSTS, and defensive headers in Servlet stacks.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): equivalent security headers in WebFlux.
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS handling with the filter chain and preflights.
- [Spring Security — HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html): `StrictHttpFirewall` and request validation.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): CORS responses, preflights, and script readability rules.
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy): enforced policies, directives, and reporting.
- [MDN — CSP `frame-ancestors`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): protecting child pages against unauthorized embedding.
- [MDN — `X-Frame-Options`](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options): `DENY`, `SAMEORIGIN`, and XFO limitations.
- [MDN — HTTP cookies / SameSite](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): cookie scope, `SameSite`, `Secure`, `HttpOnly`.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): HSTS and HTTPS.
- [MDN — SecurityPolicyViolationEvent](https://developer.mozilla.org/en-US/docs/Web/API/SecurityPolicyViolationEvent): CSP violation/disposition metadata.
- [Playwright — Network](https://playwright.dev/docs/network): request/response events and network assertions.
- [Playwright — Frames](https://playwright.dev/docs/frames): browser automation with frame locators.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): defense-in-depth for unsafe requests.
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): policy design and anti-patterns.

**Scope:** these Servlet/Reactive, Java, HTML, JavaScript, and Playwright examples are **educational labs**, not drop-in production configurations. For real deployments, verify exact Spring Security/Spring Boot/browser versions, actual filter chains, redirects/proxies/caches, and data policies. Completing STEP 4 here only means the Markdown lesson was written and technically reviewed; **it does not mean builds or integration tests ran, or that deeper Content QA in later steps is complete.**
