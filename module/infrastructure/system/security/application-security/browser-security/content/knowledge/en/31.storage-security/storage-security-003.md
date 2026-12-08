# Tokens stored in localStorage

> **Chapter:** Storage security  
> **Topic:** Tokens stored in localStorage  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyze security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms. Practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning objectives

After this lesson, you can:

1. Explain the storage scope and security characteristics of `localStorage`.
2. Build a threat model for access tokens and refresh tokens stored in the browser.
3. Compare XSS and CSRF risks across `localStorage`, cookies, and application memory.
4. Choose a token storage location based on SPA, BFF, and product requirements.
5. Design a token lifecycle covering issuance, expiration, refresh, rotation, reuse detection, and logout.
6. Mitigate impact when XSS occurs by limiting token lifetime, permissions, and scope.
7. Test the difference between JavaScript being able to read `localStorage` and not being able to read `HttpOnly` cookies.

## 1. What does localStorage store?

`localStorage` is a Web Storage API that allows JavaScript to store string key/value pairs in the browser. Data is retained across tab reloads and typically persists across multiple browser sessions until deleted by the application or user.

Example:

```js
localStorage.setItem('theme', 'dark');
const theme = localStorage.getItem('theme');
localStorage.removeItem('theme');
```

Storage is partitioned by origin: scheme, hostname, and port. For example, `https://app.example.test` and `http://app.example.test` have different `localStorage` areas; `https://app.example.test:8443` also differs from the default origin. Pages with the same origin can generally access the same storage area, regardless of path.

This means any JavaScript capable of running in the application's origin can read and modify that origin's `localStorage` data. `localStorage` is not an encrypted secret vault and has no attribute equivalent to `HttpOnly`.

### 1.1. Important characteristics

| Characteristic | Security implication |
|---|---|
| Synchronous API | Reads/writes execute synchronously on the main thread; avoid storing large data |
| String values | Objects must be serialized, typically with JSON |
| Persists across reloads | Tokens may remain after closing/reopening tabs or the browser |
| Origin-scoped | Same-origin scripts can access the storage area |
| No HttpOnly | Same-origin JavaScript can read tokens |
| Not sent automatically with requests | Applications usually must attach tokens to headers manually |
| Can be cleared | Users, browser policies, or the application can delete the data |

`localStorage` is suitable for low-sensitivity UI data such as themes or display preferences. When storing bearer tokens, especially long-lived refresh tokens, carefully evaluate the consequences if JavaScript in the origin is compromised.

## 2. Threat model: what needs to be protected?

A bearer token is a credential: anyone possessing the token can use it within the permissions and lifetime accepted by the server. If an access token is stolen, an attacker can send requests as the user without knowing the password.

Assets to protect:

- Access tokens used to call APIs.
- Refresh tokens used to obtain new access tokens.
- Account details and data returned by APIs.
- Action privileges such as payments, email changes, administration, or data deletion.
- Login state and user sessions across tabs/devices.

Adversaries and attack paths:

| Adversary/attack path | Capability | Potential impact |
|---|---|---|
| Stored/reflected/DOM XSS | Execute JavaScript in the application origin | Read tokens in `localStorage`, exfiltrate tokens, or perform actions with the user's privileges |
| Compromised third-party dependency or tag | Third-party code runs in the page or supply chain is compromised | Access data that the page's JavaScript is allowed to read |
| Malicious extension or compromised browser | Can observe/modify page content depending on extension permissions | Steal tokens or act within the session |
| User device infected with malware | Read browser data or control the session | Bypasses the web application's security boundaries |
| CSRF from another website | Trigger requests from the victim's browser | Can exploit credentials automatically sent by the browser, depending on cookies and endpoints |
| Log/URL/analytics leakage | Token accidentally appears in URLs, logs, or telemetry | Token is harvested outside the original storage |

A realistic threat model must determine whether an attacker can execute scripts in the origin or only control another website. These two scenarios create different XSS and CSRF risks.

