# Persistent cookies: how is state maintained across multiple visits?

Cookies are a mechanism for browsers to store a small amount of data and send it back to the server on matching requests. When a user selects "Remember me" or a website needs to retain preferences for several days, an application may use a **persistent cookie**. This cookie has a lifetime specified by the `Expires` or `Max-Age` attribute, so it can persist after the user closes and reopens the browser.

Persistent cookies help preserve state, but they also lengthen the window during which an identifier or authentication token can be abused if stolen. You must distinguish browser cookie lifetime from server-side session lifetime, understand how cookies are sent automatically, and design proper revocation, rotation, and protection mechanisms.

This lesson belongs to the **Cookie security** chapter within `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`: analyzing boundaries between the browser, origin, cookies, and web applications; understanding the Same-Origin Policy, CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and empirical behavior verification.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Distinguish session cookies from persistent cookies.
2. Explain `Expires`, `Max-Age`, and the precedence rule when both appear together.
3. Design cookies with `Secure`, `HttpOnly`, `SameSite`, `Domain`, `Path`, and the `__Host-` prefix.
4. Distinguish browser cookie lifetime from server-side session/token lifetime.
5. Design a "remember me" feature using random tokens, server-side storage, rotation, and revocation.
6. Identify CSRF, XSS, and prolonged-access risks introduced by persistent cookies.
7. Verify cookie creation, transmission, expiration, deletion, and revocation in DevTools.

## 2. Session cookies and persistent cookies

Cookies can be divided into two groups based on how their lifetime is defined:

| Type | How lifetime is defined | Typical behavior |
| --- | --- | --- |
| Session cookie | No `Expires` or `Max-Age` | The browser usually keeps the cookie for the current browsing session and deletes it when the session ends. |
| Persistent cookie | Valid `Expires` or `Max-Age` | The browser may retain the cookie across restarts until it expires or is deleted. |

Example session cookie:

```http
Set-Cookie: __Host-session=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

Example persistent cookie:

```http
Set-Cookie: theme=dark; Max-Age=2592000; Path=/; Secure; SameSite=Lax
```

The `theme` cookie has a 30-day lifetime (2,592,000 seconds) via `Max-Age`, assuming the browser accepts it and no policy removes it sooner.

### Session cookies do not always disappear when closing a window

The concept of "browser session ends" is defined by the user agent. Some browsers can restore sessions after restarting, including session cookies, if the user enables session restore or the browser recovers from a crash. Therefore:

- Do not treat a session cookie as a guarantee that the cookie is deleted immediately when closing a window.
- Do not use browser closure as a server-side session revocation mechanism.
- If a login session must expire, enforce expiration and session state on the server.

### Persistent cookies do not mean permanent login sessions

A cookie might be stored for 30 days, while the corresponding server-side session could be revoked after 1 day. When the browser sends an old cookie, the server must verify the token/session state and reject it if expired or revoked.

Conversely, if the server still considers a token valid after the cookie has expired in the browser, the browser will no longer automatically attach that cookie on normal requests. The two lifetime layers must be designed in alignment.

## 3. Setting lifetimes with `Expires` and `Max-Age`

### `Expires`: an absolute timestamp

`Expires` accepts a date/time in HTTP-date format:

```http
Set-Cookie: preference=compact; Expires=Wed, 25 Nov 2026 12:00:00 GMT; Path=/; Secure; SameSite=Lax
```

The cookie is considered expired at the specified timestamp. The time value must be properly formatted and use UTC/GMT. Because this relies on an absolute point in time, it can be affected by clock skew or how the browser handles time.

### `Max-Age`: duration in seconds

`Max-Age` specifies how long the cookie remains valid from when it is created/updated:

```http
Set-Cookie: preference=compact; Max-Age=86400; Path=/; Secure; SameSite=Lax
```

`86400` seconds equals 24 hours. This is usually the easier way to control duration when the server wants to set a relative lifetime.

Special cases:

- `Max-Age` greater than 0: the cookie has a lifetime for that number of seconds.
- `Max-Age=0`: the cookie expires immediately.
- Negative `Max-Age`: the cookie is treated as expired immediately.

### When both attributes appear together

If a response includes both `Expires` and `Max-Age`, **`Max-Age` takes precedence** according to cookie rules:

```http
Set-Cookie: preference=compact; Expires=Wed, 25 Nov 2026 12:00:00 GMT; Max-Age=3600; Path=/; Secure; SameSite=Lax
```

In this example, the one-hour duration from `Max-Age` takes precedence. Both may be sent to support certain older environments, but you must understand the precedence rule and avoid producing conflicting values.

### Cookies can be removed before expiration

The lifetime declared by the server is the maximum duration the cookie is permitted to exist under that policy, not a guarantee of persistent storage. Browsers or users can delete cookies, block cookies, enforce storage quotas, or apply privacy policies that remove cookies earlier. Some browsers also enforce maximum caps on cookie lifetimes.

Accordingly, the application must function properly when a cookie disappears, even before its configured expiration. Never treat persistent cookies as the sole durable data store.

## 4. Cookies are sent by scope, not by JavaScript intent

The browser automatically selects matching cookies and attaches them to requests. Important factors include:

- Whether the target host/domain matches the cookie scope.
- Whether the request path matches the cookie's `Path`.
- Whether the connection satisfies `Secure`.
- Whether the request context satisfies `SameSite`.
- Whether the cookie has not expired and is allowed by the browser.

Cookies are not partitioned by port the way origins are. Two services on the same hostname on different ports can receive the same cookies if other scope conditions match.

### `Domain`: host-only vs. subdomain sharing

If you omit the `Domain` attribute, the cookie is a **host-only cookie**: sent only to the exact host that set it. For example, a response from `app.example.com`:

```http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
```

This host-only cookie is not automatically sent to `api.example.com`.

If declared as:

```http
Set-Cookie: shared=opaque; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

