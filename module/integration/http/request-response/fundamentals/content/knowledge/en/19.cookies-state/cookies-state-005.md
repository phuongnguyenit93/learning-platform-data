# Session Cookies, Persistent Cookies, Max-Age, and Expires

**Session cookies** and **persistent cookies** differ in **the storage lifetime applied by the user agent**, not in whether a cookie is used for login. A cookie without a valid `Max-Age` or `Expires` is treated as a session cookie, whose lifecycle is tied to the *browsing session* per browser policy. A cookie with a valid lifetime from `Max-Age` or `Expires` is a persistent cookie, yet can still be deleted ahead of schedule.

Example response from `https://app.example.com`:

```http
HTTP/1.1 200 OK
Set-Cookie: theme=dark; Path=/; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: private, no-store

```

`theme` and `__Host-sid` in this example are **session cookies** because they lack Max-Age/Expires; `locale` requests persisting for **2,592,000 seconds, roughly 30 days**. However, **a session cookie is not guaranteed to be deleted when closing a tab**, and **a persistent cookie does not guarantee a login session stays alive until its expiration date**. The server can revoke the SID or enforce its own timeouts.

This lesson belongs to the **Cookies and State** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Following the module scope, the lesson places cookie lifetime within the HTTP request–response journey—URL, method, status code, headers, body, protocol versions, and connections—and from there analyzes caching, redirects, content negotiation, and transport errors.

After this lesson, you will be able to:

1. Identify session cookies and persistent cookies in `Set-Cookie`.
2. Calculate `Max-Age` in **seconds**, distinct from `Expires` as an absolute GMT timestamp.
3. Explain **Max-Age taking precedence over Expires** when both are valid, even if they conflict.
4. Understand early cookie deletion, browser session restore, clock skew, and post-restart expiration.
5. Delete and refresh cookies with the right name, Domain, Path, prefix, and partition scope when present.
6. Distinguish cookie TTL from session idle/absolute timeouts, token expiry, and logout.
7. Diagnose expiry bugs in browsers, cURL, Java HTTP clients, and servers.
8. Avoid using cookie existence as proof the caller still holds permissions.

## 1. Two independent clocks: browser cookie and server session

HTTP does not automatically define a mandatory user session across requests. The browser can hold an SID cookie, while the backend holds session state:

```text
Browser / Cookie jar
  __Host-sid = opaque-random-id
        |
        | Request Cookie: __Host-sid=opaque-random-id
        v
App server → Session store
             userId=u42
             createdAt=...
             lastActivityAt=...
             absoluteExpiresAt=...
             revoked=false
```

Two distinct timers:

- **Cookie lifetime:** whether the browser still stores and is allowed to send the SID.
- **Server session lifetime:** whether the backend still recognizes the SID, it is unexpired/unrevoked, and the user has permission for the resource.

| Condition | Client Sends SID? | Does Backend Grant Access? |
|---|---|---|
| Cookie unexpired, session valid | Possibly | Still depends on authorization |
| Cookie alive, session TTL expired | Possibly | No |
| Cookie alive, SID revoked | Possibly | No |
| Cookie deleted, session record remains | Typically no | Missing session credential |
| Cookie Path/Domain mismatches URL | Does not send that cookie | Usually needs another credential |
| Cookie alive, user lacks resource permission | Possibly | No |

**Cookie TTL differs from Redis/session database TTL.** A cookie valid for 7 days does not mean the server session lives 7 days.

### 1.1. "Session" in different contexts

| Term | Meaning | Depends on Max-Age/Expires? |
|---|---|---|
| **Session cookie** | Cookie without a valid persistent expiry | Yes, this is how it is classified |
| **Server-side authentication session** | Authentication session tied to a credential | Not directly; server manages its own TTL/expiry |
| **TLS session** | Transport security state | No |
| **HTTP/2 connection/stream** | Connection/transport state | No |
| **Checkout/business workflow** | Business process stored in DB | Not directly |

Session cookie **is not synonymous with** server session, and a TCP/TLS/QUIC connection **is not application identity**.

## 2. Two headers: Set-Cookie creates/updates lifetime, Cookie sends only values

Response:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=3600; SameSite=Lax
Set-Cookie: theme=dark; Path=/; Expires=Wed, 09 Jun 2027 10:18:14 GMT
```

Eligible subsequent request:

```http
GET /settings HTTP/1.1
Host: app.example.com
Cookie: locale=vi; theme=dark

```

| Aspect | `Set-Cookie` response | `Cookie` request |
|---|---|---|
| Direction | Server → client | Client → server |
| Structure | One cookie-pair and attributes | Multiple eligible cookie-pairs |
| Has `Max-Age`/`Expires`? | May have them | **Not** sent back as attributes |
| Has `Path`/`Domain`? | May have them | **Not** sent back |
| Lifetime effect | Store, update, delete cookie | Does not auto-renew cookie |
| Proves valid login? | No | No; server must verify |

The browser uses `Max-Age` and `Expires` to decide **whether to keep sending a cookie**, yet requests carry no expiration metadata. The server cannot read `Cookie: locale=vi` and deduce whether the cookie was set yesterday or 10 seconds ago.

### 2.1. Multiple cookies require multiple Set-Cookie fields

```http
Set-Cookie: sid=opaque-id; Path=/; Secure; HttpOnly
Set-Cookie: locale=vi; Path=/; Max-Age=3600
```

Never fold `Set-Cookie` headers with commas. The syntax `Expires=Wed, 09 Jun 2027 10:18:14 GMT` itself contains commas, making `Set-Cookie` distinct from ordinary comma-separated HTTP list headers.

### 2.2. Cookie name/value is not expiry metadata

If a request carries:

```http
Cookie: expiresAt=2099-01-01
```

that is merely a client-sent value, **not an Expires attribute**, and cannot authenticate a server session. Avoid using plaintext cookies like `role=admin` or `loginUntil=...` to make authorization decisions.

## 3. Session cookies: no valid persistent expiry

Example:

```http
Set-Cookie: theme=dark; Path=/; SameSite=Lax
```

Without `Max-Age` or `Expires`, the cookie follows the user agent's browsing-session lifecycle. **HTTP does not mandate a default 30-minute TTL**, nor is there any rule that "closing one tab makes the cookie vanish."

A session cookie can be set for an SID:

```http
Set-Cookie: __Host-sid=unguessable-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

