# Name, Value, and Scope by Domain or Path

A cookie is more than just the string `name=value`. To decide **under what name a cookie is stored, what value it carries, and which requests it is sent with**, the user agent also stores metadata about **Domain**, **Path**, lifetime, security flags, and sometimes storage partitioning. Specifically, **Domain defines the host scope** while **Path defines the path scope**. Misunderstanding these two attributes easily leads to bugs like "logged in yet the next request has no cookie," sending cookies unnecessarily to many endpoints, collisions between same-named cookies, and even session hijacking risks.

For example, a response from `https://app.example.com/login` sends:

```http
HTTP/1.1 200 OK
Set-Cookie: theme=dark; Path=/settings; Max-Age=2592000; Secure; SameSite=Lax
Set-Cookie: __Host-sid=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

The browser may store **two distinct cookies**. On `GET https://app.example.com/settings/profile`, it can send both `theme` and `__Host-sid`. On `GET https://app.example.com/orders`, the `theme` cookie no longer matches Path, while `__Host-sid` can still go along. On `GET https://api.example.com/orders`, **a host-only cookie of `app.example.com` is not automatically sent** merely because both hosts end with `example.com`.

This lesson belongs to the **Cookies and State** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. Following the module scope, we trace the full HTTP request–response journey across URLs, methods, status codes, headers, bodies, HTTP versions, and connections; and practice diagnosing caching, redirects, content negotiation, and transport errors. This lesson focuses specifically on **name, value, Domain, and Path**, placing them in the context of sessions, browsers, proxies, and security.

After this lesson, you will be able to:

- Distinguish **cookie name**, **cookie value**, and **cookie attributes**; read `Set-Cookie` responses accurately versus `Cookie` requests.
- Explain **host-only cookies** when Domain is omitted and **domain-scoped cookies** when a valid Domain is present.
- Apply **domain matching**, **path matching**, and **default-path** rules to concrete URLs, avoiding naive string prefix errors.
- Understand why cookies are **not isolated by port** like origins, and why `Secure`, `SameSite`, CORS, or browser privacy policies can still block sending a cookie even when Domain/Path match.
- Analyze cases with **two same-named cookies across different Paths/Domains**, cookie shadowing risks, session fixation, and how to use `__Host-`/`__Secure-` prefixes.
- Set, update, and delete cookies with appropriate scopes; practice with cURL cookie jars, Java `CookieManager`, Servlet, and browser DevTools.
- Never use Domain/Path in place of authentication, authorization, CSRF/XSS protection, or session management.

## 1. Cookie structure: name=value and scope metadata

A response can send a cookie via `Set-Cookie`:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/docs; Max-Age=3600; Secure; SameSite=Lax
```

Broken down into parts:

| Component | Example | Meaning |
|---|---|---|
| **Cookie name** | `locale` | Identifier name for the cookie-pair |
| **Cookie value** | `vi` | Data the client will send back |
| **Domain** | `example.com` | Host scope to which the cookie may apply |
| **Path** | `/docs` | Request path scope to which the cookie may apply |
| **Max-Age** | `3600` | Lifetime in seconds |
| **Secure** | Present | Restricts sending over insecure channels |
| **SameSite** | `Lax` | Restricts based on the request's site context |

When the cookie matches a request, the browser sends **Cookie**:

```http
GET /docs/guide HTTP/1.1
Host: docs.example.com
Cookie: locale=vi

```

In `Cookie`, there is **no** `Domain`, `Path`, `Max-Age`, `Secure`, or `SameSite`. The browser already used those attributes to **select the cookie before sending**.

**This boundary is crucial:** when the server receives `Cookie: locale=vi`, it cannot deduce from that request header alone whether the cookie was originally set with `Domain=example.com` or `Path=/docs`. The server only sees the received name/value pair, while storage scope belongs to the user agent.

## 2. Two opposite headers: Set-Cookie and Cookie

| Question | `Set-Cookie` | `Cookie` |
|---|---|---|
| Who normally sends it? | Server in HTTP **response** | Browser/client in HTTP **request** |
| What does it contain? | **One** cookie-pair plus attributes | **One or more** cookie-pairs |
| What is it used for? | Create, update, delete cookie on client | Send eligible cookies back to server |
| Has Domain and Path? | May have them | Not as attributes |
| Can there be multiple fields? | Yes, **each cookie uses a separate field** | Can transmit multiple pairs per Cookie syntax |
| Is it proof the user is authenticated? | No | No; server must verify SID/token |
| Mandatory on every response/request? | No | No; sent only when eligible and policy allows |

To set two cookies, do this:

```http
HTTP/1.1 200 OK
Set-Cookie: theme=dark; Path=/; Max-Age=2592000; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax

```

Do not fold into:

```http
Set-Cookie: theme=dark; Path=/, __Host-sid=opaque-id; Path=/
```

because **`Set-Cookie` is not a list header that can be folded with commas**; for instance, `Expires=Wed, 09 Jun 2027 10:18:14 GMT` itself contains commas. When both cookies are selected, the request may carry:

```http
Cookie: theme=dark; __Host-sid=opaque-id
```

**Do not copy the entire Set-Cookie into Cookie.** Attributes stay on the response side. Each time the client prepares a new request, the cookie jar decides which pairs are sent.

## 3. Cookie name: syntax limits, case sensitivity, and naming conventions

**Cookie name** is the token identifying a cookie. Under RFC 6265 compatibility rules and HTTP token syntax, names should use widely compatible ASCII characters such as letters, digits, hyphens, and underscores.

Practical examples:

```http
Set-Cookie: locale=vi; Path=/
Set-Cookie: cart_ref=C17; Path=/
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly
```

Key points to remember:

1. **Cookie names are case-sensitive** per name/value semantics. `SID` and `sid` are not inherently the same name.
2. **Do not arbitrarily use spaces or HTTP delimiters like `;` or `=` as part of a name.** `=` separates name and value.
3. Cookie names live within storage scopes, not as a single global variable for the entire website.
4. Avoid collision-prone names like `id` or `token` if the same site hosts multiple apps/subdomains; role-specific names aid debugging.
5. **Special prefixes** like `__Secure-` or `__Host-` have browser-specific rules. For sensitive cookies, never use a prefixed name while omitting its required attributes.
6. Never use a cookie name as a source of authorization: `Cookie: role=admin` is merely client-assertable data.

### 3.1. Same name but different scopes

A browser may hold:

```text
name=theme, value=dark,  domain=app.example.com, path=/
name=theme, value=light, domain=app.example.com, path=/settings
```

These are not necessarily the same cookie entry. When requesting `/settings`, **both** may be selected and sent; the server must handle duplicate names consistently rather than assuming there is always only one `theme`.

## 4. Cookie value: keep it small, controlled in structure, and never blindly trusted

A cookie value is typically a short data string. Under widely compatible cookie syntax, you cannot arbitrarily stuff newlines, `;`, or raw Unicode characters into a cookie-pair and expect every browser to parse it reliably.

Simple examples:

```http
Set-Cookie: locale=vi; Path=/; SameSite=Lax
Set-Cookie: theme=dark; Path=/
Set-Cookie: cartRef=C-17; Path=/; Secure
```

For complex data, **percent-encoding** or **base64url** can be used per application contract, keeping in mind:

- Browsers **are not obligated to automatically percent-decode** cookie values the way URLs work.
- Encoding **is not encryption** and does not protect confidentiality.
- Never concatenate cookie data directly into SQL, HTML, or other commands without context-appropriate validation/escaping.
- Cookies have user-agent-dependent size/count limits, typically a few KiB per cookie; do not store a large business object in a cookie.
- Cookies are sent back on matching requests, so overly long values waste bandwidth and can push headers past proxy/server limits.

### 4.1. Cookie values are client-controlled

A manual request might contain:

```http
GET /admin HTTP/1.1
Host: app.example.com
Cookie: userId=u42; role=admin

