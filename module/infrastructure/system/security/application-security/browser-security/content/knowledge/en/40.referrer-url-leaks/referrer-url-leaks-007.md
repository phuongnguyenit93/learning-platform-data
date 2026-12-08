# Fragments Containing Tokens

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish URL fragments from paths and queries, and explain why fragments are not sent in normal HTTP requests.
- Understand how JavaScript reads fragments and where tokens in fragments can still leak.
- Analyze the risks of access tokens or verification codes returned in fragments, especially with the legacy OAuth Implicit Flow.
- Choose Authorization Code Flow with PKCE or Backend for Frontend (BFF) for modern browser applications.
- Clean fragments after processing without confusing that operation with revoking an exposed token.
- Test token leaks across browser history, same-origin scripts, analytics, redirects, and cross-window messages.

## 1. What Is a URL Fragment?

A URL can include scheme, authority, path, query, and fragment:

```text
https://app.example.com/callback?state=abc123#access_token=eyJ...&token_type=Bearer
\________________________/ \____________/ \________________________________________/
          origin                 query                    fragment
```

The fragment is the part beginning with `#`. Browsers typically use it to locate a position within a document, drive internal navigation, or pass state to JavaScript in a Single-Page Application (SPA).

Examples:

```text
https://docs.example.com/guide#install
https://app.example.com/#/settings/profile
https://app.example.com/callback#access_token=...
```

In the first example, `#install` can scroll the user to the element with ID `install`. In the second example, the application may use the fragment as a route for a hash-based router. The third example illustrates an older pattern for returning tokens once used in the OAuth Implicit Flow.

The key security point is that fragments behave differently from query strings. When a browser sends an HTTP request to load a document, the fragment part is not sent to the server in the request target. For example, navigating to:

```text
https://app.example.com/callback#access_token=secret-value
```

typically produces the request:

```http
GET /callback HTTP/1.1
Host: app.example.com
```

The server receiving the request does not see `#access_token=secret-value`. However, once the document loads, JavaScript in the page can read the fragment via `window.location.hash` or `window.location.href`. Thus, fragments are not a safe storage area for secrets.

## 2. How Do Fragments Differ from Query Strings?

| Characteristic | Query string | Fragment |
| --- | --- | --- |
| Starting character | `?` | `#` |
| Sent in normal HTTP requests | Yes | No |
| Server receives via request URL | Readable from request target | Fragment not received in request target |
| Read by JavaScript in the page | `location.search` or `URLSearchParams` | `location.hash` or `URL` API |
| Appears in address bar/history | Yes | Yes |
| Readable by same-origin scripts | Yes | Yes |
| Collectible by analytics or device extensions | Yes | Yes |
| Appears in `Referer` header | Query may appear depending on Referrer-Policy | Fragment is not sent in `Referer` |

Fragments keep values out of the initial HTTP request, but do not stop page JavaScript from reading them. An application can accidentally log `location.href` or `location.hash` into analytics, client-side logs, or error-tracking tools. Browser extensions with permission to read pages can also access the open URL.

Both queries and fragments can appear in browser history, or be copied or screenshotted by users. If a URL containing a token is forwarded via email, chat, or support tickets, recipients can use the token while it remains valid.

## 3. Why Were Tokens Once Placed in Fragments?

In the legacy OAuth 2.0 Implicit Flow, the authorization server could return an access token in the fragment of the redirect URI. For example:

```text
https://spa.example.com/callback#access_token=AT_VALUE&token_type=Bearer&expires_in=3600&state=RANDOM_STATE
```

The idea at the time was that the browser would navigate to the SPA and load the callback page without sending the access token in the HTTP request to the web server. The SPA's JavaScript would read the fragment and use the access token to call APIs.

Example of reading a fragment the legacy way:

```js
const params = new URLSearchParams(window.location.hash.slice(1));
const accessToken = params.get("access_token");
const state = params.get("state");
```

This approach avoided exposing the token in the web server's access logs on the initial callback load. However, the token still appeared in the browser-side URL and could be read by scripts running on the callback page. An analytics script, compromised dependency, or XSS could steal and exfiltrate the token.

Implicit Flow is no longer recommended for new applications. OAuth 2.0 Security Best Current Practice advises avoiding response types that return access tokens directly in the authorization response; browser applications should use Authorization Code Flow with PKCE. PKCE binds the authorization code to the initiated transaction, while the code has a short lifetime and is exchanged once at the token endpoint.

