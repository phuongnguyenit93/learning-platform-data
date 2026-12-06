# Secure and Restricting Cookie Transmission to Secure Connections

A cookie used as a **session credential** allows the server to identify a user across multiple HTTP requests. If that credential is sent over an unprotected HTTP connection, an eavesdropper on the path can capture it and attempt to reuse it. The **`Secure` attribute of `Set-Cookie`** instructs the user agent to send the cookie only over a **channel considered secure**, which in ordinary browser practice means **HTTPS**. This is an important layer of defense, yet **it does not mean the cookie is encrypted when stored, does not prevent JavaScript from reading the cookie, does not stop CSRF, and does not prove the server has authenticated the user**.

For example, when the browser calls `https://app.example.com/login`, the server can return:

```http
HTTP/1.1 303 See Other
Location: /account
Set-Cookie: __Host-sid=opaque-random-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store

```

Afterward, on an eligible HTTPS request:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-random-session-id

```

If the client switches to `http://app.example.com/account` over an ordinary insecure HTTP connection, the browser **must not send a `Secure` cookie** in that request. However, the HTTP request can still expose **other** data or have its content altered if the application fails to enforce HTTPS properly. Furthermore, when the cookie is sent over HTTPS to a valid server/proxy, the recipient still sees the `Cookie` value for processing — `Secure` does not add another independent encryption layer inside TLS.

This lesson belongs to the **Cookies and State** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The lesson ties the `Secure` mechanism into the full HTTP request–response journey: URLs and schemes, methods, statuses, headers, bodies, HTTP versions and connections, redirects, caching, content negotiation, and transport errors—helping you design semantically accurate and secure client–server communication.

After this lesson, you will be able to:

1. Read `Set-Cookie` to accurately spot the `Secure` attribute and distinguish it from the `Cookie` request header.
2. Explain why **insecure HTTP should not carry session cookies**, along with user-agent-dependent development exceptions on `localhost`.
3. Distinguish `Secure` from **HTTPS/TLS, `HttpOnly`, `SameSite`, `Domain`, `Path`, `Max-Age`/`Expires`**, and cookie prefixes.
4. Analyze cookie behavior during **HTTP-to-HTTPS upgrades, HTTPS → HTTP downgrades, multiple hosts/subdomains, or ports**.
5. Understand the roles of **HSTS, TLS certificate validation, reverse proxies/TLS termination**, and `X-Forwarded-Proto` in applications.
6. Diagnose cookies not stored/sent, cookies present yet servers returning `401`/`403`, CORS/third-party blocking, and gateway/transport errors.
7. Practice verification using sample request–response traces, browser DevTools, cURL, and Java `HttpClient`/Jakarta Servlet.
8. Avoid treating a `Secure` cookie as proof of valid login or as a standalone security control.

## 1. Secure is an attribute of response Set-Cookie, not a separate request header

Common syntax:

```http
Set-Cookie: <name>=<value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Here `Secure` is a **cookie attribute** in the form of a *flag* (no `=true` needed). The server asks the user agent to store the cookie marked to be sent only over connections the user agent considers secure.

When the target request qualifies, the browser sends back **only the cookie name/value pair**:

```http
Cookie: __Host-sid=opaque-random-session-id
```

**Do not send `Secure` back in the Cookie request header.** Likewise, `Path`, `Domain`, `HttpOnly`, `SameSite`, `Max-Age`, and `Expires` are metadata used by the browser to decide storage/selection, not pairs to transmit to the server.

### 1.1. Accurate two-way comparison

| Component | Appears In | Effect |
|---|---|---|
| `Set-Cookie: sid=...; Secure` | HTTP **response** | Server asks browser to store cookie with Secure flag |
| `Cookie: sid=...` | HTTP **request** | Browser sends name/value if conditions allow |
| `Authorization: Bearer ...` | HTTP **request** | Transmits credential via a mechanism other than cookies |
| `Strict-Transport-Security` | HTTPS **response** | HSTS directive for supporting user agents, distinct from Secure |
| `Location: https://...` | HTTP redirect response | Specifies next URI, does not turn a cookie Secure |
| TLS certificate | HTTPS connection layer | Helps authenticate endpoint and protect data in transit |

### 1.2. Secure is a presence flag, not a JSON boolean

Correct and recommended:

```http
Set-Cookie: sid=abc; Path=/; Secure; HttpOnly
```

Do not write `Secure=false` intending to disable Secure: **in cookie syntax, the mere presence of the `Secure` attribute is what matters; an attached value is not a standard toggle**. To truly omit the Secure flag, omit that attribute—yet **never omit Secure for production authentication cookies**.

Never write `Set-Cookie: sid=abc; HttpOnly` assuming `HttpOnly` automatically restricts the cookie to HTTPS. The two flags address two different risks.

### 1.3. Multiple cookies — multiple Set-Cookie fields

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: locale=vi; Path=/; Max-Age=2592000; Secure; SameSite=Lax

```

Never fold multiple `Set-Cookie` headers with commas: a cookie's `Expires` attribute can also contain commas. HTTP/2 and HTTP/3 do not change this constraint.

## 2. Basic behavior: HTTPS eligible to send, insecure HTTP blocked

Suppose the browser stored a cookie from a response from `https://app.example.com`:

```http
Set-Cookie: sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

Consider the following requests, assuming unexpired, host/path match, and SameSite and policy permit:

| Target URL | Scheme/Channel | Can Secure Cookie Go Along? | Explanation |
|---|---|---|---|
| `https://app.example.com/account` | Valid HTTPS | **Yes** | Channel considered secure by user agent |
| `https://app.example.com/cart` | Valid HTTPS | **Yes** | `Path=/` matches |
| `https://app.example.com:8443/account` | Valid HTTPS, different port | **Possibly** | Cookies do not split by port like origins |
| `http://app.example.com/account` | Insecure HTTP | **No** | `Secure` forbids sending on this channel |
| `https://api.example.com/account` | HTTPS, different host | **No** for this host-only example | Host mismatches, even though channel is secure |
| `https://app.example.com.evil.invalid/account` | HTTPS, different host | **No** | Completely different host, does not domain-match |
| `https://app.example.com/account` blocked by browser policy | HTTPS | **Cannot guarantee** | Secure is only one of several conditions |

**`Secure` is a necessary channel condition, not a sufficient condition to send a cookie.** Browsers also check Domain/host-only, Path, cookie age, SameSite, partition/third-party rules, and credentials mode of certain APIs.

### 2.1. Side-by-side HTTP vs HTTPS request example

An HTTP request without the Secure cookie:

```http
GET /account HTTP/1.1
Host: app.example.com
Accept: text/html

```

Subsequent HTTPS request, when conditions allow:

```http
GET /account HTTP/1.1
Host: app.example.com
Accept: text/html
Cookie: sid=opaque-id

```

Both are HTTP **request messages**; the difference is **URI scheme and transport channel**. If the HTTPS request includes Cookie and the server returns `401`, the bug likely lies in the SID/session store, not Secure blocking the cookie.

### 2.2. HTTP over loopback/localhost is a special case

Some browsers treat `http://localhost` as a development exception for certain secure-context/cookie rules, so **results on localhost cannot definitively predict production behavior**. Support varies across browsers, `localhost`, `127.0.0.1`, IPv6 loopback, custom hostnames, and versions.

When testing real systems, use **an HTTPS hostname with a valid certificate**. Never design a login policy that relies on loopback exceptions.

## 3. Why Secure is essential: protecting bearer credentials from plain HTTP

Many applications use cookies containing an **opaque session ID**:

```http
Set-Cookie: __Host-sid=random-opaque-string; Path=/; Secure; HttpOnly; SameSite=Lax
```

The backend may store:

```text
random-opaque-string -> {
    userId: "u42",
    authenticatedAt: ...,
    expiresAt: ...,
    revoked: false
}
```

Anyone holding a valid SID can attempt to reuse it if the system treats the SID as a bearer credential. Over unencrypted HTTP, an attacker positioned to observe/alter traffic can **read or tamper with** data in transit, including Cookie if sent by the client.

