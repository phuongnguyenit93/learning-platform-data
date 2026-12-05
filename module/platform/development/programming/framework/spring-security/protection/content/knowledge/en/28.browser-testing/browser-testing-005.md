# Testing SameSite Cookies Across Real-World User Journeys

A logged-in user might open your application from a bookmark, click a link in an email, return from a payment gateway, complete an SSO login, submit a form from another page, or interact with an embedded iframe. Across these journeys, **the session cookie is sometimes sent by the browser and sometimes withheld**, even though the target hostname, user account, and Spring Security application never changed. A key reason is the **`SameSite` cookie attribute**, which browsers evaluate per **request context** rather than solely by target page.

For instance, with an explicitly declared `JSESSIONID; SameSite=Lax` cookie, a **top-level GET navigation from another site** normally carries the cookie into the app, whereas a **cross-site form POST** normally does not. Meanwhile, an SPA hosted on another subdomain of **the same site** can still send a Lax cookie via `fetch(..., {credentials: "include"})`, even though the request is **cross-origin and requires CORS for script to read the response**. An SSO popup or iframe can also traverse multiple redirects and hit third-party cookie restrictions, behaving differently from a simple GET check.

This lesson belongs to the **Browser Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module explores HTTP and browser defense layers in Spring Security—CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session management—for both Servlet and Reactive stacks, emphasizing web attack testing and deployment conflict diagnostics. The primary lab uses **Spring Security Servlet**, Spring Boot, and a browser; a final section explains how to carry the same approach over to WebFlux.

**Objectives:** explain `Strict`, `Lax`, and `None; Secure`; distinguish same-origin, same-site, and cross-site alongside scheme effects; observe cookies step-by-step across GET, POST, redirects, iframes, and `fetch`; build an isolated lab with a dummy session and CSRF enabled; automate browser journeys with Playwright and server checks with MockMvc; and apply findings to deep links, SSO/OIDC, checkout, SPAs, and logout without weakening cookie policies arbitrarily.

## 1. What question does `SameSite` answer?

`SameSite` is a **cookie attribute set by the server** in a `Set-Cookie` response header. The browser uses it alongside other rules to decide **whether to attach the cookie to a subsequent request**, based on the relationship between the **initiator site** and the **target site**.

Example server response setting a session cookie:

```http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=<hidden-value>; Path=/; HttpOnly; SameSite=Lax
```

A subsequent request permitted to carry the cookie sends:

```http
GET /lab/probe HTTP/1.1
Host: localhost:8080
Cookie: JSESSIONID=<hidden-value>
```

The `Cookie` request header **does not repeat attributes** such as `HttpOnly`, `SameSite`, `Path`, or `Secure`. Those attributes are metadata stored in the cookie jar and evaluated **before the browser constructs the `Cookie` request header**.

**Four questions to keep separate:**

1. Did the browser **store** the cookie? Was `Set-Cookie` rejected?
2. Does the cookie **match the target URL** in hostname/domain, path, scheme, expiration, and partitioning?
3. Does `SameSite` **allow sending in the current interaction context**?
4. Was the request actually sent, did it pass CORS/CSRF/authentication, and was script **allowed to read** the response?

You cannot use `document.cookie` to verify an `HttpOnly` cookie: the cookie can exist and be sent by the browser even while JavaScript cannot read it. Nor can you use `response.headers.get("set-cookie")` as evidence of cookie presence or absence, because `Set-Cookie` is forbidden from Fetch API exposure.

## 2. Separating `origin`, `site`, hostname, and port

**Origin** is the tuple **scheme + hostname + port**. By contrast, **schemeful site** generally depends on **scheme + registrable domain** (eTLD+1), ignoring port; for `localhost` and IP addresses, browsers apply host-specific rules.

| Source page | Target endpoint | Origin | Site (typical) |
| --- | --- | --- | --- |
| `http://localhost:8080` | `http://localhost:8080` | Same-origin | Same-site |
| `http://localhost:8081` | `http://localhost:8080` | Cross-origin due to port | **Same-site** |
| `http://127.0.0.1:8081` | `http://localhost:8080` | Cross-origin due to hostname and port | **Cross-site** |
| `https://shop.example.test` | `https://api.example.test` | Cross-origin due to hostname | **Same-site** (`https://example.test`) |
| `https://idp.other.test` | `https://shop.example.test` | Cross-origin | **Cross-site** |
| `http://shop.example.test` | `https://shop.example.test` | Cross-origin due to scheme | **Cross-site** under schemeful site |

This is why you must never say "if it is cross-origin, `SameSite=Lax` always blocks cookies." A request from `https://app.example.test` to `https://api.example.test` is **cross-origin yet same-site**, so Lax/Strict cookies can still be sent if `fetch` uses the appropriate credentials mode and other cookie constraints pass.

### Never use ports as a cookie boundary

Cookies **are not partitioned by port**. A host-only cookie set for `localhost` with `Path=/` can be sent to both ports 8080 and 8081 on **the same hostname**. Therefore, a lab using both ports must keep both servers under your control—never run an **untrusted** service on the same hostname and a different port alongside a real app.

### Schemeful site changes HTTP → HTTPS outcomes

Two URLs sharing a registrable domain yet differing in `http` vs. `https` can be treated as **cross-site** for `SameSite`. When debugging, record the scheme on **both source and target**. A redirect chain from a legacy HTTP page to an HTTPS site can trigger different SameSite behavior than an all-HTTPS flow, alongside mixed content, `Secure`, and HSTS constraints.

## 3. `Strict`, `Lax`, `None`: foundational decision matrix

| Cookie attribute | **Same-site** request matching cookie scope | Cross-site **top-level GET navigation** | Cross-site **top-level POST** | Cross-site `fetch`, subresource, or iframe |
| --- | --- | --- | --- | --- |
| **`SameSite=Strict`** | Usually sent | **Not sent** | **Not sent** | **Not sent** |
| **`SameSite=Lax`** | Usually sent | **Usually sent** on safe methods | **Usually not sent** | **Usually not sent** |
| **`SameSite=None; Secure`** | May be sent | May be sent | May be sent | May be sent, **subject to** third-party cookie policy |

The words "may" and "usually" are deliberate: the cookie must still satisfy `Domain`, `Path`, `Secure`, expiration, partition key, cookie-jar policy, and browser rules. `None; Secure` **does not force** browsers to accept third-party cookies when third-party cookie blocking is active.

### `Strict`

`Strict` confines the cookie to **same-site contexts**. It protects sensitive sessions and actions well, yet can make a user clicking a link from an email or partner site **temporarily appear logged out** on that very first navigation request. If the app automatically creates a brand-new session on that landing request, behavior becomes even harder to follow. Test deep links, redirects, and login journeys carefully.

### `Lax`

`Lax` allows cookies in same-site contexts plus certain **cross-site top-level navigations using safe methods**, notably GET. **Cross-site form POSTs** normally do not carry Lax cookies. `Lax` is a practical compatibility choice for many session-based sites reached via links, yet **cannot replace CSRF tokens**: **same-site** cross-origin requests still carry cookies, and GET must never trigger side effects.

### `None; Secure`

`None` allows cookies across broader cross-site contexts—often needed for embedded scenarios or callback POSTs—but modern browsers require **`Secure`**. Such cookies work only over secure transport, primarily HTTPS; `localhost` may receive browser exceptions. Because `None` widens where browsers attach credentials automatically, re-evaluate CSRF, session policies, origin trust, CORS, and third-party cookie restrictions.

**Never recommend switching all session cookies to `SameSite=None` just because an SSO or checkout step failed.** First determine which request lacked the cookie, from which site, using which method, whether redirects/iframes were involved, and whether the auth protocol truly needs the session on that callback.

## 4. Crucial trap: omitted `SameSite` vs. explicit `SameSite=Lax`

Several browsers default to Lax **when a cookie omits the `SameSite` attribute**. However, that default mode in some browsers can be **more permissive than explicit `Lax`**—for instance, allowing newly issued cookies **within roughly two minutes** to accompany certain **cross-site top-level POSTs**.

```http
Set-Cookie: DEMO=<hidden>; Path=/; HttpOnly
```

must not be treated as strictly identical to:

```http
Set-Cookie: DEMO=<hidden>; Path=/; HttpOnly; SameSite=Lax
```

**Testing consequence:** a cross-site POST run **immediately after login** might carry the cookie in a browser applying the "Lax-by-default" grace window and **omit** it a few minutes later, creating hard-to-reproduce bugs. With **explicit `SameSite=Lax`**, that grace exception does not apply. Never design features relying on that temporary window.

Browsers and versions vary. Always record **browser name/version, whether `SameSite` was set explicitly, when the cookie was issued, and the actual request**. When auditing policy, inspect the live `Set-Cookie` header delivered to the browser rather than inferring from a properties file.

## 5. `HttpOnly`, `Secure`, `Domain`, `Path`, and `Partitioned` are not `SameSite`

| Attribute | Primary rule | Common mistake |
| --- | --- | --- |
| `HttpOnly` | Page JavaScript cannot read cookie via `document.cookie` | Assuming cookie is missing because Console doesn't see it |
| `Secure` | Restricts sending cookie over insecure channels, with loopback exceptions | Local HTTP fails to mirror HTTPS production |
| `Domain` | Determines host-only vs. subdomain-wide scope | Cookie exposed to untrusted subdomains or domain mismatch |
| `Path` | Restricts which request paths receive the cookie | Callback `/login/oauth2/code/...` lacks cookie scoped to `/app` |
| `Expires`/`Max-Age` | Controls lifetime; `Max-Age=0` normally deletes cookie | Cookie expires immediately or fails deletion due to scope mismatch |
| `SameSite` | Evaluates same-site/cross-site request context | Deep link, iframe, or callback POST lacks session |
| `Partitioned` (CHIPS) | Partitions certain cookies by top-level site in supporting browsers | Cookie sits in a different partition from the top-level session |
| `__Host-` prefix | Requires `Secure`, `Path=/`, and no `Domain` in supporting browsers | Browser rejects cookie failing any requirement |

`Partitioned` cookies and the Storage Access API help in specific embedded designs; they **do not turn a traditional session cookie into one shared freely across all top-level sites**. If building a third-party widget, test against partition keys, browser support, and active policies rather than assuming `SameSite=None; Secure` suffices.

### Distinguishing setting a cookie from sending a cookie

A response containing:

```http
Set-Cookie: JSESSIONID=<hidden>; Path=/; HttpOnly; Secure; SameSite=Lax
```

