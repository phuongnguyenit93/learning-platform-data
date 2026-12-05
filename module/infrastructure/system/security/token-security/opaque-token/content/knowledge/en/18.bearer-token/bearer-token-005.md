# Never Sending Tokens in URLs

## 1. Why Is a URL Containing an Access Token a Vulnerability?

An application might want to call an API using a copy-friendly URL:

```http
GET /orders/42?access_token=otk_secret_example HTTP/1.1
Host: orders-api.example.test
```

Functionally, if the API accepts the `access_token` parameter and the token is valid, the request can read the order. From a security standpoint, this puts a **bearer credential** into the URL, where it can be recorded in **access logs, proxies, CDNs, analytics, browser history, bookmarks, monitoring tools, screenshots, or shared links**.

**Bearer token** means the holder of the token can use it to request resources within remaining valid permissions, unless an additional sender-constraining mechanism exists. An attacker does not need the user's password or client secret if they already possess a valid bearer access token.

In module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, access tokens may be **opaque**, meaning the token string does not expose claims for the Resource Server (RS) to read directly. However, **opaque does not mean security is unnecessary**: a random string that reveals no email, scope, or audience is still a valuable credential. Once copied from a URL, it can still be used to call the RS until it expires, is revoked, or is blocked by another protection.

**Practical rule:** Transmit OAuth bearer access tokens to the RS using the **`Authorization: Bearer ...` header over HTTPS**, rather than placing tokens in the query string, path, fragment, or redirect URLs.

## 2. What Does RFC 6750 Say About Bearer Token Transmission Methods?

**RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage** describes how a Client can send a bearer token to an RS. The three mechanisms mentioned are not **equally safe or equally recommended**.

| Transmission method | Example | Implementation assessment |
| --- | --- | --- |
| **HTTP `Authorization` header** | `Authorization: Bearer <token>` | **Preferred** for protected HTTP APIs |
| Form-encoded request body | `access_token=<token>` in body | Conditional, restricted mechanism of RFC 6750; not the default |
| **URI query parameter** | `GET /orders?access_token=<token>` | **Should not be used**; risk of token leakage in URL |

RFC 6750 section 2.3 defines the query parameter mechanism for compatibility reasons, yet the standard **discourages using** this mechanism unless the token cannot be transmitted by header or an appropriate form body. That is **no excuse** for a new system to choose URLs for convenience.

In addition, the Client **must not use more than one bearer token transmission method in the same request**. For example, sending both `Authorization: Bearer token-A` and `?access_token=token-B` can create ambiguity over which credential is checked and open an attack surface.

### Recommended Transmission Method

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_secret_example
Accept: application/json
```

The connection must use HTTPS/TLS with proper certificate verification. The `Authorization` header **does not hide the token by itself** if the network is unprotected or gateways/proxies log raw headers; thus TLS, log filtering, and endpoint credential controls must be combined.

## 3. Why Are URLs Copied to Many Unintended Places?

A URL is not sent solely to the target server. It is often used as a **request identifier**, observability artifact, shareable link, and cache key. If a token is in the URL, the credential passes through many systems the API development team does not directly control.

| Leakage surface | Mechanism | Risk |
| --- | --- | --- |
| **Web server access logs** | Records request target including path/query | Staff or log analysis systems can read the token |
| **API gateway, reverse proxy, WAF** | Stores full URL for investigation, rate limiting, or request filtering | Token exists across multiple log copies and storage systems |
| **CDN and edge network** | URI logs, cache keys, debug requests | Credential replicated across distribution infrastructure |
| **Browser history/bookmarks** | Saves URLs the user opened | Token persists after tab closes or is shared |
| **Referer** | Browser may send source URL info on navigation/resource loads | Token may be disclosed depending on Referrer-Policy, origin, and browser |
| **Analytics, APM, tracing** | Attaches URL to events, spans, error reports | Credential appears in dashboards or exported data |
| **Chat, email, tickets, screenshots** | Humans copy URLs to report bugs | Anyone receiving the link inadvertently gets access rights |
| **Monitoring/alerts** | Error request samples include full URI | Token enters notifications sent to many people |
| **Prefetch, crawlers, link previews** | Systems automatically fetch pasted or predicted URLs | Token may be exercised outside original intent |
| **Compromised browser or extension** | Reads URLs, history, or open tabs | Credential harvested even without reading API responses |

Not every browser sends the **entire URL** in every `Referer`: modern referrer policies may strip paths/queries when crossing origins. However, **certain same-origin scenarios, permissive policies, or systems recording URLs before navigation can still leak the token**. Do not rely on one browser's default behavior to justify putting bearer tokens in URLs.

### URLs Have a Different Lifecycle Than Access Tokens

An access token might remain valid for only a few minutes, while a URL containing the token can persist for **months** in logs, backups, tickets, or screenshots. Once the token expires, someone viewing old records may no longer be able to use that token, yet access behavior metadata remains exposed. If the token has a long lifetime or the system accidentally allows reuse, the consequences can be far worse.

## 4. Attack Scenario: A Debug Path Leaks a Bearer Token

Suppose a Client calls a report export endpoint:

```text
https://reports-api.example.test/export
    ?access_token=otk_report_ABC
    &format=csv
