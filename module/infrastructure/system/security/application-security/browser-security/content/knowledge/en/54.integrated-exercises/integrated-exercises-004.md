# Configuring Secure Cookies

Cookies are a mechanism by which browsers store small amounts of data and automatically resend them in requests matching the cookie's scope. Web applications commonly use cookies to maintain login sessions, store required state, or support authentication flows. Because the browser manages cookie transmission automatically, misconfigurations can enable session hijacking, CSRF, cookie injection, or data leakage across subdomains and cross-site contexts.

This exercise builds a secure session cookie for a web application, verifies protective attributes in the browser, and tests logout/CSRF. The focus is on understanding what each attribute protects, where its limits lie, and how to verify behavior with DevTools, live requests, and automated tests.

## Exercise Context

Suppose there is an account management application at `https://app.example.test`. Users log in with username/password; the server creates a session and the browser stores a session identifier in a cookie. Data-modifying APIs use the session cookie to identify the caller.

Objectives of this exercise:

1. Generate a random, unpredictable session identifier stored on the server.
2. Send the cookie with `Secure`, `HttpOnly`, `SameSite`, and an appropriate host scope.
3. Rotate the session identifier after login and privilege changes.
4. Revoke the session on the server upon logout and delete the cookie with the matching scope.
5. Protect state-changing requests against CSRF.
6. Verify browser behavior, including HTTPS, subdomains, top-level navigation, iframes, and cross-site requests.

The environment should use test domains and HTTPS. You can use locally trusted certificates or a staging environment. Never run exercises using production sessions, real accounts, or someone else's cookies.

## 1. Understanding Cookies and Transmission Scope

Cookies are created by the server via the `Set-Cookie` response header. The browser stores cookies according to the specified attributes and automatically attaches them to matching requests.

Example:

~~~http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

When a matching request is sent, the browser may add the header:

~~~http
Cookie: session=opaque-value
~~~

`Set-Cookie` is a response header; `Cookie` is a request header. Page JavaScript cannot directly read `Set-Cookie` via the Fetch API because it is a forbidden response header. JavaScript also cannot read `HttpOnly` cookies via `document.cookie`.

If a response needs to set multiple cookies, the server must send multiple separate `Set-Cookie` headers. Do not merge them into a single comma-separated string because the `Expires` attribute also contains a comma and can cause browsers to parse it incorrectly.

### Host-Only and Domain Cookies

If `Set-Cookie` has no `Domain` attribute, the cookie is host-only: the browser sends the cookie only to the exact host that set it. For example, a cookie set by `app.example.test` is not automatically sent to `api.example.test`.

If declared as:

~~~http
Set-Cookie: session=opaque-value; Domain=example.test; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

the cookie can be sent to `example.test` and matching subdomains such as `app.example.test` or `api.example.test`. This widens the cookie's receiving scope. A weak or compromised subdomain can increase the risk of cookie injection, session confusion, or cookie exposure.

For application session cookies, omit `Domain` to keep them host-only unless the architecture genuinely needs to share cookies across multiple subdomains. A leading dot in `Domain=.example.test` makes no significant difference in how modern browsers handle domain cookies.

### Path

`Path` restricts which request paths the browser sends the cookie to. For example, `Path=/account` limits the cookie to matching paths under `/account`. However, `Path` is not a security boundary between applications on the same host: applications may read or trigger requests differently, and `Path` should not replace host separation or access control.

Cookies with the `__Host-` prefix require `Path=/`, making them well suited for session cookies that require a strict host-only scope.

## 2. Selecting Security Attributes

| Attribute | Effect | Configuration Notes |
|---|---|---|
| `Secure` | Browser sends cookie only over secure HTTPS connections | Production must use HTTPS; check TLS termination and proxy config |
| `HttpOnly` | JavaScript cannot read the cookie via `document.cookie` | Does not prevent XSS from making requests within the user's session |
| `SameSite=Strict` | Restricts sending cookies in cross-site contexts | May disrupt flows returning from identity providers or external websites |
| `SameSite=Lax` | Allows some safe top-level navigations from other sites, restricts many other cross-site requests | Usually suitable for regular web sessions; still needs CSRF tokens and request checks |
| `SameSite=None` | Allows cookies in cross-site contexts per SameSite rules | Must be paired with `Secure`; browsers may still block third-party cookies per privacy policy |
| `Domain` | Expands cookie to matching host and subdomains | Avoid setting unless sharing across subdomains is required |
| `Path` | Limits URL paths receiving the cookie | Not a security boundary between applications on the same host |
| `Max-Age` / `Expires` | Sets browser lifetime | Server sessions must have a corresponding TTL and revocation capability |
| `Partitioned` | Stores cookie partitioned by top-level site in CHIPS-supporting browsers | Requires `Secure`; carefully test embedded contexts and browser support |

