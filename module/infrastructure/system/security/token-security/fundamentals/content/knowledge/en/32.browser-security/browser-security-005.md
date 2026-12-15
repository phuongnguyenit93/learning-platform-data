# Redirect URI in Browser Apps

## Learning Objectives

In module **SECURITY_TOKEN_SECURITY_FUNDAMENTALS**, learners master trust models and security token lifecycles: distinguishing **JWTs, opaque tokens, access tokens, and refresh tokens**, using OAuth 2.0/OpenID Connect (OIDC), issuing/validating claims, scopes, audiences, storage, revocation, and preventing token theft or replay. In the **Browser security** chapter, the lesson **"Redirect URI in browser apps"** examines the intersection between the **Authorization Server (AS)/OpenID Provider (OP)**, the **browser**, the **OAuth client**, and the **Resource Server (RS)**: *which URL receives the authorization response, who is authorized to receive it, and why a single misconfigured redirect can leak codes or hijack sessions?*

After this lesson, you can:

- Explain **what `redirect_uri` is**, distinguishing it from the authorization endpoint, token endpoint, post-login navigation URL, API endpoint, CORS origin, and **`post_logout_redirect_uri`**.
- Design **registered redirect URIs** for browser apps with HTTPS, specific hosts/paths, exact matching, and no wildcards/open redirects; recognize separate exceptions for native loopback clients without misapplying them to SPAs.
- Describe the **Authorization Code + PKCE `S256`** flow: the authorization response delivers **`code` and `state`**, and the client validates the transaction/issuer before exchanging the code at the AS; never expose access/refresh tokens in callback URLs.
- Validate **`state`, expected issuer (RFC 9207 when supported), OIDC `nonce`, redirect URI/client/PKCE binding**, expiration, and single-use code enforcement.
- Analyze attacks including **authorization code interception/injection**, login CSRF, **AS mix-up**, redirect manipulation, open redirects, fragment leakage, browser history/referrer/logging, and XSS.
- Implement safe callbacks for **SPA public clients** and **BFF/confidential backends**, covering router fallbacks, multi-tab flows, SameSite/CSRF cookies, CORS, and proxy metadata.
- Handle `access_denied`, `invalid_request`, state mismatches, and network/replay conditions using **fail-closed** patterns.
- Author an implementation checklist and automated tests for URI matching, callbacks, code exchange, and user sessions.

> **Central principle:** **`redirect_uri` is the registered address to which an Authorization Server may deliver an authorization response. It is a *security boundary*, not an "arbitrary post-login destination picker."** Browsers can follow redirects, yet only the **exact client/transaction, via the exact callback** may exchange codes and establish sessions. For new applications, prefer **Authorization Code + PKCE `S256`**; never place Bearer access tokens or refresh tokens in URLs.

## 1. Where Does Redirect URI Sit in OAuth/OIDC?

Typical roles:

| Component | Role |
| --- | --- |
| **Resource Owner / End User** | Authenticates with the AS/OP and decides which permissions the client may request per policy. |
| **Browser** | User agent navigating between the client and AS/OP; **does not validate OAuth authorization responses** on behalf of the app. |
| **OAuth Client / OIDC Relying Party** | Application requesting authorization, storing transactions, receiving callbacks, exchanging authorization codes, and verifying results. |
| **Authorization Server (AS) / OpenID Provider (OP)** | Authenticates/authorizes, validates client registration and redirect URIs, issues codes and then tokens per grant. |
| **Resource Server (RS)** | Accepts **access tokens** with matching audience/scope to protect APIs; never accepts an authorization code as an API credential. |

Example browser SPA:

```text
Client origin:             https://app.example.com
Registered redirect URI:  https://app.example.com/auth/callback
Authorization endpoint:   https://login.example.com/oauth2/authorize
Token endpoint:           https://login.example.com/oauth2/token
Resource Server:          https://api.example.com
Client ID:                web-spa
OAuth grant:              authorization_code + PKCE S256
```

The user starts at `https://app.example.com/dashboard`. The app sends the browser to `https://login.example.com/oauth2/authorize`. After login and consent, the AS redirects the browser back to **`https://app.example.com/auth/callback`** with an authorization code and `state`. This is an **authorization response**, not yet a user session verified by the application.

### 1.1. Distinguishing Five Types of URLs

| Value | Example | Who Decides / Trusts It? |
| --- | --- | --- |
| **`authorization_endpoint`** | `https://login.example.com/oauth2/authorize` | AS/OP metadata trusted by the client. |
| **`redirect_uri`** | `https://app.example.com/auth/callback` | Registered by the client with the AS; the AS must verify it matches the client/authorization request. |
| **`token_endpoint`** | `https://login.example.com/oauth2/token` | Trusted AS/OP metadata; the client **POSTs** code + PKCE verifier here. |
| **Application return path** | `/dashboard`, `/orders/42` | Internal client UX routing **after callback verification**. |
| **`post_logout_redirect_uri`** | `https://app.example.com/signed-out` | Separate value per OIDC logout profile/registration; **not automatically an OAuth login redirect_uri**. |

**Never use the dashboard URL as the callback merely to land users there**, unless the route properly validates state/issuer/code. Likewise, **never let requests pass an arbitrary `redirect_uri`** to receive codes.

### 1.2. An Authorization Response Is Not an API Access Token

```http
HTTP/1.1 302 Found
Location: https://app.example.com/auth/callback?code=CODE_K&state=STATE_S
```

An authorization code is a **single-use, short-lived** credential bound to the client, redirect URI, and PKCE (when applied). The browser carries it to the callback; **the app must not treat the user as authenticated** solely because `code=...` is present. The client must still validate the transaction, send the code to the AS token endpoint, validate the ID Token if using OIDC, and only then establish a valid principal/session.

## 2. Standard Flow: Authorization Code + PKCE with Redirect URI

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant BR as Browser
    participant CL as Browser Client or BFF
    participant AS as AS/OP
    participant API as Resource Server
    U->>CL: Chooses login
    CL->>CL: Generate state, code_verifier,<br/>code_challenge=S256(verifier)
    CL-->>BR: Navigate to authorization_endpoint
    BR->>AS: GET /authorize?client_id=...<br/>&redirect_uri=registered<br/>&response_type=code&state=...<br/>&code_challenge=...&method=S256
    AS->>AS: Validate client_id + registered redirect_uri<br/>authenticate user/consent/policy
    AS-->>BR: 302 Location: /auth/callback?code=K&state=S
    BR->>CL: GET /auth/callback?code=K&state=S
    CL->>CL: Verify pending state, browser binding,<br/>expected issuer, and one-time use
    CL->>AS: POST /token code=K, redirect_uri,<br/>code_verifier; client auth if confidential
    AS->>AS: Verify code expiry/one-use, client,<br/>redirect binding, PKCE
    AS-->>CL: access_token (+ ID Token, RT per policy)
    CL->>CL: Verify OIDC ID Token if present<br/>establish application session
    CL-->>BR: Redirect to clean app URL
    CL->>API: Authorization: Bearer access_token
```

The diagram logically combines **SPA public client** and **BFF confidential client**; where the callback and token exchange execute differs (Sections 8–9).

### 2.1. Sample Authorization Request

```http
GET /oauth2/authorize?response_type=code&client_id=web-spa&redirect_uri=https%3A%2F%2Fapp.example.com%2Fauth%2Fcallback&scope=openid%20profile%20orders%3Aread&state=STATE_S&code_challenge=CHALLENGE_C&code_challenge_method=S256&nonce=NONCE_N HTTP/1.1
Host: login.example.com
```

`STATE_S`, `NONCE_N`, and `CHALLENGE_C` are illustrative placeholders; real apps use a CSPRNG and PKCE rules. `scope=openid` makes the authorization request OIDC when supported by the OP; pure OAuth API access does not necessarily involve ID Tokens or nonces.

### 2.2. Returned Callback

```http
GET /auth/callback?code=CODE_K&state=STATE_S HTTP/1.1
Host: app.example.com
```

The client must **verify `state` and its browser transaction binding before exchanging the code**. Never create a session from an unverified `code`; never decode an unverified ID Token (if present) and trust its `sub`.

### 2.3. Sample Token Exchange

```http
POST /oauth2/token HTTP/1.1
Host: login.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_K&redirect_uri=https%3A%2F%2Fapp.example.com%2Fauth%2Fcallback&client_id=web-spa&code_verifier=VERIFIER_V
```

For a **public browser client**, shared-secret client authentication is infeasible; `client_id` only identifies the client and **is not a secret**. For a **confidential BFF**, the AS requires client authentication per registration (secret/private key/mTLS...) alongside PKCE per policy. When `redirect_uri` was sent in the authorization request, the token endpoint must verify it matches per grant rules; never swap URIs across domains during token exchange.

### 2.4. What Is Actually Protected?

- **Redirect URI registration/matching**: restricts where the AS may send authorization responses.
- **`state` + browser transaction binding**: prevents callback injection and login CSRF.
- **PKCE `S256`**: an intercepted/leaked code **alone** cannot redeem tokens without `code_verifier`.
- **Single-use code + short TTL**: shrinks the replay window for authorization codes.
- **Issuer binding**: prevents sending a code to the wrong AS's token endpoint (mix-up).
- **OIDC ID Token validation (when used)**: ensures the authentication assertion came from a trusted OP, for the right RP, matching nonce and time constraints.
- **Token validation at the RS**: ensures access tokens carry valid audience/scope/object permissions independently of browser callback success.

## 3. Redirect URI Registration and Matching Rules

A **registered redirect URI** is recorded in the AS **client registration**. When a client sends `redirect_uri` in an authorization request, the AS must compare it against registered URIs under current standards.

### 3.1. Exact URI Matching

**OAuth 2.0 Security Best Current Practice (RFC 9700)** requires exact matching between the registered redirect URI and the URI in the authorization request, except for the specific rule for **loopback redirect URI ports in native clients** per RFC 8252. Regular browser SPAs/web clients **must not** invoke the native loopback exception to allow arbitrary internet ports or hosts.

```text
Registered:
  https://app.example.com/auth/callback

Requested:
  https://app.example.com/auth/callback        -> MATCH
  https://app.example.com/auth/callback/       -> MISMATCH (trailing slash)
  https://app.example.com/auth/callback?x=1    -> MISMATCH unless that exact query was registered
  https://evil.example.net/auth/callback       -> MISMATCH
  https://app.example.com/redirect             -> MISMATCH
  http://app.example.com/auth/callback         -> MISMATCH scheme
```

These comparisons illustrate **exact string registration**; normalization/encoding details and AS profiles must follow the corresponding standard rather than developers "relaxing" checks via ad-hoc URI parsing or hostname suffix matching.

### 3.2. Avoid Wildcards and Arbitrary Pattern Matching

Counterexample:

```text
Allowed redirect URIs:
  https://*.example.com/*
  https://app.example.com/*
  https://app.example.com/callback?next=*
