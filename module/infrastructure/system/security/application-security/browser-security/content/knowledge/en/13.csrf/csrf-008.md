# CSRF Negative Tests: Verifying Forged Requests Are Rejected

**Chapter:** CSRF  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses with CSP, Trusted Types, security headers, and verifying real-world behavior.

**CSRF negative tests** are tests that verify a server **rejects** requests that a victim's browser might send unintentionally when those requests lack valid proof for a protected operation. A thorough test does more than assert an HTTP `403`; it proves that data remains unchanged, no transactions occur, no emails are sent, and no background jobs are queued.

CSRF (Cross-Site Request Forgery) exploits the browser's automatic attachment of credentials—typically session cookies—to requests. An attacker can lure a logged-in user onto another page that submits a form or request to the target application. SOP and CORS restrict cross-origin response reading, yet **do not automatically stop all requests from being sent**. Therefore, negative testing must verify server-side enforcement.

This lesson focuses on designing repeatable negative tests for CI and verifying behavior in a real browser. The goal is to prove invalid requests are blocked while legitimate flows keep working.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a CSRF negative test must prove beyond status codes.
2. Build a test matrix covering missing/invalid/expired tokens, mismatched sessions, invalid `Origin`/`Referer`, and Fetch Metadata.
3. Differentiate CSRF from CORS, SOP, XSS, and authentication/authorization.
4. Test requests sent via HTML forms, Fetch, and simple content types.
5. Verify the server produces no side effects when rejecting requests.
6. Organize unit, integration, browser, and regression tests in CI.
7. Avoid false-confidence tests, such as testing only preflight or checking only that a UI lacks a button.

## 2. Threat Model and Test Criteria

Suppose a user logs into `https://bank.example.test`. The browser saves the session cookie. The user then opens `https://attacker.example.test`. The attacking page cannot read the bank's DOM, yet can attempt to submit a form to an email-change or transfer endpoint:

```html
<form action="https://bank.example.test/account/email" method="POST">
  <input name="email" value="attacker@example.test">
  <button>Continue</button>
</form>
```

If the browser sends the matching session cookie and the server fails to verify the request, the action can execute even though the user never initiated it within the bank app.

A negative test must verify all of the following simultaneously:

- **Request rejected:** the server returns a response matching policy (commonly `403 Forbidden` or `400 Bad Request` per API contract).
- **No side effects:** email, balance, roles, orders, session state, queues, and business records remain unchanged.
- **No secret leakage:** the response does not expose valid CSRF tokens, session IDs, personal data, or internal details.
- **Valid flow still works:** requests with a valid session, token, and source still succeed.
- **Repeatable outcome:** tests can run repeatedly without depending on state left behind by previous tests.

Do not rely on a single status code as the sole criterion. An endpoint might return `200` with a rendered error page or `302` redirecting to a login page; what matters is the defined response contract and **unchanged business state**. APIs should return explicit error responses rather than silently redirecting to an HTML login page when clients expect JSON.

## 3. How Does CSRF Differ from CORS and SOP?

These three mechanisms serve different purposes:

| Mechanism | What Does It Protect? | What Does It Not Guarantee? |
| --- | --- | --- |
| Same-Origin Policy (SOP) | Restricts scripts from reading data/DOM across origins | Does not block all cross-origin forms, navigations, or requests |
| CORS | Permits or denies JavaScript from reading cross-origin responses via server headers | Not a general mechanism blocking requests from being sent; does not replace CSRF tokens |
| CSRF defense | Verifies whether a request originated from an application-authorized flow | Does not prevent XSS executing inside the application's own origin |
| Authentication | Identifies which user/session sent the request | Does not prove the user intentionally confirmed the action |
| Authorization | Determines whether the session/user has permission for the operation | Does not by itself distinguish legitimate requests from CSRF requests |

