# Testing CORS Response Read Blocking Together with Request Sending Behavior

When a page calls an API on a **different origin**, two questions that seem similar are actually completely different: **"Does the browser send the request to the server?"** and **"Is the page's JavaScript allowed to read the response?"**. A simple cross-origin request can reach Spring Boot, run the controller, and return `200`, yet `fetch()` still fails with a `TypeError` because the response lacks matching CORS headers. Conversely, a request using custom headers can fail right at the **CORS preflight**, preventing the browser from **sending the actual POST**. That distinction must be verified through DevTools, server traces, and data state rather than guessed from Console messages.

This lesson belongs to the **Browser Testing** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The module focuses on applying HTTP and browser defense layers in Spring Security—CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection—for both Servlet and Reactive stacks, alongside testing web attack scenarios and diagnosing deployment conflicts. The hands-on lab uses **Spring Security Servlet 6.x** with test pages on two origins; the browser-level mindset and criteria apply equally to WebFlux.

**After this lesson, you will be able to:** separate browser request transmission from script response reading; explain CORS simple requests, preflight, and response filtering; build a lab where a GET actually reaches the controller even though script is blocked from reading it; prove that a JSON POST whose preflight fails never sends the actual POST; compare CORS-enabled routes with unconfigured routes; test CSRF/cookies/sessions independently of CORS; and write DevTools, MockMvc, and Playwright checks with positive and negative controls.

## 1. A browser-hidden response does not mean the request never happened

Suppose a page runs at:

```text
http://localhost:8081/cross.html
```

and calls:

```javascript
const response = await fetch("http://localhost:8080/lab/no-cors/ping");
```

The two URLs differ by **port**, so they are **cross-origin**. If the backend handles the GET and returns `200` **without `Access-Control-Allow-Origin`**, normal JavaScript **does not receive a readable `Response` object**; the `fetch()` Promise rejects with a `TypeError`. Yet the backend **may already have received the GET and returned a response**.

Three easily confused observations:

| Where you look | What you may see | What you must NOT infer |
| --- | --- | --- |
| Server logs/diagnostics | Controller processed the GET | JavaScript could read the response |
| DevTools → Network | Actual GET, often showing HTTP status and headers | Source page had permission to read body/status via `fetch()` |
| JavaScript `catch` | `TypeError` or "Failed to fetch" | The request never reached the server |

If a request mutates state—such as a cross-site form POST—the fact that script **cannot read the outcome** does not undo the side effect. **CORS is not CSRF protection.** Applications using browser cookies for authentication must still protect unsafe methods with CSRF tokens, authorization, and appropriate controls.

### Two independent questions

1. **Send decision:** Does the browser dispatch the **actual request**? Does a failed `OPTIONS` preflight block it? Do CSP, mixed content, DNS, TLS, or cookie policies intervene?
2. **Read decision:** Once the actual request is sent and a response returns, does the browser let **JavaScript on the source origin** read its status, headers, and body? Are the CORS response headers valid?

A third question also applies: **Does the server permit the business operation?** `CsrfFilter` or authorization can reject an actual POST even when CORS lets the browser read the response. Never collapse these three decisions into one.

## 2. Same-origin, cross-origin, and same-site are not the same

**Origin** is defined by **scheme + hostname + port**; differing in any single component makes two URLs cross-origin.

| Source page | Target API | Origin relationship | Typical site relationship |
| --- | --- | --- | --- |
| `http://localhost:8080` | `http://localhost:8080` | Same-origin | Same-site |
| `http://localhost:8081` | `http://localhost:8080` | **Cross-origin** due to port | **Same-site** due to same scheme and hostname |
| `http://127.0.0.1:8081` | `http://localhost:8080` | Cross-origin due to hostname/port | Typically treated as **cross-site** |
| `https://app.example.test` | `https://api.example.test` | Cross-origin due to hostname | Typically same-site |
| `https://app.example.test` | `http://api.example.test` | Cross-origin due to scheme/hostname | Different schemeful site |

Site is typically determined by scheme and registrable domain; for special hosts like `localhost` or IP addresses, browsers apply specific rules. **CORS evaluates origin**, whereas cookie `SameSite` primarily evaluates **site**. Thus two `localhost` ports need CORS for JavaScript to read responses yet can still transmit `SameSite=Lax` cookies when `fetch` uses the right credentials mode.

Cookies are also **not partitioned by port**. Hosting an untrusted service on the same hostname and a different port does not provide a reliable cookie isolation boundary. This lab uses dummy data only and both servers are controlled by the learner.

## 3. CORS is a browser read-control policy, not authentication

**Cross-Origin Resource Sharing (CORS)** is an HTTP header mechanism allowing servers to declare which origins, methods, headers, and credential modes browsers may allow when code on another origin calls them.

Example response for an allowed origin:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: http://localhost:8081
Access-Control-Allow-Credentials: true
Content-Type: application/json

{"message":"allowed"}
```

If the frontend uses `credentials: "include"`, the browser requires a **specific, matching `Access-Control-Allow-Origin`** and `Access-Control-Allow-Credentials: true` before letting script read the response. `Access-Control-Allow-Origin: *` **is invalid for credentialed CORS responses**.

Keep these distinctions clear:

- **CORS does not authenticate users.** Allowing an origin to read a response does not grant that user permission to update data.
- **CORS does not replace CSRF tokens.** HTML forms and certain simple requests can still be sent cross-origin without preflight.
- **CORS is not a firewall for all clients.** `curl`, server-to-server clients, and non-browser scripts do not enforce SOP/CORS like a browser.
- **A CORS response does not expose every header.** Cross-origin JavaScript sees only safelisted response headers plus explicitly exposed headers; `Set-Cookie` is forbidden from Fetch API exposure.
- **A server-side CORS filter can reject requests early.** A CORS policy disallowing an origin can return `403` before the controller; the request reached the server, yet **business logic never ran**.

In the lab, we intentionally create **two route zones** to observe both the case where the backend finishes processing while the browser hides the response, and the case where a CORS policy rejects the request.

## 4. Simple requests vs. preflight: when does the actual request reach the server?

Under the Fetch/CORS model, certain requests using safelisted methods/headers can be sent **directly** without a CORS preflight—for example, a plain `GET`, or a `POST` with a `URLSearchParams` body and matching content type. "Simple request" is a convenient shorthand; exact rules depend on **CORS-safelisted methods, request headers, and content types**.

Examples:

| JavaScript / browser action | Usually triggers preflight? | What to observe |
| --- | --- | --- |
| `fetch(url)` GET with no custom headers | **No** | GET may run; script may be blocked from reading response |
| `fetch(url,{method:"POST",body:new URLSearchParams(...)})` | Usually **no** | Actual POST may run even if response is unreadable |
| `fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:"{}"})` | Usually **yes** | If OPTIONS is not allowed by CORS, **POST is not sent** |
| `fetch(url,{method:"POST",headers:{"X-CSRF-TOKEN":"..."}})` | Usually **yes** | Preflight asks the header name, not the token value |
| HTML `<form method="post" action="...">` navigation | **No standard CORS preflight** for plain forms | Browser may send POST; SOP restricts source page from reading response |
| `fetch(url,{mode:"no-cors"})` | Separate restricted mode | Opaque response; true status/body cannot be read |

```mermaid
flowchart TD
    A["Page on origin A initiates request to origin B"] --> B{"Does browser require CORS preflight?"}
    B -- "No" --> C["Send actual GET/POST"]
    B -- "Yes" --> P["Send OPTIONS with Origin and Access-Control-Request-*"]
    P --> Q{"Preflight response allows it?"}
    Q -- "No" --> X["Browser does not send actual request"]
    Q -- "Yes" --> C
    C --> S["Spring Security: CORS / CSRF / auth / controller"]
    S --> R["Response reaches browser"]
    R --> T{"Does CORS allow page A to read response?"}
    T -- "Yes" --> U["fetch resolves with readable Response"]
    T -- "No" --> V["fetch rejects TypeError / response hidden"]
```

**A warning about the diagram:** right at step `S`, the server may reject the request due to CORS policy, CSRF, authorization, or the firewall; the HTTP status may be `403`. That is a **server response**. By contrast, step `V` is the browser withholding response access from JavaScript; it does not invent a new HTTP status like `0` or `403`. When `fetch()` rejects, JavaScript **cannot read `response.status`** for that request.

### Standard preflights carry no cookies

Browsers send CORS preflights without the actual request's credentials. `Access-Control-Request-Method` and `Access-Control-Request-Headers` announce which method and **header names** the browser intends to send; they never carry the live CSRF token. Therefore, never require an authenticated session or CSRF token on `OPTIONS` preflights. In Spring Security, ordering CORS integration ahead of cookie/authentication filters is essential.

## 5. Lab goals: three distinct conclusions

We run two local servers:

| Component | URL | Purpose |
| --- | --- | --- |
| Spring Boot Servlet | `http://localhost:8080` | API and same-origin inspector page |
| Same-origin page | `http://localhost:8080/same.html` | Reads backend telemetry without CORS blocking |
| Cross-origin static server | `http://localhost:8081/cross.html` | Triggers allowed and blocked cross-origin requests |
| Alternate-hostname static server | `http://127.0.0.1:8081/cross.html` | Tests an origin **not on the allow-list** |

The backend exposes two route groups:

| Route | CORS policy | Test objective |
| --- | --- | --- |
| `/lab/no-cors/ping` | **No CORS config** for this path | Cross-origin GET **reaches controller** yet JS cannot read it |
| `/lab/no-cors/change` | **No CORS config** for this path | Simple POST reaches security chain then gets rejected by CSRF; JSON preflight is rejected |
| `/lab/allowed/ping` | Allows only `http://localhost:8081` | Script from allowed origin **can read** response |
| `/lab/allowed/csrf` | Allows only allowed origin | Bootstraps session-backed CSRF token and tests cookies |
| `/lab/allowed/change` | Allows only allowed origin | Passing CORS preflight is **not enough**; CSRF token must still be valid |
| `/lab/inspect` | No CORS granted to port 8081 | **Same-origin** page reads counters to prove which requests reached the controller |