```

The leak path can unfold as follows:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant L as Logging/APM
    participant R as reports-api
    participant X as Bên truy cập log trái phép
    C->>G: GET /export?access_token=otk_report_ABC
    G->>L: Ghi request URL đầy đủ
    G->>R: Chuyển tiếp request
    R-->>C: Báo cáo nếu hệ thống chấp nhận query token
    X->>L: Đọc bản ghi log bị lộ
    L-->>X: URL chứa otk_report_ABC
    X->>R: Dùng Bearer otk_report_ABC trong thời gian còn hiệu lực
    R-->>X: Có thể trả dữ liệu trong phạm vi token nếu không có ràng buộc khác
```

An attacker may **not need to steal from the browser**; misconfigured log read permissions or a token inside a support ticket is enough to enable reuse.

With tokens sender-constrained via **mTLS or DPoP** under a proper implementation, simply copying the token value may not be enough to use it. Yet this binding **does not make putting tokens in URLs a good practice**: URLs still leak credentials, metadata, and can become targets for further exploitation.

## 5. Using the `Authorization: Bearer` Header Properly

An HTTP request to an RS should carry the bearer token in the `Authorization` header, following RFC 6750 `Bearer` syntax:

```http
GET /orders/42 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_value
Accept: application/json
```

**Do not add the bearer token to the URL**, even when the Client already sends the header:

```http
GET /orders/42?access_token=otk_example_value HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer otk_example_value
```

The second request both increases credential leak risk and uses more than one token transmission mechanism. The RS should have a policy checking **a single valid credential source**, avoiding trying to "pick the higher-privilege token" when receiving multiple values.

### Transport Must Use TLS

TLS protects data in transit between TLS termination points, yet systems can still include **gateways, sidecars, load balancers, service meshes, or proxies**. If TLS terminates at a gateway, protect the next hop with suitable mechanisms, limit who can read headers, and define where logging is allowed.

Do not disable TLS certificate verification as a "quick fix" for AS/RS connection errors. Clients should also avoid automatically forwarding the `Authorization` header across redirects to untrusted hosts.

### Distinguishing `Authorization` from Custom Headers

Some Clients use `X-Access-Token` or `X-Auth`. These are custom contracts, not the default RFC 6750 Bearer transport. If a platform chooses a custom mechanism, it must standardize middleware, CORS, proxies, and logging; never use an arbitrary header just to evade `Authorization` security controls.

## 6. Safe API Call Example in JavaScript

A frontend or backend application that obtained an access token via an appropriate OAuth flow can call the API using `fetch`:

```javascript
async function getOrder(accessToken, orderId) {
  // Chỉ đường dẫn tài nguyên nằm trong URL; token trong header.
  const response = await fetch(
    "https://orders-api.example.test/orders/" + encodeURIComponent(orderId),
    {
      method: "GET",
      headers: {
        "Authorization": "Bearer " + accessToken,
        "Accept": "application/json"
      },
      // Với dữ liệu nhạy cảm, tránh cache không mong muốn ở Client.
      cache: "no-store"
    }
  );
  if (!response.ok) {
    throw new Error("orders_api_request_failed_" + response.status);
  }
  return response.json();
}
```

The snippet illustrates **where to place the access token**, not a full OAuth library replacement. A real implementation must handle token storage, refreshing, XSS, CORS, CSP, issuer selection, timeouts, and API permissions.

**Pattern to avoid:**

```javascript
// SAI: token thành query parameter.
const url = "https://orders-api.example.test/orders/42" +
            "?access_token=" + encodeURIComponent(accessToken);
const response = await fetch(url);
```

`encodeURIComponent` only turns the token into a URL-safe string; **it does not encrypt the secret**. Anyone viewing the URL can decode or reuse the encoded value.

### Calling APIs from the Backend

