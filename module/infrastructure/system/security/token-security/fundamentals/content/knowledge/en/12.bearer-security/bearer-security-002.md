# Never put bearer tokens in URLs

## 1. Why is this an important security rule?

In the **Bearer security** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, a key practical principle is: **never place bearer access tokens in URLs** — including the query string, path, userinfo, and even fragments that the browser can handle. Instead, when calling an API that uses OAuth 2.0 bearer access tokens, the client normally sends the token in the HTTP **`Authorization: Bearer ...`** header over an HTTPS connection.

Consider two calls to the Orders API.

**Insecure — token in the query string:**

~~~http
GET /api/orders/order-721?access_token=<SECRET_ACCESS_TOKEN> HTTP/1.1
Host: orders.example.com
~~~

**Recommended direction — token in the Authorization header:**

~~~http
GET /api/orders/order-721 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <ACCESS_TOKEN>
~~~

In both requests, the token may be a JWT or an opaque token, unexpired, and issued with the proper scope. **The crucial difference lies in the exposure surface:** URLs frequently enter browser history, access logs, proxies, monitoring systems, link-sharing tools, or other records. Anyone who sees a URL containing a bearer token can use that exact credential if no sender-binding controls are in place.

A **bearer token** has a fundamental property: whichever party **possesses** the token value can present it to exercise the granted permissions, as long as the token remains valid and is accepted by the resource server. Unlike a raw password, an access token may be short-lived and restricted by audience/scope; however, **an exposed token is still an actionable access credential** within its scope.

### Lesson objectives

After completing this lesson, you will be able to:

1. Explain why placing bearer tokens in URLs creates additional leakage paths, even when HTTPS is enabled.
2. Distinguish risks across **query**, **path**, **fragment**, redirects, and file download links.
3. Use the Authorization header properly per OAuth 2.0 and configure resource servers to reject bearer tokens from URLs.
4. Design browser apps, BFFs, APIs, downloads, and real-time connections without putting access tokens in links.
5. Understand controlled exceptions such as pre-signed URLs as **sensitive capabilities**, not an excuse to put multi-purpose access tokens in query parameters.
6. Build checklists for testing, safe logging, token exposure response, and reducing replayability.

## 2. What is a bearer token, and why does transport placement matter?

OAuth 2.0 defines an access token as a credential for a client to access a resource server. In the **bearer token** model (RFC 6750), proving the right to use the token **does not require** the sender to prove possession of a separate cryptographic key bound to the token on every request.

Example payload of a JWT access token:

~~~json
{
  "iss": "https://login.example.com",
  "sub": "alice-123",
  "aud": "https://orders.example.com",
  "client_id": "shop-web",
  "scope": "orders:read",
  "iat": 1893492000,
  "exp": 1893492900,
  "jti": "token-example-018"
}
~~~

This is an **illustrative payload**, not a complete signed JWT and not a real token. Claims must still be fully verified by the resource server. If Alice has permission to read `order-721` and the token leaks, another party can attempt to call the API while the token remains valid.

### 2.1. Three axes to distinguish

| Axis | Example | Meaning |
|---|---|---|
| **Token purpose** | Access, ID, refresh token | Credential used to call APIs, verify login outcome at the client, or refresh access |
| **Representation** | JWT, opaque token | Resource server verifies a signed JWT or looks up opaque token state per contract |
| **Usage mechanism** | Bearer, sender-constrained | Only holding the token is required, or proof of possession of an associated key/certificate is also required |

An access token can be a **JWT bearer token** or an **opaque bearer token**. A signed JWT **does not mean** the token is bound to its holder. The signature proves integrity/issuer once verified; it does not prevent another party from reusing a stolen bearer token.

An **ID token** in OIDC is intended for the client to verify login information and typically has the client as its audience; never use it as an access token for the Orders API. A **refresh token** is used at the token endpoint to obtain new tokens, never sent to a resource server. Putting a refresh token in a URL worsens credential exposure because it can allow extending access per Authorization Server policy.

### 2.2. Token scope limits impact, it does not make token leakage safe

Even if a token has:

- `exp` with only 5 minutes left;
- `aud` restricted to the Orders API;
- `scope` restricted to `orders:read`;
- `sub` of an authenticated user;

leaking the token can still allow access to orders within that principal's permissions until the token expires or is rejected. No lifetime turns a bearer credential in a URL into non-sensitive data.

## 3. Ways of putting tokens in URLs to avoid

### 3.1. Query string

~~~text
https://orders.example.com/api/orders/721?access_token=eyJ...
https://files.example.com/download?token=eyJ...
https://api.example.com/data?bearer=<TOKEN>
~~~

