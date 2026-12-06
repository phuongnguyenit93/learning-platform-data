# What Is a Cookie: Set-Cookie in Responses and Cookie in Requests

**A cookie is a small piece of data stored by a user agent that can be sent back in eligible HTTP requests.** The core mechanism consists of **two headers carrying data in opposite directions**:

- **`Set-Cookie`** appears in the **response** from the server to ask the user agent to store, update, or delete a cookie.
- **`Cookie`** appears in the **request** from the client to send `name=value` pairs selected by URL, lifetime, security attributes, and user agent policy.

For example, the server returns `Set-Cookie: theme=dark; Path=/; Max-Age=2592000`. On an eligible subsequent GET, the browser may send `Cookie: theme=dark`. **The server does not need to resend Set-Cookie in every response; nor does the browser send attributes like Path, Max-Age, or HttpOnly in the Cookie request header.**

HTTP is structured around request–response exchanges and does not inherently define a login session spanning multiple requests. Cookies are one mechanism helping applications remember **context** such as UI preferences, a session ID, or a reference to a shopping cart. However, **cookies do not automatically authenticate a user or prove access permissions**: the server must verify the session/token and authorization for each protected resource.

This lesson belongs to the **Cookies and State** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Within the scope of understanding the HTTP request–response journey across URLs, methods, status codes, headers, bodies, HTTP/1.1–HTTP/3, and connections, the lesson practices reading/writing cookies and analyzing redirects, caching, content negotiation, and transport errors. A special focus is reading **Set-Cookie in the response** and **Cookie in the request** accurately rather than mixing up the two directions or treating a cookie as a complete server session.

After this lesson, you will be able to:

1. Clearly distinguish the direction, syntax, and responsibilities of `Set-Cookie` and `Cookie`.
2. Trace a cookie's lifecycle across login, redirects, subsequent requests, expiration, and logout.
3. Explain how **Domain, Path, Secure, HttpOnly, SameSite, Expires, Max-Age**, cookie prefixes, and browser policies decide when a cookie is sent.
4. Avoid pitfalls such as folding multiple `Set-Cookie` headers, echoing cookie attributes in `Cookie`, trusting unverified cookie values, or using cookies as authorization.
5. Distinguish preference cookies, opaque session identifiers, signed tokens, and business state residing on the server.
6. Diagnose why a cookie is not stored, not sent, blocked by CORS/SameSite, deleted with the wrong scope, or mishandled by caches/proxies.
7. Practice with HTTP messages, cURL cookie jars, and Java 11+ `HttpClient`/`CookieManager`.

## 1. Why does HTTP need a cookie mechanism?

Consider two independent requests:

```http
GET /shop HTTP/1.1
Host: shop.example.com
Accept: text/html

```

```http
GET /cart HTTP/1.1
Host: shop.example.com
Accept: application/json

```

Looking only at the method, URI, and headers above, the server **has no default session mechanism** to know both requests belong to the same customer. IPs can change; multiple users share proxies/NAT; HTTP/2/HTTP/3 can multiplex many streams. A TCP/TLS/QUIC connection **is not** an application login identity.

Cookies solve part of this: the server or JavaScript (where allowed) sets a small value on the user agent; the user agent sends that value back when URL and policy match. The server can use cookies for:

| Cookie Type | Example | Purpose | Trust Requirement |
|---|---|---|---|
| **Preference** | `locale=vi`, `theme=dark` | Remember language/UI | Validate against allowed values; never use as permission |
| **Session ID** | `sid=opaque-random-id` | Look up user session in session store | SID secret, unguessable, verified and authorized |
| **Signed state token** | `auth=signed-token` | Carry server-verifiable signed data | Verify signature, issuer, expiry, audience, revocation |
| **Anonymous cart reference** | `cartRef=opaque-id` | Identify a guest's shopping cart | Verify owner/capability and allowed operations |
| **CSRF-related cookie** | `csrf=nonce` in some architectures | Participate in anti-CSRF mechanism | Must implement a safe pattern, not just check presence |

**Cookies have no fixed "login" semantics at the HTTP layer.** `locale=vi` does not authenticate a user; `sid=...` only provides security if the server generates, manages, verifies, and revokes it properly.

## 2. Viewing the entire Set-Cookie → Cookie journey

Example application at `https://app.example.com`:

```mermaid
sequenceDiagram
    participant B as Browser / Cookie Jar
    participant S as Application Server
    participant R as Session Store
    B->>S: GET /account (no cookie yet)
    S-->>B: 401 or 303 to /login
    B->>S: POST /login + credentials
    S->>S: Check credentials
    S->>R: Create session SID-42 for user u42
    R-->>S: Active session
    S-->>B: 303 + Set-Cookie: __Host-sid=...
    Note over B: Store cookie per policy
    B->>S: GET /account + Cookie: __Host-sid=...
    S->>R: Verify SID and check expiry
    R-->>S: user u42
    S->>S: Check read permission on /account
    S-->>B: 200 OK + account representation
```

Six key points to remember:

1. `Set-Cookie` is a **response header**, not a request body.
2. The browser decides whether to **accept and store the cookie** based on Domain, Path, Secure, SameSite, expiry, privacy policies, and other rules.
3. On subsequent requests, the browser selects eligible cookies and sends them via the **`Cookie` request header**.
4. The server verifies the cookie's **value**; the fact that the browser sent it does not mean the cookie is valid.
5. A request does not have to use the same TCP connection as the request that created the cookie; the cookie can be sent after opening a new connection.
6. Login and authorization are **application rules**, whereas HTTP cookies are the transport mechanism for state between requests.

**There is no rule that every cookie successfully set via Set-Cookie will appear in every subsequent request.** Scope, lifetime, security flags, credentials mode, and browser policies can block it.

## 3. How do Set-Cookie and Cookie syntaxes differ?

### 3.1. Response Set-Cookie

General syntax:

```text
Set-Cookie: <name>=<value>; <attribute>[; <attribute>...]
```

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Set-Cookie: theme=dark; Path=/; Max-Age=2592000; SameSite=Lax
Cache-Control: private

<html><body>Dark theme remembered.</body></html>
```

Here:

- `theme=dark` is the **cookie-pair** consisting of name/value.
- `Path=/` specifies the applicable request path.
- `Max-Age=2592000` specifies the lifetime in seconds.
- `SameSite=Lax` restricts sending the cookie in cross-site contexts.

Attributes after `;` **do not become cookie-pairs sent back in requests**.

### 3.2. Request Cookie

A subsequent GET might look like:

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Accept: text/html
Cookie: theme=dark

```

If multiple cookies match:

```http
Cookie: theme=dark; locale=vi; __Host-sid=opaque-session-id
```

**The `Cookie` request header contains `name=value` pairs**; it does not attach `Path=/`, `SameSite=Lax`, `HttpOnly`, `Secure`, or `Expires` to the pair list. Those attributes belong only in `Set-Cookie` on responses or are stored by the user agent as metadata.

