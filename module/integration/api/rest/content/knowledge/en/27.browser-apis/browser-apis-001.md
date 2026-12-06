# Same-Origin Policy and the Components That Form an Origin

## 1. The Problem: The API Returns 200, Yet JavaScript Still Cannot Read It

A frontend application at `https://app.example.test` needs to call a REST API at `https://api.example.test`. The server returns JSON successfully when tested with Java `HttpClient` or `curl`, but the browser reports a **CORS** error. The reason is not necessarily a broken endpoint: browsers enforce an **origin security model**, and JavaScript is restricted from accessing content from a different origin.

The **Same-Origin Policy (SOP)** is a core security principle that restricts how code running in one origin interacts with documents and data from another origin. It reduces the risk of a malicious page reading private data from a site where the user is logged in. SOP has standardized exceptions, such as embedding certain resources or accessing HTTP responses explicitly permitted by the server via **CORS (Cross-Origin Resource Sharing)**.

In the **INTEGRATION_API_REST** module, understanding origins is a prerequisite for designing URIs, HTTP headers/statuses, API contracts, authentication, CSRF, CORS, cookies, caching, and Java/Spring tests. This lesson focuses on **origins and their implications for browser APIs**, without equating SOP to "every cross-domain HTTP request is forbidden."

After this lesson, learners will be able to:

1. Compute an origin accurately from **scheme, host, and port** and distinguish an origin from a URL, site, domain, and path.
2. Explain which parts of the DOM, `fetch`, iframes, and storage are blocked by SOP, and which parts can still send requests or embed resources.
3. Understand CORS, preflight requests, credentials, and HTTP headers on both sides.
4. Recognize **opaque origins**, sandboxing, `postMessage`, and trust boundaries.
5. Configure Spring MVC/Spring Security for browser frontends without confusing CORS with authentication/authorization or CSRF.
6. Test in real browsers as well as with `MockMvc`/HTTP clients, including rejection scenarios.

> **Important Rule:** **CORS is not an authentication, authorization, or CSRF protection mechanism.** It tells the browser which *origin's* JavaScript may read the response. The server must still verify tokens/sessions, scopes, per-resource permissions, and access boundaries.

## 2. What Forms an Origin?

For a typical HTTP(S) URL, an origin is the tuple:

~~~text
origin = (scheme, host, effective port)

https://api.example.test:8443/v1/orders?limit=20#summary
└https┘ └──api.example.test──┘ └8443┘
 scheme            host           port
~~~

- **Scheme (protocol):** `http` differs from `https`. Upgrading from HTTP to HTTPS **changes the origin**.
- **Host:** the domain name or IP address after the URL is parsed/canonicalized. `app.example.test` differs from `api.example.test`; `localhost` differs from `127.0.0.1`.
- **Effective port:** the explicit port or the scheme's default port; `https` defaults to **443**, and `http` defaults to **80**.

**The URL's path, query string, fragment, and userinfo are not components of the origin.** Changing `/orders` to `/admin` does not create a new SOP security boundary. Browsers use the web platform's origin algorithm; you should not compare origins by extracting host strings manually.

### 2.1. Origin Comparison Table

Taking `https://app.example.test/dashboard` as the base URL:

| URL Under Consideration | Same Origin? | Why? |
|---|---|---|
| `https://app.example.test/orders` | **Yes** | Same scheme, host, and port |
| `https://app.example.test:443/v1` | **Yes** | 443 is the default HTTPS port |
| `https://APP.example.test/path?q=1` | **Yes** | Hostname is normalized case-insensitively |
| `http://app.example.test/dashboard` | **No** | HTTP scheme differs from HTTPS |
| `https://app.example.test:8443/` | **No** | Port 8443 differs from 443 |
| `https://api.example.test/` | **No** | Different host even under the same parent domain |
| `https://example.test/` | **No** | Root host differs from subdomain |
| `https://localhost:443/` | **No** | Different host |
| `https://127.0.0.1/` | **No** | Different host |

**Port normalization** matters: `https://app.example.test` and `https://app.example.test:443` have the same origin. However, `http://app.example.test:443` is still different because the scheme is `http`. An origin is not determined by comparing "same backend IP," "same company," or "same TLS certificate."

### 2.2. Testing Directly in JavaScript

~~~javascript
const base = new URL("https://app.example.test/dashboard");
const other = new URL("https://api.example.test/v1/orders");

console.log(base.origin);  // "https://app.example.test"
console.log(other.origin); // "https://api.example.test"
console.log(base.origin === other.origin); // false

