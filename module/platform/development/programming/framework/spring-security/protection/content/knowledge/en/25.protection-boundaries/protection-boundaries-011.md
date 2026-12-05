# Limits of CORS and Response Headers for Non-Browser Clients

In the **SPRING_SECURITY_HTTP_PROTECTION** module, we configure CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection to defend Spring Security applications. One mistake that leads to severe vulnerabilities is **confusing a browser-enforced mechanism with a server-enforced security policy binding every HTTP client**.

For example, suppose an API allows only JavaScript running on `https://dashboard.example.test` to read responses via CORS. That **does not** stop `curl`, Postman, mobile apps, Java `HttpClient`, or bots from calling the API from elsewhere. If the API returns secret data merely because `Origin` looks right, or lacks authentication/authorization, CORS cannot save the system.

Conversely, never jump to "every response header is meaningless outside browsers." `Cache-Control` instructs HTTP caches and intermediaries; `WWW-Authenticate` drives authentication challenges; `Retry-After` guides cooperative HTTP clients; and `Content-Type` and `Content-Disposition` influence how many clients handle payloads. Distinguish **protocol standards**, **specific client behavior**, and **where security policies are actually enforced**.

This lesson belongs to the **Protection Boundaries** chapter and focuses on these questions:

- What does CORS actually protect, and why can a request without `Origin` still be valid?
- Which security response headers primarily guide browsers, and which affect HTTP caches, proxies, or SDKs?
- For non-browser clients, which controls are mandatory on the server, API gateway, network, and service?
- In Spring Security Servlet and WebFlux, how do you configure and test so you **never mistake CORS or header policies for authorization**?

Examples use Java 17+, Spring Boot 3.x, and Spring Security 6.x; Servlet and Reactive snippets are **independent implementations**. Origins, routes, users, and hosts ending in `example.test` are illustrative placeholders, not live deployed endpoints.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the **Same-Origin Policy (SOP)**, CORS preflights, CORS response validation, and the meaning of `Origin` / `Access-Control-*`.
2. Distinguish **the ability to send an HTTP request** from **a browser script's permission to read the response**.
3. State accurately how CORS behaves with `curl`, Postman, Java/Go/Python SDKs, server-to-server callers, mobile apps, and bots.
4. Explain why `Origin`, `Referer`, and `Sec-Fetch-*` are meaningful when emitted by genuine browsers yet **never authenticate an arbitrary HTTP client**.
5. Distinguish CORS from authentication, authorization, CSRF, `SameSite` cookies, CSP, HSTS, `X-Frame-Options`, and HTTP firewalls.
6. Describe the enforcement scope of `Content-Security-Policy`, `X-Frame-Options`, `Strict-Transport-Security`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, and cross-origin isolation headers.
7. Avoid overgeneralizations: some non-browser clients honor HSTS/cookies/caching, and HTTP caches are not necessarily browsers.
8. Design APIs defended by **verified credentials, scopes/roles, owner/tenant authorization, input validation, quotas**, and network policies.
9. Configure CORS with exact allowlists, credential policies, and preflight handling in Spring Security Servlet and WebFlux.
10. Test with MockMvc/WebTestClient, real browsers, and non-browser clients to demonstrate the difference between CORS and server-side permissions.
11. Diagnose 401/403 from authorization/CSRF, console CORS errors, 429 from rate limits, 413 from body limits, and 503 from overload.
12. Explain why WebSocket, SSE, webhooks, server-side HTTP fetches, and reverse proxies each require separate threat modeling.

## 2. Start from Trust Boundaries, Not Header Names

Suppose DocumentHub handles these flows:

```mermaid
flowchart LR
    W["Browser at dashboard.example.test"] --> E["HTTPS ingress / API gateway"]
    N["curl, SDK, mobile, bot"] --> E
    H["Webhook partner"] --> E
    E --> S["Spring Security: authn, CSRF, authorization"]
    S --> D["Service: owner/tenant, validation, quotas"]
    D --> DB["Database and private storage"]
    D --> OUT["Outbound HTTP client"]
    OUT --> F["Egress gateway / approved destinations"]
    S --> RESP["HTTP response + headers"]
    RESP --> W
    RESP --> N
```

There are **at least four distinct boundaries**:

1. **Internet → ingress:** who may open connections, how many bytes, at what rate, and through which TLS/HTTP parser?
2. **Request → Spring Security:** are credentials valid, does the caller hold required roles/scopes, and do unsafe browser requests carry CSRF tokens?
3. **Security context → business resource:** does the user have permission on *this specific document ID* and tenant, rather than merely the endpoint type?
4. **Response → client:** will the client/browser interpret the payload as script, document, download, or data? Which response headers take effect in that client?

CORS and most browser security headers sit primarily at **boundary 4**, even though the server emits them. Authentication, authorization, quotas, and request parsing sit at **boundaries 1–3**. Never swap a mechanism at boundary 4 in place of boundaries 1–3.

### 2.1. Distinguishing Three Actions

| Action | Who Can Do It? | Primary Deciding Mechanism |
| --- | --- | --- |
| **Send a request** to a public network URL | Browsers, HTTP clients, and bots within their networking capabilities | Network controls, TLS, ingress, server routing; browsers add extra restrictions |
| **Have the server execute logic or return data** | Callers admitted by the server | Authentication, authorization, validation, request-size/quota policies |
| **Allow browser JS to read a cross-origin response** | Scripts on origins permitted by SOP/CORS | Browser enforcement based on the server's CORS policy |

A `403` response is a server/filter decision about permissions, CSRF, or another rule. A **CORS error in DevTools** means the browser blocked JavaScript from reading the response—**it does not prove the server rejected the request or avoided side effects**.

### 2.2. Example Threat Scenario

User Alice is signed in to `https://api.example.test` with a session cookie. Another site `https://promo.example.test` tries to send a POST changing her billing address.

- CORS may stop scripts on `promo` from reading the response.
- The browser may **still send certain cross-origin requests**, especially "simple requests," depending on browser rules and cookie settings.
- If the API relies on ambient session cookies without CSRF protection, the request can mutate state even though JavaScript cannot read the response.
- CSRF tokens and Origin/Fetch Metadata checks per threat model defend against forged state changes.
- Authorization must still verify which records Alice is allowed to edit.

Conversely, an internal service calling `https://api.example.test` with `HttpClient` is not governed by browser SOP/CORS; the API must enforce authn/authz independently.

## 3. How Same-Origin Policy and CORS Actually Work

An **origin** is the tuple **scheme, hostname, and port**. For example:

| URL | Compared to `https://dashboard.example.test` |
| --- | --- |
| `https://dashboard.example.test/home` | Same origin |
| `https://dashboard.example.test:443/home` | Same origin via default HTTPS port |
| `http://dashboard.example.test/home` | Different origin (scheme) |
| `https://api.example.test/data` | Different origin (host) |
| `https://dashboard.example.test:8443/data` | Different origin (port) |
| `https://other.example.test/data` | Different origin even if same site |

**Site** in `SameSite` cookies is not identical to **origin** in CORS. Two subdomains of the same site are still two distinct origins.

### 3.1. SOP Does Not Block All Cross-Origin Network Traffic

Browsers have long supported cross-origin interactions such as page navigation, links, image tags, forms, and subresource loads. SOP primarily restricts one origin from **reading sensitive data/DOM belonging to another origin**. CORS lets servers selectively relax cross-origin read restrictions for browser scripts under policy.

Hence, "without CORS, another website cannot send requests to my API" is **false**.

### 3.2. Typical CORS Requests and Responses

Suppose a legitimate frontend at `https://dashboard.example.test` sends:

```http
GET /api/me HTTP/1.1
Host: api.example.test
Origin: https://dashboard.example.test
Cookie: JSESSIONID=...
```

The server may reply:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://dashboard.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: no-store

{"displayName":"Alice"}
```

When using `fetch(..., { credentials: "include" })`, the browser allows scripts to read the credentialed CORS response only when CORS rules match. **The server must still verify the session and access permissions**, even for an allowlisted origin.

### 3.3. Preflight Occurs Only When Required by Browser Policy

For a POST carrying `Content-Type: application/json` and a custom CSRF header, browsers typically send a preflight first:

```http
OPTIONS /api/documents HTTP/1.1
Host: api.example.test
Origin: https://dashboard.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
```

An allowing response looks like:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://dashboard.example.test
Access-Control-Allow-Methods: GET,POST
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Browsers evaluate the preflight before sending the **actual request** for preflighted requests. Preflights usually omit business credentials; Spring Security must process CORS preflights in the right order. Even so, **the actual POST must still pass session/authentication, CSRF, and object authorization**.

Not all cross-origin requests trigger preflights: "simple requests" matching allowed methods, headers, and content types are sent directly, and the browser checks response-reading permission afterward.

### 3.4. CORS Does Not Make Server-to-Server Requests "Valid" or "Invalid"

A Java HTTP client has no concept of running inside Origin A under Browser B's SOP. It sends requests straight through with no preflight, and can omit `Origin` or set any value it chooses.

That **does not mean servers cannot check `Origin` on browser-specific flows**. Origin/Fetch Metadata checks can reinforce CSRF defense on browser endpoints. Yet if a non-browser client deliberately forges headers, **headers never prove it is a browser or a controlled origin**. Never use `Origin` to authenticate servers or grant data access.

## 4. Thought Experiment: Same API Called from a Browser vs. `curl`

Suppose DocumentHub returns documents only for valid Bearer tokens while restricting CORS to one dashboard origin. The examples below **illustrate tests against an authorized server you own**.

### 4.1. Native HTTP Clients Need No CORS Preflight

```bash
# Unauthenticated: expects 401 from a real API.
curl -i "https://api.example.test/api/private/documents/42"

# With a valid Bearer token (issued in a test environment).
# No Origin header or OPTIONS preflight is required.
curl -i \
  -H "Authorization: Bearer $TOKEN" \
  "https://api.example.test/api/private/documents/42"
```

If `TOKEN` is valid **and authorized for document 42**, the API returns 200; if unauthorized for that document, it must still return 403/404 per policy. Missing `Origin` **is not a reason to reject non-browser APIs by default**.

### 4.2. Native Clients Can Send Forged `Origin` Headers

```bash
curl -i \
  -H "Origin: https://untrusted.example.test" \
  -H "Authorization: Bearer $TOKEN" \
  "https://api.example.test/api/private/documents/42"
```

Spring CORS may omit `Access-Control-Allow-Origin` or reject the request depending on configuration. Yet **even if the server checks `Origin` to deny one request**, it is still not identity authentication. Any client can **omit `Origin`** or supply an allowlisted one:

```bash
curl -i \
  -H "Origin: https://dashboard.example.test" \
  -H "Authorization: Bearer $TOKEN" \
  "https://api.example.test/api/private/documents/42"
```

Client-chosen header text does not prove the request came from scripts on `dashboard.example.test`. If a server exposes sensitive data based on this header alone, the primary control sits at the wrong boundary.

### 4.3. Missing ACAO Does Not Hide Responses from `curl`

A response lacking `Access-Control-Allow-Origin` stops another page's JavaScript from **reading** it in a browser, yet `curl` receives the HTTP status, headers, and body normally once the server sends them. CORS operates only when the client is a user agent enforcing browser CORS rules.

### 4.4. Manual OPTIONS Does Not Emulate Browser Enforcement

```bash
curl -i -X OPTIONS \
  -H "Origin: https://dashboard.example.test" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token" \
  "https://api.example.test/api/documents"