### 3.3. Direction comparison table

| Property | `Set-Cookie` | `Cookie` |
|---|---|---|
| Located in | **Response** from server | **Request** from client |
| Who initiates it? | Server (or script within browser limits) | User agent / client program |
| Main content | One cookie-pair with attributes | One or more cookie-pairs |
| Has `Path`/`Domain`/`SameSite`? | May be present | **Not sent back** as attributes |
| Role | Store/update/delete cookie | Transmit eligible cookies for server processing |
| Is proof of authentication? | Not by itself | No; server must verify |
| Can appear on 3xx? | Yes, user agent may process it | Cookies are sent on redirect follow-up request if valid |

**Header field names are case-insensitive** per HTTP; `set-cookie` and `Set-Cookie` are the same field at the protocol level. However, **cookie names and values** are application-defined data and must not be arbitrarily case-changed or normalized.

## 4. A response can set multiple cookies: never fold Set-Cookie with commas

To set both session and locale, the server sends **multiple `Set-Cookie` fields**:

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-sid=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; SameSite=Lax
Cache-Control: private, no-store

```

Do not write:

```http
Set-Cookie: __Host-sid=opaque-random-id; Path=/, locale=vi; Path=/
```

in place of two independent headers. **`Set-Cookie` has a syntax that cannot be folded into a normal comma-separated header**: in particular, `Expires` contains commas, which easily breaks cookie parsing. HTTP/2 and HTTP/3 must also preserve the semantics of separate Set-Cookie fields.

If both cookies exist and match the request, the client can send:

```http
Cookie: __Host-sid=opaque-random-id; locale=vi
```

**Do not rely on the order of Cookie pairs** to decide permissions, and do not assume cookies with the same name cannot exist under different scopes. The server should select the exact intended cookie and maintain policies against cookie shadowing.

### 4.1. Set-Cookie is not a "JSON list"

A response can have `Content-Type: application/json` and multiple `Set-Cookie` headers while the JSON body only returns UI state. Browsers can process Set-Cookie even when the body is empty or the response is a redirect. Cookie metadata lives in **HTTP headers**, without requiring the response body to include a `cookies` field.

### 4.2. Content-Length does not include Set-Cookie headers

An HTTP message's `Content-Length` describes the byte length of the content body where applicable, **excluding header bytes**. A server returning `204 No Content` may include Set-Cookie per cookie rules while still having **no response body**. Never add cookie lengths into Content-Length.

## 5. Cookie jar: the browser stores data and selects cookies to send

The user agent maintains a cookie store (*cookie jar*) containing name, value, domain/host-only, path, expiry, secure, httpOnly, sameSite, and other metadata. When the server returns `Set-Cookie`, the cookie jar checks acceptance rules; when a request is sent, the cookie jar checks selection rules.

```mermaid
flowchart TD
    A["Receive Set-Cookie response"] --> B{"Cookie valid per policy?"}
    B -->|No| X["Do not store or block, may report reason"]
    B -->|Yes| C["Store/update cookie in jar"]
    C --> D["Subsequent HTTP request"]
    D --> E{"Host, Path, Secure, SameSite, expiry, policy match?"}
    E -->|No| F["Do not attach this cookie"]
    E -->|Yes| G["Attach name=value to Cookie request header"]
    G --> H["Server validates value and access rights"]
```

**The server cannot command "always send this cookie on every request."** The server only requests setting a cookie with attributes; the user agent and policies may ignore or reject it, users may delete cookies, and not every HTTP client even has a cookie jar.

### 5.1. Cookies are replaced by matching identifying attributes

If a response sets a cookie again with the same identifying cookie components per rules (typically name/domain/path, plus partition key if applicable), the cookie jar can update the existing cookie. However, a cookie with the **same name but a different Path or Domain** can be treated as a separate cookie and coexist. Thus, **deleting a cookie with the wrong Path/Domain can leave the old cookie behind**.

### 5.2. Not all cookies are permanent

A cookie without `Max-Age`/`Expires` is typically a session cookie per user agent; a cookie with an expiry is called a persistent cookie. Browsers may restore sessions after restart, users may clear cookies early, and privacy policies may cap lifetimes. **A long Max-Age does not guarantee the browser will keep it until that exact final day.**

## 6. Cookie name and value: small data, not an arbitrary dumping ground

A cookie-pair has the form `name=value`. Cookie names and values follow browser syntax and parsing rules; many control characters, delimiters such as `;`, or newlines **cannot be stuffed arbitrarily into raw values**.

Relatively interoperable examples:

```http
Set-Cookie: locale=vi; Path=/; SameSite=Lax
Set-Cookie: cartRef=C-17; Path=/; Secure; SameSite=Lax
```

If complex values are needed, use an appropriate encoding and **decode/validate on the server**. In practice, percent-encoding or base64url may be used per contract, but **browsers do not automatically percent-decode cookie values just because they look like URL encoding**.

Avoid storing:

- Passwords, secret keys, or uncontrolled long-lived access tokens.
- Entire large shopping carts/orders or objects requiring transactions.
- Plaintext roles/permissions while trusting the user not to alter them.
- Sensitive data readable by clients, logs, or extensions.

Cookies have **size and count limits depending on the user agent** (typically only a few KiB per cookie) and can be sent on many requests, creating overhead. To hold durable business state, usually store it server-side and let the cookie carry a small opaque identifier.

### 6.1. Cookie values are always client-modifiable data

If the server receives:

```http
Cookie: role=admin
```

it **cannot conclude the caller is an admin**. Clients can craft or edit headers using many tools. Use a verified server-side session or a token verified for signature, expiry, and other conditions; **always check authorization for the specific resource**.

### 6.2. Signed does not mean encrypted

A signed token (such as a JWT) can prove integrity when properly verified by the server, yet its payload **is not automatically encrypted**. Anyone holding the token can read its contents if the format is standard and not separately encrypted. Do not put unnecessary personal data in a cookie merely because it is "signed."

## 7. Domain: which hosts does a cookie belong to?

When server `https://app.example.com` sends:

```http
Set-Cookie: sid=opaque-a; Path=/; Secure; HttpOnly
```

with no `Domain`, the cookie is typically **host-only**: bound to the exact host that issued it, not automatically sent to `api.example.com`.