```

The server **must not** conclude the caller is an admin just because `role=admin` is present. To authenticate, use an unguessable server-generated session ID looked up in a session store, or a token verified for signature/expiry/audience per design. Resource authorization is still required afterward.

### 4.2. Session ID cookies differ from preference cookies

| Cookie | What Is the Value Typically? | Proper Handling |
|---|---|---|
| `locale=vi` | Client-sent preference | Validate against list of supported languages |
| `theme=dark` | UI preference | Never use for access permissions |
| `cartRef=C17` | Cart identifier | Verify ownership/cart capability |
| `__Host-sid=opaque-id` | Bearer credential representing session | Look up/verify, check expiry/revocation |
| `auth=signed-token` | Signed token | Verify signature and claims per policy |

**Digitally signed tokens are not automatically encrypted**: anyone holding a standard JWT can read its payload unless separately encrypted. Never store passwords or unnecessary personal data in a cookie merely because it is "signed."

## 5. Scope = selecting cookies by host + path + other conditions

To decide whether a cookie is sent with a request, the user agent checks multiple conditions:

```mermaid
flowchart TD
    A["Prepare HTTP request to a URL"] --> B{"Cookie unexpired and allowed?"}
    B -->|No| X["Omit cookie from request"]
    B -->|Yes| C{"Host matches Domain/host-only?"}
    C -->|No| X
    C -->|Yes| D{"Request path matches Path?"}
    D -->|No| X
    D -->|Yes| E{"Secure, SameSite, partition, privacy policy match?"}
    E -->|No| X
    E -->|Yes| F["Add name=value to Cookie request header"]
    F --> G["Server verifies value and permissions"]
```

We can summarize:

**Eligible to send cookie** = unexpired + valid host scope + valid path scope + transmission constraints (Secure, SameSite, browser policy, partition, credentials mode, etc.) all permitted.

**Domain/Path matching is necessary but not sufficient.** A cookie matching host and path can still be withheld due to `Secure`, `SameSite`, third-party cookie blocking, cookie jar policies, or an incompatible JS credentials mode.

### 5.1. Which URL parts are compared?

Consider `https://app.example.com:8443/settings/profile?tab=privacy#details`:

| URL Part | Value | Relation to Cookie Scope |
|---|---|---|
| Scheme | `https` | Relevant to `Secure` and schemeful SameSite |
| Host | `app.example.com` | Compared against Domain/host-only |
| Port | `8443` | **Not** a discriminator for cookie Domain/Path |
| Path | `/settings/profile` | Compared against `Path` |
| Query | `tab=privacy` | Not part of path-match |
| Fragment | `details` | Not sent in HTTP request target, unused for cookie selection |

**Do not treat Domain/Path as describing an entire origin.** An origin typically consists of **scheme + host + port**; cookie scope uses a different mechanism.

## 6. No Domain: host-only cookie

If a response from `https://app.example.com/login` contains:

```http
Set-Cookie: sid=opaque-a; Path=/; Secure; HttpOnly; SameSite=Lax
```

and has **no Domain attribute**, the cookie carries the **host-only flag**. It binds strictly to the host that created the cookie—in this example, `app.example.com`.

Assuming all other conditions allow:

| Target Request | Is Host-Only `sid` Sent? | Why |
|---|---|---|
| `https://app.example.com/account` | **Yes** | Exact host match |
| `https://app.example.com:8443/account` | **Possibly** | Cookies do not use port as a boundary; other conditions still apply |
| `https://api.example.com/account` | **No** | Different host, even under same parent domain |
| `https://example.com/account` | **No** | Different host |
| `https://sub.app.example.com/account` | **No** | Different subdomain |
| `http://app.example.com/account` | **No** for this cookie | `Secure` forbids sending over ordinary insecure HTTP |

Because `sid` has `Secure`, the HTTP row in the table is excluded by **Secure**, not by host-only. If a cookie lacks Secure, the risk of being sent over HTTP depends on connection/browser conditions.

### 6.1. In what scope is host-only safer?

Host-only reduces the chance of cookies being sent to unnecessary subdomains and limits exposure to other applications. However:

- Host-only **is not authorization**; resources still check permissions.
- Different paths on the same host can receive the cookie if Path matches.
- Cookies are not isolated by port the way origins are.
- Compromising the host or exploiting XSS still poses risks.

For an application's session cookie, **starting with host-only if the architecture allows** is usually better than unnecessarily broadening Domain.

## 7. With Domain: domain-scoped cookie and domain-match rules

When a response from `app.example.com` sets:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax
```

the cookie binds to a valid domain scope. The user agent can send it to `example.com` and matching subdomains such as `app.example.com` or `docs.example.com`, if other conditions are also met.

### 7.1. Practical domain-matching rules

For a domain cookie, a request host matches if:

1. **The host equals the cookie domain**, or
2. **The host has the cookie domain as a suffix separated by a dot** and the host is an eligible domain name form.

Example with `Domain=example.com`:

| Request Host | Matches? | Explanation |
|---|---|---|
| `example.com` | Yes | Equals domain |
| `app.example.com` | Yes | Suffix `.example.com` |
| `a.b.example.com` | Yes | Multi-level subdomain |
| `notexample.com` | **No** | No dot separator before `example.com` |
| `example.com.attacker.net` | **No** | Ends with `attacker.net`, not `example.com` |
| `otherexample.com` | **No** | String suffix alone is insufficient; label boundaries matter |
| `example.net` | **No** | Different domain |

**Never use a naive `host.endsWith("example.com")` check** to decide cookie/domain trust. `notexample.com` also ends with the same string, yet is not a valid subdomain of `example.com`.

### 7.2. The Domain attribute must be valid for the issuing host

A server at `app.example.com` cannot set cookies for an unrelated domain:

```http
Set-Cookie: sid=opaque; Domain=unrelated.net; Path=/; Secure
```

Compliant user agents reject any Domain that does not domain-match the current host. Nor can a cookie be set for `com` as a public domain to share with every website.

### 7.3. Leading dot in Domain

Example:

```http
Set-Cookie: locale=vi; Domain=.example.com; Path=/
```

A leading dot in Domain **is ignored under RFC 6265 processing**; in practice it is interpreted the same as `Domain=example.com`. Never assume a leading dot creates a "subdomains only, excluding root domain" cookie type.

**Domain=example.com** does not mean it applies only to `www.example.com`; it also applies to `example.com` itself.

### 7.4. Domain is not like a redirect or URI path

`Domain=example.com` only defines the cookie's host scope. It **does not automatically allow an application to read resources on other subdomains** and does not alter method/URI. When a browser GETs `https://docs.example.com/help`, the docs server receives the cookie only if the user agent permits it; whether the request succeeds depends on the resource and permissions.

## 8. Public suffix: you cannot turn a cookie into an Internet-wide cookie

A **public suffix** is a domain under which user agents must not allow ordinary websites to register broadly shared cookies, such as the TLD `com` or shared domains listed on the Public Suffix List.

Counterexample:

```http
Set-Cookie: x=1; Domain=com; Path=/
```

If accepted, one website could affect completely unrelated hosts under `.com`, causing severe risk. Modern browsers enforce public suffix restrictions alongside platform rules.

Notes:

- The public suffix list includes not only single-label TLDs; several multi-label suffixes are governed by policy.
- "Registrable domain" is often used to determine site/cookie policy, yet **does not replace Domain matching checks**.
- Never hardcode that everything after the second dot is an "allowed parent domain"; domains have multiple levels and special public suffixes.
- Local environments, IP literals, and intranet hostnames have user-agent exceptions/differences; test the exact target environment rather than applying naive string rules.

Use `Domain` intentionally in multi-subdomain systems. **A server without authority over the target domain cannot compel browsers to issue cookies for that domain.**

## 9. Domain ignores port, Path ignores query

Compare two URLs:

```text
https://app.example.com:443/account?tab=profile
https://app.example.com:8443/account?tab=billing
```

A host-only cookie for `app.example.com` with `Path=/account` can match **both** if other conditions hold, even though they are two distinct origins with different ports.

Consequences:

- **Never use two ports on the same host as a cookie security boundary.**
- **Never rely on query parameters to suppress/send cookies**: `/account?tab=profile` still has request path `/account`.
- Cookie scope never depends on URL fragments like `#settings`, because fragments are not sent in HTTP request targets to origins.
- `Secure` adds a transport-channel condition; SameSite considers site context; do not treat host/path matching alone as absolute sufficiency.

