# Never pass tokens in query strings

## Learning Objectives

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, a token is a credential tying the trust model to the authentication and authorization lifecycle: access tokens call Resource Servers, refresh tokens go to the Authorization Server, and JWT/opaque tokens are verified against issuer, audience, scope, and state. The **Token transport** topic asks: **through which channel must credentials travel so they are not inadvertently exposed?**

This lesson focuses on the rule: **never put access tokens, refresh tokens, or session credentials into URL query strings**. After this lesson, you will be able to:

- Explain why `?access_token=...` is a dangerous transport even over HTTPS.
- Analyze the risks of tokens appearing in browser history, server/proxy/CDN logs, monitoring, analytics, `Referer`, caches, redirect chains, and shared links.
- Use `Authorization: Bearer <access-token>` over HTTPS for OAuth 2.0 Resource Servers per RFC 6750 and recognize the limits of other token-carrying methods.
- Distinguish **authorization codes in OAuth redirects** from **access tokens in URLs**, and avoid "fixing" the problem by moving tokens carelessly into fragments or cookies.
- Propose solutions for **SPAs, BFFs, WebSockets, Server-Sent Events (SSE), file downloads, and signed URLs** without accidentally passing long-lived credentials in queries.
- Design query-token blocking, multi-layer redaction, testing, and incident response when a token has been exposed.

## 1. Why are tokens in query strings especially dangerous?

A bearer access token is a credential: **any party possessing a valid token** can present it to the matching Resource Server within the token's permissions. This holds true for both **signed JWTs** and **opaque tokens**. A JWT signature protects its contents from tampering; it **does not prevent copying and replaying the raw token string**.

Request example that **should not be used**:

```http
GET /orders/101?access_token=<raw-access-token> HTTP/1.1
Host: api.example.com
```

Everything after `?` is the URL's **query string**. Unlike the `Authorization` header, URLs are routinely treated as:

- Browser navigation targets, entries in browsing history, and text users copy and share.
- Inputs to access logs, load balancers, reverse proxies, API gateways, CDNs, WAFs, tracing, and monitoring tools.
- Cache keys, redirect targets, traffic analytics items, or metadata inside error reports.
- Strings that intermediate layers reconstruct into full URLs in dashboards, tickets, and incident records.

It takes **just one unexpected URL handler** storing or forwarding the full query string for a credential to enter a system with weaker access controls or retention than the official token store.

> **Principle:** A URL is a **resource address**, not a credential vault. Never place **bearer access tokens**, **refresh tokens**, **ID Tokens**, or session secrets in a query string for "convenience when calling APIs."

### What does moving the token's location accomplish?

```text
DO NOT DO THIS:
GET https://api.example.com/orders/101?access_token=eyJ...

DO THIS INSTEAD:
GET https://api.example.com/orders/101
Authorization: Bearer eyJ...
```

In the second example, the URL no longer contains the token. However, **the `Authorization` header is still a secret**: a misconfigured reverse proxy or application logger can still record it. Moving the token into the header **eliminates URL-specific leakage surfaces**, rather than replacing TLS, authentication, API authorization, and log redaction.

## 2. What does RFC 6750 say about bearer token transport?

**RFC 6750 — OAuth 2.0 Bearer Token Usage** defines the methods clients may use to send bearer access tokens to a Resource Server:

| Method | Location | Practical Assessment |
| --- | --- | --- |
| **Authorization request header** (`2.1`) | `Authorization: Bearer <token>` | **Recommended method** for HTTP APIs supporting headers. OAuth Bearer Resource Servers must support this method. |
| **Form-encoded body** (`2.2`) | `access_token` parameter in `application/x-www-form-urlencoded` body | Use only under the RFC's restricted conditions; never with GET and not the default choice for modern APIs. |
| **URI query parameter** (`2.3`) | `?access_token=<token>` | Documented in the RFC for compatibility yet **discouraged** due to URL security risks. |

RFC 6750 mandates that clients **must not use more than one method to transmit the bearer access token in the same request**. Sending a token in both the header and query string simultaneously can cause parsing ambiguity or create policy-bypass paths across layers.

**Implementation conclusion:** For new apps and APIs, use the **`Authorization` header over HTTPS**; never enable query parameter support just because a client struggles to set headers. If a device or library lacks support, revisit the architecture instead of pushing high-value credentials into URLs.

### 2.1. Standard request syntax