```mermaid
flowchart TD
    L["cross.html: localhost:8081"] --> N["GET /lab/no-cors/ping"]
    N --> NB["Server receives GET, increments telemetry"]
    NB --> NC["Response lacks ACAO -> JS cannot read"]
    L --> A["GET /lab/allowed/ping"]
    A --> AB["CORS allows origin -> JS reads 200 JSON"]
    L --> P["POST JSON /lab/no-cors/change"]
    P --> PB["OPTIONS lacks CORS config -> browser skips POST"]
    L --> T["POST valid token /lab/allowed/change"]
    T --> TB["Valid OPTIONS -> POST -> CsrfFilter -> controller"]
    NB --> I["same.html reads /lab/inspect: GET arrived"]
```

**Safety commitment:** all examples use loopback addresses and dummy counters only, never capture external cookies, never use real credentials, never disable CSRF to fabricate passing tests, and never expose ports publicly. The GET arrival counter in this lab is **telemetry**, not a pattern for mutating business state via GET.

## 6. Tools and observation criteria

Examples use Java 17+, Spring Boot 3.x / Spring Security Servlet 6.x with `spring-boot-starter-web` and `spring-boot-starter-security`. Java tests require `spring-boot-starter-test` and `spring-security-test`; browser tests use Node.js/Playwright in a **separate lab project**. No accounts, database, or cloud services are required.

In browser DevTools:

1. Open **Network**, enable **Preserve log**, and enable **Disable cache** when needed.
2. Select **All** so `OPTIONS`, `GET`, `POST`, redirects, and navigations all appear—not just Fetch/XHR.
3. Record **URL, method, Origin, status, Access-Control-Allow-Origin, Access-Control-Allow-Credentials**.
4. Clearly separate **OPTIONS preflight** from **actual request**.
5. Check **Console** and the UI's `fetch()` outcome: did the Promise resolve or reject? If it rejected, script **could not read status/body**.
6. Inspect `Cookie` on the **actual POST**, never using OPTIONS cookies as proof; inspect `Set-Cookie` in responses/Storage, never via JS.
7. Open the same-origin page and read `/lab/inspect` to compare counters before and after.

A passing investigation must answer all five questions: **Was there an OPTIONS? Was there an actual request? Did the controller run? Could JavaScript read the response? Did data/counters change?**

## 7. Spring Security Servlet configuration: routes with and without CORS config

Create `LabSecurityConfiguration.java` in the Spring Boot 3.x application:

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
public class LabSecurityConfiguration {

