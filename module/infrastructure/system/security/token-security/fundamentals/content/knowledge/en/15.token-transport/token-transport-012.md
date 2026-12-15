# Stripping tokens from URL referrers

In OAuth 2.0/OpenID Connect (OIDC), **tokens are sensitive security artifacts**, even when they look like random strings or Base64url text. Anyone holding a copy of a **bearer access token** can call a Resource Server within its granted `aud`, `scope`, and lifetime; a **refresh token** can mint fresh access tokens under the authorization grant. Therefore, **putting tokens in URLs** exposes credentials across many paths: browser history, request logs, analytics tools, crash reports, shared links, and especially the HTTP **`Referer`** header.

The lesson **"Stripping tokens from URL referrers"** belongs to the **Token transport** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. It connects token lifecycles, JWT/opaque formats, access/refresh tokens, OAuth 2.0/OIDC, issuer, audience, scope, storage, revocation, and theft/replay prevention. The goal is to **prevent credential-bearing URLs from existing in the first place**, configure **`Referrer-Policy`**, sanitize callbacks safely, and verify through network and log inspection that sensitive URLs stop propagating.

**Core principle:** **never pass access tokens or refresh tokens in URLs** of standard web apps or APIs. For new OAuth integrations, prefer **Authorization Code + PKCE**, exchange codes at the token endpoint, and avoid the implicit flow that returns access tokens over the front channel. For callback URLs carrying a single-use **authorization code**, process the transaction properly and **redirect immediately to a clean URL**, while protecting logs, history, third-party assets, and downstream redirects.

> **Common pitfall:** the **fragment** after `#` is normally **not sent in HTTP requests or the `Referer` header**, yet remains readable by JavaScript and persists in history and telemetry. Never put tokens in fragments simply because they stay out of `Referer`.

## 1. Distinguishing URL, Referer, and Referrer-Policy

Suppose a browser opens:

~~~text
https://app.example.test/auth/callback?code=AUTH_CODE&state=STATE#section
|---- origin -----------|------ path ------|---- query ---------|fragment
~~~

- **Origin** comprises scheme, host, and port (if non-default): `https://app.example.test`.
- **Path** is `/auth/callback`.
- **Query** starts after `?`: here carrying `code` and `state`.
- **Fragment** starts after `#`: `section`. Fragments are handled client-side by the browser and **are excluded from the HTTP request-target** during normal browser navigation.

When the page loads images, scripts, CSS, iframes, or the user clicks a link, the browser may send:

~~~http
GET /collect HTTP/1.1
Host: metrics.example.test
Referer: https://app.example.test/
~~~

**`Referer`** (historically misspelled with one "r" in the HTTP header name) tells the recipient which page/URL initiated the request. **`Referrer-Policy`** (spelled properly with "referrer") is a **response header** or HTML policy controlling **how much of the URL enters `Referer` on subsequent requests**.

Comparison table:

| Component | Created / Used By | Can Contain Tokens? | Notes |
|---|---|---|---|
| URL in address bar | Browser, user, application | Yes, if poorly designed | Leaks via history, copy/paste, screenshots, and telemetry |
| HTTP request path/query | Browser sent to target server | Yes, if token sits in path/query | Logged by access logs, reverse proxies, APM, and CDNs |
| URL fragment (`#...`) | Browser / client-side script | Yes, in legacy flows like implicit | Usually not sent to servers over HTTP or in `Referer`, yet readable by JS |
| HTTP `Referer` | Browser sent on navigation/subresource loads | Can carry **path/query** depending on policy | Not safe by default for secrets |
| HTTP `Referrer-Policy` | Server/page setting policy | Not a token container | Reduces what `Referer` reveals; does not erase history or original request logs |

The spelling difference between **`Referer`** and **`Referrer-Policy`** is **intentional per real standards**, not a typo. Misconfiguring `Referer-Policy` fails to apply the intended header.

## 2. Which paths leak tokens from URLs?

Suppose an API or website uses an **unsafe** URL:

~~~text
https://app.example.test/account?access_token=ACCESS_TOKEN_SECRET
~~~

That URL can traverse multiple components:

~~~mermaid
flowchart TD
    U["Browser opens URL with token in query/path"] --> W["Server / CDN / proxy logs request URL"]
    U --> H["Browser history / bookmarks / copy-paste"]
    U --> R["Loads subresources or clicks links"]
    R --> P["Referer header per Referrer-Policy"]
    U --> J["JavaScript, analytics, error reporting"]
    W --> L["Access logs, APM, SIEM"]
    P --> T["Referer recipient may log URL"]
    H --> X["Other users or synced devices"]
    J --> Y["SDKs / third-party collectors"]
~~~

| Leakage Path | Potentially Exposed Data | Where to Block? |
|---|---|---|
| **Initial URL request** | Query/path in request line, CDN/gateway/server logs | Never put tokens in URLs; redact or stop logging raw URLs |
| **Same-origin subresources/navigations** | `Referer` can carry full path/query under modern defaults | `Referrer-Policy: no-referrer` on sensitive pages |
| **Cross-origin subresources/navigations** | Policy-dependent: full URL, origin only, or nothing | Configure policy and restrict third-party assets |
| **Browser history/bookmarks/sync** | Full URL including query and fragment | Use clean URLs and early `history.replaceState`/server redirects |
| **JavaScript/analytics/SDKs** | `window.location.href` includes query and fragment | Never load SDKs before cleanup; never collect full URLs |
| **HTTP proxies/APM/crash logs** | Path/query, headers, stack context | Log allowlisted fields, redact token/code/state, never log `Authorization` |
| **Link previews/chat/support** | Users or apps share token-bearing URLs | Never emit token-bearing URLs; revoke if leaked |
| **Redirect chains** | Credential URL copied into `Location` or onward requests | Never put tokens/codes into `Location` after callback processing |

