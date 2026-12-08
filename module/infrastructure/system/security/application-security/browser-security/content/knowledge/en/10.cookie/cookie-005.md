# Expires and Max-Age: Secure Cookie Lifetime Control

> **Chapter:** Cookie  
> **Course:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origin, cookie, and web application to understand Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and verifying real-world behavior.

Cookies are commonly used to maintain login state, remember UI preferences, analyze session visits, or store a short-lived identifier. The two attributes **`Expires`** and **`Max-Age`** tell the browser how long a cookie may be kept. Lifetime configuration directly impacts user experience, login session lifecycle, and exposure risk if a cookie is stolen.

The key point is that **browser-side cookie lifetime and server-side session lifetime are two separate mechanisms**. A cookie remaining in the browser does not prove the login session is still valid; conversely, deleting a cookie on the client does not automatically revoke a session that the server still accepts.

## Learning objectives

After this lesson, you will be able to:

1. Explain the difference between the absolute expiration timestamp of `Expires` and the relative duration of `Max-Age`.
2. Determine which attribute takes precedence when a `Set-Cookie` header includes both.
3. Distinguish session cookies from persistent cookies, and cookie sessions from server-side login sessions.
4. Delete cookies with exact scope by preserving the matching name, `Path`, and `Domain`.
5. Evaluate the impact of clock skew, session restore, browser eviction, and privacy policies.
6. Design login cookie lifetimes following the least-privilege principle, combining `Secure`, `HttpOnly`, `SameSite`, and server-side timeouts.
7. Use DevTools and Node.js to verify that cookies are actually stored, sent, and expired.

## 1. How are cookies created and stored?

### 1.1 Server sends `Set-Cookie`

The server creates or updates a cookie using the `Set-Cookie` response header:

~~~http
HTTP/1.1 200 OK
Set-Cookie: theme=dark; Path=/; Max-Age=86400; SameSite=Lax
Content-Type: text/html; charset=utf-8
~~~

The browser reads the header, validates the attributes, and decides whether to store the cookie. A cookie may be rejected due to invalid syntax, security policies, storage limits, or privacy settings.

When sending subsequent requests to a matching host/path, the browser typically attaches:

~~~http
GET /account HTTP/1.1
Host: app.example.com
Cookie: theme=dark
~~~

The `Cookie` header contains only matching name/value pairs. Attributes such as `Expires`, `Max-Age`, `Path`, `Domain`, `Secure`, `HttpOnly`, and `SameSite` **are not sent back** in this header.

### 1.2 Cookie attributes are instructions for the browser