    @Bean
    SecurityFilterChain labSecurity(
            HttpSecurity http,
            CorsConfigurationSource labCorsConfigurationSource)
            throws Exception {

        http
            .cors(cors -> cors.configurationSource(
                labCorsConfigurationSource))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/same.html", "/lab/**").permitAll()
                .anyRequest().denyAll())
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    new HttpSessionCsrfTokenRepository())
                .csrfTokenRequestHandler(
                    new XorCsrfTokenRequestAttributeHandler()));

        return http.build();
    }

    @Bean
    CorsConfigurationSource labCorsConfigurationSource() {
        CorsConfiguration allowed = new CorsConfiguration();
        allowed.setAllowedOrigins(
            List.of("http://localhost:8081"));
        allowed.setAllowedMethods(
            List.of("GET", "POST", "OPTIONS"));
        allowed.setAllowedHeaders(
            List.of("Content-Type", "X-CSRF-TOKEN"));
        allowed.setExposedHeaders(
            List.of("X-Lab-Visible"));
        allowed.setAllowCredentials(true);
        allowed.setMaxAge(300L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();

        // CORS policy applies ONLY to this path space.
        source.registerCorsConfiguration(
            "/lab/allowed/**", allowed);

        // Intentionally register NO CORS config for /lab/no-cors/**.
        return source;
    }
}
```

`application.properties` for the lab:

```properties
server.port=8080
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.same-site=lax
```

**Configuration breakdown:**

1. `permitAll()` removes authentication/authorization from the lab **without disabling CSRF**. `POST /lab/allowed/change` and `/lab/no-cors/change` still require a CSRF token.
2. `.cors(...)` integrates CORS into Spring Security **before authentication/CSRF steps**, allowing preflights to be handled properly.
3. Under `/lab/allowed/**`, only `Origin: http://localhost:8081` is permitted; `X-CSRF-TOKEN` and JSON content type are also allowed on preflight.
4. Under `/lab/no-cors/**`, `CorsConfigurationSource` returns **`null`**. In standard `DefaultCorsProcessor`, an **actual simple CORS request** with no matching policy is allowed past the CORS filter while the response **carries no ACAO**; a **preflight** with no matching policy is rejected.
5. Under `/lab/allowed/**` with `Origin: http://127.0.0.1:8081`, a CORS config **exists** yet the origin is **disallowed**, so the server can reject the request right at the CORS filter. Never assume the controller ran.
6. `HttpSessionCsrfTokenRepository` stores the expected raw token in the session; `XorCsrfTokenRequestAttributeHandler` exposes a masked token for clients to send via header or form.

Item 4 is an **intentional lab choice** to separate *backend processed the GET yet browser blocked reading* from *preflight prevented sending*. Leaving production endpoints carrying sensitive data without explicit CORS policies is not recommended. In real applications, define explicit CORS rules per API alongside strict CSRF/authorization and supporting defenses.

### Avoid letting `@CrossOrigin` alter lab behavior accidentally

The sample controllers below **do not** use `@CrossOrigin`. Additional MVC CORS mappings, proxies, or custom filters could cause `/lab/no-cors/**` to emit ACAO or fail via another path, skewing the lab. Keep the lab setup minimal using only `CorsConfigurationSource`.

### Library version nuances to keep in mind

This example targets Spring Security Servlet 6.x with standard Spring Framework CORS integration. If you change versions or introduce a gateway, **test the actual behavior**: whether no-policy requests pass through, what status preflights return, and which headers the browser receives. Never rely on a single status code like `403` to infer that CORS blocked the controller.

## 8. Controller: separating "GET arrived" telemetry from POST mutations

Create `BrowserCorsLabController.java`:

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
public class BrowserCorsLabController {

    // OBSERVATION COUNTER for requests reaching controller, not business state.
    private final AtomicInteger noCorsGetSeen = new AtomicInteger();

    private final RequestArrivalProbeFilter arrivalProbe;

    public BrowserCorsLabController(RequestArrivalProbeFilter arrivalProbe) {
        this.arrivalProbe = arrivalProbe;
    }

    // Two dummy business counters, updated only by POST.
    private final AtomicInteger allowedChanges = new AtomicInteger();
    private final AtomicInteger noCorsChanges = new AtomicInteger();

    @GetMapping("/no-cors/ping")
    ResponseEntity<Map<String, Object>> noCorsPing() {
        int seen = noCorsGetSeen.incrementAndGet();
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "message", "server-handled-get",
                "observedRequests", seen));
    }

    @GetMapping("/allowed/ping")
    ResponseEntity<Map<String, String>> allowedPing() {
        return ResponseEntity.ok()
            .header("X-Lab-Visible", "exposed")
            .header("X-Lab-Hidden", "not-exposed")
            .cacheControl(CacheControl.noStore())
            .body(Map.of("message", "cors-readable"));
    }

    @GetMapping("/allowed/csrf")
    ResponseEntity<CsrfPayload> csrf(
            @RequestAttribute("_csrf") CsrfToken csrfToken) {
        // getToken() materializes deferred token and may create a session.
        CsrfPayload payload = new CsrfPayload(
            csrfToken.getHeaderName(),
            csrfToken.getParameterName(),
            csrfToken.getToken());
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(payload);
    }

    @PostMapping("/allowed/change")
    Map<String, Integer> allowedChange() {
        return Map.of(
            "allowedChanges", allowedChanges.incrementAndGet());
    }

    @PostMapping("/no-cors/change")
    Map<String, Integer> noCorsChange() {
        return Map.of(
            "noCorsChanges", noCorsChanges.incrementAndGet());
    }

    @GetMapping("/inspect")
    ResponseEntity<Map<String, Integer>> inspect() {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "noCorsGetSeen", noCorsGetSeen.get(),
                "noCorsPostArrivals", arrivalProbe.noCorsPostArrivals(),
                "noCorsPreflightArrivals", arrivalProbe.noCorsPreflightArrivals(),
                "allowedChanges", allowedChanges.get(),
                "noCorsChanges", noCorsChanges.get()));
    }

    record CsrfPayload(
        String headerName,
        String parameterName,
        String token) {}
}
```

**An intentional detail:** `GET /lab/no-cors/ping` increments `noCorsGetSeen`—**purely test telemetry**, akin to counting hits in server logs. It modifies no email, balance, or user data and is not a recommendation to mutate business state over GET. By reading `/lab/inspect` from the **same-origin** page, we prove the GET **reached the controller** even though the cross-origin browser prevented JavaScript from reading its JSON response.

`POST /lab/no-cors/change` keeps CSRF active. A simple cross-origin POST **missing a token** reaches the filter, where `CsrfFilter` stops it before the controller, leaving `noCorsChanges` unchanged. If preflight is blocked, the actual POST **never gets sent**. Distinguishing those two paths is the main objective of this lesson.

### Why use `HttpSessionCsrfTokenRepository` in the chain?

When the browser calls `GET /lab/allowed/csrf`, the repository generates/saves an expected raw token in the session if absent; the XOR request handler exposes a masked token. The frontend returns that **exact masked token** in the POST request header alongside the session cookie. `HttpOnly` on `JSESSIONID` does not stop the browser from sending the cookie—it only prevents JavaScript from reading it via `document.cookie`.

### Why not re-issue the token inside error responses?

A `403` response can come from CSRF, authorization, or a CORS filter. Never leak expected raw tokens inside error responses. Token issuance is cleanly isolated in `GET /lab/allowed/csrf` with `Cache-Control: no-store`, making the bootstrap step and the unsafe request step unmistakable.

## 9. Same-origin page: inspecting server counters with regular Fetch

Create `src/main/resources/static/same.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Lab — Same-origin inspector</title>
</head>
<body>
  <h1>Same-origin inspector: localhost:8080</h1>
  <p>This is the lab monitor page, local environment only.</p>
  <button id="inspect">Read server stats</button>
  <button id="same-get">GET no-CORS endpoint same-origin</button>
  <pre id="result" aria-live="polite">Not run yet.</pre>

  <script>
    const output = document.querySelector("#result");

    async function getJson(path) {
      const response = await fetch(path, {
        credentials: "same-origin",
        cache: "no-store"
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.json();
    }

    async function display(path) {
      try {
        const data = await getJson(path);
        output.textContent = JSON.stringify(data, null, 2);
      } catch (error) {
        output.textContent = String(error);
      }
    }

    document.querySelector("#inspect").addEventListener(
      "click", () => display("/lab/inspect"));
    document.querySelector("#same-get").addEventListener(
      "click", () => display("/lab/no-cors/ping"));
  </script>
</body>
</html>
```

Open `http://localhost:8080/same.html` in the first tab. Click "Read server stats" beforehand to note initial `noCorsGetSeen`, `allowedChanges`, and `noCorsChanges`. After triggering actions on the cross-origin page, switch back to this tab and click again to see which requests actually reached the controller.

**Why can this page read `/lab/no-cors/ping`?** Because the page URL and API URL are same-origin. CORS is not needed for same-origin JavaScript to read responses from its own server. Here `no-cors` means **not granting read access to other origins**, not blocking requests everywhere.

## 10. Cross-origin page: firing each request type

Create `cross.html` for the static server at `http://localhost:8081`. All API calls use **absolute URLs** pointing to `http://localhost:8080`; relative `/lab/...` paths would hit the Node static server instead of Spring Boot.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Lab — CORS send versus read</title>
</head>
<body>
  <h1>CORS: was the request sent or the response readable?</h1>
  <p>Source page: <output id="origin"></output></p>
  <p>API: <code>http://localhost:8080</code></p>

  <button id="blocked-get">GET no-CORS (did server receive?)</button>
  <button id="opaque-get">GET mode=no-cors (opaque)</button>
  <button id="allowed-get">GET allowed-CORS</button>
  <button id="get-token">GET issue token via CORS</button>
  <button id="simple-post">POST form-encoded to no-CORS</button>
  <button id="preflight-post">POST JSON to no-CORS</button>
  <button id="invalid-post">POST JSON allowed, no CSRF</button>
  <button id="valid-post">POST JSON allowed, with CSRF</button>

  <pre id="result" aria-live="polite">Not run yet.</pre>

  <script>
    const API = "http://localhost:8080";
    const output = document.querySelector("#result");
    let csrf = null;

    document.querySelector("#origin").textContent = location.origin;
    const show = value => { output.textContent = value; };

    function bind(id, task) {
      document.querySelector(id).addEventListener("click", async () => {
        try {
          await task();
        } catch (error) {
          // No Response.status exists when fetch is blocked by CORS.
          show(`Fetch rejected: ${String(error)}`);
        }
      });
    }

    async function showResponse(response) {
      const content = (await response.text()).slice(0, 300);
      show(`JS readable response: HTTP ${response.status}\n`
        + `X-Lab-Visible: ${response.headers.get("X-Lab-Visible")}\n`
        + `X-Lab-Hidden: ${response.headers.get("X-Lab-Hidden")}\n`
        + content);
    }

    async function bootstrapCsrf() {
      const response = await fetch(`${API}/lab/allowed/csrf`, {
        method: "GET",
        mode: "cors",
        credentials: "include",
        cache: "no-store"
      });
      if (!response.ok) {
        throw new Error(`CSRF bootstrap: HTTP ${response.status}`);
      }
      csrf = await response.json();
      show(`Token issued; header=${csrf.headerName}; `
        + `representation length=${csrf.token.length}`);
      // Never print raw/masked token or session ID.
    }

    bind("#blocked-get", async () => {
      const response = await fetch(`${API}/lab/no-cors/ping`, {
        mode: "cors",
        credentials: "include",
        cache: "no-store"
      });
      await showResponse(response); // Normally not reached.
    });

    bind("#opaque-get", async () => {
      const response = await fetch(`${API}/lab/no-cors/ping`, {
        mode: "no-cors",
        credentials: "include",
        cache: "no-store"
      });
      show(`type=${response.type}; status=${response.status}`);
      // Opaque normally has status=0, not a real HTTP status.
    });

    bind("#allowed-get", async () => {
      const response = await fetch(`${API}/lab/allowed/ping`, {
        mode: "cors", credentials: "include"
      });
      await showResponse(response);
    });

    bind("#get-token", bootstrapCsrf);

    bind("#simple-post", async () => {
      const response = await fetch(`${API}/lab/no-cors/change`, {
        method: "POST",
        mode: "cors",
        credentials: "include",
        // URLSearchParams carries a CORS-safelisted Content-Type.
        body: new URLSearchParams({ operation: "lab-only" })
      });
      await showResponse(response); // Normally hidden by CORS.
    });

    bind("#preflight-post", async () => {
      const response = await fetch(`${API}/lab/no-cors/change`, {
        method: "POST",
        mode: "cors",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: '{"operation":"lab-only"}'
      });
      await showResponse(response); // Preflight normally blocks beforehand.
    });

    bind("#invalid-post", async () => {
      await bootstrapCsrf();
      const response = await fetch(`${API}/lab/allowed/change`, {
        method: "POST",
        mode: "cors",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: "{}"
      });
      await showResponse(response); // HTTP 403 readable via CORS.
    });

    bind("#valid-post", async () => {
      await bootstrapCsrf();
      const response = await fetch(`${API}/lab/allowed/change`, {
        method: "POST",
        mode: "cors",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          [csrf.headerName]: csrf.token
        },
        body: "{}"
      });
      await showResponse(response); // HTTP 200, allowedChanges increments.
    });
  </script>
</body>
</html>
```

This page intentionally **never prints CSRF tokens, cookies, or `Authorization` headers**. It displays only `fetch` resolve/reject outcomes and non-sensitive headers, using `textContent` instead of injecting responses into `innerHTML`.

**Important:** `#simple-post` and `#preflight-post` carry **no** CSRF token. `CsrfFilter` stays active; the goal is observing whether the request reaches the filter, not exposing an unprotected endpoint. `#valid-post` fetches a token from the CORS-allowed endpoint and reuses **the same session cookie** (`credentials:"include"`).

## 11. Observation-only filter: separating OPTIONS arrivals from actual POST arrivals

To prove a request **reached the Servlet container** rather than relying solely on the Network panel, we add a tiny observation filter executing **before Spring Security**. This filter **never reads the body, never reads tokens, and never alters responses**; it simply counts actual POSTs and OPTIONS preflights arriving at `/lab/no-cors/change`.

Create `RequestArrivalProbeFilter.java`:

```java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class RequestArrivalProbeFilter
        extends OncePerRequestFilter {

    private final AtomicInteger postArrivals = new AtomicInteger();
    private final AtomicInteger preflightArrivals = new AtomicInteger();

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        if ("/lab/no-cors/change".equals(request.getServletPath())) {
            if ("POST".equals(request.getMethod())) {
                postArrivals.incrementAndGet();
            }
            if ("OPTIONS".equals(request.getMethod())
                    && request.getHeader("Origin") != null
                    && request.getHeader(
                        "Access-Control-Request-Method") != null) {
                preflightArrivals.incrementAndGet();
            }
        }

        // Never block, authenticate, or bypass SecurityFilterChain.
        chain.doFilter(request, response);
    }

    public int noCorsPostArrivals() {
        return postArrivals.get();
    }

    public int noCorsPreflightArrivals() {
        return preflightArrivals.get();
    }
}
```

The controller in Section 8 **constructor-injects `RequestArrivalProbeFilter`** and exposes `noCorsPostArrivals` and `noCorsPreflightArrivals` in `/lab/inspect`. Thus:

```json
{
  "noCorsGetSeen": 0,
  "noCorsPostArrivals": 0,
  "noCorsPreflightArrivals": 0,
  "allowedChanges": 0,
  "noCorsChanges": 0
}
```

These are example counter values right after startup; real values reflect executed requests. In environments with a context path, custom servlet mapping, or proxy rewrites, adjust the `getServletPath()` check accordingly. `@Order(HIGHEST_PRECEDENCE)` places the lab filter ahead of security filters so it observes **requests entering the server** even when CORS/CSRF rejects them early.

**Meaning of the three numbers:**

- `noCorsPreflightArrivals` increments when an **OPTIONS preflight reached the Servlet filter**.
- `noCorsPostArrivals` increments when an **actual POST reached the Servlet filter**, regardless of whether it was accepted.
- `noCorsChanges` increments when the **unsafe controller endpoint ran**, meaning the POST passed CSRF and all required filters.

A tokenless POST can increment `noCorsPostArrivals` **without** incrementing `noCorsChanges`. A JSON POST blocked at CORS preflight can increment `noCorsPreflightArrivals` while **`noCorsPostArrivals` stays flat**. That is much clearer evidence than reading a single JavaScript `TypeError`.

### Why not use a request-counting filter as CSRF defense?

The filter is pure telemetry: **it is not a security barrier** and must never replace `CsrfFilter`, authorization, or the HTTP firewall. Never log or store `Cookie`, `Authorization`, CSRF tokens, query strings, or request bodies. In production, use existing telemetry with bounded cardinality rather than adding lab filters counting every request.

## 12. Second static server on port 8081

Do not open `cross.html` via `file://`, because local files can have a special origin such as `null` that distorts CORS behavior away from normal HTTP sites. Use a Node.js loopback HTTP server **requiring zero extra packages**.

In a dedicated lab directory:

```text
cors-send-read-lab/
  cross.html
  static-server.mjs
```

`static-server.mjs`:

```javascript
import http from "node:http";
import { readFile } from "node:fs/promises";

const html = await readFile(
  new URL("./cross.html", import.meta.url)
);

http.createServer((request, response) => {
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
}).listen(8081, "127.0.0.1", () => {
  process.stdout.write("Cross-origin lab on port 8081\n");
});
```

Run inside the directory holding both files:

```bash
node static-server.mjs
```

Open:

```text
http://localhost:8081/cross.html
http://127.0.0.1:8081/cross.html
```

This Node server binds only IPv4 `127.0.0.1`, whereas some systems prefer IPv6 `::1` for `localhost`. If `localhost:8081` fails to connect, configure your loopback listener/DNS appropriately; **never** bind publicly to `0.0.0.0` just for convenience.

**Cookie isolation note:** a host-only cookie for `localhost` can be sent to both port 8080 and port 8081 if `Path`/policy allows, because cookies ignore ports. Here the Node server is **your own server** and logs no request cookies. Never host a genuinely untrusted "attacker" site on the same hostname and a different port alongside a production app.

## 13. Experiment A: simple GET reaches backend, yet `fetch` cannot read it

Before testing, open the inspector page:

```text
http://localhost:8080/same.html
```

Click **Read server stats** and note the starting `noCorsGetSeen = N`. Then open:

```text
http://localhost:8081/cross.html
```

Click **GET no-CORS (did server receive?)**.

### What to look for in DevTools

In Network, you will see the **actual GET**:

```http
GET /lab/no-cors/ping HTTP/1.1
Host: localhost:8080
Origin: http://localhost:8081
```

The backend response may look like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"message":"server-handled-get","observedRequests":1}
```

Key observation: **there is no matching `Access-Control-Allow-Origin`**. In Console, the browser reports "blocked by CORS policy." The button handler enters `catch` and displays a `TypeError`; script cannot read the `200` status or body above, even though DevTools and server instrumentation show the response occurred.

Switch back to the same-origin page and click **Read server stats**. Because the GET reached the controller, `noCorsGetSeen` increases from `N` to `N+1` (assuming no other tab/test called the endpoint). This proves:

```text
Actual GET sent:                 YES
Controller processed GET:        YES
Backend returned HTTP response:  YES
Cross-origin JavaScript read it: NO
```

**Conclusion:** CORS blocked **JavaScript's read access**, **not the dispatch and processing of the actual GET** in this case. Never generalize that into "every CORS failure lets the request through": preflight and CORS filters can reject early in other scenarios.

## 14. Experiment B: `mode: "no-cors"` does not grant response read access

On `cross.html`, click **GET mode=no-cors (opaque)**.

In JavaScript, the request runs as:

```javascript
const response = await fetch(
  "http://localhost:8080/lab/no-cors/ping",
  { mode: "no-cors", credentials: "include" }
);

console.log(response.type, response.status);
// Typically: "opaque", 0
```

An **opaque response** prevents JavaScript from seeing the real HTTP status, body, or headers. `status === 0` is **not** an HTTP status returned by the server; the server may well have returned `200`. Checking the inspector again shows `noCorsGetSeen` incremented by one more.

`no-cors` also **restricts methods and headers** script may send, so it cannot bypass CORS to read a JSON API or attach custom CSRF headers arbitrarily. An opaque result only proves the browser kept the response away from script—not that the endpoint is safe against state-changing requests.

## 15. Experiment C: CORS-allowed origin reads the response

On `http://localhost:8081/cross.html`, click **GET allowed-CORS**.

Request:

```http
GET /lab/allowed/ping HTTP/1.1
Host: localhost:8080
Origin: http://localhost:8081
```

The server may reply:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: http://localhost:8081
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: X-Lab-Visible
X-Lab-Visible: exposed
X-Lab-Hidden: not-exposed
Content-Type: application/json

{"message":"cors-readable"}
```

JavaScript reads:

```text
JS readable response: HTTP 200
X-Lab-Visible: exposed
X-Lab-Hidden: null
{"message":"cors-readable"}
```

`X-Lab-Hidden` **was present on the server response**, yet because it is absent from `Access-Control-Expose-Headers`, Fetch hides it on cross-origin calls. `Access-Control-Expose-Headers` can never make JavaScript read `Set-Cookie` because it is a **forbidden response-header name**.

This serves as the positive control: same browser and target API, yet this route **has a matching CORS policy**, so JavaScript receives a `Response` with real status and body.

### Testing from an origin not on the allow-list

Open `http://127.0.0.1:8081/cross.html` and click **GET allowed-CORS**. Here the source origin **does not match** `http://localhost:8081`. Unlike `/lab/no-cors/ping`, `/lab/allowed/ping` has a policy yet **forbids that origin**, so `CorsFilter` can return `403` **before the controller runs**; the browser also bars script from reading the response.

Do not claim "CORS only blocks reading while the server still runs the controller" in this case. Distinguish **a server passing through policy-less actual requests** from **a server actively rejecting requests under a policy**.

## 16. Experiment D: simple POST is sent yet response is unreadable

On `http://localhost:8081/cross.html`, click **POST form-encoded to no-CORS**.

JavaScript sent a CORS-safelisted POST:

```javascript
await fetch("http://localhost:8080/lab/no-cors/change", {
  method: "POST",
  mode: "cors",
  credentials: "include",
  body: new URLSearchParams({ operation: "lab-only" })
});
```

Under lab conditions, `URLSearchParams` sets `Content-Type: application/x-www-form-urlencoded;charset=UTF-8`, which normally **needs no CORS preflight**. The browser dispatches the actual POST immediately. The Servlet observation filter sees:

```http
POST /lab/no-cors/change HTTP/1.1
Host: localhost:8080
Origin: http://localhost:8081
Content-Type: application/x-www-form-urlencoded;charset=UTF-8
Cookie: JSESSIONID=<if-browser-allows>

operation=lab-only
```

The POST **lacks a valid CSRF token**, so `CsrfFilter` rejects it before the controller. The backend returns HTTP `403`, and because the route lacks a CORS policy, JavaScript on port 8081 sees only a `TypeError` instead of reading `403`. That reflects **two separate events during the same call**:

1. **The browser sent the actual POST.**
2. **The server rejected the POST via CSRF.**
3. **The browser blocked JavaScript from reading the response for lacking ACAO.**

Afterward, on the same-origin inspector:

```text
noCorsPostArrivals:      increments by 1
noCorsPreflightArrivals: unchanged for this simple POST
noCorsChanges:           unchanged
```

`noCorsPostArrivals` incrementing proves **the actual POST reached the server**, while `noCorsChanges` staying flat proves **the controller never mutated state**. Never infer a request caused side effects solely because it was transmitted.

### What if we switch to a real HTML form?

A `<form method="post">` targeting a cross-origin URL also sends a navigation POST without a standard CORS preflight. SOP denies the source page read access to the target DOM. Whenever the browser attaches authentication cookies automatically, backend CSRF protection is required to prevent unintended user actions.

**Lab-only** example:

```html
<form action="http://localhost:8080/lab/no-cors/change"
      method="post" target="_blank">
  <input type="hidden" name="operation" value="lab-only">
  <button type="submit">Submit form POST without CSRF token</button>
</form>
```

This form is still blocked by `CsrfFilter`. Never point test forms at accounts or sites you do not own or control.

## 17. Experiment E: preflight fails so the actual POST is never sent

Next click **POST JSON to no-CORS**. The script sends:

```javascript
await fetch("http://localhost:8080/lab/no-cors/change", {
  method: "POST",
  mode: "cors",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: '{"operation":"lab-only"}'
});
```

Because `application/json` **is not a CORS-safelisted Content-Type**, the browser normally requires a preflight:

```http
OPTIONS /lab/no-cors/change HTTP/1.1
Host: localhost:8080
Origin: http://localhost:8081
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

In the lab config, `/lab/no-cors/**` **has no CORS configuration**, so `CorsFilter` rejects the preflight. The browser has no permission to proceed with the actual POST.

Checking `/lab/inspect` from the same-origin page:

```text
noCorsPreflightArrivals: increments by 1
noCorsPostArrivals:      unchanged by this action
noCorsChanges:           unchanged
```

Here **CORS stopped the actual request from ever being sent**, completely unlike the simple GET/POST in Sections 13 and 16. JavaScript may still report only `TypeError`, so **Console error text alone cannot distinguish the two cases**.

### What if the browser does not send a new OPTIONS request?

Browsers can store a **CORS preflight cache** keyed by origin/URL/method/headers and security state. For clear observation, use a fresh browser context free of cached preflight results. Since the lab grants no CORS on this route, preflight fails and never authorizes sending the actual POST. In real deployments, proxies, service workers, or differing CORS configs can alter behavior—prioritize actual request/counter evidence over assuming every click emits an OPTIONS.

### Common confusion: `OPTIONS 403` is not `POST 403`

Preflight can receive `403` from the backend CORS filter while **the POST was never sent**. That is neither proof that `CsrfFilter` rejected the **actual POST** nor proof that the controller ran. Always inspect the **method of the rejected request**, not just its status code.

## 18. Experiment F: CORS allows the POST, yet CSRF still rejects it

On `http://localhost:8081/cross.html`, click **POST JSON allowed, no CSRF**. The page first calls `GET /lab/allowed/csrf` so the browser stores an expected token in the session, then intentionally sends a JSON POST **without attaching the token header**.

Preflight asks:

```http
OPTIONS /lab/allowed/change HTTP/1.1
Origin: http://localhost:8081
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

Because origin, method, and header are permitted, preflight succeeds. The actual POST reaches `CsrfFilter`:

```http
POST /lab/allowed/change HTTP/1.1
Origin: http://localhost:8081
Cookie: JSESSIONID=<hidden>
Content-Type: application/json

{}
```

The repository holds an expected token while the actual token is missing. `CsrfFilter` returns HTTP `403`; because the CORS filter applied matching headers, **JavaScript is allowed to read status `403`** and display any valid error body.

Typical outcome:

```text
CORS preflight:        PASS
Actual POST sent:      YES
JavaScript can read:   YES (status 403)
CSRF validation:       FAIL
allowedChanges:        unchanged
```

**Passing CORS does not mean the operation is permitted.** A user may still be unauthenticated, unauthorized, missing a CSRF token, or failing validation even when CORS allows the frontend to read the response.

### Why must the test bootstrap an expected token first?

If a POST arrives first when the repository holds no expected token, Spring Security may generate a new token during validation while returning an error. Calling `GET /lab/allowed/csrf` first clearly demonstrates the state where **an expected token already exists yet the client failed to send the actual token**. That is a common `InvalidCsrfTokenException` scenario in Servlet, though exception class names should not be relied upon as public API output.

## 19. Experiment G: valid preflight + valid CSRF token → controller runs

Click **POST JSON allowed, with CSRF**. The page fetches a fresh token via `GET /lab/allowed/csrf`, then sends the masked token under the server-advertised header name:

```javascript
const csrfResponse = await fetch(
  "http://localhost:8080/lab/allowed/csrf",
  { credentials: "include", mode: "cors", cache: "no-store" }
);
const csrf = await csrfResponse.json();

const result = await fetch(
  "http://localhost:8080/lab/allowed/change",
  {
    method: "POST",
    credentials: "include",
    mode: "cors",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: "{}"
  }
);
```

The browser sends a preflight requesting those headers:

```http
OPTIONS /lab/allowed/change HTTP/1.1
Origin: http://localhost:8081
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

CORS grants permission, and the browser sends the POST carrying the session cookie and masked token. `XorCsrfTokenRequestAttributeHandler` resolves it back to the raw token so `CsrfFilter` can match it against the expected raw token in the session. When session and cookie align, `allowedChange()` runs:

```json
{"allowedChanges":1}
```

`1` is just an example on the first call after startup; subsequent calls return higher numbers. JavaScript **can read** status `200` and the JSON body thanks to CORS.

**Lesson takeaway:** for a state-changing cross-origin browser request to succeed in the lab, **both** must hold: CORS interaction/response-read permission **and** server-side security requirements such as CSRF, session, and authentication/authorization (if enabled).

### Cookie failures can look like token failures

If the client fetches CSRF with `credentials:"include"` yet sends the POST with `credentials:"omit"` or `"same-origin"` in a **cross-origin** context, the browser withholds `JSESSIONID`. The server cannot find the prior session's expected token and returns `403` even though the header carries the old token. Always inspect the **`Cookie` header on the actual POST**, rather than assuming `csrf.token` in JS memory is enough.

## 20. Results matrix to record

| Source and action | Did actual request reach server? | Could JS read response? | Business outcome |
| --- | --- | --- | --- |
| `localhost:8080` → GET `/lab/no-cors/ping` | Yes | **Yes**, same-origin | GET telemetry increments |
| `localhost:8081` → GET `/lab/no-cors/ping` | **Yes** | **No**, missing ACAO | GET telemetry increments |
| `localhost:8081` → GET `/lab/no-cors/ping`, `mode:no-cors` | **Yes** | **No** (opaque response) | GET telemetry increments |
| `localhost:8081` → GET `/lab/allowed/ping` | Yes | **Yes** | No business change |
| `127.0.0.1:8081` → GET `/lab/allowed/ping` | Reaches CORS filter; controller may **not** run | **No** | No business change |
| `localhost:8081` → simple POST `/lab/no-cors/change` without token | **Yes** | **No**, due to CORS | CSRF `403`, `noCorsChanges` flat |
| `localhost:8081` → POST JSON `/lab/no-cors/change` | **OPTIONS yes**, **POST no** if preflight blocked | **No** | No business change |
| `localhost:8081` → POST JSON `/lab/allowed/change` missing token | **Yes** after passing preflight | **Yes** (sees `403`) | `allowedChanges` flat |
| `localhost:8081` → POST JSON `/lab/allowed/change` with token | **Yes** after passing preflight | **Yes** (sees `200`) | `allowedChanges` increments |

The "yes" and "no" entries in this table apply **to this lab configuration** when the browser enforces policies normally. Different proxies, security chains, extensions, service workers, TLS, or cookie settings can alter paths. **Never treat this table as a universal guarantee for every Spring Security app.**

### Server counters cleanly separate the three POST cases

Assuming a fresh startup with no other traffic:

| POST scenario | `noCorsPreflightArrivals` | `noCorsPostArrivals` | `noCorsChanges` |
| --- | ---: | ---: | ---: |
| Before testing | 0 | 0 | 0 |
| Simple POST without token | 0 | 1 | 0 |
| JSON POST after blocked preflight | 1 | 1 | 0 |

On the second action, `noCorsPostArrivals` **does not increment further** because the actual JSON POST was never sent. If extra tabs or parallel tests are running, compare **before/after deltas for each operation** rather than expecting counters to start at 0.

## 21. MockMvc: verifying server responses and active security filters

`MockMvc` is ideal for verifying **server-side** status codes, CORS response headers, `CsrfFilter`, and controllers. However, MockMvc **does not run browser Fetch/SOP**, so it **cannot** prove cross-origin JavaScript can or cannot read responses; browser tests handle that.

With `spring-boot-starter-test` and `spring-security-test`, create `CorsSendReadMvcTest.java`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class CorsSendReadMvcTest {

    private static final String TRUSTED_ORIGIN =
        "http://localhost:8081";

    @Autowired MockMvc mvc;

    @Test
    void simpleGetWithNoCorsPolicyCanStillReachController()
            throws Exception {
        mvc.perform(get("/lab/no-cors/ping")
                .header("Origin", TRUSTED_ORIGIN))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.message")
                .value("server-handled-get"))
            .andExpect(header().doesNotExist(
                "Access-Control-Allow-Origin"));
    }

    @Test
    void preflightWithoutCorsPolicyIsRejected()
            throws Exception {
        mvc.perform(options("/lab/no-cors/change")
                .header("Origin", TRUSTED_ORIGIN)
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "content-type"))
            .andExpect(status().isForbidden());
    }

    @Test
    void allowedPreflightAdvertisesOriginAndHeaders()
            throws Exception {
        mvc.perform(options("/lab/allowed/change")
                .header("Origin", TRUSTED_ORIGIN)
                .header("Access-Control-Request-Method", "POST")
                .header("Access-Control-Request-Headers",
                    "content-type,x-csrf-token"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", TRUSTED_ORIGIN))
            .andExpect(header().string(
                "Access-Control-Allow-Credentials", "true"))
            .andExpect(header().exists(
                "Access-Control-Allow-Headers"));
    }

    @Test
    void allowedOriginCanReceiveCorsResponse()
            throws Exception {
        mvc.perform(get("/lab/allowed/ping")
                .header("Origin", TRUSTED_ORIGIN))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Access-Control-Allow-Origin", TRUSTED_ORIGIN))
            .andExpect(header().string(
                "X-Lab-Visible", "exposed"))
            .andExpect(header().exists(
                "Access-Control-Expose-Headers"));
    }

    @Test
    void originNotOnAllowListIsRejectedByCorsFilter()
            throws Exception {
        mvc.perform(get("/lab/allowed/ping")
                .header("Origin", "http://127.0.0.1:8081"))
            .andExpect(status().isForbidden());
    }

    @Test
    void simplePostWithoutTokenIsRejectedByCsrf()
            throws Exception {
        mvc.perform(post("/lab/no-cors/change")
                .header("Origin", TRUSTED_ORIGIN)
                .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                .param("operation", "lab-only"))
            .andExpect(status().isForbidden());
    }
}
```

**Significance:** the `no-cors` GET test proves the backend controller ran and emitted no ACAO; the `no-cors` OPTIONS test proves the server rejects preflight; the allowed-route tests prove the server emits CORS headers; and the `POST` test proves CSRF still protects unsafe requests. **None** of these tests prove the browser sent cookies or let scripts read responses.

### Testing CORS passing while CSRF fails

Add a method to the same class:

```java
@Test
void allowedCorsDoesNotBypassCsrf() throws Exception {
    mvc.perform(post("/lab/allowed/change")
            .header("Origin", TRUSTED_ORIGIN)
            .contentType(MediaType.APPLICATION_JSON)
            .content("{}"))
        .andExpect(status().isForbidden())
        .andExpect(header().string(
            "Access-Control-Allow-Origin", TRUSTED_ORIGIN));
}
```

Here, `403` on the actual POST comes from CSRF when a valid token is missing, even though CORS headers are present. Contrast that with **preflight `403`** on `/lab/no-cors/change`, where the actual POST was never sent.

### Positive test: masked token from GET in the same session passes CSRF

Add one more method:

```java
@Test
void validMaskedTokenAndSessionCanChangeState()
        throws Exception {

    MvcResult issued = mvc.perform(get("/lab/allowed/csrf")
            .header("Origin", TRUSTED_ORIGIN))
        .andExpect(status().isOk())
        .andReturn();

    MockHttpSession session = (MockHttpSession)
        issued.getRequest().getSession(false);
    assertNotNull(session);

    CsrfToken exposed = (CsrfToken)
        issued.getRequest().getAttribute("_csrf");
    assertNotNull(exposed);
    String masked = exposed.getToken();

    mvc.perform(post("/lab/allowed/change")
            .session(session)
            .header("Origin", TRUSTED_ORIGIN)
            .header(exposed.getHeaderName(), masked)
            .contentType(MediaType.APPLICATION_JSON)
            .content("{}"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.allowedChanges").isNumber());
}
```

The positive test uses the **token exposed by `CsrfTokenRequestHandler` on GET** rather than hard-coding the session's raw token, avoiding raw/masked mismatches with the XOR handler. Required `import` statements are already at the top of the sample class. Accessing `@RequestAttribute("_csrf")` in the GET controller materialized the token and may have created the session.

**Test isolation note:** the controller's counter lives across the Spring application context, so do not assert `allowedChanges` always equals `1` if multiple tests or requests run; check that it is numeric, or reset/isolate state per test ID when exact values are needed.

## 22. Playwright: proving the browser cannot read responses even after the server ran the GET

To verify **real-browser** Fetch/CORS and cookies, use Playwright. In a **separate** test project with Node.js, prepare:

```bash
npm install --save-dev @playwright/test
npx playwright install chromium
```

Assuming Spring Boot is on port 8080, the static server is on port 8081, and the pages from Sections 9–10 exist.

Create `tests/cors-send-read.spec.ts`:

```typescript
import { test, expect, Page } from "@playwright/test";

const SAME = "http://localhost:8080/same.html";
const CROSS = "http://localhost:8081/cross.html";

type Counters = {
  noCorsGetSeen: number;
  noCorsPostArrivals: number;
  noCorsPreflightArrivals: number;
  allowedChanges: number;
  noCorsChanges: number;
};

async function inspectFromSameOrigin(page: Page): Promise<Counters> {
  return page.evaluate(async () => {
    const response = await fetch("/lab/inspect", {
      credentials: "same-origin",
      cache: "no-store"
    });
    if (!response.ok) {
      throw new Error(`Inspect failed: ${response.status}`);
    }
    return response.json();
  });
}

test("CORS can block reading even when actual GET ran",
  async ({ context }) => {
    const inspector = await context.newPage();
    await inspector.goto(SAME);
    const before = await inspectFromSameOrigin(inspector);

    const source = await context.newPage();
    await source.goto(CROSS);
    await source.locator("#blocked-get").click();
    await expect(source.locator("#result"))
      .toContainText("Fetch rejected");

    const after = await inspectFromSameOrigin(inspector);
    expect(after.noCorsGetSeen).toBe(before.noCorsGetSeen + 1);
  }
);

test("simple POST reached server yet CSRF blocked side effects",
  async ({ context }) => {
    const inspector = await context.newPage();
    await inspector.goto(SAME);
    const before = await inspectFromSameOrigin(inspector);

    const source = await context.newPage();
    await source.goto(CROSS);
    await source.locator("#simple-post").click();
    await expect(source.locator("#result"))
      .toContainText("Fetch rejected");

    const after = await inspectFromSameOrigin(inspector);
    expect(after.noCorsPostArrivals)
      .toBe(before.noCorsPostArrivals + 1);
    expect(after.noCorsChanges).toBe(before.noCorsChanges);
  }
);

test("preflight rejected: OPTIONS reached server, actual POST did not",
  async ({ context }) => {
    const inspector = await context.newPage();
    await inspector.goto(SAME);
    const before = await inspectFromSameOrigin(inspector);

    const source = await context.newPage();
    await source.goto(CROSS);
    await source.locator("#preflight-post").click();
    await expect(source.locator("#result"))
      .toContainText("Fetch rejected");

    const after = await inspectFromSameOrigin(inspector);
    expect(after.noCorsPreflightArrivals)
      .toBe(before.noCorsPreflightArrivals + 1);
    expect(after.noCorsPostArrivals)
      .toBe(before.noCorsPostArrivals);
    expect(after.noCorsChanges).toBe(before.noCorsChanges);
  }
);

test("CORS-enabled route is readable, including one exposed header",
  async ({ page }) => {
    await page.goto(CROSS);
    await page.locator("#allowed-get").click();
    await expect(page.locator("#result"))
      .toContainText("JS readable response: HTTP 200");
    await expect(page.locator("#result"))
      .toContainText("X-Lab-Visible: exposed");
    await expect(page.locator("#result"))
      .toContainText("X-Lab-Hidden: null");
  }
);
```

This test uses a **same-origin `fetch()` control** to read counters rather than relying on a Node HTTP client to talk about JavaScript readability. A `BrowserContext` holds multiple tabs sharing a cookie jar, closely matching real user interaction.

### Why not rely solely on `page.on("request")`?

Browser automation surfaces events at several layers, including requests initiated and then aborted before hitting the wire. Depending on browser and protocol, seeing an automation event **is not always enough** to prove an actual POST reached the Servlet container. `RequestArrivalProbeFilter` and the server-side counters measure that directly.

### Avoiding flakiness from shared counters

The tests above use **before/after deltas per action**, yet the counters remain shared state within a single test app. Under parallel execution, requests from another test can interleave between reads. Run sequentially:

```bash
npx playwright test tests/cors-send-read.spec.ts --workers=1
```

If running other suites concurrently, isolate backend/counters by test ID rather than sharing a single global counter. Never design GET business logic to mutate real data just to gather test metrics.

## 23. Playwright: verifying CORS permission still enforces CSRF

Add the tests below to the **same** `tests/cors-send-read.spec.ts` file that already imports `test`, `expect`, and `CROSS` from Section 22:

```typescript
test("CORS allows reading HTTP 403 when CSRF is missing",
  async ({ page }) => {
    await page.goto(CROSS);
    await page.locator("#invalid-post").click();
    await expect(page.locator("#result"))
      .toContainText("JS readable response: HTTP 403");
  }
);

test("CORS and CSRF both pass: controller returns HTTP 200",
  async ({ page }) => {
    await page.goto(CROSS);
    await page.locator("#valid-post").click();
    await expect(page.locator("#result"))
      .toContainText("JS readable response: HTTP 200");
    await expect(page.locator("#result"))
      .toContainText("allowedChanges");
  }
);

test("origin not in allow-list is rejected by CORS",
  async ({ page }) => {
    await page.goto("http://127.0.0.1:8081/cross.html");
    await page.locator("#allowed-get").click();
    await expect(page.locator("#result"))
      .toContainText("Fetch rejected");
  }
);

test("no-cors returns an opaque Response, not HTTP 0",
  async ({ page, context }) => {
    const inspector = await context.newPage();
    await inspector.goto(SAME);
    const before = await inspectFromSameOrigin(inspector);

    await page.goto(CROSS);
    await page.locator("#opaque-get").click();
    await expect(page.locator("#result"))
      .toContainText("type=opaque; status=0");

    const after = await inspectFromSameOrigin(inspector);
    expect(after.noCorsGetSeen).toBe(before.noCorsGetSeen + 1);
  }
);
```

**Clearly distinguish the two `403`s:**

- `POST /lab/no-cors/change` **failed preflight**: the `403` status may belong to **OPTIONS**, with zero actual POST.
- `POST /lab/allowed/change` **missing CSRF**: OPTIONS succeeded, the actual **POST** reached `CsrfFilter` and was rejected; thanks to valid CORS, JavaScript **could read** status `403`.

Therefore, frontend code should handle a **readable HTTP `403` response** by application error code, whereas when `fetch()` **rejects with `TypeError`**, you lack enough evidence to blame CSRF. Analyze network activity, preflights, CSP, cookies, and server logs.

### `Page` and Node APIs do not share the same permissions

In Playwright, `page.evaluate(...)` executes JavaScript inside the browser subject to SOP/CORS restrictions. By contrast, `context.request`/`page.request` issues HTTP requests directly from the automation runtime and reads responses **bypassing page JavaScript Fetch rules**. Using that API to call an endpoint without ACAO and observing JSON only proves an HTTP client can read it—**not** that a cross-origin frontend can.

## 24. Troubleshooting: the different root causes behind `TypeError`

`TypeError: Failed to fetch`, `NetworkError when attempting to fetch resource`, and similar messages **do not pinpoint** which layer failed. Across browsers, the same rejection can originate from CORS, DNS/TLS, mixed content, CSP, or an aborted request.

| Symptom | Possibilities to check | Evidence to look for |
| --- | --- | --- |
| GET no-CORS shows `200` in Network, JS sees TypeError | Response lacks ACAO | `noCorsGetSeen` increments, ACAO missing |
| POST JSON throws TypeError, only OPTIONS seen | Preflight failed | `noCorsPreflightArrivals` increments, `noCorsPostArrivals` does not |
| Simple POST throws TypeError yet server logged POST `403` | Actual POST sent, CSRF blocked, response unreadable | `noCorsPostArrivals` increments, `noCorsChanges` does not |
| Allowed GET returns HTTP `403`, JS TypeError from `127.0.0.1` | CORS filter actively rejected origin | Check origin allow-list; controller did not run |
| Allowed POST missing token returns **readable** HTTP `403` | CORS valid, CSRF invalid | Matching ACAO, POST present, missing CSRF header |
| Allowed POST has token and cookie yet still `403` | Raw/masked mismatch, session mismatch, or authorization | Check expected token, header, and `Cookie` on actual POST |
| Browser sends no request at all | CSP `connect-src`, mixed content, TLS/DNS, or script bug | Console, Network, caller code |
| Response has ACAO yet JS cannot read with credentials include | ACAO is `*`, ACAC missing, or origin mismatch | Actual response, `Access-Control-Allow-Credentials` |
| OPTIONS not seen on every POST | Preflight cache or preflightless request | Check `Access-Control-Max-Age`, method/headers, actual request |
| `response.status === 0` with `no-cors` | Opaque response | Check `response.type`; never call it HTTP 0 |
| Cookie shown in Application yet absent on actual POST | `credentials`/SameSite/Path/Domain/Secure policy | Request Cookies and blocked reason |
| GET/POST works via curl yet fails in browser | curl does not enforce SOP/CORS/CSP like a browser | Verify via DevTools/Playwright page |

### Eight-step investigation workflow

1. **Identify source and target origins:** compare scheme, hostname, and port; never overlook port differences.
2. **Classify the request:** simple GET/POST, form navigation, or JSON/custom-header fetch?
3. **Look for `OPTIONS` preflight:** was one sent, did its response allow the right origin/method/headers, or was it cached?
4. **Look for the actual request:** did GET/POST reach the server? Did the pre-security arrival counter increment?
5. **Inspect server status:** did rejection come from `CorsFilter`, `CsrfFilter`, authorization, or the controller?
6. **Inspect CORS response headers:** ACAO, ACAC, exposed headers, and `Vary: Origin` on the **actual response**, not only OPTIONS.
7. **Inspect cookies and CSRF:** did the browser send the session cookie on the actual POST? Do the token header/form name and representation match?
8. **Verify side effects:** did the controller mutate state? Never rely solely on a Console error string.

When a state-changing request reaches the server, **a CORS error in the browser does not mean the server rolled back the transaction**. If a response is unreadable after a POST, frontends must not blindly retry non-idempotent operations; use state-check endpoints or idempotency keys in real applications.

## 25. `Cookie`, `SameSite`, and `credentials` are not governed by CORS

Having a valid CSRF token in JavaScript does not guarantee the session cookie is attached to a cross-origin fetch. With `fetch`:

| `credentials` | When `localhost:8081` calls `localhost:8080` |
| --- | --- |
| `"omit"` | Sends no cookies/HTTP credentials; stores no cookies per Fetch credential policy |
| `"same-origin"` | Sends no cookies to the API because it is **cross-origin**, even though same-site |
| `"include"` | Allows cross-origin cookie sending/receiving, **still governed by** SameSite, Secure, host/path, and third-party policies |

In the lab, `JSESSIONID` has `SameSite=Lax`, `HttpOnly`, and host `localhost`. Across two ports sharing scheme/host, the browser can send the cookie with `credentials:"include"`. From `127.0.0.1:8081`, however, the source can be treated as **cross-site**, causing Lax cookies to be withheld on certain requests. Whether cookies are sent and whether CORS lets JavaScript read responses are **two independent decisions**.

**`HttpOnly` does not prevent CSRF:** it only stops scripts from reading the cookie via `document.cookie`. The browser still attaches the cookie automatically to eligible requests. That is why cookie-authenticated session/JWT apps still need CSRF evaluation alongside CORS.

### Cookies newly issued on the bootstrap GET

`GET /lab/allowed/csrf` can emit `Set-Cookie: JSESSIONID=...` when the repository creates a session to store the expected token. The cookie **is issued on that response**; the browser can send it **on the next request**. Do not look for `JSESSIONID` in the Request Headers of the **first GET** and conclude bootstrap failed. Check:

```text
GET /lab/allowed/csrf
  Request Cookie: may not have a session yet
  Response Set-Cookie: new session created

POST /lab/allowed/change
  Request Cookie: session from prior GET, if stored and sent by browser
  Request X-CSRF-TOKEN: masked token issued by prior GET
```

JavaScript cannot read `Set-Cookie` via `response.headers.get("set-cookie")`, even when CORS allows the request; use DevTools Application/Network to inspect cookie metadata, without printing cookie values into reports.

## 26. CORS in relation to CSRF, CSP, HSTS, and the HTTP firewall

| Mechanism | Can it prevent sending the actual request? | Can it restrict JS reading the response? | Role |
| --- | --- | --- | --- |
| **CORS preflight** | Yes, if preflight is disallowed | Yes | Browser pre-check for non-safelisted cross-origin requests |
| **CORS actual response check** | Cannot un-send an already-sent request; server CORS filter can reject early | **Yes** | Browser decides whether script may read response |
| **`CsrfFilter`** | Server receives request then rejects before controller | Not SOP/CORS | Protects unsafe requests carrying ambient credentials |
| **Authentication/Authorization** | Server can reject after arrival | Does not replace CORS | Verifies identity and permissions |
| **Cookie `SameSite`** | Controls **which cookies are sent**, not necessarily blocking the request itself | Not directly | Reduces certain cross-site credential transmissions |
| **CSP `connect-src`** | Can block fetch before hitting the network | Yes, per source page policy | Restricts where scripts may connect |
| **CSP `form-action`** | Can block form navigation | Not Fetch readability | Restricts form submission targets |
| **Mixed content / TLS / HSTS** | Can block or upgrade request scheme | Can cause network errors | Protects transport security |
| **HTTP firewall** | Can reject requests very early on server | Does not replace SOP | Normalizes/blocks malformed URLs and headers |

### CSP `connect-src` can masquerade as a CORS error

If `cross.html` is served by the static server with:

```http
Content-Security-Policy: default-src 'self'; connect-src 'self'
```

then `fetch()` to `localhost:8080` can be blocked by **the source page's own CSP** before reaching the backend. Because the demo uses inline script, real CSP testing should use a same-origin external script or matching CSP nonce/hash; `script-src 'unsafe-inline'` is not recommended in production.

If no actual request appears and Console reports a `connect-src` violation, **do not tweak backend ACAO**: the request never reached the CORS filter to receive headers.

### HTTPS, HSTS, and mixed content

If a source page runs on `https://app.example.test` and tries calling `http://api.example.test`, the browser may block mixed content or upgrade the scheme per policy. That network failure happens ahead of and separately from CORS and CSRF. HSTS is typically established only from valid HTTPS responses; a local `http://localhost` lab cannot establish production HSTS conclusions.

Never disable TLS validation, HSTS, or CSP just to make a CORS check pass. Use dedicated test hostnames and proper HTTPS certificates when testing those layers.

### Reverse proxies can alter CORS responses

A gateway or load balancer can add or overwrite `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `Vary: Origin`, or `Set-Cookie`. Browsers enforce only **the final response they receive**. When browser behavior diverges from MockMvc, inspect proxies, caches, and error dispatches; never treat isolated controller output as browser ground truth.

With multi-origin allow-lists, `Vary: Origin` lets caches key responses properly by Origin. Never blindly reflect arbitrary client-supplied `Origin` headers, never use wildcard ACAO for credentialed requests, and never treat a `curl`-supplied `Origin` header as trustworthy identity proof.

## 27. Curl, MockMvc, and Playwright prove different things

A common mistake is using `curl` or MockMvc to conclude a browser can read a cross-origin response. Separate **server responses** from **browser security enforcement**.

| Tool | Best at verifying | Limitations |
| --- | --- | --- |
| `curl` / HTTP client | What request the server received and what status/headers/body it returned | Does not enforce browser SOP/CORS, CSP, or `SameSite` |
| MockMvc | `CorsFilter`, `CsrfFilter`, controllers, filter chains, response headers | Does not simulate cookie jars, Fetch API/preflight caching, or real browsers |
| DevTools Network | Actual requests, OPTIONS, request/response headers, cookie decisions | May display responses that source-page JavaScript cannot read |
| Page JavaScript `fetch` | Real status/headers/body readability for scripts on that origin | On Promise rejection, provides no `Response.status` to identify backend status |
| Playwright `page.evaluate` and UI actions | Enforces browser policies like a real user | Depends on browser context, cookies, caches, and test environment |
| Playwright `context.request` | Convenient HTTP client for backend verification | Can read cross-origin data outside page Fetch restrictions |
| Server telemetry/filters | Whether requests truly reached filters/controllers | Does not prove the browser let JS read responses |

Example GET with an `Origin` header using curl:

```bash
curl -i -H "Origin: http://localhost:8081" \
  http://localhost:8080/lab/no-cors/ping
```

This prints JSON and `HTTP/1.1 200 OK` because curl **does not refuse to read responses** lacking ACAO. Conversely, `fetch()` from a browser page at `http://localhost:8081` rejects. The two results **do not contradict each other**: browser policies and raw HTTP client capabilities are different.

### Do not spoof forbidden headers in frontend code

JavaScript cannot arbitrarily set browser-managed headers such as `Origin`, `Cookie`, `Host`, and `Sec-Fetch-*`. Use `fetch.credentials`, cookie policies, and CORS configuration instead of trying to pass `headers: {Cookie:"..."}`. Server-to-server clients can set arbitrary `Origin` headers, which is why CORS **can never serve as authentication**.

### Never export unredacted HARs

DevTools "Copy as cURL" and HAR exports can capture `Cookie`, bearer tokens, CSRF tokens, and personal payloads. For lab reports, record only method, route, origin, cookie/header **presence**, preflight vs. actual, status, counters, and conclusions. Redact all sensitive values in screenshots.

## 28. Applying the same matrix to Spring Security Reactive

Browsers enforce SOP/CORS, CSP, and cookie policies **regardless of whether the backend is Servlet or Reactive**. Therefore, the same `same.html`/`cross.html` pages and GET, simple POST, preflight, and token/side-effect tests remain valid when migrating the API to WebFlux.

However, the server-side APIs must change:

| Spring Security Servlet in lab | Spring Security WebFlux equivalent |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `CsrfFilter` | `CsrfWebFilter` |
| `CsrfTokenRepository` | `ServerCsrfTokenRepository` |
| `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| `CookieCsrfTokenRepository` | `CookieServerCsrfTokenRepository` |
| `CsrfTokenRequestHandler` | `ServerCsrfTokenRequestHandler` |
| `HttpServletRequest` | `ServerWebExchange` |
| `MockMvc` | `WebTestClient` |

In WebFlux, the observation filter must be built with **`WebFilter`/`ServerWebExchange`** rather than copying Servlet's `OncePerRequestFilter` or `@Order` verbatim. Arrival counters can update at an appropriate point in the reactive web filter chain ahead of security web filters, after verifying actual filter ordering.

A reactive controller issuing CSRF tokens typically handles `Mono<CsrfToken>` / deferred tokens per WebFlux conventions rather than Servlet's `@RequestAttribute("_csrf") CsrfToken`. When switching stacks, verify the token actually materializes and cookies/sessions work properly in the browser.

**The browser-level questions remain unchanged:**

- Was an OPTIONS preflight sent? Was an actual POST sent?
- Did the controller or server filter receive the request?
- Without CORS permission on the response, could JavaScript read status/body?
- Did the browser send the matching cookie/session?
- Did the unsafe request carry a valid token, and did data change?

Different class names across the two stacks **do not change CORS semantics**: blocking response reads differs from blocking actual requests at preflight, and both differ from CSRF/authorization.

## 29. Hands-on exercises with clear PASS criteria

### Exercise A — GET processed by server yet blocked from JavaScript

From `localhost:8081`, click GET `/lab/no-cors/ping` and measure `noCorsGetSeen` before/after on the same-origin page.

**PASS:** the actual GET appears in Network, the counter increments, `fetch()` rejects, and the response lacks ACAO for the source origin. Explain why `TypeError` is not an HTTP status.

### Exercise B — Switch to `mode:"no-cors"`

Call the same endpoint with `mode:"no-cors"`. Inspect `response.type` and `response.status`.

**PASS:** the response is `opaque`, JavaScript cannot read real body/status, and the server still counts the GET. Explain why `status:0` is not HTTP 0 and why `no-cors` cannot "fix" reading JSON.

### Exercise C — Simple POST vs. preflight POST

Check initial counters from the same-origin inspector; from the cross-origin page, send a `URLSearchParams` POST and a JSON POST to `/lab/no-cors/change`.

**PASS:** the simple POST increments `noCorsPostArrivals` without incrementing `noCorsChanges`; the JSON POST records a preflight while actual POST arrivals stay flat if blocked by CORS. Do not blame CORS preflight for a simple POST's `403`, since simple POSTs have no preflight.

### Exercise D — One `403` is readable, another `403` is not

Test `/lab/allowed/change` with JSON and **no** token, then `/lab/no-cors/change` with a simple POST.

**PASS:** the actual POST on the allowed route is rejected by `CsrfFilter` with a `403` status readable by the frontend; on the no-CORS route, the browser rejects and hides the status from script even though the server returned `403`.

### Exercise E — Valid token does not grant CORS permission

In the lab, bootstrap a CSRF token via the allowed origin, then send that token to the no-CORS endpoint using a request requiring preflight.

**PASS:** recognize that a valid token **does not let the browser bypass CORS preflight** on a route without CORS config. Never treat CSRF tokens as a mechanism for granting arbitrary origins read access.

### Exercise F — Allowed CORS does not grant business authorization

From `localhost:8081`, bootstrap a token, try a tokenless POST, then try a POST with token and cookie/session.

**PASS:** the tokenless call returns a readable `403`; the valid token passes CSRF and increments `allowedChanges`. Also note why production still requires authentication and authorization.

### Exercise G — Origin not on the allow-list

Open `127.0.0.1:8081/cross.html` and call GET `/lab/allowed/ping`; compare against GET `/lab/no-cors/ping` from the same page.

**PASS:** recognize that on the allowed route, the disallowed origin is rejected by the CORS filter **before the controller**; on the no-policy route, the simple GET reaches the controller yet the browser blocks reading. Never conflate the two into "CORS always only blocks reading."

### Exercise H — Cookie `SameSite` and `credentials`

Fetch a token on an allowed origin using `include`, then switch the POST to `omit` and `same-origin` in a cross-origin call.

**PASS:** observe that omitting credentials prevents sending the session cookie, causing CSRF rejection even though the client holds the token. Distinguish cookie errors from ACAO errors.

### Exercise I — CSP blocks before any CORS check

On a separate copy of the test page, add CSP `connect-src 'self'` with a valid script source, then call the cross-origin API.

**PASS:** Console logs a CSP violation, and the backend sees no actual request for the blocked call—unlike the no-CORS GET that reached the backend while the browser hid the response.

### Exercise J — Reproducing with an HTTP client

Send a curl GET with an arbitrary `Origin` and observe HTTP 200/JSON from the ACAO-less endpoint.

**PASS:** explain why curl reading JSON does not prove JavaScript on a cross-origin page can read it; use page-level Fetch to test SOP/CORS.

## 30. Self-check questions

1. If `fetch()` rejects with `TypeError`, can you conclude the server never received the request?
2. How does a simple cross-origin GET differ from a preflighted JSON POST in deciding whether the actual request is sent?
3. Why can't you read `response.status` inside the `catch` block of a CORS-blocked `fetch()`?
4. How does HTTP `403` on OPTIONS differ from HTTP `403` on the actual POST regarding whether the controller could run?
5. Why is `Access-Control-Allow-Origin` on the **actual response** still essential after a passing preflight?
6. Besides a matching ACAO origin, what else does CORS need for `credentials:"include"`?
7. Why is `Access-Control-Allow-Origin: *` incompatible with credentialed requests?
8. Why does `mode:"no-cors"` typically return an opaque response with status `0`?
9. Can `Access-Control-Expose-Headers` allow JS to read `Set-Cookie`?
10. In this lab, what does `noCorsGetSeen` prove differently from `noCorsPostArrivals`?
11. When `noCorsPreflightArrivals` rises while `noCorsPostArrivals` stays flat, what is the valid conclusion?
12. If a tokenless simple POST reaches the server yet JavaScript cannot read the response, did the controller change state?
13. Why does `CsrfFilter` remain vital even when CORS enforces an origin allow-list?
14. Why do `SameSite=Lax` and `credentials:"include"` not make two origins same-origin?
15. A token was issued on GET yet POST still returns `403`: how do you check cookies and raw/masked tokens?
16. Can MockMvc prove a browser's Fetch API is blocked from reading by SOP?
17. Why does Playwright `context.request` reading a response not prove page JavaScript can read it too?
18. At which step can an origin omitted from a route's CORS allow-list be rejected?
19. Why can CSP `connect-src` trigger a `TypeError` even when server CORS config is right?
20. Which adjustments are required when porting the Servlet lab to WebFlux?
21. Why shouldn't a client automatically retry a non-idempotent POST after the browser fails to read the response?
22. What evidence suffices to prove a simple POST was sent yet produced zero side effects?

## 31. Acceptance checklist for CORS send/read testing

| Criterion | Passing condition |
| --- | --- |
| Environment | Isolated local/HTTPS test only; never target unowned systems |
| Source/target origins | Scheme, hostname, and port recorded explicitly |
| Same-site | Port differences not confused with cross-site or cookie scope |
| Request classification | Simple GET, simple POST, JSON/custom-header POST, and HTML form distinguished |
| Network | Correct OPTIONS and actual GET/POST inspected, accounting for redirects/cache |
| CORS preflight | Origin, requested method/headers, and preflight response verified |
| Actual request | Server-side arrival evidence collected, not guessed from Console |
| CORS actual response | ACAO, ACAC, exposed headers valid and free of duplicates/mismatches |
| Browser read access | Tested via `fetch()` inside a page on the target origin |
| Opaque responses | `status:0` never misreported as a real HTTP status |
| No-CORS GET | Controller ran while cross-origin script was blocked from reading |
| No-CORS simple POST | Actual POST reached server, CSRF blocked it, no side effect occurred |
| No-CORS JSON POST | Failed OPTIONS prevented actual POST from arriving |
| Allowed POST missing token | CORS succeeded, HTTP 403 CSRF clearly visible |
| Allowed POST with token | Valid CSRF and session; controller executed |
| Cookies | Session cookie verified on actual POST; values never logged |
| CSP/TLS | CSP, mixed content, and HSTS not confused with CORS |
| Authorization | Passing CORS never equated with user authorization |
| Reverse proxy | Internal app headers distinguished from final browser-received response |
| Automated tests | MockMvc for server, Playwright page for browser, counters for arrivals |
| Repeatability | Clean browser context; preflight cache and parallel counter races controlled |
| Safe reporting | No tokens, session IDs, Authorization, or unredacted HARs shared |
| Reactive | Under WebFlux, browser/HTTP criteria preserved while using Reactive server APIs |

**Remember:** **CORS has two separate effects to test: preflight can stop the browser from sending the actual request, whereas CORS checks on the response can stop JavaScript from reading an already-sent request's result.** A simple cross-origin GET or POST can reach Spring Security even when `fetch()` throws `TypeError`; conversely, a JSON POST with a failed preflight may never send an actual POST at all. Trace **OPTIONS → actual request → CORS/CSRF filters → response headers → JavaScript readability → counters/side effects**. Only that full evidence chain supports accurate diagnosis while preserving CSRF, CORS, cookie, CSP, HSTS, and session defenses.