const defaultPort = new URL("https://app.example.test:443/a");
console.log(defaultPort.origin === base.origin); // true

const differentPath = new URL("https://app.example.test/admin");
console.log(differentPath.origin === base.origin); // true
~~~

For live documents, `window.location.origin` reflects the serialized origin when available. **Do not use `split("/")` or custom regexes** to infer an origin: URL parsing also involves default ports, IPv6, Unicode hostnames, escaped characters, and scheme types. Some sources do not have a tuple-based origin, which is explained in section 4.

### 2.3. Origin Is Not Synonymous with Site

**Origin** matches scheme + host + port exactly. **Site** in many modern cookie/browser mechanisms is based on *schemeful site*: the scheme together with the *registrable domain* (derived from the Public Suffix List), or the host according to special rules when there is no registrable domain.

~~~text
https://app.example.test    ┐
https://api.example.test    ├  Different origins, but same site under schemeful site
https://shop.example.test   ┘

https://news.other.test         Different site
http://app.example.test        Different schemeful site from HTTPS
~~~

Therefore, **same-site does not mean same-origin**. Cookies with `SameSite=Lax` or `SameSite=Strict` evaluate *site* relationships and do not replace SOP/CORS. Two subdomains on the same site are still **cross-origin** when calling `fetch`, and reading a cross-origin response still requires satisfying CORS.

Furthermore, a cookie with `Domain=.example.test` can be sent to multiple subdomains under cookie rules; `Path=/app` **is not a security boundary** for isolating JavaScript on the same origin. In contrast, `localStorage` is partitioned primarily by origin (browsers may also apply additional storage partitioning). Do not assume cookie access and DOM read permissions always share the same boundary.

## 3. What Does SOP Protect, and What Does It Not Prevent?

A page at `https://evil.example-other.test` can cause the browser to send certain requests to `https://bank.example.test`, yet it **cannot freely read** the HTML/JSON content or manipulate the DOM of the bank page. This is the distinction between **the ability to send a request** and **the ability to read a response**.

| Operation from Origin A to Origin B | Usually Allowed to Send/Embed? | Readable/Accessible via JavaScript? |
|---|---|---|
| `<img src="https://B/image.png">` | Yes, subject to resource policies | Cannot freely read pixels into an untainted canvas without CORS |
| Classic `<script src="https://B/lib.js">` | Yes, subject to CSP/MIME/policies | Script executes inside page A; no arbitrary access to read raw response like `fetch` |
| HTML form POST to B | Can send request/navigate | Page A cannot read the DOM of the response at origin B |
| `fetch("https://B/api")` | Can send, sometimes requires preflight | **Response is readable only when CORS permits** |
| `<iframe src="https://B/page">` | Can embed unless blocked by framing policy | Cannot directly read/modify iframe B's DOM |
| Accessing cross-origin `iframe.contentWindow.document` | Not a network request | **Blocked** by SOP |
| B's `localStorage` from page A | No | **Isolated by origin** |
| Navigating/redirecting to B | Generally allowed, subject to current restrictions | Does not grant cross-origin DOM read access |

SOP does not guarantee that **no signals whatsoever** cross origin boundaries: sizes, load timings, behavior of embedded resources, or certain restricted `Window` interfaces can create side channels. Policies such as **CSP, CORP, COEP, COOP, `frame-ancestors`, `X-Frame-Options`, and Fetch Metadata** provide additional protection for specific purposes; they do not redefine the origin tuple.

### 3.1. Cross-Origin Iframes and `postMessage`

Page A cannot access `iframe.contentWindow.document.body.innerText` of B. When two pages need to exchange data intentionally, use **`window.postMessage`**:

~~~javascript
// Parent page at https://app.example.test
const frame = document.querySelector("#partner-widget");
frame.contentWindow.postMessage(
  {type: "GET_SELECTION"},
  "https://widget.partner.test" // exact targetOrigin
);

window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.partner.test") return;
  if (event.source !== frame.contentWindow) return;
  if (event.data?.type !== "SELECTION") return;

  // Validate event.data schema before using it.
  renderSelection(event.data.value);
});
~~~

**Do not use `targetOrigin: "*"`** for sensitive data, do not only check `event.data.type` and trust any source, and do not send tokens over messages without a sound security/partner-identification design. `postMessage` **does not unconditionally bypass SOP**: it provides an intentional communication channel that requires verifying the origin, the sender (`source`), and the data shape.

## 4. Not Every Origin Is an HTTP(S) Tuple

In the web security model, certain documents have an **opaque origin**: an origin that does not match any other tuple-based origin and serializes to the string `"null"` in many contexts. Therefore, the "scheme + host + port" rule applies directly to **standard HTTP(S) URLs**, not to every document type.