`Secure` reduces risk by preventing compliant user agents from sending that cookie over plain HTTP. However, protecting the entire message and endpoint requires **properly configured TLS/HTTPS**.

### 3.1. Defining three distinct protection layers

| Layer | Question to Answer | Primary Mechanism |
|---|---|---|
| **Transport channel** | Can data be read/altered en route to the endpoint? | HTTPS/TLS, certificate validation, transport configuration |
| **Cookie selection** | Will the browser attach the SID to insecure HTTP requests? | `Secure` on the cookie |
| **Authentication/authorization** | Is the SID valid, unexpired, and is the user permitted? | Server session/token validation + authorization |

**Never equate `Secure` = complete TLS.** A cookie attribute does not create encryption; TLS does that for bytes on the connection. Nor does `Secure` verify the `admin` role or resource read permissions.

### 3.2. Secure does not protect an already-stolen token

If an SID leaks through logs, databases, extensions, a compromised device, or server compromise, someone holding the SID can send it **over HTTPS** and satisfy the browser's Secure check. You need token entropy, session expiry, revocation/rotation, monitoring, and access controls.

### 3.3. A cookie is not an unforgeable identity

A programmatic HTTP client can send:

```http
GET /admin HTTP/1.1
Host: app.example.com
Cookie: sid=made-up-value

```

`Secure` is a user-agent attribute, **not a cryptographic signature over the cookie value**. The server must check the SID against a trusted source; having `Cookie` does not prove a user logged in.

## 4. What does HTTPS/TLS protect vs what does Secure protect?

Properly configured standard TLS protects **confidentiality and integrity** of data on the encrypted connection segment, while authenticating the server via certificate validation. Cookies are part of HTTP headers, so when sent over HTTPS, the `Cookie` header travels inside the TLS-protected stream.

`Secure` does not:

- Issue TLS certificates for a hostname.
- Fix an expired, invalid, or hostname-mismatched certificate.
- Automatically upgrade every `http://` URL to `https://`.
- Force every application request to use HTTPS.
- Encrypt cookies on disk/in backups/in browser storage.
- Prevent an HTTPS server or reverse proxy from receiving and reading the Cookie value.
- Prevent browsers from storing another cookie without `Secure`.
- Stop a user or custom HTTP client from intentionally sending the same SID over another channel.
- Replace session validation/authorization, CSRF protection, or logging controls.

### 4.1. "Securing a connection" differs from "securing every hop"

A system may span multiple segments:

```mermaid
flowchart LR
    B["Browser"] -->|"HTTPS/TLS"| E["CDN / Load Balancer"]
    E -->|"Internal HTTPS or HTTP"| A["Application Server"]
    A -->|"Internal transport"| D["Session Store / Database"]
```

`Secure` governs the browser selecting the cookie for the HTTPS connection to the **CDN/load balancer**. When TLS terminates at the proxy, the proxy **decrypts headers** and may forward them to the application server over internal HTTP. Therefore:

- Never conclude every hop is encrypted just because the browser uses HTTPS.
- Evaluate trust boundaries, service-to-service TLS/mTLS if needed, firewalls, network segmentation, and logging hygiene.
- Never log Cookie/Set-Cookie containing SIDs at proxies or backends in uncontrolled plaintext.

### 4.2. SNI, ALPN, and URL scheme do not create automatic sessions

The TLS handshake can use SNI and ALPN to choose hostname/protocol; HTTP/2 and HTTP/3 also feature connection multiplexing/coalescing. Yet **cookie selection relies on request URL/cookie policy, not assuming "same socket = same user."**

## 5. Secure cookies still need accurate Domain, Path, and lifetime

A cookie set as:

```http
Set-Cookie: sid=A; Path=/checkout; Max-Age=1800; Secure; HttpOnly; SameSite=Lax
```

from `https://shop.example.com` is host-only, eligible only for host `shop.example.com` and request paths matching `/checkout` during the requested lifetime over a sufficiently secure connection.

| Request URL | Can Be Sent? | Blocking Condition If Not |
|---|---|---|
| `https://shop.example.com/checkout` | Possibly | Other policies |
| `https://shop.example.com/checkout/step-2` | Possibly | Other policies |
| `https://shop.example.com/checkout2` | No | Path-match fails |
| `https://shop.example.com/profile` | No | Path mismatch |
| `https://api.example.com/checkout` | No | Host-only host mismatch |
| `http://shop.example.com/checkout` | No over plain HTTP | Secure requires secure channel |
| `https://shop.example.com/checkout` after 31 min without refresh | Usually no | Max-Age ~30 minutes |

**Never "fix" Path/Domain errors by removing `Secure`.** Each attribute is a separate check; diagnose using the request URL and cookie jar.

### 5.1. Secure Domain cookies still go to multiple HTTPS subdomains

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; Max-Age=2592000
```

When set from a valid host, the cookie can reach `https://app.example.com` and `https://docs.example.com` if other conditions hold. Yet `Secure` **does not confine it to a single host**. For session IDs, a broad Domain can expose secrets to servers that do not need them.

### 5.2. Secure does not use port as a boundary

`https://app.example.com:443` and `https://app.example.com:8443` are two **origins with different ports**, yet cookies do not split by port like origins. A host-only `Secure; Path=/` cookie can be selected by the browser for both HTTPS ports if other conditions hold. Never use ports to isolate applications with differing trust levels.

### 5.3. Expires/Max-Age are independent of Secure

`Max-Age=3600` only governs a ~1-hour lifetime; `Expires` sets an absolute timestamp. A Secure cookie can still expire or be deleted early by the browser. An unexpired cookie is still withheld if the scheme/channel is insecure.

## 6. Secure is not HttpOnly, SameSite, or a cookie prefix

| Attribute / Mechanism | Primary Concern | Limitation |
|---|---|---|
| **`Secure`** | Blocks sending cookie over insecure channels | Does not stop JS reading if HttpOnly is missing |
| **`HttpOnly`** | Restricts JS reading/modifying via document.cookie | Does not stop XSS from sending authenticated requests |
| **`SameSite=Lax/Strict`** | Restricts sending in cross-site contexts | Does not replace CSRF protection |
| **`SameSite=None; Secure`** | Allows considering in cross-site contexts | Third-party cookie policies may still block |
| **`Path`/`Domain`** | Restricts eligible URL/host | Does not replace authentication/authorization |
| **`Max-Age`/`Expires`** | Governs cookie storage lifetime | Does not replace server-side TTL/revocation |
| **`__Secure-`** | Requires Secure and secure context in supporting UAs | Does not require host-only |
| **`__Host-`** | Requires Secure, Path=/, and no Domain | Does not itself authenticate users |
| **HSTS** | UA policy upgrading HTTP requests to known host | Does not verify permissions or replace cookie flags |
| **HTTPS/TLS** | Connection encryption/authentication | Does not decide business logic or cookie lifetime |

### 6.1. Secure + HttpOnly complement, not replace, each other

```http
Set-Cookie: sid=opaque-id; Secure; HttpOnly; Path=/; SameSite=Lax
```

- `Secure`: browser withholds SID from plain insecure HTTP.
- `HttpOnly`: JS scripts cannot read SID via `document.cookie`.
- `SameSite`: browser limits certain cross-site requests.
- Server: must still verify SID, expiry/revocation, and authorization.

XSS running on the origin can still trigger same-origin requests carrying browser-attached cookies when eligible; `HttpOnly` does not render XSS harmless.

### 6.2. SameSite=None usually requires Secure

Many modern browsers require cookies with `SameSite=None` to **include `Secure`** to be accepted:

```http
Set-Cookie: widget=opaque-id; Path=/; SameSite=None; Secure; HttpOnly
```

If Secure is omitted:

```http
Set-Cookie: widget=opaque-id; Path=/; SameSite=None
```

the cookie can be rejected. However, **setting SameSite=None; Secure still does not force browsers to send the cookie in every third-party iframe** due to privacy restrictions and partitioning.

## 7. Cookie prefixes __Secure- and __Host- combined with Secure

