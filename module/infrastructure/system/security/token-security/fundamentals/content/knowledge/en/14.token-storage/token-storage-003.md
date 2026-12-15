# SameSite and CSRF: Protecting Tokens Stored in Cookies

When a web application uses cookies to store a login session or refresh token, the browser can **automatically send those cookies** to the server whenever a matching request occurs. This convenience also creates an important security boundary: an attacker's website can try to make the user's browser **send a credential-bearing request to the legitimate application**. If the backend does not verify the request's origin and intent, actions such as changing an email address, adding a beneficiary, or revoking an API key can execute unintentionally. This is **Cross-Site Request Forgery (CSRF)**.

The **`SameSite`** cookie attribute helps restrict when the browser sends cookies on requests originating from another *site*. However, **SameSite is not a complete CSRF defense**. Designing safely requires understanding the difference between *site* and *origin*, `Strict`/`Lax`/`None` behavior, CSRF token mechanisms, `Origin`/`Referer` checks, Fetch Metadata, OAuth 2.0/OIDC callbacks, and how access/refresh tokens are stored.

In the **Token storage** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this lesson connects browser mechanics to the token trust model and lifecycle: JWTs, opaque tokens, access tokens, refresh tokens, issuer, audience, scope, issuance, verification, revocation, and preventing stolen or replayed tokens.

**Guiding principle:** a browser **automatically sending a cookie** does not mean the user **intentionally authorized the operation**. Session authentication, CSRF protection, and resource authorization are independent layers.

## 1. How Does CSRF Happen?

Suppose a user is logged into `https://bank.example.com` using a session cookie:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The user then opens `https://attacker.example.net`. The malicious page builds a form targeting the bank:

```html
<form action="https://bank.example.com/account/email" method="POST">
  <input type="hidden" name="email" value="attacker@example.net">
</form>
<script>
  document.forms[0].submit();
</script>
```

This form demonstrates the **attack concept**, not that it will succeed: with an explicitly set `SameSite=Lax` cookie, modern browsers generally **do not send the cookie on cross-site POSTs** like this example. However, if the cookie is configured as `SameSite=None` or the request comes from a **same-site yet cross-origin** source, the cookie may be included. A backend lacking CSRF protection may accept the request within the victim's session.

A successful CSRF attack typically requires:

1. The victim has a **credential automatically attached by the browser** to requests, such as a session cookie or refresh cookie.
2. The attacker can trigger a request to an endpoint with **state-changing effects**.
3. The server accepts the request without **verifying proof of intent** tied to a valid session/origin.
4. Other controls such as SameSite, CSRF tokens, Origin/Fetch Metadata, and authorization policies fail to stop the request.

The attacker does not necessarily need to read the response due to the **Same-Origin Policy (SOP)**. CSRF usually aims to make the browser **perform an action**, not steal the response payload. The ability to read a response and the ability to **send a request** are two different security questions.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant E as Attacker Website
    participant APP as Legitimate Application

    U->>B: Log into APP
    APP-->>B: Set-Cookie session (protected)
    U->>B: Open page E
    B->>E: GET malicious page
    E-->>B: Form/script targeting APP
    B->>APP: State-changing request
    Note over B,APP: Whether cookie is sent depends on SameSite, site, and request type
    APP->>APP: Check CSRF token/Origin + session + authorization
    alt All conditions satisfied
      APP-->>B: Execute legitimate action
    else Missing proof of intent or insufficient permissions
      APP-->>B: Reject
    end
```

## 2. Distinguishing **Same-Origin** and **Same-Site**

This is the most important distinction when using `SameSite`.

A URL's **origin** is the tuple **scheme + host + port**. For example, `https://app.example.com:443` has a different origin from `https://api.example.com:443` because the hostname differs, and a different origin from `https://app.example.com:8443` because the port differs.

**Site**, as applied by modern browsers using *schemeful same-site*, is typically based on **scheme + registrable domain (eTLD+1 per the Public Suffix List)**. Two subdomains can be **same-site** even when **cross-origin**. The registrable domain must be computed using the Public Suffix List—you cannot always take "the last two hostname labels."

| Request From Page | Target Request | Origin Relationship | Site Relationship (assuming HTTPS) |
| --- | --- | --- | --- |
| `https://app.example.com` | `https://app.example.com/api` | Same-origin | Same-site |
| `https://blog.example.com` | `https://app.example.com/api` | Cross-origin | **Same-site** |
| `https://app.example.com:8443` | `https://app.example.com/api` | Cross-origin | Same-site |
| `https://evil.example.net` | `https://app.example.com/api` | Cross-origin | **Cross-site** |
| `http://app.example.com` | `https://app.example.com/api` | Cross-origin | **Cross-site** under schemeful same-site |

**Consequence:** if an attacker controls `https://blog.example.com`, requests from there to `https://app.example.com` may still be considered **same-site**. `SameSite=Strict` or `Lax` cookies **do not block** this same-site request on their own. Yet SOP still treats them as **different origins**, so a CSRF token exposed only in same-origin responses (and not leaked via CORS) can provide an additional layer of defense.