| Attribute | Role |
|---|---|
| `Expires` | Absolute timestamp at which the cookie expires |
| `Max-Age` | Duration the cookie is kept, measured from when the cookie is received |
| `Domain` | Specifies which hosts/domains can receive the cookie |
| `Path` | Restricts matching request paths |
| `Secure` | Restricts sending the cookie to secure connection contexts |
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie` |
| `SameSite` | Controls sending cookies in same-site/cross-site contexts |
| `Partitioned` | Requests partitioning the cookie by site context when supported by the browser and required conditions are met |

Cookies are not protected by encryption merely because they are stored in the browser. For session cookies, store a **random, unpredictable session identifier**, while session data and permissions are managed on the server side.

### 1.3 A cookie is identified by its storage scope

When analyzing cookies, do not look only at the name. The same name can exist across different scopes, for example:

- A host-only cookie for `app.example.com`.
- A cookie with `Domain=example.com` usable by matching hosts within that domain.
- A cookie with `Path=/admin` and a cookie with `Path=/`.

Therefore, when deleting or updating a cookie, you must know the **name + domain scope + path** of the original cookie. Simply sending a header with the same name but a different path/domain can create or delete a different cookie.

## 2. `Expires`: absolute expiration timestamp

### 2.1 Syntax and meaning

`Expires` contains a date and time in HTTP-date format. The value should use the standard IMF-fixdate format with the GMT timezone:

~~~http
Set-Cookie: remember_me=opaque-value; Expires=Thu, 31 Dec 2026 23:59:59 GMT; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Meaning: the browser may keep the cookie until December 31, 2026, 23:59:59 GMT, unless the cookie is deleted, replaced, or evicted earlier by the browser.

Points to remember:

- `Expires` is a **timestamp**, not a number of seconds.
- Use GMT/UTC to avoid timezone ambiguity.
- An invalid or unparseable date may cause the attribute to be ignored.
- A timestamp already in the past causes the cookie to expire immediately when processed by the browser.
- A cookie with a valid `Expires` is a persistent cookie, unless another mechanism removes it.

Do not use arbitrary date formats such as `31/12/2026` or strings formatted in the server's locale. Use a standard HTTP/cookie library to generate HTTP-dates.

### 2.2 Generating Expires in server-side JavaScript

Node.js can generate an HTTP-date using `toUTCString()`:

~~~js
const expiresAt = new Date(Date.now() + 24 * 60 * 60 * 1000);

const cookie = [
  'remember_me=opaque-value',
  'Expires=' + expiresAt.toUTCString(),
  'Path=/',
  'Secure',
  'HttpOnly',
  'SameSite=Lax'
].join('; ');

res.setHeader('Set-Cookie', cookie);
~~~

This is an example of building a server-side response header. Do not create login cookies with client-side JavaScript if the application needs the `HttpOnly` attribute; JavaScript cannot set `HttpOnly` via `document.cookie`.

### 2.3 Clock skew and absolute time

`Expires` relies on an absolute timestamp. If the client and server clocks are out of sync, how the browser interprets the expiration time may differ from what the application expects.

Some browsers adjust for skew using the `Date` header in the response when calculating cookie lifetime; exact behavior can vary between browsers. Therefore:

- Do not use client-side cookie expiration as the sole source of truth for whether a session is still valid.
- The server must manage expiration independently using the server's own clock.
- For cookies needing a relative duration, `Max-Age` usually expresses intent more clearly and avoids direct dependence on the client's calendar clock.

## 3. `Max-Age`: duration in seconds

### 3.1 Syntax and meaning

`Max-Age` represents the number of seconds a cookie is allowed to live starting from when the browser receives the header:

~~~http
Set-Cookie: cart_hint=opaque-value; Max-Age=1800; Path=/; Secure; SameSite=Lax
~~~

This cookie has a lifetime of 1,800 seconds, equivalent to 30 minutes, counted from when the cookie is received.

| Value | Meaning |
|---|---|
| `Max-Age=3600` | Approximately one hour |
| `Max-Age=86400` | Approximately one day |
| `Max-Age=604800` | Approximately seven days |
| `Max-Age=0` | Expires immediately; commonly used for deletion |
| Negative or non-positive `Max-Age` as accepted by the browser | Expires immediately |
| Invalid value | The attribute may be ignored |

`Max-Age` is in **seconds**, not milliseconds. In JavaScript, `Date.now()` returns milliseconds; if computing a date timestamp for `Expires`, convert units properly.

### 3.2 Why is Max-Age useful?

For relative durations, the server can explicitly state "this cookie lives for 30 minutes after the browser receives it" instead of constructing an absolute date and time.

Example:

~~~js
const maxAgeSeconds = 30 * 60;

res.setHeader(
  'Set-Cookie',
  'preference=compact; Max-Age=' + maxAgeSeconds +
    '; Path=/; SameSite=Lax'
);
~~~

`Max-Age` is especially convenient when measured from the moment the response is issued. Even so, it remains a **browser-side lifetime**. The server cannot rely on the cookie disappearing on its own as a substitute for checking session expiration.

### 3.3 Max-Age is not an inactivity timeout

`Max-Age=1800` does not mean "if the user is inactive for 30 minutes, they get logged out." It means the cookie expires after that interval since the cookie was received/updated.

If the server re-issues the same cookie with a new `Max-Age` on every request, the browser-side lifetime can be extended. That is a form of **sliding expiration** if intentionally designed.

Distinguish:

- **Absolute lifetime:** a session cannot live past a maximum bound, such as 8 hours from login.
- **Idle timeout:** a session expires if there is no valid activity for 15 minutes.
- **Cookie Max-Age:** how long the browser keeps the cookie.
- **Session token expiry:** the token/session expiration verified by the server.

A secure system can enforce both an absolute lifetime and an idle timeout on the server side, and set an appropriate cookie lifetime so the browser does not retain credentials longer than necessary.

## 4. When both Expires and Max-Age are present

### 4.1 Max-Age takes precedence

If a `Set-Cookie` header contains both valid attributes, **`Max-Age` takes precedence over `Expires`** when determining the expiration time.

Example:

~~~http
Set-Cookie: demo=value; Expires=Thu, 31 Dec 2026 23:59:59 GMT; Max-Age=60; Path=/
~~~

The cookie has a 60-second lifetime per `Max-Age`, even though `Expires` is much further in the future. Modern browsers apply `Max-Age` as the authoritative source when both attributes are valid.

| Expires | Max-Age | Result in browsers supporting both |
|---|---|---|
| A date in the future | Omitted | Uses the Expires timestamp |
| Omitted | 3600 | Uses the 3600-second duration |
| A date in the future | 60 | **Uses Max-Age 60 seconds** |
| A date in the past | 3600 | **Uses Max-Age 3600 seconds** |
| Omitted | 0 | Expires immediately |
| A date in the future | Invalid Max-Age value | Invalid attribute is ignored; Expires may be used |

Some older clients may not support `Max-Age`. In environments requiring compatibility, the server can send both: `Max-Age` for modern browsers and `Expires` as a fallback. Ensure both values express **the same intended lifetime**, so older browsers do not keep the cookie longer than intended.

### 4.2 Example generating two matching values

~~~js
const lifetimeSeconds = 15 * 60;
const expiresAt = new Date(Date.now() + lifetimeSeconds * 1000);

const cookie = [
  'session_hint=opaque-value',
  'Max-Age=' + lifetimeSeconds,
  'Expires=' + expiresAt.toUTCString(),
  'Path=/',
  'Secure',
  'HttpOnly',
  'SameSite=Lax'
].join('; ');

res.setHeader('Set-Cookie', cookie);
~~~

If a browser supports both, `Max-Age` governs. `Expires` provides a fallback for clients that do not understand `Max-Age`.

**Do not invert their roles:** `Expires` does not override a valid `Max-Age` merely because the Expires date is sooner or later.

## 5. Session cookies vs. persistent cookies

### 5.1 Session cookies

If `Set-Cookie` has neither `Expires` nor `Max-Age`, the cookie is typically a **session cookie**:

~~~http
Set-Cookie: temporary_state=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The browser keeps the cookie for the browser session as defined by the browser. When the session ends, session cookies are normally discarded.

However, **do not assume closing a window makes the cookie vanish immediately**. Session restore features, crash recovery, or state synchronization can restore session cookies in some browsers/configurations.

A session cookie also does not mean the server automatically deletes the session record when the user closes the tab. The browser does not send a reliable logout notification just because a tab closed.

### 5.2 Persistent cookies

A cookie with `Expires` or `Max-Age` is a persistent cookie:

~~~http
Set-Cookie: language=vi; Max-Age=2592000; Path=/; SameSite=Lax
~~~

The browser can store the cookie across restarts until it expires or is deleted. Persistent cookies suit preferences such as language or theme, but require careful consideration before being used to store credentials.

### 5.3 Comparing the two types

| Characteristic | Session cookie | Persistent cookie |
|---|---|---|
| Expiration attributes | Neither `Expires` nor `Max-Age` | Has one or both |
| Retention duration | Browser session lifecycle | Per cookie lifetime |
| Can survive restart? | Can be restored depending on browser/session restore | Usually yes if unexpired and undeleted |
| Suitable for | Short-lived state that need not persist long | Remember-me preferences or tokens with explicit lifetimes |
| Automatic server logout? | No | No |
| Can the browser delete it early? | Yes | Yes |

**Do not treat session cookies as an absolute security guarantee.** Attackers can steal cookies while they are valid; sessions require server-side timeouts, rotation, and revocation.

## 6. Deleting cookies and changing lifetimes

### 6.1 Deleting with Max-Age=0

A common way to ask the browser to delete a cookie:

~~~http
Set-Cookie: __Host-session=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

You can also use an `Expires` date in the past:

~~~http
Set-Cookie: theme=; Expires=Thu, 01 Jan 1970 00:00:00 GMT; Path=/
~~~

`Max-Age=0` directly expresses the intent to expire immediately and generally takes precedence if both attributes are present.

### 6.2 Must match the original cookie scope

Suppose a cookie was created:

~~~http
Set-Cookie: cart=abc; Path=/checkout; Domain=shop.example.com; Max-Age=3600
~~~

To delete it, you must send a cookie with the same name and exact Domain/Path scope:

~~~http
Set-Cookie: cart=; Path=/checkout; Domain=shop.example.com; Max-Age=0
~~~

If you delete with `Path=/`, the browser may treat it as a different cookie and the original cookie remains. If the original cookie was host-only (no Domain), do not arbitrarily add Domain when deleting.

For the `__Host-` prefix, the cookie must have `Secure`, `Path=/`, and no `Domain`. Keep prefix requirements valid when updating/deleting.

### 6.3 Logout requires server-side session revocation

A logout flow should:

1. Authenticate the logout request against the current session.
2. Revoke or mark the server-side session/token invalid.
3. Send cookie deletion headers with matching name/domain/path and `Max-Age=0` or a past `Expires`.
4. Clear related client-side session state if any.
5. Return an appropriate response and avoid caching pages containing sensitive data.

If you only delete the cookie in the browser while the server still accepts the old token, a previously stolen token can still be used until it expires or is revoked.

### 6.4 Multiple cookies must use multiple Set-Cookie headers

Do not concatenate multiple cookies into a single header with commas. `Expires` contains a comma in HTTP-date format, so combining them can cause parsers to misinterpret it.

Correct example:

~~~http
Set-Cookie: preference=dark; Max-Age=86400; Path=/
Set-Cookie: __Host-session=opaque; Max-Age=1800; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

In Node.js, you can pass an array of header values:

~~~js
res.setHeader('Set-Cookie', [
  'preference=dark; Max-Age=86400; Path=/',
  '__Host-session=opaque; Max-Age=1800; Path=/; Secure; HttpOnly; SameSite=Lax'
]);
~~~

## 7. Cookie lifetime and secure login session design

### 7.1 Cookie lifetime is not session lifetime

For example, the browser sends a cookie:

~~~http
Cookie: __Host-session=abc123
~~~

The server still needs to look up the session and verify:

- Does the session exist?
- Has the session exceeded its absolute lifetime?
- Has the user been idle too long?
- Was the session logged out or revoked?
- Is the user locked out or required to re-authenticate?
- Are permissions to access the resource still valid?

A cookie can still be sent by the browser after the server has revoked the session; the server must reject that token. Conversely, the browser can delete a cookie early even though the server-side session has not expired, requiring the user to log in again.

### 7.2 A safer session cookie pattern

~~~http
Set-Cookie: __Host-session=RANDOM_OPAQUE_ID; Path=/; Max-Age=1800; Secure; HttpOnly; SameSite=Lax
~~~

Meaning of the attributes:

- `__Host-`: reduces the risk of cookies being set from another subdomain using the Domain attribute.
- `Path=/`: required for the `__Host-` prefix and applies across the whole host.
- `Secure`: sent only over secure connections.
- `HttpOnly`: reduces the ability for scripts to read the session ID directly.
- `SameSite=Lax`: reduces certain cross-site cookie requests, though it does not replace CSRF protection.
- `Max-Age=1800`: the browser keeps the cookie for roughly 30 minutes from receipt.

This is an example configuration, not a lifetime suited to every product. Applications need to choose lifetimes based on data sensitivity, risk level, re-authentication requirements, and user experience.

### 7.3 Sliding expiration and absolute expiration

**Sliding expiration** extends the idle timeout upon valid activity. For example, each time a request is authenticated and meets conditions, the server updates the session expiration and may re-issue the cookie with a new `Max-Age`.

**Absolute expiration** is the hard ceiling a session cannot exceed, even when the user remains continuously active. For example: the session ends 8 hours after login; the user must re-authenticate.

A design can combine:

| Policy | Illustrative example | Where enforced |
|---|---|---|
| Cookie Max-Age | 30 minutes | Browser |
| Idle timeout | 15 minutes of inactivity | Server |
| Absolute lifetime | 8 hours from login | Server |
| Revoke on logout | Immediately | Server/session store |
| Re-authentication | Before high-risk operations | Server/identity provider |

Do not use cookie Max-Age as the session's sole clock. If the server only renews the cookie without enforcing an absolute lifetime, the session can survive longer than intended.

### 7.4 Longer lifetimes create larger risk windows

A persistent session cookie lasting many days can improve user convenience, yet it also widens the window during which a stolen credential can be abused. Consider:

- Actual usage duration and account sensitivity.
- Re-authentication when changing passwords, changing emails, modifying MFA methods, or executing high-value transactions.
- Rotating session IDs after login, privilege elevation, or authentication state changes.
- Revoking sessions on the server upon logout, anomaly detection, or account lockout.
- Limiting concurrent sessions and providing device management/sign-out capabilities where appropriate.
- Using cookie flags, TLS, and CSRF protection; a short Max-Age does not fix XSS or authorization flaws.

## 8. Practical limitations of expiration

### 8.1 Browsers can delete cookies before expiration

An expiration date is the maximum duration a cookie is permitted to stay per instructions, not a guarantee the browser will retain it until that exact second. Browsers can delete cookies early because of:

- The user clearing site data.
- Private browsing mode ending.
- Anti-tracking or cookie partitioning policies.
- Cookie count/size storage limits.
- Browser storage cleanup to free space.
- Users or extensions modifying stored data.

Therefore, applications must handle missing cookies gracefully, such as prompting for re-login, recovering state safely, or returning a session-expired error.

### 8.2 Browsers can restore session cookies

Session cookies lack an explicit expiration timestamp, yet session restore features can save and restore session state. Do not rely on "closing the browser" as a server-side session revocation mechanism.

### 8.3 Cookie expiration does not cancel already-sent requests

If the browser has already sent a request carrying a cookie, a server response deleting the cookie cannot recall that request or undo an already-processed operation. To prevent subsequent requests, revoke the session on the server side and validate the session on every protected request.

### 8.4 Cookies should not store arbitrary secrets

Because cookies are automatically sent within matching scopes, cookie values can appear in request logs, proxies, tracing, or monitoring systems. Do not store passwords, long-lived access tokens, or unnecessary sensitive data. If storing a session ID, generate it with strong randomness, avoid leaking it in URLs, and limit its lifetime.

## 9. Practice: verifying Expires, Max-Age, and HttpOnly

This lab uses Node.js and a browser on the same machine. Cookies use dummy data only; do not use real accounts.

### 9.1 Create `cookie-expiration-lab.mjs`

~~~js
import { createServer } from 'node:http';

const html = [
  '<!doctype html><html lang="en"><meta charset="utf-8">',
  '<title>Cookie expiration lab</title>',
  '<h1>Cookie expiration lab</h1>',
  '<p>Demo cookies using dummy data on localhost.</p>',
  '<button id="set">1. Set cookies</button>',
  '<button id="inspect">2. Inspect cookies</button>',
  '<button id="delete">3. Delete cookies</button>',
  '<pre id="output"></pre>',
  '<script>',
  'const output = document.querySelector("#output");',
  'async function call(path) {',
  '  const response = await fetch(path);',
  '  const data = await response.json();',
  '  output.textContent = JSON.stringify({',
  '    server: data,',
  '    documentCookie: document.cookie',
  '  }, null, 2);',
  '}',
  'document.querySelector("#set").onclick = () => call("/set");',
  'document.querySelector("#inspect").onclick = () => call("/inspect");',
  'document.querySelector("#delete").onclick = () => call("/delete");',
  '</script></html>'
].join('\n');

function readCookieNames(header = '') {
  return header
    .split(';')
    .map(part => part.trim().split('=')[0])
    .filter(Boolean);
}

createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');

  if (url.pathname === '/') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store'
    });
    return res.end(html);
  }

  if (url.pathname === '/set') {
    const expires = new Date(Date.now() + 5 * 60 * 1000);
    const cookies = [
      'expires_demo=expires-value; Expires=' +
        expires.toUTCString() + '; Path=/; SameSite=Lax',
      'maxage_demo=maxage-value; Max-Age=60; Path=/; SameSite=Lax',
      'both_demo=both-value; Expires=' +
        new Date(Date.now() + 60 * 60 * 1000).toUTCString() +
        '; Max-Age=15; Path=/; SameSite=Lax',
      'session_demo=session-value; Path=/; SameSite=Lax',
      'http_only_demo=hidden-value; Max-Age=120; Path=/; HttpOnly; SameSite=Lax'
    ];

    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      'Set-Cookie': cookies
    });
    return res.end(JSON.stringify({
      message: 'Sent 5 separate Set-Cookie headers.',
      expected: {
        expires_demo: 'About 5 minutes',
        maxage_demo: '60 seconds',
        both_demo: '15 seconds; Max-Age takes precedence over Expires',
        session_demo: 'Session cookie',
        http_only_demo: '120 seconds; HttpOnly'
      }
    }));
  }

  if (url.pathname === '/delete') {
    const names = [
      'expires_demo',
      'maxage_demo',
      'both_demo',
      'session_demo',
      'http_only_demo'
    ];

    const cookies = names.map(name =>
      name + '=; Max-Age=0; Path=/; SameSite=Lax'
    );

    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
      'Set-Cookie': cookies
    });
    return res.end(JSON.stringify({
      message: 'Sent deletion commands with matching names and Path=/ for demo cookies.'
    }));
  }

  if (url.pathname === '/inspect') {
    const names = readCookieNames(req.headers.cookie || '');
    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store'
    });
    return res.end(JSON.stringify({
      receivedCookieNames: names,
      httpOnlyReceived: names.includes('http_only_demo')
    }));
  }

  res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
  res.end('Not found');
}).listen(3000, 'localhost', () => {
  console.log('Cookie lab: http://localhost:3000');
});
~~~

### 9.2 Run and observe

1. Save the file as `cookie-expiration-lab.mjs`.
2. Run `node cookie-expiration-lab.mjs`.
3. Open `http://localhost:3000` in the browser.
4. Open DevTools → **Application/Storage → Cookies** to observe cookies and expiration.
5. Click **Set cookies**; verify that the `/set` response has five `Set-Cookie` headers.
6. Click **Inspect cookies**; compare cookies sent by the browser with `document.cookie`.
7. Wait about 20 seconds and Inspect again to observe that `both_demo` has expired even though Expires is far in the future.
8. Wait about 65 seconds and Inspect again to compare `maxage_demo`.
9. Click **Delete cookies** to remove the demo cookies.