Do not continue placing access tokens in fragments simply because the server cannot see fragments. That is a trade-off that reduces one type of server log while leaving tokens directly accessible to JavaScript and client-side URLs.

## 4. Where Tokens in Fragments Can Leak

### 4.1. Same-Origin JavaScript and XSS

Any script running in the callback page's origin can read:

```js
window.location.hash
window.location.href
new URL(window.location.href).hash
```

This includes application scripts, embedded third-party libraries, tag managers, and malicious code executed via XSS. `HttpOnly` cookies do not protect fragments because fragments are not cookies; JavaScript can still read them.

If the callback page loads many scripts before processing the token, any compromised script can grab the token. Therefore, callback pages must be minimal, avoid unnecessary analytics and widgets, enforce a strict CSP, and defend against XSS.

### 4.2. Browser History and the Address Bar

Fragments can remain in the displayed URL and history entries. Users can open history, copy the URL, share the tab, or take screenshots. Some user support utilities and extensions can collect URLs.

Cleaning the fragment with `history.replaceState()` after handling removes the token from the current URL and replaces the current history entry. However, this operation cannot guarantee deleting copies recorded earlier, does not revoke the token, and does not prevent already-executed scripts from reading the token prior to cleanup.

### 4.3. Analytics, Error Tracking, and Client-Side Logging

Some SDKs automatically collect the page URL, route, query, or fragment. Code like the following can expose tokens:

```js
analytics.track("page_view", {
  url: window.location.href
});

console.log("Callback URL:", window.location.href);
```

Even when an SDK does not automatically collect fragments, the application may send the full URL in events or error reports. Do not send `location.href`, `location.hash`, authorization codes, or raw tokens into analytics, console logs, telemetry, or error reports.

### 4.4. Redirects and Cross-Window Passing

Applications may pass fragments to popups, iframes, or other pages via URLs, `postMessage`, or navigation mechanisms. Passing tokens to the wrong origin or an unverified window can expose them.

Never use `postMessage(message, "*")` to send tokens. If authentication results truly must be passed between a popup and its opener, use an exact `targetOrigin`, verify `event.origin`, `event.source`, `state`, and the message schema. Prefer passing a short-lived authorization code or a completion signal rather than access/refresh tokens.

### 4.5. Third-Party Scripts and Resources

Fragments are omitted from the `Referer` header, yet that does not make third-party scripts safe. Scripts running inside the document can read `location.hash` directly. A widget loaded from a CDN that executes inside the same page can hold JavaScript privileges equivalent to the application's own code.

On callback pages with tokens in fragments, avoid loading unnecessary scripts, tracking images, pixels, iframes, or widgets. Use CSP to restrict script sources, bearing in mind that legitimate scripts from permitted sources can still read fragments.

## 5. Fragments and Referrer-Policy

Under browser URL/referrer rules, fragments are excluded from HTTP request URLs and do not appear in the `Referer` header. Given a source page:

```text
https://app.example.com/callback#access_token=secret
```

When this page loads an image from `https://cdn.example.net/logo.png`, the request may include `Referer` according to policy, but the referrer value will not contain `#access_token=secret`.

`Referrer-Policy: no-referrer` remains useful to avoid sharing even the callback's origin/path, though it is not the primary defense for tokens in fragments. It does not prevent same-origin scripts from reading the token, browser history from retaining the URL, or analytics from explicitly sending the fragment.

For callback pages, you can configure:

```http
Referrer-Policy: no-referrer
Cache-Control: no-store
```

At the same time, load no third-party resources before processing the callback and never write tokens to logs. `Cache-Control: no-store` prevents storing the response in HTTP caches per policy, but does not remove the URL from history or JavaScript memory.

## 6. Modern OAuth: Authorization Code Flow with PKCE

For SPAs, the recommended flow is Authorization Code Flow with PKCE. The authorization server returns an authorization code to the redirect URI, typically in the query string, rather than returning an access token directly in the fragment.

High-level flow:

1. The application generates `state`, `nonce` (when using OIDC), `code_verifier`, and `code_challenge` using a cryptographic random generator.
2. The application redirects to the authorization endpoint with `response_type=code`, `state`, `redirect_uri`, and `code_challenge`.
3. The user authenticates and grants consent at the authorization server.
4. The authorization server redirects back to the callback with the authorization code and `state`.
5. The application checks `state` to confirm the callback belongs to the pending transaction.
6. The client or BFF sends the code along with `code_verifier` to the token endpoint.
7. The authorization server verifies PKCE, unused code status, redirect URI, and other bindings before issuing tokens.
8. The application establishes a session or holds the access token per the chosen architecture.

```mermaid
sequenceDiagram
  participant B as Browser / SPA
  participant AS as Authorization server
  participant API as Resource API
  B->>B: Generate state and PKCE verifier/challenge
  B->>AS: Authorization request (response_type=code)
  AS->>AS: Authenticate user
  AS-->>B: Redirect ?code=...&state=...
  B->>B: Verify state
  B->>AS: Token request + code_verifier
  AS->>AS: Verify PKCE and code
  AS-->>B: Access token (and refresh token if issued)
  B->>API: Authorization: Bearer access token
  API-->>B: Authorized response
```

Authorization codes in queries still require protection. Callbacks should process the code early, avoid loading third-party resources, use `Referrer-Policy: no-referrer`, avoid logging URLs to analytics, and transition to a clean URL upon completion. PKCE protects the code from being intercepted and exchanged by another client; it does not replace `state`, redirect URI validation, XSS protection, or safe token handling.

### 6.1. SPA Public Clients

An SPA is a public client because its JavaScript is delivered to the browser and cannot hold a client secret. When using Authorization Code Flow with PKCE, an SPA needs to:

- Use a maintained OIDC/OAuth library rather than implementing the protocol manually.
- Generate verifiers/challenges and state with a cryptographic random generator.
- Verify state at the callback and nonce when validating OIDC ID Tokens.
- Exchange the code at the token endpoint according to the IdP's CORS policy.
- Never embed client secrets in the bundle.
- Keep access tokens in memory when appropriate; carefully evaluate any persistent storage mechanism.
- Avoid storing long-lived refresh tokens in `localStorage` without a matching threat model and safeguards.

### 6.2. Backend for Frontend (BFF)

With a BFF, the browser receives an application session cookie; the BFF processes the authorization code and keeps access/refresh tokens server-side. The browser does not need to read OAuth tokens. Session cookies should carry `Secure`, `HttpOnly`, and appropriate `SameSite` attributes, and BFF endpoints require CSRF protection.

A BFF reduces JavaScript's ability to directly steal access/refresh tokens, yet XSS can still invoke BFF APIs using the user's session. Thus CSP, Trusted Types, output encoding, CSRF protection, and server-side authorization remain necessary.

## 7. Reading Fragments in Legacy Applications

If you must maintain a legacy application that receives tokens in fragments, limit the scope and lifetime of the token. Do not add a global parser across every page; only the callback route should be permitted to handle it, and it should do so as early as possible.

Example parser with a field allowlist:

```js
function readLegacyCallbackFragment(fragment = window.location.hash) {
  const raw = fragment.startsWith("#")
    ? fragment.slice(1)
    : fragment;

  const params = new URLSearchParams(raw);
  const allowed = new Set([
    "access_token",
    "token_type",
    "expires_in",
    "state",
    "error",
    "error_description"
  ]);

  for (const key of params.keys()) {
    if (!allowed.has(key)) {
      throw new Error("Unexpected callback parameter.");
    }
    if (params.getAll(key).length > 1) {
      throw new Error("Duplicate callback parameter.");
    }
  }

  return {
    accessToken: params.get("access_token"),
    tokenType: params.get("token_type"),
    expiresIn: params.get("expires_in"),
    state: params.get("state"),
    error: params.get("error")
  };
}
```

This is only parsing, not token verification. The application must compare `state` against the pending login transaction, handle errors, validate the token per API/IdP mechanisms, and enforce permissions, audience, scope, and expiration. Resource servers must still verify access tokens. Do not trust client-parsed claims without signature/issuer/audience verification by an authoritative component.

If a callback can receive duplicate parameters with the same name, establish an explicit policy rejecting duplicate fields instead of silently picking the first or last value. Never insert untrusted `error_description` into `innerHTML` or render it directly without encoding.

## 8. Cleaning Fragments After Processing