```http
Set-Cookie: __Secure-auth=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

In browsers supporting prefix rules:

- **`__Secure-`** requires `Secure` and must be set from an appropriate secure context. A valid `Domain` is still allowed.
- **`__Host-`** requires `Secure`, `Path=/`, **no `Domain`**, and a secure issuing source. The goal is binding the cookie to the origin host and root Path.

Wrong for `__Host-`:

```http
Set-Cookie: __Host-sid=x; Domain=example.com; Path=/; Secure
Set-Cookie: __Host-sid=x; Path=/admin; Secure
Set-Cookie: __Host-sid=x; Path=/; HttpOnly
```

### 7.1. Prefixes are not cryptographic signatures

The name `__Host-sid` does not prove the cookie value was unaltered, the session was unrevoked, or the user has permission. A custom client can send `Cookie: __Host-sid=whatever`. The server still verifies credentials against a trusted source.

### 7.2. Host-only and Domain are architectural choices

Without `Domain`, the cookie is stored **host-only** for the issuing host. `Domain=app.example.com` **is not host-only**, even if equal to the current hostname; it can cover subdomains of `app.example.com` per domain-match. `Secure` addresses only the channel condition, **not narrowing Domain**.

## 8. Protecting connections before HTTPS: HTTP → HTTPS redirects and HSTS

A site might receive an initial request to `http://app.example.com` and return:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.com/

```

The browser can then request HTTPS; upon reaching the destination, eligible Secure cookies **can be sent**. However, the initial HTTP request still happened over an unencrypted connection, exposing it to observation/modification (and you cannot assume an attacker allows the redirect to reach the right target).

### 8.1. HSTS reduces downgrade risks

Once a site serves valid HTTPS, the server can emit:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000; includeSubDomains

```

HSTS-aware user agents remember the policy and automatically upgrade matching HTTP requests to HTTPS for the learned duration. Remember:

1. The HSTS header must be received over a **properly authenticated HTTPS connection** to be trusted per rules.
2. HSTS does not fully protect the **very first HTTP visit** before the browser learns the policy, absent preloading or equivalent prior state.
3. `includeSubDomains` affects all subdomains; enable it only when every related host supports HTTPS and that policy.
4. `max-age` in `Strict-Transport-Security` **differs from** cookie `Max-Age` and from HTTP cache `Cache-Control: max-age`.
5. HSTS does not replace `Secure` on cookies; **use them together** to protect transport and sending conditions.

### 8.2. HSTS preload is not automatic

A host can be submitted to certain browsers' preload lists if it meets their policies; never assume every HSTS host is preloaded. Never configure `includeSubDomains`/`preload` if any subdomains lack HTTPS or have legacy HTTP dependencies.

## 9. HTTPS → HTTP redirects: Secure cookie stops, yet other data stays at risk

An HTTPS endpoint might respond:

```http
HTTP/1.1 302 Found
Location: http://app.example.com/legacy

```

If the browser follows to insecure HTTP, **the Secure cookie is not sent in that HTTP request**. However:

- URL path/query can leak over HTTP if containing sensitive data.
- Certain non-Cookie request bodies/headers can leak depending on redirect mechanics.
- HTTP responses can be tampered with, sending the user to an unintended destination.
- Other auth mechanisms (e.g., app-attached tokens) can still leak if the client is misdesigned.
- Browsers may block mixed content or apply HSTS/upgrades; exact behavior varies by client/context.

**Secure cookies do not make downgrade redirects safe.** Use HTTPS end-to-end and avoid redirecting from HTTPS to HTTP in credentialed flows.

### 9.1. Method matters when following redirects

| Status | Semantic Note When Following |
|---|---|
| `301`, `302` | Legacy compatibility rules for POST in some clients |
| `303 See Other` | Typically switches to GET to read result after POST |
| `307 Temporary Redirect` | Preserves method and body when following |
| `308 Permanent Redirect` | Preserves method and body; permanent move |

If a `POST` carrying a password/sensitive body receives `307/308` to an HTTP URL, unchecked auto-following can leak the body **even though the Secure cookie was withheld**. Verify target scheme/host before automatically following redirects for unsafe methods.

## 10. Secure cookies are not sent to every HTTPS host

`Secure` does not let a cookie bypass **Domain** or **Path**. For example, a response from `https://auth.example.com` contains:

```http
Set-Cookie: sid=idp-session; Path=/; Secure; HttpOnly; SameSite=Lax
```

The cookie without Domain is host-only for `auth.example.com`. The response may also redirect:

```http
HTTP/1.1 303 See Other
Location: https://app.example.com/account

```

The browser **does not automatically send** auth's host-only cookie to app, even though both are HTTPS and same-site. An SSO flow must establish a separate session on app or use an intentional sharing mechanism under a threat model.

### 10.1. Secure Domain cookies still have boundaries

`Set-Cookie: lang=vi; Domain=example.com; Secure; Path=/` can be selected for matching HTTPS subdomains, yet not for `notexample.com` or unrelated hosts.

### 10.2. Path is not authorization

`Path=/admin` means normal browsers do not attach the cookie to `/public`, yet a custom HTTP client can still send any `Cookie` string. The server must verify user/role/ownership; never rely on Path or Secure as proof of permission.

## 11. Localhost contexts and development/test environments

On localhost, browsers may apply exceptions for Secure cookies, secure contexts, or mixed-content policies. This helps development, yet easily leads to deployment surprises.

| Situation | Recommendation |
|---|---|
| `http://localhost:8080` in a lab | Document browser/version and exception; never apply to production |
| `http://127.0.0.1:8080` | Test separately; never assume identical to localhost |
| `http://app.test` pointing to 127.0.0.1 | Never assume custom hostnames get the localhost exception |
| `https://app.local.test` with trusted cert | Better for labs simulating production HTTPS |
| Production `https://app.example.com` | Valid TLS, Secure/HttpOnly/SameSite, session validation |
| Using cURL `-k` to skip cert checks | **Never use as a safety baseline** for production |

**Never fix localhost issues by shipping insecure session cookies without Secure to production.** Instead, set up lab HTTPS, a proper reverse proxy, or a controlled dev-only policy split.

### 11.1. Secure contexts and cookie rules are not the exact same API

Browsers define *potentially trustworthy origins* for certain Web APIs; Secure cookies also follow dedicated cookie rules and per-user-agent exceptions. Never claim every origin considered trustworthy by a Web API behaves identically for Set-Cookie Secure. Test target browsers and hostnames.


## 12. Setting Secure cookies: HTTPS origin and user agent policy

Modern browsers generally refuse to let responses from **insecure HTTP** websites set `Secure` cookies normally (localhost exceptions may exist). For example, from `http://app.example.com`:

```http
HTTP/1.1 200 OK
Set-Cookie: sid=opaque-id; Secure; HttpOnly; Path=/

```

**Do not expect this cookie to be stored as a valid Secure cookie.** A browser may report in DevTools that Set-Cookie was blocked due to an insecure origin. If a non-browser client accepts it, that does not prove production browsers will.

### 12.1. Creating Secure cookies from an HTTPS server

A sound sequence:

```text
1. Browser calls https://app.example.com/login.
2. TLS connects to an authenticated endpoint.
3. Server verifies login credentials.
4. Server emits Set-Cookie: __Host-sid=...; Path=/; Secure; HttpOnly; SameSite=Lax.
5. Browser accepts cookie (if no other policy blocks it).
6. Eligible HTTPS /account requests get Cookie attached by browser.
7. Server checks SID and resource permissions before returning data.
```

### 12.2. Secure does not guarantee absolute cookie store integrity

Historically, cookie mechanisms have integrity limits: an attacker able to tamper with HTTP traffic or control a low-trust subdomain could try **injecting or shadowing a same-named cookie**. Modern browsers add defenses restricting insecure origins from overwriting Secure cookies, yet never assume every version/client provides identical protection.

Reduce risk by combining:

- Default HTTPS and appropriate HSTS to prevent downgrades.
- `Secure` and `HttpOnly` for session cookies.
- Host-only/`__Host-` cookies where architecture allows.
- Subdomain control and avoiding broad domain cookies.
- Rotating SIDs after login/privilege changes and validating sessions server-side.
- Never relying on the order of duplicate-named cookies to identify users.

