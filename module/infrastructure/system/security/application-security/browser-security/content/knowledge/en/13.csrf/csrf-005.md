# Synchronizer Token

The **Synchronizer token pattern** is a **Cross-Site Request Forgery (CSRF)** defense mechanism designed for web applications that maintain server-side session state. The server generates an unpredictable token, binds it to the authenticated session, and sends the token to legitimate pages. When the browser sends a state-changing request, the application must return the token; the server compares the received token against the token bound to the session before performing the action.

The core idea is that the browser can automatically attach session cookies to requests, whereas another website generally cannot read the secret token embedded in the target application's page due to the Same-Origin Policy. Thus, an external site may induce the browser to send a request with cookies, yet lacks a valid token to pass CSRF verification.

This lesson belongs to the **CSRF** chapter of the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). It connects tokens to boundaries across browsers, origins, cookies, and web applications; distinguishes CSRF from XSS, CORS, and authentication; and demonstrates generating, transmitting, verifying, and rotating tokens in practice.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why automatically sent session cookies can introduce CSRF vulnerabilities.
2. Describe the Synchronizer Token Pattern workflow from token generation to request verification.
3. Generate tokens using a CSPRNG, bind tokens to sessions, and manage token lifecycles.
4. Choose secure token transport via hidden form fields or custom request headers.
5. Handle requests with missing, invalid, expired, or mismatched-session tokens.
6. Distinguish synchronizer tokens from double-submit cookies, `SameSite`, CORS, and authentication.
7. Recognize the limitations of CSRF tokens when an application suffers from XSS or token leakage.
8. Implement token verification using Node.js and test both valid and invalid behavior.

## 2. How Does CSRF Arise?

An HTTP request does not inherently prove that the user intentionally wants to perform an action. If the browser holds a login cookie for `bank.example.com`, the browser can automatically attach that cookie when sending requests to that domain whenever the cookie and request context satisfy policy.

A malicious website can construct an auto-submitting form targeting a data-modifying endpoint:

```html
<!-- Illustrates a forged request; do not use against real accounts. -->
<form action="https://bank.example.com/profile/email" method="POST">
  <input type="hidden" name="email" value="attacker@example.net">
  <button type="submit">Continue</button>
</form>
<script>
  document.forms[0].submit();
</script>
```

If the server checks only the session cookie without verifying that the request came from a legitimate flow, the operation can execute within the victim's session.

### 2.1. CSRF Flow Without a Token

```mermaid
sequenceDiagram
    actor V as Victim
    participant B as Browser
    participant M as Malicious Website
    participant A as Trusted App
    V->>B: Log in to app.example.com
    B->>A: POST /login
    A-->>B: Set-Cookie: session=...
    V->>B: Open malicious page
    B->>M: GET /attack
    M-->>B: HTML containing form POST to app
    B->>A: POST /profile/email + session cookie
    A->>A: Only checks session cookie
    A-->>B: Updates email
```

The malicious website does not necessarily need to read the response. Simply having the browser send the request with the cookie and the server execute the action is enough to cause impact.

This diagram assumes the session cookie **is permitted to be sent in that request context**. For instance, the cookie might use `SameSite=None; Secure`, the request might come from a same-site yet cross-origin subdomain, or legacy compatibility behavior/configurations might apply. With `SameSite=Lax`, cross-site form POSTs normally do not carry cookies in modern browsers. `SameSite` reduces risk, yet does not replace full-flow CSRF evaluation and server-side tokens.

### 2.2. Why Is CORS Insufficient to Prevent CSRF?

**CORS primarily governs whether JavaScript in another origin can read the response.** It is not a mechanism for blocking every request. HTML forms and certain simple requests can be sent without requiring a CORS preflight. Therefore:

- The absence of `Access-Control-Allow-Origin` does not prove the server never received the request.
- Being unable to read a response does not mean the request caused no side effects.
- A CORS allowlist does not replace CSRF tokens, authentication, or authorization.

A CSRF token supplies proof that the request carries a token issued through a legitimate application flow.

## 3. How Does the Synchronizer Token Pattern Work?

