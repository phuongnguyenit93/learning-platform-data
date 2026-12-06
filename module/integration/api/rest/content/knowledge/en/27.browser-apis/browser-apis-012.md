# Diagnosing Why curl Succeeds Yet the Browser Fails

> **Chapter:** Browser APIs  
> **Module:** **INTEGRATION_API_REST** — learning REST API design grounded in resources, URIs, HTTP methods, and status codes with clear data contracts; practicing authentication, authorization, error handling, and testing with Java/Spring or equivalent stacks.
>
> **Central scenario:** The exact same REST API URL returns healthy results in `curl`, Postman, or backend tests, yet `fetch`/Axios in the browser errors out. Fixing it properly requires pinpointing whether the failure occurred in networking, browser policy, credential delivery, API server logic, or response handling.

## 1. Learning Outcomes and Running Example

After this lesson, learners will be able to:

1. Distinguish **origin**, **site**, same-origin policy, CORS, preflight, and API authentication, and explain why `curl` skips browser security checks.
2. Read DevTools **Console + Network** to verify whether requests hit the wire, whether `OPTIONS` preflight occurred, and whether responses arrived yet were blocked from reading.
3. Use `curl` to reproduce **preflight requests** and actual requests with an `Origin` header, verifying exact HTTP headers.
4. Diagnose cookies, `SameSite`, `Secure`, `credentials`, CSRF, login redirects, CSP, mixed content, TLS, and proxies.
5. Configure Spring Security CORS in the right order with exact origins, methods, and headers, and build tests/observability to avoid "fixing" issues by opening CORS too wide.

### 1.1. Same Endpoint, Two Different Outcomes

Suppose the frontend runs at:

```text
https://shop.example.test
```

And the backend REST API runs at:

```text
https://api.partner.test
```

From a terminal:

```bash
curl -i 'https://api.partner.test/api/orders' \
  -H 'Authorization: Bearer <test-access-token>' \
  -H 'Accept: application/json'
```

Output:

```http
HTTP/2 200
Content-Type: application/json

{"items":[{"id":"ord-1001","status":"PAID"}]}
```

Yet on the frontend:

```javascript
const response = await fetch("https://api.partner.test/api/orders", {
  headers: {
    Authorization: "Bearer " + accessToken,
    Accept: "application/json"
  }
});
const orders = await response.json();
```

The browser may report:

```text
Access to fetch at 'https://api.partner.test/api/orders'
from origin 'https://shop.example.test' has been blocked by CORS policy.
Response to preflight request doesn't pass access control check.
```

**Do not jump to conclusions that the API returned invalid JSON, the token expired, or the server crashed.** The browser may not have sent the actual `GET` at all because the preflight failed; `curl` sent `GET` directly and got `200`. Other errors produce similar symptoms with completely different root causes: unsent cookies, CSP blocks, login redirects, untrusted TLS, service-worker interference, or JavaScript parse errors.

### 1.2. First Questions to Ask

- What is the current page's **origin** (`scheme + host + port`)? What is the API URL's origin?
- Does DevTools show an `OPTIONS` entry? If so, what are its response status and headers?
- Does the **actual `GET`/`POST` request** appear? Did it send `Authorization`/`Cookie` as expected?
- What status (`200`/`204`/`302`/`401`/`403`/`500`) and CORS headers did the server return? Does Console report CORS, CSP, Mixed Content, or a JS error?
- Are there proxies/CDNs/gateways, redirects, cookie policies, or service workers in between?

**Goal of diagnosis:** pinpoint which component made the blocking decision and which layer owns the fix before altering configuration.

## 2. Foundations: Origin, Site, and Browser Boundaries

An **origin** is the tuple **scheme + host + port**. When port is omitted, browsers use the scheme's default port. Changing any piece creates a new origin:

| Open Page | Called API | Same Origin? | Explanation |
|---|---|---|---|
| `https://shop.example.test` | `https://shop.example.test/api/orders` | Yes | Same scheme, host, and port. |
| `https://shop.example.test` | `https://api.example.test/api/orders` | No | Different host even if same site under standard classification. |
| `http://localhost:5173` | `http://localhost:8080/api/orders` | No | Different port. |
| `http://localhost:5173` | `http://127.0.0.1:5173/api/orders` | No | Host `localhost` differs from `127.0.0.1`. |
| `https://shop.example.test` | `http://shop.example.test/api/orders` | No | Different scheme; may also be blocked as mixed content. |

**Site** applies specifically to `SameSite` cookies; in modern browsers, *schemeful same-site* considers scheme and registrable domain. Two subdomains are normally **cross-origin yet same-site**. CORS and `SameSite` solve **two separate problems**: one governs whether a frontend may read cross-origin responses, while the other governs whether cookies attach by site context.

### 2.1. What Is the Same-Origin Policy?

Browsers apply the Same-Origin Policy (SOP) to restrict scripts on one site from **reading** responses from another origin unless that origin grants permission. This protects user information held by the browser, such as session cookies for another site.

