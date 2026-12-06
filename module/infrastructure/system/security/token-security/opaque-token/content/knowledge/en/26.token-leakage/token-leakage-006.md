# Leakage in Browser History

**Chapter:** Token leakage  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In OAuth 2.0, an **opaque access token** is a credential typically formatted as a random string carrying no claims that a Resource Server (RS) can read on its own. Upon receiving the token, the RS usually verifies its state with the **Authorization Server (AS)** via **token introspection (RFC 7662)**. Even without reading the token's contents, anyone obtaining a still-valid **raw bearer token** can attempt to use it at an API with a matching audience/scope. Thus, **where the token appears** matters just as much as issuance and verification mechanisms.

**Leakage in browser history** occurs when a sensitive credential is placed into a URL that the browser can display, record, or synchronize in navigation history. URLs can also be copied into bookmarks, clipboards, screenshots, crash reports, analytics, reverse proxy logs, or partially transmitted via HTTP `Referer`. Whether and how URLs are recorded/synced and for how long varies across browsers, settings, private modes, and navigation patterns; **do not rely on a specific browser not saving URLs to protect tokens**.

**Core principle:** **never place access tokens, refresh tokens, or long-lived credentials in URLs**, whether in query, path, or fragment. For APIs, prefer **`Authorization: Bearer <token>` over HTTPS per RFC 6750**; for browser applications, use the **Authorization Code + PKCE** flow or an appropriate **Backend for Frontend (BFF)** architecture. Both must still handle the **authorization code** on the callback carefully, as the code briefly appears in the URL and is also a credential that can be abused if leaked.

This lesson walks through **URL/history mechanics**, indirect leak paths, limitations of `history.replaceState` and `Referrer-Policy`, OAuth flow choices, protecting introspection/caches/revocation, response procedures, and practical test suites.

## 1. What does browser history store, and why are tokens in URLs dangerous?

A URL can be divided into:

```text
https://app.example.test/callback?access_token=TOKEN_VALUE#section
|_____| |______________| |_______| |________________________| |_____|
 scheme       host          path            query             fragment
```

Browsers use URLs for navigation, displaying addresses, and managing **session history** entries. Some browsers also maintain **long-term browsing history**, session restoration, cross-device sync, or URL suggestions. How those components store queries/fragments and for how long **depends on browser and configuration**, yet the application cannot control every copy.

When a **bearer access token** appears in a URL, the risk goes beyond "someone glancing at the address bar". The URL can be:

- Saved to history entries or session restoration, and later viewed by someone else using the same browser profile.
- Copied when a user clicks **Copy link**, creates a bookmark, shares via chat, or takes a screenshot.
- Recorded in **access logs** of web servers, reverse proxies, CDNs, or WAFs if present in the HTTP request's query/path.
- Sent to **analytics, APM, error reporting, session replay, and link preview** tools when they collect the current URL.
- Exposed via **`Referer`** under certain conditions, especially during same-origin navigation or asset loads; modern referrer policies can restrict cross-origin exposure yet do not make token-bearing URLs safe.
- Read by browser extensions, same-origin scripts, or endpoint malware, depending on permissions and environment.

**Consequence:** someone holding just the copied URL may also hold the raw access token. For unexpired, unrevoked Bearer tokens, the RS may return `active: true` on introspection. **Opaque does not mean useless when exposed.**

### Browser history differs from HTTP caches and storage

| Component | What does it hold? | What not to confuse |
|---|---|---|
| **History/session history** | URLs or navigation states saved by the browser according to its behavior. | `Cache-Control: no-store` **does not automatically erase history**. |
| **HTTP cache** | Responses that may be stored per cache policy. | An uncached response **does not guarantee the request URL was never logged**. |
| **localStorage/sessionStorage/IndexedDB** | Application data written to Client-side storage. | Not history; still faces XSS, extension, and shared script privilege risks. |
| **Cookies** | Session data automatically attached to requests per domain/path/SameSite. | `HttpOnly` cookies reduce JavaScript access, yet still require CSRF/session protection and must not be confused with OAuth access tokens. |
| **Server/proxy logs** | Request URLs, statuses, metadata, and headers depending on config. | `history.replaceState` **cannot delete** copies already in logs. |

**Do not use a measure at one layer to claim another layer is solved.**

## 2. Which OAuth data types must not appear in history?

Not every value in an authorization redirect carries the same risk. Evaluate by reusability and disclosed content:

| Value | Role | Risk when in URL/history |
|---|---|---|
| **Access token** | Credential Client presents to RS to access resources. | With active bearer tokens, anyone with a copy can attempt calls for matching audience/scope; **high protection priority**. |
| **Refresh token** | Credential used at AS to obtain new access tokens. | Can extend access duration; **never place in URLs**. |
| **Authorization code** | Short-lived, single-use credential exchanged for tokens at AS. | If captured before exchange, may be attempted; **PKCE, Client binding, short TTL, and one-time use** reduce exploitability. |
| **ID token** | Identity token in OpenID Connect, potentially holding user claims. | Can expose personal/session info; **do not use instead of access tokens for APIs**, nor assume URLs are safe for it. |
| **`state`** | Binds authorization request to callback, aiding CSRF protection by design. | May appear in callback; must be unguessable and contain no raw secrets/PII. |
| **`nonce`** | In OpenID Connect, binds ID tokens to requests per profile. | Do not use as arbitrary secret/PII storage; generate/verify properly per flow. |
| **Session identifiers or magic link tokens** | Session/login credentials outside pure access tokens. | Can also leak and be replayed; require short lifetimes, one-time use, and URL cleanup by design. |

**An authorization code in a query is not equivalent to an access token in a query.** Codes appear as part of the standard Authorization Code flow; hence **minimize dwell time and remove them from the displayed URL early**, rather than putting access tokens directly into callbacks to "avoid codes".

### One URL can contain multiple secrets

```text
KHÔNG AN TOÀN:
https://app.example.test/welcome?access_token=opa_DEMO&refresh_token=R_DEMO

KHÔNG AN TOÀN:
https://api.example.test/orders?token=opa_DEMO

KHÔNG AN TOÀN:
https://app.example.test/#access_token=opa_DEMO&token_type=Bearer

CẦN XỬ LÝ CẨN THẬN:
https://app.example.test/auth/callback?code=CODE_DEMO&state=STATE_DEMO

URL ĐIỀU HƯỚNG SAU KHI XỬ LÝ:
https://app.example.test/app/orders
```