The server generates a random token and stores it in the server-side session. When rendering a page or serving data to the frontend, the server sends the token to the browser. Forms or JavaScript send the token back in state-changing requests. The server verifies the token before processing.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant A as Application server
    participant S as Session store
    U->>B: Open form page
    B->>A: GET /transfer
    A->>S: Look up session and CSRF token
    S-->>A: Session + token
    A-->>B: HTML containing hidden CSRF token
    U->>B: Fill out and submit form
    B->>A: POST /transfer + session cookie + token
    A->>S: Look up token bound to session
    S-->>A: Expected token
    A->>A: Compare token
    alt Valid token
        A->>A: Authorize and process transaction
        A-->>B: 200 OK
    else Missing or invalid token
        A-->>B: 403 Forbidden
    end
```

### Key Steps

1. **Create session:** the user holds a valid session; if unauthenticated pages also require protection, the application can create a pre-auth session.
2. **Generate token:** the server uses a CSPRNG to generate an unpredictable value, never derived from user ID or timestamp.
3. **Bind token:** store the token in the corresponding session, never accepting a token merely because its format looks right.
4. **Deliver token:** embed the token in an HTML form, a same-origin JSON response, or an appropriate bootstrap mechanism.
5. **Submit token:** the browser sends the token alongside the state-changing request, typically via a hidden field or custom header.
6. **Verify:** the server retrieves the expected token from the session and compares it with the submitted token.
7. **Decide:** only a valid token proceeds to authorization, validation, and business logic; missing/invalid tokens are rejected before any side effects.

### 3.1. Tokens Are Not Session IDs

| Value | Purpose | Typical Storage |
| --- | --- | --- |
| Session ID | Points to the authenticated session; typically a bearer credential | Browser cookie; server-side session record |
| Synchronizer CSRF token | Proves the request carries a token issued by the app for the session | Server-side session and client-side form/page/JS |
| User ID | Identifies the user | Session/database or server data |
| Access token | Grants API access by scope/audience | Depending on architecture, cookie or `Authorization` header |

A CSRF token is not used to log in, does not replace a session ID, and does not grant resource access on its own. The server must still authenticate the user and check authorization for every action.

## 4. Generating Tokens Securely

Tokens must be unpredictable so external websites cannot forge valid ones. Use a **cryptographically secure pseudorandom number generator (CSPRNG)**.

Node.js example:

```js
import { randomBytes } from 'node:crypto';

const csrfToken = randomBytes(32).toString('base64url');
```

32 random bytes yield up to 256 bits of entropy when the OS entropy source functions properly. Base64url tokens are easy to place in HTML forms and HTTP headers. String length alone does not prove randomness; never use `Math.random()`, timestamps, sequence numbers, emails, or user IDs to construct tokens.

### 4.1. Binding the Token to the Session

In the Synchronizer Token Pattern, the server stores the expected token in the session:

```js
session.csrfToken = randomBytes(32).toString('base64url');
```

When a request arrives, the server:

1. Retrieves the session from the verified cookie.
2. Retrieves the expected token from the session record.
3. Extracts the token submitted in the form field or custom header.
4. Rejects the request if missing, malformed, or mismatched.

Tokens must be generated and stored in a state region that external sites cannot arbitrarily read. Never use a global token shared across all users or a static token hardcoded in a JavaScript bundle.

### 4.2. Per-Session Tokens vs. Per-Request Tokens

| Token Type | How It Works | Trade-offs |
| --- | --- | --- |
| Per-session | One token used throughout the session or until rotation | Easy to implement, supports multiple tabs and the Back button; token has a longer lifetime |
| Per-request | A fresh token per form/request | Reduces reuse window in some scenarios; prone to breaking multiple tabs, the Back button, retries, and concurrent requests |

Most applications use per-session tokens or tokens scoped to an appropriate window/flow. If using per-request tokens, design explicit synchronization and retry handling; do not simply rotate the token after every request and break other open tabs.

### 4.3. Comparing Tokens

Tokens received from clients must be compared against the server's expected value. For fixed-length tokens, a constant-time comparison function can reduce execution-time side-channel leakage. Before comparing, validate format and maximum length to avoid processing oversized inputs.

Node.js example:

```js
import { timingSafeEqual } from 'node:crypto';