The query string is the part after `?`. Regardless of whether you name the parameter `access_token`, `auth`, `jwt`, `key`, or `session`, **if the value is a bearer credential, the risk does not change**.

RFC 6750 describes passing bearer tokens via a **URI query parameter** for legacy compatibility, but the specification itself states this method is **not recommended** due to security weaknesses. Modern OAuth security guidance (RFC 9700) requires clients not to pass access tokens in URI query parameters. In new API designs, **do not support this method**.

### 3.2. Path segment

~~~text
https://orders.example.com/api/token/<ACCESS_TOKEN>/orders
https://files.example.com/private/<ACCESS_TOKEN>/report.pdf
~~~

Moving from query to path **does not solve** the problem. Paths can still appear in access logs, routers, browser history, proxy logs, telemetry, screenshots, or shared links.

### 3.3. URL userinfo

~~~text
https://<USERNAME_OR_TOKEN>@api.example.com/resource
~~~

Do not place tokens in the userinfo section before `@`. This is not a standard way to transmit OAuth bearer access tokens and is easily mishandled or logged unexpectedly. Do not use userinfo URLs as a substitute for the Authorization header.

### 3.4. Fragment after `#`

~~~text
https://app.example.com/callback#access_token=<ACCESS_TOKEN>
~~~

**Important technical difference:** The URL fragment **is not sent by the browser to the server in normal HTTP requests**, nor is it included in the HTTP Referer header per standard definitions. However, the fragment still resides in the **address displayed in the browser**, and can enter history, bookmarks, screenshots, copied URLs, and be read by JavaScript on the page via `location.hash`. Malicious scripts, XSS, or analytics tools collecting URLs can expose it.

Some older OAuth flows returned access tokens in the fragment (implicit flow), but modern applications should use **Authorization Code + PKCE** instead of building new designs on implicit flow. **A fragment is not a safe place to store a bearer token merely because the server does not receive it.**

### 3.5. Tokens in redirect URLs or emailed links

~~~text
Location: https://partner.example.com/callback?access_token=<ACCESS_TOKEN>
<a href="https://api.example.com/export?token=<ACCESS_TOKEN>">Download file</a>
~~~

An access token in `Location`, email, chat messages, or QR codes is still a **token in a URL**. Links may be opened by security scanners, link-preview generators, other browsers, or unintended recipients. Do not use a broad-privilege bearer access token as a "download code" embedded in a link.

## 4. Through which channels can a URL leak a bearer token?

| Leak channel | Mechanism | Why HTTPS is not enough |
|---|---|---|
| **Server access logs** | Many configurations log the request line including path and query | Logs are written after TLS has been decrypted |
| **Reverse proxy, API gateway, CDN, WAF** | Intermediaries see and may log the URI when terminating TLS | These are authorized HTTP-handling systems, not network eavesdroppers |
| **Browser history, bookmarks, sync** | URLs are saved or copied to reopen later | HTTPS does not control browser address storage |
| **Referer/Referrer** | A destination page or same-origin resource may receive the previous URL depending on referrer policy | Referrer policy and the browser decide what URL parts are sent, not TLS |
| **Analytics, session replay, error telemetry** | SDKs collect full URLs, queries, or fragments from the page | Data may be transmitted to monitoring providers |
| **Link sharing and link previews** | Users send URLs to others or preview services fetch them automatically | Recipients obtain the same bearer credential |
| **Screenshots, support tickets, terminal history** | URLs are pasted into collaboration tools or command lines | These systems have their own data retention lifecycles |
| **Caches or test records** | Cache keys, metric labels, HARs/traces containing URLs | Tokens can persist long after the request ends |

### 4.1. Referer does not always contain the full query

Understand this accurately to avoid overgeneralizing: many modern browsers default to a policy close to **`strict-origin-when-cross-origin`**, under which **cross-origin** requests usually send only the **origin** of the previous page rather than the full path/query. However, for **same-origin** requests, more detailed URLs can be sent; applications may also configure a different `Referrer-Policy` or run in older browsers/flows.

Therefore, Referer risk **depends on the browser, origin, redirects, and policy**, rather than every external navigation revealing the entire token. Even when Referer exposure is reduced, **server logs, history, analytics, and link sharing remain**.

### 4.2. What does HTTPS protect, and what does it not protect?

With properly configured TLS, paths/queries are protected from passive network eavesdroppers between the client and the TLS termination point. However:

- Servers and proxies terminating TLS **can read the URL** to process the request.
- Browsers, client apps, monitoring SDKs, and internal logs can **store the URL**.
- Users can **copy or share** the URL.
- URLs can be carried into another request via redirects or preview fetchers.

