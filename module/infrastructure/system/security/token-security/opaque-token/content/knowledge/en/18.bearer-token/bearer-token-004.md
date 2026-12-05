# Tokens in Query Parameters

When accessing an OAuth 2.0 protected API, a **Bearer access token** is a credential that the holder can present to exercise granted permissions. A legacy integration pattern placed the token in the URL, such as `GET /v1/orders?access_token=...`. This puts the credential in the **query string**, where it can be copied into access logs, browser history, monitoring systems, backups, analytics tools, or leaked via redirects/referrers.

**Conclusion to apply for new systems:** clients **must not** transmit OAuth access tokens in URI query parameters as described in RFC 6750 section 2.3. This is a **MUST NOT** requirement in **RFC 9700 — OAuth 2.0 Security Best Current Practice (2025), section 4.3.2**. Transmit access tokens to the Resource Server (RS) using **`Authorization: Bearer <access_token>` over HTTPS**, never in the URL.

This lesson belongs to the **Bearer token** chapter of module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. With **opaque access tokens**, the recipient cannot read scope, audience, and lifetime directly from the token string: the RS must verify via **introspection** or an equivalent trusted mechanism. However, being "opaque" **does not make a token in a URL safer**: a third party only needs the raw bearer secret, without decoding metadata, to attempt replay while the token remains valid.

## 1. RFC 6750 and RFC 9700: Reading Requirement Levels Over Time

These two documents should not be cited in isolation:

| Document | Relevant content | Design implication |
| --- | --- | --- |
| **RFC 6750 section 2.1 (2012)** | Clients should send Bearer tokens in HTTP `Authorization` header; RS **MUST** support it | Standard transport path for APIs |
| **RFC 6750 section 2.2 (2012)** | Describes sending tokens in `application/x-www-form-urlencoded` request body, with strict conditions | Limited option; do not use request body for GET |
| **RFC 6750 section 2.3 (2012)** | Describes `access_token` in URI query; `SHOULD NOT` be used unless unable to use the other two | Legacy option noted, already **discouraged** |
| **RFC 9700 section 4.3.2 (2025)** | Clients **MUST NOT** transmit access tokens via URI query per RFC 6750 section 2.3 | Current security rule is **stricter**; do not design new clients the old way |

RFC 9700 updates the security guidance of RFC 6749 and RFC 6750. Therefore, merely reading the `GET /resource?access_token=...` example in RFC 6750 and concluding "the standard allows it so we can use it" is **incomplete**.

**Distinguish requirement levels:** in RFC 6750, the RS **MUST** support the Authorization header and **MAY** support receiving tokens via query; RFC 9700 places a **MUST NOT on clients** transmitting tokens via URI query. For new APIs, the safe implementation is **not accepting OAuth access tokens via query**, avoiding maintaining a leak point clients should never use.

### Historical Example — Do Not Apply to New Designs

```http
GET /v1/orders/42?access_token=opq_demo_NOT_REAL HTTP/1.1
Host: orders.example.test
```

The token above is only a placeholder, not a usable credential. This is an **anti-pattern to recognize and eliminate**, not a recommended example.

### Recommended Example

```http
GET /v1/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_NOT_REAL
Accept: application/json
```

In secure transport, the token is sent intact in the **header** to a trusted RS endpoint over HTTPS. Do not turn opaque strings into JWTs, and do not inject client-asserted scopes/audiences to get accepted.

## 2. Comparing Three Ways to Transmit Bearer Tokens

RFC 6750 describes three transmission methods in HTTP requests to protected resources. **Clients must not use more than one method in the same request**.

| Location | Example | Assessment |
| --- | --- | --- |
| **Authorization header** | `Authorization: Bearer T1` | **Recommended path**; RS per RFC 6750 must support |
| **Form-encoded request body** | `access_token=T1` in POST body meeting conditions | Described by RFC 6750, but avoid when header can be sent; **GET must not use this body method** |
| **URI query parameter** | `GET /resource?access_token=T1` | **Must not be used by clients per RFC 9700** |

Do not confuse `?page=2&sort=desc` — ordinary data parameters — with `?access_token=...` — a credential that can grant access. Query parameters are not inherently dangerous; **putting bearer secrets in query parameters** is the core issue.

Additionally, `code` and `state` may appear in the **Authorization Code flow** callback URL under separate rules. That **does not** permit putting **access tokens** in queries of protected API requests.

