# History and Token URLs

## 1. Why Are URLs and Browser History a Token Security Boundary?

In the **Browser security** chapter of module `SECURITY_TOKEN_SECURITY_FUNDAMENTALS`, **History and token URLs** focuses on a practical question: **What happens when an authorization code, access token, ID token, refresh token, or session-recovery credential appears in a browser-opened URL?**

For example, employee Alice logs into `employee-portal` via OAuth 2.0/OpenID Connect (OIDC). The Authorization Server (AS) may return the browser to the app via:

~~~http
HTTP/1.1 302 Found
Location: https://portal.example.test/login/oauth2/code/company?code=<authorization-code>&state=<random-state>
~~~

This is the **Authorization Code Flow**: the authorization code sits in the callback URL's **query**, redeemed **once** by the client over a back channel. While not an API access token, it remains a **sensitive, short-lived credential**. If callback URLs enter access logs, leak to analytics, get copied/pasted, or persist in browser history, the code may be exposed. **PKCE S256** makes stolen codes harder to redeem without `code_verifier`, yet **never** turns code-bearing URLs into safe public data.

An even riskier anti-pattern:

~~~text
https://portal.example.test/dashboard?access_token=<bearer-access-token>
~~~

Access tokens typically grant direct access to Resource Servers (RS). Putting one in a query URL scatters copies across browser history, reverse proxies, CDNs/WAFs, server logs, performance monitoring, `Referer` headers under certain conditions, shared links, screenshots, and browser extensions. Anyone capturing an unexpired, unrevoked bearer token can **replay** it at the RS unless sender constraints and other defenses apply.

> **Principle:** **Never place OAuth access tokens, refresh tokens, or ID tokens in URLs merely for convenient navigation.** Authorization Code Flow passes a **short-lived code** in redirect queries per specification, requiring **state, PKCE, client/redirect/issuer binding, prompt handling, URL cleanup, and leak minimization**. Cleaning URLs with JavaScript **after exposure** cannot retract copies already captured in network logs or external histories.

### Learning Objectives

After this lesson, you can:

1. Distinguish the **query**, **fragment**, **path**, and **authority** parts of a URL and know which parts reach HTTP servers.
2. Trace how tokens/codes leak via **browser history, address bars, Referer headers, redirects, proxy logs, analytics, session restore, third-party scripts, and copy/paste**.
3. Explain why **OAuth Implicit Flow** returning tokens in fragments is riskier than **Authorization Code + PKCE**, and contrast fragments with queries.
4. Design **Code + PKCE** callbacks with `state`/issuer/nonce validation and clean URL handling without exposing tokens to third-party JS.
5. Apply `history.replaceState`, `location.replace`, `Referrer-Policy`, `Cache-Control`, redirect URI allowlists, and Content Security Policy (**CSP**) purposefully while recognizing each control's limits.
6. Choose between **BFF + session cookies** and browser-based OAuth clients per threat model, never assuming `HttpOnly` eliminates XSS or CSRF.
7. Write Java/Spring Security examples and design real-browser end-to-end tests covering credential leak paths.

All `example.test` hostnames, token strings, paths, and states in this lesson are dummy examples, not production credentials or URLs.

## 2. URL Anatomy: Queries Are Not Fragments

Consider the URL:

~~~text
https://portal.example.test/callback?code=C1&state=S1#panel=summary
|---- scheme ----|------ authority ------|--- path --|--- query ---|fragment|
~~~

| Component | Example | Who Typically Sees It? | Risk When Carrying Credentials |
| --- | --- | --- | --- |
| **Scheme** | `https` | Browser, network endpoints | Carries no tokens; HTTPS required to protect transport |
| **Authority / host** | `portal.example.test` | DNS, TLS/SNI, and network layers | Never place credentials in hostnames or userinfo |
| **Path** | `/callback/token123` | Browser, HTTP request target, proxy/server logs | Tokens in paths **still leak via logs, history, and sharing** |
| **Query** | `?code=C1&state=S1` | Browser and origin request-target; multiple proxy/log layers | Leaks codes/tokens if retained long or sent to third parties |
| **Fragment** | `#access_token=AT1` | Browser and JavaScript; **omitted from HTTP request targets** | Still visible in address bar, history, JS, extensions, and client telemetry |

### 2.1. Queries Are Sent in HTTP Requests

For:

~~~text
https://portal.example.test/callback?code=C1&state=S1
~~~

the browser sends to the origin:

~~~http
GET /callback?code=C1&state=S1 HTTP/1.1
Host: portal.example.test
~~~

Consequently, **reverse proxies, WAFs, load balancers, backend access logs, APMs, and packet captures at TLS termination** all see query strings when recording request targets. HTTPS **does not** hide URLs from the application's own servers or proxies. Redacting raw queries and restricting log access address a separate requirement from TLS.

### 2.2. Fragments Are Omitted from HTTP Request Targets

For:

~~~text
https://portal.example.test/callback#access_token=AT1&token_type=Bearer
~~~

the browser sends to the origin **only**:

~~~http
GET /callback HTTP/1.1
Host: portal.example.test
~~~

The `#...` fragment **never** travels in the HTTP request-target and is omitted from standard `Referer` headers. **However**, JavaScript running on that document can read `window.location.hash`; fragments also appear in address bars, history, session restore, screenshots, extensions, and can be deliberately transmitted to servers by JavaScript or analytics. Thus, claiming "fragments don't hit the server, so storing ATs there is safe" is **false**.

### 2.3. Browser History Is More Than the History API

"History" encompasses multiple mechanisms:

- **Navigation/session history**: entries created or modified by user navigations, redirects, or `pushState`/`replaceState`.
- **Browser history database**: persistent/synced history stored by the browser per product/settings, not always matching tab entries 1:1.
- **Back/forward cache (bfcache)**: in-memory document snapshots kept for instant Back/Forward navigation, varying by browser, headers, and conditions.
- **Session restore**: browser restoring tabs/URLs after crashes or restarts.
- **Autocomplete/bookmarks/sharing**: URLs lingering in user interactions, clipboards, and saved records.
- **Service worker/Cache API**: origin-controlled scripts intercepting/caching requests by design—distinct from HTTP caches or history.

**`history.replaceState` mainly updates the current entry in session history**; it does not wipe written access logs, synced history copies, screenshots, analytics, already-leaked tokens, or previously captured bfcache snapshots.

### 2.4. Keep Credentials Out of Every Part of a URL

All these variants are problematic:

~~~text
BAD: https://api.example.test/orders?access_token=AT1
BAD: https://api.example.test/access/AT1/orders
BAD: https://AT1@api.example.test/orders
BAD: https://portal.example.test/#refresh_token=RT1
BAD: https://portal.example.test/callback#id_token=ID1
~~~

For API access tokens, the standard HTTP delivery recommended by RFC 6750 is:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token-for-orders-api>
~~~

**Headers are still secrets**: TLS, request log redaction, safe token storage, sender constraints, and audience checks remain mandatory. Placing an AT in a header proves neither an XSS-free client nor log redaction on the server.

## 3. What May OAuth/OIDC Put in Redirect URLs?

### 3.1. Comparing Response Modes and Token Types

| OAuth/OIDC Flow / Response | Data Returned via Browser | Typical Location | Key Considerations |
| --- | --- | --- | --- |
| **Authorization Code** | `code`, `state` (and `iss` when applicable) | Query of registered redirect URI, or `form_post` per response mode | Single-use code, short TTL, PKCE/redirect/client binding |
| **Implicit** (legacy) | `access_token`, `token_type`, `expires_in`, possibly OIDC `id_token` | URL fragment under `fragment` response mode | Exposes tokens in front channel to browser JS; avoid in new designs |
| **OIDC Hybrid** (legacy/specialized) | Code plus ID token/AT per `response_type` | Fragment or `form_post` per profile | Complex token/purpose/`c_hash`/`at_hash`/nonce validation |
| **`response_mode=form_post`** | Code/response parameters via form POST to RP | HTTP POST body of redirect callback | Reduces URL/history exposure; still needs TLS, CSRF/state, no-store, and log redaction |
| **Token endpoint** | AT/RT/ID token via back channel | HTTPS response body to OAuth client | Never copy returned tokens into navigation URLs |
| **`post_logout_redirect_uri`** | `state` if RP-Initiated Logout uses it | Callback URL/query post-OP logout | Never place RT/AT/ID token in logout redirect URLs |

Modern designs use **Authorization Code + PKCE**; for browser-based apps, also evaluate **where tokens live post-exchange**. Code+PKCE prevents code interception, **not** XSS stealing tokens sitting in JavaScript memory or storage.

### 3.2. Keep Access and Refresh Tokens Within Their Proper Boundaries

- **Authorization code**: issued at AS authorization endpoint, returned to client callback, redeemed at AS token endpoint, never sent to RS.
- **Access token**: presented by client to RS, typically via `Authorization: Bearer`; RS verifies issuer/audience/expiry/scope and ACLs.
- **Refresh token**: used by client at AS token endpoint for fresh ATs; governed by rotation/sender-constraint/revocation policies, **never** placed in URLs or forwarded to RS.
- **OIDC ID token**: used by RP to authenticate users by `iss`, `aud=client_id`, and `nonce` where applicable, never as an OAuth API bearer token.

Anti-pattern:

~~~javascript
// NEVER do this: appending access tokens to navigation URLs.
window.location.href =
    "/dashboard?access_token=" + accessToken;
~~~

This exposes the AT in URLs, history, and potential HTTP traffic. **Do not** try fixing it with `encodeURIComponent(accessToken)`: encoding fixes URL syntax, **not security confidentiality**.

### 3.3. URL-Based One-Time Password Reset Tokens Differ from OAuth ATs

Password-reset or email-verification links **intentionally** carry a short-lived **one-time action token** in a URL. That is a distinct use case:

~~~text
https://account.example.test/reset?code=<one-time-recovery-token>
~~~

It still demands **high entropy, short TTL, single-use, purpose/recipient binding, no-store/strict referrer policy, zero third-party scripts, and log redaction**, redirecting to a clean URL once confirmed. **Never cite reset links to justify putting OAuth bearer ATs/RTs in query strings.**

## 4. Authorization Code + PKCE: A Safer URL Lifecycle

### 4.1. Standard Flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Alice / Browser
    participant C as employee-portal / Client
    participant AS as Authorization Server / OP
    participant RS as orders-api / RS
    C->>C: Create state, PKCE verifier and challenge (+ OIDC nonce)
    C-->>U: Redirect to trusted /authorize
    U->>AS: code_challenge=S256, state, client_id, redirect_uri
    AS->>AS: Authenticate, apply policy/consent
    AS-->>U: Redirect to registered callback?code=C1&state=S1
    U->>C: GET callback with one-time code C1
    C->>C: Check state/issuer, retrieve original verifier
    C->>AS: POST /token with code C1 and original verifier
    AS->>AS: Validate client, redirect, PKCE and single-use code
    AS-->>C: AT (+ ID token/RT as permitted)
    C-->>U: Redirect to clean /home URL
    C->>RS: API request using AT (not code, not URL query)
    RS->>RS: Validate AT issuer/audience/expiry/scope and ACL
~~~

Authorization codes normally travel in browser callback queries. The key improvement over Implicit Flow is that **ATs never enter navigation URLs**. With server-side OAuth clients/BFFs, token exchange and storage occur backend-side while the browser holds only a session cookie.

### 4.2. Mandatory Conditions Around the Callback

1. **Trusted AS**: client learns issuer and authorization/token endpoints from verified registration/discovery, never attacker URLs.
2. **Registered redirect URI**: AS enforces exact matching per profile; no wildcards/open redirects sending codes to foreign hosts.
3. **`state`**: client binds callbacks to browser transactions to prevent login CSRF/mix-up.
4. **PKCE `S256`**: AS stores `code_challenge` and requires the original `code_verifier` at the token endpoint.
5. **Client binding**: codes bind to the right client; confidential client auth enforced when registered.
6. **Single-use code**: AS rejects redeemed, expired, or wrong-client/redirect/PKCE codes.
7. **OIDC ID token validation**: RP verifies signature, `iss`, `aud`, `exp`, `nonce`, and `azp` as applicable.
8. **Clean navigation**: post-callback, navigate to a route free of `code`/`state` and never log raw callback URLs.

