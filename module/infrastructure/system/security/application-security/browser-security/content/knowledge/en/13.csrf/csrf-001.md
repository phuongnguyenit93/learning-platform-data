# What Is CSRF?

> **Chapter:** CSRF  
> **Topic:** What Is CSRF  
> **Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses with CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **Cross-Site Request Forgery (CSRF)** and why a browser can send a request carrying a user's session without the user intending to perform it.
2. Describe the conditions required for a CSRF attack to succeed and distinguish between the ability to **send a request** and the ability to **read a response**.
3. Differentiate CSRF from XSS, the Same-Origin Policy (SOP), and CORS.
4. Identify attack surfaces such as POST forms, state-changing GET navigations, iframes, same-site requests, and login CSRF.
5. Select appropriate defense layers: CSRF tokens, Origin/Referer checks, Fetch Metadata, SameSite cookies, and custom request headers.
6. Verify a CSRF scenario using two localhost origins, observing cookies, requests, and how the server rejects requests missing a token.

## 1. What Is CSRF?

**Cross-Site Request Forgery (CSRF)** is an attack that causes a logged-in user's browser to send an unintended request to a web application, accompanied by credentials automatically managed by the browser—typically a **session cookie**. If the server trusts the request solely because the cookie is valid without verifying the intent or source of the operation, the server may execute the action under the user's identity.

Example:

- A user logs into `https://bank.example.test`; the browser stores the session cookie.
- The user opens a website controlled by an attacker.
- The malicious page creates a form that submits a POST request to `https://bank.example.test/change-email`.
- The browser may automatically attach the session cookie to the request.
- If the server only validates the session cookie without CSRF protection, the account's email address can be changed.

The attacker **does not necessarily need to know the cookie or read the response**. They exploit the browser's automatic transmission of credentials matching the cookie's scope whenever a request is made.

### 1.1. Why Do Session Cookies Create a CSRF Surface?

A session cookie is a form of *ambient authority*: the browser automatically attaches the cookie to matching requests without requiring JavaScript or the user to explicitly provide the cookie on each action. This mechanism is convenient for login persistence, but the server must distinguish between:

- A request with a valid session: the browser sent an authenticated session.
- A request with valid intent: the user genuinely initiated the requested operation.

A session cookie proves the request carries a session; it **does not by itself prove the user intended to perform the action**. CSRF protection enables the server to verify the source and context of state-changing requests.

## 2. How Does a CSRF Attack Happen?

Suppose a server exposes an endpoint:

```http
POST /transfer
Cookie: session_id=<user-session>
Content-Type: application/x-www-form-urlencoded

to=attacker&amount=100
```

The application only checks whether `session_id` is valid and then transfers funds. An attacker can host a form on another page:

```html
<form action="https://bank.example.test/transfer" method="POST">
  <input type="hidden" name="to" value="attacker">
  <input type="hidden" name="amount" value="100">
  <button type="submit">View content</button>
</form>
```

The button can be disguised, or the form can be submitted automatically via JavaScript. When a logged-in user visits this page, the browser may send the form to the bank along with the session cookie. The server sees a valid session and executes the transaction if there is no CSRF validation.

```mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant E as Malicious Page
    participant V as Victim Application
    U->>B: Log in to victim application
    B->>V: Login request
    V-->>B: Set-Cookie session
    U->>B: Open malicious page
    B->>E: Load attacker HTML
    E-->>B: Form POST to victim application
    B->>V: POST + cookie if cookie policy allows
    V->>V: Only checks session, lacks CSRF validation
    V-->>B: Executes state-changing operation
```

**The attacker does not need to read the response.** The goal may simply be to make the server perform the action. SOP can prevent the malicious page from reading the victim application's DOM or response, but it does not block all ways of sending cross-origin requests.

## 3. Conditions for CSRF to Succeed

A typical CSRF scenario involves the following elements:

1. **A sensitive state-changing operation exists:** for example, changing an email, adding a recipient, transferring money, changing a password, creating an API key, or modifying settings.
2. **The browser automatically sends credentials:** usually a session cookie, HTTP authentication, or other credentials automatically attached by the browser to requests.
3. **The attacker causes the browser to send a request:** via an HTML form, navigation, iframe, resource load, or another request mechanism accepted by the server.
4. **The server lacks proper CSRF checks:** the server accepts the request merely because the session is valid without verifying a token, origin, or context.

If an application uses a bearer token stored only in JavaScript memory and explicitly added to the `Authorization` header, another page typically cannot read that token due to SOP. However, XSS, token leakage, malicious browser extensions, or designs that store tokens in cookies introduce different risks. Do not assume that "using tokens automatically makes you immune to CSRF"; always check whether credentials are automatically sent by the browser.

### 3.1. Sending a Request and Reading a Response Are Two Different Things

A cross-origin form can send a request even if JavaScript on the sending page cannot read the response. You must distinguish between:

- **Request side effect:** Did the server receive and process the request?
- **Response readability:** Does the browser allow JavaScript on the sending origin to read the response?

CORS primarily controls JavaScript's permission to read responses; it is not an authentication gate for every request. Therefore, a CORS error in the Console does not prove that the server never received the request.

## 4. How Does CSRF Differ from XSS, SOP, and CORS?

| Concept | Nature | Relationship to CSRF |
|---|---|---|
| **CSRF** | Tricks the browser into sending a request carrying the user's authority to the application | Exploits automatically sent credentials and missing source/intent validation |
| **XSS** | Executes untrusted script inside the application's origin | Can read the DOM/tokens and send same-origin requests; often bypasses many CSRF defenses once script executes |
| **SOP** | Isolates DOM/resource access between origins | Prevents the attacking page from reading data, but does not prevent all form/navigation requests from being sent |
| **CORS** | Server declares which origins' JavaScript may read cross-origin responses | Does not replace CSRF tokens; certain requests are still sent before the response is blocked |
| **SameSite cookie** | Restricts sending cookies based on same-site/cross-site context | Mitigates some cross-site CSRF, but does not fully protect against same-site requests from subdomains |

### 4.1. CSRF and XSS

CSRF typically occurs when an attacker on a different site/origin causes the browser to send a request to the application. XSS occurs when malicious script runs **inside the application's own origin**.

If an attacker already has XSS in the application, the script can usually:

- Read CSRF tokens rendered in the DOM or page.
- Send same-origin requests with valid tokens.
- Interact with the UI and APIs under the user's session.

Therefore, CSRF tokens do not replace XSS defenses. Applications need output encoding, HTML sanitization when HTML is genuinely permitted, avoidance of dangerous DOM sinks, and CSP and Trusted Types where appropriate.

### 4.2. CSRF and CORS

Having CORS disabled does not mean an API cannot receive requests. HTML forms can send certain types of cross-origin requests without triggering a preflight. The browser may block JavaScript from reading the response afterward, yet the server may have already executed the side effect.

Custom headers such as `X-CSRF-Token` can help because standard HTML forms cannot set them; cross-origin JavaScript attempting to set custom headers will trigger a preflight, and the server should not grant CORS access to untrusted origins. However, the backend must **enforce** that header/token and must not expose another state-changing endpoint that still accepts simple form requests.

## 5. Common Types of CSRF Attacks

### 5.1. CSRF via POST Forms

POST forms are a common vector because HTML supports cross-origin form submission:

```html
<form action="https://app.example.test/profile/email" method="POST">
  <input type="hidden" name="email" value="attacker@example.test">
  <button type="submit">Continue</button>
</form>
```

If the endpoint accepts the session cookie without CSRF validation, the request can be executed.

### 5.2. CSRF via Unsafe GET

Some legacy applications perform state changes over GET:

```html
<img src="https://app.example.test/account/delete">
```

If a GET request deletes data or alters state, the browser may send the request simply by loading an image or resource. **GET must be a safe method**: it must never be used to transfer funds, delete accounts, change passwords, or execute state-changing operations.

### 5.3. CSRF from a Sibling Subdomain