```

If the AS permits any subdomain or path, a compromised subdomain, an open redirect, another internal app on the same domain, or a `next` parameter can capture authorization codes.

**Never write a rule like "hostname ends with example.com"**: `example.com.attacker.net` also ends with `example.com` under naive substring/suffix checks. Permit only explicitly registered URIs with clear ownership.

### 3.3. Redirect URIs Must Not Contain Fragments

```text
https://app.example.com/auth/callback#done
```

Fragments are not sent to HTTP servers as part of the request target. **Registered redirect URIs for OAuth authorization responses must not contain fragments** per OAuth rules. For SPAs using **hash routers** (e.g., `/#/dashboard`), never try registering `https://app.example.com/#/auth/callback`: code responses may fail to route/parse reliably, and fragments interact dangerously with authorization responses.

Use a **real path callback** like `/auth/callback`; once handled, the SPA can navigate to its internal route via the router.

### 3.4. Schemes and Localhost

For **production browser apps**, use **HTTPS**, an owned/controlled domain, and an exact callback URL. Some dev setups support `http://localhost:3000/auth/callback` at the AS for **local** testing; that is not a license to permit `http://` for production browser origins.

**Native apps** (OS-installed apps) can use **loopback redirect URIs** per RFC 8252 with dynamic port rules. That is a **different profile** from SPAs/web apps: never treat `http://127.0.0.1:<random-port>` as a production website callback pattern.

### 3.5. Subdomains and Multi-Tenancy

When a system has tenants:

```text
https://tenant-a.example.com/auth/callback
https://tenant-b.example.com/auth/callback
```

Do not configure wildcards and blindly trust every tenant domain. Instead:

- Maintain **separate registered redirect URIs** per tenant/client configuration, or a **shared RP-controlled callback** with trusted session/tenant binding.
- With a shared callback, the transaction must store **expected tenant/client/issuer/return path**; never infer tenant/issuer from unverified callback query strings.
- Never shuttle codes or tokens across tenant origins via `?code=...` or `?access_token=...`.
- Maintain governance to retire old URIs from AS registrations when tenants change domains.

### 3.6. Handle Redirect Mismatches Safely at the AS

If `redirect_uri` is invalid, **the AS must not redirect the user back to that invalid URI to show the error**, as doing so turns the AS into an open redirect or leaks authorization data.

```text
Authorization request:
  client_id = web-spa
  redirect_uri = https://attacker.example/capture

AS:
  Does not match client registration -> do NOT redirect to attacker.example
  Display/return safe error directly at the AS per protocol.
```

Client UX may instruct contacting an admin for configuration fixes, but **never log or echo raw authorization requests containing secrets/transaction values onto public error pages**.

## 4. Threat Model: Who Can Influence the Redirect URI?

A redirect attack does not require controlling the Authorization Server. An attacker may control **parameters in a link**, a **subdomain**, an **open redirect on the client**, a **forged callback request**, or **scripts in the browser**.

| Attacker Controls | Goal | Primary Mitigation |
| --- | --- | --- |
| `redirect_uri` in authorization link | Trick AS into sending codes to an unauthorized host. | AS **exact redirect URI matching** and client registration governance. |
| `next`/`returnUrl` on the client | Forward sensitive authorization responses/URLs externally. | Block open redirects; process code on callback, then navigate only to validated internal routes. |
| An organization subdomain | Capture codes if AS uses wildcards. | Exact URIs, domain ownership, no suffix wildcards. |
| Requests to `/auth/callback` | Login CSRF or code injection binding victim browser to another account. | `state`/transaction binding, PKCE, expected issuer, OIDC nonce/ID Token checks. |
| Another AS's authorization response | AS mix-up: client sends code/verifier to the wrong token endpoint. | Bind AS at flow start, issuer parameter in authorization response per profile, or distinct callbacks. |
| Browser extension / XSS on client origin | Read code/state/verifier or tokens from JS/URL. | CSP/XSS defenses, BFF where suitable; PKCE alone cannot survive full browser compromise. |
| Proxies/logging/analytics | Capture authorization codes, transaction values, or tokens in URLs. | Minimal callbacks, Referrer-Policy, log redaction, clean redirects, no tokens in URLs. |
| Misconfigured DNS/TLS/reverse proxy | Route callbacks to unexpected servers or leak raw codes/tokens at TLS termination. | HTTPS/domain governance, trusted proxy headers, TLS, gateway/access controls. |

### 4.1. Authorization Code Interception

```mermaid
flowchart TD
    A["AS issues authorization code K"] --> B["302 to registered callback"]
    B --> C{"Who observes code K?"}
    C -->|Legitimate client| D["Client exchanges K + verifier"]
    C -->|Attacker via log/URL/XSS| E["Attacker tries to exchange K"]
    E --> F{"Has valid verifier, client binding,<br/>and unexpired code?"}
    F -- No --> G["AS rejects code exchange"]
    F -- Yes --> H["Risk of tokens issued to attacker"]
    D --> I["AS consumes K once,<br/>issues tokens to legitimate client"]
```

**PKCE restricts stolen codes alone**; it does not prevent initial code leakage and cannot save a flow if the attacker obtains **both code and verifier**. For confidential BFFs, client authentication adds a layer without replacing PKCE, state, or redirect URI validation.

### 4.2. Authorization Code Injection and Login CSRF

An attacker can initiate an OAuth flow for the **attacker's own account**, capture the code, and trick the victim's browser into visiting:

```text
https://app.example.com/auth/callback?code=ATTACKER_CODE&state=ATTACKER_STATE
```

If the client fails to verify `state` belongs to the **victim browser's pending authorization transaction**, it may exchange the code and sign the victim's browser into the attacker's account. The classic result is **login CSRF / session swapping**: the victim thinks they are working in their own account while actually entering data into the attacker's account.

**Mitigation:** generate unpredictable state bound to browser/session and expected issuer/client/redirect, short TTL, single-use consumption, and never let unsolicited callbacks fabricate transactions. PKCE adds code/verifier binding; never drop browser context checks.

### 4.3. Authorization Server Mix-Up

An app supports two OPs:

```text
OP A: https://identity-a.example.com
OP B: https://identity-b.example.com
Shared callback: https://app.example.com/auth/callback
```

If the app picks a token endpoint from unverified callback data, or fails to record the **expected issuer** when starting login, an attacker can trick the client into sending OP A's code to OP B's endpoint (or vice versa), leaking codes or causing token confusion.

**Defenses:**

- Record the chosen AS/issuer inside the transaction **before redirecting**.
- If the AS supports the **RFC 9207** `iss` parameter in authorization responses, verify an **exact match** against the expected issuer **before token exchange**, including on error responses where applicable.
- Where issuer response binding is unavailable, use **distinct redirect URIs per issuer** or an equivalent profile-compliant mix-up defense.
- Obtain token endpoints/JWKS strictly from **trusted issuer metadata**, never concatenating URLs from unverified query/`iss` values.
- Post-exchange, validate OIDC ID Token `iss`/`aud` and access token audience; **checking ID Token `iss` after exchange does not undo already sending the code to the wrong token endpoint**.

### 4.4. Open Redirects in the Callback or Post-Login

Counterexample:

```text
https://app.example.com/auth/callback?code=K&state=S&next=https://attacker.example/
```

If the callback honors arbitrary `next` values, the app turns its callback into an open redirect. Even without attaching the code to the final URL, open redirects enable phishing, allowlist bypasses, and referrer leaks.

**Never trust `next` directly from the authorization response as a source of truth.** Store the return path beforehand inside the server-side transaction or a safe state mapping, **allow only safe internal relative paths**, and validate it after callback completion.

## 5. What Does the Browser Do with Callback URLs?

### 5.1. Query Strings Are Part of the HTTP Request Target

```text
https://app.example.com/auth/callback?code=K&state=S
                                    └─────────── query
```

With **Code Flow query responses**, `code` and `state` pass through:

- Browser address bar and history per browser behavior.
- Gateways/CDNs/WAFs, reverse proxies, app request handlers, and monitoring.
- Access logs if configured to record full URLs/request targets.
- JavaScript/analytics reading `location.href` on the callback page.
- Navigations/referrers per browser policies/`Referrer-Policy`.

**An authorization code is not an access token**, yet remains a credential whose lifetime and observability must be minimized.

### 5.2. Fragments Are Not Sent to HTTP Servers, Yet Remain Unsafe for Tokens

```text
https://app.example.com/callback#access_token=<AT>
```

Fragments are typically **omitted from HTTP request targets**, yet remain readable by same-origin JavaScript, XSS, extensions, and history/copy-share flows. That is why **implicit flows returning ATs in fragments are unsuitable for modern OAuth designs**.

In SPAs using hash-based routers, `/#/callback` also interacts awkwardly with fragment responses. Use **real path callbacks** and route post-verification instead of pushing tokens/authorization responses into hash routes.

### 5.3. Referrer-Policy and Accurate Claims

`Referer` may include **path/query** of the source URL on **same-origin** navigations, depending on policy. Under the modern default **`strict-origin-when-cross-origin`**, cross-origin HTTPS→HTTPS requests usually send only the origin, and HTTPS→HTTP downgrades omit the referrer. **Fragments do not appear in standard Referer headers.**

**Never claim every cross-origin navigation leaks the entire query string**, yet never rely solely on browser defaults to leave codes/ATs/RTs in URLs. To curb referrer leaks from sensitive callbacks, return:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

These headers do not scrub browser history, request targets already logged by reverse proxies, or analytics beacons fired earlier.

### 5.4. Clean Redirect After Callback

After handling the callback and establishing a secure session, a BFF can respond:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Referrer-Policy: no-referrer
Cache-Control: no-store
Set-Cookie: __Host-app-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This is an **illustrative response pattern**: 302/303 or other flow-appropriate redirects work—303 is not mandatory for every callback. Verify real cookie/session, TLS, and cache behaviors. `Location: /dashboard` must be a **clean path**, free of `code`, `state`, ID Tokens, or AT/RT.

In client-side SPA callbacks, `history.replaceState` helps after the SDK validates the transaction, though it **cannot erase URL/code copies already recorded earlier**.

### 5.5. Avoid Third-Party Code on Callback Pages

Code like this can inadvertently send authorization codes off-origin:

```javascript
// COUNTEREXAMPLE: never send full callback URLs to analytics.
analytics.track("page_view", {
  url: window.location.href
});
```

If the callback has `?code=K&state=S`, the vendor receives K/S. Callback pages should be **minimal**, loading no unnecessary tracking, ads, or external JS **before the authorization response is validated and the URL is cleaned**. Gateway/APM redaction is also needed since SPA cleanup runs **after** the initial callback request.

## 6. `state`: Binding Authorization Responses to Browser Transactions

`state` is a client-generated parameter linking an authorization response to a pending authorization request. In browser apps, it detects **unsolicited, injected, or cross-session** callbacks.

### 6.1. What Should a Transaction Store?

