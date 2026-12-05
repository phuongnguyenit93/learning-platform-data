# Leakage in URLs

## 1. Why can a URL expose an access token?

In OAuth 2.0, an **access token** is a credential that a Client presents to a **Resource Server (RS)** to access an API. With an **opaque access token**, the token string does not reveal permission details directly to the Client or RS, yet it can still be a **bearer credential**: anyone possessing that string can attempt to use it while the token remains valid, matching the audience, scope, and other conditions.

A common mistake is putting the token in a URL:

```http
GET /v1/tasks?access_token=opq_DEMO_DO_NOT_USE HTTP/1.1
Host: tasks-api.example.com
```

Or sending a link:

```text
https://app.example.com/dashboard?token=opq_DEMO_DO_NOT_USE
```

A URL does not merely pass through the application. It can appear in **browser history, the address bar, bookmarks, screenshots, reverse-proxy logs, CDN logs, access logs, APM/tracing, analytics, error reports, redirect handling, and link-sharing channels**. If the token value appears in those places, more parties than intended can access the credential.

**Opaque does not mean the token is safe when public.** A token may be undecodable yet still usable for API access. Treating a URL as mere navigation data rather than a secret is the root cause of many incidents.

This lesson belongs to the **Token leakage** chapter, topic **Leakage in URLs**, of the **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN** module: learning opaque access tokens in OAuth 2.0, distinguishing them from JWTs, using introspection for verification, and managing scope, audience, expiration, revocation, caching, and fault tolerance.

> **Principle:** **Do not put access tokens or refresh tokens in URLs** as a normal transport method. Use channels and protocols designed for credentials, minimize token privileges, and assume URLs can be observed at multiple layers outside application code.

## 2. Learning Objectives

After this lesson, the reader can:

1. Distinguish the risks when credentials appear in the **URL path**, **query string**, and **fragment**.
2. Explain leakage mechanisms via **Referer**, history, redirects, logs, monitoring, analytics, sharing, browser extensions, and deep links without conflating every mechanism.
3. Correctly read **RFC 6750** regarding Bearer tokens in Authorization headers, form bodies, and URI queries, along with security recommendations in RFC 9700.
4. Distinguish an **authorization code in an OAuth callback** from an **access token or refresh token placed in a callback URL**.
5. Design **Authorization Code + PKCE** and callback handling flows that minimize leakage.
6. Replace passing bearer tokens via URLs with approaches suited for API/web/mobile/BFF and reviewed exception channels.
7. Handle incidents when a token has appeared in a URL: classify, revoke, check cache/introspection, investigate traces, and rotate related credentials.
8. Design logging redaction, negative tests, CI scanning, telemetry, and runbooks to prevent recurrence.

## 3. What components does a URL contain?

An illustrative URL:

```text
https://app.example.com/tokens/RT-DEMO?access_token=AT-DEMO&view=summary#session=FRAGMENT-DEMO
|----- scheme/host -----|--- path ---|------- query --------|-------- fragment ------|
```

| Location | Example | Sent over HTTP when accessing the URL? | Primary risk |
|---|---|---|---|
| **Path** | `/download/AT-DEMO` | Yes, in the request target. | Server/proxy/CDN logs, browser history, copy/paste, tracking. |
| **Query string** | `?access_token=AT-DEMO` | Yes, in the request target. | Request logs, history, redirects, Referer depending on policy, analytics. |
| **Fragment** | `#access_token=AT-DEMO` | **No**, fragments are not sent as part of a normal HTTP request target. | Browser history/UI, same-origin JavaScript, extensions, client-side analytics, copy/paste. |
| **Username/password in URL** | `https://user:secret@host/` | Not an OAuth token transport; handling depends on the client. | Secret exposure via UI, logs, and tooling; do not use. |

**Important:** Just because a fragment is not sent to the server on the initial request **does not mean the fragment is a safe place to store tokens**. Page scripts can read `location.hash`, browser extensions can observe the URL, and users can copy the entire URL including the fragment.

### 3.1. How many systems can a hostname and URL enter?

```mermaid
flowchart LR
    C[Client / Browser] -->|URL path + query| EDGE[CDN / Edge Proxy]
    EDGE --> GW[API Gateway]
    GW --> WEB[Web App / Resource Server]
    EDGE --> LOG1[(Edge logs)]
    GW --> LOG2[(Access logs / APM)]
    WEB --> LOG3[(Application traces)]
    C --> HISTORY[(History / Bookmark / UI)]
    C --> JS[Page JavaScript]
    JS --> ANALYTICS[(Analytics / Error reporting)]
    C --> LINK[Copied links / Screenshots]
```

Fragments can exist on the Client/JavaScript side and in history, but do not travel along `URL path + query` paths to proxies/servers in normal HTTP requests. Assessments must specify **which component sees which part of the URL**, rather than claiming every party sees the full URL at all times.

## 4. Specific risks of query strings

Here is an anti-pattern example:

```http
GET /v1/invoices?access_token=opq_ACCESS_TOKEN_DEMO HTTP/1.1
Host: billing-api.example.com
```

When a query contains an access token, systems that may record the request URL include:

- Reverse proxy, ingress controller, web server access logs.
- CDN, API Gateway, WAF, and load balancers with request logging.
- Application framework access/error logs.
- APM, distributed traces, request breadcrumbs.
- Proxy debugging, HTTP HAR exports, technical support, or ticket attachments.
- Browser history, bookmarks, and URL suggestions.
- Client-side analytics using `location.href`, if data is sent to an analytics receiver.
- Copied, shared, or chat/email-sent links.

**HTTPS does not prevent the receiving endpoint or TLS-terminating proxy from seeing the path/query.** HTTPS protects data in transit when TLS is properly established and verified; it does not turn the request-target into a secret where decrypted.

### 4.1. "Using HTTPS makes query tokens safe" is a false conclusion

Suppose a Client calls `https://tasks-api.example.com/v1/tasks?access_token=T`. TLS can prevent a passive network eavesdropper from seeing the request-target, but the edge proxy handling HTTPS still sees T after decryption; if it logs access URLs by default, T will exist in the logs.

Investigations must distinguish:

- **Passive network observer** not controlling the TLS endpoint.
- **TLS termination proxy** permitted to decrypt HTTP.
- **Operator reading proxy logs** or attacker compromising log storage.
- **Third-party monitoring** receiving request metadata.

These parties have different capabilities; one should not describe "every Internet router reads the query" when proper TLS is in place.

## 5. Risks of the URL path

Some applications assume "a token in the path is not a query so it will not be logged":

```text
https://api.example.com/session/opq_ACCESS_TOKEN_DEMO/resources
```

False. Paths are routinely recorded in:

- The request line of access logs.
- Reverse-proxy/CDN route metrics and error reports.
- Application route parameters, traces, or audits.
- Browser history/bookmarks/copy link.
- Alerting or customer support systems when URLs error.

**Replacing `?token=...` with `/token/...` does not solve the problem.** The path is still part of the request-target and is often even more likely to appear in route diagnostics.

### 5.1. Routes using a token as an identifier are also dangerous

```text
GET /v1/downloads/eyJ...JWT...
GET /sessions/refresh-token-opaque-string
```

Even when a framework hides the query, it can still log the full path. If a token is used as a resource ID, an attacker can pick the token out of APM/dashboards or link previews.

Use an **opaque resource ID that carries no inherent authority** and apply separate authentication/authorization; do not confuse a resource ID with a bearer token.

## 6. Fragment: not sent to the HTTP server, yet still leakable

Example:

```text
https://app.example.com/callback#access_token=opq_ACCESS_TOKEN_DEMO&token_type=Bearer
```

