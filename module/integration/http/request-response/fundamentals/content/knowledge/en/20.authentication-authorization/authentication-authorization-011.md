# Avoiding credentials in URLs, logs, and error responses

A functionally working API can still leak credentials solely because of how it constructs URLs, writes logs, or returns errors. For example:

```http
GET /v1/orders/812?access_token=<SECRET_ACCESS_TOKEN> HTTP/1.1
Host: api.example.test
Accept: application/json

```

If a server accepts this pattern, the URL can end up in **browser history, access logs, proxy logs, APM traces, analytics systems, screenshots, or shared links**. Even when the request runs over HTTPS, the secret gets persisted outside the network connection.

Another flaw is logging the entire request upon authentication failure:

```text
2026-11-29T10:00:00Z WARN failed auth:
GET /v1/orders/812?api_key=<SECRET_KEY>
Authorization: Bearer <SECRET_ACCESS_TOKEN>
Cookie: __Host-session=<SECRET_SESSION_ID>
```

Or returning a response containing the verbatim token:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json

{
  "title": "Unauthorized",
  "detail": "Token <SECRET_ACCESS_TOKEN> expired",
  "status": 401
}
```

**All three cases are unsafe.** Someone authorized to view URLs, logs, or error bodies might not be authorized to exercise that credential. Values like API keys, Bearer tokens, session IDs, refresh tokens, passwords, or OAuth authorization codes must be treated as sensitive access-granting data.

The lesson **“Avoiding credentials in URLs, logs, and error responses”** belongs to the **Authentication and Authorization** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Within the module scope, it follows the **HTTP request–response journey across URL, method, status, headers, body, protocol versions, and connections**, explaining how caching, redirects, content negotiation, gateways, and transport errors affect credential protection.

All `example.test` hostnames, IDs, tokens, keys, and passwords in this lesson are **hypothetical placeholders**; never use real credentials in examples or screenshots.

> **Central principle:** **Never put secrets in URLs**, unless a protocol/contract requires a temporary value with specific mitigations; **never write secrets into logs or traces**; **never reflect secrets back in error messages**. Moving secrets to headers/bodies closes several URL leak channels yet **does not automatically keep secrets safe** if headers/bodies still get logged or forwarded to the wrong destination.

## 1. Which “credentials” need protection?

In HTTP, credentials are values accepted by a party to identify, authorize, or bind sessions. Not every value is alike, yet many **can be reused** if captured by someone else.

| Data type | Example form | Required protection / risk |
|---|---|---|
| **Bearer access token** | `Authorization: Bearer <TOKEN>` | Holder can replay within token scope unless sender-constrained |
| **Refresh token** | Value exchanged at OAuth token endpoint | Can mint new access tokens; often longer-lived/privileged |
| **API key** | `X-API-Key: <KEY>` per API contract | Can represent project/service and granted quotas/permissions |
| **Session ID / session cookie** | `Cookie: __Host-session=<SID>` | Can hijack session while active |
| **Passwords / Basic credentials** | `Authorization: Basic <BASE64>` | Base64 is encoding, **not encrypting** passwords |
| **Proxy credentials** | `Proxy-Authorization: Basic <...>` | Can grant forward proxy access |
| **OAuth authorization code** | `/callback?code=<CODE>` | Temporary value exchanged for tokens; needs protection and transaction binding |
| **One-time reset / verification token** | `/reset?token=<RESET_TOKEN>` | Can allow password reset / action confirmation |
| **Signed / pre-signed URL** | `...?X-Signature=<SIGNATURE>` | The URL itself acts as a **bearer capability** for a resource within a time/scope window |
| **OTP codes, recovery codes, mTLS private keys** | Secret values or files | Must never be exposed in logs/error responses |
| **CSRF token** | Session-bound field/header | Should not be arbitrarily logged; does not replace authentication |

### 1.1. “Signed token” does not mean secret contents

A JWT using JWS Compact Serialization typically consists of:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

The payload is **readable** after Base64URL decoding even with a valid signature; signatures verify integrity/provenance under a trust model, **not encrypt the payload**. Therefore:

- Never put passwords, API keys, or unnecessary private info in JWT claims.
- Never assume a signed JWT is safe to log verbatim.
- Never trust JWT data merely because it decodes; verifiers still check signature, issuer, audience, timestamps, token type/purpose, and authorization policies.

### 1.2. Hashes of secrets can still be sensitive data

Replacing a secret with `SHA256(secret)` is not always safe. With **low-entropy tokens**, hashes can be dictionary-cracked; with stable fingerprints, logs can link a principal's activity long-term. For correlation, prefer **random request IDs**, server-issued safe key IDs, or **HMAC fingerprints** with managed private keys, access control, and retention limits.

Never treat masking a few trailing characters as sufficient: `Bearer abc...xyz` can still reveal structure, account identifiers, or aid leakage via another channel. **Best practice is logging no credential values at all.**

### 1.3. Fields that must not be treated as proof of permission

User IDs, emails, or tenant IDs in URLs **are not credentials** themselves, yet can still be **personal/sensitive data**. A request:

```http
GET /v1/users/123/orders HTTP/1.1
Authorization: Bearer <ACCESS_TOKEN>

```

still requires owner/tenant/permission checks, never relying on `123` appearing in the path. When logging routes, prefer templates like `/v1/users/{userId}/orders` over URLs carrying concrete IDs if information exposure is a concern.

## 2. Dissecting URLs: where secrets leak

A URI/URL can have:

```text
https://user:password@api.example.test:443/v1/orders/812?token=<TOKEN>#section
\____/ \____________/ \______________/\__/ \____________/\___________/\_____/
scheme    userinfo      host           port      path         query      fragment
```

This is a **risk illustration**, not a URL to use.

### 2.1. Query strings: the most common mistake

**Avoid:**

```http
GET /v1/orders/812?api_key=<SECRET_API_KEY>&access_token=<TOKEN> HTTP/1.1
Host: api.example.test

```

Queries get saved alongside URIs in access logs, browser history, analytics, and cache keys. Running over HTTPS **does not erase** copies at clients/proxies/servers.

**Prefer per API contract:**

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

For custom API key headers, it might be:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
X-API-Key: <SECRET_API_KEY>

```

**There is no universal standard forcing every API key to use `X-API-Key`**; the exact header follows the API contract. What matters is **never putting secrets into URLs** for typing convenience.

### 2.2. Path segments are also URLs

Another shortcut:

```http
GET /v1/session/<SECRET_SESSION_ID>/profile HTTP/1.1
Host: api.example.test

```

Paths also appear in route/access logs, metrics, tracing, browser history, and link previews. Moving a secret from query to path **does not make it safe**.

For ordinary identifiers like `orderId`, paths are valid resource identifiers, though privacy and authorization still apply. For **session IDs, passwords, refresh tokens, and API keys**, keep them out of paths.

### 2.3. Userinfo in URLs is especially leak-prone

**Avoid:**

```text
https://alice:<PASSWORD>@api.example.test/v1/orders/812
```

Userinfo gets recorded in browser history, shell history, process arguments, logs, HTTP client errors, or exposed when URLs are shared. Some clients strip/restrict userinfo or convert it to Basic headers; **never depend on a library hiding it in one context**.

If an API uses Basic authentication per contract, use the supported HTTP authentication mechanism **over verified TLS**, paired with secret management and log redaction; never hard-code passwords in URLs.

### 2.4. Fragments are not sent in HTTP requests, yet still carry risk

```text
https://app.example.test/callback#access_token=<TOKEN>
```

Normally **URI fragments do not appear in the HTTP request-target sent to the server**, so initial origin access logs do not capture fragments like queries. However, fragments:

- Appear in the **browser address bar/history**.
- Are readable by **page JavaScript** via `location.hash`.
- Can leak via XSS, extensions, screenshots, analytics, or frontend forwarding code.
- Appear in copied/shared links.

Thus **“put the token in `#fragment` to avoid server logs” is not a general solution**. Modern browser OAuth/OIDC flows prefer **Authorization Code + PKCE** per current security profiles instead of designing fragment-delivered tokens.

### 2.5. URLs in QR codes, emails, notifications, and screenshots

A link carrying a reset token or signed URL can leak even without an HTTP request:

- Publicly printed QR codes.
- Forwarded emails or compromised inboxes.
- Browser screenshots.
- Links copy/pasted into chats, support tickets, or analytics tools.
- Link-preview bots automatically fetching URLs.
- Clipboard contents and bookmark/history managers.

**Switching POST to GET or vice versa does not fix leaks caused by distributed URLs**; redesign how values are issued, scoped, and expired.

### 2.6. Non-secret query parameters still need limits

Queries suit **filters, pagination, and non-sensitive search keywords**:

```http
GET /v1/orders?status=PAID&page=2&size=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

However, search terms can contain health, financial, or personal info, so **never assume all query parameters are safe to log verbatim**. Even when not authentication secrets, query data requires privacy and retention policies.

## 3. Why do URLs leak even over HTTPS?

**HTTPS/TLS** protects request and response payloads across **properly verified encrypted connection hops**. It does not stop components from recording URIs after decryption at endpoints.

### 3.1. Places URLs commonly appear

```mermaid
flowchart TD
    A["Browser / Mobile / CLI"] --> B["History, address bar, clipboard, crash reports"]
    A --> C["HTTP request URL"]
    C --> D["Forward proxy / VPN / egress"]
    D --> E["CDN / WAF / API Gateway"]
    E --> F["Origin application"]
    F --> G["Service / Data store"]
    E --> H["Access logs / APM / tracing / analytics"]
    F --> I["Application logs / exceptions / metrics"]
    B --> J["Screenshots / tickets / link sharing"]
    H --> K["Log storage / SIEM / exports"]
    I --> K
```

Not every component sees the **full URL** in every setup. For example, a forward proxy **merely forwarding an HTTPS CONNECT tunnel** normally sees only destination hostname/port in CONNECT, not path/query inside TLS to the origin unless TLS interception runs. By contrast, **CDNs/reverse proxies/origins terminating TLS** normally see the decrypted request-target.

### 3.2. Access logs typically record the request target

A hypothetical access log line:

```text
2026-11-29T10:00:00Z 203.0.113.17 "GET /v1/orders/812?api_key=<SECRET> HTTP/1.1" 200 821
```

Log formats recording “request line” or “full URL” store queries verbatim, copying credentials into log storage, backups, SIEMs, dashboards, and support exports.

**Primary fix:** stop passing secrets in URLs altogether. Add **allowlisted log fields** and gateway/app redaction in case legacy clients or attackers still send sensitive queries.

### 3.3. Browser history, bookmarks, and link sharing

Browsers save URLs during navigation, history, bookmarks, and autocomplete. A token-bearing link pasted into email/chat can be visited by **other people or preview bots**.

Calling `history.replaceState` to scrub queries after callback **reduces exposure in history/address bars**, yet **does not erase** copies already written by servers/proxies/logs, nor replace PKCE/state/one-time code controls.

### 3.4. Referer: not only a cross-origin concern

When a page navigates or loads subresources, browsers can send:

```http
Referer: https://app.example.test/reset?token=<RESET_TOKEN>
```

That illustrates risk under certain referrer policies/behaviors, **not a guarantee browsers always send full queries**. Modern defaults typically trim cross-origin info (e.g., origin only), yet **same-origin requests** or permissive configs can still transmit full URLs.

Mitigations:

- Avoid generating documents with secrets in URLs whenever avoidable.
- Apply an appropriate `Referrer-Policy`, such as `no-referrer` on sensitive pages.
- Avoid third-party scripts/assets on pages handling sensitive tokens.
- After handling a temporary code/token, **navigate to a clean URL**.
- Never treat referrer policy as a guarantee links cannot leak.

### 3.5. Cache keys and URLs

A CDN/reverse proxy may include queries in cache keys and log URLs in metrics. Credentials in queries both risk **leaking secrets** and can:

- Fragment caches into useless entries for the same resource.
- Accidentally surface inside cache diagnostics.
- Trigger broken caching policies if queries are stripped/normalized improperly.

Never “fix” this by blindly dropping query params from cache keys on private responses; that can **mix data across principals**. Fix the credential transport and enforce cache isolation for authorized data.

### 3.6. Redirects and URIs crossing origins

A response:

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect?token=<SECRET>
Content-Length: 0

```