### 9.3 Expected results to observe

| Cookie | Attributes | Expected result |
|---|---|---|
| `expires_demo` | Expires about 5 minutes | Remains in browser before that time |
| `maxage_demo` | Max-Age 60 | Expires after about 60 seconds |
| `both_demo` | Expires 1 hour, Max-Age 15 | Expires per Max-Age in about 15 seconds |
| `session_demo` | No Expires/Max-Age | Session cookie |
| `http_only_demo` | Max-Age 120, HttpOnly | Received by server; invisible to JavaScript in `document.cookie` |

The exact second the browser purges cookies may not match to the exact second; what matters is checking ordering and precedence rules.

**Lab note:** demo cookies omit `Secure` to run simply on HTTP localhost. Do not use this configuration for production. Real session cookies require HTTPS and `Secure`, along with appropriate attributes.

## 10. Troubleshooting common issues

| Symptom | Possible cause | Check / remediation |
|---|---|---|
| Cookie persists past expected Expires time | A longer valid `Max-Age`; another header updated the cookie; browser restore/cache | Check the latest `Set-Cookie` response and cookies with matching name/domain/path |
| Cookie disappears early | Browser eviction, user deletion, private mode, or privacy policy | Do not assume cookies always persist; handle missing sessions safely |
| Cookie is not deleted by Max-Age=0 | Wrong Path/Domain or deleting a different cookie with the same name | Compare scope of original cookie and deletion command |
| Session cookie persists after restart | Browser session restore | Revoke session on the server; do not rely on closing the browser |
| Cookie has Max-Age but expires differently than expected | Milliseconds/seconds unit mismatch, overwritten value, or invalid header | Verify Max-Age in seconds and actual response |
| Cookie has Expires with wrong date | HTTP-date format or clock skew | Use standard UTC/GMT, inspect Date header and browser |
| JS does not see cookie yet server receives it | Cookie has HttpOnly | This is expected behavior; check Network/Application instead of `document.cookie` |
| Server does not receive cookie even though unexpired | Domain/Path/Secure/SameSite/credentials mismatch | Check request context and cookie-sending attributes |
| After logout old token still grants access | Only deleted browser cookie without revoking session | Revoke session/token on the server side |
| Cookie overwritten unexpectedly | Multiple Set-Cookie with same name but different scope, or another response updated it | Inspect each response and scope key name/domain/path |