For instance, a cross-origin form using `application/x-www-form-urlencoded` can typically be sent without a CORS preflight. The browser sends the request, while external scripts are blocked from reading the response if CORS forbids it. If the server executes a fund transfer before the response is blocked from reading, CORS cannot undo the transaction.

**Negative tests must actually transmit requests**, especially form POSTs and content types producible by HTML forms. Never test solely that attacker JavaScript cannot read the response.

## 4. Defense Layers That Must Be Tested

### 4.1. Synchronizer Token

With server-side sessions, the server generates an unpredictable CSRF token, binds it to the session, and places it into forms or an app-controlled header. The server verifies the token on every state-changing request.

Typical negative cases:

- missing token;
- wrong or tampered token;
- token belonging to a different session;
- expired token if the design enforces expiration;
- malformed or empty token.

Do not assume every CSRF token must be single-use. Many synchronizer token implementations allow token reuse for the valid lifetime of the session. Test token replay as invalid only when the application's design actually specifies one-time nonces.

Tokens should never appear in URLs, logs, analytics, or places exposed via `Referer`. Pages containing tokens require appropriate cache policies, typically `Cache-Control: no-store` for sensitive content.

### 4.2. Double-Submit Cookie

The double-submit model sets a value in a cookie and requires the client to return the matching value in another field or header. The server compares both values.

A **naive** implementation can be vulnerable to cookie injection/tossing from subdomains if an attacker can write broad-domain cookies. For session cookies or sensitive tokens, consider host-only cookies with the `__Host-` prefix and implement **signed double-submit** binding the token to the session. Never treat equality of two strings as sufficient proof if an attacker could plant both.

Negative tests should include:

- missing token cookie;
- missing request field/header;
- mismatched values;
- token lacking a valid signature or proper session binding (for signed designs);
- token cookie injected from an untrusted source failing to substitute for a valid token.

### 4.3. Origin and Referer Validation

For state-changing requests, the server can verify `Origin` exactly matches an allowed application origin, including scheme, hostname, and port. If `Origin` is absent, `Referer` may be used according to defined policy. Some requests carry `Origin: null`; never treat `null` as a trusted origin.

Never use suffix string matching like `endsWith("example.com")`. That can accept deceptive hostnames or non-allowlisted subdomains. Use a URL parser and an exact origin allowlist.

Negative cases to test:

- `Origin` of an attacking website;
- `Origin` with a different scheme or port;
- missing `Origin`;
- `Origin: null`;
- `Referer` from an external website;
- missing `Referer` when policy requires fallback;
- conflicting `Origin` and `Referer` (if the application inspects both).

Systems behind reverse proxies must determine the true public origin accurately. Never trust client-supplied headers like `X-Forwarded-Host` unless overwritten and explicitly configured by a trusted proxy.

### 4.4. Fetch Metadata

Modern browsers can send `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` headers describing request context. `Sec-Fetch-Site` typically takes values `same-origin`, `same-site`, `cross-site`, and `none`.

The server can reject cross-site requests to state-changing endpoints per policy. However:

- `same-site` does not mean a trusted origin; tenant- or third-party-managed subdomains can still be same-site.
- `none` can appear on certain user-initiated navigations; define explicit policy for it.
- Non-browser clients may omit Fetch Metadata.
- These headers are supplementary signals, not replacements for tokens and source checks.
- Do not block every request missing Fetch Metadata if the API must support legitimate non-browser clients; clearly define supported client classes.

Negative tests must verify cross-site requests are blocked while also verifying same-origin flows and supported clients.

### 4.5. SameSite Cookies

`SameSite` controls when the browser sends cookies in cross-site contexts:

- `Strict` restricts cookies in cross-site requests.
- `Lax` allows certain safe top-level navigations (usually `GET`), while restricting many subresources and cross-site POSTs.
- `None` allows cross-site contexts per cookie rules and requires `Secure`.

`SameSite` is a useful defense layer, yet does not replace CSRF tokens. Requests from a different yet same-site subdomain may still be treated as same-site. Some login, payment, or external-link flows can also break under `Strict`.