This is why you must not treat every subdomain under `example.com` as equally trusted. A subdomain hosting user content, a blog, staging environments, or partner sites can become a launchpad for same-site CSRF if compromised.

### 2.1. Cookie Transmission Depends on Host/Path as Well as SameSite

`SameSite` does not operate in isolation. To be sent, a cookie must also satisfy:

- **Domain/host matching:** a host-only cookie is sent only to the host that set it; a cookie with `Domain=example.com` can be sent to multiple matching subdomains.
- **`Path`:** limits the request path receiving the cookie, but is **not a trusted security boundary** between apps on the same host.
- **`Secure`:** the cookie is sent only over a secure connection under browser rules.
- **Expiry:** `Max-Age`/`Expires` governs cookie lifetime in the browser, distinct from server-side validity of the session/refresh token.
- **`SameSite`:** restricts cookie attachment based on site relationship and navigation/request context.

**Whether a cookie still exists in the browser** and **whether a session/refresh token is still accepted by the server** are two separate conditions. Deleting a cookie does not revoke stolen credentials; the server must maintain proper lifecycles and revocation mechanisms.

## 3. Three `SameSite` Modes

### 3.1. `SameSite=Strict`

`Strict` permits cookies only on **same-site** requests under browser rules. Cookies are typically not sent when the user arrives at the application from a **cross-site** link/navigation.

Suitable when user experience does not rely on cookies during flows coming from external websites, such as certain highly sensitive sessions.

**Limitations:** `Strict` **does not block** requests from a **same-site** sibling subdomain, nor malicious requests triggered by **XSS on the application itself**. Additionally, `Strict` can cause OIDC login callbacks or links from emails to lose session context on the initial navigation step.

### 3.2. `SameSite=Lax`

`Lax` typically allows cookies on:

- **Same-site** requests; and
- Certain **cross-site top-level navigations using safe methods**, typically when a user clicks a `GET` link leading to the application.

`Lax` **typically does not attach cookies** on cross-site form `POST`s, subresource `fetch` calls, images, or iframes in normal contexts. This strikes a balance: links from emails/external sites still open the app with the session active.

**Important warning:** do not rely on a browser's "default Lax" as a fixed security contract. Some browsers implement **Lax-by-default** variants with a short post-creation POST exception (commonly described as around two minutes) when **`SameSite` is omitted**. This exception is no reason to omit CSRF controls. Set `SameSite=Lax` **explicitly** and protect state-changing endpoints.

### 3.3. `SameSite=None; Secure`

`None` permits cookies to be considered in **cross-site contexts**, provided the cookie satisfies host/path/browser policies. Modern browsers require `SameSite=None` to be paired with **`Secure`**.

```http
Set-Cookie: __Host-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=None
```

This setting may be required in certain iframes, cross-site integrations, or form POST callbacks, yet **it lowers the CSRF barrier provided by SameSite**. You must add CSRF tokens, origin checks, and other independent defenses.

**No guarantee cross-site cookies will always be sent:** browsers may block third-party cookies, apply partitioning, or enforce additional privacy policies. Never design mandatory flows around third-party cookies without testing target browsers.

### 3.4. Comparison Table

Assume the cookie matches domain/path, already exists, and no legacy/browser-specific exception applies:

| Request Scenario | `Strict` | `Lax` | `None; Secure` |
| --- | --- | --- | --- |
| Same-site, same-origin `POST` | May send | May send | May send |
| Same-site, **cross-origin** `POST` from subdomain | **May send** | **May send** | May send |
| Cross-site top-level link `GET` | Usually **no** | **May send** | May send |
| Cross-site top-level form `POST` | No | Usually **no** | May send |
| Cross-site `fetch`/subresource/iframe | No | Usually **no** | May send |

"May send" means **SameSite itself does not block it**; the cookie remains subject to domain, Secure, third-party cookie policies, Fetch `credentials`, and browser settings. This table is a design model, not a substitute for real browser testing.

## 4. Cookie Attributes to Set Alongside `SameSite`

