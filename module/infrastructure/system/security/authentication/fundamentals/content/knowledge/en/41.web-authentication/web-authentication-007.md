# Cross-site leakage — Preventing authentication data leaks across websites

A user signs in to an application at `accounts.example.com`. After authenticating, the application redirects them to a reporting page. This page loads images, analytics scripts, and a support widget from external providers. A callback URL still retains the authorization code in its query string; as the browser fetches third-party resources, portions of the URL may appear in `Referer` headers, logs, or telemetry systems. Another link opens an untrusted website and may expose the current path. Cookies scoped to the entire parent domain also let a weakly protected subdomain impact authentication boundaries.

**Cross-site leakage** is the unintended disclosure, inference, or transfer of sensitive data or signals from one website/origin to another site/origin beyond the intended scope. The leaked data can be an access token, authorization code, session identifier, email address, login status, response contents, or even a side-channel signal revealing that a user accessed a specific resource.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson helps learners understand browser origin/site boundaries, the Same-Origin Policy (SOP), CORS, `Referer`, cookies, browser storage, caches, OAuth/OIDC redirects, and XS-Leaks side channels. Learners learn how to keep authentication data out of URLs, prevent third-party assets from receiving sensitive information, protect callbacks, secure cross-window messaging, and configure browser security headers. The goal is to keep authentication data strictly within its trust boundary when navigating, embedding content, or interacting with other websites.

## 1. What is cross-site leakage?

Cross-site leakage happens when one site can obtain data or infer information about another site that the design did not intend to share. Not all cases involve directly reading responses. Examples include:

- **Direct disclosure:** tokens, codes, session IDs, or PII appear in URLs, `Referer` headers, logs, or third-party requests.
- **Credential exposure:** cookies or bearer tokens are sent to unintended hosts/subdomains.
- **Cross-origin reads:** CORS misconfigurations let untrusted origins read responses holding sensitive data.
- **Cross-window message leaks:** `postMessage` sends data to the wrong origin or accepts unverified messages.
- **Cache leakage:** private responses are cached and served back in an inappropriate browser/cache context.
- **State inference:** another site infers whether a user is signed in, accessed a resource, or holds certain data via timing, response size, load status, or navigation behavior.

Cross-site leakage can enable phishing, account enumeration, personal data exposure, token theft, or session hijacking. Leaked items do not have to be passwords; an authorization code, session state, or login-status signal can still be valuable.

### 1.1. Distinguishing from XSS and CSRF

| Concept | Core issue | Example |
| --- | --- | --- |
| Cross-site leakage | Data or signals from site A are disclosed/inferred on site B | Callback URL containing a code is sent in `Referer` |
| Cross-site scripting (XSS) | Attacker executes scripts inside a trusted origin | Malicious script reads a token from `localStorage` |
| Cross-site request forgery (CSRF) | Browser sends an action-triggering request to a target site with auto-attached credentials | Malicious page triggers a `POST` to change email via session cookie |
| Clickjacking | User is tricked into interacting with an embedded UI | Fake page overlays buttons atop a bank iframe |
| Open redirect | Trusted website redirects to an attacker-controlled target | Login callback forwards code/token to attacker domain |
| XS-Leaks | Another site infers data via browser side channels | Measuring load events or timing to infer account existence |

These classes can combine. XSS can read same-origin data; CSRF can dispatch requests without reading responses; cross-site leakage can expose information even when SOP blocks JavaScript from reading bodies. One control such as `SameSite` cookies does not replace CORS, CSP, URL hygiene, or `postMessage` validation.

## 2. Origin, site, and the Same-Origin Policy

Browsers use origins to isolate websites. An origin is defined by the tuple:

- Scheme: e.g., `HTTPS`.
- Host: e.g., `app.example.com`.
- Port: e.g., `443`.

Two URLs share an origin only when all three components match under browser rules. Thus:

- `https://app.example.com` and `https://app.example.com:443` generally share an origin.
- `http://app.example.com` differs from `https://app.example.com`.
- `https://api.example.com` differs from `https://app.example.com`.
- `https://app.example.com` differs from `https://app.example.net`.

