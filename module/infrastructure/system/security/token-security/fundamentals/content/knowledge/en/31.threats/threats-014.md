# CSRF When Using Cookie Tokens

An invoicing application stores an access token or session ID in an `HttpOnly` cookie. A user has logged in to `https://invoice.example.test` and opens an attacker's page in another tab. That page submits a request to modify account details on the Invoice API. The browser may **automatically attach the Invoice API's cookie** to the request, even though the user never intentionally triggered the action in the main application.

That is the essence of **Cross-Site Request Forgery (CSRF)**: an attacker abuses **ambient authentication automatically transmitted by the browser** to trigger state-changing actions on the victim's behalf. The issue is not that the attacker knows the access token value; they may be **unable to read the `HttpOnly` cookie**, cannot decode the JWT, and do not know the password, yet still trick the victim's browser into sending an authenticated request.

Within the **Security Token Security Fundamentals** module, the **“CSRF When Using Cookie Tokens”** article in the **Threats** chapter clarifies the boundaries between **secure token storage**, **authentication**, **OAuth 2.0/OIDC authorization**, and **request protection**. Key topics include automatic cookie transmission (*ambient authority*), `SameSite`/`Secure`/`HttpOnly`, CSRF tokens, Origin/Fetch Metadata, CORS, Backend For Frontend (BFF), login/logout/refresh CSRF, Java/Spring Security, and a testing matrix.

**Key takeaway:** **Putting a JWT in an `HttpOnly` cookie helps prevent JavaScript from stealing the token, but it does not stop CSRF.** Whenever a server accepts a cookie as a credential, state-changing requests require a mechanism proving **the request originated from legitimate user interaction within the application context**, not merely that a valid cookie is present.

## 1. Threat Model: What Does the Attacker Have and Need?

Suppose the system uses:

~~~text
Main application (victim origin):
  https://invoice.example.test

API:
  POST https://invoice.example.test/api/account/email

Authentication cookie:
  __Host-session=<opaque-session-id>
  Secure; HttpOnly; SameSite=None; Path=/

Attacker-controlled site:
  https://evil.invalid
~~~

`SameSite=None; Secure` in this example allows cookies to be sent in cross-site contexts when permitted by the browser and cookie policy. We choose this setting **to illustrate CSRF conditions**, not as a general recommendation for all applications.

The attacker can cause the victim to load HTML:

~~~html
<!doctype html>
<html lang="en">
<body>
  <form id="change" method="POST"
        action="https://invoice.example.test/api/account/email">
    <input type="hidden" name="newEmail"
           value="attacker-controlled@example.invalid">
  </form>
  <script>
    document.getElementById("change").submit();
  </script>
</body>
</html>
~~~

The browser attempts an HTTP POST to the Invoice API. **If** cookie policy permits, the browser automatically attaches `Cookie: __Host-session=...` to the request toward the target domain:

~~~http
POST /api/account/email HTTP/1.1
Host: invoice.example.test
Origin: https://evil.invalid
Cookie: __Host-session=<browser-sent-session-id>
Content-Type: application/x-www-form-urlencoded

newEmail=attacker-controlled%40example.invalid
~~~

If the backend merely performs:

~~~text
session = lookup(Cookie["__Host-session"])
if session.isAuthenticated:
    updateEmail(session.user, request.newEmail)
~~~

the operation can succeed **without the attacker ever reading the response**. This is a CSRF vulnerability. Protection mechanisms must ensure such requests **are blocked before modifying any data**.

### Preconditions for CSRF

1. **The victim holds a valid authenticated state** in the browser for the target application.
2. **Credentials are transmitted automatically** depending on the request type/context—typically cookies, or other browser-managed HTTP authentication.
3. The attacker controls a page, link, or mechanism that causes the browser to issue a request to the target application.
4. The target endpoint has **state-changing effects** or security consequences.
5. The server **fails to adequately verify request provenance/intent**, or has flaws across its defense layers.

If the cookie is `SameSite=Strict` or `Lax`, certain requests from `evil.invalid` may **omit the cookie**, causing this specific example to fail at the credential-attachment step. However, applications must still evaluate **same-site sibling subdomains**, actual browser cookie behavior, navigation flows, and other endpoints; `SameSite` does not completely replace dedicated CSRF protection.

### CSRF Does Not Require Stealing the Token

| Risk | What the attacker needs | Core nature |
|---|---|---|
| **CSRF on cookie-authenticated API** | Trick the browser into sending a request with ambient credentials | **Abuses** the victim's session |
| **XSS stealing token from `localStorage`** | Execute JavaScript inside the app's origin | Can **read** the token if kept in JS storage |
| **XSS on an `HttpOnly`-cookie app** | Execute JavaScript inside the app's origin | Can **issue same-origin requests** without reading the cookie; `HttpOnly` does not neutralize XSS |
| **Bearer token replay** | Possess the raw bearer token string | Sends the token directly to the RS without the victim's browser |
| **Session fixation** | Influence session values before/after login | Forces session binding to the wrong identity or skips rotation |

CSRF, XSS, and token replay **are related yet distinct threat models**. Never replace CSRF tokens with CSP, and never replace XSS defenses with `SameSite`.

## 2. Why Are JWT Cookies Still Vulnerable to CSRF?

A backend might issue a cookie:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-access=<signed-jwt>; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

The JWT may carry a valid signature and valid `iss`, `aud`, `scope`, and `exp`. Those checks prove **who issued the token and what permissions it grants**; they **do not prove who intentionally initiated the current HTTP request**.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser with Cookie
    participant E as Attacker Page
    participant RS as Invoice API
    U->>B: Logged into Invoice Web earlier
    RS-->>B: Set-Cookie session/JWT
    U->>E: Unwittingly opens evil.invalid
    E-->>B: HTML form / cross-origin request
    B->>RS: Request + cookie (if browser cookie policy allows)
    RS->>RS: JWT signature/exp/scope all valid
    Note over RS: Without a CSRF check, request may modify data
    RS-->>B: Response (attacker need not read it)
~~~

**JWTs are not inherently “CSRF-proof”.** A JWT with a `jti` does not prove a request is first-party or user-intended. Once stored in a cookie, the browser transmits it according to cookie rules; verifying the JWT signature does not establish **request provenance**.

### Distinguishing “Token in a Cookie” vs. “Token in an Authorization Header”

| Presentation method | Browser sends credential automatically? | Typical CSRF exposure | Additional risks |
|---|---|---|---|
| **Session ID in `HttpOnly` cookie** | Yes, per cookie policy | **Possible**, needs CSRF defense | Session theft/fixation; XSS can still issue requests |
| **JWT access token in `HttpOnly` cookie** | Yes | **Possible**, signature does not stop it | Token theft/replay, expiry and revocation |
| **Refresh token in `HttpOnly` cookie** | Yes on matching endpoints | **Possible** on `/refresh`/grant management | Refresh abuse / rotation races |
| **BFF cookie; BFF keeps access token server-side** | Browser auto-sends BFF cookie | **Possible** on BFF endpoints | BFF must block CSRF before calling RS |
| **Access token actively attached by JS via `Authorization: Bearer ...`** | Not auto-attached by browser like cookies in this model | Cross-site forms cannot attach the header, reducing classic CSRF | JS-readable tokens carry XSS/token theft risk |
| **DPoP-bound access token in JS client** | Client actively builds proof and header | Does not behave like cookie ambient auth; review architecture | Key theft/XSS/signing oracle and proof replay |

No choice is “silver-bullet secure”. **BFF + `HttpOnly` cookie + CSRF defense + XSS protection** is often a balanced pattern for web apps with a backend; Bearer tokens in JavaScript involve different tradeoffs around XSS and storage.

## 3. Roles of `HttpOnly`, `Secure`, `SameSite`, `Domain`, and `Path`

Cookie attributes provide **important defense layers**, each targeting a distinct goal:

| Attribute | Primary Purpose | Automatically prevents CSRF? |
|---|---|---|
| **`HttpOnly`** | Blocks JavaScript from reading/writing via `document.cookie` | **No**: the browser still sends the cookie on HTTP requests |
| **`Secure`** | Transmits cookie only over HTTPS (per browser rules) | **No**: CSRF works seamlessly over HTTPS |
| **`SameSite=Strict`** | Restricts cookie transmission in cross-site contexts, including top-level navigations | Reduces CSRF vectors, yet **same-site cross-origin** and flows still require review |
| **`SameSite=Lax`** | Sends in same-site contexts and certain top-level cross-site navigations with safe methods | Mitigates common cross-site POST CSRF, **does not protect all contexts** |
| **`SameSite=None; Secure`** | Permits cookies in cross-site contexts if browser allows | Expands CSRF surface if defenses are absent |
| **`Domain`** | Specifies eligible hostnames; can widen to subdomains | Overly broad scope increases cookie injection/sharing risk |
| **`Path`** | Specifies request paths receiving the cookie | **Not** an access-control boundary |
| **Cookie prefix `__Host-`** | Enforces `Secure`, `Path=/`, and **no `Domain`** in supporting browsers | Mitigates cookie injection from sibling subdomains; **does not stop CSRF** |
| **Cookie prefix `__Secure-`** | Enforces `Secure` in supporting browsers | Does not block forged requests |

### Host-Only Cookies and Sibling Subdomains

A cookie:

~~~http
Set-Cookie: __Host-session=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

is host-only because it omits `Domain`. This prevents another subdomain from setting a cookie with `Domain=example.test` and colliding with the target host's cookie name under `__Host-`. **However, when the browser sends a request to `invoice.example.test` itself, the host-only cookie is still sent to that host**, even if the request **was initiated from a same-site sibling page**.

Example:

~~~text
Attacker page origin:
  https://promo.example.test