If the server intentionally sets:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax
```

the cookie can apply to `example.com` and matching subdomains. Browsers only accept a Domain matching the responding host and public suffix protections; `app.example.com` cannot set a cookie for an unrelated domain like `unrelated.net`.

| Response From | Attribute | Request That May Receive Cookie (if other conditions met) |
|---|---|---|
| `app.example.com` | No Domain | `app.example.com` |
| `app.example.com` | `Domain=example.com` | `example.com` and matching subdomains |
| `app.example.com` | `Domain=unrelated.net` | Invalid, rejected |
| `api.example.com` | No Domain | `api.example.com` |
| `app.example.com` | `Domain=com` | Rejected as a public suffix |

### 7.1. Why not make Domain overly broad?

Subdomains may be operated by different teams or have different trust levels. Domain-scoped cookies increase the risk of **cookie injection/shadowing** from a weaker subdomain. For SIDs, prefer **host-only** when the architecture permits, combined with `Secure`, `HttpOnly`, and an appropriate prefix.

### 7.2. Cookies do not isolate by port like origins do

Cookie scope relies primarily on host/domain/path, scheme-related rules, and other attributes; **port is not a cookie discriminator the way origin discriminates by port**. Therefore, do not use two ports on the same host as a strict security boundary for cookies.

## 8. Path: determining which request paths are eligible

`Path` restricts which request paths a cookie may accompany. For example:

```http
Set-Cookie: draft=abc; Path=/checkout; Secure; SameSite=Lax
```

The cookie can match `/checkout` and `/checkout/step-2` per path-match rules, but typically does not match `/profile` or `/checkout-other`.

**Path is not a security/authorization mechanism.** A malicious app on another path of the same host can leverage many shared origin capabilities; the server must still enforce permissions.

### 8.1. Default Path when Path is omitted

If a response at `/account/settings` has no `Path`, the user agent computes the default-path according to cookie rules—commonly `/account` in this example. Never assume every cookie defaults to Path `/` if the server omits the attribute.

If a session cookie should apply across the whole app, explicitly specify `Path=/` or an appropriate `__Host-` prefix.

### 8.2. Two cookies with the same name but different Paths

```http
Set-Cookie: theme=dark; Path=/; Secure
Set-Cookie: theme=light; Path=/settings; Secure
```

On GET `/settings`, the browser may send **both pairs with the same name**. The server **must not rely on pair order** to determine user context or permissions. For session cookies, avoid duplicate names across Paths or Domains that cause ambiguity.

## 9. Expires, Max-Age, and deleting cookies

There are two ways to specify lifetime:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=3600
Set-Cookie: theme=dark; Path=/; Expires=Sun, 29 Nov 2026 12:00:00 GMT
```

- **`Max-Age=N`**: requests a lifetime of roughly N seconds; if a valid Expires is also present, Max-Age takes precedence in compliant user agents.
- **`Expires`**: absolute expiration timestamp in a compatible date syntax.
- **Neither present**: session cookie per user agent policy.
- **`Max-Age=0` or negative number**: requests deleting/expiring the corresponding cookie.

### 9.1. Setting and deleting must share the same cookie identity

Suppose a cookie was set:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

To request deletion:

```http
Set-Cookie: __Host-sid=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax
```

You must use the **exact same name and scope** (especially Path/Domain) to delete the right cookie. With `__Host-`, keep `Secure`, `Path=/`, and omit Domain; otherwise, prefix-aware user agents may reject the deletion Set-Cookie.

**Deleting a cookie from the browser is not a complete secure logout**: if the server still accepts an exposed old SID, an attacker can still use it. Server-side session/token invalidation or an equivalent revocation mechanism is required.

### 9.2. Is Expires a guarantee of survival until that exact moment?

No. Browsers may cap lifetimes, clear data per privacy policies/user settings, run out of storage quota, or perform session restore. Many user agents also adjust for clock skew. **Never design security timeouts based solely on cookie expiration**: the session store/token also needs server-side expiry.

## 10. Secure and HttpOnly: two distinct protective attributes

A session cookie is typically set as:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 10.1. Secure

`Secure` restricts the cookie to being sent only over secure connections per user agent rules, usually **HTTPS**. This helps prevent sending SIDs over unencrypted HTTP. However:

- Secure **does not encrypt the cookie value when stored on disk**.
- Secure **does not replace HTTPS/TLS** protecting the entire request/response.
- Browsers may have environment exceptions such as localhost depending on implementation; do not rely on such exceptions for production.
- Policies restricting creation/overwriting of secure cookies from insecure contexts are critical, so configure the app on HTTPS properly from the start.

### 10.2. HttpOnly

`HttpOnly` restricts JavaScript from reading/modifying the cookie via `document.cookie`. **An HttpOnly cookie can still be sent by the browser in eligible HTTP requests**, including requests initiated by JavaScript fetch when cookie/credentials conditions are met.

However, `HttpOnly` **does not prevent XSS from making authenticated requests**. Malicious script running on the origin can issue actions to the server, so XSS prevention and separate authorization/CSRF checks remain necessary.

### 10.3. Why use both for sessions?

| Risk | How Does Secure Help? | How Does HttpOnly Help? |
|---|---|---|
| SID sent over plain HTTP | Restricts sending over insecure channels | Not directly |
| JavaScript reads SID via document.cookie | Not directly | Restricts it |
| Server has authorization flaw | Does not replace it | Does not replace it |
| XSS executes privileged actions | Does not solve it | Does not prevent all of them |
| CSRF on write endpoints | Not directly | Does not solve it |
| SID leaked from logs/database | Not directly | Not directly |

Conclusion: cookie attributes are **partial risk-reduction measures**, not a substitute for session/security design.

## 11. SameSite: when is a cookie sent in cross-site contexts?

`SameSite` enforces restrictions based on **site context**. Site is not identical to origin:

- **Origin** is typically scheme + host + port.
- **Site** in modern browsers typically considers scheme and registrable domain, with special cases.
- `https://app.example.com` and `https://api.example.com` have **different origins**, yet can be **same-site**.
- `https://app.example.com` and `http://app.example.com` are not same-site by default under the schemeful site model.

| Value | Practical Meaning | What Requires Caution |
|---|---|---|
| **`Strict`** | Sent only in same-site contexts per UA policy | Links from external sites into the app may omit the cookie |
| **`Lax`** | Allows same-site and some cross-site top-level navigations using safe methods | Does not make GETs with side effects safe |
| **`None; Secure`** | Allows considering sending the cookie in cross-site contexts | Browsers may still block third-party cookies via privacy policies |
| Omitted SameSite | Browser applies its default policy, many default to Lax-like behavior | Do not rely on default behavior for sensitive apps |

### 11.1. GET with side effects remains dangerous under SameSite=Lax

A user clicks a link on another website pointing to `https://app.example.com/account/delete` via GET. In some cases, the browser can send a Lax cookie because it is a **top-level navigation using a safe method**. If GET deletes the account, the flaw lies in placing a **write action behind GET**, not in the browser sending the cookie wrongly.

**GET/HEAD must remain semantically safe in business intent.** Create/update/delete operations need appropriate unsafe methods, permission checks, CSRF defenses, and other safeguards.

### 11.2. Third-party cookies and privacy policies

`SameSite=None; Secure` only makes a cookie eligible for consideration in cross-site contexts. Browsers, private modes, user settings, tracking prevention, and partitioning mechanisms can still block or restrict the cookie.

Never guarantee that a third-party cookie will always be stored/sent across all browsers. When designing cross-site logins or iframes, test browser policies and choose an appropriate authentication architecture.

## 12. Prefixes __Secure- and __Host-: extra constraints when setting cookies