Consequently, **HTTPS is mandatory, not a justification for accepting access tokens in query parameters**.

### 4.3. Illustrating a leak chain

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant B as Browser
    participant P as Reverse proxy
    participant A as Orders API
    participant L as Logs/monitoring
    participant X as Unauthorized log reader
    U->>B: Open link with access_token in query
    B->>P: HTTPS GET /orders?access_token=<SECRET>
    P->>L: Log request URI containing token
    P->>A: Forward request
    A-->>B: Return result
    X->>L: Read URI from exposed logs
    L-->>X: Token in URL
    X->>A: Call another API using unexpired token
    Note over A: Bearer token may be accepted if not sender-constrained
~~~

**Failure point:** the token was placed into data normally treated as request metadata. There is no need to break a JWT signature or decrypt TLS on the wire; reading a single URL record suffices.

## 5. Transmitting bearer access tokens properly

Per RFC 6750, the standard and preferred method for HTTP APIs is:

~~~http
GET /api/orders/order-721 HTTP/1.1
Host: orders.example.com
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

The client must send requests over **HTTPS**. The resource server should accept bearer tokens only in a clearly configured location, normally the `Authorization` header, and reject ambiguous multi-token presentations.

### 5.1. The Authorization header is not completely immune to leaks

Using the header reduces the risk of tokens accidentally appearing in URLs, browser history, cache keys, and many default access logs. Still, the `Authorization` header **remains a secret**:

- Reverse proxies can be configured to log headers.
- Debug loggers, HTTP tracing, APM, and exception reports may capture request headers.
- Browsers with malicious scripts/XSS can read access tokens if the app places them in JavaScript or accessible storage.
- Any client sending the header to the wrong origin can leak the credential.

Therefore, **redact Authorization across all logging layers**, protect token storage, and send credentials only to APIs matching the intended origin/audience.

### 5.2. Do not put tokens in URLs by renaming the header to a query parameter

All of the following should be rejected:

~~~text
GET /orders?Authorization=Bearer%20<TOKEN>
GET /orders?access_token=<TOKEN>
GET /orders?jwt=<TOKEN>
GET /orders/<TOKEN>
~~~

No parameter name makes a string secret. APIs need an explicit **transport contract**, boundary validation, and must never build a fallback like "if no header is present, read the token from the query."

### 5.3. Error responses and challenges

When a request lacks credentials or presents an invalid token, the resource server may return HTTP 401 with `WWW-Authenticate` using the bearer scheme:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
~~~

If scope or permissions are insufficient, the result is typically HTTP 403, sometimes with `insufficient_scope` per RFC 6750. **Never reflect the token value** in error headers, bodies, or logs. Error code details must follow the API contract and request context.

## 6. Browser apps: do not put tokens in queries to call APIs

The browser is a special environment because:

1. JavaScript is delivered to the user's device and can be inspected and analyzed.
2. XSS can run malicious code under the application's origin.
3. Navigation primitives such as `<a href>`, `<img src>`, `<iframe src>`, and `window.location` operate on URLs.
4. Cookies, browser history, service workers, and monitoring SDKs have different storage/observation behaviors.

### 6.1. SPAs using Authorization Code + PKCE

In an appropriate SPA or mobile app, the client can use **Authorization Code + PKCE** to obtain an access token after authorization. When calling an API via `fetch`, send the token via header:

~~~javascript
// Illustrative example: accessToken must come from a verified flow,
// stored/protected per architecture, never placed in URLs.
async function loadOrder(accessToken, orderId) {
  const response = await fetch(
    "https://orders.example.com/api/orders/" + encodeURIComponent(orderId),
    {
      method: "GET",
      headers: {
        Authorization: "Bearer " + accessToken,
        Accept: "application/json"
      }
    }
  );

  if (!response.ok) {
    throw new Error("Unable to read order");
  }
  return response.json();
}
~~~

This example focuses on **token placement**, not full OAuth mechanics, refresh handling, CSRF, or redirect validation. Never log `accessToken`, never append it to URLs, and never forward tokens arbitrarily across origins.

**CORS is not authentication.** An API allowing a browser origin to call it does not mean every request from that origin is authorized; the API must still verify the token and resource/action permissions. CORS also does not stop non-browser clients from sending HTTP requests.

### 6.2. Backend-for-Frontend (BFF) and session cookies