Fragments starting with `#` are processed on the User Agent/browser side. In the HTTP request loading `/callback`, the fragment **is not in the request-target** sent to the server. Hence it is inaccurate to say the origin web server **always** receives the token in the fragment via the initial request's access log.

However:

- JavaScript on the callback page can read `window.location.hash`.
- Third-party scripts running in the page origin/context can read that value.
- Browser extensions and some diagnostic tools can see the URL.
- Browser history, copied URLs, screenshots, or client-side error reports can include the fragment.
- The application might inadvertently convert the fragment into a query/body and send it over the network.
- Deep-link handlers or native applications can receive a URI containing the fragment depending on platform handling mechanisms.

### 6.1. Fragment and Referer

Under normal HTTP/browser behavior, **fragments are not included in the `Referer` field**. Therefore, one should not claim a token in a fragment automatically reaches a third party solely via HTTP Referer.

The real danger of fragments comes from **JavaScript, extensions, UI/history, copy/share, analytics libraries reading `location.href`, or application code actively forwarding the data**.

### 6.2. Why was implicit flow the classic context?

OAuth 2.0 once described the **Implicit Grant** returning access tokens directly to the browser in a URI fragment. Modern security recommendations in **RFC 9700** advise against using the implicit grant to issue access tokens to browsers: tokens are exposed in the front channel and suffer from limitations of that delivery method.

**Prefer Authorization Code + PKCE** according to Client profile. A short-lived, single-use authorization code bound to the Client/PKCE has a different exposure impact than a Bearer access token accepted directly by an RS.

## 7. Referer: when navigation accidentally sends the viewed URL

A sensitive page:

```text
https://app.example.com/callback?access_token=opq_ACCESS_TOKEN_DEMO
```

If this page loads a resource or navigates to another origin, the browser **may** send a `Referer` header depending on **Referrer-Policy**, browser, origin relationship, and request type.

An easy-to-understand example:

```http
GET /pixel.png HTTP/1.1
Host: analytics.example.net
Referer: https://app.example.com/callback?access_token=opq_ACCESS_TOKEN_DEMO
```

This is a **scenario that can happen when policy allows sending the full URL**, not the default behavior of all modern browsers. Many modern browsers default to something close to `strict-origin-when-cross-origin`, typically sending only the **origin** for cross-origin HTTPS→HTTPS; that reduces some risks but does not guarantee safety across all environments, legacy browsers, same-origin requests, or custom policies.

### 7.1. Referrer-Policy options

| Policy | Impact related to URL tokens |
|---|---|
| `no-referrer` | Sends no `Referer` header on applicable requests. Suitable for callback/credential-sensitive pages. |
| `same-origin` | Sends referrer for same-origin; does not send cross-origin. Tokens in queries can still leak to same-origin services/logs. |
| `strict-origin-when-cross-origin` | Usually sends full URL for same-origin, origin only for qualifying cross-origin HTTPS, nothing on HTTPS→HTTP downgrade. |
| `origin` | Sends origin, without path/query. |
| `unsafe-url` | Can send full URL including path/query in many cases, increasing credential exposure risk. |

**Do not use Referrer-Policy as the sole control.** A URL with a token still remains in history, logs, telemetry, and elsewhere. `no-referrer` reduces one leak path; it does not make tokens in URLs safe.

### 7.2. When a callback must load third-party scripts/images

A callback page that loads analytics, tag managers, ads pixels, chat widgets, or error reporters before cleaning the URL can leak tokens via scripts reading `location.href` or referrer depending on environment. OAuth callback handling pages should be **minimal**, avoiding third-party scripts before sensitive data is processed/removed.

### 7.3. Same-origin also carries risks

Even when cross-origin referrers contain only the origin, **same-origin** requests can still carry path/query in `Referer` depending on policy. If the same origin has separate logging systems, static servers, or microservice routes, the token can still appear outside its intended place.

## 8. Browser history, bookmarks, clipboard, and link sharing

A URL containing a token can persist outside the application even if the server does not log it:

- Address bar and autocomplete.
- Browser history, cross-device sync, saved sessions.
- Bookmarks or "Copy link".
- Screenshots and screen recordings.
- Collaboration apps/chat/email auto-generating link previews.
- Bug reports/HAR exports sent by users to support.
- Shared QR codes or deep links.

### 8.1. "The token lives 5 minutes so logs aren't worrying" is not enough

If a token is copied while valid, an attacker can call the API within minutes, and the impact that occurred does not vanish when the token expires.

If the URL contains a **refresh token**, the abuse window can be much longer. Moreover, raw tokens kept in backups/logs still create compliance and forensic risks even after token expiration.

### 8.2. Link previews can trigger unintended requests

A chat app/email client may fetch a link to generate a title/preview image. If the link contains a bearer token in query/path, the previewer can see the token in the URL; some systems may call the endpoint before the user even clicks.

Therefore, do not design **privileged actions** triggered merely by opening a link containing a credential. For account verification/recovery links with one-time tickets, different policies and anti-prefetch/preview protections are needed; see the section on one-time tickets below.

## 9. Redirects and open redirects amplify leakage

An application may receive a URL containing a token and redirect:

```text
https://app.example.com/go?next=https://partner.example.net/landing&token=opq_DEMO
```

If the app builds the redirect target by automatically carrying over the current query or embedding the token into the target URL, the credential can travel to **another origin**. An **open redirect** further lets an attacker control the destination address and exploit the navigation flow.

### 9.1. Distinguishing redirect and Referer

- **Redirect Location:** the server returns `Location` directing the browser to another URL. If the token is put into `Location`, the browser will directly send it to the destination.
- **Referer:** a subsequent request may carry the source page URL per policy; usually excludes fragments.
- **Application forwarding:** JavaScript/native code reads the token itself and builds a new URL.

These are **three distinct mechanisms**. Do not lump them into "redirects always make browsers send all tokens to another domain".

### 9.2. Redirect URI in OAuth

The AS must validate `redirect_uri` against Client registration and profile rules. A Client with an open redirect on its callback path or unchecked `next` handling can cause authorization responses to go to unintended destinations.

Measures:

- Register redirect URIs strictly; avoid broad wildcards for sensitive apps.
- Do not accept `next` as an arbitrary external URL; use allowlists or internal route IDs.
- Do not copy query/fragment containing codes/tokens to the destination.
- Use Authorization Code + PKCE and bind `state`/issuer.
- Remove sensitive callback data from the URL early, before full rendering/third-party code where appropriate.
- Audit scripts, error pages, and URL rewriting at the edge/proxy.

## 10. Authorization code in URL: do not equate with access token

A valid Authorization Code Flow callback typically looks like:

```text
https://app.example.com/oauth/callback?code=CODE_DEMO&state=STATE_DEMO
```

This is **fundamentally different** from:

```text
https://app.example.com/oauth/callback?access_token=ACCESS_TOKEN_DEMO
```

| Attribute | Authorization code in query | Access token in query |
|---|---|---|
| Purpose | Exchanged once at the AS token endpoint. | Presented directly to the RS to access APIs. |
| Lifetime | Short, single-use, bound to Client/redirect and PKCE when applicable. | For the lifetime of the access token; Bearer can be used for multiple requests. |
| If leaked | Still dangerous; PKCE/Client binding limits exchange capability. | Anyone holding the Bearer token can attempt RS calls within granted permissions. |
| Should it be in URL? | Authorization Code responses use query per common flow/profile; must minimize leakage. | Avoid placing access tokens in URLs. |
| After callback | Exchange code at token endpoint then strip query when possible. | Do not use callback URL to transport Bearer tokens. |