**HTTPS is essential, yet solves none of these on its own.** TLS protects transit from network eavesdroppers, **not** browsers, servers, reverse proxies, app analytics, or recipients of a shared secret URL from recording it.

## 3. How `Referer` behaves: queries can travel, fragments do not

Take this source URL:

~~~text
https://app.example.test/callback?code=ONE_TIME_CODE&state=RANDOM_STATE#access_token=LEGACY_TOKEN
~~~

In modern browsers, the default policy is typically **`strict-origin-when-cross-origin`** (though you must never assume every browser, WebView, or host behaves identically).

| Outbound Request from Source Page | Typical `Referer` under `strict-origin-when-cross-origin` |
|---|---|
| To `https://app.example.test/assets/app.js` (**same-origin**) | `https://app.example.test/callback?code=ONE_TIME_CODE&state=RANDOM_STATE` |
| To `https://metrics.example.test/collect` (**cross-origin, HTTPS**) | `https://app.example.test/` |
| To `http://legacy.example.test/` (**HTTPS → HTTP**) | Typically omits `Referer` |
| To any target with `no-referrer` | Sends no `Referer` header |

**Fragment `#access_token=LEGACY_TOKEN` is absent from all `Referer` values above** because browsers strip fragments from `Referer`. Nevertheless, scripts running on the page can still read `window.location.hash` or `window.location.href`, and analytics scripts may capture the full URL client-side. Hence, fragments are **not a secret vault**.

**Critical nuance:** default policies only trim *cross-origin* exposure. **Same-origin** subrequests can still include the **full path and query** in `Referer`. When the current URL contains an authorization code, subrequests to same-origin assets or APIs can leak the code into secondary logs.

## 4. Which Referrer-Policy should you choose?

Common policy values:

| Policy | Basic Behavior | Suitable for Sensitive Callback Pages? |
|---|---|---|
| **`no-referrer`** | Omits `Referer` on requests and navigations from the page | **Yes, strictest choice** for callbacks/error pages likely carrying sensitive params |
| **`same-origin`** | Sends full source URL same-origin; omits header cross-origin | **Insufficient** when queries hold codes/tokens and same-origin logs are captured |
| **`origin`** | Sends origin only, stripping path and query | Reduces query leaks, though still reveals origin |
| **`strict-origin`** | Sends origin when security does not downgrade; omits HTTPS → HTTP | Useful for general pages, yet less strict than `no-referrer` |
| **`strict-origin-when-cross-origin`** | Same-origin: full URL; cross-origin: origin if no downgrade | Common default, **insufficient** to protect sensitive same-origin queries |
| **`no-referrer-when-downgrade`** | May send full URL cross-origin over HTTPS; omits on downgrade | **Unsuitable** when URLs hold secrets |
| **`unsafe-url`** | May send full path/query to any destination | **Never use** on pages with sensitive URL data |

Example server response for a callback or sensitive intermediate page:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Referrer-Policy: no-referrer
Cache-Control: no-store
Pragma: no-cache
Content-Security-Policy: default-src 'none'; script-src 'self'; base-uri 'none'; form-action 'self'
~~~

Meaning:

- **`Referrer-Policy: no-referrer`** curbs URL leakage on **subsequent requests** triggered by the page.
- **`Cache-Control: no-store`** restricts response caching; it **does not** purge history or previously recorded request logs.
- **CSP** restricts unauthorized scripts and resources; tune to the real app. CSP **does not replace removing tokens from URLs**.

A meta tag can serve when response headers cannot be controlled:

~~~html
<meta name="referrer" content="no-referrer">
~~~

However, **response headers are far preferable**, since meta tags take effect only after the browser parses them; earlier resources or scripts may already have fired requests. To control an individual outbound link:

~~~html
<a href="https://docs.example.test/" rel="noreferrer">Documentation</a>
~~~

`rel=noreferrer` adds defense for that link; it does not govern subresources, XHR/fetch, server logs, or history. `referrerpolicy="no-referrer"` on `<a>`/`<img>` has similar element-level scope.

## 5. Stop it at the source: never pass access/refresh tokens in URLs

Under OAuth 2.0 Bearer Token Usage (RFC 6750), the standard way to call APIs is the **`Authorization` header** over HTTPS:

~~~http
GET /orders/123 HTTP/1.1
Host: orders-api.example.test
Authorization: Bearer <ACCESS_TOKEN>
Accept: application/json
~~~

**Do not use**:

~~~http
GET /orders/123?access_token=<ACCESS_TOKEN> HTTP/1.1
Host: orders-api.example.test
~~~

Some legacy APIs or quirks still accept query tokens, yet **the Bearer URI query method is risky and discouraged**; relying solely on `Referrer-Policy` or URL encoding never makes it safe.

**Distinguish channels:**