### Secure

`Secure` requires the browser to send the cookie only over a secure connection. This attribute does not redirect HTTP to HTTPS by itself and does not replace HSTS. If the application still has HTTP endpoints, add appropriate redirects and deploy HSTS after verifying all subdomains can serve HTTPS.

### HttpOnly

`HttpOnly` reduces the risk of JavaScript directly reading the session cookie. If a page has XSS, malicious scripts can still send requests using the cookie automatically attached by the browser and perform actions within the session. Therefore, `HttpOnly` must be paired with XSS prevention, CSRF protection, and server-side authorization.

### SameSite

`SameSite` controls cookie transmission in same-site and cross-site contexts. Site does not equal origin: `https://app.example.test` and `https://api.example.test` are two different origins but are normally considered the same site if they share scheme and registrable domain.

- `Strict`: cookies are sent only in same-site contexts. Highly restrictive, but can drop the session during return navigations from external websites.
- `Lax`: cookies are sent in same-site contexts and certain safe top-level navigations from other sites, typically safe methods like GET. It restricts many cross-site subresource or form POST requests.
- `None`: permits cookies in cross-site contexts per SameSite rules; must include `Secure`. Browser third-party cookie blocking or partitioning policies can still apply.

Do not rely on SameSite as the sole CSRF layer. A compromised subdomain may be same-site with the application yet cross-origin. If an endpoint accepts cookies without CSRF checks, requests originating from that subdomain can still pose a risk.

## 3. Choosing a Prefix for the Session Cookie

Modern browsers support prefixes that enforce specific rules when accepting cookies:

- `__Secure-`: cookie must be set from a secure origin and have the `Secure` attribute.
- `__Host-`: cookie must be set from a secure origin, have `Secure`, have no `Domain`, and must have `Path=/`.

For the application's session cookie at `app.example.test`, choose the name `__Host-session`. For example:

~~~http
Set-Cookie: __Host-session=RANDOM_OPAQUE_SESSION_ID; Path=/; Max-Age=1800; Secure; HttpOnly; SameSite=Lax
~~~

This cookie has the following properties:

- Sent only to the host that set it because there is no `Domain`.
- Sent only over HTTPS.
- JavaScript cannot read its value due to `HttpOnly`.
- Browser applies Lax rules for cross-site contexts.
- Browser lifetime is 30 minutes from when the cookie is set or updated.
- The `__Host-` prefix causes prefix-supporting browsers to reject the cookie if `Domain` is present or `Path` is anything other than `/`.

When both are present, `Max-Age` takes precedence over `Expires`. Server-side session TTL should be equal to or shorter than the cookie lifetime; a cookie still existing in the browser does not mean the server session remains valid. Session cookies without `Expires`/`Max-Age` are also not guaranteed to disappear when the browser closes because session restore features may preserve state.

Do not rely on prefixes as the sole guarantee. The server must still set the right attributes, verify configurations, and test target browsers. For older browsers that do not enforce prefixes, `Secure`, `Path`, and omitting `Domain` must still be configured directly.

## 4. Creating Secure Sessions on the Server

A session cookie should hold a random identifier, not roles, permissions, or personal data that the client can interpret on its own. Session data and login state should be stored on the server or in a revocable session store.

An illustrative configuration using Express and `express-session`:

~~~javascript
import session from 'express-session';

app.use(session({
  name: '__Host-session',
  secret: process.env.SESSION_SECRET,
  store: sharedSessionStore,
  resave: false,
  saveUninitialized: false,
  cookie: {
    path: '/',
    secure: true,
    httpOnly: true,
    sameSite: 'lax',
    maxAge: 30 * 60 * 1000
  }
}));
~~~