**An authorization code is still a short-lived credential that needs protection.** Do not log codes to analytics/logs or expose them thinking "PKCE makes it harmless". PKCE reduces the risk of a stolen code being exchanged for tokens, but does not validate leaking it.

### 10.1. Is `state` an access token?

`state` is typically used to bind the authorization response to the session/request, defending against forms of CSRF/mix-up by design. It is **not an access token** for calling an RS, but it can be sensitive data if it carries session state or user information.

Do not put refresh tokens, Client secrets, or sensitive personal data verbatim in `state`. Use an unguessable value referencing server-side data or a profile-protected structure verified against the initiated session.

### 10.2. Why is PKCE the right layer of protection?

Authorization Code + PKCE (RFC 7636) uses `code_challenge` in the authorization request and `code_verifier` when exchanging the code. If an attacker obtains **only the authorization code**, they cannot necessarily exchange it without the matching verifier.

However, PKCE **does not** protect a Bearer access token leaked in a URL after token exchange; nor does it replace Client authentication for confidential Clients or defend against XSS in the browser runtime.

## 11. Recommended flow: Authorization Code + PKCE

### 11.1. Interaction sequence

```mermaid
sequenceDiagram
    autonumber
    participant U as User / Browser
    participant C as OAuth Client / BFF
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>C: Mở ứng dụng
    C->>C: Tạo state và PKCE verifier/challenge
    C-->>U: Chuyển tới AS authorize URL
    U->>AS: Authorization request với code_challenge
    AS-->>U: Redirect callback?code=...&state=...
    U->>C: Gửi authorization code về callback
    C->>C: Kiểm state, issuer/session và xử lý callback
    C->>AS: Đổi code + code_verifier tại token endpoint
    AS-->>C: Access token và refresh token nếu được cấp
    C->>RS: Authorization: Bearer access token
    RS->>AS: Introspection nếu cache miss
    AS-->>RS: active, aud, scope, exp
    RS-->>C: API response sau authorization
```

In a **BFF** architecture, tokens stay server-side, and the browser gets a protected session cookie. In a public native/browser Client, code exchange must still follow that Client type's profile and protect runtime tokens.

### 11.2. Tokens do not appear in the front-channel callback

The idea: **the browser carries the code**, and the Client/backend exchanges the code via the appropriate token endpoint. The token response must not be placed back into the browser URL as a "convenience" step.

### 11.3. If the callback is an SPA

An SPA can use Authorization Code + PKCE directly as designed by the AS. The callback page must verify `state` and issuer where applicable, process the code once, minimize third-party scripts, and carefully clean the query URL. Even then, tokens in the browser runtime remain exposed to XSS risks; a BFF can reduce exposure depending on the threat model.

## 12. Bearer token transmission methods per RFC 6750

**RFC 6750** defines three Bearer token usage methods: header, form-encoded body, and URI query, each with specific conditions. This **does not mean all three are equally secure**.

### 12.1. Authorization request header: preferred

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_ACCESS_TOKEN_DEMO
```

The **Authorization header** is the recommended method for Bearer tokens. It avoids putting the token into URL paths/queries, though TLS, log redaction, least privilege, and preventing proxies/agents from recording raw headers remain required.

### 12.2. Form-encoded body: only under exact conditions

RFC 6750 permits tokens in an `application/x-www-form-urlencoded` body under restricted conditions (e.g., non-GET, body containing only eligible characters, Client not using it if Authorization header is usable in that situation).

```http
POST /v1/example-action HTTP/1.1
Host: api.example.com
Content-Type: application/x-www-form-urlencoded

