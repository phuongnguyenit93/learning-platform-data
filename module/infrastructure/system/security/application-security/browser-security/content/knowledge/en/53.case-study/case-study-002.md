# CSRF via Cookies

Cross-Site Request Forgery (CSRF) occurs when another website or context causes a browser to send a request to an application where the user is currently logged in. If the application uses cookies for authentication and the browser automatically attaches matching cookies, the server may mistake an attacker-initiated request for a legitimate user action.

A key takeaway of this case study is that the browser can send a cross-site request even when the Same-Origin Policy prevents the initiating page from reading the response. Thus, "the attacker cannot read the response" does not prove that the operation was prevented. The application must verify request intent and authorization on the server, while configuring cookies and browser policies as defense-in-depth layers.

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module, focusing on the boundary between browsers, origins, cookies, and web applications. The scenario uses a simulated banking application to analyze cookie-based CSRF, evaluate `SameSite`, CSRF tokens, `Origin`/`Referer`, Fetch Metadata, and verify behavior in a browser.

## Objectives

After this lesson, you will be able to:

- Describe how browsers automatically send cookies in requests and how CSRF exploits this behavior.
- Distinguish origin from site, same-origin from same-site, and understand their impact on `SameSite` cookies.
- Reproduce a CSRF vulnerability using a cross-site form in a controlled lab.
- Design CSRF tokens using the synchronizer token or signed double-submit cookie pattern.
- Combine `Origin`/`Referer` checks, Fetch Metadata, and cookie attributes.
- Distinguish CSRF from CORS, XSS, and authorization flaws.
- Build a test matrix, assess impact, and handle CSRF incidents.

## 1. Case study context

A simulated banking application at `https://bank.example.test` allows users to log in and initiate money transfers. The application stores the session ID in a cookie:

```http
Set-Cookie: session=opaque-session-value; Path=/; Secure; HttpOnly
```

When a user logs in legitimately, the browser stores the cookie and automatically sends it to `bank.example.test` on eligible requests. The transfer endpoint accepts form submissions:

```http
POST /transfer
Cookie: session=opaque-session-value
Content-Type: application/x-www-form-urlencoded

recipient=attacker-account&amount=500
```

The server verifies the session but does not require a CSRF token, does not check the request source, and has no additional defense layers. Another website at `https://attacker.invalid` lures a logged-in user into opening a page. That page submits a form to the transfer endpoint. The browser may attach the bank's session cookie depending on the active cookie policy.

If the server only checks the cookie and executes the transfer, the operation may be accepted even though the user never intended to initiate it.

### Exploited assets and boundaries

| Component | Role | Risk |
|---|---|---|
| Session cookie | Identifies authenticated session | Browser automatically sends cookies based on request context |
| `POST /transfer` endpoint | Creates transaction | Accepts requests lacking anti-forgery proof |
| Attacker page | Initiates form or request | Does not need to read the response to cause side effects |
| Browser | Sends requests and manages cookies | Attaches cookies matching domain, path, `Secure`, and `SameSite` |
| Same-Origin Policy | Restricts cross-origin data reading | Does not block all cross-site forms or requests |
| Backend | Authenticates and processes transactions | May confuse a valid cookie with valid user intent |

CSRF is a flaw combining how browsers send credentials with how servers process requests. The cookie itself may be completely valid; the problem is that the server fails to verify whether the request originated from the application in the expected way.

## 2. Attack flow

### Before the user visits the attacker page

The user logs into the bank. The browser stores the session cookie for host `bank.example.test`. When the user opens account pages, the cookie is sent to the server and the session is authenticated.

### When the user opens the attacker page

The attacker page can contain an auto-submitting form:

```html
<form
  action="https://bank.example.test/transfer"
  method="POST">
  <input name="recipient" value="attacker-account">
  <input name="amount" value="500">
</form>
<script>
  document.forms[0].submit();
</script>
```

This is a lab example using simulated data. When the page loads, the browser can send a POST request to the bank. Whether the cookie is attached depends on `SameSite`, site context, third-party cookie policies, navigation type, and the browser.

