# SameSite Strict, Lax, None, and login journeys

> **Chapter:** Sessions and cookies  
> **Focus:** Choosing and verifying `SameSite=Strict`, `SameSite=Lax`, and `SameSite=None` for **authenticated session cookies** across opening the login page, form login, OAuth2/OIDC redirects, returning from an Identity Provider (IdP), SPA API calls, and logout.  
> **Technical scope:** Spring Security Servlet (`HttpSecurity`/`HttpSession`), Reactive WebFlux (`ServerHttpSecurity`/`WebSession`), Spring Boot/Spring Session, browsers, CORS, CSRF, and HTTPS.

In the `SPRING_SECURITY_HTTP_PROTECTION` module, learners configure HTTP and browser defense layers: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. The module covers both Servlet and Reactive, emphasizing web attack testing and diagnosing security conflicts in deployment. This lesson answers a practical question: **why can enabling `SameSite=Strict` cause users logging in via OAuth2 to "lose their session," while `SameSite=None` makes the flow work yet widens the CSRF surface?**

The goal is choosing a cookie policy **based on real requests and browser journeys**, not picking the "strictest" value on paper while ignoring the login journey.

## 1. SameSite is a browser cookie-sending policy, not session authorization

When the backend sends:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-SESSION=opaque-demo-a; Path=/; Secure; HttpOnly; SameSite=Lax
```

the browser stores the cookie along with its **scope** and **policy**. When a request occurs, the browser decides whether to send `Cookie: __Host-SESSION=...`. The server **does not receive `SameSite=Lax` back in the request header**.

```mermaid
flowchart TD
    A["Request triggered in browser"] --> B{"Cookie unexpired + Domain/Path/Secure match?"}
    B -- "No" --> X["Do not send cookie"]
    B -- "Yes" --> C{"Same-site or cross-site context?"}
    C -- "Same-site" --> D["SameSite does not block cookie"]
    C -- "Cross-site" --> E{"Strict / Lax / None?"}
    E -- "Strict" --> X
    E -- "Lax" --> F{"Top-level navigation + safe method?"}
    F -- "True" --> D
    F -- "False" --> X
    E -- "None + Secure" --> D
    D --> G["Request sends cookie; server checks session/CSRF/authorization"]
```

This diagram is the **primary model** and does not depict every anti-tracking policy or browser exception. Even when SameSite allows sending, a cookie can still be withheld due to `Domain`/`Path`, `Secure`, expiration, browser privacy settings, third-party cookie restrictions, or the user clearing cookies.

### 1.1. Four layers that must not be conflated

| Layer | Question it answers | What it does not solve |
| --- | --- | --- |
| **SameSite** | In the browser's site context, should the cookie be attached to the request? | Does not authenticate users, guarantee a trusted origin, or replace CSRF tokens. |
| **CORS** | Is JavaScript on **another origin** permitted to read the response and issue credentialed requests? | Does not solely decide whether the browser sends cookies; does not replace session management. |
| **CSRF protection** | Is a state-changing request proven to originate from a legitimate flow? | Does not replace Authentication/Authorization; does not fix wrong cookie scopes. |
| **Spring Security session** | Which `SecurityContext` does the cookie ID map to, is the session valid, and does it have sufficient privileges? | Does not directly control the `SameSite` policy emitted by the container/resolver. |

`Secure` restricts cookies to secure connections per browser policy, `HttpOnly` blocks JavaScript from reading cookies, and session fixation protection **rotates the session ID after login**. They complement SameSite yet remain independent controls.

## 2. First distinguish same-site from same-origin

**Origin** consists of **scheme + hostname + port**. For instance, `https://app.example.test` and `https://api.example.test` are **different origins** even under the same company; `https://app.example.test:8443` is also a different origin from the same host on the default port.

**Site** in modern SameSite cookies is typically computed from **scheme + registrable domain (eTLD+1)** per the Public Suffix List. Ports usually do not make two URLs cross-site, whereas **different schemes** can create *schemeful cross-site* contexts.

| Open page | Request target | Same origin? | Same site? (normally) |
| --- | --- | --- | --- |
| `https://shop.example.test` | `https://shop.example.test/cart` | Yes | Yes |
| `https://shop.example.test` | `https://api.example.test/me` | **No** | **Yes** |
| `https://shop.example.test:443` | `https://shop.example.test:8443/me` | No | Yes |
| `https://shop.example.test` | `http://shop.example.test/me` | No | **No**, due to schemeful site |
| `https://shop.example.test` | `https://login.identity.test/callback` | No | No |
| `https://idp.identity.test` | `https://shop.example.test/login/oauth2/code/demo` | No | No |

Domain names are **examples**; when testing with `localhost`, IP addresses, custom public suffixes, or older browsers, site calculation may differ. Never assume **every subdomain is safe** merely because it is same-site: if `blog.example.test` is compromised, it can trigger **same-site, cross-origin** requests to `shop.example.test` that SameSite will not block.

### 2.1. Three easy-to-confuse scenarios

1. SPA `app.example.test` calls API `api.example.test`: **cross-origin**, so CORS/`fetch credentials` are still required, yet **same-site**, so `SameSite=Lax` or `Strict` does not block the cookie merely for having a different hostname.
2. IdP `login.identity.test` redirects the browser back to `shop.example.test`: **cross-site**, even though it is a legitimate OAuth2/OIDC redirect.
3. Browser on `https://shop.example.test` navigates to `http://shop.example.test`: the hostname is unchanged, yet **schemeful same-site** can treat this as cross-site; `Secure` also prevents the session cookie from being sent over HTTP.

**SameSite is not a list of trusted origins.** When you need to verify the origin of sensitive requests, enforce CSRF tokens, validate `Origin`/`Referer` or `Sec-Fetch-Site` per policy, and enforce server-side authorization.

## 3. Strict, Lax, None behavior matrix

| Browser request from another site | `Strict` | Explicit `Lax` | `None; Secure` |
| --- | --- | --- | --- |
| User clicks a link, **top-level GET navigation** to app | **Not sent** | **Sent** if scope matches | **May be sent** |
| IdP redirects browser via **top-level GET** to app callback | **Not sent** | **Sent** if scope matches | **May be sent** |
| IdP returns auto-submitting HTML form, **top-level POST** to callback | **Not sent** | **Not sent** normally | **May be sent** |
| Another website auto-submits **top-level POST** to app | **Not sent** | **Not sent** normally | **May be sent** |
| Another website embeds app in an **iframe** | **Not sent** | **Not sent** | **May be sent**, subject to third-party policy |
| Another website calls app via `fetch`/XHR | **Not sent** | **Not sent** | **May be sent**, also subject to credentials/CORS/browser policy |
| Ordinary same-site request, matching cookie scope | Sent | Sent | Sent |

**"May be sent" is not "guaranteed to be sent."** `SameSite=None` requires `Secure` and HTTPS; third-party cookie blocking, cookie partitioning, browsers, or extensions can still block it. `HttpOnly` does not affect automatic browser cookie sending.

### 3.1. Strict — tight, yet affects journeys arriving from outside

`SameSite=Strict` permits sending the cookie only in same-site contexts. A logged-in user clicks a link on another website to `/orders`: **the very first GET request may omit the session cookie**. The app treats them as unauthenticated and redirects to login; the UX can look like a lost session even though the browser still holds the cookie.

In particular, **OAuth2/OIDC returning from a cross-site IdP via GET** can also lose the session cookie the framework uses to correlate the authorization request/`state`. Thus `Strict` is not a sensible default for **every cookie participating in cross-site login redirects**.

### 3.2. Lax — supports many normal login redirect flows

`SameSite=Lax` sends cookies on same-site requests and **cross-site top-level navigations using safe methods**, typically GET. Therefore it supports:

- Users clicking links in emails or external websites to open the app via GET.
- IdPs redirecting the browser back to the app via a **GET callback** in standard OAuth2 authorization code flows.
- Form login submitting a POST from the application's own **same-site** login page.

`Lax` **does not** attach cookies to an ordinary cross-site form POST or cross-site iframe. Nor does it **protect side-effecting GETs**: if `GET /delete?id=...` mutates data, a cross-site link can trigger a cookie-bearing request. **GETs must be safe/side-effect-free**; keep CSRF protection on unsafe methods.

### 3.3. None — needed for certain embedded journeys or cross-site POSTs

`SameSite=None` permits cookies in both same-site and cross-site contexts **subject to browser policy**. It **must be paired with `Secure`**; a `SameSite=None` cookie lacking `Secure` is rejected by many modern browsers.