## 3. Why Do Query Parameters Leak Tokens Even When Using HTTPS?

HTTPS protects data **in transit** between trusted TLS endpoints, but does not prevent systems that **already received, terminated TLS, or processed the URL** from storing that URL. Query strings are typically handled as part of the request target, not a credential field with dedicated masking rules.

| Potential leak location | Example | Why dangerous |
| --- | --- | --- |
| **Reverse proxy / load balancer** | Access log records raw `GET /orders?access_token=T1` | Anyone with log access can copy the token |
| **CDN, WAF, API gateway** | Request URL appears in dashboards, rule logs, sample events | Token spreads to observability platforms with many users |
| **Browser** | History, bookmarks, copied links, tab sync | Token can outlive the usage session |
| **Referer header** | Navigating/loading content from a page whose URL has a token | Depending on referrer policy and navigation type, URL may go to other destinations |
| **Frontend app** | Router logs, analytics, error reporting read `location.href` | URL with secret sent to third-party products |
| **Monitoring/tracing** | APM attaches full URL to spans/tags or exceptions | Secret appears in traces and long-term copies |
| **Cache / link preview / crawler** | URL containing token saved as cache key or preview | Credential may be reused or unintentionally shared |
| **Support tickets / chat / email** | User pastes URL to report a bug | Token becomes accessible across many channels |

A copied bearer token can be **replayed** for the rest of the token's lifetime within its allowed audience/scope. An attacker **does not need to know what the token contains** to attempt using that credential. With opaque tokens, the RS only needs introspection to succeed and permission conditions to pass.

### Illustrating the Leak Flow

```mermaid
flowchart TD
    C["Client có opaque Bearer token T1"] --> U["URL: /orders?access_token=T1"]
    U --> P["Gateway / reverse proxy"]
    U --> B["Browser history / bookmark / copy link"]
    P --> L["Access log / APM / WAF event"]
    B --> R["Referer / link chia sẻ / đồng bộ"]
    L --> X["Bên không được phép thấy T1"]
    R --> X
    X --> Q["Phát lại T1 khi token còn hiệu lực"]
    Q --> RS["Resource Server"]
    RS --> AS["Introspection với Authorization Server"]
    AS --> RS
    RS --> D["Nếu active, đúng audience, scope và quyền: nguy cơ dữ liệu bị truy cập"]
```

The diagram depicts a **risk**, not a claim that every browser or configuration always sends full URLs in Referer. **Referrer-Policy**, especially `no-referrer`, can reduce that leak channel, yet does not solve the URL already existing in access logs, history, or observability systems.

## 4. There Is No Safe "Opaque URL Token" Purely by Format

The following arguments are all false:

- **"The token is opaque so others cannot read permissions."** A holder of a bearer secret **does not need to read permissions** to replay the token.
- **"The token is very long and random so logging it is harmless."** High entropy prevents **guessing**, not **copying**.
- **"The URL uses HTTPS so it is secret."** HTTPS does not stop servers/proxies/APM or users from saving/sharing URLs.
- **"The token only has read scope."** A leaked token can still be abused to read data within its granted scope; least privilege only **reduces damage**.
- **"The token only lives 15 minutes."** Short lifetimes shrink the abuse window, but do not protect during those 15 minutes.
- **"The AS has introspection so a leaked token will be blocked automatically."** Introspection does not identify who holds a bearer token; if unrevoked and matching policy, it can be accepted.
- **"I strip the query from the address bar with JavaScript as soon as the page loads."** Browsers, proxies, access logs, redirects, and third parties may have received the URL **before JavaScript ran**.

Even if the token is a **JWT access token**, with a valid signature and `aud`/`scope` claims, putting a JWT bearer in a query **still leaks the credential**. Opaque or JWT format does not change safety rules at the HTTP layer.

## 5. HTTP Examples: Wrong and Right

### 5.1. Legacy Pattern to Avoid

```http
GET /v1/orders/42?access_token=opq_demo_T1&page=1 HTTP/1.1
Host: orders.example.test
```

If other parameters like `page=1` are present, legacy RFC 6750 requires separating them per URI rules with `&`. **That only describes historical syntax**; valid syntax **does not make putting a bearer secret in the query safe** under RFC 9700.

### 5.2. Right Pattern: Bearer Header

```http
GET /v1/orders/42?page=1 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T1
Accept: application/json
```