If the cookie is sent, the server receives the request under the user's session. The attacker page does not need to read the response. SOP may block JavaScript on the attacker origin from reading the bank's DOM or response, but it does not guarantee the request is blocked from being sent.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Attacker site
    participant S as Bank server
    U->>B: Log in to bank.example.test
    B->>S: POST /login
    S-->>B: Set-Cookie session
    U->>B: Open attacker.invalid
    B->>A: GET attacker page
    A-->>B: Form POST /transfer
    B->>S: POST /transfer + cookie if policy permits
    S->>S: Checks session only, missing CSRF validation
    S-->>B: Executes transaction
    Note over A,S: Attacker does not need to read response to cause side effects
~~~

### Why SOP is not enough

SOP primarily restricts reading and interacting with cross-origin data. Certain cross-origin requests are still permitted to be sent, including navigations and form submissions. If the server performs actions relying solely on cookies, the browser can transmit credentials in a request the user did not intentionally create.

Distinguish between:

- **Request sent:** the browser transmitted the request to the server.
- **Cookie attached:** depends on cookie scope, `SameSite`, and browser policy.
- **Response readable:** depends on SOP/CORS and request type.
- **Side effect executed:** depends on server authentication, authorization, and CSRF validation.

These four states are not equivalent. A request can reach the server, carry a cookie, and trigger a side effect even when the attacker page cannot read the response.

## 3. Origin, site, and SameSite in the CSRF scenario

### Same-origin and same-site differ

An origin consists of scheme, host, and port. Site for `SameSite` cookies is computed from the scheme and registrable domain according to browser rules.

Examples:

| Initiating page | Target endpoint | Relationship | Meaning |
|---|---|---|---|
| `https://bank.example.test` | `https://bank.example.test/transfer` | Same-origin, same-site | Request from the same origin |
| `https://portal.example.test` | `https://bank.example.test/transfer` | Cross-origin but typically same-site | `SameSite` cookies may still be sent |
| `https://attacker.invalid` | `https://bank.example.test/transfer` | Cross-site | Cookies governed by `SameSite` and third-party policies |
| `http://portal.example.test` | `https://bank.example.test/transfer` | Different scheme and origin; different schemeful site | `SameSite` may block the cookie |

An attacker-controlled subdomain, such as `evil.example.test`, is typically same-site with `bank.example.test` under the same scheme, even though the two origins differ. Consequently, `SameSite` is not a complete defense against a compromised or untrusted sibling subdomain.

Host-only cookies prevent cookies from being sent to other hosts, but they do not stop the browser from sending a cookie to the bank host itself when the target request is `bank.example.test` and initiated from a sibling subdomain. Cookie scope is determined by the request target; `SameSite` evaluates site context.

### SameSite=Strict

A `SameSite=Strict` cookie is sent only in same-site contexts according to browser rules. It prevents cookies on many cross-site requests, though it can break navigation flows from external websites, SSO, or post-authentication return links.

Strict still does not block a same-site sibling subdomain from sending requests to the application if other conditions allow it. Do not treat Strict as a replacement for CSRF tokens.

### SameSite=Lax

Lax allows cookies in certain safe top-level navigation contexts, typically GET. Cookies are generally not sent on cross-site form POSTs. This is a useful mitigation for session cookies, with key limitations:

- GET must never cause side effects. If `GET /transfer` modifies balances, an attacker can trigger it via navigation.
- Requests from a same-site sibling subdomain can still carry the cookie.
- Some browsers have default compatibility behaviors when `SameSite` is omitted; do not rely on implicit defaults.
- SSO, redirect, and callback flows must be tested in practice.

Declare `SameSite` explicitly and design endpoints to respect HTTP semantics.

### SameSite=None; Secure

A `SameSite=None; Secure` cookie is eligible to be sent in certain cross-site contexts if other conditions are met. This setting may be needed for embedded integrations or SSO, but it increases the need for CSRF tokens and request source checks. Browsers may still block third-party cookies under privacy policies even when `None` is declared.