access_token=opq_ACCESS_TOKEN_DEMO&action=read
```

This is a **protocol method example**, not a recommendation for designing new APIs. Bodies can also leak if request-body logging/APM/debug is enabled. Do not assume "not in the URL means no redaction needed".

### 12.3. URI query method: described by the standard but **not recommended**

```http
GET /v1/tasks?access_token=opq_ACCESS_TOKEN_DEMO HTTP/1.1
Host: tasks-api.example.com
```

RFC 6750 §2.3 describes the URI query parameter method for compatibility in certain contexts, but emphasizes security shortcomings and **does not recommend** it unless the token cannot be passed in the `Authorization` header or form body.

If forced to use this method, RFC 6750 also mentions cache directives such as **Client sending `Cache-Control: no-store`** and **server returning `Cache-Control: private`**, yet **cache headers do not remove URLs from logs/history**. New systems should avoid this approach and choose another protocol/architecture.

### 12.4. Do not arbitrarily support "all methods simultaneously"

An RS should have a clear authentication contract:

- Do not silently accept `?token=...` just for integration ease.
- Do not let a token in the query **override** a token in the header.
- If a request contains multiple Bearer token transport methods, handle per RFC/profile rules rather than guessing which token is right.
- Do not let the `access_token` URL parameter automatically pass through framework logging/analytics.
- Read credentials via a security middleware with consistent redaction and validation.

## 13. CORS, browsers, and WebSockets are not default excuses for tokens in URLs

### 13.1. CORS

CORS controls whether browser scripts may access cross-origin responses; it **is not a way to protect tokens in URLs**. The `Authorization` header can trigger a preflight, but the proper solution is configuring safe CORS for Client origins, not moving bearer tokens to the query to avoid preflight.

### 13.2. Browser APIs with header limitations

Some channels like native `EventSource` or browser WebSocket APIs have limitations on setting custom Authorization headers directly from JavaScript. That does not make `?access_token=...` a safe choice.

Architectural options to review:

- Backend/BFF acting as intermediary for long-lived channels.
- `HttpOnly`, `Secure`, `SameSite` session cookies with proper boundaries and CSRF/origin checks where appropriate.
- **Short-lived, one-time, resource-bound connection tickets** exchanged via an authenticated endpoint; do not use OAuth access/refresh tokens in URLs.
- Subprotocols or application-layer authentication suited to the protocol, without putting raw long-lived credentials into handshake logs.
- Restricting origin/host, session/capability, and handling reconnects.

**A one-time ticket in a URL is still a credential and can still leak.** If used, it needs an extremely short lifetime commensurate with risk, single-use/exact-resource binding, anti-preview/prefetch protection, log redaction, replay protection, and a threat review. It **reduces blast radius**, not all risk.

### 13.3. Are signed URLs for file downloads completely safe?

Signed URLs in cloud storage/CDNs generally act as **bearer capabilities in URLs**. They can fit bounded tasks when designed with expiration, read-only permissions, object specificity, host/path restrictions, anti-reuse where feasible, and proper logging. Yet the link can still be shared, and possessing the link may suffice to access the file.

**Do not replace an OAuth access token with a long-lived signed URL and consider the issue solved.** A specific threat model and requirements are needed.

## 14. Deep links and mobile callbacks

A mobile app can receive callbacks via a custom URL scheme or app/universal link. Leaks often happen when the app passes access/refresh tokens through URLs between the browser and the app.

### 14.1. Anti-pattern

```text
mytasks://callback?access_token=opq_ACCESS_TOKEN_DEMO
```

Risks:

- Custom scheme handlers can risk hijacking/registration by other apps depending on the OS.
- URLs can appear in logs, debugging, intent/deep-link tracing, or user sharing.
- App instrumentation or measurement SDKs may send links to third parties.
- Browsers forward URLs across OS layers outside the app's full control.

### 14.2. Better approach

- Use Authorization Code + PKCE per best practices for native apps (RFC 8252).
- Prefer OS-permitted redirect mechanisms bound to trusted apps/hosts; verify redirect URI and issuer.
- Receive only the **authorization code**, never pass refresh tokens directly in deep links.
- Exchange the code at the token endpoint over a channel protected per Client profile.
- Store refresh tokens using Keychain/Keystore or an appropriate protected credential store.
- Strip tokens/codes from logs, crash reports, and event analytics.

### 14.3. Do not "switch query to fragment for safety"

Fragments can still be read or logged by browsers/apps and do not solve app-handler/deep-link receiver risks. The right approach is **never transporting OAuth Bearer tokens via deep-link URLs**.

## 15. Email links, invitation links, and password-reset links

Not every URL containing an unguessable string is an **OAuth access token**. Systems may use **invitation tokens, email verification tickets, password-reset tickets**, or download capabilities in URLs.

These tokens are still **functional bearer secrets** and require protection, though their policy and authority differ from OAuth access tokens.

### 15.1. Requirements for one-time links

- Randomly generated with sufficient entropy.
- Short TTL based on risk level, **single-use** whenever possible.
- Grant permissions only for **one target/action**, never reused as general API access tokens.
- Do not perform sensitive side effects solely due to link prefetch/preview; require confirmation or appropriate steps after opening.
- Do not store raw tokens in access logs, email analytics, or error tracking.
- After verification, remove the token from the displayed URL and establish a separate session/authorization per policy.
- Include revocation and anti-replay state if the ticket grants permissions.

### 15.2. Limits of secret-bearing links

Email forwarding, shared mailboxes, compromised inboxes, and link previews can expose links. One-time/short-lived properties mitigate risk but do not guarantee the first opener is the authorized party. For sensitive operations, additional authentication/context binding may be required.

## 16. Leakage via analytics, APM, error reporting, and observability

Often an incident is not caused by a developer intentionally logging tokens, but by **observability systems automatically collecting full URLs**.

For example, an SDK sends:

```json
{
  "event": "page_view",
  "url": "https://app.example.com/callback?access_token=opq_ACCESS_TOKEN_DEMO",
  "user_id": "user-42"
}
```

With the token in the URL, the SDK can send the token to a third party even when server-side application logs do not contain it.

### 16.1. Locations that must be reviewed

| Layer | Fields to check |
|---|---|
| Browser analytics | `location.href`, page URL, query parameters, attribution labels. |
| Frontend error reporting | Current URL, breadcrumbs, navigation history, captured request metadata. |
| Backend APM | `http.url`, `url.full`, request target, and headers. |
| API Gateway/Ingress | Request URI/query, redirect Location, sampled traffic dumps. |
| CDN/WAF | URL logs, threat events, request sampling, cache keys. |
| Web server | Access log `request`, `request_uri`, or equivalent. |
| Service logs | Route path params, query map, exception messages. |
| Support tools | HAR files, screenshots, copied links, client debug reports. |

### 16.2. Redact at the collection point

**Redact as early as possible**: before the URL leaves the process/agent/collector. If the token has entered multiple logging pipelines, deleting it at the final dashboard will not remove tokens from raw ingests, backups, or third-party storage.

### 16.3. Denylist or allowlist?

A denylist of keys `access_token`, `refresh_token`, `token`, `code`, `id_token`, `client_secret` reduces common risks; however, apps might use names like `auth`, `key`, `session`, or encode tokens in the path.

**Better:** an allowlist logging schema recording only necessary URL components (route template, host/operation name), **without recording raw query/path variables** at critical points. In particular, callback and auth routes should be classified as sensitive by default.

## 17. Safe log design: route templates instead of full URLs

### 17.1. Unsafe log example

```json
{
  "method": "GET",
  "url": "/v1/tasks?access_token=opq_ACCESS_TOKEN_DEMO&filter=open",
  "authorization": "Bearer opq_ACCESS_TOKEN_DEMO"
}
```

### 17.2. Recommended log example

```json
{
  "method": "GET",
  "route": "/v1/tasks",
  "request_id": "req-demo-17",
  "issuer_id": "auth-main",
  "auth_outcome": "DENIED_INVALID_TOKEN",
  "query_keys": ["filter"],
  "client_category": "web-bff"
}
```

Do not record raw tokens, even inside `query_keys` if it accidentally holds values; key lists also need whitelisting if keys carry sensitive metadata.

### 17.3. Token fingerprint for forensic correlation

If events sharing the same credential must be linked without storing the raw token:

```text
fingerprint = HMAC_SHA256(
    server_secret_for_audit,
    token_kind + "|" + trusted_issuer_partition + "|" + raw_token
)
```

The HMAC key is protected and rotated per policy. Fingerprints assist correlation and are neither tokens nor proof of bearer possession; they can be sensitive data requiring access control. Do not use raw tokens or high-cardinality fingerprints as metric labels.

### 17.4. Distinguish masking from truncation

Logging `opq_123...` or "the first/last 6 characters of the token" can still expose part of the secret and aid unauthorized correlation. For bearer credentials, **avoid logging any slice of the raw token** without an evaluated security requirement. Use an internal ID or keyed fingerprint.

## 18. Safe query handling and URL cleanup after callback

Once an **authorization code** arrives at a valid callback URL, the app can reduce how long sensitive data appears in the address bar/history by processing early and transitioning to a URL without `code`/`state`.

### 18.1. Idea for SPA callbacks

```javascript
// Minh họa ý tưởng, không phải OAuth client implementation hoàn chỉnh.
const url = new URL(window.location.href);
const code = url.searchParams.get("code");
const state = url.searchParams.get("state");

// Đối chiếu state/session/issuer theo OAuth profile trước khi đổi code.
// Sau khi đã lưu thông tin tối thiểu cần thiết vào phạm vi an toàn,
// làm sạch URL HIỂN THỊ, tránh đưa code/state vào analytics hoặc route khác.
window.history.replaceState(null, "", "/oauth/callback");

// Client tiếp tục authorization code + PKCE exchange theo profile.
```

**Warning:** `replaceState` only alters the displayed URL/current history entry within browser limits; it **does not erase previously recorded data** in proxies, server logs, analytics, network requests, screenshots, or third-party telemetry. Nor does it replace `state`/PKCE verification. Processing order must be designed carefully to avoid losing the code before exchange or breaking URL routing.

### 18.2. Cleaning the token from the URL is not a complete solution

If an app is discovered to have put a Bearer token in the URL, `history.replaceState` can reduce Client exposure **from that moment onward**, yet the token may already have entered multiple systems. The token transport flow must be fixed and **exposed tokens revoked** when compromise risk exists, rather than merely cleaning the address bar.

### 18.3. Callback page protection headers

Useful measures:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'none'
```

These are **illustrative headers**; production CSP must be tailored to the app and compatibility-tested, not copied verbatim as a mandatory baseline. Callback pages should be minimal, loading no third-party SDKs before sensitive data is handled.

## 19. Secure API design: do not accept Bearer access tokens in URLs

### 19.1. Clear contract

An API can enforce rules:

```text
Credential transport:
    HTTPS
    Authorization: Bearer <opaque-access-token>

Disallowed:
    ?access_token=<token>
    ?token=<token>
    /sessions/<raw-access-token>
    #access_token=<token> as API authentication
```

If the framework automatically accepts multiple token transport methods, reconfigure it so **no query fallback exists** outside a reviewed exception. Never silently accept `?access_token=...` when middleware already supports headers.

### 19.2. Safe error responses

