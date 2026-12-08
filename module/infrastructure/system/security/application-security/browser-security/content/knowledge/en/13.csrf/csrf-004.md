# CSRF Tokens: Mechanism, Lifecycle, and Secure Implementation

## 1. What Is a CSRF Token?

**Cross-Site Request Forgery (CSRF)** is an attack that causes a user's browser to send an unintended request to an application where the user is logged in. The risk typically arises when an application relies on session cookies: the browser automatically attaches matching cookies to requests, even when initiated from another page.

A **CSRF token** is an unpredictable value generated and verified by the application to confirm that a state-changing request passed through a legitimate application UI flow. The token is typically bound to the session or verified using an appropriate cryptographic mechanism. An external page can induce the browser to send a request, but generally cannot read a valid token from the application's pages because the Same-Origin Policy (SOP) restricts cross-origin DOM and response reading.

Example of an email update form containing a hidden token:

~~~html
<form method="post" action="/account/email">
  <input type="hidden" name="csrf_token" value="RANDOM_SESSION_BOUND_TOKEN">
  <label>
    New email
    <input name="email" type="email" required>
  </label>
  <button type="submit">Update email</button>
</form>
~~~

The server must verify the token before executing changes. If the request lacks a token, supplies an invalid token, or supplies a token not bound to the current session, the server rejects the request.

This lesson belongs to the **CSRF** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. It focuses on token principles, the two common patterns (Synchronizer Token and Double-Submit Cookie), token generation/rotation/verification, form and SPA integration, as well as supporting layers like `SameSite`, `Origin`, and Fetch Metadata. The objective is to defend against CSRF at the right boundary while understanding limitations when XSS, CORS misconfigurations, or multiple subdomains exist.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain why automatically sent cookies expose applications to CSRF risk.
2. Distinguish a session ID from a CSRF token and state each value's distinct role.
3. Apply the **Synchronizer Token Pattern** mindset to server-side applications.
4. Explain **Double-Submit Cookie** and why signed/session-bound variants are safer than naive equality checks.
5. Choose token transport locations for HTML forms, AJAX, and SPAs.
6. Manage tokens across login, logout, session rotation, and multiple tabs.
7. Combine tokens with `SameSite`, `Origin`/`Referer`, Fetch Metadata, and CORS without confusing them as equivalent controls.
8. Recognize the limits of CSRF tokens in the presence of XSS or non-browser clients.
9. Verify behavior using DevTools in a test environment.

## 2. Why Does CSRF Occur?

HTTP does not inherently bind a request to user intent. With session cookies, the browser manages cookies and automatically sends them when URL, host/domain, path, `Secure`, and `SameSite` match. External pages can trigger certain request types like POST forms or navigations without reading the response.

For example, a user is logged into `https://bank.example.test`. A malicious page can display or auto-submit a form:

~~~html
<form action="https://bank.example.test/transfer" method="post">
  <input type="hidden" name="to" value="attacker-account">
  <input type="hidden" name="amount" value="1000">
</form>
<script>
  document.forms[0].submit();
</script>
~~~

If the browser sends the session cookie and the server relies solely on the cookie to approve the transaction, the request can be processed even though the user never initiated it.

SOP normally stops an external page from reading the bank's DOM or sensitive responses, yet **does not block all cross-origin requests**. Thus, "the attacking page cannot read the response" does not mean "the request did not reach the server" or "data cannot be modified."

### 2.1. Conditions That Typically Make CSRF Feasible

CSRF usually requires a combination of conditions:

- The victim holds a valid session at the target application.
- The browser automatically attaches credentials (typically cookies) to matching requests.
- The application exposes an endpoint that modifies state upon receiving a request.
- The server fails to verify a valid token/source proof or lacks an equivalent defense.
- The attacker can cause the browser to construct a request with the required payload.

Not every endpoint is equally vulnerable to CSRF. A bearer token placed exclusively into a custom header read by JavaScript from elsewhere can reduce certain form-based attack paths; however, if the token leaks, CORS permits malicious origins, or XSS exists, protection can collapse.