`https://blog.example.test` and `https://account.example.test` are different origins but typically belong to the same schemeful site. If the blog subdomain is compromised, scripts or forms hosted there can send requests to `account`. `SameSite=Strict` or `Lax` cookies may still be sent in a same-site context.

This is why `SameSite` must not be used as the sole CSRF defense. You need CSRF tokens and exact `Origin` checks; consider isolating untrusted content on a separate site.

### 5.4. Login CSRF

Not every CSRF attack targets an already logged-in session. **Login CSRF** can log a victim into an account controlled by the attacker. Afterward, the victim may upload data, enter personal information, or add a payment method to the attacker's account.

Authentication and identity-linking flows also require state protection:

- Login forms can use CSRF tokens.
- OAuth/OIDC must validate `state`; OpenID Connect must validate `nonce` according to the flow.
- Authorization Code Flow with PKCE protects the code exchange, but does not make `state` validation unnecessary.
- Never automatically link accounts based solely on unverified callback data.

### 5.5. Logout CSRF and Settings Modification

Logging out, changing an email, changing a phone number, creating an API key, or adding a recovery method are also impactful operations. Although severity varies, state-changing endpoints still require proper HTTP methods, CSRF protection, and appropriate confirmation.

## 6. Layers of CSRF Defense

No single header or cookie attribute fits every application. Combine multiple layers based on credential types and request flows.

### 6.1. CSRF Tokens — Primary Defense for Cookie-Session Applications

The server generates an unpredictable random token, binds it to the session, and requires the client to submit the token in state-changing operations. An attacker can make the browser submit a form, but cannot read the token from a cross-origin page due to SOP.

HTML form example:

```html
<form action="/profile/email" method="POST">
  <input type="hidden" name="csrfToken" value="<server-issued-token>">
  <input type="email" name="email" required>
  <button type="submit">Update email</button>
</form>
```

The server verifies that the token in the body matches the session's token before executing:

```js
function verifyCsrf(session, submittedToken) {
  if (!session || typeof submittedToken !== 'string') return false;
  if (!/^[a-f0-9]{64}$/i.test(submittedToken)) return false;

  const expected = Buffer.from(session.csrfToken, 'hex');
  const actual = Buffer.from(submittedToken, 'hex');
  return crypto.timingSafeEqual(expected, actual);
}
```

This snippet only illustrates fixed-length token comparison; applications must generate tokens using a cryptographic random number generator, manage sessions securely, and handle errors according to the framework in use.

**Token rules:**

- Tokens must be unpredictable and generated using a cryptographically secure random source.
- Bind the token to the appropriate session or identity; never use the session ID as the CSRF token.
- Do not place tokens in URLs, logs, analytics, or places where they can leak via `Referer`.
- Verify the token on every state-changing endpoint that uses cookies.
- When the token is missing or invalid, reject the request before executing any side effects.
- Avoid timing-leak-prone token comparisons when the environment calls for constant-time comparison.

#### Synchronizer Token Pattern

This is the standard pattern for server-side applications:

1. The server creates a session and a random token.
2. The server stores the token in the session.
3. The server renders the token into a hidden field or provides it via a same-origin endpoint.
4. The client sends the token back in the form body or a custom header.
5. The server compares the submitted token against the session's token.

Tokens can be per-session to work smoothly across multiple tabs, or per-request/per-form if the application properly handles multiple tabs and back/forward navigation. There is no need to rotate the token on every single request if doing so breaks UX without providing a clear security benefit.

### 6.2. Double-Submit Cookie Pattern

Another pattern stores the token in a cookie and requires the client to send the same token in a request parameter or header:

```http
Set-Cookie: csrf_token=<random-token>; Path=/; Secure; SameSite=Lax
X-CSRF-Token: <same-token>
```

The server compares the cookie value and the header/body value. This simple model requires care against **cookie injection**: an untrusted subdomain might attempt to set a cookie with the same name if the cookie's `Domain` is overly broad.

If using double-submit, prefer the **signed/session-bound double-submit** variant: the token includes an HMAC signature or is cryptographically bound to the session, uses an appropriate host-only cookie (consider the `__Host-` prefix), and is verified on the server. Do not treat equality of two strings as sufficient proof across all configurations.