For web applications with a backend you control, a commonly useful architecture is a **BFF**:

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant F as BFF
    participant AS as Authorization Server
    participant API as Orders API
    U->>B: Log in and open orders page
    B->>F: Request with protected session cookie
    F->>AS: OAuth flow/token exchange per architecture
    AS-->>F: Access token for Orders API
    F->>API: Authorization: Bearer <ACCESS_TOKEN>
    API-->>F: Authorized data
    F-->>B: Business response, no API token in URL
~~~

With a BFF, the browser can hold only a **session cookie** configured with appropriate `Secure`, `HttpOnly`, and `SameSite` flags; the BFF keeps access/refresh tokens server-side in protected storage. This can reduce JavaScript exposure to access tokens.

However, **cookies are also credentials** and carry risks of CSRF, session fixation, or session hijacking if misconfigured. `HttpOnly` restricts JavaScript from reading the cookie, but **does not prevent XSS from performing actions using the user's session**. The BFF must still protect sessions, CSRF, cookie scope, logout, and backend authorization.

### 6.3. Do not pull a token from localStorage to paste into a URL

Bad example:

~~~javascript
// WRONG: token is placed into the address bar and multiple URL storage locations.
window.location.href = "/api/export?access_token=" + accessToken;
~~~

Even if the token previously sat in memory or localStorage, moving it into a URL increases the exposure surface. Choosing between memory and another store must be based on your architecture and threat model; **never treat localStorage as automatically safe for bearer access/refresh tokens**.

## 7. File downloads, images, EventSource, and WebSocket

A practical question: if HTML `<a>` or `<img>` tags do not automatically attach an `Authorization` header, how do you download resources requiring a bearer token?

### 7.1. File download via fetch + Authorization header

In an SPA permitted to read the file:

~~~javascript
async function downloadReport(accessToken) {
  const response = await fetch("/api/reports/weekly.pdf", {
    headers: { Authorization: "Bearer " + accessToken }
  });

  if (!response.ok) {
    throw new Error("Not authorized to download report");
  }

  const blob = await response.blob();
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = "weekly.pdf";
  document.body.appendChild(link);

  try {
    link.click();
  } finally {
    link.remove();
    // In real apps, revoke once the object URL is no longer needed.
    URL.revokeObjectURL(objectUrl);
  }
}
~~~

The `blob:` object URL here **does not contain the bearer access token in the URL string**; it references browser-managed blob data. Still, the downloaded data remains sensitive and requires policies for content protection, memory, sharing, and URL lifecycle. For large files, consider streaming solutions or a BFF to avoid buffering the entire file in memory.

### 7.2. Link download with BFF/session

If the app uses a BFF, `<a href="/downloads/weekly">` can send a same-origin **session cookie**. The BFF authenticates the session, enforces CSRF protection when needed, checks document permissions, and fetches from the API/storage using server-side credentials. OAuth access tokens never appear in the link.

The download endpoint must verify the corresponding **resource ID, tenant, and action**; a valid session does not imply permission to download every report.

### 7.3. Pre-signed URLs and limited-use links

Some storage systems issue **pre-signed URLs** for clients to download objects directly. Such URLs typically contain a signature/secret sufficient to access **one resource within a specific scope and duration**. This is a form of **bearer-like capability** — anyone with the URL can exercise the granted capability under its conditions.

A pre-signed URL **is not equivalent** to putting a **broad-privilege OAuth access token** in the query. Even so, it **remains a sensitive secret and carries URL leakage risks**.

When you must use a capability-style URL:

- Issue it only after **verifying the requester's permissions** on the object.
- Restrict it to **a single resource**, action (e.g., GET), short lifetime, and bindable conditions.
- If supported by infrastructure, consider one-time tokens, usage limits, download controls, and revocation.
- Avoid logging signed queries in logs/analytics, and avoid placing links in public emails or chats for sensitive data.
- Configure appropriate `Referrer-Policy`, caching, and sharing policies; do not expect them to substitute for the URL's permission limits.

**Never use pre-signed URLs as a justification for moving OAuth bearer access tokens into query parameters.** A pre-signed link is a narrow capability that must be designed and risk-managed on its own.

### 7.4. EventSource, SSE, and WebSocket

Browser JavaScript **EventSource** and **WebSocket** APIs do not support setting arbitrary HTTP headers in the same way `fetch` does. This is why some systems pass bearer tokens in query parameters, but that choice leaks tokens.

Options to consider:

- Use a **protected session cookie** on same-origin connections and verify origin/CSRF per the protocol's model.
- Use a **BFF/reverse proxy** to inject the Authorization header server-side after authenticating the session.
- Use streaming via **fetch** when architecture and browser support custom headers.
- When a dedicated **one-time connection ticket** is genuinely required, issue a random ticket with a very short TTL, bound to the right client/resource, single-use, unlogged, and revocable. That ticket is still a secret; it is not a general-purpose OAuth access token and still carries risk if placed in a URL.