### 2.2. Operations Requiring Protection

Any request modifying business state requires CSRF consideration, such as:

- Changing email, phone number, address, or password.
- Creating, editing, or deleting records.
- Placing orders, transferring funds, or creating transactions.
- Linking or unlinking accounts.
- Enabling/disabling MFA, creating API keys, or changing permissions.
- Logging in and logging out in models exposed to login/logout CSRF.

**GET, HEAD, and methods considered safe must not change business state.** If `GET /delete-account` deletes an account, the application breaks a fundamental assumption relied upon by browsers and caches.

## 3. How Does a CSRF Token Differ from a Session ID?

| Characteristic | Session ID | CSRF Token |
| --- | --- | --- |
| Purpose | Identifies a server-recognized session | Proves the request carries a valid token issued in an application flow |
| Role | Bearer credential used to look up the session | Anti-forgery proof in cookie-based models |
| Common Storage | `HttpOnly` cookie | Server-side session + HTML/form/JS memory; or double-submit pattern |
| Auto-sent by browser? | Yes, when cookie scope matches | Normally not auto-sent like session cookies; app places it in form/body/header |
| Interchangeable? | No | No |
| Proves business authorization? | Not by itself | No |
| Can XSS bypass protection? | Can act via the session even without reading an `HttpOnly` cookie | Can read token from same-origin DOM/response and submit valid requests |

Session ID and CSRF token should be distinct values. Never use the session ID as a hidden token in the DOM or as a token resent by JavaScript. The session ID is a credential; leaking it enables session hijacking. The CSRF token serves a different purpose and is verified against the session.

## 4. Synchronizer Token Pattern

This is the standard pattern for applications maintaining server-side session state.

### 4.1. How It Works

1. The server generates a random token when initializing a session or when a token is needed.
2. The server stores the token in the session record, bound to that specific session.
3. The server renders the token into an HTML form or exposes it via a same-origin endpoint.
4. The browser sends the token back in the request body or a custom request header during state-changing operations.
5. The server looks up the session via the cookie and compares the request token to the session's stored token.
6. If missing or mismatched, the server rejects the request before running business logic.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant S as Application server
    participant DB as Session store

    B->>S: GET /account (session cookie)
    S->>DB: Look up session and CSRF token
    DB-->>S: Session + token
    S-->>B: HTML form containing hidden CSRF token
    B->>S: POST /account/email + cookie + token
    S->>DB: Look up session by cookie
    DB-->>S: Session + expected token
    S->>S: Compare token and check permissions
    S-->>B: Update succeeded or rejected
~~~

### 4.2. Generating Tokens

Tokens must be generated from a CSPRNG with sufficient entropy so they cannot be guessed. Node.js example:

~~~js
import { randomBytes } from "node:crypto";

const csrfToken = randomBytes(32).toString("base64url");
~~~

32 random bytes correspond to 256 bits of entropy before encoding. A token should:

- Not be derived from user ID, email, timestamp, or session ID.
- Not use `Math.random()` or sequential counters.
- Be bound to the current session.
- Never appear in URLs, logs, or telemetry.
- Be compared properly; use vetted library/framework CSRF implementations whenever available.

### 4.3. Rendering into HTML Forms

~~~html
<form method="post" action="/profile">
  <input type="hidden" name="csrf_token" value="TOKEN_FROM_SERVER">
  <input type="text" name="displayName">
  <button type="submit">Save</button>
</form>
~~~

The token is rendered by the server from the identified session. Upon receiving POST, the backend reads the token from the body and compares it to the session-stored token. Reject client-generated tokens or tokens belonging to another session.

### 4.4. Server-Side Verification

Pseudocode:

~~~js
async function updateProfile(request, response) {
  const session = await requireAuthenticatedSession(request);

  const supplied = request.body.csrf_token;
  if (typeof supplied !== "string" || supplied.length > 200) {
    throw forbidden("CSRF token missing or invalid");
  }

  if (!constantTimeEqual(supplied, session.csrfToken)) {
    throw forbidden("CSRF token missing or invalid");
  }

  const input = validateProfileInput(request.body);
  await updateProfileForUser(session.userId, input);

  response.redirect("/profile");
}
~~~

This is illustrative pseudocode. Constant-time comparison functions must handle lengths safely and use appropriate cryptographic libraries; never hand-roll primitives. Framework CSRF middleware typically handles token parsing, session binding, and comparison. Do not build your own if your framework provides a standard, maintained, properly configured solution.

### 4.5. Per-Session vs. Per-Request Tokens

| Strategy | Pros | Trade-offs |
| --- | --- | --- |
| Per-session stable token | Works smoothly across multiple tabs, long-open forms, and Back/Forward | If leaked, usable for the lifetime of the session. |
| Per-request/nonce token | Limits reuse window and scope | Prone to breaking multiple tabs, parallel requests, retries, and Back button navigation. |

For most web applications, session-bound tokens are a practical choice; pair them with session expiry, rotation, XSS defenses, and other validation layers. One-time tokens should only be used when workflows explicitly manage state synchronization.

## 5. Double-Submit Cookie Pattern

This pattern uses two copies of a token:

1. The server sets a cookie containing the CSRF token.
2. The frontend reads that token and sends it back in the body or a custom header.
3. The server verifies that the request value matches the cookie or a bound signature/token.

SPA example:

~~~http
Set-Cookie: __Host-csrf=RANDOM_CSRF_VALUE; Path=/; Secure; SameSite=Lax
~~~

Same-origin JavaScript reads the cookie (hence the CSRF cookie is not `HttpOnly` in direct-read variants), then sends:

~~~js
const csrf = readCookie("__Host-csrf");

await fetch("/api/profile", {
  method: "PATCH",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrf
  },
  body: JSON.stringify({ displayName: "An" })
});
~~~

The server compares `X-CSRF-Token` with the cookie or verifies the signature. An attacker from another origin can make the browser send the cookie automatically, but generally cannot read same-origin cookies/responses to set the matching custom header.

### 5.1. Why Can Naive Double-Submit Be Weak?

A naive variant only checks that the cookie and request parameter have equal values:

~~~text
Cookie: csrf=abc
X-CSRF-Token: abc
~~~

If an attacker can set a cookie on a broad domain (cookie injection/tossing via a weak subdomain, misconfiguration, or another path), they can choose the cookie value and submit the same value in the request. When the server checks equality alone, the token does not prove it was issued by a trusted server or bound to the session.

### 5.2. Signed Double-Submit and Session Binding

A stronger variant uses an HMAC-signed token bound to the current session:

- Generate a random nonce.
- Compute a signature over the session binding and nonce using a server-only secret.
- Package the token in a clearly specified format.
- Set the token in a cookie.
- Client sends the token back in a custom header/body.
- Server verifies the signature, nonce/format, and binding to the current session.

Conceptual example:

~~~text
token = nonce || HMAC(serverSecret, sessionBinding || nonce)
~~~

This is a conceptual representation, not a standard serialization format. Do not concatenate strings ambiguously or substitute an unkeyed hash for HMAC. Use vetted libraries/frameworks and safe signature comparison.

Double-submit cookies must be narrowly scoped. The `__Host-` prefix enforces `Secure`, `Path=/`, and no `Domain` in supporting browsers, reducing the risk of subdomains setting broadly scoped cookies with the same prefix. However, the prefix does not itself verify signatures or session binding.

### 5.3. Choosing a Pattern

| Architectural Condition | Typically Suitable Pattern |
| --- | --- |
| Server-side session store | Synchronizer Token is usually straightforward and clear. |
| SPA requiring cookie + custom header token | Signed/session-bound Double-Submit or same-origin token bootstrap endpoint. |
| No server-side session, yet signing keys and clear token binding exist | Signed Double-Submit may be appropriate. |
| Multiple subdomains with differing trust levels | Avoid broad `Domain` cookies; prefer host-only, session binding, and `Origin` checks. |
| Application already includes framework CSRF middleware | Prefer standard middleware over writing a custom pattern. |