Example session cookie for a BFF/web backend:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
Cache-Control: no-store
```

| Attribute | Function | Does Not Replace |
| --- | --- | --- |
| `Secure` | Sent only over HTTPS per browser rules | CSRF protection or server-side data encryption |
| `HttpOnly` | Prevents JavaScript from accessing cookie value via `document.cookie` | XSS prevention; XSS scripts can still call same-origin APIs |
| `SameSite` | Limits cookie attachment in cross-site requests | CSRF tokens and origin checks across all cases |
| `Path=/` | Specifies path scope where cookie applies | Authorization between apps on the same host |
| Omit `Domain` | Creates a **host-only cookie**, limiting receiving hosts | Defenses against CSRF from same-site subdomains |
| `Max-Age`/`Expires` | Browser cookie lifetime | Server-side credential expiry, revocation, or rotation |
| `__Host-` prefix | Requires `Secure`, `Path=/`, and **no `Domain`** in supporting browsers | Preventing all CSRF or XSS behaviors |

**Prefer host-only cookies** for sessions. Setting a broad `Domain=.example.com` causes many subdomains to receive the session cookie and increases leakage/cookie injection risks. The `__Host-` prefix tightens host binding, yet **does not stop a subdomain from making the browser send requests to the legitimate host**.

### 4.1. Which Cookie Design for Refresh Tokens?

An architecture with a browser and backend typically applies:

- The browser holds only an opaque session cookie with `HttpOnly; Secure; SameSite=...`.
- A **Backend-for-Frontend (BFF)** or server-side session store holds access/refresh tokens on the server, never exposing refresh tokens to JavaScript.
- The BFF uses the access token to call resource servers with the proper `aud`/`scope`, and sends the refresh token to the **AS token endpoint**, never to business APIs.

If an application chooses to store a **refresh token directly in an HttpOnly cookie**, endpoints reading/refreshing that cookie must be protected as an **automatically attached credential**; cookies are not inherently immune to CSRF. Without server-side binding and proper revocation/rotation, a leaked token can still be reused.

### 4.2. LocalStorage, Memory, and Cookies Do Not Share the Same Threat Model

| Credential Storage | Characteristics | Main Risks |
| --- | --- | --- |
| `HttpOnly` cookie | Browser auto-attaches per domain/path/SameSite | CSRF if endpoint is unprotected; XSS can trigger same-origin requests |
| JavaScript memory | Script adds access token to `Authorization` header | XSS can steal/use it; token lost on reload |
| `localStorage`/`sessionStorage` | Readable by JS, not auto-attached to requests | XSS can read token; persistence varies |
| BFF server-side token store | Browser holds only session cookie; server manages OAuth credentials | Protecting session cookie, CSRF, store/token lifecycle, backend trust boundary |

A bearer token added manually by frontend JS to `Authorization: Bearer ...` **is not automatically attached by the browser** on requests initiated by another site, so it does not share the classic session-cookie CSRF mechanism. However, if the app also uses session cookies or misconfigures CORS for untrusted origins, attack surfaces still exist. **XSS, token theft, and replay do not vanish** simply by avoiding cookies.

## 5. Why Is SameSite Not Enough to Stop CSRF?

### 5.1. Cross-Site Top-Level GET Still Sends Cookies Under Lax

If a backend performs mutations via GET:

```http
GET /account/delete?confirm=true HTTP/1.1
Host: app.example.com
```

An attacker can trick a user into clicking a link to this URL. Under `SameSite=Lax`, the cookie may be sent because it is a **top-level GET navigation**. State-changing GET endpoints are therefore a serious design flaw.

**GET, HEAD, OPTIONS, and TRACE must preserve safe semantics under applicable HTTP rules:** never design business state mutations behind GET/links/images. This reduces risk, though **it does not replace CSRF protection on POST/PUT/PATCH/DELETE**.

### 5.2. Sibling Subdomains Are Same-Site Yet Cross-Origin

`https://usercontent.example.com` and `https://app.example.com` can be same-site. Even if the app's session cookie is host-only and `SameSite=Strict`, the browser may still attach the cookie **when a request is sent to app** from the same-site subdomain.

The attacker does not need to read the cookie; triggering a cookie-bearing request to a sensitive endpoint suffices. **CSRF tokens unreadable cross-origin** and exact-match Origin validation add an extra defensive layer. Untrusted content subdomains should be modeled as potential attack sources in the threat model.

### 5.3. XSS on the Same Origin

If an attacker runs JavaScript on `https://app.example.com` (via XSS), that script can call same-origin APIs with the user's cookie. `HttpOnly` limits **reading the cookie value** but does not prevent automatically authenticated same-origin requests. CSRF tokens may also be read or used by same-origin scripts depending on design.

Hence, **XSS prevention and CSRF prevention are complementary**. Defend against XSS with escaping, sanitization where needed, CSP, and safe frontend design; never cite SameSite or HttpOnly as proof that XSS is mitigated.

### 5.4. CORS Is Not CSRF Protection

**Cross-Origin Resource Sharing (CORS)** mainly controls JavaScript's ability to **read responses** and certain cross-origin requests requiring preflight. It **does not block all browser-sent requests**, such as cross-origin HTML form POSTs with standard content types.

Even when SOP/CORS blocks reading the response, the server may already have executed the state change. Conversely, reflecting arbitrary origins with `Access-Control-Allow-Credentials: true` exposes data to untrusted origins.

For genuinely permitted cross-origin cookie-based APIs, you must have:

1. An **exact** origin allowlist—never reflect arbitrary origins or rely on inferred wildcards.
2. Proper credentials configuration and allowed headers/methods.
3. CSRF protection on state-changing endpoints.
4. Tested and appropriate SameSite/third-party cookie policies.

**Do not rely solely on endpoints accepting JSON or triggering CORS preflight** without testing all content types, parsers, redirects, and "simple requests" browsers can emit.

## 6. Defense in Depth: CSRF Tokens, Origin, and Fetch Metadata

### 6.1. Synchronizer Token Pattern

This is a common pattern for **apps with server-side sessions**:

1. The server generates a strong random CSRF token (CSPRNG) bound to the **current session**.
2. The token is embedded in pages/forms or responses **readable only by the valid origin**.
3. On state-changing requests, the frontend sends the token via a `_csrf` field or `X-CSRF-Token` header.
4. The server compares it against the **session-bound** value using constant-time comparison, executing only after checks pass.
5. Tokens have lifecycle/rotation aligned with login/logout or session regeneration; missing/invalid tokens are rejected.