### 9.1. Same-origin, same-site, and Domain are three distinct checks

| Concept | Typical Basis | Example |
|---|---|---|
| **Origin** | scheme + host + port | `app.example.com:443` differs from `app.example.com:8443` |
| **Site** | scheme + registrable domain per modern browser rules | `app.example.com` and `api.example.com` with same scheme can be same-site |
| **Cookie Domain scope** | host-only or domain-match | Cookie `Domain=example.com` can go to both subdomains |
| **Cookie Path scope** | path-match of request path | `Path=/account` is not sent to `/cart` |

A request can be **same-site yet cross-origin**. CORS and cookie Domain/Path must be designed separately; never use "same-site" as proof that a host-only cookie will automatically travel across subdomains.

## 10. Path match: not simply startsWith

Once the request host is eligible, the user agent checks the **request path** against the stored Path. Under [RFC 6265, Section 5.1.4](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.1.4), path-match succeeds if:

1. The request path **is identical** to the cookie-path; or
2. The cookie-path is a **prefix** of the request path and **the cookie-path ends with `/`**; or
3. The cookie-path is a **prefix** of the request path and **the first character of the remaining portion is `/`**.

Example with `Path=/docs`:

| Request Path | Matches? | Reason |
|---|---|---|
| `/docs` | **Yes** | Exact match to Path |
| `/docs/` | **Yes** | Character after prefix is `/` |
| `/docs/setup` | **Yes** | Remainder begins with `/` |
| `/docs-v2` | **No** | Remainder begins with `-` |
| `/docs2` | **No** | Remainder begins with a digit |
| `/doc` | **No** | Path is not a matching prefix |
| `/Docs` | **No** | Path matching is case-sensitive |

With `Path=/docs/`:

| Request Path | Matches? |
|---|---|
| `/docs` | **No** |
| `/docs/` | **Yes** |
| `/docs/setup` | **Yes** |
| `/docs-v2` | **No** |

The two Paths `/docs` and `/docs/` **are not equivalent**. Adding a trailing slash can prevent a request to `/docs` from carrying a cookie that `/docs/` receives.

### 10.1. Path=/admin does not match /administrator

A common coding bug:

```java
// Wrong when simulating cookie path-match:
boolean match = requestPath.startsWith(cookiePath);
```

With `cookiePath="/admin"`, that code returns true for `/administrator`. The proper rule checks **slash boundaries**. Let the user agent/library cookie jar execute the standard algorithm instead of writing a naive startsWith.

### 10.2. Path match governs client sending, not server path authorization

If cookie `sid` has `Path=/admin`, normal browsers will not send it to `/profile`. However, this **does not stop a caller from crafting `Cookie: sid=...` with cURL** or bypassing server permissions. Authorization must be checked server-side, never relying on the browser's self-filtering of cookies.

## 11. Default Path when Set-Cookie omits Path

Many developers think omitting `Path` equals `Path=/`. **That is not always true.** The user agent computes **default-path** from the request URI that produced the response.

Practical rules per RFC 6265:

- If the request path is empty, does not begin with `/`, or contains at most one slash, default-path is `/`.
- If the request path has multiple slashes, take the part **from the start up to just before the last slash**.

Examples:

| Request URL Producing Set-Cookie Without Path | Default-path |
|---|---|
| `https://app.example.com/` | `/` |
| `https://app.example.com/login` | `/` |
| `https://app.example.com/account` | `/` |
| `https://app.example.com/account/settings` | `/account` |
| `https://app.example.com/account/settings/profile` | `/account/settings` |
| `https://app.example.com/docs/guide/` | `/docs/guide` |
| `https://app.example.com/a/b?mode=1` | `/a` |

**Queries do not participate in computing default-path.** A server at `/account/settings` can accidentally set a preference cookie that is only sent under `/account` if Path is omitted. For application-wide session cookies, explicitly specify `Path=/`.

### 11.1. A "login succeeded yet no cookie" scenario

Suppose the server sets the session in the response to `POST /account/login` without Path:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-id; Secure; HttpOnly; SameSite=Lax

```

The default-path can be `/account`. The browser sends SID to `/account/me` yet **does not send it to `/orders`**. When the client visits `/orders` and gets `401`, the cause can be **default Path**, not the server forgetting the login.

Fix: review the login contract and configure session cookie Path consistently—usually `Path=/` if the whole app needs the session—while preserving Domain/host-only and appropriate security flags.

## 12. Scope matrix: combining Domain and Path to select requests

Assuming all cookies are unexpired, accessed over HTTPS, and SameSite and browser policies permit:

| Cookie Set From `https://app.example.com` | `GET app.example.com/settings` | `GET app.example.com/orders` | `GET api.example.com/settings` | `GET docs.example.com/settings` |
|---|---|---|---|---|
| `a=1; Path=/` (host-only) | Yes | Yes | No | No |
| `b=2; Path=/settings` (host-only) | Yes | No | No | No |
| `c=3; Domain=example.com; Path=/` | Yes | Yes | Yes | Yes |
| `d=4; Domain=example.com; Path=/settings` | Yes | No | Yes | Yes |
| `e=5; Domain=app.example.com; Path=/orders` | No | Yes | No | No |

**Important:** the table illustrates only **Domain/Path matching**. In the real world, a `Secure` cookie is not sent over plain HTTP; SameSite/third-party policies, partition keys, and credentials modes can also exclude a cookie from a request.

### 12.1. Decision model for sending a cookie

```mermaid
sequenceDiagram
    participant S as Server app.example.com
    participant B as Browser cookie jar
    participant A as API api.example.com
    S-->>B: Set-Cookie: pref=vi; Domain=example.com; Path=/docs
    Note over B: Store cookie with domain/path scope
    B->>A: GET /docs/help over HTTPS
    Note over B: Domain matches; Path /docs matches; check other policies
    A-->>B: 200 OK
    B->>A: GET /cart over HTTPS
    Note over B: Domain matches but Path /docs does not match
    A-->>B: 200 OK
```

Simplified diagram: `GET /docs/help` can carry `Cookie: pref=vi`, while `GET /cart` normally does not. The server does not "call back" into the browser to fetch cookies; the user agent **proactively selects and attaches them to the request**.

## 13. Two cookies with the same name across multiple Paths/Domains: a subtle bug

A browser can store two cookies with the same name but different scopes:

```http
Set-Cookie: sid=host-wide; Path=/; Secure; HttpOnly
Set-Cookie: sid=settings-only; Path=/settings; Secure; HttpOnly
```

On `GET /settings`, the user agent may send:

```http
Cookie: sid=settings-only; sid=host-wide
```

However, **you must not rely on this ordering**. RFC 6265 notes that user agents may sort by longer Path and creation time, yet servers must **never depend on Cookie header order**, especially across different clients/proxies/frameworks.

### 13.1. Why is it hard for the server to distinguish them?

Request `Cookie` only sends name/value; **it does not send each pair's Path/Domain**. If a request has two `sid`s, the server receives two values without knowing for sure which came from Path `/` versus `/settings`. One framework might pick the first pair, another the last, or map them without preserving duplicates.

Consequences can include:

- Users appear logged in on some paths and get `401` on others.
- The session cookie gets **shadowed** by another cookie of the same name (*cookie shadowing*).
- The system mistakenly reads a stale/anonymous token as an authenticated session.
- Logs/debugging struggle to tell which endpoint set which cookie.

### 13.2. Preventing cookie name collisions

1. Use distinct cookie names for distinct roles, e.g., `__Host-sid` and `locale`.
2. Give session cookies **a consistent scope** and control domains.
3. Use `__Host-` and host-only scope where architecture permits.
4. During migrations, delete old cookies at their exact Domain/Path if scope is known.
5. Verify SID/expiry/owner server-side; never choose roles from an unverified cookie.
6. Never rely on "the first cookie with that name is always right" for authentication.

## 14. Re-setting and deleting cookies: scope must be consistent

A server can send a new Set-Cookie to **update a stored cookie**, where cookie identity depends on name and Domain/Path scope (and partition key for partitioned cookies).