## 11. Self-check questions

**Question 1.** A cookie has `Expires` set to tomorrow and `Max-Age=60`. Which attribute do modern browsers prioritize?

**Answer:** Valid `Max-Age` takes precedence; the cookie lasts roughly 60 seconds from when the browser receives the response.

**Question 2.** What is the core difference between `Expires` and `Max-Age`?

**Answer:** `Expires` is an absolute date/time timestamp; `Max-Age` is a relative duration in seconds from receipt of the cookie.

**Question 3.** Does a cookie with neither `Expires` nor `Max-Age` definitely vanish immediately when closing a tab?

**Answer:** No. It is a session cookie scoped to the browser session, not a single tab. Session restore can recover the cookie; the server is also not automatically notified of logout.

**Question 4.** Why might both Expires and Max-Age be sent in certain compatibility environments?

**Answer:** Modern browsers prioritize Max-Age; Expires can act as a fallback for older clients that do not support Max-Age. Both lifetimes should be calculated consistently.

**Question 5.** To delete a cookie created with `Path=/checkout` and `Domain=shop.example.com`, can you send a deletion command with `Path=/` and omit Domain?

**Answer:** Not guaranteed. That may target a different cookie. You must match the name, path, and domain scope of the original cookie.

**Question 6.** A cookie has `Max-Age=0` yet the server still accepts the old session ID. Why?