CORS (*Cross-Origin Resource Sharing*) is the mechanism by which **the server informs the browser when cross-origin JavaScript may read a response**. A server can return `200`, yet the browser withholds the data from JavaScript because CORS headers fail validation.

`curl` is a plain HTTP client: it has no "open website" context for SOP, runs no CORS enforcement, and does not auto-generate Fetch preflights. Running `curl -H 'Origin: ...'` only **inspects what headers the server returns**—it does not turn `curl` into an SOP-enforcing browser.

### 2.2. CORS Is Neither Authentication Nor Anti-CSRF

- `Access-Control-Allow-Origin` does not prove the caller is an authorized website. Browsers supply `Origin` in web contexts, yet non-browser clients can fabricate that header arbitrarily.
- Even when CORS stops JS from reading responses, certain cross-origin requests can still **be sent** to the server. Thus CORS does not replace authentication, authorization, CSRF tokens, `SameSite`, or per-resource access checks.
- Never let the browser decide permissions via client-sent fields (`userId`, `tenantId`). REST APIs must still validate access tokens/sessions and check scopes, owner, and tenant server-side.
- If a cookie/session API performs state-changing actions, design **CSRF protection**; CORS configuration is only one architectural layer.

## 3. Preflight Flow: Why Did GET Never Reach the Controller?

Browsers sometimes send a **CORS preflight** before the actual request: an `OPTIONS` probe asking whether the planned method and headers are allowed.

Common triggers for preflight:

- Sending an `Authorization` header.
- Adding custom headers like `X-Request-ID`.
- `POST` with `Content-Type: application/json`.
- Using methods such as `PUT`, `PATCH`, or `DELETE`.

Not **every cross-origin request** preflights. A `GET` using only CORS-safelisted headers, or a `POST` meeting "simple request" criteria, can be sent directly; **its response must still satisfy CORS** for JavaScript to read it. Specific limits come from the Fetch Standard.

### 3.1. Browser-Generated Preflight

For the example `GET` carrying `Authorization`, the browser sends first:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.partner.test
Origin: https://shop.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

Per the standard model, preflights do not carry the actual request's access token or cookies. A config demanding `Authorization` on **every `OPTIONS`** can cause preflight to fail with `401` before `GET` ever happens.

Example successful response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type, X-Request-ID
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Once preflight passes, the browser can send the actual request:

```http
GET /api/orders HTTP/1.1
Host: api.partner.test
Origin: https://shop.example.test
Authorization: Bearer <test-access-token>
Accept: application/json
```

The actual response also needs proper headers:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Vary: Origin
Content-Type: application/json