API origin:
  https://invoice.example.test

Same origin?  NO (different host)
Same site?    Potentially YES (same scheme + registrable domain)

If promo.example.test suffers takeover:
  SameSite=Strict/Lax may still attach Invoice cookies
  on requests to invoice.example.test because the request is same-site.
~~~

**Same-site is not same-origin.** Under **schemeful same-site**, the scheme matters too: `https://foo.example.test` and `http://bar.example.test` are not necessarily treated as same-site. Site classification also depends on the **Public Suffix List**, so never infer it merely from hostnames sharing a suffix.

### `SameSite=Lax` and Edge Cases

With an **explicit `SameSite=Lax`** setting, cookies are generally **omitted** from typical **cross-site POST forms**, but may still be sent on **cross-site top-level navigations using safe HTTP methods**, notably GET. Consequently:

- **GET must never mutate state**; if `GET /transfer?amount=...` moves money, `Lax` offers no protection.
- Some browsers enforce **Lax-by-default** with temporary compatibility exceptions for newly created cookies missing `SameSite` (e.g., top-level POSTs within a brief window). **Set explicit `SameSite` policies** rather than relying on browser defaults.
- Third-party embeds, iframes, and federated login/logout flows may need cookie exceptions; review each flow and enforce CSRF tokens/Origin verification.
- **Same-site siblings** can still trigger cookie-bearing requests despite originating from a **different origin**.

**Therefore, `SameSite` is defense-in-depth, not a replacement for CSRF checks on state-changing endpoints.**

## 4. Do CORS and Same-Origin Policy Block CSRF Requests?

This is the single most common misconception: **CORS primarily controls whether cross-origin JavaScript can read responses and gates certain preflighted requests; it is not a blanket shield stopping browsers from sending requests.**

### HTML Forms Can Send “Simple” Requests

An external page can construct an HTML form POST using browser-permitted content types:

- `application/x-www-form-urlencoded`;
- `multipart/form-data`;
- `text/plain`.

Such HTML form requests **do not require CORS `Access-Control-Allow-Origin` permission** for the browser to transmit them. The Same-Origin Policy may stop the attacker from reading the response, yet **the side effect has already executed** if the server honors the cookie.

### JavaScript `fetch` and Preflight

~~~javascript
// Illustrative cross-origin request only.
fetch("https://invoice.example.test/api/account/email", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": "attacker-cannot-know-valid-token"
  },
  body: JSON.stringify({
    newEmail: "attacker@example.invalid"
  })
});
~~~

A cross-origin request with `Content-Type: application/json` or a custom header normally triggers a **CORS preflight**; if the Invoice API **disallows** the attacker's origin, the browser blocks the main request. However, two conditions apply:

1. The API **strictly enforces** only the protected media type/headers and does **not** fall back to parsing form/`text/plain` bodies or method overrides into sensitive actions.
2. CORS uses an **explicit origin allowlist**, never reflecting arbitrary `Origin` headers or trusting `*.example.test` when untrusted subdomains exist.

**Do not treat “adding a custom header” as equivalent to a secret CSRF token:** custom headers can still be sent from a CORS-allowlisted origin, via XSS, or from non-browser clients. Header-based strategies rely on **trusted origin policies**, whereas synchronizer tokens / signed double-submit cookies provide explicit session binding.

### Why CORS Wildcards Fail With Credentials

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

This combination is **invalid for credentialed CORS responses** under browser CORS rules. Even worse, misconfiguration **does not mean form requests are blocked**. Far more dangerous is a server that **reflects any `Origin`** alongside `Access-Control-Allow-Credentials: true`, enabling attacker JavaScript to read sensitive responses when cookies attach per policy.

### The Right Rule

**CORS and CSRF solve different problems.** Configure tight CORS allowlists only where cross-origin APIs genuinely require them, **while independently** enforcing CSRF defenses and proper cookie policies on cookie-authenticated endpoints.

## 5. Which Endpoints Need CSRF Protection?

Any application using cookies as credentials must audit every endpoint with **side effects**, not just those named “transfer”.

| Endpoint / Action | Mutates state? | Impact without CSRF defense |
|---|---|---|
| `POST /api/payments` | Yes | Unauthorized payment execution |
| `PUT /api/profile` | Yes | Profile/email/settings modification |
| `DELETE /api/keys/{id}` | Yes | Deletion of keys / API keys |
| `POST /api/security/mfa/disable` | Yes | Downgrading account security controls |
| `POST /api/token/refresh` using refresh cookie | Yes | Unintended refresh/rotation, session churn, or token leaks if response/CORS misconfigured |
| `POST /logout` | Yes | Logout CSRF or UX disruption |
| `POST /login` using cookies | Yes | Login CSRF forcing the victim into an attacker's account |
| OAuth/OIDC callback | Changes auth state | Login CSRF, authorization-response mix-up if `state`/issuer binding missing |
| `GET /export?sendTo=...` triggering delivery | **Yes (flawed HTTP design)** | CSRF via top-level navigation, images, or links |
| `GET /api/invoices` (read-only) | By design, no | Still requires anti-leakage, CORS, and authorization; GET must never have business side effects |

### HTTP Safe Methods Must Never Cause Side Effects

`GET`, `HEAD`, `OPTIONS`, and `TRACE` are defined as safe methods in HTTP semantics, though technical side effects like logging exist. Never use `GET /approve`, `GET /logout`, or `GET /delete` to perform **business state changes** that browsers can trigger via navigation or `<img>` tags.

**Do not rely solely on the HTTP method name if your gateway supports overrides:** headers like `X-HTTP-Method-Override` or parameters like `_method` can transform an HTML form POST into a downstream DELETE/PUT. Apply CSRF enforcement on the **effective post-routing/override method**, or disable unused overrides.

### How Much Does “JSON-Only API” Help?

Accepting strictly `application/json` with a preflight-triggering custom header **reduces form-based CSRF vectors**, provided that:

- You explicitly reject `application/x-www-form-urlencoded`, `multipart/form-data`, and `text/plain`.
- No parser silently “sniffs JSON” out of `text/plain` bodies.
- Credentialed CORS is not overly permissive.
- No alternate endpoint triggers side effects over GET or forms.

Treat this as **one defense layer**, not a substitute for validating CSRF tokens/Origin per risk policy. BFFs serving HTML forms always require full CSRF protection.

## 6. Multi-Layered Defense Model

A cookie-authenticated web app should combine independent layers:

~~~mermaid
flowchart TD
    A["Browser sends cookie-authenticated request"] --> B{"Can method mutate state?"}
    B -- "No" --> R["Still verify session/JWT, iss/aud/scope, and read permissions"]
    B -- "Yes" --> C{"Is request context allowed?<br/>Origin / Fetch Metadata policy"}
    C -- "No" --> X["403 Forbidden: block before side effect"]
    C -- "Yes" --> D{"Valid session-bound CSRF token?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Valid cookie/credential?"}
    E -- "No" --> U["401 / login required"]
    E -- "Yes" --> F{"Scope/role/tenant/object authorization?"}
    F -- "No" --> X
    F -- "Yes" --> G["Execute business logic, audit/idempotency"]
~~~

This diagram expresses **protection logic**, not a mandated filter order across every framework. Ensure **no side effects occur until all checks pass**. **A valid CSRF token never excuses skipping scope, audience, or data-access checks.**

### Role of Each Layer

1. **Cookie attributes:** Shrink ambient cross-site transmission and restrict readability/cookie injection.
2. **Request provenance + CSRF token:** Distinguish requests originating within an authentic session context from attacker-driven cross-origin requests.
3. **Authentication + authorization + transaction checks:** Validate session/token, OAuth scope/audience, object permissions, anti-fraud, and idempotency.

**Defense in depth matters** due to browser quirks, legacy endpoints, subdomain takeovers, redirect chains, and misconfiguration risks.

## 7. Synchronizer Token Pattern: Session-Bound CSRF Tokens

This is the standard pattern when the application maintains **server-side session state**, such as a BFF using `HttpSession` or a distributed session store.

### Basic Flow

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant RP as Invoice Web / BFF
    participant DB as Session Store
    U->>B: Open change-email page
    B->>RP: GET /settings with session cookie
    RP->>DB: Lookup session, fetch/generate random CSRF value
    DB-->>RP: Session + CSRF secret
    RP-->>B: HTML with hidden CSRF field (or same-origin JSON bootstrap)
    U->>B: Click Save
    B->>RP: POST /settings + session cookie + CSRF field
    RP->>DB: Verify CSRF field bound to current session
    DB-->>RP: Token match / mismatch
    alt Valid and authorized
        RP-->>B: Action executed
    else Missing/wrong token or unauthorized
        RP-->>B: 403/401, no side effect
    end
~~~

The CSRF token is generated via a **CSPRNG**, unpredictable, and tied to the active session. The server embeds it in an HTML `<input type="hidden">` or serves it via an **appropriately protected same-origin read endpoint**, and the browser returns it inside the **form body** or a **custom request header**.

Form example:

~~~html
<form method="POST" action="/api/account/email">
  <input type="hidden" name="_csrf"
         value="unpredictable-session-bound-csrf-token">
  <label for="email">Email</label>
  <input id="email" name="newEmail" type="email" required>
  <button type="submit">Update email</button>
</form>
~~~

An attacker on `evil.invalid` can build a form and make the browser attach cookies, yet **cannot read the hidden CSRF value from Invoice Web** under the Same-Origin Policy absent XSS/CORS leaks. Comparing the submitted CSRF token against the session-bound value rejects the forged request.

### Is Storing the Token Only in a Cookie Enough?

**No**, if the server merely checks for the cookie's presence as proof. Cookies are sent automatically just like session cookies. In the synchronizer pattern, **the token that the client actively copies into a field or header** provides the proof; the server verifies it against the session.

