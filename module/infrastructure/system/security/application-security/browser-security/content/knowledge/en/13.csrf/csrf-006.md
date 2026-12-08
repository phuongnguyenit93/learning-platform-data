# Double-Submit Cookie: Defending Against CSRF with Cookie and Request Tokens

> **Chapter:** CSRF  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses with CSP, Trusted Types, security headers, and verifying real-world behavior.

**Double-submit cookie** is a Cross-Site Request Forgery (CSRF) defense pattern: the server sets a token in a cookie, then requires the client to send back the same token in another part of the request—typically a custom header or a form field. The server processes a state-changing operation only if both values match and the token is valid.

This pattern leverages the fact that browsers automatically send cookies within matching scope, whereas cross-origin pages cannot read the application's cookies to copy the token into a header. However, a naive implementation can be bypassed if an attacker injects a cookie of the same name from a sibling subdomain or controls the cookie value. Therefore, modern systems should use **signed double-submit tokens bound to the login session**, restrict cookies with the `__Host-` prefix, and combine additional request-validation layers.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain CSRF and the principle behind double-submit cookies.
2. Distinguish naive double-submit from signed/session-bound double-submit.
3. Design a flow where a cookie token is readable by JavaScript and the request token is sent in a custom header.
4. Explain why `HttpOnly`, `SameSite`, CORS, and SOP do not fully replace CSRF tokens.
5. Identify how cookie injection/tossing and duplicate cookies can break naive double-submit.
6. Generate HMAC tokens bound to a session, validate using safe comparison, and reject malformed tokens.
7. Manage tokens during login, session rotation, logout, and privilege changes.
8. Verify double-submit flows locally using DevTools and Node.js.

## 1. CSRF and Why Tokens Are Needed

### 1.1 The Browser Automatically Sends Credentials

Suppose a user logs into `https://bank.example`. The browser stores the session cookie:

~~~http
Set-Cookie: __Host-session=RANDOM_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

When the user visits another malicious site, that site can try to make the browser send a request to the bank:

~~~html
<form action="https://bank.example/transfer" method="POST">
  <input type="hidden" name="to" value="attacker">
  <input type="hidden" name="amount" value="1000">
  <button>Continue</button>
</form>
<script>
  document.forms[0].submit();
</script>
~~~

If the cookie is attached and the server relies solely on the session cookie to authenticate, the server can mistake the request as user-initiated. This is CSRF: an attacker exploits **credentials automatically attached by the browser** to trigger unwanted operations.

`SameSite` mitigates certain cases, yet does not solve every flow—especially same-site requests from sibling subdomains, `SameSite=None` cookies, legacy endpoints, or architectures requiring legitimate cross-site navigation.

### 1.2 SOP Does Not Block All Cross-Origin Requests

The Same-Origin Policy normally prevents JavaScript on external sites from reading the bank's responses or DOM. However, SOP does not prohibit all cross-origin form submissions or navigations. A request can reach the server even when external scripts cannot read the response.

Hence, one cannot conclude "CORS blocks reading the response, so CSRF cannot happen." The server must inspect state-changing requests using an appropriate anti-CSRF mechanism.

### 1.3 CSRF Tokens Prove Request Access to the Token

A cross-origin page cannot arbitrarily read the bank's cookies via JavaScript due to SOP. If the application requires the request to also carry a token that only legitimate pages can obtain, an attacking page cannot easily craft a valid request.

With double-submit cookies, the token is transmitted in two places:

- A cookie set by the server and automatically attached by the browser.
- A header or form field actively added by the application's JavaScript.

The server checks that both values match, then verifies the token per design. The session cookie identifies the login session; the CSRF token proves the request had access to supply the token from the application's origin.

## 2. Double-Submit Cookie Principle

### 2.1 Two Copies of One Token

The server generates a random token and sets a cookie:

~~~http
Set-Cookie: __Host-csrf=RANDOM_CSRF_TOKEN; Path=/; Secure; SameSite=Lax
~~~

The CSRF cookie **does not set `HttpOnly`** in the common SPA pattern, because same-origin JavaScript needs to read the token to place it into a request header. The session cookie must still be `HttpOnly`.