| Case | What to Remember |
|---|---|
| `data:text/html,...` | Documents typically have their own **opaque origin** |
| `<iframe sandbox>` without `allow-same-origin` | The iframe is placed in an **opaque origin**, even if its URL points to the same host |
| `about:blank`, `about:srcdoc` | Typically **inherit the origin** of the creating/embedding document, except under sandboxing or special contexts |
| `blob:...` | Blob URLs typically carry the origin of the environment that created them; do not treat all blobs as public |
| `file://` | Origin behavior and file-read rules vary across browsers; do not rely on file URLs to test CORS |

Example of embedding untrusted content:

~~~html
<iframe
  src="https://widget.partner.test/embed"
  sandbox="allow-scripts"
  title="Partner widget">
</iframe>
~~~

Without `allow-same-origin`, the iframe document receives a sandboxed origin, restricting storage access and same-origin interaction. **Do not casually combine `allow-scripts` + `allow-same-origin` for same-origin documents you host**, because the embedded page could weaken the sandbox restrictions. For integration, prefer a dedicated hostname, an explicit sandbox configuration, and source-verified `postMessage`.

**`Origin: null`** can appear on requests from opaque origins; do not blindly respond with `Access-Control-Allow-Origin: null` for arbitrary callers. Many distinct sources serialize to `"null"`, so treating that value as a *safe allowlist entry* is a mistake.

## 5. From SOP to the Fetch API: Being Able to Send Does Not Mean Being Able to Read

Suppose JavaScript runs at `https://app.example.test`:

~~~javascript
const response = await fetch(
  "https://api.example.test/api/orders/ord-741",
  {method: "GET"}
);

if (!response.ok) throw new Error("HTTP " + response.status);
const order = await response.json();
console.log(order);
~~~

This is a **cross-origin** call. The server may receive the `GET` and even return `200` JSON, yet the browser still refuses to let JS read it if the response lacks appropriate CORS headers. The JavaScript error typically surfaces as a **Fetch `TypeError` / network error**, **without exposing an HTTP 403 status to JS** solely due to a CORS failure. DevTools Network may show the request/response for debugging, but that does not prove script code can read them.

### 5.1. Request Mode and Response Type

| Setting | Practical Meaning |
|---|---|
| `mode: "cors"` | Common mode for cross-origin `fetch`: the browser enforces CORS and returns a readable response if valid |
| `mode: "same-origin"` | Prevents Fetch from sending cross-origin requests |
| `mode: "no-cors"` | Only allows restricted requests; cross-origin responses are typically **opaque**, so status/headers/body cannot be read |
| `credentials: "same-origin"` | Fetch default: ambient credentials are sent only for same-origin requests |
| `credentials: "include"` | Allows sending/receiving credentials per cookie/browser rules; requires a CORS credentials policy when cross-origin |
| `credentials: "omit"` | Does not send ambient credentials via Fetch's credential mechanism; tokens placed explicitly in headers must follow the API contract |

**Do not use `mode: "no-cors"` as a trick to "fix CORS errors."** The call may go out, but an opaque response cannot call `response.json()`, check status `200`/`409`, or read `Location`; this approach is unsuitable for REST API SDKs that require error handling.

### 5.2. CORS Is the Server Permitting Reads, Not Permitting API Calls

When a browser sends a cross-origin request with an `Origin` header, the server can respond:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"id":"ord-741","status":"CONFIRMED"}
~~~

When the caller's origin matches **`Access-Control-Allow-Origin`** and the associated CORS conditions, the browser lets JavaScript read the body. If the server omits this header, JS is blocked from reading **even though the server returned 200**. For privileged requests, the API must still validate the token and check tenant/order ACLs; CORS headers do not automatically grant permissions.

**Do not send `Access-Control-Allow-Origin` from the JavaScript client**: it is a **server-controlled response header**. `Origin` is also managed by the browser; the API must not treat `Origin` as a credential because native clients can spoof or omit it.

## 6. CORS Preflight: Why Does the Browser Send OPTIONS Before POST?

Not every cross-origin request triggers a preflight. Requests that only use **CORS-safelisted methods/headers** can be sent immediately, after which the browser inspects the response to decide whether JS may read it. Other requests require an **`OPTIONS` preflight** to ask the server beforehand.

For example, a JSON `POST` with `Authorization: Bearer ...` requires a preflight because **`Content-Type: application/json`** is not in the safelisted `Content-Type` values and **`Authorization`** is not a safelisted request header.