Example of an API receiving a policy-forbidden `access_token` query parameter:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{
  "error": "unsupported_credential_transport"
}
```

This is an **illustrative internal error contract**, not a standard RFC 6750 OAuth error. An RS following the OAuth Bearer profile may use appropriate HTTP error codes and `WWW-Authenticate`; the key is **not reflecting the token value in the error body**, not putting the token into redirect URLs, and not logging the raw query.

### 19.3. Beware layers before middleware

If the proxy/ingress already logs the request URI **before the request reaches middleware**, having the API reject query tokens **will not stop leaks into proxy logs**. Redaction must happen at all collection points, and Clients must be prevented from emitting URLs containing tokens at the source.

## 20. Introspection and why leaked tokens stay dangerous when `active=true`

With opaque access tokens, the RS typically queries the AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_ACCESS_TOKEN_DEMO&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "client_id": "tasks-web-bff",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

**`active=true` confirms the AS currently recognizes the token under the caller's contract**; it does not prove the entity sending the Bearer token to the RS is the originally issued Client/user. If an attacker grabbed the token from a URL and calls the Tasks API, introspection can still return `active=true` because the token has not been revoked.

### 20.1. Remaining control layers

The RS must:

1. Trust only the configured AS/issuer/introspection endpoint.
2. Verify `active===true` with Boolean type and required metadata.
3. Verify the **exact** audience for the receiving API.
4. Verify scope/operation and **object/tenant authorization**.
5. Verify expiration and revocation/cache policy.
6. Verify sender binding (DPoP/mTLS) if the token belongs to that profile.
7. Reject if introspection cannot be verified and no valid cache entry exists.

**Scope/audience narrows the fallout of a leaked token; it does not prove no leak occurred.**

### 20.2. Opaque vs JWT when leaked via URL

| Aspect | Opaque bearer access token | JWT bearer access token |
|---|---|---|
| URL leaks raw token | Dangerous: usable as a bearer credential. | Similarly dangerous. |
| Token reader | Cannot easily learn claims from the string. | Can read unencrypted JWT payloads to learn metadata, if a standard JWT. |
| RS verification | Typically introspection at AS. | Can verify signatures/claims offline. |
| Revocation before expiry | AS can return `active=false`; RS cache introduces lag. | If RS checks offline only, needs blocklist/epoch/status check or wait for `exp`. |
| Needs audience/scope | Yes. | Yes. |
| Sender constraint | Can be combined with an appropriate profile. | Can be combined with an appropriate profile. |

**Do not favor one token type solely based on URL leak risk**: transport method, lifetime, revocation, and trust model determine the risk.

## 21. Revoking leaked tokens: distinguishing access, refresh, code, and other credentials

Not all URL leaks are alike. Credentials must be classified before handling.

| Value appearing in URL | Main risk | Priority action |
|---|---|---|
| **Valid access token** | RS access within granted permissions. | Revoke token, check RS cache and API access logs, fix leak source. |
| **Refresh token** | Minting new access tokens long-term if Client binding is bypassed. | Revoke refresh token/family/grant per policy, evaluate issued access tokens. |
| **Authorization code** | Exchanging for tokens while valid if attacker bypasses bindings. | Check code consumed/PKCE/Client binding, handle per policy; reduce log exposure. |
| **DPoP private key/client secret** | Proving sender/Client identity or minting new tokens. | Rotate key/secret, disable/revoke Client/grants by scope, audit issued tokens. |
| **Signed URL / one-time ticket** | Using the link's capability. | Invalidate ticket/object access, assess abuse, and design one-time TTLs. |
| **ID token** | Exposing identity claims and potential misuse by flawed implementations. | Determine OIDC context, do not treat ID token as RS access token; revoke/session actions per policy. |

**Do not just delete the local token**: copies in URL logs may persist and be read by an attacker. If a token was leaked, assess potential usage until revocation/expiry and which permissions were accessed.

### 21.1. RFC 7009 and admin mechanisms

The OAuth revocation endpoint per RFC 7009 lets a Client request token revocation within its authority. An **admin management API** can revoke by family/grant/user/session with RBAC/approvals and auditing, though it is not an all-powerful admin function standardized by RFC 7009.

### 21.2. Revocation effectiveness window

If an RS caches introspection `active=true` with remaining validity, revoking at the AS does not necessarily make the RS reject immediately. A **revocation SLO**, event invalidation, or online check for sensitive APIs must be defined and measured.

### 21.3. Refresh token leaked in URL after rotation

If a refresh token was copied into logs after already being consumed, the AS still needs to handle **reuse/replay**. Do not treat old tokens as completely harmless if the system has wide grace overlaps or source-of-truth state consistency bugs.

## 22. Incident handling: example of a link pasted into a support ticket

Suppose a user reports a bug by sending:

```text
https://app.example.com/dashboard?access_token=opq_DEMO_EXPOSED
```

**This is a credential exposure incident**, not just a UI issue.

### 22.1. Initial triage

- Determine whether the value is a **real raw OAuth token** or a placeholder; do not paste it into new channels.
- Identify token type/owner/issuer/audience/exp via an **authoritative system**, only when the investigator is authorized.
- Check whether the ticket/chat/attachments are indexed, synced, notified, or shared with third parties.
- Assess risk severity and decide on immediate revocation per incident policy.
- Preserve **minimal metadata** such as request/ticket ID, timestamp, and HMAC token fingerprint.

### 22.2. Scope investigation

- Which APIs was the token used to call, and what were the authorization responses?
- Were refresh tokens for the same session/grant exposed?
- Did logs/analytics/APM/CDNs store the URL containing the token?
- Has the token expired/been revoked at the AS, and does any RS cache still treat it as active?
- Did external partners receive the URL/preview?
- Are notifications and restricted access controls needed for the incident/ticket?

### 22.3. Containment

- Revoke the token/family/grant based on credential type and threat model.
- Stop the Client from continuing to emit tokens into URLs; deploy a hotfix or disable the buggy feature per policy.
- Restrict access to exposed records, and redact/delete per authorized and feasible processes.
- Review data retention and third-party processors; do not claim raw tokens vanished from backups without verification.
- Verify RS denial effectiveness within SLO; do not promise "instant revocation on every node" while caches remain valid.

## 23. URL token leakage runbook

### Step 1 — Identify and classify

Determine **path/query/fragment**, credential type, issuer, Client, RS audience, expiry, and where the URL appeared. Do not copy raw tokens into ordinary reports.

### Step 2 — Assess propagation

Check browser/client telemetry, proxy/access logs, CDN/WAF, APM, analytics, support tools, HARs, crash reports, and redirect destinations. Mark each source **confirmed / likely / unknown**.

### Step 3 — Assess current impact

Verify whether the token is still active, whether sender constraints exist, what scopes/audiences it holds, whether the Client/grant can still issue new tokens, and whether suspicious API actions occurred.

### Step 4 — Containment

Revoke appropriately; if a refresh token or Client secret was leaked, take broader action than access-token-only. For lost Client credentials, rotate/disable the credential. Temporarily limit leak surface and prepare notifications per policy.

### Step 5 — Fix root cause

Remove tokens from URLs, migrate to Authorization headers/BFF/code flow, adjust redirects, Referrer-Policy, callback pages, log redaction, and third-party SDKs.

### Step 6 — Handle collected data

Identify where records containing credentials are stored; restrict permissions, redact/delete per law/process and retention. Do not arbitrarily delete audits needed for investigation; nor keep raw bearer tokens indefinitely.

### Step 7 — Verify results

Use synthetic tokens/canaries in test environments to ensure raw URL tokens are no longer logged, callbacks do not call analytics before cleaning URLs, RSs reject revoked tokens within SLO, and Clients do not reintroduce the anti-pattern.

### Step 8 — Close incident

Document timeline, affected assets, leak locations, evidence, impact, revocation/propagation results, owners, and regression tests. Do not publish raw tokens in the postmortem.

## 24. Leak and revocation timeline: understanding latency

Example:

```text
10:00:00  Client mở /dashboard?access_token=T.
10:00:01  CDN/access log nhận URL chứa T.
10:00:02  Analytics SDK gửi current URL chứa T.
10:00:05  Security phát hiện T trong log.
10:00:08  AS commit revoke T.
10:00:10  RS còn cache active=true hợp lệ đến 10:00:15.
10:00:15  RS cache hết hạn, introspect lại -> active=false.
```

Four independent questions:

1. **Where did T appear?** CDN logs, analytics, browser, tickets?
2. **Which parties could read T?** Operators, vendors, attackers who compromised an account?
3. **Was T used outside legitimate flows before revocation?** Check RS audits; do not infer solely from the URL existing.
4. **When does the RS stop accepting T?** Based on actual results and the revocation SLO.

If the AS committed revocation yet the RS still accepts due to an unexpired positive cache, this may be a designed limit or an SLO breach; it **does not mean the AS failed to revoke**.

### 24.1. Revocation does not reverse actions already taken

An access token leaked at 10:00:00 could be used to read data at 10:00:04. Revoking at 10:00:08 **prevents subsequent usage per policy**; it cannot recall information already downloaded or automatically roll back committed transactions.

## 25. Case study A — OAuth callback leaks code via analytics

### 25.1. Context

An SPA uses Authorization Code + PKCE. Callback:

```text
https://app.example.com/oauth/callback?code=CODE_DEMO&state=STATE_DEMO
```

The application initializes the analytics SDK before handling the callback. The SDK sends `location.href` containing code/state to the analytics provider.

### 25.2. Risk assessment

- The value in the URL is an **authorization code**, not an access token.
- Codes are usually short-lived, single-use, and bound to PKCE/Client.
- Leaked codes still require handling, though an attacker cannot exchange the code by default without the verifier/binding.
- State can be session-binding data; it should not leak.
- The analytics provider may store the URL before the app calls `replaceState`.

### 25.3. Remediation

Minimal callback, process code/state early and clean the URL, do not send full callback URLs to analytics, enable `Referrer-Policy: no-referrer` and secure callback headers, verify PKCE/state/issuer, and audit authorization-code reuse. Review retention of data already sent to the vendor and restrict access.

### 25.4. Lesson

**Do not equate a code with a Bearer access token**, yet do not ignore leaks merely because the code is single-use. The actual leak path lay in **Client analytics initialization order**.

## 26. Case study B — Backend puts opaque access token into download URL

### 26.1. Context

A Client wants to download a report and creates a link:

```text
https://reports-api.example.com/files/weekly.csv?access_token=opq_ACCESS_TOKEN_DEMO
```

The link is emailed to staff; the email service generates a preview, and the gateway and CDN log the query. Another employee can see the full URL in a ticket.

### 26.2. Impact

The Bearer access token can be replayed against the Reports API while still active with matching audience and scope. Anyone reading the link may download more than just that file if the token carries broader scope (e.g., `reports:read` applying to many reports alongside weak business authorization).

### 26.3. Design fix

Prefer requiring authenticated Clients to send `Authorization: Bearer T` over HTTPS to download files, or use a BFF/proxy. If a downloadable link must be shared, consider a **one-time or short-lived resource-specific ticket** (not an OAuth access token), with policies for prefetch, expiry, object scope, and revocation.

### 26.4. Mitigating impact

The RS must verify owner/tenant/report permissions and exact scope/audience. Never let a `reports:read` token become "permission to download any file" just because the API received a valid token.

## 27. Case study C — Mobile deep link contains refresh token

### 27.1. Context

A native app performs login in a browser, then the web backend redirects:

```text
mytasks://login-success?refresh_token=opq_REFRESH_TOKEN_DEMO
```

The app author wanted to "pass the token into the app to save one more API call". This is an anti-pattern with a large blast radius: refresh tokens can live long and be used to obtain new access tokens.

### 27.2. Risks

- The URI can be observed by app handlers/SDKs/debuggers.
- The token can be written to OS logs/crash analytics depending on platform.
- Potential leakage via app links, clipboard, screenshots, or error reporting.
- If the Bearer token is not sender-bound and AS Client binding is weak, an attacker can refresh access tokens.

### 27.3. Remediation

Use Authorization Code + PKCE for native apps (RFC 8252), have the callback carry the **code** rather than the refresh token, and let the app exchange the code via the appropriate token endpoint. Store refresh tokens in protected storage with rotation/sender constraint and revocation policies. Revoke exposed refresh tokens according to scope.

## 28. Case study D — Misconfigured Referrer policy

### 28.1. Context

A legacy app still has URLs containing credentials in the query and a policy permitting full URLs on navigation. The page loads third-party resources.

### 28.2. Observation

Some requests have:

```http
Referer: https://legacy.example.com/view?access_token=opq_ACCESS_TOKEN_DEMO
```

Traces were confirmed in request logs of an audited destination. Do not assume all browsers send full referrers; investigations determine **actual policies and requests**.

### 28.3. Remediation

- Fix the **root cause**: stop putting access tokens in URLs.
- Temporarily mitigate with `Referrer-Policy: no-referrer` on sensitive pages.
- Remove third-party resources before URL cleanup.
- Revoke leaked tokens, inspect logs/vendor retention, and verify RS enforcement.
- Add regression tests measuring actual referrers across supported browser environments.

## 29. Common design mistakes

| Mistake | Why unsafe | Fix |
|---|---|---|
| `?access_token=T` for GET APIs. | Queries enter many logs/history/analytics. | Authorization header with TLS and redaction. |
| Moving T from query to path. | Paths are still logged and shared. | Do not put raw tokens in URLs. |
| Putting T in fragment so "server doesn't see it". | JS/extensions/history/analytics can still see it. | Code+PKCE; token exchange over proper channel. |
| Using HTTPS and treating URLs as secret. | TLS terminators and endpoints still see URLs. | Protect at application/observability layers. |
| Disabling referrer while keeping tokens in URL. | Blocks only one leak path. | Remove tokens from URLs, clean logs and Client flows. |
| `replaceState` after analytics already ran. | SDK may have already sent the URL. | Minimal callback, clean/avoid collection upfront. |
| Logging raw `request_uri` on every request. | Accidentally captures tokens/queries/codes/tickets. | Route templates and allowlisted metadata. |
| SDK sends `location.href` by default. | Sensitive URLs leave the application. | Sanitize before capture/omit callback routes. |
| `access_token` in emailed download links. | Link previews/forwarding expose API credentials. | Resource-specific short-lived ticket/BFF. |
| Refresh token in mobile deep links. | Long-lived credential passes through URL handlers. | Native code flow + PKCE. |
| Revoking only access token when refresh token also leaked. | Attacker keeps minting new tokens. | Revoke family/grant and review Client credentials. |
| Treating `active=true` as authenticating the token holder. | Stolen Bearer tokens can still be active. | Sender constraints when appropriate, scope/audience/object policies. |
| Unbounded introspection cache TTL. | Revoked tokens continue to be accepted by RS. | TTL/SLO and invalidation. |
| Believing clearing dashboard logs deletes all leaks. | Raw ingests/backups/vendors may remain. | Data mapping, remediation/retention, and audit. |
| Enabling query Bearer fallback "for compatibility". | Preserves old attack surface. | Planned Client migration, alerts, and disable fallback. |
| Signed URLs with very long TTLs. | URLs remain bearer capabilities. | Resource/lifetime/one-time controls per risk. |
| Using the same unlimited access token for Tasks and Billing. | One leak widens blast radius. | Narrow scope/audience and appropriate TTLs. |

## 30. URL leakage prevention test matrix

Testing must verify **how tokens are transported and what data is stored**, not merely that an API returns HTTP 200.

| # | Scenario | Expected outcome |
|---|---|---|
| 1 | Client sends Bearer token in `Authorization` header. | RS verifies validly, does not reflect token into URLs. |
| 2 | Client sends `?access_token=T` to an RS forbidding query method. | Rejected per contract, raw T not logged. |
| 3 | Client sends `/v1/token/T`. | Route does not accept raw Bearer tokens, value not logged. |
| 4 | Client sends both header and query token. | Does not pick a token arbitrarily; consistent error/contract handling. |
| 5 | HTTPS request through proxy with URL query T. | Proxy logging redacts or omits query. |
| 6 | CDN/WAF access logs. | Contain no bearer/refresh tokens in URLs. |
| 7 | APM collecting `http.url`/`url.full`. | Mask/drop sensitive params, do not keep full raw URL. |
| 8 | Frontend analytics callback page-view. | Does not send `code`/`state`/token to vendor. |
| 9 | Browser history after callback. | Displayed URL cleaned per flow, no Client-created token stored. |
| 10 | Browser `location.hash` contains token. | Security test fails for implicit-style token delivery. |
| 11 | Third-party script reading URL before callback cleanup. | Callback script isolation or order prevents leak. |
| 12 | Cross-origin request with `Referer`. | Sensitive callback policy restricts properly, does not leak query. |
| 13 | Same-origin request after callback. | Does not expose query tokens via Referer/logs. |
| 14 | Redirect `Location` from callback. | Does not copy sensitive tokens/codes/queries to target. |
| 15 | Open redirect parameter `next`. | Unapproved external destinations rejected. |
| 16 | Code Flow callback `?code=C&state=S`. | Client verifies state/PKCE/issuer, processes once. |
| 17 | Authorization code replayed. | AS rejects and applies code reuse policy. |
| 18 | Refresh token in query. | Tests/scanners detect and block Client from emitting URL. |
| 19 | Refresh token in native deep link. | RT not transported via callback URL. |
| 20 | OAuth access token in email link. | Do not generate link; use resource-bound capability instead if needed. |
| 21 | One-time ticket accessed by email link-preview. | No dangerous action executed on prefetch alone; safe redemption policy. |
| 22 | Signed download URL forwarded. | Rights limited to granted object/time/action, not an OAuth API token. |
| 23 | Active token leaked in ticket. | Incident workflow revokes and assesses blast radius. |
| 24 | Token revoked while RS cache `active=true`. | Accurately measures revocation SLO, does not promise instant. |
| 25 | Expired token in URL. | RS rejects per expiration; handles retained credential exposure. |
| 26 | `Authorization` header appearing in logs. | Redaction covers headers too, not only URLs. |
| 27 | API error reflecting query token in body. | Error response contains no token. |
| 28 | Error/stack trace recording raw request URL. | Exception sanitizer/route template works. |
| 29 | Technical support HAR file. | Sanitization process before ticket/upload. |
| 30 | Browser extensions/third-party scripts on login page. | Review risk surface, minimal callback, CSP. |
| 31 | Mobile crash reports logging deep-link URI. | Tokens/codes redacted/omitted. |
| 32 | CI scanner searching `access_token=` in source URL patterns. | Alerts and blocks new anti-patterns per policy. |
| 33 | Automated test capturing request-target. | No token in path/query, including redirect chains. |
| 34 | BFF returns token via redirect URL to browser. | BFF does not put tokens in `Location`. |
| 35 | Multiple issuer callback. | Issuer validation, does not exchange code with wrong AS. |
| 36 | Wrong-audience token presented by attacker at Billing API. | RS rejects even if AS might return active=true for Tasks. |
| 37 | Token with valid scope but wrong tenant/object. | Business authorization rejects. |
| 38 | Opaque token leaked in URL, AS introspection unavailable. | RS fails closed without valid cache. |
| 39 | URL with unusual query param name carrying secret. | Logging allowlist/structural redaction prevents leak, not just denylist. |
| 40 | Long token URL-encoded/double-encoded. | Sensitive credential handling detects or avoids logging raw URL. |
| 41 | Redirect from HTTPS to HTTP. | Do not send bearer tokens or sensitive authorization codes over wrong channel; policy/TLS blocks. |
| 42 | CDN caching response for bearer URL. | Proper cache policy, no sharing private data across users. |
| 43 | Bearer token with DPoP/mTLS sender binding. | Attacker with token string alone cannot use it without proof/cert. |
| 44 | Attacker holds both token and sender key. | Do not treat binding as sufficient; revocation/expiry/monitoring still operate. |
| 45 | Chat preview auto-fetching URL with token. | No OAuth tokens in URLs; one-time links trigger no sensitive actions automatically. |
| 46 | Analytics vendor holding old URLs. | Remediation evaluates data retention/contracts, does not claim every copy deleted. |
| 47 | Admin revokes token, RS in two regions. | Verify RS rejects within SLO after commit. |
| 48 | Refresh family revoked. | No new access tokens issued from leaked RT. |
| 49 | URL without token but `state` containing PII. | State carries no PII/plain secrets; telemetry filters callback params. |
| 50 | App copy link/share functionality. | Does not inject credentials into shared URLs. |

### 30.1. Synthetic-token testing without creating real leaks

Replace production tokens with a clearly identifiable **fake canary token** in tests:

```text
CANARY_DO_NOT_ACCEPT_AS_TOKEN_001
```

Automatically scan request targets, logs, analytics payloads, redirect URLs, and error reports in the test environment. A test passes when the canary **never leaves allowed scopes** and the Client does not produce bearer-token URLs; never use canary values as credentials with real permissions.

### 30.2. Browser URL/referrer testing

Must verify:

- Browsers with different default policies and the application's Referrer-Policy.
- Same-origin/cross-origin redirects.
- Third-party scripts/analytics initializing before and after callback cleanup.
- Fragment vs query/path in the HTTP request-target.
- Copy/share and history behavior verifiable in the test environment.

Do not extrapolate referrer results from a single browser or report "fragments are sent in Referer" contrary to standard behavior.

## 31. Detection and alerting for tokens in URLs

### 31.1. Usable signals

| Signal | Handling suggestion |
|---|---|
| Increase in requests with query keys `access_token`, `refresh_token`. | Alert against anti-pattern, without logging values. |
| Callbacks carrying `access_token`/`id_token` in disallowed front channels. | Security alert for wrong/deprecated flow. |
| Edge logs containing canary tokens in URLs. | Fix logging/Client, review data storage. |
| Analytics ingest callback URLs containing `code`. | Disable/sanitize, remediate with vendor. |
| URL redirects passing sensitive params to non-allowlisted origins. | Block redirect and audit. |
| Token revoked after exposure yet RS still accepts past SLO. | Invalidation/caching incident. |
| Refresh token reused after appearing in URL. | Investigate replay/family compromise. |
| Surge in unusual API calls using leaked token. | Triage access-token theft and data impact. |

### 31.2. Do not collect raw tokens just to detect

Detectors can inspect **query parameter names, route templates, and pattern existence** without recording raw values. If a pipeline receives raw URLs in memory for processing, redaction at the agent/edge must occur before export.

Generate HMAC fingerprints in authorized systems if forensic correlation is needed; do not put high-cardinality fingerprints into every metric label.

## 32. Design review checklist when URLs carry credentials

Before approving a new flow, answer:

1. Does the URL contain an **OAuth access token, refresh token, authorization code, state, or one-time ticket**?
2. Is that component in the **path, query, or fragment**?
3. Does the URL pass through browser history, redirects, analytics, referrers, copy links, email/chat, or deep links?
4. Which URL fields do the CDN, gateway, WAF, reverse proxy, server logs, and APM record?
5. Where does TLS terminate, and who is authorized to read the request-target after TLS termination?
6. Is the proper **Authorization header** used to send Bearer access tokens to the RS?
7. Is URI query bearer fallback enabled for legacy compatibility?
8. Can it be replaced with **Authorization Code + PKCE** or BFF/session cookies?
9. If using a one-time ticket, are permissions restricted by resource/action/expiry with replay protection?
10. Are there protections against link previews/prefetches triggering unintended privileged actions?
11. Does the callback run third-party scripts, error reporters, or analytics before cleaning the URL?
12. Is there an appropriate `Referrer-Policy` for credential-handling and callback pages?
13. Are there open redirects, untrusted `next` parameters, or query copying to `Location`?
14. Does native/mobile put refresh tokens in custom-scheme callbacks?
15. Does the token have minimal scope/audience/lifetime to reduce blast radius if leaked?
16. Are DPoP/mTLS sender constraints verified at the proper AS/RS?
17. When a leaked token is revoked, how is RS introspection cache bounded to meet SLO?
18. Are there processes to clean/restrict credential-bearing data across logs, vendors, HARs, and backups?
19. Are there negative tests proving **no token URLs are created** and **no raw URLs are logged**?
20. Is there an incident runbook distinguishing access tokens, refresh tokens, authorization codes, and signed links?
21. Could ticket handlers accidentally copy tokens into other tools?
22. Are there metrics/alerts detecting sensitive callback queries **without collecting raw credentials**?

## 33. Self-check questions

**1.** An opaque access token cannot be decoded. Is putting it in a URL safe?  
**Answer:** No. The token is still a Bearer credential; anyone holding the token string can attempt RS calls within granted permissions.

**2.** Do tokens in URL queries pass through HTTPS proxies?  
**Answer:** Proxies acting as TLS endpoints can see the request-target after decryption and may log the query. A passive network eavesdropper under proper TLS will not automatically see the full query.

**3.** Does changing `?access_token=T` to `/tokens/T` eliminate the leak?  
**Answer:** No. Paths are also routinely logged, saved in history, and shared.

**4.** Does a fragment `#access_token=T` appear in the initial HTTP request to the web server?  
**Answer:** No, fragments are not part of a normal HTTP request-target; however, JS, extensions, history, copy/share, and analytics can still expose them.