```json
{
  "state_ref": "opaque-random-state",
  "expected_issuer": "https://login.example.com",
  "client_id": "web-spa",
  "redirect_uri": "https://app.example.com/auth/callback",
  "code_verifier_ref": "protected-transaction-storage",
  "nonce_ref": "oidc-nonce-if-used",
  "return_path": "/orders/42",
  "created_at": "2027-04-10T10:00:00Z",
  "expires_at": "2027-04-10T10:05:00Z",
  "consumed": false
}
```

This is an **illustrative architectural schema**, not JSON sent verbatim to the AS. Never stuff `code_verifier`, RTs, passwords, emails, or secrets into URL `state` instead of proper storage.

### 6.2. State Values Must Be Unpredictable

```javascript
// Example browser CSPRNG generating opaque state with sufficient entropy.
const random = new Uint8Array(32);
crypto.getRandomValues(random);
const state = Array.from(random, b =>
  b.toString(16).padStart(2, "0")).join("");
```

32 CSPRNG bytes provide high unpredictability; exact length/encoding depends on your SDK. Never use timestamps, `Math.random()`, user IDs, or emails as state.

### 6.3. Bind State to the Session and Consume Once

Callback checks:

1. A **pending transaction** was previously created for the **current browser/session**.
2. Callback `state` **matches** that transaction, is unexpired, and **unconsumed**.
3. The transaction holds the expected `expected_issuer`, client, redirect URI, and PKCE verifier.
4. Before token exchange, run profile-supported issuer/mix-up checks.
5. Mark the transaction **consumed** so callback replay cannot create duplicate logins/sessions.

**Never look up state in a global store without browser binding**, as attackers can send callbacks with state they created themselves. In BFFs, state mapping ties to a server-side session/correlation cookie; in SPAs, SDKs bind transaction storage to the origin/browser.

### 6.4. Multi-Tab, Multi-Login, and Per-Flow State

Users may click "Login" in two tabs or start parallel flows:

```text
Tab A -> state=A, verifier=A
Tab B -> state=B, verifier=B
Callback B arrives before callback A.
```

If the app keeps a single global `currentVerifier` or `currentState` overwritten when Tab B starts, callback A uses the wrong verifier/nonce. **Never just use the "latest" value.** Store a **state → transaction** map with TTL/one-time semantics, maintain tab/session binding per design, and delete only the consumed transaction.

In SPAs, `sessionStorage` is isolated per tab browsing context and survives same-tab redirects; however, duplicated tabs, opener behavior, or browser session restore can interfere. Never rest security on assuming one global storage key always maps to "the right tab." A vetted OAuth/OIDC SDK beats ad-hoc unlocked transaction state.

### 6.5. Do State and PKCE Replace Each Other?

**Not completely.** PKCE binds **code redemption** to the verifier; state and transaction binding tell the client the **callback belongs to the right request/browser**. Some OAuth Security BCP profiles allow PKCE to fulfill part of CSRF protection when binding is fully enforced; yet in multi-issuer, multi-tab browser/OIDC integrations, **retaining state and transaction verification** remains best practice against login CSRF, mix-up, and context confusion.

## 7. PKCE and Issuer Binding: Beyond Checking URLs

### 7.1. PKCE `S256`

The client creates a high-entropy `code_verifier`, then computes:

\[
\text{code\_challenge} = \operatorname{BASE64URL}\bigl(\operatorname{SHA256}(\operatorname{ASCII}(\text{code\_verifier}))\bigr)
\]

Notes:

- `code_verifier` stays in the **client's transaction**, never sent on the authorization URL.
- `code_challenge` goes in the authorization request with `code_challenge_method=S256`.
- The AS binds the challenge to the authorization code and validates the verifier at the token endpoint.
- Expired or reused codes must be rejected; the token endpoint must never issue tokens merely because a `code` looks syntactically valid.
- PKCE does not prevent XSS from reading both `code` and verifier in an SPA; combine with XSS defenses and consider a BFF.

### 7.2. Why Avoid `plain`?

`plain` makes the challenge identical to the verifier; if the authorization request URL is observed, verifier exposure risk rises. Always use **`S256`** when supported per best practice. Never downgrade to `plain` to work around an undiagnosed integration bug; verify client/AS SDKs, encoding, and registration.

### 7.3. Expected Issuer and RFC 9207

When the AS supports issuer identification:

```text
Authorization response:
  code=K
  state=S
  iss=https://login.example.com

Pending transaction:
  expected_issuer=https://login.example.com
```

The client must match `iss` against the expected issuer **before picking a token endpoint**. In multi-AS apps, never pick endpoints from an unverified `iss` to fetch metadata/JWKS from arbitrary domains. A **trusted issuer allowlist/config** must be fixed when authorization begins.

If the authorization response omits `iss` because an AS/profile lacks support, apply equivalent mix-up defenses such as distinct callback URIs per issuer or profile-appropriate binding.

### 7.4. OIDC `nonce` and ID Tokens

In OIDC, the ID Token informs the **Relying Party** of user authentication, never acting as an API Bearer access token. If the RP sent a nonce, it must verify **`nonce` inside the ID Token** per profile. Also:

- Verify signature/JWS algorithm and keys from the **trusted issuer**.
- Validate `iss`, `aud` containing the exact client ID, and `azp` where applicable.
- Check `exp`, `iat`, and `auth_time`/`acr` when freshness/assurance policy requires.
- Identify subjects by verified `(iss, sub)`, never `user_id` from callback query params or unverified email.
- Never send ID Tokens in `Authorization: Bearer` to an RS; an RS accepts only access tokens matching audience/scope/type.

**Nonce does not replace state or PKCE**: nonce binds the ID Token to the authentication request when used; state binds the authorization response to the transaction; PKCE binds code exchange to the verifier.

## 8. SPA Public Clients: Same-Origin Redirect URIs

A **Single Page Application (SPA)** executing mainly in the browser is normally registered as an **OAuth public client**: the JavaScript bundle is delivered to users/attackers who can inspect it, so shared secrets cannot be protected like in a confidential backend.

### 8.1. High-Level Architecture

```mermaid
flowchart LR
    U["Browser SPA<br/>https://app.example.com"] -->|"top-level redirect"| A["AS /authorize"]
    A -->|"302 /auth/callback?code&state"| U
    U -->|"POST /token + code_verifier<br/>CORS when supported"| T["AS /token"]
    T -->|"AT (+ ID Token/RT per policy)"| U
    U -->|"Authorization: Bearer AT"| RS["Orders API"]
    RS -->|"JSON"| U
```

The SPA handles callbacks and calls the token endpoint **from the browser to the AS**. The AS must support **public browser clients + Code/PKCE + CORS on the token endpoint** when this architecture is used. **Registering a redirect URI does not automatically enable CORS**, and CORS does not turn a public client into a confidential one.

### 8.2. JavaScript Example Generating PKCE and Authorization URL

```javascript
// Illustrative example for a single browser origin, HTTPS environments only.
// In real apps, prefer a vetted OAuth/OIDC SDK.
const oauth = {
  issuer: "https://login.example.com",
  authorizeEndpoint: "https://login.example.com/oauth2/authorize",
  clientId: "web-spa",
  redirectUri: "https://app.example.com/auth/callback"
};

function base64url(bytes) {
  return btoa(String.fromCharCode(...bytes))
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/g, "");
}

function randomValue() {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  return base64url(bytes);
}

async function pkceS256(verifier) {
  const digest = await crypto.subtle.digest(
    "SHA-256", new TextEncoder().encode(verifier));
  return base64url(new Uint8Array(digest));
}

async function beginAuthorization(returnPath = "/dashboard") {
  // Allow only valid internal paths, never arbitrary caller-controlled URLs.
  const allowed = new Set(["/dashboard", "/orders"]);
  if (!allowed.has(returnPath)) throw new Error("Invalid return path");

  const state = randomValue();
  const nonce = randomValue();       // Used when OIDC request includes nonce.
  const verifier = randomValue();
  const challenge = await pkceS256(verifier);

  const transaction = {
    expectedIssuer: oauth.issuer,
    redirectUri: oauth.redirectUri,
    clientId: oauth.clientId,
    verifier,
    nonce,
    returnPath,
    expiresAt: Date.now() + 5 * 60 * 1000
  };

  // sessionStorage is JS-accessible; XSS can read it. This is a demo,
  // not a substitute for a production SDK's token/transaction protection.
  sessionStorage.setItem("oauth-tx:" + state, JSON.stringify(transaction));

  const url = new URL(oauth.authorizeEndpoint);
  url.searchParams.set("response_type", "code");
  url.searchParams.set("client_id", oauth.clientId);
  url.searchParams.set("redirect_uri", oauth.redirectUri);
  url.searchParams.set("scope", "openid profile orders:read");
  url.searchParams.set("state", state);
  url.searchParams.set("nonce", nonce);
  url.searchParams.set("code_challenge", challenge);
  url.searchParams.set("code_challenge_method", "S256");
  window.location.assign(url.toString());
}
```

**Technical note:** this snippet demonstrates transaction/PKCE creation only; it **omits** full SDK mechanics like issuer mix-up defense, ID Token nonce validation, storage isolation, error handling, parallel login retries, refresh token protection, and token response validation. Never copy this raw snippet as a homegrown production OAuth library.

### 8.3. Steps an SPA Callback Must Perform

```javascript
// Pseudocode for SPA callback: focused on transaction validation.
async function handleCallback(sdk) {
  const responseUrl = new URL(window.location.href);
  const state = responseUrl.searchParams.get("state");
  const error = responseUrl.searchParams.get("error");
  const code = responseUrl.searchParams.get("code");

  if (!state) throw new Error("Missing state");
  const stored = sessionStorage.getItem("oauth-tx:" + state);
  if (!stored) throw new Error("Unexpected or replayed callback");

  const tx = JSON.parse(stored);
  if (Date.now() > tx.expiresAt) throw new Error("Expired transaction");
  if (tx.redirectUri !== oauth.redirectUri ||
      tx.expectedIssuer !== oauth.issuer ||
      tx.clientId !== oauth.clientId) {
    throw new Error("Wrong authorization context");
  }

  // When issuer response parameter is required/supported by profile,
  // SDK must match it against tx.expectedIssuer before token exchange.
  await sdk.validateAuthorizationResponseIssuer(responseUrl, tx);

  // Remove entry before processing; callback replay cannot reuse this state.
  sessionStorage.removeItem("oauth-tx:" + state);
  window.history.replaceState(null, "", "/auth/callback");

  if (error) {
    // Never treat errors as success; ignore any code/token on error responses.
    throw new Error("Authorization was not completed");
  }
  if (!code) throw new Error("Missing authorization code");

  // Trusted SDK performs token exchange with exact AS, verifier, redirect URI;
  // then verifies ID Token/nonce/signature/audience if using OIDC.
  await sdk.exchangeAndValidateCode({
    code,
    codeVerifier: tx.verifier,
    redirectUri: tx.redirectUri,
    expectedIssuer: tx.expectedIssuer,
    nonce: tx.nonce
  });

  // Navigate only to the allowlisted internal returnPath.
  window.location.replace(tx.returnPath);
}
```