Here the URL contains only **ordinary resource parameters**; the credential is placed in the header designated for authentication. In HTTP clients, avoid enabling debug dumps of all request headers, as the **Authorization header is also a secret** and must be redacted.

### 5.3. Do Not Send the Token in Two Places

```http
GET /v1/orders/42?access_token=opq_demo_T1 HTTP/1.1
Host: orders.example.test
Authorization: Bearer opq_demo_T2
```

This request sends the token using **more than one method**, violating RFC 6750. The RS should **reject `400 invalid_request`**, neither picking header/query by precedence nor trying both and accepting whichever works. Otherwise, gateway and backend layers may decide based on **two different credentials**, creating an authentication vulnerability.

### 5.4. Signs of a URL Containing a Credential

```text
Không an toàn:
  https://orders.example.test/v1/orders?access_token=<SECRET>
  https://orders.example.test/v1/orders?page=1&access_token=<SECRET>
  https://orders.example.test/v1/orders?access_token=<SECRET>&sort=recent

Chấp nhận được về vị trí credential:
  GET https://orders.example.test/v1/orders?page=1
  Authorization: Bearer <SECRET>
```

`<SECRET>` is not a real token. **Do not copy real tokens into URLs or debugging examples**.

## 6. How Should an API Handle Query Tokens?

For a new API that only supports the Bearer header, the clearest policy is:

1. If a query parameter named `access_token` is present, **reject immediately** per API policy. Do not read its value as a token, do not introspect it.
2. If both `Authorization: Bearer` and `access_token` in query are present, reject because the request mixes credential transport mechanisms. Do not pick one over the other.
3. If there is no query token and no Bearer credential on a protected endpoint, return **401** and a Bearer challenge.
4. If a Bearer header is present, parse the credential safely, protecting against duplicate headers/control characters/size limits.
5. Verify the opaque token via **authenticated AS introspection** or an unexpired verification cache per policy.
6. Check `active`, audience, lifetime, scope per method/route, and permissions on the record/tenant.
7. Classify errors by true cause and always **redact** tokens/headers in all logs and responses.

### Decision Flow

```mermaid
flowchart TD
    A["Request đến Resource Server"] --> B{"URL có access_token query?"}
    B -- "Có" --> E["400 invalid_request; không xử lý như credential"]
    B -- "Không" --> C{"Có Bearer header hợp lệ?"}
    C -- "Không" --> D["401 Bearer challenge"]
    C -- "Có" --> F["Introspection / cache xác minh còn hạn"]
    F --> G{"Có kết quả tin cậy?"}
    G -- "AS lỗi, không có cache" --> H["Không cấp quyền; ví dụ 503"]
    G -- "active=false" --> I["401 invalid_token"]
    G -- "active=true" --> J{"Audience + scope + quyền tài nguyên hợp lệ?"}
    J -- "Không" --> K["401/403 theo nguyên nhân"]
    J -- "Có" --> L["Xử lý request"]
```

**Note:** the diagram depicts an API choosing to **only support headers**. RFC 9700 places `MUST NOT` on clients, which does not mean all legacy implementations automatically stop supporting query immediately. If operating a legacy system, establish a migration plan; legacy compatibility **is not a long-term security goal**.

## 7. Illustrative Python Code Blocking OAuth Tokens in Queries

The function below is intended for a middleware/ingress layer where the URL query has already been read **without logging the raw URL beforehand**. It rejects `access_token` regardless of whether its value is empty or a Bearer header is present. This is a **transport filter**, not a token verifier.

```python
from urllib.parse import parse_qsl


class InvalidBearerRequest(Exception):
    pass


def reject_query_access_token(raw_query: str) -> None:
    # Không log raw_query: nó có thể đang chứa bearer credential.
    if not isinstance(raw_query, str):
        raise InvalidBearerRequest("malformed query")

    try:
        pairs = parse_qsl(
            raw_query,
            keep_blank_values=True,
            strict_parsing=False,
            encoding="utf-8",
            errors="strict",
            max_num_fields=64,
        )
    except (ValueError, UnicodeDecodeError) as exc:
        raise InvalidBearerRequest("malformed query") from exc

    # Chính sách phòng thủ: chặn tên chuẩn và biến thể khác chữ hoa/thường.
    # RFC dùng tên tham số phân biệt hoa/thường; việc chặn rộng hơn là
    # lựa chọn phòng ngừa rò rỉ, không phải yêu cầu cú pháp RFC.
    if any(name.lower() == "access_token" for name, _ in pairs):
        raise InvalidBearerRequest("oauth_token_in_query_not_allowed")


# Ví dụ kiểm thử với token giả:
for query in (
    "access_token=opq_example",
    "page=1&access_token=opq_example",
    "access%5Ftoken=opq_example",
    "ACCESS_TOKEN=opq_example",
    "access_token=",
):
    try:
        reject_query_access_token(query)
        raise AssertionError("query credential was not rejected")
    except InvalidBearerRequest:
        pass

reject_query_access_token("page=1&sort=recent")
```