{"items":[{"id":"ord-1001","status":"PAID"}]}
```

**Note:** when preflight applies, CORS runs two separate checks: (1) the `OPTIONS` response permits sending the request; (2) the **actual `GET`/`POST` response** permits scripts to read the payload. A passing preflight followed by a `GET` lacking `Access-Control-Allow-Origin` still produces a browser error.

### 3.2. Meaning of CORS Headers

| Header | Where Used? | Diagnostics |
|---|---|---|
| `Origin` | Sent by browser from calling page context. | Check **exact** scheme/host/port, especially localhost and staging. |
| `Access-Control-Request-Method` | Preflight request. | The actual method the browser wants to use. |
| `Access-Control-Request-Headers` | Preflight request. | Non-safelisted headers the actual request will send, e.g., `authorization,content-type`. |
| `Access-Control-Allow-Origin` | Preflight and actual response when CORS is needed. | Must allow the requesting origin per Fetch rules. |
| `Access-Control-Allow-Methods` | Preflight response. | Must permit the actual request's method. |
| `Access-Control-Allow-Headers` | Preflight response. | Must permit actual request headers, including `Authorization` for Bearer auth. |
| `Access-Control-Allow-Credentials: true` | Responses in cross-origin credentialed flows. | Needed when `fetch` sets `credentials: "include"`; never pair with `*` allow-origin. |
| `Access-Control-Expose-Headers` | Actual response. | Allows JS to read non-default response headers, e.g., `X-Request-ID`. |
| `Access-Control-Max-Age` | Preflight response. | Browser may cache preflight results within its own cap. |
| `Vary: Origin` | Responses whose allow-origin varies by origin. | Prevents shared caches/CDNs from serving another origin's CORS headers. |

For preflights that vary by method/headers, `Vary` may also need `Access-Control-Request-Method` and `Access-Control-Request-Headers` depending on how caches behave. Non-browser caches behave differently; verify directly through proxies/CDNs.

**Do not try to fix preflights by adding CORS headers to JavaScript requests:** `Access-Control-Allow-Origin` is a **response header** returned by the API. Browsers also control headers like `Origin`, `Host`, and `Cookie`; web apps cannot override them in `fetch` to bypass policy.

### 3.3. Typical CORS Failure Patterns

- `OPTIONS -> 401/403`: security middleware or API gateway blocks preflights.
- `OPTIONS -> 404/405`: router/gateway does not handle `OPTIONS`/CORS; `GET` may work via `curl`.
- `OPTIONS -> 301/302`: redirects to login, HTTP→HTTPS, or trailing slash; inspect endpoints and redirect rules. Avoid designs forcing preflights through redirects.
- `OPTIONS -> 204` missing `Access-Control-Allow-Headers: Authorization`: Bearer-header requests are disallowed.
- `Access-Control-Allow-Origin: *` paired with `credentials: "include"`: browser blocks script reads; requires exact origin and `Access-Control-Allow-Credentials: true`.
- `GET` returns `200` without CORS headers: browser called the API yet blocks script reads.
- API attaches CORS headers only to `200`, omitting `401`/`403`/`500`: browser masks backend errors behind CORS notices; fix filters/gateways so error paths use matching policies.

## 4. Diagnostic Workflow Starting in DevTools

**Start in a real browser** where the failure reproduces. Open DevTools (typically `F12`), select the **Network** tab, enable **Preserve log**, reload the page, filter `Fetch/XHR`, and locate the endpoint. Keep the **Console** tab visible for policy messages.

### Step 1 — Did Any Request Hit the Network?

- No request in Network, Console shows `Refused to connect ... Content Security Policy`: inspect the page's `connect-src` CSP. API-side CORS cannot override frontend CSP.
- Console shows `Mixed Content` when an HTTPS page calls an HTTP API: serve the API over HTTPS rather than weakening browser security.
- Console shows `net::ERR_CERT_AUTHORITY_INVALID`, `ERR_NAME_NOT_RESOLVED`, `ERR_CONNECTION_REFUSED`, or timeout: investigate TLS, DNS, proxy, VPN, firewall, or networking. `curl -k` succeeding does not mean browsers trust the certificate.
- `net::ERR_BLOCKED_BY_CLIENT`: likely an extension, device policy, or blocker; test in a clean environment before blaming CORS.
- Network shows responses served from `ServiceWorker` or `(disk cache)`: inspect service workers/caches before assuming the call hit the backend.

### Step 2 — Look for `OPTIONS`

If an `OPTIONS` entry appears, open **Headers**:

1. What are the **Request URL/`Origin`** and `Access-Control-Request-Method`/Headers?
2. Is the `OPTIONS` **Status** `204`/`200`, or `301`/`401`/`403`/`404`/`405`/`5xx`?
3. Do **Response headers** include the required `Access-Control-Allow-Origin`/Methods/Headers?
4. Did a reverse proxy, API gateway, CDN, WAF, or route config alter them?

If `OPTIONS` fails, **do not start debugging the `GET` controller**. Inspect the server/gateway CORS filter and security chain, because the actual request likely never reached the controller.

If **no `OPTIONS` appears**, it may be a simple CORS request, a cached preflight, or blocked earlier. Never infer "no `OPTIONS` means CORS is working."

### Step 3 — Inspect the Actual Request

On the actual `GET`/`POST`, check:

- Final URL after redirects, method, status, `Origin`, and actual sent headers.
- Was `Authorization` sent? Did the session `Cookie` attach? DevTools often explains why a cookie was excluded.
- Does response `Access-Control-Allow-Origin` match the real origin, and does the credentials policy align?
- Is the response body genuine JSON or a login HTML page returned after a `302`? Is `Content-Type` right?
- Did the API return `401` due to missing/expired tokens, or `403` due to scope/CSRF/authorization? With valid CORS, JavaScript can read statuses instead of masking everything as "Network Error."

**Debug security:** Never paste bearer tokens, session cookies, authorization codes, or personal data from DevTools into tickets/chats. Scrub secrets before sharing HAR captures.

### Step 4 — Separate Fetch Rejections from HTTP Errors

`fetch` **does not reject its Promise merely for HTTP `400`/`401`/`403`/`500`**. When the browser allows reading the response, `fetch` resolves to a `Response` with `ok === false`:

```javascript
async function loadOrders(accessToken) {
  try {
    const response = await fetch("https://api.partner.test/api/orders", {
      method: "GET",
      mode: "cors",
      headers: {
        Authorization: "Bearer " + accessToken,
        Accept: "application/json"
      }
    });

    if (!response.ok) {
      throw new Error("REST API returned HTTP " + response.status);
    }
    return await response.json();
  } catch (error) {
    // Could be CORS, TLS, network, or JSON parse error.
    // Use Network/Console to pinpoint instead of assuming "CORS error".
    console.error("Load orders failed:", error);
    throw error;
  }
}
```

Conversely, when CORS fails, `fetch` typically rejects with `TypeError: Failed to fetch` (message varies by browser) and JS **cannot access the blocked status or body**. If `response.json()` fails because the server returned HTML or malformed JSON, that is a payload/contract error rather than CORS.

### Step 5 — Pinpoint the Layer to Fix

```mermaid
flowchart TD
    A["curl OK, browser fails"] --> B{"Request in DevTools?"}
    B -->|No| C["Check CSP, mixed content, TLS, DNS, extensions, JS"]
    B -->|Yes| D{"OPTIONS present?"}
    D -->|Yes| E{"Preflight accepted?"}
    E -->|No| F["Fix CORS/OPTIONS in gateway, filter, security chain"]
    E -->|Yes| G["Inspect actual request"]
    D -->|No| G
    G --> H{"Response readable in JS?"}
    H -->|No| I["Check ACAO/ACAC on actual response, redirects, browser policy"]
    H -->|Yes| J{"HTTP status/JSON/cookie valid?"}
    J -->|No| K["Fix auth, CSRF, payload, API contract, client logic"]
    J -->|Yes| L["Check data handling and UI"]