- **Access token:** sent to matching-audience Resource Servers via AS/RS-supported schemes, typically `Authorization: Bearer`. For DPoP-bound tokens, send `Authorization: DPoP` with proof per profile—never downgrade to plain Bearer.
- **Refresh token:** sent **solely to the AS token endpoint** in the protocol-defined request (typically POST form body over TLS with required client auth/binding), **never to business APIs**.
- **ID token (OIDC):** consumed by the OIDC client to verify authentication; **never replaces an access token** and never goes in shareable URLs.
- **Authorization code:** arrives via OAuth redirect per flow and is **single-use**, yet remains a sensitive artifact to keep out of logs and `Referer`.
- **Session cookie:** in BFF/server-session architectures, use cookies with proper `Secure`, `HttpOnly`, and `SameSite` plus CSRF/session security; **never move session IDs into URLs**.

### Example of a poorly designed system

~~~text
User opens:
  https://app.example.test/dashboard?token=<ACCESS_TOKEN>

Page loads:
  https://app.example.test/assets/chart.js

Referer under default same-origin rules may carry:
  https://app.example.test/dashboard?token=<ACCESS_TOKEN>

Proxy logs raw Referer -> multiple copies of bearer token appear in logs.
~~~

The **root fix** is never generating token-bearing dashboard links. Move tokens to proper secure channels, retire all such links, scrub caches/history where possible, redact logs, and revoke exposed tokens.

## 6. OAuth Authorization Code + PKCE reduces front-channel token risk

In **Authorization Code + PKCE**, the browser receives only an **authorization code** on redirect, and the client exchanges it at the **token endpoint**. Access tokens and refresh tokens **never need to appear in browser URLs**.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant C as Client / BFF
    participant AS as Authorization Server
    participant API as Resource Server

    C->>C: Generate state and PKCE verifier/challenge
    C-->>B: Redirect to AS /authorize
    B->>AS: Authorization request + code_challenge S256
    AS->>U: Authenticate / consent per policy
    AS-->>B: Redirect_uri?code=CODE&state=STATE
    B->>C: GET /auth/callback?code=...&state=...
    C->>C: Verify state, issuer/flow context
    C->>AS: POST /token + code + code_verifier + client auth if required
    AS->>AS: Verify code/client/PKCE/redirect
    AS-->>C: Access token (+ refresh/ID token if applicable)
    C-->>B: 303 See Other -> /app (clean URL)
    B->>C: GET /app with secure session cookie
    C->>API: Access token via Authorization header
~~~

**Authorization codes are not access tokens**, yet still require protection: short lifetime, single-use, client/redirect binding, PKCE S256, verified `state`, and mix-up protection across multiple ASs. Even though exploiting a leaked code requires meeting binding checks, treat it as sensitive data.

When a backend acts as a **confidential client**, client authentication at the token endpoint (`secret`/`private_key_jwt`/mTLS per registration) adds defense; it does not replace PKCE or grant validation. In native apps or SPAs acting as **public clients**, never hardcode a client secret in the app and pretend it is confidential.

### Callback handling sequence

1. Browser hits the callback over HTTPS with `code` and `state` in the query per response mode.
2. **Never serve a callback page loading analytics, third-party fonts, or external scripts** before stripping sensitive query data.
3. Client/BFF verifies `state` against the stored authorization transaction, matching issuer/AS if needed, unused code status, and redirect bindings.
4. Exchange the code with the confidential PKCE verifier at the token endpoint. Never log codes, verifiers, or tokens.
5. **Send the browser to a clean URL**, typically via `303 See Other` with a `Location` **free of code, state, or tokens**.
6. If handled by JavaScript in an SPA callback, call **`history.replaceState` immediately** after holding needed parameters transiently in memory, before loading any SDKs or third-party scripts.
7. Store/use access and refresh tokens per trusted client architecture; never stash tokens in app page queries or hashes.

**Never write "wait for analytics to finish loading before stripping the code."** Even when a URL carries only a code, minimize how long sensitive values remain in observable surfaces.

## 7. Backend/BFF: POST exchange, then 303 to a clean URL

A BFF architecture lets the browser hold only an **application session cookie** while access/refresh tokens stay on the backend. Callback pattern:

~~~http
GET /auth/callback?code=<ONE_TIME_CODE>&state=<STATE> HTTP/1.1
Host: app.example.test
~~~

After validation and processing succeed, the server responds:

~~~http
HTTP/1.1 303 See Other
Location: /app
Referrer-Policy: no-referrer
Cache-Control: no-store
Pragma: no-cache
Set-Cookie: session=<SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

In this response:

- `Location: /app` contains **no** `code`, `state`, or tokens; the browser lands on a clean URL.
- Session cookies are never embedded in `Location`, URLs, HTML, or logs.
- `Referrer-Policy: no-referrer` and `Cache-Control: no-store` curb leakage and caching.
- The OAuth backend **must** validate `state`/PKCE/redirect/issuer against context and defend session cookies against CSRF, session fixation, and related attacks.
- Remember the browser already sent the callback query URL **before the 303 response**. Proxies, CDNs, and servers must **never log raw callback queries** or must scrub sensitive parameters. Redirecting **does not undo** logs already written.

### Java Spring Boot illustration