**Protective limitations of the example code:**

- It does not replace the HTTP parser, API gateway, or WAF. Parsers in reverse proxies/backends must agree on query decoding and must not write credentials to logs **before middleware runs**.
- `max_num_fields=64` is an illustrative limit; **URL length**, parameter count, and parser resources must also be bounded at ingress.
- If a query contains abnormal bytes/encodings or duplicate parameters, the entire system's parser policy must be consistent. Tokens in queries should be blocked **before** introspection logic.
- The function does not check the `Authorization` header, token state, issuer, audience, scope, cache TTL, or object permissions. Those steps remain mandatory at the appropriate authentication and authorization layers.
- **Do not log exceptions carrying `raw_query`** in the application/collector, especially in percent-decoding error branches or long queries.

In production, an API endpoint should **accept only a single credential source**. If a proxy terminates TLS, protect the backend connection, strip client-spoofed headers, and block direct access bypassing the gateway.

## 8. HTTP Responses to Distinguish

Per RFC 6750, `invalid_request` differs from `invalid_token` and `insufficient_scope`:

| Situation | Typical RS response | Meaning |
| --- | --- | --- |
| Client sends access token in query, disallowed by API | **`400 Bad Request`**, `invalid_request` | Credential transport mechanism rejected per policy |
| Client sends token via **both query and Authorization header** | **`400`**, `invalid_request` | Request uses multiple token transmission methods |
| Request lacks credential on protected endpoint | **`401 Unauthorized`**, Bearer challenge | Requests Bearer credential |
| Syntactically valid Bearer header, but AS returns `active: false` | **`401`**, `invalid_token` | Token expired, revoked, unrecognized, or not accepted |
| Active Bearer token but **wrong audience** | Usually **`401`**, `invalid_token` | Token invalid for current RS |
| Valid Bearer token but missing scope | **`403 Forbidden`**, `insufficient_scope` | Token lacks permission to perform operation |
| Sufficient scope but user/client lacks record permission | `403` or `404` per policy | Business authorization denied |
| AS introspection timeout, no valid cache | May return **`503 Service Unavailable`** | Token unverified; must not allow by default |

Response if `access_token` is detected in the query:

```http
HTTP/1.1 400 Bad Request
WWW-Authenticate: Bearer realm="orders-api", error="invalid_request"
Cache-Control: no-store
Content-Type: application/json

{"error":"invalid_request"}
```

Do not include the token value or raw query URL in `error_description`, response JSON, `Location` header, tracing, or logs. A **non-credential correlation ID** may be returned to assist investigation.

Missing Bearer credential:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Cache-Control: no-store
```

Valid token but missing scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders.write"
```

These HTTP codes represent an example policy; the HTTP layer may reject oversized URLs/headers with a separate error code before middleware. What matters is **not conflating invalid query transport, invalid tokens, and AS outages**.

## 9. Cache-Control and Referrer-Policy: Helpful, Not a "License" for Query Tokens

RFC 6750 section 2.3 has historical recommendations for cases where a client **already used a URI query**: the client **SHOULD** send `Cache-Control: no-store` and the server's 2xx success response **SHOULD** include `Cache-Control: private`. These are **partial risk mitigations**, and do not alter the **MUST NOT** rule in RFC 9700.

| Header / setting | What does it solve? | What does it not solve? |
| --- | --- | --- |
| `Cache-Control: no-store` | Reduces response storage in compliant caches | Does not remove URL from request logs or browser history |
| `Cache-Control: private` | Prevents shared caches from storing response normally | Does not stop client/browser or servers from storing token-bearing URLs |
| `Referrer-Policy: no-referrer` | Restricts sending Referer from web pages on subsequent requests | Does not remove token from initial URL or already-written logs |
| HTTPS/HSTS | Protects transport, lowers unencrypted HTTP risk | Does not prevent logs at TLS termination, analytics, or users sharing links |
| Short TTL, narrow scope/audience | Reduces window and blast radius on token leak | Does not prevent replay while token remains valid |
| Introspection + revocation | Enables AS to invalidate token and RS to detect after check | Offers no protection **before** the leak is discovered |