The client reads the cookie and sends it back:

~~~js
function readCookie(name) {
  const prefix = name + '=';
  const item = document.cookie
    .split('; ')
    .find(part => part.startsWith(prefix));

  return item ? decodeURIComponent(item.slice(prefix.length)) : null;
}

async function updateProfile(payload) {
  const token = readCookie('__Host-csrf');
  if (!token) throw new Error('Missing CSRF token');

  return fetch('/api/profile', {
    method: 'PATCH',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRF-Token': token
    },
    body: JSON.stringify(payload)
  });
}
~~~

When the browser sends the request, the `__Host-csrf` cookie goes along automatically; JavaScript attaches the `X-CSRF-Token` header. The server compares the two values.

### 2.2 Processing Flow

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Same-Origin App
    participant S as Server
    B->>A: Load application page
    A->>S: GET page / token-issuing endpoint
    S-->>B: Set-Cookie __Host-csrf=TOKEN
    Note over B: Cookie stored; readable by same-origin JS
    B->>S: PATCH /api/profile
    Note over B,S: Cookie __Host-csrf auto-sent<br/>Header X-CSRF-Token added by JS
    S->>S: Verify session, cookie token, and header token
    alt Valid token
        S-->>B: Execute operation
    else Missing or invalid token
        S-->>B: 403 Forbidden
    end
~~~

### 2.3 Why Send the Token in Two Locations?

If the server checked only the cookie, the browser would send cookies automatically on cross-site requests according to cookie policy and CSRF could still happen. When the server also requires a header or field containing the exact same token, external pages usually cannot read the cookie to retrieve that value.

For cross-origin custom headers, browsers typically trigger a CORS preflight; however, preflight must not be treated as the sole defense. Configure CORS strictly and keep server-side CSRF token verification in place.

## 3. Naive Double-Submit Cookie

### 3.1 Basic Implementation

The simple pattern creates a random token, sets a cookie, and requires the client to return it:

~~~http
Set-Cookie: csrf_token=RANDOM_VALUE; Path=/; Secure; SameSite=Lax
~~~

Server:

~~~js
function verifyNaiveDoubleSubmit(req) {
  const cookieToken = req.cookies.csrf_token;
  const requestToken = req.get('X-CSRF-Token');

  return Boolean(cookieToken) &&
    Boolean(requestToken) &&
    cookieToken === requestToken;
}
~~~

This is straightforward to implement, yet relies on a critical assumption: **the attacker cannot set or overwrite the application's token cookie**.

### 3.2 Cookie Injection Breaks That Assumption

If the application sets a cookie named `csrf_token` with a broad `Domain`, a sibling subdomain can set a cookie with the same name:

~~~http
Set-Cookie: csrf_token=ATTACKER_KNOWN_VALUE; Domain=example.com; Path=/; Secure; SameSite=Lax
~~~

The browser may send both the legitimate cookie and the attacker-planted cookie to the application. If the server/parser picks the attacker-controlled value, the attacker already knows the value to send in the header.

In certain setups, an attacker can force the browser to send a known token cookie and craft a request containing that same value. Then checking `cookie token == header token` fails to prove the token was issued by a trusted server for the user's session.

Common causes:

- The CSRF cookie uses `Domain=example.com` while a sibling subdomain is untrusted.
- The parser selects the first or last value when duplicate cookies appear.
- The server does not bind the token to the current session.
- The application trusts a cookie token merely because the browser sent it.
- CORS/credentials settings let untrusted origins read responses or extract tokens.

### 3.3 Host-Only Cookies Shrink the Attack Surface

Omit `Domain` to create a host-only cookie. For JavaScript-readable CSRF cookies over HTTPS, use the `__Host-` prefix:

~~~http
Set-Cookie: __Host-csrf=RANDOM_VALUE; Path=/; Secure; SameSite=Lax
~~~

`__Host-` requires `Secure`, `Path=/`, and no `Domain`. A sibling subdomain cannot set a domain-wide `__Host-csrf` cookie for the parent domain in prefix-supporting browsers. If the sibling omits `Domain`, the cookie applies only to the sibling host and is not sent to the app host.