```

This command helps **inspect the server's CORS headers**, yet `curl` will not enforce a failed preflight by blocking a subsequent POST the way a browser does. To prove JavaScript is blocked by SOP/CORS, use real **browser integration tests**, not `curl -X OPTIONS` alone.

## 5. Common Misconceptions About CORS

| Claim | True or False? | Brief Explanation |
| --- | --- | --- |
| "CORS is authentication." | **False** | Origins are not user/service identities and can be forged by non-browser clients. |
| "Disallowing origin X in CORS blocks all HTTP clients at X." | **False** | CORS is primarily browser-enforced, not a network ACL. |
| "A rejected CORS preflight guarantees POST causes no side effects." | **False** | Many cross-origin requests skip preflight; CSRF is a separate boundary. |
| "Non-browser clients do not need preflights." | **Usually true** | Native HTTP libraries are not bound by browser CORS protocols. |
| "Permitting CORS grants permission to read documents." | **False** | Authn, authz, and object-level permissions are still required. |
| "`Access-Control-Allow-Credentials: true` creates a session cookie." | **False** | It lets browsers read credentialed CORS responses when other rules match; it creates no authentication. |
| "`Access-Control-Allow-Origin: *` with `Allow-Credentials: true` works in browsers." | **False** | Browsers reject wildcard origins on credentialed CORS responses. |
| "An API with no browser clients may need no CORS config." | **True depending on architecture** | Pure server-to-server/native mobile APIs do not need CORS as a security layer, though authn/authz/TLS remain mandatory. |
| "CORS failed in DevTools proves the server returned 403." | **False** | Browsers may block JS reads regardless of network status; check server/ingress logs. |
| "CORS blocks SSRF in Java `WebClient`." | **False** | SSRF involves outbound server sockets; browser CORS does not govern them. |
| "Another page on the same site always shares the same origin." | **False** | `SameSite` cookies and SOP/CORS define "site" and "origin" differently. |
| "Response headers are trivial hints." | **False** | Browsers and caches enforce many strictly; understand each client and header's semantics. |

## 6. Response Headers Do Not Share the Same Enforcement Scope

A response header is metadata sent by the server to clients and intermediaries. **It is not an OS-level command enforced identically by every piece of software receiving it.** A modern browser enforces policies strictly, a CLI simply prints headers, an HTTP cache obeys caching rules, and an SDK may honor or ignore headers depending on its implementation.

The table below distinguishes **where enforcement primarily happens** and **key limitations**:

| Header / Group | Typically Enforced or Used By | Primary Purpose | Cannot Be Inferred |
| --- | --- | --- | --- |
| `Access-Control-Allow-Origin`, `Allow-Methods`, `Allow-Headers`, `Allow-Credentials` | Browser CORS engines | Controls cross-origin JS access per policy | Authn/authz, IP firewall, or blocking `curl` |
| `Content-Security-Policy` | Browsers / CSP-aware agents | Restricts script/resource loading, execution, and framing in browsers | Network restrictions on Java `HttpClient`, or zero backend XSS/SSRF |
| `Content-Security-Policy-Report-Only` | Browsers supporting CSP reports | Collects violation telemetry before enforcing | Scripts were actually blocked |
| `X-Frame-Options` | Browsers / frame-aware clients | Blocks or limits framing in supporting browsers | Backend authorization or all UI-redress vectors |
| `Strict-Transport-Security` | Browsers and HSTS-aware HTTP clients | Remembers HTTPS-only preference for the hostname | Every client, proxy, and backend hop uses TLS automatically |
| `X-Content-Type-Options: nosniff` | Primarily browsers | Limits MIME sniffing on resource loads | Uploaded files were scanned for malware/content |
| `Referrer-Policy` | Supporting browsers / user agents | Controls `Referer` data sent on navigation/fetch | URLs with secrets stayed out of logs/history |
| `Permissions-Policy` | Supporting browsers | Restricts web-platform device/feature APIs | Native mobile apps are blocked from OS camera/mic permissions |
| `Cross-Origin-Resource-Policy` (CORP) | Browsers in cross-origin / no-CORS loads | Restricts cross-origin resource loading | API servers block non-browser HTTP clients from reading data |
| `Cross-Origin-Opener-Policy` (COOP) | Browsers | Isolates browsing context groups and cross-window refs | Server processes are sandboxed |
| `Cross-Origin-Embedder-Policy` (COEP) | Browsers | Governs cross-origin embedding and isolation | Server-side HTTP clients are constrained |
| `Set-Cookie; Secure; HttpOnly; SameSite` | Browsers / cookie-aware clients per support | Cookie scope, lifetime, and ambient sending | Cookies are inherently secure auth, or every SDK enforces `SameSite` |
| `Cache-Control`, `Expires`, `ETag`, `Vary` | Browsers, HTTP caches, proxies, CDNs, caching SDKs | Freshness, caching, and variant separation | Downloaded data was revoked, or API authorized the user |
| `Content-Type` | Browsers and many HTTP clients/parsers | Declares media type of the representation | Server/client verified the file is harmless |
| `Content-Disposition` | Browsers / download tools and some clients | Suggests inline vs. attachment and filename | OS path/filename safety on every client |
| `WWW-Authenticate` | Auth-capable HTTP clients | Announces auth scheme/realm on challenge | Credentials are granted or object permissions checked |
| `Retry-After` | Cooperative clients / proxies | Suggests wait duration after status codes like 429/503 | Server actually enforces rate/concurrency quotas |
| `RateLimit-*` (per active profile) | API consumers / SDKs understanding semantics | Communicates rate/quota state | Malicious clients stop sending requests |
| `Server` or `X-Powered-By` | Clients / diagnostics | Software or proxy metadata | Security enforcement exists, or hiding headers fixes bugs |

**Distinguish "HTTP-compliant caches can or must obey directives" from "every non-browser client behaves safely."** Independent clients may ignore caching or response hints; never rely on voluntary client compliance to withhold secrets from callers already sent the body.

### 6.1. Headers Are Protocol Metadata, Often Enforced by the Receiver

Sample response:

```http
HTTP/1.1 200 OK
Content-Security-Policy: default-src 'self'; script-src 'self'
Cache-Control: no-store
X-Content-Type-Options: nosniff
Content-Type: application/json

{"status":"ok"}
```

- Browsers do not apply this `Content-Security-Policy` as a "backend outbound firewall." CSP works best on **HTML documents/contexts where browsers execute policies**. Putting CSP on a JSON API response **does not add CSP to the HTML page** on the frontend origin.
- A compliant cache obeys `Cache-Control: no-store`, while a malicious client can still save any bytes it receives regardless of headers.
- `nosniff` affects browser resource sniffing, not whether a Java JSON parser rejects business-invalid payloads.
- `Content-Type: application/json` declares format, never replacing schema validation, authentication, or data classification.

### 6.2. Response Headers Never Stop Inbound Connections Retroactively

Once a server sends private data to an unauthorized caller, **attaching a browser-only header cannot take those bytes back**. The breach already happened at the authentication, authorization, or data boundary.

A far better check than "is the header present?" is: **does a request from an unauthorized caller cause the service to read or return private bytes?** Inspect server behavior, not just DevTools.

## 7. CSP: Affects Primarily Browser Execution Contexts

Suppose DocumentHub displays user-entered document titles. If templates or DOM code interpret input as HTML/script, XSS occurs. **Primary mitigation** is contextual output encoding/sanitization, safe DOM APIs, and eliminating unsafe sinks. CSP adds browser-enforced restrictions on script/resource execution.

### 7.1. Sample CSP for an HTML Page

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

Meaning:

- `default-src 'self'` sets the fallback for multiple resource types.
- `script-src 'self'` limits script sources per policy, though it does not eliminate exploitable same-origin scripts or gadgets.
- `object-src 'none'` disables plugins/objects.
- `base-uri 'self'` restricts `<base>` targets.
- `frame-ancestors 'none'` stops supporting browsers from framing the page.

Modern frontends may also need `connect-src`, `img-src`, `font-src`, `style-src`, nonces/hashes, or trusted partner frames. Build production policies from real data flows and test with `Content-Security-Policy-Report-Only` before wide enforcement.

### 7.2. CSP Does Not Protect Java `WebClient`

Suppose the backend runs:

```java
// Missing destination policy; NEVER pass raw internet input directly.
webClient.get()
         .uri(userProvidedUrl)
         .retrieve()
         .bodyToMono(String.class);
```

Even if frontend HTML emits `connect-src 'self'`, this backend code dials any address the Java network stack can reach. **Browser CSP never applies to Spring `WebClient` sockets.** That is an **SSRF** risk requiring separate destination validation and egress network policy.

### 7.3. CSP Is Neither Encryption Nor Authorization

CSP does not hide JSON bytes already sent to an HTTP reader, does not stop a DB query from returning another tenant's record, and does not make a caller trustworthy. Native HTTP clients ignore CSP and parse responses however they like.

**Exception to keep in mind:** headless browsers (Chromium automation) and mobile WebViews run web engines that can enforce CSP/CORS depending on mode and setup. Do not split clients rigidly into "GUI browsers" vs. "CLI tools"; ask **whether the user agent actually enforces that browser security model**.

## 8. Frame Protection, CORP, COOP, COEP, and Permissions-Policy

These headers tune specific **web-platform** behaviors, not server API authorization.

### 8.1. `X-Frame-Options` and CSP `frame-ancestors`

```http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors 'none'
```

These prevent clickjacking / UI redressing by blocking iframe embedding. Yet `curl` still downloads the HTML freely, and a Java HTTP client has no "iframe" to block. If a partner portal must embed your UI, allowlist specific ancestor origins instead of disabling framing defense globally.

**Distinction:** `frame-src` governs **what your page may embed**; `frame-ancestors` governs **who may embed your page**. They are separate directives.

### 8.2. CORP, COOP, and COEP Have Narrower Scope Than a Server ACL

- **CORP (`Cross-Origin-Resource-Policy`):** lets browsers block cross-origin subresource loads in applicable contexts; does not block Java HTTP clients.
- **COOP (`Cross-Origin-Opener-Policy`):** isolates browsing context groups (such as `window.opener` references).
- **COEP (`Cross-Origin-Embedder-Policy`):** enforces embedding conditions required for cross-origin isolation.

They strengthen web-app isolation against specific browser threats, yet **never authorize document IDs, replace Bearer token verification, guard OS files, or restrict Java outbound traffic**.

### 8.3. `Permissions-Policy` and Browser Hardware Features

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Supporting browsers restrict those web-platform APIs on receipt. Native mobile apps on iOS/Android and Java services are unaffected by this header; they are governed by OS permissions, app sandboxes, and native policies.

### 8.4. Beware "Turning Headers On Just for Scanner Scores"

Never copy COEP, COOP, CORP, or `Permissions-Policy` from a checklist without testing contracts: they can break partner embeds, downloads, SSO popups, or needed assets. Security reviews must state **which threat**, **which responses**, **which browser support**, and **which tests prove core workflows stay intact**.

## 9. HSTS, TLS, and Clients Not Relying on Browser HSTS State

`Strict-Transport-Security` instructs HSTS-aware user agents to enforce HTTPS for that hostname for the specified duration once received over valid HTTPS.

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

### 9.1. Do Not Assume HSTS Forces Every HTTP Client onto TLS

- Browsers with HSTS cache/preload entries automatically upgrade HTTP URLs for that host to HTTPS.
- Some non-browser clients **can opt into HSTS** when explicitly configured with HSTS state.
- Many SDKs and CLIs maintain no HSTS cache and ignore browser-style HSTS rules.
- Raw TCP/HTTP clients can still send plain HTTP if the server or network leaves plaintext open.
- Server-to-server calls and JDBC connections do not gain encryption merely because HTML pages send HSTS.

Enforce HTTPS at **TLS terminators/ingress and client transport configurations**, never via HSTS alone.

### 9.2. Enforce TLS at the Connection Boundary

- Serve sensitive endpoints exclusively over HTTPS at public edges; if HTTP exists at all, use strict redirects without serving secrets.
- Provision and verify certificates, hostname verification, TLS versions, and cipher suites.
- API clients must verify server certificates; never disable validation just to "make it connect."
- For service-to-service traffic, evaluate mTLS or gateway/mesh identities per threat model.
- Check TLS between proxies and backends on untrusted internal networks; browser-to-proxy HTTPS does not automatically encrypt the next hop.
- Before setting `includeSubDomains` or `preload`, verify readiness across every subdomain and understand rollback limits.

### 9.3. First-Visit HSTS and Proxy Trust

Browsers record HSTS only over valid HTTPS; without preload, the first plain-HTTP visit still relies on redirects. When TLS terminates at a reverse proxy, apps may see internal HTTP; configure header generation and forwarded headers strictly **for trusted proxy chains**. Never let arbitrary internet clients mark requests secure via spoofed `X-Forwarded-Proto`.

HSTS does not stop CSRF, XSS, BOLA, SQL injection, or native clients holding valid credentials.

## 10. Nosniff, Referrer-Policy, Content-Disposition, and Cookie Directives

### 10.1. `nosniff` Restricts Only Certain Browser MIME Sniffing

```http
X-Content-Type-Options: nosniff
Content-Type: application/octet-stream
Content-Disposition: attachment; filename="report.pdf"
```

When returning uploaded files, these headers reduce browser active-content sniffing risks. They do **not**:

- Verify magic bytes or file signatures.
- Scan for malware.
- Protect vulnerable native PDF/HTML parsers.
- Prove the recipient owns the file.
- Stop attackers who received the bytes from saving or opening them in other tools.

Primary controls remain **file/content validation, malware scanning per threat model, owner authorization, private storage, and isolated serving origins**.

### 10.2. `Referrer-Policy` Governs Referer Headers, Not Secrets in URLs

`Referrer-Policy` applies to clients honoring it during navigation and fetches. Native clients have no browser navigation history and can send any `Referer` they want.

If URLs contain `?access_token=...` or `?_csrf=...`, secrets still leak into access logs, browser history, CDN metrics, and analytics. **Never put secrets in URLs** rather than leaning on `Referrer-Policy`.

### 10.3. `SameSite`, `Secure`, and `HttpOnly` Are User-Agent Cookie Policies

A cookie:

```http
Set-Cookie: JSESSIONID=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

