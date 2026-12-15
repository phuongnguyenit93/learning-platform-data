# CORS and token transport

A Single-Page Application (SPA) running on `https://app.example.test` wants to call the Invoice API at `https://api.example.test`. The app holds a valid access token and sends:

~~~http
GET /api/invoices/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token-redacted>
~~~

The API may successfully validate the JWT signature, issuer, audience, lifetime, and scope, yet **the browser still reports a CORS error** if the response lacks the appropriate resource-sharing headers. Conversely, **enabling CORS for all origins does not automatically leak an access token**, though it can allow untrusted pages to read responses where the browser attaches credentials automatically, especially when cookies are used.

**CORS (Cross-Origin Resource Sharing) is a browser policy controlling how far JavaScript from one origin may access responses from another origin. CORS is not a token authentication protocol, not an OAuth grant, not an authorization mechanism, and cannot replace HTTPS.**

In the **Token transport** chapter of the **Security Token Security Fundamentals** module, this lesson focuses on how bearer access tokens, refresh tokens, and cookies/sessions travel between browsers, Authorization Servers (AS), gateways, and Resource Servers (RS). We will distinguish CORS from CSRF/XSS, configure preflight for the `Authorization` header, identify origin-policy pitfalls, and design safe transport paths for JWTs, opaque tokens, OAuth 2.0/OIDC, and sender-constrained tokens.

**By the end of this lesson, you should be able to answer:** When does a browser send a preflight? Why does enabling CORS not replace `aud`/`scope` checks? When is `Access-Control-Allow-Credentials` needed? Why do cookies still require CSRF defense? And which tokens **must never** appear in URLs, logs, or requests to the wrong API?

## 1. Understanding origins, sites, and CORS boundaries

An **Origin** consists of three parts: **scheme + host + port**. Two URLs share the same origin when all three match (with default ports normalized per URL).

| Active Page | Request Target | Origin Relationship |
|---|---|---|
| `https://app.example.test` | `https://app.example.test/api` | **Same-origin** |
| `https://app.example.test` | `https://api.example.test` | **Cross-origin**, though potentially same-site |
| `https://app.example.test` | `http://app.example.test` | **Cross-origin** due to different scheme |
| `https://app.example.test` | `https://app.example.test:8443` | **Cross-origin** due to different port |
| `http://localhost:5173` | `http://localhost:8080` | **Cross-origin** |

**Same-origin** is not the same as **same-site**. The concept of site (used in cookie policies like `SameSite`) typically depends on scheme and registrable domain; `app.example.test` and `api.example.test` may be **cross-origin yet same-site**. A request can require CORS even when a `SameSite=Lax` cookie is not blocked by same-site rules. Moreover, whether cookies are actually sent still depends on domain/path, `Secure`, request method, browser policy, and `fetch.credentials`.

### Same-Origin Policy and CORS

Browsers enforce the **Same-Origin Policy** to restrict pages from reading data from another origin. **CORS** lets a target server declare **which origins are permitted to read responses in a web context**, with specific rules for credentialed requests.

~~~text
Browser tab:
  origin = https://app.example.test

JavaScript:
  fetch("https://api.example.test/api/invoices/42")

API:
  Access-Control-Allow-Origin: https://app.example.test

Browser:
  permits JavaScript to read the response if remaining CORS conditions hold
~~~

Common misconception: **CORS is not a universal firewall blocking all requests.** Certain cross-origin requests can **be sent and mutate server state** even when the calling page's JavaScript is barred from reading the response. Requests that are not CORS-safelisted generally trigger a **preflight** first and may not be sent if preflight fails. Therefore, CORS cannot substitute for CSRF defenses, token validation, or API authorization.

### Who is constrained by CORS?

| Caller | Constrained by Browser CORS Policy? |
|---|---|
| `fetch` / `XMLHttpRequest` inside a web page | **Yes**, for cross-origin requests/responses |
| Cross-origin EventSource/SSE handled by a browser | **Yes**, per that API's CORS rules |
| `curl`, Postman, Python scripts, Java backends | **No**: they do not enforce the browser's Same-Origin Policy |
| Native mobile apps | Typically **not** governed by browser CORS like web pages |
| Browser WebSocket API | **Does not use standard HTTP CORS preflight**; server must validate `Origin` and authenticate independently |

Consequently, an API **must never treat a request "without `Origin`" as authenticated**; conversely, non-browser clients can spoof `Origin` arbitrarily. CORS is a browser–server coordination layer, **not proof of identity**.

## 2. Where does a bearer token travel in a request?

In OAuth 2.0, bearer access tokens are typically sent via the `Authorization` header per RFC 6750:

~~~http
GET /api/invoices/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token-redacted>
Accept: application/json
~~~

Separate the processing stages:

~~~mermaid
flowchart TD
    A["JavaScript on app.example.test"] --> B{"Cross-origin?"}
    B -- "Yes" --> C["Browser applies CORS; may preflight"]
    B -- "No" --> D["Send request per browser policy"]
    C --> E{"Does CORS permit the request?"}
    E -- "No" --> X["Browser blocks onward request or blocks JS reading response"]
    E -- "Yes" --> D
    D --> F["API/Gateway receives token"]
    F --> G{"Valid issuer, aud, lifetime, purpose?"}
    G -- "No" --> H["401 / invalid_token"]
    G -- "Yes" --> I{"Valid scope and resource permissions?"}
    I -- "No" --> J["403/404 per policy"]
    I -- "Yes" --> K["Execute business logic and respond"]
    H --> L["Browser still checks response CORS"]
    J --> L
    K --> L