function safeTokenEquals(expected, supplied) {
  if (typeof expected !== 'string' || typeof supplied !== 'string') return false;
  const a = Buffer.from(expected, 'utf8');
  const b = Buffer.from(supplied, 'utf8');
  if (a.length !== b.length) return false;
  return timingSafeEqual(a, b);
}
```

Constant-time comparison is an additional defense layer; it does not replace CSPRNGs, session binding, length checks, HTTPS, or protecting tokens from leakage.

## 5. Delivering the Synchronizer Token to the Browser

The token must be delivered in a way that external websites cannot easily read under browser policies. Two common approaches exist:

### 5.1. Hidden Field in an HTML Form

The server renders:

```html
<form method="POST" action="/profile/email">
  <input type="hidden" name="_csrf" value="RANDOM_TOKEN_FROM_SERVER">
  <label>
    New email
    <input type="email" name="email" required>
  </label>
  <button type="submit">Save</button>
</form>
```

The server reads `_csrf` from the body and compares it to the session's token. Template engines must escape the token value properly for HTML attribute context. Never concatenate tokens into HTML unsafely.

### 5.2. Custom Header for SPA/Fetch

The server can provide the token in HTML bootstrap data or a same-origin JSON endpoint. JavaScript holds the token in page memory and sends it via a header:

```js
await fetch('/api/profile/email', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': csrfToken,
  },
  body: JSON.stringify({ email: 'new@example.com' }),
});
```

A custom header does not guarantee safety on its own. The server must verify the token; never reflect CORS for every origin or let untrusted origins read the token-issuing endpoint.

### 5.3. Never Put Tokens in URLs

Avoid:

```text
POST /transfer?csrf=secret-token
GET  /account?csrf=secret-token
```

URLs can appear in browser history, access logs, proxy logs, analytics, screenshots, and `Referer` headers. Send tokens in the body or custom headers over HTTPS; never write raw tokens to logs.

### 5.4. Do Not Use a Cookie as the Only Place Storing a Synchronizer Token

The Synchronizer Token Pattern relies on the server holding a token in the session and the client actively returning it in a form or header. If you merely put a token in a cookie for the browser to auto-send with requests, external websites can also cause the browser to send that cookie; that design resembles the double-submit cookie pattern and carries different security assumptions.

If cookies are used to transport tokens, distinguish the pattern clearly and design against cookie injection. Do not call an automatically sent cookie a synchronizer token simply because it is named `csrf`.

## 6. Server-Side Token Verification

The server must verify the token before executing any side effects. Recommended processing flow:

1. Validate HTTP method and route.
2. Verify the session cookie and session status.
3. Determine whether the request requires CSRF protection (typically all state-changing methods).
4. Extract the token from the designated location (form body or header).
5. Compare the token against the value bound to the session.
6. If missing or invalid, return an error and stop before running business logic.
7. If valid, proceed to authorization, input validation, business processing, and safe logging.

Pseudocode example:

```js
async function updateEmail(request, response) {
  const session = await requireAuthenticatedSession(request);
  const suppliedToken = request.headers['x-csrf-token'];

  if (!safeTokenEquals(session.csrfToken, suppliedToken)) {
    return sendJson(response, 403, { error: 'Invalid CSRF token' });
  }

  await requirePermission(session.userId, 'profile:update');
  const input = await parseAndValidateBody(request);
  await changeEmail(session.userId, input.email);
  return sendJson(response, 200, { updated: true });
}
```

This is an illustrative model. Applications must validate content type, body size, method, session expiry, authorization, and the new-email verification workflow. A valid token does not imply valid input data or permission to perform any action.

### 6.1. Fail-Closed Rejection

Requests should be rejected in the following cases:

- No valid session when the endpoint requires login.
- Missing CSRF token on a protected request.
- Malformed, oversized, or mismatched token.
- Token belonging to a different session.
- Expired or revoked session.
- Request using a method unsupported by the endpoint.

Never bypass CSRF validation automatically because a token is missing, a cookie is absent, or the browser sent unexpected headers. For endpoints that do not use cookie authentication and do not rely on browser auto-attached credentials, evaluate a separate threat model rather than toggling checks by guesswork.

`GET`, `HEAD`, and resource-loading requests must preserve HTTP safe semantics: no business state changes. If a `GET` endpoint performs deletions, fund transfers, or email changes, it opens a CSRF surface even if all POST forms are protected.

### 6.2. Error Responses

Servers typically return `403 Forbidden` for missing or invalid CSRF tokens:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/json
Cache-Control: no-store

{"error":"Invalid CSRF token"}
```

Never return the expected token or sensitive session details in error responses. Log CSRF failures with request ID, route, and necessary source metadata, without logging raw tokens or session cookies.

## 7. Token Lifecycle: Session, Login, and Logout