Setting the cookie:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/docs; Max-Age=3600; Secure
```

Updating with the same name and scope:

```http
Set-Cookie: locale=en; Domain=example.com; Path=/docs; Max-Age=3600; Secure
```

Requesting deletion with the matching scope:

```http
Set-Cookie: locale=; Domain=example.com; Path=/docs; Max-Age=0; Secure
```

If changed to `Path=/`, the browser can treat it as a different cookie; **the `locale` cookie at `/docs` remains**.

### 14.1. Concrete operations table

| Stored Cookie | New Set-Cookie | Expected Scope Result |
|---|---|---|
| `x=1; Path=/` | `x=2; Path=/` | Updates same name/path/domain |
| `x=1; Path=/docs` | `x=2; Path=/` | Two cookies named `x` may coexist at different Paths |
| `x=1; Path=/docs` | `x=; Path=/docs; Max-Age=0` | Requests deleting cookie `x` at `/docs` |
| `x=1; Domain=example.com; Path=/` | `x=; Domain=example.com; Path=/; Max-Age=0` | Deletes matching the domain-scoped cookie set earlier |
| `__Host-sid=...; Path=/; Secure` | `__Host-sid=; Path=/; Max-Age=0; Secure` | Requests deleting cookie with valid prefix constraints |

**For sessions**, deleting a cookie in the browser **does not mean the SID was revoked on the server**. Logout still requires invalidating/revoking the credential per design.

### 14.2. Legacy Domain when migrating from shared cookie to host-only

If a system previously set `sid` with `Domain=example.com`, then switched to host-only on `app.example.com`, **two cookies with the same name and different scopes** may exist during transition. A migration plan is needed: delete the old cookie from a host authorized for that scope, pick a new name if needed, and test thoroughly in browsers.

Never simply omit the Domain attribute in the new Set-Cookie and assume all clients deleted the old cookie version.

## 15. __Host- and __Secure-: hardening scope for sensitive cookies

Browsers supporting prefixes enforce special requirements upon receiving Set-Cookie:

```http
Set-Cookie: __Secure-auth=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
```

- **`__Secure-`**: must be set from a secure origin and include the `Secure` attribute.
- **`__Host-`**: must be set from a secure origin, include `Secure`, include **`Path=/`**, and **have no `Domain`**. This makes the cookie host-only with a root-wide Path, reducing the risk of another subdomain setting a same-named cookie with parent scope.

**Invalid** `__Host-` examples:

```http
Set-Cookie: __Host-sid=abc; Domain=example.com; Path=/; Secure
```

and:

```http
Set-Cookie: __Host-sid=abc; Path=/admin; Secure
```

Prefix-aware browsers will reject them for violating Domain or Path requirements.

### 15.1. Prefixes do not prove a user is logged in

`Cookie: __Host-sid=abc` is still client-sent data. The server must verify the session/token, permissions, expiry, and revocation. Prefixes do not encrypt values, do not stop all XSS or CSRF, and non-browser HTTP clients may not enforce all prefix rules.

### 15.2. Do preference cookies need prefixes?

Not necessarily. `locale=vi` is a low-risk preference if validated server-side; `__Host-` provides the greatest value when restricting the **scope of sensitive credentials**. Use prefixes intentionally, not as a substitute for an authorization architecture.


## 16. Domain/Path are not authorization boundaries or secure isolation

**Cookie scope says when the user agent *should send* a cookie, not what actions the recipient is authorized to perform.** If a server only checks "does the request have cookie `admin=1`" or "does the URL start with `/admin`" to grant permissions, that design is insecure.

Three situations to distinguish:

| Situation | How Do Domain/Path Help? | What Can They Not Do? |
|---|---|---|
| Reduce endpoints receiving `locale` cookie | Path limits which requests attach it | Does not stop clients from sending other cookies |
| Confine SID to `app.example.com` | Host-only reduces sending to other subdomains | Does not validate or revoke the SID |
| Send `draft` cookie only under `/checkout` | Path fits UI state storage | Does not guarantee user may browse/place orders |
| Protect `/admin` pages | Should not rely on cookie Path | Requires authentication, authorization, logging |
| Prevent subdomain session overwrite | Host-only/`__Host-` reduces risk | Does not replace XSS defense or origin protection |

### 16.1. Why is Path not a security boundary?

Paths on the same host generally belong to the same browser origin, while **Path only affects cookie selection**, not creating an isolated privilege zone like an origin. Moreover, cURL or a custom client can easily send:

```http
GET /public HTTP/1.1
Host: app.example.com
Cookie: adminSid=some-value

```

even though ordinary browsers would not send a `Path=/admin` cookie to `/public`. The server must verify credentials and permissions, rather than relying on the browser's promise to filter.

### 16.2. Cookie tossing and cookie shadowing

Suppose an app at `app.example.com` sets a host-only session cookie `sid`. A lower-trust subdomain under the same parent domain might try to set cookie `sid` with `Domain=example.com`, causing the browser to send multiple `sid`s to the app. Depending on the cookie parser, the app could pick the wrong cookie or behave inconsistently.

Mitigations:

1. Minimize the number of subdomains permitted to set shared Domain cookies.
2. Use **host-only** when sessions do not need sharing across subdomains.
3. Use **`__Host-`** for SIDs when architecture/browsers support it.
4. Avoid duplicate cookie names across Domains/Paths.
5. Verify SIDs server-side; never trust any value merely because its name matches.
6. During architectural changes, plan scope-accurate deletion of old cookies.

### 16.3. Session fixation

An application that accepts a client-supplied session ID before login and **keeps the same ID after authentication** can allow an attacker to fix a known SID and reuse it post-login. Overly broad cookie Domains add risk from untrusted subdomains interfering.

Fixes typically include **rotating/regenerating the SID on login or privilege escalation**, using securely random session IDs, tight scope, and invalidating old sessions per policy.

## 17. Combining Domain and Path with Secure, HttpOnly, SameSite, and lifetime

Two cookies with identical Domain/Path can still be sent differently if their attributes differ.

| Attribute | Question | Relationship to Domain/Path |
|---|---|---|
| `Secure` | Is the transport channel secure enough? | Adds a condition after host/path match |
| `HttpOnly` | Can JavaScript read cookie via document.cookie? | **Does not** stop browser from sending eligible HTTP requests |
| `SameSite=Strict` | Is the request same-site? | Restricts by **site**, distinct from domain-match |
| `SameSite=Lax` | Is it an allowed Lax context? | Can be sent in certain top-level cross-site navigations |
| `SameSite=None; Secure` | Can cookie be considered in cross-site contexts? | Browser privacy policies may still block it |
| `Max-Age`/`Expires` | Is the cookie still alive? | Expired cookies are not sent even when Domain/Path match |
| `Partitioned` | Is cookie partitioned by top-level site? | Adds a storage/selection key, browser-support dependent |

### 17.1. Cookies without Domain are not automatically SameSite=Strict

A host-only cookie for `api.example.com` can still be sent when `https://app.example.com` calls the same-site API, provided the **target request's** host is `api.example.com` and other credentials/SameSite conditions permit. This holds only **if the cookie was created by and bound to `api.example.com`**.

Conversely, a host-only cookie from `app.example.com` cannot be sent to the API subdomain just because the two pages are considered same-site. **Host matching and site context are two separate checks.**

### 17.2. SameSite does not replace CSRF protection

A top-level cross-site GET navigation can carry a `SameSite=Lax` cookie per rules. If the app executes an account deletion on GET, having `SameSite=Lax` **does not make that action safe**. Use appropriate unsafe methods alongside CSRF protections and proper authorization/confirmation.

### 17.3. Partitioned cookies

Some browsers support cookie partitioning/CHIPS:

```http
Set-Cookie: widgetState=opaque-id; Secure; SameSite=None; Path=/; Partitioned
```

The user agent may evaluate an additional **partition key** tied to the top-level site when storing/selecting cookies. Thus, two contexts embedding the same host can hold separate cookie state despite identical Domain/Path. **Never assume all browsers or Java HTTP clients behave identically**, and never treat Partitioned as permission to bypass CORS/third-party policies.