For **APIs handling sensitive data**, an appropriate response typically uses:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-store
Referrer-Policy: no-referrer
Content-Type: application/json
```

The headers above are only **defense-in-depth**, not a reason to put `access_token` in queries. `Cache-Control: private, no-store` may be more appropriate for sensitive data than `private` alone, though application caching requirements must be checked.

## 10. Opaque Tokens and Introspection When Clients Use the Wrong Transport

If a client sends a query token, the RS should not "just introspect it to see if it's real" and accept it. Doing so **normalizes an unsafe transport**, increases AS load, and increases the chance of leaking tokens into adapter logs and error-analysis tools.

With requests on the right transport, the opaque token verification workflow is:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as orders-api
    participant AS as Authorization Server
    C->>RS: GET /orders/42 + Authorization: Bearer T1
    RS->>RS: Kiểm tra Bearer header, không có token trong query
    RS->>AS: POST /introspect qua TLS + xác thực RS
    AS->>AS: Tra trạng thái T1, thời hạn, chính sách
    AS-->>RS: active=true, aud=orders-api, scope=orders.read
    RS->>RS: Kiểm tra aud, scope, subject, tenant và quyền đơn 42
    RS-->>C: Dữ liệu hoặc mã từ chối theo kết quả
```

Illustrative introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-placeholder>
Content-Type: application/x-www-form-urlencoded

token=opq_demo_T1&token_type_hint=access_token
```

**Note:** the introspection request uses body parameter `token=...` per **RFC 7662**. This is **protected RS → AS communication**, **not** a client passing an OAuth access token in the URI query of a protected API. Also do not confuse the `token` parameter in the introspection body with `access_token` in an API query. The AS must authenticate the introspection caller; both the body value and Basic credential need redaction.

Illustrative introspection response:

```json
{
  "active": true,
  "client_id": "sales-portal",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1999999999
}
```

Per RFC 7662, `active` is the core field; others are optional per the AS–RS contract. The RS must have sufficient trusted information to verify audience, scope, and necessary constraints. When the AS returns `{"active": false}`, the RS rejects the token. When the AS times out, the RS is **unverified** and must not allow by default.

## 11. Query Tokens Can Distort Scope, Audience, and Cache Controls

Even when a client sends a token via header, **having a token alone** does not determine permissions. The RS must:

- Verify the token is active/unexpired/unrevoked.
- Match **audience** against the RS handling the request, not from client-controlled HTTP `Host`/query.
- Match **granted scope** against method and operation, not using client-asserted `scope` in the URL.
- Check **actual resource permissions**, such as which tenant owns the order.

If introspection caching is used, it must be designed safely:

1. Cache key tied to **token fingerprint/HMAC**, issuer/AS, and RS/caller context as needed; do not put raw tokens into loggable cache key names.
2. Cache only verified metadata; the RS still enforces audience/scope policy **per endpoint**.
3. TTL does not exceed the token's remaining validity when `exp` is present and fits acceptable revocation lag.
4. Caching `active: true` can delay revocation awareness **up to the TTL** if there is no invalidation.
5. An expired cache during AS unavailability must not treat the token as active; do not fail-open.

**Important:** never use URL queries as cache keys containing bearer tokens. Conversely, removing tokens from queries **does not replace** checking scope, audience, and token expiry. These are **two complementary layers of protection**.

## 12. Cases Commonly Cited to Justify Tokens in URLs

Some integrations find it hard to set an Authorization header, yet **integration difficulty does not permit violating OAuth access token transport rules**.

| Situation | Anti-pattern | Better design direction |
| --- | --- | --- |
| **Browser file download** | `<a href="/download?access_token=T1">` | Use app/BFF authenticated via protected session cookie, or call API via `fetch` with header then create download safely per app rules |
| **Images/videos loaded via HTML tags** | `<img src="/private.png?access_token=T1">` | Use same-origin session/cookie with proper CSRF and SameSite, or backend proxy resource after auth |
| **Server-Sent Events/EventSource** | `/events?access_token=T1` because API disallows custom headers | Use same-origin BFF cookie/session or streaming client with headers when supported |
| **WebSocket handshake** | `wss://api/events?access_token=T1` | Choose platform-appropriate handshake auth: session cookie, protected authenticated upgrade, or a **separate, short-lived, single-use** ticket per dedicated security design |
| **Link-sharing apps** | `?access_token=...` link sent via email | Use a **dedicated capability link** with narrow audience, TTL, usage count, and permissions, not reusing OAuth Bearer access token; evaluate URL leakage risks |
| **Hard-to-configure CORS/preflight** | Drop header, move token to query | Configure CORS for needed origins or use BFF; do not treat a vulnerability as a "CORS fix" |
| **Proxy strips Authorization** | Send token in URL because proxy mishandles header | Fix proxy/gateway, configure header forwarding and trust boundary properly |