**Answer:** Max-Age only instructs the browser to discard the cookie. It does not revoke the server-side session/token. The server must revoke or expire the session separately.

**Question 7.** Is `Max-Age=1800` a 30-minute idle timeout?

**Answer:** No. That is how long the browser keeps the cookie after receiving it. Idle timeouts must be calculated by the server from the last valid activity.

**Question 8.** Why does JavaScript not see `http_only_demo` in `document.cookie` while the server still receives it?

**Answer:** HttpOnly blocks JavaScript from reading the cookie; the browser still automatically attaches the cookie in requests if sending conditions match.

**Question 9.** If Expires is in the future but the browser has already deleted the cookie, what should the application do?

**Answer:** Handle the missing-cookie state safely, such as prompting for re-login or recovering the session through a protected flow. Do not assume the browser holds cookies until expiration.

**Question 10.** Should session cookies be given a one-year lifetime just to avoid making users log in again?

**Answer:** Do not decide based solely on convenience. Evaluate stolen credential risk, absolute lifetime, idle timeout, re-authentication, rotation, and server-side revocation capabilities.

## 12. Secure expiration design checklist

Before issuing cookies, check:

1. **Cookie purpose:** preference, analytics, or session credential? Sensitive cookies need shorter lifetimes and stricter controls.
2. **Browser lifetime:** choose `Max-Age` for relative durations; add matching `Expires` when compatibility is needed.
3. **Scope:** define minimal host-only/Domain and Path; use the `__Host-` prefix for session cookies when appropriate.
4. **Protection attributes:** `Secure`, `HttpOnly`, `SameSite`; consider `Partitioned` depending on architecture.
5. **Server session:** are idle timeout, absolute lifetime, rotation, and logout revocation implemented?
6. **Cookie deletion:** does the deletion response match name, Domain, and Path?
7. **Multiple headers:** each cookie is sent in its own `Set-Cookie` header.
8. **Testing:** verify via DevTools/Network and actual requests; do not inspect only `document.cookie`.
9. **Recovery and eviction:** does the application handle early cookie deletion or session restore?
10. **Request protection:** SameSite does not replace CSRF tokens, authorization, or business validation.

**Remember:** `Expires` states "when to expire"; `Max-Age` states "how long to keep." When both are valid, `Max-Age` takes precedence. Both control only cookie lifetime in the browser; **the server must still manage lifecycle, validation, and session revocation independently**.

## References

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265)
- [RFC 6265bis — Cookies: HTTP State Management Mechanism](https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/)
- [MDN — Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie)
- [MDN — HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Cookies)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
- [OWASP — Session Management: Session Expiration](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-expiration)