```text
Session cookie (HttpOnly)    -> Browser auto-sends to APP
CSRF token (session-bound)   -> Same-origin form or script must present it

Backend requires: valid session AND valid CSRF token
              AND Origin/Fetch Metadata policy passes
              AND business authorization passes
```

An attacker from another origin can construct a form, but **normally cannot read responses containing the CSRF token** thanks to SOP (unless CORS is misconfigured) and cannot guess a strong random token.

**Do not put CSRF tokens in URLs**: URLs easily leak into history, analytics, logs, and `Referer`. Never generate predictable tokens from user IDs, timestamps, or public data. Responses containing private CSRF tokens/sessions should not be publicly cached.

### 6.2. Double-Submit Cookie and Signed Variants

Another option is **double-submit cookie**: the browser holds a CSRF cookie and the client copies that value into a header/form; the server compares both sources.

**Naive double-submit** merely checking "cookie == header" risks **cookie injection** if an attacker can set cookies for a shared domain, especially via a compromised subdomain. A recommended mitigation is **signed double-submit**: create a token with a server-keyed MAC/HMAC **bound to the session** (not merely signing an independent random value usable across any session).

Logical structure example:

```text
random_nonce = CSPRNG(128+ bits)
mac = HMAC(server_csrf_key, session_binding || random_nonce)
csrf_token = encode(random_nonce, mac)

Accept only if:
  session is valid,
  token has valid MAC,
  MAC binds to the right session,
  cookie/header or submitted field follows contract,
  Origin and method policies pass.
```

This is **pseudocode**, not a standard CSRF token format. Encode fields unambiguously before computing the MAC; avoid exposing raw `session_id` in client tokens when unnecessary, using an appropriately designed binding instead. If the frontend must read the CSRF cookie, the **CSRF** cookie may omit HttpOnly per framework choice; **session/refresh credentials** still require HttpOnly when stored in cookies. Do not confuse the two cookies.

### 6.3. Checking `Origin` and `Referer`

For sensitive operations, the backend can verify that the request's `Origin` **exactly matches** the allowed application origin:

```text
Allowed origin: https://app.example.com

Origin: https://app.example.com          -> may accept
Origin: https://blog.example.com         -> reject unless allowlisted
Origin: https://app.example.com.evil.net -> reject
Origin: null                             -> handle per policy, do not trust blindly
```

If `Origin` is absent, some systems fall back to `Referer` (parsing the URL and matching scheme/host/port) or **fail closed** on sensitive endpoints. Never compare with `startsWith` or substring checks. Behind a reverse proxy, **expected origin** must come from trusted configuration, and proxy headers must only be trusted from authorized proxies.

**Origin/Referer is an additional defensive layer**, not a universal substitute for CSRF tokens across all architectures. Some clients/browsers or privacy policies omit headers, requiring a tested handling strategy rather than automatic bypass.

### 6.4. Fetch Metadata (`Sec-Fetch-*`)

Browsers support **Fetch Metadata request headers** such as:

- `Sec-Fetch-Site: same-origin` — request comes from the same origin.
- `Sec-Fetch-Site: same-site` — same site, though potentially **cross-origin**.
- `Sec-Fetch-Site: cross-site` — comes from a different site.
- `Sec-Fetch-Site: none` — certain navigations with no initiating site, such as typing a URL directly.

Backends can reject state-changing `cross-site` requests, enforce dedicated policies for `same-site` cross-origin calls, and permit legitimate navigation flows. **Do not treat `same-site` as equivalent to `same-origin`** if untrusted subdomains exist.

These headers add defense-in-depth, though not every client sends them. Non-browser clients can also forge headers; therefore do not use Fetch Metadata to authenticate client identity. Combine with sessions, CSRF tokens, Origin, and authorization.

## 7. Java Example: Blocking POST When CSRF Token Is Missing

Below is **Java-like pseudocode** for a session-based backend. Its goal is to show check ordering; interfaces `SessionStore`, `Request`, and `Response` are not specific framework APIs. In real applications, use **your framework's tested and properly configured CSRF middleware**.

```java
Response updateRecoveryEmail(Request req) {
    // Session ID comes only from a valid cookie and trusted session store.
    Session session = sessionStore.requireActive(
        req.cookie("__Host-session")
    );

    if (!req.method().equals("POST")) {
        return methodNotAllowed();
    }

    // Expected origin from backend config, not arbitrary request Host.
    String expectedOrigin = "https://app.example.com";
    String origin = req.header("Origin");
    if (!originPolicy.acceptStrictOriginOrTrustedFallback(
            origin, req.header("Referer"), expectedOrigin)) {
        return forbidden("untrusted_origin");
    }

    // Sent by frontend, not automatically attached in session cookie.
    String suppliedToken = req.header("X-CSRF-Token");
    byte[] expected = session.csrfSecret();
    byte[] supplied = csrfCodec.decodeValidOrReject(suppliedToken);
    if (!MessageDigest.isEqual(expected, supplied)) {
        return forbidden("csrf_failed");
    }

    Account account = accounts.findById(session.accountId());
    if (!authorization.canUpdateRecoveryEmail(
            session.principal(), account)) {
        return forbidden("not_authorized");
    }
    return accountService.updateRecoveryEmail(
        account, req.validatedBody().recoveryEmail()
    );
}
```