### 2.1. XSS is the greatest risk for tokens in localStorage

If an attacker can execute JavaScript in the origin, the script can read the token:

```js
const token = localStorage.getItem('access_token');
```

The script can then send the token to an external server or use it to call APIs. The attacker can continue using the token after the XSS payload has disappeared, until the token expires or is revoked.

This is a crucial difference between tokens in `localStorage` and `HttpOnly` cookies: same-origin JavaScript cannot read the value of an `HttpOnly` cookie, whereas it can read `localStorage`.

`HttpOnly` does not prevent XSS from performing actions on behalf of the user. A malicious script can still call `fetch()` to same-origin APIs; the browser attaches matching cookies automatically. Thus, `HttpOnly` cookies reduce the risk of credential theft via JavaScript, but do not make an application with XSS safe.

### 2.2. Tokens do not automatically become harmless when removed from localStorage

If an attacker has already copied a bearer token externally, calling `localStorage.removeItem()` only deletes the copy stored in the current browser. The attacker's copy remains usable if the server has not expired or revoked the token.

Therefore, responding to suspected token compromise requires server-side steps: revoking the refresh token/session, revoking tokens via supported mechanisms, or waiting for short-lived access tokens to expire. Clearing storage is part of client-side logout, not a system-wide credential revocation mechanism.

## 3. XSS and CSRF: what does localStorage change?

A frequently cited reason for storing access tokens in `localStorage` is that the browser does not automatically send it with every request. The application must actively read the token and attach it to the `Authorization` header.

Example:

```js
const token = localStorage.getItem('access_token');

const response = await fetch('/api/profile', {
  headers: {
    Authorization: 'Bearer ' + token,
  },
});
```

Another website cannot simply make the browser automatically attach the application origin's `localStorage` value to cross-site requests. Therefore, traditional CSRF relying on automatically sent credentials (especially cookies) is generally harder to apply to bearer tokens that are only manually attached from `localStorage`.

In return, however, any JavaScript running in the origin can read the token. This is a trade-off:

| Authentication method | XSS reads credential | Browser sends credential automatically | CSRF risk |
|---|---|---|---|
| Bearer token in localStorage | Yes | No; application attaches header manually | Lower for traditional CSRF, but XSS can steal the token |
| HttpOnly session cookie | Not directly readable by JavaScript | Yes, per cookie rules | Requires CSRF defense design |
| Token in memory only | Same-origin script can still access if it obtains a reference or controls code | No | Generally lower for traditional CSRF |
| BFF + HttpOnly session cookie | Session cookie not directly readable | Yes | BFF requires CSRF defense |

### 3.1. When using localStorage

- Requests only carry the token when application code explicitly attaches `Authorization`.
- A form or image from another website cannot read the application origin's `localStorage`.
- CORS prevents another website from reading responses unless permitted by the server, though CORS is not a mechanism to prevent all CSRF requests.
- If XSS runs in the application, the script can read the token and send requests with the `Authorization` header.

### 3.2. When using cookies

The browser can automatically attach matching cookies to requests to a website. This behavior is necessary for session cookies, yet also creates a CSRF surface.

Commonly combined defenses:

- `SameSite=Lax` or `SameSite=Strict` depending on product flows; do not treat this as the sole defense for every scenario.
- Session-bound CSRF tokens for state-changing operations.
- Server-side validation of `Origin` and, when appropriate, `Referer`.
- Never using GET for state-changing operations.
- Restricting credentialed CORS origins; CORS does not replace CSRF tokens.

### 3.3. XSS can bypass many CSRF defenses

If an attacker already executes script in a valid origin, the script can read CSRF tokens from the DOM or fetch tokens from an endpoint, then send same-origin requests. Therefore, CSRF defenses do not replace XSS prevention.

Context-aware output encoding, HTML sanitization when rich text is needed, strict CSP, and Trusted Types help reduce XSS likelihood. Fix injection sinks and untrusted data sources at the root; do not rely merely on which storage holds the token.