~~~text
BAD:
  if Cookie["session"] valid and Cookie["csrf"] exists:
      allow POST

BETTER:
  verify Cookie["session"]
  verify request.header_or_form["_csrf"]
       against server-side csrf value bound to that session
~~~

### Generation, Storage, and Rotation

- Generate **at least one high-entropy random token per session**; per-request tokens are optional where UX/state handling supports them.
- **Never use predictable values:** timestamps, user IDs, emails, JWT `sub`, or an application-wide static string.
- Bind the token to the **authenticated session**, regenerating it on login, session rotation, or account switches per policy.
- Invalidate the CSRF token whenever the session logs out or expires.
- If using per-request tokens, account for **multiple tabs, browser Back buttons, and retries** to avoid breaking UX; do not assume per-request tokens are universally superior.
- Optional **token expiry** can mirror session bounds, though expiry alone does not replace session binding.

### Never Put CSRF Tokens in URLs

~~~text
UNSAFE:
  POST /transfer?csrf=secret-value

BETTER:
  POST /transfer
  X-CSRF-Token: unpredictable-value

OR:
  POST body form:
    _csrf=unpredictable-value
~~~

Query strings leak into browser history, reverse-proxy logs, analytics, and `Referer` headers. Nor should tokens appear in redirect targets or crash reports. **A CSRF token is an anti-forgery artifact**, not an access token bound for a Resource Server.

## 8. Double Submit Cookie: Why Naive Implementations Fail

When a server avoids storing CSRF tokens in session state, a common pattern is **Double Submit Cookie**:

1. The server sets a cookie carrying a CSRF value.
2. Same-origin JavaScript reads the CSRF cookie (which may be **non-`HttpOnly`**) and sends the identical value in an `X-CSRF-Token` header.
3. The server compares the cookie to the header.

### Naive Double Submit

~~~http
POST /api/account/email HTTP/1.1
Host: invoice.example.test
Cookie: __Host-session=<session>; csrf=random-looking-value
X-CSRF-Token: random-looking-value
Content-Type: application/json

{"newEmail":"an@example.test"}
~~~

If the server **only checks that the CSRF cookie equals the header**, an attacker with **cookie injection** capability via a subdomain, response splitting, another app sharing cookie scope, or a path bug can plant a chosen value and have the request transmit matching values. This is why **OWASP prefers signed double-submit cookies bound to the session** when using this pattern.

### Session-Bound Signed Double Submit

An illustrative token structure:

~~~text
CSRF token:
  base64url(nonce) "." base64url(HMAC(serverSecret,
                                     sessionBinding || 0x00 || nonce))

Cookie:
  __Host-csrf=<csrf-token>; Path=/; Secure; SameSite=Lax

Request:
  X-CSRF-Token: <same-csrf-token>

Server:
  1. Identify the session server-side from the authentication cookie.
  2. Compare the header token against the cookie safely.
  3. Recompute HMAC(sessionBinding + nonce) using the server-side secret.
  4. Compare MAC in constant time; check cookie scope/Origin per policy.
  5. Only then proceed to authentication/authorization checks.
~~~

**Session binding** must be a **distinct, unpredictable, session-stable server-side value**—never a raw password or access token exposed inside the CSRF value. Use an internal session-specific secret/ID known to the server for HMAC calculation, **without sending the binding secret itself to the browser**.

An attacker can force matching cookie/header strings, yet **cannot forge a valid HMAC for the victim's session** without the server secret and session binding. If the attacker already achieved **same-origin XSS** or leaked the server secret/session state, this layer can be bypassed; mitigate those threat models separately.

### Cookie Rules for This Pattern

- Keep **authentication cookies** (`__Host-session` or `__Host-access`) `HttpOnly; Secure`.
- The **CSRF cookie** read by JS may omit `HttpOnly`; that **never excuses** neglecting XSS defenses. This cookie is **not a Bearer credential**.
- Prefer `__Host-`, `Path=/`, **no `Domain`**, and `Secure` to curb subdomain cookie injection. If an SPA sits on a separate origin, design explicit CSRF delivery and tight CORS rather than widening `Domain`.
- Tie the CSRF token to the session lifecycle; invalidate old tokens on re-login or session rotation.
- Never use weak/hardcoded HMAC secrets, and support key versioning/rotation for the CSRF signing secret if needed.

**Note:** Some frameworks mask CSRF tokens differently (e.g., XOR masking against BREACH). Never bolt custom HMAC logic onto a framework without reviewing its token handler and threat model; prefer maintained security libraries.

## 9. Origin, Referer, and Fetch Metadata: Request Provenance Checks

CSRF tokens are the primary line of defense. **Origin/Referer verification** and **Fetch Metadata headers** add complementary protection, especially at gateways/BFFs.

### Exact Allowlist Matching on `Origin`

Example valid request:

~~~http
POST /api/account/email HTTP/1.1
Host: invoice.example.test
Origin: https://invoice.example.test
Cookie: __Host-session=<redacted>
X-CSRF-Token: <redacted>
~~~

Browsers generally send `Origin` on unsafe requests. Compare **scheme + host + port** against an allowlist of trusted origins; never use substring checks:

~~~text
Trusted:
  https://invoice.example.test

UNTRUSTED:
  https://invoice.example.test.evil.invalid
  http://invoice.example.test
  https://promo.example.test
  https://evil.invalid?next=invoice.example.test
~~~

### Never Derive Trusted Origins From Arbitrary `Host` Headers

Behind reverse proxies, `Host`/`X-Forwarded-Host` can be influenced by clients unless sanitized. Load trusted origins from **deployment configuration** or accept proxy headers only when **set/overwritten by trusted ingress over secured backend networks**. A naive check:

~~~text
if Origin == "https://" + request.Host:
    accept
~~~

breaks if `Host` is attacker-controlled or altered by unverified proxy rewrites.

### Handling Missing `Origin`

`Origin` may be absent in certain contexts or clients. `Referer` can serve as a supplemental check per policy, though privacy settings or referrer policies may strip it. Never auto-allow **every request lacking both headers** on cookie-authenticated CSRF-sensitive endpoints.

Sample policy:

~~~text
For state-changing browser endpoints using cookie auth:
  require valid session-bound CSRF token
  if Origin present: must match trusted origin allowlist
  if Origin absent:
      consider verified Referer as supplemental signal
      otherwise reject or require a stricter, well-defined fallback
~~~

Do not rely on `Origin` to authenticate non-browser backend clients: tools like cURL can spoof headers freely. Origin/Referer is a **browser-context defense**, not a substitute for client authentication, token signatures, or network authorization.

### Fetch Metadata

Modern browsers transmit headers such as:

~~~http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
Sec-Fetch-User: ?1
~~~

`Sec-Fetch-Site` carries values such as `same-origin`, `same-site`, `cross-site`, or `none`. A sound policy rejects **cross-site requests to state-changing cookie-authenticated endpoints**, apart from explicitly designed flows (e.g., an OIDC callback protected by `state`).

**Do not equate `same-site` with `same-origin`:** if any sibling subdomain is untrusted, `Sec-Fetch-Site: same-site` is **insufficient** to authorize actions. Enforce exact Origin matching, CSRF tokens, and subdomain takeover governance.

### Does Fetch Metadata Replace CSRF Tokens?

It is a **defense-in-depth layer**. Older browsers/clients omit these headers; certain endpoints validly receive cross-site navigations/callbacks requiring explicit exemptions. Never write “if `Sec-Fetch-Site` is absent ⇒ allow” as a standalone control.

### Redirect Chains and Explicit Exceptions

OAuth/OIDC login/logout callbacks, payment-provider redirects, and select integrations must be assessed **individually**, as cross-site navigation may be inherent to the protocol. Never grant blanket exemptions for `/api/**` or all POST routes; pair protocol endpoints with **`state`/nonce, webhook signatures, origin/CSRF tokens, or protocol-specific verification**.

## 10. CSRF in BFF and SPA Architectures: Secure Token Storage Still Needs CSRF Defense

A **Backend For Frontend (BFF)** typically keeps access/refresh tokens **server-side**, issuing only an **`HttpOnly` session cookie** to the browser:

~~~mermaid
sequenceDiagram
    autonumber
    participant B as Browser SPA
    participant BFF as BFF
    participant AS as OAuth Authorization Server
    participant RS as Resource Server
    B->>BFF: API request to BFF + session cookie + CSRF header
    BFF->>BFF: CSRF validation + session authorization
    BFF->>AS: Refresh access token if needed (server-side)
    AS-->>BFF: Access token
    BFF->>RS: Authorization: Bearer access token
    RS->>RS: Validate iss/aud/scope/token status/object permission
    RS-->>BFF: Business response
    BFF-->>B: Same-origin response
~~~

A BFF reduces the risk of **browser JavaScript reading refresh/access tokens directly**, yet the browser still transmits the BFF cookie automatically. If an attacker tricks the browser into calling `POST /bff/payments` and the BFF skips CSRF checks, the BFF will **forward its own server-side access token to the RS** and execute the forged action.

**CSRF must be stopped wherever cookies are accepted** (at the BFF) **before the BFF invokes any downstream RS**. The RS still checks Bearer tokens and resource permissions, but it cannot tell whether the BFF's request originated from intentional user interaction.

### SPA Bootstrapping a CSRF Token

An SPA can fetch a CSRF token via a same-origin endpoint:

~~~http
GET /bff/csrf HTTP/1.1
Host: invoice.example.test
Cookie: __Host-session=<redacted>
~~~

~~~json
{
  "csrfToken": "<random-or-signed-session-bound-value>"
}
~~~

And include it in unsafe requests:

~~~javascript
async function updateEmail(newEmail, csrfToken) {
  const response = await fetch("/bff/account/email", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrfToken
    },
    body: JSON.stringify({ newEmail })
  });
  if (!response.ok) {
    throw new Error("Request was rejected");
  }
  return response.json();
}
~~~

This is **illustrative client-side code**, not a complete CSRF implementation. The server must **generate and validate** session-bound tokens, enforce Origin/Cookie/CORS rules, check authorization, and reject invalid requests with zero side effects. Never allow credentialed CORS access to `GET /bff/csrf` from untrusted origins, and mark token responses `Cache-Control: no-store`.

### When Access Tokens Live Only in Browser Memory

If JS **explicitly** sets `Authorization: Bearer A1` on `fetch` calls and the server **refuses cookie authentication**, an attacker's page on another origin lacks `A1` and cannot attach the header. Cookie-style CSRF does not arise identically, yet:

- XSS within the app origin can still read/use `A1` or send authorized requests.
- Reload persistence and refresh-token architecture still need design.
- Any **remaining cookie-authenticated endpoint** (e.g., `/refresh` or `/logout`) remains a CSRF surface.
- If the backend accidentally accepts **both Bearer headers and auth cookies**, align the security model so cookies cannot bypass CSRF protections.

**Do not move tokens to `localStorage` as a naive “anti-CSRF fix”.** Shifting credentials to JS-readable storage trades ambient cookie CSRF for XSS token exfiltration, requiring holistic threat modeling.

## 11. Login CSRF, OAuth/OIDC Callbacks, and `state`

**Login CSRF** can force a victim into **an attacker-controlled account**, causing the victim to enter sensitive data into someone else's account or act under the wrong session.

### Login CSRF Scenario

~~~text
1. Attacker establishes a login session for the attacker's account.
2. Attacker tricks the victim's browser into executing a login callback
   or login POST carrying attacker-arranged credentials/session.
3. Application fails to validate state/CSRF/session binding properly.
4. Victim's browser gets bound to the attacker's account.
5. Victim assumes it is their own account and submits sensitive data.
~~~

With **OAuth 2.0 Authorization Code + OIDC**, defenses include:

- Unpredictable `state` bound to the **login transaction and browser session**, verified on callback and consumed once.
- **PKCE** binding the authorization code to `code_verifier` to prevent stolen code exchange; **PKCE does not fully replace `state` for all CSRF/flow-binding scenarios**.
- **Issuer binding** per OAuth/OIDC profile—especially with multiple issuers—to block AS mix-up and token substitution.
- Registered, exact-matched **redirect URIs** without wildcards or open redirects.
- OIDC `nonce` (when required by flow) binding the ID token to the request and preventing ID-token replay; **`nonce` does not replace CSRF checks on business APIs**.
- Validating ID token signature, `iss`, `aud`, `exp`, and subject per OIDC, followed by securely creating/rotating the local RP session.

### Cookie `SameSite` During OAuth Callbacks

Front-channel OIDC redirects from OP to RP are typically **cross-site top-level navigations**. With **GET callbacks** and `SameSite=Lax`, transaction cookies may be sent under browser rules; with `SameSite=Strict`, correlation cookies may be withheld. Response modes like **form POST callbacks** require explicit cookie/session correlation alongside `state`/nonce validation.

**Never “fix” broken callbacks by setting all auth cookies to `SameSite=None` while skipping CSRF checks.** Use a **dedicated login-transaction cookie**, state binding, and policies matched to the response mode/OP rather than loosening the entire session cookie policy.

### Callback Exemptions Do Not Mean Disabling All Checks

A genuinely **cross-site** OIDC callback may need an exception from **generic CSRF token middleware**, provided it enforces **protocol-specific verification**: `state`, PKCE, issuer binding, single-use codes, valid redirect URIs, and signed ID tokens where applicable. A blanket rule like:

~~~text
csrf.ignore("/**")
~~~

is overly broad and dangerous. Exempt strictly the analyzed callback path/method and ensure attackers cannot inject arbitrary sessions or tokens there.

## 12. Refresh Token Cookies, Logout, and Token Revocation CSRF

**Yes**, depending on architecture. Endpoints relying on auth cookies or refresh token cookies are exposed whenever browsers **automatically attach credentials** on permitted cross-site requests.

### Refresh Cookie CSRF

~~~http
POST /oauth/token/refresh HTTP/1.1
Host: invoice.example.test
Cookie: __Host-refresh=<redacted-refresh-token>
Origin: https://evil.invalid
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token
~~~

If `/refresh` permits cross-site POSTs without verifying request origin, an attacker can trigger refresh/rotation **without ever reading the refresh token**. Impacts include **session churn**, unintended token issuance, triggering reuse-detection lockouts when the legitimate client uses the superseded refresh token, or severe exposure if flawed CORS/session handling leaks the response.

**Protect `/refresh` with CSRF checks and tight response handling** whenever browsers send refresh cookies automatically; `HttpOnly` alone is insufficient. If an SPA calls the AS token endpoint directly, adhere strictly to OAuth public-client profiles and AS CORS/security policies without pushing confidential secrets into frontend code.

### Logout CSRF

If `GET /logout` destroys the session, an attacker can log users out via links or image tags. While often a **session-disruption** annoyance, it can chain into workflow bugs or login-confusion attacks.

Recommendation: enforce **CSRF-protected POST logout**, invalidate server-side sessions, clear cookies with matching name/domain/path attributes; treat OIDC RP-Initiated, Front-Channel, and Back-Channel Logout as **distinct protocol flows** with dedicated verification rather than exposing an unauthenticated GET logout.

### Revocation and Resource Server Rejection Are Two Separate Steps

After logout, a BFF can invoke **RFC 7009 token revocation** for the refresh token/grant. That is **server-to-server** using client authentication and does not immediately make offline-validated RS JWTs fail before expiry. Enforce revocation propagation via introspection or denylists if your threat model requires immediate cutoff.

**CSRF tokens do not stop attackers from replaying stolen bearer tokens directly**, and token revocation does not prove a prior browser request was user-initiated. Both layers complement one another.

## 13. Spring Security 6: Default CSRF Protection for Session Apps

For **Spring Boot 3.x / Spring Security 6.x** apps using **Servlet sessions, OAuth2 Login/OIDC, and session cookies**, CSRF protection is built in. Never disable it merely because the app exposes REST endpoints.

### 13.1. BFF or Server-Rendered Application

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

import static org.springframework.security.config.Customizer.withDefaults;