### 4.3. Codes in Queries Do Not Excuse Skipping Leak Controls

PKCE reduces risk only while attackers **lack the original verifier**. If an attacker reads browser JS memory, session transaction stores, HTTP client logs, or full token endpoint requests, they can steal both code **and** verifier. Therefore:

- Restrict scripts and external resources on callbacks.
- Never send `code`/`state`/`code_verifier` to telemetry.
- Never turn callbacks into open redirects.
- Enforce HTTPS and TLS validation across AS, RP, and APIs.
- Avoid rendering pages loaded with third-party analytics before handling callbacks.
- Never retry `POST /token` indefinitely with an old code after a lost response; codes are **one-time** credentials.

### 4.4. Clean URL Post-Callback

A server-side RP can respond:

~~~http
HTTP/1.1 303 See Other
Location: /home
Cache-Control: no-store
Referrer-Policy: no-referrer
~~~

The client receives the callback, verifies state, exchanges the code/establishes the session, and redirects to `/home`. **Redirecting does not erase logs already written**; session history entries or browser records may also persist depending on navigation mechanics. Keep **log redaction, referrer controls, and zero third-party resources on callbacks**.

### 4.5. Bug: Calling `replaceState` Too Early

If a browser app strips `code` from the URL before **reading and correlating** it with saved `state`/PKCE transactions, a page reload breaks exchange completion. Conversely, when Spring's server-side `oauth2Login` handles callbacks, frontend JavaScript **must not** strip query params ahead of server handling. Define callback ownership explicitly:

~~~text
BFF/Server OAuth client: server owns callback and token exchange.
SPA OAuth client: client JS owns callback, needs safe early URL cleanup.
~~~

Both strategies share the goal of **keeping codes/tokens out of app addresses once callbacks finish**, differing in ordering and where transactions reside.

## 5. Legacy Implicit Flow and Fragments: "Never Hits Server" Does Not Mean Safe

### 5.1. Why Did Implicit Flow Use Fragments?

The legacy OAuth 2.0 Implicit Grant returned access tokens straight to the browser:

~~~text
https://portal.example.test/callback#access_token=AT1&token_type=Bearer&expires_in=300&state=S1
~~~

The browser requests `/callback` **without sending the fragment** over HTTP. Page JavaScript reads `location.hash` to extract the AT for API calls. This skips token-endpoint exchange yet **pushes bearer ATs onto the browser front channel**, exposing them to JavaScript and browser components.

### 5.2. Leak Channels Even When Fragments Stay Off HTTP Requests

| Leak Channel | Can Fragments Be Affected? | Explanation |
| --- | --- | --- |
| Same-origin/in-page JavaScript | **Yes** | `window.location.hash`/`document.URL` can be read and exfiltrated |
| Embedded third-party scripts | **Yes** | Scripts in the document share DOM/URL access with first-party code |
| Browser address bar / history / session restore | **Possibly** | Fragment-bearing URLs may remain saved or displayed |
| Copy link, screenshots, screen sharing | **Yes** | Users can inadvertently disclose the entire URL |
| Privileged browser extensions | **Possibly** | Extensions may observe URLs/documents per permissions/browser |
| HTTP request-target to origin | **No** | Fragments are omitted from the request line |
| Standard `Referer` header | **Excludes fragments** | User agents strip fragments when constructing Referer |
| Analytics/telemetry JS | **Yes** | JS can read the full URL and transmit it in a separate request |
| CSP / referrer policy | **Reduces certain paths**, cannot block authorized JS | CSP is defense-in-depth, not isolation for already-permitted third-party scripts |

### 5.3. Fragments Omit HTTP, Yet Redirects Still Need Testing

A browser navigation may traverse multiple `Location` redirects and document URLs; whether old fragments persist across redirects depends on URL/HTTP semantics and browser rules. **Never** assume "redirects always clear fragments"; test your exact browser/redirect chain. Better yet, **never emit bearer ATs in fragments** when Authorization Code + PKCE is available.

### 5.4. Why Avoid Implicit Flow in New Systems?

Modern OAuth security guidance favors **Authorization Code + PKCE**, even for browser-based public clients:

- ATs arrive from the token endpoint rather than front-channel authorization responses.
- PKCE binds codes to verifiers; codes are single-use.
- The AS gains robust enforcement points for client/redirect/grant policies at the token endpoint.
- Easier adoption of refresh-token rotation and sender-constrained strategies.
- Shrinks AT leakage via history/URLs, though **still does not eliminate XSS** or SPA token theft.

Never "upgrade" Implicit by renaming `access_token` to `t` in the fragment. Renaming keys does nothing to fix credential exposure.

### 5.5. OIDC Hybrid / `form_post`

OIDC Hybrid Flow can put ID tokens or ATs into authorization responses per registered `response_type`/`response_mode`. `response_mode=form_post` sends parameters via HTTP POST body rather than query/fragment; this **cuts URL/history exposure** without freeing request bodies from APM/log capture or skipping `state`/`nonce`/token checks.

When handling form posts, callbacks still need HTTPS, content-type/body-size guards, transaction binding, and zero logging of raw form fields. Never switch response modes without verifying AS/RP compatibility and security profiles.

## 6. Browser History, Back/Forward, bfcache, and Session Restore

### 6.1. "URL Copies" Exist Outside the App's Control

Suppose a browser visited:

~~~text
https://portal.example.test/callback?code=C1&state=S1
~~~

The app may redeem the code, redirect to `/home`, and stop showing the old URL. Still, traces persist elsewhere:

- Reverse proxies may have logged `GET /callback?code=C1&state=S1`.
- Browsers retain navigation/history or session restore state varying by version/settings.
- Extensions or analytics observed the full URL before navigation finished.
- Browsers may capture UI thumbnails, or users copied the URL pre-cleanup.
- Crash reports or web performance telemetry captured request URLs.
- Users press Back, open bookmarks, or synced history re-triggers requests with a **consumed code**.

Never treat **history cleanup** as a substitute for **single-use codes, PKCE, and short expiry** at the AS. Any callback carrying a reused code must be rejected by the token endpoint; never mint fresh ATs/RTs simply because Back navigation fired.

### 6.2. `history.pushState` vs. `history.replaceState`

| API | Effect on Session History | When Handling Sensitive URLs |
| --- | --- | --- |
| `history.pushState(state, "", url)` | **Appends** a new history entry | Unsuitable for "clearing" tokens on old entries; Back returns to the credential-bearing entry |
| `history.replaceState(state, "", url)` | **Replaces** current entry URL/state without adding one | Useful for cleaning SPA callback URLs after capturing needed params |
| `location.assign(url)` | Navigates and usually adds a new history entry | Back may revisit the old callback URL depending on flow |
| `location.replace(url)` | Navigates replacing the current entry rather than adding one | Suitable for moving off callbacks to a clean browser route |
| Server `302`/`303` redirect | Browser performs server-directed navigation | Shortens visible callback time, yet does not wipe proxy logs or all history traces |

**Using `pushState` to "hide" an AT URL is not cleanup**: it leaves the sensitive URL on the prior entry accessible via Back. `replaceState` helps, yet affects **only the current entry**, obeys same-origin limits, and cannot erase every copy.

### 6.3. Back-Button After Logout

Suppose Alice opens `/payroll` showing sensitive records, clicks Logout, then clicks Back. The browser may briefly show a **cached snapshot/DOM** even after server session invalidation. Ensure:

1. **Server sessions / authorized client token stores** are invalidated per logout policy; new requests fail authorization.
2. Sensitive responses carry proper caching headers (e.g., `Cache-Control: no-store`) and stay out of shared proxy caches.
3. In SPAs, `pageshow`/visibility events and session revalidation **improve UI/privacy** on return; never rely on client events as an authorization boundary.
4. Never promise browsers will **never** display stale snapshots on Back; bfcache and browser versions vary.

### 6.4. bfcache Differs from HTTP Cache

**Back/forward cache (bfcache)** keeps full in-memory document state for fast restoration; **HTTP cache** stores HTTP responses per caching rules. `Cache-Control: no-store` blocks sensitive responses from HTTP caches, yet its impact on bfcache has **browser/version/policy-specific details**, and modern behavior evolves.

Never write a security requirement claiming:

~~~text
Cache-Control: no-store → Back cannot ever show old DOM.
~~~

Instead, combine:

- Keeping credentials out of document URLs.
- Server/API authorization on **every new request**.
- `no-store` for sensitive/session responses where suitable.
- UI reset/reauth on restore/`pageshow` per app policy.
- E2E testing across target browsers, including post-logout.

### 6.5. `pageshow` and `event.persisted`

**Defense-in-depth UI example**, not authentication enforcement:

~~~javascript
window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    // This document was restored from a back-forward cache
    // in a browser that reports the event as persisted.
    // Re-check server-side session before displaying sensitive data.
    window.location.replace("/session-status");
  }
});
~~~

This snippet is illustrative: `/session-status` must perform real server authentication without returning sensitive data before revalidation, and apps must handle restore paths that do not trigger `persisted` as expected. With bfcache snapshots, JS may run **a brief moment after the browser paints cached content**; for strict privacy requirements, clear secrets from the DOM or mask content on `pagehide` per threat model. Never rely on JS to "revoke an exposed AT."

### 6.6. Browser Sync, Bookmarks, and Shared Devices

Users may:

- Bookmark or copy callback URLs still containing `code`.
- Paste links into emails, chats, or tickets pre-cleanup.
- Sync browser history across devices per browser settings.
- Use public computers, shared profiles, or devices with malicious extensions.

These external URL copies sit outside a web app's deletion reach. Treat any token ever placed in a URL as **potentially exposed** and pair with short TTL, single-use, sender binding, and revocation. Never promise "we called `replaceState` so every device forgot the token."

## 7. Referer / Referrer-Policy: Query Leaks vs. Fragment Leaks

### 7.1. When Does a Callback Page Send Its Prior URL?

When a document at:

~~~text
https://portal.example.test/callback?code=C1&state=S1
~~~

loads scripts, images, or links, the browser may populate `Referer` on subsequent requests **per referrer policy, destination, and browser rules**. The HTTP header is historically spelled **`Referer`** (missing an `r`), while the controlling response header is **`Referrer-Policy`**.

Dangerous example when policy permits full same-origin referrers:

~~~http
GET /assets/app.js HTTP/1.1
Host: portal.example.test
Referer: https://portal.example.test/callback?code=C1&state=S1
~~~

If an asset server/CDN logs `Referer` or analytics JS reads `document.location.href` and transmits it, the authorization code leaks.

### 7.2. Cross-Origin Does Not Always Receive Full Queries

Many modern browsers default to `strict-origin-when-cross-origin`:

- **Same-origin requests**: can receive the full URL (minus fragment) as Referer.
- **Cross-origin HTTPS → HTTPS**: typically receives only the **origin**, no path/query.
- **HTTPS → HTTP downgrade**: omits Referer under this policy.

Therefore, **never claim every cross-origin request always leaks full query strings**. Equally, **never rely on browser defaults alone**: apps might configure `unsafe-url`, older browsers behave differently, or analytics JavaScript can send full URLs **inside request bodies**, bypassing Referer completely.

### 7.3. Common Policies

| `Referrer-Policy` | General Behavior | For OAuth Callbacks |
| --- | --- | --- |
| `no-referrer` | Sends no Referer | Strictest choice for callbacks holding code/state |
| `same-origin` | Sends Referer only to same origin; typically full URL | Can still leak queries into same-origin logs |
| `origin` | Sends only scheme/host/port, omitting path/query | Cuts URL leaks while still revealing origin |
| `strict-origin-when-cross-origin` | Full URL same-origin; origin cross-origin when secure; none on downgrade | Common default; insufficient alone against same-origin query leaks |
| `unsafe-url` | May send full URL broadly, excluding fragments | **Unsuitable** for pages carrying OAuth codes |

**Recommendation:** OAuth callback pages should return `Referrer-Policy: no-referrer` and avoid loading unneeded assets before processing the callback. App-wide policies depend on privacy/UX and threat models; callbacks typically demand stricter rules.

### 7.4. `Referer` Excludes Fragments

Given:

~~~text
https://portal.example.test/callback#access_token=AT1
~~~

the browser omits `#access_token=AT1` from standard `Referer` headers. **However**, JS can still exfiltrate the fragment:

~~~javascript
// Anti-pattern: leaking full URL, including a fragment token.
sendAnalyticsEvent({
  page_url: window.location.href
});
~~~

Thus **Referrer-Policy never stops running scripts from reading `location.href`**. Third-party analytics SDKs can transmit full page URLs including fragments via explicit requests.

### 7.5. `rel=noreferrer` and CSP Complement Without Replacing Controls

Outbound links:

~~~html
<a href="https://docs.example.test/help"
   rel="noreferrer noopener">Help</a>
~~~

`noreferrer` suppresses referrers on that navigation; `noopener` stops the new tab from controlling `window.opener`. Still, an OAuth callback page ideally **renders no external links or third-party scripts prior to handling the code**. CSP curbs script injection/exfiltration without replacing OAuth state/PKCE or making untrusted running scripts safe.

## 8. Redirect Chains, Open Redirects, and URL Parser Differences

### 8.1. Codes/Tokens Can Leak Through an Unsafe Registered Redirect URI

Suppose the AS permits only:

~~~text
https://portal.example.test/oauth/callback
~~~

Yet the RP implements:

~~~text
/oauth/callback?next=https://attacker.example.test/collect
~~~

If the callback redirects to `next` while accidentally **preserving `code`/`state`** on the new URL, attackers capture authorization codes. This is especially severe when RPs allow wildcard redirect prefixes or host open redirects right on the registered redirect URI.

### 8.2. Anti-Pattern: Redirecting with Raw Query Preserved

~~~java
// VULNERABLE: do not use with callback credential-bearing URLs.
String next = request.getParameter("next");
response.sendRedirect(next + "?" + request.getQueryString());
~~~

Attackers control `next` and receive queries carrying `code`/`state`. Even without forwarding queries, open redirects facilitate phishing and break issuer/transaction context. Never trust browser-supplied `returnTo`/`next` to redirect credentials.

### 8.3. Properly Validating Redirect URIs

Authorization Servers should:

- Register **exact** redirect URIs per client/response type, following standardized exceptions if applicable (e.g., native loopback ports).
- Enforce HTTPS for web apps; native apps follow RFC 8252 app-link/private-use/loopback profiles.
- Disallow wildcard hosts/paths or arbitrary substring matching.
- Block redirects to attacker URLs, `javascript:` schemes, userinfo credentials, URL parser ambiguities, and double-encoding bypasses.
- Bind codes to the exact `client_id`, `redirect_uri`, PKCE, and issuer used in the authorization request.

A registered redirect URI **offers no safety** if the receiving endpoint acts as an open redirect or loads third-party scripts before consuming the code.

### 8.4. HTTP Client Redirects When Carrying ATs

Not just browser callbacks—suppose an API client/BFF sends:

~~~http
Authorization: Bearer <access-token>
~~~

to Service A, which replies `302 Location: https://attacker.example.test`. If the HTTP client **automatically forwards `Authorization` headers across hosts**, the AT leaks. Configure HTTP clients with strict redirect policies, never forwarding credentials across cross-origin redirects, restrict outbound hosts, and enforce TLS/hostname checks.

### 8.5. `location.replace` Does Not Fix Open Redirects

Frontend code:

~~~javascript
window.location.replace(userProvidedNextUrl);
~~~

still navigates browsers to attacker origins. `replace` alters only the history entry—**it validates nothing**. Select destinations from an allowlist or safe same-origin relative paths rather than assuming "no Back entry means safe."

### 8.6. Fragments and Redirect Resolution

Per URL/HTTP redirect specifications, when a `Location` redirect lacks a fragment, the prior fragment may persist on the resolved destination URL in certain standard scenarios; test real browser/SDK behavior. For legacy fragment tokens, navigating to a new URL **does not automatically drop the fragment**. Prefer never putting ATs in fragments and cleaning URLs before further navigations.

### 8.7. `state` and OIDC Issuer Binding Prevent Code Injection

Even with a properly registered redirect URI, an attacker may inject a code/response from another authorization transaction into the callback. The RP must verify:

~~~text
state → original browser authorization transaction
transaction → expected AS issuer, client registration and redirect
transaction → original PKCE verifier and OIDC nonce (if used)
AS → authorization code single-use/client/redirect/PKCE checks
OIDC → verified ID token issuer/audience/nonce/time claims
~~~

Never simply strip the query and create a session from an unverified `code`/`sub`. URL cleanup is a **privacy mitigation**, not authentication validation.

## 9. URL Leakage Across Logs, Analytics, and Observability

### 9.1. A Callback Traverses Many Logging Layers

~~~mermaid
flowchart LR
    B["Browser address bar"] --> CDN["CDN / WAF"]
    CDN --> LB["Load balancer / reverse proxy"]
    LB --> APP["Web app / callback"]
    APP --> APM["APM / tracing / error collector"]
    APP --> ANA["Analytics / frontend SDK"]
    CDN --> LOG["Access logs"]
    LB --> LOG
    APP --> LOG
    B --> HIST["History, copy/share, extensions"]
~~~

Not every layer logs tokens **by default**; leaks occur **when log/capture configs record raw URLs or JavaScript transmits URLs**. Trace actual data paths instead of assuming "HTTPS hides everything from everyone."

### 9.2. Query Tokens and Proxy Access Logs

An Nginx log format can record:

~~~text
GET /callback?code=C1&state=S1 HTTP/1.1
~~~

and a Java/Spring app might log:

~~~java
// Anti-pattern: logs OAuth credentials.
log.info("Request URI: {}?{}",
        request.getRequestURI(),
        request.getQueryString());
~~~

**Never** use raw query strings as correlation IDs. Instead:

- Configure logs to record only safe paths or sanitized queries.
- Redact keys `code`, `state`, `access_token`, `id_token`, `refresh_token`, `code_verifier`, and `client_secret`.
- Enforce redaction across CDNs, WAFs, ingress, reverse proxies, apps, APMs, browser analytics, and debug HTTP clients.
- Never log token response bodies or `Authorization` headers.
- Restrict retention/access on logs that may already hold credentials; treat exposures as security incidents.

### 9.3. Analytics SDKs Can Bypass Referrer-Policy

Dangerous example:

~~~javascript
analytics.track("page_view", {
  url: document.URL
});
~~~

`document.URL` can include both queries and fragments. `Referrer-Policy: no-referrer` governs only HTTP **`Referer`**, never stopping scripts from sending `document.URL` in a separate POST. Many SDKs offer **URL scrubbing** or query/fragment stripping, yet you must **inspect actual network payloads**.

### 9.4. Error Reporting and Crash Dumps

When token callback handling fails:

~~~text
Error: invalid_grant at
https://portal.example.test/callback?code=C1&state=S1
~~~

if an exception reporter attaches the URL automatically, C1 reaches third-party support tooling. Instead:

- Replace URLs with route templates like `/callback` or scrubbed origin/path.
- Use dedicated correlation IDs for OAuth transactions.
- Record only neutral reason codes like `STATE_MISMATCH`, `PKCE_ERROR`, or `INVALID_GRANT` (never raw secrets).
- Restrict retention/permissions and audit error-SDK integrations.

### 9.5. Token Endpoint Logs Are Sensitive Too

Moving from Implicit to Code+PKCE falls short if the token endpoint logs:

~~~text
grant_type=authorization_code&code=C1&code_verifier=V1
~~~

or HTTP responses carrying AT/RT. Back-channel traffic uses TLS, yet **AS, proxies, and apps** still require redaction. Exposing the PKCE verifier alongside the code defeats interception protection. For confidential clients, client secrets/private-key JWTs must also stay out of logs.

### 9.6. A Helpful Audit Pattern

~~~json
{
  "event": "oauth_callback_received",
  "decision": "VALID_STATE",
  "client_registration": "employee-portal",
  "issuer_ref": "company-op",
  "callback_route": "/login/oauth2/code/company",
  "correlation_id": "opaque-event-id",
  "query_redacted": true
}
~~~

This is an illustrative schema, **not** an OAuth standard. Never log raw code/state/verifier or token values. To correlate events within one transaction, use a protected random reference or short-retention HMAC fingerprint without leaking credentials.

## 10. Browser Scripts, Extensions, Service Workers, and Clipboard

### 10.1. XSS Can Read URLs and Tokens in JavaScript

If an access token sits in `window.location.hash` or JavaScript storage, same-origin XSS/malicious scripts can read it. `Content-Security-Policy`, output encoding, Trusted Types where applicable, dependency hardening, and avoiding third-party scripts lower risk, yet **never replace** server-side authorization and token binding. Never assume "fragments hidden from the backend are hidden from JavaScript."

### 10.2. Third-Party Scripts Can Read the Document URL

When an app embeds:

~~~html
<script src="https://analytics.example.test/sdk.js"></script>
~~~

that script executes **inside the application's origin/document** and can read `window.location.href`—loading from an external host does not sandbox it. On OAuth callbacks, **avoid loading unnecessary scripts prior to URL cleanup**; apply CSP and privacy reviews to govern script sources.

### 10.3. Browser Extensions and Compromised Devices

Extensions granted broad permissions can observe URLs or page contents. Web apps cannot stop malicious extensions authorized by the user or endpoint malware. Minimize **token exposure windows**, enforce narrow scopes/audiences/TTLs, keep RTs out of URLs, consider BFF/sender constraints, and support rapid revocation on suspected theft.

### 10.4. Service Workers and Browser Storage

Same-origin service workers intercept fetches and participate in caching within their registered scope. Caching OAuth callbacks, token endpoint responses, or credential-bearing HTML retains data excessively. Ensure:

- Never unintentionally cache callback, auth, or token responses.
- Isolate Cache API keys/entries per user/session and avoid storing bearer credentials.
- Clear caches cleanly on logout, recognizing cache clearing **does not revoke tokens at the AS**.
- Audit service worker scripts carefully since a compromised worker persists across the origin.

### 10.5. Clipboard, Share UI, and Screenshots

A "Copy page link" button calling:

~~~javascript
navigator.clipboard.writeText(window.location.href);
~~~

can copy `?code=C1` or `#access_token=AT1`. Substitute a **canonical clean URL** built from trusted routes without credentials. Before callback processing finishes, omit **share buttons** and skip loading full app shells/analytics.

### 10.6. `window.name` and `postMessage`

Never pass bearer tokens across windows/origins via `window.name` or `postMessage("*", token)`. Those mechanisms carry distinct origin/navigation boundaries and leak if code skips validating sender/target origins:

~~~javascript
// Anti-pattern: sends token to any origin receiving message.
otherWindow.postMessage({ accessToken }, "*");
~~~

If a popup OAuth integration uses messaging, specify an **exact target origin**, validate `event.origin`/`event.source`/transaction state, and transmit **minimal non-bearer data** whenever possible. Prefer Code+PKCE and backend-mediated sessions over passing ATs through ad-hoc cross-window messages.

## 11. History API and Proper JavaScript Callback Cleanup

### 11.1. What Should an SPA Callback Do?

For a browser-based OAuth client using Authorization Code Flow:

~~~text
1. Browser lands on registered /oauth/callback?code=C1&state=S1.
2. Callback code runs before analytics/third-party scripts.
3. Capture code/state in memory and check source/transaction context.
4. Clean URL using history.replaceState (no new history entry).
5. Validate state, issuer/PKCE transaction and perform code exchange.
6. Validate returned token(s) according to OAuth/OIDC profile.
7. Navigate to clean application route.
~~~

**Steps 3–5** require careful ordering. Reading minimal parameters and **cleaning the URL very early**—before network token exchange—shrinks exposure to other JS, provided the **transaction context stays in protected storage**; if the page reloads mid-flight, users may need to restart login. Never leave codes in URLs until every API request finishes just for debugging convenience.

### 11.2. Minimal JavaScript Example for Cleaning URLs

~~~javascript
// Browser SPA callback: demonstration of URL hygiene only.
// Run before initializing analytics, third-party scripts or app shell.
function captureAndCleanOAuthCallback() {
  const current = new URL(window.location.href);
  if (current.origin !== window.location.origin ||
      current.pathname !== "/oauth/callback") {
    throw new Error("Unexpected callback location");
  }

  const code = current.searchParams.get("code");
  const state = current.searchParams.get("state");
  const authorizationError = current.searchParams.get("error");

  // Replace current session-history entry with a stable clean URL.
  // This does NOT remove any server/proxy logs that already exist.
  window.history.replaceState(
    null,
    document.title,
    "/oauth/callback"
  );

  return { code, state, authorizationError };
}