carries distinct directives:

- `Secure`: in compliant agents, restricts cookies to secure channels (with browser-specific `localhost` behavior).
- `HttpOnly`: blocks JS from reading the cookie via browser APIs; **does not block same-origin XSS scripts from sending cookie-authenticated requests**.
- `SameSite`: governs cross-site cookie attachment per browser rules; neither CORS nor a full replacement for CSRF tokens.
- `Path`/`Domain`: cookie scoping, not business authorization.

Native SDKs can manage cookies, yet **never assume they mirror browser `SameSite`/`HttpOnly` enforcement**; many let code inspect `Set-Cookie` and set arbitrary `Cookie` headers. Servers must validate sessions, expiry, revocation, roles, and resource access.

### 10.4. `Content-Disposition` Is Only a Display/Download Hint

`Content-Disposition: attachment` prompts browsers to download rather than render inline, whereas HTTP clients may ignore it. Never build it from unvalidated raw filenames or use uploaded names as OS paths; use server-generated storage keys, sanitized/encoded display names, and path containment.

## 11. `Cache-Control` and `Vary`: Where "Browser-Only" Is False

`Cache-Control` belongs to HTTP caching semantics honored by multiple intermediaries:

- Browser caches.
- Shared HTTP caches and CDNs.
- Reverse proxies and caching gateways.
- SDKs and clients implementing HTTP caching layers.

Thus it is **wrong** to claim every response header affects only browsers. Yet it is equally **wrong** to treat `Cache-Control: no-store` as absolute secrecy: authorized callers can still save received bytes locally, and misconfigured intermediaries can still misbehave.

### 11.1. Private Data Must Never Cache Across Users

For `GET /api/me` or `GET /api/documents/{id}` returning private data:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Type: application/json

{"tenant":"acme","documentId":"42","title":"Internal"}
```

`no-store` instructs HTTP-compliant caches never to store request/response data, appropriate for sensitive payloads. Public versioned static assets can use long-lived caching to reduce load. **Never force every response into one caching policy** when sensitivity differs.

### 11.2. `Vary: Origin` and Cache Variants

When CORS replies dynamically per allowlisted origin, emit:

```http
Access-Control-Allow-Origin: https://dashboard.example.test
Vary: Origin
```

`Vary: Origin` tells HTTP caches that responses vary by `Origin`. Preflight responses may also need `Access-Control-Request-Method` and `Access-Control-Request-Headers` in `Vary`.

**Never confuse `Vary: Origin` with private-data isolation.** A shared cache keyed only by URL that serves Alice's body to Bob is far worse than a CORS bug; enforce `Cache-Control`, authorization-aware cache keys, and edge policies. If private data is cached publicly and served to unauthorized callers, CORS will not stop `curl` or server clients from reading it.

### 11.3. `Access-Control-Expose-Headers` Does Not Secretize Headers

Cross-origin browser scripts cannot read arbitrary response headers via `fetch`; `Access-Control-Expose-Headers` lets allowed origins inspect specific headers:

```http
Access-Control-Allow-Origin: https://dashboard.example.test
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: Content-Disposition, Retry-After
```

- Browser JS on an allowed origin may need `Content-Disposition` to display filenames.
- SDKs and `curl -i` read any header received over the wire without needing CORS exposure.
- Never put secrets in response headers thinking "they aren't exposed in CORS"—headers are visible in network tools, proxies, logs, and non-browser clients.
- Never place raw tokens, API keys, or credentials in custom headers relying on CORS to hide them.

### 11.4. CORS Preflight Cache Is Not a Data Cache

`Access-Control-Max-Age` tells browsers how long to cache **preflight results** within browser limits—not API response payloads like `Cache-Control`. A cached preflight never lets subsequent requests skip authentication, authorization, or CSRF on the server.

## 12. `Origin`, `Referer`, and Fetch Metadata: Browser Signals, Not Verified Identity

Some systems inspect request headers like:

```http
Origin: https://dashboard.example.test
Referer: https://dashboard.example.test/documents
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty
```

In genuine browsers, these indicate source, context, and fetch mode. `Sec-Fetch-*` are Fetch Metadata headers that normal web page JavaScript cannot forge directly in compliant browsers.

However, **non-browser HTTP clients craft raw bytes and can send arbitrary values**. They are useful for classifying browser requests and adding defense-in-depth CSRF/resource isolation, yet never prove the caller is `dashboard.example.test` or Alice.

### 12.1. Never Use `Origin` as Authentication

Dangerous example:

```java
// DO NOT USE: Origin does not prove access rights.
if ("https://dashboard.example.test".equals(
        request.getHeader("Origin"))) {
    return allPrivateDocuments();
}
```

Any native HTTP client can set `Origin`. Never unlock sensitive data based on an allowlisted `Origin`; require real authentication, roles/scopes, tenant membership, and object-level checks.

### 12.2. Fetch Metadata Policies Should Be Defense in Depth

A Fetch Metadata policy can reject certain unsafe cross-site browser requests by route, mode, and destination. Keep in mind:

- Not all HTTP clients send `Sec-Fetch-*`; native SDKs, older browsers, and proxies behave differently.
- Never grant access merely because `Sec-Fetch-Site: same-origin` is present.
- Define explicit rules for missing/unknown values so mobile or server clients are not broken accidentally.
- Public endpoints, OAuth redirects, webhooks, CORS APIs, and navigations often require reviewed exceptions.
- Same-origin XSS inside a valid browser still sends "valid" Fetch Metadata headers.
- These headers never replace CSRF tokens, authentication, or domain permissions.

### 12.3. IP Headers and Trusted Proxies Are Another Problem

`X-Forwarded-For`, `Forwarded`, and `X-Real-IP` carry client addresses through infrastructure proxies. If a server trusts raw internet headers for rate limits or allowlists, attackers spoof a fresh IP per request.

Define **trusted proxy networks**, strip/overwrite untrusted incoming forwarded headers at ingress, and read client IPs only after trusted-proxy processing. A header named `Real-IP` still proves nothing if external clients can set it.

## 13. CORS and CSRF: Two Separate Protection Layers

CORS primarily governs browser scripts **reading cross-origin responses** and preflights; CSRF defends against browsers with ambient credentials issuing unwanted **unsafe requests**.

### 13.1. Why Never Enable CORS and Turn Off CSRF?

An HTML form can submit a cross-origin POST in cases requiring **no CORS preflight**. When browsers automatically attach session cookies, the server sees a valid session. Without CSRF protection, state mutations happen even though cross-origin JavaScript cannot read the response.

**Right practice:** with browser session/cookie credentials, keep Spring Security CSRF enabled for unsafe methods, supply tokens via form fields or headers properly, and enforce owner authorization.

### 13.2. `SameSite` Is Also Not CORS

`SameSite=Lax/Strict/None` governs site context when browsers attach cookies, with `SameSite=None` generally requiring `Secure` in modern browsers. Two subdomains of the same site remain different origins for CORS; never infer from same-site status that scripts may read cross-origin responses or that CSRF is universally solved.

### 13.3. Cross-Origin Browser SPA Calling a Cookie-Session API

Suppose `https://dashboard.example.test` calls `https://api.example.test` with session cookies:

```javascript
async function renameDocument(id, title, csrfHeaderName, csrfToken) {
  const response = await fetch(
    "https://api.example.test/api/documents/" +
      encodeURIComponent(id) + "/rename",
    {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        [csrfHeaderName]: csrfToken
      },
      body: JSON.stringify({ title })
    }
  );

  if (!response.ok) {
    throw new Error("Unable to rename");
  }
}
```

The server must enforce simultaneously:

1. CORS allowlisting `https://dashboard.example.test` with matching credential policy.
2. `Secure`/`SameSite` session cookies suited to the site topology.
3. CSRF tokens issued and verified via `CsrfTokenRepository`/handlers; frontend never invents tokens.
4. `DOCUMENT_EDITOR` role plus owner/tenant permission on document `id`.
5. Validation of `title`, request-size caps, and rate/quota controls.

**Never place CSRF tokens in URL query strings** to dodge CORS or parser issues; URLs leak into logs, history, and `Referer`.

### 13.4. Where Pure Bearer-Token APIs Actually Differ

If an API accepts only explicitly attached `Authorization: Bearer ...` headers and **never uses browser-attached cookies or HTTP Basic credentials**, it does not share the browser ambient-credential CSRF threat model. It still must defend against credential theft, token replay, scope/owner bypasses, oversized/high-rate abuse, and network threats.

Never disable CSRF just because an endpoint says "REST," "JSON," or "SPA." If tokens live in auto-sent cookies, CSRF risks still apply.

### 13.5. When Preflight Receives 401/403

Spring Security must handle CORS preflights at the right point; preflights usually lack session cookies. If authorization or CSRF rejects before the CORS processor runs, browsers fail even for valid origins.