Negative tests should verify actual browser cookie transmission across realistic contexts rather than merely inspecting `Set-Cookie` configuration strings. Outcomes depend on scheme, site, navigation type, method, browser, and third-party cookie policies.

## 5. CSRF Negative Test Matrix

A test suite should include a **positive control** proving the endpoint works for valid requests before running negative cases. If all requests are failing due to a broken app or expired session, passing negative tests prove nothing about CSRF defense.

### 5.1. Request Matrix

Assume `POST /account/email` requires an authenticated session, a valid CSRF token, and origin `https://app.example.test`. Status codes shown are examples; follow your actual system's response contract.

| ID | Case | Expected Result | What to Verify |
| --- | --- | --- | --- |
| POS-01 | Valid session, correct token, correct `Origin` | Succeeds (2xx or defined redirect) | Email changes exactly once |
| NEG-01 | Missing CSRF token | Rejected | Email and side effects unchanged |
| NEG-02 | Random/wrong token | Rejected | Not accepted merely because format looks valid |
| NEG-03 | Empty or malformed token | Rejected | Does not trigger a 500 error |
| NEG-04 | Token obtained from session A sent with session B | Rejected | Token must be bound to the exact session |
| NEG-05 | Expired token or rotated session | Rejected if policy enforces expiry/rotation | Old token is no longer valid |
| NEG-06 | `Origin` is an external website | Rejected | Email not changed |
| NEG-07 | `Origin` has different scheme, host, or port | Rejected | Full origin comparison, not hostname alone |
| NEG-08 | `Origin` is `null` | Rejected for endpoints requiring a trusted origin | `null` is never allowlisted |
| NEG-09 | Both `Origin` and `Referer` missing | Rejected if policy requires at least one valid source | Does not fall back to allow-all |
| NEG-10 | `Referer` belongs to an external website | Rejected | Not accepted merely because session cookie is valid |
| NEG-11 | `Origin` and `Referer` conflict | Rejected under strict policy | Does not pick whichever header is convenient to pass |
| NEG-12 | `Sec-Fetch-Site: cross-site` | Rejects state-changing request per policy | Causes no side effects |
| NEG-13 | `Sec-Fetch-Site: same-site` from untrusted subdomain | Rejected if origin/token is invalid | Same-site is not conflated with trusted origin |
| NEG-14 | Form POST without token | Rejected even if browser sends cookie | Verify request actually reached the server |
| NEG-15 | Form using `multipart/form-data` or `text/plain` without token | Rejected if endpoint does not support/verify token | Do not rely solely on CORS preflight |
| NEG-16 | Unsupported HTTP method | `405 Method Not Allowed` | Operation not executed |
| NEG-17 | `GET` to state-changing endpoint | Must not mutate state; ideally no state-changing `GET` endpoints exist | Ensure `GET` is safe and idempotent by design |
| NEG-18 | Unauthenticated session | `401` or defined auth response | Distinguish auth failure from CSRF failure |
| NEG-19 | Logged-in user lacking permission | `403` per authorization policy | Valid CSRF token grants no extra privileges |
| NEG-20 | Token replay | Per token design | Must be rejected only if token/nonce is defined as single-use |

Certain cases must remain distinct: an invalid token and an unauthorized user are two different rejection reasons. If auth middleware runs before CSRF middleware, the response might be `401` instead of `403`; that does not mean the CSRF test failed if the processing contract is well-defined and the request causes no side effects.

### 5.2. Verifying Side Effects After Every Rejection

For an email-change endpoint, check at least:

- email in the database remains the original value;
- session remains active if policy does not intentionally revoke it;
- no confirmation or notification email is sent;
- no success audit event is created;
- no email-change job is enqueued;
- no webhooks are fired or external services called;
- no tokens or cookies are written to logs.

For a money-transfer endpoint, inspect balances of both accounts, ledgers, transactions, queues, notifications, and idempotency records. Never verify only a single UI-rendered field.