Do not set `SameSite=None` merely to fix an iframe login error without evaluating the flow, threat model, and fallbacks.

### Comparison table

| Setting | Cross-site top-level GET | Cross-site form POST | Same-site sibling subdomain |
|---|---|---|---|
| Strict | Typically not sent | Not sent | May be sent |
| Lax | May be sent on safe top-level navigation | Typically not sent | May be sent |
| None; Secure | May be sent if browser allows third-party cookies | May be sent if browser allows | May be sent |
| Omitted | Depends on browser defaults and version | Usually treated like Lax in modern browsers, with possible compatibility exceptions | May be sent |

This table describes general tendencies and does not replace testing on target browsers. Third-party cookie policies, partitioning, and compatibility exceptions can alter behavior.

## 4. Reproducing the flaw in a lab

### Preparing the fixture

Use two test sites under team control:

- `https://bank.example.test`: simulated application with login and transfer endpoints.
- `https://attacker.invalid`: page submitting a cross-site form.

Create test accounts and simulated balances. Session cookies are for lab use only. Use HTTPS with browser-trusted certificates to test `Secure` cookies and `SameSite`.

### Vulnerable endpoint

Illustrative example of a route that only checks the session:

```js
app.post("/transfer", requireLogin, async (req, res) => {
  const { recipient, amount } = req.body;

  await createTransfer({
    userId: req.session.userId,
    recipient,
    amount: Number(amount)
  });

  res.status(200).send("Transfer accepted");
});
```

This route lacks CSRF validation. Real applications must also validate recipient, amount, transaction limits, authorization, and business rules. Do not use this code in production.

### Verification

1. Log into the bank in the lab browser context.
2. Confirm the session cookie exists and is scoped to the bank host.
3. Open the attacker page in the same browser context.
4. Submit the POST form to the transfer endpoint.
5. Check Network to see whether the request was sent and whether the cookie appeared.
6. Check server logs and the simulated transaction state.
7. Confirm the attacker page cannot read the bank's response or DOM under SOP.

If the cookie is not sent due to `SameSite` or browser third-party cookie blocking, this test does not prove the endpoint is CSRF-resistant. Temporarily adjust cookie settings in the lab to reproduce a credentialed request; then implement CSRF validation and retest. Only modify cookies inside controlled test fixtures.

### Using DevTools for analysis

In the Network panel, inspect:

- Request URL, method, and `Content-Type`.
- Initiator and frame generating the request.
- Request `Cookie` header (whether the session cookie is present).
- `Origin`, `Referer`, and `Sec-Fetch-Site` headers if sent by the browser.
- Response status and redirects.
- Server logs confirming which session processed the request.
- Data state after the request.

Do not rely solely on the Console. A CORS error or the attacker's inability to read the response does not indicate whether the server executed side effects.

## 5. Primary defense: CSRF token

A CSRF token is an unpredictable server-generated value bound to a session or authentication context. The application requires the client to include the token on state-changing requests. Because the attacker page cannot read the token from the target origin under SOP, it cannot forge a valid request when the token is verified properly.

Tokens do not replace authentication or authorization. The server must still verify the session, permissions, and business data.

### Synchronizer token pattern

For server-rendered applications, a common pattern is:

1. The server generates a random token upon session creation or as needed.
2. The server stores the token in the server-side session.
3. The server embeds the token into forms or HTML responses.
4. The client submits the token back in a hidden field or custom header when performing state-changing actions.
5. The server compares the submitted token against the session's stored token.
6. If missing or mismatched, the server rejects the request.

Tokens must be unpredictable, bound to the session, and never placed in URLs. Do not log tokens or leak them via referrers.

### Token generation and verification example

The example below uses Express session and Node.js crypto. It assumes session middleware is configured and the body parser runs before routes:

```js
import { randomBytes, timingSafeEqual } from "node:crypto";

function getCsrfToken(req) {
  if (!req.session.csrfToken) {
    req.session.csrfToken = randomBytes(32).toString("base64url");
  }
  return req.session.csrfToken;
}

function csrfTokenMatches(expected, supplied) {
  if (typeof expected !== "string" || typeof supplied !== "string") {
    return false;
  }

  if (!/^[A-Za-z0-9_-]{43}$/.test(supplied)) {
    return false;
  }

  const expectedBytes = Buffer.from(expected);
  const suppliedBytes = Buffer.from(supplied);

  if (expectedBytes.length !== suppliedBytes.length) {
    return false;
  }

  return timingSafeEqual(expectedBytes, suppliedBytes);
}

function requireCsrfToken(req, res, next) {
  const supplied =
    req.body?._csrf ?? req.get("X-CSRF-Token");

  if (!csrfTokenMatches(req.session?.csrfToken, supplied)) {
    return res.sendStatus(403);
  }

  next();
}
```

A 32-byte Base64URL-encoded token has 43 characters. Validate format and length before calling `timingSafeEqual` to avoid errors from mismatched buffer lengths. In real applications, use a maintained CSRF library if your framework provides a sound solution; verify how the library handles sessions, rotation, and multiple tabs.

### Embedding the token in a form

GET route generating the token and rendering the form:

```js
app.get("/transfer", requireLogin, (req, res) => {
  res.render("transfer", {
    csrfToken: getCsrfToken(req)
  });
});
```

Form template:

```html
<form method="POST" action="/transfer">
  <input type="hidden" name="_csrf" value="<%= csrfToken %>">
  <label>
    Recipient
    <input name="recipient" required>
  </label>
  <label>
    Amount
    <input name="amount" type="number" min="1" required>
  </label>
  <button type="submit">Confirm</button>
</form>
```

The example uses EJS `<%=` syntax to escape values. Actual template engines must have proper auto-escaping enabled; never insert tokens or user data into raw HTML.

POST route validating the token before executing side effects:

```js
app.post(
  "/transfer",
  requireLogin,
  requireCsrfToken,
  async (req, res) => {
    const amount = Number(req.body.amount);

    if (!Number.isFinite(amount) || amount <= 0) {
      return res.sendStatus(400);
    }

    await createTransfer({
      userId: req.session.userId,
      recipient: req.body.recipient,
      amount
    });

    res.sendStatus(204);
  }
);
```

CSRF verification must occur before performing the action. Amount, recipient, and transaction permissions still require independent validation.

### CSRF tokens in SPAs

For SPAs, the server can inject the token into the initial HTML or provide it via a same-origin endpoint requiring a valid session. The client sends the token in a custom header:

```js
const csrfToken = document
  .querySelector('meta[name="csrf-token"]')
  ?.getAttribute("content");

await fetch("/api/profile/email", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ email: "new@example.test" })
});
```

Custom headers trigger preflight on cross-origin requests in many cases, but preflight must not be treated as the sole protection. The server must still validate the token. If XSS executes within the primary origin, malicious scripts can read the token and submit requests; CSRF tokens do not replace XSS defenses.

### Token rotation and lifecycle

Tokens should be bound to the session. Upon login, role change, privilege escalation, or session ID regeneration, rotate the token alongside the authentication boundary. Never retain a previous session's token after session regeneration.

If a token is generated per request, multiple open tabs or concurrent forms can break when older tokens are invalidated prematurely. Consider per-session tokens or bounded token sets depending on requirements. Either way, tokens must be strictly bound to the session and never accepted across different sessions.

## 6. Additional defense layers

### Cookie attributes

Session cookies should have appropriate attributes:

```http
Set-Cookie: __Host-session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `Secure`: sends the cookie only over secure connections per browser rules.
- `HttpOnly`: prevents JavaScript from reading the cookie via `document.cookie`.
- `SameSite=Lax`: reduces cookie transmission in many cross-site requests.
- `__Host-`: requires `Secure`, `Path=/`, and no `Domain` attribute in browsers supporting cookie prefixes.

Do not declare `Domain` unless the application genuinely needs to share cookies across subdomains. However, host-only cookies do not themselves block CSRF from a sibling subdomain because the target request is still sent to the cookie-issuing host.

### Origin verification

For state-changing browser requests, the `Origin` header typically indicates the initiating origin. The server can compare it strictly against an allowlist:

```js
const APP_ORIGIN = "https://bank.example.test";