No single pattern is universally best. Choose based on session architecture, threat model, secret management capability, and browser behavior.

## 6. Delivering CSRF Tokens to Forms, AJAX, and SPAs

### 6.1. Traditional HTML Forms

The server renders a hidden input:

~~~html
<form method="post" action="/account/address">
  <input type="hidden" name="_csrf" value="SERVER_GENERATED_TOKEN">
  <input name="street" autocomplete="street-address">
  <button type="submit">Save address</button>
</form>
~~~

The backend verifies the token before updating. For multi-step forms, every page must receive a valid token; when sessions rotate, tokens must be updated or the server must implement a clearly designed transition policy.

### 6.2. Same-Origin AJAX/Fetch

Tokens can be rendered into a meta tag:

~~~html
<meta name="csrf-token" content="SERVER_GENERATED_TOKEN">
~~~

JavaScript reads it and attaches it in a header:

~~~js
const csrf = document
  .querySelector('meta[name="csrf-token"]')
  .getAttribute("content");

await fetch("/api/settings", {
  method: "PATCH",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrf
  },
  body: JSON.stringify({ theme: "dark" })
});
~~~

Never place tokens in URLs. When the server receives the request, middleware validates the session and token before executing business handlers.

### 6.3. SPAs Fetching Tokens from a Bootstrap Endpoint

An SPA can fetch a same-origin endpoint:

~~~js
const tokenResponse = await fetch("/api/csrf-token", {
  credentials: "same-origin",
  cache: "no-store"
});

if (!tokenResponse.ok) {
  throw new Error("Failed to fetch CSRF token");
}

const { csrfToken } = await tokenResponse.json();
~~~

Then keep the token in memory and attach it to every state-changing request:

~~~js
await fetch("/api/profile", {
  method: "PATCH",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ displayName: "An" })
});
~~~

The bootstrap endpoint must verify the session or issue a token bound to an anonymous pre-auth session by design. Never share cached tokens across users; responses should carry `Cache-Control: no-store` where appropriate. Avoid placing tokens in `localStorage` unnecessarily, as XSS can read data stored there.

### 6.4. Custom Headers and Preflight

Custom headers like `X-CSRF-Token` are not CORS-safelisted request headers. When sent cross-origin, they normally trigger a preflight. Standard HTML forms cannot set arbitrary custom headers.

This provides a useful layer in API design, but **must not be treated as the sole defense**:

- If the server enables credentialed CORS for a malicious origin, JavaScript on that origin may be permitted to send custom headers after preflight.
- If XSS exists in a trusted origin, malicious script can read the token and send the header.
- Non-browser clients can craft headers directly; the backend still requires authentication/authorization.
- APIs must still validate method, content type, body, and permissions.

## 7. Token Lifecycle: Generation, Rotation, Expiration, and Revocation

CSRF tokens must follow a lifecycle consistent with the session.

### 7.1. Generating Tokens

- Generate using a CSPRNG or vetted HMAC scheme.
- Bind to the appropriate session or pre-auth session.
- Never use user ID, timestamp, email, session ID, or predictable values.
- Ensure tokens cannot be reused across different sessions.

### 7.2. Rotating Tokens

Consider rotating when:

- The session ID rotates after login.
- The user completes MFA or step-up authentication.
- The session experiences privilege elevation.
- The user changes their password or a major security event occurs.
- The server detects potential token or session compromise.

When rotating, avoid unexpectedly breaking already-open tabs. You can issue the new token via responses or the bootstrap endpoint; the server may honor the previous token during a short transition window if your threat model and implementation permit, but never keep old tokens valid indefinitely.

### 7.3. Expiration and Revocation

When a session expires or is revoked, tokens bound to that session must also become invalid. Never allow an old token to recreate a session or extend a revoked session.

