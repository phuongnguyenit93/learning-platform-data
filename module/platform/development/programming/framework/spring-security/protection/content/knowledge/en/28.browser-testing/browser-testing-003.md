# Testing Cross-Site Form Submission in an Isolated Test Environment

An HTML form on a cross-origin page can still instruct the browser to send a `POST` to your Spring Security application. **The Same-Origin Policy (SOP) does not block form navigation merely because the origin differs**, and **CORS is not a CSRF defense**: a plain HTML form does not call `fetch`, does not need JavaScript to read the response, and normally sends no CORS preflight. This is why applications relying on session cookies must verify their CSRF defenses even after restricting CORS.

This lesson belongs to the **Browser Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module focuses on HTTP and browser defenses in Spring Security—from CSRF, CORS, security headers, CSP, and HSTS to the HTTP firewall and session protection—across both Servlet and Reactive stacks, combining web attack scenario testing with deployment conflict diagnostics. Here we build a **fully local lab using no real accounts or external services**, with a **Spring Security Servlet 6.x** backend, a legitimate form page, a cross-origin form page, and verification steps using DevTools, MockMvc, and Playwright.

**After this lesson, you will be able to:**

- Explain why cross-origin forms can send requests without CORS.
- Distinguish **same-origin**, **cross-origin yet same-site**, and **cross-site**, especially when cookies use `SameSite=Lax`.
- Build an isolated test page to verify `CsrfFilter` blocks state changes before the controller runs.
- Inspect the actual `POST`, request `Cookie`, `Origin`, `Sec-Fetch-Site`, form body, `403` response, and post-request state.
- Compare a form carrying a token against forms missing or carrying an invalid token, and confirm zero side effects on rejection.
- Separate CSRF, SameSite, CORS, CSP, session, and authorization failures without disabling defense layers.

## 1. The threat to test: another site submitting a form to an authenticated app

Suppose the browser has visited a web application and holds a login session cookie:

```http
Cookie: JSESSIONID=<secret-session>
```

The application provides an email-change form at `POST /account/email`. Without CSRF checks, another page could craft a form whose `action` points to that endpoint:

```html
<form action="https://app.example.test/account/email"
      method="post">
  <input type="hidden" name="email" value="changed@example.test">
  <button type="submit">Submit request</button>
</form>
```

When a user triggers the form, the browser can send the **request to the application's origin**. If the authentication cookie is sent under cookie policy and the server lacks appropriate protection, the action can execute under the user's identity. The source page never needs to read the response to cause a side effect.

With Spring Security configured properly, `CsrfFilter` also requires a **valid token explicitly submitted by the client**, typically as a hidden `_csrf` field or an HTTP header. A form arriving from a page without the matching token is rejected—normally with **HTTP `403 Forbidden`**—before the controller method runs.

**Ethical testing boundary:** run the examples below only on machines or test environments you control. Never point test forms at third-party websites, never use real users' cookies or accounts, and never harvest session IDs or CSRF tokens outside the lab.

## 2. How cross-origin forms differ from cross-origin `fetch`

An action from `http://localhost:8081` toward `http://localhost:8080` can be initiated in multiple ways:

| Mechanism | What does the browser normally do? | Can source-page JavaScript read the response? |
| --- | --- | --- |
| `<form method="post" action="...">` with `application/x-www-form-urlencoded` | **Sends a form navigation**; no standard CORS preflight required | No Fetch `Response` object; source script cannot read the cross-origin target DOM |
| `<form method="post" enctype="multipart/form-data">` | Sends a form navigation with multipart body | Still restricted by SOP from reading the target page |
| `<form method="post" enctype="text/plain">` | Sends a form navigation with text body | Does not imply the server accepts that body type |
| `fetch(..., {method:"POST", headers:{"Content-Type":"application/json"}})` | Cross-origin requests typically require **CORS preflight** | Readable only if CORS allows |
| `fetch(..., {method:"POST", body: new URLSearchParams(...)})` | Can be a **preflightless** CORS simple request if no non-safelisted headers are added | Browser still controls whether script may read the response |
| `<a href="...">` or `GET` form | Top-level navigation; no CORS required to open the page | GET must not mutate state |

**No preflight does not mean no security policies.** Browsers still enforce CSP `form-action`, cookie `SameSite`, mixed-content/TLS rules, navigation restrictions, and other checks. Servers can also inspect `Origin`/Fetch Metadata or reject requests. However, you cannot design CSRF protection on the assumption that "CORS will block forms."

### A form can open the response page without letting source script read it

When a form uses `target="_blank"`, the browser can open a new tab displaying the target application's response. That is **navigation**, not permission for JavaScript on the source page to read the cross-origin tab's DOM. The user may see the target page; scripts on the source origin still cannot read its contents. **Backend side effects may already have occurred even when script cannot read the outcome.**

## 3. Origin and site: distinguish them before interpreting cookies

**Origin = scheme + hostname + port.** Site, under schemeful same-site, generally evaluates scheme and registrable domain; ports do not change the site.

| Form-hosting page | Target form endpoint | Relationship | What to watch |
| --- | --- | --- | --- |
| `http://localhost:8080` | `http://localhost:8080` | Same-origin | Legitimate form can render the token |
| `http://localhost:8081` | `http://localhost:8080` | **Cross-origin yet usually same-site** | `SameSite=Lax` cookies may still be sent |
| `http://127.0.0.1:8081` | `http://localhost:8080` | Cross-origin, usually **cross-site** | Lax cookies are typically blocked on cross-site POST |
| `https://sub.example.test` | `https://api.example.test` | Cross-origin yet same site `https://example.test` | Do not trust every subdomain by default |
| `https://other.test` | `https://api.example.test` | Cross-site | Both cookie policies and CSRF need evaluation |

In a local lab, `localhost` and `127.0.0.1` reach the same machine, yet browsers **do not treat them as the same hostname**. A host-only cookie for `localhost` does not become a cookie for `127.0.0.1`. At the same time, cookies **are not partitioned by port**: a `localhost` cookie can be sent to both ports 8080 and 8081 if cookie policies permit.

For a **cross-site top-level POST**, an explicitly set `SameSite=Lax` cookie is normally **not** sent. Yet for a form from **same-site cross-origin** (`localhost:8081` → `localhost:8080`), a Lax cookie may be sent. That is why testing across two ports is useful to prove **CSRF protection remains necessary even with `SameSite` cookies enabled**.

**Do not treat HTTP localhost results as final proof for HTTPS production**: browsers apply special loopback handling, `Secure`, third-party cookie controls, HSTS, and TLS rules. Later sections show how to test with HTTPS and dedicated test hostnames when needed.

## 4. Lab architecture: legitimate page, form-sender page, and state-checking server

We build **two servers** and three page URLs:

| Role | URL | Purpose |
| --- | --- | --- |
| Test app (target) | `http://localhost:8080/lab/account` | Legitimate form carrying a Spring Security-issued CSRF token |
| Test state read API | `http://localhost:8080/lab/state` | Reads the dummy email in the test session |
| State mutation API | `http://localhost:8080/lab/email` | `POST`-only, requires valid CSRF |
| Cross-origin, same-site form page | `http://localhost:8081/attack.html` | Tokenless form POST targeting port 8080 |
| Cross-origin, cross-site-by-host form page | `http://127.0.0.1:8081/attack.html` | Same form POST, where Lax cookies may be blocked |

```mermaid
flowchart TD
    V["Browser: localhost:8080/lab/account"] -->|"Valid POST + masked _csrf + session"| S["Spring Boot localhost:8080"]
    A["Browser: localhost:8081/attack.html"] -->|"Tokenless form POST; same-site"| S
    X["Browser: 127.0.0.1:8081/attack.html"] -->|"Tokenless form POST; cross-site"| S
    S --> C["CsrfFilter"]
    C -->|"Valid token"| U["Controller updates DUMMY email in session"]
    C -->|"Missing/wrong token"| D["403; controller does not run"]
    U --> R["GET /lab/state to verify side effect"]
    D --> R
```

We store a dummy email in the session such as `initial@lab.test` and `safe@lab.test`, sending no real emails and creating no real accounts. In a production application, an email-change endpoint must enforce authentication, authorization, validation, and often re-authentication. In the lab, the endpoints intentionally use `permitAll()` **to isolate CSRF**, while `CsrfFilter` still inspects every `POST`.

### Why not use a global counter?

For cross-origin forms, you need to distinguish a **browser holding an active session** from one that fails to send cookies. Therefore the lab stores the dummy email in **`HttpSession`**. If a cross-site POST omits cookies, creating a brand-new session or getting rejected leaves the target browser session's email untouched. Inspecting the legitimate page's own session yields unambiguous side-effect evidence.

### Safety boundaries

- Use only loopback `127.0.0.1`/`localhost`; never expose ports to the internet.
- Use tokenless test forms to verify defenses—**never** simulate stealing cookies or tokens.
- Never alter CSRF settings on real systems just to create an exploitable scenario.
- Never store HAR files containing session IDs; redact all cookies/tokens before sharing DevTools screenshots.
- Run in a clean browser profile/test context, never a profile holding real logins.

