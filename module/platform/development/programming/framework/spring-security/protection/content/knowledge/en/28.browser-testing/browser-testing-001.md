# Building Same-Origin and Cross-Origin Test Pages

An API can pass `MockMvc` yet still fail in the browser because of the **Same-Origin Policy**, CORS preflight, cookie `SameSite`, `Secure`, `HttpOnly`, CSP, or redirect rules. Conversely, a page on an origin that is not allowed to read responses can still **send certain types of requests** to the server; this is why CORS cannot replace CSRF protection. To test HTTP security with real-world value, you need to build **test pages hosted on controlled origins**, vary each condition one by one, and observe browser behavior before blaming a `403` error, a `fetch` failure, or a missing cookie.

This lesson belongs to the **Browser Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module applies HTTP and browser defense layers in Spring Security—from CSRF, CORS, security headers, CSP, and HSTS to the HTTP firewall and session protection—across both Servlet and Reactive stacks. This lesson builds a small browser lab with **Spring Security Servlet**, one same-origin page, and one cross-origin page, while also showing how to extend the checks to WebFlux without mixing up APIs.

**Objectives:** distinguish *origin* from *site*; run test pages across two origins; demonstrate that a browser can send yet fail to read certain cross-origin requests; inspect CORS, cookies/sessions, CSRF tokens, and preflight in DevTools; organize automated tests; and diagnose results objectively.

## 1. Distinguishing origin, site, and host before building the lab

An **origin** is defined by the tuple **scheme + hostname + port** of a URL. Two pages that differ in any one of these three components are *cross-origin*.

| Page URL | API URL | Relationship |
| --- | --- | --- |
| `http://localhost:8080` | `http://localhost:8080` | **Same-origin** |
| `http://localhost:8081` | `http://localhost:8080` | **Cross-origin** due to different port |
| `http://127.0.0.1:8081` | `http://localhost:8080` | **Cross-origin** due to different hostname and port |
| `https://app.example.test` | `https://api.example.test` | **Cross-origin** due to different hostname |
| `http://app.example.test` | `https://app.example.test` | **Cross-origin** due to different scheme |

**Site** in cookie `SameSite` policy is not identical to origin. Under *schemeful same-site*, browsers generally evaluate the scheme and **registrable domain** (eTLD+1); ports do not change the site. For IP addresses or special hostnames such as `localhost`, site-matching rules have specific nuances.

For example, `http://localhost:8080` and `http://localhost:8081` are **two different origins but the same site**. In an HTTPS environment, `https://app.example.test` and `https://api.example.test` are typically different origins but share the same site `https://example.test`. Meanwhile, `https://attacker.other.test` is cross-site relative to `https://api.example.test`.

This distinction matters because:

- **CORS** controls whether JavaScript running on origin A can read responses from and perform certain requests to origin B.
- **Cookie `SameSite`** can determine whether a cookie is sent in a cross-site context, even on a request whose response CORS forbids reading.
- **CSRF** protects state-changing requests that use credentials automatically attached by the browser.
- **CSP**, especially `connect-src`, can block a `fetch` call before any CORS outcome can be observed.

Do not write tests assuming that "cross-origin always means cross-site" or "if CORS blocks it, the server never receives the request."

## 2. Lab architecture

We create three entry points to **two servers**:

| Role | URL | Purpose |
| --- | --- | --- |
| API + same-origin test page | `http://localhost:8080/same.html` | Test fetch, cookies, and CSRF without CORS barriers |
| Cross-origin, same-site test page | `http://localhost:8081/cross.html` | Test CORS, preflight, `credentials`, and cookies when **ports differ** |
| Cross-hostname/cross-site test page | `http://127.0.0.1:8081/cross.html` | Observe disallowed CORS, cookie scope differences, and `SameSite` |
| Target API for all pages | `http://localhost:8080/lab/...` | Spring Security backend with CSRF enabled |

```mermaid
flowchart TD
    A["Browser: localhost:8080/same.html"] -->|"same-origin fetch"| D["Spring Boot: localhost:8080 /lab"]
    B["Browser: localhost:8081/cross.html"] -->|"cross-origin, same-site fetch"| D
    C["Browser: 127.0.0.1:8081/cross.html"] -->|"cross-origin, cross-site fetch"| D
    D --> E["CorsFilter / SecurityFilterChain"]
    E --> F["CsrfFilter + session repository"]
    F --> G["REST Controller + counter"]
```

**Safety conditions:** all URLs are local, using dummy data and a test counter. Do not use real accounts, do not expose the lab API on the public internet, do not allow wildcard CORS with credentials, and do not disable CSRF just to make a test page pass.

### Why use both `localhost` and `127.0.0.1`?

Both may point to the local machine, yet they are **not the same hostname/origin** in the browser. A host-only cookie stored for `localhost` is not treated as a cookie for `127.0.0.1`, and the browser may treat a request from a `127.0.0.1` page to a `localhost` API as cross-site.

This is a visual learning exercise, **not a perfect simulation** of cross-site deployments on the public internet: `localhost` and loopback addresses have several browser security exceptions. To fully evaluate `Secure`, `SameSite=None`, third-party cookies, and HSTS, supplement this with an **HTTPS lab using real test hostnames/domains**.

## 3. What to observe for an accurate diagnosis

In Chrome/Edge/Firefox, open DevTools before testing, enable **Preserve log**, and disable cache when comparing responses. Watch both Network and Application/Storage:

| Observation | Question answered |
| --- | --- |
| **Request URL** and page origin | Is the request same-origin or cross-origin? |
| Request header `Origin` | How does the browser declare the calling origin? |
| `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest` | In what context is the browser sending the request? |
| Is there an `OPTIONS` preflight before POST? | Does the request require and pass a CORS preflight check? |
| `Access-Control-Allow-Origin` | Does the response allow **that exact origin** to read it? |
| `Access-Control-Allow-Credentials` | Is a cross-origin fetch with credentials allowed by CORS? |
| Request `Cookie` and response `Set-Cookie` | Which cookies does the browser actually send or accept? |
| CSRF header and response status | Did the server receive the client's token and pass `CsrfFilter`? |
| Console error | Is the failure from CORS, CSP, cookie policy, network, or script? |
| Response body visible to JavaScript | Does the client **have permission to read** the response? |

A request in DevTools may show an HTTP status while **JavaScript still receives `TypeError: Failed to fetch`** due to CORS or a browser policy. Never use the status displayed in DevTools as proof that script could read the body.

### Separating the three inspection layers