```

Cases where DevTools shows the request yet the response is blocked can also involve COEP/CORP, Private Network Access, or browser-specific policies; inspect the **exact message** rather than attributing every access block to traditional CORS.

## 5. Using curl to Verify Server CORS Headers

Once you know `Origin` and `Access-Control-Request-*` from the browser, simulate **two separate requests** with `curl`. Use only dummy or test-environment tokens.

### 5.1. Simulating Preflight

```bash
curl -i -X OPTIONS 'https://api.partner.test/api/orders' \
  -H 'Origin: https://shop.example.test' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: authorization'
```

Verify expectations:

- Response uses an appropriate preflight success status, e.g., `204` or `200`.
- `Access-Control-Allow-Origin` permits **exact** `https://shop.example.test`.
- `Access-Control-Allow-Methods` includes `GET`.
- `Access-Control-Allow-Headers` permits `authorization`.
- No redirect to login; no Bearer token demanded on `OPTIONS` itself.

If the frontend sends `Content-Type: application/json` and `X-Request-ID`, reproduce accurately:

```bash
curl -i -X OPTIONS 'https://api.partner.test/api/orders' \
  -H 'Origin: https://shop.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-request-id'
```

### 5.2. Simulating the Actual Request with Origin

```bash
curl -i 'https://api.partner.test/api/orders' \
  -H 'Origin: https://shop.example.test' \
  -H 'Authorization: Bearer <test-access-token>' \
  -H 'Accept: application/json'
```

Check status/body **and the actual response's CORS headers**; `curl` still prints the body even when ACAO is wrong. That is why running `curl -i` alone never proves JavaScript will be able to read the result.

When comparing, keep requests **equivalent**: hostname, path, query, method, body, `Authorization`, `Content-Type`, redirect behavior, cookies, and network environment. If `curl` runs inside a backend host while the browser runs on a user's machine, DNS, proxies, certificates, and network paths also differ.

**Never** run `curl -k` and conclude TLS is valid for browsers; `-k` deliberately skips certificate verification. `curl -L` can hide an important `302` response during diagnosis; inspect redirects step-by-step first. API clients like Postman do not enforce browser SOP/CORS either, so success there carries the same limited meaning.

## 6. Cookies, Sessions, and Credentials: Valid CORS Still Does Not Log In

Browsers default `fetch` to `credentials: "same-origin"`. A cross-origin call can **omit cookies** even when cookies exist and server CORS headers are complete.

Example frontend using session cookies issued by `https://api.partner.test`:

```javascript
const response = await fetch("https://api.partner.test/api/account", {
  method: "GET",
  credentials: "include",
  mode: "cors"
});
```

The server must permit the exact origin and send:

```http
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

**Never** pair `Access-Control-Allow-Origin: *` with credentialed CORS requests. In cookie flows, `credentials: "include"` is only a **necessary condition**; it does not guarantee cookies are actually sent or stored.

### 6.1. Cookie Policies

| Attribute / Policy | Why the Browser May Omit the Cookie |
|---|---|
| `SameSite=Strict` | Omitted in many cross-site contexts. |
| `SameSite=Lax` | Usually omitted on cross-site `fetch`/XHR subresources; differs from top-level navigations. |
| `SameSite=None; Secure` | Typically required to send cookies in cross-site subresources; `Secure` needs HTTPS (local dev exceptions vary by browser). |
| `Domain`/`Path` | Cookie does not match the request host/path. |
| `Secure` | Cookie not sent over plain HTTP. |
| Expired, third-party cookie blocking, partitioning/privacy policy | Cookie may not be stored or sent even when CORS and `credentials` are correct. |

`SameSite` evaluates **site**, whereas CORS evaluates **origin**. For instance, `http://localhost:5173` → `http://localhost:8080` is cross-origin yet typically same-site; `credentials: "include"` is still needed on `fetch` to send cookies, while `SameSite` rules may not be the culprit.

When frontend and API belong to different sites such as `shop.example.test` and `api.partner.test`, design around browser restrictions on **third-party cookies**. Never assume adding `SameSite=None` always fixes it; inspect **Cookies/Issues** in DevTools and consider a BFF/same-origin reverse proxy or a suitable auth architecture.