Tokens must follow the session lifecycle:

| Event | Recommended Action |
| --- | --- |
| Pre-auth session created | May generate a token to protect the login form if required by the threat model |
| Login succeeded | Rotate session ID; generate/rotate a CSRF token bound to the new session |
| MFA or privilege elevation completed | Consider rotating the token along with the session when trust level changes |
| Token expired or session timed out | Reject the old token; require reloading a legitimate flow/form |
| Logout | Revoke the session and token; clear cookies with the exact matching scope |
| Password changed or sessions revoked | Revoke sessions per policy; tokens from old sessions are no longer valid |

### 7.1. Login CSRF

CSRF can also target the **login form**. An attacker tries to log the victim's browser into an account controlled by the attacker. The victim might then inadvertently submit personal data or payment details into the attacker's account.

Protect the login flow with a token bound to a pre-auth session, `Origin`/Fetch Metadata validation, and appropriate controls. Upon successful login, the server must rotate both the session ID and token; never upgrade a pre-auth session directly into an authenticated session while keeping the same ID.

### 7.2. Multiple Tabs and the Back Button

With per-session tokens, multiple tabs can share the same token until the session or token rotates. When a token rotates, older open pages may submit the invalidated token and receive `403`. The UI should offer a way to reload the form or fetch a new token via a same-origin flow, while avoiding blindly auto-retrying state-changing operations when it is uncertain whether the prior request succeeded.

## 8. Synchronizer Token, SameSite, Origin, and CORS

These mechanisms complement one another while addressing different parts of the problem:

| Mechanism | What It Controls | Limitation |
| --- | --- | --- |
| Synchronizer token | Whether the request carries a token issued by the app for the session | Same-origin XSS can read the token and send requests |
| SameSite cookie | When the browser sends cookies based on site context | Same-site subdomains may still be classified as same-site; does not replace all CSRF defenses |
| Origin / Referer validation | Origin of browser-initiated requests | Must handle missing/environment-specific headers; not general client authentication |
| Fetch Metadata | Request context such as `Sec-Fetch-Site`, `Sec-Fetch-Mode` | Does not replace tokens; non-browser clients can forge headers |
| CORS | Cross-origin JavaScript permission to read responses and certain preflights | Does not block all requests; not authorization |
| Authorization | Whether the user is permitted to act on the resource | Does not prove the user intentionally initiated the request |

A common cookie configuration:

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Combining this with CSRF tokens and `Origin`/Fetch Metadata checks builds layered defense. However, never rely on a single header or a single cookie attribute alone.

## 9. How Do Synchronizer Tokens Differ from Double-Submit Cookies?

Both patterns are often grouped under "CSRF tokens," yet they differ in storage and verification:

| Criterion | Synchronizer Token | Double-Submit Cookie |
| --- | --- | --- |
| Expected token | Stored in the server-side session | Sent via a cookie and another request channel |
| Server stores token state? | Yes, bound to the session | Basic pattern does not require storing the token in session |
| Client returns | Hidden form field or custom header | Auto-sent cookie + body/header containing token |
| Security conditions | Secret, unpredictable, bound to the right session | Must prevent cookie injection; signed/session-bound variants improve reliability |
| Best suited for | Apps already maintaining server-side sessions | Stateless architectures or avoiding server-side token storage |

In basic double-submit, the server compares the cookie token against the header/body token. If an attacker can set a cookie with the same name via a subdomain or injection vector, simple equality can be defeated. Signed double-submit tokens bound to the session or a server-side secret mitigate this risk.

Do not blur the two patterns ambiguously. If the application already has a session store, synchronizer tokens are typically straightforward: the server stores the token in the session, the client sends it back, and the server compares.

## 10. XSS Can Bypass CSRF Tokens

CSRF tokens protect against **cross-origin** websites that cannot read the application's valid tokens. However, if an attacker executes JavaScript via XSS inside the application's own origin, that script can:

- Read tokens from the DOM or JSON responses served by the application.
- Send `fetch` requests with custom headers or form fields containing the token.
- Perform actions inside the user's session.

Therefore, CSRF tokens **are not an XSS defense**. You must simultaneously:

1. Use `textContent` or safe template encoding instead of `innerHTML` for untrusted data.
2. Sanitize HTML contextually whenever rich-text content must be rendered.
3. Configure CSP to restrict script sources and inline scripts; consider nonces/hashes.
4. Use Trusted Types to constrain dangerous DOM sinks in supporting browsers.
5. Protect cookies with appropriate `HttpOnly`, `Secure`, and `SameSite` flags.
6. Enforce server-side authorization for every operation.