This remains a session cookie in terms of **browser storage**, even though the backend may enforce a 20-minute idle timeout or an 8-hour absolute timeout.

### 3.1. Browser closing, crashes, and session restore

Browsers often provide an option to restore windows/tabs after restarts or crashes. Some browsers **restore session cookies too** to resume the browsing session. Thus:

- Closing a tab does not guarantee deleting the cookie.
- Closing the entire browser does not guarantee immediate SID deletion under every configuration.
- Users may clear cookies before the browser would remove them.
- Private/incognito contexts have their own storage and termination policies.

**Never rely on session cookies as your sole logout mechanism or sole security timeout.** The server must check SID expiry/revocation independently.

### 3.2. Session cookies are not automatically safer

`Session cookie` is a lifetime classification, not a security attribute. Without `Secure`, the cookie can go over insecure HTTP; without `HttpOnly`, origin JavaScript can read it when eligible. SIDs require dedicated security design.

## 4. Persistent cookies: a valid expiry is no guarantee of living forever

Two ways to create one:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
Set-Cookie: theme=dark; Path=/; Expires=Wed, 09 Jun 2027 10:18:14 GMT
```

- `locale` has a relative lifetime of roughly **30 days** from when Set-Cookie is processed.
- `theme` expires at an **absolute timestamp**.

Persistent cookies can be deleted **sooner** due to: users clearing site data, browser profiles/private mode, anti-tracking policies, cookie count/size limits, security settings, re-setting or deleting the cookie, cookie jar eviction, and user agent rules.

**A persistent cookie is not synonymous with "Remember me" or a long-lived login.** A `theme=dark` cookie can persist for months without authenticating any user. A persistent SID can be revoked immediately by the backend.

## 5. Max-Age: relative lifetime in seconds

Syntax:

```http
Set-Cookie: name=value; Path=/; Max-Age=<seconds>
```

Examples:

| Max-Age | Requested Duration |
|---|---|
| `10` | Roughly 10 seconds |
| `30` | Roughly 30 seconds |
| `60` | Roughly 1 minute |
| `1800` | Roughly 30 minutes |
| `3600` | Roughly 1 hour |
| `86400` | Roughly 1 day |
| `604800` | Roughly 7 days |
| `2592000` | Roughly 30 days |
| `31536000` | Roughly 365 days, not strictly "one calendar year" |
| `0` | Expires immediately; commonly used to delete cookies |
| `-1` | Expires immediately per rules |

### 5.1. Max-Age is in seconds, not milliseconds

Wrong if intending 30 seconds:

```http
Set-Cookie: challenge=1; Max-Age=30000
```

`30000` is **30,000 seconds**, about 8 hours and 20 minutes. Correct:

```http
Set-Cookie: challenge=1; Path=/; Max-Age=30
```

JavaScript `Date.now()` uses milliseconds, whereas `Max-Age` uses seconds. Never copy calculations from JS without converting units.

### 5.2. GET requests do not automatically extend Max-Age

For example, at 10:00 the browser receives:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=600
```

The cookie asks to expire around **10:10**. If the user sends GET at 10:05:

```http
GET /help HTTP/1.1
Host: app.example.com
Cookie: locale=vi

```

the cookie **is not automatically extended** to 10:15. If the server wants to refresh the cookie, it must return a new `Set-Cookie`.

### 5.3. Refreshing can extend lifetime

```http
HTTP/1.1 200 OK
Set-Cookie: locale=vi; Path=/; Max-Age=600

```

If the browser accepts this response to update the existing cookie, the deadline is recalculated. No standard requires every response to auto-refresh. "Sliding cookies" are an application policy that adds overhead and affects caching behavior.

### 5.4. Negative values, 0, and invalid values

`Max-Age=0` or negative integers indicate immediate expiration. `Max-Age=1.5` is not a valid integer; browsers may ignore the malformed attribute, fall back to a valid Expires if present, or treat the cookie as a session cookie if no other expiry exists.

Do not rely on huge numbers, overflow, signs, or odd whitespace to keep a cookie alive for decades. User agents may cap lifetimes.

## 6. Expires: absolute timestamp

```http
Set-Cookie: theme=dark; Path=/; Expires=Wed, 09 Jun 2027 10:18:14 GMT
```

`Expires` specifies a point in time in compatible HTTP/cookie date format, normally written in GMT. It **does not represent a span of seconds**. Once that timestamp is reached or passed, the cookie should no longer be selected for sending.

### 6.1. Server and client clocks differ

Example:

```http
HTTP/1.1 200 OK
Date: Wed, 09 Jun 2027 10:00:00 GMT
Set-Cookie: theme=dark; Path=/; Expires=Wed, 09 Jun 2027 11:00:00 GMT

```

The server intends the cookie to expire roughly 1 hour later by its clock. However, clients may have clock skew. Some browsers use `Date` to compensate when computing expiry, yet **this is not guaranteed across all user agents/HTTP libraries**. When expressing a duration, `Max-Age` is usually clearer.

### 6.2. Expires in the past

```http
Set-Cookie: theme=; Path=/; Expires=Thu, 01 Jan 1970 00:00:00 GMT
```

Requests deleting a cookie with the matching scope. For modern browsers, `Max-Age=0` is typically cleaner. It can be combined with a past Expires to support certain legacy clients.

### 6.3. Expires uses GMT, not UI timezone

Even if the user is in Vietnam or another time zone, the `Expires` timestamp is expressed in GMT/UTC. Never replace `GMT` with a local time zone label when emitting the header.

### 6.4. The Date header differs from Expires

`Date` is the HTTP message timestamp; `Expires` inside `Set-Cookie` is the cookie's expiry; an **independent `Expires` response header** relates to HTTP cache freshness under certain conditions. Never mix up the three meanings.

## 7. When both Max-Age and Expires are present: Max-Age wins

```http
Set-Cookie: locale=vi; Path=/; Max-Age=3600; Expires=Wed, 09 Jun 2027 10:18:14 GMT
```

When `Max-Age` is **valid**, the browser applies lifetime using Max-Age. `Expires` is neither added onto it nor picked as a later date.