### 6.1. HTTP Sequence for Preparing and Sending the Actual Request

~~~mermaid
sequenceDiagram
    participant B as Browser at app.example.test
    participant A as REST API at api.example.test
    B->>A: OPTIONS /api/orders (Origin, Access-Control-Request-Method/Headers)
    A-->>B: 200/204 + Access-Control-Allow-Origin/Methods/Headers
    B->>A: POST /api/orders + JSON + Authorization
    A-->>B: 201 + Location + CORS headers
    Note over B: JS reads the response only if CORS is valid
~~~

Preflight precedes the actual request and **is not a request to create the resource**. A preflight must not execute the `POST`, write to the database, or require the actual request's bearer token to make business authorization decisions. If a preflight is blocked with `401` by Spring Security before CORS runs, the browser will not send the `POST` as intended.

**Preflight request:**

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type,idempotency-key
~~~

**Example preflight response:**

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Authorization, Content-Type, Idempotency-Key
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

**Actual request**, sent only after a valid preflight:

~~~http
POST /api/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: intent-741

{"customerId":"cus-17","items":[{"sku":"BOOK-01","quantity":2}]}
~~~

**Actual response** also needs CORS headers if the client needs to read it:

~~~http
HTTP/1.1 201 Created
Location: /api/orders/ord-741
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Location
Vary: Origin
Cache-Control: no-store

{"id":"ord-741","status":"PENDING_PAYMENT"}
~~~

Note **`Idempotency-Key`** in the preflight: because it is a custom request header, it appears in `Access-Control-Request-Headers` and must be accepted by the server via `Access-Control-Allow-Headers`; if omitted, the browser will not send the `POST`. The list of requested headers is generated automatically by the browser from the headers JavaScript sets.

`Access-Control-Expose-Headers` is needed if JS wants to read `Location` or `ETag`: these are not CORS-safelisted response headers exposed by default. Do not confuse **exposing** (letting JS read response headers) with **allowing headers** (allowing the request to send headers).

### 6.2. Only Requests Meeting the Safelist Avoid Preflight

CORS-safelisted methods are **GET, HEAD, and POST**; headers and values must also meet safelist constraints (for instance, `Content-Type` belonging to `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain`, along with other conditions). A JSON `POST` or adding an `Authorization` header typically triggers a preflight. A `GET` with a custom `X-Client-Version` header can also trigger a preflight, even though the method is `GET`.

**Avoiding preflight is not an absolute security goal.** Do not change a JSON `Content-Type` to `text/plain` just to dodge `OPTIONS` and break the contract. Preflight caching via `Access-Control-Max-Age` helps reduce `OPTIONS` round trips, though it remains subject to browser limits; preflight caching does not replace HTTP caching of `GET` responses.

## 7. Credentials, Cookies, and Caching: Proper CORS Does Not Automatically Make an API Safe

### 7.1. Two Common Browser Authentication Patterns

**Approach A — Bearer token placed explicitly in the `Authorization` header:**

~~~javascript
const accessToken = await acquireAccessTokenSecurely();
const response = await fetch("https://api.example.test/api/orders", {
  method: "POST",
  mode: "cors",
  credentials: "omit",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Content-Type": "application/json",
    "Idempotency-Key": intentKey
  },
  body: JSON.stringify(orderInput)
});

if (!response.ok) {
  // Status/body are readable only if CORS permits the response.
  throw new Error("API HTTP " + response.status);
}
const location = response.headers.get("Location");
const created = await response.json();
~~~

This is a fragment: it requires a secure way to acquire the token, `intentKey` generated/stored per **single user intent**, validated `orderInput`, and server-side `Idempotency-Key` support. The `Authorization` header triggers a preflight; never hard-code access tokens into scripts, URLs, or logs. `Location` is readable only if the server exposes that header in CORS.

**Approach B — Session cookie sent automatically by the browser:**

~~~javascript
const response = await fetch("https://api.example.test/api/me", {
  credentials: "include"
});
~~~

For cross-origin requests with credentials, the server must return a specific origin and allow credentials:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Do not use `Access-Control-Allow-Origin: *` together with `Access-Control-Allow-Credentials: true`** on responses requiring credentials; browsers reject that pair. Do not reflect every client-sent `Origin` into `Allow-Origin` when credentials are enabled. Maintain an exact **trusted origin allowlist**, not a fragile check like `endsWith("example.test")`.

Note that `credentials: "include"` **does not force the browser to send cookies** if cookies are blocked by `Domain`/`Path`/`Secure`/`SameSite`, third-party cookie policies, or storage partitioning. For cross-*site* cookies, `SameSite=None; Secure` is often needed yet still does not guarantee third-party cookies are allowed. For two subdomains on the same schemeful site, `SameSite` and CORS remain **two separate mechanisms**.