can **carry secrets inside URLs** to another origin. Beyond queries, HTTP clients can also forward `Authorization` across redirects unless libraries/configs block it.

Check **scheme, hostname, port, audience, and credential-forwarding policies**; for sensitive APIs, disable auto-follow redirects to inspect each hop. **Never append tokens to `Location`** merely to avoid passing headers.

## 4. Important exceptions: OAuth callbacks, reset links, and signed URLs

Certain protocols **genuinely place a capability-granting value in a URL**. You cannot fix that with “ban all secret codes in queries” if it breaks the protocol. Understand **why the exception exists, its lifetime, and mandatory mitigations**.

### 4.1. Authorization Code Flow returns codes in callbacks

After user authentication and authorization server processing, the browser can be redirected:

```http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?code=<AUTHORIZATION_CODE>&state=<RANDOM_STATE>
Cache-Control: no-store
Content-Length: 0

```

This is a **construct used by the OAuth 2.0 Authorization Code Flow**, not advice to replace access tokens with codes on every request. An authorization code:

- Is issued to a registered client and matching redirect URI.
- Is **short-lived** and **single-use for token exchange** per contract.
- Must be bound to client `state`/transaction.
- Under Authorization Code + PKCE, the token endpoint verifies **`code_verifier`** against `code_challenge`.
- **Is not an access token** and is never sent to resource APIs.

Because the code sits in the callback URL, guard especially against **raw query logging, open redirects, third-party scripts, referrer leaks, link copying, and browser history** on the callback page.

### 4.2. Handling callbacks safely

A web-app backend can:

1. Receive `GET /callback?code=...&state=...` over HTTPS.
2. Verify `state` matches the authorization transaction and expected issuer.
3. Exchange the code once at the token endpoint with PKCE/client auth and redirect URI per flow.
4. Verify the ID token when using OIDC.
5. Establish an application session per policy.
6. Return **`303 See Other`** redirecting the browser to a code-free URL:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
Referrer-Policy: no-referrer
Set-Cookie: __Host-session=<SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Length: 0

```

**Cleaning the URL in the browser afterward is not enough** if reverse proxies already logged `/callback?code=...` verbatim. Protect **every logging layer**.

### 4.3. Never mix authorization codes with access tokens

An access token calling Orders API belongs in the proper place:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

Avoid:

```http
GET /v1/orders/812?code=<AUTHORIZATION_CODE> HTTP/1.1
Host: api.example.test

```

Authorization codes belong to **token exchange at the authorization server**, while access tokens target an **audience-matched resource server**. OIDC ID tokens are likewise not API access tokens just for being JWTs.

### 4.4. Password reset links and email verification links

Many apps email single-use links:

```text
https://app.example.test/reset-password?token=<ONE_TIME_RESET_TOKEN>
```

If design requires a link:

- Tokens must be **unpredictably random**, short-lived, and **single-use**.
- Bind tokens server-side to explicit purpose, account, and state.
- Never put passwords or session cookies in URLs.
- Serve the landing page over HTTPS with restrictive `Referrer-Policy`, avoiding third-party resources before consuming/clearing the token.
- After confirming/changing the password, remove the token from the URL by redirecting to a clean page.
- **A GET opening the page must not execute irreversible sensitive actions**, because link scanners/prefetchers automatically fetch URLs.
- Never reflect the token in server errors, logs, or support emails.

Putting reset tokens in queries carries risk yet is an established pattern; treat it as a **temporary bearer capability**, never an ordinary query parameter.

### 4.5. Signed/pre-signed URLs for resource downloads

Object storage can issue a signed URL:

```text
https://files.example.test/download/812?expires=<TIME>&signature=<SIGNED_CAPABILITY>
```

Unlike Bearer headers, **the entire URL acts as a capability granting object access**. Anyone holding the link can access it within the granted scope/window depending on the system.

Mitigate risk by:

1. Scoping strictly to **minimum resource/method/permissions**.
2. Using **short expiry**, and one-time tokens or nonces if supported.
3. Enforcing HTTPS/TLS and limiting redirects.
4. Never logging raw signed URLs in logs, tickets, analytics, or referrers.
5. Considering revocation, download auditing, and body protection.
6. Never assuming URL expiration deletes copies already downloaded.

**Signed URLs are an intentional exception**, not permission for arbitrary APIs to accept `?api_key=...` or `?access_token=...`.

### 4.6. Are OAuth state and nonce secrets?

`state` is an unpredictable value binding an authorization transaction; `nonce` is used in OIDC to bind authentication responses when required by flow or sent by the client. They **are not access tokens** yet hold security significance, so avoid logging them carelessly.

Do not assume all callback query parameters are public; apply **route-specific redaction** for `code`, `state`, and any `id_token`/`access_token` that legacy flows or response modes might put in URIs.

## 5. Choosing where to send credentials: headers, cookies, bodies, and their specific risks

**Keeping credentials out of URLs** is vital yet **not sufficient**. Headers and bodies also leak when protocols, endpoints, TLS, or logging are misdesigned.

### 5.1. Bearer access tokens in `Authorization`

Per OAuth 2.0 Bearer Token Usage (RFC 6750), the recommended channel for resource requests is the header:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

Compared to URLs, the token **stays out of the request-target**, avoiding many URL leak paths. Still:

- Access logs/HTTP traces **can** be configured to record headers.
- TLS-terminating proxies or CDNs see headers.
- Application debug logs can dump request headers.
- Misconfigured redirects can forward headers to out-of-scope origins.
- Stolen pure Bearer tokens can still be replayed while unexpired/unrevoked.

Verify TLS, origin/audience, secret storage, redaction, and authorization policies.

### 5.2. API keys in contract-defined headers

```http
GET /v1/usage HTTP/1.1
Host: api.example.test
X-API-Key: <PROJECT_API_KEY>

```

This is only a **provider-specific example**. Another API might use `Authorization: ApiKey ...` or a custom scheme. Never assume a header name is universal. Keys often bind to projects/services without proving an end user logged in.

**Never hard-code secret API keys in frontend JavaScript**: anyone can inspect source/network traffic, even when placed in headers instead of queries. If an API explicitly issues public project keys, never treat them as secrets authorizing private data access.

### 5.3. Session cookies via `Cookie` and `Set-Cookie`

A server can set:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0

```

Browsers subsequently send:

```http
GET /v1/account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=<SESSION_ID>

```

Session cookies are also credentials. **Neither `Cookie` nor `Set-Cookie` must ever be logged verbatim**, because `Set-Cookie` reveals newly issued session IDs.

Cookie attributes address distinct risks:

- **`Secure`** restricts cookies to secure connections per browser cookie policy.
- **`HttpOnly`** restricts JavaScript from reading cookies directly.
- **`SameSite`** helps govern certain cross-site situations.
- **`Path=/`**, omitting `Domain`, and `__Host-` narrow scope where supported.

**`HttpOnly` does not prevent CSRF** because browsers still attach cookies per policy. CSRF tokens/Origin checks and authorization remain distinct responsibilities.

### 5.4. Usernames/passwords in login request bodies

A login endpoint may accept:

```http
POST /login HTTP/1.1
Host: app.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

username=alice&password=<USER_PASSWORD>
```

This is a form-urlencoded body rather than a URL query. It avoids request-target leaks, yet **is safe only when using HTTPS and the server does not log request bodies**. Never use GET to pass passwords in queries.

Servers still need brute-force defense, rate limiting, password hashing at rest, session management, and safe login error handling—no single HTTP method solves all of that.

### 5.5. OAuth refresh tokens at the token endpoint

An OAuth token endpoint per contract may accept:

```http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>&client_id=web-app
```

Refresh tokens **must not** be sent to Orders API as Bearer access tokens, sent for proxy authentication, or placed in URL queries. Token endpoints may require additional client authentication depending on client type; the snippet illustrates transport only, not the complete flow.

Protect bodies at gateways/APM/tracing and mark new token responses with `Cache-Control: no-store` alongside secret management.

### 5.6. Do not conclude “POST = completely safe”

An HTTPS POST can still leak credentials when:

- Proxies log request bodies.
- Frameworks log request payloads at `DEBUG` level.
- Exception dumps serialize objects containing passwords/tokens.
- APM captures full requests/responses.
- CI pipelines print stdout/stderr and retain artifacts long-term.
- Clients send bodies to the wrong origin via redirects.

**The POST method only separates request bodies from URLs**; it is neither encryption nor log redaction.

### 5.7. Proxy credentials use a separate header pair

If a forward proxy demands:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