~~~

Simplified diagram: preflight and response checks have detailed rules explained below; the API may enforce token validation **solely on the actual request**, since OPTIONS preflights do not carry bearer tokens.

**Two independent questions:**

1. **Browser:** May JavaScript from `app.example.test` read the response from `api.example.test`?
2. **Resource Server:** Does this access token have the right issuer, audience, token profile, expiry, scope, and object permissions?

Answering **yes** to question 1 does not turn question 2 into yes. Answering **yes** to question 2 does not guarantee the browser lets JavaScript read the response if the server misconfigured CORS.

## 3. Why does the `Authorization` header usually trigger CORS preflight?

A cross-origin `fetch` using the `Authorization` header **does not qualify as a request using only CORS-safelisted headers**. The browser performs a **preflight** to ask the server whether the request's method and headers are allowed. Preflight is typically an `OPTIONS` request.

### Step 1: Browser sends OPTIONS without the real request's bearer token

~~~http
OPTIONS /api/invoices/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

This message asks whether `app.example.test` may send a `GET` request with an `Authorization` header to the API. Under the Fetch CORS model, preflight is sent **without the actual request's credentials**; never require a bearer token or session cookie on preflight before returning CORS headers. Certain browser behaviors or mTLS setups have deployment caveats, so never rely on preflight as user authentication.

### Step 2: API/gateway approves preflight per origin/method/header

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

- `Access-Control-Allow-Origin`: origin permitted to read responses under CORS policy.
- `Access-Control-Allow-Methods`: HTTP methods permitted by CORS policy.
- `Access-Control-Allow-Headers`: permits `Authorization` and other required headers. **`Authorization` must be explicitly allowed**, never assuming wildcards cover it.
- `Access-Control-Max-Age`: duration the browser may cache the preflight result subject to browser caps; **not the access token TTL**.
- `Vary`: instructs HTTP caches to key responses on `Origin` and preflight attributes, preventing cross-origin/method/header cache poisoning.

**Important:** `Access-Control-Allow-Headers` is returned by the **server**, not a header JavaScript adds to bypass policy. If the method or header is disallowed, the browser blocks the actual request; the backend may never see that `GET`.

### Step 3: Browser sends the actual GET with the access token

~~~http
GET /api/invoices/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: Bearer <access-token-redacted>
Accept: application/json
~~~

After the API validates the token and invoice permissions:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Cache-Control: no-store
Content-Type: application/json

{"id":"INV-42","total":125000}
~~~

The **actual request's response** must also include appropriate CORS headers so the browser lets JavaScript read it. Putting CORS headers solely on `OPTIONS` while omitting them from `200`, `401`, or `403` responses breaks the frontend's ability to interpret statuses accurately.

### SPA JavaScript code

~~~javascript
async function loadInvoice(accessToken, invoiceId) {
  const response = await fetch(
    "https://api.example.test/api/invoices/" +
      encodeURIComponent(invoiceId),
    {
      method: "GET",
      headers: {
        Authorization: "Bearer " + accessToken,
        Accept: "application/json"
      },
      credentials: "same-origin"
    }
  );

  if (response.status === 401) {
    throw new Error("Invalid or expired access token");
  }
  if (response.status === 403) {
    throw new Error("Insufficient permissions for this resource");
  }
  if (!response.ok) {
    throw new Error("API request failed");
  }
  return response.json();
}
~~~

With `credentials: "same-origin"`, the browser does not automatically send cookies to a **different origin** here; the application-attached `Authorization` header is handled separately. The token must be obtained through a valid OAuth flow and stored securely; this snippet **does not illustrate** issuance or storage. Handling `401`/`403` statuses works only when the response **passes CORS checks**; if CORS fails, `fetch` rejects with a network/CORS error and JavaScript cannot read the real HTTP status.

## 4. Which CORS headers matter for token transport?

| Header | Sent By | Practical Meaning |
|---|---|---|
| `Origin` | Browser/request | Origin of the page initiating the request; **not proof of user identity** |
| `Access-Control-Request-Method` | Browser preflight | Intended HTTP method of the actual request |
| `Access-Control-Request-Headers` | Browser preflight | List of non-safelisted headers to send, e.g., `authorization,content-type` |
| `Access-Control-Allow-Origin` | Server response | Origin allowed to read the response per CORS policy |
| `Access-Control-Allow-Methods` | Server preflight response | Methods permitted by CORS |
| `Access-Control-Allow-Headers` | Server preflight response | Request headers permitted by CORS |
| `Access-Control-Allow-Credentials` | Server response | Permits browser to expose response when cross-origin request uses `credentials: "include"` and other policies pass |
| `Access-Control-Expose-Headers` | Server response | Non-safelisted **response headers** JavaScript is allowed to read |
| `Access-Control-Max-Age` | Server preflight response | Caches preflight results; unrelated to `exp`/`expires_in` |
| `Vary: Origin` | Server/proxy response | Prevents HTTP caches from serving one origin's CORS response to another |

### Can multiple origins be listed in one header?

Do not use:

~~~http
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test
~~~

That is not a valid multi-origin syntax for this header. When multiple origins are authorized, the server must **match `Origin` strictly against an allowlist**, return **the single** matching origin for that request, and include `Vary: Origin` whenever responses vary by `Origin`.

If `Origin` is not permitted, do not reflect it. Never use `Access-Control-Allow-Origin: null` as a shortcut for pages with a `null` origin, since `null` origins arise in untrusted contexts (sandboxed iframes, `file:`, `data:` URLs, etc.).