**5.** Does HTTP `Referer` always send the full query to third-party origins?  
**Answer:** No. It depends on Referrer-Policy/browser/request context; many modern browsers reduce cross-origin referrers to origin only. Actual behavior must be tested rather than assumed.

**6.** Does HTTP `Referer` normally contain fragments?  
**Answer:** No. Fragments are stripped from referrers; fragment risks typically arise from Client scripts/extensions/history and apps actively transmitting them.

**7.** Can we use `Referrer-Policy: no-referrer` and keep access tokens in URLs?  
**Answer:** You should not. That header only mitigates one leak path and does not stop logs/history/analytics/copied links.

**8.** Is a `?code=C&state=S` callback the same as `?access_token=T`?  
**Answer:** No. Codes are single-use, short-lived, and PKCE/Client-bound; Bearer access tokens are used directly at the RS. Still, code/state require protection and minimized log exposure.

**9.** Does PKCE protect an access token placed into a URL after token exchange?  
**Answer:** No. PKCE protects the authorization code flow; a leaked access token remains a credential.

**10.** Does RFC 6750 describe the query method, and should it be used?  
**Answer:** It describes the URI query method (§2.3) but does not recommend it due to security risks; prefer the Authorization header.

**11.** Does `Cache-Control: no-store` automatically remove access tokens from CDN access logs?  
**Answer:** No. HTTP caching control and logging are two separate mechanisms.