@Configuration
class CookieAuthenticatedSecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        http
            // Keep CSRF protection enabled for Servlet session web apps.
            .csrf(withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/public/**", "/error").permitAll()
                .anyRequest().authenticated())
            .oauth2Login(withDefaults())
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .deleteCookies("JSESSIONID"));

        return http.build();
    }
}
~~~

Here **Spring Security guards unsafe methods** via its default matcher (typically `POST`/`PUT`/`PATCH`/`DELETE`). `GET`/`HEAD`/`OPTIONS`/`TRACE` are treated as safe, so **never execute state-changing business actions over GET**.

**This snippet is not a complete production config**: configure OAuth2 client registrations, trusted issuers/JWKS, proxy/HTTPS/cookie attributes, authorization rules, session storage, risk policies, and testing. Calling `.oauth2Login()` does not automatically handle access-token revocation or downstream RS audience validation.

### 13.2. HTML Forms With Framework-Provided CSRF Tokens

Using Thymeleaf/Spring MVC, a form submits the framework-managed CSRF parameter:

~~~html
<form th:action="@{/api/account/email}" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <label for="newEmail">New Email</label>
  <input id="newEmail" name="newEmail" type="email" required>
  <button type="submit">Save</button>
</form>
~~~

This Thymeleaf syntax reads the Spring Security request attribute `${_csrf.parameterName}` and `${_csrf.token}`. Never hand-roll predictable tokens from `userId` or `sessionId` outside a vetted repository/handler.

**Negative test:** Delete the hidden field, alter the token, or reuse a token from another session → the framework must **reject before any controller mutates data**.

### 13.3. SPAs Using CSRF Cookies: Spring Security 6 Notes

When an SPA reads a CSRF cookie from JavaScript to send in a header, the framework provides:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

// Illustrating a single component:
var repository = CookieCsrfTokenRepository.withHttpOnlyFalse();
~~~

Setting `HttpOnly=false` on the CSRF cookie for JS access **never justifies making auth cookies JS-readable**. Auth/session/refresh cookies still require dedicated storage protection, typically `HttpOnly`.

**Crucial detail:** In Spring Security 6, CSRF tokens use **deferred loading** and **XOR masking against BREACH** by default. An SPA reading a **raw cookie token** to send in a header requires configuring an **SPA-compatible CSRF request handler** per your Spring Security version's reference documentation. **Configuring `CookieCsrfTokenRepository.withHttpOnlyFalse()` alone without adjusting handler/deferred loading commonly triggers `403` errors.** Follow current official guidance and test token bootstrapping, login, logout, rotation, reloads, and multiple tabs.

### 13.4. When Is Disabling CSRF on an API Acceptable?

**Only when the API genuinely does not accept ambient browser credentials or enforces an audited alternative protocol.** Examples:

- A backend API accepting strictly **client-attached `Authorization: Bearer ...` headers** and rejecting cookie/session auth operates under a different CSRF model than a browser BFF.
- A **webhook** from a provider authenticated via HMAC signature/mTLS without browser cookies may warrant a CSRF exception **scoped strictly to that endpoint**, paired with signature, timestamp, and replay verification.
- An **OIDC callback** using `state`/PKCE/issuer binding may require an exception **only for its exact path/method** if generic middleware conflicts with cross-site response modes.

Never write:

~~~java
// WRONG if the app still relies on session or refresh cookies.
http.csrf(csrf -> csrf.disable());
~~~

just because “it is a REST API” or “the JWT is signed”. **The deciding question is whether the browser automatically attaches credentials to the endpoint.**

## 14. Java 17: Illustrating a Session-Bound Signed Double-Submit Cookie

The following demonstrates generating and verifying an **HMAC-protected CSRF token bound to a session-side secret**, matching Section 8. This is a **self-contained pedagogical pattern**, **not a replacement for Spring Security's CSRF repository/handler in production**.

Assumptions:

- The server holds a **strong HMAC secret** managed by a secret manager/KMS and never exposed to clients.
- Each RP session stores a **random secret `sessionBinding`** server-side in the session store—never the raw session cookie or user email.
- The browser receives the CSRF token in a **host-only cookie** and explicitly mirrors it in `X-CSRF-Token`.
- The session is authenticated, and Origin/CORS/cookie rules are checked separately on unsafe requests.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

final class SessionBoundCsrf {
    private static final SecureRandom RNG = new SecureRandom();
    private static final Base64.Encoder ENC =
        Base64.getUrlEncoder().withoutPadding();
    private static final Base64.Decoder DEC =
        Base64.getUrlDecoder();

    private static final byte[] LABEL =
        "csrf-double-submit-v1".getBytes(StandardCharsets.US_ASCII);
    private static final int NONCE_BYTES = 16;
    private static final int HMAC_BYTES = 32; // HMAC-SHA-256

    // Server-side HMAC key and sessionBinding MUST NOT be sent to the browser.
    static String issue(byte[] serverKey, byte[] sessionBinding)
            throws Exception {
        requireKeys(serverKey, sessionBinding);

        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce);
        byte[] mac = hmac(serverKey, sessionBinding, nonce);

        return ENC.encodeToString(nonce) + "." +
               ENC.encodeToString(mac);
    }

    static boolean valid(
            byte[] serverKey,
            byte[] sessionBinding,
            String csrfCookie,
            String csrfHeader) {
        if (serverKey == null || serverKey.length < 32 ||
            sessionBinding == null || sessionBinding.length < 16 ||
            csrfCookie == null || csrfHeader == null ||
            csrfCookie.length() > 256 || csrfHeader.length() > 256) {
            return false;
        }

        // The EXPLICIT copy in the header must match the CSRF cookie.
        if (!MessageDigest.isEqual(
                csrfCookie.getBytes(StandardCharsets.US_ASCII),
                csrfHeader.getBytes(StandardCharsets.US_ASCII))) {
            return false;
        }

        String[] parts = csrfHeader.split("\\.", -1);
        if (parts.length != 2) return false;

        try {
            byte[] nonce = DEC.decode(parts[0]);
            byte[] providedMac = DEC.decode(parts[1]);
            if (nonce.length != NONCE_BYTES ||
                providedMac.length != HMAC_BYTES) {
                return false;
            }
            byte[] expectedMac =
                hmac(serverKey, sessionBinding, nonce);
            return MessageDigest.isEqual(providedMac, expectedMac);
        } catch (Exception invalidToken) {
            // Fail closed on invalid or malformed tokens.
            return false;
        }
    }

    private static byte[] hmac(
            byte[] serverKey, byte[] binding, byte[] nonce)
            throws Exception {
        // Length prefix prevents ambiguity across fields.
        ByteBuffer payload = ByteBuffer.allocate(
            LABEL.length + 1 + Integer.BYTES +
            binding.length + nonce.length);
        payload.put(LABEL);
        payload.put((byte) 0);
        payload.putInt(binding.length);
        payload.put(binding);
        payload.put(nonce);

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(serverKey, "HmacSHA256"));
        return mac.doFinal(payload.array());
    }

    private static void requireKeys(
            byte[] serverKey, byte[] binding) {
        if (serverKey == null || serverKey.length < 32 ||
            binding == null || binding.length < 16) {
            throw new IllegalArgumentException("Invalid secret material");
        }
    }

    private SessionBoundCsrf() {}
}
~~~

### Why Does This Prevent Naive Double-Submit Attacks?

In naive double-submit, an attacker can **pick any string** and plant both the cookie and header via cookie injection or relaxed origin policies. With HMAC binding:

~~~text
Victim session:
  binding = random server-side B_victim

Attacker picks:
  nonce = N_attacker

Attacker cannot compute:
  HMAC(serverSecret, B_victim || N_attacker)

Even if attacker makes cookie/header equal:
  valid() rejects forged MAC.
~~~

If an attacker already obtained **the valid CSRF token of the victim's own session** through XSS or response leakage, treat it as a **session-origin compromise**; HMAC does not defend against XSS.

### Remaining Production Requirements

1. **Validate HTTP method, Origin/Fetch Metadata, and Authorization** in middleware; `valid()` checks only one CSRF artifact.
2. Use a `__Host-csrf` cookie (`Secure; Path=/`, no `Domain`); prevent proxies/backends from letting duplicate same-name cookies confuse parsers.
3. Auth and refresh cookies must carry `HttpOnly`; the CSRF cookie may be JS-readable yet **must never carry auth credentials**.
4. Share/persist `sessionBinding` across replicas and **rotate** it on subject change or logout; never embed raw session IDs/credentials in the CSRF token.
5. Support HMAC key versioning and rotation; accept only approved active key versions with bounded lifetimes during rollover.
6. Never log CSRF tokens, session bindings, server HMAC keys, or raw bearer/refresh tokens; never put them in query strings.
7. Bound CSRF token lifetime to session lifecycle; add an authenticated issuance timestamp to the MAC if policy requires independent expiry.
8. Enforce input length, character set, and encoding limits; reject malformed/duplicate headers and cookie injection attempts.
9. Require the HMAC token in an appropriate **custom header** for SPAs or audited form fields, never relying solely on cookie presence.
10. **Prefer Spring Security / OWASP-reviewed implementations.** This snippet explains HMAC session binding, not a substitute for cryptographic review, integration tests, and maintained security frameworks.

### Expected Cookie and Header Exchange

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: __Host-csrf=<signed-csrf-value>; Path=/; Secure; SameSite=Lax
Cache-Control: no-store
~~~

Same-origin JavaScript sends:

~~~http
POST /api/account/email HTTP/1.1
Host: invoice.example.test
Cookie: __Host-session=<opaque>; __Host-csrf=<signed-csrf-value>
Origin: https://invoice.example.test
X-CSRF-Token: <signed-csrf-value>
Content-Type: application/json

{"newEmail":"new@example.test"}
~~~

The backend verifies **HMAC/session binding**—not merely cookie/header equality—followed by user authorization. This token stays between browser and BFF; the BFF uses its own server-side OAuth access token when calling downstream RSs.

## 15. Easily Overlooked CSRF Scenarios in OAuth 2.0/OIDC Systems

### 15.1. “Signed JWT With Narrow Scope”, Yet Sent Automatically in a Cookie

~~~text
Cookie:
  __Host-access=valid signed JWT
JWT:
  iss=https://auth.example.test
  aud=invoice-api
  scope=invoice:write
  exp=soon

Browser cross-site POST:
  cookie automatically attached under matching browser policy

RS:
  JWT verified -> no CSRF check -> write succeeds
~~~

**A JWT's signature, scope, and short lifetime do not prove the user clicked a button inside your app.** CSRF remains exploitable within the token's active validity window.

### 15.2. Browser Sends Cookie to BFF; BFF Uses Bearer to RS

If a BFF checks only a session cookie before calling an API with its server-side access token, **the BFF is the exact enforcement point for CSRF**. Never deflect responsibility to the RS by saying “the RS doesn't use cookies”. The RS only sees authorized calls from the BFF; it cannot tell whether a cross-site browser triggered them.

### 15.3. API Accepts Both Bearer Headers and Cookies

~~~text
Path A:
  Authorization: Bearer <token> -> JWT validation

Path B:
  Cookie: __Host-access=<token> -> JWT validation

Developer:
  "API only uses JWT, so CSRF disabled."
~~~

This is an **architectural bug**: a JWT in a cookie remains **ambient auth**. If the API falls back to reading the cookie whenever the `Authorization` header is absent, cross-site requests ride Path B. Define strict **credential priority, reject ambiguous credentials, enforce CSRF protection on the cookie path**, and test both paths.

### 15.4. Compromised Subdomain

A compromised subdomain `promo.example.test` is **same-site** with `invoice.example.test`. `SameSite=Strict` does not block all requests from same-site siblings. Worse, if the auth cookie sets `Domain=example.test`, the attacker may also inject or overwrite cookies depending on browser behavior and scope.

Defenses: host-only auth cookies via `__Host-`, exact Origin validation, session-bound CSRF tokens, tight CORS, and DNS/subdomain takeover management.

### 15.5. JSON Endpoint Accepting `text/plain`

An API advertised as “JSON-only” whose backend parses every body (including `text/plain`) as JSON allows HTML forms to send **simple requests** without preflight. Test directly with browser form POSTs across permitted content types, not merely `Content-Type: application/json`.

### 15.6. “Requiring a Custom Header Is Always Safe”

If API CORS permits `https://*.example.test` and a sibling subdomain is taken over, attacker JS can send custom headers with credentials whenever browser cookie policies allow. **Custom headers carry no inherent secrecy**; you still need strict Origin allowlists and session-bound CSRF tokens.

### 15.7. Shared Caching of CSRF Tokens

If a CDN or shared proxy caches HTML containing session A's CSRF token and serves it to session B, it causes UX failures or worse—**token sharing/leakage**. Bootstrap HTML and CSRF-token JSON responses require appropriate cache controls (`Cache-Control: no-store` for sensitive tokens) and strict per-user/tenant isolation.

### 15.8. “Logout Everywhere” and RFC 7009

CSRF on `/logout` can force unwanted logouts; CSRF on revoke/refresh endpoints can alter grant state. Conversely, upon genuine logout, **copied access tokens** may still work until expiration or revocation propagation. Enforce CSRF defenses, session logout, grant/token revocation, and RS validation as **separate boundaries**.

### 15.9. Overly Broad Exemptions for Cross-Site OAuth Callbacks

To make OIDC redirects work, a developer exempts all of `/auth/**` from CSRF, then later adds `POST /auth/delete-sessions` under the same prefix—exposing a sensitive endpoint. Scope CSRF exceptions **strictly to the exact callback path/method**, protected by `state`/issuer/PKCE validation; never exempt “every auth endpoint”.

### 15.10. Webhooks and Native Clients

A server-to-server webhook authenticated by HMAC/mTLS **without browser cookies** does not share the browser CSRF threat model, yet carries its own **request forgery/replay** risks: forged webhook signatures, replayed `jti`/timestamps, SSRF, etc. Likewise, native apps typically avoid browser cookies, unless embedded WebViews share cookie stores and reintroduce browser-origin surfaces.

**Never slap CSRF tokens blindly onto every machine-to-machine request, and never strip CSRF merely because an endpoint is called an API.** Decide based on **credential transport and trust boundaries**.

## 16. Reference Design: Invoice Web, BFF, and Payment API

System assumptions:

~~~text
Trusted browser origin:
  https://invoice.example.test

Untrusted but same-site origin:
  https://promo.example.test

Authorization Server:
  https://auth.example.test

BFF:
  Invoice Web backend at invoice.example.test
  Cookie: __Host-session (HttpOnly, Secure, SameSite=Lax)
  CSRF: session-bound synchronizer token

Payment Resource Server:
  https://payments.example.test
  Access token from BFF Authorization: Bearer A1
  Expected aud=payments-api
  Required scope=payment:create
~~~

### Legitimate Request

~~~mermaid
sequenceDiagram
    autonumber
    actor U as An
    participant B as Invoice Browser
    participant BFF as Invoice BFF
    participant RS as Payment API
    U->>B: Open payment form
    B->>BFF: GET /pay (session cookie)
    BFF-->>B: HTML with session-bound CSRF token
    U->>B: Review and confirm amount and recipient
    B->>BFF: POST /bff/payments + session cookie + CSRF token
    BFF->>BFF: Validate CSRF, Origin, session, and policy
    BFF->>RS: Bearer A1 + transaction payload
    RS->>RS: Validate token issuer/aud/scope/expiry and source account permissions
    RS->>RS: Idempotency + payment state/transaction checks
    RS-->>BFF: Result
    BFF-->>B: Payment result
~~~

**Key insight:** The BFF validates CSRF to confirm **the browser request originated inside the app context**; the Payment API checks the token and business permissions to decide **whether A1 is authorized for this transaction**. Both layers reinforce each other.

### Blocked CSRF Request

~~~mermaid
sequenceDiagram
    autonumber
    participant E as Compromised promo.example.test
    participant B as Victim Browser
    participant BFF as Invoice BFF
    participant RS as Payment API
    E-->>B: HTML form POST /bff/payments
    B->>BFF: Session cookie + form data, missing valid CSRF token
    Note over B,BFF: SameSite may treat request as same-site
    BFF->>BFF: Origin outside allowlist and/or invalid CSRF token
    BFF-->>B: 403 Forbidden
    Note over BFF,RS: Zero downstream requests sent to Payment API
~~~

Even though the attacker **cannot read the response**, they still triggered the form POST. Defenses must ensure **the Payment API is never invoked** once the BFF detects a missing/invalid CSRF token, rather than executing the downstream call and hiding the response.

### Business Controls Still Apply

Even with a valid CSRF token, the system must enforce:

- **Authorization:** An owns or is permitted to debit the source account for the beneficiary.
- **Transaction binding:** Amount, currency, and beneficiary cannot be altered after user confirmation.
- **Idempotency:** Retrying the same payment intent must not double-charge.
- **Step-up:** For high-risk operations, check OIDC `auth_time`/ACR and re-authentication independently.
- **Access token:** Validate `iss`, `aud`, `exp`, `scope`, and sender binding/revocation as designed.

A CSRF token **does not replace transaction approval signatures**, stop all XSS, or guarantee the user saw the true amount if the UI/app is compromised.

## 17. Test Matrix for CSRF With Cookie Tokens

Test environment assumptions:

~~~text
Victim:
  https://invoice.example.test
  __Host-session cookie: Secure, HttpOnly, SameSite=Lax
  CSRF token: tied to RP session, submitted in header/form

Attacker:
  https://evil.invalid (cross-site)
  https://promo.example.test (same-site, cross-origin)

Sensitive endpoint:
  POST /bff/payments
  POST /api/account/email
  POST /bff/token/refresh
  POST /logout

Guard:
  CSRF token validation + Origin/Fetch Metadata policy
  authentication + authorization + business checks
~~~

| Test Case | Input / Scenario | Expected Outcome |
|---|---|---|
| **Valid request** | Same-origin POST, matching session cookie and CSRF token | Passes CSRF, proceeds to authorization |
| **No auth cookie** | POST with CSRF token but missing session | 401/deny, zero execution |
| **Missing CSRF token** | Valid session cookie, POST without token | 403, zero side effects |
| **Wrong CSRF token** | Valid session, incorrect header token | 403 |
| **CSRF token from another user** | Session B token sent with session A cookie | 403; session binding enforced |
| **Stale CSRF token post-logout** | Session A invalidated | 401/403, rejects stale session/token |
| **Switching accounts in same browser** | Old session's CSRF token paired with new session | 403; token/session rotation enforced |
| **Low-entropy CSRF token** | Predictable `userId`/timestamp construction | Security test fails; require CSPRNG |
| **Invalid HMAC server secret** | Attacker self-signed token | 403 |
| **Naive double-submit cookie injection** | Attacker plants matching cookie and header | Server rejects; signed+session-bound HMAC blocks |
| **Colliding CSRF cookie names** | Duplicate cookies across path/domain scopes | Consistent handling/reject ambiguity, never pick attacker value |
| **`__Host-` cookie without Secure** | Supporting browser drops cookie | Cookie setup test fails |
| **`__Host-` cookie with Domain** | Attempt to widen scope to `example.test` | Supporting browser drops cookie; fix configuration |
| **Auth cookie only `HttpOnly`** | Cross-site POST while cookie transmits | Do not treat `HttpOnly` as CSRF defense |
| **Auth cookie only `Secure`** | Cross-site HTTPS POST | Do not treat `Secure` as CSRF defense |
| **`SameSite=None; Secure`** | `evil.invalid` submits form | Cookie may transmit; CSRF guard rejects |
| **Explicit `SameSite=Lax` cross-site POST** | `evil.invalid` submits form POST | Standard browsers omit cookie; CSRF guard remains active |
| **`SameSite=Lax` cross-site GET** | Attacker navigates user to `GET /delete` | Endpoint must have zero side effects or be redesigned |
| **`SameSite=Strict` from sibling** | `promo.example.test` submits request | Never rely solely on SameSite; enforce exact Origin/token |
| **Same-site, cross-origin** | `promo.example.test` calls Invoice API | CSRF/Origin policy treats it as untrusted origin |
| **Scheme mismatch** | `http://promo...` → `https://invoice...` | Test schemeful same-site, `Secure`/TLS, and redirect policy |
| **HTML form urlencoded** | Attacker submits form POST | If cookie transmits, request hits server; guard blocks |
| **HTML form multipart** | Attacker submits multipart POST | Content type cannot bypass CSRF |
| **HTML form `text/plain`** | Backend mistakenly parses body as JSON | Reject unsupported content type or fail CSRF guard |
| **JSON-only API** | `text/plain` carrying JSON-like payload | Never auto-parse into state changes |
| **Preflighted JSON request** | Cross-site `fetch` sets custom header | CORS allows only trusted origins; no CSRF bypass |
| **CORS reflects `Origin`** | Server echoes arbitrary `Origin` in ACAO | Test fails; fix CORS allowlist |
| **Overly broad credentialed CORS** | Evil origin allowed to read credentialed responses | Security test fails; prevent data/CSRF token leaks |
| **CORS blocks reading, request still executes** | Cross-origin form completes server-side | Assert zero state changes, not just `fetch` CORS console errors |
| **Valid Origin** | `Origin=https://invoice.example.test` | Passes Origin check, **still** requires CSRF token |
| **Origin host-suffix trick** | `invoice.example.test.evil.invalid` | Reject exact origin |
| **Origin wrong scheme** | `http://invoice.example.test` | Reject when trusted origin requires HTTPS |
| **`Origin: null`** | Sandboxed iframe or special context | Reject/apply strict policy; never trust by default |
| **Missing Origin** | User agent omits `Origin` | Apply explicit fallback policy; still require CSRF token |
| **Stripped Referer** | `Referrer-Policy` suppresses `Referer` | Never fail-open when both provenance and proof are missing |
| **Forged `Host`** | Client sets anomalous `Host`/forwarded headers | Trusted origin never derived from unsanitized input |
| **`Sec-Fetch-Site: cross-site`** | Cookie-authenticated unsafe POST | Reject absent verified protocol exceptions |
| **`Sec-Fetch-Site: same-site` from sibling** | Untrusted sibling origin | Never allow solely due to `same-site` |
| **Missing Fetch Metadata** | Older browser/client | Fall back to CSRF/Origin checks; no security gap |
| **GET causing side effects** | `GET /payments/approve` | Test fails; migrate to protected unsafe method |
| **Method override** | POST `_method=DELETE` | Enforce check on effective method or disable override |
| **Login CSRF** | Attacker forces victim session onto attacker account | Blocked by `state`/session binding/login CSRF guard |
| **Wrong OAuth `state`** | Callback carries unknown `state` | Reject; do not create RP session |
| **OAuth `state` replay** | Valid callback replayed | Reject via single-use `state` and one-time code exchange |
| **Wrong PKCE verifier** | Valid code paired with mismatched verifier | Token endpoint rejects; distinct from API CSRF |
| **Wrong OIDC nonce** | ID token nonce mismatches transaction | Reject per flow/profile |
| **Callback issuer mix-up** | Response from OP B inside OP A transaction | Reject via issuer binding/profile |
| **OIDC form POST callback** | Legitimate cross-site POST from OP | Scoped exception + `state`/issuer/PKCE checks |
| **Wildcard OAuth callback exemption** | Generic ignore `/auth/**` | Test fails if business endpoints under prefix are exempted |
| **Refresh cookie CSRF** | Cross-site POST `/refresh` with ambient cookie | Reject without CSRF/protocol proof |
| **Refresh token rotation race** | Concurrent refresh POSTs in one session | Distinguish benign concurrency vs. abuse; atomic family policy |
| **Logout GET** | Attacker embeds `/logout` link/image | Never destroy sessions via unprotected GET |
| **Logout POST missing CSRF** | Valid session cookie, no anti-forgery token | Reject per browser endpoint policy |
| **BFF downstream leak** | CSRF caught only after BFF called RS | Test fails; guard must precede any side effects |
| **Valid JWT signature** | Cookie carries valid `iss/aud/scope/exp` JWT | Still requires CSRF on state-changing cookie routes |
| **Expired access token** | Valid CSRF token, expired JWT `exp` | Reject; CSRF never substitutes for authentication |
| **Wrong audience/scope** | Valid CSRF, bearer not authorized for Invoice API | Reject per OAuth authorization |
| **Cross-tenant request** | Valid cookie/CSRF targeting another tenant's invoice | Reject via object-level authorization |
| **XSS in BFF app** | Attacker JS executes inside app origin | CSRF token exposed/abused; mitigate XSS independently |
| **CSRF token logged** | Proxy logs hidden fields/headers | Redaction test fails |
| **Shared CSRF token cache** | CDN serves session A's token to session B | Disallow shared cache; enforce token/session isolation |
| **Safari/Firefox/Chrome privacy modes** | Varying third-party cookie behaviors | Run multi-browser integration tests; never extrapolate from one |
| **Iframe / clickjacking** | Attacker overlays UI to trick clicks | Enforce CSP `frame-ancestors` / anti-clickjacking separately |
| **Signed webhook** | Server-to-server POST without browser cookies | Path-specific CSRF exception; verify HMAC/mTLS/replay |
| **Mobile WebView** | App shares cookie store | Evaluate CSRF as browser context if cookies auto-attach |

### Test With Real Browsers, Not Only cURL

HTTP clients like cURL **do not replicate browser cookie, `SameSite`, SOP, and CORS behavior**. Test:

~~~text
Browser integration test:
  1. Login to invoice.example.test.
  2. Visit evil.invalid origin in second tab.
  3. Submit urlencoded/multipart/text-plain forms.
  4. Observe actual browser Cookie header behavior.
  5. Assert Invoice API state did NOT change.
  6. Repeat with promo.example.test (same-site, cross-origin).
  7. Test with SameSite=Lax, Strict and None profiles.
  8. Verify CSRF guard rejects missing/wrong/session-mismatched token.
  9. Verify legitimate SPA/form requests still work.
 10. Verify logout, refresh and OAuth callback separately.
~~~

Never log raw session cookies to verify behavior; use **correlation IDs, server-side test markers, and authorized database state assertions**. The critical assertion is **zero side effects**, not merely HTTP status codes.

## 18. Operations: Logging, Monitoring, and CSRF Incident Response

### Metrics to Track

| Metric | Purpose | Never store |
|---|---|---|
| `csrf_rejected_total` by route/method/reason | Volume of missing/invalid tokens | Raw CSRF token or session ID |
| `origin_mismatch_total` | Cross-origin attempts and config bugs | Unbounded raw `Origin` labels |
| `fetch_metadata_block_total` | Blocked cross-site requests | User details / PII in labels |
| `csrf_success_by_endpoint` | Confirms legitimate flows succeed | Token values in logs |
| `oauth_state_validation_failure_total` | Login CSRF/flow mix-up or cookie issues | Full authorization code or `state` |
| `refresh_csrf_reject_total` | Unauthorized refresh cookie triggers | Refresh token |
| `session_rotation_total` | Login/logout/session regeneration tracking | Raw cookies |
| `cors_preflight_denied_total` | Disallowed origins/methods/headers | Unbounded attacker-supplied `Origin` labels |
| `proxy_host_validation_error_total` | Misconfigured Host/forwarded headers | Proxy credentials |
| `bff_downstream_request_after_csrf_failure_total` | Detects BFF bugs mutating before guarding | Access token |

**Never log** raw `Authorization`, `Cookie`, `Set-Cookie`, `X-CSRF-Token`, OAuth `state`, `nonce`, authorization codes, or refresh tokens in APM or error traces. Logs must capture **event forensics** (request ID, route, policy decision) without enabling credential replay.

### If Successful CSRF Exploitation Is Detected

1. **Halt dangerous operations:** Disable or shield the affected endpoint, eliminate legacy GET side effects, or enforce CSRF validation at the gateway/BFF.
2. **Verify actual impact:** Audit business transactions, data changes, and requests bearing anomalous `Origin`/Fetch Metadata; never rely solely on client-side CORS console errors.
3. **Remediate side effects:** Reverse fraudulent transactions or roll back changes per business policy, notifying users where appropriate.
4. **Audit cookies/CORS:** Inspect `SameSite`, `Domain`, `Path`, `HttpOnly`, `Secure`, exact origin allowlists, and subdomain ownership.
5. **Audit CSRF token lifecycle:** Entropy, session binding, rotation, CDN caching, token leaks, and middleware ordering.
6. **Handle sessions/tokens:** Invalidate compromised sessions, revoke grants/tokens if theft occurred, and verify RS revocation propagation.
7. **Check for XSS / subdomain takeover:** If attacker scripts ran same-origin, CSRF tokens alone are insufficient remediation.
8. **Add regression tests:** Browser end-to-end flows, API authorization, OIDC callbacks, refresh/logout, and multi-region session stores.

### Security SLOs and Tradeoffs

CSRF defenses must **fail closed before side effects**. Never allow unsafe requests through simply to boost availability if the session store or CSRF validator is degraded. Any fallback strategy demands security review; for payments and security settings, **no valid CSRF proof means zero execution**.

### Inputs Are Always Untrusted

Beyond tokens, attackers control `Origin` in non-browser clients, `Referer` in certain tools, URLs/queries, method overrides, and bodies. Even though browsers restrict JS from setting some headers, **the server must still enforce session-bound CSRF tokens and authorization**, never trusting a single header as administrative authority.

## 19. Case Study: BFF Using JWT Cookies and a Compromised Subdomain

Architecture:

~~~text
Invoice Web / BFF:
  https://invoice.example.test

Marketing landing page:
  https://promo.example.test

Authorization Server:
  https://auth.example.test

Payment API:
  https://payments.example.test

Invoice session:
  __Host-session=<opaque>
  Secure; HttpOnly; SameSite=Strict; Path=/

CSRF token:
  __Host-csrf=<signed-session-bound-value>
  Secure; SameSite=Strict; Path=/

Invoice BFF POST /bff/payments:
  uses session cookie to identify user;
  if valid, BFF calls Payment API with server-side access token.

Incident:
  promo.example.test suffers attacker takeover.
~~~

The attacker controls `promo.example.test` and attempts to submit a POST form to `invoice.example.test/bff/payments` to transfer funds. Because both share scheme and registrable domain, browsers may classify requests as **same-site yet cross-origin**.

**Question 1. Does `SameSite=Strict` guarantee the browser withholds the Invoice session cookie when `promo` sends a request?**

**No.** `SameSite` is evaluated by **site**, not exact **origin**. Sibling subdomains on the same site can still cause cookies to be transmitted to the target host despite originating elsewhere.

**Question 2. Since the cookie is `HttpOnly`, the attacker on `promo` cannot read the session cookie. Is CSRF prevented?**

**Not enough.** CSRF never requires reading cookies: the attacker only needs the browser to attach the cookie automatically if cookie policy permits.

**Question 3. What does the `__Host-` prefix protect?**

It enforces host-only cookies, `Secure`, and `Path=/`, curbing sibling subdomains from planting cookies onto the victim host. However, it **does not stop** a sibling page from making the browser transmit Invoice's own host-only cookie back to Invoice endpoints.

**Question 4. Can we rely on `Sec-Fetch-Site: same-site` to allow the request?**

**No**, whenever sibling subdomains sit outside the trust boundary. Enforce exact `Origin` allowlists, session-bound CSRF tokens, and companion controls.

**Question 5. If the attacker submits an `application/x-www-form-urlencoded` POST form and the BFF allows CORS only for the Invoice origin, does the request still reach the BFF?**

**Yes, potentially.** HTML forms typically dispatch cross-origin requests without requiring CORS permission to **send**. CORS governs JS response reading and preflight checks; it does not replace CSRF guards.

**Question 6. The BFF keeps its access token in server memory when calling the Payment API. Since Payment API uses no cookies, is the whole system immune to CSRF?**

**No.** Browser → BFF still relies on ambient cookies. The BFF must block CSRF **before** issuing any downstream call. Payment API enforces access token and business authorization separately.

**Question 7. Can an attacker knowing a CSRF token from their own account use it against An's session?**

**No**, provided the CSRF token is **HMAC-signed and bound to An's session** or stored server-side as a synchronizer token inside An's session. Cross-session tokens fail binding checks.

**Question 8. What risk arises if the BFF only checks `Cookie.csrf == X-CSRF-Token` without HMAC/session binding?**

That is naive double-submit. An attacker exploiting **cookie injection** or an overly permissive origin can inject matching arbitrary values unrelated to the session. Use session-bound signed double-submit or synchronizer tokens.

**Question 9. A user clicks logout, yet a refresh cookie remains valid and `/refresh` lacks CSRF checks. What can go wrong?**

If the cookie/endpoint stays active, attackers can trigger refresh/rotation or session churn—or worse if paired with flawed CORS/response/storage handling. Logout must invalidate sessions, clear scoped cookies, revoke tokens/grants per policy, and protect `/refresh`.

**Question 10. If the JWT cookie has a 30-second `exp`, is that safe enough for money transfers?**

**No.** Attackers can fire forged requests immediately. Short TTLs only narrow replay windows; they do not stop CSRF. You still need token/Origin checks, transaction binding, scope, ownership, and idempotency.

**Question 11. If Invoice Web has XSS, will a signed CSRF token save it?**

**Not reliably.** Same-origin attacker scripts can read DOM/JS-accessible CSRF cookies or trigger same-origin requests leveraging the browser's auth cookies. Maintain XSS defenses, CSP, output encoding, dependency hygiene, and session controls.

**Question 12. Does a valid OAuth `state` at login automatically protect subsequent email-change POSTs from CSRF?**

**No.** `state` protects **one OAuth authorization transaction**. Post-login unsafe BFF routes require dedicated CSRF protection and authorization checks. Never repurpose `state` as a persistent API CSRF token.

**Question 13. If a request carries a valid CSRF token yet lacks the `payment:create` scope, what must happen?**

**Reject it.** CSRF proof confirms request provenance within a session, not permissions. Payment API must still validate issuer, audience, scope, and operation rights.

**Question 14. If a user double-clicks and submits the identical valid payment request twice, does the CSRF token prevent double payment?**

**No.** Both requests may carry valid CSRF tokens. Payments require **idempotency keys**, transaction state tracking, and once-only execution guarantees per payment intent.

**Question 15. Can we “fix” this simply by moving access tokens from cookies into `localStorage`?**

Never treat that as a trivial fix. While switching to client-attached Bearer headers on a cookie-free API alters classic CSRF vectors, **JS-readable storage opens tokens to XSS theft**. Evaluate BFF + `HttpOnly` cookies + CSRF tokens versus in-memory/sender-constrained designs systematically under your threat model.

## 20. Production Checklist: CSRF With Cookie Tokens

1. **Audit credential transport:** Does the endpoint accept sessions, JWT access tokens, or refresh tokens via browser-attached cookies?
2. **Inventory all unsafe endpoints:** POST/PUT/PATCH/DELETE, login, logout, refresh, revoke, security settings, and business mutations?
3. **Ensure GET is side-effect-free:** No payment approvals, deletions, or logouts via GET?
4. **Apply `Secure; HttpOnly` to auth cookies:** Protects transport and JS confidentiality, **without mistaking it for CSRF defense**?
5. **Configure `SameSite` explicitly:** Choose `Strict`/`Lax`/`None; Secure` per flow rather than browser defaults?
6. **Distinguish same-site vs. same-origin:** Assess whether sibling subdomains are untrusted; never trust `same-site` blindly?
7. **Use host-only cookies / prefixes:** Prefer `__Host-` with `Path=/; Secure` and omit `Domain` for credentials where appropriate?
8. **Enforce synchronizer CSRF tokens:** CSPRNG, session-bound, transmitted in form fields/headers, checked before side effects?
9. **Or use proper signed double-submit:** HMAC bound to session, validating cookie/header parity and MAC instead of naive equality?
10. **Manage CSRF token lifecycle:** Issue/rotate on login, subject change, and logout; verify expiry and multi-tab/Back-button behavior?
11. **Prevent CSRF token leaks:** Keep out of URLs, Referer, logs, shared CDN caches, analytics, and overly broad CORS?
12. **Enforce exact Origin allowlists:** Match scheme/host/port against trusted config; no substrings/suffixes or arbitrary Origin reflection?
13. **Configure proxy trust properly:** Sanitize `Host`/`Forwarded`/`X-Forwarded-*` at trusted ingress; ignore attacker-injected values?
14. **Handle missing Origin/Referer safely:** Enforce clear fallback rules that never fail-open on cookie unsafe requests?
15. **Add Fetch Metadata defenses:** Block cross-site unsafe requests unless protocol-justified; never auto-trust sibling `same-site`?
16. **Lock down CORS:** Never reflect arbitrary Origins with credentials; verify preflights, methods/headers, and `Vary` caching?
17. **Validate Content-Type strictly:** Do not sniff `text/plain`/forms/multipart as JSON; block unchecked method overrides?
18. **Keep Spring Security CSRF enabled for session cookies:** Never disable solely because endpoints return JSON/JWT; configure matchers accurately?
19. **Match SPA token handlers to framework versions:** Account for deferred/masked CSRF tokens, raw headers, and bootstrapping with `CookieCsrfTokenRepository`?
20. **Guard at the BFF before downstream calls:** Never invoke Resource Servers or write to databases until CSRF/Origin/session checks succeed?
21. **Defend OAuth/OIDC login CSRF:** Per-transaction `state` + PKCE + issuer binding + redirect URI/nonce/profile checks?
22. **Keep callback exemptions narrow:** Exempt only exact paths/methods paired with equivalent protocol checks; never ignore `/auth/**`?
23. **Protect refresh/logout CSRF:** Ensure cookie-authenticated endpoints enforce appropriate anti-forgery guards?
24. **Keep authn/authz independent:** Verify JWT signature/`iss`/`aud`/`exp`/scope, tenant/owner/object rules, and risk policies?
25. **Pair CSRF with idempotency:** Protect payments/orders via idempotency keys, transaction confirmation, and anti-fraud?
26. **Defend against XSS concurrently:** `HttpOnly` cannot stop same-origin script execution; apply CSP, encoding, and Trusted Types?
27. **Test across browsers and contexts:** `SameSite`, third-party cookie blocking, top-level navigation, forms, subdomains, iframes, redirects, multi-tab?
28. **Monitor safely:** Track CSRF rejections, Origin mismatches, and `state` failures without logging cookies, JWTs, CSRF tokens, or unnecessary PII?
29. **Maintain an incident runbook:** Lock down endpoints, audit side effects, reverse unauthorized changes, and revoke/rotate sessions/tokens?
30. **Re-run threat models on architecture changes:** Switching from SPA Bearer to BFF cookies, adding refresh cookies, or opening new CORS origins requires reassessment?

**Key takeaway:** **CSRF occurs when browsers automatically attach auth cookies to third-party-triggered requests.** `HttpOnly` cookies, JWT signatures, and HTTPS **never prove a request was intentionally initiated by the user**. `SameSite` narrows many vectors yet **same-site does not mean same-origin**, especially when untrusted subdomains exist. With cookie tokens or sessions, combine **session-bound synchronizer or signed double-submit CSRF tokens**, strict Origin/Fetch Metadata/CORS rules, proper cookie attributes, and **authorization before side effects**. OAuth `state` secures login transactions, whereas business endpoints, refresh, and logout impose **their own CSRF requirements**.

### Standards and References

- **OWASP Cross-Site Request Forgery Prevention Cheat Sheet:** synchronizer tokens, signed double-submit cookies, Origin/Referer validation, SameSite, defense-in-depth, and CSRF test patterns.
- **OWASP Session Management Cheat Sheet:** `Secure`/`HttpOnly`/`SameSite` cookies, session lifecycle, fixation, and logout.
- **OWASP HTML5 Security Cheat Sheet / XSS Prevention Cheat Sheet:** browser storage limits, XSS, and protecting tokens in JavaScript.
- **OWASP OAuth 2.0 Cheat Sheet:** PKCE, `state`, issuer mix-up, token handling, and OAuth security.
- **RFC 6265 and RFC 6265bis (HTTP State Management Mechanism):** cookie scope/attributes, `Domain`/`Path`/`SameSite`, and browser semantics; verify behavior in target browsers/standards.
- **RFC 9110 — HTTP Semantics:** safe methods, idempotency, and HTTP method semantics.
- **RFC 6749 — OAuth 2.0 Authorization Framework:** OAuth clients, authorization codes, `state`, access/refresh tokens, and request validation.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** binding authorization codes to verifiers; prevents code interception, does not replace API CSRF defenses.
- **RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification:** issuer binding against authorization server mix-up.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth threat model, token theft, redirect/callback/CSRF, and refresh token security.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer transport, token theft/replay, and Resource Server validation.
- **RFC 7009 — OAuth 2.0 Token Revocation:** distinct from browser session logout or CSRF protection.
- **RFC 7662 — OAuth 2.0 Token Introspection:** verifying opaque/reference access token state; does not establish browser request provenance.
- **OpenID Connect Core 1.0:** OIDC `state`/`nonce`, ID token validation, and authentication session binding.
- **Spring Security Reference — CSRF Protection:** `CsrfFilter`, `CsrfTokenRepository`, `CookieCsrfTokenRepository`, XOR/masked CSRF tokens, SPA integration, and Spring Security 6 configuration.
- **Fetch Metadata Request Headers (W3C/Web Platform documentation):** `Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`, and resource isolation policies.
- **MDN Web Docs — Set-Cookie, SameSite cookies, CORS, and Fetch API:** browser behavior, cross-origin credentials, and cookie restrictions.
