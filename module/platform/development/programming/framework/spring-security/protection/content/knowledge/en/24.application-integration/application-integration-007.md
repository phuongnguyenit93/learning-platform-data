# Federated Login with SameSite, Redirects, and Protocol Tokens

## Learning Objectives

After completing this lesson in the **Application Integration** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, learners can:

- Explain **federated login** when a Spring Security application uses **OAuth 2.0 Authorization Code** and **OpenID Connect (OIDC)** with an Identity Provider (IdP), and contrast it with the application verifying usernames/passwords directly.
- Trace **redirects** from the application to the IdP and back on callback; determine when browsers send or withhold session cookies under **`SameSite=Strict`, `Lax`, and `None; Secure`**.
- Distinguish **origin** from **site**, cross-origin from cross-site, **top-level navigation** from iframes/fetches, and **GET callbacks (`response_mode=query`)** from **POST callbacks (`response_mode=form_post`)**.
- Explain the distinct purposes and protections of **OAuth `state`**, **OIDC `nonce`**, **PKCE `code_verifier`/`code_challenge`**, **authorization codes**, **ID tokens**, **access tokens**, **refresh tokens**, and Spring Security **CSRF tokens**.
- Configure **`oauth2Login()`, `ClientRegistration`, callback URIs, `HttpSession`/`WebSession`**, login/logout, and CSRF for both **Servlet/Spring MVC** and **Reactive/WebFlux**.
- Diagnose `authorization_request_not_found`, state mismatches, correlation/session loss, invalid redirect URIs, blocked cookies, invalid issuer/audience/nonce, login loops, and CORS/CSP/HSTS conflicts behind reverse proxies.
- Design secure logout covering **local logout**, **OIDC RP-initiated logout**, and distinguishing **front-channel vs. back-channel logout** when supported by providers.
- Evaluate SAML POST bindings and similar `SameSite`/CSRF risks, while **never conflating SAML `RelayState` with OAuth `state`**.
- Test with **`MockMvc`**, **`WebTestClient`**, HTTP integration against a test IdP, and browser E2E to verify both protocol tokens and real browser cookie policies.

## 1. Where Does Federated Login Shift the Trust Boundary?

In local form login, the browser sends credentials directly to the application itself. In federated login, the application delegates user authentication to an external **Identity Provider / Authorization Server**, then establishes a local login session only after **verifying protocol responses**.

Example:

~~~text
Application / Relying Party (RP): https://app.example.com
Identity Provider (IdP):          https://login.identity.example
User's browser:                   browser with per-site cookie jar
~~~

The user clicks "Sign in with company account" on `app.example.com`. The browser redirects to `login.identity.example`, authenticates at the IdP, and returns to the app's **callback**. Each hop crosses sites/origins, and the browser decides which cookies to attach based on domain, path, `Secure`, `SameSite`, and third-party cookie restrictions.

~~~mermaid
flowchart LR
    U[User] --> B[Browser]
    B -->|GET initiate login| RP[Spring app - RP]
    RP -->|302 redirect| B
    B -->|Top-level GET| IDP[Identity Provider]
    IDP -->|302 callback with code + state| B
    B -->|GET callback + app session cookie if policy permits| RP
    RP -->|POST token endpoint backend-to-backend| IDP
    RP -->|Establish authenticated session after validation| B
~~~

**Protections you must not skip** just because the IdP authenticated the user:

1. The RP must verify the response corresponds to an **authorization request it initiated itself**.
2. The RP must bind the response to the **exact browser/session instance**, avoiding user or provider mix-ups.
3. The RP must validate protocol tokens and claims strictly.
4. The RP must establish a fresh application session and enforce cookies, CSRF, logout, and authorization.
5. Redirects and proxy headers must resolve exclusively to **registered URIs**, never attacker-chosen destinations.

**Spring Security OAuth2 Login** handles many protocol steps, yet developers must still configure cookie policies, trusted providers, scopes, callbacks, proxy forwarding, and role/tenant authorization accurately.

## 2. Roles: RP, Authorization Server, Browser, and Resource Server

| Role | Function | Security boundary |
|---|---|---|
| **End user** | Decides to sign in | Must not enter app passwords into fake IdP forms |
| **Browser / user agent** | Follows redirects, holds cookies, enforces `SameSite`/CORS/CSP | RP cookies may be dropped on cross-site callbacks |
| **Relying Party / OIDC Client** | Builds authorization requests, stores `state`/`nonce`, exchanges codes, creates app sessions | Never trust callbacks without correlation and validation |
| **Authorization Server / IdP** | Authenticates users, issues codes/tokens, publishes metadata/JWKs | Must be trusted by RP via issuer, keys, and client registration |
| **Resource Server** | Validates access tokens on APIs | Must not blindly accept ID tokens as access tokens |
| **Reverse proxy / ingress** | TLS, public host/scheme, routing, cookies/headers | Never let untrusted forwarded headers corrupt callback URLs |

In this lesson, the primary scenario is **server-side Spring OAuth2 Login**: the RP receives an authorization code, calls the token endpoint **from the backend**, and issues an **application session cookie** to the browser. That differs from an **SPA acting as a public OAuth client**, executing code+PKCE directly in JS and calling APIs with access tokens.

### 2.1. An ID Token Is Not a Session Cookie

An OIDC ID token attests to an authentication event and subject claims for the OIDC Client. The RP verifies it for **issuer, audience/client ID, timestamps, `nonce` where applicable, and signature/JWK/algorithm**. Spring then saves **`SecurityContext` in the web session**, and the browser receives `JSESSIONID`/`SESSION`.

- **ID token:** issued by the IdP, validated by the RP.
- **Access token:** used to call protected resources per audience/scope, not normally used as the RP's own login cookie.
- **Session ID:** the RP's cookie, automatically sent by the browser to restore authentication.
- **Refresh token:** obtains new access tokens per provider policy; never expose carelessly to browser JS.

Consequently, **succeeding at OIDC login does not exempt the browser session from CSRF**: RP POST/PUT/PATCH/DELETE requests using session cookies still need anti-CSRF protection.

## 3. End-to-End Authorization Code + OIDC Flow

Assume the application uses the authorization code flow with OIDC scope `openid` and a PKCE-capable provider. Sequence:

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant RP as Spring Security RP
    participant IDP as OIDC Provider

    U->>B: Click Sign in with company
    B->>RP: GET /oauth2/authorization/corporate
    RP->>RP: Generate state, OIDC nonce, PKCE if configured
    RP->>RP: Store authorization request linked to session
    RP-->>B: 302 Location: provider/authorize?...state=...
    B->>IDP: Top-level GET /authorize
    IDP->>IDP: Authenticate user, prompt consent if needed
    IDP-->>B: 302 to /login/oauth2/code/corporate?code=...&state=...
    B->>RP: GET callback + RP cookie if SameSite permits
    RP->>RP: Load expected request from session, compare state
    RP->>IDP: POST token endpoint + code + client auth + PKCE verifier
    IDP-->>RP: ID token, access token, metadata per flow
    RP->>RP: Validate token/nonce/issuer/audience/timestamps
    RP->>RP: Create authentication, session fixation protection
    RP-->>B: 302 to internal page + session cookie
    B->>RP: GET /dashboard with authenticated session
~~~

### 3.1. Initiating Login

Spring Security Servlet defaults to an **authorization request** path like:

~~~http
GET /oauth2/authorization/corporate HTTP/1.1
Host: app.example.com
~~~

`corporate` is the `registrationId` of a trusted `ClientRegistration`. Spring constructs an authorization request containing `client_id`, `redirect_uri`, `response_type=code`, scopes, `state`, and required provider parameters.

**Never build provider URLs from unallowlisted user input.** When supporting multiple providers, allow users to select only server-configured registration IDs with clear labels to avoid IdP confusion.

### 3.2. Redirect to the Provider

The redirect response looks like:

~~~http
HTTP/1.1 302 Found
Location: https://login.identity.example/oauth2/authorize?response_type=code&client_id=app-web&redirect_uri=https%3A%2F%2Fapp.example.com%2Flogin%2Foauth2%2Fcode%2Fcorporate&scope=openid%20profile&state=RANDOM_STATE
Cache-Control: no-store
~~~

`state` must be unpredictable; **never use a literal placeholder like `RANDOM_STATE` in real deployments**. Avoid logging full authorization query URLs carrying sensitive protocol values, and protect code challenges/nonces per logging policy.

### 3.3. Browser Callback

With authorization code and `response_mode=query`, the IdP redirects the browser back:

~~~http
GET /login/oauth2/code/corporate?code=ONE_TIME_CODE&state=RANDOM_STATE HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=PRE_LOGIN_SESSION
~~~

The RP retrieves the **expected authorization request** from session/correlation storage and verifies `state` and related fields. If the browser omits the RP cookie, Spring may **fail to locate the authorization request** even though `code` and `state` in the query look valid.

### 3.4. Code Exchange Needs No Browser CORS

In server-side Spring OAuth2 Login, the RP backend sends an HTTPS POST to the token endpoint—a **server-to-server** call:

~~~http
POST /oauth2/token HTTP/1.1
Host: login.identity.example
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=ONE_TIME_CODE&redirect_uri=https%3A%2F%2Fapp.example.com%2Flogin%2Foauth2%2Fcode%2Fcorporate&code_verifier=STORED_VERIFIER
~~~

Client authentication (`client_secret`, `private_key_jwt`, mTLS, or none) depends on `ClientRegistration`/provider. Credential parameters are omitted here for clarity. **Backend-to-backend token endpoint calls are unaffected by browser CORS**; never open CORS on the IdP just because server-side login uses redirects.

### 3.5. Only a Verified Callback Creates the Application Session

Once code exchange and token validation succeed, Spring Security establishes the application principal/authentication. The session ID may rotate for **session fixation protection**. Spring then redirects to the saved request or default landing URL.

Never let business controllers treat `?code=...` as proof of login, decode ID token payloads without verifying signatures/claims, or manually persist `SecurityContext` outside proper lifecycle protections.

## 4. Origin, Site, and SameSite: Three Easily Confused Concepts

**Origin** consists of **scheme + hostname + port**. These two URLs are cross-origin because their hostnames differ:

~~~text
https://app.example.com
https://api.example.com
~~~

**Site** under modern browsers' **schemeful same-site** rules is generally scheme plus registrable domain (`eTLD+1` via the Public Suffix List, with special rules for hosts like `localhost`). Hence those two origins can still be **same-site** over HTTPS.

Meanwhile:

~~~text
https://app.example.com
https://login.identity.example
~~~

are **cross-site**. Returning from the IdP to the RP is a **cross-site navigation**, even though the callback renders inside the RP's origin.

### 4.1. Classification Table

| A → B | Origin relationship | Site relationship | Implication |
|---|---|---|---|
| `https://app.example.com` → `https://app.example.com` | Same-origin | Same-site | Cookies sent per scope; no CORS needed |
| `https://app.example.com` → `https://api.example.com` | Cross-origin | Typically same-site | JS `fetch` needs CORS; `SameSite` does not block solely for subdomain difference |
| `https://app.example.com` → `https://login.identity.example` | Cross-origin | Cross-site | IdP navigation and RP callback obey cross-site `SameSite` rules |
| `http://app.example.com` → `https://app.example.com` | Cross-origin | Cross-site under schemeful same-site | HTTP→HTTPS can be cross-site even on the same host |
| `https://app.example.com:443` → `https://app.example.com:8443` | Cross-origin | Same-site | Changing port changes origin, not site |

**Note:** Cookie `Domain` and `Path` maintain their own scope rules. `SameSite=Lax` will not send an `app.example.com` **host-only** cookie to `api.example.com`; all scope attributes must align.

### 4.2. Top-Level Navigation vs. Fetch/Iframe

- **Top-level navigation:** the browser navigates the main tab/window to a URL, e.g., HTTP `302` or clicking a link.
- **Subresource / fetch:** JavaScript on page A calling API B, an iframe loading a cross-site document, or image/script loads; governed by stricter cookie/cross-origin policies.
- **Form POST navigation:** browser submits an HTML form—**not a safe GET**, even though it navigates the top-level tab.

This distinction matters because `SameSite=Lax` typically **sends cookies on cross-site top-level navigations using safe methods like GET**, yet **withholds** cookies on cross-site POST form callbacks. `SameSite=Strict` is stricter; `SameSite=None` requires `Secure` and remains subject to browser privacy controls.

## 5. SameSite Matrix for OAuth/OIDC Callbacks

Assume the RP sets `JSESSIONID` with matching `Domain`/`Path`/`Secure`, and an IdP on a **different site** returns the user to the RP:

| RP cookie | Cross-site top-level GET callback from IdP | Cross-site POST `form_post` callback from IdP | Cross-site embedded iframe / subresource | Notes |
|---|---|---|---|---|
| **`SameSite=Strict`** | Usually **not sent** | Not sent | Not sent | Often drops correlation session on callback |
| **`SameSite=Lax`** | **Can be sent** if scope/`Secure` match | Usually **not sent** | Usually not sent | Fits most `code` + `query` redirect flows |
| **`SameSite=None; Secure`** | Can be sent | Can be sent | Can be sent if browser allows | Requires HTTPS; third-party cookie restrictions still apply |
| **SameSite omitted** | Browser-dependent default | Browser-dependent default (some temporary exceptions) | Browser-dependent | **Never rely on inconsistent browser defaults** |

"Can be sent" still depends on `Domain`, `Path`, `Expires`/`Max-Age`, `Secure`, browser engine, and how navigation was initiated. Never generalize a single Chrome test to all browsers.

### 5.1. Code + Query and `SameSite=Lax`

When the callback is a top-level GET:

~~~text
IdP → 302 Location:
https://app.example.com/login/oauth2/code/corporate?code=...&state=...

Browser → GET to app.example.com
  RP's SameSite=Lax cookie can be sent
  → Spring loads saved authorization request from session
  → checks state and exchanges code
~~~

This explains why **`Lax` is usually the natural choice** for RP session cookies in Authorization Code flows using `query` responses without iframes.

### 5.2. Form POST Callbacks and `SameSite=Lax`

An IdP may return an auto-submitting HTML form:

~~~html
<form method="post"
      action="https://app.example.com/login/oauth2/code/corporate">
  <input type="hidden" name="code" value="ONE_TIME_CODE">
  <input type="hidden" name="state" value="RANDOM_STATE">
</form>
<script>document.forms[0].submit()</script>
~~~

This form submits from the **IdP site** as a cross-site POST. With `SameSite=Lax`, browsers normally **omit the RP's session cookie** on cross-site unsafe POSTs, causing Spring to miss the expected authorization request in `HttpSession`/`WebSession`.

**Switching `Lax` to `None; Secure` is not the whole fix:** you must ensure the callback handler supports **POST form responses**, the CSRF filter does not reject valid protocol callbacks, full `state`/`nonce`/PKCE/issuer validation runs, and target browser cookie policies are tested. Never set `csrf.disable()` globally just to make `form_post` callbacks work.

### 5.3. Never Rely on the "Lax + 2-Minute POST Exception"

Some browsers apply a **Lax-by-default compatibility exception for short POST windows right after cookie creation**, which is not a reliable foundation when `SameSite=Lax` is set explicitly or across all browsers/versions. If login works "sometimes and fails other times," inspect explicit cookie attributes and real browser policies rather than leaning on that grace period.

### 5.4. SameSite=Strict Can Also Hurt Post-Login UX

`Strict` can stop the RP cookie from arriving on top-level navigations from other websites, including OAuth callbacks, deep links, or external email links. Raising `Lax` to `Strict` without testing external links/SSO can trigger login loops, lost saved requests, or unexpected re-login prompts.

### 5.5. IdP Cookies and RP Cookies Are Two Independent Sets

The RP issues `JSESSIONID`/`SESSION`. The IdP maintains its own SSO cookie on the **IdP domain**. During top-level navigation to the IdP, the IdP operates in its **own first-party cookie context**. However, **silent login inside an iframe** can be blocked by third-party cookie restrictions.

Do not tweak the RP's `SameSite` attribute and assume you fixed blocked cookies on the IdP or inside iframes.

## 6. Protocol Tokens: state, nonce, PKCE, Code, ID Token, and CSRF

Multiple random values can appear in a single login flow, yet **none are interchangeable**.

| Value | Created by | Travels to | Protects against |
|---|---|---|---|
| **OAuth `state`** | OAuth client / RP | Authorization request & callback | Binds authorization response to a **client-initiated** request; prevents login CSRF / response injection |
| **OIDC `nonce`** | OIDC client / RP | Authorization request & `nonce` claim in ID token per flow | Binds ID token to the authentication request, mitigating replay/token substitution |
| **PKCE `code_verifier`** | Client | Kept client-side; sent to **token endpoint** on exchange | Proves the caller exchanging the code knows the verifier matching the challenge |
| **PKCE `code_challenge`** | Derived from verifier | Authorization request | Binds authorization code to the verifier; prefer `S256` |
| **Authorization code** | Authorization Server | Redirect callback, then exchanged at token endpoint | Short-lived, **single-use** exchange credential—not an API access token |
| **ID token (OIDC)** | IdP | Token response / OIDC flow | Authentication/user identity claims for the RP; must be validated |
| **Access token** | Authorization Server | RP/client calling Resource Server | API authorization (audience/scope/expiry); not an ID token substitute |
| **Refresh token** | Authorization Server | Token refresh endpoint per policy | Obtains fresh access tokens; requires storage/rotation protection |
| **Spring CSRF token** | RP / Spring Security | Hidden form field or header on unsafe browser requests | Protects POST/PUT/PATCH/DELETE when browsers **automatically send session cookies** |
| **SAML `RelayState`** | SP or flow initiator | SAML request/response per binding | SAML correlation/navigation; must accompany SAML signature/`InResponseTo` checks |

### 6.1. `state` Is Correlation Proof, Not an Access Token

When the RP starts a login flow, it generates high-entropy `state` and saves the authorization request bound to the session/context. The callback's `state` must match that exact saved request:

~~~text
RP session A:
  expected state = R_A
  client/provider = corporate
  redirect_uri = /login/oauth2/code/corporate

RP session B:
  expected state = R_B

Callback arrives with state R_A under session B
  -> no matching expected request
  -> rejected; prevents logging into the wrong session.
~~~

Never use a static `state` or merely compare `state` against another attacker-controlled query parameter. Custom repositories must enforce **single-use, expiration, binding to the originating browser/client/provider, and replay protection**.

**Common confusion:** OAuth `state` prevents CSRF **within the authorization redirect/callback handshake**; it does not replace `_csrf` on `POST /web/profile` after login while the browser uses session cookies.

### 6.2. `nonce` Protects the ID Token, Not a Replacement for `state`

In OIDC, the client sends a `nonce` in the authorization request, and the resulting ID token carries a matching `nonce` claim per flow and validation contract. The client compares expected vs. token `nonce` alongside `iss`, `aud`, `exp`, `iat`/`auth_time` where applicable, signature/JWKS, and required claims.

`nonce` is not an API Bearer secret, not a session ID, and must never be dropped into a form field in place of `_csrf`.

**OIDC vs. OAuth:** Pure OAuth2 flows without the `openid` scope do not inherently produce an OIDC ID token or `nonce`.

### 6.3. PKCE Mitigates Code Interception and Injection Per Flow Rules

The client randomly generates:

~~~text
code_verifier = RANDOM_HIGH_ENTROPY_SECRET
code_challenge = BASE64URL(SHA256(code_verifier))
code_challenge_method = S256
~~~

The authorization request sends `code_challenge`; the token request sends **`code_verifier`**. The Authorization Server verifies they match before issuing tokens. Possessing an intercepted **authorization code** without the matching verifier prevents exchanging it.

PKCE is vital for **public clients** (SPAs/native apps) and adds defense-in-depth for confidential clients when supported. **PKCE does not validate OIDC issuer/audience by itself**, nor does it allow disabling post-login CSRF tokens.

### 6.4. Authorization Codes Can Appear in Callback URLs

Having `code` in the query string under `response_mode=query` is part of the protocol design, yet still requires:

- Short TTL, single use; issuer binds the code to client, `redirect_uri`, and PKCE when used.
- HTTPS and exact redirect URIs; never leak codes to third-party sites, analytics, or logs.
- Appropriate `Referrer-Policy` and zero untrusted third-party scripts on callback pages that could read `location`.
- Never return access tokens or ID tokens directly in URL query strings unless governed by an explicitly secured flow.
- Never expose codes, ID tokens, or refresh tokens in error bodies, traces, or support tickets.

### 6.5. RP CSRF Tokens Follow a Different Lifecycle from `state`

In Spring Security session + form apps, `CsrfTokenRepository` manages expected tokens while browsers submit tokens in fields or headers. Across login/logout, sessions and CSRF tokens can rotate or clear, so **forms opened prior to login** may fail validation afterward.

Comparison table:

| Scenario | Required proof |
|---|---|
| OAuth callback from IdP | OAuth `state` + code/PKCE, OIDC token checks, correlation session |
| User profile update POST | Session auth + Spring CSRF token + authorization |
| OAuth token endpoint | Client authentication + authorization code + PKCE verifier per flow |
| M2M Bearer-only API | Bearer access token validation + scope/tenant authorization |
| SAML POST callback | SAML Response/Assertion signature, conditions, `InResponseTo`/`RelayState` per binding, replay cache |
| OIDC logout callback | Flow-specific checks (`state`, `id_token_hint`, logout token, etc.) |

## 7. Session Cookies: Which Attributes Make Flows Succeed or Fail?

### 7.1. Example Cookie Issued by the RP

~~~http
Set-Cookie: JSESSIONID=opaque-random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- **`Secure`:** sent only in qualifying HTTPS contexts; requires end-to-end TLS through the public edge.
- **`HttpOnly`:** hides the cookie from ordinary JS while browsers still attach it automatically; hence it does not replace CSRF.
- **`SameSite=Lax`:** allows cross-site top-level GET callbacks; blocks many cross-site POST and iframe contexts.
- **`Domain`:** omitting `Domain` keeps the cookie host-only; callbacks must land on that exact host.
- **`Path`:** `/login/oauth2/code/...` must fall inside cookie `Path`; a `Path=/web` cookie **will not** travel to `/login/...`.
- **`Max-Age`/`Expires`:** cookies can expire while a user spends time authenticating at the IdP.
- **Cookie name:** typically `JSESSIONID` on Servlet; `SESSION` or custom names on WebFlux/Spring Session depending on resolver/serializer.

### 7.2. Why Never Drop `HttpOnly` to "Debug Login"?

`state` correlation lives **server-side**, looked up via the browser-sent session ID. JavaScript never needs to read `JSESSIONID` for OAuth2 callbacks to succeed. If a callback lacks the cookie, inspect `SameSite`, `Domain`, `Path`, `Secure`, expiration, browser policies, and the public redirect URL—**never set `HttpOnly=false`**.

### 7.3. A Hostname Mismatch on Callback Drops the Session

Suppose the RP initiates login at `https://app.example.com`, yet the IdP is configured to redirect to `https://www.app.example.com`. If the cookie is **host-only** for `app.example.com`, the browser omits it when calling `www.app.example.com` even though both are same-site.

Similarly, an `http://app.example.com` callback loses `Secure` cookies and triggers mixed-content policies. Fix the **public URL, `redirect-uri`, and proxy forwarded host/scheme**, rather than widening `Domain` indiscriminately.

### 7.4. Post-Login Cookie Rotation Is a Security Control

Session fixation protection often rotates the session ID when transitioning from anonymous/pre-login to authenticated. Never assert "pre-login and post-login session IDs must match" as a test requirement. What must hold is that **the saved authorization request is resolved prior to authentication**, and afterward **the `SecurityContext` persists under the new cookie**.

Logout tests must prove the old session is no longer authenticated. Across multiple tabs, forms carrying pre-login/stale CSRF tokens may get `403`; never disable CSRF to accommodate stale forms.

### 7.5. SameSite Does Not Override Third-Party Cookie Blocking

Some browsers block or partition third-party cookies inside iframes even with `SameSite=None; Secure`. Top-level redirect flows face different constraints than iframe-based silent authentication.

For multi-app SSO, explicitly test:

- Top-level navigation to the IdP (IdP session in top-level context);
- Redirect callback back to the RP (RP cookie on GET/POST per `SameSite`);
- Iframe silent token renewal / SSO checks (prone to blocking);
- Iframe front-channel logout (dependent on unstable third-party cookie contexts).

## 8. `response_mode=query` vs. `response_mode=form_post`

### 8.1. Query-Based GET Callback

~~~http
HTTP/1.1 302 Found
Location: https://app.example.com/login/oauth2/code/corporate?code=C&state=S
~~~

The browser performs a **top-level GET** to the RP. With `SameSite=Lax` and matching scope, the browser usually sends the RP's cookie; Spring retrieves the saved authorization request, validates `state`, and exchanges the code.

