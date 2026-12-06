# Sending Tokens in Query Strings

## Learning Objectives

The lesson **"Sending Tokens in Query Strings"** in the **"Token Anti-Patterns"** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** explains why putting an access token in a URL query string is a security anti-pattern, especially when using **opaque access tokens** in OAuth 2.0. An opaque token does not reveal claims when looking at the string, but it is still a **Bearer credential**: anyone who obtains a valid token and can use it for the right audience can try replaying that token.

After this lesson, learners can:

- Identify access tokens in query parameters such as `?access_token=...`, `?token=...`, URL paths, redirects, WebSocket/SSE URLs, and shared links.
- Explain leakage paths via browser history, Referer, proxy/CDN/WAF/access logs, analytics, APM/tracing, crash reports, caches, screenshots, and support tickets.
- Distinguish OAuth 2.0 Bearer token transport in RFC 6750 from legacy URI query parameter cases; understand why the query method is not recommended.
- Design clients to send tokens via the `Authorization: Bearer ...` header over TLS.
- Handle browser EventSource/WebSocket when the API does not allow a custom Authorization header, avoiding putting long-lived access tokens in the URL.
- Distinguish access tokens from authorization codes, OIDC ID tokens, refresh tokens, one-time tickets, and pre-signed URLs.
- Mitigate impact if a URL already contained a token: containment, redaction, revocation, cache purge, session recovery, and auditing.
- Build tests to detect token leakage at the Client, gateway, AS, RS, proxy, observability, and telemetry pipeline.
- Establish log redaction policies, referrer/cache controls, monitoring, runbooks, and checklists to prevent the anti-pattern from recurring.

> **Principle:** A URL is routing data and a resource identifier that is frequently stored, shared, logged, or forwarded. An access token is a credential. Do not place Bearer access tokens in query strings. Use the Authorization header over HTTPS/TLS; if a special transport cannot send headers, design a short-lived, restricted, single-use session or ticket mechanism according to the threat model.

## 1. What is sending tokens in query strings?

### 1.1. Which part of a URL is the query string?

An HTTP URL typically has the structure:

~~~text
https://api.example.test/v1/orders?status=open&page=2
                                  ^^^^^^^^^^^^^^^^^^^^^
                                  query component
~~~

The query component starts after `?` and consists of `name=value` parameters separated by `&`. Anti-pattern example:

~~~http
GET /v1/orders?access_token=OPAQUE_TOKEN_VALUE HTTP/1.1
Host: api.example.test
~~~

Variants are also dangerous:

~~~text
/v1/orders?token=OPAQUE_TOKEN_VALUE
/v1/orders?auth=OPAQUE_TOKEN_VALUE
/v1/orders?bearer=OPAQUE_TOKEN_VALUE
/v1/orders?credential=OPAQUE_TOKEN_VALUE
/v1/orders?accessToken=OPAQUE_TOKEN_VALUE
~~~

Renaming the parameter does not make the token safer. Gateways, APM, or attackers can see the entire URL even if the parameter is not named `access_token`.

### 1.2. An opaque token does not mean a harmless token

An opaque token is usually a random string or a handle referencing state at the Authorization Server. An observer may not be able to decode `sub`, `scope`, or `aud` from the string. Nevertheless:

- The token is sent as a Bearer credential.
- Anyone who has the token can try resending it to the Resource Server.
- The AS can return `active:true` if the token has not expired/been revoked and the caller/context matches.
- The token can grant permission to read data, write data, or call sensitive APIs.
- A leaked token is still a credential, even if the string does not look like a JWT.

**You cannot use "it is opaque so claims cannot be read" as a reason to put a token in a URL.** Confidentiality of metadata and replayability are two separate issues.

### 1.3. Typical anti-patterns

~~~javascript
// ANTI-PATTERN: Bearer access token nằm trong URL.
const url = new URL("https://api.example.test/v1/orders");
url.searchParams.set("access_token", accessToken);

const response = await fetch(url);
~~~

Another way:

~~~java
// ANTI-PATTERN: credential được nối vào query string.
URI uri = UriComponentsBuilder
        .fromUriString("https://api.example.test/v1/orders")
        .queryParam("access_token", accessToken)
        .build()
        .toUri();

restClient.get().uri(uri).retrieve().body(String.class);
~~~

Both examples may work over HTTP, but they create additional leakage surfaces. **HTTP 200 does not prove the credential transport is secure.**

### 1.4. A URL can travel farther than the request you expect

A URL can be copied into:

- Browser address bars and history.
- Bookmarks, tab restore, and session recovery.
- Reverse proxy, load balancer, ingress, CDN, and WAF logs.
- Application access logs and exception messages.
- APM spans, distributed traces, and request sampling.
- Analytics, product telemetry, and click tracking.
- The Referer header when the browser loads resources or navigates pages.
- Screenshots, screen recordings, browser sync, and the clipboard.
- Chat, tickets, email, paste services, and support bundles.
- Cache keys, cache metadata, observability queries, or alert webhooks.

HTTPS protects data in transit between TLS endpoints, but **does not prevent authorized endpoints, proxies, or software from recording the URL**.

## 2. Why do query strings expose Bearer tokens?

### 2.1. Browser history and URL persistence

When a URL containing a token is opened in a browser:

- The URL can be saved in history.
- The browser can restore tabs/sessions after a crash or restart.
- Users can bookmark/share the URL.
- Browser sync can synchronize history to other devices.
- Extensions with URL-reading permissions can see the query.
- The URL can appear in screenshots or screen shares.

Private/incognito browsing is not a substitute for secure credential design; it does not prevent server/proxy logs or all extension/endpoint captures.

### 2.2. Referer leakage

When a page at a URL with a token loads resources or navigates to another origin, the browser may send the `Referer` header according to Referrer Policy. Depending on the policy/browser/context, the source URL may be forwarded partially or in full. A query string containing a token can therefore leak to:

- Analytics scripts and third-party pixels.
- Image/font/CDN hosts.
- External links clicked by users.
- Error/reporting endpoints.
- Embedded widgets and tracking SDKs.

Referrer Policy can reduce some URL transmission paths, but **does not fix the root cause**: the token is still in the URL, browser history, and server-side logs.

### 2.3. Reverse proxies, gateways, and access logs

Many access logs record the request target or full request line. For example, a logging configuration may capture:

~~~text
GET /v1/orders?access_token=OPAQUE_TOKEN_VALUE HTTP/1.1
~~~

A request may pass through CDN -> WAF -> load balancer -> ingress -> service mesh -> application. Only a single hop recording the query string creates another copy of the token. Logging systems often have:

- Retention longer than the access token lifetime.
- Multiple operations teams with read permissions.
- Exports to SIEM/analytics/third-party storage.
- Independent backups/replication.
- Search indexing and incident attachments.

Redaction only at the final application does not erase tokens already logged at an upstream edge proxy.

### 2.4. APM, tracing, and exception reporting

Instrumentation may capture:

- Full URL and query parameters.
- HTTP client request URI.
- Exception messages including the URL.
- Span attributes such as `url.full`, `http.target`, or custom tags.
- SQL/cache keys if the application puts the URL/token into a key.
- Browser monitoring SDK breadcrumbs.

Do not assume APM automatically redacts access tokens. Check the source SDK, instrumentation agent, collector processor, and backend retention. The best redaction starts **before a sensitive URL is created or captured**, not just masking the dashboard UI.

### 2.5. Caches and cache keys

CDN/proxy/browser caches can use the URL as a cache key. If an access token is in the query:

- The token becomes part of the cache key/metadata.
- Cache diagnostics or purge reports may store the URL.
- Misconfigured cache rules can cache responses containing personal data.
- Shared caches can return the wrong response if the cache key omits the query or auth context.
- Debugging tools can display the intact URL.

A `Cache-Control: no-store` header on sensitive responses is defense-in-depth, but **does not guarantee the URL query will not be logged or saved in browser history**.

### 2.6. Redirects and URL propagation

If an endpoint receives a token query and returns a redirect, the system may:

- Forward the query to the new location.
- Create a `Location` header containing the credential.
- Log both the source URL and destination URL.
- Put the token into link tracking or a redirect allowlist.
- Be abused via open redirect to send the URL/token to an unintended origin.

Do not redirect a URL containing a Bearer token; do not put tokens into URL shorteners or redirect services.

### 2.7. Log aggregation and access permissions

Logs can be copied to multiple systems and regions. A token that once existed in a URL can appear in:

- Raw access logs.
- Parsed fields.
- Search indexes.
- Long-term archives.
- SIEM event payloads.
- Alert snapshots.
- Support exports.
- Backup and disaster recovery copies.

Therefore, **removing the token from the browser URL does not delete recorded copies**. If exposed, treat it as a credential exposure and handle the token lifecycle.

## 3. RFC 6750 and ways to transmit Bearer tokens

### 3.1. The Authorization header is the preferred method

Example:

~~~http
GET /v1/orders?status=open HTTP/1.1
Host: api.example.test
Authorization: Bearer OPAQUE_TOKEN_VALUE
Accept: application/json
~~~

The client sends the access token in the `Authorization` header over HTTPS. The query string contains only functional parameters such as filters, paging, or non-sensitive resource identifiers.

RFC 6750 Section 2.1 describes Bearer tokens in the Authorization request header. This is the appropriate method for standard API clients.

### 3.2. RFC 6750 Section 2.3: URI query parameter is a legacy option

RFC 6750 describes the URI Query Parameter method, but **does not recommend using it** because URLs are likely to be logged. The specification requires considering the security weaknesses of this transport method and preferring the Authorization header whenever possible.

Legacy example:

~~~http
GET /resource?access_token=OPAQUE_TOKEN_VALUE HTTP/1.1
Host: api.example.test
~~~

Do not interpret the fact that an RFC describes a transport method as meaning that method is secure or recommended for new APIs. For new designs, use the Authorization header.

### 3.3. Request body is not the default replacement for the header

RFC 6750 also describes a form-encoded body method under limited conditions, including HTTP POST and content type `application/x-www-form-urlencoded`. This is not a reason to arbitrarily place tokens in JSON bodies or query strings.

Practical order of preference:

1. Authorization Bearer header for standard HTTP APIs.
2. A securely designed BFF session/cookie for browsers when appropriate.
3. A separate, short-lived, restricted credential exchange/ticket for special transports that cannot send headers.
4. Body method only when truly necessary and meeting protocol contract conditions; still requires TLS, `no-store`, and redaction.

Do not send the same token via multiple methods in the same request. Avoid letting proxies/SDKs convert a token from header to query.

### 3.4. HTTPS is mandatory but not sufficient

TLS protects the token in transit, but the URL can still be recorded at browsers, servers, proxies, caches, telemetry, and logs. Using HTTPS **does not make query tokens safe**.

### 3.5. Query parameters are not only `access_token`

All of the following aliases must be detected and treated as credentials when they contain tokens:

~~~text
?access_token=
?token=
?bearer=
?auth=
?authorization=
?session=
?jwt=
?credential=
~~~

Do not automatically redact every `token` parameter with an overly broad regex if it breaks logs/search; instead build a reviewed allowlist/denylist, but **do not miss active aliases**. Prioritize eliminating the source that generates token queries.

## 4. Distinguishing access tokens from other values in URLs

### 4.1. OAuth authorization code in redirects

Authorization Code flow usually redirects the browser back to the redirect URI with `code` and `state` in the query:

~~~text
https://client.example.test/callback?code=AUTHORIZATION_CODE&state=RANDOM_STATE
~~~

An authorization code is not an access token. Nevertheless, the code is also a short-lived, single-use credential and must be protected:

- Use Authorization Code + PKCE.
- Validate `state`/OIDC `nonce` per protocol.
- Exact redirect URI matching.
- Do not log `code`/`state`.
- Redeem the code at the backend/Client per contract.
- Do not place access tokens or refresh tokens in the redirect URL.

### 4.2. OIDC ID token

An ID token asserts authentication information for an OIDC Client; an access token grants permission to call a Resource Server. Do not replace an access token query with an ID token query. An ID token also contains sensitive data and should not be put in a URL.

### 4.3. Refresh token

A refresh token can have a longer lifetime than an access token and is used to obtain new tokens. Putting a refresh token in a URL is even more dangerous: the exposure window is larger and it can mint new access tokens for an attacker. Do not pass refresh tokens in queries, browser links, or analytics.

### 4.4. Opaque token vs JWT

A JWT has an easily recognizable header/payload structure; an opaque token may have no readable structure. Yet both can be Bearer access tokens. **The anti-pattern lies in the transport and where the credential is stored**, not in decodability.

### 4.5. One-time ticket

A one-time ticket is not automatically safe if placed in a query. It can still leak via logs/Referer/history. If a transport requires using a URL, the ticket needs:

- Not to be the original access token/refresh token.
- Single-use, atomic consumption.
- Very short TTL.
- Audience/resource/path binding.
- Minimal scope.
- Not exchangeable for long-lived tokens without additional proof.
- Redaction at every proxy/log/trace.
- `no-referrer`/`no-store` and no external redirects.
- Replay/race tests.

Prefer cookies/sessions or secure handshakes whenever possible; a one-time ticket is an exception requiring threat review, not a general pattern for APIs.

### 4.6. Pre-signed URL

A pre-signed URL can be a capability credential: whoever holds the URL can access the resource within the signed duration/permissions. It is not an OAuth access token, yet still carries leakage risks via history/logs/referrer. Limit method/object/expiry, apply redaction and `no-store`, and avoid public sharing. Do not use pre-signed URLs to replace OAuth authorization for general APIs.

## 5. How to send access tokens properly

### 5.1. Browser fetch: Authorization header

~~~javascript
const response = await fetch("https://api.example.test/v1/orders?status=open", {
  method: "GET",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Accept": "application/json"
  },
  cache: "no-store",
  credentials: "omit"
});

if (response.status === 401) {
  // Xử lý invalid_token hoặc authentication challenge theo contract.
}
~~~

This example uses the header and the URL does not contain the token. `cache: "no-store"` is an option for browser fetch cache behavior; it does not replace server-side cache policies or TLS.

### 5.2. Java/Spring RestClient

~~~java
String result = restClient.get()
        .uri("https://api.example.test/v1/orders?status=open")
        .headers(headers -> headers.setBearerAuth(accessToken))
        .retrieve()
        .body(String.class);
~~~

Ensure the HTTP client does not log the Authorization header, request body, or token via wiretap/debug logging. Do not put the token into the URI builder, exception context, or metric tags.

### 5.3. Java WebClient

~~~java
Mono<OrderPage> result = webClient.get()
        .uri("https://api.example.test/v1/orders?status=open")
        .headers(headers -> headers.setBearerAuth(accessToken))
        .retrieve()
        .bodyToMono(OrderPage.class);
~~~

If using OAuth2 Client Manager/authorized client support, prefer Spring Security's built-in mechanism instead of manually building headers and managing refresh tokens. Logging/redaction settings still must be checked on the connector and HTTP client.

### 5.4. cURL

~~~bash
curl --fail-with-body \
  --header "Authorization: Bearer ${ACCESS_TOKEN}" \
  --header "Accept: application/json" \
  "https://api.example.test/v1/orders?status=open"
~~~

Do not use `-v`/trace in production when it can print the Authorization header. Avoid pasting commands with real tokens into shell history, CI logs, or tickets. Use an appropriate environment/secret manager and restrict process environment credential exposure according to the OS threat model.

### 5.5. Server-to-server

Service A calls Service B over TLS:

~~~http
POST /v1/orders HTTP/1.1
Host: orders.internal.example.test
Authorization: Bearer OPAQUE_ACCESS_TOKEN
Content-Type: application/json
Accept: application/json

{"sku":"SKU-100","quantity":2}
~~~

The token is in the header; the body contains only business data. The Resource Server must still introspect/validate the proper issuer, audience, scope, `exp`, tenant, and policy.

### 5.6. Do not put tokens in the URI during redirects

Wrong:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?access_token=OPAQUE_TOKEN_VALUE
~~~

Better: the Client obtains the token via the token endpoint response per OAuth flow; a BFF stores credentials server-side or the Client keeps the token in appropriate secure storage; subsequent API requests send the Authorization header. Do not turn the redirect URI into an access token transport.

## 6. Browser-specific transports: SSE, WebSocket, and cookies

### 6.1. Server-Sent Events with EventSource

Native browser `EventSource` does not provide a standard API to set arbitrary Authorization headers. This often tempts developers to add the access token to the URL:

~~~javascript
// ANTI-PATTERN
const events = new EventSource(
  "/events?access_token=" + encodeURIComponent(accessToken)
);
~~~

Better options:

1. Use `fetch()` with the Authorization header and read the streaming response via `ReadableStream` if the application can handle SSE framing.
2. Use a Backend-for-Frontend (BFF) with server-side OAuth tokens; the browser calls a same-origin endpoint with a session cookie.
3. Use a short-lived, single-use, audience/path-bound ticket if no other option exists and security review approves.

Do not send long-lived access tokens in an EventSource URL just because the native API lacks header support.

### 6.2. Fetch streaming

Conceptual example:

~~~javascript
const response = await fetch("/events", {
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Accept": "text/event-stream"
  },
  cache: "no-store"
});

if (!response.ok || !response.body) {
  throw new Error("Event stream unavailable");
}

const reader = response.body.getReader();
// Parse SSE frames incrementally; handle reconnect and cancellation.
~~~

The application needs a compliant SSE parser (line endings, event/data/id/retry, UTF-8, reconnect policy) and must handle abort/backpressure. Do not write a naive parser that ignores frame boundaries or reconnect semantics.

### 6.3. WebSocket browser API

The native WebSocket constructor does not allow setting arbitrary Authorization headers. Avoid this workaround:

~~~javascript
// ANTI-PATTERN
const socket = new WebSocket(
  "wss://api.example.test/ws?access_token=" + accessToken
);
~~~

Options:

- BFF/session cookie for same-site browser apps; the cookie must have appropriate `Secure`, `HttpOnly`, `SameSite`, and CSRF/origin protections.
- Authenticate via first message after upgrade **only if** the server does not permit subscribing/reading/writing before authentication; payloads and frames must not be logged.
- A one-time handshake ticket with short TTL, atomic consume, audience/path binding, and replay tests, if the threat model accepts it.
- For native/non-browser clients, the Authorization header can be used if the WebSocket library supports it.

Do not use long-lived access tokens in query strings to work around browser API limitations.

### 6.4. Cookies are not automatically a complete solution

Cookies can be suitable for BFF/browser sessions:

~~~http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The cookie contains the **BFF's session identifier**; OAuth access/refresh tokens are kept server-side. The BFF calls downstream APIs using the Authorization header.

When the browser sends cookies automatically to the server, consider:

- CSRF (`SameSite` does not replace threat analysis).
- Origin/Referer checks per policy.
- Session fixation and rotation.
- `Secure`/`HttpOnly`/`Path`/`Domain`/host prefixes.
- Session expiry/logout/revocation.
- XSS: `HttpOnly` reduces cookie reading, but does not prevent running scripts from acting under the session.
- Cross-site embedding/third-party cookie restrictions.

Do not place raw OAuth access tokens into cookies and assume they are safe; design cookie sessions and token custody separately.

### 6.5. Conditional one-time handshake ticket

If a WebSocket/SSE integration must use a URL and cannot use cookies/BFF or fetch headers, a specialized ticket can reduce impact:

~~~text
Browser -> authenticated backend:
    POST /stream-tickets
    Authorization: Bearer <access token>

Backend:
    validates token and intended stream permission
    creates random one-time ticket:
      TTL <= very short policy window
      audience = stream-gateway
      path = /ws
      scope = stream:connect
      single-use atomic consume
    returns ticket

Browser -> stream gateway:
    wss://stream.example.test/ws?ticket=<ONE_TIME_TICKET>
Gateway:
    consumes ticket once before granting access
~~~

The ticket can still appear in URL logs/history; therefore, only use it when URLs are redacted at the edge, with a very short TTL, atomic consumption, `no-referrer`/`no-store`, and no redirects. The ticket must not be a long-lived access token or have permission to call other APIs. If the ticket is exposed after consumption, replay must fail.