## 5. Spring Boot Servlet: keep CSRF enabled, isolate authorization for the lab

Use Spring Boot 3.x, Spring Security Servlet 6.x, Java 17+, and these dependencies:

```text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-thymeleaf
spring-boot-starter-test          (test scope)
spring-security-test             (test scope)
```

Create `LabSecurityConfiguration.java`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;

@Configuration
public class LabSecurityConfiguration {

    @Bean
    SecurityFilterChain labChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                // LAB ONLY: skip login to isolate CSRF behavior.
                .anyRequest().permitAll())
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    new HttpSessionCsrfTokenRepository())
                .csrfTokenRequestHandler(
                    new XorCsrfTokenRequestAttributeHandler()));

        // Intentionally omit cors() in the basic lab.
        // Goal: observe form navigation independently of
        // CORS, without relying on CORS as CSRF protection.
        return http.build();
    }
}
```

`HttpSessionCsrfTokenRepository` stores the **expected raw token** in the session. `XorCsrfTokenRequestAttributeHandler` exposes masked tokens to legitimate forms and resolves client-submitted tokens before `CsrfFilter` compares them, helping mitigate BREACH risks when tokens appear in compressed HTML.

Do not confuse `permitAll()` with disabling CSRF. Under the default matcher, `POST /lab/email` still requires a token. For safe methods like `GET`, `HEAD`, `OPTIONS`, and `TRACE`, `CsrfFilter` normally does not require a token; hence the lab **never uses GET to update data**.

In the basic lab, omitting CORS cleanly separates two concepts: **form navigations can be sent cross-origin** and **browsers do not grant scripts read access to cross-origin responses**. If an environment enables `CorsFilter` or server-side origin checks, forms may be rejected at a different layer; that is a **server-side** defense, not proof that SOP blocks form submission on its own.

`application.properties` for the local HTTP backend:

```properties
server.port=8080
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.same-site=lax
```

This is a local lab configuration. Production should use HTTPS and `Secure`, `HttpOnly`, and `SameSite` settings chosen per threat model, alongside proper session fixation and logout handling. Never disable `HttpOnly` on `JSESSIONID` to let JavaScript read the session cookie.

## 6. Controller: only a valid POST updates the dummy session email

Create `LabAccountController.java`:

```java
import jakarta.servlet.http.HttpSession;
import java.util.Map;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseBody;

@Controller
@RequestMapping("/lab")
public class LabAccountController {

    private static final String EMAIL_KEY = "LAB_TEST_EMAIL";
    private static final String INITIAL_EMAIL = "initial@lab.test";

    private String currentEmail(HttpSession session) {
        Object value = session.getAttribute(EMAIL_KEY);
        return value instanceof String text ? text : INITIAL_EMAIL;
    }

    @GetMapping("/account")
    String account(HttpSession session, Model model) {
        model.addAttribute("currentEmail", currentEmail(session));
        return "lab-account";
    }

    @GetMapping("/state")
    @ResponseBody
    Map<String, String> state(HttpSession session) {
        return Map.of("email", currentEmail(session));
    }

    @PostMapping("/email")
    String updateEmail(
            @RequestParam("email") String email,
            HttpSession session) {
        // Local lab only; never send mail or update real users.
        if (email.length() > 100 || !email.endsWith("@lab.test")) {
            throw new IllegalArgumentException(
                "Only use dummy addresses under @lab.test");
        }

        session.setAttribute(EMAIL_KEY, email);
        return "redirect:/lab/account";
    }
}
```

The controller exposes only `POST /lab/email` for writes. `GET /lab/email?email=...` is not mapped for updates, so no GET handler exists for that action. `GET /lab/state` is **read-only**, used to prove forged requests leave no side effect.

**This is not a production controller:** it intentionally omits authentication/authorization to isolate CSRF, uses trivial demo email validation, and stores state in `HttpSession`. Real apps require validation, account ownership checks, proper error handling, CSRF protection, and often re-authentication before changing an email address.

### Why keep the side effect inside the controller?

In Spring Security Servlet, requests pass through the filter chain before reaching the controller. If `CsrfFilter` rejects a `POST` lacking a valid token, `updateEmail()` **does not execute** and the session attribute stays unchanged. That is stronger evidence than checking `403` alone: if a filter or security chain is misconfigured, a request might unexpectedly reach the controller.

### Why use `HttpSession` instead of a static field?

Each test user has an independent session. If the browser omits `JSESSIONID` on a cross-site POST, the server must not treat it as the same session state shown on the legitimate page. Here the controller mutates only the email of **the session bound to the incoming request**, and `CsrfFilter` must block execution before any mutation happens.

## 7. Same-origin legitimate form page: Thymeleaf receives the CSRF token

Create `src/main/resources/templates/lab-account.html`:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="utf-8">
  <title>Lab — same-origin form with CSRF</title>
</head>
<body>
  <h1>DUMMY Account Page</h1>
  <p>Current value:
    <strong data-testid="current-email"
            th:text="${currentEmail}">initial@lab.test</strong>
  </p>

  <!-- Use a fixed root-context action for the lab. -->
  <form action="/lab/email" method="post">
    <label for="email">New dummy email</label>
    <input id="email" name="email" type="email"
           value="safe@lab.test" required>

    <!-- Request attribute _csrf holds CsrfToken. -->
    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">

    <button type="submit">Save fake email</button>
  </form>

  <p><a href="/lab/state">Read JSON state of this session</a></p>
</body>
</html>
```

When the browser opens `http://localhost:8080/lab/account`, the template reads `_csrf.token`. With `HttpSessionCsrfTokenRepository`, Spring Security can generate and store the expected raw token in the session. With `XorCsrfTokenRequestAttributeHandler`, the hidden field receives the **masked token**:

```html
<!-- Rendered HTML: shape example, not a real token -->
<input type="hidden" name="_csrf" value="<masked-token>">
```

`POST /lab/email` submits `_csrf` alongside `email`. The request handler unmasks the token back to the raw token so `CsrfFilter` can compare it against the expected token in the session. The browser also sends `JSESSIONID` if cookie policy allows.

**Expected result:** submitting the legitimate form updates the dummy email to `safe@lab.test` (or whatever you entered), the controller redirects back to `/lab/account`, and the page displays the new value.

### Why use `action` instead of `th:action` in this example?

Some Thymeleaf/Spring MVC integrations **automatically insert a CSRF hidden field** when using `th:action` via `RequestDataValueProcessor`. Because the lab renders the hidden field explicitly, it uses plain `action` to avoid accidentally emitting two duplicate token fields. In real projects with a non-root context path, use framework-generated URIs for proper path resolution and choose **one** consistent mechanism to emit the CSRF field; never rely on hard-coded lab URLs.

### The masked token is not a fresh raw token on every page load

Two loads of `/lab/account` can display two different masked strings that both resolve back to the same underlying raw token in the session. Never compare HTML strings to conclude the server rotated the CSRF token. To test token lifecycle across login/logout, inspect the repository and session state separately.

## 8. Cross-origin form-sender page: no CSRF token

Create `attack.html` for the **local static server on port 8081**—do not place this file inside the port 8080 backend. The test page intentionally contains only dummy data fields, **no** `_csrf`, and makes no attempt to access the target app's token.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Lab — cross-origin form submission</title>
</head>
<body>
  <h1>Cross-origin source page — lab use only</h1>
  <p>Current origin: <output id="origin"></output></p>
  <p>Target: <code>http://localhost:8080/lab/email</code></p>

  <form id="cross-post"
        method="post"
        action="http://localhost:8080/lab/email"
        target="_blank"
        enctype="application/x-www-form-urlencoded">
    <input type="hidden" name="email" value="changed@lab.test">
    <!-- Intentionally omit _csrf input. -->
    <button type="submit">Submit cross-origin POST (no token)</button>
  </form>

  <form id="cross-plain"
        method="post"
        action="http://localhost:8080/lab/email"
        target="_blank"
        enctype="text/plain">
    <input type="hidden" name="email" value="changed@lab.test">
    <button type="submit">Submit text/plain POST (no token)</button>
  </form>

  <p>
    <a href="http://localhost:8080/lab/email?email=changed@lab.test"
       target="_blank" rel="noopener">
      Try GET against POST-only action
    </a>
  </p>

  <script>
    document.querySelector("#origin").textContent = location.origin;
  </script>