```

the credential reply belongs in:

```http
Proxy-Authorization: Basic <PROXY_USER_PASSWORD_BASE64>
```

**Never copy origin Bearer tokens into `Proxy-Authorization`** or log this header into access logs. Notably, a plaintext HTTP proxy can observe Basic credentials before a TLS tunnel to an HTTPS origin opens. Origin HTTPS **does not automatically protect the client–proxy hop**.

## 6. Designing safe-by-default logging

An HTTP system may produce access logs, application logs, error logs, audit trails, metrics, distributed traces, exception dumps, and debug captures. **Each observability stream is a separate copy with its own retention and access controls.**

### 6.1. Prefer allowlists over dumping raw requests

**Avoid:**

```text
log.info("HTTP request: " + request);
log.debug("all headers: " + request.headers());
log.warn("Auth failed for URL: " + request.url());
log.error("Request body: " + request.body());
```

These examples are **pseudocode**, not standard Java APIs. Depending on framework, `toString()` on requests or headers can serialize URIs, Cookies, Authorization, and bodies.

**Prefer allowlisted event schemas:**

```json
{
  "event": "http_auth_denied",
  "requestId": "req-8f0d2a",
  "route": "GET /v1/orders/{orderId}",
  "authScheme": "Bearer",
  "authResult": "invalid_token",
  "status": 401,
  "service": "orders-api",
  "durationMs": 17
}
```

This is an illustrative log. It **contains no tokens, session IDs, passwords, raw queries, raw request headers, or payloads**.

### 6.2. Route templates instead of full URLs

Instead of:

```text
method=GET url=https://api.example.test/v1/users/123/orders?token=<SECRET>
```

log:

```text
method=GET route=/v1/users/{userId}/orders status=401 requestId=req-8f0d2a
```

Route templates both curb ID/query leaks and prevent **cardinality explosion** in metrics. For unmatched routes, log **a sentinel** like `route=unmatched` or a bounded normalized placeholder rather than dumping arbitrary raw paths.

### 6.3. Fields to exclude by default

**Minimum list** (extend per system):

| Source | Values to strip from logs/traces |
|---|---|
| HTTP request headers | `Authorization`, `Proxy-Authorization`, `Cookie`, `X-API-Key`, custom auth headers |
| HTTP response headers | `Set-Cookie`, token headers, credential-bearing `Location` |
| Query parameters | `access_token`, `api_key`, `token`, `code`, `state`, `signature`, `password`, reset/verification tokens |
| Request bodies | `password`, `client_secret`, `refresh_token`, `code_verifier`, OTPs, recovery codes |
| Response bodies | `access_token`, `refresh_token`, `id_token`, sensitive PII, errors with debug values |
| Exceptions | Raw headers, HTTP client request objects, token endpoint payloads, signed URLs |
| Traces/APM baggage | Credentials, full raw URIs, user secrets, session state |
| CLI/CI output | cURL verbose/traces, environment secrets, token JSON, exit logs |

Never assume stripping only exact `Authorization` suffices: custom schemes/fields, cookies, and JSON bodies also carry credentials.

### 6.4. Header names are case-insensitive

HTTP field names are case-insensitive. Secret redactors must recognize:

```text
Authorization
authorization
AUTHORIZATION
aUtHoRiZaTiOn
```

as the exact same field. For query parameters, apps often see variants like `api-key`, `apikey`, `apiKey`, `accessToken`, etc.; policies should canonicalize names per contract and test variants.

### 6.5. Redact before data leaves the process

Priority order:

1. **Do not collect** sensitive data unless necessary.
2. **Allowlist** fields permitted for logging.
3. **Redact/mask before exporting** to loggers, collectors, or APM SDKs.
4. Enforce **access control and retention** in log storage.
5. Scan with leak detectors/tests, with remediation steps when rules miss something.

**Relying solely on regex at the end of a pipeline breaks easily** under encoding, nested JSON, custom field names, URL-encoding, or multiline payloads. Redaction at the source remains primary.

### 6.6. Sanitization also protects against log injection

An attacker can inject CRLF or control characters into logged inputs to **forge log lines**:

```text
input = "bad-user\r\n2026-11-29 INFO login_success admin"
```

Structured logging and escaping/sanitization prevent format tampering. Yet **escaping does not make a secret public-safe**: an escaped token is still a token. Strip or mask values via allowlists.

## 7. Multi-layer logging: proxies, gateways, apps, APM, and audits

Changing the application logger alone fails if a CDN or gateway still logs full URLs. **Every layer has its own logging configuration.**

### 7.1. Diagram of copies that can be created

```mermaid
flowchart LR
    C["Client"] --> P["Forward Proxy"]
    P --> G["CDN / WAF / API Gateway"]
    G --> A["Application"]
    A --> D["Data / Downstream"]
    P --> PL["Proxy access log"]
    G --> GL["Gateway access log"]
    A --> AL["App structured log"]
    A --> AP["APM / Tracing"]
    D --> DL["Downstream logs"]
    PL --> S["SIEM / Log archive"]
    GL --> S
    AL --> S
    AP --> S
    DL --> S
```

To protect secrets:

- **Forward proxy:** never log `Proxy-Authorization`; for normal CONNECT, record only permitted destination metadata.
- **Gateway/WAF:** restrict query/header/body capture, especially `Authorization`, `Cookie`, `Set-Cookie`, and token-bearing `Location`.
- **Application:** log route templates, statuses, request IDs, and policy decisions rather than whole request objects.
- **APM:** configure URL sanitization, HTTP header filters, span attributes, exception capture, and sampling.
- **Downstream:** never echo upstream credentials into logs or event payloads.
- **Storage:** RBAC, encryption at rest, retention, auditing who reads/exports logs, avoiding copies into weakly protected systems.

### 7.2. Debug mode is not a security exemption

In production, turning on `TRACE` for an HTTP client to investigate a 401 can expose:

```text
Authorization: Bearer <ACCESS_TOKEN>
Cookie: __Host-session=<SESSION_ID>
POST /token
grant_type=refresh_token&refresh_token=<REFRESH_TOKEN>
```

Never enable “log all headers/bodies for 10 minutes” unless redaction is verified across the pipeline. Even a short window suffices to copy live tokens; backups or exports can persist far longer.

Emit **safe diagnostic events**: auth scheme, status, allowed challenge error code, safe issuer alias, route template, timestamp, and request ID. Avoid logging raw `WWW-Authenticate` if challenges from untrusted systems could carry sensitive values.

### 7.3. Error tracking/exceptions can inadvertently serialize requests

A logged exception:

```text
HttpRequestException:
  request.url = https://api.example.test/orders?token=<TOKEN>
  request.headers.Authorization = Bearer <TOKEN>
  response.body = {"message":"Bad token <TOKEN>"}
```

may be uploaded automatically to an error-tracking service. Use **safe exception messages**, configure sanitizers on HTTP integrations, and write tests proving secrets never reach event attachments/breadcrumbs.

A safer exception:

```text
error=UPSTREAM_AUTH_FAILURE route=GET_/v1/orders/{id}
upstreamStatus=401 requestId=req-8f0d2a
```

### 7.4. Audit logs need traceability without secrets

Audits may need:

- Events such as `token_issued`, `token_revoked`, `login_failed`, or `access_denied`.
- **Safe issuer IDs, client IDs/key IDs**, principal/tenant IDs scoped to audit access.
- Action/resource route or object ID when genuinely needed for investigation.
- Policy decision (ALLOW/DENY), status, and request ID.
- Timestamp and source IP per retention/privacy policy.

Audits **do not need raw access tokens, refresh tokens, session IDs, or passwords**. If correlating a token across requests is necessary, design a narrow internal token identifier rather than using the raw token as a correlation ID.

### 7.5. Logging after authentication failure demands extra care

Invalid or malicious credentials are **attacker-controlled input**. Login or API endpoints can receive abnormally long tokens, URL percent-encoded strings, control characters, and binary bytes. Dumping raw failing tokens lets attackers:

1. Cause **log injection** or break JSON.
2. Inflate log storage costs.
3. Inject other people's secrets into accessible logs.
4. Cause denial of service if log collectors saturate.
5. Trigger noisy false positives in secret scanners/alerts.

Bound parsed credential lengths, handle errors safely, log **normalized error codes**, and never reflect input values.

### 7.6. Testing redaction with dummy canaries

In sandboxes, use **unprivileged dummy strings** with an easily searchable prefix:

```text
FAKE-SECRET-CANARY-DO-NOT-USE-011
```

Send the dummy canary in potentially logged fields (query, `Authorization`, cookies, form bodies, test error responses). Then **inspect permitted logs/traces/test artifacts** to confirm the dummy string never appears. Never use real production tokens as “leak bait.”

Canaries must be isolated and clearly **invalid as real credentials**. Avoid injecting canaries into production queries unless authorized and controlled.

## 8. Error responses: give enough to fix it, never expose credentials

Clients need **actionable** errors without raw tokens or internal details. Good responses typically include:

- An appropriate **HTTP status**.
- An **authentication challenge** when required by HTTP semantics.
- A **stable error code** defined by the API or protocol standard.
- A **concise message that never echoes secrets**.
- A safe **request ID** or correlation reference.
- Appropriate **`Cache-Control`** for sensitive data.

### 8.1. 401 on missing or invalid tokens

Invalid Bearer token example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-8f0d2a

{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Unauthorized",
  "status": 401,
  "code": "AUTH_INVALID_TOKEN",
  "requestId": "req-8f0d2a"
}
```

Here `code` and `requestId` are **API-contract extension fields**, not mandatory RFC 9457 members. `status` inside Problem Details is advisory; clients handle the **actual received HTTP response status**.

Under the HTTP authentication framework, **a 401 response must carry at least one appropriate `WWW-Authenticate` challenge** (RFC 9110). Never omit the challenge and replace it with a JSON body containing “unauthorized.”

### 8.2. Never echo token values

**Avoid:**

```json
{
  "error": "invalid_token",
  "detail": "Bearer eyJhbGciOi... was rejected",
  "submittedAuthorization": "Bearer <ACCESS_TOKEN>",
  "expectedSignature": "<SIGNATURE_VALUE>"
}
```

**Prefer:**

```json
{
  "type": "https://api.example.test/problems/invalid-access-token",
  "title": "Unauthorized",
  "status": 401,
  "requestId": "req-8f0d2a"
}
```

Keep out of errors:

- Raw Bearer/access/refresh/ID tokens.
- Secrets used to sign JWTs, HMAC keys, or JWKS private keys.
- Raw cookies/session IDs or API keys.
- Passwords, OTPs, recovery codes, CSRF tokens.
- Full signed URLs or OAuth callback URIs containing codes/states.
- Request body contents of login/token exchanges.

### 8.3. Should errors say “token expired”?

An API may return `error="invalid_token"` per Bearer, while disclosing “expired” specifically is a **security/diagnostic contract** decision. Some clients need to tell whether refresh applies; others minimize verification details to give attackers less feedback.

**Public messages need not distinguish cryptographic failures, revoked tokens, wrong audiences, or unknown issuers.** Detailed causes can be recorded as **safe reason codes** inside access-controlled internal audits, never paired with raw credentials.

### 8.4. 403 insufficient permissions and information disclosure risks

Example:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope", scope="orders:write"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/permission-denied",
  "title": "Forbidden",
  "status": 403
}
```

Scope in `WWW-Authenticate` illustrates when an API opts to advertise the needed scope per Bearer contract; treat it as policy metadata and **avoid disclosing roles/tenants or other users' identities unnecessarily**.

Never return:

```json
{
  "detail": "Alice cannot view order 913 because the owner is Bob, email bob@example.test"
}
```

because the body reveals resource existence, ownership, and personal info. For out-of-scope objects, APIs can return **403 or 404 to conceal** per policy.

### 8.5. 404 masked resources

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Not Found","status":404}
```

404 can mean the resource does not exist or is intentionally concealed; clients must not deduce exact ownership from the error text. Servers **still must verify object-level permissions**, never using 404 as a “curtain” replacing authorization.

### 8.6. 407 Proxy Authentication Required

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0
Cache-Control: no-store

```

407 is a **forward proxy** challenge, not an origin access token. Never put proxy passwords in error bodies, forward `Proxy-Authorization` to the origin, or log raw Basic values. If a proxy uses plaintext HTTP, Basic is Base64-encoded **not encrypted**; protect the client–proxy hop.

### 8.7. 429 and 503 need not leak tokens or internal quotas

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"about:blank","title":"Too Many Requests","status":429}
```