**12.** Can a BFF return a refresh token via a redirect URL for the browser to store?  
**Answer:** It should not. BFFs usually keep tokens server-side and use protected session cookies; returning tokens via `Location` exposes credentials.

**13.** Are signed URLs for downloads completely safe because they are signed?  
**Answer:** No. They can be Bearer capabilities; anyone holding a valid link can download within granted limits. TTLs, object binding, anti-abuse, and logging limits are needed.

**14.** A browser WebSocket Client cannot set custom Authorization headers. Should we put the raw refresh token in the query?  
**Answer:** No. An alternative architecture is needed, such as BFF/session or a reviewed short-lived one-time connection ticket, never OAuth refresh tokens in URLs.

**15.** An analytics SDK already sent the full callback URL before the app called `replaceState`. Is the token safe?  
**Answer:** Not yet. Data may have already reached the vendor; cleaning the URL does not undo what was sent.

**16.** An admin revoked a leaked token at the AS. Why might the RS still accept it for a few seconds?  
**Answer:** RS/AS introspection caches and propagation have latency; measure against the revocation SLO.

**17.** The token leaked in a URL is a refresh token. Is revoking just one access token enough?  
**Answer:** No. The attacker can obtain new access tokens; the refresh family/grant must be revoked per policy and related tokens reviewed.

