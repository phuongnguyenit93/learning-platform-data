# Observing Cookies, Request Headers, and Response Headers

In browser security testing, seeing a cookie on the **Application** tab does not prove the browser sent that cookie in a request; seeing `Set-Cookie` on the **Network** tab also does not prove the browser accepted and stored it. Likewise, JavaScript may fail to read a response even when the server returned HTTP `200`, or a POST may reach the backend while CORS hides the response from script. To accurately diagnose CSRF, CORS, session, or security header issues, testers must trace **actual request → actual response → cookie state after the response → what script can access**.

This lesson belongs to the **Browser Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module focuses on Spring Security's HTTP and browser defense layers—CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection—across both Servlet and Reactive stacks, along with hands-on diagnosis of deployment security conflicts. This lesson uses **Spring Security Servlet 6.x** for the runnable example, but the browser observation principles apply equally when the backend uses WebFlux.

**Target outcomes:** distinguish header types and where each can be observed; use DevTools without confusing stored cookies with sent cookies; explain `HttpOnly`, `Secure`, `SameSite`, `Domain`, `Path`, `Expires`, and `Max-Age`; verify CSRF headers and CORS preflight; validate response security headers; automate observations with Playwright; classify issues at the right layer; and protect sensitive data in logs and reports.

## 1. Four layers of information to keep separate

A single HTTP round-trip in the browser involves distinct artifacts:

```mermaid
sequenceDiagram
    participant JS as JavaScript/Web page
    participant B as Browser network + cookie jar
    participant S as Spring Security + Controller
    JS->>B: fetch(url, credentials, headers...)
    Note over B: Applies CORS preflight, cookie policy, CSP...
    B->>S: Request headers: Origin, Cookie, Sec-Fetch-*, CSRF...
    S-->>B: Status + response headers + body, possibly Set-Cookie
    Note over B: Evaluates CORS, applies/rejects Set-Cookie, cache, policies
    B-->>JS: Readable response, or error / opaque response
```

| Artifact | Examples | Most reliable place to inspect |
| --- | --- | --- |
| **Request headers** | `Cookie`, `Origin`, `X-CSRF-TOKEN`, `Sec-Fetch-Site` | Network → select **specific request** → Headers → Request Headers; controlled server-side inspection |
| **Response headers** | `Set-Cookie`, `Access-Control-Allow-Origin`, `Content-Security-Policy` | Network → Response Headers; server/proxy side |
| **Cookie jar** | Stored `JSESSIONID` cookie for `localhost` | Application/Storage → Cookies, including blocked status/reason if shown |
| **Response received by JavaScript** | `response.status`, `response.headers`, `await response.json()` | Browser Console / page script; restricted by CORS and Fetch |

A cookie returned on a **response** does not retroactively appear in `request.getCookies()` for **that same request**. The browser can only send the new cookie on **subsequent** requests, after accepting `Set-Cookie` and checking cookie scope.

### A very common mix-up

```text
First GET /observe/csrf
  Request Cookie: may NOT have JSESSIONID yet
  Response Set-Cookie: JSESSIONID=...
  Cookie jar: JSESSIONID may appear after the response

Next request POST /observe/change
  Request Cookie: JSESSIONID=... if the browser is allowed to send it
  Request X-CSRF-TOKEN: <token explicitly sent by client>
  Response: 200 if CSRF is valid, 403 otherwise
```

Confusing these two steps leads to wrong diagnoses like *"GET issued the cookie, so why didn't that GET request send the cookie?"*—because the browser cannot send a newly received cookie inside the already-completed request.

## 2. How origin and site affect headers and cookies

**Origin = scheme + hostname + port.** Two URLs differing only by port are already *cross-origin*. **Site** is a different concept, typically based on scheme and registrable domain; ports do not distinguish sites.

| Source page | Target API | Relationship to remember |
| --- | --- | --- |
| `http://localhost:8080` | `http://localhost:8080` | Same-origin |
| `http://localhost:8081` | `http://localhost:8080` | Cross-origin, usually same-site |
| `http://127.0.0.1:8081` | `http://localhost:8080` | Cross-origin; different hostname and may be treated as cross-site |
| `https://app.example.test` | `https://api.example.test` | Cross-origin, usually same-site |
| `https://portal.other.test` | `https://api.example.test` | Cross-origin and cross-site |

`SameSite` applies based on **site** context, whereas CORS is an **origin** policy. Cookies are **not partitioned by port**: a host-only cookie set for `localhost` may be sent to other ports on the same host if `Path`, scheme, and other policies allow. That does **not make the two ports same-origin**.

In the lab, always record the URLs of both the **source page** and **target API**. Do not assume cookies are blocked just because `fetch` is cross-origin, and do not assume that because CORS allows a request, cookies are guaranteed to be sent.

## 3. DevTools inspection checklist: Network and Application

In Chrome/Edge (label names may vary slightly by version):

1. Open the test page and press **F12** or **Ctrl+Shift+I**, then go to **Network**.
2. Enable **Preserve log** so requests are not lost on redirects/login/logout; optionally enable **Disable cache** when reproducing issues.
3. Choose the **Fetch/XHR** filter, or **All** if you need to inspect HTML form navigations, redirects, static assets, and `OPTIONS` preflights.
4. Perform **one action**; find the request by URL/method, taking care not to confuse `OPTIONS` with `POST`.
5. Open **Headers**: inspect **General**, **Request Headers**, **Response Headers**, and **Query String/Form Data/Payload** as applicable.
6. Check the request's **Cookies** tab if available to see request cookies, response cookies, and browser block reasons (depending on browser version).
7. Open **Application → Storage → Cookies** and select the right host to inspect **currently stored** cookies.
8. Finally check **Console**, especially for CORS, CSP, cookie policy, mixed content, and JavaScript errors.

Firefox uses **Network** and **Storage** in Developer Tools; terminology and menu placement differ. Do not rely on a fixed UI label like "Blocked Reason" across all browser versions—understand the underlying HTTP and cookie rules.

### Distinguishing three kinds of "missing header"

| Symptom | Possible explanation |
| --- | --- |
| No request appears in Network | JavaScript did not run, CSP blocked it, mixed content, DNS/TLS failure, or request aborted before sending |
| Request appears, but no `Cookie` header | Cookie jar lacks a matching cookie, `fetch.credentials` disallows sending, or browser policy blocked it |
| Response has `Set-Cookie`, but cookie jar does not change | Cookie was rejected, expired immediately, scope mismatched, third-party policy blocked it, or request credential mode prevented storing |

**Note:** DevTools sometimes displays *provisional headers*, browser-managed header groups, or masked/normalized details. For tricky failures, cross-check safe metadata actually received by the server, without logging raw cookies or tokens.

## 4. What JavaScript can read vs. what DevTools shows

JavaScript running inside the page does not have the same privileges as DevTools or Node.js browser-automation code.

| Data | Readable by page JavaScript? | Notes |
| --- | --- | --- |
| `response.status` of a same-origin fetch | Usually yes | Provided the request completes and isn't blocked by policy |
| Normal response headers of a same-origin fetch | Usually yes | Except headers forbidden from exposure to script by Fetch |
| `Set-Cookie` via `response.headers.get("set-cookie")` | **No** | It is a *forbidden response-header name*, even same-origin |
| `Cookie` request header in `fetch` | Cannot be set manually via `headers: {Cookie: ...}` | Browser manages cookie jar and credentials |
| `Origin`, `Sec-Fetch-*` request headers | Cannot be forged arbitrarily | Browser generates them from request context |
| Non-`HttpOnly` cookies via `document.cookie` | Possible if host/path and policy match | Cannot read `HttpOnly` cookies |
| `HttpOnly` cookies in DevTools | Visible in developer tools | Does not mean page JS can read them |
| Cross-origin response disallowed by CORS | Cannot read body/status via `fetch` | DevTools may still show the network event |
| Custom headers on a cross-origin response | Only when CORS allows and the header is exposed | Except forbidden headers such as `Set-Cookie` |

Try this in the Console of the same-origin page:

```javascript
const response = await fetch("/observe/ping", {
  credentials: "same-origin"
});

console.log(response.status);
console.log(response.headers.get("content-type"));
console.log(response.headers.get("set-cookie")); // null, not a missing cookie.
console.log(document.cookie); // Does not show HttpOnly JSESSIONID.
```

`response.headers.get("set-cookie") === null` **does not prove the server omitted `Set-Cookie`**. Inspect Response Headers in DevTools. And never log `document.cookie` in production or shared logs: it may contain non-`HttpOnly` cookies that are still sensitive.