Never put refresh tokens or long-lived access tokens into WebSocket/SSE URLs. Never skip authorization checks on each connection open merely because a previous connection was valid.

## 8. Authorization Codes in redirects differ from bearer access tokens in URLs

The OAuth 2.0 Authorization Code flow typically returns an **authorization code** in the redirect URI query:

~~~http
HTTP/1.1 302 Found
Location: https://app.example.com/callback?code=<AUTHORIZATION_CODE>&state=<OPAQUE_STATE>
~~~

This **does not mean** the protocol recommends sending **access tokens** in query parameters. An authorization code is a temporary grant; it is not a bearer access token used directly to call resource servers. Flow security relies on these constraints:

1. The code has a short TTL and **can only be exchanged once**.
2. The AS binds the code to the client and redirect URI per OAuth rules.
3. **PKCE S256** binds the code to `code_verifier`, preventing a party who only intercepts the code from exchanging it without the verifier.
4. The client verifies `state`/request-response binding and handles issuer validation to prevent mix-up per profile.
5. Tokens are returned from the **token endpoint**, never placed in the callback URL of the Orders API.

**An authorization code is still sensitive data** and must be protected from logging, replay, open redirects, and leakage. Clients may strip the code from the address bar after processing via `history.replaceState` depending on app architecture, but **cleaning history does not replace protecting the code**. Some profiles support `response_mode=form_post`; follow the corresponding specification and client registration.

### 8.1. Do not confuse OIDC ID tokens with access tokens

An OIDC ID token usually has the client as its audience. If a flow returns an ID token to the client, that token **must not be used to call resource servers**. Browsers should never move ID tokens or refresh tokens into URLs just because no access token is in a header.

### 8.2. Legacy implicit flow

The implicit flow previously passed access tokens through the fragment in redirects from the Authorization Server. Although fragments are not sent to servers over HTTP, they remain in the browser/script environment and can be exposed. Modern designs should prefer **Authorization Code + PKCE**, combined with callback and session protections per best current practice.

## 9. Resource server design: accept only the Bearer header

A secure API should never contain logic like:

~~~text
If Authorization header has token -> verify token.
Else -> read access_token from query.
Else -> read jwt from path.
~~~

Such fallback logic encourages clients to send credentials in URLs, creates leakage paths, and can cause **credential confusion** when requests carry multiple different tokens.

Recommended design:

~~~text
request
  |
  v
HTTPS / trusted reverse proxy
  |
  v
Extract bearer token from Authorization header
  |
  v
JWT validation or opaque token introspection
  |
  v
Verify issuer, audience, timestamps, scope, token type
  |
  v
Authorize by principal, action, resource, and tenant
  |
  v
ALLOW or DENY
~~~

If a request carries only `?access_token=...` with no Authorization header, an API protected by bearer tokens should **not treat the query token as a credential**. You can actively return 400 for requests attempting to pass tokens in URLs per system contract, or 401 for lacking valid credentials; the key rule is **never grant access based on the URL**.

### 9.1. Java/Spring Security Resource Server

In Spring Security, **`DefaultBearerTokenResolver`** by default disallows URI query parameters and form body parameters as bearer token sources; you can configure this explicitly to enforce the transport contract.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.oauth2.server.resource.web.DefaultBearerTokenResolver;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ApiSecurityConfig {
    @Bean
    BearerTokenResolver bearerTokenResolver() {
        DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();
        resolver.setAllowUriQueryParameter(false);
        resolver.setAllowFormEncodedBodyParameter(false);
        return resolver;
    }

    @Bean
    SecurityFilterChain api(
            HttpSecurity http,
            BearerTokenResolver bearerTokenResolver) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .bearerTokenResolver(bearerTokenResolver)
                .jwt(Customizer.withDefaults()));
        return http.build();
    }
}
~~~

This snippet illustrates a resource server accepting **JWT access tokens** via header. In a real project, configure trusted issuers, an **audience validator**, error handling, and per-endpoint authorization policies. If using opaque tokens, configure introspection appropriately instead of JWT. Specific import/API types depend on the Spring Security version in use.

**Never set `resolver.setAllowUriQueryParameter(true)` just to accommodate a client that cannot send headers.** Fix the client/BFF architecture or design a narrowly scoped capability URL if genuinely necessary.

### 9.2. Disabling the query resolver alone does not guarantee clean URLs

Rejecting query bearer tokens at the API only fixes the **authorization condition**; if clients still send `?access_token=...`, reverse proxies may have already logged the URL before Spring Security rejects it.