`HttpOnly` cookies cannot be read via `document.cookie`, yet browsers still send them in matching requests. `Set-Cookie` is restricted from JS access; adding `Access-Control-Expose-Headers: Set-Cookie` will not make it readable by scripts.

### 6.2. CSRF, Authorization, and 401/403

With **session cookies**, data-mutating requests may require a CSRF token:

```http
POST /api/orders HTTP/1.1
Origin: https://shop.example.test
Cookie: SESSION=<browser-managed>
Content-Type: application/json
X-CSRF-TOKEN: <csrf-token>

{"sku":"SKU-1008","quantity":1}
```

`X-CSRF-TOKEN` and JSON `Content-Type` can trigger a preflight; the server must allow the request headers and enforce **CSRF validation** on the actual request. If preflight passes yet `POST` returns `403`, check both the CSRF token and authorization. Never disable CSRF merely to silence a CORS message.

With **Bearer tokens sent via `Authorization`** in a stateless API, preflight usually arises from that header; the server needs `Access-Control-Allow-Headers: Authorization`. CORS does not replace verifying JWT/opaque tokens, issuer, audience, scopes, and object-level authorization.

**Never fix a backend `401` by setting `Access-Control-Allow-Origin: *`.** Inspect whether the actual request carried valid credentials and what the server actually reported. Expired tokens are authentication errors, browser-blocked cookies are credential-policy issues, and preflight `401`s are CORS/security ordering issues.

### 6.3. Redirecting to a Login Page

An endpoint requiring authentication may return:

```http
HTTP/1.1 302 Found
Location: https://identity.example.test/login
```

If `fetch` follows the redirect to the identity provider's login page, that HTML response usually has no CORS policy for the app origin, producing an error users mistake for "broken API CORS." In OAuth 2.0 / OpenID Connect SPAs, when login is needed, initiate a **top-level navigation/authorization flow** as designed (e.g., Authorization Code + PKCE) rather than treating login HTML as a JSON API response. API endpoints should contractually return `401` for XHR/`fetch`.

## 7. Proper Configuration in Java/Spring Security

Example using **Spring Boot 3 / Spring Security 6**, where `/api/**` accepts JWT access tokens in Bearer headers and the frontend accesses from an agreed origin. Because this configuration targets **stateless APIs that do not authenticate via session cookies**, CSRF is intentionally disabled for this chain.

### 7.1. Centralized CORS in SecurityFilterChain