```http
GET /orders/101 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

The Resource Server must:

1. Accept requests over **properly configured TLS/HTTPS**, protecting tokens in transit.
2. Read the access token only from the protocol-permitted location; enforce size/syntax limits and reject tokens in disallowed locations.
3. For **JWTs**, verify signature/algorithms, issuer (`iss`), audience (`aud`), timestamps (`exp`/`nbf`), token type, and scope.
4. For **opaque tokens**, use introspection or a trusted verification source to check `active` status and required attributes/constraints.
5. Enforce permissions on **object, tenant, and action**; a bearer token with a read scope must not grant blanket access to all records.

Never send refresh tokens to a Resource Server: refresh tokens belong strictly at the **AS token endpoint** using the appropriate method and contract.

### 2.2. Why not move tokens into the HTTP body for every request?

RFC 6750's form-body parameter carries specific constraints, such as requiring an `application/x-www-form-urlencoded` body, **never using GET**, and meeting profile rules on both client and Resource Server. It is **not** a general recommendation to stuff tokens into arbitrary JSON bodies or turn POST into an ad-hoc login mechanism.

Bodies can also be logged by APM, error reporting, reverse proxies, and debugging tools. Hence, the **`Authorization` header is the standard choice** for bearer access tokens in APIs; at the OAuth token endpoint, refresh tokens go in the **form body** of the token-issuance request per OAuth, **never in the URL**.

## 3. URL leakage paths that HTTPS cannot stop

HTTPS encrypts data in transit up to the TLS termination point, yet **does not erase URLs from browsers, servers, CDNs, proxies, or analytics tools authorized to inspect requests**. Wherever TLS terminates, the full path and query are readable. Leaks rarely stem from "breaking TLS," but rather from operational mechanisms designed to log or share URLs.

| Leakage Path | Mechanism | Consequence When URL Contains Token |
| --- | --- | --- |
| **Browser history/bookmarks** | URLs are saved or synced across history, bookmarks, and device sync features. | Tokens can outlive the intended session and be reshared. |
| **Reverse proxy/API gateway logs** | Many configs log the request target/full URL; the token sits in the query. | Log readers gain live bearer credentials. |
| **CDN, WAF, load balancers** | Intermediate layers may record request samples, cache keys, or security events. | Credentials enter multiple administrative domains and retention policies. |
| **APM, tracing, analytics** | Fields like `http.url`/`url.full`/request attributes may capture the query string. | Tokens appear in dashboards, metric attachments, and tickets. |
| **Referrer (`Referer`)** | Browsers may send the source URL depending on `Referrer-Policy` and origin/site relations. | Queries can be forwarded across certain navigations or subrequests. |
| **Redirects** | Apps/proxies may copy query parameters onto target URLs or generate follow-up links. | Tokens can spread to other hosts or endpoints. |
| **Link sharing / screenshots** | Users paste URLs into support tickets, group chats, or emails. | Tokens escape the owner's possession. |
| **Caches and request traces** | URLs can appear in cache keys or cache logs even when responses are uncached. | Credentials linger in places never meant to hold secrets. |
| **Error reports, crash reports** | Exceptions or network debuggers record the full failing URL. | Tokens leak into monitoring stores or third-party error trackers. |

### 3.1. Example of URL leakage through observability

```mermaid
flowchart TD
    A["Client uses URL<br/>?access_token=..."] --> B["Browser history<br/>and link sharing"]
    A --> C["Gateway / CDN / WAF"]
    C --> D["Access logs / tracing"]
    A --> E["Target application"]
    E --> F["Error reports<br/>analytics / tickets"]
    E --> G["Redirects or new links"]
    G --> H["May spread to<br/>other endpoints/hosts"]
    D --> I["Log readers outside<br/>token management scope"]
    B --> I
    F --> I
    H --> I