## 18. When frontend and API use two subdomains: where is the cookie set?

A very common setup:

```text
Frontend: https://app.example.com
API:      https://api.example.com
```

Even though the two origins can be same-site, a host-only cookie must be set on **the host it needs to go to**.

### 18.1. Host-only cookie issued by the frontend host

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-app-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

If this response comes from `app.example.com`, the cookie only has host-only scope for `app.example.com`. A request to `api.example.com` **does not automatically receive that cookie**.

### 18.2. Host-only cookie issued by the API host

If the login request goes to `https://api.example.com/login` and a valid response sets:

```http
Set-Cookie: __Host-sid=opaque-api-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

the cookie can be sent back to **`api.example.com`** on eligible requests. When frontend JavaScript calls the API **cross-origin**, `credentials: "include"` and CORS policies must also be considered.

### 18.3. Shared Domain cookie

Another design intentionally uses:

```http
Set-Cookie: sid=opaque-shared-id; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

This cookie can be sent to multiple subdomains, expanding who receives the SID. **That is an architectural and security decision**, not a default solution. If any subdomain lacks adequate trust controls, shared Domain cookies increase risk.

### 18.4. BFF and host-only sessions

A **Backend for Frontend (BFF)** keeps the browser talking only to `app.example.com`, where the SID cookie is host-only. The BFF calls internal services using server-to-server authentication. This pattern reduces the need to share session cookies across all API subdomains, at the cost of the BFF taking on auth/CSRF/proxy responsibilities.

There is no single right choice for every application; **the authentication contract must specify which host issues the cookie, which host receives it, its scope, and the trust boundaries**.

## 19. Cross-origin Fetch: CORS does not rewrite Domain/Path rules

For a page at `https://app.example.com` calling `https://api.example.com/profile`:

```javascript
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include",
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("HTTP status: " + response.status);
}
const data = await response.json();
```

`credentials: "include"` lets the browser consider sending cross-origin credentials; it **never** bypasses Domain, Path, Secure, SameSite, expiry, partition key, or privacy policies.

If the API wants the frontend to **read a credentialed response**, CORS headers must match, e.g.:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42"}
```

Never use `Access-Control-Allow-Origin: *` to allow scripts to read credentialed responses under standard CORS. **CORS is not authorization**; the API still verifies the SID/token and user permissions. Moreover, browsers may block third-party cookies even when CORS is configured properly.

### 19.1. Same-origin and cross-origin credentials modes

| JavaScript Call | General Expectation |
|---|---|
| `fetch("/me")` | Defaults to `credentials: "same-origin"`, eligible cookies can go to same-origin |
| `fetch("https://api.example.com/me")` | Cross-origin; by default does not use credentials for that origin |
| `fetch("https://api.example.com/me", {credentials:"include"})` | Considers cross-origin credentials if policy permits |
| `fetch(..., {credentials:"omit"})` | Does not send credentials per mode, and ignores response credentials per Fetch rules |

**Cookie Domain can be right yet JavaScript still hits a CORS error**; conversely, **CORS can be right yet the cookie is omitted** due to Domain/Path mismatch. Debug **both layers** separately instead of lumping them together.

### 19.2. A successful preflight does not prove a session exists

Before a cross-origin `PATCH` with custom headers, the browser may send an `OPTIONS` preflight. A `204` response with `Access-Control-Allow-Methods` does not mean the actual PATCH ran or that the user is authenticated. Browsers have a separate preflight cache via `Access-Control-Max-Age`; that is not an ordinary HTTP response cache for OPTIONS.

## 20. Login and Set-Cookie: why default Path causes lost sessions

Trace a realistic scenario:

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server app.example.com
    B->>S: POST /auth/login + credentials
    S-->>B: 303 + Set-Cookie sid without Path
    Note over B: Default-path is typically /auth
    B->>S: GET /account
    Note over B: Path=/auth does not match /account
    S-->>B: 401 Unauthorized
    B->>S: POST /auth/login
    S-->>B: 303 + Set-Cookie sid; Path=/
    B->>S: GET /account + Cookie sid
    S-->>B: 200 OK if session valid and authorized
```

This bug is frequently misdiagnosed as "Redis lost the session" or "HTTP is stateless." In reality, **the user agent kept the cookie yet did not select it for `/account`** because of Path.

Illustrative login request:

```http
POST /auth/login HTTP/1.1
Host: app.example.com
Content-Type: application/json

{"username":"linh","password":"demo-only"}
```

Contract response:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

GET after redirect:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

The server must still **verify the SID and authorization**. Correct Path only helps the browser send the cookie; it does not automatically grant access.

### 20.1. Redirects do not automatically transfer cookies to the target host

If `POST https://auth.example.com/login` returns `303 Location: https://app.example.com/account` and a host-only Set-Cookie on `auth.example.com`, the browser **does not automatically send that host-only cookie to `app.example.com`**. A proper SSO flow must exchange codes/validate auth to create a session on the app host (or use an intentionally secured shared scope), rather than attempting to set `Domain=app.example.com` from the auth host when that domain is invalid for the issuing origin.

### 20.2. Redirect status codes and method changes

| Redirect | Important Method Behavior |
|---|---|
| `301`/`302` | Legacy compatibility rules with POST in some clients |
| `303 See Other` | Appropriate when wanting the browser to GET a result page after POST |
| `307 Temporary Redirect` | Preserves method when following |
| `308 Permanent Redirect` | Preserves method when following |

Even with the right cookie scope, never auto-follow `307/308` carrying sensitive POST bodies to a new host without validating URI, credentials, and trust boundaries.

## 21. Cookie scope in multi-application and multi-device systems

An organization might run:

```text
app.example.com       → UI and API
docs.example.com      → public documentation
billing.example.com   → invoicing
status.example.com    → status page
```

If every service receives the same `sid` because of `Domain=example.com; Path=/`, one compromised service becomes a risk point for the shared credential. Conversely, a host-only cookie for app will **not** authenticate billing/docs automatically.

### 21.1. A shared cookie does not replace SSO

Single Sign-On typically requires an identity provider, authorization flow, callbacks, state/nonce, token verification, and creating separate per-app sessions. A broad Domain cookie might be part of an internal design, yet **never replaces an SSO authentication system**.

### 21.2. Separate cookie jars per browser/profile/device

Cookies on a laptop do not automatically exist in a phone's browser. A user may log in on two devices and receive **two distinct SIDs** pointing to the same user ID. Carts/orders/workflows stored in a database can be accessed across multiple sessions with proper authorization, whereas a local preference cookie might not sync.

### 21.3. Partitioned cookies and embedded contexts

If a widget at `widgets.example.com` is embedded across two top-level sites, browsers supporting partitioned cookies can maintain two separate states even when host/path and name are identical. **Never build designs assuming Domain/Path are the only two dimensions in every modern cookie store.**

## 22. Cookies in caching and content negotiation

An app can select a representation based on a preference cookie:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept-Language: vi, en;q=0.8
Cookie: locale=vi

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Vary: Accept-Language, Cookie
Cache-Control: private, max-age=60

<html><body>Help</body></html>
```

`Vary` specifies which request headers are used to select the representation. However, publicly caching an entire site keyed on `Cookie` can heavily fragment the cache key. For public docs, dedicated URIs such as `/vi/help` are often more efficient.

**Cookie scope and HTTP cache keys are two different concerns**:

- Domain/Path govern **whether a cookie is sent**.
- `Vary`, URI, method, status, and `Cache-Control` govern **which response a cache selects/stores/reuses**.
- `private` or `no-store` helps avoid leaking personal data through shared caches per policy.
- Presence of `Cookie` in a request **does not automatically make a response completely uncacheable**.
- Presence of `Set-Cookie` in a response **does not automatically forbid all HTTP caching**; explicit cache policies are required.

### 22.1. Overly broad Domain and personal data in caches

If `Domain=example.com` sends session IDs to many unnecessary subdomains, a CDN on a weaker subdomain logging or caching responses with cookies increases exposure surface. Tighten cookie scope and align reverse proxies/logging/caching/authorization together.

### 22.2. Account data needs clear cache policies

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Linh"}
```