| Attributes in One Set-Cookie | Expected Outcome |
|---|---|
| `Max-Age=3600; Expires=Wed, 09 Jun 2027 10:18:14 GMT` | Roughly 1 hour |
| `Max-Age=0; Expires=Wed, 09 Jun 2027 10:18:14 GMT` | Deleted immediately, even though Expires is in the future |
| `Max-Age=120; Expires=Thu, 01 Jan 1970 00:00:00 GMT` | Roughly 120 seconds |
| Only `Expires=Wed, 09 Jun 2027 10:18:14 GMT` | Until the absolute timestamp |
| No valid expiry attribute | Session cookie |

### 7.1. When should both be sent?

A server can emit `Max-Age` alongside `Expires` for compatibility with older clients. Keep both values **consistent with the same intent** and test target clients. **Never use Expires to "override" a valid Max-Age.**

### 7.2. Do not calculate as Max-Age plus Expires

`Max-Age=3600; Expires=...` does not mean "take Expires date and add 1 hour," nor does it mean the browser picks the larger value. They are simply two ways to express expiry with a strict precedence rule.

## 8. Lifetime processing diagram

```mermaid
flowchart TD
    A["Response Set-Cookie"] --> B{"Cookie valid/accepted by user agent?"}
    B -->|No| X["Do not store"]
    B -->|Yes| C{"Valid Max-Age?"}
    C -->|Yes| D{"Max-Age greater than 0?"}
    D -->|No| X
    D -->|Yes| E["Store with relative expiry"]
    C -->|No| F{"Valid Expires?"}
    F -->|Yes| G{"Expires in the future?"}
    G -->|No| X
    G -->|Yes| H["Store with absolute expiry"]
    F -->|No| I["Browser session cookie"]
    E --> J["Cookie jar"]
    H --> J
    I --> J
    J --> K{"Unexpired and URL/policy match?"}
    K -->|Yes| L["Request Cookie: name=value"]
    K -->|No| M["Do not send"]
    L --> N{"New Set-Cookie response?"}
    N -->|Yes| A
```

This diagram illustrates only the lifetime decision; Domain, Path, Secure, SameSite, partitioning, storage eviction, and privacy policies also govern whether a cookie is stored or sent.

## 9. Browser restarts, private mode, and quotas

| Scenario | Session Cookie | Persistent Cookie |
|---|---|---|
| Closing one tab | Not guaranteed to be deleted | Usually remains |
| Closing browser, reopening | Depends on session restore/policy | Can remain if unexpired |
| Browser crashes and restores | Can be restored | Can remain |
| Clearing cookies/site data | Can be lost | Can be lost |
| Private/incognito session ends | Follows private-mode policy | Follows private-mode policy |
| Server invalidates SID | Cookie may still appear in jar | Cookie may still appear in jar |
| Cookies exceed quota | Can be evicted | Can be evicted |

Never promise "session cookies disappear when Chrome closes" or "Max-Age=365 days is guaranteed to last 365 days." User agents reserve the right to delete early, cap persistent durations, or change policies across versions.

### 9.1. Partitioning and third-party restrictions

Some browsers support partitioned cookies (`Partitioned`) and third-party cookie blocking policies. Therefore, **having a valid Expires/Max-Age does not guarantee a cookie will be stored or sent inside a cross-site iframe**. Check context, site, Secure, SameSite, partition key, and browser-specific policies.

### 9.2. Cookie expiry is not a transaction termination mechanism

An in-progress checkout can live in the database longer than a cookie. If the browser loses its SID, the app can ask the user to log in again and recover the draft by user ID, depending on policy. Never store an entire critical workflow solely in a cookie expecting the browser to guarantee its lifetime.


## 10. Deleting cookies: Max-Age=0 fails if scope is wrong

To request deleting a cookie, the server can emit:

```http
Set-Cookie: locale=; Path=/; Max-Age=0; SameSite=Lax
```

Or combine with a past expiry for older clients:

```http
Set-Cookie: locale=; Path=/; Max-Age=0; Expires=Thu, 01 Jan 1970 00:00:00 GMT
```

**Setting an empty value without an expiry does not guarantee deletion.** `Set-Cookie: locale=; Path=/` can create or update a cookie holding an empty string.

### 10.1. Name, Domain, and Path must match

Old cookie:

```http
Set-Cookie: draft=abc; Path=/checkout; Max-Age=3600; Secure
```

This command **does not necessarily** delete the `Path=/checkout` cookie:

```http
Set-Cookie: draft=; Path=/; Max-Age=0; Secure
```

You must use the matching scope:

```http
Set-Cookie: draft=; Path=/checkout; Max-Age=0; Secure
```

Similarly for `Domain=example.com` cookies: match the stored domain scope when deleting. For partitioned cookies, also consider the partition key and context.

### 10.2. Deleting __Host- must still satisfy prefix constraints

Previously set:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Deletion request:

```http
Set-Cookie: __Host-sid=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
```

Browsers supporting `__Host-` require the cookie from a secure origin, with Secure, Path=/, and **no Domain**, even when deleting. If the deletion violates those rules, the browser can reject it.

### 10.3. Deleting a cookie does not equal revoking a session

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Session Store
    B->>A: POST /logout + Cookie sid
    A->>S: Invalidate SID
    S-->>A: No longer valid
    A-->>B: 303 + Set-Cookie sid=; Max-Age=0
    B->>A: GET /account, old SID gone
    A-->>B: 401 or redirect /login
```

If an old SID was leaked, another client can still try using it even after the user's browser deleted the cookie. **The server must revoke/expire the credential**, not rely solely on Max-Age=0.

## 11. Renewing a cookie differs from extending a server session

There are three distinct actions:

1. **Renewing the cookie:** the server returns `Set-Cookie` again with a fresh Max-Age/Expires.
2. **Extending the session store TTL:** the server pushes back the backend record's expiry per policy.
3. **Rotating the session/token:** issuing a new credential and replacing/revoking the old one.

Seeing a request with `Cookie: sid=...` **does not prove** any of the above occurred.

### 11.1. Sliding idle timeout example

```text
10:00  Login
       Browser receives sid=S1; Max-Age=1800
       Server sets session idle deadline 10:30

10:15  GET /account + sid=S1
       Server validates session
       Per policy: extends server deadline to 10:45
       May return Set-Cookie sid=S1; Max-Age=1800