**Site** is broader than origin, typically based on scheme and registrable domain (`eTLD+1`). Two subdomains like `app.example.com` and `api.example.com` may be same-site yet remain cross-origin. This distinction matters for `SameSite` cookies, CORS, and SOP.

### 2.1. Same-Origin Policy

SOP restricts a document/script from reading data across different origins. It prevents arbitrary JavaScript from inspecting DOM trees, responses, or storage of another site. Yet SOP does not block all cross-origin interactions:

- Browsers can navigate to other sites.
- Pages can submit forms or load images/scripts per browser rules.
- Certain resources can be embedded even though scripts cannot read their responses.
- CORS can open response reading to server-approved origins.
- `postMessage` lets windows communicate when the app explicitly sends/receives messages.

Hence, "SOP is active" does not guarantee zero data leaks. A sensitive URL can still land in history, logs, or `Referer` headers even when an external page cannot read the app's response body.

### 2.2. Same-site does not mean equal trust

A legacy subdomain, preview environment, marketing page, or upload host may be operated by another team with weaker controls. Even though browsers treat it as same-site, never automatically trust every sibling subdomain.

Example:

- `app.example.com` hosts the authenticated application.
- `blog.example.com` runs a CMS with third-party plugins.
- `uploads.example.com` serves user-uploaded content.
- `legacy.example.com` is unmaintained.

If the session cookie sets `Domain=.example.com`, multiple subdomains can receive it. A compromised subdomain increases session exposure or cookie-tossing risk. Prefer host-only cookies and isolate apps of different trust levels onto separate domains when suitable.

## 3. Sources of cross-site leakage in web authentication

| Source | Data that can leak | Risk |
| --- | --- | --- |
| Query string/path | Authorization code, token, email, reset identifier | History, `Referer`, proxy/app logs |
| `Referer` header | Previous page URL, potentially with path/query | External websites or analytics receive details |
| Third-party scripts | DOM, URL, user state, and page data within script scope | Vendor script compromised or altered |
| Browser storage | Tokens/session metadata | Readable via XSS or same-origin scripts |
| Broad cookie `Domain` | Session cookie sent to multiple subdomains | Subdomain compromise, cookie injection |
| CORS misconfiguration | API responses readable by external origins | Data exfiltration via JavaScript |
| `postMessage` | Tokens, user profiles, or auth results | Sent to wrong origin or accepts forged messages |
| Redirects/callbacks | Code, `state`, or token sent to wrong host | Open redirects, callback leaks |
| Browser cache/service worker | Private responses retained | Shared devices, flawed cache keys, overly broad SW scope |
| Iframe/resource probing | Login status or inferred data | Clickjacking and XS-Leaks |
| Logs/analytics/error reporting | URLs, headers, or form metadata | Credentials stored outside trust boundary |
| Downloads/filenames/notifications | PII or account status | External systems store metadata |

Analysis must cover both directly transmitted data and inferable signals. Do not search only for passwords in logs; a path like `/users/123` or a query parameter holding an email also leaks personal information.

## 4. URLs, query strings, and Referer leakage

URLs spread across many places: browser history, bookmarks, sync, proxies, CDNs, WAFs, access logs, analytics, crash reports, and `Referer` headers. Therefore, keep bearer secrets and sensitive data out of URLs whenever possible.

### 4.1. Keep tokens and secrets out of URLs

Avoid:

- Access tokens or refresh tokens in queries/paths.
- Session IDs or recovery secrets in URLs.
- Passwords, OTPs, or API keys in query parameters.
- Unnecessary PII in redirect URIs.

In particular, bearer tokens in URLs are easy to copy, cache in history, and leak externally. URL fragments (`#...`) are not sent in standard HTTP requests like query strings, yet same-page JavaScript can still read them; they can also appear in browser history, crash telemetry, or be stolen by same-origin scripts.

Prefer:

- Sending credentials via `Authorization` headers or properly protected cookies.
- For sensitive forms, using `POST` bodies over HTTPS without logging sensitive bodies.
- For OAuth/OIDC, using Authorization Code Flow + PKCE with back-channel code exchange.
- Redirecting to a clean URL stripped of sensitive code/`state` after processing callbacks.
- Keeping tokens out of HTML, DOM nodes, data attributes, and global JavaScript objects.