only means the server **asked** the browser to store the cookie. The browser can still **reject** it due to scheme, domain, or policy. Once stored, subsequent requests evaluate sending conditions. When debugging, inspect both **Network → Response Headers/Response Cookies** and **Application/Storage → Cookies**, then inspect **Request Cookies on each actual request**.

## 6. Designing the measurement: inspect cookies only on actual requests

A solid test determines:

```text
Which site initiated the action?
    ↓
Top-level navigation, form POST, fetch, iframe, or subresource?
    ↓
Is the final actual request method GET or POST?
    ↓
Was the cookie already stored beforehand? What are its actual attributes?
    ↓
Does the actual request carry Cookie: JSESSIONID?
    ↓
Did Spring Security / Controller recognize the original session?
    ↓
Does the request require CSRF, authorization, or state/nonce checks?
```

In the lab, emit only a **dummy session** and boolean status flags. Never reflect real session IDs or tokens in JSON, URLs, logs, or HTML. On error responses, never treat `403` as proof that the browser sent or withheld cookies: CSRF, CORS, authorization, and the HTTP firewall reject at different stages.

### Evidence from DevTools

Open DevTools before acting, enable **Preserve log**, and set the filter to **All** so navigations, iframes, form POSTs, redirects, and subresources appear alongside Fetch/XHR. On each actual request, check **Request URL, Method, `Cookie`, `Origin`, `Sec-Fetch-Site` (if present), status, and redirect chain**. Check the cookie jar after each response; never use `document.cookie` to verify `HttpOnly` sessions.

### Evidence from the server side

A safe GET endpoint can return:

```json
{
  "hasSessionMarker": true,
  "sessionCookiePresent": true
}
```

It **never** lets the frontend infer "the user is authorized to access protected data"; the marker exists solely for the lab. The endpoint **must never call `getSession(true)`** while measuring cookies: creating a fresh session can mask the fact that **the original session cookie was withheld**.

## 7. Safe lab layout: dummy session and three source pages

Set up **two learner-controlled HTTP servers** and a dummy session:

| Component | URL | Role |
| --- | --- | --- |
| Spring Boot Servlet | `http://localhost:8080` | Issues `JSESSIONID` cookie and inspects sessions |
| Session initializer page | `http://localhost:8080/lab/start` | Stores a dummy marker in the session |
| Session probe endpoint | `http://localhost:8080/lab/probe` | Read-only GET returning `hasSessionMarker` without creating sessions |
| Same-origin legitimate form | `http://localhost:8080/lab/form` | Demonstrates a POST carrying a CSRF token |
| Cross-origin, **same-site** source | `http://localhost:8081/source.html` | Compares cookie behavior across ports |
| **Cross-site** source | `http://127.0.0.1:8081/source.html` | Tests links, POSTs, `fetch`, images, and iframes |

```mermaid
flowchart TD
    A["localhost:8080/lab/start"] --> S["Session stores marker LAB_STARTED"]
    B["localhost:8081/source.html"] --> P["GET/POST to localhost:8080"]
    C["127.0.0.1:8081/source.html"] --> P
    P --> D{"Did browser send JSESSIONID?"}
    D -- "Yes" --> E["Server can find LAB_STARTED"]
    D -- "No" --> F["Server sees no prior marker"]
    E --> G["CsrfFilter separately checks unsafe POST"]
    F --> G
    G --> H["State changes only when token and session are valid"]
```

**Intentional limitations:** the session holds only a dummy marker and dummy note—no real user accounts, no emails, and no external organization origins. Loopback HTTP is suitable for comparing `Strict`/`Lax` across site contexts. **Never** use it for final conclusions about `Secure`, `SameSite=None`, third-party cookies, or HSTS in production: those require a dedicated HTTPS test setup.

### Journey matrix to vary independently

| Variable | Values to test |
| --- | --- |
| Cookie attribute | `Strict`, `Lax`; `None; Secure` over HTTPS |
| Source | Same-origin, cross-origin same-site, cross-site |
| Initiator | GET link, form POST, `fetch`, iframe, image |
| Redirect | No redirect, 303 to GET, 307 preserving POST |
| Browser | Chromium, Firefox, WebKit per environment |
| Cookie age | Freshly set vs. aged cookie; especially when `SameSite` is **omitted** |
| State | Whether session marker is readable, whether POST updates dummy note |

For reproducible results, start each case in a fresh browser context or clear lab cookies, then **initialize the backend marker** before visiting the source page.

## 8. Spring Boot Servlet config to toggle between `Strict` and `Lax`

The lab requires Java 17+, Spring Boot 3.x, and Spring Security Servlet 6.x with these dependencies:

```text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-thymeleaf
spring-boot-starter-test        (test scope)
spring-security-test           (test scope)
```

`application.properties` for the `Lax` run:

```properties
server.port=8080
server.servlet.session.cookie.same-site=lax
server.servlet.session.cookie.http-only=true
```

To test `Strict`, **stop/restart the test backend** with:

```properties
server.servlet.session.cookie.same-site=strict
```

`server.servlet.session.cookie.same-site` is supported by Spring Boot for session cookies in matching servlet setups (e.g., auto-configured Tomcat/Jetty and Spring Session Servlet). Still, **inspect the live `Set-Cookie` in DevTools**: containers, Spring Session, proxies, or customizers can have the final word on the cookie.

**Never set `server.servlet.session.cookie.same-site=none` in an HTTP lab and infer HTTPS production behavior.** When testing `None`, configure HTTPS and ensure the cookie actually carries `Secure`; observe whether the browser accepts it or blocks third-party cookies. Localhost exceptions are not production standards.

### Security configuration: keep CSRF enabled