the cookie may be sent to `example.com` and matching subdomains. Widening scope this way increases the number of servers that can receive the cookie. Do not add `Domain` merely for convenient session sharing if subdomains have different trust levels.

Browsers reject invalid `Domain` values such as public suffixes. Domain names are evaluated against cookie/public suffix rules, not just hostname strings.

### `Path`: sending restriction, not a security boundary

`Path=/account` causes the cookie to be sent for URL paths matching `/account`. However, `Path` **is not a security isolation mechanism between applications on the same origin**. Scripts on the same origin may have ways to access cookies depending on other attributes and environment; never use `Path` as a substitute for separate subdomains/origins or access control.

For session cookies used across an entire application, `Path=/` is usually the simplest option and is required when using the `__Host-` prefix.

## 5. Required security attributes on persistent cookies

Persistent cookies need at least as much protection as session cookies. A longer lifetime increases the impact if a token is exposed.

| Attribute | Role | What it does not solve |
| --- | --- | --- |
| `Secure` | Sends the cookie only over secure connections per browser rules. | Does not protect cookies from malicious scripts running on the page or compromised servers. |
| `HttpOnly` | Prevents JavaScript from reading cookies via `document.cookie`. | Does not prevent XSS from sending same-origin requests with cookies automatically attached. |
| `SameSite` | Reduces sending cookies in certain cross-site requests. | Does not prevent all CSRF, especially between same-site origins. |
| `Domain` | Defines which host/domain receives the cookie. | Broadening `Domain` can expose the cookie to many subdomains. |
| `Path` | Restricts request paths receiving the cookie. | Not a security boundary between same-origin applications. |
| `Expires`/`Max-Age` | Limits how long the browser retains the cookie. | Does not revoke tokens or sessions on the server. |

### Session cookies with the `__Host-` prefix

An authentication cookie can use the form:

```http
Set-Cookie: __Host-session=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

The `__Host-` prefix requires:

1. The `Secure` attribute.
2. `Path=/`.
3. No `Domain` attribute.

As a result, the cookie is restricted to the host that set it and is harder for another subdomain to overwrite with a same-named cookie in certain scenarios. Prefix-supporting browsers will reject cookies that fail to meet these requirements.

Some browsers also support the `__Host-Http-` prefix with the additional `HttpOnly` requirement; support varies by user agent. For broad compatibility, `__Host-` combined with an explicit `HttpOnly` attribute is an easy pattern to adopt.

### Choosing `SameSite`

| Value | General behavior | When to consider |
| --- | --- | --- |
| `Strict` | Does not send the cookie in most cross-site request contexts, including many top-level navigations from external sites. | Sensitive resources that do not need to keep a session when users arrive from external links. |
| `Lax` | Allows the cookie on certain safe top-level navigations such as GET; restricts many other cross-site requests. | Common pattern for web session cookies when product flows allow. |
| `None` | Allows the cookie in cross-site contexts per cookie attributes; must pair with `Secure`. | Integrations that genuinely require cookies in cross-site iframes/requests, after evaluating third-party policies. |

`SameSite` is based on **site**, not origin. `app.example.com` and `api.example.com` are different origins but typically same-site under the same scheme. Thus `SameSite=Lax` is not a mechanism that blocks all requests from other subdomains.

Some browsers apply special compatibility behavior for newly created cookies missing the `SameSite` attribute. Do not rely on this default; explicitly specify `SameSite=Lax`, `Strict`, or `None` as required.

## 6. Persistent cookies and the "Remember me" feature

A common pattern allows users to stay logged in for days without re-entering their password each time. This is the **remember me** feature, yet you should not simply extend the active session cookie while bypassing authentication lifecycle controls.

Design should separate:

- **Session cookie:** a short-lived identifier for the current active session.
- **Remember-me token:** a long-lived credential used to establish a new session after the short session expires.
- **Server-side record:** token state, account, device/browser, expiration, usage history, and revocation state.

Example remember-me cookie:

```http
Set-Cookie: __Host-remember=OPAQUE_RANDOM_TOKEN; Max-Age=2592000; Path=/; Secure; HttpOnly; SameSite=Lax
```

This cookie has a maximum lifetime of 30 days as required by the server. The cookie value must be an unpredictable random token, never a password, email, user ID, or JSON containing user details.

### Reference remember-me flow

```mermaid
flowchart TD
    A["User logs in successfully"] --> B{"Remember me selected?"}
    B -->|"No"| C["Create short-lived session"]
    B -->|"Yes"| D["Generate random token"]
    D --> E["Store hash + metadata + expiry on server"]
    E --> F["Set secure persistent cookie"]
    F --> G["Next visit: browser sends cookie"]
    G --> H["Server validates token, expiry, and status"]
    H -->|"Valid"| I["Rotate token and create new session"]
    H -->|"Expired/revoked/invalid"| J["Reject, require login"]
    I --> K["Continue session"]