`HttpOnly` prevents JavaScript from reading the session cookie directly, but does not prevent XSS from reading a CSRF token rendered in the page or abusing the active session.

## 11. Hands-On Lab: Synchronizer Token Pattern with Node.js

This lab uses **Node.js 18 or newer** with no external packages. The server uses an in-memory session store, demo cookies, and an HTML form. The login endpoint simulates successful authentication; this is a learning environment, **not a production authentication system**.

### 11.1. Create the Server

Create `csrf-demo.mjs` in a dedicated practice directory:

```js
import { createServer } from 'node:http';
import { randomBytes, createHash, timingSafeEqual } from 'node:crypto';

const sessions = new Map();
const COOKIE = 'demo_session';

function digest(value) {
  return createHash('sha256').update(value).digest('hex');
}

function readCookie(req, name) {
  const header = req.headers.cookie || '';
  for (const part of header.split(';')) {
    const index = part.indexOf('=');
    if (index < 0) continue;
    if (part.slice(0, index).trim() === name) {
      return part.slice(index + 1).trim();
    }
  }
  return null;
}

function safeEqual(expected, supplied) {
  if (typeof expected !== 'string' || typeof supplied !== 'string') return false;
  if (supplied.length > 200) return false;
  const a = Buffer.from(expected, 'utf8');
  const b = Buffer.from(supplied, 'utf8');
  return a.length === b.length && timingSafeEqual(a, b);
}

function createSession(userId) {
  const sessionId = randomBytes(32).toString('base64url');
  const csrfToken = randomBytes(32).toString('base64url');
  sessions.set(digest(sessionId), { userId, csrfToken });
  return { sessionId, csrfToken };
}

function getSession(req) {
  const id = readCookie(req, COOKIE);
  if (!id || !/^[A-Za-z0-9_-]{43}$/.test(id)) return null;
  return sessions.get(digest(id)) || null;
}

function setCookie(res, value) {
  // HTTP localhost demo: production must use HTTPS and Secure.
  res.setHeader('Set-Cookie',
    COOKIE + '=' + value + '; Path=/; HttpOnly; SameSite=Lax; Max-Age=1800');
}

function clearCookie(res) {
  res.setHeader('Set-Cookie',
    COOKIE + '=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0');
}

function send(res, status, type, body) {
  res.writeHead(status, {
    'Content-Type': type,
    'Cache-Control': 'no-store',
  });
  res.end(body);
}

function sendJson(res, status, data) {
  send(res, status, 'application/json; charset=utf-8', JSON.stringify(data));
}

function parseForm(req) {
  return new Promise((resolve, reject) => {
    let body = '';
    let tooLarge = false;
    req.on('data', chunk => {
      if (tooLarge) return;
      body += chunk.toString('utf8');
      if (Buffer.byteLength(body, 'utf8') > 16_384) {
        tooLarge = true;
        body = '';
      }
    });
    req.on('end', () => {
      if (tooLarge) {
        reject(new Error('Body too large'));
        return;
      }
      resolve(new URLSearchParams(body));
    });
    req.on('error', reject);
  });
}

const html = (token) => `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Synchronizer token demo</title></head>
<body>
  <h1>Change email with synchronizer token</h1>
  <p>Demo session: demo-user-1</p>
  <form method="POST" action="/change-email">
    <input type="hidden" name="_csrf" value="${token}">
    <label>New email <input type="email" name="email" required></label>
    <button type="submit">Update email</button>
  </form>
  <p><a href="/form">Reload form/token</a></p>