Rate-limit errors can inform the client how long to wait without **disclosing full client IDs/tenants/billing plans/secret keys**. `503 Service Unavailable` may also carry `Retry-After`. Never attach raw `Authorization` in logs to “verify who exceeded quota.”

### 8.8. 500 and framework errors: never emit stack traces publicly

**Avoid:**

```http
HTTP/1.1 500 Internal Server Error
Content-Type: text/plain

java.lang.IllegalArgumentException: Invalid token <SECRET>
 at AuthFilter.parseToken(AuthFilter.java:91)
 Database URL: jdbc:...
 Environment: AUTH_SIGNING_SECRET=<SECRET>
```

**Prefer:**

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-39a61b

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Internal Server Error",
  "status": 500,
  "requestId": "req-39a61b"
}
```

Stack traces, source paths, SQL/connection strings, and secrets do not belong in public responses. **Even internal error logs must never log raw secrets**; retain exception types and request IDs in access-controlled logs.

### 8.9. Never return client secrets or access tokens in token endpoint errors

Token endpoints can return OAuth errors:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

Keep `refresh_token`, authorization codes, `code_verifier`, `client_secret`, and raw request bodies out of `error_description`/`error_uri`. Token-endpoint `invalid_grant` differs from resource-server Bearer challenge `invalid_token`; never mix the two contexts.

### 8.10. Content negotiation does not guarantee JSON errors

Client sends:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json

```

Yet a gateway might return an HTML error:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html

<html><body>Request denied</body></html>
```

Clients must inspect **actual received status + Content-Type** before parsing. Never dump HTML bodies to logs if they might echo sensitive request details or upstream data.

### 8.11. Statuses with no response content

`HEAD`, `204 No Content`, and `304 Not Modified` carry no response content by rule. Never “fix errors” by stuffing credentials into HEAD/204 bodies or parsing JSON from contentless responses.

`304` does not bypass authentication/authorization: **a matching ETag never allows serving another user's cached data**. Having no body does not remove credential-security requirements.

## 9. Java 11: an HTTP client that keeps tokens and sensitive URLs out of logs

The Java 11 example below illustrates a client sending a Bearer token per contract **while logging only route template, status, and a newly generated request ID**. It does not log raw URIs, headers, bodies, exception messages, or tokens. The code uses a hypothetical endpoint and issues no real access tokens.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class SafeLoggingHttpClient {
    private static final Logger LOG =
            Logger.getLogger(SafeLoggingHttpClient.class.getName());

    private static final String ROUTE =
            "GET /v1/orders/{orderId}";

    public static void main(String[] args) {
        String accessToken = System.getenv("ACCESS_TOKEN");
        if (accessToken == null || accessToken.isBlank()) {
            System.err.println("Missing test access token.");
            return;
        }

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Authorization", "Bearer " + accessToken)
                .header("Accept",
                        "application/json, application/problem+json")
                .GET()
                .build();

        // Each operation gets a random request ID independent of the token.
        String requestId = UUID.randomUUID().toString();
        Instant begin = Instant.now();

        try {
            // Drain and discard finite body to avoid holding resources.
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            int status = response.statusCode();

            LOG.info(() ->
                    "event=http_request_complete"
                    + " requestId=" + requestId
                    + " route=" + ROUTE
                    + " status=" + status
                    + " durationMs="
                    + Duration.between(begin, Instant.now()).toMillis());

            if (status == 401) {
                System.out.println("Authentication rejected.");
                // Do not print WWW-Authenticate if server is untrusted.
                // Challenge parsers must follow HTTP grammar.
            } else if (status == 403) {
                System.out.println("No permission to access resource.");
            } else if (status >= 300 && status < 400) {
                System.out.println("Inspect redirect before following.");
            } else if (status >= 200 && status < 300) {
                System.out.println("HTTP success.");
            }
        } catch (IOException ex) {
            // Exception messages may contain host/URL/headers;
            // log exception type only, never serialize entire request.
            LOG.log(Level.WARNING,
                    "event=http_transport_failure requestId=" + requestId
                    + " route=" + ROUTE
                    + " exceptionType="
                    + ex.getClass().getSimpleName());
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            LOG.warning("event=http_interrupted requestId=" + requestId);
        }
    }
}
```

### 9.1. Why is this example safer for logging?

- The actual URI goes in the HTTP request yet is **never written to logs**; logs contain only the route template.
- `accessToken` passes solely through the request header, **never concatenated into log messages**.
- `UUID.randomUUID()` generates a request ID unrelated to tokens/sessions/users, avoiding secrets as correlation IDs.
- `BodyHandlers.discarding()` handles finite response bodies without dumping error bodies into logs.
- Auto-redirects are disabled so Authorization cannot hop to unfamiliar origins under unexpected configurations.
- TLS certificate/hostname verification is not disabled.
- `IOException` logs only the exception class name, preventing frameworks from printing raw request headers/URLs via `ex.getMessage()` or stack trace attachments.

### 9.2. Limitations of the example

The snippet **does not** perform OAuth login/refresh, JWT validation, or server object-level authorization. Reading the token from an environment variable only illustrates an existing secret source; production should use proper secret management, protect environment/process dumps, and keep tokens out of public config files.

`HttpClient.send()` typically returns an `HttpResponse` for HTTP 401/403; only transport faults throw `IOException`. **Never map every `IOException` to 401 or “token expired.”**

The snippet uses a constant route string; production should take **trusted route templates from router/client metadata**, never concatenating raw paths or queries into logs. If logging exception types, use an allowlist of error types to avoid disclosing sensitive internal class or resource names.

### 9.3. Never log raw response headers

A library might log:

```java
// INTENTIONALLY WRONG in a system without sanitizers:
// LOG.info(response.headers().map().toString());
```

Response headers can hold `Set-Cookie`, token-carrying `Location`, or challenge metadata. Even when request headers are redacted, response headers can still leak newly issued session IDs. Use **allowlisted response metadata**, such as status, normalized content type, and a safe request ID.

## 10. Java server: generating a safe 401 without echoing credentials

The following example uses `com.sun.net.httpserver.HttpServer` in Java 11 to **illustrate returning a fixed 401 error**. It is **not a complete authentication system**: this demo route intentionally rejects all requests, does not verify JWTs, and has no TLS listener or data authorization. Production must place validation/authorization logic in proper layers using frameworks with security middleware.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.logging.Logger;

public final class SafeUnauthorizedDemo {
    private static final Logger LOG =
            Logger.getLogger(SafeUnauthorizedDemo.class.getName());

    public static void main(String[] args) throws IOException {
        // Binds loopback only: educational demo, not production server.
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8081), 0);
        server.createContext("/v1/orders", SafeUnauthorizedDemo::deny);
        server.start();
        System.out.println("Demo HTTP server on 127.0.0.1:8081");
    }

    private static void deny(HttpExchange exchange)
            throws IOException {
        String requestId = UUID.randomUUID().toString();

        // Never log exchange.getRequestURI(), full headers,
        // Cookie, Authorization, or request body.
        LOG.info("event=auth_denied"
                + " route=/v1/orders/{orderId}"
                + " status=401 requestId=" + requestId);

        String body = "{"
                + "\"type\":\"about:blank\","
                + "\"title\":\"Unauthorized\","
                + "\"status\":401,"
                + "\"requestId\":\"" + requestId + "\""
                + "}";
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);

        exchange.getResponseHeaders().set("Content-Type",
                "application/problem+json; charset=utf-8");
        exchange.getResponseHeaders().set("Cache-Control", "no-store");
        exchange.getResponseHeaders().set("Referrer-Policy",
                "no-referrer");
        exchange.getResponseHeaders().set("WWW-Authenticate",
                "Bearer realm=\"orders\"");
        exchange.getResponseHeaders().set("X-Request-ID", requestId);

        // Demo illustrates only GET-like error responses with bodies.
        // HTTP HEAD must be handled separately without sending content.
        exchange.sendResponseHeaders(401, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }
}
```

### 10.1. What this server sample demonstrates

1. A `401` error returns an appropriate **`WWW-Authenticate`** challenge for a Bearer resource.
2. The `application/problem+json` body contains **status code and request ID**, with no raw token.
3. `Cache-Control: no-store` prevents caches from storing sensitive errors.
4. No Authorization headers, cookies, raw URIs, or request bodies are logged.
5. The request ID is generated server-side; never inject arbitrary client values into logs/bodies.
6. Local demo running on `127.0.0.1` does not replace HTTPS/TLS, authentication, or production authorization.

### 10.2. What production requires in addition

- **Verify access tokens for exact issuer, audience, expiry, signature/introspection, and purpose**.
- Enforce owner/tenant/scope permissions per operation.
- Handle HTTP HEAD/OPTIONS and bodyless responses per semantics.
- Cap request/response sizes; never treat all content types as JSON.
- Enforce TLS at proper trust boundaries and restrict network listeners.
- Apply rate limiting, safe monitoring/auditing, and stack-trace-free exception handling.
- Enforce CORS/CSRF policies when interacting with browsers.
- Manage response stream lifecycles, timeouts, and cancellation.

Java 11 provides the `jdk.httpserver` module; if required by build tools, configure that module per your JDK. Never deploy this demo class as a production authentication gateway.

### 10.3. Watch out for middleware-generated errors

Even when controllers return safe Problem Details, middleware might emit an HTML stack trace or framework error JSON containing:

```text
path = /login?password=<SECRET>
message = "Authentication failed: supplied token <SECRET>"
stackTrace = ...
```

Configure **global exception handlers**, authentication filters, gateway error pages, and logging adapters **never to reflect raw inputs**. Test beyond just one 401 branch.

## 11. JavaScript fetch: clean URLs, clean errors, and browser pitfalls

### 11.1. Sending Bearer tokens in headers, not queries

```javascript
async function fetchOrder(orderId, accessToken) {
  const route = "/v1/orders/"
    + encodeURIComponent(orderId);
  const operationId = crypto.randomUUID();

  const response = await fetch(
    "https://api.example.test" + route,
    {
      method: "GET",
      headers: {
        "Authorization": "Bearer " + accessToken,
        "Accept": "application/json, application/problem+json"
      },
      redirect: "error"
    }
  );

  if (response.status === 401) {
    // Do not log accessToken, request object, or raw error body.
    console.warn("Auth failed", {
      route: "GET /v1/orders/{orderId}",
      operationId,
      status: 401
    });
    throw new Error("Credential rejected");
  }

  if (response.status === 403) {
    throw new Error("Insufficient permission on resource");
  }
  if (response.status === 404) {
    throw new Error("Not found or inaccessible");
  }
  if (!response.ok) {
    throw new Error("Request failed, HTTP " + response.status);
  }

  const type = (response.headers.get("content-type") ?? "")
    .split(";", 1)[0].trim().toLowerCase();
  if (type !== "application/json") {
    throw new Error("Response media type mismatch per contract");
  }
  return await response.json();
}
```

**Limitations:** the token here **already comes from a permitted flow**; the code covers neither secure storage nor minting OAuth access tokens. In browsers, XSS can steal any token readable by JavaScript even when sent in headers; a BFF/session cookie can mitigate some risks yet still requires CSRF/session protections.

### 11.2. Never log `window.location.href` when it can hold codes/tokens

**Avoid:**

```javascript
console.log("Current URL:", window.location.href);
analytics.track("page_view", { url: window.location.href });
```

If the user just landed on:

```text
https://app.example.test/callback?code=<AUTH_CODE>&state=<STATE>
```

loggers/analytics can capture the authorization code before it is exchanged. The same applies to signed URLs and reset tokens. Send only **page names/route templates**, never raw href/query/fragment.

### 11.3. Cleaning URLs after OAuth callbacks

Once an app has handled and verified the callback per flow, it can update navigation:

```javascript
// Call only after server/client has handled the authorization
// transaction and no longer needs code/state in the URL.
window.history.replaceState(
  null, "",
  "/dashboard"
);
```

This makes the displayed URL cleaner, yet **does not delete** access logs, synced browser history, already-sent analytics, or prior copies. For backend logins, returning `303 Location: /dashboard` with fitting referrer/cache policies is usually preferable to a callback page lingering with the code.

### 11.4. Fetch rejections are not 401 error responses

`fetch()` typically **resolves** its Promise on HTTP 401/403/500 responses; client code reads `response.status`. Yet DNS, TLS, CORS, or blocked redirects make the Promise **reject** without an HTTP status:

```javascript
try {
  const result = await fetchOrder("812", accessToken);
  console.log("Data received");
} catch (error) {
  // Never console.error(error) with request/URL/token context.
  console.warn("Request failed; check network or HTTP policy");
}
```

Never auto-refresh tokens on every `TypeError: Failed to fetch`; separate **transport/CORS** from confirmed HTTP 401s first.

### 11.5. Browsers can attach cookies automatically

When APIs use session cookies:

```javascript
const response = await fetch("/v1/account", {
  credentials: "same-origin",
  headers: { "Accept": "application/json" }
});
```

JavaScript normally **does not set the `Cookie` header** because the browser manages cookies per scope and security policies. Never log `document.cookie` into logs, analytics, or error reports. `HttpOnly` blocks JS from reading session cookies, yet does not prevent browser-sent CSRF requests under matching conditions.

### 11.6. CORS is not a solution for protecting secrets in URLs

For cross-origin requests, servers can configure:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Headers: Authorization
Vary: Origin

```