### 6.3. Origin and Referer Validation

For state-changing requests, the server can check the `Origin` header against allowed origins:

```js
const allowedOrigin = 'https://app.example.test';

function isAllowedOrigin(req) {
  return req.headers.origin === allowedOrigin;
}
```

Compare parsed origins or exact canonical strings; never use `includes()`, `endsWith()`, or loose prefix checks. For example, `https://app.example.test.attacker.test` is not an allowed origin.

If `Origin` is absent, the application may use `Referer` as a fallback signal under a defined policy. The `Referer` header can be truncated or stripped by privacy policies, so sensitive endpoints require a fail-closed rule or an explicit token mechanism. Never automatically accept a request simply because the header is missing.

### 6.4. Fetch Metadata

Modern browsers can send headers such as:

```http
Sec-Fetch-Site: same-origin
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty
```

`Sec-Fetch-Site` typically has the following values:

| Value | Meaning |
|---|---|
| `same-origin` | Request from the same origin |
| `same-site` | Request from the same site but a different origin |
| `cross-site` | Request from a different site |
| `none` | Certain directly user-initiated requests without a typical initiating site |

The server can reject **cross-site** requests to state-changing endpoints, especially when `Sec-Fetch-Mode`/`Sec-Fetch-Dest` do not match expected usage. However, `same-site` can still originate from a compromised sibling subdomain. For sensitive endpoints, combine Fetch Metadata with tokens and `Origin` checks.

Fetch Metadata is a defense-in-depth layer, not authentication. Non-browser clients can forge these headers; older browsers may not support them.

### 6.5. SameSite Cookies

Session cookies can be configured as:

```http
Set-Cookie: __Host-session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

`Strict` restricts cross-site sending more aggressively; `Lax` typically allows certain top-level GET navigations; `None; Secure` permits cookies in cross-site contexts if accepted by the browser. However:

- Same-site is not same-origin: sibling subdomains can still send requests carrying `Strict`/`Lax` cookies.
- `SameSite` does not prevent XSS within the same origin.
- Non-browser clients are not required to obey `SameSite`.
- Third-party cookie blocking may affect `None; Secure`.

Use `SameSite` as a risk-reduction layer, not as a replacement for CSRF tokens.

### 6.6. Custom Request Headers and CORS Allowlists

For APIs intended only for JavaScript from a trusted frontend, the server can require a custom header such as `X-CSRF-Token` or `X-Requested-With`. A plain HTML form cannot set custom headers; cross-origin JavaScript attempting to set one typically triggers a CORS preflight.

Conditions for this layer to be effective:

1. The server **enforces** the custom header on every state-changing endpoint.
2. CORS allows only exact origins in an allowlist; it never reflects arbitrary `Origin` values.
3. The server has no fallback accepting simple form/content types for the same operation.
4. Endpoints still perform authentication, authorization, and CSRF validation matching the credential model.

Do not rely on a custom header as the sole defense if the API can be called by multiple client types or has endpoints accepting simple requests.

## 7. Secure Endpoint Design

### 7.1. Use Correct HTTP Methods

`GET`, `HEAD`, and `OPTIONS` must be safe according to HTTP semantics: they must not trigger client-requested state changes. Data-modifying operations use `POST`, `PUT`, `PATCH`, or `DELETE` and require CSRF protection when authenticated via cookies.

Do not place state-changing actions in query strings:

```text
Unsafe: GET /account/delete?id=42
Better: POST /account/42/delete + CSRF token
```

Changing the HTTP method does not automatically prevent CSRF; it eliminates side-effect requests easily triggered via images or links and creates clear points to enforce checks.

### 7.2. Validate Tokens Before Side Effects

The processing order should be:

1. Parse the request and enforce body size limits.
2. Authenticate the session/token.
3. Verify the CSRF token, Origin/Referer, and Fetch Metadata according to policy.
4. Check authorization for the target resource and action.
5. Validate input data.
6. Execute side effects and return the response.

Never update data first and check CSRF afterward. Operations such as transferring money, changing an email, changing a password, adding a recipient, or creating credentials may require re-authentication (step-up authentication) and user notification.

### 7.3. APIs Using Bearer Tokens

If an API accepts a bearer token in the `Authorization` header and the browser does not automatically attach that token from another site, the CSRF surface is typically lower than with session cookies. Nevertheless, you still need to:

- Avoid storing sensitive tokens where XSS can read them.
- Configure CORS properly if a cross-origin frontend needs to read responses.
- Avoid falling back to cookie authentication without CSRF protection.
- Protect refresh tokens and cookies holding automatically sent credentials.
- Maintain server-side authorization, rate limiting, and validation.

## 8. Hands-On Lab: Demonstrating CSRF and Defense Layers

This lab uses Node.js with no external libraries. We will set up:

- A **victim** application at `http://localhost:4000`.
- An **attacker** page at `http://localhost:3000` or `http://127.0.0.1:3000`.
- A `SameSite=Lax`, `HttpOnly`, host-only session cookie for `localhost`.
- Three endpoints: one intentionally missing CSRF protection, one checking a token, and one checking the exact `Origin`.