## 4. Where should access tokens and refresh tokens be stored?

Access tokens and refresh tokens have different lifetimes, privileges, and sensitivity levels:

- **Access token:** sent to APIs to access resources; should have a short lifetime and minimal scope/audience.
- **Refresh token:** used to request new access tokens; typically valid longer and can maintain a login session. If exposed, an attacker can obtain new access tokens repeatedly.
- **ID token:** part of OpenID Connect, carrying user authentication claims for the client. Do not use an ID token in place of an access token to call APIs.

Do not apply the same storage rule uniformly across all token types.

### 4.1. Comparing options

| Location | Advantages | Limitations/risks | Suitable use cases |
|---|---|---|---|
| localStorage | Easy to implement, persists across reloads, shared across same-origin tabs | Readable by same-origin JavaScript; tokens persist long-term if not deleted | Consider only when the XSS threat model is well understood and no better architectural option exists |
| sessionStorage | Bound to tab/page session and usually cleared on tab close | Still readable by same-origin JavaScript; does not eliminate XSS | Temporary per-tab data, not an XSS-proof vault |
| JavaScript memory | Does not automatically persist across reloads; reduces credential lifetime on browser disk | Active XSS can still use the token; reload requires re-authentication/refresh | SPAs holding short-lived access tokens at runtime |
| HttpOnly; Secure; SameSite cookie | Unreadable by JavaScript; browser manages cookie transmission | Automatically sent so CSRF defense is needed; requires domain/path/SameSite configuration | Session cookies or refresh tokens in an appropriate architecture |
| BFF session | Browser only holds a session cookie; access/refresh tokens stay on the backend | Requires operating a backend and server-side session management | Web applications needing to minimize token exposure to JavaScript |

`sessionStorage` and memory can reduce token persistence after tab close/reload, but do not create a security boundary against XSS. Malicious scripts running in the same origin can still read storage or drive requests within the current session.

### 4.2. Prefer BFF when architecture allows

With the Backend for Frontend (BFF) model:

1. The browser logs in through the application backend.
2. The backend keeps access tokens and refresh tokens server-side.
3. The browser receives a session cookie with `HttpOnly`, `Secure`, `SameSite`, and appropriate scope.
4. JavaScript calls the BFF API using the session; the BFF calls resource servers with the access token.
5. The BFF performs refresh/rotation on the server and manages logout/revocation.

This model reduces putting OAuth tokens into the JavaScript runtime and `localStorage`. Session cookies still require CSRF defense, backend authorization, and XSS prevention.

### 4.3. If an SPA must use bearer tokens

If the application is a public client running entirely in the browser without a BFF:

- Use OAuth 2.0 Authorization Code Flow with PKCE; avoid Implicit Flow for new applications.
- Never embed a client secret in JavaScript.
- Prefer keeping short-lived access tokens in memory if the product flow allows.
- Limit or avoid storing long-lived refresh tokens in `localStorage`.
- If the identity provider supports refresh tokens for public clients, check rotation, reuse detection, and appropriate sender-constrained token policies.
- Limit token scope, audience, and lifetime.
- Do not treat encrypting a token with a key inside the same JavaScript bundle as XSS protection; an attacker can steal the key or invoke the decryption function.

## 5. Token lifecycle: from issuance to revocation

Storage is only one part of security. Tokens need a predictable lifecycle enforced by the server.

### 5.1. Token issuance

When issuing an access token, the server should constrain:

- `iss`: valid issuer.
- `aud`: intended resource server.
- `exp`: expiration timestamp.
- `nbf` if used: timestamp when the token becomes valid.
- `scope` or permissions: only required operations.
- `sub`: authenticated subject.

The resource server must verify the signature or token validation mechanism, issuer, audience, expiration, and permissions. The client cannot verify a token itself and treat that as the final authorization decision.

### 5.2. Short-lived access tokens

Short-lived access tokens limit the window during which an attacker can use a stolen token copy. The exact lifetime depends on risk level, login experience, and the system's revocation capabilities.