### 7.2. Cookies Are Not JavaScript Boundaries by Path or Domain

- **`HttpOnly`** restricts JavaScript from reading cookie values, yet the browser can still **send** the cookie on matching requests. `HttpOnly` **does not prevent CSRF on its own**.
- **`Secure`** requires transmitting the cookie over an appropriate secure connection; it does not replace server authentication or access control.
- **`SameSite`** restricts cookie transmission by site relationship; it does not determine same-origin.
- **`Domain`** can cause a cookie to be sent to multiple subdomains; host-only cookies restrict the host more tightly. Use prefixes like `__Host-` when the cookie policy permits to reduce misconfiguration risk.
- **`Path`** is a cookie-sending condition, **not secret isolation** between scripts running in the same origin.

Do not store access tokens or refresh tokens in browser storage carelessly. JavaScript on the same origin can be compromised by **XSS**; evaluate token/session architecture, CSP, `HttpOnly` cookies, and token rotation strategies according to your threat model.

### 7.3. Vary, Preflight Cache, and Private Responses

If the server returns different `Access-Control-Allow-Origin` values depending on `Origin`, **`Vary: Origin`** is required so intermediate caches do not mistakenly reuse responses. For **preflights** whose decisions vary by `Access-Control-Request-Method` or `Access-Control-Request-Headers`, consider `Vary` on those corresponding headers.

`Access-Control-Max-Age` controls **caching of the preflight result** within browser limits; it is **not** equivalent to `Cache-Control: max-age=...` on JSON responses. For private orders or sensitive data, `Cache-Control: no-store` may be appropriate; CORS headers do not replace private caching policies.

Even when the response is **401/403/409**, the frontend still needs valid CORS headers to read error codes or Problem Details. If CORS is added only to `200` responses, the UI tends to report a generic "network error" on business errors, obscuring the real status.

For **`401 Unauthorized`** on bearer-token APIs, the server should also preserve the **`WWW-Authenticate: Bearer`** header (and appropriate parameters for the scenario). Having CORS allow JS to read a `401` does **not** mean JavaScript sees secret tokens; it simply lets the client recognize that authentication or token refresh is required according to policy.

## 8. CORS, CSRF, and Resource Authorization Are Three Distinct Problems

**CORS** primarily controls whether cross-origin JavaScript may **read the response**. It **does not guarantee that state-changing requests cannot reach the server**. For instance, an HTML form can send a `POST` with a supported `Content-Type` without a CORS preflight, and eligible cookies may tag along. If the endpoint uses **cookie authentication**, a malicious page can attempt to submit requests on the user's behalf: that is **CSRF (Cross-Site Request Forgery)**.

A cookie/session design should combine:

1. A **CSRF token** or equivalent anti-CSRF mechanism aligned with Spring Security's architecture.
2. Appropriate **`SameSite`**, `Secure`/`HttpOnly` cookie attributes, and session policy.
3. Checking `Origin`/`Referer` on sensitive actions where appropriate; **Fetch Metadata headers** such as `Sec-Fetch-Site` can strengthen defense in depth.
4. Authentication, **object/tenant-level authorization**, DTO validation, and transactional/anti-replay controls.

**`SameSite` does not cover every case:** two origins on the same site can still have different trust levels (e.g., a compromised subdomain). If an API accepts cookies, **do not disable CSRF simply because CORS is configured**.

For pure bearer-token APIs **where the client explicitly attaches the token to the `Authorization` header**, without automatically sent auth cookies, the CSRF risk profile differs significantly; disabling CSRF tokens may be chosen **after verifying the actual authentication model**. However, endpoints remain exposed to XSS, token theft, missing scopes, or **BOLA/IDOR**; CORS does not solve those vulnerabilities.

**Object-level authorization:** a valid CORS response for `https://app.example.test` does not authorize user A to read tenant B's `/api/orders/{id}`. The server must check the JWT/session/issuer/audience, scopes, tenant, and owner; if unauthorized, return **403/404 per policy**, rather than granting access based on `Origin`.

### 8.1. Cases Where CORS Does Not Apply Directly Like Fetch