10:35  GET /account + sid=S1
       Succeeds only if both cookie and server session remain valid
```

If you refresh only the session store without refreshing the cookie, the browser cookie may expire early. If you refresh only the cookie while the session store TTL expires, the browser will send the SID and receive `401`.

### 11.2. Idle and absolute timeouts

- **Idle timeout:** expires after a defined period of inactivity.
- **Absolute timeout:** expires after a fixed duration from login/creation, regardless of user activity.
- **Revocation:** invalidated prior to normal timeout.
- **Cookie expiry:** causes the browser to stop sending the credential even if the server record still exists.

A system might set cookie Max-Age to 7 days while enforcing a 12-hour server absolute timeout and 30-minute idle timeout. A user returning after 2 days may still have the cookie, yet the backend requires a fresh login.

### 11.3. Caution with auto-refreshing on every response

Refreshing Set-Cookie on every request adds overhead, causes competing expiry updates across tabs, complicates caching, and can let sessions live forever if an absolute timeout is missing. Use a refresh threshold and explicit server-side policy checks.

## 12. Remember me: more than just increasing SID Max-Age

A "Remember me" checkbox restores **authentication capability when the user returns**, yet must never be implemented by trusting:

```http
Set-Cookie: userId=u42; Max-Age=31536000
```

Because a caller can send `Cookie: userId=u43`. A self-asserted user ID is not a safe credential.

A viable two-layer design has:

- **Short-lived session SID:** authenticated session with policy-driven timeouts/authorization.
- **Separate remember-me credential:** unguessable token with bounded lifetime and scope, verified by the backend, rotated/revoked as needed.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as App
    participant S as Auth Store
    B->>A: GET /account + remember-token
    A->>S: Check token expiry/revocation/device policy
    S-->>A: Valid or invalid
    alt Valid and policy permits
        A->>S: Rotate remember token, create new session
        A-->>B: Set-Cookie new session SID
    else Invalid
        A-->>B: 401 or redirect /login
    end
```

This is an **architectural pattern**, not behavior automatically generated by Max-Age. For sensitive transactions, the system may demand MFA/reauthentication even when remember-me is valid.

### 12.1. Remember-me token security requirements

- CSPRNG to generate unpredictable tokens; never use sequential user IDs.
- Secure, HttpOnly, SameSite, and host-only/`__Host-` where appropriate.
- Check expiry on the backend, not solely in the cookie.
- Rotate/revoke on logout, password change, or suspected compromise per policy.
- Limit devices and provide a "log out all sessions" option.
- Never log real tokens; never put tokens in URL queries.
- Never extend lifetimes indefinitely just because of background polling.

## 13. JWT exp, session TTL, and cookie expiry are three clocks

A cookie can hold a signed token, yet the token has its own expiry:

| Item | Lifetime/Validation |
|---|---|
| `Set-Cookie: auth=token; Max-Age=86400` | Browser tries to store cookie for ~1 day |
| JWT with `exp` at 12:00 | Server rejects token after exp per validation |
| Server-side revocation list | Can revoke earlier than both expiries |
| `Authorization: Bearer ...` | Client sends token without Cookie; expiry enforced by server/token validation |

If the cookie lasts 1 day while the JWT expires in 15 minutes, the browser can still send the **expired token**: the server must reject it. Conversely, if the token is still valid yet the browser deleted the cookie, the client stops sending the token via cookie.

**Signed does not mean encrypted.** Standard JWT payloads are readable and should not hold passwords/secrets/unnecessary PII.

## 14. Secure, HttpOnly, SameSite, and independent lifetime

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=1800
```

| Attribute | Protects / Controls | Cannot Do |
|---|---|---|
| `Max-Age=1800` | Cookie lifetime roughly 30 minutes | Does not authenticate SID |
| `Secure` | Restricts sending over insecure channels | Does not encrypt cookie on disk |
| `HttpOnly` | Restricts JavaScript reading via document.cookie | Does not stop XSS from making requests |
| `SameSite=Lax` | Restricts some cross-site contexts | Does not replace CSRF protection |
| No `Domain` | Host-only scope | Does not replace authorization |
| `Path=/` | Limits eligible request paths | Is not a security boundary |
| `__Host-` prefix | Forces Secure, Path=/, no Domain in supporting browsers | Does not prove session is still valid |

A session cookie is not automatically secure; a persistent cookie with Secure/HttpOnly is also vulnerable to session hijacking if the SID leaks into server logs.

### 14.1. SameSite=Lax can still carry cookies on top-level GETs

Browsers can send Lax cookies when a user clicks a cross-site link leading to a top-level GET under certain conditions. If `GET /orders/42/cancel` cancels an order, that is a **GET with side effects** bug creating CSRF exposure. GET/HEAD must stay safe; state-changing operations must use proper unsafe methods, CSRF checks, and authorization.

### 14.2. Exposure window of persistent credentials

Cookies carrying long-lived SIDs/tokens widen the time window during which a leaked credential can be reused. Do not equate a persistent `theme` preference cookie with a persistent authentication cookie. Protect credentials according to sensitivity, not just attribute names.

## 15. Cookie is unexpired yet Domain/Path do not match

Suppose a response from `app.example.com/auth/login` sets:

```http
Set-Cookie: sid=opaque-id; Max-Age=3600; Secure
```

Without Path, the browser computes **default-path** from the request URL, typically `/auth`. Consequently, `GET /account` **does not send** the SID even though the cookie has 1 hour left.

Independent conditions:

- **Domain/host-only:** app cookies do not automatically go to the api subdomain.
- **Path:** `Path=/docs` matches `/docs` and `/docs/help`, not `/docs2`.
- **Secure:** Secure cookies are not sent over plain insecure HTTP.
- **SameSite/partition:** can block cookies in cross-site contexts.
- **Credentials mode:** cross-origin browser fetch needs compatible configuration.

A cookie with `Max-Age=31536000` **does not expand host/path scope**.

## 16. Redirects after login and Set-Cookie on 303

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

The browser can accept `Set-Cookie` on the 303 response and then GET `/account`. No separate `200` response is needed first. Cookie lifetime still follows the received attributes.

If a response from `auth.example.com` sets a host-only cookie and redirects `Location: https://app.example.com/account`, the browser **does not automatically send** the auth cookie to app. A valid auth flow must establish a separate session on app, never putting the SID in a query string as a workaround.