Cases that may warrant considering `None`:

- IdP returns a **`response_mode=form_post`** callback via **cross-site** form POST and the RP must read the prior session at callback.
- Application embedded in an iframe on a **different-site** website if authentication genuinely relies on cookies inside the iframe.
- **Cross-site** SPA and backend using cookie authentication with `fetch(..., {credentials:"include"})`.

Do not switch all session cookies to `None` just to dodge CORS errors or "login loops": widening cookie transmission also widens the CSRF surface. Prefer **top-level OAuth2 GET redirects or first-party architectures** when requirements allow, rather than forcing every browser to accept third-party cookies.

### 3.4. Omitting SameSite is not equivalent to explicit Lax

Some browsers apply `Lax` by default when the header **omits `SameSite`**. Some also have a temporary "Lax-allowing-unsafe" mode: a newly set cookie **under roughly two minutes old** may be sent on **top-level cross-site POSTs**. **That exception does not apply to an explicit `SameSite=Lax` cookie under standard rules.**

Never rely on that timing grace period to build OAuth `form_post`, SSO, or CSRF policies. It is inconsistent across browsers/versions and subject to change. Specify `SameSite` **explicitly**, then test the real journey.

## 4. Journey A — same-site form login in the application

Consider a web app using session cookie `__Host-SESSION` and Spring Security form login:

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Spring Security
    participant M as Session store
    B->>S: GET /account (unauthenticated)
    S-->>B: 302 /login
    B->>S: GET /login
    S->>M: Save CSRF token, may create session A
    S-->>B: Login form + cookie SESSION=A
    B->>S: POST /login + cookie A + CSRF + credentials
    S->>S: Verify CSRF and authenticate
    S->>M: Session fixation protection, A -> B
    S-->>B: 302 /account + cookie B
    B->>S: GET /account + cookie B
    S-->>B: 200 with user privileges
```

`POST /login` is typically **same-site** because the form loads from the application's own login page. **Strict, Lax, and None** can all send cookies on a same-site POST if cookie scope/HTTPS are valid; the primary difference emerges when the browser **arrives from another site**.

**Do not confuse `permitAll()` with skipping CSRF.** Spring Security can allow anonymous access to `/login` while still requiring a valid CSRF token on POST login. That is the defense against **login CSRF**, where an attacker tries to log the victim into an attacker-controlled account.

### 4.1. When links from email, blogs, or external apps lead to `/account`

With `Strict`, the first GET from another site may lack the cookie even if the user is logged in. With `Lax`, top-level GETs are allowed to carry the cookie and the page recognizes the user immediately.

**Never "fix" UX by turning GET into POST**: `Lax` will not send cookies on cross-site POSTs, and GETs must never cause side effects. It is better to keep `Lax` on cookies serving ordinary navigation journeys, or design a public landing page followed by an explicit same-site interaction before entering sensitive pages.

### 4.2. Raw HTTP example following the journey

```http
# 1. Browser received the cookie via GET /login.
HTTP/1.1 200 OK
Set-Cookie: __Host-SESSION=guest-a; Path=/; Secure; HttpOnly; SameSite=Lax

# 2. Same-site form sends cookie and token.
POST /login HTTP/1.1
Host: app.example.test
Cookie: __Host-SESSION=guest-a
Content-Type: application/x-www-form-urlencoded

username=alice&password=example-only&_csrf=csrf-token-placeholder

# 3. Login succeeds, session ID is rotated.
HTTP/1.1 302 Found
Set-Cookie: __Host-SESSION=auth-b; Path=/; Secure; HttpOnly; SameSite=Lax
Location: /account
```

This is **illustrative**, not real session/password/CSRF values. Form responses, cookie names, and redirects depend on configuration. Critical test: **old ID A no longer carries B's `Authentication`** when tested from an independent client. `SameSite` does not perform rotation; Spring Security and the session store must do that.

## 5. Journey B — OAuth2/OIDC authorization code and GET callback

With `oauth2Login`, the application redirects the browser to a cross-site Identity Provider. In common configurations, **the authorization request/`state`** is stored in the session (for example, `HttpSessionOAuth2AuthorizationRequestRepository` on Servlet or `WebSessionOAuth2ServerAuthorizationRequestRepository` on Reactive). When the IdP redirects the browser back to the callback, Spring Security must retrieve that stored request to verify `state` and complete the code exchange.

```mermaid
sequenceDiagram
    participant B as Browser
    participant RP as Relying Party: app.example.test
    participant IdP as Identity Provider: login.identity.test
    B->>RP: GET /oauth2/authorization/demo
    RP->>RP: Generate state + save authorization request in session A
    RP-->>B: 302 https://login.identity.test/authorize?...state=...
    B->>IdP: GET /authorize (IdP page)
    IdP-->>B: Login/consent then 302 RP callback
    B->>RP: GET /login/oauth2/code/demo?code=...&state=...
    Note over RP: Cross-site top-level GET; Lax usually sends cookie A
    RP->>RP: Load stored auth request + verify state/PKCE/nonce
    RP->>RP: Authenticate + session fixation protection
    RP-->>B: Redirect to logged-in page, new session cookie B