This Java 17 / Spring MVC example demonstrates **callback binding and clean redirects**. `CallbackExchangeService` is a hypothetical internal interface, not a standard OAuth class; production implementations should use a maintained OAuth/OIDC library.

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class OAuthCallbackController {
    private final CallbackExchangeService callbackService;

    public OAuthCallbackController(
            CallbackExchangeService callbackService
    ) {
        this.callbackService = callbackService;
    }

    @GetMapping("/auth/callback")
    public ResponseEntity<Void> callback(
            @RequestParam("code") String code,
            @RequestParam("state") String state,
            HttpServletRequest request
    ) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid callback"
            );
        }

        // Service must verify state/context, PKCE verifier, issuer,
        // client registration, exchange code, and persist session safely.
        // Never log code, state, verifier, or tokens.
        callbackService.finishAndExchange(code, state, session);

        // Browser receives a clean URL; never put code/token in Location.
        return ResponseEntity.status(HttpStatus.SEE_OTHER)
                .location(URI.create("/app"))
                .cacheControl(CacheControl.noStore())
                .header("Referrer-Policy", "no-referrer")
                .header("Pragma", "no-cache")
                .build();
    }

    public interface CallbackExchangeService {
        void finishAndExchange(
                String code, String state, HttpSession session
        );
    }
}
~~~

**Limitations of the example:** the service must validate `state` against server-side transaction state, PKCE `code_verifier`, replay prevention, issuer/mix-up, and flow errors—none of which appear in the snippet. Secure cookies, BFF CSRF protection, timeouts, error pages that do not echo queries, and log redaction are also required. When `/auth/callback` returns `400` for missing params or bad `state`, use an **error handler that never prints raw URLs**. If sessions are weak, 303 and `HttpOnly` cookies will not stop session hijacking.

When using an OAuth/OIDC framework that already manages callbacks, configure the framework's **success handler/redirect** and log policy rather than re-implementing the protocol just to clean URLs.

## 8. SPA: call `history.replaceState` early, without treating it as the sole defense

An SPA public client may receive an authorization code at its callback URL and exchange it via an OAuth SDK with PKCE. Since JavaScript sees the URL, keep callback logic **minimal and run it before all other SDKs**.

Illustrative URL cleanup snippet:

~~~javascript
// Run at the callback entrypoint before analytics and third-party code.
// finishOAuthTransaction is a HYPOTHETICAL internal OAuth SDK API.
// It must verify state/PKCE/issuer and exchange the code per AS contract.

async function handleCallback() {
    const callbackUrl = new URL(window.location.href);
    const code = callbackUrl.searchParams.get("code");
    const state = callbackUrl.searchParams.get("state");
    const error = callbackUrl.searchParams.get("error");

    // Always use a fixed, clean, same-origin path.
    // Never retain pathname/query if pathname could hold secrets.
    window.history.replaceState(
        window.history.state, "", "/auth/processing"
    );

    if (error) {
        throw new Error("Authorization failed");
    }

    if (!code || !state) {
        throw new Error("Invalid OAuth callback");
    }

    // SDK must retrieve the code_verifier bound to this transaction state.
    // Never send code/state to analytics, loggers, or third parties.
    await finishOAuthTransaction({
        code,
        state,
        redirectUri: "https://app.example.test/auth/callback"
    });
}
~~~

Conditions to make this pattern safer:

1. **`finishOAuthTransaction` is not a built-in API**; use a compliant OAuth/OIDC SDK verifying `state`/PKCE and issuer. The snippet demonstrates cleaning the URL early before proceeding.
2. **`/auth/processing` must be a valid same-origin route.** `replaceState` replaces the current history entry without triggering network navigation; it cannot undo requests already sent to the server.
3. Preserve the **original `redirectUri`** used in the authorization/token requests; never pass `window.location.href` after mutating the URL as the `redirect_uri` for code exchange.
4. Never copy `code`/`state` into `localStorage`, analytics, exception messages, new queries, or history state. Keep those variables strictly transient in memory for the transaction.
5. Serve `Referrer-Policy: no-referrer` on the callback response, avoid third-party assets, and enforce CSP; if analytics run **before** cleanup, the URL may already have been collected.
6. If legacy flows could place tokens in the **path** or **fragment**, replace with a fixed clean path rather than stripping only `search`; never design new features around legacy URL tokens.
7. If an SDK expects to parse the URL itself, follow the **SDK's callback handling and cleanup hooks** rather than wiping the URL before the SDK reads it or stashing credentials somewhere unsafe.

### What `replaceState` can and cannot do

| Action | Does `history.replaceState` Handle It? |
|---|---|
| Remove query/fragment from **current address bar URL** | Yes, when given a proper clean URL |
| Replace **current history entry** with a clean URL | Yes |
| Send a new HTTP request | **No** |
| Erase URLs logged in CDN/reverse proxy logs | **No** |
| Erase URLs sent to analytics prior to execution | **No** |
| Revoke already-copied tokens | **No** |
| Purge copies from screenshots, clipboards, crash logs | **No** |
| Stop third-party scripts from reading URL **before cleanup** | **No** |

Thus, `replaceState` **shrinks client-side exposure duration**, rather than solving the full token transport lifecycle.

## 9. Implicit flow and tokens in URL fragments: why they must be retired

In legacy OAuth flows, the **Implicit grant** returned access tokens via fragment redirects:

~~~text
https://app.example.test/callback#access_token=TOKEN&token_type=Bearer&expires_in=3600
~~~