The two ports `localhost:3000` and `localhost:4000` are **cross-origin yet same-site**. Consequently, a POST form from the attacker page at `localhost:3000` can still send a `Lax` cookie to the victim. When switching the attacker to `127.0.0.1:3000`, the request becomes cross-site and the `Lax` cookie is normally omitted on a POST form.

> This is a local lab simulating a vulnerability for defensive learning; never deploy vulnerable endpoints in production. The cookie omits `Secure` solely to run over HTTP loopback; production session cookies must use HTTPS and `Secure`.

### Step 1 — Create `csrf-lab.cjs`

```js
const http = require('node:http');
const crypto = require('node:crypto');

const sessions = new Map();
const allowedVictimOrigin = 'http://localhost:4000';

function readCookie(req, name) {
  const cookies = (req.headers.cookie || '').split(';');
  for (const part of cookies) {
    const index = part.indexOf('=');
    if (index < 0) continue;
    if (part.slice(0, index).trim() === name) {
      return part.slice(index + 1).trim();
    }
  }
  return null;
}

function readFormBody(req) {
  return new Promise((resolve, reject) => {
    let body = '';
    req.setEncoding('utf8');
    req.on('data', (chunk) => {
      body += chunk;
      if (body.length > 16 * 1024) {
        reject(new Error('Request body too large'));
        req.destroy();
      }
    });
    req.on('end', () => resolve(new URLSearchParams(body)));
    req.on('error', reject);
  });
}

function send(res, status, message, details = {}) {
  res.writeHead(status, {
    'Content-Type': 'text/plain; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
  });
  res.end(message + '\n' + JSON.stringify(details, null, 2));
}

function getSession(req) {
  const sid = readCookie(req, 'lab_sid');
  return sid ? sessions.get(sid) : null;
}

function validToken(session, submitted) {
  if (!session || typeof submitted !== 'string') return false;
  if (!/^[a-f0-9]{64}$/i.test(submitted)) return false;
  const expected = Buffer.from(session.csrfToken, 'hex');
  const actual = Buffer.from(submitted, 'hex');
  return crypto.timingSafeEqual(expected, actual);
}

const attackerPage = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>CSRF attacker lab</title></head>
<body>
  <h1>Simulated Attacker Page</h1>
  <p id="source"></p>
  <p>Choose a form to send a request to the victim. Results open in a new tab.</p>

  <form action="http://localhost:4000/transfer-vulnerable"
        method="POST" target="_blank">
    <input type="hidden" name="to" value="attacker">
    <input type="hidden" name="amount" value="100">
    <button type="submit">1. Submit to vulnerable endpoint</button>
  </form>

  <form action="http://localhost:4000/transfer-token-protected"
        method="POST" target="_blank">
    <input type="hidden" name="to" value="attacker">
    <input type="hidden" name="amount" value="100">
    <button type="submit">2. Submit to CSRF-token-protected endpoint</button>
  </form>

  <form action="http://localhost:4000/transfer-origin-protected"
        method="POST" target="_blank">
    <input type="hidden" name="to" value="attacker">
    <input type="hidden" name="amount" value="100">
    <button type="submit">3. Submit to Origin-checked endpoint</button>
  </form>

  <script>
    document.querySelector('#source').textContent =
      'Sending page origin: ' + location.origin;
  </script>
</body>
</html>`;