```text
Browser decides whether to send the request (preflight, cookies, CSP, network)
    ↓
Backend decides whether the request is valid (CORS, CSRF, auth, firewall)
    ↓
Browser decides whether script can read the response (SOP/CORS)
```

Depending on the request type, the browser may **never send the actual POST** because preflight failed; or it **may send the POST** yet hide the response from JavaScript. To test properly, determine which layer stopped the request.

## 4. Designing backend behavior to avoid confusing it with authentication errors

In this lab, an `AtomicInteger` counter serves as the state-changing resource without **storing sensitive data**. We mark the lab endpoints as `permitAll()` so no login is required, **while keeping CSRF enabled for POST**. This separates CSRF/CORS errors from authorization errors while learning.

| Endpoint | Method | Behavior |
| --- | --- | --- |
| `/lab/counter` | `GET` | Returns the counter value without changing state |
| `/lab/csrf` | `GET` | Returns the header/parameter names and masked CSRF token; creates a session if needed |
| `/lab/increment` | `POST` | Increments the counter **only after passing the security filters** |
| `/same.html` | `GET` | Same-origin static page |

Key design choices:

1. `GET` must not be used to increment the counter, because GET is a safe method and the default CSRF matcher does not require a token for it.
2. `POST` always requires a CSRF token under the lab configuration, even when `permitAll()`.
3. `/lab/counter` can be read to verify whether a server-side effect actually occurred.
4. Do not output the session ID or raw underlying token into JSON or logs; the frontend receives only the token representation exposed by the handler.
5. The counter is in-memory state within **a single test process**, not a persistent database; restarting the backend resets the count.

## 5. Spring Boot backend: CSRF enabled, CORS allowed for one exact origin

Use a **Spring Boot 3.x / Spring Security Servlet 6.x** application with the `spring-boot-starter-web` and `spring-boot-starter-security` dependencies. The example uses Java 17 or higher, the lambda configuration DSL, and `jakarta.servlet`. In projects using another Spring Security version, adapt to the corresponding APIs.

### 5.1. `LabSecurityConfig.java`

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
public class LabSecurityConfig {