**A single `Secure` attribute does not turn a cookie into cryptographically signed data or an absolute security boundary.**

## 13. HTTPS terminating at a reverse proxy: app must still emit Secure Set-Cookie

Common architecture pattern:

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as HTTPS Edge / Load Balancer
    participant A as Backend App
    B->>E: POST https://app.example.com/login over TLS
    E->>A: Forward request, possibly over internal HTTP
    Note over A: App must reliably know external scheme is HTTPS
    A-->>E: 303 + Set-Cookie sid; Secure; HttpOnly
    E-->>B: 303 + Set-Cookie over HTTPS
    B->>E: GET https://app.example.com/account + Cookie sid
    E->>A: Forward request with Cookie per policy
    A-->>E: 200 if session valid and authorized
    E-->>B: 200 + representation
```

Common pitfall: the backend receives an HTTP connection from the load balancer, infers `request.isSecure() == false`, and emits a session cookie **without Secure**, even though the user actually visited the site over HTTPS. Consequently, the cookie can later be sent if the client visits an HTTP URL for that host, if other attributes allow.

### 13.1. Configuring cookies on the backend

Depending on the framework, **proactively configure session cookies as Secure** for production or ensure the external scheme is identified via a **trusted** reverse proxy.

Logical flow example:

```text
Incoming browser request: https://app.example.com/login
        |
TLS terminates at trusted edge
        |
Internal request to app: http://backend:8080/login
        |
App returns:
    Set-Cookie: __Host-sid=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
        |
Edge forwards Set-Cookie unchanged over HTTPS
```

**The client still receives Set-Cookie on an HTTPS response**, even if the app–proxy hop uses internal HTTP. Whether internal hops need TLS/mTLS depends on trust boundaries and system requirements; never assume internal HTTP is automatically safe everywhere.

### 13.2. X-Forwarded-Proto and header provenance

A reverse proxy can pass external scheme information via:

```http
X-Forwarded-Proto: https
```

However, this is a **header clients can forge if the app blindly trusts input headers**. Use it only with a clear proxy trust policy: the edge **strips/overwrites** untrusted client values, the backend accepts traffic only from trusted proxies, and the framework has proxy trust configured properly.

Flawed logic:

```text
If X-Forwarded-Proto == "https", regardless of where request came from:
    skip connection/proxy trust checks
```

Better logic:

```text
If connection comes from a trusted edge and edge validated external TLS:
    use canonical forwarded scheme set by edge
    while still enforcing server-side cookie security policy
```

### 13.3. Never "fix" by dropping Secure

If cookies fail to store in production, the root cause may be an HTTP external URL, edge configuration, wrong-scheme redirect, or browser rejection of Set-Cookie. **Never remove Secure to mask the bug.** Find the root cause and configure HTTPS/proxy/session cookies consistently.

## 14. Jakarta Servlet: emitting Secure/HttpOnly cookies

Example helper **illustrating attribute configuration**—it does not generate SIDs or replace production session management:

```java
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServletResponse;

public final class SessionCookieWriter {
    private SessionCookieWriter() {}

    // sid must be generated/verified by a secure session manager.
    public static void writeSessionCookie(
            HttpServletResponse response, String sid) {

        Cookie cookie = new Cookie("__Host-sid", sid);
        cookie.setPath("/");
        cookie.setSecure(true);    // Secure in Set-Cookie
        cookie.setHttpOnly(true);  // HttpOnly in Set-Cookie
        cookie.setAttribute("SameSite", "Lax"); // Jakarta Servlet 6.0+
        // Do not call setDomain to preserve host-only per __Host-.
        response.addCookie(cookie);
    }

    public static void clearSessionCookie(
            HttpServletResponse response) {

        Cookie cookie = new Cookie("__Host-sid", "");
        cookie.setPath("/");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);
        cookie.setMaxAge(0); // Deletes at browser, does not revoke SID on server.
        cookie.setAttribute("SameSite", "Lax");
        response.addCookie(cookie);
    }
}
```

When a browser receives the matching HTTPS response, the equivalent header is:

```http
Set-Cookie: __Host-sid=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

### 14.1. Container-managed session cookies

When using `HttpSession`, the servlet container typically manages the session cookie such as `JSESSIONID`. Never manually create a conflicting cookie with the same name. Configure session cookie attributes in the container/framework:

- `Secure` always enabled on production HTTPS.
- `HttpOnly` for session IDs.
- `SameSite` per app flow/CSRF needs.
- `Path` and Domain/host-only per architecture.
- Idle/absolute timeouts and backend invalidation.
- Rotate session ID when transitioning anonymous → authenticated.

Support for configuring `SameSite`, prefixes, cookie names, and related APIs varies by Servlet/container version; check documentation for your framework.

### 14.2. Never treat a Secure cookie as authentication proof

In Servlet, `request.getCookies()` returns only received name/value pairs. The app must verify the session or check the framework's authentication context; it **cannot know for certain the browser sent the Cookie over TLS solely from the cookie's name**. An HTTP client can craft request headers directly.

## 15. Java 11+ HttpClient: receiving Set-Cookie and sending Cookie

`java.net.http.HttpClient` can use `CookieManager` to store/select cookies. The example below demonstrates HTTPS without manually concatenating Cookie requests:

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

public class SecureCookieClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        CookieManager jar = new CookieManager(
                null, CookiePolicy.ACCEPT_ORIGINAL_SERVER);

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
                        "{\"user\":\"student\",\"password\":\"demo-only\"}",
                        StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> loginResponse = client.send(
                login, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Login status: " + loginResponse.statusCode());
        // Never log Cookie, Set-Cookie, SID, or passwords.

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
                account, HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8));

        System.out.println("Account status: " + result.statusCode());
        if (result.statusCode() == 401) {
            System.out.println("Session missing/expired/invalid.");
        } else if (result.statusCode() == 403) {
            System.out.println("Insufficient permission for resource.");
        }
    }
}
```

**Analysis:**

1. `.cookieHandler(jar)` attaches the cookie store to the client; never manually attach SID via `.header("Cookie", ...)`.
2. `https://` is the request scheme; Java HTTP client uses TLS and certificate validation per proper configuration.
3. `Redirect.NEVER` isolates the 303 response to inspect Set-Cookie before creating the next GET.
4. `CookieManager` and `CookiePolicy` are Java mechanisms, **not promising to replicate all modern browser cookie rules** (prefixes, SameSite, partitioning, third-party blocking, localhost).
5. `401`/`403` do not prove Secure blocked the cookie; inspect redacted request headers and session validation.
6. `IOException` can happen before any HTTP response, leaving no status to evaluate.

**Never replace Java's trust manager with "trust all certificates" just to make a demo run.** A TLS connection without proper server verification defeats credential protection.

### 15.1. Java HttpCookie secure flag

In the Java library you can inspect/set flags on a cookie object:

```java
import java.net.HttpCookie;

public final class CookieFlagDemo {
    public static void main(String[] args) {
        HttpCookie cookie = new HttpCookie("theme", "dark");
        cookie.setSecure(true);
        cookie.setHttpOnly(true);

        System.out.println(cookie.getSecure());   // true
        System.out.println(cookie.isHttpOnly());   // true
    }
}
```

This is a Java `HttpCookie` representation, **not a guarantee browsers will store/send the cookie**. Browsers enforce extra security and privacy policies, while servers must check permissions independently.

## 16. Browser Fetch, CORS, and Secure cookies between frontend and API

Suppose an SPA at `https://app.example.com` calls API `https://api.example.com`:

```javascript
const response = await fetch("https://api.example.com/account", {
  method: "GET",
  credentials: "include",
  headers: {
    Accept: "application/json"
  }
});

if (!response.ok) {
  throw new Error("API status: " + response.status);
}
const account = await response.json();
```

For the API's host-only cookie to be sent, the cookie **must be issued by the API host or placed in a scope validly covering the API**. `Secure` requires HTTPS, yet **HTTPS does not turn app's host-only cookie into an API cookie**.