| Redirect Status | Important Method Behavior |
|---|---|
| `301`/`302` | Legacy compatibility rules with POST |
| **`303`** | Commonly uses GET to view result after POST |
| **`307`** | Preserves method when following |
| **`308`** | Preserves method, permanent move |

The request after a redirect selects cookies **afresh for the target URI**, rather than copying all cookies from the prior request.

## 17. Cookie Max-Age differs from HTTP cache max-age

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: private, max-age=600
Set-Cookie: locale=vi; Path=/; Max-Age=2592000

<html><body>Home</body></html>
```

- **`Set-Cookie: Max-Age=2592000`:** cookie asks to last ~30 days.
- **`Cache-Control: max-age=600`:** HTTP response freshness is ~10 minutes under cache rules.

These two clocks **do not add together or extend each other**.

### 17.1. Response Expires differs from cookie Expires

```http
HTTP/1.1 200 OK
Expires: Wed, 09 Jun 2027 10:18:14 GMT
Set-Cookie: theme=dark; Expires=Wed, 09 Jun 2027 12:00:00 GMT; Path=/

<html><body>Demo</body></html>
```

Response-level `Expires` governs cache freshness; `Expires` inside `Set-Cookie` governs cookie lifetime. Never use one to compute the other.

### 17.2. Set-Cookie does not automatically forbid all caching

A response with Set-Cookie is not unconditionally uncacheable by default. For sensitive data:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","plan":"standard"}
```

`private` restricts shared caches; `no-store` tells HTTP caches not to store the request/response. A GET with a Cookie header also does not automatically cause every shared cache to bypass caching; proper Cache-Control, Vary, cache keys, and CDN settings are required.

## 18. Locale cookies in content negotiation

A persistent preference:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Max-Age=2592000
```

Request to `docs.example.com` if scope and browser policies allow:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept: text/html
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi

```

The server can prioritize the locale cookie or Accept-Language per **API contract**; no rule requires every server to prioritize cookies.

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Guide</body></html>
```

A cookie with a long Max-Age set **host-only on app** will not automatically go to docs. Domain/Path and lifetime are separate conditions. `Vary: Cookie` can produce many cache variants; for public documentation, consider language-specific URIs.


## 19. Fetch/CORS: an unexpired cookie can still be withheld

Frontend at `https://app.example.com` calls API `https://api.example.com`:

```javascript
const response = await fetch("https://api.example.com/account", {
  method: "GET",
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (response.status === 401) {
  // User needs to re-authenticate or server-side session expired.
}
```

`credentials: "include"` lets the browser consider credentials on cross-origin requests, yet **does not override** Domain/Path/Secure/SameSite/expiry, partitioning, or browser privacy policies.

The server needs proper CORS to let the frontend **read credentialed responses**, e.g.:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Never use `Access-Control-Allow-Origin: *` to let scripts read credentialed responses under standard CORS. Successful CORS does not prove the session is unexpired or the caller has permission; the API must authenticate and authorize every request.

### 19.1. Same-site vs same-origin

Two HTTPS subdomains can be same-site yet cross-origin. A host-only cookie issued by `app.example.com` **does not automatically travel to `api.example.com`**; a host-only cookie issued by `api.example.com` itself can travel to the API if credentials mode/policies allow.

### 19.2. Browser Fetch blocks scripts from reading Set-Cookie

`Set-Cookie` is a forbidden response header for frontend JavaScript; `response.headers.get("Set-Cookie")` normally returns `null` in browsers even when the cookie was processed. Use DevTools Network/Storage to inspect lifetimes instead of trying to expose session credentials via JS.

### 19.3. A CORS error can arrive after the server processed the POST

If the browser successfully sent the POST yet was blocked from reading the response due to CORS, JavaScript sees an error even though the origin committed. **Never automatically retry transactions just because the frontend missed the response.** Reconcile the operation and use idempotency keys when the API supports them.

## 20. HTTP/1.1, HTTP/2, and HTTP/3 do not bind Max-Age to a socket

| Version | Transport Style | Relation to Cookies |
|---|---|---|
| HTTP/1.1 | Request line, headers, optional body; keep-alive | Set-Cookie response, Cookie request |
| HTTP/2 | Pseudo-headers and multiple streams over TCP | Cookie lifetime managed by client, independent of stream |
| HTTP/3 | HTTP streams over QUIC | Same cookie semantics, independent of QUIC connection |

Representation of an HTTP/2 GET:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /account
cookie = __Host-sid=opaque-id
```

A new connection does not delete cookies; a reused connection does not extend cookies. HTTP/2 has compression-friendly mechanisms for splitting Cookie fields and cross-protocol joining rules, yet **multiple Set-Cookie response headers must never be folded with commas**.

### 20.1. HTTP status codes and transport errors

- `401 Unauthorized`: missing/invalid credential or authentication needed, **not necessarily an expired cookie**.
- `403 Forbidden`: caller is denied by authorization/policy.
- `419` in some frameworks is a **non-standard application status**, not a universal HTTP standard code for session timeout.
- `502`/`504`: gateway/upstream errors; do not themselves prove cookie expiry.
- DNS/TLS/TCP/QUIC exceptions before a response: **no HTTP status** to read.

Clients must inspect full URL, method, status, headers, and body to classify failures rather than blaming every `401` on `Max-Age`.

### 20.2. Cookies do not prevent duplicate POSTs after timeouts

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: POST /orders + Cookie sid
    S->>D: Commit Order O-101
    D-->>S: Success
    S--xC: Response lost
    Note over C: Unknown whether transaction committed
    C->>S: Retry POST with same Cookie sid
    S->>D: May create Order O-102
```

An SID represents the caller/session, **not an operation ID**. If an API supports `Idempotency-Key`, clients must follow the contract and the server must store/reconcile results. Neither persistent nor session cookies guarantee idempotence.

## 21. Practicing with cURL: observing Set-Cookie and cookie jars

URLs like `https://app.example.com` are illustrative syntax only; endpoints are not guaranteed to exist. **Test only on authorized lab systems.** Cookie jars can contain real SIDs; restrict file permissions and keep them out of Git/tickets/chat.