Use Spring Security's Servlet/Reactive CORS integration and **test real preflights**. Never "fix" preflights by marking all API POSTs `permitAll()` or disabling CSRF; passing preflight is not POST business authorization.


## 14. Protections Non-Browser HTTP Clients Require

For `curl`, Postman, mobile SDKs, background workers, and machine-to-machine APIs, servers cannot rely on clients voluntarily honoring browser CORS/CSP/HSTS headers.

### 14.1. Trusted Authentication and Credentials

Options per use case:

- OAuth2 Access Token / JWT Resource Server: verify signatures or introspection, issuer, audience, expiry, scopes, and token lifecycle.
- Opaque tokens via introspection or securely stored/rotated API keys with replay assessment.
- mTLS authenticating clients/services across controlled network boundaries.
- HMAC signatures + timestamps/nonces/replay defense for partner webhooks.
- Browser session cookies for browser UIs, paired with CSRF and session management per threat model.

A token carries authority only when the server **verifies** it, never merely because an `Authorization` header exists. Never let callers pass `X-User-ID` or `X-Tenant-ID` and treat them as authenticated identity.

### 14.2. Resource- and Action-Level Authorization

`ROLE_DOCUMENT_READER` guards the endpoint category, not whether the caller may read document 42. Domain services and repositories must verify owner, tenant, record state, and action rights before returning bytes. Never use UUID unpredictability in place of authorization.

### 14.3. Integrity, Anti-Replay, and Idempotency

For webhooks and state-changing APIs:

- Verify signatures over exact canonical message representations plus timestamps/nonces per protocol.
- Enforce idempotency keys or deduplication so retries do not duplicate effects.
- Enforce TLS transport and verified endpoint/partner identities.
- Never treat `Origin`, `Referer`, or CORS as partner proof.

### 14.4. Availability Limits and Ingress Defenses

- Request, body, file, and part size caps plus header/connection timeouts.
- Rate limits by API client, tenant, and trusted IP without trusting spoofed forward headers.
- Byte quotas, concurrency limits, and background worker queues.
- Circuit breakers and retry caps toward downstream services.
- File/content validation, path traversal / Zip Slip defenses, and hardened input parsing.
- Authn/authz at gateways **and** domain services where needed, with zero direct-to-origin bypasses.

A non-browser client can ignore `Retry-After` completely and keep hammering. Servers must **enforce 429/503/quotas**, never merely send headers hoping clients back off.

### 14.5. Outbound SSRF Requires Real Network Enforcement

When Java `WebClient` or `HttpClient` fetches a client-supplied URL, browser CORS/CSP headers never block outbound sockets. Primary defenses include fixed destinations or origin allowlists, safe URL parsing, DNS/connect-time IP/redirect controls, and deny-by-default egress. Never treat an allowlisted request `Origin` as permission to dial an arbitrary outbound URL.

## 15. "Hybrid" Clients: Headless Browsers, WebViews, and HTTP Automation

Classifying solely by tool name can mislead:

| Client | Can CORS/CSP/HSTS Apply? | Server Design Guidance |
| --- | --- | --- |
| Chrome/Firefox/Safari tab | Yes, per browser engine and policy | Still require full authn and authz |
| Playwright/Puppeteer via browser engine | Yes when running browser rules; automation can alter modes | Never treat browser rules as API access control |
| Mobile WebView | Can enforce web-platform policies depending on engine/version/bridge | Audit origin, JS bridge, auth, and native app security |
| Native mobile HTTP SDK | No default SOP/CORS; TLS/cookies/caching vary by library | Token/mTLS/authz and strict TLS verification |
| `curl` / Postman | No browser SOP/CORS enforcement; optional HSTS/cache flags may exist | Authn, authz, quotas, network controls |
| Java `HttpClient` / Spring `WebClient` | No default browser SOP/CORS/CSP | TLS/HTTP client config, SSRF/egress controls |
| Inbound webhook client | No browser origin semantics | Verify signatures, anti-replay, partner identity |
| Proxy / CDN cache | May honor `Cache-Control`/`Vary`; not a browser CORS engine | Cache keys, private data rules, auth |
| Browser extension / content script | Uses browser model with special privileges/contexts | Never treat extensions as trusted API clients |
| Electron desktop app | Combines browser contexts with native/network APIs | Separate renderer vs. main process; always authorize on server |

**Principle:** whenever a client can issue direct HTTP requests outside SOP, the server must defend itself. When clients are browser-like, keep browser policies to reduce XSS/cross-origin abuse, **never as substitutes for server authorization**.

## 16. WebSocket, SSE, GraphQL, gRPC, and Webhooks: Never Apply CORS Mechanically

### 16.1. WebSockets Have `Origin` Without Fetch-Style CORS Preflights

Browser WebSocket handshakes send `Origin`. Yet WebSocket protocols **do not use `fetch`-style CORS preflights or `Access-Control-Allow-Origin`**.

If a WebSocket server uses session cookies, another website can try opening a WebSocket to it—enabling **Cross-Site WebSocket Hijacking** unless the server checks `Origin`, credentials, and authorization per threat model. Enforce:

- Server-side handshake `Origin` allowlists for browser clients.
- Appropriate authentication/session/token checks.
- Message-level authorization on channel subscribe/publish actions.
- Size, rate, and concurrency limits across connections and frames.
- CSRF-style threat analysis whenever browsers attach cookies automatically.
- For non-browser WebSocket clients, `Origin` is self-asserted; **never use `Origin` as identity**.

An established WebSocket connection never grants blanket access to all messages; check tenant, channel, and message handlers in application code.

### 16.2. Server-Sent Events (SSE)

Browser `EventSource` cross-origin connections follow SOP/CORS rules per credentials mode; native HTTP stream readers do not. SSE endpoints need stream authentication/authorization, active-subscription limits, keepalive/timeouts, and disconnect cleanup.

### 16.3. GraphQL

GraphQL typically runs over HTTP POST/GET: browser fetches obey CORS, while server-to-server clients bypass CORS. Enforce field/resource authn/authz, query depth/complexity budgets, batch caps, persisted-query rules, and rate/concurrency limits. Never assume "GraphQL allows only our CORS dashboard" protects introspection or private data.

### 16.4. gRPC and gRPC-Web

Native gRPC clients ignore browser CORS. `gRPC-Web` through browsers/proxies may use CORS at the HTTP bridge. Both require TLS/mTLS/token identity, message authorization, deadlines, size limits, and quotas. Never mistake `gRPC-Web` CORS rules for native gRPC authorization.

### 16.5. Webhooks

Partner webhook senders usually omit browser `Origin` headers. Use signatures/mTLS, timestamp/nonce/replay protection, input validation, and idempotency; never reject webhooks blindly for missing `Origin` unless explicitly contracted. Conversely, never trust a request merely because it carries `Origin: https://partner.example.test`.

## 17. Servlet/Spring MVC: CORS Allowlist and Authorization Are Two Separate Decisions

The example below is a **cookie-session Spring MVC app**. The browser frontend at `https://dashboard.example.test` uses CORS to call the API, while the server enforces roles and document permissions. These classes form a **standalone Servlet app**—do not mix them with the WebFlux classes in Section 19.

### 17.1. Configuring `CorsConfigurationSource` for a Fixed Browser Origin

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
public class ServletCorsPolicy {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {

        CorsConfiguration policy = new CorsConfiguration();

        // Exact origin allowlist; never reflect arbitrary Origins.
        policy.setAllowedOrigins(
                List.of("https://dashboard.example.test"));

        // Allow only HTTP methods actually needed by browsers.
        policy.setAllowedMethods(
                List.of("GET", "POST", "OPTIONS"));