### 7.4. Multiple Tabs and Parallel Requests

Per-session tokens are usually more convenient across multiple tabs. With one-time tokens, you must handle parallel requests, retries, the Back button, and long-lived forms. If the server accepts only a single token already consumed by another tab, valid user actions may fail unexpectedly.

Token lifecycle design must be tested with browser history, multiple tabs, and session rotation.

## 8. Login CSRF and Logout CSRF

CSRF can occur before a user logs in or during logout.

### 8.1. Login CSRF

An attacker can force a victim's browser to log into an account controlled by the attacker. The victim may subsequently enter personal data or payment details into the wrong account.

Mitigations:

- Protect the login endpoint with a pre-auth session CSRF token or an equivalent anti-login-CSRF control.
- Check `Origin`/Fetch Metadata appropriately.
- Do not accept automatic login flows based solely on forms from untrusted origins.
- Rotate the session ID upon successful login.
- Clearly display the currently logged-in account when needed.

### 8.2. Logout CSRF

If `GET /logout` or a tokenless request can log a user out, an external page can navigate the browser to that endpoint. Logout CSRF is generally less severe than financial manipulation, yet it can cause disruption, break workflows, or assist other attack chains.

Use `POST`/`DELETE` per API contract, CSRF tokens, and request source validation; never let `GET` alter session state.

## 9. SameSite, Origin, and Fetch Metadata: Complementary Defenses

CSRF tokens should be paired with other signals, especially in cookie-based applications.

### 9.1. SameSite

Session cookies can be configured as:

~~~http
Set-Cookie: __Host-session=OPAQUE; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `Strict` limits cookies more tightly in same-site contexts, potentially affecting external links and SSO.
- `Lax` typically allows certain safe top-level cross-site navigations; `GET` must never alter state.
- `None; Secure` permits certain cross-site integrations if browser policy allows, requiring stricter CSRF scrutiny.

`SameSite` checks **site**, not origin. A compromised subdomain can be same-site with the main app even while cross-origin. Therefore, `SameSite` is a risk-reduction layer and does not replace tokens in all cases.

### 9.2. Origin Validation

For state-changing requests, the server can validate `Origin` against an exact allowlist:

~~~http
Origin: https://app.example.test
~~~

Compare full scheme, host, and port. Never use `includes("example.test")` or unbounded string suffixes; hosts like `app.example.test.attacker.test` must not pass as `app.example.test`.

The `Origin` header may be absent in some requests/contexts or hold special values. Define an appropriate fallback—often considering a parsed `Referer`—and fail closed on sensitive endpoints if origin verification fails under policy. Do not treat `Origin` as authentication: non-browser clients can set it arbitrarily.

### 9.3. Referer

`Referer` can supply the source URL of a request. When used as a fallback, parse the URL and compare the exact origin rather than raw strings. `Referrer-Policy` can truncate or omit the header, so missing values must be handled explicitly.

Never use `Referer` as proof of identity or business authorization.

### 9.4. Fetch Metadata

Modern browsers can send headers such as:

~~~http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
~~~

`Sec-Fetch-Site` generally indicates the relationship between initiator and target: `same-origin`, `same-site`, `cross-site`, or `none`. Servers can use Fetch Metadata to reject certain cross-site requests to sensitive endpoints, especially unsafe methods.

Conceptual policy example:

- Allow `same-origin` requests.
- For `same-site`, allow only if all subdomains in the threat model are trusted or a valid token is present.
- Reject `cross-site` for state-changing endpoints unless an integration flow is explicitly designed for it.
- Handle `none` and missing headers according to a specific policy rather than blindly blocking everything.

Fetch Metadata is a supplementary layer; older browsers or non-browser clients may omit it. The backend still requires CSRF tokens and authorization aligned with the application model.

## 10. CORS Does Not Replace CSRF Tokens

CORS primarily controls whether cross-origin JavaScript can **read the response**. It does not block all form submissions or cross-origin requests.