const callback = captureAndCleanOAuthCallback();
// Next: verify original state/issuer transaction and obtain original
// PKCE verifier, then exchange the code at the registered AS endpoint.
// Do NOT log callback.code, callback.state or the verifier.
~~~

What this example gets right:

- Reads code/state into memory before clearing the query.
- Uses a **stable, same-origin URL** instead of appending tokens to a new URL.
- Adds no extra credential-bearing history entry via `pushState`.
- Never renders, logs, or tracks credential values in analytics.

What this snippet **omits** is **OAuth authentication**: `state` is not yet matched against a transaction, issuer/redirect/PKCE remain unchecked, the token endpoint is not called, and OIDC ID tokens/errors are unhandled. **Never copy this snippet alone and assume login is secure.**

### 11.3. SPA Transaction Storage Must Match the Threat Model

SPAs typically store the original PKCE verifier and OAuth `state` between `/authorize` initiation and the callback. Options:

| Storage Location | Benefits | Limitations |
| --- | --- | --- |
| **In-memory JavaScript state** | Minimizes persistent storage | Full-page redirects lose memory; requires compatible architecture |
| **`sessionStorage`** | Per-tab/origin; convenient across OAuth redirects | Readable by same-origin JS/XSS; some restore/tab semantics are subtle |
| **`localStorage`** | Accessible across tabs | Persistent and readable by same-origin JS/XSS; poor fit for long-lived bearer/RTs |
| **HttpOnly Secure cookie + BFF** | JS cannot directly read server tokens | CSRF/session riding/XSS actions still possible; needs backend and session protections |
| **Dedicated encrypted server session/transaction store** | Limits browser credential exposure | Needs CSRF defense, integrity/availability, session binding, and cleanup |

`sessionStorage` never hides codes/verifiers from XSS; `HttpOnly` never stops XSS from sending authenticated requests from the browser. Choose based on browser constraints, public/confidential client profile, and token storage policy.

### 11.4. Validate State Before Exchanging Codes

After capture:

~~~text
if authorizationError:
    verify transaction state and handle OAuth error safely
else:
    require code and state are present in expected response mode
    find transaction keyed by protected random state
    require transaction is not expired/consumed
    require issuer/client/redirect match registered values
    obtain original code_verifier (do not generate a new one)
    atomically consume transaction where needed
    POST code + verifier to trusted AS token endpoint over HTTPS
    verify token response and OIDC ID token as required
    create authenticated application state
~~~

On `state` mismatch, never call the token endpoint "to see whose code it is." On `error=access_denied`, avoid logging full URLs or state; show an appropriate generic message. Error parameters can also contain private or attacker-controlled text and should be scrubbed from URLs.

### 11.5. Never Use `location.hash` for New Token Flows

Anti-pattern:

~~~javascript
const token = new URLSearchParams(
  window.location.hash.substring(1)
).get("access_token");

localStorage.setItem("token", token);
window.history.replaceState(null, "", "/");
~~~

This **processes a legacy implicit token**: the AT already appeared in the browser URL, was read by JS, and entered persistent storage. `replaceState` narrows exposure of the current history entry yet **does not undo the URL exposure** or stop XSS reading the AT from `localStorage`. Migrate to Code+PKCE and consider a BFF per product/risk—never treat this snippet as recommended.

### 11.6. When `replaceState` Is Disallowed or Fails

The History API enforces **same-origin restrictions**, browser state/privacy rules, and can throw on invalid URLs. Never catch errors and fall back to:

~~~javascript
// Anti-pattern: never append credentials to a new route as fallback.
window.location.href = "/home?token=" + token;
~~~

If cleanup fails, avoid rendering third-party resources/analytics and transition to a clean route safely, e.g., `location.replace("/home")` when transaction handling permits. **Never** use attacker-controlled destination URLs.

### 11.7. Never Put ID Tokens or ATs in React Router / Vue Router Query State

Example:

~~~javascript
// Anti-pattern: token can leak through route/router/history handling.
router.push({
  path: "/dashboard",
  query: { access_token: accessToken }
});
~~~

Even if UI components ignore the query, browser URLs and history still capture the token. Keep tokens in their proper security contexts—never in route state, link props, DOM datasets, window globals, or query strings. Under a BFF, client routing needs only the session cookie.

## 12. BFF and Session Cookies: Keeping OAuth Tokens Out of the Browser

### 12.1. Direct Browser-Based Client vs. Backend-for-Frontend

**SPA public client holding tokens directly:**

~~~text
Browser SPA
  → /authorize with Code+PKCE
  ← authorization code in callback
  → AS /token with verifier
  ← access token (possibly refresh token)
  → API using Authorization: Bearer AT
~~~

Browser JavaScript handles the AT and possibly RT; XSS/malicious scripts can read or abuse tokens depending on storage. CORS/token endpoint access and public-client PKCE policies must be supported by the AS.

**BFF / confidential web client:**

~~~text
Browser ── session cookie ──> BFF
                 BFF ── OAuth Code+PKCE ──> AS
                 BFF <── AT/RT ──────────── AS
                 BFF ── Authorization: Bearer AT ──> API
Browser <── app data/session-authenticated responses ── BFF
~~~

AT/RT reside in the BFF's protected server-side token/authorized-client store, staying out of `location.href`, JS storage, and HTML. This **reduces raw AT/RT exfiltration surface**, without eliminating XSS, CSRF, session theft, or confused-deputy risks.

### 12.2. Cookies Are App Credentials, Not OAuth ATs

In a BFF:

~~~http
Set-Cookie: __Host-portal-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Using the `__Host-` prefix when requirements hold (**Secure**, `Path=/`, no `Domain`; verify browser support/semantics). The BFF maps the session ID to the authenticated user and server-side authorized-client token store.

| Attribute | What It Protects | What It Does Not Protect |
| --- | --- | --- |
| `Secure` | Sends cookie only over HTTPS in compliant contexts | XSS using the session to send same-origin requests |
| `HttpOnly` | Blocks standard JavaScript from reading the cookie value directly | XSS issuing authenticated requests or reading same-origin API data |
| `SameSite=Lax/Strict` | Restricts certain cross-site cookie sends / CSRF | All CSRF vectors, same-site subdomain threats, or XSS |
| `Path=/` and no `Domain` with `__Host-` | Curbs cookie scope / subdomain overwriting | Server-logic session fixation or backend bugs |
| Server-side session invalidation | Prevents reusing old session IDs post-logout | Independently stolen OAuth AT/RT remaining active at AS/RS |

### 12.3. BFFs Are Not Exempt from CSRF

Because cookies auto-send, attackers can trick browsers into sending cross-site requests when defenses lack. Enforce:

- **CSRF tokens** or Origin/Referer checks matching endpoints and architecture.
- Browser-tested `SameSite` cookie policies across cross-site flows.
- Strict CORS, never combining wildcard origins with credentials.
- POST/PUT/PATCH/DELETE only for state-changing actions; avoid mutating GETs.
- XSS prevention and CSP, since same-origin XSS can act as the user.

**`HttpOnly` makes tokens harder to steal directly, without stopping attackers from firing authenticated requests in the victim's browser.**

### 12.4. BFFs Must Still Handle Query-String Codes on Callbacks

Even with AT/RT server-side, authorization codes still pass through:

~~~text
GET /login/oauth2/code/company?code=C1&state=S1
~~~

Therefore:

- Ingress and backend access logs must still scrub `code`/`state`.
- Callbacks must not render third-party resources or analytics.
- Spring/security layers must verify state/PKCE/issuer, then redirect to clean routes.
- Serve callbacks with `Referrer-Policy: no-referrer` or strict equivalent.
- Never embed access tokens or ID tokens in post-login redirects or frontend bootstrap JSON.

### 12.5. BFF Token Caches and Multi-User Isolation

Never cache ATs in singletons:

~~~java
// Anti-pattern: wrong user's AT may be reused by another browser.
private static String latestAccessToken;
~~~

Token stores must partition by **client registration, issuer, principal/user/service, tenant, resource/audience, scopes, and grant/session** as appropriate. Every BFF-to-API call still needs object-level authorization. Clean URLs **never** fix a shared token cache mixing Alice and Bob.

### 12.6. Logout and Browser History

On BFF logout, destroy the **server session** and clear protected token stores; revoke RT/grants per AS policy. Browser Back may display stale snapshots, so protected APIs must reject old sessions; pair with `no-store` and UX restore revalidation. **Deleting cookies never revokes already-issued, unexpired JWT ATs**, especially if attackers already extracted ATs from logs earlier.

## 13. Spring Security: OAuth2 Login, Cache/Referrer Headers, and Session Cookies

### 13.1. OAuth2/OIDC Confidential Client Registration

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company-op:
            issuer-uri: https://auth.example.test
        registration:
          employee-portal:
            provider: company-op
            client-id: employee-portal
            client-secret: INJECT_FROM_SECRET_MANAGER
            client-authentication-method: client_secret_basic
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
              - orders.read

server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
~~~

**`INJECT_FROM_SECRET_MANAGER` is a placeholder**—never commit real secrets to repositories. This shows a backend confidential OAuth client; SPA/native public clients hold no static secret and require Code+PKCE per public-client profile. `same-site: lax` is illustrative and must align with callback mode, cookie domain, CSRF, and browser constraints.

### 13.2. Sample SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter;

@Configuration
class BrowserSecurityConfiguration {

    @Bean
    SecurityFilterChain browserSecurity(HttpSecurity http)
            throws Exception {

        http.authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated());

        http.oauth2Login(Customizer.withDefaults());

        // Keep CSRF protection for cookie-based browser sessions.
        http.csrf(Customizer.withDefaults());

        http.headers(headers -> headers
                .referrerPolicy(policy -> policy.policy(
                        ReferrerPolicyHeaderWriter
                                .ReferrerPolicy.NO_REFERRER))
                .cacheControl(Customizer.withDefaults()));

        http.logout(logout -> logout
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID"));

        return http.build();
    }
}
~~~

**Snippet limitations:**

- Illustrative Java/Spring Security servlet config; verify APIs and chained DSL for your exact version.
- `oauth2Login` runs callback handling, state correlation, and token exchange inside the framework; **do not** add a competing MVC controller at `/login/oauth2/code/{registrationId}` trying to exchange codes again.
- `Referrer-Policy: no-referrer` applies broadly across chain responses; production apps may scope headers per route. Inspect HTTP headers on **302/303 callbacks, error pages, and HTML**.
- Spring `cacheControl` defaults vary by version; verify **`Cache-Control: no-store`** on sensitive responses rather than forcing static assets to `no-store`.
- `deleteCookies("JSESSIONID")` does not replace server-side session invalidation or deleting differently named/scoped cookies. Verify actual `Set-Cookie` flags (`HttpOnly`/`Secure`/`SameSite`).
- Keeping CSRF provides defense-in-depth for cookie sessions, requiring matching request/cookie/origin policies and verification across state-changing routes.

### 13.3. Let Spring Filters Handle Callbacks Instead of Manual Controllers

Spring Security OAuth2 Login defaults to callback route:

~~~text
/login/oauth2/code/{registrationId}
~~~

The framework can use `OAuth2AuthorizationRequestRepository`/session storage to persist the original authorization request, state, and PKCE state. **Never write a manual `@GetMapping` on that callback URL** grabbing `code`, calling the token endpoint, and redirecting with `access_token`. Configure PKCE for your client/profile/version and verify authorization requests actually emit `code_challenge_method=S256`.

### 13.4. Post-Login URLs Must Omit Tokens and Subjects

Bad success handler:

~~~java
// Anti-pattern: never send tokens via browser URL.
response.sendRedirect(
    "/dashboard?access_token=" + accessToken);
~~~

Good URL hygiene:

~~~java
response.setHeader("Cache-Control", "no-store");
response.setHeader("Referrer-Policy", "no-referrer");
response.sendRedirect("/dashboard");
~~~

This illustrates **clean redirect paths** only—it does not replace framework OIDC authentication success handlers, session policies, or callback state validation. For return-to paths, use a protected/same-origin allowlist; never trust arbitrary `next` query params or land users back on `?code=...` callback URLs.