</body>
</html>
```

**Test objective:** a `<form method="post">` causes the browser to send an actual POST to another origin **without any `fetch` call or OPTIONS preflight**. Because the CSRF token is missing, Spring Security must reject it and the controller must not modify the test session's email.

`target="_blank"` keeps the source page open so you can continue testing; the target tab may show the server's `403` error page. The source page gains no JavaScript read access to the target page across origins. Never equate "opened a response tab" with SOP granting cross-origin read permission.

`text/plain` can also be sent by an HTML form without a CORS preflight. However, **the server may not bind `@RequestParam` from `text/plain`**. Submissions from that form may be rejected by both CSRF and endpoint content-type handling; it is a supplementary check, not a way to "bypass CSRF" or proof that an API accepts `text/plain` forms.

### Manual testing must stay in the same browser context

To simulate a user with an active session, open both the legitimate page and the test source page in the **same browser profile/context**, on different origins. Opening the form page in a completely separate Incognito window prevents sharing the legitimate page's session cookie; that tests a **different** scenario (missing cookie) and no longer models a browser with an active session.

## 9. Serving the form-sender page on port 8081

Do not open `attack.html` via `file://`, because browsers may treat local files as an opaque origin or send `Origin: null`, muddying your results. Use a small HTTP server on loopback.

In a separate lab folder:

```text
cross-site-form-lab/
  attacker-server.mjs
  attack.html
```

`attacker-server.mjs` using built-in Node.js:

```javascript
import http from "node:http";
import { readFile } from "node:fs/promises";

const html = await readFile(new URL("./attack.html", import.meta.url));

http.createServer((request, response) => {
  if (request.method !== "GET" ||
      request.url !== "/attack.html") {
    response.writeHead(404, {
      "Content-Type": "text/plain; charset=utf-8"
    });
    response.end("Not found");
    return;
  }

  response.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store",
    "X-Content-Type-Options": "nosniff"
  });
  response.end(html);
}).listen(8081, "127.0.0.1", () => {
  process.stdout.write("Form test page on loopback port 8081\n");
});
```

Run in the folder containing both files:

```bash
node attacker-server.mjs
```

Open these URLs in the same browser context:

```text
http://localhost:8080/lab/account
http://localhost:8081/attack.html
http://127.0.0.1:8081/attack.html
```

**IPv4/IPv6 note:** this Node server binds only to `127.0.0.1`. Some environments prefer IPv6 `::1` when resolving `localhost`; if `http://localhost:8081` fails to load, adjust your lab listener/host mapping. Never bind a test server to all LAN or internet interfaces just to work around a hostname resolution issue.

### Why open the same page under two hostnames?

`localhost:8081` and `127.0.0.1:8081` let you vary the **site context** of the form page while keeping body, method, and target endpoint identical. If the browser treats `127.0.0.1` as cross-site relative to the `localhost` API, `SameSite=Lax` can prevent the browser from **sending the session cookie on the cross-site POST**. That outcome must be analyzed separately from `CsrfFilter` rejecting a missing token.

## 10. Manual walkthrough from a clean session

Use a **dedicated test browser profile**, open DevTools → Network, enable **Preserve log**, and select **All** so form navigations are visible alongside Fetch/XHR. Inspect each request/response before moving to the next step.

### Step 1 — open the legitimate form to create a session and token

Open:

```text
http://localhost:8080/lab/account
```

Verify:

- The browser receives a `200` page containing the hidden `_csrf` input (redact actual values in screenshots).
- The response may emit `Set-Cookie: JSESSIONID=...`; Application/Storage cookie jar shows the session cookie.
- `JSESSIONID` is flagged `HttpOnly` per lab config.
- `SameSite=Lax` is set explicitly; DevTools displays the attribute in the cookie jar.

Simply accessing `_csrf.token` during template rendering can materialize the token in the session. Do not assume the cookie was already sent on the **first GET request**; the server may have just created it, so it appears on the **next request**.

### Step 2 — submit the legitimate form

Enter `safe@lab.test` and click "Save fake email". The form POST sends:

```http
POST /lab/email HTTP/1.1
Host: localhost:8080
Cookie: JSESSIONID=<redacted-session>
Content-Type: application/x-www-form-urlencoded

email=safe%40lab.test&_csrf=<redacted-masked-token>
```

The server validates the token, runs the controller, and typically returns a `302` redirect to `/lab/account`; the browser follows with GET and displays `safe@lab.test`.

**Evidence:** `GET /lab/state` in the same browser returns:

```json
{"email":"safe@lab.test"}
```

Note that the HTTP example above **illustrates the payload**; browsers may also include `Origin`, `Referer`, `Sec-Fetch-*`, `Accept`, and other headers. Never screenshot or share raw tokens/cookies.

### Step 3 — from a cross-origin, same-site page, send a tokenless POST

Open a new tab:

```text
http://localhost:8081/attack.html
```

Click **"Submit cross-origin POST (no token)"**. The browser may open the target tab showing an error response. In Network, locate the actual request:

```http
POST /lab/email HTTP/1.1
Host: localhost:8080
Origin: http://localhost:8081
Cookie: JSESSIONID=<redacted-session>
Content-Type: application/x-www-form-urlencoded
Sec-Fetch-Site: same-site

email=changed%40lab.test
```

Exact headers present vary by browser; `Origin`/`Sec-Fetch-Site` are typical examples rather than guaranteed on every client. The key observations are:

1. The actual POST **can still be sent** even though the source page is cross-origin.
2. With `SameSite=Lax` and matching hostname/scheme, the session cookie **can accompany** the POST.
3. No valid `_csrf` form parameter is present.
4. `CsrfFilter` rejects it, normally returning **HTTP `403`**.
5. Reloading `http://localhost:8080/lab/account` in the legitimate tab still shows **`safe@lab.test`**, unchanged from `changed@lab.test`.

This is the most important test: **a request can reach the server carrying the session cookie, yet the server refuses to make the change because the CSRF token is missing**.

### Step 4 — from a cross-hostname/cross-site page, submit the same form

Open another tab:

```text
http://127.0.0.1:8081/attack.html
```

Click the same POST button. Because the source is `127.0.0.1` and the target is `localhost`, browsers generally treat this as **cross-site**, and an explicitly set `SameSite=Lax` cookie is normally **not sent** on a cross-site top-level POST. Thus the request may reach the server without the target session's `JSESSIONID`.

Without the cookie, the server cannot locate the prior browser session or expected token; `CsrfFilter` still rejects it and the legitimate session's data stays unchanged. This proves **both cookie policy and CSRF contribute to defense**, not that either one alone completely replaces the other.

Inspect `Cookie` on the **actual POST**, not on the GET that loaded the source page. Record `Sec-Fetch-Site` when supported, without relying solely on it if testing an atypical browser.

### Step 5 — try the GET path

On the source page, click the `GET /lab/email?email=...` link. Because the endpoint only defines `@PostMapping`, Spring MVC typically returns **`405 Method Not Allowed`** (exact status/body may depend on error configuration). Test data remains untouched.

This reinforces the rule: **never use GET to mutate state**. The default CSRF matcher skips GET because GET is supposed to be safe; if an API accidentally performs updates on GET, the endpoint design itself creates an exposure outside standard POST protections.

## 11. Expected matrix: cookies, CSRF, controller, and state

| Action source | Token sent | `JSESSIONID` cookie | Typical outcome | Legitimate session state |
| --- | --- | --- | --- | --- |
| Same-origin `/lab/account` form | Valid masked token | Present | Passes `CsrfFilter`, redirects cleanly | **Changes** to input |
| `localhost:8081` form, cross-origin same-site POST | **None** | May be present with Lax | `403` from CSRF | **Unchanged** |
| `127.0.0.1:8081` form, cross-site POST | **None** | Usually absent with Lax | `403` from CSRF | **Unchanged** |
| Same-origin form with `_csrf` field deleted | **None** | Present | `403` from CSRF | **Unchanged** |
| Same-origin form with arbitrary wrong `_csrf` | Invalid | Present | `403` from CSRF | **Unchanged** |
| Same-origin form with stale token after session timeout | Token no longer valid | Old session expired or replaced | `403` | **Must not overwrite** |
| `GET /lab/email?email=...` link | No CSRF needed by GET matcher | May be present | Typically `405`; no GET endpoint | **Unchanged** |
| Tokenless cross-origin `text/plain` form | None | Context-dependent | Typically blocked by CSRF before controller | **Unchanged** |

Exact outcomes may vary with browser version, cookie policies, reverse proxies, custom filters, or **server-side** CORS/Origin rules. If a tokenless request ever mutates state, **that warrants immediate investigation** of your security chain, matchers, and endpoints; never dismiss it just because the final status was an error.

### `403` is not always `MissingCsrfTokenException`

If the repository has no expected token yet and a deferred token must be generated, `CsrfFilter` may classify it as `MissingCsrfTokenException`. If the repository **already holds an expected token** and the request omits `_csrf` or supplies a wrong token, the filter may raise `InvalidCsrfTokenException`. Both normally return `403`, and the class name does not depend solely on whether the form had a hidden input. To know which occurred, inspect the **expected token state**, not only the submitted form fields.

### Never treat `SameSite=Lax` as a guarantee for all cross-site requests

Lax generally blocks cookies on cross-site POSTs, yet sends them on **safe top-level navigations such as GET**. Browsers also have quirks/exceptions when cookies **omit `SameSite` altogether**; the lab sets `Lax` explicitly to avoid relying on default heuristics. Moreover, same-site cross-origin requests can still transmit cookies.