Therefore, combine all of these:

- Test to ensure clients **never construct URLs containing tokens**.
- Redact at CDN/load balancer/API gateway/reverse proxy/access logs/application logs.
- Alert on requests attempting to send sensitive query parameters **without logging the values**.
- Review legacy endpoints, downloads, WebSockets, redirects, and health/debug tools.

### 9.3. What else does token verification require?

Keeping tokens out of URLs only eliminates one leakage path. The resource server must still:

- Verify the JWT signature, allowed algorithms, issuer, audience, `iat`/`nbf`/`exp` timestamps per profile, token type, and required claims; or verify opaque tokens via trusted introspection.
- Restrict scope and action-level permissions.
- Check principal/owner/tenant on the specific resource, not merely `authenticated()`.
- Distinguish user-delegated tokens from client-credentials tokens.
- Handle revocation/status and caching per policy.

Never let a service account become a **confused deputy**: even if a token arrives via header, a broadly privileged service must never use its own privileges to fulfill a user request on resources outside the user's scope.

## 10. Logging, proxies, and observability

### 10.1. Inspect actual logs

A typical access log might record:

~~~text
GET /api/orders/721?access_token=<SECRET> HTTP/1.1
~~~

Principle-level Nginx configuration example:

~~~nginx
# Illustrative: $uri excludes the query string; inspect all
# fields, upstream logs, and paths that might hold tokens before use.
log_format api_safe '$remote_addr $request_method $uri $status';
access_log /var/log/nginx/access.log api_safe;
~~~

**Note:** `$uri` can still hold sensitive values if credentials are placed in the **path**. Changing `$request_uri` to `$uri` removes the query string from **one log field**, without automatically securing all logs. CDNs, WAFs, gateways, frameworks, and APMs may record URIs elsewhere.

Best practice is to **keep tokens out of URLs from the start**, combined with logging only normalized route names, avoiding sensitive path logging, and enforcing redaction rules. If query params must be logged for diagnostics, log only an **allowlist of non-sensitive parameters**; avoid exposing unknown values.

### 10.2. Observing the system without raw tokens

You can log:

~~~text
traceId
requestMethod
routeTemplate=/api/orders/{id}
clientId or principalId per data-protection policy
issuerId
audienceId
authDecision=ALLOW or DENY
denialReasonCategory
responseStatus
tokenType and tokenAgeBucket (if needed)
~~~

Never log raw `Authorization` headers, bearer tokens, refresh tokens, API keys, authorization codes, or full URLs containing secrets. If event correlation is needed, use a request ID or securely handled token ID; **do not automatically assume `jti` or a token hash is harmless** if it enables user tracking or guessing.

### 10.3. Referrer-Policy and Cache-Control are supplementary layers

`Referrer-Policy: no-referrer` or a strict policy can reduce URL data sent in Referer. `Cache-Control: no-store` can limit caching of sensitive responses. However, **no header deletes a token from browser history, already-written logs, or shared links**.

Even with caching disabled, a URL containing a token is still a misplaced credential. **Never use these headers to legitimize passing bearer access tokens in URLs.**

## 11. What to do if a URL containing a bearer token leaks?

Incident response must treat a token in a URL as **a potentially compromised credential**, not a mere link formatting bug.

1. **Stop producing and accepting the wrong transport:** fix clients, endpoints, and redirects; deploy appropriate blocks/fail-fast checks.
2. **Identify the credential type:** access token, refresh token, ID token, API key, or a one-time capability; each has a different risk scope.
3. **Assess impact:** issuer, client, audience, scope, subject/tenant, timestamp, TTL, accessed resources, and services/logs holding copies.
4. **Revoke or restrict access:** use revocation/introspection, session/token versions, denylists, key rotation, or feasible architectural controls.
5. **Audit copies:** access logs, gateways, CDNs, APM, telemetry, email/chat, support tickets, backups/retention, and analytics services.
6. **Prevent re-exposure:** redaction, retention policies, alerting, and regression tests.
7. **Investigate unauthorized use:** distinguish legitimate subject requests from anomalous replay where evidence exists, and report per incident policy.

### 11.1. Can a leaked JWT access token be revoked immediately?

**Not necessarily.** For JWTs verified offline by the resource server, tokens may remain accepted until `exp` unless additional revocation mechanisms exist. Changing a password or revoking a refresh token **does not automatically invalidate** already-signed access tokens in all systems. If immediate blocking is needed, stateful checks or policies must exist at the resource server.

With opaque access tokens and introspection, `active` status can change faster, though subject to caching. Even if a token has only minutes remaining, data accessed during the exposure window cannot be "retroactively revoked."