General assertion pattern:

```javascript
const before = await readAccountState(accountId);
const queueBefore = await countPendingJobs("change-email");

const response = await sendRequest({
  method: "POST",
  path: "/account/email",
  cookie: sessionCookie,
  body: { email: "attacker@example.test" },
  csrfToken: undefined
});

const after = await readAccountState(accountId);
const queueAfter = await countPendingJobs("change-email");

assert.equal(response.status, 403);
assert.deepEqual(after, before);
assert.equal(queueAfter, queueBefore);
```

`readAccountState`, `countPendingJobs`, and `sendRequest` are test-suite helpers, not built-in Node.js APIs. In real systems, read state from the database/test fixtures or domain services, and await queue/eventual-consistency settlement before concluding there were no side effects.

### 5.3. Checking Errors Do Not Leak Information

Negative responses must not contain valid tokens, session IDs, stack traces, SQL, file paths, or configuration secrets. Server logs should record categorized rejection reasons (e.g., `csrf_token_missing` or `origin_mismatch`), request ID, and endpoint; never log token or cookie values.

Tests must also verify attacker-supplied input is not reflected unencoded into HTML. Error pages can show a brief, generic message paired with a correlation ID for internal log lookup.

## 6. Designing Multi-Layer Tests

### 6.1. Middleware Unit Tests

Unit tests exercise every branch of token, origin, or Fetch Metadata validators with controlled inputs. Include cases for:

- valid/invalid/missing tokens and session binding;
- exact origin, different scheme/host/port, `null`, and missing;
- Fetch Metadata `cross-site`/`same-site`/missing;
- safe methods vs. state-changing methods;
- expired tokens when expiration is supported.

Unit tests are fast and repeatable, yet do not prove a real browser sends cookies, `Origin`, or Fetch Metadata as expected.

### 6.2. Integration Tests with HTTP Server and Test Database

Integration tests send HTTP requests to a running application wired to a test database. They verify middleware is attached to the right routes, sessions are read accurately, tokens match, transactions roll back or never start, and side effects do not occur.

Create isolated fixtures per test, reset state, and use fresh sessions and tokens. Ensure negative tests do not accidentally hit a `401` missing-session branch when the goal is testing CSRF tokens.

### 6.3. Browser Tests Across Two Origins

Use browser automation or DevTools to verify:

- app origin and attacker origin are genuinely distinct;
- the browser submits the form POST;
- cookies are attached or omitted per `SameSite`/context;
- requests include expected `Origin` and Fetch Metadata;
- the server rejects and state remains unchanged;
- CORS blocking response reading still does not stop the request from being sent.

Never use a single same-origin tab to simulate an attacker. Also do not confuse two different ports with two different sites: `http://localhost:3000` and `http://localhost:4000` are two origins yet normally share the same site. This pair is useful for testing **cross-origin same-site**; testing true cross-site requires two distinct sites with appropriate DNS/HTTPS setup.

### 6.4. Regression and CI

In CI, organize suites into:

| Suite | Target | Cadence |
| --- | --- | --- |
| Unit | Token/origin/Fetch Metadata logic | Every commit |
| Integration | Middleware, database, side effects | Every commit or pull request |
| Browser | Forms, cookies, `SameSite`, real browser headers | Pull requests and scheduled runs |
| Security regression | Payloads/cases that previously caused bugs | Every change touching auth/session/API |

On test failure, capture request ID, status, rejection reason, before/after state snapshots, and browser version. Never store real session cookies or production tokens in CI artifacts. Use short-lived test secrets and clean up fixture data after runs.

## 7. Lab: Verifying Forged Requests Across Two Local Origins

This lab uses built-in Node.js modules with no external packages. The app runs at `http://localhost:3000`; the attacker page runs at `http://localhost:4000`. The two URLs are **cross-origin due to different ports**, yet normally remain **same-site** because scheme and host match and sites ignore ports.