No single TTL fits every product. Consider:

- API sensitivity.
- Refresh and revocation capabilities.
- Latency between requests.
- Clock skew between client and server.
- Impact when users are offline or devices sleep.

Expired tokens must be rejected by the resource server, not merely checked by a UI timer.

### 5.3. Refresh token rotation

When a refresh token is used, the authorization server issues a new token and invalidates the old token. The server tracks a token family or equivalent state to detect reuse of old tokens.

Conceptual flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Authorization Server
    participant R as Resource Server
    B->>R: API request with access token A1
    R-->>B: 401 token expired
    B->>A: Refresh token R1
    A->>A: Check R1 and token family
    A->>A: Invalidate R1, issue R2
    A-->>B: Access token A2 + refresh token R2
    B->>R: Retry request with A2
```

If the server detects that an old refresh token was reused after rotation, that may indicate the token was copied. The response policy is typically to revoke the token family or related session, require re-authentication, and log a security event.

Rotation must handle race conditions: multiple concurrent requests may try to refresh the same token simultaneously. The client should use a single-flight mechanism so only one refresh runs at a time, while other requests await the result. The server must still safely handle duplicate requests or network retries.

### 5.4. Revocation and logout

Client-side logout typically needs to:

1. Clear the access token and session data from storage/runtime.
2. Send a logout/revocation request to the server if the architecture supports it.
3. Clear or expire session/refresh cookies server-side.
4. Cancel pending requests and sensitive data in UI memory.
5. Synchronize logout state across tabs without broadcasting tokens.

If the access token is a self-contained JWT and the resource server only verifies the signature and `exp`, the token may remain valid until expiration unless the system maintains a denylist, token version, or introspection/revocation mechanism. Revoking a refresh token prevents issuing new access tokens but does not necessarily invalidate already issued access tokens.

Therefore, short-lived access tokens and refresh tokens with rotation/revocation complement each other.

### 5.5. Synchronizing logout across tabs

Applications can broadcast logout status notifications using `BroadcastChannel` or the `storage` event. Only transmit events like logout; never transmit access/refresh tokens:

```js
const channel = new BroadcastChannel('auth-events');

function logoutLocally() {
  localStorage.removeItem('access_token');
  channel.postMessage({ type: 'LOGOUT' });
}

channel.addEventListener('message', (event) => {
  if (event.data?.type === 'LOGOUT') {
    clearInMemorySession();
    showSignedOutState();
  }
});
```

This is only UI synchronization across same-origin tabs. The server must still perform revocation/session invalidation; other tabs may not be open or may miss the message.

## 6. Mitigations when still storing tokens in localStorage

No `localStorage` configuration prevents same-origin JavaScript from reading a token. If you decide to accept this model, reduce the probability of XSS and reduce the value of an exposed token.

### 6.1. Reduce XSS likelihood

- Encode output appropriately for HTML text, attribute, URL, JavaScript, and CSS contexts.
- Use `textContent` for text; avoid passing untrusted input to `innerHTML`.
- If rich text is required, use a maintained sanitizer configured with a minimal allowlist.
- Enable a strict CSP with nonces/hashes; avoid `unsafe-inline` and `unsafe-eval` whenever possible.
- Use Trusted Types to control DOM injection sinks in supporting browsers.
- Inventory dependencies, tag managers, and third-party scripts; load only genuinely needed sources.
- Validate messages from iframes by origin, source, and schema before processing.

### 6.2. Reduce token value if stolen

- Give access tokens a short TTL aligned with the risk profile.
- Use minimal scope and audience; do not use administrative-privilege tokens for every feature.
- Enforce rotation, reuse detection, and revocation on refresh tokens.
- Avoid storing long-lived refresh tokens in `localStorage` if avoidable.
- Require re-authentication or step-up authentication for sensitive actions.
- Support per-device or account-wide session revocation during an incident.
- Monitor anomalies server-side without logging plaintext tokens.

### 6.3. Protect tokens in code and operations

- Do not place tokens in query strings, URL fragments, filenames, or routes.
- Do not write tokens to the console, exceptions, analytics, crash reports, or telemetry.
- Do not send tokens over `postMessage` to unverified origins.
- Send bearer tokens only over HTTPS.
- Do not use tokens as HTML content or insert them into the DOM.
- Do not serialize tokens into SSR HTML, source maps, or public config files.
- Restrict access to repositories/build artifacts and audit CI/CD logs.
- Clear tokens from storage on logout, account switch, or session invalidation.

Encrypting a token before writing it to `localStorage` does not provide reliable protection if the decryption key also resides in JavaScript or same-origin storage. XSS can invoke the same code or steal the key. Client-side encryption is only useful when the key lies outside the attacker's reach, which is usually not true for scripts running in the same page.

## 7. Minimal token management example

If the application still uses `localStorage` for access tokens, centralize operations into one module for easier review and replacement. The example below illustrates only the API; it does not make `localStorage` safe against XSS.

```js
const ACCESS_TOKEN_KEY = 'access_token';