## 12. Why CORS cannot be treated as a form-CSRF defense

CORS governs whether web pages can invoke cross-origin web APIs and **read responses** under browser policy. For non-safelisted requests, browsers typically perform an **OPTIONS preflight**. However, a plain HTML form navigation using `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain` can submit a POST **without any CORS preflight**.

```mermaid
flowchart LR
    A["Cross-origin source page"] --> B{"Submission mechanism"}
    B -->|"HTML form POST"| C["Browser navigates/sends POST"]
    B -->|"fetch JSON + custom header"| D["Usually requires OPTIONS preflight"]
    C --> E["CsrfFilter verifies token on backend"]
    D --> F{"CORS preflight allowed?"}
    F -- "No" --> G["Actual POST not sent"]
    F -- "Yes" --> E
    E --> H{"Token matches expected?"}
    H -- "No" --> I["403; state unchanged"]
    H -- "Yes" --> J["Controller executes per auth/authorization"]
```

Subtle point: **a server can certainly choose to reject cross-origin forms based on `Origin` or a strict `CorsFilter`**. That is a separate server-side check, not proof that "HTML forms cannot be sent without ACAO." Even when such an extra layer exists, CSRF tokens remain an independent defense to verify against your threat model.

### Cannot be worked around with `mode: "no-cors"`

`fetch(..., {mode:"no-cors"})` does not turn a request into an unrestricted HTML form. It limits allowed headers/methods and normally yields an **opaque response** whose body and true status scripts cannot read. It **does not** make a tokenless POST pass `CsrfFilter`, nor does it prove the server never received the request.

### Submitting a cross-origin form vs. reading a cross-origin response

A form can navigate to the target response, yet the source page cannot read the cross-origin document's DOM. If an attacker only wants to **trigger** a change, reading the response is unnecessary. SOP protects response confidentiality across origins—it **does not replace authorizing state-changing actions** with CSRF tokens.

## 13. HTML forms cannot attach arbitrary HTTP CSRF headers

A standard HTML form submits data as fields and has no API to set custom headers such as:

```http
X-CSRF-TOKEN: <masked-token>
```

If an application accepts CSRF tokens via a **hidden `_csrf` field**, legitimate forms can carry the token in the body. A cross-origin page cannot read the target app's form under SOP, so it normally **cannot learn the valid token** to embed in the field.

JavaScript pages can use `fetch` to attach application headers, yet cross-origin requests with custom headers usually require a CORS preflight. That is a useful additional defensive layer, **not a reason to disable `CsrfFilter` or blindly trust all JSON requests**.

### Form content types and JSON endpoints

| Encoding | Typical body | Server handling |
| --- | --- | --- |
| `application/x-www-form-urlencoded` | `email=changed%40lab.test` | Usually bound by MVC to `@RequestParam` |
| `multipart/form-data` | Multiple parts with boundaries | Requires an appropriate multipart parser |
| `text/plain` | Form-formatted plain text | Usually **does not** bind to `@RequestParam` |
| `application/json` | `{"email":"changed@lab.test"}` | Not a standard plain HTML form `enctype`; typically sent via JavaScript `fetch` |

Never rely solely on `Content-Type: application/json` to conclude CSRF is irrelevant. Some apps or frameworks parse bodies loosely, accept multiple content types, or expose other unsafe endpoints reachable by HTML forms. Every endpoint relying on ambient browser credentials requires threat-model evaluation and consistent CSRF coverage.

**It is not recommended to bypass CSRF whenever `X-Requested-With` is present** without carefully evaluating origins, CORS, and trusted clients. A custom header can help in a well-defined design, yet by itself it does not prove authorization to perform an action.

## 14. Reading `Origin`, `Referer`, and Fetch Metadata on the actual POST

For cross-origin forms, Network → Headers on the **actual POST** may display:

```http
POST /lab/email HTTP/1.1
Host: localhost:8080
Origin: http://localhost:8081
Referer: http://localhost:8081/
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
Content-Type: application/x-www-form-urlencoded
Cookie: JSESSIONID=<hidden>

email=changed%40lab.test
```

Exact values vary by browser, URL, `Referrer-Policy`, and how navigation was initiated. For instance, `Referer` may be origin-only or omitted; **never** assume the full URL is always present. A `POST` from `127.0.0.1` may carry `Sec-Fetch-Site: cross-site` and **no session cookie** if SameSite Lax blocks it.

| Header | Meaning in the lab | Limitations |
| --- | --- | --- |
| `Origin` | Origin hosting the form that sent the request | May be absent in some contexts or `null`; not authentication |
| `Referer` | Source URL/origin subject to referrer policy | May be truncated or stripped |
| `Sec-Fetch-Site` | `same-origin`, `same-site`, `cross-site`, `none` by context | Not sent by every HTTP client; not proof of identity |
| `Sec-Fetch-Mode` | Form navigations are typically `navigate`; fetch may be `cors` | Does not itself indicate a valid token |
| `Sec-Fetch-Dest` | Page navigation is typically `document` | Iframes, forms, and other resources differ |
| `Cookie` | Cookies **actually sent** by the browser | Does not reveal why other cookies were blocked without checking jar/policy |

**These headers help detect cross-origin/cross-site context, not replace CSRF tokens.** Strict origin checks and Fetch Metadata policies are valuable defense-in-depth layers when carefully designed, though you must account for exceptions such as legitimate navigations, embedded clients, redirects, third-party callbacks, and requests omitting headers.

### How can `Origin`/Fetch Metadata add extra checks?

An application can proactively reject unsafe requests from untrusted origins/sites before executing business logic. Conceptual policy example:

```text
If request is POST/PUT/PATCH/DELETE:
    If Origin is present:
        Require Origin to be in a strict allow-list
    If Sec-Fetch-Site is present:
        Consider rejecting cross-site per endpoint policy
    Still verify the CSRF token when the endpoint uses cookie credentials
```

This is a **defense-in-depth principle**, not a copy-paste Java filter. Never hard-code a blanket "block all cross-site" rule on OAuth/OIDC callbacks, webhooks, or intended cross-site integrations without verifying their contracts. For endpoints intentionally exempted from CSRF, verify their alternative authentication/authorization and keep exemptions narrow.

## 15. Cookies are not isolated by port: a warning for shared-hostname labs

This is an easily overlooked detail. Browsers do not partition cookies by port. If the port 8080 backend sets a host-only cookie for `localhost` with `Path=/`, the browser **can send that same cookie** when loading `http://localhost:8081/attack.html`.

```text
JSESSIONID cookie for host localhost, Path=/
    ├─ Request to localhost:8080/lab/account  -> may send cookie
    └─ Request to localhost:8081/attack.html  -> may also send cookie
```

`HttpOnly` **prevents JavaScript from reading `document.cookie`**, yet **does not stop a server on the same hostname and different port from receiving the `Cookie` header**. In the lab, the Node server is **under your own control**, logs no cookies, and forwards no secrets. Never treat port 8081 as a strong security isolation boundary in real deployments.

**Deployment recommendation:** never host untrusted services or tenants on the same hostname merely on different ports. Use separate hostnames and proper host-only cookies/session isolation. In advanced labs, use separate test hostnames and HTTPS to model trust boundaries accurately.

### Then why does the lab still use two ports?

Because they are simple to run and cleanly demonstrate **cross-origin yet same-site** under `SameSite=Lax`. The lesson uses dummy data, an author-owned static server, and zero real cookies. Its findings on **CORS, CSRF, and cookie sites** remain valid, but must never be taken as permission to colocate untrusted apps on the same host across different ports in production.

## 16. Extending cookies across `SameSite=Strict`, `Lax`, and `None; Secure`

A quick interpretation table for modern browsers:

| Cookie policy | Cross-site top-level `GET` | Cross-site top-level `POST` | Cross-origin yet same-site `POST` |
| --- | --- | --- | --- |
| `SameSite=Strict` | Usually not sent | Usually not sent | May be sent if other conditions match |
| `SameSite=Lax` | Usually sent on safe top-level navigation | Usually **not sent** | May be sent |
| `SameSite=None; Secure` | May be sent, per browser policy | May be sent, per browser policy | May be sent |

`SameSite=None` requires `Secure` in modern browsers. Over HTTP localhost, some browsers apply loopback exceptions that cannot be relied upon to evaluate production. Additionally, third-party cookie blocking and partitioned cookies may still withhold cookies even with `None; Secure`.

### A stricter HTTPS test model

When you need to test a **cross-site POST carrying cookies** properly, set up two distinct hostnames with trusted HTTPS certificates, such as:

```text
Target/victim test: https://app.example.test
Source test:        https://attacker.other.test
```

`.test` names are reserved for testing; configure local DNS/hosts and proper certificates yourself. In an **isolated environment with dummy data**, you can test each cookie policy (`Lax`, `Strict`, `None; Secure`) and observe the actual POST. Never switch production session cookies to `SameSite=None` just to pass a lab, and never disable TLS verification to bypass certificate errors.