A backend/BFF can keep access tokens server-side and attach headers when calling the RS. Do not send tokens to the browser just so the browser can build a shareable URL. A BFF architecture can reduce token exposure in frontend JavaScript, while still needing session cookie protection, model-appropriate CSRF defenses, XSS prevention, and backend log controls.

## 7. Why Not Put Tokens in Paths or Fragments Either?

Some systems try to avoid the `access_token` parameter name by moving the value elsewhere in the URL:

```text
KHÔNG NÊN: /api/otk_secret_example/orders/42
KHÔNG NÊN: /orders/42?auth=otk_secret_example
KHÔNG NÊN: /orders/42#access_token=otk_secret_example
```

Both **path** and **query** routinely end up in logs, routing systems, tracing, analytics, and shared links. Renaming `access_token` to `auth`, `key`, `ticket`, or `session` **does not change its credential nature**.

A **fragment (`#...`)** is normally not sent by the browser in HTTP requests to the server, yet can still appear in address bar URLs, history, or be read by page JavaScript. Putting access tokens in fragments previously appeared in the **OAuth implicit grant**, which is not recommended for modern apps; **Authorization Code Flow + PKCE** is typically better suited for public Clients.

Do not interpret "fragments don't reach the server" as "fragments are a safe place to store bearer tokens." If page JavaScript is attacked via XSS or a third-party script, tokens in the fragment can be read.

## 8. OAuth Redirect/Callback: Authorization Code vs. Access Token

In the **Authorization Code Flow**, the AS may redirect the browser back to the redirect URI with an **authorization code** and `state`:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?code=code_example&state=opaque_state
Cache-Control: no-store
```

Here **`code` is not a bearer access token**. An authorization code is a short-lived credential used to exchange for tokens at the AS, protected by appropriate bindings such as `redirect_uri`, PKCE, Client authentication when applicable, and CSRF protection using `state`. A code in a URL is still **sensitive**; never log, share, or leave it around unnecessarily.

After the callback, the Client exchanges the authorization code for an access token via the **token endpoint**, then stores and uses the access token per policy. Do not turn the callback step into:

```text
KHÔNG NÊN:
https://app.example.test/callback?access_token=otk_example
```

If an application still uses the **implicit flow** returning access tokens via fragment, evaluate migrating to Authorization Code + PKCE per current security profiles. Do not replace fragments with queries to "pass the access token straight to the backend."

### Cleaning the Callback URL

The application may strip code/state from the displayed URL **after processing** per design, e.g., using `history.replaceState` on the callback page in an appropriate context. This only **reduces URL trail persistence**, not replacing PKCE, state validation, log redaction, or code lifetime limits.

## 9. Is Form Body in RFC 6750 a Good Alternative?

RFC 6750 section 2.2 describes placing `access_token` in an **`application/x-www-form-urlencoded` body** under specific conditions. This mechanism must not be confused with **how a Client sends credentials to the AS token endpoint**: this is **how a Client uses a bearer token when calling an RS**.

```http
POST /legacy-resource HTTP/1.1
Host: api.example.test
Content-Type: application/x-www-form-urlencoded

access_token=otk_example_value&operation=read
```

This mechanism can only apply when the request satisfies standard criteria, such as having a suitable entity body, form-encoded body, not using GET, and not simultaneously sending the token via another mechanism. It is **not a common preferred choice** for modern APIs.

| Issue | Bearer Header | Form Body | Query URL |
| --- | --- | --- | --- |
| Described by RFC 6750 | Yes | Yes, conditionally | Yes, but discouraged |
| Suitable for GET | **Yes** | No | Technically possible, should be avoided |
| Easily leaked via URI access logs | Not directly | Not directly | **Yes** |
| Can be logged by middleware | Yes if headers logged | Yes if body logged | Yes if URL logged |
| Preferred for new APIs | **Yes** | Only with valid reason and contract | **No** |

Do not move tokens into arbitrary JSON bodies like `{"access_token":"..."}` and assume automatic RFC 6750 compatibility. If a system uses a custom protocol, design it explicitly without losing credential protections.

## 10. Browsers, CORS, Preflight, and Proxies

A commonly cited excuse for sending tokens in URLs is "browsers don't allow setting the Authorization header on cross-origin calls." With `fetch`/XHR, apps can set the `Authorization` header; the requirement is that **the API configures CORS properly**.

For example, a browser calls from `https://app.example.test` to `https://orders-api.example.test`. Because `Authorization` is not a CORS-safelisted request header, the browser typically sends a **preflight OPTIONS** request before the actual request.

```http
OPTIONS /orders/42 HTTP/1.1
Host: orders-api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
```