**18.** Should we log the first 6 characters of a raw token for investigations?  
**Answer:** Avoid in routine logging. Use internal IDs or managed HMAC fingerprints for correlation without exposing part of the secret.

**19.** RS introspection returns `active=true` for an access token taken from a URL. Does that prove the caller is the legitimate Client?  
**Answer:** No. With Bearer-only tokens, `active=true` describes token state, not the identity of the party holding the token.

**20.** A Client sends a Tasks token to Billing, and the AS returns active true. Should Billing accept it?  
**Answer:** No. Billing must verify exact audience and operation/scope/object authorization.

**21.** If a URL leak entered multiple backups, can we claim it is "completely deleted" after clearing the dashboard?  
**Answer:** No. Raw ingests, retention, and vendor copies/backups must be checked; revocation stops token usability per policy but does not prove data was deleted everywhere.

**22.** What is the most important test to prevent recurrence?  
**Answer:** Verify no OAuth bearer tokens appear in URLs at any Client/redirect/API step, verify redaction at every logging hop, and test revocation/introspection when synthetic tokens leak.

## 34. Standards References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer tokens, Authorization header (§2.1), form body (§2.2), URI query (§2.3), and security considerations.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code/Implicit grants, token response and redirect URI, Client/AS/RS roles.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): PKCE, mitigating authorization code interception.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): native authorization flow, external user-agent, and redirect handling.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): minimizing token leakage, deprecating implicit grant, protecting refresh tokens and Clients.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection `active`, metadata, and caller authorization.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and related token validity.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource/audience limiting blast radius when tokens leak.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens and mTLS identity.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender binding reducing risk of copied access/refresh tokens without keys.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access tokens differ from opaque in validation/revocation, not in the risk of raw Bearer tokens placed in URLs.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): reducing issuer mix-up in multi-AS callbacks.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT type/key/issuer/audience validation and token confusion.

**Conclusion:** **Leakage in URLs** is a common design risk when access tokens, refresh tokens, or other secrets enter the **path, query, or fragment**. Queries/paths can reach proxy/server logs; fragments do not travel in normal HTTP request-targets yet can still be exposed by browser scripts, extensions, history, or analytics. **HTTPS, Referrer-Policy, and cleaning URLs with `replaceState` do not replace removing tokens from URLs architecturally.** For OAuth APIs, prefer **`Authorization: Bearer` over TLS**, with appropriate **Authorization Code + PKCE/BFF** so tokens are not transported via the front channel. When a leak occurs, **classify the token, restrict access to exposed copies, revoke the proper family/grant/token, check introspection/cache SLO, and fix every logging/redirect/analytics hop**. Whether tokens are opaque or JWT, scope, audience, lifetime, sender constraints, authorization at the RS, and fail-closed behavior remain essential protective layers.