### 13.5. Callback and Response Headers

Desired 302/303 callback response:

~~~http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: no-referrer
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
~~~

This is **illustrative**; tailor CSP to your app's script/style/connect/frame dependencies instead of copying blindly, breaking UI, and disabling CSP. `Pragma` is a legacy header for older caches and never replaces modern `Cache-Control`.

### 13.6. Separate Resource Servers Still Validate ATs

Even with clean browser URLs and server-side BFF tokens, `orders-api` must validate OAuth access token **`iss`, `aud=orders-api`, `exp`, token purpose, scope, and object/tenant ACLs**. Opaque tokens require trusted introspection and `active`/audience checks; signed JWS JWTs require trusted JWKS and validators. **Browser history hygiene is not API authorization.**

## 14. Special-Purpose URL Tokens: Signed Links, Reset Links, Magic Links

### 14.1. Context Matters Rather Than Blanket "Every URL Token Is Always Wrong"

Applications sometimes **must send a single-use credential inside a link**, such as:

- Email verification links.
- Password reset links.
- Invitation acceptance links.
- Magic login links / transaction challenges.
- Narrow, short-lived signed download URLs.

This never justifies passing OAuth AT/RT/ID tokens in query parameters. The security contract for **link-carried action tokens** must be **narrow and consumable/revocable**, unlike general-purpose OAuth ATs carrying broad API rights.

### 14.2. Rules for One-Time Action Links

| Condition | Why |
| --- | --- |
| High entropy, unguessable | Resists brute force / credential guessing |
| Short TTL | Shrinks exposure window from forwarding, history, or leaks |
| Single-use / atomic consume | Prevents replaying links to reset passwords or log in repeatedly |
| Purpose binding | Password-reset tokens cannot verify emails or call APIs |
| User / account / tenant binding | Prevents swapping Alice's link for Bob or another tenant |
| HTTPS, trusted host, exact route | Prevents downgrades, phishing, and open redirects |
| `no-store`, strict `Referrer-Policy`, zero third-party scripts | Limits history, log, Referer, and JS exposure |
| URL cleanup after opening | Avoids leaving action codes in page URLs |
| Rate limiting / monitoring | Curbs guessing attempts and detects abuse |
| No auto-consume with unsafe side effects on GET preview | Prevents email link scanners/previews from prematurely executing sensitive actions |

### 14.3. Link Scanners and Prefetching

Email security scanners and messaging clients often **prefetch URLs ahead of users** to inspect safety. If `GET /reset?token=...` **immediately resets passwords, logs in, or consumes the token before user interaction**, scanners break flows or trigger unintended mutations.

Typical design:

1. GET validates preliminarily and renders an action confirmation page with proper CSRF/session controls.
2. Intentional user action (POST/confirmation) **consumes the token atomically**.
3. Post-consume, redirect to a clean URL; never put credentials in form action URLs.

Avoid applying one rigid rule to every link type: evaluate link security, DoS/abuse vectors, and UX.

### 14.4. Presigned Download URLs Are Bearer-Like Credentials

~~~text
https://files.example.test/download/report.csv?signature=<short-lived-signature>&expires=...
~~~

Presigned URLs can be acceptable when storage providers enforce strong signatures, narrow object scopes, short TTLs, method/resource bindings, and auditing. **Anyone holding the URL within its validity window can access it** per policy; it acts as a bearer-like link.

Therefore:

- Keep expiry and resource/method/permission scope strictly tight; enforce one-time or revocation where supported.
- Never issue signed URLs for admin APIs or embed RT/AT in queries.
- Keep signed links out of analytics, referrers, logs, and support tickets.
- Set `Content-Disposition`/content-type properly to avoid active content injection.
- Discourage sharing and audit CDN/private response caching.

### 14.5. WebSocket and Streaming URLs

Some browser APIs do not support custom HTTP Authorization headers directly, tempting developers to write:

~~~text
wss://stream.example.test/events?access_token=<oauth-at>
~~~

This still puts credentials into browser/history/proxy/WebSocket handshake logs. Evaluate safer alternatives:

- Use same-origin BFF/session cookies on WebSocket handshakes with Origin/CSRF-like checks and authenticated server sessions.
- Exchange the OAuth AT (via authenticated HTTPS POST) for a **one-time, short-lived, narrowly scoped connection ticket** bound to that exact WebSocket endpoint, validated/consumed once at handshake and unusable as a general API AT.
- Never reuse RTs, ID tokens, or broad-scope bearer ATs in WebSocket queries.
- Redact handshake URLs and cap lifetimes/attempts/replays.

Browser WebSocket cookie and cross-origin rules differ from `fetch`; verify `Origin`, cookie sessions, and server authorization rather than assuming "`wss` is enough."

### 14.6. Query Tokens in Image, PDF, and Video URLs

~~~html
<img src="/private/avatar?token=AT1">
<video src="/videos/payroll?access_token=AT2"></video>
~~~

Media URLs risk caching, logging, copying, previews, CDN fetches, and Referer leaks. Serve protected media via authenticated BFF/session cookies or ultra-short, resource-specific presigned URLs when architecture requires. **Never** put general-purpose OAuth bearer ATs in `src` attributes.

## 15. Incident Response When Tokens/Codes Appear in URLs

### 15.1. Classify the Exposed Credential

First establish **exactly what** appeared in URLs, **where**, and **for how long**:

| Credential | Abuse Potential on Leak | Priority Action |
| --- | --- | --- |
| Already-used authorization code | Cannot be exchanged again if AS enforces single-use; still signals leaky config | Verify PKCE/verifier enforcement and reuse telemetry; audit logs |
| Unused authorization code | Attackers may attempt exchange if holding verifier/client auth | Stop leak, monitor replay, consider canceling transaction/grant per AS policy |
| OAuth bearer AT | Can call RS until expiry/revocation unless sender-bound | Revoke/denylist/status-check per SLA; audit scope/audience |
| OAuth RT | Can mint fresh ATs per AS/client binding/rotation rules | **Prioritize revoking RT/grant/family**, rotate as needed, inspect refresh reuse |
| OIDC ID token | Exposes auth claims, risks cross-token misuse in buggy apps | Stop disclosure, verify RP/token-type validation, expiry/issuer policy, privacy response |
| Password reset / magic link | Can hijack password reset/login while unexpired | Invalidate one-time code, reissue via protected channel, require confirmation |
| Presigned download URL | Can download the signed resource while unexpired | Revoke/rotate signing keys/signatures per provider, shrink TTL/scope, audit downloads |

**Never** dismiss an ID token leak as "not an AT so harmless"; it contains user claims and can be abused via token substitution. Incident severity depends on token audience, purpose, TTL, issuer, and actual exposure—not merely the query parameter name.

### 15.2. Trace All Leak Paths

Investigations should check:

~~~text
Browser and page:
  - callback URL/history/restore
  - analytics SDK page_view payloads
  - third-party scripts and error reporting
  - service worker/cache/browser storage

Infrastructure:
  - CDN, WAF, ingress, reverse proxy and load balancer logs
  - application request logging and exception traces
  - APM, tracing spans, telemetry vendors
  - token endpoint request/response logging

Human/tooling:
  - copied URLs in chat/email/support tickets
  - screenshots, exports and browser extensions
  - shared workstations and browser sync
~~~

Never copy/paste additional raw credentials into incident tickets while investigating; use controlled incident tools, token fingerprints, and safe correlation IDs.

### 15.3. Containment and Revocation by Token Type

Example timeline:

~~~text
T0   Security detects access_token in query URL.
T1   Disable route/feature that generates tokenized URL.
T2   Determine issuer, audience, client/grant and exposed logs.
T3   Revoke access/refresh tokens or grants as AS supports.
T4   Check RS acceptance: JWT offline vs opaque introspection cache.
T5   Purge/quarantine exposed logs/caches under approved controls.
T6   Deploy URL hygiene, redaction, no-referrer and E2E tests.
T7   Verify no further token-bearing URLs or outgoing telemetry.
~~~

For offline-verified JWT ATs, revoking grants at the AS **does not automatically invalidate already-signed JWTs**; rely on short TTLs, denylists, or state checks per security SLA. For opaque introspection, positive-cache TTLs and AS replication introduce revocation lag. Never declare "all tokens cleared" simply because `history.replaceState` ran or cookies were deleted.

### 15.4. Forensic Evidence and Data Minimization

Investigations need evidence without spreading credentials further:

- Use token fingerprints/HMAC hashes instead of raw bearer tokens in incident tickets.
- Scope log extracts by correlation ID and time window under tight access controls.
- If raw credentials must be preserved as evidence per policy, isolate them in restricted evidence storage—never shared trackers/chats.
- Identify who accessed logs, SaaS analytics, or links where data exists without assuming every leak was exploited.
- Retain/purge per organizational privacy/security/legal policies and notify appropriately on confirmed incidents.

### 15.5. Post-Incident Regression Controls

Add automated tests ensuring:

1. No OAuth AT/RT/ID tokens in `Location` headers.
2. No tokens in `window.location.search`/`hash` after callback processing.
3. Access logs contain no `code`/`code_verifier` or raw tokens.
4. Analytics/error payloads contain no full callback URLs.
5. `Referer` carries no credential queries/fragments per callback policy.
6. Browser Back/restore cannot issue fresh requests with consumed credentials.
7. Token replay/revocation paths meet approved SLAs.
8. No open redirects or token forwarding to untrusted hosts.

**Never rely solely on a frontend test checking "URL empty after 100 ms."** Credentials may already hit proxy logs before JavaScript runs, or analytics may fire within the first 10 ms.

## 16. Seven Real-World Cases: Root Causes and Fixes

### Case A: Access Token Appears in Dashboard Query String

**Context:** after OAuth login, a web app redirects to:

~~~text
/dashboard?access_token=eyJ...
~~~

It passes tokens from backend to frontend via query string. Later a user copies and shares the URL with a colleague, proxies log raw queries, and the token gets replayed against `orders-api`.

**Cause:** using navigation URLs as token transport; bearer AT enters history, logs, shared links, and potentially Referer.

**Fix:** never emit ATs in URLs. In a BFF, keep AT/RT in a protected server-side authorized-client store with session cookies; in an SPA directly using OAuth, retrieve ATs via Code+PKCE token endpoint and hold them in an appropriate client security context—never query/hash. Revoke leaked ATs/RTs per scope/expiry policy.

### Case B: `#access_token` Never Reaches Server Yet Leaks Anyway

**Context:** a legacy SPA uses Implicit Flow, landing on:

~~~text
/callback#access_token=AT1&token_type=Bearer
~~~

An analytics SDK loads ahead of the callback handler, reads `window.location.href`, and sends the full URL to a vendor over HTTPS.

**Cause:** fragments stay out of HTTP request-targets and standard Referer headers, yet **JavaScript read and sent it**. HTTPS protects transport to the analytics vendor—not the vendor from receiving the secret.

**Fix:** migrate to Authorization Code + PKCE; keep callback bootstrap minimal without third-party scripts, clean URLs early, and audit analytics payloads. Revoke still-valid leaked ATs; **never rely only on `Referrer-Policy`** since it cannot stop JS from transmitting full URLs.

### Case C: Browser Back Displays HR Records After Logout

**Context:** Alice logs out of the portal and the BFF properly invalidates the session. Clicking Back restores an old snapshot showing employee records; subsequent API calls fail with 401.

**Cause:** UI snapshot/bfcache restoration—**not necessarily** a live session. HTTP caches, bfcache, and render state differ.

**Fix:** serve `no-store` on sensitive responses, revalidate/reset UI on restore, and limit PII left in the DOM; **server authorization** must reject old sessions. Test Back/bfcache in real browsers without promising `no-store` disables bfcache in every browser version.

### Case D: Authorization Code Leaks via Same-Origin Referer

**Context:** BFF callback `/oauth/callback?code=C1&state=S1` renders a template loading `/assets/app.js` before exchanging the code. The same-origin fetch sends:

~~~http
Referer: https://portal.example.test/oauth/callback?code=C1&state=S1
~~~

An asset proxy logs `Referer`, writing the code to a separate log store.

**Cause:** default referrer policy sends full URLs **on same-origin requests**; a code-bearing callback was rendered like a normal app page.