The server can return appropriate CORS headers for trusted origins and API policies, such as `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers`.

**Do not "fix CORS errors" by putting the token in the query string.** CORS is a browser mechanism limiting cross-origin read permissions, **not token validation**. The RS must still verify the bearer token and access rights on every actual request.

### Do Not Let Proxies Drop Headers

If an API gateway does not forward `Authorization`, the right fix is configuring the gateway/proxy in a controlled manner, not falling back to URL parameters. Test end-to-end from client through CDN, gateway, load balancer, to RS:

1. Is the `Authorization` header forwarded to the right service?
2. Does the gateway log all headers automatically?
3. Could a redirect to another domain leak the credential?
4. Are there multiple `Authorization` headers or multiple token transmission mechanisms in the same request?
5. Could the token accidentally be placed in a query when service A calls service B?

## 11. WebSocket, Server-Sent Events, and Limitations of Some Browser APIs

Some environments have APIs that restrict setting custom headers. For instance, the **browser WebSocket API** offers no general parameter to attach arbitrary `Authorization` headers like `fetch`; standard `EventSource` also does not support setting arbitrary custom headers like `fetch`.

This **does not mean OAuth bearer tokens should be put in URLs**:

- **WebSocket from browser:** consider a same-origin BFF/endpoint using protected cookie sessions, verifying `Origin`, controlling CSRF/cross-site WebSocket hijacking, authenticating on handshake, or an audited authentication protocol design.
- **Server-Sent Events:** can use `fetch`-managed streaming requests if the environment supports streaming, a same-origin BFF, or a protected session architecture.
- **Native/backend apps:** may have WebSocket/HTTP libraries supporting headers in the handshake and proper credential management.

In some legacy systems, people use a **single-use, very short-lived, resource-restricted ticket** to initiate WebSockets when no alternative exists. If the ticket sits in the URL, **it is still a credential and still risks being logged**. Treat it as an approved exception with anti-replay, ultra-short TTL, log redaction, session binding, and testing; do not place a long-lived OAuth access token directly into `wss://...?...`.

**Do not assume `Sec-WebSocket-Protocol` is a safe place to hide tokens**: proxies, servers, and telemetry can log this header too; using it to pass credentials requires controlled protocol design, not merely moving the leak.

## 12. Is a Pre-Signed URL a Bearer Token?

Many systems have **presigned URLs** or **signed download links** allowing users to download documents. This is a capability mechanism **via a secret-bearing link**; do not equate it with an RFC 6750 OAuth bearer access token.

For example, a dedicated signed URL may permit downloading **a single file**, expire quickly, and have its signature verified at storage/CDN. It can suit a well-designed resource-sharing scenario, yet still risks leakage via logs, history, or link forwarding.

| OAuth bearer access token | Signed/presigned URL |
| --- | --- |
| Credential usually used to call multiple endpoints within granted scope/audience | Usually restricted to one operation/resource per signature |
| Should be sent in `Authorization` header to RS | Access permission is inherently encoded into the URL |
| RS can introspect opaque token to check `active` | Target server usually verifies signature and URL conditions |
| Should not be placed in URL | If signed URL must be used, protect the URL itself and bound risks |

**Do not turn an entire OAuth access token into a "signed URL" by renaming the parameter.** When needing to share a file via link, design a **dedicated credential with narrow permissions and lifetime**, rather than reusing a broad-privilege access token.

## 13. Opaque Token Verification Remains Mandatory After Fixing Transport

Putting the token in the `Authorization` header solves only **part of the security problem**. The RS must still verify that the access token is valid and permitted at the current API.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server
    participant A as Authorization Server
    C->>R: GET /orders/42 + Authorization: Bearer opaque-token
    R->>R: Parse đúng một Bearer credential từ header
    R->>A: POST /introspect + xác thực RS
    A->>A: Kiểm tra trạng thái, expiry, grant và revocation
    A-->>R: active + metadata được phép công bố
    R->>R: Kiểm tra issuer, audience, scope, hạn và quyền bản ghi
    alt Đủ điều kiện
        R-->>C: 200 với dữ liệu được phép
    else Không đáp ứng
        R-->>C: 401/403 theo nguyên nhân
    end
```

Example introspection request from RS to AS:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=otk_example_value&token_type_hint=access_token
```

**Important distinction:** Introspection **is defined as a POST form body with parameter `token`** to a trusted AS; that is **not** the Client sending an access token in a URL to the RS. The AS must authenticate and authorize the RS calling introspection, while protecting body contents from logs and APM.