**Implementation notes:**

- `session.csrfSecret()` must be generated via CSPRNG and properly bound to the session; the token must not be client-chosen.
- `decodeValidOrReject` must validate encoding, length, and malformed values before comparison; never let null/empty strings pass.
- Every state-changing request needs shared middleware, not just the email endpoint. Distinguish **CSRF** checks from **role/owner/tenant** authorization.
- If the auth session lives in a cookie, **that cookie itself** still needs `Secure`, `HttpOnly`, `SameSite`, and a reasonable lifetime.
- When the user logs in again or changes session ID, ensure the CSRF token binds to the **new session** and cannot be used across sessions.

A same-origin frontend can send:

```javascript
// csrfToken is provided by the backend via a same-origin response,
// never taken from a URL or hardcoded in public JavaScript.
async function updateRecoveryEmail(email, csrfToken) {
  const response = await fetch("/account/recovery-email", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrfToken
    },
    body: JSON.stringify({ email })
  });
  if (!response.ok) {
    throw new Error("Request rejected");
  }
}
```

With **Spring Security**, keep default CSRF configuration appropriate for session-cookie apps and select a `CsrfTokenRepository` matching how the frontend receives tokens. For example, `CookieCsrfTokenRepository` (allowing JS to read the CSRF cookie) **is not** an automatic substitute for an `Origin`/same-site threat model; header mapping and token handling (including BREACH protection in framework versions) must be verified for your Spring Security version. **Do not globally disable CSRF just because APIs return JSON.**

## 8. SameSite and OAuth 2.0/OIDC: Impact on Login Callbacks

Web applications often redirect users to an **authorization server/identity provider** and receive callbacks at the client's **redirect URI**. Here `SameSite` must be understood alongside **OAuth login CSRF**.

### 8.1. Authorization Code Flow with Top-Level GET Redirect

Example:

```mermaid
sequenceDiagram
    actor U as User
    participant RP as Client/Relying Party
    participant OP as OpenID Provider / AS
    participant B as Browser

    U->>RP: Initiate login
    RP-->>B: Set-Cookie login-session; SameSite=Lax
    RP-->>B: Redirect to OP with state, nonce, PKCE
    B->>OP: Authorization request
    OP->>U: Authenticate and consent if needed
    OP-->>B: Redirect GET to RP/callback?code=...&state=...
    B->>RP: Top-level GET callback, may attach Lax cookie
    RP->>RP: Verify state + session binding
    RP->>OP: Exchange code with code_verifier
    OP-->>RP: ID token/access token per flow
    RP->>RP: Verify ID token, issuer, audience, nonce
```

With **`SameSite=Lax`**, the correlation/session cookie can be sent on a **top-level cross-site GET redirect** from the OP back to the RP. With **`SameSite=Strict`**, that cookie is usually omitted on the initial callback request, leaving the RP unable to locate the initiated login state.

**Do not skip `state` validation just to make the callback work.** Evaluate temporary flow cookies, properly bound server-side storage, and a SameSite strategy matching the actual redirect behavior.

### 8.2. What If OIDC Uses `response_mode=form_post`?

When the OP returns responses via **form POST** from the OP's site to the RP callback, a `SameSite=Lax` cookie is usually **not sent** because it is a cross-site top-level POST.

Design choices include:

- Using top-level GET callbacks if the flow/profile allows and matches the threat model.
- Designing server-side state correlation **that does not depend solely on a cookie dropped by SameSite**, while still preventing login CSRF, code injection, and session swapping.
- Where a cookie on cross-site POST is genuinely required, configuring a tightly scoped dedicated flow cookie with `SameSite=None; Secure`, combined with `state`, session binding, and proper CSRF/origin defenses.

**Do not switch all session cookies to `SameSite=None` as a quick fix for a broken callback.** Consider third-party cookie restrictions, real flows, top-level navigation, and your OIDC library's correlation mechanism.

### 8.3. Distinguishing `state`, `nonce`, and PKCE

| Mechanism | What Does It Protect? | Does Not Replace |
| --- | --- | --- |
| **OAuth `state`** | Binds authorization response to the initiated browser request/session; prevents login CSRF and response injection when used properly | CSRF tokens for all business POSTs |
| **OIDC `nonce`** | Binds the ID token to the login request per OIDC rules | `state` checks or resource authorization |
| **PKCE** | Binds the authorization code to the client that created the code challenge/verifier, mitigating code interception/injection per threat model | Full web session CSRF protection |
| **SameSite on RP cookies** | Limits when the browser sends correlation/session cookies | `state`, `nonce`, PKCE, and issuer/audience validation |