function hasTrustedOrigin(req) {
  const origin = req.get("Origin");
  return origin === APP_ORIGIN;
}
```

Compare origins exactly by scheme, host, and port. Never use `includes`, `endsWith`, or regexes without strict hostname boundaries. Values like `https://bank.example.test.attacker.invalid` are not trusted origins. The value `null` must not be automatically permitted either.

Some requests or clients may omit `Origin`. For cookie-authenticated state-changing endpoints, `Referer` can serve as a fallback by parsing the URL and comparing `url.origin`. If both headers are missing, the policy for browser apps should reject sensitive requests or require a dedicated authentication mechanism. Do not infer trusted sources from `Host` or `X-Forwarded-Host` unless proxies are explicitly configured as trusted.

Origin checks are a useful defense layer, though non-browser clients can spoof headers. They do not prove user authentication; session and authorization must still be verified.

### Referer verification

`Referer` may be truncated or omitted depending on `Referrer-Policy`, privacy settings, or navigation conditions. When used as a fallback:

1. Parse the value using the URL API.
2. Compare the exact origin.
3. Reject invalid URLs or URLs lacking an origin.
4. Do not log full paths or query strings if they may contain sensitive data.

Never match `Referer` using string prefixes. A URL starting with a trusted domain string can still point to an attacker's host.

### Fetch Metadata

Modern browsers can send headers such as:

- `Sec-Fetch-Site`: `same-origin`, `same-site`, `cross-site`, or `none`.
- `Sec-Fetch-Mode`: request mode.
- `Sec-Fetch-Dest`: destination such as `document`, `image`, or `empty`.

For state-changing endpoints, requests with `Sec-Fetch-Site: cross-site` can be rejected if business logic does not require cross-site calls:

```js
function rejectCrossSiteUnsafeRequest(req, res, next) {
  const safeMethods = new Set(["GET", "HEAD", "OPTIONS"]);

  if (safeMethods.has(req.method)) return next();

  if (req.get("Sec-Fetch-Site") === "cross-site") {
    return res.sendStatus(403);
  }

  next();
}
```

This is an additional layer of defense. `same-site` is not equivalent to `same-origin`; an untrusted sibling subdomain can be classified by the browser as `same-site`. Therefore, tokens and `Origin` checks remain necessary. For browsers or clients that do not send Fetch Metadata, other CSRF mechanisms must still apply.

### CORS and custom headers

CORS controls cross-origin response reading by JavaScript and, in certain cases, can prevent the main request after a failed preflight. Yet HTML forms and certain simple requests can still be sent without preflight.

If an SPA uses a custom header such as `X-CSRF-Token`, only permit approved origins in CORS, never reflect `Origin` arbitrarily, and never enable credentials for all origins. CORS configuration does not replace server-side token validation.

## 7. Multi-layered middleware example

The snippet below combines `Origin`/`Referer`, Fetch Metadata, and a synchronizer token. It assumes body parser, session middleware, and authentication have already run:

```js
const APP_ORIGIN = "https://bank.example.test";
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

function hasTrustedOriginOrReferer(req) {
  const origin = req.get("Origin");

  if (origin !== undefined) {
    return origin === APP_ORIGIN;
  }

  const referer = req.get("Referer");
  if (!referer) return false;

  try {
    return new URL(referer).origin === APP_ORIGIN;
  } catch {
    return false;
  }
}

function csrfGuard(req, res, next) {
  if (SAFE_METHODS.has(req.method)) return next();

  if (req.get("Sec-Fetch-Site") === "cross-site") {
    return res.sendStatus(403);
  }

  if (!hasTrustedOriginOrReferer(req)) {
    return res.sendStatus(403);
  }

  const supplied =
    req.body?._csrf ?? req.get("X-CSRF-Token");

  if (!csrfTokenMatches(req.session?.csrfToken, supplied)) {
    return res.sendStatus(403);
  }

  next();
}
```