    @Bean
    SecurityFilterChain labSecurity(HttpSecurity http) throws Exception {
        http
            // Spring Security processes CORS before CSRF checks POST.
            .cors(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/same.html",
                    "/lab/counter",
                    "/lab/csrf",
                    "/lab/increment").permitAll()
                .anyRequest().denyAll())
            // Do not disable CSRF even though endpoints use permitAll.
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    new HttpSessionCsrfTokenRepository())
                .csrfTokenRequestHandler(
                    new XorCsrfTokenRequestAttributeHandler()));

        return http.build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("http://localhost:8081"));
        config.setAllowedMethods(List.of(
            "GET", "POST", "OPTIONS"));
        config.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/lab/*", config);
        return source;
    }
}
```

**Why configure it this way?**

- **`permitAll()` does not disable CSRF**: `POST /lab/increment` still requires a valid CSRF token.
- `HttpSessionCsrfTokenRepository` stores the **expected raw token** in the session so that requests with and without a session cookie behave clearly differently.
- `XorCsrfTokenRequestAttributeHandler` exposes the **masked token** to the frontend. The client sends that exact representation back in `X-CSRF-TOKEN`; never pull the raw token out of the session.
- `.cors(Customizer.withDefaults())` tells Spring Security to use the CORS configuration so browsers can perform preflight and receive responses according to policy.
- Only `http://localhost:8081` is permitted by CORS to read responses from `/lab/` routes. The origin `http://127.0.0.1:8081` is **not** in the allowed list.
- `setAllowCredentials(true)` enables requests carrying cookies, which requires a **specific origin** rather than wildcard `*` in `Access-Control-Allow-Origin` on credentialed responses.
- The custom `X-CSRF-TOKEN` header and `Content-Type: application/json` trigger preflight for cross-origin POSTs. CORS is a browser-enforced control and does not guarantee compliance by arbitrary HTTP clients.

In a real environment with multiple `SecurityFilterChain` beans, verify **which chain matches the request first** and whether CORS/CSRF configuration actually applies to that chain. The lab uses a single chain to reduce noise.

### 5.2. Session cookie for the hands-on exercise

In a local HTTP environment, for example in `application.properties`:

```properties
server.port=8080
server.servlet.session.cookie.same-site=lax
```

Because `localhost:8080` and `localhost:8081` are same-site, a `SameSite=Lax` cookie can be sent on cross-origin requests between the two ports **when `fetch` uses `credentials: "include"`**. If the request from port 8081 uses `credentials: "same-origin"`, the browser **will not** attach cookies to the cross-origin API, even though both origins share the same site.

**For local HTTP lab use only.** In real deployments, require HTTPS, configure `Secure`, and carefully evaluate session cookie `HttpOnly`, `SameSite`, domain/path, and infrastructure policies. `localhost` receives browser security exceptions, so do not use local HTTP results to infer production HTTPS behavior.

## 6. Controller: separating token issuance, state reading, and state mutation

Create the following controller in the Spring Boot application. No database is needed; an in-memory counter is enough to observe **whether a request changed state**.

### `BrowserLabController.java`

```java
import java.util.Map;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab")
public class BrowserLabController {

    private final AtomicInteger counter = new AtomicInteger();

    @GetMapping("/counter")
    Map<String, Integer> counter() {
        return Map.of("value", counter.get());
    }

    @GetMapping("/csrf")
    ResponseEntity<CsrfPayload> csrf(
            @RequestAttribute("_csrf") CsrfToken csrfToken) {

        // Calling getToken() materializes the deferred token if needed.
        CsrfPayload body = new CsrfPayload(
            csrfToken.getHeaderName(),
            csrfToken.getParameterName(),
            csrfToken.getToken());

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
    }

    @PostMapping("/increment")
    Map<String, Integer> increment() {
        // CsrfFilter has already verified the token before entering here.
        return Map.of("value", counter.incrementAndGet());
    }

    record CsrfPayload(
        String headerName,
        String parameterName,
        String token) {}
}
```

At `GET /lab/csrf`, `csrfToken.getToken()` resolves the deferred token: if the session does not yet hold a raw token, the repository can generate/save it and the server issues a session cookie. The `token` value in the JSON produced by the XOR handler is normally a **masked token**, distinct from the raw token stored in `HttpSession`.

**Do not log or print the token in UI output panels.** The test pages below hold the string only in a JavaScript variable and send it back; the display area prints only the header name, token length, status, counter response, or error message. The counter is shared across the test pages so any state-changing request appears immediately on the next read.

### Why doesn't `GET /lab/counter` use CSRF?

It only reads state and requires no token. Under the default CSRF matcher, `GET`, `HEAD`, `OPTIONS`, and `TRACE` do not require CSRF protection. That does **not** mean GET is allowed to modify state. If you implement a GET endpoint with side effects, you violate HTTP semantics and create an attack path that default CSRF protection may not block.

## 7. Same-origin test page: `same.html`

Place the following page at `src/main/resources/static/same.html` in the Spring Boot application. When the backend runs on port 8080, visit:

```text
http://localhost:8080/same.html
```

The page has four buttons: read state, fetch token, try POST without token, and try POST with token. All requests are **same-origin**, so CORS is not needed for JavaScript to read responses.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Browser Lab — Same Origin</title>
</head>
<body>
  <h1>Same-origin: localhost:8080</h1>
  <p>API: <code>/lab/</code> on this same origin.</p>

  <button id="read">Read counter</button>
  <button id="issue">Issue CSRF token</button>
  <button id="without">POST without CSRF</button>
  <button id="with">POST with valid CSRF</button>
  <pre id="result" aria-live="polite">No test run yet.</pre>

  <script>
    let csrf = null;
    const result = document.querySelector("#result");
    const show = (message) => { result.textContent = message; };

    async function showResponse(response) {
      const body = await response.text();
      show(`HTTP ${response.status}\n${body.slice(0, 500)}`);
    }

    async function issueCsrf() {
      const response = await fetch("/lab/csrf", {
        credentials: "same-origin",
        cache: "no-store"
      });
      if (!response.ok) throw new Error(`GET /csrf: ${response.status}`);
      csrf = await response.json();
      show(`CSRF issued; header=${csrf.headerName}; `
          + `token representation length=${csrf.token.length}`);
    }

    document.querySelector("#read").addEventListener("click", async () => {
      try {
        const response = await fetch("/lab/counter");
        await showResponse(response);
      } catch (error) { show(String(error)); }
    });

    document.querySelector("#issue").addEventListener("click", async () => {
      try { await issueCsrf(); }
      catch (error) { show(String(error)); }
    });

    document.querySelector("#without").addEventListener("click", async () => {
      try {
        await issueCsrf(); // Create expected token before testing missing actual token.
        const response = await fetch("/lab/increment", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: "{}"
        });
        await showResponse(response);
      } catch (error) { show(String(error)); }
    });

    document.querySelector("#with").addEventListener("click", async () => {
      try {
        await issueCsrf();
        const response = await fetch("/lab/increment", {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "Content-Type": "application/json",
            [csrf.headerName]: csrf.token
          },
          body: "{}"
        });
        await showResponse(response);
      } catch (error) { show(String(error)); }
    });
  </script>
</body>
</html>
```

**How to test:** click "Read counter", "POST without CSRF", then "POST with valid CSRF", and finally read the counter again. You should see the POST without a token return `403` and **not increment** the counter; the valid POST returns `200` with the new count.

The page fetches a fresh token on each action so the test remains stable against the current session. That is a simplification for the lab, not a requirement that a production SPA call `/csrf` before **every** POST. In a real application, design token lifecycles around login/logout, session timeouts, and cached tokens.

**Observation note:** `showResponse()` may print a container-generated `403` body; the lab does not assume error responses are always JSON. Do not treat an HTML error response as proof of a CSRF misconfiguration; the status code and counter matter more.

## 8. Second static server on port 8081

To create another origin, **do not** open the HTML file directly via `file://`. `file://` origins have special handling, some requests use `Origin: null`, and the results do not reflect a normal HTTP website. Serve the page through a separate HTTP server.

If Node.js is installed, you can use the built-in `node:http` module **with no extra packages**. In your lab folder, place side by side:

```text
browser-lab/
  lab-server.mjs
  cross.html
```

File `lab-server.mjs`:

```javascript
import http from "node:http";
import { readFile } from "node:fs/promises";

const html = await readFile(
  new URL("./cross.html", import.meta.url)
);

const server = http.createServer((request, response) => {
  if (request.method !== "GET" ||
      request.url !== "/cross.html") {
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
});

// Listen only on IPv4 loopback; do not expose on the LAN.
server.listen(8081, "127.0.0.1", () => {
  process.stdout.write("Lab static server: port 8081\n");
});
```

Run in the folder containing both files:

```bash
node lab-server.mjs
```

Open the page under both hostnames:

```text
http://localhost:8081/cross.html
http://127.0.0.1:8081/cross.html
```

If your environment prefers IPv6 `::1` for `localhost` and does not fall back to IPv4, `localhost:8081` may fail to connect to an IPv4-only `127.0.0.1` listener. Adjust your DNS/listener setup for the lab environment, or use a controlled local host mapping. **Do not** bind to all interfaces on a shared machine or corporate network without proper firewall and access controls.

This static HTTP server **only serves the test page**; it cannot process, read, or verify the API's CSRF tokens. All CORS/CSRF policy lives in Spring Security on port 8080.

## 9. Cross-origin page: `cross.html`

Create `cross.html` served from the Node server on port 8081. The page intentionally calls the API at `http://localhost:8080`; when the page itself is opened from port 8081, every `fetch` to port 8080 is **cross-origin**.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Browser Lab — Cross Origin</title>
</head>
<body>
  <h1>Cross-origin browser lab</h1>
  <p>Current origin: <code id="origin"></code></p>
  <p>Target API: <code>http://localhost:8080/lab</code></p>

  <button id="read">GET counter via CORS</button>
  <button id="bootstrap">GET token with credentials=include</button>
  <button id="valid">POST with token + cookie</button>
  <button id="invalid">POST missing CSRF header</button>
  <button id="omit">POST valid token but credentials=omit</button>

  <p>The plain form below does not use fetch and sends no token:</p>
  <form method="post"
        action="http://localhost:8080/lab/increment"
        target="_blank">
    <button type="submit">Submit cross-origin HTML form</button>
  </form>

  <pre id="result" aria-live="polite">Not run yet.</pre>

  <script>
    const API = "http://localhost:8080";
    let csrf = null;
    const output = document.querySelector("#result");
    const show = (text) => { output.textContent = text; };
    document.querySelector("#origin").textContent = location.origin;

    async function inspect(response) {
      const body = await response.text();
      show(`HTTP ${response.status}\n${body.slice(0, 500)}`);
    }

    async function bootstrap() {
      const response = await fetch(`${API}/lab/csrf`, {
        method: "GET",
        mode: "cors",
        credentials: "include",
        cache: "no-store"
      });

      if (!response.ok) {
        throw new Error(`GET /lab/csrf: ${response.status}`);
      }

      csrf = await response.json();
      show(`Token issued; header=${csrf.headerName}; `
         + `length=${csrf.token.length}`);
    }

    async function postIncrement(withHeader, credentials) {
      if (!csrf) await bootstrap();
      const headers = { "Content-Type": "application/json" };
      if (withHeader) {
        headers[csrf.headerName] = csrf.token;
      }

      return fetch(`${API}/lab/increment`, {
        method: "POST",
        mode: "cors",
        credentials,
        headers,
        body: "{}"
      });
    }

    function onClick(id, task) {
      document.querySelector(id).addEventListener("click", async () => {
        try { await task(); }
        catch (error) {
          show(`Browser or network rejected: ${String(error)}`);
        }
      });
    }

    onClick("#read", async () => {
      const response = await fetch(`${API}/lab/counter`, {
        mode: "cors",
        credentials: "include"
      });
      await inspect(response);
    });

    onClick("#bootstrap", bootstrap);

    onClick("#valid", async () => {
      await bootstrap();
      await inspect(await postIncrement(true, "include"));
    });

    onClick("#invalid", async () => {
      await bootstrap();
      await inspect(await postIncrement(false, "include"));
    });

    onClick("#omit", async () => {
      await bootstrap();
      await inspect(await postIncrement(true, "omit"));
    });
  </script>
</body>
</html>
```

All display elements use `textContent` rather than concatenating data into `innerHTML`, reducing the risk of a test page introducing XSS of its own. The token lives only in the `csrf` variable and request header; the UI **never prints the token**, session ID, or cookies.

### Running the three scenarios

**Scenario A — open `http://localhost:8081/cross.html`:**

1. Click "GET counter via CORS": the server allows reading JSON because the origin `localhost:8081` is permitted in the CORS configuration.
2. Click "GET token with credentials=include": the browser receives a masked token and a session cookie for the API if one does not already exist.
3. Click "POST with token + cookie": the browser sends a preflight (due to JSON content type/custom header), then the POST carrying the session cookie and CSRF header; the counter increments if the request is valid.
4. Click "POST missing CSRF header": preflight may still happen due to `Content-Type: application/json`, the POST is sent, and `CsrfFilter` rejects it; the counter does not increment.
5. Click "POST valid token but credentials=omit": the token header may be sent, but without the session cookie the backend cannot find the expected token; the POST usually receives `403`.

**Scenario B — open `http://127.0.0.1:8081/cross.html`:**

- `location.origin` is `http://127.0.0.1:8081`, which is **not** in `setAllowedOrigins(...)`.
- Cross-origin `fetch` is typically blocked by CORS from reading responses; operations requiring preflight may be blocked **before the actual POST**.
- The `localhost` API's session cookie and `SameSite` policy can also make behavior differ from Scenario A.
- DevTools may display requests/preflights and CORS errors; this does **not** mean the target controller was invoked.

**Scenario C — plain HTML form:**

- A `<form method="post">` **does not use the Fetch API** and does not require a CORS preflight for the browser to initiate navigation.
- The browser can send the request to a cross-origin API even though scripts on the source page cannot read the response under SOP.
- `CsrfFilter` must protect the POST; if the form does not submit a valid token, the counter must not increment.
- For a disallowed origin, the server-side CORS layer may reject the request even before CSRF. Check security logs to see **which layer** blocked it.

Use the form to prove that **"cannot read the response" does not mean "cannot send the request."** Never target real-world websites with cross-origin form tests.

## 10. Expected results matrix

The results below assume the backend and CORS match the example, the browser accepts the session cookie in the local same-site setup, and no external extension/policy interferes.

| Source page and action | Browser/Network | Expected API behavior |
| --- | --- | --- |
| `localhost:8080` GET counter | Same-origin, no CORS needed | `200`, value readable |
| `localhost:8080` POST missing token | Request sent, CSRF checked | `403`, counter unchanged |
| `localhost:8080` POST valid masked token | Request sent | `200`, counter increments |
| `localhost:8081` GET counter | Cross-origin, CORS allowed | `200`, JS reads JSON |
| `localhost:8081` GET `/lab/csrf`, credentials include | Cross-origin, matching ACAO + ACAC | Token issued; session cookie may be stored/sent |
| `localhost:8081` POST valid token, credentials include | Preflight allowed, actual POST sent | `200`, counter increments |
| `localhost:8081` POST missing token | Preflight allowed, POST sent | `403` from CSRF, counter unchanged |
| `localhost:8081` POST valid token, credentials omit | Session cookie not sent | Usually `403` because expected token is not in the same session |
| `127.0.0.1:8081` fetch GET counter | Origin not granted CORS | JS cannot read response; server may still receive GET |
| `127.0.0.1:8081` POST JSON + CSRF header | Preflight not granted CORS | Browser typically **does not send actual POST** |
| Cross-origin HTML form missing token | Can send POST without preflight | Server-side CSRF/CORS policy rejects, counter unchanged |

Do not treat every `403` status as the same exception. When there is no expected token in the session, `CsrfFilter` may throw `MissingCsrfTokenException`; when the repository has an expected token but the actual token is missing/wrong, it may throw `InvalidCsrfTokenException`. By contrast, a failed CORS preflight may **never reach `CsrfFilter` for POST validation**.

## 11. Reading a complete CORS preflight in DevTools

When `http://localhost:8081` sends a JSON POST with the `X-CSRF-TOKEN` header, the browser usually asks the API first whether that origin is allowed to use the corresponding method and headers.

Example **preflight** request:

```http
OPTIONS /lab/increment HTTP/1.1
Host: localhost:8080
Origin: http://localhost:8081
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

A successful response under the lab configuration may return:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: http://localhost:8081
Access-Control-Allow-Methods: GET,POST,OPTIONS
Access-Control-Allow-Headers: Content-Type,X-CSRF-TOKEN
Access-Control-Allow-Credentials: true
Vary: Origin
```

The browser inspects the returned headers before deciding whether to send the **actual POST**. The preflight response is not the business response of `/lab/increment`, and **it does not increment the counter**.

**Notes:**

- Standard CORS preflights **do not carry cookies/session credentials**; the server must handle preflight based on origin, method, and requested headers rather than requiring an authenticated user.
- The `Access-Control-Request-Headers` header lists **header names**, not the CSRF token value.
- Browsers can **cache preflight results** according to policy; not seeing `OPTIONS` on a second run does not mean CORS is off.
- `Content-Type: application/json` alone is usually enough to trigger a cross-origin preflight; a custom CSRF header can also trigger it.
- Valid CORS headers are also required on the **actual response**, not only the preflight. The browser checks permission to read the POST response.

If the request comes from `http://127.0.0.1:8081`, the lab configuration disallows that origin, so preflight is typically rejected. Do not immediately blame `InvalidCsrfTokenException`: **the POST may never have been sent**, so `CsrfFilter` never validated an actual POST token.

### CORS is not an absolute origin-authentication mechanism

Browsers enforce CORS for APIs called by web pages. A script or HTTP client outside a browser can set any `Origin` header or bypass browser checks altogether. CORS **does not prove who owns a request**, does not guarantee authentication or authorization, and does not replace CSRF tokens.

When `setAllowCredentials(true)`, **do not** configure `Access-Control-Allow-Origin: *` on credentialed responses. Allow only trusted, controlled origins—never reflect arbitrary `Origin` values supplied by the client.

## 12. Separating `credentials` from `SameSite` in testing

The `fetch.credentials` option and the `SameSite` cookie attribute control two different aspects:

| `fetch` setting | When calling `localhost:8080` from `localhost:8081` |
| --- | --- |
| `credentials: "omit"` | Does not send cookies/HTTP credentials; also does not accept/store `Set-Cookie` via fetch credentials handling |
| `credentials: "same-origin"` | Does not send cookies to the API because it is **cross-origin**, even though hostname and site match |
| `credentials: "include"` | Allows sending/receiving cross-origin cookies **if** cookie policy, browser, and CORS allow it |

`include` **does not force the browser** to send cookies blocked by `SameSite`, `Secure`, `Domain`, `Path`, third-party cookie policies, or cookie storage state. It only permits fetch to include credentials; cookie rules still apply.

In the lab, ports `8080` and `8081` on `localhost` are **same-site**, so `SameSite=Lax` cookies are not blocked solely because the port differs. However, JavaScript on port 8081 still needs CORS to **read responses**, because the two ports are different origins.

### Distinguishing three symptoms

**Symptom A — session cookie not sent:** the API cannot find a token in `HttpSession`. A POST carrying a masked token from an earlier session may get `403`. A request missing a cookie is not necessarily a CORS failure.

**Symptom B — CORS rejected:** the browser blocks reading the response or skips sending the actual POST due to preflight. The client may receive a `TypeError` with **no HTTP status readable from JavaScript**.

**Symptom C — wrong CSRF token:** CORS lets the browser send and read the response; Spring Security processes the POST, and `CsrfFilter` returns `403`. Here the backend rejected the request due to an expected/actual token mismatch.

A proper test log should record all three questions: **Was there a preflight? Was there an actual request? Were the session cookie and CSRF header on the actual request?**

## 13. Trying `mode: "no-cors"` does not bypass CORS

A commonly shared bad trick is changing:

```javascript
fetch("http://localhost:8080/lab/counter", { mode: "cors" });
```

to:

```javascript
fetch("http://localhost:8080/lab/counter", {
  mode: "no-cors"
}).then((response) => {
  // Usually an opaque response: real status/body cannot be read.
  console.log(response.type, response.status);
});
```

With cross-origin `no-cors`, the response is typically **opaque**: JavaScript cannot read the body or real status (often seeing `status === 0`), which does not mean the server returned `HTTP 0`. Furthermore, `no-cors` restricts which methods and headers can be sent; you **cannot** use it to attach custom CSRF headers arbitrarily and read JSON responses.

More importantly, some `no-cors` requests or simple HTML forms **can still reach the server**. Therefore, the server must protect state-changing operations itself using CSRF, authentication, authorization, and appropriate policies. Never assume that because script cannot read the response, CSRF risk is eliminated.

### Control test with an HTML form

In `cross.html`, the cross-origin form submits:

```html
<form method="post"
      action="http://localhost:8080/lab/increment"
      target="_blank">
  <button>Submit POST without token</button>
</form>
```

Form navigation does not use `fetch` and does not require script to read the response in order to send the request. When the source page is `localhost:8081`, the API may receive the POST (the session cookie can be attached because it is same-site), yet `CsrfFilter` must reject it for lacking an actual token. Check `/lab/counter` remains unchanged to verify **no side effect occurred**.

If the form is opened from `127.0.0.1:8081`, the cookie may be blocked by `SameSite` or scope; the server-side CORS filter may also reject the disallowed origin. Regardless of which layer blocks it, the takeaway remains that **the server cannot rely on CORS instead of CSRF**.

## 14. Scaling from cross-origin same-site to truly cross-site

A two-port lab is great for learning **CORS**, but it does not fully verify `SameSite` policy. When you need testing closer to production, configure three local hostnames with DNS/hosts-file entries and trusted HTTPS:

| Role | Illustrative URL | Relationship to API |
| --- | --- | --- |
| API | `https://api.example.test` | Target origin |
| Trusted frontend | `https://app.example.test` | Cross-origin, **same-site** with API |
| Simulated attacker-controlled page | `https://attacker.other.test` | Cross-origin, **cross-site** with API |

`.test` domains are reserved for testing purposes. You must configure name resolution and trusted HTTPS certificates inside the lab environment; **do not** point them at production systems or bypass TLS warnings just to run tests. Update CORS/API configuration and cookie scope to match the real hostnames.

### `SameSite` cookie test matrix

| Cookie attribute | Cross-site fetch/subresource | Cross-site top-level navigation |
| --- | --- | --- |
| `SameSite=Strict` | Cookie normally not sent | Cookie normally not sent |
| `SameSite=Lax` | Cookie normally not sent | May be sent on top-level navigation using safe methods like GET |
| `SameSite=None; Secure` | Cookie may be sent if other policies allow | Cookie may be sent if other policies allow |

The word "may" is intentional: browsers also enforce third-party cookie blocking, cookie partitioning, cookie scope, and browser-specific policies. Some browsers apply temporary exceptions for cookies **without an explicit `SameSite` attribute**; never rely on such exceptions in your design. Set `SameSite` explicitly when testing.

**You do not need and should not switch production session cookies to `SameSite=None` just to demonstrate CSRF.** Use dummy accounts/data and an isolated HTTPS environment; if you must test `SameSite=None; Secure`, make sure all security implications are properly controlled.

### Same-site can still carry CSRF risk

An untrusted subdomain can be **same-site** with the API even though it is cross-origin. `SameSite` cookies may still be sent in same-site interactions, so subdomain isolation, session handling, `Origin`/`Referer` checks where appropriate, and CSRF tokens still require evaluation. **CORS does not validate the origin of an HTML form POST**, and `SameSite` alone does not guarantee every forged request is eliminated.

## 15. Testing CSP, security headers, and pre-CORS blocking

Even when the API has correct CORS headers, a frontend page with a **Content Security Policy (CSP)** restricting `connect-src` can block JavaScript from calling the API.

For example, add a CSP header to the **test page's** response on port 8081:

```http
Content-Security-Policy: default-src 'self'; script-src 'unsafe-inline'; connect-src 'self'
```

With this header, the lab's inline script is allowed to run, but `fetch` to `http://localhost:8080` is blocked beforehand by `connect-src 'self'`. The console may report a CSP error **rather than a CORS error**.

To allow the lab endpoint:

```http
Content-Security-Policy: default-src 'self'; script-src 'unsafe-inline'; connect-src 'self' http://localhost:8080
```

`'unsafe-inline'` is used here only to **keep the demo code inline inside the HTML file** and isolate the `connect-src` test; this is **not** a recommended production CSP configuration. Real applications should use external scripts or appropriate nonces/hashes, restrict script sources, and avoid unsafe inline scripts.

### Why can security headers change test outcomes?

| Header/mechanism | Impact on the lab |
| --- | --- |
| CSP `connect-src` | Controls which APIs script may open `fetch` connections to |
| CSP `form-action` | Can restrict where HTML forms may submit, independent of CORS |
| `X-Frame-Options` / CSP `frame-ancestors` | Can block embedding API responses in an iframe; does not mean POST wasn't sent |
| `X-Content-Type-Options: nosniff` | Helps prevent certain MIME sniffing attacks; does not handle CSRF tokens |
| HSTS | Enforces upgrading HTTP to HTTPS for a host with an active policy; test in a proper HTTPS setup |
| Cookie `Secure` | Controls whether cookies are sent over HTTP vs. HTTPS |
| HTTP firewall | Can reject abnormal paths/headers before the controller, independent of CORS/CSRF errors |

The lab uses form `target="_blank"` instead of an iframe to avoid confusion with Spring Security's default `X-Frame-Options`. Avoid disabling security headers automatically just because a test failed to render a response inside an iframe.

### Mixed content and HTTPS

If the frontend is `https://app.example.test` and attempts `fetch("http://api.example.test/...")`, the browser may block mixed content before CORS/CSRF is ever evaluated. **Do not** work around this by disabling certificate checks or granting production mixed-content exceptions. Serve the API over HTTPS and configure CSP `connect-src` accurately.

## 16. Distinguishing CORS, CSRF, authentication, authorization, and firewall

| Outcome | Component likely responsible | Accurate diagnosis |
| --- | --- | --- |
| Console reports `blocked by CORS policy` | Browser/CORS filter | Inspect `Origin`, preflight, ACAO/ACAC, and actual request |
| Console reports `Refused to connect` due to CSP | Browser/CSP | Inspect `connect-src`; do not tweak CORS if CORS was never reached |
| `403` and POST reached `CsrfFilter` | CSRF | Inspect expected token, actual header/form parameter, and raw/masked resolver |
| `401`, login redirect, or `403` despite valid CSRF | Authentication/authorization | Inspect user state, `SecurityFilterChain`, and authorities |
| `400` or very early rejection | HTTP firewall/container/validation | Inspect normalized URL, headers/path, and filter logs |
| No network request sent to API | CSP, mixed content, DNS, TLS, or script error | Inspect Console/Network and caller code |
| POST sent, response opaque/unreadable | SOP/CORS/no-cors mode | Do not infer from an unreadable body that the server did not process it |

Keep one debugging rule in mind: **first verify whether an actual HTTP request was sent, then find which filter handled it**. Backend logs with no actual POST at all mean something very different from logs showing a POST rejected with `403` by `CsrfFilter`.

## 17. Browser-level automation with Playwright

Java unit tests or MockMvc can verify `CsrfFilter`, but they **do not fully simulate** the Same-Origin Policy, preflight, cookie policy, or JavaScript being denied response access. To verify actual browser rules, you can use **Playwright** with Chromium/Firefox/WebKit in a controlled test environment.

Assumptions:

- The Spring Boot backend is running at `http://localhost:8080`.
- The Node static server is running at `http://localhost:8081`.
- Both `same.html` and `cross.html` contain the exact IDs/buttons from this lesson.
- The test machine has Node.js, Playwright, and browser binaries installed.
- Tests run in isolation; no other task is incrementing the counter concurrently.

Example setup commands in a **separate test project**, not a build requirement of the content module:

```bash
npm install --save-dev @playwright/test
npx playwright install chromium
```

Create an illustrative test file `tests/browser-lab.spec.ts`:

```typescript
import { test, expect } from "@playwright/test";

test("same-origin: POST without token is blocked, valid token increments counter",
  async ({ page }) => {
    await page.goto("http://localhost:8080/same.html");

    const counter = () => page.evaluate(async () => {
      const response = await fetch("/lab/counter", {
        cache: "no-store"
      });
      if (!response.ok) throw new Error("GET counter failed");
      const body = await response.json();
      return Number(body.value);
    });

    const before = await counter();

    await page.locator("#without").click();
    await expect(page.locator("#result"))
      .toContainText("HTTP 403");
    expect(await counter()).toBe(before);

    await page.locator("#with").click();
    await expect(page.locator("#result"))
      .toContainText("HTTP 200");
    expect(await counter()).toBe(before + 1);
  }
);

test("cross-origin allowed by CORS: POST succeeds with token + cookie",
  async ({ page }) => {
    await page.goto("http://localhost:8081/cross.html");

    await page.locator("#valid").click();
    await expect(page.locator("#result"))
      .toContainText("HTTP 200");

    await page.locator("#invalid").click();
    await expect(page.locator("#result"))
      .toContainText("HTTP 403");
  }
);

test("cross-origin without session cookie: old token alone is not enough",
  async ({ page }) => {
    await page.goto("http://localhost:8081/cross.html");

    await page.locator("#omit").click();
    await expect(page.locator("#result"))
      .toContainText("HTTP 403");
  }
);

test("origin 127.0.0.1 is not allowed by CORS to read response",
  async ({ page }) => {
    await page.goto("http://127.0.0.1:8081/cross.html");

    await page.locator("#read").click();
    await expect(page.locator("#result"))
      .toContainText("Browser or network rejected");
  }
);
```

Run the browser tests:

```bash
npx playwright test tests/browser-lab.spec.ts --project=chromium
```

For this command, the Playwright configuration must define a `project` named `chromium`; if you have not configured `playwright.config.ts`, omit `--project=chromium` or declare that project. Both lab servers must **already be running** before executing.

### Why assert the counter, not just the HTTP status?

A request can return `403` while business logic was accidentally invoked before the check or due to misordered middleware. A negative test proves its value by demonstrating **no state change**. That is why the first test reads the counter **before and after a POST missing CSRF**, then verifies that a valid POST increments it by exactly one.

In a real application, replace `AtomicInteger` with test data isolated per request/user/test ID. Avoid a shared global counter when running tests **in parallel** and asserting exact deltas; execution order and concurrent tasks can alter the count.

### Why not always assert that `OPTIONS` occurred?

Browsers can cache preflight results, or an earlier test may have populated the CORS preflight cache. Asserting "every POST must immediately be preceded by an OPTIONS request" is therefore flaky. When you need to verify preflight, use a **fresh browser context**, disable/control caching appropriately, observe actual methods in Network, and draw conclusions only under that browser's exact conditions.

### Cross-browser testing

Once stable on Chromium, you can also run on Firefox and WebKit if supported. Browsers may differ in cookie policies, third-party cookies, HSTS, preflight caching, and Console wording, so focus on **core security outcomes**:

- Unsafe requests missing a CSRF token **do not modify state**.
- CORS permits only designated origins and handles credentials according to policy.
- Valid tokens paired with the matching session are accepted.
- The browser cannot read disallowed cross-origin responses.

Do not write tests against exact browser-specific Console error strings when clearer properties and side effects can be asserted instead.

## 18. Logging HTTP requests/responses without leaking secrets

In browser tests, you may want metadata logs to verify whether a request was dispatched. However, **do not** log full headers because they can contain `Cookie`, `Authorization`, or `X-CSRF-TOKEN`.

Playwright example logging **only the method and path** of requests to the lab:

```typescript
page.on("request", (request) => {
  const url = new URL(request.url());
  if (url.hostname === "localhost" && url.port === "8080") {
    console.log(`[LAB] ${request.method()} ${url.pathname}`);
  }
});
```

This snippet runs inside a Playwright test that has a `page` instance. It logs only route and method—never query strings or header tokens. For production APIs, even paths containing sensitive IDs should be normalized before logging.

On a manual DevTools page, you can inspect the origin via JavaScript without reading cookies:

```javascript
console.log({
  origin: location.origin,
  protocol: location.protocol,
  hostname: location.hostname,
  port: location.port
});
```

**You cannot craft arbitrary cross-origin request headers from free-form scripts**: browsers forbid scripts from setting headers such as `Origin`, `Cookie`, and `Sec-Fetch-*` to prevent spoofing browser context. Use the Network panel or proper API test instrumentation instead of trying to manually override restricted headers in `fetch`.

### Test report template

| Field to record | Example |
| --- | --- |
| Test case | `CORS-ALLOW-POST-01` |
| Browser and version | Chromium per actual test runner version |
| Source page | `http://localhost:8081/cross.html` |
| Target API | `http://localhost:8080/lab/increment` |
| Origin/site relation | Cross-origin, same-site |
| Method/headers | POST, `Content-Type`, with `X-CSRF-TOKEN` |
| Credentials mode | `include` |
| Preflight present? | Yes/no/cached, per Network |
| Actual POST present? | Yes/no, per Network/server log |
| Result visible to JS | HTTP status or fetch error |
| Cookie/session | Present or absent (**never record value**) |
| Side effect | Counter incremented / unchanged |
| Diagnosis | CORS / CSRF / cookie / CSP / other |

A test report saying only "got 403" is incomplete. You must know **which request**, **from which origin**, **whether it reached the backend**, and **whether state changed**.

## 19. Avoiding sources of interference when repeating the lab

Browser tests easily become flaky if accumulated state is ignored:

| Source of interference | How to isolate |
| --- | --- |
| Leftover session cookie from previous run | Use a fresh browser context or clear **only the lab cookie** |
| Preflight cache | Test with a fresh context; do not assume OPTIONS appears every run |
| Stale service worker | Check Application → Service Workers; disable/unregister **the lab's** service worker if needed |
| HTTP cache / cached HTML | Enable Disable cache while DevTools is open; use `cache: "no-store"` for bootstrap |
| Extensions/enterprise policy | Compare in a clean test browser profile, not a work profile holding secrets |
| Node server bound to IPv4, browser uses IPv6 | Verify whether `localhost` connects to the listener |
| API/proxy changing hostname or port | Record exact page origin and API URL for every run |
| Browser blocking third-party cookies | Record the active policy; do not disable protections on a real profile |
| Multiple tests sharing the counter | Run tests sequentially/isolated or give each test its own counter |
| Unstable TLS/HSTS | Use controlled hostnames, certificates, and HTTPS test environments |

### Why not use `curl` to prove browsers accept CORS?

`curl` can send an `Origin` header to inspect the backend response:

```bash
curl -i -H "Origin: http://localhost:8081" \
  http://localhost:8080/lab/counter
```

That command is useful for checking **CORS headers emitted by the server**, but `curl` does not enforce the browser Same-Origin Policy, does not execute CSP, and does not reproduce cookie/preflight behavior. Therefore:

- **Unit/MockMvc** tests filter and controller logic.
- **HTTP clients** test raw server requests/responses.
- **Browser/Playwright** tests verify actual browser policy enforcement.

Never substitute a single layer for all three test layers.

## 20. Applying the same tests to Spring Security WebFlux

Browsers do not care whether the backend is Servlet or Reactive: origin, site, cookies, CORS, CSP, and SOP remain **browser policies**. Therefore, the same `same.html`/`cross.html` pages and test matrix can be reused when moving the API to WebFlux.

However, the server side must switch to the matching stack APIs:

| Servlet | Reactive WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `CsrfFilter` | `CsrfWebFilter` |
| `CsrfTokenRepository` | `ServerCsrfTokenRepository` |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| `CookieCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| `CsrfTokenRequestHandler` | `ServerCsrfTokenRequestHandler` |
| Servlet CORS integration | WebFlux CORS integration via `ServerWebExchange` |

Do not mix `HttpServletRequest`/`HttpSecurity` with `ServerWebExchange`/`ServerHttpSecurity`. A WebFlux token-issuing endpoint may need `Mono<CsrfToken>` and ensure **subscribing/resolving when needed**, rather than copying `@RequestAttribute("_csrf")` directly from a Servlet controller.

**Key testing reminder:** even though the backend changes, the browser tests must answer the exact same questions: was the actual POST sent, were cookies/session sent, was the CSRF token resolved correctly, and did state change after a rejected request?

## 21. Hands-on exercises with expected answers

### Exercise A — Prove different origins due solely to port

Open `http://localhost:8080/same.html`, then `http://localhost:8081/cross.html`. Print `location.origin` in Console and compare `hostname`, `protocol`, and `port`. Verify the target API is always `http://localhost:8080`.

**Expected:** the two pages are different origins despite sharing hostname and scheme; the cross-origin page needs CORS to read responses, yet cookies can still be same-site.

### Exercise B — Distinguish a missing token from blocked CORS

On `localhost:8081`, click "POST missing CSRF header" after bootstrapping. On `127.0.0.1:8081`, click "POST with token + cookie".

**Expected:** the first case can send an actual POST that receives `403` from CSRF; the second case can fail at preflight/CORS before any POST is sent. Confirm using the actual methods and requests in Network, not just the text `403`.

### Exercise C — Prove CORS does not stop HTML forms from sending POSTs

From `localhost:8081`, submit the cross-origin HTML form missing a CSRF token to `/lab/increment`, then read the counter on the API.

**Expected:** the browser can send the cross-origin form request without a CORS preflight like JSON fetch requires. Spring Security rejects the tokenless request, and the counter stays unchanged. If the controller modified state, re-check configuration and filter ordering.

### Exercise D — Switch across all three `credentials` modes

On the same-site cross-origin page, try `omit`, `same-origin`, and `include` across GET bootstrap and POST token calls.

**Expected:** only `include` allows sending/receiving the session cookie across **two different origins**, assuming cookie policy permits it. CORS must still allow the origin with credentials. Record whether the `Cookie` request header is present; never record the cookie value.

### Exercise E — CSP blocking before CORS

Add a CSP response header on port 8081 with `connect-src 'self'`, then allow the target API in `connect-src`. Keep backend CORS unchanged.

**Expected:** when CSP blocks it, DevTools reports a CSP error and no actual request may reach the API; once CSP allows it, CORS/CSRF again govern sending and reading.

### Exercise F — Cross-site cookie policies

In an HTTPS environment with distinct test domains, compare `SameSite=Strict`, `Lax`, and `None; Secure` across top-level navigation, HTML form POST, and cross-site `fetch`.

**Expected:** cookie attributes control whether the browser sends credentials in cross-site contexts; CORS does not override `SameSite` cookie blocking. Third-party cookie policies can make real-world behavior even stricter.

### Exercise G — Failure after login/logout

Add an authentication flow to the test backend, then execute: bootstrap CSRF → login succeeds → retry old token → bootstrap new token → new POST.

**Expected:** `CsrfAuthenticationStrategy` or the equivalent mechanism in the authentication path may invalidate pre-login tokens; a new token must be issued according to the updated lifecycle. This is an extension exercise, not built into the basic `permitAll()` counter lab.

### Exercise H — Do not confuse CSRF with authorization

Add a separate endpoint restricted to `ROLE_ADMIN`. Send a request with a valid CSRF token using a regular user account.

**Expected:** the request can pass CSRF yet still be rejected at authorization. Issuing a new token cannot fix missing permissions. Avoid returning the same application error code for every `403` response.

## 22. Checklist before diagnosing a browser security issue

| Item | Verification criterion |
| --- | --- |
| Test source | Source page URL and target URL clearly recorded; no accidental `file://` |
| Origin | Scheme, host, and port compared |
| Site | Same-site vs. cross-site and cookie policy distinguished |
| HTTP/HTTPS | Localhost HTTP results not used to infer all HTTPS/HSTS behavior |
| CORS | Allowed origin explicitly allow-listed; preflight and actual response correct |
| Credentials | `fetch.credentials` aligned with cookie scope/`SameSite` |
| CSRF | Unsafe requests without a valid actual token must be rejected |
| Raw/masked token | Client sends the representation expected by the server request handler |
| Session | Token-issuing GET and POST share the proper session/cookie |
| CSP | `connect-src` and `form-action` are not unintentionally blocking the test |
| Browser Network | Preflight, actual request, and JS readability verified |
| Server-side effects | Rejected requests **do not** mutate the counter or real data |
| Security headers | Security defenses not disabled just to make one test pass |
| Tooling | DevTools/Playwright used for browser behavior; not diagnosed via curl alone |
| Logs/telemetry | No CSRF tokens, cookies, session IDs, or credentials stored |
| Repeatability | Clean environment, controlled cookies/cache, and non-conflicting test state |
| WebFlux extension | Reactive APIs used properly while keeping the same browser test goals |

## 23. Self-check questions

1. Why do two URLs sharing `localhost` on different ports belong to different origins?
2. How can a pair of URLs be cross-origin yet still same-site?
3. What is the difference between a `fetch` from a CORS-allowed origin and a cross-origin HTML form?
4. Does `TypeError: Failed to fetch` prove the server never received the request? What else must you inspect?
5. Why does `credentials: "include"` not guarantee every cookie is sent?
6. In the lab, why does `POST /lab/increment` still require a CSRF token despite `permitAll()`?
7. How does `XorCsrfTokenRequestAttributeHandler` affect which token the frontend sends? Why shouldn't you read the raw token from the session?
8. Why can a cross-origin POST with a custom header require a preflight?
9. If a CORS preflight fails, did the actual POST necessarily reach `CsrfFilter`?
10. Is `Access-Control-Allow-Origin: *` valid for cross-origin responses using credentials?
11. Why is `mode: "no-cors"` not a workaround for reading a CORS-blocked JSON API?
12. How can a browser send a POST from another origin yet be unable to read the response?
13. What difference does setting `SameSite=Lax` make between same-site cross-origin and cross-site?
14. Why shouldn't `127.0.0.1`/`localhost` over HTTP serve as final proof for `SameSite=None; Secure` in production?
15. At what step can CSP `connect-src` produce an error that looks like CORS?
16. How should frontend handling differ between a `403` from `CsrfFilter` and a `403` from authorization?
17. Why is checking that the counter did not change more important than only asserting status `403`?
18. Why can a Playwright test relying on exact Console error messages be unstable across browsers?
19. If migrating the Servlet backend to WebFlux, which parts of the lab stay the same and which Spring Security APIs must change?
20. What details should a test report capture without exposing real tokens or cookies?

**Remember:** **Same-origin vs. cross-origin is determined by scheme, hostname, and port; same-site is a separate concept governing cookies.** Test with one same-origin page, one CORS-allowed cross-origin page, and one disallowed cross-origin page. Trace **preflight → actual request → cookie/CSRF header → HTTP response → JavaScript readability → server state change**. Only by separating these layers can you accurately diagnose conflicts across CSRF, CORS, CSP, HSTS, sessions, and security headers in Spring Security.