CORS governs **browser JavaScript permissions to send/read cross-origin requests/responses**; it does not stop cURL/backend clients, strip queries from logs, or replace JWT validation/authorization.

If the origin sends `WWW-Authenticate` that frontends must read, `Access-Control-Expose-Headers: WWW-Authenticate` may be needed per policy; never put tokens in challenges to “make frontend debugging easier.”

## 12. cURL: inspecting HTTP without exposing credentials

cURL is invaluable for inspecting requests/responses, yet easily leaks secrets via command history, process arguments, terminal recordings, verbose/trace output, and support tickets. Commands below use hypothetical hostnames and **credentials issued for test environments**.

### 12.1. Observing responses without credentials

```bash
curl --http1.1 --max-time 10 -i \
  https://api.example.test/v1/orders/812
```

If the API uses Bearer authentication, you may see:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

No token appears in the URL or command line. Status and challenge reveal which credential type the endpoint expects per contract.

### 12.2. Sending Bearer via header when needed

```bash
curl --http1.1 --max-time 10 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json' \
  -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  https://api.example.test/v1/orders/812
```

The command above **suppresses printing the response body**, yet the shell still expands `$ACCESS_TOKEN` into process arguments. It **does not guarantee secrets stay hidden from process inspection, debug tools, or terminal recordings**. In production, use credential providers/secret managers or safer header-passing mechanisms per tooling/infrastructure.

**Never enable `-v`/`--trace` on live systems without verified masking.** cURL can print headers or URLs—including credentials—in diagnostic output depending on version/flags.

### 12.3. API keys in contract headers

```bash
curl --http1.1 --max-time 10 \
  -H "X-API-Key: $TEST_API_KEY" \
  -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  https://api.example.test/v1/usage
```

`TEST_API_KEY` still needs protection in processes/environments and logs. Avoid:

```bash
# INTENTIONALLY WRONG: never put API keys in URLs.
curl 'https://api.example.test/v1/usage?api_key=<SECRET_KEY>'
```

The wrong command only illustrates the risk; never run it with real secrets.

### 12.4. HEAD has no response content

```bash
curl --http1.1 -I --max-time 10 \
  https://api.example.test/v1/orders/812
```

`-I` sends HEAD, not a GET that “prints headers only.” HEAD responses carry no content body per semantics. Never ask servers to reflect tokens in bodies to debug 401 errors.

### 12.5. Avoid following redirects with sensitive credentials

```bash
curl --http1.1 --max-time 10 \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -o /dev/null \
  -w 'HTTP=%{http_code} REDIRECT=%{redirect_url}\n' \
  https://api.example.test/v1/legacy-orders/812
```

**Note:** `%{redirect_url}` can contain **sensitive queries or signed URLs** returned by the server; this command suits only sandboxes where redirect destinations are **known to carry no secrets**. In production, **never print full redirect URLs**; inspect/normalize host/scheme/route safely via tooling.

Never blindly add `-L`/auto-follow with Bearer tokens or API keys unless the client enforces explicit origin/audience policies. Some HTTP clients strip Authorization cross-origin, yet exact behavior depends on version/configuration.

### 12.6. Reading status and exit code separately

```bash
curl --http1.1 -sS \
  -o /dev/null \
  -w 'HTTP=%{http_code}\n' \
  https://api.example.test/v1/orders/812
```

If TLS/DNS/connection fails before an HTTP response arrives, cURL write-out may print `HTTP=000`, yet **000 is not an HTTP status sent by the server**. Check the cURL exit code and **sanitized** diagnostics rather than assuming 401 or 407.

### 12.7. Watch shell history and interactive prompts

Avoid running:

```bash
# INTENTIONALLY WRONG: password/token appears verbatim in arguments.
curl --user 'alice:<REAL_PASSWORD>' \
  'https://api.example.test/v1/private'
```

If an API uses Basic, many cURL versions prompt interactively when given only username via `--user 'alice'`. **Verify your actual version's behavior**, because interactive prompts, process arguments, and proxy configs vary. Even when prompted, the HTTP client must still send credentials over verified TLS and avoid logging them.

### 12.8. Never disable certificate verification

**Never use `curl -k` or `--insecure`** to bypass certificate/hostname validation just because an authentication or proxy error occurred. TLS failures are transport-layer errors, not HTTP 401/403; skipping validation risks sending secrets to spoofed endpoints.

### 12.9. Never print error response bodies carelessly

`curl -i` prints the entire response body, including personal data or server errors leaking secrets. When checking status, use `-o /dev/null` or bounded/masked tools. When bodies are needed for debugging, inspect in sandboxes and **redact before sharing**.

### 12.10. Shell syntax and HTTP requests are two separate layers

Examples use `$ACCESS_TOKEN`, `\` line continuations, and `/dev/null` for Unix shells. PowerShell uses `$env:ACCESS_TOKEN` and different quoting/null device rules. **Never shove a token into a URL just to dodge shell quoting errors.**

## 13. Gateways, reverse proxies, forward proxies, and secret forwarding

Requests typically cross multiple HTTP layers. A single credential can leak at one layer even when another blocks logs.

### 13.1. Diagram of trust boundaries

```text
Browser / Mobile / Java client
    |
    | TLS/HTTPS (per actual proxy/client routing)
    v
Forward Proxy (if present)
    | 407 + Proxy-Authenticate
    | Proxy-Authorization belongs to proxy
    v
CDN / WAF / API Gateway
    | TLS termination if present
    | Authorization, Cookie, URL visible here
    v
Origin Service
    | AuthN/AuthZ, route, request body
    v
Downstream service / database / event
```

**Never assume a forward proxy always sees HTTPS paths/queries through CONNECT** when TLS is not intercepted; however, wherever TLS terminates or is inspected, that layer observes HTTP contents.

### 13.2. 401 differs from 407, yet both can leak credentials

| Response | Requesting party | Challenge header | Client secrets never to log |
|---|---|---|---|
| `401 Unauthorized` | Origin/protected resource | `WWW-Authenticate` | `Authorization`, `Cookie`, auth bodies |
| `407 Proxy Authentication Required` | Forward proxy | `Proxy-Authenticate` | `Proxy-Authorization`, proxy account secrets |

Proxy passwords must never become Origin `Authorization`; Orders API Bearer tokens must never be sent as proxy credentials. A gateway validating tokens on the origin's behalf must still obey the API's **exact authentication/authorization contract**, never converting 401s into 407s.

### 13.3. Gateway-generated errors must follow data-masking policies

A WAF/gateway can emit `403`, `429`, or `502/503/504` before the origin. Error templates must **never echo**:

- Full request-targets containing queries.
- `Authorization`/`Proxy-Authorization`/`Cookie`.
- Request bodies carrying passwords, OTPs, or tokens.
- Internal upstream hostnames, access credentials, or stack traces.
- Sensitive rule expressions that could aid policy bypass.

Gateways can include a **request ID** and controlled internal error codes to aid diagnosis without leaking secrets.

### 13.4. Client identity headers must not be trusted just for passing a proxy

A client can inject:

```http
X-Authenticated-User: admin
X-Tenant-ID: other-tenant
```

If a reverse proxy emits verified identity headers toward the origin, it must **strip/overwrite** self-declared values from Internet clients and protect internal hops. Otherwise requests bypass authorization without stealing tokens.

Client-supplied `X-Request-ID` headers also require **format validation, length limits, and log-injection protection** prior to logging. Generate fresh request IDs at trusted ingress rather than trusting arbitrary client inputs.

### 13.5. Avoid forwarding secrets across service-to-service calls unnecessarily

A backend authenticating a user may call downstream services:

```text
Browser -- session --> BFF
BFF -- service access token / scoped user token --> Orders API
```

Never blindly forward all browser `Cookie`/`Authorization` headers to every downstream service. Use **audience/scope-matched credentials** and explicit delegation where needed; each downstream verifies identity/authorization independently.

### 13.6. Distributed tracing can spread secrets widely

Automatic spans may capture attributes like:

```text
http.url=https://api.example.test/orders?token=<SECRET>
http.request.header.authorization=Bearer <SECRET>
http.response.header.set_cookie=__Host-session=<SID>
```

Replace with safe attributes:

```text
http.request.method=GET
http.route=/v1/orders/{orderId}
http.response.status_code=401
server.address=api.example.test
auth.scheme=Bearer
```

Exact attribute names vary by OpenTelemetry/instrumentation version, yet the principle is **never capture credential values**. Avoid putting user-supplied tokens into baggage, as baggage propagates **across many services**.

## 14. Caching, redirects, Referer, and HTTP versions

### 14.1. HTTP `Cache-Control` protects caches, not logs

Login/token endpoint responses should usually carry:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"access_token":"<ACCESS_TOKEN>","token_type":"Bearer","expires_in":900}
```