**Single-use tickets or signed/presigned URLs** do not magically make OAuth access tokens "safe in queries." They are a **different credential model**, still requiring separate assessment of leakage via logs, referer, caches, and sharing. If a system genuinely needs a capability URL, design the scope, TTL, usage limits, audit, and redaction of **that specific URL type**; do not reuse general-purpose bearer access tokens.

A URL fragment like `#access_token=...` is not sent to the server in HTTP requests like a URI query, so **it cannot be treated by the RS as a bearer credential for that request**. Nor is it a recommended alternative: fragments can be read by JavaScript, saved in history, or leaked through other mechanisms.

## 13. Sample Client: Migrating from Query to Authorization Header

Previously an SDK might construct a URL:

```python
# SAI — Ví dụ cũ, không sử dụng trong production.
url = "https://orders.example.test/v1/orders?access_token=" + token
```

After migrating, use an HTTP client that supports headers:

```python
# Minh họa sử dụng requests; token phải đến từ OAuth flow hợp lệ
# và không được hard-code hoặc ghi vào log.
import requests


def get_orders(access_token: str, session: requests.Session):
    response = session.get(
        "https://orders.example.test/v1/orders",
        headers={"Authorization": "Bearer " + access_token},
        params={"page": 1},
        timeout=(3.0, 10.0),
        allow_redirects=False,
    )
    response.raise_for_status()
    return response.json()
```

This is a **client-side** example; it requires a maintained library with trusted TLS configuration, bounded retries, no header logging, and proper handling of 401/403/503. `allow_redirects=False` is a defensive policy in the example to prevent credentials from unintentionally following redirects; when an application needs redirects, it must control hosts and not send secrets to untrusted origins.

**Never print the full request object to logs** if it contains the `Authorization` header. Do not include tokens in exception text, analytics events, URL monitors, or snapshot tests.

## 14. Safe Operations at Ingress and Observability Systems

When tokens have ever been sent via query, the risk lies not only in application code but also in **already-stored data**. Operations teams must review points capable of recording request URLs:

| Layer | Action needed | Operational docs should define |
| --- | --- | --- |
| **Reverse proxy/CDN/WAF** | Do not record sensitive queries verbatim; configure filtering for token names and encoding variants | Log config, access permissions, retention |
| **API gateway** | Reject query credentials, check duplicate Authorization; disallow bypass | Policy applied across all routes and versions |
| **Application logs** | Log only path, route template, status, and correlation ID | Redaction rules, log injection prevention |
| **APM/tracing** | Strip query values and Authorization headers from spans/tags | Sampling, filtering at source and collector |
| **Analytics/error reporting** | Do not send raw `location.href` or token-bearing URLs | Scrubbing rules, forbidden data list |
| **Backup/DLQ/exports** | Inspect old log copies and read permissions | Retention, controlled deletion, incident investigation |
| **Test fixtures** | Never use real tokens in URLs or snapshots | Dummy credential sets and secret scanning checks |

**Crucial distinction:** if application middleware rejects query tokens yet the proxy's access log recorded the URL **before the request reached middleware**, the leakage vulnerability still exists. Therefore, **redact at the earliest collection point possible** and test across layers.

Useful metrics can include:

- `rejected_bearer_query_requests_total` by route and environment (without attaching token value).
- `duplicate_token_transport_requests_total` to detect clients sending both header and query.
- `introspection_requests_total`, `active: false` ratio, and cache hit/miss (without attaching token to labels).
- `oauth_token_leakage_incidents_total`, time to detect/revoke tokens, and number of processed data points.

Never use full request URLs, raw bearer tokens, client secrets, or sensitive subject IDs as **metric labels**.