export function saveAccessToken(token) {
  if (typeof token !== 'string' || token.length === 0) {
    throw new TypeError('Invalid access token');
  }
  localStorage.setItem(ACCESS_TOKEN_KEY, token);
}

export function readAccessToken() {
  return localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function clearAccessToken() {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
}

export async function apiFetch(url, options = {}) {
  const token = readAccessToken();
  const headers = new Headers(options.headers || {});

  if (token) {
    headers.set('Authorization', 'Bearer ' + token);
  }

  return fetch(url, {
    ...options,
    headers,
    credentials: 'omit',
  });
}
```

Points to review:

- Call `apiFetch` only with controlled API URLs; never send tokens to arbitrary URLs.
- `credentials: 'omit'` explicitly states bearer requests do not need cookies. If an API has separate cookie needs, design that request separately and apply CSRF defenses.
- Do not retry infinitely on `401`. Refresh flows need single-flight execution, bounded retries, and logout handling.
- A centralized module does not stop same-origin malicious scripts from calling `localStorage` directly; it only keeps application code consistent and easier to refactor.
- Check response, status, and network errors; do not treat token presence in storage as proof that the session is still valid.

## 8. Hands-on lab: localStorage token and HttpOnly cookie

This local lab uses built-in Node.js with no external libraries. The goal is to observe three behaviors using **dummy credentials with no access to any real system**:

1. JavaScript can read the demo access token in `localStorage`.
2. JavaScript cannot read the `HttpOnly` session cookie.
3. Same-origin JavaScript can still send requests; the browser attaches matching cookies automatically.

The “Simulate XSS script” button simply runs illustrative JavaScript already present in the page. The lab does not exploit vulnerabilities or send data externally.

### Step 1 — Create `storage-token-lab.cjs`

```js
const http = require('node:http');

const ACCESS_TOKEN = 'demo-access-token-not-a-real-credential';
const SESSION_ID = 'demo-session-not-a-real-session';
const COOKIE_NAME = 'lab_session';

const html = String.raw`<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Storage token lab</title>
</head>
<body>
  <h1>Token storage lab</h1>
  <p>Only use dummy credentials in a local environment.</p>
  <button id="read-storage" type="button">Read localStorage</button>
  <button id="read-cookie" type="button">Read document.cookie</button>
  <button id="bearer-request" type="button">Call API with Bearer token</button>
  <button id="cookie-request" type="button">Call API with HttpOnly cookie</button>
  <button id="simulate-xss" type="button">Simulate XSS script</button>
  <button id="logout" type="button">Logout</button>
  <pre id="output"></pre>
  <script>
    const TOKEN_KEY = 'lab_access_token';
    const output = document.querySelector('#output');

    if (!localStorage.getItem(TOKEN_KEY)) {
      localStorage.setItem(TOKEN_KEY, 'demo-access-token-not-a-real-credential');
    }

    function log(message) {
      output.textContent += message + '\n';
    }

    async function callApi(path, options = {}) {
      const response = await fetch(path, {
        ...options,
        cache: 'no-store'
      });
      const body = await response.json();
      log(path + ' -> ' + response.status + ': ' + JSON.stringify(body));
    }

    document.querySelector('#read-storage').addEventListener('click', () => {
      log('localStorage token: ' + localStorage.getItem(TOKEN_KEY));
    });

    document.querySelector('#read-cookie').addEventListener('click', () => {
      log('document.cookie: ' + (document.cookie || '(empty)'));
      log('HttpOnly cookie does not appear in document.cookie.');
    });

    document.querySelector('#bearer-request').addEventListener('click', () => {
      const token = localStorage.getItem(TOKEN_KEY);
      return callApi('/api/bearer', {
        headers: { Authorization: 'Bearer ' + token }
      });
    });

    document.querySelector('#cookie-request').addEventListener('click', () => {
      return callApi('/api/cookie', {
        credentials: 'same-origin'
      });
    });

    document.querySelector('#simulate-xss').addEventListener('click', async () => {
      const stolen = localStorage.getItem(TOKEN_KEY);
      log('Same-origin script read localStorage: ' + stolen);
      log('Script cannot read HttpOnly cookie via document.cookie.');
      log('Script can still call same-origin API; browser sends cookie automatically.');
      await callApi('/api/cookie-action', {
        method: 'POST',
        credentials: 'same-origin'
      });
    });

    document.querySelector('#logout').addEventListener('click', async () => {
      await callApi('/logout', { method: 'POST' });
      localStorage.removeItem(TOKEN_KEY);
      log('Removed demo token from localStorage.');
    });
  </script>
</body>
</html>`;

function sendJson(res, status, data, extraHeaders = {}) {
  res.writeHead(status, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
    ...extraHeaders,
  });
  res.end(JSON.stringify(data));
}