```

These are **potential leakage points**, not a claim that every browser or proxy always stores or forwards the full query in every scenario. Actual behavior depends on configuration and deployment policies.

### 3.2. Caution with `Referer`

If a user is viewing:

```text
https://app.example.com/callback?access_token=<secret>
```

and the page triggers a subsequent request, the `Referer` header may reflect the source URL according to the referrer policy. **Do not claim every external website sees the full query string:** modern browsers commonly default to `strict-origin-when-cross-origin`, which typically sends only the origin cross-origin and omits it on HTTPS→HTTP downgrades. However:

- **Same-origin** requests can send the source URL including path and query when policy permits.
- `unsafe-url` or older/custom configurations can disclose much more.
- Internal tools, redirects, or server logs can still process full URLs independently of `Referer`.

You can apply `Referrer-Policy: no-referrer` or a suitable policy to **shrink one exposure surface**, yet that is **defense-in-depth**, never a justification for placing tokens in queries.

### 3.3. Caches and `Cache-Control`

`Cache-Control: no-store` prevents compliant caches from storing the HTTP response. It **cannot purge the URL from** browser history, reverse proxy access logs, CDN events, analytics, or screenshots.

Even if an API returns uncacheable responses over HTTPS, a query string holding a token can still be recorded. Therefore, the real fix is **never placing tokens in URLs in the first place**, backed by proper caching policies.

## 4. Distinguishing query, fragment, path, and header

A URL has these components:

```text
https://api.example.com/orders/101?access_token=SECRET#panel
^^^^^^^^^^^^^^^^^^^^^^^ ^^^^^^^^^^ ^^^^^^^^^^^^^^^^^^^ ^^^^^^
scheme + authority      path       query              fragment
```

| Location | Sent in HTTP Request to Server? | Safe for Holding Tokens? |
| --- | --- | --- |
| **Query** after `?` | Yes; part of the request target. | **No**: URLs are logged, shared, and propagated across layers. |
| **Path** (e.g., `/token/SECRET`) | Yes. | **No**: carries the same URL risks and is often logged even more prominently. |
| **Fragment** after `#` | Normally **not sent to the server** in HTTP requests. | **Should not** be used as a substitute for storing/passing access tokens; page JS can read it, and history/URL sharing/extensions remain risks. |
| **Authorization header** | Yes, in HTTP headers. | **Recommended location** for OAuth Bearer over HTTPS, though still requires log redaction. |
| **Cookie** | Sent automatically by browsers per domain/path/`SameSite` and other rules. | Can fit **`HttpOnly` session cookies** in a BFF; requires CSRF protection, cookie scoping, and session lifecycle management. |
| **Form body** | Yes, when the request carries an appropriate body. | Fits certain **token endpoint** operations; not the default place to carry access tokens to Resource Servers. |

**Common mistake:** Switching `?access_token=...` to `#access_token=...` and claiming it is safe because the server does not receive fragments. The fragment still lives in the browser environment and is readable by page JavaScript; in apps vulnerable to XSS, it remains an easily abused credential. OAuth's legacy implicit grant returned access tokens in fragments, yet it **is not recommended for new OAuth designs**; prefer Authorization Code + PKCE instead.

## 5. Proper API invocation patterns: Authorization header + HTTPS

### 5.1. HTTP clients

Standard request:

```http
GET /orders/101 HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <access-token>
```

Java example using `java.net.http.HttpClient` (JDK 11+):

```java
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.com/orders/101"))
    .header("Accept", "application/json")
    .header("Authorization", "Bearer " + accessToken)
    .GET()
    .build();

// Never log request.headers() or accessToken in production.
HttpResponse<String> response =
    httpClient.send(request, HttpResponse.BodyHandlers.ofString());
```

Here, the access token **is absent from the URI**. The HTTP client must still protect the token in memory and avoid logging credentials to logs or debuggers. Never forward the `Authorization` header to another host if the client follows redirects automatically: HTTP libraries differ in header-forwarding rules, so verify redirect settings and pin credentials to target hosts/APIs.

### 5.2. Browser `fetch`

If an SPA architecture must hold an access token in the browser:

```javascript
// accessToken must be managed according to the application's threat model.
const response = await fetch("https://api.example.com/orders/101", {
  method: "GET",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Accept": "application/json"
  }
});
```

Do not write:

```javascript
// DO NOT DO THIS: token appears in the URL and can enter logs.
const url = "https://api.example.com/orders/101?access_token=" +
            encodeURIComponent(accessToken);
const response = await fetch(url);
```

**Note:** Cross-origin `fetch` calls carrying `Authorization` are subject to browser CORS/preflight rules. Configure an explicit CORS allowlist and allowed headers on the API; **never drop the header and switch to query parameters** just to dodge preflight. XSS can still abuse any access token accessible to JS, so consider a BFF or non-JS-accessible token storage for sensitive privileges.

### 5.3. Backend for Frontend (BFF)

With a BFF, the browser typically never receives raw access or refresh tokens:

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant B as BFF
    participant AS as Authorization Server
    participant RS as Orders API
    U->>B: GET /bff/orders/101 + session cookie
    B->>B: Validate session, policy
    opt Access token expired / near expiry
        B->>AS: POST /token with refresh token in body
        AS-->>B: New access token, new refresh token if rotated
    end
    B->>RS: GET /orders/101 + Authorization: Bearer AT
    RS->>RS: Verify token and object authorization
    RS-->>B: Authorized data
    B-->>U: JSON, without returning AT/RT