This prefix mitigates cookie tossing, yet does not verify the token itself or replace server-side validation.

## 4. Signed Double-Submit Cookie Bound to the Session

### 4.1 Why Is a Signature Needed?

To defeat cookie injection, the token should include an authenticator computed with a secret key known only to the server. The signature must bind to the **current session**, not merely sign an arbitrary nonce.

A common design:

~~~text
nonce      = random 256-bit value
signature  = HMAC-SHA-256(server_secret, session_id || separator || nonce)
token      = base64url(nonce) + "." + base64url(signature)
~~~

The server verifies:

1. Is there a valid, authenticated session?
2. Do the CSRF cookie and request token have identical values?
3. Does the token have the expected structure and length?
4. Is the HMAC signature valid for the current session?

Even if an attacker plants a known nonce, they cannot forge a valid signature without knowing the server secret. Because the token is bound to the session, a signature harvested from another session cannot be used against the victim's session.

### 4.2 Creating Tokens with Node.js Crypto

Illustrative helper example:

~~~js
import {
  createHmac,
  randomBytes,
  timingSafeEqual
} from 'node:crypto';

const csrfSecret = process.env.CSRF_HMAC_SECRET;

if (!csrfSecret || Buffer.byteLength(csrfSecret) < 32) {
  throw new Error('CSRF_HMAC_SECRET must contain at least 32 bytes');
}

function signCsrfNonce(sessionId, nonce) {
  return createHmac('sha256', csrfSecret)
    .update(sessionId, 'utf8')
    .update('\0')
    .update(nonce, 'utf8')
    .digest();
}

function createCsrfToken(sessionId) {
  const nonce = randomBytes(32).toString('base64url');
  const signature = signCsrfNonce(sessionId, nonce)
    .toString('base64url');

  return nonce + '.' + signature;
}
~~~

The nonce carries 256 bits of entropy from a CSPRNG. The HMAC secret must be managed as a server secret: stored in a secret manager or protected environment variable, never hardcoded in source, never sent to the browser, and governed by a rotation process.

The null-byte separator establishes an unambiguous boundary between `sessionId` and `nonce` in the signed input. In production implementations, include a token version if you plan to change formats or rotate secrets.

### 4.3 Verifying Tokens

~~~js
function verifyCsrfToken(sessionId, token) {
  if (typeof token !== 'string') return false;

  const parts = token.split('.');
  if (parts.length !== 2) return false;

  const [nonce, encodedSignature] = parts;

  // Unpadded 32-byte base64url is 43 characters.
  if (!/^[A-Za-z0-9_-]{43}$/.test(nonce)) return false;
  if (!/^[A-Za-z0-9_-]{43}$/.test(encodedSignature)) return false;

  const received = Buffer.from(encodedSignature, 'base64url');
  const expected = signCsrfNonce(sessionId, nonce);

  if (received.length !== expected.length) return false;
  return timingSafeEqual(received, expected);
}
~~~

`timingSafeEqual` compares signatures in timing-resistant fashion compared to standard string equality. Check lengths beforehand because the function requires equal-length buffers.

The token is bound to the session ID. If the session changes after login, logout/login, or rotation, old tokens are no longer valid for the new session.

### 4.4 Comparing Cookie Token with Request Token

The server must extract exactly one CSRF cookie and one header token. Example logic:

~~~js
function constantTimeStringEqual(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string') return false;

  const left = Buffer.from(a, 'utf8');
  const right = Buffer.from(b, 'utf8');

  if (left.length !== right.length) return false;
  return timingSafeEqual(left, right);
}

function getUniqueCookieValue(rawHeader, expectedName) {
  const values = [];

  for (const part of (rawHeader || '').split(';')) {
    const item = part.trim();
    const separator = item.indexOf('=');
    if (separator < 0) continue;

    const name = item.slice(0, separator).trim();
    const value = item.slice(separator + 1).trim();
    if (name === expectedName) values.push(value);
  }

  // Base64url tokens contain no semicolons; reject missing or duplicate cookies.
  return values.length === 1 ? values[0] : null;
}