`sharedSessionStore` is a session store provided by the application; do not use the default MemoryStore in production. Do not declare `domain` so the cookie stays host-only. `SESSION_SECRET` must be a random secret, managed through a secret manager with a rotation process. In production, configure TLS and trusted proxies properly if HTTPS terminates at a reverse proxy; never trust `X-Forwarded-Proto` from arbitrary clients.

### Rotating the Session After Login

After successful username/password authentication, generate a new session identifier to prevent session fixation. With `express-session`, regenerate the session before storing identity data:

~~~javascript
app.post('/login', async (req, res, next) => {
  const user = await authenticateCredentials(req.body);
  if (!user) return res.sendStatus(401);

  req.session.regenerate((error) => {
    if (error) return next(error);

    req.session.userId = user.id;
    req.session.authenticatedAt = Date.now();

    req.session.save((saveError) => {
      if (saveError) return next(saveError);
      return res.sendStatus(204);
    });
  });
});
~~~

This is a simplified example; the application needs body validation, password attempt rate limiting, error handling, and appropriate CSRF protection. Regenerating creates a new session ID; the old session must no longer retain authenticated privileges. Also consider rotating the session after privilege changes or step-up authentication.

Never generate session IDs using timestamps, incrementing numbers, usernames, or `Math.random()`. Use a vetted session framework or a cryptographic random number generator with sufficient length and entropy.

## 5. Logout and Cookie Revocation

Deleting the cookie in the browser is not enough. The server must invalidate the corresponding session identifier in the session store so the old cookie cannot continue to be used.

Example:

~~~javascript
app.post('/logout', requireAuthenticatedUser, (req, res, next) => {
  req.session.destroy((error) => {
    if (error) return next(error);

    res.clearCookie('__Host-session', {
      path: '/',
      secure: true,
      httpOnly: true,
      sameSite: 'lax'
    });

    return res.sendStatus(204);
  });
});
~~~

Depending on your session framework version and middleware configuration, use the corresponding destroy/regenerate mechanism. Cookie deletion must match the name, host/domain, and path used when creating the cookie. For `__Host-session`, keep `Path=/` and do not add `Domain` when clearing it.

After logout, test both conditions: the browser no longer sends the session cookie, and the server rejects the old session ID if a client attempts to replay it. Logout responses should include `Cache-Control: no-store` where appropriate to avoid storing sensitive responses in shared caches.

## 6. Preventing CSRF for Cookie-Authenticated Requests

Browsers can automatically attach cookies to requests. Another website can try to induce the browser to send a request to an application where the user is logged in. SameSite reduces some cookie-sending contexts, but does not replace CSRF tokens and server-side checks.

For state-changing requests such as POST, PUT, PATCH, or DELETE, you can combine:

1. A session-bound CSRF token (synchronizer token) or an equivalent reviewed mechanism.
2. Exact `Origin` verification matching the application's origin for appropriate browser requests.
3. Fetch Metadata such as `Sec-Fetch-Site` as an additional signal to reject unexpected cross-site requests.
4. `SameSite=Lax` or `Strict` chosen per application flow.
5. Never performing state changes via GET.

Conceptual middleware example:

~~~javascript
const APP_ORIGIN = 'https://app.example.test';
const SAFE_METHODS = new Set(['GET', 'HEAD', 'OPTIONS']);

function protectStateChange(req, res, next) {
  if (SAFE_METHODS.has(req.method)) return next();

  if (req.get('Origin') !== APP_ORIGIN) {
    return res.sendStatus(403);
  }

  const token = req.body?.csrfToken;
  if (!verifyCsrfTokenForSession(token, req.session)) {
    return res.sendStatus(403);
  }

  const fetchSite = req.get('Sec-Fetch-Site');
  if (fetchSite === 'cross-site') {
    return res.sendStatus(403);
  }

  return next();
}
~~~

`verifyCsrfTokenForSession` is a function the application must implement: the token must be unpredictable, bound to the session, compared securely, and rejected outside policy. This is an illustrative example; explicitly handle missing `Origin` headers according to client types and API contracts. Never skip CSRF tokens just because `Sec-Fetch-Site` is absent on an older browser.

Never put CSRF tokens in URLs because URLs can appear in history, logs, referrers, or analytics systems. For cookie-authenticated applications, every state-changing endpoint must be evaluated for CSRF, including APIs called by JavaScript.

## 7. Cross-Origin and Subdomain Flows

Cookies, SameSite, CORS, and Fetch credentials solve different problems. For example, when `https://app.example.test` calls `https://api.example.test`:

- The two addresses are cross-origin because their hosts differ.
- They are usually same-site if they share scheme and registrable domain.
- Host-only cookies of `api.example.test` are sent only to the API host, not to `app.example.test`.
- With Fetch, cross-origin requests require `credentials: 'include'` if you want the browser to attach matching cookies.
- The API server needs CORS for the exact origin, e.g., `Access-Control-Allow-Origin: https://app.example.test`, `Access-Control-Allow-Credentials: true`, and `Vary: Origin`.
- CORS does not replace authorization or CSRF protection at the API.

Example request:

~~~javascript
const response = await fetch('https://api.example.test/account', {
  method: 'GET',
  credentials: 'include'
});
~~~

Never use `Access-Control-Allow-Origin: *` with credentials. If the API only needs to be called from one frontend, allowlist the exact origin and verify session permissions on the server.

### Login Flows via an Identity Provider

`SameSite=Strict` can prevent the session cookie from being sent when returning from an external website. `Lax` is generally better suited for OAuth/OIDC callbacks via top-level GET navigation. If using `response_mode=form_post` or a cross-site POST flow, Lax cookies may not be sent; design a short-lived transaction cookie and verify `state`/nonce per the protocol rather than downgrading the entire session cookie to a broad configuration without review.

If cookies are genuinely needed in a cross-site iframe, `SameSite=None; Secure` may be required, though browsers may block third-party cookies. Consider a first-party/BFF architecture or partitioned storage rather than assuming all browsers allow third-party cookies.

## 8. Cookie Partitioning and CHIPS

Cookies with the `Partitioned` attribute are stored partitioned by top-level site in browsers supporting CHIPS. This is useful for certain embedded services requiring per-parent-site state, such as customer support widgets.

Example configuration for a cookie used in a cross-site embedded context:

~~~http
Set-Cookie: __Secure-widget-session=opaque-value; Path=/; Max-Age=900; Secure; HttpOnly; SameSite=None; Partitioned
~~~

`Partitioned` requires `Secure`. `SameSite=None` allows the cookie in cross-site contexts per SameSite rules; browsers still apply their partitioning and privacy policies. Partitioned cookies are not a way to share primary login sessions across websites and do not replace server-side permission checks.

Use CHIPS only when an embedded feature explicitly requires it. Check browser support, how partitioned cookies are cleared, behavior when a user opens the same widget from two top-level sites, and cases where the browser blocks third-party cookies completely.

## 9. Inspecting Cookies with DevTools

In Chrome or Edge, open DevTools:

1. Select **Application** → **Storage** → **Cookies** and choose the application's origin.
2. Check the cookie name, Domain, Path, Expires/Max-Age, Secure, HttpOnly, SameSite, and Partitioned if present.
3. Select **Network**, perform a login, and open the login request's response.
4. Check `Set-Cookie` in response headers. If the browser rejected the cookie, inspect warnings or blocked reasons in DevTools.
5. Open subsequent requests and check that the `Cookie` header contains the proper session ID.
6. Run `document.cookie` in Console and confirm the `HttpOnly` session cookie does not appear.
7. Log out, reload the page, and check that the cookie is removed; replay an old request to confirm the server revoked the session.

You can quickly inspect headers with curl in a test environment:

~~~bash
curl -sS -D - -o /dev/null https://app.example.test/login
~~~

`curl` shows which headers the server sent, but does not simulate full browser cookie policies, SameSite, third-party cookie blocking, or CORS. Additional testing in real browsers is required.

Note: `document.cookie` does not display HttpOnly cookies. This is expected behavior, not evidence that the cookie was not set. DevTools and browser context APIs can display HttpOnly cookies for diagnostic purposes.

## 10. Automating Tests with Playwright

The following example assumes test fixtures have logged in to `https://app.example.test` and the server issued `__Host-session`:

~~~javascript
import { test, expect, request } from '@playwright/test';

test('session cookie has secure attributes and is hidden from page JavaScript', async ({ page, context }) => {
  await loginAsTestUser(page);

  const cookies = await context.cookies('https://app.example.test');
  const sessionCookie = cookies.find((cookie) => cookie.name === '__Host-session');

  expect(sessionCookie).toBeTruthy();
  expect(sessionCookie.secure).toBe(true);
  expect(sessionCookie.httpOnly).toBe(true);
  expect(sessionCookie.sameSite).toBe('Lax');
  expect(sessionCookie.path).toBe('/');

  const visibleCookies = await page.evaluate(() => document.cookie);
  expect(visibleCookies).not.toContain('__Host-session=');
});