Create `BrowserSameSiteSecurity.java`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class BrowserSameSiteSecurity {

    @Bean
    SecurityFilterChain labChain(
            HttpSecurity http,
            CorsConfigurationSource labCors) throws Exception {

        http
            // Grant CORS only to the non-sensitive probe endpoint.
            .cors(cors -> cors.configurationSource(labCors))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/lab/**").permitAll()
                .anyRequest().denyAll())
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    new HttpSessionCsrfTokenRepository())
                .csrfTokenRequestHandler(
                    new XorCsrfTokenRequestAttributeHandler()));

        return http.build();
    }

    @Bean
    CorsConfigurationSource labCors() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of(
            "http://localhost:8081",
            "http://127.0.0.1:8081"));
        config.setAllowedMethods(List.of("GET"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration(
            "/lab/probe", config);
        return source;
    }
}
```

Here `permitAll()` **does not disable CSRF**. `POST /lab/change` still requires a CSRF token. The CORS allow-list applies **only to GET `/lab/probe` returning dummy booleans**, covering the two learner-owned origins solely to observe responses. Never copy this allow-list to let untrusted origins read real session data in production.

Granting CORS on `/lab/probe` lets source-page script read `{hasSessionMarker: true/false}`. **This is an intentional cookie-measurement instrument**, not a pattern for endpoints returning personal profiles. Without CORS, requests could still hit the server while JavaScript is blocked from reading responses, forcing cookie inspection purely into DevTools and automation.

## 9. Controller: initialize the marker once, keep later probes session-safe

Create `SameSiteLabController.java`. All state lives strictly in the test session; there are no user accounts or databases:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import java.util.Base64;
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseBody;

@Controller
@RequestMapping("/lab")
public class SameSiteLabController {

    private static final String MARKER = "LAB_STARTED";
    private static final String NOTE = "LAB_NOTE";

    private boolean hasMarker(HttpServletRequest request) {
        // IMPORTANT: false means DO NOT create a new session.
        HttpSession session = request.getSession(false);
        return session != null &&
            Boolean.TRUE.equals(session.getAttribute(MARKER));
    }

    private boolean sessionCookiePresent(HttpServletRequest request) {
        Cookie[] cookies = request.getCookies();
        if (cookies == null) return false;
        for (Cookie cookie : cookies) {
            // Lab uses default JSESSIONID name; never read value.
            if ("JSESSIONID".equals(cookie.getName())) return true;
        }
        return false;
    }

    @GetMapping("/start")
    @ResponseBody
    ResponseEntity<Map<String, String>> start(
            HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute(MARKER, true);
        session.setAttribute(NOTE, "initial@lab.test");
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("message", "lab-session-initialized"));
    }

    @GetMapping("/probe")
    @ResponseBody
    ResponseEntity<Map<String, Boolean>> probe(
            HttpServletRequest request) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "hasSessionMarker", hasMarker(request),
                "sessionCookiePresent", sessionCookiePresent(request)));
    }

    @GetMapping("/state")
    @ResponseBody
    ResponseEntity<Map<String, String>> state(
            HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        String note = session == null ? "no-session" :
            String.valueOf(session.getAttribute(NOTE));
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("note", note));
    }

    @GetMapping("/form")
    String form(HttpServletRequest request, Model model) {
        model.addAttribute("hasMarker", hasMarker(request));
        return "lab-form";
    }

    @PostMapping("/change")
    @ResponseBody
    ResponseEntity<Map<String, Object>> change(
            HttpServletRequest request,
            @RequestParam("note") String note) {
        HttpSession session = request.getSession(false);
        if (!hasMarker(request) || session == null) {
            return ResponseEntity.status(HttpStatus.FORBIDDEN)
                .body(Map.of("changed", false));
        }
        if (note.length() > 80 || !note.endsWith("@lab.test")) {
            return ResponseEntity.badRequest()
                .body(Map.of("changed", false));
        }
        session.setAttribute(NOTE, note);
        return ResponseEntity.ok(Map.of(
            "changed", true, "note", note));
    }

    @GetMapping(
        value = "/pixel",
        produces = MediaType.IMAGE_GIF_VALUE)
    @ResponseBody
    ResponseEntity<byte[]> pixel() {
        byte[] gif = Base64.getDecoder().decode(
            "R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs=");
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(gif);
    }
}
```

**Controller design intent:**

- `/lab/start` **creates the session and marker**; it is a lab-only setup step, not an example of mutating business state over GET. In production, keep safe methods strictly read-only; here it serves as test fixture initialization.
- `/lab/probe` calls `getSession(false)` so it **never creates a new session** when SameSite blocks the cookie.
- `/lab/state` reads the dummy note so you can verify tokenless POSTs did not alter state.
- `/lab/change` writes only when the marker, valid CSRF token, and dummy input are present. `CsrfFilter` runs ahead of the controller, returning `403` without a token.
- `/lab/pixel` lets you observe **`<img>` subresource** requests; the image can load even while source script cannot read responses.

**Distinguishing `sessionCookiePresent` from `hasSessionMarker`:** a cookie may be present yet point to an expired or missing server session. In that case `sessionCookiePresent=true` and `hasSessionMarker=false`. Never assume "cookie sent = authenticated"; the marker is purely dummy lab state.

### Handling `Cookie` safely on the backend

The controller inspects **only the cookie name** to return a boolean, never reading `cookie.getValue()`. In production logs, never print `Cookie`/`Set-Cookie`, tokens, or session IDs. If your real application renames the session cookie away from `JSESSIONID` or uses a custom Spring Session cookie, update checks to match the real cookie name.

## 10. Same-origin form: positive control confirming CSRF still works

Place `src/main/resources/templates/lab-form.html` in the **example project**:

```html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="utf-8">
  <title>SameSite lab — same-origin form</title>
</head>
<body>
  <h1>Legitimate same-origin form</h1>
  <p>Has session marker: <span th:text="${hasMarker}">false</span></p>

  <form method="post" action="/lab/change">
    <label for="note">Dummy note</label>
    <input id="note" name="note"
           value="changed-by-valid-form@lab.test"
           maxlength="80" required>

    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">
    <button type="submit">Submit POST with CSRF</button>
  </form>

  <p>
    <a href="/lab/state">Inspect same-session state</a>
  </p>
</body>
</html>
```

Open `/lab/start` first, then `/lab/form` in the **same browser context**. Thymeleaf renders the hidden `_csrf` field with the token exposed by `CsrfTokenRequestHandler`. With `XorCsrfTokenRequestAttributeHandler`, this field holds the **masked token**, while the expected raw token lives in the session.

Submitting the valid form sends `JSESSIONID` and `_csrf`; the server resolves the token and lets the controller save the dummy note, returning JSON `{"changed":true,...}`. This is your positive control: **the backend really can process the POST when both cookie and CSRF are valid**.

**Thymeleaf note:** some `th:action` configurations automatically emit a hidden CSRF field. Because this lab template declares the field explicitly, it uses plain HTML `action` to avoid emitting duplicate fields with differing values. Apps using a non-root context path should construct context-aware URLs instead of hard-coding lab paths.

### Why don't cross-site form POSTs carry a token?

A cross-site page can **submit a form** to `/lab/change`, yet SOP normally prevents it from reading the token rendered on `/lab/form`. We intentionally test a form **without `_csrf`** to confirm `CsrfFilter` blocks side effects regardless of whether SameSite sends or withholds the cookie.

## 11. Shared source page: link, form, fetch, image, and iframe

Create one `source.html` served from **two URLs**:

```text
http://localhost:8081/source.html
http://127.0.0.1:8081/source.html
```

This varies only the source page's **same-site/cross-site** relationship while keeping the target API and interactions identical.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>SameSite lab — source journey</title>
</head>
<body>
  <h1>Testing SameSite cookie journeys</h1>
  <p>Source page origin: <code id="origin"></code></p>
  <p>Target: <code>http://localhost:8080</code></p>

  <a id="external-link"
     target="_blank" rel="noopener"
     href="http://localhost:8080/lab/probe">
    Open top-level GET link to app
  </a>

  <form id="external-post"
        method="post"
        action="http://localhost:8080/lab/change"
        target="_blank">
    <input type="hidden"
           name="note" value="changed-by-external-form@lab.test">
    <!-- No _csrf field: strictly for lab CSRF testing. -->
    <button type="submit">Submit POST from source page</button>
  </form>

  <button id="fetch-probe">Cross-origin fetch with credentials</button>
  <button id="image-probe">Load image subresource</button>
  <button id="iframe-probe">Embed GET in iframe</button>
  <button id="redirect303">Test POST → GET redirect (303)</button>
  <button id="redirect307">Test POST-preserving redirect (307)</button>

  <div id="media"></div>
  <pre id="result" aria-live="polite">Not run yet.</pre>

  <script>
    const API = "http://localhost:8080";
    const result = document.querySelector("#result");
    const media = document.querySelector("#media");
    const show = text => { result.textContent = text; };

    document.querySelector("#origin").textContent =
      location.origin;

    document.querySelector("#fetch-probe")
      .addEventListener("click", async () => {
        try {
          const response = await fetch(`${API}/lab/probe`, {
            mode: "cors",
            credentials: "include",
            cache: "no-store"
          });
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          const data = await response.json();
          show(JSON.stringify(data, null, 2));
        } catch (error) {
          show(`Cannot read response: ${String(error)}`);
        }
      });

    document.querySelector("#image-probe")
      .addEventListener("click", () => {
        const img = document.createElement("img");
        img.width = 1;
        img.height = 1;
        img.alt = "pixel test";
        img.src = `${API}/lab/pixel?case=image&n=${Date.now()}`;
        media.replaceChildren(img);
        show("Image requested; inspect Cookie in Network.");
      });

    document.querySelector("#iframe-probe")
      .addEventListener("click", () => {
        const frame = document.createElement("iframe");
        frame.title = "Iframe session probe";
        frame.width = "400";
        frame.height = "130";
        frame.src = `${API}/lab/probe?case=iframe&n=${Date.now()}`;
        media.replaceChildren(frame);
        show("Iframe requested; inspect actual GET in Network.");
      });

    function postToRedirect(path) {
      const form = document.createElement("form");
      form.method = "POST";
      form.action = path;
      form.target = "_blank";
      const field = document.createElement("input");
      field.type = "hidden";
      field.name = "note";
      field.value = "redirected@lab.test";
      form.append(field);
      document.body.append(form);
      form.submit();
      form.remove();
    }

    document.querySelector("#redirect303")
      .addEventListener("click", () => postToRedirect("/relay303"));

    document.querySelector("#redirect307")
      .addEventListener("click", () => postToRedirect("/relay307"));
  </script>
</body>
</html>
```

The page fires no state-changing requests on page load: every action is button-triggered. That makes before/after comparisons clean in DevTools and Playwright. `textContent` prints metadata rather than injecting JSON into `innerHTML`, and cookies, CSRF tokens, and session IDs are never printed.

### Why might the `iframe` fail to display JSON?

Spring Security Servlet normally emits `X-Frame-Options: DENY` or an app-configured CSP `frame-ancestors` header. That blocks **rendering the response inside an iframe**, yet Network still records the GET request to `/lab/probe`. The test checks the **`Cookie` request header on the iframe GET**, not forcing the iframe to render. Never disable `X-Frame-Options` in production just to make a test embed display.

### Why doesn't `<img>` need CORS to start loading?

A standard `<img>` can request a cross-origin resource without preflight; the browser blocks scripts from reading pixels if a canvas becomes tainted, yet the request itself still goes out. Here we inspect only **request cookies**, without trying to extract image bytes or track users.

## 12. Second static server: isolating the test source on loopback

To avoid `file://` opaque origins or `Origin: null`, serve `source.html` via a small **learner-owned** Node HTTP server.

In a separate lab folder:

```text
samesite-source-lab/
  source.html
  static-server.mjs
```

Create `static-server.mjs`:

```javascript
import http from "node:http";
import { readFile } from "node:fs/promises";

const html = await readFile(
  new URL("./source.html", import.meta.url)
);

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

  if (request.method === "POST" &&
      request.url === "/relay303") {
    response.writeHead(303, {
      "Location": "http://localhost:8080/lab/probe",
      "Cache-Control": "no-store"
    });
    response.end();
    return;
  }

  if (request.method === "POST" &&
      request.url === "/relay307") {
    response.writeHead(307, {
      "Location": "http://localhost:8080/lab/change",
      "Cache-Control": "no-store"
    });
    response.end();
    return;
  }

  response.writeHead(404, {
    "Content-Type": "text/plain; charset=utf-8"
  });
  response.end("Not found");
}).listen(8081, "127.0.0.1", () => {
  process.stdout.write("SameSite source: loopback port 8081\n");
});
```

Run:

```bash
node static-server.mjs
```

No external packages beyond Node.js are required. The server **never logs request headers, cookies, or form bodies**; it solely serves the page and issues lab redirects. Never bind publicly on a LAN or the internet. Because some OSes prefer IPv6 `::1` for `localhost` while this sample binds IPv4 `127.0.0.1`, if `localhost:8081` fails to connect, adjust your loopback listener or host mapping—**never** open the server to all network interfaces.

### What to understand about 303 and 307 redirects

- **303 See Other** instructs the browser to turn the POST into a **GET** to the `Location` URL. For a cross-site top-level GET navigation, `SameSite=Lax` is normally sent.
- **307 Temporary Redirect** preserves the **POST method and body** across the redirect. A Lax cookie is normally **not** sent on a cross-site top-level POST, and an actual POST missing a CSRF token must still be rejected.
- **302 Found** commonly converts POST to GET in modern browsers, yet never assume the method from the status code—inspect the actual request.
- **308 Permanent Redirect** preserves method/body like 307 without converting POST to GET.

Browsers evaluate the **redirect chain, site-for-cookies, and navigation context** when enforcing SameSite. Treat the rules above as starting expectations; **base final conclusions on the actual redirected request** in Network for the browser/version under test. Never perform state mutations on a redirected GET: safe methods must remain side-effect-free.

## 13. Session initialization step: verify the real cookie before leaving the site

Open a clean browser context and visit:

```text
http://localhost:8080/lab/start
```

The backend creates an `HttpSession` and stores `LAB_STARTED=true`. In Network for **that response**, verify `Set-Cookie` carries the session cookie with `SameSite=Lax` or `Strict` matching the active test case. **Redact the `JSESSIONID` value** when recording evidence. If no cookie/session was created, stop—do not blame SameSite for missing cookies later.

Next, open a **same-origin tab**:

```text
http://localhost:8080/lab/probe
```

Before leaving the site, the output should be:

```json
{
  "hasSessionMarker": true,
  "sessionCookiePresent": true
}
```

This positive control proves the cookie **was stored, the browser sends it to the same-origin API, and the server finds the session**. If either value is `false`, check cookie scope, session timeout, backend restarts, load balancers, or cookie policies before running cross-site journeys.

**Do not alter the session or cookies between measurements** unless login/logout itself is under test. If the server lacks the marker before opening an external link, SameSite measurements lose their baseline.

## 14. Journey 1: opening a deep link from an email or partner site

Suppose a user holds an active session on `http://localhost:8080`, then clicks a link to the app from a **cross-site** page:

```text
http://127.0.0.1:8081/source.html
    └── clicks top-level GET link
        └── http://localhost:8080/lab/probe
```

**With explicit `SameSite=Lax`:** top-level GET navigations normally send the cookie; the controller returns `hasSessionMarker=true`.

**With `SameSite=Strict`:** the **very first** request from another site into the app normally **withholds the Strict session cookie**; the controller sees `hasSessionMarker=false`. The cookie was not deleted from the browser—it was simply withheld in **this cross-site context**.

Once the browser lands on the app, a **subsequent same-site navigation or reload** can send the Strict cookie again. Consequently, the first landing page after a deep link can appear unauthenticated while the next click restores the session. Never assume automatically that the user was logged out or the cookie vanished.

| Request | Lax cookie | Strict cookie | Meaning |
| --- | --- | --- | --- |
| GET `/lab/probe` same-origin | Usually present | Usually present | Same-site |
| Cross-site top-level GET | Usually present | **Absent** on first hop | Lax permits safe top-level navigation |
| Internal GET after reaching target site | Usually present | May be present | Context may become same-site |
| Cross-site iframe GET | Usually absent | Absent | Not top-level navigation |

**Verification:** check `Cookie` on the **first actual GET** triggered by the link click, not just the cookie jar or a post-reload request. Across redirect chains, inspect each hop in Network with Preserve log enabled.

If session policy truly mandates `Strict`, design landing pages not to overwrite active sessions when the initial GET lacks cookies, and provide a clear UX prompt to continue into the site. Never weaken cookies to Lax or force re-login solely based on that initial navigation hop.

## 15. Journey 2: form POST from another site

From `http://127.0.0.1:8081/source.html`, click **Submit POST from source page**. The browser issues a top-level form navigation to `http://localhost:8080/lab/change` **without `_csrf`**.

With **explicit `SameSite=Lax`**, the session cookie is normally **withheld** on a cross-site top-level POST, just as with Strict. However, **the actual POST still reaches the backend**—SameSite governs the **cookie**, not blocking the HTTP request itself.

```http
POST /lab/change HTTP/1.1
Host: localhost:8080
Origin: http://127.0.0.1:8081
Content-Type: application/x-www-form-urlencoded
Sec-Fetch-Site: cross-site

note=changed-by-external-form%40lab.test
```

This request is illustrative; exact headers vary by browser. Because the form lacks `_csrf`, `CsrfFilter` rejects it before the controller mutates state, typically returning `403`.

**Testing note:** a POST arriving without a session cookie can cause `CsrfFilter` to resolve a deferred expected token and create a **new anonymous session** when rendering the error. The browser may store that new cookie depending on policy; therefore **never run consecutive cases without resetting the cookie jar**, and never mistake a new post-`403` session for the original session.

Clean single-case procedure:

1. Initialize the session marker in a **fresh** browser context.
2. Verify same-origin `/lab/probe` returns marker true.
3. Open the cross-site page **in the same context**.
4. Submit the form and inspect **Request Cookies** on the actual POST.
5. Verify HTTP `403` and no business update occurred.
6. Start a fresh context for the next case if the rejected POST issued a new cookie/session.

### Cross-origin yet **same-site** form

Repeat using `http://localhost:8081/source.html`, still posting to `localhost:8080`. This is **cross-origin yet same-site**. Lax/Strict cookies **can still be attached** to the POST, yet because `_csrf` is missing, the backend still blocks it.

**SameSite does not replace CSRF tokens**, particularly when a same-site subdomain or origin cannot be fully trusted. Because cookies ignore ports, the Node server on `localhost:8081` can even receive `JSESSIONID` when serving `source.html`. This lab owns both servers and logs nothing; never replicate this layout on a production host shared with untrusted services.

## 16. Journey 3: cross-origin same-site vs. cross-site SPAs

A frontend at `https://app.example.test` calling `https://api.example.test` is **cross-origin yet normally same-site**. Lax/Strict cookies can be sent to the API when all conditions align: target cookie scope, `Secure`/HTTPS, `fetch` with `credentials: "include"`, cookie policy, and backend CORS granting response read access.

```javascript
const response = await fetch("https://api.example.test/profile", {
  method: "GET",
  mode: "cors",
  credentials: "include"
});
if (!response.ok) throw new Error(`HTTP ${response.status}`);
const profile = await response.json();
```

This is an illustrative topology, not a real endpoint. **A host-only session cookie for `api.example.test` is enough for the browser to send it to that API**; you do not need `Domain=.example.test` merely because the frontend sits on another subdomain. Widening `Domain` exposes the cookie to subdomains that should never receive it.

If the frontend sits at `https://portal.other.test`, requests to `https://api.example.test` become **cross-site**. With Lax/Strict, fetch normally withholds the cookie **even with** `credentials: "include"` and **even when** CORS permits reading:

```javascript
// CORS may let JS read the response, yet SameSite still withholds the cookie.
fetch("https://api.example.test/profile", {
  mode: "cors",
  credentials: "include"
});
```

**Verify directly in the lab:** use the **Cross-origin fetch with credentials** button on `source.html`, switching between the two source origins:

| Source page | Origin vs. API | Site vs. API | Typical marker with Lax/Strict |
| --- | --- | --- | --- |
| `localhost:8081` | Cross-origin | Same-site | `hasSessionMarker=true` |
| `127.0.0.1:8081` | Cross-origin | Cross-site | `hasSessionMarker=false` |

In this lab, only GET `/lab/probe` returning **dummy booleans** grants CORS to both origins. Never treat this as advice to expose personal data to unowned origins. When observing, cross-check Request Cookies and server-side `getSession(false)` rather than reading `fetch` error strings alone.

## 17. Journey 4: iframes, images, and third-party cookie policies

From the **cross-site** page `http://127.0.0.1:8081/source.html`, click **Load image subresource** and then **Embed GET in iframe**. Both hit `localhost:8080`, yet neither is a top-level navigation.

| Cross-site request | Strict | Lax | None; Secure over HTTPS |
| --- | --- | --- | --- |
| `<img src="...">` | Not sent | Usually not sent | May be sent |
| `<iframe src="...">` | Not sent | Usually not sent | May be sent |
| `fetch(...,{credentials:"include"})` | Not sent | Usually not sent | May be sent |
| Top-level `<a href="...">` GET | Not sent | Usually sent | May be sent |

Even with `SameSite=None; Secure`, browsers may block or **partition** third-party cookies; some environments support the Storage Access API or CHIPS `Partitioned` for embedded widgets. **Never** assume the same session cookie works identically inside every iframe, top-level site, and browser.

### Testing images and iframes without confusing display policies

Open Network → All, click each button, select the **actual GET** `/lab/pixel` or `/lab/probe?case=iframe`, and inspect **Request Cookies** and any blocked reason.

- `X-Frame-Options: DENY` or CSP `frame-ancestors` can block **iframe rendering** even after the request reached the server.
- CSP `img-src` on the **source page** can block the image request before it hits the API.
- SameSite governs **whether cookies are sent**, not cross-origin DOM read permissions.
- CORS is normally not required for a browser to load a cross-origin image; reading pixels via canvas has separate tainting rules.

If your application intentionally supports partner embedding, verify user gestures, third-party storage policies, partition keys, authentication, and clickjacking defenses. Never disable `frame-ancestors` or flip every cookie to `None` just to make a demo iframe render.

## 18. Journey 5: 303 vs. 307 redirects from a POST

From the **cross-site** source page, test both redirect buttons, using a fresh browser context each time so an earlier POST cannot pollute the session.

303 flow:

```text
POST http://127.0.0.1:8081/relay303
  -> HTTP 303 See Other
     Location: http://localhost:8080/lab/probe
  -> Browser follows redirect with GET /lab/probe
```

Because the redirected hop is a **top-level GET navigation**, `SameSite=Lax` is normally allowed across sites, whereas Strict is normally withheld on that first hop. Still, browsers consider the **redirect chain / site-for-cookies** and context, so always inspect the actual redirected GET rather than assuming universal uniformity. Never place state changes on a redirected GET: safe methods must remain side-effect-free.

307 flow:

```text
POST http://127.0.0.1:8081/relay307
  -> HTTP 307 Temporary Redirect
     Location: http://localhost:8080/lab/change
  -> Browser follows redirect with POST preserving the original body
```

On a **cross-site top-level POST**, explicit Lax normally withholds cookies, as does Strict. The request still lacks `_csrf`, so `CsrfFilter` rejects it and the dummy note stays unchanged.

| Redirect | HTTP behavior | What to check for SameSite |
| --- | --- | --- |
| `302 Found` after POST | Most browsers switch to GET per modern rules | Never guess method; inspect actual request |
| `303 See Other` | Switches to GET | Lax may send on safe top-level navigation |
| `307 Temporary Redirect` | Preserves method/body | If still a cross-site POST, Lax is typically blocked |
| `308 Permanent Redirect` | Preserves method/body | Inspect like 307; does not convert POST to GET |

**Never move state-changing work onto GET** to "make callbacks Lax-compatible." GET must remain safe and read-only. If a real callback must record state, verify protocol state server-side; for payments, prefer signed webhooks or server-to-server verification APIs.

## 19. Journey 6: SSO/OAuth2/OIDC login with a GET callback

A typical federated login flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Spring Security App
    participant I as Identity Provider
    B->>A: GET /oauth2/authorization/demo
    A->>A: Store authorization request/state per config
    A-->>B: Redirect to IdP
    B->>I: GET authorize
    I-->>B: Redirect GET back to app with code, state
    B->>A: GET /login/oauth2/code/demo?code=...&state=...
    A->>A: Match state and exchange token via back channel
    A-->>B: Complete login/redirect
```

In Spring Security Servlet, the default OAuth2 authorization-code flow can use `HttpSessionOAuth2AuthorizationRequestRepository` to hold the authorization request in the session between initiation and callback. If the browser **withholds the session cookie on the callback**, the app cannot locate the saved state/authorization request and login fails.

**Cross-site GET callback from an IdP:**

- Explicit `SameSite=Lax` normally **sends cookies** on top-level GET navigations, suiting standard authorization-code redirects.
- `SameSite=Strict` normally **withholds cookies** on the initial cross-site GET from the IdP, breaking session-backed state correlation.
- `SameSite=None; Secure` can send cookies, subject to HTTPS, third-party policies, and threat modeling; do not switch to None reflexively just because "we use SSO."

**Never disable CSRF globally** across SSO-related paths. OAuth2 `state` and OIDC `nonce` protect protocol correlation; forms and unsafe endpoints still need dedicated CSRF protection. Standard GET callbacks differ from user POST forms and belong in their proper security filters.

### Common failure when Strict is too restrictive

The user starts login on the app, redirects to the IdP, and returns via the GET callback. The callback or failure handler reports "invalid state", "authorization request not found", or loops back to login. Always **inspect request cookies on the callback** and the authorization request repository rather than immediately blaming the IdP for bad codes.

If the callback crosses a reverse proxy or switches hostname, path, or scheme from where the session started, also check `Secure`, `Path`, `Domain`, forwarded headers, session store, and the emitted cookie. Cookie scope and session mismatches often mimic SameSite failures.

## 20. Journey 7: SSO/OIDC `response_mode=form_post`

Some identity integrations use `response_mode=form_post`: instead of redirecting with `code` and `state` in query parameters, the IdP renders an HTML form that the browser **POSTs** back to the app's callback.

```text
Browser on cross-site IdP
  └── HTML form POST /login/oauth2/callback/...
       ├─ Carries code/state per protocol
       └─ Not a natural top-level GET
```

**SameSite snag:** with explicit `SameSite=Lax` session cookies, a cross-site top-level POST normally **carries no cookie**. If Spring Security or integration code stores correlation state inside `HttpSession`, the callback misses the prior session and fails login even though the IdP returned valid `code`/`state`.

Evaluate fixes based on **protocol and threat model**, not cookie shortcuts:

1. Check whether the IdP and client design permit **GET redirect response mode** securely.
2. If cross-site POST is mandatory, assess cross-site cookie needs (`None; Secure` over HTTPS) alongside **state/nonce/CSRF**, session fixation, origin trust, cookie scope, and third-party cookie restrictions.
3. Consider an appropriate correlation repository for the flow that **never leaks state/tokens in URLs or permits forged callbacks**, following Spring Security and IdP documentation for your versions.
4. Scope any **CSRF exemption** strictly to the protocol callback when required, backed by `state`, authorization code, and issuer/audience verification—**never** apply `.csrf().disable()` application-wide.

**Never promise `SameSite=None; Secure` always solves it:** iframes, anti-tracking browsers, third-party cookie partitioning, expired sessions, and domain mismatches can still break SSO.

### Record compatibility facts instead of guessing

A useful SSO diagnostic notes: *Is IdP → app GET or POST?*; *Is the callback top-level or inside an iframe?*; *Did the actual request carry `JSESSIONID`?*; *What `SameSite`/`Secure` flags were issued?*; *Where are state/nonce/correlation stored?*; *Which Spring Security filter handled the callback?* Those facts beat guessing "SameSite broke SSO" from a single `401`/`403`.

## 21. Journey 8: returning from a payment gateway

A checkout flow typically traverses:

```mermaid
sequenceDiagram
    participant B as Browser
    participant M as Merchant App
    participant P as Payment Gateway
    B->>M: Open checkout with session cookie
    M-->>B: Redirect to payment page
    B->>P: Complete payment step
    P-->>B: Redirect GET or form POST back
    B->>M: Browser return / callback request
    P->>M: Server-to-server webhook (when configured)
    M->>M: Verify transaction state
    M-->>B: Result page
```

**Cross-site GET browser returns** normally carry `SameSite=Lax` cookies on safe top-level navigation, whereas `Strict` may drop the cookie on that first hop. **POST browser returns** may omit Lax cookies. If checkout embeds the gateway inside an iframe, third-party cookie controls and framing headers change the picture again.

Crucial architectural rule: **never treat a browser return URL by itself as proof of successful payment**. Users can close tabs, lose cookies, or forge return query parameters. Confirm order status through **cryptographically verified webhooks or server-to-server verification APIs**, handled idempotently and tied to non-secret order identifiers per protocol.

| Journey | SameSite risk | Resilient design |
| --- | --- | --- |
| Gateway redirects GET back to shop | Strict may withhold cookie on first hop | Safe landing page; verify order server-side |
| Gateway POSTs form back to shop | Lax usually withholds cookie | Never rely solely on browser session to finalize payment |
| Gateway embedded in iframe | Third-party cookies blocked/partitioned | Evaluate topology and browser support; avoid iframe state dependency |
| Server-to-server webhook | **Not subject to browser SameSite** | Verify signature/origin per contract; process idempotently |
| User reloads return page | Cookie may be sent on reload | Query verified status; never repeat charge/fulfillment |

**Never drop CSRF across the entire checkout flow** to accommodate a callback POST. If a specific external callback requires a narrow exemption by design, isolate its endpoint, enforce signature/state verification, and keep scope minimal. Avoid processing orders via side-effecting GETs.

## 22. Journey 9: login, session fixation, CSRF token rotation, and logout

`SameSite` decides **when the browser sends cookies** by context, whereas Spring Security authentication can **rotate the session ID or clear prior CSRF tokens**.

In typical Spring Security Servlet setups:

- After authentication succeeds, session fixation protection can **change the session ID** or adjust session attributes per config.
- `CsrfAuthenticationStrategy` can **clear pre-login CSRF tokens** along integrated auth paths.
- `CsrfLogoutHandler` can remove the CSRF token on logout.
- `DeferredCsrfToken` can defer generating the next token until a view or endpoint actually accesses it.

Thus after login, an SPA can hit `403` from holding a stale CSRF token **even while SameSite cookies are sent properly**. Conversely, an SSO callback can miss a session because SameSite withheld the cookie **before** authentication finished. Those two failures occur at **two completely different stages**.

| Symptom | Possibly SameSite? | What else to check |
| --- | --- | --- |
| IdP GET callback misses auth request | Yes, especially Strict | Session scope, redirect_uri, state, repository, proxy |
| IdP POST callback lacks Lax cookie | Yes | `response_mode=form_post`, None; Secure, anti-CSRF/state |
| Login succeeds, yet SPA's first POST returns `403` | Possible, **not certain** | CSRF token invalidation, session ID rotation, fresh bootstrap |
| Logout POST fails to execute | Could lack cookie or lack token | `CsrfFilter`, `LogoutFilter`, request method, actual POST |
| After logout, external link no longer sees old session | Likely **working as intended** | Whether session invalidated and cookie deleted |
| Two same-site tabs receive different sessions | Not SameSite by default | Path/domain, session timeout, gateway, browser partitioning |

**Never enable `GET /logout` instead of POST just because Lax sends cookies on cross-site top-level GETs.** A GET logout can be triggered externally via navigation or image/link tags; logout mutates state and requires proper anti-forgery protection.

### Cross-site login failures are not solved by removing `HttpOnly`

`HttpOnly` does not control whether browsers send cookies—it stops JavaScript from reading them. If a callback lacks a cookie due to SameSite or cookie scope, **disabling `HttpOnly` solves nothing** while increasing XSS impact. Never tweak cookie flags or scope without first inspecting actual `Set-Cookie` and request cookies.

## 23. Journey 10: top-level navigation, popups, and iframes behave differently

The exact same target URL `/lab/probe` experiences different site contexts depending on how it opens:

```text
(a) Click top-level link from another site
    -> Target site becomes top-level document

(b) Open popup/new tab from another site
    -> New top-level document, initiated by another page

(c) Embed iframe inside another site
    -> Target site is only a nested browsing context

(d) fetch GET from script on another site
    -> Does not replace top-level page

(e) <img src="/lab/pixel"> on another site
    -> Subresource
```

`Lax` specifically carves out certain **top-level safe-method navigations**; it grants no such exception to iframes, `fetch`, or images. `Strict` withholds cookies on initial cross-site navigations; `None; Secure` permits more contexts yet remains subject to browser privacy policies.

Redirects and `window.open()` can also preserve the **initiator site** across navigation steps. When testing across browsers, **record how navigation started** (link click, form submit, redirect, address bar, reload), never just "GET /lab/probe."

### Typing a URL into the address bar differs from clicking a cross-site link

Opening a URL from the address bar typically runs with `Sec-Fetch-Site: none` or user-initiated context, whereas clicking a link on another site runs with cross-site context. Therefore **never use `page.goto()` straight to the API** as a substitute for testing "user clicks link from email/IdP."

A valid browser test requires a **real source page** and a real click/submit along the journey. Manual requests via `curl` or Playwright's `context.request` also fail to reproduce browser `site-for-cookies`.

## 24. DevTools: inspect cookies on the **actual request**, not just the cookie jar

Menu locations vary across Chrome, Edge, and Firefox versions, yet the investigation sequence is consistent:

1. Open DevTools → **Network** before starting the journey; enable **Preserve log**.
2. In a fresh test browser context, visit `/lab/start` to set the marker.
3. On `/lab/start`'s response, inspect `Set-Cookie`: name, `Path`, `HttpOnly`, `Secure`, `SameSite`, domain, and any blocked reason.
4. In **Application/Storage → Cookies**, confirm the cookie was **stored** for the API host.
5. Trigger one action from the **intended source origin**: link, POST, iframe, or fetch.
6. Select the **actual request to `localhost:8080`** in Network and inspect Request Headers / Request Cookies. Separate `OPTIONS` from the actual POST if preflighted.
7. Record **whether `JSESSIONID` is present** without copying its value. Note `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`, `Origin`, and method when shown.
8. Inspect the server response; on GET `/lab/probe`, compare `hasSessionMarker` and `sessionCookiePresent`.
9. For POSTs, check whether `CsrfFilter` blocked it or the controller ran; **never** diagnose SameSite from status `403` alone.
10. Reset the browser context and cookies before the next scenario.

### Signal interpretation table

| Signal | What it proves | What it does NOT prove |
| --- | --- | --- |
| `Set-Cookie` on response | Server **requested** setting the cookie | Browser accepted and stored it |
| Cookie listed in Application | Browser holds a cookie for that host/scope | Cookie was sent on a specific request |
| Request has `Cookie: JSESSIONID` | Browser sent a cookie with that name | Server still holds that session |
| `sessionCookiePresent=true` | Lab cookie name arrived on the request | Session is authenticated or authorized |
| `hasSessionMarker=true` | Server found the test session containing the marker | A real user is logged in |
| `Sec-Fetch-Site: cross-site` | Browser signaled cross-site request context | Sole reason a cookie was missing |
| `403` on form POST | Server rejected the request | Whether cookies were sent or blocked by SameSite |
| No response readable by JS | Browser may have blocked CORS/CSP/network | Request never reached the server |

### `Cookie` present yet marker absent

If a request carries `JSESSIONID` while `hasSessionMarker=false`, do not assume a "SameSite bug." The cookie may point to an expired session, a restarted server, a non-shared cluster node, a colliding cookie path/domain, or overwritten session data. SameSite does not decide **whether the server still remembers the session**.

## 25. Diagnostic matrix for common user journeys

| Symptom | Possible SameSite link | What to verify next |
| --- | --- | --- |
| Looks logged out on first click from email link | Strict withholds cookie on cross-site GET | Still in cookie jar? Next internal navigation sees marker? |
| Link works, yet partner form POST fails | Lax allows top-level GET, blocks cross-site POST | Actual POST Cookie, CSRF, callback contract |
| Subdomain SPA lacks cookie when calling API | Possible schemeful site or credentials mode | `credentials:"include"`, host, path, HTTPS, CORS |
| Cross-site SPA sees valid ACAO yet lacks session | Lax/Strict blocks cookie on cross-site fetch | SameSite, cookie scope, browser privacy settings |
| Embedded iframe appears logged out | Third-party cookie withheld or partitioned | `None; Secure`, partitioning, Storage Access, frame headers |
| IdP popup/redirect loses state | Strict, or `form_post` callback under Lax | Callback method, session repository, state/nonce |
| Payment GET browser return loses session | Strict, or cookie scope/HTTPS mismatch | Is there a server-verified webhook? |
| Payment POST return lacks session | Lax/Strict cross-site POST | Never rely on browser session to confirm payment |
| Cross-site form lacks cookie yet returns `403` | SameSite may have withheld cookie | Did CSRF reject before the controller? |
| Freshly set cookie with omitted SameSite travels on POST | Possible Lax-by-default grace window | Compare explicit Lax, cookie age, and browser |
| `None; Secure` cookie still absent in iframe | Third-party cookie restriction/partitioning | Browser/version, user interaction, HTTPS |
| `403` after login even though cookie is present | Unlikely SameSite | CSRF token rotation, authorization, session timeout |
| Cross-origin fetch sends cookie yet JS reports CORS error | Sending cookies and reading responses are separate | ACAO/ACAC/preflight/CSP |
| HSTS upgrades HTTP to HTTPS | Schemeful site and `Secure` behavior change | Redirect chain and actual external URLs |
| Fails only in multi-node environment | Not SameSite by default | Session replication, LB affinity, proxy `Set-Cookie` |

**Rule:** a single failure can involve multiple layers. Attribute an issue to SameSite only after proving **the cookie was stored and matches the URL**, yet **was withheld in the cross-site context** while the **same cookie was sent in a same-site control**.

## 26. MockMvc: confirming server sessions and CSRF work independently of browser policy

`MockMvc` verifies **server-side logic**, yet **has no browser cookie jar or SameSite enforcement**. In MockMvc tests, `.session(session)` attaches `MockHttpSession` directly to the request; that does not mean a browser would send `JSESSIONID` on a cross-site POST.

Spring Boot Test + Spring Security Test example:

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
class SameSiteLabMvcTest {

    @Autowired MockMvc mvc;

    @Test
    void probeDoesNotCreateSessionWhenNoneWasSent() throws Exception {
        MvcResult result = mvc.perform(get("/lab/probe"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.hasSessionMarker").value(false))
            .andExpect(jsonPath("$.sessionCookiePresent").value(false))
            .andReturn();

        assertNull(result.getRequest().getSession(false));
    }

    @Test
    void sameSessionCanReadMarker() throws Exception {
        MvcResult start = mvc.perform(get("/lab/start"))
            .andExpect(status().isOk())
            .andReturn();

        MockHttpSession session = (MockHttpSession)
            start.getRequest().getSession(false);
        assertNotNull(session);

        mvc.perform(get("/lab/probe").session(session))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.hasSessionMarker").value(true));
    }

    @Test
    void legitimateFormWorksButCrossOriginFormWithoutCsrfDoesNot()
            throws Exception {

        MvcResult start = mvc.perform(get("/lab/start"))
            .andExpect(status().isOk())
            .andReturn();
        MockHttpSession session = (MockHttpSession)
            start.getRequest().getSession(false);

        // GET Thymeleaf form creates/exposes masked CSRF token.
        MvcResult form = mvc.perform(get("/lab/form")
                .session(session))
            .andExpect(status().isOk())
            .andReturn();

        CsrfToken token = (CsrfToken)
            form.getRequest().getAttribute("_csrf");
        assertNotNull(token);

        // Valid form, same-origin in server logic.
        mvc.perform(post("/lab/change")
                .session(session)
                .param("note", "valid@lab.test")
                .param(token.getParameterName(), token.getToken()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.changed").value(true));

        // Cross-origin form is just Origin metadata in MockMvc;
        // it carries no actual CSRF token.
        mvc.perform(post("/lab/change")
                .session(session)
                .header("Origin", "http://127.0.0.1:8081")
                .param("note", "forged@lab.test"))
            .andExpect(status().isForbidden());

        mvc.perform(get("/lab/state").session(session))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.note").value("valid@lab.test"));
    }

    @Test
    void corsAllowsOnlyProbeMetadataForTestSources() throws Exception {
        mvc.perform(get("/lab/probe")
                .header("Origin", "http://127.0.0.1:8081"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "http://127.0.0.1:8081"))
            .andExpect(header().string(
                "Access-Control-Allow-Credentials", "true"));
    }
}
```

The form path uses the **token exposed by the handler during the GET render**, rather than injecting a raw token that the XOR handler might reject. The negative test confirms **a tokenless POST leaves data unchanged** even with the same server session attached.

### Why doesn't this test prove `SameSite=Lax`?

`MockMvc` lacks the browser algorithm that decides whether to send cookies based on initiator site. `.session(session)` always attaches whatever session the test provides. We need **real-browser** tests to verify `Strict`, `Lax`, `None`, and redirects/iframes. The difference between MockMvc and Playwright is **intentional**, not contradictory.

### Additional server tests to include

If your app defines multiple `SecurityFilterChain` beans, a custom session repository, or a reverse proxy, write tests covering the exact chain matching each route. A `200` from a Spring MVC controller in MockMvc does not guarantee the browser sees identical cookies and headers after passing through a gateway.

## 27. Playwright: measuring `SameSite` via real navigation

Prepare in a **separate test project** with Node.js:

```bash
npm install --save-dev @playwright/test
npx playwright install chromium
```

Start Spring Boot on port 8080 with `SameSite=Lax` and the Node static server on port 8081. Create `tests/samesite-journey.spec.ts`:

```typescript
import { test, expect, Page } from "@playwright/test";

const API = "http://localhost:8080";
const SAME_SITE_SOURCE = "http://localhost:8081/source.html";
const CROSS_SITE_SOURCE = "http://127.0.0.1:8081/source.html";

// "Lax" or "Strict" must match the server config
// and live Set-Cookie, not an arbitrary test assumption.
const EXPECTED = process.env.TEST_SAMESITE || "Lax";

async function initializeSession(page: Page) {
  const start = await page.goto(`${API}/lab/start`);
  expect(start?.ok()).toBe(true);

  const cookies = await page.context().cookies(API);
  const session = cookies.find(cookie => cookie.name === "JSESSIONID");
  expect(session).toBeDefined();
  expect(session?.sameSite).toBe(EXPECTED);

  // Same-origin control: session marker is stored.
  const probe = await page.goto(`${API}/lab/probe`);
  expect(probe?.ok()).toBe(true);
  const data = await probe!.json();
  expect(data.hasSessionMarker).toBe(true);

  // Never log session.value!
}

test("Lax allows cross-site top-level GET; Strict normally does not",
  async ({ context, page: victim }) => {
    await initializeSession(victim);

    const source = await context.newPage();
    await source.goto(CROSS_SITE_SOURCE);

    // Listen for the navigation response triggered by a real click.
    const gotProbe = context.waitForEvent("response", {
      predicate: response =>
        response.url().startsWith(`${API}/lab/probe`) &&
        response.request().method() === "GET"
    });

    await source.locator("#external-link").click();
    const response = await gotProbe;
    const body = await response.json();

    expect(body.hasSessionMarker)
      .toBe(EXPECTED === "Lax");
  }
);

test("same-site cross-origin fetch can carry Strict/Lax cookie",
  async ({ context, page: victim }) => {
    await initializeSession(victim);

    const source = await context.newPage();
    await source.goto(SAME_SITE_SOURCE);
    await source.locator("#fetch-probe").click();

    await expect(source.locator("#result"))
      .toContainText('"hasSessionMarker": true');
  }
);

test("cross-site fetch omits Strict/Lax cookie",
  async ({ context, page: victim }) => {
    await initializeSession(victim);

    const source = await context.newPage();
    await source.goto(CROSS_SITE_SOURCE);
    await source.locator("#fetch-probe").click();

    await expect(source.locator("#result"))
      .toContainText('"hasSessionMarker": false');
  }
);
```

`page.goto()` is used **only to initialize the session**; the deep-link case performs a **real link click from the cross-site source page**, rather than calling `page.goto(API + "/lab/probe")` to fake cross-site navigation.

**Run sequentially to match DevTools observations cleanly:**

```bash
npx playwright test tests/samesite-journey.spec.ts --workers=1
```

To test `Strict`, switch `server.servlet.session.cookie.same-site=strict` in the test backend, restart the server, use a fresh browser context, and rerun:

```bash
TEST_SAMESITE=Strict npx playwright test tests/samesite-journey.spec.ts --workers=1
```

The environment-variable assignment above uses POSIX shell syntax; in PowerShell use `$env:TEST_SAMESITE = "Strict"` and then run `npx playwright test ...`. **These are sample code/commands for learners**, not a request for a worker to build or start any service.

### Why can automation read the navigation response?

Playwright's `context.waitForEvent("response")` operates at the **automation layer**, not as a `fetch()` inside the source origin's script. It can inspect the navigation's HTTP status/body even though the previous page's script has no cross-origin DOM access to the new page. The test measures cookies via **`/lab/probe` output** and the real session marker—never by assuming page scripts can read cross-origin data.

### Common causes of flakiness in these tests

- The browser does not treat `127.0.0.1` and `localhost` as distinct sites as expected; inspect `Sec-Fetch-Site` and use HTTPS test hostnames if needed.
- The server did not emit `SameSite` matching the property (cookie overwritten by proxy or container).
- The browser context retained cookies from a prior run; use a fresh context.
- `localhost:8081` fails to connect because Node bound IPv4 while the browser prefers IPv6.
- Redirects, extensions, service workers, or browser privacy settings alter behavior.
- A rejected `403` POST altered/overwrote cookies before the next test; **every test must start with a fresh session**.
- Firefox/WebKit behaves slightly differently from Chromium; record browser versions and adjust browser-specific expectations only after verifying.

**Avoid overfitting:** the `Strict`/`Lax` table is a baseline; treat actual requests and live cookie policies as ground truth, particularly in embedded browsers, private modes, partitioned cookies, and redirect chains.

## 28. Playwright: observing actual form POSTs, images, and redirects

Append these tests to the **same Playwright file** from Section 27. Each case uses a fresh `BrowserContext` and **never** outputs cookie values:

```typescript
test("cross-site form POST without CSRF withholds Lax/Strict cookie",
  async ({ context, page: victim }) => {
    await initializeSession(victim);

    const source = await context.newPage();
    await source.goto(CROSS_SITE_SOURCE);

    const requestReady = context.waitForEvent("request", {
      predicate: request =>
        request.url().startsWith(`${API}/lab/change`) &&
        request.method() === "POST"
    });
    const responseReady = context.waitForEvent("response", {
      predicate: response =>
        response.url().startsWith(`${API}/lab/change`) &&
        response.request().method() === "POST"
    });

    await source.locator("#external-post button").click();
    const [request, response] = await Promise.all([
      requestReady, responseReady
    ]);

    const cookieHeader = await request.headerValue("cookie");
    const sentSessionCookie =
      cookieHeader?.includes("JSESSIONID=") ?? false;

    // Explicit Lax and Strict: cross-site top-level POST
    // normally withholds the session cookie.
    expect(sentSessionCookie).toBe(false);
    expect(response.status()).toBe(403);
  }
);

test("same-site across ports can carry session even when form lacks CSRF",
  async ({ context, page: victim }) => {
    await initializeSession(victim);

    const source = await context.newPage();
    await source.goto(SAME_SITE_SOURCE);

    const requestReady = context.waitForEvent("request", {
      predicate: request =>
        request.url().startsWith(`${API}/lab/change`) &&
        request.method() === "POST"
    });
    const responseReady = context.waitForEvent("response", {
      predicate: response =>
        response.url().startsWith(`${API}/lab/change`) &&
        response.request().method() === "POST"
    });

    await source.locator("#external-post button").click();
    const [request, response] = await Promise.all([
      requestReady, responseReady
    ]);

    const cookieHeader = await request.headerValue("cookie");
    const sentSessionCookie =
      cookieHeader?.includes("JSESSIONID=") ?? false;

    // Same-site: Strict/Lax may be sent despite differing origins.
    expect(sentSessionCookie).toBe(true);
    expect(response.status()).toBe(403); // Missing _csrf.
  }
);

test("cross-site image request omits Lax/Strict cookie",
  async ({ context, page: victim }) => {
    await initializeSession(victim);

    const source = await context.newPage();
    await source.goto(CROSS_SITE_SOURCE);

    const imageRequest = context.waitForEvent("request", {
      predicate: request =>
        request.url().startsWith(`${API}/lab/pixel`) &&
        request.method() === "GET"
    });
    await source.locator("#image-probe").click();
    const request = await imageRequest;

    const cookieHeader = await request.headerValue("cookie");
    expect(cookieHeader?.includes("JSESSIONID=") ?? false)
      .toBe(false);
  }
);

test("303 redirect switches to GET, 307 redirect preserves POST",
  async ({ context, page: victim }) => {
    await initializeSession(victim);

    const source = await context.newPage();
    await source.goto(CROSS_SITE_SOURCE);

    const getReady = context.waitForEvent("request", {
      predicate: request =>
        request.url().startsWith(`${API}/lab/probe`) &&
        request.method() === "GET"
    });
    await source.locator("#redirect303").click();
    const get = await getReady;
    expect(get.method()).toBe("GET");

    // Test 307 separately in real runs; for clean cookie
    // isolation, place it in its own test/context.
  }
);
```

**Test implementation note:** any cross-site `POST` lacking CSRF can trigger a fresh token/session in the error response. Never look at the cookie jar **after a `403`** to infer the old cookie was sent **on that request**; check `request.headerValue("cookie")` captured at request time. Isolating each case in its own context is safest.

### Testing 307 in an isolated test

```typescript
test("307 redirect actually preserves POST to target endpoint",
  async ({ context, page: victim }) => {
    await initializeSession(victim);

    const source = await context.newPage();
    await source.goto(CROSS_SITE_SOURCE);

    const posted = context.waitForEvent("request", {
      predicate: request =>
        request.url().startsWith(`${API}/lab/change`) &&
        request.method() === "POST"
    });

    await source.locator("#redirect307").click();
    const actual = await posted;
    expect(actual.method()).toBe("POST");
    // Inspect Cookie presence via headerValue("cookie")
    // and check HTTP 403 via Network/response events.
  }
);
```

The central question in a redirect test is **the final actual request's method and `Cookie`**, not the cookie sent to the Node relay server or the form's original method.

### Why not use `page.request.post(...)` to test SameSite?

`page.request`/`context.request` is an automation-level HTTP client, not a navigation/fetch originating from a browser document with `site-for-cookies`. It can attach cookies in ways **unrepresentative of browser navigation**, making it invalid as SameSite evidence. Always click links, submit forms, or call `fetch` **inside the page**, then inspect the browser's outgoing requests.

### Never confuse automation header visibility with page JavaScript privileges

Playwright can inspect `request.headerValue("cookie")` at the automation layer. That **does not mean** page JavaScript can read `HttpOnly` session cookies or set `Cookie` request headers. The test records only the boolean `sentSessionCookie`, never the value.

## 29. Testing `SameSite=None; Secure` only in a controlled HTTPS environment

To verify `None; Secure`, prepare an HTTPS setup with **trusted test hostnames and certificates**:

```text
Application:        https://app.example.test
Same-site frontend: https://ui.example.test
Partner site:       https://partner.other.test
```

`.test` names are reserved for testing; configure host resolution and CA/certificates properly. Never point test domains at production, never bypass certificate warnings, and never use real cookies or accounts.

In Spring Boot Servlet configuration for **HTTPS testing**, you can set:

```properties
server.servlet.session.cookie.same-site=none
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.http-only=true
```

Alongside these properties, configure **real TLS/HTTPS on the server or reverse proxy**. Adding `Secure` to a cookie does **not enable HTTPS by itself**.

### What to observe

| Step | Evidence |
| --- | --- |
| Load HTTPS app | Valid certificate; browser shows genuine HTTPS scheme |
| Session-creating response | `Set-Cookie` carries `SameSite=None; Secure; HttpOnly` |
| Cookie jar | Whether cookie was accepted or blocked, and under which partition |
| Cross-site top-level GET | Does cookie travel on the actual request? |
| Cross-site top-level POST | Does cookie travel? Does server enforce CSRF/authorization? |
| Cross-site iframe | Does the browser block or partition third-party cookies? |
| Cross-site fetch | `credentials:"include"` + valid CORS **still depend** on browser cookie rules |
| Logout | Is the cookie deleted with matching name, path, and domain? |

Never use `localhost` HTTP results to conclude `None; Secure` works in production. Browsers apply **loopback exceptions**, third-party cookie blocking, partitioning, and varying user privacy settings.

### Avoid widening session cookie scope unnecessarily

An API at `api.example.test` can use a host-only cookie for itself. Setting `Domain=.example.test` merely so `app.example.test` can "see the session" exposes the cookie to untrusted subdomains. Remember the frontend **never needs to read `HttpOnly` cookies**, while the browser sends host-only cookies **to the API** whenever request URLs match the API host.

If a cross-site cookie is truly required, evaluate CSRF, clickjacking, cross-site data access, cookie prefixes, session fixation, browser storage policies, and applicable privacy consent—never make `None` the default for all cookies.

## 30. Spring Security Reactive/WebFlux: keep the browser tests, swap server APIs

Browsers enforce SameSite rules **regardless of the Java stack**. Deep links, form POSTs, fetch/iframes, 303/307 redirects, SSO, and checkout journeys all need identical testing when the backend runs **Spring Security WebFlux**. However, server/session configuration differs:

| Servlet in lab | Reactive/WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `CsrfFilter` | `CsrfWebFilter` |
| `HttpSession` | `WebSession` |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| `CookieCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| `CsrfTokenRequestHandler` | `ServerCsrfTokenRequestHandler` |
| `HttpServletRequest` | `ServerWebExchange` |
| `MockMvc` | `WebTestClient` |

WebFlux uses reactive cookie/session abstractions such as `CookieWebSessionIdResolver` or Spring Session when configured. **Do not** paste `server.servlet.session.cookie.same-site` into a Reactive service and assume it configures cookies identically to a servlet container; use actual WebFlux/Spring Session configuration and verify `Set-Cookie` in the browser.

A Reactive session-probing endpoint must avoid **creating a new session just to check if a cookie arrived**. In WebFlux, accessing `WebSession` and calling `start()` or mutating session data can affect session creation; design probes per reactive session store semantics and verify responses/cookies in the browser.

**Acceptance criteria stay identical:** cookie stored, source site identified, actual request carries or omits the session cookie per `Strict`/`Lax`/`None`, CSRF blocks unsafe POSTs with invalid tokens, GET performs no business mutations, CORS governs only response reading, and session/redirect behavior is not confused with auth errors.

## 31. Decision tree when users "lose their session" mid-journey

```mermaid
flowchart TD
    A["User returns/embeds/opens link and session looks missing"] --> B{"Was the session cookie ever stored?"}
    B -- "No" --> C["Check Set-Cookie, Secure, Domain, Path, expiry, reject reason"]
    B -- "Yes" --> D{"Did actual request carry Cookie JSESSIONID?"}
    D -- "No" --> E["Check schemeful site, Strict/Lax/None, top-level, method, redirect chain"]
    D -- "Yes" --> F{"Did server recognize the old session?"}
    F -- "No" --> G["Session timeout, LB, session store, ID rotation, cookie collision"]
    F -- "Yes" --> H{"Rejected by CSRF or auth?"}
    H -- "Yes" --> I["Check raw/masked token, login/logout, permissions, callback state"]
    H -- "No" --> J["Check controller, proxy, cache, CSP, UX"]
    E --> K["Run same-site control with same cookie"]
    K --> L{"Sent same-site, withheld cross-site?"}
    L -- "Yes" --> M["Strong evidence for SameSite/third-party policy"]
    L -- "No" --> C
```

### Root-cause discipline

If the cookie **was never stored**, changing `SameSite` may not fix it because `Secure`, `Domain`, or third-party rules rejected it. If the cookie **was sent** yet the server has no session, look at the session store, load balancer, or session ID rotation. If both cookie and session exist yet POST gets `403`, look at CSRF tokens or authorization.

Never auto-retry sensitive mutations or POSTs when cookies or callbacks fail. Verify **server-side state** and idempotency; for payments, rely on signed webhooks or server-to-server verification rather than replaying browser returns.

## 32. Hands-on exercises with PASS criteria

### Exercise A — Deep link from an external site under Strict vs. Lax

Initialize a session at `/lab/start` and verify same-origin `/lab/probe` shows the marker. Open `127.0.0.1:8081/source.html` and click the top-level GET link to the API. Run twice—with explicit `Lax` and explicit `Strict`—each in a fresh browser context.

**PASS:** record the actual `Cookie` on the first GET and `hasSessionMarker`. Explain why Strict can yield different outcomes on the first hop vs. subsequent internal navigations.

### Exercise B — Cross-site form POST and Lax cookies

From the cross-site source page, submit the tokenless form POST to `/lab/change`. Inspect request `Cookie`, status, and lab state.

**PASS:** distinguish **Lax withholding the cookie** from **`CsrfFilter` rejecting an unsafe request**. The request can still reach the server yet must not update the dummy note. Never conclude from `403` alone.

### Exercise C — Cross-origin yet same-site form

Open the same source page via `localhost:8081` rather than `127.0.0.1:8081`. Submit the same tokenless form POST.

**PASS:** prove Lax/Strict cookies can still be sent when **same-site** despite differing ports, while `CsrfFilter` still prevents side effects. Explain the risk of colocating an untrusted subdomain/port on the same site/hostname.

### Exercise D — `fetch` with and without credentials

On the cross-origin same-site source page, call GET `/lab/probe` with `credentials:"include"`, `"same-origin"`, and `"omit"`.

**PASS:** identify when the session cookie is actually sent. Explain why `SameSite=Lax` does not override `fetch.credentials` and why CORS response checks are a separate layer.

### Exercise E — Cross-site image and iframe

From the cross-site source, trigger `/lab/pixel` and the `/lab/probe` iframe.

**PASS:** on actual GETs, Lax/Strict cookies are normally withheld. If `X-Frame-Options`/CSP blocks iframe rendering, distinguish **rendering blocked** from **request sent**.

### Exercise F — 303 and 307

Submit POSTs from the cross-site source to the Node server's `relay303` and `relay307` routes.

**PASS:** record every hop, proving 303 switches to GET while 307 preserves POST. Inspect `Cookie` on the request arriving at the target API and explain Lax's top-level safe-method rule.

### Exercise G — OAuth2/OIDC callbacks

Diagram an authorization-code SSO flow with a GET callback and a `form_post` variant. Identify where state/authorization requests live, which requests need the session cookie, and which callback mode the IdP uses.

**PASS:** do not treat all callbacks as GET; explain why Lax works smoothly with GET yet breaks POST. Propose protocol-, HTTPS-, and CSRF/state-aligned solutions rather than disabling CSRF app-wide.

### Exercise H — Payment gateway

Analyze GET browser returns, POST browser returns, and server-to-server webhooks for a dummy checkout.

**PASS:** document cookie behavior per path and confirm **payment status must never be trusted solely from URL/browser returns**. Explain webhook/signature verification and idempotency.

### Exercise I — `SameSite=None; Secure` in HTTPS testing

Across `.test` hostnames with trusted HTTPS certificates, test `None; Secure` across iframes and cross-site fetches.

**PASS:** response carries exact flags, record whether the browser accepted the cookie or reported a blocked reason, and check actual sent cookies. Never claim `None; Secure` bypasses all third-party cookie restrictions.

### Exercise J — The "Lax-by-default" grace window

Compare a cookie omitting `SameSite` against an explicit `SameSite=Lax` cookie in a browser verified to apply the grace window for newly created cookies.

**PASS:** document differences **conditional on browser and cookie age**; never build production behavior around a roughly two-minute window or assume all browsers match.

### Exercise K — Failures after login/logout

Open an older form, log in or log out in another tab, then submit the POST with the stale CSRF token in the first tab.

**PASS:** distinguish cookies withheld by SameSite from CSRF tokens invalidated by authentication/logout strategies. Never "fix" a `403` by changing SameSite when the cookie was already sent properly.

### Exercise L — Reproducible security report

Build a test matrix covering at least six journeys: same-origin GET, cross-site link GET, cross-site POST, same-site cross-origin POST, iframe, and redirect.

**PASS:** include browser/version, source/target URLs, actual method, site relation, cookie policy, session cookie presence, expected vs. observed outcomes, and side effects. Never capture or store live tokens or session IDs.

## 33. Self-check questions

1. How does `SameSite` differ from `HttpOnly`, `Secure`, `Domain`, and `Path`?
2. Why do scheme + hostname + port define an origin while site normally ignores port?
3. How are `http://localhost:8081` and `http://localhost:8080` cross-origin yet still same-site?
4. Why can two URLs with the same registrable domain yet differing HTTP/HTTPS schemes be cross-site?
5. What UX issue can `SameSite=Strict` cause when users click deep links from emails?
6. Why does a cross-site GET link normally carry a `Lax` cookie while a cross-site form POST does not?
7. Is a cookie omitting `SameSite` always identical to explicit `SameSite=Lax`?
8. When does some browsers' ~2-minute exception apply, and why must you never rely on it?
9. Is `SameSite=None` valid without `Secure` in modern browsers?
10. Why can `SameSite=None; Secure` still fail inside an iframe?
11. Why can widening cookie `Domain` across all subdomains be dangerous?
12. Can an `HttpOnly` cookie be sent by the browser on a POST even though script cannot read it?
13. If a cookie appears in Application yet is missing from a request's `Cookie` header, what do you check?
14. Can `fetch.credentials:"include"` force the browser to send a cookie blocked by SameSite?
15. Does CORS allowing response reads mean the session cookie was sent?
16. Why is an iframe GET treated differently from a top-level GET under Lax?
17. How do 303 and 307 redirects differ regarding final method and Lax cookies?
18. Why shouldn't you fix checkout by updating orders on a browser GET `/return`?
19. Why can a Strict cookie prevent an OAuth2 GET callback from finding session state?
20. What compatibility risk does `response_mode=form_post` pose for Lax session cookies?
21. Can you solve every OIDC `form_post` failure by disabling CSRF across the application?
22. Why doesn't `Set-Cookie` on a response prove the cookie was stored and sent on later requests?
23. When a request sends a cookie yet the server finds no session marker, should you blame SameSite?
24. Why is MockMvc server testing insufficient to validate browser SameSite cookies?
25. Does Playwright `context.request` model the same `site-for-cookies` as clicking a link in the browser?
26. If a cross-site form POST returns `403`, what more must you verify about CSRF and side effects?
27. Why shouldn't session cookies be shared with another service merely separated by port?
28. When migrating from Servlet to WebFlux, do SameSite rules change? Which session APIs change?
29. With cross-site cookies marked `Partitioned`, how does top-level site partitioning affect behavior?
30. When investigating a post-login-only failure, how do you tell SameSite apart from stale CSRF tokens?

## 34. Acceptance checklist for SameSite across real-world journeys

| Check | PASS criterion |
| --- | --- |
| Environment scope | Learner-controlled test origins/domains and dummy data only |
| Origin/source | Full scheme, hostname, and port recorded for source and target |
| Site relation | Same-origin, cross-origin same-site, cross-site, and schemeful site distinguished |
| Actual cookie | Response `Set-Cookie` carries configured `SameSite` value |
| Cookie jar | Verified cookie was accepted by browser and remains valid |
| Specific request | **Actual `Cookie` header** inspected on the request under evaluation |
| `HttpOnly` | JavaScript never required to read session ID |
| `Secure`/HTTPS | Tested over trusted HTTPS when evaluating `None; Secure` |
| `Domain`/`Path` | Cookie scoped cleanly to target URL without overly broad scope |
| Deep-link GET | Lax/Strict compared via real link click from another site |
| Cross-site form POST | Cookie and `CsrfFilter` checked separately; never inferred from `403` alone |
| Cross-origin same-site POST | Control test verifies CSRF still blocks even when cookie travels |
| SPA fetch | `credentials` and CORS evaluated separately from SameSite |
| Iframe/subresource | Third-party cookie controls and framing/CSP policies considered |
| 303/307 redirects | Actual method, Cookie, and every hop recorded in Preserve log |
| SSO/OIDC | GET vs. `form_post` callback, state/nonce/session correlation, redirect URI checked |
| Payment return | Never rely solely on browser return to mark payment succeeded |
| Webhooks | Origin/signature verification and idempotent handling enforced per protocol |
| Login/logout | CSRF token rotation and session fixation distinguished from SameSite |
| `None; Secure` | Verified on real HTTPS without relying on localhost exceptions |
| Browser compatibility | Browser/version, third-party cookie policy, and partitioning documented |
| Automated tests | MockMvc for server; Playwright for browser navigation/cookies |
| Repeatability | Fresh browser context/cookies and marker initialized before each case |
| Side effects | Tokenless POSTs never alter state even if cookies are sent |
| Logging | Presence/metadata only; no cookies, tokens, or Authorization stored |
| Reverse proxy | Cookies inspected on **browser-received** responses, not backend alone |
| Reactive | Under WebFlux, resolvers/session config matched to Reactive stack |

**Remember:** **`SameSite` is not decided solely by target URL—it depends on *initiator site, navigation type, HTTP method, redirect context, and browser policy*.** `Lax` usually preserves sessions on cross-site top-level GETs while withholding them on cross-site POSTs; `Strict` can drop sessions temporarily on initial deep links; `None; Secure` broadens sending yet cannot bypass every third-party cookie control. Trace **Set-Cookie → cookie jar → actual request Cookie → server session → CSRF/authorization → side effects**, and separate CORS, CSP, HSTS, redirects, SSO, and checkout before changing configuration.

## 35. References and applicability scope

Consult these technical references when using different Spring Security, Spring Boot, or browser versions than this lab:

- [MDN — HTTP `Set-Cookie` and the `SameSite` attribute](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Strict/Lax/None, `Secure`, browser Lax-by-default nuances, `Partitioned`, and cookie scoping.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): cookie storage, CSRF, prefixes, and security attributes.
- [web.dev — Schemeful Same-Site](https://web.dev/articles/schemeful-samesite): why HTTP vs. HTTPS creates cross-site context.
- [Spring Boot — Servlet Web Applications / SameSite Cookies](https://docs.spring.io/spring-boot/reference/web/servlet.html): `server.servlet.session.cookie.same-site` and Servlet cookie customization.
- [Spring Security — CSRF in Servlet](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): `CsrfFilter`, repositories, token request handlers, and SPAs.
- [Spring Security — OAuth2 Authorization Grants](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorization-grants.html): `AuthorizationRequestRepository` and session correlation.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): why SameSite should complement CSRF tokens and additional controls.

**Scope reminder:** Java, TypeScript, and HTML snippets are **runnable practice examples for compatible lab projects**, not default production configurations. Browser policies, redirect behavior, callback modes, and session stores vary across versions and infrastructure. Before making security decisions, prioritize **actual network evidence, version-matched API docs, and reproducible automated tests** over guessing solely from `Strict`, `Lax`, or `None` labels.