```

BFF cookies should use `Secure`, `HttpOnly`, appropriate `SameSite`, lifetimes, and server-side session revocation. State-changing requests need CSRF protection and `Origin` checks per policy. **`HttpOnly` stops JS from reading cookies directly, yet active XSS can still send requests using the existing session**; a BFF does not replace XSS defense or API authorization.

## 6. Is a query containing an authorization code the same as one containing a token?

**No.** In the **OAuth 2.0 Authorization Code flow**, the Authorization Server normally redirects the browser back to the client's redirect URI with an **authorization code** and `state` in the query:

```http
HTTP/1.1 302 Found
Location: https://client.example.com/callback?code=<one-time-authorization-code>&state=<request-state>
```

This step is **explicitly designed into the protocol**, unlike placing an **access token** in the query string to call an API. An authorization code is short-lived, **single-use**, bound to the client and redirect URI, and exchanged at the token endpoint; **PKCE** binds the code to the matching `code_verifier` to mitigate code interception and injection.

| Criterion | Authorization Code in Callback | Access Token in API URL |
| --- | --- | --- |
| Role | Intermediate credential exchanged for tokens at the AS. | Credential used directly against the Resource Server. |
| Single-use property | Code must enforce single-use and short lifetime. | Bearer token can typically be presented repeatedly until expiry/revocation unless bound further. |
| Recipient | OAuth client redirect endpoint + AS token endpoint per contract. | Resource Server API matching audience. |
| Mandatory flow protections | `state`, PKCE, redirect URI matching, client authentication when applicable; OIDC also uses `nonce`/ID Token validation per profile. | Keep out of URLs; use Authorization header, TLS, and token validation. |
| Log/query leaks | **Still a sensitive secret** that must stay out of logs and be protected from replay/theft. | Directly leaks a live API credential. |

**Important:** Having `code` in the query **does not mean** you may log it to analytics or server logs. Even with PKCE, authorization codes remain sensitive; limit history exposure, strip queries cleanly after processing, and avoid forwarding them elsewhere.

### 6.1. Do not confuse `state` with an access token

`state` binds the authorization response to the client's original request, defending against CSRF and applicable mix-up scenarios; it **is not an access token**. Never embed access or refresh tokens inside `state` "for convenience." Similarly, OIDC `nonce` binds the authentication request, not API bearer calls.

### 6.2. Open redirects and query copying risks

If a route such as:

```text
/callback?code=...&state=...&next=https://other.example/path
```

blindly forwards its entire query string to an untrusted `next` URL, authorization codes or sensitive parameters can leak. Strictly validate redirect URIs, destinations, and retained parameters. Never blindly copy all query parameters from a callback or API URL to a new destination.

## 7. WebSocket, SSE, and cases where browsers cannot set headers

Developers sometimes push tokens into query strings because **a browser API does not let them set the `Authorization` header** when opening a connection. Solve this through **authentication channel design**, not by putting **refresh tokens or long-lived access tokens** into URLs.

### 7.1. Browser WebSockets

The standard browser WebSocket API does not let JavaScript attach an arbitrary `Authorization` header to the HTTP Upgrade handshake the way `fetch` does:

```javascript
// DO NOT DO THIS:
const ws = new WebSocket(
  "wss://realtime.example.com/ws?access_token=" + accessToken
);
```

Safer options depending on architecture:

1. **BFF/session cookie:** the WebSocket endpoint validates the server-side session via an appropriate `Secure`/`HttpOnly` cookie, checks **`Origin`** against Cross-Site WebSocket Hijacking (CSWSH), and enforces session expiry and per-channel/subscription permissions.
2. **Application-level authentication after handshake:** establish `wss://`, then send an authentication message inside the application protocol. This keeps tokens out of URLs, but requires **bounding unauthenticated connection time**, blocking all data/subscriptions until verified, protecting message logs, and closing on failure.
3. **Single-use, ultra-short-lived, narrow-audience connection ticket** if none of the above is feasible. The ticket is a **connection-specific** credential minted by a trusted backend, consumed atomically, and never a refresh token or long-lived access token. If the ticket must appear in the query, the URL **must still be redacted**, TTL tightly bounded, and replay prevented; never assume a ticket in a URL carries zero risk.

Never stuff a refresh token into `Sec-WebSocket-Protocol`/subprotocols to dodge the query string: the subprotocol header exists for protocol negotiation and may also be logged. Any custom subprotocol-based mechanism requires explicit privacy, compatibility, and logging review; it **is not** a general RFC 6750 recommendation for OAuth bearer tokens.

### 7.2. Server-Sent Events (SSE)

The browser's native `EventSource` API provides no way to attach arbitrary headers:

```javascript
// DO NOT DO THIS: passing a raw OAuth token in an SSE URL.
const stream = new EventSource(
  "/events?access_token=" + accessToken
);
```

Viable alternatives:

- **Same-origin SSE behind a BFF**: the browser sends a session cookie, and the backend authenticates and connects upstream with server-side tokens.
- **`fetch` with a streaming response** when an `Authorization` header is needed and supported by the app's environment and protocol; implement compliant SSE parsing and reconnection yourself.
- **Short-lived, single-use connection ticket** strictly as a threat-modeled exception; never place refresh tokens or broad-privilege bearer access tokens in query strings.