This is a useful scenario for testing a cross-origin yet same-site subdomain/app regarding cookies. It does not simulate full cross-site behavior. The objective is to demonstrate that form POSTs can send requests and session cookies may still be attached; the server must verify the token and origin.

The lab cookie is named `lab_session` and omits `Secure` to keep HTTP localhost simple. **Never copy this configuration to production.** Real applications should use HTTPS, host-only cookies like `__Host-session` with `Secure; HttpOnly; SameSite=Lax; Path=/`, and server-side session management.

### 7.1. Create the Application Server

Create `csrf-lab.mjs`:

```javascript
import { createServer } from "node:http";
import { randomBytes } from "node:crypto";

const APP_ORIGIN = "http://localhost:3000";
const sessions = new Map();

let balance = 1000;
const transfers = [];

function send(res, status, contentType, body, extraHeaders = {}) {
  res.writeHead(status, {
    "Content-Type": contentType,
    "Cache-Control": "no-store",
    ...extraHeaders
  });
  res.end(body);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let data = "";
    req.on("data", chunk => {
      data += chunk;
      if (data.length > 16384) {
        reject(new Error("Request body too large"));
        req.destroy();
      }
    });
    req.on("end", () => resolve(data));
    req.on("error", reject);
  });
}

function getCookie(req, name) {
  const raw = req.headers.cookie || "";
  for (const part of raw.split(";")) {
    const item = part.trim();
    const separator = item.indexOf("=");
    if (separator < 0) continue;
    if (item.slice(0, separator) === name) {
      return item.slice(separator + 1);
    }
  }
  return "";
}
const appPage = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>CSRF negative test - App</title>
<h1>Test Banking Application</h1>
<p>Session cookie is set by the server when opening the page.</p>
<form action="/transfer" method="POST">
  <input type="hidden" name="csrf" value="__CSRF_TOKEN__">
  <label>Amount:
    <input name="amount" type="number" value="10" min="1">
  </label>
  <label>Recipient:
    <input name="recipient" value="friend">
  </label>
  <button type="submit">Legitimate Transfer</button>
</form>
<p><button id="refresh" type="button">Check balance</button></p>
<pre id="state"></pre>
<script>
  async function loadState() {
    const response = await fetch("/state", { cache: "no-store" });
    document.querySelector("#state").textContent = await response.text();
  }
  document.querySelector("#refresh").addEventListener("click", loadState);
  loadState();
</script>
</html>`;