In production applications, safe method configuration must align with API routing and semantics. GET/HEAD endpoints must never alter state. OPTIONS should only handle preflight and never execute business logic. If the application needs valid cross-site requests, design a dedicated flow with explicit authentication and CSRF controls.

Do not copy this middleware while neglecting session setup, token lifecycle, reverse proxies, logging, and CORS. Use a maintained CSRF library appropriate for your framework and inspect its configuration thoroughly.

## 8. Double-submit cookie pattern

Another architecture is the double-submit cookie: the server sets a separate token in a cookie and requires the client to send the same value in a header or body. The server compares the two values. Because a cross-site attacker cannot read the target origin's cookies under SOP, the attacker typically cannot supply the matching value in the request.

A naive pattern that merely compares a cookie with the request body can fail if an attacker controls a subdomain and performs cookie injection or cookie tossing. To strengthen it:

- Use a host-only cookie with the `__Host-` prefix where supported.
- Use an HMAC-signed token or bind it to the session.
- Verify the signature and session binding on the server.
- Do not allow untrusted subdomains to set broad `Domain` cookies.
- Rotate the token when the session changes.

Synchronizer tokens are usually easier to reason about when the server maintains session state. Double-submit can fit certain stateless or SPA architectures, provided a properly designed variant is implemented; never use naive cookie/body equality without evaluating cookie injection.

## 9. Frequently overlooked scenarios

### State-changing GET requests

If `GET /transfer?recipient=...` or `GET /delete-account` performs side effects, an attacker can trigger it via an image, link, or navigation. Browsers generally permit cross-site GET navigations, and `Lax` cookies may be attached in some top-level contexts.

All state-changing actions must use appropriate methods such as POST/PUT/PATCH/DELETE and include CSRF validation. GET should only read data without mutating state.

### Compromised sibling subdomain

A marketing site at `https://promo.example.test` might be deployed independently or run a different CMS. If this subdomain is compromised, an attacker can send requests to `https://bank.example.test`. The two origins differ yet are typically same-site, so `SameSite` is insufficient to block them.

Defenses include tokens, exact `Origin` validation, Fetch Metadata, host isolation, and avoiding broad `Domain` cookie sharing when unnecessary.

### Login CSRF

CSRF does not only occur after a user logs in. An attacker can force a browser to submit a login request using an attacker-controlled account. The user then continues interacting and unknowingly saves data into the attacker's account.

Login flows must prevent forged requests, rotate session IDs upon authentication, and ensure the user knows which account is active. Logout and credential-change actions also require CSRF protection.

### Overly broad CORS configuration

If a server reflects arbitrary `Origin` values and allows credentials, an attacker page may read session-scoped responses under permissive browser conditions. This CORS flaw increases impact while still leaving CSRF validation required.

Allowlists must compare complete origins. When responses vary by `Origin`, consider `Vary: Origin` so caches do not serve mismatched responses.

### XSS and CSRF tokens

If XSS executes in the bank's origin, scripts can read tokens from the DOM or call same-origin endpoints to fetch them. CSRF tokens do not protect against scripts already running with the application's privileges. Defend against XSS with output encoding, safe DOM APIs, CSP, and appropriate Trusted Types.

### Non-browser clients

A custom client can forge `Origin`, `Referer`, or Fetch Metadata headers. These headers are signals of browser request context, not user identity. Endpoints must still validate sessions/tokens and authorization. If an API serves mobile apps or service-to-service clients, design dedicated authentication rather than relaxing CSRF across all requests.

## 10. Case study investigation and remediation results

Suppose the security team discovers the transfer endpoint accepts cookie-authenticated POSTs without a token. The team reproduces it in the lab and confirms the server executes a simulated transaction.