```

**Default paths in Spring Security** with standard client registrations:

- Servlet: initiates at `/oauth2/authorization/{registrationId}`, callback `/login/oauth2/code/{registrationId}`.
- Reactive: similar convention with `ServerHttpSecurity.oauth2Login`, subject to authorization request resolver and authentication matcher configuration.

In both stacks, **do not assume custom redirect targets automatically match `ClientRegistration.redirectUri`**. Changing the callback path requires updating both Spring Security configuration and the redirect URI registered at the IdP.

### 5.1. Strict can lose the authorization request

When the browser leaves the IdP to hit the **cross-site GET callback** on the RP:

- `SameSite=Strict`: the RP's session cookie **is withheld on the callback request** under standard Strict rules.
- If the authorization request is stored in `HttpSession`/`WebSession` at the RP, the server may **fail to locate session A or the matching `state`**.
- Spring Security can terminate the flow with `authorization_request_not_found`, `invalid_state`, a login redirect, or another OAuth2 error depending on version/configuration.

**Never "fix" this by removing `state`/`nonce` or PKCE checks.** Those defend against login CSRF, code injection, and correlation attacks. Choose a cookie policy **compatible with the callback** or design a verified, secure state storage/correlation mechanism.

### 5.2. Under what conditions does Lax work with GET callbacks?

During a **top-level browser navigation** from IdP back to RP via GET, explicit `SameSite=Lax` permits sending the RP session cookie. This makes `Lax` a pragmatic choice for many apps using the default OAuth2/OIDC authorization code flow.

Still verify:

- Is the callback actually a **top-level GET**, or does the IdP use `response_mode=form_post`?
- Is the browser inside an **iframe/popup** or a top-level tab? Cross-site iframes **do not** receive `Lax` cookies under the same rule.
- Do the cookie's `Domain`/`Path` cover the callback path?
- Did the browser receive `Set-Cookie` at the initial `/oauth2/authorization/*` step?
- Does the HTTPS/TLS proxy emit `Secure` cookies and match the callback URL scheme/host?
- Does the session store retain the authorization request long enough, and does the cluster share that state?

**Do not default to `SameSite=None` just to use `oauth2Login`** if the real callback journey is a top-level GET and `Lax` cookies suffice.

## 6. Journey C — `response_mode=form_post` and cross-site POST callbacks

The OAuth 2.0 Form Post Response Mode specifies that the IdP returns an HTML page containing an auto-submitting **HTTP POST** form to the application's `redirect_uri`. This is a **cross-site POST request** if the IdP and RP belong to different sites.

```mermaid
sequenceDiagram
    participant B as Browser
    participant RP as App / Relying Party
    participant IdP as Identity Provider
    B->>RP: GET /oauth2/authorization/demo
    RP->>RP: Save state and request into session A
    RP-->>B: 302 to IdP
    B->>IdP: Login / consent
    IdP-->>B: HTML form action=https://app.example.test/callback method=POST
    B->>RP: POST /callback, form code + state
    Note over RP: Cross-site POST: Lax/Strict withhold cookie A
    RP->>RP: Needs safe correlation and compatible POST callback config
```

| Session cookie before going to IdP | Does the cookie reach RP on POST callback? | Risk/impact |
| --- | --- | --- |
| `SameSite=Strict` | **No**, if cross-site. | Session A absent; hard to recover session-stored state/request. |
| Explicit `SameSite=Lax` | **No**, for ordinary cross-site POSTs. | Session A absent; authentication correlation may fail. |
| `SameSite=None; Secure` | **Possibly**, if browser/policy/scope allow. | Can recover request/state; CSRF surface must be controlled. |
| `SameSite` omitted | **Unpredictable** across browsers/cookie ages. | Must not build SSO on top of the "newly set" Lax-by-default exception. |

### 6.1. SameSite is necessary, not sufficient, for `form_post`

Even with `None; Secure` and the browser sending session A, **Spring Security must actually support processing the POST callback** in the deployed configuration:

1. The authentication processing URL/matcher must accept **HTTP POST** and `application/x-www-form-urlencoded`.
2. The application's CSRF layer normally blocks POSTs lacking **the RP's CSRF token**; the IdP callback carries `state` rather than a standard form `_csrf` token. You need a policy **strictly scoped to the designed auth protocol callback endpoint**, never disabling CSRF app-wide.
3. OAuth2/OIDC-level protections must still verify **`state`, nonce (if OIDC requires), PKCE, redirect URI, issuer/audience, and token signatures** per protocol.
4. The path must be tested end-to-end with a real IdP, real browser, gateway, and session store.

**Do not treat setting `SameSite=None` as a complete fix for `response_mode=form_post`.** Default Spring Security `oauth2Login` is primarily exercised with **GET** authorization code callbacks; if deploying `form_post`, verify your exact version, filter/request matchers, and CSRF integration. Never swap the callback method while dropping anti-forgery checks.

### 6.2. Architectural options when the IdP mandates POST

- Check whether the IdP supports a **top-level GET query callback** for authorization code flow; if so, `Lax` is usually simpler.
- If `form_post` is mandatory, consider `SameSite=None; Secure` **strictly for the cookie/session truly needed for correlation**, while retaining all other auth/CSRF layers. Never create a guessable "state" cookie just to dodge POST issues.
- If building **session-cookie-independent correlation storage**, use sufficiently random state/nonce values, proper browser/request binding, short TTLs, one-time consumption, and threat review. `state` is an anti-forgery parameter, not a waiver of security rules.
- Account for third-party cookie blocking and browser iframe restrictions rather than assuming `None` always works.

### 6.3. SAML2 POST Binding shares similar challenges

In Spring Security SAML2 applications, an Identity Provider may deliver the **SAMLResponse** to the assertion consumer service via a **cross-site form POST**. `Strict`/`Lax` RP session cookies may be omitted on that POST. Verify SAML request correlation, `InResponseTo`, signatures, timestamps, audience, recipient, and **library-supported** CSRF exemptions — never disable CSRF broadly or accept unverified assertions.

This is why every SSO architecture must **diagram the exact HTTP method of the callback**, rather than saying vaguely "IdP redirects back to app."

## 7. Journey D — user arrives from an external link, logs in, returns to saved request

A common website flow:

```text
Email / search engine / partner website
    -> GET https://app.example.test/orders/123
    -> (if needed) GET /login
    -> POST /login
    -> 302 back to /orders/123
```

### 7.1. When using Strict

If the user already has session B, **the initial GET from the external site** typically lacks the `Strict` cookie. Spring Security may treat the request as anonymous, store **a new saved request** or start another anonymous session, and redirect to login. Consequences can include:

- The user **is forced to log in again even though an existing session remains in the browser**.
- Multiple sessions/cookies with unstable redirects if path/host config is off.
- Saved requests or cart/locale from the old session failing to load on first visit.
- Redirect behavior depends on the browser and where navigation started; never assume an internal redirect after a cross-site navigation immediately makes all `Strict` cookies start getting sent.

The solution is not necessarily downgrading every cookie to `None`. For apps regularly receiving external links, **`Lax` is a pragmatic starting point**. If policy demands `Strict` for a highly sensitive cookie, design an explicit same-site transition step after landing, test real UX/browsers, and never use side-effecting GETs.

### 7.2. Saved requests and open redirects

Spring Security Servlet uses `HttpSessionRequestCache`/`SavedRequestAwareAuthenticationSuccessHandler`; Reactive uses `WebSessionServerRequestCache` and its corresponding success handlers. They return users to valid resources after authentication.

**Never read `returnUrl` from a query parameter and send `302 Location` to an arbitrary URL.** That creates an open redirect risk. Saved requests are also not a reason to automatically replay **order-placement or funds-transfer POSTs** after login: sensitive actions must be submitted deliberately by the user after obtaining a valid session and CSRF token.

### 7.3. Do not confuse "cookie not sent" with "cookie deleted"

A browser may still hold a `Strict` cookie yet **withhold it from a specific cross-site request**. If a callback request arrives without a session, do not jump to concluding logout/TTL erased the session. Check:

1. Does the cookie still exist in browser storage?
2. Is the request a top-level GET, POST, iframe, or XHR?
3. Do `SameSite`/`Secure`/`Domain`/`Path` match?
4. Does the session store hold state for that ID?

This distinction prevents "fixing" a cookie problem by disabling session fixation protection or extending TTL indefinitely.

## 8. Journey E — SPAs, APIs, and iframes

### 8.1. Same-site but cross-origin SPA and API

Suppose an SPA at `https://app.example.test` calls `https://api.example.test`. They have different **origins**, yet are normally **same-site**. Neither `SameSite=Lax` nor `Strict` blocks the cookie for being cross-origin alone.

```javascript
const response = await fetch("https://api.example.test/account", {
  credentials: "include",
  headers: { "Accept": "application/json" }
});
if (!response.ok) throw new Error("Request rejected");
```

You still need:

- The cookie must be **set by the API or scoped via `Domain`/`Path`** to cover `api.example.test`. A host-only cookie set by `app.example.test` is **not** sent to `api.example.test`.
- `credentials: "include"` on **cross-origin** fetches, and server CORS allowing only trusted origins such as `https://app.example.test`.
- `Access-Control-Allow-Credentials: true` and an exact `Access-Control-Allow-Origin` origin — never `*` on credentialed requests.
- Preflight `OPTIONS` handled before requiring authentication, where applicable.
- JSON POST/PUT/PATCH/DELETE using cookie auth still requires a **CSRF token**, per your repository/handler.

**Do not conclude "CORS failed so enable SameSite=None."** CORS governs cross-origin response sharing; SameSite governs site-based cookie attachment.

### 8.2. Cross-site SPA and API

Suppose an SPA at `https://portal.other.test` calls `https://api.example.test`. This is a **cross-site XHR/fetch**, not a top-level navigation. `SameSite=Strict/Lax` withholds the session cookie on this call. Cookie auth here may require `SameSite=None; Secure` along with CORS/CSRF and browser settings allowing third-party cookies.

However, many browsers block third-party cookies in various modes, so `None` **does not guarantee** success. Alternatives worth considering: host frontend and API under the same site, use a reverse proxy/BFF holding first-party sessions, or adopt an OAuth2/OIDC architecture with a proper token lifecycle. Never stash refresh tokens recklessly in JS-accessible storage just to avoid cookies.

### 8.3. Applications embedded in cross-site iframes

If `https://app.example.test` is embedded inside `https://partner.other.test`, navigations inside the iframe are generally **not top-level navigations**. `Lax` cookies are not sent as they would be on top-level GET callbacks; `None; Secure` may be needed, though third-party cookie blocking remains an obstacle.

`Partitioned`/CHIPS cookies can help **some** embedded cases in supporting browsers, yet sessions are partitioned per top-level site and not shared across embedding websites. `Partitioned` **does not replace `SameSite=None` or CSRF**, and does not fit every SSO workflow.

If the app does not need framing, instead of relaxing cookie policy, use `Content-Security-Policy: frame-ancestors` to restrict which origins may embed it. Browser policies and CSP address different attack classes.

## 9. SameSite complements CSRF, it is not a replacement

**CSRF** abuses automatic browser cookie attachment. SameSite reduces which cross-site requests attach cookies, yet does not replace tokens or authorization.

| Scenario | Why SameSite alone is insufficient | Complementary defense layer |
| --- | --- | --- |
| Cross-site **GET** mutating data | `Lax` can send cookies on top-level GETs. | Keep GETs side-effect-free; confirm actions via POST + CSRF. |
| Untrusted subdomain on the same site | Requests are **same-site** despite differing origins, and may carry cookies. | CSRF tokens, Origin/Fetch Metadata checks, host isolation, authorization. |
| App uses `SameSite=None` for callbacks/iframes | Browser may send cookies on cross-site POSTs. | Require protection on unsafe requests; keep protocol callback exemptions narrow. |
| Login CSRF | Attacker may try to force login into another account. | CSRF on `POST /login` and proper session fixation/redirect flows. |
| Same-origin XSS | Malicious script runs on the valid origin; SameSite does not block it. | Output encoding, CSP, frontend hardening, limiting scripts. |
| Legacy browser or permissive Lax-by-default mode | Cookie behavior can differ from explicit `Lax`. | Browser-independent CSRF token/Origin policy. |

In Spring Security Servlet and Reactive, **CSRF is enabled by default** for unsafe requests. Cookie-based form login still requires a valid token. Never call `csrf().disable()` merely to make `form_post`, CORS, or OAuth2 callbacks "work."

### 9.1. Origin, Referer, and Fetch Metadata

You can add supplementary checks:

- `Origin`: when present, compare against a trusted-origin allowlist for unsafe requests.
- `Referer`: constrained fallback; avoid logging sensitive URL values.
- `Sec-Fetch-Site`: modern browsers may send `same-origin`, `same-site`, `cross-site`, or `none`. This is a **defense-in-depth signal**, not a header sent by every client.
- `Sec-Fetch-Mode`, `Sec-Fetch-Dest`, and HTTP method: help classify top-level navigation/iframe/XHR.

Do not blindly block **every** `Sec-Fetch-Site: cross-site` request: OAuth2/OIDC GET callbacks, SAML POSTs, or server-to-server webhooks/APIs have distinct policies. Deny by default on **ordinary state-changing endpoints**, and carve out verified protocol exceptions with proper state/signature validation.

### 9.2. Never use SameSite to make access-control decisions

The server never receives the `SameSite` attribute in the `Cookie` header. Moreover, an attacker can use a non-browser HTTP client and attach `Cookie` manually. Therefore:

- Spring Security **must always validate the session ID and authorize every request**.
- For cookie-backed unsafe requests, **CSRF** must still be enforced on the appropriate endpoints.
- The session ID must rotate on login if a valid anonymous session existed beforehand; the old ID must never inherit new privileges.
- Logout must revoke server-side `SecurityContext`/session state per policy; deleting browser cookies alone is not enough.

## 10. Decision table by login journey

| Journey to support | Starting value for session cookie | Mandatory conditions and tests |
| --- | --- | --- |
| Standard same-site form login, links from email/search | **`Lax`** | External GET retains session; same-site POST login checks CSRF; A→B rotation. |
| High-sensitivity app never needing external links to preserve login | `Strict` **with caution** | Test deep links, initial navigation UX, logout/login UX, and OAuth callbacks. |
| OAuth2/OIDC code flow, **top-level GET callback** | Usually **`Lax`** | `state`/nonce/PKCE, session request state, callback HTTPS, real browser. |
| OAuth2/OIDC `form_post` **cross-site POST callback** | May need **`None; Secure`** | POST processing + correlation, narrow CSRF exemption, IdP browser E2E. |
| Cross-site SAML2 POST Binding callback | May need **`None; Secure`** | SAML validation/signature, relay state, ACS matcher, CSRF protocol integration. |
| Cross-**origin** but same-**site** SPA + API | `Lax` or `Strict` may suffice | CORS credentials, cookie host/scope, CSRF, preflight. |
| Cross-**site** SPA + API using cookie auth | Usually needs `None; Secure` if keeping this model | CORS + CSRF, browser third-party cookie limits, BFF alternative. |
| App embedded inside another site's iframe | May need `None; Secure`/`Partitioned` depending on design | CSP frame-ancestors, third-party cookie policy, auth/CSRF. |
| JSON API using strictly `Authorization` bearer tokens, no cookie auth | SameSite **is not the primary control** | Token storage/lifecycle, CORS, XSS, resource authorization. |

**There is no single "best value" for every cookie.** Choose the strictest value **that still supports the login flows actually required**, and test success paths, failure paths, and CSRF risks. Different cookies have different purposes: session cookies, CSRF cookies, OAuth state/correlation cookies, and remember-me cookies may require distinct policies, yet never widen the session credential's scope more than necessary.

## 11. Servlet configuration with Spring Boot and `HttpSecurity`

For Spring MVC apps on the **Servlet stack**, Spring Boot supports `server.servlet.session.cookie.same-site` to configure SameSite on **session cookies** emitted by compatible container/session infrastructure.

### 11.1. Starting with `Lax` for form login and OAuth2 GET

```yaml
# application.yml — example for production HTTPS.
server:
  servlet:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

**Explanation:**

- `same-site: lax`: preserves cookies on external top-level GETs, including standard OAuth2/OIDC GET callbacks.
- `secure: true`: browsers withhold session cookies over plain HTTP; requires HTTPS for real web apps.
- `http-only: true`: JavaScript cannot read the session ID; browsers still send the cookie automatically.
- `name: __Host-SESSION` + `path: /`: the `__Host-` prefix requires HTTPS, `Secure`, `Path=/`, and **no `Domain`**. If a `Domain` is required for multi-subdomain systems, adjust the design/cookie name; never combine `Domain` with `__Host-`.
- `timeout: 30m` is the **server-side session idle timeout**, not cookie `Max-Age`.

With this configuration, the session cookie aligns with browser flows:

```http
HTTP/1.1 302 Found
Set-Cookie: __Host-SESSION=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Location: /login
```

**Do not mechanically predict headers from YAML alone:** the Servlet container, Spring Session, gateway, or reverse proxy can alter cookie emission; different Spring Boot versions support different container sets. Inspect the **actual `Set-Cookie` reaching the browser**.

### 11.2. Servlet SecurityFilterChain configuration

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletLoginSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .oauth2Login(Customizer.withDefaults())
            .sessionManagement(session -> session
                .sessionFixation(fixation -> fixation.changeSessionId()))
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

This is an **integration example** showing both login modes. Running `oauth2Login` requires a `ClientRegistrationRepository`, client registration/redirect URI, OAuth2 Client dependencies, and a real/mock IdP; this `SecurityFilterChain` snippet alone does not configure the whole protocol. If the app only uses form login, omit `oauth2Login(...)`.

**Division of responsibilities:**

- `HttpSecurity.formLogin`/`oauth2Login`: orchestrates authentication.
- `sessionManagement().sessionFixation()`: rotates the session ID when a valid session A existed pre-login. On Servlet 3.1+ the default is typically `changeSessionId()`.
- `csrf(...)`: protects unsafe requests, including form login POSTs per matcher.
- `server.servlet.session.cookie.*` or the cookie serializer: the **cookie policy** observed by the browser.

Do not look for a `SameSite` property inside `HttpSecurity.sessionManagement().sessionFixation()` because they belong to **two different layers**.

### 11.3. If the callback requires `SameSite=None`

If the IdP mandates **cross-site POST `form_post`**, after verifying the framework actually handles the POST callback and safe CSRF/state integration, the session cookie may require:

```yaml
# Alternative example ONLY when architecture requires cross-site POST callbacks.
server:
  servlet:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: "none"
```

This is a **policy for the session cookie globally**, not automatically restricted to `None` solely on the callback endpoint. That means the session cookie can be sent in other cross-site situations, so test CSRF, Origin/Fetch Metadata, and third-party cookie blocking thoroughly. If only a single SSO-specific cookie needs `None`, consider separating session and correlation cookies at the protocol layer rather than assuming one YAML setting splits policy by path.

### 11.4. Non-session cookies: `CookieSameSiteSupplier`

Spring Boot Servlet provides `CookieSameSiteSupplier` for certain **other cookies** emitted by the application via `HttpServletResponse`. For instance, applying `Lax` only to an app cookie named `UI_PREF` without accidentally altering `XSRF-TOKEN` or session cookies:

```java
import org.springframework.boot.web.server.servlet.CookieSameSiteSupplier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class OtherCookieSameSiteConfig {

    @Bean
    CookieSameSiteSupplier uiPreferenceCookieSameSite() {
        return CookieSameSiteSupplier.ofLax()
            .whenHasNameMatching("UI_PREF");
    }
}
```

**Version note:** `CookieSameSiteSupplier`'s API/package can change across Spring Boot major versions; the example above reflects the current Spring Boot reference. Check your application's Javadoc/BOM before copying. It does not replace **session cookie** configuration via `server.servlet.session.cookie.same-site` or Spring Session serializers.

## 12. Spring Session Servlet: `DefaultCookieSerializer`

When using Spring Session Redis/JDBC, session cookies may be emitted by `DefaultCookieSerializer` instead of the Servlet container's built-in mechanism. Example bean to control SameSite and flags directly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
class ServletSessionCookieConfig {

    @Bean
    CookieSerializer cookieSerializer() {
        var cookie = new DefaultCookieSerializer();
        cookie.setCookieName("__Host-SESSION");
        cookie.setCookiePath("/");
        cookie.setUseSecureCookie(true);
        cookie.setUseHttpOnlyCookie(true);
        cookie.setSameSite("Lax");
        // Do not call cookie.setDomainName(...): __Host- must be host-only.
        return cookie;
    }
}
```

If the system genuinely uses `form_post`, you can evaluate `cookie.setSameSite("None")` under HTTPS, **but never fix it by permitting arbitrary callback POSTs without checking `state`**. With a custom `DefaultCookieSerializer`, verify whether it overrides Spring Boot properties so two mechanisms do not emit same-named cookies with conflicting scopes.

### 12.1. Do not confuse cookie policy with the session repository

`DefaultCookieSerializer` governs how cookies are written/read; `SessionRepository`/Redis governs state, TTL, and ID mappings. On login, the ID typically rotates to prevent fixation; **the old ID must not hold privileges of the new session**. Having the right `SameSite` does not guarantee logout/invalidation/Redis mapping are right.

If the app runs across multiple nodes, test login callbacks through the load balancer and session store. A callback request that **actually sends the cookie** yet fails to find `state` on the server may be caused by session replication/TTL rather than `SameSite`. Never flip `Lax` → `None` just because you see `authorization_request_not_found` when the cookie was in fact transmitted.

## 13. Reactive WebFlux configuration: `WebSessionIdResolver`

WebFlux apps use `WebSession` and `ServerHttpSecurity`, not Servlet's `HttpSession`/`HttpSecurity`. `WebSession` cookies are handled by `WebSessionIdResolver`; `CookieWebSessionIdResolver` is the cookie-based implementation.

### 13.1. Spring Boot Reactive properties

On Spring Boot lines supporting `server.reactive.session.cookie.*`:

```yaml
server:
  reactive:
    session:
      cookie:
        name: __Host-SESSION
        path: /
        secure: true
        http-only: true
        same-site: lax
      timeout: 30m
```

This is a **Reactive** configuration, not `server.servlet.session.cookie.*`. Check Spring Boot version/property metadata, `WebSessionIdResolver`, and registered beans. If an app has both MVC and WebFlux on the classpath, verify the actual running web application type.

### 13.2. Configuring `CookieWebSessionIdResolver` in Java

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class ReactiveSessionCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("__Host-SESSION");
        resolver.addCookieInitializer(builder -> builder
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax"));
        return resolver;
    }
}
```

Depending on policy, swap `.sameSite("Lax")` for `.sameSite("Strict")` or `.sameSite("None")`, **but only when the request flow justifies it**. Never use `None` over HTTP: the cookie must carry `Secure` and be sent by the browser over HTTPS.

Pick **one primary configuration source** (Boot properties or a custom resolver bean), and verify behavior when Spring Session Reactive is also involved. `__Host-SESSION` is part of the cookie name; keep `Path=/`, `Secure`, and **no `Domain`**.

### 13.3. Reactive SecurityWebFilterChain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveLoginSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .oauth2Login(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .build();
    }
}
```

As in Servlet, `oauth2Login` requires client registrations and an IdP; omit it if not using OAuth2. `ServerHttpSecurity` has no Servlet `sessionManagement().sessionFixation()` DSL. When form login saves context into `WebSessionServerSecurityContextRepository`, the repository rotates the ID upon saving `SecurityContext`; customizing `ServerSecurityContextRepository` requires re-testing session fixation.

**SameSite is still enforced by the browser**: unit tests/`WebTestClient` can inspect cookie headers, yet do not automatically simulate browser policy across top-level navigations and cross-site POSTs. Do not treat `WebTestClient` sending a cookie successfully as proof that browsers will send a `Lax` cookie on an OAuth2 `form_post`.

## 14. `SameSite=None` failures when cookies or proxies are misconfigured

### 14.1. None missing Secure

```http
# REJECTED by many modern browsers:
Set-Cookie: SESSION=a; Path=/; HttpOnly; SameSite=None

# NECESSARY CONDITION (still insufficient if browser blocks third-party cookies):
Set-Cookie: SESSION=b; Path=/; Secure; HttpOnly; SameSite=None
```

If an app sits behind an HTTPS proxy while the backend only sees HTTP, the cookie can lack `Secure` unless configured. Explicitly set `Secure=true` in production and configure trusted forwarded headers. Never blindly trust `X-Forwarded-Proto` from Internet clients.

### 14.2. Cookie Domain/Path fails to cover the callback

Even when `Lax` permits top-level GET callbacks, a browser **will not send** a `Path=/app` cookie to `/login/oauth2/code/demo`. A host-only cookie set by `auth.example.test` will not be sent to `app.example.test` either. Changing the callback host/path requires reviewing cookie scope, `ClientRegistration.redirectUri`, and the reverse proxy.

When choosing the `__Host-` prefix, browsers accept only cookies with `Secure`, `Path=/`, and **no `Domain`; the advantage is reducing the risk of subdomains overwriting authentication cookies**. Never add `Domain=example.test` to `__Host-SESSION` for "shared subdomain" SSO.

### 14.3. Cookie appears in response yet browser does not store/send it

Check in Developer Tools:

- Does the `Set-Cookie` response have `SameSite=None; Secure`, and the right hostname/path?
- Does the browser warn about a **blocked/rejected cookie** due to missing `Secure`, prefix rules, third-party policy, or privacy settings?
- Is the callback a top-level GET or a POST/iframe? Are there intermediate redirects?
- Are there duplicate cookies with the same name and different `Path`/`Domain` causing ID confusion?
- Does the server hold the `SecurityContext` and session store record after the browser sends the cookie?

**A `403` on a POST callback** may be the CSRF filter; **a missing authorization request error** may be an unsent cookie, saving into the wrong session, or TTL expiry. Distinguish them using **redacted** headers/filter logs before altering SameSite policy.

## 15. Logout, timeout, and journeys leaving the IdP

**Logout** is not a simple inverse of login. There are three kinds:

1. **Local logout:** browser sends a request to the application to clear `SecurityContext`/session.
2. **Front-channel SSO logout:** IdP redirects or embeds the browser to hit the RP's logout endpoint.
3. **Back-channel logout:** IdP sends a direct server-to-server message to the RP, independent of browser session cookies.

### 15.1. Local logout and CSRF

With form login in Spring Security, **`POST /logout`** normally requires a matching CSRF token. Since the browser is on the app, same-site requests can send `Strict`, `Lax`, or `None` cookies when scope matches.

After logout, verify **server-side session state was revoked**. An expired cookie in the browser does not guarantee a previously leaked ID was invalidated in Redis/the container. To delete a cookie, match the **name + Domain/Path** of the original cookie; changing SameSite does not change deletion scope.

Never expose a side-effecting `GET /logout` to "simplify SSO": top-level cross-site GETs can carry `Lax` cookies and be triggered by third parties. If an SSO protocol mandates a dedicated front-channel endpoint, design and validate messages per the specification rather than reusing local logout carelessly.

### 15.2. Front-channel logout in an iframe

An IdP may signal logout through a **cross-site iframe**. `SameSite=Lax`/`Strict` RP session cookies are normally **withheld** inside that iframe; `None; Secure` may be sent yet blocked by third-party cookie policies. Thus a "logout iframe" is not guaranteed to carry the session needing invalidation.

**Do not flip all session cookies to `None` merely for iframe logout.** Consider back-channel logout with authenticated messages, server-side session/token management, and IdP-bound session policies; verify anti-forgery protections on logout.

### 15.3. Session timeout differs from SameSite

Sending a `Lax` cookie **does not mean** the session store still holds data. If `HttpSession`/`WebSession` passed its idle timeout, the browser sends the old cookie yet Spring Security cannot restore `Authentication`. Never misdiagnose a **TTL-induced `401`** as a SameSite error when the request actually **includes the `Cookie` header**.

## 16. Unit testing: emitting cookies with the right policy

`SameSite` is enforced by the browser. Java tests can only verify the server **emits the right attributes**; they do not prove a real browser will send the cookie on cross-site callbacks.

### 16.1. Testing Spring Framework's `ResponseCookie`

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;

import static org.junit.jupiter.api.Assertions.*;

class SessionSameSiteCookieTest {

    private ResponseCookie sessionCookie(String sameSite) {
        return ResponseCookie.from("__Host-SESSION", "opaque-test-value")
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite(sameSite)
            .build();
    }

    @Test
    void laxPolicyIsExplicitAndHostOnly() {
        ResponseCookie cookie = sessionCookie("Lax");
        assertTrue(cookie.isSecure());
        assertTrue(cookie.isHttpOnly());
        assertEquals("Lax", cookie.getSameSite());
        assertEquals("/", cookie.getPath());
        assertNull(cookie.getDomain());
        assertTrue(cookie.toString().contains("SameSite=Lax"));
    }

    @Test
    void noneMustBePairedWithSecureInApplicationPolicy() {
        ResponseCookie cookie = sessionCookie("None");
        assertTrue(cookie.isSecure());
        assertEquals("None", cookie.getSameSite());
        assertTrue(cookie.toString().contains("SameSite=None"));
    }

    @Test
    void strictIsDifferentFromLax() {
        assertEquals("Strict", sessionCookie("Strict").getSameSite());
        assertNotEquals("Strict", sessionCookie("Lax").getSameSite());
    }
}
```

**Limitation:** `ResponseCookie` builder is not a browser. It can represent a `SameSite=None` header **missing `Secure`** if application code is buggy; the browser is what rejects it. Tests must explicitly assert **`None` is paired with `Secure`**, and integration tests must verify headers emitted by the **real cookie infrastructure**, not just a builder helper.

### 16.2. Testing WebFlux's `CookieWebSessionIdResolver`

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.ResponseCookie;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.web.server.session.CookieWebSessionIdResolver;

import static org.junit.jupiter.api.Assertions.*;

class ReactiveSameSiteResolverTest {

    @Test
    void resolverEmitsLaxSecureHttpOnlyCookie() {
        var resolver = new CookieWebSessionIdResolver();
        resolver.setCookieName("__Host-SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .secure(true)
            .httpOnly(true)
            .sameSite("Lax"));

        var exchange = MockServerWebExchange.from(
            MockServerHttpRequest.get("https://app.example.test/account"));

        resolver.setSessionId(exchange, "opaque-test-value");

        ResponseCookie cookie = exchange.getResponse()
            .getCookies().getFirst("__Host-SESSION");

        assertNotNull(cookie);
        assertEquals("Lax", cookie.getSameSite());
        assertTrue(cookie.isSecure());
        assertTrue(cookie.isHttpOnly());
        assertEquals("/", cookie.getPath());
        assertNull(cookie.getDomain());
    }
}
```

This is a **resolver unit test**, not a real `WebTestClient` login. If a project configures `server.reactive.session.cookie.*` alongside a custom `WebSessionIdResolver` bean, test the bean **injected by the application context** to confirm which configuration takes effect.

## 17. HTTP integration tests: inspect `Set-Cookie`, not just YAML

A session cookie is normally emitted only when a session **is created/started or rotates its ID**. A stateless public-page GET can return 200 without `Set-Cookie`; that does not prove the configuration is broken.

### 17.1. Test endpoint creating a WebSession (strictly in test profile)

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
class TestSessionBootstrapEndpoint {

    @GetMapping("/test/session-bootstrap")
    Mono<ResponseEntity<Void>> createSession(ServerWebExchange exchange) {
        return exchange.getSession()
            .doOnNext(WebSession::start)
            .thenReturn(ResponseEntity.noContent().build());
    }
}
```

**Define this endpoint only in integration test configuration**, never expose it publicly in production. Permit anonymous test-client access to `GET /test/session-bootstrap` in the test security chain; creating sessions unconditionally on ordinary requests can overload the session store.

### 17.2. WebTestClient inspecting actual headers from the app

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.junit.jupiter.api.Assertions.*;

// Inside a test class with WebTestClient client wired to the app.
@Test
void sessionResponseHasLaxSecureHttpOnly() {
    var response = client.get()
        .uri("/test/session-bootstrap")
        .exchange()
        .expectStatus().isNoContent()
        .expectBody()
        .returnResult();

    List<String> setCookie =
        response.getResponseHeaders().getOrEmpty(HttpHeaders.SET_COOKIE);

    String sessionHeader = setCookie.stream()
        .filter(value -> value.startsWith("__Host-SESSION="))
        .findFirst().orElseThrow();

    assertTrue(sessionHeader.contains("SameSite=Lax"));
    assertTrue(sessionHeader.contains("Secure"));
    assertTrue(sessionHeader.contains("HttpOnly"));
    assertTrue(sessionHeader.contains("Path=/"));
    assertFalse(sessionHeader.contains("Domain="));
}
```

**When testing real network/proxies:** use `WebTestClient.bindToServer()` or tests under `@SpringBootTest(webEnvironment = RANDOM_PORT)` with an HTTP client connecting to the server; `bindToApplicationContext` tests only the WebFlux chain in memory without verifying reverse proxies or browsers.

Never log `sessionHeader`, because it contains the real session ID. If assertions fail, use failure messages that omit cookie values and enforce redaction in HTTP clients/CI. Test the same flow under `SameSite=Strict` or `None` via separate test profiles; **never emit three same-named cookies in one response**.

### 17.3. Servlet: requires a real embedded container or HTTP server

On Servlet, `MockMvc` tests form login and CSRF well, yet **does not necessarily reproduce the exact `Set-Cookie` emitted by Tomcat/Jetty/Spring Session**. Test session cookie flags via HTTP calls to a real embedded container (`@SpringBootTest(webEnvironment = RANDOM_PORT)` and an appropriate test client), or a staging environment behind a proxy.

Sequence:

```text
1. GET /login or an endpoint creating session A (may need CSRF token).
2. From Set-Cookie inspect name, SameSite, Secure, HttpOnly, Path, Domain.
3. POST /login with cookie A, valid credentials, and CSRF token.
4. Receive cookie B after login; verify B != A if valid session A existed.
5. GET /account with B: authenticated as the expected user.
6. GET /account with old A, from an independent client: has none of B's privileges.
7. Log out via POST + CSRF token; retry old B: no longer has privileges.
```

This tests **session lifecycle**, not browser decisions on which cookies to send in a cross-site callback. HTTP test clients/curl often **attach cookies regardless of SameSite**, because they do not enforce browser cookie policies. Confirming `Strict`/`Lax`/`None` in OAuth2 callbacks requires browser E2E tests.

## 18. Browser E2E: must genuinely reproduce origin, site, and method

You cannot rely solely on `MockMvc`, `WebTestClient`, or `curl -b SESSION=...` to conclude `SameSite=Lax` will send cookies on a callback. **The browser** decides whether to send cookies. Run E2E tests using Chromium/Firefox/WebKit (e.g., Playwright/Selenium) across **two HTTPS sites with different registrable domains**.

### 18.1. Reproducible test topology

```text
https://app.example.test      — Spring app, session cookie SameSite=Lax
https://login.identity.test   — mock IdP on a DIFFERENT site
https://api.example.test      — different-origin API on the same site as app
https://partner.other.test    — different site hosting links/forms/iframes

All: HTTPS with certificates trusted by the test browser.
Proper DNS/dev host mapping, and never write raw session IDs to logs.
```

Configure test domains in your test environment DNS or use hostnames you control; do not assume `*.test` resolves out of the box on every machine. Avoid testing solely on `localhost`, because browsers grant exceptions for `Secure` and treat site/`localhost` differently from production.

### 18.2. Playwright: top-level GET from another site with Lax

The **TypeScript E2E** example below assumes the test app has a login form with `Username`/`Password` labels, a `Back to app` link on the mock partner, and an `/account` page displaying the principal in `[data-testid=principal]`:

```typescript
import { test, expect } from "@playwright/test";

test("Lax session survives external top-level GET", async ({ browser }) => {
  const context = await browser.newContext();
  const page = await context.newPage();

  // Real form login; server keeps CSRF in form and cookie HttpOnly.
  await page.goto("https://app.example.test/login");
  await page.getByLabel("Username").fill("alice");
  await page.getByLabel("Password").fill("test-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator("[data-testid=principal]")).toHaveText("alice");

  // Navigate to a DIFFERENT site and click a GET link back to the app.
  await page.goto("https://partner.other.test/outbound");
  await page.getByRole("link", { name: "Back to app" }).click();

  await expect(page).toHaveURL("https://app.example.test/account");
  await expect(page.locator("[data-testid=principal]")).toHaveText("alice");
  await context.close();
});
```

This test proves UX **in one specific browser context** when `Lax` is right, not across every browser/IdP. Under `Strict`, the first GET from the partner may omit the cookie and redirect to login; tests must assert the **expected path** rather than merely asserting "the browser has a cookie in storage."

Do not create a public `GET /test/login-as-admin` endpoint just to simplify tests; log in through the form or safe test fixtures. If a mock IdP uses a `form_post` callback, test with a **real browser-submitted POST** and verify state/PKCE/nonce rather than faking it with `page.goto(callbackUrl)`.

### 18.3. Why not inspect raw cookies in tests?

Playwright/DevTools can access the cookie jar including `HttpOnly` cookies via test-runner privileges. **Never print session IDs, `Set-Cookie`, or OAuth code/state to CI logs or screenshots.** To verify SameSite, assert **Authentication/HTTP status outcomes and cookie flags**, rather than printing secret values.

When network diagnostics are needed, record only request method, path template, origin/site classification, and a boolean "cookie present", never cookie values; restrict access and retention on traces/screenshots.

## 19. SameSite regression matrix by login journey

| ID | Journey / request | Policy tested | What must be verified |
| --- | --- | --- | --- |
| S01 | Load same-site login form | `Strict` | Browser sends session cookie if unexpired and scope matches. |
| S02 | POST /login from same-site form, valid CSRF | `Lax` | Authentication succeeds; session ID rotates per security chain. |
| S03 | POST /login from same-site form, invalid CSRF | `Lax` | Rejected; no privilege escalation. |
| S04 | Cross-site email link → top-level GET /account | `Lax` | Browser sends cookie; logged-in user is recognized. |
| S05 | Cross-site email link → top-level GET /account | `Strict` | Initial cross-site request withholds `Strict` cookie; UX handled clearly. |
| S06 | Cross-site top-level GET causes side effects (negative test) | `Lax` | Test catches endpoint violating safe-method semantics; fix endpoint. |
| S07 | Cross-site IdP → GET OAuth2 callback | `Lax` | Session/authorization request restored; `state` verified properly. |
| S08 | Cross-site IdP → GET OAuth2 callback | `Strict` | Verify missing session/state error; never skip `state` validation to bypass. |
| S09 | Cross-site IdP → POST `form_post` callback | Explicit `Lax` | Session cookie omitted on cross-site POST; if RP needs it, login fails closed. |
| S10 | Cross-site IdP → POST `form_post` callback | `None; Secure` | Browser can send cookie; framework handles POST + CSRF/state properly. |
| S11 | `form_post` with `SameSite` omitted | Browser Lax-by-default | Do not rely on newly-set-cookie grace period; check browser differences. |
| S12 | OAuth2 callback with mismatched `state` | Any | Rejected even if cookie was sent. |
| S13 | OAuth2 callback past authorization request TTL | Any | Login fails closed; never reconstruct state from untrusted input. |
| S14 | OAuth2 callback redirect URI wrong host/path | `Lax` | Check scope/IdP config; never widen `Domain` arbitrarily. |
| S15 | Cross-site SAML2 POST Binding | `None; Secure` if needed | SAML signature/`InResponseTo`/audience and cookie correlation succeed. |
| S16 | External site embeds page in iframe | `Lax` | Cookie not sent as top-level navigation; do not assume iframe login works. |
| S17 | Cross-site iframe with `None; Secure` | Supporting browser | Outcome depends on third-party cookie policy; check UX fallback. |
| S18 | SPA `app.example.test` → API `api.example.test` | `Lax` | Same-site cookie not blocked by SameSite; CORS/scope/credentials must match. |
| S19 | SPA `portal.other.test` → `api.example.test` | `Lax` | Cross-site fetch withholds `Lax` cookie. |
| S20 | Cross-site SPA → API with cookie auth | `None; Secure` | Can send credentials; server must still enforce CORS/CSRF/authorization. |
| S21 | CORS response sets `Access-Control-Allow-Origin: *` with credentials | Any | Browser refuses to share credentialed response; fix origin allowlist. |
| S22 | POST from untrusted same-site subdomain | `Strict`/`Lax` | SameSite does not replace CSRF token; request thoroughly validated. |
| S23 | Browser receives `SameSite=None` missing `Secure` | `None` | Modern browsers reject malformed cookie. |
| S24 | Callback runs over HTTP despite `Secure` cookie | Any mode | Session cookie withheld over plain HTTP; fix HTTPS/proxy. |
| S25 | `__Host-SESSION` cookie has `Domain` or wrong `Path` | Any mode | Supporting browsers reject cookie; fix prefix/scope. |
| S26 | Cookie has `Path=/app` while callback is `/login/oauth2/code/...` | `Lax` | Cookie withheld due to Path, even though SameSite allows GET. |
| S27 | Login succeeds with cookie A → B | `Lax` | B has privileges and old A has **none** of B's privileges. |
| S28 | Local POST logout with valid CSRF | `Lax`/`Strict` | Context/session revoked; old cookie no longer authenticated. |
| S29 | Front-channel logout in iframe from IdP | `Lax` | Do not assume browser sends session cookie; evaluate back-channel. |
| S30 | Multi-node Redis/session store, OAuth callback via LB | `Lax` | When callback sends cookie, server finds the exact authorization request. |
| S31 | URL scheme https→http on same host | Schemeful same-site | `Secure` cookie withheld over HTTP; proper site classification. |
| S32 | Cookie expired on server, still in browser | Any | Server never restores `Authentication` from old ID. |

### 19.1. Stratifying tests to avoid false conclusions

| Layer | Can establish | Cannot establish |
| --- | --- | --- |
| Cookie builder unit test | `SameSite`/`Secure`/`HttpOnly` are set on code-built cookies. | Whether browsers send it on GET/POST callbacks. |
| `MockMvc` / `MockWebSession` | Authentication, CSRF, session strategy/repository in test chain. | Real browser cookie policy, proxies, and distributed session stores. |
| HTTP integration (real server/container) | `Set-Cookie` response, security chain, state store, cookies A/B. | SameSite behavior when an HTTP client sets `Cookie` manually. |
| Browser E2E with two HTTPS sites | Whether real browsers send cookies in GET/POST/iframes, OAuth login UX. | Other browsers/versions not yet tested. |
| Staging with IdP + reverse proxy + real store | Production-like product interactions and live policies. | Does not replace post-deploy monitoring or threat modeling. |

You never need to write **session ID values** into logs to assert A differs from B: in server-side tests compare booleans/strings in memory, while reports only need "rotated=true/false" and authorization outcomes.

## 20. Troubleshooting by HTTP method and request origin

| Symptom | Causes to check | Resolution |
| --- | --- | --- |
| Internal form login works, OAuth2 login returns with missing state | `Strict` cookie absent on cross-site GET callback; or Path/TTL/session store | Inspect browser cookies on the callback request; use `Lax` if top-level GET per policy. |
| OAuth2 GET callback works, `form_post` callback fails | `Lax` withholds cookies on cross-site POST, or filter/CSRF doesn't support POST | Distinguish missing cookie / CSRF 403 / filter matcher / state; design full POST integration. |
| `SameSite=None` enabled yet callback still lacks cookie | Missing `Secure`, HTTP, browser privacy, scope, bad prefix | Check `Set-Cookie` and blocked-cookie warnings, HTTPS, Domain/Path. |
| `authorization_request_not_found` even though request carries cookie | Session store TTL expired, cluster out of sync, different Spring repository, or state consumed | Check request repository and storage; stop blindly tweaking SameSite. |
| With `Strict`, user arriving from email must log in again | Cross-site top-level GET omits `Strict` cookie | Evaluate `Lax` for navigation cookies or design a landing/same-site transition. |
| Same-site different-subdomain SPA gets 401 | Host-only cookie set on other host; missing `credentials: include`, CORS, or unsaved session | Check actual `Cookie` header, cookie-issuing host, resolver, and CORS. |
| Cross-site SPA gets 401 | `Lax`/`Strict` blocks cross-site fetch; third-party cookie policy | Review architecture; consider BFF/first-party or `None; Secure` with CSRF. |
| SPA hits CORS preflight error | Origin/header/method disallowed, or preflight blocked by authentication | Configure CORS properly; never relax SameSite as a workaround. |
| Cross-site POST unexpectedly carries cookie when SameSite omitted | Browser applied permissive grace mode for newly set cookies | Declare `Lax` explicitly and retain CSRF tokens. |
| `GET /delete` exploited via CSRF from external link | Side-effecting GET design; `Lax` sends cookies on GET | Switch to unsafe method with CSRF and business confirmation. |
| POST from malicious same-site subdomain still sends `Strict`/`Lax` cookie | Subdomain shares registrable site despite different origin | Enforce CSRF/Origin/Fetch Metadata, subdomain isolation, and authorization. |
| Cookie is sent yet server still redirects to login | Session expired, logged out, cookie ID unmapped to context, ID rotated | Inspect storage/security context; do not blame SameSite. |
| Logout from IdP iframe fails to destroy session | `Lax`/`Strict` withheld in iframe; browser blocks third-party cookies | Choose verifiable logout protocol; consider back-channel logout. |
| Cookie changes continuously after login | Security context repository saved too often, CSRF repo generates tokens, custom filter rotates | Trace call sites before altering policy. |
| Browser rejects `__Host-SESSION` | `Domain` set, missing `Secure`, `Path` not `"/"` | Fix prefix/flags; never rename without handling logout/migration. |
| Server behind proxy emits `http://...` callback | Wrong forwarded scheme/host or untrusted proxy | Configure trusted proxy and accurate HTTPS/redirect URI. |
| `curl` test passes while browser OAuth fails | `curl` sends cookies manually without enforcing SameSite | Use two-site browser E2E with real GET/POST methods. |
| Chrome passes while Firefox/WebKit fail | Browsers differ in privacy policies, third-party cookies, or defaults | Run cross-browser tests; stop relying on Lax-by-default POST exceptions. |

### 20.1. Short, non-leaking debugging workflow

1. **Classify the request:** source URL and site → target site → top-level GET/POST/iframe/fetch? What are the method and `Sec-Fetch-Site` (if present)?
2. **Check the set cookie:** did `Set-Cookie` before the callback have the right `SameSite`/`Secure`/`HttpOnly`/`Domain`/`Path`? Did the browser block it?
3. **Check the sent cookie:** does the callback request include the **cookie name**? **Never log the value.**
4. **Identify the handling filter:** did the OAuth callback matcher run? If POST, did `CsrfWebFilter`/`CsrfFilter` reject with `403`?
5. **Check protocol correlation:** did `state`, nonce/PKCE, request repo, and token validation pass?
6. **Check session lifecycle:** does cookie A map to valid state, did login rotate to B, does old A lack B's privileges, and do logout/expiry revoke properly?
7. **Check environment:** reverse proxy, forwarded headers, cookie serializer, Spring Session/Redis, multi-node, browser third-party policy.

Log only a session-independent `requestId`, route template, method, `cookiePresent=true/false`, `SameSite` policy name, response status, and redacted error category. **Never write raw `Cookie`/`Set-Cookie`, OAuth code/`state`, access tokens, or CSRF tokens to logs.**

## 21. Hands-on exercises

Build a Spring Security **Servlet** app (form login + mock OAuth2 client) and a **WebFlux** app with session cookie configuration, HTTPS test hosts, and an authenticated endpoint like `GET /account`.

1. **Diagram two sites:** `app.example.test`, `login.identity.test`, and a `partner.other.test` site linking to the app. Classify same-origin vs. same-site for every request.
2. **Compare Strict and Lax:** After real form login, navigate from the partner to `GET /account`. Observe the difference on the first request. Do not test with `curl`.
3. **Test OAuth code GET callback:** Configure `/oauth2/authorization/demo`, return `GET /login/oauth2/code/demo` from the mock IdP, and check session `state` correlation. Compare `Strict` vs. `Lax`.
4. **Test `response_mode=form_post`:** Have the mock IdP return a real auto-submitting HTML POST form; observe `Lax` dropping the cookie while `None` can send it; configure safe POST callback matching and CSRF/state without disabling CSRF app-wide.
5. **Same-site cross-origin SPA:** Use `fetch(..., {credentials:"include"})`, CORS allowlist, cookie scope, and CSRF headers. Explain why `Lax` does not block same-site requests on its own.
6. **Cross-site SPA/iframe:** Test `None; Secure`, third-party cookie restrictions, and UX fallbacks. Do not assume all browsers accept third-party cookies.
7. **Configure Servlet/WebFlux:** Use Boot properties or cookie serializer/resolver beans; assert `SameSite` and `Secure` on actual `Set-Cookie` headers. Never let multiple sources emit conflicting cookies.
8. **Session fixation and logout:** Create session A before login, receive B after login, verify old A lacks B's privileges; POST logout with CSRF and confirm old B loses access.
9. **Cross-browser runs:** Chromium, Firefox, and WebKit on HTTPS test hosts with valid certificates; inspect cookie-blocked messages in DevTools/redacted network traces.
10. **Add negative tests:** bad/replayed OAuth `state`, session timeout, wrong callback `Path`, `SameSite=None` missing `Secure`, malicious same-site subdomain POST, side-effecting GET.

**Self-assessment questions:**

- Why can `https://app.example.test` and `https://api.example.test` be same-site yet still cross-origin?
- Why does `SameSite=Strict` cause the browser to lack the session when the IdP GET-redirects back to the RP?
- Why does `SameSite=Lax` generally suit OAuth GET callbacks yet fail for cross-site `response_mode=form_post` POSTs?
- Why can omitting `SameSite` behave differently in browsers from explicitly setting `SameSite=Lax`?
- Why can `SameSite=None; Secure` still be blocked inside an iframe?
- If the callback already carries the cookie yet fails with `authorization_request_not_found`, what is the next diagnostic step?
- Why doesn't `SameSite=Lax` replace CSRF tokens when an untrusted subdomain shares the site?
- Why does inspecting `Set-Cookie` from `WebTestClient` alone fail to prove browsers will send the cookie on an OAuth callback?

## 22. Summary

- **`Strict`:** browser withholds cookies on cross-site requests, including top-level GETs returning from external links or IdPs; tight transmission scope, yet prone to login UX/SSO friction.
- **`Lax`:** permits cookies on same-site requests and **cross-site top-level safe navigations** such as GET; generally a balanced choice for same-site form login and OAuth2/OIDC GET callbacks.
- **`None; Secure`:** allows cookies in cross-site contexts when accepted by the browser; needed for certain POST callbacks/iframes/cross-site APIs, yet does not guarantee third-party cookies work and makes CSRF protection even more critical.
- **Omitted SameSite ≠ explicit Lax:** browsers may apply defaults with short-lived POST exceptions; never build protocols on that behavior.
- **Site differs from origin:** SameSite governs site (scheme + registrable domain), CORS governs origin. Same-site cross-origin SPAs can use `Lax` yet still require proper CORS, credentials, and cookie scope.
- **SSO flows must know the HTTP method:** OAuth GET callbacks normally fit `Lax`; cross-site `form_post`/SAML POST is a different problem requiring both browser cookie policy and protocol validation.
- **Session cookies need more than SameSite:** you still need `Secure`, `HttpOnly`, narrow scope, HTTPS/HSTS, post-login rotation, timeout/invalidation, and secret protection.
- **Spring Security and cookie configuration are two layers:** auth/CSRF/session fixation belong to the security chain, while `SameSite` is emitted by Boot/container/Spring Session/WebSession resolvers.
- **Layered testing:** unit cookie flags → HTTP `Set-Cookie` → browser E2E GET/POST/iframe → real session store and IdP. Never use `curl` as a substitute for browser SameSite policy.

## Official references

- [MDN — Set-Cookie: SameSite Strict, Lax, None, Secure and browser defaults](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Using HTTP cookies: SameSite and cookie scope](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies)
- [MDN — Cross-site request forgery (CSRF)](https://developer.mozilla.org/en-US/docs/Web/Security/Attacks/CSRF)
- [MDN — Third-party cookies and browser privacy controls](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies)
- [Spring Boot — Servlet Web Applications: SameSite Cookies](https://docs.spring.io/spring-boot/reference/web/servlet.html)
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html)
- [Spring Session — Common Configurations: DefaultCookieSerializer and WebFlux Cookies](https://docs.spring.io/spring-session/reference/configuration/common.html)
- [Spring Framework — CookieWebSessionIdResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/CookieWebSessionIdResolver.html)
- [Spring Framework — ResponseCookie.ResponseCookieBuilder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseCookie.ResponseCookieBuilder.html)
- [Spring Security — OAuth2 Login: Servlet Advanced Configuration](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/advanced.html)
- [Spring Security — OAuth2 Login: Reactive Advanced Configuration](https://docs.spring.io/spring-security/reference/reactive/oauth2/login/advanced.html)
- [Spring Security — Servlet: CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — Reactive: CSRF Protection](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet Session Management and Session Fixation](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [OpenID Foundation — OAuth 2.0 Form Post Response Mode Specification](https://openid.net/specs/oauth-v2-form-post-response-mode-1_0.html)
- [OWASP — SameSite Cookies and CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