const appServer = createServer(async (req, res) => {
  if (req.method === "GET" && req.url === "/") {
    let sessionId = getCookie(req, "lab_session");
    if (!sessions.has(sessionId)) {
      sessionId = randomBytes(32).toString("hex");
      sessions.set(sessionId, { csrfToken: randomBytes(32).toString("hex") });
    }
    const sessionData = sessions.get(sessionId);
    return send(res, 200, "text/html; charset=utf-8",
      appPage.replace("__CSRF_TOKEN__", sessionData.csrfToken), {
        "Set-Cookie": "lab_session=" + sessionId + "; Path=/; HttpOnly; SameSite=Lax"
      });
  }

  if (req.method === "GET" && req.url === "/state") {
    const session = getCookie(req, "lab_session");
    if (!sessions.has(session)) {
      return send(res, 401, "application/json; charset=utf-8", JSON.stringify({ error: "Session required" }));
    }
    return send(res, 200, "application/json; charset=utf-8",
      JSON.stringify({ balance, transfers }));
  }

  if (req.url === "/transfer" && req.method !== "POST") {
    return send(res, 405, "text/plain; charset=utf-8", "Method not allowed", {
      "Allow": "POST"
    });
  }
  if (req.method === "POST" && req.url === "/transfer") {
    const session = getCookie(req, "lab_session");
    const sessionData = sessions.get(session);
    if (!sessionData) {
      return send(res, 401, "text/plain; charset=utf-8", "Session required");
    }

    const contentType = (req.headers["content-type"] || "").split(";")[0].trim();
    if (contentType !== "application/x-www-form-urlencoded") {
      return send(res, 415, "text/plain; charset=utf-8", "Unsupported content type");
    }

    let rawBody;
    try {
      rawBody = await readBody(req);
    } catch {
      return send(res, 400, "text/plain; charset=utf-8", "Invalid request body");
    }

    const form = new URLSearchParams(rawBody);
    const submittedToken = form.get("csrf") || "";

    // Check token first to observe missing/invalid token errors.
    if (submittedToken !== sessionData.csrfToken) {
      return send(res, 403, "text/plain; charset=utf-8", "CSRF token rejected");
    }

    // Match exact origin, including scheme, hostname, and port.
    if (req.headers.origin !== APP_ORIGIN) {
      return send(res, 403, "text/plain; charset=utf-8", "Origin rejected");
    }

    // Fetch Metadata is a supplementary layer. Same-site does not replace origin/token.
    if (req.headers["sec-fetch-site"] === "cross-site") {
      return send(res, 403, "text/plain; charset=utf-8", "Cross-site request rejected");
    }

    const amount = Number(form.get("amount"));
    const recipient = form.get("recipient") || "";
    if (!Number.isFinite(amount) || amount <= 0 || amount > balance || !recipient) {
      return send(res, 400, "text/plain; charset=utf-8", "Invalid transfer");
    }

    balance -= amount;
    transfers.push({ amount, recipient });

    return send(res, 200, "text/plain; charset=utf-8",
      "Transfer accepted. Remaining balance: " + balance);
  }

  return send(res, 404, "text/plain; charset=utf-8", "Not found");
});
const attackerPage = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Attacker origin</title>
<h1>Cross-Origin Page</h1>
<p>This form tries to send a POST to the app on localhost:3000.</p>
<form action="http://localhost:3000/transfer" method="POST">
  <input type="hidden" name="amount" value="100">
  <input type="hidden" name="recipient" value="attacker">
  <button type="submit">Test request without CSRF token</button>
</form>
</html>`;

const attackerServer = createServer((req, res) => {
  send(res, 200, "text/html; charset=utf-8", attackerPage);
});

appServer.listen(3000, () => console.log("App: http://localhost:3000"));
attackerServer.listen(4000, () => console.log("Attacker: http://localhost:4000"));
```

Run:

```bash
node csrf-lab.mjs
```

Open two tabs: `http://localhost:3000` and `http://localhost:4000`. A simulated login is created automatically when opening the app; no real credentials exist.

### 7.2. Run the Positive Control

In the app tab, click **Legitimate Transfer**. The same-origin form sends the session cookie and valid token. Expected result:

- response reports the transfer was accepted;
- balance drops from 1000 to 990;
- the transfers list has one entry.

Click **Check balance** to view server state. The positive control confirms the endpoint actually works before testing rejected requests.

### 7.3. Send a Forged Request from Another Origin

In the attacker tab, click **Test request without CSRF token**. The POST form is submitted to port 3000. In DevTools → Network, observe the request:

- target URL is `http://localhost:3000/transfer`;
- the browser can attach the `lab_session` cookie because the two localhost URLs differ by port yet share the same site and cookies are not port-scoped;
- the request's `Origin` is `http://localhost:4000`;
- the request is cross-origin yet typically same-site;
- the server returns `403` because the token is missing.

Switch back to the app tab and click **Check balance**. The balance remains 990 and the transfers list did not grow. This is the crucial assertion: the server did not execute the transfer even though the request reached the endpoint.

### 7.4. Isolate Token and Origin Checks

To observe the `Origin` layer in isolation, copy the current random token value from the hidden `csrf` input in DevTools → Elements on the app tab (for lab testing only). On the attacker page, add a hidden field and paste that value:

```html
<input type="hidden" name="csrf" value="COPY_CURRENT_TOKEN_HERE">
```