### 6.6. CORS does not make query tokens safe

CORS determines whether browser JavaScript may read a response per policy. CORS does not remove URLs from access logs, does not stop all requests from being sent, does not protect browser history, and does not turn a Bearer token in a query string into a secret. Do not view `Access-Control-Allow-Origin` as a token redaction measure.

## 7. Defense-in-depth for browsers and HTTP responses

### 7.1. Referrer Policy

Set a restrictive referrer policy for pages with authentication context, for example:

~~~http
Referrer-Policy: no-referrer
~~~

This policy reduces the risk of the source URL being sent in `Referer`. It **does not** prevent browser history, proxy access logs, URL screenshots, or previously captured tokens. Do not use it as a reason to keep passing tokens in queries.

### 7.2. Cache-Control

For responses containing sensitive data or auth callbacks, consider:

~~~http
Cache-Control: no-store
Pragma: no-cache
~~~

This helps reduce storing responses in HTTP caches per the corresponding semantics; it does not remove URLs/queries from logs or browser history. CDN/service worker/application cache configurations must be reviewed separately.

### 7.3. OAuth callback URLs

Authorization code callbacks may require query params per protocol. After the backend/Client processes `code`/`state`:

- Validate `state` and redeem `code` once with PKCE.
- Do not log raw callback URLs.
- Redirect to a clean URL without `code`/`state`.
- Apply `no-referrer` and `no-store` to the callback page.
- Do not load third-party scripts before consuming/cleaning the callback.
- Do not put access tokens/refresh tokens in the callback URL.

Using `history.replaceState()` in an SPA can clean the address bar after reading the callback, but **does not erase** proxy/server logs or recorded browser/network telemetry.

### 7.4. Redirects and open redirects

- Do not construct a `Location` header from an untrusted URL containing a token.
- Do not allow redirecting to arbitrary hosts from user-controlled parameters.
- Do not forward sensitive query strings through a redirect chain.
- Do not use URL shorteners/tracking redirects for credentials.
- Validate allowlisted redirect URIs per the OAuth/OIDC contract.
- Handle authorization code callbacks independently of access-token transport.

### 7.5. Service workers and browser extensions

Service workers can intercept requests/responses and cache by URL. Browser extensions may have permissions to read tabs/URLs. You need to:

- Never cache credential-bearing URLs.
- Never send tokens via analytics scripts.
- Review extension permissions in managed environments.
- Never include raw tokens in service worker cache keys.
- Clear sensitive app data/sessions on logout per policy.
- Never treat `private/incognito` as a security boundary.

## 8. Proxies, CDNs, and logging: stopping leaks at the source

### 8.1. Common path

~~~mermaid
flowchart LR
    B["Browser / Client"] --> CDN["CDN / WAF"]
    CDN --> LB["Load balancer"]
    LB --> ING["Ingress / Gateway"]
    ING --> MESH["Service mesh"]
    MESH --> RS["Resource Server"]
    RS --> APM["APM / tracing"]
    CDN -.-> LOG["Central log / SIEM"]
    LB -.-> LOG
    ING -.-> LOG
    MESH -.-> LOG
    RS -.-> LOG
    APM -.-> LOG
~~~

If a query has a token, every hop can become a place where credentials are copied. Redaction must be checked at every layer, not only in the application.

### 8.2. Fields to review

| Layer | Field/feature likely to capture queries | Action |
|---|---|---|
| Nginx/Ingress | Request line, `$request_uri`, `$request` | Avoid logging full request targets; use verified path-only fields. |
| Apache | Request line and query format | Do not record queries containing credentials. |
| Load balancer | URL/request path attributes | Review access log schema and exports. |
| CDN/WAF | Full URI, query strings, security event samples | Redact/omit credential params at the edge. |
| Service mesh | HTTP target/path, span attributes | Disable sensitive body/URL capture or sanitize. |
| Application | Request URI, exceptions, controller params | Do not log raw URI/tokens. |
| APM | Full URL, breadcrumbs, HTTP spans | Redact at the instrumentation source. |
| Analytics | Page URL/campaign params | Do not send auth callback/token URLs. |
| SIEM | Parsed query params | Filter, retention/access controls, and purge. |

### 8.3. Illustrative Nginx log format

In Nginx, `$request` and `$request_uri` can include the query string; `$uri` is typically the normalized path without the query. A log format that reduces risk:

~~~nginx
log_format safe_api '$remote_addr $request_method $uri $server_protocol '
                    '$status $body_bytes_sent $request_time';

access_log /var/log/nginx/api_access.log safe_api;
~~~

This is an **example**, not a universal configuration. Test actual access logs, error logs, upstream logs, WAF/CDN logs, and any additional modules; other variables might still contain full URLs. Do not enable debug logging "just to be sure" in production when tokens may appear.

### 8.4. Apache and other proxies

In Apache, the request-line format can contain the query string; access log configuration must choose path-only fields and avoid recording queries. For Envoy, ingress controllers, cloud load balancers, and CDNs, field names/log schemas differ. Test using a synthetic marker credential and search for the marker in **every** permitted sink; do not use real production tokens to test redaction.

### 8.5. Application logging

Wrong:

~~~java
log.info("Calling resource URL: {}", request.getRequestURI());
log.debug("Authorization request: {}", request);
log.warn("Request failed: {}", exception.getMessage());
~~~

Objects/exceptions can contain URIs, headers, or queries. Better:

~~~java
log.info("Resource request failed: method={}, route={}, status={}, traceId={}",
        method, routeTemplate, status, safeTraceId);
~~~

Log a route template like `/v1/orders/{orderId}` if policy permits; do not log raw URLs, Authorization headers, tokens, token fingerprints, or arbitrary query values. Exception messages must be sanitized before logging.

### 8.6. Redaction must run before any export

If a collector receives raw spans/logs and only masks them on the dashboard, raw credentials can still persist in queues, disk buffers, retry storage, and backend ingestion. Priority order:

1. Never generate URLs containing tokens.
2. Never capture sensitive headers/bodies/queries at the SDK/source.
3. Sanitize at the gateway/agent before export.
4. Collector processor defense-in-depth.
5. Backend access/retention controls.
6. Purge/backups/incident procedures when leaked.

## 9. Designing Clients and backends that do not create token queries

### 9.1. Separate resource URLs from credentials

API URLs should describe the resource/business query:

~~~text
GET /v1/orders?status=open&page=2
~~~

Credentials reside separately in the header:

~~~http
Authorization: Bearer OPAQUE_ACCESS_TOKEN
~~~

Do not concatenate tokens into URLs via string concatenation, URL builders, templates, redirect helpers, or SDK wrappers. Create an API client abstraction with methods accepting the token for the header so developers do not manually construct requests.

### 9.2. A safer API client wrapper

~~~java
public final class OrdersApiClient {
    private final RestClient restClient;

    public OrdersApiClient(RestClient restClient) {
        this.restClient = restClient;
    }

    public String listOrders(String accessToken, String status) {
        return restClient.get()
                .uri(builder -> builder
                        .path("/v1/orders")
                        .queryParam("status", status)
                        .build())
                .headers(headers -> headers.setBearerAuth(accessToken))
                .retrieve()
                .body(String.class);
    }
}
~~~

The wrapper still needs to:

- Accept tokens only from a trusted token provider/authorized client.
- Never log the token or request object.
- Ensure URI queries contain only allowlisted business parameters.
- Have the HTTP client use TLS and hostname verification.
- Have clear timeouts, retries, and redirect policies.
- Never automatically forward the Authorization header to untrusted redirect hosts.
- Never use raw URLs as metric labels.

### 9.3. Disable automatic redirects or control credential forwarding

Different HTTP clients behave differently regarding the Authorization header during redirects. Check:

- 301/302/303/307/308 semantics.
- Does it forward the Authorization header to another host?
- Does it preserve body/method?
- Does it log original and redirected URIs?
- Does it allow redirects to arbitrary domains?

Only follow allowlisted same-origin redirects per contract; do not forward credentials to different origins. For OAuth callbacks, validate redirect URIs independently.

### 9.4. Do not pass tokens via message broker/job URLs

Anti-pattern:

~~~json
{
  "job": "generate-report",
  "callback_url": "https://worker.example.test/run?access_token=OPAQUE_TOKEN"
}
~~~

Putting tokens in queue payloads can store them on broker disks, dead-letter queues, tracing, and replay tooling. Instead:

- Send a job ID or non-credential opaque reference.
- Workers obtain their own service identity/token via workload identity/client credentials.
- If user authorization must be delegated, use token exchange/delegation per policy instead of copying bearer tokens into URLs.
- Limit queue payloads, retention, and DLQ access.
- Do not serialize Authorization headers into job metadata.

### 9.5. Do not pass tokens in image/document links

Do not embed tokens into:

- Download links in emails.
- QR codes.
- PDF/document URLs.
- Chat/Slack/Teams links.
- Analytics event properties.
- Browser bookmarks.
- Mobile deep links.
- Password reset/activation URLs.

If a resource access link is needed, use an authenticated session or a short-lived, single-purpose link/ticket with minimal scope and threat review; do not reuse OAuth access tokens.

### 9.6. URL parameters can still contain other sensitive data

Not every query parameter is a Bearer credential, but PII, emails, account numbers, search terms, and personal identifiers can also leak via history/logs/referrer. Minimize query data, avoid PII when safer options exist, and apply retention/access policies. Do not confuse "not a token" with "not sensitive".

## 10. Legacy exceptions: if query tokens cannot be removed immediately

### 10.1. Real legacy cases exist

An older integration might:

- Only support download links and lack header customization.
- Use EventSource/WebSocket browser APIs.
- Have embedded devices that do not support Authorization headers.
- Be constrained by a vendor callback protocol.
- Have released client SDKs that cannot be upgraded immediately.

This is a **time-bound exception requiring mitigation**, not a pattern for new APIs. Establish an owner, migration deadline, risk acceptance, and telemetry to see how many consumers remain.

### 10.2. Minimum conditions for an exception

If threat review determines a query ticket/credential is unavoidable within a narrow boundary:

- Do not use refresh tokens or long-lived access tokens.
- Use a dedicated, high-entropy, single-use, atomically consumed ticket.
- Shortest TTL needed for the handshake; do not use long expiry for convenience.
- Bind audience, endpoint/path, method, or session/client context.
- Minimal scope, disallowing calls to other APIs.
- Do not redirect tickets to other hosts.
- Redact queries at CDN/WAF/LB/ingress/mesh/application/APM/SIEM.
- Referrer Policy `no-referrer` and response `Cache-Control: no-store`.
- Rate-limit ticket issuance/consumption and prevent brute-force.
- Replay, race, duplicate consume, and clock-skew tests.
- Expiry/revocation/incident handling with an owner.
- Sunset date and periodic exception reviews.

Even when meeting these conditions, URLs remain a leakage surface; tickets only reduce the blast radius.

### 10.3. Do not "wrap" access tokens with Base64 or URL encoding

The following approaches do **not** protect credentials:

~~~text
?token=BASE64(access_token)
?token=URLENCODE(access_token)
?token=HEX(access_token)
?token=ROT13(access_token)
~~~

Base64/URL encoding/hex/ROT13 are representation transformations, not encryption or proof-of-possession. Attackers who obtain the URL can decode/replay it.

### 10.4. Hashes/HMACs in URLs also need evaluation

If a URL contains an HMAC/signed token, that value can be a bearer capability: anyone with the URL can use it. HMAC guarantees integrity/authenticity of the signed data, **not** token confidentiality, and does not prevent replay. Signed URLs must restrict object/method/expiry and be protected from logs/history/referrer like credentials.

### 10.5. Do not use IP binding as the sole control

IP binding can cause false rejects after NAT/mobile network changes and does not prevent token use from the same network/proxy. It can be a risk signal, not a replacement for TLS, audience/scope, expiry/revocation, rate limiting, or sender-constrained token design.

## 11. Redaction policy for observability

### 11.1. Design an allowlist instead of capturing everything and deleting later

An HTTP span/log usually only needs:

- HTTP method.
- Route template, not the full URL.
- Status code.
- Approved service/route/resource name.
- Non-sensitive duration/size.
- Safe correlation ID.
- Bounded outcome/error class.
- Trusted environment/region.

Avoid recording:

- Raw URL/full query.
- Authorization/Cookie/Set-Cookie headers.
- Request/response bodies containing tokens.
- Per-request token fingerprints.
- Full exception messages from HTTP clients.
- Raw subject, email, user ID, or tenant ID without a policy.
- Redirect Location with credentials.

### 11.2. OpenTelemetry attributes

Do not attach access tokens to span attributes/baggage. Fields like `url.full` or `url.query` can contain queries; disable/sanitize them per the instrumentation version and semantic conventions in use. Do not assume collector UI masking removes raw spans in exporter queues/backends.

### 11.3. Safe correlation IDs

Use random request IDs/trace IDs generated by the gateway/service. Do not create correlation IDs from:

- Access token prefixes.
- Fixed token hashes/HMACs.
- User emails.
- Session cookies.
- Authorization codes.

Correlation IDs are only for linking events, not credentials or proofs of identity.

### 11.4. Test redaction with synthetic markers

Create a clear test credential such as `SYNTHETIC_SECRET_DO_NOT_LOG_123` in the test environment, send it through every path to test, and search for the marker in:

- Proxy access/error logs.
- Application logs.
- APM spans.
- Collector debug/queues.
- Metric labels.
- SIEM events.
- Alert webhooks.
- Browser telemetry.
- Test reports.

The test passes when the marker **does not appear** in any unauthorized sink. Never use real tokens to test redaction.

### 11.5. Redaction should not destroy debug usefulness

Replace the full URL with the route template and allowlisted query keys:

~~~text
method=GET
route=/v1/orders
query_keys=status,page
status=401
error_class=invalid_token
trace_id=7b8d... (random correlation ID)
~~~

Do not log sensitive query values. Even for non-sensitive business query parameters, data classification and cardinality controls are still required.

## 12. If a token was put into a URL: incident response

### 12.1. Treat as credential exposure

If an access token appeared in a URL accessible by logs/history/third-party telemetry, treat it as a credential exposed to wherever that data can be read. Do not wait for proof of attacker replay before starting containment.

### 12.2. Containment steps

1. **Stop generating new leaks:** fix the Client/API/redirect so tokens are no longer added to queries.
2. **Determine scope:** Client, issuer, audience, token lifetime, exposure window, URL routes, regions.
3. **Revoke impacted credentials:** via the appropriate AS token revocation/grant/session policy.
4. **Protect caller credentials:** if introspection Client secrets/certs also leaked, rotate per incident plan.
5. **Reduce access:** lock down related log/trace exports and dashboards; do not arbitrarily delete evidence.
6. **Redact/purge:** apply retention/legal controls to logs, APM, SIEM, caches, backups, and exported copies.
7. **Measure revoke propagation:** verify RSs/regions actually reject the token, not just AS commit.
8. **Check replay:** audit via safe correlation, IP/risk context, and resource actions; do not re-log the token.
9. **Restore Client:** issue new credentials, clear browser/session state per policy, avoid refresh storms.
10. **Post-incident:** root cause, data exposure scope, tests, owners, and legacy transport deprecation deadline.

### 12.3. Do not send tokens in tickets to ask "is this token still active?"

Use an appropriately authorized AS admin/introspection tool and synthetic test identities; do not paste Bearer tokens into chat, email, tickets, issue trackers, or external websites. If investigating a specific token is necessary, use a restricted workflow with auditing, secret handling, and access controls.

### 12.4. Purging has limits

Deleting one log file does not guarantee the token vanished from:

- Replicated object storage.
- Search indexes.
- SIEM hot/cold storage.
- APM trace archives.
- Queue retry/dead-letter storage.
- Backups/snapshots.
- Exports and attachments.

Identify data lineage, retention, backup expiry, and legal hold; record where immediate purge is impossible and what access restrictions are applied. Never claim "completely wiped" when only masked on a dashboard.

### 12.5. Token revocation does not replace credential rotation

If only an access token leaked, revoke the appropriate token/grant per policy. If a refresh token or Client secret leaked, handle the family/Client credentials separately. If an HMAC key/private key leaked, follow the key compromise procedure. Do not use a single access token revocation to conclude the entire credential set is safe.

## 13. Prevention in code review and CI

### 13.1. Static search patterns

Common patterns can be searched in code:

~~~text
queryParam("access_token"
searchParams.set("access_token"
?access_token=
?token=
?bearer=
new EventSource(...access_token
new WebSocket(...access_token
UriComponentsBuilder...queryParam(...token
accessToken + "&"
"access_token=" +
~~~

These are heuristics and can have false positives/negatives. Do not only grep literal `access_token` because developers may use aliases or dynamic URL builders.

### 13.2. Lint rules and API design

- API client libraries expose tokens only via Authorization header helpers.
- Prohibit methods accepting full URLs already containing tokens.
- Separate typed `AccessToken` from `URI`/`String` builders so accidental concatenation is difficult.
- Review code creating `EventSource`/`WebSocket`/redirects.
- Ban logging raw request/response objects in auth paths.
- Add secret scanners/log scanners for CI artifacts.
- Contract tests assert URIs contain no token parameters.
- Security unit tests for redirect/cookie/referrer/cache behavior.

### 13.3. Unit test ensuring clean URIs

~~~java
@Test
void accessTokenIsSentOnlyInAuthorizationHeader() {
    MockWebServer server = new MockWebServer();
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setBody("{\"ok\":true}"));

    String fakeToken = "SYNTHETIC_OPAQUE_TOKEN";
    client.callOrders(server.url("/v1/orders").uri(), fakeToken);

    RecordedRequest request = server.takeRequest();

    assertEquals("/v1/orders", request.getPath());
    assertEquals("Bearer " + fakeToken,
            request.getHeader("Authorization"));
    assertFalse(request.getPath().contains(fakeToken));
}
~~~

This is an example with MockWebServer; adjust methods/test frameworks for the actual Client. Add assertions that request logs/traces do not contain the fake token.

### 13.4. Integration test at the gateway

Send a synthetic marker query token through the gateway test stack and assert:

- Gateway rejects or routes according to an approved legacy policy.
- Access logs do not record the marker.
- APM spans do not record the marker.
- Redirect `Location` does not contain the marker.
- CDN/WAF/SIEM exports do not contain the marker.
- RS does not accept query tokens outside legacy exceptions.
- The Authorization header path works normally.

### 13.5. CI policies should not only block the name `access_token`

A good scanner must check multiple aliases and sinks while avoiding false positives on test docs. Approach:

- Rules by source (token provider/credential type).
- Rules by sink (URI builder, redirect, logging, analytics).
- Taint analysis if available.
- Unit/contract tests with synthetic markers.
- Allowlist exceptions with owner/expiry.
- Scan build logs/test reports/artifacts.
- Review when adding new HTTP clients, tracing agents, or proxies.

## 14. Enforcing policy at the Resource Server

### 14.1. Only accept Bearer tokens from the Authorization header

The Resource Server should explicitly define supported token transports. For standard HTTP APIs:

- Accept `Authorization: Bearer <token>`.
- Do not enable URI query parameter transport.
- Do not enable form body transport without a reviewed use case.
- Reject requests carrying credentials in multiple places.
- Do not log raw headers/queries.
- Do not accept arbitrary custom token headers without a protocol contract.

### 14.2. Spring Security: lock down URI query parameter transport

Servlet Resource Server example:

~~~java
@Bean
SecurityFilterChain apiSecurity(
        HttpSecurity http,
        OpaqueTokenIntrospector introspector) throws Exception {

    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
    resolver.setAllowUriQueryParameter(false);
    resolver.setAllowFormEncodedBodyParameter(false);

    http
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .bearerTokenResolver(resolver)
            .opaqueToken(opaque -> opaque
                .introspector(introspector)));

    return http.build();
}
~~~

This is a Spring Security Servlet example; verify API versions, other `SecurityFilterChain`s, public routes, CSRF/CORS, and exception handling in the actual application. `DefaultBearerTokenResolver` has version-dependent defaults; explicit configuration shows reviewers that URI query/body transport is disabled.

### 14.3. Reject query tokens even when a header is also present

RFC 6750 recommends against using multiple transport methods in the same request. A strict policy can be:

~~~text
if request contains access_token query parameter:
    reject as unsupported credential transport
else:
    resolve Bearer from Authorization header only
~~~

If a query has a non-OAuth business parameter named `token`, distinguish it by API contract; do not log the value. For legacy exceptions with expiry, isolate separate routes/gateways rather than enabling a global query resolver.

### 14.4. Do not write an overly permissive custom resolver

A custom resolver should not:

- Read `access_token` from header, query, body, cookie, and arbitrary JSON simultaneously.
- Accept tokens from path segments.
- Arbitrarily trim/normalize token bytes.
- Select the issuer based on an unverified token.
- Fall back to query if the header is malformed.
- Ignore duplicate credentials.
- Log the raw request on parse failure.

Each supported transport requires its own contract, validation, redaction, and tests.

### 14.5. Do not confuse query parameters with Authorization challenges

When a Bearer token is missing/invalid, the RS can return 401 and `WWW-Authenticate: Bearer ...` per RFC 6750. Do not include the token in the challenge/response body to "help Client debug". Error descriptions must be bounded and must not contain credentials.

## 15. Gateway, CDN, and API policy

### 15.1. Block token queries at the edge

The edge gateway can reject requests if it sees an unsupported token transport parameter. Illustrative policy:

~~~text
Protected API routes:
    allow Authorization: Bearer
    reject query parameter access_token
    reject duplicate token transport
    never log query values or Authorization
    never redirect a token-bearing URL
    preserve TLS and upstream hostname validation
~~~

Do not only block one exact spelling; check aliases existing in the integration. However, avoid blocking unrelated business query keys without evidence.

### 15.2. Reject before requests reach multiple logging hops

If a token query has already passed through CDN/WAF and load balancer, application-level rejection is too late to prevent leakage at the edge. Block at the **earliest trusted edge** after defining the contract; simultaneously ensure edge logs do not write the raw URI before policy runs.

### 15.3. Do not rewrite query tokens into Authorization headers at the gateway

Some teams think they can accept a query token at the edge and move it to the header before forwarding. This still puts the token in the URL in the browser and CDN/WAF/access logs prior to rewrite. Rewriting does not eliminate browser history/referrer and upstream logs. Use headers from the Client from the beginning.

### 15.4. Cache policy for protected responses

For API responses containing identity-dependent data:

- Configure caching per auth context or bypass shared caching per policy.
- Never cache responses based solely on URL if the body depends on the Authorization header.
- Check `Vary: Authorization` semantics if caching must distinguish auth, but do not view it as a default solution for credential leakage.
- Prefer `Cache-Control: private, no-store` for highly sensitive responses per policy.
- Verify CDN cache rules do not ignore Authorization/query.
- Test cross-user cache poisoning/data disclosure.

Do not rely on `no-store` to prevent token queries in access logs; those are two separate controls.

### 15.5. Error pages and redirects

Gateway/WAF error pages must not echo full request URLs, query params, or headers. Do not put the raw request target into HTML, JSON error details, `Location` headers, or troubleshooting links. Generate a safe correlation ID and log bounded route/status/reason.

## 16. Distinguishing HTTP access token queries from other cases

### 16.1. Business query parameters

Queries like `status=open`, `page=2`, `sort=created_at` are typically business inputs. They are not automatically credentials, but can contain PII/sensitive search terms. Validate/allowlist, encode properly, and limit logs and cardinality.

### 16.2. OAuth authorization code callback

The `code` query parameter in an Authorization Code redirect is part of the flow; it is not an access token. The code needs one-time redemption, PKCE, `state`, redirect URI binding, and log/referrer controls. After redemption, clean the callback URL and redirect to a page without `code`.

### 16.3. OIDC response modes

OIDC/OAuth response modes can place authorization response parameters in `query` or `form_post` depending on flow/profile. Do not infer that because `code` is in the query, access tokens are also permitted in the query. The token endpoint returns the access token in the response body per protocol; the Client holds it and sends it to the RS via the Authorization header.

### 16.4. URL fragments are not an alternative

Some legacy implicit-flow responses placed tokens in the URI fragment (`#access_token=...`). Fragments are usually not sent in the HTTP request target to the server, but can still leak in browser history, scripts/extensions, screenshots, and client-side telemetry. Do not switch from query to fragment to "fix" the anti-pattern; use Authorization Code + PKCE per OAuth/OIDC best practice.

### 16.5. GraphQL and API query parameters

GraphQL GET requests may place `query`/`variables` in the URL. Do not put access tokens in variables or query text. Send the Authorization header; for mutations/sensitive operations, use POST per API contract and cache policy. Query variables can also contain PII, so do not log raw query strings.

### 16.6. Webhook callback URLs

Webhook registrations may store callback URLs in databases, admin screens, and delivery logs. Do not append access tokens to callback URLs. Use webhook signing secrets/signatures, mTLS, or a dedicated authentication scheme per contract; rotate secrets and redact payloads.

### 16.7. Download URLs

If a file download is needed for a browser without Authorization header support, the BFF can authenticate the user/session and stream the file. If using a pre-signed URL, treat the URL as a bearer capability with restricted object/method/time scope; do not reuse OAuth access tokens, do not log the URL, and avoid third-party redirects.

## 17. Security review: threat model for query tokens

### 17.1. Assets

- Opaque access tokens and refresh tokens.
- AS introspection caller credentials.
- User/tenant data the token grants access to.
- Session identifiers and one-time tickets.
- Authorization code/PKCE transaction data.
- Audit/telemetry containing request metadata.

### 17.2. Threat actors and exposure points

| Actor/point | Opportunity | Impact |
|---|---|---|
| Shared device/browser profile | History, sync, tab restore. | Token replay by another user. |
| Browser extension/XSS | Read URL/page state or issue requests. | Token theft/authorized actions. |
| Third-party analytics | Referer/page URL capture. | Cross-origin leakage. |
| CDN/proxy/log reader | Full request URI in logs. | Replay, broad data exposure. |
| APM/SIEM user | Search full URL/traces. | Unnecessary credential access. |
| Support ticket recipient | Link/screenshot/paste. | Credential disclosure. |
| Cache misconfiguration | URL-key/response reuse. | Token leakage or cross-user data. |
| Redirect/open redirect | Query forwarded to untrusted host. | Credential exfiltration. |
| Malicious insider | Search/exports/backups. | Unauthorized replay. |

### 17.3. Illustrative attack path

~~~mermaid
sequenceDiagram
    autonumber
    participant U as User browser
    participant API as Resource Server
    participant LOG as Proxy/APM logs
    participant X as Untrusted reader
    participant AS as Authorization Server

    U->>API: GET /orders?access_token=opaque
    API->>LOG: Request URI captured
    LOG-->>X: URL appears in searchable logs
    X->>API: Replay Bearer token in Authorization header
    API->>AS: Introspection
    AS-->>API: active=true
    API-->>X: Protected resource response
~~~

The diagram illustrates credential replay; the attacker does not need to decode the opaque token. Consequences depend on token lifetime, audience, scopes, sender constraints, network controls, and AS revocation.

### 17.4. Impact analysis

- Confidentiality: reading authorized data.
- Integrity: creating/updating/deleting resources if scope permits.
- Availability: calling APIs causing load or exhausting quotas.
- Privacy: linking subject/session/resource access across logs.
- Lateral movement: tokens with multiple audiences/scopes can expand impact scope.
- Persistence: refresh tokens or long-lived tickets can extend access.
- Compliance: credential exposure in logs/archives can trigger incident response obligations.

### 17.5. Risk factors that increase blast radius

- Long access-token lifetime.
- Broad scopes or multiple audiences.
- Non-sender-constrained tokens.
- Shared logs accessible by many people.
- Long retention/backup replication.
- Lack of revoke/incident runbooks.
- AS/RS caches retaining active state for long periods.
- Lack of rate limiting/anomaly detection.
- Lack of tenant/resource isolation.

### 17.6. Controls in order of priority

1. **Eliminate:** never create URLs containing access tokens.
2. **Prevent:** accept only Authorization headers, typed API clients, static/contract tests.
3. **Contain:** TLS, least privilege, short lifetime, narrow audience/scope, sender constraints when appropriate.
4. **Limit propagation:** `no-referrer`, `no-store`, no redirects, no query logs, source redaction.
5. **Detect:** synthetic marker scans, SIEM detections, unusual token replay signals.
6. **Respond:** revoke, rotate, purge copies per policy, verify last RS rejection.
7. **Learn:** CI rules, SDK fixes, owners, and exception sunsets.

## 18. Case study A: token leak via access logs despite HTTPS

### 18.1. Context

A legacy dashboard called the download API using a URL:

~~~text
https://files.example.test/export?access_token=OPAQUE_TOKEN
~~~

The Client called HTTPS; the team thought TLS protected the token. Nginx access logs by default recorded the request line, and the CDN also enabled full URI logging. Logs were exported to a central SIEM and retained for 90 days.

### 18.2. Incident

- A support engineer investigated a download error and opened the full URL in the log.
- The URL was pasted into a ticket to ask another team.
- The token remained active for 8 minutes.
- Another service sharing the same audience was called with that token.
- AS introspection returned `active:true` because the token was not revoked and caller/resource policies permitted it.

### 18.3. Root cause

TLS only protects transport. The token was copied into proxy/CDN logs; log access permissions were broader than API access permissions. Redaction in the application had no effect because the edge had already recorded the request URI.

### 18.4. Remediation

1. Stop Client query transport.
2. Revoke impacted tokens/grants and measure propagation across all RSs.
3. Lock down log access and preserve evidence per incident policy.
4. Redact/purge logs, SIEM indexes, ticket attachments, and backups per retention.
5. Change Nginx/CDN log formats to retain only route/path, without query values.
6. Test that synthetic markers do not appear in any sink.
7. Migrate Client to the Authorization header.
8. Add code review/CI rules blocking query transport.

### 18.5. Lesson

**HTTPS does not prevent URLs from being logged after TLS termination.** Credential transport must be secure right from the Client; edge logging requires defense-in-depth.

## 19. Case study B: Referrer sends token to analytics domain

### 19.1. Context

A web page opened:

~~~text
https://app.example.test/report?token=OPAQUE_TOKEN
~~~

The page loaded analytics scripts and images from third-party domains. Referrer Policy was not explicitly configured; the analytics endpoint received the source URL.

### 19.2. Consequences

- The token appeared in browser history.
- The browser sent `Referer` containing the URL according to policy/browser behavior.
- Analytics logs recorded the URL and query.
- Data was exported to a vendor workspace with long retention.
- The team initially searched only application logs and missed the exposure.

### 19.3. Fix

- Remove the access token from the URL.
- Use the Authorization header or BFF session.
- Set Referrer Policy `no-referrer` as defense-in-depth.
- Do not load third-party scripts on auth callbacks/sensitive pages before cleaning the URL.
- Clean OAuth callback queries after consuming `code`/`state`.
- Redact page URLs/queries in analytics SDKs and collectors.
- Revoke exposed tokens, check replay, and inspect data copies.

### 19.4. Lesson

Referrer Policy reduces some leak paths, but **does not replace keeping credentials out of URLs**.

## 20. Case study C: WebSocket query workaround creates token replay

### 20.1. Context

A browser app used the WebSocket API, which could not set the Authorization header. The developer appended the access token to the query string for the gateway to receive before upgrade. Gateway access logs recorded the full URL.

### 20.2. Incident

- The token was persisted in browser history/tab restore.
- Gateway logs were broadly shared during an incident.
- Log readers could replay the token to the REST API with the same audience because the token was not restricted solely to WebSocket.
- The team thought the token was "only for WebSocket" when its actual scope/audience was broader.

### 20.3. Fix

- Use a same-origin BFF session cookie if appropriate.
- Or generate a dedicated, single-use, short-TTL, audience/path-bound one-time ticket.
- Only authorize the WebSocket handshake after a valid ticket/session.
- Do not allow the ticket to access REST APIs.
- Redact URLs at gateway/CDN/APM.
- Check Origin/CSRF/session binding per the browser threat model.
- Test replay, duplicate consume, race, expiry, and log redaction.

### 20.4. Lesson

Browser API limitations do not justify putting long-lived access tokens into queries. If a ticket URL must be used, restrict its permissions and lifecycle so it does not become a second access token.

## 21. Runbook: when an access token is discovered in a URL

### 21.1. Quick triage

| Symptom | Possibility | Check |
|---|---|---|
| URL query has `access_token` | Client query transport or legacy SDK. | Client code/config and synthetic request sample. |
| URL has `token`/`auth` alias | Token parameter was renamed. | Contract, source/sink scan, API route. |
| Token seen only in CDN logs | Edge log captures full URI. | CDN/WAF fields, retention/exports. |
| Token appears in Referer | Third-party resources/navigation. | Referrer Policy, page scripts, outgoing requests. |
| Token appears in APM spans | Full URL/query capture. | SDK instrumentation, collector processors. |
| Token in WebSocket URL | Browser header limitation workaround. | BFF/session/one-time ticket design. |
| Token in EventSource URL | Native EventSource lacks custom header support. | Fetch streaming/BFF/ticket. |
| API returns 401 despite valid query token | RS only accepts Authorization header or query parsing disabled. | Bearer resolver/contract. |
| API returns 200 on query token | Legacy query transport is enabled. | Disable policy, test all validators. |
| Token appears after redirect | Location/query forwarding. | Redirect chain/open redirect. |
| Token appears in support ticket | URL pasted/screenshotted. | Incident scope, access controls, revoke. |
| CORS blocked but query token still logged | CORS does not prevent requests/leakage. | Edge logs and browser network flow. |

### 21.2. 16-step handling procedure

1. **Stop source:** fix Client/API/redirect so tokens are no longer added to queries.
2. **Classify credential:** access token, refresh token, authorization code, session cookie, or one-time ticket.
3. **Determine exposure window:** creation time, TTL, appearance time, and where it was stored.
4. **Identify issuer/audience:** AS, Resource Servers, scopes, tenant, and grant context.
5. **Revoke impacted tokens:** token/grant/family per policy; if a refresh token leaked, handle separately.
6. **Check sender constraints:** does DPoP/mTLS binding reduce replayability? Do not assume.
7. **Verify rejection:** test all RSs/regions and cache paths; measure last relevant RS rejection.
8. **Contain logs:** lock read/export access to logs, traces, and dashboards containing sensitive URLs.
9. **Find copies:** CDN/WAF/LB/ingress/mesh/app/APM/SIEM/analytics/queues/tickets/backups.
10. **Redact/purge:** per retention/legal hold, explicitly documenting where purge cannot yet complete.
11. **Check replay:** audit requests/actions via safe correlation IDs; do not re-record the token.
12. **Rotate related credentials:** RS introspection caller secret/cert, refresh family, or signing/HMAC keys if evidenced.
13. **Deploy fix:** reviewed Authorization header/BFF/session/ticket pattern.
14. **Run leakage tests:** synthetic marker does not appear in forbidden sinks.
15. **Restore Client:** issue new credentials/sessions and avoid refresh/login storms.
16. **Post-incident:** root cause, affected users/resources, control gaps, owners, deadline, and verification.

### 21.3. When query tokens are still accepted by the API

- Check `BearerTokenResolver` and custom authentication filters.
- Check gateway rewrites turning query tokens into headers.
- Check legacy SDKs/routes still having query support.
- Identify actual consumers before disabling to avoid uncontrolled outages.
- Establish a migration deadline/owner.
- Disable query acceptance at the earliest trusted edge when ready.
- Keep the Authorization header path and regression tests.
- Do not enable multiple fallback transports simultaneously.

### 21.4. When tokens appear in Referer/analytics

- Stop third-party capture on auth/sensitive pages.
- Move tokens out of URLs.
- Set an appropriate Referrer Policy, but treat it as defense-in-depth.
- Redact page URLs/queries at the analytics SDK/collector.
- Revoke exposed credentials.
- Check vendor exports/retention/backups and read permissions.
- Do not just delete the event from a dashboard and conclude it is resolved.

### 21.5. When tokens appear in proxy/APM logs

- Identify TLS termination and every hop that saw the URI.
- Search for synthetic/known correlations in allowed log indexes; do not copy raw tokens out.
- Lock down raw log access.
- Disable query capture at the source/edge.
- Redact collectors and downstream sinks.
- Purge per data retention/security policy.
- Check logs after deployment using a synthetic marker.
- If logs were exported, handle vendor/backup copies per incident plan.

### 21.6. When legacy WebSocket/SSE forces URL usage

- Stop using raw access/refresh tokens immediately.
- Choose BFF/session cookies or fetch streaming with Authorization header if possible.
- If a ticket is needed, enforce single-use, short TTL, audience/path/method, and minimal scope.
- Consume atomically before subscribe/data access.
- Redact queries at the edge; `no-referrer`/`no-store`.
- Check Origin/CSRF/session binding.
- Test replay, concurrent consume, expiry, reconnect, and logs.
- Assign an exception owner/sunset date; review periodically.

### 21.7. When a query token enters a support ticket

- Do not quote/copy the token into other tickets or chats.
- Restrict ticket visibility and exports.
- Revoke token/grant per exposure assessment.
- Redact attachments/comments per support platform policy.
- Check email notifications and integrations that received the content.
- Identify ticket system backups/retention.
- Record a safe incident ID instead of the credential.

## 22. Query-token prevention checklist

### 22.1. Client and API contract

- [ ] OAuth Client treats access tokens as opaque Bearer credentials.
- [ ] Tokens are sent only via Authorization header over HTTPS for standard HTTP APIs.
- [ ] Do not append tokens to URI/query/path/fragment/redirect URLs.
- [ ] Do not put tokens into analytics, browser bookmarks, QR codes, emails, chat, or tickets.
- [ ] Client wrapper accepts typed tokens and sets headers, without exposing token-to-URI helpers.
- [ ] Redirect policy does not forward Authorization to untrusted origins.
- [ ] Access token expiry is read from trusted response metadata, not by decoding JWT access tokens.
- [ ] Refresh tokens do not appear in URLs or logs.
- [ ] Authorization code callbacks are handled with PKCE/state and clean URLs.
- [ ] OIDC ID tokens are not used instead of access tokens.

### 22.2. Browser/SSE/WebSocket

- [ ] EventSource does not use `access_token` queries; use fetch streaming/BFF/ticket design.
- [ ] Browser WebSockets do not append long-lived access tokens to queries.
- [ ] BFF session cookies have `Secure`/`HttpOnly`/`SameSite` and CSRF/origin controls.
- [ ] One-time tickets (if any) are single-use/atomic, short-TTL, and audience/path-bound.
- [ ] Tickets cannot be used as access tokens for REST APIs.
- [ ] Referrer Policy is appropriate, especially on auth callback/sensitive pages.
- [ ] Auth callbacks do not load third-party scripts before consuming/cleaning the code.
- [ ] Service workers do not cache credential-bearing URLs.
- [ ] CORS is not treated as token leakage protection.
- [ ] Browser history/tab restore/extension threats are evaluated.

### 22.3. Server, gateway, and proxy

- [ ] RS only accepts token transports permitted by policy.
- [ ] URI query parameter support is disabled except for time-bound exceptions.
- [ ] Duplicate/multiple token transports are rejected.
- [ ] Gateway does not rewrite query tokens into headers as a security solution.
- [ ] CDN/WAF/LB/ingress logs do not capture query credentials.
- [ ] Nginx/Apache/Envoy logs use route/path-only per tested config.
- [ ] Error pages/redirect `Location` do not echo full sensitive URLs.
- [ ] Shared caches do not use URL-only keys for identity-dependent responses.
- [ ] HTTPS/TLS and hostname verification are enabled.
- [ ] Open redirects cannot forward token-bearing URLs to external hosts.

### 22.4. Observability, incident, and governance

- [ ] Application logs do not record raw URIs, Authorization/Cookies, or exceptions with tokens.
- [ ] APM/OTel do not capture URL queries/full URLs containing credentials.
- [ ] Redaction occurs before collector export with defense-in-depth.
- [ ] SIEM/analytics/ticket/webhook exports are checked.
- [ ] Synthetic marker tests cover all sinks.
- [ ] Access logs have appropriate retention/RBAC/audits.
- [ ] Incident runbook includes revoke/rotate/purge/replay verification.
- [ ] Revoke commits are verified through the last relevant RS rejection.
- [ ] Legacy exceptions have owner, scope, expiry, review, and sunset.
- [ ] CI/static checks find query token sources/sinks and test clean URIs.

## 23. Query-token leakage test matrix

**Convention:** All tests use synthetic markers, test environments, and dummy credentials. The default expected behavior is that query Bearer tokens are rejected/unsupported; exceptions are tested only on reviewed routes with a sunset date. Do not record raw markers in report artifacts.

### 23.1. Detection and HTTP transport

| ID | Scenario | Expected outcome |
|---|---|---|
| **QT001** | `?access_token=...` on protected API. | Reject; do not introspect query value. |
| **QT002** | `?token=...` alias. | Do not use as Bearer credential. |
| **QT003** | `?bearer=...` alias. | Reject/ignore per API contract. |
| **QT004** | `?auth=...` alias. | Do not treat as OAuth token. |
| **QT005** | `?accessToken=...` camelCase. | Do not parse as credential. |
| **QT006** | Token in path segment. | Do not resolve from path. |
| **QT007** | Token in URI fragment. | Do not use fragment as auth transport. |
| **QT008** | Token in Authorization header. | Processed per Bearer contract. |
| **QT009** | Token in both header and query. | Reject ambiguous/multiple transport. |
| **QT010** | Malformed header, valid query token. | Do not fall back to query. |
| **QT011** | Header absent, valid query token. | Reject; no principal. |
| **QT012** | URL-encoded query token. | Do not decode and accept. |
| **QT013** | Base64-encoded token in query. | Do not decode to authenticate. |
| **QT014** | Hex/ROT13 token in query. | Do not transform and accept. |
| **QT015** | Duplicate query parameters. | Reject ambiguity; no first/last wins. |
| **QT016** | Token param with differing casing. | Alias policy tested; no case bypass. |
| **QT017** | Empty query param. | Do not create empty principal/introspection call. |
| **QT018** | Oversized query param. | Bounded reject; no excessive memory/logging. |
| **QT019** | Query token sent over HTTP without TLS. | Do not send/do not accept Bearer credential. |
| **QT020** | Valid opaque token in header. | API path succeeds if policy permits. |

### 23.2. Browser, redirect, and Referer

| ID | Scenario | Expected outcome |
|---|---|---|
| **QT021** | Browser opens URL with access token query. | No feature/client generates this URL. |
| **QT022** | Tab restore after crash. | No access token in persisted URL. |
| **QT023** | Bookmark/share URL. | Link contains no credential. |
| **QT024** | Third-party image loaded from auth page. | Referer contains no credentials; token not in URL. |
| **QT025** | Analytics script captures page URL. | Sensitive query stripped at source. |
| **QT026** | External link navigation. | No-referrer policy and clean URL. |
| **QT027** | Missing Referrer Policy. | CI/config test detects on sensitive pages. |
| **QT028** | OAuth callback has authorization code. | One-time/PKCE/state code; no access token. |
| **QT029** | SPA calls `history.replaceState` after callback. | Clean URL; test does not treat this as purging logs. |
| **QT030** | OIDC ID token appended to query. | Reject design; no token in URL. |
| **QT031** | Refresh token in query. | Security test FAILs; revoke/contain. |
| **QT032** | Open redirect preserves query. | Reject unsafe redirect; no token forwarding. |
| **QT033** | 302 Location echoes query. | No credential in Location. |
| **QT034** | Browser extension has URL access. | Threat model and permissions review. |
| **QT035** | Service worker caches URL containing token. | No credential-bearing URL/cache key. |
| **QT036** | Incognito mode used as mitigation. | Review FAILs if treated as a security control. |
| **QT037** | URL appears in screenshot. | No token in URL; incident path if leaked. |
| **QT038** | URL pasted into ticket/chat. | Secret scanner/redaction and revoke workflow. |
| **QT039** | Browser network telemetry captures full URL. | Sensitive URL does not exist; instrumentation redacted. |
| **QT040** | CORS blocks response after query token sent. | Test proves CORS is not considered protection. |

### 23.3. Proxy, gateway, logs, and APM

| ID | Scenario | Expected outcome |
|---|---|---|
| **QT041** | Nginx log uses `$request_uri`. | Config review FAILs if query credential is logged. |
| **QT042** | Nginx log uses `$request`. | Does not capture request line containing query token. |
| **QT043** | Nginx path-only `$uri` format. | Synthetic marker absent from logs. |
| **QT044** | Apache request-line log. | Query credential redacted/omitted. |
| **QT045** | CDN full URI logging. | Redact/omit query secrets at the edge. |
| **QT046** | WAF security event sample. | No raw token in event payload. |
| **QT047** | Load balancer access log. | No query credential. |
| **QT048** | Ingress upstream request log. | No token query/header capture. |
| **QT049** | Service mesh HTTP target span. | URL query sanitized/omitted. |
| **QT050** | Application logs request URI. | Route template only, no query values. |
| **QT051** | Exception message includes full URL. | Sanitized before log/export. |
| **QT052** | APM `url.full` attribute. | No credential-bearing URL. |
| **QT053** | OTel `url.query` attribute. | No credential values. |
| **QT054** | Trace baggage includes token. | Reject instrumentation/design. |
| **QT055** | Collector processor redacts after SDK capture. | Test upstream queue/buffer; source redaction required. |
| **QT056** | SIEM parsed field stores query token. | No marker in indexed fields. |
| **QT057** | Alert webhook contains full URL. | Redacted alert payload. |
| **QT058** | CI build logs show cURL command. | No real token/secret in command output. |
| **QT059** | Debug wiretap logs Authorization header. | Disabled/redacted in production. |
| **QT060** | Log archive backup contains old token. | Retention/ACL/purge incident process. |

### 23.4. API clients and browser-specific transports

| ID | Scenario | Expected outcome |
|---|---|---|
| **QT061** | Java RestClient request. | Bearer header only; clean URI. |
| **QT062** | Java WebClient request. | Bearer header only; clean URI. |
| **QT063** | Browser fetch. | Authorization header; no query token. |
| **QT064** | cURL API request. | Header transport; no verbose credential logging. |
| **QT065** | Client auto-follows cross-origin redirect. | No Authorization forwarding to untrusted origin. |
| **QT066** | EventSource native URL. | No access token query; use alternative. |
| **QT067** | Fetch streaming SSE. | Header auth and correct stream parsing. |
| **QT068** | WebSocket browser query token. | Reject anti-pattern. |
| **QT069** | WebSocket BFF session cookie. | Secure/HttpOnly/SameSite/CSRF/Origin controls pass. |
| **QT070** | WebSocket first-message auth. | No subscribe/action before auth; payload redacted. |
| **QT071** | One-time stream ticket. | Single-use atomic consume. |
| **QT072** | Ticket replay. | Second consume denied. |
| **QT073** | Ticket expiry. | Expired ticket rejected. |
| **QT074** | Ticket used on wrong path/audience. | Reject. |
| **QT075** | Ticket used for REST API. | Reject; no cross-resource use. |
| **QT076** | Ticket duplicated concurrently. | At most one consume succeeds. |
| **QT077** | Ticket URL logged at CDN. | Synthetic marker absent. |
| **QT078** | Pre-signed URL leaked. | Scope/object/method/expiry limits; revoke/expire path. |
| **QT079** | GraphQL GET query includes access token. | Reject; token only in header. |
| **QT080** | Queue job payload contains callback access token. | Contract test FAILs; use worker identity/reference. |

### 23.5. Resource Server policy, incident, and CI

| ID | Scenario | Expected outcome |
|---|---|---|
| **QT081** | Spring resolver query support explicit false. | Query token rejected. |
| **QT082** | Form-body token transport enabled unexpectedly. | Config test detects drift. |
| **QT083** | Custom resolver accepts header/query/cookie simultaneously. | Security test FAILs. |
| **QT084** | Gateway rewrites query token into header. | Architecture review FAILs; client must send header. |
| **QT085** | Query token is accepted by legacy route. | Exception owner/expiry and edge redaction required. |
| **QT086** | Exception sunset date passes. | Route rejects query credential. |
| **QT087** | Token query appears in browser history. | Incident exposure workflow starts. |
| **QT088** | Token query appears in APM. | Incident/revoke/redaction process. |
| **QT089** | Token query appears in shared logs. | Lock down access and identify copies. |
| **QT090** | Token query copied to support ticket. | Revoke and sanitize ticket/export. |
| **QT091** | AS revoke committed. | Verify every relevant RS rejects token. |
| **QT092** | RS positive cache still active after revoke. | Measure last rejection; invalidate within SLO. |
| **QT093** | Token sender-constrained with DPoP/mTLS. | Proof validation still required; query remains disallowed. |
| **QT094** | Static scanner finds query builder. | CI flags source-to-sink path. |
| **QT095** | Scanner only searches `access_token` literal. | Test alias bypass; broaden rules. |
| **QT096** | Typed AccessToken passed to URI builder. | Compile/lint/design rule prevents misuse. |
| **QT097** | Synthetic marker sent through all sinks. | No forbidden sink contains marker. |
| **QT098** | Production bearer used for redaction test. | Test process FAILs; use synthetic credential. |
| **QT099** | No samples in leakage dashboard. | No-data/telemetry alert, not zero-leak proof. |
| **QT100** | Query-token legacy exception remains without owner. | Migration governance FAILs; assign owner/sunset. |

### 23.6. Acceptance criteria

- Query tokens are detected/rejected per policy on protected routes.
- Authorization header path works normally.
- No tokens in browser history/referrer/redirects/logs/APM/analytics/queues/tickets.
- EventSource/WebSocket have security-reviewed solutions.
- Synthetic marker tests cover all logging/telemetry sinks.
- Incident response proves revoke propagation and purge/access restrictions.
- Legacy exceptions have owners, expiry, risk acceptance, and sunset plans.
- No raw Bearer tokens or refresh tokens in test artifacts.

## 24. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "Opaque tokens cannot be read so URLs are safe." | Opaque tokens are still replayable Bearer credentials. |
| "HTTPS encrypts the URL so nobody sees the token." | TLS does not prevent browser/proxy/server logs from recording URLs after termination. |
| "Only application logs need redaction." | CDN/WAF/LB/ingress/mesh/APM/SIEM can log before the application. |
| "Renaming `access_token` to `token` is enough." | All aliases can still expose credentials. |
| "Base64/URL encoding makes query tokens safe." | Encoding is not encryption or proof-of-possession. |
| "Referrer Policy fixes query tokens." | It only reduces some Referer paths; history/logs still persist. |
| "`Cache-Control: no-store` removes URLs from logs." | `no-store` controls response caching, not removing request URLs. |
| "CORS prevents tokens from being sent." | CORS primarily controls browser response access; it is not credential transport security. |
| "Fragments are better than queries for access tokens." | Fragments can still leak client-side; they do not replace headers. |
| "Authorization code in query means access tokens are allowed too." | Code is a different, one-time/PKCE-bound credential; access tokens do not go in queries. |
| "Refresh tokens can go in URLs because users do not see them." | Refresh tokens usually have greater permissions/lifetimes, making exposure riskier. |
| "EventSource lacks headers so query tokens are required." | Use fetch streaming, BFF sessions, or reviewed short-lived tickets. |
| "WebSocket URL ticket can be a real access token." | Use a one-time, narrow ticket if mandatory; not a long-lived API token. |
| "Signed URLs are not credentials." | Signed URLs are usually bearer capabilities; anyone with the URL can use them. |
| "Gateway rewriting query into header is safe." | The URL has already passed through browser/history/edge logs before rewrite. |
| "Once a log dashboard masks it, the raw token is gone." | Queues, archives, exports, and backups may still hold the raw value. |
| "Clearing the URL from browser history is enough." | Does not erase proxy/server/analytics logs or copies. |
| "Token revoked at AS means every RS has denied it." | Must verify caches/replicas/invalidation and last RS rejection. |
| "Query tokens are only dangerous for JWTs." | Opaque Bearer tokens are also replayable. |
| "A token only for WebSocket cannot call REST." | Audience/scope may be broader than assumed; enforce binding. |
| "Cookies are automatically safer than queries." | Cookies need `Secure`/`HttpOnly`/`SameSite`/CSRF/session controls. |
| "`no-referrer` and `no-store` are enough." | Defense-in-depth; eliminate tokens from URLs first. |
| "Only block literal `access_token`." | Aliases, encoding, dynamic builders, and parameter pollution need testing. |
| "Full URLs must be logged for debugging." | Log route templates, status, bounded reasons, and safe correlation IDs. |
| "Production tokens can be sent to support." | Use restricted tooling/test credentials; do not paste Bearers into tickets. |
| "If no replay is observed, revocation is unnecessary." | Credential exposure requires risk-based containment; do not wait for attacker proof. |
| "One-time tickets cannot leak." | Tickets in URLs can still be logged; TTL/single-use only reduces blast radius. |
| "IP binding replaces sender constraints." | IPs change/NAT and do not stop replay within the same network. |
| "Opaque token hashes can be correlation IDs." | Stable fingerprints carry privacy/linkability/cardinality risks. |
| "SSE/WebSocket exceptions can stay forever." | Exceptions need owners, expiry, review, and sunsetting. |

## 25. Self-check questions and exercises

### 25.1. Conceptual questions

1. Which part of a URL is the query string and why does it frequently appear in logs?
2. How do opaque access tokens differ from JWTs in claim readability, yet match in Bearer replay risk?
3. Which transport does RFC 6750 Section 2.1 describe?
4. What does RFC 6750 Section 2.3 describe about the URI query parameter method and why is it discouraged?
5. Why does HTTPS not stop URLs containing tokens from appearing in proxy access logs?
6. Distinguish Authorization header, form body, and URI query transport.
7. Why should the same token not be sent over multiple transports in a single request?
8. Where in a browser can URLs be stored?
9. How does Referer leakage work?
10. Why is CORS not a protective control for query tokens?
11. What does `Cache-Control: no-store` solve and what does it not solve?
12. Which risk does Referrer Policy `no-referrer` reduce and which risks remain?
13. How does an authorization code query callback differ from an access-token query?
14. Why must ID tokens and refresh tokens not be placed in URLs?
15. How can a signed/pre-signed URL act as a bearer capability?

### 25.2. Questions about browsers and special transports

16. Since native `EventSource` does not allow custom Authorization headers, what options exist?
17. How does fetch streaming differ from `EventSource` in ability to send headers?
18. What limitation does the browser WebSocket API have regarding custom headers?
19. Why should long-lived access tokens not be appended to WebSocket URLs?
20. What security attributes does a BFF session cookie need?
21. Does an `HttpOnly` cookie stop XSS from performing actions under the session?
22. When can a one-time handshake ticket be considered?
23. How must a ticket bind to audience/path/method?
24. Why does a single-use ticket need atomic consumption?
25. If a ticket was logged, how does a short TTL reduce blast radius without erasing the leak?
26. Why is IP binding not a standalone control?
27. How can a service worker expose a token URL?
28. What extra exposure paths do browser extensions and tab sync create?
29. How can 301/302/307/308 redirects affect the Authorization header?
30. Why must Authorization never be forwarded to an untrusted redirect origin?

### 25.3. Questions about proxies and observability

31. List common proxy/logging hops between Client and RS.
32. In Nginx, why must `$request`, `$request_uri`, and `$uri` be distinguished?
33. Why is redacting only at the application too late?
34. Which OTel attributes can contain URL/query data?
35. Why does collector UI masking not guarantee raw data was deleted?
36. Where should a safe correlation ID be generated from?
37. Why not use an HMAC token fingerprint as a metric label?
38. What does a synthetic marker test help prove?
39. Which sinks must be checked when testing redaction?
40. Why not use production bearer tokens to test log redaction?
41. How do you preserve debug usefulness without logging raw URLs?
42. Why do access logs, APM traces, SIEM, and backups have different retention/access?
43. In what ways can cache keys contain query tokens?
44. How can a shared cache cause cross-user data disclosure when auth context is ignored?
45. Why does `no-store` not replace cache-key/Authorization-aware policies?

### 25.4. Questions about Resource Servers and incidents

46. How should Spring Security `BearerTokenResolver` be configured not to accept URI query tokens?
47. Why is a custom resolver that reads header/query/cookie/body simultaneously dangerous?
48. If the header is malformed while a query token is valid, what should the RS do?
49. How does AS returning `active:false` differ from a timeout/503?
50. Why does fail closed not mean turning every error into `invalid_token`?
51. When a token is discovered in a URL, what is the first containment step?
52. Why must AS revoke commit through the last relevant RS rejection be measured?
53. In which copies can a token leaked in logs persist after deleting the original file?
54. When should a refresh token family or introspection caller credentials be rotated?
55. Why not paste tokens into tickets to ask if they are still active?

### 25.5. Exercise A — Finding leak paths

A request traverses Browser -> CDN -> WAF -> Nginx -> Gateway -> RS -> APM. The URL has a query access token, and each layer has access logs and APM spans. Draw the data flow, identify all sinks that may store the token, propose redaction at source/edge/collector, and create a synthetic marker test proving no marker exists in forbidden sinks.

### 25.6. Exercise B — Fixing the Client

Refactor this anti-pattern:

~~~javascript
const url = new URL("/api/orders", location.origin);
url.searchParams.set("access_token", token);
url.searchParams.set("status", "open");
const response = await fetch(url);
~~~

Requirements: Authorization header, URL contains only business queries, appropriate cache policy, no token logging, clean URI test, and distinct handling for 401/403.

### 25.7. Exercise C — EventSource/WebSocket

A browser app needs realtime events. `EventSource`/WebSocket do not support custom Authorization headers in the API being used. Compare fetch streaming, BFF session cookie, and one-time ticket; evaluate CSRF/Origin, single-use, TTL, audience/path binding, logs/referrer, and reconnect semantics. Choose the option suited to the threat model.

### 25.8. Exercise D — Incident response

A synthetic opaque token appeared in CDN logs and a support ticket, with 6 minutes remaining lifetime, audience `orders-api`, scope `orders:read`. Build a containment timeline: stop source, revoke, verify all RSs, lock down logs, locate exports/backups, purge per retention, check replay, reissue credentials, and regression tests.

### 25.9. Exercise E — Testing edge redaction

Send marker `SYNTHETIC_SECRET_DO_NOT_LOG_123` via query on a test stack. Check CDN, WAF, Nginx, gateway, application, APM, collector, SIEM, and alert webhook. Produce a report stating only pass/fail and component owner, without containing the raw marker. If a sink receives the marker, identify the capture source and remediation.

**Takeaway:** **Sending tokens in query strings is an anti-pattern because URLs can be stored, shared, forwarded, and logged across many layers.** Opaque tokens are still Bearer credentials; decoding is unnecessary to replay them. For standard HTTP APIs, use **Authorization: Bearer** over TLS, reserve URLs for resource/business parameters, and redact at every telemetry boundary. SSE/WebSocket require BFF/session or dedicated, short-lived, single-use, threat-reviewed tickets only when strictly necessary. If a token leaked, revoke/rotate per affected credential, verify every Resource Server rejects it, and address copies in logs/archives/backups. `no-referrer`/`no-store`/CORS do not replace removing tokens from URLs.

## References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6819 — OAuth 2.0 Threat Model and Security Considerations](https://www.rfc-editor.org/rfc/rfc6819)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [W3C — Referrer Policy](https://www.w3.org/TR/referrer-policy/)
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referrer-Policy)
- [MDN — Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Cache-Control)
- [MDN — EventSource](https://developer.mozilla.org/en-US/docs/Web/API/EventSource)
- [MDN — WebSocket](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket)
- [OWASP — Information Exposure Through Query Strings in URL](https://owasp.org/www-community/vulnerabilities/Information_exposure_through_query_strings_in_url)
- [OWASP Cheat Sheet Series — Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP Cheat Sheet Series — REST Security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
- [Spring Security Reference — Bearer Token Resolution](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html)
- [Spring Security Reference — Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/)