### 4.2. Referer header

When fetching resources or navigating, browsers may attach a `Referer` header for the destination. Modern defaults often trim cross-origin details, yet applications should not rely on defaults because configurations, browsers, embedded webviews, and legacy clients vary.

Consider a page:

`https://accounts.example.com/oauth/callback?code=secret-code&state=opaque-state`

If that callback page loads a script or image from `analytics.vendor.test`, `Referer` can reveal the origin or parts of the URL depending on the Referrer Policy. Even though codes are normally PKCE-protected and single-use, they should not leak unnecessarily.

Set explicit policies:

~~~http
Referrer-Policy: no-referrer
Cache-Control: no-store
Pragma: no-cache
~~~

For links opening new tabs, `rel="noopener noreferrer"` can be used where suitable. `no-referrer` limits outgoing `Referer` data; `noopener` prevents the opened page from manipulating `opener`. Understand their distinct roles.

### 4.3. Redirecting to a clean URL

A callback should:

1. Receive `code`/`state` at the registered endpoint.
2. Verify `state` and transaction server-side.
3. Exchange the code via back-channel at the token endpoint.
4. Delete the pending callback transaction.
5. Redirect the browser to a clean route containing no codes or tokens.
6. Return `no-store`/`no-referrer` headers and avoid loading third-party assets before cleaning the URL.

Redirecting does not erase the URL from browser history in every case, yet stops subsequent requests from carrying the callback URL as their `Referer`. Suppress URL query logging at edge/proxy and application layers.

## 5. OAuth/OIDC callbacks and leakage

OAuth/OIDC include multiple parameters to protect transactions, but apps still must handle responses carefully.

### 5.1. Authorization Code Flow + PKCE

For public clients like SPAs/mobile apps, use Authorization Code Flow with PKCE. The authorization server returns an authorization code to the registered redirect URI. The client or backend exchanges the code using the code verifier. Codes are short-lived and single-use.

Controls:

- Exact redirect URI allowlists; never broad wildcards or redirects driven by arbitrary query parameters.
- Generate random `state`, bind it to the browser transaction, and check it on callback.
- Generate a random PKCE `code_verifier`; send only `code_challenge` in the authorization request.
- Use `nonce` for OIDC ID tokens and check `nonce` in the response.
- Exchange codes at the token endpoint over the back channel; never put access/refresh tokens in redirect URLs.
- Scrub the callback URL once complete.
- Never load analytics, ads, or third-party scripts on callback pages.
- Never log callback query strings containing codes/`state`.

PKCE mitigates code interception; `state` defends against login CSRF and transaction mix-ups; `nonce` binds the ID token to the authentication request. They serve distinct functions and one should not be dropped merely because another is enabled.

### 5.2. Avoid implicit flow and fragment tokens

Implicit flow previously returned access tokens directly in URL fragments. While fragments are omitted from HTTP requests, same-origin scripts can read them and tokens can leak via XSS, extensions, or browser state. For new applications, prefer Authorization Code + PKCE per OAuth Security Best Current Practice.

### 5.3. Open redirects

A callback or post-login route must never redirect to an arbitrary client-supplied URL. If an attacker can divert authorization responses to their own domain, codes or transaction details can leak.

- Use exact-matched registered redirect URIs.
- For internal return paths, normalize and allowlist routes.
- Reject unexpected schemes/hosts, protocol-relative URLs, and encoded bypasses.
- Never trust `Referer` or query parameters as unverified redirect destinations.
- Test double encoding, Unicode hostnames, and nested redirects.

## 6. Cookies and domain boundaries

Browsers automatically attach cookies based on domain, path, `Secure`, and `SameSite` rules. Cookie settings determine which subdomains and cross-site requests can carry sessions.

### 6.1. Host-only cookies

Omitting `Domain` creates a host-only cookie sent solely to the setting host. Avoid `Domain=.example.com` for session cookies unless cross-subdomain sharing is truly required.

A session cookie can use:

~~~http
Set-Cookie: __Host-session=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The `__Host-` prefix enforces `Secure`, `Path=/`, and no `Domain` in supporting browsers, reducing cookie injection from sibling subdomains. Cookie values must be opaque, random, and free of PII.

