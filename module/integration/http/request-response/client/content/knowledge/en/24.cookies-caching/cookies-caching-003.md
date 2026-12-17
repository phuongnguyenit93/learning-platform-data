# Cookie domain, path, secure scope, and lifetime

## 1. Why does an HTTP client need to understand cookie scope and lifecycle?

An integration service calls two partner APIs: `https://auth.partner.example.invalid/login` to establish a session and `https://api.partner.example.invalid/orders` to fetch orders. The login API returns `Set-Cookie`; subsequent calls may require `Cookie` containing the session token.

In a naive implementation, a developer reads `Set-Cookie` from the first response and attaches the raw string to every subsequent request. That approach can fail at multiple layers:

- A cookie belonging to **one host** gets sent to **another host**, leaking credentials.
- A cookie with `Path=/account` gets sent to `/admin` or an unrelated endpoint.
- A cookie marked `Secure` gets sent over plaintext HTTP.
- An expired or deleted cookie continues to be replayed by the HTTP client.
- Two users/tenants share a JVM-wide cookie jar and accidentally use each other's sessions.
- An interceptor confuses response `Set-Cookie` with request `Cookie`, putting `HttpOnly; Path=/` into the request.
- Caching or retries retain stale session state even after the server rotated the token.

Cookies are an **HTTP state management** mechanism: the server issues storage instructions via `Set-Cookie`, and the user agent or HTTP client chooses to accept/store them and attach valid `name=value` pairs in `Cookie` on subsequent requests. Domain/path/secure/expiry scope determines **when a cookie is eligible to be sent**, though it does not determine full business permissions by itself.

This lesson belongs to the **Cookies and Caching** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Within the module's scope, we build reliable HTTP clients for service integration: URIs, headers, methods and responses, authentication, timeouts, retries, pooling, observability, and testing abnormal network scenarios. This lesson focuses on **Domain, Path, Secure scope, and cookie lifetime**, using JDK HttpClient, Spring RestClient/WebClient, and Apache HttpClient 5 examples. Caching is included to clearly distinguish **cookie state** from **HTTP representation caches**, rather than turning this lesson into a standalone caching chapter.

### Learning outcomes

After studying this lesson, you will be able to:

1. Distinguish the `Set-Cookie` response header, `Cookie` request header, cookie jars, and HTTP caches.
2. Explain host-only cookies, `Domain` cookies, subdomain matching, public suffixes, and cross-origin cookie-sharing risks.
3. Compute `default-path` and evaluate `path-match`, including paths that differ only by string prefix.
4. Understand `Secure`, `HttpOnly`, `SameSite`, `__Host-`, `__Secure-`, `Partitioned`, and their limitations.
5. Handle `Max-Age`, `Expires`, session cookies, expiry, deletion, and tokens revoked server-side before expiration.
6. Configure JDK `CookieManager` per identity, Apache `CookieStore`, and explicit cookie APIs on RestClient/WebClient.
7. Prevent cookie leakage via redirects, proxies, default cookies, cross-tenant jars, and unsafe logging.
8. Write tests verifying scope, expiry, deletion, host/path matching, and differences between browsers and Java HTTP clients.

**Target versions:** Java 17; Spring Framework 6.2+ / Spring Boot 3.x; Apache HttpClient 5.x. `RestClient.cookie(...)` was introduced in Spring Framework 6.2; if your project uses 6.1, use compatible headers/transport APIs. Actual cookie behavior depends on the HTTP client backend, cookie policy, and version; **never assume Java automatically follows all modern browser defaults**.

**Normative sources:** RFC 6265 (HTTP State Management Mechanism) remains the foundational RFC; `draft-ietf-httpbis-rfc6265bis` updates modern rules and was an Internet-Draft at the time this document was written. For `SameSite`, cookie name prefixes, and partitioning, also verify current browser documentation and actual implementation behavior.

## 2. Cookie lifecycle on an HTTP connection

```mermaid
sequenceDiagram
    participant App as Business client
    participant Jar as Cookie jar / policy
    participant AS as Auth API
    participant RS as Protected API
    App->>AS: POST /session/login (credentials)
    AS-->>App: 200 + Set-Cookie: SID=abc; Path=/; Secure; HttpOnly; Max-Age=900
    App->>Jar: Parse + validate + store cookie
    App->>Jar: Query cookies for next URI
    Jar-->>App: SID=abc if host/path/Secure/expiry allow
    App->>RS: GET /orders + Cookie: SID=abc
    RS-->>App: 200 JSON or 401
    Note over App,Jar: Expiry/logout may invalidate stored cookie
```

The diagram only illustrates the **logical lifecycle**; `Set-Cookie` is emitted by the server and handled by the cookie jar via HTTP client APIs. If the two APIs live on **different hosts**, a host-only cookie set by `auth.partner.example.invalid` **is not automatically sent** to `api.partner.example.invalid`. To span both hosts, you need an explicit Domain-sharing contract, or **authenticate/authorize each API separately**; never widen cookie scope on your own.

### 2.1. Cookies are not bound to a TCP socket

Cookies operate at the HTTP **request/response** layer, not the TLS session or connection layer. A client can:

- Send the same cookie across multiple requests on one HTTP/1.1 keep-alive connection.
- Send cookies across multiple HTTP/2 streams on the same connection.
- Use different cookies per user over the same connection pool if request contexts/stores are properly isolated.
- Withhold a cookie even when reusing an existing TLS connection if path/expiry/policy do not match.

**Conclusion:** a cookie jar is **client/identity-level state**, while a connection pool is a **network resource**. They do not substitute for each other. Never use "a single pool" as proof that cookies are isolated between user A and user B.

## 3. Set-Cookie vs. Cookie syntax

Responses use `Set-Cookie`, typically one header per cookie:

```http
HTTP/1.1 200 OK
Set-Cookie: SID=abc123; Path=/api; Secure; HttpOnly; SameSite=Lax; Max-Age=900
Set-Cookie: LANG=vi; Path=/; Secure; Max-Age=2592000
Content-Type: application/json
```

Subsequent requests use `Cookie` containing only name/value pairs, without repeating attributes:

```http
GET /api/orders HTTP/1.1
Host: api.partner.example.invalid
Cookie: SID=abc123; LANG=vi
Accept: application/json
```

| Header | Sender | Content | Function |
|---|---|---|---|
| `Set-Cookie` | HTTP server -> client | `name=value` and attributes like Domain/Path/Secure/Max-Age | Instructs client to create/update/delete a cookie |
| `Cookie` | HTTP client -> server | Effective `name=value` cookie-pairs | Sends back state matching the request |
| `Cache-Control` | Request or response | Cache directives like `no-store`/`private` | Controls representation caching; not a cookie jar |

**Never** copy the raw `Set-Cookie` value into the request `Cookie`:

```text
WRONG request:
Cookie: SID=abc123; Path=/api; Secure; HttpOnly; Max-Age=900

CORRECT request:
Cookie: SID=abc123
```

The receiver may interpret tokens like `Path`/`Max-Age` in the wrong example as **other cookie names**, causing failures or unexpected state exposure.

### 3.1. Multiple Set-Cookie headers are not a comma-separated list

Separate `Set-Cookie` lines must remain separate. `Expires` contains a comma inside the HTTP-date, so **never** join multiple Set-Cookie headers with commas and split on `,`:

```http
Set-Cookie: A=one; Path=/; HttpOnly
Set-Cookie: B=two; Expires=Wed, 21 Oct 2015 07:28:00 GMT; Path=/
```

A generic `getFirst(...)` HTTP call can drop the second line. Use JDK's `headers.allValues("Set-Cookie")`, `HttpHeaders.get(HttpHeaders.SET_COOKIE)`, and appropriate parser/response-cookie APIs.

### 3.2. Attributes do not appear in the request Cookie

The request Cookie normally lacks `Domain`, `Path`, `Secure`, and `Expires`. Those values live **in the cookie jar**. Looking solely at `Cookie: SID=abc` on the server, you cannot tell which Path the original cookie was set on or whether it was host-only or a domain cookie; the server must treat the Cookie header as **client-controlled data** and always validate session/authorization in the backend.

### 3.3. Cookie values are sensitive data

A cookie carrying a session ID is a **bearer credential**. Anyone holding the cookie may act with the session owner's privileges unless the server enforces extra bindings. Never log raw `Cookie`/`Set-Cookie`, and never place them in URL queries, exceptions, metric labels, trace headers, or debug console output.

## 4. Domain: host-only cookies and domain cookies

`Domain` answers the question: **to which hostnames may the cookie be sent?**

Suppose the response comes from:

```text
https://api.partner.example.invalid/session
```

### 4.1. No Domain: host-only

```http
Set-Cookie: SID=hostOnly; Path=/; Secure; HttpOnly
```

The client binds the cookie to the **exact host** `api.partner.example.invalid`, and does not automatically send it to `auth.partner.example.invalid`, `cdn.partner.example.invalid`, or `partner.example.invalid`. Host-only cookies are usually the safer choice when only one hostname needs the session.

### 4.2. With Domain: host and subdomains

```http
Set-Cookie: SID=shared; Domain=partner.example.invalid; Path=/; Secure; HttpOnly
```

If received from `api.partner.example.invalid`, `Domain` is a valid parent domain. The cookie may be sent to:

- `partner.example.invalid`.
- `api.partner.example.invalid`.
- `auth.partner.example.invalid`.
- `foo.bar.partner.example.invalid`.

This **widens the risk surface**: every matching subdomain can receive the cookie on qualifying requests, and a weaker subdomain can compromise cookie scope if cookie names/attributes are poorly designed.

**If an API does not need subdomain sharing, omit `Domain`** instead of setting `Domain=partner.example.invalid` out of habit.

### 4.3. Domain=current host still differs from host-only

Distinguish:

```http
Set-Cookie: A=1; Path=/
Set-Cookie: B=2; Domain=api.partner.example.invalid; Path=/
```

Host-only `A` binds strictly to `api.partner.example.invalid`. `B` specifies `Domain=current host`, making it a **domain cookie** that under the RFC model also matches subdomains of `api.partner.example.invalid`. The two cookies do not share the same security scope even though B's Domain string matches the setting hostname.

### 4.4. Leading dot in Domain is no longer a security flag

`Domain=.partner.example.invalid` and `Domain=partner.example.invalid` are equivalent in modern browser behavior; the leading dot is ignored. Do not rely on a leading `.` to toggle subdomain sharing.

### 4.5. Domain cannot point to an unrelated domain

If `api.partner.example.invalid` sends:

```http
Set-Cookie: SID=wrong; Domain=attacker.example.invalid; Path=/
```

A compliant user agent must **reject** it because the domain is neither the exact host nor a valid parent domain. Similarly, a hostname cannot set cookies for `com`, `co.uk`, or other **public suffixes** under browser policies. Do not expect a legacy Java cookie library to enforce full public-suffix protections like modern browsers; verify your actual implementation.

### 4.6. Domain does not include port

Cookie scope does not include the TCP port. For example, `https://api.partner.example.invalid:443` and `https://api.partner.example.invalid:8443` can receive the **same cookie** if hostname/path/Secure/expiry match. Thus cookies are **not equivalent to web origins** (an origin comprises scheme, host, and port).

A management API running on port 8443 on the same host can receive cookies meant for the port 443 API. Do not use `Path` or `Secure` to compensate for lack of port isolation: use separate hostnames, separate auth tokens, backend permissions, and network controls.

## 5. Domain matching: illustrative scenarios

Cookie set from `https://api.partner.example.invalid/login`, assuming `Path=/`, `Secure`, unexpired, and ignoring SameSite:

| Set-Cookie Domain | Request hostname | Send cookie? | Why |
|---|---|---|---|
| Omitted | `api.partner.example.invalid` | Yes | Host-only exact match |
| Omitted | `auth.partner.example.invalid` | No | Sibling subdomain |
| Omitted | `v2.api.partner.example.invalid` | No | Host-only does not cover subdomains |
| `partner.example.invalid` | `api.partner.example.invalid` | Yes | Domain suffix with label boundary |
| `partner.example.invalid` | `auth.partner.example.invalid` | Yes | Same parent domain |
| `partner.example.invalid` | `partner.example.invalid` | Yes | Exact domain match |
| `partner.example.invalid` | `notpartner.example.invalid` | No | Fails label boundary |
| `api.partner.example.invalid` | `v2.api.partner.example.invalid` | Yes | Domain cookie of current host covers subdomains |
| `other.example.invalid` | Any request | No | Rejected upon being set by the API host |
| `invalid`/public suffix per deployment | Any request | No per browser-style public-suffix policy | Cannot be set for arbitrary suffixes |

### 5.1. Suffix matching requires a label boundary

Anti-pattern:

```java
// Never use this check as a cookie domain filter:
if (candidateHost.endsWith("partner.example.invalid")) {
    // ... would also accept notpartner.example.invalid
}
```

When checking host/domain by policy, require **exact equality** or a dot-separated suffix:

```java
static boolean domainMatches(
        String host, String domain) {
    return host.equals(domain)
        || host.endsWith("." + domain);
}
```

This method only illustrates **suffix matching for validated canonical ASCII hostnames**, **not** a production cookie engine: it omits IDNA, leading dots, PSL, IP literals, host-only flags, parsing, and security policies. Never grant authentication based solely on this helper.

### 5.2. Canonical hostnames/IDN

Unicode hostnames, uppercase characters, trailing dots, and dot variants must be normalized consistently across the URI parser, DNS resolver, and cookie store. In browsers, IDNA/punycode, PSL, and site computation interact with cookie rules. In backends, **explicitly allowlist canonicalized partner hostnames** rather than trusting arbitrary Set-Cookie Domains emitted by untrusted servers.

### 5.3. IP literals and localhost are not arbitrarily shareable domains

`127.0.0.1`, `[::1]`, or public IP literals lack DNS parent/subdomain structure like `api.example.com`. Never design `Domain` to share cookies across IP ranges. In production, use verified HTTPS DNS hostnames; browser localhost exceptions for local development should not be assumed to apply to server-side HTTP libraries.

## 6. Path: which paths receive the cookie?

`Path` determines sending scope by **request path**, rather than authorizing access to the resource.

Example:

```http
Set-Cookie: SESSION=abc; Path=/api/v1; Secure; HttpOnly
```

Under RFC rules, this cookie is eligible to be sent to:

- `/api/v1` — exact match.
- `/api/v1/orders` — starts with the cookie Path and the next character is `/`.
- `/api/v1/orders/42` — same path branch.

It does **not** match:

- `/api/v10` — `/api/v1` is only a character prefix, followed by `0`.
- `/api/v1beta` — `/api/v1` is followed by `b`, not `/`.
- `/api/v2` or `/` — outside the path.

### 6.1. Path matching per RFC

Given cookie-path `C` and request-path `R`, path-match holds when:

1. `R` and `C` are identical; or
2. `C` is a prefix of `R` and the last character of `C` is `/`; or
3. `C` is a prefix of `R` and the character immediately following `C` in `R` is `/`.

| Cookie `Path` | Request path | Match? |
|---|---|---|
| `/api` | `/api` | Yes |
| `/api` | `/api/orders` | Yes |
| `/api` | `/apis` | No |
| `/api` | `/api-v2` | No |
| `/api/` | `/api/orders` | Yes |
| `/api/` | `/api` | No |
| `/` | `/anything` | Yes |
| `/orders` | `/orders/42` | Yes |
| `/orders` | `/orders42` | No |

### 6.2. Java helper for learning path-match

```java
static boolean pathMatches(
        String cookiePath, String requestPath) {

    if (requestPath.equals(cookiePath)) {
        return true;
    }

    if (!requestPath.startsWith(cookiePath)) {
        return false;
    }

    if (cookiePath.endsWith("/")) {
        return true;
    }

    return requestPath.length() > cookiePath.length()
        && requestPath.charAt(cookiePath.length()) == '/';
}
```

The helper assumes a valid cookie path already normalized by the cookie parser and a suitable request path. It is **not** a full RFC parser and does not handle percent-encoding, Unicode normalization, or paths after proxy rewrites. Use a cookie library or browser tests for security-critical behavior.

### 6.3. Path is not a security boundary

A cookie with `Path=/api/private` does not stop JavaScript on the same host or another application on a different path from issuing HTTP requests to `/api/private`; the browser can attach the cookie to those requests. Another server/app on the same host can also set a cookie with the same name and a different Path.

**Never** enforce tenant/user authorization based on cookie Path. Separate identities, enforce backend authorization, maintain host boundaries, apply HttpOnly/SameSite/CSRF protections, and perform server-side session checks.

## 7. When Path is omitted, how is default-path chosen?