### 11.2. Why are sender-constrained tokens helpful but not sufficient?

**DPoP** and **mTLS certificate-bound access tokens** can require the client to prove possession of the corresponding key/certificate when using the token. Someone who only reads the token string from logs may **lack the ability to replay it** without holding the required key.

However:

- Not every API/client supports sender constraints.
- If both the token **and** the client's key leak, risk persists.
- URLs can still expose information and distribute credentials.
- Scope, audience, owner/tenant, and token lifecycle policies must still be right.

**Sender constraints reduce the usability of stolen tokens, not permission to put tokens in URLs.**

## 12. Security testing matrix

### 12.1. Transport and parsing tests

| Scenario | Expectation |
|---|---|
| Valid bearer access token in `Authorization` header over HTTPS | Passes authentication, proceeds to authorization checks |
| Only `?access_token=...`, no Authorization header | **Do not authenticate via query**, return error per contract |
| Token only in path | Do not treat path as bearer credential |
| Token only in URL fragment on browser page | API does not rely on fragment for authentication |
| Request contains different tokens in header and query | Do not use query token; reject ambiguous requests per policy |
| Authorization header with wrong scheme or ambiguous multi-credentials | Reject/disallow per parser and contract |
| Token with valid signature but wrong audience | Reject |
| Expired JWT or inactive opaque token | Reject |
| ID token or refresh token sent to API | Reject due to wrong type/purpose |
| Access token with read scope accessing another tenant's object | Reject per business authorization |

### 12.2. Multi-layer leak prevention tests

- Browser navigation, refresh, back/forward, and bookmarks: **no access tokens in the address bar/history**.
- OAuth redirects: only designed code/state present, **no access token** in callback URLs.
- Server/access logs: no `access_token`, raw Authorization, or credential values in query/path.
- Gateways, CDNs, WAFs, load balancers, APM, and crash reports: only redacted metadata, no stored tokens.
- Referrer: appropriate policy configured; do not rely on referrer policy to excuse tokens in URLs.
- Downloads/images: permissions verified at backend/BFF or via narrow tickets, never broad access tokens as URLs.
- WebSocket/SSE: no refresh tokens or long-lived bearer tokens in queries.
- Error responses: no token reflection in body, redirect `Location`, or headers.
- Dev tools, screenshots, support tickets, and monitoring exports: no accidental copying of real credentials.

### 12.3. Compromised-token tests

| Scenario | What to verify |
|---|---|
| Leaked unexpired JWT | Revocation/denylist policy or TTL limits take effect as designed |
| Revoked opaque token | Introspection and caches reflect status within published bounds |
| Leaked refresh token | Rotation, reuse detection, and token family/grant remediation work |
| Token sent to untrusted origin | Client refuses to forward credentials outside allowlist |
| Bearer token replayed from another IP/device | Monitoring, reduced privilege scope, sender constraint if supported |
| Narrowly scoped download link shared | TTL, resource/method binding, and access controls limit impact |

Tests must run with **test credentials**, never real production tokens in URLs, test reports, or CI/CD logs.

## 13. Common misconceptions

| Misconception | Reality |
|---|---|
| "Because HTTPS is used, tokens in queries are safe." | URLs can still enter logs, history, telemetry, and shared links after TLS terminates |
| "Moving the token from query to path avoids logging." | Paths are also commonly logged |
| "Using fragments prevents anyone from reading it." | JavaScript, browser history, bookmarks, and analytics can access fragments |
| "JWTs are signed, so a leaked token cannot be reused." | Unexpired bearer JWTs can be replayed; signatures do not bind holders |
| "Setting token lifetime to 60 seconds makes URL placement fine." | Risk exists during those 60 seconds and URL copies can linger longer |
| "Referrer-Policy solves everything." | It only reduces some Referer leaks; it does not clean URLs/logs already holding tokens |
| "Disabling query tokens in Spring finishes the job." | Clients may still send them; proxies/logs before Spring still see the URL |
| "Pre-signed URLs have tokens too, so OAuth access tokens in URLs are fine." | Pre-signed URLs are separate, typically narrower capabilities, and still need leak protection |
| "CORS protects tokens from outsiders." | CORS is not an authentication mechanism and does not restrict non-browser HTTP clients |
| "Having the right scope grants access to all data." | Scope does not replace ownership, tenant, or resource/action policies |
| "Revoking a refresh token immediately blocks all JWT access tokens." | Offline access tokens may remain valid until exp without state checks |

## 14. Reasoning scenarios

### Scenario A: frontend wants to open a tab to download a PDF