With that URL:

- Fragment `#access_token=...` **is omitted from HTTP requests to `app.example.test`** and **omitted from `Referer` headers** on subrequests in standard browsers.
- Yet any script running on the page, privileged extension, or compromised runtime can read `window.location.hash`.
- Tokens can land in browser history, copied/screenshotted URLs, crash reports, or analytics reading `window.location.href`.
- Front-channel bearer tokens in fragments widen exposure, especially to third-party scripts and XSS.

**The lasting fix** is not merely `replaceState`, but **migrating to Authorization Code + PKCE** and stopping direct access token issuance in authorization responses for new apps per modern recommendations. For existing legacy flows, plan migration, clear fragments as early as possible, restrict scripts, and handle potentially exposed tokens—**never treat "fragments stay out of `Referer`" as sufficient security**.

### OIDC hybrid/`form_post`

Some OIDC profiles transmit data via front channel or `response_mode=form_post`. POST bodies keep values out of URLs, yet **do not automatically prevent logging, XSS, CSRF, or misrouting**, so token purpose, audience, nonce, and app policies still apply. For typical web apps, choose **Code + PKCE** and keep access/refresh tokens out of URLs.

## 10. Sensitive data goes beyond access tokens

Classify URL parameters carefully during design:

| Data | May Appear in URL? | Handling |
|---|---|---|
| **Access token** | Should not | Use proper Authorization header; never query/path/fragment |
| **Refresh token** | No | Send only to AS token endpoint per protocol; protect storage |
| **ID token** | Avoid front channel unless required by profile | OIDC client validates and stores minimally; never use as API token |
| **Authorization code** | May appear in `?code=...` of OAuth code response | Single-use, PKCE, `state`, clean redirect, never log raw query |
| **OAuth `state`** | May appear in callback | Not an access token, yet enforces CSRF/transaction binding; keep out of logs/analytics |
| **OIDC `nonce` / PKCE `code_verifier`** | Never put `code_verifier` in callback URLs | Store transiently per transaction; verify and discard after use |
| **Password reset token / magic link** | Some products require one-time link delivery | Short TTL, single-use, `no-referrer`, zero third-party assets, exchange for secure session then clean redirect |
| **Signed download URL** | May be an intentional pattern | Treat URL as a bearer capability; bind scope/resource/TTL and curb logs/`Referer` |

**Authorization codes are not "harmless" just because they are not access tokens.** Even when single-use and bound to client/PKCE, they remain sensitive artifacts exploitable if leaked alongside verifiers or in weak flows.

### Magic links and signed URLs are controlled exceptions

When a design genuinely requires a link carrying a **one-time token** or signed URL (such as email verification or file download):

1. Treat the entire link as a **sensitive credential/capability**; avoid external analytics, images, fonts, or scripts before redemption.
2. Cap TTL, usage count, resource/permissions, and bind context appropriately; detect replay.
3. Serve `Referrer-Policy: no-referrer` on the landing page and redirect to a clean URL after redemption.
4. Never log raw queries; prevent email security scanners or link previews from **consuming the token** via GET requests by requiring CSRF-protected confirmation/user intent where appropriate.
5. Never cite these exceptions to justify `access_token=...` in API URLs.

## 11. Logs, proxies, CDNs, and analytics: blocking leaks across layers

Even when a `303` yields a clean URL afterward, the callback URL has already crossed **upstream** systems:

~~~text
Browser -> CDN -> Reverse proxy -> App /auth/callback?code=...
          |            |               |
          v            v               v
        access log    request log    framework/APM
~~~

**Systems that may record queries:** CDN edge logs, load balancers, ingresses, reverse proxies, app server access logs, tracing/APM, error monitors, SIEMs, API gateways, WAFs, and analytics scripts reading `window.location.href`.

### Minimum logging rules

| Never Log | Log Safer Data Instead |
|---|---|
| Full callback URL with `code`/`state` | Route template `/auth/callback`, method, status, request ID |
| `Authorization` headers, cookies, client secrets | Credential type, client reference, outcome, error code |
| Refresh/access tokens, compact JWT strings | System-issued pseudonymous token reference or grant reference |
| Full `Referer` on sensitive pages | Omit or log **origin only** when justified and permitted by policy |
| Token endpoint request/response bodies | Allowlisted grant type, granted scope, audience, and outcome |
| Unscrubbed query strings in exceptions/APM | Structured error code, event type, safe correlation ID |

Example safe callback log event:

~~~json
{
  "event": "oauth.callback.completed",
  "route_template": "/auth/callback",
  "http_method": "GET",
  "http_status": 303,
  "client_ref": "orders-web",
  "correlation_id": "req-pseudo-8f2",
  "outcome": "SUCCESS",
  "raw_url_logged": false,
  "token_in_log": false
}
~~~

This is an **illustrative event**: two booleans do not prove system-wide log safety. Verify with **dummy canary strings** across every collector and audit real logging policies.

### Why "regex-masking query params" can fall short

- Secrets may sit in **paths**, client-telemetry fragments, headers, or JSON payloads.
- URL encoding, casing variations, nested queries, delimiters, and pipeline normalization differences can slip past regexes.
- Masking only `access_token` while missing `code`, `id_token`, `refresh_token`, `token`, `session`, or vendor-specific fields.
- Full `Referer` headers can carry sensitive queries from **another page**, not just the current request URL.
- Downstream systems ingesting logs prior to redaction cannot automatically "recall" stored copies.