Omitting `Path` **does not mean Path=/**. According to the RFC 6265 algorithm:

1. If the request path is empty or its first character is not `/`, the default is `/`.
2. If the request path contains at most one `/`, the default is `/`.
3. If it contains multiple `/` characters, the default is the substring from the start up to **just before the final `/`**.

| URL receiving Set-Cookie | Default cookie Path |
|---|---|
| `https://api.partner.example.invalid` | `/` |
| `https://api.partner.example.invalid/login` | `/` |
| `https://api.partner.example.invalid/user/login` | `/user` |
| `https://api.partner.example.invalid/docs/Web/HTTP/index.html` | `/docs/Web/HTTP` |
| `https://api.partner.example.invalid/account/` | `/account` |
| `https://api.partner.example.invalid/a/b/c` | `/a/b` |

Example:

```http
POST /account/session HTTP/1.1
Host: api.partner.example.invalid

HTTP/1.1 200 OK
Set-Cookie: SID=abc; Secure; HttpOnly
```

This cookie gets a default `Path=/account`, so it will **not** automatically be sent to `GET /orders`. If the intent is a host-wide session, the server should set `Path=/` **explicitly**.

### 7.1. Invalid Path can also fall back to default-path

A `Path` not starting with `/` is generally not treated as a valid path, and user agents fall back to default-path per cookie parsing rules. Do not rely on `Path=account` without a leading slash to restrict a session; verify with actual parsed Cookie objects/tests.

### 7.2. Reverse proxies and context paths

If the public URL is `/gateway/api/login` while the backend application sees `/api/login` after rewriting, the server must emit a cookie Path **compatible with the URL the client actually calls**. The cookie jar matches against the **client-side request URL**, not the internal path behind the reverse proxy.

A cookie setting `Path=/api` may not appear on requests to `/gateway/api/orders`, causing repeated 401s even while the token/cookie is valid.

## 8. Secure: send cookies only over channels deemed secure

`Secure` is a flag **restricting cookie transmission over insecure transports**, normally HTTPS only:

```http
Set-Cookie: SID=abc; Path=/; Secure; HttpOnly; Max-Age=900
```

| Request URL | `Secure` cookie? | Can it be sent? |
|---|---|---|
| `https://api.partner.example.invalid/orders` | Yes | Yes if host/path/expiry match |
| `http://api.partner.example.invalid/orders` | Yes | No under standard secure-cookie policy |
| `https://api.partner.example.invalid/orders` | No | Possible, but sensitive cookies risk exposure over plain HTTP |
| `http://localhost/...` | Yes | Some browsers have localhost exceptions; do not assume for Java clients |

**Secure does not mean HttpOnly.** A Secure cookie can still be accessed via `document.cookie` if it lacks HttpOnly and scripts are allowed to run. Secure also does not encrypt cookies stored on disk/in cache or protect against malicious code in-process.

### 8.1. HTTPS is necessary, not sufficient

The client must also:

- Verify the certificate trust path and **TLS hostname**.
- Never use trust-all or `NoopHostnameVerifier`.
- Never follow an HTTPS -> HTTP redirect carrying cookies/Authorization.
- Never set defaultCookie on a client capable of calling arbitrary hosts.
- Restrict proxy TLS termination if trust boundaries are unapproved.
- Never log request Cookie/response Set-Cookie.
- Prevent host A's cookies from reaching host B, even if both use HTTPS.

### 8.2. Secure cookies and hostnames on different ports

`Secure` checks transport security, not port `443`. An HTTPS endpoint on `:8443` can still receive the cookie because port is not part of cookie Domain/Path scope. Use separate hostnames when you need to isolate admin/caller contexts.

### 8.3. Never manually copy Secure cookies onto HTTP requests

`RestClient.cookie("SID", value)` or `WebClient.cookie("SID", value)` **obeys code instructions**. If an adapter pulls a cookie value from a store and attaches it to an HTTP URI, it can **bypass Secure/path/expiry** because your code explicitly chose to send it; `.cookie` is not a browser cookie policy engine.

You must validate the destination URL/scheme/host and cookie metadata before manually attaching. Prefer a tested cookie jar/policy, or **avoid cookie auth** when the upstream offers token/OAuth alternatives.

## 9. HttpOnly, SameSite, and security prefixes

Beyond the four primary attributes of this lesson, you will commonly see:

| Attribute | Role | What it does **not** do |
|---|---|---|
| `HttpOnly` | Prevents JavaScript `document.cookie` from reading the cookie in browsers | Does not stop browsers from sending cookies on `fetch`/XHR; Java server processes can still access cookie data |
| `SameSite=Strict` | Reduces cookie sending in cross-site contexts | Does not replace CSRF tokens/Origin checks when required |
| `SameSite=Lax` | Allows some top-level navigations while restricting many cross-site requests | Not guaranteed to be enforced by Java HTTP clients |
| `SameSite=None; Secure` | Allows cross-site cookies per browser rules (if supported/permitted by third-party policy) | Does not bypass browser third-party cookie blocking |
| `__Secure-` prefix | Compliant browsers require Secure and a secure origin when set | Does not enforce host-only domain/path |
| `__Host-` prefix | Compliant browsers require Secure, **no Domain**, **Path=/** | Does not replace auth/CSRF prevention |
| `__Http-` prefix | Compliant browsers require Secure + HttpOnly | Does not protect custom Java clients ignoring prefix rules |
| `Partitioned` | Partitioned cookie storage in supporting browsers (CHIPS), requires Secure | Server-side HTTP clients do not support partition keys by default |

### 9.1. SameSite is a browser context, not just a target URL

Browsers evaluate requests based on the **top-level browsing context's site**, request origin, navigation/method type, and schemeful same-site computation. A Java background worker has no browser-style top-level browsing context, so `java.net.CookieManager` or Apache CookieStore **does not necessarily enforce modern SameSite policies**.

Never conclude "server-side RestClient did not send the cookie because of SameSite=Strict" when calling `.cookie(...)` directly. To verify CSRF protections, test with a **real browser or browser automation** matching policy, not just a JDK cookie jar.

### 9.2. Example of a host-only `__Host-` cookie

```http
Set-Cookie: __Host-SESSION=abc; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=900
```

`__Host-` requires **no `Domain`**, `Path=/`, and `Secure` over a secure origin in supporting browsers. It is ideal for host-wide sessions that do not need subdomains. A proper cookie prefix **does not prevent** server-side session compromise if the app suffers from unmitigated XSS, session fixation, or missing authorization.

### 9.3. Prefixes are not enforced by the name alone

If a Java backend sets `__Host-SESSION` alongside `Domain=partner.example.invalid`, supporting browsers will reject the cookie. A custom Java jar or unit test unaware of prefixes might save it anyway. **Never** treat "cookie name starts with `__Host-`" as proof of security unless the client/parser actually enforces those constraints.

## 10. Max-Age, Expires, and session cookies

`Max-Age` (seconds) and `Expires` (HTTP-date) control **cookie lifetime on the user agent**, not the maximum duration the server must continue accepting the session ID.

### 10.1. Max-Age is a duration

```http
Set-Cookie: SID=abc; Path=/; Secure; HttpOnly; Max-Age=900
```

A cookie with `Max-Age=900` is eligible to live up to roughly **15 minutes** from receipt per client policy. It may be removed earlier due to eviction, privacy policies, or store resets.

- `Max-Age=3600`: relative duration of 1 hour.
- `Max-Age=0`: expires immediately, typically used to **delete a cookie**.
- `Max-Age=-1` or any valid negative value: deletes immediately per cookie semantics.
- Invalid `Max-Age`: parsing/precedence depends on implementation/spec; **never default it to infinite**.

### 10.2. Expires is an absolute timestamp

```http
Set-Cookie: SID=abc; Expires=Wed, 21 Oct 2015 07:28:00 GMT; Path=/
```

The 2015 date is in the past, illustrating an **expired** cookie. HTTP-dates must follow proper format/weekday syntax; server clocks may drift from clients. Some browsers adjust for clock skew using the `Date` response header, though not all Java libraries behave identically.

### 10.3. When both are present: Max-Age takes precedence

```http
Set-Cookie: SID=abc; Max-Age=900; Expires=Wed, 21 Oct 2015 07:28:00 GMT; Path=/; Secure
```

Under RFC 6265 and modern browser rules, `Max-Age=900` **takes precedence**; a past `Expires` does not win when `Max-Age` is valid. Use Max-Age as the server's source of truth for TTL whenever possible, adding Expires only for legacy client compatibility.

### 10.4. Without Max-Age and Expires: session cookies

```http
Set-Cookie: SID=abc; Path=/; Secure; HttpOnly
```

This is a **session cookie**. Browsers may delete it when the session ends; however, many browsers feature session restore, preserving session cookies across browser close/reopen depending on user settings. JDK/Apache in-memory cookie jars may lose state when the JVM/client is destroyed; persistent CookieStores depend on application design.

Never build security policies assuming "closing the tab deletes the cookie" or "restarting the JVM definitely logs out all users." The server needs independent session ID TTL/revocation/rotation.

### 10.5. Cookies can be evicted before expiration

The RFC permits user agents to evict cookies early due to count limits, size caps, memory pressure, or privacy policies. `Expires`/`Max-Age` only states the **maximum time the user agent intends to retain it**, not a guarantee the cookie will survive that long.

## 11. Deleting cookies with exact scope: name, Domain, and Path

To delete a cookie in a browser, the server generally sends the same name and **matching Domain/Path** as the stored cookie, with `Max-Age=0`:

```http
Set-Cookie: SID=; Path=/api; Secure; HttpOnly; Max-Age=0
```

If the original cookie was set with `Path=/api` yet logout returns `Path=/`, the browser may delete **a different entry**. Requests to `/api/orders` may continue sending the old SID.

Example for a host-only session cookie:

```http
Set-Cookie: __Host-SESSION=; Path=/; Secure; HttpOnly; Max-Age=0
```

For a domain cookie, delete using the corresponding domain scope per policy:

```http
Set-Cookie: SESSION=; Domain=partner.example.invalid; Path=/; Secure; Max-Age=0
```

Do not arbitrarily alter Domain/Path values between creation and deletion. In modern cookie stores, partition keys and additional constraints also affect identity/expiry behavior. The application needs **server-side invalidation** of the session token on logout/revocation; sending an expired cookie is insufficient if the token was copied to another client.

### 11.1. Multiple cookies with the same name and different Paths

Suppose the jar holds:

```text
SID=one; Path=/
SID=two; Path=/api
```

A request to `/api/orders` can send both:

```http
Cookie: SID=two; SID=one
```

Ordering longer Paths first is recommended for user agents, yet **servers must not rely on ordering** for authorization. HTTP frameworks that flatten the Cookie header into a `Map<String,String>` might retain only one value; it is best to avoid reusing the same cookie name across multiple Paths when identity/security semantics differ.

### 11.2. Max-Age=0 does not magically erase server sessions

If you only send `Max-Age=0` without revoking the session in the backend, an attacker with a copied cookie can keep using it until the server-side timeout. Secure logout requires at least **revoking/invalidating the server session** and expiring the cookie in the exact scope.

## 12. Combined scenario: Domain × Path × Secure × Expiry

Server `api.partner.example.invalid` returns:

```http
Set-Cookie: SID=abc; Domain=partner.example.invalid; Path=/api; Secure; HttpOnly; Max-Age=600
```

Assuming the cookie was accepted, is unexpired, and has no extra browser SameSite/partition restrictions:

| Request | Sent? | Explanation |
|---|---|---|
| `https://api.partner.example.invalid/api/orders` | Yes | Domain, Path, Secure, and expiry all match |
| `https://auth.partner.example.invalid/api/profile` | Yes | Subdomain covered by Domain |
| `https://partner.example.invalid/api` | Yes | Exact domain + path |
| `https://api.partner.example.invalid/apis` | No | `/api` does not path-match `/apis` |
| `https://api.partner.example.invalid/account` | No | Wrong Path |
| `http://api.partner.example.invalid/api` | No | `Secure` requires a connection deemed secure |
| `https://other.example.invalid/api` | No | Host outside Domain |
| `https://api.partner.example.invalid:8443/api` | Possible | Port is not part of cookie scope; HTTPS is valid |
| Same request after Max-Age elapses | No | Cookie expired; jar must evict/withhold |

Conceptual decision model:

\[
\operatorname{SendCookie}(c, r) =
\operatorname{DomainMatch}(c,r)
\land \operatorname{PathMatch}(c,r)
\land \operatorname{SecureTransport}(c,r)
\land \neg\operatorname{Expired}(c)
\land \operatorname{OtherPolicy}(c,r)
\]

`OtherPolicy` covers HttpOnly context, SameSite/partitioning in browsers, acceptance/eviction policies, and client-specific constraints. **Never** hand-roll a production cookie engine from this formula alone: there are still parsers, public suffixes, storage keys, prefixed cookies, IDNA, duplicates, quotas, and browser-specific behaviors.

## 13. Not every Java HTTP client is a browser cookie jar

HTTP libraries may provide:

1. **Request cookie API**: code adds `Cookie` for a single request, e.g., `.cookie("SID", value)`.
2. **Cookie parser**: parses `Set-Cookie` into name, Domain, Path, Max-Age, and Secure fields.
3. **Cookie store/jar**: stores multiple cookies with attributes and decides which cookies to send per URL.
4. **Cookie accept/send policy**: rejects invalid Domains, invalid URLs, expired/unsecure cookies, redirects; may add PSL/SameSite depending on implementation.
5. **Session ownership**: application design decides whether the store belongs to a machine client, user, tenant, or logical operation.

Having `.cookie(...)` does not guarantee **auto-persistence** or **browser-compatible policy**. Conversely, if a library includes a cookie jar, using a singleton jar across all users can mix sessions even if individual request calls appear independent.

| HTTP client | API/capability | What to verify |
|---|---|---|
| JDK `java.net.http.HttpClient` | `Builder.cookieHandler(CookieHandler)`; `java.net.CookieManager` | Only has a jar when configured; policy does not necessarily match modern browsers |
| Spring `RestClient` | `cookie`/`cookies` since Framework 6.2, `defaultCookie` | Explicit cookie attachment; automatic jar depends on backend transport |
| Spring `WebClient` | `cookie`/`cookies`, `defaultCookie`; response `cookies()` | Do not treat every WebClient as a browser session store |
| Apache HttpClient 5 | `CookieStore`, `HttpClientContext`, cookie specs | Must scope store by identity, avoiding shared default stores |
| OkHttp | `CookieJar`, `NO_COOKIES` | Application-supplied jar; third-party jars have their own rules |
| Browser | Cookie jar bound to browser profile/site/partition | SameSite, PSL, prefixes, privacy policies |
| Service mesh/proxy | May add/cache/forward headers per config | Not the application's cookie policy engine |

### 13.1. Every cookie jar must have an owner

For instance, a job that always logs in with a **single machine service account** can use a cookie jar dedicated to that partner/service identity. A multi-tenant gateway where each request represents a different user **must not** use a process-wide cookie jar if login responses contain user-bound sessions.

**Do not** confuse connection pooling with cookie-session pooling. Reusing TCP/TLS connections is a network optimization, whereas sharing a CookieStore across users alters the credential boundary.

### 13.2. Why not use a global defaultCookie for user sessions?

`RestClient.Builder.defaultCookie("SID", userSid)` or `WebClient.Builder.defaultCookie("SID", userSid)` attaches SID to **every request using that client**. A singleton bean can process thousands of users; a default user SID turns into credential leakage.

Use `defaultCookie` only for **non-sensitive, genuinely shared** values on a narrowly scoped client, or for a machine session with a fixed identity and well-defined destination. It is usually safer to attach cookies per request, pulling values from a partitioned store.

## 14. JDK HttpClient: attaching CookieManager to a client instance

Java 17 provides `java.net.CookieManager`, `CookiePolicy`, and `CookieStore`. `java.net.http.HttpClient.Builder.cookieHandler` lets you attach the handler to that specific HttpClient.

```java
CookieManager partnerCookies = new CookieManager(
    null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

HttpClient partnerHttp = HttpClient.newBuilder()
    .cookieHandler(partnerCookies)
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

URI loginUri = URI.create(
    "https://api.partner.example.invalid/session/login");

HttpRequest login = HttpRequest.newBuilder(loginUri)
    .header("Content-Type", "application/json")
    .timeout(Duration.ofSeconds(5))
    .POST(HttpRequest.BodyPublishers.ofString(
        loginJsonFromTrustedCredentialSource))
    .build();

HttpResponse<Void> loginResponse = partnerHttp.send(
    login, HttpResponse.BodyHandlers.discarding());

if (loginResponse.statusCode() != 200) {
    throw new IOException(
        "Partner login failed: " +
        loginResponse.statusCode());
}
```

`loginJsonFromTrustedCredentialSource` is request JSON built from protected credentials; never hard-code secrets, and never log passwords/Set-Cookie. When the server returns a valid cookie, `CookieManager` can accept it into the store. The next call uses the **same HttpClient**:

```java
HttpRequest orders = HttpRequest.newBuilder(
        URI.create(
            "https://api.partner.example.invalid/api/orders"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

HttpResponse<String> orderResponse =
    partnerHttp.send(
        orders, HttpResponse.BodyHandlers.ofString());
```

No manual `.header("Cookie", ...)` is needed when the cookie handler manages the session. However, verify in real tests that cookie Path/Domain match `/api/orders`; a host-only cookie from `auth.partner.example.invalid` **will not** be sent to `api.partner.example.invalid`.

### 14.1. What is CookiePolicy.ACCEPT_ORIGINAL_SERVER?

Java's `CookieManager` defaults to `CookiePolicy.ACCEPT_ORIGINAL_SERVER`, applying an acceptance policy binding cookies to the original server per `java.net` semantics. Other options:

- `ACCEPT_NONE`: rejects all cookies.
- `ACCEPT_ALL`: overly permissive acceptance; unsuitable for untrusted destinations.
- Custom `CookiePolicy`: evaluates `shouldAccept(URI, HttpCookie)` per custom policy.

JDK's `CookieManager` and `HttpCookie` have a long legacy supporting older RFCs and are **not a complete modern browser**: do not assume they enforce all public-suffix, SameSite, Partitioned, prefix, and third-party cookie rules. For security-sensitive or attacker-controlled URLs, combine a **fixed-host/URL allowlist** and verify the library directly.

### 14.2. Never use CookieHandler.setDefault in multi-identity applications

`CookieHandler.setDefault(...)` is a **system-wide** setting affecting legacy URL protocol handlers. With `java.net.http.HttpClient`, use `Builder.cookieHandler(...)` to attach jars explicitly. A global handler inside the JVM can affect other HTTP stacks and complicate auditing credential boundaries.

### 14.3. Session destruction and store cleanup

`CookieStore` provides `remove`, `removeAll`, `getURIs`, and `getCookies`. Call `removeAll` only when the store genuinely belongs to **one session/identity**; if a jar is shared across tenants, clearing everything causes errors without **fixing cross-tenant leakage**.

On logout, revoke the session on the server while clearing the right scope in the local cookie jar. With in-memory stores, process restarts normally lose state; custom persistence requires encryption, retention, and expiry/eviction handling.

### 14.4. Default CookieManager does not replace response verification

`CookieHandler` decides whether to store/send cookies; it does not guarantee `200 OK` means login succeeded. An endpoint may return JSON `{"status":"mfa_required"}`, `202`, or 401/403; the application must still decode status/business responses and drive a secure login state machine.

## 15. Java HttpCookie: inspect metadata without printing values

`java.net.HttpCookie` exposes APIs such as:

```java
for (HttpCookie cookie :
        partnerCookies.getCookieStore().getCookies()) {

    // Illustrative introspection in tests only.
    String name = cookie.getName();
    String domain = cookie.getDomain();
    String path = cookie.getPath();
    boolean secure = cookie.getSecure();
    boolean httpOnly = cookie.isHttpOnly();
    long maxAgeSeconds = cookie.getMaxAge();
    boolean expired = cookie.hasExpired();

    // Never log cookie.getValue(), even in debug.
}
```

**Never** dump `partnerCookies.getCookieStore().getCookies()` to JSON, logs, or metrics. `HttpCookie.toString()` can include the value and leak the session. For production metrics, count only valid/expired cookies by allowlisted categories, never recording arbitrary Internet-supplied raw names/domains as labels.

### 15.1. HttpCookie's Max-Age is not remaining business TTL

`getMaxAge()` is cookie metadata; it does not equal total server session TTL or remaining lifetime from now across all implementations. `hasExpired()` depends on creation/store timestamps; if building your own cache, use a testable clock abstraction with explicit start times and expiry instants.

Never add `getMaxAge()` after every request so a cookie lives forever. `Max-Age` counts from when the cookie was received, **never renewing on send** unless the server issues a valid new `Set-Cookie`.

## 16. Spring RestClient: sending cookies intentionally

Since Spring Framework **6.2**, `RestClient.RequestHeadersSpec` provides:

- `cookie(String name, String value)`.
- `cookies(Consumer<MultiValueMap<String,String>>)`.

Example using a fixed client for a partner API:

```java
RestClient partner = RestClient.builder()
    .baseUrl("https://api.partner.example.invalid")
    .build();

// sessionId comes from the store of the exact tenant/user,
// already checked for expiry, Domain/Path/Secure, and server session.
OrderDto result = partner.get()
    .uri("/api/orders/{id}", orderId)
    .cookie("SID", sessionId)
    .retrieve()
    .body(OrderDto.class);
```

`OrderDto` and `orderId` are business adapter data; `sessionId` must never come from a global mutable variable. The snippet shows **attaching a cookie per request**, **not** a parser/automatic jar. `.cookie(...)` does not save `Set-Cookie`, does not block expired sessions automatically, and does not check whether user A is using user B's SID.

### 16.1. Spring 6.1 and version differences

If your project uses Spring Framework 6.1, `RestClient.cookie(...)` does not exist in the 6.1 API. Use `.header(HttpHeaders.COOKIE, safeCookieHeader)` from a strictly validated adapter or configure the backend request factory with policy-compliant cookie management. Never copy a 6.2 snippet into 6.1 and "fix" it with a global interceptor spraying cookies blindly.

### 16.2. Reading multiple Set-Cookie headers from a RestClient response

`RestClient` can inspect response headers:

```java
ResponseEntity<String> loginResponse = partner.post()
    .uri("/session/login")
    .body(loginRequestDto)
    .retrieve()
    .toEntity(String.class);

List<String> setCookieValues =
    loginResponse.getHeaders()
        .get(HttpHeaders.SET_COOKIE);

if (setCookieValues == null) {
    setCookieValues = List.of();
}

// Pass to a proper parser/cookie policy.
// DO NOT split by comma.
// DO NOT write raw values to logs.
```

`loginRequestDto` is a properly constructed DTO sent only over HTTPS. If a project opts for a manual cookie workflow, it needs a parser/store that understands Domain/Path/Secure/expiry and partitions by identity; never just do `setCookieValues.get(0).split(";")[0]` and store it forever.

### 16.3. RestClient's backend decides automatic cookie state

A `RestClient` may run on `JdkClientHttpRequestFactory`, `HttpComponentsClientHttpRequestFactory`, or another transport. Automatic cookie management depends on how the **underlying client** is configured.

- With Apache HttpClient configured with a `CookieStore`, auto-cookies may operate per Apache's cookie spec/store.
- With JDK HttpClient configured with a `CookieHandler`, the handler can manage cookies.
- If the request factory has no cookie jar/handler, `RestClient` does not magically become a browser session store.
- Adding a request interceptor that manually sets Cookie can **collide with** or overwrite backend cookies; avoid combining two mechanisms without control.

A single service serving both user A and B must never create a singleton RestClient with a cookie store holding user A's login. Use an explicit per-identity context or a dedicated machine-session client.

## 17. Spring WebClient: request cookies and response cookies

`WebClient` provides a request API:

```java
Mono<OrderDto> order = partnerWebClient.get()
    .uri("/api/orders/{id}", orderId)
    .cookie("SID", sessionId)
    .retrieve()
    .bodyToMono(OrderDto.class);
```

`partnerWebClient` should have a fixed base URL and dedicated TLS/timeouts/pool for that partner. This attaches a cookie **per request**. If a singleton WebClient serves multiple tenants, `sessionId` must come from the **exact caller's context** for **each subscription**.

### 17.1. Receiving cookies from responses in WebClient

`ClientResponse.cookies()` returns `MultiValueMap<String,ResponseCookie>`; raw response headers can also be read to inspect `Set-Cookie` fields:

```java
Mono<List<String>> rawSetCookie = partnerWebClient.post()
    .uri("/session/login")
    .bodyValue(loginRequestDto)
    .exchangeToMono(response -> {

        if (!response.statusCode().is2xxSuccessful()) {
            return response.createException()
                .flatMap(Mono::error);
        }

        List<String> headers = List.copyOf(
            response.headers().header(
                HttpHeaders.SET_COOKIE));

        return response.bodyToMono(Void.class)
            .thenReturn(headers);
    });
```

`exchangeToMono` lets you inspect status/headers inside the callback and consume/release the response body per contract. Never record raw `Set-Cookie` values into metrics or call `cache()` on this Mono and leak the first user's token to others.

To inspect parsed cookies in the callback:

```java
ResponseCookie sid = response.cookies()
    .getFirst("SID");

if (sid != null) {
    Duration lifetime = sid.getMaxAge();
    String path = sid.getPath();
    boolean secure = sid.isSecure();
    // Validate scope/issuer/host per policy before storing.
}
```

`ResponseCookie` is Spring's representation of cookie metadata; seeing it in `ClientResponse` **does not mean WebClient saved the cookie for automatic replay**. You must design an identity-scoped jar/context or attach cookies explicitly.

### 17.2. Never use .defaultCookie for user sessions

```java
// Anti-pattern if WebClient is used for multiple users:
WebClient bad = WebClient.builder()
    .baseUrl("https://api.partner.example.invalid")
    .defaultCookie("SID", aliceSessionId)
    .build();
```

Every request on `bad` can carry Alice's SID. Under server-side SSRF/cross-origin redirects, the danger escalates further. Use one client per trust boundary with per-request cookies resolved for the caller, never mutable globals or ThreadLocals incompatible with Reactor lifecycles.

### 17.3. Reactivity, concurrency, and cookie state

A `Mono` calling login and writing into a shared mutable `Map<String,String>` can trigger races:

- Users A/B log in almost simultaneously, overwriting `SID`.
- A slow request for A reads the global store right after B replaces `SID`.
- Reactive `retryWhen` re-sends login requests and spawns extra sessions.
- A session expires in the store while an in-flight pipeline still carries the old value.

Design session state **partitioned by identity**, with clear concurrency/race policies and token rollover/expiry. In reactive applications, avoid calling blocking JDBC/HTTP cookie stores directly on the Netty event loop.

## 18. Apache HttpClient 5: CookieStore and HttpClientContext

Apache HttpClient 5 provides `CookieStore`/`BasicCookieStore` along with cookie specs. You can bind a default store to a client:

```java
BasicCookieStore serviceJar = new BasicCookieStore();

CloseableHttpClient apache = HttpClients.custom()
    .setDefaultCookieStore(serviceJar)
    .disableRedirectHandling()
    .build();
```

**Only use that configuration if `serviceJar` truly belongs to a single machine identity.** Never use a shared default store for a multi-user gateway.

### 18.1. Per-session HttpClientContext

Apache allows attaching a `CookieStore` to each execution's `HttpClientContext`:

```java
BasicCookieStore aliceJar = new BasicCookieStore();

HttpClientContext aliceContext =
    HttpClientContext.create();

aliceContext.setCookieStore(aliceJar);

HttpGet get = new HttpGet(
    "https://api.partner.example.invalid/api/orders");

String body = apache.execute(
    get, aliceContext, response -> {
        if (response.getCode() != 200) {
            throw new IOException(
                "Partner HTTP " + response.getCode());
        }
        return EntityUtils.toString(
            response.getEntity(),
            StandardCharsets.UTF_8);
    });
```

`apache` is a shared, properly configured `CloseableHttpClient`; `aliceJar` is created/stored for Alice's session, not as a brand-new local variable for **each** request. A fresh `HttpClientContext` can be created per call pointing to the store of the right identity; do not reuse a mutable per-execution context concurrently across threads unless the implementation guarantees safety.

**Lifecycle management is required:** when Alice logs out, clear/revoke Alice's store without affecting Bob. With millions of users, do not allocate a separate connection pool/HttpClient per person; prefer **shared transport + isolated per-identity cookie state**, with concurrency limits and eviction.

### 18.2. Cookie specs are not completely identical

Apache 5 provides `RFC6265` cookie specs (strict/lax variants), `CookieOrigin`, and cookie store rules. Never assume any implementation enforces complete browser-style PSL, SameSite, partitioning, or prefix rules. Test your exact version—especially for Domain/public suffixes, secure, path, Max-Age/Expires, and HTTP/2 redirects.

### 18.3. Disable cookie management when the API is stateless

If the upstream uses OAuth Bearer, mTLS, or API keys and needs no cookies, configure Apache with:

```java
CloseableHttpClient stateless = HttpClients.custom()
    .disableCookieManagement()
    .disableRedirectHandling()
    .build();
```

Blocking unwanted cookie storage/sending prevents state from leaking across operations. However, if a partner relies on session cookies, disabling it makes login appear successful while subsequent requests lack SID; choose the policy matching the contract.

## 19. OkHttp CookieJar: the application must own the jar

OkHttp defines the `CookieJar` interface with two callbacks:

- `saveFromResponse(HttpUrl url, List<Cookie> cookies)`.
- `loadForRequest(HttpUrl url)` returning matching cookies.

Example when **cookies are not needed**:

```java
OkHttpClient stateless = new OkHttpClient.Builder()
    .cookieJar(CookieJar.NO_COOKIES)
    .build();
```

If session cookies are needed, provide an application jar or an audited jar library. A production jar must enforce host-only/Domain/Path/Secure, expiry, replacement, quotas, concurrency, and user/tenant partitioning. Never install:

```java
// Anti-pattern: returns every cookie for every URL.
@Override
public List<Cookie> loadForRequest(HttpUrl url) {
    return allCookiesFromAllUsers;
}
```

`OkHttp Cookie` provides library parsing/matching, yet storing/combining cookies remains `CookieJar`'s responsibility; never return user A's cookies for B's request. If there is only a single fixed machine session, one jar per partner is viable; multi-tenancy requires tested context isolation.

### 19.1. Browser CookieJars and OkHttp CookieJar are not identical

OkHttp running on JVM/Android has different semantics from browsers: it lacks a top-level website context to enforce all SameSite/CHIPS/privacy behaviors. Do not use an OkHttp unit test as proof that SameSite stops CSRF in Chrome/Firefox/Safari. In Android/WebView apps, cookie synchronization is a separate problem requiring proper APIs—never assume OkHttp and WebView share a store.

## 20. Separating user, tenant, environment, and upstream

A cookie store holds sensitive data and has multiple partitioning dimensions:

```text
Environment: production
  Upstream: partner-orders
    Identity: tenant-A / Alice
      Cookie: SID=...
    Identity: tenant-A / Bob
      Cookie: SID=...
    Identity: tenant-B / Admin
      Cookie: SID=...

Environment: staging
  Upstream: partner-orders-staging
    Identity: test-machine
      Cookie: SID=...
```

Never partition solely by hostname, because multiple users can log into the **same hostname** with the same cookie name `SID`. Stored together in one jar, B's cookie can overwrite A's cookie or get picked mistakenly by concurrent requests.

### 20.1. Reasonable architectures

| Model | Cookie state | When to use |
|---|---|---|
| Single machine partner session | Dedicated jar per partner credential | Service-to-service legacy sessions |
| User session proxied to partner | Jar per authenticated user/tenant | User-delegated partner portals |
| High-scale SaaS | Cookie state encrypted/persisted by identity key; attached per request | Many users without creating a client per user |
| Stateless API | No cookie jar; bearer token, mTLS, or API key | When partner does not require cookies |
| Browser SPA calling partner directly | Browser cookie jar, CORS/SameSite/privacy | Browser networking; do not simulate with WebClient |

### 20.2. Identity keys must be authenticated

Never let a client pass an unauthorized `tenantId`/`userId` in a query param to fetch the corresponding cookie store. Use the authenticated principal, tenant ownership checks, and route-to-partner allowlists. Cookie values must never go into a global cache keyed solely by `hostname`.

### 20.3. Session cache does not equal connection pool

Suppose a partner caps concurrency at 20 requests. You can have 100 users sharing **one Apache transport pool** while giving each user their own CookieStore/context. Pool sharing is viable when transport-level credentials do not differ; cookie sessions are selected **before the request** without leaking state.

If mTLS identities, proxy credentials, TLS contexts, or network trust differ per tenant, a shared pool may also be inappropriate. Design scopes separately for **cookie state** and **transport identity**, then check whether they can be shared.

## 21. Redirects: automatic host hops can drag cookies along

Example:

```text
GET https://api.partner.example.invalid/login
  -> 302 Location: https://auth.partner.example.invalid/continue
  -> 302 Location: https://outside.example.invalid/callback
```

With a browser-style cookie jar:

- A host-only cookie from `api.partner.example.invalid` is not automatically sent to sibling host `auth.partner.example.invalid`.
- A domain cookie for `partner.example.invalid` may qualify for `auth.partner.example.invalid`.
- Cookies not belonging to `outside.example.invalid` must not be sent to that origin under a proper policy.
- `Secure` only checks connection security; it does **not** prevent sharing across HTTPS subdomains matching Domain.

When the app **attaches Cookie headers manually** via `.header(HttpHeaders.COOKIE, value)` or `.defaultCookie(...)`, redirect behavior can differ from a cookie jar and depends on transport. Never assume the redirect policy strips sensitive headers if the destination changes.

### 21.1. Safe policies for integration APIs

1. By default, **disable automatic redirects** on workflows using session cookies unless mandated by the partner.
2. When redirects are required, restrict allowed schemes/hosts/ports, validate DNS/IP at the connect boundary, and cap hop counts.
3. Never forward Cookie/Authorization when hopping to an unrelated origin.
4. For valid cross-origin redirects, evaluate cookie policy against the **new URI**, never copying the old URI's values.
5. Never downgrade HTTPS -> HTTP while carrying Secure cookies/credentials.
6. Write tests for redirects covering host-only, Domain, Path, expired cookies, and manual headers.

### 21.2. Proxies and reverse proxies

A reverse proxy may rewrite hostnames, paths, `Set-Cookie Domain`, or `Path`. To the client's cookie jar, the origin URL is the **URL seen by the client**, not the internal backend.

If a gateway returns `Set-Cookie: SID=...; Domain=internal.svc.cluster.local` on a response to `api.partner.example.invalid`, a browser-style agent will reject the mismatched domain. Fix gateway/backend configuration to emit Domain/Path matching the **external URL**; never bypass cookie policy on the client.

Proxies are never trusted as user session stores by themselves. TLS termination/inspection can see `Cookie` and `Set-Cookie`; ensure proxies stay within approved trust boundaries with log redaction and TLS policies.

## 22. Cookie expiration differs from server login state

There are at least **three independent clocks**:

| Clock | Managed by | Meaning |
|---|---|---|
| Cookie `Max-Age`/`Expires` | Client cookie store | How long the cookie remains eligible to be sent |
| Server session TTL/idle timeout | Partner server/session service | How long the SID remains accepted |
| Application operation deadline | HTTP client/business workflow | Maximum duration of one logical call |

A cookie with `Max-Age=900` remaining does not guarantee the server session lives for 900 seconds. The server can:

- Revoke the SID upon logout or risk detection.
- Enforce a shorter idle timeout.
- Rotate the SID after login/MFA/privilege changes.
- Invalidate sessions on password reset, account disablement, or policy change.
- Reject a session in another region due to store/session replication issues.

### 22.1. Proper reactions to 401/403

- 401 usually signals failed authentication/missing credentials, though partners may instead return 302 to login.
- 403 usually signals failed authorization; getting a new cookie is not always enough.
- Do not blindly retry POST/PATCH with side effects after 401 if the body is non-replayable/non-idempotent.
- If the server emits a new `Set-Cookie` on an error response, accept it only per domain/path/secure/expiry policies.
- Cap re-login/session refreshes to prevent 401 storms and auth endpoint overload.

### 22.2. Session fixation and rotation

After privilege-elevating login, servers should rotate session identifiers and handle the old SID per policy. If an HTTP client holds multiple SIDs across different Paths, it might send both, causing session confusion. Use clear cookie names/paths, delete old scopes accurately, and fail closed when responses contain unexpected sessions.

### 22.3. Never artificially extend local cookies

If a partner returns `SID=abc; Max-Age=300`, an app must **not** rewrite local CookieStore expiry to 24 hours to avoid re-logging in. Cookie lifetime is a server directive; arbitrary extension causes auth failures, policy-violating retention, and security exposure.

## 23. Cookies and HTTP caches: two distinct types of state

| Question | Cookie jar | HTTP response cache |
|---|---|---|
| Stored data | Cookie-pairs + Domain/Path/Secure/expiry | Representations/headers, validation metadata |
| Key/conditions | Host/domain/path/secure, identity/partition | URI, method, Vary, and cache semantics |
| Server controls | `Set-Cookie` | `Cache-Control`, `Expires`, `ETag`, `Last-Modified` |
| Sent to server | `Cookie: SID=...` | `If-None-Match`/`If-Modified-Since` on revalidation |
| Lifetime | Cookie `Max-Age`/`Expires` | `max-age`, `s-maxage`, response `Expires` |
| Primary purpose | Sessions/preferences/state | Reducing traffic/latency for representations |
| Risk | Credential leak/cross-tenant cookies | Cross-user caching, stale/poisoned responses |

**Do not confuse:**

```http
Set-Cookie: SID=abc; Max-Age=900; Path=/; Secure; HttpOnly
Cache-Control: private, no-store
```

`Max-Age=900` applies to the **cookie**, whereas `Cache-Control` applies to the **HTTP response representation**. One does not extend the other.

### 23.1. Set-Cookie does not automatically block caching

Under **RFC 9111 section 7.3**, the presence of `Set-Cookie` **does not automatically prohibit HTTP caching**. If a response is cacheable per standard and configuration, a shared cache can store and reuse it, exposing data or wrong contexts.

For login/session responses or personal documents, the server should use:

```http
Cache-Control: private, no-store
```

`private` prevents shared caches from storing, while `no-store` instructs caches not to intentionally retain representations. Configure CDNs/reverse proxies properly rather than relying solely on Java's cookie jar.

### 23.2. no-cache differs from no-store

- `Cache-Control: no-store`: caches must not store per the directive.
- `Cache-Control: no-cache`: may store, but must revalidate before reuse (per semantics).
- `Cache-Control: private`: only private caches may store under conditions, never shared caches.
- `Vary: Cookie`: expands the cache key by Cookie header per HTTP caching semantics; it **does not replace auth/tenant isolation** and can cause huge cache-key cardinality.

For genuinely personal data, prefer `private, no-store` unless a reviewed dedicated caching plan exists. Never let a reverse proxy cache user A's response and return it to user B just because the path matches.

### 23.3. Cookie expiry does not purge cached responses

A cache may retain a response per Cache-Control even after SID expires, or a cache library may not bind state to cookie identity. Any custom client cache needs keys and invalidation policies scoped by user/tenant, or must avoid caching private content altogether.

Never apply a rule like "SID Max-Age 15 minutes -> HTTP cache lives 15 minutes" unless the server explicitly contracts that behavior.

## 24. Cookie attributes alone do not solve CSRF, XSS, and session theft

`Secure` + `HttpOnly` + `SameSite` + `__Host-` are important layers, yet they do not replace:

- Server authentication and authorization on every protected operation.
- Proper CSRF defenses (CSRF tokens, Origin/Referer policies when needed).
- XSS/HTML injection and clickjacking protections.
- Session ID entropy/rotation and server-side revocation.
- TLS hostname verification and HSTS on appropriate browser origins.
- Detection of session fixation/cross-tenant access.
- Cookie jar separation in Java services.
- Auditing/secret redaction in logs/traces/exceptions.
- Response cache isolation and no-store.

`HttpOnly` makes it harder for browser JavaScript to read cookies, but does **not** prevent an attacker exploiting XSS from firing authenticated HTTP requests within the victim's browser context. `SameSite` mitigates some cross-site requests, not all CSRF; servers must still apply defense-in-depth.

### 24.1. Third-party cookie restrictions and Partitioned

Modern browsers enforce privacy policies restricting/partitioning third-party cookies and support `Partitioned` CHIPS. A Java HTTP client using `CookieManager` directly has no browser top-level site to derive proper partition keys. Never treat a WebClient simulation as proof that a browser will accept/send a third-party cookie.

If an integration runs server-to-server, third-party browser semantics do not apply to every cookie; however, when designing auth for a **browser frontend**, test in real browsers covering `SameSite`, CORS `credentials`, iframes, and privacy settings.

### 24.2. CORS does not define cookie scope

`Access-Control-Allow-Credentials` and browser fetch `credentials: "include"` affect whether browsers allow frontends to access/send credentials in cross-origin scenarios. They **do not modify** cookie Domain, Path, Secure, or expiry, and have no equivalent meaning in Java background HTTP clients. Never try to "fix" a Java cookie jar missing SID by adding random CORS response headers.

## 25. Designing a secure cookie-based partner API adapter

When a legacy partner **mandates cookie sessions** while your Java application serves multiple users/tenants, the adapter should separate these responsibilities:

```mermaid
flowchart TD
    A["Business request + authenticated principal"] --> B["PartnerAdapter"]
    B --> C["Resolve approved partner origin"]
    B --> D["Resolve session context by tenant/user"]
    D --> E["Session store: cookie + metadata + expiry"]
    E --> F{"Valid unexpired session?"}
    F -->|"No"| G["Controlled login / re-auth"]
    G --> H["Validate Set-Cookie attributes"]
    H --> E
    F -->|"Yes"| I["Select cookies for exact URL"]
    E --> I
    I --> J["HTTP call with scoped cookie"]
    J --> K{"HTTP result"}
    K -->|"401 / invalid session"| L["Revoke local state + bounded re-auth"]
    K -->|"2xx"| M["Typed response + domain validation"]
    L --> E
    N["TLS / DNS / egress / redirect policy"] -. "Enforced at connect" .-> J
```

**Architectural focus:** for each logical HTTP operation, identity is determined from the caller's authenticated principal, the partner is selected via a server-side allowlist, eligible cookies are selected by **target URL and cookie scope**, and the HTTP call executes with proper deadlines/observability.

### 25.1. Simple business-layer interface

```java
public interface PartnerOrdersGateway {
    OrderDto getOrder(
        AuthenticatedTenantPrincipal principal,
        String orderId);
}
```

Never expose `RestClient` or `String sessionCookie` across arbitrary service classes; the adapter owns host/path resolution, session lookup, expiry, cookie value protection, and redirects.

Another implementation might use JDK `CookieManager` for a **single partner machine identity**. For multiple users, the adapter should attach per-user cookie stores/contexts without allocating a new pool per request.

### 25.2. Cookie state key and consistency

Conceptual key design:

```text
(environment, partner_registration, tenant_id, authenticated_user_id)
    -> session context
       -> cookie jar entries (name/domain/path/secure/expiry)
       -> server session metadata
       -> last refresh time, version
```

This is an **application identity partition**, distinct from the RFC cookie storage key inside a jar. Never key solely on `partnerHost` if two users log in separately. If the server rotates SIDs, perform atomic updates or version checks so late older requests cannot overwrite a newer SID.

### 25.3. Login cache stampede

If SID expires and 200 concurrent requests call the partner simultaneously, they could trigger 200 login sessions:

- Triggering auth endpoint rate limits/429s.
- New sessions invalidating older ones per server policy.
- Concurrent jar updates causing races.
- Blind 401 retries replaying dangerous requests.

Use bounded single-flight or per-identity synchronization around **session establishment**, never a global lock across all tenants. Login timeout/overall deadline must fit inside the business call budget. Never block the event loop with `synchronized` around network I/O inside a Reactive WebClient chain.

## 26. Setting cookies from a Spring server for clear contracts

This lesson is client-focused, yet seeing how a server emits `Set-Cookie` helps verify interoperability.

### 26.1. Spring ResponseCookie

```java
ResponseCookie sessionCookie = ResponseCookie
    .from("__Host-SESSION", issuedSessionId)
    .path("/")
    .secure(true)
    .httpOnly(true)
    .sameSite("Lax")
    .maxAge(Duration.ofMinutes(15))
    .build();

return ResponseEntity.ok()
    .header(
        HttpHeaders.SET_COOKIE,
        sessionCookie.toString())
    .cacheControl(CacheControl.noStore())
    .body(loginResult);
```

`issuedSessionId`/`loginResult` are server-authenticated/issued data, never raw request input. In production, also enforce server session revocation, proper CSRF protection, TLS proxy forwarded-header handling, cookie size limits, secure logging, and tests.

Because the cookie uses the `__Host-` prefix, it requires **Path=/**, **Secure**, and **no Domain**. `SameSite=Lax` is browser semantics; in Java backend-to-backend calls, observe the actual partner policy.

### 26.2. Domain cookies when subdomains are genuinely required

```java
ResponseCookie sharedSession = ResponseCookie
    .from("PARTNER_SESSION", issuedSessionId)
    .domain("partner.example.invalid")
    .path("/")
    .secure(true)
    .httpOnly(true)
    .sameSite("Lax")
    .maxAge(Duration.ofMinutes(10))
    .build();
```

Permit this only when the response comes from a host authorized to set that Domain (e.g., `auth.partner.example.invalid`) and the security team approved sharing sessions across subdomains. Never use the `__Host-` prefix when `Domain` is set.

### 26.3. Logout with matching Path and Domain

```java
ResponseCookie expired = ResponseCookie
    .from("__Host-SESSION", "")
    .path("/")
    .secure(true)
    .httpOnly(true)
    .maxAge(Duration.ZERO)
    .build();
```

After revoking the server session, send `Set-Cookie: __Host-SESSION=; Path=/; ...; Max-Age=0` so the browser drops the cookie. If the old cookie had a different Domain/Path—say logout runs at `/login` while the old SID used `Path=/api`—you must emit the expiry with the **matching scope**; otherwise the old cookie will still be sent.

### 26.4. Reverse proxy HTTPS termination

When TLS terminates at a gateway, the backend may see internal HTTP requests. If the backend sets `Secure` based on `request.isSecure()` without properly configured trusted forwarded headers/proxy boundaries, it may accidentally omit Secure. Production must explicitly configure HTTPS/proxy trust and **always set Secure on session cookies** accessed over public HTTPS.

Never trust `X-Forwarded-Proto` straight from an Internet user unsanitized by the gateway; only accept forwarding metadata from trusted reverse proxies.

## 27. Domain and host-only test matrix

Use a real browser or the target cookie engine to test both **cookie acceptance** and **cookie transmission**. Assume the `Set-Cookie` response originates from `https://api.partner.example.invalid`.

| Input Set-Cookie | Target request | Expected outcome under browser-compatible RFC policy |
|---|---|---|
| `SID=1; Path=/; Secure` | `https://api.partner.example.invalid/a` | Yes |
| `SID=1; Path=/; Secure` | `https://auth.partner.example.invalid/a` | No: host-only |
| `SID=1; Domain=partner.example.invalid; Path=/; Secure` | `https://auth.partner.example.invalid/a` | Yes |
| `SID=1; Domain=.partner.example.invalid; Path=/; Secure` | `https://auth.partner.example.invalid/a` | Yes: leading dot ignored |
| `SID=1; Domain=api.partner.example.invalid; Path=/; Secure` | `https://v2.api.partner.example.invalid/a` | Yes: domain cookie covers child host |
| `SID=1; Domain=other.example.invalid; Path=/` | Any | Must not be accepted |
| `SID=1; Domain=com; Path=/` | Any | Rejected per PSL/policy |
| `SID=1; Domain=co.uk; Path=/` | Any | Rejected per PSL/policy |
| `SID=1; Domain=partner.example.invalid; Path=/` | `https://notpartner.example.invalid/a` | No |
| `SID=1; Path=/; Secure` | `https://api.partner.example.invalid:8443/a` | Possible: cookies are not port-bound |
| `SID=1; Path=/; Secure` | `http://api.partner.example.invalid/a` | No: Secure |

**Test note:** `example.invalid` hostnames are illustrative, not live DNS. For integration tests, use an HTTPS test server and hostnames belonging to your lab or test DNS resolver. Never test by firing requests at external production systems outside your control.

### 27.1. Browser tests differ from Java CookieManager tests

Modern browsers block public-suffix Domains and enforce cookie prefixes. `java.net.CookieManager` may behave differently on SameSite/PSL/prefixes and domain normalization. **Never mark a passing Java test as a passing browser test**; test both execution environments if your product serves both.

### 27.2. Testing multi-line Set-Cookie responses

Stub emits:

```http
Set-Cookie: SID=one; Path=/api; Secure; HttpOnly
Set-Cookie: THEME=dark; Path=/; Secure
```

Assert that the parser/response API sees **two cookies**, not a single joined string, and that path-scoped requests choose accurately. Also include `Expires` containing a comma to catch `split(",")` bugs.

## 28. Path and default-path test matrix

| Request receiving Set-Cookie | Attribute | Next request | Sent? |
|---|---|---|---|
| `/account/login` | No `Path` | `/account/profile` | Yes; default `/account` |
| `/account/login` | No `Path` | `/api/orders` | No |
| `/account/login` | `Path=/` | `/api/orders` | Yes |
| `/api/v1/login` | `Path=/api/v1` | `/api/v1/orders` | Yes |
| `/api/v1/login` | `Path=/api/v1` | `/api/v10` | No |
| `/api/v1/login` | `Path=/api/v1` | `/api/v1beta` | No |
| `/api/v1/login` | `Path=/api/v1/` | `/api/v1/orders` | Yes |
| `/api/v1/login` | `Path=/api/v1/` | `/api/v1` | No |
| `/x` | `Path=not-absolute` | `/other` | Possible under default `/` when parser applies RFC default-path |
| `/gateway/login` | `Path=/internal` | `/gateway/orders` | No; proxy path mismatch |

### 28.1. Unit test for the helper from section 6

```java
@Test
void cookiePathMatchNeedsSegmentBoundary() {
    assertTrue(pathMatches("/api", "/api"));
    assertTrue(pathMatches("/api", "/api/v1"));
    assertFalse(pathMatches("/api", "/apis"));
    assertFalse(pathMatches("/api", "/api-v1"));
    assertTrue(pathMatches("/", "/account"));
    assertTrue(pathMatches("/api/", "/api/v1"));
    assertFalse(pathMatches("/api/", "/api"));
}
```

This tests the article's `pathMatches` logic and **does not replace integration tests** against the real CookieStore/HTTP client and reverse proxy. Under URL percent-encoding, URI normalization, or backslashes, different frameworks may produce different request paths; test with the same parser/transport used in production.

### 28.2. Testing name collisions by Path

Emit two cookies `SID=root` (`Path=/`) and `SID=api` (`Path=/api`). A request to `/api/orders` may carry both. Assert that server tests **do not** arbitrarily pick the root SID for authentication when the API specifies a unique SID; better yet, fix the contract so two session cookies never share the same name.

## 29. Secure, expiry, and logout test matrix

| Scenario | Expectation |
|---|---|
| Secure cookie over HTTPS matching host/path | Sent if unexpired |
| Secure cookie over HTTP | Not sent by standard jars (aside from browser localhost exceptions) |
| Non-Secure cookie over HTTP | May be sent -> flag security risk for SIDs |
| Cookie with `Max-Age=0` | Expired/deleted for matching scope |
| Cookie with positive `Max-Age` and past `Expires` | `Max-Age` wins |
| Cookie with only past `Expires` | No longer valid |
| Cookie without Max-Age/Expires | Session cookie; client-dependent lifecycle |
| Cookie re-set by server with same name/domain/path | Entry updated per cookie jar semantics |
| Logout with wrong Path | Old cookie may remain and continue being sent |
| Logout with right scope yet server unrevoked | Copied SID may still work |
| HTTP 401 while cookie is unexpired | Server session may be revoked/expired |
| Client/server clock skew | Expires may drift; Max-Age generally depends less on absolute clocks |
| Browser session restore | Session cookie may be restored |
| Java process restart with in-memory store | State typically lost; not equivalent to server logout |
| TLS endpoint/proxy change | Cookie policy must still rely on original request URI and trust boundary |

### 29.1. Time testing without long sleeps

When building a **custom application session store**, inject a `Clock` and record `receivedAt`/`expiresAt`. Test `Max-Age=900` by advancing a fake clock before/after expiry; avoid `Thread.sleep(900000)`. With JDK `CookieManager`, where injecting a Clock into the internal store isn't straightforward, use `Max-Age=0` for deletion tests and short, bounded-deadline integration tests for other behaviors.

### 29.2. Session renewal is not replaying the old cookie

A server may return a new `Set-Cookie` on refresh, rotating the SID. If the client keeps holding the old value in `defaultCookie`, the new session is ignored even though the response issued a fresh token. In manual cookie workflows, update per-identity state atomically and apply expiry from the **new Set-Cookie**.

## 30. HTTP integration tests with MockWebServer or WireMock

### 30.1. Verifying JDK CookieManager auto-receive and send

A test stub HTTP server can issue a **non-Secure** cookie to verify host/path logic without needing HTTPS certs:

```java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader(
            "Set-Cookie",
            "SID=test123; Path=/api; Max-Age=600"));

    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("{\"ok\":true}"));

    server.start();

    CookieManager jar = new CookieManager(
        null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

    HttpClient http = HttpClient.newBuilder()
        .cookieHandler(jar)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    URI base = URI.create(
        server.url("/").toString());

    URI loginUri = base.resolve("/login");
    URI apiUri = base.resolve("/api/orders");

    http.send(
        HttpRequest.newBuilder(loginUri).GET().build(),
        HttpResponse.BodyHandlers.discarding());

    http.send(
        HttpRequest.newBuilder(apiUri).GET().build(),
        HttpResponse.BodyHandlers.discarding());

    RecordedRequest first =
        server.takeRequest(5, TimeUnit.SECONDS);
    RecordedRequest second =
        server.takeRequest(5, TimeUnit.SECONDS);

    assertNotNull(first);
    assertNotNull(second);

    String cookieSent = second.getHeader("Cookie");
    assertNotNull(cookieSent);
    assertTrue(cookieSent.contains("SID=test123"));
}
```

`MockWebServer`/`MockResponse`/`RecordedRequest` depend on your OkHttp `mockwebserver` version; MockWebServer 5 has different packaging from some version 4 releases. This is an **integration test template**, requiring JUnit/Java imports, fixture configuration, and test isolation.

The test uses HTTP loopback **solely because the cookie is non-Secure**; never use it to prove Secure works over HTTPS or browser localhost rules. To test `Secure`, run an HTTPS stub with a test CA/certificate with proper SANs, **without disabling hostname verification**.

### 30.2. Testing mismatched Path

Enqueue `Set-Cookie: SID=test123; Path=/api`, then call `/account`. Assert the request omits `SID=test123` under the chosen backend's cookie policy. Never assert that every Java cookie engine matches modern browsers on every extension; test the exact behavior of your production library.

### 30.3. Testing Secure across two schemes

For a `Secure` cookie:

1. HTTPS test server issues SID over a valid CA handshake.
2. HTTPS request to matching host/path receives SID.
3. HTTP request to the same logical host/path **does not receive SID** per the chosen cookie jar.
4. Check that HTTPS -> HTTP redirects are rejected / do not leak the cookie.
5. Test that manual `RestClient.cookie(...)` can **bypass cookie policy** if the adapter sends blindly; that is why URL validation inside the adapter is mandatory.

### 30.4. Testing per-user isolation

Create two authenticated identities A and B sharing the same partner origin:

1. Login A receives `SID=a`; login B receives `SID=b`.
2. Interleave requests A, B, A, B.
3. Assert at the server stub that A only sends a and B only sends b.
4. B logs out/expires; A's session stays intact and untouched.
5. Run concurrent requests using latches to catch races.
6. Test that a 401 for A **does not delete B's session**.
7. Also test RestClient/WebClient adapters sharing a transport if allowed by the architecture.

**Read the Cookie header only in the test server** for assertions; never log real values in production.

### 30.5. Testing redirects and default cookies

Set up two HTTPS test hosts under different domains with test DNS/certs. Host A returns 302 to B. With a client using `defaultCookie`/manual Cookies, assert B **receives no credentials**; if the backend forwards them, fix redirect/adapter config and add network egress policies. Never use untrusted Internet domains as test receivers.

## 31. Observing cookies without exposing sessions

Useful metrics (names are **app suggestions**, not Java/Spring defaults):

| Metric | Meaning |
|---|---|
| `partner.session.login.total{status}` | Session creation rate |
| `partner.session.reuse.total` | Requests reusing valid sessions |
| `partner.session.expired.total` | Cookie/session expirations per policy |
| `partner.session.renew.total` | SID rotations/re-auths |
| `partner.session.revoked.total` | 401/logout/revocations |
| `partner.cookie.policy.denied{reason}` | Domain/path/secure/expiry/prefix denials |
| `partner.cookie.scope.mismatch.total` | Out-of-expected host/path mismatches |
| `partner.session.cross_identity_blocked.total` | Blocked cross-user jar leaks |
| `partner.login.concurrent` | Auth refresh stampedes |
| `partner.api.401.total` | Authentication failures |
| `partner.api.403.total` | Authorization failures |
| `partner.http.redirect.denied.total` | Redirects outside trust boundaries |
| `partner.response.cache_policy.errors` | Sensitive responses misconfigured for caching |

Never put raw cookie names/values, untrusted-server-supplied Domains, user IDs, tenant IDs, or URL queries into unbounded-cardinality metric labels. You can use allowlisted enums like `partner=orders`, `reason=expired`, `scheme=https`, `path_group=api`.

### 31.1. Logging/redaction

- Redact request `Cookie` and response `Set-Cookie` in Apache wire logs, Reactor Netty logs, RestClient interceptors, and proxy logs.
- Never write raw cookie values into exceptions or audit payloads.
- Use per-request correlation IDs/tracing, never SID as a correlation key.
- When debugging, log `cookieAccepted=true/false`, `reason=host_mismatch`, `age_seconds_bucket`, and allowlisted partner names.
- Scrub cookie dumps from bug reports, test screenshots, and CI logs.
- Persistent cookie storage must be encrypted/access-restricted if policy requires.

### 31.2. Never use a global "lastCookie" variable

An `AtomicReference<String> lastSessionCookie` may avoid read/write data races yet **still violates the security model** if multiple identities share that slot. Thread safety does not equal authorization isolation.

## 32. Common incident scenarios

### 32.1. Login 200, API still returns 401

**Symptom:** `POST /account/login` succeeds, yet `GET /api/orders` carries no SID.

**Cause:** server omitted `Path`; default path became `/account`, which does not match `/api`.

**Fix:** have server explicitly set `Path=/` if genuinely host-wide, or place API paths under the same scope; test real URLs through the gateway.

### 32.2. User A's cookie appears in B's request

**Symptom:** Singleton RestClient uses `defaultCookie("SID", aliceSid)`; all callers acquire Alice's identity.

**Cause:** session credential attached at client-bean scope instead of request/user scope.

**Fix:** remove default session cookies, use per-request authenticated identity + isolated session stores; test concurrent A/B traffic.

### 32.3. Host-only cookie not sent to sibling subdomain

**Symptom:** `auth.partner.example.invalid` sets a cookie without Domain; `api.partner.example.invalid` never receives it.

**Cause:** host-only matching working as designed.

**Fix:** if the partner genuinely requires sharing, configure an appropriate parent Domain with security review, or use token exchange/SSO per contract. Never bypass cookie policy by copying Cookie headers across siblings.

### 32.4. Cookie not deleted after logout

**Symptom:** Logout API returns `Set-Cookie: SID=; Path=/; Max-Age=0`, yet `/api/orders` requests still carry SID.

**Cause:** old SID had `Path=/api`; logout deleted an entry at a different Path.

**Fix:** expire the exact name/Domain/Path, revoke the server-side session, and test both browsers and Java clients.

### 32.5. Cookie has remaining Max-Age yet server returns 401

**Symptom:** SID looks valid on the client yet partner rejects it.

**Cause:** revoked session, idle timeout, server clock/state, password reset, or out-of-sync server state.

**Fix:** treat 401 via controlled re-auth/reconciliation; never artificially extend Max-Age or retry dangerously.

### 32.6. HTTPS works, HTTP staging lacks SID

**Symptom:** browser logs in successfully, yet requests over HTTP in tests omit the Secure cookie.

**Cause:** `Secure` working properly; never lower security policy just to pass tests.

**Fix:** use HTTPS in test/staging with an appropriate test CA; never disable Secure on production sessions.

### 32.7. Set-Cookie with Expires gets split in half by parser

**Symptom:** cookie B has `Expires: Wed, 21 Oct...`, and `split(",")` corrupts/drops it.

**Cause:** flattening `Set-Cookie` headers into a single generic comma-separated string.

**Fix:** preserve individual header fields and use a cookie parser; test multiple Set-Cookie headers.

### 32.8. Session cached by CDN/proxy

**Symptom:** user B receives user A's personal data despite isolated cookie jars.

**Cause:** a shared HTTP cache stored a personal response due to missing `Cache-Control` or wrong cache keys. `Set-Cookie` alone does not prevent caching.

**Fix:** apply `Cache-Control: private, no-store` to sensitive responses, audit CDN/gateway policies, and enforce auth/tenant cache isolation.

### 32.9. Java test passes, yet browser cross-site request omits cookie

**Symptom:** OkHttp/HttpClient sends SID, yet browsers withhold it on cross-site iframes/fetches.

**Cause:** browser `SameSite`, `Secure`, third-party cookie restrictions, CORS credentials, or partitioned state are not simulated by Java cookie jars.

**Fix:** test in real browsers with proper top-level sites, HTTPS, SameSite/CORS/credentials, and privacy modes; never "fix" host-only/domains by broadening scope recklessly.

### 32.10. `__Host-` prefix rejected

**Symptom:** browser drops `__Host-SID` when the server sends `Domain=example.com`.

**Cause:** prefix requires no Domain, `Path=/`, `Secure`, and an HTTPS origin.

**Fix:** remove Domain and set `Path=/` and `Secure`; if subdomain sharing is genuinely required, use a different cookie name with tight scope and security review.

## 33. Misconceptions to avoid

1. **"Cookies are HTTP caches."** False: state jars and representation caches are distinct.
2. **"Set-Cookie contains the exact string to send in request Cookie."** False: requests carry only cookie-pairs.
3. **"Multiple Set-Cookie headers can be split by comma."** False: Expires contains commas.
4. **"No Domain means all subdomains receive it."** False: it is host-only.
5. **"Domain=api.example.com equals omitting Domain."** False: a domain cookie can cover subdomains.
6. **"Domain=.example.com differs from Domain=example.com."** Leading dots are ignored by modern browsers.
7. **"You can set any Domain."** False: must match valid host/parent, never public suffixes per browser policy.
8. **"Cookies are port-locked."** False: ports are excluded from cookie scope.
9. **"Path=/api matches /apis."** False: path segment boundary is required.
10. **"Omitting Path means Path=/."** False: default-path follows the setting URL.
11. **"Path blocks another app on the same host from reading/calling APIs."** Not a security boundary.
12. **"Secure encrypts cookies on disk."** False: it restricts sending over insecure transports.
13. **"Secure equals HttpOnly."** False: they are two distinct flags.
14. **"HttpOnly prevents all CSRF."** False: browsers still send cookies on matching requests.
15. **"SameSite prevents CSRF in every case."** False: defense-in-depth and browser-specific semantics.
16. **"Java HttpClient has a default browser jar."** No: requires configuring CookieHandler, and behavior need not match browsers.
17. **"WebClient.cookie automatically saves Set-Cookie for later."** No: it is a per-request cookie API.
18. **"RestClient.defaultCookie is safe for user sessions in a singleton bean."** False: cross-user leakage.
19. **"A shared CookieStore is safe because it is thread-safe."** False: thread safety does not provide identity isolation.
20. **"Separate connection pools suffice to isolate user sessions."** No: per-identity cookie stores are required.
21. **"Max-Age resets after every request."** No: it does not renew unless the server sets it again.
22. **"Expires beats Max-Age when both exist."** No: Max-Age takes precedence.
23. **"Session cookies definitely vanish when closing a tab."** No: browser/session restore/lifecycles vary.
24. **"15 minutes left on Max-Age guarantees the server accepts the SID."** No: the server can revoke it.
25. **"Max-Age=0 on Path=/ also deletes SID on Path=/api."** No: scope must match.
26. **"Logout only needs deleting the local cookie."** No: server-side invalidation is required.
27. **"Set-Cookie makes a response uncacheable automatically."** False under RFC 9111.
28. **"Cache-Control max-age is the SID lifetime."** False: response cache TTL differs from cookie TTL.
29. **"Vary: Cookie automatically fixes all cross-user cache leaks."** No: cache policies/identity isolation are required.
30. **"401 should always retry POST with a new SID."** False: idempotency and unknown outcomes apply.
31. **"Naming a cookie `__Host-` automatically makes every Java parser secure."** No: the client must enforce prefix rules.
32. **"SameSite in a JDK test proves browser cookie behavior."** No: test in real browsers.
33. **"Set-Cookie from a redirect origin needs no URL check."** False: each hop has its own trust boundary.
34. **"Logging SID for debugging is fine because it's random."** False: SID is usually a bearer credential.
35. **"If cookies aren't used, there's no need to disable the jar."** If a backend silently stores unneeded cookies, consider disabling cookie management.

## 34. Production checklist

- [ ] Determined whether cookies are used for user sessions, machine sessions, or not at all.
- [ ] Distinguished response `Set-Cookie` from request `Cookie`; never copy attributes into Cookie.
- [ ] Kept individual `Set-Cookie` headers separate, never splitting by commas.
- [ ] Cookie jar policy matches Domain/Path/Secure/Max-Age/Expires and target transport.
- [ ] Host-only preferred whenever subdomain sharing is unnecessary.
- [ ] Domain minimized, avoiding public suffixes or overly broad parent domains.
- [ ] Tested hostname canonicalization, subdomain boundaries, IDN, and cross-origin behavior.
- [ ] Ports not treated as cookie isolation boundaries.
- [ ] Path set explicitly for critical sessions; default-path tested.
- [ ] Path never treated as an authorization boundary.
- [ ] Session cookies use appropriate `Secure`, `HttpOnly`, and `SameSite`.
- [ ] When using `__Host-`, enforced `Path=/`, `Secure`, and no `Domain`.
- [ ] Verified Max-Age/Expires precedence and expired-cookie handling.
- [ ] Cookie deletion uses matching name/Domain/Path plus server-side session revocation.
- [ ] Server session TTL/idle timeout separated from browser cookie expiry.
- [ ] Planned session rotation/refresh and controlled re-login after 401.
- [ ] JDK HttpClient uses explicit `CookieManager` if needed, never global handlers.
- [ ] Apache CookieStore/HttpClientContext partitioned by user/tenant.
- [ ] RestClient/WebClient request cookie APIs not confused with automatic cookie jars.
- [ ] Never placed user SIDs in singleton `defaultCookie`.
- [ ] For stateless upstreams, considered disabling cookie management to reduce state leaks.
- [ ] Enforced URI/scheme/host/port allowlists, TLS verification, and proxy/egress policies.
- [ ] Redirects disabled or validated per hop, avoiding cross-origin Cookie leaks.
- [ ] Never copied inbound user Cookies to outbound partners without a trust contract.
- [ ] Cookie persistence protected with proper encryption/permissions/retention.
- [ ] Never logged Cookie/Set-Cookie, raw SIDs, credentials, or query tokens.
- [ ] Personalized responses set appropriate Cache-Control (`private, no-store` when needed).
- [ ] Cookie Max-Age never confused with HTTP Cache-Control max-age.
- [ ] Added tests for host-only/Domain, Path/default-path, Secure, expiry, and deletion.
- [ ] Added tests for per-identity jar isolation, concurrent login/refresh, and logout.
- [ ] Added tests for proxy rewrites, redirects/cross-origin, ports, and TLS.
- [ ] Browser-specific SameSite/third-party/CHIPS behaviors tested in real browsers.
- [ ] Added metrics for expiry/reuse/auth failures without leaking credentials.
- [ ] Handled POST unknown outcomes with idempotency/reconciliation.

## 35. Self-check questions and exercises

1. How do `Set-Cookie` and `Cookie` differ in direction and header structure?
2. Why must multiple `Set-Cookie` headers never be joined by commas?
3. What is a host-only cookie? When is it created?
4. How does `Domain=api.example.com` differ from omitting Domain on `api.example.com`?
5. Why does the leading dot in `Domain=.example.com` not create a distinct scope?
6. What is a public suffix, and why must `Domain=co.uk` be rejected under browser policy?
7. Why does Domain matching require a label boundary rather than simple `endsWith(domain)`?
8. Can a cookie with `Domain=example.com` be sent to port 8443?
9. Does Path `/api` match `/apis` or `/api/v1`? Explain the algorithm.
10. When a response at `/account/login` omits Path, what is the default-path?
11. Why can reverse proxy path rewriting cause cookies to disappear?
12. What does `Secure` protect? Does it encrypt cookies on disk?
13. How does `Secure` differ from `HttpOnly` and `SameSite`?
14. Which attributes must a `__Host-SID` cookie have?
15. If a cookie has `Max-Age=900` and `Expires` in 2015, which governs expiry?
16. Why can a session cookie survive a browser restart?
17. Why does Max-Age not auto-renew whenever a request is sent?
18. How must logout use Domain/Path to delete the right cookie?
19. Why does deleting a client cookie not mean the server SID is invalidated?
20. Why can two `SID` cookies with different Paths confuse auth parsers?
21. When should you use JDK `HttpClient.Builder.cookieHandler`?
22. Does `CookiePolicy.ACCEPT_ORIGINAL_SERVER` guarantee full SameSite/CHIPS/PSL compliance?
23. Why is `CookieHandler.setDefault` unsuitable for multi-tenant apps?
24. When using RestClient 6.2 `.cookie("SID", value)`, are Domain/Path/expiry attributes checked automatically?
25. Does WebClient's `ClientResponse.cookies()` automatically create a session jar for subsequent calls?
26. How does Apache `HttpClientContext.setCookieStore` help isolate sessions?
27. Why is a thread-safe global CookieStore still dangerous across multiple users?
28. Under what circumstances can a redirect across hosts leak cookies?
29. How do cookies and HTTP caches differ in keys, TTLs, and stored data?
30. If `Set-Cookie` appears on a response, will a shared cache automatically refuse to store it?
31. How does `Cache-Control: no-store` differ from `no-cache`?
32. If login returns 200 yet calling `/api/orders` omits SID, what do you check?
33. Design a test with two users A/B sharing an Apache pool while keeping separate stores.
34. Design a test for `Set-Cookie: SID=...; Path=/api; Secure; Max-Age=600` over HTTPS and HTTP.
35. Describe a cookie-based partner adapter featuring a host allowlist, per-identity store, session refresh, safe redirects, and no-store for sensitive responses.

## 36. References

- **RFC 6265 — HTTP State Management Mechanism:** Domain matching, host-only flag, default-path, path-match, Secure, Max-Age/Expires, and user-agent storage model. https://www.rfc-editor.org/rfc/rfc6265
- **IETF HTTP Working Group — draft-ietf-httpbis-rfc6265bis:** updates to cookie processing, prefixes, SameSite, public suffixes, and browser-oriented behavior. Being an Internet-Draft, verify status before citing as an RFC. https://datatracker.ietf.org/doc/draft-ietf-httpbis-rfc6265bis/
- **MDN — Set-Cookie:** Domain, Path, Secure, HttpOnly, SameSite, Max-Age, Expires, prefixes, and Partitioned. https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie
- **MDN — Secure cookie configuration:** principles of cookie scope and security attributes. https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Cookies
- **RFC 9111 — HTTP Caching:** Cookies vs. response caches; `Set-Cookie` does not automatically forbid caching, `private/no-store/no-cache`. https://www.rfc-editor.org/rfc/rfc9111
- **Java SE 17 — CookieManager:** cookie accept policies and CookieStore. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/CookieManager.html
- **Java SE 17 — HttpCookie:** domain, path, secure, httpOnly, maxAge/hasExpired. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/HttpCookie.html
- **Java SE 17 — CookiePolicy:** ACCEPT_ORIGINAL_SERVER, ACCEPT_NONE, ACCEPT_ALL. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/CookiePolicy.html
- **Java SE 17 — HttpClient.Builder:** `cookieHandler`, proxy, redirects, TLS, and timeouts. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **Spring Framework 6.2 — RestClient.RequestHeadersSpec:** `cookie`/`cookies` methods introduced in 6.2. https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/web/client/RestClient.RequestHeadersSpec.html
- **Spring Framework — Rest Clients reference:** RestClient builder/defaultCookie and message handling. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient Builder:** `defaultCookie`, filters, connectors, and request configuration. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **Spring Framework — WebClient request/response:** request cookie methods, response cookies, exchangeToMono. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Spring Framework 6.2 — ResponseCookie Javadoc:** cookie builder, Domain/Path/Secure/HttpOnly/SameSite/Max-Age. https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/http/ResponseCookie.html
- **Apache HttpClient 5.6 — CookieStore:** add/get/clear semantics. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/cookie/CookieStore.html
- **Apache HttpClient 5.6 — BasicCookieStore:** thread-safe store and cookie state. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/cookie/BasicCookieStore.html
- **Apache HttpClient 5.6 — HttpClientBuilder:** `setDefaultCookieStore` and `disableCookieManagement`. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html
- **Apache HttpClient 5.6 — CookieSpec:** parse/validate/match cookie for origin. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/cookie/CookieSpec.html
- **OkHttp — CookieJar:** `saveFromResponse`/`loadForRequest` and jar lifecycle. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-cookie-jar/
- **Public Suffix List:** list of suffixes used by browsers for Domain restrictions/site calculation. https://publicsuffix.org/
- **OWASP — Session Management Cheat Sheet:** secure session IDs, lifetimes, renewal, logout, and cookie flags. https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html
- **OWASP — Cross-Site Request Forgery Prevention Cheat Sheet:** CSRF tokens, SameSite, and Origin checks. https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html

**Remember:** A cookie should only be sent when **host/Domain matches, Path matches, Secure is satisfied, it is unexpired, and all other cookie policies permit it**. Omitting `Domain` usually produces a safer host-only cookie; `Path` specifies where to send rather than acting as an authorization boundary; `Max-Age` beats `Expires` when both are valid. In Java, **CookieManager/CookieStore must belong to the right identity**, while `RestClient.cookie`/`WebClient.cookie` only attach values to a request without enforcing browser cookie policies. Never confuse cookie expiry with server session TTL or HTTP cache TTL; protect cookie jars, response caching, redirects, and target networks with real HTTP tests.