```

### Long-lived tokens must have entropy and be stored securely

A typical design:

1. The server generates the token using a cryptographically secure random generator (CSPRNG), sufficiently long and unpredictable.
2. The browser holds only the opaque token in the cookie.
3. The server stores a hash of the token rather than the plaintext value, along with needed metadata such as user ID, creation time, expiration, and status.
4. When the token is used, the server verifies the hash and status and then **rotates** to a new token.
5. The old token is invalidated. If an old token is reused, the system can treat that as a sign of token duplication/theft and revoke the associated token family.

Never store passwords, password hashes, access tokens of other services, or unnecessary personal data in persistent cookies. The cookie should carry a random reference identifier, while data and permissions are managed server-side.

### Sliding expiration vs. absolute expiration

Two lifetime concepts are commonly used:

- **Absolute expiration:** the maximum point in time a credential is allowed to exist from creation, e.g., at most 30 days. Ongoing activity does not extend this limit.
- **Sliding expiration:** when a token is validly used, the server can extend the expiration according to policy, e.g., by adding another interval.

If only sliding expiration is used, a stolen token could be used continuously and extended indefinitely. Combine absolute limits, inactivity limits, rotation, and re-authentication requirements for sensitive actions.

Example policy:

| Condition | Action |
| --- | --- |
| Token valid, within lifetime | Create a new session and rotate the token. |
| Token past absolute expiration | Revoke the token and require re-login. |
| Token inactive for too long | Revoke or require re-authentication. |
| Old token reused after rotation | Flag potential duplication/theft; revoke the token family per policy. |
| User changes password or enables new security controls | Consider revoking existing remember-me tokens. |
| User logs out from a device | Revoke the server-side record and delete the cookie on that device. |

## 7. Properly revoking and deleting persistent cookies

### Deleting in the browser

To delete a cookie, the server resends `Set-Cookie` with the same name and the same `Path`/`Domain` scope, setting the expiration in the past or `Max-Age=0`:

```http
Set-Cookie: __Host-remember=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
```

If the original cookie was host-only, do not add `Domain` when deleting. If the original cookie had a specific `Domain`, you must reuse the exact `Domain` and `Path` to target the right cookie. Cookies with the same name but different `Path` or `Domain` values can be distinct cookies.

### Deleting a cookie does not equal revoking a token

A user may have copied a token, or a token may exist on another device. Sending an empty cookie to the current browser does not invalidate copies elsewhere.

When logging out or revoking remember-me:

1. Mark the corresponding token/record as revoked on the server.
2. If using a token family, revoke related tokens per policy.
3. Invalidate the current session on the server.
4. Send an expired `Set-Cookie` with the exact name, `Path`, and `Domain`.
5. Log the event using non-sensitive identifiers; never log the token.

Similarly, password changes or risk detection may require revoking all persistent tokens for an account. This decision should be part of session management policy rather than relying on browsers deleting cookies.

## 8. Persistent cookies and security risks

### 8.1. Stolen cookies and extended exploitation windows

If a persistent cookie containing a bearer token is stolen, an attacker can use it until the token expires or is revoked. The longer the lifetime, the larger the exploitation window.

Mitigations:

- Random, opaque tokens with narrow scope and appropriate lifetime.
- Store token hashes and state on the server; rotate upon use.
- Provide features to view/revoke devices and log out of all sessions.
- Revoke on password change, anomaly detection, or user request.
- Require re-authentication for password changes, payment info, and high-risk actions.

### 8.2. XSS and `HttpOnly`

`HttpOnly` prevents JavaScript from reading cookie values via `document.cookie`, reducing direct token theft via XSS. However, XSS scripts can still send same-origin requests; the browser may automatically attach valid cookies. Thus `HttpOnly` **does not eliminate the impact of XSS**.

Combine with:

- Context-aware output encoding and safe DOM APIs.
- Sanitization if user-controlled HTML must be rendered.
- Proper CSP and Trusted Types to reduce DOM XSS.
- Server-side authorization checks for every endpoint.
- Never allowing a request from an XSS-affected page to automatically execute sensitive operations without additional controls.

### 8.3. CSRF and automatic cookie transmission

Cookies are sent automatically according to scope and browser policy. Persistent cookies do not require the user to re-enter a password for the browser to attach them; therefore, they can also increase CSRF exposure if endpoints are unprotected.

Measures:

- `SameSite=Lax` or `Strict` per product flow requirements; `None` only when cross-site is truly required.
- Server-verified CSRF tokens for state-changing requests relying on cookies.
- Checking `Origin` and Fetch Metadata as supplementary layers.
- Never using GET for state-modifying operations.
- Authentication does not replace authorization: verify permissions on the specific record and action.

### 8.4. Risks from subdomains

A cookie with `Domain=example.com` can be sent to many subdomains. If a subdomain is managed by a third party, compromised, or hosts a lower-trust application, cookie sharing can introduce danger.

Prefer host-only cookies and the `__Host-` prefix for sensitive session cookies. Do not use a broad `Domain` merely to share sessions across applications; if SSO is needed, use a well-designed authentication flow.

### 8.5. Third-party cookies and partitioning

Persistent cookies inside third-party iframes can be blocked, partitioned, or cleared under browser privacy policies. `SameSite=None; Secure` does not guarantee cookies will always be accepted in every environment.

If an application needs to maintain state in an iframe:

- Clearly identify the top-level site, iframe origin, and required cookie types.
- Test across target browsers and privacy modes.
- Consider top-level redirects to complete login rather than relying entirely on third-party cookies.
- Only use partitioned cookies (`Partitioned`, where supported) for suitable integration cases; this is a storage model keyed by top-level site, not a way to share global login cookies.

Never relax cookie protections or ask users to lower privacy settings just to mask an integration design flaw.

## 9. Inspecting cookies with DevTools

Cookies can be inspected in Chromium DevTools:

1. Open the application page and press `F12`.
2. Go to **Application** → **Storage** → **Cookies** → select the origin.
3. Inspect Name, Value, Domain, Path, Expires/Max-Age, Size, HttpOnly, Secure, SameSite, and Partition Key if displayed by the browser.
4. Open **Network**, select the login response, and inspect `Set-Cookie`.
5. Select a subsequent request to the same host/path and verify whether the cookie is sent.

Cookie values may be masked in DevTools or browser UI. Never copy real tokens into chats, tickets, or screenshots.

### Short-lifetime experiment

In a local environment you control, create a test cookie:

```http
Set-Cookie: demo-persistent=demo-value; Max-Age=60; Path=/; Secure; HttpOnly; SameSite=Lax
```

Observe:

- The cookie has a `Max-Age` of around 60 seconds and persistent status.
- Matching requests within the lifetime attach the cookie.
- After expiration, the browser does not send the cookie on subsequent requests.
- If the cookie is manually deleted before expiration, later requests do not send it either.

To test on plain HTTP localhost, you may omit `Secure` for the demo cookie if the browser requires it; keep in mind this is not a production configuration. Real authentication cookies require HTTPS and `Secure`.

### Verifying cookie deletion

After creating the test cookie, return:

```http
Set-Cookie: demo-persistent=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
```

Verify in Application that the cookie has disappeared or is no longer sent. Try changing `Path` in the deletion response to observe that the cookie can remain if the scope does not match.

### Verifying server-side revocation

Create a test token with a server-side record. Perform:

1. Use the token once and confirm the server accepts it.
2. Revoke the server-side record while keeping the demo cookie in the browser.
3. Send the next request.
4. Confirm the server rejects the revoked token even though the browser still sends the cookie.

This demonstrates that **server-side revocation determines whether a credential remains valid**; cookie expiration only controls browser retention and transmission.

## 10. Persistent cookie design checklist

| Item | Question | Expected outcome |
| --- | --- | --- |
| Purpose | Does the cookie genuinely need to persist across browser sessions? | Use persistent cookies only when there is a clear product requirement. |
| Data | Does the cookie contain user data or a token? | Store only a random opaque identifier; user data and permissions live on the server. |
| Lifetime | How long is `Max-Age`/`Expires`? | Have an absolute expiration and an inactivity expiration policy. |
| Scope | Is a broad `Domain` needed? | Prefer host-only; `Path=/` and `__Host-` for sensitive cookies where appropriate. |
| Transport | Does the cookie have `Secure`? | Yes on production HTTPS. |
| JavaScript | Do auth cookies have `HttpOnly`? | Yes; do not rely on `HttpOnly` as a substitute for XSS protection. |
| CSRF | Have `SameSite` and CSRF tokens been designed? | Independent server-side protection for state-changing endpoints. |
| Rotation | Does the token rotate upon use? | Yes; old tokens are invalidated and reuse is detected per policy. |
| Revocation | Do logout/password changes revoke server-side tokens? | Yes; delete cookies with matching scope and revoke server copies. |
| Privacy | Might browsers block or partition the cookie? | Have an integration plan and cross-browser testing. |
| Logging | Are tokens/cookies written to logs? | No; log only non-sensitive correlation IDs. |
| Verification | Have expiration, deletion, restart, and revocation been tested? | Evidence captured in DevTools and test server logs. |

## 11. Self-check questions

1. Which attributes distinguish a session cookie from a persistent cookie? Why should you not rely on closing the browser to revoke a session?
2. If a `Set-Cookie` header has both `Expires` and `Max-Age`, which attribute takes precedence?
3. Why does a cookie with `Max-Age=2592000` not guarantee that the server login session lasts for 30 days?
4. How do `Domain` and `Path` affect cookie scope? Why is `Path` not a security boundary?
5. What conditions does `__Host-` require and which risks does it help reduce?
6. Why does `HttpOnly` reduce direct cookie theft yet not stop XSS from sending authenticated requests?
7. Why do persistent cookies increase CSRF risk if endpoints rely on automatically sent cookies?
8. How should a remember-me token be created, stored, rotated, and revoked?
9. How can sliding expiration extend the exploitation window of a stolen token? Why is absolute expiration needed?
10. If a cookie still appears in DevTools after the server revokes the token, why can the request still be rejected?

**Completion criteria:** learners can choose appropriate lifetimes and scopes for persistent cookies, apply security attributes, design remember-me tokens with rotation/revocation, distinguish cookie expiry from server-side validity, and demonstrate creation–transmission–expiration–deletion–revocation behavior using DevTools alongside server-side checks.