**Prefer allowlisting logged fields** (route template, status, latency, correlation ID, verified client reference) over blocklisting parameter names. On sensitive endpoints, disable raw access logs or redact at the **very first hop** of the pipeline.

## 12. When to use `no-referrer` site-wide vs. per-route?

`Referrer-Policy: no-referrer` suppresses `Referer` on all outbound requests from a page, including same-origin navigations. That affects analytics attribution and any feature relying on `Referer`.

A practical policy:

- **OAuth callbacks, password-reset/magic-link landings, pages capable of receiving sensitive URLs:** enforce `no-referrer` on the response and load no third-party assets prior to cleanup.
- **Ordinary app pages with zero secrets in URLs:** `strict-origin-when-cross-origin` or `origin` can fit privacy/threat models, **yet never allow tokens in URLs merely because policy sends "less."**
- **Links to untrusted domains:** add `rel=noreferrer` or targeted referrer policies where appropriate.
- **Gateways/edges:** verify the response header specifically on callback routes and error handlers, not just the homepage.
- **Overrides and compatibility:** watch out for HTML `referrerpolicy` attributes, `<meta name="referrer">`, redirects, and legacy WebViews.

**Never use `Referer` as authentication proof or a CSRF token.** Policies and browsers may omit it, and non-browser HTTP clients can forge it freely; CSRF defense requires dedicated mechanisms such as `state`, CSRF tokens, and cookie attributes.

## 13. Distinguishing referrer leaks from token replay and token confusion

A **referrer leak** is one vector sending a token or authorization code where it does not belong. Final impact depends on **the artifact type and receiver-side enforcement**.

| Scenario | What Leaks? | Additional Controls Required at Receiving Side |
|---|---|---|
| Bearer access token in query lands in Referer/logs | Complete bearer token copy | AS/RS scope/audience/TTL, revocation or denylists, API object policy |
| Single-use authorization code in query | Transaction-bound code | AS validates client, redirect, PKCE, `state`/mix-up, single-use |
| ID token in URL | Identity claims; abusable if system confuses token types | OIDC client validates ID token; API **rejects** ID tokens as access tokens |
| Refresh token in URL | Credential capable of minting new tokens | AS token endpoint, client/grant binding, rotation/reuse detection, revocation |
| DPoP-bound access token in URL | Token copy without private key | RS enforces DPoP proof, `cnf.jkt`, `htm`/`htu`/`ath`, and anti-replay |
| Password reset code in URL | One-time capability | Short-TTL reset endpoint, single-use, zero third-party subresources, confirmation policy |

**A signed JWT does not prevent replay.** JWS signatures prevent claim tampering when verified properly, yet an intact stolen bearer token copy can still be replayed. Even a token with `scope=read` requires object- and tenant-level checks.

**Never replace token validation with `Referrer-Policy`.** APIs must still validate JWT signatures or opaque introspection, issuer, audience, timestamps, token purpose, scope, and data permissions.

## 14. Responding when a token is found in a URL or Referer

When a live access or refresh token is spotted in a URL, treat it as a **suspected credential compromise**.

~~~mermaid
flowchart TD
    D["Credential found in URL/Referer"] --> Q["Identify token type, issuer, audience, scope"]
    Q --> I["Isolate log/analytics source and halt further recording"]
    I --> R{"Can token usage be blocked?"}
    R -->|"Yes"| V["Revoke token / grant / refresh family per policy"]
    R -->|"Stateless offline JWT"| M["Limit exposure until exp, deploy denylist or stateful check"]
    V --> P["Verify propagation across AS and all RSs"]
    M --> P
    P --> L["Audit API usage, refreshes, affected APIs/tenants"]
    L --> F["Fix URL transport, callback, Referrer-Policy, logs, and tests"]
~~~

Action steps:

1. **Never paste real tokens into tickets or chats** while describing the incident. Use pseudonymous references, system paths, and timestamps.
2. **Classify the artifact** from trusted AS/RS metadata: access/refresh/ID/code, JWT/opaque, audience/scope/client/grant, expiration, and status.
3. **Stop ongoing spread immediately:** remove token-bearing URLs from apps, delete public links, disable or scrub full-URL logging/analytics, and lock down log access per policy. Deleting one log entry does not guarantee all copies are gone.
4. **Revoke the right artifacts:** revoke access tokens at RSs if early termination is needed; revoke refresh tokens/grants at the AS to block further issuance; widen scope if client credentials/keys leaked.
5. **Verify real enforcement:** HTTP 200 from a revocation endpoint **does not prove self-validating APIs immediately block the JWT**. Verify propagation, caches, multi-region replication, and remaining TTL.
6. **Investigate impact:** through controlled audits, inspect API usage, refreshes, clients, tenants, and activity after exposure without blindly assuming an attacker exists.
7. **Fix root causes:** remove tokens from URLs, enforce `no-referrer` on callbacks, use clean redirects, stop logging queries, restrict third-party scripts, and test full redirect chains.
8. **Recover:** issue fresh credentials or re-authenticate over trusted channels; never reuse suspected compromised tokens.

### What if only a fragment held the token?