**Callbacks need no CORS**, because they are browser navigations rather than JS `fetch` calls from the IdP reading RP responses. Never "add all IdP origins to CORS to make redirects work."

### 8.2. Form-Post POST Callback

~~~http
POST /login/oauth2/code/corporate HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded
Origin: https://login.identity.example

code=C&state=S
~~~

With `SameSite=Lax` RP cookies, browsers normally withhold the session cookie on **cross-site POSTs**. If the RP uses session-backed authorization request storage, correlation is lost.

When an IdP mandates `form_post`, you must address **three** requirements together:

1. **Cookie correlation:** `SameSite=None; Secure` may be needed for the callback session cookie, or an equivalently secure correlation mechanism tailored to the architecture.
2. **CSRF filter:** the incoming callback POST may be blocked by Spring's CSRF filter before the OAuth2 handler runs; exempt **only the exact protocol callback** rather than disabling CSRF broadly.
3. **Protocol handler:** your framework version/client implementation must support receiving `code`/`state` in **POST form data** and validating `state`/`nonce`/PKCE. Changing `SameSite` alone does not add `form_post` support to the OAuth2 Login filter.

### 8.3. Narrowly Scoping Any CSRF Exception on POST Callbacks

**Illustrative matcher—apply only after confirming the handler supports `form_post`:**

~~~java
import org.springframework.http.HttpMethod;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

RequestMatcher oidcPostCallback =
    new AntPathRequestMatcher(
        "/login/oauth2/code/corporate", "POST");

// Combined with HttpSecurity:
// .csrf(csrf -> csrf.ignoringRequestMatchers(oidcPostCallback))
~~~

This snippet **illustrates narrowing the exemption**, not a complete working `form_post` setup. Verify the handler, supported response modes, method, content type, client registration, session correlation, and token validation.

**Never do this:**

~~~java
.csrf(csrf -> csrf.disable())  // Wrong when the app still has browser session forms
~~~

**Never do this either:** `ignoringRequestMatchers("/login/**")` spanning all login, logout, and browser endpoints. Only protocol messages protected **alternatively by strict `state` and cryptographic validation** qualify for narrow exemptions.

### 8.4. SAML POST Binding: Same Cookie Issue, Different Protocol

SAML2 Web Browser SSO typically uses an IdP-initiated POST of a SAML Response to the Service Provider's **Assertion Consumer Service (ACS)**. When a cross-site POST meets a `SameSite=Lax` SP cookie, the SP can lose session-backed correlation.

In SAML, validation is **not OIDC `nonce`/PKCE**:

- Trusted IdP signature on the SAML Response/Assertion;
- `Issuer`, `AudienceRestriction`, `Destination`, and `Recipient`;
- `InResponseTo` matching the dispatched `AuthnRequest` when required by the flow;
- `NotBefore`/`NotOnOrAfter` and assertion ID replay cache;
- `RelayState` and SP-initiated correlation per binding/policy.

A SAML POST callback may also need a **narrow** CSRF exemption because valid SAML Responses carry their own protocol verification. Spring Security SAML2 login requires its dedicated endpoints/filters—**never use the OAuth2 state repository to validate SAML**. And if your app uses OIDC, never enable SAML just to "work around `SameSite`."

## 9. Login CSRF, Account Confusion, and Redirect Poisoning

### 9.1. Login CSRF Happens Outside Password Forms Too

An attacker can trick a victim's browser into logging into the RP under the **attacker's account**, causing the victim to enter sensitive data into that account. This is **login CSRF / session swapping**: the risk is binding the wrong **identity to the victim's browser**, not stealing cookies directly.

In OAuth2/OIDC login, `state`/correlation and callback checks prevent login CSRF. Custom callbacks that **skip `state`** to "fix `authorization_request_not_found`" open the door to injecting another session's authorization response.

### 9.2. Exact Redirect URIs and Open Redirects

Providers must enforce **exact registered redirect URIs** per protocol and client type rather than accepting arbitrary client-supplied hosts. Likewise, the RP must never redirect blindly to query parameters like `returnTo`/`next`:

~~~text
Unsafe:
  GET /login?returnTo=https://attacker.example/phishing
  -> login succeeds -> redirects to external host

Safer:
  returnTo comes from a local path allowlist like /dashboard or /orders
  -> canonicalize and reject schemes, hosts, or protocol-relative URLs
~~~

Review saved-request redirect handlers and proxy `Host`/`Forwarded` trust as well. Never substitute `Referer` or `Origin` for `state` when validating callbacks.

### 9.3. Multiple IdPs and Issuer Mix-Up

Applications supporting both `corporate` and `partner` registrations risk receiving a response from provider A and mistakenly processing it as provider B, or trusting client-supplied issuer discovery URLs.

Safeguards:

- Accept only a server-managed **`ClientRegistration` allowlist**.
- Correlate responses strictly to the **expected `registrationId`, `state`, `redirect_uri`, and `issuer`**.
- Verify ID token `iss`, `aud`, signature, and `nonce`/time claims per flow.
- Never auto-link accounts solely on an unverified email claim.
- Never equate users across two issuers solely by matching `sub` strings: canonicalize identity as **`issuer + subject`** paired with an explicit account-linking policy.
- For higher-risk multi-IdP setups, consider authorization response issuer identification (`iss`), JARM, or PAR where providers support them; never invent ad-hoc protocol checks.

## 10. Servlet Spring Security: Baseline OAuth2 Login Configuration

### 10.1. Dependencies by Role

A typical Spring Boot Servlet RP uses:

~~~text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-oauth2-client
spring-boot-starter-thymeleaf          (if rendering HTML)
spring-boot-starter-test              (test)
spring-security-test                  (test)
~~~

`spring-boot-starter-oauth2-client` and `oauth2Login()` serve the **client/RP**. If the app also acts as a **Resource Server** for Bearer APIs, that is a separate responsibility requiring `spring-boot-starter-oauth2-resource-server` on its own security chain.

### 10.2. ClientRegistration for OIDC

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          corporate:
            provider: corporate-idp
            client-id: ${CORPORATE_OIDC_CLIENT_ID}
            client-secret: ${CORPORATE_OIDC_CLIENT_SECRET}
            authorization-grant-type: authorization_code
            scope:
              - openid
              - profile
              - email
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
        provider:
          corporate-idp:
            issuer-uri: https://login.identity.example/realms/corporate
~~~

- Paths/issuers are illustrative; replace with a trusted IdP where the redirect URI is registered.
- `client-secret` applies to confidential clients and must come from a **secret manager or secure environment**, never committed to Git. Public clients use different client auth with PKCE.
- The `openid` scope enables OIDC; whether `email` is verified and how claims map to app roles must follow provider/mapping policies.
- `{baseUrl}` must resolve to the accurate **public HTTPS host/scheme** behind your proxy, never attacker-controlled forwarded headers.
- This registration uses `response_type=code`; avoid enabling implicit/hybrid flows unnecessarily.
- M2M `client_credentials` uses its own registration/policy and never creates browser login sessions.