function hasSession(req) {
  const cookies = (req.headers.cookie || '').split(';');
  return cookies.some((part) => {
    const [name, ...value] = part.trim().split('=');
    return name === COOKIE_NAME && value.join('=') === SESSION_ID;
  });
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');

  if (req.method === 'GET' && url.pathname === '/') {
    const headers = {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
    };
    if (!hasSession(req)) {
      // Lab runs HTTP on localhost, so Secure is omitted on the demo cookie.
      // Production must use HTTPS and include the Secure attribute.
      headers['Set-Cookie'] =
        COOKIE_NAME + '=' + SESSION_ID +
        '; Path=/; HttpOnly; SameSite=Strict';
    }
    res.writeHead(200, headers);
    return res.end(html);
  }

  if (req.method === 'GET' && url.pathname === '/api/bearer') {
    const expected = 'Bearer ' + ACCESS_TOKEN;
    if (req.headers.authorization !== expected) {
      return sendJson(res, 401, { ok: false, reason: 'missing_or_invalid_bearer' });
    }
    return sendJson(res, 200, { ok: true, auth: 'bearer_header' });
  }

  if (req.method === 'GET' && url.pathname === '/api/cookie') {
    if (!hasSession(req)) {
      return sendJson(res, 401, { ok: false, reason: 'missing_session_cookie' });
    }
    return sendJson(res, 200, { ok: true, auth: 'http_only_cookie' });
  }

  if (req.method === 'POST' && url.pathname === '/api/cookie-action') {
    if (!hasSession(req)) {
      return sendJson(res, 401, { ok: false, reason: 'missing_session_cookie' });
    }
    return sendJson(res, 200, {
      ok: true,
      message: 'Same-origin script made an authenticated request',
    });
  }

  if (req.method === 'POST' && url.pathname === '/logout') {
    return sendJson(res, 200, { ok: true, loggedOut: true }, {
      'Set-Cookie':
        COOKIE_NAME + '=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0',
    });
  }

  res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
  res.end('Not found');
});