`no-store` instructs caches not to store the message per HTTP; `private` restricts shared caches. They do not automatically scrub logs/databases/backups outside HTTP caches, so data must still be protected at other layers.

## 23. Domain/Path do not change across HTTP/1.1, HTTP/2, or HTTP/3

HTTP versions differ in framing/transport, yet cookies retain their directions:

| Version | Message Form | Cookie Semantics |
|---|---|---|
| **HTTP/1.1** | Request line + headers, response status line + headers | `Set-Cookie` response, `Cookie` request |
| **HTTP/2** | Pseudo-headers, HEADERS/DATA frames on streams | Domain/Path rules apply just as in HTTP |
| **HTTP/3** | HEADERS/DATA on QUIC streams | Same host/path selection semantics for cookies |

HTTP/2 request representation:

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /settings
cookie = theme=dark; __Host-sid=opaque-id
```

HTTP/2 has rules for representing Cookie across multiple header fields to optimize compression, with joining rules when translating across protocols. **That does not mean responses may fold multiple `Set-Cookie` headers with commas.**

### 23.1. Ports do not isolate cookies over HTTP/2/HTTP/3

Even if two origins use different ports or requests travel over different connections, cookie host/path scope does not change. Never tie an SID to a connection ID and treat requests on another connection as a new user, or conversely treat same connection = same user.

### 23.2. Oversized request headers

Having too many cookies or overly long cookie values can cause gateways/servers to reject requests, e.g., `431 Request Header Fields Too Large` where applicable. **Never stuff shopping cart contents, permission lists, or huge JWTs into unnecessary cookies**; store only essential data and constrain scope.

## 24. Methods, sessions, and retry errors: Cookies do not automatically make writes safe

A browser with a valid SID can send GET, POST, PUT, PATCH, or DELETE. **Cookies only help identify the caller**; the method determines request intent, while the API enforces business logic and permissions.

| Request | Role | How Do Cookie/Domain/Path Relate? |
|---|---|---|
| `GET /account` | Read representation | SID cookie can help server identify user |
| `POST /orders` | Submit create/process order command | Cookie does not prevent duplicates |
| `PUT /profiles/u42` | Set state at URI | Cookie does not prevent lost updates |
| `PATCH /profiles/u42` | Apply patch document | Cookie does not determine media type/atomicity |
| `DELETE /documents/42` | Remove resource relation | Cookie does not replace authorization |
| `OPTIONS /profiles/u42` | Query capabilities | CORS preflight does not prove PATCH permission |

### 24.1. GET must never be a write command just because a cookie exists

Anti-pattern example:

```http
GET /orders/42/cancel HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

If this GET actually cancels the order, it violates GET's **safe semantics**. Browser prefetchers, link scanners, or top-level cross-site navigations can trigger the request, and `SameSite=Lax` does not guarantee blocking every cross-site GET.

### 24.2. Cookies do not prevent duplicate POSTs after timeouts

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Origin
    participant D as Database
    C->>S: POST /orders + Cookie sid
    S->>D: Commit Order O-101
    D-->>S: Success
    S--xC: Response lost
    Note over C: Unknown whether order was created
    C->>S: Retry POST with same Cookie sid
    S->>D: May commit Order O-102
```

**Same SID does not mean same operation.** APIs can support `Idempotency-Key`, unique constraints, or an operation lookup endpoint; clients must obey the contract and reconcile before retrying non-idempotent POSTs.

### 24.3. ETag/If-Match differs from Cookie

`Cookie`/session helps identify **who is editing**, whereas `If-Match: "profile-v7"` checks **the exact version that was read**. If another client updated to v8, the server can return `412 Precondition Failed`. Never replace If-Match with an arbitrary client-editable `version` cookie.

### 24.4. Network errors differ from HTTP status

DNS/TLS/TCP/QUIC failures before a response mean the client has no valid HTTP status. If a gateway returns `502`/`504`, that is a gateway response and the origin may already have processed the request. Sending a cookie in the right scope **does not prove a transaction committed**.

## 25. Practicing with cURL: observing host-only, Domain, and Path cookies

The hosts `app.example.com`/`api.example.com` are illustrative only. Endpoints are not guaranteed to exist; test only in authorized lab environments. **Cookie jars can hold real credentials**, so never commit them to Git, paste them in chat, and restrict file permissions.

### 25.1. Viewing each Set-Cookie response header

```bash
curl -i 'https://app.example.com/login'
```

`-i` prints headers and any body. Inspect `Set-Cookie`, `Cache-Control`, `Location`, and status. Not every GET `/login` has to return cookies.

### 25.2. Saving a cookie jar after POST login

```bash
# Use synthetic credentials in a test environment.
curl -i \
  --cookie-jar cookies-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"username":"linh","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` usually causes cURL to send POST; `--cookie-jar` writes accepted cookies to the file after the request. Real passwords on the command line can leak in shell history/process lists; production needs secure secret input mechanisms.

### 25.3. Reading the cookie jar and comparing scopes

```bash
# Cookie jars are sensitive data if they contain session IDs.
# Inspect only on your personal lab machine; do not paste contents into tickets/chat.
curl -i \
  --cookie cookies-lab.txt \
  'https://app.example.com/account'

curl -i \
  --cookie cookies-lab.txt \
  'https://app.example.com/settings'

curl -i \
  --cookie cookies-lab.txt \
  'https://api.example.com/account'
```

A host-only cookie set by app will not automatically go to API. If a domain cookie has `Domain=example.com; Path=/`, it can be selected for both hosts, while Secure/SameSite/expiry conditions still apply.

**Do not use `-H 'Cookie: session=...'` containing a real SID to force sending**: that bypasses the jar's cookie selection and can expose credentials in shell history.

### 25.4. Keeping the cookie jar updated

```bash
curl -i \
  --cookie cookies-lab.txt \
  --cookie-jar cookies-lab.txt \
  'https://app.example.com/account'
```

`--cookie` reads prior cookies; `--cookie-jar` updates accepted cookies after the response. With shells using a protected file, delete the jar once the lab finishes.

### 25.5. HEAD and OPTIONS do not alter cookie scope

```bash
curl -I \
  --cookie cookies-lab.txt \
  'https://app.example.com/account'

curl -i -X OPTIONS \
  --cookie cookies-lab.txt \
  'https://app.example.com/account'
```

`-I` sends HEAD; `-i` only prints response headers with any body. **Cookie selection relies on URL/attributes**, not inherently changing just because GET switches to HEAD. However, SameSite and credential-sending rules in other contexts can depend on request/navigation type.

### 25.6. cURL lacks full browser cookie policies

cURL does not enforce CORS like a browser and does not necessarily simulate SameSite, partitioned cookies, or third-party blocking the way a specific browser does. Thus **cURL sending a cookie does not prove Chrome/Firefox/Safari will also send it inside a cross-site iframe**.

## 26. Browser DevTools: inspecting Domain and Path without guessing

When a cookie is not sent, in a modern browser you can:

1. Open **Network** and select the response that created the cookie.
2. Inspect each `Set-Cookie`, status, request URL, and redirect chain.
3. Inspect **Application/Storage → Cookies** or the corresponding Cookies tab; names and UI vary by browser.
4. Check columns **Name**, **Value** (only in test environments), **Domain**, **Path**, **Expires/Max-Age**, **Secure**, **HttpOnly**, **SameSite**, and blocked warnings.
5. Select the next request and read the real request URL, including **host, scheme, path, and query**.
6. Inspect the request **Cookie** header: is the expected pair present?
7. If missing, compare **host-only/Domain** and **Path-match** first; then check Secure, SameSite, credentials, and privacy policies.
8. If Cookie is present yet the server returns `401`, check the session store/token; if `403`, check authorization.
9. If multiple cookies share a name, check stored Paths/Domains and server parser behavior.
10. **Never copy real SIDs** from DevTools into bug reports, public screenshots, or chat.

### 26.1. Why cannot JavaScript inspect Set-Cookie?

In browser Fetch, `Set-Cookie` is a **forbidden response-header name** and is filtered from response headers exposed to frontend scripts.