function verifyDoubleSubmit(req) {
  const sessionId = req.session?.id;
  if (!sessionId) return false;

  const cookieToken = getUniqueCookieValue(
    req.headers.cookie,
    '__Host-csrf'
  );
  const headerToken = req.get('X-CSRF-Token');

  if (!constantTimeStringEqual(cookieToken, headerToken)) {
    return false;
  }

  return verifyCsrfToken(sessionId, cookieToken);
}
~~~

This helper illustrates validating exactly one base64url-formatted cookie token; production code should use a vetted cookie parser and define explicit duplicate handling. The session must still be authenticated before verifying the token. Never silently pick the first or last cookie.

For traditional forms, the token can be sent in a hidden field instead of a custom header. The server still matches the field value against the cookie and verifies the signature. Never accept tokens via query strings, as URLs can be logged in browser history, server logs, or `Referer` headers.

## 5. CSRF Cookies and Session Cookies Should Have Different Attributes

### 5.1 Session Cookies Typically Require HttpOnly

Example:

~~~http
Set-Cookie: __Host-session=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The session cookie holds a credential that JavaScript has no need to read directly. `HttpOnly` reduces the chance of XSS exfiltrating the session ID, though XSS can still make same-origin requests under the user's privileges.

### 5.2 CSRF Cookies Usually Must Be Readable by JavaScript

In double-submit SPAs, JavaScript needs to read the token cookie to send it in a header. Thus, the CSRF cookie is typically **not `HttpOnly`**:

~~~http
Set-Cookie: __Host-csrf=SIGNED_TOKEN; Path=/; Secure; SameSite=Lax
~~~

The token is not a session credential and must not grant account access on its own. It is an anti-CSRF proof bound to the session.

If security requirements forbid JavaScript from reading token cookies, use a synchronizer token or a token-issuing endpoint returning the token in a response body or meta tag and store it in application memory; never try to read an `HttpOnly` cookie from JavaScript.

### 5.3 SameSite Helps, Yet Does Not Replace Tokens

| Attribute | Role | Limitation |
|---|---|---|
| `SameSite=Strict` | Restricts cookies in many cross-site contexts | Can impact external links/SSO flows; same-site sibling subdomains are not treated as cross-site |
| `SameSite=Lax` | Allows certain safe top-level navigations like GET | Does not block all CSRF, especially side-effecting GETs |
| `SameSite=None; Secure` | Allows cookies in cross-site contexts when permitted by the browser | Expands CSRF surface; third-party cookies may be blocked |
| `Secure` | Sends cookies only over secure connections per browser rules | Does not prevent CSRF |
| `HttpOnly` | Prevents JavaScript from reading the session cookie | Does not block requests initiated by XSS |

Do not set `SameSite=None` merely to "fix" missing cookies without understanding cross-site flows. Evaluate SSO, iframes, payment flows, and third-party cookie policies.

## 6. CORS, Origin, and Fetch Metadata as Supporting Layers

### 6.1 Custom Headers and CORS

Custom headers such as `X-CSRF-Token` are not CORS-safelisted headers. If cross-origin JavaScript attempts to send this header, the browser typically triggers a preflight. The API should allow only the exact frontend origin in its CORS allowlist.

Preflight response example:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Never use a wildcard origin when requests include credentials. Never reflect arbitrary `Origin` headers. CORS does not replace tokens because HTML forms and other navigation requests can still be sent without permission to read responses.

### 6.2 Origin Checks

For state-changing endpoints, the server can validate `Origin` when present:

- Accept exact origins listed in the frontend allowlist.
- Reject invalid or unexpected origins.
- Explicitly define how missing headers or `null` values are handled.
- Never use prefix/suffix string matching.
- Never treat `Origin` as authentication; non-browser clients can spoof the header.

For requests from opaque origins, the header may serialize to `null`. Never allowlist `null` to accommodate a specific widget or iframe; many unrelated opaque contexts produce the same value.

### 6.3 Fetch Metadata

`Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` headers help the server recognize request context. For example, sensitive endpoints can reject cross-site requests inconsistent with their functionality.

However, Fetch Metadata may be absent in legacy clients or non-browser requests; it does not replace CSRF tokens, authentication, or authorization. Identify valid flows such as login callbacks, payments, or external forms before applying blocking policies.