Browsers supporting cookie prefixes can enforce constraints based on the **prefix of the cookie name**.

```http
Set-Cookie: __Secure-auth=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
```

- **`__Secure-`**: requires the cookie to have `Secure` and be set from a secure context per rules.
- **`__Host-`**: in addition to `Secure` and a secure origin, requires **`Path=/` and no `Domain`**, binding the cookie to the host that set it.

Invalid example for the `__Host-` prefix:

```http
Set-Cookie: __Host-sid=abc; Domain=example.com; Path=/; Secure
```

Prefix-aware user agents will reject this cookie because `__Host-` forbids `Domain`.

Prefixes do not replace:

- Securely random SID generation.
- Session revocation/rotation on login/logout.
- CSRF tokens or appropriate defenses.
- Server-side authorization.
- Checking that values in cookies are not forged by the client.

**Cookie prefixes also do not turn cookie values into encrypted data or cryptographic signatures.**

### 12.1. Partitioned cookies: an attribute with conditional support

Some browsers support partitioned cookies (often called CHIPS):

```http
Set-Cookie: widgetSession=opaque-id; Secure; SameSite=None; Path=/; Partitioned
```

The idea is that the browser partitions the cookie by top-level site context along with other scope conditions, limiting cross-site tracking across websites embedding the same third party. **Do not assume the Partitioned attribute is supported identically by every browser/HTTP client**; it does not bypass CORS, permissions, expiry, or the `Secure` requirement.

For this lesson on the two headers, remember that **`Partitioned` is a Set-Cookie attribute**, never sent back as `Cookie: Partitioned`.

## 13. A sample login session: from POST response to GET request

### 13.1. POST credentials

```http
POST /login HTTP/1.1
Host: app.example.com
Content-Type: application/json
Accept: application/json
Content-Length: 54

{"email":"student@example.com","password":"demo-only"}
```

`Content-Length` is the request **body** length in bytes, excluding request headers. The example body is ASCII so it equals the ASCII character count; for Unicode, measure UTF-8 bytes rather than code points.

### 13.2. Response with Set-Cookie and redirect

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

This is the **POST/Redirect/GET** pattern, useful for browsers:

- `303 See Other` directs the user agent to perform GET on the result resource.
- `Location` specifies the `/account` URI.
- `Set-Cookie` asks the browser to store the session ID.
- `no-store` is appropriate for responses containing sensitive authentication info.
- There is no need to put the SID in the query string or response body for the browser to send the cookie back.

### 13.3. Subsequent GET with Cookie

```http
GET /account HTTP/1.1
Host: app.example.com
Accept: application/json
Cookie: __Host-sid=opaque-session-id

```

The server validates the SID, looks up the user ID, checks permissions, and returns the representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Content-Length: 36

{"displayName":"Linh","locale":"vi"}
```

**The cookie may be present yet the server still returns `401`** if the SID is wrong, expired, or revoked; the server may return `403` when the identity is authenticated but lacks permission. Receiving Set-Cookie in an earlier response **does not guarantee** every subsequent GET will succeed.

### 13.4. Choose the right status instead of equating cookies with login success

| Response | Can the Cookie Be Processed? | Business Conclusion |
|---|---|---|
| `200 OK` + `Set-Cookie` | Yes, if accepted by user agent | Request succeeded per contract; does not itself define cookie type |
| `303 See Other` + `Set-Cookie` | Yes, even when following redirect | Moves to a new URI with another request |
| `204 No Content` + `Set-Cookie` | Yes; response has no body | Does not itself mean session is authenticated |
| `401 Unauthorized` + `Set-Cookie` | Mechanically possible, policy-dependent | Authentication failed for the current request |
| `500` + `Set-Cookie` | Not an implicit login success | Client must evaluate error and policy |


## 14. JavaScript and browsers: Set-Cookie is not like an ordinary response header

In a browser, an application can read or set certain non-HttpOnly cookies via `document.cookie`:

```javascript
// Preference only; DO NOT set secret session IDs via JS.
document.cookie = "theme=dark; Path=/; Max-Age=2592000; SameSite=Lax";

// String contains only non-HttpOnly cookies the document is permitted to read.
console.log(document.cookie);
```

There are several important limitations:

1. `document.cookie` does not let JavaScript read **HttpOnly** cookies.
2. When assigning `document.cookie`, the script sets/updates **a single cookie-pair** and its attributes; it does not replace the entire cookie jar with a multi-pair string.
3. Ordinary JavaScript cannot create a cookie with the `HttpOnly` attribute via document.cookie.
4. The browser controls the `Cookie` request header; `fetch` from a web page **cannot arbitrarily set the `Cookie` header** like an ordinary HTTP header.
5. Browsers protect `Set-Cookie` as a **forbidden response-header name** from frontend JavaScript. Thus `response.headers.get("Set-Cookie")` normally returns `null` even though the browser may have processed cookies from the response.
6. Do not use `Access-Control-Expose-Headers: Set-Cookie` to try to let frontend scripts read an SID; that header remains filtered from standard web APIs.

Example:

```javascript
const response = await fetch("/account", {
  credentials: "same-origin"
});
console.log(response.status);
console.log(response.headers.get("Set-Cookie")); // null in browser Fetch
```

To debug Set-Cookie, use the **Network** and **Cookies/Storage/Application** panels in browser devtools, paying attention to blocked-cookie warnings. **Never copy real SIDs into console/logs/chat.**

### 14.1. Does JavaScript not seeing Set-Cookie mean the cookie was not stored?

No. The browser can accept `Set-Cookie` and store it without exposing the header value to frontend JavaScript. Check cookie storage, blocked-reason warnings, and whether the next request sends `Cookie`.

Conversely, **seeing Set-Cookie in the Network panel does not guarantee the cookie was stored**: an invalid Domain, Secure on an insecure context, SameSite=None without Secure, privacy policies, or a malformed cookie prefix can cause the user agent to ignore it.

## 15. Cross-origin fetch: credentials, CORS, and SameSite must all align

Suppose a frontend at `https://app.example.com` wants to call an API at `https://api.example.com`. The two URLs have **different origins** because their hostnames differ, even though they can be **same-site**.

When using cross-origin JavaScript fetch:

```javascript
const response = await fetch("https://api.example.com/account", {
  method: "GET",
  credentials: "include",
  headers: { Accept: "application/json" }
});

if (!response.ok) {
  throw new Error("Request failed: " + response.status);
}
const account = await response.json();
```

`credentials: "include"` tells the browser to allow using credentials in fetch per policy. However, **it does not disable cookie scope, SameSite, Secure, expiry, or third-party cookie restrictions**.