```javascript
const response = await fetch("/account", { credentials: "same-origin" });
console.log(response.status);
console.log(response.headers.get("Set-Cookie")); // typically null in browsers
```

This **does not mean the browser failed to store the cookie**. Meanwhile, `HttpOnly` prevents JavaScript from reading the session cookie via `document.cookie`, yet the browser can still attach the matching request Cookie automatically.

### 26.2. Never set the Cookie header manually from browser Fetch

`Cookie` is a browser-managed request header; ordinary frontend scripts cannot arbitrarily set `Cookie` via fetch. To send cookies to a cross-origin API, design Set-Cookie scope, credentials mode, and CORS properly instead of forcing a Cookie header from JavaScript.

## 27. Java 11+ HttpClient: using CookieManager instead of manual header concatenation

Java `java.net.http.HttpClient` example with `CookieManager`. The goal is observing that **a cookie jar can store and select cookies by URI**, not simulating every browser policy.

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

public class CookieScopeClient {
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
                        "{\"username\":\"linh\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResponse.statusCode());
        // Never print Set-Cookie or SID values into logs.
        if (loginResponse.statusCode() != 200
                && loginResponse.statusCode() != 204
                && loginResponse.statusCode() != 303) {
            return;
        }

        // GET to the same host: jar checks host, path, and cookie metadata.
        HttpRequest account = HttpRequest.newBuilder()
                .uri(URI.create("https://app.example.com/account"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> result = client.send(
                account, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Account status: " + result.statusCode());

        if (result.statusCode() == 401) {
            System.out.println("Cookie may be missing or session expired.");
        } else if (result.statusCode() == 403) {
            System.out.println("Lacks permission for resource.");
        } else if (result.statusCode() == 200) {
            System.out.println("GET request succeeded per contract.");
        }
    }
}
```

**Reading code by responsibility boundaries:**

- `CookieManager` stores cookies from responses and applies Java's policies.
- `.cookieHandler(jar)` lets the client reuse the jar across requests.
- `/account` uses a different URI from `/login`; if the server only set a cookie with default `Path=/login`, it might not match `/account`. When a response from `/login` omits Path, actual default-path is typically `/`; the bug shows up clearly with `/auth/login` → `/account`.
- `Redirect.NEVER` allows inspecting `303` separately and explicitly sending GET.
- The code does not manually inject `Cookie` into headers and does not log credentials.
- **CookieManager is not a browser cookie engine.** Do not use a Java client to conclude Chrome will handle SameSite, partitioned cookies, or third-party policies identically.
- `200` only indicates request success; `401`/`403` still require inspecting session/authorization rather than guessing from cookie names.

This is illustrative syntax against a hypothetical host; login and account endpoints are not guaranteed to exist.

## 28. Jakarta Servlet: setting cookies with explicit Domain/Path

A Java server can use the Servlet API to add a Set-Cookie response field. Preference cookie example:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public class CookieWriter {
    public static void saveLocale(HttpServletResponse response) {
        Cookie cookie = new Cookie("locale", "vi");
        cookie.setPath("/");
        cookie.setMaxAge(2592000);
        cookie.setSecure(true);
        // Jakarta Servlet 6.0+ supports generic cookie attributes.
        cookie.setAttribute("SameSite", "Lax");
        response.addCookie(cookie);
    }
}
```

Semantically, the output can be:

```http
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; Secure; SameSite=Lax
```

Shared Domain cookie example (only when the app **genuinely needs it** and is permitted to set that scope):

```java
Cookie locale = new Cookie("locale", "vi");
locale.setDomain("example.com");
locale.setPath("/");
locale.setSecure(true);
response.addCookie(locale);
```

**Never use a shared Domain for a session cookie just because the API has `setDomain(...)`.** That choice affects multiple subdomains and requires a threat model.

### 28.1. Session cookies should be managed by the framework/container

When using `HttpSession`, the container normally manages the session identifier and Set-Cookie. The app should configure Secure/HttpOnly/SameSite/Path/domain properly in the container/framework, rotate the session ID upon authentication, and enforce session lifetimes.

Never manually create a `JSESSIONID` colliding with the container's cookie, and never assume session cookies should have a broad Domain.

### 28.2. Request Cookies do not carry Path/Domain

In Servlet, `request.getCookies()` returns cookie-pairs sent by the client, or `null` if none exist. **Never use request.getCookies() to infer the exact original Domain/Path of a cookie from request headers alone.** Browsers do not send those attributes. If duplicate cookie names arrive, the app must handle them unambiguously, especially for SIDs.

## 29. Troubleshooting common errors with name/value, Domain, and Path

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| Login returns `303` with Set-Cookie, yet GET `/account` lacks SID | Cookie from `/auth/login` omitted Path, default-path is `/auth` | Check Path in jar; configure `Path=/` when needed |
| Cookie from `app.example.com` does not go to `api.example.com` | Host-only cookie | Clarify which host must receive it; do not broaden Domain by default |
| Cookie goes to unexpected subdomains | `Domain=example.com` too broad | Narrow scope/adjust architecture, use host-only |
| Cookie rejects `Domain=unrelated.net` | Does not domain-match issuing host | Use valid domain, do not try to work around |
| Cookie `Domain=com` rejected | Public suffix restriction | Scope only to domains the app is permitted to use |
| `Path=/docs` matches `/docs2` in custom test | Naive startsWith used | Apply proper slash-boundary path-match |
| `Path=/docs/` not sent on `GET /docs` | Trailing slash changes Path | Check URL canonicalization and Path |
| Two cookies with same name sent | Overlapping Domain/Path scopes | Use unique names/scopes, migrate/delete old entry |
| Cookie fails to delete completely | `Max-Age=0` with mismatched Path/Domain | Delete with matching name and scope |
| Cookie `__Host-sid` not stored | Has Domain, lacks Secure, or Path is not `/` | Fix prefix constraints |
| Cookie appears in `document.cookie` despite expecting HttpOnly | Cookie set without HttpOnly | Set attribute from server, check Network |
| Cookie absent from `document.cookie` | HttpOnly is active | Keep HttpOnly; inspect request Cookie |
| Cookie matches host/path yet omitted over HTTP | Has `Secure` | Use HTTPS, never lower security |
| Cross-origin cookie absent on fetch | Credentials mode, SameSite, CORS/privacy | Check browser Network, site/origin |
| CORS works yet still `401` | Wrong cookie scope or invalid session | Check request Cookie and server session |
| `403` despite Cookie present | Insufficient resource permissions | Fix authorization, never tweak Domain to bypass |
| `431` on proxy | Too many/large Cookie headers | Reduce cookie count/size, narrow Path |
| Request on different port still gets cookie | Cookies do not isolate by port | Never use ports as security boundaries |
| CDN serves another user's data | Wrong cache key/policy and authorization | Private/no-store, CDN config, and permissions |
| POST times out, retry creates two orders | SID is not an operation ID | Idempotency key/reconciliation |
| Browser differs from cURL on SameSite | User agent policies differ | Test in real browsers, do not infer from cURL |

### 29.1. Ordered checklist

1. Identify **which URL returned Set-Cookie**: scheme, host, path, redirect chain.
2. Read **each Set-Cookie field separately**: name/value, Domain, Path, Secure, HttpOnly, SameSite, expiry.
3. Determine whether the cookie is stored as **host-only or domain-scoped**.
4. Check if Domain domain-matches the **request host**; any public suffix issues?
5. Check if the stored Path (explicit or default-path) **path-matches** the current URL.
6. Check Secure/HTTPS, SameSite/site context, partition, expiry, and browser privacy policies.
7. If cross-origin JavaScript, check fetch credentials, CORS, and preflight.
8. If redirected, evaluate cookie scope for the **new target URI**, not just the initial URI.
9. Inspect the actual request **Cookie**; remember Path/Domain do not appear there.
10. If cookie names collide, identify overlapping scopes and remove unwanted entries.
11. If Cookie carries an SID yet the server returns `401`, inspect expiry/revocation/session store.
12. If `403`, check permissions/resource ownership instead of tweaking cookies.
13. If stale data or CDN leak occurs, check cache policies, Vary, and authorization/invalidation.
14. Never print/copy real SID values into bug reports; keep only sanitized metadata.

## 30. Self-check questions

**Q1.** Response `Set-Cookie: locale=vi; Domain=example.com; Path=/docs` contains what name, value, and two attributes?

*Answer:* Name `locale`, value `vi`; Domain `example.com` and Path `/docs`. Those attributes tell the user agent where to send the cookie and do not travel back in the Cookie request header.

**Q2.** Does `Cookie: locale=vi` tell the server which Path the cookie was originally set with?

*Answer:* No. Request Cookie only contains name/value pairs; Path/Domain were processed by the browser before sending.

**Q3.** Are `SID` and `sid` necessarily the same cookie name?

*Answer:* No. Cookie names are case-sensitive; never normalize names arbitrarily.

**Q4.** Does `Cookie: role=admin` tell the server the caller is an admin?

*Answer:* No. Client-sent cookie values can be forged; the server must verify identity/authorization.

**Q5.** A response from `app.example.com` sets a cookie without Domain. Will the browser send it to `api.example.com`?

*Answer:* No, under host-only rules, even if the two hosts are same-site.

**Q6.** Does `Domain=example.com` match `a.b.example.com`?

*Answer:* Yes, because the host is a subdomain of example.com per domain-match, assuming other conditions hold.

**Q7.** Does `Domain=example.com` match `notexample.com`?

*Answer:* No; string suffix alone is insufficient—a label/dot boundary is required.

**Q8.** Can a server at `app.example.com` set `Domain=unrelated.net`?

*Answer:* Invalid per domain-matching rules; compliant user agents will reject/ignore it.

**Q9.** Does the dot in `Domain=.example.com` mean subdomains only, excluding the root domain?

*Answer:* No. The leading dot is ignored under RFC 6265; Domain is interpreted like example.com.

**Q10.** Should a cookie `Domain=com` be accepted by browsers for use across all .com domains?

*Answer:* No. Public suffix restrictions prevent such dangerous scopes.

**Q11.** Does `Path=/docs` match `/docs2`?

*Answer:* No. Path-match requires an exact match or proper slash boundary, not merely startsWith.

**Q12.** Are `Path=/docs` and `Path=/docs/` identical on `GET /docs`?

*Answer:* No. `Path=/docs` matches, whereas `Path=/docs/` does not match `/docs`.

**Q13.** A response from `/account/settings` omits Path. What is the typical default-path?

*Answer:* `/account` per the RFC 6265 default-path algorithm.

**Q14.** A response from `/login` omits Path. What is the typical default-path?

*Answer:* `/`, because the request path only has the leading slash.

**Q15.** Is a cookie with `Path=/account` sent to `/account?tab=1`?

*Answer:* Yes, if other conditions hold; the query does not participate in path-match.

**Q16.** Is a host-only cookie for `app.example.com` isolated between ports `443` and `8443`?

*Answer:* No, under cookie Domain/Path scope; ports are not a cookie security boundary.

**Q17.** Can two cookies with the same name but different Paths be sent together in one request?

*Answer:* Yes. The server must not depend on order when selecting cookies, especially for SIDs.

**Q18.** Does setting `Set-Cookie: theme=; Path=/; Max-Age=0` delete a `theme` cookie stored at `Path=/settings`?

*Answer:* Not guaranteed. It must be deleted using a scope matching the stored cookie.

**Q19.** Can `__Host-sid` be sent in Set-Cookie with `Domain=example.com`?

*Answer:* Invalid in prefix-aware browsers; `__Host-` requires Secure, Path=/, and no Domain from a secure origin.

**Q20.** Does a `Secure` cookie mean its value is encrypted on disk?

*Answer:* No. Secure restricts sending over insecure channels; storage requires separate mechanisms.

**Q21.** Does `HttpOnly` stop the browser from sending the cookie on eligible Fetch requests?

*Answer:* No. It mainly prevents JavaScript from reading the cookie via document.cookie.

**Q22.** With `SameSite=Lax`, is the cookie guaranteed absent from all cross-site GETs?

*Answer:* No. Certain cross-site top-level navigations using safe methods can carry Lax cookies.

**Q23.** A frontend app calls a cross-origin API without `credentials: "include"`. If the cookie Domain matches, will the cookie definitely go along?

*Answer:* No. Credentials mode, SameSite, Secure, privacy policies, and other conditions still apply.

**Q24.** Does CORS returning `Access-Control-Allow-Origin: *` let frontend scripts read credentialed responses normally?

*Answer:* No. Credentialed CORS requires a specific origin and matching Access-Control-Allow-Credentials.

**Q25.** If a cookie is present on `GET /account`, can the server skip authorization?

*Answer:* No. The server must verify credentials and resource permissions; a Cookie header does not grant access.

**Q26.** Can a `Set-Cookie` response be processed when the status is `303`?

*Answer:* Yes, if accepted by the user agent. On the new redirected request, cookies are re-selected for the target URI.

**Q27.** Does sending a POST twice with the same Cookie after a timeout guarantee no duplicate order is created?

*Answer:* No. Cookies identify the user/session, not guaranteeing idempotency; operation IDs/idempotency keys/reconciliation per contract are required.

**Q28.** Does HTTP/3 over QUIC change cookie Domain/Path selection?

*Answer:* No. The transport version does not change Cookie/Set-Cookie semantics or cookie scope.

## 31. Key takeaways

**Cookie name/value is data**, while **Domain/Path is scope metadata** used by the user agent when storing and selecting cookies to send. A `Set-Cookie` response can specify name/value along with Domain/Path/Secure/SameSite/...; request `Cookie` sends only matching name/value pairs. **You cannot deduce the exact original Path/Domain of a cookie from the Cookie request header alone.**

When **Domain is omitted**, the cookie is **host-only** and applies strictly to the issuing host; when a **valid Domain is present**, the cookie can apply to that parent domain and matching subdomains on label boundaries. User agents must reject unrelated Domains or public suffixes. **Ports do not partition cookies the way they partition origins.**

`Path=/docs` matches `/docs` and `/docs/guide` yet **does not match `/docs2`**. When Path is omitted, browsers compute default-path from **the request URL that produced Set-Cookie**, not always `/`. Two cookies with the same name but different Domains/Paths can coexist; servers must never rely on Cookie header order. When updating or deleting, match **name + scope** (and partition key if applicable).

**Domain and Path do not replace authorization or create a hard security boundary.** Use tight scope, `Secure`, `HttpOnly`, `SameSite`, and `__Host-`/`__Secure-` prefixes where appropriate; verify SIDs/tokens server-side, rotate/revoke sessions, and defend against CSRF/XSS. For cross-origin frontends and APIs, also account for credentials mode, CORS, and browser privacy policies.

When debugging, trace **Set-Cookie response → cookie jar → Cookie request**, along with URL/method/status, redirects, caching, content negotiation, and transport errors. HTTP/1.1, HTTP/2, and HTTP/3 differ in transport, **yet do not alter cookie naming, values, or Domain/Path scoping rules**.

### Standards and reference materials

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): Set-Cookie/Cookie definitions, name/value, storage, domain-match, path-match, and default-path.
- [RFC 6265 — Section 5.1.3 Domain Matching](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.1.3): domain-matching algorithm.
- [RFC 6265 — Section 5.1.4 Paths and Path-Match](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.1.4): default-path and path-match boundaries.
- [RFC 6265 — Section 5.2.3 Domain Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.3), [Section 5.2.4 Path Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.2.4): processing cookie attributes.
- [RFC 6265 — Section 5.4 Cookie Header](https://www.rfc-editor.org/rfc/rfc6265.html#section-5.4): selecting cookies and avoiding reliance on sending order.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request-response, status, methods, redirects, and headers.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): storing/reusing responses, private/no-store, and Vary.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Domain, Path, Secure, SameSite, prefixes, partitioned cookies.
- [MDN — Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cookie): request Cookie syntax.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS, cookie policies, and forbidden headers.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session IDs, fixation, cookie scope, and session protection.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF and SameSite in cookie-based authentication.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): transport versions sharing the same HTTP header semantics.