For example, an external page can send a form POST with a form content type:

~~~html
<form action="https://app.example.test/account/email" method="post">
  <input name="email" value="attacker@example.test">
  <button>Submit</button>
</form>
~~~

If the endpoint accepts forms and only checks cookies, CSRF can still succeed even when the response cannot be read.

Custom headers may trigger a preflight and prevent plain HTML forms from crafting the exact same request; however, if the server allows the attacking origin via credentialed CORS or XSS exists in an allowed origin, that protection fails.

**Never use CORS configuration as the sole CSRF defense.** You need tokens or a proven anti-CSRF design, `SameSite`, and backend checks.

## 11. CSRF Tokens Do Not Stop XSS

CSRF tokens are designed to prevent cross-origin sites from forging requests when they cannot read valid tokens from the application's origin. However, XSS running inside the trusted origin itself can read tokens from the same-origin DOM or responses and issue tokenized requests.

Example:

~~~js
const token = document
  .querySelector('meta[name="csrf-token"]')
  .content;

await fetch("/api/change-email", {
  method: "POST",
  headers: { "X-CSRF-Token": token },
  body: new URLSearchParams({ email: "attacker@example.test" })
});
~~~

Once malicious script executes in the page, it can use the user's token and session. Therefore, you must:

- Prevent DOM XSS using text sinks and context-appropriate encoding/sanitization.
- Enforce CSP, nonces/hashes, and Trusted Types where suitable.
- Minimize third-party scripts and isolate low-trust widgets.
- Enforce authorization, re-authentication, and transaction confirmation for sensitive actions.

CSRF tokens are not a solution for malicious code executing inside the browser.

## 12. Cases Requiring a Separate Threat Model

### 12.1. APIs Using Only Bearer Tokens in Authorization

If a token is added only by JavaScript to an `Authorization` header and is not automatically sent by the browser, the CSRF model differs from session cookies. External pages cannot read tokens from the application's memory due to SOP, and HTML forms cannot set arbitrary `Authorization` headers.

However:

- XSS can steal tokens or call APIs inside the application's context.
- Overly permissive CORS can let external origins issue requests with headers if they hold a token.
- Tokens stored in `localStorage` are easily read via XSS.
- The backend still requires authentication and authorization.

Do not mechanically apply cookie-based CSRF tokens to every API; assess how credentials are transmitted and whether the browser attaches them automatically.

### 12.2. WebSockets

WebSocket handshakes do not use CORS preflight like `fetch`. If the browser sends cookies when opening a WebSocket, the server must validate `Origin` against an allowlist, authenticate the session, and authorize each channel/message. CSRF tokens or cross-site WebSocket hijacking defenses may be necessary depending on design.

### 12.3. OAuth/OIDC Callbacks

OAuth uses the `state` parameter to bind an authorization response to a client-initiated login request and mitigate login CSRF/response injection. `state` must be unpredictable, bound to the user-agent/session or corresponding transaction, and verified during the callback. PKCE protects the authorization code exchange against certain interception threats; do not omit `state` verification according to the flow and secure OIDC libraries.

Do not confuse OAuth `state` with application-wide CSRF tokens. They serve distinct scopes and lifecycles.

## 13. Common Implementation Mistakes

1. **Static hardcoded tokens:** every user/session shares the same value, which attackers can know in advance.
2. **Predictable tokens:** generated from timestamps, user IDs, or `Math.random()`.
3. **Unbound tokens:** user A's token is accepted inside user B's session.
4. **Frontend-only checks:** attackers bypass JavaScript and send requests directly.
5. **Checking only cookie existence:** cookies are automatic credentials and do not prove request intent.
6. **Putting tokens in query strings or fragments:** tokens leak into history, logs, analytics, or shared links.
7. **Unsigned double-submit equality:** vulnerable if an attacker can inject a cookie on the same domain.
8. **Overly broad credentialed CORS:** malicious origins can read tokens or send requests depending on policy.
9. **Using SameSite in place of all layers:** same-site subdomains and certain navigation flows still require analysis.
10. **Not rotating after login/MFA:** enables session fixation or leaves pre-auth tokens valid.
11. **One-time tokens breaking multi-tab flows:** legitimate requests fail randomly.
12. **State-changing GETs:** exposes CSRF via images, links, prefetching, or navigation.
13. **Unprotected login/logout:** leaves login CSRF or logout CSRF possible.
14. **Trusting tokens despite XSS:** same-origin malicious scripts can read and reuse tokens.
15. **Logging tokens:** exposes tokens in monitoring systems and enables replay within active sessions.