`no-store` instructs caches not to store messages per HTTP caching rules. It **does not erase** access logs, error reports, browser history, screenshots, or bodies already written by debug loggers.

Never return sensitive info in publicly cacheable responses. For shared caches, requests with `Authorization` obey special rules per **RFC 9111**; for custom API keys/Cookies, explicitly design cache keys/isolation/directives. **`Vary: Accept` does not separate Alice's data from Bob's.**

### 14.2. Redirects can leak secrets via `Location`

**Avoid:**

```http
HTTP/1.1 302 Found
Location: https://files.example.test/export?access_token=<SECRET>
Content-Length: 0

```

**Prefer:** use a proper resource authorization flow, or issue a **scope/time-bounded signed URL** only when required by the API contract, with redaction across all layers. If a client holds a Bearer token, never append it to `Location` for new hosts.

`307`/`308` preserve method/body per semantics, making destination verification critical before replaying requests carrying passwords/refresh tokens in bodies. Never let a token-endpoint POST redirect to an untrusted origin carrying body secrets.

### 14.3. `Referrer-Policy` reduces one leak channel

Example response for a sensitive reset/callback page:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: no-referrer
Cache-Control: no-store

<html><body>Continue securely</body></html>
```

`no-referrer` stops user agents from sending the `Referer` header on requests originating from the document per policy. Yet it **does not delete URLs already written to server logs**, stop in-page JS from reading `location.href`, or revoke an already copied reset token.

### 14.4. HTTP/1.1, HTTP/2, and HTTP/3 preserve the same semantics

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Request target | Request line, e.g., `GET /v1/orders?token=... HTTP/1.1` | `:path: /v1/orders?token=...` | Similar HTTP semantics with QPACK header block |
| Scheme/authority | URI/Host header | `:scheme`, `:authority` | `:scheme`, `:authority` |
| Authorization | `Authorization: Bearer ...` | `authorization: Bearer ...` | Same semantics |
| Response status | `HTTP/1.1 401 Unauthorized` | `:status: 401` | `:status: 401` |
| Body | Framing via Content-Length/chunked/close | DATA frames and stream completion | QUIC streams and HTTP/3 frames |
| Logging risk | Raw request-target and headers | `:path` and headers may be logged | `:path` and headers may be logged |

**Upgrading to HTTP/2/3 does not make queries vanish from URIs.** HTTP/2/3 drops wire reason phrases, yet loggers can still reconstruct URIs and log paths/queries verbatim. TLS/QUIC protects encrypted transport hops, not decrypted data logged at endpoints.

### 14.5. TLS transport failures have no HTTP status

If certificate/hostname verification fails prior to an HTTP response:

```text
TLS handshake failed
No authenticated HTTP response available
```

Never report this as `401 invalid_token` or dump entire requests/tokens to debug. Fix trust chains/hostnames and routing properly; never use `curl -k` or trust-all SSLContexts.

### 14.6. Truncated bodies and transport errors

A server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 12000

<PARTIAL_BODY_BEFORE_CONNECTION_RESET>
```

The client received only part of the representation. Never dump error bodies or raw HTTP traces containing credentials, and never treat incomplete JSON as valid data. For semantically safe GETs, bounded retries are possible; for side-effecting POST/PATCH, **idempotency/reconciliation** is required when outcomes are uncertain.

### 14.7. 304 grants no permission and HEAD has no body

A conditional GET:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>
If-None-Match: "order-812-v4"

```

can return 304 under cache/revalidation rules **only after authentication/authorization succeed**; validators do not replace permissions. For HEAD, clients have no body to parse, yet headers may still carry sensitive fields like `Set-Cookie` or `Location` requiring redaction.

## 15. When secrets leak into URLs/logs/errors: incident handling

If a real token appeared in access logs, support tickets, or error responses, **patching code so future requests stop leaking is not enough**. The old secret may remain valid and persist across multiple copies.

### 15.1. Risk-driven response workflow

```mermaid
flowchart TD
    A["Secret detected in URL/log/error"] --> B["Identify secret type, scope, and timeframe"]
    B --> C["Stop ongoing leaks: disable capture/redact/fix response"]
    C --> D["Revoke/rotate/invalidate credential as appropriate"]
    D --> E["Audit anomalous access and impact"]
    E --> F["Purge copies in logs, exports, tickets, traces per policy"]
    F --> G["Canary test, prevent recurrence, file incident report"]
```

This is a conceptual workflow, not a substitute for organizational incident response policies. In live environments, coordinate with system owners, security teams, and credential/log administrators.

### 15.2. Classify secrets before revoking

| Leaked type | Urgent steps possibly needed | Note |
|---|---|---|
| Bearer access token | Revoke if supported, shorten lifetime or block token; audit usage | Self-contained JWTs may not block immediately if resource servers verify locally only |
| Refresh token | Revoke token family/session per issuer policy; check reuse | Rotation/reuse detection may affect linked sessions |
| API key | Rotate/revoke key, check quota/audit, update services | Roll out safely without causing unnecessary outages |
| Session ID | Invalidate session on server, rotate IDs, check login events | Clearing browser cookies **is insufficient** while session ID stays active |
| Password / Basic credential | Reset/change password, invalidate old credentials, check reused accounts | May impact multiple systems if password was reused |
| OAuth authorization code | Short-lived/one-time; verify no unauthorized exchange; guard callback | PKCE reduces code-interception impact while verifier stayed secret |
| Signed URL | Revoke/lower TTL if supported; change object permissions/keys per policy | Downloaded file copies may remain outside the system |
| Reset/verification link | Invalidate one-time token, issue new link, verify action outcomes | Link scanners/forwarding may also trigger visits |

Never share leaked raw tokens across broad incident channels. Communicate using **safe secret references**, policy-governed fingerprints, and request IDs.

### 15.3. Stop the leak source first, then handle existing copies

Common leak sources:

1. App code appending tokens into URLs.
2. Gateway access logs recording raw queries.
3. Framework debug mode capturing headers/bodies.
4. APM auto-collecting HTTP URLs, exception metadata, or payloads.
5. Error handlers echoing invalid inputs inside `detail`.
6. Client analytics shipping raw `location.href`.
7. Shell/CI logs printing command lines containing secrets.
8. Unredacted support tickets or exported traces.

Deleting one log entry while **the source keeps writing** lets new secrets leak right away. Fixing code without inspecting log archives/exports leaves old copies exposed.

### 15.4. Purge logs per policy, not ad-hoc scripts

Log systems often span:

- Hot storage and long-term archives.
- Replicas, backups, snapshots, and object storage.
- Security audit retention or legal holds.
- Exports to SIEMs, ticketing systems, or vendor support.

Follow authorized procedures so forensic evidence is preserved. **Revoking the credential** is usually more urgent than attempting to scrub every copy of a widely replicated secret where complete purging is impractical.

### 15.5. Check for abuse after exposure

Search safe telemetry for:

- Anomalous activity under the credential/key ID or verified principal.
- New source addresses/environments, sensitive routes, or unusual privilege use.
- API call patterns occurring after the leak timestamp.
- Suspicious data mutations, payments, token issuances, or session creations.
- Credential use after logout/revocation.

Never “send a real token to an online token-debugger site” outside your trust boundary to investigate. That creates a second exposure.

### 15.6. Monitoring alerts must not leak further

An alert reading:

```text
[SECURITY] Token leaked:
  Authorization: Bearer <ACTUAL_TOKEN>
```

accidentally broadcasts the credential into email, chat ops, or mobile alerts. Report instead:

```text
[SECURITY] Credential exposure detected
credentialType=access_token
source=gateway_access_log
requestId=req-8f0d2a
severity=high
secretValue=[REDACTED]
```

Alerts identify incidents via safe references so authorized responders handle them in dedicated systems.

## 16. Automated testing: secrets must vanish from every unauthorized surface

### 16.1. Matrix for testing leak channels

| Where dummy canary is placed | Observation to check | Pass criterion |
|---|---|---|
| Query `?access_token=CANARY` | CDN/gateway/app access logs | No raw canary |
| Query `?api_key=CANARY` | WAF logs, cache diagnostics | No raw canary |
| Path `/session/CANARY` | Route logs/APM spans | Route template or stripped data |
| URL userinfo `user:CANARY@host` | HTTP client exceptions, shell/logs | No raw userinfo logged |
| Fragment `#token=CANARY` | Browser analytics/console | Raw fragment not transmitted |
| Header `Authorization: Bearer CANARY` | Client/server/gateway traces | Credential stripped before export |
| Lowercase `authorization` header | Case-insensitive redaction | Not missed due to casing |
| Header `Proxy-Authorization` | Proxy logs/CONNECT diagnostics | No Basic/Negotiate material leaked |
| Request `Cookie: session=CANARY` | Access logs, APM | Session ID not leaked |
| Response `Set-Cookie: session=CANARY` | Response logs/traces | Newly issued cookie not leaked |
| Login form `password=CANARY` | Request-body logger | Raw password not logged |
| OAuth token form `refresh_token=CANARY` | AS/app logs | Refresh token not logged |
| OAuth callback `code=CANARY` | Redirect logs, Referer, analytics | Code not leaked on tested surfaces |
| Signed URL query `signature=CANARY` | Cache/click tracking/exports | Capability not leaked |
| Sensitive JWT claim in error | 401 body, debug logs | Sensitive token/claims not echoed |
| Endpoint throwing 500 | Response body, exception logs | No stack traces/secrets |
| Cross-tenant 403 | Body and request traces | Other user's owner/email/fields not leaked |
| Proxy challenge 407 | Response body and proxy logs | Proxy secret not leaked |
| Gateway HTML error | Body + Content-Type | Raw queries/headers not echoed |
| 302 redirect | `Location` header | Origin token not stuffed into another URL |
| 204/304/HEAD | Response handling | No parsing nonexistent bodies; no header leaks |
| Retry/refresh loops | Logs across multiple attempts | Token never logged on any attempt |
| Broken TLS | Error reports/stack metadata | Credentials not dumped to debug |
| cURL verbose/trace test | CI logs/artifacts | Only sanitized data emitted in sandbox |

Canaries must **never be real credentials**. Tests require authorized read access to verified sinks and must avoid creating unapproved canary copies in production.

### 16.2. Testing error responses do not reflect inputs

Suppose a dummy client sends:

```http
GET /v1/orders/812?access_token=FAKE-CANARY-011 HTTP/1.1
Host: api.example.test
Authorization: Bearer FAKE-CANARY-011

```

The response must never contain:

```text
FAKE-CANARY-011
```

in bodies or headers. Other contents depend on API contract; **`401`** with a valid challenge or **`400`** rejecting misplaced credentials may be appropriate policy. Avoid assuming systems must return the same status for every input form.

### 16.3. Testing percent-encoding and aliases

Secrets can be encoded:

```text
token=FAKE-CANARY-011
%74%6F%6B%65%6E=FAKE-CANARY-011
access_token=FAKE%2DCANARY%2D011
AccessToken=FAKE-CANARY-011
```

Filters at one layer might inspect raw queries while another inspects decoded queries. Apply canonicalization/allowlists **at proper data boundaries** and test contract-allowed field variants so attackers cannot evade sanitizers via encoding.

Never log raw input as a “fallback” on parse errors; malformed requests themselves often carry secrets and injection payloads.

### 16.4. Testing nested structures

Body:

```json
{
  "login": {
    "user": "alice",
    "credentials": {
      "password": "FAKE-CANARY-011",
      "refreshToken": "FAKE-CANARY-011"
    }
  }
}
```

A regex checking only top-level `password` keys misses nested fields. Restrict logging to **allowlisted business event schemas** rather than trying to “strip every sensitive key” from arbitrary JSON.

### 16.5. Testing 401/403/404 responses do not leak resource existence

Suppose Bob sends a valid token yet order 812 belongs to Alice. An error like:

```json
{"detail":"order 812 exists and is owned by alice@example.test"}
```

is unnecessary disclosure; APIs should return responses **per concealment policy** such as generic 403/404 without leaking another user's email.

Do not insist **every** API must return 404: choosing 403 vs. masked 404 depends on contract/threat model. Regardless of status, **never echo unauthorized private data**.

### 16.6. Re-testing changes in the monitoring pipeline

Whenever upgrading logging libraries, gateways, HTTP SDKs, or APM agents:

1. Re-run canary tests.
2. Check newly instrumented span attributes/headers.
3. Check changes to access log formats or default captures.
4. Check debug flags and production environment profiles.
5. Check error handlers on 4xx/5xx/timeout paths.
6. Check sampling/export/retention in log collectors.
7. Review new token claims/headers introduced by features.

Never skip gateway/CDN/telemetry regression checks just because application unit tests pass.

### 16.7. Categorizing coverage across the HTTP response lifecycle

```text
Request construction:
  What is in URL/query/headers/body?

Transport:
  TLS, proxy CONNECT, redirects, retries?

Ingress:
  What do gateway/WAF access logs record?

Application:
  Auth filter, controller, exceptions, debug logs?

Response:
  Status, WWW-Authenticate, Location, Set-Cookie, body?

Observation:
  APM, tracing, metrics, SIEM, ticket exports?

Retention:
  Backups, archives, access rights, incident process?
```

Secure designs require **end-to-end verification**; fixing the controller is insufficient if ingress already logged the raw request before the controller ran.

## 17. Scenario exercises

### A — API key in query over HTTPS

```http
GET /v1/usage?api_key=<SECRET_API_KEY> HTTP/1.1
Host: api.example.test

```

**Question:** Why is HTTPS alone insufficient to protect the key? Where must fixes happen?

### B — Token in path instead of query

```http
GET /session/<SECRET_SESSION_ID>/profile HTTP/1.1
Host: app.example.test

```

**Question:** Does moving the token from query to path eliminate logging risks?

### C — Password in URL userinfo

```text
https://alice:<PASSWORD>@api.example.test/v1/orders
```

**Question:** Why is constructing URLs this way dangerous even when the origin uses TLS?

### D — Fragment carrying an access token

```text
https://app.example.test/callback#access_token=<TOKEN>
```

**Question:** Are fragments sent verbatim in the HTTP request-target? If not, is the token completely safe?

### E — OAuth Authorization Code callback

```http
HTTP/1.1 302 Found
Location: https://app.example.test/callback?code=<ONE_TIME_CODE>&state=<STATE>
```

**Question:** Can you ban all `code` query parameters without breaking OAuth Authorization Code Flow? How should this exception be protected?

### F — Code handled yet URL remains

```text
Browser is at /callback?code=<CODE>&state=<STATE>.
App exchanged the code successfully yet did not redirect to a clean URL.
Page loads third-party analytics.
```

**Question:** What risks remain?

### G — Shared signed URL

```text
https://files.example.test/download/812?expires=...&signature=<SIGNED_CAPABILITY>
```

**Question:** Should this be treated as a credential? Why shouldn't the full link be pasted into tickets?

### H — Reset link and email scanner

```text
User receives a reset-password link.
GETting the link immediately resets the password upon opening.
Email security scanner visits the link before the user.
```

**Question:** What is wrong with triggering side effects solely on GET?

### I — Signed JWT

```text
JWT compact = header.payload.signature.
Payload contains user's email and role.
Logger stores raw JWT assuming it is "encrypted."
```

**Question:** Is that understanding correct?

### J — Authorization in header

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN>

```

**Question:** Does placing the token in a header guarantee it will never be logged?

### K — Case-sensitive logger

```text
Sanitizer strips only "Authorization".
Request uses header "authorization".
```

**Question:** Why is this a redaction vulnerability?

### L — Logging full query for debugging

```text
WARN HTTP request failed:
  url=https://api.example.test/search?access_token=<TOKEN>&q=...
```

**Question:** What information can replace this log while still aiding diagnosis?

### M — Cookies absent from request URL

```http
Cookie: __Host-session=<SID>
Set-Cookie: __Host-session=<NEW_SID>; Secure; HttpOnly; Path=/
```

**Question:** Can request/response header logging expose the session?

### N — HttpOnly cookie and XSS

```text
Session cookie has HttpOnly.
App writes Set-Cookie into a browser network trace export.
Trace is sent to an unauthorized party.
```

**Question:** Does `HttpOnly` protect the session ID inside the trace?

### O — Basic authentication is Base64

```http
Authorization: Basic <BASE64_USER_PASSWORD>
```

**Question:** Why must this header never be logged even though it does not show a plaintext password?

### P — Proxy Basic credentials

```http
CONNECT api.example.test:443 HTTP/1.1
Proxy-Authorization: Basic <PROXY_PASSWORD_BASE64>
```

**Question:** Does origin HTTPS automatically protect proxy passwords sent in CONNECT over a plaintext HTTP proxy?

### Q — 401 reflecting raw Bearer

```json
{
  "title": "Unauthorized",
  "detail": "Token <ACCESS_TOKEN> expired",
  "status": 401
}
```

**Question:** How should the error body and challenge be fixed?

### R — 403 disclosing owner

```json
{
  "detail": "Order 812 is owned by bob@example.test"
}
```

**Question:** Why is this message dangerous when Alice lacks permission to view the order?

### S — 500 containing stack trace and secret

```text
java.lang.IllegalArgumentException: JWT <TOKEN> invalid
at AuthFilter.java:91
AUTH_SIGNING_SECRET=<SECRET>
```

**Question:** What must never appear in 500 responses and public logs?

### T — Bearer 401 and `WWW-Authenticate`

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json

{"title":"Unauthorized","status":401}
```

**Question:** Which component is missing per the HTTP authentication framework?

### U — Forward proxy 407

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp"
Content-Length: 0

```

**Question:** Can the client use the Orders API Bearer access token to answer `Proxy-Authenticate`?

### V — 429 sent with account details

```json
{
  "title": "Too Many Requests",
  "apiKey": "<SECRET_API_KEY>",
  "billingAccount": "private-account"
}
```

**Question:** Which fields should be kept/removed in the error response?

### W — APM auto-collecting queries

```text
Span:
  http.url=https://api.example.test/v1/users/123?token=<TOKEN>
  http.status_code=401
```

**Question:** Which fields should replace those with safer metadata?

### X — CORS preventing JS from reading response

```text
Gateway returned HTTP 401.
Response lacks fitting CORS allow-origin.
Browser JS sees only TypeError: Failed to fetch.
```

**Question:** Can you say for sure the request never reached the gateway? Should raw tokens be logged to debug?

### Y — Redirect forwarding token to another host

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect?access_token=<TOKEN>
```

**Question:** What is the design bug? Should redirects be auto-followed?

### Z — 304 with Alice's cached data

```text
Alice previously received order 812 and cached body.
Alice loses access permission.
Server returns 304 merely because ETag matches.
```

**Question:** Why does ETag not replace permission checks?

### AA — Canary test checks only one header

```text
Test confirms Authorization is redacted.
Does not test Cookie, Set-Cookie, X-API-Key, Location, or request body.
```

**Question:** Why can't you conclude the system is safe yet?

### AB — Regex redaction after shipping logs to cloud

```text
App logs raw Authorization to external collector.
Batch job 24 hours later masks tokens in exported files.
```

**Question:** Why is this measure too late?

### AC — Secret leaked in support ticket

```text
An employee pastes cURL -v output with a real Bearer token into a ticket.
Later deletes the token from the ticket text.
```

**Question:** Is deleting the line from the ticket sufficient?

### AD — Credential leaked in log archive

```text
Real API key was recorded in access logs and backups.
Key remains valid for 90 days.
Code was fixed so it no longer logs keys.
```

**Question:** What must be done with the key and old copies?

### AE — Client sends password via POST body

```http
POST /login HTTP/1.1
Content-Type: application/x-www-form-urlencoded

username=alice&password=<PASSWORD>
```

**Question:** Does POST body automatically protect passwords from gateway/APM logs?

### AF — Moving from query to custom header

```text
Before: GET /usage?api_key=<SECRET>
After:  GET /usage with X-API-Key: <SECRET>
Gateway still logs all request headers.
```

**Question:** Has the design fully fixed the leak?

### AG — Body truncated mid-response

```text
GET /orders/812 gets status 200.
Connection resets halfway through body.
HTTP client dumps full error context including Authorization.
```

**Question:** Does a transport failure justify logging credentials?

### AH — Client Request ID contains newlines

```text
X-Request-ID: user-value-with-CRLF-and-fake-log-line
Application writes raw value to audit log.
```

**Question:** What risk exists besides token leakage?

### AI — Hashing secret as correlation ID

```text
Logger records SHA256(accessToken) on every request.
Token has low entropy and is used for many days.
```

**Question:** Why isn't hashing automatically safe? What are alternatives?

### AJ — Browser sends raw `href` to analytics

```javascript
analytics.track("page_view", { href: window.location.href });
```

**Question:** What can happen on OAuth callback or password-reset pages?

### Answers and explanations