### Is `Access-Control-Allow-Credentials` always required for bearer tokens?

**No.** For an SPA that **explicitly attaches a bearer token in `Authorization`** without sending cross-origin cookies, CORS can be designed **without enabling credentials**. Conversely, if the frontend must send a **cross-origin session cookie** using `fetch(..., { credentials: "include" })`, the server must meet credentialed CORS requirements, including:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

When using `credentials: "include"`, you **cannot** use `Access-Control-Allow-Origin: *` to make the browser expose the response. `*` is incompatible with credentialed CORS in this mode. Beyond CORS, cookies must still satisfy `Domain`/`Path`/`Secure`/`SameSite` and browser restrictions.

**Never enable `Access-Control-Allow-Credentials: true` on every endpoint out of habit.** Enable it only for APIs and origins that genuinely require credentialed cross-origin requests, paired with CSRF defenses whenever browsers attach cookies automatically.

### What if the frontend needs to read `WWW-Authenticate` or `Retry-After`?

Some response headers are hidden from JavaScript by default. When the app genuinely needs `Retry-After` to back off after HTTP 429, or `WWW-Authenticate` to handle challenges, the API can allowlist them:

~~~http
Access-Control-Expose-Headers: Retry-After, WWW-Authenticate
~~~

Expose only strictly necessary headers; never confuse **`Access-Control-Expose-Headers` (response headers)** with **`Access-Control-Allow-Headers` (request headers)**. Never use exposed headers in a way that accidentally leaks tokens or secrets to untrusted responses.

## 5. How do Bearer Authorization headers, cookie sessions, and BFFs differ?

All three architectures can be called from a browser, yet **how credentials ride the request** differs.

| Criterion | SPA Holding Bearer Access Token | SPA Calling API with Cookies | SPA + Backend For Frontend (BFF) |
|---|---|---|---|
| Credential used by browser | JavaScript explicitly sets `Authorization` header | Browser automatically attaches cookie when rules match | Session cookie between browser and BFF |
| Where is the OAuth access token? | Present in JavaScript runtime | Design-dependent; not necessarily exposed to JavaScript | Normally kept server-side at the BFF |
| Cross-origin calls | `Authorization` typically triggers preflight | Depends on method/headers; credentialed CORS for `credentials: "include"` | If browser–BFF are same-origin, no CORS needed; if cross-origin, still needed |
| Primary risks | XSS steals token or acts with client privileges | CSRF if cookie attaches automatically without protection; XSS still dangerous | CSRF/session hijacking; XSS can still act via BFF even without reading access token |
| Additional defenses | XSS defense, tight TTL/scope/audience, PKCE, storage policy | Cookie flags, Origin/CSRF tokens, CORS allowlist, session policy | Protected session cookie, CSRF defense, server-side token store, backend authz |

### Model A — SPA explicitly sends a Bearer token

~~~mermaid
sequenceDiagram
    participant W as SPA app.example.test
    participant AS as Authorization Server
    participant B as Browser CORS engine
    participant API as Invoice API
    W->>AS: Authorization Code + PKCE (via proper navigation)
    AS-->>W: Flow completes; access token per flow
    W->>B: fetch API with Authorization Bearer
    B->>API: OPTIONS preflight (without real request bearer)
    API-->>B: Allow Origin + Authorization
    B->>API: GET with access token
    API->>API: Check token, aud, scope, object permissions
    API-->>B: Response + CORS headers
    B-->>W: Allow JS to read response if CORS valid
~~~

This diagram simplifies Authorization Code + PKCE interactions rather than depicting the full OAuth sequence. The access token is normally obtained from the **token endpoint** after exchanging the code in compliance with the AS's browser-based app profile. CORS applies to JavaScript requests to suitable endpoints and **does not replace browser navigation to the authorization endpoint for user login**.

If XSS hits the SPA, an attacker can exfiltrate any bearer token accessible to JavaScript or issue requests through the app. **CORS cannot fix XSS** because malicious scripts execute within the allowlisted origin itself.

### Model B — Browser automatically sends a session cookie

~~~javascript
async function readProfileWithCookie() {
  const response = await fetch(
    "https://api.example.test/api/profile",
    { method: "GET", credentials: "include" }
  );
  if (!response.ok) throw new Error("Request failed");
  return response.json();
}
~~~

The browser attaches cookies only if cookie policies and the environment allow it. The server must configure CORS for trusted origins and credentialed requests, **while also enforcing CSRF protection**, especially on state-changing methods. CORS cannot prevent an attacker from triggering a request to which the browser automatically attaches cookies.

### Model C — BFF keeps access/refresh tokens server-side

~~~mermaid
sequenceDiagram
    participant W as Browser app.example.test
    participant F as BFF (session endpoint)
    participant AS as OAuth Authorization Server
    participant API as Invoice API
    W->>F: Session cookie + app action
    F->>AS: OAuth client flow/refresh when needed
    AS-->>F: Access token, refresh token if issued
    Note over F: Tokens kept server-side; raw tokens never sent to JS
    F->>API: Authorization: Bearer access token
    API->>API: Verify token and object permissions
    API-->>F: Result
    F-->>W: Needed data without raw tokens
~~~

When browser and BFF share the same origin, the browser needs no CORS to call the BFF, simplifying policy. The BFF should manage sessions with `Secure`, `HttpOnly`, and appropriate `SameSite` cookies, paired with CSRF tokens/Origin checks and XSS defenses per threat model. The BFF must also secure refresh tokens, enforce rotation/single-flight refresh, and never forward wrong-audience bearer tokens to APIs.