http.createServer((req, res) => {
  if (req.url === '/') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    return res.end(attackerPage);
  }
  res.writeHead(404);
  res.end('Not found');
}).listen(3000, '0.0.0.0', () => {
  console.log('Attacker: http://localhost:3000');
  console.log('Attacker: http://127.0.0.1:3000');
});

http.createServer(async (req, res) => {
  if (req.method === 'GET' && req.url === '/login') {
    const sid = crypto.randomBytes(32).toString('hex');
    const csrfToken = crypto.randomBytes(32).toString('hex');
    sessions.set(sid, { csrfToken, actions: 0 });
    res.writeHead(303, {
      'Set-Cookie': 'lab_sid=' + sid +
        '; Path=/; HttpOnly; SameSite=Lax',
      'Location': '/form',
      'Cache-Control': 'no-store',
    });
    return res.end();
  }

  if (req.method === 'GET' && req.url === '/form') {
    const session = getSession(req);
    if (!session) return send(res, 401, 'Please open /login first');

    const token = session.csrfToken;
    const page = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Victim app</title></head>
<body>
  <h1>Victim Application</h1>
  <p>Session logged in. CSRF token is attached to the legitimate form.</p>
  <form action="/transfer-vulnerable" method="POST">
    <input name="to" value="friend">
    <input name="amount" value="10">
    <button>Submit to vulnerable endpoint</button>
  </form>
  <form action="/transfer-token-protected" method="POST">
    <input type="hidden" name="csrfToken" value="__CSRF_TOKEN__">
    <input name="to" value="friend">
    <input name="amount" value="10">
    <button>Submit with CSRF token</button>
  </form>
  <form action="/transfer-origin-protected" method="POST">
    <input name="to" value="friend">
    <input name="amount" value="10">
    <button>Submit with Origin check</button>
  </form>
  <p><a href="http://localhost:3000/">Open attacker page</a></p>
</body></html>`.replace('__CSRF_TOKEN__', token);

    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    return res.end(page);
  }

  const routes = new Set([
    '/transfer-vulnerable',
    '/transfer-token-protected',
    '/transfer-origin-protected',
  ]);
  if (req.method === 'POST' && routes.has(req.url)) {
    const session = getSession(req);
    const metadata = {
      origin: req.headers.origin || '(missing)',
      secFetchSite: req.headers['sec-fetch-site'] || '(missing)',
      cookiePresent: Boolean(session),
    };
    console.log(req.url, metadata);
    if (!session) return send(res, 401, 'No session', metadata);

    let form;
    try {
      form = await readFormBody(req);
    } catch {
      return send(res, 400, 'Invalid body', metadata);
    }

    if (req.url === '/transfer-token-protected' &&
        !validToken(session, form.get('csrfToken'))) {
      return send(res, 403, 'Rejected: missing or invalid CSRF token', metadata);
    }

    if (req.url === '/transfer-origin-protected' &&
        req.headers.origin !== allowedVictimOrigin) {
      return send(res, 403, 'Rejected: Origin not allowed', metadata);
    }

    session.actions += 1;
    return send(res, 200, 'Demo action executed', {
      ...metadata,
      actionNumber: session.actions,
      to: form.get('to'),
      amount: form.get('amount'),
      protection: req.url,
    });
  }

  res.writeHead(404);
  res.end('Not found');
}).listen(4000, '0.0.0.0', () => {
  console.log('Victim: http://localhost:4000/login');
});
```

Run:

```sh
node csrf-lab.cjs
```

### Step 2 — Create a Valid Session

1. Open `http://localhost:4000/login`. The server creates a random session and CSRF token, sets the `lab_sid` cookie, and redirects to `/form`.
2. The victim page displays the legitimate forms. The token-protected form contains a hidden field with the CSRF token bound to the session by the server.
3. Test the legitimate forms on the victim page. Both token and Origin protections allow requests from `http://localhost:4000` itself.

### Step 3 — Send Requests from a Different Origin on the Same Site

1. Open `http://localhost:3000/`. This is a different origin due to the port, yet shares the same scheme and `localhost` hostname as the victim.
2. Click form **1. Submit to vulnerable endpoint**. The POST request from `localhost:3000` to `localhost:4000` usually carries the `Lax` cookie because the context is same-site.
3. The vulnerable endpoint accepts the session and executes the demo action even though the user did not submit the form from the victim page.
4. Click the token-protected form. The attacker cannot read the token from the victim's DOM due to SOP, so the request lacks the token and is rejected.
5. Click the origin-protected form. The server sees `Origin` is `http://localhost:3000`, which does not match the victim origin, and rejects it.

In the terminal, observe `Sec-Fetch-Site: same-site` and the presence of the session cookie. This demonstrates that same-site differs from same-origin; `SameSite=Lax` does not block requests from a sibling origin on the same site.

### Step 4 — Compare with a Cross-Site Request

1. Open `http://127.0.0.1:3000/`. The attacker now has a different hostname from the victim `localhost`.
2. Click the vulnerable form again. The request is cross-site; modern browsers typically do not send `SameSite=Lax` cookies in a cross-site POST form.
3. The endpoint returns `401` because there is no session cookie. Check `Sec-Fetch-Site: cross-site` in the terminal if the browser supports it.

This shows that `SameSite` reduces some cross-site CSRF. It does not replace tokens because same-site requests from untrusted origins can still carry cookies.

### Step 5 — Observe SOP and CORS

The form POST navigates the new tab to the victim's response. The attacker page is not permitted to read the victim's DOM under SOP. However, reading the response is unnecessary to cause side effects. Having no CORS allowlist for the attacker also does not prevent the form POST from being sent.

Open DevTools → Network on both origins and observe:

- Was the POST request sent?
- Does the `Cookie` header include the session?
- What are `Origin` and `Sec-Fetch-Site`?
- Which endpoint executed the side effect, and which endpoints returned `403`?

**Expected result:** the vulnerable endpoint accepts the same-site request and executes; the token-protected and origin-protected endpoints reject; the cross-site POST request from `127.0.0.1` typically lacks the `Lax` cookie.

## 9. Diagnostics and Defense Checklist

When evaluating an endpoint that uses session cookies, ask:

1. Does the endpoint modify state or trigger side effects?
2. Which cookies/sessions or credentials does the browser automatically send?
3. Can the endpoint be triggered via a form, navigation, iframe, or simple request?
4. Does the server enforce a CSRF token or an equivalent anti-CSRF mechanism?
5. Does the server check exact `Origin`/`Referer` and appropriate Fetch Metadata?
6. Does the cookie have appropriate `SameSite`, `Secure`, `HttpOnly`, and host/domain/path scope?
7. Are sibling subdomains trusted? Do they host user- or partner-controlled content?
8. Does `GET` accidentally modify state?
9. Are login, logout, OAuth callbacks, payments, email changes, and credential creation protected?
10. Can XSS read tokens or act within the same origin? Are CSP/Trusted Types and output encoding applied?

| Symptom | Potential Risk | Check |
|---|---|---|
| POST endpoint only checks session cookie | CSRF | Submit a form from another page and see if the server processes it |
| GET modifies state | CSRF via navigation/resources | Move side effects to an appropriate method and add a token |
| Cookie is Lax yet another subdomain succeeds | Same-site CSRF | Check `Sec-Fetch-Site`, `Origin`, and token validation |
| CORS error occurs yet data still changes | Request reached server; response reading was blocked | Check server logs and side effects |
| Token is placed in the URL | Token can leak via history, logs, or `Referer` | Move token to body/header |
| Double-submit only compares cookie/request values | Cookie injection or unbound tokens | Use a signed/session-bound pattern and host-only cookies |
| API trusts `Sec-Fetch-Site: same-site` | Untrusted sibling subdomains are accepted | Combine exact `Origin` checks and CSRF tokens |
| App uses bearer tokens but stores refresh token in cookie | Refresh endpoint may be vulnerable to CSRF | Protect refresh endpoints and cookies as auto-sent credentials |

## 10. Common Misconceptions

| Misconception | Reality |
|---|---|
| "SOP blocks all cross-origin requests." | SOP mainly restricts read/access permissions; forms and many other requests are still sent |
| "With CORS disabled, CSRF is impossible." | CORS does not block all requests from being sent; it primarily controls response readability |
| "`SameSite=Lax` alone is enough." | Sibling subdomains on the same site can still issue requests carrying the cookie |
| "`HttpOnly` prevents CSRF." | `HttpOnly` prevents JavaScript from reading the cookie; the browser still sends it automatically |
| "POST requests cannot suffer from CSRF." | POST forms are a common attack vector |
| "CSRF tokens stop XSS." | Same-origin XSS can usually read the token and send valid requests |
| "The `Origin` header is always present on every request." | Depends on request/client type; a clear policy for missing headers and fallback handling is required |
| "Non-browser clients must obey `SameSite`." | `SameSite` is enforced by browsers; custom clients can send any `Cookie` header |

## 11. Self-Check Questions

**1.** What browser behavior does CSRF exploit?  
**Answer:** The browser automatically attaches matching cookies or credentials to requests that another page can cause the browser to send.

**2.** Does an attacker need to read an endpoint's response to perform CSRF?  
**Answer:** No. It is enough that the server receives and executes the side effect; SOP/CORS may block reading the response without preventing the request.

**3.** Why can a POST form from `localhost:3000` send a `Lax` cookie to `localhost:4000`?  
**Answer:** The two URLs are different origins due to different ports, yet belong to the same site because they share scheme and hostname; `SameSite` evaluates site, not port.

**4.** How is a synchronizer CSRF token verified?  
**Answer:** The server generates a random token, binds it to the session, sends it to legitimate pages, and compares the token returned by the client before performing side effects.

**5.** Does `SameSite=Strict` prevent CSRF from a sibling subdomain?  
**Answer:** Not guaranteed. Sibling subdomains are typically same-site, so requests can be treated as same-site even though they are cross-origin.

**6.** Why should `GET` not be used to delete accounts or transfer money?  
**Answer:** `GET` is a safe method and can be triggered by links, images, prefetching, or navigation; state changes over `GET` create a large CSRF surface.

**7.** How should `Origin` checks compare values?  
**Answer:** Compare exact origins against a configured allowlist; never use loose substrings, suffixes, or prefixes.

**8.** Do CSRF tokens protect against XSS?  
**Answer:** No. XSS scripts running in the same origin can usually read the token from the DOM and send valid requests.

**9.** What is the weakness of naive double-submit cookies?  
**Answer:** If an attacker can inject a cookie with the same name, comparing the cookie to the request value can be bypassed; signed/session-bound double-submit is safer.

**10.** Is an API using bearer tokens in the `Authorization` header completely immune to CSRF?  
**Answer:** Do not state this unconditionally. Verify that tokens are not automatically sent by the browser, there is no cookie-auth fallback, and refresh/session endpoints are also protected.

## Summary

**CSRF** occurs when an attacker causes an authenticated user's browser to send a request carrying automatic credentials to an application and the server accepts the request without verifying source or intent. SOP and CORS do not block all cross-origin requests; `SameSite` helps mitigate certain cases but does not fully protect against sibling subdomains or XSS. For applications using session cookies, combine **CSRF tokens**, `Origin`/`Referer` checks, Fetch Metadata, `SameSite` cookies, custom headers/CORS allowlists where appropriate, and proper HTTP method design. Above all, the server must authenticate, authorize, and verify CSRF **before any side effects**.