## 7. Common Implementation Pitfalls

### 7.1 Broad Domain on the CSRF Cookie

A `csrf_token` cookie with `Domain=example.com` lets sibling subdomains set cookies with the same name. Use host-only cookies and the `__Host-` prefix to constrain scope.

### 7.2 Static or Predictable Tokens

Tokens such as `csrf=123`, usernames, timestamps, or hardcoded strings lack necessary randomness. Use high-entropy CSPRNG nonces or tokens signed with a server secret and bound to the session.

### 7.3 Comparing Two Values Without Authenticating Origin

Naive double-submit checks only cookie/header equality. If an attacker can plant a cookie, they can resend the same value. Signed/session-bound tokens verify that the server generated the token for that exact session.

### 7.4 Parsers Picking One Cookie on Duplicates

Two cookies with the same name can appear in raw headers. The server receives no `Domain`/`Path` metadata to tell them apart. Reject duplicate CSRF and session cookies; never rely on order.

### 7.5 Overly Broad CORS

Allowing any origin with credentials or reflecting `Origin` can let untrusted origins read tokens or responses. Allow only exact frontends, inspect preflights, and never pair `Access-Control-Allow-Origin: *` with credentials.

### 7.6 Assuming HttpOnly on the CSRF Cookie Is Safer

Double-submit SPAs require JavaScript to read the token cookie and place it in a header. Setting `HttpOnly` prevents JS from reading it and breaks the flow. Keep the session cookie `HttpOnly`. If JS must not read cookies, use synchronizer tokens or a token-issuing endpoint.

### 7.7 CSRF Tokens Do Not Defend Against XSS

If an attacker runs script inside the application's origin, that script can read the CSRF cookie, call the token endpoint, or issue requests with valid tokens. Prevent XSS via output encoding, sanitization, CSP, Trusted Types where suitable, and DOM data controls.

## 8. Token Lifecycle

### 8.1 Issuing Tokens

Tokens can be issued alongside HTML pages or via a same-origin endpoint:

~~~http
GET /api/csrf-token HTTP/1.1
Host: app.example.com
Cookie: __Host-session=...
~~~

The server authenticates the session, creates or retrieves the session-bound token, and sets the `__Host-csrf` cookie. When returning tokens in response bodies, apply appropriate caching rules such as `Cache-Control: no-store` and avoid shared caching across users.

### 8.2 On Login and Privilege Elevation

After successful login, the server should rotate the session ID. The CSRF token must be regenerated or re-signed for the new session ID. Never retain a token bound to a pre-auth session and reuse it in an authenticated session.

Similarly, when switching accounts, changing permissions, or re-authenticating, consider rotating both the token and session per policy.

### 8.3 On Logout

Logout must revoke the server-side session and clear both the session cookie and CSRF cookie with matching scope:

~~~http
Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: __Host-csrf=; Max-Age=0; Path=/; Secure; SameSite=Lax
~~~

Never clear only the CSRF cookie while leaving the old session active and calling it a logout. If the server still accepts the session ID, subsequent requests may remain authenticated.

### 8.4 Multiple Tabs and Token Rotation

Rotating the token after every request can leave other tabs holding stale tokens and failing valid requests. Consider tokens stable for the session lifetime, controlled grace periods, or a CSRF token refresh flow. Never sacrifice session binding merely to avoid synchronization bugs.

## 9. Hands-On Lab: Testing Signed Double-Submit with Node.js

This lab uses Node.js `crypto` with no external packages. It demonstrates token creation, token verification, session-binding enforcement, and cookie/header mismatch detection. Do not use real secrets or sessions.

### 9.1 Create `double-submit-lab.mjs`

~~~js
import {
  createHmac,
  randomBytes,
  timingSafeEqual
} from 'node:crypto';

const secret = randomBytes(32);

function sign(sessionId, nonce) {
  return createHmac('sha256', secret)
    .update(sessionId, 'utf8')
    .update('\0')
    .update(nonce, 'utf8')
    .digest();
}

function createToken(sessionId) {
  const nonce = randomBytes(32).toString('base64url');
  const mac = sign(sessionId, nonce).toString('base64url');
  return nonce + '.' + mac;
}