server.listen(3000, 'localhost', () => {
  console.log('Open http://localhost:3000');
});
```

### Step 2 — Run the lab

```sh
node storage-token-lab.cjs
```

Open `http://localhost:3000` in your browser. If port 3000 is already in use, change the port in `server.listen()` and open the new URL.

The lab uses an `HttpOnly; SameSite=Strict` cookie for illustration. Because the server runs over local HTTP, the example omits `Secure` to avoid cookie-handling differences across browsers; production must use HTTPS and set `Secure`.

### Step 3 — Compare credential readability

1. Click **Read localStorage**: the page displays the dummy access token.
2. Click **Read document.cookie**: the session cookie does not appear because it has `HttpOnly`.
3. Click **Call API with Bearer token**: JavaScript reads `localStorage` and manually sets the `Authorization` header; the server accepts the demo token.
4. Click **Call API with HttpOnly cookie**: JavaScript does not read the cookie, but the browser sends the cookie with the same-origin request; the server accepts the demo session.

### Step 4 — Simulate XSS impact

Click **Simulate XSS script**. The lab demonstrates that a same-origin script can read the `localStorage` token. The script cannot read the `HttpOnly` cookie, yet can still send a request to `/api/cookie-action`; the browser attaches the cookie automatically.

This result illustrates two boundaries:

- `HttpOnly` reduces the risk of attackers stealing the cookie value via JavaScript.
- `HttpOnly` does not stop XSS scripts from performing actions with the privileges of the current session.

### Step 5 — Logout

Click **Logout**:

- The server returns an expired cookie.
- JavaScript removes the demo access token from `localStorage`.
- Call both APIs again to observe that neither credential is valid in the lab anymore.

The lab uses a fixed session for demonstration and therefore lacks a database, token rotation, or production session management. Do not reuse this demo authentication code in real applications.

## 9. Test matrix and operational scenarios

| Scenario | Expected result | What to verify |
|---|---|---|
| Reload page while token is in localStorage | Token remains | This is persistence behavior, not proof the session is still valid |
| Same-origin script reads storage | Token is readable | Confirms XSS can expose bearer credentials |
| JavaScript reads HttpOnly cookie | Cookie value is unreadable | Inspect `document.cookie`, while still testing same-origin requests |
| Same-origin request uses cookie | Browser sends matching cookie automatically | Cookie flags and server session validation |
| Another website triggers request with cookie | Cookie may be restricted by SameSite and browser rules | Test CSRF tokens, `Origin`/`Referer`, and endpoints |
| Expired token | API rejects token | Server verifies `exp`; client handles `401` with bounded logic |
| Refresh token used twice after rotation | Server detects reuse per token-family policy | Revoke family/session and require re-authentication |
| Logout on one tab | Other tabs transition to signed-out state | Do not broadcast tokens over `BroadcastChannel`/storage events |
| Clearing localStorage after token was copied | External copy can still work | Server-side revocation or waiting for access token expiration is needed |
| API receives token with wrong audience/scope | Server rejects | Authorization must be enforced at the resource server |

### 9.1. Handling concurrent refresh

An SPA may send multiple requests when the access token expires. If every request refreshes the same refresh token concurrently, rotation can cause subsequent requests to present the old token and trigger reuse detection.

Client design should:

- Have only one refresh operation running at a time (single-flight).
- Have other requests await the refresh result rather than sending separate refresh tokens.
- Retry the original request at most once after a successful refresh.
- If refresh fails or is revoked, clear local state and require re-login.
- Do not automatically retry non-idempotent requests unless the API has an idempotency mechanism.

The server needs a policy for handling network retries and reuse detection so legitimate retries are not mistaken for token theft, while preventing old refresh tokens from remaining usable indefinitely.

### 9.2. Responding to suspected token compromise