For credentialed cross-origin responses, the backend typically needs:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

**Never use `Access-Control-Allow-Origin: *`** to let frontend scripts read credentialed responses under standard CORS. Successful CORS does not mean the SID is valid or the user is authorized.

### 16.1. Credentials mode does not override Secure

`credentials: "include"` is only one condition. If the request URL is `http://api.example.com` over ordinary insecure connections, a Secure cookie **is not sent**, even with `include`. If the API runs HTTPS yet Path/Domain mismatch, the cookie is also withheld.

### 16.2. Same-site vs same-origin

`https://app.example.com` and `https://api.example.com` have different origins yet can be same-site. That **does not** require every cross-origin API cookie to set `SameSite=None`: a `SameSite=Lax` cookie can be sent on eligible same-site requests. However, CORS still needs to be configured for cross-origin browser Fetch.

### 16.3. Preflight does not authenticate the user

A browser may send an `OPTIONS` CORS preflight before a PATCH/POST using custom headers. A `204` preflight response **does not mean the actual operation ran or the session cookie is valid**. Browsers have a separate preflight cache via `Access-Control-Max-Age`; it differs from HTTP response caching and cookie lifetime.

### 16.4. Browser scripts cannot read Set-Cookie

In the browser Fetch API, `Set-Cookie` is a **forbidden response-header name**. Hence:

```javascript
const response = await fetch("/account", {
  credentials: "same-origin"
});
console.log(response.headers.get("Set-Cookie")); // null in browser Fetch
```

**`null` does not mean the cookie was not stored.** Use Network/Storage DevTools to inspect blocked-cookie reasons. `HttpOnly` prevents reading session cookies via `document.cookie` yet does not stop browsers from attaching eligible request Cookies automatically.

## 17. Client-side JavaScript and the limits of Secure

On an HTTPS page, frontend JavaScript can set a non-HttpOnly preference cookie:

```javascript
// Preference only; never set secret session tokens here.
document.cookie = "theme=dark; Path=/; Secure; SameSite=Lax";
```

This cookie has Secure, yet **if HttpOnly is missing**, JavaScript within the permitted document can read its value via `document.cookie` (per scope/policy). Therefore **`Secure` does not mean "unreadable by JS."**

Session cookies should be created by the server/framework with HttpOnly when appropriate. JavaScript `document.cookie` cannot set HttpOnly under standard web APIs.

### 17.1. XSS can still act via HTTP requests

Even when an SID has Secure + HttpOnly, malicious script running on the origin via XSS can call same-origin endpoints; the browser automatically attaches cookies when eligible. Prevent XSS with context-aware escaping/templating, avoiding injection, proper CSP, and authorization/CSRF controls.

### 17.2. Secure cookies do not prevent a server from seeing the value

A server at an HTTPS endpoint receives a request containing:

```http
Cookie: __Host-sid=opaque-id
```

The server reads the value to look up the session. That is **intended functionality**. Protect server logs and source code rather than trying to "hide the SID from the backend" using Secure.

## 18. CSRF: Secure does not mean the user intended the action

A `Secure` cookie is an **ambient credential** automatically attached by browsers on eligible HTTPS requests. An attacker can try triggering a request from another site without needing to read the SID value; `Secure` does not know whether the user intended the operation.

### 18.1. Protecting unsafe requests

- Keep GET/HEAD and safe-defined methods free of user-initiated write actions.
- Use CSRF tokens or equivalent protections for cookie-based authentication.
- Consider SameSite, Origin/Referer checks, and Fetch Metadata headers as defense-in-depth layers.
- Check permissions against the resource/tenant, not just "has cookie."
- Never treat CORS as a replacement for CSRF protection: an external page can trigger certain requests without reading responses.

### 18.2. A dangerous GET endpoint

```http
GET /orders/42/cancel HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

If this request actually cancels an order, the application designed a **GET with side effects violating safe semantics**. Browsers can send Lax cookies on certain top-level cross-site navigations using safe methods. `Secure` only checks the channel; it does not prevent that scenario.

## 19. Secure cookies and caching/logging at HTTPS proxies

A reverse proxy or CDN receiving HTTPS requests sees the Cookie after TLS termination:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: __Host-sid=opaque-id

```

Risks arise if:

- Access logs record raw `Cookie`/`Set-Cookie` containing real SIDs.
- Observability/tracing captures sensitive headers without redaction.
- Shared CDNs cache user A's response and return it to user B due to wrong cache keys/policies.
- Edge TLS termination sends plaintext headers over an insufficiently trusted internal network.

### 19.1. Personal responses need explicit cache policies

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"userId":"u42","displayName":"Linh"}
```

`private` stops shared caches from storing per rules; `no-store` forbids caches from storing the request/response. `Secure` **does not control HTTP cacheability**; `Set-Cookie` being present also does not automatically make every response completely uncacheable.

### 19.2. A Cookie header does not automatically block shared caches

A `GET` with `Cookie` does not guarantee every CDN skips caching. Consider Cache-Control, Vary, Authorization, status, cache keys, and system behavior. Never treat a "Secure session cookie" as protection against leaking representations via caches.

### 19.3. Encryption between proxy and origin

If a CDN/edge connects to the origin over HTTP, `Secure` does not protect that hop. For systems handling sensitive data, evaluate origin HTTPS, mTLS if appropriate, secrets in logs, and edge system access controls.

## 20. Secure and content negotiation: content does not automatically depend on channel

A preference cookie:

```http
Set-Cookie: locale=vi; Domain=example.com; Path=/; Secure; SameSite=Lax
```

An HTTPS request to `docs.example.com` may carry:

```http
GET /help HTTP/1.1
Host: docs.example.com
Accept: text/html
Accept-Language: en-US,en;q=0.8
Cookie: locale=vi

```

The server can use the locale cookie to select Vietnamese instead of Accept-Language, **per application contract**. For example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Cache-Control: private, max-age=60
Vary: Accept-Language, Cookie

<html><body>Guide</body></html>
```

If a user visits over plain HTTP and the cookie has Secure, the cookie is withheld; the server might choose another language. Yet **this is not a safe way to design content negotiation**: enforce HTTPS sitewide and consider dedicated language URIs for public/cacheable content.

## 21. HTTP/1.1, HTTP/2, HTTP/3: Secure depends on channel, not the HTTP/x label

The HTTP semantics of `Set-Cookie`/`Cookie` hold across versions:

| Version | Transport Type | What `Secure` Requires |
|---|---|---|
| HTTP/1.1 | Request/response headers/body; over HTTP or HTTPS | Cookie sent only on channel considered secure by UA |
| HTTP/2 | Pseudo-headers, HEADERS/DATA frames, multiplexed streams | Browsers use HTTPS in practice for web traffic; cookie policy still applies |
| HTTP/3 | HTTP streams over QUIC, paired with QUIC/TLS transport security | Cookie policy still applies by scheme/channel |
| h2c / cleartext HTTP/2 in some environments | HTTP/2 without TLS | **Never assume it is a secure channel just because version is 2** |

**HTTP version does not replace HTTPS.** A plaintext HTTP/2 connection does not automatically qualify to carry Secure cookies merely for using protocol version 2.

### 21.1. Illustrative HTTP/2 pseudo-headers

```text
:method = GET
:scheme = https
:authority = app.example.com
:path = /account
cookie = __Host-sid=opaque-id
```

`:scheme` belongs to the request URL; the browser must check connection security and cookie scope. Connection reuse/multiplexing never merges user sessions.

### 21.2. HTTP/3 QUIC does not mean keeping a login session

QUIC connection IDs belong to transport, **not login session IDs**. A browser switching networks/connections while retaining its cookie jar can keep sending Cookie on matching HTTPS requests; conversely, a client that stores no cookies can send new requests with no app session.

## 22. Network errors, HTTP status, and cookies: three causes to separate

When login or GET `/account` fails, inspect the full HTTP outcome:

| Symptom | Has HTTP Response/Status? | Possible Interpretation |
|---|---|---|
| `401 Unauthorized` | Yes | Missing/wrong/invalidated credential |
| `403 Forbidden` | Yes | Insufficient permission for resource |
| `400 Bad Request` | Yes | Syntax/request contract error |
| `431 Request Header Fields Too Large` | Yes | Headers too large, possibly too many cookies |
| `502 Bad Gateway` | Yes | Gateway/upstream error |
| `504 Gateway Timeout` | Yes | Gateway timeout; origin may have processed |
| DNS failure | No | Host failed to resolve |
| TLS certificate failure | Usually no trusted HTTP response | Secure connection failed |
| TCP reset/QUIC transport error | Possibly none | Must not fabricate a status code |
| CORS error in JS | Server may have responded yet script cannot read | Need Network/Origin/credentials diagnostics |

**A cookie withheld** due to insecure HTTP is one cause, **a session rejected by the server** is another, and **a failed TLS handshake** is a connection-layer error. Never fix all of them by turning off Secure.

### 22.1. A POST timeout does not mean the transaction failed

```mermaid
sequenceDiagram
    participant C as Client
    participant E as Gateway
    participant S as App Server
    participant D as Database
    C->>E: POST /orders (HTTPS + Cookie sid)
    E->>S: Forward request
    S->>D: Commit order O-101
    D-->>S: Success
    S--xE: Response timeout/lost
    E-->>C: 504 Gateway Timeout
    C->>E: Retry POST with same Cookie sid
    E->>S: Forward again
    S->>D: May create order O-102
```

Cookies identify the caller, **not an idempotency key**. You need operation IDs/Idempotency-Key per contract, unique constraints, or a reconciliation endpoint before retrying requests with side effects. `Secure` cannot prevent duplicate transactions.

## 23. Checklist for evaluating a production system

1. Do all public URLs use **HTTPS** with trusted certificates and matching hostnames?
2. Do session/refresh/remember-me cookies all have `Secure` and required attributes?
3. Does the backend behind a reverse proxy emit Secure Set-Cookie **even when internal connections are HTTP**?
4. Is proxy trust/`X-Forwarded-Proto` configured to prevent spoofing?
5. Is HSTS sensible across the whole domain/subdomains, accounting for first visits and preload?
6. Do redirects ever downgrade `https://` to `http://` during login, callbacks, checkout, or file downloads?
7. Different ports on the same host can receive the cookie; are any trust boundaries broken?
8. Are sensitive SIDs host-only/`__Host-` rather than overly broad Domains?
9. Do `HttpOnly` and `SameSite` align with auth/CSRF models? Is CSRF protection present for unsafe requests?
10. Are server-side expiry, revocation, session rotation, and per-request authorization enforced?
11. Are Cookie/Set-Cookie logging and masking restricted in CDNs/APMs?
12. Do personal responses have proper cache policies, cache keys, and Vary?
13. For cross-origin frontend–API setups, are cookie ownership, credentials mode, and CORS configured correctly?
14. Has testing run in real browsers on production-like hostnames, not just cURL/localhost?
15. Are HTTP statuses `401/403`, CORS errors, TLS exceptions, and cookie blocked reasons distinguished?
16. Are rollback/certificate renewal processes in place so incidents never tempt disabling TLS/Secure?

**The security goal is keeping credentials on a secure transport and managing them properly throughout their lifecycle**, not merely seeing the word Secure in a header and declaring the system complete.


## 24. Practicing with cURL: observing Set-Cookie, HTTPS, and redirects

The host `app.example.com` here illustrates **syntax only**, without claiming endpoints exist. Test only on authorized lab systems. Cookie jars can hold SIDs, so **never upload raw jars/logs to Git, tickets, or chat**.

### 24.1. Checking HTTPS and response headers

```bash
curl -i 'https://app.example.com/login'
```

`-i` prints response headers and body (if any). Inspect status, `Set-Cookie`, `Location`, `Cache-Control`, and `Strict-Transport-Security`. Not every `GET /login` returns Set-Cookie.

If you want to inspect headers only via HEAD:

```bash
curl -I 'https://app.example.com/login'
```

`-I` sends **HEAD** (not GET) and receives only headers. Servers are not required to emit identical cookies on GET/HEAD per application logic, though HEAD shares response semantics with GET and omits the response body. `-i` only prints response headers and **does not change the method**.

### 24.2. Saving a cookie jar from a login response

```bash
# Synthetic data; use only in authorized labs.
curl -i \
  --cookie-jar secure-cookies-lab.txt \
  -H 'Content-Type: application/json' \
  --data-binary '{"user":"student","password":"demo-only"}' \
  'https://app.example.com/login'
```

`--data-binary` usually selects POST; `--cookie-jar` writes cURL-accepted cookies to the file when the request finishes. **Real credentials on the command line can leak via shell history/process lists** and require secure input in production.

### 24.3. Resending cookies from the jar to an HTTPS URL

```bash
curl -i \
  --cookie secure-cookies-lab.txt \
  'https://app.example.com/account'
```

`--cookie` with a file path tells cURL to read the cookie jar and select cookies according to URL, expiry, Secure, and rules supported by **cURL**.

If the server renews cookies in the response, update the jar with both options:

```bash
curl -i \
  --cookie secure-cookies-lab.txt \
  --cookie-jar secure-cookies-lab.txt \
  'https://app.example.com/account'
```

### 24.4. Observing redirects and blocking downgrades to HTTP

In a lab, `--location` tells cURL to follow redirects. Restrict redirects to HTTPS only:

```bash
curl -i --location \
  --max-redirs 5 \
  --proto-redir '=https' \
  --cookie secure-cookies-lab.txt \
  'https://app.example.com/account'
```

The `--proto-redir '=https'` option limits allowed redirect destination schemes in supporting cURL versions; it **does not replace verifying the intended host/URI before sensitive requests**. When using `--location` with POST/307/308, avoid automatically sending bodies or credentials to untrusted hosts.

### 24.5. Never use -k or --insecure to "fix" TLS

A command like:

```bash
# DO NOT use in production security testing:
curl --insecure 'https://app.example.com/account'
```

bypasses a critical part of TLS certificate validation. Getting a `200` status does not prove the channel is securely authenticated. Fix the certificate, trust store, hostname, or lab environment rather than disabling verification.

### 24.6. Be careful with verbose logs

```bash
curl -v --max-time 10 \
  --cookie secure-cookies-lab.txt \
  'https://app.example.com/account'
```

`-v` can print `Cookie`, `Set-Cookie`, and `Authorization`, exposing SIDs. If sharing an error report, include only status, hostname, method, timings, blocked reasons, and **redacted** headers.

### 24.7. cURL differs from a browser

cURL lacks a browser's CORS model and does not necessarily apply SameSite, third-party blocking, partitioning, HSTS history, or localhost exceptions like browsers do. **cURL sending a cookie does not guarantee Chrome/Safari/Firefox will send it inside an iframe or cross-origin fetch.**