### 6.2. Secure, HttpOnly, and SameSite

- **Secure:** transmit over HTTPS only.
- **HttpOnly:** JavaScript cannot directly read the cookie via `document.cookie`; reduces raw session cookie theft via XSS, though does not prevent XSS from making same-origin requests.
- **SameSite=Strict:** restricts cookies on cross-site requests; can disrupt login/SSO navigation.
- **SameSite=Lax:** permits certain safe top-level navigations; typically a balanced choice for session cookies.
- **SameSite=None; Secure:** allows cookies in cross-site contexts when necessary, requiring strong justification and matching CSRF defenses.

`SameSite` operates on sites rather than origins. A subdomain sharing the registrable domain can still be same-site. Hence, `SameSite` does not replace host-only cookies, CSRF tokens, `Origin`/Fetch Metadata checks, or trust boundaries.

### 6.3. Cookie tossing and sibling subdomains

An untrusted subdomain might try setting cookies targeting the parent `Domain` or colliding on name/path. Applications should:

- Prefer host-only cookies and the `__Host-` prefix.
- Avoid ambiguous cookie names or relying on duplicate-cookie ordering.
- Never trust broad domain cookies writable by sibling hosts.
- Isolate user-generated content/uploads onto separate sites where possible.
- Revoke and rotate sessions following any subdomain incident.

## 7. Browser storage and token exposure

### 7.1. localStorage and sessionStorage

Web Storage is partitioned by origin, yet every same-origin script can access it. If an access token sits in `localStorage`, XSS can read and exfiltrate it. `sessionStorage` is tighter to tab/session lifecycles, yet remains readable by same-origin scripts and vulnerable to XSS.

No client storage location is completely safe against XSS. Storage choices must follow the threat model:

- For web apps with a backend, consider a Backend-for-Frontend (BFF): the browser holds an `HttpOnly` session cookie while the backend stores access/refresh tokens and proxies API calls.
- If an SPA retains access tokens, minimize lifetimes, scopes, and audiences while enforcing strict CSP/XSS defenses; avoid keeping long-lived refresh tokens in JavaScript-accessible storage.
- Never store session IDs or bearer tokens in IndexedDB, Cache API, or service workers just because they seem "harder to see."
- Never serialize credentials into persisted Redux state, URLs, crash reports, or client analytics.

### 7.2. IndexedDB, Cache API, and Service Workers

IndexedDB and Cache API share origin storage and remain accessible to same-origin scripts. Service workers can intercept requests and cache responses. If a service worker is replaced by malicious script or flawed caching policies, private data can persist after logout.

Controls:

- Never cache responses holding credentials or sensitive data needlessly.
- Set `Cache-Control: no-store` on authentication, callback, and sensitive responses.
- Design logout to revoke server sessions and purge relevant client-side caches/tokens.
- Scope service workers tightly; review script updates and deployments.
- Prevent stale service workers from serving outdated login or callback pages.
- Never cache private API responses under keys lacking user/tenant context.

### 7.3. BFF pattern

In a BFF, the browser communicates with a same-origin backend-for-frontend using a session cookie. The BFF holds OAuth tokens server-side and calls upstream APIs. This reduces tokens in JavaScript/browser storage, yet the BFF must still protect session cookies, CSRF, SSRF, token caches, and upstream authorization.

~~~mermaid
flowchart LR
    B[Browser] -->|Host-only HttpOnly session cookie| F[BFF]
    F -->|Server-side access token| A[API / Resource server]
    F --> I[Authorization server]
    B -. does not hold refresh token .-> F
~~~

A BFF does not eliminate XSS: malicious same-origin scripts can still call BFF endpoints under the user's session and read permitted responses. Keep standard CSP, output encoding, CSRF controls, reauthentication, and authorization in place.

## 8. CORS and API data

CORS enables servers to declare which origins browsers allow to read cross-origin responses. CORS is not authentication, does not stop all cross-origin requests, and does not shield servers from non-browser clients.

### 8.1. Secure configuration

For APIs returning sensitive data:

- Allowlist exact origins matching scheme, host, and port.
- Never reflect arbitrary `Origin` headers into `Access-Control-Allow-Origin`.
- Never combine wildcard `*` with `Access-Control-Allow-Credentials: true`.
- Enable credentials only when needed and backed by CSRF defenses.
- Expose only necessary response headers.
- Restrict allowed HTTP methods and request headers.
- Handle `Origin: null` cautiously; avoid broadly allowlisting it.
- Return `Vary: Origin` when responses vary by `Origin` so caches do not mix results.

Example policy for an authorized frontend:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type, X-CSRF-Token
Vary: Origin
~~~

Only enable `Access-Control-Allow-Credentials` when browsers must send cookies or credentials mode. When enabled, allowlist specific trusted origins; never echo whatever `Origin` the request supplies.

### 8.2. Why does CORS not block CSRF?

A cross-site HTML form can submit certain requests to a target site even though the sending page's JavaScript cannot read the response. If the browser automatically attaches session cookies, the server can still execute the action. Therefore:

- Require CSRF tokens for state-changing requests when cookies serve as credentials.
- Check `Origin`/`Referer` per policy.
- Use Fetch Metadata headers such as `Sec-Fetch-Site` for layered defense.
- Configure appropriate `SameSite` cookies.
- Never perform state changes via `GET`.

CORS primarily controls script reading of responses; it does not replace CSRF protection.

## 9. postMessage and window/iframe communication

`postMessage` enables cross-origin communication between browsing contexts. It is useful for popup logins, embedded identity providers, or iframes, yet can leak tokens if target origins are overly broad or receivers trust unverified data.

### 9.1. Sending messages securely

- Specify an exact `targetOrigin`, e.g., `https://app.example.com`; never use `*` for sensitive data.
- Send only the minimum data required; avoid sending refresh tokens or session secrets unless mandatory.
- Avoid wildcards because a window might navigate to another origin before delivery.

~~~javascript
const target = new URL("https://app.example.com");
popup.postMessage(
  { type: "AUTH_COMPLETE", transactionId: "opaque-tx-ref" },
  target.origin
);
~~~

### 9.2. Receiving messages securely

- Check `event.origin` with exact matching.
- Verify `event.source` matches the expected window/iframe.
- Validate schema, type, length, and transaction state.
- Confirm the message belongs to an active transaction and process it once.
- Never trust origin strings self-reported inside the message payload.
- Avoid passing access tokens via `postMessage` if signaling callback completion suffices; the backend can finish code exchange via back-channel.

~~~javascript
window.addEventListener("message", (event) => {
  if (event.origin !== "https://id.example.org") return;
  if (event.source !== expectedIdentityPopup) return;
  if (!event.data || event.data.type !== "AUTH_COMPLETE") return;
  if (typeof event.data.transactionId !== "string") return;
  if (event.data.transactionId !== pendingTransactionId) return;

  completePendingLogin(event.data.transactionId);
});
~~~

This snippet is illustrative; production must handle popup lifecycles, replay, timeouts, environment-specific origin config, and never treat a standalone message as authentication proof. The server still verifies `state`/code/tokens per protocol.

## 10. XS-Leaks and inferring authentication state

XS-Leaks (Cross-Site Leaks) are techniques that infer cross-origin data through side channels even when SOP prevents reading responses directly. Attackers can observe:

- Resource load timing.
- Whether a resource loads, redirects, or errors.
- Response sizes or rendering differences.
- Frame/window existence or navigation counts.
- Cache behavior and browser states.
- Differences in endpoint reactions when users are logged in vs. logged out.

For example, a malicious site might embed a profile endpoint in an iframe and measure load/timing events to deduce whether the user is signed in. Even without reading the profile, it learns authentication status.

### 10.1. Mitigating XS-Leaks

- Use COOP to isolate browsing contexts and restrict opener linkages.
- Use CORP/CORS appropriately to control resource embedding/reading.
- Use CSP `frame-ancestors` or `X-Frame-Options` to block framing of sensitive pages.
- Avoid noticeably different responses based on account existence on public endpoints.
- Minimize unnecessary side effects and timing variations.
- Use Fetch Metadata to distinguish cross-site navigations/resource requests where suitable.
- Prevent account-status endpoints from returning easily inferable differences to anonymous callers.
- Partition caches and avoid publicly caching sensitive data.