Even though `Referer` **excludes fragments**, scripts or copy/pasted URLs may still have captured the token. Audit analytics, XSS risks, browser history, and actual leakage indicators. If a full bearer token reached untrusted parties, follow revocation procedures; never treat "fragment absent from `Referer`" as proof of safety.

## 15. Case study: OAuth callback and analytics scripts

An app `orders-web` uses Authorization Code + PKCE. The AS redirects to:

~~~text
https://app.example.test/auth/callback?code=C123&state=S123
~~~

Suppose the callback returns HTML that immediately loads:

~~~html
<script src="/assets/app.js"></script>
<script src="https://metrics.example.test/analytics.js"></script>
~~~

Under default `strict-origin-when-cross-origin`:

1. The **same-origin** request `/assets/app.js` can send `Referer` containing `?code=C123&state=S123`, exposing the code to asset/CDN logs.
2. The **cross-origin HTTPS** analytics script request normally sends only the origin in `Referer`, not the full query. Yet once that script executes inside the document, it can read `window.location.href` and **exfiltrate queries/fragments directly**.
3. If the page or element sets `unsafe-url` or a legacy policy, **cross-origin `Referer` can also carry path/query**.
4. If the server exchanges the code and returns `303 Location: /app` immediately, the browser ends on a clean URL, yet **the incoming callback request already hit logs** and must still be redacted.
5. If the app calls `replaceState` only after analytics initialize, cleanup happens **too late** for already-transmitted telemetry.

### Remediation

| Layer | Before (Risky) | After (Controlled) |
|---|---|---|
| OAuth flow | Implicit / tokens in URL | Authorization Code + PKCE, tokens exchanged at AS |
| Callback response | Full HTML page with analytics | Backend handles and returns clean `303`, or minimal SPA callback |
| Referrer | Default policy only | `Referrer-Policy: no-referrer` on callbacks and errors |
| JavaScript | Third-party SDKs run pre-cleanup | Earliest possible cleanup; never collect full URLs |
| Logging | Logs `request_uri`/raw query/`Referer` | Allowlists route template, status, correlation ID |
| Browser history | Query/tokens remain in entry | Clean URL via `303`/`replaceState` as appropriate |
| Token storage | Tokens in URL / loose copies | Secure channel and storage per architecture |
| Revocation | No leak playbook | Revocation/denylist/introspection + clear audit/SLA |

**Case takeaway:** `Referrer-Policy` shrinks part of the leak surface, yet a complete fix requires **keeping bearer tokens out of URLs** and **keeping authorization codes out of analytics, request logs, and history any longer than necessary**.

## 16. Practical testing: never use production tokens

Use **dummy values** in test/staging environments to inspect requests, logs, and browser behavior. Markers like `TEST_CODE_CANARY_123` or `TEST_TOKEN_CANARY_456` help trace leaks without exposing real credentials to analytics tools.

### Test matrix

| Test | Procedure | Expected Outcome |
|---|---|---|
| **T1 — Same-origin** | Open callback with dummy code and load `/assets/app.js` | With `no-referrer`, zero `Referer` contains the dummy code |
| **T2 — Cross-origin HTTPS** | Test page loads dummy external asset/analytics | Zero dummy code/token in `Referer` or telemetry |
| **T3 — URL fragment** | Open `/callback#access_token=TEST_TOKEN...` | Fragment absent from HTTP requests/`Referer`; app still cleans it without sending to SDKs |
| **T4 — Clean callback** | Complete test code flow | Browser lands on fixed clean URL without `code`, `state`, or tokens |
| **T5 — Redirect Location** | Inspect 302/303 responses | `Location` contains zero tokens, codes, or secrets |
| **T6 — Server/edge logs** | Search authorized CDN/proxy/app/APM logs for canary | Zero canary hits across audited log sinks |
| **T7 — Third-party analytics** | Capture test analytics payloads | Zero full `window.location.href` carrying sensitive queries/fragments |
| **T8 — Authorization header** | Client calls test API using valid staging dummy bearer token | Token absent from URLs and logs |
| **T9 — Error page** | Intentionally send callback with missing/invalid `state` | Error response keeps `no-referrer`/`no-store` and prints no raw URL |
| **T10 — Browser history** | Complete callback, test back/forward/reload | Sensitive URL does not linger in current entry; old callback handled safely |
| **T11 — State/PKCE** | Exchange code with wrong state or mismatched verifier | Token endpoint/client rejects; cleanup never breaks validation |
| **T12 — Multi-provider OAuth** | Response from unexpected issuer | Client blocks mix-up without sending code to wrong AS |
| **T13 — Refresh token** | Exercise refresh flow | RT reaches AS/token endpoint only; never URLs, logs, or business APIs |
| **T14 — DPoP/mTLS** | Use bound token on test API without proof | RS rejects; never downgrades to query bearer |
| **T15 — Post-leak revocation** | Revoke test token then call RSs | Rejected within defined mechanism/SLA |
| **T16 — Legacy browsers/WebViews** | Test policy/redirects on supported clients | Safe behavior; if policy unsupported, tighten URL design further |

**Never use real production tokens** to test referrer leaks or trace canaries. Tests may record URLs in tools; use strictly synthetic tokens or least-privilege staging credentials under approved procedures.

### Developer Tools inspection tips