All tokens, codes, and values in the examples are **placeholders**, not real credentials. The "post-processing" URL has only a non-sensitive path; the Client/BFF holds credentials in channels suited to the architecture.

## 3. Query, path, and fragment: distinct leakage paths

### 3.1. Tokens in query strings

```http
GET /orders?access_token=opa_DEMO_TOKEN HTTP/1.1
Host: api.example.test
```

The query string is part of the **request-target** sent to the web server over HTTP. Even with HTTPS, **TLS-terminating** components like servers/proxies/CDNs/WAFs can see the URL and write it to logs. The URL can also enter history, analytics, clipboards, or referrers.

**RFC 6750** describes passing bearer tokens in a URI query parameter, yet **does not recommend** this method due to URL-related security risks including logs and history. New designs should use the `Authorization` header as specified rather than treating "RFC supports the syntax" as proof of safety.

### 3.2. Tokens in paths

```text
https://api.example.test/token/opa_DEMO_TOKEN/orders/42
```

Moving a token from query to path **does not eliminate risk**: paths can still end up in browser history, server logs, CDN cache keys, monitoring systems, and shared URLs. URL routing may even carry tokens through more application layers.

### 3.3. Tokens in fragments (`#...`)

```text
https://app.example.test/callback#access_token=opa_DEMO_TOKEN
```

Per URL/HTTP semantics, **fragments are not sent by browsers as part of the HTTP request-target** when fetching the initial resource from the server. This **reduces one request-target leak vector** compared to query/path, yet **does not make fragments a safe place to store access tokens**.

Fragments can still:

- Appear in the address bar and in URLs users copy/share.
- Be read via `window.location.hash` by JavaScript allowed to run on the page.
- Appear in navigation info, session history, or Client-side records depending on browser/app behavior.
- Be captured by third-party code, extensions, or XSS with URL access.

**Fragments are excluded from HTTP `Referer` per referrer semantics**, yet this **does not stop** scripts/analytics from reading the fragment and sending it in a separate telemetry request. Therefore, advice to "move the token after `#` so it won't be logged" is inadequate.

### Quick matrix

| Location in URL | Sent to server in initial HTTP request-target? | Can appear in displayed URL/history? | Readable by page JavaScript? |
|---|---|---|---|
| **Query `?token=...`** | **Yes**. | **Yes**, depending on browser storage behavior. | **Yes**, via `location.search`/`location.href`. |
| **Path `/token/...`** | **Yes**. | **Yes**. | **Yes**, via `location.pathname`/`location.href`. |
| **Fragment `#token=...`** | **No** via initial HTTP request-target. | **Possibly**, depending on history/navigation. | **Yes**, via `location.hash`/`location.href`. |
| **Authorization request header** | Not in URL; sent as a separate HTTP header. | **Not via URL history mechanism**. | Scripts may hold tokens in memory if self-managed; XSS risks remain. |

**HTTPS encrypts transport**; it does not change the fact that trusted endpoints or auxiliary systems can see and record request URLs.

## 4. Path of a token-bearing URL in the browser

A single "history leak" can spread across many components:

```mermaid
flowchart LR
    U["URL chứa token"] --> H["Thanh địa chỉ / session history"]
    U --> Q["Server / reverse proxy request log"]
    U --> J["Script / analytics / APM"]
    H --> SY["Browser sync / shared profile"]
    H --> CP["Bookmark / copy link / screenshot"]
    J --> EX["Telemetry storage / vendor"]
    Q --> SI["Centralized logs / SIEM"]
    CP --> AT["Người nhận link không được phép"]
    EX --> AT
    SI --> AT
    AT --> RS["RS: replay bearer token nếu active"]
```

This diagram illustrates **possible channels**, not claiming every browser auto-syncs all URLs or every analytics service records tokens by default. Inspect actual configurations and treat disseminated copies as **hard to delete completely from a single point**.

### Exposure timeline example

```text
T0: AS phát opaque bearer token A, exp = T0 + 600 giây
T1: App điều hướng đến /callback?access_token=A
T2: Trình duyệt hiển thị URL; proxy và script có thể quan sát URL
T3: App dùng history.replaceState() để bỏ query khỏi URL hiện tại
T4: Token A đã từng được log/copy/sync trước T3 (có thể)
T5: Một bên không có quyền tìm thấy bản sao A và thử gọi RS
T6: RS introspect A -> active=true nếu chưa hết hạn/thu hồi
```

**Cleaning the URL at T3 is a mitigation**, not proof that the token never leaked at T2 or that copies were revoked. For bearer tokens, the response after discovering a leak is **revoking/replacing the credential**, not just removing it from the address bar.

## 5. HTTP `Referer`: practical risks and limits

When a page loads resources or navigates to another URL, the browser can send `Referer` indicating the previous page's URL, depending on **Referrer-Policy** and browser rules. The standard HTTP header is spelled **`Referer`** (historical typo); the policy header remains **`Referrer-Policy`**.

### Referrer leakage scenario

Suppose the current page is:

```text
https://app.example.test/callback?access_token=opa_DEMO_TOKEN
```

A same-origin script/link/resource can trigger a request whose `Referer` includes the **path and query** of the source URL per policy. If the destination endpoint's logs record `Referer`, the raw token can be copied once more.

```http
GET /assets/app.js HTTP/1.1
Host: app.example.test
Referer: https://app.example.test/callback?access_token=opa_DEMO_TOKEN
```

This is an **example of policy conditions allowing full URLs**, not a guarantee every browser always sends this exact header.

### Do not say "every cross-origin link leaks the full query"

Many modern browsers default to something near **`strict-origin-when-cross-origin`**: same-origin requests can receive fuller referrer URLs, whereas **cross-origin** HTTPS → HTTPS requests typically receive only the origin; HTTPS → HTTP is restricted. However, policies can be **configured differently**, browsers/versions differ, and leaks via scripts, telemetry, logs, or copied URLs remain.

**Fragments are excluded from HTTP `Referer`.** For queries/paths, however, never assume "modern browsers definitely hid the token" without checking policies and other logging sources.