## 14. Exercise A — Synchronizer Token with Forms

Practice in a local/staging application you control. Create a profile update form containing a server-issued hidden token:

~~~html
<form method="post" action="/demo/profile">
  <input type="hidden" name="csrf_token" value="TOKEN_FROM_SERVER">
  <input name="displayName" value="An">
  <button type="submit">Save</button>
</form>
~~~

In DevTools → **Network**:

1. Submit the valid form; observe `csrf_token` in Request Payload/Form Data.
2. Remove the token or alter one character and resubmit in the test environment.
3. The server must reject missing/invalid token requests before updating.
4. Test with a token from another session; the server must also reject it.
5. Verify error responses never disclose expected tokens or session secrets.

**Conclusion:** The token must match the current session, and the backend is the sole authority deciding request validity.

## 15. Exercise B — SPA Custom Header

In a local frontend, fetch a CSRF token from a same-origin bootstrap endpoint:

~~~js
const result = await fetch("/api/csrf-token", {
  cache: "no-store",
  credentials: "same-origin"
});
const { csrfToken } = await result.json();
~~~

Send a state-changing request:

~~~js
await fetch("/api/profile", {
  method: "PATCH",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ displayName: "An" })
});
~~~

Observe:

- The custom header is sent with the request.
- The server rejects missing or invalid tokens.
- The token does not appear in the URL.
- The bootstrap endpoint is not cached across sessions.
- The session ID stays in an appropriate cookie, never moved to body/query.

If the frontend and API have different origins, inspect preflight and the CORS allowlist; never enable credentialed CORS for untrusted origins.

## 16. Exercise C — Testing SameSite and Origin/Fetch Metadata

Use two test sites you control—one target app and one cross-site source page. Test only non-destructive endpoints.

1. Set the demo session cookie with `SameSite=Lax`.
2. From the source page, create a POST form targeting the test endpoint.
3. In Network, check whether the request is sent and whether the cookie is attached.
4. Switch to `SameSite=Strict` and repeat.
5. Inspect request headers `Origin`, `Referer` (if present), and `Sec-Fetch-Site`.
6. Test a server policy rejecting cross-site unsafe requests.
7. Ensure requests missing a token are still rejected even if `Origin`/`SameSite` signals appear valid.

**Conclusion:** Cookie policies and request metadata are supplementary layers; the server must still verify tokens against the session.

## 17. Exercise D — Simulating Multiple Tabs and Rotation

In a test environment:

1. Open two tabs sharing a session and load the tokenized form.
2. Rotate the session or CSRF token in the first tab.
3. Submit the old form in the second tab.
4. Observe whether the application rejects, refreshes the token, or prompts to reload the form per design.
5. Test Back/Forward and concurrent requests to uncover broken token lifecycle handling.

If using one-time tokens, test concurrent requests and retries. If using per-session tokens, verify old tokens are invalidated properly upon session rotation.

## 18. CSRF Token Review Checklist