The application keeps the access token in memory and wants to run `window.open('/pdf?access_token=' + token)` to open a download tab.

**Should you do this?** No. The access token ends up in the URL, risking storage in history/logs and sharing. Prefer `fetch` with headers to download a Blob, or BFF/session cookies, or a narrowly scoped download mechanism.

### Scenario B: only logging request URI at the proxy

Operations enables HTTPS and does not log the Authorization header, but Nginx logs the full `$request_uri`. Clients send tokens in the query.

**Is this safe?** No. `$request_uri` includes the query string and can record the raw token. Fix the client, reject query tokens, and review all logging layers.

### Scenario C: fragment does not reach the server

An SPA puts the access token after `#` in the callback because "the server won't see it."

**Should you use this?** Not for modern OAuth designs. The fragment stays in the browser and can be read by JavaScript; use Authorization Code + PKCE and pass access tokens to APIs only via headers/protected architectures.

### Scenario D: OAuth redirect has a code in the query

The AS redirects to `https://app.example.com/callback?code=abc&state=xyz`.

**Does this violate the rule against putting bearer access tokens in URLs?** This is an authorization code, not an access token sent to a resource server. A valid flow must protect the code with PKCE, client/redirect binding, TTL, single-use, state, and proper issuer checks. The code is still sensitive data that should not be logged.

### Scenario E: object storage pre-signed URL

The backend issues a single download link, allowing only GET on report object A, expiring quickly and issued after checking user permissions.

**Is this the same as putting a full-privilege OAuth bearer token in the query?** No. That link is a **narrow capability for one resource**, unlike an access token able to call multiple APIs. Still, the URL is sensitive; control TTL, sharing, logs, referrer, and revocation where feasible.

### Scenario F: API checks only headers yet tokens still leak

Spring Resource Server already rejects query tokens, yet APM records request URLs and tokens show up on dashboards.

**Where is the gap?** API verification behavior improved, but clients are still generating URLs with secrets and the observability layer is still recording them. Fix transport at the source, reduce recorded data at ingress/APM, and remediate exposed copies.

### Scenario G: sender-constrained token placed in URL

A DPoP-bound token is put in the query. An attacker obtains only the token without the DPoP key.

**Is this transport acceptable?** No. Key binding may prevent replay by a party holding only the token, but it does not eliminate URL leakage paths, extra metadata exposure, or simultaneous token/key theft. Still transmit access tokens through the designed mechanism, normally the Authorization header.

## 15. Summary of operational rules

Before sending a bearer access token, ask yourself:

1. **Where is the token?** Only in the Authorization header or a channel permitted by the standard/profile; never in queries, paths, fragments, or shared links.
2. **Who receives it?** Only the right HTTPS origin/resource server matching the issued audience; never automatically forwarded across redirects to unfamiliar domains.
3. **How does the client hold it?** Browsers/BFFs/backends have proper secret storage; never put tokens into URLs to load images, PDFs, or open WebSockets.
4. **What does the API verify?** Signature or introspection, issuer, audience, token type, timestamps, scope, and permissions per principal/resource/action/tenant.
5. **What does infrastructure log?** Proxies, CDNs, gateways, logs, analytics, APM, and error reports must not store raw tokens.
6. **What if a token leaks?** Have revocation options, TTL limits, replay detection, refresh token protection, and incident response ready.

**Remember:** putting a bearer token in a URL turns a credential into part of an address that is easily saved, copied, and observed. HTTPS does not close all those leak paths. Use the **Authorization header over HTTPS**, protect tokens on clients and servers, reject URL tokens at APIs, and always enforce **scope, audience, lifecycle, and resource permissions**. Measures like BFFs, secure session cookies, narrow pre-signed links, or sender-constrained tokens are conditional tools, not replacements for the foundational rule.

## References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): how to transmit bearer access tokens, risks of URI query parameters, Authorization header, and error reporting.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth security recommendations, preventing token leakage and unsafe flows.
- [RFC 7636 — Proof Key for Code Exchange by OAuth Public Clients](https://www.rfc-editor.org/rfc/rfc7636): protecting authorization codes with PKCE.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, authorization codes, and roles of the Authorization Server/resource server.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): issuer, audience, scope, and JWT access tokens.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens and active state.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained access tokens to reduce token replay.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS and certificate-bound access tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, authorization codes, and OIDC.
- [MDN — Referer header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referer): URL information in Referer and fragment limitations.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy): policies for reducing URL data in Referer.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): secure practices for OAuth 2.0 applications.
- [Spring Security Reference — Bearer Token Resolution](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): receiving bearer tokens via headers and configuring resolvers.