        // Headers sent by frontend; update if CSRF header name differs.
        policy.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));

        // Cross-origin browsers need to attach session cookies.
        policy.setAllowCredentials(true);

        // Allow browser JS to read specific safe response headers.
        policy.setExposedHeaders(
                List.of("Content-Disposition", "Retry-After"));

        // Duration browsers may cache preflight results.
        policy.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();

        source.registerCorsConfiguration("/api/demo/**", policy);
        return source;
    }
}
```

**Boundary breakdown:**

- `allowedOrigins` restricts **browser script origins**, not client network/IP access permissions.
- `allowCredentials(true)` must be paired with exact origins when cookies/credentials are used—never wildcard `*`.
- `allowedHeaders` may list `X-CSRF-TOKEN` so preflights succeed; **it does not issue CSRF tokens or disable `CsrfFilter`**.
- `exposedHeaders` lets JS on allowed origins read extra headers; `curl` reads them without configuration.
- `registerCorsConfiguration` narrows path scope rather than opening wildcards everywhere just to make a frontend work.
- `setMaxAge` is the preflight cache TTL, **not token expiry, session timeout, or response data caching**.

### 17.2. Spring Security Servlet Chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ServletCorsSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {

        return http
                // Integrate Spring Security with the CORS processor.
                // Valid preflights run before authn/authz
                // on business requests.
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET,
                                "/api/demo/public")
                            .permitAll()
                        .requestMatchers(HttpMethod.GET,
                                "/api/demo/private/*")
                            .hasRole("DOCUMENT_READER")
                        .requestMatchers(HttpMethod.POST,
                                "/api/demo/private/*/rename")
                            .hasRole("DOCUMENT_EDITOR")
                        .anyRequest().denyAll())
                .formLogin(login -> login.permitAll())
                // With browser sessions, keep CSRF enabled for unsafe methods.
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

**Assumptions to verify:**

1. `/api/demo/private/*` guards the download/read endpoint type; the service must still enforce owner/tenant checks.
2. POST rename requires a browser CSRF token; if rejected, the service never mutates data.
3. `.cors(Customizer.withDefaults())` picks up the policy bean so preflights run before authentication, while **real GET/POST requests** still pass authorization and CSRF.
4. `formLogin(...permitAll())` fits a cookie-session demo; multi-client SPA/APIs need explicit entry points, 401 vs. login redirects, and compatible cookie/CORS rules.
5. Spring Security emits some default headers, yet **CSP is not enabled automatically**; configure CSP on the **server actually returning HTML**.

**Never apply `.authorizeHttpRequests(... permitAll())` to `/api/**` just because "CORS is enabled."**

### 17.3. Domain Service Must Enforce Document Permissions

An explicit contract:

```java
import java.util.UUID;

public interface DocumentAccessService {

    String readTitle(UUID documentId, String authenticatedActor);

    void rename(
            UUID documentId,
            String authenticatedActor,
            String title);
}
```

Production implementation flow:

```text
UUID from request
    |
Authenticated actor from Spring Security
    |
Repository query scoped by documentId + verified tenant membership
    |
Access decision: owner/role/grant + document state
    |
Read data / rename / write audit log
```

**Never trust `tenantId`, `owner`, `role`, or `isAdmin` sent by clients** as permission proof. If a user guesses another tenant's UUID, return 403/404 per policy and **never touch storage with another tenant's key**, regardless of whether `Origin` was sent.

### 17.4. Controller Takes `Principal`, Never `Origin` as Identity

```java
import java.security.Principal;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/demo")
public class ServletCorsDemoController {

    private final DocumentAccessService documents;

    public ServletCorsDemoController(
            DocumentAccessService documents) {
        this.documents = documents;
    }

    public record RenameRequest(String title) {}

    @GetMapping("/public")
    Map<String, String> publicStatus() {
        return Map.of("status", "ok");
    }

    @GetMapping("/private/{id}")
    Map<String, String> privateDocumentTitle(
            @PathVariable UUID id, Principal principal) {

        return Map.of("title",
                documents.readTitle(id, principal.getName()));
    }

    @PostMapping("/private/{id}/rename")
    ResponseEntity<Void> rename(
            @PathVariable UUID id,
            @RequestBody RenameRequest body,
            Principal principal) {

        documents.rename(id, principal.getName(), body.title());
        return ResponseEntity.status(HttpStatus.NO_CONTENT).build();
    }
}
```

Here the controller extracts the principal from Spring Security while **`DocumentAccessService` enforces record-level authorization**. If the service queries only by UUID without checking the actor, adding CORS or CSP will not stop BOLA.

### 17.5. HTML Frontend Security Headers May Live on a Separate Server

If `dashboard.example.test` is an SPA served from a CDN while `api.example.test` serves JSON, CSP on the JSON API **does not protect HTML pages served by the CDN/dashboard origin**. Place:

- CSP, framing policies, secure cookies (if used), HSTS, and cache rules on the exact host/response serving HTML.
- CORS configuration on the API origin when frontends are genuinely cross-origin.
- Authentication/authorization and body quotas in the API service.
- Private cache settings on CDNs/gateways so responses never leak across users.
- HTTPS and secure proxy configs along the real network path.

This is a **multi-owner data flow**: frontend, backend, and platform must align rather than configuring one layer and assuming safety everywhere.

## 18. MockMvc: Proving CORS Does Not Replace Roles or CSRF

With Spring Boot 3.4+ / Spring Framework 6.2+ and `spring-security-test`, use `@MockitoBean` to mock the service. This slice exercises Controller, Servlet Security, and CORS policy—**it does not replace real-database integration tests** for owner/tenant logic.

### 18.1. A Test Suite Separating Four Outcomes

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.options;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(ServletCorsDemoController.class)
@Import({ServletCorsSecurity.class, ServletCorsPolicy.class})
class ServletCorsBoundaryTests {

    private static final UUID ID = UUID.fromString(
            "37a41e70-74e0-4b49-9817-b3ad20d2397c");

    @Autowired MockMvc mvc;

    @MockitoBean DocumentAccessService documents;

    @Test
    void approvedBrowserPreflightIsAllowed()
            throws Exception {

        mvc.perform(options("/api/demo/private/" + ID + "/rename")
                        .header(HttpHeaders.ORIGIN,
                                "https://dashboard.example.test")
                        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                                "POST")
                        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                                "content-type,x-csrf-token"))
                .andExpect(status().isOk())
                .andExpect(header().string(
                        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                        "https://dashboard.example.test"));

        verifyNoInteractions(documents);
    }

    @Test
    void deniedPreflightDoesNotCallBusinessService()
            throws Exception {

        mvc.perform(options("/api/demo/private/" + ID + "/rename")
                        .header(HttpHeaders.ORIGIN,
                                "https://untrusted.example.test")
                        .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                                "POST"))
                .andExpect(status().isForbidden());

        verifyNoInteractions(documents);
    }

    @Test
    void nativeLikeRequestWithoutOriginCanSucceedWithRights()
            throws Exception {

        when(documents.readTitle(ID, "alice"))
                .thenReturn("Alice's Document");

        mvc.perform(get("/api/demo/private/" + ID)
                        .with(user("alice")
                                .roles("DOCUMENT_READER")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.title")
                        .value("Alice's Document"));

        verify(documents).readTitle(ID, "alice");
    }

    @Test
    void forgedAllowedOriginDoesNotGrantMissingRole()
            throws Exception {

        mvc.perform(get("/api/demo/private/" + ID)
                        .header(HttpHeaders.ORIGIN,
                                "https://dashboard.example.test")
                        .with(user("bob").roles("VIEWER")))
                .andExpect(status().isForbidden());

        verifyNoInteractions(documents);
    }

    @Test
    void approvedOriginAndRoleDoNotBypassCsrf()
            throws Exception {

        mvc.perform(post("/api/demo/private/" + ID + "/rename")
                        .header(HttpHeaders.ORIGIN,
                                "https://dashboard.example.test")
                        .with(user("alice")
                                .roles("DOCUMENT_EDITOR"))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"title":"New Title"}
                                """))
                .andExpect(status().isForbidden());

        verifyNoInteractions(documents);
    }

    @Test
    void approvedOriginAndCsrfCanCallDomainService()
            throws Exception {

        mvc.perform(post("/api/demo/private/" + ID + "/rename")
                        .header(HttpHeaders.ORIGIN,
                                "https://dashboard.example.test")
                        .with(user("alice")
                                .roles("DOCUMENT_EDITOR"))
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"title":"New Title"}
                                """))
                .andExpect(status().isNoContent());

        verify(documents).rename(
                ID, "alice", "New Title");
    }
}
```

**What each test proves:**

- `approvedBrowserPreflightIsAllowed` shows the CORS processor allows a valid browser preflight; it **does not grant edit permission**.
- `deniedPreflightDoesNotCallBusinessService` shows the current setup returns 403 for a disallowed `Origin`. A non-browser client can **omit `Origin` or send an allowlisted one**, so this **is not authentication**.
- `nativeLikeRequestWithoutOriginCanSucceedWithRights` shows valid requests without `Origin` still work.
- `forgedAllowedOriginDoesNotGrantMissingRole` proves role checks operate independently of allowlisted `Origin`.
- `approvedOriginAndRoleDoNotBypassCsrf` proves CORS allowlists do not replace CSRF on cookie-session POSTs.
- `approvedOriginAndCsrfCanCallDomainService` lets the request reach the service, which must still check owner/tenant.

### 18.2. Test Scope and Limitations

- `@MockitoBean` requires Spring Framework 6.2+; adjust annotations on older versions.
- `MockMvc` does not run browser SOP or browser CORS engines—it verifies only **server filters and responses**.
- `with(user(...))` injects a mock user and **does not prove real cookie sessions work over the network**.
- The service is mocked, so owner/tenant DB queries are untested here; add integration tests with Alice and Bob's data.
- To prove browsers block disallowed cross-origin reads, run **browser integration tests** (Playwright/Selenium or equivalent).
- If customizing `CorsConfigurationSource` or altering headers at proxies, test on the real staging HTTP stack.

### 18.3. Common Mistake: Testing Only the CORS Response Header

Asserting only:

```java
.andExpect(header().string(
        "Access-Control-Allow-Origin",
        "https://dashboard.example.test"));
```

without testing missing roles/ownership **does not verify data security**. A matching header is merely one browser-integration precondition, never proof of authorization.


## 19. WebFlux/Reactive: Same CORS Principles, Different Config APIs

In WebFlux, Spring Security uses `ServerHttpSecurity` and `SecurityWebFilterChain`, paired with Reactive `CorsConfigurationSource`. Never import Servlet `UrlBasedCorsConfigurationSource` from the wrong package assuming identical behavior.

This example is a **separate WebFlux application**. Browser frontend stays at `https://dashboard.example.test`, API lives under `/api/reactive/**`, using cookie sessions to demonstrate CSRF.

### 19.1. Reactive CORS Source

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
public class ReactiveCorsPolicy {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {

        CorsConfiguration policy = new CorsConfiguration();

        policy.setAllowedOrigins(
                List.of("https://dashboard.example.test"));
        policy.setAllowedMethods(
                List.of("GET", "POST", "OPTIONS"));
        policy.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        policy.setAllowCredentials(true);
        policy.setExposedHeaders(
                List.of("Content-Disposition", "Retry-After"));
        policy.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration(
                "/api/reactive/**", policy);

        return source;
    }
}
```

`setAllowCredentials(true)` is not authentication, merely part of browser CORS policy when cookies are used. If an API serves only bearer machine clients with no cross-origin browser UI, **CORS may be unnecessary there**, though JWT/mTLS/role/domain authorization remain mandatory.

### 19.2. Reactive `SecurityWebFilterChain`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveCorsSecurity {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {

        return http
                .cors(Customizer.withDefaults())
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.GET,
                                "/api/reactive/public")
                            .permitAll()
                        .pathMatchers(HttpMethod.GET,
                                "/api/reactive/private/*")
                            .hasRole("DOCUMENT_READER")
                        .pathMatchers(HttpMethod.POST,
                                "/api/reactive/private/*/rename")
                            .hasRole("DOCUMENT_EDITOR")
                        .anyExchange().denyAll())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
```

Review checklist mirrors Servlet:

1. CORS permits cross-origin browser integration per allowlist; **never grants document access**.
2. CSRF stays enabled for unsafe cookie-session requests.
3. `SecurityWebFilterChain` enforces route roles, while domain services check owner/tenant.
4. If login pages, redirects, or cookies cross origins, adapt auth flows and test cross-origin cookie behavior; this sample shows only the core chain.
5. Never run blocking HTTP/DB/filesystem I/O on the Reactor Netty event loop; CORS does not change downstream blocking behavior.

### 19.3. Reactive Service and Controller

```java
import java.util.UUID;
import reactor.core.publisher.Mono;

public interface ReactiveDocumentAccessService {

    Mono<String> readTitle(UUID id, String authenticatedActor);

    Mono<Void> rename(
            UUID id, String authenticatedActor, String title);
}
```

```java
import java.security.Principal;
import java.util.Map;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/reactive")
public class ReactiveCorsDemoController {

    private final ReactiveDocumentAccessService documents;

    public ReactiveCorsDemoController(
            ReactiveDocumentAccessService documents) {
        this.documents = documents;
    }

    public record RenameRequest(String title) {}

    @GetMapping("/public")
    Mono<Map<String, String>> publicStatus() {
        return Mono.just(Map.of("status", "ok"));
    }

    @GetMapping("/private/{id}")
    Mono<Map<String, String>> privateTitle(
            @PathVariable UUID id,
            Mono<Principal> principal) {

        return principal.flatMap(actor ->
                documents.readTitle(id, actor.getName())
                        .map(title -> Map.of("title", title)));
    }