</body>
</html>`;

createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');

  if (req.method === 'POST' && url.pathname === '/login') {
    // DEMO ONLY: simulates successful authentication.
    const oldId = readCookie(req, COOKIE);
    if (oldId) sessions.delete(digest(oldId));
    const created = createSession('demo-user-1');
    setCookie(res, created.sessionId);
    sendJson(res, 200, { loggedIn: true, next: '/form' });
    return;
  }

  if (req.method === 'GET' && url.pathname === '/form') {
    const session = getSession(req);
    if (!session) {
      send(res, 401, 'text/plain; charset=utf-8', 'Please login first');
      return;
    }
    send(res, 200, 'text/html; charset=utf-8', html(session.csrfToken));
    return;
  }

  if (req.method === 'POST' && url.pathname === '/change-email') {
    const session = getSession(req);
    if (!session) {
      sendJson(res, 401, { error: 'Unauthenticated' });
      return;
    }

    let form;
    try {
      form = await parseForm(req);
    } catch {
      sendJson(res, 400, { error: 'Invalid form body' });
      return;
    }

    const suppliedToken = form.get('_csrf');
    if (!safeEqual(session.csrfToken, suppliedToken)) {
      sendJson(res, 403, { error: 'Invalid CSRF token' });
      return;
    }

    const email = form.get('email') || '';
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      sendJson(res, 400, { error: 'Invalid email' });
      return;
    }

    // DEMO ONLY: logs the action instead of updating a real account.
    console.log('Email change accepted for demo user:', email);
    sendJson(res, 200, { updated: true, email });
    return;
  }

  if (req.method === 'POST' && url.pathname === '/logout') {
    const id = readCookie(req, COOKIE);
    if (id) sessions.delete(digest(id));
    clearCookie(res);
    sendJson(res, 200, { loggedOut: true });
    return;
  }

  if (req.method === 'GET' && url.pathname === '/') {
    send(res, 200, 'text/html; charset=utf-8', `
      <!doctype html><html lang="en"><meta charset="utf-8">
      <h1>CSRF demo</h1>
      <button id="login">Simulate login</button>
      <a href="/form">Open form</a>
      <script>
        document.querySelector('#login').onclick = async () => {
          const response = await fetch('/login', { method: 'POST' });
          const result = await response.json();
          location.href = result.next;
        };
      </script></html>`);
    return;
  }

  sendJson(res, 404, { error: 'Not found' });
}).listen(3000, () => console.log('Open http://localhost:3000'));
```

### 11.2. Run and Verify the Valid Flow

Run:

```bash
node csrf-demo.mjs
```

Open `http://localhost:3000`:

1. Click **Simulate login** so the server generates a new session ID and CSRF token.
2. The page redirects to `/form`; the server renders the hidden `_csrf` field.
3. Enter a demo email and submit the form.
4. The server retrieves the session from the cookie, extracts the form token, and compares them.
5. If valid, the server returns JSON `200` and logs the demo action.

In DevTools → Network, inspect the `POST /change-email` request:

- Request Headers include the session `Cookie`.
- Form Data includes `_csrf` and `email`.
- Response is `200` when the token is valid.

The cookie is `HttpOnly`, so JavaScript cannot directly read the session ID; the token is rendered in the form for the browser to submit back.

### 11.3. Test Missing or Invalid Tokens

Open Console on the same origin after logging in and test:

```js
const response = await fetch('/change-email', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/x-www-form-urlencoded',
  },
  body: new URLSearchParams({
    email: 'attacker@example.net',
    _csrf: 'wrong-token',
  }),
});
console.log(response.status, await response.json());
```

Expected result is **403 Forbidden**. The server does not record any email change. Omitting the `_csrf` field must also be rejected.

### 11.4. Test Tokenless Requests from Another Origin

A form on another site can attempt to send a POST to `http://localhost:3000/change-email`. If the cookie is sent according to browser policy, the server still locates the session, yet rejects with `403` due to the missing valid token.

To test locally, create an HTML page on another port and submit a form to the demo endpoint. Never test against endpoints holding real data or sessions. Observe Network and server logs to distinguish:

- The browser can send the POST form.
- The cookie may be attached depending on `SameSite` and context.
- The server rejects before side effects because the token is missing.

### 11.5. Limitations of the Demo

- Login only simulates authentication; there is no username/password, MFA, or rate limiting.
- Demo login lacks a pre-auth session token; real applications must evaluate and protect login flows against login CSRF.
- The session store is an in-memory `Map`, unsuitable for multiple processes and loses data on restart.
- The demo cookie omits `Secure` to work over HTTP localhost. Production must use HTTPS and `Secure`.
- The logout endpoint lacks a CSRF token; production must protect all state-changing operations, including logout per threat model.
- Email validation checks only basic syntax; real applications require thorough validation and email verification.
- The demo does not fully handle race conditions, timeouts, or distributed session stores.

## 12. Synchronizer Token Pattern Implementation Checklist