**`sdk.validateAuthorizationResponseIssuer` and `sdk.exchangeAndValidateCode` are *pseudocode*—not APIs of any specific SDK.** Rely on a security-audited OAuth/OIDC library rather than parsing `code`, manually POSTing, and blindly decoding JWTs.

**Another nuance:** calling `sessionStorage.removeItem` before token exchange prevents automatic retries on transient network failure; applications must design **safe, idempotent** handling per SDK without retaining codes/verifiers indefinitely or exchanging codes repeatedly. This demonstrates **consuming the transaction**, not a single mandatory call ordering across all SPA SDKs.

### 8.4. Never Put Callback Tokens in Browser URLs

Anti-pattern:

```javascript
// INSECURE: Bearer AT enters the URL and can leak via history/logs.
window.location.assign("/dashboard?access_token=" +
  encodeURIComponent(accessToken));
```

SPAs should retain access tokens in memory/controlled storage per threat model, send **`Authorization: Bearer` over HTTPS** to audience-matched RSs, and avoid long-lived RTs in JavaScript-accessible storage when safer patterns exist. **No JS-accessible storage stops active XSS inside the origin.**

## 9. Backend for Frontend: Redirect URI Terminates at the Server

A **BFF (Backend for Frontend)** is typically a **confidential client** holding tokens server-side while the browser holds only a session cookie. This narrows AT/RT exposure to JavaScript.

### 9.1. BFF Flow

```mermaid
sequenceDiagram
    autonumber
    participant BR as Browser
    participant BFF as BFF Client
    participant OP as AS/OP
    participant API as Resource Server
    BR->>BFF: GET /login
    BFF->>BFF: Save state, PKCE verifier, nonce, issuer,<br/>CSRF/session binding in transaction store
    BFF-->>BR: 302 /authorize
    BR->>OP: User login/consent
    OP-->>BR: 302 /auth/callback?code=K&state=S
    BR->>BFF: GET /auth/callback?code=K&state=S
    BFF->>BFF: Verify state/issuer/browser binding
    BFF->>OP: POST /token code=K, verifier<br/>and client authentication
    OP-->>BFF: ID Token, AT (+ RT per policy)
    BFF->>BFF: Validate ID Token, store AT/RT server-side
    BFF-->>BR: HttpOnly session cookie;<br/>302 clean /dashboard URL
    BR->>BFF: GET /api/orders with cookie
    BFF->>API: Authorization: Bearer AT
    API-->>BFF: Orders data
    BFF-->>BR: Token-free JSON
```

**Important point:** the browser still sees the **authorization code in the callback URL**, yet **Bearer AT/RT never enter URLs or JS**. BFF callbacks still require log redaction and CSRF defenses; keeping tokens server-side never excuses skipping redirect URI checks.

### 9.2. Illustrative Session Cookie

```http
Set-Cookie: __Host-portal-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
```

Cookie attributes:

- **`Secure`:** sent only in HTTPS contexts per browser rules.
- **`HttpOnly`:** JavaScript cannot read the cookie string, though XSS can still abuse the active session to call APIs.
- **`SameSite`:** mitigates certain CSRF vectors; does not replace CSRF/Origin checks on state-changing requests.
- **`__Host-` prefix:** enforces `Secure`, `Path=/`, and **no `Domain`** on supporting browsers.

Session IDs must **rotate after authentication/step-up**, expire, and be invalidated server-side on logout; deleting the browser cookie **does not prove** server-side refresh tokens were revoked at the AS.

### 9.3. A BFF Callback Is Not a Public "Exchange Code For Me" API

Never design:

```text
POST /exchange-code
{
  "code": "<untrusted>",
  "redirect_uri": "<caller-chosen>",
  "issuer": "<caller-chosen>"
}
```

If the BFF pulls the token endpoint/redirect URI from caller-supplied input and uses its client credentials to exchange codes, it becomes a **confused deputy**, vulnerable to AS mix-up or token exfiltration. Pull **issuer/client/redirect URI/verifier** exclusively from stored trusted transactions; the callback supplies only **authorization response values** to verify.

### 9.4. BFF Does Not Waive API Permissions

A successful RP login proves only that the user authenticated per ID Token/session. When the BFF calls the Orders API:

```text
accessToken.iss  = trusted issuer
accessToken.aud  = api://orders
scope            = orders:read
user/tenant      = permitted to view the specific order
```

The RS must still verify signature/introspection, token purpose, timestamps, audience, scope, revocation, and object-level policies. **Never use an ID Token as an access token.**

## 10. CORS, Cookies, and Browser Policies Are Not Redirect URIs

### 10.1. CORS Origin Differs from Full Redirect URI

```text
SPA origin:
  https://app.example.com

Registered redirect URI:
  https://app.example.com/auth/callback

Allowed CORS origin at AS token endpoint (if browser SPA supported):
  https://app.example.com
```

**CORS origin** consists of scheme/host/port **with no path**. **`redirect_uri`** is a specific registered URI (path is significant). CORS tells the browser **whether JavaScript can read cross-origin responses**; redirect registration tells the AS **which URL may receive authorization codes**.

**CORS does not prove client identity.** External scripts/servers can issue HTTP requests outside browsers; public clients still need PKCE and the AS must still enforce client/redirect/grant checks.

### 10.2. Never Confuse CORS Errors with Invalid Redirect URIs

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| AS displays `invalid_redirect_uri` / `redirect_uri_mismatch` right at login start. | URI in authorization request differs from registration. | Compare scheme/host/port/path/query exactly; fix registration or client config. |
| Login returns to the right callback, yet SPA cannot call/read token endpoint. | AS token endpoint has not enabled CORS origin/method/headers for browser profile. | Configure AS CORS for trusted client origin; never change redirect URI to `*`. |
| Callback returns 404 when browser returns to SPA deep link. | Host/CDN/router does not serve `/auth/callback` or lacks SPA fallback. | Configure route/fallback properly; never put secrets in fragment workarounds. |
| Callback loses transaction cookie. | SameSite/cross-site redirect/`form_post`, cookie scope, or third-party restrictions. | See Section 10.3; bind state properly and adjust cookie/flow policy cleanly. |
| Browser shows `Mixed Content` or downgrade errors. | HTTPS page calls HTTP token/API endpoint. | Use HTTPS endpoints; never solve with wildcard CORS. |

### 10.3. Cookie `SameSite` When Returning from OP to RP

**Top-level cross-site GET navigations** back to callbacks generally carry `SameSite=Lax` cookies under browser rules. Thus a Code Flow query GET BFF callback can receive a **temporary login transaction cookie** when properly configured.

With **OIDC `response_mode=form_post`**, the OP has the browser send a **cross-site POST** to the RP. `SameSite=Lax` cookies are typically **withheld on cross-site POSTs**, dropping transaction/session binding. Some browsers apply temporary exceptions for newly created cookies—**never build security relying on exceptions**.

Options:

- Prefer Code Flow query GET callbacks when profile/constraints permit, paired with referrer/log redaction.
- When `form_post` is required, design a dedicated `SameSite=None; Secure` cookie only as needed on supporting browsers, while preserving CSRF/session-fixation defenses and accounting for third-party cookie restrictions.
- Use an architecture-appropriate trusted transaction store/correlation mechanism rather than assuming cookies will always arrive.
- Test in real browsers, private modes, and cross-site contexts; never drop state verification to "fix lost cookies."

**`SameSite=None` does not mean "CSRF is handled"**; it increases cross-site cookie delivery per browser policy and therefore requires application-level defenses.

### 10.4. Third-Party Cookies, Iframes, and Silent Login

Legacy OIDC patterns rely on **hidden iframes**, silent authorization (`prompt=none`), and third-party cookies. Browser privacy controls can block OP cookies in iframes, causing `login_required` or stalled callbacks. That **is not a redirect URI mismatch**.

Rather than disabling CSRF or registering wildcard callbacks, evaluate **top-level Code+PKCE redirects**, BFF/OP session profiles, and supported session management/logout specs. Never push access tokens into fragments to dodge iframe limits.

### 10.5. Service Workers and Browser Caching

A same-scope **Service Worker** can intercept navigations to `/auth/callback`. Serving a stale cached SPA shell or logging callback URLs to telemetry can corrupt code handling or leak `code`.

- Route callbacks cleanly to the code handler and exclude them from improper caching.
- Be careful if a Service Worker logs `request.url` (potentially containing `code`/`state`) into logs or caches.
- On server-side BFF callbacks, prevent CDNs/caches from storing or serving cached callback responses across browsers.
- `Cache-Control: no-store` and proper routing curb response caching, yet **do not protect URLs already observed by gateways or history**.

## 11. SPA Routers, Reverse Proxies, and "Valid Callback Returning 404"

### 11.1. Deep Links Must Be Served

Suppose the static host only has `index.html` at `/`, yet the AS redirects to:

```text
https://app.example.com/auth/callback?code=K&state=S
```

If the CDN/router returns **404**, the SPA never runs its code handler. Hosting must support an **SPA fallback** for `/auth/callback` or a dedicated route. However, distinguish:

- **SPA callback:** origin server serves HTML shell so the JS SDK handles the code.
- **BFF callback:** backend directly handles `GET /auth/callback` and processes the code before redirecting cleanly.

**Never rewrite a BFF callback to an SPA shell** accidentally bypassing server-side state/token exchange, and never let SPA routers fall back with unverified tokens/codes.

### 11.2. Reverse Proxies and Forwarded Headers

A BFF behind TLS termination may observe an internal request like:

```text
External client: https://app.example.com/auth/callback
Proxy -> BFF:    http://app-internal:8080/auth/callback
```

If the backend constructs redirect URIs from unnormalized `request.scheme`/`Host`, it may send `http://app-internal:8080/auth/callback` to the AS and trigger `redirect_uri_mismatch`. Worse, trusting client-supplied `Host`/`X-Forwarded-Host` lets attackers inject an **attacker-controlled host** into authorization requests.

**Design:**

- Configure a **fixed external redirect URI** from trusted deployment/client registration config.
- When using forwarded headers, trust them solely from **trusted reverse proxies** that overwrite/strip client-supplied `X-Forwarded-*`.
- Enforce a `Host` allowlist; never derive tenant/callback endpoints from unvalidated headers.
- Test both the HTTPS gateway and internal HTTP hop; never downgrade callbacks to HTTP because the backend sees an internal scheme.

### 11.3. Trailing Slashes, Default Ports, and Encoding

URIs easily diverge:

```text
https://app.example.com/auth/callback
https://app.example.com/auth/callback/
https://app.example.com:443/auth/callback
https://APP.example.com/auth/callback
https://app.example.com/auth/%63allback
```

Never guess the AS will canonicalize/normalize them to "the same thing." Per client registration/profile, **emit the exact registered string** in both authorization requests and token exchanges. If an SDK normalizes URLs, verify actual SDK and AS behavior rather than adding wildcards to hide mismatches.

### 11.4. Return URL Is Not Redirect URI

A flow may return users to where they started:

```text
Before login:            /orders/42
Fixed OAuth redirect URI: /auth/callback
After valid callback:    /orders/42
```

Store the return path inside the pending transaction; permit **only safe internal relative paths**, rejecting external schemes/hosts, `//evil.example`, backslash/protocol tricks, or URLs containing tokens. When login fails, never redirect to a callback-supplied path.

## 12. Error Callbacks: Never Skip Transaction Validation

The AS may return an **authorization error** instead of a code—for instance, user consent denial:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/auth/callback?error=access_denied&state=STATE_S
```

The client must verify the **callback actually matches a pending transaction** before acting on the error for routing or status display. Never establish a session from an error, and never treat a response carrying both `error` and `code` as successful.

### 12.1. Classifying Errors by Layer

| Scenario | Layer | Handling |
| --- | --- | --- |
| `redirect_uri` does not match registration. | AS authorization endpoint. | AS **must not redirect to the invalid URI**; fix config without leaking request data. |
| `error=access_denied` with valid state. | Authorization response. | User declined/canceled; create no new session and grant no scopes. |
| `error=login_required` with `prompt=none` under OIDC profile. | OP authorization response. | Do not auto-authenticate; optionally start an interactive flow per UX/policy. |
| `error=consent_required` or `interaction_required`. | OP/AS authorization response. | Do not auto-grant scopes; handle interaction when appropriate. |
| Callback missing/wrong `state`. | Client callback validation. | Reject, audit safely, never exchange code. |
| Callback carries `code` with no pending transaction. | Client. | Reject code injection/replay; never fabricate state/verifier. |
| Authorization response `iss` differs from expected issuer. | Client mix-up defense. | Reject **before token exchange**. |
| Expired/consumed code, wrong PKCE verifier. | AS token endpoint. | `invalid_grant` or appropriate error; never retry with other verifiers. |
| OIDC ID Token invalid signature/issuer/audience/nonce. | RP post-exchange validation. | Do not create session; never accept that ID Token as a principal. |
| Token endpoint unreachable. | Network/AS. | Clean up/retry transaction per profile; never report login success before verifying tokens. |
| Callback route 404 or SPA script error. | Hosting/router/browser. | Fix routing; never "work around" via fragment tokens or wildcard redirects. |

### 12.2. General Rules for Error Responses

- **Never display raw queries** containing `code`/`state` in public error bodies, tracking events, or support links.
- **Never redirect users to an arbitrary external `returnUrl`** taken from the callback.
- **Never forward codes or tokens to a different AS to retry.**
- **Never create an authenticated session** until the authorization response and ID Token (when used) are verified.
- Emit neutral error categories and **correlation IDs** for troubleshooting without logging raw authorization codes, verifiers, ID Tokens, or credentials.
- **Never retry the same authorization code endlessly**; codes are single-use. When a transaction fails irrevocably, start a new authorization request with fresh state/verifier/nonce.

### 12.3. Handling Repeated Callbacks

Users may reload the callback, press Back, or two network retries may deliver the same code:

```text
T0: GET /auth/callback?code=K&state=S -> PASS
T1: transaction S consumed, AS code K consumed
T2: GET /auth/callback?code=K&state=S -> REPLAY/ALREADY_PROCESSED
```

The client may redirect to a clean status/login page, but **must never mint a new session from a repeated callback**, call APIs with an old code, or skip `state` checks just because "the user already logged in."

## 13. Java/Spring Security: Configuring Redirect URIs for a BFF

**Spring Security OAuth2 Client** automatically manages authorization requests, `state` correlation, callback handling, and token exchange per client registration. Prefer the vetted framework/SDK mechanisms over hand-coding a `@GetMapping("/callback")` parsing `code`.

### 13.1. Sample Spring Boot Configuration

```yaml
# Illustrative example; property names follow Spring Boot OAuth2 Client.
# Inject real client secrets via secret manager/environment; never commit them.
spring:
  security:
    oauth2:
      client:
        registration:
          identity:
            provider: identity
            client-id: portal-bff
            client-secret: "<secret-from-secret-manager>"
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope:
              - openid
              - profile
        provider:
          identity:
            issuer-uri: https://login.example.com
```

For a BFF deployed at base URL `https://app.example.com` with registration ID `identity`, the resulting callback is typically:

```text
https://app.example.com/login/oauth2/code/identity
```

**Register this exact URI with the AS.** Never register a different URI like `https://app.example.com/auth/callback` expecting Spring to rewrite it unless you also configure the matching redirection endpoint.

### 13.2. Spring Security Filter Chain

```java
// Illustrative Spring Security 6 style.
@Configuration
@EnableWebSecurity
class WebSecurityConfig {

    @Bean
    SecurityFilterChain webChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/login", "/error",
                                 "/signed-out").permitAll()
                .anyRequest().authenticated())
            .oauth2Login(Customizer.withDefaults());

        // Never disable CSRF app-wide merely because login uses redirects.
        // Spring Security enables CSRF protection for web sessions by default
        // under standard configuration.
        return http.build();
    }
}
```

**Verify exact library/AS versions** before deployment. Confirm Code+PKCE `S256` is actually active for your client registration/flow; **having a confidential client secret is not a reason to turn off PKCE** when AS/security policies require it.

### 13.3. Never Build Redirect URIs from Untrusted Request Hosts

Counterexample:

```java
// INSECURE: attackers can influence Host if proxy checks are missing.
String callback = "https://" + request.getHeader("Host")
    + "/login/oauth2/code/identity";
```

Safe approach:

```java
// Illustrative: configure trusted external URI via deployment config.
String registeredCallback =
    "https://app.example.com/login/oauth2/code/identity";
```

If using dynamic `{baseUrl}` from forwarded headers, restrict trusted ingress/proxies, overwrite/sanitize `Forwarded`/`X-Forwarded-Host`/`X-Forwarded-Proto`, and enforce a host allowlist. **Never accept arbitrary client-supplied host headers as trusted OAuth redirect URIs.**

### 13.4. Never Parse Authorization Codes in an Ad-Hoc Controller

Counterexample:

```java
@GetMapping("/login/oauth2/code/identity")
public String callback(@RequestParam String code) {
    // WRONG: exchanges code or creates session without checking state/PKCE/issuer.
    userSession.loginFromCode(code);
    return "redirect:/dashboard";
}
```

A valid callback requires transaction/issuer binding, code exchange, and OIDC ID Token validation; rely on `oauth2Login`/vetted SDKs so nothing is skipped. Any custom handler requires a dedicated threat model, integration tests, and security review—never an open controller accepting `code`.

### 13.5. Post-Login Return Path in Spring

A success handler can redirect to a validated **internal path** stored in the saved request/session. If allowing `continue`/`returnUrl` parameters:

```text
Allow:
  /dashboard
  /orders/42

Reject:
  https://attacker.example/capture
  //attacker.example/capture
  javascript:...
  /auth/callback?access_token=<AT>
```

Never write a success handler reading an arbitrary request string and passing it to `sendRedirect(value)`. Frameworks may use saved-request logic; constrain allowed destinations and Host/proxy headers as covered in Section 11.

## 14. Common Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Proper Fix |
| --- | --- | --- |
| Registering `https://*.example.com/*`. | Compromised subdomains/routes can receive codes. | Specific URIs, exact matching. |
| Allowing `http://` callbacks in production browser apps. | Interception and downgrade risks. | Trusted HTTPS domains; separate dev-only local exceptions at AS. |
| Swapping `redirect_uri` on the token request. | `invalid_grant` or binding failure; enables client/issuer confusion. | Store and reuse the exact URI from the authorization transaction. |
| Using `/#/callback` as redirect URI. | Fragments are unseen by servers; breaks response/SPA routing. | Real path callback, handle code, then route internally. |
| AS redirects mismatch errors to attacker-supplied URI. | Turns AS into an open redirect / leak oracle. | Display errors directly at the AS; never redirect to invalid URIs. |
| Using `?next=https://...` from callback as final redirect. | Open redirect / phishing / leaks. | Store internal return path inside the transaction. |
| Accepting callbacks with `code` lacking valid `state`. | Login CSRF / code injection. | State/browser binding/one-time/TTL/issuer checks. |
| Assuming PKCE eliminates issuer mix-up defenses across multiple OPs. | Codes may be posted to the wrong token endpoint. | Expected issuer + RFC 9207/profile-equivalent mix-up defenses. |
| Embedding `code_verifier` inside URL `state`. | Leaks verifier alongside code, defeating PKCE. | Keep verifier in protected transaction storage. |
| Reusing a static `state`/verifier across logins. | Replay, session mix-up, broken CSRF defense. | Random per-flow, consumed once. |
| Global `currentState` variable shared across tabs. | Wrong verifier/nonce or session swapping. | State→transaction map; manage TTLs and multi-tab flows. |
| Hardcoding `client_secret` in SPA bundles. | Secret extractable from JS bundle. | Public client Code+PKCE or confidential BFF. |
| Opening wildcard CORS to fix redirect mismatches. | Does not fix callback URI; creates overly broad CORS. | Fix URI registration; configure exact-origin CORS separately. |
| Dropping state checks when `SameSite=Lax` drops cookies on `form_post`. | Login CSRF or unbound callbacks. | Fix response mode/cookie/transaction binding cleanly. |
| Running analytics on callback page before handling code. | Code/state leak into vendor telemetry. | Minimal callback, no-referrer, log redaction, clean redirects. |
| Ignoring ID Token `aud`/`nonce` mismatches. | Cross-client token confusion or replay. | Verify OIDC ID Token against expected transaction. |
| Using ID Token as an API bearer token post-callback. | Wrong token purpose/audience. | Use access token matching RS audience/scope. |
| Delivering AT via `?access_token=` to skip token endpoint. | Exposes token in URL/history/logs; implicit-style risk. | Code+PKCE; AT via token response and headers/BFF. |
| Trusting `X-Forwarded-Host` from the public internet. | Host header injection / URI confusion. | Trusted proxies + allowlist + fixed external URL. |
| Treating cleaned URL after `history.replaceState` as never leaked. | Logs/history/analytics may already hold copies. | Redact at the edge and protect callbacks upfront. |
| Forcing hidden iframe `prompt=none` login for all browsers. | Third-party cookie restrictions break login. | Top-level Code+PKCE or compliant OP/BFF patterns. |
| Logging full callback URLs in server logs/APM. | Leaks codes/states/transaction data. | Redact queries at source; log route templates/correlation IDs. |

## 15. Real-World Scenarios: From Misconfiguration to Attack

### 15.1. Unmanaged Legacy Subdomain Callback

**Context:** an organization once registered:

```text
https://old-login.example.com/callback
```

After migrating infrastructure, DNS for `old-login` still points to a decommissioned service, risking subdomain takeover. If the AS still permits the old callback, authorization responses can go to an origin the organization no longer controls.

**Remediation:**

1. Maintain an inventory of **client registrations and redirect URIs**.
2. Register callbacks only on actively operated domains/paths with controlled TLS.
3. Remove legacy URIs from the AS once migration finishes; never keep them "just in case" indefinitely.
4. Never use subdomain wildcards to avoid updating registrations.
5. Audit code/transaction exposure while the old URI remained active; PKCE reduces single-code interception without replacing domain governance.