On Windows PowerShell 5.1, use `curl.exe` if `curl` is a different alias; `\` line continuations in examples are Unix shell syntax.

## 25. Browser DevTools: finding where a Secure cookie got blocked

With modern browsers, use **Network** alongside **Application/Storage → Cookies** (UI names vary by browser).

### 25.1. 10-step workflow

1. Open **Network** before visiting login; enable preserve log across redirects if needed.
2. Select the response containing `Set-Cookie`; note whether **Request URL** starts with `https://` or `http://`, status code, and `Location`.
3. Check whether the cookie has `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, `Max-Age`/`Expires`.
4. Check whether the browser **accepted the cookie into storage**, or warned it was blocked due to insecure origin, SameSite=None without Secure, wrong prefix, expiry, or privacy policy.
5. In cookie storage, inspect the Secure flag, scope, expiration, and domain/host-only if shown by the UI.
6. Select the next request; inspect URL scheme/host/path/port and whether the **Cookie request header** was actually sent.
7. If the cookie is missing, distinguish **insecure HTTP scheme** from **Domain/Path, expiry, SameSite, partition, credentials mode**, or user settings.
8. If the cookie is present yet the server returns `401`, check SID/session TTL/rotation/revocation; if `403`, check authorization.
9. If behind an HTTPS edge, check whether the app response lost Secure due to proxy scheme misconfiguration; inspect HSTS/redirect directives.
10. Save only logs with SIDs, passwords, and tokens masked; avoid posting screenshots showing real cookie values in unprotected systems.

### 25.2. Seeing Set-Cookie in Network does not mean the browser stored it

An HTTP response may display `Set-Cookie: sid=...; Secure` in Network, yet the browser rejects the cookie due to an insecure origin or another policy. Always check **blocked reasons** and the actual jar.

### 25.3. Reading headers in JavaScript cannot verify Secure

Example:

```javascript
const r = await fetch("/account", { credentials: "same-origin" });
console.log(r.headers.get("Set-Cookie")); // null per browser Fetch
```

`Set-Cookie` is filtered from JS-visible response headers, even when the browser stored a valid cookie. `document.cookie` also **hides HttpOnly cookies**, even though the browser sends them on requests. Use DevTools rather than stripping HttpOnly just to observe.

### 25.4. HSTS can stop an HTTP test from actually sending HTTP

If a browser remembers HSTS or preloads a hostname, typing `http://app.example.com` can be **upgraded before any insecure HTTP request is sent**. If you test "is the cookie sent over HTTP?" and Network shows HTTPS, that was not an insecure HTTP test.

Test such behavior in a controlled lab/hostname **using synthetic cookies**; never try stripping HSTS or sending real credentials over HTTP to test.

## 26. Lab test matrix for Secure cookies

Suppose a lab server at `https://app.example.com` sets:

```http
Set-Cookie: __Host-sid=synthetic-test-token; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=300
```

Use only **unprivileged synthetic tokens** for transport testing. Test across variables:

| Test | URL/Context | Expectation | If Different, Check |
|---|---|---|---|
| T1 | `https://app.example.com/account` | Cookie can be selected | Browser store, lifetime, Path, SameSite |
| T2 | `http://app.example.com/account` truly over HTTP | Secure cookie withheld | HSTS upgrade/localhost/UA policy |
| T3 | `https://api.example.com/account` | App's host-only cookie omitted | Domain scope |
| T4 | `https://app.example.com:8443/account` | Possibly sent despite different port | HTTPS/cookies do not split by port |
| T5 | `https://app.example.com/docs` with `Path=/account` | Withheld | Path-match |
| T6 | HTTPS after cookie `Max-Age` expires | Cookie gone | Expiry/cookie refresh |
| T7 | Cross-origin HTTPS fetch, credentials omitted | Normally omits other origin's credentials | Fetch credentials mode |
| T8 | Cross-origin HTTPS fetch, credentials include | Possibly sent if scope/policies allow | CORS/SameSite/third-party policy |
| T9 | Browser JS calls `document.cookie` | HttpOnly SID hidden | Proper protection working |
| T10 | HTTPS session with SID yet `401` | Cookie may have been sent, server rejected | Session validation/expiry |
| T11 | HTTP response outside localhost tries setting Secure | May be rejected by browser | Blocked reason/secure context |
| T12 | HTTPS → HTTP redirect, target request truly HTTP | Omits Secure cookie; other data at risk | Redirect chain and HSTS |

**Never run T2/T11/T12 with real credentials.** An intentional HTTP test can leak other information besides cookies, so run only in isolated, authorized environments with synthetic data.

### 26.1. Pass criteria are not always 200

T1 might receive `401` if the SID is synthetic or the server has not created a session; the test is still useful if you are verifying **whether the browser selected/sent the cookie**. Evaluate status and cookie selection **separately**. Likewise, T2 may receive a redirect or HSTS upgrade; verify the scheme **on the actual request** before concluding.

### 26.2. Never test HTTPS by skipping certificate verification

Seeing `https://` in a URL is not enough for a security test if the client ignores certificate validation. A good lab needs proper hostnames and certificate chains/trust. Never treat `--insecure` or a custom trust-all SSL context as good test setup.

## 27. Common troubleshooting table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Production login sets cookie yet HTTP still gets SID | Server emits cookie without Secure | Inspect actual Set-Cookie, HTTPS policy, and proxy config |
| Backend behind proxy emits Set-Cookie lacking Secure | App sees internal HTTP scheme | Force Secure config, trusted proxy scheme |
| Browser blocks Secure cookie on HTTP host | Insecure origin | Use HTTPS/valid cert; never disable Secure |
| Works on localhost, fails on HTTP staging hostname | Browser localhost exception | Simulate staging with HTTPS |
| Secure cookie omitted over HTTP after HTTPS login | **Correct** per Secure policy | Never "fix" by removing Secure |
| Cookie omitted on HTTPS API subdomain | App's host-only cookie | Have API issue host-only cookie, or proper BFF/SSO |
| Different HTTPS port still receives cookie | Cookies do not isolate by port | Never use ports as trust boundaries |
| Cookie has Secure, JS still reads it | Cookie lacks HttpOnly | Emit SID with HttpOnly from server |
| HttpOnly cookie missing from document.cookie | HttpOnly is active | Inspect Network/Storage |
| `SameSite=None` rejected | Missing Secure or privacy policy | Fix flags, test browser policies |
| Secure cookie in cross-site iframe omitted | SameSite/third-party/partition restrictions | Check context and browser policies |
| `__Host-sid` blocked | Lacks Secure/Path=/, has Domain, or insecure source | Satisfy prefix constraints |
| HTTPS redirects to HTTP, SID missing | Secure withheld over HTTP | Do not downgrade; keep HTTPS |
| HTTPS fails certificate validation | Wrong TLS trust/hostname/chain | Fix certificate, never bypass verification |
| HTTPS at edge yet plaintext internal hop | TLS termination leaves hop unencrypted | Evaluate internal network, TLS/mTLS/segmentation |
| SID leaks in CDN/access logs | Proxy sees Cookie after TLS termination | Redact headers, protect logs |
| User A sees User B's data | Wrong shared cache key/policy | `private`/`no-store`, authorization/CDN config |
| Cookie present yet `401` | Invalid/expired/revoked SID | Check session store, expiry, rotation |
| Cookie present yet `403` | Identity lacks resource permission | Check authorization/tenant |
| JavaScript API throws CORS error | CORS/credentials policy | Inspect Network and response headers, never drop Secure |
| `431 Request Header Fields Too Large` | Cookie header too big | Reduce cookie count/size |
| `502`/`504` after POST | Proxy/upstream issue, commit may have happened | Reconcile operation, idempotency |
| HSTS does not upgrade first visit | Browser has not learned policy yet | Consider preload and HTTPS redirect threat model |
| Deleting SID cookie leaves it behind | Wrong Path/Domain/prefix on delete | Delete with exact scope; revoke on server |
| cURL succeeds yet browser rejects Secure | Browser policies/localhost/CORS differ | Test with real user agent |

### 27.1. 12-step diagnostic workflow

1. Identify the **actual target URL**: `http` or `https`, hostname, port, path.
2. Verify TLS certificate validation if HTTPS is used.
3. Read the raw **Set-Cookie response**, rather than guessing from source code or config.
4. Is `Secure` in the response? What prefix constraints exist?
5. Did the response arrive over HTTPS or HTTP? Did the browser block Set-Cookie?
6. Check the cookie jar: scope, expiry, Secure, HttpOnly, SameSite, partitioning.
7. Check whether the next request carries `Cookie`, and whether HSTS upgraded it.
8. If using a reverse proxy, check external scheme, trusted forwarded headers, and end-to-end hops.
9. If cross-origin, check credentials mode, CORS, and same-site/third-party policies.
10. If Cookie was sent, check session/token validation, expiry, revocation, and authorization.
11. If stale/wrong data appears, check Cache-Control/Vary/CDN cache keys and header logging.
12. If transport/timeout fails, classify transport failures, gateway statuses, and operation results before retrying.

## 28. Self-check questions

**Q1.** Does the `Secure` attribute travel in `Set-Cookie` or `Cookie`?