Manually copying the token merely tests the `Origin` branch; in a real attack, SOP prevents the attacker from reading the app page's DOM to extract the token. Resubmit the form. The server passes the token check yet rejects because `Origin` is port 4000 rather than the app's port 3000 origin.

After testing, remove the added token field. Never reuse lab tokens on any real system.

### 7.5. Test Content Types and Methods

- Try submitting POST with `enctype="text/plain"` or `multipart/form-data`. The lab endpoint accepts only `application/x-www-form-urlencoded` and returns `415` before processing the transfer.
- Send `GET` to `/transfer`. The server returns `405` and leaves the balance unchanged.
- Try POST without a session cookie. The server returns `401`; this tests authentication, not sole proof of CSRF defense.
- Open the Network tab and confirm no request creates a transfer when the response is `4xx`.

**Note on content type:** servers should reject unsupported content types, yet content-type validation does not replace token/origin validation. Default forms using `application/x-www-form-urlencoded` can still be sent cross-origin; CSRF policies must protect that case.

**Lab limitation:** two ports on localhost create a cross-origin same-site scenario, so they do not verify `SameSite` policies for cross-site requests. True cross-site testing requires two distinct hostnames/sites and proper HTTPS, such as two test domains mapped locally. Never use `localhost:3000` and `localhost:4000` to draw conclusions about how cross-site cookies will behave.

Stop both servers with `Ctrl+C`. This lab is strictly a local demo application with no real accounts and must never be exposed to the network.

## 8. Tests That Create a False Sense of Security

### 8.1. Testing Only CORS Preflight

A test that merely sends `OPTIONS` and checks that the server omits `Access-Control-Allow-Origin` does not prove CSRF is blocked. HTML forms can send simple requests without preflight; the server must still verify tokens and request source.

### 8.2. Checking Only That Attacker JS Cannot Read the Response

CORS can stop an attacker from reading the response while the server has already processed the `POST`. Always inspect Network/server logs and post-request data state rather than checking only that a Promise rejected.

### 8.3. Testing Only When Cookies Are Not Sent

If cookies are omitted due to `SameSite` or missing credentials, the server may return `401`. That test does not prove CSRF tokens work. To test token enforcement, use a valid session and verify the request is rejected **due to token/`Origin`**.

### 8.4. Testing Only Same-Origin

A valid internal form does not simulate an attacker's page. You need a separate cross-origin browser context or tab to observe real cookies, `Origin`, Fetch Metadata, and form behavior.

### 8.5. Checking Only the Status Code

An endpoint can return `403` yet still enqueue a job before checking the token. Assertions must verify transactions, database records, events, emails, queues, and webhooks.

### 8.6. Blocking Every Request Missing Fetch Metadata

APIs serving mobile apps, command-line clients, or older browsers may not receive Fetch Metadata. Policies must classify clients and apply appropriate token/origin/auth controls rather than treating missing headers as cross-site across every system.

### 8.7. Assuming Same-Site Means Same-Origin

Untrusted subdomains can share the same site as the primary application. Enforce exact `Origin` checks and CSRF tokens; never rely solely on `Sec-Fetch-Site: same-site` or `SameSite` cookies.

## 9. Checklist for Building CSRF Negative Tests

Before considering an endpoint tested, confirm:

1. **Endpoint selection:** all state-changing operations use appropriate methods; `GET`/`HEAD` produce no side effects.
2. **Positive control:** requests with valid session, token, and origin succeed exactly once.
3. **Token negative cases:** missing, invalid, empty, wrong-session, expired, or rotated tokens are rejected per design.
4. **Origin negative cases:** different scheme/host/port, attacker origins, `null`, and missing `Origin`/`Referer` are handled per explicit policy.
5. **Fetch Metadata:** `cross-site` is blocked per policy; `same-site` from untrusted subdomains is not automatically trusted.
6. **Form content types:** test `application/x-www-form-urlencoded`, `multipart/form-data`, and `text/plain` if accepted by endpoints.
7. **Cookie context:** verify actual cookie transmission in same-site/cross-site contexts on target browsers.
8. **CORS:** never rely on preflight or the attacker's inability to read responses.
9. **Side effects:** databases, ledgers, queues, emails, webhooks, audit logs, and caches remain unchanged on rejection.
10. **Authentication/authorization:** keep CSRF tests separate from `401` unauthenticated errors and `403` unauthorized-user errors.
11. **Responses/logging:** no leaked tokens/sessions; logs record only reason codes and request IDs.
12. **CI regression:** unit, integration, and browser tests use isolated fixtures; never store real credentials in artifacts.

### Suggested Test Helper Structure

Wrap before/after state verification so every negative test checks for side effects:

```javascript
async function expectCsrfRejected({
  request,
  readBusinessState,
  expectedStatus = 403
}) {
  const before = await readBusinessState();
  const response = await request();
  const after = await readBusinessState();

  assert.equal(response.status, expectedStatus);
  assert.deepEqual(after, before);
}
```

This helper is illustrative. For asynchronous systems, wait for queues/events or check transaction boundaries before reading post-request state. Never share fixtures or sessions across parallel tests that might mutate the same record.

## 10. Self-Check Questions

**Question 1.** If the browser submits a cross-origin form yet the attacker cannot read the response due to CORS, could the server still have executed the action?  
**Answer:** Yes. CORS governs response readability; the server may have processed the request beforehand.

**Question 2.** Beyond `403`, what must a missing-token negative test verify?  
**Answer:** Business state, database records, queues, emails, webhooks, and all side effects must remain unchanged.

**Question 3.** Are `http://localhost:3000` and `http://localhost:4000` cross-site?  
**Answer:** They are cross-origin due to different ports, yet normally same-site because scheme and host match and site ignores ports.

**Question 4.** Does `Sec-Fetch-Site: same-site` prove a request came from a trusted origin?  
**Answer:** No. Untrusted subdomains can be same-site; exact origin allowlists and CSRF tokens are required.

**Question 5.** Should token replay be rejected in every implementation?  
**Answer:** No. Reject replay only if the design specifies single-use nonces; synchronizer tokens can remain valid for the duration of a session.

**Question 6.** Does a test returning `401` due to a missing cookie prove invalid CSRF tokens are blocked?  
**Answer:** No. A valid session is needed to reach the CSRF validation branch.

**Question 7.** Can an endpoint that accepts only JSON skip CSRF tokens?  
**Answer:** Do not draw that conclusion. Content types and preflight are not complete CSRF boundaries; tokens/origins or equivalent mechanisms remain necessary.

## 11. Core Takeaways

CSRF negative tests must prove that forged requests **cause no changes**. A request can be sent by the browser even when SOP/CORS prevents the attacking page from reading the response. Therefore, tests must include realistic form POSTs, valid session cookies, missing/invalid tokens, disallowed origins, and before/after state assertions.

Combine synchronizer tokens or signed double-submit, exact `Origin`/`Referer` checks, Fetch Metadata, and `SameSite` under appropriate policies. Each layer has its own limits; same-site does not equal trusted-origin, and CORS does not replace CSRF defense. Valid flows need a positive control to prove tests are not merely passing because the endpoint is broken.

### References

- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).
- [OWASP — CSRF Testing Guide](https://owasp.org/www-project-web-security-testing-guide/).
- [MDN — Cross-Site Request Forgery (CSRF)](https://developer.mozilla.org/en-US/docs/Glossary/CSRF).
- [MDN — Fetch Metadata request headers](https://developer.mozilla.org/en-US/docs/Glossary/Fetch_metadata_request_header).
- [MDN — Set-Cookie: SameSite](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie#samesitesamesite-value).
- [Fetch Standard (WHATWG)](https://fetch.spec.whatwg.org/).