### 21.1. Observing Set-Cookie responses

```bash
curl -i 'https://app.example.com/login'
```

`-i` prints status/headers/body. Identify which cookies lack Max-Age/Expires (session), which are persistent, and whether security attributes are present. GET login might not set cookies, depending on the API.

### 21.2. Logging in and writing the jar

```bash
# Credentials are synthetic lab data only.
curl -i \
  --cookie-jar cookies-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"user":"linh","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` usually sends POST; `--cookie-jar` writes accepted cookies to the file. **Real passwords on the command line can leak via shell history/process lists**; production requires safe secret input methods.

### 21.3. Resending the cookie jar

```bash
curl -i \
  --cookie cookies-lab.txt \
  'https://app.example.com/account'
```

`--cookie` reads the jar so the client selects cookies by URL/scope. If the request omits expected cookies, check whether the cookie was accepted/stored, its expiry, Domain/Path, and HTTPS.

### 21.4. Updating the jar after each response

```bash
curl -i \
  --cookie cookies-lab.txt \
  --cookie-jar cookies-lab.txt \
  'https://app.example.com/account'
```

The client may receive a new Set-Cookie refreshing lifetime. If you use `--cookie` without specifying jar output on later calls, the jar file will not reflect updates from the response.

### 21.5. Use verbose mode cautiously

```bash
curl -v --max-time 10 \
  --cookie cookies-lab.txt \
  'https://app.example.com/account'
```

`-v` can print request/response headers including the SID, so **never share raw logs**. Before filing a bug report, mask Cookie/Set-Cookie/Authorization values.

### 21.6. cURL is not a browser

cURL's cookie jar does not necessarily simulate SameSite, session restore, partitioned cookies, third-party blocking, or browser privacy settings. A working cURL command does not mean cookies persist/send identically inside an iframe in Chrome/Safari/Firefox.

`\` line continuations in examples are Unix shell syntax; in Windows PowerShell 5.1, use `curl.exe` when invoking real cURL instead of the alias.

## 22. Java 11+ HttpClient and CookieManager

`java.net.http.HttpClient` can use `CookieManager` to store cookies received from `Set-Cookie` and attach `Cookie` to subsequent requests. Example:

```java
import java.io.IOException;
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class CookieLifetimeClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager jar =
                new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(jar)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"user\":\"linh\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResponse.statusCode());
        // Never log Set-Cookie, session IDs, or passwords.

        if (loginResponse.statusCode() != 200
                && loginResponse.statusCode() != 204
                && loginResponse.statusCode() != 303) {
            return;
        }

        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                account,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("Account status: " + result.statusCode());

        if (result.statusCode() == 401) {
            System.out.println("Session missing, expired, or invalid.");
        } else if (result.statusCode() == 403) {
            System.out.println("Caller lacks permission.");
        } else if (result.statusCode() == 200) {
            System.out.println("GET succeeded per contract.");
        }
    }
}
```

**Explanation:**

1. `CookieManager` is the Java client's cookie jar; the app should not manually copy raw `Set-Cookie` into `Cookie`.
2. `.cookieHandler(jar)` lets multiple requests share the same jar without needing the same TCP connection.
3. `Redirect.NEVER` lets you observe redirect statuses rather than auto-following to another host.
4. `401`/`403` must be distinguished from a cookie whose Max-Age expired.
5. `IOException`/`InterruptedException` can occur before any HTTP status arrives; never map them to `500`.
6. **Java CookieManager is not a browser** and does not promise replicating session restore, SameSite, CORS, third-party blocking, partitioned cookies, or browser-specific lifetime caps.

The snippet illustrates against a hypothetical host, not guaranteeing endpoints exist or providing a full production program.

### 22.1. Java HttpCookie uses MaxAge in seconds

In the Java standard library, `java.net.HttpCookie` has `setMaxAge(long)` and `getMaxAge()` working with cookie age in **seconds**. A simple standalone snippet:

```java
import java.net.HttpCookie;

public class CookieAgeExample {
    public static void main(String[] args) {
        HttpCookie c = new HttpCookie("locale", "vi");
        c.setMaxAge(3600L);
        System.out.println(c.getMaxAge()); // 3600 (seconds)
        System.out.println(c.hasExpired()); // depends on check time

        c.setMaxAge(0L);
        System.out.println(c.hasExpired()); // true: requests immediate expiration
    }
}
```

Do not confuse `HttpCookie.setMaxAge` with framework configurations accepting milliseconds or duration objects. **Always verify the units of the API you use.**

### 22.2. CookieStore managing expiry is only one part, not authentication

Finding a cookie in the Java jar does not prove the server accepts the SID. The server still validates the token/session store and resource permissions, while the Java jar merely manages client-side data per its logic.

## 23. Jakarta Servlet: session cookies and persistent cookies

Example servlet helper setting a **preference** under `Path=/`:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public class PreferenceCookies {
    public static void setSessionPreference(HttpServletResponse response) {
        Cookie cookie = new Cookie("theme", "dark");
        cookie.setPath("/");
        cookie.setSecure(true);
        // Do not call setMaxAge: keeps default session cookie.
        response.addCookie(cookie);
    }

    public static void setPersistentPreference(HttpServletResponse response) {
        Cookie cookie = new Cookie("locale", "vi");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setMaxAge(2592000); // Seconds: 30 days.
        cookie.setAttribute("SameSite", "Lax"); // Servlet 6.0+
        response.addCookie(cookie);
    }

    public static void deleteLocale(HttpServletResponse response) {
        Cookie cookie = new Cookie("locale", "");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setMaxAge(0); // Requests deletion with matching scope.
        response.addCookie(cookie);
    }
}
```

**Note:** Servlet's `Cookie.setMaxAge(int)` takes **seconds**; a negative value in this API means a session cookie, while `0` means delete immediately. That is the Servlet API, not meaning you should emit `Max-Age=-1` in HTTP Set-Cookie to create a session cookie.

### 23.1. Session IDs should be managed by the container/framework

An `HttpSession` is normally managed by the container via a session cookie such as `JSESSIONID`. Configure `Secure`, `HttpOnly`, `SameSite`, `Path`, and host-only/Domain scope per container/framework version; rotate the SID on login and enforce timeouts/revocation in the backend.