Native browser SSE reconnects automatically; if a ticket is consumed on first connect, reconnection with the same URL/ticket will fail if the ticket is truly **one-time**. Design explicitly: for instance, on stream drop, close `EventSource` and request a fresh ticket from an authenticated endpoint, or use session cookies instead. Never disable single-use enforcement to "fix reconnect" without analyzing replay risks.

### 7.3. Do not confuse a ticket with a general access token

| Property | OAuth Access Token for APIs | One-Time Connection Ticket (if custom-designed) |
| --- | --- | --- |
| Purpose | Call APIs per audience/scope. | Open a single specific session/connection only. |
| Lifetime | Per AS and risk policy, potentially many minutes. | Very short, bounded to the connection window. |
| Privileges | May access multiple endpoints on a resource. | Should grant only enough permission to establish the connection, never broad API rights. |
| Usage count | Bearer access tokens are normally reusable while valid. | Single-use, marked consumed atomically. |
| URL logging risk | High if placed in query. | **Still exists** if placed in query, though blast radius is reduced. |

This pattern is **damage containment as a last resort**, not a blanket license to "put tokens in URLs."

## 8. File download links, images, and signed URLs

Some systems need download links that open directly in a browser or work in HTML `<img>`/`<a>` tags where adding an `Authorization` header is inconvenient. Never solve this with:

```text
https://files.example.com/download/42?access_token=<user-access-token>
```

**Preferred approaches:**

- Download through a **BFF/session cookie**, where the backend calls storage APIs with an appropriately scoped access token and streams authorized content.
- Use `fetch` with `Authorization` to retrieve the data, then create a temporary browser object URL if UX requires a file download; revoke the object URL when finished and manage memory.
- If using a **pre-signed URL**, treat it as a **dedicated bearer capability**: enforce an appropriately short lifetime, exact HTTP method, specific object/file, narrow permissions, and never embed the raw OAuth access token.

A pre-signed URL can still leak through history, logs, `Referer`, shared links, and crash reports. The difference is that it is scoped to **a single action/file** rather than exposing a multi-endpoint OAuth access token. Depending on sensitivity, enforce single-use, user checks, or proxied downloads instead.

### Preventing caching and forwarding of sensitive links

File download responses may require `Cache-Control: private, no-store` depending on sensitivity, an appropriate `Content-Disposition`, and download auditing. However, those headers **do not delete** URLs already shared in chat/email, browser history, or logs. If a URL acts as a credential, pair it with strict TTLs, revocation, and access policies.

## 9. Blocking query tokens at the Resource Server and gateway

Preventing clients from **constructing credential-bearing URLs** addresses the source. However, servers must also actively block **acceptance or propagation** of tokens in query strings:

1. **API contract:** accept access tokens solely in the `Authorization` header and document this explicitly for clients.
2. **Authentication middleware:** disable `access_token` query/form-body extraction unless strictly required, even if the library offers an option.
3. **Edge validation:** detect prohibited credential query parameters and return a neutral error **before routing deeper**, preventing downstream parsing or use.
4. **Ingress log redaction:** scrub query strings/URLs at the **earliest layer capable of logging**. Blocking inside the application cannot erase tokens already logged at the edge.
5. **Never "repair" query tokens into headers at a proxy:** this still exposes the URL credential in browsers and gateways and creates hard-to-audit dual auth paths.
6. **Restrict redirects:** never automatically copy full query strings or `Authorization` headers to untrusted destinations.
7. **Audit cache configuration:** ensure auth/query mishandling never causes sensitive responses to be publicly cached.

### 9.1. Java/Spring Security Resource Server example

Configuration pattern using common Spring Security APIs (verify exact version and setup):

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();

    // Accept Authorization header only at the Resource Server.
    resolver.setAllowUriQueryParameter(false);
    resolver.setAllowFormEncodedBodyParameter(false);

    http.oauth2ResourceServer(oauth2 -> oauth2
        .bearerTokenResolver(resolver)
        .jwt(Customizer.withDefaults()));

    return http.build();
}
```

This snippet illustrates **configuration intent**, not a complete setup for issuer, audience, method security, CSRF, or sessions. In Spring Security, `DefaultBearerTokenResolver` typically prioritizes the header and disables query parameters by default; still verify no custom resolver, filter, or gateway permits query tokens.

**Important nuance:** a resolver configured for "header only" may simply **ignore** `?access_token=...` instead of raising a dedicated error when both header and query are present. Yet **the URL carrying the token already hit the request-receiving layer**, even if the app ignored it. If policy mandates **rejecting any URL containing credentials**, inspect query strings at the gateway/filter, paired with redaction **before** any log sink—do not rely on the resolver alone.

### 9.2. Response when a client sends a bearer token improperly

Under the OAuth Bearer protocol, `invalid_request` can be appropriate when a request uses an invalid token presentation method, including sending a token via multiple methods simultaneously. Example API policy accepting headers only and rejecting bearer tokens in queries:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders", error="invalid_request"
Cache-Control: no-store
Content-Length: 0
```