### 15.2. Login CSRF Using an Attacker Account's Callback

**Context:** attacker initiates login into account A, obtains a code, and sends the callback URL to the victim:

```text
https://app.example.com/auth/callback?code=CODE_A&state=STATE_A
```

**Broken behavior:** callback accepts the code without verifying browser-bound state, signing the victim's browser into user A's session.

**Correct behavior:** no pending transaction `STATE_A` exists for the victim's browser → reject. Even on a coincidental state collision bug, code/PKCE verifier/issuer/browser binding must still verify. Never fabricate transactions from callback-supplied state.

### 15.3. SPA and BFF Sharing One Client ID with Two Redirect URIs

```text
Client ID: portal
SPA callback: https://app.example.com/auth/callback
BFF callback: https://api.example.com/login/oauth2/code/portal
```

Differences in public/confidential status, token storage, client authentication, CORS, and cookies make a single shared registration hard to govern. If one client ID serves both browser JS and a confidential server secret, **never treat an SPA holding that client ID as confidential**.

**Recommendation:** use **separate client registrations** for public SPAs and confidential BFFs wherever feasible, each with clear redirect URI/PKCE/client-auth policies. If an AS shares one client across URIs, verify the security profile is never downgraded to public and test cross-client redirect/token substitution.

### 15.4. Token Endpoint CORS Fails While Redirect URI Is Fully Valid

The AS redirects to `https://app.example.com/auth/callback` cleanly and the SPA extracts valid `code` and `state`. When JS calls `POST https://login.example.com/oauth2/token`, the browser throws a CORS error.

**Never:** change the AS redirect URI to a wildcard or disable PKCE to "let token responses through."

**Instead:** verify whether the AS supports browser public-client token endpoint calls; if so, configure **exact allowed origins**, methods, and headers while the token endpoint continues enforcing code/PKCE/client checks. If the AS forbids browser token exchanges, move to a properly registered BFF.

### 15.5. `response_mode=form_post` Drops the Correlation Cookie

The OP sends:

```http
POST /auth/callback HTTP/1.1
Host: app.example.com
Content-Type: application/x-www-form-urlencoded

code=CODE_K&state=STATE_S
```

With a `SameSite=Lax` correlation cookie on a **cross-site POST**, browsers omit the cookie, so the RP cannot locate the pending transaction.

**Never:** drop state validation or blindly accept `code`.

**Instead:** re-evaluate response mode, cookie `SameSite`, and trusted transaction binding; pick a configuration supported by your profile/SDK with proper CSRF protection and test in real browsers.

### 15.6. Login Succeeds Yet Returns 404

Static hosting for the SPA knows `/` but not `/auth/callback`. The AS redirects the browser to the callback and gets 404.

**Fix:** configure routing/fallback to serve the callback so the SDK processes it and redirects cleanly; **never** change the AS registration to `https://app.example.com/#/callback` or manually forward `code` onto `/` queries.

For a BFF callback, route it strictly to the **framework-protected backend filter/controller**, never falling back to the SPA.

### 15.7. Reverse Proxy Generates `http` URI Instead of `https`

With TLS terminated at a CDN, the BFF sees internal HTTP and constructs:

```text
http://app-internal:8080/login/oauth2/code/identity
```

The AS registered `https://app.example.com/login/oauth2/code/identity` and rejects it. Fix by configuring **external base URLs** and trusted proxy forwarding—never add wildcard or internal HTTP callbacks to production registrations.

### 15.8. Multiple OPs Sharing One Callback Enable AS Mix-Up

The user selects OP A. An attacker manipulates callback context so the client picks OP B's token endpoint from a query parameter. The client sends code K (issued by OP A) to OP B.

**Fix:** record **OP A** in transaction state before redirecting, validate `iss` per RFC 9207 when supported, or use distinct redirect URIs/mix-up defenses. **Never trust an unmatched query issuer to choose endpoints**, and never rely solely on post-exchange ID Token validation after already leaking the code.

### 15.9. Code Appears in APM Despite Clean App Redirect

A BFF callback receives `GET /auth/callback?code=K&state=S` and returns `302 /dashboard`. Browser URLs clear immediately, yet the reverse proxy logged `K` in `http.url`.

**Correct handling:** configure URL redaction at edge/proxy/APM and restrict retention; clean redirects are defense in depth. Short-lived codes and PKCE protect exchange, yet still treat code leaks as security exposures—especially if verifiers or client credentials also hit tracing.

### 15.10. User Presses Back to Return to the Callback Page

Browser history retains the callback URL; user hits Back after logging in:

```text
Attempt 1: code K / state S -> processed, consumed once.
Attempt 2: code K / state S -> transaction already consumed.
```

The client must **neither create a new session nor repeat token exchange with a used code**. Redirect cleanly to a safe page without exposing sensitive failure reasons. `history.replaceState` and clean server redirects reduce UX friction, while **one-time transaction/AS code consumption** remains the core control.

### 15.11. Return URL Redirects User to an Attacker Website

An app accepts `returnUrl=https://attacker.example` before login and redirects there post-callback. Users see a trusted OP login screen and suddenly land on an attacker site carrying URL/referrer data.

**Fix:** store only validated **relative internal paths**, blocking external schemes/hosts, path-normalization tricks, and credentialed queries; never read return URLs injected into callback responses by attackers.

### 15.12. Separating Login Callbacks from Logout Callbacks

Application config:

```text
OAuth redirect_uri:            /login/oauth2/code/identity
OIDC post_logout_redirect_uri: /signed-out
```

Registering `/signed-out` as a login callback to bypass a mismatch error sends authorization codes to a route never designed to verify them. **Never mix login and logout endpoints.** OIDC logout uses its own `state`/`id_token_hint` profile; `post_logout_redirect_uri` is used strictly as registered with the OP and never carries AT/RT in URLs.

## 16. Redirect URI Test Matrix for Browser Apps

**Shared test fixture:**

```text
Trusted issuer:      https://login.example.com
Client ID SPA:       web-spa (public)
Client ID BFF:       portal-bff (confidential)
Redirect URI SPA:    https://app.example.com/auth/callback
Redirect URI BFF:    https://app.example.com/login/oauth2/code/identity
Orders API audience: api://orders
Flow:                authorization_code + PKCE S256
Test transaction:    STATE_S -> verifier V, nonce N, issuer, redirect URI
```

Use **dummy codes/tokens/test accounts only**. Never store raw AT/RT/code_verifier or production credentials in test artifacts.

| Scenario | Expected Outcome |
| --- | --- |
| Authorization request uses exact registered redirect URI for `web-spa`. | AS accepts URI if all other checks PASS. |
| Right path with unregistered trailing slash. | AS rejects mismatch. |
| `http` scheme instead of `https` for production browser client. | AS rejects unregistered URI/HTTPS policy violation. |
| `:8443` port instead of registered port. | Rejected unless exact match. |
| Appended unregistered query `?next=...` on redirect URI. | Rejected; no wildcard relaxation. |
| `redirect_uri` points to attacker origin. | AS never redirects authorization response or error to attacker. |
| Wildcard subdomain `*.example.com` lets attacker subdomain receive code. | Security architecture FAIL; use exact URIs. |
| Registered URI contains `#fragment`. | Registration/flow rejected per redirect URI rules. |
| SPA attempts `/#/auth/callback`. | Test catches unsafe/invalid hash callback; use path callback. |
| Native loopback client uses dynamic port per RFC 8252. | Exception applies strictly to **native client profile**, never production SPAs. |
| Local dev `http://localhost:3000` while production URI stays HTTPS. | Dev/prod registrations separated; never accept arbitrary localhost outside dev policy. |
| Valid redirect URI yet CDN returns 404 on callback. | Hosting test FAIL; fix routing/fallback. |
| Valid redirect URI yet CDN caches callback response improperly. | Cache policy test FAIL; sensitive responses/queries never shared. |
| Reverse proxy builds callback from attacker `Host`. | Reject untrusted host; enforce fixed external URI/trusted proxy. |
| Spoofed `X-Forwarded-Proto` attempts HTTP/HTTPS downgrade. | Trust forwarded headers only from trusted proxies; block redirect hijack. |
| Callback with valid code/state from pending transaction. | Client checks state/issuer, exchanges with PKCE, checks ID Token if OIDC, starts session. |
| Callback code with wrong `state`. | Rejected; no code exchange or session creation. |
| Callback code missing `state`/transaction. | Rejects login CSRF/injection. |
| Callback with `state` from another browser/tab. | Never binds wrong browser transaction; rejected per storage binding. |
| Callback `state` already consumed. | Rejects replay; creates no new session. |
| Expired or already-used code. | AS token endpoint rejects with `invalid_grant`. |
| `code_verifier` does not match `code_challenge`. | AS rejects, issues no AT/RT. |
| Authorization request uses `code_challenge_method=plain` when policy mandates `S256`. | AS rejects / downgrade test FAIL. |
| Token exchange sends different `redirect_uri` from authorization request. | AS rejects binding mismatch. |
| Token exchange uses different client ID from the code's client. | AS rejects cross-client code redemption. |
| SPA bundle hardcodes client secret. | Security test FAIL; public clients hold no confidential shared secrets. |
| BFF confidential client sends wrong client authentication. | AS rejects; code alone is insufficient. |
| Browser receives callback from AS A on transaction expecting AS B. | Reject mix-up before token exchange. |
| RFC 9207 `iss` differs from expected issuer. | Reject; never send code to wrong issuer's endpoint. |
| AS lacks `iss` support in multi-issuer app. | Verify distinct redirect URIs or equivalent mix-up defense; never leave unprotected. |
| OIDC ID Token `aud` differs from RP client ID. | Reject ID Token; create no session. |
| OIDC ID Token nonce mismatches transaction nonce. | Reject ID Token; create no session. |
| OIDC ID Token `iss`/signature/`exp` invalid. | Reject identity assertion. |
| Callback returns `error=access_denied` with valid state. | Create no new session; render denial safely. |
| Callback error missing/wrong state. | Reject callback unbound to pending transaction. |
| Client receives both code and error together. | Never treat as success; fail closed per profile. |
| `prompt=none` callback returns `login_required`. | Do not treat user as logged in; optionally start interactive flow. |
| BFF Code Flow GET callback with valid `SameSite=Lax` cookie. | Transaction cookie arrives per browser policy; state still verified. |
| `form_post` cross-site POST drops Lax correlation cookie. | Test catches issue and adjusts flow/cookie/transaction strategy without dropping state. |
| SPA redirect succeeds yet token endpoint CORS blocks origin. | Correctly diagnosed as CORS; never add redirect URI wildcards. |
| Valid SPA token response CORS yet wrong `code_verifier`. | AS still rejects; CORS is not client authentication. |
| Callback page sends `location.href` to analytics. | Security test FAIL; codes/states never sent to third parties. |
| Gateway/APM logs raw `code`/`state`/`Authorization`. | Security test FAIL; redact at source. |
| Callback carries open redirect `next=https://attacker.example`. | Never navigates to attacker; allows only allowlisted internal return path. |
| SPA calls `history.replaceState` post-callback. | Displayed URL cleaned; never claim proxy logs were erased. |
| Service Worker intercepts callback and serves stale cached response. | Test catches bug; callback executes code handling rather than stale cache. |
| Browser Back/reload on consumed callback. | Never re-redeems code or mints session; redirects cleanly to safe page. |
| Post-login RP sends ID Token to Orders API. | Orders rejects wrong token purpose/audience. |
| Valid-audience AT missing `orders:write`. | RS returns `403 insufficient_scope`, not misdiagnosed as redirect error. |
| Valid AT with scope for order owned by another tenant. | RS enforces object-level authorization (403/404 per policy). |