**`HttpOnly`** stops JavaScript from reading cookies directly, **not** malicious JavaScript from issuing cookie-carrying requests through the browser itself. Nor does CORS protect sessions from XSS.

## 6. How does CORS differ from CSRF and XSS?

| Threat | What Does the Attacker Want? | How Far Does CORS Protect? | Primary Defense |
|---|---|---|---|
| **Unauthorized CORS response reading** | Another website reads API responses inside the browser | Yes, when origin policy is properly configured | Exact CORS allowlist, credential policy |
| **CSRF** | Induce victim's browser to send cookie-bearing state-changing requests | **Insufficient**, as many requests can be sent even when responses are unreadable | CSRF tokens, Origin checks, proper `SameSite`, no state-changing GET |
| **XSS** | Execute malicious JavaScript inside the app's origin | **No**, because scripts execute from the legitimate origin | Output encoding, preventing HTML injection, CSP defense-in-depth, dependency review |
| **Bearer token theft** | Steal token and call APIs from another tool/host | **No**, since `curl`/backends ignore browser CORS | Prevent token leaks, short TTLs, minimal scope/`aud`, DPoP/mTLS where applicable |
| **Broken object-level authorization** | Use a valid token to read another tenant's data | **No** | Enforce ownership/tenant/role checks at the RS |
| **Token substitution** | Use a token meant for API A at API B | **No** | Validate issuer, token type/profile, audience, scope |

### Why is "we have CORS, so we don't need CSRF protection" false?

Suppose a malicious site submits an HTML form targeting an API that uses session cookies. The browser can transmit an HTML form submission **without an `Authorization`-style CORS preflight**, even though the malicious site cannot read the response. If the server checks only the cookie without CSRF defenses, the state-changing action can succeed.

`SameSite` cookies mitigate some cross-site CSRF paths, yet are insufficient in all architectures—especially when **subdomains share the same site without sharing the same trust level**. Enforce Origin checks on sensitive actions, CSRF tokens or equivalents, proper HTTP method semantics, and proper session validation.

### Why is "we only accept `Authorization`, so nothing else matters" also false?

A pure bearer API where JavaScript explicitly sets the header is **less prone to classic ambient-cookie CSRF**, yet still faces:

- **XSS** in the SPA stealing tokens or invoking actions.
- **Logged/stolen bearer tokens** replayed outside the browser.
- **Misconfigured CORS** breaking the frontend or exposing other cookie-authenticated endpoints.
- **Wrong issuer/audience/scope/owner** if the backend trusts `Authorization` headers blindly.
- **Future addition of cookies or HTTP auth** to the same API silently shifting the CSRF threat model.

Never disable CSRF protection system-wide just because **one** endpoint uses bearer tokens; classify each security filter chain and browser-attached credential explicitly.

## 7. How dangerous are CORS misconfigurations?

### Mistake A — Reflecting arbitrary `Origin` with credentials enabled

**Unsafe** example:

~~~text
request Origin = https://attacker.example

server response:
  Access-Control-Allow-Origin: https://attacker.example
  Access-Control-Allow-Credentials: true
~~~

If the API uses cookies and the browser attaches valid cookies, the malicious site may be permitted to **read responses tied to the victim's session**. Exact impact depends on `SameSite`, cookie policies, and credential transmission, yet blindly reflecting `Origin` is a severe design flaw.

**Fix:** Use a controlled origin allowlist rather than unvalidated input. Enable `Access-Control-Allow-Credentials: true` strictly on endpoints and origins genuinely requiring credentialed requests.

### Mistake B — Allowing all origins while mistaking it for authentication

~~~http
Access-Control-Allow-Origin: *
~~~

Wildcard `*` has legitimate uses for **uncredentialed public resources**, yet **is not** an authentication mechanism. Browser rules bar it from exposing cross-origin **credentialed responses**, and it confers no permission to use access tokens. For bearer-protected APIs, the backend still has to validate tokens as usual. Never use `*` as a quick patch for CORS errors before clarifying how credentials travel.

### Mistake C — Weak string-matching origin allowlists

~~~text
ALLOWED = "https://app.example.test"

BAD CHECK:
  origin.includes("app.example.test")
  origin.endsWith("example.test")  // may match evil-example.test

BETTER:
  parsed origin exact-matches a defined allowlist
~~~

Also account for subdomain takeovers, DNS hygiene, and untrusted dev origins. `https://app.example.test.evil.invalid` **is not** `https://app.example.test`. Never leave `localhost` or broad `*.example.test` wildcards in production allowlists without explicit justification.

### Mistake D — Security middleware rejects preflight with 401

Browsers send `OPTIONS` without the real request's bearer token. If auth middleware demands a bearer token before CORS runs, preflight returns `401` and the real `GET` is never sent. **Fix:** Order the CORS/preflight handler ahead of authentication rules, **without** opening business `GET/POST` endpoints to anonymous access just to let preflight pass.

### Mistake E — Adding CORS headers only to 200 responses

The API returns `401` when a token expires, yet omits `Access-Control-Allow-Origin` on error responses. The browser masks the HTTP status and body, leaving the frontend thinking a network failure occurred. **Fix:** Emit proper CORS headers on both success and error responses, including at gateways and reverse proxies generating errors.

### Mistake F — Caching CORS responses across origins