`state` must be unpredictable, have an expiration, **be verified on callback arrival**, bind to the user agent/session, and ideally be single-use. If a callback arrives with a mismatched `state`, the RP must reject it before linking accounts or issuing a new session. Never infer "safe callback" solely because the OP has a trusted issuer or the code arrived at a valid redirect URI.

After exchanging the code, the client/RP must validate the ID token per OIDC (issuer, audience containing `client_id`, expiration, `nonce` when applicable), and use the access token **intended for the right resource server** with granted scopes. **ID tokens do not replace access tokens**, and `state` does not replace token validation.

## 9. Refresh Tokens Stored in Cookies: CSRF Risk at the Refresh Endpoint

Suppose a backend places a refresh token directly in a cookie:

```http
Set-Cookie: __Host-refresh=<opaque-refresh-token>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Frontend calls:

```http
POST /auth/refresh HTTP/1.1
Host: app.example.com
Cookie: __Host-refresh=<opaque-refresh-token>
X-CSRF-Token: <session-bound-csrf-token>
```

An AS or backend within the right trust boundary can exchange the refresh token for a new access token. If the browser automatically attaches the refresh cookie to requests, `/auth/refresh` must be evaluated for **CSRF**, just like logout, account update, permission grant, or identity-linking endpoints.

A CSRF request to a refresh endpoint might not let the attacker read the new access token, yet it can still trigger **side effects** such as refresh token rotation, extending a session, disrupting the token family, or desynchronizing sessions. Other endpoints could even cause unintended access if cookie-authenticated.

**Safety principles:**

1. Protect `/auth/refresh` with `POST` and appropriate CSRF defenses; never allow refresh via `GET`.
2. Keep refresh tokens **HttpOnly; Secure** with narrow cookie scope and appropriate lifetime; consider a BFF keeping refresh tokens completely server-side.
3. The AS must validate refresh token status, client binding, grant, absolute/idle expiry, and rotation/reuse detection policies.
4. Never allow refresh tokens directly at resource servers; newly issued access tokens must still be checked for `iss`, `aud`, `scope`, and `exp` on API calls.
5. Never treat `SameSite` as the only defense, especially with untrusted same-site subdomains or when `None` is needed.
6. On logout or revocation, delete cookies with matching host/path/attributes **and** revoke credentials server-side per policy.

With a BFF, the browser sends a **session cookie** to the BFF; the BFF keeps the refresh token in a server-side store and exchanges it with the AS itself. This reduces browser exposure of the refresh token, though **CSRF still applies to browser -> BFF requests** using the session cookie.

### 9.1. Cookie Expiry Differs from Token Expiry

For instance, a cookie with `Max-Age=7 days` does not prove the refresh token remains valid for seven days; the AS may revoke it earlier because:

- The refresh token was rotated or reused.
- The refresh token family hit absolute/idle expiry.
- The client was disabled, the user changed passwords, lost a device, or withdrew consent.
- Risk policies or access permissions changed.

Conversely, deleting a cookie in the browser only stops that browser from sending it; if an attacker already holds a copied refresh token, **revocation/sender binding/rotation** is still needed to limit reuse.

## 10. How Do Cookie-Based APIs Differ from Bearer-Header APIs?

Compare these two requests:

```http
GET /api/orders HTTP/1.1
Host: app.example.com
Cookie: __Host-session=<opaque-session-id>
```

```http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
```

With **session cookies**, the browser automatically sends cookies when conditions match; requests not intentionally initiated by the user can still carry credentials. **CSRF** is a primary threat for state-changing endpoints.

With **Bearer headers manually attached by JavaScript/application code**, an attacker's page normally cannot force the browser to attach a token value it does not know. Classic CSRF on auto-attached credentials is thus reduced, yet:

- XSS can steal or use any access token reachable by scripts.
- Misconfigured CORS can expose responses/APIs to untrusted origins.
- APIs must still verify signatures or introspection, issuer, audience, scope, expiration, and resource permissions.
- Stolen tokens can be replayed against matching audiences; use short TTLs, revocation, and sender-constrained tokens where appropriate.
- If an app also uses cookies for BFF/sessions or certain APIs, **cookie-authenticated endpoints still require CSRF protection**.

There is no rule that "cookies are always less secure than localStorage" or vice versa. Both options carry **different attack surfaces**; designs should follow the threat model and each component's credential-protection responsibilities.

## 11. Practical Scenario: Multi-Subdomain Admin Application

Example architecture:

```text
https://app.example.com          -> Admin application, host-only session cookie
https://docs.example.com         -> Documentation website, partner-supplied content
https://auth.example.com         -> AS/OP serving OAuth/OIDC
https://api.example.com          -> Resource server
```

All share HTTPS and the registrable domain `example.com`, so many requests between them are considered **same-site**, even though they are **cross-origin**.

Suppose `docs.example.com` is compromised. A script on docs submits a form POST to `app.example.com/admin/invite`. Even if app's session cookie is `SameSite=Strict`, it **can still be sent** because the request source is same-site. If the endpoint only checks "logged in" without CSRF token/Origin validation, the attacker may try inviting an attacker-controlled account.

Defensive architecture:

```mermaid
flowchart TD
    D["docs.example.com compromised"] --> F["Browser submits POST to app.example.com"]
    F --> COOKIE["Browser may attach host-only session cookie"]
    COOKIE --> AUTH["App authenticates session"]
    AUTH --> ORIGIN{"Origin equals app.example.com?"}
    ORIGIN -->|No| DENY["403: reject CSRF"]
    ORIGIN -->|Yes| TOKEN{"CSRF token matches session?"}
    TOKEN -->|No| DENY
    TOKEN -->|Yes| POLICY{"Admin/tenant/action permissions pass?"}
    POLICY -->|No| DENY
    POLICY -->|Yes| OK["Execute operation"]