### Referrer-Policy reduces but does not erase history risk

```http
HTTP/1.1 200 OK
Referrer-Policy: no-referrer
Content-Security-Policy: default-src 'self'; script-src 'self'
Cache-Control: no-store
```

In this example, `Referrer-Policy: no-referrer` instructs the browser **not to send referrers** from the returned document per policy, while CSP restricts script sources per illustrative config. `Cache-Control: no-store` governs HTTP caching. **None of these three headers automatically clears browser history** or removes token copies already written to server logs before the response arrived.

To limit referrers on a specific link, applications can use `rel="noreferrer"` or equivalent policies, though **this does not make credential-bearing URLs safe to share**.

## 6. OAuth Implicit Flow: why fragments are no longer a suitable strategy

The historical OAuth 2.0 **Implicit Grant** could return **access tokens directly in the fragment** of the redirect URI:

```text
AS -> browser:
https://app.example.test/callback
    #access_token=opa_DEMO_TOKEN
    &token_type=Bearer
    &expires_in=600
    &state=STATE_DEMO
```

In this form, the access token appears **directly in the browser environment** before the application has a chance to use or safeguard it. Even though the fragment is not sent in the initial HTTP request, authorized JavaScript and Client-side components can read it; users can also accidentally copy the URL with the token.

**OAuth 2.0 Security Best Current Practice (RFC 9700)** recommends **against using grants that return access tokens directly via the authorization response**, such as Implicit, due to token exposure/replay risks. The modern model for browser-based public Clients is **Authorization Code + PKCE**, or a **BFF** when appropriate.

### Do not equate Implicit with every hash router

An SPA may use fragments to represent routes:

```text
https://app.example.test/#/orders/42
```

A fragment containing a **non-sensitive application route** differs from one containing `access_token`. If the app switches to:

```text
https://app.example.test/#/orders/42?token=opa_DEMO_TOKEN
```

then the token is still **in the URL**, visible, readable by Client code, or subject to copy/share. **A hash router is not a secret vault.**

### Why is Authorization Code still better despite having risks?

An Authorization Code is a **short-lived, single-use credential** that can be protected with PKCE and Client/redirect binding. It remains sensitive if leaked and must be handled promptly, yet differs from a **bearer access token directly usable to call APIs**. Code+PKCE designs avoid **putting access tokens directly in the authorization response URL**.

## 7. Authorization Code + PKCE: reducing tokens appearing in URLs

For browser-running Clients, **Authorization Code + PKCE (RFC 7636)** uses an exchange step via the token endpoint instead of returning access tokens directly in URLs.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser / OAuth Client
    participant AS as Authorization Server
    participant APP as App / BFF
    participant RS as Resource Server
    B->>AS: Authorization request + code_challenge + state
    AS->>B: Redirect /auth/callback?code=C&state=S
    B->>APP: Nhận callback hợp lệ
    APP->>APP: Kiểm state và định tuyến callback
    APP->>AS: Exchange C + PKCE code_verifier
    AS-->>APP: Token response qua kênh được bảo vệ
    APP-->>B: Điều hướng về /app (URL sạch)
    APP->>RS: Gọi API với access token qua Authorization header
    RS-->>APP: Dữ liệu nếu token hợp lệ và đủ quyền
```

The diagram depicts a **BFF** interacting with AS/RS; if an **SPA public Client exchanges the code itself**, the exchange happens in the browser and requires protecting tokens under the SPA architecture. **PKCE does not mean tokens cannot leak via XSS after issuance**; it primarily mitigates the risk of an intercepted authorization code being exchanged for tokens by an attacker lacking `code_verifier`.

### Essential checks

1. **`state`** is generated unpredictably, bound to the authorization request, and verified at callback to mitigate login CSRF/mix-up per design.
2. **`code_challenge` and `code_verifier`** comply with PKCE; prefer `S256` and never send the verifier in the authorization URL.
3. **Authorization codes have short TTLs and single-use**; the AS consumes them atomically and binds them to Client/redirect URI per protocol.
4. **`redirect_uri` is strictly validated**, never allowing open redirects to arbitrary Client- or attacker-chosen origins; use exact matching per policy/standard.
5. **Do not log callback queries**; codes still appear in the initial request-target and proxy logs despite PKCE.
6. **After handling the callback, move to a credential-free URL**; prefer clean server/BFF redirects or SPA-appropriate `replaceState`.
7. **Access tokens/refresh tokens never appear in callback URLs.** Any place using query/path/fragment to "return tokens" is a variant that must be reviewed.

### PKCE is not a "cancel all URL risks" button

If an attacker obtains both **code and code_verifier**, compromises the browser/Client, or the AS has binding validation bugs, the code can still be abused. An unexpired code leaked in logs also has forensic significance. Therefore, **not logging codes** and cleaning callbacks quickly remain essential.

## 8. BFF architecture: keeping tokens away from the browser

In **Backend for Frontend**, the browser talks to the application backend via a **session cookie**; the BFF acts as the OAuth Client, keeps access/refresh tokens **on the server**, and calls the RS when needed. This reduces places where raw OAuth tokens touch browser JavaScript and URLs directly.

```mermaid
flowchart LR
    B["Browser"] -->|"Cookie phiên, không có OAuth token trong URL"| F["BFF"]
    F -->|"Authorization Code + PKCE / Client auth"| AS["Authorization Server"]
    F -->|"Authorization: Bearer opaque token"| RS["Resource Server"]
    B <-->|"HTML / JSON qua phiên BFF"| F