## 15. When a Token Has Accidentally Entered a URL: Incident Response

If a **real token** is found in a URL, treat it as **potential credential exposure**, not merely a formatting bug:

1. **Stop further spread:** fix the client/integration to send headers, block credential-bearing URLs, disable debug logging or dangerous collection rules. Avoid pasting token-bearing URLs into tickets or chat.
2. **Determine impact scope:** timeframe, routes, token family/client/issuer, and data sources that captured the query (gateway, CDN, WAF, APM, browser). Handle using protected identifiers only; **do not pass raw tokens around the investigation team**.
3. **Revoke potentially exposed access tokens**, using the appropriate AS endpoint/mechanism. With opaque tokens, introspection after revocation normally returns `active: false`.
4. **Assess RS cache:** if the RS caches `active: true`, revocation at the AS may not block every request immediately. Apply invalidation, short TTLs, or online-checking policy for sensitive situations.
5. **Review refresh tokens/other credentials:** revoke only per risk scope and policy; access token leakage **does not automatically prove** the refresh token was also leaked.
6. **Investigate possible replay:** correlate audits via correlation ID, controlled fingerprint, source/route, and time; do not treat IP or user-agent as absolute proof of identity.
7. **Clean data copies:** logs, backups, exports, dashboards, errors sent to third parties, and access history; prioritize **revoking credentials first**, as not every URL copy can be guaranteed to vanish.
8. **Prevent recurrence:** add negative tests, SDK policies, code review lint/checks, and regular log redaction audits.

If a user has shared a URL, merely removing the link from the UI **does not guarantee copies are gone**. Revoking the token remains the decisive step to stop replay once the RS sees the new state.

## 16. Anti-Query-Token Test Matrix

Tests must traverse **ingress/proxy, gateway, and RS**, not just a query-parsing function:

| Scenario | Expectation |
| --- | --- |
| GET `/orders?access_token=T1` | Reject query credential, do not call introspection with this value |
| GET `/orders?page=1&access_token=T1` | Reject even when token is not first parameter |
| GET `/orders?access%5Ftoken=T1` | Reject after parameter name is decoded per policy |
| GET `/orders?access_token=` | Reject; empty token is still a forbidden credential transport |
| GET `/orders?access_token=T1&access_token=T2` | Reject, do not pick first/last value |
| GET with `Authorization: Bearer T1` **and** query `access_token=T2` | `400 invalid_request`, do not pick credential |
| GET with `Authorization: Bearer T1`, query only has `page=1` | Passes transport step, continues token verification |
| GET without Bearer header, query has no token | `401` Bearer challenge |
| Valid Bearer header but token revoked/expired | `401 invalid_token` after verification |
| Active Bearer header but wrong audience | Reject, typically `401 invalid_token` |
| Active/right-audience Bearer header but missing scope | `403 insufficient_scope` |
| Right-scope Bearer header but object belongs to another tenant | Reject per data permissions |
| Introspection timeout, no unexpired verification cache | Do not grant access; may return `503` |
| Proxy logs before middleware | Tests show **no raw token/query** in logs |
| APM/error dashboard receives failed request | Does not record raw URL containing bearer credential |
| HTTP SDK auto-redirects | Does not forward Authorization header to another origin |
| Token-bearing link bookmarked or previewed by user | Design never emits such URLs; if found, follow credential leak procedure |
| Token T1 revoked while RS still has active cache | Verify revocation lag per TTL/invalidation |
| API has internal call path bypassing gateway | Backend still enforces token transport and authorization |

### Deliberate Data Leakage Testing

Use a **test-only dummy token** and a canary string that is not a production credential, sent in a rejected test request. Then search for that string in access logs, APM, error trackers, test browser/analytics, and audit records **per authorized security testing procedures**. If found, fix **redaction or strip all sensitive queries at the collection layer**. Never test with real tokens.

## 17. Migration Plan for a System Currently Using Query Tokens

For a legacy application that cannot change all at once, remove the anti-pattern sequentially:

1. **Inventory** routes and SDKs generating `?access_token=...` via source analysis, API contracts, and **scrubbed** telemetry; do not create new logs containing tokens to inventory.
2. **Add the proper transport** `Authorization: Bearer` on clients and ensure RS/ingress accepts headers per RFC 6750.
3. **Fix proxy infrastructure** to preserve headers over trusted channels; handle CORS, WebSocket/SSE, downloads, or browser integrations with architectures that avoid putting OAuth access tokens in URLs.
4. **Enforce query token blocking at gateway/RS**, returning clear, consistent errors; set a rollout schedule for legacy clients, without keeping query tokens as a long-term target.
5. **Deploy cross-layer redaction** before and during rollout. Verify proxies, CDNs, APM, audits, log backups, and tracing.
6. **Revoke exposed tokens if needed** after assessing risk and cache/invalidation constraints; track rejected request rates without putting raw tokens in metrics.
7. **Lock down policy** with integration/negative tests so no new client can reintroduce access tokens into queries.

During migration, **do not claim a client still sending tokens via URI query complies with RFC 9700**. Supporting legacy is a short-term risk management decision, not an exception recommended by current security standards.

## 18. Pre-Deployment Checklist and Self-Check Questions

**Pre-deployment checklist:**

- Clients **never** transmit OAuth access tokens in URI query parameters per RFC 9700.
- Clients send Bearer tokens in the **Authorization header over HTTPS** to the right trusted RS/endpoint; headers are redacted in logs.
- The RS supports Bearer headers and does not use client-asserted query/body values as permission sources without a permitted API contract.
- If a request has both a header and `access_token` in query, the RS rejects it, **never picking one token arbitrarily**.
- Gateways, reverse proxies, CDNs, WAFs, APM, telemetry, and browser integrations **do not record raw URLs with bearer secrets**.
- If protected downloads, SSE, WebSockets, or link sharing are needed, appropriate authentication designs exist **without reusing OAuth access tokens in URLs**.
- The RS verifies opaque tokens using protected introspection or an unexpired verification cache; checks `active`, audience, scope, lifetime, and resource permissions.
- Revoked/expired tokens are rejected once the RS has sufficiently fresh validity state; cache lag is clearly bounded.
- AS outages are never turned into `active: true` or default permission; timeouts/retries/backoff/circuit breakers and distinct dependency errors are present.
- When a token is detected in a URL, procedures exist for **credential revocation, cache inspection, and log copy investigation**.
- Negative tests cover query tokens, two credential sources, query encoding, proxy logs, redirects, and token replay.

**Self-check questions:**

1. How did RFC 6750 section 2.3 previously describe URI query tokens, and what new requirement does RFC 9700 section 4.3.2 establish?
2. Why is `https://api.example.test/orders?access_token=T1` still dangerous even when transport uses TLS?
3. Why cannot opaque tokens be considered "safe when leaked in URLs" simply because clients cannot read scope/audience from the string?
4. If a request contains both a Bearer header and a query `access_token`, which token should the RS choose?
5. Do Cache-Control and Referrer-Policy remove tokens from proxy access logs and browser history?
6. Distinguish `access_token` in an API query from the `token` parameter in the **introspection body** of RFC 7662.
7. When needing to protect WebSocket/SSE streams or file download links, what architectural options avoid putting OAuth bearer access tokens into URLs?
8. Why must the RS still check audience, scope, lifetime, and record permissions even after clients switch tokens from query to header?
9. When a bearer token is discovered in logs, in what priority order should the token, introspection cache, and log copies be handled?

**Takeaway:** tokens in query parameters are a **URL bearer credential leakage risk**. RFC 6750 previously noted this mechanism while discouraging it; **RFC 9700 now requires clients not to use it**. Put access tokens in `Authorization: Bearer` over HTTPS, block query transport, protect logs/traces, and design special integrations without reusing OAuth tokens in URLs. With opaque tokens, the RS must still verify introspection, audience, scope, expiry/revocation, cache, and data permissions; no step replaces another.

**Standard reference documents:**

- **RFC 6750**, sections 2.1–2.3, 3.1, and 5 — *The OAuth 2.0 Authorization Framework: Bearer Token Usage*: https://www.rfc-editor.org/rfc/rfc6750.html
- **RFC 9700**, section 4.3.2 — *Best Current Practice for OAuth 2.0 Security* (updating RFC 6750): https://www.rfc-editor.org/rfc/rfc9700.html
- **RFC 7662** — *OAuth 2.0 Token Introspection*: https://www.rfc-editor.org/rfc/rfc7662.html
- **RFC 7009** — *OAuth 2.0 Token Revocation*: https://www.rfc-editor.org/rfc/rfc7009.html
- **RFC 8707** — *Resource Indicators for OAuth 2.0*: https://www.rfc-editor.org/rfc/rfc8707.html