| Stage | Evidence | Conclusion |
|---|---|---|
| Session verification | Browser holds valid session cookie | User is logged in |
| Attacker request creation | Cross-site POST form to endpoint | Attacker can initiate request |
| Network observation | Request reaches server; cookie may attach per policy | SOP does not block request |
| Response check | Attacker cannot read response | Does not eliminate side effects |
| Backend inspection | Validates session only, no CSRF token check | Forged request accepted |
| Added CSRF token | Requests missing or invalid tokens rejected | Primary control works |
| Added Origin/Fetch Metadata | Cross-site requests rejected early | Defense in depth |
| Re-checked SameSite | `Lax` cookie reduces some cross-site POSTs | Cookie policy supports, does not replace tokens |

### Remediation actions

1. Add synchronizer tokens to all state-changing operations using session cookies.
2. Switch session cookies to `Secure; HttpOnly; SameSite=Lax` if business flows allow; consider the `__Host-` prefix.
3. Enforce exact `Origin` checks and policy-compliant `Referer` fallbacks.
4. Reject unsafe requests with `cross-site` Fetch Metadata where appropriate.
5. Ensure GET/HEAD perform no side effects.
6. Enforce server-side authorization and transaction validation.
7. Audit CORS allowlists and eliminate arbitrary `Origin` reflection.
8. Add regression tests for browsers, sibling subdomains, and login flows.
9. Monitor CSRF 403 errors and anomalous request indicators without logging tokens or cookies.
10. Rotate session IDs and CSRF tokens at login or privilege-change boundaries.

### Post-remediation verification

- Legitimate requests from the bank page with valid tokens succeed.
- Requests missing a token or with an invalid token are rejected.
- Tokens from another session are rejected.
- Cross-site requests without a token cause no side effects.
- Same-site requests from sibling subdomains still undergo token and `Origin` checks.
- Cookies are transmitted appropriately per `SameSite` and browser policies.
- Legitimate SSO/redirect flows continue operating as designed.
- GET does not alter state.
- Users do not lose data when legitimate requests are rejected.

Do not conclude the issue is fixed simply because a browser omits a cookie in one configuration. You must prove the server rejects forged requests even when carrying a valid session cookie.

## 11. Cookie-based CSRF test matrix

| ID | Scenario | Expected result |
|---|---|---|
| CSRF-01 | Same-origin POST, valid token | Accepted if authorization succeeds |
| CSRF-02 | Cross-site POST missing token | Rejected |
| CSRF-03 | POST with invalid token | Rejected |
| CSRF-04 | Token from another session | Rejected |
| CSRF-05 | Replayed token after session rotation | Rejected |
| CSRF-06 | Cross-site form with `SameSite=Lax` | Cookie typically omitted on cross-site POST; server still requires token |
| CSRF-07 | Cross-site top-level GET | Causes no side effects |
| CSRF-08 | Request from same-site sibling subdomain | `Origin`/token validation must block forged request |
| CSRF-09 | `Origin` not on allowlist | Rejected |
| CSRF-10 | `Origin` is `null` or malformed | Rejected per policy |
| CSRF-11 | Missing `Origin` and `Referer` on sensitive action | Rejected or routed through an explicitly designed mechanism |
| CSRF-12 | Fetch Metadata is `cross-site` | Rejected for unsafe requests if policy applies |
| CSRF-13 | `HttpOnly` cookie | JavaScript cannot read cookie |
| CSRF-14 | `Secure` cookie over HTTP | Not sent per `Secure` rule |
| CSRF-15 | `SameSite=None; Secure` in browser blocking third-party cookies | Application handles cookie-less flow safely |
| CSRF-16 | Login CSRF | Session is not unintentionally bound to attacker account |
| CSRF-17 | CORS allowlist | Only valid origins read responses; CSRF token still verified |
| CSRF-18 | XSS in primary origin | Assessed separately because XSS can read tokens and bypass CSRF |

Run the matrix on Chromium, Firefox, and WebKit, and test real Safari if supported by the product. Record browser/version, cookie attributes, source/target origins, request method, request headers, token state, server outcome, and data state.

## 12. Monitoring and incident response

### Required logs

Consider logging the following fields:

- Route and method.
- CSRF validation outcome: pass/fail and generalized reason.
- Normalized origin or origin category label.
- Fetch Metadata if present.
- Browser family/version at necessary granularity.
- Request ID and pseudonymized session correlation ID.
- Timestamp, release, and business outcome.