Not every timing difference can be eliminated. Prioritize endpoints exposing sensitive facts, evaluate observable signals, and minimize meaningful distinguishability.

## 11. Browser security headers and isolation

These headers help close multiple leakage paths:

| Header | Role | Notes |
| --- | --- | --- |
| `Referrer-Policy` | Controls outgoing `Referer` data | `no-referrer` suits callbacks and secret-bearing pages |
| `Cache-Control` | Governs caching | `no-store` for auth/sensitive responses |
| `Content-Security-Policy` | Restricts scripts/resources/frames | Reduces XSS and third-party asset exposure |
| `X-Frame-Options` / CSP `frame-ancestors` | Controls framing | Prefer CSP `frame-ancestors` for modern policies |
| `Cross-Origin-Opener-Policy` (COOP) | Isolates browsing context groups | Can affect popup/SSO flows; test thoroughly |
| `Cross-Origin-Resource-Policy` (CORP) | Restricts which sites/origins load resources | Choose `same-origin`/`same-site`/`cross-origin` as needed |
| `Cross-Origin-Embedder-Policy` (COEP) | Requires cross-origin subresources to opt in | Can impact third-party integrations |
| `X-Content-Type-Options` | Prevents MIME sniffing | Use `nosniff` |
| `Permissions-Policy` | Restricts browser features | Does not replace auth, yet shrinks attack surface |

Example headers for a sensitive page:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{random}'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'
~~~

CSP nonces must be freshly generated per response and bound strictly to authorized scripts. Never paste a static nonce into templates. CSP cannot fix XSS vulnerabilities if the policy is overly permissive or nonces are reused.

### 11.1. COOP/COEP and popup authentication

COOP isolates pages from other browsing context groups, limiting opener-based leaks. However, overly strict policies can break `window.opener` links in OAuth/SSO popups or disrupt `postMessage` callbacks. Designs must pick an explicit popup or redirect model, test target browsers, and never weaken site-wide policies solely to patch an unreviewed integration.

## 12. Third-party scripts, analytics, and supply chain

Third-party scripts running in a document share access to the DOM and whatever data the origin permits. A compromised or modified analytics tag, chat widget, A/B testing script, or tag manager can read URLs, page content, and form states.

On login, MFA, recovery, and OAuth callback pages:

- Do not load ad scripts, analytics, or non-essential widgets.
- If telemetry is required, emit minimal events without URL queries, emails, tokens, or form fields.
- Enforce CSP allowlists/nonces and tighten `script-src`.
- Use Subresource Integrity (SRI) for static external assets where applicable.
- Pin versions, review vendor permissions, and maintain an emergency script kill switch.
- Never place secrets inside `dataLayer`, global JS objects, or DOM attributes.
- Exclude sensitive pages from general tag managers if tags cannot be tightly controlled.

SRI detects tampered static content against an expected hash, yet cannot stop overly broad permissions or logic flaws inside a legitimate vendor's script.

## 13. Caches, browser history, and logout

Responses containing authentication details or private data need proper caching controls. Browser caches, shared proxies, and service workers can retain responses unexpectedly.

### 13.1. Cache control

- Use `Cache-Control: no-store` on login pages, callbacks, token responses, recovery pages, and sensitive responses that should not be cached.
- For private user data requiring personal caching, use `private` with short lifetimes and ensure cache keys include user/tenant context.
- Do not rely solely on `Pragma: no-cache` for modern HTTP; set explicit `Cache-Control`.
- Verify CDNs do not cache authenticated responses under generic URLs or ignore `Vary`.
- Never cache redirect callbacks carrying codes or tokens.

### 13.2. Logout

Logout should:

1. Revoke or invalidate the server-side session.
2. Clear cookies using the exact name/path/domain attributes originally set.
3. Clear tokens from client-side memory/storage per application model.
4. Purge caches/service worker entries holding sensitive data when necessary.
5. Navigate to a clean page devoid of tokens or session identifiers.
6. Coordinate IdP logout/federated sessions per protocol if applicable.

Clearing browser cookies without server-side revocation leaves stolen cookies usable. Conversely, revoking server sessions without clearing browser state can break UX or expose stale data in old UI views.

## 14. Java/Spring: secure response and callback configuration