- [ ] Identify which endpoints alter state; ensure `GET`/`HEAD` perform no sensitive business operations.
- [ ] Identify credentials automatically sent by the browser (cookies, HTTP auth, client certificates) and the CSRF threat model.
- [ ] Use a properly designed/vetted Synchronizer Token or Double-Submit pattern; prefer standard framework middleware.
- [ ] Ensure tokens are unpredictable, generated via CSPRNG or standard HMAC/signing schemes; never use `Math.random`/timestamps.
- [ ] Bind tokens to sessions/pre-auth sessions without sharing across users.
- [ ] Verify tokens on the backend before executing business logic.
- [ ] Never use the session ID as the CSRF token.
- [ ] Never place tokens in URLs, query strings, fragments, logs, or analytics.
- [ ] For double-submit, avoid naive equality; consider signed/session-bound tokens and host-only cookies.
- [ ] Configure session cookies with `Secure`, `HttpOnly`, `SameSite`, and narrow scope.
- [ ] Combine `Origin`/`Referer` and Fetch Metadata per policy; compare exact origins.
- [ ] Never treat CORS or custom headers as the sole protection.
- [ ] Rotate tokens/sessions after login, MFA, step-up, and privilege changes per design.
- [ ] Handle token expiry, logout, revocation, multiple tabs, and Back/Forward navigation.
- [ ] Protect against login CSRF/logout CSRF where appropriate.
- [ ] Prevent XSS; CSRF tokens do not stop same-origin malicious scripts.
- [ ] Valid requests still pass authentication, authorization, ownership, and input validation.
- [ ] Never log secret tokens or cookies.
- [ ] Verify on target browsers using DevTools and server logs.

## 19. Common Misconceptions

| Statement | Assessment | Explanation |
| --- | --- | --- |
| "SOP blocks all cross-site requests." | **False** | Many forms, navigations, and resources can still issue requests. |
| "If the response cannot be read, CSRF cannot happen." | **False** | CSRF often only requires the request to execute. |
| "Session ID and CSRF token are the same thing." | **False** | One identifies the session; the other prevents forged requests. |
| "Tokens only need to be checked in JavaScript." | **False** | The backend must verify before changing state. |
| "Tokens in hidden inputs cannot leak." | **False** | XSS or same-origin scripts can read the DOM. |
| "`HttpOnly` eliminates CSRF." | **False** | Browsers still send `HttpOnly` cookies automatically. |
| "`SameSite` always replaces CSRF tokens." | **False** | Same-site subdomains, login flows, and browser policies must still be accounted for. |
| "CORS is a CSRF defense." | **False** | CORS mainly governs response reading, not blocking all requests. |
| "Double-submit only needs string equality." | **Insufficient** | Cookie injection can defeat naive equality; proper binding/signatures are needed. |
| "One-time tokens are always safer and easier to use." | **False** | They can break multiple tabs, retries, and concurrent requests. |
| "`GET` can modify state if it carries a token." | **False** | Safe methods must not be used for business state changes. |
| "CSRF tokens prevent XSS." | **False** | Same-origin XSS can extract tokens and abuse the session. |
| "OAuth `state` and app CSRF tokens are always interchangeable." | **False** | They have distinct scopes and lifecycles. |

## 20. Summary

A CSRF token proves that a request was generated through an intended application flow in environments where browsers automatically send cookies. With Synchronizer Tokens, the server stores a session-bound token and renders or delivers it to the client. With Double-Submit, the browser returns the token in both a cookie and a body/header; signed/session-bound variants mitigate cookie injection risks.

Three principles to remember:

1. **Tokens must be unpredictable and session-bound:** generate via CSPRNG or standard cryptographic mechanisms, never reuse the session ID, and keep tokens out of URLs and logs.
2. **The backend is the verifier:** validate tokens on every state-changing request; combine `SameSite`, `Origin`/`Referer`, Fetch Metadata, and CORS in their proper roles.
3. **CSRF is not XSS:** malicious scripts running in the same origin can read tokens and act inside the session. Defend against XSS, enforce backend authorization, and require re-authentication for sensitive actions.

When reviewing an endpoint, ask: **which credentials does the browser send automatically, how is the token generated and bound to the session, which requests require a token, which step checks it first, and what happens when a session rotates or is revoked?** Clearly answering these questions protects state-changing actions rather than relying on cookies or seemingly trustworthy headers alone.