Error codes must fit the application's profile and request-handling policy; not every `400` necessarily includes `WWW-Authenticate`. **Never echo the URL or token** in the response body, `error_description`, debug headers, or client error messages.

## 10. System observability without logging credentials

**Secure transport and secure observability must be designed together.** When an API or gateway detects a token in a query string, a safe audit record might look like:

```json
{
  "event_type": "CREDENTIAL_IN_URL_BLOCKED",
  "request_id": "req-39ac1e",
  "service": "orders-api",
  "route_template": "GET /orders/{id}",
  "query_contains_sensitive_parameter": true,
  "http_status": 400,
  "occurred_at": "2027-01-15T10:05:00Z"
}
```

This is an **illustrative internal event schema**; it contains no raw query, JWT payload, access token, refresh token, or user PII.

### Layers to audit for redaction

| Layer | Specific Risk | Control |
| --- | --- | --- |
| Browser/SPA | `console.log(url)`, DevTools snapshots, error-monitoring SDKs. | Keep tokens out of URLs/console; scrub URLs before telemetry. |
| Reverse proxy / ingress | `request_uri` or full `$request` in access logs captures query strings. | Configure log formats with route templates/paths only; redact queries at the edge. |
| API gateway/CDN/WAF | URLs stored in events, request samples, and security logs. | Configure masking plus strict retention/access controls; verify with test requests. |
| Application | Exceptions printing full request URIs or request `toString()`. | Use structured logging with an allowlist of fields; never dump arbitrary headers/bodies/URLs. |
| HTTP clients | Redirects or interceptors logging request URLs/headers. | Scrub sensitive fields before logging; block cross-host auth forwarding. |
| Tracing/APM | `url.full`, `http.target`, span attributes/baggage holding queries. | Sanitize in instrumentation; never attach credentials as tags. |
| Support/chat/tickets | Users pasting links with query strings. | Warn and auto-mask; guide credential revocation if shared. |

**Replacing tokens with `***` solely inside application logs is not enough**: the request may already have crossed CDNs and gateways upstream. Test the **entire path** from browser to API across test, staging, and production environments.

### Never place tokens in metrics or trace IDs

Metric labels can be replicated and retained long-term. Never use raw queries, tokens, sensitive `jti` values, PII-bearing JWT claims, or `Authorization` headers as metric labels. When token correlation is needed during investigations, consider a **non-reversible reference** with restricted access rather than sending raw credentials into analytics.

## 11. HTTPS, redirects, and proxies: necessary but insufficient

### 11.1. HTTPS/TLS

For bearer tokens, enforcing HTTPS and verifying certificates/hostnames is essential. However:

- HTTPS does not stop a TLS-terminating reverse proxy from logging full URLs.
- HTTPS does not protect against XSS running in the browser or application log leakage.
- HTTPS does not replace validating issuer, audience, signature, scope, lifetime, revocation, or object policies.

Configure HSTS, block mixed content, and audit proxy paths per architecture. Even then, **putting tokens in HTTPS URL queries remains strongly discouraged**.

### 11.2. Redirects

An HTTP client or application may be redirected from `https://api.example.com` to another host. Never let redirect logic:

- Copy `access_token` from the source query string into the target URL.
- Preserve the `Authorization` header when redirecting to an unauthorized host or realm.
- Downgrade HTTPS to HTTP while keeping credentials attached.
- Turn user-supplied URLs into redirect destinations without allowlist/contract validation.

Header-forwarding behaviors vary across HTTP libraries; **never rely on the assumption that "the client always strips `Authorization` on host change"** without testing your exact library and version.

### 11.3. Caching and `Vary`

User-specific responses require appropriate cache policies, typically `Cache-Control: private` or `no-store` based on sensitivity and flow. Shared caches and CDNs must recognize that tokens/`Authorization` represent authentication context and never cache or serve User A's data to User B. Never treat "the query contains a token" as a safe cache key; doing so merely spreads credentials into cache stores and observability.

## 12. Responding when a token is discovered in a URL

Suppose a URL containing a bearer token appears in a gateway log or support ticket. Do not simply patch client code and consider the incident closed. A response playbook includes:

1. **Stop the leak at the source**: fix the client/gateway so token-bearing URLs are no longer emitted, block query-based auth, and disable redirects or loggers copying full URLs.
2. **Assess scope**: identify credential type (access token, refresh token, cookie/session, signed URL), exposure window, every system that received the URL, and who can read those logs.
3. **Revoke appropriately**: revoke refresh tokens/families or sessions where applicable; for live access tokens, use revocation, denylists, introspection, or TTL limits per AS/RS capabilities; invalidate signed URLs if supported.
4. **Contain further spread**: never paste real tokens into tickets or chat channels, and never upload raw logs into unauthorized analysis tools; use request IDs and safe references.
5. **Clean stored copies**: per organizational policy, isolate or redact data from logs, traces, CDN events, error reports, caches, and support tickets while preserving controlled forensic evidence if needed.
6. **Audit unauthorized access**: inspect anomalous requests targeting the affected audience during the token's valid window; evaluate scope/object policy enforcement, replay, and signs of refresh reuse.
7. **Long-term prevention**: add CI/lint guardrails, integration tests, log redaction tests, credential-in-URL alerts, and transport reviews.

**JWT note:** a self-contained JWT access token can still be accepted by Resource Servers until `exp` even after the client deletes the URL or the AS revokes the refresh token, unless the RS performs stateful checks. **Rotating client secrets or clearing browser history alone does not revoke an exposed JWT copy.**

## 13. Test scenario table

Assume the Orders API accepts OAuth Bearer access tokens solely in the `Authorization` header, with issuer `https://identity.example.com`, audience `api://orders`, and minimal endpoint scopes.

| Scenario | Security Expectation |
| --- | --- |
| `GET /orders/101` with `Authorization: Bearer <valid-AT>` over HTTPS. | API verifies token and audience/scope/object policy; no token in URLs or logs. |
| `GET /orders/101?access_token=<AT>` with no header. | API/gateway rejects per policy; **never** authenticates from the query token. |
| Request with both valid `Authorization` header and `?access_token=...`. | Block query credential if policy requires; do not ignore the leak merely because the header is valid. |
| `GET /orders/101?refresh_token=<RT>`. | Block; refresh tokens must never go to Resource Servers or in queries. |
| `GET /orders/101#access_token=<AT>`. | Fragment is not part of the HTTP request target; never use fragments to transport or store access tokens. |
| OAuth callback with `?code=...&state=...`. | Process code flow with `state`/PKCE; never copy code into analytics or unintended redirects. |
| Gateway receives dummy URL `?access_token=TEST_SECRET_DO_NOT_LOG`. | Verify `TEST_SECRET_DO_NOT_LOG` is absent from access logs, APM, CDN/WAF events, and tickets. |
| Cross-origin browser `fetch` triggers preflight due to `Authorization` header. | Configure CORS per contract; never move tokens into queries to skip preflight. |
| Browser WebSocket cannot set custom headers. | Use BFF cookie + Origin check or protected auth message; never put long-lived tokens in `ws` URLs. |
| SSE `EventSource` does not support custom auth headers. | Prefer BFF cookie or `fetch` streaming; never pass raw OAuth tokens in queries. |
| Downloading files via shared links. | Never put raw AT in queries; if using signed URLs, enforce narrow TTL/permissions, anti-logging, and revocation. |
| Token expired while old URL remains in browser history. | RS must reject token; still fix the leak source because refresh or other credentials may still be live. |
| Orders token presented to Billing API. | Billing rejects on `aud`; proper header transport does not replace validation. |
| HTTP client follows redirect to another host. | Never forward bearer tokens to untrusted destinations; never downgrade HTTPS. |
| API sets `Cache-Control: no-store` while gateway still logs URLs. | Test **fails**; cache policy neither replaces log redaction nor eliminates query tokens. |

### Self-check questions

1. Why is HTTPS **insufficient** to make `?access_token=...` safe?
2. What risk arises if a validly signed JWT is copied from browser history?
3. Why is the `Authorization` header preferred over URL queries per RFC 6750?
4. How does a query containing an Authorization Code flow `code` differ from a query containing an `access_token` on an API call, and why must `code` still be protected?
5. Can `Referrer-Policy: no-referrer` or `Cache-Control: no-store` eliminate all risks of tokens in URLs?
6. When browser WebSocket/SSE cannot set the `Authorization` header, why should refresh tokens or long-lived access tokens never go in the URL?
7. Should a signed file download URL be treated as public data just because it does not contain the original OAuth access token?
8. A gateway rejects `?access_token=...`, yet its access log still records the full query string. Does rejecting the request resolve the leak?
9. Why is sending a token in the standard header still insufficient against token substitution and authorization flaws?
10. If a token was pasted into a support ticket, why is deleting the ticket or clearing client Web Storage not enough?