**Fix:** handle and redirect BFF callbacks backend-side without rendering an app shell; set `Referrer-Policy: no-referrer`, scrub Referer/request-target logs, and enforce Code+PKCE/state. Never rely solely on cross-origin default policies.

### Case E: Redirect URI Acts as Open Redirect Leaking Codes

**Context:** client registers `/oauth/callback`, yet the endpoint accepts `next=https://attacker.example.test` and redirects while preserving `?code=...`.

**Cause:** an open redirect on the credential-receiving endpoint. Exact AS registration cannot save an app that forwards codes to attackers itself.

**Fix:** remove arbitrary destinations, never forward original query parameters on redirects, select clean allowlisted URLs only, enforce strict AS redirect URI matching, and verify `state`/PKCE/issuer. Test URL encodings and cross-origin redirects.

### Case F: Spring OAuth2 Login Succeeds, Yet Callback URLs Hit Analytics Logs

**Context:** the app configures `oauth2Login` properly and redirects cleanly to `/home`. Yet the WAF already logged `GET /login/oauth2/code/company?code=...&state=...` before requests reached Spring.

**Cause:** the application handled OAuth safely while **ingress logged the credential**. A clean success-handler redirect cannot erase prior logs.

**Fix:** redact at WAF/ingress/APM, lock down log access, set short retention, and keep PKCE single-use codes with replay monitoring. Never "fix" this by dropping `state` or hiding codes under obscure query param names.

### Case G: Password Reset Link Consumed Prematurely by Email Scanner

**Context:** a reset email carries a one-time code. A security scanner issues GET to inspect the link, the server **consumes the code immediately**, and the user finds an expired link.

**Cause:** GET link preview triggered a credential-destroying side effect, failing to separate **link access** from **user confirmation**.

**Fix:** make GET render a safe confirmation form without consuming state; perform atomic single-use consumption on a CSRF/transaction-bound POST. Enforce short TTL, `no-store`/`no-referrer`/no third parties, clean URLs, and never reuse reset codes as OAuth ATs.

## 17. History and Token URL Test Matrix (80 Cases)

Test across **real browsers** (Chromium, Firefox, WebKit/Safari matching target users) alongside **test AS/OP**, OAuth client, BFF/SPA, Resource Server, and ingress logging checks. Use **harmless fake tokens/authorization codes**—never put production bearer/RTs in test captures or screenshots. Organize tests by **leak surface**; unit testing `replaceState` alone never replaces network, analytics, or Back-button verification.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| H01 | Valid server-side Code+PKCE login | Client redeems code once, creates session, browser lands on clean route |
| H02 | Valid SPA Code+PKCE callback | SPA captures code/state, cleans URL early, valid verifier, AT never enters URL |
| H03 | OAuth callback `?code=C1&state=S1` reaches origin | HTTP request-target **contains query**; ingress policy redacts logs |
| H04 | Legacy implicit `#access_token=AT1` reaches origin | HTTP request-target **contains no fragment** |
| H05 | Callback JS reads `window.location.hash` | Test proves fragment is JS-accessible; detects leak surface |
| H06 | Code-bearing callback sets `Referrer-Policy: no-referrer` | Follow-up resource requests send no `Referer` |
| H07 | Callback same-origin resource with default `strict-origin-when-cross-origin` | Test confirms same-origin Referer may include full query |
| H08 | HTTPS callback to external HTTPS under `strict-origin-when-cross-origin` | Full query absent from cross-origin Referer per policy |
| H09 | Legacy fragment callback, browser sends Referer | Fragment omitted from standard Referer |
| H10 | Analytics JS reads `document.URL` on page with AT fragment | Test catches AT in analytics payload if SDK lacks scrubbing |
| H11 | Analytics JS reads `location.href` on code callback page | Test catches code/state leak if run pre-cleanup |
| H12 | Callback bootstrap omits analytics prior to cleanup | Zero outbound analytics requests carry raw code/fragment |
| H13 | `history.replaceState` replaces callback query with clean URL | Current entry URL cleaned without adding a new history entry |
| H14 | `history.pushState` used to "clear" code | Negative test flags old entry remaining accessible via Back |
| H15 | `location.replace` navigates to clean post-callback route | Uses no arbitrary attacker destination and drops token queries |
| H16 | `history.replaceState` given cross-origin URL | Browser blocks per same-origin restrictions |
| H17 | URL cleanup runs after third-party script already read URL | Test proves cleanup **does not retract** already-sent data |
| H18 | SPA reloads after cleaning URL but before token exchange | Safely restarts flow without reusing code |
| H19 | Callback missing or wrong `state` | RP/SPA neither exchanges code nor establishes authenticated session |
| H20 | Multi-issuer OAuth response `iss` mismatches expected AS | RP rejects issuer mix-up |
| H21 | PKCE verifier mismatches stored S256 challenge | AS rejects code exchange |
| H22 | Already-redeemed code C1 revisited via Back/refresh | AS rejects replay; RP never mints tokens twice |
| H23 | Rapid double-click/reload on callback | Single-flight RP transaction and AS single-use enforcement |
| H24 | Callback `code` belongs to another client | AS rejects client/redirect binding mismatch |
| H25 | Callback redirect URI mismatches registration | AS rejects; no wildcard/open redirect bypass |
| H26 | App success handler puts AT in `?access_token=...` | Security regression fails; routes must not put tokens in URLs |
| H27 | App success handler puts ID token in URL fragment | Security regression flags ID token exposure |
| H28 | App puts RT in `location.search`, `location.hash`, or path | Security regression blocks; RTs stay out of browser URLs |
| H29 | App passes `encodeURIComponent(AT)` in query | Still flagged as credential leak; encoding does not protect |
| H30 | App uses path `/download/AT` instead of query | Still leaks in HTTP request-targets and logs |
| H31 | App uses `userinfo@host` in URL for bearer | Invalid credential transport |
| H32 | Browser autocomplete/bookmark/copy holds OAuth callback | UX/cleanup reduces exposure; AS codes stay one-time/short-TTL |
| H33 | Browser restores session after crash on callback | Never creates wrong session or redeems expired/used code |
| H34 | Browser Back post-logout shows stale snapshot | Server API/session still rejects; UI revalidation/privacy test |
| H35 | bfcache restore triggers `pageshow.persisted` | UI resets/revalidates per app policy; event never acts as authz |
| H36 | Browser omits `persisted` event differently | Server authz remains authoritative |
| H37 | Protected response carries `Cache-Control: no-store` | HTTP/shared caches do not retain sensitive content |
| H38 | Browser still restores bfcache snapshot despite `no-store` | Never claim `no-store` wipes all UI history; test per browser |
| H39 | `Referrer-Policy: unsafe-url` on OAuth callback | Test flags full query leak risk |
| H40 | `Referrer-Policy: same-origin` on callback | Verifies same-origin asset requests can still carry query Referer |
| H41 | `rel=noreferrer noopener` on external callback link | Link omits referrer; new tab isolated from opener |
| H42 | Client script calls `postMessage({AT}, "*")` | Test flags credential leak; disallow wildcard targetOrigin |
| H43 | Popup messaging skips `event.origin`/`event.source` | Reject untrusted messages; never accept codes/tokens from unknown origins |
| H44 | Same-origin third-party script runs on page | Threat test confirms script can read URL/DOM; requires CSP/review |
| H45 | XSS runs on callback prior to URL cleanup | Secure coding/CSP prevents reading code/state/tokens |
| H46 | Browser extension holds URL-read permissions | Never assume JS/fragments are private from extensions; rely on TTL/revocation |
| H47 | Service worker caches `?code=...` callback request | Caching rules block storing or sharing secret-bearing requests |
| H48 | Service worker caches token endpoint response | Blocked by cache policy; AT/RT never enter Cache API |
| H49 | Shared CDN caches user-specific protected HTML | Alice's data never served to Bob via shared cache |
| H50 | Ingress/reverse proxy logs raw OAuth `code` | Redaction test detects and fixes |
| H51 | Ingress logs `Referer` containing `?code=C1` | Scrub sensitive `Referer`/queries in logs |
| H52 | APM captures token endpoint `code_verifier` | Redaction strips verifiers/secrets from traces |
| H53 | Error reporter transmits full callback URL | Error SDK scrubs routes/fields; omits code/state |
| H54 | Analytics `page_view` sends full URL post-cleanup | Contains no credentials; verify real network traffic |
| H55 | "Copy link" clicked before cleanup | Copies canonical clean URL only, never raw credential URLs |
| H56 | Screenshot/export leaks URL | UX curbs URL exposure; incident controls handle leaks |
| H57 | Registered redirect URI receives `next=https://attacker.example.test` | Never forwards code/state/AT to attacker |
| H58 | `next` double-encoding or scheme-relative `//attacker...` | Allowlist/parser blocks bypasses |
| H59 | Client receives `Location` redirect to foreign host while sending AT | HTTP client strips/refuses forwarding `Authorization` cross-origin |
| H60 | Multi-AS RP picks token endpoint from browser query | Rejects; relies solely on trusted issuer registration |
| H61 | Legacy Implicit Flow returns `access_token` in fragment | Security review flags legacy flow; migrate to Code+PKCE |
| H62 | OIDC hybrid/`form_post` delivers code/ID token via POST | No tokens in URL; still validate state/nonce/issuer/body logging |
| H63 | Proxy logs token endpoint AT/RT response body | Redaction/no-store tests detect and prevent |
| H64 | BFF session cookie sets `Secure`/`HttpOnly` | Browser receives properly protected cookie |
| H65 | Session cookie `SameSite` conflicts with callback mode | E2E test catches login loops / missing transactions |
| H66 | BFF session cookie uses `__Host-` with valid flags | Supporting browsers enforce prefix semantics |
| H67 | Cookie-backed BFF POST missing CSRF token | Server rejects state-changing request |
| H68 | Same-origin XSS issues authenticated request despite `HttpOnly` | Test proves `HttpOnly` does not replace XSS/CSRF controls |
| H69 | BFF token cache uses shared `latestToken` across users | Security test catches cross-user/tenant token substitution |
| H70 | Local BFF logout leaves RT active at AS | Test distinguishes local logout from AS token revocation |
| H71 | Email scanner fetches password reset GET link | Does not consume code or reset password on GET preview |
| H72 | Legitimate user opens unexpired reset code | User confirms via protected POST; consumed atomically once |
| H73 | Used/expired password reset link reopened | Performs no further action |
| H74 | Magic link/reset code in Referer/third-party script | `no-referrer`/no-third-party/redaction hold |
| H75 | Overly broad/long-TTL presigned download URL | Policy test restricts blast radius and audits sharing |
| H76 | Expired or wrong-method/resource presigned URL | Storage/provider rejects |
| H77 | WebSocket handshake query holds long-lived OAuth AT | Security regression flags; use BFF/session or short-lived ticket |
| H78 | WebSocket one-time connection ticket replayed | Server rejects replay and validates target/TTL/session |
| H79 | Leaked token/code revoked while RS verifies JWT offline | Test verifies revocation lag matches RS policy/TTL/denylist |
| H80 | Production metrics/logs contain raw AT/RT/ID token, `state`, verifier, or PII | Redaction test detects and blocks |

### 17.1. Positive Controls Before Negative Tests

A negative test claiming "history codes cannot be reused" is meaningful only when **the first code exchange genuinely succeeded**:

~~~text
Positive:
  Create C1 from expected AS and client with PKCE S256.
  Callback state and issuer valid.
  Token endpoint issues AT once.
  Browser ends on clean /dashboard.

Negative:
  Navigate back/reload C1 callback URL.
  AS returns invalid_grant (one-time code used).
  RP does not issue a second AT/RT, does not login wrong user.
~~~

If both runs failed due to a wrong issuer URI, neither replay protection nor URL hygiene was proven.

### 17.2. Referer Tests Must Distinguish Same-Origin from Cross-Origin

~~~text
Start at:
  https://portal.example.test/callback?code=TEST_CODE

Test A: no-referrer policy:
  fetch same-origin /assets/app.js
  expect no Referer header

Test B: strict-origin-when-cross-origin policy:
  fetch same-origin /assets/app.js
  full callback URL may be present as Referer

Test C: strict-origin-when-cross-origin policy:
  fetch https://analytics.example.test/pixel
  expect only origin, not full query, as Referer

Test D: analytics JS explicitly sends location.href:
  despite Referrer-Policy, request body may contain full URL.