If the server wants the cross-origin frontend to read a **credentialed response**, CORS must allow a specific origin and credentials:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42"}
```

**Never use `Access-Control-Allow-Origin: *` to allow reading a credentialed response under standard CORS.** CORS also requires preflight handling for methods/headers outside simple requests, though a successful preflight **does not grant business permission** for the actual POST/PATCH.

### 15.1. Same-origin vs cross-origin credentials mode

| Browser Call | General Behavior |
|---|---|
| `fetch("/account")` | Defaults to `credentials: "same-origin"`; sends eligible cookies to same-origin |
| `fetch("https://api.example.com/account")` | Cross-origin; by default does not send credentials under standard fetch |
| `fetch(..., {credentials:"include"})` | Requests using credentials cross-origin as well, still subject to cookie/CORS/privacy rules |
| `fetch(..., {credentials:"omit"})` | Does not send credentials and does not apply response credentials per mode |

**A fetch reporting a CORS error does not prove the POST request was not processed at the origin.** The actual request may have executed and committed while JS was blocked from reading the response. For payment/order commands, reconcile before retrying.

### 15.2. Preflight is not an HTTP cache of an OPTIONS response

Browsers may send an `OPTIONS` preflight before PATCH/POST with custom headers. `Access-Control-Max-Age` relates to the **separate CORS preflight cache**, not turning every `OPTIONS` response into a cacheable HTTP response. Never treat a `204` preflight as proof that a session was created or business logic completed.

## 16. How do cookies authenticate users? Distinguishing cookie, SID, and session store

A common session design has:

```text
Browser cookie jar:
  __Host-sid = "a-random-opaque-id"

Server session store:
  "a-random-opaque-id" → {
    userId: "u42",
    authenticatedAt: ...,
    expiresAt: ...,
    revoked: false
  }

Business database:
  user u42, cart C-17, order O-99, workflow W-101
```

**The cookie holds the session identifier**, while session state can reside in Redis, a database, or a token verification mechanism. A request with `Cookie: __Host-sid=...` does not automatically grant permissions; the server must:

1. Look up/re-verify the SID or token; never trust a client-asserted string.
2. Check expiry, revocation, and security policies.
3. Obtain the trusted identity from the verified session/token.
4. Check permissions on the specific resource and corresponding tenant.
5. Process business state using appropriate resource IDs, preconditions, and transactions.

### 16.1. A session cookie is not a user ID

Never store `Cookie: userId=u42` and treat whoever sends it as u42. A client can edit it to `u43`. With a proper opaque SID, the value is unguessable and only meaningful after the server looks up a valid session.

### 16.2. Cookies are not identical to JWTs or Bearer tokens

| Concept | Where Does the Data Live? | How Is It Verified? |
|---|---|---|
| **Cookie** | Browser/client; sent via Cookie header | Transport mechanism only, not yet authenticated |
| **Opaque SID** | Cookie or other suitable medium | Server looks up session store |
| **JWT/signed token** | May be in cookie or Authorization header | Verify signature and applicable claims |
| **Bearer token** | Typically via `Authorization: Bearer ...` | Whoever holds a valid token can use it per policy |
| **Business resource ID** | URI/body/database | Selects resource; still needs authorization |

Do not confuse "a cookie containing a JWT" with "an encrypted cookie"; JWT signatures do not hide the payload. When using long-lived tokens, consider revocation, rotation, and exposure risk.

### 16.3. Load balancers and shared session stores

If sessions are only stored in app instance A's memory, a subsequent request routed to instance B may get `401`. Solutions include a shared store, session affinity with its own trade-offs, or independently verifiable tokens with a clear revocation policy. **HTTP does not require subsequent requests to return to the same instance.**

## 17. CSRF, XSS, session fixation, and cookie shadowing

Cookies help link requests, yet can become attack targets. Four failure classes must be distinguished:

### 17.1. CSRF: the browser sends cookies when the user did not intend the transaction

Cookies are *ambient credentials*: the browser can automatically send them in eligible requests. A malicious website can try to trigger requests without needing to read the response. Defend against CSRF by:

- Keeping **GET/HEAD/OPTIONS/TRACE** safe: never delete accounts or execute payments via GET.
- Using CSRF tokens or appropriate defenses for cookie-authenticated unsafe requests.
- Checking Origin/Referer where appropriate, sensible SameSite settings, and resource authorization.
- Not treating CORS as complete CSRF protection: browsers can issue navigation/form requests where CORS does not act as a general blocker.

### 17.2. XSS and HttpOnly

`HttpOnly` reduces the risk of JS reading the SID via document.cookie, yet an XSS script on a legitimate origin can make same-origin requests and cause business impact. You must enforce output encoding, DOM/templating controls, proper CSP, and XSS testing.

### 17.3. Session fixation

If a user logs in with an SID already known to an attacker and the server keeps the same SID after login, the attacker can attempt to hijack the session. Mitigation is to **rotate/regenerate the session ID when transitioning from anonymous to authenticated or elevating privileges**, use an appropriate cookie scope, and never trust user-supplied SIDs.

### 17.4. Cookie injection/shadowing

If multiple cookies with the same name but different Domain/Path are sent to the server, picking "the first pair as the session" can select the wrong value. Avoid duplicating session names across scopes, use cookie prefixes/host-only where possible, validate the SID, and never depend on cookie order in a request.

**Cookie prefixes do not replace session or permission verification, nor do they make untrusted subdomains trustworthy.**

## 18. Caching and cookies: personal responses can be served to the wrong user

An application might receive:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-session-id

```

If a shared CDN caches a personal response under a key containing only the URL and serves it to another user, data leaks. Therefore, personal responses usually need explicit directives:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","plan":"standard"}
```

- **`private`** restricts the response to private caches, forbidding shared caches from storing it per rules.
- **`no-store`** instructs caches not to store the associated request/response per HTTP.
- **`Vary`** helps differentiate representations by request headers, though `Vary: Cookie` alone neither replaces authorization nor protects against every CDN misconfiguration.
- **`ETag` and `304 Not Modified`** can support validation, but only correctly for a representation the client/cache is permitted to use.

### 18.1. Set-Cookie does not automatically forbid all caching

A response with `Set-Cookie` **is not automatically prohibited from all HTTP caching by RFC rules solely because that header is present**. The server must set appropriate `Cache-Control` for login, logout, and personal accounts, along with configuring reverse proxies/CDNs. Do not hope "having Set-Cookie present" will magically fix all cache misconfigurations.

### 18.2. Request Cookie does not automatically forbid all caching

A request containing `Cookie` also does not automatically make every HTTP cache bypass storage. You must consider method, status, `Cache-Control`, `Vary`, `Authorization`, and cache policies. For public data with preference cookies, design variants/URIs clearly; for personal data, prefer non-shared policies.

### 18.3. Cookies and response body are two separate scopes

`Set-Cookie` can set cookies in a redirect response with no body. Conversely, a JSON response might set no cookies at all. **Never use the presence of `Set-Cookie` to infer the body has content or the status must be `200`.**

## 19. Redirects and Cookies: Set-Cookie on 3xx, Cookie on the next request

A POST login response:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

The browser can accept the cookie from the **303 response**, then send:

```http
GET /dashboard HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