1. **A:** HTTPS protects in-transit payloads, yet queries land in history, access logs, proxies/CDNs, analytics, and cache diagnostics. Move the key to a contract header and **redact across all layers**.
2. **B:** No. Paths are still part of the request-target and get logged, cached, and shared. Session IDs belong in session cookies/authorized mechanisms, never in paths.
3. **C:** Userinfo can leak into history, process arguments, logs, and shared URLs. Use a dedicated authentication mechanism over TLS and secret storage; never put passwords in URIs.
4. **D:** Fragments normally **are not sent in HTTP request-targets**, yet browser JS/history, XSS, extensions, screenshots, and copied links can still leak tokens. Never treat fragments as secret vaults.
5. **E:** OAuth Authorization Code Flow returns codes in callback queries as a **protocol exception**. Guard with PKCE, `state`, single-use/short-lived codes, redirect URI validation, HTTPS, URL cleanup, and log redaction.
6. **F:** Codes/states can linger in address bars/history, analytics/third-party scripts, or Referrer per policy; redirect to a clean URL once processed and suppress callback query logging at ingress.
7. **G:** Signed URLs act as **bearer capabilities**. Anyone holding the link gains access within its TTL/scope. Never paste full links into tickets; constrain method/resource/expiry and redact.
8. **H:** Link scanners/prefetchers automatically fetch GETs. GET must never execute irreversible side effects; separate confirmation pages from POST actions/valid flows.
9. **I:** Incorrect. Signed JWS JWTs usually hold **readable** Base64URL payloads; signing does not encrypt. Never log raw tokens; keep unnecessary sensitive claims out of tokens.
10. **J:** Not yet. HTTP headers can still be captured by debug loggers, gateways/APMs, or TLS terminators. Headers avoid URL-specific leaks yet still require TLS and redaction.
11. **K:** HTTP field names are **case-insensitive**. Case-sensitive redactors miss `authorization` and leak tokens.
12. **L:** Log route template, method, status, request ID, policy/error code, and duration; omit raw URL/query/headers/body.
13. **M:** Yes. `Cookie` carries active session IDs and `Set-Cookie` can carry newly issued IDs. Both require redaction.
14. **N:** No. `HttpOnly` restricts JS cookie reading, not network traces or header-containing exports. Protect trace data and revoke sessions if leaked.
15. **O:** Basic uses Base64 encoding, not encryption. The value decodes directly to the reusable password and must be protected as a secret.
16. **P:** No. Origin TLS starts **after CONNECT**; over a plaintext HTTP proxy hop, Basic can leak on that hop.
17. **Q:** Never echo tokens; return concise error details, status 401, `WWW-Authenticate: Bearer ...` with fitting error code, safe request ID, and cache controls.
18. **R:** Discloses order existence/owner/email of Bob to Alice. Return generic 403 or masked 404 per policy without disclosing unauthorized info.
19. **S:** Never emit stack traces, raw tokens, signing secrets, internal source paths, or DB credentials in public responses. Internal logs must redact secrets too.
20. **T:** Missing `WWW-Authenticate` challenge; under HTTP semantics, HTTP-auth 401 responses must include an appropriate challenge.
21. **U:** No. 407 is a proxy challenge; only proxy-specific credentials matching its scheme/trust apply. Orders API Bearer tokens have a different audience/purpose.
22. **V:** Strip raw API keys and private billing info. Keep status 429, safe message, optional `Retry-After`, and request ID per contract.
23. **W:** Replace raw `http.url` containing queries with safe route template/method/status/server name; do not capture Authorization headers, recording only `auth.scheme=Bearer` if permitted.
24. **X:** No. A gateway may have processed and returned HTTP 401 yet browser CORS blocked exposure. Inspect CORS/network/gateway logs using safe metadata without logging tokens.
25. **Y:** `Location` carries the token to another origin; query/credential leak risk. Never auto-follow blindly; omit secrets from redirects or use bounded signed URLs when contractually needed.
26. **Z:** ETag/304 concerns representation/cache validation, never granting permissions. Servers/caches must enforce current authentication/authorization and principal isolation.
27. **AA:** Not yet. Session IDs, API keys, redirect `Location`, bodies, and proxy credentials are independent leak channels. Test allowlists/redaction end to end.
28. **AB:** Too late because the external collector already holds and may replicate the secret. **Do not collect or redact at the source/prior to export**, followed by retention/access controls.
29. **AC:** Uncertain. Tickets have revision histories, attachments, notifications, and backups. Notify security, revoke the token if still active, audit access, and handle copies per policy.
30. **AD:** Rotate/revoke the active key, inspect for anomalous usage, stop further leaks, and handle logs/backups/exports per incident response and retention policies.
31. **AE:** No. POST bodies can be logged by gateways, frameworks, or APMs. TLS, redaction, and policies against capturing sensitive bodies are still needed.
32. **AF:** Not completely. Although removed from URLs, the gateway still logs the `X-API-Key` header. Fix logging policies and verify redaction across the entire path.
33. **AG:** No. Transport failures may lack complete responses/statuses; never justify dumping Authorization. Log exception type/status/route/request ID safely.
34. **AH:** Risk of **log injection/forgery**, corrupting log structures and falsifying audits. Enforce format/length limits, escape/sanitize, or mint fresh request IDs at trusted ingress.
35. **AI:** Hashes can be brute-forced on low-entropy secrets, while stable fingerprints correlate behavior. Prefer random request IDs, safe key IDs, or policy-governed HMAC fingerprints when truly needed.
36. **AJ:** Raw `window.location.href` can carry codes/states/reset tokens or fragments, leaking them to analytics vendors. Send normalized route/page names instead of raw hrefs.

## 18. Checklist for avoiding credential exposure

### Credential transport and management

1. **Never place Bearer/access/refresh tokens in business API URL queries or paths.**
2. **Never place passwords in URL userinfo** or command lines.
3. **Never treat fragments as secure secret storage:** JS/history/copied links can still read them.
4. **Use `Authorization` per exact API contract**; never send tokens to wrong audiences/origins.
5. **Use custom API key headers only per contract** and guard keys as secrets.
6. **Use `Cookie`/`Set-Cookie` with proper scoping**; never place session IDs in URLs.
7. **Never send refresh tokens to resource APIs or proxies**; send only to permitted token endpoints.
8. **Handle OAuth query callback exceptions carefully:** PKCE/state/HTTPS/single-use/short lifetime and log redaction.
9. **Protect reset/verification links:** single-use, short expiry, `no-referrer`, and avoid GET side effects.
10. **Signed URLs are bearer capabilities:** limit resource/method/TTL and never share raw links.
11. **POST bodies are not inherently secret:** never log `password`/`client_secret`/`refresh_token`.
12. **Enforce verified TLS at every trust boundary**, including proxy hops needing protection.
13. **Never disable certificate/hostname verification** to work around network/auth errors.

### Logging and observability

14. **Never dump raw HTTP request/response objects** into application logs.
15. **Never log raw URIs/queries/fragments** of sensitive pages/callbacks.
16. **Use route templates instead of full paths** when personal data or secrets may appear.
17. **Allowlist event fields:** method, route, status, duration, request ID, safe error codes.
18. **Redact request headers:** `Authorization`, `Proxy-Authorization`, `Cookie`, `X-API-Key`, and custom headers.
19. **Redact response headers:** `Set-Cookie`, credential-carrying `Location`, and token-bearing headers.
20. **Redact bodies:** passwords, refresh tokens, `client_secret`, `code_verifier`, OTPs, and sensitive data.
21. **Case-insensitive header filtering** and test query aliases/encodings/nested structures.
22. **Never log raw JWTs** even when signed; payloads are readable.
23. **Never use raw tokens as correlation IDs**; consider policy-governed fingerprints if strictly needed.
24. **Control debug/`TRACE` and exception serialization** before enabling production diagnostics.
25. **Sanitize logs against injection**, remembering escaping does not replace redaction.
26. **Control APM/trace attributes and baggage**; never propagate secrets across services.
27. **Check gateway, proxy, CDN, WAF, app, and downstream logs**, not just controllers.
28. **Restrict log access/retention/exports**, backups, and SIEMs per policy.
29. **Use dummy canaries to test redaction**, never production tokens.

### HTTP errors and responses

30. **HTTP status must be the primary decision source**, never body `"status"`.
31. **HTTP-auth 401 includes appropriate `WWW-Authenticate` challenges**; bodies need no raw credentials.
32. **403 insufficient permissions must not disclose owner/tenant/PII**; consider masked 404 where fitting.
33. **407 uses `Proxy-Authenticate`/`Proxy-Authorization`** and protects proxy secrets.
34. **429/503 may use `Retry-After`** without leaking API keys/quotas/sensitive accounts.
35. **500 responses omit stack traces, SQL strings, env vars, and signing keys** from public bodies.
36. **Problem Details should use safe `type`/`title`/`status`/`requestId`**, never raw tokens/secrets.
37. **Never echo raw `Authorization`, `Cookie`, or request bodies inside `error_description`/`detail`.**
38. **Inspect actual received `Content-Type`**, never assuming `Accept: application/json` forces every error gateway to emit JSON.
39. **Respect contentless `HEAD`/`204`/`304` rules**; never parse nonexistent bodies.
40. **Never use ETag/304 to bypass auth or serve another principal's cached data.**

### Browsers, redirects, operations, and incident response

41. **In browsers, never send raw `location.href` to analytics** on callback/reset pages.
42. **Apply appropriate `Referrer-Policy`**, without treating it as a sole safeguard.
43. **Clean callback URLs after processing** via redirect/`replaceState`, while blocking earlier logging.
44. **Verify redirect scheme/host/port/audience**; never forward credentials out of scope.
45. **CORS does not stop secret leaks in URLs/logs** or replace server authorization.
46. **Separate HTTP 401/403/407 from TLS/DNS/timeouts** before debugging.
47. **Release response streams** on 401/403/407 to prevent exhausting connection pools.
48. **Never retry POST/PATCH merely for lost responses**; use idempotency/reconciliation per contract.
49. **Upon leak detection: stop the source, revoke/rotate/invalidate credentials**, and audit anomalous usage.
50. **Handle logs, exports, tickets, and backups per incident policy**; never assume deleting one line eliminates risk.
51. **Re-test after upgrading instrumentation/gateways/frameworks**, since default captures can change.
52. **Alert using request IDs and safe event codes**, never real secrets.

### 18.1. Quick reference table

```text
URL query/path/userinfo:
    Never store persistent credentials there.
    OAuth callbacks/signed URLs are contract-governed exceptions with dedicated protections.

Authorization / Cookie / Proxy-Authorization:
    Headers are not URLs, yet still require protection and redaction.

Request/response bodies:
    Not automatically hidden from logs just for using POST or HTTPS.

401 / 403 / 407 / 500 errors:
    Return status, challenge when needed, safe error code, and request ID;
    never echo raw tokens, cookies, passwords, or stack traces.

Logs/APM/traces:
    Collect allowlisted metadata; never dump raw URLs, headers, or bodies.

Once a credential leaks:
    Do not just patch source code; revoke/rotate, audit, and address copies.
```

**Conclusion:** Putting credentials into **URLs** opens numerous leak channels across browser history, referrers, logs, proxies/CDNs, analytics, caches, and redirects—even over HTTPS. Moving credentials into **`Authorization`, cookies, or bodies** per API contract removes them from the request-target, yet **headers and bodies still need protection against logging and misdirected forwarding**. Safe error responses provide **HTTP status, fitting challenges, normalized error codes, and request IDs**, without echoing tokens, session IDs, passwords, or stack traces. For OAuth callbacks, reset links, and signed URLs that legitimately place sensitive capabilities in URIs, enforce **short lifetimes, purpose binding, single-use/PKCE where applicable, URL cleanup, and redaction right at ingress**. Safety must be verified **across the entire HTTP request–response journey**—clients, proxies, gateways, apps, caches, logs, and telemetry—and once a secret leaks, address both the **active credential and its distributed copies**.