When the callback page starts, capture the fragment into an in-memory variable and immediately replace the current URL. Then parse and verify the captured value:

```js
const rawFragment = window.location.hash;

// Replace the current history entry without creating a new entry.
history.replaceState(
  history.state,
  document.title,
  window.location.pathname + window.location.search
);

const callback = readLegacyCallbackFragment(rawFragment);
validateCallbackState(callback.state);
continueLegacyTokenHandling(callback);
```

This example keeps the query string in the URL. If the query also contains an authorization code or sensitive data, clean the query as part of the callback flow once the code is handled. Do not retain unnecessary parameters.

Key points:

- Call cleanup early, before loading analytics or unnecessary scripts.
- Use `replaceState()` to replace the current entry; assigning `location.hash = ""` can create an extra history entry depending on navigation.
- `replaceState()` changes only the current history entry and cannot erase copies already collected by scripts, extensions, telemetry, or other systems.
- Cleanup does not revoke tokens. If token exposure is suspected, revoke or terminate the grant/session as supported by the system.
- If a router uses fragments for routing, do not wipe the route blindly. Transition to a clean route once the callback completes and ensure the router does not treat tokens as normal routes.

In new applications, it is better not to receive access tokens in fragments at all. Cleanup is an exposure-reduction measure for legacy systems, not a justification to keep token-in-fragment designs.

## 9. `postMessage`, Popups, and Fragments

Some applications open a login popup and use `postMessage` to notify the main window. Do not pass access/refresh tokens via messages if you can pass a short-lived authorization code or simply notify that the callback finished so the opener can verify state itself.

Example receiver checking origin and source:

```js
const expectedOrigin = "https://auth.example.com";
const authPopup = window.open(authUrl, "auth", "popup,width=500,height=650");

window.addEventListener("message", (event) => {
  if (event.origin !== expectedOrigin) return;
  if (event.source !== authPopup) return;
  if (!event.data || event.data.type !== "authorization-complete") return;

  validateTransactionState(event.data.state);
  finishAuthorizationFromServer();
});
```

This example passes only a completion notice and transaction state, not tokens. In production implementations, verify that the popup has not been navigated/replaced, handle timeouts/closed popups, verify state against the stored transaction, and use an exact `targetOrigin` on the sender side. `event.origin` must match scheme, host, and port exactly.

Do not trust `postMessage` simply because a message comes from a window whose URL resembles an IdP. Verify both `event.source` and origin, and verify the transaction on the server or client per the protocol.

## 10. Security Headers and Callback Page Design

Callback pages are particularly sensitive because they can temporarily hold authorization codes or tokens. Minimize the code running on the page and enforce strict policies.

Example response:

```http
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'none'; script-src 'nonce-abc123BASE64=='; connect-src 'self' https://id.example.com; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'
```

This is an illustrative configuration; the nonce value in the header must be randomly generated per response and match the `nonce` attribute on permitted scripts. Tailor `script-src` and `connect-src` to the callback implementation; prefer nonces/hashes for required scripts. Do not add analytics, ads, or widgets just to track page views on callbacks. If the callback must render inside an iframe, evaluate `frame-ancestors` and clickjacking separately rather than dropping the directive indiscriminately.

Callback pages should:

- Load only the JavaScript necessary to verify the transaction and forward the result.
- Load no third-party scripts or send full URLs to analytics.
- Never write fragments, codes, access tokens, refresh tokens, or ID tokens to console/logs.
- Never store tokens in `localStorage` merely to persist state across reloads.
- Transition users to a clean URL once the callback completes.
- Handle errors with generic messages without reflecting untrusted content into HTML.

## 11. What to Do If a Token in a Fragment Has Leaked

If there is evidence a token was written to analytics, error trackers, logs, or sent to third parties, treat the token as compromised. Clearing the fragment from the address bar does not invalidate the old token.

Response procedure should include:

1. Identify the exposed credential type: access token, refresh token, authorization code, or non-credential data.
2. Identify the issuer, client, audience, scope, user/session, and issuance time.
3. Revoke related refresh tokens/token families or sessions via the authorization server/BFF if possible.
4. For issued access tokens, determine how long they remain valid. If resource servers verify JWTs offline, tokens may remain usable until `exp` unless denylisting/introspection or additional revocation mechanisms exist.
5. If needed, terminate the user session, require re-authentication, and review actions performed using the exposed token.
6. Delete or restrict access to logs/analytics containing the token; apply organizational data-handling and retention procedures.
7. Fix the callback to stop issuing tokens in fragments, eliminate URL-recording sources, and retest.