- **Java `HttpClient`, `curl`, Postman, and backend-to-backend HTTP:** do not enforce browser CORS; clients can read responses if the network/server allows. Therefore, CORS **cannot serve as API access control**.
- **WebSocket:** handshakes and `Origin` follow their own rules and do not rely on Fetch CORS preflights; the server must **verify `Origin`/authentication** and per-message/room permissions.
- **Server-side request forwarding:** a proxy can reach upstreams that JS cannot; the proxy must authenticate callers, prevent SSRF, restrict destinations, and enforce data policies.
- **Same-origin reverse proxy:** serving frontend and API under the same scheme/host/port often removes the need for CORS, but it does not bypass authentication, CSRF, or resource permissions.

Never open `*` to all credentialed requests or deploy an unrestricted proxy capable of calling arbitrary URLs just because CORS feels inconvenient to configure.

## 9. Spring MVC and Spring Security: Intentional CORS Configuration

Suppose frontend `https://app.example.test` calls API `https://api.example.test` using a **bearer `Authorization` header**, without session cookies. The following illustrates a modern Spring Boot/Spring Security setup:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ApiCorsSecurityConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.test"));
        cors.setAllowedMethods(List.of("GET", "POST", "PATCH", "OPTIONS"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "Idempotency-Key", "If-Match"));
        cors.setExposedHeaders(List.of("Location", "ETag"));
        cors.setAllowCredentials(false); // Sample API does not use ambient cookies
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain security(HttpSecurity http) throws Exception {
        http
            .cors(Customizer.withDefaults())
            // Only for stateless bearer model; DO NOT apply if
            // the backend still uses cookies/sessions for authentication.
            .csrf(csrf -> csrf.disable())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.create")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

**Conditions of this example:**

- Spring Web, Spring Security, and OAuth2 Resource Server dependencies must match the Boot version; configure `JwtDecoder` to verify **signature, issuer, expiry, and audience**. The snippet above **does not configure** the token source on its own.
- CORS is integrated into **`SecurityFilterChain`**, allowing preflight handling **before** checking the actual request's bearer token. **Do not require `Authorization` on `OPTIONS` preflights** and do not disable all security for every `OPTIONS` across every origin.
- Only `https://app.example.test` is allowed to read cross-origin responses via CORS. Other origins can still call the API from non-browser clients, but **they cannot bypass authorization**.
- **`allowCredentials(false)`** fits the bearer-header model without ambient credentials; if using cookies, you must choose **a different configuration** with real credentials and CSRF protection. Never merely flip the flag to `true`.
- Path/method names and scopes are **illustrative contracts** that should match OpenAPI. For `PATCH` requests, add the corresponding authorization/CSRF/`If-Match` rules; this example denies `PATCH` by default.

### 9.1. Controllers Still Must Check Resource Permissions

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record OrderView(String id, String status, long totalAmount) {}
interface OrdersService {
    // Must filter by verified principal's tenant + owner.
    OrderView findVisible(String id, String subject, String tenant);
}

@RestController
@RequestMapping("/api/orders")
class OrdersController {
    private final OrdersService service;
    OrdersController(OrdersService service) { this.service = service; }

    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {
        String tenant = jwt.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new org.springframework.security.access.AccessDeniedException(
                "Missing tenant");
        }
        OrderView order = service.findVisible(
            id, jwt.getSubject(), tenant);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(order);
    }
}
~~~

This is a **fragment**; it requires a real service, 404/403 handling, and tests; never return raw JWTs/PII in responses or logs. If the app subdomain suffers XSS, an allowlisted origin can be abused: therefore CORS **does not replace user and resource checks**. In general, separate CORS configurations by environment (dev/staging/prod) using an approved origin list rather than loose string matching or arbitrary request-supplied hosts.

## 10. Testing SOP/CORS Properly at Three Layers

### 10.1. Inspecting HTTP Headers with Command-Line Tools

To distinguish server errors from browser errors, inspect preflights with `curl`:

~~~bash
curl -i -X OPTIONS "https://api.example.test/api/orders" \
  -H "Origin: https://app.example.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: authorization,content-type,idempotency-key"
~~~

An allowed preflight is expected to return **2xx with appropriate `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`**. For disallowed origins, do not return headers granting access to that origin. Also verify `Vary` and preflight cache policies if a proxy/CDN sits in front.

**Important:** `curl` or Java `HttpClient` can set any `Origin` and read responses without enforcing SOP/CORS. Thus `curl` only verifies **server CORS headers**; **it does not prove real JavaScript can read the response**. Browser tests with two distinct origins are required.

### 10.2. MockMvc and Spring Security Test

Spring test fragment using `MockMvc`, the CORS/Security configuration from section 9, and the corresponding static imports:

~~~java
mockMvc.perform(options("/api/orders")
        .header("Origin", "https://app.example.test")
        .header("Access-Control-Request-Method", "POST")
        .header("Access-Control-Request-Headers",
                "authorization,content-type,idempotency-key"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Access-Control-Allow-Origin",
        "https://app.example.test"))
    .andExpect(header().string(
        "Access-Control-Allow-Methods",
        org.hamcrest.Matchers.containsString("POST")));

mockMvc.perform(options("/api/orders")
        .header("Origin", "https://untrusted.test")
        .header("Access-Control-Request-Method", "POST"))
    .andExpect(status().isForbidden());
~~~

This is a **test fragment**, not a complete class. Blocking unknown origins may depend on the Spring CORS processor/version; the core requirement is that **the browser does not receive `Access-Control-Allow-Origin` for a rejected origin**. Add an actual `GET` test with a mocked JWT and an allowed `Origin`, verifying CORS headers **and** `200` when the resource belongs to the tenant, or `403`/`404` when resource permission is lacking.

For an actual request without a JWT:

~~~java
mockMvc.perform(get("/api/orders/ord-741")
        .header("Origin", "https://app.example.test"))
    .andExpect(status().isUnauthorized())
    .andExpect(header().string(
        "Access-Control-Allow-Origin",
        "https://app.example.test"));
~~~

This test expects CORS headers to still be attached on **`401`** when the origin is allowlisted. If the test fails, examine the ordering of CORS/Security filters rather than making endpoints public. **Mocked JWTs in `MockMvc` do not prove real issuer/audience/signature verification**; dedicated security integration tests are needed.

### 10.3. Only Browser Integration Tests Prove SOP Is Enforced

Run frontend tests from **`https://app.example.test`** and an untrusted origin such as **`https://untrusted.test`** (in a test environment with proper DNS/TLS). Using Playwright/Selenium or DevTools:

1. From the allowed origin, call the API using `fetch` with contract headers; confirm `POST` triggers a preflight when custom headers are present, the body is readable, and `Location` is exposed properly.
2. From the disallowed origin, call the same API; confirm JavaScript **cannot read the response** when CORS permission is absent. Avoid assuming the request definitely never reached the server.
3. With credential mode `include`, verify `Access-Control-Allow-Credentials`, cookie policies, `SameSite`, and browser blocking in the target environment.
4. Create a cross-origin iframe; try accessing `contentWindow.document` and confirm SOP blocks it; then test `postMessage` with strict **`targetOrigin` and `event.origin`/`source`** checks.
5. With `mode: "no-cors"`, confirm the opaque response cannot read JSON or status, and do not treat it as a CORS fix.

**CORS testing does not replace authorization testing:** also send requests from Java/`curl` with user A's JWT attempting to read B's order to prove the service rejects it even without browser enforcement.

### 10.4. Error Testing Matrix

| Case | Expected Behavior |
|---|---|
| Same origin, different path | No CORS needed because origin is unchanged |
| Same site, different subdomain | Cross-origin: requires CORS if `fetch` needs to read the response |
| HTTPS → HTTP or different port | Cross-origin; also subject to mixed-content/TLS policies |
| Valid `OPTIONS` from allowlisted origin | Preflight handled without requiring the `POST`'s JWT |
| `OPTIONS` with non-allowlisted header | Permission denied; browser does not send the actual request in the CORS flow |
| `401`/`403` response from API for allowlisted origin | JS still reads status/problem details if CORS is valid |
| Unknown origin requesting credentials | Do not reflect `Origin`, do not grant `Allow-Credentials` |
| Different tenant with valid token | Service returns `403`/`404`, even when CORS allows the frontend origin |
| Cookie session and cross-site `POST` | CSRF/`SameSite`/`Origin` protections guard the operation |
| Sandboxed iframe with opaque origin | Do not automatically treat `Origin: null` as a trusted origin |
| `ETag`/`Location` needed by JS | Appropriate `Access-Control-Expose-Headers` present |

## 11. Design Traps and Diagnostics

**Trap 1 — "Postman works, browser errors, so the API must be broken."** Incorrect. Postman does not enforce SOP like a browser. Inspect the preflight request, response CORS headers, credentials mode, and console errors, and check server logs to see whether the actual request arrived.

**Trap 2 — "Two subdomains of the same company are same-origin."** Incorrect: `https://app.example.test` and `https://api.example.test` have different hosts, even though they may be same-site. They need CORS for JS to read cross-origin responses.

**Trap 3 — "Add `Access-Control-Allow-Origin: *` to the request."** CORS is determined by the **server response**. Using a wildcard with credentialed browser requests also fails and can leak data under a wrong policy.