```java
package example.orders.security;

import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ApiSecurityConfiguration {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://shop.example.test"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT", "DELETE", "OPTIONS"));
        cors.setAllowedHeaders(List.of(
            "Authorization", "Content-Type", "X-Request-ID"));
        cors.setExposedHeaders(List.of("X-Request-ID"));
        cors.setAllowCredentials(false); // Uses Bearer headers, no cookies
        cors.setMaxAge(600L);            // Cache preflight up to 10 minutes per policy

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/health").permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

Key takeaways:

1. `cors(Customizer.withDefaults())` integrates CORS into Spring Security so preflights are processed **before authentication checks that emit `401`/`403`**. When multiple `SecurityFilterChain`s exist, verify which chain matches `/api/**` and its CORS source.
2. `https://shop.example.test` must match the frontend origin **exactly**. Dev `http://localhost:5173` is a different origin; add it **only in dev environment config** if allowed, never blindly on production.
3. `Authorization` must be allowed in preflight. Expose `X-Request-ID` only if the frontend needs to read it; exposing headers does **not** permit sending request headers.
4. `setAllowCredentials(false)` fits scenarios without cross-origin cookies. For cookie-session APIs, use a **separate configuration**: `setAllowCredentials(true)`, exact origin, cookie attributes, and **CSRF protection**. Never copy the CSRF-disable line from a JWT example into a cookie flow.
5. CORS is only a browser response-read gate; the backend still validates tokens and scope/resource authorization. Tokenless `OPTIONS` calls must not be forced to authenticate merely to resolve routing.
6. If an API gateway or Nginx already manages CORS, avoid two independent layers emitting **two `Access-Control-Allow-Origin` headers** and breaking browsers. Designate one owning layer and apply the policy to error responses as well.

This Java snippet illustrates only CORS/`SecurityFilterChain`; `JwtDecoder` issuer/audience validation, scope mapping, and object-level policies must be added per your auth contract. Never assume `oauth2ResourceServer().jwt()` validates audiences out of the box for every authorization server.

### 7.2. Why Adding Only `@CrossOrigin` May Not Solve It

A controller may have:

```java
@CrossOrigin(origins = "https://shop.example.test")
@GetMapping("/api/orders")
public List<OrderDto> orders() {
    return orderService.findVisibleOrders();
}
```

Yet if preflights are blocked by **Spring Security, reverse proxies, WAFs, or API gateways** before reaching the MVC controller, the annotation cannot help. In real APIs, manage CORS explicitly at the earliest preflight-handling layer and avoid overlapping, conflicting policies across gateways, filters, MVC, and controllers.

Similarly, when security filters emit `401`/`403` errors, CORS headers placed only on `200` controller responses are insufficient. Check the error-response path.

### 7.3. When Using Cookies: Different Design

Never apply the stateless JWT configuration above to session cookies. In cookie-based systems:

- CORS allows only trusted origins, `Access-Control-Allow-Credentials: true`, and the frontend uses `credentials: "include"`.
- Session cookies carry appropriate `HttpOnly`/`Secure`/`SameSite`/`Path` and lifetimes; verify real browser cookie behavior.
- Keep CSRF protection on state-changing requests; issue/accept CSRF tokens per the app's mechanism and allow CSRF request headers in preflights where needed.
- Prevent XSS and enforce object-level authorization; CORS does not stop malicious scripts running **inside an allowed origin**.

In many architectures, a **Backend For Frontend (BFF)** or same-origin reverse proxy lets the browser call `/api` on the frontend's own origin while the server calls downstream APIs. This shrinks CORS surface and third-party cookie constraints, though the BFF must still authenticate, prevent CSRF if using cookies, and protect tokens when calling backends.

## 8. Other Causes When CORS Is Not the Root Problem

### 8.1. CSP `connect-src`

The frontend may serve:

```http
Content-Security-Policy: default-src 'self'; connect-src 'self'
```

When JavaScript calls `https://api.partner.test`, CSP `connect-src 'self'` blocks before or during `fetch`; even with flawless API CORS, the request fails. Add the exact API origin to the **frontend document's CSP**, e.g.:

```http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.partner.test
```

Allow only needed endpoints; never use `connect-src *` to skip analysis. CSP and CORS are **two separate configurations**.

### 8.2. Mixed Content and Secure Contexts

An `https://shop.example.test` page calling `http://api.partner.test` can be blocked as mixed content. Serve the API over HTTPS with a browser-trusted certificate. Exceptions or handling for `localhost` URLs vary by resource type and browser; never treat them as production guarantees.

Some browser APIs also require a **secure context**, user gesture, permission, and `Permissions-Policy` (e.g., camera, geolocation). `curl` succeeding against the backend does not prove the browser allows platform features; inspect Console and browser permissions.

### 8.3. Redirects, Caches, and Service Workers

- `301`/`302`/`307`/`308` can bounce requests to another domain, HTTPS→HTTP, or a login page, altering how browsers treat CORS, credentials, and methods. Inspect the full redirect chain in Network instead of only the final URL.
- CDNs/caches can store origin A's ACAO response and serve it to origin B if `Vary: Origin` is misconfigured. Inspect response headers and cache status; never disable production caching just to mask bugs.
- Service workers can serve stale responses, rewrite requests, or provide offline fallbacks. Check Application → Service Workers and bypass temporarily in debugging when appropriate; avoid wiping user data outside test scopes.
- `304 Not Modified`, `ETag`, and cache policies can interact with CORS; check actual request/response headers rather than assuming `304` means "server broken."

### 8.4. Readable Headers and JSON Parsing

A successful response contains:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://shop.example.test
Content-Type: application/json
X-Request-ID: req-123
```

`await response.json()` may succeed while `response.headers.get("X-Request-ID")` returns `null` because it is not exposed by default. If the UI needs to read it, the API returns:

```http
Access-Control-Expose-Headers: X-Request-ID
```

**Do not confuse exposing response headers with allowing request headers.** If the API returns an HTML login/error page with `200` or `302`, `response.json()` throws `SyntaxError`. Check `Content-Type` and raw body in Network; REST contracts should return consistent JSON/Problem Details errors.

### 8.5. Private Network Access and Other Browser Policies

In certain browsers/versions, public pages calling private/local network addresses can trigger **Private Network Access / Local Network Access** checks or dedicated permissions/policies. Errors can occur even when traditional CORS is properly configured. Behavior and rollouts evolve by browser; consult DevTools and documentation for your target browser version before adjusting `Access-Control-Allow-Private-Network` or network topology.

### 8.6. Environment Differences Between curl and Browsers

`curl` might run in a container inside the same VPC as the API, while the browser sits on an external network; split-horizon DNS, VPNs, firewalls, IPv4/IPv6, corporate proxies, HSTS, and TLS trust stores differ. Browsers send distinct `User-Agent`, `Accept-Encoding`, `Sec-Fetch-*` headers, cookies, redirects, and caches—and WAFs may block based on those signals.

Never treat `Sec-Fetch-Site` or `Origin` as sufficient user authentication. Fetch Metadata policies can act as an extra anti-cross-site abuse layer, yet authentication, authorization, and CSRF remain mandatory.

## 9. Quick Troubleshooting Table

| Browser Symptom | First Causes to Check | Concrete Verification Step |
|---|---|---|
| `Response to preflight ...` | `OPTIONS` hit `401`/`403`/`404`/`405`, missing allow-headers/methods. | Network → `OPTIONS`; `curl -X OPTIONS` with `Origin` and `Access-Control-Request-*`. |
| `No 'Access-Control-Allow-Origin' header` | API/gateway missing ACAO on preflight or actual response. | Inspect status and headers of **both** `OPTIONS` and `GET`/`POST`. |
| `Credential is not supported if ACAO is '*'` | `credentials: include` paired with wildcard. | Compare `Request.credentials` with ACAO/ACAC; use exact origin allowlist. |
| `Request header field authorization is not allowed` | Missing `Authorization` in allowed headers. | Compare `Access-Control-Request-Headers` with `Access-Control-Allow-Headers`. |
| `Failed to fetch` with no JS status | CORS, network, TLS, CSP, extension, or redirect. | Console + Network; never guess from the JS message alone. |
| `GET` succeeds, `POST` returns `403` | CSRF/authorization or CORS preflight on JSON header. | Confirm `OPTIONS` before `POST`, actual request, and server logs. |
| API returns `200`, UI reports JSON parse error | Login HTML page, invalid JSON, or client parse bug. | Inspect `Content-Type` and raw body. |
| Logged in on API tab, yet `fetch` gets `401` | Cookie omitted due to `credentials`, `SameSite`, domain/path, privacy policy. | Network → Cookies, Application → Cookies, request headers. |
| `Refused to connect ... CSP` | Frontend `connect-src` disallows API origin. | Inspect CSP on HTML document response, not API ACAO. |
| `Mixed Content` or `ERR_CERT_*` | HTTP API from HTTPS page or broken TLS trust. | Open API HTTPS URL in browser and inspect cert/console. |
| Postman/`curl` works, browser shows zero requests | Browser policy, JS, DNS, extension, CSP. | Network/Console on user's browser. |
| Error occurs only after deploying through gateway | Gateway/CDN alters headers, blocks `OPTIONS`, redirects, or mis-caches. | Compare direct origin vs. gateway through authorized access paths. |

## 10. Automated Testing and Verification Workflow

A **controller unit test** returning `200` does not prove browsers can call the API. Test from bottom up:

### 10.1. MockMvc Verifying Preflight and Actual Responses

With section 7's Spring Security configuration, using `spring-security-test` and `MockMvc` in an integration test loading the security chain:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class CorsIntegrationTest {
    @Autowired MockMvc mvc;

    @Test
    void preflightAuthorizationHeaderIsAllowed() throws Exception {
        mvc.perform(options("/api/orders")
                .header(HttpHeaders.ORIGIN, "https://shop.example.test")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS, "authorization"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                "https://shop.example.test"));
    }

    @Test
    void untrustedOriginIsNotAllowed() throws Exception {
        mvc.perform(options("/api/orders")
                .header(HttpHeaders.ORIGIN, "https://evil.example.test")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD, "GET")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS, "authorization"))
            .andExpect(header().doesNotExist(
                HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN));
    }
}
```

In Spring, invalid preflights normally get rejected with `403` and no `Access-Control-Allow-Origin`; `untrustedOriginIsNotAllowed` asserts only the absence of ACAO. Valid preflights often return `200` via `CorsFilter`; if a custom gateway returns a valid `204`, adjust assertions to match that layer's contract. Tests must target matching routes/security chains; if `/api/orders` has no handler yet, substitute a real test endpoint.

Add tests for authenticated actual requests (e.g., using Spring Security test's `jwt()`) asserting ACAO on `200`, `401`, and `403` per policy. Note that `with(jwt())` mocks an `Authentication` for policy tests and **does not verify real JWT signatures**; write dedicated JWT decoder tests to prove auth boundaries.

### 10.2. Only Browser End-to-End Tests Cover the Full Policy

Use Playwright/Cypress or equivalent browser automation across **two origins** representing frontend and backend to verify:

1. `GET` with `Authorization`: preflight passes, real `GET` reaches API, JS reads JSON.
2. `POST application/json`: preflight permits `content-type`, real request passes required scope/CSRF checks.
3. Disallowed origin is blocked by CORS from **reading** responses; backend still enforces authorization rather than leaning on CORS to block dangerous requests.
4. Cookie flows: `credentials: "include"`, `SameSite`, `Secure`, third-party cookie policy, and CSRF work in target browsers.
5. Expired token: `401` response carries valid CORS headers; frontend handles HTTP status instead of showing "network error."
6. `500`/timeout/login redirect failures: surfaced cleanly without echoing secrets.
7. CSP/mixed content/TLS and service worker/caching behave properly in real build outputs.

Testing from `localhost` does not replace staging/production origin checks. Build a test matrix covering real schemes, hostnames, ports, cookie modes, and browser versions. Embedded WebViews can enforce different policies from desktop Chrome/Firefox/Safari.

### 10.3. Operational Observability

Log low-sensitivity fields: `requestId`, method, path template, status, allowlist-normalized `Origin` (avoiding high cardinality), `preflight` boolean, security denial reason, gateway stage, and latency. Never log access tokens, cookies, or PII-bearing bodies.

When production CORS errors spike, correlate recent frontend origin deploys, new gateway rules, certificate renewals, security chains, CDN caches, and cookie-policy changes. If browsers stop sending `GET` because `OPTIONS` is rejected, `GET` controller access logs stay empty; logs at the gateway/`OPTIONS` filter reveal the cause.

## 11. Scenario Exercises

### Exercise 1 — Reading a Preflight Failure

Frontend `http://localhost:5173` calls `http://localhost:8080/api/orders` via `fetch` with `Authorization`. `curl GET` returns `200`, while Network shows:

```http
OPTIONS /api/orders HTTP/1.1
Origin: http://localhost:5173
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
```

Identify why `GET` never reached the controller, write a `curl` command reproducing the preflight, and fix Spring Security/CORS so `OPTIONS` is handled properly **without dropping JWT enforcement on the actual `GET`**.

### Exercise 2 — Distinguishing CORS and Cookies

An SPA `https://shop.example.test` calls `https://api.partner.test/api/account`. Both `OPTIONS` and `GET` return `Access-Control-Allow-Origin: https://shop.example.test`, yet `GET` gets `401`. The server uses a `SameSite=Lax` session cookie; JS omitted `credentials: "include"`. Tabulate two independent causes for the missing cookie, how to inspect in DevTools, what configuration is required if the app **intentionally** chooses a cross-site cookie model, and how CSRF must be protected. Explain why browsers can still restrict third-party cookies after those fixes.

### Exercise 3 — API Returns an Error Yet Frontend Reports CORS

`POST /api/orders` returns `403` due to an invalid CSRF token; the API gateway attaches `Access-Control-Allow-Origin` only to `200` responses. Fix the middleware/header architecture so the frontend can read `403`, and explain how to fix CSRF **without disabling authentication, authorization, or CSRF**.

### Exercise 4 — CSP and Mixed Content

`https://shop.example.test` serves `Content-Security-Policy: connect-src 'self'` and calls `http://api.partner.test`. Even though the API returns valid `Access-Control-Allow-Origin`, the browser still fails. Explain the blocking layers, required URL and CSP changes, and how to verify via Network/Console and TLS certificate inspection.

### Exercise 5 — Building a Test Matrix Yourself

Run a local frontend on port `5173` and a Spring REST API on port `8080`. Test five combinations: `GET` with no special headers, `GET` with Bearer, JSON `POST`, `POST` with cookie + CSRF, and a disallowed origin. Compare `curl` against DevTools/browser automation: which requests trigger `OPTIONS`, which headers are needed, real statuses, and whether JS reads the response. Describe expected results for `401`, `403`, and `200`.

### Self-Check Questions

1. Why is `curl -i` returning `200` insufficient proof that `fetch` works?
2. Are `http://localhost:5173` and `http://localhost:8080` same-site or same-origin?
3. When do browsers send an `OPTIONS` preflight, and does `OPTIONS` carry the real Bearer token?
4. If preflight returns a valid `204` yet `GET` lacks `Access-Control-Allow-Origin`, can JS read the JSON?
5. Why cannot `Access-Control-Allow-Origin: *` be used with `credentials: "include"`?
6. What does it mean when CORS is valid yet the API returns `401`? Could an omitted cookie be the cause?
7. Why does `fetch` not reject its Promise when an API returns HTTP `403` under valid CORS?
8. Why is CORS insufficient to prevent CSRF or replace per-resource authorization?
9. If Console reports a CSP violation, do you fix a frontend header or API CORS responses?
10. What does `MockMvc` prove, and what requires browser end-to-end testing?

**Acceptance criteria:** Learners pinpoint the exact blocking layer (browser policy, `OPTIONS`, actual request, auth/CSRF, or parsing), cite evidence from Network/headers, apply fixes at the owning layer, and preserve REST API security boundaries.

## 12. Takeaways and References

- `curl` and Postman show a server can answer HTTP requests; **browsers also enforce SOP/CORS, cookie policies, CSP, mixed content, and platform limits**.
- Inspect both **`OPTIONS` preflight** and **actual responses**. CORS must be right across all relevant responses, including errors.
- `Origin` and `credentials` are separate axes; **same-origin**, **same-site**, and **authorization** are not synonymous.
- `401`/`403` are API signals when the browser allows reading; `TypeError: Failed to fetch` requires checking Console + Network to find the cause.
- Spring Security needs CORS handled before authentication for preflights; cookie sessions must retain CSRF and session protections.
- The best workflow relies on **reproducible evidence**: DevTools, `curl` simulating preflight, gateway/Spring CORS tests, and browser E2E tests on real origins.

Authoritative references:

- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy).
- [MDN — Using Fetch](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch).
- [MDN — Set-Cookie, SameSite and Secure](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie).
- [MDN — Content-Security-Policy connect-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy/connect-src).
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/) — CORS rules, credentials, and preflight.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110).
- [Spring Security — CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html).
- [Spring Framework — CORS](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html).