**Never manually set a `JSESSIONID` cookie conflicting with the container** or assume a persistent `JSESSIONID` cookie keeps the server session alive until that date.

### 23.2. Logout must handle both sides

Invalidate `HttpSession`/server session on the backend and return an appropriate cookie-deletion command in the response. For container cookies, how deletion works and which Path/Domain are used depend on actual configuration; never assume every framework uses the same Path.

## 24. Inspecting in browser DevTools

A safe lifetime inspection workflow:

1. Open **Network**, select the request/response with `Set-Cookie`; record URL, status, and response Date if present.
2. Read each `Set-Cookie` individually: name, Domain, Path, Max-Age, Expires, Secure, HttpOnly, SameSite.
3. Go to **Application/Storage → Cookies** or the equivalent UI; check Expiration/Session values, noting that browsers display them differently.
4. Record the timestamp when Set-Cookie arrived and compare against Max-Age or Expires; never misread displayed local timezones.
5. Reload after a short test interval and verify whether the request `Cookie` carries the expected pair.
6. Check which host/path the post-login GET hits to avoid mistaking scope mismatches for expiry.
7. If the cookie is still present yet the server returns `401`, check backend TTL/revocation; if `403`, check permissions.
8. If the cookie exists yet JS `document.cookie` omits it, confirm `HttpOnly`; never remove protection just to debug.
9. If the browser did not store it, inspect blocked reasons (Secure/SameSite/third-party/privacy/quota).
10. Never screenshot or paste real SIDs into tickets or chat; use request IDs and sanitized metadata.

### 24.1. Two-cookie experiment without login

Use two test responses on a lab system:

```http
Set-Cookie: transient=1; Path=/; Max-Age=10
Set-Cookie: persistent=1; Path=/; Max-Age=120
```

Immediately after the response, requests can send both. After roughly 11 seconds, assuming no refreshing Set-Cookie and no interfering browser policy, `transient` should no longer be sent while `persistent` can remain. Test reloading at different times and check Network request Cookie rather than relying on document.cookie if HttpOnly is used.

### 24.2. Conflicting Expires/Max-Age experiment

```http
Set-Cookie: precedence=1; Path=/; Max-Age=15; Expires=Wed, 09 Jun 2027 10:18:14 GMT
```

In a compliant environment when received prior to the absolute timestamp, after just over 15 seconds the cookie should stop being sent because **Max-Age takes precedence**. If a browser applies a different cap, document the exact conditions; never assume every client behaves identically.

## 25. Lifetime troubleshooting table

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Cookie disappears immediately after Set-Cookie | `Max-Age=0`/negative, past Expires, browser blocked | Check actual response and blocked reason |
| Cookie lasts 8 hours instead of 30 seconds | Max-Age supplied in milliseconds | Convert to seconds |
| Cookie lasts ~1 hour despite Expires next year | Max-Age overrides Expires | Read both attributes |
| Cookie survives closing a tab | Browsing session has not ended | Never rely on closing a tab as logout |
| Cookie remains after browser restart | Session restore or persistent cookie | Check expiry/policy and server validation |
| Persistent cookie disappears early | User/site data cleanup, privacy caps, eviction | Check browser version/storage policy |
| Cookie still present yet `401` after 30 minutes | Server idle timeout | Check session store/backend TTL |
| Cookie still present yet `401` after logout | SID revoked on backend | This may be correct behavior |
| Cookie expired yet Redis session remains | Two TTLs out of sync | Design independent cleanup/expiry |
| GET works then suddenly `401` | Cookie expired or token exp/revoked | Classify via request Cookie and backend logs |
| SID missing after redirect to app | Host-only cookie of auth host | Needs proper app session/SSO |
| Cookie alive yet GET /cart lacks it | Path/Domain mismatch | Check scope, default-path |
| Cookie fails to clear completely | Deleted with wrong Domain/Path/partition | Delete original scope, check prefix |
| Cookie `__Host-sid` fails to delete | Delete response lacks Secure/Path=/ | Keep prefix constraints |
| Browser cookie differs from cURL | Privacy/SameSite/partition differences | Test in real browser |
| Persistent cookies bloat headers | Storing large state or too many cookies | Shrink cookie payload/count |
| Proxy returns `431` | Request headers too large | Reduce cookies and scope |
| User A's account appears to B | Wrong shared cache policy/key | Private/no-store, CDN config, authorization |
| `504` after payment | Gateway timeout, origin may have processed | Reconcile operation before retrying |
| Browser JS cannot see Set-Cookie | Forbidden response header | Inspect Network/Storage instead of Fetch headers |
| `419` on framework | Application-specific status, often CSRF/session | Read framework contract, do not treat as standard HTTP code |
| Expires shows offset local time | UI timezone differs from GMT | Convert timezones and clock skew accurately |

### 25.1. Layer-by-layer debugging checklist

1. **Which URL issued Set-Cookie?** Host, Path, HTTPS, redirects?
2. **What type was set?** Session or persistent? Valid Max-Age/Expires?
3. **If both present:** does Max-Age take precedence? Is it 0/negative?
4. **Check units:** seconds or milliseconds?
5. **Was the cookie stored?** Browser blocked reason/quotas/session restore?
6. **Does the next request carry Cookie?** Domain/Path/Secure/SameSite/partition/credentials?
7. **If the cookie is alive and sent:** is the server session/token valid or revoked?
8. **If logout:** did the server invalidate/revoke and the browser delete the right scope?
9. **If inconsistent across tabs/devices:** any refresh, rotation, or race condition?
10. **If stale response:** check HTTP Cache-Control/Expires; do not mix with cookie lifetime.
11. **If cross-origin:** CORS preflight, actual request, credentials mode, and privacy?
12. **If network failure:** was an HTTP status received? Never infer cookie expiration from a timeout.
13. **Never log credentials:** use only cookie names, metadata, and sanitized request IDs.

## 26. Self-check questions

**Q1.** Is `Set-Cookie: theme=dark; Path=/` a session cookie or a persistent cookie?

*Answer:* Session cookie, because it has no valid Max-Age/Expires.

**Q2.** What is the requested lifetime of `Set-Cookie: locale=vi; Max-Age=3600`?

*Answer:* Roughly 1 hour, since Max-Age is measured in seconds.