```

### Server-side callback example

```text
1. Browser tới /auth/callback?code=C&state=S
2. BFF xác minh state/session và code flow, đổi C tại AS
3. BFF lưu token server-side, tạo session có thời hạn
4. BFF trả Set-Cookie với thuộc tính bảo vệ thích hợp
5. BFF redirect 303 See Other -> /app/orders
6. Browser điều hướng vào /app/orders (URL không chứa code/token)
```

**Illustrative HTTP response:**

```http
HTTP/1.1 303 See Other
Location: /app/orders
Set-Cookie: __Host-session=SESSION_REFERENCE_DEMO; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Referrer-Policy: no-referrer
```

`SESSION_REFERENCE_DEMO` is a placeholder. Session cookie values are also credentials, so they need **sufficient entropy, rotation, TTL, CSRF protection, and session management**. `HttpOnly` reduces JavaScript's ability to read cookies, yet **does not block all XSS abuse or CSRF**. `SameSite=Lax` is only an example that may fit depending on login flow/topology; do not assume it is optimal for every app.

### Limitations still exist

- The **authorization code** still passed through the callback URL before the BFF processed and redirected; server/proxy logs must be protected.
- Browsers may store the callback URL in history or observability systems **before the clean redirect**; never promise that redirecting always erases all traces.
- The BFF is a sensitive component because it holds OAuth tokens; audit secret storage, token audience, scope, refresh, session hijacking, and cross-tenant permissions.
- Cookies must not be sent through an untrusted `redirect_uri`; maintain CSRF protection, avoid open redirects and token forwarding.

**BFF reduces browser-side access token exposure surface; it does not ensure no OAuth credential ever appeared in a URL.**

## 9. SPA handling callbacks and cleaning URLs with History API

If an SPA handles Authorization Code + PKCE itself, callbacks usually arrive as:

```text
https://app.example.test/auth/callback?code=C_DEMO&state=S_DEMO
```

The app can **extract code/state**, then call **`history.replaceState`** to replace the **current entry's** URL with an internal credential-free URL. Execute this **before running analytics/third-party scripts that might read the URL**, when architecture permits.

### Illustrative TypeScript code

```typescript
// Chạy trong callback route của SPA, qua mã tin cậy.
// verifyOAuthState và exchangeCodeWithPkce là hàm ứng dụng phải
// triển khai đúng chuẩn. Không dùng code này như OAuth client hoàn chỉnh.

async function handleOAuthCallback(): Promise<void> {
  const callbackUrl = new URL(window.location.href);
  const code = callbackUrl.searchParams.get("code");
  const returnedState = callbackUrl.searchParams.get("state");
  const error = callbackUrl.searchParams.get("error");

  // Sau khi đọc các giá trị cần thiết vào bộ nhớ, thay entry URL hiện tại.
  // Path được chọn cố định trong ứng dụng; không lấy từ query của attacker.
  window.history.replaceState(
    window.history.state,
    "",
    "/auth/callback"
  );

  if (error !== null) {
    throw new Error("OAuth authorization did not succeed");
  }
  if (code === null || returnedState === null) {
    throw new Error("Missing callback parameters");
  }
  if (!verifyOAuthState(returnedState)) {
    throw new Error("State mismatch");
  }

  // Token response phải được xử lý theo kiến trúc SPA+PKCE hoặc BFF.
  // Không ghi code, verifier hay access_token vào URL/log.
  await exchangeCodeWithPkce(code);

  window.location.replace("/app/orders");
}
```

**This is pseudocode close to TypeScript syntax**; `verifyOAuthState` and `exchangeCodeWithPkce` must be implemented using an appropriate OAuth library. State/verifier storage, duplicate callbacks, refreshes, network errors, and token storage must be designed separately. `window.location.replace` replaces the current navigation entry on page transition; it also does not delete pre-existing history/telemetry copies.

### Specific limitations of `history.replaceState`

| Measure | What can it do? | What can't it do? |
|---|---|---|
| **`history.replaceState`** | Replaces the URL of the **current entry** without making a new HTTP navigation. | Cannot erase already-sent requests, logs, analytics, copied URLs, earlier syncs, or any other history entries. |
| **`window.location.replace`** | Navigates to a new URL replacing the current entry per browser behavior. | Cannot control proxy/AS logs or delete already disseminated data. |
| **`Referrer-Policy: no-referrer`** | Reduces source URL exposure via HTTP `Referer`. | Cannot stop scripts/extensions from reading current URL; cannot clear history. |
| **`Cache-Control: no-store`** | Requests compliant caches not to store responses per HTTP semantics. | Cannot control data already in logs, clipboards, or URL history. |
| **Script-restricting CSP** | Reduces untrusted script execution/XSS surface when configured right. | Cannot ensure URL tokens won't be logged by a trusted yet misconfigured collection script. |

**If an access token ever appeared in a URL**, cleaning the URL **is insufficient** as incident response. Token revocation and checking the scope of already created copies must be evaluated.

### Error callbacks must also be handled safely

If the AS returns `error` and `state` on the callback, the app should still strip unnecessary parameters, verify correlation/state per error flow, and **never display raw queries on screen or in error logs**. Do not use Client-supplied `return_to`/`next` values to redirect to arbitrary origins, especially while the callback URL still contains credentials.

## 10. Passing access tokens to APIs without putting them in URLs

For APIs per RFC 6750, the standard approach is the `Authorization` header:

```http
GET /orders/42 HTTP/1.1
Host: api.example.test
Authorization: Bearer opa_EXAMPLE_ACCESS_TOKEN
Accept: application/json
```

This keeps the token out of URLs recorded by browser history. **However, the header is still a secret**: proxies/APMs must not log raw `Authorization`; requests must go over HTTPS; Clients must send tokens only to **permitted origins/RSs**.

### Example `fetch` in an SPA, assuming a valid token is already held

```typescript
async function loadOrder(
  accessToken: string,
  orderId: string
): Promise<Response> {
  // API origin được cấu hình tin cậy, không lấy từ input không kiểm soát.
  const endpoint = new URL(
    "/orders/" + encodeURIComponent(orderId),
    "https://api.example.test"
  );

  const response = await fetch(endpoint.toString(), {
    method: "GET",
    headers: {
      Authorization: "Bearer " + accessToken,
      Accept: "application/json"
    },
    redirect: "error",
    cache: "no-store"
  });

  return response;
}
```

**This snippet only illustrates setting headers**, not a complete OAuth Client implementation. It does not handle refresh, scope, retries, response parsing, XSS, or token storage. `redirect: "error"` avoids automatically following HTTP redirects in this sample; still check how the system's HTTP clients/proxies handle redirects so credentials are never forwarded to untrusted origins.

**Do not replace headers with:**

```typescript
// Sai: token nằm trong URL và có thể vào history/log.
const url = "https://api.example.test/orders?access_token=" + accessToken;

// Sai: điều hướng browser mang token để mở một trang "đã đăng nhập".
window.location.href = "/app?token=" + encodeURIComponent(accessToken);