## 5. Self-contained lab: two origins, one Spring Security backend

To observe each layer without touching a real system, build this setup:

```text
Spring Boot 3.x backend, Servlet: http://localhost:8080
  /probe.html            Same-origin test page
  /observe/ping          GET that does not intentionally create a session
  /observe/echo          GET echoing safe request metadata
  /observe/csrf          GET issuing a CSRF token and creating a session when needed
  /observe/change        POST incrementing a counter after CsrfFilter

Separate static server: http://localhost:8081/probe.html
  Same HTML file, but a different origin from the backend due to port

Origin not on the CORS allow-list:
  http://127.0.0.1:8081/probe.html
```

The lab uses dummy data and an in-memory counter. Do not use real credentials, do not expose the lab backend directly on the internet, do not relax CORS to wildcard for credentialed requests, and do not disable CSRF just to make a test "pass."

```mermaid
flowchart TD
  S["Page localhost:8080"] -->|"same-origin fetch"| A["Backend localhost:8080"]
  C["Page localhost:8081"] -->|"cross-origin fetch"| A
  X["Page 127.0.0.1:8081"] -->|"Disallowed CORS origin"| A
  A --> F["SecurityFilterChain: CORS + CSRF"]
  F --> R["REST Controller: ping, echo, csrf, change"]
  R --> B["Test counter"]
```

In a local HTTP lab, do not treat outcomes as absolute conclusions for `Secure`, HSTS, and third-party cookie behavior in production HTTPS. When extending the lab, you can use dedicated test hostnames with trusted certificates, though that extra complexity is not required to understand request/response headers.

## 6. Spring Security Servlet configuration for the lab

Assumes Java 17+, Spring Boot 3.x, `spring-boot-starter-web`, and `spring-boot-starter-security`. Running the Java tests later also requires `spring-boot-starter-test` and `spring-security-test` in test scope. Examples use `jakarta.servlet` and the Spring Security 6.x lambda DSL.