### 16.1. Property Testing URI Matching

Do not test only one valid URI—generate **near-miss** variants against the registered URI:

```text
Registered:
  https://app.example.com/auth/callback

Mutation classes:
  scheme -> http
  host -> app.example.com.attacker.net
  host -> attacker.example.com
  port -> 8443
  path -> /auth/callback/
  path -> /auth/callbacK
  query -> ?next=https://attacker.example
  fragment -> #callback
  userinfo -> app.example.com@attacker.example
  encoding -> %2F, %2e, backslash normalization

Expected: AS accepts only URIs genuinely registered per policy.
```

**Never require the system to normalize every "seemingly equivalent" spelling**; this suite ensures parser quirks or malformed encodings never loosen redirect boundaries.

### 16.2. Testing Callback Transaction Races

```text
Thread A: Callback K/S arrives at RP and starts validating state S.
Thread B: Second callback K/S arrives at RP almost simultaneously.

Expected:
  - Only one callback consumes pending transaction S.
  - Only one code redemption succeeds at the AS.
  - Two user sessions are never created from the same S/K.
  - Audit/correlation logs never print K, verifier, or ID Token.
```

Across multi-node BFFs, use **atomic consume/CAS/transactions** rather than single-JVM locks. In SPAs, SDKs should process once and avoid overwriting session state during callback races.

### 16.3. Conceptual Java Test Examples

```java
// JUnit pseudocode with test doubles, not compile-ready SDK code.
@Test
void rejectsUnknownRedirectUri() {
    var request = oauthRequest()
        .clientId("web-spa")
        .redirectUri("https://attacker.example/collect");

    assertAuthorizationErrorWithoutRedirectToUntrustedUri(
        () -> authorizationServer.authorize(request));
}

@Test
void rejectsCallbackWithWrongState() {
    PendingTransaction tx = startLoginForCurrentBrowser();
    assertCallbackRejected(() -> client.handleCallback(
        "CODE_K", "STATE_FROM_ANOTHER_BROWSER"));
    assertFalse(sessionStore.authenticatedForCurrentBrowser());
}

@Test
void rejectsCodeExchangeWithWrongRedirectUri() {
    var code = issueCodeFor("web-spa",
        "https://app.example.com/auth/callback");
    assertOAuthError("invalid_grant", () -> tokenEndpoint.exchange(
        code, "https://app.example.com/other", verifierFor(code)));
}

@Test
void preventsCallbackReplayAcrossNodes() {
    PendingTransaction tx = startLoginForCurrentBrowser();
    assertExactlyOneSuccessFromConcurrentCallbacks(tx);
    assertEquals(1, tokenEndpoint.redemptionCount(tx.code()));
}
```

Test doubles `oauthRequest`, `authorizationServer`, `client`, and `tokenEndpoint` are **illustrative**. Real integration tests require an AS test server/harness configured with trust keys, registrations, browser cookie contexts, TLS/forwarded headers, and token endpoint semantics.

## 17. Auditing, Log Redaction, and Redirect URI Incident Response

### 17.1. What Should Be Audited?

When diagnosing `redirect_uri_mismatch` or callback injection, systems need enough context to trace the transaction **without leaking codes/tokens**.

```json
{
  "event_type": "OAUTH_CALLBACK_REJECTED",
  "event_id": "evt-45a2",
  "correlation_id": "login-req-8b2c",
  "client_ref": "portal-bff",
  "expected_issuer": "https://login.example.com",
  "redirect_uri_ref": "registered-callback-identity",
  "reason_code": "STATE_MISMATCH",
  "browser_transaction_ref": "tx-hmac-55a1",
  "http_route": "GET /login/oauth2/code/identity",
  "occurred_at": "2027-04-10T10:01:00Z"
}
```

These fields form an **illustrative application schema**, not a mandatory OAuth audit standard. `browser_transaction_ref` must be a pseudonymized reference **unusable as a credential**, with strict access control and retention.

| Data | Log Raw? | Replace With |
| --- | --- | --- |
| Authorization code | **No** | Correlation ID, `code_present=true`, code redemption outcome. |
| PKCE `code_verifier` | **No** | `pkce_method=S256` and verification outcome. |
| Full `state`/`nonce` | **No** in broadly accessible logs | Controlled transaction reference or HMAC fingerprint. |
| ID Token, access token, refresh token | **No** | Token purpose, issuer/client refs, outcome, and TTL category. |
| `Authorization`/`Cookie` headers | **No** | Header presence booleans/correlation. |
| Full callback URL | **No** | Route template + reason code; redact secret-bearing queries/paths. |
| Client secret/private key | **No** | Client authentication method + result. |
| Registered redirect URI | May log **reference/allowlisted URI** per access policy. | Avoid raw attacker-supplied URIs in audits/metrics when unneeded. |
| Untrusted `returnUrl` | Avoid verbatim in public logs. | Normalized rejection reason and route template. |

**Redaction belongs at the source:** CDNs/WAFs, reverse proxies, framework access logs, APM/spans/error reporters, analytics SDKs, support tools, and HAR exports. A Spring handler that skips logging `code` still leaks it if the gateway logs `$request_uri`.

### 17.2. Useful Metrics and Alerts

- **Redirect mismatch** counts by client registration/environment, never using full untrusted URIs as metric labels.
- Callback rejection rate for **state missing/mismatch/expired/replayed**; sudden spikes signal deploy bugs or probing.
- **Issuer mismatches** on multi-OP apps; never send codes to another token endpoint "to double-check."
- Token endpoint **`invalid_grant`** rate post-callback, indicating code reuse, PKCE errors, redirect binding failures, or clock/TTL skew.
- Separate **token endpoint CORS errors** from **redirect URI registration errors** so teams fix the right cause.
- Callback 404/503s, missing SameSite cookies, or unexpected cache hits on `/auth/callback`.
- Detections of `code=`/`access_token=`/`id_token=` patterns escaping redaction in URLs/traces; never store real values in metrics.

### 17.3. Incident: Discovering Codes Redirected to an Unknown Host

**Scenario:** security discovers authorization responses could route to `https://retired.example.com/callback`, no longer controlled by the organization.

Steps:

1. **Stop new code issuance to that URI:** delete/disable stale registrations; fix open redirects/client config.
2. **Scope the exposure:** client ID, issuer, registered URIs, exposure window, and whether the domain was taken over or receiving traffic.
3. **Assess code redemption:** were single-use codes, short TTLs, PKCE, and confidential client auth enforced; could attackers hold verifiers or client credentials?
4. **Respond to resulting tokens/sessions if compromise is evidenced:** revoke AT/RT/grants per AS/RS capabilities; verify API enforcement (offline JWTs may remain valid until `exp`).
5. **Audit logs/analytics/backups** for leaked codes/states/ID Tokens/ATs if legacy front-channel flows existed.
6. **Re-establish domain/redirect URI governance**, adding regression tests for URI matching, multi-tenancy, and CORS/proxies.
7. Document audits and notify per incident/privacy policies; never paste raw codes/tokens into tickets, emails, or chats.

**Never conclude "the code expired so there's no incident."** Check whether the code was exchanged before expiry, whether PKCE verifiers/client credentials matched, and which resources were accessed.

### 17.4. When Must Tokens Be Revoked?

An exposed authorization code alone **does not automatically mean** access tokens were compromised; PKCE/client binding may have blocked redemption. However:

- If an attacker redeemed the code or captured callback+verifier/client credentials, revoke/handle **issued ATs/RTs**.
- If the app ever emitted **Bearer ATs in URLs/fragments**, treat as token leakage and revoke directly at AS/RS.
- If a session suffered **login CSRF/account confusion**, invalidate the wrong session and audit actions performed under the attacker's account and account-linking flows.
- If an **ID Token** leaked, assess PII exposure, replay, and token-substitution risks at the RP; revoking ATs does not automatically invalidate ID Tokens everywhere.
- When the RS lacks instant JWT AT revocation, **communicate the remaining validity window** and tighten monitoring on sensitive APIs per threat model.

## 18. Self-Check Questions

1. What is `redirect_uri` in a browser app, and why is it considered a security boundary?
2. Distinguish `redirect_uri`, `authorization_endpoint`, `token_endpoint`, internal `returnUrl`, and `post_logout_redirect_uri`.
3. Does an authorization response `code=K&state=S` suffice for a client to treat the user as authenticated?
4. How should the AS match registered redirect URIs? Why are subdomain/path wildcards dangerous?
5. Can `https://app.example.com/#/callback` be registered as an OAuth redirect URI? Why or why not?
6. Does the RFC 8252 native loopback dynamic-port exception apply generally to production SPAs?
7. Why does an authorization code in a callback query differ from an access token in a URL?
8. What risk does `state` solve, and why must it bind to the browser/pending transaction?
9. How does PKCE `S256` help when a code leaks, and when can PKCE still fail to save the flow?
10. When supporting multiple OPs, why must the expected issuer be fixed **before token exchange**?
11. What role does RFC 9207's `iss` parameter play? What if the AS does not support it?
12. Can OIDC `nonce` replace `state` or PKCE?
13. Why might a single SPA origin hold two valid `state`/verifier pairs across two tabs?
14. Callback `state` matches, yet the ID Token `aud` belongs to another client: should a session be created?
15. Callback returns `error=access_denied`: should the client create a new session?
16. Why is `Referrer-Policy: no-referrer` not the sole control needed on callbacks?
17. How does a CORS origin differ from a registered redirect URI?
18. An SPA callback hits 404 after a successful OP redirect: should you add an AS wildcard or fix routing?
19. Why can a `SameSite=Lax` cookie work on top-level GET callbacks yet fail on `form_post` cross-site POSTs?
20. Why must `state` checks never be dropped to work around lost correlation cookies?
21. A reverse proxy behind TLS termination creates `http://app-internal`: where should this be fixed?
22. Why are browser-sent `Host`/`X-Forwarded-Host` headers untrustworthy for building redirect URIs?
23. Which risks does a BFF reduce compared to an SPA holding AT/RT in JS, and which risks remain?
24. If token endpoint CORS is blocked, may you disable PKCE or move access tokens into fragments?
25. How must a replayed callback be handled once state/code have been consumed?
26. A user was viewing `/orders/42` before login: how can you preserve the return path without creating an open redirect?
27. If an authorization code appeared in logs while the PKCE verifier stayed secret, can you guarantee AT/RT were never compromised?
28. How do OIDC ID Tokens and access tokens differ in audience and usage?