function verifyToken(sessionId, token) {
  if (typeof token !== 'string') return false;

  const parts = token.split('.');
  if (parts.length !== 2) return false;

  const [nonce, encodedMac] = parts;
  if (!/^[A-Za-z0-9_-]{43}$/.test(nonce)) return false;
  if (!/^[A-Za-z0-9_-]{43}$/.test(encodedMac)) return false;

  const supplied = Buffer.from(encodedMac, 'base64url');
  const expected = sign(sessionId, nonce);

  if (supplied.length !== expected.length) return false;
  return timingSafeEqual(supplied, expected);
}

function equalToken(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string') return false;

  const left = Buffer.from(a, 'utf8');
  const right = Buffer.from(b, 'utf8');
  if (left.length !== right.length) return false;

  return timingSafeEqual(left, right);
}

const sessionA = 'demo-session-A';
const sessionB = 'demo-session-B';
const tokenA = createToken(sessionA);

console.log('valid for A:', verifyToken(sessionA, tokenA));
console.log('valid for B:', verifyToken(sessionB, tokenA));
console.log('cookie/header equal:', equalToken(tokenA, tokenA));
console.log('mismatched value:', equalToken(tokenA, tokenA + 'x'));

const attackerToken = createToken('attacker-session');
console.log('attacker token valid for victim session:',
  verifyToken(sessionA, attackerToken));
~~~

Run:

~~~bash
node double-submit-lab.mjs
~~~

Expected output:

~~~text
valid for A: true
valid for B: false
cookie/header equal: true
mismatched value: false
attacker token valid for victim session: false
~~~

### 9.2 What to Observe

- The token is valid for session A, yet invalid for session B.
- Changing one character invalidates the signature.
- Cookie and header values must match exactly.
- A token generated for an attacker's session cannot be used with the victim's session.
- The secret lives exclusively on the server; never put secrets in cookies or JavaScript.

### 9.3 Testing the Browser Flow

In a test application you control:

1. Log in with a demo account and inspect `__Host-session` and `__Host-csrf` cookies.
2. Verify the session cookie is `HttpOnly`; the CSRF cookie is readable by JavaScript and has no `Domain`.
3. Send a valid `PATCH` request and confirm the `X-CSRF-Token` header matches the cookie.
4. Omit the header or alter one character of the token; the server must return `403` and make no data changes.
5. Send duplicate CSRF cookies with the same name; the server must reject ambiguous requests.
6. Log out, confirm the session is revoked, and confirm both cookies are cleared with the proper scope.
7. Send a request from an origin outside the allowlist; verify CORS, `Origin` checks, and CSRF middleware behave according to policy.

Do not use extensions that disable SOP/CORS, and never test against accounts or systems you do not own.

## 10. Diagnostics

| Symptom | Potential Cause | Remediation |
|---|---|---|
| SPA requests always fail with 403 CSRF | Unreadable token cookie, missing header, or stale token | Check cookie scope, JS token reading, and request headers |
| Cookie token and header differ | Multiple tabs, token rotation, duplicate parser issue, or inconsistent encoding | Standardize token format, define rotation policy, and reject duplicates |
| Naive double-submit bypassed | Attacker can inject a cookie with the same name | Use host-only `__Host-` and signed session-bound tokens |
| CSRF cookie not stored | `__Host-` prefix missing `Secure`/`Path=/` or includes `Domain` | Satisfy prefix rules and HTTPS |
| CORS preflight fails | Origin/method/header missing from allowlist | Allow the exact frontend, methods, and required headers |
| `SameSite` fails to block sibling requests | Siblings share the same site | Enforce origin and token checks; never treat `SameSite` as a subdomain boundary |
| Old token persists after login | Token not bound to new session or not rotated | Regenerate after login/rotation and bind to the new session |
| Logout leaves old requests succeeding | Server-side session not revoked | Revoke the session; cookie deletion is merely client-side |
| XSS still executes valid requests | CSRF does not defend against same-origin scripts | Defend against XSS with encoding, CSP, Trusted Types, and sanitization |

## 11. Self-Check Questions