Create `LabSecurityConfiguration.java`:

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class LabSecurityConfiguration {

    @Bean
    SecurityFilterChain labSecurity(HttpSecurity http) throws Exception {
        http
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/probe.html", "/observe/**").permitAll()
                .anyRequest().denyAll())
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    new HttpSessionCsrfTokenRepository())
                .csrfTokenRequestHandler(
                    new XorCsrfTokenRequestAttributeHandler()));
        return http.build();
    }

    @Bean
    CorsConfigurationSource labCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("http://localhost:8081"));
        cors.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-Lab-Client"));
        cors.setExposedHeaders(List.of("X-Lab-Response"));
        cors.setAllowCredentials(true);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/observe/**", cors);
        return source;
    }
}
```

**Explanation of decisions:**

- `permitAll()` isolates CSRF/CORS errors from login and authorization failures **without bypassing `CsrfFilter`**. `POST /observe/change` still requires a token.
- `HttpSessionCsrfTokenRepository` stores the **expected raw token** in the session. When the controller reads `_csrf.token`, the repository can create a session and the response emits `Set-Cookie: JSESSIONID=...`.
- `XorCsrfTokenRequestAttributeHandler` normally exposes a **masked token** to the page/browser; the frontend must return that exact representation without trying to decode it.
- Only `http://localhost:8081` is permitted for **cross-origin** CORS calls; `http://127.0.0.1:8081` is not allowed.
- `X-Lab-Response` is listed in `Access-Control-Expose-Headers` so cross-origin scripts can read it, whereas `X-Lab-Hidden` is intentionally left unexposed for comparison.
- `allowCredentials(true)` requires a specific origin, never `*`, for credentialed responses.

To observe session cookies over local HTTP:

```properties
server.port=8080
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.same-site=lax
```

In real HTTPS environments, evaluate `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, HSTS, and TLS infrastructure. **Do not turn off `HttpOnly` on the session cookie** just to inspect it in `document.cookie`: DevTools still shows cookie metadata, and the browser still sends the cookie when policy permits.

### Why does the lab enable CORS only on `/observe/**`?

The same-origin page `/probe.html` needs no CORS to load or read APIs on port 8080. We scope CORS to the API to avoid confusing API calls with static HTML loading. When an application has multiple `SecurityFilterChain` beans, CORS and CSRF settings must reside on the **chain that actually matches the URL**; the lab uses one chain for clarity.

## 7. Controller for observing requests and responses without leaking cookies

Create `LabObservationController.java`:

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/observe")
public class LabObservationController {

    private final AtomicInteger updates = new AtomicInteger();

    @GetMapping("/ping")
    ResponseEntity<Map<String, Boolean>> ping() {
        return ResponseEntity.ok()
            .header("X-Lab-Response", "visible-when-exposed")
            .header("X-Lab-Hidden", "not-exposed-cross-origin")
            .cacheControl(CacheControl.noStore())
            .body(Map.of("ok", true));
    }

    @GetMapping("/echo")
    RequestMetadata echo(HttpServletRequest request) {
        // Never return Cookie, Authorization, or CSRF token values.
        return new RequestMetadata(
            request.getMethod(),
            request.getHeader("Origin") != null,
            request.getHeader("Cookie") != null,
            request.getHeader("X-Lab-Client") != null,
            request.getHeader("Sec-Fetch-Site"),
            request.getSession(false) != null);
    }

    @GetMapping("/csrf")
    ResponseEntity<CsrfResponse> csrf(
            @RequestAttribute("_csrf") CsrfToken token) {
        // getToken() triggers loading/generating the token when needed.
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfResponse(
                token.getHeaderName(),
                token.getParameterName(),
                token.getToken()));
    }

    @GetMapping("/counter")
    Map<String, Integer> counter() {
        return Map.of("updates", updates.get());
    }

    @PostMapping("/change")
    Map<String, Integer> change() {
        return Map.of("updates", updates.incrementAndGet());
    }

    record RequestMetadata(
        String method,
        boolean originPresent,
        boolean cookieHeaderPresent,
        boolean demoHeaderPresent,
        String fetchSite,
        boolean serverSessionPresent) {}

    record CsrfResponse(
        String headerName,
        String parameterName,
        String token) {}
}
```

`/observe/echo` only reports **whether certain headers are present**, never returning raw cookies or tokens. `fetchSite` reflects a signal browsers typically add to requests, though it must never be treated as an absolute identity proof: non-browser HTTP clients can forge similar headers. `request.getSession(false)` **does not create a new session**; it checks only whether an existing session is attached to the request.

`/observe/ping` intentionally emits two custom headers: on same-origin, JavaScript can normally read both; on a CORS-allowed cross-origin, script can read only the exposed header (`X-Lab-Response`). Both headers still appear in DevTools **Response Headers**.

`/observe/counter` and `POST /observe/change` separate **observing responses** from **side effects**. When a POST is rejected by CSRF, the counter must not increment. That is a more important security check than looking solely at an HTTP status code.

## 8. An observation page usable on both origins

Place `probe.html` at `src/main/resources/static/probe.html` in Spring Boot and serve the **exact same content** from a separate static HTTP server on port 8081. JavaScript pins the API URL to `http://localhost:8080`; from the port 8080 page it is same-origin, whereas from port 8081 it is cross-origin.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>HTTP Header & Cookie Observation Lab</title>
</head>
<body>
  <h1>Inspect HTTP headers and cookies</h1>
  <p>Page origin: <output id="origin"></output></p>
  <button id="ping">GET ping + response headers</button>
  <button id="echo">GET echo request metadata</button>
  <button id="csrf">GET CSRF, observe Set-Cookie</button>
  <button id="invalid">POST missing CSRF header</button>
  <button id="valid">POST with CSRF header</button>
  <button id="omit">POST with token, omit credentials</button>
  <button id="counter">GET counter</button>
  <pre id="result" aria-live="polite">Not run yet.</pre>

  <script>
    const API = "http://localhost:8080/observe";
    const result = document.querySelector("#result");
    const display = value => { result.textContent = value; };
    document.querySelector("#origin").textContent = location.origin;

    let csrf = null;
    const mode = location.origin === "http://localhost:8080"
      ? "same-origin" : "include";

    async function getCsrf() {
      const response = await fetch(`${API}/csrf`, {
        mode: "cors",
        credentials: mode,
        cache: "no-store"
      });
      if (!response.ok) throw new Error(`CSRF GET: ${response.status}`);
      csrf = await response.json();
      // Do not print token, session ID, or document.cookie.
      display(`Token issued; header=${csrf.headerName}; `
        + `representation length=${csrf.token.length}`);
    }

    async function show(response) {
      const body = (await response.text()).slice(0, 400);
      display(
        `HTTP ${response.status}\n`
        + `X-Lab-Response: ${response.headers.get("x-lab-response")}\n`
        + `X-Lab-Hidden: ${response.headers.get("x-lab-hidden")}\n`
        + `Set-Cookie via JS: ${response.headers.get("set-cookie")}\n`
        + body);
    }

    function bind(id, fn) {
      document.querySelector(id).addEventListener("click", async () => {
        try { await fn(); }
        catch (error) { display(`Cannot read/send: ${String(error)}`); }
      });
    }

    bind("#ping", async () => {
      await show(await fetch(`${API}/ping`, {
        mode: "cors", credentials: mode
      }));
    });
    bind("#echo", async () => {
      await show(await fetch(`${API}/echo`, {
        mode: "cors",
        credentials: mode,
        headers: { "X-Lab-Client": "browser-demo" }
      }));
    });
    bind("#csrf", getCsrf);
    bind("#counter", async () => {
      await show(await fetch(`${API}/counter`, {
        mode: "cors", credentials: mode
      }));
    });

    async function sendChange(withHeader, credentials) {
      if (!csrf) await getCsrf();
      const headers = { "Content-Type": "application/json" };
      if (withHeader) headers[csrf.headerName] = csrf.token;
      await show(await fetch(`${API}/change`, {
        method: "POST",
        mode: "cors",
        credentials,
        headers,
        body: "{}"
      }));
    }

    bind("#invalid", () => sendChange(false, mode));
    bind("#valid", () => sendChange(true, mode));
    bind("#omit", () => sendChange(true, "omit"));
  </script>
</body>
</html>
```

The page always renders output via `textContent` rather than inserting responses into `innerHTML`. This demo still prints **part of the lab response body**, so only use it with known-safe test endpoints; never reuse it to display responses containing personal data or tokens.

**Observation steps:**

1. `GET ping`: inspect both custom headers in Network, then compare against what `response.headers.get(...)` returns.
2. `GET echo`: check whether the request includes the demo header `X-Lab-Client`; when cross-origin, look for a preflight triggered by the custom header.
3. `GET CSRF`: inspect `Set-Cookie` and the cookie jar; the token itself is never printed in the UI.
4. `POST missing CSRF header`: typically returns `403` and leaves the counter unchanged.
5. `POST with CSRF header`: sends the header containing the masked token alongside the matching session, incrementing the counter.
6. `POST credentials=omit`: the CSRF header may still be sent, but the session cookie is omitted; the server usually rejects it because the expected token belongs to another session or does not exist.

**Important:** for the `POST missing CSRF header` button, click `GET CSRF` first so the session holds an expected token; this distinguishes *the repository had a token that the client failed to send* from *the repository never had a token at all*. After using the `credentials=omit` button, do not assume the earlier session's token was deleted: the new request simply omitted the session cookie.

## 9. Creating a second origin without `file://`

If you open `probe.html` directly via `file://`, the browser may assign an **opaque origin** or send `Origin: null`, producing behavior unlike a standard HTTP site. Serve the same HTML file from a separate static server on port `8081`.

In a separate lab folder, place two files:

```text
header-probe-static/
  static-server.mjs
  probe.html
```

`probe.html` is a copy of the file in Section 8 (example in the lesson; do not create any files outside your assigned scope). With Node.js, create `static-server.mjs`:

```javascript
import http from "node:http";
import { readFile } from "node:fs/promises";

const page = await readFile(new URL("./probe.html", import.meta.url));

http.createServer((request, response) => {
  if (request.method !== "GET" ||
      request.url !== "/probe.html") {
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
  response.end(page);
}).listen(8081, "127.0.0.1", () => {
  process.stdout.write("Static probe on loopback port 8081\n");
});
```

Run the Node server in the folder containing both files:

```bash
node static-server.mjs
```

Open each URL in turn:

```text
http://localhost:8080/probe.html
http://localhost:8081/probe.html
http://127.0.0.1:8081/probe.html
```

On some operating systems, `localhost` resolves preferentially to `::1` (IPv6), whereas the Node server above intentionally binds only to `127.0.0.1` (IPv4). If `localhost:8081` fails to connect, adjust the loopback hostname or listener accordingly; never bind to all LAN interfaces just to work around a test issue.

Both pages run the exact same JavaScript yet have **different origins**. The backend allows `http://localhost:8081` and disallows `http://127.0.0.1:8081`, letting you observe CORS differences **without** targeting any external website.

## 10. Observing request headers by functional group

When viewing a request in the Network tab, do not assume every request header was "created by JavaScript." The browser and HTTP stack automatically attach many headers.

| Header | Source and meaning | What to verify |
| --- | --- | --- |
| `Host` or `:authority` (HTTP/2) | Target host/authority | Does it match the API hostname/port? |
| `Origin` | Browser-declared calling origin for many CORS/unsafe requests | Does it match the page's actual origin? |
| `Referer` | Navigation source governed by `Referrer-Policy` | May be truncated or absent |
| `Sec-Fetch-Site` | Same-origin/same-site/cross-site context where supported | Do not label every cross-origin request as cross-site |
| `Sec-Fetch-Mode` | Context such as `cors`, `navigate`, `no-cors` | Form navigation differs from fetch |
| `Sec-Fetch-Dest` | Destination such as `empty`, `document`, `image` | Useful to distinguish fetch from iframe/form |
| `Cookie` | Selected by the browser from the cookie jar per policy | Is the expected session cookie present? |
| `X-CSRF-TOKEN` | Token explicitly attached by application code | Correct header name and raw/masked format? |
| `Content-Type` | Request body media type, e.g., `application/json` | Does it trigger a CORS preflight? |
| `Accept` | Client's preferred response media type | Not proof that the request is authenticated |
| `Authorization` | Credentials header when explicitly used by app | Never display or record its value in reports |
| `Access-Control-Request-Method` | **Preflight OPTIONS only** | Method of the upcoming actual request |
| `Access-Control-Request-Headers` | **Preflight OPTIONS only** | **Names** of headers the actual request intends to send |

Example request sending a valid CSRF token (sensitive values replaced by placeholders):

```http
POST /observe/change HTTP/1.1
Host: localhost:8080
Origin: http://localhost:8081
Cookie: JSESSIONID=<hidden-value>
Content-Type: application/json
X-CSRF-TOKEN: <hidden-masked-token>
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: cors

{}
```

`Sec-Fetch-Site: same-site` in the example illustrates a key point: **the port 8081 page calling the port 8080 API is cross-origin yet can still be same-site**. `Sec-Fetch-*` headers are not present in every HTTP client or environment; do not require them in every test case if a browser or condition omits them.

### Multiple requests for the same URL

`POST /observe/change` with `Content-Type: application/json` and a CSRF header usually triggers an **OPTIONS preflight**. In Network you may see:

```text
OPTIONS /observe/change  (preflight)
POST    /observe/change  (actual request)
```

When inspecting cookies or CSRF, select the **actual POST**: preflights generally carry no credentials and are **not** where `CsrfFilter` verifies the POST token. `Access-Control-Request-Headers: x-csrf-token` only announces the header name, not the CSRF token value.

### Which headers should never be hard-coded?

Browsers manage `Origin`, `Cookie`, `Sec-Fetch-*`, `Host`, and several connection headers. JavaScript cannot arbitrarily set them to spoof browser context. Use `fetch.credentials` and cookie policies to control cookie transmission; use server-side CORS to control which origins may read responses; only attach application-level headers such as `X-CSRF-TOKEN`.

## 11. Distinguishing the `Cookie` request header from the `Set-Cookie` response header

These two headers differ in direction and role:

| Aspect | `Cookie` | `Set-Cookie` |
| --- | --- | --- |
| HTTP direction | **Client → Server** | **Server → Browser** |
| Who creates it? | Browser picks cookies from the cookie jar | Server/proxy sets or deletes cookies |
| Contents | `name=value; other=value` | Each cookie carries a name, value, and attributes |
| Are `HttpOnly`, `Secure`, `SameSite` in this header? | **No**: requests carry only name/value pairs | **Yes**: responses carry attributes when setting cookies |
| Can JavaScript set it via `fetch`? | Cannot normally set the `Cookie` header directly | Cannot forge `Set-Cookie` on responses |
| Readable via `response.headers.get(...)`? | Not applicable to request cookies | `Set-Cookie` is forbidden from Fetch API exposure |

Example:

```http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=<hidden-value>; Path=/; HttpOnly; SameSite=Lax
```

The next request may send:

```http
GET /observe/echo HTTP/1.1
Host: localhost:8080
Cookie: JSESSIONID=<hidden-value>
```

You **do not** see `HttpOnly; SameSite=Lax` in the `Cookie` request header. Those attributes were already used by the browser to **decide whether to send the cookie** and live in the cookie store / issuing response—they are not echoed back on every request.

### One response can contain multiple `Set-Cookie` headers

Per the HTTP specification, a server can emit multiple `Set-Cookie` header fields, each setting one cookie. Some DevTools views group them as a list; **do not parse them as a single comma-separated header**, because the `Expires` attribute itself can contain a comma.

When debugging, inspect **each cookie set or deleted** with its name, domain, path, and any browser acceptance/rejection reason. Never copy full `Set-Cookie` headers with live values into tickets, Slack, or unprotected logs.

## 12. Reading cookie attributes to understand why a cookie wasn't sent

| Attribute | Primary effect | Common real-world mistake |
| --- | --- | --- |
| `Domain` | Hostname scope for the cookie; omitted usually means host-only | Wrong domain or overly broad subdomain exposure |
| `Path` | Restricts request paths receiving the cookie | A `Path=/account` cookie is not sent to `/api` |
| `Secure` | Cookie is only sent over secure channels per browser rules | Local HTTP or proxy TLS termination differs from HTTPS |
| `HttpOnly` | Script cannot read the cookie via `document.cookie` | JS cannot see session cookie even though the browser sends it |
| `SameSite=Strict` | Restricts sending cookie in cross-site interactions | Cross-site navigation/fetch lacks the cookie |
| `SameSite=Lax` | Usually allows safe top-level cross-site navigation, restricts cross-site subresources/unsafe requests | Cross-site form POST lacks the cookie |
| `SameSite=None` | Allows cookie across many cross-site contexts; **requires `Secure`** | Cookie rejected if `Secure` is missing; third-party policies may still block |
| `Max-Age` | Relative lifetime; `0` usually requests deletion | Cookie deleted immediately or unexpected TTL |
| `Expires` | Absolute expiration timestamp | Clock skew or mismatch with `Max-Age` |
| `Partitioned` | Cookie partitioned by top-level site in browsers supporting CHIPS | Cookie absent in a different partition context |
| `__Host-` prefix | Requires `Secure`, `Path=/`, and no `Domain` in supporting browsers | Browser rejects cookie failing any requirement |

A **host-only** cookie for `localhost` can be sent to both ports 8080 and 8081 of `localhost` if other attributes allow; cookies are **not isolated by port**. Conversely, a cookie for `localhost` does not automatically apply to hostname `127.0.0.1`.

Example production session cookie:

```http
Set-Cookie: JSESSIONID=<hidden>; Path=/; Secure; HttpOnly; SameSite=Lax
```

For apps intending to keep cookies host-only, do not set `Domain` just so JavaScript on another subdomain can read them. **Cookie scope is a trust boundary**, especially when subdomains do not share the same security posture.

### `SameSite` is not CORS

A page on `http://localhost:8081` fetching `http://localhost:8080` is **cross-origin** yet normally **same-site**. A `SameSite=Lax` cookie can still be sent if the request uses `credentials: "include"` and other cookie rules allow. JavaScript still needs CORS to read the response.

A cross-site page may have cookies blocked by `SameSite=Lax` on a cross-site POST, yet that does **not** mean CORS prevents all CSRF. HTML forms, top-level navigations, cookie usage, and browser exceptions must be evaluated separately.

### Deleting cookies requires matching scope

On logout, the server may send:

```http
Set-Cookie: JSESSIONID=; Path=/; Max-Age=0; HttpOnly
```

Browsers delete cookies by matching **name, domain, and path**. If the original cookie was created with `Path=/portal` or a different domain, a deletion response with `Path=/` will not necessarily remove that cookie. In Network, inspect the logout response, then check the cookie jar and the **next request** rather than checking `request.getCookies()` on the logout request itself to verify deletion took effect.

## 13. Reading response headers: data, caching, CORS, and security policies

In Network → Response Headers, group headers by **purpose** rather than searching for a single "security header":

| Group | Representative headers | Question answered |
| --- | --- | --- |
| Content | `Content-Type`, `Content-Encoding`, `Content-Length` | How is the body formatted/compressed? |
| Cache | `Cache-Control`, `ETag`, `Vary`, `Expires` | Can the response be cached or reused? |
| Cookie | `Set-Cookie` | Which cookies is the browser asked to store/delete? |
| CORS | `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Access-Control-Expose-Headers` | Can the calling origin read the response? |
| CORS preflight | `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, `Access-Control-Max-Age` | Can the browser send the actual request's method/headers? |
| CSP | `Content-Security-Policy`, `Content-Security-Policy-Report-Only` | Which content may the browser load, execute, or connect to? |
| HTTPS | `Strict-Transport-Security` | Must the browser upgrade connections to HTTPS for this host? |
| MIME | `X-Content-Type-Options: nosniff` | Must the browser honor the declared MIME type rather than sniffing? |
| Frame | `X-Frame-Options`, CSP `frame-ancestors` | May the page be embedded in a frame? |
| Referrer | `Referrer-Policy` | How much of the source URL is sent in `Referer`? |
| Cross-origin isolation | `Cross-Origin-Opener-Policy`, `Cross-Origin-Embedder-Policy`, `Cross-Origin-Resource-Policy` | What constraints apply to cross-origin contexts and resources? |

**Not every header in this table is enabled by Spring Security by default.** For example, Spring Security Servlet adds several default security response headers, yet **CSP is not automatically configured into an application-specific policy**: you must explicitly define CSP. HSTS is typically emitted by Spring Security only on **HTTPS requests**, not on plain HTTP localhost responses.

### Observing a header exists vs. where it is enforced

For example, a response carrying `Content-Security-Policy: connect-src 'self'` is a **policy enforced on the document receiving that CSP**. It does not itself mean the cross-origin API blocked CORS. A `fetch` call can be blocked by the **source page's CSP** before the browser ever sends a request to the API, even if the backend's CORS configuration is valid.

`X-Frame-Options: DENY` can prevent embedding the page in an iframe, yet it does not stop an HTML form on another page from **sending a POST**. HSTS only applies after the browser processes the policy over valid HTTPS and caches it for the host; testing on HTTP localhost is insufficient for production assessment.

### Cached responses and seemingly "unchanged" tests

To accurately observe `Set-Cookie` and the latest headers, watch out for responses served from HTTP cache, a service worker, or a proxy. While debugging, enable Disable cache, check the **Size/Transferred** column, and use `Cache-Control: no-store` on token bootstrap endpoints. Do not wipe a user's entire browser profile/cache as a first step; prefer isolating a clean test browser context.

## 14. CORS: preflight headers vs. actual response headers

From `http://localhost:8081`, a JSON POST with `X-CSRF-TOKEN` may begin with an **OPTIONS** request:

```http
OPTIONS /observe/change HTTP/1.1
Host: localhost:8080
Origin: http://localhost:8081
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

When permitted by the server, the preflight response may look like this (order and casing may vary by implementation):

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: http://localhost:8081
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET,POST,OPTIONS
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN,X-Lab-Client
Access-Control-Max-Age: 600
Vary: Origin,Access-Control-Request-Method,Access-Control-Request-Headers
```

Only then does the **actual request** follow:

```http
POST /observe/change HTTP/1.1
Host: localhost:8080
Origin: http://localhost:8081
Cookie: JSESSIONID=<hidden>
Content-Type: application/json
X-CSRF-TOKEN: <hidden-masked-token>

{}
```

And the **actual response** must also carry appropriate CORS headers if the browser is allowed to read it:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: http://localhost:8081
Access-Control-Allow-Credentials: true

{"updates":1}
```

**Inspect separately** all three parts: the OPTIONS request, the OPTIONS response, and the POST request/response. When preflight fails, the browser normally **does not send the actual POST**; there is no evidence the controller ran or `CsrfFilter` checked the POST token.

### Preflight is not where to look for session cookies

Standard CORS preflights are sent by the browser **without credentials**, even when the subsequent actual request uses `credentials: "include"`. If a backend requires a cookie/session on the preflight before granting CORS, the app easily produces failures that users only see as CORS errors. Spring Security CORS configuration should allow preflight evaluation before mechanisms requiring user context.

`Access-Control-Request-Headers` lists the **names** of headers the actual request plans to send, not token values. Seeing OPTIONS without `X-CSRF-TOKEN: ...` is completely normal—not a sign the client forgot CSRF on the POST.

### Does CORS let scripts read all response headers?

**No.** On a CORS-permitted cross-origin fetch, JavaScript can access only CORS-safelisted response headers and headers explicitly listed in `Access-Control-Expose-Headers`.

Lab illustration:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: http://localhost:8081
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: X-Lab-Response
X-Lab-Response: visible-when-exposed
X-Lab-Hidden: not-exposed-cross-origin
```

On `localhost:8081`:

```javascript
const response = await fetch("http://localhost:8080/observe/ping", {
  credentials: "include",
  mode: "cors"
});

console.log(response.headers.get("x-lab-response"));
// "visible-when-exposed"

console.log(response.headers.get("x-lab-hidden"));
// null, even though DevTools shows that response header.

console.log(response.headers.get("set-cookie"));
// null, even if the server emitted Set-Cookie.
```

`Set-Cookie` remains a **forbidden response-header name** in the Fetch API and cannot be exposed to JS by adding `Set-Cookie` to `Access-Control-Expose-Headers`. If the frontend needs a CSRF token, use an explicit bootstrap contract such as a JSON endpoint or a non-`HttpOnly` cookie when appropriate for your threat model—**never** rely on reading raw `Set-Cookie` from JS.

### `Access-Control-Allow-Origin: *` and credentials

When a cross-origin page sends credentialed requests (`credentials: "include"`), do not use `Access-Control-Allow-Origin: *` to grant script access. The server must echo a specific allowed origin and `Access-Control-Allow-Credentials: true`; the browser still enforces its cookie policy. If an API allows multiple origins, configure an explicit allow-list and proper `Vary: Origin` so caches do not serve CORS responses to the wrong origin.

### A request needing no OPTIONS can still be rejected by CORS

Simple cross-origin GETs are usually sent by browsers **without preflight**. If the server omits a matching ACAO header, the browser blocks JS from reading the response, though the server may already have processed the GET. Thus **not seeing OPTIONS does not mean CORS was skipped** or that GET bypassed browser CORS checks.

## 15. Observing CSRF headers and expected tokens

Under the lab configuration:

- `HttpSessionCsrfTokenRepository` holds the **expected raw token** in the server session.
- `XorCsrfTokenRequestAttributeHandler` normally exposes a **masked token** through `_csrf`.
- `GET /observe/csrf` returns JSON with `headerName`, `parameterName`, and `token`; `getToken()` can create/save the token on demand.
- Page JavaScript sends the issued token representation in `X-CSRF-TOKEN`; the request handler resolves the masked token and `CsrfFilter` compares it against the expected raw token.

```mermaid
flowchart TD
  G["GET /observe/csrf"] --> R["Repository raw token T in session"]
  R --> M["XOR handler exposes masked token M"]
  M --> J["JS stores M and header name X-CSRF-TOKEN"]
  J --> P["POST /observe/change + JSESSIONID + header M"]
  P --> X["CSRF resolver decodes M -> T"]
  X --> C{"Does T match session expected token?"}
  C -- "Yes" --> A["Controller increments counter"]
  C -- "No" --> B["HTTP 403, counter unchanged"]
```

Cases to distinguish:

| Observed on actual POST | Possible cause if `403` |
| --- | --- |
| `JSESSIONID` present, `X-CSRF-TOKEN` missing | Client omitted the actual token; expected token may still exist |
| `X-CSRF-TOKEN` present, `JSESSIONID` missing | Token belongs to another session; server cannot find the prior expected token |
| Cookie valid and header present, wrong raw/masked format | Resolver cannot recover the expected token |
| Cookie and header valid, still `403` | Could be authorization or another filter; inspect error source |
| Header casing differs in Network | HTTP header names are case-insensitive; verify logical name, not casing |

**Do not print tokens in the UI or server logs to prove two values match.** For testing, send valid vs. dummy invalid tokens and observe filter outcomes and the counter. If a unit test must inspect a raw token, use test-generated dummy tokens—never log production values.

### `X-XSRF-TOKEN` header and `XSRF-TOKEN` cookie

Another SPA setup using `CookieCsrfTokenRepository` may set an `XSRF-TOKEN` cookie (raw) and expect an `X-XSRF-TOKEN` header. In that case, JavaScript may read the non-`HttpOnly` CSRF cookie and send the raw header per the request handler's contract. However, **the default XOR request handler does not necessarily accept a raw token placed in the header**: configure the matching resolver or use a masked-token endpoint.

Therefore, when switching from the lab's session repository to a cookie repository, do not merely rename cookies/headers and expect everything to work; test both **how the expected token is stored and how the actual token is resolved** separately.

## 16. Security headers: inspecting over HTTPS and along the filter path

Spring Security Servlet can add default security headers to responses passing through the filter chain, for instance:

```http
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
```

These are **common example headers**, not a guarantee that every endpoint or Spring Security version emits the exact same text. Cache headers may vary by controller or proxy; `Cache-Control: no-store` on token endpoints should still be verified directly.

**HSTS:** `Strict-Transport-Security` is typically emitted by Spring Security on valid HTTPS requests, for example:

```http
Strict-Transport-Security: max-age=31536000 ; includeSubDomains
```

Do not expect HSTS on the local HTTP backend `http://localhost:8080`. To evaluate HSTS, use HTTPS with valid certificates, configure reverse proxy / forwarded headers accurately, and inspect the response **the browser actually receives**. Before enabling `includeSubDomains` or `preload` in production, verify that every hostname in scope satisfies HTTPS requirements; never turn them on casually just to improve a header scan score.

**CSP:** Spring Security cannot guess your application's JavaScript/font/image/connect policy. If you configure:

```http
Content-Security-Policy: default-src 'self'; connect-src 'self'
```

on the **source page** at port 8081, `fetch` to the port 8080 API can be blocked by CSP `connect-src` before CORS is evaluated. This example also lacks a `script-src`/nonce for `probe.html`'s inline script, so the browser could block the page script itself. To test `connect-src` cleanly, move the script to a same-origin external file or supply a matching nonce/hash. **Do not use `script-src 'unsafe-inline'` as a production CSP policy** just for lab convenience.

**`Referrer-Policy`:** a policy may truncate or omit `Referer`. Do not infer that the browser dropped `Origin` simply because `Referer` is absent; the two headers serve different purposes, and browsers can send `Origin` without sending the full source page URL.

**Error responses:** check security headers on `403` responses and login redirects as well as `2xx` responses. Behind a reverse proxy, gateway, or custom error handler, the browser may receive a different header set than on success endpoints. Never disable `X-Frame-Options`, CSP, HSTS, or `nosniff` to "fix" an unrelated CORS or CSRF failure.

## 17. Experiment matrix and expected outcomes

Start from a clean browser context with the backend on port 8080 and static server on port 8081. Before POST actions, click `GET CSRF` to establish an expected token. Expected outcomes below assume no interfering browser extensions or enterprise policies and proper localhost cookie storage.

| Source page / action | Key request headers | Expected response / JS view | Conclusion |
| --- | --- | --- | --- |
| `localhost:8080` GET ping | Same-origin; `Origin` may be absent | `200`, JS reads `X-Lab-Response` and `X-Lab-Hidden` | No CORS required |
| `localhost:8081` GET ping | `Origin: http://localhost:8081` | `200`, JS reads `X-Lab-Response`, cannot read `X-Lab-Hidden` | CORS exposes only one custom header |
| `127.0.0.1:8081` GET ping | `Origin: http://127.0.0.1:8081` | Script cannot read response due to disallowed origin | Network and JS see different views |
| `localhost:8080` first GET CSRF | May lack `Cookie` | Response may carry `Set-Cookie: JSESSIONID` | Cookie is issued **on the response** |
| `localhost:8080` POST missing CSRF after GET | Has `Cookie: JSESSIONID`; missing `X-CSRF-TOKEN` | `403`, counter unchanged | CSRF rejects missing actual token |
| `localhost:8080` POST valid token | Has JSESSIONID and CSRF header | `200`, counter increments | Server validates matching session/token |
| `localhost:8081` GET CSRF with `include` | `Origin`, credentials mode allows cookies | CORS allows, cookie can be stored/sent | Cross-origin yet same-site |
| `localhost:8081` POST valid token with `include` | Preflight; actual POST has cookie + CSRF header | `200`, counter increments | Both CORS and CSRF pass |
| `localhost:8081` POST valid token with `omit` | Has CSRF header, missing session cookie | Usually `403`, counter unchanged | Token from prior session is insufficient |
| `localhost:8081` POST missing CSRF | Preflight may still occur due to JSON body | Actual POST `403` | CORS allowing send does not mean CSRF passed |
| `127.0.0.1:8081` POST JSON/CSRF | Disallowed OPTIONS origin | Browser typically skips sending actual POST | Fails at CORS preflight |

**Conditional outcomes:** Chrome, Firefox, WebKit, and different browser versions may vary in third-party cookie policies, preflight caching, and Console message wording. Prioritize verifying **actual requests, JS-visible statuses, sent cookies, and counter mutations** over matching exact error text.

### Same-site testing does not mean same-origin

When moving from port 8080 to 8081, the `localhost` cookie can still be sent with `credentials: "include"`, yet CORS is still needed to read responses. Do not replace CORS by widening cookie `Domain`: cookies are not scoped by port, and CORS does not manage session mechanics.

### Disallowed-origin testing

If GET ping from `127.0.0.1:8081` is blocked by CORS, the browser may **already have sent the GET request** to the backend and then prevented JavaScript from reading the response. If a JSON POST is blocked at preflight, the browser may **never send the actual POST**. Both show CORS errors in Console, yet server behavior is completely different.

## 18. Playwright: verifying cookie metadata and header visibility in the browser

`MockMvc` verifies Servlet server behavior; it **does not enforce the Same-Origin Policy, cookie jar, or Fetch response-header filtering** like a browser. To evaluate real user-facing behavior, use Playwright or an equivalent browser automation tool in a lab environment.

Assumes Node.js is installed, both the lesson backend and static server are running, and you have **a separate test project**:

```bash
npm install --save-dev @playwright/test
npx playwright install chromium
```

Create `tests/headers-and-cookies.spec.ts` in the sample test project:

```typescript
import { test, expect } from "@playwright/test";

test("same-origin: cookie is stored yet token remains mandatory",
  async ({ page, context }) => {
    await page.goto("http://localhost:8080/probe.html");
    await page.locator("#csrf").click();
    await expect(page.locator("#result")).toContainText("Token issued");

    const cookies = await context.cookies("http://localhost:8080");
    const session = cookies.find(cookie => cookie.name === "JSESSIONID");
    expect(session).toBeDefined();
    expect(session?.httpOnly).toBe(true);
    // Inspect metadata only; never log cookie.value.

    const readCounter = async () =>
      page.evaluate(async () => {
        const response = await fetch("/observe/counter", {
          cache: "no-store"
        });
        if (!response.ok) throw new Error("Cannot read counter");
        const body = await response.json();
        return Number(body.updates);
      });

    const before = await readCounter();
    await page.locator("#invalid").click();
    await expect(page.locator("#result")).toContainText("HTTP 403");
    expect(await readCounter()).toBe(before);

    await page.locator("#valid").click();
    await expect(page.locator("#result")).toContainText("HTTP 200");
    expect(await readCounter()).toBe(before + 1);
  }
);

test("cross-origin: only exposed headers are readable",
  async ({ page }) => {
    await page.goto("http://localhost:8081/probe.html");
    await page.locator("#ping").click();

    await expect(page.locator("#result"))
      .toContainText("HTTP 200");
    await expect(page.locator("#result"))
      .toContainText("X-Lab-Response: visible-when-exposed");
    await expect(page.locator("#result"))
      .toContainText("X-Lab-Hidden: null");
    await expect(page.locator("#result"))
      .toContainText("Set-Cookie via JS: null");
  }
);

test("allowed cross-origin: credentials include works",
  async ({ page }) => {
    await page.goto("http://localhost:8081/probe.html");
    await page.locator("#csrf").click();
    await expect(page.locator("#result")).toContainText("Token issued");
    await page.locator("#valid").click();
    await expect(page.locator("#result")).toContainText("HTTP 200");
    await page.locator("#omit").click();
    await expect(page.locator("#result")).toContainText("HTTP 403");
  }
);

test("origin not granted CORS: script cannot read response",
  async ({ page }) => {
    await page.goto("http://127.0.0.1:8081/probe.html");
    await page.locator("#ping").click();
    await expect(page.locator("#result"))
      .toContainText("Cannot read/send");
  }
);
```

Run in the configured Playwright project:

```bash
npx playwright test tests/headers-and-cookies.spec.ts
```

The first test checks that `JSESSIONID` **is present and `HttpOnly=true`** using Playwright's out-of-page API without logging `cookie.value`. **Playwright holds higher automation privileges than in-page JavaScript**, so `context.cookies()` being able to read metadata (or even values if requested) does not prove page scripts can read `HttpOnly` cookies.

### Do not replace CORS tests with Playwright's network API

For example, `page.request.get(...)` or a Node-side HTTP client can read responses **that page JavaScript cannot read**. To test CORS, the tests above click buttons on the page and observe results from **`fetch` running inside the browser**, rather than drawing conclusions from privileged request APIs.

When you need to log request events with Playwright:

```typescript
page.on("request", request => {
  const url = new URL(request.url());
  if (url.hostname === "localhost" && url.port === "8080") {
    console.log(`${request.method()} ${url.pathname}`);
  }
});
```

This snippet logs only method and path—never `Cookie`, `Authorization`, CSRF tokens, or query strings. Do not assume Playwright's event listener surfaces **every OPTIONS preflight** identically across all browsers: when verifying preflight, combine DevTools, appropriate network instrumentation, and preflight cache state.

### When are cookie assertions prone to fail?

- Another test already created a session in the same browser context.
- The browser enforces third-party cookie restrictions or partitioned cookie storage.
- The backend runs on a hostname other than `localhost`, changing cookie domain/path.
- Security/container settings customized the session cookie name away from `JSESSIONID`.
- Parallel tests share the same counter, breaking the `before + 1` assertion's isolation.

Therefore, use a **fresh context per test**, keep hostnames consistent, and avoid running concurrent test cases that mutate the same global counter. If your app renames the session cookie, update the assertion to match rather than assuming no session exists.

## 19. MockMvc: verifying server headers, not replacing the browser

Use Spring Boot Test + Spring Security Test to confirm the backend actually produces the expected headers and declares the CORS policy correctly.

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
class HeaderObservationMvcTest {

    @Autowired MockMvc mvc;

    @Test
    void responseContainsBothCustomHeadersOnServer() throws Exception {
        mvc.perform(get("/observe/ping"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "X-Lab-Response", "visible-when-exposed"))
            .andExpect(header().string(
                "X-Lab-Hidden", "not-exposed-cross-origin"))
            .andExpect(header().string(
                "Cache-Control", containsString("no-store")));
    }

    @Test
    void allowedOriginGetsCorsHeaders() throws Exception {
        mvc.perform(get("/observe/ping")
                .header("Origin", "http://localhost:8081"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "http://localhost:8081"))
            .andExpect(header().string(
                "Access-Control-Allow-Credentials", "true"))
            .andExpect(header().string(
                "Access-Control-Expose-Headers",
                containsString("X-Lab-Response")));
    }

    @Test
    void preflightCanRequestCustomCsrfHeader() throws Exception {
        mvc.perform(options("/observe/change")
                .header("Origin", "http://localhost:8081")
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin",
                "http://localhost:8081"))
            .andExpect(header().exists(
                "Access-Control-Allow-Headers"));
    }

    @Test
    void unsafeRequestWithoutCsrfTokenIsRejected() throws Exception {
        mvc.perform(post("/observe/change"))
            .andExpect(status().isForbidden());
    }
}
```

These tests prove **the server emits the headers and rejects invalid CSRF requests**, but **do not prove** the browser sent cookies or that JavaScript could read `X-Lab-Hidden`. Seeing custom headers in MockMvc responses does not contradict browser filtering; verifying that filtering is precisely the purpose of the Playwright checks.

If you have multiple `SecurityFilterChain` beans or custom CORS filters, write separate tests for each route/chain. `MockMvc` does not fully reproduce TLS, HSTS, DNS, proxies, or browser policies.

## 20. Diagnostic matrix: headers look right yet behavior fails

| Symptom | Do not jump to this conclusion | Check instead |
| --- | --- | --- |
| Response has `Set-Cookie`, yet Application lacks the cookie | The server definitely omitted the cookie | DevTools → blocked reason; `Domain`, `Path`, `SameSite`, `Secure`, credentials mode, third-party policy |
| Application has `JSESSIONID`, yet request lacks `Cookie` | The server deleted the session | Origin/hostname, path, `fetch.credentials`, cookie blocking, and the actual request |
| `document.cookie` omits `JSESSIONID` | The browser did not store the cookie | `HttpOnly` hides it from JS while the browser still sends it |
| JavaScript sees `response.headers.get("set-cookie") === null` | The server did not send a cookie | Fetch always hides `Set-Cookie`; inspect Network |
| JavaScript reads `X-Lab-Response` but not `X-Lab-Hidden` | The backend omitted `X-Lab-Hidden` | `Access-Control-Expose-Headers` on the actual response |
| Network shows `200`, yet `fetch` throws `TypeError` | Business logic failed | CORS response, CSP, mixed content, browser policy, and read permissions |
| Browser does not send the actual POST | CSRF filter returned `403` | OPTIONS preflight and CORS result before POST |
| POST carries CSRF header yet receives `403` | Sending any token is enough | Same session?, raw/masked resolver, expected token, authorization |
| CSRF cookie and CSRF header match byte-for-byte yet `403` | Spring Security is broken | XOR handler may expect a masked token while the SPA sends raw |
| `GET /observe/csrf` emits a new `JSESSIONID` | GET performed business mutation | Controller `getToken()` may create a session to store the CSRF token |
| `Origin` header absent on a GET | Browser skipped all origin checks | Not every same-origin/simple GET includes Origin; inspect context |
| `Sec-Fetch-Site` header missing | Request came from outside a browser | Not every client/browser sends Fetch Metadata |
| HSTS missing on `http://localhost:8080` | App security headers are disabled | HSTS normally applies over HTTPS, not local HTTP |
| CSP blocks `fetch` despite valid ACAO | Backend CORS is broken | Source page's CSP `connect-src` and Console |
| Cookie disappears after logout, yet logout request carried it | Cookie deletion failed | Distinguish the outgoing request from the cookie jar **after the response** |
| CORS works on one node but not another | Browser randomness | Gateway, load balancer, `Vary: Origin`, header rewrites, multiple chains |
| Security headers present on `200` but missing on `403` | App strips protection on errors | Error dispatch/proxy/different handler; test actual error paths |

### Seven-step investigation workflow

1. **Identify exact page and API origins** by scheme/host/port. Record exact running URLs rather than generic labels like "frontend" and "backend."
2. **Determine which requests the browser actually sent**: was there an OPTIONS; was there an actual GET/POST; did a redirect, service worker, or cache serve the response?
3. **Inspect request headers on the actual request**: `Origin`, `Cookie` (mark presence only, never copy values), CSRF header, `Content-Type`, `Sec-Fetch-*`.
4. **Inspect response headers on that exact request**: status, ACAO/ACAC/Expose-Headers, `Set-Cookie`, CSP, HSTS, cache headers, and other directives.
5. **Inspect the cookie jar after the response**: cookie name, host/domain, path, SameSite, Secure, HttpOnly, expiry, and blocked/rejected reasons.
6. **Check JavaScript readability and server side effects**: could script read status/body; when a request should be blocked, did the counter or business data change?
7. **Verify with isolated tests**: MockMvc for server-emitted headers, Playwright/DevTools for browser policy, and HTTPS tests when behavior depends on TLS/HSTS.

Never skip step 2. A simple cross-origin GET may **reach the backend** while JS is blocked from reading the response; a POST failing preflight may **never reach the controller**.

## 21. Redirects, proxies, and service workers complicate header observation

In a real Spring Security app, a single user action can span multiple HTTP hops:

```text
POST /login
  -> 302 Found
     Set-Cookie: JSESSIONID=...
     Location: /home
  -> GET /home
     Cookie: JSESSIONID=...
  -> 200 OK
```

If you inspect only the final `GET /home`, you may miss **`Set-Cookie` on the redirect response**. Enable **Preserve log**, select each `POST`, `302`, and `GET` individually, and inspect their headers separately. Determine **which request issued the cookie** and **which request sent it**, rather than conflating them into an imaginary single response.

### Proxies and reverse proxies can rewrite headers

When Spring Boot sits behind Nginx, a load balancer, or an API gateway:

- The backend may see internal HTTP while the browser connects over external HTTPS.
- The proxy may add, remove, or overwrite `Set-Cookie` attributes, HSTS, CSP, ACAO, or cache headers.
- Path rewriting can break expected cookie `Path`/routing.
- Misconfigured forwarded-header handling can cause wrong-scheme redirects or unexpected `Secure` cookie behavior.
- Caches ignoring `Vary: Origin` can serve one origin's CORS response to another origin.

**The source of truth for browser behavior is the final response the browser receives**, not just server unit-test output or backend logs. You still need server-side checks to identify which tier modified the headers.

### Service workers and caches

A service worker can intercept `fetch` and return cached or synthesized responses per application logic. When reproducing an issue:

1. Check DevTools **Application → Service Workers** and Network indicators.
2. Bypass/unregister only **the lab origin's** service worker—never wipe active work browser data indiscriminately.
3. Verify the request actually crossed the network to Spring Boot.
4. Use a clean browser context for repeatable tests.

Never use `curl` returning the right headers to dismiss a browser bug when the browser request is handled differently by a service worker, CSP, or cookie policy.

## 22. Recording evidence without leaking secrets

In DevTools, **Copy as cURL** or exporting a **HAR** file can capture `Cookie`, `Authorization`, bearer tokens, CSRF tokens, query strings, and personal data. **Never paste raw dumps** into documentation, issue trackers, or public chat channels. If sharing is required, use a dedicated test profile, dummy tokens, and redact all sensitive values.

### Single-request test report template

| Field | Example value |
| --- | --- |
| Test ID | `HEADER-COOKIE-POST-03` |
| Browser | Chromium/Firefox/WebKit and actual version |
| Source page | `http://localhost:8081/probe.html` |
| Target API | `http://localhost:8080/observe/change` |
| Relationship | Cross-origin, same-site |
| Actual method | POST |
| Preflight present? | Yes / no / cached |
| CORS response | ACAO matches origin, ACAC true |
| Request cookie | Present/absent (**never record value**) |
| CSRF header | Present/absent; expected name/format |
| Cookie jar after response | Cookie name, HttpOnly/Secure/SameSite, blocked reason |
| JS could read response? | Yes/no and reason if identified |
| HTTP status | Actual Network status and JS-visible status if any |
| Side effect | Whether counter incremented |
| Conclusion | CORS, cookie policy, CSRF, CSP, session, or undetermined |

### Safe server-side request header logging

Never log all `request.getHeaderNames()` along with their values, because many headers contain credentials. In the lab endpoint, return only **boolean presence flags**. In production telemetry, include normalized route, method, a small allow-listed set of header names of interest, security chain, and a non-sensitive correlation ID.

Conceptual example:

```text
event=http_protection_debug
route=/observe/change
method=POST
origin_present=true
cookie_present=true
csrf_header_present=false
status=403
correlation_id=<random-non-secret-id>
```

Never use the session ID or CSRF token as the correlation ID. When logging client-supplied `Origin`, URLs, or user-agents, bound length and sanitize special characters to prevent log injection, data exposure, and high cardinality.

### Non-browser HTTP clients

`curl` can inspect server headers:

```bash
curl -i -H "Origin: http://localhost:8081" \
  http://localhost:8080/observe/ping
```

`curl` **does not enforce the Same-Origin Policy, CSP, third-party cookie policies, or JavaScript Fetch response filtering** like a browser. It can read `Set-Cookie` straight off the wire and set arbitrary `Origin` headers. Thus it checks **server responses**, not whether JavaScript on that origin is allowed to read the data.

## 23. Extending observations to Spring Security Reactive

The browser side—Network, Storage, CORS, SameSite, CSP, Fetch API, preflight, HSTS—follows the exact same model whether the API runs on **Spring Security Servlet** or **WebFlux**. Only the server-side class names change:

| Servlet | WebFlux equivalent |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `CsrfFilter` | `CsrfWebFilter` |
| `CsrfTokenRepository` | `ServerCsrfTokenRepository` |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| `CookieCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| `CsrfTokenRequestHandler` | `ServerCsrfTokenRequestHandler` |
| `HttpServletRequest` | `ServerWebExchange` |

Reactive endpoints may handle `Mono<CsrfToken>` or deferred tokens per the WebFlux contract, rather than copying Servlet's `@RequestAttribute("_csrf") CsrfToken` directly into `ServerHttpSecurity`.

When swapping backends, **keep the same browser test matrix**: does GET token create/store a cookie as needed, does the actual POST carry the cookie and CSRF header, does CORS preflight succeed, can JS read the response, and do rejected requests leave zero side effects? Compare behavior by HTTP mechanics rather than solely by class names.

## 24. Scenario-based hands-on exercises

### Exercise A — Find the exact request that issues the session cookie

Open `http://localhost:8080/probe.html` in a fresh browser context, enable Preserve log, click `GET CSRF`, then click `GET echo request metadata`.

**Task:** identify which request **did not send** `JSESSIONID`, which response **emitted** `Set-Cookie`, and which request **subsequently sent** `Cookie`. Record `HttpOnly`, `SameSite`, and `Path` without copying the cookie value.

**Expected answer:** a session-backed token can cause the server to create a session when `/observe/csrf` materializes the token. `JSESSIONID` is set on the response and then appears on the next request if cookie policy allows. `HttpOnly` does not prevent the browser from sending the cookie.

### Exercise B — Two response headers, one readable by JavaScript

On both the same-origin page and `localhost:8081`, click `GET ping`. Compare Network Response Headers against the `X-Lab-Response` and `X-Lab-Hidden` lines in the UI.

**Expected answer:** the server response carries both headers; same-origin JS can read both, whereas cross-origin JS reads only the exposed `X-Lab-Response`. `response.headers.get("set-cookie")` never exposes cookies to JS.

### Exercise C — Cookie exists, yet request does not send it

From `localhost:8081`, click GET CSRF with credentials include, then POST using the `credentials=omit` button.

**Task:** inspect the POST request in Network for the presence/absence of `Cookie`, and compare status and counter. **Expected answer:** the client can still send the CSRF header cached in JS, yet omits the session cookie; the backend cannot locate the prior session's expected raw token and rejects the POST.

### Exercise D — Comparing preflight and actual request

From port 8081, click `POST with CSRF header`; in Network find `OPTIONS /observe/change` and `POST /observe/change`.

**Task:** classify which headers belong to preflight and which belong to the actual request. **Expected answer:** `Access-Control-Request-Method` and `Access-Control-Request-Headers` appear on OPTIONS; the cookie and CSRF header value appear on POST if policy permits. If OPTIONS was cached, refresh using an appropriate clean context to observe it again.

### Exercise E — Disallowed CORS origin

Open `http://127.0.0.1:8081/probe.html`, click `GET ping`, then try the JSON POST.

**Task:** explain how a GET whose response cannot be read differs from a POST not sent due to preflight. **Expected answer:** the simple GET may have reached the backend while JS is blocked by CORS from reading; the POST requiring preflight may never reach the backend if the origin is rejected at OPTIONS.

### Exercise F — Cookie scope and hostname

With a session cookie stored for `localhost`, compare requests to `localhost:8080`, `localhost:8081`, and `127.0.0.1:8081`.

**Expected answer:** cookies are not partitioned by port, yet they are scoped by hostname/path alongside `Secure`, `SameSite`, and credentials rules; a cookie for `localhost` never becomes a cookie for `127.0.0.1`.

### Exercise G — CSP blocking before CORS

In a separate copy of the test lab, add CSP to the source page:

```http
Content-Security-Policy: default-src 'self'; connect-src 'self'
```

Move the test page's JavaScript to a same-origin external script or configure an appropriate script CSP, then try fetching the port 8080 API.

**Expected answer:** the browser can block `fetch` via the source page's `connect-src`, even though the backend CORS allow-list is valid. This is a CSP failure, not a CSRF token failure.

### Exercise H — Comparing `403` and `200` response headers

Compare response headers of a POST missing a token vs. a POST with a valid token. Note `Content-Type`, cache headers, security headers, and whether JavaScript can read the response.

**Expected answer:** the tokenless request leaves the counter unchanged, and the response may be a Spring Security error page/`403` rather than controller JSON. Never assume every `403` comes from CSRF without checking which filter generated it.

### Exercise I — Testing behind a reverse proxy

Place the lab backend behind an HTTPS proxy **in a test environment only** and observe `Set-Cookie`, `Strict-Transport-Security`, `Content-Security-Policy`, and `Access-Control-Allow-Origin` in the browser. Compare with the internal server to spot which layer adds or strips headers.

**Expected answer:** the browser enforces policies solely from the final response it receives; a header verified in `MockMvc` does not guarantee the proxy preserved it or that the browser accepted the cookie.

## 25. Self-check questions

1. How do `Cookie` and `Set-Cookie` differ in direction and contents?
2. Why can an initial request lack a session cookie while its response contains `Set-Cookie`?
3. Why does `response.headers.get("set-cookie")` returning `null` not prove the backend omitted the cookie?
4. Under what conditions does `HttpOnly` differ from `Secure` and `SameSite`?
5. Why can a `localhost` cookie be sent to two different ports while CORS still treats them as different origins?
6. If a cookie appears in Application yet is missing on a POST, which conditions do you check?
7. Can `Access-Control-Expose-Headers` let JavaScript read `Set-Cookie`? Why or why not?
8. Which headers does the browser generate on an OPTIONS preflight, and do they carry the CSRF token value?
9. If preflight fails, can you conclude `CsrfFilter` rejected the actual POST?
10. Why can a simple cross-origin GET reach the backend while `fetch` cannot read the response?
11. Do `Origin` and `Referer` serve the same purpose and always appear together?
12. Can `Sec-Fetch-Site: same-site` appear on a cross-origin request? Give an example.
13. When does a custom `X-CSRF-TOKEN` header force the browser to send a preflight?
14. Why can a request carrying a CSRF header yet missing a session cookie still receive `403`?
15. Why shouldn't you compare an HTML masked token against a cookie/session raw token via plain string equality?
16. If `ResponseEntity` returns `X-Lab-Hidden` yet cross-origin JavaScript sees `null`, is that a server bug?
17. Which security headers should be verified on HTTPS responses rather than inferred from HTTP localhost?
18. How do CSP `connect-src` and CORS differ?
19. Why do Playwright `context.cookies()` and JavaScript `document.cookie` have different visibility?
20. What makes a test asserting an exact count of OPTIONS preflights flaky?
21. Why must HAR captures or "Copy as cURL" snippets be redacted before sharing?
22. How can you tell whether a service worker or proxy altered response headers?
23. When running the same tests against Spring Security WebFlux, which test aspects stay identical and which classes change?
24. Why is verifying **no side effect occurred** more critical than merely seeing `403`?

## 26. Browser testing acceptance checklist

| Check item | Passing criterion |
| --- | --- |
| Source/target origins | Actual scheme, hostname, and port recorded |
| Origin vs. site | Cross-origin not treated as synonymous with cross-site |
| Preflight | OPTIONS distinguished from actual request, accounting for preflight cache |
| Request headers | Inspected on the right request; provisional headers not used as sole proof |
| Sent cookies | Presence/absence verified on actual request without copying cookie values |
| Response `Set-Cookie` | Name/scope/flags and any browser block reason checked |
| Cookie jar | Post-response state verified without confusing issued cookies with sent cookies |
| `HttpOnly` | Verified JavaScript does not need to read session ID |
| `Secure`, `SameSite`, `Path`, `Domain` | Verified per environment and real HTTPS when needed |
| Credentials mode | `same-origin`, `include`, and `omit` distinguished |
| CORS allow-list | Exact origin, ACAC/ACAO, and `Vary` valid |
| Exposed headers | DevTools Response Headers compared against Fetch API visibility |
| Forbidden headers | JS not expected to read `Set-Cookie` or forge `Cookie`/`Origin` |
| CSRF | Correct header/form token, session, and raw/masked resolver |
| Side effects | Invalid CSRF requests leave counters and data unchanged |
| CSP | `connect-src`, `form-action`, and script policy checked on **source page** |
| HSTS | Evaluated over HTTPS with valid hostname; not inferred from HTTP localhost |
| Error security headers | Verified across 2xx, 3xx, and 403, behind proxies if present |
| Browser automation | Clean browser context used; HTTP clients not substituted for CORS checks |
| Sensitive data | No cookies, tokens, auth headers, or unredacted HARs logged |
| Repeatability | Browser version, server ports, cache, service workers, and proxies documented |
| Servlet/Reactive | Backend APIs adapted while keeping the same browser-level assertions |

**Remember:** **Cookie jar, request `Cookie`, response `Set-Cookie`, and what JavaScript can read are four distinct layers.** Browser testing in Spring Security must follow the chain **page origin → actual sent request headers → response headers → browser cookie/policy acceptance → what JavaScript can read → whether server state changed**. Conclusions are reliable only when you isolate CORS, CSRF, cookies, CSP, HSTS, sessions, authorization, and proxy or browser modifications.