*Answer:* `Secure` is an attribute in the response `Set-Cookie`. Request `Cookie` carries only eligible name/value pairs.

**Q2.** Is `sid=abc; Secure` automatically sent over ordinary insecure HTTP?

*Answer:* No. Compliant browsers send it only over channels considered secure, usually HTTPS; localhost exceptions may exist depending on user agent.

**Q3.** Does `Secure` encrypt the cookie on disk?

*Answer:* No. TLS protects data on the connection, whereas storage requires separate security mechanisms.

**Q4.** If a cookie has Secure without HttpOnly, can frontend JS read `document.cookie` within allowed scope?

*Answer:* Possibly. Secure only restricts the transport channel; HttpOnly restricts JS reading cookies.

**Q5.** Is a cookie with HttpOnly without Secure considered safe for plain HTTP in production?

*Answer:* No. HttpOnly does not stop browsers from sending the cookie over HTTP; Secure and HTTPS are required.

**Q6.** Is `Secure=false` the standard way to disable Secure?

*Answer:* No. Secure is a flag based on attribute presence; to omit the flag, omit the attribute, yet never do so for production sessions.

**Q7.** Is a host-only cookie of `app.example.com` with Secure automatically sent to HTTPS `api.example.com`?

*Answer:* No. HTTPS does not bypass host-only scope.

**Q8.** Can a host-only Secure cookie for `app.example.com` be sent to HTTPS port 8443 on the same host?

*Answer:* Possibly, because cookies do not use port as a boundary like origins; other policies still must match.

**Q9.** Does `SameSite=None` normally require `Secure`?

*Answer:* Yes in modern browsers; yet it can still be blocked by third-party/privacy policies.

**Q10.** Can a valid `__Host-sid` use `Domain=example.com`?

*Answer:* No in prefix-aware browsers. It must have Secure, Path=/, no Domain, and be set from an eligible secure origin.

**Q11.** Does `__Secure-auth` require host-only?

*Answer:* No. It requires Secure/secure origin, without forbidding a valid Domain.

**Q12.** Does redirecting HTTP to HTTPS make the initial HTTP request safe?

*Answer:* No. The initial request can be observed/altered; learned or preloaded HSTS helps upgrade before sending.

**Q13.** Does HSTS replace setting Secure on session cookies?

*Answer:* No. The two mechanisms complement each other; HSTS governs HTTPS policy while Secure governs browser cookie transmission.

**Q14.** Do HSTS `max-age` and Set-Cookie `Max-Age` mean the same thing?

*Answer:* No. One specifies HSTS policy duration, while the other specifies cookie lifetime.

**Q15.** Why might an app behind an HTTPS load balancer emit cookies lacking Secure?

*Answer:* The backend sees internal HTTP and infers an insecure scheme. Configure Secure cookies and trusted proxy scheme properly.

**Q16.** Should you trust `X-Forwarded-Proto: https` from any arbitrary client?

*Answer:* No. Trust it only when set by a trusted proxy and the backend does not accept spoofed headers directly.

**Q17.** Browser sends a Secure cookie over HTTPS to a CDN; can the CDN see the SID?

*Answer:* Yes, at TLS termination; protect proxy logs, edge configs, and hops to the backend.

**Q18.** If the TLS certificate is invalid, does cURL `--insecure` prove HTTPS credentials are safe?

*Answer:* No. Certificate validation is a core part of endpoint security.

**Q19.** Does a Secure cookie stop XSS from sending privileged requests?

*Answer:* No. XSS on the origin can issue requests; separate XSS defenses and authorization/CSRF controls are required.

**Q20.** Does a Secure cookie automatically prevent CSRF?

*Answer:* No. Secure only restricts the channel; CSRF involves request intent and ambient credentials.

**Q21.** A GET includes the SID cookie yet the server returns `401`; is Secure definitely broken?

*Answer:* No. The server may be rejecting an expired, revoked, or invalid SID.

**Q22.** What does `403` indicate when the cookie was sent?

*Answer:* The caller is denied by server policy; check authorization.

**Q23.** Does `response.headers.get("Set-Cookie")` returning null in browser Fetch prove the browser did not store the cookie?

*Answer:* No. Set-Cookie is filtered from frontend JS; check DevTools Network/Storage.

**Q24.** Is plaintext HTTP/2 automatically "secure" enough for cookies just because it is HTTP/2?

*Answer:* No. HTTP version does not replace channel security; HTTPS/TLS is needed per user agent policy.

**Q25.** Does HTTP/3 over QUIC bind a Secure cookie to a single connection ID?

*Answer:* No. The cookie jar and URL/channel policies govern cookies, not the QUIC connection ID.

**Q26.** Is `Cache-Control: no-store` a Secure cookie attribute?

*Answer:* No. It is an HTTP caching directive; Secure is a Set-Cookie attribute—two separate layers.

**Q27.** A Secure cookie is sent by cURL in the lab; is that enough to prove production browsers will send it?

*Answer:* No. Browsers enforce their own SameSite, HSTS, third-party/partitioning, and localhost rules.

**Q28.** A POST over HTTPS times out after the server creates an order; does retrying with the same Secure cookie prevent duplicate orders?

*Answer:* No. Cookies provide caller context; operation reconciliation/idempotency keys per API contract are needed.

## 29. Key takeaways

**`Secure` in `Set-Cookie` instructs the browser to send a cookie only over channels considered secure, typically HTTPS.** It is a **response-side** attribute; request `Cookie` carries only `name=value`, without `Secure` or other attributes. A Secure cookie still must match Domain/host-only, Path, expiry, SameSite, partitioning/credentials mode, and browser policy.

**`Secure` does not equal TLS, does not equal HttpOnly, and does not equal authentication.** HTTPS/TLS protects the connection; Secure keeps cookies out of plain HTTP requests; HttpOnly keeps JavaScript from reading cookies; SameSite/CSRF controls limit action-sending contexts; the server validates SIDs/tokens, expiry/revocation, and permissions. Even a Secure session can leak if logs, CDNs, or servers mishandle it.

**Never rely on HTTP redirects to "compensate" for missing HTTPS on the first step.** Use HTTPS by default, certificate validation, HSTS where appropriate, avoid downgrades, and configure reverse proxies so backends emit Secure cookies reliably. Browsers may have localhost exceptions; test on production-like hostnames/HTTPS, and never fix bugs by dropping Secure.

When troubleshooting, trace **request URL/scheme → TLS/redirect → Set-Cookie response → cookie jar/blocked reason → Cookie request → server session validation → status/body**, while checking CORS, caching, proxies, and transport errors. HTTP/1.1, HTTP/2, and HTTP/3 change framing/connections, **yet do not replace Secure cookie semantics or application permissions**.

### Standards and reference materials

- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265.html): cookie scope, Secure attribute, storing/selecting cookies, and security limitations.
- [RFC 6265 — Section 4.1.2.5 The Secure Attribute](https://www.rfc-editor.org/rfc/rfc6265.html#section-4.1.2.5): semantics of Secure on cookies.
- [RFC 6265 — Section 8.6 Weak Integrity](https://www.rfc-editor.org/rfc/rfc6265.html#section-8.6): integrity protection limitations of the cookie mechanism.
- [RFC 6797 — HTTP Strict Transport Security (HSTS)](https://www.rfc-editor.org/rfc/rfc6797.html): upgrading to HTTPS per user agent policy.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): methods, status, redirects, URLs, and HTTPS.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): Cache-Control, no-store, private, and shared caches.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Secure, HttpOnly, SameSite, prefixes, localhost behavior.
- [MDN — HTTP Strict Transport Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): HSTS, max-age, includeSubDomains, and browser behavior.
- [MDN — Secure contexts](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Secure_Contexts): secure contexts and development environment exceptions.
- [Fetch Standard](https://fetch.spec.whatwg.org/): credentials mode, CORS, and forbidden response headers.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): protecting SIDs, Secure/HttpOnly, timeouts, and revocation.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): configuring and validating TLS.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF protection for cookie-based authentication.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): protocol versions sharing HTTP cookie semantics.