// Sai: đưa token vào fragment rồi cho rằng chắc chắn không lộ.
window.location.hash = "access_token=" + encodeURIComponent(accessToken);
```

### Headers alone do not solve all XSS

If an SPA keeps bearer tokens in JavaScript and suffers XSS, malicious scripts can read tokens or call APIs within the app's context. **Using headers instead of URLs is right but insufficient**: mitigate XSS, consider a BFF, protect storage, and use mTLS/DPoP sender constraints if required by the threat model.

## 11. Layer-by-layer HTTP, redirect, and referrer configuration

Avoid thinking "adding Referrer-Policy is enough". A system may have many URL storage or redirect-creation points:

| Layer | Recommended control | Limitation |
|---|---|---|
| **Authorization Server** | Redirect only to valid URIs, never return access tokens in authorization responses in modern flows, protect code/state. | Authorization codes can still appear in callback queries. |
| **BFF/callback server** | Process code then **303 to clean URL**, never log raw callback query, no-store responses per policy. | Does not erase upstream logs that received the URL before the BFF. |
| **SPA callback** | Code+PKCE, verify state, replace current history entry early; never send full URL to analytics. | Cannot revoke previously leaked tokens or old copies. |
| **Reverse proxy/CDN/WAF** | Redact `Authorization` and sensitive URL parts; restrict request logging, retention, and read access. | Must not use log redaction as an excuse to allow tokens in URLs. |
| **API RS** | Bearer header, introspection, audience/scope/expiry/revocation, TLS. | `active:true` alone does not authenticate who is presenting the bearer token. |
| **Browser page** | Referrer-Policy, CSP, trusted scripts, no sensitive query/fragment. | Legitimate scripts can accidentally send `location.href` to telemetry. |

### Safe redirect after callback

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
Referrer-Policy: no-referrer
```

**`Location` contains no tokens or codes.** Use fixed internal addresses or allowlisted/canonicalized redirect targets; never assemble `Location: https://somewhere/...?...` from untrusted input while callbacks carry credentials.

### CORS is not a mechanism to protect tokens in history

CORS decides **which origin's browser code may read cross-origin responses**; it does not erase URLs or protect copied tokens. Do not treat history leaks by adjusting `Access-Control-Allow-Origin` alone; the Client still must **keep tokens out of URLs**, and the RS must verify tokens and permissions.

### HSTS and HTTPS

HTTPS/HSTS reduce the risk of tokens being observed on insecure channels or downgrades, yet **do not remove tokens from URLs**. TLS terminators and logging systems still see request URLs. Treat transport protection and history protection as **two independent controls**.

## 12. Analytics, session replay, and third-party scripts: one URL has many copies

Even if the app never sends a token-bearing URL directly to an RS, the **frontend application** may inadvertently send tokens to monitoring tools:

```text
Browser callback:
  https://app.example.test/callback?code=C_DEMO&state=S_DEMO

Analytics event:
  page_url = window.location.href     # Có thể bao gồm code/state

Error reporter:
  current_url = window.location.href  # Có thể lưu đầy đủ URL

Session recorder:
  navigation_url = ...                # Tùy cấu hình masking/redaction
```

If the URL has an **access token**, these copies are even more dangerous; if only an **authorization code**, protection is still required because codes are sensitive before use.

### Data minimization rules

1. **Never send full URLs with sensitive queries/fragments** to analytics/APM; record only classified routes or pathnames.
2. **Establish an allowlist for telemetry fields** instead of trusting a token parameter denylist to cover names like `access_token`, `auth`, `jwt`, `credential`.
3. On callbacks, **do not initialize third-party tracking before the URL is cleaned**, when architecture allows; if a server callback handles it, embed no trackers on code-bearing pages.
4. Ensure error reporting SDKs **scrub URLs, request headers, and response bodies** containing credentials.
5. **Mask session replay** beyond input fields; check whether it captures the address bar, route changes, network metadata, or callback errors.
6. **Audit log access permissions, retention, backups, and vendor permissions**, because deleting one visible record rarely deletes all replicated data.

**Test with fake canary tokens**, never real production credentials in logs to self-test. A token appearing in observability is itself an **observability-caused leak incident**.

## 13. Browser history leak scenarios to analyze

### Scenario A — App passes access token via query to open a page

**Flawed flow:** after login, the app redirects to `/dashboard?access_token=A` so another page "receives the token". The browser can save the URL, proxies can log the query, scripts can read the token. A user copies the dashboard link to request support and sends the token along.

**Root cause:** using URLs as a credential transfer channel between parts of an application.

**Remediation:** do not place tokens in navigation URLs; with a BFF use protected session cookies, with an SPA exchange via flow/code and store/handle tokens per architecture. **Revoke A if the URL may have been disseminated.**

### Scenario B — Legacy Implicit Flow keeps tokens in fragments

**Flawed flow:** AS redirects `/callback#access_token=A`; app has a hash router, code fails to strip the fragment before analytics, or the user bookmarks the callback.

**Root cause:** access tokens placed directly into frontend authorization responses.

**Remediation:** migrate to **Authorization Code + PKCE**, handling sessions/tokens via a BFF or secure SPA; during migration, clear fragments early, lock down script sources, and enforce short token TTL/revocation plans. **Clearing fragments alone does not make Implicit Flow equivalently safe.**

### Scenario C — Query leak via same-origin `Referer`

**Flawed flow:** callback contains `?token=A`; page loads `/assets/app.js` or calls a same-origin route, and proxies save `Referer` potentially carrying the full query URL.

**Root cause:** credentials inside URLs and insufficiently restricted referrer policy/logging.

**Remediation:** remove tokens from URLs, `Referrer-Policy: no-referrer` on sensitive pages, log redaction, early callback cleanup. **Do not expect adjusting Referrer-Policy alone to delete request URLs already in logs.**

### Scenario D — Browser sync, shared profiles, and screenshots

**Flawed flow:** a user opens a token-bearing URL on a work machine; history or tabs may sync/restore on another device; the URL might also be pasted into support tickets.

**Root cause:** assuming URL tokens are visible only to one application process.

**Remediation:** keep credentials out of URLs; if leaks are indicated, revoke/reissue tokens and advise clearing history/links/tickets **as a residual-reduction step**, not the sole action.

### Scenario E — Browser extensions or trusted scripts collect full URLs