The AS may return:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["https://orders-api.example.test"],
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "exp": 1893456000
}
```

Or for an inactive token:

```json
{
  "active": false
}
```

`active` is the required field in a successful introspection response per RFC 7662; other fields are **optional per the standard** yet may be **mandatory per the RS–AS contract**. `active: true` does not automatically grant access: the RS must verify matching issuer/audience, scope, lifetime, and permissions on **order 42**.

## 14. Handling Token-Bearing URLs from Legacy Systems

Many legacy APIs accepted `?access_token=...`. When migrating to Bearer headers, a **migration** plan is required, because changing only the Client while the RS still accepts queries leaves a leak point open.

### Phase 1: Discovery and Risk Containment

1. Audit routes, gateways, SDKs, web frontends, mobile apps, and partner integrations.
2. Find endpoints reading tokens from query/path/fragment due to custom protocols.
3. Count **volumes** of legacy requests; do not record token values to measure.
4. Block/mask tokens at the **earliest** logging point the system controls, including proxies/WAF/APM.
5. Set a communication plan and controlled deprecation deadline for Clients.

### Phase 2: Clients Switch to Authorization Header

Example:

```text
TRƯỚC:
GET /orders?access_token=otk_secret_value

SAU:
GET /orders
Authorization: Bearer otk_secret_value
```

Update SDKs and middleware to set the `Authorization` header, testing requests with redirects, timeouts, retries, and cross-origin calls. Do not send both header and query in parallel during migration.

### Phase 3: RS Rejects Tokens in URLs

For migrated endpoints, the RS can **reject requests containing the `access_token` query parameter** or disallowed URL credential mechanisms before business processing. Choose appropriate HTTP error codes and migration messages without **echoing the token**.

During legacy migration there may be policy-bound exceptions. Any endpoint still supporting query tokens must have risk mitigations, an allowed Client list, an end-of-life date, log redaction, and narrow permissions. Yet **an exception does not make transmitting tokens in URLs safe**.

### Phase 4: Verify No Remaining Leak Paths

Inspect components **upstream of the RS**, because RS middleware cannot erase tokens from proxy access logs if logs were already written. Historical logs/backups may need handling per security policy, alongside evaluating revocation of exposed tokens.

## 15. Middleware: Rejecting Bearer Tokens in the Query String

This JavaScript/Node.js example assumes an API allows **only Bearer credentials in headers**. The goal is to express the rejection rule, not to supply a full framework:

```javascript
function rejectBearerTokenInUrl(request) {
  // request.url thường là path + query trong nhiều HTTP framework;
  // lấy URL có base cố định để parse mà không truy cập host từ client.
  const url = new URL(request.url, "https://api.internal.invalid");

  const forbiddenQueryNames = new Set([
    "access_token",
    "bearer_token",
    "auth_token"
  ]);

  for (const [key] of url.searchParams) {
    if (forbiddenQueryNames.has(key.toLowerCase())) {
      // Tuyệt đối không ghi lại URL/token nguyên văn trong log lỗi.
      return {
        allowed: false,
        status: 400,
        reason: "credential_in_url_disallowed"
      };
    }
  }

  return { allowed: true };
}

function readAuthorizationHeader(request) {
  // Chỉ minh họa. Production cần xử lý header trùng,
  // giới hạn kích thước và cú pháp RFC 6750 chặt chẽ hơn.
  const header = request.headers.authorization;
  if (typeof header !== "string") return null;
  if (!header.startsWith("Bearer ")) return null;
  const token = header.slice("Bearer ".length);
  if (!token || token.includes(" ")) return null;
  return token;
}
```

**Note:** The forbidden parameter names are **illustrative application policy**, not an exhaustive standard list; one cannot detect every way of "hiding" a token merely by matching query names. Define a **single credential source contract**, audit old middleware, and reject other mechanisms, including path tokens or renamed parameters.

**Processing order matters greatly:** If a load balancer/proxy logs the full URL before the request reaches middleware, the token is already stored. Therefore configuring **redaction at gateways, ingress, WAF, CDN, and tracing** must still be done independently.

## 16. Designing Logs and Observability Without Leaking Credentials

Applications still need to log requests, measure latency, analyze errors, and rate limit. Yet storing the **full URL** or `Authorization` header is unnecessary for observability.

```text
KHÔNG AN TOÀN:
INFO GET /orders/42?access_token=otk_secret_value 200

AN TOÀN HƠN:
INFO request_id=req-a3e1
     route=/orders/{id}
     method=GET
     auth_result=authorized
     status=200
     latency_ms=12