### Why keep CSRF if SameSite already blocks cross-site cookies?

- Same-site is not same-origin: another subdomain or service may share the site.
- Some cookies must use `SameSite=None` for intentional cross-site compatibility.
- Browsers and clients have edge cases around navigation, legacy behavior, and third-party policies.
- Any endpoint mutating state via GET is misdesigned and falls outside default CSRF matcher coverage.
- CSRF tokens verify that requests actually originated from a UI authorized to obtain a token, rather than relying solely on whether a cookie was attached.

SameSite is **defense in depth**, never a reason to drop `CsrfFilter` on endpoints authenticated by browser-attached cookies.

## 17. CSP, iframes, navigation, and form submission

Security headers can alter form submission flows:

| Mechanism | Where applied? | Possible effect |
| --- | --- | --- |
| CSP `form-action` | **Document hosting the form** | Browser can block form submission to disallowed target origins |
| CSP `frame-ancestors` | **Target page response** | Can block embedding the target page in an iframe |
| `X-Frame-Options` | Target page response | Can block iframe rendering; not a defense against top-level POST |
| CSP `connect-src` | **Source page** calling `fetch`/WebSocket | Can block JS connections to an API; does not directly control form navigation |
| HTTPS/HSTS | Source and target, browser | Upgrades HTTP to HTTPS, blocks mixed content, affects cookies |
| Cookie `SameSite` | Cookie jar and request context | Browser decides whether to attach cookies on POST/navigation |
| `CsrfFilter` | **Spring Security backend** | Verifies actual token against expected token before controller |

For example, if a source page sets:

```http
Content-Security-Policy: default-src 'self'; form-action 'self'
```

then forms on that page can be blocked by the browser when submitting to another origin. **That is the source page's CSP, not the target server's CORS.** In the basic lab, the static server omits `form-action` so the form actually submits and backend CSRF is exercised. On a trusted application, `form-action 'self'` can be a helpful safeguard against unintended form targets, whereas an attacker-controlled page has no reason to restrict itself.

**Never use an iframe instead of `target="_blank"` without accounting for `frame-ancestors`/`X-Frame-Options`.** A response blocked from rendering in an iframe does not prove the actual POST was rejected before the controller ran. Always inspect server state after the request to verify side effects.

### The source page has script, yet forms need none

`attack.html` includes one line of script solely to display `location.origin`. **Even with JavaScript disabled**, an HTML form can still submit when triggered. Therefore blocking `fetch` with CSP `connect-src` or disabling JavaScript does not prevent form navigations.

### HTTP firewall vs. CSRF

The HTTP firewall rejects abnormal paths, methods, encodings, or headers. If a request is stopped before reaching `CsrfFilter`, a `400`/`403` from the firewall does not prove token validation ran. The lab keeps URLs, methods, and encodings standard so missing-token cases are isolated cleanly.

## 18. MockMvc: testing valid and tokenless forms in the same session

`MockMvc` is well suited to verifying the controller **is not invoked** when the CSRF token is missing or wrong. It does not simulate browser SameSite/CORS, so browser checks follow in Section 19.

Assuming the Spring Boot app, security configuration, and template from Sections 5–7 are in the project, the test uses `spring-boot-starter-test`, `spring-security-test`, and the Servlet app:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class CrossOriginFormCsrfMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void legitimateFormChangesStateButMissingAndWrongTokensDoNot()
            throws Exception {
        // 1. GET real form -> view materializes CSRF token.
        MvcResult form = mvc.perform(get("/lab/account"))
            .andExpect(status().isOk())
            .andReturn();

        MockHttpSession session = (MockHttpSession)
            form.getRequest().getSession(false);
        assertNotNull(session);

        CsrfToken exposed =
            (CsrfToken) form.getRequest().getAttribute("_csrf");
        assertNotNull(exposed);
        String maskedToken = exposed.getToken();
        assertFalse(maskedToken.isBlank());

        // 2. Submit valid token: controller writes dummy email.
        mvc.perform(post("/lab/email")
                .session(session)
                .param("email", "safe@lab.test")
                .param(exposed.getParameterName(), maskedToken))
            .andExpect(status().is3xxRedirection());

        mvc.perform(get("/lab/state").session(session))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.email").value("safe@lab.test"));

        // 3. Cross-origin form: simulate actual POST with Origin
        //    yet WITHOUT submitting the CSRF hidden field.
        mvc.perform(post("/lab/email")
                .session(session)
                .header("Origin", "http://localhost:8081")
                .param("email", "changed@lab.test"))
            .andExpect(status().isForbidden());

        mvc.perform(get("/lab/state").session(session))
            .andExpect(jsonPath("$.email").value("safe@lab.test"));

        // 4. Wrong CSRF field also leaves state unchanged.
        mvc.perform(post("/lab/email")
                .session(session)
                .param("email", "changed@lab.test")
                .param(exposed.getParameterName(), "incorrect-token"))
            .andExpect(status().isForbidden());

        mvc.perform(get("/lab/state").session(session))
            .andExpect(jsonPath("$.email").value("safe@lab.test"));
    }

    @Test
    void getDoesNotExposeAnEmailChangeOperation() throws Exception {
        mvc.perform(get("/lab/email")
                .param("email", "changed@lab.test"))
            .andExpect(status().isMethodNotAllowed());
    }
}
```

**Key point:** `MockMvc` in the test **manually sets the `Origin` header** and attaches the cookie/session directly; it **does not prove a browser would send those headers**, nor does it enforce `SameSite` or SOP. It proves only that **a POST missing or carrying a wrong token is blocked by `CsrfFilter` even with an active session**, leaving session state intact.

### Why read the token from the GET form rather than hard-coding it?

The XOR request handler typically emits a per-request **masked token**. Reading `exposed.getToken()` from `GET /lab/account` simulates an actually rendered form and sends the expected token format. Pulling the raw token straight from the session and feeding it to an XOR resolver can fail with `403` due to **token encoding mismatch**, not because the controller or CSRF is broken.

### Do not count `403` as a pass if state still changed

The test asserts **both conditions together**: the POST returns `403`, and `GET /lab/state` afterward still returns `safe@lab.test`. If an application mutates state in a filter ahead of `CsrfFilter` or bypasses the security chain for a route, checking status alone misses the side effect.

### Distinguishing MockMvc session binding from a real browser

In server integration tests, `.session(session)` binds the session directly to the request. **A real browser has no `fetch` API to attach a Java `HttpSession`**; it only sends cookies so the server can look up the session. That is why the browser test in Section 19 is essential when validating cross-origin form behavior.

## 19. Playwright: verifying actual cross-origin form POSTs are rejected

With browser automation, we use **two tabs in the same `BrowserContext`** so they share a cookie jar and model a single browser with an active session.

Assumptions:

```text
Spring Boot: http://localhost:8080
Node static: http://localhost:8081 and http://127.0.0.1:8081
```

In a dedicated Playwright test project, install the tooling when Node.js is available:

```bash
npm install --save-dev @playwright/test
npx playwright install chromium
```

Create `tests/cross-origin-form.spec.ts`:

```typescript
import { test, expect } from "@playwright/test";

const VICTIM = "http://localhost:8080/lab/account";
const ATTACK_SAME_SITE = "http://localhost:8081/attack.html";
const ATTACK_CROSS_SITE = "http://127.0.0.1:8081/attack.html";

test("same-origin form updates state via valid token", async ({ page }) => {
  await page.goto(VICTIM);
  await page.locator("#email").fill("safe@lab.test");
  await page.getByRole("button", { name: "Save fake email" }).click();

  await expect(page.locator('[data-testid="current-email"]'))
    .toHaveText("safe@lab.test");
});

test("cross-origin same-site tokenless form is blocked by CSRF",
  async ({ context, page: victim }) => {
    await victim.goto(VICTIM);
    await victim.locator("#email").fill("safe@lab.test");
    await victim.getByRole("button", { name: "Save fake email" }).click();
    await expect(victim.locator('[data-testid="current-email"]'))
      .toHaveText("safe@lab.test");

    // Source tab in the same browser context, cross-origin from victim.
    const attacker = await context.newPage();
    await attacker.goto(ATTACK_SAME_SITE);

    // Watch the actual POST rather than just observing the new tab.
    const denied = context.waitForEvent("response", {
      predicate: response =>
        response.url().startsWith("http://localhost:8080/lab/email") &&
        response.request().method() === "POST"
    });
    const popupOpened = attacker.waitForEvent("popup");

    await attacker.locator("#cross-post button").click();
    const [postResponse, popup] = await Promise.all([
      denied, popupOpened
    ]);

    expect(postResponse.status()).toBe(403);
    await popup.close();

    // More important than status: victim's session email is UNCHANGED.
    await victim.reload();
    await expect(victim.locator('[data-testid="current-email"]'))
      .toHaveText("safe@lab.test");
  }
);