The examples below illustrate server-side settings. API names may vary by Spring version; use a maintained security framework and test against your real deployment.

### 14.1. Security headers and session cookies

~~~java
http
    .headers(headers -> headers
        .contentSecurityPolicy(csp -> csp
            .policyDirectives(
                "default-src 'self'; object-src 'none'; base-uri 'none'; " +
                "frame-ancestors 'none'; form-action 'self'"
            )
        )
        .referrerPolicy(referrer -> referrer
            .policy(ReferrerPolicyHeaderWriter.ReferrerPolicy.NO_REFERRER)
        )
        .frameOptions(frame -> frame.deny())
    )
    .sessionManagement(session -> session
        .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
    );
~~~

Session cookies must be configured as `Secure`, `HttpOnly`, appropriate `SameSite`, and host-only per deployment. For example, app configuration may use the `__Host-` cookie prefix, `Path=/`, `Secure`, and omit `Domain`. Never copy sample configs while overlooking HTTPS, SSO, and CSRF requirements.

### 14.2. Scrubbing callback URLs

Controller pseudocode:

~~~java
ResponseEntity<Void> oauthCallback(
        String code,
        String state,
        HttpServletRequest request) {

    PendingAuthTransaction tx =
        transactionStore.findByBrowserSessionAndState(
            request, state
        );
    if (tx == null || tx.isExpired() || tx.isConsumed()) {
        return ResponseEntity.status(401).build();
    }

    TokenResponse tokens = oauthClient.exchangeCode(
        code,
        tx.codeVerifier(),
        tx.redirectUri()
    );

    oidcValidator.validate(tokens.idToken(), tx.nonce());
    sessionService.createAuthenticatedSession(tx.subject(), tokens);
    transactionStore.consume(tx.id());

    return ResponseEntity.status(303)
        .header("Cache-Control", "no-store")
        .header("Referrer-Policy", "no-referrer")
        .location(URI.create("/app/home"))
        .build();
}
~~~

This is pseudocode. Production requires constant-time or framework-safe `state` verification, ID token issuer/audience/signature/`nonce` checks, PKCE verifier validation, exact redirect URI matching, transaction binding, CSRF checks, and atomic single-use consumption. Never log codes, `state`, token responses, or full callback URLs. Prefer maintained OAuth2/OIDC client libraries over custom protocol implementations.

### 14.3. CORS allowlist

~~~java
CorsConfiguration config = new CorsConfiguration();
config.setAllowedOrigins(List.of("https://app.example.com"));
config.setAllowedMethods(List.of("GET", "POST"));
config.setAllowedHeaders(List.of("Authorization", "Content-Type", "X-CSRF-Token"));
config.setAllowCredentials(true);
config.setMaxAge(600L);
~~~

Enable `allowCredentials` only if browsers genuinely need to send cookies/credentials. Never pair wildcard origins with credentials; add `Vary: Origin` whenever responses depend on origin. CSRF must still be addressed separately.

## 15. Testing cross-site leakage

Testing should inspect network traffic, browser storage, history, `Referer` headers, caches, and logs. Use isolated test browser profiles and synthetic data—never production tokens or real accounts.

| Scenario | Expected result |
| --- | --- |
| OAuth callback carrying code/`state` | Loads no third-party assets before processing; URL is scrubbed |
| Callback URL redirecting to external origin | Rejected by exact redirect allowlist |
| Callback page loading analytics script | No third-party scripts present on sensitive page |
| `Referer` from token-bearing page | `no-referrer` policy prevents leaking sensitive URLs |
| Links opening new tabs | Target page cannot control `opener`; `Referer` restricted per policy |
| Session cookie | `Secure`, `HttpOnly`, `SameSite`, and host-only; never sent over HTTP |
| Controlled sibling subdomain | Does not receive host-only session cookie; cannot cookie-toss `__Host-` session |
| API returning CORS to unknown origin | Browser blocks script from reading response |
| CORS with credentials | Exact allowlisted origins only; no arbitrary origin reflection |
| `Origin: null` | Rejected unless explicitly approved by policy |
| `postMessage` from unknown origin | Receiver ignores |
| `postMessage` from unexpected window | Receiver ignores |
| `postMessage` with stale transaction ID | Replay rejected |
| Token in `localStorage` | XSS test shows same-origin script can read it; architecture evaluates BFF/mitigations |
| Cached sensitive response | `Cache-Control` and CDN policies prevent unintended storage |
| Service worker retaining private responses | Logout/cache cleanup follows policy |
| Cross-site form submitting mutation | CSRF protection rejects |
| Login page embedded in iframe | `frame-ancestors`/`X-Frame-Options` blocks unless permitted |
| XS-Leak probing login state | Reveals no sensitive info through easily observable differences |
| Direct non-browser API request | Authentication/authorization still enforced; does not rely on CORS |
| Logs/analytics/tracing | Contain no raw tokens, codes, session IDs, or unneeded PII |
| Logout | Server-side session revoked and browser state properly cleaned |