**Suggested answers:**

1. HTTPS protects transit, yet URLs still appear in browsers, gateways, logs, caches, tracing, and support tickets.
2. Anyone holding the raw bearer token can replay it at the matching audience API within its validity window, even without modifying the JWT.
3. The `Authorization` header is the standard method that keeps tokens off URL surfaces and is supported by OAuth Bearer Resource Servers.
4. A code is single-use at the AS and protected by `state`/PKCE/redirect URI; an access token directly accesses the RS. Codes can still be stolen if leaked.
5. No. They reduce specific exposure paths, yet do not remove browser history or server/proxy access logs everywhere.
6. URLs are routinely logged and shared; use BFF/sessions, post-handshake auth messages, or tightly constrained one-time tickets when necessary.
7. No. Signed URLs are also bearer capabilities requiring lifetimes, narrow permissions, restricted sharing/logging, and revocation.
8. No. The credential already passed through the logging layer; redact at the edge and fix the client so it never sends tokens in URLs.
9. The header is only a transport location; the API must still validate issuer, signature/state, audience, scope, and object permissions.
10. Copies of the token may already exist across multiple systems; audit exposure points, revoke/wait out TTL, and investigate according to risk.

## 14. Implementation checklist

- [ ] API requires access tokens in the **`Authorization: Bearer` header over HTTPS** and rejects OAuth query tokens by default.
- [ ] Never place access tokens, refresh tokens, ID Tokens, client secrets, or session credentials in **queries, paths, fragments, or shared links**.
- [ ] Never move tokens into URLs merely to avoid CORS preflight or native browser WebSocket/SSE API limits.
- [ ] On OAuth redirects, distinguish **authorization codes** from access tokens; validate `state`/PKCE/redirect URI and protect codes/queries from logs and redirects.
- [ ] If using a BFF, the browser holds only a protected session cookie; tokens stay server-side, enforcing CSRF, Origin, session, and object authorization.
- [ ] For WebSocket/SSE, design dedicated auth; if a connection ticket in a URL is unavoidable, enforce narrow scope, short TTL, single-use, and URL redaction.
- [ ] For downloads, never embed raw access tokens in links; if using signed URLs, treat them as **scoped bearer credentials**.
- [ ] Block query credentials at ingress and application layers **without logging raw URLs beforehand**.
- [ ] Configure masking across access logs, CDNs/WAFs, gateways, APM/tracing, metrics, exception reporters, analytics, and support tickets.
- [ ] Never forward `Authorization` across untrusted redirects or copy full queries blindly to target URLs.
- [ ] Verify `iss`, `aud`, `exp`, scope, and token type; use trusted introspection/state for opaque tokens.
- [ ] Enforce tight TTLs, refresh rotation/revocation, and mTLS/DPoP as needed to limit theft impact—remembering these never legitimize query transport.
- [ ] Add tests using **dummy tokens** confirming query credentials are blocked and never appear in any log, trace, or cache event.
- [ ] Maintain an incident playbook: stop the leak source, assess copies, revoke where applicable, audit access logs, and update guardrails.

## Foundational references

- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** sections `2.1` (Authorization header), `2.2` (form body), `2.3` (URI query parameter), and `5` (threats/mitigations).
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Authorization Code flow, token endpoint, redirects, and refresh tokens.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** binding authorization codes to `code_verifier`.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh token protection, token privilege scoping, and modern OAuth security recommendations.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revoking credentials when required.
- **RFC 7519 / RFC 9068:** JWT and JWT Profile for OAuth 2.0 Access Tokens (issuer/audience/scope/expiration).
- **RFC 8707 — Resource Indicators for OAuth 2.0:** binding access tokens to target Resource Servers.
- **RFC 8705 / RFC 9449:** mTLS and DPoP to prevent reuse of copied tokens.
- **OWASP Information Exposure Through Query Strings in URL:** URL leakage vectors and rules against query credentials.
- **OWASP Logging Cheat Sheet:** avoiding secret logging and controlling log access and retention.
- **MDN — Referrer-Policy, WebSocket API, EventSource, Fetch API:** browser/API behaviors affecting credential transport.

**Key takeaway:** **Never pass OAuth bearer tokens in query strings.** Queries are part of the URL and readily land in browser history, logs, gateways, tracing, redirects, and shared links; **HTTPS does not erase those traces**. Use **`Authorization: Bearer` over HTTPS** for HTTP APIs, design **BFF/sessions or dedicated auth channels** when browsers cannot set headers, and validate **issuer, audience, scope, expiration, revocation, and per-resource permissions**. Most importantly: **block URL credentials at the source, redact at every layer, and maintain a revocation playbook for leaks**.