```

**Scenario takeaway:** host-only cookies, `SameSite=Strict`, and HTTPS are good choices, yet **they do not mean same-site subdomains are as trusted as the app's own origin**. CSRF protection is required even in designs "internal to a single organization domain."

## 12. Common Mistakes and Fixes

| Mistake | Consequence | Proper Design |
| --- | --- | --- |
| Has `SameSite=Lax` so all CSRF tokens are dropped | Cross-site state-changing GET and same-site subdomain attacks remain possible | Keep methods safe; use CSRF tokens/Origin/Fetch Metadata |
| Treating `SameSite=Strict` as blocking all other sources | Sibling subdomains can count as same-site | Distinguish site/origin; protect endpoints with side effects |
| Omitting `SameSite` and trusting browser defaults | Behavior varies by browser; newly set cookies may get Lax+POST exception | Configure SameSite explicitly and apply defense in depth |
| `SameSite=None` without `Secure` | Modern browsers typically reject the cookie | Use `None; Secure` with HTTPS; test third-party cookie restrictions |
| Setting `Domain=.example.com` on all cookies | Cookies spread to many subdomains, increasing leaks and cookie injection | Host-only cookies, `__Host-` where appropriate |
| Allowing GET to delete accounts, log out, or rotate tokens | Cross-site links can trigger side effects | Switch to POST/DELETE and enforce CSRF protection |
| Cookie-based API disables CSRF because "JSON only" | Forms/simple requests or other parsers may still succeed | Apply CSRF middleware and strict content-type checking |
| Configuring CORS only, without CSRF tokens | Browsers can still send requests even if JS cannot read responses | CORS and CSRF address different threats |
| CORS allowing arbitrary origins with credentials | Untrusted sites can read responses when allowed by browser | Exact origin allowlist, minimal credentials configuration |
| Matching `Origin` via prefix/substring | `app.example.com.evil.net` can bypass checks | Parse and exact-match scheme+host+port |
| Accepting all `Sec-Fetch-Site: same-site` | Untrusted subdomains can bypass controls | Policy distinguishing same-origin and same-site |
| Naive double-submit without session binding | Cookie injection lets forged tokens pass | Synchronizer token or session-bound signed double-submit |
| Putting CSRF tokens in URLs | Tokens leak in logs/history/referrer | Headers/body over HTTPS, `no-store` responses |
| Using OAuth `state` without session binding | Login CSRF/callback mix-up | Random `state` with expiry, binding, single-use check |
| Dropping `state` because Strict cookie vanished on callback | Authorization responses can attach to wrong session | Proper cookie/correlation design without removing state |
| Assuming HttpOnly session cookies prevent XSS | Same-origin scripts can still call APIs | Dedicated XSS prevention, CSP/escaping, authorization |
| Assuming refresh token cookies are "CSRF-free" | Attackers can trigger refresh/rotation or cookie-dependent endpoints | CSRF protection at browser -> BFF/AS boundary |
| Assuming browser cookie deletion revokes tokens | Leaked token copies can still be used | Server-side revocation, rotation, TTL, and sender binding |

## 13. Testing SameSite and CSRF

Run tests with **real browsers** (multiple browsers and privacy modes if supported), backend tests, and tests through reverse proxies. Server-side mock requests do not fully simulate automatic browser cookie attachment.

| Case | Test Condition | Expected Result |
| --- | --- | --- |
| `Strict` cookie on external link click | Cross-site top-level GET | Cookie usually not sent |
| `Lax` cookie on external link click | Cross-site top-level GET | Cookie may be sent, so GET must be safe |
| `Lax` cookie on cross-site form POST | Explicitly set cookie, request from external site | Cookie usually not sent |
| Cookie omitting SameSite | Browser with Lax-by-default/new-cookie exception | Do not treat this behavior as a security guarantee |
| `None` cookie without `Secure` | Set-Cookie over HTTPS | Modern browsers reject or ignore the cookie |
| `None; Secure` cookie on cross-site POST | Browser permits third-party cookies | Request may carry cookie; backend blocks if CSRF missing |
| Same-site subdomain POST | `docs.example.com` -> `app.example.com` | Strict/Lax cookies may be sent; CSRF/Origin rejects |
| Lookalike forged `Origin` header | `https://app.example.com.evil.net` | Rejected by exact match |
| `Origin: null` header | Sensitive endpoint | Rejected or handled per strict designed policy |
| Missing `Origin` | Specific browsers/clients | Trusted `Referer` fallback or fail-closed per policy |
| CSRF token from wrong session | Token from session A sent with session B cookie | Rejected |
| Missing `X-CSRF-Token` | Valid session cookie, state-changing POST | Rejected |
| Valid CSRF token but user lacks permission | Same-origin request, valid CSRF | Rejected at authorization |
| GET with side effects | External site triggers GET link | Design must be fixed; do not treat Lax as sufficient |
| OAuth GET callback | Redirect from OP, RP `Lax` cookie | Correlation/state verified properly |
| OAuth `form_post` callback | Cross-site POST, RP `Lax` cookie | Missing correlation caught; handled per design without dropping `state` |
| Wrong callback `state` | Attacker attaches mismatched code/state | Rejected |
| CORS reflecting unfamiliar origin | Request with `Origin=attacker` | Does not return allow-credentials for that origin |
| Cookie refresh endpoint | `POST /auth/refresh` from another origin | Rejected without valid CSRF proof |
| CSRF with Authorization-header token | Attacker does not know bearer token | Bearer not auto-attached; API still checks token/authorization |
| Session cookie deleted while server credentials remain | Log out in browser then try copied token | Server enforces revocation per policy |
| XSS at app origin | Script has same-origin privileges | Do not rely on SameSite/HttpOnly as sole defense |