```

| Observability data | Should store | Should not store |
| --- | --- | --- |
| Route | Template `/orders/{id}` or route code | Full URL with credentials/sensitive query |
| Verification result | `authorized`, `invalid_token`, `insufficient_scope` | Raw token or entire introspection response |
| Client/trust domain | Controlled and necessary Client ID or issuer ID | Client secret, refresh token |
| Correlation | Random Request ID, trace ID | Token or `sub` as public trace ID |
| Performance | p50/p95/p99, cache hit/miss, grouped AS errors | Token as high-cardinality metric label |
| Incident audit | Protected internal fingerprint/HMAC if needed | Verbatim Bearer/Basic header or token-bearing URL |

If correlating events for the same token is necessary, an **internal fingerprint/HMAC with a protected key** can be used, bounding scope and retention. Fingerprints can still act as identifiers linking behavior; **they are not automatically safe for public dashboards**.

### Introspection Body Logs Must Also Be Protected

The RS sends `token=<opaque-token>` in the **body** of introspection requests to the AS per RFC 7662. Even though the bearer token is not in the URL, an HTTP body logger or APM auto-capturing form data can still leak the token. Therefore apply uniform redaction for:

- `Authorization` headers in Client → RS and RS → AS;
- Form field `token` in introspection;
- Form field `refresh_token` and token endpoint credentials;
- Session cookies, signed URLs, and additional credentials if present.

## 17. Caches, CDNs, and Protected API Responses

A URL containing a token can accidentally become a **cache key** at a CDN/proxy. Consequences can include:

- Caches storing multiple copies of credential-bearing URLs/responses.
- Cache policies ignoring query strings and serving the wrong user's content.
- Queries written to CDN logs even if the origin RS redacts logs.
- Tokens retained in cache management systems or purge requests.

For **APIs returning private data**, enforce explicit cache policies and ensure caches do not distribute authenticated responses across principals. A conservative configuration when caching is unneeded:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"order_id":42,"status":"confirmed"}
```

`Cache-Control: no-store` helps instruct compliant caches not to store responses, **not removing access logs or guaranteeing monitoring tools do not retain URLs**. Thus it is **not a substitute** for removing tokens from URLs.

If caching protected data, explicitly design keys, authorization, TTLs, `Vary` when needed, and interaction with `Authorization` per HTTP caching semantics. Do not enable shared caching for an endpoint merely because the response is HTTP 200.

### Introspection Caching Is a Separate Concern

With opaque tokens, the RS can cache **verified metadata** from the AS. TTL must be bounded by `exp` if present, bound to audience/issuer, revocation policy, and acceptable staleness. This is **caching of token verification decisions**, not a reason to send tokens in URLs or let CDNs cache user responses.

## 18. What to Do If a Token Has Already Been Put in a URL?

Suppose operations detects a `/orders?access_token=...` request in access logs. Treat this as **potential credential exposure**, even without proof of unauthorized access.

Response procedure:

1. **Determine scope:** where did the token appear (gateway logs, CDN, APM, tickets, emails, browsers), and who had access to that data?
2. **Stop further leaks:** fix Client and RS config to use headers; enable redaction at ingress before new logs are written.
3. **Revoke affected tokens** if risk warrants; with opaque tokens, the AS can mark them revoked and new introspection calls return `active: false`.
4. **Assess related grants/refresh tokens** per threat model; do not assume revoking an access token automatically revokes every other credential.
5. **Check anomalous usage:** timestamps, RS, audience, scope, requests/responses, locations, and callers based on protected audit data.
6. **Handle logs/copies:** restrict access, preserve evidence per incident process, delete/minimize sensitive data where permitted.
7. **Re-test:** prove gateways/logs no longer write raw tokens and query credentials are rejected.

Never paste the leaked token value into incident reports or chat to ask someone if they recognize it. Use **incident IDs, request IDs, or protected internal token identifiers**.

### Revocation Is Not Instantaneous Across All RSs

If an RS cached introspection `active: true`, a token revoked at the AS may still be accepted until the TTL expires or the cache is invalidated. In severe token leak incidents, determine the **end-to-end blocking lag** at RSs rather than merely noting the AS updated state.

## 19. Distinguishing `401`, `403`, and `503` When Controlling Bearer Tokens

The RS needs consistent behavior when receiving tokens in the right or wrong place:

| Situation | Typically appropriate result | Points to note |
| --- | --- | --- |
| Missing Bearer header on auth-required endpoint | `401 Unauthorized` with Bearer challenge | Do not read token from URL as fallback |
| Token in query disallowed by policy | `400 Bad Request` or rejection code defined by API contract | Do not echo URL/token in response |
| Wrong/expired/revoked header token | `401`, possibly `invalid_token` | Do not continue relying on scope from stale metadata |
| Active token with wrong issuer/audience | `401` when classified as invalid token for RS | Do not accept tokens meant for another API |
| Valid token missing scope | `403 Forbidden`, possibly `insufficient_scope` | Scope per route, not Client assertion |
| Token has scope but lacks record permission | `403` or `404` per API policy | Avoid object access errors |
| AS introspection timeout/`5xx`, expired cache | `503 Service Unavailable` or suitable infrastructure error | **Fail closed**, do not let token through |
| Wrong RS introspection credential | Error between RS and AS | Do not treat as proof Client's access token is wrong |

Example RS returning challenge for missing token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

For an invalid token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

For a valid token missing scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.read"
Cache-Control: no-store
```

These are examples using RFC 6750 Bearer challenges. Do not return token details, user metadata, or internal policies beyond Client needs.

## 20. Practical Scenario: CSV Report Downloaded from Browser

A Client needs to let users download CSV reports. The development team initially built a link:

```text
https://reports-api.example.test/export?access_token=otk_long_lived
```

The link is convenient because users can click it directly, yet the bearer token sits in the URL, browser history, logs, and can be shared. A better design approach:

1. The application uses **Authorization Code + PKCE** or an appropriate flow to obtain an access token per policy.
2. Frontend calls `POST /exports` or `GET /exports/{id}` via `fetch` with `Authorization: Bearer ...`.
3. The RS verifies the opaque token via introspection/trusted mechanism, checking `active`, issuer, audience, scope such as `reports.export`, and permissions on the report.
4. For small downloads, the Client receives the response via `fetch` and creates a download from the received data **without putting the OAuth token in a URL**.
5. For large downloads or when a direct link is needed, the backend can generate a **dedicated signed download link** with very narrow TTL, resource, and permissions after authenticating the request. That link must still be protected like a credential and have its own log/cache policies.

JavaScript example illustrating download via authenticated request:

```javascript
async function downloadCsv(accessToken, reportId) {
  const response = await fetch(
    "https://reports-api.example.test/reports/" +
      encodeURIComponent(reportId) + "/export",
    {
      headers: { Authorization: "Bearer " + accessToken },
      cache: "no-store"
    }
  );
  if (!response.ok) throw new Error("csv_export_failed");

  const blob = await response.blob();
  // Ứng dụng có thể tạo object URL từ blob để tải cục bộ.
  // Không nhúng accessToken vào object URL hoặc tên file.
  return blob;
}
```

The example above does not fully implement UI download mechanics, filenames, Content-Type checks, size limits, or memory management. The goal is to **keep the OAuth bearer token in the API request header**, not in a shareable URL.

## 21. Test Checklist: Never Sending Access Tokens in URLs

| Scenario | Test step | Expected result |
| --- | --- | --- |
| Bearer in header | `GET /orders` with valid `Authorization` | RS verifies token, scope, and permissions normally |
| Token in query | `GET /orders?access_token=...` | RS rejects per policy; does not execute API |
| Token in path | `/access/otk_secret/orders` if legacy route exists | Does not accept token from path; legacy route handled safely |
| Differently named token | `?auth=...`, `?token=...` on old endpoints | No hidden token-reading mechanism outside contract |
| Two token sources | Header token A + query token B | Does not pick one token arbitrarily; rejects ambiguous mechanism |
| Duplicate headers | Two `Authorization` headers or proxy parser creates ambiguity | Does not accept ambiguity, does not grant unintended access |
| Cross-origin frontend | `fetch` with Authorization to cross-origin API | Proper CORS/preflight; does not move token to query |
| Proxy drops header | Simulate misconfigured gateway | Fix proxy; do not fall back to URL credentials |
| Redirect to another host | HTTP redirect on authenticated route | Does not leak header/token to untrusted destination |
| Access logs | Call API with success and error | No bearer token in path/query/header logs |
| CDN/WAF/APM | Observe traces at edge layers | Does not store raw tokens or credential-bearing URLs |
| Browser history/bookmarks | Perform report download | Does not create OAuth token links in URLs |
| Referrer | Open/load resource from page with sensitive URL in test env | No token in source URL to be shared |
| Error reporting | API returns error, exception, or timeout | Logs/tickets do not echo full credential-bearing URI |
| Introspection body logging | RS calls `POST /introspect` | Field `token` and Basic credential masked in logs |
| AS returns `active:false` | Revoked/expired token | RS returns `401`, regardless of where token was sent |
| Wrong-audience token | Token valid for billing sent to orders | RS rejects |
| Insufficient scope | Token has `orders.read` but calls write route | RS returns `403` per contract |
| Introspection outage | AS timeout, cache TTL expired | RS fails closed, does not accept URL token |
| Token leaked in old logs | Simulate incident and revoke token | Runbook exists, measure end-to-end revocation lag |
| Mobile deep link | Check login callback and app open paths | Do not attach bearer access tokens directly to deep links |
| WebSocket handshake | Browser needs socket authentication | Do not default to putting long-lived OAuth access tokens in URLs |

Beyond middleware unit tests, run **end-to-end tests across the entire chain Client → CDN/gateway → RS → AS**, because a gateway access log can be written **before RS middleware rejects the query token**.

## 22. Misconceptions to Avoid

1. **"Opaque tokens are just random strings so putting them in URLs is fine."** False: a copied bearer token can still be used.
2. **"URL encoding encrypts the secret."** False: encoding does not protect credentials.
3. **"RFC 6750 describes query tokens so it's a recommended option."** False: the standard describes it for compatibility while **discouraging** its use.
4. **"HTTPS makes tokens in URLs impossible to leak."** False: TLS does not erase browser history, access logs, APM, or shared links.
5. **"Referrer-Policy is enough to put tokens in URLs."** False: many leak paths exist independently of Referer.
6. **"Renaming `access_token` to `auth` or putting it in the path is safe."** False: the credential is still in the URL.
7. **"Putting tokens in fragments is completely safe because servers don't receive fragments."** False: JavaScript and history can still see the value.
8. **"Bearer headers need no redaction."** False: servers/proxies can log headers.
9. **"CORS preflight causes errors so we must use query tokens."** False: configure CORS properly instead.
10. **"A signed download URL is an OAuth access token."** Not necessarily; it is a different credential mechanism that still must be protected and bounded.
11. **"RS seeing `active:true` is enough."** False: issuer, audience, scope, lifetime, and record permissions remain.
12. **"Once the AS revokes a token, every RS blocks immediately."** Not when introspection caches or replication lag exist.
13. **"On AS timeout, let requests through to avoid impacting users."** False: without valid proof, fail closed.
14. **"Blocking queries at the RS means the gateway never logged the token."** False: layers upstream of the RS must be addressed.

## 23. Self-Check Questions

1. Why does an opaque bearer access token containing no PII still need protection as a secret?
2. Which bearer token transmission methods does RFC 6750 describe, and which should be preferred?
3. Through which infrastructure layers or user activities can a token-bearing URL leak credentials?
4. Why does HTTPS not solve leaks in access logs or browser history?
5. Does renaming query `access_token` to `api_token` reduce the fundamental risk?
6. How does the role of `Authorization: Bearer ...` differ from HTTP Basic used at token/introspection endpoints?
7. When an SPA calls a cross-origin API, what is a safer way to handle CORS than sending tokens in URLs?
8. Why is a URL fragment, despite not being sent directly to the HTTP server, still unsafe for storing access tokens?
9. Is an authorization code appearing in a callback URL a bearer access token? By which mechanisms must the code be protected?
10. If a browser WebSocket cannot set an Authorization header, what architectures should be evaluated before using URL credentials?
11. What are the permission and risk differences between an OAuth access token and a short-TTL signed download URL?
12. Why must the RS still check `active`, scope, and audience even after clients move tokens from queries to headers?
13. If a token has appeared in gateway logs, what must operations do besides fixing the Client?
14. Why should a single request never contain both a Bearer header and a query `access_token`?
15. When AS introspection times out and the cache TTL has expired, how should the RS respond?
16. How can tests prove that no gateway/CDN/APM still stores raw bearer tokens?

**Takeaway:** **Never send OAuth bearer access tokens in URLs** because paths, queries, and fragments can be logged, stored, copied, or shared unintentionally. For HTTP APIs, Clients should use **`Authorization: Bearer <token>` over HTTPS** per RFC 6750, protect headers from logs, and avoid sending credentials across redirects to untrusted parties. With **opaque access tokens**, the RS must still verify tokens via **RFC 7662 introspection** or a trusted mechanism, checking **`active`, issuer, audience, lifetime, scope, and resource permissions**, while bounding caches, handling revocation, and failing closed when verification is unavailable. **A token exposing no personal info is still a usable secret if stolen.**