**Flawed flow:** a privileged extension or analytics script reads `location.href`, sending query/fragment tokens to telemetry; the server app may never receive the fragment.

**Root cause:** considering only HTTP server logs while ignoring Client-side surfaces.

**Remediation:** keep tokens out of fragments; audit script sources, extension permissions in managed environments, data minimization, and frontend CSP policies. **Never believe "server doesn't see fragments" means nobody sees them.**

### Scenario F — Authorization code query leaks, yet PKCE reduces exploitation

**Flow:** callback `?code=C&state=S` accidentally enters logs; an attacker knows the code yet lacks `code_verifier` or the code was already consumed by the AS.

**Assessment:** severity typically differs from raw bearer token leaks; PKCE and single-use codes reduce risk. However, **never conclude codes are harmless data**, especially if the verifier also leaked, the Client is compromised, or the flow has binding bugs.

**Remediation:** keep PKCE, single-use, short TTL, exact redirect URIs, clean callbacks, and log redaction; consider investigating and revoking tokens/grants if unauthorized code usage is indicated.

## 14. How do introspection, scope, audience, and expiration limit impact?

Suppose bearer token `A` leaked via a URL. The RS receives the token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rs-minh-hoa>
Content-Type: application/x-www-form-urlencoded

token=opa_EXAMPLE_ACCESS_TOKEN&token_type_hint=access_token
```

The AS may return:

```json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["api://orders"],
  "client_id": "orders-web",
  "exp": 2000000600
}
```

**`active:true` does not prove the request came from the original Client.** If A is Bearer and an attacker holds the raw token, valid introspection may not block reuse at `orders-api`.

| Control | Can reduce risk after URL leak | Limitation |
|---|---|---|
| **High-entropy opaque token** | Limits guessing unknown tokens. | Does not protect tokens read verbatim from URLs. |
| **Specific `aud`** | Tokens for `orders-api` fail at `payments-api` if RS verifies properly. | Attackers can still try the intended API. |
| **Minimal `scope`** | Limits operations attackers can invoke. | Even a read scope can expose sensitive data. |
| **Short `exp`** | Reduces useful replay window. | Does not block during the active window. |
| **Revocation** | AS can invalidate tokens early. | RS caches/replicas may lag in noticing. |
| **DPoP/mTLS-bound tokens** | Raw token **alone** is insufficient if RS enforces sender binding. | Does not protect if private keys/signing capability are also compromised or bypassed. |
| **Monitoring/rate limits** | Increases detection/slows abuse rate. | Does not replace token validation or prove attackers use unfamiliar IPs. |

**Do not auto-authorize tokens of unknown status when the AS fails.** If introspection times out/HTTP 5xx and no permitted unexpired cache exists, the RS must **fail closed**, never continuing indefinitely because "the token used to be active".

### Revocation and caches after leak discovery

```text
T0: AS phát token A, exp=T0+600
T1: Token A bị lộ qua history/log
T2: Người vận hành phát hiện leak và yêu cầu revoke A
T3: AS commit trạng thái A revoked
T4: RS có thể còn cache active trước T3 theo policy
T5: Cache hết TTL hoặc nhận invalidation; RS introspect -> active=false
```

**The T3–T5 interval** is the unconverged revocation risk window. Measure and document revocation SLAs in multi-node systems. If an API requires near-instant enforcement, use cache/invalidation policies or online verification meeting that need; **do not rely solely on `exp` approaching**.

## 15. Handling workflow when a token appeared in URL/history

When a token may have entered a URL, treat it as a **credential exposure event**, proportionate to risk and concrete evidence.

### Step 1 — Contain and avoid exposing further

- Identify **token type**: bearer access token, DPoP-bound token, refresh token, authorization code, or ID token.
- Identify **issuer/Client/tenant/audience/scope** and how long the token could remain valid.
- Identify URL carrying the token in **query, path, or fragment** and channels that may have saved copies: browser, proxy logs, analytics, screenshots, tickets, CDN/WAF.
- **Do not paste raw tokens** into chat, issue trackers, or SIEM queries to investigate. Use authorized internal token IDs/audit references or redacted values.

### Step 2 — Stop the vulnerability creating token URLs

- Stop the application from placing tokens in callback/navigation URLs or API queries/paths.
- Switch flows to **Authorization Code + PKCE** and/or **BFF** by Client type.
- Update `redirect_uri`, callback handling, referrer/telemetry/redaction, and block open redirects.
- Check whether **gateways/proxies/backends** forward tokens to another upstream outside the intended audience.

### Step 3 — Revoke and replace credentials as needed

- For **still-usable bearer access tokens**, prioritize revoking at the AS and re-issuing via valid flows; consider related tokens if grants/refreshes are affected.
- For **refresh tokens**, assess family/session, refresh rotation, and reuse detection per policy; risks can persist longer.
- For **DPoP/mTLS-bound tokens**, if only the raw token leaked and private keys did not, replay from elsewhere is limited when RS verifies binding properly; still investigate, consider risk-appropriate revocation, and verify enforcement at all RSs.
- For **authorization codes**, check whether the code was exchanged, whether PKCE applied, and signs of unauthorized token issuance; do not skip investigation due to TTL alone when serious evidence exists.

### Step 4 — Verify status and lag at the RS

A revoked token must yield **`active:false`** at AS introspection once state takes effect, and the RS must reject old credentials past the committed cache/invalidation window. **HTTP 200 from the revocation endpoint** does not prove the token existed or that every RS updated state.

### Step 5 — Clean copies and recover

- Request deletion/access restriction for removable copies: logs, analytics, tickets, screenshots, internal caches, backup retention per process.
- Instruct users to **delete history/bookmark entries that accidentally saved credentials** when appropriate, without re-leaking tokens during support.
- **Do not promise remote erasure of all history or synced copies**, especially if links were shared with others.
- Cross-check API access/audits, business changes, and timing from leak → revoke → RS denials; report verified scope, remaining uncertainties, and recurrence prevention plans.

### Short playbook

```text
DETECT token-in-URL
  -> CLASSIFY credential + issuer/audience/scope/TTL
  -> CONTAIN source of URL leak
  -> REVOKE/ROTATE impacted credentials when needed
  -> VERIFY AS introspection + RS rejection after policy window
  -> SCRUB authorized logs/telemetry/history copies where possible
  -> REVIEW protected API access and business side effects
  -> ADD regression tests preventing token-in-URL