test("cross-site tokenless form does not alter legitimate session",
  async ({ context, page: victim }) => {
    await victim.goto(VICTIM);
    await victim.locator("#email").fill("safe@lab.test");
    await victim.getByRole("button", { name: "Save fake email" }).click();
    await expect(victim.locator('[data-testid="current-email"]'))
      .toHaveText("safe@lab.test");

    const attacker = await context.newPage();
    await attacker.goto(ATTACK_CROSS_SITE);

    const responseReady = context.waitForEvent("response", {
      predicate: response =>
        response.url().startsWith("http://localhost:8080/lab/email") &&
        response.request().method() === "POST"
    });
    const popupReady = attacker.waitForEvent("popup");
    await attacker.locator("#cross-post button").click();

    const [response, popup] = await Promise.all([
      responseReady, popupReady
    ]);
    expect(response.status()).toBe(403);
    await popup.close();

    await victim.reload();
    await expect(victim.locator('[data-testid="current-email"]'))
      .toHaveText("safe@lab.test");
  }
);
```

Run (after **both servers are running**):

```bash
npx playwright test tests/cross-origin-form.spec.ts
```

**Scoping note:** a `BrowserContext` shares a cookie jar, and each Playwright test normally receives a fresh context. Thus test sessions never leak across cases. The lab backend also avoids global email state, preventing contention when multiple tests run.

### Why can Playwright observe a response that source script cannot read?

`context.waitForEvent("response")` is **browser-automation instrumentation**, not a capability exposed to JavaScript running in `attack.html`. Automation can observe the popup tab's HTTP status, while cross-origin page scripts remain barred from reading the target document. Never cite test-tool visibility as proof that SOP permits cross-origin access.

### Do not rely on HTML error text to verify CSRF

Spring Security can emit different container error pages depending on configuration. The test only requires `403` and **unchanged session state**. If your own app returns structured error JSON, you may assert an error code, without hard-coding a default HTML error page.

### When tests become flaky

- Ensure the Node server binds/resolves so both `localhost:8081` and `127.0.0.1:8081` are reachable.
- Never load test pages via `file://`; use real HTTP origins.
- Do not enable CSP `form-action` on the source page during CSRF tests, as it may block the actual POST.
- Verify popups are not blocked for lacking a user gesture; in the test above, click directly on the button.
- Use a fresh browser context so service workers, extensions, and caches cannot interfere.
- Avoid parallel runs if you modified the backend to share a single global variable.

## 20. Verifying whether the browser actually sent the cookie

Playwright can inspect request metadata at the automation level, yet **never print the raw `Cookie` header or token**. If you only need to verify the **presence** of the session cookie on the form POST:

```typescript
// Illustration inside the test holding postResponse from Section 19.
const cookieHeader = await postResponse.request().headerValue("cookie");
const hasSessionCookie = cookieHeader?.includes("JSESSIONID=") ?? false;

console.log({
  caseName: "same-site-cross-origin-form",
  sessionCookiePresent: hasSessionCookie
});
```

This is a **test-side helper**, never script embedded in the source page. For `localhost:8081` → `localhost:8080`, the browser may send the `SameSite=Lax` cookie; for `127.0.0.1:8081` → `localhost:8080`, the Lax cookie may be withheld on the cross-site POST. Log a **boolean** instead of the value. Do not force identical cookie assertions across every browser if the primary goal is proving CSRF blocks side effects.

### Not seeing OPTIONS is normal for forms

You can log **only the method and URL path** of requests reaching the lab endpoint:

```typescript
// Register before clicking submit, inside a test with BrowserContext.
context.on("request", request => {
  const url = new URL(request.url());
  if (url.hostname === "localhost" && url.port === "8080" &&
      url.pathname === "/lab/email") {
    console.log(`[FORM LAB] ${request.method()} ${url.pathname}`);
  }
});
```

A standard HTML form POST **does not trigger a CORS preflight** merely for being cross-origin. If Network shows an OPTIONS request, verify whether it came from another script's `fetch`, a service worker, or infrastructure policy rather than assuming it is an HTML navigation preflight. Some browsers/runners may cache or filter events; DevTools Network and safe server logs serve as cross-checks.

### Do not assume every `403` is CSRF

Automation can see `403` due to authorization, a server-side CORS filter, the HTTP firewall, or CSP/redirect chains. Therefore:

1. Keep the lab backend **free of authentication requirements**, while keeping CSRF enabled.
2. Submit the same-origin form with a valid token and verify it **succeeds**.
3. Submit the cross-origin form in the same session **without a token** and verify it is rejected.
4. Verify the controller wrote nothing and logs/filters point to the CSRF path.

Only with **both positive and negative controls** do you have convincing evidence that the lab measures the intended mechanism.

## 21. When a test fails: classify by actual requests, not guesswork

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Cannot open `localhost:8081/attack.html` | Node bound IPv4 only while browser prefers IPv6; server not running | Check listener, loopback DNS, Network |
| Clicked form, yet no POST appears | CSP `form-action`, blocked popup/navigation, HTML/script error, mixed content | Console and Network on the source tab |
| No OPTIONS before POST | This is normal **form navigation** | Not an error; inspect the actual POST |
| Actual POST from `localhost:8081`, yet no cookie | Different browser context, wrong cookie path/scope, third-party policy, or unexpected credentials context | Application Cookies and actual Request Headers |
| Cookie present, yet tokenless POST returns `403` | `CsrfFilter` rejected it as designed | Positive test with real form and inspect state |
| POST from `127.0.0.1`, no cookie | `localhost` host cookie / SameSite Lax does not apply | Distinguish request hostname from source site |
| Tokenless form returns `302` to login | Authorization/authentication ran before/outside expected CSRF path | Check chain, URL, method, custom filters |
| Tokenless POST returns `200` and state changes | CSRF disabled/ignored, wrong chain, or side effect before filter | Inspect `FilterChainProxy`, matchers, controller |
| Tokenless POST returns `200` yet state stays unchanged | Endpoint did not bind body, hit another route, or validation rejected | Check actual URL, content type, controller logs |
| Legitimate `/lab/account` form also returns `403` | Missing session cookie, missing/wrong hidden `_csrf`, XOR resolver mismatch | Rendered HTML, Request Headers/Form Data, session |
| Form token changes across GETs | XOR masking generates new masked representations | Does not mean the raw token rotated |
| `text/plain` POST returns `400`/`415` | Endpoint does not accept that body type | Confirm CSRF was checked first before concluding |
| New tab response blocked by `X-Frame-Options` when using iframe | Target page framing policy | Use top-level navigation or `_blank`; inspect state separately |
| CORS Console error after `fetch` | Script barred from reading response or preflight blocked | Do not blame HTML forms if it was a different request |
| GET yields token, yet POST after login/logout returns `403` | Old CSRF token cleared or session changed | Reload form/fetch fresh token and verify lifecycle |
| Fails only after multi-node deployment | Inconsistent session store/affinity/proxy | Session management, load balancer, cookie scope |

### A negative test can "pass" for the wrong reason

If a cross-site `POST` omits cookies due to `SameSite=Lax`, unchanged state **does not by itself prove `CsrfFilter` worked**. The request might have failed because the server did not recognize the existing session or another filter rejected it earlier.

That is why the lab requires **two controls**:

1. **Same-origin legitimate form with token:** proves the endpoint actually mutates state.
2. **Cross-origin yet same-site form, browser carrying the cookie without a token:** proves `CsrfFilter` still blocks the mutation when the browser attaches credentials.

The cross-site Lax case is **additional defense**, not sole proof of CSRF protection.

### Distinguishing `MissingCsrfTokenException` from `InvalidCsrfTokenException`

In Servlet 6.x, if the repository finds no expected token and must generate one during validation, the error can be `MissingCsrfTokenException`. If an expected token exists yet the actual token is missing or wrong, it can raise `InvalidCsrfTokenException`. Both usually return `403`, and the class name does not hinge solely on whether the form contained a hidden field.

When debugging, check:

```text
Does the current session/cookie hold an expected CSRF token?
Did the form send the parameter with the exact expected name?
Does the handler expect a raw or XOR-masked token?
Did the request match the right SecurityFilterChain?
Did the controller run?
```

Never log live tokens or full exception messages if they might include tokens. In the lab, you only need to know whether the session/token **was present** and whether the counter/state **changed**.

## 22. Form scope, login, logout, and concurrent requests

`POST /login`, `POST /logout`, password-change, and email-change flows depend heavily on sessions and token lifecycles. In typical Spring Security Servlet setups:

- `POST /login` may require a CSRF token **before** authenticating username/password.
- `CsrfAuthenticationStrategy` may clear the old CSRF token **after successful authentication** in integrated auth flows.
- `CsrfLogoutHandler` may remove the token on logout.
- A new token may not be materialized immediately due to `DeferredCsrfToken`; a view or bootstrap endpoint on a subsequent request issues the new one.
- Another tab holding a hidden field from an older form may receive `403`, even in the same browser.

Therefore, when testing cross-origin forms, **do not alter login state between positive and negative controls** unless login/logout is specifically under test. An expired or rotated session between steps can drop cookies and lead to wrong conclusions.