A CDN/proxy caches a response with a dynamic `Access-Control-Allow-Origin` header without `Vary: Origin`. This can break valid origins or grant another origin improper read access; personal data also requires proper `Cache-Control`. **Fix:** Configure cache keys and `Vary` properly, and never accidentally cache token-bearing or private responses.

## 8. Does an OAuth 2.0/OIDC token endpoint need CORS?

**It depends on client type and invocation pattern.** Distinguish the **authorization endpoint** (where browsers navigate for user login/consent) from the **token endpoint** (where authorization codes or refresh tokens are exchanged for tokens).

### SPA public client with Authorization Code + PKCE

An SPA running entirely in the browser may need to send `fetch` from the app's origin to the **AS token endpoint**. If the token endpoint is cross-origin, the AS must **enforce a CORS policy tailored to authorized browser clients**. The AS must still check:

- Registered client ID and redirect URI.
- Valid, unexpired, unused authorization code and matching PKCE `code_verifier`.
- Permitted scope and resource/audience per grant and policy.
- Proper token response types, lifetimes, and refresh token protections if issued.

**CORS at the token endpoint does not replace PKCE**, does not let an SPA safely hold a confidential client secret, and does not decide whether a client may receive refresh tokens. Public browser clients have no trusted storage for a shared secret hidden from attackers.

### At the authorization endpoint

Normally, the browser **navigates** to the AS for login, rather than calling `/authorize` via `fetch` to read login HTML from another origin's JavaScript. Enabling CORS on the authorization endpoint **is unnecessary** for redirect-based logins and can blur login boundaries. Follow the flow supported by the AS.

### For a BFF/confidential backend

A BFF or backend calls the token endpoint **server-to-server**. **Browser CORS does not apply** to backend–AS calls; protect client authentication, TLS, PKCE where required, secrets/keys, and grant scope instead. Never enable CORS on the AS just "so a Java server can call the token endpoint."

### How safely can tokens be returned to a browser?

Token responses carry credentials and must include `Cache-Control: no-store` (plus profile-compliant cache headers). Never put access or refresh tokens in:

- URL query strings or custom cross-domain fragments.
- Application redirect URLs unless explicitly required by a legacy flow/profile; avoid leaks via history, referrers, analytics, and logs.
- Overly broad `Access-Control-Expose-Headers` exposing secret-bearing response headers.
- Unnecessary logs, traces, error telemetry, crash dumps, or HTML/console output.

The AS decides whether to support CORS at its token endpoint; if it forbids direct browser calls, choose an **appropriate flow/architecture** such as a BFF rather than spinning up an ad-hoc proxy to bypass AS security controls.

## 9. HTTPS, gateways, redirects, and token exposure points

CORS governs **JavaScript origin access**, while TLS governs **channel security**. An API with spotless CORS configuration that accepts tokens over plaintext HTTP remains vulnerable to interception and tampering in transit.

### Transport protection layers

1. **Enforce HTTPS/TLS** from browser/client to trusted endpoints, verifying certificates and hostnames.
2. **Secure gateway–backend hops** per trust boundaries: mTLS/service identity or hardened channels rather than assuming "internal networks are safe."
3. **Keep bearer/refresh tokens out of URLs:** URLs enter proxy/CDN logs, browser history, bookmarks, analytics, and referers.
4. **Redact `Authorization` headers and token responses:** log metadata like request ID/status/scope class when needed, never raw credentials.
5. **Never relay tokens to the wrong audience:** proxy host/path rewrites do not alter a JWT's `aud` claim; downstream APIs must verify tokens belong to them.
6. **Restrict cross-origin redirects:** never send tokens to endpoints that redirect across trust boundaries expecting all clients to strip/retain `Authorization` uniformly.
7. **Safe caching:** set `Cache-Control: no-store` on token responses and sensitive data per policy; handle `Vary: Origin` when CORS responses differ.
8. **Never trust arbitrary `X-Forwarded-Host`/`Origin` headers** to infer audiences, build redirect URIs, or identify callers; trust only authenticated proxy metadata.

### Cross-origin redirects and the Authorization header

In Fetch, requests redirected to another origin follow specific rules protecting `Authorization`; different HTTP clients and proxies handle redirects inconsistently. **Never rely on redirects to shuttle bearer tokens between services.** Clients should call pinned trusted endpoints with explicit redirect policies; AS/RS should never redirect tokens to untrusted origins.

**A JWT signature protects integrity, not confidentiality:** anyone holding a JWS can decode its unencrypted claims. Never pack sensitive personal secrets into payloads just because traffic uses HTTPS.

## 10. Spring Security: configuring CORS for a Bearer-token API

The Java/Spring Security 6.x example below sets a **pinned** origin allowlist for the Invoice API. It assumes browsers attach access tokens via `Authorization` and **do not send cross-origin session cookies**, matching `allowCredentials=false`.