~~~

**Inspect actual sent network requests/headers** in target browsers; never assume "`Referrer-Policy: no-referrer` is enabled" from config files without verifying callback and error responses.

### 17.3. Testing History API and Back Navigation

~~~text
1. Browser lands on /oauth/callback?code=C1&state=S1.
2. SPA captures parameters and calls replaceState to clean /oauth/callback.
3. Ensure current location.search does not contain code/state.
4. Navigate to /dashboard without adding token query/fragment.
5. Use Back/Forward and inspect page URL/session behavior.
6. Check old C1 cannot be used for fresh token issuance.
7. Verify proxy/access/analytics logs never captured raw secrets.
~~~

Do not expect browser history UI, internal sync/restore, and `history.replaceState` to share identical semantics across all browsers; test on supported versions. More importantly, keep codes **one-time/short-TTL** and keep AT/RT out of URLs.

### 17.4. Testing Callbacks **Before** Analytics Execute

Playwright-like pseudotest:

~~~javascript
// Pseudocode: use fake test credentials only.
const browser = await launchTestBrowser();
const page = await browser.newPage();
const suspicious = [];

page.on("request", (req) => {
  const u = new URL(req.url());
  // Do NOT store raw code/token values in test logs.
  const observedSensitiveQuery =
      ["access_token", "refresh_token", "id_token"]
          .some((name) => u.searchParams.has(name));
  const observedFragmentLikePayload =
      req.postData()?.includes("TEST_AT_FRAGMENT") ?? false;
  if (observedSensitiveQuery || observedFragmentLikePayload) {
    suspicious.push({ host: u.host, path: u.pathname });
  }
});

await page.goto("https://portal.example.test/test-login");
await performTestOidcLogin(page);
await expect(page).toHaveURL(/\/dashboard$/);
expect(suspicious).toEqual([]);
~~~

This is **pseudocode**, not a runnable script; `launchTestBrowser` and `performTestOidcLogin` are hypothetical harness helpers. In real tests, **never log raw URLs or `postData`**, while safely instrumenting analytics/Error SDK payloads and `Referer` headers. OAuth token endpoint requests legitimately carry `code`/`code_verifier` in the **request body**; tests must separate **expected authorized-channel traffic** from leaks to **untrusted endpoints/logs**.

### 17.5. Testing Post-Logout: API Server, Not Just UI

~~~text
Login → GET /payroll succeeds for Alice.
Logout → BFF invalidates server session and clears token store.
Back → browser may display cached/snapshot UI.
New GET /api/payroll using old session → rejected.
~~~

Never assert solely that `document.body` says "Logged out." A clean UI proves neither that the bearer AT was revoked at the AS nor that the server session died; a stale snapshot alone also does not prove the server session stays valid. Test **both** via browser and direct server requests.

### 17.6. Testing One-Time Links Accessed by Scanners

~~~text
Generate password-reset token R1 with short TTL.
Simulate email scanner GET /reset?code=R1.
Assert R1 is not consumed and no password change occurs.
User opens link and submits protected confirmation POST.
Assert R1 is consumed once; password change only once.
Repeat GET/POST with R1 → rejected.
~~~

Alongside functional assertions, check response headers, query redaction, zero third-party scripts, and history cleanup. This covers the **password reset token lifecycle**—never reuse R1 as an OAuth AT.

## 18. Monitoring and Safely Migrating Away from Token URLs

### 18.1. Metrics Detecting Credentials in URLs

| Illustrative Metric | What It Measures | Security Note |
| --- | --- | --- |
| `browser_oauth_callback_total` | Callback counts by issuer/client/response mode | Never log raw code/state |
| `oauth_url_sensitive_parameter_detected_total` | Requests with keys like `access_token`/`refresh_token` in query/path | Record **reason/route** only; never log value |
| `oauth_callback_url_cleanup_failure_total` | `replaceState`/redirect cleanup failures | Break down by app/browser version |
| `oauth_callback_state_invalid_total` | Callbacks failing transaction match | Catches mix-up/CSRF or session-state bugs |
| `oauth_authorization_code_reuse_total` | Codes resubmitted after first use | Tracks AS single-use, Back/retry, or malicious replay |
| `browser_token_in_analytics_total` | Token markers spotted in synthetic outbound analytics telemetry | Use fake test markers/controlled scanners; never harvest real tokens |
| `browser_referrer_sensitive_query_total` | Referrers carrying sensitive query keys | Scrub prior to metric aggregation |
| `browser_bfcache_session_restore_total` | Pages restored via bfcache by browser support | Count alone does not prove data leaked |
| `session_reuse_after_logout_total` | Old session IDs attempted post-logout | Server authz must reject |
| `token_revocation_visibility_seconds` | Time from AS revoke until RS rejects AT | Depends on JWT/opaque/cache/TTL |
| `presigned_url_expired_access_total` | Access attempts on expired signed links | Governs resource-specific URL policy |

These metrics are **design examples**, not standard Spring or OAuth metric names. Never put JWT claims, `sub`/email, codes, verifiers, raw URLs, or session IDs in metric labels. Use route templates, registered issuer/client IDs, reason codes, and non-secret correlation IDs.

### 18.2. Useful Alerts

Worthwhile alerts include:

- Browser app begins emitting `?access_token=...` or `#refresh_token=...` after a deployment.
- Raw callback query strings appear in WAF/APM/error logs after tracing changes.
- Latency between callback arrival and URL cleanup spikes due to pre-bootstrap errors/scripts.
- Reused authorization code rate jumps after a gateway enables automatic retries.
- OAuth callbacks hit unregistered redirects or `state` mismatches spike.
- Synthetic tests detect any outbound analytics request carrying `code`/`id_token`/`access_token` above zero.
- Revoked tokens remain accepted by an RS beyond the freshness SLA.
- Protected pages get served from shared caches across users, or BFF session invalidations fail to propagate to all replicas.

**Alert on behaviors and boundaries**, never by aggregating raw tokens into monitoring dashboards.

### 18.3. Migration Plan Away from Implicit Flow

Suppose an SPA currently uses `response_type=token` returning ATs in fragments:

1. **Inventory** all OAuth clients, callback routes, AS profiles, redirect URIs, scopes, AT/RT TTLs, and APIs.
2. **Register Authorization Code + PKCE** for browser public clients, or adopt a BFF/confidential backend per threat model.
3. **Configure AS** to enforce PKCE S256, strict redirect URIs, state/issuer binding, and short-lived single-use codes.
4. **Update browser callbacks** to validate code/state safely without external scripts/analytics pre-cleanup.
5. **Configure token endpoint** to issue ATs scoped to intended recipients/audiences, with matching public-client CORS/client auth settings.
6. **Align token storage** per browser/BFF model: never pass AT/RT through routes, JS URLs, or app URLs.
7. **Scrub logs** at AS, WAF, ingress, proxies, apps, analytics, and error reporters.
8. **Verify live headers** for CSP, callback `no-store`/`no-referrer`.
9. **Run negative tests**: wrong state/verifier/issuer, duplicate callbacks, Back/history, analytics leaks, bearer replay/RT storage.
10. **Enforce canary/rollback discipline**: never fall back to Implicit Flow or URL ATs as a "temporary workaround" if Code+PKCE hits issues.

An app might temporarily keep Implicit Flow for legacy compatibility; require **time-bound risk acceptance, a migration schedule, and compensating controls**—never claim fragments are "as safe as back-channel token delivery."

### 18.4. Migration Plan from Query Bearer Tokens to BFF

~~~text
Before:
  Login response → /dashboard?access_token=AT
  Browser JS → API using AT.

After:
  Browser → BFF Code+PKCE/AS
  BFF stores AT/RT server-side
  Browser receives session cookie only
  Browser → BFF authenticated requests
  BFF → API with audience-bound AT in Authorization header
~~~

Security changes to manage during migration:

- The BFF becomes a trust boundary holding RT/AT; secure server-side token store encryption and access controls.
- Session cookies require matching `Secure`, `HttpOnly`, `SameSite`, CSRF defenses, and session fixation controls.
- Partition BFF token caches by user, session, tenant, and resource.
- Clarify session logout/revocation semantics; continue testing Back/bfcache.
- Cross-origin API patterns may shift; review CORS, cookies, WAF rules, and audits.

### 18.5. Catching Credential-Bearing URLs During Code Review

Flag patterns like:

~~~text
redirect("/dashboard?token=" + value)
window.location.href = "...?access_token=" + token
router.push({ query: { access_token: ... } })
document.location.hash = "refresh_token=" + rt
<img src={"/private?token=" + accessToken} />
<a href={"/download?jwt=" + accessToken} />
postMessage({ token: accessToken }, "*")
log.info("url={}", request.getRequestURL()+query)
~~~

Static grep/lint rules catch obvious cases yet **miss** indirect URL builders, obfuscated param names, SDK redirects, presigned URLs, request logging, and caches. Pair code reviews with browser E2E tests and network payload inspection.

### 18.6. Security Is More Than "Hiding the URL"

A page with a spotless URL yet:

- AT sitting in `localStorage`,
- ID token rendered in DOM attributes,
- RT sent to telemetry,
- session cookie abused via XSS session riding,
- gateway forwarding tokens to the wrong audience, or
- a server-side token cache shared across users,

is still vulnerable. **History hygiene is one layer in the token-security lifecycle**: pair it with sound AS issuance, RS claim validation, secure client storage, revocation, replay prevention, CSP, CSRF, and domain authorization.

## 19. Production Checklist: Browser History and Token URLs

### 19.1. OAuth/OIDC Protocol

1. **Flow:** Using **Authorization Code + PKCE S256** instead of Implicit for new apps where profiles permit?
2. **Redirects:** Registered redirect URIs enforce strict matching/HTTPS without open redirects?
3. **State:** Callbacks bound to the original browser authorization transaction via `state`?
4. **PKCE:** Original verifier held safely client-side, never placed in authorization URLs/logs?
5. **Issuer:** Multi-AS RPs never take token endpoints from browser/untrusted issuer inputs; OIDC/response issuer binding enforced?
6. **OIDC:** RPs verify ID token `iss`, `aud`, `exp`/`nonce`, and `azp` where applicable?
7. **Single-use:** Authorization codes are short-lived and redeemed at most once, even on retries/Back?
8. **Purpose:** AT/RT/ID tokens never swapped across roles; RSs enforce exact AT audience/scope?
9. **Resources:** ATs scoped per resource/audience, scopes, and client/tenant policy—never one bearer token for all APIs?

### 19.2. URLs, History, Navigation, and Browser Lifecycle

10. **AT in URLs:** Zero OAuth bearer ATs in query strings, paths, fragments, userinfo, or route params?
11. **RT in URLs:** Zero refresh tokens in browser navigations, logout URIs, image/video `src`, or download links?
12. **ID tokens:** Never placed in app URLs/analytics; OIDC logout hints reviewed separately if used?
13. **Callback cleanup:** SPAs capture minimal parameters and run `replaceState`/clean navigation early before analytics?
14. **Server callbacks:** BFF/Spring callbacks process codes server-side and redirect to clean routes without repeating `?code=...`?
15. **History API:** Never using `pushState` to mask credential entries; never assuming `replaceState` wipes logs/history?
16. **Back/Forward:** Browser Back/Forward post-login/logout never mints wrong sessions or re-exchanges used codes?
17. **Session restore:** Tested crash/tab-reopen with callback URLs and expired/consumed codes?
18. **bfcache:** Sensitive UI revalidates/resets on restore, and server authz enforces access regardless of stale snapshots?
19. **Copy/share:** Share/bookmark/copy actions emit canonical clean URLs, never callback/token URLs?
20. **Redirect chains:** No URL parser, double-encoding, or `next`/`returnTo` bypasses carrying credentials to attacker origins?

### 19.3. Referrers, Caching, Scripts, and Observability