**Answer Key:**

1. It is the registered URL where the AS sends authorization responses; allowing arbitrary destinations lets attackers capture codes.
2. Redirect URI receives callbacks; authorization/token endpoints belong to the AS; returnUrl handles post-callback UX; post-logout URI belongs to the separate logout profile.
3. No. The client needs transaction/issuer/PKCE/token exchange and OIDC ID Token validation where applicable.
4. Exact matching per client registration/profile; wildcards expose codes to uncontrolled routes/subdomains.
5. No. OAuth redirect URIs cannot contain fragments, and HTTP servers do not receive fragments in request targets.
6. No. That exception targets native loopback clients, not wildcard ports on browser sites.
7. Codes are short-lived, single-use, and bound to client/redirect/PKCE; Bearer ATs can call RSs directly while valid.
8. Prevents callback injection/login CSRF; must match a browser-bound pending state and be consumed once.
9. A lone code cannot exchange for tokens; if attackers capture the verifier too or control the runtime, PKCE alone cannot protect it.
10. To prevent sending a code to the wrong issuer's token endpoint (AS mix-up).
11. Identifies the authorization response's issuer; if missing, use distinct callbacks or an equivalent mix-up defense.
12. No. Nonce binds the ID Token to the auth request, state binds the callback, and PKCE binds code exchange.
13. Two independent authorization transactions can coexist; map state→transaction instead of using one global variable.
14. No. ID Token `aud` must match the RP's client ID and all validation rules.
15. No. Denial is not successful authentication; verify state on the error response and handle UX safely.
16. Does not stop logs, history, destination URLs, or third-party scripts reading `location.href`.
17. CORS origins consist of scheme/host/port; redirect URIs include specific paths/queries for routing authorization responses.
18. Fix SPA routing/fallback or backend callback handling; never relax AS redirect URIs.
19. Browser SameSite policies normally omit Lax cookies on cross-site POSTs; design compatible response mode/transaction cookies.
20. Dropping state breaks callback/browser binding, opening login CSRF.
21. Configure trusted external URIs and proxy forwarding; never register internal HTTP hosts as production callbacks.
22. Attackers can spoof headers unless proxies overwrite/allowlist them, enabling host injection.
23. BFF keeps tokens server-side; still requires defending against XSS session riding, CSRF, backend compromise, and RS authz.
24. No. Fix token endpoint CORS properly or adopt a BFF; never downgrade security.
25. Never re-exchange or mint another session; reject or safely restart a fresh flow if needed.
26. Store an allowlisted relative internal path inside the transaction and redirect only after callback verification.
27. Cannot conclude with certainty; audit code redemption, verifier/credential exposure, and resulting tokens/sessions.
28. ID Tokens target the OIDC RP (`aud` = client ID) to authenticate users; ATs target RSs with matching resource audience and scopes.

## 19. Browser App Redirect URI Implementation Checklist

### 19.1. Client Registration and Environments

- [ ] Every OAuth client has clear **client ID, client type (public/confidential), trusted issuer, and redirect URIs**.
- [ ] Production browser apps use **exact HTTPS URIs**, without host/subdomain/path wildcards or arbitrary queries.
- [ ] AS enforces **exact** redirect URI matching per current profile; native loopback exceptions are never misapplied to SPAs.
- [ ] No registered URIs contain `#fragment`; callbacks live on **real paths**.
- [ ] **Dev/staging/prod** redirect registrations are separated, and retired URIs/domains are removed.
- [ ] Multi-tenant shared or per-tenant callbacks enforce trusted owner/issuer/tenant mapping without wildcards.
- [ ] Login `redirect_uri` is kept separate from OIDC logout `post_logout_redirect_uri`.
- [ ] On mismatches, the AS never sends authorization responses or errors to disallowed URIs.

### 19.2. Authorization Code Flow and Transactions

- [ ] Uses **`response_type=code` + PKCE `S256`**; never places Bearer AT/RT in front-channel URLs.
- [ ] Generates random `state` per authorization request, bound to browser/transaction with TTL and single-use consumption.
- [ ] Stores `code_verifier` client-side inside the transaction, **never in `state`/query URLs**.
- [ ] For OIDC, uses/validates `nonce` per flow/profile; validates ID Token issuer, audience, signature, expiry, and claims.
- [ ] Multi-AS clients record expected issuer at flow start and validate authorization response `iss` per RFC 9207 when supported or apply equivalent defense.
- [ ] Token requests target only the **trusted token endpoint**; codes are bound to client/redirect URI/PKCE and single-use.
- [ ] Callbacks never pick token endpoints, JWKS URLs, client IDs, or verifiers from unverified user inputs.
- [ ] Multi-tab/parallel transactions use a state→transaction map rather than a single global `currentState`.
- [ ] Callback `code`/state alone never counts as authentication; sessions start only post-verification.

### 19.3. SPA and Browser Policies

- [ ] Public SPA clients **contain no shared client secrets** in JavaScript bundles.
- [ ] Token endpoint CORS is configured for exact **origins** when SPAs call directly, never widening redirect URIs to wildcards.
- [ ] SPA callbacks have proper routing/fallbacks, never using hash-router fragments as registered redirect URIs.
- [ ] Callback pages are minimal, omitting external analytics/tracking/scripts prior to code processing.
- [ ] Callback serves `Referrer-Policy: no-referrer` and appropriate cache headers; cleans URLs promptly after safe handling.
- [ ] Codes, verifiers, ID Tokens, and AT/RT never linger in full URLs, history, shared logs, or analytics.
- [ ] CSP/XSS protections are active without pretending CSP or `history.replaceState` undoes URL token exposure.
- [ ] Cookie `SameSite` across top-level GET, `response_mode=form_post`, and third-party cookie limits tested in real browsers.
- [ ] Service Workers/CDNs never mis-cache callbacks or log code-bearing `request.url` to telemetry.

### 19.4. BFF / Spring Security

- [ ] BFF uses **confidential client credentials backend-side** and server-side token vaults; browsers receive `HttpOnly` session cookies.
- [ ] Spring OAuth2 client `redirect-uri` matches AS registration and the framework's redirection endpoint.
- [ ] PKCE `S256`, state/issuer binding, and OIDC validation verified against actual SDK/security profile behavior.
- [ ] External base URLs/forwarded headers come strictly from **trusted proxies/allowlists**, never attacker-controlled `Host` headers.
- [ ] Callback finishes validation before creating sessions, redirecting cleanly to safe relative internal paths on success.
- [ ] Context-appropriate `Secure`/`HttpOnly`/`SameSite`/`__Host-` cookies, server-side session invalidation, and CSRF protection enabled.
- [ ] Session logout/RT revocation runs as an explicit workflow; valid redirect URIs never prove tokens were revoked.
- [ ] Resource Servers still verify AT issuer, audience, expiry, scope, token type, and object/tenant permissions.

### 19.5. Risks, Logging, and Testing

- [ ] Open redirects blocked in `next`/`returnUrl`; callback queries never supply trusted return paths.
- [ ] Old domain/subdomain registered URIs pruned; domain ownership and TLS governed.
- [ ] Authorization `code`/`state`, PKCE verifiers, AT/RT, ID Tokens, and `Authorization`/`Cookie` redacted across CDN/proxy/APM/app logs.
- [ ] Error paths tested: mismatches, denied consent, `login_required`, missing/duplicate/expired state, code reuse, and token exchange failures.
- [ ] Multi-issuer/AS mix-up, cross-tenant/cross-client redirects, and nonce/audience/signature mismatches tested.
- [ ] CORS tested separately from redirect matching; HTTP vs. HTTPS, ports, trailing slashes, encodings, and queries tested.
- [ ] SPA fallback 404s, Service Worker caches, BFF forwarded headers, and SameSite/`form_post` tested.
- [ ] Multi-node callback races/replays tested; unverified authorization responses never mint sessions.
- [ ] Incident runbook covers code/AT/RT leaks: revoking where needed, checking RS enforcement, auditing logs, and fixing registrations.
- [ ] Uses fake tokens/test users exclusively; real codes/secrets never copied into tickets, CI logs, or documentation.

## 20. References

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** `3.1.2` Redirection Endpoint, `4.1` Authorization Code Grant, `4.1.3` token requests, and client/redirect binding.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** exact redirection URI matching with narrow native loopback exceptions, PKCE, authorization code injection/CSRF, AS mix-up, redirect security, and avoiding unsafe flows.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** `code_verifier`, `code_challenge`, `S256`, and defending intercepted authorization codes.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** identifying issuers in authorization responses to mitigate AS mix-up when supported.
- **RFC 8252 — OAuth 2.0 for Native Apps:** loopback redirect URIs and dynamic port exceptions for native clients, **never applied as browser app wildcards**.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** `Authorization: Bearer`, URI query token risks, and RS API protection.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** token type/audience/issuer in JWT access tokens vs. OIDC ID Tokens.
- **RFC 7009 / RFC 7662:** Token Revocation and Introspection when AT/RT leak or sessions/grants are revoked.
- **OpenID Connect Core 1.0:** Authorization Code Flow, Authentication Responses, ID Token validation, `nonce`, `state`, and legacy flows.
- **OpenID Connect Discovery 1.0:** trusted issuer metadata, authorization/token/JWKS endpoints, and client/OP trust boundaries.
- **OAuth 2.0 Form Post Response Mode:** authorization responses over HTTP POST when supported by AS/RP, protecting cookies/CSRF/callbacks.
- **OAuth 2.0 for Browser-Based Applications (IETF guidance):** public browser clients, Code+PKCE, token storage, and the BFF pattern.
- **MDN Web Docs — SameSite cookies, Referrer-Policy, CORS, History API, Service Workers:** browser behavior, cross-site callback cookies, referrers, and routing/caching.
- **OWASP OAuth 2.0 Cheat Sheet / Session Management Cheat Sheet / API Security Top 10:** redirect validation, CSRF, XSS, session cookies, and object-level authorization.

**Takeaway:** **A Redirect URI is the registered destination for an OAuth/OIDC authorization response, not an arbitrary return URL.** In browser apps, use **exact HTTPS callback URIs with exact matching, Authorization Code + PKCE `S256`, state/browser transaction binding, issuer mix-up defenses, and OIDC ID Token validation where applicable**. Public SPA clients and confidential BFFs differ in where token exchange and storage occur; **CORS, cookie SameSite, router fallbacks, and reverse proxies** must align accordingly without resorting to wildcards. Post-callback, **keep AT/RT out of URLs**, clear authorization codes, and redact logs; Resource Servers must still enforce issuer, audience, scope, lifetime, revocation state, and per-resource permissions. A valid redirect URI is a **necessary condition**, never sole proof that login and authorization are secure.