test('logout removes the browser cookie and invalidates the server session', async ({ page, context }) => {
  await loginAsTestUser(page);

  const before = await context.cookies('https://app.example.test');
  const oldSession = before.find((cookie) => cookie.name === '__Host-session');
  expect(oldSession).toBeTruthy();

  await logoutWithCsrf(page);

  const after = await context.cookies('https://app.example.test');
  expect(after.some((cookie) => cookie.name === '__Host-session')).toBe(false);

  // Use an isolated API request context to replay the old cookie kept in test memory.
  const replayContext = await request.newContext({
    baseURL: 'https://app.example.test'
  });
  const replay = await replayContext.get('/api/account', {
    headers: { Cookie: `__Host-session=${oldSession.value}` }
  });
  expect(replay.status()).toBe(401);
  await replayContext.dispose();
});
~~~

`loginAsTestUser` and `logoutWithCsrf` are project test helpers; the logout helper must obtain and send a valid CSRF token. Import `request` alongside `test` and `expect` from `@playwright/test`. The isolated API request context in the example does not share the browser's cookie jar; the test explicitly replays the old session value retained in memory to prove the server revoked the session. Never print this value to logs or artifacts.

Additional tests should verify:

- The `__Host-session` cookie is rejected by the browser if the server attempts to set `Domain` or a `Path` other than `/`.
- The cookie is not sent over HTTP and appears only over HTTPS.
- The host-only cookie is not sent to other subdomains.
- Cross-site requests in iframes and form POSTs do not receive cookies according to the chosen SameSite configuration.
- Same-site yet cross-origin requests properly send cookies when Fetch uses `credentials: 'include'` and CORS is configured accurately.
- Browsers that do not support or block third-party cookies still have a safe product fallback.

## 11. Practical Test Matrix

| Scenario | How to Execute | Expected Result |
|---|---|---|
| HTTPS | Log in over HTTPS | Browser stores and sends Secure cookie |
| HTTP | Test on HTTP endpoint in test environment | Secure cookie is not sent over HTTP |
| JavaScript | Run `document.cookie` | Cannot read HttpOnly session cookie |
| Host-only | Call another subdomain | Cookie is not sent to other hosts |
| Prefix | Try setting `__Host-session` with Domain or Path other than `/` | Prefix-supporting browsers reject invalid cookie |
| SameSite Strict | Navigate from external site to application | Cookie is not sent in Strict-restricted cross-site contexts |
| SameSite Lax | Top-level GET navigation from external site | Cookie may be sent per Lax rules; test target browsers |
| SameSite Lax + POST | Send cross-site form POST | Lax cookie is not expected to be sent in standard cross-site POST flows |
| SameSite None | Test cross-site context | Cookie requires Secure; browsers may still block third-party cookies |
| CSRF token | Send POST missing token or with wrong token | Server rejects request |
| Session fixation | Capture session ID before login then log in | Server issues new session ID; old ID has no authenticated privileges |
| Logout | Log out then replay old session | Browser deletes cookie and server rejects old session |
| Expiration | Wait for TTL expiry or revoke session on server | Session expires or is revoked even if client retains old cookie |
| Multiple browsers | Run on Chromium, Firefox, Safari, and supported browsers | Attributes and authentication flows work per published matrix |

Never test by copying real cookies into logs or sharing them in tickets. If replay testing is required, use short-lived test sessions in an isolated environment and revoke them immediately after completion.

## 12. Common Misconfigurations