**Q3.** Is Max-Age in HTTP measured in milliseconds or seconds?

*Answer:* Seconds. `Max-Age=30000` is not 30 seconds, it is 30,000 seconds.

**Q4.** Does `Max-Age=0` mean a session cookie?

*Answer:* No. It means expire/delete immediately.

**Q5.** Does `Max-Age=-1` mean keep the cookie for 1 second ago?

*Answer:* No. Negative values signify immediate expiration per rules.

**Q6.** Is `Expires=Wed, 09 Jun 2027 10:18:14 GMT` a duration or a timestamp?

*Answer:* An absolute timestamp in GMT.

**Q7.** If both `Max-Age=60` and an Expires far in the future are present, how long is the cookie kept?

*Answer:* Roughly 60 seconds; valid Max-Age takes precedence.

**Q8.** What if `Max-Age=0` and Expires is next year?

*Answer:* Requests immediate deletion, because Max-Age takes precedence.

**Q9.** Is a session cookie guaranteed to be deleted immediately when the user closes one tab?

*Answer:* No. Browsers have browsing sessions/session restore and their own policies.

**Q10.** Is a persistent cookie guaranteed to survive until its Expires date?

*Answer:* No. User agents or users can delete it early or cap its lifetime.

**Q11.** Does a GET request carrying Cookie automatically extend Max-Age?

*Answer:* No. A new Set-Cookie response is needed to renew the cookie.

**Q12.** The SID cookie is unexpired yet the server session TTL expired; should access be granted?

*Answer:* No. The backend must verify an active session.

**Q13.** The server session is unexpired yet the browser deleted the SID cookie; will the next request be recognized automatically?

*Answer:* Not by default. The request lacks the SID and requires an appropriate credential/flow.

**Q14.** Does `Cookie: expiresAt=2099-01-01` force the server to keep the login valid until 2099?

*Answer:* No. That is client data, not a verified expiry.

**Q15.** Is deleting a cookie by setting an empty value without Max-Age/Expires guaranteed to remove it?

*Answer:* No. It may create a cookie with an empty value.

**Q16.** Does deleting `draft` at Path=/ guarantee deleting a `draft` cookie at Path=/checkout?

*Answer:* No. The exact cookie identity/scope is required.

**Q17.** Does deleting the SID in the browser prevent an exposed old SID from being used on another client?

*Answer:* No. The session/token must be revoked on the backend.

**Q18.** With a 30-day Max-Age, can the backend enforce a 30-minute idle timeout?

*Answer:* Yes. The two timeout mechanisms are independent.

**Q19.** The JWT `exp` has passed yet the cookie holding the JWT has not; should the server accept the token?

*Answer:* No. Token validation must reject expired tokens.

**Q20.** Does SameSite=Lax stop every cross-site GET from carrying cookies?

*Answer:* No. Certain top-level navigations using safe methods can carry the cookie.

**Q21.** Can an unexpired host-only cookie from `app.example.com` be sent to `api.example.com`?

*Answer:* No. Domain/host scope still must match.

**Q22.** If a 303 response has Set-Cookie, can the browser process it?

*Answer:* Yes, per cookie policy; the redirected request then re-selects Cookies for the target URL.

**Q23.** Does `Cache-Control: max-age=60` automatically set a cookie lifetime of 60 seconds?

*Answer:* No. That is HTTP response cache freshness, separate from Set-Cookie Max-Age.

**Q24.** Is response `Expires` synonymous with cookie Expires?

*Answer:* No. One field controls caching, while the attribute controls the cookie.

**Q25.** Does `credentials: "include"` force browsers to send expired cookies?

*Answer:* No. Cookie expiry and other policies still apply.

**Q26.** Does cURL sending a cookie prove a browser third-party iframe will also send it?

*Answer:* No. Browsers have their own SameSite/third-party/partitioning policies.

**Q27.** Does keeping an HTTP/3 QUIC connection open extend Max-Age?

*Answer:* No. Cookie lifetime is determined by the user agent and Set-Cookie.

**Q28.** On a POST timeout, does retrying with the same cookie guarantee no duplicate order is created?

*Answer:* No. Cookies are not idempotency keys/operation IDs.

## 27. Key takeaways

**Session cookies** have no valid persistent expiry; **persistent cookies** have a lifetime from Max-Age or Expires. `Max-Age` uses **relative seconds**, while `Expires` uses an **absolute GMT timestamp**. When both are present and Max-Age is valid, **Max-Age takes precedence**. `Max-Age=0` or negative integers request immediate expiration; proper deletion must match name, Domain, Path, and partition context when present.

**Cookie lifetime is not login lifetime.** Browsers may keep session cookies via session restore, delete persistent cookies early, or retain cookies after the backend revoked the SID. Verify server-side session/token expiry, idle/absolute timeouts, rotation, and authorization; logout must revoke credentials and delete matching cookies.

**Set-Cookie travels in responses, Cookie travels in requests**; request Cookie does not auto-refresh lifetime. `Secure`, `HttpOnly`, `SameSite`, host-only/Domain, Path, partitioning, and credentials mode govern security/scope yet **do not replace expiry or permissions**. HTTP cache `max-age` and response `Expires` are separate mechanisms from cookie `Max-Age`/`Expires`.

When debugging, trace **URL + method + status + Set-Cookie response + cookie jar + Cookie request + server session store**, checking redirects, CORS, caching, content negotiation, and transport errors. HTTP/1.1/2/3 differ in framing yet do not manage user sessions or keep cookies alive longer.

### Standards and reference materials

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie lifecycle, Expires, Max-Age, storage, domain/path, and Cookie header.
- [RFC 6265 — Section 5.2.1 Expires Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.1): parsing Expires.
- [RFC 6265 — Section 5.2.2 Max-Age Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.2): parsing Max-Age and integer values.
- [RFC 6265 — Section 5.3 Storage Model](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.3): expiry, persistent flag, and user agent storage.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request-response, methods, status, redirects, and headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Cache-Control, freshness, and response Expires.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Expires/Max-Age precedence, Session cookies, browser restrictions.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): session/persistent cookies, session restore, and privacy.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS, and forbidden response headers.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): server session lifecycle, timeouts, rotation, and cookie flags.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): defending against CSRF with cookie-based authentication.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): transport versions sharing HTTP semantics.