This does not mean a redirect "carries the cookie string along" to every URL. On the new request, the user agent **re-applies cookie selection rules** based on target URI, scheme, scope, SameSite, and privacy policies.

| Redirect | Method Note | Cookie Note |
|---|---|---|
| `301 Moved Permanently` | Has historical rules with POST | Cookies are re-selected for the new URI |
| `302 Found` | Some clients historically convert POST to GET | Does not automatically send cookies to out-of-scope hosts |
| `303 See Other` | Commonly uses GET to view POST result | Set-Cookie in 303 can still be processed |
| `307 Temporary Redirect` | Does not change method when following | Verify new URI before resending body/credentials |
| `308 Permanent Redirect` | Does not change method when following | Similar to 307, but permanent |

**Never put an SID into `Location: /dashboard?sid=...`.** URLs can be saved in logs, history, and shared links; that is not a safe way to transmit session credentials.

## 20. Cookies, Accept-Language, and content negotiation

A cookie can store preference `locale=vi`, while the request can also carry `Accept-Language`:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept: text/html
Accept-Language: vi, en;q=0.8
Cookie: locale=vi

```

The server can prioritize the locale cookie, saved profile, or Accept-Language per application contract; standards do not force cookies to always outrank headers.

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Guide</body></html>
```

**`Vary`** helps caches know which request headers affect representation. For multilingual public pages, using URLs like `/vi/help` is often easier to cache than varying on the entire Cookie header. For personal pages, private/shared policies and authorization are required.

Do not confuse:

- Request **`Content-Type`**: media type of the request body, if any.
- Request **`Accept`**: response media type the client wants to receive.
- Response **`Content-Type`**: media type of the response body.
- Request **`Cookie`**: client-sent state; does not determine whether the body is JSON or HTML.
- Response **`Set-Cookie`**: asks client to store state; does not itself decide negotiation.

## 21. HTTP/1.1, HTTP/2, and HTTP/3: same cookie semantics, different framing

The `Set-Cookie` and `Cookie` mechanism does not change just because HTTP runs over a different transport version:

| Version | Message Form | What Stays the Same |
|---|---|---|
| HTTP/1.1 | Request line, headers, body; connections can be reused | Set-Cookie in response, Cookie in request |
| HTTP/2 | Pseudo-headers and HEADERS/DATA frames over multiple TCP streams | Cookie semantics and cookie jar policies |
| HTTP/3 | HTTP streams over QUIC | Cookie semantics and application authentication |

Example request in pseudo-header representation:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /account
cookie = __Host-sid=opaque-id
```

HTTP/2 has rules allowing Cookie to be split into multiple header fields on the wire to optimize compression, with joining rules when translating to HTTP/1.1. **Do not interpret this as permission to arbitrarily fold Set-Cookie response headers with commas.**

### 21.1. Proxies and gateways must handle headers properly

Possible issues:

- Reverse proxy strips `Set-Cookie`, so the browser never creates a session.
- Proxy/CDN caches a personal response and serves it to the wrong user.
- Gateway redirects to a host outside the cookie scope.
- Proxy mishandles folding multiple `Set-Cookie` headers or alters Domain/Path incorrectly.
- Request headers grow too large from too many cookies, causing the server/proxy to reject them (e.g., `431 Request Header Fields Too Large` where applicable).

### 21.2. Persistent connections are not login sessions

HTTP/2 or HTTP/3 can multiplex many streams over one connection. **Never authenticate users by socket ID, connection ID, or request order.** A client can switch connections while its cookie persists; conversely, an HTTP client without a cookie jar can send many requests on one connection with no user session.

### 21.3. Connection errors differ from HTTP status

If DNS/TLS/TCP/QUIC fails before receiving a response, the client has no valid HTTP status. If a gateway returns `502`/`504`, that is a response from the gateway; the origin may still have executed the POST. Presence of a cookie does not prove whether the business operation committed or rolled back.

## 22. Practicing with cURL: reading Set-Cookie and sending Cookie from a cookie jar

The host `app.example.com` only illustrates syntax; endpoints are not guaranteed to exist. **Test only against authorized systems.** Cookie jars may contain SIDs; protect the file and never commit it to Git.

### 22.1. Viewing Set-Cookie in the response

```bash
curl -i 'https://app.example.com/login'
```

`-i` prints response headers along with any body. GET `/login` may return an anonymous cookie/CSRF cookie, though not every server sets cookies on GET. Inspect `Set-Cookie`, `Cache-Control`, `Location`, and status.

### 22.2. POST login and saving the cookie jar

```bash
# Use only synthetic credentials in a test environment.
curl -i \
  --cookie-jar cookies-demo.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"email":"student@example.com","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` normally causes cURL to send a POST; `--cookie-jar` writes accepted cookies to the file after the request. Real passwords on the command line can leak in **shell history or process lists**, so real environments need secure secret input methods.

### 22.3. Using the cookie jar for subsequent requests

```bash
curl -i \
  --cookie cookies-demo.txt \
  'https://app.example.com/account'
```

`--cookie` when given a file path makes cURL read the cookie jar and select cookies by URL. To update the jar after the request, specify both `--cookie` and `--cookie-jar` with appropriate file paths.

**Do not put `-H 'Cookie: ...'` containing a real SID into shell history just to test**, as it risks leaking credentials and bypasses cookie selection rules.

### 22.4. Inspecting headers/redirects without exposing secrets

```bash
curl -i --max-time 10 \
  --cookie cookies-demo.txt \
  'https://app.example.com/dashboard'
```

`-v` can be used for debugging, but verbose logs may contain Cookie, Set-Cookie, and Authorization. **Do not share raw logs when real sessions are present**; mask credential values before sending them to others.

### 22.5. HEAD differs from GET and cURL differs from a browser

```bash
curl -I \
  --cookie cookies-demo.txt \
  'https://app.example.com/account'
```

`curl -I` sends HEAD and receives no response body, though it still sends request headers, potentially including Cookie. `curl -i` only prints response headers and **does not turn GET into HEAD**.

cURL **does not enforce CORS like a browser** and does not necessarily simulate all SameSite, partitioned cookie, and third-party blocking policies. A working cURL cookie jar does not mean a frontend cross-origin fetch will definitely succeed.

On Windows PowerShell 5.1, use `curl.exe` to avoid the `curl` alias; `\` line continuations in the examples are Unix shell syntax.

## 23. Java HttpClient (Java 11+): CookieManager manages cookies across requests

Java `java.net.http.HttpClient` can use `CookieManager` to receive `Set-Cookie` and attach `Cookie` to eligible requests. Example using hypothetical domains and credentials:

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

public class CookieHeadersExample {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager manager =
                new CookieManager(null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

        HttpClient client = HttpClient.newBuilder()
                .cookieHandler(manager)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest login = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/login"))
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"email\":\"student@example.com\","
                                + "\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        int loginStatus = loginResponse.statusCode();
        System.out.println("Login status: " + loginStatus);
        // Never print Set-Cookie, SID, or passwords to logs.

        if (loginStatus != 200 && loginStatus != 204
                && loginStatus != 303) {
            System.out.println("Login failed per contract.");
            return;
        }

        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> accountResponse = client.send(
                account, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Account status: "
                + accountResponse.statusCode());

        if (accountResponse.statusCode() == 200) {
            System.out.println("Received account representation.");
        } else if (accountResponse.statusCode() == 401) {
            System.out.println("Cookie/session is invalid or expired.");
        } else if (accountResponse.statusCode() == 403) {
            System.out.println("Lacks permission for resource.");
        }
    }
}
```