**Question 1.** What must the server verify in a double-submit cookie pattern?

**Answer:** The cookie token and the token in the header/form field must match; in a signed double-submit design, the token must also carry a valid signature bound to the current session.

**Question 2.** Why might checking only `cookieToken === headerToken` be insufficient?

**Answer:** If an attacker can inject a cookie with the same name and knows its value, they can send that exact value in the header. Host-only cookies/prefixes and signed, session-bound tokens are required.

**Question 3.** Why is the CSRF cookie in an SPA usually not `HttpOnly`?

**Answer:** Same-origin JavaScript needs to read the token to add it to a custom header. The session cookie should remain `HttpOnly`. If JS should not read cookies, use synchronizer tokens or a token endpoint.

**Question 4.** Should `Domain=example.com` be set on a CSRF cookie for `app.example.com`?

**Answer:** No, unless sharing is strictly required. A broad `Domain` allows sibling subdomains to set cookies of the same name. Prefer host-only and the `__Host-` prefix.

**Question 5.** Does `__Secure-csrf` guarantee host-only scope?

**Answer:** No. `__Secure-` requires `Secure` yet still permits `Domain`. Only `__Host-` requires `Secure`, `Path=/`, and forbids `Domain`.

**Question 6.** How does signed double-submit bind a token to a session?

**Answer:** The server generates a random nonce and an HMAC over the session ID and nonce. The server verifies the signature using its private secret; tokens from other sessions fail validation.

**Question 7.** Does `SameSite=Strict` render CSRF tokens unnecessary in every application?

**Answer:** No. Sibling subdomains can be same-site; authentication flows, `None` cookies, legacy endpoints, and other requests still apply. Defenses must account for specific architectures and endpoints.

**Question 8.** Does CORS preflight replace CSRF tokens?

**Answer:** No. Cross-origin forms/navigations can send requests without needing permission to read the response. Preflight applies only to CORS requests that trigger preflight.

**Question 9.** Why should tokens be rotated after login?

**Answer:** Sessions typically change upon authentication. Tokens bound to old sessions must not be reused in new sessions; rotation prevents pre-auth tokens from remaining valid inside authenticated sessions.

**Question 10.** Do CSRF tokens prevent XSS?

**Answer:** No. Same-origin scripts can read tokens and send valid requests. Separate XSS defenses are required via output encoding, CSP, Trusted Types, and sanitization.

## 12. Implementation Checklist

Before deploying double-submit cookies, verify:

1. **Cookie scope:** CSRF cookie is host-only without `Domain`; prefer the `__Host-` prefix over HTTPS.
2. **Session binding:** use signed double-submit with HMAC/session binding or a suitable synchronizer token.
3. **Entropy:** nonces come from a CSPRNG with sufficient length; the HMAC secret stays strictly server-side.
4. **Duplicate handling:** reject duplicate token or session cookies; never pick first/last.
5. **Cookie flags:** session cookie has appropriate `Secure`, `HttpOnly`, `SameSite`; omit `HttpOnly` on CSRF cookies only when JS must read them.
6. **Request transport:** send tokens in custom headers or form fields; avoid query strings.
7. **Server validation:** verify session, cookie/header equality, HMAC, and business authorization before altering state.
8. **Origin/CORS:** exact allowlist; never trust `null` `Origin`; never reflect arbitrary `Origin`.
9. **Fetch Metadata/SameSite:** use as supporting layers and account for valid flows.
10. **Lifecycle:** rotate tokens after login/session rotation; revoke sessions on logout; clear cookies with matching scope.
11. **XSS:** understand that XSS can bypass CSRF tokens; defend against XSS independently.
12. **Testing:** test missing tokens, invalid tokens, cross-session tokens, duplicate cookies, cross-origin requests, and logout.

**Key Takeaway:** Double-submit cookies are secure only when attackers cannot plant or predict the token. Use **host-only `__Host-` cookies**, random tokens **signed and bound to the session**, reject duplicates, and verify server-side. `SameSite`, CORS, `Origin`, and Fetch Metadata reinforce defense, yet do not replace token verification and authorization.

## References

- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265)
- [MDN — Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy)
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS)