21. **Referrer-Policy:** Callbacks/sensitive pages set appropriate policies (usually `no-referrer`), verified for same-origin and cross-origin requests?
22. **Fragments:** Team knows fragments are **omitted** from HTTP requests/Referers yet remain readable by JS/history?
23. **No-store:** Responses carrying credentials/PII have proper cache headers and stay out of shared caches?
24. **CSP:** Script sources and cross-origin messaging restricted; XSS controls verified?
25. **Early scripts:** Callbacks load no third-party SDKs before URL cleanup; analytics never capture raw `location.href`?
26. **Service workers:** Never cache callback/token responses or share offline caches across users?
27. **Ingress:** WAF/CDN/load-balancer/reverse-proxy logs scrub sensitive queries and Referers?
28. **Application logs:** Never log raw `getQueryString()`, `Authorization`, tokens, codes/verifiers, or RTs?
29. **APM/errors:** Traces, error reporters, browser telemetry, and crash dumps omit full callback URLs/bodies?
30. **Retention:** Historically leaked logs/tickets/analytics face restricted access and cleanup/incident plans?
31. **Header tests:** `Referrer-Policy`/`Cache-Control`/`Set-Cookie` verified on **actual live responses**, not config files alone?

### 19.4. Sessions, BFF, and APIs

32. **BFF:** When used, AT/RT stored in protected server-side storage, never sent to JS/HTML/navigations?
33. **Cookie flags:** Session cookies properly set/tested for `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain`?
34. **CSRF:** State-changing browser requests enforce CSRF/Origin defenses; never treating SameSite/HttpOnly alone as sufficient?
35. **Session isolation:** Token caches partitioned by user, tenant, client/issuer, audience/resource, scope, and grant?
36. **Logout:** Destroys server sessions genuinely; RT/grant revocation runs independently rather than conflating URL cleanup with revocation?
37. **RS:** Validates JWT/opaque AT issuer, signature/`active`, audience, expiry, scope, and domain ACLs?
38. **AT leaks:** Revocation/denylist/status checks or bounded TTLs handle unexpired leaked ATs?
39. **Redirect clients:** HTTP clients never forward bearer `Authorization` to untrusted redirect hosts?
40. **Extensions/shared devices:** Threat models account for extensions, history sync, clipboards, and privacy sensitivity?

### 19.5. One-Time Links and Testing

41. **Reset/magic links:** Short TTL, high entropy, one-time, purpose/user binding, `no-store`/strict referrer policy?
42. **Mail scanning:** GET previews never perform unsafe mutations or consume reset codes prematurely?
43. **Signed URLs:** Presigned links tightly scope object/method/resource/expiry without carrying broad OAuth ATs in queries?
44. **WebSockets:** No long-lived bearer ATs in handshake URLs; use one-time tickets or BFF alternatives?
45. **Browser matrix:** E2E tests across supported browsers cover callbacks, Referer, Back/bfcache, restore, and logout?
46. **Network leak tests:** Automated checks confirm **zero** credentials reach analytics/APM/untrusted endpoints?
47. **Positive controls:** Valid Code+PKCE passes before negative tests for leaks, replays, or invalid states?
48. **Incident drills:** Playbooks cover URL token leaks: scoping exposure, revoking credentials, and checking RS revocation freshness?
49. **Migration:** Never fall back to Implicit Flow or `?access_token=...` as temporary compatibility workarounds?
50. **Security ownership:** AS, RP/BFF, RS, ingress, analytics, and SRE teams all know their boundaries in the URL/token lifecycle?

## 20. Knowledge Check, Standards, and Summary

### 20.1. Twenty Self-Check Questions

**Q1. How do URL queries and fragments differ when browsers send HTTP requests?**

**Queries** travel as part of the origin request-target and can enter proxy/server logs; **fragments** are omitted from HTTP request-targets yet remain readable by browsers, JavaScript, and history. Neither is a safe place for bearer ATs/RTs.

**Q2. If `#access_token` is never sent to the server, why is Implicit Flow still risky?**

Because fragments stay visible in browser URLs and JavaScript `location.hash`/`location.href`. Third-party scripts, analytics, XSS, extensions, copy/share, and session restore can all expose the AT. New systems should use Code+PKCE.

**Q3. Does `Referrer-Policy: no-referrer` stop JavaScript from sending full URLs to analytics?**

**No.** It controls the HTTP `Referer` header on navigations/requests; running scripts can still read `window.location.href` and transmit it via POST/fetch. Keep third-party scripts off callbacks pre-cleanup, enforce CSP, and scrub telemetry URLs.

**Q4. Do browsers include fragments in standard `Referer` headers?**

**No.** Fragments must be stripped from Referer. That still does not hide fragments from same-origin JavaScript, browser history, or analytics reading the URL directly.

**Q5. Under `strict-origin-when-cross-origin`, do cross-origin HTTPS requests always leak full callback queries?**

**No.** For cross-origin HTTPS→HTTPS under that policy, typically only the **origin** is sent. Same-origin requests can still send full URLs, and differing browser policies or custom scripts can still leak them. Never skip `no-referrer` on callbacks by relying on defaults.

**Q6. Why does Authorization Code + PKCE still carry `code` in callback URLs?**

Authorization Code Flow delivers a **short-lived, single-use code** via browser redirect for exchange at the token endpoint bound to client/redirect/PKCE, keeping ATs out of navigation URLs. Codes still require protection from logs, referrers, open redirects, and cleanup.

**Q7. If an authorization code was already used, can a leaked callback query be ignored?**

No. While the AS rejects code reuse, the leak proves infrastructure may be recording **`state`, verifiers, ATs/RTs, or sensitive metadata**. Audit leak paths, redaction, replay telemetry, and real exposure.

**Q8. What does `history.replaceState` do?**

It updates the URL/state of the **current session-history entry** without adding a new entry. Useful for cleaning SPA callback URLs, yet it never deletes server/proxy logs, synced browser history copies, or data already sent to analytics.

**Q9. Why is `history.pushState` unsuitable for "clearing" token queries?**

Because it appends a new entry; the previous entry still contains the token and can be reopened via Back. Use `replaceState`/clean navigation properly and keep ATs/RTs out of URLs altogether.

**Q10. Does `location.replace("/home")` prevent open redirects?**

No. `replace` affects only the navigation history entry. If the destination comes from untrusted user input pointing to an attacker URL, it remains an open redirect/phishing bug. Choose destinations from allowlists or safe same-origin relative paths.

**Q11. Does `Cache-Control: no-store` guarantee browser Back never displays old sensitive pages?**

Not across every browser/version because **bfcache** and HTTP caches are separate mechanisms. `no-store` remains important, yet pair it with server-side session invalidation/API authz, UI revalidation, and browser-specific testing.

**Q12. Why should an OIDC callback avoid loading analytics before processing?**

Analytics SDKs can read full URLs containing `code`/`state` or fragment tokens and transmit them before cleanup runs. Keep callbacks minimal, verify transactions, clean URLs, and only then load the main app.

**Q13. Does an `HttpOnly` session cookie in a BFF eliminate all XSS risks?**

No. `HttpOnly` stops JS from reading cookie values directly, yet XSS can still issue authenticated requests and read same-origin data. Pair with CSP, output encoding, CSRF/Origin defenses, domain ACLs, and token-store isolation.

**Q14. Does a BFF eliminate authorization codes from browser redirects?**

No. BFFs still receive `code`/`state` in callback queries under Code Flow; the difference is keeping **AT/RT on the server** rather than JavaScript/URLs. Ingress and backend logs must still scrub callback queries.

**Q15. If Spring `oauth2Login` is properly configured, is WAF log redaction still required?**

Yes. WAFs/proxies may log request URLs **before Spring filters execute**. Clean success-handler redirects cannot erase logs already written upstream. Apply defense in depth at every hop.

**Q16. Are password-reset tokens in URLs banned just like OAuth ATs?**

No, that is a different use case: one-time action links may require URLs, provided they enforce short TTL, purpose/user binding, atomic single-use, `no-store`/`no-referrer`, log redaction, and user confirmation. Never turn reset links into general-purpose bearer access tokens.

**Q17. What bug can email security scanners trigger on GET password-reset links?**

If the server consumes the token or changes the password immediately on GET, scanners execute the action ahead of the user and invalidate the link. Keep GET safe and consume atomically via protected POST/confirmation.

**Q18. Can presigned download URLs act like bearer credentials?**

Yes. Within their validity window, anyone holding the URL can access the resource per signature/resource policy. Limit TTL, object/method/permission scope, and audit usage—never put broad OAuth ATs/RTs in queries.

**Q19. Does sending `Authorization: Bearer` in API calls completely solve token theft?**

No. Headers beat query URLs for OAuth transport, yet ATs still require TLS, log redaction, safe client storage, issuer/audience/scope validation, revocation, and sender constraints where needed.

**Q20. When an AT is discovered in history or logs, what are the priority steps?**

Identify token type, issuer, audience, TTL, and exposure scope; stop generating token-bearing URLs; revoke/denylist/status-check per AS/RS policy; audit logs/analytics/referrers/caches; and add regression tests. **Clearing the current URL never revokes an exposed bearer token.**

### 20.2. Standards and References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code, historical Implicit Grant, redirect URIs, authorization responses, and token endpoints.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, form/query token transport, URL query risks, and discouraging query usage.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier`, `code_challenge`, and S256 preventing authorization code interception.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth browser flows, authorization code security, redirect URI/issuer protections, refresh-token replay, and bearer risks.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): external browsers, registered native redirect URIs, PKCE, and URI-scheme considerations.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): authorization response `iss`, issuer binding, and mix-up mitigations.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting resource-bound ATs and audience restriction.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): cross-JWT confusion, issuer/audience/type validation, and JWT transport risks.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT AT audience/type/claims, complementary to access-token storage and URL hygiene.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): opaque AT active status, metadata, and revocation freshness.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoking AT/RT at the AS, distinct from clearing browser history.
- [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449), [RFC 8705 — OAuth 2.0 Mutual TLS](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained ATs mitigating replay of leaked tokens.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, `nonce`, `state`/`response_mode`, OIDC code/hybrid flows, and UserInfo.
- [OAuth 2.0 Multiple Response Type Encoding Practices](https://openid.net/specs/oauth-v2-multiple-response-types-1_0.html): `query` and `fragment` response modes and encoding rules.
- [OAuth 2.0 Form Post Response Mode](https://openid.net/specs/oauth-v2-form-post-response-mode-1_0.html): `form_post` delivering authorization response parameters via HTML form POST rather than URL query/fragment.
- [W3C Referrer Policy](https://www.w3.org/TR/referrer-policy/): `Referrer-Policy` header, `no-referrer`, `strict-origin-when-cross-origin`, and `Referer` generation.
- [WHATWG HTML — Session history / Navigation APIs](https://html.spec.whatwg.org/multipage/nav-history-apis.html): navigation history and `pushState`/`replaceState` semantics.
- [MDN — History.replaceState()](https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState): same-origin constraints and replacing the current history entry.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referrer-Policy): `Referer` sending policies and limits.
- [web.dev — Back/forward cache](https://web.dev/articles/bfcache): bfcache vs. HTTP cache, browser lifecycle, and testing.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth redirects, PKCE, and browser/client protections.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie flags, session lifecycle/logout, and browser caching concerns.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): URL reset tokens, single use, short expiry, `no-referrer`, and safe flows.
- [Spring Security — OAuth 2.0 Login](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/index.html): registered clients, authorization redirects/callbacks, and token exchange.
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): cache controls, Referrer-Policy/CSP, and header behavior.
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): browser cookie-based CSRF protections.
- [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): server-side session invalidation and cookie cleanup.
- [Spring Security — Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html): JWT/opaque AT validation and resource authorization.

**Key takeaways:** **Browser URLs are no place to store or shuttle OAuth bearer access tokens, refresh tokens, or ID tokens for app navigation.** Queries and paths hit HTTP origins and risk entering logs; **fragments omit request-targets and standard `Referer` headers yet stay visible to browsers, JavaScript, and history**. Code Flow carries **short-lived, single-use authorization codes** in callback URLs, requiring **PKCE S256, `state`/issuer/client/redirect binding, prompt handling, and URL cleanup**. `history.replaceState`, `location.replace`, `Referrer-Policy: no-referrer`, and `Cache-Control: no-store` cut exposure without erasing all traces or revoking leaked credentials; Back/bfcache/analytics/third-party scripts pose separate limits. **BFF + `HttpOnly` `Secure` `SameSite` cookies** keep raw ATs/RTs out of browsers while still requiring CSRF/XSS/session controls. Complete protection combines **URL hygiene + log redaction + token lifecycle/revocation + RS audience/scope/ACLs + real-browser testing**.