    @PostMapping("/private/{id}/rename")
    Mono<ResponseEntity<Void>> rename(
            @PathVariable UUID id,
            @RequestBody Mono<RenameRequest> request,
            Mono<Principal> principal) {

        return principal.flatMap(actor ->
                request.flatMap(body ->
                        documents.rename(
                                id, actor.getName(), body.title())
                                .thenReturn(
                                        ResponseEntity.noContent()
                                                .<Void>build())));
    }
}
```

**Crucial requirement:** The service must run permission checks **before reading or updating data** inside the real Publisher, taking the principal from the framework's reactive security context rather than a client-supplied `X-User-ID`.

`Mono` is a reactive execution model, not an authorization check. Publishers can be subscribed late, retried, or canceled; manage side effects, storage handles, and quotas across that lifecycle.

## 20. `WebTestClient`: Verifying CORS, Roles, and CSRF in WebFlux

Bind `WebTestClient` to the application context with `spring-security-test`. Examples use `@MockitoBean` (Spring Framework 6.2+ / Boot 3.4+); adjust for earlier versions.

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.WebFluxTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;

@WebFluxTest(ReactiveCorsDemoController.class)
@Import({ReactiveCorsSecurity.class, ReactiveCorsPolicy.class})
class ReactiveCorsBoundaryTests {

    private static final UUID ID = UUID.fromString(
            "37a41e70-74e0-4b49-9817-b3ad20d2397c");

    @Autowired ApplicationContext applicationContext;
    @MockitoBean ReactiveDocumentAccessService documents;

    private WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(
                        applicationContext)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void acceptedBrowserPreflightDoesNotCallService() {

        client.options()
                .uri("/api/reactive/private/" + ID + "/rename")
                .header(HttpHeaders.ORIGIN,
                        "https://dashboard.example.test")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD,
                        "POST")
                .header(HttpHeaders.ACCESS_CONTROL_REQUEST_HEADERS,
                        "content-type,x-csrf-token")
                .exchange()
                .expectStatus().isOk()
                .expectHeader().valueEquals(
                        HttpHeaders.ACCESS_CONTROL_ALLOW_ORIGIN,
                        "https://dashboard.example.test");

        verifyNoInteractions(documents);
    }

    @Test
    void authorizedCallerWithoutOriginCanRead() {
        when(documents.readTitle(ID, "alice"))
                .thenReturn(Mono.just("Internal"));

        client.mutateWith(
                        mockUser("alice").roles("DOCUMENT_READER"))
                .get()
                .uri("/api/reactive/private/" + ID)
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.title").isEqualTo("Internal");

        verify(documents).readTitle(ID, "alice");
    }

    @Test
    void allowedOriginDoesNotGrantMissingRole() {

        client.mutateWith(
                        mockUser("viewer").roles("VIEWER"))
                .get()
                .uri("/api/reactive/private/" + ID)
                .header(HttpHeaders.ORIGIN,
                        "https://dashboard.example.test")
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(documents);
    }

    @Test
    void allowedOriginAndRoleDoNotBypassCsrf() {

        client.mutateWith(
                        mockUser("alice").roles("DOCUMENT_EDITOR"))
                .post()
                .uri("/api/reactive/private/" + ID + "/rename")
                .header(HttpHeaders.ORIGIN,
                        "https://dashboard.example.test")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue("""
                        {"title":"New Title"}
                        """)
                .exchange()
                .expectStatus().isForbidden();

        verifyNoInteractions(documents);
    }

    @Test
    void validCsrfAndRoleCallDomainService() {
        when(documents.rename(ID, "alice", "New Title"))
                .thenReturn(Mono.empty());

        client.mutateWith(
                        mockUser("alice").roles("DOCUMENT_EDITOR"))
                .mutateWith(csrf())
                .post()
                .uri("/api/reactive/private/" + ID + "/rename")
                .header(HttpHeaders.ORIGIN,
                        "https://dashboard.example.test")
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue("""
                        {"title":"New Title"}
                        """)
                .exchange()
                .expectStatus().isNoContent();

        verify(documents).rename(ID, "alice", "New Title");
    }
}
```

### 20.1. Limitations of Context-Bound `WebTestClient`

- Verifies only **Reactive Spring Security + CORS wiring + controller**.
- Does not prove real browsers block disallowed cross-origin reads under SOP/CORS.
- `mockUser` does not exercise real login or network token validation.
- Mocking the service skips DB owner/tenant checks; add domain integration tests.
- When hitting `RANDOM_PORT` / live proxies, use real authentication/sessions; context-bound mutators do not create principals on remote servers.
- Also test cases where HTTP servers/parsers reject before WebFilters/controllers run, such as large uploads and proxy normalization.

### 20.2. Passing CORS Tests Never Closes Data-Access Risk

Even when preflight succeeds and the response includes:

```http
Access-Control-Allow-Origin: https://dashboard.example.test
Access-Control-Allow-Credentials: true
```

the server must still reject Alice when she passes Bob's or another tenant's UUID. Prove object authorization with a real repository/service across two tenants, confirming zero protected bytes leave the controller.

### 20.3. When Non-Browser Clients Send Disallowed Origins

In WebFlux, `CorsWebFilter` or the CORS processor **may actively return 403** when a request carries a disallowed `Origin`. Still, attackers and native clients **can omit `Origin` or forge an allowlisted `Origin`**, so a CORS rejection never turns `Origin` into real identity.

## 21. Bearer-Only or Machine-to-Machine APIs: CORS Is Not an Access Pass

A backend can serve both browser-session frontends and machine clients. When a route serves **only machine/mobile clients sending explicit Bearer tokens** without browser-attached cookies or HTTP Basic credentials, you can isolate its security chain by **credential model**.

### 21.1. Servlet Security Chain for a Bearer API