```

**Clearing history does not retroactively make a token safe if an attacker already copied it.** The practical response goal is **cutting off credential validity**, limiting copies, and closing the source producing secret-bearing URLs.

## 16. Automated testing: what can and cannot be tested?

Testing should cover the **OAuth flow**, **displayed URLs**, **outbound requests**, and **observability data**. Browser tests can observe `page.url()`, test-harness requests, and navigation history to the extent frameworks support, yet **webpage JavaScript is not permitted to read a user's full browser history**; never claim an SPA test proves all history/sync entries were erased.

### Testing that callbacks do not retain codes after processing

Example using **Playwright** with a test app configured with a callback fixture:

```typescript
import { test, expect } from "@playwright/test";

test("callback cleans the current URL", async ({ page }) => {
  // TEST_CODE và TEST_STATE là fixture không có quyền thật.
  // Server/app trong môi trường test phải hỗ trợ callback này.
  await page.goto(
    "http://127.0.0.1:4173/auth/callback" +
    "?code=TEST_CODE&state=TEST_STATE"
  );

  // Sau khi handler callback đã xử lý, URL không giữ credential.
  await expect(page).not.toHaveURL(/code=TEST_CODE/);
  await expect(page).not.toHaveURL(/state=TEST_STATE/);
});
```

**Limitation:** this test **confirms only the final app URL**; it does not prove the callback code was never sent to proxies or analytics. For real flows, fixtures must include matching `state` and PKCE, and tests must inspect every request before clean navigation.

### Checking outbound URLs contain no tokens

```typescript
import { test, expect } from "@playwright/test";

test("protected API does not put bearer token in the URL", async ({ page }) => {
  const observedUrls: string[] = [];
  page.on("request", request => {
    observedUrls.push(request.url());
  });

  await page.goto("http://127.0.0.1:4173/app/orders");
  // Test fixture tự đăng nhập/đặt session/token giả.
  // Thao tác tiếp theo phải trigger protected API.
  await page.getByRole("button", { name: "Load orders" }).click();

  expect(observedUrls.some(url => /access_token=|refresh_token=/i.test(url)))
    .toBe(false);
});
```

**This is an illustrative test**, dependent on prepared UI fixtures. To strengthen it, use a **dedicated canary token** and verify zero bytes of the canary appear in **any request URL**, including paths/fragments and analytics endpoints; parameter-name regexes miss variants like `token` or tokens inside routes.

### Checking logs and telemetry with fake canary tokens

```text
Test canary = opa_FAKE_CANARY_ABC123  (không có quyền truy cập API)

1. Tạo luồng kiểm thử với callback/API fixture có canary.
2. Thu thập dữ liệu log/trace/analytics từ môi trường kiểm thử.
3. Assert không có raw canary trong URL, Referer, log message,
   captured headers, analytics payload, error report.
4. Assert request API đúng dạng Authorization header với TLS.
5. Assert không có token trong redirect Location/header error.
6. Ghi kết quả kiểm mà KHÔNG chụp hoặc lưu token thật.
```

**Do not push production credentials through a leak-prone path just to confirm a leak.** Canaries exist to verify **redaction and input controls** in a safe environment.

### Browser history automation is not absolute proof

A test can use `goBack` or inspect the current URL to verify the application **does not create extra token-bearing navigation entries** under the tested flow. However:

- Long-term history, browser sync, and extension data lie outside full Playwright page visibility.
- `replaceState` replaces the **current entry**, not every other entry, and scripts may execute later than logs/telemetry.
- Results must be tested across supported browsers/topologies, never extrapolated as "zero copies exist anywhere".

## 17. Test matrix for leakage in browser history

| Group | Scenario | Expected |
|---|---|---|
| **URL query** | App attempts navigating to `/dashboard?access_token=A`. | Prevented by design/tests; raw A never appears in URL. |
| **URL path** | Route contains token like `/auth/A/profile`. | No credentials in path; server/proxy logs receive no A via route. |
| **URL fragment** | Legacy `#access_token=A`. | Migration/removal planned; do not treat fragments as secret stores. |
| **Callback code** | Authorization Code + PKCE produces `?code=C&state=S`. | Single-use code, valid state, clean URL afterward; logs/telemetry redacted. |
| **Implicit flow** | AS returns access tokens directly in authorization response. | Disallowed in new OAuth architectures per policy. |
| **Same-origin Referer** | Callback page loads resources before cleaning URL. | Proper no-referrer policy and no secrets in referrers/logs. |
| **Cross-origin Referer** | Loads third-party script/image from callback. | Does not transmit full sensitive URL; check policy and actual telemetry. |
| **Analytics** | SDK sends `location.href`. | Emits no raw tokens/codes in events. |
| **Session replay** | SDK records navigation URLs or errors. | Masks/redacts sensitive queries/fragments before sending. |
| **Browser history** | Navigation, back, bookmarks, and URL copying. | Post-processing URL has no credentials; warn on limits regarding old copies. |
| **BFF callback** | BFF exchanges code then returns 303. | `Location` is a clean URL, session cookie protected, no tokens in URL. |
| **SPA API** | Fetch to RS. | Token in `Authorization`, not URL; destination allowlist. |
| **Redirect** | API returns Location to another origin. | Does not forward raw bearer tokens to untrusted destinations. |
| **Revocation** | A leaks and AS revokes. | Introspection `active:false` at trusted source; RS denies after cache SLA. |
| **Audience** | A meant only for `api://orders`, tried at `api://payments`. | RS rejects even before A expires, not trusting `active` alone. |
| **Sender binding** | Only raw DPoP/mTLS-bound A leaks. | Attacker lacking matching key/cert cannot use it at binding-enforcing RS. |
| **AS failure** | Introspection 5xx/timeout, cache expired. | Does not fail open; dependency errors distinguished from inactive tokens. |
| **Incident report** | Support ticket/screenshot shows old URL. | Redact before sharing; check permissions and retention; no real tokens in docs. |

### Severity by credential