Never log cookie values, CSRF tokens, `Authorization` headers, or sensitive bodies. Do not log full `Referer` paths or queries if they may contain personal data.

### Anomaly detection

Monitor:

- Spikes in CSRF rejection rates.
- High volumes of state-changing requests from unexpected origins.
- Requests missing tokens on sensitive routes.
- Requests with invalid tokens or tokens belonging to other sessions.
- Transactions created on routes lacking corresponding UI interaction.
- Discrepancies by browser or release following cookie policy changes.

A surge of 403s may result from a frontend failing to send tokens after a deploy or broken session rotation. Compare release, route, browser, and request context before concluding an attack is underway.

### When exploitation is confirmed

1. Identify the endpoint and type of side effect.
2. Determine the time window, affected sessions, and modified data.
3. Block or enforce CSRF validation on the vulnerable route.
4. Revoke or rotate sessions if signs of session abuse exist.
5. Reconcile transactions and restore data per business procedures.
6. Preserve minimized evidence; do not retain raw cookies or tokens.
7. Add regression tests and monitor post-deployment.

CSRF typically does not expose responses to the attacker. Therefore, server logs and side-effect histories are often more critical than client-side data during investigations.

## 13. Hands-on lab

Use the team-controlled bank and attacker labs. Create simulated accounts, cookies, and transactions. Never run test forms against real websites.

### Part A: Reproduce the flaw

1. Configure a POST endpoint checking only the session.
2. Log in and verify the cookie is stored.
3. Build an auto-submitting form on the attacker origin.
4. Send the request and inspect Network, cookies, and server logs.
5. Record whether the simulated transaction is created.

### Part B: Test SameSite

Repeat with `Strict`, `Lax`, and `None; Secure` cookies. Test cross-site form POSTs, top-level GETs, and requests from a same-site sibling subdomain. Record the browser and version, as policies can differ.

### Part C: Add defenses

1. Add a session-bound synchronizer token.
2. Add `Origin` validation with an exact allowlist.
3. Add a Fetch Metadata check for unsafe requests.
4. Set `Secure`, `HttpOnly`, and appropriate `SameSite` cookie attributes.
5. Move all state-changing operations off GET.
6. Validate authorization and data on the server.

### Part D: Run regression tests

Run cases CSRF-01 through CSRF-18. Ensure legitimate requests still succeed and forged requests are rejected. Test session rotation, multiple tabs, missing headers, and browsers lacking Fetch Metadata support.

Complete the results table:

| Field | Value |
|---|---|
| Browser/engine/version | |
| Source origin | |
| Target origin | |
| Cookie attributes | |
| Method and Content-Type | |
| Origin/Referer/Fetch Metadata | |
| CSRF token state | |
| Server outcome | |
| Did side effect occur | |
| Evidence | |
| Conclusion | |

Finally, purge simulated accounts, cookies, and transaction data from the lab.

## 14. Key takeaways

- CSRF exploits browsers automatically attaching authentication cookies to requests the user did not intend to initiate.
- SOP blocks many cross-origin reads but does not block all form or navigation requests.
- Not being able to read a response does not mean the server did not receive the request or execute side effects.
- `SameSite` relies on site context rather than origin; a sibling subdomain can be same-site yet cross-origin.
- `SameSite=Lax` mitigates many cross-site POSTs but does not protect every scenario; GET must never alter state.
- CSRF tokens must be unpredictable, bound to the session, verified server-side, and never placed in URLs.
- `Origin`/`Referer` and Fetch Metadata are supplementary defenses; compare exact origins and never treat them as authentication.
- CORS does not replace CSRF validation; simple forms can still submit requests.
- `Secure`, `HttpOnly`, `SameSite`, and `__Host-` prefixed cookies mitigate risk in complementary ways.
- XSS within the primary origin can read CSRF tokens; XSS defenses remain essential.
- Testing must prove the server rejects forged requests even when the browser attaches a valid session cookie.