**Trap 4 — "Use `no-cors` on `fetch` to bypass CORS."** The request may go out, but the response is opaque—you cannot read JSON, status, or headers. Frontend APIs need proper CORS or serving through a trusted same-origin proxy.

**Trap 5 — "CORS prevents CSRF, so CSRF can be disabled for cookie sessions."** Form-like state-changing requests can be sent without needing CORS to read responses. Session/cookie models require dedicated CSRF defenses.

**Trap 6 — "`Origin` is user identity."** `Origin` only describes the web source in a browser context, not a token; non-browser clients spoof it trivially. APIs still require authentication, object authorization, and rate limiting.

**Trap 7 — "Putting CORS only on controllers is enough."** Preflights can be blocked by auth filters before reaching controllers, and `401`/`403` errors may lack CORS headers. Ensure proper filter ordering and test both success and error responses.

**Trap 8 — "Putting the frontend at `/ui` and admin at `/admin` isolates them."** Path is not part of the origin. An XSS script on one path has broad capabilities across the same origin; consider separate hosts/origins, CSP, and sandboxing per your threat model.

## 12. Exercises and Guided Answers

**Exercise 1 — Compute the origin.** Compare `https://shop.example.test/products` with (a) `https://shop.example.test:443/cart`, (b) `http://shop.example.test/cart`, (c) `https://api.example.test/cart`, (d) `https://shop.example.test:8443/cart`. **Answer:** (a) same origin; (b) different scheme; (c) different host; (d) different port.

**Exercise 2 — Site vs. origin.** Frontend `https://app.example.test` uses `fetch` to call `https://api.example.test`; both belong to `example.test`. Is CORS required for JS to read the response? **Answer:** Yes, because different hosts mean different origins. `SameSite` cookies do not replace SOP.

**Exercise 3 — Preflight.** A JSON `POST` has `Authorization` and `Idempotency-Key`, but the server only allows `Content-Type`. **Answer:** The browser will block before sending `POST`; preflight must allow `authorization`, `content-type`, `idempotency-key`, as well as the appropriate method and origin.

**Exercise 4 — Cookies and wildcard.** Frontend calls `fetch` with `credentials: "include"`, and the server returns `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`. **Answer:** The browser refuses to let JS read the response; an explicit approved origin is needed, alongside CSRF protection and cookie policy checks.

**Exercise 5 — Opaque origin.** A sandboxed iframe sends a request with `Origin: null`; the backend allows `null` for all private APIs. **Answer:** Unsafe: many opaque-origin contexts serialize to `null`, which is not a trusted identity. Do not open ACLs based on this value.

**Exercise 6 — SOP does not grant authorization.** The API enables CORS for the right frontend, yet user A knows B's order ID and sends A's JWT. **Answer:** The server must still verify tenant/owner and reject it. CORS does not solve BOLA/IDOR.

**Exercise 7 — Cross-origin messages.** A parent receives `postMessage` and checks only `data.type === "PAYMENT_DONE"`. **Answer:** Must verify `event.origin`, `event.source`, payload validity, and business rules; avoid wildcard `targetOrigin` for sensitive content.

## 13. Operations Checklist and Conclusion

- [ ] Identify scheme, host, and port of each frontend/API; distinguish **same-origin** from **same-site**?
- [ ] Confirm which requests require CORS, which trigger preflight, and which request headers must be allowed?
- [ ] Allow only approved origins; never reflect arbitrary `Origin` values or allow `null`?
- [ ] With credentials, use an explicit `Allow-Origin`, proper `Allow-Credentials`, and cookie/session policies?
- [ ] Handle CORS preflights before bearer authentication; still enforce auth/ACL on actual requests?
- [ ] Configure `Access-Control-Expose-Headers` for `Location`/`ETag`, and proper `Vary`/`Cache-Control`?
- [ ] Enforce CSRF defenses for cookie authentication; never treat CORS as a CSRF shield?
- [ ] Verify origin, source, data shape, and trust boundaries for iframes/sandboxes/`postMessage`?
- [ ] Test with real browsers and `MockMvc`; use `curl` only to inspect HTTP headers?
- [ ] Negative tests verify tenant/owner/role enforcement and confirm `401`/`403` errors are not masked as "CORS errors"?

**Conclusion:** The origin of an HTTP(S) URL is determined by **scheme, host, and port**, not path or parent domain. The **Same-Origin Policy** restricts JavaScript from reading and interacting with cross-origin data, though it does not mean every cross-origin request is blocked. **CORS** grants conditional read permission declared by the server; meanwhile, **authentication, authorization, CSRF, cookie policies, and HTTP contracts** must be protected and tested independently.