- Inspect **Network → Request Headers** to see the exact `Referer` sent to each origin.
- Inspect **Response Headers** on callbacks and redirects to confirm `Referrer-Policy` and `Cache-Control`.
- Inspect **Location** headers on redirects to verify zero queries, codes, or tokens.
- Inspect the callback's **Request URL** to remember the initial query reached the server layer; `Referrer-Policy` cannot erase it there.
- Inspect test analytics payloads/logs for canary markers even when `Referer` shows origin only.
- Never screenshot or share HAR files containing live credentials; HARs capture cookies, tokens, and authorization codes.

## 17. Common misconceptions

**"HTTPS makes tokens in URLs safe."** False. HTTPS does not stop browser history, app/CDN logs, or legitimate referrer recipients from storing URLs.

**"Tokens in fragments `#...` appear in `Referer`."** Usually false: browsers strip fragments from `Referer`. However, scripts, telemetry, and history can still read them.

**"Modern browsers default to origin-only, so queries never leak."** False. Under `strict-origin-when-cross-origin`, **same-origin** requests can send full path and query; custom policies, overrides, or older browsers also behave differently.

**"Setting `Referrer-Policy: no-referrer` erases the token completely."** False. It controls outbound `Referer` headers from the page; it does not erase the initial request URL, history, JavaScript access, or already-written logs.

**"Calling `history.replaceState` revokes the token."** False. It only edits the browser's history entry and has zero effect on the AS or Resource Server.

**"Authorization codes aren't access tokens, so logging them is fine."** False. Codes are sensitive artifacts—typically single-use and bound, yet still must never be logged or leaked.

**"Signed JWTs don't have to worry about URL leaks."** False. JWS signatures block claim tampering, **not replay** of a stolen bearer copy.

**"Moving tokens from query to path avoids leaks."** False. Paths are part of the request URL and still appear in `Referer` and logs.

**"Just wipe the query and skip state/PKCE checks."** False. Callbacks must finish security validation; schedule cleanup carefully so you **do not discard transaction context** or send codes to the wrong AS.

## 18. Deployment and incident response checklist

1. **Keep tokens out of URLs:** zero bearer access/refresh tokens in queries, paths, or fragments of modern API/browser flows.
2. **Use proper channels:** access tokens in matching Authorization headers; refresh tokens exclusively to the AS token endpoint; ID tokens solely for the OIDC client.
3. **Choose Code + PKCE:** for browser/native clients, never issue access tokens via implicit front-channel flows in new designs.
4. **Protect callbacks:** verify `state`, PKCE, issuer/AS mix-up, single-use codes, redirect URIs, and client bindings.
5. **Redirect to clean URLs early:** `303 See Other` from BFF or `history.replaceState` in a minimal SPA callback; `Location` holds zero credentials.
6. **Serve `Referrer-Policy: no-referrer` on callbacks and sensitive pages**, including error handlers, before loading subresources.
7. **Never rely solely on browser defaults:** test same-origin `Referer` and all supported browsers/WebViews.
8. **Understand fragments:** excluded from HTTP `Referer`, yet readable by JS, analytics, history, and URL sharing.
9. **Block third parties before cleanup:** never load analytics or tag managers on callbacks while sensitive URL parameters remain.
10. **Enforce TLS and cookie protection:** HTTPS, appropriate `Secure`/`HttpOnly`/`SameSite`, plus BFF CSRF/session policies.
11. **Protect the entire log pipeline:** CDN/edge/proxy/APM/error reports/analytics record zero raw URLs, `Referer`s, or `Authorization` headers with credentials.
12. **Handle exceptional URL capabilities:** magic links/signed URLs must use short TTLs, single-use/narrow scope where needed, `no-referrer`, and clean redirect after redemption.
13. **Never confuse cleanup with revocation:** genuinely exposed tokens must be revoked/blocked via AS/RS, refresh/grant/denylist/introspection as needed.
14. **Test with dummy canaries:** network, logs, history, redirects, error pages, JS telemetry, CSRF/PKCE/mix-up, and headers.
15. **Recognize limits:** `Referrer-Policy` cannot erase initial requests, synced history, saved HAR/log files, or already-stolen token copies.
16. **Verify downstream endpoints:** every Resource Server still checks issuer, audience, token purpose, scope, timestamps, state, and object/tenant policies.

**Conclusion:** to reliably **strip tokens from URL referrers**, first **never put bearer tokens in URLs**, then **keep authorization codes in callback URLs for the briefest possible window**, enforce **`Referrer-Policy: no-referrer`**, redirect to clean URLs, and block query/`Referer` recording across all log and analytics layers. Fragments stay out of `Referer` yet remain unsafe places to stash access tokens. Any exposed token still requires **real revocation at the AS and Resource Servers**, alongside validating JWT/opaque tokens, audiences, scopes, and resource permissions.

### Referenced standards and guides

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token presentation, URI query risks, and credential protection.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization codes, token responses, and historical flows.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): binding code exchanges to verifiers.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): flow security and preventing front-channel access token exposure.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external browsers and native app redirects.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): issuer identification and mitigating authorization-server mix-up.
- [MDN — Referer request header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referer): how browsers transmit source URLs.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy): `no-referrer`, `origin`, and `strict-origin-when-cross-origin` policies.
- [MDN — History.replaceState()](https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState): replacing the current history entry URL.
- [OWASP OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth 2.0 security checkpoints.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): avoiding secret logging and protecting audit logs.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): designing single-use reset tokens and limiting leaks.