**Reading the example:**

1. `.cookieHandler(manager)` connects the client's cookie jar to each request/response.
2. The login response may contain `Set-Cookie`; the cookie manager evaluates policies to store it.
3. GET `/account` uses the same manager and can send cookies via the request `Cookie` header.
4. `Redirect.NEVER` separates the POST login response from the subsequent GET while studying HTTP messages.
5. `401` does not automatically mean the cookie was missing from the browser; the server may have rejected the session value.
6. **Java CookieManager is not a browser**: it does not promise full replication of SameSite, CORS, third-party blocking, or every modern cookie extension.
7. The code only illustrates the HTTP client, omitting full CSRF handling, token rotation, production credentials, and error-response parsing.

### 23.1. Why not manually copy response Set-Cookie into request Cookie?

Code that concatenates:

```text
Cookie: __Host-sid=abc; Path=/; Secure; HttpOnly
```

is wrong because Path/Secure/HttpOnly are **Set-Cookie attributes**, not cookie-pairs to send. Java CookieManager and proper cookie jar libraries help avoid many mistakes in selecting cookies by host/path/expiry.

## 24. Java Servlet: creating preference cookies and managing session cookies

In a Jakarta Servlet application, the server can create a preference cookie:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public class CookieWriter {
    public static void saveLanguage(HttpServletResponse response) {
        Cookie cookie = new Cookie("locale", "vi");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setMaxAge(2592000);
        // With Jakarta Servlet 6.0+, SameSite can be configured:
        cookie.setAttribute("SameSite", "Lax");
        response.addCookie(cookie);
    }
}
```

**`response.addCookie(cookie)`** emits a `Set-Cookie` response header via the container. On older frameworks/containers, SameSite configuration capabilities may differ; do not assume the example compiles verbatim on every Servlet version.

For **session cookies**, generally use the container/framework's session management rather than inventing your own SIDs and manually creating cookies:

```java
// Illustrative snippet after SUCCESSFUL authentication.
// request: HttpServletRequest; authenticatedUserId: verified identity.
HttpSession previous = request.getSession(false);
if (previous != null) {
    previous.invalidate(); // Only after deciding state transition policy.
}

HttpSession current = request.getSession(true);
current.setAttribute("userId", authenticatedUserId);
current.setMaxInactiveInterval(1800);