| Scenario | Relative assessment |
|---|---|
| Active raw bearer access token, sensitive scopes, and critical RS audience exposed externally. | **High response priority** because it can be replayed directly within token lifetime. |
| Refresh token leaked via URL/history. | **Very severe** when able to mint new tokens; review rotation/family and long lifetimes. |
| Unexpired authorization code with valid PKCE and unexposed verifier. | Exploitation risk is usually reduced, yet still requires checking logs, bindings, and code state. |
| DPoP-bound access token raw string leaked without private key. | Token-only replay is constrained where RS verifies sender binding properly; still handle secret leak and policy. |
| URL contains random `state` with no embedded sensitive data. | Not equivalent to access token exposure; still protect correlation and prevent state misuse across flows. |

Do not assign absolute severity without knowing **scope, audience, lifetime, token type, reusability, copy recipients, and AS/RS state**.

## 18. Common anti-patterns

| Mistake | Why dangerous | Fix |
|---|---|---|
| Putting `access_token` in query saying "we have HTTPS". | Endpoints/logs/history can still see the URL. | Use Authorization header, remove tokens from navigation URLs. |
| Moving tokens from query to path. | Paths still appear in history and request logs. | Never use URLs as credential channels. |
| Moving tokens to fragments thinking "server can't see it, so it's safe". | JavaScript, URL copies, and client-side telemetry still see it. | Code+PKCE/BFF; never pass access tokens directly in authorization responses. |
| Adding only `Cache-Control: no-store` to "erase history". | Header controls HTTP cache, does not clear browser history. | Clean URLs and block credentials at the source. |
| Using `history.replaceState` alone and marking incidents resolved. | Copies may already exist in proxies, analytics, or other history. | Revoke/reissue as needed, investigate/scrub logs, fix flows. |
| Assuming cross-origin referrers always send full queries. | Can misjudge due to modern Referrer-Policy. | Check actual policies, watch same-origin and SDK telemetry. |
| Assuming cross-origin referrers never leak. | Policies can change, and many other leak paths exist. | Keep tokens out of URLs from the start. |
| Letting analytics SDK read `location.href` on callback. | SDK can send codes/tokens into vendor logs. | Data minimization, callback route redaction, SDK init ordering. |
| Disabling CORS to "stop browser history". | CORS does not control URL history. | Fix flows, URLs, and referrers at the proper layers. |
| Thinking PKCE makes authorization codes harmless. | Codes can still be abused if verifier/Client is compromised or bindings fail. | Proper PKCE, single-use/short-lived codes, cleanup/log redaction. |
| BFF holds OAuth tokens server-side yet passes them in redirect URLs to browser. | Defeats the purpose of BFF. | Browser uses session cookies only; BFF keeps tokens server-side. |
| Putting refresh tokens in fragments to "avoid server logs". | Long-lived credentials still appear in Client-side URLs. | Keep refresh tokens in proper server/secure channels, never URLs. |
| Browser saves token-bearing URLs and we only tell users to clear history. | Tokens may already be copied/synced; bearers still work. | Revoke/reissue and block leak sources first, then clean remnants. |
| Logging raw `Referer`/`Authorization` for easier debugging. | Creates additional credential copies. | Redact, use correlation IDs and minimal telemetry. |
| RS runs introspection yet skips checking audience/scope. | Leaked tokens work on wrong APIs/permissions. | Exact audience, scope, and business authorization. |
| AS revokes tokens while RS holds `active:true` caches past SLA. | Attackers continue replaying post-revocation. | TTL/invalidation/consistency matching revocation budget. |

## 19. Implementation checklist and takeaways

Before releasing an OAuth system with browser applications, verify:

1. **No OAuth access tokens or refresh tokens in URLs**: queries, paths, fragments, redirect Locations, routes, or shared links.
2. **Never use Implicit Grant to return access tokens directly**; choose Authorization Code + PKCE or BFF architecture per Client and threat model.
3. **Callback code/state verified properly**, single-use codes, PKCE, strict redirect URIs, and URL cleaned after extracting required values.
4. **Understand `history.replaceState` limits**: replaces only the current entry, never deletes server logs, already-sent referrers/analytics, or prior copies.
5. **Audit `Referrer-Policy`**, knowing fragments stay out of HTTP Referer while queries/paths can leak per policy; never rely solely on browser defaults.
6. **Servers/proxies/CDNs/WAFs and analytics redact sensitive details**, never collecting full callback URLs, raw `Authorization`, or response tokens.
7. **Browsers do not retain credentials in bookmarks/copied links**; final URLs and internal sharing flows contain no secrets.
8. **APIs accept tokens via Authorization headers and HTTPS**, verify target origin/RS, and never forward credentials across redirects to unfamiliar origins.
9. **RS introspects opaque tokens via a trusted AS** and checks `active`, audience, scope, expiration, revocation, and business permissions.
10. **Have a sender-constraining strategy when needed**, with DPoP/mTLS binding properly enforced; never trust `active:true` alone against replay of leaked bearer tokens.
11. **Introspection cache TTL/invalidation meets revocation SLAs**, never exceeding `exp` or violating `no-store`; AS failures do not fail open.
12. **Maintain a credential leak playbook**: detect, classify, revoke/rotate, verify AS/RS, scrub copies, and assess side effects.
13. **Maintain automated and manual tests** for URLs, current history, requests, referrers, analytics, redirects, and logs; never claim full erasure of all users' histories.
14. **Update regression tests when changing flows/gateways/tracking SDKs**, because adding one telemetry snippet or changing a redirect can reintroduce credentials into URLs.

**Core takeaway:** **Leakage in browser history is not purely a browser UI issue.** A credential in a URL can flow into proxy logs, telemetry, bookmarks, device sync, and sharing channels, and then be used as a **bearer token** at Resource Servers. **Opaque tokens do not prevent copying**; introspection helps the AS manage state, while scope/audience/expiration/revocation limit damage and exposure windows. Secure design must **stop tokens from entering URLs at the outset**, use appropriate Authorization Code + PKCE/BFF flows, safeguard referrers/logs/analytics, and enforce revocation procedures when exposed.

### Standards and Reference Documentation

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [RFC 9110 — HTTP Semantics (Referer, request fields)](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [W3C — Referrer Policy](https://www.w3.org/TR/referrer-policy/)
- [WHATWG HTML — Session history and navigation](https://html.spec.whatwg.org/multipage/nav-history-apis.html)