| Mistake | Risk | Fix |
|---|---|---|
| Missing `Secure` | Cookie can be sent over HTTP | Enable HTTPS and set Secure; deploy HSTS appropriately |
| Missing `HttpOnly` on session cookie | JavaScript can directly read cookie | Enable HttpOnly; still address XSS and session privileges |
| Using `SameSite=None` for all cookies | Broadens cross-site cookie transmission | Choose Strict/Lax per flow; use None only when required |
| Unnecessarily setting `Domain=example.test` | Cookie is shared across multiple subdomains | Omit Domain to create a host-only cookie |
| Using `Path` as a security boundary | Applications on same host may not be isolated as expected | Separate hosts or enforce server-side controls; use Path only for functional scoping |
| Static session ID after login | Vulnerable to session fixation | Regenerate session after authentication and privilege changes |
| Deleting only the cookie on logout | Server-side session may remain valid | Revoke session in store then delete cookie |
| No CSRF token because SameSite is used | Same-site requests from subdomains or special flows may still occur | Add CSRF tokens and Origin/Fetch Metadata checks |
| Treating JWT cookies as confidential | JWT payloads can usually be decoded; tokens can be replayed | Limit TTL, verify signatures/claims, revoke, and store no secrets in payload |
| Merging multiple `Set-Cookie` headers comma-separated | Cookies can be parsed incorrectly, especially when Expires contains commas | Send multiple separate `Set-Cookie` headers |

## 13. Integrated Exercise

Implement a login flow for `app.example.test` with the following requirements:

1. The server generates a random session ID and stores session state in a server-side store.
2. The cookie is named `__Host-session`, has no `Domain`, `Path=/`, `Secure`, `HttpOnly`, `SameSite=Lax`, and a 30-minute TTL.
3. The session ID is regenerated after successful login.
4. Every state-changing request requires a session-bound CSRF token; validate exact Origin and Fetch Metadata when present.
5. Logout revokes the session on the server, clears the cookie with matching name/path, and returns a non-cached response.
6. APIs check user and object authorization; do not use role data from the browser.
7. Test on at least two browser engines and one private browsing mode if within supported scope.

### Required Submissions in the Exercise Environment

- Redacted `Set-Cookie` header of the login response, containing no real session value.
- DevTools screenshots or logs demonstrating Secure, HttpOnly, SameSite, Path, and host-only scope.
- Verification output showing `document.cookie` cannot read the session cookie.
- Evidence that the session ID changes after login and the old ID is rejected.
- Evidence that logout deletes the cookie and revokes the server-side session.
- CSRF test results with a valid token, missing token, and invalid token.
- Test results for subdomains, cross-site navigation, form POST, and browser compatibility.
- Notes on flows requiring SameSite exceptions, such as OAuth callbacks or embedded widgets, with rationale and compensating protections.

## Completion Checklist

- [ ] Session cookie uses an appropriate prefix, preferring `__Host-` when architecture satisfies requirements.
- [ ] Cookie has `Secure`, `HttpOnly`, flow-appropriate `SameSite`, and `Path=/` for `__Host-`.
- [ ] `Domain` is omitted if cookie sharing across subdomains is not needed.
- [ ] Session ID is random, opaque, server-stateful, and supports TTL/revocation.
- [ ] Session is regenerated after login and privilege changes.
- [ ] Logout revokes the server-side session and deletes the cookie with exact scope.
- [ ] CSRF tokens and request validation are enforced for all state-changing operations.
- [ ] GET is never used to modify data.
- [ ] CORS, Fetch credentials, and SameSite are distinguished in cross-origin designs.
- [ ] Third-party cookies and CHIPS are evaluated separately if the app has embedded content.
- [ ] DevTools confirms response and request cookies match design.
- [ ] Automated tests verify attributes, HttpOnly, rotation, logout, and replay.
- [ ] Tested on target browsers and applicable private modes.
- [ ] No real cookie values, session IDs, or tokens stored in logs or shared evidence.

## Self-Check Questions

1. What is the difference between a host-only cookie and a cookie with `Domain`?
2. Why should `Path` not be used as a security boundary between two applications on the same host?
3. What does `HttpOnly` prevent, and what does it not prevent when an application has XSS?
4. When should `SameSite=Strict`, `Lax`, or `None` be chosen?
5. Why must a `__Host-` cookie omit `Domain` and require `Path=/`?
6. Why must logout revoke the session on the server instead of only clearing the cookie in the browser?
7. How do CORS, SameSite, and CSRF tokens solve different problems?
8. Why must requests from a same-site subdomain still be considered in the CSRF threat model?

Secure cookies result from both browser configuration and server-side session management. Choosing the right host scope, enabling protective attributes, rotating and revoking sessions, enforcing CSRF checks, and testing in real browsers reduces the risk of session abuse. Document verified configurations and re-run the test suite whenever domains, subdomains, login flows, reverse proxies, or browser cookie policies change.