### Extending the lab with authentication

Once basic CSRF is verified, you can add test login to the backend and require a dummy user on `/lab/email`. Then verify additionally:

| Stage | What to verify |
| --- | --- |
| Before login | Login form includes a session-matching CSRF token |
| Login succeeds | Session/cookie and CSRF token follow the configured strategy |
| GET form after login | Form receives the current token, not the pre-login token |
| Cross-origin form after login | Auth cookie may be sent, yet **without a CSRF token** the controller does not update |
| Logout | Unsafe logout requires CSRF and clears state cleanly |
| After logout | Form/browser needs a fresh token per design before the next request |

Never use real accounts, and never auto-retry sensitive mutations on `403`. Opening a new tab or reloading a form can lose user input; production UIs should provide safe recovery guidance.

### Multiple forms in the same session

Two forms with different masked tokens can still resolve to the same expected raw token while the session remains unchanged. After logout or re-authentication, however, the old raw token may be cleared. Never compare masked strings across two pages to jump to conclusions; inspect repository and session state in server tests.

## 23. Defense in depth: no single layer completely replaces another

| Layer | Purpose | Why insufficient to replace CSRF tokens? |
| --- | --- | --- |
| **CSRF token + `CsrfFilter`** | Verifies unsafe requests carry a valid app-issued token | This is the primary layer under test |
| **Cookie `SameSite`** | Restricts cookie sending by site context | Cross-origin yet same-site can still send cookies; exceptions and integration needs exist |
| **`HttpOnly`** | Prevents scripts from reading cookies | Browser still attaches cookies automatically, so CSRF still applies |
| **`Secure` and HTTPS** | Restricts cookies to secure channels and protects transport | Does not verify user intent when the browser automatically attaches cookies |
| **CORS** | Controls cross-origin script read access and preflights | Plain HTML form navigations need no standard CORS preflight |
| **Origin/Referer checks** | Can spot requests from unexpected sources | Requires fallbacks/exceptions; not absolute authentication |
| **Fetch Metadata (`Sec-Fetch-*`)** | Signals cross-site/same-site/navigate context | Not sent by all clients; does not replace per-request CSRF tokens |
| **CSP `form-action`** | Restricts form targets from a document per its own policy | A malicious source page chooses not to enforce that policy on itself |
| **CSP against XSS** | Limits untrusted scripts running on the same origin | XSS can read/use tokens accessible to legitimate pages |
| **`X-Frame-Options` / `frame-ancestors`** | Restricts framing/clickjacking | Does not stop top-level form submissions |
| **Authentication/authorization** | Identifies who the user is and what they may do | CSRF specifically abuses the user's already-authenticated session |
| **HTTP firewall** | Blocks malformed paths/headers | A normal `x-www-form-urlencoded` form can still carry a CSRF attack |

### Special note on the `XSRF-TOKEN` cookie for SPAs

Some SPAs use `CookieCsrfTokenRepository` to read a raw token from a non-`HttpOnly` cookie and return it in `X-XSRF-TOKEN`. Because cookies **are not partitioned by port**, hosting an untrusted origin on the **same hostname and a different port** creates serious risk: scripts on that origin can read non-`HttpOnly` cookies within host/path scope, or another server on the same host can receive the cookie on requests.

This lab uses `HttpSessionCsrfTokenRepository` and an `HttpOnly` `JSESSIONID` to avoid exposing raw tokens in test pages. In real systems, design **hostname/domain scope and trust boundaries** carefully—never assume different ports on one host form isolated security zones.

### Does a completely stateless API need CSRF?

Never infer from words like "REST", "JSON", or "stateless" that CSRF does not apply. If the browser automatically attaches credentials such as a session cookie or cookie-borne JWT, evaluate CSRF. If an API accepts only client-supplied bearer tokens in the `Authorization` header with zero ambient browser credentials, the threat model differs. Design around **how the browser transmits credentials**, not buzzwords.

## 24. Recording shareable evidence without leaking data

In DevTools, **Copy as cURL** or exporting a HAR file can expose `JSESSIONID`, CSRF tokens, `Authorization`, and form payloads. Never post raw HAR files or unredacted screenshots to issue trackers or chat channels. Use dummy lab data and redact all cookie/token values before archiving study notes.

### Template for a cross-origin form test report

| Field | Example |
| --- | --- |
| Case ID | `FORM-CSRF-SAMESITE-01` |
| Form-hosting page | `http://localhost:8081/attack.html` |
| Target endpoint | `http://localhost:8080/lab/email` |
| Relationship | Cross-origin, same-site |
| Browser | Chromium/Firefox/WebKit, exact version |
| Method/encoding | POST, `application/x-www-form-urlencoded` |
| OPTIONS preflight present? | No, per Network |
| Actual POST present? | Yes |
| Request Cookie present? | Yes/no, **never record value** |
| `_csrf` form parameter present? | No |
| `Sec-Fetch-Site` | `same-site` if supported by browser |
| HTTP status | `403` |
| Same session after test | Email remains `safe@lab.test` |
| Conclusion | Unsafe tokenless form blocked before controller |

A report saying only **"got 403"** does not explain why the request failed. Include evidence of whether the actual POST was sent, whether the cookie/session context applied, and whether state changed.

### Safe backend logging

During development checks, you may temporarily enable:

```properties
logging.level.org.springframework.security.web.FilterChainProxy=DEBUG
logging.level.org.springframework.security.web.csrf=TRACE
```

Never copy raw logs containing tokens, session cookies, credentials, or form bodies into documentation. Telemetry should record only method, normalized route, chain, cookie/token presence flags, exception class, and a non-sensitive correlation ID.

Example **dummy log schema**:

```text
event=csrf_form_rejected
route=/lab/email
method=POST
source_relation=cross_origin_same_site
request_cookie_present=true
csrf_parameter_present=false
reason_class=InvalidCsrfTokenException
side_effect=false
correlation_id=<random-non-secret-id>
```

That exception name applies only if the repository already held an expected token; for a session with no expected token yet, it may be `MissingCsrfTokenException`. **Do not infer from this sample log that every tokenless form produces the exact same exception type.**

## 25. Diagnostic flowchart for a rejected cross-origin form

When a new tab displays an error or the email stays unchanged, follow this sequence:

```mermaid
flowchart TD
    A["Click form submit on source page"] --> B{"Actual POST in Network?"}
    B -- "No" --> C["Check CSP form-action, URL, navigation/popup blocking, TLS"]
    B -- "Yes" --> D{"Session cookie sent?"}
    D -- "No" --> E["Check SameSite, host/path, session, browser policy"]
    D -- "Yes" --> F{"Valid CSRF parameter sent?"}
    F -- "No" --> G["CsrfFilter must block POST"]
    F -- "Yes" --> H{"Request handler resolves token?"}
    H -- "No" --> I["Check XOR masking, stale token, parameter name"]
    H -- "Yes" --> J["Check authentication, authorization, validator"]
    G --> K{"HTTP 403 and state unchanged?"}
    K -- "Yes" --> L["Negative test PASS"]
    K -- "No" --> M["Check filter chain, matchers, and side effect"]
```

**Key takeaway:** if the cookie is withheld on a cross-site POST, you are seeing **at least one cookie defense layer**. To measure CSRF cleanly, also run the **same-site cross-origin** case where the session cookie is still sent, then confirm `CsrfFilter` rejects it for lacking the actual token.

### Avoiding unsupported conclusions

- "No OPTIONS → CORS is disabled": wrong; form navigations need no standard preflight.
- "Cookie in Application → definitely sent on POST": wrong; cookie policy is evaluated per request.
- "HTTP 403 → definitely blocked by CSRF": wrong; identify the exact filter/exception.
- "Cannot read cross-origin response → request never reached server": wrong; forms can trigger side effects without script reading responses.
- "SameSite=Lax → cookies are never sent cross-origin": wrong; cross-origin can still be same-site.
- "Valid form shows a different masked token on every GET → token rotated": wrong; XOR masking changes the representation while keeping the raw token intact.
- "`HttpOnly` prevents CSRF": wrong; the browser still automatically sends the session cookie.

### Checking state mutation is the mandatory final step

After each action, return to the legitimate tab and reload `/lab/account` or call `/lab/state` **within the same session**. Successful protection must show:

```text
Before cross-origin POST:          email = safe@lab.test
Actual POST without CSRF:          HTTP 403
After POST, same session:          email = safe@lab.test
```

Conversely, a legitimate form with a token:

```text
Before same-origin POST:           email = initial@lab.test
POST with valid _csrf:             redirect succeeds
After POST, same session:          email = safe@lab.test
```

Never look only at the error page's HTML body: apps and proxies can rewrite bodies while keeping or altering status codes. An unintended state mutation is the definitive warning sign of a gap in the security chain.

## 26. Porting the same test model to Spring Security WebFlux

The **HTML form**, Browser Network, Same-Origin Policy, SameSite, CORS preflight, CSP, cookie jar, and side-effect checks remain **unchanged in principle** when the API moves from Servlet to Reactive. Only the **server APIs and test framework differ**:

| Spring Security Servlet | Spring Security Reactive/WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `CsrfFilter` | `CsrfWebFilter` |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| `CookieCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| `CsrfTokenRequestHandler` | `ServerCsrfTokenRequestHandler` |
| `HttpServletRequest` | `ServerWebExchange` |
| `HttpSession` | `WebSession` |
| `MockMvc` | `WebTestClient` |

A Reactive `SecurityWebFilterChain` is configured via `ServerHttpSecurity` and a matching `ServerCsrfTokenRepository`. Do not copy Servlet's `HttpSession`, `HttpSecurity`, or `@RequestAttribute("_csrf") CsrfToken` verbatim into a reactive controller without adapting the types and deferred token handling.

**Security acceptance criteria stay identical:** a valid same-origin form with a token mutates state; a cross-origin/same-site tokenless form can send an actual POST yet gets rejected; a cross-site form may omit cookies due to SameSite; and **zero side effects** occur in any blocked case.

### Do not overlook Reactive CSRF responses

WebFlux error handling and `403` responses are reactive rather than using Servlet's `AccessDeniedHandler`. In browser tests, verify the status/body seen in DevTools, cookie behavior, and the actual POST, rather than assuming Reactive/WebFlux means CORS automatically handles forms.

## 27. Hands-on exercises and expected outcomes

### Exercise A — Distinguish CORS from form navigation

Open `localhost:8081/attack.html`, submit the tokenless form, then trigger a cross-origin JSON `fetch` from a secondary test page you control. Observe methods, presence/absence of OPTIONS, and JS readability.

**Expected:** the plain form sends an actual POST without CORS preflight, yet CSRF stops it before the controller. JSON/custom-header `fetch` may require preflight and be blocked by CORS. Never use `no-cors` to claim a response can be read.

### Exercise B — Confirm cookies are still sent on same-site cross-origin

Initialize the dummy session via GET form (the lab uses no real login), and submit a valid form to set `safe@lab.test`. Open `localhost:8081/attack.html` in the same browser context and inspect the POST request.

**Expected:** with `SameSite=Lax` and matching hostname/scheme, the cookie can travel to the other port's API. Because `_csrf` is missing, `CsrfFilter` blocks it and the email stays unchanged.

### Exercise C — Compare against a cross-site POST

Switch the source page to `127.0.0.1:8081`, keeping target `localhost:8080`. Inspect the actual POST and `Cookie` header.

**Expected:** the browser may omit the session cookie due to hostname/site and `SameSite=Lax`. The request also lacks CSRF; unchanged state reflects these defenses working together. Explicitly document cookie presence/absence before concluding.

### Exercise D — Try GET to understand CSRF matcher boundaries

Click the GET link to `/lab/email?email=changed@lab.test` on the source page. Check status and state.

**Expected:** the route accepts POST only, so GET leaves state unchanged. Explain why designing an endpoint that updates data on GET opens a CSRF path even though default CSRF matchers exempt GET.

### Exercise E — Vary `SameSite` in an isolated HTTPS environment

If you have an HTTPS lab with proper test hostnames/certificates, compare Strict, Lax, and None; Secure across cross-site top-level GET/POST.

**Expected:** cookies are attached differently by context; third-party cookie controls may also apply. **Never** modify production cookies or disable TLS verification to practice.

### Exercise F — Source page blocked by CSP `form-action`

In a separate copy of `attack.html`, configure a response header CSP `form-action 'self'`, then try submitting to the cross-origin API. Compare Network against the baseline test.

**Expected:** there may be no actual POST because the browser blocked the form under the source page's CSP. That is **not** proof that the server's `CsrfFilter` ran.

### Exercise G — Session timeout and stale tokens

Open the legitimate form, keep the page in tab A, let the lab session expire, then submit. Next load a fresh form and retry.

**Expected:** the stale form token no longer matches the current session's expected token, producing `403`; a freshly loaded form must receive the new session's token. Do not confuse this with a cross-origin page that never possessed a token.

### Exercise H — Separate authentication/authorization

Extend the test backend with a dummy login and `ROLE_USER` requirement. Compare three requests: (1) missing CSRF, (2) valid token yet insufficient authority, (3) valid token and sufficient authority.

**Expected:** missing token is blocked by CSRF; valid token without authority can still receive `403` from authorization; only the third mutates state. The frontend must not fetch a new CSRF token to "fix" missing permissions.

### Exercise I — Reproducible report

Write a report covering the four main cases with method, origin, site relation, cookie presence, CSRF field presence, status, side effects, and failing filter. Use screenshots/metadata with all tokens, session IDs, and credential headers redacted.

**Expected:** another engineer can reproduce your results without needing your HAR file or real cookies.

## 28. Self-check questions

1. Why does a plain cross-origin form POST require no CORS preflight?
2. How do form navigation and cross-origin `fetch` differ in JavaScript's ability to read the response?
3. Is a POST from `localhost:8081` to `localhost:8080` cross-origin or cross-site? Why?
4. Why can a `SameSite=Lax` cookie be sent across ports on the same host yet withheld on a cross-site POST?
5. Why is inspecting `Cookie` on the GET that loaded the source page insufficient to know what the actual POST sent?
6. Why doesn't `HttpOnly` prevent the browser from sending the session cookie on form submission?
7. Why can't two services on the same hostname and different ports be considered isolated cookie zones?
8. How does a Spring Security-rendered form with hidden `_csrf` differ from a hand-crafted tokenless form?
9. How does `XorCsrfTokenRequestAttributeHandler` resolve a masked token before `CsrfFilter` compares it with the expected raw token?
10. Why can a missing `_csrf` field in a form produce `InvalidCsrfTokenException` rather than always `MissingCsrfTokenException`?
11. If a cross-origin form returns `403` yet state still changed, which layer do you inspect first?
12. Why must the positive same-origin form test run before concluding a negative test is meaningful?
13. How can a browser execute a form navigation while source-page JavaScript cannot read the response?
14. How do `Origin`, `Referer`, and `Sec-Fetch-Site` differ in classifying request provenance?
15. Why isn't source-page CSP `form-action` a CSRF control that the target server can rely on?
16. Does `X-Frame-Options: DENY` stop a POST from a `target="_blank"` form?
17. Why doesn't an endpoint accepting only JSON prove the whole system is immune to CSRF?
18. Why must you never disable CSRF just to make a Playwright cross-origin form test mutate state?
19. If Playwright can observe the HTTP status of a cross-origin tab, can normal page scripts observe it too?
20. When porting this example to WebFlux, which classes/filters change and which acceptance criteria stay the same?

## 29. Acceptance checklist before signing off cross-origin form defenses

| Item | PASS criterion |
| --- | --- |
| Test scope | Local/HTTPS test servers under your control only; dummy data |
| Page origins | Source and target scheme, hostname, and port recorded |
| Site context | Same-origin, cross-origin same-site, and cross-site distinguished |
| Browser profile | Same **context** used when modeling victim session |
| Backend | `CsrfFilter` present in the chain for `POST /lab/email` |
| CSRF matcher | Unsafe POST not unintentionally exempted from protection |
| Legitimate form | Has Spring Security-issued `_csrf` field; submit mutates state |
| Cross-origin form | Tokenless; actual POST can still be dispatched |
| Same-site cookie | Cookie presence verified on actual POST where applicable |
| Cross-site cookie | SameSite/hostname and cookie blocking reasons checked |
| Negative outcome | POST missing/wrong token rejected with appropriate HTTP status |
| Side effect | Legitimate session email **unchanged** after forged request |
| CORS | Absence of OPTIONS not treated as an error or CSRF proof |
| Request headers | `Origin`, `Cookie`, `Sec-Fetch-*`, and form body checked on actual POST |
| Content types | Form encodings and server binding boundaries understood |
| CSP | Checked whether `form-action`/navigation policies blocked before server |
| GET routes | GET never used to perform state changes |
| Session lifecycle | Login/logout/session timeout not altered unintentionally between controls |
| Cookie isolation | Untrusted apps not colocated on same hostname with different ports |
| MockMvc tests | Valid token succeeds; missing/wrong token rejected |
| Browser tests | Actual POST, 403, and unchanged data verified after cross-origin form |
| Production security | Authentication, authorization, HTTPS, SameSite, CSP, HSTS, and CSRF evaluated independently |
| Reporting | No CSRF tokens, `JSESSIONID`, credentials, or unredacted HARs leaked |

**Remember:** **HTML forms can send cross-origin POSTs without CORS preflight; SOP blocking response reads does not render a state-changing request harmless.** Whenever a browser can automatically attach a session cookie, `CsrfFilter` must verify a valid token before the controller runs. Test **legitimate same-origin form with token → cross-origin same-site tokenless form → cross-site tokenless form**, then verify **actual POST, request cookie, token field, status, and post-action session state**. Conclude CSRF defense works only when the forged request is rejected **and leaves data unchanged**.