**Tests should simulate** real side-effect actions: email changes, logout, API key issuance, refresh rotation, role updates, and transaction approvals. Verify logs/traces contain no raw session IDs, CSRF secrets, access tokens, or refresh tokens.

## 14. Token Storage Design Checklist for Web Applications

1. **Classify credentials:** is the browser holding a session cookie, refresh token cookie, or access token? Is the recipient the RP/BFF, AS, or resource server?
2. **Choose SameSite with justification:** do `Strict`/`Lax`/`None` fit flows, especially OAuth redirects, iframes, and cross-site integrations? Are values set explicitly?
3. **Cookie hardening:** `Secure`, `HttpOnly` for credentials, host-only, `__Host-` where appropriate, clear lifetimes, and no unnecessary `Domain` expansion?
4. **Method safety:** are GETs side-effect-free, and do logout/refresh/data mutations avoid GET?
5. **CSRF tokens:** are all cookie-authenticated, state-changing endpoints protected by synchronizer tokens or session-bound signed double-submit?
6. **Origin checks:** does the backend exact-match origins, handle missing `Origin`/`Referer` per policy, and configure proxy headers safely?
7. **Fetch Metadata:** are rules for cross-site/same-site/same-origin aligned with trusted subdomains, without treating same-site as fully privileged?
8. **CORS:** specific origin allowlists, credentials only when needed, never confusing CORS with CSRF protection?
9. **OAuth/OIDC:** do callbacks enforce `state`, nonce/PKCE per flow, session correlation, and proper SameSite cookies? Never drop `state` to fix redirect errors?
10. **BFF/refresh:** are refresh tokens kept securely, refresh endpoints CSRF-protected, does the AS enforce rotation/revocation/expiry, and are browsers prevented from sending refresh tokens to APIs?
11. **Token validation:** does the RS verify issuer, signature/introspection, audience, scope, type, expiry, and resource permissions **independently of CSRF cookies**?
12. **XSS/threat model:** are XSS defenses, untrusted subdomain controls, clickjacking defenses where relevant, and token theft/replay mitigations in place?
13. **Logout/sessions:** when cookies/sessions end, is there an appropriate server-side token revocation policy without conflating browser cookie expiry with token expiry?
14. **Testing:** tested cross-site GET/POST, same-site sibling subdomains, OAuth GET/form_post callbacks, blocked third-party cookies, CORS misconfigurations, invalid CSRF tokens, and refresh concurrency?

## Summary

**`SameSite` controls when browsers attach cookies based on *site* relationships and request types; CSRF protection verifies whether a credential-bearing request was genuinely initiated from a trusted context.** Because *same-site* can still be *cross-origin*, neither `Strict` nor `Lax` fully protects against compromised subdomains on the same site. `Lax` also permits certain cross-site top-level GETs; `None; Secure` may be needed for specific integrations but demands stronger CSRF defenses.

Secure designs should combine **Secure/HttpOnly/host-only cookies**, **session-bound CSRF tokens**, **`Origin`/`Referer` and Fetch Metadata validation**, **semantically safe HTTP methods**, strict **CORS** policies, **XSS** prevention, and dedicated **OAuth/OIDC callback** protections. When access/refresh tokens live at a BFF or AS, continue enforcing **issuer, audience, scope, expiry, rotation, and revocation**. No single cookie attribute can replace the full token lifecycle and trust boundaries.

**References:** RFC 6265 (HTTP State Management Mechanism) and SameSite design updates in `6265bis` drafts; MDN Web Docs (Set-Cookie / SameSite); OWASP Cross-Site Request Forgery Prevention Cheat Sheet; OWASP Session Management Cheat Sheet; OWASP HTML5 Security Cheat Sheet; RFC 6749 (OAuth 2.0); RFC 7636 (PKCE); RFC 9700 (OAuth 2.0 Security Best Current Practice); RFC 6750 (Bearer Token Usage); RFC 7009 (Token Revocation); RFC 9449 (DPoP); OpenID Connect Core 1.0.