Never include real tokens in tickets or incident reports. Use transaction IDs, timestamps, token fingerprints hashed per internal procedures, or non-reusable identifiers for investigation.

## 12. Testing Fragment Token Leaks

Create a lab callback with a fake token, such as `demo-token-not-valid`, and two test origins. Never use real credentials.

1. Open the callback URL with a synthetic fragment and inspect the document request in Network. Confirm the fragment does not appear in the request target sent to the server.
2. Read `location.hash` in the Console to confirm same-origin JavaScript can see the fragment.
3. Load a cross-origin resource and inspect `Referer`. Confirm the fragment is not in the header.
4. Add a test analytics event logging `location.href`; observe how the fragment can be sent via application payloads.
5. Call `history.replaceState()` to clean the fragment and inspect the address bar/current history entry.
6. Check whether callback scripts run before cleanup and remove unnecessary scripts.
7. Test `postMessage` from a fake origin and confirm the receiver rejects the message.
8. Set up a simulated Authorization Code + PKCE callback; compare authorization codes in queries with access tokens in fragments in terms of where each can be observed.
9. Verify CSP, `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, and logs/analytics after the callback completes.

In DevTools, the Network panel shows that HTTP requests do not carry fragments; the Console shows JavaScript can read fragments; Application/History or the address bar shows URLs can still remain in the browser. These three views distinguish "not sent to the server in the initial request" from "cannot leak."

## 13. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking fragments aren't sent to the server so tokens are safe | Same-origin scripts, XSS, analytics, or extensions can still read tokens. | Do not issue access/refresh tokens in fragments; use Authorization Code + PKCE. |
| Using OAuth Implicit Flow for new SPAs | Access tokens appear directly in browser-side URLs and JavaScript. | Use Authorization Code Flow with PKCE. |
| Assuming Referrer-Policy hides fragments from everything | The policy controls only the referrer header, not JavaScript reading `location.hash`. | Minimize callback scripts, do not log URLs, and do not place tokens in fragments. |
| Clearing the fragment with `replaceState()` and assuming the token is revoked | The token may already have been copied and remain valid. | Revoke tokens/sessions if exposed; URL cleanup reduces only further exposure. |
| Logging `location.href` to analytics | Fragments containing tokens can be sent to analytics systems. | Strip queries/fragments from telemetry and use a field allowlist. |
| Passing tokens via `postMessage` with target `*` | Another window can receive credentials. | Use an exact target origin, verify source/origin, and avoid passing tokens. |
| Loading many third-party scripts on callbacks | Scripts can read the fragment before the app handles it. | Minimize callback, enforce strict CSP, and load no third-party scripts. |
| Believing access tokens are revoked alongside refresh tokens | Already-issued access tokens may stay valid until `exp`. | Check resource server revocation mechanisms and token lifetimes. |

## 14. Practice Exercise

Build two demo callbacks: a legacy callback receiving a synthetic fragment and a callback using Authorization Code + PKCE in a sandbox environment.

1. Create the legacy callback URL with `#access_token=demo-token-not-valid`.
2. Observe the initial request, `location.hash`, `document.referrer`, and the Network panel.
3. Create a simulated analytics script collecting `location.href`, then remove fragment transmission from the event.
4. Apply `Referrer-Policy: no-referrer`, a minimal CSP, and `Cache-Control: no-store` to the callback.
5. Handle the simulated state, call `history.replaceState()`, and confirm the URL is clean after the callback.
6. Use a popup/`postMessage` to send a tokenless completion signal; test messages from unauthorized origins.
7. Set up Authorization Code Flow + PKCE against a sandbox IdP and verify state, code verifier, and redirect URI.
8. Compare what appears in browser history, server logs, analytics, and Network between the two flows.
9. Write an incident response procedure for when an access token or refresh token has been collected from a fragment.

You have completed the practice exercise when you can explain why fragments do not appear in HTTP requests yet can still be collected by JavaScript and client-side systems, distinguish the legacy Implicit flow from Code + PKCE, and demonstrate that the callback no longer records or forwards credentials outside the design.