// Configure session cookie Secure/HttpOnly/SameSite/Path
// according to the servlet container/framework version in use.
```

Do not simultaneously create a manual `JSESSIONID` that conflicts with the container's mechanism. Transitioning from an anonymous session to an authenticated one may require **rotating the session ID** using a supported API (such as `request.changeSessionId()` in compatible servlet versions) and safely migrating state.

### 24.1. Reading request Cookies at the right layer

`request.getCookies()` (Servlet API) may return an array of cookies or `null`. Application code must handle missing cookies, duplicate names/scopes, and invalid sessions. **Never simply pick a cookie named `role` and trust the value `admin`.** Security must rest on verified identity and authorization.

## 25. Common errors when Set-Cookie is not sent back as Cookie

| Symptom | Possible Cause | Check / Fix |
|---|---|---|
| Response has Set-Cookie but next request lacks Cookie | Domain/Path, Secure, SameSite, expiry, or browser policy | DevTools cookie blocked reason and target URL |
| Cookie of `app.example.com` not sent to `api.example.com` | Host-only cookie | Review host architecture; do not broaden Domain unnecessarily |
| Secure cookie not sent over HTTP | Secure policy | Use HTTPS, never disable Secure in production |
| `SameSite=None` rejected by browser | Missing Secure or third-party policy | Add Secure and test cookie policy |
| `__Host-sid` not stored | Has Domain, missing Path=/ or Secure | Fix prefix constraints |
| Server sends two Set-Cookies in one comma header | Wrong header folding | Send each cookie in its own Set-Cookie field |
| Cookie header contains `Path=/`, `HttpOnly` | Copied raw Set-Cookie into request | Send only eligible name/value pairs |
| JS cannot read `Set-Cookie` via fetch | Forbidden response header | Use DevTools; do not try to expose SID |
| JS cannot see session cookie in document.cookie | HttpOnly is working | Keep HttpOnly; verify request Cookie in Network |
| Cookie present but API returns `401` | Session expired/revoked or wrong SID | Check server session store/token validation |
| API returns `403` despite cookie | Caller lacks permission | Check resource authorization |
| Cookie does not delete completely | Name/Path/Domain/partition scope mismatch | Delete with matching scope and prefix constraints |
| Login succeeds, then switching host loses cookie | Redirect to out-of-scope host | Check URI, Domain, host-only, Secure |
| Two cookies with same name confuse session | Overlapping scopes and wrong parser pick | Use unique names/scopes; verify SID |
| Cookie dropped as too large | Exceeds UA/proxy limits | Shrink payload, store state server-side |
| Proxy returns `431` | Request Cookie header too large | Reduce cookie count/size |
| CDN serves another person's account data | Wrong shared cache policy/key | `private`/`no-store`, authorization/CDN config |
| POST times out, retry creates two transactions | Cookie is not an idempotency key | Reconcile operation, use dedupe per contract |
| CORS preflight succeeds, actual POST gets `401` | Preflight is not authentication | Check actual request, credentials, and permissions |
| Browser cross-origin omits cookie, cURL sends it | CORS/SameSite/privacy differ from cURL | Test in a real browser environment |
| Session flickers after load balancing | Local per-instance store | Use shared store or distributed session solution |

### Direction-based debugging checklist

1. **Identify the cookie-setting response**: URL, status, which Set-Cookie fields were actually sent.
2. **Check syntax**: name/value, one header per cookie, valid Domain/Path/Expires/Max-Age.
3. **Read user agent warnings**: was the cookie accepted into the jar, and if blocked, why?
4. **Inspect the next request**: URL host/path/scheme, is the Cookie header present?
5. **If cross-origin**: fetch credentials, CORS, same-site vs same-origin, and third-party policy.
6. **If redirected**: was Cookie re-selected for the new URI? Did the host change?
7. **If Cookie is present yet `401`**: session store/token signature, expiry, revocation, auth middleware.
8. **If `403`**: resource/tenant permissions, not merely "logged in."
9. **If stale or leaked data**: cache policy, cache key, Vary/Authorization, and CDN.
10. **If write operation duplicated**: operation ID/idempotency key, never use SID for dedupe.
11. **If transport error**: distinguish no HTTP status from gateway `502`/`504`.
12. **Never log real SIDs**: log only request IDs, session hashes, or policy-safe opaque correlations.

## 26. Self-check exercises

**Q1.** Is `Set-Cookie` in the request or response?

*Answer:* Response. The server uses it to ask the user agent to store, update, or delete a cookie.

**Q2.** Is `Cookie` in the request or response?

*Answer:* Request. The user agent sends back name/value pairs matching the URL and policies.

**Q3.** Server returns `Set-Cookie: sid=abc; Path=/; Secure; HttpOnly`. Does the next request send `Path=/; Secure; HttpOnly`?

*Answer:* No. The request Cookie header normally contains `sid=abc`, while attributes are used by the user agent to decide storage/sending.

**Q4.** Should two cookies share one header `Set-Cookie: a=1, b=2` for brevity?

*Answer:* No. Send two separate Set-Cookie fields; do not fold them like a comma-separated list header.

**Q5.** If a browser receives Set-Cookie, does that mean the cookie is guaranteed to be stored?

*Answer:* No. The cookie may be rejected due to Domain/Path/expiry/Secure/SameSite/prefix/privacy policies.

**Q6.** Is a cookie without Domain set by `app.example.com` automatically sent to `api.example.com`?

*Answer:* No, under standard host-only scope.

**Q7.** Does `Path=/admin` guarantee only admins can use the cookie?

*Answer:* No. Path is a cookie-sending condition, not an authentication/authorization mechanism.

**Q8.** If both `Max-Age` and `Expires` are valid, which usually takes precedence?

*Answer:* Max-Age, according to compliant user agent rules.

**Q9.** Is a cookie without Max-Age/Expires guaranteed to be deleted when closing one tab?

*Answer:* No. Session cookies follow browser policy and may undergo session restore.

**Q10.** Does `Secure` encrypt a cookie when stored on disk?

*Answer:* No. It restricts sending over insecure connections; storage protection is a separate mechanism.

**Q11.** Can an HttpOnly cookie be sent by the browser in a request from fetch?

*Answer:* Yes, when the request satisfies cookie/credentials policies. HttpOnly mainly forbids JavaScript from reading the cookie via document.cookie.

**Q12.** Does SameSite=Lax guarantee the cookie is absent from every cross-site GET?

*Answer:* No. Some cross-site top-level navigations using safe methods may still send a Lax cookie.

**Q13.** Is `__Host-sid` set with `Domain=example.com` valid?

*Answer:* No, in prefix-aware browsers. `__Host-` requires Secure, Path=/, and no Domain, plus a secure origin.

**Q14.** `response.headers.get("Set-Cookie")` in browser Fetch returns null. Could the cookie still have been stored?

*Answer:* Yes. Set-Cookie is filtered out of frontend response headers; check the jar/devtools rather than inferring from the JavaScript API.

**Q15.** A client sends Cookie `role=admin`. Can admin access be granted right away?

*Answer:* No. Cookies are client-modifiable data; the server must verify identity/role from a trusted source.

**Q16.** Should session ID and order ID be identical?

*Answer:* No. SID identifies the session; order ID identifies a business resource with a different lifecycle.

**Q17.** After sending `Set-Cookie: sid=; Max-Age=0`, is the server session guaranteed to be revoked?

*Answer:* No. The credential must be invalidated/revoked on the server and the cookie deleted with the matching name/scope.

**Q18.** Does CORS returning `Access-Control-Allow-Origin: *` allow browser scripts to read credentialed responses normally?

*Answer:* No. Credentialed CORS requires a specific origin and matching conditions, and cookie policies must also permit it.

**Q19.** A 303 response has Set-Cookie; can the browser process it before the redirect GET?

*Answer:* Yes, if the cookie is valid per user agent policy. The GET after redirect selects Cookies based on the new URI.

**Q20.** A POST with the same Cookie times out and is retried; is it automatically protected from creating two orders?

*Answer:* No. Cookies carry caller context, not identifying retries of the same operation. Idempotency keys/reconciliation per API contract are required.

**Q21.** GET /account has a Cookie, yet a shared CDN caches user A's body and sends it to B. Does HttpOnly fix that?

*Answer:* No. That is a shared cache/authorization flaw; `private`/`no-store` and proper cache keys/policies are needed.

**Q22.** HTTP/2 uses pseudo-headers and frames. Does that turn Set-Cookie into a request header?

*Answer:* No. Set-Cookie remains a response header and Cookie remains a request header, despite different framing.

**Q23.** If a cookie has `Partitioned`, will the client send `Cookie: Partitioned` in the request?

*Answer:* No. Partitioned is a Set-Cookie attribute used by the user agent to decide storage/selection, not a pair sent back.

**Q24.** Does Java CookieManager guarantee full simulation of Chrome/Firefox/Safari third-party cookie policies?

*Answer:* No. A Java HTTP client is not a browser; browser behavior must be tested separately.

## 27. Key takeaways

**`Set-Cookie` travels from server to client in responses; `Cookie` travels from client to server in requests.** Response Set-Cookie contains one cookie-pair along with attributes for scope, lifetime, and security; request Cookie carries only eligible name/value pairs. Never fold multiple Set-Cookie headers into one comma-separated header, never copy Path/Secure/HttpOnly/SameSite into Cookie requests, and never put SIDs in URLs.

**A cookie does not equal a login session.** Cookies can store preferences, an opaque SID, or a token. The server must verify credentials and check permissions, never trusting self-asserted `userId`/`role` values from the client. `Secure`, `HttpOnly`, `SameSite`, and prefixes reduce risk but do not replace HTTPS, CSRF/XSS defenses, authorization, session rotation/revocation, or data isolation.

**Browsers have the right not to store or send a cookie** due to Domain, Path, expiry, Secure, SameSite, credentials mode, CORS, or privacy policies. Browser JavaScript cannot read Set-Cookie from Fetch responses and cannot read HttpOnly cookies, yet the browser can still manage them automatically. HTTP clients like cURL/Java have cookie jars and policies different from browsers, so test in the actual target environment.

To diagnose state issues, trace the full journey **URL + method + status + Set-Cookie response + Cookie request + body**, then inspect redirects, caching, content negotiation, and connection errors. HTTP/1.1, HTTP/2, and HTTP/3 do not change cookie direction; sessions are linked via request data and application state, **not implicit memory in a TCP connection**.

### Standards and reference materials

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): Set-Cookie, Cookie, domain/path, expiration, and user agent behavior.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request-response, methods, headers, redirects, and HTTP authentication.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): response caching, private/no-store, validation, and shared caches.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): attributes, prefixes, SameSite, and examples.
- [MDN — Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cookie): request header and cookie-pairs.
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies): cookie jar, persistence, privacy, security, and lifecycle.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, forbidden response headers, CORS, and cross-origin behavior.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): protecting SIDs, session fixation, rotation, and expiry.
- [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF and cookie-based authentication.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): identical header semantics across different transports.