1. Revoke the associated refresh token or session on the server.
2. If supported by the system, revoke access tokens or increment the token/session version.
3. Force re-authentication on the affected device; consider logging out all sessions if risk is widespread.
4. Remove the token client-side, without treating this as the sole revocation step.
5. Investigate the XSS source, dependency, log, or leak channel; patch the root cause.
6. Audit server logs by subject, token ID, or session ID designed for lookup without logging plaintext bearer tokens.

## 10. Decision and implementation checklist

Before choosing `localStorage` for tokens:

- [ ] Identified whether the token is an access token, refresh token, or ID token.
- [ ] Assessed XSS likelihood and third-party scripts/dependencies in the origin.
- [ ] Compared BFF/session cookies against tokens in the browser.
- [ ] Avoided storing long-lived refresh tokens in `localStorage` when a better alternative exists.
- [ ] Access tokens have minimal TTL, scope, and audience.
- [ ] Authorization server implements refresh rotation, reuse detection, and appropriate revocation.
- [ ] Client handles concurrent refreshes and bounded retries.
- [ ] Tokens do not appear in URLs, logs, analytics, console, or error reports.
- [ ] Bearer requests are sent only over HTTPS and to controlled API origins.
- [ ] XSS defenses include output encoding, sanitizers, CSP, and Trusted Types where appropriate.
- [ ] If cookies are used, `SameSite` and server-side CSRF defenses are in place.
- [ ] Logout clears client state and revokes sessions/refresh credentials server-side.
- [ ] Tabs synchronize logout without transmitting tokens.
- [ ] Incident response procedures exist for token compromise and periodic testing is performed.

## 11. Self-check questions

**1.** Why is `localStorage` unsuitable for keeping secrets safe against XSS?  
**Answer:** JavaScript running in the same origin can read and modify `localStorage`; the API has no `HttpOnly` mechanism.

**2.** Why are bearer tokens in `localStorage` generally less vulnerable to traditional CSRF than cookies?  
**Answer:** The browser does not automatically attach `localStorage` to requests; the application must read the token and explicitly set the `Authorization` header.

**3.** Does storing tokens in `localStorage` prevent XSS?  
**Answer:** No. Same-origin XSS can read the token or use it to call APIs.

**4.** What does an `HttpOnly` cookie protect against?  
**Answer:** Prevents JavaScript from directly reading the cookie value; the browser can still send the cookie in matching requests.

**5.** What can XSS still do even when a session cookie is `HttpOnly`?  
**Answer:** The script can still call same-origin APIs and the browser automatically attaches the cookie, enabling the attacker to act within the current session.

**6.** Why are refresh tokens more sensitive than access tokens?  
**Answer:** Refresh tokens generally last longer and can mint new access tokens, extending session usability.

**7.** What problem does refresh token rotation solve?  
**Answer:** Each refresh issues a new token and invalidates the old one; reuse of an old token can signal that the credential was copied.

**8.** Does clearing `localStorage` revoke a token copy an attacker has already taken?  
**Answer:** No. The copy remains usable until the server expires or revokes the token.

**9.** Does CORS replace CSRF tokens?  
**Answer:** No. CORS primarily controls whether scripts can read cross-origin responses; CSRF defense must control credentialed requests and state-changing actions.

**10.** What risk does a BFF architecture reduce?  
**Answer:** Access/refresh tokens are kept on the backend rather than exposed in JavaScript storage; the browser only holds an `HttpOnly` session cookie and still requires CSRF defenses.

## Summary

Tokens in `localStorage` are easy to implement and are not automatically attached to requests by the browser, reducing part of the traditional CSRF surface. In exchange, any JavaScript running in the origin can read the token; XSS can steal bearer credentials and continue using them outside the browser. Prefer a BFF with `HttpOnly`, `Secure`, `SameSite` session cookies when architecture allows; if an SPA must use tokens, keep short-lived access tokens in memory where suitable, limit persistent refresh tokens, enforce rotation/reuse detection/revocation, and minimize scope. Regardless of which storage is chosen, XSS prevention, server-side authorization checks, and CSRF defenses matched to how credentials are transmitted remain essential.