~~~java
@Configuration
@EnableWebSecurity
public class InvoiceApiSecurityConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.test"));
        cors.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
        cors.setAllowedHeaders(List.of("Authorization", "Content-Type"));
        cors.setExposedHeaders(List.of("Retry-After", "WWW-Authenticate"));
        cors.setAllowCredentials(false);
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }

    @Bean
    SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http.cors(Customizer.withDefaults());
        http.authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/invoices/**")
                .hasAuthority("SCOPE_invoice:read")
            .anyRequest().denyAll()
        );
        http.oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

This is an **illustrative skeleton**, not a complete production configuration. You must add imports, dependencies, and `JwtDecoder` config; the API must validate **issuer, trusted signatures/keys, `invoice-api` audience, timestamps, and token type/profile**—not just scope. Invoice records still need owner/tenant checks in the service layer. If a gateway also handles CORS, avoid duplicate or conflicting CORS headers across layers.

**Key points to note:**

- `http.cors(...)` integrates Spring CORS handling ahead of security controls that would otherwise break preflight, without exposing business endpoints to every origin.
- `setAllowedOrigins` expects **exact origins**, not substring patterns or arbitrary wildcards.
- `setAllowedHeaders` requires `Authorization` for bearer requests; include `DPoP` if endpoints actually use DPoP proofs.
- `setAllowCredentials(false)` assumes no cross-origin cookies; switching to cookies requires updating **CORS, sessions, and CSRF defenses** together, not flipping a single boolean.
- The example authorizes only **GET**. For `POST`/`PUT`/`PATCH`/`DELETE`, enforce matching scope, CSRF, and business rules—never use `anyRequest().permitAll()` to fix frontend issues.
- If Spring Security also handles state-changing cookie endpoints, evaluate the actual security filter chain; **never blanket-disable CSRF** when any path uses cookies or browser-attached credentials.
- Non-browser callers like `curl` without `Origin` can still hit the backend; token validation must still execute. CORS is not an authorization layer for non-browser clients.

### If the frontend switches to cross-origin session cookies

Setting `allowCredentials=true` with a fixed origin is only **part of the setup**. Browsers must also call with `credentials: "include"`, cookies need proper flags, and the API/BFF must enforce **CSRF protection**. Never combine wildcard origins with credentialed responses. If a service accepts both bearer tokens and cookies, isolate filter chains and endpoints cleanly so neither credential bypasses the other's policy.

## 11. DPoP/mTLS and other API transports

### DPoP: not just an arbitrary header

**DPoP (RFC 9449)** lets clients generate a private-key-signed proof JWT binding access token usage to an HTTP method, URI, and token hash per profile. A request to an RS may include:

~~~http
GET /api/invoices/42 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Authorization: DPoP <sender-bound-access-token-redacted>
DPoP: <signed-proof-jwt-redacted>
~~~

For cross-origin browser requests, the `DPoP` header must also be permitted by CORS policy:

~~~http
Access-Control-Allow-Headers: Authorization, DPoP, Content-Type
~~~

**Allowing the `DPoP` header in CORS does not mean the RS verified the proof.** The RS must verify the proof signature, public key/binding to the access token, `htm`, `htu`, `iat`, `ath`, and anti-replay/nonce per spec. If a proxy rewrites URLs, supply the **verified external URI** rather than trusting client-supplied forwarded headers.

DPoP mitigates theft of **the token string alone**; if an attacker can invoke the private key or execute malicious scripts inside the browser client, risk remains. CORS cannot stop XSS from signing proofs inside an allowlisted origin.

### mTLS: which hop owns the certificate?

With **certificate-bound access tokens** (RFC 8705), the RS must verify the token binds to the client certificate per profile. When a gateway terminates client mTLS and opens a new backend connection using the gateway's certificate, **the backend hop's certificate does not prove the original client certificate**. Define where token-binding validation happens and use a trusted mechanism to attest context downstream.

**CORS and mTLS solve different problems:** CORS restricts cross-origin JavaScript from reading responses; mTLS authenticates transport channels/client keys and binds tokens at the transport layer. Neither replaces the other.

### WebSockets: do not expect Fetch-style CORS preflight

Browsers using the `WebSocket` API perform an HTTP handshake with an `Origin` header, yet **do not run Fetch's `OPTIONS` CORS preflight**. WebSocket servers must:

- Authenticate sessions/tokens per design and validate `Origin` for browser clients as an **additional defense layer**.
- Never treat `Origin` as identity (non-browser clients can forge it).
- Avoid placing long-lived access tokens in URLs/queries because URLs get logged.
- Consider session cookies paired with CSRF/Cross-Site WebSocket Hijacking defenses, or **short-lived, single-use, context-bound** tickets when appropriate.
- Never assume browser `WebSocket` constructors let you set arbitrary `Authorization` headers like `fetch`; design the authentication protocol explicitly.

### Server-Sent Events (SSE)

The browser's native `EventSource` API does not let JavaScript configure arbitrary `Authorization` headers like `fetch`. Cross-origin SSE requires matching CORS; if using cookies, configure `withCredentials`/`credentials` plus CSRF/session policies. Use a same-origin BFF or `fetch` streaming when headers are needed, rather than pushing bearer tokens into query URLs just to "simplify" SSE.

## 12. Diagnosing CORS errors without breaking security

When the frontend hits `TypeError: Failed to fetch` or a CORS warning, resist adding `Access-Control-Allow-Origin: *`. Check systematically:

1. **Verify the real origin:** scheme, host, and port of the page; never confuse internal backend URLs with public origins.
2. **Inspect the Network tab:** did the browser send `OPTIONS`, what URL/method/headers did preflight request, and what came back?
3. **Check preflight response:** does `Access-Control-Allow-Origin` match the origin, and do `Allow-Methods` and `Allow-Headers` allow `Authorization`/`Content-Type`/`DPoP` as needed?
4. **Check the actual request:** if OPTIONS succeeded, did the API receive GET/POST with the expected bearer/cookie?
5. **Check actual and error responses:** do `200`, `401`, `403`, `429`, and gateway error responses carry matching CORS headers?
6. **Check credential mode:** does the SPA send Bearer headers or rely on cookies? If cookies, verify `credentials: "include"`, exact origin, `ACAC: true`, and cookie flags.
7. **Check gateway/CDN/cache:** were CORS headers stripped/duplicated, is `Vary: Origin` right, and did cross-origin redirects alter the request?
8. **Separate token errors from CORS errors:** if the API returns 401 for wrong `aud`, **do not "fix" it by loosening CORS**; fix the token/profile/AS and keep the API failing closed.
9. **Test in a real browser:** `curl` and Postman show raw headers yet **do not simulate browser CORS enforcement**.
10. **Protect secrets while debugging:** never paste access or refresh tokens into issues, Network screenshots, console dumps, or third-party tools.

### Three commonly misdiagnosed scenarios

| Observation | Possible Cause | Right Check |
|---|---|---|
| `OPTIONS` returns 401; `GET` never fires | Auth middleware blocks preflight | Run CORS filter ahead of auth on preflight without opening `GET`/`POST` |
| `GET` logs 401 on server; SPA sees only CORS error | Missing CORS headers on error response | Fix error/gateway CORS while **keeping 401** for bad tokens |
| `GET` returns 200 in Postman; SPA fails CORS | Postman skips browser CORS; Origin/headers differ | Test from browser on actual origin; inspect preflight and response |

To inspect preflight from the command line in development:

~~~bash
curl -i -X OPTIONS 'https://api.example.test/api/invoices/42' \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: GET' \
  -H 'Access-Control-Request-Headers: authorization'
~~~

This command inspects **the headers the server returns**, yet does not prove a browser will permit the request: Fetch rules, credential modes, redirects, caches, and live browser policies still apply. Never include real bearer tokens in commands whose output will be shared.

## 13. Test matrix for CORS and token transport

Assume the system uses:

~~~text
SPA allowed:    https://app.example.test
SPA untrusted:  https://attacker.invalid
Invoice API:    https://api.example.test
Issuer:         https://auth.example.test
JWT audience:   invoice-api
Required scope: invoice:read
~~~

| Scenario | Setup | Expected Outcome |
|---|---|---|
| **Valid Bearer CORS** | Allowed SPA sends GET with `Authorization` | Browser preflight passes; API validates token; JS reads data if authorized |
| **Untrusted origin** | Script on `attacker.invalid` calls Invoice API | Browser blocks JS from reading response if CORS disallows; API still checks token independently |
| **Missing `Authorization` in Allow-Headers** | Preflight requests `authorization` | Browser blocks actual request; fix header policy rather than disabling auth |
| **Preflight gets 401** | Auth filter intercepts `OPTIONS` | Order CORS/preflight properly; GET still demands bearer |
| **Error missing CORS** | Expired token gets 401 without ACAO | Add CORS on 401 responses without turning errors into 200 |
| **Token wrong issuer** | Bearer JWT from unknown AS | Resource Server rejects with 401 regardless of valid CORS |
| **Token wrong audience** | `aud=profile-api` calls Invoice API | 401; never use CORS to skip audience checks |
| **Token missing scope** | `aud=invoice-api`, only `invoice:write` | 403 when endpoint requires `invoice:read` |
| **Wrong tenant/owner** | Valid token requests another tenant's invoice | 403/404 per policy; no data leakage |
| **Credentialed cookie with wildcard origin** | `credentials: include` and ACAO `*` | Browser refuses to expose credentialed response |
| **Cookie + arbitrary origin reflection** | Attacker site triggers request; server echoes Origin and `ACAC: true` | Test flags dangerous config; block unpermitted origins |
| **CSRF with cookies** | Cross-site form triggers state-changing POST | API blocks CSRF regardless of browser response readability |
| **XSS on allowed SPA** | Malicious script executes in permitted origin | CORS does not stop XSS; XSS/token protections must hold |
| **Backend/`curl` from any origin** | Non-browser sends bearer token | Never treat Origin/CORS as auth; API validates token |
| **CORS caching** | Origin-varying response cached at CDN | Proper cache keys/`Vary`; no cross-user/origin leaks |
| **Token response at AS** | Public SPA exchanges code with PKCE via cross-origin fetch | AS enforces client-origin CORS while checking PKCE/grant; token response is `no-store` |
| **DPoP proof** | `DPoP` header sent via cross-origin browser | CORS permits header cleanly; RS **still** verifies proof and token binding |
| **mTLS through proxy** | Gateway terminates client TLS before backend | Never treat backend-hop cert as original client proof without an explicit contract |
| **WebSocket cookie session** | Untrusted page opens socket | Server validates Origin, session, and CSWSH defense; does not rely on OPTIONS CORS |
| **Cross-origin SSE** | Native EventSource needs auth | Use proper session/BFF/streaming rather than long-lived tokens in query strings |
| **Tokens in logs** | Inspect proxies, APM, error reports | Zero raw bearer or refresh tokens |

## 14. Case study: from CORS failure to secure design

A team operates:

~~~text
Frontend:  https://app.example.test
API:       https://api.example.test
AS:        https://login.example.test

API security:
  aud   = invoice-api
  scope = invoice:read
  token = JWT Bearer, 15-minute TTL
~~~

The frontend sends `fetch` with `Authorization: Bearer ...`. Chrome reports a preflight error; server logs show `OPTIONS /api/invoices/42 -> 401`. A developer proposes allowing all origins, enabling `Access-Control-Allow-Credentials: true`, and disabling Spring Security on `/api/**`.

**Q1: What is the root cause?**

**The authentication layer rejected the `OPTIONS` preflight**, even though preflights do not carry the real request's bearer token. The CORS handler must run at the right order with an allowlist for origin, method, and `Authorization` header. A 401 on preflight does not mean the access token is bad.

**Q2: Should authentication be disabled on `/api/**`?**

**No.** Handle `OPTIONS` under CORS policy only; actual `GET/POST` requests still require JWT/opaque validation, audience, scope, and invoice permissions. Making the entire API anonymous creates a far worse vulnerability than the original frontend error.

**Q3: Is `Access-Control-Allow-Credentials: true` needed?**

If the SPA only **explicitly attaches bearer access tokens** in `Authorization` without cross-origin session cookies, it is usually **unnecessary**. If cookies are added, re-evaluate credentials mode, cookie policy, and CSRF. Never enable ACAC just because the word "token" is involved.

**Q4: Why won't `Access-Control-Allow-Origin: *` solve it?**

A wildcard fixes neither `Authorization` missing from preflight headers nor auth middleware blocking `OPTIONS`, does not validate tokens, and is invalid for credentialed CORS responses. Use a trusted origin allowlist rather than opening access unconditionally.

**Q5: After fixing CORS, the API returns 401 for a token with `aud=profile-api`. Should it be allowed since the user is already signed in?**

**No.** That token is not meant for the Invoice API; obtain an access token with the right resource/audience from the AS per grant rather than dropping audience validation.

**Q6: An attacker page submits a form POST carrying the user's cookie; CORS stops it from reading the response. Is the account safe?**

**No.** If the browser attaches cookies and the API lacks CSRF defenses, the request can still mutate state even though the response cannot be read. Enforce CSRF defenses and business checks.

**Q7: If an access token leaks in the browser console, does restricting CORS to the app origin stop an attacker using `curl`?**

**No.** `curl` ignores CORS. Handle the token leak, revoke where possible, enforce tight TTL/scope/audience and API protections, and consider DPoP/mTLS based on risk.

## 15. Pre-deployment checklist for CORS and token transport

1. **Identify real origins:** What scheme/host/port do SPA, BFF, API, and AS use? Which pairs are cross-origin yet same-site?
2. **Choose a credential model:** JS-attached Bearer, browser-attached cookie, or server-side BFF tokens? Are multiple mechanisms being mixed on one endpoint?
3. **Configure preflight:** Are `OPTIONS`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` handled **before authentication** without demanding bearer tokens?
4. **Restrict origins:** Is there an exact allowlist without blind origin reflection, `null` trust, or wildcards on sensitive endpoints?
5. **Exact request/response headers:** `Authorization`, `Content-Type`, `DPoP` if needed; `Access-Control-Allow-Origin` on both successes and errors; proper `Vary: Origin`?
6. **Clear credential policy:** Is `credentials: "include"` used? If so, are ACAC, `Secure`/`HttpOnly`/`SameSite` cookies, and CSRF protections aligned?
7. **Never confuse CORS with authentication:** Does the Resource Server still validate `iss`, signature/introspection, `aud`, `exp`, token type/profile, scope, tenant, and owner?
8. **Never confuse CORS with XSS/CSRF:** Are output encoding, CSP defense-in-depth, Origin/CSRF-token policies, and safe state-changing methods enforced?
9. **Choose the right OAuth flow:** Does the public SPA use Authorization Code + PKCE per AS, with token-endpoint CORS if required and zero client secrets in the SPA?
10. **Protect tokens in transit:** HTTPS/TLS, gateway–backend trust boundaries, no tokens in URLs, logs, analytics, or untrusted redirects?
11. **Manage token lifecycle:** Minimal access-token TTL/scope/audience, protected/rotated/sender-constrained refresh tokens per profile, and RS revocation enforcement where needed?
12. **Account for special protocols:** Do DPoP/mTLS proxies, WebSockets, and SSE have dedicated auth designs rather than relying on OPTIONS preflight?
13. **Correct operations and caching:** Are CORS headers intact across gateways/CDNs, `Vary` and `Cache-Control` accurate, and logs secret-free?
14. **Negative testing:** Disallowed origins, missing `Authorization` in ACAH, 401 preflights, 401 responses missing ACAO, wrong audience/scope, cookie CSRF, XSS, and non-browser tool access?

**Key takeaway:** **CORS answers "JavaScript from which origin may read this response in a browser?"**; **OAuth token validation answers "is this token valid, meant for this API, and what scopes does it grant?"**; **authorization answers "what may this principal/client do on this specific object?"**; while **TLS and token protections** reduce theft in transit or at rest. Safe token transport requires getting **all four layers right**, never slapping on wildcard CORS or turning off authentication to silence frontend errors.

### Standards and references

- **WHATWG Fetch Standard — CORS protocol:** Origins, preflight, credentials mode, response checks, and CORS headers.
- **RFC 6454 — The Web Origin Concept:** origin definition and same-origin rules.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** sending access tokens via `Authorization` headers and bearer transport threats.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** token endpoints, access/refresh tokens, and grants.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** protecting public client authorization code exchanges.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth and token security controls.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** token profile, issuer, audience, scope, and token typing.
- **RFC 7662 — OAuth 2.0 Token Introspection:** opaque/reference token state.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens and DPoP proofs.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** client-certificate binding.
- **OWASP Cross-Origin Resource Sharing (CORS) / Cross-Site Request Forgery / HTML5 Security Cheat Sheets:** configuring origins, cookies, CSRF, and web token protections.