1. **Use a CSPRNG:** tokens must have sufficient entropy, be unpredictable, and never be shared system-wide.
2. **Bind to the session:** the server keeps the expected token in the server-side session; never trust client-asserted tokens.
3. **Send via body/header:** hidden form fields or custom headers; never place tokens in URLs or logs.
4. **Verify before side effects:** missing/invalid tokens must halt the request and return an error; never continue business logic.
5. **Protect session cookies:** appropriate `Secure`, `HttpOnly`, `SameSite`; host-only where possible.
6. **Rotate at the right moments:** regenerate session ID and token after login/MFA/privilege elevation; revoke old sessions.
7. **Handle multiple tabs:** consider per-session tokens and UX during rotation; do not unexpectedly break open forms.
8. **Combine Origin/Fetch Metadata:** use as supplementary layers, not replacements for tokens.
9. **Defend against XSS:** tokens can be read by same-origin XSS; CSP, Trusted Types, and safe DOM handling remain essential.
10. **Never log secrets:** never log tokens, session cookies, or raw `Authorization` headers.
11. **Protect all actions:** data updates, deletions, password changes, adding payment methods, logout, and sensitive operations.
12. **Test negative cases:** missing, invalid, cross-session, expired-session, cross-site requests, and stale-tab submissions.

## 13. Common Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "The CSRF token is the session ID." | The session ID identifies the session; the CSRF token verifies the request came from a valid flow within that session. |
| "Having a cookie is enough." | Browsers send cookies automatically; servers need tokens or other anti-CSRF controls for appropriate operations. |
| "CORS blocks other websites from sending requests." | CORS mainly governs response readability and preflights; certain requests can still be sent. |
| "Putting a CSRF token in a cookie is the Synchronizer Token Pattern." | Synchronizer tokens are stored in server-side sessions and returned by the client in body/header. Cookie tokens belong to double-submit patterns. |
| "A valid token means the user is authorized." | The server must still authenticate the session and enforce authorization per user/resource. |
| "`HttpOnly` stops CSRF." | `HttpOnly` prevents JavaScript from reading cookies; it does not stop the browser from sending cookies automatically. |
| "`SameSite` completely replaces tokens." | `SameSite` is a risk-reduction layer; same-site subdomains and special flows still require analysis. |
| "CSRF tokens prevent XSS." | Same-origin XSS can read the token and send requests; separate XSS defenses are required. |
| "One global token for all users is enough." | Tokens must be unpredictable and bound to the right session; a global token creates no binding to the user's session. |
| "Only POST needs protection." | Protect all methods with side effects, including PUT/PATCH/DELETE and logout or other special actions. |

## 14. Self-Assessment Questions

**Question 1.** Why does a valid session cookie still fail to prove an email-change request was intentionally sent by the user?

**Suggested Answer:** The browser can automatically attach cookies to requests initiated by another website. A cookie identifies the session; it does not prove user intent for a specific action.

**Question 2.** Where is a synchronizer token stored, and how is it sent back?

**Suggested Answer:** The server stores the token in the session; the client sends it back in a hidden form field or a custom request header.

**Question 3.** Why must tokens be generated with a CSPRNG?

**Suggested Answer:** Attackers must not be able to guess or forge valid tokens. Timestamps, user IDs, and `Math.random` do not provide adequate entropy.

**Question 4.** Is a failed CORS preflight a replacement for CSRF tokens?

**Suggested Answer:** No. Forms and simple requests can be sent without preflight; CORS does not block all requests.

**Question 5.** What can same-origin XSS do to a synchronizer token?

**Suggested Answer:** An XSS script can read the token from the DOM/response and submit requests using the active session, so CSRF tokens do not replace XSS defenses.

**Question 6.** Why must session IDs and tokens be rotated upon successful login?

**Suggested Answer:** To prevent session fixation and ensure the token is bound to the newly authenticated session rather than trusting pre-login state.

**Question 7.** Why should CSRF tokens never be placed in query strings?

**Suggested Answer:** URLs can be recorded in browser history, logs, analytics, screenshots, and `Referer` headers; tokens should be sent in the body or custom headers over HTTPS.

## References

- OWASP — [Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
- OWASP — [Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).
- MDN — [Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy), [Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).
- MDN — [Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies), [Fetch Metadata Request Headers](https://developer.mozilla.org/en-US/docs/Glossary/Fetch_metadata_request_header).
- Node.js — [Crypto: randomBytes() and timingSafeEqual()](https://nodejs.org/api/crypto.html).