Illustrative configuration for an app with a JWT Resource Server configured with `JwtDecoder`/issuer; never drop this next to another catch-all chain without checking `@Order` and matchers.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class MachineApiSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain machineBearerApi(HttpSecurity http)
            throws Exception {

        return http
                .securityMatcher("/api/machine/**")
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET,
                                "/api/machine/catalog/**")
                            .hasAuthority("SCOPE_catalog.read")
                        .anyRequest().denyAll())
                .oauth2ResourceServer(oauth -> oauth
                        .jwt(Customizer.withDefaults()))
                .sessionManagement(session -> session
                        .sessionCreationPolicy(
                                SessionCreationPolicy.STATELESS))
                // Strictly within Bearer-only scope with no ambient cookie auth.
                .csrf(csrf -> csrf.disable())
                .build();
    }
}
```

**Conditions you must not ignore:**

- Verify token signatures, issuer, audience, expiry, and scopes per Resource Server threat model; resource authorization still lives in the domain.
- Naming a route `/machine/` does not make tokens safe; clients must protect credentials and verify TLS/hostnames.
- `STATELESS` does not mean cookies are ignored everywhere in the app; confirm no ambient credentials work on this matcher.
- Disable CSRF **strictly within the reviewed scope**, never on the browser-session chain.
- Machine-only routes may not need CORS; if a browser SPA later calls them too, review browser auth/CSRF rather than opening wildcard origins because an SDK failed.
- Spring Security still needs another chain covering routes outside `/api/machine/**`; avoid matcher gaps, and design `@Order` explicitly if combining with `ServletCorsSecurity`.

### 21.2. Equivalent WebFlux Bearer-Only Chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher
        .PathPatternParserServerWebExchangeMatcher;

@Configuration
public class ReactiveMachineApiSecurity {

    @Bean
    @Order(1)
    SecurityWebFilterChain machineBearerApi(
            ServerHttpSecurity http) {

        return http
                .securityMatcher(
                        new PathPatternParserServerWebExchangeMatcher(
                                "/api/machine/**"))
                .authorizeExchange(auth -> auth
                        .pathMatchers(HttpMethod.GET,
                                "/api/machine/catalog/**")
                            .hasAuthority("SCOPE_catalog.read")
                        .anyExchange().denyAll())
                .oauth2ResourceServer(oauth -> oauth
                        .jwt(Customizer.withDefaults()))
                .csrf(csrf -> csrf.disable())
                .build();
    }
}
```

Reactive configuration stands independently of Servlet. Add a catch-all `SecurityWebFilterChain` for remaining routes and test matcher ordering across all active authentication mechanisms.

### 21.3. Never "Fix" 401 by Adding `Access-Control-Allow-Origin`

If a non-browser SDK sends a missing or invalid Bearer token, `401` is expected regardless of `Access-Control-Allow-Origin`. Adding a CORS allowlist never turns an invalid token into a valid one. In browser fetches, a CORS error can **mask** an underlying 401/403 so the frontend sees only a network failure; inspect server logs and DevTools and fix both CORS **and** authentication at their respective layers.

## 22. Controls Servers Must Enforce Even If Clients Ignore Every Header

| Non-Browser Client Threat | Primary Server-Side Control | Enforcing Layer | Test / Invariant |
| --- | --- | --- | --- |
| Calls API with no identity | Authentication: JWT/API key/mTLS/session per model | Gateway / Spring Security | Missing/invalid credential never enters service |
| Valid token lacking operation rights | Scope/role/method authorization | Security chain / service | 403; no mutation occurs |
| Reads another tenant's document | Object/tenant authorization | Service / repository | Zero private data returned even with valid UUID |
| Forges `X-User-ID` / `Origin` | Never trust headers as identity | Auth / token validation | Forged headers grant zero privilege |
| SQL / filter injection | Parameter binding, identifier allowlists | Repository / DB | Input never turns into SQL syntax |
| Reads files via `?path=...` | Server-generated storage keys, path containment | File service / OS | Never opens files outside root |
| Forces backend to fetch arbitrary URL | Fixed destinations / allowlists, connect-time IP/egress rules | HTTP client / network | Never dials private or metadata IPs |
| Single oversized request | Request/part/field/body caps | Ingress / server / parser | 413 or socket closed before commit |
| Flood of valid requests | Rate, quota, and concurrency caps | Gateway / service / worker | 429/503; work does not grow unbounded |
| Distributed DoS | Edge/network mitigation, load shedding | CDN / WAF / ingress | Backend stays within capacity |
| Webhook replay | Signatures, timestamps/nonces, idempotency | Webhook / service | Duplicate events do not duplicate side effects |
| Credential leakage | TLS, secret storage, rotation, no secret logging | Platform / client / server | Never sent plaintext or logged |
| Sensitive responses cached across users | Private caching rules and auth-scoped cache keys | API / CDN / gateway | Caller B never receives Caller A's response |
| Bot mass-downloads files | Per-actor bandwidth and byte quotas | API / storage / edge | Bytes/time stay capped |
| Malicious parser CPU exhaustion | Content validation, worker sandboxes, CPU/time/expanded-byte caps | Worker | Small files never cause unbounded work |

**CORS is an additional layer for browser clients, never a primary control governing arbitrary HTTP clients' access to data.**

### 22.1. TLS Also Needs Server-Side Enforcement

`Strict-Transport-Security` only guides HSTS-aware clients. To stop plaintext HTTP at the network layer:

- Enforce HTTPS on public endpoints; never serve credentials over plain HTTP.
- Verify server certificates and hostnames in Java and mobile clients; never disable TLS verification on CA errors.
- For internal traffic, enforce TLS/mTLS and network controls where warranted.
- Never expose backend origins on a secondary public HTTP port bypassing the gateway.
- Account for CDN/proxy hops: browser-to-edge and edge-to-backend are **two distinct connections**.

### 22.2. Never Replace Token Auth with IP Allowlists or Request Headers

IP filtering helps at platform-managed network edges, yet NAT, shared IPs, and proxies limit it. Client-supplied `Origin`, `X-Forwarded-For`, and `User-Agent` are not credentials. Pair mTLS or token identity with operation/resource authorization to protect data.

### 22.3. Servers Must Still Enforce Limits When Clients Ignore `Retry-After`

A `429` with `Retry-After` asks cooperative clients to back off. Bots can ignore it and keep firing. Enforce **server-side limiters, queue caps, and connection caps** instead of expecting a header to throttle traffic. Similarly, clients can ignore `Content-Disposition` and save bytes freely; enforce access checks before sending any response.

## 23. Comparative Testing: Real Browsers, `curl`, and Application Logs

To prove CORS is not authorization, run a test suite in an **isolated environment with test accounts and dummy data**.

### 23.1. Test Matrix by Client and Credential

| Case | Can Browser JS Read Response? | Should Server Return Private Data? |
| --- | --- | --- |
| Allowed Origin + valid session/token + valid owner | Yes if CORS/credentials policy matches | **Yes** |
| Allowed Origin + missing credentials | CORS may pass, yet HTTP auth rejects (401/redirect) | **No** |
| Allowed Origin + valid credential, wrong owner | CORS may pass; server must return 403/404 | **No** |
| Disallowed Origin + valid credential | Browser JS blocked by CORS; server CORS processor may 403 | Domain permissions must still apply independently |
| `curl` with no Origin + valid Bearer + valid owner | No browser-JS context | **Yes**, if API contract permits |
| `curl` with no Origin + valid Bearer + wrong owner | No browser-JS context | **No** |
| `curl` forging allowlisted Origin + no credentials | No browser-JS context | **No** |
| `curl` forging allowlisted Origin + valid Bearer, wrong scope | No browser-JS context | **No** |
| Cross-site browser POST with cookie session, missing CSRF | Browser may send eligible request types | **Must not mutate** |
| Mobile SDK sending signed POST webhook | No browser-JS context | Governed by signature, authz, idempotency |
| Browser on valid origin compromised by XSS | Runs under valid origin | Must fix XSS; CORS/CSRF are insufficient |

**Note:** "Browser JS can read" reflects browser-side CORS behavior only, **not a guarantee the server returns 2xx** if authn/authz/CSRF rejects.

### 23.2. Testing Network Requests with `curl`

In staging, using a test account/token with no real production data:

```bash
# No Origin: tests server-side auth, status, and body.
curl -i \
  -H "Authorization: Bearer $TEST_ACCESS_TOKEN" \
  "https://api.example.test/api/machine/catalog/42"

# Forged Origin: server must never treat this value as identity.
curl -i \
  -H "Origin: https://dashboard.example.test" \
  -H "Authorization: Bearer $TEST_ACCESS_TOKEN" \
  "https://api.example.test/api/machine/catalog/42"

# Missing/bad credentials: Origin alone must never grant access.
curl -i \
  -H "Origin: https://dashboard.example.test" \
  "https://api.example.test/api/machine/catalog/42"
```

Keep `$TEST_ACCESS_TOKEN` strictly in test environments, never in shell history, CI logs, or public artifacts. Load test tokens from approved secret stores or environment variables.

### 23.3. Testing with a Real Browser

Host **two origins under your control**:

- `https://dashboard.example.test`: CORS-allowlisted.
- `https://untrusted.example.test`: not CORS-allowlisted.

Issue `fetch` calls from each origin to the staging API and observe:

1. Was the request sent, or blocked earlier by preflight?
2. Did the server receive/log a business request or only the preflight?
3. Did the browser allow JavaScript to read the response?
4. On cookie-session POSTs missing CSRF tokens, did CSRF reject them?
5. Did 401/403/413/429 originate from Spring, the gateway, or the CORS processor?
6. When JavaScript could not read the response, **did business state change anyway?**
7. From an allowed Origin, is an under-privileged user still blocked from reading another tenant's records?
8. Are `Secure`/`SameSite`/`HttpOnly` cookies attached per contract?
9. Could any CDN or shared cache cross-serve responses between users?
10. Does CSP on the **frontend HTML page** block unsafe scripts without breaking the UI?

### 23.4. Never Claim `curl` Tested CSP or Framing

`curl -I` shows that headers were **emitted**, not that browsers **enforce** CSP or framing rules. Test CSP in browsers with both allowed and blocked scripts, and test `frame-ancestors` using a test iframe page. Conversely, browser tests do not replace multi-node Redis rate tests or network ACL integration tests.

### 23.5. Verify Unauthorized Requests by Side Effects, Not Just Status

For a document belonging to tenant `beta`, testing Alice in tenant `acme` must assert:

- Zero private bytes/body in the response.
- Tenant `beta`'s storage key was never opened.
- Zero success audit entries or mutations recorded.
- Zero private data written into CDN/shared caches.
- No async jobs enqueued touching another tenant's files.

A `403` status is important yet **insufficient** if side effects ran beforehand.

## 24. Diagnosing CORS/Header Issues by Boundary

| Symptom | Accurate Interpretation | Where to Check |
| --- | --- | --- |
| Browser DevTools reports CORS blocked | Browser refused JS read or preflight failed | Origin/method/headers/credentials, API CORS config |
| `curl` without Origin gets 200 while cross-origin browser blocks | Browser SOP/CORS differs from native clients | Expected CORS behavior; **do not** assume API is exposed if auth is solid |
| `curl` with unknown Origin gets 403 | Server CORS processor rejected that request | CORS processor; never mistake `Origin` for identity |
| `curl` forging valid Origin passes CORS | Plaintext `Origin` does not prove browser origin | Authentication, tokens, and scopes |
| Browser CORS succeeds, yet GET returns 403 | Missing resource/role permission or other policy | Security chain + domain authorization |
| Browser POST on allowed Origin gets 403 | Missing CSRF token or insufficient role | `CsrfFilter`/`CsrfWebFilter`, session, service |
| OPTIONS preflight returns 401 | Security ran auth before CORS, or route mismatch | CORS integration and filter order |
| OPTIONS preflight passes, yet POST fails | Preflight is only a browser transport check | Authn/authz/CSRF/body validation |
| `Access-Control-Allow-Origin: *` with credentials | Browsers reject credentialed wildcard CORS | Exact allowlist + credentials policy |
| Origin `null` allowed too broadly | Opaque origins can come from sandbox/file contexts | Review policy; avoid trusting `null` |
| CORS headers exist on JSON, yet frontend lacks CSP | CSP must sit on HTML responses at the HTML origin | CDN / frontend server |
| `curl` sees CSP yet still reads body | CSP is not native HTTP authorization | Verify API authn/authz |
| Java `WebClient` hits metadata despite `connect-src 'self'` | Backend is not bound by browser CSP | SSRF / egress controls |
| HSTS appears in `curl`, yet plain HTTP still responds | HSTS does not force every client's transport | TLS terminator and public HTTP policy |
| Private data hits logs despite strict `Referrer-Policy` | Referrer policy does not scrub URLs or logs | URL design and secret redaction |
| Response has `Cache-Control: no-store`, yet CDN leaks it | Shared cache misconfiguration or caller already got bytes | CDN cache keys, authorization, origin policies |
| `X-Content-Type-Options: nosniff` present, yet file is malicious | MIME sniffing checks differ from malware scanning | Upload validator/scanner and safe serving |
| WebSocket connects from another site | Fetch CORS settings do not govern WebSockets | Handshake Origin, cookies, auth, message authz |
| SSE gets 403 in browser while native client reads it | Browser CORS/credential rules differ | Stream auth, CORS, active connections |
| Browser receives 429 after burst | Server/gateway rate limit triggered | Rate policies, `Retry-After`, quotas |
| Browser receives 413 on upload | Exceeded body/file/part limits, not CORS | Ingress/container/multipart parser |
| Non-browser receives 401 on bad token | Resource server properly validated token | Issuer/audience/expiry/signature and credentials |
| Client sending `Sec-Fetch-Site: same-origin` reads data | Fetch Metadata is not auth | Enforce authn/authz before private data |

### 24.1. 10-Step Investigation Chain

1. **What is the client?** Browser tab, WebView, native SDK, `curl`, proxy cache, webhook, or Java `WebClient`?
2. **What was actually blocked?** Network request, server execution, or JavaScript reading the response?
3. **How do URL/method and Origin/Site compare?** Never confuse same-site with same-origin.
4. **Did preflight run?** Did the browser send OPTIONS or a simple request? Are methods/headers/credentials configured?
5. **Did the server authenticate the caller?** Cookie session, Bearer, Basic, mTLS, or webhook signature?
6. **Is the caller authorized for that specific resource?** Owner, tenant, and state—not merely URL roles.
7. **Is it an unsafe browser state change?** Check CSRF tokens and cookie policies; passing CORS does not replace CSRF.
8. **Which header is enforced by which client?** Browser-only CSP/frames vs. HTTP caches/SDKs.
9. **Did proxies/CDNs alter behavior?** Caching, TLS/redirects, trusted headers, or direct-to-origin paths.
10. **At which layer is test evidence?** Browser engine, MockMvc/WebTestClient, native network client, DB/storage integration, or load tests?

### 24.2. Common Broken Fixes to Avoid

- **"CORS blocked → add `*`":** exposes responses unnecessarily and still fails to fix auth/CSRF.
- **"Mobile app sends no Origin → return 403 by default":** breaks valid non-browser APIs; use tokens/mTLS instead of requiring spoofable browser headers.
- **"API has CSP so `curl` cannot read JSON":** CSP never restricts native HTTP clients.
- **"Enabling HSTS secures internal HTTP calls":** enforce TLS and hostname verification between services.
- **"Sending `Retry-After` implements rate limiting":** you need server-side counters and admission checks.
- **"Setting `Cache-Control: no-store` stops anyone from saving data":** callers can save bytes they receive; authorize before responding.
- **"Allowlisted Origin means authenticated":** `Origin` can be spoofed outside browsers and identifies no principal.

## 25. Pre-Release Review Checklist

### 25.1. Browser and CORS Boundaries

- [ ] Documented **HTML frontend** origins vs. API origins without confusing same-site and same-origin.
- [ ] Every cross-origin browser API uses reviewed exact allowed origins, methods, headers, and credential policies.
- [ ] Never reflect arbitrary `Origin`s or combine wildcard `*` with `allowCredentials(true)`.
- [ ] `Origin`, `Referer`, `Sec-Fetch-*`, and `User-Agent` are never used as authentication credentials.
- [ ] CORS preflights run before business authentication/authorization via Spring Security integration.
- [ ] Preflight success never causes POST/PUT/PATCH/DELETE routes to become `permitAll`.
- [ ] Cookie-session unsafe browser methods require CSRF tokens per repository/handler; CSRF is never disabled just for "JSON APIs."
- [ ] `SameSite`/`Secure`/`HttpOnly` policies are tested with real site/origin topologies and login/SSO flows.
- [ ] `Vary: Origin` and preflight vary headers are emitted whenever responses vary by `Origin`.
- [ ] Private responses cannot cross-serve via CDN/shared caches; `Cache-Control` and auth-scoped cache keys are reviewed.
- [ ] If an SPA lives on a separate CDN/host, CSP and frame policies are emitted on the **HTML origin**, not just the JSON API.

### 25.2. Security Response Headers by Client and Response Class

- [ ] CSP protects HTML/browser execution contexts alongside fixing unsafe DOM sinks and contextual output encoding.
- [ ] CSP uses valid nonces/hashes/policies where needed, tested via Report-Only and browser regression suites.
- [ ] `frame-ancestors`/`X-Frame-Options` match embedding requirements; `frame-src` is not misused for `frame-ancestors`.
- [ ] HSTS is enabled only after verifying HTTPS, redirects, and subdomain readiness, with an operational plan for `includeSubDomains`/`preload`.
- [ ] TLS is enforced at public edges and internal hops per threat model rather than relying on client HSTS caches.
- [ ] `nosniff` and `Content-Disposition` are set properly while uploads still enforce type/signature/scan policies.
- [ ] `Referrer-Policy` fits privacy goals, and **tokens/secrets never appear in URLs**.
- [ ] `Cache-Control` matches public, private, and download responses, accounting for non-browser caches.
- [ ] CORP/COOP/COEP/`Permissions-Policy` are enabled only when justified and tested for browser/resource compatibility.
- [ ] Raw tokens, cookies, internal paths, and private bodies never leak into response headers or logs.
- [ ] Browser-only headers are never cited as blocking non-browser API callers.

### 25.3. Server Authorization, Gateways, and Infrastructure

- [ ] Requests with missing/invalid credentials fail per endpoint contract even when `Origin` is allowlisted.
- [ ] Token validation checks signature, issuer, audience, expiry, and scopes; mTLS/webhook signatures are verified where used.
- [ ] Owner, tenant, and record state are checked before DB reads/writes and storage access per contract.
- [ ] Route authorization does not substitute for service-level object authorization.
- [ ] Bearer-only Resource Server chains and cookie-session browser chains are cleanly separated; any CSRF opt-out is narrowly scoped.
- [ ] No private route is marked `permitAll` merely to silence frontend CORS errors.
- [ ] Server-to-server Java HTTP clients enforce TLS verification, destination policies, and SSRF controls.
- [ ] WebSocket handshakes/`Origin`, auth, and message authorization are tested independently of HTTP CORS.
- [ ] SSE streams enforce authentication, authorization, and active connection budgets.
- [ ] Webhooks verify signatures, timestamps, replay protection, and idempotency rather than trusting `Origin`.
- [ ] Ingress enforces request-body, header, rate, connection, and timeout limits; app origins are unreachable directly.
- [ ] Trusted forwarded headers are sanitized/verified at ingress; raw `X-Forwarded-For` never keys rate limiters.
- [ ] Storage/download APIs never leak cross-tenant files even if clients know IDs or object keys.
- [ ] Large files/ZIPs/PDFs enforce byte, CPU, and concurrency budgets; CSP headers do not protect backend parsers.

### 25.4. Testing and Operations

- [ ] MockMvc proves valid preflights succeed while missing roles or CSRF are still blocked.
- [ ] `WebTestClient` proves equivalent WebFlux behavior preserving role and object checks.
- [ ] Non-browser tests **without `Origin`** still require full authn/authz.
- [ ] Non-browser tests **forging an allowlisted `Origin`** still fail when missing tokens or roles.
- [ ] Real browser cross-origin tests prove JS cannot read disallowed responses under SOP/CORS.
- [ ] Cross-site unsafe request tests prove zero mutations occur when CSRF is missing/invalid.
- [ ] DB integration tests prove Tenant A documents cannot be read or modified by Tenant B users.
- [ ] CDN/cache tests confirm Alice and Bob never receive each other's bodies regardless of CORS headers.
- [ ] TLS, HSTS, cookie, and redirect tests run through production-like public ingress.
- [ ] SSRF network tests verify connect-time blocking of private, link-local, and metadata destinations.
- [ ] WebSocket, SSE, and gRPC-Web are tested explicitly whenever used.
- [ ] Logs distinguish CORS rejections, auth failures, CSRF failures, business denials, 413, 429, and server overload.
- [ ] Metrics never attach raw tokens, user IDs, or full emails as high-cardinality labels.
- [ ] Header and security configuration changes have owners, versions, regression tests, and rollback plans.

## 26. Practice Exercise: Browser Blocked from Reading, Yet `curl` Still Calls the API?

**Context:** DocumentHub is deployed in staging:

- Frontend: `https://dashboard.example.test`.
- API: `https://api.example.test`.
- `GET /api/demo/public` returns public status.
- `GET /api/demo/private/{uuid}` returns document titles to authorized users.
- `POST /api/demo/private/{uuid}/rename` requires `ROLE_DOCUMENT_EDITOR` and a CSRF token for browser sessions.
- Native/mobile API `GET /api/machine/catalog/{id}` uses explicitly attached Bearer tokens.
- File downloads return `Cache-Control: no-store` and `Content-Disposition: attachment`.
- A partner sends inbound webhooks with HMAC signatures.

### 26.1. Steps to Complete

1. **Diagram data flows:** browser/frontend CDN → ingress → Spring Security → domain service/DB/storage, plus native clients and webhooks.
2. **Document origins** for frontend and API, distinguish site vs. origin, and list which clients are bound by browser SOP/CORS.
3. **Configure CORS** for `dashboard.example.test` on browser routes without enabling wildcard credentials.
4. **Build the Servlet `SecurityFilterChain`** keeping CSRF on browser cookie endpoints while private routes require roles and domain owner checks.
5. **Build the equivalent `SecurityWebFilterChain`** in a separate WebFlux app.
6. **Write MockMvc tests:** approved preflight → pass; missing role → 403; missing CSRF → 403; native-like GET without `Origin` + valid role → service invoked.
7. **Write `WebTestClient` tests** for the equivalent Reactive behaviors.
8. **Write domain integration tests** with Alice in tenant `acme` and Bob in tenant `beta`; Alice cannot read Bob's files even with matching roles and valid CORS.
9. **Use `curl`** without `Origin` and then forging an allowlisted `Origin`; verify credentials still decide access.
10. **Use a real browser** to run `fetch` from allowed and disallowed origins; record CORS/preflight behavior and server statuses.
11. **Test cross-site POST** with a valid session cookie and missing CSRF token (in an authorized test environment); confirm zero document mutations.
12. **Add a Bearer Resource Server chain** scoped to `/api/machine/**`; test bad tokens, missing scopes, and cross-tenant IDs without enabling CORS just because mobile omits `Origin`.
13. **Inspect response headers:** CSP on frontend HTML, `frame-ancestors`, HSTS at public TLS ingress, `nosniff`/attachment on downloads; annotate which client enforces each.
14. **Test caching:** two users fetch two private documents; CDN/shared caches must never swap responses regardless of `Vary: Origin`.
15. **Test WebSocket/SSE** if realtime features exist: verify handshake/stream authorization beyond CORS.
16. **Test webhooks** with missing signatures and replayed valid signatures without trusting `Origin` to identify partners.
17. **Run controlled network tests** for outbound SSRF and trusted-proxy header spoofing strictly against authorized targets.
18. **Write an assessment report:** list each threat, primary control layer, secondary control, test proof, and residual risk.

### 26.2. Result Matrix

| Test Condition | Expected Result |
| --- | --- |
| Browser on allowed origin, authorized user | JS reads valid response per CORS policy. |
| Browser on disallowed origin | JS cannot read response; server may also reject early via CORS processor. |
| `curl` without Origin, missing token/role | Server returns zero private data. |
| `curl` forging allowlisted Origin, missing token/role | Server returns zero private data. |
| `curl` with valid Bearer and permissions, no Origin | Machine API succeeds per contract. |
| Valid Bearer token, wrong tenant document | Server returns zero private bytes or metadata. |
| Browser POST missing CSRF token | Document not mutated; passing CORS does not replace CSRF. |
| Valid CORS preflight OPTIONS | Succeeds per allowlist without invoking domain service. |
| Response CSP / XFO present | Browser tests verify enforcement rather than relying on `curl` alone. |
| Frontend HTML lacks CSP while JSON API has it | Flagged as **missing** CSP at the HTML boundary. |
| HSTS header sent while public HTTP serves secrets | Fix TLS/ingress; never treat HSTS as sufficient. |
| `Cache-Control: no-store` on private document | Appropriate cache policy, yet download authorization remains mandatory. |
| WebSocket opened cross-site with session cookie | Blocked if Origin/handshake/authorization rules disallow it. |
| Webhook with valid Origin yet bad signature | Rejected. |
| Java `WebClient` dials attacker-chosen internal URL | Blocked by destination/egress policy, not CSP. |

### 26.3. Competency Check Questions

Learners must answer beyond "should we enable CORS?":

- **If the client ignores browser policies, what server controls still protect the API?**
- **If `Origin` is allowed yet the caller lacks permissions, is data returned?**
- **If the browser blocks JS from reading the response, is the server guaranteed free of side effects?**
- **If CSP/HSTS/`nosniff` sit on a JSON API, do they protect the HTML, TLS, and file boundaries?**
- **Which headers are acted on by HTTP caches or SDKs so we must not classify every header as browser-only?**
- **Which evidence comes from real browsers, server integration, and network deployment?**

**Passing criteria:** you identify the exact trust boundary, primary mitigation, and test invariant for each question instead of merely checking for one `Access-Control-Allow-Origin` header.

## 27. Summary

Five key takeaways:

1. **CORS is neither authentication nor a firewall for non-browser clients.** It governs browser SOP and cross-origin JS reads. Non-browser clients can skip preflight, omit `Origin`, or forge `Origin`; servers must still verify credentials and permissions.
2. **Response headers have distinct enforcement models.** CSP, framing, `nosniff`, `Referrer-Policy`, CORP/COOP/COEP, and `Permissions-Policy` target browser contexts; HSTS may apply to HSTS-aware clients; `Cache-Control`/`Vary` govern HTTP caches; `Retry-After`/`WWW-Authenticate` carry protocol semantics. Never lump all headers together as "browser-only."
3. **Never replace CSRF or domain authorization with CORS.** Browsers can still send certain cross-origin requests even when JS cannot read responses. Unsafe cookie-session actions need CSRF per threat model; document/tenant access needs service checks.
4. **Server-side controls must not depend on client cooperation.** Token verification, mTLS/signatures, role/scope/owner authorization, size/rate/concurrency quotas, TLS/egress, and private storage must all be enforced by server and infrastructure.
5. **Test in the actual enforcement environment.** MockMvc/WebTestClient test server filters; browser integration proves SOP/CORS/CSP/framing; `curl`/native tests verify non-browser contracts; CDN/network/DB tests prove caching, TLS, and business boundaries.

Final review question for any API:

> **"If a caller writes raw HTTP requests without a browser, sends no preflight, and ignores CSP/HSTS/cookie hints, which server-side controls still stop them from doing anything unauthorized?"**

Without concrete answers rooted in authentication, authorization, and resource/network controls, the system is placing far too much trust in response headers.

## References

- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): browser cross-origin rules, simple requests, preflight, and credentials.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): origin boundaries and JavaScript read restrictions.
- [MDN — Origin header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Origin): semantics of the request `Origin` header.
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Access-Control-Allow-Origin): response CORS origin policy.
- [MDN — Access-Control-Allow-Credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Access-Control-Allow-Credentials): credentialed CORS requirements.
- [MDN — Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Access-Control-Expose-Headers): reading response headers from browser JS.
- [MDN — Fetch Metadata request headers](https://developer.mozilla.org/en-US/docs/Glossary/Fetch_metadata_request_header): browser fetch origin and context signals.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): browser CSP scope and directives.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security): HSTS and client support.
- [MDN — X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Frame-Options): framing protections.
- [MDN — Cross-Origin Resource Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Cross-Origin-Resource-Policy): browser resource loading constraints.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referrer-Policy): Referer privacy controls.
- [HTTP Caching — RFC 9111](https://www.rfc-editor.org/rfc/rfc9111): HTTP cache semantics, `Cache-Control`, and `Vary`.
- [HTTP Semantics — RFC 9110](https://www.rfc-editor.org/rfc/rfc9110): representations, authentication challenges, and `Retry-After`.
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): `CorsConfigurationSource` and preflight ordering.
- [Spring Security — Reactive CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): Reactive CORS integration.
- [Spring Framework — Web MVC CORS](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html): MVC CORS configuration.
- [Spring Framework — WebFlux CORS](https://docs.spring.io/spring-framework/reference/web/webflux-cors.html): WebFlux CORS configuration.
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): unsafe browser requests and CSRF tokens.
- [Spring Security — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`.
- [Spring Security — Servlet Security Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): CSP/HSTS/framing/`nosniff` and defaults.
- [Spring Security — Reactive Security Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): Reactive security headers.
- [Spring Security — Servlet Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): role and route authorization.
- [Spring Security — OAuth2 JWT Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): Bearer token validation.
- [Spring Security — MockMvc Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): Servlet security tests.
- [Spring Security — WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html): Reactive security tests.
- [OWASP — Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html): distinguishing CSRF and CORS.
- [OWASP — HTTP Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html): security header roles and pitfalls.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny-by-default, least privilege, and object access.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): API authn/authz, tokens, and response design.
- [OWASP — WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html): handshake/Origin, message-level auth, and resource limits.
- [OWASP — Server-Side Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): outbound destination and egress policies.
- [OWASP — API Security: Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): role vs. owner/tenant permissions.