### 10.3. HttpSecurity and Browser Session CSRF

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OidcServletLoginSecurity {

    @Bean
    SecurityFilterChain web(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/login", "/assets/**", "/error").permitAll()
                .requestMatchers("/dashboard", "/profile/**")
                    .authenticated()
                .anyRequest().authenticated()
            )
            .oauth2Login(login -> login
                .loginPage("/login")
                .defaultSuccessUrl("/dashboard", false))
            .logout(logout -> logout
                .logoutSuccessUrl("/login?logout"))
            // Browser sessions use cookies: keep CSRF enabled.
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

This uses the **default top-level GET callback** and default CSRF on unsafe browser requests. Custom login pages can link to `/oauth2/authorization/corporate`. Spring Security registers default OAuth2 Login redirect/callback filters automatically—never write a manual controller exchanging codes yourself.

**Note:** Setting `loginPage("/login")` requires providing `GET /login`. Leaving the default login page lets Spring render a generated provider chooser depending on registrations/context.

### 10.4. Custom Login Page

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
class LoginPageController {
    @GetMapping("/login")
    String login() {
        return "auth/login";
    }
}
~~~

~~~html
<!-- templates/auth/login.html -->
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Sign In</title>
</head>
<body>
  <h1>Sign In</h1>
  <a href="/oauth2/authorization/corporate">
    Continue with company account
  </a>
</body>
</html>
~~~

Initiating login with a **GET link** does not mutate business state. The OAuth2 Login filter handles the code/state callback; the link targets only a **configured `registrationId`**.

### 10.5. Post-Login Authorization Goes Beyond "Is Authenticated"

An OIDC principal may carry name, email, and groups/roles. Never assume every successfully logged-in user can access every tenant or resource.

- Map `issuer + sub` to internal accounts per policy.
- Check user active status, tenant membership, trusted domain/group claims, and provisioning/deprovisioning.
- Never grant admin privileges merely because `email` matches a pattern or an unverified IdP claim says so.
- Enforce service/method authorization per object ID rather than relying solely on `authenticated()`.
- When a user is deactivated at the IdP, evaluate session lifetimes, revalidation, and back-channel logout rather than assuming RP sessions vanish instantly.

## 11. Servlet: Cookie SameSite, CSRF, and the Authorization Request Repository

### 11.1. Spring Boot Session Cookie Policy

For a Servlet app whose cookies are managed by the container/Spring Boot:

~~~yaml
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /
~~~

**This example targets `code` + `query` callbacks.** Always inspect `Set-Cookie` received by real browsers, as Spring Session, custom cookie serializers, reverse proxies, or containers can override cookie settings. Never rely solely on YAML properties if another component issues cookies.

Verify:

- The cookie is issued **before redirecting to the IdP** so the RP can persist the expected OAuth2 authorization request.
- Cookie `Path=/` covers `/login/oauth2/code/corporate`.
- Cookie host/domain matches the public callback host.
- `Secure` works properly over HTTPS.
- `SameSite=Lax` supports **top-level GET callbacks**, though not cross-site `form_post` callbacks.
- Session TTL accommodates IdP sign-in, MFA, and consent without staying open indefinitely.
- Post-login session fixation protection and CSRF token lifecycles remain active.

### 11.2. Default Authorization Request Repository

Spring Security Servlet OAuth2 Login stores authorization requests in **`HttpSession`** via `HttpSessionOAuth2AuthorizationRequestRepository` by default (unless customized).

It holds everything needed to verify the callback, such as `state` and authorization request attributes; PKCE verifiers and nonces travel alongside per client/flow configuration.

~~~text
GET /oauth2/authorization/corporate
   -> HttpSession S stores expected authorization request
   -> browser redirects to IdP
   -> GET callback returns with cookie for S
   -> filter locates request for S
   -> compares state, proceeds to token exchange
~~~

Switching this chain to `SessionCreationPolicy.STATELESS` while keeping the session-backed repository breaks correlation and post-login `SecurityContext` persistence. **Never copy bearer-only API settings into an RP session login chain.**

### 11.3. Customizing the Repository

Spring exposes the `AuthorizationRequestRepository` API, e.g.:

~~~java
import org.springframework.security.oauth2.client.web.AuthorizationRequestRepository;
import org.springframework.security.oauth2.client.web.HttpSessionOAuth2AuthorizationRequestRepository;
import org.springframework.security.oauth2.core.endpoint.OAuth2AuthorizationRequest;

AuthorizationRequestRepository<OAuth2AuthorizationRequest> repository =
    new HttpSessionOAuth2AuthorizationRequestRepository();
~~~

Wired into `HttpSecurity` under the **authorization endpoint**:

~~~java
.oauth2Login(login -> login
    .authorizationEndpoint(auth -> auth
        .authorizationRequestRepository(repository)))
~~~

This is a **configuration snippet**; in real code, pass a lifecycle-appropriate instance into the chain and verify APIs for your version.

Any custom cookie-based/stateless repository must enforce **signing/encryption where needed, short expiration, `nonce`/`state` entropy, binding to the originating browser/client/provider, single-use semantics, and replay protection**. Never look up an authorization request solely by query `state` and trust the response without binding it to the browser that initiated the flow.

### 11.4. Post-Login Browser Forms Still Need Spring CSRF Tokens

After OIDC login, the app may render HTML:

~~~html
<form method="post" action="/profile">
  <input name="displayName" value="Alice">

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Update</button>
</form>
~~~

OAuth callback `state` **does not** replace `_csrf`; a valid login callback does not prove a later business POST originated from the RP's own page. Even with `SameSite=Strict`, same-site cross-origin and XSS scenarios keep `SameSite` from being sufficient as the sole CSRF defense.

### 11.5. Cookie Path Differs from Callback Path

Misconfigured example:

~~~http
Set-Cookie: JSESSIONID=S; Path=/web; Secure; HttpOnly; SameSite=Lax
~~~

When the callback hits `/login/oauth2/code/corporate`, a `Path=/web` cookie **is withheld**, causing `authorization_request_not_found`.

Fix: align cookie `Path` with the **entire RP auth lifecycle** or redesign correlation storage explicitly; never broaden `Domain` across all subdomains when only `Path` is wrong.

## 12. Redirect URIs, Reverse Proxies, and Host/Scheme Bugs

### 12.1. Keep One Consistent Public Origin

Deployment scenario:

~~~text
Browser public URL: https://app.example.com
Ingress:            terminates TLS and forwards internal HTTP
Spring backend:     http://spring-app:8080
OIDC redirect-uri:  https://app.example.com/login/oauth2/code/corporate
~~~

The IdP requires an exact match against the registered redirect URI. If Spring builds `{baseUrl}` as `http://spring-app:8080`, login fails with `redirect_uri_mismatch`, redirects to an unreachable internal host, or drops `Secure` cookies.

In Spring Boot, you can configure environment-appropriate forwarding:

~~~yaml
server:
  forward-headers-strategy: framework
~~~

This is safe only when a **trusted reverse proxy** strips/overwrites client-supplied forwarded headers. If Internet clients can reach the backend directly with spoofed `Forwarded`/`X-Forwarded-Host` headers, base URLs and redirects can be poisoned.

### 12.2. Header Flow Through the Proxy

~~~mermaid
flowchart LR
    B[Browser https://app.example.com] --> P[TLS reverse proxy]
    P -->|Host and trusted X-Forwarded-Proto=https| A[Spring app]
    A -->|302 provider authorize redirect_uri=https://app.example.com/...| B
    B --> I[IdP]
    I -->|302 callback HTTPS public host| B
    B --> P
    P --> A
~~~

**Checklist:**

1. The login page URL and callback URL share the **same public host** matching cookie scope.
2. Callback uses `https` and the exact `/login/oauth2/code/{registrationId}` path.
3. Context path, prefix, trailing slashes, and URL encoding match the IdP registration.
4. The proxy preserves `Cookie` on callbacks.
5. No HTTPS→HTTP downgrade strips `Secure` cookies.
6. Never forward `Authorization`, codes, or tokens to untrusted upstreams.
7. `Location` headers never contain attacker-controlled hosts.
8. Across multiple nodes, every node shares the authorization request/session store or uses reliable session affinity.

### 12.3. Never Fix `redirect_uri_mismatch` with Wildcards

Overly broad redirect URIs can leak authorization codes to unintended endpoints on that origin/path. Register **exact public redirect URIs** with the provider, one explicit registration per environment:

~~~text
Production:
  https://app.example.com/login/oauth2/code/corporate

Development:
  https://dev-app.example.test/login/oauth2/code/corporate

Avoid:
  https://*.example.com/*
  https://app.example.com/**
  http://arbitrary-host/...
~~~

Redirect URI matching is enforced by the Authorization Server per spec/profile; applications should never expect wildcard matching or bounce codes onward via open redirect query params.

### 12.4. Load Balancers and Session Correlation

If login initiation hits **node A** while the callback hits **node B**, and the authorization request lives only in node A's local `HttpSession`, node B fails to find the request.

Intentional remedies:

- Supported shared session store (such as Spring Session with an appropriate backing store);
- Session affinity when operational and failover trade-offs are acceptable;
- Purpose-built correlation repository ensuring replay protection, expiration, and browser binding;
- Consistent TTL, serialization, cookie scope, and key rotation across nodes.

Never turn off `state` checks or move correlation into an unauthenticated global map to silence multi-node errors.

## 13. Federated Logout: Local, RP-Initiated, and Back-Channel

### 13.1. Local Logout Is First and Foremost an RP Mutation

When browsers use session cookies, **`POST /logout`** normally requires a **Spring CSRF token**. Local logout clears the RP's `SecurityContext`, session, and cookies per configuration. Sample HTML:

~~~html
<form method="post" action="/logout">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Log Out</button>
</form>
~~~

With CSRF enabled, `GET /logout` may render a confirmation screen instead of terminating the session immediately. Never turn logout into a side-effecting GET just for link convenience: cross-site navigations or prefetches could trigger forced logout.

Local logout **does not guarantee** the IdP's SSO session ended. Users may be logged right back in if the IdP SSO session remains active.

### 13.2. OIDC RP-Initiated Logout

OIDC RP-Initiated Logout redirects the browser to the provider's end-session endpoint with parameters like `id_token_hint` and `post_logout_redirect_uri` when supported.

Spring Security Servlet provides:

~~~java
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.oidc.web.logout.OidcClientInitiatedLogoutSuccessHandler;
import org.springframework.security.web.authentication.logout.LogoutSuccessHandler;

LogoutSuccessHandler oidcLogoutSuccessHandler(
        ClientRegistrationRepository registrations) {

    OidcClientInitiatedLogoutSuccessHandler handler =
        new OidcClientInitiatedLogoutSuccessHandler(registrations);

    handler.setPostLogoutRedirectUri("{baseUrl}");
    return handler;
}
~~~

Wire this into `.logout(logout -> logout.logoutSuccessHandler(...))` once `ClientRegistrationRepository`, IdP metadata/end-session endpoint, and a CSRF-protected logout form are in place.

**Practical conditions:**

- The IdP must advertise/support compatible RP-initiated logout.
- `post_logout_redirect_uri` usually must be pre-registered/allowlisted at the provider.
- The RP must handle local session invalidation cleanly even if IdP logout fails or times out.
- IdP and RP `SameSite` cookies affect the return navigation; browser privacy policies can vary.
- Never log or leak `id_token_hint` in analytics or support URLs; let the handler/protocol manage parameter transmission.
- RP-initiated logout does not automatically clear sessions at **other RPs** sharing the IdP.

### 13.3. Front-Channel Logout and Iframes

An IdP may issue front-channel logout notifications by loading each RP's logout URI in the browser, often inside an **iframe**. Inside a cross-site iframe, browsers typically withhold `SameSite=Lax`/`Strict` RP cookies, and third-party cookie blocking can even block `None; Secure` contexts.

Therefore, **never assume front-channel logout can always read the session cookie**. Verify provider support, target browsers, session binding, and request protection models.

### 13.4. Back-Channel Logout Is Not a Browser CSRF Form

OIDC Back-Channel Logout sends a **server-to-server** message from the IdP to the RP carrying a **logout token JWT**, not a user-submitted form with `_csrf`.

The RP must validate the protocol logout token: signature, `iss`, `aud`, `iat`, `events` matching the required event URI, `sid` or `sub`, replay/`jti` when present, and profile rules; then map reliably to the sessions to invalidate. **Never** omit authentication/validation on back-channel endpoints merely because browser cookies/CSRF do not apply.

If exempting a server-to-server POST endpoint from CSRF, exempt **only its exact matcher and enforce full protocol token validation**—never disable CSRF across `/logout/**`.

### 13.5. Never Confuse Logout Tokens with CSRF, state, or ID Tokens

- **CSRF token:** protects user-initiated POST logout forms at the RP.
- **OIDC `state`:** protects authorization response correlation; not a logout token.
- **ID token:** attests authentication; may serve as `id_token_hint` in RP-initiated logout.
- **Back-channel logout token:** specialized logout notification JWT with dedicated `events` claims—not an access token.
- **Refresh tokens:** have independent revocation lifecycles and are not automatically revoked by local RP logout unless provider revocation is invoked.

## 14. HTTP Security Headers and Browser Policies During Login

### 14.1. CSP Protects RP HTML, Not Protocol Token Validation

Emit CSP on **actual login/dashboard HTML** rendered by the browser, for example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; form-action 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
~~~

This policy is **directional**; if forms submit cross-origin to an IdP or scripts load from approved domains, adapt directives carefully. `form-action 'self'` does not block **302 top-level redirects** to the IdP, yet can restrict cross-origin form submissions. `connect-src` governs `fetch`/XHR rather than full-page redirects.

Never add `'unsafe-inline'` or allowlist arbitrary script origins just to make login work; use nonces/hashes and vet frontend libraries.

### 14.2. HSTS and HTTPS

Both RP and IdP must run HTTPS with valid certificates. `Strict-Transport-Security` instructs browsers to enforce HTTPS for the host per policy, yet keep in mind:

- `includeSubDomains`/preload impacts every subdomain—enable only when infrastructure is ready.
- Reverse proxies often emit HSTS; inspect HTML responses **through the public edge**, not just Spring directly.
- HSTS does not replace CSRF, `state`/`nonce`/PKCE, or OAuth token validation.
- Never assume M2M HTTP clients honor browser HSTS; always verify TLS certificates directly.

### 14.3. Referrer-Policy, Caching, and Logging

Query-mode callbacks carry **`code` and `state`** in the URL. Edge, logging, and analytics layers must avoid leaking them externally.

Apply `Referrer-Policy: no-referrer` on sensitive callback/HTML responses, exclude third-party scripts from callback pages, and prevent public caching of callback responses. `Cache-Control: no-store` fits login and token-related responses.

In logs:

- Never log raw authorization codes, code verifiers, ID/access/refresh tokens, session cookies, CSRF tokens, or client secrets.
- Safe fields include correlation IDs, allowlisted `registrationId`, error categories, HTTP statuses, IdP issuer IDs, and timing.
- Redact `code`, `state`, `id_token`, and signed query parameters in proxy/access logs, traces, and error reporters.
- Never return full stack traces or sensitive token claims to browsers on login failure.

### 14.4. Security Headers Cannot Fix a SameSite POST Callback

A strict CSP on the RP will not convince a browser to attach a `SameSite=Lax` cookie to a cross-site `form_post` callback. Nor will a permissive `Access-Control-Allow-Origin` cause session cookies to appear on navigations. Always fix the root **cookie policy, response mode, repository, and callback handler**.

## 15. When One System Has Both Browser Login and Resource Server APIs

An app may use OAuth2 Login sessions for `/web/**` while accepting Bearer JWTs on `/api/m2m/**`. Split chains by credential contract:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain m2m(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/m2m/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.POST, "/api/m2m/jobs")
                .hasAuthority("SCOPE_jobs:write")
            .anyRequest().authenticated())
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .formLogin(AbstractHttpConfigurer::disable)
        .httpBasic(AbstractHttpConfigurer::disable)
        .oauth2ResourceServer(oauth -> oauth
            .jwt(Customizer.withDefaults()))
        .csrf(AbstractHttpConfigurer::disable)
        .build();
}

@Bean
@Order(2)
SecurityFilterChain browser(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .anyRequest().authenticated())
        .oauth2Login(Customizer.withDefaults())
        .csrf(Customizer.withDefaults())
        .build();
}
~~~

This is an **alternative snippet** for a hybrid app—never place it alongside another config defining duplicate chains without explicit ordering. The browser chain retains sessions, `state`, and CSRF; M2M exempts CSRF **only after verifying cookie-only requests cannot authenticate on that chain**. Ensure `/login/oauth2/code/**` routes into the **browser chain** containing OAuth2 Login filters.

**Common mistake:** Applying `SessionCreationPolicy.STATELESS` globally and wondering why `state`/authorization requests disappear, or giving the bearer matcher too broad a path so OAuth callbacks hit a `401` entry point instead of OAuth2 Login.

## 16. Reactive/WebFlux: OAuth2 Login and WebSession

### 16.1. Security Model Stays Identical on Reactor

From the browser's viewpoint, `SameSite`, cross-site GET/POST callbacks, IdP cookies, CORS, and XSS **do not change**. Only the backend Spring classes differ:

| Role | Servlet / Spring MVC | Reactive / Spring WebFlux |
|---|---|---|
| Security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Session | `HttpSession` | `WebSession` |
| Session ID cookie | Servlet/container/Spring Session | `CookieWebSessionIdResolver` or Spring Session |
| OAuth2 authorization request | `HttpSessionOAuth2AuthorizationRequestRepository` default | `WebSessionOAuth2ServerAuthorizationRequestRepository` default |
| OAuth2 login filter | OAuth2 Login Servlet filters | Reactive OAuth2 Login WebFilters |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| CSRF repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| Client registration repo | `ClientRegistrationRepository` | `ReactiveClientRegistrationRepository` |
| JWT / ID token validation | OAuth2/OIDC login clients | Reactive OAuth2/OIDC login clients |
| HTTP testing | `MockMvc` | `WebTestClient` |

**Common mistake:** Setting `NoOpServerSecurityContextRepository`/stateless on a WebFlux RP and expecting `WebSession` correlation and browser login sessions to keep working. Reserve no-op repositories strictly for **bearer-only API chains**, never OIDC Login chains.

### 16.2. Reactive Security Chain for Browser Login

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class OidcReactiveLoginSecurity {

    @Bean
    SecurityWebFilterChain web(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**", "/error")
                    .permitAll()
                .pathMatchers("/dashboard", "/profile/**")
                    .authenticated()
                .anyExchange().authenticated())
            .oauth2Login(Customizer.withDefaults())
            // Uses WebSession cookies: CSRF must stay enabled for POSTs.
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

`ClientRegistration` in `application.yml` uses the same `spring.security.oauth2.client.registration...` structure when Boot auto-configures the reactive stack.

**Conditions:** The IdP supports OIDC authorization code flow, WebFlux OAuth2 Login repositories/callbacks are configured properly, and `state`/`nonce`/PKCE validation runs per version. When customizing login pages or redirect endpoints, keep login links, filter matchers, and IdP redirect registrations aligned.

### 16.3. WebSession Cookie Policy with CookieWebSessionIdResolver

On Spring Framework versions supporting `addCookieInitializer`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class OidcReactiveSessionCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
            new CookieWebSessionIdResolver();

        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(cookie -> cookie
            .path("/")
            .httpOnly(true)
            .secure(true)
            .sameSite("Lax"));

        return resolver;
    }
}
~~~

This targets **top-level GET callbacks**. If Spring Session provides a cookie serializer or another `WebSessionIdResolver` is active, cookie attributes may live there instead. Always inspect `Set-Cookie` on the public HTTPS URL.

When an IdP sends a cross-site `form_post` callback, a `SameSite=Lax` RP cookie may be omitted, causing the reactive authorization request in `WebSession` to go missing. Never disable `CsrfWebFilter` globally to mask it.

### 16.4. WebSession Authorization Request Repository and Publishers

Reactive OAuth2 login stores authorization requests inside **`WebSession`**. Callbacks must retrieve the expected `state` and attributes through the reactive repository—never call blocking `HttpSession` or mix Servlet OAuth2 filters into WebFlux.

If implementing a custom repository for complex flows, guarantee:

- Isolation across browsers and sessions;
- High `state` entropy, expiration, and single-use enforcement;
- Correlation to the exact `issuer`, `registrationId`, and `redirect_uri`;
- Protection of code verifiers and OIDC `nonce` values;
- Replay and race-condition handling in reactive storage;
- Zero blocking DB/network calls on the event loop.

### 16.5. Reactive Controller Protecting Post-Login Routes

Example returning only the current username without leaking tokens:

~~~java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveUserInfoController {

    @GetMapping("/profile/me")
    Mono<Map<String, String>> me(ServerWebExchange exchange) {
        return exchange.getPrincipal()
            .map(p -> Map.of("username", p.getName()));
    }
}
~~~

This endpoint returns just the name for illustration. In production, decide carefully which attributes to expose, avoid leaking entire OIDC ID tokens or sensitive claims, and enforce object-level authorization in services.

## 17. Reactive OIDC Logout and Differences from Servlet

### 17.1. Local Logout Remains a State-Changing Operation

When users carry `WebSession` cookies, POST logout normally requires a CSRF token validated by `CsrfWebFilter`. SPAs can send it in a header, while HTML forms embed a hidden field from the view model. Whether logout invalidates the entire `WebSession` or clears only `SecurityContext` depends on configured logout handlers. **Test authenticated access after logout** rather than inferring success solely from a redirect.

### 17.2. Reactive RP-Initiated Logout Handler

Spring Security Reactive provides:

~~~java
import org.springframework.security.oauth2.client.registration.ReactiveClientRegistrationRepository;
import org.springframework.security.oauth2.client.oidc.web.server.logout.OidcClientInitiatedServerLogoutSuccessHandler;
import org.springframework.security.web.server.authentication.logout.ServerLogoutSuccessHandler;

ServerLogoutSuccessHandler oidcLogoutSuccessHandler(
        ReactiveClientRegistrationRepository registrations) {

    OidcClientInitiatedServerLogoutSuccessHandler handler =
        new OidcClientInitiatedServerLogoutSuccessHandler(registrations);

    handler.setPostLogoutRedirectUri("{baseUrl}");
    return handler;
}
~~~

Wire into `ServerHttpSecurity.logout(logout -> logout.logoutSuccessHandler(handler))` per your version/security setup. This is a **helper snippet**, not a full class with dependency wiring.

The provider must advertise an end-session endpoint and allowlist the post-logout redirect URI. Once redirected back to the RP, the old browser session must stay unauthenticated; if the user immediately logs back in because the IdP SSO session is still active, distinguish local logout from full federated logout.

### 17.3. Reactive Back-Channel Logout

When implementing OIDC back-channel logout, incoming server-to-server POSTs must pass through a handler/filter that **verifies the logout token per specification**, maps `sid`/`sub` to the user's `WebSession`, and invalidates it. Never write a `@PostMapping("/logout")` accepting an arbitrary JSON `userId` and wiping that user's sessions.

If exempting back-channel callbacks from CSRF, exempt **only that protocol endpoint** with full token validation while keeping `CsrfWebFilter` active on browser form POSTs.

## 18. SPA, BFF, and Silent SSO: Architectural Choices That Change Cookie Flows

### 18.1. Server-Side Spring RP vs. SPA Public Client

**Model A — Server-side RP / Backend for Frontend (BFF):**

~~~text
Browser -- session cookie --> Spring RP/BFF
Spring RP/BFF -- code exchange + client auth --> IdP
Spring RP/BFF -- access token (server-side) --> Resource API
~~~

The browser typically holds only the BFF session cookie, so unsafe browser requests **require CSRF**. Authorization codes, ID tokens, and refresh tokens stay out of JavaScript, reducing direct token exposure risks.

**Model B — SPA as an OAuth Public Client:**

~~~text
Browser SPA -- authorization code + PKCE --> IdP
Browser SPA -- Authorization: Bearer access token --> Resource API
~~~

The SPA manages PKCE, `state`, and token lifecycles using a vetted SDK; the Resource API can stay bearer-only and exempt from CSRF **if zero cookie fallbacks exist**. However, JS-held tokens remain exposed to XSS/token theft—neither `localStorage` nor memory makes them immune on its own.

### 18.2. Where Does CORS Apply?

| Request | Browser CORS applies? | Why? |
|---|---|---|
| RP top-level `302` redirect to IdP | **No CORS needed** | Navigation, not a JS fetch reading a response |
| IdP top-level GET callback to RP | **No CORS needed** | Navigation back to RP |
| IdP `form_post` callback via HTML form | **No CORS for form navigation** | Subject to `SameSite` and CSRF/protocol handler |
| Spring RP backend calling token endpoint | **No browser CORS** | Server-to-server |
| SPA JS calling cross-origin API | **Yes** | Cross-origin browser fetch/XHR |
| SPA JS calling IdP token endpoint | **Yes if provider supports this flow** | Browser CORS on token endpoint; public client design |
| M2M service using HTTP client | **No browser CORS** | Client does not enforce browser SOP/CORS |
| Front-channel logout iframe | Subject to browser embedding/cookie policies | Governed primarily by iframe/cookie/header rules, not API CORS |

Never set `Access-Control-Allow-Origin: *` on RP callbacks hoping to fix a dropped `SameSite` cookie—those layers address completely different mechanisms.

### 18.3. Silent Authentication in Iframes and Third-Party Cookies

Legacy SPA SDKs sometimes hit the authorize endpoint silently inside a hidden iframe for SSO checks, relying on the IdP's session cookie in a third-party context.

When browsers block third-party cookies or iframes, silent SSO can fail even though **top-level redirect login still works**. Never disable `state`/`nonce` or downgrade `SameSite` inappropriately to mask it; instead, move to top-level navigation, compliant refresh token rotation, or a BFF matching your IdP and current browser privacy controls.

### 18.4. Login Popups and Callbacks

If signing in via popup windows, inspect response modes, opener/origin messaging, and cookie policies carefully:

- Never call `postMessage(..., "*")` to send codes or tokens to arbitrary origins; specify exact target origins and validate `event.origin`.
- Never leave access/refresh tokens in uncontrolled window URLs or fragments.
- Close popups only on verified authentication states without race conditions.
- Session cookies and `SameSite` are still governed by the browser; popups do not magically make cross-site POST callbacks carry cookies.
- Popup blockers, mobile UX, and IdP policies often make simple top-level redirects more reliable.

## 19. Telling Protocol Errors Apart from Lost Cookies

### 19.1. Typical Symptoms

| Signal | Likely cause | Check first |
|---|---|---|
| `authorization_request_not_found` | Callback cannot find expected request in session | Was RP cookie sent? `SameSite`/`Domain`/`Path`? Shared session store? |
| `invalid_state_parameter` / state mismatch | Wrong/reused/expired `state` or broken correlation | Session context, replay, multiple tabs, provider/registration |
| `redirect_uri_mismatch` at IdP | Spring-built URI differs from registered URI | Public HTTPS host/scheme/port/path, forwarded headers |
| `invalid_grant` on code exchange | Code expired, reused, or `redirect_uri`/PKCE verifier mismatch | Token endpoint error, code age, session state |
| `invalid_client` | Wrong/missing client secret or auth method | Client registration, secret rotation, token endpoint auth |
| `invalid_id_token` | Invalid signature, issuer, audience, `nonce`, or timestamps | Trusted issuer/JWKs, claim validation, clock skew |
| Login returns then immediately redirects back to IdP | Session failed to persist post-login | Post-login `Set-Cookie`, cookie `Path`/`SameSite`/`Secure`, `SecurityContext` |
| Only `form_post` fails while `query` succeeds | `Lax` cookie omitted on cross-site POST; handler/CSRF POST | Response mode + Network `Cookie` + narrow CSRF exception |
| Only iframe silent SSO fails | Third-party cookies blocked or IdP framing headers | Browser privacy policy, CSP, framing headers |
| Only one browser fails | Differing cookie defaults, partitioning, or `SameSite` behavior | Compare full HAR/request chains per browser; never assume defaults |
| Fails only after slow MFA | Pre-login session/authorization request TTL expired | Session TTL, store eviction, long IdP flows |
| Fails intermittently across nodes | Expected authorization request stored only on another node | Shared session store/affinity, serializer, cookies |
| Callback host drops `www` or uses wrong scheme | Host-only/`Secure` cookie omitted on callback | Public redirect URI, proxy rewriting |
| Business POST after login returns `403` | Stale/missing CSRF token, not OAuth `state` | Fetch fresh session-bound token post-login |
| `GET /logout` drops session unexpectedly | Customized logout GET has side effects | Switch to POST with CSRF or GET confirmation page |
| Local logout followed by instant passwordless re-login | IdP SSO session is still active | RP vs. IdP logout scope, RP-initiated logout |
| Front-channel logout fails to clear RP session | Iframe omits RP cookie | `SameSite`/3PC limits, provider support, back-channel alternative |
| Back-channel logout returns `403` CSRF | Protocol POST endpoint hit CSRF filter | Narrow matcher exemption + verified logout token |
| `state` appears in access logs | Proxy logs full redirect/callback query strings | Redact `code`/`state`/tokens; keep secrets out of telemetry |
| Provider A login maps to Provider B account | Account-linking or `issuer`/`sub` confusion | Canonicalize by `issuer + sub` and registration correlation |
| Browser shows CORS error on API after login | Cross-origin SPA API fetch, not login callback | Preflight/credentials/CORS—do not change OAuth `state` |
| `invalid_nonce` | Expected `nonce` mismatches ID token `nonce` | OIDC flow, replay, sessions, provider config |

### 19.2. Distinguishing State Errors from CSRF Errors

~~~text
Case A — Callback:
  GET /login/oauth2/code/corporate?code=...&state=...
  -> OAuth login filter looks up expected authorization request
  -> wrong/missing state -> authentication failure
  -> NOT a business POST CSRF failure

Case B — Form update:
  POST /profile Cookie: JSESSIONID=S
  missing X-CSRF-TOKEN/_csrf
  -> Spring CsrfFilter/CsrfWebFilter returns 403
  -> NOT an OAuth state mismatch

Case C — IdP form_post:
  POST callback from IdP
  -> browser may omit SameSite=Lax cookie
  -> CSRF filter may return 403 OR repository lacks expected request
  -> must fix browser cookie, callback matcher, AND protocol validation
~~~

**Never try to solve all three with `csrf.disable()` or by dropping `state` validation.** Fix each failure on its own layer.

## 20. Federated Login Security Test Matrix

Testing properly requires separating **OAuth/OIDC protocol checks**, **cookies/browser behavior**, **post-login app protections**, **logout**, and **infrastructure**. A single passing test never proves the whole flow.

| ID | Test case | What to prove |
|---|---|---|
| **SSO-01** | `GET /oauth2/authorization/corporate` | Redirects to trusted issuer with random `state` and exact `redirect_uri` |
| **SSO-02** | RP initiates login | Expected authorization request binds cleanly to browser/session |
| **SSO-03** | IdP returns valid `code` + `state` via GET | Callback carries cookie, validates `state`, and exchanges code |
| **SSO-04** | Callback missing `state` | Rejected; no authenticated session created |
| **SSO-05** | Callback with mismatched `state` | Rejected; no login |
| **SSO-06** | Replaying already-used `code`/`state` | Rejected; cannot log in twice |
| **SSO-07** | Session A's `state` submitted with session B's cookie | Rejected; no session swapping |
| **SSO-08** | Expired/used authorization code | Token endpoint rejects; RP does not authenticate |
| **SSO-09** | Wrong PKCE verifier | Code exchange rejected |
| **SSO-10** | OIDC ID token with wrong `nonce` | RP rejects |
| **SSO-11** | ID token with wrong `iss` | RP rejects |
| **SSO-12** | ID token with wrong `aud`/`azp` where applicable | RP rejects |
| **SSO-13** | ID token with invalid signature or untrusted key | RP rejects |
| **SSO-14** | Expired ID token or premature `nbf` | RP rejects |
| **SSO-15** | Callback URI with wrong scheme/host/path | Provider/RP rejects or correlation fails |
| **SSO-16** | `Lax` cookie on cross-site top-level GET callback | Cookie arrives at RP when scope/`Secure` align |
| **SSO-17** | `Strict` cookie on cross-site GET callback | Do not rely on cookie arriving during navigation |
| **SSO-18** | `Lax` cookie on cross-site `form_post` | Cookie normally withheld; fails safely |
| **SSO-19** | `form_post` with supported cookie/handler | Full `state`/`nonce`/PKCE verified; narrow CSRF exemption only |
| **SSO-20** | Cookie omitted due to wrong `Path`/host | Never bypass `state`; fails cleanly on missing correlation |
| **SSO-21** | Callback after session TTL expires | Rejected once expected request is gone |
| **SSO-22** | Callback lands on a different node | Shared session store or affinity preserves correlation |
| **SSO-23** | Two IdPs in the same app | `state`/issuer/registration/account linking never mix |
| **SSO-24** | Two flows in two tabs | No identity confusion; concurrency/replay handled safely |
| **SSO-25** | Post-login session rotation | New cookie active; pre-login session no longer valid |
| **SSO-26** | Business POST missing CSRF | Rejected with zero side effects |
| **SSO-27** | Business POST with wrong/stale CSRF | Rejected with zero side effects |
| **SSO-28** | Business POST with valid CSRF | Still enforces user/tenant authorization |
| **SSO-29** | Attacker's OAuth callback forced into victim's browser | Login blocked by `state`/correlation mismatch |
| **SSO-30** | Silent iframe login with 3PC blocked | Fails safely with clean UX fallback |
| **SSO-31** | Local POST logout missing CSRF | Not forcibly logged out |
| **SSO-32** | Local POST logout with valid CSRF | RP session is no longer authenticated |
| **SSO-33** | RP-initiated logout | Allowlisted provider/redirect handled properly |
| **SSO-34** | Front-channel logout without third-party cookies | Does not falsely assume session was invalidated |
| **SSO-35** | Forged back-channel logout JWT | Rejected; never invalidates someone else's session |
| **SSO-36** | Proxy logs query callback | `code`/`state`/tokens redacted |
| **SSO-37** | RP behind HTTPS proxy | Redirects use public HTTPS scheme/host/path |
| **SSO-38** | Spoofed `Forwarded` headers | Cannot steer redirects to attacker host |
| **SSO-39** | Bearer M2M API receives browser cookie only | Does not authenticate cookie-only on bearer-only chain |
| **SSO-40** | Post-login `returnTo` outside allowlist | No open redirect |

**For negative cases**, assert additionally that no authenticated session was created, no account was mis-linked, no business data was written, no codes/ID tokens leaked, and no other user's session was terminated.

## 21. Servlet MockMvc: Testing UI Security and Authorization Initiation

### 21.1. `oidcLogin()` Tests Post-Login Flows, Not the Full Protocol

Assuming `GET /dashboard` returns `200` and `POST /profile` updates cleanly and redirects:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OidcServletUiTests {

    @Autowired MockMvc mvc;

    @Test
    void unauthenticatedDashboardRedirects() throws Exception {
        mvc.perform(get("/dashboard"))
            .andExpect(status().is3xxRedirection());
    }

    @Test
    void mockOidcUserCanViewDashboard() throws Exception {
        mvc.perform(get("/dashboard").with(oidcLogin()))
            .andExpect(status().isOk());
    }

    @Test
    void businessPostStillNeedsCsrf() throws Exception {
        mvc.perform(post("/profile")
                .with(oidcLogin())
                .param("displayName", "Must Not Save"))
            .andExpect(status().isForbidden());
    }

    @Test
    void businessPostWithCsrfCanProceed() throws Exception {
        mvc.perform(post("/profile")
                .with(oidcLogin())
                .with(csrf())
                .param("displayName", "Alice New"))
            .andExpect(status().is3xxRedirection());
    }
}
~~~

`oidcLogin()` injects a mock OIDC principal/authentication in tests. It **skips provider OIDC redirects, `state`/`nonce`/PKCE, ID token signature validation, `SameSite`, and session persistence**. Controllers/services still need proper fixtures and authorization; `200`/`302` reflect assumed app contracts.

### 21.2. GET Initiating Authorization Redirect and Creating Correlation

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OidcAuthorizationRedirectTests {

    @Autowired MockMvc mvc;

    @Test
    void authorizationEndpointCreatesSessionAndRedirects()
            throws Exception {

        MvcResult result = mvc.perform(
                get("/oauth2/authorization/corporate"))
            .andExpect(status().is3xxRedirection())
            .andReturn();

        String location =
            result.getResponse().getHeader("Location");

        assertNotNull(location);
        assertTrue(location.startsWith(
            "https://login.identity.example/"));
        assertTrue(location.contains("state="));
        assertTrue(location.contains("redirect_uri="));

        MockHttpSession session = (MockHttpSession)
            result.getRequest().getSession(false);
        assertNotNull(session);
    }
}
~~~

**Assumptions:** The test profile defines `ClientRegistration corporate` pointing at the sample authorization URL; stubbing IdP discovery/JWKs may be needed offline. If using a custom cookie/stateless authorization request repository, adapt the `HttpSession` assertion to inspect your custom store.

This test **only verifies initiation**; it neither exercises callbacks nor validates token signatures.

### 21.3. HTTP Integration with a Test IdP Validates the Full Protocol

A complete integration run:

1. Stand up a test IdP/issuer, authorize endpoint, token endpoint, and test JWKS keys.
2. Call `GET /oauth2/authorization/corporate`, keep the **session cookie**, and extract `state`/PKCE challenge from `Location` in the test without logging secrets.
3. Mint a **single-use** authorization code bound to the right client, `redirect_uri`, and challenge.
4. Send callback `GET /login/oauth2/code/corporate?code=...&state=...` with the **same session**.
5. Have the token endpoint return an ID token signed with the test key and valid `iss`/`aud`/`nonce`/`exp`.
6. Verify the RP session becomes authenticated and redirects into the app.
7. Test wrong `state`/`nonce`/`issuer`/`audience`/key/expiry, code replay, wrong verifier, session A/B swap, and missing cookie.
8. Negative cases must **create zero login sessions** and cause zero business side effects.

**Never** use `with(oidcLogin())` to claim steps 3–6 work, because it bypasses every protocol layer under test.

### 21.4. MockMvc Does Not Simulate the SameSite Algorithm

`MockMvc` lets you attach cookies manually to any request. It **does not decide** whether a browser strips a `SameSite=Lax` cookie from a cross-site POST or keeps it on a top-level GET. Therefore, `SameSite` testing requires a **real browser engine** over HTTPS RP/IdP origins or equivalent browser automation. `MockMvc` can verify server behavior **when a cookie is missing**, not why browsers withhold cookies.

## 22. Reactive WebTestClient: OIDC Principals and WebSession Correlation

### 22.1. `mockOidcLogin()` Tests Post-Login Security

Using `spring-security-test` for WebFlux with the Reactive `/profile/me` endpoint:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockOidcLogin;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class OidcReactiveUiTests {

    @Autowired ApplicationContext context;

    WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void mockOidcPrincipalCanReadProfile() {
        client().mutateWith(mockOidcLogin())
            .get().uri("/profile/me")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void anonymousPrincipalCannotReadProfile() {
        client()
            .get().uri("/profile/me")
            .exchange()
            .expectStatus().is3xxRedirection();
    }
}
~~~

`mockOidcLogin()` injects a fake principal for post-login tests—it **never verifies callback `state`, ID token signatures, PKCE, `nonce`, `redirect_uri`, `WebSession` persistence, or browser `SameSite`**.

### 22.2. Reactive Business POSTs Still Enforce CSRF

Assuming a fixture `POST /profile` returning `204` when authorized:

~~~java
import org.springframework.http.MediaType;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;

@Test
void postWithoutCsrfFailsEvenWithOidcPrincipal() {
    client().mutateWith(mockOidcLogin())
        .post().uri("/profile")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"displayName\":\"Must Not Save\"}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void postWithCsrfCanReachController() {
    client().mutateWith(mockOidcLogin())
        .mutateWith(csrf())
        .post().uri("/profile")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"displayName\":\"Alice New\"}")
        .exchange()
        .expectStatus().isNoContent();
}
~~~

Add these **test methods to a class defining `client()` and imports**, with `POST /profile` as a **hypothetical fixture endpoint**. Positive tests also rely on business authorization/validation; negative tests must confirm database state stays unchanged.

### 22.3. WebSession Callback with Two Clients

~~~text
Client A:
  GET /oauth2/authorization/corporate
    -> authorization request A, WebSession cookie SESSION=A
  GET /login/oauth2/code/corporate?code=C_A&state=S_A
    + Cookie SESSION=A
    -> logs in if test provider and validation succeed

Client B:
  GET callback with Cookie SESSION=B + state=S_A + code C_A
    -> expected authorization request A not found; rejected

Client A:
  Reuse code C_A/state S_A
    -> cannot log in a second time due to single-use code/state

Client A:
  POST form_post when browser withholds SameSite=Lax cookie
    -> cannot assume expected request remains available
~~~

`WebTestClient` can pass cookies explicitly, yet **never runs `SameSite` or third-party cookie rules**. Browser automation covers that layer.

### 22.4. Integration Must Verify Storage and Non-Blocking Behavior

- Authorization request hits node A, callback hits node B with a shared `WebSession` store;
- Session expires during slow IdP MFA/consent;
- Real ID token has wrong issuer, audience, `nonce`, expiry, or signature;
- Two parallel flows never mix `state` or providers;
- Custom reactive handlers never invoke blocking HTTP clients on the event loop;
- Logout clears the `WebSession` accurately, and forged back-channel logout tokens never terminate other sessions.

## 23. Browser E2E: SameSite and Redirects Over Real HTTPS

### 23.1. Configure Two Genuinely Different Sites

~~~text
Relying Party: https://app.example.test
Test IdP:      https://login.other.test
~~~

These hostnames are illustrative and need valid test DNS/hosts and TLS certificates. To evaluate cross-site behavior, IdP and RP must belong to **two different schemeful sites**, not merely different ports.

Two browser tabs in the same profile **share cookies**; use **two separate browser contexts/cookie jars** to test two independent sessions.

### 23.2. Top-Level GET Callback with Lax

1. Open the HTTPS RP and open DevTools Network/Storage.
2. `GET /oauth2/authorization/corporate`: verify redirect to the expected IdP and creation of expected `state`.
3. Inspect the RP cookie (if issued) for `Secure; HttpOnly; SameSite=Lax; Path=/` and accurate `Domain`/expiry.
4. Complete IdP sign-in via top-level navigation and receive the `302` GET callback.
5. In Network DevTools for the **callback request**, confirm whether the browser attached the RP cookie.
6. Confirm the RP verifies `state`, validates tokens, and creates an authenticated user session.
7. Submit a business POST with a CSRF token: succeeds per permissions; submit without token: rejected with zero data changes.
8. Observe post-authentication cookie rotation; never demand pre- and post-login IDs stay identical.

**Never** check `document.cookie` for `HttpOnly` session cookies, since JS cannot see them.

### 23.3. Lax + `form_post` Must Fail Safely When Cookies Are Dropped

1. Configure the test IdP to use `response_mode=form_post`.
2. Keep `SameSite=Lax` on the RP.
3. Have the browser submit the cross-site POST callback; inspect the `Cookie` header and DevTools cookie exclusion warnings.
4. With a session-backed repository, the RP may report `authorization_request_not_found` or `CsrfFilter` may return `403`.
5. **Never** bypass `state`/correlation checks to let the callback log in anyway.
6. If `form_post` is mandatory, configure compatible callback handlers and cookie policies (`None; Secure` or redesigned correlation + narrow CSRF exemption) and re-test full `state`/`nonce`/PKCE/issuer/scope validation.

### 23.4. Strict + Top-Level GET

1. Set the RP cookie to `SameSite=Strict` in a test profile.
2. Initiate login at the RP, go to the IdP, and return via top-level GET.
3. Observe how browsers can drop `Strict` cookies on cross-site navigations.
4. When the RP cannot locate the expected request, it must fail closed rather than "accepting `state`" from the query string alone.
5. Evaluate `Strict`'s impact on deep links and post-login UX instead of picking it just because the name sounds "safer."

### 23.5. URL Variants to Test

- Initiate on `app.example.test`, callback lands on `www.app.example.test`;
- Cookie uses `Path=/web` while callback hits `/login/oauth2/code/...`;
- Public HTTPS proxy yet `redirect_uri` resolves to internal HTTP upstream;
- Callback port, trailing slash, or URL encoding differs from registration;
- Pre-login cookie expires during lengthy IdP MFA/consent;
- Non-shared session store across nodes;
- Two tabs start two flows and return in reverse order.

Any case lacking valid correlation **must never establish an authenticated session**.

### 23.6. Iframes, Front-Channel Logout, and Third-Party Cookies

Use browser contexts enforcing third-party cookie blocking per supported browsers:

- Top-level login may still succeed while iframe silent login fails;
- Front-channel logout iframes may omit RP cookies, so never assume sessions were invalidated;
- Server-to-server back-channel logout does not rely on browser cookies, yet must verify logout tokens thoroughly;
- When using popups/`postMessage`, validate both target and source origins and never send tokens with wildcard `targetOrigin`.

### 23.7. Protect Test Artifacts

HAR files, traces, CI logs, and videos can capture `code`, `state`, cookies, and redirect URLs. Use test identities/tokens, scrub secrets, restrict retention, and never attach unredacted production HARs to public issues.

## 24. Choosing an Architecture for Real-World Needs

| Requirement | Typical sound choice | Risks / prerequisites |
|---|---|---|
| Web SSR with OIDC SSO | Server-side code flow, GET callback, `Lax` session | `state`, `nonce`/PKCE, CSRF, and proxy public URIs |
| SPA keeping tokens out of JS | BFF/RP holding tokens server-side | BFF cookie still needs CSRF, session security, CSP, XSS defense |
| SPA as OAuth public client | Authorization Code + PKCE via vetted SDK | `state`, token storage, XSS, CORS on API/token endpoints |
| IdP mandates `form_post` | POST callback + explicit correlation design | Handler support and very narrow CSRF exemption |
| SAML2 POST binding | SP SAML ACS handler with SAML validation | Signature/`RelayState`/`InResponseTo`/replay, POST `SameSite` |
| Silent SSO via iframe | Re-evaluate when browsers block third-party cookies | Top-level redirects or BFF can be more reliable |
| Multiple IdPs / tenants | Registration allowlist, identity keyed by `issuer + sub` | Prevent mix-up and unsafe account linking |
| Multi-RP logout | RP-initiated or back-channel per provider | Session mapping, logout JWT validation, browser limits |
| Co-located M2M API | Isolated Bearer-only chain separate from browser chain | Zero cookie fallbacks; issuer/audience/scopes |
| Multi-node RP scaling | Shared session store or affinity | Correlation TTL/replay and consistent keys/versions |

### 24.1. Pick SameSite by Flow, Not by Slogan

- **`Lax`** fits **top-level GET callbacks** in session-based RPs.
- **`Strict`** risks dropping sessions on cross-site callbacks and deep links.
- **`None; Secure`** may be necessary when **cross-site POSTs/iframes** genuinely need cookies, yet widens ambient cookie exposure—requiring CSRF/Origin/Fetch Metadata checks and still facing third-party cookie limits.
- You can design **dedicated cookie correlation**, provided it enforces browser binding, cryptographic integrity where needed, short TTL, single-use, replay protection, and matching repositories; never use an unbound `state` parameter in place of a session.
- Never rely on browser `SameSite` defaults or temporary POST grace periods as security foundations.

### 24.2. Origin/Fetch Metadata Filters Can Block Legitimate Logins

Applications sometimes apply `Origin`, `Referer`, or `Sec-Fetch-Site` as defense-in-depth on POSTs. Remember that OIDC/SAML callbacks are **legitimately cross-site**, and OAuth2 GET callbacks may omit `Origin` headers unlike `fetch`.

Design per endpoint:

- Cookie-authenticated business POSTs: CSRF token + authorization, optionally reinforced with Origin/Fetch Metadata.
- OAuth GET callbacks: `state`/`nonce`/PKCE and session correlation.
- OIDC/SAML POST callbacks: narrow CSRF exemption only alongside full protocol validation and aligned cookies.
- Back-channel logout: validate logout token JWT and server trust.
- M2M Bearer APIs: Bearer validation + scope/tenant checks; never treat `Origin` as authentication.

Never use `Origin` or `Sec-Fetch-Site` as a substitute for OAuth `state`.

## 25. Federated Login Implementation Checklist

| Check | Acceptance criterion |
|---|---|
| **OIDC provider** | Issuer URL allowlisted; metadata/JWKS from trusted sources |
| **ClientRegistration** | Accurate `client_id`, auth method, scopes, and grant type |
| **Redirect URI** | Exact public HTTPS scheme, host, port/path, and `registrationId` |
| **Proxy trust** | Forwarded headers accepted only from managed proxies; direct backend access restricted |
| **Authorization request** | High-entropy `state` stored bound to browser/session |
| **State validation** | Callback `state` matches expected request with single-use/replay protection |
| **Nonce** | OIDC `nonce` issued/verified per flow; never used as CSRF token |
| **PKCE** | `S256` enabled where appropriate; `code_verifier` secured and matches challenge |
| **Authorization code** | Exchanged once at token endpoint with matching client/`redirect_uri` |
| **ID token** | Signature, issuer, audience/client ID, timestamps, `nonce`, and required claims checked |
| **Access token** | Never swap ID token for Resource API access token; audience/scopes verified |
| **Identity linking** | Keyed on `issuer + subject`, never solely unverified email/username |
| **Session cookie** | `Secure; HttpOnly; SameSite` with `Domain`/`Path`/expiry aligned to callbacks |
| **GET callback** | `SameSite=Lax` tested on cross-site top-level GET |
| **POST callback** | If using `form_post`, handler/cookie/protocol/narrow CSRF exemption all tested |
| **Pre-login session** | TTL covers MFA/consent while bounded and cleaned up upon expiry |
| **Post-login session** | Session fixation rotation and `SecurityContext` persistence verified |
| **Browser CSRF** | Business POSTs and logout require CSRF tokens; OAuth `state` never replaces them |
| **CORS** | Enabled only for cross-origin SPA fetches; callback navigations need no CORS |
| **CSP** | Applied to real RP HTML protecting scripts, forms, and framing |
| **HSTS / TLS** | End-to-end HTTPS for public RP/IdP; consistent proxy headers |
| **Referrer / cache** | Codes, `state`, and tokens kept out of Referrers, logs, and shared caches |
| **Logout** | Clearly distinguishes local, RP-initiated, front-channel, and back-channel |
| **Logout tokens** | Back-channel JWT validates `events`/`iss`/`aud`/`sid`/`sub` and replay |
| **Multi-node** | Consistent session store/affinity and key/serializer compatibility |
| **Multi-tab** | Concurrent flows never mix `state` or principals; clear UX on expired correlation |
| **Multi-provider** | Registration/issuer correlation and account mapping prevent mix-ups |
| **M2M isolation** | Callbacks stay in browser chain; bearer-only APIs reject session fallbacks |
| **Unit / integration** | Positive/negative tests for `state`, `nonce`, PKCE, issuer, scope, and CSRF |
| **Browser E2E** | `SameSite` tested in real supported browsers, not just `MockMvc`/`WebTestClient` |
| **Logging** | Redact codes, `state`, cookies, ID/access/refresh tokens, and client secrets |
| **Change review** | Re-run regression suite when changing `response_mode`, domains, proxies, IdPs, SDKs, `SameSite`, or logout |

### 25.1. Single-Login Diagnostic Sheet

Use when investigating an incident:

~~~text
Registration ID: corporate
Expected issuer: https://login.identity.example/realms/corporate
RP public origin: https://app.example.com
Authorization URL: /oauth2/authorization/corporate
Callback URL: /login/oauth2/code/corporate
Response mode: query (GET) / form_post (POST)
RP cookie: JSESSIONID or SESSION
Cookie SameSite: Lax/Strict/None
Cookie Domain/Path/Secure/expiry:
Security chain: browser oauth2Login
Correlation repository: HttpSession/WebSession/custom
Node/session store: local/shared
State error: missing/mismatch/replay/none
Token validation error: iss/aud/nonce/signature/exp/none
Login result: authenticated/denied
POST business CSRF after login: pass/denied
Logout model: local/RP-initiated/front-channel/back-channel
~~~

**Never paste raw values** of `state`, codes, cookie IDs, tokens, or secrets into support tickets. Record only **error categories** and safe correlation IDs.

### 25.2. Diagnostic Workflow for Login Loops

~~~mermaid
flowchart TD
    A[RP starts OAuth2 login] --> B{Is Location to IdP accurate?}
    B -->|No| C[Check ClientRegistration, redirect URI, trusted proxy]
    B -->|Yes| D{Did IdP return right callback method/path?}
    D -->|No| E[Check response_mode and registered redirect URI]
    D -->|Yes| F{Is RP cookie present on callback?}
    F -->|No| G[Check SameSite, Domain, Path, Secure, TTL, browser policy]
    F -->|Yes| H{Is authorization request still in session?}
    H -->|No| I[Check session store, node affinity, timeout, concurrent flows]
    H -->|Yes| J{Did state/PKCE/ID token checks pass?}
    J -->|No| K[Check state, code, nonce, issuer, audience, JWKs, clock]
    J -->|Yes| L{Does authenticated session persist after redirect?}
    L -->|No| M[Check session rotation, Set-Cookie, proxy, SecurityContext]
    L -->|Yes| N[Check business authorization and post-login CSRF]
~~~

This diagram is a diagnostic decision tree; browsers can hit multiple failures simultaneously. When a callback is a cross-site POST, verify **CSRF filter and POST handler support** even before reaching `state` lookup.

## 26. Practice Exercises

### Exercise 1 — IdP `form_post` Callback and a `Lax` Session Cookie

**Context:** The RP stores expected authorization requests in `HttpSession` using `SameSite=Lax`. The IdP submits `code`/`state` via a cross-site HTML POST form. Spring reports `authorization_request_not_found`.

**Task:** List at least four checks to run before touching CSRF settings.

**Suggested answer:** Browsers omit `Lax` cookies on cross-site POSTs; inspect `Set-Cookie`, `Path`/`Domain`/`Secure`/expiry, and the POST request in Network DevTools. Next check the authorization request repository/session store, whether the callback filter supports `form_post`, whether `CsrfFilter` blocks the POST, and full `state`/`nonce`/PKCE validation. Only consider `None; Secure`/redesigned correlation plus a narrow CSRF exemption after full analysis—never disable CSRF app-wide.

### Exercise 2 — Can `state` and CSRF Tokens Be Shared?

**Context:** A developer puts OAuth `state` into the hidden `_csrf` field of a post-login password-change form.

**Suggested answer:** No. `state` protects an OAuth authorization response handshake; `_csrf` is checked by Spring's repository for unsafe browser business requests. Their lifecycles and trust models are different.

### Exercise 3 — Session Lost Due to Hostname Change

**Context:** Initiation runs on `https://app.example.com`, while the IdP sends the callback to `https://www.app.example.com`. `JSESSIONID` is host-only.

**Suggested answer:** The cookie is not sent to the second hostname, so the repository cannot find the expected request. Register the matching redirect host and align proxy/`baseUrl` configuration; avoid widening `Domain` unnecessarily.

### Exercise 4 — Two IdPs Emit the Same Subject Claim

**Context:** `corporate` issues `sub=123` for Alice, and `partner` also issues `sub=123` for Bob; the app maps users solely by `sub`.

**Suggested answer:** That causes account confusion; `sub` is scoped per issuer. Key identity mappings on **`issuer + sub`** with controlled account-linking policies, and verify `state`/registration/issuer to keep providers isolated.

### Exercise 5 — Login Succeeds, Business POST Returns 403

**Context:** After OIDC login and session rotation, an old tab submits `POST /profile` carrying a pre-login CSRF token.

**Suggested answer:** The session/token lifecycle rotated; fetch a fresh token for the authenticated session. Returning `403` can be correct—never drop CSRF just because OAuth `state` was checked during login.

### Exercise 6 — CORS Wildcard to "Fix the Callback"

**Context:** A GET callback from the IdP fails, so the team sets `Access-Control-Allow-Origin: *` and `Allow-Credentials: true` on all endpoints.

**Suggested answer:** Callbacks are top-level navigations, not blocked by CORS, and wildcard + credentials is invalid in credentialed CORS anyway. Investigate session cookies, `SameSite`, the state repository, and redirect URIs instead of opening CORS.

### Exercise 7 — RP Logout Succeeds, Yet IdP Session Remains

**Context:** A user submits POST logout with CSRF, and the RP destroys its session. Clicking login logs the user right back in because the IdP SSO session is still alive.

**Suggested answer:** Local logout does not equal federated IdP logout. If business policy requires IdP logout, wire provider-supported RP-initiated logout—recognizing other RPs may still stay logged in unless back-channel logout and session bindings are configured.

### Exercise 8 — Unvalidated Back-Channel Logout Endpoint

**Context:** A developer exposes `POST /oidc/backchannel-logout` accepting any JSON `userId` and wiping that user's sessions.

**Suggested answer:** That creates an unauthenticated session-termination endpoint letting attackers forcibly log out arbitrary users. Enforce full logout-token JWT validation (signature, issuer, audience, `events`, `sid`/`sub`, replay) and session mapping, limiting any CSRF exemption strictly to that validated protocol endpoint.

### Exercise 9 — Redirect URI Host Poisoning

**Context:** Behind a reverse proxy, the RP builds `{baseUrl}` from client-supplied `X-Forwarded-Host`, letting an attacker inject an external host.

**Suggested answer:** Strip/overwrite forwarded headers at the trusted proxy, block direct backend access, enforce a public host/domain allowlist, and register exact redirect URIs. Never trust unvalidated forwarded headers.

### Exercise 10 — Silent Login Iframe Fails in Only One Browser

**Context:** Top-level OIDC login works cleanly, whereas hidden-iframe silent login fails when privacy settings block third-party cookies.

**Suggested answer:** That reflects third-party cookie limits on the IdP inside an iframe, not broken `state` on top-level callbacks. Use top-level navigation or an IdP-supported BFF/refresh strategy; never disable `nonce`, PKCE, or `state`.

## 27. Self-Assessment Questions

**Question 1.** Why is `SameSite=Lax` generally a better fit than `Strict` for OIDC top-level GET callbacks?

**Answer:** Browsers can send `Lax` cookies on cross-site top-level navigations using safe GET, letting the RP look up the authorization request correlation session. `Strict` usually withholds cookies on navigations arriving from another site.

**Question 2.** Why can `response_mode=form_post` cause an RP using `Lax` cookies to lose `state`?

**Answer:** It arrives as a cross-site unsafe POST from the IdP page to the RP; browsers normally omit `Lax` cookies, so the session-backed authorization request cannot be retrieved. Handlers and the CSRF filter must also support POST callbacks.

**Question 3.** Can `nonce` replace `state`?

**Answer:** No. `state` binds the authorization response to the client-initiated authorization request, whereas `nonce` binds the OIDC ID token to the authentication request per flow. They mitigate distinct protocol threats.

**Question 4.** Is PKCE's `code_verifier` an access token?

**Answer:** No. It is a client-generated secret proving ownership of the `code_challenge` bound to the authorization code. Access tokens are issued later by the Authorization Server upon valid code exchange.

**Question 5.** After OIDC login succeeds, does a browser POST changing a password still need a CSRF token?

**Answer:** Yes, whenever RP authentication relies on ambient browser session cookies. OAuth `state` protects only the login handshake, not subsequent business POSTs.

**Question 6.** Does an IdP GET callback need `Access-Control-Allow-Origin` for the redirect to work?

**Answer:** No. It is a top-level browser navigation. CORS governs cross-origin JavaScript `fetch`/XHR calls, not 302 redirects to callbacks.

**Question 7.** If an `HttpOnly` cookie is invisible in `document.cookie`, does that mean no session exists?

**Answer:** No. `HttpOnly` intentionally blocks JS access while browsers still attach the cookie when scope/`SameSite`/`Secure` permit. Inspect Network/Storage DevTools rather than weakening `HttpOnly`.

**Question 8.** Why must `redirect_uri_mismatch` be fixed in the public base URL / IdP registration instead of using wildcards?

**Answer:** Authorization codes must return exclusively to authorized endpoints. Overly broad URIs risk code leakage and open redirects. RP and IdP need exact URLs and trusted forwarded headers.

**Question 9.** Do `oidcLogin()`/`mockOidcLogin()` test helpers prove ID token signatures are verified properly?

**Answer:** No. Those helpers mock an authenticated OIDC principal while skipping code exchange, cryptographic ID token validation, `nonce`/`state`, and browser cookie rules. Use a test IdP issuer and browser/integration tests.

**Question 10.** If a callback has the wrong `state` yet a validly signed ID token, should the RP log the user in?

**Answer:** No. A wrong/missing `state` can signal login CSRF, response injection, or flow mix-up. Never create an authenticated session merely because a token from elsewhere carries a valid signature.

**Question 11.** Why is mapping users solely by `sub` unsafe when supporting multiple IdPs?

**Answer:** `sub` is scoped per issuer; two IdPs can assign the same `sub` string to two completely different people. Key identities on `issuer + sub` with explicit account-linking rules.

**Question 12.** Does RP local logout automatically log the user out of the IdP and all other RPs?

**Answer:** No. Local logout clears only the RP session. RP-initiated, front-channel, and back-channel logout are distinct mechanisms requiring provider support, validation, and UX handling.

**Question 13.** Why can iframe silent SSO fail even when top-level login succeeds?

**Answer:** Inside an iframe, IdP cookies may be blocked as third-party cookies, whereas top-level navigation to the IdP runs in a first-party context. Never extrapolate one flow's success to the other.

**Question 14.** Do Spring Security Servlet and Reactive use the exact same default session repository?

**Answer:** No. Servlet uses an `HttpSession`-backed OAuth2 authorization request repository, while WebFlux uses a `WebSession`-backed reactive repository. Cookie, CSRF, and security chain APIs also differ.

**Question 15.** Under what conditions can a back-channel logout POST without a Spring CSRF token be accepted?

**Answer:** Only when that protocol endpoint has a narrow exemption and enforces full **logout token** validation (issuer, audience, `events`, `sid`/`sub`, replay), session mapping, and server-to-server trust—never leave it as an arbitrary unauthenticated POST.

**Question 16.** If GET initiation hits node A and the callback hits node B, can you disable `state` validation to fix it?

**Answer:** No. Use a shared session/correlation store or engineered affinity with TTLs and replay protection. Disabling `state` removes login CSRF protection.

**Question 17.** Does `SameSite=None; Secure` guarantee iframe SSO works in every browser?

**Answer:** No. Browser privacy features can still block or partition third-party cookies; `None; Secure` satisfies only one prerequisite for cross-site cookies.

**Question 18.** Can `GET /logout` directly clear the session instead of using POST?

**Answer:** Not safely in browser session apps, because GETs can be triggered from external sites, links, or prefetches. Use POST logout with CSRF to prevent forced logout; GET can show a confirmation page.

**Question 19.** Why should Fetch Metadata policies allow cross-site redirects on the IdP callback?

**Answer:** Federated login requires the browser to navigate from the IdP back to the RP. Blocking all `Sec-Fetch-Site: cross-site` requests breaks the protocol; allow the exact callback path while enforcing strict `state`/`nonce`/PKCE/token validation.

**Question 20.** What must be scrubbed from logs during query-based OIDC callbacks?

**Answer:** Authorization codes, `state`, session cookies, ID/access/refresh tokens, client secrets, PKCE verifiers, and sensitive signed URLs/queries. Log only safe error metadata and correlation IDs.

## Conclusion

**Federated login with SameSite, redirects, and protocol tokens** requires coordinating **browser cookie policies** with **OAuth2/OIDC protocol validation** and **Spring Security session lifecycles**. In a server-side RP, top-level Authorization Code flows take the browser from the app to the IdP and back to the callback; the RP must retrieve its saved authorization request and verify `state`, code/PKCE, and ID token issuer/audience/`nonce`/signature/timestamps before establishing an authenticated session.

**`SameSite=Lax` generally fits cross-site top-level GET callbacks**, yet should not be expected to carry RP cookies on cross-site `form_post` callbacks; `Strict` can drop sessions even on GET redirects, while `None; Secure` does not automatically fix handlers/CSRF or third-party cookie blocking. With SAML POST binding, cookie mechanics look similar, yet **SAML signatures, `RelayState`, and `InResponseTo`** must be validated under the **SAML protocol**, never swapped for OAuth `state`/`nonce`.

Once the RP issues a **session cookie** to browsers, every unsafe business request and local logout **still requires a CSRF token**, even though OAuth `state` protected the login handshake against login CSRF. CORS is unnecessary for top-level redirects or server-to-server token calls; CSP, HSTS, HTTP firewalls, and reverse proxies must sit cleanly at their response producers and trust boundaries. Use `HttpSecurity`/`oauth2Login`/`HttpSession` on **Servlet**, and `ServerHttpSecurity`/`oauth2Login`/`WebSession` on **Reactive/WebFlux**, backed by real browser callback/cookie verification.

**Required verification** goes beyond "login worked": confirm callbacks missing or tampering with `state`/`nonce`/PKCE/issuer are rejected, missing correlation cookies are never bypassed, session rotation and login/logout work properly, post-login business POSTs enforce CSRF, and codes/tokens never leak via URL logs. That applies **SPRING_SECURITY_HTTP_PROTECTION** defenses consistently across **Application Integration**.

## References

- [Spring Security — OAuth 2.0 Login Core (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/core.html): `oauth2Login` and `ClientRegistration`.
- [Spring Security — Advanced OAuth 2.0 Login (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/advanced.html): authorization endpoints, redirect endpoints, request repositories, and customization.
- [Spring Security — OAuth 2.0 Login Core (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/login/core.html): Reactive OAuth2 Login and `WebSession`.
- [Spring Security — Advanced OAuth 2.0 Login (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/login/advanced.html): Reactive clients, repositories, and callbacks.
- [Spring Security — Servlet CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): tokens for unsafe browser requests and login/logout.
- [Spring Security — Reactive CSRF Protection](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `WebSession`/`CsrfWebFilter`.
- [Spring Security — Servlet Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): local logout, CSRF, and logout handlers.
- [Spring Security — Servlet SAML2 Login](https://docs.spring.io/spring-security/reference/servlet/saml2/login/overview.html): SAML responses, ACS, and SP login.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID tokens, `nonce`, authorization code flow, and response modes.
- [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): end-session flow.
- [OpenID Connect Back-Channel Logout 1.0](https://openid.net/specs/openid-connect-backchannel-1_0.html): logout tokens and session identifiers.
- [OAuth 2.0 RFC 6749](https://www.rfc-editor.org/rfc/rfc6749): authorization codes, `state`, and redirect URIs.
- [PKCE RFC 7636](https://www.rfc-editor.org/rfc/rfc7636): `code_verifier` and `S256` challenges.
- [OAuth 2.0 Security Best Current Practice RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): authorization security, mix-up, code handling, and redirect protections.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): mitigating issuer mix-up.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): `SameSite`/`Secure`/`HttpOnly`/`Domain`/`Path`.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): origin boundaries.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): top-level navigation vs. cross-origin JavaScript requests.
- [OWASP — OAuth2 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth client security, `state`/PKCE, and redirect practices.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF, `SameSite`, and defense-in-depth.