### Practical scenario

An application uses OAuth/OIDC. After login, the authorization server redirects to `/callback?code=...&state=...`. The callback page loads `analytics.js` and `chat-widget.js` before the backend exchanges the code. Next, the app stores the access token in `localStorage`. The session cookie sets `Domain=.example.com` to share across `app.example.com` and `blog.example.com`. CORS reflects any `Origin` and enables credentials. The backend blindly trusts `X-User-Id` forwarded by the gateway without authenticating gateway-to-upstream traffic.

**Task:** identify the leakage paths and redesign.

**Analysis guidance:**

1. Remove third-party scripts from the callback page; exchange the code back-channel, verify `state`/`nonce`/PKCE, and redirect to a clean URL.
2. Set `no-referrer` and `no-store`; redact query strings across CDN, proxy, application logs, and analytics.
3. Consider a BFF to keep access/refresh tokens server-side; if an SPA retains access tokens, tighten TTL/scopes and harden against XSS.
4. Switch to host-only `__Host-` cookies with `Secure`, `HttpOnly`, and appropriate `SameSite`; stop sharing sessions with the blog subdomain.
5. Configure CORS with an exact origin allowlist; enable credentials only if required and pair with CSRF protection.
6. Have the gateway strip client-supplied identity headers, fully validate tokens, and pass principals over mTLS/workload identity.
7. Have the backend authenticate the gateway, distrust unverified headers, and still enforce resource/tenant authorization.
8. Add tests for `Referer`, history, storage, caching, CORS, `postMessage`, direct upstream access, and log redaction.

## 16. Self-check questions

1. **What is cross-site leakage?** Unintended disclosure or inference of data/signals from one site/origin to another outside the intended scope.
2. **Does SOP block all cross-origin requests?** No. It primarily restricts reading responses; navigations, forms, and certain resource loads can still occur.
3. **Does same-site mean same-origin?** No. Two subdomains can be same-site yet have distinct origins.
4. **Why avoid placing access tokens in URLs?** URLs appear in history, `Referer`, proxy logs, analytics, and telemetry.
5. **Does CORS replace CSRF protection?** No. CORS controls cross-origin response reading; CSRF requires protecting state-changing cookie-authenticated requests.
6. **What does HttpOnly prevent and what does it not prevent?** It blocks JavaScript from reading cookies directly, yet does not stop XSS from sending same-origin requests under the victim's session.
7. **Why are host-only cookies better than broad Domain cookies?** They restrict which host receives the cookie and reduce risk from sibling subdomains.
8. **What must postMessage verify?** Exact origin, source window, schema, transaction, and single-use state.
9. **Does a BFF eliminate XSS?** No. It removes tokens from JavaScript storage, yet XSS can still call the BFF using the active session.
10. **Why do OAuth callbacks need clean URLs?** To prevent codes/`state` from lingering in `Referer`, history, logs, and subsequent requests.

**Key takeaway:** Cross-site leakage goes beyond stolen tokens; login state and data signals can also be inferred. Keep credentials out of URLs and `Referer` headers, secure OAuth/OIDC callbacks with `state`/`nonce`/PKCE, use host-only cookies, CORS allowlists, exact-origin `postMessage`, cache policies, and browser isolation headers. Never confuse SOP/CORS/`SameSite` with authentication or CSRF defenses; harden client, gateway, and backend layers while auditing logs, analytics, and third-party scripts.
